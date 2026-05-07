"""Geometry-first visible-surface and silhouette baseline.

This module defines a small "ground truth" layer that sits below styling:

1. visible facets are computed first
2. the silhouette is derived as the boundary of that visible-facet set
3. any later crease, sketch, or engraving logic should build on top
"""

from __future__ import annotations

from dataclasses import dataclass

from .camera import Camera
from .chaining import Chain, chain_feature_edges
from .features import FeatureEdge
from .mesh import EdgeKey, Mesh
from .pdf import face_visibility


@dataclass(frozen=True)
class GeometryTruth:
    mesh: Mesh
    camera: Camera
    face_qi: tuple[tuple[int, int], ...]
    front_facing_faces: tuple[int, ...]
    visible_faces: tuple[int, ...]
    hidden_front_facing_faces: tuple[int, ...]
    silhouette_edges: tuple[FeatureEdge, ...]
    border_edges: tuple[FeatureEdge, ...]
    boundary_edges: tuple[FeatureEdge, ...]
    silhouette_chains: tuple[Chain, ...]

    @property
    def face_qi_map(self) -> dict[int, int]:
        return dict(self.face_qi)

    @property
    def silhouette_edge_keys(self) -> tuple[EdgeKey, ...]:
        return tuple(edge.key for edge in self.silhouette_edges)

    @property
    def border_edge_keys(self) -> tuple[EdgeKey, ...]:
        return tuple(edge.key for edge in self.border_edges)

    @property
    def boundary_edge_keys(self) -> tuple[EdgeKey, ...]:
        return tuple(edge.key for edge in self.boundary_edges)


@dataclass(frozen=True)
class GeometryChecks:
    has_visible_faces: bool
    silhouette_vertex_degrees: tuple[tuple[int, int], ...]
    dangling_silhouette_vertices: tuple[int, ...]
    branching_silhouette_vertices: tuple[int, ...]
    closed_silhouette_chains: int
    open_silhouette_chains: int


def _feature_edge(mesh: Mesh, edge, *, kind: str) -> FeatureEdge:
    point_a = mesh.vertices[edge.vertices[0]]
    point_b = mesh.vertices[edge.vertices[1]]
    return FeatureEdge(
        key=edge.key,
        vertices=edge.vertices,
        points=(point_a, point_b),
        adjacent_faces=edge.faces,
        kinds=frozenset({kind}),
    )


def compute_geometry_truth(
    mesh: Mesh,
    camera: Camera,
    *,
    grid_cell_size: float | None = None,
) -> GeometryTruth:
    """Compute the visible-surface baseline for a mesh and camera.

    `face_visibility()` gives a conservative front-facing visibility test at
    face centroids. The silhouette is then defined as the set of mesh edges
    bordering exactly one visible face. Open borders are tracked separately.
    """
    face_qi_map = face_visibility(mesh, camera, grid_cell_size=grid_cell_size)
    front_facing_faces = tuple(sorted(face_qi_map))
    visible_faces = tuple(face_id for face_id in front_facing_faces if face_qi_map[face_id] == 0)
    hidden_front_facing_faces = tuple(
        face_id for face_id in front_facing_faces if face_qi_map[face_id] > 0
    )
    visible_set = set(visible_faces)

    silhouette_edges: list[FeatureEdge] = []
    border_edges: list[FeatureEdge] = []
    boundary_edges: list[FeatureEdge] = []

    for edge in mesh.edges:
        visible_adjacent_faces = tuple(face_id for face_id in edge.faces if face_id in visible_set)

        if len(edge.faces) == 1:
            if visible_adjacent_faces:
                feature = _feature_edge(mesh, edge, kind="border")
                border_edges.append(feature)
                boundary_edges.append(feature)
            continue

        if len(visible_adjacent_faces) == 1:
            feature = _feature_edge(mesh, edge, kind="silhouette")
            silhouette_edges.append(feature)
            boundary_edges.append(feature)

    silhouette_chains = tuple(chain_feature_edges(silhouette_edges))

    return GeometryTruth(
        mesh=mesh,
        camera=camera,
        face_qi=tuple(sorted(face_qi_map.items())),
        front_facing_faces=front_facing_faces,
        visible_faces=visible_faces,
        hidden_front_facing_faces=hidden_front_facing_faces,
        silhouette_edges=tuple(silhouette_edges),
        border_edges=tuple(border_edges),
        boundary_edges=tuple(boundary_edges),
        silhouette_chains=silhouette_chains,
    )


def validate_geometry_truth(truth: GeometryTruth) -> GeometryChecks:
    """Return simple geometric checks for the visible-surface baseline."""
    vertex_degrees: dict[int, int] = {}
    for edge in truth.silhouette_edges:
        a, b = edge.vertices
        vertex_degrees[a] = vertex_degrees.get(a, 0) + 1
        vertex_degrees[b] = vertex_degrees.get(b, 0) + 1

    silhouette_vertex_degrees = tuple(sorted(vertex_degrees.items()))
    dangling_silhouette_vertices = tuple(
        vertex_id for vertex_id, degree in silhouette_vertex_degrees if degree == 1
    )
    branching_silhouette_vertices = tuple(
        vertex_id for vertex_id, degree in silhouette_vertex_degrees if degree > 2
    )
    closed_silhouette_chains = sum(1 for chain in truth.silhouette_chains if chain.closed)
    open_silhouette_chains = len(truth.silhouette_chains) - closed_silhouette_chains

    return GeometryChecks(
        has_visible_faces=bool(truth.visible_faces),
        silhouette_vertex_degrees=silhouette_vertex_degrees,
        dangling_silhouette_vertices=dangling_silhouette_vertices,
        branching_silhouette_vertices=branching_silhouette_vertices,
        closed_silhouette_chains=closed_silhouette_chains,
        open_silhouette_chains=open_silhouette_chains,
    )
