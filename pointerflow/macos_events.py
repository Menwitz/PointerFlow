from Quartz.CoreGraphics import (
    CGDisplayBounds,
    CGEventCreate,
    CGEventCreateMouseEvent,
    CGEventGetLocation,
    CGMainDisplayID,
    CGEventPost,
    kCGEventMouseMoved,
    kCGHIDEventTap,
)

Bounds = tuple[float, float, float, float]
Point = tuple[float, float]


def get_cursor_position() -> Point:
    """Read the current macOS cursor position."""

    event = CGEventCreate(None)
    location = CGEventGetLocation(event)
    return (location.x, location.y)


def get_main_display_bounds() -> Bounds:
    """Return main-display bounds as `(min_x, min_y, max_x, max_y)`."""

    display_bounds = CGDisplayBounds(CGMainDisplayID())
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
