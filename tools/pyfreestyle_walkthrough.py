"""Generate a walkthrough folder for one pyfreestyle verification case."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pyfreestyle import starter_kit


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pyfreestyle_walkthrough.py")
    parser.add_argument("case", nargs="?", default="square_prism_front")
    parser.add_argument("output_dir", nargs="?", default=None)
    parser.add_argument("--projection", default="orthographic", choices=("perspective", "orthographic"))
    parser.add_argument("--orthographic-height", type=float, default=4.0)
    parser.add_argument("--crease-angle", type=float, default=None)
    parser.add_argument("--list-cases", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    kit = starter_kit()

    if args.list_cases:
        for line in kit.summary_lines():
            print(line)
        return 0

    output_dir = (
        Path(args.output_dir)
        if args.output_dir is not None
        else ROOT / "output" / "pyfreestyle" / f"{args.case}_walk"
    )

    written = kit.walkthrough_case(
        args.case,
        output_dir,
        projection=args.projection,
        orthographic_height=args.orthographic_height,
        crease_angle_degrees=args.crease_angle,
    )

    print(written)
    for name in (
        "facet.pdf",
        "border.pdf",
        "silhouette.pdf",
        "silhouette_outer.pdf",
        "silhouette_interior.pdf",
        "crease.pdf",
        "all.pdf",
        "report.txt",
        "report.json",
    ):
        print(written / name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
