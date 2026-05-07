"""ViewMap builder — constructs the 2D image-space graph from WingedEdge.

Separated from the ViewMap data structures to match the C++ separation:
  view_map/ViewMap.h       → view_map.py (data)
  view_map/ViewMapBuilder  → view_map_builder.py (this file)
  view_map/ViewEdgeXBuilder → internal helper functions here

The builder pipeline:
  WingedEdge → compute_initial_view_edges → ViewMap (step 1)
             → compute_edges_visibility    → ViewMap+QI (step 4)
"""

from __future__ import annotations

import math
from collections import Counter

from .camera import Camera
from .chaining import chain_feature_edges
from .features import (
    FeatureEdge,
    classify_feature_edges_we,
    classify_material_boundaries,
    classify_ridges_and_valleys,
    classify_suggestive_contours,
)
from .geom import Vec2, Vec3, dot, sub
from .mesh import EdgeKey
from .view_map import FEdge, SVertex, ViewEdge, ViewMap, ViewShape, ViewVertex
from .winged_edge import WingedEdge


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
    include_material_boundaries: bool = False,
    include_suggestive_contours: bool = False,
    include_ridges_and_valleys: bool = False,
    curvature_threshold: float = 0.05,
    dkr_threshold: float = 0.0,
) -> ViewMap:
    """Build the initial ViewMap from a WingedEdge and camera.

    Mirrors the C++ ViewMapBuilder::computeInitialViewEdges() which calls
    ViewEdgeXBuilder::BuildViewEdges() for sharp feature edges.
    """
    shape = winged_edge.shape

    # Step 1 — project vertices → SVertices
    svertices = _build_svertices(shape, camera)

    # Step 2 — classify feature edges
    feature_edges = classify_feature_edges_we(
        winged_edge, camera,
        crease_angle_degrees=crease_angle_degrees,
        include_border=include_border,
        include_silhouette=include_silhouette,
        include_crease=include_crease,
        include_edge_mark=include_edge_mark,
    )

    if include_material_boundaries:
        mb_edges = classify_material_boundaries(winged_edge)
        feature_edges.extend(mb_edges)

    if include_suggestive_contours:
        sc_edges = classify_suggestive_contours(winged_edge, camera, dkr_threshold=dkr_threshold)
        feature_edges.extend(sc_edges)

    if include_ridges_and_valleys:
        rv_edges = classify_ridges_and_valleys(winged_edge, camera, curvature_threshold=curvature_threshold)
        feature_edges.extend(rv_edges)

    if not feature_edges:
        return ViewMap(camera=camera, svertices=svertices, fedges=(), view_vertices=(), view_edges=(), view_shapes=())

    wv_to_sv: dict[int, int] = {i: i for i in range(len(shape.vertices))}

    # Step 3 — create FEdges
    fedges, _feature_lookup = _build_fedges(feature_edges, wv_to_sv)

    # Step 4 — chain FEdges into ViewEdges
    view_edges, view_vertices = _chain_view_edges(fedges)

    # Step 5 — assemble ViewMap
    return ViewMap(
        camera=camera,
        svertices=svertices,
        fedges=tuple(fedges),
        view_vertices=view_vertices,
        view_edges=view_edges,
        view_shapes=(ViewShape(id=0, name=shape.name,
                               vertex_ids=tuple(vv.id for vv in view_vertices),
                               edge_ids=tuple(ve.id for ve in view_edges)),),
    )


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
    """Create FEdges from classified feature edges."""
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
            natures=fe.kinds,
            mesh_edge_key=fe.key,
        )
        fedges.append(fedge)
        lookup[fe.key] = idx
    return fedges, lookup


def _chain_view_edges(
    fedges: list[FEdge],
) -> tuple[tuple[ViewEdge, ...], tuple[ViewVertex, ...]]:
    """Chain FEdges into ViewEdges by walking the adjacency graph."""
    vertex_fedges: dict[int, list[int]] = {}
    for fe in fedges:
        for sv_id in (fe.vertex_a, fe.vertex_b):
            vertex_fedges.setdefault(sv_id, []).append(fe.id)

    # Also count same-nature incident FEdges per vertex per nature
    vertex_nature_degree: dict[tuple[int, str], int] = {}
    for fe in fedges:
        for sv_id in (fe.vertex_a, fe.vertex_b):
            key = (sv_id, fe.nature)
            vertex_nature_degree[key] = vertex_nature_degree.get(key, 0) + 1

    natures = [fe.nature for fe in fedges]
    visited = [False] * len(fedges)
    next_edge: list[int | None] = [None] * len(fedges)
    prev_edge: list[int | None] = [None] * len(fedges)
    view_edges: list[ViewEdge] = []
    view_vertices: list[ViewVertex] = []
    next_vv_id = 0

    def _ensure_view_vertex(sv_id: int) -> int:
        nonlocal next_vv_id
        for vv in view_vertices:
            if vv.svertex == sv_id:
                return vv.id
        vv = ViewVertex(id=next_vv_id, nature=frozenset({"NON_T_VERTEX"}), svertex=sv_id)
        next_vv_id += 1
        view_vertices.append(vv)
        return vv.id

    for start_idx in range(len(fedges)):
        if visited[start_idx]:
            continue
        chain_ids: list[int] = [start_idx]
        visited[start_idx] = True
        directions: list[bool] = [True]
        walk_from = fedges[start_idx].vertex_b
        current = start_idx

        while True:
            fe = fedges[current]
            # Break at corners: vertex where same-nature degree != 2
            if vertex_nature_degree.get((walk_from, fe.nature), 0) != 2:
                break
            candidates = [
                fid for fid in vertex_fedges.get(walk_from, [])
                if fid != current and not visited[fid] and natures[fid] == fe.nature
            ]
            if len(candidates) != 1:
                break
            nxt = candidates[0]
            nxt_fe = fedges[nxt]
            if nxt_fe.vertex_a == walk_from:
                directions.append(True)
                next_end = nxt_fe.vertex_b
            else:
                directions.append(False)
                next_end = nxt_fe.vertex_a
            next_edge[current] = nxt
            prev_edge[nxt] = current
            chain_ids.append(nxt)
            visited[nxt] = True
            current = nxt
            walk_from = next_end

        first_fe = fedges[chain_ids[0]]
        last_fe = fedges[chain_ids[-1]]
        start_sv = first_fe.vertex_a
        last_dir = directions[-1]
        end_sv = last_fe.vertex_b if last_dir else last_fe.vertex_a
        is_loop = (end_sv == start_sv)

        if is_loop:
            next_edge[chain_ids[-1]] = chain_ids[0]
            prev_edge[chain_ids[0]] = chain_ids[-1]
            start_vv_id = 0
            end_vv_id = 0
        else:
            start_vv_id = _ensure_view_vertex(start_sv)
            end_vv_id = _ensure_view_vertex(end_sv)

        for i, fid in enumerate(chain_ids):
            nxt = next_edge[fid]
            prv = prev_edge[fid]
            fedges[fid] = FEdge(
                id=fid, vertex_a=fedges[fid].vertex_a, vertex_b=fedges[fid].vertex_b,
                nature=fedges[fid].nature, natures=fedges[fid].natures,
                mesh_edge_key=fedges[fid].mesh_edge_key,
                next_edge=nxt, prev_edge=prv, view_edge=len(view_edges),
            )

        view_edges.append(ViewEdge(
            id=len(view_edges), edge_a=chain_ids[0], edge_b=chain_ids[-1],
            vertex_a=start_vv_id, vertex_b=end_vv_id, nature=first_fe.nature,
            natures=first_fe.natures, closed=is_loop,
        ))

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

    Ray-casts from each FEdge midpoint toward the camera, counting occluding
    triangles.  QI=0 means fully visible.  Mirrors C++ ComputeEdgesVisibility().
    """
    from .grid import Grid, triangulate_winged_edge

    cam = view_map.camera
    triangles = triangulate_winged_edge(winged_edge)
    if not triangles:
        return view_map

    grid = Grid(triangles, cell_size=grid_cell_size)
    shape = winged_edge.shape

    face_triangles: dict[int, list[int]] = {}
    tri_idx = 0
    for wface in shape.faces:
        vids = wface.vertex_ids
        num_tris = len(vids) - 2
        face_triangles[wface.id] = list(range(tri_idx, tri_idx + num_tris))
        tri_idx += num_tris

    new_view_edges: list[ViewEdge] = []
    for ve in view_map.view_edges:
        qi_values: list[int] = []
        fid = ve.edge_a
        seen: set[int] = set()
        while fid is not None and fid not in seen:
            seen.add(fid)
            fe = view_map.fedges[fid]
            sv_a = view_map.svertices[fe.vertex_a]
            sv_b = view_map.svertices[fe.vertex_b]
            center = (
                (sv_a.point_3d[0] + sv_b.point_3d[0]) * 0.5,
                (sv_a.point_3d[1] + sv_b.point_3d[1]) * 0.5,
                (sv_a.point_3d[2] + sv_b.point_3d[2]) * 0.5,
            )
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

            exclude_tris: set[int] = set()
            mesh_key = fe.mesh_edge_key
            if mesh_key is not None:
                for we in shape.edges:
                    if we.key == mesh_key:
                        for face_id in we.adjacent_face_ids:
                            for ti in face_triangles.get(face_id, []):
                                exclude_tris.add(ti)
                        break

            hits = grid.ray_cast(center, ray_dir, ray_len)
            qi = 0
            for t, hit_tri in hits:
                if t <= 0.0 or t >= ray_len:
                    continue
                if hit_tri in exclude_tris:
                    continue
                tri = triangles[hit_tri]
                cos_angle = abs(dot(tri.normal, (ray_dir[0]/ray_len, ray_dir[1]/ray_len, ray_dir[2]/ray_len)))
                if cos_angle < 0.0001:
                    continue
                qi += 1

            qi_values.append(qi)
            fid = fe.next_edge

        final_qi = Counter(qi_values).most_common(1)[0][0] if qi_values else 0
        new_view_edges.append(ViewEdge(
            id=ve.id, edge_a=ve.edge_a, edge_b=ve.edge_b,
            vertex_a=ve.vertex_a, vertex_b=ve.vertex_b,
            nature=ve.nature, natures=ve.natures, qi=final_qi, closed=ve.closed,
        ))

    return ViewMap(
        camera=view_map.camera, svertices=view_map.svertices, fedges=view_map.fedges,
        view_vertices=view_map.view_vertices, view_edges=tuple(new_view_edges),
        view_shapes=view_map.view_shapes,
    )


# ---------------------------------------------------------------------------
# compute_t_vertices — Step 2 of ViewMapBuilder pipeline
# ---------------------------------------------------------------------------


def _segments_intersect_2d(
    a: Vec2, b: Vec2, c: Vec2, d: Vec2,
) -> Vec2 | None:
    """Return the 2D intersection point of segments AB and CD, or None."""
    x1, y1 = a
    x2, y2 = b
    x3, y3 = c
    x4, y4 = d
    denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(denom) < 1e-12:
        return None
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / denom
    u = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / denom
    eps = 1e-9
    if eps < t < 1.0 - eps and eps < u < 1.0 - eps:
        px = x1 + t * (x2 - x1)
        py = y1 + t * (y2 - y1)
        return (px, py)
    return None


def compute_t_vertices(
    view_map: ViewMap,
    winged_edge: WingedEdge,
) -> tuple[ViewMap, dict[int, tuple[int, int]]]:
    """Detect 2D edge crossings and create TVertices (ViewMapBuilder Step 2).

    Returns (updated_view_map, tvertex_to_fedges) where the dict maps
    TVertex ID → (fedge_id_a, fedge_id_b) — the two FEdges that cross.
    """
    sv_by_id = {sv.id: sv for sv in view_map.svertices}

    segments: list[tuple[int, Vec2, Vec2, int]] = []
    for fe in view_map.fedges:
        sv_a = sv_by_id[fe.vertex_a]
        sv_b = sv_by_id[fe.vertex_b]
        segments.append((fe.id, sv_a.point_2d, sv_b.point_2d, fe.view_edge or -1))

    new_svert_list: list[SVertex] = list(view_map.svertices)
    new_vvert_list: list[ViewVertex] = list(view_map.view_vertices)
    tvertex_map: dict[int, tuple[int, int]] = {}
    next_sv_id = len(new_svert_list)
    next_vv_id = len(new_vvert_list)

    for i in range(len(segments)):
        idi, ai, bi, vei = segments[i]
        for j in range(i + 1, len(segments)):
            idj, aj, bj, vej = segments[j]
            if vei >= 0 and vei == vej:
                continue
            if ai == aj or ai == bj or bi == aj or bi == bj:
                continue
            pt2d = _segments_intersect_2d(ai, bi, aj, bj)
            if pt2d is None:
                continue

            # Interpolate 3D on edge i
            len_i = math.hypot(bi[0] - ai[0], bi[1] - ai[1])
            t_i = math.hypot(pt2d[0] - ai[0], pt2d[1] - ai[1]) / max(len_i, 1e-10)
            sv_a3d = sv_by_id[view_map.fedges[idi].vertex_a].point_3d
            sv_b3d = sv_by_id[view_map.fedges[idi].vertex_b].point_3d
            pt3d: Vec3 = (
                sv_a3d[0] + t_i * (sv_b3d[0] - sv_a3d[0]),
                sv_a3d[1] + t_i * (sv_b3d[1] - sv_a3d[1]),
                sv_a3d[2] + t_i * (sv_b3d[2] - sv_a3d[2]),
            )

            sv_front = SVertex(id=next_sv_id, point_3d=pt3d, point_2d=pt2d)
            sv_back = SVertex(id=next_sv_id + 1, point_3d=pt3d, point_2d=pt2d)
            next_sv_id += 2
            new_svert_list.append(sv_front)
            new_svert_list.append(sv_back)

            tv = ViewVertex(
                id=next_vv_id,
                nature=frozenset({"T_VERTEX"}),
                front_svertex=sv_front.id,
                back_svertex=sv_back.id,
            )
            next_vv_id += 1
            new_vvert_list.append(tv)
            tvertex_map[tv.id] = (idi, idj)

    return (
        ViewMap(
            camera=view_map.camera,
            svertices=tuple(new_svert_list),
            fedges=view_map.fedges,
            view_vertices=tuple(new_vvert_list),
            view_edges=view_map.view_edges,
            view_shapes=view_map.view_shapes,
        ),
        tvertex_map,
    )


# ---------------------------------------------------------------------------
# split_fedges_at_tvertices — split FEdges at TVertex crossings
# ---------------------------------------------------------------------------


def split_fedges_at_tvertices(
    view_map: ViewMap,
    tvertex_map: dict[int, tuple[int, int]],
) -> ViewMap:
    """Split FEdges at T-vertex intersection points.

    For each TVertex, the two crossing FEdges are split into four.
    SVertices at the intersection are shared where they belong to the
    same edge.  ViewEdges are rebuilt with the updated FEdge chains.
    """
    if not tvertex_map:
        return view_map

    tvertex_by_id = {vv.id: vv for vv in view_map.view_vertices}
    sv_by_id = {**{sv.id: sv for sv in view_map.svertices}}

    # Collect splits per FEdge: fedge_id → list of split points (t, sv_id)
    splits: dict[int, list[tuple[float, int]]] = {}
    tvertex_to_splits: dict[int, list[int]] = {}  # TV id → new FEdge ids
    next_sv_id = len(sv_by_id)
    next_fe_id = len(view_map.fedges)
    new_sverts: list[SVertex] = []
    new_fedges: list[FEdge] = list(view_map.fedges)
    fedges_modified: set[int] = set()

    for tv_id, (fa_id, fb_id) in tvertex_map.items():
        tv = tvertex_by_id[tv_id]
        front_sv = sv_by_id[tv.front_svertex]
        back_sv = sv_by_id[tv.back_svertex]

        for fe_id, split_sv in [(fa_id, front_sv), (fb_id, back_sv)]:
            fe = view_map.fedges[fe_id]
            pa = sv_by_id[fe.vertex_a].point_2d
            pb = sv_by_id[fe.vertex_b].point_2d
            # t parameter along the FEdge: fraction from vertex_a toward vertex_b
            full_len = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
            if full_len < 1e-10:
                t = 0.5
            else:
                t = math.hypot(split_sv.point_2d[0] - pa[0],
                               split_sv.point_2d[1] - pa[1]) / full_len
                t = max(0.001, min(0.999, t))

            splits.setdefault(fe_id, []).append((t, split_sv.id))
            fedges_modified.add(fe_id)

    # Split modified FEdges
    new_edge_links: dict[int, list[int]] = {}  # fe_id → ordered new FEdge ids
    for fe_id in sorted(fedges_modified):
        fe = view_map.fedges[fe_id]
        pts = sorted(splits[fe_id], key=lambda x: x[0])

        # Build chain: vertex_a → split_0 → split_1 → ... → vertex_b
        chain: list[int] = []
        prev_id: int | None = fe_id  # start with the original (will be replaced)
        start_sv = fe.vertex_a

        for t, sv_id in pts:
            new_fe = FEdge(
                id=next_fe_id,
                vertex_a=start_sv,
                vertex_b=sv_id,
                nature=fe.nature,
                natures=fe.natures,
                mesh_edge_key=fe.mesh_edge_key,
                prev_edge=prev_id if prev_id != fe_id else None,
                view_edge=fe.view_edge,
            )
            new_fedges.append(new_fe)
            chain.append(next_fe_id)

            # New SV if needed (the split point SV should already exist in the map,
            # but make sure it's in the new list with both front/back SVertex ids)
            # front_sv and back_sv are already created by compute_t_vertices

            start_sv = sv_id
            prev_id = next_fe_id
            next_fe_id += 1

        # Final segment: last split → vertex_b
        final_fe = FEdge(
            id=next_fe_id,
            vertex_a=start_sv,
            vertex_b=fe.vertex_b,
            nature=fe.nature,
            natures=fe.natures,
            mesh_edge_key=fe.mesh_edge_key,
            prev_edge=prev_id,
            next_edge=fe.next_edge,
            view_edge=fe.view_edge,
        )
        new_fedges.append(final_fe)
        chain.append(next_fe_id)
        next_fe_id += 1

        new_edge_links[fe_id] = chain

    # Update FEdge linked list: connect the new edges properly
    for fe_id, chain in new_edge_links.items():
        fe = view_map.fedges[fe_id]
        # Link internal chain
        for k in range(len(chain) - 1):
            a_fe = new_fedges[chain[k]]
            b_fe = new_fedges[chain[k + 1]]
            # We can mutate now? No — FEdge is frozen. Need to replace.
            new_fedges[chain[k]] = FEdge(
                id=a_fe.id, vertex_a=a_fe.vertex_a, vertex_b=a_fe.vertex_b,
                nature=a_fe.nature, natures=a_fe.natures, mesh_edge_key=a_fe.mesh_edge_key,
                next_edge=b_fe.id, prev_edge=a_fe.prev_edge,
                view_edge=a_fe.view_edge,
            )
            new_fedges[chain[k + 1]] = FEdge(
                id=b_fe.id, vertex_a=b_fe.vertex_a, vertex_b=b_fe.vertex_b,
                nature=b_fe.nature, natures=b_fe.natures, mesh_edge_key=b_fe.mesh_edge_key,
                next_edge=b_fe.next_edge, prev_edge=a_fe.id,
                view_edge=b_fe.view_edge,
            )
        # Link into the surrounding chain
        if fe.prev_edge is not None and fe.prev_edge < len(new_fedges) and fe.prev_edge not in fedges_modified:
            pfe = new_fedges[fe.prev_edge]
            new_fedges[fe.prev_edge] = FEdge(
                id=pfe.id, vertex_a=pfe.vertex_a, vertex_b=pfe.vertex_b,
                nature=pfe.nature, natures=pfe.natures, mesh_edge_key=pfe.mesh_edge_key,
                next_edge=chain[0], prev_edge=pfe.prev_edge,
                view_edge=pfe.view_edge,
            )
            new_fedges[chain[0]] = FEdge(
                id=new_fedges[chain[0]].id,
                vertex_a=new_fedges[chain[0]].vertex_a,
                vertex_b=new_fedges[chain[0]].vertex_b,
                nature=new_fedges[chain[0]].nature,
                natures=new_fedges[chain[0]].natures,
                mesh_edge_key=new_fedges[chain[0]].mesh_edge_key,
                next_edge=new_fedges[chain[0]].next_edge,
                prev_edge=fe.prev_edge,
                view_edge=new_fedges[chain[0]].view_edge,
            )

    # Rebuild ViewEdges that were affected
    affected_ves: set[int] = set()
    for fe_id in fedges_modified:
        fe = view_map.fedges[fe_id]
        if fe.view_edge is not None:
            affected_ves.add(fe.view_edge)

    new_view_edges: list[ViewEdge] = list(view_map.view_edges)
    for ve_id in affected_ves:
        ve = view_map.view_edges[ve_id]
        # Walk the FEdge chain from edge_a to edge_b through the split
        fedge_ids: list[int] = []
        fe = new_fedges[ve.edge_a] if ve.edge_a not in fedges_modified else new_fedges[new_edge_links[ve.edge_a][0]]
        while fe.id is not None:
            fedge_ids.append(fe.id)
            if fe.next_edge is None or fe.next_edge == ve.edge_b or (
                fe.next_edge not in fedges_modified and fe.next_edge is not None
            ):
                if fe.next_edge is not None:
                    fedge_ids.append(fe.next_edge)
                break
            # Follow through split chains
            next_id = fe.next_edge
            if next_id in new_edge_links:
                next_id = new_edge_links[next_id][0]
            if next_id is not None and next_id < len(new_fedges):
                fe = new_fedges[next_id]
            else:
                break

        edge_a = fedge_ids[0] if fedge_ids else ve.edge_a
        edge_b = fedge_ids[-1] if fedge_ids else ve.edge_b
        new_view_edges[ve_id] = ViewEdge(
            id=ve.id, edge_a=edge_a, edge_b=edge_b,
            vertex_a=ve.vertex_a, vertex_b=ve.vertex_b,
            nature=ve.nature, natures=ve.natures, qi=ve.qi, closed=ve.closed,
        )

    return ViewMap(
        camera=view_map.camera,
        svertices=tuple(new_svert_list) if new_sverts else view_map.svertices,
        fedges=tuple(new_fedges),
        view_vertices=view_map.view_vertices,
        view_edges=tuple(new_view_edges),
        view_shapes=view_map.view_shapes,
    )
