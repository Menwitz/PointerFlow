# PointerFlow V1 Roadmap

## Goal

Ship PointerFlow as a usable macOS cursor motion tool with a packaged CLI,
external configuration, inspectable reports, runtime safety controls, and a
clear release gate.

V1 should productize the existing motion engine rather than expand into broader
automation. The current engine already generates, tests, plots, and replays
natural cursor paths; this roadmap turns that capability into a reliable first
version.

## V1 Release Definition

PointerFlow V1 is complete when:

- [ ] A user can install and run a `pointerflow` command.
- [ ] Motion profiles can be configured without editing Python source files.
- [ ] Dry-run and plot outputs are machine-readable or visually inspectable.
- [ ] Real cursor replay has bounded run controls and safer failure messages.
- [ ] Documentation explains installation, configuration, verification, and V1
      non-goals.
- [ ] The release passes the local QA pipeline with one documented command.

## Product Boundaries

### In Scope

- [ ] Package the existing Python implementation as the source of truth.
- [ ] Keep deterministic path generation and fixture-based quality checks.
- [ ] Support real cursor replay on macOS through the existing Quartz event
      adapter.
- [ ] Support safe inspection before real cursor movement.
- [ ] Make profiles and runtime options easier to share and review.

### Non-Goals

- [ ] Do not add click, drag, typing, or broader workflow automation in V1.
- [ ] Do not make claims about stealth, bot detection, or bypass behavior.
- [ ] Do not rewrite the engine in Swift unless Python becomes a measured
      bottleneck.
- [ ] Do not build a GUI before the CLI and reporting contract are stable.

## Milestone 0: Baseline Current State

Lock in the existing working behavior before changing project shape.

### Tasks

- [x] Run `python3 scripts/run_checks.py` and confirm the current baseline
      passes.
- [x] Save or reference the generated check report from
      `reports/checks/latest.json`.
- [x] Review the completed `ROADMAP.md` and keep it as the historical prototype
      roadmap.
- [x] Confirm `README.md` still describes the current `human_mouse.py` commands.
- [x] Confirm generated report files are ignored or handled intentionally by
      source control.

### Acceptance Checks

- [x] The V1 work starts from a passing test and quality baseline.
- [x] The old roadmap remains readable as completed project history.
- [x] No generated report output is accidentally committed unless intended.

### Baseline Evidence

- Report path: `reports/checks/latest.json`
- Report timestamp: `2026-05-16T23:40:52.285280+00:00`
- Result: passing QA pipeline with compile, 32 unit tests, motion quality,
  dry-run, plot report, and Swift reference build check.
- Historical roadmap: `ROADMAP.md` reviewed with no unchecked prototype items;
  left unchanged as completed project history.
- README command baseline: `README.md` still documents `human_mouse.py run`,
  `dry-run`, `plot`, target regions, overshoot, hesitation, speed scaling, and
  stopping instructions.
- Report artifacts: `.gitignore` excludes `reports/`; `git ls-files reports`
  returns no tracked report output.

## Milestone 1: Package A Real CLI

Create a proper installable command while preserving compatibility with the
current script entry point.

### Tasks

- [x] Add `pyproject.toml` with project metadata.
- [x] Define a console script named `pointerflow`.
- [x] Move reusable CLI code into a package module, for example
      `pointerflow/cli.py`.
- [x] Keep `human_mouse.py` as a compatibility shim that calls the packaged CLI.
- [x] Move motion, idle, plotting, quality, and macOS event modules into the
      package or document why they remain top-level for V1.
- [x] Update imports and tests after the package layout change.
- [x] Add an install command to `README.md`.
- [x] Add a smoke command that verifies `pointerflow --help`.

### Acceptance Checks

- [x] `python3 -m pip install -e .` works from a fresh checkout.
- [x] `pointerflow --help` shows the branded CLI help.
- [x] `python3 human_mouse.py --help` still works during the compatibility
      period.
- [x] Existing dry-run, plot, and run modes remain available.
- [x] `python3 scripts/run_checks.py` passes after packaging.

### Packaging Evidence

- `pyproject.toml` parses with `tomllib`.
- `python3.11 -m pip wheel --no-deps . -w /private/tmp/pointerflow-wheel-check`
  builds `pointerflow-0.1.0-py3-none-any.whl`.
- `pointerflow = pointerflow.cli:run_cli` appears in built wheel entry-points
  metadata.
- CLI implementation now lives in `pointerflow/cli.py`; `human_mouse.py`
  re-exports the public compatibility surface.
- `scripts/run_checks.py` compiles the new package files so the QA report
  monitors packaged CLI syntax.
- `python3 human_mouse.py --help` and focused CLI compatibility tests pass
  after the shim move.
- Motion, idle, plotting, quality, and macOS event modules moved under
  `pointerflow/`; top-level files remain as compatibility shims.
- Tests, README API examples, quality reporting, and QA dry-run/plot checks now
  use packaged `pointerflow.*` imports or `python -m pointerflow.cli`.
- `README.md` documents `python3 -m pip install -e .` for the packaged CLI.
- `scripts/run_checks.py` records a `pointerflow_help` smoke step, and
  `README.md` documents `pointerflow --help` after editable install.
- `/private/tmp/pointerflow-smoke-venv/bin/pointerflow --help` passes after
  editable install with `--no-deps`.
- `/private/tmp/pointerflow-install-venv/bin/python -m pip install -e .`
  passes with Python 3.11 and installs the declared PyObjC dependency.
- Installed `pointerflow dry-run`, `pointerflow plot`, and `pointerflow run
  --help` all pass in the temporary install venv.
- Post-packaging `python3 scripts/run_checks.py` passes with compile, unit
  tests, `pointerflow_help`, motion quality, dry-run, plot, and Swift build.

## Milestone 2: Add External Configuration

Let users tune motion without editing `motion.py`.

### Tasks

- [x] Choose the V1 config format: TOML is preferred if using `pyproject.toml`
      conventions, JSON is acceptable if avoiding a new dependency.
- [x] Add a default config file example, such as `examples/pointerflow.toml`.
- [x] Add a config loader module with validation and helpful error messages.
- [x] Support loading profiles from `--config`.
- [x] Keep built-in `subtle`, `normal`, and `exaggerated` profiles as defaults.
- [x] Allow config files to override profile values explicitly.
- [x] Validate probability fields stay between `0.0` and `1.0`.
- [x] Validate duration, speed, sample rate, and intensity ranges.
- [x] Add tests for valid config loading.
- [x] Add tests for invalid config errors.
- [x] Document all V1 config fields.

### Acceptance Checks

- [x] A user can run dry-run with a custom profile from a config file.
- [x] Invalid config fails before moving the real cursor.
- [x] Built-in profiles still work without any config file.
- [x] Seeded generation remains reproducible with config-loaded profiles.
- [x] Config behavior is covered by automated tests.

### Configuration Evidence

- V1 config format: TOML.
- Rationale: aligns with `pyproject.toml` and can be read with Python 3.11
  `tomllib` without adding a runtime parser dependency.
- `examples/pointerflow.toml` defines a complete `profiles.careful` example.
- `pointerflow/config.py` loads TOML profiles, supports built-in overrides, and
  raises `ConfigError` with profile and field context.
- CLI modes accept `--config`; `scripts/run_checks.py` records a
  `config_dry_run` step using `examples/pointerflow.toml`.
- `load_profiles(None)` returns the built-in `subtle`, `normal`, and
  `exaggerated` profiles, and no-config dry-run still works.
- `examples/override-normal.toml` demonstrates partial built-in profile
  overrides, monitored by `config_override_dry_run`.
- `tests/test_config.py` covers probability values above `1.0` and below
  `0.0`, and the compile pipeline includes the config tests.
- `tests/test_config.py` covers ordered durations, positive speed ranges,
  positive integer sample rates, and non-negative intensity fields.
- `tests/test_config.py` covers the complete example profile and partial
  built-in override loading.
- `tests/test_config.py` covers missing files, unknown sections, unknown
  fields, incomplete new profiles, invalid probabilities, and invalid numeric
  ranges.
- `README.md` documents TOML profile structure, built-in overrides, examples,
  and every V1 config field.
- `python -m pointerflow.cli run --config <missing> --target 100,100` returns
  a configuration error before importing Quartz or posting cursor events.
- `tests/test_config.py` verifies identical seeded paths with a config-loaded
  custom profile.

## Milestone 3: Improve Inspection Outputs

Make generated movement easier to review by humans and scripts.

### Tasks

- [x] Add `dry-run --format csv`.
- [x] Add `dry-run --format json`.
- [x] Keep the current CSV-like output as the default or document any change.
- [x] Add a `--output` option to dry-run so samples can be written to a file.
- [x] Add duration, sample count, bounds, profile, and seed metadata to JSON
      output.
- [x] Extend SVG reports with basic quality metrics.
- [x] Add velocity or pacing summary data to plot reports.
- [x] Add a timestamped report output convention, such as
      `reports/runs/<timestamp>/`.
- [x] Add tests for CSV output.
- [x] Add tests for JSON output.
- [x] Add tests for report metadata.

### Acceptance Checks

- [x] Path samples can be consumed by another script without parsing terminal
      text.
- [x] SVG reports still render a clear path with start and end markers.
- [x] Quality metrics in reports match `motion_quality.py`.
- [x] Inspection commands do not require Quartz or macOS Accessibility
      permission.

### Inspection Evidence

- `dry-run --format csv` is supported, remains the default output shape, and is
  exercised by `scripts/run_checks.py`.
- `dry-run --format json` emits metadata and samples, and is exercised by the
  `json_dry_run` QA step.
- Plain `dry-run` still emits `index,x,y,delay,progress` CSV output by default.
- `dry-run --output` writes CSV or JSON samples to a file, monitored by
  `json_dry_run_file`.
- JSON dry-run metadata includes `duration`, `sample_count`, `bounds`,
  `profile`, and `seed`.
- SVG path reports include sample rate, max step distance, and backward-step
  quality metrics.
- SVG path reports include start and landing speed ratios as pacing summary
  data.
- Default plot output now uses `reports/runs/<timestamp>/path.svg` when
  `--output` is omitted.
- `tests/test_cli.py` covers explicit `dry-run --format csv` output.
- `tests/test_cli.py` parses and validates `dry-run --format json` output.
- `tests/test_cli.py` validates JSON output-file metadata for seed, bounds,
  sample count, and duration.
- `tests/test_plotting.py` verifies SVG path output and branded start/end
  marker fills.
- `tests/test_plotting.py` verifies SVG quality values against
  `motion_quality.py`.

## Milestone 4: Add Runtime Safety Controls

Bound real cursor movement and make failures safer to understand.

### Tasks

- [x] Add `run --once` as an explicit alias for one movement.
- [x] Add `run --count <n>` to stop after a fixed number of movements.
- [x] Add `run --max-duration <seconds>` to stop after a wall-clock limit.
- [x] Add `run --idle` or equivalent control if continuous idle behavior remains
      optional.
- [x] Add validation that `--count` and `--max-duration` are positive.
- [x] Add an Accessibility permission preflight check or a clear permission
      error.
- [x] Add an emergency-stop behavior that is documented and easy to trigger.
- [x] Ensure `KeyboardInterrupt` exits without a traceback.
- [x] Add tests for argument validation.
- [x] Add tests for bounded run-loop behavior using mocked event posting.

### Acceptance Checks

- [x] A user can run exactly one movement with no ambiguity.
- [x] A user can run a bounded session that stops on its own.
- [x] Missing macOS permission produces an actionable message.
- [x] Runtime safety controls are documented in `README.md`.
- [x] Tests cover bounded loop behavior without moving the real cursor.

### Runtime Safety Evidence

- `run --once` stops after one movement, including random-target runs.
- `run --count <n>` stops random-target runs after the requested movement
  count.
- `run --max-duration <seconds>` stops the run loop after a wall-clock limit
  between movements.
- `run --no-idle` disables idle pauses and hover movement between bounded
  random movements.
- `--count` and `--max-duration` use positive-value parsers and fail during
  argument parsing when non-positive.
- Real cursor replay wraps missing Quartz, display reads, cursor reads, and
  event posting failures in a clear runtime error that points to PyObjC Quartz
  and macOS Accessibility permission.
- `README.md` documents `Ctrl+C` as the V1 emergency stop and includes `pkill`
  fallbacks for both `human_mouse.py` and `pointerflow`.
- `tests/test_cli.py` covers invalid `--count` and `--max-duration` parser
  errors.
- `tests/test_cli.py` covers `--once`, `--count`, and `--max-duration` run-loop
  bounds with a mocked macOS event API.

## Milestone 5: Make QA The Release Gate

Turn the current check script into the official V1 verification contract.

### Tasks

- [ ] Review `scripts/run_checks.py` and update it for the packaged CLI.
- [ ] Add config loader tests to the QA pipeline.
- [ ] Add dry-run JSON and CSV checks to the QA pipeline.
- [ ] Add bounded run-loop tests to the QA pipeline.
- [ ] Keep the Swift reference build check only if the file remains in V1.
- [ ] Write a clear pass/fail summary to `reports/checks/latest.json`.
- [ ] Document `python3 scripts/run_checks.py` as the release gate.
- [ ] Add a short troubleshooting section for common check failures.

### Acceptance Checks

- [ ] One command verifies compile, tests, quality metrics, dry-run, plot, and
      packaging.
- [ ] Failed checks include enough captured output to diagnose the issue.
- [ ] The generated report clearly states whether the release candidate is OK.

## Milestone 6: Documentation And Release Notes

Make V1 understandable without reading the implementation.

### Tasks

- [ ] Update `README.md` around the new `pointerflow` command.
- [ ] Add installation instructions for editable local development.
- [ ] Add configuration examples.
- [ ] Add inspection workflow examples.
- [ ] Add bounded real-run examples.
- [ ] Add a `CHANGELOG.md` with an initial V1 section.
- [ ] Add `docs/v1.md` describing supported behavior and non-goals.
- [ ] Add a migration note from `human_mouse.py` to `pointerflow`.
- [ ] Review `BRANDING.md` and keep public language aligned with V1 behavior.

### Acceptance Checks

- [ ] A new user can install, inspect, and replay from documentation alone.
- [ ] Safety and Accessibility permission guidance is easy to find.
- [ ] V1 limitations are explicit.
- [ ] Public copy avoids stealth or bot-detection language.

## Suggested V1 Work Order

1. [ ] Complete Milestone 0 baseline.
2. [ ] Package the CLI.
3. [ ] Update the QA pipeline for the package layout.
4. [ ] Add external config.
5. [ ] Improve dry-run and report outputs.
6. [ ] Add runtime safety controls.
7. [ ] Finish documentation and release notes.
8. [ ] Run the full release gate.

## V1.1 Backlog

These are good follow-up tasks after V1 ships.

- [ ] Add multi-display awareness beyond the main display.
- [ ] Add saved path replay from JSON sample files.
- [ ] Add richer statistical quality reports across many seeds.
- [ ] Add profile comparison plots.
- [ ] Add optional report export to PNG or PDF.
- [ ] Add a native macOS wrapper only if the CLI contract has stabilized.
