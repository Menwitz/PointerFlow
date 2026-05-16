import random
import time
from Quartz.CoreGraphics import (
    CGEventCreateMouseEvent,
    CGEventPost,
    kCGHIDEventTap,
    kCGEventMouseMoved
)

from motion import generate_human_path

# Screen resolution (auto-detect is possible, but hardcoded is safer)
SCREEN_WIDTH = 1440   # adjust to your Mac
SCREEN_HEIGHT = 900

def move_mouse(x, y):
    # Quartz posts the generated point to the HID event tap so macOS treats it
    # as cursor movement instead of only updating an internal coordinate.
    event = CGEventCreateMouseEvent(None, kCGEventMouseMoved, (x, y), 0)
    CGEventPost(kCGHIDEventTap, event)

def human_move(start_x, start_y, end_x, end_y):
    path = generate_human_path(
        start=(start_x, start_y),
        end=(end_x, end_y),
        bounds=(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT),
        profile="normal",
    )

    for sample in path:
        move_mouse(sample.x, sample.y)
        time.sleep(sample.delay)

def random_idle_behavior():
    """Simulates human pauses"""
    choice = random.random()

    if choice < 0.3:
        time.sleep(random.uniform(1, 3))   # short pause
    elif choice < 0.6:
        time.sleep(random.uniform(3, 8))   # medium pause
    else:
        time.sleep(random.uniform(10, 30)) # long pause

def main():
    current_x = SCREEN_WIDTH // 2
    current_y = SCREEN_HEIGHT // 2

    while True:
        target_x = random.randint(100, SCREEN_WIDTH - 100)
        target_y = random.randint(100, SCREEN_HEIGHT - 100)

        human_move(current_x, current_y, target_x, target_y)

        current_x, current_y = target_x, target_y

        random_idle_behavior()

if __name__ == "__main__":
    main()
