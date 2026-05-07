"""Winged-edge data structure modeled after the original Freestyle architecture.

This module provides the topology layer between a raw Mesh and feature
classification. The winged-edge stores explicit per-edge adjacency (which
faces share each edge), per-face ordered boundary cycles, and per-vertex
incident edge lists -- all navigable by ID.

Design mirrors the historical Freestyle winged-edge topology layer
(`WEdge.h` / `WXEdge.h`) without depending on the old Blender source tree.
"""

from __future__ import annotations

from dataclasses import dataclass

from .geom import Vec3, add, angle_degrees, average, cross, dot, length, mul, normalize, sub
from .mesh import EdgeKey, Mesh, canonical_edge


@dataclass(frozen=True)
class WVertex:
    """A vertex in the winged-edge topology.

    Mirrors the original WVertex / WXVertex concepts:
      - _Id, _Vertex, _Smooth, _Border
    """

    id: int
    position: Vec3
    normal: Vec3 | None = None
    edge_ids: tuple[int, ...] = ()
    is_smooth: bool = True

    @property
    def vertex(self) -> Vec3:
        """Original WVertex::_Vertex accessor."""
        return self.position

    @property
    def smooth(self) -> bool:
        """Original WVertex::_Smooth accessor."""
        return self.is_smooth


@dataclass(frozen=True)
class WEdge:
    """An undirected mesh edge in the winged-edge structure.

    Each WEdge connects two vertices and sits between one or two faces.
    A border edge has exactly one adjacent face; an interior edge has two.

    Mirrors the original WEdge / WXEdge:
      - _paOEdge / _pbOEdge directions are represented by the two face slots
      - _nOEdges (1=border, 2=interior) is implied by adjacent_face_ids
      - _Mark is the user-specified edge mark
    """

    id: int
    vertex_a: int
    vertex_b: int
    face_left: int | None   # face on the left side when traversing a → b
    face_right: int | None  # face on the right side when traversing a → b
    marked: bool = False

    @property
    def vertex_ids(self) -> tuple[int, int]:
        return (self.vertex_a, self.vertex_b)

    @property
    def key(self) -> EdgeKey:
        return canonical_edge(self.vertex_a, self.vertex_b)

    @property
    def is_border(self) -> bool:
        return self.face_left is None or self.face_right is None

    @property
    def adjacent_face_ids(self) -> tuple[int, ...]:
        faces: list[int] = []
        if self.face_right is not None:
            faces.append(self.face_right)
        if self.face_left is not None:
            faces.append(self.face_left)
        return tuple(faces)

    def other_vertex(self, vertex_id: int) -> int:
        if vertex_id == self.vertex_a:
            return self.vertex_b
        if vertex_id == self.vertex_b:
            return self.vertex_a
        raise ValueError(f"vertex {vertex_id} is not incident to edge {self.id}")

    def next_vertex(self, current_vertex: int) -> int:
        return self.other_vertex(current_vertex)


@dataclass(frozen=True)
class WFace:
    """A face in the winged-edge topology.

    Stores its ordered vertex/edge cycle, face normal, per-vertex normals,
    and face center.  Mirrors the original WFace / WXFace:
      - _OEdgeList → edge_ids (ordered)
      - _Normal → normal
      - _VerticesNormals → vertex_normals
      - _center, _front, _dotp (on WXFace) are computed by the shape later
    """

    id: int
    vertex_ids: tuple[int, ...]
    edge_ids: tuple[int, ...]
    normal: Vec3
    vertex_normals: tuple[Vec3, ...]
    center: Vec3
    material_index: int = 0
    marked: bool = False

    @property
    def is_triangle(self) -> bool:
        return len(self.vertex_ids) == 3

    @property
    def vertex_count(self) -> int:
        return len(self.vertex_ids)


@dataclass(frozen=True)
class WShape:
    """A connected component (shape) in the winged-edge representation.

    Holds vertices, edges, faces and provides the same navigation primitives
    that the original WShape / WXShape exposes (GetVertex, GetEdge, GetFace,
    plus face/edge/vertex iterator families).

    Mirrors:
      - WShape::_VertexList → vertices
      - WShape::_EdgeList → edges
      - WShape::_FaceList → faces
      - WShape::_Id, _Name
    """

    id: int
    name: str
    vertices: tuple[WVertex, ...]
    edges: tuple[WEdge, ...]
    faces: tuple[WFace, ...]

    def vertex(self, vertex_id: int) -> WVertex:
        return self.vertices[vertex_id]

    def edge(self, edge_id: int) -> WEdge:
        return self.edges[edge_id]

    def face(self, face_id: int) -> WFace:
        return self.faces[face_id]

    def vertices_of_edge(self, edge_id: int) -> tuple[WVertex, WVertex]:
        e = self.edge(edge_id)
        return (self.vertex(e.vertex_a), self.vertex(e.vertex_b))

    def faces_of_edge(self, edge_id: int) -> tuple[WFace, ...]:
        e = self.edge(edge_id)
        faces: list[WFace] = []
        if e.face_right is not None:
            faces.append(self.face(e.face_right))
        if e.face_left is not None:
            faces.append(self.face(e.face_left))
        return tuple(faces)

    def incident_edges(self, vertex_id: int) -> tuple[WEdge, ...]:
        v = self.vertex(vertex_id)
        return tuple(self.edge(eid) for eid in v.edge_ids)

    def incident_faces(self, vertex_id: int) -> tuple[int, ...]:
        """Return unique face IDs incident to *vertex_id*.

        This mirrors the WVertex::faces_begin / faces_end iterator family.
        """
        v = self.vertex(vertex_id)
        face_ids: list[int] = []
        seen: set[int] = set()
        for eid in v.edge_ids:
            we = self.edge(eid)
            for fid in we.adjacent_face_ids:
                if fid not in seen:
                    seen.add(fid)
                    face_ids.append(fid)
        return tuple(face_ids)

    def edge_dihedral_angle(self, edge_id: int) -> float | None:
        """Return the dihedral angle (degrees) between the faces sharing an edge.

        Returns None for border edges.
        """
        faces = self.faces_of_edge(edge_id)
        if len(faces) != 2:
            return None
        return angle_degrees(faces[0].normal, faces[1].normal)

    def face_front_facing(self, face_id: int, view_direction: Vec3) -> bool:
        """Return whether the face is front-facing relative to a view direction.

        Mirrors the original WXFace::_front / WXFaceLayer detection: a face
        is front-facing when dot(normal, view_direction) > 0.
        """
        f = self.face(face_id)
        return dot(f.normal, view_direction) > 0.0

    def face_dotp(self, face_id: int, view_direction: Vec3) -> float:
        """Return N·V for one face (used by the silhouette detection pass)."""
        return dot(self.face(face_id).normal, view_direction)

    def build_vertex_to_faces(self) -> dict[int, tuple[int, ...]]:
        """Return a mapping from vertex ID to incident face IDs."""
        vf: dict[int, list[int]] = {v.id: [] for v in self.vertices}
        for face in self.faces:
            for vid in face.vertex_ids:
                vf[vid].append(face.id)
        return {vid: tuple(fids) for vid, fids in vf.items()}


@dataclass(frozen=True)
class WingedEdge:
    """Top-level winged-edge container holding one or more shapes.

    Mirrors the original WingedEdge class that stores a vector<WShape*>.
    """

    shapes: tuple[WShape, ...]

    @property
    def total_vertices(self) -> int:
        return sum(len(s.vertices) for s in self.shapes)

    @property
    def total_edges(self) -> int:
        return sum(len(s.edges) for s in self.shapes)

    @property
    def total_faces(self) -> int:
        return sum(len(s.faces) for s in self.shapes)

    @property
    def shape(self) -> WShape:
        """Convenience for the common single-shape case."""
        if len(self.shapes) != 1:
            raise ValueError(f"expected 1 shape, found {len(self.shapes)}")
        return self.shapes[0]


def build_winged_edge(
    mesh: Mesh,
    *,
    name: str = "main",
    face_materials: dict[int, int] | None = None,
) -> WingedEdge:
    """Build a WingedEdge structure from a raw Mesh.

    This mirrors the original Freestyle flow:
        WingedEdgeBuilder::buildWShape()
          → buildWVertices()
          → MakeFace → MakeEdge (the winged-edge assembly loop)
          → smooth/sharp vertex detection

    The builder:
    1. Creates WVertex objects (with empty edge_ids initially).
    2. Iterates over mesh faces, discovering edges and recording
       which face sits on each side of every edge.
    3. Rebuilds vertices with populated edge_ids.
    4. Computes per-vertex normals and detects smooth/sharp vertices.
    5. Assembles WFace objects with ordered edge cycles.
    """

    vertex_positions = list(mesh.vertices)

    # ------------------------------------------------------------------
    # Pass 1 — discover edges and face-side adjacency.
    #
    # For every edge in every face we record:
    #   - face_to_edges[face_idx] → ordered list of edge IDs on that face
    #   - edge_first_face[key]  → first face encountered (the "right" face)
    #   - edge_second_face[key] → second face encountered (the "left" face)
    #   - edge_marked[key]      → user edge mark
    #   - edge_first_orientation[key] → (va, vb) order from the first face
    # ------------------------------------------------------------------

    face_to_edges: dict[int, list[int]] = {}
    edge_first_face: dict[EdgeKey, int] = {}
    edge_second_face: dict[EdgeKey, int] = {}
    edge_marked: dict[EdgeKey, bool] = {}
    edge_first_orientation: dict[EdgeKey, tuple[int, int]] = {}
    edge_vertex_a: dict[EdgeKey, int] = {}  # canonical a (smaller index)

    next_edge_id = 0
    edge_id_by_key: dict[EdgeKey, int] = {}

    for face_idx, face in enumerate(mesh.faces):
        ordered_edge_ids: list[int] = []
        for offset, start in enumerate(face):
            end = face[(offset + 1) % len(face)]
            key = canonical_edge(start, end)

            if key not in edge_id_by_key:
                edge_id_by_key[key] = next_edge_id
                edge_vertex_a[key] = key[0]
                next_edge_id += 1

            eid = edge_id_by_key[key]
            ordered_edge_ids.append(eid)

            if key not in edge_first_face:
                # First face to claim this edge — it is the "right" face.
                edge_first_face[key] = face_idx
                edge_first_orientation[key] = (start, end)
                edge_marked[key] = key in mesh.edge_marks
            else:
                # Second face — it sits on the "left" side relative to the
                # first face's orientation.
                edge_second_face[key] = face_idx

        face_to_edges[face_idx] = ordered_edge_ids

    # ------------------------------------------------------------------
    # Pass 2 — build WEdge objects.
    #
    # For each edge we determine face_left / face_right based on which
    # face was seen first and the orientation it used.
    #
    # The convention (mirroring the C++ WOEdge::GetaFace / GetbFace):
    #   When traversing edge a→b:
    #     face_right = the face whose ordered cycle has (a, b) consecutive
    #     face_left  = the other face (if any)
    #
    # The first face's orientation (start, end) gives the a→b direction.
    # The first face sits on the right side of this direction.
    # ------------------------------------------------------------------

    wedges: list[WEdge] = []
    for key in sorted(edge_id_by_key, key=lambda k: edge_id_by_key[k]):
        eid = edge_id_by_key[key]
        va, vb = edge_vertex_a[key], key[1]  # canonical (smaller, larger)

        first_face = edge_first_face.get(key)
        second_face = edge_second_face.get(key)

        if first_face is None:
            # Edge with no incident faces — shouldn't happen for valid meshes.
            face_right = None
            face_left = None
        else:
            orientation = edge_first_orientation[key]
            orient_a, orient_b = orientation
            if orient_a == va:
                # First face's orientation matches canonical a→b direction.
                # First face is on the right.
                face_right = first_face
                face_left = second_face if second_face is not None else None
            else:
                # First face's orientation is reversed (b→a).
                # First face is on the left.
                face_left = first_face
                face_right = second_face if second_face is not None else None

        wedges.append(
            WEdge(
                id=eid,
                vertex_a=va,
                vertex_b=vb,
                face_left=face_left,
                face_right=face_right,
                marked=edge_marked.get(key, False),
            )
        )

    # ------------------------------------------------------------------
    # Pass 3 — rebuild WVertex objects with populated edge_ids.
    # ------------------------------------------------------------------

    vertex_edges: dict[int, list[int]] = {i: [] for i in range(len(vertex_positions))}
    for we in wedges:
        vertex_edges[we.vertex_a].append(we.id)
        vertex_edges[we.vertex_b].append(we.id)

    # ------------------------------------------------------------------
    # Pass 4 — compute per-vertex normals and smooth/sharp detection.
    #
    # A vertex is smooth when all incident faces share (roughly) the same
    # normal.  This mirrors WingedEdgeBuilder post-processing at
    # WingedEdgeBuilder.cpp:179-200.
    # ------------------------------------------------------------------

    face_normals = list(mesh.face_normals)
    vertex_faces = mesh.vertex_faces

    wvertices: list[WVertex] = []
    for i, pos in enumerate(vertex_positions):
        incident_faces = vertex_faces[i]
        if not incident_faces:
            wvertices.append(
                WVertex(
                    id=i,
                    position=pos,
                    normal=None,
                    edge_ids=tuple(vertex_edges[i]),
                    is_smooth=True,
                )
            )
            continue

        # Average face normal (mirrors the original WVertex normal computation).
        summed = (0.0, 0.0, 0.0)
        for fid in incident_faces:
            summed = (summed[0] + face_normals[fid][0],
                      summed[1] + face_normals[fid][1],
                      summed[2] + face_normals[fid][2])
        n = length(summed)
        if n == 0.0:
            vertex_normal = face_normals[incident_faces[0]]
        else:
            vertex_normal = (summed[0] / n, summed[1] / n, summed[2] / n)

        # Smooth/sharp detection: a vertex is sharp if any pair of incident
        # faces disagree on normal direction.
        is_smooth = True
        if len(incident_faces) >= 2:
            first_normal = face_normals[incident_faces[0]]
            for fid in incident_faces[1:]:
                if dot(first_normal, face_normals[fid]) < 0.99:
                    is_smooth = False
                    break

        wvertices.append(
            WVertex(
                id=i,
                position=pos,
                normal=vertex_normal,
                edge_ids=tuple(vertex_edges[i]),
                is_smooth=is_smooth,
            )
        )

    # ------------------------------------------------------------------
    # Pass 5 — build WFace objects.
    # ------------------------------------------------------------------

    wfaces: list[WFace] = []
    for face_idx, face in enumerate(mesh.faces):
        edge_ids_for_face = face_to_edges[face_idx]
        vertex_ids = tuple(face)

        # Per-vertex normals: use the WVertex normals computed above.
        vnormals = tuple(wvertices[vid].normal for vid in vertex_ids)

        center = average(tuple(vertex_positions[vid] for vid in vertex_ids))

        wfaces.append(
            WFace(
                id=face_idx,
                vertex_ids=vertex_ids,
                edge_ids=tuple(edge_ids_for_face),
                normal=face_normals[face_idx],
                vertex_normals=vnormals,
                center=center,
                material_index=face_materials.get(face_idx, 0) if face_materials else 0,
            )
        )

    shape = WShape(
        id=0,
        name=name,
        vertices=tuple(wvertices),
        edges=tuple(wedges),
        faces=tuple(wfaces),
    )

    return WingedEdge(shapes=(shape,))


def compute_vertex_curvatures(shape: WShape) -> dict[int, "PrincipalCurvature"]:
    """Compute principal curvatures per vertex using the winged-edge topology.

    This works directly on WShape/WVertex/WEdge data — no Mesh conversion.
    Mirrors estimate_principal_curvatures() but uses the winged-edge's own
    vertex positions, neighbor data, and normals.
    """
    import math as _math
    from .curvature import PrincipalCurvature  # avoid circular import

    EPS = 1.0e-10

    def _tangent_basis(normal: Vec3) -> tuple[Vec3, Vec3]:
        ref = (1.0, 0.0, 0.0) if abs(normal[0]) < 0.9 else (0.0, 1.0, 0.0)
        tangent_u = normalize(cross(normal, ref))
        tangent_v = normalize(cross(normal, tangent_u))
        return (tangent_u, tangent_v)

    def _dominant_eigen(a: float, b: float, c: float, eigenval: float) -> tuple[float, float]:
        if abs(b) > EPS:
            x, y = b, eigenval - a
        elif a >= c:
            x, y = 1.0, 0.0
        else:
            x, y = 0.0, 1.0
        scale = _math.hypot(x, y)
        if scale <= EPS:
            return (1.0, 0.0)
        return (x / scale, y / scale)

    def _solve_3x3(m: tuple[tuple[float,float,float], ...], v: tuple[float,float,float]) -> tuple[float,float,float]:
        rows = [[m[0][0], m[0][1], m[0][2], v[0]],
                [m[1][0], m[1][1], m[1][2], v[1]],
                [m[2][0], m[2][1], m[2][2], v[2]]]
        for pi in range(3):
            pr = max(range(pi, 3), key=lambda ri: abs(rows[ri][pi]))
            if abs(rows[pr][pi]) <= EPS:
                raise ValueError("singular")
            rows[pi], rows[pr] = rows[pr], rows[pi]
            pv = rows[pi][pi]
            for ci in range(pi, 4):
                rows[pi][ci] /= pv
            for ri in range(3):
                if ri == pi:
                    continue
                f = rows[ri][pi]
                for ci in range(pi, 4):
                    rows[ri][ci] -= f * rows[pi][ci]
        return (rows[0][3], rows[1][3], rows[2][3])

    # Build vertex neighbor lists from WEdge connectivity
    neighbor_verts: dict[int, list[int]] = {v.id: [] for v in shape.vertices}
    for we in shape.edges:
        neighbor_verts[we.vertex_a].append(we.vertex_b)
        neighbor_verts[we.vertex_b].append(we.vertex_a)

    results: dict[int, PrincipalCurvature] = {}
    for wv in shape.vertices:
        vi = wv.id
        point = wv.position
        normal = wv.normal
        if normal is None:
            normal = (0.0, 0.0, 1.0)
        neighbors = neighbor_verts[vi]

        if len(neighbors) < 3:
            tu, tv = _tangent_basis(normal)
            results[vi] = PrincipalCurvature(
                vertex_index=vi, point=point, normal=normal,
                max_value=0.0, min_value=0.0,
                max_direction=tu, min_direction=tv,
            )
            continue

        tu, tv = _tangent_basis(normal)
        ata = [[0.0, 0.0, 0.0] for _ in range(3)]
        atb = [0.0, 0.0, 0.0]
        usable = 0

        for ni in neighbors:
            delta = sub(shape.vertices[ni].position, point)
            noff = dot(delta, normal)
            tan_delta = sub(delta, mul(normal, noff))
            xv = dot(tan_delta, tu)
            yv = dot(tan_delta, tv)
            if xv * xv + yv * yv <= EPS:
                continue
            row = (xv * xv, 2.0 * xv * yv, yv * yv)
            rhs = 2.0 * noff
            usable += 1
            for ri in range(3):
                atb[ri] += row[ri] * rhs
                for ci in range(3):
                    ata[ri][ci] += row[ri] * row[ci]

        if usable < 3:
            tu, tv = _tangent_basis(normal)
            results[vi] = PrincipalCurvature(
                vertex_index=vi, point=point, normal=normal,
                max_value=0.0, min_value=0.0,
                max_direction=tu, min_direction=tv,
            )
            continue

        try:
            a, b, c = _solve_3x3(
                ((ata[0][0], ata[0][1], ata[0][2]),
                 (ata[1][0], ata[1][1], ata[1][2]),
                 (ata[2][0], ata[2][1], ata[2][2])),
                (atb[0], atb[1], atb[2]),
            )
        except ValueError:
            tu, tv = _tangent_basis(normal)
            results[vi] = PrincipalCurvature(
                vertex_index=vi, point=point, normal=normal,
                max_value=0.0, min_value=0.0,
                max_direction=tu, min_direction=tv,
            )
            continue

        trace = a + c
        disc = _math.sqrt(max(0.0, (a - c) * (a - c) + 4.0 * b * b))
        k1 = 0.5 * (trace + disc)
        k2 = 0.5 * (trace - disc)

        ax, ay = _dominant_eigen(a, b, c, k1)
        e1 = normalize(add(mul(tu, ax), mul(tv, ay)))
        e2 = normalize(cross(normal, e1))

        results[vi] = PrincipalCurvature(
            vertex_index=vi, point=point, normal=normal,
            max_value=k1, min_value=k2,
            max_direction=e1, min_direction=e2,
        )

    return results
