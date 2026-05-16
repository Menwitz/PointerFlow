# Human Mouse Motion Simulator

This project experiments with macOS cursor movement that looks visually smooth and human-like. The current goal is to replace simple point-to-point cursor jumps with purposeful, imperfect motion that can be tested before it controls the real mouse.

## Runtime Decision

Python is the source of truth for the next implementation phase.

The Python prototype in `human_mouse.py` already contains Bezier paths, timing variation, and idle pauses, so it is the fastest place to evolve the motion model. The Swift file is kept as a small macOS reference implementation for now, but normal development should happen in Python until a native binary is required.

## Requirements

- macOS
- Python 3
- PyObjC with Quartz bindings for real cursor movement
- macOS Accessibility permission for the terminal or app running the script

Install the Python dependency when it is missing:

```bash
python3 -m pip install pyobjc-framework-Quartz
```

## macOS Accessibility Permission

Real cursor movement requires Accessibility access.

1. Open System Settings.
2. Go to Privacy & Security.
3. Open Accessibility.
4. Enable the terminal application or Codex app that runs this project.
5. Restart the terminal session if events are not posted after granting permission.

## Running The Current Prototype

Run the Python prototype:

```bash
python3 human_mouse.py
```

The script currently runs continuously and chooses random targets on a hardcoded `1440x900` screen. This will be replaced by real display detection in a later roadmap task.

## Stopping The Script

Use `Ctrl+C` in the terminal that started the script.

If the terminal is unavailable, use Activity Monitor or `pkill` from another terminal to stop the Python process:

```bash
pkill -f human_mouse.py
```

## Current Motion Model

The current Python prototype:

- Generates a cubic Bezier curve between the start and target.
- Adds small random jitter to each point.
- Adds variable sleep time between cursor events.
- Adds random idle pauses between movements.

The roadmap in `ROADMAP.md` tracks the upgrade from this prototype to a testable motion engine with real screen bounds, duration-based speed profiles, configurable imperfection, dry-run output, plots, and automated tests.

## Verification Commands

Run a Python syntax check:

```bash
python3 -m py_compile human_mouse.py
```

Build-check the Swift reference file without replacing the checked-in binary:

```bash
swiftc mouse_mover.swift -o /tmp/mouse_mover_build_check
```

Automated tests, dry-run verification, plotting, and reporting commands will be added as the roadmap tasks are implemented.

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
