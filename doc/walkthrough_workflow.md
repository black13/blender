# Walkthrough Workflow

This is the non-IPython path for understanding the prototype.

The goal is to produce a small directory for one case that contains:

- `facet.pdf`
- `border.pdf`
- `silhouette.pdf`
- `silhouette_outer.pdf`
- `silhouette_interior.pdf`
- `crease.pdf`
- `all.pdf`
- `report.txt`
- `report.json`

## Why This Exists

This makes the pipeline inspectable step by step:

1. look at the raw mesh edges
2. look at the face normals and front/back state
3. look at which edges become silhouettes
4. look at which edges become creases
5. compare the PDFs with the report

## Recommended First Command

From the repo root:

```bash
python3 tools/pyfreestyle_walkthrough.py square_prism_front output/pyfreestyle/square_prism_walk --projection orthographic
```

That gives an easy-to-verify front view with no perspective foreshortening.

The walkthrough script writes into the repo-local `output/pyfreestyle/`
directory by default, so you can keep generated inspection artifacts together
without using `/tmp`.

If you want to see the available built-in cases first:

```bash
python3 tools/pyfreestyle_walkthrough.py --list-cases
```

## What To Open First

1. `facet.pdf`
   This shows every mesh edge.
2. `silhouette.pdf`
   This shows only orientation-based silhouette edges.
3. `silhouette_outer.pdf`
   This shows silhouette loops that are not contained by another loop.
4. `silhouette_interior.pdf`
   This shows silhouette loops that lie inside another closed loop.
5. `crease.pdf`
   This shows only sharp edges.
6. `all.pdf`
   This shows the combined feature set.
7. `report.txt`
   This explains what the code decided and why.

## What To Report Back

When you inspect a case, send back:

- which output file you opened
- what line or shape surprised you
- which face index or edge key looks wrong
- whether the issue seems geometric, classificatory, or projective

The important handles are in `report.txt`:

- face indices like `f0`, `f1`
- edge keys like `e(0, 4)`
- mode names like `facet`, `silhouette`, `crease`

## Next Cases After `square_prism_front`

- `hex_prism_front`
- `octagon_prism_front`
- `hollow_square_prism_front`
- `square_face`
- `hex_face`

The prism cases are better for silhouette/crease understanding.
The single-face cases are better for border understanding.
The hollow prism is the first case where an interior silhouette loop should
appear inside the projected bounds of the object.
