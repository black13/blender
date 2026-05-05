"""Style-module execution model — the Python side of Freestyle line drawing.

Mirrors the original Freestyle style module system where Python scripts
compose predicates, chaining iterators, and stroke shaders to control
which lines are drawn and how they look.

Key concepts from the original API:
  Operators        — static methods for the 5-stage pipeline
  Predicate1D      — tests ViewEdges (selects what to draw)
  Shader           — modifies stroke attributes (color, thickness, ...)
  StyleModule      — encapsulates a complete style pipeline
  Stroke           — a chain of 2D points with attributes
  StrokeVertex     — one point in a stroke with color + thickness

See source/blender/freestyle/intern/python/BPy_Operators.cpp and
release/scripts/freestyle/style_modules/ for the original implementation.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .geom import Vec2
from .view_map import ViewEdge, ViewMap
from .camera import Camera


# ---------------------------------------------------------------------------
# Stroke / StrokeVertex — what gets drawn on the page
# ---------------------------------------------------------------------------


@dataclass
class StrokeVertex:
    """One point in a stroke, with 2D position and rendering attributes.

    Mirrors the C++ StrokeVertex + StrokeAttribute struct.
    """

    point: Vec2
    thickness: float = 1.0
    color: tuple[float, float, float] = (0.0, 0.0, 0.0)
    t: float = 0.0  # normalized position along the stroke (0=start, 1=end)
    curvilinear_abscissa: float = 0.0  # distance from start along the stroke


@dataclass
class Stroke:
    """A chain of stroke vertices ready for rendering.

    Mirrors the C++ Stroke class but simplified: a list of StrokeVertices
    with a uniform nature for the entire stroke.
    """

    vertices: list[StrokeVertex] = field(default_factory=list)
    nature: str = ""

    def __len__(self) -> int:
        return len(self.vertices)

    def __iter__(self):
        return iter(self.vertices)

    @property
    def is_closed(self) -> bool:
        return len(self.vertices) > 2 and self.vertices[0].point == self.vertices[-1].point

    @property
    def length_2d(self) -> float:
        """Total 2D length of the stroke."""
        if len(self.vertices) < 2:
            return 0.0
        total = 0.0
        prev = self.vertices[0].point
        for sv in self.vertices[1:]:
            dx = sv.point[0] - prev[0]
            dy = sv.point[1] - prev[1]
            total += (dx * dx + dy * dy) ** 0.5
            prev = sv.point
        return total

    def compute_t_values(self) -> None:
        """Compute normalized position t (0→1) and curvilinear abscissa.

        This mirrors the C++ Stroke::UpdateLength() and the
        iter_t2d_along_stroke() pattern in parameter_editor.py.
        """
        if len(self.vertices) < 2:
            if self.vertices:
                self.vertices[0].t = 0.0
                self.vertices[0].curvilinear_abscissa = 0.0
            return

        # First pass: compute distances and total length
        total = 0.0
        distances = [0.0]
        prev = self.vertices[0].point
        for sv in self.vertices[1:]:
            dx = sv.point[0] - prev[0]
            dy = sv.point[1] - prev[1]
            d = (dx * dx + dy * dy) ** 0.5
            total += d
            distances.append(total)
            prev = sv.point

        if total < 1e-10:
            for sv in self.vertices:
                sv.t = 0.0
                sv.curvilinear_abscissa = 0.0
            return

        for i, sv in enumerate(self.vertices):
            sv.curvilinear_abscissa = distances[i]
            sv.t = min(1.0, distances[i] / total)


# ---------------------------------------------------------------------------
# Predicate1D — tests ViewEdges (the "select" stage)
# ---------------------------------------------------------------------------


class Predicate1D:
    """Base class for unary predicates on ViewEdges (Interface1D).

    Mirrors the C++ UnaryPredicate1D base.  Python subclasses override
    __call__(edge, view_map).
    """

    def __call__(self, edge: ViewEdge, view_map: ViewMap) -> bool:
        raise NotImplementedError


class TrueUP1D(Predicate1D):
    """Always-true predicate.  Mirrors the C++ TrueUP1D."""

    def __call__(self, edge: ViewEdge, view_map: ViewMap) -> bool:
        return True


class FalseUP1D(Predicate1D):
    """Always-false predicate."""

    def __call__(self, edge: ViewEdge, view_map: ViewMap) -> bool:
        return False


class QuantitativeInvisibilityUP1D(Predicate1D):
    """Select edges with a specific QI value.  QI=0 means visible.

    Mirrors the C++ QuantitativeInvisibilityUP1D.
    """

    def __init__(self, qi: int = 0) -> None:
        self._qi = qi

    def __call__(self, edge: ViewEdge, view_map: ViewMap) -> bool:
        return edge.qi == self._qi


class NatureUP1D(Predicate1D):
    """Select edges with a specific nature.

    Mirrors the C++ ContourUP1D / ExternalContourUP1D pattern.
    """

    def __init__(self, nature: str) -> None:
        self._nature = nature

    def __call__(self, edge: ViewEdge, view_map: ViewMap) -> bool:
        return edge.nature == self._nature


class NotUP1D(Predicate1D):
    """Logical NOT of a predicate."""

    def __init__(self, pred: Predicate1D) -> None:
        self._pred = pred

    def __call__(self, edge: ViewEdge, view_map: ViewMap) -> bool:
        return not self._pred(edge, view_map)


class AndUP1D(Predicate1D):
    """Logical AND of multiple predicates."""

    def __init__(self, *preds: Predicate1D) -> None:
        self._preds = preds

    def __call__(self, edge: ViewEdge, view_map: ViewMap) -> bool:
        return all(p(edge, view_map) for p in self._preds)


class OrUP1D(Predicate1D):
    """Logical OR of multiple predicates."""

    def __init__(self, *preds: Predicate1D) -> None:
        self._preds = preds

    def __call__(self, edge: ViewEdge, view_map: ViewMap) -> bool:
        return any(p(edge, view_map) for p in self._preds)


# ---------------------------------------------------------------------------
# Shader — modifies stroke attributes (the "create / shade" stage)
# ---------------------------------------------------------------------------


class Shader:
    """Base class for stroke shaders.

    Mirrors the C++ StrokeShader base.  Python subclasses override
    shade(stroke) to modify StrokeVertex attributes.
    """

    def shade(self, stroke: Stroke) -> None:
        raise NotImplementedError


class ConstantThicknessShader(Shader):
    """Set every stroke vertex to a constant thickness.

    Mirrors the C++ ConstantThicknessShader.
    """

    def __init__(self, thickness: float) -> None:
        self._thickness = thickness

    def shade(self, stroke: Stroke) -> None:
        for sv in stroke.vertices:
            sv.thickness = self._thickness


class ConstantColorShader(Shader):
    """Set every stroke vertex to a constant RGB color.

    Mirrors the C++ ConstantColorShader.
    """

    def __init__(self, r: float, g: float, b: float) -> None:
        self._color = (r, g, b)

    def shade(self, stroke: Stroke) -> None:
        for sv in stroke.vertices:
            sv.color = self._color


class IncreasingThicknessShader(Shader):
    """Linearly interpolate thickness from start to end."""

    def __init__(self, thickness_min: float, thickness_max: float) -> None:
        self._min = thickness_min
        self._max = thickness_max

    def shade(self, stroke: Stroke) -> None:
        n = len(stroke.vertices)
        if n < 2:
            if n == 1:
                stroke.vertices[0].thickness = self._max
            return
        for i, sv in enumerate(stroke.vertices):
            t = i / (n - 1)
            sv.thickness = self._min + t * (self._max - self._min)


class TaperedThicknessShader(Shader):
    """Thin at ends, thick in middle — or vice versa.

    Mirrors the C++ pyTaperedThicknessShader pattern: thickness grows from
    t=0 to t=0.5, then shrinks from t=0.5 to t=1.0.
    """

    def __init__(self, thickness_min: float = 0.5, thickness_max: float = 4.0) -> None:
        self._min = thickness_min
        self._max = thickness_max

    def shade(self, stroke: Stroke) -> None:
        stroke.compute_t_values()
        for sv in stroke.vertices:
            t = sv.t
            if t < 0.5:
                sv.thickness = self._min + 2.0 * t * (self._max - self._min)
            else:
                sv.thickness = self._max - 2.0 * (t - 0.5) * (self._max - self._min)


class AlongStrokeThicknessShader(Shader):
    """Thickness varies linearly by position along the stroke.

    Mirrors the C++ IncreasingThicknessShader from Blender's
    parameter_editor.py where t is the curvilinear abscissa (0→1).
    """

    def __init__(self, thickness_min: float, thickness_max: float) -> None:
        self._min = thickness_min
        self._max = thickness_max

    def shade(self, stroke: Stroke) -> None:
        stroke.compute_t_values()
        for sv in stroke.vertices:
            sv.thickness = self._min + sv.t * (self._max - self._min)


class AlongStrokeColorShader(Shader):
    """Linearly interpolate color along the stroke from start to end.

    Mirrors the C++ IncreasingColorShader but uses curvilinear
    abscissa instead of vertex index.
    """

    def __init__(
        self,
        r0: float, g0: float, b0: float,
        r1: float, g1: float, b1: float,
    ) -> None:
        self._c0 = (r0, g0, b0)
        self._c1 = (r1, g1, b1)

    def shade(self, stroke: Stroke) -> None:
        stroke.compute_t_values()
        for sv in stroke.vertices:
            t = sv.t
            sv.color = (
                self._c0[0] + t * (self._c1[0] - self._c0[0]),
                self._c0[1] + t * (self._c1[1] - self._c0[1]),
                self._c0[2] + t * (self._c1[2] - self._c0[2]),
            )


class BlendShader(Shader):
    """Blend between a base shader and an override shader by a factor.

    Mirrors the ScalarBlendModifier::blend() pattern with MIX operation.
    """

    def __init__(self, base: Shader, override: Shader, factor: float = 0.5) -> None:
        self._base = base
        self._override = override
        self._factor = factor

    def shade(self, stroke: Stroke) -> None:
        # Save current state, apply both, then blend
        from copy import deepcopy
        original = deepcopy(stroke)
        self._base.shade(stroke)
        base_stroke = deepcopy(stroke)
        stroke.vertices = original.vertices  # restore
        self._override.shade(stroke)
        ov_stroke = deepcopy(stroke)

        f = self._factor
        for i in range(len(stroke.vertices)):
            b = base_stroke.vertices[i]
            o = ov_stroke.vertices[i]
            stroke.vertices[i].thickness = (1 - f) * b.thickness + f * o.thickness
            stroke.vertices[i].color = (
                (1 - f) * b.color[0] + f * o.color[0],
                (1 - f) * b.color[1] + f * o.color[1],
                (1 - f) * b.color[2] + f * o.color[2],
            )


def lerp(a: float, b: float, t: float) -> float:
    return a + t * (b - a)


# ---------------------------------------------------------------------------
# StyleModule — composes predicates + shaders into a complete pipeline
# ---------------------------------------------------------------------------


@dataclass
class StyleModule:
    """Encapsulates a complete style pipeline.

    Mirrors a Freestyle style module Python script that uses
    Operators.select() → Operators.bidirectional_chain() → Operators.create().

    Usage:
        module = StyleModule("silhouettes")
        module.select(NatureUP1D("silhouette"))
        module.select(QuantitativeInvisibilityUP1D(0))
        module.shade(ConstantThicknessShader(4))
        module.shade(ConstantColorShader(0, 0, 0))
        strokes = module.execute(view_map)
    """

    name: str
    _selectors: list[Predicate1D] = field(default_factory=list)
    _shaders: list[Shader] = field(default_factory=list)

    def select(self, pred: Predicate1D) -> StyleModule:
        """Add a selection predicate.  All must pass for an edge to be drawn."""
        self._selectors.append(pred)
        return self

    def shade(self, shader: Shader) -> StyleModule:
        """Add a stroke shader applied to every selected edge."""
        self._shaders.append(shader)
        return self

    def execute(self, view_map: ViewMap) -> list[Stroke]:
        """Run the module against a ViewMap and return rendered strokes.

        Steps:
          1. Select ViewEdges matching all predicates.
          2. For each selected ViewEdge, walk its FEdge chain and build a Stroke.
          3. Apply all shaders to each Stroke.
        """
        strokes: list[Stroke] = []
        for ve in view_map.view_edges:
            if not self._selectors or all(p(ve, view_map) for p in self._selectors):
                stroke = _view_edge_to_stroke(ve, view_map)
                if stroke.vertices:
                    for shader in self._shaders:
                        shader.shade(stroke)
                    strokes.append(stroke)
        return strokes


# ---------------------------------------------------------------------------
# Operators — the 5-stage pipeline (mirrors the C++ Operators class)
# ---------------------------------------------------------------------------


class Operators:
    """Static methods mirroring the C++ Freestyle Operators class.

    In the original system these are called inside Python style module
    scripts.  They accumulate state in a global Controller object.
    In our system they operate directly on StyleModules and ViewMaps.
    """

    @staticmethod
    def select(pred: Predicate1D, module: StyleModule) -> None:
        """Select ViewEdges matching the predicate."""
        module.select(pred)

    @staticmethod
    def create(shaders: list[Shader], module: StyleModule) -> None:
        """Apply shaders to create strokes from selected edges."""
        for sh in shaders:
            module.shade(sh)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _view_edge_to_stroke(ve: ViewEdge, view_map: ViewMap) -> Stroke:
    """Walk an FEdge chain and convert to a Stroke with projected 2D points."""
    stroke = Stroke(nature=ve.nature)
    fid = ve.edge_a
    seen: set[int] = set()
    first = True

    while fid is not None and fid not in seen:
        seen.add(fid)
        fe = view_map.fedges[fid]

        sv_a = view_map.svertices[fe.vertex_a]
        sv_b = view_map.svertices[fe.vertex_b]

        if first:
            stroke.vertices.append(StrokeVertex(point=sv_a.point_2d))
            first = False
        stroke.vertices.append(StrokeVertex(point=sv_b.point_2d))
        fid = fe.next_edge

    # Close the loop if needed
    if ve.is_closed and len(stroke.vertices) > 2:
        stroke.vertices.append(stroke.vertices[0])

    return stroke


def strokes_to_layered_pdf(
    path: str,
    strokes: list[Stroke],
    camera: Camera,
) -> None:
    """Render styled strokes to a PDF with per-stroke colors.

    Each stroke is drawn with its own color and thickness from the
    StrokeVertex attributes.  The first vertex of each stroke determines
    the overall stroke color; thickness is averaged.
    """
    from .pdf import (
        LayerSpec,
        _build_pdf,
        _chain_commands,
        _format_number,
        _parse_hex_color,
    )
    from .chaining import Chain
    from .mesh import Mesh

    # Group strokes by color
    color_groups: dict[tuple[int, int, int], list[Stroke]] = {}
    for stroke in strokes:
        if not stroke.vertices:
            continue
        # Quantize color to 8-bit for grouping
        key = tuple(min(255, max(0, int(c * 255))) for c in stroke.vertices[0].color)
        color_groups.setdefault(key, []).append(stroke)

    commands: list[str] = []
    for (r8, g8, b8), group in color_groups.items():
        r = r8 / 255.0
        g = g8 / 255.0
        b_ = b8 / 255.0

        # Average thickness in this group
        avg_t = sum(sv.thickness for s in group for sv in s.vertices) / max(1, sum(len(s.vertices) for s in group))
        stroke_w = max(0.3, avg_t)

        commands.extend((
            f"{_format_number(stroke_w)} w",
            "1 J", "1 j",
            f"{_format_number(r)} {_format_number(g)} {_format_number(b_)} RG",
        ))

        for stroke in group:
            if len(stroke.vertices) < 2:
                continue
            first = stroke.vertices[0]
            commands.append(f"{_format_number(first.point[0])} {_format_number(float(camera.image_height) - first.point[1])} m")
            for sv in stroke.vertices[1:]:
                commands.append(f"{_format_number(sv.point[0])} {_format_number(float(camera.image_height) - sv.point[1])} l")
            if stroke.is_closed:
                commands.append("h")
            commands.append("S")

    content = ("\n".join(commands) + "\n").encode("ascii")
    pdf = _build_pdf(content, width=camera.image_width, height=camera.image_height)
    with open(path, "wb") as f:
        f.write(pdf)
