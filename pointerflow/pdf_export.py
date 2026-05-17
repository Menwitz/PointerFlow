from __future__ import annotations

from pathlib import Path
from typing import Mapping, Sequence

from pointerflow.motion import Bounds, PathSample


BRAND_INK = "#18222f"
BRAND_BLUEPRINT = "#315c9b"
BRAND_START = "#1f8a5b"
BRAND_END = "#c75c34"
BRAND_CANVAS = "#f7f4ed"
PROFILE_COLORS = ("#315c9b", "#c75c34", "#1f8a5b", "#7c5c9b", "#8a6d2f")


def render_path_pdf(
    path: Sequence[PathSample],
    bounds: Bounds,
    output_path: str | Path,
    width: int = 960,
    height: int = 600,
) -> Path:
    if not path:
        raise ValueError("cannot render an empty path")

    padding = 32
    plot_width = width - padding * 2
    plot_height = height - padding * 2
    project = _projector(bounds, padding, padding, plot_width, plot_height, height)
    points = [project(sample) for sample in path]
    commands = [
        *_page_background(width, height),
        _text(32, height - 22, "PointerFlow path inspection", 13),
        _rect(32, 32, plot_width, plot_height, stroke=BRAND_INK, fill="#ffffff"),
        _polyline(points, BRAND_BLUEPRINT, width=2.4),
        _filled_circle(points[0][0], points[0][1], 5.0, BRAND_START),
        _filled_circle(points[-1][0], points[-1][1], 5.0, BRAND_END),
    ]
    return _write_pdf(output_path, width, height, "\n".join(commands) + "\n")


def render_profile_comparison_pdf(
    profile_paths: Mapping[str, Sequence[PathSample]],
    bounds: Bounds,
    output_path: str | Path,
    width: int = 960,
    height: int = 640,
) -> Path:
    if not profile_paths:
        raise ValueError("cannot render an empty profile comparison")
    for profile_name, path in profile_paths.items():
        if not path:
            raise ValueError(f"cannot render empty path for profile {profile_name!r}")

    padding = 32
    plot_y = 68
    plot_width = width - padding * 2
    plot_height = height - padding * 2 - 44
    project = _projector(bounds, padding, plot_y, plot_width, plot_height, height)
    commands = [
        *_page_background(width, height),
        _text(32, height - 22, "PointerFlow profile comparison", 13),
        _rect(32, height - plot_y - plot_height, plot_width, plot_height, stroke=BRAND_INK, fill="#ffffff"),
    ]

    for index, (profile_name, path) in enumerate(profile_paths.items()):
        color = PROFILE_COLORS[index % len(PROFILE_COLORS)]
        legend_x = 32 + index * 170
        commands.append(_line(legend_x, height - 48, legend_x + 22, height - 48, color, width=3.0))
        commands.append(_text(legend_x + 28, height - 52, profile_name, 12))
        commands.append(_polyline([project(sample) for sample in path], color, width=2.2))

    first_path = next(iter(profile_paths.values()))
    start_x, start_y = project(first_path[0])
    end_x, end_y = project(first_path[-1])
    commands.append(_filled_circle(start_x, start_y, 5.0, BRAND_START))
    commands.append(_filled_circle(end_x, end_y, 5.0, BRAND_END))
    return _write_pdf(output_path, width, height, "\n".join(commands) + "\n")


def _projector(
    bounds: Bounds,
    padding_x: int,
    padding_y: int,
    plot_width: int,
    plot_height: int,
    page_height: int,
):
    min_x, min_y, max_x, max_y = bounds
    screen_width = max(max_x - min_x, 1)
    screen_height = max(max_y - min_y, 1)

    def project(sample: PathSample) -> tuple[float, float]:
        x = padding_x + ((sample.x - min_x) / screen_width) * plot_width
        svg_y = padding_y + ((sample.y - min_y) / screen_height) * plot_height
        return (x, page_height - svg_y)

    return project


def _page_background(width: int, height: int) -> list[str]:
    return [
        _rect(0, 0, width, height, fill=BRAND_CANVAS),
    ]


def _rect(
    x: float,
    y: float,
    width: float,
    height: float,
    stroke: str | None = None,
    fill: str | None = None,
) -> str:
    commands = []
    if fill is not None:
        commands.append(f"{_rgb(fill)} rg {x:.2f} {y:.2f} {width:.2f} {height:.2f} re f")
    if stroke is not None:
        commands.append(f"{_rgb(stroke)} RG {x:.2f} {y:.2f} {width:.2f} {height:.2f} re S")
    return "\n".join(commands)


def _line(x1: float, y1: float, x2: float, y2: float, color: str, width: float) -> str:
    return f"{_rgb(color)} RG {width:.2f} w {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S"


def _polyline(points: Sequence[tuple[float, float]], color: str, width: float) -> str:
    if len(points) < 2:
        return ""

    first_x, first_y = points[0]
    segments = [f"{_rgb(color)} RG {width:.2f} w {first_x:.2f} {first_y:.2f} m"]
    segments.extend(f"{x:.2f} {y:.2f} l" for x, y in points[1:])
    segments.append("S")
    return "\n".join(segments)


def _filled_circle(x: float, y: float, radius: float, color: str) -> str:
    # Cubic Bezier approximation keeps PDF markers round without dependencies.
    control = radius * 0.5522847498
    return "\n".join(
        [
            f"{_rgb(color)} rg",
            f"{x + radius:.2f} {y:.2f} m",
            f"{x + radius:.2f} {y + control:.2f} {x + control:.2f} {y + radius:.2f} {x:.2f} {y + radius:.2f} c",
            f"{x - control:.2f} {y + radius:.2f} {x - radius:.2f} {y + control:.2f} {x - radius:.2f} {y:.2f} c",
            f"{x - radius:.2f} {y - control:.2f} {x - control:.2f} {y - radius:.2f} {x:.2f} {y - radius:.2f} c",
            f"{x + control:.2f} {y - radius:.2f} {x + radius:.2f} {y - control:.2f} {x + radius:.2f} {y:.2f} c",
            "f",
        ]
    )


def _text(x: float, y: float, text: str, size: int) -> str:
    return f"{_rgb(BRAND_INK)} rg BT /F1 {size} Tf {x:.2f} {y:.2f} Td ({_escape_text(text)}) Tj ET"


def _rgb(hex_color: str) -> str:
    hex_value = hex_color.lstrip("#")
    red = int(hex_value[0:2], 16) / 255
    green = int(hex_value[2:4], 16) / 255
    blue = int(hex_value[4:6], 16) / 255
    return f"{red:.4f} {green:.4f} {blue:.4f}"


def _escape_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _write_pdf(output_path: str | Path, width: int, height: int, content: str) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    content_bytes = content.encode("utf-8")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] "
            "/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ).encode("ascii"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(content_bytes)).encode("ascii") + b" >>\nstream\n"
        + content_bytes
        + b"endstream",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode("ascii"))
        pdf.extend(body)
        pdf.extend(b"\nendobj\n")

    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    output.write_bytes(bytes(pdf))
    return output
