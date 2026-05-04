# PyFreestyle Kit

This repo now contains a small starter kit around the pure-Python line
extraction prototype.

The kit is meant to give one stable place to start:

- a fixed low-face verification corpus
- one IPython entry point
- one small command-line entry point
- one PDF-based output path
- one walkthrough mode for step-by-step inspection

## What The Kit Includes

- `pyfreestyle/kit.py`
  High-level access to the built-in verification pack.
- `pyfreestyle/cli.py`
  Command-line interface for listing cases and writing PDFs.
- `tools/pyfreestyle_ipython.py`
  IPython preload script for interactive work.
- `doc/low_face_verification_pack.md`
  The intentionally simple geometry corpus.
- `doc/walkthrough_workflow.md`
  The non-IPython inspection workflow.

## IPython

From the repo root:

```bash
ipython -i tools/pyfreestyle_ipython.py
```

Suggested first commands:

```python
show_cases()
render_case("square_prism_front", mode="silhouette")
render_case("square_prism_front", mode="all")
```

## Command Line

Without installing anything:

```bash
python3 -m pyfreestyle.cli list-cases
python3 -m pyfreestyle.cli render-case square_prism_front /tmp/square_prism.pdf --mode silhouette
python3 -m pyfreestyle.cli render-pack /tmp/pyfreestyle-pack --mode silhouette
```

If the package is installed, the same interface is available as:

```bash
pyfreestyle-kit list-cases
```

## Walkthrough Mode

To inspect one case without IPython:

```bash
python3 tools/pyfreestyle_walkthrough.py square_prism_front /tmp/square_prism_walk --projection orthographic
```

That writes:

- `facet.pdf`
- `border.pdf`
- `silhouette.pdf`
- `crease.pdf`
- `all.pdf`
- `report.txt`
- `report.json`

## Modes

- `border`
  Only border edges.
- `silhouette`
  Only silhouette edges.
- `crease`
  Only crease edges.
- `all`
  Border, silhouette, and crease together.

For the low-face verification shapes, `silhouette` is usually the clearest
starting point and `all` is useful once you want to inspect how the categories
overlap.
