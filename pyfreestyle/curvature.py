"""Discrete smooth-surface curvature estimates for NPR experiments."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .geom import Vec3, add, cross, dot, length, mul, normalize, sub
from .mesh import Mesh

EPSILON = 1.0e-10


@dataclass(frozen=True)
class PrincipalCurvature:
    vertex_index: int
    point: Vec3
    normal: Vec3
    max_value: float
    min_value: float
    max_direction: Vec3
    min_direction: Vec3


def _tangent_basis(normal: Vec3) -> tuple[Vec3, Vec3]:
    reference = (1.0, 0.0, 0.0) if abs(normal[0]) < 0.9 else (0.0, 1.0, 0.0)
    tangent_u = normalize(cross(normal, reference))
    tangent_v = normalize(cross(normal, tangent_u))
    return (tangent_u, tangent_v)


def _solve_linear_3x3(matrix: tuple[tuple[float, float, float], ...], vector: tuple[float, float, float]) -> tuple[float, float, float]:
    rows = [
        [matrix[0][0], matrix[0][1], matrix[0][2], vector[0]],
        [matrix[1][0], matrix[1][1], matrix[1][2], vector[1]],
        [matrix[2][0], matrix[2][1], matrix[2][2], vector[2]],
    ]

    for pivot_index in range(3):
        pivot_row = max(range(pivot_index, 3), key=lambda row_index: abs(rows[row_index][pivot_index]))
        if abs(rows[pivot_row][pivot_index]) <= EPSILON:
            raise ValueError("singular system")
        rows[pivot_index], rows[pivot_row] = rows[pivot_row], rows[pivot_index]

        pivot = rows[pivot_index][pivot_index]
        for column_index in range(pivot_index, 4):
            rows[pivot_index][column_index] /= pivot

        for row_index in range(3):
            if row_index == pivot_index:
                continue
            factor = rows[row_index][pivot_index]
            for column_index in range(pivot_index, 4):
                rows[row_index][column_index] -= factor * rows[pivot_index][column_index]

    return (rows[0][3], rows[1][3], rows[2][3])


def _dominant_eigenvector_2x2(a: float, b: float, c: float, eigenvalue: float) -> tuple[float, float]:
    if abs(b) > EPSILON:
        x = b
        y = eigenvalue - a
    elif a >= c:
        x, y = 1.0, 0.0
    else:
        x, y = 0.0, 1.0

    scale = math.hypot(x, y)
    if scale <= EPSILON:
        return (1.0, 0.0)
    return (x / scale, y / scale)


def _zero_curvature(vertex_index: int, mesh: Mesh) -> PrincipalCurvature:
    point = mesh.vertices[vertex_index]
    normal = mesh.vertex_normals[vertex_index]
    tangent_u, tangent_v = _tangent_basis(normal)
    return PrincipalCurvature(
        vertex_index=vertex_index,
        point=point,
        normal=normal,
        max_value=0.0,
        min_value=0.0,
        max_direction=tangent_u,
        min_direction=tangent_v,
    )


def estimate_principal_curvatures(mesh: Mesh) -> tuple[PrincipalCurvature, ...]:
    estimates: list[PrincipalCurvature] = []

    for vertex_index, point in enumerate(mesh.vertices):
        normal = mesh.vertex_normals[vertex_index]
        neighbors = mesh.vertex_neighbors[vertex_index]
        if len(neighbors) < 3:
            estimates.append(_zero_curvature(vertex_index, mesh))
            continue

        tangent_u, tangent_v = _tangent_basis(normal)
        ata = [[0.0, 0.0, 0.0] for _ in range(3)]
        atb = [0.0, 0.0, 0.0]
        usable_neighbors = 0

        for neighbor_index in neighbors:
            delta = sub(mesh.vertices[neighbor_index], point)
            normal_offset = dot(delta, normal)
            tangent_delta = sub(delta, mul(normal, normal_offset))

            x = dot(tangent_delta, tangent_u)
            y = dot(tangent_delta, tangent_v)
            if x * x + y * y <= EPSILON:
                continue

            row = (x * x, 2.0 * x * y, y * y)
            rhs = 2.0 * normal_offset
            usable_neighbors += 1

            for row_index in range(3):
                atb[row_index] += row[row_index] * rhs
                for column_index in range(3):
                    ata[row_index][column_index] += row[row_index] * row[column_index]

        if usable_neighbors < 3:
            estimates.append(_zero_curvature(vertex_index, mesh))
            continue

        try:
            a, b, c = _solve_linear_3x3(
                (
                    (ata[0][0], ata[0][1], ata[0][2]),
                    (ata[1][0], ata[1][1], ata[1][2]),
                    (ata[2][0], ata[2][1], ata[2][2]),
                ),
                (atb[0], atb[1], atb[2]),
            )
        except ValueError:
            estimates.append(_zero_curvature(vertex_index, mesh))
            continue

        trace = a + c
        discriminant = math.sqrt(max(0.0, (a - c) * (a - c) + 4.0 * b * b))
        max_value = 0.5 * (trace + discriminant)
        min_value = 0.5 * (trace - discriminant)

        axis_x, axis_y = _dominant_eigenvector_2x2(a, b, c, max_value)
        max_direction = normalize(add(mul(tangent_u, axis_x), mul(tangent_v, axis_y)))
        min_direction = normalize(cross(normal, max_direction))

        estimates.append(
            PrincipalCurvature(
                vertex_index=vertex_index,
                point=point,
                normal=normal,
                max_value=max_value,
                min_value=min_value,
                max_direction=max_direction,
                min_direction=min_direction,
            )
        )

    return tuple(estimates)


def directional_curvature(curvature: PrincipalCurvature, direction: Vec3) -> float:
    tangent_direction = sub(direction, mul(curvature.normal, dot(direction, curvature.normal)))
    if length(tangent_direction) <= EPSILON:
        return 0.0

    tangent_direction = normalize(tangent_direction)
    along_max = dot(tangent_direction, curvature.max_direction)
    along_min = dot(tangent_direction, curvature.min_direction)
    return (
        curvature.max_value * along_max * along_max
        + curvature.min_value * along_min * along_min
    )


def radial_curvature(curvature: PrincipalCurvature, view_direction: Vec3) -> float:
    return directional_curvature(curvature, view_direction)


# compute_vertex_curvatures is defined in winged_edge.py (canonical location).
