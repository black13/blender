# PyFreestyle — pipeline architecture

## Production flow

```
                          TWO PATHS
                              │
              ┌───────────────┴───────────────┐
              │                               │
     Simple wireframe               Classified feature pipeline
              │                               │
              ▼                               ▼
    icosphere()                    icosphere()  shapes.py
    cylinder()                     cylinder()
    regular_prism()                regular_prism()
    hollow_prism()                 hollow_prism()
              │                               │
              ▼                               ▼
    build_winged_edge()            build_winged_edge()  winged_edge.py
              │                               │
              ▼                               ▼
    default_camera()               default_camera()     session.py
    Camera()                       Camera()             camera.py
    [A4 210×297mm]                 [A4 210×297mm]
              │                               │
              ▼                               ▼
    project_point() per edge       classify_feature_edges_we()  features.py
    (no culling, no filtering)     ── border, silhouette, crease,
              │                        edge_mark, material_boundary
              ▼                    classify_suggestive_contours()
    Stroke + StrokeVertex          classify_ridges_and_valleys()
    (every edge = one stroke)            │
              │                         ▼
              ▼                    compute_initial_view_edges()  view_map_builder.py
    strokes_to_layered_pdf()       ── project vertices → SVertices
    style.py (px→mm→PDF pt)        ── create FEdges
              │                    ── chain → ViewEdges
              ▼                    ── T-vertex detection (2D crossings)
    PDF                            ── FEdge splitting at TVertices
    (A4, physical mm)                    │
                                       ▼
                                   compute_edges_visibility()  view_map_builder.py
                                   ── ray-cast QI via Grid
                                   ── majority-vote per ViewEdge
                                         │
                                         ▼
                                   StyleModule  style.py
                                   ── Predicates (QI, nature, steerable, boolean)
                                   ── Shaders (thickness, color, jitter, bezier, texture)
                                   ── execute(view_map) → list[Stroke]
                                         │
                                         ▼
                                   Canvas / strokes_to_layered_pdf()
                                   ── layered compositing
                                   ── px → mm → PDF points
                                         │
                                         ▼
                                   PDF (A4, physical mm)
```

## Module map

```
pyfreestyle/
├── geom.py                  Vec2/Vec3 math (add, sub, dot, cross, normalize)
├── mesh.py                  Mesh dataclass (vertices, faces, edge_marks)
├── camera.py                Camera (position, target, projection, A4 paper, px↔mm)
├── shapes.py                icosphere, cylinder, regular_prism, hollow_prism, regular_ngon
├── stl.py                   STL loader (ASCII + binary, vertex welding)
│
├── winged_edge.py           WVertex, WEdge, WFace, WShape, WingedEdge, build_winged_edge()
├── winged_edge_validate.py  Topology invariant checker (10 categories of checks)
│
├── curvature.py             PrincipalCurvature, estimate_principal_curvatures(), radial_curvature()
├── features.py              classify_feature_edges_we(), classify_suggestive_contours(),
│                            classify_ridges_and_valleys(), classify_material_boundaries()
│
├── view_map.py              SVertex, FEdge, ViewVertex, ViewEdge, ViewShape, ViewMap
├── view_map_builder.py      compute_initial_view_edges(), compute_t_vertices(),
│                            split_fedges_at_tvertices(), compute_edges_visibility()
├── grid.py                  Triangle, Grid (voxel ray-cast acceleration)
│
├── chaining.py              Chain, chain_feature_edges()
├── style.py                 Predicate1D, QI/Nature/Steerable/Boolean predicates,
│                            Shader, 12 shaders (thickness, color, jitter, bezier, texture),
│                            Stroke, StrokeVertex, StyleModule, strokes_to_layered_pdf()
├── canvas.py                Canvas (named layered stroke compositing)
│
├── hatching.py              hatch_faces(), bucket_faces(), FacetGroup
├── bezier.py                BezierSegment, fit_curves() (Schneider algorithm)
├── noise.py                 noise_2d(), noise_1d(), turbulence(), turbulent_offset()
├── steerable.py             SteerableViewMap (directional edge bucket)
├── textures.py              StrokeTexture, burin_taper(), needle_point(),
│                            roulette_wheel(), wave_pattern(), random_grain()
│
├── pdf.py                   _build_pdf(), chains_to_pdf_with_faces(), shade_faces(),
│                            face_visibility(), FaceFillSpec, LayerSpec
├── svg.py                   chains_to_svg()
│
├── specs.py                 SceneSource, CameraSpec, PipelineSpec, ExpectedMeasurements
├── verification.py          VerificationCase, verification_cases() (7 bootstrap scenes)
├── session.py               default_camera(), orthographic_camera(), extract_lines()
├── kit.py                   PyFreestyleKit, starter_kit() (convenience wrapper)
├── walkthrough.py           build_walkthrough_report(), write_walkthrough() (debug PDFs)
├── cli.py                   pyfreestyle-kit CLI entry point
│
└── __init__.py              Package exports
```

## Feature edge kinds

All 8 kinds classified:

| Kind | Source | Trigger |
|------|--------|---------|
| `border` | `features.py:classify_feature_edges_we` | Edge with only 1 adjacent face |
| `silhouette` | same | One face front-facing, other back-facing |
| `crease` | same | Dihedral angle ≥ threshold (default 60°) |
| `edge_mark` | same | User-marked edges in Mesh |
| `material_boundary` | `features.py:classify_material_boundaries` | Adjacent faces have different material_index |
| `suggestive_contour` | `features.py:classify_suggestive_contours` | Radial curvature Kr crosses zero along edge |
| `ridge` | `features.py:classify_ridges_and_valleys` | K1 > 0 at both vertices, front-facing |
| `valley` | same | K2 < 0 at both vertices, front-facing |

## Shader catalog

| Shader | Effect |
|--------|--------|
| `ConstantThicknessShader` | Uniform mm line width |
| `ConstantColorShader` | Uniform RGB color |
| `IncreasingThicknessShader` | Linear ramp by vertex index |
| `TaperedThicknessShader` | Thin→thick→thin profile |
| `AlongStrokeThicknessShader` | Thickness mapped to curvilinear t |
| `AlongStrokeColorShader` | Color gradient along curvilinear t |
| `BlendShader` | Weighted blend of two shaders |
| `JitterShader` | Perlin noise position displacement |
| `TextureThicknessShader` | 1D texture pattern → variable thickness |
| (via `StyleModule.execute(bezier_fit=True)`) | Cubic Bezier smoothing |

## Engraving texture presets

| Preset | Character |
|--------|-----------|
| `burin_taper()` | Thin entry/exit, full width middle — bullet-nose ends |
| `needle_point()` | Uniform thin line with dot marks at endpoints |
| `roulette_wheel(teeth=N)` | Periodic dotted pulses along the stroke |
| `wave_pattern(freq=N)` | Sinusoidal thickness variation |
| `random_grain(density=N)` | Correlated noise for hand-engraved feel |

## C++ Freestyle coverage

```
Subsystem        Status
─────────────────────────────────────
WingedEdge       ✓ complete
Feature class.   ✓ all 8 kinds
ViewMap data     ✓ SVertex, FEdge, ViewEdge, ViewVertex, ViewMap
ViewMap builder  ✓ steps 1,2,4 (projection, T-vertices, QI)
Grid/ray-cast    ✓ voxel grid + Möller-Trumbore
Stroke/Shader    ✓ 12 shaders, 7 predicates, StyleModule
Chain            ✓ topological chaining
Canvas           ✓ layered compositing
Bezier/FitCurve  ✓ Schneider algorithm
Noise            ✓ Perlin 2D + turbulence
SteerableVM      ✓ directional edge bucket
Texture strokes  ✓ 5 engraving presets
Face shading     ✓ Lambertian + painter's algorithm
─────────────────────────────────────
Remaining
  SteerableVM step 3   directional image pyramids (C++ detail)
  SweepLine            Bentley-Ottmann intersection (perf, not feature)
  Cap/join styles      butt, round, square for stroke ends
  Scene graph          Node hierarchy (optional)
  Blender bridge       SWIG bindings (out of scope)
```

## Physical units

All output is keyed to physical mm on A4 paper (210×297mm).

- Camera: `image_width=595`, `image_height=842` → 1 px = 1 PDF point
- `Camera.px_to_mm_x()/px_to_mm_y()` for physical conversion
- `Camera.mm_to_px_x()/mm_to_px_y()` for the inverse
- PDF page size: `paper_width_mm × 72/25.4` PDF points
- Stroke thickness parameters are in mm (e.g. `0.05` = 0.05mm)
- Hatch spacing: world-space units (translated to mm by projection)
- Jitter amplitude: pixel-space (convert: `px = mm × img_width / paper_width_mm`)

## Examples

```
examples/
├── icosahedron_wire.py       Full icosahedron: all 30 edges visible, no filtering.
│                             The simplest pipeline entry point.  F5 in VS Code.
└── icosphere_all_facets.py    Icosphere subd 2: 320 triangles, 480 edges visible.
                              No classification, no occlusion — every edge rendered.
```
