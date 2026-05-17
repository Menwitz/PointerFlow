from __future__ import annotations

import json
import unittest
from pathlib import Path

from pointerflow.navigation import (
    NavigationSkillError,
    app_focus_action,
    app_open_action,
    dialog_button_action,
    file_picker_choose_action,
    finder_item_action,
    finder_sidebar_action,
    menu_item_action,
    system_settings_pane_actions,
    text_field_action,
    window_close_action,
    window_focus_action,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
AX_FIXTURE_PATH = PROJECT_ROOT / "fixtures" / "ax_focused_app.json"
WORKFLOW_FIXTURE_PATH = PROJECT_ROOT / "fixtures" / "navigation_workflows.json"


class NavigationTests(unittest.TestCase):
    def observation(self):
        payload = json.loads(AX_FIXTURE_PATH.read_text(encoding="utf-8"))
        payload["controls"][0]["children"].extend(
            [
                {
                    "role": "AXButton",
                    "label": "Downloads",
                    "value": None,
                    "enabled": True,
                    "bounds": [16, 160, 180, 188],
                    "path": "/0/sidebar/downloads",
                    "children": [],
                },
                {
                    "role": "AXRow",
                    "label": "report.pdf",
                    "value": None,
                    "enabled": True,
                    "bounds": [220, 180, 620, 214],
                    "path": "/0/list/0",
                    "children": [],
                },
            ]
        )
        payload["dialogs"] = [payload["controls"][0]["children"][2]]
        return payload

    def test_app_open_and_focus_helpers(self):
        self.assertEqual(app_open_action("Finder"), {"type": "open_app", "app": "Finder"})
        self.assertEqual(app_focus_action("Finder"), {"type": "open_app", "app": "Finder"})

    def test_window_helpers(self):
        observe = self.observation()

        focus = window_focus_action(observe, "Downloads")
        close = window_close_action()

        self.assertEqual(focus["type"], "click")
        self.assertEqual(focus["x"], 500.0)
        self.assertEqual(focus["y"], 390.0)
        self.assertEqual(close, {"type": "hotkey", "keys": ["command", "w"]})

    def test_menu_and_dialog_helpers(self):
        observe = self.observation()

        menu = menu_item_action(["File", "New Window"])
        dialog = dialog_button_action(observe, "Cancel")

        self.assertEqual(menu, {"type": "menu_click", "path": ["File", "New Window"]})
        self.assertEqual(dialog["type"], "click")
        self.assertEqual(dialog["x"], 565.0)

    def test_text_field_and_finder_helpers(self):
        observe = self.observation()

        text_field = text_field_action(observe, "Search")
        sidebar = finder_sidebar_action(observe, "Downloads")
        item = finder_item_action(observe, "report.pdf", open_item=True)
        picker = file_picker_choose_action(observe, "report.pdf")

        self.assertEqual(text_field["type"], "click")
        self.assertEqual(sidebar["type"], "click")
        self.assertEqual(item["type"], "double_click")
        self.assertEqual(picker["type"], "double_click")

    def test_system_settings_pane_helper(self):
        actions = system_settings_pane_actions("Displays")

        self.assertEqual(actions[0], {"type": "open_app", "app": "System Settings"})
        self.assertEqual(actions[1], {"type": "hotkey", "keys": ["command", "f"]})
        self.assertEqual(actions[2], {"type": "type_text", "text": "Displays"})
        self.assertEqual(actions[3], {"type": "press_key", "key": "enter"})

    def test_missing_control_raises_clear_error(self):
        with self.assertRaises(NavigationSkillError) as context:
            finder_sidebar_action(self.observation(), "Applications")

        self.assertIn("Applications", str(context.exception))

    def test_manual_workflow_fixture_describes_live_acceptance(self):
        payload = json.loads(WORKFLOW_FIXTURE_PATH.read_text(encoding="utf-8"))
        workflow_names = {workflow["name"] for workflow in payload["manual_live_workflows"]}

        self.assertIn("finder_downloads", workflow_names)
        self.assertIn("system_settings_displays", workflow_names)
        self.assertIn("file_picker_choose_tmp", workflow_names)


if __name__ == "__main__":
    unittest.main()
