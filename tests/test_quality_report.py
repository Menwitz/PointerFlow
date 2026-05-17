import unittest

from pointerflow.motion import PROFILES
from scripts.write_quality_report import SEED_SWEEP_SEEDS, build_quality_report


class QualityReportTests(unittest.TestCase):
    def test_quality_report_includes_seed_statistics_by_profile(self):
        report = build_quality_report()
        seed_statistics = report["seed_statistics"]

        self.assertTrue(report["ok"])
        self.assertEqual(seed_statistics["seeds"], list(SEED_SWEEP_SEEDS))
        self.assertEqual(set(seed_statistics["profiles"]), set(PROFILES))

        normal_metrics = seed_statistics["profiles"]["normal"]["metrics"]
        self.assertIn("duration", normal_metrics)
        self.assertIn("p95", normal_metrics["duration"])
        self.assertGreater(normal_metrics["sample_rate"]["mean"], 0.0)


if __name__ == "__main__":
    unittest.main()
