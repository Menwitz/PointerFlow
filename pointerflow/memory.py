"""Local JSONL memory for PointerFlow agent runs."""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

DEFAULT_MEMORY_ROOT = Path.home() / ".pointerflow" / "memory"
CONTROL_FILE = "controls.jsonl"
WORKFLOW_FILE = "workflows.jsonl"
FAILURE_FILE = "failures.jsonl"
MEMORY_FILES = (CONTROL_FILE, WORKFLOW_FILE, FAILURE_FILE)


@dataclass(frozen=True)
class MemoryLookupResult:
    """Lookup records plus non-fatal load warnings."""

    records: tuple[dict[str, Any], ...]
    warnings: tuple[str, ...] = ()


@dataclass
class PointerFlowMemory:
    """Persistent local memory store backed by JSONL files."""

    root: Path = DEFAULT_MEMORY_ROOT
    enabled: bool = True

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "PointerFlowMemory":
        values = env or os.environ
        enabled = values.get("POINTERFLOW_MEMORY_DISABLED", "").strip().lower() not in {
            "1",
            "true",
            "yes",
        }
        root = Path(values.get("POINTERFLOW_MEMORY_ROOT", DEFAULT_MEMORY_ROOT))
        return cls(root=root, enabled=enabled)

    def list_records(self) -> MemoryLookupResult:
        if not self.enabled:
            return MemoryLookupResult(records=())
        records, warnings = self._read_all()
        return MemoryLookupResult(records=tuple(records), warnings=tuple(warnings))

    def clear(self) -> None:
        if self.root.exists():
            shutil.rmtree(self.root)

    def lookup(
        self,
        *,
        app_name: str | None = None,
        task_intent: str | None = None,
        control_label: str | None = None,
        control_role: str | None = None,
        limit: int = 10,
    ) -> MemoryLookupResult:
        if not self.enabled:
            return MemoryLookupResult(records=())
        records, warnings = self._read_all()
        scored = [
            (self._score(record, app_name, task_intent, control_label, control_role), record)
            for record in records
        ]
        matches = [
            record
            for score, record in sorted(scored, key=lambda item: item[0], reverse=True)
            if score > 0
        ][:limit]
        return MemoryLookupResult(records=tuple(matches), warnings=tuple(warnings))

    def retrieve(self, task: str, observation: Mapping[str, Any]) -> Sequence[Mapping[str, Any]]:
        app_name = _nested_get(observation, "app", "name")
        labels_and_roles = list(_control_labels_and_roles(observation.get("controls", [])))
        records = []
        warnings = []
        base_result = self.lookup(app_name=app_name, task_intent=task, limit=5)
        records.extend(base_result.records)
        warnings.extend(base_result.warnings)
        for label, role in labels_and_roles[:5]:
            result = self.lookup(
                app_name=app_name,
                task_intent=task,
                control_label=label,
                control_role=role,
                limit=2,
            )
            records.extend(result.records)
            warnings.extend(result.warnings)
        deduped = _dedupe_records(records)
        for warning in warnings:
            deduped.append({"kind": "warning", "message": warning})
        return deduped[:10]

    def record_success(
        self,
        task: str,
        observation: Mapping[str, Any],
        history: Sequence[Mapping[str, Any]],
        reason: str,
    ) -> None:
        if not self.enabled:
            return
        app_name = _nested_get(observation, "app", "name")
        self.append_workflow(task_intent=task, summary=reason, app_name=app_name)
        for control in _flatten_controls(observation.get("controls", [])):
            label = control.get("label")
            role = control.get("role")
            if label or role:
                self.append_control(
                    app_name=app_name,
                    label=label,
                    role=role,
                    path=control.get("path"),
                    bounds=control.get("bounds"),
                    task_intent=task,
                )

    def record_failure(self, task: str, reason: str, observation: Mapping[str, Any] | None = None) -> None:
        if not self.enabled:
            return
        app_name = _nested_get(observation or {}, "app", "name")
        self.append_failure(task_intent=task, reason=reason, app_name=app_name)

    def append_control(
        self,
        *,
        app_name: str | None,
        label: str | None,
        role: str | None,
        path: str | None,
        bounds: Sequence[float] | None,
        task_intent: str | None = None,
    ) -> None:
        self._append(
            CONTROL_FILE,
            {
                "kind": "control",
                "app_name": app_name,
                "label": label,
                "role": role,
                "path": path,
                "bounds": list(bounds) if bounds else None,
                "task_intent": task_intent,
            },
        )

    def append_workflow(self, *, task_intent: str, summary: str, app_name: str | None = None) -> None:
        self._append(
            WORKFLOW_FILE,
            {
                "kind": "workflow",
                "app_name": app_name,
                "task_intent": task_intent,
                "summary": summary,
            },
        )

    def append_failure(self, *, task_intent: str, reason: str, app_name: str | None = None) -> None:
        self._append(
            FAILURE_FILE,
            {
                "kind": "failure",
                "app_name": app_name,
                "task_intent": task_intent,
                "reason": reason,
            },
        )

    def _append(self, filename: str, record: Mapping[str, Any]) -> None:
        if not self.enabled:
            return
        self.root.mkdir(parents=True, exist_ok=True)
        payload = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            **_sanitize_record(record),
        }
        with (self.root / filename).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, sort_keys=True) + "\n")

    def _read_all(self) -> tuple[list[dict[str, Any]], list[str]]:
        records = []
        warnings = []
        for filename in MEMORY_FILES:
            file_records, file_warnings = self._read_file(filename)
            records.extend(file_records)
            warnings.extend(file_warnings)
        return records, warnings

    def _read_file(self, filename: str) -> tuple[list[dict[str, Any]], list[str]]:
        path = self.root / filename
        if not path.exists():
            return [], []
        records = []
        warnings = []
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                warnings.append(f"skipped corrupt memory record {path}:{line_number}")
                continue
            if not isinstance(payload, dict):
                warnings.append(f"skipped non-object memory record {path}:{line_number}")
                continue
            records.append(payload)
        return records, warnings

    def _score(
        self,
        record: Mapping[str, Any],
        app_name: str | None,
        task_intent: str | None,
        control_label: str | None,
        control_role: str | None,
    ) -> int:
        score = 0
        if app_name and _same_text(record.get("app_name"), app_name):
            score += 3
        if task_intent and _word_overlap(record.get("task_intent"), task_intent):
            score += 2
        if control_label and _same_text(record.get("label"), control_label):
            score += 3
        if control_role and _same_text(record.get("role"), control_role):
            score += 1
        return score


def _sanitize_record(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            key: _sanitize_record(item)
            for key, item in value.items()
            if key not in {"screenshot", "screenshot_path", "screenshots"}
        }
    if isinstance(value, list):
        return [_sanitize_record(item) for item in value]
    if isinstance(value, tuple):
        return [_sanitize_record(item) for item in value]
    return value


def _dedupe_records(records: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    seen = set()
    deduped = []
    for record in records:
        key = json.dumps(record, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(dict(record))
    return deduped


def _flatten_controls(controls: Any) -> list[Mapping[str, Any]]:
    flattened = []
    if not isinstance(controls, Sequence) or isinstance(controls, (str, bytes)):
        return flattened
    for control in controls:
        if not isinstance(control, Mapping):
            continue
        flattened.append(control)
        flattened.extend(_flatten_controls(control.get("children", [])))
    return flattened


def _control_labels_and_roles(controls: Any):
    for control in _flatten_controls(controls):
        yield control.get("label"), control.get("role")


def _nested_get(payload: Mapping[str, Any], *keys: str) -> Any:
    current: Any = payload
    for key in keys:
        if not isinstance(current, Mapping):
            return None
        current = current.get(key)
    return current


def _same_text(left: Any, right: Any) -> bool:
    return isinstance(left, str) and isinstance(right, str) and left.casefold() == right.casefold()


def _word_overlap(left: Any, right: Any) -> bool:
    if not isinstance(left, str) or not isinstance(right, str):
        return False
    left_words = {word for word in left.casefold().split() if len(word) > 2}
    right_words = {word for word in right.casefold().split() if len(word) > 2}
    return bool(left_words & right_words)
