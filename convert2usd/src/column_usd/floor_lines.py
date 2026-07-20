"""Read and validate floor-line elevations from the project XLSX workbook."""

from __future__ import annotations

from dataclasses import dataclass
import math
from numbers import Real
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from .models import FloorElevation, FloorInterval


DEFAULT_WORKSHEET_NAME = "FLOOR"
EXPECTED_HEADERS = ("floor line", "height")


class FloorLineError(ValueError):
    """Raised when the floor-line workbook cannot be used safely."""


def _is_blank(value: Any) -> bool:
    return value is None or (
        isinstance(value, str) and not value.strip()
    )


def _normalise_header(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.split()).casefold()


def _normalise_floor_name(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FloorLineError(f"{label} must be a non-empty string.")
    return value.strip()


def _height_cm(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise FloorLineError(f"{label} must be a number.")

    number = float(value)
    if not math.isfinite(number):
        raise FloorLineError(f"{label} must be finite.")
    return number


@dataclass(frozen=True)
class FloorLineTable:
    """Validated floor lines in their worksheet order."""

    source_path: Path
    worksheet_name: str
    floors: tuple[FloorElevation, ...]

    def __post_init__(self) -> None:
        if not self.floors:
            raise FloorLineError("The floor-line table contains no floors.")

    def floor(self, name: str) -> FloorElevation:
        key = _normalise_floor_name(name, "floor name").casefold()

        for floor in self.floors:
            if floor.name.casefold() == key:
                return floor

        raise FloorLineError(
            f"Floor {name!r} was not found in "
            f"{self.source_path}::{self.worksheet_name}."
        )

    def elevation_cm(self, name: str) -> float:
        return self.floor(name).elevation_cm

    def next_floor(self, name: str) -> FloorElevation:
        current = self.floor(name)

        for index, floor in enumerate(self.floors):
            if floor is current:
                if index + 1 >= len(self.floors):
                    raise FloorLineError(
                        f"Floor {current.name!r} has no next floor in "
                        f"{self.source_path}::{self.worksheet_name}."
                    )
                return self.floors[index + 1]

        raise AssertionError("Validated floor unexpectedly disappeared.")

    def interval(self, name: str) -> FloorInterval:
        return FloorInterval(
            base=self.floor(name),
            top=self.next_floor(name),
        )

    def storey_height_cm(self, name: str) -> float:
        return self.interval(name).height_cm


def load_floor_lines(
    workbook_path: str | Path,
    *,
    worksheet_name: str = DEFAULT_WORKSHEET_NAME,
) -> FloorLineTable:
    """Load floor names and elevations from columns A and B of an XLSX file."""

    source_path = Path(workbook_path).expanduser().resolve()
    if not source_path.is_file():
        raise FloorLineError(
            f"Floor-line workbook does not exist: {source_path}"
        )

    worksheet_name = _normalise_floor_name(
        worksheet_name,
        "worksheet name",
    )

    try:
        workbook = load_workbook(
            filename=source_path,
            read_only=True,
            data_only=True,
        )
    except (BadZipFile, InvalidFileException, OSError, ValueError) as exc:
        raise FloorLineError(
            f"Unable to read floor-line workbook {source_path}: {exc}"
        ) from exc

    try:
        if worksheet_name not in workbook.sheetnames:
            raise FloorLineError(
                f"Worksheet {worksheet_name!r} was not found in "
                f"{source_path}."
            )

        worksheet = workbook[worksheet_name]
        header_row = next(
            worksheet.iter_rows(
                min_row=1,
                max_row=1,
                min_col=1,
                max_col=2,
                values_only=True,
            ),
            (None, None),
        )
        actual_headers = tuple(
            _normalise_header(value) for value in header_row
        )
        if actual_headers != EXPECTED_HEADERS:
            raise FloorLineError(
                "Expected headers 'Floor Line' and 'Height' in "
                f"{worksheet_name}!A1:B1; found {header_row!r}."
            )

        floors: list[FloorElevation] = []
        seen_names: dict[str, int] = {}
        previous: FloorElevation | None = None

        for row_number, (raw_name, raw_height) in enumerate(
            worksheet.iter_rows(
                min_row=2,
                min_col=1,
                max_col=2,
                values_only=True,
            ),
            start=2,
        ):
            if _is_blank(raw_name) and _is_blank(raw_height):
                continue
            if _is_blank(raw_name):
                raise FloorLineError(
                    f"{worksheet_name}!A{row_number} is blank while "
                    f"B{row_number} contains a height."
                )
            if _is_blank(raw_height):
                raise FloorLineError(
                    f"{worksheet_name}!B{row_number} is blank for floor "
                    f"{raw_name!r}."
                )

            name = _normalise_floor_name(
                raw_name,
                f"{worksheet_name}!A{row_number}",
            )
            key = name.casefold()
            if key in seen_names:
                raise FloorLineError(
                    f"Duplicate floor name {name!r} at "
                    f"{worksheet_name}!A{row_number}; first seen at "
                    f"row {seen_names[key]}."
                )

            elevation_cm = _height_cm(
                raw_height,
                f"{worksheet_name}!B{row_number}",
            )
            floor = FloorElevation(
                name=name,
                elevation_cm=elevation_cm,
                source_row=row_number,
            )

            if (
                previous is not None
                and floor.elevation_cm <= previous.elevation_cm
            ):
                raise FloorLineError(
                    "Floor elevations must be strictly increasing in "
                    "worksheet order: "
                    f"{previous.name}={previous.elevation_cm:g} cm at "
                    f"row {previous.source_row}, then "
                    f"{floor.name}={floor.elevation_cm:g} cm at "
                    f"row {floor.source_row}."
                )

            seen_names[key] = row_number
            floors.append(floor)
            previous = floor

        return FloorLineTable(
            source_path=source_path,
            worksheet_name=worksheet_name,
            floors=tuple(floors),
        )
    finally:
        workbook.close()
