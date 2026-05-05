"""Feature edge extraction from a mesh and camera."""

from __future__ import annotations

from dataclasses import dataclass
from typing import overload

from .camera import Camera
from .curvature import PrincipalCurvature, estimate_principal_curvatures, radial_curvature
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


def _winged_edge_to_mesh(winged_edge: WingedEdge) -> Mesh:
    """Build a temporary Mesh from a WingedEdge for curvature computation."""
    shape = winged_edge.shape
    vertices = tuple(v.position for v in shape.vertices)
    faces = tuple(tuple(f.vertex_ids) for f in shape.faces)
    return Mesh(vertices=vertices, faces=faces)


def classify_suggestive_contours(
    winged_edge: WingedEdge,
    camera: Camera,
    *,
    dkr_threshold: float = 0.0,
) -> list[FeatureEdge]:
    """Classify suggestive contour edges on a WingedEdge.

    A suggestive contour occurs where the radial curvature Kr crosses zero
    along a mesh edge.  These are lines that would become silhouettes if the
    viewpoint moved slightly — they appear on smoothly curving surfaces that
    are nearly edge-on to the camera.

    The algorithm (mirroring the C++ FEdgeXDetector):
      1. Compute principal curvatures and radial curvature Kr at each vertex.
      2. For each WEdge, check if Kr at the two endpoints has opposite sign.
      3. If so, and both adjacent faces are front-facing, mark as suggestive.

    The dkr_threshold parameter filters edges where the radial curvature
    derivative is too small (mirrors _kr_derivative_epsilon in C++).
    Set to 0.0 to accept all zero-crossings.
    """
    shape = winged_edge.shape

    # Step 1: Compute curvatures via a temporary Mesh
    mesh = _winged_edge_to_mesh(winged_edge)
    principal_curvatures = estimate_principal_curvatures(mesh)

    # Step 2: Compute Kr at each vertex
    kr_by_vertex: dict[int, float] = {}
    for pc in principal_curvatures:
        view_dir = camera.view_direction_at(pc.point)
        kr = radial_curvature(pc, view_dir)
        kr_by_vertex[pc.vertex_index] = kr

    # Step 3: Precompute front-facing flags
    face_front_facing: dict[int, bool] = {}
    for wface in shape.faces:
        view_dir = camera.view_direction_at(wface.center)
        face_front_facing[wface.id] = dot(wface.normal, view_dir) > 0.0

    # Step 4: Find zero crossings on edges
    features: list[FeatureEdge] = []
    for wedge in shape.edges:
        kr_a = kr_by_vertex.get(wedge.vertex_a, 0.0)
        kr_b = kr_by_vertex.get(wedge.vertex_b, 0.0)

        # Zero crossing: signs differ
        if kr_a * kr_b >= 0.0:
            continue

        # Both adjacent faces must be front-facing
        face_ids = wedge.adjacent_face_ids
        if not all(face_front_facing.get(fid, False) for fid in face_ids):
            continue

        # DKr: crude check — the slope across the edge
        va_pos = shape.vertex(wedge.vertex_a).position
        vb_pos = shape.vertex(wedge.vertex_b).position
        edge_len_sq = ((vb_pos[0] - va_pos[0]) ** 2 + (vb_pos[1] - va_pos[1]) ** 2 + (vb_pos[2] - va_pos[2]) ** 2)
        if edge_len_sq > 0.0:
            dkr_approx = abs(kr_b - kr_a) / (edge_len_sq ** 0.5)
            if dkr_approx < dkr_threshold * 0.5:
                continue

        # Not already a silhouette
        all_front = all(face_front_facing.get(fid, False) for fid in face_ids)
        if not all_front:
            continue

        va = shape.vertex(wedge.vertex_a)
        vb = shape.vertex(wedge.vertex_b)
        features.append(
            FeatureEdge(
                key=wedge.key,
                vertices=wedge.vertex_ids,
                points=(va.position, vb.position),
                adjacent_faces=face_ids,
                kinds=frozenset({"suggestive_contour"}),
            )
        )

    return features


def classify_ridges_and_valleys(
    winged_edge: WingedEdge,
    camera: Camera,
    *,
    curvature_threshold: float = 0.05,
    include_ridges: bool = True,
    include_valleys: bool = True,
) -> list[FeatureEdge]:
    """Classify ridge and valley edges using principal curvature extrema.

    A ridge is a convex crest where K1 > threshold at both vertices.
    A valley is a concave groove where K2 < -threshold at both vertices.
    Both adjacent faces must be front-facing.
    """
    shape = winged_edge.shape
    mesh = _winged_edge_to_mesh(winged_edge)
    principal_curvatures = estimate_principal_curvatures(mesh)

    k1_by: dict[int, float] = {}
    k2_by: dict[int, float] = {}
    for pc in principal_curvatures:
        k1_by[pc.vertex_index] = pc.max_value
        k2_by[pc.vertex_index] = pc.min_value

    face_front_facing: dict[int, bool] = {}
    for wface in shape.faces:
        view_dir = camera.view_direction_at(wface.center)
        face_front_facing[wface.id] = dot(wface.normal, view_dir) > 0.0

    features: list[FeatureEdge] = []
    for wedge in shape.edges:
        k1_a = k1_by.get(wedge.vertex_a, 0.0)
        k1_b = k1_by.get(wedge.vertex_b, 0.0)
        k2_a = k2_by.get(wedge.vertex_a, 0.0)
        k2_b = k2_by.get(wedge.vertex_b, 0.0)

        kinds: set[str] = set()
        if include_ridges and k1_a >= curvature_threshold and k1_b >= curvature_threshold:
            kinds.add("ridge")
        if include_valleys and k2_a <= -curvature_threshold and k2_b <= -curvature_threshold:
            kinds.add("valley")
        if not kinds:
            continue

        face_ids = wedge.adjacent_face_ids
        if not all(face_front_facing.get(fid, False) for fid in face_ids):
            continue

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
