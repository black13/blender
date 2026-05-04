"""Feature edge extraction from a mesh and camera."""

from __future__ import annotations

from dataclasses import dataclass
from typing import overload

from .camera import Camera
from .geom import Vec3, angle_degrees, dot, sub
from .mesh import EdgeKey, Mesh
from .winged_edge import WingedEdge


@dataclass(frozen=True)
class FeatureEdge:
    key: EdgeKey
    vertices: EdgeKey
    points: tuple[Vec3, Vec3]
    adjacent_faces: tuple[int, ...]
    kinds: frozenset[str]

    @property
    def primary_kind(self) -> str:
        return sorted(self.kinds)[0]


def feature_edges_from_mesh_edges(mesh: Mesh, *, kind: str = "facet") -> list[FeatureEdge]:
    features: list[FeatureEdge] = []
    for edge in mesh.edges:
        point_a = mesh.vertices[edge.vertices[0]]
        point_b = mesh.vertices[edge.vertices[1]]
        features.append(
            FeatureEdge(
                key=edge.key,
                vertices=edge.vertices,
                points=(point_a, point_b),
                adjacent_faces=edge.faces,
                kinds=frozenset({kind}),
            )
        )
    return features


def classify_feature_edges(
    mesh: Mesh,
    camera: Camera,
    *,
    crease_angle_degrees: float = 60.0,
    include_border: bool = True,
    include_silhouette: bool = True,
    include_crease: bool = True,
    include_edge_mark: bool = True,
) -> list[FeatureEdge]:
    face_front_facing = tuple(
        camera.is_front_facing(center, normal)
        for center, normal in zip(mesh.face_centers, mesh.face_normals)
    )

    features: list[FeatureEdge] = []

    for edge in mesh.edges:
        kinds: set[str] = set()
        face_count = len(edge.faces)

        if include_border and face_count == 1:
            kinds.add("border")

        if include_silhouette and face_count == 2:
            face_a, face_b = edge.faces
            if face_front_facing[face_a] != face_front_facing[face_b]:
                kinds.add("silhouette")

        if include_crease and face_count == 2:
            face_a, face_b = edge.faces
            angle = angle_degrees(mesh.face_normals[face_a], mesh.face_normals[face_b])
            if angle >= crease_angle_degrees:
                kinds.add("crease")

        if include_edge_mark and edge.marked:
            kinds.add("edge_mark")

        if kinds:
            point_a = mesh.vertices[edge.vertices[0]]
            point_b = mesh.vertices[edge.vertices[1]]
            features.append(
                FeatureEdge(
                    key=edge.key,
                    vertices=edge.vertices,
                    points=(point_a, point_b),
                    adjacent_faces=edge.faces,
                    kinds=frozenset(kinds),
                )
            )

    return features


def classify_feature_edges_we(
    winged_edge: WingedEdge,
    camera: Camera,
    *,
    crease_angle_degrees: float = 60.0,
    include_border: bool = True,
    include_silhouette: bool = True,
    include_crease: bool = True,
    include_edge_mark: bool = True,
) -> list[FeatureEdge]:
    """Classify feature edges from a WingedEdge structure.

    This mirrors the original Freestyle flow where feature detection works on
    the winged-edge topology rather than directly on a raw mesh.  Silhouette
    detection uses the explicit WFace normals and the camera's view direction.
    """

    shape = winged_edge.shape

    # Precompute front-facing flags using the winged-edge face normals.
    face_front_facing: dict[int, bool] = {}
    for wface in shape.faces:
        view_dir = camera.view_direction_at(wface.center)
        face_front_facing[wface.id] = dot(wface.normal, view_dir) > 0.0

    features: list[FeatureEdge] = []

    for wedge in shape.edges:
        kinds: set[str] = set()
        face_ids = wedge.adjacent_face_ids
        face_count = len(face_ids)

        if include_border and wedge.is_border:
            kinds.add("border")

        if include_silhouette and face_count == 2:
            fa, fb = face_ids
            if face_front_facing.get(fa) != face_front_facing.get(fb):
                kinds.add("silhouette")

        if include_crease and face_count == 2:
            fa, fb = face_ids
            angle = shape.edge_dihedral_angle(wedge.id)
            if angle is not None and angle >= crease_angle_degrees:
                kinds.add("crease")

        if include_edge_mark and wedge.marked:
            kinds.add("edge_mark")

        if kinds:
            va = shape.vertex(wedge.vertex_a)
            vb = shape.vertex(wedge.vertex_b)
            features.append(
                FeatureEdge(
                    key=wedge.key,
                    vertices=wedge.vertex_ids,
                    points=(va.position, vb.position),
                    adjacent_faces=face_ids,
                    kinds=frozenset(kinds),
                )
            )

    return features
