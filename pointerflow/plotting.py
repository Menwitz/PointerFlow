from __future__ import annotations

from html import escape
from pathlib import Path
from typing import Mapping, Sequence

from pointerflow.motion import Bounds, PathSample
from pointerflow.motion_quality import analyze_path_quality


BRAND_NAME = "PointerFlow"
BRAND_INK = "#18222f"
BRAND_BLUEPRINT = "#315c9b"
BRAND_START = "#1f8a5b"
BRAND_END = "#c75c34"
BRAND_CANVAS = "#f7f4ed"
BRAND_MARKER = "#6f7f8f"
PROFILE_COLORS = ("#315c9b", "#c75c34", "#1f8a5b", "#7c5c9b", "#8a6d2f")


def render_path_svg(
    path: Sequence[PathSample],
    bounds: Bounds,
    output_path: str | Path,
    width: int = 960,
    height: int = 600,
) -> Path:
    """Render generated cursor samples to an SVG path inspection report."""

    if not path:
        raise ValueError("cannot render an empty path")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    padding = 32
    plot_width = width - padding * 2
    plot_height = height - padding * 2
    project = _projector(bounds, padding, padding, plot_width, plot_height)

    points = [project(sample) for sample in path]
    point_text = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    start_x, start_y = points[0]
    end_x, end_y = points[-1]
    marker_points = _sample_markers(points)
    quality_summary = _quality_summary(path)

    # These SVG tokens mirror BRANDING.md so generated reports remain visually
    # consistent with the project's public-facing documentation.
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <rect width="100%" height="100%" fill="{BRAND_CANVAS}"/>
  <text x="{padding}" y="22" fill="{BRAND_INK}" font-family="Menlo, monospace" font-size="13">{BRAND_NAME} path inspection</text>
  <rect x="{padding}" y="{padding}" width="{plot_width}" height="{plot_height}" fill="#ffffff" stroke="{BRAND_INK}" stroke-width="1"/>
  <polyline points="{point_text}" fill="none" stroke="{BRAND_BLUEPRINT}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
  {marker_points}
  <circle cx="{start_x:.2f}" cy="{start_y:.2f}" r="6" fill="{BRAND_START}"/>
  <circle cx="{end_x:.2f}" cy="{end_y:.2f}" r="6" fill="{BRAND_END}"/>
  <text x="{padding}" y="{height - 10}" fill="{BRAND_INK}" font-family="Menlo, monospace" font-size="12">{quality_summary}</text>
</svg>
"""
    output.write_text(svg, encoding="utf-8")
    return output


def render_profile_comparison_svg(
    profile_paths: Mapping[str, Sequence[PathSample]],
    bounds: Bounds,
    output_path: str | Path,
    width: int = 960,
    height: int = 640,
) -> Path:
    """Render multiple profile paths in one SVG comparison report."""

    if not profile_paths:
        raise ValueError("cannot render an empty profile comparison")
    for profile_name, path in profile_paths.items():
        if not path:
            raise ValueError(f"cannot render empty path for profile {profile_name!r}")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    padding = 32
    plot_y = 68
    plot_width = width - padding * 2
    plot_height = height - padding * 2 - 44
    project = _projector(bounds, padding, plot_y, plot_width, plot_height)
    polylines = []
    legend_items = []

    for index, (profile_name, path) in enumerate(profile_paths.items()):
        color = PROFILE_COLORS[index % len(PROFILE_COLORS)]
        points = [project(sample) for sample in path]
        point_text = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
        legend_x = padding + index * 170
        legend_items.append(
            f'<line x1="{legend_x}" y1="48" x2="{legend_x + 22}" y2="48" '
            f'stroke="{color}" stroke-width="3"/>'
            f'<text x="{legend_x + 28}" y="52" fill="{BRAND_INK}" '
            f'font-family="Menlo, monospace" font-size="12">{escape(profile_name)}</text>'
        )
        polylines.append(
            f'<polyline points="{point_text}" fill="none" stroke="{color}" '
            'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" '
            f'opacity="{0.88 if index == 0 else 0.72}"/>'
        )

    first_path = next(iter(profile_paths.values()))
    start_x, start_y = project(first_path[0])
    end_x, end_y = project(first_path[-1])
    profile_list = ", ".join(profile_paths)

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <rect width="100%" height="100%" fill="{BRAND_CANVAS}"/>
  <text x="{padding}" y="22" fill="{BRAND_INK}" font-family="Menlo, monospace" font-size="13">{BRAND_NAME} profile comparison</text>
  {" ".join(legend_items)}
  <rect x="{padding}" y="{plot_y}" width="{plot_width}" height="{plot_height}" fill="#ffffff" stroke="{BRAND_INK}" stroke-width="1"/>
  {" ".join(polylines)}
  <circle cx="{start_x:.2f}" cy="{start_y:.2f}" r="6" fill="{BRAND_START}"/>
  <circle cx="{end_x:.2f}" cy="{end_y:.2f}" r="6" fill="{BRAND_END}"/>
  <text x="{padding}" y="{height - 10}" fill="{BRAND_INK}" font-family="Menlo, monospace" font-size="12">profiles={escape(profile_list)}</text>
</svg>
"""
    output.write_text(svg, encoding="utf-8")
    return output


def _projector(
    bounds: Bounds,
    padding_x: int,
    padding_y: int,
    plot_width: int,
    plot_height: int,
):
    min_x, min_y, max_x, max_y = bounds
    screen_width = max(max_x - min_x, 1)
    screen_height = max(max_y - min_y, 1)

    def project(sample: PathSample) -> tuple[float, float]:
        # SVG coordinates grow downward, matching macOS screen coordinates.
        x = padding_x + ((sample.x - min_x) / screen_width) * plot_width
        y = padding_y + ((sample.y - min_y) / screen_height) * plot_height
        return (x, y)

    return project


def _sample_markers(points: Sequence[tuple[float, float]]) -> str:
    if len(points) <= 2:
        return ""

    interval = max(len(points) // 14, 1)
    markers = []
    for index, (x, y) in enumerate(points[1:-1], start=1):
        if index % interval == 0:
            markers.append(
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.2" fill="{BRAND_MARKER}"/>'
            )
    return "\n  ".join(markers)


def _quality_summary(path: Sequence[PathSample]) -> str:
    if len(path) < 2:
        return f"samples={len(path)} duration={sum(sample.delay for sample in path):.3f}s"

    quality = analyze_path_quality(
        path,
        expected_start=(path[0].x, path[0].y),
        expected_end=(path[-1].x, path[-1].y),
    )
    return (
        f"samples={len(path)} duration={quality.duration:.3f}s "
        f"sample_rate={quality.sample_rate:.1f}/s "
        f"max_step={quality.max_step_distance:.1f}px "
        f"backward_steps={quality.backward_steps} "
        f"start_speed_ratio={quality.initial_speed_ratio:.2f} "
        f"landing_speed_ratio={quality.final_speed_ratio:.2f}"
    )
