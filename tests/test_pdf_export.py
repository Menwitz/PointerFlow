import tempfile
import unittest
from pathlib import Path

from pointerflow.motion import generate_human_path
from pointerflow.pdf_export import render_path_pdf, render_profile_comparison_pdf


class PdfExportTests(unittest.TestCase):
    def test_render_path_pdf_writes_pdf_report(self):
        path = generate_human_path(
            start=(120.0, 400.0),
            end=(900.0, 240.0),
            bounds=(0.0, 0.0, 1440.0, 900.0),
            profile="normal",
            seed=42,
        )

        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "path.pdf"
            rendered_path = render_path_pdf(
                path=path,
                bounds=(0.0, 0.0, 1440.0, 900.0),
                output_path=output_path,
            )
            payload = rendered_path.read_bytes()

        self.assertTrue(payload.startswith(b"%PDF-1.4"))
        self.assertIn(b"PointerFlow path inspection", payload)
        self.assertIn(b"%%EOF", payload)

    def test_render_profile_comparison_pdf_writes_pdf_report(self):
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
            output_path = Path(directory) / "profiles.pdf"
            rendered_path = render_profile_comparison_pdf(
                profile_paths=paths,
                bounds=(0.0, 0.0, 1440.0, 900.0),
                output_path=output_path,
            )
            payload = rendered_path.read_bytes()

        self.assertTrue(payload.startswith(b"%PDF-1.4"))
        self.assertIn(b"PointerFlow profile comparison", payload)
        self.assertIn(b"normal", payload)


if __name__ == "__main__":
    unittest.main()
