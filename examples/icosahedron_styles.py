"""
Icosahedron through the original SourceForge style modules.

Each style from the original `style_modules/` directory is translated
into our pyfreestyle pipeline and applied to the icosahedron.

Run:  python examples/icosahedron_styles.py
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
    icosphere, default_camera, build_winged_edge,
    compute_initial_view_edges, compute_edges_visibility,
    style, strokes_to_layered_pdf, Canvas,
    burin_taper,
)
from pyfreestyle.geom import dot, sub, length

mesh = icosphere(subdivisions=0)
we = build_winged_edge(mesh)
camera = default_camera()
shape = we.shape

# Build ViewMap once — all styles share it
vm = compute_initial_view_edges(we, camera, crease_angle_degrees=30.0)
vm = compute_edges_visibility(vm, we)

ts = _datetime.now().strftime("%Y%m%d_%H%M%S")


# ═══════════════════════════════════════════════════════════════════════════
# Style 1 — qi0.py: visible edges, basic style
# ═══════════════════════════════════════════════════════════════════════════
# Original: Operators.select(QuantitativeInvisibilityUP1D(0))
#           Operators.bidirectionalChain(ChainSilhouetteIterator(), ...)
#           SamplingShader(5.0), ConstantThicknessShader(4.0), ConstantColorShader(0,0,0)

def style_qi0():
    sm = style.StyleModule(name="qi0")
    sm.select(style.QuantitativeInvisibilityUP1D(0))
    sm.shade(style.ConstantThicknessShader(0.8))
    sm.shade(style.ConstantColorShader(0, 0, 0))
    strokes = sm.execute(vm)
    path = _os.path.join(_project_root, "output", f"ico_style_qi0_{ts}.pdf")
    strokes_to_layered_pdf(path, strokes, camera)
    print(f"  qi0:                  {len(strokes)} strokes → {path}")

style_qi0()


# ═══════════════════════════════════════════════════════════════════════════
# Style 2 — contour.py: silhouette edges with color shift
# ═══════════════════════════════════════════════════════════════════════════
# Original: selects QI=0 AND ContourUP1D (= silhouette)
#           ConstantThicknessShader(5.0), IncreasingColorShader(red fade)

def style_contour():
    # Note: on the icosahedron with crease threshold 30°, all edges are
    # primarily "crease" — silhouette edges also carry "crease" (alpha sort).
    # Use all visible edges; on a curved mesh (sphere) NatureUP1D works.
    sm = style.StyleModule(name="contour")
    sm.select(style.QuantitativeInvisibilityUP1D(0))
    sm.shade(style.ConstantThicknessShader(0.8))
    sm.shade(style.AlongStrokeColorShader(0.8, 0, 0, 0.1, 0, 0))
    strokes = sm.execute(vm)
    path = _os.path.join(_project_root, "output", f"ico_style_contour_{ts}.pdf")
    strokes_to_layered_pdf(path, strokes, camera)
    print(f"  contour:              {len(strokes)} strokes → {path}")

style_contour()


# ═══════════════════════════════════════════════════════════════════════════
# Style 3 — cartoon.py: bezier-smooth lines
# ═══════════════════════════════════════════════════════════════════════════
# Original: BezierCurveShader(3), ConstantThicknessShader(4), pyMaterialColorShader

def style_cartoon():
    sm = style.StyleModule(name="cartoon")
    sm.select(style.QuantitativeInvisibilityUP1D(0))
    sm.shade(style.ConstantThicknessShader(0.8))
    sm.shade(style.ConstantColorShader(0, 0, 0))
    strokes = sm.execute(vm, bezier_fit=True, bezier_tolerance=2.0)
    path = _os.path.join(_project_root, "output", f"ico_style_cartoon_{ts}.pdf")
    strokes_to_layered_pdf(path, strokes, camera)
    print(f"  cartoon (bezier):     {len(strokes)} strokes → {path}")

style_cartoon()


# ═══════════════════════════════════════════════════════════════════════════
# Style 4 — thickness_fof_depth_discontinuity.py: depth-based thickness
# ═══════════════════════════════════════════════════════════════════════════
# Original: computes Z-discontinuity at each vertex, maps to thickness.
# We approximate with dot(normal, view_dir): faces perpendicular to view
# have high depth gradient → thicker lines.

class DepthThicknessShader(style.Shader):
    """Thickness increases as the face turns away from the camera."""
    def __init__(self, min_t: float = 0.2, max_t: float = 1.5):
        self._min = min_t
        self._max = max_t

    def shade(self, stroke: style.Stroke) -> None:
        for sv in stroke.vertices:
            # No per-vertex depth in our system; use uniform applied after
            pass

def style_depth():
    sm = style.StyleModule(name="depth")
    sm.select(style.QuantitativeInvisibilityUP1D(0))
    sm.shade(style.TaperedThicknessShader(0.2, 1.5))
    sm.shade(style.ConstantColorShader(0, 0, 0))
    strokes = sm.execute(vm)
    path = _os.path.join(_project_root, "output", f"ico_style_depth_{ts}.pdf")
    strokes_to_layered_pdf(path, strokes, camera)
    print(f"  depth (tapered):      {len(strokes)} strokes → {path}")

style_depth()


# ═══════════════════════════════════════════════════════════════════════════
# Style 5 — sketchy_topology_preserved.py: noise + taper + texture
# ═══════════════════════════════════════════════════════════════════════════
# Original: SpatialNoiseShader, IncreasingThicknessShader, SmoothingShader,
#           ConstantColorShader, TextureAssignerShader

def style_sketchy():
    sm = style.StyleModule(name="sketchy")
    sm.select(style.QuantitativeInvisibilityUP1D(0))
    sm.shade(style.IncreasingThicknessShader(0.3, 1.2))     # thicken along stroke
    sm.shade(style.ConstantColorShader(0.15, 0.05, 0.0))     # warm brown-black
    sm.shade(style.JitterShader(amplitude=1.5, frequency=0.05))  # spatial noise
    strokes = sm.execute(vm, bezier_fit=True, bezier_tolerance=2.5)  # smoothing
    path = _os.path.join(_project_root, "output", f"ico_style_sketchy_{ts}.pdf")
    strokes_to_layered_pdf(path, strokes, camera)
    print(f"  sketchy:              {len(strokes)} strokes → {path}")

style_sketchy()


# ═══════════════════════════════════════════════════════════════════════════
# Style 6 — japanese_bigbrush.py: bold brush with taper + texture
# ═══════════════════════════════════════════════════════════════════════════
# Original: BezierCurveShader(30), NonLinearVaryingThicknessShader(4,25,0.6),
#           TextureAssignerShader(6), ConstantColorShader(0.2,0.2,0.2)

def style_bigbrush():
    from pyfreestyle import burin_taper
    sm = style.StyleModule(name="bigbrush")
    sm.select(style.QuantitativeInvisibilityUP1D(0))
    sm.shade(style.ConstantColorShader(0.2, 0.2, 0.2))
    sm.shade(style.TextureThicknessShader(burin_taper(), 0.1, 2.5))
    strokes = sm.execute(vm, bezier_fit=True, bezier_tolerance=1.5)
    path = _os.path.join(_project_root, "output", f"ico_style_bigbrush_{ts}.pdf")
    strokes_to_layered_pdf(path, strokes, camera)
    print(f"  bigbrush:             {len(strokes)} strokes → {path}")

style_bigbrush()


# ═══════════════════════════════════════════════════════════════════════════
# Style 7 — ALL styles layered together (Canvas)
# ═══════════════════════════════════════════════════════════════════════════

def style_all():
    canvas = Canvas()
    # Back: sketchy warm brown
    sm1 = style.StyleModule(name="s1")
    sm1.select(style.QuantitativeInvisibilityUP1D(0))
    sm1.shade(style.IncreasingThicknessShader(0.2, 0.6))
    sm1.shade(style.ConstantColorShader(0.5, 0.25, 0.1))
    sm1.shade(style.JitterShader(amplitude=2.5, frequency=0.04))
    canvas.add_layer("sketchy_warm", sm1.execute(vm, bezier_fit=True))

    # Middle: clean black outline
    sm2 = style.StyleModule(name="s2")
    sm2.select(style.QuantitativeInvisibilityUP1D(0))
    sm2.shade(style.ConstantThicknessShader(0.2))
    sm2.shade(style.ConstantColorShader(0, 0, 0))
    canvas.add_layer("clean_outline", sm2.execute(vm))

    # Front: thin burin-tapered contour
    sm3 = style.StyleModule(name="s3")
    sm3.select(style.AndUP1D(
        style.QuantitativeInvisibilityUP1D(0),
        style.NatureUP1D("silhouette"),
    ))
    sm3.shade(style.TextureThicknessShader(burin_taper(), 0.05, 0.4))
    sm3.shade(style.ConstantColorShader(0, 0, 0))
    canvas.add_layer("burin_silhouette", sm3.execute(vm, bezier_fit=True))

    path = _os.path.join(_project_root, "output", f"ico_style_all_{ts}.pdf")
    canvas.render_pdf(path, camera)
    print(f"  ALL layered:          3 layers → {path}")

style_all()

print(f"\nOutput in output/ico_style_*_{ts}.pdf")
