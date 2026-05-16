import json
import unittest
from pathlib import Path

from pointerflow.motion import generate_human_path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_PATH = PROJECT_ROOT / "fixtures" / "path_cases.json"


class PathFixtureTests(unittest.TestCase):
    def test_short_medium_and_long_fixtures_generate_valid_paths(self):
        fixtures = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        fixture_names = {fixture["name"] for fixture in fixtures}

        self.assertEqual(fixture_names, {"short", "medium", "long"})

        for fixture in fixtures:
            with self.subTest(fixture=fixture["name"]):
                path = generate_human_path(
                    start=tuple(fixture["start"]),
                    end=tuple(fixture["target"]),
                    bounds=tuple(fixture["bounds"]),
                    profile=fixture["profile"],
                    seed=fixture["seed"],
                )
                min_x, min_y, max_x, max_y = fixture["bounds"]

                self.assertEqual((path[0].x, path[0].y), tuple(fixture["start"]))
                self.assertEqual((path[-1].x, path[-1].y), tuple(fixture["target"]))
                self.assertGreater(len(path), 2)

                for sample in path:
                    self.assertGreaterEqual(sample.x, min_x)
                    self.assertGreaterEqual(sample.y, min_y)
                    self.assertLessEqual(sample.x, max_x)
                    self.assertLessEqual(sample.y, max_y)


if __name__ == "__main__":
    unittest.main()
