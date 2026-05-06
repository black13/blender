"""
Draw the icosahedron — all 30 edges visible, no filtering.

The icosahedron is the base of the icosphere.  12 vertices positioned
with the golden ratio φ, forming 20 equilateral triangles and 30 edges.
This example draws every edge as a bold black line on A4 paper.

Run:  python examples/icosahedron_wire.py
"""

import os as _os
import sys as _sys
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
    style,
    strokes_to_layered_pdf,
)

mesh = icosphere(subdivisions=0)
we = build_winged_edge(mesh)
camera = default_camera()

strokes = []
for wedge in we.shape.edges:
    va = we.shape.vertex(wedge.vertex_a)
    vb = we.shape.vertex(wedge.vertex_b)
    try:
        x0, y0 = camera.project_point(va.position)
        x1, y1 = camera.project_point(vb.position)
    except ValueError:
        continue

    s = style.Stroke(nature="edge")
    s.vertices.append(
        style.StrokeVertex(point=(x0, y0), thickness=0.4, color=(0, 0, 0))
    )
    s.vertices.append(
        style.StrokeVertex(point=(x1, y1), thickness=0.4, color=(0, 0, 0))
    )
    strokes.append(s)

output_dir = _os.path.join(_project_root, "output")
_os.makedirs(output_dir, exist_ok=True)
ts = _datetime.now().strftime("%Y%m%d_%H%M%S")
path = _os.path.join(output_dir, f"icosahedron_{ts}.pdf")

strokes_to_layered_pdf(path, strokes, camera)

print(f"{len(mesh.vertices)} vertices, {len(mesh.faces)} triangles, {len(strokes)} edges — all visible")
print(f"Wrote {path}")
