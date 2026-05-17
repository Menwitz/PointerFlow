import json
import unittest
from pathlib import Path

from pointerflow.motion import generate_human_path
from pointerflow.motion_quality import analyze_path_quality, summarize_values


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_PATH = PROJECT_ROOT / "fixtures" / "path_cases.json"
TIMING_TARGETS = {
    "short": (0.120, 0.350),
    "medium": (0.350, 0.900),
    "long": (0.900, 1.800),
}


class MotionQualityTests(unittest.TestCase):
    def test_fixture_paths_meet_timing_and_continuity_targets(self):
        fixtures = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

        for fixture in fixtures:
            with self.subTest(fixture=fixture["name"]):
                path = generate_human_path(
                    start=tuple(fixture["start"]),
                    end=tuple(fixture["target"]),
                    bounds=tuple(fixture["bounds"]),
                    profile=fixture["profile"],
                    seed=fixture["seed"],
                    overshoot_probability=0.0,
                    hesitation_probability=0.0,
                )
                quality = analyze_path_quality(
                    path,
                    expected_start=tuple(fixture["start"]),
                    expected_end=tuple(fixture["target"]),
                )
                min_duration, max_duration = TIMING_TARGETS[fixture["name"]]

                self.assertGreaterEqual(quality.duration, min_duration)
                self.assertLessEqual(quality.duration, max_duration)
                self.assertGreaterEqual(quality.sample_rate, 60.0)
                self.assertLessEqual(quality.sample_rate, 120.0)
                self.assertLessEqual(quality.max_step_distance, 40.0)

    def test_fixture_paths_land_exactly_and_slow_before_landing(self):
        fixtures = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

        for fixture in fixtures:
            with self.subTest(fixture=fixture["name"]):
                path = generate_human_path(
                    start=tuple(fixture["start"]),
                    end=tuple(fixture["target"]),
                    bounds=tuple(fixture["bounds"]),
                    profile=fixture["profile"],
                    seed=fixture["seed"],
                    overshoot_probability=0.0,
                    hesitation_probability=0.0,
                )
                quality = analyze_path_quality(
                    path,
                    expected_start=tuple(fixture["start"]),
                    expected_end=tuple(fixture["target"]),
                )

                self.assertEqual(quality.start_error, 0.0)
                self.assertEqual(quality.end_error, 0.0)
                self.assertLessEqual(quality.initial_speed_ratio, 0.50)
                self.assertLessEqual(quality.final_speed_ratio, 0.50)

    def test_fixture_paths_do_not_visibly_vibrate(self):
        fixtures = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

        for fixture in fixtures:
            with self.subTest(fixture=fixture["name"]):
                path = generate_human_path(
                    start=tuple(fixture["start"]),
                    end=tuple(fixture["target"]),
                    bounds=tuple(fixture["bounds"]),
                    profile=fixture["profile"],
                    seed=fixture["seed"],
                    overshoot_probability=0.0,
                    hesitation_probability=0.0,
                )
                quality = analyze_path_quality(
                    path,
                    expected_start=tuple(fixture["start"]),
                    expected_end=tuple(fixture["target"]),
                )

                self.assertEqual(quality.backward_steps, 0)

    def test_summarize_values_reports_distribution(self):
        summary = summarize_values([1.0, 2.0, 3.0, 4.0, 5.0])

        self.assertEqual(summary["min"], 1.0)
        self.assertEqual(summary["max"], 5.0)
        self.assertEqual(summary["mean"], 3.0)
        self.assertEqual(summary["p50"], 3.0)
        self.assertEqual(summary["p95"], 4.8)


if __name__ == "__main__":
    unittest.main()
