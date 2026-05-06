"""Uniform voxel grid for ray-cast visibility queries.

The grid partitions the mesh bounding box into equal-sized cells, each
storing a list of triangle indices.  Ray traversal uses a DDA (digital
differential analyzer) to step through cells along the ray.

Mirrors the original Freestyle Grid class in ViewMapBuilder.cpp.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import NamedTuple

from .geom import Vec3, add, cross, dot, length, mul, normalize, sub
from .winged_edge import WingedEdge

EPSILON = 1.0e-10


class Triangle(NamedTuple):
    v0: Vec3
    v1: Vec3
    v2: Vec3
    normal: Vec3


def _face_normal(v0: Vec3, v1: Vec3, v2: Vec3) -> Vec3:
    return normalize(cross(sub(v1, v0), sub(v2, v0)))


def triangulate_winged_edge(we: WingedEdge) -> list[Triangle]:
    """Convert all faces in the winged-edge to triangles (fan triangulation).

    For an n-gon face with vertices [a, b, c, d, ...], produces
    triangles (a,b,c), (a,c,d), (a,d,e), ...
    """
    triangles: list[Triangle] = []
    shape = we.shape
    for face in shape.faces:
        vids = face.vertex_ids
        if len(vids) < 3:
            continue
        v0 = shape.vertices[vids[0]].position
        for i in range(1, len(vids) - 1):
            v1 = shape.vertices[vids[i]].position
            v2 = shape.vertices[vids[i + 1]].position
            triangles.append(Triangle(v0, v1, v2, _face_normal(v0, v1, v2)))
    return triangles


def ray_triangle_intersect(
    origin: Vec3,
    direction: Vec3,
    v0: Vec3,
    v1: Vec3,
    v2: Vec3,
) -> float | None:
    """Möller–Trumbore ray-triangle intersection.

    Returns the t parameter along the ray (origin + t * direction)
    where the intersection occurs, or None if there is no intersection
    with t > 0.
    """
    edge1 = sub(v1, v0)
    edge2 = sub(v2, v0)
    h = cross(direction, edge2)
    a = dot(edge1, h)

    if -EPSILON < a < EPSILON:
        return None  # ray parallel to triangle

    f = 1.0 / a
    s = sub(origin, v0)
    u = f * dot(s, h)
    if u < 0.0 or u > 1.0:
        return None

    q = cross(s, edge1)
    v = f * dot(direction, q)
    if v < 0.0 or u + v > 1.0:
        return None

    t = f * dot(edge2, q)
    return t if t > EPSILON else None


class Grid:
    """Uniform voxel grid for spatial acceleration of ray-triangle tests.

    Each cell stores a list of triangle indices.  Ray traversal steps
    through cells using a DDA algorithm and tests only the triangles
    in visited cells.
    """

    def __init__(
        self,
        triangles: list[Triangle],
        cell_size: float | None = None,
    ) -> None:
        self._triangles = triangles
        if not triangles:
            self._cells: tuple[tuple[int, ...], ...] = ()
            self._nx = self._ny = self._nz = 0
            self._cell_size = 1.0
            self._origin = (0.0, 0.0, 0.0)
            return

        # Compute bounding box
        xs = [t.v0[0] for t in triangles] + [t.v1[0] for t in triangles] + [t.v2[0] for t in triangles]
        ys = [t.v0[1] for t in triangles] + [t.v1[1] for t in triangles] + [t.v2[1] for t in triangles]
        zs = [t.v0[2] for t in triangles] + [t.v1[2] for t in triangles] + [t.v2[2] for t in triangles]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        min_z, max_z = min(zs), max(zs)

        # Pad the bbox slightly
        pad = 0.001
        min_x -= pad
        min_y -= pad
        min_z -= pad
        max_x += pad
        max_y += pad
        max_z += pad

        self._origin = (min_x, min_y, min_z)

        # Choose cell size: roughly cube_root(n_triangles) subdivisions
        if cell_size is None:
            volume = (max_x - min_x) * (max_y - min_y) * (max_z - min_z)
            if volume <= 0.0:
                cell_size = 1.0
            else:
                avg_size = volume ** (1.0 / 3.0)
                n = max(1, int(len(triangles) ** (1.0 / 3.0)))
                cell_size = avg_size / max(1.0, float(n))

        self._cell_size = max(cell_size, 0.001)

        dx = max_x - min_x
        dy = max_y - min_y
        dz = max_z - min_z

        self._nx = max(1, int(math.ceil(dx / self._cell_size)))
        self._ny = max(1, int(math.ceil(dy / self._cell_size)))
        self._nz = max(1, int(math.ceil(dz / self._cell_size)))

        # Populate cells
        cell_lists: list[list[int]] = [[] for _ in range(self._nx * self._ny * self._nz)]

        for tri_idx, tri in enumerate(triangles):
            # Compute triangle AABB in cell coordinates
            tri_min_x = min(tri.v0[0], tri.v1[0], tri.v2[0])
            tri_max_x = max(tri.v0[0], tri.v1[0], tri.v2[0])
            tri_min_y = min(tri.v0[1], tri.v1[1], tri.v2[1])
            tri_max_y = max(tri.v0[1], tri.v1[1], tri.v2[1])
            tri_min_z = min(tri.v0[2], tri.v1[2], tri.v2[2])
            tri_max_z = max(tri.v0[2], tri.v1[2], tri.v2[2])

            cx_min = max(0, int((tri_min_x - min_x) / self._cell_size))
            cx_max = min(self._nx - 1, int((tri_max_x - min_x) / self._cell_size))
            cy_min = max(0, int((tri_min_y - min_y) / self._cell_size))
            cy_max = min(self._ny - 1, int((tri_max_y - min_y) / self._cell_size))
            cz_min = max(0, int((tri_min_z - min_z) / self._cell_size))
            cz_max = min(self._nz - 1, int((tri_max_z - min_z) / self._cell_size))

            for cz in range(cz_min, cz_max + 1):
                for cy in range(cy_min, cy_max + 1):
                    for cx in range(cx_min, cx_max + 1):
                        idx = cz * self._ny * self._nx + cy * self._nx + cx
                        cell_lists[idx].append(tri_idx)

        self._cells = tuple(tuple(cell) for cell in cell_lists)

    def _cell_index(self, cx: int, cy: int, cz: int) -> int | None:
        if 0 <= cx < self._nx and 0 <= cy < self._ny and 0 <= cz < self._nz:
            return cz * self._ny * self._nx + cy * self._nx + cx
        return None

    def ray_cast(self, origin: Vec3, direction: Vec3, max_t: float) -> list[tuple[float, int]]:
        """Cast a ray through the grid and return all triangle intersections.

        Returns a list of (t, triangle_index) tuples sorted by t.

        Uses a DDA (Amanatides-Woo) grid traversal.
        """
        if not self._triangles:
            return []

        # Normalize direction
        dir_len = length(direction)
        if dir_len < EPSILON:
            return []
        dir_x, dir_y, dir_z = direction[0] / dir_len, direction[1] / dir_len, direction[2] / dir_len

        ox, oy, oz = origin

        # Find the entry cell
        if self._point_in_grid(origin):
            cx = int((ox - self._origin[0]) / self._cell_size)
            cy = int((oy - self._origin[1]) / self._cell_size)
            cz = int((oz - self._origin[2]) / self._cell_size)
            cx = max(0, min(self._nx - 1, cx))
            cy = max(0, min(self._ny - 1, cy))
            cz = max(0, min(self._nz - 1, cz))
            t_entry = 0.0
        else:
            # Find where the ray enters the grid
            t_entry = 0.0
            for axis in range(3):
                if dir_len > EPSILON:
                    d = (dir_x, dir_y, dir_z)[axis]
                    if abs(d) > EPSILON:
                        t0 = (self._origin[axis] - origin[axis]) / d
                        t1 = (self._origin[axis] + (self._nx, self._ny, self._nz)[axis] * self._cell_size - origin[axis]) / d
                        t_near = min(t0, t1)
                        if t_near > t_entry:
                            t_entry = t_near
            t_entry = max(0.0, t_entry)
            if t_entry > max_t:
                return []

            px = ox + dir_x * (t_entry + EPSILON)
            py = oy + dir_y * (t_entry + EPSILON)
            pz = oz + dir_z * (t_entry + EPSILON)
            cx = int((px - self._origin[0]) / self._cell_size)
            cy = int((py - self._origin[1]) / self._cell_size)
            cz = int((pz - self._origin[2]) / self._cell_size)
            cx = max(0, min(self._nx - 1, cx))
            cy = max(0, min(self._ny - 1, cy))
            cz = max(0, min(self._nz - 1, cz))

        # Step deltas
        step_x = 1 if dir_x > 0 else -1 if dir_x < 0 else 0
        step_y = 1 if dir_y > 0 else -1 if dir_y < 0 else 0
        step_z = 1 if dir_z > 0 else -1 if dir_z < 0 else 0

        # Distance to next cell boundary in each axis
        def _next_boundary(coord: int, step: int) -> float:
            if step > 0:
                return self._origin[0] + (coord + 1) * self._cell_size
            return self._origin[0] + coord * self._cell_size

        t_max_x = (_next_boundary(cx, step_x) - ox) / dir_x if abs(dir_x) > EPSILON else float("inf")
        t_max_y = (_next_boundary(cy, step_y) - oy) / dir_y if abs(dir_y) > EPSILON else float("inf")
        t_max_z = (_next_boundary(cz, step_z) - oz) / dir_z if abs(dir_z) > EPSILON else float("inf")

        t_delta_x = self._cell_size / abs(dir_x) if abs(dir_x) > EPSILON else float("inf")
        t_delta_y = self._cell_size / abs(dir_y) if abs(dir_y) > EPSILON else float("inf")
        t_delta_z = self._cell_size / abs(dir_z) if abs(dir_z) > EPSILON else float("inf")

        results: list[tuple[float, int]] = []
        visited_cells: set[int] = set()
        tested_tris: set[int] = set()  # prevent double-counting tris that span cells
        current_t = t_entry

        while current_t < max_t:
            ci = self._cell_index(cx, cy, cz)
            if ci is None:
                break

            if ci not in visited_cells:
                visited_cells.add(ci)
                for tri_idx in self._cells[ci]:
                    if tri_idx in tested_tris:
                        continue
                    tested_tris.add(tri_idx)
                    tri = self._triangles[tri_idx]
                    t = ray_triangle_intersect(
                        origin, (dir_x, dir_y, dir_z),
                        tri.v0, tri.v1, tri.v2,
                    )
                    if t is not None and 0.0 < t < max_t:
                        results.append((t, tri_idx))

            # Step to next cell
            if t_max_x < t_max_y:
                if t_max_x < t_max_z:
                    cx += step_x
                    current_t = t_max_x
                    t_max_x += t_delta_x
                else:
                    cz += step_z
                    current_t = t_max_z
                    t_max_z += t_delta_z
            else:
                if t_max_y < t_max_z:
                    cy += step_y
                    current_t = t_max_y
                    t_max_y += t_delta_y
                else:
                    cz += step_z
                    current_t = t_max_z
                    t_max_z += t_delta_z

        results.sort(key=lambda x: x[0])
        return results

    def _point_in_grid(self, p: Vec3) -> bool:
        return (
            self._origin[0] <= p[0] <= self._origin[0] + self._nx * self._cell_size
            and self._origin[1] <= p[1] <= self._origin[1] + self._ny * self._cell_size
            and self._origin[2] <= p[2] <= self._origin[2] + self._nz * self._cell_size
        )

    @property
    def cell_count(self) -> int:
        return self._nx * self._ny * self._nz

    @property
    def triangle_count(self) -> int:
        return len(self._triangles)
