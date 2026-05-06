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

# ── Light source ──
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

    # Hatch direction in the plane of the facet
    edge_ab = sub(p1, p0)
    hatch_3d = normalize(cross(wface.normal, edge_ab))

    # Slice the triangle with parallel planes
    dots_3d = [dot(p, hatch_3d) for p in (p0, p1, p2)]
    d_min, d_max = min(dots_3d), max(dots_3d)
    if d_max - d_min < 1e-6:
        continue

    step = (d_max - d_min) / n_lines
    for i in range(n_lines + 1):
        d = d_min + i * step
        plane_pt = (d * hatch_3d[0], d * hatch_3d[1], d * hatch_3d[2])

        intersections = []
        for (pv, qv) in [(p0, p1), (p1, p2), (p2, p0)]:
            edge_vec = sub(qv, pv)
            denom_v = dot(hatch_3d, edge_vec)
            if abs(denom_v) < 1e-10:
                continue
            t = dot(hatch_3d, sub(plane_pt, pv)) / denom_v
            if -0.001 <= t <= 1.001:
                t = max(0.0, min(1.0, t))
                pt_3d = (pv[0] + t * edge_vec[0], pv[1] + t * edge_vec[1], pv[2] + t * edge_vec[2])
                intersections.append(pt_3d)

        if len(intersections) >= 2:
            try:
                sx0, sy0 = camera.project_point(intersections[0])
                sx1, sy1 = camera.project_point(intersections[1])
            except ValueError:
                continue
            gray = 0.15 + 0.25 * shade
            s = style.Stroke(nature="hatch")
            s.vertices.append(style.StrokeVertex(point=(sx0, sy0), thickness=line_thickness, color=(gray, gray, gray)))
            s.vertices.append(style.StrokeVertex(point=(sx1, sy1), thickness=line_thickness, color=(gray, gray, gray)))

            # Apply pencil texture: grain, wobble, pressure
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
