"""
Render the geometry-first baseline for the icosahedron.

This intentionally avoids sketch or crease styling. It shows only:
1. visible facets
2. the silhouette boundary of that visible-facet set

Run:  python examples/icosahedron_ground_truth.py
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
    FaceFillSpec,
    LayerSpec,
    compute_geometry_truth,
    default_camera,
    icosphere,
    shade_faces,
    validate_geometry_truth,
    write_chains_pdf_with_faces,
)

mesh = icosphere(subdivisions=0)
camera = default_camera()
truth = compute_geometry_truth(mesh, camera)
checks = validate_geometry_truth(truth)

# Keep the visible facets legible instead of merging them into one flat mass.
# Subtle per-face shading plus a hairline facet stroke makes the icosahedron
# read as triangles while preserving the silhouette as the dominant line.
visible_faces = set(truth.visible_faces)
face_fills = [
    FaceFillSpec(
        face_ids=fill.face_ids,
        fill=fill.fill,
        stroke="#b8b8b8",
        stroke_width=0.18,
    )
    for fill in shade_faces(
        mesh,
        camera,
        ambient=0.28,
        dark="#d7d7d7",
        light="#fbfbfb",
    )
    if fill.face_ids[0] in visible_faces
]
line_layers = [LayerSpec(chains=truth.silhouette_chains, stroke_width=0.8, stroke="#000000")]

output_dir = _os.path.join(_project_root, "output")
_os.makedirs(output_dir, exist_ok=True)
ts = _datetime.now().strftime("%Y%m%d_%H%M%S")
path = _os.path.join(output_dir, f"icosahedron_ground_truth_{ts}.pdf")

write_chains_pdf_with_faces(path, mesh, camera, face_fills=face_fills, line_layers=line_layers)

print(f"visible facets:         {len(truth.visible_faces)}")
print(f"silhouette edges:       {len(truth.silhouette_edges)}")
print(f"silhouette chains:      {len(truth.silhouette_chains)}")
print(f"closed chains:          {checks.closed_silhouette_chains}")
print(f"dangling vertices:      {len(checks.dangling_silhouette_vertices)}")
print(f"Wrote {path}")
