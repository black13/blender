"""1D stroke textures for engraving-style line variation.

A StrokeTexture is a 1D pattern sampled along a stroke's normalized
curvilinear abscissa t ∈ [0, 1].  The pattern modulates thickness,
creating engraved marks that vary in depth/width along the stroke.

Engraving presets mirror traditional engraving tool effects.
"""

from __future__ import annotations

import math
from typing import Callable

from .style import Stroke


# ---------------------------------------------------------------------------
# StrokeTexture — 1D pattern sampled along a stroke
# ---------------------------------------------------------------------------


class StrokeTexture:
    """A 1D pattern that modulates stroke attributes by curvilinear position.

    The pattern is a function f(t) → [0, 1] where t ∈ [0, 1] is the
    normalized position along the stroke.  Returns 0 at minimum effect,
    1 at maximum effect.
    """

    __slots__ = ('_fn', '_name')

    def __init__(self, fn: Callable[[float], float], name: str = "") -> None:
        self._fn = fn
        self._name = name

    @property
    def name(self) -> str:
        return self._name or "custom"

    def sample(self, t: float) -> float:
        """Evaluate the pattern at normalized position t ∈ [0, 1]."""
        return max(0.0, min(1.0, self._fn(t)))

    def apply_to_stroke(
        self,
        stroke: Stroke,
        min_thickness: float,
        max_thickness: float,
    ) -> None:
        """Modulate stroke vertex thickness by the pattern.

        Each vertex's thickness is set to lerp(min, max) based on the
        pattern sampled at that vertex's normalized t value.
        """
        thickness_range = max(max_thickness - min_thickness, 0.0)
        has_t = any(sv.t > 0.0 for sv in stroke.vertices)

        if not has_t:
            stroke.compute_t_values()

        for sv in stroke.vertices:
            intensity = self.sample(sv.t)
            sv.thickness = min_thickness + intensity * thickness_range


# ---------------------------------------------------------------------------
# Engraving presets
# ---------------------------------------------------------------------------


def burin_taper(*, start_pct: float = 0.15, end_pct: float = 0.15) -> StrokeTexture:
    """Burin engraver taper: thin entry/exit, full width in the middle.

    The stroke starts thin (ramps up over start_pct), sustains at full
    width, then tapers down over the last end_pct.  Classic engraving
    line with characteristic bullet-nose ends.
    """
    def fn(t: float) -> float:
        if t <= start_pct:
            # Ease-in from 0 to 1
            return _smoothstep(t / max(start_pct, 0.001))
        if t >= 1.0 - end_pct:
            # Ease-out from 1 to 0
            return _smoothstep((1.0 - t) / max(end_pct, 0.001))
        return 1.0

    return StrokeTexture(fn, name="burin_taper")


def needle_point() -> StrokeTexture:
    """Needle-point engraving: uniform thin line with sharp dots at ends.

    Produces a very thin line with small dot-like marks at both
    endpoints, characteristic of drypoint or etching needle.
    """
    def fn(t: float) -> float:
        # Thin throughout, with slight bumps at ends
        mid = 0.3 + 0.2 * math.sin(t * math.pi)  # 0.3-0.5 in middle
        edge = math.exp(-t * 8) + math.exp(-(1.0 - t) * 8)  # bump at ends
        return mid + 0.3 * edge

    return StrokeTexture(fn, name="needle_point")


def roulette_wheel(*, teeth: int = 12, duty: float = 0.3) -> StrokeTexture:
    """Roulette wheel pattern: periodic dots/lines at regular spacing.

    Simulates a roulette (textured wheel) rolled along the stroke.
    Each tooth creates a dot-like mark.

    Args:
        teeth: Number of marks along the full stroke length.
        duty: Fraction of each period that is "on" (marked).
    """
    def fn(t: float) -> float:
        phase = (t * teeth) % 1.0
        if phase < duty:
            # Smooth pulse
            return _smoothstep(phase / max(duty, 0.001))
        if phase > 1.0 - duty * 0.5:
            return 0.0
        # Ramp down
        tail_start = 1.0 - duty * 0.5
        return _smoothstep((1.0 - phase) / max(duty * 0.5, 0.001))

    return StrokeTexture(fn, name=f"roulette_{teeth}t")


def wave_pattern(*, frequency: float = 3.0, amplitude: float = 0.5) -> StrokeTexture:
    """Sinusoidal thickness variation — wavy engraved line.

    Args:
        frequency: Number of full waves along the stroke.
        amplitude: Strength of variation (0 = uniform, 1 = full modulation).
    """
    def fn(t: float) -> float:
        return 0.5 + amplitude * 0.5 * math.sin(t * frequency * 2.0 * math.pi)

    return StrokeTexture(fn, name=f"wave_{frequency}hz")


def random_grain(*, density: int = 20, correlation: float = 0.7) -> StrokeTexture:
    """Random grain texture: feels like hand-engraved metal or woodcut.

    Uses a simple pseudo-random noise correlated along the stroke.

    Args:
        density: Approximate number of grain variations along the stroke.
        correlation: How smooth the transitions are (0 = white noise, 1 = smooth).
    """
    import random
    rng = random.Random(42)

    n = density + 1
    values = [rng.uniform(0.3, 1.0) for _ in range(n)]

    def fn(t: float) -> float:
        pos = t * (n - 1)
        i = int(pos)
        frac = pos - i
        if i >= n - 1:
            return values[-1]
        # Cosine interpolation for smooth transitions
        f = (1.0 - math.cos(frac * math.pi)) * 0.5
        f = f * correlation + frac * (1.0 - correlation)  # blend with linear
        return values[i] + (values[i + 1] - values[i]) * f

    return StrokeTexture(fn, name="grain")


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _smoothstep(t: float) -> float:
    """Smoothstep (Hermite interpolation).  Clamps to [0, 1]."""
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)
