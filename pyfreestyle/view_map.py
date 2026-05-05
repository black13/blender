"""ViewMap — the 2D image-space graph of projected feature edges.

Built from a WingedEdge and Camera, the ViewMap is the central data
structure that the original Freestyle style modules operate on.

This mirrors:
  source/blender/freestyle/intern/view_map/ViewMap.h
  source/blender/freestyle/intern/view_map/ViewMapBuilder.h
  source/blender/freestyle/intern/view_map/Silhouette.h

The pipeline in the original C++ code:
  WingedEdge → computeInitialViewEdges → ViewMap
                            ↓
                     computeCusps (later)
                            ↓
                     ComputeIntersections → TVertex (later)
                            ↓
                     ComputeEdgesVisibility → QI (later)
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .camera import Camera
from .chaining import chain_feature_edges
from .features import FeatureEdge, classify_feature_edges_we, classify_ridges_and_valleys, classify_suggestive_contours
from .geom import Vec2, Vec3, dot
from .mesh import EdgeKey
from .winged_edge import WingedEdge


# ---------------------------------------------------------------------------
# SVertex — a projected point in 2D with its 3D backing
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SVertex:
    """A silhouette vertex: the image-space projection of a 3D mesh vertex.

    Mirrors the C++ SVertex class (Silhouette.h):
      _Point3D  → point_3d
      _Point2D  → point_2d   (x, y are screen coords; z is not stored here)
      _Id       → id
    """

    id: int
    point_3d: Vec3
    point_2d: Vec2
    nature: frozenset[str] = frozenset()


# ---------------------------------------------------------------------------
# FEdge — the fundamental 1D element (a projected line segment)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FEdge:
    """A feature edge in image space: a 2D line between two SVertices.

    Mirrors the C++ FEdge / FEdgeSharp classes (Silhouette.h):
      _VertexA / _VertexB  → vertex_a / vertex_b (SVertex IDs)
      _Nature              → nature
      _NextEdge            → next_edge (FEdge ID, linked list)
      _PreviousEdge        → prev_edge (FEdge ID, linked list)
      _ViewEdge            → view_edge (ViewEdge ID)
    """

    id: int
    vertex_a: int  # SVertex ID
    vertex_b: int  # SVertex ID
    nature: str  # "silhouette", "border", "crease", "edge_mark"
    mesh_edge_key: EdgeKey | None = None  # back-reference to the original mesh edge
    next_edge: int | None = None  # next FEdge in the ViewEdge chain
    prev_edge: int | None = None  # previous FEdge in the ViewEdge chain
    view_edge: int | None = None  # parent ViewEdge ID

    @property
    def is_smooth(self) -> bool:
        """True for FEdgeSmooth (across faces), False for FEdgeSharp (on mesh edges)."""
        return False


# ---------------------------------------------------------------------------
# ViewVertex — where edge nature or visibility changes
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ViewVertex:
    """A view vertex marks a point in image space where edges meet, split,
    or change nature.  Two variants:

      NonTVertex — sits on a single SVertex (feature endpoint / corner)
      TVertex    — sits on two SVertices (2D intersection, front+back)

    Mirrors the C++ ViewVertex / NonTVertex / TVertex (ViewMap.h).
    """

    id: int
    nature: frozenset[str]
    svertex: int | None = None  # NonTVertex: the underlying SVertex ID
    front_svertex: int | None = None  # TVertex: front SVertex (nearer to camera)
    back_svertex: int | None = None  # TVertex: back SVertex (farther)

    @property
    def is_tvertex(self) -> bool:
        return "T_VERTEX" in self.nature


# ---------------------------------------------------------------------------
# ViewEdge — a chain of FEdges with uniform nature
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ViewEdge:
    """A continuous chain of FEdges sharing the same edge nature.

    Mirrors the C++ ViewEdge class (ViewMap.h):
      _FEdgeA / _FEdgeB  → edge_a / edge_b (first/last FEdge IDs)
      __A / __B           → vertex_a / vertex_b (ViewVertex IDs)
      _Nature             → nature
      _qi                 → qi (Quantitative Invisibility)
    """

    id: int
    edge_a: int  # first FEdge ID
    edge_b: int  # last FEdge ID
    vertex_a: int  # start ViewVertex ID
    vertex_b: int  # end ViewVertex ID
    nature: str
    qi: int = 0  # Quantitative Invisibility — 0 = visible

    @property
    def is_closed(self) -> bool:
        return self.edge_a == self.edge_b != 0  # circular chain


# ---------------------------------------------------------------------------
# ViewShape — a labelled group of ViewEdges from one input shape
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ViewShape:
    """Groups the ViewEdges originating from a single WShape / WingedEdge shape.

    Mirrors the C++ ViewShape class (ViewMap.h).
    """

    id: int
    name: str
    vertex_ids: tuple[int, ...]
    edge_ids: tuple[int, ...]


# ---------------------------------------------------------------------------
# ViewMap — the master container
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ViewMap:
    """The complete image-space view graph.

    Mirrors the C++ ViewMap singleton (ViewMap.h):
      _SVertices  → svertices
      _FEdges     → fedges
      _VVertices  → view_vertices
      _VEdges     → view_edges
      _VShapes    → view_shapes
    """

    camera: Camera
    svertices: tuple[SVertex, ...]
    fedges: tuple[FEdge, ...]
    view_vertices: tuple[ViewVertex, ...]
    view_edges: tuple[ViewEdge, ...]
    view_shapes: tuple[ViewShape, ...]

    @property
    def total_fedges(self) -> int:
        return len(self.fedges)

    @property
    def total_view_edges(self) -> int:
        return len(self.view_edges)

    @property
    def total_view_vertices(self) -> int:
        return len(self.view_vertices)

    def fedge(self, fid: int) -> FEdge:
        return self.fedges[fid]

    def view_edge(self, vid: int) -> ViewEdge:
        return self.view_edges[vid]

    def view_vertex(self, vid: int) -> ViewVertex:
        return self.view_vertices[vid]


# ---------------------------------------------------------------------------
# compute_initial_view_edges — Step 1 of ViewMapBuilder pipeline
# ---------------------------------------------------------------------------

def compute_initial_view_edges(
    winged_edge: WingedEdge,
    camera: Camera,
    *,
    crease_angle_degrees: float = 60.0,
    include_border: bool = True,
    include_silhouette: bool = True,
    include_crease: bool = True,
    include_edge_mark: bool = True,
    include_suggestive_contours: bool = False,
    include_ridges_and_valleys: bool = False,
    curvature_threshold: float = 0.05,
    dkr_threshold: float = 0.0,
) -> ViewMap:
    """Build the initial ViewMap from a WingedEdge and camera.

    This mirrors the C++ ViewMapBuilder::computeInitialViewEdges()
    which calls ViewEdgeXBuilder::BuildViewEdges() for sharp feature edges.

    The process (mirroring C++ BuildSharpViewEdge):
      1. Project every WVertex to 2D via the camera → creates SVertices
      2. Classify feature edges via the winged-edge classifier
      3. For each feature edge, create an FEdge between its SVertices
      4. Chain FEdges into ViewEdges: at vertices of degree 2, link
         edges together into a continuous chain.  At degree 1 or 3+,
         create a NonTVertex endpoint.
      5. Assemble the ViewMap with ViewShapes, ViewVertices, and ViewEdges.

    Currently only FEdgeSharp (on mesh edges) is implemented.  FEdgeSmooth
    (silhouette across faces) and TVertex (2D intersections) are planned
    for later stages.
    """
    shape = winged_edge.shape

    # ------------------------------------------------------------------
    # Step 1 — project vertices → SVertices
    # ------------------------------------------------------------------
    svertices = _build_svertices(shape, camera)

    # ------------------------------------------------------------------
    # Step 2 — classify feature edges
    # ------------------------------------------------------------------
    feature_edges = classify_feature_edges_we(
        winged_edge,
        camera,
        crease_angle_degrees=crease_angle_degrees,
        include_border=include_border,
        include_silhouette=include_silhouette,
        include_crease=include_crease,
        include_edge_mark=include_edge_mark,
    )

    if include_suggestive_contours:
        sc_edges = classify_suggestive_contours(
            winged_edge,
            camera,
            dkr_threshold=dkr_threshold,
        )
        feature_edges.extend(sc_edges)

    if include_ridges_and_valleys:
        rv_edges = classify_ridges_and_valleys(
            winged_edge,
            camera,
            curvature_threshold=curvature_threshold,
        )
        feature_edges.extend(rv_edges)

    if not feature_edges:
        return ViewMap(
            camera=camera,
            svertices=svertices,
            fedges=(),
            view_vertices=(),
            view_edges=(),
            view_shapes=(),
        )

    # Build a lookup from WVertex ID → SVertex ID (they are 1:1 for mesh vertices)
    wv_to_sv: dict[int, int] = {i: i for i in range(len(shape.vertices))}

    # ------------------------------------------------------------------
    # Step 3 — create FEdges
    # ------------------------------------------------------------------
    fedges, feature_lookup = _build_fedges(feature_edges, wv_to_sv)

    # ------------------------------------------------------------------
    # Step 4 — chain FEdges into ViewEdges
    # ------------------------------------------------------------------
    view_edges, view_vertices = _chain_view_edges(fedges, feature_lookup)

    # ------------------------------------------------------------------
    # Step 5 — assemble ViewMap
    # ------------------------------------------------------------------
    return ViewMap(
        camera=camera,
        svertices=svertices,
        fedges=tuple(fedges),
        view_vertices=view_vertices,
        view_edges=view_edges,
        view_shapes=(ViewShape(id=0, name=shape.name, vertex_ids=tuple(vv.id for vv in view_vertices), edge_ids=tuple(ve.id for ve in view_edges)),),
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _build_svertices(shape, camera: Camera) -> tuple[SVertex, ...]:
    """Project every WVertex to 2D and create an SVertex."""
    result: list[SVertex] = []
    for wv in shape.vertices:
        sx, sy = camera.project_point(wv.position)
        result.append(SVertex(id=wv.id, point_3d=wv.position, point_2d=(sx, sy)))
    return tuple(result)


def _build_fedges(
    feature_edges: list[FeatureEdge],
    wv_to_sv: dict[int, int],
) -> tuple[list[FEdge], dict[EdgeKey, int]]:
    """Create FEdges from classified feature edges.

    Returns the list of FEdges and a lookup from mesh edge key → FEdge ID.
    """
    fedges: list[FEdge] = []
    lookup: dict[EdgeKey, int] = {}

    for idx, fe in enumerate(feature_edges):
        sv_a = wv_to_sv[fe.vertices[0]]
        sv_b = wv_to_sv[fe.vertices[1]]
        fedge = FEdge(
            id=idx,
            vertex_a=sv_a,
            vertex_b=sv_b,
            nature=fe.primary_kind,
            mesh_edge_key=fe.key,
        )
        fedges.append(fedge)
        lookup[fe.key] = idx

    return fedges, lookup


def _chain_view_edges(
    fedges: list[FEdge],
    feature_lookup: dict[EdgeKey, int],
) -> tuple[tuple[ViewEdge, ...], tuple[ViewVertex, ...]]:
    """Chain FEdges into ViewEdges by walking the adjacency graph.

    For each vertex of degree 2 where both incident edges share the same
    nature, the two FEdges are chained together.  For degree 1 or 3+, a
    NonTVertex endpoint is created.

    Direction reversal is handled automatically: when walking from one
    FEdge to the next across a shared vertex, the algorithm follows the
    unshared endpoint of the next edge, regardless of its orientation.

    Returns (view_edges, view_vertices).
    """
    # Build vertex → incident FEdge IDs
    vertex_fedges: dict[int, list[int]] = {}
    for fe in fedges:
        for sv_id in (fe.vertex_a, fe.vertex_b):
            vertex_fedges.setdefault(sv_id, []).append(fe.id)

    natures = [fe.nature for fe in fedges]
    visited = [False] * len(fedges)
    next_edge: list[int | None] = [None] * len(fedges)
    prev_edge: list[int | None] = [None] * len(fedges)

    view_edges: list[ViewEdge] = []
    view_vertices: list[ViewVertex] = []
    next_vv_id = 0

    def _ensure_view_vertex(sv_id: int) -> int:
        """Return an existing ViewVertex at sv_id or create a new NonTVertex."""
        nonlocal next_vv_id
        for vv in view_vertices:
            if vv.svertex == sv_id:
                return vv.id
        vv = ViewVertex(
            id=next_vv_id,
            nature=frozenset({"NON_T_VERTEX"}),
            svertex=sv_id,
        )
        next_vv_id += 1
        view_vertices.append(vv)
        return vv.id

    for start_idx in range(len(fedges)):
        if visited[start_idx]:
            continue

        # Walk the chain starting from this edge.
        chain_ids: list[int] = [start_idx]
        visited[start_idx] = True

        # direction[i] = True means FEdge[i] is traversed forward (a→b);
        # False means traversed backward (b→a).  First edge is forward.
        directions: list[bool] = [True]

        # The "active" endpoint we walk from (the end of the previous edge).
        walk_from = fedges[start_idx].vertex_b

        current = start_idx
        while True:
            fe = fedges[current]
            # Find the next unvisited same-nature edge incident on walk_from.
            candidates = [
                fid for fid in vertex_fedges.get(walk_from, [])
                if fid != current and not visited[fid] and natures[fid] == fe.nature
            ]
            if len(candidates) != 1:
                break
            nxt = candidates[0]
            nxt_fe = fedges[nxt]

            # Determine direction: does nxt_fe meet at walk_from via vertex_a or vertex_b?
            if nxt_fe.vertex_a == walk_from:
                # Forward traversal of nxt
                directions.append(True)
                next_end = nxt_fe.vertex_b
            else:
                # Reverse traversal of nxt
                directions.append(False)
                next_end = nxt_fe.vertex_a

            next_edge[current] = nxt
            prev_edge[nxt] = current
            chain_ids.append(nxt)
            visited[nxt] = True
            current = nxt
            walk_from = next_end

        # Determine effective start and end SVertices.
        first_fe = fedges[chain_ids[0]]
        last_fe = fedges[chain_ids[-1]]

        # Effective start: first edge's vertex_a (always forward for first edge)
        start_sv = first_fe.vertex_a

        # Effective end: the walk_from after the last edge
        last_dir = directions[-1]
        if last_dir:
            end_sv = last_fe.vertex_b
        else:
            end_sv = last_fe.vertex_a

        # Closed-loop detection: last effective endpoint connects to first edge's start.
        is_loop = (end_sv == start_sv)

        if is_loop:
            # Link last → first to close the cycle
            next_edge[chain_ids[-1]] = chain_ids[0]
            prev_edge[chain_ids[0]] = chain_ids[-1]
            start_vv_id = 0  # dummy; closed loops have no ViewVertex
            end_vv_id = 0
        else:
            start_vv_id = _ensure_view_vertex(start_sv)
            end_vv_id = _ensure_view_vertex(end_sv)

        # Rebuild FEdges with chain links
        for i, fid in enumerate(chain_ids):
            nxt = next_edge[fid]
            prv = prev_edge[fid]
            fedges[fid] = FEdge(
                id=fid,
                vertex_a=fedges[fid].vertex_a,
                vertex_b=fedges[fid].vertex_b,
                nature=fedges[fid].nature,
                mesh_edge_key=fedges[fid].mesh_edge_key,
                next_edge=nxt,
                prev_edge=prv,
                view_edge=len(view_edges),
            )

        view_edges.append(
            ViewEdge(
                id=len(view_edges),
                edge_a=chain_ids[0],
                edge_b=chain_ids[-1],
                vertex_a=start_vv_id,
                vertex_b=end_vv_id,
                nature=first_fe.nature,
            )
        )

    # Remove dummy ViewVertices (id=0 with no svertex)
    view_vertices = [vv for vv in view_vertices if vv.id >= 0 and vv.svertex is not None]

    return tuple(view_edges), tuple(view_vertices)


# ---------------------------------------------------------------------------
# Visibility / QI — Step 4 of ViewMapBuilder pipeline
# ---------------------------------------------------------------------------

def compute_edges_visibility(
    view_map: ViewMap,
    winged_edge: WingedEdge,
    *,
    grid_cell_size: float | None = None,
) -> ViewMap:
    """Compute Quantitative Invisibility (QI) for every ViewEdge.

    Ray-casts from each FEdge midpoint toward the camera and counts how
    many triangles intersect the ray before reaching the edge.  Each
    intersecting triangle is an occluder that increments QI by 1.

    A QI of 0 means the edge is fully visible (nothing blocks it).
    A QI of 1+ means one or more surfaces lie between the edge and the camera.

    Mirrors the C++ ViewMapBuilder::ComputeEdgesVisibility() logic.
    """
    from .grid import Grid, triangulate_winged_edge

    cam = view_map.camera
    triangles = triangulate_winged_edge(winged_edge)
    if not triangles:
        return view_map

    grid = Grid(triangles, cell_size=grid_cell_size)

    # Build a mapping from WFace ID to the triangle indices that make up that face.
    # This is used to skip coincident faces during ray casting (a face cannot
    # occlude itself).
    shape = winged_edge.shape
    face_triangles: dict[int, list[int]] = {}
    tri_idx = 0
    for wface in shape.faces:
        vids = wface.vertex_ids
        num_tris = len(vids) - 2
        face_triangles[wface.id] = list(range(tri_idx, tri_idx + num_tris))
        tri_idx += num_tris

    # Map from mesh edge key to WFace IDs for coincident-plane skipping.
    edge_faces: dict[int, list[int]] = {}
    for we in shape.edges:
        face_ids = list(we.adjacent_face_ids)
        if face_ids:
            edge_faces[we.id] = face_ids

    # For each WEdge, map to its two face normals (for coincident plane checks)
    wedge_normals: dict[int, tuple[Vec3, ...]] = {}
    for we in shape.edges:
        faces = shape.faces_of_edge(we.id)
        wedge_normals[we.id] = tuple(f.normal for f in faces)

    new_view_edges: list[ViewEdge] = []
    for ve in view_map.view_edges:
        # Walk the FEdge chain and compute QI at each midpoint
        qi_values: list[int] = []
        fid = ve.edge_a
        seen: set[int] = set()
        while fid is not None and fid not in seen:
            seen.add(fid)
            fe = view_map.fedges[fid]

            # 3D midpoint of this FEdge
            sv_a = view_map.svertices[fe.vertex_a]
            sv_b = view_map.svertices[fe.vertex_b]
            center = (
                (sv_a.point_3d[0] + sv_b.point_3d[0]) * 0.5,
                (sv_a.point_3d[1] + sv_b.point_3d[1]) * 0.5,
                (sv_a.point_3d[2] + sv_b.point_3d[2]) * 0.5,
            )

            # Ray direction: from edge midpoint toward the camera
            ray_dir = (
                cam.position[0] - center[0],
                cam.position[1] - center[1],
                cam.position[2] - center[2],
            )
            ray_len = math.sqrt(sum(c * c for c in ray_dir))
            if ray_len < 1e-10:
                qi_values.append(0)
                fid = fe.next_edge
                continue

            # Face IDs of the triangles that form the same faces as this edge.
            # These should NOT count as occluders (coincident check).
            mesh_key = fe.mesh_edge_key
            if mesh_key is not None:
                # Find the WEdge ID that matches this mesh key
                exclude_tris: set[int] = set()
                for we in shape.edges:
                    if we.key == mesh_key:
                        for face_id in we.adjacent_face_ids:
                            for ti in face_triangles.get(face_id, []):
                                exclude_tris.add(ti)
                        break
            else:
                exclude_tris = set()

            # Cast ray
            hits = grid.ray_cast(center, ray_dir, ray_len)
            qi = 0
            for t, hit_tri in hits:
                if t <= 0.0 or t >= ray_len:
                    continue
                if hit_tri in exclude_tris:
                    continue
                # Also skip triangles whose normal is nearly perpendicular
                # to the ray (coincident plane check)
                tri = triangles[hit_tri]
                cos_angle = abs(dot(tri.normal, (ray_dir[0]/ray_len, ray_dir[1]/ray_len, ray_dir[2]/ray_len)))
                if cos_angle < 0.0001:
                    continue
                qi += 1

            qi_values.append(qi)
            fid = fe.next_edge

        # ViewEdge QI = mode (most frequent) of FEdge QIs
        final_qi = 0
        if qi_values:
            from collections import Counter
            final_qi = Counter(qi_values).most_common(1)[0][0]

        new_view_edges.append(
            ViewEdge(
                id=ve.id,
                edge_a=ve.edge_a,
                edge_b=ve.edge_b,
                vertex_a=ve.vertex_a,
                vertex_b=ve.vertex_b,
                nature=ve.nature,
                qi=final_qi,
            )
        )

    return ViewMap(
        camera=view_map.camera,
        svertices=view_map.svertices,
        fedges=view_map.fedges,
        view_vertices=view_map.view_vertices,
        view_edges=tuple(new_view_edges),
        view_shapes=view_map.view_shapes,
    )
