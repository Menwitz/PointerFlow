from __future__ import annotations

from pathlib import Path
from typing import Sequence

from motion import Bounds, PathSample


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

    min_x, min_y, max_x, max_y = bounds
    screen_width = max(max_x - min_x, 1)
    screen_height = max(max_y - min_y, 1)
    padding = 32
    plot_width = width - padding * 2
    plot_height = height - padding * 2

    def project(sample: PathSample) -> tuple[float, float]:
        # SVG coordinates grow downward, matching macOS screen coordinates.
        x = padding + ((sample.x - min_x) / screen_width) * plot_width
        y = padding + ((sample.y - min_y) / screen_height) * plot_height
        return (x, y)

    points = [project(sample) for sample in path]
    point_text = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    start_x, start_y = points[0]
    end_x, end_y = points[-1]
    marker_points = _sample_markers(points)

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <rect width="100%" height="100%" fill="#f7f7f2"/>
  <rect x="{padding}" y="{padding}" width="{plot_width}" height="{plot_height}" fill="#ffffff" stroke="#2f3437" stroke-width="1"/>
  <polyline points="{point_text}" fill="none" stroke="#315c9b" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
  {marker_points}
  <circle cx="{start_x:.2f}" cy="{start_y:.2f}" r="6" fill="#1f8a5b"/>
  <circle cx="{end_x:.2f}" cy="{end_y:.2f}" r="6" fill="#c23b3b"/>
  <text x="{padding}" y="{height - 10}" fill="#2f3437" font-family="Menlo, monospace" font-size="12">samples={len(path)} duration={sum(sample.delay for sample in path):.3f}s</text>
</svg>
"""
    output.write_text(svg, encoding="utf-8")
    return output


def _sample_markers(points: Sequence[tuple[float, float]]) -> str:
    if len(points) <= 2:
        return ""

    interval = max(len(points) // 14, 1)
    markers = []
    for index, (x, y) in enumerate(points[1:-1], start=1):
        if index % interval == 0:
            markers.append(
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.2" fill="#6f7f8f"/>'
            )
    return "\n  ".join(markers)
