from __future__ import annotations

import sys
import unittest

from scripts.run_checks import build_summary, run_step


class RunChecksTests(unittest.TestCase):
    def test_run_step_captures_failed_command_output(self) -> None:
        result = run_step(
            "captured_failure",
            [
                sys.executable,
                "-c",
                (
                    "import sys; "
                    "print('diagnostic stdout'); "
                    "print('diagnostic stderr', file=sys.stderr); "
                    "raise SystemExit(7)"
                ),
            ],
        )

        self.assertEqual(result["name"], "captured_failure")
        self.assertEqual(result["returncode"], 7)
        self.assertIn("diagnostic stdout", result["stdout"])
        self.assertIn("diagnostic stderr", result["stderr"])
        self.assertEqual(result["command"][0], sys.executable)
        self.assertGreaterEqual(result["duration_seconds"], 0.0)

    def test_build_summary_names_release_candidate_status(self) -> None:
        summary = build_summary(
            [{"name": "unit_tests", "returncode": 0}],
            success=True,
        )

        self.assertTrue(summary["release_candidate_ok"])
        self.assertEqual(summary["release_candidate_status"], "ok")
        self.assertEqual(summary["failed_steps"], [])

    def test_build_summary_names_failed_release_candidate_status(self) -> None:
        summary = build_summary(
            [
                {"name": "unit_tests", "returncode": 0},
                {"name": "dry_run", "returncode": 2},
            ],
            success=False,
        )

        self.assertFalse(summary["release_candidate_ok"])
        self.assertEqual(summary["release_candidate_status"], "failed")
        self.assertEqual(summary["failed_steps"], ["dry_run"])


if __name__ == "__main__":
    unittest.main()
