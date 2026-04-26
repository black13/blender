# Freestyle Call Diagrams

This note captures the current working picture of the Blender 3.6.23 Freestyle
pipeline and the standalone `freestyle-qt5` pipeline.

It is meant to answer two practical questions:

1. Where do the two pipelines line up stage-for-stage?
2. Where is the first proven divergence?

The current answer is:

- The two paths line up reasonably well through mesh loading and winged-edge
  construction.
- The first major proven divergence is before `ViewMapBuilder`, in the normal /
  smoothing contract feeding feature-edge classification.
- After that loader-side gap was reduced, a smaller remaining classification
  gap and a larger `ViewMapBuilder` gap remained.

## Blender 3.6.23 Call Path

```mermaid
flowchart TD
  A["RE_RenderFreestyleExternal
  source/blender/render/intern/pipeline.cc"] --> B["FRS_do_stroke_rendering
  source/blender/freestyle/intern/blender_interface/FRS_freestyle.cpp"]
  B --> C["Controller::LoadMesh
  source/blender/freestyle/intern/application/Controller.cpp"]
  C --> D["BlenderFileLoader::Load
  source/blender/freestyle/intern/blender_interface/BlenderFileLoader.cpp"]
  D --> E["BlenderFileLoader::insertShapeNode
  triangulate + normals + camera-space transform + clipping"]
  E --> F["WXEdgeBuilder::visitIndexedFaceSet
  source/blender/freestyle/intern/winged_edge/WXEdgeBuilder.cpp"]
  F --> G["Controller::ComputeViewMap"]
  G --> H["FEdgeXDetector::processShapes
  classify feature edges"]
  H --> I["ViewMapBuilder::BuildViewMap
  project + intersect + visibility"]
  I --> J["Canvas::Draw"]
  J --> K["parameter_editor.process(...)
  Python style policy"]
  K --> L["Operators::create
  stroke creation"]
```

## Standalone `freestyle-qt5` Call Path

The current standalone reference path is the probe path in:

- `/Users/jjosburn/Documents/programming/cmake-cpp-linedraw-blender/freestyle-qt5/tools/FreestylePipeline.cpp`

```mermaid
flowchart TD
  A["freestyle_3ds_probe
  tools/freestyle_3ds_probe.cpp"] --> B["runFreestylePipeline
  tools/FreestylePipeline.cpp"]
  B --> C["MaxFileLoader::Load
  src/scene_graph/MaxFileLoader.cpp"]
  C --> D["MaxFileLoader::RenderNode
  lib3ds mesh -> IndexedFaceSet"]
  D --> E["WXEdgeBuilder::visitIndexedFaceSet
  src/winged_edge/WXEdgeBuilder.cpp"]
  E --> F["canonicalizeWingedEdgeOrientation"]
  F --> G["normalizeWingedEdgePlacement"]
  G --> H["FEdgeXDetector::processShapes
  src/view_map/FEdgeXDetector.cpp"]
  H --> I["ViewMapBuilder::BuildViewMap
  src/view_map/ViewMapBuilder.cpp"]
  I --> J["ViewMapTesselator3D
  optional scene-graph line output"]
  I --> K["collectProjectedViewEdges
  raw/visible PDF export"]
```

## Alignment Point

The cleanest alignment point is still the handoff into `WXEdgeBuilder`.

Above that point:

- Blender path: `BlenderFileLoader`
- Standalone path: `MaxFileLoader`

Below that point:

- both paths use Freestyle-owned topology and line-engine code

That is why `WXEdgeBuilder` remains the most useful extraction seam.

## First Proven Divergence

The current teapot comparison proved that the two paths diverge before
`ViewMapBuilder`.

### Blender teapot after `FEdgeXDetector::processShapes`

- `Feature edge count : 234`
- `Silhouette edge count : 125`
- `Smooth silhouette edge count : 0`
- `Border edge count : 64`
- `Crease edge count : 77`

### Standalone teapot after loader normal + crease-angle parity work

- `feature_edges: 215`
- `silhouette_edges: 118`
- `smooth_silhouette_edges: 4`
- `border_edges: 64`
- `crease_edges: 77`

### Candidate-edge comparison

Blender:

- `Paired edge count : 1456`
- `Normal discontinuity edge count : 1456`
- `Front-facing XOR edge count : 125`
- `Hard silhouette candidate edge count : 125`
- `Crease candidate edge count (<=0.5) : 77`

Standalone:

- `paired_edges: 1456`
- `normal_discontinuity_edges: 1456`
- `front_facing_xor_edges: 118`
- `hard_silhouette_candidate_edges: 118`
- `crease_candidate_edges_05: 77`

### Meaning

- `border_edges` matching at `64` says the topology is not completely wrong.
- `paired_edges` and `normal_discontinuity_edges` now matching says the largest
  early loader oversmoothing bug has been reduced.
- The remaining mismatch in `front-facing XOR`, `silhouette`, and total
  `feature` categories means the next gap is in face classification or data
  feeding that classification.
- `ViewMapBuilder` is still not the first place to investigate, but it becomes
  important again once the `118` vs `125` silhouette gap is understood.

## Narrowing Strategy

The next comparison should be done stage-by-stage, comparing the same state on
both sides at the same checkpoint.

### Checkpoint 1: Loader output

Compare:

- triangle count
- bbox
- per-face normals
- any smoothness / material / edge-mark semantics

Blender side:

- `BlenderFileLoader::insertShapeNode`

Standalone side:

- `MaxFileLoader::RenderNode`

This is the highest-value comparison because it feeds everything after it.

### Checkpoint 2: Winged-edge topology

Compare:

- number of `WShape`s
- number of vertices, edges, faces
- whether the same geometric edges are represented as sharp or smooth

Relevant stage:

- `WXEdgeBuilder::visitIndexedFaceSet`

### Checkpoint 3: Smooth-edge preparation

Compare:

- number of smooth layers on each `WXFace`
- number of `WXSmoothEdge`s retrieved for silhouette nature

This is especially important because the current standalone path reports many
`smooth silhouette` edges where Blender reports hard `silhouette` and `crease`
edges instead.

### Checkpoint 4: Feature classification

Compare:

- `feature edge count`
- `silhouette edge count`
- `smooth silhouette edge count`
- `border edge count`
- `crease edge count`

Relevant stage:

- `FEdgeXDetector::processShapes`

This is the first stage where we already have hard evidence of divergence.

### Checkpoint 5: View-map and visibility

Only after Checkpoint 4 is close should we compare:

- `ViewMap edge count`
- visible edge count
- stroke count

Relevant stage:

- `ViewMapBuilder::BuildViewMap`

## Most Likely Current Causes

Based on the current evidence, the most likely causes are:

1. Blender's `.3DS` importer plus `BlenderFileLoader::insertShapeNode`
   produces richer smoothing / split-normal semantics than the old standalone
   path.
2. The remaining gap is likely in front/back face classification and related
   orientation or smooth-edge semantics.
3. The standalone `ViewMapBuilder` path is older and still likely explains a
   significant part of the `148` vs `308` `ViewMap` edge gap.

## Practical Next Step

The next useful comparison is:

1. Narrow the remaining `front_facing_xor_edges` gap:
   - Blender `125`
   - standalone `118`
2. Compare face orientation and front/back status on the same teapot edges.
3. Only after that, investigate why `ViewMapBuilder` still produces:
   - Blender `308`
   - standalone `148`

That will tell us whether the fix belongs in:

- loader semantics
- smooth-edge construction
- or the detector itself
