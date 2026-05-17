from Quartz.CoreGraphics import (
    CGDisplayBounds,
    CGEventCreate,
    CGEventCreateMouseEvent,
    CGEventGetLocation,
    CGEventPost,
    CGGetActiveDisplayList,
    CGMainDisplayID,
    kCGEventMouseMoved,
    kCGHIDEventTap,
)

Bounds = tuple[float, float, float, float]
Point = tuple[float, float]
MAX_ACTIVE_DISPLAYS = 32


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
