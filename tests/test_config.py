import tempfile
import unittest
from pathlib import Path

from pointerflow.config import ConfigError, load_profiles


class ConfigLoadingTests(unittest.TestCase):
    def write_config(self, text):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "pointerflow.toml"
        path.write_text(text, encoding="utf-8")
        return path

    def test_probability_fields_must_be_between_zero_and_one(self):
        config_path = self.write_config(
            """
            [profiles.normal]
            overshoot_probability = 1.5
            """
        )

        with self.assertRaises(ConfigError) as context:
            load_profiles(config_path)

        self.assertIn("overshoot_probability", str(context.exception))
        self.assertIn("between 0.0 and 1.0", str(context.exception))

    def test_negative_probability_is_rejected(self):
        config_path = self.write_config(
            """
            [profiles.normal]
            hesitation_probability = -0.1
            """
        )

        with self.assertRaises(ConfigError) as context:
            load_profiles(config_path)

        self.assertIn("hesitation_probability", str(context.exception))
        self.assertIn("between 0.0 and 1.0", str(context.exception))


if __name__ == "__main__":
    unittest.main()
