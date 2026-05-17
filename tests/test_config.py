import tempfile
import unittest
from pathlib import Path

from pointerflow.config import ConfigError, load_profiles
from pointerflow.motion import generate_human_path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ConfigLoadingTests(unittest.TestCase):
    def write_config(self, text):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "pointerflow.toml"
        path.write_text(text, encoding="utf-8")
        return path

    def test_example_config_loads_custom_profile_with_built_ins(self):
        profiles = load_profiles(PROJECT_ROOT / "examples" / "pointerflow.toml")

        self.assertIn("careful", profiles)
        self.assertIn("normal", profiles)
        self.assertEqual(profiles["careful"].speed_range, (760.0, 1280.0))
        self.assertEqual(profiles["careful"].sample_rate_range, (72, 112))

    def test_override_config_preserves_unspecified_built_in_fields(self):
        built_in = load_profiles(None)["normal"]
        profiles = load_profiles(PROJECT_ROOT / "examples" / "override-normal.toml")

        self.assertEqual(profiles["normal"].tremor_strength, 0.35)
        self.assertEqual(profiles["normal"].overshoot_probability, 0.05)
        self.assertEqual(profiles["normal"].min_duration, built_in.min_duration)
        self.assertEqual(profiles["normal"].speed_range, built_in.speed_range)

    def test_config_loaded_profiles_keep_seeded_paths_reproducible(self):
        profiles = load_profiles(PROJECT_ROOT / "examples" / "pointerflow.toml")

        first_path = generate_human_path(
            start=(120.0, 400.0),
            end=(900.0, 240.0),
            bounds=(0.0, 0.0, 1440.0, 900.0),
            profile="careful",
            seed=42,
            profiles=profiles,
        )
        second_path = generate_human_path(
            start=(120.0, 400.0),
            end=(900.0, 240.0),
            bounds=(0.0, 0.0, 1440.0, 900.0),
            profile="careful",
            seed=42,
            profiles=profiles,
        )

        self.assertEqual(first_path, second_path)

    def test_missing_config_file_reports_path(self):
        missing_path = PROJECT_ROOT / "examples" / "missing-pointerflow.toml"

        with self.assertRaises(ConfigError) as context:
            load_profiles(missing_path)

        self.assertIn("config file not found", str(context.exception))
        self.assertIn(str(missing_path), str(context.exception))

    def test_unknown_top_level_section_is_rejected(self):
        config_path = self.write_config(
            """
            [motion]
            profile = "normal"
            """
        )

        with self.assertRaises(ConfigError) as context:
            load_profiles(config_path)

        self.assertIn("unknown top-level config section", str(context.exception))
        self.assertIn("motion", str(context.exception))

    def test_unknown_profile_field_is_rejected(self):
        config_path = self.write_config(
            """
            [profiles.normal]
            wobble = 0.2
            """
        )

        with self.assertRaises(ConfigError) as context:
            load_profiles(config_path)

        self.assertIn("unknown field", str(context.exception))
        self.assertIn("wobble", str(context.exception))

    def test_new_profiles_must_define_all_fields(self):
        config_path = self.write_config(
            """
            [profiles.incomplete]
            min_duration = 0.1
            """
        )

        with self.assertRaises(ConfigError) as context:
            load_profiles(config_path)

        self.assertIn("missing required field", str(context.exception))
        self.assertIn("max_duration", str(context.exception))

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

    def test_duration_range_must_be_ordered(self):
        config_path = self.write_config(
            """
            [profiles.normal]
            min_duration = 2.0
            max_duration = 1.0
            """
        )

        with self.assertRaises(ConfigError) as context:
            load_profiles(config_path)

        self.assertIn("min_duration", str(context.exception))
        self.assertIn("max_duration", str(context.exception))

    def test_speed_range_must_be_positive(self):
        config_path = self.write_config(
            """
            [profiles.normal]
            speed_range = [0.0, 1200.0]
            """
        )

        with self.assertRaises(ConfigError) as context:
            load_profiles(config_path)

        self.assertIn("speed_range", str(context.exception))
        self.assertIn("positive", str(context.exception))

    def test_sample_rate_range_must_be_positive_integers(self):
        config_path = self.write_config(
            """
            [profiles.normal]
            sample_rate_range = [0, 100]
            """
        )

        with self.assertRaises(ConfigError) as context:
            load_profiles(config_path)

        self.assertIn("sample_rate_range", str(context.exception))
        self.assertIn("positive", str(context.exception))

    def test_intensity_fields_cannot_be_negative(self):
        config_path = self.write_config(
            """
            [profiles.normal]
            tremor_strength = -0.2
            """
        )

        with self.assertRaises(ConfigError) as context:
            load_profiles(config_path)

        self.assertIn("tremor_strength", str(context.exception))
        self.assertIn("cannot be negative", str(context.exception))


if __name__ == "__main__":
    unittest.main()
