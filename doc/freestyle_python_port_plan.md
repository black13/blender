# Freestyle Python Port Plan

This document describes the initial small-scope prototype.

The current authoritative project direction is
[plan.md](/Users/jjosburn/Documents/programming/cmake-cpp-linedraw-blender/python-freestyle/plan.md:1),
which explicitly prioritizes faithfulness to the original Freestyle pipeline
over compact Python structure.

This directory tracks a deliberately small, pure-Python reconstruction of the
Freestyle pipeline.

## Goal

Rebuild the algorithmic core from first principles so the system can be studied,
tested, and extended without Blender build friction.

## Current Scope

The first implemented slice is:

1. A small mesh representation.
2. Camera-space classification of feature edges.
3. Topological chaining of feature edges.
4. PDF export of chained strokes.
5. Discrete vertex normals and principal-curvature estimation for smooth-line experiments.
6. STL import and procedural mesh builders for controlled geometry inputs.

Supported feature types in this first slice:

- `border`
- `silhouette`
- `crease`
- `edge_mark`

## Explicitly Deferred

The following are intentionally out of scope for the current slice:

- Quantitative invisibility (QI)
- Full suggestive-contour extraction
- Full ridge and valley extraction
- View-map visibility grids
- Blender integration
- Python style-module compatibility
- Exact parity with Blender's historical Freestyle internals

## Module Layout

- `pyfreestyle/geom.py`
  Basic vector math and angle helpers.
- `pyfreestyle/mesh.py`
  Mesh topology, face normals, and edge adjacency.
- `pyfreestyle/camera.py`
  Perspective camera projection and front-facing tests.
- `pyfreestyle/features.py`
  Feature edge extraction.
- `pyfreestyle/chaining.py`
  Conversion from feature edges to ordered chains.
- `pyfreestyle/curvature.py`
  Discrete principal-curvature estimates and directional/radial curvature queries.
- `pyfreestyle/shapes.py`
  First-principles mesh generators such as n-gons, prisms, cylinders, and polygon extrusion.
- `pyfreestyle/pdf.py`
  Minimal vector PDF export for quick visual feedback.
- `pyfreestyle/stl.py`
  Tiny STL reader with welded triangle import for real test assets.

## Next Recommended Steps

1. Extract suggestive-contour candidates from radial-curvature zero crossings on mesh edges.
2. Add ridge and valley candidates by tracking extrema of principal curvature along principal directions.
3. Interpolate zero crossings and extrema inside triangles instead of only at vertices.
4. Add chaining and filtering for the smooth contour families.
5. Add hidden-line/QI experiments after the geometric core is stable.
6. Add readers for OBJ or hand-authored JSON meshes alongside STL.
