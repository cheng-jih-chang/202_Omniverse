"""Command-line interface for the column JSON to USDA converter."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import warnings

from .converter import ConversionError, convert_columns


def _positive_float(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"{value!r} is not a number."
        ) from exc

    if number <= 0:
        raise argparse.ArgumentTypeError(
            "Value must be greater than 0."
        )
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Convert CadToBuilding column JSON into a Z-up, metre-based "
            "OpenUSD USDA stage."
        )
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Input CadToBuilding column JSON file.",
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
        "--default-height-cm",
        type=_positive_float,
        default=None,
        help=argparse.SUPPRESS,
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

    if args.default_height_cm is not None:
        warnings.warn(
            "--default-height-cm is deprecated and ignored. "
            "Column heights are resolved from --floor-lines.",
            DeprecationWarning,
            stacklevel=1,
        )

    try:
        summary = convert_columns(
            input_path=args.input,
            output_path=args.output,
            floor_lines_path=args.floor_lines,
            overwrite=args.overwrite,
        )
    except (ConversionError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print("Column JSON to USDA conversion: PASS")
    print(f"Input: {summary.input_path}")
    print(f"Output: {summary.output_path}")
    print(f"Floor: {summary.floor_name}")
    print(f"Columns: {summary.column_count}")
    print(f"Skipped non-column elements: {summary.skipped_element_count}")
    for source, count in sorted(summary.height_source_counts.items()):
        print(f"Columns using {source}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
