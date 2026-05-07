# VS Code Walkthrough

Repo root:

`/Users/jjosburn/Documents/programming/cmake-cpp-linedraw-blender/python-freestyle`

## Open The Repo

Open this folder in VS Code:

```bash
code /Users/jjosburn/Documents/programming/cmake-cpp-linedraw-blender/python-freestyle
```

## Debug Entry

The repo now includes `.vscode/launch.json` with:

- `PyFreestyle: Walkthrough`

Use `PyFreestyle: Walkthrough`.

It runs directly with:

- case: `square_prism_front`
- output: `output/pyfreestyle/square_prism_walk_vscode`
- projection: `orthographic`

That output path is repo-local and intentionally mirrors the non-debug script
workflow, so every stepped run leaves PDFs and reports under `output/`.

## Files To Open First

- `tools/pyfreestyle_walkthrough.py`
- `pyfreestyle/walkthrough.py`
- `pyfreestyle/features.py`
- `pyfreestyle/camera.py`
- `pyfreestyle/mesh.py`

## Good Breakpoints

Start with breakpoints in:

1. `tools/pyfreestyle_walkthrough.py`
   At `main()` so you can see the selected case and output path.
2. `pyfreestyle/kit.py`
   At `walkthrough_case()` so you can see how the case and camera are chosen.
3. `pyfreestyle/walkthrough.py`
   At `build_walkthrough_report()` to inspect faces, front/back state, and edge kinds.
4. `pyfreestyle/features.py`
   At `classify_feature_edges()` to see exactly why each edge becomes `border`, `silhouette`, or `crease`.
5. `pyfreestyle/camera.py`
   At `is_front_facing()` and `project_point()` to inspect the projection logic directly.

## What To Inspect

Walk through in this order:

1. face normals and face centers
2. front-facing vs back-facing decisions
3. per-edge adjacent faces
4. silhouette classification
5. crease classification
6. projected 2D points written to PDF

After `square_prism_front`, switch the launch args to `hollow_square_prism_front`
to inspect an outer silhouette loop and an interior loop from the same object.

## What To Send Back

When something looks wrong, send back:

- the case name
- the projection
- the face id like `f3`
- the edge key like `e(0, 4)`
- the PDF that looked wrong: `facet`, `silhouette`, `silhouette_outer`, `silhouette_interior`, `crease`, or `all`

That is enough for us to tighten the code without guessing.
