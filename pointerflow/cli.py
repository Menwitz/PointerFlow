"""Command-line implementation for PointerFlow."""

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from pointerflow.config import ConfigError, load_profiles
from pointerflow.idle import choose_idle_action
from pointerflow.motion import generate_human_path
from pointerflow.pdf_export import render_path_pdf, render_profile_comparison_pdf
from pointerflow.plotting import render_path_svg, render_profile_comparison_svg

SCREEN_MARGIN = 100
DEFAULT_BOUNDS = (0.0, 0.0, 1440.0, 900.0)
DEFAULT_START = (120.0, 400.0)
DEFAULT_TARGET = (900.0, 240.0)
DEFAULT_PLOT_FILENAME = "path.svg"
DEFAULT_PROFILE_COMPARISON_FILENAME = "profile-comparison.svg"
BRAND_NAME = "PointerFlow"
BRAND_DESCRIPTION = "generate, inspect, and replay natural macOS cursor motion"
ACCESSIBILITY_HELP = (
    "Real cursor replay requires PyObjC Quartz bindings and macOS Accessibility "
    "permission for the terminal or app running PointerFlow."
)


class RuntimeSafetyError(RuntimeError):
    """Raised when real cursor replay cannot safely access macOS events."""


class ReplayInputError(ValueError):
    """Raised when a saved replay file is missing or malformed."""


def random_target(bounds, margin, rng, target_region=None, avoid_region=None):
    target_bounds = _intersect_bounds(bounds, target_region or bounds)
    min_x, min_y, max_x, max_y = target_bounds
    width = max_x - min_x
    height = max_y - min_y

    # The margin keeps random targets away from display edges while still
    # shrinking safely on unusually small screens.
    safe_margin = min(margin, max(width / 2 - 1, 0), max(height / 2 - 1, 0))
    for _ in range(32):
        target = (
            rng.uniform(min_x + safe_margin, max_x - safe_margin),
            rng.uniform(min_y + safe_margin, max_y - safe_margin),
        )
        if avoid_region is None or not _point_in_bounds(target, avoid_region):
            return target

    return _nearest_region_edge(target, target_bounds, avoid_region)


def _intersect_bounds(bounds, region):
    min_x = max(bounds[0], region[0])
    min_y = max(bounds[1], region[1])
    max_x = min(bounds[2], region[2])
    max_y = min(bounds[3], region[3])
    if min_x >= max_x or min_y >= max_y:
        raise ValueError("target region must overlap the display bounds")
    return (min_x, min_y, max_x, max_y)


def _point_in_bounds(point, bounds):
    return bounds[0] <= point[0] <= bounds[2] and bounds[1] <= point[1] <= bounds[3]


def _nearest_region_edge(point, target_bounds, avoid_region):
    if avoid_region is None:
        return point

    candidates = [
        (avoid_region[0] - 1, point[1]),
        (avoid_region[2] + 1, point[1]),
        (point[0], avoid_region[1] - 1),
        (point[0], avoid_region[3] + 1),
    ]
    clamped = [_clamp_point(candidate, target_bounds) for candidate in candidates]
    outside = [
        candidate
        for candidate in clamped
        if not _point_in_bounds(candidate, avoid_region)
    ]
    return outside[0] if outside else _clamp_point(point, target_bounds)


def _clamp_point(point, bounds):
    return (
        min(max(point[0], bounds[0]), bounds[2]),
        min(max(point[1], bounds[1]), bounds[3]),
    )


def human_move(
    start_x,
    start_y,
    end_x,
    end_y,
    bounds,
    profile,
    event_poster,
    seed=None,
    overshoot_probability=None,
    hesitation_probability=None,
    speed_scale=1.0,
    profiles=None,
):
    path = generate_human_path(
        start=(start_x, start_y),
        end=(end_x, end_y),
        bounds=bounds,
        profile=profile,
        seed=seed,
        overshoot_probability=overshoot_probability,
        hesitation_probability=hesitation_probability,
        speed_scale=speed_scale,
        profiles=profiles,
    )

    for sample in path:
        event_poster(sample.x, sample.y)
        time.sleep(sample.delay)


def parse_point(value):
    try:
        x_text, y_text = value.split(",", 1)
        return (float(x_text), float(y_text))
    except ValueError as error:
        raise argparse.ArgumentTypeError("expected point format x,y") from error


def parse_bounds(value):
    try:
        parts = [float(part) for part in value.split(",")]
    except ValueError as error:
        raise argparse.ArgumentTypeError("expected numeric bounds") from error

    if len(parts) != 4:
        raise argparse.ArgumentTypeError("expected bounds format min_x,min_y,max_x,max_y")

    return tuple(parts)


def parse_positive_int(value):
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("expected a positive integer") from error

    if parsed <= 0:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return parsed


def parse_positive_float(value):
    try:
        parsed = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("expected a positive number") from error

    if parsed <= 0.0:
        raise argparse.ArgumentTypeError("expected a positive number")
    return parsed


def planner_timeout_from_args(args):
    if getattr(args, "planner_timeout", None) is not None:
        return args.planner_timeout
    raw_timeout = os.environ.get("POINTERFLOW_LLM_TIMEOUT", "").strip()
    if raw_timeout == "":
        return None
    try:
        timeout = float(raw_timeout)
    except ValueError as error:
        raise ConfigError("POINTERFLOW_LLM_TIMEOUT must be a positive number") from error
    if timeout <= 0.0:
        raise ConfigError("POINTERFLOW_LLM_TIMEOUT must be a positive number")
    return timeout


def parse_display_selector(value):
    normalized = value.lower()
    if normalized in {"main", "cursor", "all"}:
        return normalized

    try:
        display_index = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "expected main, cursor, all, or a positive display index"
        ) from error

    if display_index <= 0:
        raise argparse.ArgumentTypeError(
            "expected main, cursor, all, or a positive display index"
        )
    return display_index


def parse_profile_names(value):
    profile_names = [part.strip() for part in value.split(",") if part.strip()]
    if not profile_names:
        raise argparse.ArgumentTypeError("expected at least one profile name")
    return profile_names


def print_dry_run(args):
    path = generate_path_from_args(args)

    if args.format == "json":
        output = format_json_dry_run(args, path)
        write_dry_run_output(output, args.output)
        return

    output = format_csv_dry_run(path)
    write_dry_run_output(output, args.output)


def format_csv_dry_run(path):
    lines = ["index,x,y,delay,progress"]
    for index, sample in enumerate(path):
        lines.append(
            f"{index},{sample.x:.3f},{sample.y:.3f},"
            f"{sample.delay:.6f},{sample.progress:.6f}"
        )
    return "\n".join(lines) + "\n"


def format_json_dry_run(args, path):
    payload = {
        "metadata": {
            "profile": args.profile,
            "seed": args.seed,
            "bounds": list(args.bounds),
            "start": list(args.start),
            "target": list(args.target),
            "config": args.config,
            "sample_count": len(path),
            "duration": sum(sample.delay for sample in path),
        },
        "samples": [
            {
                "index": index,
                "x": sample.x,
                "y": sample.y,
                "delay": sample.delay,
                "progress": sample.progress,
            }
            for index, sample in enumerate(path)
        ],
    }
    return json.dumps(payload, indent=2) + "\n"


def write_dry_run_output(output, output_path):
    if output_path is None:
        print(output, end="")
        return

    # Create report directories lazily so inspection commands can write to a
    # fresh reports path without a separate setup step.
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(output, encoding="utf-8")
    print(path)


def generate_path_from_args(args):
    profiles = profiles_from_args(args)
    return generate_human_path(
        start=args.start,
        end=args.target,
        bounds=args.bounds,
        profile=args.profile,
        seed=args.seed,
        overshoot_probability=args.overshoot_probability,
        hesitation_probability=args.hesitation_probability,
        speed_scale=args.speed_scale,
        profiles=profiles,
    )


def profiles_from_args(args):
    profiles = load_profiles(args.config)
    if args.profile not in profiles:
        allowed = ", ".join(sorted(profiles))
        raise ConfigError(
            f"unknown motion profile {args.profile!r}. Expected one of: {allowed}"
        )
    return profiles


def default_report_path(filename, now=None):
    moment = now or datetime.now(timezone.utc)
    timestamp = moment.strftime("%Y%m%dT%H%M%SZ")
    return str(Path("reports") / "runs" / timestamp / filename)


def write_plot(args):
    path = generate_path_from_args(args)
    output = args.output or default_report_path(DEFAULT_PLOT_FILENAME)
    output_path = render_path_svg(path, args.bounds, output)
    print(output_path)
    if args.export == "pdf":
        pdf_path = render_path_pdf(path, args.bounds, Path(output_path).with_suffix(".pdf"))
        print(pdf_path)


def write_profile_comparison(args):
    profiles = load_profiles(args.config)
    requested_profiles = args.profiles or sorted(profiles)
    unknown_profiles = sorted(set(requested_profiles) - set(profiles))
    if unknown_profiles:
        allowed = ", ".join(sorted(profiles))
        unknown = ", ".join(unknown_profiles)
        raise ConfigError(f"unknown comparison profile(s): {unknown}. Expected one of: {allowed}")

    profile_paths = {}
    for profile_name in requested_profiles:
        profile_paths[profile_name] = generate_human_path(
            start=args.start,
            end=args.target,
            bounds=args.bounds,
            profile=profile_name,
            seed=args.seed,
            overshoot_probability=args.overshoot_probability,
            hesitation_probability=args.hesitation_probability,
            speed_scale=args.speed_scale,
            profiles=profiles,
        )

    output = args.output or default_report_path(DEFAULT_PROFILE_COMPARISON_FILENAME)
    output_path = render_profile_comparison_svg(profile_paths, args.bounds, output)
    print(output_path)
    if args.export == "pdf":
        pdf_path = render_profile_comparison_pdf(
            profile_paths,
            args.bounds,
            Path(output_path).with_suffix(".pdf"),
        )
        print(pdf_path)


def list_action_schemas(args):
    del args
    from pointerflow.actions import action_schema_catalog

    print(json.dumps({"actions": action_schema_catalog()}, indent=2))


def print_observation(args):
    from pointerflow.perception import (
        AccessibilityPermissionError,
        PerceptionError,
        format_observation_text,
        observe,
    )

    try:
        observation = observe(screenshot=args.screenshot)
    except AccessibilityPermissionError as error:
        raise RuntimeSafetyError(str(error)) from error
    except PerceptionError as error:
        raise RuntimeSafetyError(str(error)) from error

    if args.json:
        print(json.dumps(observation.as_dict(), indent=2))
    else:
        print(format_observation_text(observation))


def run_agent_command(args):
    from pointerflow.actions import ActionExecutor
    from pointerflow.agent import AgentConfig, AgentRunner, empty_memory_retriever, format_agent_result
    from pointerflow.env import EnvFileError, load_env_file
    from pointerflow.llm import DEFAULT_PLANNER_TIMEOUT_SECONDS, LLMPlanner, PlannerError, load_provider_from_env
    from pointerflow.memory import PointerFlowMemory

    task = read_agent_task(args)
    if args.env_file:
        try:
            os.environ.update(load_env_file(args.env_file))
        except EnvFileError as error:
            raise RuntimeSafetyError(str(error)) from error
    try:
        provider = load_provider_from_env()
    except PlannerError as error:
        raise RuntimeSafetyError(str(error)) from error

    planner_timeout = planner_timeout_from_args(args) or DEFAULT_PLANNER_TIMEOUT_SECONDS
    runner = AgentRunner(
        planner=LLMPlanner(provider=provider, timeout=planner_timeout),
        action_executor=ActionExecutor(dry_run_actions=args.dry_run_actions),
        config=AgentConfig(
            budget=args.budget,
            trace_dir=Path(args.trace_dir) if args.trace_dir else None,
            dry_run_actions=args.dry_run_actions,
        ),
        memory_retriever=empty_memory_retriever,
        memory=PointerFlowMemory.from_env(),
    )
    result = runner.run(task)
    print(format_agent_result(result))
    if result.status != "success":
        raise RuntimeSafetyError(
            f"agent {result.status}: {result.reason}; trace: {result.trace_dir}"
        )


def read_agent_task(args):
    if args.task_file:
        try:
            task = Path(args.task_file).read_text(encoding="utf-8").strip()
        except OSError as error:
            raise ConfigError(f"could not read task file {args.task_file!r}") from error
    else:
        task = args.task.strip() if args.task else ""
    if task == "":
        raise ConfigError("agent requires a task string or --task-file")
    return task


def run_memory_command(args):
    from pointerflow.memory import PointerFlowMemory

    memory = PointerFlowMemory.from_env()
    if args.clear:
        memory.clear()
        print(json.dumps({"cleared": True, "root": str(memory.root)}, indent=2))
        return
    result = memory.list_records()
    print(
        json.dumps(
            {
                "root": str(memory.root),
                "enabled": memory.enabled,
                "records": list(result.records),
                "warnings": list(result.warnings),
            },
            indent=2,
        )
    )


def replay_saved_path(args):
    samples = load_replay_samples(args.input)
    _get_cursor_position, _get_active_display_bounds, post_mouse_move = macos_event_api()
    post_checked = checked_mouse_poster(post_mouse_move)

    for sample in samples:
        post_checked(sample["x"], sample["y"])
        time.sleep(sample["delay"] * args.delay_scale)


def load_replay_samples(input_path):
    try:
        payload = json.loads(Path(input_path).read_text(encoding="utf-8"))
    except OSError as error:
        raise ReplayInputError(f"could not read replay input {input_path!r}") from error
    except json.JSONDecodeError as error:
        raise ReplayInputError(f"replay input {input_path!r} is not valid JSON") from error

    samples = payload.get("samples") if isinstance(payload, dict) else payload
    if not isinstance(samples, list) or not samples:
        raise ReplayInputError("replay input must contain a non-empty samples list")

    # Validate the whole saved path before posting any events so malformed input
    # cannot move the cursor partway through a replay.
    validated_samples = []
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise ReplayInputError(f"sample {index} must be an object")

        try:
            x = float(sample["x"])
            y = float(sample["y"])
            delay = float(sample.get("delay", 0.0))
        except (KeyError, TypeError, ValueError) as error:
            raise ReplayInputError(
                f"sample {index} must include numeric x, y, and delay values"
            ) from error

        if delay < 0.0:
            raise ReplayInputError(f"sample {index} delay must be non-negative")

        validated_samples.append({"x": x, "y": y, "delay": delay})

    return validated_samples


def run_real_cursor(args):
    profiles = profiles_from_args(args)
    get_cursor_position, get_active_display_bounds, post_mouse_move = macos_event_api()

    rng = random.Random(args.seed)
    movements_completed = 0
    started_at = time.monotonic()

    while True:
        if max_duration_elapsed(args, started_at):
            return

        current_x, current_y = read_cursor_position(get_cursor_position)
        display_bounds = select_display_bounds(
            read_active_display_bounds(get_active_display_bounds),
            cursor=(current_x, current_y),
            selector=args.display,
        )

        if args.target is None:
            target_x, target_y = random_target(
                display_bounds,
                args.margin,
                rng,
                target_region=args.target_region,
                avoid_region=args.avoid_region,
            )
        else:
            target_x, target_y = args.target

        human_move(
            current_x,
            current_y,
            target_x,
            target_y,
            display_bounds,
            args.profile,
            checked_mouse_poster(post_mouse_move),
            seed=args.seed,
            overshoot_probability=args.overshoot_probability,
            hesitation_probability=args.hesitation_probability,
            speed_scale=args.speed_scale,
            profiles=profiles,
        )
        movements_completed += 1

        if args.target is not None or args.once or (
            args.count is not None and movements_completed >= args.count
        ) or max_duration_elapsed(args, started_at):
            return

        if args.idle:
            idle_x, idle_y = read_cursor_position(get_cursor_position)
            perform_idle_behavior(
                idle_x,
                idle_y,
                display_bounds,
                args.profile,
                post_mouse_move,
                rng,
                profiles,
            )


def perform_idle_behavior(current_x, current_y, bounds, profile, event_poster, rng, profiles=None):
    action = choose_idle_action((current_x, current_y), bounds, rng=rng)

    if action.target is not None:
        human_move(
            current_x,
            current_y,
            action.target[0],
            action.target[1],
            bounds,
            profile,
            event_poster,
            overshoot_probability=0.0,
            hesitation_probability=0.0,
            speed_scale=1.0,
            profiles=profiles,
        )

    time.sleep(action.pause)


def max_duration_elapsed(args, started_at):
    return (
        args.max_duration is not None
        and time.monotonic() - started_at >= args.max_duration
    )


def macos_event_api():
    # Importing Quartz lazily keeps dry-run and tests available on machines
    # that have not installed PyObjC or granted Accessibility permission yet.
    try:
        from pointerflow.macos_events import (
            get_active_display_bounds,
            get_cursor_position,
            post_mouse_move,
        )
    except (ImportError, ModuleNotFoundError) as error:
        raise RuntimeSafetyError(ACCESSIBILITY_HELP) from error

    return get_cursor_position, get_active_display_bounds, post_mouse_move


def read_active_display_bounds(get_active_display_bounds):
    try:
        return get_active_display_bounds()
    except Exception as error:
        raise RuntimeSafetyError(ACCESSIBILITY_HELP) from error


def select_display_bounds(display_bounds, cursor, selector):
    displays = normalize_display_bounds(display_bounds)

    if selector == "main":
        return displays[0]
    if selector == "all":
        return union_display_bounds(displays)
    if selector == "cursor":
        for bounds in displays:
            if _point_in_bounds(cursor, bounds):
                return bounds
        return displays[0]
    if isinstance(selector, int):
        if selector > len(displays):
            raise RuntimeSafetyError(
                f"display {selector} requested but only {len(displays)} active "
                "display(s) were reported."
            )
        return displays[selector - 1]

    raise RuntimeSafetyError(f"unsupported display selector: {selector!r}")


def normalize_display_bounds(display_bounds):
    if not display_bounds:
        raise RuntimeSafetyError("no active display bounds were reported.")

    first_item = display_bounds[0]
    if isinstance(first_item, (int, float)):
        return [tuple(float(value) for value in display_bounds)]

    return [
        tuple(float(value) for value in bounds)
        for bounds in display_bounds
    ]


def union_display_bounds(displays):
    # The union lets fixed-target replays cross display boundaries when the user
    # explicitly chooses all active displays.
    return (
        min(bounds[0] for bounds in displays),
        min(bounds[1] for bounds in displays),
        max(bounds[2] for bounds in displays),
        max(bounds[3] for bounds in displays),
    )


def read_cursor_position(get_cursor_position):
    try:
        return get_cursor_position()
    except Exception as error:
        raise RuntimeSafetyError(ACCESSIBILITY_HELP) from error


def checked_mouse_poster(post_mouse_move):
    def post_checked(x, y):
        try:
            post_mouse_move(x, y)
        except Exception as error:
            raise RuntimeSafetyError(ACCESSIBILITY_HELP) from error

    return post_checked


def build_parser():
    # Keep the product copy centralized so README, help text, and report
    # branding can stay aligned as the CLI evolves.
    parser = argparse.ArgumentParser(
        description=f"{BRAND_NAME}: {BRAND_DESCRIPTION}.",
        epilog="Inspect paths with dry-run or plot before replaying them on the real cursor.",
    )
    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser(
        "run",
        help="replay generated samples through the real macOS cursor",
    )
    run_parser.add_argument("--profile", default="normal")
    run_parser.add_argument("--config", default=None)
    run_parser.add_argument("--once", action="store_true")
    run_parser.add_argument("--count", type=parse_positive_int, default=None)
    run_parser.add_argument("--max-duration", type=parse_positive_float, default=None)
    run_parser.add_argument("--no-idle", action="store_false", dest="idle")
    run_parser.add_argument(
        "--display",
        type=parse_display_selector,
        default="cursor",
        help="active display to target: cursor, main, all, or 1-based index",
    )
    run_parser.add_argument("--seed", type=int, default=None)
    run_parser.add_argument("--margin", type=float, default=SCREEN_MARGIN)
    run_parser.add_argument("--target", type=parse_point, default=None)
    run_parser.add_argument("--target-region", type=parse_bounds, default=None)
    run_parser.add_argument("--avoid-region", type=parse_bounds, default=None)
    run_parser.add_argument("--overshoot-probability", type=float, default=None)
    run_parser.add_argument("--hesitation-probability", type=float, default=None)
    run_parser.add_argument("--speed-scale", type=float, default=1.0)

    dry_run_parser = subparsers.add_parser(
        "dry-run",
        help="print generated path samples without moving the cursor",
    )
    add_path_arguments(dry_run_parser)
    dry_run_parser.add_argument("--output", default=None)

    plot_parser = subparsers.add_parser(
        "plot",
        help="write an SVG path inspection report without moving the cursor",
    )
    add_path_arguments(plot_parser)
    plot_parser.add_argument("--output", default=None)
    plot_parser.add_argument("--export", choices=("pdf",), default=None)

    compare_parser = subparsers.add_parser(
        "compare",
        help="write an SVG comparison of generated paths across profiles",
    )
    compare_parser.add_argument("--config", default=None)
    compare_parser.add_argument("--seed", type=int, default=None)
    compare_parser.add_argument("--profiles", type=parse_profile_names, default=None)
    compare_parser.add_argument("--overshoot-probability", type=float, default=None)
    compare_parser.add_argument("--hesitation-probability", type=float, default=None)
    compare_parser.add_argument("--speed-scale", type=float, default=1.0)
    compare_parser.add_argument("--start", type=parse_point, default=DEFAULT_START)
    compare_parser.add_argument("--target", type=parse_point, default=DEFAULT_TARGET)
    compare_parser.add_argument(
        "--bounds",
        type=parse_bounds,
        default=DEFAULT_BOUNDS,
        help="screen bounds as min_x,min_y,max_x,max_y",
    )
    compare_parser.add_argument("--output", default=None)
    compare_parser.add_argument("--export", choices=("pdf",), default=None)

    actions_parser = subparsers.add_parser(
        "actions",
        help="inspect supported autonomy action primitives",
    )
    actions_parser.add_argument(
        "--list",
        action="store_true",
        help="list supported action schemas as JSON",
    )

    observe_parser = subparsers.add_parser(
        "observe",
        help="observe the focused macOS app without moving the cursor",
    )
    observe_parser.add_argument(
        "--json",
        action="store_true",
        help="print the normalized observation as JSON",
    )
    observe_parser.add_argument(
        "--screenshot",
        action="store_true",
        help="save a screenshot artifact and include its path",
    )

    agent_parser = subparsers.add_parser(
        "agent",
        help="run the full-autopilot macOS navigation agent",
    )
    agent_parser.add_argument("task", nargs="?", help="natural-language desktop task")
    agent_parser.add_argument("--task-file", default=None, help="read the task from a UTF-8 text file")
    agent_parser.add_argument("--budget", type=parse_positive_int, default=300)
    agent_parser.add_argument("--trace-dir", default=None)
    agent_parser.add_argument("--env-file", default=None, help="load planner provider variables from a KEY=value file")
    agent_parser.add_argument("--planner-timeout", type=parse_positive_float, default=None)
    agent_parser.add_argument(
        "--dry-run-actions",
        action="store_true",
        help="validate planned actions without posting macOS events",
    )

    memory_parser = subparsers.add_parser(
        "memory",
        help="inspect or clear local PointerFlow agent memory",
    )
    memory_parser.add_argument("--list", action="store_true", help="list local memory records as JSON")
    memory_parser.add_argument("--clear", action="store_true", help="clear local memory files")

    replay_parser = subparsers.add_parser(
        "replay",
        help="replay saved JSON path samples through the real macOS cursor",
    )
    replay_parser.add_argument("--input", required=True)
    replay_parser.add_argument(
        "--delay-scale",
        type=parse_positive_float,
        default=1.0,
        help="multiply saved sample delays before replaying",
    )

    return parser


def add_path_arguments(parser):
    parser.add_argument("--profile", default="normal")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--config", default=None)
    parser.add_argument("--format", choices=("csv", "json"), default="csv")
    parser.add_argument("--overshoot-probability", type=float, default=None)
    parser.add_argument("--hesitation-probability", type=float, default=None)
    parser.add_argument("--speed-scale", type=float, default=1.0)
    parser.add_argument("--start", type=parse_point, default=DEFAULT_START)
    parser.add_argument("--target", type=parse_point, default=DEFAULT_TARGET)
    parser.add_argument(
        "--bounds",
        type=parse_bounds,
        default=DEFAULT_BOUNDS,
        help="screen bounds as min_x,min_y,max_x,max_y",
    )


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        argv = ["run"]

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "run":
        run_real_cursor(args)
    elif args.command == "dry-run":
        print_dry_run(args)
    elif args.command == "plot":
        write_plot(args)
    elif args.command == "compare":
        write_profile_comparison(args)
    elif args.command == "actions":
        list_action_schemas(args)
    elif args.command == "observe":
        print_observation(args)
    elif args.command == "agent":
        run_agent_command(args)
    elif args.command == "memory":
        run_memory_command(args)
    elif args.command == "replay":
        replay_saved_path(args)
    else:
        parser.error(f"unknown command {args.command}")


def run_cli(argv=None):
    try:
        main(argv)
    except ConfigError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 2
    except RuntimeSafetyError as error:
        print(f"Runtime error: {error}", file=sys.stderr)
        return 1
    except ReplayInputError as error:
        print(f"Replay input error: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nInterrupted by user.", file=sys.stderr)
        return 130

    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli(sys.argv[1:]))
