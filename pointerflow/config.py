from __future__ import annotations

import dataclasses
import tomllib
from pathlib import Path
from typing import Any, Mapping

from pointerflow.motion import MotionProfile, PROFILES


class ConfigError(ValueError):
    """Raised when a PointerFlow config file cannot be loaded safely."""


PROFILE_FIELDS = {
    "min_duration",
    "max_duration",
    "speed_range",
    "sample_rate_range",
    "curve_strength",
    "drift_strength",
    "tremor_strength",
    "overshoot_probability",
    "overshoot_distance_range",
    "hesitation_probability",
    "hesitation_range",
}


def load_profiles(
    config_path: str | Path | None,
    base_profiles: Mapping[str, MotionProfile] = PROFILES,
) -> dict[str, MotionProfile]:
    """Load built-in profiles plus optional TOML overrides and additions."""

    profiles = dict(base_profiles)
    if config_path is None:
        return profiles

    config = _read_toml(Path(config_path))
    profile_tables = _profiles_table(config, Path(config_path))

    for profile_name, profile_config in profile_tables.items():
        profiles[profile_name] = _build_profile(
            profile_name=profile_name,
            profile_config=profile_config,
            base_profile=profiles.get(profile_name),
        )

    return profiles


def _read_toml(path: Path) -> Mapping[str, Any]:
    try:
        with path.open("rb") as config_file:
            return tomllib.load(config_file)
    except FileNotFoundError as error:
        raise ConfigError(f"config file not found: {path}") from error
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"invalid TOML in {path}: {error}") from error


def _profiles_table(config: Mapping[str, Any], path: Path) -> Mapping[str, Any]:
    unknown_sections = sorted(set(config) - {"profiles"})
    if unknown_sections:
        joined = ", ".join(unknown_sections)
        raise ConfigError(f"unknown top-level config section(s) in {path}: {joined}")

    profiles = config.get("profiles")
    if not isinstance(profiles, dict) or not profiles:
        raise ConfigError(f"config file must define at least one [profiles.<name>] table: {path}")

    return profiles


def _build_profile(
    profile_name: str,
    profile_config: Any,
    base_profile: MotionProfile | None,
) -> MotionProfile:
    if not isinstance(profile_config, dict):
        raise ConfigError(f"profile {profile_name!r} must be a TOML table")

    unknown_fields = sorted(set(profile_config) - PROFILE_FIELDS)
    if unknown_fields:
        expected = ", ".join(sorted(PROFILE_FIELDS))
        unknown = ", ".join(unknown_fields)
        raise ConfigError(
            f"profile {profile_name!r} has unknown field(s): {unknown}. "
            f"Expected fields: {expected}"
        )

    # Built-in profile names can be partial overrides. New profile names must
    # provide a complete MotionProfile so missing values never become implicit.
    values = dataclasses.asdict(base_profile) if base_profile is not None else {}
    for field_name, raw_value in profile_config.items():
        values[field_name] = _validate_field(profile_name, field_name, raw_value)

    missing_fields = sorted(PROFILE_FIELDS - set(values))
    if missing_fields:
        joined = ", ".join(missing_fields)
        raise ConfigError(f"profile {profile_name!r} is missing required field(s): {joined}")

    _validate_profile_relationships(profile_name, values)
    return MotionProfile(**values)


def _validate_field(profile_name: str, field_name: str, raw_value: Any) -> Any:
    if field_name == "sample_rate_range":
        return _int_range(profile_name, field_name, raw_value)
    if field_name.endswith("_range"):
        return _float_range(profile_name, field_name, raw_value)
    if field_name.endswith("_probability"):
        return _probability(profile_name, field_name, raw_value)
    return _non_negative_number(profile_name, field_name, raw_value)


def _float_range(profile_name: str, field_name: str, raw_value: Any) -> tuple[float, float]:
    if not isinstance(raw_value, list | tuple) or len(raw_value) != 2:
        raise ConfigError(f"profile {profile_name!r} field {field_name!r} must be a two-item range")

    low = _number(profile_name, field_name, raw_value[0])
    high = _number(profile_name, field_name, raw_value[1])
    if low < 0.0 or high < 0.0:
        raise ConfigError(f"profile {profile_name!r} field {field_name!r} cannot be negative")
    if low > high:
        raise ConfigError(f"profile {profile_name!r} field {field_name!r} must be ordered low-to-high")
    return (low, high)


def _int_range(profile_name: str, field_name: str, raw_value: Any) -> tuple[int, int]:
    if not isinstance(raw_value, list | tuple) or len(raw_value) != 2:
        raise ConfigError(f"profile {profile_name!r} field {field_name!r} must be a two-item range")

    low = _integer(profile_name, field_name, raw_value[0])
    high = _integer(profile_name, field_name, raw_value[1])
    if low <= 0 or high <= 0:
        raise ConfigError(f"profile {profile_name!r} field {field_name!r} must be positive")
    if low > high:
        raise ConfigError(f"profile {profile_name!r} field {field_name!r} must be ordered low-to-high")
    return (low, high)


def _probability(profile_name: str, field_name: str, raw_value: Any) -> float:
    value = _number(profile_name, field_name, raw_value)
    if value < 0.0 or value > 1.0:
        raise ConfigError(f"profile {profile_name!r} field {field_name!r} must be between 0.0 and 1.0")
    return value


def _non_negative_number(profile_name: str, field_name: str, raw_value: Any) -> float:
    value = _number(profile_name, field_name, raw_value)
    if value < 0.0:
        raise ConfigError(f"profile {profile_name!r} field {field_name!r} cannot be negative")
    return value


def _number(profile_name: str, field_name: str, raw_value: Any) -> float:
    if isinstance(raw_value, bool) or not isinstance(raw_value, int | float):
        raise ConfigError(f"profile {profile_name!r} field {field_name!r} must be a number")
    return float(raw_value)


def _integer(profile_name: str, field_name: str, raw_value: Any) -> int:
    if isinstance(raw_value, bool) or not isinstance(raw_value, int):
        raise ConfigError(f"profile {profile_name!r} field {field_name!r} must be an integer")
    return raw_value


def _validate_profile_relationships(profile_name: str, values: Mapping[str, Any]) -> None:
    if values["min_duration"] <= 0.0:
        raise ConfigError(f"profile {profile_name!r} field 'min_duration' must be greater than 0.0")
    if values["max_duration"] <= 0.0:
        raise ConfigError(f"profile {profile_name!r} field 'max_duration' must be greater than 0.0")
    if values["min_duration"] > values["max_duration"]:
        raise ConfigError(
            f"profile {profile_name!r} fields 'min_duration' and 'max_duration' "
            "must be ordered low-to-high"
        )
    if values["speed_range"][0] <= 0.0:
        raise ConfigError(f"profile {profile_name!r} field 'speed_range' must be positive")
