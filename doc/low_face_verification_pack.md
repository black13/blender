# Low-Face Verification Pack

This is the recommended starting point before STL imports, scan data, or
curvature-heavy experiments.

These shapes are chosen because their expected answers can be checked by eye.

## Why These First

- every vertex and edge is easy to enumerate
- the expected border count is obvious
- the expected silhouette count is obvious from a front view
- the expected crease count follows directly from the prism topology

## Cases

All prism cases assume a camera looking straight down the extrusion axis from
positive `z`.

| name | constructor | expectation |
| --- | --- | --- |
| `triangle_face` | `regular_ngon(3)` | 3 border edges, 0 silhouettes, 0 creases |
| `square_face` | `regular_ngon(4)` | 4 border edges, 0 silhouettes, 0 creases |
| `hex_face` | `regular_ngon(6)` | 6 border edges, 0 silhouettes, 0 creases |
| `square_prism_front` | `regular_prism(4)` | 0 border edges, 4 silhouettes, 12 creases |
| `hex_prism_front` | `regular_prism(6)` | 0 border edges, 6 silhouettes, 18 creases |
| `octagon_prism_front` | `regular_prism(8)` | 0 border edges, 8 silhouettes, 24 creases |

## IPython

```python
show_cases()
case = load_case("hex_prism_front")
case.measure()
```

If those counts ever drift, the core edge logic has changed and should be
understood before moving on to harder meshes.
