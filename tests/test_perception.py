from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from pointerflow.perception import (
    ACCESSIBILITY_PERMISSION_HELP,
    AccessibilityPermissionError,
    AppSnapshot,
    ControlSnapshot,
    ScreenshotCaptureError,
    WindowSnapshot,
    crop_screenshot,
    default_observe_dir,
    format_observation_text,
    observe,
    save_observation_json,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_PATH = PROJECT_ROOT / "fixtures" / "ax_focused_app.json"


class FixturePerceptionBackend:
    def __init__(self, fixture, screenshot_error=None):
        self.fixture = fixture
        self.screenshot_error = screenshot_error
        self.screenshot_requests = []
        self.cursor_methods_called = False

    def focused_app(self):
        app = self.fixture["app"]
        return AppSnapshot(
            name=app["name"],
            pid=app["pid"],
            bundle_id=app["bundle_id"],
        )

    def focused_window(self, pid):
        self.assert_pid(pid)
        return _window_from_fixture(self.fixture["window"])

    def visible_windows(self):
        return [_window_from_fixture(window) for window in self.fixture["windows"]]

    def accessibility_tree(self, pid):
        self.assert_pid(pid)
        return [_control_from_fixture(control) for control in self.fixture["controls"]]

    def capture_screenshot(self, output_path, bounds=None):
        self.screenshot_requests.append((Path(output_path), bounds))
        if self.screenshot_error is not None:
            raise self.screenshot_error
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"fake png")
        return Path(output_path)

    def assert_pid(self, pid):
        if pid != self.fixture["app"]["pid"]:
            raise AssertionError(f"unexpected pid {pid}")


class MissingPermissionBackend(FixturePerceptionBackend):
    def focused_window(self, pid):
        raise AccessibilityPermissionError(ACCESSIBILITY_PERMISSION_HELP)


class PerceptionTests(unittest.TestCase):
    def load_fixture(self):
        return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def test_observe_normalizes_ax_fixture_with_screenshot_path(self):
        fixture = self.load_fixture()
        backend = FixturePerceptionBackend(fixture)
        with tempfile.TemporaryDirectory() as directory:
            observation = observe(
                screenshot=True,
                output_dir=directory,
                backend=backend,
            )

        payload = observation.as_dict()

        self.assertEqual(payload["app"]["name"], "Finder")
        self.assertEqual(payload["window"]["title"], "Downloads")
        self.assertEqual(payload["controls"][0]["role"], "AXWindow")
        self.assertEqual(payload["controls"][0]["children"][1]["label"], "Search")
        self.assertEqual(payload["controls"][0]["bounds"], [100.0, 80.0, 900.0, 700.0])
        self.assertTrue(payload["screenshot_path"].endswith("screenshot.png"))
        self.assertEqual(payload["menu_items"][0]["role"], "AXMenuBar")
        self.assertEqual(payload["dialogs"][0]["role"], "AXDialog")

    def test_observation_text_summary_does_not_require_cursor_movement(self):
        fixture = self.load_fixture()
        backend = FixturePerceptionBackend(fixture)

        observation = observe(backend=backend)
        summary = format_observation_text(observation)

        self.assertIn("app: Finder", summary)
        self.assertIn("window: Downloads", summary)
        self.assertFalse(backend.cursor_methods_called)

    def test_missing_accessibility_permission_is_actionable(self):
        backend = MissingPermissionBackend(self.load_fixture())

        with self.assertRaises(AccessibilityPermissionError) as context:
            observe(backend=backend)

        self.assertIn("System Settings", str(context.exception))
        self.assertIn("Accessibility", str(context.exception))

    def test_screenshot_failure_keeps_ax_observation(self):
        backend = FixturePerceptionBackend(
            self.load_fixture(),
            screenshot_error=ScreenshotCaptureError("screen capture denied"),
        )
        with tempfile.TemporaryDirectory() as directory:
            observation = observe(
                screenshot=True,
                output_dir=directory,
                backend=backend,
            )

        payload = observation.as_dict()

        self.assertIsNone(payload["screenshot_path"])
        self.assertEqual(payload["app"]["name"], "Finder")
        self.assertEqual(payload["errors"], ["screen capture denied"])

    def test_save_observation_json_writes_report_artifact(self):
        observation = observe(backend=FixturePerceptionBackend(self.load_fixture()))
        with tempfile.TemporaryDirectory() as directory:
            output_path = save_observation_json(
                observation,
                Path(directory) / "observation.json",
            )
            payload = json.loads(output_path.read_text(encoding="utf-8"))

        self.assertEqual(payload["app"]["bundle_id"], "com.apple.finder")
        self.assertEqual(payload["windows"][0]["window_id"], 7)

    def test_default_observe_dir_uses_report_tree(self):
        path = default_observe_dir()

        self.assertEqual(path.parts[0:2], ("reports", "observe"))

    def test_crop_screenshot_reports_missing_pillow_as_capture_error(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "missing.png"
            destination = Path(directory) / "crop.png"

            with self.assertRaises(ScreenshotCaptureError):
                crop_screenshot(source, destination, (0, 0, 10, 10))


def _window_from_fixture(payload):
    return WindowSnapshot(
        title=payload["title"],
        bounds=tuple(payload["bounds"]),
        app_name=payload["app_name"],
        pid=payload["pid"],
        window_id=payload["window_id"],
    )


def _control_from_fixture(payload):
    return ControlSnapshot(
        role=payload["role"],
        label=payload["label"],
        value=payload["value"],
        enabled=payload["enabled"],
        bounds=tuple(payload["bounds"]) if payload["bounds"] is not None else None,
        path=payload["path"],
        children=tuple(_control_from_fixture(child) for child in payload["children"]),
    )


if __name__ == "__main__":
    unittest.main()
