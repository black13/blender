"""Face hatching — engraving-style line patterns inside mesh facets.

Generates parallel hatch lines within each face, varying density by
the angle between the face normal and a virtual light direction.
Faces pointing toward the light get sparse lines (bright); faces
angled away get dense lines (dark).  Back-facing faces are skipped.

Works directly on the winged-edge data structure — no Mesh conversion.
"""

from __future__ import annotations

import math as _math
from dataclasses import dataclass

from .camera import Camera
from .geom import Vec2, Vec3, cross, dot, length, normalize, sub
from .mesh import Mesh
from .style import Stroke, StrokeVertex
from .winged_edge import WingedEdge


# ---------------------------------------------------------------------------
# Icosahedron face normals — 20 uniformly distributed reference directions
# for normal-direction bucket quantization.
# ---------------------------------------------------------------------------

_PHI = (1.0 + _math.sqrt(5.0)) / 2.0

_ICO_VERTS: tuple[Vec3, ...] = tuple(
    normalize(v) for v in (
        (-1,  _PHI, 0), ( 1,  _PHI, 0), (-1, -_PHI, 0), ( 1, -_PHI, 0),
        (0, -1,  _PHI), (0,  1,  _PHI), (0, -1, -_PHI), (0,  1, -_PHI),
        ( _PHI, 0, -1), ( _PHI, 0,  1), (-_PHI, 0, -1), (-_PHI, 0,  1),
    )
)

_ICO_FACES: tuple[tuple[int, int, int], ...] = (
    (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
    (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
    (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
    (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
)

_ICO_FACE_NORMALS: tuple[Vec3, ...] = tuple(
    normalize(cross(
        sub(_ICO_VERTS[b], _ICO_VERTS[a]),
        sub(_ICO_VERTS[c], _ICO_VERTS[a]),
    ))
    for a, b, c in _ICO_FACES
)


@dataclass(frozen=True)
class FacetGroup:
    """A set of faces sharing the same normal-direction bucket.

    face_ids: which wing  ed-edge face_ids belong to this group.
    reference_normal: the icosahedron face normal this bucket centers on.
    shade_level: 0=bright (face faces light), 1=dark (face faces away).
    """
    face_ids: tuple[int, ...]
    reference_normal: Vec3
    shade_level: float


def bucket_faces(
    winged_edge: WingedEdge,
    camera: Camera,
    *,
    light_direction: Vec3 | None = None,
) -> list[FacetGroup]:
    """Group front-facing faces into 20 normal-direction buckets.

    Each face is assigned to the icosahedron face normal (out of 20) closest
    to its own face normal.  The shade_level of each group is 1-dot(normal, light).

    Back-facing faces are excluded.  Empty buckets are omitted.
    """
    shape = winged_edge.shape
    if light_direction is None:
        light_dir = normalize(sub(camera.target, camera.position))
    else:
        light_dir = normalize(light_direction)

    # Precompute shade for each reference normal (used as default)
    ref_shade: list[float] = [
        max(0.0, 1.0 - max(0.0, dot(n, light_dir))) for n in _ICO_FACE_NORMALS
    ]

    groups: dict[int, list[int]] = {i: [] for i in range(20)}
    # Track accumulated per-face shade per bucket for averaging
    shade_accum: dict[int, float] = {i: 0.0 for i in range(20)}
    for wface in shape.faces:
        if not camera.is_front_facing(wface.center, wface.normal):
            continue
        best_i = max(range(20), key=lambda i: dot(wface.normal, _ICO_FACE_NORMALS[i]))
        groups[best_i].append(wface.id)
        face_shade = max(0.0, 1.0 - max(0.0, dot(wface.normal, light_dir)))
        shade_accum[best_i] += face_shade

    result: list[FacetGroup] = []
    for i in range(20):
        if groups[i]:
            count = len(groups[i])
            avg_shade = shade_accum[i] / count
            result.append(FacetGroup(
                face_ids=tuple(groups[i]),
                reference_normal=_ICO_FACE_NORMALS[i],
                shade_level=avg_shade,
            ))
    return result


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
    bucketed: list[FacetGroup] | None = None,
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
        bucketed: Optional pre-bucketed face groups from bucket_faces().
            When provided, each bucket gets uniform hatch density based on
            its shade_level.  When None, per-face continuous shading is used.

    Returns:
        A list of Strokes, one per hatch line segment.
        Each stroke's vertex colors encode the shade level.
    """
    shape = winged_edge.shape

    if light_direction is None:
        light_dir = normalize(sub(camera.target, camera.position))
    else:
        light_dir = normalize(light_direction)

    ref = (0.0, 1.0, 0.0) if abs(light_dir[1]) < 0.9 else (1.0, 0.0, 0.0)
    right = normalize(cross(light_dir, ref))
    up_local = normalize(cross(right, light_dir))

    angle_rad = _math.radians(hatch_angle_degrees)
    hatch_dir: Vec3 = (
        _math.cos(angle_rad) * right[0] + _math.sin(angle_rad) * up_local[0],
        _math.cos(angle_rad) * right[1] + _math.sin(angle_rad) * up_local[1],
        _math.cos(angle_rad) * right[2] + _math.sin(angle_rad) * up_local[2],
    )

    strokes: list[Stroke] = []

    if bucketed is not None:
        # ---------------------------------------------------------------
        # Bucketed mode — uniform hatch density per bucket
        # ---------------------------------------------------------------
        face_by_id = {wface.id: wface for wface in shape.faces}

        for group in bucketed:
            shade = group.shade_level
            if shade < 0.05:
                continue
            spacing = max_spacing - shade * (max_spacing - min_spacing)

            for fid in group.face_ids:
                wface = face_by_id[fid]
                verts_3d = [shape.vertices[vi].position for vi in wface.vertex_ids]
                if len(verts_3d) < 3:
                    continue
                strokes.extend(_hatch_one_face(
                    verts_3d, hatch_dir, spacing, shade, camera,
                ))

    else:
        # ---------------------------------------------------------------
        # Per-face continuous shading
        # ---------------------------------------------------------------
        for wface in shape.faces:
            if wface.vertex_count < 3:
                continue
            verts_3d = [shape.vertices[vi].position for vi in wface.vertex_ids]
            if not camera.is_front_facing(wface.center, wface.normal):
                continue
            n_dot_l = dot(wface.normal, light_dir)
            shade = max(0.0, 1.0 - max(0.0, n_dot_l))
            if shade < 0.05:
                continue
            spacing = max_spacing - shade * (max_spacing - min_spacing)
            strokes.extend(_hatch_one_face(
                verts_3d, hatch_dir, spacing, shade, camera,
            ))

    return strokes


def _hatch_one_face(
    verts_3d: list[Vec3],
    hatch_dir: Vec3,
    spacing: float,
    shade: float,
    camera: Camera,
) -> list[Stroke]:
    """Generate hatch lines inside one face polygon."""

    strokes: list[Stroke] = []

    dots_on_hatch = [dot(v, hatch_dir) for v in verts_3d]
    d_min, d_max = min(dots_on_hatch), max(dots_on_hatch)
    d_range = d_max - d_min
    if d_range < 1e-6:
        return strokes

    n_lines = max(1, int(d_range / spacing + 0.5))
    if n_lines < 1:
        return strokes

    # Center the lines in the face interior
    actual_gap = d_range / n_lines
    offset = actual_gap * 0.5

    for i in range(n_lines):
        d = d_min + offset + i * actual_gap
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
