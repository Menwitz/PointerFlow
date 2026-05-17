from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = PROJECT_ROOT / "reports" / "checks" / "latest.json"
PLOT_PATH = PROJECT_ROOT / "reports" / "checks" / "path.svg"
PROFILE_COMPARISON_PATH = PROJECT_ROOT / "reports" / "checks" / "profile-comparison.svg"
DRY_RUN_JSON_PATH = PROJECT_ROOT / "reports" / "checks" / "path.json"
AUTONOMY_STEP_NAMES = {
    "action_primitive_tests",
    "perception_fixture_tests",
    "planner_parser_tests",
    "agent_loop_tests",
    "memory_tests",
    "trace_schema_tests",
    "mocked_skill_tests",
}


def main() -> int:
    prepare_output_dirs()
    report = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "project_root": str(PROJECT_ROOT),
        "steps": [],
    }

    steps = [
        (
            "python_compile",
            [
                sys.executable,
                "-m",
                "py_compile",
                "human_mouse.py",
                "pointerflow/agent.py",
                "pointerflow/__init__.py",
                "pointerflow/actions.py",
                "pointerflow/config.py",
                "pointerflow/cli.py",
                "pointerflow/env.py",
                "pointerflow/idle.py",
                "pointerflow/llm.py",
                "pointerflow/macos_events.py",
                "pointerflow/memory.py",
                "pointerflow/motion.py",
                "pointerflow/motion_quality.py",
                "pointerflow/navigation.py",
                "pointerflow/pdf_export.py",
                "pointerflow/perception.py",
                "pointerflow/plotting.py",
                "pointerflow/trace.py",
                "motion.py",
                "idle.py",
                "motion_quality.py",
                "plotting.py",
                "macos_events.py",
                "tests/test_agent.py",
                "tests/__init__.py",
                "tests/test_motion.py",
                "tests/test_actions.py",
                "tests/test_idle.py",
                "tests/test_llm.py",
                "tests/test_live_acceptance.py",
                "tests/test_memory.py",
                "tests/test_motion_quality.py",
                "tests/test_navigation.py",
                "tests/test_perception.py",
                "tests/test_targeting.py",
                "tests/test_trace.py",
                "tests/test_cli.py",
                "tests/test_config.py",
                "tests/test_env.py",
                "tests/test_plotting.py",
                "tests/test_fixtures.py",
                "tests/test_run_checks.py",
                "tests/test_quality_report.py",
                "tests/test_pdf_export.py",
                "scripts/check_package_metadata.py",
                "scripts/run_live_acceptance.py",
                "scripts/run_checks.py",
                "scripts/write_quality_report.py",
            ],
        ),
        ("unit_tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests"]),
        (
            "action_primitive_tests",
            [sys.executable, "-m", "unittest", "tests.test_actions"],
        ),
        (
            "perception_fixture_tests",
            [sys.executable, "-m", "unittest", "tests.test_perception"],
        ),
        (
            "planner_parser_tests",
            [sys.executable, "-m", "unittest", "tests.test_llm"],
        ),
        (
            "agent_loop_tests",
            [sys.executable, "-m", "unittest", "tests.test_agent"],
        ),
        (
            "memory_tests",
            [sys.executable, "-m", "unittest", "tests.test_memory"],
        ),
        (
            "trace_schema_tests",
            [sys.executable, "-m", "unittest", "tests.test_trace"],
        ),
        (
            "mocked_skill_tests",
            [sys.executable, "-m", "unittest", "tests.test_navigation"],
        ),
        (
            "pointerflow_help",
            [sys.executable, "-m", "pointerflow.cli", "--help"],
        ),
        (
            "package_metadata",
            [sys.executable, "scripts/check_package_metadata.py"],
        ),
        (
            "motion_quality_report",
            [sys.executable, "scripts/write_quality_report.py"],
        ),
        (
            "dry_run",
            [
                sys.executable,
                "-m",
                "pointerflow.cli",
                "dry-run",
                "--format",
                "csv",
                "--start",
                "120,400",
                "--target",
                "900,240",
                "--bounds",
                "0,0,1440,900",
                "--profile",
                "normal",
                "--seed",
                "42",
            ],
        ),
        (
            "config_dry_run",
            [
                sys.executable,
                "-m",
                "pointerflow.cli",
                "dry-run",
                "--start",
                "120,400",
                "--target",
                "900,240",
                "--bounds",
                "0,0,1440,900",
                "--config",
                "examples/pointerflow.toml",
                "--profile",
                "careful",
                "--seed",
                "42",
            ],
        ),
        (
            "config_override_dry_run",
            [
                sys.executable,
                "-m",
                "pointerflow.cli",
                "dry-run",
                "--start",
                "120,400",
                "--target",
                "900,240",
                "--bounds",
                "0,0,1440,900",
                "--config",
                "examples/override-normal.toml",
                "--profile",
                "normal",
                "--seed",
                "42",
            ],
        ),
        (
            "json_dry_run",
            [
                sys.executable,
                "-m",
                "pointerflow.cli",
                "dry-run",
                "--format",
                "json",
                "--start",
                "120,400",
                "--target",
                "900,240",
                "--bounds",
                "0,0,1440,900",
                "--profile",
                "normal",
                "--seed",
                "42",
            ],
        ),
        (
            "json_dry_run_file",
            [
                sys.executable,
                "-m",
                "pointerflow.cli",
                "dry-run",
                "--format",
                "json",
                "--start",
                "120,400",
                "--target",
                "900,240",
                "--bounds",
                "0,0,1440,900",
                "--profile",
                "normal",
                "--seed",
                "42",
                "--output",
                str(DRY_RUN_JSON_PATH),
            ],
        ),
        (
            "plot_report",
            [
                sys.executable,
                "-m",
                "pointerflow.cli",
                "plot",
                "--start",
                "120,400",
                "--target",
                "900,240",
                "--bounds",
                "0,0,1440,900",
                "--profile",
                "normal",
                "--seed",
                "42",
                "--output",
                str(PLOT_PATH),
            ],
        ),
        (
            "plot_pdf_report",
            [
                sys.executable,
                "-m",
                "pointerflow.cli",
                "plot",
                "--start",
                "120,400",
                "--target",
                "900,240",
                "--bounds",
                "0,0,1440,900",
                "--profile",
                "normal",
                "--seed",
                "42",
                "--output",
                str(PLOT_PATH),
                "--export",
                "pdf",
            ],
        ),
        (
            "profile_comparison_report",
            [
                sys.executable,
                "-m",
                "pointerflow.cli",
                "compare",
                "--profiles",
                "subtle,normal,exaggerated",
                "--start",
                "120,400",
                "--target",
                "900,240",
                "--bounds",
                "0,0,1440,900",
                "--seed",
                "42",
                "--output",
                str(PROFILE_COMPARISON_PATH),
            ],
        ),
        (
            "swift_build_check",
            ["swiftc", "legacy/mouse_mover.swift", "-o", "/tmp/mouse_mover_build_check"],
        ),
    ]

    success = True
    for name, command in steps:
        step_result = run_step(name, command)
        report["steps"].append(step_result)
        success = success and step_result["returncode"] == 0
        print_step_summary(step_result)

        if not success:
            break

    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["ok"] = success
    report["summary"] = build_summary(report["steps"], success)
    write_report(report)
    return 0 if success else 1


def prepare_output_dirs() -> None:
    # Keep release-gate artifacts in the ignored reports tree so failed checks
    # can be inspected without polluting tracked files.
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)


def build_summary(
    steps: list[dict[str, object]],
    success: bool,
) -> dict[str, object]:
    failed_steps = [
        step["name"]
        for step in steps
        if step["returncode"] != 0
    ]
    passed_steps = len(steps) - len(failed_steps)
    step_names = [str(step["name"]) for step in steps]
    autonomy_steps = [name for name in step_names if name in AUTONOMY_STEP_NAMES]
    v1_steps = [name for name in step_names if name not in AUTONOMY_STEP_NAMES]
    return {
        "status": "ok" if success else "failed",
        "release_candidate_ok": success,
        "release_candidate_status": "ok" if success else "failed",
        "total_steps": len(steps),
        "passed_steps": passed_steps,
        "failed_steps": failed_steps,
        "autonomy_steps": autonomy_steps,
        "v1_steps": v1_steps,
        "artifact_paths": {
            "latest_report": str(REPORT_PATH),
            "motion_quality": str(PROJECT_ROOT / "reports" / "checks" / "motion_quality.json"),
            "dry_run_json": str(DRY_RUN_JSON_PATH),
            "plot_svg": str(PLOT_PATH),
            "profile_comparison_svg": str(PROFILE_COMPARISON_PATH),
        },
    }


def run_step(name: str, command: list[str]) -> dict[str, object]:
    started = time.perf_counter()
    completed = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )
    elapsed = time.perf_counter() - started

    # Capturing stdout and stderr in the report makes failed local checks
    # inspectable without rerunning the whole pipeline.
    return {
        "name": name,
        "command": command,
        "returncode": completed.returncode,
        "duration_seconds": round(elapsed, 3),
        "stdout": completed.stdout,
        "stderr": completed.stderr,
    }


def print_step_summary(step_result: dict[str, object]) -> None:
    status = "ok" if step_result["returncode"] == 0 else "failed"
    print(
        f"{step_result['name']}: {status} "
        f"({step_result['duration_seconds']}s)"
    )


def write_report(report: dict[str, object]) -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    summary = report["summary"]
    print(
        f"summary: release candidate {summary['release_candidate_status']} "
        f"({summary['passed_steps']}/{summary['total_steps']} steps passed)"
    )
    print(f"report: {REPORT_PATH}")


if __name__ == "__main__":
    raise SystemExit(main())
