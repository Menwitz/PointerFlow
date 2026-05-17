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
