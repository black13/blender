"""Invariant checks for WingedEdge topology.

Run this directly to validate the winged-edge builder against a set of
invariants derived from the original C++ Freestyle winged-edge semantics.
Every check prints its result so you can see exactly what passes.
"""

from __future__ import annotations

import sys
from typing import Callable

from .mesh import Mesh
from .winged_edge import WEdge, WFace, WShape, WingedEdge, build_winged_edge


def make_plane() -> Mesh:
    return Mesh(
        vertices=(
            (-1.0, -1.0, 0.0),
            (1.0, -1.0, 0.0),
            (1.0, 1.0, 0.0),
            (-1.0, 1.0, 0.0),
        ),
        faces=((0, 1, 2, 3),),
    )


def make_cube() -> Mesh:
    return Mesh(
        vertices=(
            (-1.0, -1.0, -1.0),
            (1.0, -1.0, -1.0),
            (1.0, 1.0, -1.0),
            (-1.0, 1.0, -1.0),
            (-1.0, -1.0, 1.0),
            (1.0, -1.0, 1.0),
            (1.0, 1.0, 1.0),
            (-1.0, 1.0, 1.0),
        ),
        faces=(
            (4, 5, 6, 7),  # front  z=+1  normal  ( 0, 0,+1)
            (0, 3, 2, 1),  # back   z=-1  normal  ( 0, 0,-1)
            (0, 4, 7, 3),  # left   x=-1  normal  (-1, 0, 0)
            (1, 2, 6, 5),  # right  x=+1  normal  (+1, 0, 0)
            (3, 7, 6, 2),  # top    y=+1  normal  ( 0,+1, 0)
            (0, 1, 5, 4),  # bottom y=-1  normal  ( 0,-1, 0)
        ),
    )


class Check:
    """Collects pass/fail results with detailed messages."""

    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0
        self.failures: list[str] = []

    def ok(self, label: str) -> None:
        self.passed += 1
        print(f"  PASS  {label}")

    def fail(self, label: str, detail: str = "") -> None:
        self.failed += 1
        msg = f"  FAIL  {label}"
        if detail:
            msg += f"  → {detail}"
        print(msg)
        self.failures.append(msg)

    def check(self, label: str, condition: bool, detail: str = "") -> None:
        if condition:
            self.ok(label)
        else:
            self.fail(label, detail)

    def summary(self, name: str) -> int:
        total = self.passed + self.failed
        print(f"\n{name}: {self.passed}/{total} passed, {self.failed} failed")
        return self.failed


def validate(name: str, mesh: Mesh, we: WingedEdge) -> int:
    """Run all invariant checks and return the number of failures."""
    c = Check()
    shape = we.shape

    # ------------------------------------------------------------------
    # 1. Count parity
    # ------------------------------------------------------------------
    print(f"\n{'='*60}")
    print(f"VALIDATING: {name}")
    print(f"{'='*60}")

    print("\n— Count parity —")
    c.check("total_vertices matches mesh", we.total_vertices == len(mesh.vertices))
    c.check("total_edges matches mesh", we.total_edges == len(mesh.edges))
    c.check("total_faces matches mesh", we.total_faces == len(mesh.faces))

    # ------------------------------------------------------------------
    # 2. Vertex invariants
    # ------------------------------------------------------------------
    print("\n— Vertex invariants —")
    for v in shape.vertices:
        c.check(
            f"v{v.id} has position",
            v.position in mesh.vertices or v.position == mesh.vertices[v.id],
        )
        c.check(
            f"v{v.id} edge_ids are valid indices",
            all(0 <= eid < len(shape.edges) for eid in v.edge_ids),
        )
        for eid in v.edge_ids:
            we_edge = shape.edges[eid]
            c.check(
                f"v{v.id} ↔ e{eid} (edge references this vertex)",
                v.id == we_edge.vertex_a or v.id == we_edge.vertex_b,
                f"edge {eid} vertices=({we_edge.vertex_a},{we_edge.vertex_b}) does not include {v.id}",
            )

    # ------------------------------------------------------------------
    # 3. Edge invariants
    # ------------------------------------------------------------------
    print("\n— Edge invariants —")
    for we_edge in shape.edges:
        eid = we_edge.id
        # Vertex indices in range
        c.check(
            f"e{eid} vertex indices in range",
            0 <= we_edge.vertex_a < len(shape.vertices)
            and 0 <= we_edge.vertex_b < len(shape.vertices),
        )
        # Face references in range
        for fid in we_edge.adjacent_face_ids:
            c.check(
                f"e{eid} face {fid} exists",
                0 <= fid < len(shape.faces),
            )
        # Border check
        if we_edge.is_border:
            c.check(
                f"e{eid} border → exactly one face",
                len(we_edge.adjacent_face_ids) == 1,
                f"adjacent_face_ids={we_edge.adjacent_face_ids}",
            )
        else:
            c.check(
                f"e{eid} interior → exactly two faces",
                len(we_edge.adjacent_face_ids) == 2,
                f"adjacent_face_ids={we_edge.adjacent_face_ids}",
            )

    # ------------------------------------------------------------------
    # 4. Face invariants
    # ------------------------------------------------------------------
    print("\n— Face invariants —")
    for wf in shape.faces:
        fid = wf.id
        c.check(f"f{fid} vertex indices in range",
                 all(0 <= vid < len(shape.vertices) for vid in wf.vertex_ids))
        c.check(f"f{fid} edge indices in range",
                 all(0 <= eid < len(shape.edges) for eid in wf.edge_ids))
        c.check(f"f{fid} vertex_count == len(edge_ids)",
                 wf.vertex_count == len(wf.edge_ids))
        # Every vertex in the face must reference at least one of the face's edges
        for vid in wf.vertex_ids:
            v_edges = set(shape.vertices[vid].edge_ids)
            face_edge_set = set(wf.edge_ids)
            shared = v_edges & face_edge_set
            c.check(
                f"f{fid} v{vid} shares edges with face",
                len(shared) >= 2,
                f"v{vid} edges={sorted(v_edges)}, face edges={sorted(face_edge_set)}, shared={sorted(shared)}",
            )

    # ------------------------------------------------------------------
    # 5. Edge-Face mutual consistency
    #    Every edge listed in a face's edge_ids must reference that face.
    # ------------------------------------------------------------------
    print("\n— Edge↔Face mutual consistency —")
    for wf in shape.faces:
        fid = wf.id
        for eid in wf.edge_ids:
            we_edge = shape.edges[eid]
            c.check(
                f"e{eid} (in f{fid}) references face {fid}",
                fid in we_edge.adjacent_face_ids,
                f"e{eid} faces={we_edge.adjacent_face_ids}, expected {fid}",
            )

    # ------------------------------------------------------------------
    # 6. Face cycle continuity
    #    Walking around a face's edge_ids, each edge's "next" vertex must
    #    be the "previous" vertex of the next edge.
    # ------------------------------------------------------------------
    print("\n— Face cycle continuity —")
    for wf in shape.faces:
        n = len(wf.edge_ids)
        if n < 3:
            continue
        for i in range(n):
            e_curr = shape.edges[wf.edge_ids[i]]
            e_next = shape.edges[wf.edge_ids[(i + 1) % n]]
            # The vertex shared by current and next edge
            curr_verts = {e_curr.vertex_a, e_curr.vertex_b}
            next_verts = {e_next.vertex_a, e_next.vertex_b}
            shared = curr_verts & next_verts
            c.check(
                f"f{wf.id} edge[{i}]→edge[{(i+1)%n}] share a vertex",
                len(shared) == 1,
                f"e{e_curr.id} verts={curr_verts}, e{e_next.id} verts={next_verts}, shared={shared}",
            )
            if len(shared) == 1:
                sv = shared.pop()
                # Verify sv is in the face's vertex_ids
                c.check(
                    f"f{wf.id} shared vertex {sv} in face",
                    sv in wf.vertex_ids,
                )

    # ------------------------------------------------------------------
    # 7. Edge deduplication
    #    No two edges should have the same unordered vertex pair.
    # ------------------------------------------------------------------
    print("\n— Edge deduplication —")
    seen_keys: set[frozenset[int]] = set()
    for we_edge in shape.edges:
        key = frozenset((we_edge.vertex_a, we_edge.vertex_b))
        c.check(
            f"e{we_edge.id} unique key {sorted(key)}",
            key not in seen_keys,
            f"duplicate of edge with vertices {sorted(key)}",
        )
        seen_keys.add(key)

    # ------------------------------------------------------------------
    # 8. Vertex edge_ids completeness
    #    Every edge that references a vertex must appear in that vertex's edge_ids.
    # ------------------------------------------------------------------
    print("\n— Vertex edge_ids completeness —")
    for we_edge in shape.edges:
        for vid in (we_edge.vertex_a, we_edge.vertex_b):
            c.check(
                f"e{we_edge.id} ↔ v{vid} (vertex lists this edge)",
                we_edge.id in shape.vertices[vid].edge_ids,
                f"v{vid} edge_ids={shape.vertices[vid].edge_ids}",
            )

    # ------------------------------------------------------------------
    # 9. Border edge detection against mesh
    #    An edge is border in WE iff it was border in the original Mesh.
    # ------------------------------------------------------------------
    print("\n— Border edge parity with Mesh —")
    mesh_border_keys = set()
    for mesh_edge in mesh.edges:
        if len(mesh_edge.faces) == 1:
            mesh_border_keys.add(mesh_edge.key)

    we_border_keys = set()
    for we_edge in shape.edges:
        if we_edge.is_border:
            we_border_keys.add(we_edge.key)

    c.check(
        "border edge keys match between Mesh and WingedEdge",
        mesh_border_keys == we_border_keys,
        f"Mesh borders={sorted(mesh_border_keys)}, WE borders={sorted(we_border_keys)}",
    )

    # ------------------------------------------------------------------
    # 10. Face normals are non-zero
    # ------------------------------------------------------------------
    print("\n— Face normals —")
    for wf in shape.faces:
        length_squared = sum(c * c for c in wf.normal)
        c.check(
            f"f{wf.id} normal is non-zero",
            length_squared > 0.99,
            f"normal={wf.normal}, length²={length_squared:.6f}",
        )

    return c.summary(name)


def main() -> int:
    meshes = {
        "plane (1 face)": make_plane(),
        "cube (6 faces)": make_cube(),
    }

    total_failures = 0
    for name, mesh in meshes.items():
        we = build_winged_edge(mesh)
        total_failures += validate(name, mesh, we)

    if total_failures == 0:
        print("\n✓ All invariant checks passed.")
    else:
        print(f"\n✗ {total_failures} invariant check(s) failed.")
    return 0 if total_failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
