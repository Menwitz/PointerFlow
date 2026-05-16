# Human-Like Mouse Motion Upgrade Roadmap

## Goal

Upgrade this project from simple cursor jumps into a visually believable human-like mouse movement engine.

The target behavior is smooth, purposeful, imperfect motion:

- [x] Cursor moves through visible intermediate points instead of teleporting.
- [x] Motion accelerates and decelerates naturally.
- [ ] Paths include subtle curve, drift, tremor, and occasional correction.
- [ ] Idle behavior looks like a person thinking or scanning, not a random screensaver.
- [x] Motion settings are configurable and testable.
- [ ] Generated movement can be inspected visually before it controls the real cursor.

## Current State

- [x] Project contains a Swift cursor mover in `mouse_mover.swift`.
- [x] Project contains a Python prototype in `human_mouse.py`.
- [x] Swift version uses `CGWarpMouseCursorPosition`, which makes the cursor jump instantly.
- [x] Python version has an early Bezier curve, jitter, and idle pause prototype.
- [x] Project has a README with setup and usage instructions.
- [x] Project has automated tests.
- [ ] Project has visual path verification.
- [x] Project has configurable movement profiles.

## Milestone 1: Choose The Main Runtime

Use Python as the main implementation unless there is a specific reason to ship a native macOS binary.

### Tasks

- [x] Decide whether Python or Swift is the source of truth.
- [x] Document the decision in `README.md`.
- [ ] Keep only one primary executable path for normal usage.
- [ ] Move experimental or legacy code into a clearly named location if it stays in the project.
- [ ] Remove the compiled `mouse_mover` binary after a reproducible build path exists.

### Acceptance Checks

- [x] A new developer can tell which file to run first.
- [x] There is no confusion between the Swift and Python implementations.
- [x] Runtime requirements are documented.

## Milestone 2: Add Project Documentation

Create basic project documentation before making the behavior more complex.

### Tasks

- [x] Create `README.md`.
- [x] Add a short project purpose section.
- [x] Add macOS Accessibility permission instructions.
- [x] Add install instructions.
- [x] Add run instructions.
- [x] Add safety notes explaining how to stop the process.
- [x] Add a short explanation of the motion model.

### Acceptance Checks

- [x] The project can be set up from the README.
- [x] The user knows how to grant permissions.
- [x] The user knows how to stop the cursor mover safely.

## Milestone 3: Split Motion Logic From macOS Event Posting

Make the movement algorithm testable without moving the real mouse.

### Tasks

- [x] Create a motion/path generation module.
- [ ] Create a macOS event posting module.
- [x] Keep the runtime loop separate from the path generator.
- [x] Make the path generator return points and timing data.
- [x] Add comments for non-obvious motion math and platform-specific calls.

### Acceptance Checks

- [x] Path generation can run without posting mouse events.
- [x] Event posting code is isolated from movement math.
- [x] The same generated path can be tested, plotted, or replayed.

## Milestone 4: Read Real Cursor And Screen State

The engine should move from the real cursor position and respect real display bounds.

### Tasks

- [ ] Read the current cursor position before each move.
- [ ] Detect the active display bounds.
- [ ] Replace hardcoded `SCREEN_WIDTH` and `SCREEN_HEIGHT`.
- [ ] Add configurable screen margins.
- [ ] Clamp generated points inside valid screen bounds.
- [ ] Handle manual user mouse movement between automated moves.

### Acceptance Checks

- [ ] Movement starts from the actual current cursor location.
- [ ] Generated paths stay inside the screen bounds.
- [ ] The script works on screens that are not `1440x900`.
- [ ] Manual user movement does not break the next generated path.

## Milestone 5: Replace Teleporting With Continuous Motion

Every normal movement should be replayed as a sequence of intermediate cursor positions.

### Tasks

- [x] Generate intermediate points between start and target.
- [x] Post one mouse move event per generated point.
- [x] Use a frame interval instead of a fixed step count.
- [x] Support short, medium, and long movements.
- [x] Ensure the final event lands exactly on the target.

### Acceptance Checks

- [ ] A movement from point A to point B is visibly continuous.
- [ ] The cursor does not jump during normal movement.
- [ ] The final cursor position is accurate.

## Milestone 6: Add Human-Like Speed Profiles

Human movement usually accelerates, reaches a peak, then slows near the destination.

### Tasks

- [x] Replace linear progress with an easing or minimum-jerk curve.
- [x] Scale movement duration by distance.
- [x] Add a configurable speed range.
- [x] Add subtle per-step timing variation.
- [x] Keep timing variation small enough that motion remains smooth.

### Suggested Timing Targets

- [ ] Short movement: 120-350 ms.
- [ ] Medium movement: 350-900 ms.
- [ ] Long movement: 900-1800 ms.
- [ ] Frame pacing: roughly 60-120 updates per second.

### Acceptance Checks

- [ ] Short movements are quick but not instant.
- [ ] Long movements are smooth and not robotic.
- [ ] The cursor visibly slows before landing.

## Milestone 7: Add Controlled Imperfection

Imperfection should make the motion believable without making it look noisy or broken.

### Tasks

- [x] Generate curved paths with distance-scaled control points.
- [x] Add low-frequency drift along the path.
- [x] Add very small high-frequency hand tremor.
- [ ] Add occasional overshoot.
- [ ] Add correction movement after overshoot.
- [ ] Add occasional pre-move hesitation.
- [x] Make imperfection intensity configurable.

### Acceptance Checks

- [ ] Motion is imperfect but still purposeful.
- [ ] The cursor does not visibly vibrate.
- [ ] Overshoot happens sometimes, not every time.
- [ ] Correction movement looks small and natural.

## Milestone 8: Add Intentful Idle Behavior

Idle behavior should look like a person pausing, thinking, scanning, or making small adjustments.

### Tasks

- [ ] Add weighted idle behavior modes.
- [ ] Add short pause mode.
- [ ] Add medium pause mode.
- [ ] Add long pause mode.
- [ ] Add tiny hover drift mode.
- [ ] Add nearby reposition mode.
- [ ] Add occasional wider scan movement.
- [ ] Avoid repeating a left-right or grid-like pattern.
- [ ] Prefer nearby targets after recent movement.

### Acceptance Checks

- [ ] The cursor spends most idle time paused or moving slightly.
- [ ] Repeated runs do not have the same rhythm.
- [ ] Movement has clusters, pauses, and direction changes.

## Milestone 9: Add Configuration Presets

Move hardcoded constants into configuration so behavior can be tuned without editing motion code.

### Tasks

- [x] Add a configuration object or file.
- [x] Add `subtle`, `normal`, and `exaggerated` presets.
- [ ] Add screen margin setting.
- [x] Add minimum and maximum movement duration settings.
- [x] Add motion intensity setting.
- [x] Add jitter intensity setting.
- [ ] Add overshoot probability setting.
- [ ] Add idle pause range settings.
- [ ] Add target region and avoid region settings.
- [x] Add optional random seed support.

### Acceptance Checks

- [ ] The user can adjust behavior without editing the algorithm.
- [x] The same movement can be reproduced with a seed.
- [x] Presets visibly change motion intensity.

## Milestone 10: Add Dry Run And Visual Verification

The project needs a way to inspect generated movement before controlling the real cursor.

### Tasks

- [ ] Add a dry-run mode.
- [ ] Print generated points and timings in dry-run mode.
- [ ] Add a plotting script for generated paths.
- [ ] Render path plots to image files.
- [ ] Add sample fixtures for short movement.
- [ ] Add sample fixtures for medium movement.
- [ ] Add sample fixtures for long movement.
- [ ] Document how to run visual verification.

### Acceptance Checks

- [ ] A path can be reviewed without moving the cursor.
- [ ] Curve, drift, tremor, overshoot, and easing are visible in plots.
- [ ] Visual samples make regressions easier to spot.

## Milestone 11: Add Automated Tests

Test the behavior that can be verified without macOS event posting.

### Tasks

- [x] Add tests for path start position.
- [x] Add tests for path end position.
- [x] Add tests for screen bounds clamping.
- [x] Add tests for duration range.
- [x] Add tests for seeded reproducibility.
- [x] Add tests for non-linear speed profile.
- [ ] Add tests for overshoot probability boundaries.
- [x] Add tests for config preset loading.

### Acceptance Checks

- [x] Tests can run without moving the real cursor.
- [x] Tests catch paths that leave the screen.
- [x] Tests catch paths that miss the target.
- [x] Tests catch broken preset configuration.

## Milestone 12: Add A CLI

The project should be easy to run with explicit modes and settings.

### Tasks

- [ ] Add a CLI entry point.
- [ ] Add `run` mode for real cursor movement.
- [ ] Add `dry-run` mode for generated path output.
- [ ] Add `plot` mode for visual path output.
- [ ] Add `--profile` option.
- [ ] Add `--seed` option.
- [ ] Add `--duration` or speed control option.
- [ ] Add `--margin` option.
- [ ] Add `--target` option for testing a specific destination.

### Acceptance Checks

- [ ] The project can be run without editing source files.
- [ ] Dry-run and real movement use the same motion generator.
- [ ] CLI help explains every option.

## Milestone 13: Package And Clean Up

Make the project maintainable after the main behavior is implemented.

### Tasks

- [ ] Add a clean project layout.
- [ ] Add dependency documentation.
- [ ] Add a reproducible setup command.
- [x] Add a reproducible test command.
- [ ] Add a reproducible visual verification command.
- [ ] Remove stale binaries or generated files from source control.
- [ ] Keep platform-specific code clearly separated.

### Acceptance Checks

- [ ] A new user can install, run, test, and verify the project from documentation.
- [ ] The motion engine can be tested independently.
- [ ] The macOS event posting layer is small and easy to audit.

## First Implementation Checklist

Start here in the next coding pass.

- [x] Create `README.md`.
- [x] Create a reusable path generator.
- [x] Add this public shape:

```python
path = generate_human_path(
    start=(120, 400),
    end=(900, 240),
    bounds=(0, 0, 1440, 900),
    profile="normal",
    seed=42,
)
```

- [x] Ensure the generated path starts at the exact start point.
- [x] Ensure the generated path ends at the exact target point.
- [x] Ensure every generated point stays inside bounds.
- [x] Ensure progress uses non-linear speed.
- [x] Add subtle curve and imperfection.
- [ ] Add dry-run output.
- [ ] Add one visual plot output.
- [x] Add basic tests for start, end, bounds, and seed reproducibility.

## Done Definition

The roadmap is complete when:

- [ ] The cursor moves smoothly and continuously.
- [ ] Motion is visually human-like without excessive shaking.
- [ ] Behavior is configurable through presets.
- [ ] The project has dry-run and plot verification.
- [x] The core motion engine has automated tests.
- [ ] Documentation explains setup, permissions, usage, verification, and stopping the script.
