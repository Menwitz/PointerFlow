from Quartz.CoreGraphics import (
    CGDisplayBounds,
    CGEventCreate,
    CGEventCreateKeyboardEvent,
    CGEventCreateMouseEvent,
    CGEventCreateScrollWheelEvent,
    CGEventGetLocation,
    CGEventPost,
    CGEventSetFlags,
    CGEventSetIntegerValueField,
    CGEventKeyboardSetUnicodeString,
    CGGetActiveDisplayList,
    CGMainDisplayID,
    kCGEventFlagMaskAlternate,
    kCGEventFlagMaskCommand,
    kCGEventFlagMaskControl,
    kCGEventFlagMaskSecondaryFn,
    kCGEventFlagMaskShift,
    kCGEventLeftMouseDown,
    kCGEventLeftMouseDragged,
    kCGEventLeftMouseUp,
    kCGEventMouseMoved,
    kCGEventRightMouseDown,
    kCGEventRightMouseDragged,
    kCGEventRightMouseUp,
    kCGEventScrollWheel,
    kCGHIDEventTap,
    kCGMouseButtonLeft,
    kCGMouseButtonRight,
    kCGMouseEventClickState,
    kCGScrollEventUnitPixel,
)

Bounds = tuple[float, float, float, float]
Point = tuple[float, float]
MAX_ACTIVE_DISPLAYS = 32

KEY_CODES = {
    "a": 0,
    "s": 1,
    "d": 2,
    "f": 3,
    "h": 4,
    "g": 5,
    "z": 6,
    "x": 7,
    "c": 8,
    "v": 9,
    "b": 11,
    "q": 12,
    "w": 13,
    "e": 14,
    "r": 15,
    "y": 16,
    "t": 17,
    "1": 18,
    "2": 19,
    "3": 20,
    "4": 21,
    "6": 22,
    "5": 23,
    "=": 24,
    "9": 25,
    "7": 26,
    "-": 27,
    "8": 28,
    "0": 29,
    "]": 30,
    "o": 31,
    "u": 32,
    "[": 33,
    "i": 34,
    "p": 35,
    "enter": 36,
    "l": 37,
    "j": 38,
    "'": 39,
    "k": 40,
    ";": 41,
    "\\": 42,
    ",": 43,
    "/": 44,
    "n": 45,
    "m": 46,
    ".": 47,
    "tab": 48,
    "space": 49,
    "`": 50,
    "delete": 51,
    "escape": 53,
    "left": 123,
    "right": 124,
    "down": 125,
    "up": 126,
}

MODIFIER_FLAGS = {
    "command": kCGEventFlagMaskCommand,
    "cmd": kCGEventFlagMaskCommand,
    "shift": kCGEventFlagMaskShift,
    "option": kCGEventFlagMaskAlternate,
    "alt": kCGEventFlagMaskAlternate,
    "control": kCGEventFlagMaskControl,
    "ctrl": kCGEventFlagMaskControl,
    "fn": kCGEventFlagMaskSecondaryFn,
}


def get_cursor_position() -> Point:
    """Read the current macOS cursor position."""

    event = CGEventCreate(None)
    location = CGEventGetLocation(event)
    return (location.x, location.y)


def get_main_display_bounds() -> Bounds:
    """Return main-display bounds as `(min_x, min_y, max_x, max_y)`."""

    return _display_bounds(CGMainDisplayID())


def get_active_display_bounds() -> list[Bounds]:
    """Return active display bounds with the main display listed first."""

    main_display_id = CGMainDisplayID()
    display_ids = _active_display_ids(main_display_id)
    ordered_display_ids = [main_display_id]
    ordered_display_ids.extend(
        display_id
        for display_id in display_ids
        if display_id != main_display_id
    )
    return [_display_bounds(display_id) for display_id in ordered_display_ids]


def _active_display_ids(main_display_id: int) -> list[int]:
    try:
        result = CGGetActiveDisplayList(MAX_ACTIVE_DISPLAYS, None, None)
    except Exception:
        return [main_display_id]

    # PyObjC returns `(error, display_ids, count)` for this CoreGraphics call.
    # If the bridge shape changes, falling back to the main display is safer
    # than blocking real replay on display enumeration.
    if not isinstance(result, tuple) or len(result) < 3:
        return [main_display_id]

    _error, display_ids, display_count = result[:3]
    if not display_ids or display_count <= 0:
        return [main_display_id]

    return [int(display_id) for display_id in display_ids[:display_count]]


def _display_bounds(display_id: int) -> Bounds:
    display_bounds = CGDisplayBounds(display_id)
    min_x = display_bounds.origin.x
    min_y = display_bounds.origin.y
    max_x = min_x + display_bounds.size.width
    max_y = min_y + display_bounds.size.height
    return (min_x, min_y, max_x, max_y)


def post_mouse_move(x: float, y: float) -> None:
    """Post one macOS mouse-moved event at the requested screen coordinate."""

    # The HID event tap makes the movement visible to macOS as cursor activity.
    event = CGEventCreateMouseEvent(None, kCGEventMouseMoved, (x, y), 0)
    CGEventPost(kCGHIDEventTap, event)


def post_mouse_drag(x: float, y: float, button: str = "left") -> None:
    """Post one dragged cursor event while the requested mouse button is held."""

    event_type, button_code = _drag_event_type(button)
    event = CGEventCreateMouseEvent(None, event_type, (x, y), button_code)
    CGEventPost(kCGHIDEventTap, event)


def post_mouse_button(x: float, y: float, button: str, pressed: bool) -> None:
    """Post one mouse button down or up event."""

    down_event, up_event, button_code = _button_event_types(button)
    event_type = down_event if pressed else up_event
    event = CGEventCreateMouseEvent(None, event_type, (x, y), button_code)
    CGEventPost(kCGHIDEventTap, event)


def post_mouse_click(
    x: float,
    y: float,
    button: str = "left",
    click_count: int = 1,
) -> None:
    """Post a click or double-click at the requested screen coordinate."""

    down_event, up_event, button_code = _button_event_types(button)
    if click_count not in (1, 2):
        raise ValueError("click_count must be 1 or 2")

    for click_index in range(click_count):
        click_state = click_index + 1
        for event_type in (down_event, up_event):
            event = CGEventCreateMouseEvent(None, event_type, (x, y), button_code)
            CGEventSetIntegerValueField(event, kCGMouseEventClickState, click_state)
            CGEventPost(kCGHIDEventTap, event)


def post_scroll(dx: float, dy: float) -> None:
    """Post one pixel-based scroll wheel event."""

    event = CGEventCreateScrollWheelEvent(
        None,
        kCGScrollEventUnitPixel,
        2,
        int(dy),
        int(dx),
    )
    CGEventPost(kCGHIDEventTap, event)


def post_text(text: str) -> None:
    """Type literal text with Unicode keyboard events."""

    for character in text:
        for key_down in (True, False):
            event = CGEventCreateKeyboardEvent(None, 0, key_down)
            CGEventKeyboardSetUnicodeString(event, len(character), character)
            CGEventPost(kCGHIDEventTap, event)


def post_key_press(key: str, modifiers=()) -> None:
    """Press one mapped key with optional macOS modifier flags."""

    key_code = _key_code(key)
    flags = _modifier_flags(modifiers)
    for key_down in (True, False):
        event = CGEventCreateKeyboardEvent(None, key_code, key_down)
        if flags:
            CGEventSetFlags(event, flags)
        CGEventPost(kCGHIDEventTap, event)


def _button_event_types(button: str):
    if button == "left":
        return (kCGEventLeftMouseDown, kCGEventLeftMouseUp, kCGMouseButtonLeft)
    if button == "right":
        return (kCGEventRightMouseDown, kCGEventRightMouseUp, kCGMouseButtonRight)
    raise ValueError("button must be 'left' or 'right'")


def _drag_event_type(button: str):
    if button == "left":
        return (kCGEventLeftMouseDragged, kCGMouseButtonLeft)
    if button == "right":
        return (kCGEventRightMouseDragged, kCGMouseButtonRight)
    raise ValueError("button must be 'left' or 'right'")


def _key_code(key: str) -> int:
    try:
        return KEY_CODES[key]
    except KeyError as error:
        allowed = ", ".join(sorted(KEY_CODES))
        raise ValueError(f"unsupported key {key!r}; expected one of: {allowed}") from error


def _modifier_flags(modifiers) -> int:
    flags = 0
    for modifier in modifiers:
        try:
            flags |= MODIFIER_FLAGS[modifier]
        except KeyError as error:
            allowed = ", ".join(sorted(MODIFIER_FLAGS))
            raise ValueError(f"unsupported modifier {modifier!r}; expected one of: {allowed}") from error
    return flags
