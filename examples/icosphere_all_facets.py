"""
Icosphere — all facets visible wireframe example.

Shows the full pipeline from shape → mesh → view → render.
No filtering, no occlusion — every triangle edge drawn.

Run:  python examples/icosphere_all_facets.py
      python -m examples.icosphere_all_facets
"""

import os as _os, sys as _sys
from datetime import datetime as _datetime

# Ensure pyfreestyle is importable regardless of working directory.
# Works from VS Code, terminal, or `python -m`.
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

# 1. Build the icosahedron sphere
#    subdivisions: 0=20 faces, 1=80, 2=320, 3=1280
mesh = icosphere(subdivisions=2)
print(f"Mesh: {len(mesh.vertices)} vertices, {len(mesh.faces)} triangles")

# 2. Build winged-edge topology (half-edge graph)
#    Every edge knows its two vertices and adjacent faces.
winged = build_winged_edge(mesh)
shape = winged.shape
print(f"Winged-edge: {len(shape.vertices)} WVertices, "
      f"{len(shape.edges)} WEdges, {len(shape.faces)} WFace")

# 3. Camera — A4 paper, perspective projection
#    Position (3.5, 2.5, 4.0) looking at origin.
camera = default_camera()
print(f"Camera: {camera.image_width}×{camera.image_height}px "
      f"on {camera.paper_width_mm}×{camera.paper_height_mm}mm paper")

# 4. Project every edge endpoint to the image plane.
#    Skip edges behind the camera (ValueError).
strokes = []
behind = 0
for wedge in shape.edges:
    va = shape.vertex(wedge.vertex_a)
    vb = shape.vertex(wedge.vertex_b)
    try:
        x0, y0 = camera.project_point(va.position)
        x1, y1 = camera.project_point(vb.position)
    except ValueError:
        behind += 1
        continue

    s = style.Stroke(nature="edge")
    s.vertices.append(
        style.StrokeVertex(
            point=(x0, y0),
            thickness=0.05,          # 0.05mm line width
            color=(0.6, 0.6, 0.65),  # light blue-gray
        )
    )
    s.vertices.append(
        style.StrokeVertex(
            point=(x1, y1),
            thickness=0.05,
            color=(0.6, 0.6, 0.65),
        )
    )
    strokes.append(s)

print(f"Edges rendered: {len(strokes)}, edges behind camera: {behind}")

# 5. Write PDF — timestamped filename in output/
output_dir = _os.path.join(_project_root, "output")
_os.makedirs(output_dir, exist_ok=True)
ts = _datetime.now().strftime("%Y%m%d_%H%M%S")
path = _os.path.join(output_dir, f"icosphere_all_facets_{ts}.pdf")
strokes_to_layered_pdf(path, strokes, camera)
print(f"Wrote {path}")
