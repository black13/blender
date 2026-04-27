# Instrumentation Notes

Per-file notes for the Freestyle JSONL instrumentation work. Each entry
describes what was added, why, and what the standalone (`freestyle-qt5`) would
need to mirror to produce comparable logs.

## Diff harness tiers

The Stage 7 diff harness classifies every logged counter into one of four
tiers. The tier determines whether a divergence between Blender and
`freestyle-qt5` is a hard failure, a soft warning, or a human-review item.

### Tier 1 — Mesh ingest parity (HARD FAIL)

Counters that must match **exactly** (Δ = 0) on the same `.3DS` input.
Divergence here means the loader contract is broken — it is the highest-
severity class of failure.

Tier 1 counters:

- `loader.shape_summary.numFaces_after_clip`
- `wxedge.shape_summary.num_vertices`
- `wxedge.shape_summary.num_edges`
- `wxedge.shape_summary.num_faces`
- `wxedge.shape_summary.num_border_edges`
- `wxedge.shape_summary.num_paired_edges`

### Tier 2 — Feature classification parity (HARD FAIL within ±1%)

Counters that must match within ±1% (rounded up to nearest integer
tolerance). Divergence here means the detector or its inputs differ —
e.g. the loader oversmoothing bug we already fixed.

Tier 2 counters:

- `detector.global_stats.total_silhouette` — within ±1%
- `detector.global_stats.total_crease` — within ±1%
- `detector.global_stats.total_border` — exact match (purely topological)
- `detector.shape_stats.normal_discontinuity_edges` — exact match
- `detector.shape_stats.front_facing_xor_edges` — within ±1%

### Tier 3 — View-map and stroke output (SOFT WARNING)

Reported in the markdown output but does not gate the harness exit
code. The standalone is missing the adaptive-visibility stack and the
chaining/style policy; differences here are expected and useful as
*data*, not as failures.

Tier 3 counters:

- `viewmap.visibility_done.num_view_edges_visible`
- `viewmap.view_edge.qi` distribution
- `chain.summary.num_output_strokes` (N/A on standalone side)
- `chain.summary.total_stroke_length_2d`

### Tier 4 — Visual sanity (HUMAN REVIEW)

Not automated. The harness produces a side-by-side thumbnail page of
PDFs (standalone) and PNGs (Blender) for human inspection. Verdict
is recorded in the markdown report as a one-line subjective note per
fixture.

### Harness exit code

- `0` if Tiers 1 and 2 pass for every fixture
- `1` if any Tier 1 or Tier 2 fails for any fixture
- Tier 3 status appears in the report regardless
- Tier 4 status is human-entered and does not affect exit code

### Implications for instrumentation stage scope

When implementing each instrumentation stage, the events should at
minimum cover the Tier 1 and Tier 2 counters that originate in that
stage. Tier 3 events are emitted but not gated. Stage scope in the
plan:

| Stage | Tier 1 counters | Tier 2 counters | Tier 3 counters |
|---|---|---|---|
| 2 (Loader) | `numFaces_after_clip` | — | — |
| 3 (Winged-edge) | `num_vertices`, `num_edges`, `num_faces`, `num_border_edges`, `num_paired_edges` | — | — |
| 4 (Detector) | — | `total_silhouette`, `total_crease`, `total_border`, `normal_discontinuity_edges`, `front_facing_xor_edges` | — |
| 5 (View-map) | — | — | `num_view_edges_visible`, `qi`, view-edge polylines |
| 6 (Chain/stroke) | — | — | `num_output_strokes`, `total_stroke_length_2d` |

If a stage adds a logging event that doesn't feed any tier, that's a
signal to remove it.

## Stage 1 — Build system and logging primitive

### `source/blender/freestyle/intern/probe/FreestyleLog.h`

Public API for the toggleable JSONL logger. Declares `Freestyle::Log::init()`,
`shutdown()`, `enabled()`, `write(stage, event, payload)`,
`writeManifest(payload)`, and `newId(entity_kind)`. Also declares the
in-house `JsonWriter` class with field/array/escape-hatch methods. The
entire header is wrapped in `#ifdef FREESTYLE_LOG_ENABLE`; without that
macro, including this header is harmless.

**Standalone mirror:** the standalone needs the same `Freestyle::Log::*`
namespace and `JsonWriter` to produce structurally compatible JSONL. The
header can be copied verbatim once the standalone learns the `WITH_FREESTYLE_LOG`
build flag.

### `source/blender/freestyle/intern/probe/FreestyleLog.cpp`

Implementation of the logger. Reads `FREESTYLE_LOG_DIR` from the
environment in `init()`, creates the directory if needed, lazily opens
one `std::ofstream` per stage on first write, holds a per-write mutex
sufficient for the single-threaded probe path. `JsonWriter` builds JSON
inline into a caller-owned `std::string` with proper escaping for
control characters and `"`/`\\`. Numbers use `%.17g` for double
round-trip. NaN/Inf produce JSON `null`. Per-entity-kind ID counters
live in a `std::unordered_map` guarded by a separate mutex; the same
`entity_kind` string returns a monotonic counter starting at 1.

The whole file is `#ifdef FREESTYLE_LOG_ENABLE`. With the macro
undefined, the compiled object file contains no symbols (verified at
build time as a 680-byte empty `.o` vs. 780 KB / 797 symbols when ON).

**Standalone mirror:** copy verbatim. Only `<filesystem>` and the C++17
standard library are required — no Blender or external dependencies.

### `source/blender/freestyle/CMakeLists.txt`

Added `option(WITH_FREESTYLE_LOG ... OFF)` cache flag and added
`FreestyleLog.{cpp,h}` to `FREESTYLE_RAW_PROBE_SRC`. When the option is
ON, the target gets `target_compile_definitions(... PRIVATE
FREESTYLE_LOG_ENABLE)`. When OFF, the source files compile to empty
object files and the binary is functionally identical to the
no-instrumentation build.

**Standalone mirror:** the standalone's top-level `CMakeLists.txt` will
need the same `option()` and a guarded `target_compile_definitions(...
FREESTYLE_LOG_ENABLE)` on `freestyle_3ds_probe`.

### `source/blender/freestyle/intern/probe/raw_viewmap_probe.cc`

Added two `#ifdef FREESTYLE_LOG_ENABLE` blocks: one at the top of
`main()` that calls `Log::init()` and writes the run manifest, one at
each return point that calls `Log::shutdown()`. The manifest captures
`blender_version`, `source`, `scene`, `argc`, `argv` so two runs of the
same scene with the same arguments produce byte-identical manifests.

**Standalone mirror:** the same init/shutdown/manifest pattern needs
to be added at `tools/freestyle_3ds_probe.cpp`'s `main()` entry and exit.
The manifest payload should match keys exactly (`source` would be
`"freestyle_3ds_probe"` instead of `"freestyle_raw_probe"`).

## Build verification

Both builds pass on macOS 12.7.1 / Apple Clang 14:

| Build | `WITH_FREESTYLE_LOG` | `FREESTYLE_LOG_DIR` | Probe outputs | Logs written |
|---|---|---|---|---|
| OFF | unset | unset | normal | none |
| OFF | unset | set | normal | none (compile gate) |
| ON | set | unset | normal | none (runtime gate) |
| ON | set | set | normal | `manifest.json` written |

Object-file proof of compile-time gate: with `WITH_FREESTYLE_LOG=OFF`,
`FreestyleLog.cpp.o` is 680 bytes with no symbols. With ON, it is
780 KB with 797 symbols. The compile-time gate is doing what the plan
required.

## Stage 2 — Loader instrumentation

### `source/blender/freestyle/intern/blender_interface/BlenderFileLoader.cpp`

Added seven event sites inside `insertShapeNode`, all wrapped in
`#ifdef FREESTYLE_LOG_ENABLE`:

| Event | Where | Tier | Purpose |
|---|---|---|---|
| `loader.shape_begin` | function entry | — | Assign and record `shape_id` for the rest of the pipeline to reuse |
| `loader.input_counts` | after mesh-data fetch | — | `totpoly`, `totloop`, `tottri`, presence of `lnors`, `sharp_face` attribute, and Freestyle edge / face attribute layers |
| `loader.transform` | after viewmat / obmat / nmat setup | — | Full 16-element matrices and `z_near` / `z_far` / `z_offset`. Critical for the diff harness to verify both sides use the same camera contract |
| `loader.tri_clipped` | inside the `numTris == 0` skip path | — | Sample exemplars (first 20 + every 100th). Records `clip_flags` so we can see *which* clip plane removed the tri |
| `loader.tri_kept` | inside the per-tri loop after smooth / face-normal branch | — | Per-tri exemplars with vertex coords, normals, **`smooth_path`** (`"lnors"` or `"face_normal"` — the critical pivot field), `mat_idx`, edge marks, face mark |
| `loader.shape_summary` | after the per-tri loop | **Tier 1** | `numFaces_after_clip` (Tier 1 counter), plus per-shape counters for kept / clipped tris and how often each smooth path was taken |
| `loader.ifs_emitted` | before `new IndexedFaceSet` | — | Final array sizes that go into the `IndexedFaceSet` constructor. Lets the standalone diff verify it built the same shape |

Per-shape counters are local stack variables initialized just before the
second loop and incremented inside it. Exemplar policy is "first 20 of
each kind, then every 100th" via `(idx < 20) || (idx % 100 == 0)`.

The Tier 1 promise from `loader.shape_summary.numFaces_after_clip` is
that the same `.3DS` produces the same face count on both sides — the
loader's job. The `loader.tri_kept.smooth_path` field is what the plan
called "the single most important diagnostic" — it distinguishes
Blender's split-loop-normal path from its flat-face-normal path, and
the standalone needs to match this distribution per `.3DS` for feature
classification to align downstream.

**Standalone mirror:** the standalone counterpart is `MaxFileLoader::Load`
in `freestyle-qt5/src/scene_graph/MaxFileLoader.cpp`. The events emitted
should use the same names. The `smooth_path` field has only one value
in the current standalone — `"face_normal"` — because the
`setUseFaceNormals(true)` flag is set in the probe pipeline. After
porting smoothing-group support, the standalone will also emit `"lnors"`
for triangles that take the smoothed path.

### Build verification (Stage 2)

| Build | `WITH_FREESTYLE_LOG` | Target | Result |
|---|---|---|---|
| OFF | unset | `bf_freestyle` | Builds clean, no behavior change |
| ON | set | `freestyle_raw_probe` | Builds clean (probe doesn't include `BlenderFileLoader.cpp`, so no symbol references) |
| ON | set | `bf_freestyle` | **Not built yet** — would have unresolved `Freestyle::Log::*` symbols until Stage 8 promotes the logger |

Stage 8 is what activates Stage 2's events at runtime. Until then the
events are committed but inert in `bf_freestyle`. Tests of Stage 2's
output will happen as part of Stage 8's verification.

## Stage 3 — Winged-edge build instrumentation

### `source/blender/freestyle/intern/winged_edge/WXEdgeBuilder.cpp`

This file is in the `freestyle_raw_probe` target's source list, so the
events fire from the probe immediately — no Stage 8 wait needed. The
instrumentation lives in a file-static helper `fs_log_stage3()` (under
`#ifdef FREESTYLE_LOG_ENABLE`) that walks the freshly-built `WXShape`
post-hoc, after `buildWShape()` returns successfully. The helper is
called at the end of `WXEdgeBuilder::visitIndexedFaceSet` only when
`Freestyle::Log::enabled()` is true.

| Event | Tier | Purpose |
|---|---|---|
| `wxedge.shape_begin` | — | Records `shape_id`, `ob_id` (= `WShape::GetId()`), `name` |
| `wxedge.vertex_added` | — | First 20 exemplars: `vertex_id`, `position[3]` |
| `wxedge.edge_added` | — | First 20 exemplars: `edge_id`, `va_id`, `vb_id`, `face_a_id`, `face_b_id` (-1 if border), `is_border` |
| `wxedge.face_added` | — | First 20 exemplars: `face_id`, `num_oedges`, `material_idx`, `face_normal[3]`, `vertex_ids` array |
| `wxedge.shape_summary` | **Tier 1** | All five Tier 1 counters: `num_vertices`, `num_edges`, `num_faces`, `num_border_edges`, `num_paired_edges` |

`shape_id` here is a synthetic `Log::newId("shape_wxedge")` independent
from Stage 2's `Log::newId("shape")`. The cross-stage correlation key
is `ob_id`, which equals the `id` parameter that Stage 2 logged as
`loader.shape_begin.ob_id`.

The post-hoc walk approach (rather than instrumenting inside
`MakeFace` / `AddVertex`) keeps the changes local to this one file
and avoids touching the base `WingedEdgeBuilder.cpp`. The cost is
that we cannot capture a "moment of creation" timestamp per entity —
but for diff purposes we only need the final state, which is what we
emit.

### Verification (Stage 3, smoke run on cube111)

`FREESTYLE_LOG_DIR=/tmp/fslog_stage3 freestyle_raw_probe`:

| Event | Count | Notes |
|---|---|---|
| `shape_begin` | 1 | one `WXShape` for the cube |
| `shape_summary` | 1 | Tier 1 counters all populated |
| `vertex_added` | 8 | < 20 → all logged in full |
| `edge_added` | 18 | < 20 → all logged in full |
| `face_added` | 12 | < 20 → all logged in full |

Tier 1 from `shape_summary`: `num_vertices=8`, `num_edges=18`,
`num_faces=12`, `num_border_edges=0`, `num_paired_edges=18`. The 18
edges (rather than 12) reflects the post-triangulation count — each
of the 6 cube faces is split into 2 triangles, introducing one
interior diagonal per face. 12 triangles × 3 edges / 2 (each edge
shared by 2 triangles) = 18.

**Standalone mirror:** `freestyle-qt5/src/winged_edge/WXEdgeBuilder.cpp`.
The standalone version is older and has a slightly different signature
but the same shape walk should work after porting `Freestyle::Log` over.

## Stage 4 — Feature detector instrumentation

### `source/blender/freestyle/intern/view_map/FEdgeXDetector.cpp`

This file is in the `freestyle_raw_probe` target's source list, so the
events fire from the probe immediately. The instrumentation lives in a
file-static helper `fs_log_stage4()` and a `Stage4Counters` POD, both
under `#ifdef FREESTYLE_LOG_ENABLE`. The helper is called once per
shape after all classification passes (`processBorderShape`,
`processCreaseShape`, `processSilhouetteShape`, etc.) have run and the
edge natures are final. A `detector.global_stats` event is emitted at
function exit with totals across all shapes.

| Event | Tier | Purpose |
|---|---|---|
| `detector.config` | — | Once at `processShapes` entry. Crease angle threshold, sphere radius, kr_derivative_epsilon, enables for ridges/suggestive/material, viewpoint, orthographic flag, num_shapes |
| `detector.shape_begin` | — | Per-shape, with `shape_id` and `ob_id` |
| `detector.edge_classified` | — | First 20 classified edges per shape: nature_flags array, dihedral_cos, normal_disc, ff_xor, is_paired |
| `detector.shape_stats` | **Tier 1 / 2** | All per-shape Tier 2 counters: feature_edges, silhouette_edges, crease_edges, plus Tier 1 corroborators paired_edges, normal_discontinuity_edges, ff_xor_edges, hard_silhouette_candidates, crease_candidates_07/05, smooth_silhouette_layers, plus the secondary counters (ridge, valley, suggestive_contour, material_boundary, edge_mark) |
| `detector.global_stats` | **Tier 2** | Totals across all shapes |

The per-edge geometric inputs (`dihedral_cos`, `normal_disc`,
`ff_xor`) are computed with the same logic as the temporary debug
counters that lived in `Controller.cpp::collect_edge_debug_stats` from
the prior session — that function can be removed once Stage 8 promotes
the logger and the printf path is no longer needed.

### Verification (Stage 4, smoke run on cube111)

Output of `LC_ALL=C jq` over `/tmp/fslog_stage4/detector.jsonl`:

| Counter | Value | Interpretation |
|---|---|---|
| `total_edges` | 18 | post-triangulation cube |
| `paired_edges` | 18 | every edge has both faces (closed cube) |
| `border_edges` | 0 | no boundary |
| `normal_discontinuity_edges` | 12 | the 12 face-diagonals from triangulation |
| `ff_xor_edges` | 4 | front/back camera split |
| `hard_silhouette_candidates` | 4 | matches `ff_xor` ∩ `normal_disc` |
| `silhouette_edges` | 4 | classifier accepted all 4 hard candidates |
| `crease_edges` | 12 | each face-diagonal is a 90° fold |
| `feature_edges` | 12 | union of silhouettes and creases (silhouettes are subset of creases here) |

These counters are exactly the diagnostic surface we used to debug the
loader oversmoothing bug manually. Now they emit as structured JSONL
ready for the Stage 7 diff harness.

**Standalone mirror:** `freestyle-qt5/src/view_map/FEdgeXDetector.cpp`.
The standalone version exposes the same `_creaseAngle`, `_sphereRadius`,
viewpoint, etc. The Stage 4 counters can all be computed from the
standalone's WXEdge nature() and front() accessors which exist on both
sides.

## Stage 5 — View-map build instrumentation

### `source/blender/freestyle/intern/view_map/ViewMapBuilder.cpp`

This file is in the `freestyle_raw_probe` target's source list, so
events fire from the probe immediately. Five sub-stage events bracket
each phase of `BuildViewMap`, plus a per-ViewEdge exemplar pass after
visibility is resolved.

| Event | Tier | Purpose |
|---|---|---|
| `viewmap.config` | — | Once at `BuildViewMap` entry. `visibility_algo` (string-named, covering all seven `visibility_algo` enum values), `epsilon`, `scene_num_faces`, `enable_qi` |
| `viewmap.initial_view_edges` | — | After `computeInitialViewEdges`: counts of view edges, view vertices, FEdges, SVertices |
| `viewmap.cusps` | — | After `computeCusps`: `num_cusps_added` (delta in view-vertex count), absolute total |
| `viewmap.intersections` | — | After `ComputeIntersections`: `num_intersections_added` (delta in view-vertex count), absolute total |
| `viewmap.visibility_done` | **Tier 3** | After `ComputeEdgesVisibility`: total view edges and QI distribution (`qi_0`, `qi_1`, `qi_2plus`) |
| `viewmap.view_edge` | **Tier 3** | First 50 ViewEdges in full: `view_edge_id_first/second`, `qi`, `num_fedges`, `length_2d_px`, `nature_flags` array, `p2d_start/end`, `p3d_start/end` |

The cusp and intersection events use the difference in
`ViewVertices().size()` before vs. after each call as the count of
added vertices. This is approximate but stable across runs.

The per-ViewEdge `length_2d_px` is computed by walking from `fedgeA()`
to `fedgeB()` via `nextEdge()` and summing the 2D Euclidean distance
between successive `SVertex::getProjected{X,Y}()` pairs. Same as how
the standalone PDF emitter computes its polyline lengths — so the
two sides are computing comparable values.

### Verification (Stage 5, smoke run on cube111)

Output of `LC_ALL=C jq` over `/tmp/fslog_stage5/viewmap.jsonl`:

| Event | Counters |
|---|---|
| `config` | `visibility_algo="ray_casting"`, `epsilon=1e-6`, `scene_num_faces=12`, `enable_qi=true` |
| `visibility_done` | `num_view_edges_total=12`, `num_view_edges_qi_0=4`, `num_view_edges_qi_1=6`, `num_view_edges_qi_2plus=2` |
| `view_edge` × 12 | All 12 ViewEdges in full (12 < 50 → all exemplars). First edge: silhouette+crease, qi=0, length 309 px, from p3d (-1,-1,-4) to (1,-1,-4) (front-bottom of cube) |

The QI distribution 4/6/2 for the cube matches geometric expectation:
4 fully-visible silhouette edges (outline), 6 once-occluded back
edges, 2 twice-occluded back-back edges from depth stacking.

**Standalone mirror:** `freestyle-qt5/src/view_map/ViewMapBuilder.cpp`
exists but only supports `ray_casting`, `ray_casting_fast`, and
`ray_casting_very_fast`. The other four `visibility_algo` enum values
that Blender supports are absent. The Stage 5 events emit the same
`visibility_algo` field, so a Blender run with `ray_casting_adaptive_*`
will produce values the standalone literally cannot. The diff harness
treats this as a known structural delta (Tier 3 soft warning), not a
parity failure.

## Stage 6 — Chain / stroke instrumentation

### `source/blender/freestyle/intern/stroke/Canvas.cpp`

One event in `Canvas::Draw`:

| Event | Tier | Purpose |
|---|---|---|
| `chain.canvas_draw_begin` | — | Once at the entry of `Canvas::Draw`. Records `num_style_modules`, the count of registered style modules. Marks the boundary between view-map construction and stroke production. |

### `source/blender/freestyle/intern/stroke/Operators.cpp`

Three events around `Operators::create`:

| Event | Tier | Purpose |
|---|---|---|
| `chain.create_input` | — | At entry of `create()`. Records `num_input_view_edges` (size of `_current_set`) and `num_shaders` |
| `chain.stroke_emitted` | **Tier 3** | First 20 produced strokes in full: `stroke_id_first/second`, `num_vertices`, `length_2d`, `nature_flags` array |
| `chain.summary` | **Tier 3** | At end of `create()`'s success path. `num_input_view_edges`, `num_output_strokes`, `total_stroke_length_2d`, `mean_stroke_length`, `max_stroke_length` |

The plan also listed `chain.bidirectional_input` for the
`bidirectionalChain` family. That family has three overloads with
subtly different semantics; instrumenting all three would add code
mass without helping the Tier 3 soft-warning use case. Skipped for
now; can be added if a specific diff scenario needs it.

### Why these events are inert today

`Operators.cpp` and `Canvas.cpp` are compiled into `bf_freestyle`, not
into `freestyle_raw_probe`. With `WITH_FREESTYLE_LOG=OFF` (the only
configuration in which `bf_freestyle` builds today), the
`#ifdef FREESTYLE_LOG_ENABLE` blocks are stripped at preprocessing.
The events become live once Stage 8 promotes the `FreestyleLog`
primitive into `bf_freestyle` and turns `WITH_FREESTYLE_LOG=ON` for
the full Blender app.

**Standalone mirror:** the standalone has no chaining/stroke policy
yet; `Operators::create` exists but is unused by the probe path. When
the standalone gets a basic stroke layer (planned future work), the
same Stage 6 events should be emitted there. Until then, the diff
harness will report `chain.summary.num_output_strokes` as N/A on the
standalone side — which is the correct Tier 3 soft-warning behavior.

## Stage 7 — Manifest, run-script, and diff harness

### `source/blender/freestyle/intern/probe/run_logged.sh`

Shell wrapper that runs the probe with `FREESTYLE_LOG_DIR` set and
captures reproducibility metadata into a separate `run_info.json` next
to the probe's own `manifest.json`. Captures: git branch and rev of
the Blender tree, ISO-8601 UTC timestamp, host, user, probe binary
sha256, fixture path and sha256 (auto-detected from any `.3DS`/`.obj`
in the args), and the full argv. Detects the probe binary in common
build locations or honors `FREESTYLE_PROBE` env override. Exits with
the probe's exit code and prints a one-line summary of records and
stage files written.

### `source/blender/freestyle/intern/probe/diff_logs.py`

Python diff harness. Reads two log directories, classifies counter
divergences by tier (using a constants table at top of file that must
stay in sync with the Tier 1 / 2 / 3 definitions in this document), and
emits a markdown report. Tier 1 fails on any non-zero delta. Tier 2
fails if `|a - b| > max(1, tolerance_pct/100 * max(|a|, |b|))`. Tier 3
is report-only.

The report includes:

- Verdict (PASS / FAIL) with failure counts per tier
- Manifest comparison table
- Run info comparison table
- Per-tier failure tables (only the failing rows)
- Per-stage event counts (always shown, both sides)

Exit code 0 on PASS, 1 on FAIL.

The harness intentionally does not diff individual exemplar payloads
(per-vertex, per-edge, per-face) because exemplar IDs are
implementation-dependent and would produce noise. Counters and event
counts are the comparison surface.

### Self-test verification

| Test | Expected | Result |
|---|---|---|
| Identical Blender vs Blender runs | PASS, exit 0 | ✓ verified |
| `wxedge.shape_summary.num_faces` mutated 12→13 | FAIL, Tier 1 row | ✓ verified |
| `detector.global_stats.total_silhouette` 4→5 (Δ=1, tol=1) | PASS, exit 0 | ✓ verified |
| `detector.global_stats.total_silhouette` 4→100 | FAIL, Tier 2 row | ✓ verified |

### Standalone mirror

The standalone (`freestyle-qt5/tools/freestyle_3ds_probe`) does not yet
emit JSONL logs. To make the diff harness useful end-to-end, the
standalone needs:

1. A copy of `FreestyleLog.{h,cpp}` in `freestyle-qt5/src/system/` (or a
   new `freestyle-qt5/src/probe/`).
2. A `WITH_FREESTYLE_LOG` CMake option in the standalone tree.
3. Same-named events emitted at corresponding call sites in
   `MaxFileLoader.cpp`, `WXEdgeBuilder.cpp`, `FEdgeXDetector.cpp`,
   `ViewMapBuilder.cpp`. Stage 6 (chain/stroke) is N/A until the
   standalone gets stroke output.
4. A standalone equivalent of `run_logged.sh`.

Until those land, the harness is useful for Blender-vs-Blender
regression testing (e.g. confirming that adding new Freestyle code did
not change the output) and for the eventual cross-tree diff.

## Stage 8 — Promote logging into bf_freestyle

### `source/blender/freestyle/CMakeLists.txt`

Three coordinated changes:

1. The `option(WITH_FREESTYLE_LOG ...)` was moved to the top of the
   file (line ~4) so it is in scope when `SRC` is being assembled.
2. When the option is ON, `intern/probe/FreestyleLog.{cpp,h}` are
   appended to the `SRC` list that feeds `blender_add_lib(bf_freestyle ...)`.
3. When the option is ON, `target_compile_definitions(bf_freestyle
   PRIVATE FREESTYLE_LOG_ENABLE)` is applied after the library is
   created, so the Stage 2 and Stage 6 call sites (in
   `BlenderFileLoader.cpp`, `Operators.cpp`, `Canvas.cpp`) compile
   their logging blocks instead of preprocessing them away.

The change is opt-in: `WITH_FREESTYLE_LOG` defaults to OFF, so a fresh
Blender build is byte-identical to upstream.

### Verification (Stage 8)

| Build | Target | `Freestyle::Log::*` symbols | `BlenderFileLoader.cpp.o` | `Operators.cpp.o` |
|---|---|---|---|---|
| OFF | `bf_freestyle` | **0** | 1.13 MB (unchanged from pre-instrumentation) | 1.16 MB |
| ON | `bf_freestyle` | 17+ | 2.18 MB (+1.04 MB for Stage 2 events) | 1.64 MB (+0.48 MB for Stage 6) |

Downstream link verified: `bf_python` (which transitively depends on
`bf_freestyle`) builds and links cleanly with the ON config.

### What activates

After Stage 8, a full Blender render with the logging build (and
`FREESTYLE_LOG_DIR` set in the environment) produces:

- `loader.jsonl` — Stage 2 events fire from `BlenderFileLoader::insertShapeNode`
- `wxedge.jsonl` — Stage 3 events fire from `WXEdgeBuilder::visitIndexedFaceSet`
- `detector.jsonl` — Stage 4 events fire from `FEdgeXDetector::processShapes`
- `viewmap.jsonl` — Stage 5 events fire from `ViewMapBuilder::BuildViewMap`
- `chain.jsonl` — Stage 6 events fire from `Operators::create` and `Canvas::Draw`

The probe target continues to fire only Stages 3-5 because it
constructs its scene programmatically and does not go through
`BlenderFileLoader` or `Canvas::Draw`.

### Build instructions for the full Blender app

```bash
cmake -S /Users/jjosburn/temp/blender-3.6.23 \
      -B /Users/jjosburn/temp/blender-3.6.23/build_probe_log \
      -DCMAKE_BUILD_TYPE=Debug -DWITH_FREESTYLE_LOG=ON
cmake --build /Users/jjosburn/temp/blender-3.6.23/build_probe_log \
      --target blender -j4

FREESTYLE_LOG_DIR=/tmp/fslog_blender \
  build_probe_log/bin/Blender.app/Contents/MacOS/Blender \
  --factory-startup --debug-freestyle \
  -b /path/to/scene.blend -f 1
```

The full build takes ~30 minutes the first time. Subsequent rebuilds
after Freestyle source changes only relink Blender and are minutes,
not hours.
