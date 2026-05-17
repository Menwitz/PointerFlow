"""Validated macOS action primitives for PointerFlow autonomy."""

from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Protocol, Sequence

from pointerflow.motion import generate_human_path

Point = tuple[float, float]
Bounds = tuple[float, float, float, float]
ActionPayload = Mapping[str, Any]

DEFAULT_ACTION_BOUNDS: Bounds = (0.0, 0.0, 1440.0, 900.0)
DEFAULT_ACTION_PROFILE = "normal"
MAX_WAIT_SECONDS = 60.0

MODIFIER_KEYS = frozenset({"command", "cmd", "shift", "option", "alt", "control", "ctrl", "fn"})

KEY_ALIASES = {
    "return": "enter",
    "esc": "escape",
    "del": "delete",
    "spacebar": "space",
    "cmd": "command",
    "ctrl": "control",
    "alt": "option",
}


class ActionValidationError(ValueError):
    """Raised before execution when an action payload is malformed."""


class ActionExecutionError(RuntimeError):
    """Raised when a validated action cannot be executed by the backend."""


class ActionBackend(Protocol):
    """Backend interface used by the executor and mocked by tests."""

    def get_cursor_position(self) -> Point:
        """Return the current cursor position."""

    def get_active_display_bounds(self) -> Sequence[Bounds]:
        """Return active display bounds for PointerFlow motion generation."""

    def post_mouse_move(self, x: float, y: float) -> None:
        """Post one cursor movement event."""

    def post_mouse_drag(self, x: float, y: float, button: str = "left") -> None:
        """Post one dragged cursor movement event."""

    def post_mouse_button(self, x: float, y: float, button: str, pressed: bool) -> None:
        """Post one mouse button down or up event."""

    def post_mouse_click(self, x: float, y: float, button: str = "left", click_count: int = 1) -> None:
        """Post one click or double-click event."""

    def post_scroll(self, dx: float, dy: float) -> None:
        """Post one scroll event."""

    def post_text(self, text: str) -> None:
        """Type text through keyboard events."""

    def post_key_press(self, key: str, modifiers: Sequence[str] = ()) -> None:
        """Post one key press with optional modifier keys."""

    def open_app(self, app_name: str) -> None:
        """Open or focus a macOS application."""

    def menu_click(self, path: Sequence[str]) -> None:
        """Click a menu bar item by path."""


@dataclass(frozen=True)
class ActionSchema:
    """Public schema metadata for one supported action type."""

    name: str
    required: tuple[str, ...]
    optional: tuple[str, ...]
    description: str
    example: Mapping[str, Any]

    def as_dict(self) -> dict[str, object]:
        return {
            "type": self.name,
            "required": list(self.required),
            "optional": list(self.optional),
            "description": self.description,
            "example": dict(self.example),
        }


@dataclass(frozen=True)
class ValidatedAction:
    """Normalized action payload after schema validation."""

    type: str
    payload: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {"type": self.type, **self.payload}


@dataclass(frozen=True)
class ActionResult:
    """Structured execution result for traces and dry-run action checks."""

    action: dict[str, Any]
    status: str
    dry_run: bool
    events: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "status": self.status,
            "dry_run": self.dry_run,
            "events": list(self.events),
        }


ACTION_SCHEMAS: dict[str, ActionSchema] = {
    "move": ActionSchema(
        name="move",
        required=("x", "y"),
        optional=("bounds", "profile", "seed", "speed_scale"),
        description="Move the cursor to a screen coordinate using PointerFlow motion.",
        example={"type": "move", "x": 640, "y": 420},
    ),
    "click": ActionSchema(
        name="click",
        required=("x", "y"),
        optional=("bounds", "profile", "seed", "speed_scale"),
        description="Move to a coordinate and perform a left click.",
        example={"type": "click", "x": 640, "y": 420},
    ),
    "double_click": ActionSchema(
        name="double_click",
        required=("x", "y"),
        optional=("bounds", "profile", "seed", "speed_scale"),
        description="Move to a coordinate and perform a left double-click.",
        example={"type": "double_click", "x": 640, "y": 420},
    ),
    "right_click": ActionSchema(
        name="right_click",
        required=("x", "y"),
        optional=("bounds", "profile", "seed", "speed_scale"),
        description="Move to a coordinate and perform a right click.",
        example={"type": "right_click", "x": 640, "y": 420},
    ),
    "drag": ActionSchema(
        name="drag",
        required=("from", "to"),
        optional=("button", "bounds", "profile", "seed", "speed_scale"),
        description="Move to a start coordinate, hold a button, drag, and release.",
        example={"type": "drag", "from": [200, 300], "to": [600, 300]},
    ),
    "scroll": ActionSchema(
        name="scroll",
        required=("dy",),
        optional=("dx", "x", "y", "bounds", "profile", "seed", "speed_scale"),
        description="Optionally move to a coordinate and scroll vertically or horizontally.",
        example={"type": "scroll", "dy": -480, "x": 640, "y": 420},
    ),
    "type_text": ActionSchema(
        name="type_text",
        required=("text",),
        optional=(),
        description="Type literal text through keyboard events.",
        example={"type": "type_text", "text": "PointerFlow"},
    ),
    "press_key": ActionSchema(
        name="press_key",
        required=("key",),
        optional=("modifiers",),
        description="Press one key with optional modifiers.",
        example={"type": "press_key", "key": "enter"},
    ),
    "hotkey": ActionSchema(
        name="hotkey",
        required=("keys",),
        optional=(),
        description="Press a modifier chord such as command+space.",
        example={"type": "hotkey", "keys": ["command", "space"]},
    ),
    "wait": ActionSchema(
        name="wait",
        required=("seconds",),
        optional=(),
        description="Pause the action loop for a bounded number of seconds.",
        example={"type": "wait", "seconds": 0.5},
    ),
    "open_app": ActionSchema(
        name="open_app",
        required=("app",),
        optional=(),
        description="Open or focus a macOS application by display name.",
        example={"type": "open_app", "app": "Finder"},
    ),
    "menu_click": ActionSchema(
        name="menu_click",
        required=("path",),
        optional=(),
        description="Click a focused app menu item by menu path.",
        example={"type": "menu_click", "path": ["File", "New Window"]},
    ),
    "done": ActionSchema(
        name="done",
        required=("success", "reason"),
        optional=(),
        description="Stop the agent loop with a final success or failure reason.",
        example={"type": "done", "success": True, "reason": "Task completed"},
    ),
}


class QuartzActionBackend:
    """Default backend that posts real macOS events through Quartz."""

    def get_cursor_position(self) -> Point:
        from pointerflow import macos_events

        return macos_events.get_cursor_position()

    def get_active_display_bounds(self) -> Sequence[Bounds]:
        from pointerflow import macos_events

        return macos_events.get_active_display_bounds()

    def post_mouse_move(self, x: float, y: float) -> None:
        from pointerflow import macos_events

        macos_events.post_mouse_move(x, y)

    def post_mouse_drag(self, x: float, y: float, button: str = "left") -> None:
        from pointerflow import macos_events

        macos_events.post_mouse_drag(x, y, button=button)

    def post_mouse_button(self, x: float, y: float, button: str, pressed: bool) -> None:
        from pointerflow import macos_events

        macos_events.post_mouse_button(x, y, button=button, pressed=pressed)

    def post_mouse_click(self, x: float, y: float, button: str = "left", click_count: int = 1) -> None:
        from pointerflow import macos_events

        macos_events.post_mouse_click(x, y, button=button, click_count=click_count)

    def post_scroll(self, dx: float, dy: float) -> None:
        from pointerflow import macos_events

        macos_events.post_scroll(dx, dy)

    def post_text(self, text: str) -> None:
        from pointerflow import macos_events

        macos_events.post_text(text)

    def post_key_press(self, key: str, modifiers: Sequence[str] = ()) -> None:
        from pointerflow import macos_events

        macos_events.post_key_press(key, modifiers=modifiers)

    def open_app(self, app_name: str) -> None:
        _run_checked(["open", "-a", app_name], f"could not open app {app_name!r}")

    def menu_click(self, path: Sequence[str]) -> None:
        script = _menu_click_applescript(path)
        _run_checked(["osascript", "-e", script], f"could not click menu path {list(path)!r}")


@dataclass
class ActionExecutor:
    """Validate and execute one action at a time.

    The `dry_run_actions` flag is the hook the future agent loop will use to
    validate planned actions without posting macOS events.
    """

    backend: ActionBackend | None = None
    dry_run_actions: bool = False
    sleep: Callable[[float], None] = time.sleep

    def execute(self, payload: ActionPayload) -> ActionResult:
        action = validate_action(payload)
        events = planned_events(action)
        if self.dry_run_actions:
            return ActionResult(
                action=action.as_dict(),
                status="validated",
                dry_run=True,
                events=tuple(events),
            )

        backend = self.backend or QuartzActionBackend()
        handler = getattr(self, f"_execute_{action.type}")
        handler(action, backend)
        return ActionResult(
            action=action.as_dict(),
            status="executed",
            dry_run=False,
            events=tuple(events),
        )

    def _execute_move(self, action: ValidatedAction, backend: ActionBackend) -> None:
        self._move_to((action.payload["x"], action.payload["y"]), action, backend)

    def _execute_click(self, action: ValidatedAction, backend: ActionBackend) -> None:
        target = (action.payload["x"], action.payload["y"])
        self._move_to(target, action, backend)
        backend.post_mouse_click(target[0], target[1], button="left", click_count=1)

    def _execute_double_click(self, action: ValidatedAction, backend: ActionBackend) -> None:
        target = (action.payload["x"], action.payload["y"])
        self._move_to(target, action, backend)
        backend.post_mouse_click(target[0], target[1], button="left", click_count=2)

    def _execute_right_click(self, action: ValidatedAction, backend: ActionBackend) -> None:
        target = (action.payload["x"], action.payload["y"])
        self._move_to(target, action, backend)
        backend.post_mouse_click(target[0], target[1], button="right", click_count=1)

    def _execute_drag(self, action: ValidatedAction, backend: ActionBackend) -> None:
        start = action.payload["from"]
        target = action.payload["to"]
        button = action.payload["button"]
        self._move_to(start, action, backend)
        backend.post_mouse_button(start[0], start[1], button=button, pressed=True)
        self._move_to(target, action, backend, drag_button=button)
        backend.post_mouse_button(target[0], target[1], button=button, pressed=False)

    def _execute_scroll(self, action: ValidatedAction, backend: ActionBackend) -> None:
        if "x" in action.payload and "y" in action.payload:
            self._move_to((action.payload["x"], action.payload["y"]), action, backend)
        backend.post_scroll(action.payload["dx"], action.payload["dy"])

    def _execute_type_text(self, action: ValidatedAction, backend: ActionBackend) -> None:
        backend.post_text(action.payload["text"])

    def _execute_press_key(self, action: ValidatedAction, backend: ActionBackend) -> None:
        backend.post_key_press(action.payload["key"], modifiers=action.payload["modifiers"])

    def _execute_hotkey(self, action: ValidatedAction, backend: ActionBackend) -> None:
        keys = action.payload["keys"]
        backend.post_key_press(keys[-1], modifiers=keys[:-1])

    def _execute_wait(self, action: ValidatedAction, backend: ActionBackend) -> None:
        del backend
        self.sleep(action.payload["seconds"])

    def _execute_open_app(self, action: ValidatedAction, backend: ActionBackend) -> None:
        backend.open_app(action.payload["app"])

    def _execute_menu_click(self, action: ValidatedAction, backend: ActionBackend) -> None:
        backend.menu_click(action.payload["path"])

    def _execute_done(self, action: ValidatedAction, backend: ActionBackend) -> None:
        del action, backend

    def _move_to(
        self,
        target: Point,
        action: ValidatedAction,
        backend: ActionBackend,
        drag_button: str | None = None,
    ) -> None:
        start = backend.get_cursor_position()
        bounds = _motion_bounds(action.payload, backend)
        path = generate_human_path(
            start=start,
            end=target,
            bounds=bounds,
            profile=action.payload.get("profile", DEFAULT_ACTION_PROFILE),
            seed=action.payload.get("seed"),
            speed_scale=action.payload.get("speed_scale", 1.0),
        )
        for sample in path:
            if drag_button is None:
                backend.post_mouse_move(sample.x, sample.y)
            else:
                backend.post_mouse_drag(sample.x, sample.y, button=drag_button)
            self.sleep(sample.delay)


def validate_action(payload: ActionPayload) -> ValidatedAction:
    if not isinstance(payload, Mapping):
        raise ActionValidationError("action payload must be an object")

    action_type = payload.get("type")
    if not isinstance(action_type, str):
        raise ActionValidationError("action payload must include string field 'type'")
    if action_type not in ACTION_SCHEMAS:
        allowed = ", ".join(sorted(ACTION_SCHEMAS))
        raise ActionValidationError(f"unknown action type {action_type!r}; expected one of: {allowed}")

    schema = ACTION_SCHEMAS[action_type]
    _reject_unknown_fields(payload, schema)
    _require_fields(payload, schema)

    if action_type in {"move", "click", "double_click", "right_click"}:
        normalized = _validate_point_action(payload)
    elif action_type == "drag":
        normalized = _validate_drag(payload)
    elif action_type == "scroll":
        normalized = _validate_scroll(payload)
    elif action_type == "type_text":
        normalized = _validate_text(payload)
    elif action_type == "press_key":
        normalized = _validate_press_key(payload)
    elif action_type == "hotkey":
        normalized = _validate_hotkey(payload)
    elif action_type == "wait":
        normalized = _validate_wait(payload)
    elif action_type == "open_app":
        normalized = _validate_open_app(payload)
    elif action_type == "menu_click":
        normalized = _validate_menu_click(payload)
    elif action_type == "done":
        normalized = _validate_done(payload)
    else:
        raise AssertionError(f"unhandled action type {action_type!r}")

    return ValidatedAction(type=action_type, payload=normalized)


def action_schema_catalog() -> list[dict[str, object]]:
    return [ACTION_SCHEMAS[name].as_dict() for name in sorted(ACTION_SCHEMAS)]


def planned_events(action: ValidatedAction) -> list[str]:
    if action.type == "move":
        return ["move"]
    if action.type in {"click", "double_click", "right_click"}:
        return ["move", action.type]
    if action.type == "drag":
        return ["move", "mouse_down", "drag", "mouse_up"]
    if action.type == "scroll" and "x" in action.payload and "y" in action.payload:
        return ["move", "scroll"]
    if action.type == "done":
        return ["done"]
    return [action.type]


def _validate_point_action(payload: ActionPayload) -> dict[str, Any]:
    normalized = {
        "x": _number(payload["x"], "x"),
        "y": _number(payload["y"], "y"),
    }
    normalized.update(_motion_options(payload))
    return normalized


def _validate_drag(payload: ActionPayload) -> dict[str, Any]:
    button = _string(payload.get("button", "left"), "button").lower()
    if button not in {"left", "right"}:
        raise ActionValidationError("button must be 'left' or 'right'")
    normalized = {
        "from": _point(payload["from"], "from"),
        "to": _point(payload["to"], "to"),
        "button": button,
    }
    normalized.update(_motion_options(payload))
    return normalized


def _validate_scroll(payload: ActionPayload) -> dict[str, Any]:
    dx = _number(payload.get("dx", 0.0), "dx")
    dy = _number(payload["dy"], "dy")
    if dx == 0.0 and dy == 0.0:
        raise ActionValidationError("scroll must include a non-zero dx or dy")
    normalized = {"dx": dx, "dy": dy}
    if "x" in payload or "y" in payload:
        if "x" not in payload or "y" not in payload:
            raise ActionValidationError("scroll target must include both x and y")
        normalized.update({"x": _number(payload["x"], "x"), "y": _number(payload["y"], "y")})
    normalized.update(_motion_options(payload))
    return normalized


def _validate_text(payload: ActionPayload) -> dict[str, Any]:
    text = _string(payload["text"], "text")
    if text == "":
        raise ActionValidationError("text must not be empty")
    return {"text": text}


def _validate_press_key(payload: ActionPayload) -> dict[str, Any]:
    key = _normalize_key(payload["key"], "key")
    modifiers = _validate_modifiers(payload.get("modifiers", ()))
    if key in MODIFIER_KEYS:
        raise ActionValidationError("press_key key must not be only a modifier")
    return {"key": key, "modifiers": modifiers}


def _validate_hotkey(payload: ActionPayload) -> dict[str, Any]:
    keys = payload["keys"]
    if not isinstance(keys, Sequence) or isinstance(keys, (str, bytes)):
        raise ActionValidationError("keys must be a non-empty list of key names")
    normalized = tuple(_normalize_key(key, "keys") for key in keys)
    if len(normalized) < 2:
        raise ActionValidationError("hotkey requires at least one modifier and one key")
    if normalized[-1] in MODIFIER_KEYS:
        raise ActionValidationError("hotkey final key must not be a modifier")
    for modifier in normalized[:-1]:
        if modifier not in MODIFIER_KEYS:
            raise ActionValidationError("hotkey keys before the final key must be modifiers")
    return {"keys": normalized}


def _validate_wait(payload: ActionPayload) -> dict[str, Any]:
    seconds = _number(payload["seconds"], "seconds")
    if seconds < 0.0 or seconds > MAX_WAIT_SECONDS:
        raise ActionValidationError(f"seconds must be between 0 and {MAX_WAIT_SECONDS:g}")
    return {"seconds": seconds}


def _validate_open_app(payload: ActionPayload) -> dict[str, Any]:
    app = _string(payload["app"], "app").strip()
    if app == "":
        raise ActionValidationError("app must not be empty")
    return {"app": app}


def _validate_menu_click(payload: ActionPayload) -> dict[str, Any]:
    path = payload["path"]
    if not isinstance(path, Sequence) or isinstance(path, (str, bytes)):
        raise ActionValidationError("path must be a list of menu labels")
    normalized = tuple(_string(label, "path").strip() for label in path)
    if len(normalized) < 2 or any(label == "" for label in normalized):
        raise ActionValidationError("path must include a menu name and item label")
    return {"path": normalized}


def _validate_done(payload: ActionPayload) -> dict[str, Any]:
    success = payload["success"]
    if not isinstance(success, bool):
        raise ActionValidationError("success must be a boolean")
    reason = _string(payload["reason"], "reason").strip()
    if reason == "":
        raise ActionValidationError("reason must not be empty")
    return {"success": success, "reason": reason}


def _motion_options(payload: ActionPayload) -> dict[str, Any]:
    options: dict[str, Any] = {}
    if "bounds" in payload:
        options["bounds"] = _bounds(payload["bounds"])
    if "profile" in payload:
        options["profile"] = _string(payload["profile"], "profile")
    if "seed" in payload:
        options["seed"] = _integer(payload["seed"], "seed")
    if "speed_scale" in payload:
        speed_scale = _number(payload["speed_scale"], "speed_scale")
        if speed_scale <= 0.0:
            raise ActionValidationError("speed_scale must be greater than 0")
        options["speed_scale"] = speed_scale
    return options


def _reject_unknown_fields(payload: ActionPayload, schema: ActionSchema) -> None:
    allowed = {"type", *schema.required, *schema.optional}
    unknown = sorted(str(key) for key in payload if key not in allowed)
    if unknown:
        raise ActionValidationError(f"unknown field(s) for {schema.name}: {', '.join(unknown)}")


def _require_fields(payload: ActionPayload, schema: ActionSchema) -> None:
    missing = [field for field in schema.required if field not in payload]
    if missing:
        raise ActionValidationError(f"missing required field(s) for {schema.name}: {', '.join(missing)}")


def _number(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise ActionValidationError(f"{field} must be numeric")
    try:
        return float(value)
    except (TypeError, ValueError) as error:
        raise ActionValidationError(f"{field} must be numeric") from error


def _integer(value: Any, field: str) -> int:
    if isinstance(value, bool):
        raise ActionValidationError(f"{field} must be an integer")
    try:
        return int(value)
    except (TypeError, ValueError) as error:
        raise ActionValidationError(f"{field} must be an integer") from error


def _string(value: Any, field: str) -> str:
    if not isinstance(value, str):
        raise ActionValidationError(f"{field} must be a string")
    return value


def _normalize_key(value: Any, field: str) -> str:
    key = _string(value, field).strip().lower()
    if key == "":
        raise ActionValidationError(f"{field} key names must not be empty")
    return KEY_ALIASES.get(key, key)


def _validate_modifiers(values: Any) -> tuple[str, ...]:
    if values in (None, ()):
        return ()
    if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
        raise ActionValidationError("modifiers must be a list of modifier names")
    modifiers = tuple(_normalize_key(value, "modifiers") for value in values)
    invalid = [modifier for modifier in modifiers if modifier not in MODIFIER_KEYS]
    if invalid:
        raise ActionValidationError(f"invalid modifier(s): {', '.join(invalid)}")
    return modifiers


def _point(value: Any, field: str) -> Point:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)) or len(value) != 2:
        raise ActionValidationError(f"{field} must be a two-number coordinate")
    return (_number(value[0], f"{field}[0]"), _number(value[1], f"{field}[1]"))


def _bounds(value: Any) -> Bounds:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)) or len(value) != 4:
        raise ActionValidationError("bounds must contain min_x, min_y, max_x, max_y")
    bounds = tuple(_number(part, "bounds") for part in value)
    if bounds[0] >= bounds[2] or bounds[1] >= bounds[3]:
        raise ActionValidationError("bounds must have positive width and height")
    return bounds  # type: ignore[return-value]


def _motion_bounds(payload: Mapping[str, Any], backend: ActionBackend) -> Bounds:
    if "bounds" in payload:
        return payload["bounds"]
    try:
        display_bounds = backend.get_active_display_bounds()
    except Exception as error:
        raise ActionExecutionError("could not read active display bounds for action motion") from error
    if not display_bounds:
        return DEFAULT_ACTION_BOUNDS
    return _union_bounds(display_bounds)


def _union_bounds(bounds_list: Sequence[Bounds]) -> Bounds:
    return (
        min(bounds[0] for bounds in bounds_list),
        min(bounds[1] for bounds in bounds_list),
        max(bounds[2] for bounds in bounds_list),
        max(bounds[3] for bounds in bounds_list),
    )


def _run_checked(command: Sequence[str], error_message: str) -> None:
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise ActionExecutionError(error_message) from error


def _menu_click_applescript(path: Sequence[str]) -> str:
    expression = f'menu "{_applescript_quote(path[0])}" of menu bar 1'
    for label in path[1:-1]:
        quoted = _applescript_quote(label)
        expression = f'menu "{quoted}" of menu item "{quoted}" of {expression}'
    expression = f'menu item "{_applescript_quote(path[-1])}" of {expression}'
    return (
        'tell application "System Events"\n'
        "  tell (first process whose frontmost is true)\n"
        f"    click {expression}\n"
        "  end tell\n"
        "end tell"
    )


def _applescript_quote(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')
