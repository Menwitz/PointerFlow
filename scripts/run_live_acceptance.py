from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Sequence

from pointerflow.env import EnvFileError, load_env_file


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = PROJECT_ROOT / "reports" / "agent" / "live_acceptance" / "latest.json"
OUTPUT_LIMIT = 4000

LIVE_SCENARIOS = [
    {
        "name": "finder_downloads",
        "task": "open Finder and go to Downloads",
    },
    {
        "name": "safe_folder_rename",
        "task": "create a folder named PointerFlow Test in /tmp and rename it PointerFlow Done",
    },
    {
        "name": "system_settings_displays",
        "task": "open System Settings and navigate to Displays without changing anything",
    },
    {
        "name": "finder_menu_new_window",
        "task": "open Finder, use the menu bar to open a new window, then close it",
    },
    {
        "name": "file_picker_tmp",
        "task": "use a file picker in a test app flow and choose a file from /tmp",
    },
]


@dataclass(frozen=True)
class CommandResult:
    """Captured subprocess result for a preflight or live scenario command."""

    command: list[str]
    returncode: int
    stdout: str
    stderr: str
    duration_seconds: float


@dataclass(frozen=True)
class CheckResult:
    """Serializable status record written to the live acceptance report."""

    name: str
    status: str
    reason: str
    command: list[str] = field(default_factory=list)
    returncode: int | None = None
    duration_seconds: float | None = None
    stdout: str = ""
    stderr: str = ""
    artifacts: dict[str, str] = field(default_factory=dict)


Runner = Callable[[Sequence[str], float], CommandResult]


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        env_updates = load_env_file(args.env_file) if args.env_file else {}
    except EnvFileError as error:
        raise SystemExit(str(error)) from error
    if env_updates:
        os.environ.update(env_updates)

    python = str(Path(args.python).expanduser()) if args.python else sys.executable
    started_at = datetime.now(timezone.utc)
    runner = subprocess_runner

    planner_timeout = args.planner_timeout or max(1.0, args.timeout - 5.0)
    preflight = run_preflight(
        python=python,
        runner=runner,
        timeout=args.timeout,
        planner_timeout=planner_timeout,
    )
    scenario_results = run_scenarios(
        python=python,
        execute=args.execute,
        dry_run_actions=args.dry_run_actions,
        scenario_names=args.scenario,
        planner_timeout=args.planner_timeout,
        runner=runner,
        timeout=args.scenario_timeout,
        started_at=started_at,
        preflight=preflight,
    )
    report = build_report(
        started_at=started_at,
        python=python,
        execute=args.execute,
        dry_run_actions=args.dry_run_actions,
        scenario_names=args.scenario,
        env_file=args.env_file,
        scenario_timeout=args.scenario_timeout,
        planner_timeout=args.planner_timeout,
        preflight=preflight,
        scenarios=scenario_results,
    )
    REPORT_PATH.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print_summary(report)
    return exit_code_for_report(report)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run PointerFlow V2 live acceptance preflight and optional real desktop scenarios.",
    )
    parser.add_argument("--python", default=sys.executable, help="Python interpreter used to run pointerflow")
    parser.add_argument("--timeout", type=float, default=60.0, help="timeout per preflight command")
    parser.add_argument(
        "--scenario-timeout",
        type=float,
        default=300.0,
        help="timeout per executed live scenario",
    )
    parser.add_argument(
        "--planner-timeout",
        type=float,
        default=None,
        help="timeout for each planner model call; defaults to preflight timeout minus five seconds",
    )
    parser.add_argument(
        "--env-file",
        default=None,
        help="load provider environment variables from a local KEY=value file before running checks",
    )
    parser.add_argument(
        "--scenario",
        action="append",
        choices=[scenario["name"] for scenario in LIVE_SCENARIOS],
        help="run only the named live scenario; repeat to select multiple scenarios",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="run the live macOS agent scenarios after preflight passes",
    )
    parser.add_argument(
        "--dry-run-actions",
        action="store_true",
        help="pass --dry-run-actions to live scenario agent runs",
    )
    return parser.parse_args(argv)


def run_preflight(*, python: str, runner: Runner, timeout: float, planner_timeout: float) -> list[CheckResult]:
    llm_provider = check_llm_provider(python=python, runner=runner, timeout=timeout)
    checks = [
        check_python_runtime(python=python, runner=runner, timeout=timeout),
        check_input_event_access(python=python, runner=runner, timeout=timeout),
        llm_provider,
        check_planner_smoke(
            python=python,
            runner=runner,
            timeout=timeout,
            planner_timeout=planner_timeout,
            provider_check=llm_provider,
        ),
        check_observe(python=python, runner=runner, timeout=timeout, screenshot=False),
        check_observe(python=python, runner=runner, timeout=timeout, screenshot=True),
    ]
    return checks


def check_python_runtime(*, python: str, runner: Runner, timeout: float) -> CheckResult:
    command = [
        python,
        "-c",
        (
            "import sys; "
            "print(sys.version); "
            "import AppKit, Quartz, ApplicationServices; "
            "print('pyobjc live deps ok')"
        ),
    ]
    result = runner(command, timeout)
    status = "pass" if result.returncode == 0 else "fail"
    reason = "Python and PyObjC live dependencies are available" if status == "pass" else "Python/PyObjC live dependency check failed"
    return command_check("python_runtime", status, reason, result)


def check_input_event_access(*, python: str, runner: Runner, timeout: float) -> CheckResult:
    command = [
        python,
        "-c",
        (
            "import json; "
            "import ApplicationServices, Quartz; "
            "payload = {"
            "'accessibility_trusted': bool(ApplicationServices.AXIsProcessTrusted()), "
            "'event_posting_allowed': bool(Quartz.CGPreflightPostEventAccess())"
            "}; "
            "print(json.dumps(payload, sort_keys=True)); "
            "raise SystemExit(0 if payload['accessibility_trusted'] and payload['event_posting_allowed'] else 1)"
        ),
    ]
    result = runner(command, timeout)
    if result.returncode == 0:
        return command_check(
            "input_event_access",
            "pass",
            "Accessibility and input-event posting are allowed",
            result,
        )
    return command_check(
        "input_event_access",
        "fail",
        "Accessibility or input-event posting permission is not available",
        result,
    )


def check_llm_provider(*, python: str, runner: Runner, timeout: float) -> CheckResult:
    command = [
        python,
        "-c",
        (
            "from pointerflow.llm import load_provider_from_env; "
            "import sys; "
            "provider = load_provider_from_env(); "
            "name = getattr(provider, 'name', ''); "
            "sys.exit('fake provider is for tests only and is not valid for live acceptance') if name == 'fake' else None; "
            "print(f'{provider.name}:{provider.model}')"
        ),
    ]
    result = runner(command, timeout)
    status = "pass" if result.returncode == 0 else "fail"
    if status == "pass":
        reason = "LLM planner provider is configured"
    elif "fake provider" in f"{result.stdout}\n{result.stderr}":
        reason = "fake planner provider is not valid for live acceptance"
    else:
        reason = "LLM planner provider is not configured"
    return command_check("llm_provider", status, reason, result)


def check_planner_smoke(
    *,
    python: str,
    runner: Runner,
    timeout: float,
    planner_timeout: float,
    provider_check: CheckResult,
) -> CheckResult:
    if provider_check.status != "pass":
        return CheckResult(
            name="planner_smoke",
            status="skipped",
            reason="LLM provider must be configured before planner smoke can run",
        )

    command = [
        python,
        "-c",
        (
            "import json; "
            "from pointerflow.llm import LLMPlanner, PlannerRequest, load_provider_from_env; "
            "observation = {'app': {'name': 'PointerFlow Smoke'}, 'window': {}, 'controls': [], 'errors': []}; "
            "request = PlannerRequest(task='Return a done action with success true and reason planner smoke passed. Do not interact with the desktop.', observation=observation); "
            f"decision = LLMPlanner(provider=load_provider_from_env(), timeout={planner_timeout!r}).plan(request); "
            "print(json.dumps(decision.as_dict(), sort_keys=True))"
        ),
    ]
    result = runner(command, timeout)
    if result.returncode != 0:
        return command_check("planner_smoke", "fail", "configured planner did not return one valid action", result)

    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        return command_check("planner_smoke", "fail", "planner smoke output was not JSON", result)

    action = payload.get("action") if isinstance(payload, dict) else None
    if isinstance(action, dict) and isinstance(action.get("type"), str):
        return command_check("planner_smoke", "pass", "configured planner returned one valid action", result)
    return command_check("planner_smoke", "fail", "planner smoke output did not include an action", result)


def check_observe(*, python: str, runner: Runner, timeout: float, screenshot: bool) -> CheckResult:
    command = [python, "-m", "pointerflow.cli", "observe", "--json"]
    name = "screenshot_observe" if screenshot else "accessibility_observe"
    if screenshot:
        command.insert(-1, "--screenshot")

    result = runner(command, timeout)
    if result.returncode != 0:
        return command_check(name, "fail", "observe command failed", result)

    try:
        observation = json.loads(result.stdout)
    except json.JSONDecodeError:
        return command_check(name, "fail", "observe command did not return JSON", result)

    if screenshot:
        screenshot_path = observation.get("screenshot_path")
        if screenshot_path:
            return command_check(
                name,
                "pass",
                "screenshot capture succeeded",
                result,
                artifacts={"screenshot_path": str(screenshot_path)},
            )
        errors = "; ".join(str(error) for error in observation.get("errors", []))
        reason = errors or "screenshot capture returned no screenshot_path"
        return command_check(name, "fail", reason, result)

    app = observation.get("app") or {}
    controls = observation.get("controls")
    if app.get("name") and isinstance(controls, list):
        return command_check(
            name,
            "pass",
            f"observed focused app {app.get('name')}",
            result,
        )
    return command_check(name, "fail", "AX observation did not include focused app and controls", result)


def run_scenarios(
    *,
    python: str,
    execute: bool,
    dry_run_actions: bool,
    scenario_names: Sequence[str] | None,
    planner_timeout: float | None,
    runner: Runner,
    timeout: float,
    started_at: datetime,
    preflight: Sequence[CheckResult],
) -> list[CheckResult]:
    scenarios = selected_scenarios(scenario_names)
    if not execute:
        return [
            CheckResult(
                name=scenario["name"],
                status="pending",
                reason="run with --execute after preflight passes",
            )
            for scenario in scenarios
        ]

    if not preflight_ready(preflight):
        return [
            CheckResult(
                name=scenario["name"],
                status="skipped",
                reason="preflight failed",
            )
            for scenario in scenarios
        ]

    run_root = PROJECT_ROOT / "reports" / "agent" / "live_acceptance" / started_at.strftime("%Y%m%dT%H%M%SZ")
    results = []
    for scenario in scenarios:
        trace_dir = run_root / scenario["name"]
        command = [
            python,
            "-m",
            "pointerflow.cli",
            "agent",
            scenario["task"],
            "--trace-dir",
            str(trace_dir),
        ]
        if dry_run_actions:
            command.append("--dry-run-actions")
        if planner_timeout is not None:
            command.extend(["--planner-timeout", str(planner_timeout)])
        result = runner(command, timeout)
        results.append(
            scenario_check(
                scenario["name"],
                result,
                trace_dir=trace_dir,
            )
        )
    return results


def build_report(
    *,
    started_at: datetime,
    python: str,
    execute: bool,
    dry_run_actions: bool,
    scenario_names: Sequence[str] | None,
    env_file: str | None,
    scenario_timeout: float,
    planner_timeout: float | None,
    preflight: Sequence[CheckResult],
    scenarios: Sequence[CheckResult],
) -> dict[str, object]:
    preflight_ready_value = preflight_ready(preflight)
    scenarios_ok = all(result.status == "pass" for result in scenarios) if execute else False
    return {
        "started_at": started_at.isoformat(),
        "project_root": str(PROJECT_ROOT),
        "python": python,
        "execute": execute,
        "dry_run_actions": dry_run_actions,
        "selected_scenarios": list(scenario_names or []),
        "env_file_loaded": env_file is not None,
        "scenario_timeout_seconds": scenario_timeout,
        "planner_timeout_seconds": planner_timeout,
        "live_acceptance_ready": preflight_ready_value,
        "live_acceptance_ok": preflight_ready_value and scenarios_ok,
        "blocked_requirements": blocked_requirements(preflight),
        "preflight": [asdict(result) for result in preflight],
        "scenarios": [asdict(result) for result in scenarios],
    }


def selected_scenarios(scenario_names: Sequence[str] | None) -> list[dict[str, str]]:
    if not scenario_names:
        return list(LIVE_SCENARIOS)
    requested = set(scenario_names)
    return [scenario for scenario in LIVE_SCENARIOS if scenario["name"] in requested]


def preflight_ready(preflight: Sequence[CheckResult]) -> bool:
    required = {
        "python_runtime",
        "input_event_access",
        "llm_provider",
        "planner_smoke",
        "accessibility_observe",
        "screenshot_observe",
    }
    passed = {result.name for result in preflight if result.status == "pass"}
    return required.issubset(passed)


def blocked_requirements(preflight: Sequence[CheckResult]) -> list[dict[str, str]]:
    remedies = {
        "python_runtime": "Use Python 3.11+ and run `python -m pip install -e .` so PyObjC ApplicationServices and Quartz are installed.",
        "input_event_access": "Grant Accessibility permission to the terminal or Codex app running PointerFlow, then restart that app.",
        "llm_provider": "Set POINTERFLOW_LLM_PROVIDER, POINTERFLOW_LLM_MODEL, and the provider API key. The fake provider is not valid for live acceptance.",
        "planner_smoke": "Fix provider credentials, network access, model name, or planner response formatting before running live scenarios.",
        "accessibility_observe": "Grant Accessibility permission to the terminal or Codex app running PointerFlow, then restart that app.",
        "screenshot_observe": "Grant Screen Recording permission to the terminal or Codex app running PointerFlow, then restart that app.",
    }
    return [
        {
            "name": result.name,
            "reason": result.reason,
            "remedy": remedies.get(result.name, "Resolve the failing preflight check and rerun live acceptance."),
        }
        for result in preflight
        if result.status != "pass"
    ]


def scenario_check(name: str, result: CommandResult, *, trace_dir: Path) -> CheckResult:
    artifacts = {
        "trace_dir": str(trace_dir),
        "final_json": str(trace_dir / "final.json"),
        "trace_jsonl": str(trace_dir / "trace.jsonl"),
    }
    if result.returncode != 0:
        return command_check(name, "fail", "scenario command failed", result, artifacts=artifacts)

    final_path = trace_dir / "final.json"
    trace_path = trace_dir / "trace.jsonl"
    if not final_path.exists() or not trace_path.exists():
        return command_check(name, "fail", "scenario did not write final.json and trace.jsonl", result, artifacts=artifacts)

    try:
        final = json.loads(final_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return command_check(name, "fail", "scenario final.json is unreadable", result, artifacts=artifacts)

    if final.get("status") != "success":
        reason = str(final.get("reason") or "scenario final status was not success")
        return command_check(name, "fail", reason, result, artifacts=artifacts)

    return command_check(name, "pass", "scenario completed with trace artifacts", result, artifacts=artifacts)


def exit_code_for_report(report: dict[str, object]) -> int:
    if report["execute"]:
        return 0 if report["live_acceptance_ok"] else 1
    return 0 if report["live_acceptance_ready"] else 1


def command_check(
    name: str,
    status: str,
    reason: str,
    result: CommandResult,
    *,
    artifacts: dict[str, str] | None = None,
) -> CheckResult:
    return CheckResult(
        name=name,
        status=status,
        reason=reason,
        command=result.command,
        returncode=result.returncode,
        duration_seconds=result.duration_seconds,
        stdout=trim_output(result.stdout),
        stderr=trim_output(result.stderr),
        artifacts=artifacts or {},
    )


def subprocess_runner(command: Sequence[str], timeout: float) -> CommandResult:
    started = time.monotonic()
    try:
        completed = subprocess.run(
            list(command),
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return CommandResult(
            command=list(command),
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
            duration_seconds=round(time.monotonic() - started, 3),
        )
    except subprocess.TimeoutExpired as error:
        return CommandResult(
            command=list(command),
            returncode=124,
            stdout=error.stdout or "",
            stderr=(error.stderr or "") + f"\nTimed out after {timeout} seconds",
            duration_seconds=round(time.monotonic() - started, 3),
        )


def trim_output(output: str) -> str:
    if len(output) <= OUTPUT_LIMIT:
        return output
    return output[:OUTPUT_LIMIT] + "\n...[truncated]"


def print_summary(report: dict[str, object]) -> None:
    print(f"report: {REPORT_PATH}")
    print(f"preflight: {'ready' if report['live_acceptance_ready'] else 'blocked'}")
    for result in report["preflight"]:
        print(f"{result['name']}: {result['status']} - {result['reason']}")
    for blocked in report["blocked_requirements"]:
        print(f"blocked: {blocked['name']} - {blocked['remedy']}")
    if report["execute"]:
        print(f"live acceptance: {'ok' if report['live_acceptance_ok'] else 'failed'}")
        for result in report["scenarios"]:
            print(f"{result['name']}: {result['status']} - {result['reason']}")
    else:
        print("live acceptance: pending -- rerun with --execute after preflight passes")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\ninterrupted by Ctrl+C")
        raise SystemExit(130)
