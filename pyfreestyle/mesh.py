"""Mesh topology and derived face/edge information."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from .geom import Vec3, add, average, cross, length, normalize, sub

EdgeKey = tuple[int, int]
FaceIndices = tuple[int, ...]


def canonical_edge(a: int, b: int) -> EdgeKey:
    return (a, b) if a < b else (b, a)


@dataclass(frozen=True)
class EdgeTopology:
    key: EdgeKey
    vertices: EdgeKey
    faces: FaceIndices
    marked: bool


@dataclass(frozen=True)
class Mesh:
    vertices: tuple[Vec3, ...]
    faces: tuple[FaceIndices, ...]
    edge_marks: frozenset[EdgeKey] = frozenset()

    def __post_init__(self) -> None:
        if not self.vertices:
            raise ValueError("mesh must contain vertices")
        if not self.faces:
            raise ValueError("mesh must contain faces")
        for face in self.faces:
            if len(face) < 3:
                raise ValueError("every face must have at least three vertices")

    def face_vertices(self, face_index: int) -> tuple[Vec3, ...]:
        return tuple(self.vertices[index] for index in self.faces[face_index])

    @cached_property
    def vertex_faces(self) -> tuple[tuple[int, ...], ...]:
        adjacency: list[list[int]] = [[] for _ in self.vertices]
        for face_index, face in enumerate(self.faces):
            for vertex_index in face:
                adjacency[vertex_index].append(face_index)
        return tuple(tuple(face_indices) for face_indices in adjacency)

    @cached_property
    def vertex_neighbors(self) -> tuple[tuple[int, ...], ...]:
        adjacency: list[set[int]] = [set() for _ in self.vertices]
        for face in self.faces:
            for offset, start in enumerate(face):
                end = face[(offset + 1) % len(face)]
                adjacency[start].add(end)
                adjacency[end].add(start)
        return tuple(tuple(sorted(neighbors)) for neighbors in adjacency)

    @cached_property
    def face_normals(self) -> tuple[Vec3, ...]:
        normals: list[Vec3] = []
        for face in self.faces:
            a, b, c = (self.vertices[face[0]], self.vertices[face[1]], self.vertices[face[2]])
            ab = sub(b, a)
            ac = sub(c, a)
            normals.append(normalize(cross(ab, ac)))
        return tuple(normals)

    @cached_property
    def face_centers(self) -> tuple[Vec3, ...]:
        return tuple(average(self.face_vertices(face_index)) for face_index in range(len(self.faces)))

    @cached_property
    def vertex_normals(self) -> tuple[Vec3, ...]:
        normals: list[Vec3] = []
        for face_indices in self.vertex_faces:
            normal_sum = (0.0, 0.0, 0.0)
            for face_index in face_indices:
                normal_sum = add(normal_sum, self.face_normals[face_index])
            if length(normal_sum) == 0.0:
                normals.append(self.face_normals[face_indices[0]])
            else:
                normals.append(normalize(normal_sum))
        return tuple(normals)

    @cached_property
    def edges(self) -> tuple[EdgeTopology, ...]:
        adjacency: dict[EdgeKey, list[int]] = {}
        for face_index, face in enumerate(self.faces):
            for offset, start in enumerate(face):
                end = face[(offset + 1) % len(face)]
                key = canonical_edge(start, end)
                adjacency.setdefault(key, []).append(face_index)

        edges: list[EdgeTopology] = []
        for key, faces in sorted(adjacency.items()):
            edges.append(
                EdgeTopology(
                    key=key,
                    vertices=key,
                    faces=tuple(faces),
                    marked=key in self.edge_marks,
                )
            )
        return tuple(edges)
