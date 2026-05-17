# Changelog

## Unreleased

### Added

- Multi-display real replay selection with `--display cursor`, `--display main`,
  `--display all`, and 1-based active display indexes.
- Saved JSON path replay through `pointerflow replay --input <path>`.
- Per-profile seed-sweep statistics in `reports/checks/motion_quality.json`.
- Profile comparison SVG reports through `pointerflow compare`.
- Optional PDF export for `pointerflow plot` and `pointerflow compare`.
- Native macOS wrapper readiness criteria in `docs/native-wrapper.md`.
- V2 autonomy roadmap and CLI preview with `agent`, `observe`, `actions`, and
  `memory` command surfaces.
- Validated action primitives for move, click, double-click, right-click, drag,
  scroll, typing, key press, hotkey, wait, app open, menu click, and agent stop.
- macOS observation model with focused app/window metadata, visible windows,
  normalized AX controls, screenshot artifacts, and mocked fixture tests.
- Provider-neutral planner adapter with strict JSON action parsing, fake test
  provider, and environment-based provider configuration.
- Bounded autonomous agent loop with action budget, retry policy, local memory,
  full trace artifacts, and mocked non-live tests.
- Core macOS navigation helpers for apps, windows, menus, dialogs, Finder,
  file pickers, and System Settings flows.
- Autonomy release-gate steps and report summary fields in
  `reports/checks/latest.json`.

## 0.1.0 - PointerFlow V1

Initial V1 release candidate.

### Added

- Packaged `pointerflow` CLI with `run`, `dry-run`, and `plot` commands.
- TOML profile loading with built-in profile overrides.
- CSV and JSON dry-run output, including file output for downstream inspection.
- SVG path reports with quality metrics and timestamped default report paths.
- Bounded real replay controls: `--once`, `--count`, `--max-duration`, and
  `--no-idle`.
- Local release gate through `python3 scripts/run_checks.py`.

### Changed

- Moved the source-of-truth implementation into the `pointerflow/` package.
- Kept `human_mouse.py` and the top-level modules as compatibility shims.
- Updated documentation to use `pointerflow` as the primary command.

### Safety

- Real cursor replay keeps the macOS Accessibility requirement explicit.
- `KeyboardInterrupt` exits cleanly without a traceback.
- Missing runtime support reports actionable errors before replay continues.
