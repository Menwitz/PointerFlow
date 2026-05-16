import random
import unittest

from pointerflow.cli import random_target


class TargetSelectionTests(unittest.TestCase):
    def test_random_target_respects_target_region(self):
        bounds = (0.0, 0.0, 1000.0, 700.0)
        target_region = (200.0, 150.0, 400.0, 300.0)

        for seed in range(20):
            target = random_target(
                bounds=bounds,
                margin=0.0,
                rng=random.Random(seed),
                target_region=target_region,
            )

            self.assertGreaterEqual(target[0], target_region[0])
            self.assertGreaterEqual(target[1], target_region[1])
            self.assertLessEqual(target[0], target_region[2])
            self.assertLessEqual(target[1], target_region[3])

    def test_random_target_avoids_avoid_region(self):
        bounds = (0.0, 0.0, 1000.0, 700.0)
        avoid_region = (200.0, 150.0, 800.0, 550.0)

        for seed in range(20):
            target = random_target(
                bounds=bounds,
                margin=0.0,
                rng=random.Random(seed),
                avoid_region=avoid_region,
            )

            inside_avoid_region = (
                avoid_region[0] <= target[0] <= avoid_region[2]
                and avoid_region[1] <= target[1] <= avoid_region[3]
            )
            self.assertFalse(inside_avoid_region)

    def test_target_region_must_overlap_bounds(self):
        with self.assertRaises(ValueError):
            random_target(
                bounds=(0.0, 0.0, 1000.0, 700.0),
                margin=0.0,
                rng=random.Random(1),
                target_region=(1200.0, 900.0, 1400.0, 1000.0),
            )


if __name__ == "__main__":
    unittest.main()
