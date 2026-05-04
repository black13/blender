# PyFreestyle Plan

This file is the current project direction for the pure-Python Freestyle work.

## Core Position

The Python code is **not** being optimized for shortest implementation or
fastest prototype.

It is being optimized for:

- faithfulness to the original Freestyle research architecture
- clarity of the pipeline stages
- inspectability in the debugger
- explicit data flow from scene description to rendered line output

The small hardcoded verification corpus remains useful, but it is **not** the
main architectural model.

## What The Original System Was

The original Freestyle codebase is organized as a pipeline, not as a tuple of
already-built meshes.

Relevant source references:

- [Controller.h](/Users/jjosburn/Documents/programming/cmake-cpp-linedraw-blender/blender/source/blender/freestyle/intern/application/Controller.h:76)
  The controller exposes `LoadMesh`, `Load3DSFile`, `ComputeViewMap`,
  `DrawStrokes`, `RenderStrokes`, and style-module operations.
- [Controller.cpp](/Users/jjosburn/Documents/programming/cmake-cpp-linedraw-blender/blender/source/blender/freestyle/intern/application/Controller.cpp:206)
  `LoadMesh()` builds a loader, loads a scene, and then runs `WXEdgeBuilder`.
- [BlenderFileLoader.h](/Users/jjosburn/Documents/programming/cmake-cpp-linedraw-blender/blender/source/blender/freestyle/intern/blender_interface/BlenderFileLoader.h:73)
  The loader imports geometry into a scene representation.
- [Canvas.cpp](/Users/jjosburn/Documents/programming/cmake-cpp-linedraw-blender/blender/source/blender/freestyle/intern/stroke/Canvas.cpp:109)
  The canvas executes style modules.
- [StyleModule.h](/Users/jjosburn/Documents/programming/cmake-cpp-linedraw-blender/blender/source/blender/freestyle/intern/stroke/StyleModule.h:61)
  A style module runs through the interpreter and produces strokes.

The researcher-facing structure is therefore:

1. load or describe a scene
2. clean/build scene representation
3. build winged-edge
4. build `ViewMap`
5. run style / chaining / stroke logic
6. output lines

That is the structure the Python project should mirror.

## What The Current Verification Harness Is

The current verification harness in
[pyfreestyle/verification.py](/Users/jjosburn/Documents/programming/cmake-cpp-linedraw-blender/blender/pyfreestyle/verification.py:14)
stores fully built `mesh` and `camera` objects inside `VerificationCase`, and
[verification_cases()](/Users/jjosburn/Documents/programming/cmake-cpp-linedraw-blender/blender/pyfreestyle/verification.py:64)
returns a hardcoded tuple of them.

That is acceptable only as:

- a bootstrap corpus
- a debugger-friendly sanity set
- a source of expected counts for border/silhouette/crease behavior

It is **not** sufficient as the final architecture because it skips:

- source description
- scene loading/building
- explicit camera specification as a first-class moving object
- explicit pipeline configuration

## Architectural Direction

The Python project should move toward this structure:

1. `SceneSource`
   A source of geometry.
   Examples: procedural source, STL source, later OBJ source.

2. `SceneDescription`
   A higher-level description that can be loaded or generated into a scene.

3. `SceneBuilder`
   Builds the internal mesh / scene representation from the description.

4. `WingedEdgeBuilder`
   Builds a Python structure explicitly modeled after the Freestyle
   winged-edge stage.

5. `ViewMapBuilder`
   Builds a `ViewMap`-like structure from the winged-edge representation and
   the camera.

6. `Feature Pipeline`
   Silhouette, crease, border, suggestive contour, ridges, valleys,
   material boundaries, visibility, and later QI.

7. `Style Pipeline`
   Chaining, splitting, filtering, selection, and stroke generation in a way
   that resembles the original Freestyle logic instead of collapsing directly
   to a final PDF.

8. `Output Layer`
   PDF for now, later possibly additional debug outputs.

## Camera Commitment

The camera must be a **moveable first-class subsystem**.

This means:

- camera state must not be hidden inside tiny test helpers
- camera construction must be explicit and serializable
- camera orientation must be changeable independently of the mesh
- projection choice must be explicit
- the camera must participate in the pipeline the same way it does in the
  original system

The camera system should support at least:

- `position`
- `target`
- `up`
- `image_width`
- `image_height`
- `projection`
- `fov_y_degrees` for perspective
- `orthographic_height` for orthographic

Later additions should include:

- near/far clipping
- more explicit view-plane handling
- camera-path or repeated camera-step experiments when useful
- optional custom projection matrices if needed for research parity

Important interpretation:

- `isometric`, `dimetric`, and `trimetric` are orientation choices on top of
  orthographic projection
- they are not separate core projection formulas in the first implementation

## Python Design Principle

The Python design should favor **explicit pipeline objects** over compact
helpers.

That means moving away from:

- prebuilt `VerificationCase(mesh=..., camera=...)`

and toward something closer to:

- `CaseSpec(name, source, camera_spec, pipeline_spec, expected_spec)`

with explicit steps:

1. build source
2. build scene
3. build topology
4. classify and derive view structures
5. chain and output

## Immediate Refactor Direction

The next refactors should be:

1. Keep `verification_cases()` only as a low-face sanity corpus.
2. Introduce a `CaseSpec` or similar descriptor object that stores:
   - scene source
   - camera spec
   - pipeline spec
   - expected measurements
3. Separate procedural source generation from the final `Mesh` object.
4. Make the walkthrough script operate on specs and builders, not just on
   already-built meshes.
5. Start building a dedicated winged-edge layer instead of going directly from
   `Mesh` to feature extraction.

## Research-Faithful Priorities

Order matters.

The correct order is:

1. explicit scene/source description
2. moveable camera system
3. winged-edge faithfulness
4. `ViewMap` faithfulness
5. visibility / QI structure
6. suggestive contours
7. ridges and valleys
8. style-module-like execution model

This is better than adding more shortcuts directly on raw mesh edges.

## What The Verification Corpus Is For

The low-face verification pack stays because it is useful for:

- debugger entry
- exact expected counts
- small reproducible examples
- regression testing

But it should remain clearly labeled as:

- verification input
- not the final scene description model
- not the main research architecture

## Working Rule

When choosing between:

- a shorter Python shortcut
- a more explicit structure that mirrors the C++/research design

prefer the more explicit structure unless it creates needless noise without
clarifying a real stage of the original pipeline.
