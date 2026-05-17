from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from pointerflow.actions import ActionExecutor
from pointerflow.agent import AgentConfig, AgentRunner, _is_stale_observation, default_agent_trace_dir
from pointerflow.llm import FakePlannerProvider, LLMPlanner
from pointerflow.perception import AppSnapshot, ControlSnapshot, Observation, WindowSnapshot


class SequenceObserver:
    def __init__(self, observations):
        self.observations = list(observations)
        self.calls = 0

    def __call__(self):
        self.calls += 1
        if not self.observations:
            return observation(f"state-{self.calls}")
        return self.observations.pop(0)


class InterruptingObserver:
    def __call__(self):
        raise KeyboardInterrupt


class AgentLoopTests(unittest.TestCase):
    def runner(self, responses, observations, trace_dir, budget=300, retry_limit=3):
        return AgentRunner(
            planner=LLMPlanner(FakePlannerProvider(responses=list(responses))),
            action_executor=ActionExecutor(dry_run_actions=True, sleep=lambda _seconds: None),
            config=AgentConfig(
                budget=budget,
                retry_limit=retry_limit,
                trace_dir=Path(trace_dir),
                dry_run_actions=True,
            ),
            observer=SequenceObserver(observations),
            memory_retriever=lambda _task, _observation: [{"kind": "fixture"}],
        )

    def test_agent_completes_mocked_multi_step_task(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = self.runner(
                responses=[
                    '{"type": "open_app", "app": "Finder"}',
                    '{"type": "done", "success": true, "reason": "Finder is open"}',
                ],
                observations=[
                    observation("before"),
                    observation("after-open"),
                    observation("before-done"),
                ],
                trace_dir=directory,
            )

            result = runner.run("open Finder")
            final_payload = json.loads(Path(result.final_path).read_text(encoding="utf-8"))
            trace_lines = Path(directory, "trace.jsonl").read_text(encoding="utf-8").splitlines()

        self.assertEqual(result.status, "success")
        self.assertEqual(result.action_count, 1)
        self.assertEqual(final_payload["reason"], "Finder is open")
        self.assertTrue(any('"event": "action"' in line for line in trace_lines))
        self.assertTrue(any('"event": "done"' in line for line in trace_lines))

    def test_agent_stops_after_configured_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = self.runner(
                responses=['{"type": "wait", "seconds": 0}'],
                observations=[observation("before"), observation("before")],
                trace_dir=directory,
                budget=1,
            )

            result = runner.run("wait forever")

        self.assertEqual(result.status, "failed")
        self.assertEqual(result.action_count, 1)
        self.assertIn("action budget exhausted", result.reason)

    def test_agent_default_budget_is_300(self):
        config = AgentConfig()

        self.assertEqual(config.budget, 300)

    def test_agent_retries_failed_planner_steps_up_to_three_times(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = self.runner(
                responses=[
                    "not json",
                    "still not json",
                    "bad again",
                    "nope",
                ],
                observations=[
                    observation("retry-1"),
                    observation("retry-2"),
                    observation("retry-3"),
                    observation("retry-4"),
                ],
                trace_dir=directory,
            )

            result = runner.run("bad planner")
            trace = Path(directory, "trace.jsonl").read_text(encoding="utf-8")

        self.assertEqual(result.status, "failed")
        self.assertEqual(result.retries, 4)
        self.assertIn('"retry": 3', trace)
        self.assertIn("retry limit exceeded", result.reason)

    def test_agent_final_report_keeps_total_retries_after_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = self.runner(
                responses=[
                    '{"type": "open_app", "app": "Finder"}',
                    '{"type": "open_app", "app": "Finder"}',
                    '{"type": "done", "success": true, "reason": "Recovered"}',
                ],
                observations=[
                    observation("same", captured_at="before-stale"),
                    observation("same", captured_at="after-stale"),
                    observation("same", captured_at="before-recovery"),
                    observation("changed", captured_at="after-recovery"),
                    observation("done"),
                ],
                trace_dir=directory,
            )

            result = runner.run("recover")
            final_payload = json.loads(Path(result.final_path).read_text(encoding="utf-8"))

        self.assertEqual(result.status, "success")
        self.assertEqual(result.action_count, 2)
        self.assertEqual(result.retries, 1)
        self.assertEqual(final_payload["retries"], 1)

    def test_agent_writes_final_report_on_failed_done(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = self.runner(
                responses=['{"type": "done", "success": false, "reason": "could not find target"}'],
                observations=[observation("done")],
                trace_dir=directory,
            )

            result = runner.run("impossible")
            final_payload = json.loads(Path(result.final_path).read_text(encoding="utf-8"))

        self.assertEqual(result.status, "failed")
        self.assertEqual(final_payload["reason"], "could not find target")

    def test_ctrl_c_exits_cleanly_with_final_report(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = AgentRunner(
                planner=LLMPlanner(FakePlannerProvider(responses=[])),
                action_executor=ActionExecutor(dry_run_actions=True),
                config=AgentConfig(trace_dir=Path(directory)),
                observer=InterruptingObserver(),
            )

            result = runner.run("stop")
            final_payload = json.loads(Path(result.final_path).read_text(encoding="utf-8"))

        self.assertEqual(result.status, "interrupted")
        self.assertEqual(final_payload["reason"], "interrupted by Ctrl+C")

    def test_default_trace_dir_uses_reports_agent_tree(self):
        trace_dir = default_agent_trace_dir()

        self.assertEqual(trace_dir.parts[0:2], ("reports", "agent"))

    def test_stale_detection_ignores_capture_artifact_metadata(self):
        before = observation("same", captured_at="before", screenshot_path="reports/a.png", errors=("old",))
        after = observation("same", captured_at="after", screenshot_path="reports/b.png", errors=("new",))

        self.assertTrue(_is_stale_observation(before, after))

    def test_stale_detection_compares_ui_state(self):
        before = observation("before")
        after = observation("after")

        self.assertFalse(_is_stale_observation(before, after))


def observation(label, captured_at="2026-05-17T00:00:00+00:00", screenshot_path=None, errors=()):
    return Observation(
        app=AppSnapshot(name="Finder", pid=42, bundle_id="com.apple.finder"),
        window=WindowSnapshot(title=label, bounds=(0.0, 0.0, 100.0, 100.0)),
        windows=(WindowSnapshot(title=label, bounds=(0.0, 0.0, 100.0, 100.0)),),
        controls=(
            ControlSnapshot(
                role="AXWindow",
                label=label,
                enabled=True,
                bounds=(0.0, 0.0, 100.0, 100.0),
                path="/0",
            ),
        ),
        screenshot_path=screenshot_path,
        errors=errors,
        captured_at=captured_at,
    )


if __name__ == "__main__":
    unittest.main()
