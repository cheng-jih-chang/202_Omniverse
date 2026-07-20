"""Command-line interface for the slab JSON to USDA converter."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from .converter import ConversionError
from .slab_converter import convert_slabs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Convert CadToBuilding slab JSON into a Z-up, metre-based "
            "OpenUSD USDA stage of solid meshes."
        )
    )
    parser.add_argument(
        "--input",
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
        summary = convert_slabs(
            input_path=args.input,
            output_path=args.output,
            floor_lines_path=args.floor_lines,
            overwrite=args.overwrite,
        )
    except (ConversionError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print("Slab JSON to USDA conversion: PASS")
    print(f"Input: {summary.input_path}")
    print(f"Output: {summary.output_path}")
    print(f"Floor: {summary.floor_name}")
    print(f"Slabs: {summary.slab_count}")
    print(f"Skipped non-slab elements: {summary.skipped_element_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
