from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from pointerflow.actions import ActionExecutor
from pointerflow.agent import AgentConfig, AgentRunner
from pointerflow.llm import FakePlannerProvider, LLMPlanner
from pointerflow.trace import AgentTraceRecorder, load_trace_events, trace_event_schema_ok
from tests.test_agent import SequenceObserver, observation


class TraceTests(unittest.TestCase):
    def test_trace_recorder_writes_artifacts_and_final_report(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder = AgentTraceRecorder(Path(directory))
            observation_path = recorder.write_observation(1, "before", {"app": {"name": "Finder"}})
            prompt_path = recorder.write_planner_prompt(1, {"user": "{}"})
            response_path = recorder.write_planner_response(1, {"content": '{"type":"done"}'})
            recorder.record(
                {
                    "event": "retry",
                    "step": 1,
                    "retry": 1,
                    "error": "bad response",
                }
            )
            recorder.write_final({"task": "x", "status": "failed"})

            self.assertTrue((Path(directory) / observation_path).exists())
            self.assertTrue((Path(directory) / prompt_path).exists())
            self.assertTrue((Path(directory) / response_path).exists())
            self.assertTrue((Path(directory) / "trace.jsonl").exists())
            self.assertTrue((Path(directory) / "final.json").exists())

    def test_agent_action_trace_has_observation_and_planner_references(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = AgentRunner(
                planner=LLMPlanner(
                    FakePlannerProvider(
                        responses=[
                            '{"type": "open_app", "app": "Finder"}',
                            '{"type": "done", "success": true, "reason": "complete"}',
                        ]
                    )
                ),
                action_executor=ActionExecutor(dry_run_actions=True, sleep=lambda _seconds: None),
                config=AgentConfig(trace_dir=Path(directory), dry_run_actions=True),
                observer=SequenceObserver(
                    [
                        observation("before"),
                        observation("after"),
                        observation("done"),
                    ]
                ),
            )

            result = runner.run("open Finder")
            events = load_trace_events(Path(directory) / "trace.jsonl")
            action_event = next(event for event in events if event["event"] == "action")
            final_payload = json.loads(Path(result.final_path).read_text(encoding="utf-8"))

        self.assertTrue(trace_event_schema_ok(action_event))
        self.assertIn("before_observation", action_event)
        self.assertIn("after_observation", action_event)
        self.assertIn("planner_prompt", action_event)
        self.assertIn("planner_response", action_event)
        self.assertIn("artifacts", final_payload)
        self.assertEqual(final_payload["status"], "success")

    def test_failure_trace_has_retry_and_final_reason(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = AgentRunner(
                planner=LLMPlanner(FakePlannerProvider(responses=["not json", "still bad", "bad", "no"])),
                action_executor=ActionExecutor(dry_run_actions=True),
                config=AgentConfig(trace_dir=Path(directory), retry_limit=3),
                observer=SequenceObserver(
                    [
                        observation("one"),
                        observation("two"),
                        observation("three"),
                        observation("four"),
                    ]
                ),
            )

            result = runner.run("fail")
            events = load_trace_events(Path(directory) / "trace.jsonl")
            retry_events = [event for event in events if event["event"] == "retry"]
            final_event = events[-1]

        self.assertEqual(result.status, "failed")
        self.assertTrue(retry_events)
        self.assertTrue(all(trace_event_schema_ok(event) for event in retry_events))
        self.assertTrue(trace_event_schema_ok(final_event))
        self.assertIn("retry limit exceeded", final_event["reason"])


if __name__ == "__main__":
    unittest.main()
