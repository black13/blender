"""Pipeline inspector — animates each stage of the Freestyle pipeline.

Run under the debugger (F5 in VSCode) to step through each stage and see
intermediate results.  Set breakpoints on any stage function to inspect
data in the Variables panel.

Usage:
  python tools/pyfreestyle_pipeline_inspector.py cube --steps all --pause
  python tools/pyfreestyle_pipeline_inspector.py hollow_square_prism --steps mesh,features,viewmap
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# Ensure pyfreestyle is importable from the workspace root.
_ws = Path(__file__).resolve().parent.parent
if str(_ws) not in sys.path:
    sys.path.insert(0, str(_ws))

from pyfreestyle import (  # noqa: E402
    LayerSpec,
    build_winged_edge,
    Camera,
    chain_feature_edges,
    chains_to_pdf_bytes_layered,
    classify_feature_edges,
    classify_feature_edges_we,
    compute_initial_view_edges,
    Mesh,
    regular_prism,
    hollow_prism,
    regular_ngon,
    extrude_polygon,
    write_chains_pdf,
    write_chains_pdf_layered,
)


# ---------------------------------------------------------------------------
# Scene definitions
# ---------------------------------------------------------------------------

SCENES: dict[str, tuple[Mesh, Camera, str]] = {}


def _register(name: str, mesh: Mesh, cam: Camera, desc: str) -> None:
    SCENES[name] = (mesh, cam, desc)


# Cube: 8 vertices, 6 quad faces
_cube = Mesh(
    vertices=(
        (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
        (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1),
    ),
    faces=(
        (4, 5, 6, 7), (0, 3, 2, 1), (0, 4, 7, 3),
        (1, 2, 6, 5), (3, 7, 6, 2), (0, 1, 5, 4),
    ),
)
_register("cube", _cube, Camera(position=(0, 0, 5), target=(0, 0, 0), up=(0, 1, 0),
                                fov_y_degrees=45, image_width=640, image_height=480),
          "Axis-aligned cube at origin, camera looking at front face")

# Square prism
_prism = regular_prism(4, radius=1.0, height=2.0)
_register("square_prism", _prism,
          Camera(position=(0, 0, 5), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=640, image_height=480),
          "4-sided prism, camera along extrusion axis")

# Hollow square prism
_hollow = hollow_prism(4, outer_radius=1.0, inner_radius=0.45, height=2.0)
_register("hollow_square_prism", _hollow,
          Camera(position=(0, 0, 5), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=640, image_height=480),
          "Hollow 4-sided prism — has inner + outer silhouette loops")


# ---------------------------------------------------------------------------
# Stage functions — each is independently callable, returns a result dict
# ---------------------------------------------------------------------------

# Global accumulator so breakpoints survive across stages.
_inspector_state: dict = {}


def stage_mesh(scene_name: str) -> dict:
    mesh, cam, desc = SCENES[scene_name]
    _inspector_state["mesh"] = mesh
    _inspector_state["camera"] = cam
    print(f"\n{'='*60}")
    print(f"STAGE 1: Mesh — {scene_name}")
    print(f"  {desc}")
    print(f"  Vertices: {len(mesh.vertices)}")
    print(f"  Faces:    {len(mesh.faces)}")
    print(f"  Edges:    {len(mesh.edges)}")
    for i, face in enumerate(mesh.faces):
        print(f"    face {i}: {face}")
    for e in mesh.edges:
        print(f"    edge {e.key}: verts={e.vertices} faces={e.faces} marked={e.marked}")
    return _inspector_state


def stage_winged_edge(scene_name: str) -> dict:
    mesh = _inspector_state.get("mesh")
    if mesh is None:
        stage_mesh(scene_name)
        mesh = _inspector_state["mesh"]

    we = build_winged_edge(mesh, name=scene_name)
    _inspector_state["winged_edge"] = we
    shape = we.shape

    print(f"\n{'='*60}")
    print(f"STAGE 2: WingedEdge")
    print(f"  Shapes: {len(we.shapes)}")
    print(f"  Vertices: {we.total_vertices}")
    print(f"  Edges:    {we.total_edges}")
    print(f"  Faces:    {we.total_faces}")
    for v in shape.vertices:
        print(f"    v{v.id}: pos={v.position} normal={v.normal} edges={v.edge_ids} smooth={v.is_smooth}")
    for e in shape.edges:
        print(f"    e{e.id}: ({e.vertex_a},{e.vertex_b}) right={e.face_right} left={e.face_left} border={e.is_border} marked={e.marked}")
    for f in shape.faces:
        print(f"    f{f.id}: verts={f.vertex_ids} edges={f.edge_ids} normal={f.normal}")

    # Check invariants from validate module
    from pyfreestyle.winged_edge_validate import validate
    validate("pipeline inspector", mesh, we)

    return _inspector_state


def stage_features(scene_name: str) -> dict:
    _ensure_winged_edge(scene_name)
    we = _inspector_state["winged_edge"]
    cam = _inspector_state["camera"]

    all_fe = classify_feature_edges_we(we, cam,
        include_border=True, include_silhouette=True, include_crease=True, include_edge_mark=True)
    sil_fe = classify_feature_edges_we(we, cam,
        include_border=False, include_silhouette=True, include_crease=False, include_edge_mark=False)
    cre_fe = classify_feature_edges_we(we, cam,
        include_border=False, include_silhouette=False, include_crease=True, include_edge_mark=False, crease_angle_degrees=30)
    bor_fe = classify_feature_edges_we(we, cam,
        include_border=True, include_silhouette=False, include_crease=False, include_edge_mark=False)

    _inspector_state["features_all"] = all_fe
    _inspector_state["features_silhouette"] = sil_fe
    _inspector_state["features_crease"] = cre_fe
    _inspector_state["features_border"] = bor_fe

    print(f"\n{'='*60}")
    print(f"STAGE 3: Feature Edge Classification")
    print(f"  All:        {len(all_fe)} edges")
    print(f"  Silhouette: {len(sil_fe)} edges")
    print(f"  Crease:     {len(cre_fe)} edges")
    print(f"  Border:     {len(bor_fe)} edges")
    for name, fe_list in [("silhouette", sil_fe), ("crease", cre_fe), ("border", bor_fe), ("all", all_fe)]:
        print(f"\n  --- {name} ---")
        for fe in fe_list:
            print(f"    e{fe.key}: {fe.vertices} kinds={sorted(fe.kinds)}")

    return _inspector_state


def stage_silhouette_render(scene_name: str) -> dict:
    _ensure_features(scene_name)
    mesh = _inspector_state["mesh"]
    cam = _inspector_state["camera"]
    sil = _inspector_state["features_silhouette"]
    all_fe = _inspector_state["features_all"]
    cre = _inspector_state["features_crease"]

    sil_chains = chain_feature_edges(list(sil))
    all_wire = list(classify_feature_edges_we(_inspector_state["winged_edge"], cam,
        include_border=False, include_silhouette=False, include_crease=True, include_edge_mark=False, crease_angle_degrees=0.0))
    cre_chains = chain_feature_edges(list(cre))

    _inspector_state["sil_chains"] = sil_chains
    _inspector_state["all_wire"] = all_wire

    output_dir = _inspector_state.get("output_dir", Path("/tmp/pipeline_inspector"))
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Layered: wireframe + silhouette
    write_chains_pdf_layered(str(output_dir / "stage_silhouette_layered.pdf"), mesh, cam,
        LayerSpec(chains=chain_feature_edges(all_wire), stroke_width=0.5, stroke="#88aacc"),
        LayerSpec(chains=sil_chains, stroke_width=3.0, stroke="#000000"),
    )

    # Silhouette only
    write_chains_pdf(str(output_dir / "stage_silhouette_only.pdf"), mesh, cam, sil_chains, stroke="#000000")

    # Crease only
    write_chains_pdf(str(output_dir / "stage_crease_only.pdf"), mesh, cam, cre_chains, stroke="#000000")

    print(f"\n{'='*60}")
    print(f"STAGE 4: Silhouette Render")
    print(f"  Silhouette chains: {len(sil_chains)}")
    for c in sil_chains:
        print(f"    closed={c.closed} edges={len(c.edge_keys)} {c.vertex_indices}")
    print(f"  Crease chains: {len(cre_chains)}")
    print(f"  Output: {output_dir}/stage_silhouette_*.pdf")

    return _inspector_state


def stage_chains(scene_name: str) -> dict:
    _ensure_features(scene_name)
    mesh = _inspector_state["mesh"]
    cam = _inspector_state["camera"]
    sil = _inspector_state["features_silhouette"]
    cre = _inspector_state["features_crease"]
    all_fe = _inspector_state["features_all"]

    sil_chains = chain_feature_edges(list(sil))
    cre_chains = chain_feature_edges(list(cre))
    all_chains = chain_feature_edges(list(all_fe))

    _inspector_state["sil_chains"] = sil_chains
    _inspector_state["cre_chains"] = cre_chains
    _inspector_state["all_chains"] = all_chains

    output_dir = Path(_inspector_state.get("output_dir", "/tmp/pipeline_inspector"))
    output_dir.mkdir(parents=True, exist_ok=True)

    # Draw all feature-edges as individual chains (wireframe)
    write_chains_pdf_layered(str(output_dir / "stage_chains_all.pdf"), mesh, cam,
        LayerSpec(chains=all_chains, stroke_width=1.0, stroke="#888888"),
    )
    # Draw chained silhouette on top
    write_chains_pdf(str(output_dir / "stage_chains_silhouette.pdf"), mesh, cam, sil_chains, stroke="#000000")

    print(f"\n{'='*60}")
    print(f"STAGE 5: Chaining")
    print(f"  All chains:  {len(all_chains)}")
    print(f"  Silhouette:  {len(sil_chains)}")
    print(f"  Crease:      {len(cre_chains)}")
    for c in sil_chains:
        print(f"    silhouette: closed={c.closed} edges={len(c.edge_keys)} {c.vertex_indices}")
    print(f"  Output: {output_dir}/stage_chains_*.pdf")

    return _inspector_state


def stage_viewmap(scene_name: str) -> dict:
    _ensure_features(scene_name)
    we = _inspector_state["winged_edge"]
    cam = _inspector_state["camera"]

    # Build ViewMap for silhouette only
    vm_sil = compute_initial_view_edges(we, cam,
        include_border=False, include_silhouette=True, include_crease=False, include_edge_mark=False)
    # Build ViewMap for all features
    vm_all = compute_initial_view_edges(we, cam)

    _inspector_state["viewmap_sil"] = vm_sil
    _inspector_state["viewmap_all"] = vm_all

    print(f"\n{'='*60}")
    print(f"STAGE 6: ViewMap (computeInitialViewEdges)")

    for label, vm in [("silhouette", vm_sil), ("all", vm_all)]:
        print(f"\n  --- {label} ---")
        print(f"  SVertices:     {len(vm.svertices)}")
        print(f"  FEdges:        {vm.total_fedges}")
        print(f"  ViewEdges:     {vm.total_view_edges}")
        print(f"  ViewVertices:  {vm.total_view_vertices}")
        for ve in vm.view_edges:
            # Walk the chain
            chain = []
            fid = ve.edge_a
            seen = set()
            while fid is not None and fid not in seen:
                seen.add(fid)
                chain.append(fid)
                fid = vm.fedges[fid].next_edge
            print(f"    ve{ve.id}: chain={'→'.join(f'fe{i}' for i in chain)} nature={ve.nature} vv{ve.vertex_a}→vv{ve.vertex_b}")

        if vm.view_vertices:
            for vv in vm.view_vertices:
                print(f"    vv{vv.id}: svertex=sv{vv.svertex} nature={sorted(vv.nature)}")

    return _inspector_state


def stage_render(scene_name: str) -> dict:
    _ensure_all(scene_name)
    mesh = _inspector_state["mesh"]
    cam = _inspector_state["camera"]
    sil_chains = _inspector_state.get("sil_chains", [])
    all_wire = _inspector_state.get("all_wire", [])

    output_dir = Path(_inspector_state.get("output_dir", "/tmp/pipeline_inspector"))
    output_dir.mkdir(parents=True, exist_ok=True)

    # Final layered render
    if all_wire:
        write_chains_pdf_layered(str(output_dir / "final_layered.pdf"), mesh, cam,
            LayerSpec(chains=chain_feature_edges(all_wire), stroke_width=0.3, stroke="#aaccdd"),
            LayerSpec(chains=sil_chains, stroke_width=2.5, stroke="#000000"),
        )

    # Also render from corner angle
    corner_cam = Camera(position=(4, 4, 4), target=(0, 0, 0), up=(0, 1, 0),
                        fov_y_degrees=45, image_width=640, image_height=480)
    corner_fe = classify_feature_edges(mesh, corner_cam, include_border=False, include_silhouette=True,
                                       include_crease=False, include_edge_mark=False)
    corner_chains = chain_feature_edges(corner_fe)
    write_chains_pdf(str(output_dir / "final_corner_silhouette.pdf"), mesh, corner_cam, corner_chains, stroke="#000000")

    print(f"\n{'='*60}")
    print(f"STAGE 7: Final Render")
    print(f"  Front view:  {output_dir}/final_layered.pdf")
    print(f"  Corner view: {output_dir}/final_corner_silhouette.pdf")
    print(f"  Silhouette chains from corner: {len(corner_chains)}")
    for c in corner_chains:
        print(f"    closed={c.closed} edges={len(c.edge_keys)} {c.vertex_indices}")

    return _inspector_state


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _ensure_winged_edge(scene_name: str) -> None:
    if "winged_edge" not in _inspector_state:
        stage_winged_edge(scene_name)


def _ensure_features(scene_name: str) -> None:
    if "features_silhouette" not in _inspector_state:
        stage_features(scene_name)


def _ensure_all(scene_name: str) -> None:
    _ensure_features(scene_name)
    if "sil_chains" not in _inspector_state:
        stage_chains(scene_name)


STAGE_MAP: dict[str, callable] = {
    "mesh": stage_mesh,
    "winged_edge": stage_winged_edge,
    "features": stage_features,
    "silhouette": stage_silhouette_render,
    "chains": stage_chains,
    "viewmap": stage_viewmap,
    "render": stage_render,
}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Step through the Freestyle pipeline visually.")
    parser.add_argument("scene", choices=list(SCENES), help="Scene to inspect")
    parser.add_argument("--steps", default="all",
                        help="Comma-separated stages: mesh,winged_edge,features,silhouette,chains,viewmap,render (or 'all')")
    parser.add_argument("--output", default="/tmp/pipeline_inspector",
                        help="Output directory for PDFs")
    parser.add_argument("--pause", action="store_true",
                        help="Pause with breakpoint() after each stage")
    args = parser.parse_args(argv)

    _inspector_state["output_dir"] = args.output
    stages = args.steps.split(",")
    if stages == ["all"]:
        stages = list(STAGE_MAP.keys())

    for stage_name in stages:
        if stage_name not in STAGE_MAP:
            print(f"Unknown stage: {stage_name}.  Choices: {list(STAGE_MAP)}")
            return 1
        fn = STAGE_MAP[stage_name]
        fn(args.scene)
        if args.pause:
            # Set a breakpoint here in VSCode or use pdb interactively
            breakpoint()  # noqa: T100

    print(f"\n{'='*60}")
    print("Pipeline complete.  Open the PDFs in:")
    print(f"  {args.output}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
