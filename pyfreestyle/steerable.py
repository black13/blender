"""Steerable ViewMap — direction-dependent edge selection.

Mirrors the C++ SteerableViewMap/SteerableViewMap.h pattern:
Buckets ViewEdges by their 2D edge normal direction so styles can
asymmetrically treat edges (e.g. "thick lines on the left, thin on the right").
"""

from __future__ import annotations

import math

from .view_map import ViewEdge, ViewMap


class SteerableViewMap:
    """Classify ViewEdges by their screen-space edge normal direction.

    The edge normal is computed from the projected 2D direction of each
    ViewEdge's first FEdge, rotated 90° CW.  Edges are soft-assigned to
    N direction buckets using cosine-weight falloff.

    Args:
        num_directions: Number of direction buckets (default 4: N/E/S/W).
    """

    def __init__(self, view_map: ViewMap, num_directions: int = 4) -> None:
        if num_directions < 2:
            raise ValueError("num_directions must be >= 2")
        self.num_directions = num_directions
        self._weights: dict[int, tuple[float, ...]] = {}
        self._best: dict[int, int] = {}
        self._build(view_map)

    def _build(self, view_map: ViewMap) -> None:
        """Classify all ViewEdges in the map."""
        for ve in view_map.view_edges:
            fe = view_map.fedges[ve.edge_a]
            sv_a = view_map.svertices[fe.vertex_a]
            sv_b = view_map.svertices[fe.vertex_b]
            dx = sv_b.point_2d[0] - sv_a.point_2d[0]
            dy = sv_b.point_2d[1] - sv_a.point_2d[1]

            # Edge normal: rotate tangent 90° CW → (-dy, dx)
            # Angle of the normal (pointing outward from the surface)
            angle = math.atan2(dx, -dy)  # atan2 of normal vector
            # Normalize to [0, 2π)
            if angle < 0:
                angle += 2.0 * math.pi

            # Soft assignment: cosine-weight to nearest direction centers
            angle_step = 2.0 * math.pi / self.num_directions
            weights: list[float] = []
            best_dir = 0
            best_w = -1.0
            for d in range(self.num_directions):
                center = d * angle_step
                delta = angle - center
                # Cosine falloff: max when aligned, near-zero at >90° off
                w = max(0.0, math.cos(delta))
                weights.append(w)
                if w > best_w:
                    best_w = w
                    best_dir = d

            total = sum(weights)
            if total > 1e-10:
                weights = [w / total for w in weights]

            self._weights[ve.id] = tuple(weights)
            self._best[ve.id] = best_dir

    def best_direction(self, ve_id: int) -> int:
        """Return the primary direction bucket for a ViewEdge."""
        return self._best.get(ve_id, 0)

    def weights(self, ve_id: int) -> tuple[float, ...]:
        """Return soft weights [0..1] for every direction bucket."""
        return self._weights.get(ve_id, (0.0,) * self.num_directions)

    def direction_name(self, direction: int) -> str:
        """Human-readable name for a direction bucket."""
        dirs = ["N", "E", "S", "W"] if self.num_directions == 4 else ["U", "R", "D", "L"]
        if self.num_directions == 8:
            dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
        return dirs[direction % self.num_directions]
