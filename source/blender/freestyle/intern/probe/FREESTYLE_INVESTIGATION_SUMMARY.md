# Freestyle Investigation Summary

## Purpose
This document summarizes the investigation from the beginning, with Blender
3.6.23 used as the behavior oracle and the standalone `freestyle-qt5` repo used
as the extraction sandbox.

It is meant to answer four questions:

1. What have we actually done so far?
2. What parts of Freestyle are Blender glue versus the core line engine?
3. What did the teapot comparison show?
4. What should happen next?

This summary is consistent with the standalone notes in:

- `freestyle-qt5/PORTING_PLAN.md`
- `freestyle-qt5/ENGINEERING_LOG.md`
- `freestyle-qt5/ARCHITECTURE_NOTES.md`

## Original Working Principle
The investigation has been organized around "comparable truths":

- official / known-good Blender behavior
- local Blender source build for debugging and runtime tracing
- standalone Freestyle port for extraction experiments

The comparison target is always:

- same or close Blender version when possible
- same scene or equivalent geometry
- same camera intent
- same Freestyle settings
- same rendered frame
- comparable outputs

## Work From The Beginning

### 1. Establish a Working Blender Source Build
We started from the practical constraint that very old Blender/Freestyle builds
such as 2.67 would be expensive to revive on the current machine, while Blender
3.6.23 built successfully and runs on the current macOS setup.

That made Blender 3.6.23 the right first target for:

- runtime debugging
- architectural mapping
- Freestyle behavior inspection

### 2. Build a Minimal Freestyle Probe Inside the Blender Tree
A small raw probe was added under:

- `source/blender/freestyle/intern/probe/raw_viewmap_probe.cc`

This probe bypasses most Blender integration and exercises:

- hardcoded scene input
- `WXEdgeBuilder`
- `FEdgeXDetector`
- `ViewMapBuilder`

It writes raw inspection outputs such as:

- `input_camera_space.obj`
- `raw_fedges`
- `raw_viewedges`
- stats output

The probe proved that a meaningful portion of the Freestyle core line-engine
path can run outside full Blender.

### 3. Build and Use a Full Debug Blender
A full Debug Blender app was built and run under LLDB.

That gave a live runtime trace of the actual Blender 3.6.23 Freestyle path.
The key observed call spine was:

1. `RE_RenderFreestyleExternal`
2. `FRS_do_stroke_rendering`
3. `Controller::LoadMesh`
4. `BlenderFileLoader::Load`
5. `BlenderFileLoader::insertShapeNode`
6. `WXEdgeBuilder::visitIndexedFaceSet`
7. `FEdgeXDetector::processShapes`
8. `ViewMapBuilder::BuildViewMap`
9. `Canvas::Draw`
10. Python `parameter_editor.process(...)`
11. `Operators::create`

This was one of the most important investigation results.

### 4. Separate Core Engine From Blender Glue
Based on the live trace and code inspection, the current working split is:

Likely core line-engine path:

- `winged_edge/*`
- `view_map/*`
- much of `stroke/*`
- `WXEdgeBuilder`
- `FEdgeXDetector`
- `ViewMapBuilder`
- `Operators`

Likely Blender glue / host integration:

- `FRS_do_stroke_rendering`
- `blender_interface/*`
- Blender mesh extraction and scene adaptation
- Python editor-mode policy through `parameter_editor.py`

The cleanest extraction seam currently appears to be the host contract just
before `WXEdgeBuilder`.

### 5. Keep a Separate Standalone Extraction Track
The standalone repo:

- `/Users/jjosburn/Documents/programming/cmake-cpp-linedraw-blender/freestyle-qt5`

was adopted as the extraction sandbox rather than trying to turn the Blender
repo itself into the permanent standalone home.

That repo already had a working path through:

- `MaxFileLoader`
- scene graph
- `WXEdgeBuilder`
- `FEdgeXDetector`
- optional `ViewMapBuilder`

It was extended to emit PDF outputs for inspection:

- `raw_viewedges.pdf`
- `visible_viewedges.pdf`
- `stats.txt`

The public output was deliberately switched to PDF because the intended use is
print-oriented work such as engraving or risography.

### 6. Move From Cube Tests to Teapot Comparison
After the controlled cube tests, the work moved to a more interesting legacy
fixture:

- `teapot.3DS`

The standalone probe could already load it and emit visible-edge PDFs, but the
result was weak and misleading:

- orientation looked wrong
- framing was weak
- lines were coarse and not very readable
- output was raw visible `ViewEdge` structure, not finished stroke output

This made the Blender teapot reference necessary.

## Blender Teapot Reference Work

### Scripted Reference Scene
The Blender-side teapot scene generator now lives in:

- `source/blender/freestyle/intern/probe/make_teapot_reference_scene.py`

It now does all of the following:

- enables the 3DS importer
- imports `teapot.3DS`
- removes non-mesh clutter
- prints imported mesh counts and bounds
- normalizes mesh origins to geometry bounds
- centers and scales the mesh
- ensures the mesh is visible and selected
- creates a reproducible camera and sun light
- enables Freestyle with a simple editor-mode setup
- saves a reference `.blend`

### What Went Wrong First
The first teapot reference scene appeared empty in the viewport.

This turned out not to be a missing teapot. The instrumentation showed the
geometry was present, but the object origin was far from the actual mesh. The
previous centering logic moved the object origin rather than centering the mesh
geometry itself.

That was fixed by setting each imported mesh origin to its geometry bounds
before centering and scaling.

### What Blender Then Confirmed
After the fix:

- the teapot was loaded and centered correctly
- the Blender reference render succeeded
- Freestyle clearly ran on the teapot geometry

Observed Blender Freestyle stats for the teapot:

- `992 imported, 992 retained`
- `ViewMap edge count : 336`
- `Stroke count : 7`

This is a strong result because it proves the Blender-integrated Freestyle path
works materially better on the same teapot than the current standalone probe.

## What The Teapot Comparison Means

### Important Separation
The teapot investigation split the problem cleanly into two different classes:

1. host normalization problems
2. Freestyle line-engine problems

The upside-down / awkwardly framed teapot is primarily in the first class:

- import orientation
- object transform normalization
- camera viewpoint choice

It is not evidence that Freestyle itself is failing.

### Strongest Current Comparison
For essentially the same teapot geometry:

Standalone probe, after the loader normal and crease-angle port:

- `992` winged-edge faces
- `215` feature edges
- `118` silhouette edges
- `77` crease edges
- `148` `ViewMap` edges
- raw / visible PDF edge output

Blender reference:

- `992` imported triangles retained
- `234` feature edges
- `125` silhouette edges
- `77` crease edges
- `308` `ViewMap` edges
- `20` final strokes

This is the clearest current behavioral divergence.

It means the current standalone gap is real, not just aesthetic:

- host contract parity improved materially
- the old standalone oversmoothing bug was real and has now been reduced
- a smaller feature-classification gap remains
- a larger `ViewMapBuilder` / visibility gap still remains

## Why Blender Differs From The Standalone Port

The best current explanation is:

- the raw triangle geometry is broadly the same
- the semantic mesh data is not the same

That distinction matters more than it sounds.

For the teapot, both paths now agree on the coarse topological picture:

- `992` faces / triangles
- `64` border edges
- `1456` paired non-border edges

So the main difference is not that Blender has a totally different teapot.
The main difference is that Blender enriches and interprets the `.3DS` file
before Freestyle sees it, while the older standalone path historically passed a
much flatter, oversmoothed interpretation downstream.

### What Blender Does To The `.3DS` Data

Blender's `.3DS` importer does not just read vertex positions and triangle
indices.

In the importer script:

- `OBJECT_SMOOTH` is read as smoothing-group data
- per-face visibility flags are turned into `use_edge_sharp`
- smoothing groups become `poly.use_smooth`
- `MORPH_SMOOTH` becomes `use_auto_smooth` plus `auto_smooth_angle`
- object transforms from the file are applied to the imported object

Those steps happen in:

- `.../scripts/addons/io_scene_3ds/import_3ds.py`

After that, Freestyle's Blender-side loader does another important round of
preparation in `BlenderFileLoader::insertShapeNode`:

- triangulation with `looptris_calc`
- split loop-normal computation with `BKE_mesh_calc_normals_split`
- use of the mesh `sharp_face` attribute
- choice between split per-corner normals and flat per-face normals
- object-to-world and camera-space transform
- near/far clipping before `IndexedFaceSet` emission

Those steps happen in:

- `source/blender/freestyle/intern/blender_interface/BlenderFileLoader.cpp`

So Blender's Freestyle path receives a mesh that already carries:

- sharpness information
- smoothing information
- split-normal information
- transformed and clipped triangle data

### Why The Old Standalone Path Was Different

The old standalone `MaxFileLoader` path used older lib3ds-style normal
handling and effectively oversmoothed the teapot.

That is why the earlier standalone counts were so far off:

- `normal_discontinuity_edges: 0`
- `hard_silhouette_candidate_edges: 0`
- `crease_edges: 0`

while Blender on the same teapot reported:

- `Normal discontinuity edge count : 1456`
- `Hard silhouette candidate edge count : 125`
- `Crease edge count : 77`

That was the key proof that the first major mismatch was semantic mesh
preparation, not camera placement and not `ViewMapBuilder`.

### What The Port Fixed

The standalone probe now uses a much closer contract:

- hard per-face normals in the probe path
- Blender-like `120°` crease angle policy

That moved the standalone counts much closer to Blender:

- standalone: `215` feature, `118` silhouette, `77` crease
- Blender: `234` feature, `125` silhouette, `77` crease

So the loader-side normal contract was the largest early mismatch, and it was
real.

### What Still Differs

Two things still differ:

1. a smaller remaining classification gap
   - `118` vs `125` hard silhouettes
   - `215` vs `234` feature edges

2. a larger downstream `ViewMap` gap
   - standalone `148` edges
   - Blender `308` edges

So the correct current statement is:

- geometry is broadly the same
- semantic mesh interpretation is not yet fully the same
- Blender does meaningful preprocessing and interpretation of `.3DS` data
- the standalone path is now closer, but not yet behaviorally identical

## Current Interpretation

### What Is Proven
- Freestyle core architecture is still recognizable and inspectable in Blender
  3.6.23.
- A substantial portion of the line-engine path can run outside full Blender.
- The most promising extraction seam is still around the host contract before
  `WXEdgeBuilder`.
- Blender remains the right behavior oracle.

### What Is Not Yet Solved
- the remaining front/back face classification gap on the teapot
- camera / projection / visibility parity between standalone and Blender
- the large `ViewMapBuilder` / visibility gap after feature classification
- stroke-level parity between standalone output and Blender editor-mode output

## Recommended Next Steps

1. Keep the Blender teapot reference render as the visual oracle.
   That is the comparison image the standalone port should chase.

2. Keep pushing the standalone host toward Blender's pre-`WXEdgeBuilder`
   contract.
   In practice this means:
   - remaining normal / smoothness parity
   - front/back face classification parity
   - projection / viewport setup
   - grid / visibility behavior

3. Compare counts and line structure again after each standalone host change.
   The target is not just "looks nicer"; it is better behavioral parity against
   Blender.

## Bottom Line
The investigation has moved from vague browsing to concrete structure:

- Blender behavior is now live-traced and reproducible.
- A standalone line-engine path already exists.
- The teapot comparison showed that the main current gap is not "does Freestyle
  work", but "does the host deliver the right truth to the line engine".

That is a much better place to be than at the start.
