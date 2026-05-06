"""Gradient noise for hand-drawn stroke jitter effects.

Mirrors the C++ geometry/Noise.h (Perlin-style turbulence).
"""

from __future__ import annotations

import math
import random

from .geom import Vec2


# Permutation table for gradient hashing
_PERM = list(range(256))
random.Random(0).shuffle(_PERM)
_PERM = _PERM + _PERM  # double for wrapping


def _grad(hash_val: int, x: float, y: float) -> float:
    """2D gradient from hash: one of 8 directions."""
    h = hash_val & 7
    u = x if h & 1 else -x  # was: h < 4 ? x : -x
    v = y if h & 3 else -y   # was: h < 2 || h > 5 ? y : -y
    return u + v


def _fade(t: float) -> float:
    """Smoothstep interpolation kernel."""
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _lerp(a: float, b: float, t: float) -> float:
    return a + t * (b - a)


def noise_2d(x: float, y: float) -> float:
    """2D Perlin noise, returns value in [-1, 1]."""
    xi = int(math.floor(x)) & 255
    yi = int(math.floor(y)) & 255

    xf = x - math.floor(x)
    yf = y - math.floor(y)

    u = _fade(xf)
    v = _fade(yf)

    # Hash corners
    aa = _PERM[_PERM[xi] + yi]
    ab = _PERM[_PERM[xi] + yi + 1]
    ba = _PERM[_PERM[xi + 1] + yi]
    bb = _PERM[_PERM[xi + 1] + yi + 1]

    return _lerp(
        _lerp(_grad(aa, xf, yf), _grad(ba, xf - 1, yf), u),
        _lerp(_grad(ab, xf, yf - 1), _grad(bb, xf - 1, yf - 1), u),
        v,
    )


def noise_1d(x: float) -> float:
    """1D Perlin noise, returns value in [-1, 1]."""
    xi = int(math.floor(x)) & 255
    xf = x - math.floor(x)
    u = _fade(xf)
    a = _PERM[xi]
    b = _PERM[xi + 1]
    return _lerp(_grad(a, xf, 0.0), _grad(b, xf - 1.0, 0.0), u)


def turbulence(x: float, octaves: int = 4) -> float:
    """1D turbulence (sum of octave-scaled noise), returns [-1, 1]."""
    val = 0.0
    amp = 1.0
    freq = 1.0
    total = 0.0
    for _ in range(octaves):
        val += amp * noise_1d(x * freq)
        total += amp
        amp *= 0.5
        freq *= 2.0
    return val / max(total, 1e-10)


def turbulent_offset(x: float, y: float, amplitude: float, octaves: int = 3) -> Vec2:
    """Return turbulent displacement (dx, dy) scaled by amplitude."""
    dx = turbulence(x * 0.1 + y * 0.7, octaves) * amplitude
    dy = turbulence(y * 0.1 + x * 0.7 + 100.0, octaves) * amplitude
    return (dx, dy)
