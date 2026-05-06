"""Cubic Bezier curve fitting — mirrors the C++ Bezier / FitCurve classes.

FitCurve implements Philip J. Schneider's algorithm from
"An Algorithm for Automatically Fitting Digitized Curves"
(Graphics Gems, Academic Press, 1990).
"""

from __future__ import annotations

import math

from .geom import Vec2


# ---------------------------------------------------------------------------
# Cubic Bezier segment
# ---------------------------------------------------------------------------


class BezierSegment:
    """A cubic Bezier curve with 4 control points."""

    __slots__ = ('p0', 'p1', 'p2', 'p3')

    def __init__(self, p0: Vec2, p1: Vec2, p2: Vec2, p3: Vec2) -> None:
        self.p0 = p0
        self.p1 = p1
        self.p2 = p2
        self.p3 = p3

    def point_at(self, t: float) -> Vec2:
        """Evaluate the Bezier at parameter t (de Casteljau)."""
        mt = 1.0 - t
        mt2 = mt * mt
        mt3 = mt2 * mt
        t2 = t * t
        t3 = t2 * t
        return (
            mt3 * self.p0[0] + 3.0 * mt2 * t * self.p1[0] + 3.0 * mt * t2 * self.p2[0] + t3 * self.p3[0],
            mt3 * self.p0[1] + 3.0 * mt2 * t * self.p1[1] + 3.0 * mt * t2 * self.p2[1] + t3 * self.p3[1],
        )

    def tangent_at(self, t: float) -> Vec2:
        """Tangent vector at parameter t (not normalized)."""
        mt = 1.0 - t
        return (
            3.0 * mt * mt * (self.p1[0] - self.p0[0])
            + 6.0 * mt * t * (self.p2[0] - self.p1[0])
            + 3.0 * t * t * (self.p3[0] - self.p2[0]),
            3.0 * mt * mt * (self.p1[1] - self.p0[1])
            + 6.0 * mt * t * (self.p2[1] - self.p1[1])
            + 3.0 * t * t * (self.p3[1] - self.p2[1]),
        )

    def build(self, num_segments: int = 32) -> list[Vec2]:
        """Subdivide into num_segments polyline vertices."""
        verts: list[Vec2] = []
        for i in range(num_segments + 1):
            t = i / num_segments
            verts.append(self.point_at(t))
        return verts

    def __len__(self) -> int:
        return 4


# ---------------------------------------------------------------------------
# Schneider FitCurve algorithm
# ---------------------------------------------------------------------------


def _chord_length_parameterize(points: list[Vec2]) -> list[float]:
    """Assign parameter t to each point using chord-length parameterization."""
    n = len(points) - 1
    u = [0.0]
    for i in range(n):
        dx = points[i + 1][0] - points[i][0]
        dy = points[i + 1][1] - points[i][1]
        u.append(u[-1] + math.hypot(dx, dy))
    total = u[-1]
    if total < 1e-10:
        return [i / max(n, 1) for i in range(len(points))]
    return [val / total for val in u]


def _bezier_error(points: list[Vec2], bez: BezierSegment, u: list[float]) -> tuple[float, int]:
    """Return (max_distance, index_of_max) from points to the Bezier curve."""
    max_dist_sq = 0.0
    split_idx = 0
    for i, p in enumerate(points):
        q = bez.point_at(u[i])
        dx = p[0] - q[0]
        dy = p[1] - q[1]
        d2 = dx * dx + dy * dy
        if d2 > max_dist_sq:
            max_dist_sq = d2
            split_idx = i
    return math.sqrt(max_dist_sq), split_idx


def _newton_raphson_root_find(points: list[Vec2], bez: BezierSegment, u: list[float]) -> list[float]:
    """Improve parameterization using Newton-Raphson iterations."""
    n = len(points)
    new_u = list(u)
    for i in range(n):
        if i == 0 or i == n - 1:
            continue
        for _ in range(4):
            p = bez.point_at(new_u[i])
            dp = bez.tangent_at(new_u[i])
            # Second derivative
            mt = 1.0 - new_u[i]
            d2p_x = 6.0 * mt * (self_p2x := bez.p2[0] - 2.0 * bez.p1[0] + bez.p0[0]) + 6.0 * new_u[i] * (bez.p3[0] - 2.0 * bez.p2[0] + bez.p1[0])
            d2p_y = 6.0 * mt * (bez.p2[1] - 2.0 * bez.p1[1] + bez.p0[1]) + 6.0 * new_u[i] * (bez.p3[1] - 2.0 * bez.p2[1] + bez.p1[1])
            num = dp[0] * (points[i][0] - p[0]) + dp[1] * (points[i][1] - p[1])
            den = dp[0] * dp[0] + dp[1] * dp[1] + (points[i][0] - p[0]) * d2p_x + (points[i][1] - p[1]) * d2p_y
            if abs(den) > 1e-12:
                new_u[i] += num / den
                new_u[i] = max(0.0, min(1.0, new_u[i]))
    return new_u


def _generate_bezier(points: list[Vec2], u: list[Vec2], left_tangent: Vec2, right_tangent: Vec2) -> BezierSegment:
    """Fit a single cubic Bezier given endpoints and tangents."""
    n = len(points) - 1
    # Build the parameterization matrix for P1 and P2 control points
    # Uses the method from Schneider (1990) Section 4.
    bez_p0 = points[0]
    bez_p3 = points[-1]

    # Compute A matrix entries
    a11 = 0.0
    a12 = 0.0
    a21 = 0.0
    a22 = 0.0
    bx = 0.0
    by = 0.0

    for i in range(1, n):
        t = u[i]
        mt = 1.0 - t
        # Bernstein basis values
        b1 = 3.0 * mt * mt * t  # coefficient for P1
        b2 = 3.0 * mt * t * t   # coefficient for P2

        a11 += b1 * b1
        a12 += b1 * b2
        a22 += b2 * b2

        # RHS: point - (P0 * (1-t)³ + P3 * t³)
        c0 = mt * mt * mt
        c3 = t * t * t
        rx = points[i][0] - (c0 * bez_p0[0] + c3 * bez_p3[0])
        ry = points[i][1] - (c0 * bez_p0[1] + c3 * bez_p3[1])

        bx += b1 * rx
        by += b1 * ry

    # Account for tangent constraints at endpoints
    alpha_l = 3.0 * left_tangent[0]
    alpha_r = 3.0 * right_tangent[0]
    beta_l  = 3.0 * left_tangent[1]
    beta_r  = 3.0 * right_tangent[1]

    det = a11 * a22 - a12 * a12
    if abs(det) < 1e-12:
        # Degenerate: P1 = P0 + left_tangent, P2 = P3 - right_tangent
        # Use simple chord-based fallback
        chord = math.hypot(bez_p3[0] - bez_p0[0], bez_p3[1] - bez_p0[1]) / 3.0
        p1 = (bez_p0[0] + left_tangent[0] * chord, bez_p0[1] + left_tangent[1] * chord)
        p2 = (bez_p3[0] - right_tangent[0] * chord, bez_p3[1] - right_tangent[1] * chord)
    else:
        cx = bx - a11 * alpha_l - a12 * alpha_r
        cy = by - a11 * beta_l  - a12 * beta_r
        dx = bx - a12 * alpha_l - a22 * alpha_r
        dy = by - a12 * beta_l  - a22 * beta_r

        a1 = (cx * a22 - dx * a12) / det
        a2 = (dx * a11 - cx * a12) / det

        p1 = (alpha_l + a1 * left_tangent[0],  beta_l + a1 * left_tangent[1])
        p2 = (alpha_r + a2 * right_tangent[0], beta_r + a2 * right_tangent[1])

    return BezierSegment(bez_p0, p1, p2, bez_p3)


def fit_curves(
    points: list[Vec2],
    error_tolerance: float = 2.0,
) -> list[BezierSegment]:
    """Fit cubic Bezier curves to a polyline (Schneider algorithm).

    Args:
        points: The polyline points to fit.
        error_tolerance: Maximum allowed distance from any point to the curve,
            in the same units as the points.

    Returns:
        A list of BezierSegment objects that approximate the polyline.
    """
    n = len(points)
    if n < 2:
        return []

    # Compute endpoint tangents
    left_tangent = (
        points[1][0] - points[0][0],
        points[1][1] - points[0][1],
    )
    lt_len = math.hypot(left_tangent[0], left_tangent[1])
    if lt_len > 1e-10:
        left_tangent = (left_tangent[0] / lt_len, left_tangent[1] / lt_len)
    else:
        left_tangent = (1.0, 0.0)

    right_tangent = (
        points[-1][0] - points[-2][0],
        points[-1][1] - points[-2][1],
    )
    rt_len = math.hypot(right_tangent[0], right_tangent[1])
    if rt_len > 1e-10:
        right_tangent = (right_tangent[0] / rt_len, right_tangent[1] / rt_len)
    else:
        right_tangent = (-1.0, 0.0)

    return _fit_cubic(points, 0, n - 1, left_tangent, right_tangent, error_tolerance)


def _fit_cubic(
    points: list[Vec2],
    first: int,
    last: int,
    left_tangent: Vec2,
    right_tangent: Vec2,
    error_tolerance: float,
) -> list[BezierSegment]:
    """Recursive cubic Bezier fitting (Schneider algorithm)."""
    n = last - first + 1
    if n < 2:
        return []

    if n == 2:
        # Two points: create a straight line Bezier
        p0 = points[first]
        p3 = points[last]
        d = math.hypot(p3[0] - p0[0], p3[1] - p0[1]) / 3.0
        p1 = (p0[0] + left_tangent[0] * d,  p0[1] + left_tangent[1] * d)
        p2 = (p3[0] - right_tangent[0] * d, p3[1] - right_tangent[1] * d)
        return [BezierSegment(p0, p1, p2, p3)]

    # Try fitting a single Bezier
    sub = points[first:last + 1]
    u = _chord_length_parameterize(sub)
    bez = _generate_bezier(sub, u, left_tangent, right_tangent)

    max_err, split = _bezier_error(sub, bez, u)
    if max_err <= error_tolerance:
        # Newton-Raphson refinement, then return
        refined_u = _newton_raphson_root_find(sub, bez, u)
        bez = _generate_bezier(sub, refined_u, left_tangent, right_tangent)
        return [bez]

    # Split at point of maximum error
    if split <= 1:
        split = 2
    if split >= n - 1:
        split = n - 2

    # Compute center tangent at split point
    center = points[first + split]
    prev = points[first + split - 1] if split > 1 else points[first]
    next_pt = points[first + split + 1] if split < n - 1 else points[last]
    ct_x = (center[0] - prev[0]) + (next_pt[0] - center[0])
    ct_y = (center[1] - prev[1]) + (next_pt[1] - center[1])
    ct_len = math.hypot(ct_x, ct_y)
    if ct_len > 1e-10:
        center_tangent = (ct_x / ct_len, ct_y / ct_len)
    else:
        center_tangent = (1.0, 0.0)

    left_beziers = _fit_cubic(
        points, first, first + split,
        left_tangent, center_tangent, error_tolerance,
    )
    right_beziers = _fit_cubic(
        points, first + split, last,
        (-center_tangent[0], -center_tangent[1]), right_tangent, error_tolerance,
    )
    return left_beziers + right_beziers
