# PointerFlow V2 Autonomy Roadmap

## Goal

Turn PointerFlow from a cursor motion tool into a full-autopilot macOS navigation agent that can perceive apps and system UI, decide actions, move/click/type/drag/scroll, recover from failures, and complete real desktop tasks from a natural-language CLI.

V2 stays pure CLI and intelligence-first. No GUI, installer, menu bar app, or native wrapper is part of this roadmap.

## V2 Release Definition

PointerFlow V2 is complete when:

- [x] A user can run `pointerflow agent "<task>"`.
- [x] The agent can observe macOS UI through Accessibility snapshots.
- [ ] The agent can capture screenshots as visual fallback evidence.
- [ ] The agent can execute real click, double-click, right-click, drag, scroll, typing, key press, and hotkey actions.
- [ ] The agent can navigate Finder, System Settings, menus, dialogs, windows, and file pickers.
- [x] The agent uses a provider-neutral LLM planner adapter.
- [x] The agent runs in full autopilot without confirmation prompts.
- [x] Every run is bounded by a default 300-action budget.
- [x] The agent retries failed or uncertain steps up to three times.
- [x] The agent stores local memory across runs.
- [x] Every run writes a full trace with actions, observations, screenshots, planner decisions, errors, and final report.
- [x] The release gate verifies all non-live behavior with one command.
- [x] Manual live macOS acceptance scenarios are documented.

## Product Boundaries

### In Scope

- [x] Keep `pointerflow` as the only product surface.
- [x] Add real macOS input actions beyond movement.
- [x] Add Accessibility-based UI perception.
- [x] Add screenshot capture and image evidence.
- [x] Add an LLM planner loop.
- [x] Add local memory for controls and successful workflows.
- [x] Add full run traces for audit and debugging.
- [x] Add mocked tests for action execution and agent planning.
- [x] Add manual live acceptance scripts for real macOS workflows.

### Out Of Scope

- [x] Do not build a GUI.
- [x] Do not build an installer.
- [x] Do not build a menu bar app.
- [x] Do not ship a native wrapper in this roadmap.
- [x] Do not add browser-specific automation as the primary path.
- [x] Do not claim hidden operation, bypass behavior, or platform-rule workarounds.

## Public CLI Contract

### New Commands

- [x] Add `pointerflow agent "<task>"`.
- [x] Add `pointerflow agent --task-file <path>`.
- [x] Add `pointerflow agent --budget <n>`.
- [x] Add `pointerflow agent --trace-dir <path>`.
- [x] Add `pointerflow observe`.
- [x] Add `pointerflow observe --json`.
- [x] Add `pointerflow observe --screenshot`.
- [x] Add `pointerflow actions --list`.
- [x] Add `pointerflow memory --list`.
- [x] Add `pointerflow memory --clear`.

### Environment Configuration

- [x] Support `POINTERFLOW_LLM_PROVIDER`.
- [x] Support `POINTERFLOW_LLM_MODEL`.
- [x] Support provider-specific API keys through environment variables.
- [x] Fail clearly when the LLM provider is not configured.
- [x] Document required macOS Accessibility permission.
- [x] Document required screen-recording permission for screenshots.

## Milestone 0: Baseline And Safety Contract

Lock in the current V1/V1.1 behavior before adding autonomy.

### Tasks

- [x] Run `python3 scripts/run_checks.py` and record the passing baseline.
- [x] Confirm `ROADMAP_V1.md` remains fully checked.
- [x] Confirm `pointerflow run`, `dry-run`, `plot`, `compare`, and `replay` still work.
- [x] Add `ROADMAP_V2_AUTONOMY.md`.
- [x] Add `docs/agent.md` placeholder with V2 command overview.
- [x] Document that V2 is full-autopilot, no confirmation prompts.
- [x] Document hard runtime bounds: action budget, retry limit, `Ctrl+C`, trace report.
- [x] Document no GUI, installer, menu bar app, or native wrapper.

### Acceptance Checks

- [x] V1 release gate passes before V2 changes begin.
- [x] V2 autonomy boundaries are explicit.
- [x] V2 does not weaken existing inspection/reporting commands.
- [x] V2 roadmap is checkable and action-oriented.

### Baseline Record

- Task 1/12 baseline gate: `python3 scripts/run_checks.py` passed 14/14.
- Latest report: `reports/checks/latest.json`.
- Command smoke checks: `run --help`, `dry-run`, `plot`, `compare`, and
  `replay --help`.

## Milestone 1: Real Input Action Primitives

Add the physical action layer needed for real macOS usage.

### Tasks

- [x] Add `pointerflow/actions.py`.
- [x] Define action schema for `move`.
- [x] Define action schema for `click`.
- [x] Define action schema for `double_click`.
- [x] Define action schema for `right_click`.
- [x] Define action schema for `drag`.
- [x] Define action schema for `scroll`.
- [x] Define action schema for `type_text`.
- [x] Define action schema for `press_key`.
- [x] Define action schema for `hotkey`.
- [x] Define action schema for `wait`.
- [x] Define action schema for `open_app`.
- [x] Define action schema for `menu_click`.
- [x] Add Quartz mouse down/up events for clicks.
- [x] Add Quartz scroll events.
- [x] Add Quartz keyboard events for text and hotkeys.
- [x] Reuse PointerFlow motion before click/drag endpoints.
- [x] Add action validation before event posting.
- [x] Add `--dry-run-actions` support for agent execution.
- [x] Add mocked tests for every action primitive.
- [x] Add action examples to `docs/agent.md`.

### Acceptance Checks

- [x] Every action can be validated without posting events.
- [x] Every action can be tested with mocked event posting.
- [x] Clicks and drags use generated pointer motion before final events.
- [x] Invalid action payloads fail before any real event is posted.
- [x] Existing motion tests still pass.

### Task 2 Record

- Task 2/12 release gate: `python3 scripts/run_checks.py` passed 15/15.
- Latest report: `reports/checks/latest.json`.
- New monitored step: `action_primitive_tests`.
- Focused checks: `python3 -m unittest tests.test_actions` and
  `python3 -m pointerflow.cli actions --list`.

## Milestone 2: macOS Perception Layer

Create a reliable observation model for native macOS UI.

### Tasks

- [x] Add `pointerflow/perception.py`.
- [x] Capture focused app name and process id.
- [x] Capture focused window title and bounds.
- [x] Capture visible window list.
- [x] Capture Accessibility tree for focused app.
- [x] Normalize AX roles, labels, values, enabled state, and bounds.
- [x] Include stable element paths where possible.
- [x] Capture menu bar items when available.
- [x] Capture dialogs and sheets.
- [x] Capture screenshots to report artifacts.
- [x] Add screenshot crop helpers for focused window and target bounds.
- [x] Add `pointerflow observe`.
- [x] Add `pointerflow observe --json`.
- [x] Add `pointerflow observe --screenshot`.
- [x] Add fallback observation when AX is incomplete.
- [x] Add saved AX fixture tests.
- [x] Add screenshot artifact tests that mock the capture backend.

### Acceptance Checks

- [x] Observation works without moving the cursor.
- [x] Observation JSON includes app, window, controls, bounds, roles, labels, and screenshot path.
- [x] Missing Accessibility permission produces an actionable error.
- [x] Screenshot capture failure does not crash AX-only observation.
- [x] Observations are saved in traces during agent runs.

### Task 3 Record

- Task 3/12 release gate: `python3 scripts/run_checks.py` passed 16/16.
- Latest report: `reports/checks/latest.json`.
- New monitored step: `perception_fixture_tests`.
- Focused checks: `python3 -m unittest tests.test_perception` and
  `python3 -m pointerflow.cli observe --help`.

## Milestone 3: Provider-Neutral LLM Planner

Add the intelligence layer without hardwiring one model provider.

### Tasks

- [x] Add `pointerflow/llm.py`.
- [x] Define provider adapter interface.
- [x] Load provider and model from environment variables.
- [x] Add request/response dataclasses or typed dictionaries.
- [x] Add planner prompt template for macOS navigation.
- [x] Require one JSON action per planner response.
- [x] Validate planner response against action schema.
- [x] Reject free-form or malformed planner responses.
- [x] Include task, observation, memory hits, history, and last error in planner input.
- [x] Add model-call timeout handling.
- [x] Add provider-not-configured error.
- [x] Add fake provider for tests.
- [x] Add parser tests for valid and invalid planner responses.
- [x] Add docs for provider configuration.

### Acceptance Checks

- [x] Planner output is always validated before execution.
- [x] Invalid planner output counts as a retry.
- [x] Tests do not require a real API key.
- [x] Provider configuration errors are clear.
- [x] Agent code depends on the adapter, not a specific vendor SDK.

### Task 4 Record

- Task 4/12 release gate: `python3 scripts/run_checks.py` passed 17/17.
- Latest report: `reports/checks/latest.json`.
- New monitored step: `planner_parser_tests`.
- Focused checks: `python3 -m unittest tests.test_llm` and direct
  `parse_planner_action` smoke validation.

## Milestone 4: Agent Loop

Implement the full-autopilot loop.

### Tasks

- [x] Add `pointerflow/agent.py`.
- [x] Add `pointerflow agent "<task>"`.
- [x] Add `--task-file`.
- [x] Add `--budget`, default `300`.
- [x] Add `--trace-dir`, default `reports/agent/<timestamp>/`.
- [x] Add loop step: observe.
- [x] Add loop step: retrieve memory.
- [x] Add loop step: ask planner.
- [x] Add loop step: validate action.
- [x] Add loop step: execute action.
- [x] Add loop step: observe result.
- [x] Add loop step: record trace event.
- [x] Add success stop condition.
- [x] Add action-budget stop condition.
- [x] Add `Ctrl+C` clean stop condition.
- [x] Add three-retry recovery policy.
- [x] Add stale-state detection.
- [x] Add failed-action detection.
- [x] Add final report generation.
- [x] Add fake-observation/fake-planner tests.

### Acceptance Checks

- [x] Agent can complete a mocked multi-step task.
- [x] Agent stops after 300 actions by default.
- [x] Agent retries failed steps up to three times.
- [x] Agent writes a final report on success.
- [x] Agent writes a final report on failure.
- [x] `Ctrl+C` exits cleanly without traceback.
- [x] No confirmation prompts block literal full autopilot.

### Task 5 Record

- Task 5/12 release gate: `python3 scripts/run_checks.py` passed 18/18.
- Latest report: `reports/checks/latest.json`.
- New monitored step: `agent_loop_tests`.
- Focused checks: `python3 -m unittest tests.test_agent tests.test_actions`
  and `python3 -m pointerflow.cli agent --help`.

## Milestone 5: Local Memory

Let the agent improve across runs.

### Tasks

- [x] Add `pointerflow/memory.py`.
- [x] Create memory root at `~/.pointerflow/memory/`.
- [x] Store successful control selectors in `controls.jsonl`.
- [x] Store successful workflow summaries in `workflows.jsonl`.
- [x] Store failed recovery patterns in `failures.jsonl`.
- [x] Add memory lookup by app name.
- [x] Add memory lookup by task intent.
- [x] Add memory lookup by control label/role.
- [x] Include memory hits in planner context.
- [x] Add `pointerflow memory --list`.
- [x] Add `pointerflow memory --clear`.
- [x] Add tests using temporary memory directories.
- [x] Document memory files and privacy implications.

### Acceptance Checks

- [x] Memory persists across runs.
- [x] Memory can be disabled or cleared.
- [x] Memory never stores screenshots by default.
- [x] Planner receives relevant memory hits.
- [x] Corrupt memory records are skipped with a warning.

### Task 6 Record

- Task 6/12 release gate: `python3 scripts/run_checks.py` passed 19/19.
- Latest report: `reports/checks/latest.json`.
- New monitored step: `memory_tests`.
- Focused checks: `python3 -m unittest tests.test_memory tests.test_agent`
  and `python3 -m pointerflow.cli memory --help`.

## Milestone 6: Full Trace And Reports

Make autonomous behavior debuggable.

### Tasks

- [x] Add `pointerflow/trace.py`.
- [x] Create one trace directory per agent run.
- [x] Write `trace.jsonl`.
- [x] Write `final.json`.
- [x] Save planner prompts.
- [x] Save planner responses.
- [x] Save normalized AX observations.
- [x] Save screenshots.
- [x] Save action execution results.
- [x] Save retry attempts.
- [x] Save final success/failure reason.
- [x] Add trace schema tests.
- [x] Add docs for reading traces.
- [x] Add trace summary to terminal output.

### Acceptance Checks

- [x] Every agent run has a trace directory.
- [x] Every action has before/after observation references.
- [x] Every failure has an error and recovery attempt record.
- [x] Final report includes task, status, action count, retries, artifacts, and reason.
- [x] Trace output is usable without reading terminal scrollback.

### Task 7 Record

- Task 7/12 release gate: `python3 scripts/run_checks.py` passed 20/20.
- Latest report: `reports/checks/latest.json`.
- New monitored step: `trace_schema_tests`.
- Focused checks: `python3 -m unittest tests.test_trace tests.test_agent`
  and `python3 -m pointerflow.cli agent --help`.

## Milestone 7: Core Mac Navigation Skills

Prove real app and system navigation.

### Tasks

- [x] Add app-opening helper.
- [x] Add app-focus helper.
- [x] Add window focus helper.
- [x] Add window close helper.
- [x] Add menu item selection helper.
- [x] Add dialog button selection helper.
- [x] Add text field targeting helper.
- [x] Add Finder sidebar navigation helper.
- [x] Add Finder list/table interaction helper.
- [x] Add file picker navigation helper.
- [x] Add System Settings pane navigation helper.
- [x] Add workflow fixture descriptions for manual live acceptance.
- [x] Add mocked skill tests with AX fixtures.

### Acceptance Checks

- [ ] Agent can navigate Finder in a manual live test.
- [ ] Agent can create and rename a folder in a safe test directory.
- [ ] Agent can open System Settings and navigate to Displays without changing settings.
- [ ] Agent can use menu bar navigation in a manual live test.
- [ ] Agent can handle a basic dialog in a manual live test.
- [ ] Agent can use a file picker in a manual live test.

### Task 8 Record

- Task 8/12 release gate: `python3 scripts/run_checks.py` passed 21/21.
- Latest report: `reports/checks/latest.json`.
- New monitored step: `mocked_skill_tests`.
- Focused checks: `python3 -m unittest tests.test_navigation` and direct
  `system_settings_pane_actions("Displays")` smoke validation.

## Milestone 8: QA Release Gate

Extend the release gate for autonomy.

### Tasks

- [x] Add action primitive tests to `scripts/run_checks.py`.
- [x] Add perception fixture tests to `scripts/run_checks.py`.
- [x] Add planner parser tests to `scripts/run_checks.py`.
- [x] Add agent loop tests to `scripts/run_checks.py`.
- [x] Add memory tests to `scripts/run_checks.py`.
- [x] Add trace schema tests to `scripts/run_checks.py`.
- [x] Add mocked skill tests to `scripts/run_checks.py`.
- [x] Keep existing V1 checks in the release gate.
- [x] Update `reports/checks/latest.json` summary for autonomy steps.
- [x] Add manual live test checklist under `docs/agent.md`.

### Acceptance Checks

- [x] `python3 scripts/run_checks.py` verifies all non-live autonomy behavior.
- [x] Release gate does not require real mouse movement.
- [x] Release gate does not require a real LLM API key.
- [x] Manual live checks are documented separately.
- [x] Failed autonomy checks include captured output and artifact paths.

### Task 9 Record

- Task 9/12 release gate: `python3 scripts/run_checks.py` passed 21/21.
- Latest report: `reports/checks/latest.json`.
- Report summary now lists `autonomy_steps`, `v1_steps`, and artifact paths.
- Focused checks: `python3 -m unittest tests.test_run_checks` and
  `python3 -m unittest discover -s tests`.

## Manual Live Acceptance Checklist

Run only on a macOS session with Accessibility and screen-recording permissions granted.

Live preflight on 2026-05-17 passed Python/PyObjC runtime, macOS input-event
permission, and Accessibility observation checks, but blocked live acceptance on
missing LLM provider configuration and missing Screen Recording permission for
screenshot evidence.

- [ ] `pointerflow agent "open Finder and go to Downloads"`
- [ ] `pointerflow agent "create a folder named PointerFlow Test in /tmp and rename it PointerFlow Done"`
- [ ] `pointerflow agent "open System Settings and navigate to Displays without changing anything"`
- [ ] `pointerflow agent "open Finder, use the menu bar to open a new window, then close it"`
- [ ] `pointerflow agent "use a file picker in a test app flow and choose a file from /tmp"`
- [ ] Confirm each run writes a full trace under `reports/agent/`.
- [ ] Confirm failed manual runs include screenshots, AX snapshots, planner decisions, and retry history.

## Suggested V2 Work Order

1. [x] Lock baseline and add this roadmap.
2. [x] Add input action primitives.
3. [x] Add perception and observation commands.
4. [x] Add provider-neutral LLM adapter.
5. [x] Add autonomous agent loop.
6. [x] Add local memory.
7. [x] Add full trace artifacts.
8. [x] Add Core Mac navigation skills.
9. [x] Extend the release gate.
10. [ ] Run manual live acceptance.
11. [x] Update docs and changelog.
12. [ ] Mark V2 release definition complete.

### Task 11 Record

- Task 11/12 updated `README.md` and `CHANGELOG.md`.
- `docs/agent.md` remains the detailed V2 command and manual acceptance guide.
- Manual live acceptance remains unchecked until it is run on a permissioned
  macOS session with a configured planner provider.
