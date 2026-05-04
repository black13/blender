"""Procedural mesh builders for first-principles geometry experiments."""

from __future__ import annotations

import math

from .geom import Vec2, Vec3
from .mesh import Mesh


def regular_ngon(
    sides: int,
    *,
    radius: float = 1.0,
    center: Vec3 = (0.0, 0.0, 0.0),
    start_angle_radians: float = 0.0,
) -> Mesh:
    if sides < 3:
        raise ValueError("regular_ngon requires at least three sides")

    cx, cy, cz = center
    vertices = []
    for index in range(sides):
        angle = start_angle_radians + (2.0 * math.pi * index) / float(sides)
        vertices.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle), cz))

    return Mesh(vertices=tuple(vertices), faces=(tuple(range(sides)),))


def extrude_polygon(
    polygon: tuple[Vec2, ...],
    *,
    height: float,
    z_center: float = 0.0,
) -> Mesh:
    if len(polygon) < 3:
        raise ValueError("extrude_polygon requires at least three points")
    if height <= 0.0:
        raise ValueError("extrusion height must be positive")

    z_bottom = z_center - (0.5 * height)
    z_top = z_center + (0.5 * height)

    bottom_vertices = tuple((x, y, z_bottom) for x, y in polygon)
    top_vertices = tuple((x, y, z_top) for x, y in polygon)
    vertices = bottom_vertices + top_vertices

    count = len(polygon)
    faces = [tuple(range(count)), tuple(range((2 * count) - 1, count - 1, -1))]
    for index in range(count):
        next_index = (index + 1) % count
        faces.append((index, next_index, count + next_index, count + index))

    return Mesh(vertices=vertices, faces=tuple(faces))


def regular_prism(
    sides: int,
    *,
    radius: float = 1.0,
    height: float = 2.0,
    center: Vec3 = (0.0, 0.0, 0.0),
    start_angle_radians: float = 0.0,
) -> Mesh:
    if sides < 3:
        raise ValueError("regular_prism requires at least three sides")

    cx, cy, cz = center
    polygon = []
    for index in range(sides):
        angle = start_angle_radians + (2.0 * math.pi * index) / float(sides)
        polygon.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))

    return extrude_polygon(tuple(polygon), height=height, z_center=cz)


def hollow_prism(
    sides: int,
    *,
    outer_radius: float = 1.0,
    inner_radius: float = 0.5,
    height: float = 2.0,
    center: Vec3 = (0.0, 0.0, 0.0),
    start_angle_radians: float = 0.0,
) -> Mesh:
    if sides < 3:
        raise ValueError("hollow_prism requires at least three sides")
    if outer_radius <= 0.0:
        raise ValueError("outer_radius must be positive")
    if inner_radius <= 0.0 or inner_radius >= outer_radius:
        raise ValueError("inner_radius must be positive and smaller than outer_radius")
    if height <= 0.0:
        raise ValueError("height must be positive")

    cx, cy, cz = center
    z_bottom = cz - (0.5 * height)
    z_top = cz + (0.5 * height)

    outer_bottom = []
    inner_bottom = []
    outer_top = []
    inner_top = []

    for index in range(sides):
        angle = start_angle_radians + (2.0 * math.pi * index) / float(sides)
        outer_x = cx + outer_radius * math.cos(angle)
        outer_y = cy + outer_radius * math.sin(angle)
        inner_x = cx + inner_radius * math.cos(angle)
        inner_y = cy + inner_radius * math.sin(angle)
        outer_bottom.append((outer_x, outer_y, z_bottom))
        inner_bottom.append((inner_x, inner_y, z_bottom))
        outer_top.append((outer_x, outer_y, z_top))
        inner_top.append((inner_x, inner_y, z_top))

    vertices = tuple(outer_bottom + inner_bottom + outer_top + inner_top)

    outer_bottom_offset = 0
    inner_bottom_offset = sides
    outer_top_offset = 2 * sides
    inner_top_offset = 3 * sides

    faces = []
    for index in range(sides):
        next_index = (index + 1) % sides

        # Front cap band at z_bottom, facing the camera in the default front view.
        faces.append(
            (
                outer_bottom_offset + index,
                outer_bottom_offset + next_index,
                inner_bottom_offset + next_index,
                inner_bottom_offset + index,
            )
        )

        # Back cap band with reversed winding to face away from the camera.
        faces.append(
            (
                inner_top_offset + index,
                inner_top_offset + next_index,
                outer_top_offset + next_index,
                outer_top_offset + index,
            )
        )

        # Outer wall.
        faces.append(
            (
                outer_bottom_offset + index,
                outer_bottom_offset + next_index,
                outer_top_offset + next_index,
                outer_top_offset + index,
            )
        )

        # Inner wall; winding is reversed so the solid's outward normal points into the hole.
        faces.append(
            (
                inner_bottom_offset + next_index,
                inner_bottom_offset + index,
                inner_top_offset + index,
                inner_top_offset + next_index,
            )
        )

    return Mesh(vertices=vertices, faces=tuple(faces))


def cylinder(
    *,
    segments: int = 32,
    radius: float = 1.0,
    height: float = 2.0,
    center: Vec3 = (0.0, 0.0, 0.0),
    start_angle_radians: float = 0.0,
) -> Mesh:
    return regular_prism(
        segments,
        radius=radius,
        height=height,
        center=center,
        start_angle_radians=start_angle_radians,
    )
