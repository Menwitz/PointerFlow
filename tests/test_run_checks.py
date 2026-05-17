from __future__ import annotations

import sys
import unittest

from scripts.run_checks import run_step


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


if __name__ == "__main__":
    unittest.main()
