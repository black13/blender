"""Command-line entry points for the pyfreestyle starter kit."""

from __future__ import annotations

import argparse
from pathlib import Path

from .kit import starter_kit


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pyfreestyle-kit")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("list-cases", help="List the built-in verification cases")

    render_case = subparsers.add_parser("render-case", help="Render one verification case to PDF")
    render_case.add_argument("name")
    render_case.add_argument("output")
    render_case.add_argument("--mode", default="silhouette", choices=("border", "silhouette", "crease", "all"))

    render_pack = subparsers.add_parser("render-pack", help="Render the full verification pack to PDFs")
    render_pack.add_argument("output_dir")
    render_pack.add_argument("--mode", default="silhouette", choices=("border", "silhouette", "crease", "all"))

    summary = subparsers.add_parser("write-summary", help="Write the verification summary")
    summary.add_argument("output")

    walkthrough_case = subparsers.add_parser(
        "walkthrough-case",
        help="Write a full walkthrough directory with PDFs and reports for one verification case",
    )
    walkthrough_case.add_argument("name")
    walkthrough_case.add_argument("output_dir")
    walkthrough_case.add_argument("--projection", default="perspective", choices=("perspective", "orthographic"))
    walkthrough_case.add_argument("--orthographic-height", type=float, default=4.0)
    walkthrough_case.add_argument("--crease-angle", type=float, default=None)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    kit = starter_kit()

    if args.command == "list-cases":
        for line in kit.summary_lines():
            print(line)
        return 0

    if args.command == "render-case":
        path = kit.render_case_pdf(args.name, Path(args.output), mode=args.mode)
        print(path)
        return 0

    if args.command == "render-pack":
        written = kit.render_pack(Path(args.output_dir), mode=args.mode)
        for path in written:
            print(path)
        print(Path(args.output_dir) / "summary.txt")
        return 0

    if args.command == "write-summary":
        path = kit.write_summary(Path(args.output))
        print(path)
        return 0

    if args.command == "walkthrough-case":
        path = kit.walkthrough_case(
            args.name,
            Path(args.output_dir),
            projection=args.projection,
            orthographic_height=args.orthographic_height,
            crease_angle_degrees=args.crease_angle,
        )
        print(path)
        return 0

    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
