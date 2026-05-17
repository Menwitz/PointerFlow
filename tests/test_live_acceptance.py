from __future__ import annotations

from datetime import datetime, timezone
import json
import unittest

from scripts.run_live_acceptance import (
    CheckResult,
    CommandResult,
    build_report,
    check_observe,
    preflight_ready,
    run_scenarios,
    trim_output,
)


def fake_result(stdout: str = "", stderr: str = "", returncode: int = 0) -> CommandResult:
    return CommandResult(
        command=["python"],
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
        duration_seconds=0.01,
    )


class LiveAcceptanceTests(unittest.TestCase):
    def test_accessibility_observe_passes_with_app_and_controls(self) -> None:
        observation = {"app": {"name": "Finder"}, "controls": []}
        result = check_observe(
            python="python",
            runner=lambda _command, _timeout: fake_result(json.dumps(observation)),
            timeout=1,
            screenshot=False,
        )

        self.assertEqual(result.status, "pass")
        self.assertEqual(result.name, "accessibility_observe")

    def test_screenshot_observe_requires_screenshot_path(self) -> None:
        observation = {
            "app": {"name": "Finder"},
            "controls": [],
            "screenshot_path": None,
            "errors": ["Screen Recording permission missing"],
        }
        result = check_observe(
            python="python",
            runner=lambda _command, _timeout: fake_result(json.dumps(observation)),
            timeout=1,
            screenshot=True,
        )

        self.assertEqual(result.status, "fail")
        self.assertIn("Screen Recording", result.reason)

    def test_preflight_ready_requires_all_live_dependencies(self) -> None:
        preflight = [
            CheckResult("python_runtime", "pass", ""),
            CheckResult("llm_provider", "pass", ""),
            CheckResult("accessibility_observe", "pass", ""),
            CheckResult("screenshot_observe", "fail", ""),
        ]

        self.assertFalse(preflight_ready(preflight))

    def test_scenarios_pending_without_execute(self) -> None:
        scenarios = run_scenarios(
            python="python",
            execute=False,
            dry_run_actions=False,
            runner=lambda _command, _timeout: fake_result(),
            timeout=1,
            started_at=datetime(2026, 5, 17, tzinfo=timezone.utc),
            preflight=[],
        )

        self.assertTrue(scenarios)
        self.assertTrue(all(result.status == "pending" for result in scenarios))

    def test_build_report_distinguishes_ready_from_ok(self) -> None:
        preflight = [
            CheckResult("python_runtime", "pass", ""),
            CheckResult("llm_provider", "pass", ""),
            CheckResult("accessibility_observe", "pass", ""),
            CheckResult("screenshot_observe", "pass", ""),
        ]
        scenarios = [CheckResult("finder_downloads", "pending", "")]
        report = build_report(
            started_at=datetime(2026, 5, 17, tzinfo=timezone.utc),
            python="python",
            execute=False,
            dry_run_actions=False,
            preflight=preflight,
            scenarios=scenarios,
        )

        self.assertTrue(report["live_acceptance_ready"])
        self.assertFalse(report["live_acceptance_ok"])

    def test_trim_output_caps_large_ax_snapshots(self) -> None:
        trimmed = trim_output("x" * 5000)

        self.assertLess(len(trimmed), 4100)
        self.assertIn("truncated", trimmed)


if __name__ == "__main__":
    unittest.main()
