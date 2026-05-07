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


def visible_silhouette() -> style.Predicate1D:
    return style.AndUP1D(
        style.QuantitativeInvisibilityUP1D(0),
        style.NatureUP1D("silhouette"),
    )


def visible_secondary_creases() -> style.Predicate1D:
    return style.AndUP1D(
        style.QuantitativeInvisibilityUP1D(0),
        style.NatureUP1D("crease"),
        style.NotUP1D(style.NatureUP1D("silhouette")),
    )


# ═══════════════════════════════════════════════════════════════════════════
# Style 1 — silhouette: apparent contour only
# ═══════════════════════════════════════════════════════════════════════════
# Geometry-first reading: start from the apparent contour, not all visible
# creases on the faceted mesh.

def style_qi0():
    sm = style.StyleModule(name="qi0")
    sm.select(visible_silhouette())
    sm.shade(style.ConstantThicknessShader(0.8))
    sm.shade(style.ConstantColorShader(0, 0, 0))
    strokes = sm.execute(vm)
    path = _os.path.join(_project_root, "output", f"ico_style_qi0_{ts}.pdf")
    strokes_to_layered_pdf(path, strokes, camera)
    print(f"  silhouette:           {len(strokes)} strokes → {path}")

style_qi0()


# ═══════════════════════════════════════════════════════════════════════════
# Style 2 — contour.py: silhouette with a color shift
# ═══════════════════════════════════════════════════════════════════════════
# The selector is now the real apparent contour.

def style_contour():
    sm = style.StyleModule(name="contour")
    sm.select(visible_silhouette())
    sm.shade(style.ConstantThicknessShader(0.8))
    sm.shade(style.AlongStrokeColorShader(0.8, 0, 0, 0.1, 0, 0))
    strokes = sm.execute(vm)
    path = _os.path.join(_project_root, "output", f"ico_style_contour_{ts}.pdf")
    strokes_to_layered_pdf(path, strokes, camera)
    print(f"  contour:              {len(strokes)} strokes → {path}")

style_contour()


# ═══════════════════════════════════════════════════════════════════════════
# Style 3 — cartoon.py: clean polygonal lines
# ═══════════════════════════════════════════════════════════════════════════
# Original used Bezier smoothing. This port keeps the stroke polyline-based.

def style_cartoon():
    sm = style.StyleModule(name="cartoon")
    sm.select(visible_silhouette())
    sm.shade(style.ConstantThicknessShader(0.8))
    sm.shade(style.ConstantColorShader(0, 0, 0))
    strokes = sm.execute(vm)
    path = _os.path.join(_project_root, "output", f"ico_style_cartoon_{ts}.pdf")
    strokes_to_layered_pdf(path, strokes, camera)
    print(f"  cartoon:              {len(strokes)} strokes → {path}")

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
    sm.select(visible_silhouette())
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
    sm.select(visible_silhouette())
    sm.shade(style.IncreasingThicknessShader(0.3, 1.2))     # thicken along stroke
    sm.shade(style.ConstantColorShader(0.15, 0.05, 0.0))     # warm brown-black
    sm.shade(style.JitterShader(amplitude=1.5, frequency=0.05))  # spatial noise
    strokes = sm.execute(vm)
    path = _os.path.join(_project_root, "output", f"ico_style_sketchy_{ts}.pdf")
    strokes_to_layered_pdf(path, strokes, camera)
    print(f"  sketchy:              {len(strokes)} strokes → {path}")

style_sketchy()


# ═══════════════════════════════════════════════════════════════════════════
# Style 6 — japanese_bigbrush.py: bold brush with taper + texture
# ═══════════════════════════════════════════════════════════════════════════
# Original used Bezier smoothing. This port keeps the raw stroke path and
# varies only thickness and color.

def style_bigbrush():
    from pyfreestyle import burin_taper
    sm = style.StyleModule(name="bigbrush")
    sm.select(visible_silhouette())
    sm.shade(style.ConstantColorShader(0.2, 0.2, 0.2))
    sm.shade(style.TextureThicknessShader(burin_taper(), 0.1, 2.5))
    strokes = sm.execute(vm)
    path = _os.path.join(_project_root, "output", f"ico_style_bigbrush_{ts}.pdf")
    strokes_to_layered_pdf(path, strokes, camera)
    print(f"  bigbrush:             {len(strokes)} strokes → {path}")

style_bigbrush()


# ═══════════════════════════════════════════════════════════════════════════
# Style 7 — ALL styles layered together (Canvas)
# ═══════════════════════════════════════════════════════════════════════════

def style_all():
    canvas = Canvas()
    # Back: optional visible creases, lighter and thinner than the contour.
    sm1 = style.StyleModule(name="s1")
    sm1.select(visible_secondary_creases())
    sm1.shade(style.ConstantThicknessShader(0.12))
    sm1.shade(style.ConstantColorShader(0.45, 0.45, 0.45))
    canvas.add_layer("secondary_creases", sm1.execute(vm))

    # Front: keep the silhouette as one consistent line family.
    sm2 = style.StyleModule(name="s2")
    sm2.select(visible_silhouette())
    sm2.shade(style.ConstantThicknessShader(0.35))
    sm2.shade(style.ConstantColorShader(0, 0, 0))
    canvas.add_layer("silhouette", sm2.execute(vm))

    path = _os.path.join(_project_root, "output", f"ico_style_all_{ts}.pdf")
    canvas.render_pdf(path, camera)
    print(f"  ALL layered:          2 layers → {path}")

style_all()

print(f"\nOutput in output/ico_style_*_{ts}.pdf")
