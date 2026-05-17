"""Autonomous PointerFlow agent loop."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from pointerflow.actions import ActionExecutionError, ActionExecutor, ActionValidationError
from pointerflow.llm import LLMPlanner, PlannerError, PlannerRequest
from pointerflow.perception import Observation, PerceptionError, observe

DEFAULT_AGENT_BUDGET = 300
DEFAULT_RETRY_LIMIT = 3
DEFAULT_AGENT_ROOT = Path("reports") / "agent"

ObservationCallable = Callable[[], Observation]
MemoryRetriever = Callable[[str, Mapping[str, Any]], Sequence[Mapping[str, Any]]]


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

    def as_dict(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "status": self.status,
            "action_count": self.action_count,
            "retries": self.retries,
            "trace_dir": self.trace_dir,
            "reason": self.reason,
            "final_path": self.final_path,
        }


@dataclass
class AgentTraceRecorder:
    """Minimal trace writer for agent loop events and final reports."""

    trace_dir: Path
    trace_path: Path = field(init=False)
    final_path: Path = field(init=False)

    def __post_init__(self) -> None:
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        self.trace_path = self.trace_dir / "trace.jsonl"
        self.final_path = self.trace_dir / "final.json"

    def record(self, event: Mapping[str, Any]) -> None:
        with self.trace_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(dict(event), sort_keys=True) + "\n")

    def write_final(self, result: AgentRunResult) -> Path:
        self.final_path.write_text(json.dumps(result.as_dict(), indent=2) + "\n", encoding="utf-8")
        return self.final_path


@dataclass
class AgentRunner:
    """Full-autopilot observe-plan-act loop with bounded retries."""

    planner: LLMPlanner
    action_executor: ActionExecutor
    config: AgentConfig = field(default_factory=AgentConfig)
    observer: ObservationCallable = lambda: observe(screenshot=True)
    memory_retriever: MemoryRetriever = lambda _task, _observation: ()

    def run(self, task: str) -> AgentRunResult:
        trace_dir = self.config.trace_dir or default_agent_trace_dir()
        recorder = AgentTraceRecorder(trace_dir)
        history: list[dict[str, Any]] = []
        action_count = 0
        retries = 0
        last_error: str | None = None

        try:
            while action_count < self.config.budget:
                step_number = action_count + 1
                try:
                    before = self.observer()
                    memory_hits = list(self.memory_retriever(task, before.as_dict()))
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

                    if action.type == "done":
                        result = self._finish(
                            task=task,
                            status="success" if action.payload["success"] else "failed",
                            action_count=action_count,
                            retries=retries,
                            reason=action.payload["reason"],
                            recorder=recorder,
                        )
                        recorder.record(
                            {
                                "event": "done",
                                "step": step_number,
                                "action": action.as_dict(),
                                "observation": before.as_dict(),
                                "planner": decision.as_dict(),
                            }
                        )
                        return result

                    execution = self.action_executor.execute(action.as_dict())
                    action_count += 1
                    after = self.observer()
                    stale = _is_stale_observation(before, after)
                    recorder.record(
                        {
                            "event": "action",
                            "step": step_number,
                            "action_count": action_count,
                            "before": before.as_dict(),
                            "after": after.as_dict(),
                            "memory_hits": memory_hits,
                            "planner": decision.as_dict(),
                            "execution": execution.as_dict(),
                            "stale": stale,
                        }
                    )
                    history.append(action.as_dict())

                    if stale and action.type not in {"wait"}:
                        last_error = "observation did not change after action"
                        retries = self._record_retry(recorder, step_number, retries, last_error)
                        if retries > self.config.retry_limit:
                            return self._finish(
                                task,
                                "failed",
                                action_count,
                                retries,
                                "retry limit exceeded after stale observations",
                                recorder,
                            )
                        continue

                    retries = 0
                    last_error = None
                except (PlannerError, ActionValidationError, ActionExecutionError, PerceptionError) as error:
                    last_error = str(error)
                    retries = self._record_retry(recorder, step_number, retries, last_error)
                    if retries > self.config.retry_limit:
                        return self._finish(
                            task,
                            "failed",
                            action_count,
                            retries,
                            "retry limit exceeded",
                            recorder,
                        )

            return self._finish(
                task,
                "failed",
                action_count,
                retries,
                f"action budget exhausted at {self.config.budget}",
                recorder,
            )
        except KeyboardInterrupt:
            return self._finish(
                task,
                "interrupted",
                action_count,
                retries,
                "interrupted by Ctrl+C",
                recorder,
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
    ) -> AgentRunResult:
        result = AgentRunResult(
            task=task,
            status=status,
            action_count=action_count,
            retries=retries,
            trace_dir=str(recorder.trace_dir),
            reason=reason,
            final_path=str(recorder.final_path),
        )
        recorder.write_final(result)
        recorder.record({"event": "final", **result.as_dict()})
        return result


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
    return before.as_dict() == after.as_dict()
