from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Mapping

from pointerflow.motion import Bounds, Point


@dataclass(frozen=True)
class IdleAction:
    """A pause-only or movement idle action chosen between work-like moves."""

    mode: str
    pause: float
    target: Point | None = None


@dataclass(frozen=True)
class IdleSettings:
    """Weighted idle behavior settings that favor pauses and small motion."""

    mode_weights: Mapping[str, float]
    short_pause_range: tuple[float, float]
    medium_pause_range: tuple[float, float]
    long_pause_range: tuple[float, float]
    hover_pause_range: tuple[float, float]
    hover_radius: float
    nearby_radius: float
    scan_margin: float


DEFAULT_IDLE_SETTINGS = IdleSettings(
    mode_weights={
        "short_pause": 0.34,
        "medium_pause": 0.22,
        "long_pause": 0.08,
        "hover_drift": 0.16,
        "nearby_reposition": 0.16,
        "scan_movement": 0.04,
    },
    short_pause_range=(0.8, 2.4),
    medium_pause_range=(2.8, 7.0),
    long_pause_range=(9.0, 24.0),
    hover_pause_range=(0.15, 0.55),
    hover_radius=10.0,
    nearby_radius=120.0,
    scan_margin=120.0,
)


def choose_idle_action(
    current: Point,
    bounds: Bounds,
    rng: random.Random | None = None,
    settings: IdleSettings = DEFAULT_IDLE_SETTINGS,
    mode: str | None = None,
) -> IdleAction:
    """Choose one idle action that avoids a repetitive screensaver rhythm."""

    rng = rng or random.Random()
    chosen_mode = mode or _weighted_mode(settings.mode_weights, rng)

    if chosen_mode == "short_pause":
        return IdleAction(chosen_mode, rng.uniform(*settings.short_pause_range))
    if chosen_mode == "medium_pause":
        return IdleAction(chosen_mode, rng.uniform(*settings.medium_pause_range))
    if chosen_mode == "long_pause":
        return IdleAction(chosen_mode, rng.uniform(*settings.long_pause_range))
    if chosen_mode == "hover_drift":
        return IdleAction(
            chosen_mode,
            rng.uniform(*settings.hover_pause_range),
            _nearby_target(current, bounds, settings.hover_radius, rng),
        )
    if chosen_mode == "nearby_reposition":
        return IdleAction(
            chosen_mode,
            rng.uniform(*settings.hover_pause_range),
            _nearby_target(current, bounds, settings.nearby_radius, rng),
        )
    if chosen_mode == "scan_movement":
        return IdleAction(
            chosen_mode,
            rng.uniform(*settings.hover_pause_range),
            _scan_target(bounds, settings.scan_margin, rng),
        )

    raise ValueError(f"unknown idle mode {chosen_mode!r}")


def _weighted_mode(weights: Mapping[str, float], rng: random.Random) -> str:
    modes = list(weights)
    values = [weights[mode] for mode in modes]
    return rng.choices(modes, weights=values, k=1)[0]


def _nearby_target(
    current: Point,
    bounds: Bounds,
    radius: float,
    rng: random.Random,
) -> Point:
    angle = rng.uniform(0.0, math.tau)
    distance = rng.uniform(radius * 0.25, radius)
    return _clamp_point(
        (
            current[0] + math.cos(angle) * distance,
            current[1] + math.sin(angle) * distance,
        ),
        bounds,
    )


def _scan_target(bounds: Bounds, margin: float, rng: random.Random) -> Point:
    min_x, min_y, max_x, max_y = bounds
    width = max_x - min_x
    height = max_y - min_y
    safe_margin = min(margin, max(width / 2 - 1, 0), max(height / 2 - 1, 0))
    return (
        rng.uniform(min_x + safe_margin, max_x - safe_margin),
        rng.uniform(min_y + safe_margin, max_y - safe_margin),
    )


def _clamp_point(point: Point, bounds: Bounds) -> Point:
    min_x, min_y, max_x, max_y = bounds
    return (
        min(max(point[0], min_x), max_x),
        min(max(point[1], min_y), max_y),
    )
