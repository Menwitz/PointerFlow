import sys

from pointerflow.config import ConfigError
from pointerflow.cli import (
    add_path_arguments,
    build_parser,
    generate_path_from_args,
    human_move,
    main,
    parse_bounds,
    parse_profile_names,
    parse_point,
    perform_idle_behavior,
    print_dry_run,
    random_target,
    replay_saved_path,
    ReplayInputError,
    run_real_cursor,
    RuntimeSafetyError,
    write_plot,
    write_profile_comparison,
)

# Keep the historical script import-compatible while the packaged
# `pointerflow` command becomes the primary V1 entry point.
__all__ = [
    "add_path_arguments",
    "build_parser",
    "generate_path_from_args",
    "human_move",
    "main",
    "parse_bounds",
    "parse_profile_names",
    "parse_point",
    "perform_idle_behavior",
    "print_dry_run",
    "random_target",
    "replay_saved_path",
    "run_cli",
    "run_real_cursor",
    "ReplayInputError",
    "RuntimeSafetyError",
    "write_plot",
    "write_profile_comparison",
]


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
