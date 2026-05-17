from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from pointerflow.actions import ActionExecutor
from pointerflow.agent import AgentConfig, AgentRunner
from pointerflow.llm import FakePlannerProvider, LLMPlanner
from pointerflow.memory import PointerFlowMemory
from tests.test_agent import SequenceObserver, observation


class MemoryTests(unittest.TestCase):
    def test_memory_persists_records_across_instances(self):
        with tempfile.TemporaryDirectory() as directory:
            first = PointerFlowMemory(root=Path(directory))
            first.append_control(
                app_name="Finder",
                label="Search",
                role="AXTextField",
                path="/0/1",
                bounds=[1, 2, 3, 4],
                task_intent="search downloads",
            )
            second = PointerFlowMemory(root=Path(directory))

            result = second.lookup(app_name="Finder", control_label="Search")

        self.assertEqual(len(result.records), 1)
        self.assertEqual(result.records[0]["role"], "AXTextField")

    def test_memory_can_be_disabled_or_cleared(self):
        with tempfile.TemporaryDirectory() as directory:
            disabled = PointerFlowMemory(root=Path(directory), enabled=False)
            disabled.append_workflow(task_intent="open finder", summary="done")
            self.assertEqual(disabled.list_records().records, ())

            enabled = PointerFlowMemory(root=Path(directory))
            enabled.append_workflow(task_intent="open finder", summary="done")
            self.assertTrue(enabled.list_records().records)
            enabled.clear()

            self.assertFalse(Path(directory).exists())

    def test_memory_never_stores_screenshots_by_default(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = PointerFlowMemory(root=Path(directory))
            memory._append(
                "workflows.jsonl",
                {
                    "kind": "workflow",
                    "task_intent": "task",
                    "summary": "done",
                    "screenshot_path": "/tmp/private.png",
                    "nested": {"screenshots": ["/tmp/secret.png"]},
                },
            )
            payload = memory.list_records().records[0]

        self.assertNotIn("screenshot_path", payload)
        self.assertNotIn("screenshots", payload["nested"])

    def test_lookup_matches_app_task_and_control_role(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = PointerFlowMemory(root=Path(directory))
            memory.append_workflow(
                app_name="Finder",
                task_intent="open downloads folder",
                summary="Use sidebar Downloads",
            )
            memory.append_control(
                app_name="Finder",
                label="Downloads",
                role="AXButton",
                path="/sidebar/downloads",
                bounds=[0, 0, 10, 10],
                task_intent="open downloads folder",
            )

            result = memory.lookup(
                app_name="Finder",
                task_intent="go to downloads",
                control_label="Downloads",
                control_role="AXButton",
            )

        self.assertGreaterEqual(len(result.records), 1)
        self.assertEqual(result.records[0]["app_name"], "Finder")

    def test_corrupt_memory_records_are_skipped_with_warning(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.mkdir(parents=True, exist_ok=True)
            (root / "controls.jsonl").write_text('{"kind": "control"}\nnot json\n', encoding="utf-8")
            memory = PointerFlowMemory(root=root)

            result = memory.list_records()

        self.assertEqual(len(result.records), 1)
        self.assertEqual(len(result.warnings), 1)
        self.assertIn("skipped corrupt memory record", result.warnings[0])

    def test_agent_planner_receives_memory_hits_and_records_success(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = PointerFlowMemory(root=Path(directory) / "memory")
            memory.append_control(
                app_name="Finder",
                label="state-before",
                role="AXWindow",
                path="/0",
                bounds=[0, 0, 100, 100],
                task_intent="open Finder",
            )
            provider = FakePlannerProvider(
                responses=[
                    '{"type": "done", "success": true, "reason": "already open"}',
                ]
            )
            runner = AgentRunner(
                planner=LLMPlanner(provider),
                action_executor=ActionExecutor(dry_run_actions=True),
                config=AgentConfig(trace_dir=Path(directory) / "trace"),
                observer=SequenceObserver([observation("state-before")]),
                memory=memory,
            )

            result = runner.run("open Finder")
            prompt_payload = json.loads(provider.calls[0].user)
            records = memory.list_records().records

        self.assertEqual(result.status, "success")
        self.assertTrue(prompt_payload["memory_hits"])
        self.assertTrue(any(record["kind"] == "workflow" for record in records))
        self.assertTrue(any(record["kind"] == "control" for record in records))

    def test_agent_records_failure_pattern(self):
        with tempfile.TemporaryDirectory() as directory:
            memory = PointerFlowMemory(root=Path(directory) / "memory")
            runner = AgentRunner(
                planner=LLMPlanner(
                    FakePlannerProvider(
                        responses=['{"type": "done", "success": false, "reason": "blocked"}']
                    )
                ),
                action_executor=ActionExecutor(dry_run_actions=True),
                config=AgentConfig(trace_dir=Path(directory) / "trace"),
                observer=SequenceObserver([observation("state")]),
                memory=memory,
            )

            runner.run("blocked task")
            records = memory.list_records().records

        self.assertTrue(any(record["kind"] == "failure" for record in records))


if __name__ == "__main__":
    unittest.main()
