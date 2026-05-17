"""macOS observation primitives for PointerFlow autonomy."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Protocol, Sequence

Bounds = tuple[float, float, float, float]
Point = tuple[float, float]

ACCESSIBILITY_PERMISSION_HELP = (
    "PointerFlow observe requires macOS Accessibility permission for the "
    "terminal or app running PointerFlow. Enable it in System Settings > "
    "Privacy & Security > Accessibility, then restart the session."
)
SCREEN_RECORDING_PERMISSION_HELP = (
    "Screenshot capture requires macOS Screen Recording permission for the "
    "terminal or app running PointerFlow."
)
DEFAULT_OBSERVE_ROOT = Path("reports") / "observe"
MAX_AX_DEPTH = 6
MAX_AX_CHILDREN = 80


class PerceptionError(RuntimeError):
    """Raised when observation cannot be completed."""


class AccessibilityPermissionError(PerceptionError):
    """Raised when macOS Accessibility permission is missing."""


class ScreenshotCaptureError(PerceptionError):
    """Raised when screenshot capture fails but AX observation can continue."""


class PerceptionBackend(Protocol):
    """Backend interface for real macOS and fixture-backed tests."""

    def focused_app(self) -> "AppSnapshot":
        """Return the focused application snapshot."""

    def focused_window(self, pid: int) -> "WindowSnapshot | None":
        """Return the focused window for the app process id."""

    def visible_windows(self) -> list["WindowSnapshot"]:
        """Return visible on-screen windows."""

    def accessibility_tree(self, pid: int) -> list["ControlSnapshot"]:
        """Return normalized controls from the focused app AX tree."""

    def capture_screenshot(self, output_path: Path, bounds: Bounds | None = None) -> Path:
        """Write a screenshot artifact and return its path."""


@dataclass(frozen=True)
class AppSnapshot:
    """Focused app identity captured without moving the cursor."""

    name: str | None
    pid: int | None
    bundle_id: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {"name": self.name, "pid": self.pid, "bundle_id": self.bundle_id}


@dataclass(frozen=True)
class WindowSnapshot:
    """Visible or focused window metadata."""

    title: str | None
    bounds: Bounds | None
    app_name: str | None = None
    pid: int | None = None
    window_id: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "bounds": _bounds_to_list(self.bounds),
            "app_name": self.app_name,
            "pid": self.pid,
            "window_id": self.window_id,
        }


@dataclass(frozen=True)
class ControlSnapshot:
    """Normalized Accessibility element used by the planner."""

    role: str | None
    label: str | None
    value: Any = None
    enabled: bool | None = None
    bounds: Bounds | None = None
    path: str | None = None
    children: tuple["ControlSnapshot", ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "label": self.label,
            "value": self.value,
            "enabled": self.enabled,
            "bounds": _bounds_to_list(self.bounds),
            "path": self.path,
            "children": [child.as_dict() for child in self.children],
        }


@dataclass(frozen=True)
class Observation:
    """Full normalized observation written by `pointerflow observe`."""

    app: AppSnapshot
    window: WindowSnapshot | None
    windows: tuple[WindowSnapshot, ...]
    controls: tuple[ControlSnapshot, ...]
    menu_items: tuple[ControlSnapshot, ...] = ()
    dialogs: tuple[ControlSnapshot, ...] = ()
    screenshot_path: str | None = None
    errors: tuple[str, ...] = ()
    captured_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def as_dict(self) -> dict[str, Any]:
        return {
            "captured_at": self.captured_at,
            "app": self.app.as_dict(),
            "window": self.window.as_dict() if self.window else None,
            "windows": [window.as_dict() for window in self.windows],
            "controls": [control.as_dict() for control in self.controls],
            "menu_items": [item.as_dict() for item in self.menu_items],
            "dialogs": [dialog.as_dict() for dialog in self.dialogs],
            "screenshot_path": self.screenshot_path,
            "errors": list(self.errors),
        }


class MacPerceptionBackend:
    """Real macOS backend using AppKit, Quartz window APIs, AX, and screencapture."""

    def focused_app(self) -> AppSnapshot:
        try:
            from AppKit import NSWorkspace
        except (ImportError, ModuleNotFoundError) as error:
            raise PerceptionError("PyObjC AppKit is required for macOS observation.") from error

        app = NSWorkspace.sharedWorkspace().frontmostApplication()
        if app is None:
            return AppSnapshot(name=None, pid=None, bundle_id=None)
        return AppSnapshot(
            name=_call_or_none(app, "localizedName"),
            pid=int(app.processIdentifier()),
            bundle_id=_call_or_none(app, "bundleIdentifier"),
        )

    def focused_window(self, pid: int) -> WindowSnapshot | None:
        app_element = self._trusted_app_element(pid)
        window = _copy_ax_attribute(app_element, "AXFocusedWindow")
        if window is None:
            return None
        return _window_from_ax(window, pid=pid)

    def visible_windows(self) -> list[WindowSnapshot]:
        try:
            from Quartz.CoreGraphics import (
                CGWindowListCopyWindowInfo,
                kCGNullWindowID,
                kCGWindowListOptionOnScreenOnly,
            )
        except (ImportError, ModuleNotFoundError) as error:
            raise PerceptionError("PyObjC Quartz is required for window observation.") from error

        snapshots = []
        for item in CGWindowListCopyWindowInfo(kCGWindowListOptionOnScreenOnly, kCGNullWindowID) or []:
            bounds = _bounds_from_mapping(item.get("kCGWindowBounds"))
            snapshots.append(
                WindowSnapshot(
                    title=item.get("kCGWindowName") or None,
                    bounds=bounds,
                    app_name=item.get("kCGWindowOwnerName") or None,
                    pid=_maybe_int(item.get("kCGWindowOwnerPID")),
                    window_id=_maybe_int(item.get("kCGWindowNumber")),
                )
            )
        return snapshots

    def accessibility_tree(self, pid: int) -> list[ControlSnapshot]:
        app_element = self._trusted_app_element(pid)
        roots = []
        for attribute in ("AXMenuBar", "AXFocusedWindow", "AXWindows"):
            value = _copy_ax_attribute(app_element, attribute)
            if isinstance(value, list):
                roots.extend(value)
            elif value is not None:
                roots.append(value)
        return [
            _control_from_ax(root, path=f"/{index}", depth=0)
            for index, root in enumerate(roots)
        ]

    def capture_screenshot(self, output_path: Path, bounds: Bounds | None = None) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        command = ["screencapture", "-x"]
        if bounds is not None:
            x, y, max_x, max_y = bounds
            command.extend(["-R", f"{int(x)},{int(y)},{int(max_x - x)},{int(max_y - y)}"])
        command.append(str(output_path))
        try:
            subprocess.run(command, check=True, capture_output=True, text=True)
        except (OSError, subprocess.CalledProcessError) as error:
            raise ScreenshotCaptureError(SCREEN_RECORDING_PERMISSION_HELP) from error
        if not output_path.exists():
            raise ScreenshotCaptureError(SCREEN_RECORDING_PERMISSION_HELP)
        return output_path

    def _trusted_app_element(self, pid: int):
        try:
            from ApplicationServices import AXIsProcessTrusted, AXUIElementCreateApplication
        except (ImportError, ModuleNotFoundError) as error:
            raise PerceptionError("PyObjC ApplicationServices is required for AX observation.") from error

        if not AXIsProcessTrusted():
            raise AccessibilityPermissionError(ACCESSIBILITY_PERMISSION_HELP)
        return AXUIElementCreateApplication(pid)


def observe(
    *,
    screenshot: bool = False,
    output_dir: Path | str | None = None,
    backend: PerceptionBackend | None = None,
) -> Observation:
    """Capture one normalized macOS UI observation without moving the cursor."""

    backend = backend or MacPerceptionBackend()
    app = backend.focused_app()
    if app.pid is None:
        raise PerceptionError("could not determine the focused macOS application.")

    errors: list[str] = []
    window = backend.focused_window(app.pid)
    windows = tuple(backend.visible_windows())
    controls = tuple(backend.accessibility_tree(app.pid))
    menu_items = tuple(_find_controls_by_role(controls, {"AXMenuBar", "AXMenuBarItem", "AXMenu"}))
    dialogs = tuple(_find_controls_by_role(controls, {"AXDialog", "AXSheet"}))
    screenshot_path = None

    if screenshot:
        target_dir = Path(output_dir) if output_dir is not None else default_observe_dir()
        screenshot_file = target_dir / "screenshot.png"
        try:
            screenshot_path = str(backend.capture_screenshot(screenshot_file))
        except ScreenshotCaptureError as error:
            errors.append(str(error))

    return Observation(
        app=app,
        window=window,
        windows=windows,
        controls=controls,
        menu_items=menu_items,
        dialogs=dialogs,
        screenshot_path=screenshot_path,
        errors=tuple(errors),
    )


def default_observe_dir(now: datetime | None = None) -> Path:
    moment = now or datetime.now(timezone.utc)
    return DEFAULT_OBSERVE_ROOT / moment.strftime("%Y%m%dT%H%M%SZ")


def save_observation_json(observation: Observation, output_path: Path | str) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(observation.as_dict(), indent=2) + "\n", encoding="utf-8")
    return path


def crop_screenshot(
    source: Path | str,
    destination: Path | str,
    bounds: Bounds,
) -> Path:
    """Crop a screenshot artifact using Pillow when it is available."""

    try:
        from PIL import Image
    except (ImportError, ModuleNotFoundError) as error:
        raise ScreenshotCaptureError("Pillow is required to crop screenshot artifacts.") from error

    source_path = Path(source)
    destination_path = Path(destination)
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    min_x, min_y, max_x, max_y = bounds
    try:
        with Image.open(source_path) as image:
            image.crop((int(min_x), int(min_y), int(max_x), int(max_y))).save(destination_path)
    except OSError as error:
        raise ScreenshotCaptureError(f"could not crop screenshot {source_path}") from error
    return destination_path


def format_observation_text(observation: Observation) -> str:
    app_name = observation.app.name or "unknown app"
    window_title = observation.window.title if observation.window else "no focused window"
    lines = [
        f"app: {app_name} (pid: {observation.app.pid})",
        f"window: {window_title}",
        f"visible_windows: {len(observation.windows)}",
        f"controls: {len(observation.controls)}",
        f"menu_items: {len(observation.menu_items)}",
        f"dialogs: {len(observation.dialogs)}",
    ]
    if observation.screenshot_path:
        lines.append(f"screenshot: {observation.screenshot_path}")
    for error in observation.errors:
        lines.append(f"warning: {error}")
    return "\n".join(lines)


def _control_from_ax(element: Any, path: str, depth: int) -> ControlSnapshot:
    role = _string_or_none(_copy_ax_attribute(element, "AXRole"))
    title = _string_or_none(_copy_ax_attribute(element, "AXTitle"))
    description = _string_or_none(_copy_ax_attribute(element, "AXDescription"))
    value = _json_safe_value(_copy_ax_attribute(element, "AXValue"))
    enabled = _bool_or_none(_copy_ax_attribute(element, "AXEnabled"))
    bounds = _bounds_from_ax(element)
    children = ()

    if depth < MAX_AX_DEPTH:
        raw_children = _copy_ax_attribute(element, "AXChildren") or []
        if isinstance(raw_children, Sequence) and not isinstance(raw_children, (str, bytes)):
            normalized_children = [
                _control_from_ax(child, path=f"{path}/{index}", depth=depth + 1)
                for index, child in enumerate(raw_children[:MAX_AX_CHILDREN])
            ]
            children = tuple(normalized_children)

    return ControlSnapshot(
        role=role,
        label=title or description,
        value=value,
        enabled=enabled,
        bounds=bounds,
        path=path,
        children=children,
    )


def _window_from_ax(element: Any, pid: int | None = None) -> WindowSnapshot:
    return WindowSnapshot(
        title=_string_or_none(_copy_ax_attribute(element, "AXTitle")),
        bounds=_bounds_from_ax(element),
        pid=pid,
    )


def _copy_ax_attribute(element: Any, attribute: str) -> Any:
    try:
        from ApplicationServices import AXUIElementCopyAttributeValue, kAXErrorSuccess
    except (ImportError, ModuleNotFoundError) as error:
        raise PerceptionError("PyObjC ApplicationServices is required for AX observation.") from error

    try:
        result = AXUIElementCopyAttributeValue(element, attribute, None)
    except TypeError:
        result = AXUIElementCopyAttributeValue(element, attribute)
    except Exception:
        return None

    if isinstance(result, tuple):
        if not result:
            return None
        error_code = result[0]
        if error_code != kAXErrorSuccess:
            return None
        return result[1] if len(result) > 1 else None
    return result


def _bounds_from_ax(element: Any) -> Bounds | None:
    position = _copy_ax_attribute(element, "AXPosition")
    size = _copy_ax_attribute(element, "AXSize")
    point = _point_from_ax_value(position)
    dimensions = _size_from_ax_value(size)
    if point is None or dimensions is None:
        return None
    return (point[0], point[1], point[0] + dimensions[0], point[1] + dimensions[1])


def _point_from_ax_value(value: Any) -> Point | None:
    if value is None:
        return None
    if hasattr(value, "x") and hasattr(value, "y"):
        return (float(value.x), float(value.y))
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)) and len(value) >= 2:
        return (float(value[0]), float(value[1]))
    return None


def _size_from_ax_value(value: Any) -> Point | None:
    if value is None:
        return None
    if hasattr(value, "width") and hasattr(value, "height"):
        return (float(value.width), float(value.height))
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)) and len(value) >= 2:
        return (float(value[0]), float(value[1]))
    return None


def _bounds_from_mapping(value: Mapping[str, Any] | None) -> Bounds | None:
    if not isinstance(value, Mapping):
        return None
    try:
        x = float(value["X"])
        y = float(value["Y"])
        width = float(value["Width"])
        height = float(value["Height"])
    except (KeyError, TypeError, ValueError):
        return None
    return (x, y, x + width, y + height)


def _find_controls_by_role(
    controls: Sequence[ControlSnapshot],
    roles: set[str],
) -> list[ControlSnapshot]:
    matches = []
    for control in controls:
        if control.role in roles:
            matches.append(control)
        matches.extend(_find_controls_by_role(control.children, roles))
    return matches


def _call_or_none(value: Any, method_name: str) -> Any:
    method = getattr(value, method_name, None)
    if method is None:
        return None
    try:
        return method()
    except Exception:
        return None


def _maybe_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _string_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _bool_or_none(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _json_safe_value(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return [_json_safe_value(item) for item in value]
    return str(value)


def _bounds_to_list(bounds: Bounds | None) -> list[float] | None:
    return [float(value) for value in bounds] if bounds is not None else None
