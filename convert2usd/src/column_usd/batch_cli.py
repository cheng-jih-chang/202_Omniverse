"""Command-line interface for batch BIM building to USDA conversion."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from .batch_converter import BatchConversionError, convert_building_batch


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Convert CadToBuilding column, beam, slab, and cut-wall JSON "
            "into component USDA files and one sublayer-composed main Stage."
        )
    )
    parser.add_argument(
        "--input-dir",
        required=True,
        type=Path,
        help="Directory containing per-floor CadToBuilding JSON inputs.",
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
        "--floor",
        required=True,
        type=str,
        help="Floor name used to derive input JSON filenames (for example 1F).",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="Directory for component USDA files and the main Stage.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace existing output files after successful validation.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        summary = convert_building_batch(
            input_dir=args.input_dir,
            floor_lines_path=args.floor_lines,
            floor_name=args.floor,
            output_dir=args.output_dir,
            overwrite=args.overwrite,
        )
    except BatchConversionError as exc:
        print(f"ERROR [{exc.stage}]: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print("Batch BIM to USDA conversion: PASS")
    print(f"Floor: {summary.floor_name}")
    print(f"Columns: {summary.column_count}")
    print(f"Beams: {summary.beam_count}")
    print(f"Slabs: {summary.slab_count}")
    print(f"Walls: {summary.wall_parent_count}")
    print(f"Wall segments: {summary.wall_segment_count}")
    print()
    print("Main Stage:")
    print(summary.main_output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
