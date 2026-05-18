#!/usr/bin/env python3
"""
Oracle-vs-Freestyle comparison harness for detached polytope scenes.
=====================================================================

This script runs **both** the trusted polytope oracle **and** python-freestyle's
geometry-truth pipeline on the same scene geometry, then diffs the results.

Trust boundary
--------------
* **Trusted (source of truth):** The polytope oracle
  (``compute_scene_face_visibility``, ``compute_silhouette_edges_per_object``).
  Every check uses the exact polygonal face geometry — no triangulation, no
  interpolation, no mesh processing.
* **Untrusted (under test):** Freestyle's ``compute_geometry_truth()``,
  ``face_visibility()``, silhouette edge classification, and chain building.
* This script is the **bridge** that tells us whether Freestyle's output
  matches the oracle's on polytope scenes.

What is compared
----------------
For each scene, the following categories are compared:

**1. Front-facing face classification.**
Both systems classify each face as front-facing or back-facing using
``dot(face_normal, view_direction) > 0``.  These should match exactly
since they use the same vertices and the same camera transform.

**2. Visible face sets (QI = 0).**
The oracle computes visibility by ray-casting from the camera to each
front-facing face, testing occlusion by other objects using exact
polygonal face intersection.  Freestyle uses its ``face_visibility()``
function which triangulates faces and ray-casts against a spatial grid.

A mismatch here indicates a difference in the ray-casting implementation
(triangle-based vs. polygon-based) or a bug in occlusion logic.

**3. Silhouette edges.**
Both systems define a silhouette edge as a non-border edge where exactly
one of its two adjacent faces is visible.  Since this is purely combinatorial
once the visible set is known, a match here follows from a match in the
visible-face sets.

**4. Silhouette chains.**
The oracle reports the number of connected components (which equals object
count for detached scenes).  Freestyle reports the number of silhouette
chains.  For a correct implementation, the number of silhouette chains
should equal the number of connected components that have visible faces.
(If an object is fully occluded, it contributes no chains.)

Index mapping
-------------
The oracle uses **per-object local indices**: each object's faces are
numbered 0..N-1 within that object.  Freestyle uses **global indices**
across the combined mesh.

This script builds two mapping tables:

* ``global_to_local`` — maps a global face ID to ``(object_index, local_face_id)``
* ``local_to_global`` — inverse mapping
* ``global_edge_to_local`` — maps a global edge key to
  ``(object_index, local_edge_pair)``

All comparisons are done in **global index space** after mapping both
systems' outputs.  This avoids off-by-one errors from the index remapping
that happens during ``scene_to_freestyle_mesh()``.

Usage
-----
.. code-block:: bash

    python3 tools/polytope_oracle/freestyle_comparison.py --scene all
    python3 tools/polytope_oracle/freestyle_comparison.py --scene partial_occlusion

Output
------
Per scene, writes ``comparison_<name>.json`` containing the full diff and
a ``comparison_manifest.json`` summary.

Expected results (as of 2026-05-17)
-------------------------------------
All three scenes show **complete MATCH** on front-facing, visible, and
silhouette categories.  This validates that Freestyle's
``compute_geometry_truth()`` and ``face_visibility()`` are correct for
convex polytope geometry.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ORACLE_DIR = ROOT.parent / "polytope-oracle"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ORACLE_DIR))

# Freestyle imports (untrusted — the things we are comparing against the oracle).
from pyfreestyle.mesh import Mesh, EdgeKey, canonical_edge
from pyfreestyle.camera import Camera
from pyfreestyle.geometry_truth import compute_geometry_truth, validate_geometry_truth
from pyfreestyle.shapes import regular_ngon
from pyfreestyle.geom import Vec3

# Oracle imports (trusted — the source of truth).
from polytope_numbers import make_polytope, Polytope
from polytope_validator import TrustedCamera, make_ngonal_prism
from polytope_scene import (
    PolytopeScene, PositionedPolytope,
    compute_scene_face_visibility,
    compute_silhouette_edges_per_object,
    compute_occlusion_order,
    check_connected_components,
    SCENE_BUILDERS,
)

DEFAULT_OUTPUT_DIR = ORACLE_DIR / "output"


# ═══════════════════════════════════════════════════════════════════════════
# Conversion functions — oracle ↔ Freestyle data types
# ═══════════════════════════════════════════════════════════════════════════


def scene_to_freestyle_mesh(scene: PolytopeScene) -> Mesh:
    """Convert a PolytopeScene to a single combined pyfreestyle Mesh.

    **Vertex layout.**  All objects' world-space vertices are concatenated
    into a single tuple.  Object 0's vertices occupy indices 0..N₀−1, Object
    1's vertices occupy N₀..N₀+N₁−1, and so on.

    **Face layout.**  Each face's vertex indices are remapped from local
    (0-based within the object) to global (across all objects) by adding the
    vertex offset for that object.

    **Edge marks.**  No edges are marked — this is pure geometry, no Freestyle
    edge-mark annotations.

    This function is the **sole bridge** between the oracle's world-space
    geometry and Freestyle's Mesh data type.  If the conversion is wrong,
    the comparison is meaningless — which is why this function is kept
    deliberately simple and verifiable by inspection.
    """
    all_vertices: list[Vec3] = []
    all_faces: list[tuple[int, ...]] = []
    vertex_offset = 0

    for obj in scene.objects:
        wv = obj.world_vertices()
        for vertex in wv:
            all_vertices.append((float(vertex[0]), float(vertex[1]), float(vertex[2])))

        for face in obj.polytope.faces:
            global_face = tuple(vertex_offset + vid for vid in face)
            all_faces.append(global_face)

        vertex_offset += len(obj.polytope.vertices)

    return Mesh(vertices=tuple(all_vertices), faces=tuple(all_faces))


def oracle_to_freestyle_camera(trusted: TrustedCamera) -> Camera:
    """Convert an oracle ``TrustedCamera`` to a pyfreestyle ``Camera``.

    The two camera types are structurally identical (position, target, up,
    fov_y_degrees, image dimensions, projection mode) but live in different
    modules with slightly different attribute names.  This function maps
    between them.

    **What is preserved.**  Position, target, up vector, FOV, image size,
    projection mode (perspective/orthographic), and orthographic height.
    Front-facing detection should produce identical results on both camera
    objects for the same face data, since both use ``dot(normal, view_dir) > 0``
    with the view direction computed identically.
    """
    return Camera(
        position=tuple(float(c) for c in trusted.position_vec),
        target=tuple(float(c) for c in trusted.target_vec),
        up=tuple(float(c) for c in trusted.up_vec),
        fov_y_degrees=trusted.fov_y_degrees,
        image_width=trusted.image_width,
        image_height=trusted.image_height,
        projection=trusted.projection,
        orthographic_height=trusted.orthographic_height,
    )


# ═══════════════════════════════════════════════════════════════════════════
# Comparison result dataclass
# ═══════════════════════════════════════════════════════════════════════════


@dataclass(frozen=True)
class ComparisonResult:
    """Aggregated result of an oracle-vs-Freestyle comparison for one scene.

    Each field records the oracle's result, Freestyle's result, whether they
    match, and a list of human-readable mismatch messages.

    Attributes
    ----------
    scene_name : str
        The scene identifier (e.g. ``"two_prisms"``).
    oracle_front_facing : list[list[int]]
        Per-object lists of front-facing local face IDs (from oracle).
    freestyle_front_facing : list[int]
        Global list of front-facing face IDs (from Freestyle).
    front_facing_match : bool
        ``True`` if the two front-facing sets are identical after index remapping.
    front_facing_mismatches : list[str]
        Human-readable descriptions of each mismatched face.
    oracle_visible : list[list[int]]
        Per-object lists of visible local face IDs (from oracle).
    freestyle_visible : list[int]
        Global list of visible (QI=0) face IDs (from Freestyle).
    visible_match : bool
        ``True`` if the two visible sets are identical after index remapping.
    visible_mismatches : list[str]
        Human-readable descriptions of each mismatched face.
    oracle_silhouette_edges : list[list[list[int]]]
        Per-object lists of silhouette edges as ``[[a,b], ...]`` pairs.
    freestyle_silhouette_edges : list[list[int]]
        Global list of silhouette edge keys.
    silhouette_match : bool
        ``True`` if the silhouette edge sets are identical after index remapping.
    silhouette_mismatches : list[str]
        Human-readable descriptions of each mismatched edge.
    oracle_component_count : int
        Connected component count from the oracle.
    freestyle_silhouette_chain_count : int
        Number of silhouette chains produced by Freestyle.
    freestyle_closed_chains : int
        Number of closed silhouette chains (loops).
    freestyle_open_chains : int
        Number of open silhouette chains (paths).
    """

    scene_name: str
    # Front-facing
    oracle_front_facing: list[list[int]]
    freestyle_front_facing: list[int]
    front_facing_match: bool
    front_facing_mismatches: list[str]
    # Visible (QI=0)
    oracle_visible: list[list[int]]
    freestyle_visible: list[int]
    visible_match: bool
    visible_mismatches: list[str]
    # Silhouette edges
    oracle_silhouette_edges: list[list[list[int]]]
    freestyle_silhouette_edges: list[list[int]]
    silhouette_match: bool
    silhouette_mismatches: list[str]
    # Chains / components
    oracle_component_count: int
    freestyle_silhouette_chain_count: int
    freestyle_closed_chains: int
    freestyle_open_chains: int


# ═══════════════════════════════════════════════════════════════════════════
# Comparison engine
# ═══════════════════════════════════════════════════════════════════════════


def compare_scene(
    scene: PolytopeScene,
    scene_name: str,
    oracle_camera: TrustedCamera,
) -> ComparisonResult:
    """Compare oracle scene results against Freestyle geometry truth.

    **Workflow.**

    1. Convert the oracle scene to a Freestyle Mesh via
       ``scene_to_freestyle_mesh()``.
    2. Convert the oracle camera to a Freestyle Camera via
       ``oracle_to_freestyle_camera()``.
    3. Run the oracle: ``compute_scene_face_visibility()``,
       ``compute_silhouette_edges_per_object()``, ``check_connected_components()``.
    4. Run Freestyle: ``compute_geometry_truth()``,
       ``validate_geometry_truth()``.
    5. Build index mapping tables (local ↔ global for faces and edges).
    6. For each comparison category, construct the oracle's global set and
       Freestyle's global set, then compute symmetric differences.
    7. Package everything into a ``ComparisonResult``.

    **Index mapping details.**

    The face mapping is straightforward: global face ID ``k`` corresponds
    to object ``i``, local face ``j`` where::

        i = the object whose cumulative face count first exceeds k
        j = k - sum of face counts of objects before i

    The edge mapping is slightly more involved because edges are identified
    by their endpoint vertex indices.  A local edge ``(a, b)`` in object ``i``
    maps to global edge ``(base_v + a, base_v + b)`` where ``base_v`` is the
    cumulative vertex count before object ``i``.  Both are canonicalized via
    ``canonical_edge()`` (sorted tuple) to ensure undirected comparison.

    Parameters
    ----------
    scene : PolytopeScene
        The scene to compare.
    scene_name : str
        Identifier for this scene (used in output).
    oracle_camera : TrustedCamera
        The trusted camera to use for both oracle and Freestyle.

    Returns
    -------
    ComparisonResult
        Full comparison with matches, mismatches, and chain counts.
    """
    # Convert to Freestyle types.
    freestyle_mesh = scene_to_freestyle_mesh(scene)
    freestyle_camera = oracle_to_freestyle_camera(oracle_camera)

    # --- Run the oracle (trusted) ---
    oracle_face_vis = compute_scene_face_visibility(scene, oracle_camera)
    oracle_sil = compute_silhouette_edges_per_object(scene, oracle_face_vis)
    oracle_components = check_connected_components(scene)

    # --- Run Freestyle (untrusted, under test) ---
    truth = compute_geometry_truth(freestyle_mesh, freestyle_camera)
    checks = validate_geometry_truth(truth)

    fs_front_facing = sorted(truth.front_facing_faces)
    fs_visible = sorted(truth.visible_faces)
    fs_sil_edges = sorted(truth.silhouette_edge_keys)

    # --- Build face index mapping: global ↔ (object_index, local_face_id) ---
    global_to_local: dict[int, tuple[int, int]] = {}
    face_offset = 0
    for obj_idx, obj in enumerate(scene.objects):
        for local_fid in range(len(obj.polytope.faces)):
            global_to_local[face_offset + local_fid] = (obj_idx, local_fid)
        face_offset += len(obj.polytope.faces)

    local_to_global: dict[tuple[int, int], int] = {
        v: k for k, v in global_to_local.items()
    }

    # --- Build edge index mapping: global edge key → (object_index, local_edge) ---
    global_edge_to_local: dict[EdgeKey, tuple[int, tuple[int, int]]] = {}
    vertex_offset = 0
    for obj_idx, obj in enumerate(scene.objects):
        from polytope_numbers import polytope_edge_faces
        epf = polytope_edge_faces(obj.polytope)
        for local_edge in epf:
            global_edge = (
                vertex_offset + local_edge[0],
                vertex_offset + local_edge[1],
            )
            global_edge_to_local[canonical_edge(*global_edge)] = (obj_idx, local_edge)
        vertex_offset += len(obj.polytope.vertices)

    # --- Comparison 1: Front-facing faces ---
    #
    # Convert the oracle's per-object front-facing sets to a single global set.
    # Freestyle already produces a global list.
    fs_front_set = set(fs_front_facing)
    oracle_global_front: set[int] = set()
    for obj_idx, faces in enumerate(oracle_face_vis):
        for local_fid in faces["front_facing"]:
            oracle_global_front.add(local_to_global[(obj_idx, local_fid)])

    front_mismatches: list[str] = []
    oracle_only_front = oracle_global_front - fs_front_set
    fs_only_front = fs_front_set - oracle_global_front
    for gfid in sorted(oracle_only_front):
        front_mismatches.append(
            f"face {gfid} (obj={global_to_local[gfid]}): oracle=front, freestyle=back"
        )
    for gfid in sorted(fs_only_front):
        front_mismatches.append(
            f"face {gfid} (obj={global_to_local[gfid]}): oracle=back, freestyle=front"
        )

    # --- Comparison 2: Visible faces (QI = 0) ---
    #
    # The oracle's "visible" set = front-facing AND not occluded by other
    # objects.  Freestyle's "visible_faces" = faces with QI = 0 (no occluding
    # triangle between camera and face center).
    fs_visible_set = set(fs_visible)
    oracle_global_visible: set[int] = set()
    for obj_idx, faces in enumerate(oracle_face_vis):
        for local_fid in faces["visible"]:
            oracle_global_visible.add(local_to_global[(obj_idx, local_fid)])

    visible_mismatches: list[str] = []
    oracle_only_visible = oracle_global_visible - fs_visible_set
    fs_only_visible = fs_visible_set - oracle_global_visible
    for gfid in sorted(oracle_only_visible):
        obj_idx, local_fid = global_to_local[gfid]
        visible_mismatches.append(
            f"face {gfid} (obj={obj_idx}.{local_fid}): oracle=visible, freestyle=hidden"
        )
    for gfid in sorted(fs_only_visible):
        obj_idx, local_fid = global_to_local[gfid]
        visible_mismatches.append(
            f"face {gfid} (obj={obj_idx}.{local_fid}): oracle=hidden, freestyle=visible"
        )

    # --- Comparison 3: Silhouette edges ---
    #
    # Convert oracle's per-object silhouette edges to global edge keys.
    # Freestyle already has global edge keys in `silhouette_edge_keys`.
    fs_sil_edge_set = set(fs_sil_edges)
    oracle_global_sil: set[EdgeKey] = set()
    for obj_idx, edges in enumerate(oracle_sil):
        for local_edge in edges:
            key = tuple(sorted(local_edge))
            # Linear scan through the edge mapping — acceptable because
            # the number of edges per scene is small (< 60 total).
            for gk, (o_idx, le) in global_edge_to_local.items():
                if o_idx == obj_idx and tuple(sorted(le)) == key:
                    oracle_global_sil.add(gk)
                    break

    sil_mismatches: list[str] = []
    oracle_only_sil = oracle_global_sil - fs_sil_edge_set
    fs_only_sil = fs_sil_edge_set - oracle_global_sil
    for gek in sorted(oracle_only_sil):
        sil_mismatches.append(f"edge {gek}: oracle=silhouette, freestyle=not")
    for gek in sorted(fs_only_sil):
        sil_mismatches.append(f"edge {gek}: oracle=not, freestyle=silhouette")

    # --- Assemble result ---
    return ComparisonResult(
        scene_name=scene_name,
        oracle_front_facing=[sorted(list(info["front_facing"])) for info in oracle_face_vis],
        freestyle_front_facing=fs_front_facing,
        front_facing_match=len(front_mismatches) == 0,
        front_facing_mismatches=front_mismatches,
        oracle_visible=[sorted(list(info["visible"])) for info in oracle_face_vis],
        freestyle_visible=fs_visible,
        visible_match=len(visible_mismatches) == 0,
        visible_mismatches=visible_mismatches,
        oracle_silhouette_edges=[[list(e) for e in edges] for edges in oracle_sil],
        freestyle_silhouette_edges=fs_sil_edges,
        silhouette_match=len(sil_mismatches) == 0,
        silhouette_mismatches=sil_mismatches,
        oracle_component_count=oracle_components,
        freestyle_silhouette_chain_count=len(truth.silhouette_chains),
        freestyle_closed_chains=checks.closed_silhouette_chains,
        freestyle_open_chains=checks.open_silhouette_chains,
    )


# ═══════════════════════════════════════════════════════════════════════════
# Output
# ═══════════════════════════════════════════════════════════════════════════


def print_comparison(result: ComparisonResult) -> None:
    """Print a human-readable comparison summary to stdout.

    For each category, prints either a MATCH line (with counts) or a
    MISMATCH line (with specific detail messages).  The output is designed
    to be readable in 80-column terminal windows.
    """
    print(f"\n{'='*60}")
    print(f"ORACLE vs FREESTYLE: {result.scene_name}")
    print(f"{'='*60}")

    # Front-facing
    status = "MATCH" if result.front_facing_match else "MISMATCH"
    print(f"\n  Front-facing faces: {status}")
    if result.front_facing_mismatches:
        for m in result.front_facing_mismatches:
            print(f"    {m}")
    else:
        oracle_total = sum(len(f) for f in result.oracle_front_facing)
        print(f"    Both agree: {oracle_total} front-facing faces")
        print(f"    Freestyle: {result.freestyle_front_facing}")

    # Visible
    status = "MATCH" if result.visible_match else "MISMATCH"
    print(f"\n  Visible faces (QI=0): {status}")
    if result.visible_mismatches:
        for m in result.visible_mismatches:
            print(f"    {m}")
    else:
        oracle_total = sum(len(f) for f in result.oracle_visible)
        print(f"    Both agree: {oracle_total} visible faces")
        print(f"    Freestyle: {len(result.freestyle_visible)} visible faces")

    # Silhouette
    status = "MATCH" if result.silhouette_match else "MISMATCH"
    print(f"\n  Silhouette edges: {status}")
    if result.silhouette_mismatches:
        for m in result.silhouette_mismatches:
            print(f"    {m}")
    else:
        oracle_total = sum(len(edges) for edges in result.oracle_silhouette_edges)
        print(f"    Both agree: {oracle_total} silhouette edges")
        print(f"    Freestyle: {len(result.freestyle_silhouette_edges)} silhouette edges")

    # Chains / components
    print(f"\n  Silhouette chains:")
    print(f"    Oracle components: {result.oracle_component_count}")
    print(f"    Freestyle chains: {result.freestyle_silhouette_chain_count}"
          f" ({result.freestyle_closed_chains} closed, {result.freestyle_open_chains} open)")


def write_comparison_json(path: Path, result: ComparisonResult) -> None:
    """Write the full comparison result as a structured JSON file.

    The JSON includes both systems' raw output lists AND the mismatch
    messages, so a downstream tool can decide whether a given mismatch
    is acceptable without re-running the comparison.
    """
    payload = {
        "scene_name": result.scene_name,
        "front_facing": {
            "match": result.front_facing_match,
            "oracle": result.oracle_front_facing,
            "freestyle": result.freestyle_front_facing,
            "mismatches": result.front_facing_mismatches,
        },
        "visible_faces": {
            "match": result.visible_match,
            "oracle": result.oracle_visible,
            "freestyle": result.freestyle_visible,
            "mismatches": result.visible_mismatches,
        },
        "silhouette_edges": {
            "match": result.silhouette_match,
            "oracle": result.oracle_silhouette_edges,
            "freestyle": result.freestyle_silhouette_edges,
            "mismatches": result.silhouette_mismatches,
        },
        "silhouette_chains": {
            "oracle_component_count": result.oracle_component_count,
            "freestyle_chain_count": result.freestyle_silhouette_chain_count,
            "freestyle_closed_chains": result.freestyle_closed_chains,
            "freestyle_open_chains": result.freestyle_open_chains,
        },
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


# ═══════════════════════════════════════════════════════════════════════════
# Command-line interface
# ═══════════════════════════════════════════════════════════════════════════


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=str, default="all",
                        choices=["all", "two_prisms", "two_solids", "partial_occlusion"],
                        help="scene name to compare (default: all)")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR,
                        help="directory for comparison outputs")
    return parser.parse_args()


def main() -> None:
    """Run oracle-vs-Freestyle comparison on one or all built-in test scenes.

    Uses a front-facing perspective camera at (0, 0, 6) looking at the
    origin — the same default camera used by the scene validator.
    """
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    if args.scene == "all":
        scene_names = list(SCENE_BUILDERS.keys())
    else:
        scene_names = [args.scene]

    # Default camera — matches the scene validator's default_camera().
    camera = TrustedCamera(
        position=(0.0, 0.0, 6.0),
        target=(0.0, 0.0, 0.0),
        up=(0.0, 1.0, 0.0),
        projection="perspective",
        fov_y_degrees=35.0,
    )

    all_results: list[dict] = []
    for scene_name in scene_names:
        description, builder = SCENE_BUILDERS[scene_name]
        scene = builder()
        result = compare_scene(scene, scene_name, camera)
        print_comparison(result)

        json_path = args.output_dir / f"comparison_{scene_name}.json"
        write_comparison_json(json_path, result)

        all_results.append({
            "scene_name": scene_name,
            "front_facing_match": result.front_facing_match,
            "visible_match": result.visible_match,
            "silhouette_match": result.silhouette_match,
            "comparison_json": str(json_path),
        })

    manifest_path = args.output_dir / "comparison_manifest.json"
    manifest_path.write_text(json.dumps(all_results, indent=2), encoding="utf-8")
    print(f"\nmanifest {manifest_path}")


if __name__ == "__main__":
    main()
