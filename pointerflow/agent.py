"""Autonomous PointerFlow agent loop."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Protocol, Sequence

from pointerflow.actions import ActionExecutionError, ActionExecutor, ActionValidationError
from pointerflow.llm import LLMPlanner, PlannerError, PlannerRequest
from pointerflow.perception import Observation, PerceptionError, observe
from pointerflow.trace import AgentTraceRecorder

DEFAULT_AGENT_BUDGET = 300
DEFAULT_RETRY_LIMIT = 3
DEFAULT_AGENT_ROOT = Path("reports") / "agent"

ObservationCallable = Callable[[], Observation]
MemoryRetriever = Callable[[str, Mapping[str, Any]], Sequence[Mapping[str, Any]]]


class AgentMemory(Protocol):
    """Memory interface used by the agent without owning storage details."""

    def retrieve(self, task: str, observation: Mapping[str, Any]) -> Sequence[Mapping[str, Any]]:
        """Return relevant memory hits for the planner context."""

    def record_success(
        self,
        task: str,
        observation: Mapping[str, Any],
        history: Sequence[Mapping[str, Any]],
        reason: str,
    ) -> None:
        """Persist successful workflow and control hints."""

    def record_failure(
        self,
        task: str,
        reason: str,
        observation: Mapping[str, Any] | None = None,
    ) -> None:
        """Persist failed recovery patterns."""


@dataclass(frozen=True)
class AgentConfig:
    """Runtime bounds and artifact paths for one autonomous run."""

    budget: int = DEFAULT_AGENT_BUDGET
    retry_limit: int = DEFAULT_RETRY_LIMIT
    trace_dir: Path | None = None
    dry_run_actions: bool = False


@dataclass(frozen=True)
class AgentRunResult:
    """Final result written to terminal output and `final.json`."""

    task: str
    status: str
    action_count: int
    retries: int
    trace_dir: str
    reason: str
    final_path: str
    artifacts: dict[str, str]

    def as_dict(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "status": self.status,
            "action_count": self.action_count,
            "retries": self.retries,
            "trace_dir": self.trace_dir,
            "reason": self.reason,
            "final_path": self.final_path,
            "artifacts": self.artifacts,
        }


@dataclass
class AgentRunner:
    """Full-autopilot observe-plan-act loop with bounded retries."""

    planner: LLMPlanner
    action_executor: ActionExecutor
    config: AgentConfig = field(default_factory=AgentConfig)
    observer: ObservationCallable = lambda: observe(screenshot=True)
    memory_retriever: MemoryRetriever = lambda _task, _observation: ()
    memory: AgentMemory | None = None

    def run(self, task: str) -> AgentRunResult:
        trace_dir = self.config.trace_dir or default_agent_trace_dir()
        recorder = AgentTraceRecorder(trace_dir)
        history: list[dict[str, Any]] = []
        action_count = 0
        retries = 0
        total_retries = 0
        last_error: str | None = None
        last_observation: dict[str, Any] | None = None

        try:
            while action_count < self.config.budget:
                step_number = action_count + 1
                try:
                    before = self.observer()
                    last_observation = before.as_dict()
                    before_ref = recorder.write_observation(step_number, "before", last_observation)
                    memory_hits = self._memory_hits(task, last_observation)
                    decision = self.planner.plan(
                        PlannerRequest(
                            task=task,
                            observation=before.as_dict(),
                            memory_hits=memory_hits,
                            history=history,
                            last_error=last_error,
                        )
                    )
                    action = decision.action
                    prompt_ref = recorder.write_planner_prompt(
                        step_number,
                        {
                            "system": decision.prompt.system,
                            "user": decision.prompt.user,
                            "model": decision.prompt.model,
                        },
                    )
                    response_ref = recorder.write_planner_response(
                        step_number,
                        {
                            "content": decision.response.content,
                            "provider": decision.response.provider,
                            "model": decision.response.model,
                            "raw": decision.response.raw,
                        },
                    )

                    if action.type == "done":
                        recorder.record(
                            {
                                "event": "done",
                                "step": step_number,
                                "action": action.as_dict(),
                                "observation": before_ref,
                                "planner": decision.as_dict(),
                                "planner_prompt": prompt_ref,
                                "planner_response": response_ref,
                                "screenshot_path": last_observation.get("screenshot_path"),
                            }
                        )
                        result = self._finish(
                            task=task,
                            status="success" if action.payload["success"] else "failed",
                            action_count=action_count,
                            retries=total_retries,
                            reason=action.payload["reason"],
                            recorder=recorder,
                            history=history,
                            observation=last_observation,
                        )
                        return result

                    execution = self.action_executor.execute(action.as_dict())
                    action_count += 1
                    after = self.observer()
                    last_observation = after.as_dict()
                    after_ref = recorder.write_observation(step_number, "after", last_observation)
                    stale = _is_stale_observation(before, after)
                    recorder.record(
                        {
                            "event": "action",
                            "step": step_number,
                            "action_count": action_count,
                            "action": action.as_dict(),
                            "before_observation": before_ref,
                            "after_observation": after_ref,
                            "before_screenshot_path": before.as_dict().get("screenshot_path"),
                            "after_screenshot_path": last_observation.get("screenshot_path"),
                            "memory_hits": memory_hits,
                            "planner": decision.as_dict(),
                            "planner_prompt": prompt_ref,
                            "planner_response": response_ref,
                            "execution": execution.as_dict(),
                            "stale": stale,
                        }
                    )
                    history.append(action.as_dict())

                    if stale and action.type not in {"wait"}:
                        last_error = "observation did not change after action"
                        retries = self._record_retry(recorder, step_number, retries, last_error)
                        total_retries += 1
                        if retries > self.config.retry_limit:
                            return self._finish(
                                task,
                                "failed",
                                action_count,
                                total_retries,
                                "retry limit exceeded after stale observations",
                                recorder,
                                history,
                                last_observation,
                            )
                        continue

                    retries = 0
                    last_error = None
                except (PlannerError, ActionValidationError, ActionExecutionError, PerceptionError) as error:
                    last_error = str(error)
                    retries = self._record_retry(recorder, step_number, retries, last_error)
                    total_retries += 1
                    if retries > self.config.retry_limit:
                        return self._finish(
                            task,
                            "failed",
                            action_count,
                            total_retries,
                            "retry limit exceeded",
                            recorder,
                            history,
                            last_observation,
                        )

            return self._finish(
                task,
                "failed",
                action_count,
                total_retries,
                f"action budget exhausted at {self.config.budget}",
                recorder,
                history,
                last_observation,
            )
        except KeyboardInterrupt:
            return self._finish(
                task,
                "interrupted",
                action_count,
                total_retries,
                "interrupted by Ctrl+C",
                recorder,
                history,
                last_observation,
            )

    def _record_retry(
        self,
        recorder: AgentTraceRecorder,
        step_number: int,
        retries: int,
        error: str,
    ) -> int:
        next_retries = retries + 1
        recorder.record(
            {
                "event": "retry",
                "step": step_number,
                "retry": next_retries,
                "error": error,
            }
        )
        return next_retries

    def _finish(
        self,
        task: str,
        status: str,
        action_count: int,
        retries: int,
        reason: str,
        recorder: AgentTraceRecorder,
        history: Sequence[Mapping[str, Any]] | None = None,
        observation: Mapping[str, Any] | None = None,
    ) -> AgentRunResult:
        result = AgentRunResult(
            task=task,
            status=status,
            action_count=action_count,
            retries=retries,
            trace_dir=str(recorder.trace_dir),
            reason=reason,
            final_path=str(recorder.final_path),
            artifacts={
                "trace": "trace.jsonl",
                "final": "final.json",
                "observations": "observations/",
                "planner_prompts": "planner_prompts/",
                "planner_responses": "planner_responses/",
            },
        )
        recorder.write_final(result.as_dict())
        recorder.record({"event": "final", **result.as_dict()})
        self._record_memory_result(result, history or (), observation)
        return result

    def _memory_hits(self, task: str, observation: Mapping[str, Any]) -> list[Mapping[str, Any]]:
        if self.memory is not None:
            return list(self.memory.retrieve(task, observation))
        return list(self.memory_retriever(task, observation))

    def _record_memory_result(
        self,
        result: AgentRunResult,
        history: Sequence[Mapping[str, Any]],
        observation: Mapping[str, Any] | None,
    ) -> None:
        if self.memory is None:
            return
        if result.status == "success" and observation is not None:
            self.memory.record_success(result.task, observation, history, result.reason)
        elif result.status == "failed":
            self.memory.record_failure(result.task, result.reason, observation)


def default_agent_trace_dir(now: datetime | None = None) -> Path:
    moment = now or datetime.now(timezone.utc)
    return DEFAULT_AGENT_ROOT / moment.strftime("%Y%m%dT%H%M%SZ")


def format_agent_result(result: AgentRunResult) -> str:
    return "\n".join(
        [
            f"status: {result.status}",
            f"reason: {result.reason}",
            f"actions: {result.action_count}",
            f"retries: {result.retries}",
            f"trace: {result.trace_dir}",
            f"final: {result.final_path}",
        ]
    )


def empty_memory_retriever(_task: str, _observation: Mapping[str, Any]) -> Sequence[Mapping[str, Any]]:
    return ()


def _is_stale_observation(before: Observation, after: Observation) -> bool:
    return _stable_observation_state(before) == _stable_observation_state(after)


def _stable_observation_state(observation: Observation) -> dict[str, Any]:
    payload = observation.as_dict()
    # Capture timestamps, screenshot file paths, and screenshot warnings can
    # change even when the UI did not. Stale-state detection should compare the
    # planner-visible UI shape, not per-capture artifact metadata.
    return {
        key: payload[key]
        for key in ("app", "window", "windows", "controls", "menu_items", "dialogs")
    }
