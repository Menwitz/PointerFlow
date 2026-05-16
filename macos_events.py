from Quartz.CoreGraphics import (
    CGEventCreateMouseEvent,
    CGEventPost,
    kCGEventMouseMoved,
    kCGHIDEventTap,
)


def post_mouse_move(x: float, y: float) -> None:
    """Post one macOS mouse-moved event at the requested screen coordinate."""

    # The HID event tap makes the movement visible to macOS as cursor activity.
    event = CGEventCreateMouseEvent(None, kCGEventMouseMoved, (x, y), 0)
    CGEventPost(kCGHIDEventTap, event)
