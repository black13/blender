"""Preload helpers for interactive pyfreestyle work in IPython."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pyfreestyle import (
    cylinder,
    default_camera,
    describe_mesh,
    estimate_principal_curvatures,
    extract_lines,
    extrude_polygon,
    load_stl,
    orthographic_camera,
    radial_curvature,
    regular_ngon,
    regular_prism,
    starter_kit,
)

kit = starter_kit()
cases = kit.cases
case_map = {case.name: case for case in cases}


def show_cases() -> None:
    for line in kit.summary_lines():
        print(line)


def load_case(name: str):
    return case_map[name]


def render_case(name: str, *, mode: str = "silhouette", path: str | None = None) -> str:
    output_path = path or f"/tmp/{name}_{mode}.pdf"
    return str(kit.render_case_pdf(name, output_path, mode=mode))


def help_pyfreestyle() -> None:
    print("Preloaded names:")
    print("  kit, cases, case_map, show_cases, load_case, render_case")
    print("  regular_ngon, regular_prism, extrude_polygon, cylinder")
    print("  default_camera, orthographic_camera, describe_mesh, extract_lines")
    print("  estimate_principal_curvatures, radial_curvature, load_stl")
    print("")
    print("Suggested start:")
    print("  show_cases()")
    print("  case = load_case('square_prism_front')")
    print("  result = extract_lines(case.build_mesh(), camera=case.build_camera())")
    print("  render_case('square_prism_front', mode='silhouette')")
    print("  ortho = orthographic_camera(position=(0, 0, 5), target=(0, 0, 0), orthographic_height=4)")


if __name__ == "__main__":
    help_pyfreestyle()
