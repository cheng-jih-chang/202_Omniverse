"""Command-line interface for wall cutting against beams and slabs."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from .converter import ConversionError
from .wall_cut_converter import convert_cut_walls


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Cut CadToBuilding walls against overlapping beam and slab "
            "footprints, writing segmented wall USDA."
        )
    )
    parser.add_argument(
        "--walls",
        required=True,
        type=Path,
        help="Input CadToBuilding wall JSON file.",
    )
    parser.add_argument(
        "--beams",
        required=True,
        type=Path,
        help="Input CadToBuilding beam JSON file.",
    )
    parser.add_argument(
        "--slabs",
        required=True,
        type=Path,
        help="Input CadToBuilding slab JSON file.",
    )
    parser.add_argument(
        "--floor-lines",
        required=True,
        type=Path,
        help=(
            "Floor-line XLSX workbook with absolute elevations "
            "(worksheet FLOOR, columns Floor Line / Height)."
        ),
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Output .usda file.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace an existing output file.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        summary = convert_cut_walls(
            walls_path=args.walls,
            beams_path=args.beams,
            slabs_path=args.slabs,
            floor_lines_path=args.floor_lines,
            output_path=args.output,
            overwrite=args.overwrite,
        )
    except (ConversionError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print("Wall cutting conversion: PASS")
    print(f"Walls input: {summary.walls_path}")
    print(f"Beams input: {summary.beams_path}")
    print(f"Slabs input: {summary.slabs_path}")
    print(f"Output: {summary.output_path}")
    print(f"Floor: {summary.floor_name}")
    print(f"Walls: {summary.wall_count}")
    print(f"Wall segments: {summary.segment_count}")
    print(f"Walls cut by slabs: {summary.walls_cut_by_slabs}")
    print(f"Walls cut by beams: {summary.walls_cut_by_beams}")
    print(f"Uncut walls: {summary.uncut_walls}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
