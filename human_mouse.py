import random
import time

from macos_events import get_cursor_position, get_main_display_bounds, post_mouse_move
from motion import generate_human_path

SCREEN_MARGIN = 100


def random_target(bounds, margin):
    min_x, min_y, max_x, max_y = bounds
    width = max_x - min_x
    height = max_y - min_y

    # The margin keeps random targets away from display edges while still
    # shrinking safely on unusually small screens.
    safe_margin = min(margin, max(width / 2 - 1, 0), max(height / 2 - 1, 0))
    return (
        random.uniform(min_x + safe_margin, max_x - safe_margin),
        random.uniform(min_y + safe_margin, max_y - safe_margin),
    )


def human_move(start_x, start_y, end_x, end_y, bounds):
    path = generate_human_path(
        start=(start_x, start_y),
        end=(end_x, end_y),
        bounds=bounds,
        profile="normal",
    )

    for sample in path:
        post_mouse_move(sample.x, sample.y)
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
    while True:
        display_bounds = get_main_display_bounds()
        current_x, current_y = get_cursor_position()
        target_x, target_y = random_target(display_bounds, SCREEN_MARGIN)

        human_move(current_x, current_y, target_x, target_y, display_bounds)
        random_idle_behavior()

if __name__ == "__main__":
    main()
