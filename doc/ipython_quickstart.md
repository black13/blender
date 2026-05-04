# IPython Quickstart

This prototype is designed to be explored interactively.

The higher-level starter kit is described in
`doc/pyfreestyle_kit.md`.

Projection notes are in
`doc/camera_projection_notes.md`.

Start an IPython shell from the repo root:

```bash
ipython -i tools/pyfreestyle_ipython.py
```

That preloads:

- `kit`, `cases`, `case_map`, `show_cases()`, `load_case()`, `render_case()`
- `regular_ngon`, `regular_prism`, `extrude_polygon`, `cylinder`
- `default_camera`, `orthographic_camera`, `describe_mesh`, `extract_lines`
- `estimate_principal_curvatures`, `radial_curvature`, `load_stl`

## Recommended First Session

```python
show_cases()
render_case("square_prism_front", mode="silhouette")
render_case("square_prism_front", mode="all")
```

For an easier-to-verify front view:

```python
case = load_case("square_prism_front")
ortho = orthographic_camera(
    position=(0, 0, 5),
    target=(0, 0, 0),
    orthographic_height=4.0,
    image_width=640,
    image_height=480,
)
result = extract_lines(case.build_mesh(), camera=ortho, include_silhouette=True, include_crease=False, include_border=False)
result.write_pdf("/tmp/square_prism_ortho_silhouette.pdf")
```

## Procedural Shapes

```python
from pyfreestyle import cylinder, describe_mesh, extract_lines

mesh = cylinder(segments=24, radius=1.0, height=2.5)
describe_mesh(mesh)
result = extract_lines(mesh, include_border=False, include_silhouette=True, include_crease=True)
result.feature_count, result.chain_count
result.write_pdf("/tmp/cylinder_lines.pdf")
```

## Real STL Input

```python
from pyfreestyle import load_stl, describe_mesh, extract_lines

mesh = load_stl("path/to/model.stl")
describe_mesh(mesh)
result = extract_lines(mesh, include_border=True, include_silhouette=True, include_crease=True)
result.write_pdf("/tmp/model_lines.pdf")
```

## First-Principles N-gons And Extrusions

```python
from pyfreestyle import extrude_polygon, regular_ngon

ngon = regular_ngon(7, radius=2.0)
beam = extrude_polygon(((-2.0, -0.5), (2.0, -0.5), (2.0, 0.5), (-2.0, 0.5)), height=1.5)
```

## Curvature Probing

```python
from pyfreestyle import estimate_principal_curvatures

curvatures = estimate_principal_curvatures(mesh)
curvatures[0]
```

The important limitation is that STL remains triangle-based. If you want true
n-gon reasoning, create the shape procedurally first and only triangulate later
if some downstream step requires it.
