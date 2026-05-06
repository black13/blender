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


def icosphere(
    *,
    radius: float = 1.0,
    subdivisions: int = 2,
) -> Mesh:
    """Icosphere: icosahedron base subdivided into all-triangle faces.

    Each subdivision level splits every triangle into 4 and projects new
    vertices onto the sphere surface.  Levels: 0=20 faces, 1=80, 2=320, 3=1280.
    """
    if subdivisions < 0:
        raise ValueError("subdivisions must be >= 0")

    phi = (1.0 + math.sqrt(5.0)) / 2.0  # golden ratio

    # Icosahedron: 12 vertices, 20 triangular faces
    raw: list[Vec3] = [
        (-1,  phi, 0), ( 1,  phi, 0), (-1, -phi, 0), ( 1, -phi, 0),
        (0, -1,  phi), (0,  1,  phi), (0, -1, -phi), (0,  1, -phi),
        ( phi, 0, -1), ( phi, 0,  1), (-phi, 0, -1), (-phi, 0,  1),
    ]

    def _norm(v: Vec3) -> Vec3:
        n = math.sqrt(v[0]*v[0] + v[1]*v[1] + v[2]*v[2])
        return (v[0]/n * radius, v[1]/n * radius, v[2]/n * radius)

    verts: list[Vec3] = [_norm(v) for v in raw]
    tris: list[tuple[int, int, int]] = [
        (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
        (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
        (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
        (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
    ]

    # Midpoint cache: edge (a,b) → new vertex index
    midpoint_cache: dict[tuple[int, int], int] = {}

    def _midpoint(a: int, b: int) -> int:
        key = (min(a, b), max(a, b))
        if key in midpoint_cache:
            return midpoint_cache[key]
        va, vb = verts[a], verts[b]
        mid: Vec3 = ((va[0]+vb[0])*0.5, (va[1]+vb[1])*0.5, (va[2]+vb[2])*0.5)
        idx = len(verts)
        verts.append(_norm(mid))
        midpoint_cache[key] = idx
        return idx

    for _ in range(subdivisions):
        next_tris: list[tuple[int, int, int]] = []
        for a, b, c in tris:
            ab = _midpoint(a, b)
            bc = _midpoint(b, c)
            ca = _midpoint(c, a)
            next_tris += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        tris = next_tris

    return Mesh(
        vertices=tuple(verts),
        faces=tuple(tris),
    )
