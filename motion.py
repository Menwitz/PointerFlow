from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Mapping

Point = tuple[float, float]
Bounds = tuple[float, float, float, float]


@dataclass(frozen=True)
class PathSample:
    """One generated cursor position plus the delay before the next sample."""

    x: float
    y: float
    delay: float
    progress: float


@dataclass(frozen=True)
class MotionProfile:
    """Tunable values that control path shape, timing, and imperfection."""

    min_duration: float
    max_duration: float
    speed_range: tuple[float, float]
    sample_rate_range: tuple[int, int]
    curve_strength: float
    drift_strength: float
    tremor_strength: float


PROFILES: Mapping[str, MotionProfile] = {
    "subtle": MotionProfile(
        min_duration=0.12,
        max_duration=1.25,
        speed_range=(1100.0, 1800.0),
        sample_rate_range=(80, 120),
        curve_strength=0.08,
        drift_strength=0.006,
        tremor_strength=0.25,
    ),
    "normal": MotionProfile(
        min_duration=0.16,
        max_duration=1.65,
        speed_range=(850.0, 1500.0),
        sample_rate_range=(70, 110),
        curve_strength=0.15,
        drift_strength=0.012,
        tremor_strength=0.55,
    ),
    "exaggerated": MotionProfile(
        min_duration=0.24,
        max_duration=2.10,
        speed_range=(600.0, 1100.0),
        sample_rate_range=(60, 100),
        curve_strength=0.24,
        drift_strength=0.020,
        tremor_strength=0.95,
    ),
}


def generate_human_path(
    start: Point,
    end: Point,
    bounds: Bounds,
    profile: str = "normal",
    seed: int | None = None,
) -> list[PathSample]:
    """Generate a human-like path from `start` to `end` inside screen bounds.

    Bounds are interpreted as `(min_x, min_y, max_x, max_y)`. The returned
    samples include timing data, so callers can dry-run, plot, test, or replay
    exactly the same generated movement.
    """

    motion_profile = _resolve_profile(profile)
    rng = random.Random(seed)
    start = _clamp_point(start, bounds)
    end = _clamp_point(end, bounds)
    distance = _distance(start, end)

    if distance == 0:
        return [PathSample(x=start[0], y=start[1], delay=0.0, progress=1.0)]

    duration = _duration_for_distance(distance, motion_profile, rng)
    sample_rate = rng.randint(*motion_profile.sample_rate_range)
    step_count = max(2, math.ceil(duration * sample_rate))
    delays = _normalized_delays(step_count, duration, rng)
    control_1, control_2 = _control_points(start, end, distance, motion_profile, rng)
    drift_phase = rng.uniform(0.0, math.tau)
    drift_frequency = rng.uniform(1.1, 2.4)

    samples: list[PathSample] = []
    for step in range(step_count + 1):
        raw_progress = step / step_count
        eased_progress = _minimum_jerk(raw_progress)

        if step == 0:
            x, y = start
        elif step == step_count:
            x, y = end
        else:
            x, y = _bezier_point(start, control_1, control_2, end, eased_progress)
            x, y = _apply_imperfection(
                point=(x, y),
                start=start,
                end=end,
                distance=distance,
                progress=eased_progress,
                profile=motion_profile,
                drift_phase=drift_phase,
                drift_frequency=drift_frequency,
                rng=rng,
            )
            x, y = _clamp_point((x, y), bounds)

        delay = 0.0 if step == step_count else delays[step]
        samples.append(PathSample(x=x, y=y, delay=delay, progress=eased_progress))

    return samples


def _resolve_profile(profile: str) -> MotionProfile:
    if profile not in PROFILES:
        allowed = ", ".join(sorted(PROFILES))
        raise ValueError(f"Unknown motion profile {profile!r}. Expected one of: {allowed}.")
    return PROFILES[profile]


def _distance(start: Point, end: Point) -> float:
    return math.hypot(end[0] - start[0], end[1] - start[1])


def _clamp_point(point: Point, bounds: Bounds) -> Point:
    min_x, min_y, max_x, max_y = bounds
    return (
        min(max(point[0], min_x), max_x),
        min(max(point[1], min_y), max_y),
    )


def _duration_for_distance(
    distance: float,
    profile: MotionProfile,
    rng: random.Random,
) -> float:
    speed = rng.uniform(*profile.speed_range)
    duration = distance / speed
    duration *= rng.uniform(0.92, 1.18)
    return min(max(duration, profile.min_duration), profile.max_duration)


def _normalized_delays(
    step_count: int,
    duration: float,
    rng: random.Random,
) -> list[float]:
    raw_delays = [rng.uniform(0.86, 1.14) for _ in range(step_count)]
    total = sum(raw_delays)
    return [(delay / total) * duration for delay in raw_delays]


def _control_points(
    start: Point,
    end: Point,
    distance: float,
    profile: MotionProfile,
    rng: random.Random,
) -> tuple[Point, Point]:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    unit_x = dx / distance
    unit_y = dy / distance
    normal_x = -unit_y
    normal_y = unit_x

    control_distance = distance * rng.uniform(0.24, 0.46)
    bend = distance * profile.curve_strength * rng.uniform(-1.0, 1.0)
    second_bend = bend * rng.uniform(0.35, 0.85)

    return (
        (
            start[0] + unit_x * control_distance + normal_x * bend,
            start[1] + unit_y * control_distance + normal_y * bend,
        ),
        (
            end[0] - unit_x * control_distance + normal_x * second_bend,
            end[1] - unit_y * control_distance + normal_y * second_bend,
        ),
    )


def _minimum_jerk(progress: float) -> float:
    # This curve starts and ends with zero velocity and acceleration, which
    # reads more like a hand movement than a constant-speed interpolation.
    return 10 * progress**3 - 15 * progress**4 + 6 * progress**5


def _bezier_point(p0: Point, p1: Point, p2: Point, p3: Point, progress: float) -> Point:
    inverse = 1 - progress
    return (
        inverse**3 * p0[0]
        + 3 * inverse**2 * progress * p1[0]
        + 3 * inverse * progress**2 * p2[0]
        + progress**3 * p3[0],
        inverse**3 * p0[1]
        + 3 * inverse**2 * progress * p1[1]
        + 3 * inverse * progress**2 * p2[1]
        + progress**3 * p3[1],
    )


def _apply_imperfection(
    point: Point,
    start: Point,
    end: Point,
    distance: float,
    progress: float,
    profile: MotionProfile,
    drift_phase: float,
    drift_frequency: float,
    rng: random.Random,
) -> Point:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    normal_length = math.hypot(dx, dy)
    if normal_length == 0:
        return point

    normal_x = -dy / normal_length
    normal_y = dx / normal_length
    endpoint_fade = math.sin(math.pi * progress)

    # Drift is low-frequency path wobble. Tremor is tiny local hand shake.
    drift = (
        math.sin(progress * math.tau * drift_frequency + drift_phase)
        * distance
        * profile.drift_strength
        * endpoint_fade
    )
    tremor_x = rng.gauss(0.0, profile.tremor_strength) * endpoint_fade
    tremor_y = rng.gauss(0.0, profile.tremor_strength) * endpoint_fade

    return (
        point[0] + normal_x * drift + tremor_x,
        point[1] + normal_y * drift + tremor_y,
    )
