# PyFreestyle

Pure-Python line extraction and stylization prototype inspired by Freestyle.

## What Is In This Repo

- `pyfreestyle/`
  Core package: mesh, camera, winged-edge, feature extraction, ViewMap, style, PDF/SVG output.
- `tests/`
  Regression suite for the active Python pipeline.
- `tools/`
  Debugging and walkthrough entry points.
- `examples/`
  Small runnable scene demos.
- `doc/`
  Short project-specific notes and workflows.

## Quick Start

From the repo root:

```bash
python3 -m pytest -q
python3 -m pyfreestyle.cli list-cases
python3 tools/pyfreestyle_walkthrough.py square_prism_front output/pyfreestyle/square_prism_walk --projection orthographic
```

## Scope

This repo now keeps only the active Python project. Historical Blender source
trees and build-system baggage were removed after the Python pipeline became
self-sufficient enough to study and extend on its own.
