"""Trace artifact writer for PointerFlow autonomous agent runs."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping


@dataclass
class AgentTraceRecorder:
    """Write per-run JSONL events and structured artifact files."""

    trace_dir: Path
    trace_path: Path = field(init=False)
    final_path: Path = field(init=False)
    observations_dir: Path = field(init=False)
    prompts_dir: Path = field(init=False)
    responses_dir: Path = field(init=False)

    def __post_init__(self) -> None:
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        self.observations_dir = self.trace_dir / "observations"
        self.prompts_dir = self.trace_dir / "planner_prompts"
        self.responses_dir = self.trace_dir / "planner_responses"
        self.observations_dir.mkdir(parents=True, exist_ok=True)
        self.prompts_dir.mkdir(parents=True, exist_ok=True)
        self.responses_dir.mkdir(parents=True, exist_ok=True)
        self.trace_path = self.trace_dir / "trace.jsonl"
        self.final_path = self.trace_dir / "final.json"

    def record(self, event: Mapping[str, Any]) -> None:
        with self.trace_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(dict(event), sort_keys=True) + "\n")

    def write_observation(self, step: int, phase: str, observation: Mapping[str, Any]) -> str:
        path = self.observations_dir / f"{step:04d}-{phase}.json"
        _write_json(path, observation)
        return _relative_to_trace(path, self.trace_dir)

    def write_planner_prompt(self, step: int, prompt: Mapping[str, Any]) -> str:
        path = self.prompts_dir / f"{step:04d}-prompt.json"
        _write_json(path, prompt)
        return _relative_to_trace(path, self.trace_dir)

    def write_planner_response(self, step: int, response: Mapping[str, Any]) -> str:
        path = self.responses_dir / f"{step:04d}-response.json"
        _write_json(path, response)
        return _relative_to_trace(path, self.trace_dir)

    def write_final(self, result: Mapping[str, Any]) -> Path:
        _write_json(self.final_path, result)
        return self.final_path


def trace_event_schema_ok(event: Mapping[str, Any]) -> bool:
    event_type = event.get("event")
    if event_type == "action":
        required = {
            "step",
            "action_count",
            "action",
            "before_observation",
            "after_observation",
            "planner_prompt",
            "planner_response",
            "execution",
        }
    elif event_type == "retry":
        required = {"step", "retry", "error"}
    elif event_type == "done":
        required = {"step", "action", "observation", "planner_prompt", "planner_response"}
    elif event_type == "final":
        required = {"task", "status", "action_count", "retries", "trace_dir", "reason", "final_path"}
    else:
        return False
    return required.issubset(event)


def load_trace_events(trace_path: Path | str) -> list[dict[str, Any]]:
    path = Path(trace_path)
    events = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            events.append(json.loads(line))
    return events


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(payload), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _relative_to_trace(path: Path, trace_dir: Path) -> str:
    try:
        return str(path.relative_to(trace_dir))
    except ValueError:
        return str(path)
