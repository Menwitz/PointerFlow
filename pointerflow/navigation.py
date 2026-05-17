"""Core macOS navigation helpers built on normalized observations."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

ActionPayload = dict[str, Any]


class NavigationSkillError(ValueError):
    """Raised when a navigation helper cannot find a target control."""


def app_open_action(app_name: str) -> ActionPayload:
    return {"type": "open_app", "app": _non_empty(app_name, "app_name")}


def app_focus_action(app_name: str) -> ActionPayload:
    return app_open_action(app_name)


def window_focus_action(observation: Mapping[str, Any], title: str) -> ActionPayload:
    window = _find_window(observation, title)
    return _click_bounds_action(window["bounds"])


def window_close_action() -> ActionPayload:
    return {"type": "hotkey", "keys": ["command", "w"]}


def menu_item_action(path: Sequence[str]) -> ActionPayload:
    if len(path) < 2:
        raise NavigationSkillError("menu path must include a menu and item")
    return {"type": "menu_click", "path": list(path)}


def dialog_button_action(observation: Mapping[str, Any], label: str) -> ActionPayload:
    control = _find_control(
        _dialog_controls(observation),
        label=label,
        roles={"AXButton"},
    )
    return _click_control_action(control)


def text_field_action(observation: Mapping[str, Any], label: str | None = None) -> ActionPayload:
    control = _find_control(
        observation.get("controls", []),
        label=label,
        roles={"AXTextField", "AXTextArea", "AXSearchField"},
    )
    return _click_control_action(control)


def finder_sidebar_action(observation: Mapping[str, Any], label: str) -> ActionPayload:
    control = _find_control(
        observation.get("controls", []),
        label=label,
        roles={"AXButton", "AXRow", "AXStaticText", "AXOutlineRow"},
    )
    return _click_control_action(control)


def finder_item_action(
    observation: Mapping[str, Any],
    label: str,
    *,
    open_item: bool = False,
) -> ActionPayload:
    control = _find_control(
        observation.get("controls", []),
        label=label,
        roles={"AXRow", "AXCell", "AXStaticText", "AXTextField"},
    )
    return _click_control_action(control, double=open_item)


def file_picker_choose_action(observation: Mapping[str, Any], label: str) -> ActionPayload:
    return finder_item_action(observation, label, open_item=True)


def system_settings_pane_actions(pane_name: str) -> list[ActionPayload]:
    pane = _non_empty(pane_name, "pane_name")
    return [
        app_open_action("System Settings"),
        {"type": "hotkey", "keys": ["command", "f"]},
        {"type": "type_text", "text": pane},
        {"type": "press_key", "key": "enter"},
    ]


def _find_window(observation: Mapping[str, Any], title: str) -> Mapping[str, Any]:
    target = title.casefold()
    for window in observation.get("windows", []):
        if isinstance(window, Mapping) and isinstance(window.get("title"), str):
            if target in window["title"].casefold():
                return window
    raise NavigationSkillError(f"window {title!r} was not found")


def _find_control(
    controls: Any,
    *,
    label: str | None,
    roles: set[str],
) -> Mapping[str, Any]:
    normalized_label = label.casefold() if isinstance(label, str) else None
    for control in _flatten_controls(controls):
        role = control.get("role")
        control_label = control.get("label")
        role_matches = role in roles
        label_matches = normalized_label is None or (
            isinstance(control_label, str) and normalized_label in control_label.casefold()
        )
        if role_matches and label_matches and control.get("bounds"):
            return control
    role_list = ", ".join(sorted(roles))
    raise NavigationSkillError(f"control label={label!r} role={role_list} was not found")


def _dialog_controls(observation: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    dialogs = observation.get("dialogs") or []
    return list(dialogs) if isinstance(dialogs, Sequence) else []


def _click_control_action(control: Mapping[str, Any], *, double: bool = False) -> ActionPayload:
    action_type = "double_click" if double else "click"
    return {"type": action_type, **_center_from_bounds(control["bounds"])}


def _click_bounds_action(bounds: Any) -> ActionPayload:
    return {"type": "click", **_center_from_bounds(bounds)}


def _center_from_bounds(bounds: Any) -> dict[str, float]:
    if not isinstance(bounds, Sequence) or isinstance(bounds, (str, bytes)) or len(bounds) != 4:
        raise NavigationSkillError("target bounds must include min_x, min_y, max_x, max_y")
    min_x, min_y, max_x, max_y = (float(value) for value in bounds)
    return {"x": (min_x + max_x) / 2, "y": (min_y + max_y) / 2}


def _flatten_controls(controls: Any) -> list[Mapping[str, Any]]:
    flattened = []
    if not isinstance(controls, Sequence) or isinstance(controls, (str, bytes)):
        return flattened
    for control in controls:
        if not isinstance(control, Mapping):
            continue
        flattened.append(control)
        flattened.extend(_flatten_controls(control.get("children", [])))
    return flattened


def _non_empty(value: str, field: str) -> str:
    if not isinstance(value, str) or value.strip() == "":
        raise NavigationSkillError(f"{field} must not be empty")
    return value.strip()
