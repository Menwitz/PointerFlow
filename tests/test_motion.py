import unittest

from pointerflow.motion import PROFILES, generate_human_path


class GenerateHumanPathTests(unittest.TestCase):
    def test_path_starts_and_ends_at_requested_points(self):
        start = (120.0, 400.0)
        end = (900.0, 240.0)

        path = generate_human_path(
            start=start,
            end=end,
            bounds=(0.0, 0.0, 1440.0, 900.0),
            profile="normal",
            seed=42,
        )

        self.assertEqual((path[0].x, path[0].y), start)
        self.assertEqual((path[-1].x, path[-1].y), end)
        self.assertEqual(path[-1].delay, 0.0)

    def test_every_generated_point_stays_inside_bounds(self):
        bounds = (0.0, 0.0, 300.0, 200.0)

        path = generate_human_path(
            start=(12.0, 20.0),
            end=(285.0, 175.0),
            bounds=bounds,
            profile="exaggerated",
            seed=7,
        )

        for sample in path:
            self.assertGreaterEqual(sample.x, bounds[0])
            self.assertGreaterEqual(sample.y, bounds[1])
            self.assertLessEqual(sample.x, bounds[2])
            self.assertLessEqual(sample.y, bounds[3])

    def test_seeded_generation_is_reproducible(self):
        first_path = generate_human_path(
            start=(25.0, 35.0),
            end=(430.0, 310.0),
            bounds=(0.0, 0.0, 800.0, 600.0),
            profile="normal",
            seed=99,
        )
        second_path = generate_human_path(
            start=(25.0, 35.0),
            end=(430.0, 310.0),
            bounds=(0.0, 0.0, 800.0, 600.0),
            profile="normal",
            seed=99,
        )

        self.assertEqual(first_path, second_path)

    def test_duration_stays_inside_selected_profile_limits(self):
        path = generate_human_path(
            start=(100.0, 100.0),
            end=(1200.0, 780.0),
            bounds=(0.0, 0.0, 1440.0, 900.0),
            profile="normal",
            seed=4,
            overshoot_probability=0.0,
            hesitation_probability=0.0,
        )

        duration = sum(sample.delay for sample in path)

        self.assertGreaterEqual(duration, PROFILES["normal"].min_duration)
        self.assertLessEqual(duration, PROFILES["normal"].max_duration)

    def test_progress_uses_minimum_jerk_curve(self):
        path = generate_human_path(
            start=(100.0, 500.0),
            end=(1000.0, 100.0),
            bounds=(0.0, 0.0, 1440.0, 900.0),
            profile="normal",
            seed=12,
            overshoot_probability=0.0,
            hesitation_probability=0.0,
        )

        progress_deltas = [
            path[index + 1].progress - path[index].progress
            for index in range(len(path) - 1)
        ]
        peak_delta = max(progress_deltas)

        # Minimum-jerk movement starts and ends slower than its middle section.
        self.assertLess(progress_deltas[0], peak_delta * 0.5)
        self.assertLess(progress_deltas[-1], peak_delta * 0.5)

    def test_unknown_profile_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_human_path(
                start=(0.0, 0.0),
                end=(10.0, 10.0),
                bounds=(0.0, 0.0, 100.0, 100.0),
                profile="robot",
            )

    def test_overshoot_probability_zero_disables_overshoot(self):
        path = generate_human_path(
            start=(100.0, 100.0),
            end=(500.0, 100.0),
            bounds=(0.0, 0.0, 1000.0, 500.0),
            profile="normal",
            seed=5,
            overshoot_probability=0.0,
        )

        self.assertLessEqual(max(sample.x for sample in path), 502.0)
        self.assertEqual((path[-1].x, path[-1].y), (500.0, 100.0))

    def test_overshoot_probability_one_forces_correction_leg(self):
        path = generate_human_path(
            start=(100.0, 100.0),
            end=(500.0, 100.0),
            bounds=(0.0, 0.0, 1000.0, 500.0),
            profile="normal",
            seed=5,
            overshoot_probability=1.0,
        )

        self.assertGreater(max(sample.x for sample in path), 500.0)
        self.assertEqual((path[-1].x, path[-1].y), (500.0, 100.0))

    def test_invalid_overshoot_probability_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_human_path(
                start=(100.0, 100.0),
                end=(500.0, 100.0),
                bounds=(0.0, 0.0, 1000.0, 500.0),
                profile="normal",
                overshoot_probability=1.5,
            )

    def test_hesitation_probability_one_adds_initial_delay(self):
        base_path = generate_human_path(
            start=(100.0, 100.0),
            end=(500.0, 100.0),
            bounds=(0.0, 0.0, 1000.0, 500.0),
            profile="normal",
            seed=5,
            overshoot_probability=0.0,
            hesitation_probability=0.0,
        )
        hesitating_path = generate_human_path(
            start=(100.0, 100.0),
            end=(500.0, 100.0),
            bounds=(0.0, 0.0, 1000.0, 500.0),
            profile="normal",
            seed=5,
            overshoot_probability=0.0,
            hesitation_probability=1.0,
        )

        self.assertEqual(
            [(sample.x, sample.y) for sample in base_path],
            [(sample.x, sample.y) for sample in hesitating_path],
        )
        self.assertGreater(hesitating_path[0].delay, base_path[0].delay)

    def test_invalid_hesitation_probability_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_human_path(
                start=(100.0, 100.0),
                end=(500.0, 100.0),
                bounds=(0.0, 0.0, 1000.0, 500.0),
                profile="normal",
                hesitation_probability=-0.2,
            )

    def test_speed_scale_reduces_total_duration(self):
        normal_path = generate_human_path(
            start=(100.0, 100.0),
            end=(1300.0, 780.0),
            bounds=(0.0, 0.0, 1440.0, 900.0),
            profile="normal",
            seed=8,
            overshoot_probability=0.0,
            hesitation_probability=0.0,
            speed_scale=1.0,
        )
        faster_path = generate_human_path(
            start=(100.0, 100.0),
            end=(1300.0, 780.0),
            bounds=(0.0, 0.0, 1440.0, 900.0),
            profile="normal",
            seed=8,
            overshoot_probability=0.0,
            hesitation_probability=0.0,
            speed_scale=2.0,
        )

        self.assertLess(
            sum(sample.delay for sample in faster_path),
            sum(sample.delay for sample in normal_path),
        )

    def test_invalid_speed_scale_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_human_path(
                start=(100.0, 100.0),
                end=(500.0, 100.0),
                bounds=(0.0, 0.0, 1000.0, 500.0),
                profile="normal",
                speed_scale=0.0,
            )

    def test_configured_profiles_generate_distinct_paths(self):
        paths_by_profile = {
            profile_name: generate_human_path(
                start=(100.0, 100.0),
                end=(800.0, 500.0),
                bounds=(0.0, 0.0, 1000.0, 700.0),
                profile=profile_name,
                seed=123,
            )
            for profile_name in PROFILES
        }

        self.assertEqual(set(paths_by_profile), {"subtle", "normal", "exaggerated"})
        self.assertNotEqual(paths_by_profile["subtle"], paths_by_profile["normal"])
        self.assertNotEqual(paths_by_profile["normal"], paths_by_profile["exaggerated"])


if __name__ == "__main__":
    unittest.main()
