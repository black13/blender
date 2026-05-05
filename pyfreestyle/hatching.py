"""Face hatching — engraving-style line patterns inside mesh facets.

Generates parallel hatch lines within each face, varying density by
the angle between the face normal and a virtual light direction.
Faces pointing toward the light get sparse lines (bright); faces
angled away get dense lines (dark).  Back-facing faces are skipped.

Works directly on the winged-edge data structure — no Mesh conversion.
"""

from __future__ import annotations

from .camera import Camera
from .geom import Vec2, Vec3, cross, dot, length, normalize, sub
from .mesh import Mesh
from .style import Stroke, StrokeVertex
from .winged_edge import WingedEdge


def _intersect_plane_edge(
    plane_point: Vec3,
    plane_normal: Vec3,
    v0: Vec3,
    v1: Vec3,
) -> Vec3 | None:
    """Intersect a plane with an edge segment. Returns the 3D point or None."""
    edge = sub(v1, v0)
    denom = dot(plane_normal, edge)
    if abs(denom) < 1e-10:
        return None
    t = dot(plane_normal, sub(plane_point, v0)) / denom
    if 0.0 - 1e-9 <= t <= 1.0 + 1e-9:
        t = max(0.0, min(1.0, t))
        return (v0[0] + t * edge[0], v0[1] + t * edge[1], v0[2] + t * edge[2])
    return None


def hatch_faces(
    winged_edge: WingedEdge,
    camera: Camera,
    *,
    light_direction: Vec3 | None = None,
    hatch_angle_degrees: float = 45.0,
    min_spacing: float = 2.0,
    max_spacing: float = 12.0,
) -> list[Stroke]:
    """Generate engraved hatch lines on each face of a winged-edge mesh.

    Args:
        winged_edge: The winged-edge mesh to hatch.
        camera: View camera (for front/back testing and projection).
        light_direction: Direction of the virtual light source.
            Defaults to the camera forward direction.
        hatch_angle_degrees: Angle of hatch lines relative to horizontal
            in 3D space (around the light axis).
        min_spacing: Closest line spacing (darkest shading), in world units.
        max_spacing: Widest line spacing (lightest shading), in world units.

    Returns:
        A list of Strokes, one per hatch line segment.
        Each stroke's vertex colors encode the shade level.
    """
    import math

    shape = winged_edge.shape

    # Default light direction: same as camera forward
    if light_direction is None:
        light_dir = normalize((
            camera.target[0] - camera.position[0],
            camera.target[1] - camera.position[1],
            camera.target[2] - camera.position[2],
        ))
    else:
        light_dir = normalize(light_direction)

    # Hatch direction: perpendicular to light dir, rotated by the given angle
    ref = (0.0, 1.0, 0.0) if abs(light_dir[1]) < 0.9 else (1.0, 0.0, 0.0)
    right = normalize(cross(light_dir, ref))
    up_local = normalize(cross(right, light_dir))

    angle_rad = math.radians(hatch_angle_degrees)
    hatch_dir = (
        math.cos(angle_rad) * right[0] + math.sin(angle_rad) * up_local[0],
        math.cos(angle_rad) * right[1] + math.sin(angle_rad) * up_local[1],
        math.cos(angle_rad) * right[2] + math.sin(angle_rad) * up_local[2],
    )

    strokes: list[Stroke] = []

    for wface in shape.faces:
        if wface.vertex_count < 3:
            continue

        # Get face vertices in 3D from WShape
        verts_3d = [shape.vertices[vi].position for vi in wface.vertex_ids]

        # Check front-facing using WFace normal and center
        if not camera.is_front_facing(wface.center, wface.normal):
            continue

        # Shade level: 0 = fully lit (sparse), 1 = unlit from light direction
        n_dot_l = dot(wface.normal, light_dir)
        shade = max(0.0, 1.0 - n_dot_l)

        if shade < 0.05:
            continue

        spacing = max_spacing - shade * (max_spacing - min_spacing)

        # Generate slicing planes
        dots_on_hatch = [dot(v, hatch_dir) for v in verts_3d]
        d_min, d_max = min(dots_on_hatch), max(dots_on_hatch)
        if d_max - d_min < 1e-6:
            continue

        n_lines = max(1, int((d_max - d_min) / spacing) + 1)
        step = (d_max - d_min) / n_lines

        for i in range(n_lines + 1):
            d = d_min + i * step
            plane_point = (d * hatch_dir[0], d * hatch_dir[1], d * hatch_dir[2])
            intersections: list[Vec3] = []
            for j in range(len(verts_3d)):
                v0 = verts_3d[j]
                v1 = verts_3d[(j + 1) % len(verts_3d)]
                pt = _intersect_plane_edge(plane_point, hatch_dir, v0, v1)
                if pt is not None:
                    if not intersections or length(sub(pt, intersections[-1])) > 1e-6:
                        intersections.append(pt)

            if len(intersections) >= 2:
                p0, p1 = intersections[0], intersections[1]
                try:
                    sx0, sy0 = camera.project_point(p0)
                    sx1, sy1 = camera.project_point(p1)
                except ValueError:
                    continue

                shade_color = 0.1 + 0.5 * shade
                stroke = Stroke()
                stroke.vertices.append(StrokeVertex(
                    point=(sx0, sy0),
                    color=(shade_color, shade_color, shade_color),
                    thickness=0.3 + 0.4 * shade,
                ))
                stroke.vertices.append(StrokeVertex(
                    point=(sx1, sy1),
                    color=(shade_color, shade_color, shade_color),
                    thickness=0.3 + 0.4 * shade,
                ))
                strokes.append(stroke)

    return strokes
