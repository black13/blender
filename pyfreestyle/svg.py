"""SVG export for chained feature lines."""

from __future__ import annotations

from html import escape

from .camera import Camera
from .chaining import Chain
from .mesh import Mesh


def chains_to_svg(
    mesh: Mesh,
    camera: Camera,
    chains: list[Chain],
    *,
    stroke_width: float = 2.0,
    stroke: str = "#000000",
) -> str:
    polylines: list[str] = []
    for chain in chains:
        projected_points = []
        for vertex_index in chain.vertex_indices:
            x, y = camera.project_point(mesh.vertices[vertex_index])
            projected_points.append(f"{x:.3f},{y:.3f}")
        kinds = ",".join(sorted(chain.kinds))
        polylines.append(
            '  <polyline fill="none" stroke="{stroke}" stroke-width="{width}" '
            'stroke-linecap="round" stroke-linejoin="round" data-kinds="{kinds}" '
            'points="{points}" />'.format(
                stroke=escape(stroke),
                width=stroke_width,
                kinds=escape(kinds),
                points=" ".join(projected_points),
            )
        )

    body = "\n".join(polylines)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{camera.image_width}" height="{camera.image_height}" '
        f'viewBox="0 0 {camera.image_width} {camera.image_height}">\n'
        f"{body}\n"
        f"</svg>\n"
    )
