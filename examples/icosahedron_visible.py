"""
Icosahedron — visible edges only (hidden-line removal).

All 30 edges exist, but only the ones facing the camera and not
occluded by other faces are drawn.  Uses the full classified
pipeline: feature extraction → projection → QI visibility.

The icosahedron's dihedral normal-angle is ~42°, so the crease
threshold is lowered to 30° to catch all edges.

Run:  python examples/icosahedron_visible.py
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
    compute_initial_view_edges,
    compute_edges_visibility,
    style,
    strokes_to_layered_pdf,
)

mesh = icosphere(subdivisions=0)
we = build_winged_edge(mesh)
camera = default_camera()

# Lower crease threshold — icosahedron normal-angle is ~42°
vm = compute_initial_view_edges(we, camera, crease_angle_degrees=30.0)
vm = compute_edges_visibility(vm, we)

# Draw only QI=0 (visible), hide QI>0 (occluded)
sm = style.StyleModule(name="visible")
sm.select(style.QuantitativeInvisibilityUP1D(0))
sm.shade(style.ConstantThicknessShader(0.4))
sm.shade(style.ConstantColorShader(0, 0, 0))
strokes = sm.execute(vm, bezier_fit=True)

visible = sum(1 for ve in vm.view_edges if ve.qi == 0)
hidden = sum(1 for ve in vm.view_edges if ve.qi > 0)

output_dir = _os.path.join(_project_root, "output")
_os.makedirs(output_dir, exist_ok=True)
ts = _datetime.now().strftime("%Y%m%d_%H%M%S")
path = _os.path.join(output_dir, f"icosahedron_visible_{ts}.pdf")

strokes_to_layered_pdf(path, strokes, camera)

print(f"30 winged edges → {len(vm.view_edges)} ViewEdges ({visible} visible, {hidden} hidden)")
print(f"Wrote {path}")
