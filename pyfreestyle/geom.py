"""Small geometry helpers used by the Python Freestyle prototype."""

from __future__ import annotations

import math

Vec2 = tuple[float, float]
Vec3 = tuple[float, float, float]


def add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def mul(a: Vec3, scalar: float) -> Vec3:
    return (a[0] * scalar, a[1] * scalar, a[2] * scalar)


def dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def length(a: Vec3) -> float:
    return math.sqrt(dot(a, a))


def normalize(a: Vec3) -> Vec3:
    norm = length(a)
    if norm == 0.0:
        raise ValueError("cannot normalize a zero-length vector")
    return mul(a, 1.0 / norm)


def average(points: tuple[Vec3, ...]) -> Vec3:
    scale = 1.0 / float(len(points))
    total = (0.0, 0.0, 0.0)
    for point in points:
        total = add(total, point)
    return mul(total, scale)


def angle_degrees(a: Vec3, b: Vec3) -> float:
    cosine = dot(normalize(a), normalize(b))
    cosine = max(-1.0, min(1.0, cosine))
    return math.degrees(math.acos(cosine))
