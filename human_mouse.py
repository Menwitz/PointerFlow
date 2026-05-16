import random
import time
import math
from Quartz.CoreGraphics import (
    CGEventCreateMouseEvent,
    CGEventPost,
    kCGHIDEventTap,
    kCGEventMouseMoved
)

# Screen resolution (auto-detect is possible, but hardcoded is safer)
SCREEN_WIDTH = 1440   # adjust to your Mac
SCREEN_HEIGHT = 900

def move_mouse(x, y):
    event = CGEventCreateMouseEvent(None, kCGEventMouseMoved, (x, y), 0)
    CGEventPost(kCGHIDEventTap, event)

def bezier_curve(p0, p1, p2, p3, t):
    """Cubic Bezier curve for smooth human-like motion"""
    return (
        (1 - t)**3 * p0 +
        3 * (1 - t)**2 * t * p1 +
        3 * (1 - t) * t**2 * p2 +
        t**3 * p3
    )

def human_move(start_x, start_y, end_x, end_y):
    steps = random.randint(30, 80)

    # Random control points (curvature)
    cp1_x = start_x + random.randint(-200, 200)
    cp1_y = start_y + random.randint(-200, 200)
    cp2_x = end_x + random.randint(-200, 200)
    cp2_y = end_y + random.randint(-200, 200)

    for i in range(steps):
        t = i / steps

        x = bezier_curve(start_x, cp1_x, cp2_x, end_x, t)
        y = bezier_curve(start_y, cp1_y, cp2_y, end_y, t)

        # Small jitter (micro hand shake)
        x += random.uniform(-1.5, 1.5)
        y += random.uniform(-1.5, 1.5)

        move_mouse(x, y)

        # Variable speed (acceleration/deceleration)
        delay = random.uniform(0.002, 0.01)
        time.sleep(delay)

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