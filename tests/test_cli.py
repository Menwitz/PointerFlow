import contextlib
import datetime
import io
import json
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

import human_mouse
import pointerflow.cli as pointerflow_cli


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class PointerFlowCliTests(unittest.TestCase):
    def run_cli(self, *arguments):
        return subprocess.run(
            [sys.executable, "-m", "pointerflow.cli", *arguments],
            cwd=PROJECT_ROOT,
            capture_output=True,
            check=True,
            text=True,
        )

    def test_dry_run_prints_generated_path_without_quartz(self):
        result = self.run_cli(
            "dry-run",
            "--start",
            "120,400",
            "--target",
            "900,240",
            "--bounds",
            "0,0,1440,900",
            "--profile",
            "normal",
            "--seed",
            "42",
        )

        lines = result.stdout.strip().splitlines()

        self.assertEqual(lines[0], "index,x,y,delay,progress")
        self.assertGreater(len(lines), 2)
        self.assertTrue(lines[1].startswith("0,120.000,400.000,"))
        self.assertTrue(lines[-1].startswith(f"{len(lines) - 2},900.000,240.000,0.000000,"))

    def test_dry_run_format_csv_prints_generated_path(self):
        result = self.run_cli(
            "dry-run",
            "--format",
            "csv",
            "--start",
            "120,400",
            "--target",
            "900,240",
            "--bounds",
            "0,0,1440,900",
            "--profile",
            "normal",
            "--seed",
            "42",
        )

        self.assertTrue(result.stdout.startswith("index,x,y,delay,progress\n"))
        self.assertIn(",900.000,240.000,0.000000,1.000000", result.stdout)

    def test_dry_run_format_json_prints_structured_samples(self):
        result = self.run_cli(
            "dry-run",
            "--format",
            "json",
            "--start",
            "120,400",
            "--target",
            "900,240",
            "--bounds",
            "0,0,1440,900",
            "--profile",
            "normal",
            "--seed",
            "42",
        )

        payload = json.loads(result.stdout)

        self.assertEqual(payload["metadata"]["profile"], "normal")
        self.assertEqual(payload["samples"][0]["x"], 120.0)
        self.assertEqual(payload["samples"][-1]["y"], 240.0)
        self.assertEqual(payload["samples"][-1]["delay"], 0.0)

    def test_dry_run_json_output_file_contains_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "path.json"

            result = self.run_cli(
                "dry-run",
                "--format",
                "json",
                "--output",
                str(output_path),
                "--start",
                "120,400",
                "--target",
                "900,240",
                "--bounds",
                "0,0,1440,900",
                "--profile",
                "normal",
                "--seed",
                "42",
            )
            payload = json.loads(output_path.read_text(encoding="utf-8"))

        self.assertIn(str(output_path), result.stdout)
        self.assertEqual(payload["metadata"]["seed"], 42)
        self.assertEqual(payload["metadata"]["bounds"], [0.0, 0.0, 1440.0, 900.0])
        self.assertEqual(payload["metadata"]["sample_count"], len(payload["samples"]))
        self.assertGreater(payload["metadata"]["duration"], 0.0)

    def test_help_documents_available_modes_and_options(self):
        result = self.run_cli("--help")

        self.assertIn("PointerFlow", result.stdout)
        self.assertIn("compare", result.stdout)
        self.assertIn("dry-run", result.stdout)
        self.assertIn("plot", result.stdout)
        self.assertIn("replay", result.stdout)
        self.assertIn("run", result.stdout)
        self.assertIn("actions", result.stdout)
        self.assertIn("observe", result.stdout)
        self.assertIn("agent", result.stdout)
        self.assertIn("memory", result.stdout)

        run_help = self.run_cli("run", "--help")
        actions_help = self.run_cli("actions", "--help")
        observe_help = self.run_cli("observe", "--help")
        agent_help = self.run_cli("agent", "--help")
        memory_help = self.run_cli("memory", "--help")
        dry_run_help = self.run_cli("dry-run", "--help")
        plot_help = self.run_cli("plot", "--help")
        compare_help = self.run_cli("compare", "--help")
        replay_help = self.run_cli("replay", "--help")

        self.assertIn("--margin", run_help.stdout)
        self.assertIn("--list", actions_help.stdout)
        self.assertIn("--json", observe_help.stdout)
        self.assertIn("--screenshot", observe_help.stdout)
        self.assertIn("--task-file", agent_help.stdout)
        self.assertIn("--budget", agent_help.stdout)
        self.assertIn("--trace-dir", agent_help.stdout)
        self.assertIn("--env-file", agent_help.stdout)
        self.assertIn("--planner-timeout", agent_help.stdout)
        self.assertIn("--list", memory_help.stdout)
        self.assertIn("--clear", memory_help.stdout)
        self.assertIn("--target", run_help.stdout)
        self.assertIn("--target-region", run_help.stdout)
        self.assertIn("--avoid-region", run_help.stdout)
        self.assertIn("--display", run_help.stdout)
        self.assertIn("--profile", dry_run_help.stdout)
        self.assertIn("--seed", dry_run_help.stdout)
        self.assertIn("--overshoot-probability", dry_run_help.stdout)
        self.assertIn("--hesitation-probability", dry_run_help.stdout)
        self.assertIn("--speed-scale", dry_run_help.stdout)
        self.assertIn("--target", dry_run_help.stdout)
        self.assertIn("--output", plot_help.stdout)
        self.assertIn("--export", plot_help.stdout)
        self.assertIn("--profiles", compare_help.stdout)
        self.assertIn("--output", compare_help.stdout)
        self.assertIn("--export", compare_help.stdout)
        self.assertIn("--input", replay_help.stdout)
        self.assertIn("--delay-scale", replay_help.stdout)

    def test_run_rejects_non_positive_count(self):
        result = subprocess.run(
            [sys.executable, "-m", "pointerflow.cli", "run", "--count", "0"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 2)
        self.assertIn("argument --count: expected a positive integer", result.stderr)

    def test_run_rejects_non_positive_max_duration(self):
        result = subprocess.run(
            [sys.executable, "-m", "pointerflow.cli", "run", "--max-duration", "-1"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 2)
        self.assertIn("argument --max-duration: expected a positive number", result.stderr)

    def test_run_once_stops_after_one_mocked_movement(self):
        args = pointerflow_cli.build_parser().parse_args(["run", "--once", "--no-idle"])

        with mock.patch.object(pointerflow_cli, "macos_event_api", return_value=self.fake_event_api()):
            with mock.patch.object(pointerflow_cli, "human_move") as human_move:
                pointerflow_cli.run_real_cursor(args)

        self.assertEqual(human_move.call_count, 1)

    def test_run_count_stops_after_requested_mocked_movements(self):
        args = pointerflow_cli.build_parser().parse_args(
            ["run", "--count", "2", "--no-idle", "--seed", "1"]
        )

        with mock.patch.object(pointerflow_cli, "macos_event_api", return_value=self.fake_event_api()):
            with mock.patch.object(pointerflow_cli, "human_move") as human_move:
                pointerflow_cli.run_real_cursor(args)

        self.assertEqual(human_move.call_count, 2)

    def test_run_max_duration_can_stop_before_mocked_movement(self):
        args = pointerflow_cli.build_parser().parse_args(["run", "--max-duration", "1"])

        with mock.patch.object(pointerflow_cli, "macos_event_api", return_value=self.fake_event_api()):
            with mock.patch.object(pointerflow_cli, "human_move") as human_move:
                with mock.patch.object(pointerflow_cli.time, "monotonic", side_effect=[0.0, 2.0]):
                    pointerflow_cli.run_real_cursor(args)

        human_move.assert_not_called()

    def test_run_cursor_display_uses_display_containing_cursor(self):
        args = pointerflow_cli.build_parser().parse_args(
            ["run", "--once", "--no-idle", "--display", "cursor", "--seed", "1"]
        )
        display_bounds = [
            (0.0, 0.0, 1000.0, 700.0),
            (1000.0, 0.0, 2000.0, 700.0),
        ]

        with mock.patch.object(
            pointerflow_cli,
            "macos_event_api",
            return_value=self.fake_event_api(cursor=(1500.0, 100.0), display_bounds=display_bounds),
        ):
            with mock.patch.object(pointerflow_cli, "human_move") as human_move:
                pointerflow_cli.run_real_cursor(args)

        self.assertEqual(human_move.call_args.args[4], display_bounds[1])

    def test_run_display_all_uses_union_of_active_displays(self):
        args = pointerflow_cli.build_parser().parse_args(
            ["run", "--once", "--no-idle", "--display", "all", "--seed", "1"]
        )
        display_bounds = [
            (0.0, 0.0, 1000.0, 700.0),
            (1000.0, -100.0, 2200.0, 800.0),
        ]

        with mock.patch.object(
            pointerflow_cli,
            "macos_event_api",
            return_value=self.fake_event_api(display_bounds=display_bounds),
        ):
            with mock.patch.object(pointerflow_cli, "human_move") as human_move:
                pointerflow_cli.run_real_cursor(args)

        self.assertEqual(human_move.call_args.args[4], (0.0, -100.0, 2200.0, 800.0))

    def test_run_display_index_rejects_missing_display(self):
        args = pointerflow_cli.build_parser().parse_args(
            ["run", "--once", "--display", "3"]
        )

        with mock.patch.object(
            pointerflow_cli,
            "macos_event_api",
            return_value=self.fake_event_api(
                display_bounds=[
                    (0.0, 0.0, 1000.0, 700.0),
                    (1000.0, 0.0, 2000.0, 700.0),
                ]
            ),
        ):
            with self.assertRaises(pointerflow_cli.RuntimeSafetyError) as context:
                pointerflow_cli.run_real_cursor(args)

        self.assertIn("display 3 requested", str(context.exception))

    def test_replay_saved_json_posts_samples_with_mocked_events(self):
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "path.json"
            input_path.write_text(
                json.dumps(
                    {
                        "samples": [
                            {"x": 120.0, "y": 400.0, "delay": 0.01},
                            {"x": 900.0, "y": 240.0, "delay": 0.0},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            args = pointerflow_cli.build_parser().parse_args(
                ["replay", "--input", str(input_path)]
            )
            post_mouse_move = mock.Mock()

            with mock.patch.object(
                pointerflow_cli,
                "macos_event_api",
                return_value=(
                    lambda: (0.0, 0.0),
                    lambda: [(0.0, 0.0, 1440.0, 900.0)],
                    post_mouse_move,
                ),
            ):
                with mock.patch.object(pointerflow_cli.time, "sleep") as sleep:
                    pointerflow_cli.replay_saved_path(args)

        self.assertEqual(
            post_mouse_move.call_args_list,
            [mock.call(120.0, 400.0), mock.call(900.0, 240.0)],
        )
        self.assertEqual(sleep.call_args_list, [mock.call(0.01), mock.call(0.0)])

    def test_replay_rejects_malformed_json_before_posting_events(self):
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "path.json"
            input_path.write_text(
                json.dumps({"samples": [{"x": 120.0, "delay": 0.01}]}),
                encoding="utf-8",
            )

            with self.assertRaises(pointerflow_cli.ReplayInputError):
                pointerflow_cli.load_replay_samples(input_path)

    def fake_event_api(
        self,
        cursor=(100.0, 100.0),
        display_bounds=(0.0, 0.0, 1000.0, 700.0),
    ):
        return (
            lambda: cursor,
            lambda: display_bounds,
            lambda x, y: None,
        )

    def test_plot_writes_svg_report(self):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "path.svg"

            result = self.run_cli(
                "plot",
                "--start",
                "120,400",
                "--target",
                "900,240",
                "--bounds",
                "0,0,1440,900",
                "--profile",
                "normal",
                "--seed",
                "42",
                "--output",
                str(output_path),
            )

            svg = output_path.read_text(encoding="utf-8")

        self.assertIn(str(output_path), result.stdout)
        self.assertIn("<svg", svg)
        self.assertIn("<polyline", svg)
        self.assertIn("PointerFlow path inspection", svg)

    def test_compare_writes_profile_comparison_svg(self):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "profile-comparison.svg"

            result = self.run_cli(
                "compare",
                "--profiles",
                "subtle,normal",
                "--start",
                "120,400",
                "--target",
                "900,240",
                "--bounds",
                "0,0,1440,900",
                "--seed",
                "42",
                "--output",
                str(output_path),
            )
            svg = output_path.read_text(encoding="utf-8")

        self.assertIn(str(output_path), result.stdout)
        self.assertIn("PointerFlow profile comparison", svg)
        self.assertIn("profiles=subtle, normal", svg)

    def test_plot_can_export_pdf_next_to_svg(self):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "path.svg"
            pdf_path = output_path.with_suffix(".pdf")

            result = self.run_cli(
                "plot",
                "--start",
                "120,400",
                "--target",
                "900,240",
                "--bounds",
                "0,0,1440,900",
                "--seed",
                "42",
                "--output",
                str(output_path),
                "--export",
                "pdf",
            )
            pdf_exists = pdf_path.exists()

        self.assertIn(str(output_path), result.stdout)
        self.assertIn(str(pdf_path), result.stdout)
        self.assertTrue(pdf_exists)

    def test_keyboard_interrupt_exits_without_traceback(self):
        with mock.patch.object(pointerflow_cli, "main", side_effect=KeyboardInterrupt):
            stderr = io.StringIO()

            with contextlib.redirect_stderr(stderr):
                exit_code = pointerflow_cli.run_cli(["run"])

        self.assertEqual(exit_code, 130)
        self.assertIn("Interrupted by user.", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_runtime_safety_error_exits_without_traceback(self):
        with mock.patch.object(
            pointerflow_cli,
            "main",
            side_effect=pointerflow_cli.RuntimeSafetyError("Accessibility required"),
        ):
            stderr = io.StringIO()

            with contextlib.redirect_stderr(stderr):
                exit_code = pointerflow_cli.run_cli(["run"])

        self.assertEqual(exit_code, 1)
        self.assertIn("Runtime error: Accessibility required", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_human_mouse_shim_still_exposes_help(self):
        result = subprocess.run(
            [sys.executable, "human_mouse.py", "--help"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            check=True,
            text=True,
        )

        self.assertIn("PointerFlow", result.stdout)
        self.assertIn("dry-run", result.stdout)

    def test_human_mouse_shim_keeps_keyboard_interrupt_behavior(self):
        with mock.patch.object(human_mouse, "main", side_effect=KeyboardInterrupt):
            stderr = io.StringIO()

            with contextlib.redirect_stderr(stderr):
                exit_code = human_mouse.run_cli(["run"])

        self.assertEqual(exit_code, 130)
        self.assertIn("Interrupted by user.", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_default_report_path_uses_timestamped_run_directory(self):
        moment = datetime.datetime(2026, 5, 17, 1, 2, 3, tzinfo=datetime.timezone.utc)

        path = pointerflow_cli.default_report_path("path.svg", now=moment)

        self.assertEqual(path, "reports/runs/20260517T010203Z/path.svg")


if __name__ == "__main__":
    unittest.main()
