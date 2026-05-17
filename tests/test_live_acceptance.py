from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from pointerflow.env import EnvFileError, load_env_file
from scripts.run_live_acceptance import (
    CheckResult,
    CommandResult,
    build_report,
    blocked_requirements,
    check_input_event_access,
    check_llm_provider,
    check_observe,
    check_planner_smoke,
    exit_code_for_report,
    preflight_ready,
    run_scenarios,
    selected_scenarios,
    scenario_check,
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

    def test_input_event_access_passes_when_trust_flags_are_true(self) -> None:
        result = check_input_event_access(
            python="python",
            runner=lambda _command, _timeout: fake_result(
                '{"accessibility_trusted": true, "event_posting_allowed": true}\n'
            ),
            timeout=1,
        )

        self.assertEqual(result.status, "pass")

    def test_input_event_access_fails_when_trust_flags_are_false(self) -> None:
        result = check_input_event_access(
            python="python",
            runner=lambda _command, _timeout: fake_result(
                '{"accessibility_trusted": false, "event_posting_allowed": false}\n',
                returncode=1,
            ),
            timeout=1,
        )

        self.assertEqual(result.status, "fail")

    def test_llm_provider_command_is_valid_python(self) -> None:
        captured = {}

        def runner(command, _timeout):
            captured["snippet"] = command[2]
            compile(command[2], "<live-acceptance-llm-check>", "exec")
            return fake_result("openai:model\n")

        result = check_llm_provider(python="python", runner=runner, timeout=1)

        self.assertEqual(result.status, "pass")
        self.assertIn("load_provider_from_env", captured["snippet"])

    def test_planner_smoke_skips_without_provider(self) -> None:
        result = check_planner_smoke(
            python="python",
            runner=lambda _command, _timeout: fake_result(),
            timeout=1,
            planner_timeout=1,
            provider_check=CheckResult("llm_provider", "fail", "missing"),
        )

        self.assertEqual(result.status, "skipped")

    def test_planner_smoke_passes_with_valid_action_output(self) -> None:
        output = json.dumps({"action": {"type": "done", "success": True, "reason": "ok"}})
        result = check_planner_smoke(
            python="python",
            runner=lambda _command, _timeout: fake_result(output),
            timeout=1,
            planner_timeout=1,
            provider_check=CheckResult("llm_provider", "pass", "ok"),
        )

        self.assertEqual(result.status, "pass")

    def test_planner_smoke_uses_preflight_timeout_budget(self) -> None:
        captured = {}
        output = json.dumps({"action": {"type": "done", "success": True, "reason": "ok"}})

        def runner(command, _timeout):
            captured["snippet"] = command[2]
            return fake_result(output)

        result = check_planner_smoke(
            python="python",
            runner=runner,
            timeout=60,
            planner_timeout=120,
            provider_check=CheckResult("llm_provider", "pass", "ok"),
        )

        self.assertEqual(result.status, "pass")
        self.assertIn("timeout=120", captured["snippet"])

    def test_planner_smoke_fails_with_malformed_output(self) -> None:
        result = check_planner_smoke(
            python="python",
            runner=lambda _command, _timeout: fake_result("not json"),
            timeout=1,
            planner_timeout=1,
            provider_check=CheckResult("llm_provider", "pass", "ok"),
        )

        self.assertEqual(result.status, "fail")

    def test_preflight_ready_requires_all_live_dependencies(self) -> None:
        preflight = [
            CheckResult("python_runtime", "pass", ""),
            CheckResult("input_event_access", "pass", ""),
            CheckResult("llm_provider", "pass", ""),
            CheckResult("planner_smoke", "pass", ""),
            CheckResult("accessibility_observe", "pass", ""),
            CheckResult("screenshot_observe", "fail", ""),
        ]

        self.assertFalse(preflight_ready(preflight))

    def test_scenarios_pending_without_execute(self) -> None:
        scenarios = run_scenarios(
            python="python",
            execute=False,
            dry_run_actions=False,
            scenario_names=None,
            planner_timeout=None,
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
            CheckResult("input_event_access", "pass", ""),
            CheckResult("llm_provider", "pass", ""),
            CheckResult("planner_smoke", "pass", ""),
            CheckResult("accessibility_observe", "pass", ""),
            CheckResult("screenshot_observe", "pass", ""),
        ]
        scenarios = [CheckResult("finder_downloads", "pending", "")]
        report = build_report(
            started_at=datetime(2026, 5, 17, tzinfo=timezone.utc),
            python="python",
            execute=False,
            dry_run_actions=False,
            scenario_names=None,
            env_file=None,
            scenario_timeout=300,
            planner_timeout=120,
            preflight=preflight,
            scenarios=scenarios,
        )

        self.assertTrue(report["live_acceptance_ready"])
        self.assertFalse(report["live_acceptance_ok"])
        self.assertEqual(report["blocked_requirements"], [])
        self.assertFalse(report["env_file_loaded"])
        self.assertEqual(report["scenario_timeout_seconds"], 300)
        self.assertEqual(report["planner_timeout_seconds"], 120)

    def test_selected_scenarios_filters_by_name(self) -> None:
        scenarios = selected_scenarios(["finder_downloads"])

        self.assertEqual([scenario["name"] for scenario in scenarios], ["finder_downloads"])

    def test_run_scenarios_limits_pending_selection(self) -> None:
        scenarios = run_scenarios(
            python="python",
            execute=False,
            dry_run_actions=False,
            scenario_names=["file_picker_tmp"],
            planner_timeout=None,
            runner=lambda _command, _timeout: fake_result(),
            timeout=1,
            started_at=datetime(2026, 5, 17, tzinfo=timezone.utc),
            preflight=[],
        )

        self.assertEqual([result.name for result in scenarios], ["file_picker_tmp"])

    def test_load_env_file_reads_key_values_without_committing_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            env_path = Path(temp_dir) / "live.env"
            env_path.write_text(
                "\n".join(
                    [
                        "# local provider config",
                        "POINTERFLOW_LLM_PROVIDER=openai",
                        "POINTERFLOW_LLM_MODEL='gpt-test'",
                        'OPENAI_API_KEY="secret"',
                    ]
                ),
                encoding="utf-8",
            )

            values = load_env_file(str(env_path))

        self.assertEqual(values["POINTERFLOW_LLM_PROVIDER"], "openai")
        self.assertEqual(values["POINTERFLOW_LLM_MODEL"], "gpt-test")
        self.assertEqual(values["OPENAI_API_KEY"], "secret")

    def test_load_env_file_rejects_malformed_lines(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            env_path = Path(temp_dir) / "live.env"
            env_path.write_text("POINTERFLOW_LLM_PROVIDER\n", encoding="utf-8")

            with self.assertRaises(EnvFileError):
                load_env_file(str(env_path))

    def test_trim_output_caps_large_ax_snapshots(self) -> None:
        trimmed = trim_output("x" * 5000)

        self.assertLess(len(trimmed), 4100)
        self.assertIn("truncated", trimmed)

    def test_blocked_requirements_include_remedies(self) -> None:
        blocked = blocked_requirements(
            [
                CheckResult("llm_provider", "fail", "missing env"),
                CheckResult("accessibility_observe", "pass", "ok"),
            ]
        )

        self.assertEqual(blocked[0]["name"], "llm_provider")
        self.assertIn("POINTERFLOW_LLM_PROVIDER", blocked[0]["remedy"])

    def test_preflight_exit_code_passes_when_ready_without_execution(self) -> None:
        report = {
            "execute": False,
            "live_acceptance_ready": True,
            "live_acceptance_ok": False,
        }

        self.assertEqual(exit_code_for_report(report), 0)

    def test_execute_exit_code_requires_live_acceptance_ok(self) -> None:
        report = {
            "execute": True,
            "live_acceptance_ready": True,
            "live_acceptance_ok": False,
        }

        self.assertEqual(exit_code_for_report(report), 1)

    def test_scenario_check_requires_trace_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            result = scenario_check(
                "finder_downloads",
                fake_result(returncode=0),
                trace_dir=Path(temp_dir),
            )

        self.assertEqual(result.status, "fail")
        self.assertIn("final.json", result.reason)

    def test_scenario_check_passes_with_success_final_and_trace(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            trace_dir = Path(temp_dir)
            (trace_dir / "trace.jsonl").write_text('{"event": "final"}\n', encoding="utf-8")
            (trace_dir / "final.json").write_text(
                json.dumps({"status": "success", "reason": "done"}),
                encoding="utf-8",
            )

            result = scenario_check(
                "finder_downloads",
                fake_result(returncode=0),
                trace_dir=trace_dir,
            )

        self.assertEqual(result.status, "pass")
        self.assertIn("trace_jsonl", result.artifacts)


if __name__ == "__main__":
    unittest.main()
