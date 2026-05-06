"""
Icosahedron — edge lines + per-facet engraving.

Each visible triangular facet gets internal hatch lines.  Line direction
is perpendicular to one edge, projected into the facet plane.  Line
density varies with dot(facet_normal, camera_direction) — facets
facing the camera get sparse lines (bright), facets angled away get
dense lines (dark).

The visible wireframe edges are drawn on top.

Run:  python examples/icosahedron_engraved.py
"""

import os as _os
import sys as _sys
import math
from datetime import datetime as _datetime

_self_dir = _os.path.dirname(_os.path.abspath(__file__))
_project_root = _os.path.dirname(_self_dir)
for _p in (_project_root, _os.getcwd()):
    if _p not in _sys.path:
        _sys.path.insert(0, _p)

from pyfreestyle import (
    icosphere,
    default_camera,
    build_winged_edge,
    compute_initial_view_edges,
    compute_edges_visibility,
    style,
    strokes_to_layered_pdf,
)
from pyfreestyle.geom import Vec3, dot, cross, normalize, sub, add, mul, length
from pyfreestyle.grid import Grid, Triangle

# ── Scene ──
mesh = icosphere(subdivisions=0)
we = build_winged_edge(mesh)
camera = default_camera()
shape = we.shape

# ── Facet line pattern ──
# "parallel":  lines parallel to one edge, offset across facet
# "inset":     concentric smaller triangles — follows the shape
# "cross":     three-family cross-hatch (one set per edge)
# "edge_dist": density increases near edges, sparse in center
line_mode: str = "parallel"
# Direction FROM surface point TOWARD the light.
# Default: light at camera position → "lit from camera" shading.
# Try: (5, 3, 2) for upper-right, (-5, 0, 0) for side-lit, (0, 5, 0) for top-lit.
light_pos: tuple[float, float, float] = camera.position
light_dir = normalize(sub(light_pos, (0.0, 0.0, 0.0)))

# ── Build triangle grid for ray-cast shadow testing ──
# All icosahedron faces are already triangles — one Triangle per face
triangles: list[Triangle] = []
face_tri_map: dict[int, list[int]] = {}
for wface in shape.faces:
    vids = wface.vertex_ids
    p0 = shape.vertices[vids[0]].position
    p1 = shape.vertices[vids[1]].position
    p2 = shape.vertices[vids[2]].position
    tri = Triangle(p0, p1, p2, wface.normal)
    tri_idx = len(triangles)
    triangles.append(tri)
    face_tri_map[wface.id] = [tri_idx]
grid = Grid(triangles)

strokes = []

# ── 1. Visible edge lines (QI-filtered wireframe) ──
vm = compute_initial_view_edges(we, camera, crease_angle_degrees=30.0)
vm = compute_edges_visibility(vm, we)
sm = style.StyleModule(name="edges")
sm.select(style.QuantitativeInvisibilityUP1D(0))
sm.shade(style.ConstantThicknessShader(0.3))
sm.shade(style.ConstantColorShader(0, 0, 0))
edge_count = sum(1 for ve in vm.view_edges if ve.qi == 0)
strokes.extend(sm.execute(vm))

# ── 2. Per-facet engraved lines ──
facet_line_count = 0
pencil = style.PencilShader(jitter_amplitude=0.5, grain_scale=0.25, pressure_vary=0.12, density=3.0)


def _slice_triangle(p0: Vec3, p1: Vec3, p2: Vec3, direction: Vec3, n: int) -> list[tuple[Vec3, Vec3]]:
    """Slice a triangle with n+1 parallel planes along the given direction."""
    dots = [dot(p, direction) for p in (p0, p1, p2)]
    d_min, d_max = min(dots), max(dots)
    if d_max - d_min < 1e-6:
        return []
    step = (d_max - d_min) / n
    segs: list[tuple[Vec3, Vec3]] = []
    for i in range(n + 1):
        d = d_min + i * step
        plane_pt = (d * direction[0], d * direction[1], d * direction[2])
        pts = []
        for (pv, qv) in [(p0, p1), (p1, p2), (p2, p0)]:
            ev = sub(qv, pv)
            den = dot(direction, ev)
            if abs(den) < 1e-10:
                continue
            t = dot(direction, sub(plane_pt, pv)) / den
            if -0.001 <= t <= 1.001:
                t = max(0.0, min(1.0, t))
                pts.append((pv[0] + t * ev[0], pv[1] + t * ev[1], pv[2] + t * ev[2]))
        if len(pts) >= 2:
            segs.append((pts[0], pts[-1]))
    return segs


def _edge_at_ratio(p0: Vec3, p1: Vec3, p2: Vec3, r: float) -> tuple[Vec3, Vec3, Vec3]:
    """Return the inset triangle at fraction r (0=boundary, 1=center)."""
    # Lerp each vertex toward the center
    center = (
        (p0[0] + p1[0] + p2[0]) / 3.0,
        (p0[1] + p1[1] + p2[1]) / 3.0,
        (p0[2] + p1[2] + p2[2]) / 3.0,
    )
    q0 = (p0[0] + r * (center[0] - p0[0]), p0[1] + r * (center[1] - p0[1]), p0[2] + r * (center[2] - p0[2]))
    q1 = (p1[0] + r * (center[0] - p1[0]), p1[1] + r * (center[1] - p1[1]), p1[2] + r * (center[2] - p1[2]))
    q2 = (p2[0] + r * (center[0] - p2[0]), p2[1] + r * (center[1] - p2[1]), p2[2] + r * (center[2] - p2[2]))
    return (q0, q1, q2)


def _add_parallel_lines(segs, p0, p1, p2, normal, n_lines):
    """Lines parallel to the edge p0→p1."""
    direction = normalize(cross(normal, sub(p1, p0)))
    segs.extend(_slice_triangle(p0, p1, p2, direction, n_lines))


def _add_inset_lines(segs, p0, p1, p2, normal, n_lines):
    """Concentric smaller triangles — like topographic contours."""
    for i in range(1, n_lines + 1):
        r = i / (n_lines + 1)
        q0, q1, q2 = _edge_at_ratio(p0, p1, p2, r)
        segs.append((q0, q1))
        segs.append((q1, q2))
        segs.append((q2, q0))


def _add_cross_lines(segs, p0, p1, p2, normal, n_lines):
    """Three-family cross-hatch — one set parallel to each edge."""
    n_each = max(1, n_lines // 3)
    for (ea, eb) in [(p0, p1), (p1, p2), (p2, p0)]:
        direction = normalize(cross(normal, sub(eb, ea)))
        segs.extend(_slice_triangle(p0, p1, p2, direction, n_each))


def _add_edge_distance_lines(segs, p0, p1, p2, normal, n_lines):
    """Lines densest near edges — like rounded shading toward center."""
    import math as _m
    center = (
        (p0[0] + p1[0] + p2[0]) / 3.0,
        (p0[1] + p1[1] + p2[1]) / 3.0,
        (p0[2] + p1[2] + p2[2]) / 3.0,
    )
    # Direction: perpendicular to first edge
    direction = normalize(cross(normal, sub(p1, p0)))
    dots = [dot(p, direction) for p in (p0, p1, p2)]
    d_min, d_max = min(dots), max(dots)
    if d_max - d_min < 1e-6:
        return
    # Distance from each d-plane to nearest edge vertex — lines cluster near edges
    for i in range(n_lines + 1):
        t = i / n_lines
        # Non-linear spacing: more lines near 0 and 1 (edges), fewer in middle
        t_warped = 0.5 + 0.5 * _m.sin((t - 0.5) * _m.pi)  # sigmoid-like compression toward edges
        d = d_min + t_warped * (d_max - d_min)
        plane_pt = (d * direction[0], d * direction[1], d * direction[2])
        pts = []
        for (pv, qv) in [(p0, p1), (p1, p2), (p2, p0)]:
            ev = sub(qv, pv)
            den = dot(direction, ev)
            if abs(den) < 1e-10:
                continue
            t2 = dot(direction, sub(plane_pt, pv)) / den
            if -0.001 <= t2 <= 1.001:
                t2 = max(0.0, min(1.0, t2))
                pts.append((pv[0] + t2 * ev[0], pv[1] + t2 * ev[1], pv[2] + t2 * ev[2]))
        if len(pts) >= 2:
            segs.append((pts[0], pts[-1]))


for wface in shape.faces:
    if not camera.is_front_facing(wface.center, wface.normal):
        continue

    # Facet shade: closer to light = brighter = fewer/thinner lines
    n_dot_l = max(0.0, dot(wface.normal, light_dir))
    shade = 1.0 - n_dot_l
    shade = max(0.08, shade)  # minimum shade — every visible facet gets lines

    # Shadow check: cast ray from facet center toward light
    origin = add(wface.center, mul(wface.normal, 1e-4))
    ray_dir = sub(light_pos, wface.center)
    ray_len = length(ray_dir)
    if ray_len > 1e-10:
        exclude = set(face_tri_map.get(wface.id, []))
        hits = grid.ray_cast(origin, ray_dir, ray_len)
        qi = sum(1 for t, ti in hits if ti not in exclude)
        if qi > 0:
            shade = min(1.0, shade + 0.4)  # shadow darkening

    n_lines = max(2, int(3 + shade * 8))
    line_thickness = 0.02 + (1.0 - shade) * 0.12  # thin near light, thick in shadow

    vids = wface.vertex_ids
    p0 = shape.vertices[vids[0]].position
    p1 = shape.vertices[vids[1]].position
    p2 = shape.vertices[vids[2]].position

    # Generate 2D line segments for this facet based on the selected mode
    segments: list[tuple[Vec3, Vec3]] = []

    if line_mode == "parallel":
        _add_parallel_lines(segments, p0, p1, p2, wface.normal, n_lines)

    elif line_mode == "inset":
        _add_inset_lines(segments, p0, p1, p2, wface.normal, n_lines)

    elif line_mode == "cross":
        _add_cross_lines(segments, p0, p1, p2, wface.normal, n_lines)

    elif line_mode == "edge_dist":
        _add_edge_distance_lines(segments, p0, p1, p2, wface.normal, n_lines)

    for a3, b3 in segments:
        try:
            sx0, sy0 = camera.project_point(a3)
            sx1, sy1 = camera.project_point(b3)
        except ValueError:
            continue
        gray = 0.15 + 0.25 * shade
        s = style.Stroke(nature="hatch")
        s.vertices.append(style.StrokeVertex(point=(sx0, sy0), thickness=line_thickness, color=(gray, gray, gray)))
        s.vertices.append(style.StrokeVertex(point=(sx1, sy1), thickness=line_thickness, color=(gray, gray, gray)))
        pencil.shade(s)
        strokes.append(s)
        facet_line_count += 1

# ── Output ──
output_dir = _os.path.join(_project_root, "output")
_os.makedirs(output_dir, exist_ok=True)
ts = _datetime.now().strftime("%Y%m%d_%H%M%S")
path = _os.path.join(output_dir, f"icosahedron_engraved_{ts}.pdf")
strokes_to_layered_pdf(path, strokes, camera)

print(f"{edge_count} edges + {facet_line_count} facet lines")
print(f"Light from {light_pos}  ·  thickness {0.02:.2f}mm→{0.02+0.12:.2f}mm")
print(f"Wrote {path}")
