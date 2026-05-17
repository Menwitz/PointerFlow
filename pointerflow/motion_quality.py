from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Sequence

from pointerflow.motion import PathSample, Point


@dataclass(frozen=True)
class MotionQuality:
    """Objective quality measurements for one generated cursor path."""

    duration: float
    sample_rate: float
    max_step_distance: float
    start_error: float
    end_error: float
    backward_steps: int
    initial_speed_ratio: float
    final_speed_ratio: float

    def as_dict(self) -> dict[str, float | int]:
        return asdict(self)


def analyze_path_quality(
    path: Sequence[PathSample],
    expected_start: Point,
    expected_end: Point,
) -> MotionQuality:
    """Measure continuity, endpoint accuracy, pacing, and landing smoothness."""

    if len(path) < 2:
        raise ValueError("path must contain at least two samples")

    distances = _segment_distances(path)
    duration = sum(sample.delay for sample in path)
    sample_rate = (len(path) - 1) / duration if duration > 0 else 0.0
    speeds = _segment_speeds(path, distances)
    initial_speed, middle_speed, final_speed = _speed_bands(speeds)

    # Backward progress along the intended start/end axis reads as vibration
    # because the cursor appears to twitch against its main travel direction.
    backward_steps = _backward_progress_count(path, expected_start, expected_end)

    return MotionQuality(
        duration=duration,
        sample_rate=sample_rate,
        max_step_distance=max(distances),
        start_error=_distance((path[0].x, path[0].y), expected_start),
        end_error=_distance((path[-1].x, path[-1].y), expected_end),
        backward_steps=backward_steps,
        initial_speed_ratio=initial_speed / middle_speed if middle_speed > 0 else 0.0,
        final_speed_ratio=final_speed / middle_speed if middle_speed > 0 else 0.0,
    )


def summarize_quality_metrics(qualities: Sequence[MotionQuality]) -> dict[str, dict[str, float]]:
    if not qualities:
        raise ValueError("at least one quality result is required")

    metric_names = qualities[0].as_dict().keys()
    return {
        metric_name: summarize_values(
            [float(quality.as_dict()[metric_name]) for quality in qualities]
        )
        for metric_name in metric_names
    }


def summarize_values(values: Sequence[float]) -> dict[str, float]:
    if not values:
        raise ValueError("at least one value is required")

    ordered = sorted(values)
    return {
        "min": ordered[0],
        "max": ordered[-1],
        "mean": _average(ordered),
        "p50": _percentile(ordered, 0.50),
        "p95": _percentile(ordered, 0.95),
    }


def _segment_distances(path: Sequence[PathSample]) -> list[float]:
    return [
        _distance((path[index].x, path[index].y), (path[index + 1].x, path[index + 1].y))
        for index in range(len(path) - 1)
    ]


def _segment_speeds(
    path: Sequence[PathSample],
    distances: Sequence[float],
) -> list[float]:
    speeds = []
    for index, distance in enumerate(distances):
        delay = path[index].delay
        speeds.append(distance / delay if delay > 0 else 0.0)
    return speeds


def _speed_bands(speeds: Sequence[float]) -> tuple[float, float, float]:
    band_size = max(1, len(speeds) // 5)
    middle_start = max(0, len(speeds) // 2 - band_size // 2)
    middle_end = min(len(speeds), middle_start + band_size)
    return (
        _average(speeds[:band_size]),
        _average(speeds[middle_start:middle_end]),
        _average(speeds[-band_size:]),
    )


def _backward_progress_count(
    path: Sequence[PathSample],
    expected_start: Point,
    expected_end: Point,
) -> int:
    dx = expected_end[0] - expected_start[0]
    dy = expected_end[1] - expected_start[1]
    distance = math.hypot(dx, dy)
    if distance == 0:
        return 0

    unit_x = dx / distance
    unit_y = dy / distance
    projections = [
        (sample.x - expected_start[0]) * unit_x
        + (sample.y - expected_start[1]) * unit_y
        for sample in path
    ]
    tolerance = 1.0
    return sum(
        1
        for index in range(len(projections) - 1)
        if projections[index + 1] < projections[index] - tolerance
    )


def _average(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def _percentile(ordered_values: Sequence[float], percentile: float) -> float:
    if len(ordered_values) == 1:
        return ordered_values[0]

    # Linear interpolation keeps percentile output stable when seed-sweep sizes
    # change, which matters for comparing quality reports over time.
    position = percentile * (len(ordered_values) - 1)
    lower_index = math.floor(position)
    upper_index = math.ceil(position)
    if lower_index == upper_index:
        return ordered_values[lower_index]

    lower_value = ordered_values[lower_index]
    upper_value = ordered_values[upper_index]
    return lower_value + (upper_value - lower_value) * (position - lower_index)


def _distance(first: Point, second: Point) -> float:
    return math.hypot(second[0] - first[0], second[1] - first[1])
