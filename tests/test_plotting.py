import tempfile
import unittest
from pathlib import Path

from pointerflow.motion import generate_human_path
from pointerflow.motion_quality import analyze_path_quality
from pointerflow.plotting import render_path_svg, render_profile_comparison_svg


class PathPlottingTests(unittest.TestCase):
    def test_render_path_svg_writes_visual_report(self):
        path = generate_human_path(
            start=(120.0, 400.0),
            end=(900.0, 240.0),
            bounds=(0.0, 0.0, 1440.0, 900.0),
            profile="normal",
            seed=42,
        )

        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "path.svg"

            rendered_path = render_path_svg(
                path=path,
                bounds=(0.0, 0.0, 1440.0, 900.0),
                output_path=output_path,
            )

            svg = rendered_path.read_text(encoding="utf-8")

        self.assertIn("<svg", svg)
        self.assertIn("<polyline", svg)
        self.assertIn('fill="#1f8a5b"', svg)
        self.assertIn('fill="#c75c34"', svg)
        self.assertIn("samples=", svg)
        self.assertIn("duration=", svg)
        self.assertIn("sample_rate=", svg)
        self.assertIn("max_step=", svg)
        self.assertIn("backward_steps=", svg)
        self.assertIn("start_speed_ratio=", svg)
        self.assertIn("landing_speed_ratio=", svg)

    def test_render_path_svg_rejects_empty_path(self):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "empty.svg"

            with self.assertRaises(ValueError):
                render_path_svg([], (0.0, 0.0, 100.0, 100.0), output_path)

    def test_render_path_svg_uses_motion_quality_metrics(self):
        path = generate_human_path(
            start=(120.0, 400.0),
            end=(900.0, 240.0),
            bounds=(0.0, 0.0, 1440.0, 900.0),
            profile="normal",
            seed=42,
        )
        quality = analyze_path_quality(path, (120.0, 400.0), (900.0, 240.0))

        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "path.svg"
            rendered_path = render_path_svg(
                path=path,
                bounds=(0.0, 0.0, 1440.0, 900.0),
                output_path=output_path,
            )
            svg = rendered_path.read_text(encoding="utf-8")

        self.assertIn(f"sample_rate={quality.sample_rate:.1f}/s", svg)
        self.assertIn(f"max_step={quality.max_step_distance:.1f}px", svg)
        self.assertIn(f"backward_steps={quality.backward_steps}", svg)

    def test_render_profile_comparison_svg_writes_profiles(self):
        paths = {
            profile: generate_human_path(
                start=(120.0, 400.0),
                end=(900.0, 240.0),
                bounds=(0.0, 0.0, 1440.0, 900.0),
                profile=profile,
                seed=42,
            )
            for profile in ("subtle", "normal")
        }

        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "profiles.svg"
            rendered_path = render_profile_comparison_svg(
                profile_paths=paths,
                bounds=(0.0, 0.0, 1440.0, 900.0),
                output_path=output_path,
            )
            svg = rendered_path.read_text(encoding="utf-8")

        self.assertIn("PointerFlow profile comparison", svg)
        self.assertIn("profiles=subtle, normal", svg)
        self.assertGreaterEqual(svg.count("<polyline"), 2)


if __name__ == "__main__":
    unittest.main()
