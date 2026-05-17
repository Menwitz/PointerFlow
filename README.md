# PointerFlow

PointerFlow is a macOS cursor motion lab for smooth, inspectable pointer paths.
It replaces point-to-point cursor jumps with purposeful, imperfect motion that
can be tested, plotted, and reviewed before it controls the real pointer.

## Brand Direction

PointerFlow should read as a focused engineering tool. Public copy should
emphasize natural cursor motion, path inspection, configurable profiles, and
safe replay of generated samples. See `BRANDING.md` for the working brand guide,
terminology, and visual direction.

## Runtime Decision

Python is the source of truth for the next implementation phase.

The packaged Python implementation under `pointerflow/` is the source of truth.
It contains the CLI, path generator, timing variation, idle pauses, reports, and
macOS event adapter. The Swift file in `legacy/` is kept as a small macOS
reference implementation for now, but normal development should happen in Python
until a native binary is required.

## Requirements

- macOS
- Python 3.11 or newer
- PyObjC with ApplicationServices and Quartz bindings for live observation and
  real cursor movement
- macOS Accessibility permission for the terminal or app running the script

## Installation

Install PointerFlow in editable mode for local development:

```bash
python3 -m pip install -e .
```

Verify the installed package entry point:

```bash
pointerflow --help
```

Editable mode keeps the `pointerflow` command connected to this checkout while
you change code, tests, profiles, and reports.

## Quick Start

Install, inspect, and replay one bounded movement:

```bash
python3 -m pip install -e .
pointerflow dry-run --format json --start 120,400 --target 900,240 --bounds 0,0,1440,900 --seed 42
pointerflow plot --start 120,400 --target 900,240 --bounds 0,0,1440,900 --seed 42
pointerflow run --once --target 900,240
```

Run the `dry-run` and `plot` commands first when validating a profile or target.
Use the real `run` command only after granting macOS Accessibility permission.

## V2 Autonomy Preview

PointerFlow V2 adds a pure CLI autonomy layer for observing macOS UI, planning
one validated action at a time, executing pointer/keyboard actions, storing
local memory, and writing full run traces. There is no GUI, installer, menu bar
app, or native wrapper in this roadmap.

Core V2 commands:

```bash
pointerflow actions --list
pointerflow observe --json
pointerflow observe --screenshot --json
pointerflow agent "<task>"
pointerflow memory --list
```

When using a local env file for planner settings, pass it to live agent runs:

```bash
pointerflow agent "open Finder and go to Downloads" \
  --env-file .pointerflow-live.env \
  --planner-timeout 180
```

`pointerflow agent` is full autopilot: it does not ask for confirmation between
planned actions. Runs are bounded by a default 300-action budget, a three-retry
policy, `Ctrl+C`, and a trace report under `reports/agent/<timestamp>/`.

Planner configuration is environment-based:

```bash
export POINTERFLOW_LLM_PROVIDER=ollama
export POINTERFLOW_LLM_MODEL=<local-model-tag>
```

Use the exact local Ollama tag shown by `ollama list`, for example
`llama3.1:8b` or `qwen3.5`. Smaller local models can need
`--planner-timeout 180` on the first run while Ollama loads the model. OpenAI
and Anthropic providers are also available when you want to compare against
hosted APIs.

Manual live agent acceptance still requires macOS Accessibility and Screen
Recording permissions. See `docs/agent.md` and `ROADMAP_V2_AUTONOMY.md` before
running live desktop-control scenarios.

Install only the legacy script dependencies when you do not need the packaged
`pointerflow` command:

```bash
python3 -m pip install -r requirements.txt
```

## Safety And Accessibility

Real cursor movement requires Accessibility access.

1. Open System Settings.
2. Go to Privacy & Security.
3. Open Accessibility.
4. Enable the terminal application or Codex app that runs this project.
5. Restart the terminal session if events are not posted after granting permission.

If real cursor replay fails before or during movement, PointerFlow prints a
runtime error that points back to the Quartz dependency and Accessibility
permission requirement. For manual stop guidance, see
`Stopping The Script`.

## Using The PointerFlow CLI

Move the real cursor continuously:

```bash
pointerflow run
```

The CLI runs continuously, reads the current cursor position before each
movement, detects active display bounds, and chooses random targets inside a
screen margin. By default, real replay uses the display that currently contains
the cursor. Running `pointerflow` without a command defaults to `run`.

`python3 human_mouse.py ...` remains available as a compatibility shim for older
scripts, but new documentation and examples use `pointerflow`. See
`docs/migration.md` for command mappings.

Move once to a specific target:

```bash
pointerflow run --target 900,240
```

Move once to a random target and then stop:

```bash
pointerflow run --once
```

Run a bounded random-target session:

```bash
pointerflow run --count 3
```

Stop a continuous run after a wall-clock limit:

```bash
pointerflow run --max-duration 30
```

Skip idle pauses and hover behavior between bounded random movements:

```bash
pointerflow run --count 3 --no-idle
```

Choose which active display a real replay should target:

```bash
pointerflow run --once --display cursor
pointerflow run --once --display main
pointerflow run --once --display all
pointerflow run --once --display 2
```

`--display cursor` is the default. Use `all` only when a fixed target or
target-region intentionally spans more than one active display.

Constrain random run targets to a region and avoid another:

```bash
pointerflow run --target-region 100,100,900,700 --avoid-region 420,260,620,460
```

Print generated path samples as CSV without moving the cursor:

```bash
pointerflow dry-run --format csv --start 120,400 --target 900,240 --bounds 0,0,1440,900 --profile normal --seed 42
```

Print generated path samples as structured JSON:

```bash
pointerflow dry-run --format json --start 120,400 --target 900,240 --bounds 0,0,1440,900 --profile normal --seed 42
```

Write dry-run samples to a file:

```bash
pointerflow dry-run --format json --output reports/path.json --start 120,400 --target 900,240 --bounds 0,0,1440,900 --profile normal --seed 42
```

Replay saved JSON samples through the real cursor:

```bash
pointerflow replay --input reports/path.json
```

`replay` validates the full sample file before posting events. It requires the
same Quartz dependency and macOS Accessibility permission as `run`.

Write an SVG path report without moving the cursor:

```bash
pointerflow plot --start 120,400 --target 900,240 --bounds 0,0,1440,900 --profile normal --seed 42 --output reports/path.svg
```

Compare multiple profiles in one SVG report:

```bash
pointerflow compare --profiles subtle,normal,exaggerated --start 120,400 --target 900,240 --bounds 0,0,1440,900 --seed 42 --output reports/profile-comparison.svg
```

Export an additional PDF copy of a report:

```bash
pointerflow plot --export pdf --start 120,400 --target 900,240 --bounds 0,0,1440,900 --seed 42 --output reports/path.svg
pointerflow compare --export pdf --profiles subtle,normal,exaggerated --start 120,400 --target 900,240 --bounds 0,0,1440,900 --seed 42 --output reports/profile-comparison.svg
```

When `plot --output` is omitted, PointerFlow writes the SVG report to
`reports/runs/<timestamp>/path.svg`. When `compare --output` is omitted,
PointerFlow writes the SVG report to
`reports/runs/<timestamp>/profile-comparison.svg`.

Inspect a path with a profile loaded from a TOML config file:

```bash
pointerflow dry-run --config examples/pointerflow.toml --profile careful --start 120,400 --target 900,240 --bounds 0,0,1440,900 --seed 42
```

Force overshoot in dry-run output when inspecting correction behavior:

```bash
pointerflow dry-run --start 100,100 --target 500,100 --bounds 0,0,1000,500 --overshoot-probability 1 --seed 5
```

Force an initial hesitation before movement:

```bash
pointerflow dry-run --start 100,100 --target 500,100 --bounds 0,0,1000,500 --hesitation-probability 1 --seed 5
```

Scale movement speed for inspection:

```bash
pointerflow dry-run --start 120,400 --target 900,240 --bounds 0,0,1440,900 --speed-scale 1.5 --seed 42
```

## Inspection Workflow

Use this sequence before real cursor replay:

1. Generate deterministic samples without Quartz or Accessibility access.

   ```bash
   pointerflow dry-run --format json --output reports/inspection/path.json --start 120,400 --target 900,240 --bounds 0,0,1440,900 --profile normal --seed 42
   ```

2. Render the same movement as an SVG report with quality metrics.

   ```bash
   pointerflow plot --output reports/inspection/path.svg --start 120,400 --target 900,240 --bounds 0,0,1440,900 --profile normal --seed 42
   ```

3. Run the release gate when changing motion, config, monitoring, or reporting
   code.

   ```bash
   python3 scripts/run_checks.py
   ```

## Bounded Real Replay

Use bounded commands for V1 replay work so the run stops without manual
intervention:

```bash
pointerflow run --once
pointerflow run --count 3
pointerflow run --max-duration 30
pointerflow run --count 3 --no-idle
```

Add a fixed target when validating one inspected movement:

```bash
pointerflow run --once --target 900,240
```

Add `--config` and `--profile` when replaying a reviewed profile:

```bash
pointerflow run --count 3 --config examples/pointerflow.toml --profile careful
```

## V1 Limits

PointerFlow V1 is limited to generating, inspecting, reporting, and replaying
cursor movement paths. It does not click, drag, type, automate broader
workflows, or ship a GUI. See `docs/v1.md` for the full supported behavior and
non-goals. See `docs/native-wrapper.md` for the native wrapper readiness
decision.

## Stopping The Script

Use `Ctrl+C` in the terminal that started the script. This is the V1 emergency
stop path; the CLI exits cleanly without a traceback.

If the terminal is unavailable, use Activity Monitor or `pkill` from another terminal to stop the Python process:

```bash
pkill -f human_mouse.py
pkill -f pointerflow
```

## Current Motion Model

The current PointerFlow implementation:

- Uses `pointerflow.motion.generate_human_path()` to create a reusable path
  before moving the cursor.
- Reads the current cursor position and main display bounds through
  `pointerflow/macos_events.py`.
- Generates a cubic Bezier curve between the start and target.
- Applies a minimum-jerk speed curve for natural acceleration and deceleration.
- Adds low-frequency drift and small tremor while preserving exact endpoints.
- Occasionally overshoots the target and corrects back.
- Occasionally pauses before beginning a movement.
- Chooses weighted idle actions such as pauses, hover drift, nearby repositioning, and occasional scan movement.
- Returns timing data for each generated point.

The roadmap in `ROADMAP.md` tracks the upgrade from this prototype to a testable motion engine with real screen bounds, duration-based speed profiles, configurable imperfection, dry-run output, plots, and automated tests.

## Project Layout

- `pointerflow/cli.py` provides the packaged `run`, `dry-run`, and `plot`
  command-line modes.
- `human_mouse.py` remains as a compatibility shim for the historical script
  entry point.
- `BRANDING.md` documents the working product name, voice, terminology, and visual direction.
- `pointerflow/motion.py` generates reusable cursor paths and timing data.
- `pointerflow/motion_quality.py` measures continuity, timing, endpoint
  accuracy, and vibration risk.
- `pointerflow/idle.py` chooses pause, hover, reposition, and scan actions
  between movements.
- `pointerflow/plotting.py` writes SVG reports for visual path inspection.
- `pointerflow/macos_events.py` posts generated points to the macOS HID event
  tap.
- Top-level `motion.py`, `motion_quality.py`, `idle.py`, `plotting.py`, and
  `macos_events.py` are compatibility shims for existing imports.
- `fixtures/path_cases.json` defines deterministic short, medium, and long movement cases.
- `legacy/mouse_mover.swift` preserves the original Swift reference mover.
- `requirements.txt` lists Python runtime dependencies.
- `scripts/run_checks.py` runs the local QA pipeline and writes `reports/checks/latest.json`.
- `tests/` covers the pure motion generator, CLI, and SVG plotting without moving the real cursor.
- `ROADMAP.md` tracks implementation tasks and acceptance checks.

## Motion Generator API

Use `generate_human_path()` when code needs cursor points without posting macOS events:

```python
from pointerflow.motion import generate_human_path

path = generate_human_path(
    start=(120, 400),
    end=(900, 240),
    bounds=(0, 0, 1440, 900),
    profile="normal",
    seed=42,
    overshoot_probability=0.0,
    hesitation_probability=0.0,
    speed_scale=1.0,
)
```

Each returned sample has `x`, `y`, `delay`, and `progress` values. Set `overshoot_probability`, `hesitation_probability`, or `speed_scale` when a caller needs deterministic correction, hesitation, or timing behavior for tests and reports. Keeping movement math separate from cursor event posting allows dry-run, plotting, testing, reporting, and monitoring commands to inspect the same generated path.

## Configuration Files

PointerFlow V1 uses TOML config files. Profiles live under
`[profiles.<name>]`. A new profile must define every field; a built-in profile
such as `normal` can override only selected fields and inherit the rest.

Example files:

- `examples/pointerflow.toml` defines a complete `careful` profile.
- `examples/override-normal.toml` overrides selected `normal` profile fields.

Create a complete custom profile:

```toml
[profiles.review]
min_duration = 0.45
max_duration = 1.2
speed_range = [650, 1200]
sample_rate_range = [70, 95]
curve_strength = 0.2
drift_strength = 0.04
tremor_strength = 0.01
overshoot_probability = 0.1
overshoot_distance_range = [0.03, 0.08]
hesitation_probability = 0.08
hesitation_range = [0.04, 0.18]
```

Inspect that profile without moving the cursor:

```bash
pointerflow dry-run --config examples/pointerflow.toml --profile careful --start 120,400 --target 900,240 --bounds 0,0,1440,900 --seed 42
```

Override selected built-in profile values:

```toml
[profiles.normal]
overshoot_probability = 0.0
hesitation_probability = 0.0
```

Profile fields:

- `min_duration`: shortest movement duration in seconds; must be greater than
  `0.0`.
- `max_duration`: longest movement duration in seconds; must be greater than
  or equal to `min_duration`.
- `speed_range`: two positive pixel-per-second values as `[min, max]`.
- `sample_rate_range`: two positive integer sample-rate values as `[min, max]`.
- `curve_strength`: non-negative distance-scaled path curve intensity.
- `drift_strength`: non-negative low-frequency drift intensity.
- `tremor_strength`: non-negative local tremor intensity.
- `overshoot_probability`: probability from `0.0` to `1.0`.
- `overshoot_distance_range`: two non-negative distance multipliers as
  `[min, max]`.
- `hesitation_probability`: probability from `0.0` to `1.0`.
- `hesitation_range`: two non-negative pre-move pause durations in seconds as
  `[min, max]`.

## Verification Commands

Run a Python syntax check:

```bash
python3 -m py_compile human_mouse.py pointerflow/*.py motion.py macos_events.py
```

Run automated tests:

```bash
python3 -m unittest discover -s tests
```

Verify the packaged CLI after editable install:

```bash
pointerflow --help
```

Build-check the Swift reference file without replacing the checked-in binary:

```bash
swiftc legacy/mouse_mover.swift -o /tmp/mouse_mover_build_check
```

More reporting commands will be added as the roadmap tasks are implemented.

Run the V1 release gate:

```bash
python3 scripts/run_checks.py
```

The pipeline compiles Python files, runs unit tests, verifies packaged CLI help,
checks package metadata, checks dry-run CSV, JSON, config, and plot output,
writes a motion quality report, build-checks the Swift reference file, and
writes a JSON report to `reports/checks/latest.json` with an explicit
`release_candidate_ok` summary field.

`reports/checks/motion_quality.json` includes fixture pass/fail checks and
per-profile seed-sweep statistics for duration, pacing, continuity, endpoint
accuracy, and landing smoothness.

Troubleshooting failed checks:

- `python_compile` or `unit_tests`: inspect the captured `stderr` in
  `reports/checks/latest.json`, fix the syntax or failing assertion, then rerun
  the release gate.
- `pointerflow_help`: run `python3 -m pip install -e .` again and confirm the
  console script in `pyproject.toml` still points to `pointerflow.cli:run_cli`.
- `package_metadata`: confirm `pyproject.toml` declares the `pointerflow`
  package and keeps the console script pointed at `pointerflow.cli:run_cli`.
- `config_dry_run` or `config_override_dry_run`: validate the TOML file names,
  profile names, numeric ranges, and probability values in `examples/`.
- `motion_quality_report`: open `reports/checks/motion_quality.json` and compare
  the failed metric with the deterministic fixtures in `tests/fixtures/`.
- `dry_run`, `json_dry_run`, `json_dry_run_file`, `plot_report`,
  `plot_pdf_report`, or `profile_comparison_report`: rerun the matching
  `pointerflow dry-run`, `pointerflow plot`, or `pointerflow compare` command
  shown in the captured `command` field.
- `swift_build_check`: install or repair the Xcode command line tools, or remove
  the Swift reference from the V1 contract if it is no longer shipped.

## Development Process

Work should move task by task through `ROADMAP.md`.

For each task:

- Implement the smallest useful change.
- Update related checklist items in `ROADMAP.md`.
- Run the available verification commands.
- Commit the result before starting the next task.

Commit titles should use the repository convention:

```text
<type>: <short clear summary>
```

Examples:

```text
docs: document project setup
feat: add reusable path generator
test: cover seeded path generation
```
