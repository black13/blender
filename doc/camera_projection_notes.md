# Camera And Projection Notes

This prototype now supports two actual projection models:

- `perspective`
- `orthographic`

## Current Camera Model

The camera is defined by:

- `position`
- `target`
- `up`
- `image_width`
- `image_height`
- `projection`

For perspective cameras it also uses:

- `fov_y_degrees`

For orthographic cameras it also uses:

- `orthographic_height`

The local camera frame is built from:

- `forward = normalize(target - position)`
- `right = normalize(cross(forward, up))`
- `true_up = normalize(cross(right, forward))`

## Perspective

Perspective is the current pinhole model.

For a 3D point:

1. move it into the camera frame
2. measure `(x, y, z)` against `right`, `true_up`, and `forward`
3. divide `x` and `y` by `z`
4. scale by field of view and aspect ratio

This gives foreshortening:

- farther geometry appears smaller
- front and back faces of a prism do not project to the same size

This is best when you want:

- camera-like images
- visible separation between front and back geometry
- easier inspection of overlapping crease structures

## Orthographic

Orthographic uses parallel rays.

For a 3D point:

1. move it into the camera frame
2. measure `(x, y, z)` against `right`, `true_up`, and `forward`
3. ignore `z` for scaling
4. map `x` and `y` directly through the chosen orthographic view height

This gives no foreshortening:

- a near square and far square stay the same projected size
- a front view is often much easier to verify by eye

This is best when you want:

- technical verification
- line-debugging
- blueprint-like views
- intrinsically easy test cases

## Isometric, Dimetric, Trimetric

These are not separate projection formulas here.

They are special cases of **orthographic projection** with different camera
orientations.

So if you want an isometric-looking view, use:

- `projection="orthographic"`
- a rotated camera position and target

## What Is Not Implemented Yet

- oblique projection
- cabinet or cavalier projection
- custom 4x4 projection matrices
- near/far clipping planes
- hidden-line removal

## IPython Examples

```python
from pyfreestyle import default_camera, orthographic_camera
```

Perspective front camera:

```python
cam = default_camera(position=(0, 0, 5), target=(0, 0, 0))
```

Orthographic front camera:

```python
cam = orthographic_camera(
    position=(0, 0, 5),
    target=(0, 0, 0),
    orthographic_height=4.0,
    image_width=640,
    image_height=480,
)
```

For low-face verification, orthographic is usually the cleanest place to start.
