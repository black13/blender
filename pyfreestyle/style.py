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

This is modeled after the historical Freestyle operator/style-module API,
but stands on its own and does not depend on the old Blender source tree.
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
    anchor: bool = True  # structural node: keep these points exact
    segment_u: float = 0.0  # local 0→1 position between anchor nodes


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
        return edge.nature == self._nature or self._nature in edge.natures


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


class SteerableUP1D(Predicate1D):
    """Select ViewEdges whose screen-space normal falls in a direction bucket.

    Uses a SteerableViewMap for soft-weighted direction classification.
    Mirror of the C++ steerable QI selection via Operators/SVM.

    Args:
        direction: Which direction bucket to select (0..N-1).
        svm: The SteerableViewMap that classified all ViewEdges.
        min_weight: Minimum soft weight (0..1) to accept the edge.
    """

    def __init__(self, direction: int, svm: "SteerableViewMap", min_weight: float = 0.25) -> None:
        self._direction = direction % svm.num_directions
        self._svm = svm
        self._min_weight = min_weight

    def __call__(self, edge: ViewEdge, view_map: ViewMap) -> bool:
        weights = self._svm.weights(edge.id)
        return weights[self._direction] >= self._min_weight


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


def _copy_stroke_vertex(
    sv: StrokeVertex,
    *,
    point: Vec2 | None = None,
    thickness: float | None = None,
    color: tuple[float, float, float] | None = None,
    anchor: bool | None = None,
    segment_u: float | None = None,
) -> StrokeVertex:
    return StrokeVertex(
        point=sv.point if point is None else point,
        thickness=sv.thickness if thickness is None else thickness,
        color=sv.color if color is None else color,
        t=sv.t,
        curvilinear_abscissa=sv.curvilinear_abscissa,
        anchor=sv.anchor if anchor is None else anchor,
        segment_u=sv.segment_u if segment_u is None else segment_u,
    )


def _ensure_wobble_samples(stroke: Stroke, *, max_step: float) -> None:
    """Insert non-anchor samples between structural nodes for wobble shaders.

    Existing stroke vertices are treated as anchor nodes: they stay fixed so
    connections remain clean. Intermediate samples are inserted only once.
    """
    if len(stroke.vertices) < 2:
        return
    if any(not sv.anchor for sv in stroke.vertices):
        return

    import math as _math

    resampled: list[StrokeVertex] = [_copy_stroke_vertex(stroke.vertices[0], segment_u=0.0)]
    for start, end in zip(stroke.vertices, stroke.vertices[1:]):
        x0, y0 = start.point
        x1, y1 = end.point
        dx = x1 - x0
        dy = y1 - y0
        length = _math.hypot(dx, dy)
        steps = max(1, int(_math.ceil(length / max_step)))

        for i in range(1, steps):
            u = i / steps
            point = (lerp(x0, x1, u), lerp(y0, y1, u))
            color = tuple(lerp(c0, c1, u) for c0, c1 in zip(start.color, end.color, strict=True))
            resampled.append(
                StrokeVertex(
                    point=point,
                    thickness=lerp(start.thickness, end.thickness, u),
                    color=color,
                    anchor=False,
                    segment_u=u,
                )
            )

        resampled.append(_copy_stroke_vertex(end, segment_u=0.0))

    stroke.vertices = resampled


class JitterShader(Shader):
    """Add perlin-noise displacement to stroke points for hand-drawn effect.

    Mimics the C++ StrokeNoiseShader / Noise::turbulence pattern.
    Structural nodes remain exact; wobble is inserted only between them and
    tapers to zero as it reaches each node.
    """

    def __init__(self, amplitude: float = 2.0, frequency: float = 0.05) -> None:
        self._amplitude = amplitude
        self._frequency = frequency

    def shade(self, stroke: Stroke) -> None:
        import math as _math
        from .noise import noise_2d

        sample_step = max(4.0, min(12.0, 0.5 / max(self._frequency, 1.0e-6)))
        _ensure_wobble_samples(stroke, max_step=sample_step)
        for sv in stroke.vertices:
            if sv.anchor:
                continue
            x, y = sv.point
            weight = _math.sin(_math.pi * sv.segment_u)
            dx = noise_2d(x * self._frequency, y * self._frequency) * self._amplitude * weight
            dy = noise_2d(y * self._frequency + 100.0, x * self._frequency + 200.0) * self._amplitude * weight
            sv.point = (x + dx, y + dy)


class TextureThicknessShader(Shader):
    """Modulate stroke thickness by a 1D texture pattern.

    Mirrors the C++ ThicknessVariationPatternShader.  The texture is
    sampled at each vertex's normalized curvilinear position t ∈ [0, 1].
    """

    def __init__(
        self,
        texture: "StrokeTexture",
        min_thickness: float = 0.3,
        max_thickness: float = 3.0,
    ) -> None:
        self._texture = texture
        self._min = min_thickness
        self._max = max_thickness

    def shade(self, stroke: Stroke) -> None:
        self._texture.apply_to_stroke(stroke, self._min, self._max)


class PencilShader(Shader):
    """Simulate pencil-drawn lines with grain, wobble, and pressure.

    Combines small Perlin noise displacement, thickness micro-variation,
    and opacity noise to produce strokes that look hand-drawn.

    Args:
        jitter_amplitude: Max pixel displacement from noise (default 0.5).
        grain_scale: Frequency of thickness micro-variation (default 0.3).
        pressure_vary: How much opacity varies along the stroke (default 0.15).
        density: Noise feature density (higher = more grain, default 4.0).
    """

    def __init__(
        self,
        jitter_amplitude: float = 0.5,
        grain_scale: float = 0.3,
        pressure_vary: float = 0.15,
        density: float = 4.0,
    ) -> None:
        self._jitter = jitter_amplitude
        self._grain = grain_scale
        self._pressure = pressure_vary
        self._density = density

    def shade(self, stroke: Stroke) -> None:
        import math as _math
        from .noise import noise_2d

        _ensure_wobble_samples(stroke, max_step=8.0)

        for sv in stroke.vertices:
            x, y = sv.point
            weight = 0.0 if sv.anchor else _math.sin(_math.pi * sv.segment_u)

            # Position wobble
            dx = noise_2d(x * 0.03, y * 0.03 + 100.0) * self._jitter * weight
            dy = noise_2d(y * 0.03, x * 0.03 + 200.0) * self._jitter * weight

            # Thickness grain: micro-variation
            grain = 1.0 + noise_2d(x * self._density, y * self._density) * self._grain
            grain = max(0.3, grain)

            # Pressure: slight opacity variation
            pressure = 1.0 - abs(noise_2d(x * 0.01, y * 0.01)) * self._pressure

            sv.point = (x + dx, y + dy)
            sv.thickness *= grain
            sv.color = (
                sv.color[0] * pressure,
                sv.color[1] * pressure,
                sv.color[2] * pressure,
            )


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

    def execute(
        self,
        view_map: ViewMap,
    ) -> list[Stroke]:
        """Run the module against a ViewMap and return rendered strokes.

        Args:
            view_map: The ViewMap to render from.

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


def _view_edge_to_stroke(
    ve: ViewEdge,
    view_map: ViewMap,
) -> Stroke:
    """Walk an FEdge chain and convert it to a projected polyline stroke."""
    stroke = Stroke(nature=ve.nature)
    fid = ve.edge_a
    seen: set[int] = set()
    first = True
    raw_points: list[Vec2] = []

    while fid is not None and fid not in seen:
        seen.add(fid)
        fe = view_map.fedges[fid]

        sv_a = view_map.svertices[fe.vertex_a]
        sv_b = view_map.svertices[fe.vertex_b]

        if first:
            raw_points.append(sv_a.point_2d)
            first = False
        raw_points.append(sv_b.point_2d)
        fid = fe.next_edge

    if ve.is_closed and len(raw_points) > 2:
        raw_points.append(raw_points[0])

    for p in raw_points:
        stroke.vertices.append(StrokeVertex(point=p))

    return stroke


def _stroke_width_to_pdf_points(width: float, mm_to_pt: float) -> float:
    adjusted = width * 0.5 if width < 1.0 else width
    return max(0.1, adjusted * mm_to_pt)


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
    from .pdf import _build_pdf, _format_number

    # Convert pixel stroke coordinates to physical mm
    scale_x = camera.paper_width_mm / camera.image_width
    scale_y = camera.paper_height_mm / camera.image_height
    mm_to_pt = 72.0 / 25.4  # mm → PDF points

    commands: list[str] = []
    for stroke in strokes:
        if len(stroke.vertices) < 2:
            continue

        first = stroke.vertices[0]
        r, g, b_ = first.color
        avg_t = sum(sv.thickness for sv in stroke.vertices) / len(stroke.vertices)
        stroke_w_pt = _stroke_width_to_pdf_points(avg_t, mm_to_pt)

        commands.extend((
            f"{_format_number(stroke_w_pt)} w",
            "1 J", "1 j",
            f"{_format_number(r)} {_format_number(g)} {_format_number(b_)} RG",
        ))

        y_mm = camera.paper_height_mm - first.point[1] * scale_y
        commands.append(f"{_format_number(first.point[0] * scale_x * mm_to_pt)} {_format_number(y_mm * mm_to_pt)} m")
        for sv in stroke.vertices[1:]:
            y_mm = camera.paper_height_mm - sv.point[1] * scale_y
            commands.append(f"{_format_number(sv.point[0] * scale_x * mm_to_pt)} {_format_number(y_mm * mm_to_pt)} l")
        if stroke.is_closed:
            commands.append("h")
        commands.append("S")

    content = ("\n".join(commands) + "\n").encode("ascii")
    page_w_pt = camera.paper_width_mm * mm_to_pt
    page_h_pt = camera.paper_height_mm * mm_to_pt
    pdf = _build_pdf(content, width=page_w_pt, height=page_h_pt)
    with open(path, "wb") as f:
        f.write(pdf)
