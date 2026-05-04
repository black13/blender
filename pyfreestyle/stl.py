"""Small STL readers for triangle-based mesh experiments."""

from __future__ import annotations

import os
import struct

from .mesh import Mesh

Facet = tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]


def _weld_vertex(
    vertex: tuple[float, float, float],
    *,
    tolerance: float,
    vertex_lookup: dict[tuple[int, int, int], int],
    vertices: list[tuple[float, float, float]],
) -> int:
    scale = 1.0 / tolerance
    key = (
        int(round(vertex[0] * scale)),
        int(round(vertex[1] * scale)),
        int(round(vertex[2] * scale)),
    )
    existing = vertex_lookup.get(key)
    if existing is not None:
        return existing

    index = len(vertices)
    vertex_lookup[key] = index
    vertices.append(vertex)
    return index


def mesh_from_facets(
    facets: tuple[Facet, ...],
    *,
    weld_tolerance: float = 1.0e-6,
) -> Mesh:
    vertices: list[tuple[float, float, float]] = []
    vertex_lookup: dict[tuple[int, int, int], int] = {}
    faces: list[tuple[int, int, int]] = []

    for facet in facets:
        face = tuple(
            _weld_vertex(vertex, tolerance=weld_tolerance, vertex_lookup=vertex_lookup, vertices=vertices)
            for vertex in facet
        )
        if len(set(face)) == 3:
            faces.append(face)

    return Mesh(vertices=tuple(vertices), faces=tuple(faces))


def _parse_ascii_stl(data: bytes) -> tuple[Facet, ...]:
    text = data.decode("utf-8")
    vertices: list[tuple[float, float, float]] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line.startswith("vertex"):
            continue
        _, x_value, y_value, z_value = line.split()
        vertices.append((float(x_value), float(y_value), float(z_value)))

    if not vertices or len(vertices) % 3 != 0:
        raise ValueError("invalid ASCII STL vertex layout")

    return tuple(
        (vertices[index], vertices[index + 1], vertices[index + 2])
        for index in range(0, len(vertices), 3)
    )


def _parse_binary_stl(data: bytes) -> tuple[Facet, ...]:
    if len(data) < 84:
        raise ValueError("binary STL is too short")

    facet_count = struct.unpack_from("<I", data, 80)[0]
    expected_size = 84 + (facet_count * 50)
    if len(data) != expected_size:
        raise ValueError("binary STL size does not match facet count")

    facets: list[Facet] = []
    offset = 84
    for _ in range(facet_count):
        values = struct.unpack_from("<12fH", data, offset)
        offset += 50
        facets.append(
            (
                (values[3], values[4], values[5]),
                (values[6], values[7], values[8]),
                (values[9], values[10], values[11]),
            )
        )

    return tuple(facets)


def mesh_from_stl_bytes(
    data: bytes,
    *,
    weld_tolerance: float = 1.0e-6,
) -> Mesh:
    if not data:
        raise ValueError("STL data is empty")

    stripped = data.lstrip()
    if stripped.startswith(b"solid"):
        try:
            return mesh_from_facets(_parse_ascii_stl(data), weld_tolerance=weld_tolerance)
        except (UnicodeDecodeError, ValueError):
            pass

    return mesh_from_facets(_parse_binary_stl(data), weld_tolerance=weld_tolerance)


def load_stl(path: os.PathLike[str] | str, *, weld_tolerance: float = 1.0e-6) -> Mesh:
    with open(path, "rb") as handle:
        return mesh_from_stl_bytes(handle.read(), weld_tolerance=weld_tolerance)
