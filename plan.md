# Polytope Oracle Methodology — Prove, Validate, Extend

## Trust Boundary

**Trusted** (oracle — never to be second-guessed):
- `tools/polytope_oracle/polytope_numbers.py` — numeric polytope model + ray intersection
- `tools/polytope_oracle/polytope_validator.py` — 20-check single-polytope validator
- `tools/polytope_oracle/polytope_scene.py` — detached multi-object scene validator
- `tools/polytope_oracle/freestyle_comparison.py` — oracle-vs-Freestyle diff harness
- `tools/polytope_oracle/pure_pdf.py` — zero-dep PDF generator

**Validated** (Freestyle code that has passed oracle comparison):
- `pyfreestyle/geometry_truth.py` — front-facing, visibility, silhouette on polytopes
- `pyfreestyle/mesh.py` — edge topology, face normals, face centers
- `pyfreestyle/pdf.py` (face_visibility) — QI=0 classification

**Untested** (still needs oracle comparison):
- `pyfreestyle/view_map_builder.py` — ViewMap pipeline (chaining, T-vertices, QI)
- `pyfreestyle/features.py` — crease, suggestive contour, ridge/valley classifiers
- `pyfreestyle/chaining.py` — edge chain computation
- `pyfreestyle/winged_edge.py` — curvature estimation for smooth meshes
- `pyfreestyle/camera.py` — projection accuracy vs oracle camera
- `examples/icosahedron_visible.py` — smooth icosphere pipeline
- `examples/icosahedron_ground_truth.py` — smooth icosphere pipeline

**Separate domain** (smooth derivatives — do not conflate with polytope work):
- `pyfreestyle/curvature.py`
- `pyfreestyle/steerable.py`

---

## Phase 1 — Build the Oracle ✓ DONE

### Step 1: Trust the numbers

The oracle object is purely numeric:

```
Polytope = vertices[N×3] + faces[list[list[int]]] + center[3] + sphere_radius
```

JSON is only a serialization dump — never a second object-definition system.
No file I/O can corrupt the meaning of a vertex coordinate or a face index.

### Step 2: Trust the math

Every geometric operation is closed-form analytic:

- Face normal: `normalize(Σ cross(edge_i, edge_{i+1}))` over the face loop
- Face plane: defined by first vertex as anchor, normal as oriented plane
- Ray-face intersection: solve `t = n·(anchor - origin) / (n·direction)`, then
  test if the hit point is inside the convex polygon using signed halfplane
  tests around the perimeter
- Front-facing: `dot(normal, view_direction) > 0`

No triangulation. No interpolation. No mesh processing.

### Step 3: Build the validator (20 checks)

| Block | Checks | Invariant |
|-------|--------|-----------|
| Sanity | face_count_positive, vertex_count_positive | Non-empty mesh |
| Face validity | face_size≥3, distinct vertices, valid indices, all vertices used | Well-formed polygons |
| Vertex uniqueness | no_duplicate_vertex_positions | No zero-length edges |
| Topology | closed_edge_incidence, graph_connected, V/E/F/Euler match expected | Closed 2-manifold |
| Combinatorial | face_edge_sum = 2E, vertex_valence_sum = 2E | Handshake lemma |
| Geometry | faces_planar ≤ 1e-7, outward_normals, convex_halfspace ≤ 1e-7 | Correct geometry |
| Sphere | bounded_by_sphere, inscribed_vertex_radius | Correct bounding sphere |
| Ray-casting | center_rays_hit_boundary, ambiguity count | Every center ray hits |

### Step 4: Run the known corpus

7 convex polytopes with mathematically proven V/E/F/Euler:

```
tetrahedron     4   6   4   2
cube            8  12   6   2
octahedron      6  12   8   2
icosahedron    12  30  20   2
prism_4         8  12   6   2
prism_6        12  18   8   2
prism_8        16  24  10   2
```

All 20 checks × 7 cases = 140 assertions must pass. Result: 140/140 PASS.

---

## Phase 2 — Validate Freestyle on Polytopes ✓ DONE

### Step 5: Point the oracle at untrusted code

Feed identical geometry into both systems:

1. Build polytope scene → convert to Freestyle Mesh via `scene_to_freestyle_mesh()`
2. Convert oracle `TrustedCamera` → Freestyle `Camera`
3. Run oracle `compute_scene_face_visibility()` → golden visible-face set
4. Run Freestyle `compute_geometry_truth()` → test visible-face set
5. Diff the sets. Zero mismatches = validated.

### Step 6: Choose adversarial test cases

Three scenes deliberately chosen to stress different invariants:

| Scene | What it proves |
|-------|---------------|
| `two_prisms` | Detached components are not merged; 2 separate silhouette chains; no false chaining across objects |
| `two_solids` | Mixed geometry types (cube + octahedron) don't confuse classifiers; different V/E/F per object handled correctly |
| `partial_occlusion` | Inter-object occlusion is computed correctly; the prism's single front-facing face is occluded by the cube; the prism produces zero silhouette edges |

### Step 7: Record the trust boundary

Only code that has passed oracle comparison is moved into the Validated
category. Everything else stays Untested. No exceptions.

Result: 3/3 scenes MATCH on front-facing, visible faces, silhouette edges.

---

## Phase 3 — Extend (NEXT)

### Rule: One capability at a time

Never add two things at once. Each extension must be verified against the
oracle before starting the next.

### Extension A — ViewMap pipeline

Target: `pyfreestyle/view_map_builder.py`

What to verify:
- `compute_initial_view_edges` — FEdge creation from feature edges
- `_chain_view_edges` — chaining into ViewEdges (correct chain count, direction, closure)
- `compute_t_vertices` — T-vertex detection at 2D crossings
- `compute_edges_visibility` — QI per ViewEdge matches face-visibility expectations

Test scenes needed:
- Single prism: known silhouette chain = 1 closed loop of N edges
- Two prisms: 2 separate silhouette chains, no cross-object chaining
- Box behind box: correct occlusion QI values in overlapping region

### Extension B — Feature edge classifiers

Target: `pyfreestyle/features.py`

What to verify:
- `classify_feature_edges_we` — crease classification by dihedral angle
- `classify_suggestive_contours` — Kr zero-crossing on convex faces
- `classify_ridges_and_valleys` — curvature extrema

Test geometry needed:
- Cube (90° edges) vs prism with varying dihedral angles
- Icosahedron subdivisions for curvature estimates
- Known curvature shapes (sphere, cylinder approximations)

### Extension C — Smooth mesh domain

Target: `pyfreestyle/winged_edge.py` (curvature), `pyfreestyle/curvature.py`

What to verify:
- `compute_vertex_curvatures` — principal curvatures on icosphere
- Radial curvature Kr matches analytic expectations
- Suggestive contours on subdivided icosahedron

Test geometry needed:
- Icosphere at subdivisions 0, 1, 2 — compare against known curvature values
- Unit sphere analytic curvatures (K1 = K2 = 1/R)

### Extension D — Full pipeline end-to-end

Target: `examples/icosahedron_visible.py`, `examples/icosahedron_ground_truth.py`

What to verify:
- Entire pipeline from mesh → winged edge → features → viewmap → style → PDF
- Output PDF strokes match expected visible edges
- No spurious strokes on hidden edges

---

## Proof Sheet Conventions

Every validation run produces:

| Output | Format | Contents |
|--------|--------|----------|
| `*_validation.json` | JSON | All check flags, metrics, per-face visibility, silhouette edges |
| `*_numbers.json` | JSON | Vertices, faces, center, bounding sphere radius |
| `*.obj` | Wavefront OBJ | World-space mesh |
| `*.ply` | Stanford PLY | World-space mesh |
| `*.pdf` | PDF | 4-panel proof: isometric + 3 orthographic views |

PDF rendering conventions:
- Front-facing faces: filled warm off-white (0.96 gray) — reads as solid 3D
- Silhouette edges: bold (0.95pt, 0.02 gray) — boundary of visible surface
- Visible-face seams: medium (0.45pt, 0.45 gray) — internal edges on visible surface
- Hidden edges: dashed (0.45pt, 0.82 gray) — edges behind the object
- Border edges: solid (0.62pt, 0.18 gray) — open mesh boundaries

---

## Key Principle

**The oracle never trusts anything it hasn't proven from first principles.**

A vertex is a float triple. A face is an index list. A normal is a cross product.
A ray hit is a plane equation. Everything else — V/E/F counts, Euler
characteristic, planarity error, convexity, visible sets, silhouette
boundaries — is derived from those four primitives through operations that
are closed-form, deterministic, and verifiable by inspection.

This means we can say with confidence: *the oracle is correct for convex
polytope geometry, and Freestyle's geometry-truth layer matches it exactly.*
Everything built on top can now use that layer as its own ground truth.
