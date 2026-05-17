# Native macOS Wrapper Readiness

PointerFlow should not ship a native macOS wrapper until the command-line
contract has stayed stable through a release cycle.

## Current Decision

Do not add a native wrapper yet.

The V1.1 backlog changed the CLI surface by adding:

- `pointerflow replay`
- `pointerflow compare`
- `pointerflow plot --export pdf`
- `pointerflow compare --export pdf`
- `pointerflow run --display ...`

A wrapper built immediately after those changes would lock in behavior before
users have validated the command contract.

## Readiness Criteria

Add a native wrapper only after:

- `python3 scripts/run_checks.py` passes on the release branch.
- The `run`, `dry-run`, `plot`, `compare`, and `replay` command contracts remain
  unchanged for one release cycle.
- Accessibility permission guidance has been validated from the wrapper launch
  context.
- The wrapper can call the packaged `pointerflow` entry point without bypassing
  the release gate.
- Wrapper packaging has its own smoke test or documented manual verification
  checklist.

## Candidate Shape

The first wrapper should be a thin launcher around the packaged CLI, not a GUI.
It should preserve the same reports, config files, logs, and failure messages
that the CLI already exposes.
