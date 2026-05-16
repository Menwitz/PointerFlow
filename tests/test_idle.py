import random
import unittest

from pointerflow.idle import DEFAULT_IDLE_SETTINGS, choose_idle_action


class IdleActionTests(unittest.TestCase):
    def test_pause_modes_do_not_generate_targets(self):
        bounds = (0.0, 0.0, 1440.0, 900.0)
        current = (500.0, 400.0)

        for mode in ("short_pause", "medium_pause", "long_pause"):
            with self.subTest(mode=mode):
                action = choose_idle_action(
                    current=current,
                    bounds=bounds,
                    rng=random.Random(1),
                    mode=mode,
                )

                self.assertEqual(action.mode, mode)
                self.assertIsNone(action.target)
                self.assertGreater(action.pause, 0)

    def test_movement_modes_generate_targets_inside_bounds(self):
        bounds = (0.0, 0.0, 1440.0, 900.0)
        current = (500.0, 400.0)

        for mode in ("hover_drift", "nearby_reposition", "scan_movement"):
            with self.subTest(mode=mode):
                action = choose_idle_action(
                    current=current,
                    bounds=bounds,
                    rng=random.Random(2),
                    mode=mode,
                )

                self.assertEqual(action.mode, mode)
                self.assertIsNotNone(action.target)
                self.assertGreater(action.pause, 0)
                self.assertGreaterEqual(action.target[0], bounds[0])
                self.assertGreaterEqual(action.target[1], bounds[1])
                self.assertLessEqual(action.target[0], bounds[2])
                self.assertLessEqual(action.target[1], bounds[3])

    def test_weighted_idle_actions_are_reproducible_with_seed(self):
        bounds = (0.0, 0.0, 1440.0, 900.0)
        current = (500.0, 400.0)
        first_rng = random.Random(42)
        second_rng = random.Random(42)

        first_actions = [
            choose_idle_action(current, bounds, rng=first_rng)
            for _ in range(12)
        ]
        second_actions = [
            choose_idle_action(current, bounds, rng=second_rng)
            for _ in range(12)
        ]

        self.assertEqual(first_actions, second_actions)

    def test_unknown_idle_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            choose_idle_action(
                current=(500.0, 400.0),
                bounds=(0.0, 0.0, 1440.0, 900.0),
                rng=random.Random(3),
                mode="orbit",
            )

    def test_default_weights_prefer_pauses_and_small_motion(self):
        weights = DEFAULT_IDLE_SETTINGS.mode_weights
        nearby_weight = (
            weights["short_pause"]
            + weights["medium_pause"]
            + weights["long_pause"]
            + weights["hover_drift"]
            + weights["nearby_reposition"]
        )

        self.assertGreater(nearby_weight, weights["scan_movement"])


if __name__ == "__main__":
    unittest.main()
