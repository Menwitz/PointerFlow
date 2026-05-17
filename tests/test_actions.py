from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from pointerflow.actions import (
    ACTION_SCHEMAS,
    ActionExecutor,
    ActionValidationError,
    action_schema_catalog,
    validate_action,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class RecordingActionBackend:
    def __init__(self):
        self.cursor = (100.0, 100.0)
        self.bounds = [(0.0, 0.0, 1000.0, 800.0)]
        self.events = []

    def get_cursor_position(self):
        return self.cursor

    def get_active_display_bounds(self):
        return self.bounds

    def post_mouse_move(self, x, y):
        self.cursor = (x, y)
        self.events.append(("move", round(x, 3), round(y, 3)))

    def post_mouse_drag(self, x, y, button="left"):
        self.cursor = (x, y)
        self.events.append(("drag", round(x, 3), round(y, 3), button))

    def post_mouse_button(self, x, y, button, pressed):
        self.events.append(("button", round(x, 3), round(y, 3), button, pressed))

    def post_mouse_click(self, x, y, button="left", click_count=1):
        self.events.append(("click", round(x, 3), round(y, 3), button, click_count))

    def post_scroll(self, dx, dy):
        self.events.append(("scroll", dx, dy))

    def post_text(self, text):
        self.events.append(("text", text))

    def post_key_press(self, key, modifiers=()):
        self.events.append(("key", key, tuple(modifiers)))

    def open_app(self, app_name):
        self.events.append(("open_app", app_name))

    def menu_click(self, path):
        self.events.append(("menu_click", tuple(path)))


class ActionTests(unittest.TestCase):
    def execute(self, payload):
        backend = RecordingActionBackend()
        executor = ActionExecutor(backend=backend, sleep=lambda _seconds: None)
        result = executor.execute(payload)
        return result, backend

    def test_schema_catalog_lists_every_action_type(self):
        names = {schema["type"] for schema in action_schema_catalog()}

        self.assertEqual(names, set(ACTION_SCHEMAS))
        self.assertIn("click", names)
        self.assertIn("menu_click", names)

    def test_schema_catalog_examples_validate(self):
        for schema in action_schema_catalog():
            with self.subTest(action=schema["type"]):
                example = schema["example"]
                self.assertEqual(example["type"], schema["type"])
                self.assertEqual(validate_action(example).type, schema["type"])

    def test_validate_every_action_without_posting_events(self):
        payloads = [
            {"type": "move", "x": 150, "y": 160},
            {"type": "click", "x": 150, "y": 160},
            {"type": "double_click", "x": 150, "y": 160},
            {"type": "right_click", "x": 150, "y": 160},
            {"type": "drag", "from": [150, 160], "to": [250, 260]},
            {"type": "scroll", "dy": -120, "dx": 10, "x": 150, "y": 160},
            {"type": "type_text", "text": "PointerFlow"},
            {"type": "press_key", "key": "enter"},
            {"type": "hotkey", "keys": ["command", "space"]},
            {"type": "wait", "seconds": 0.25},
            {"type": "open_app", "app": "Finder"},
            {"type": "menu_click", "path": ["File", "New Window"]},
            {"type": "done", "success": True, "reason": "complete"},
        ]

        validated = [validate_action(payload).as_dict() for payload in payloads]

        self.assertEqual([payload["type"] for payload in validated], [payload["type"] for payload in payloads])

    def test_dry_run_actions_validates_without_backend_events(self):
        backend = RecordingActionBackend()
        executor = ActionExecutor(backend=backend, dry_run_actions=True)

        result = executor.execute({"type": "click", "x": 200, "y": 250})

        self.assertEqual(result.status, "validated")
        self.assertTrue(result.dry_run)
        self.assertEqual(result.events, ("move", "click"))
        self.assertEqual(backend.events, [])

    def test_invalid_payload_fails_before_posting_events(self):
        backend = RecordingActionBackend()
        executor = ActionExecutor(backend=backend)

        with self.assertRaises(ActionValidationError):
            executor.execute({"type": "click", "x": "bad", "y": 250})

        self.assertEqual(backend.events, [])

    def test_click_uses_pointerflow_motion_before_final_event(self):
        result, backend = self.execute(
            {
                "type": "click",
                "x": 220,
                "y": 260,
                "seed": 7,
                "bounds": [0, 0, 1000, 800],
                "speed_scale": 10,
            }
        )

        self.assertEqual(result.status, "executed")
        self.assertGreater(len(backend.events), 2)
        self.assertEqual(backend.events[-1], ("click", 220, 260, "left", 1))
        self.assertEqual(backend.events[-2][0], "move")

    def test_drag_uses_pointerflow_motion_and_button_events(self):
        _result, backend = self.execute(
            {
                "type": "drag",
                "from": [180, 200],
                "to": [300, 220],
                "seed": 3,
                "bounds": [0, 0, 1000, 800],
                "speed_scale": 10,
            }
        )

        event_names = [event[0] for event in backend.events]

        self.assertIn("move", event_names)
        self.assertIn("drag", event_names)
        self.assertEqual(backend.events[-1], ("button", 300, 220, "left", False))
        self.assertIn(("button", 180, 200, "left", True), backend.events)

    def test_every_action_executes_with_mocked_backend(self):
        cases = [
            ({"type": "move", "x": 150, "y": 160, "speed_scale": 10}, "move"),
            ({"type": "click", "x": 150, "y": 160, "speed_scale": 10}, "click"),
            ({"type": "double_click", "x": 150, "y": 160, "speed_scale": 10}, "click"),
            ({"type": "right_click", "x": 150, "y": 160, "speed_scale": 10}, "click"),
            ({"type": "drag", "from": [150, 160], "to": [250, 260], "speed_scale": 10}, "drag"),
            ({"type": "scroll", "dy": -120, "dx": 10}, "scroll"),
            ({"type": "type_text", "text": "PointerFlow"}, "text"),
            ({"type": "press_key", "key": "enter"}, "key"),
            ({"type": "hotkey", "keys": ["command", "space"]}, "key"),
            ({"type": "wait", "seconds": 0.01}, None),
            ({"type": "open_app", "app": "Finder"}, "open_app"),
            ({"type": "menu_click", "path": ["File", "New Window"]}, "menu_click"),
            ({"type": "done", "success": True, "reason": "complete"}, None),
        ]

        for payload, expected_event in cases:
            with self.subTest(action=payload["type"]):
                _result, backend = self.execute(payload)
                event_names = [event[0] for event in backend.events]
                if expected_event is None:
                    self.assertEqual(event_names, [])
                else:
                    self.assertIn(expected_event, event_names)

    def test_action_list_cli_outputs_schema_json(self):
        result = subprocess.run(
            [sys.executable, "-m", "pointerflow.cli", "actions", "--list"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            check=True,
            text=True,
        )

        payload = json.loads(result.stdout)
        names = {action["type"] for action in payload["actions"]}

        self.assertIn("click", names)
        self.assertIn("hotkey", names)
        self.assertIn("done", names)


if __name__ == "__main__":
    unittest.main()
