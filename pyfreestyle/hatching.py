"""Face hatching — engraving-style line patterns inside mesh facets.

Generates parallel hatch lines within each face, varying density by
the angle between the face normal and a virtual light direction.
Faces pointing toward the light get sparse lines (bright); faces
angled away get dense lines (dark).  Back-facing faces are skipped.

This is a classic NPR hatching technique used for copperplate engraving
and pen-and-ink style rendering.
"""

from __future__ import annotations

from .camera import Camera
from .geom import Vec2, Vec3, cross, dot, length, normalize, sub
from .mesh import Mesh
from .style import Stroke, StrokeVertex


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
    mesh: Mesh,
    camera: Camera,
    *,
    light_direction: Vec3 | None = None,
    hatch_angle_degrees: float = 45.0,
    min_spacing: float = 2.0,
    max_spacing: float = 12.0,
) -> list[Stroke]:
    """Generate engraved hatch lines on each face.

    Args:
        mesh: The mesh to hatch.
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
    # Build a basis: up vector perpendicular to light_dir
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

    for face_idx, face in enumerate(mesh.faces):
        if len(face) < 3:
            continue

        # Get face vertices in 3D
        verts_3d = [mesh.vertices[vi] for vi in face]

        # Check front-facing
        center = (
            sum(v[0] for v in verts_3d) / len(verts_3d),
            sum(v[1] for v in verts_3d) / len(verts_3d),
            sum(v[2] for v in verts_3d) / len(verts_3d),
        )
        normal = mesh.face_normals[face_idx]

        if not camera.is_front_facing(center, normal):
            continue

        # Shade level: 0 = fully lit (sparse), 1 = unlit from this direction
        n_dot_l = dot(normal, light_dir)
        shade = max(0.0, 1.0 - n_dot_l)  # 0→bright, 1→dark

        # Skip faces almost perfectly lit
        if shade < 0.05:
            continue

        # Spacing: interpolate between max (bright) and min (dark)
        spacing = max_spacing - shade * (max_spacing - min_spacing)

        # Generate slicing planes perpendicular to the hatch direction
        # Plane normal is the hatch direction
        # Compute the range of face vertices projected onto the hatch direction
        dots_on_hatch = [dot(v, hatch_dir) for v in verts_3d]
        d_min, d_max = min(dots_on_hatch), max(dots_on_hatch)

        if d_max - d_min < 1e-6:
            continue

        # Generate planes from d_min to d_max
        n_lines = max(1, int((d_max - d_min) / spacing) + 1)
        step = (d_max - d_min) / n_lines

        for i in range(n_lines + 1):
            d = d_min + i * step
            # Plane point: any point on the plane with dot(point, hatch_dir) = d
            plane_point = (
                d * hatch_dir[0],
                d * hatch_dir[1],
                d * hatch_dir[2],
            )

            # Intersect the plane with all edges of the face
            intersections: list[Vec3] = []
            for j in range(len(verts_3d)):
                v0 = verts_3d[j]
                v1 = verts_3d[(j + 1) % len(verts_3d)]
                pt = _intersect_plane_edge(plane_point, hatch_dir, v0, v1)
                if pt is not None:
                    # Avoid duplicate at vertices
                    if not intersections or length(sub(pt, intersections[-1])) > 1e-6:
                        intersections.append(pt)

            if len(intersections) >= 2:
                # Take first two intersections as the line segment
                p0, p1 = intersections[0], intersections[1]

                # Project to 2D
                try:
                    sx0, sy0 = camera.project_point(p0)
                    sx1, sy1 = camera.project_point(p1)
                except ValueError:
                    continue

                shade_color = 0.1 + 0.5 * shade  # 0.1→0.6 grayscale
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
