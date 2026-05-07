"""Feature edge extraction from a mesh and camera."""

from __future__ import annotations

from dataclasses import dataclass
from typing import overload

from .camera import Camera
from .curvature import PrincipalCurvature, estimate_principal_curvatures, radial_curvature
from .geom import Vec3, angle_degrees, dot, length, mul, normalize, sub
from .mesh import EdgeKey, Mesh
from .winged_edge import WingedEdge, compute_vertex_curvatures

_PRIMARY_KIND_PRIORITY: tuple[str, ...] = (
    "silhouette",
    "border",
    "crease",
    "edge_mark",
    "material_boundary",
    "suggestive_contour",
    "ridge",
    "valley",
)


@dataclass(frozen=True)
class FeatureEdge:
    key: EdgeKey
    vertices: EdgeKey
    points: tuple[Vec3, Vec3]
    adjacent_faces: tuple[int, ...]
    kinds: frozenset[str]

    @property
    def primary_kind(self) -> str:
        for kind in _PRIMARY_KIND_PRIORITY:
            if kind in self.kinds:
                return kind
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

    # Step 1: Compute curvatures from the winged-edge directly
    curvatures = compute_vertex_curvatures(shape)

    # Step 2: Compute Kr at each vertex and dKr (gradient magnitude estimate)
    kr_by_vertex: dict[int, float] = {}
    dkr_by_vertex: dict[int, float] = {}
    for wv in shape.vertices:
        pc = curvatures.get(wv.id)
        if pc is not None:
            view_dir = camera.view_direction_at(pc.point)
            kr = radial_curvature(pc, view_dir)
            kr_by_vertex[wv.id] = kr
            # Estimate |grad(Kr)|: project view dir into tangent plane
            view_tan = sub(view_dir, mul(pc.normal, dot(view_dir, pc.normal)))
            v_tan_len = length(view_tan)
            if v_tan_len > 1e-10:
                view_tan = normalize(view_tan)
                cos_theta = dot(view_tan, pc.max_direction)
                sin_theta = dot(view_tan, pc.min_direction)
                dkr_by_vertex[wv.id] = abs(pc.max_value * cos_theta * cos_theta) + abs(pc.min_value * sin_theta * sin_theta)
            else:
                dkr_by_vertex[wv.id] = 0.0
        else:
            kr_by_vertex[wv.id] = 0.0
            dkr_by_vertex[wv.id] = 0.0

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

        # DKr: check derivative magnitude at the zero-crossing point.
        # Use weighted average of per-vertex dKr, mirroring the C++
        # FEdgeXDetector approach (kr_derivative_epsilon).
        dkr_a = dkr_by_vertex.get(wedge.vertex_a, 0.0)
        dkr_b = dkr_by_vertex.get(wedge.vertex_b, 0.0)
        # Zero-crossing parameter t (where Kr=0 along the edge)
        kr_sum = abs(kr_a - kr_b)
        if kr_sum > 1e-10:
            t = -kr_a / (kr_b - kr_a)
            t = max(0.0, min(1.0, t))
        else:
            t = 0.5
        dkr_interp = t * dkr_a + (1.0 - t) * dkr_b
        if dkr_interp < dkr_threshold:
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

    # Step 1: Compute curvatures from the winged-edge directly
    curvatures = compute_vertex_curvatures(shape)

    # Step 2: Extract K1, K2 per vertex
    k1_by: dict[int, float] = {}
    k2_by: dict[int, float] = {}
    for wv in shape.vertices:
        pc = curvatures.get(wv.id)
        if pc is not None:
            k1_by[wv.id] = pc.max_value
            k2_by[wv.id] = pc.min_value
        else:
            k1_by[wv.id] = 0.0
            k2_by[wv.id] = 0.0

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


def classify_material_boundaries(winged_edge: WingedEdge) -> list[FeatureEdge]:
    """Find edges between faces with different material indices.

    A material boundary edge separates two faces assigned to different
    materials.  These edges should be drawn when the user wants to see
    the seams between material regions.
    """
    shape = winged_edge.shape

    features: list[FeatureEdge] = []
    for wedge in shape.edges:
        face_ids = wedge.adjacent_face_ids
        if len(face_ids) != 2:
            continue
        fa, fb = face_ids
        if shape.face(fa).material_index != shape.face(fb).material_index:
            va = shape.vertex(wedge.vertex_a)
            vb = shape.vertex(wedge.vertex_b)
            features.append(
                FeatureEdge(
                    key=wedge.key,
                    vertices=wedge.vertex_ids,
                    points=(va.position, vb.position),
                    adjacent_faces=face_ids,
                    kinds=frozenset({"material_boundary"}),
                )
            )
    return features
