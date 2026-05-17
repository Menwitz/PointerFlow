# PointerFlow V2 Agent

PointerFlow V2 is planned as a pure command-line macOS autonomy layer. The
agent keeps `pointerflow` as the only product surface and extends V1 cursor
motion into real desktop usage through perception, planning, actions, memory,
and traceable reports.

This document is the placeholder contract for the V2 implementation. Commands
listed here are not release-ready until their roadmap items are checked in
`ROADMAP_V2_AUTONOMY.md`.

## Command Overview

The primary V2 command is planned as:

```bash
pointerflow agent "<task>"
```

Additional planned entry points:

```bash
pointerflow agent --task-file <path>
pointerflow agent --budget <n>
pointerflow agent --trace-dir <path>
pointerflow observe
pointerflow observe --json
pointerflow observe --screenshot
pointerflow actions --list
pointerflow memory --list
pointerflow memory --clear
```

## Action Examples

Agent planners will emit one validated JSON action at a time. The action layer
can also be dry-run by the future agent loop before any event posting.

```json
{"type": "move", "x": 640, "y": 420}
{"type": "click", "x": 640, "y": 420}
{"type": "double_click", "x": 640, "y": 420}
{"type": "right_click", "x": 640, "y": 420}
{"type": "drag", "from": [200, 300], "to": [600, 300]}
{"type": "scroll", "dy": -480, "x": 640, "y": 420}
{"type": "type_text", "text": "PointerFlow"}
{"type": "press_key", "key": "enter"}
{"type": "hotkey", "keys": ["command", "space"]}
{"type": "wait", "seconds": 0.5}
{"type": "open_app", "app": "Finder"}
{"type": "menu_click", "path": ["File", "New Window"]}
{"type": "done", "success": true, "reason": "Task completed"}
```

The available schema catalog is exposed through:

```bash
pointerflow actions --list
```

## Observation Examples

The observation command captures the focused app, focused window, visible
windows, normalized Accessibility controls, menu-related controls when
available, dialogs or sheets, and optional screenshot evidence.

```bash
pointerflow observe
pointerflow observe --json
pointerflow observe --screenshot --json
```

Screenshots are written below `reports/observe/<timestamp>/` by default. If
screen capture fails, AX-only observation should still return and include a
warning in the observation errors.

## Planner Provider Configuration

The planner loads providers from environment variables:

```bash
export POINTERFLOW_LLM_PROVIDER=ollama
export POINTERFLOW_LLM_MODEL=<local-model-tag>
```

Supported provider names:

- `ollama` uses the local Ollama server and does not require an API key.
  PointerFlow disables Ollama thinking mode for planner calls and caps output
  length so local models return one action instead of long reasoning text.
- `openai` uses `OPENAI_API_KEY`.
- `anthropic` uses `ANTHROPIC_API_KEY`.
- `command` uses `POINTERFLOW_LLM_COMMAND` for a local JSON-in/stdout adapter.
  The command is parsed with shell-style quoting, so paths and arguments with
  spaces can be wrapped in quotes.
- `fake` is reserved for tests and non-live fixtures.

Optional provider gateway overrides:

- `OLLAMA_BASE_URL` overrides the local Ollama base URL. It defaults to
  `http://127.0.0.1:11434` and PointerFlow calls `/api/chat`.
- `OPENAI_BASE_URL` overrides the OpenAI-compatible chat completions endpoint.
- `ANTHROPIC_BASE_URL` overrides the Anthropic-compatible messages endpoint.

Local Ollama setup example:

```bash
ollama pull llama3.1:8b
ollama list

export POINTERFLOW_LLM_PROVIDER=ollama
export POINTERFLOW_LLM_MODEL=llama3.1:8b
```

Use the exact model tag shown by `ollama list`. `llama3.1:8b` is a lighter
local default for cost-controlled live testing; larger models may plan better
but are slower to load and run.

The planner prompt includes the task, latest observation, memory hits, action
history, last error, and the current action schema catalog. Model responses must
be exactly one JSON object that validates as a supported action.

## Local Memory

Agent memory is stored locally under `~/.pointerflow/memory/` by default:

- `controls.jsonl` stores successful control labels, roles, paths, and bounds.
- `workflows.jsonl` stores successful task summaries.
- `failures.jsonl` stores failed task reasons for recovery context.

Screenshots are not stored in memory by default. They remain trace artifacts
under `reports/agent/`.

```bash
pointerflow memory --list
pointerflow memory --clear
```

Set `POINTERFLOW_MEMORY_DISABLED=1` to disable reads and writes. Set
`POINTERFLOW_MEMORY_ROOT=<path>` to use a different memory directory for tests
or isolated runs.

## Reading Traces

Each agent run writes one directory under `reports/agent/<timestamp>/` unless
`--trace-dir` is provided.

Key files:

- `trace.jsonl` is the event stream for actions, retries, done signals, and the
  final result.
- `final.json` contains the task, status, action count, retries, artifacts, and
  final reason.
- `observations/*.json` contains normalized AX observations before and after
  actions.
- `planner_prompts/*.json` stores the exact planner prompt payload.
- `planner_responses/*.json` stores the raw planner response text and provider
  metadata.

Trace events reference artifact paths relative to the run directory, so a run
can be inspected without terminal scrollback.

## Core Navigation Helpers

The V2 helper layer maps normalized observations to action payloads for common
macOS flows:

- app open and focus
- window focus and close
- menu item selection
- dialog button selection
- text field targeting
- Finder sidebar and item selection
- file picker item choice
- System Settings pane search

Manual workflow fixture descriptions live in
`fixtures/navigation_workflows.json`.

## Manual Live Acceptance

Run only on a macOS session with Accessibility and Screen Recording granted:

```bash
python3 scripts/run_live_acceptance.py
```

The preflight checks the Python/PyObjC runtime, macOS input-event permission,
planner provider environment, one non-executed planner smoke decision,
Accessibility observation, and screenshot capture. It writes a structured
readiness report to
`reports/agent/live_acceptance/latest.json`.
The preflight exits successfully only when live acceptance is ready to run.
The `fake` planner provider is rejected here because it is only valid for
mocked tests.

Provider variables can also be loaded from a private local file:

```bash
cat > .pointerflow-live.env <<'EOF'
POINTERFLOW_LLM_PROVIDER=ollama
POINTERFLOW_LLM_MODEL=llama3.1:8b
EOF

python3 scripts/run_live_acceptance.py --env-file .pointerflow-live.env
```

For hosted fallback testing, replace those lines with `openai` plus
`OPENAI_API_KEY`, or `anthropic` plus `ANTHROPIC_API_KEY`.

After preflight is ready, run the real desktop-control scenarios:

```bash
python3 scripts/run_live_acceptance.py --execute
```

Executed scenarios are counted as passing only when `pointerflow agent` exits
successfully and the scenario trace directory contains both `final.json` and
`trace.jsonl` with a successful final status.
Preflight checks default to a 60-second timeout, while executed live scenarios
default to 300 seconds and can be adjusted with `--scenario-timeout`. Local
Ollama models may also need a larger per-planner-call timeout through
`--planner-timeout`.
Run one scenario at a time while debugging live desktop behavior:

```bash
python3 scripts/run_live_acceptance.py --execute --scenario finder_downloads --scenario-timeout 300 --planner-timeout 180
```

The scenario set matches the manual checklist:

```bash
pointerflow agent "open Finder and go to Downloads"
pointerflow agent "create a folder named PointerFlow Test in /tmp and rename it PointerFlow Done"
pointerflow agent "open System Settings and navigate to Displays without changing anything"
pointerflow agent "open Finder, use the menu bar to open a new window, then close it"
pointerflow agent "use a file picker in a test app flow and choose a file from /tmp"
```

For each run, confirm a full trace appears under `reports/agent/` and failed
runs include screenshots, AX snapshots, planner decisions, and retry history.

## Autopilot Contract

V2 targets literal full autopilot from the CLI. Once started, the agent should
not stop for confirmation prompts before it performs planned actions. The safety
model is bounded execution, explicit permissions, observable traces, and a clean
manual stop path.

Runtime bounds planned for V2:

- Default action budget: `300` actions.
- Retry limit: up to `3` retries for failed or uncertain steps.
- Manual stop: `Ctrl+C` exits cleanly and writes the final trace report.
- Trace output: every run writes observations, planner decisions, actions,
  errors, screenshots when available, and the final report under
  `reports/agent/<timestamp>/`.

The first agent command surface is:

```bash
pointerflow agent "<task>"
pointerflow agent --task-file task.txt
pointerflow agent --budget 300
pointerflow agent --trace-dir reports/agent/manual-test
pointerflow agent "<task>" --env-file .pointerflow-live.env
pointerflow agent "<task>" --planner-timeout 180
pointerflow agent "<task>" --dry-run-actions
```

## Platform Permissions

The agent will require macOS permissions for real usage:

- Accessibility permission for the terminal or app running PointerFlow, so the
  agent can read Accessibility snapshots and post input events.
- Screen Recording permission for screenshot evidence and visual fallback
  observations.

Missing permissions should produce actionable errors. Non-live tests and the
release gate must not require real mouse movement, real Accessibility access, a
screen recording grant, or a real LLM API key.

## Boundaries

V2 is intentionally intelligence-first and CLI-only:

- No GUI.
- No installer.
- No menu bar app.
- No native wrapper in this roadmap.
- No browser-specific automation as the primary path.
- No hidden-operation, bypass behavior, or platform-rule workaround claims.

## Verification

The non-live release gate remains:

```bash
python3 scripts/run_checks.py
```

The gate writes the latest result to `reports/checks/latest.json`. V2 work must
extend this gate for mocked autonomy behavior as each subsystem lands, while
keeping the existing V1 motion, reporting, and replay checks intact.
