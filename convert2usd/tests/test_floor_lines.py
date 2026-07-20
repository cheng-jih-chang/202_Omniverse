"""Tests for floor-line XLSX loading and validation."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from openpyxl import Workbook

from column_usd.floor_lines import FloorLineError, load_floor_lines


class FloorLineTests(unittest.TestCase):
    def _write_workbook(
        self,
        folder: Path,
        rows: list[tuple[object, object]],
        *,
        worksheet_name: str = "FLOOR",
        headers: tuple[object, object] = ("Floor Line", "Height"),
    ) -> Path:
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = worksheet_name
        worksheet.append(list(headers))

        for row in rows:
            worksheet.append(list(row))

        path = folder / "floor-lines.xlsx"
        workbook.save(path)
        workbook.close()
        return path

    def test_loads_floor_lines_and_resolves_next_floor(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = self._write_workbook(
                Path(temporary),
                [
                    ("B1F", -350),
                    ("1F", 30),
                    ("2F", 390),
                    ("3F", 715),
                ],
            )

            table = load_floor_lines(source)

            self.assertEqual(table.elevation_cm("1F"), 30.0)
            self.assertEqual(table.next_floor("1f").name, "2F")
            self.assertEqual(table.storey_height_cm("1F"), 360.0)

            interval = table.interval("1F")
            self.assertEqual(interval.base.name, "1F")
            self.assertEqual(interval.top.name, "2F")
            self.assertEqual(interval.height_cm, 360.0)

    def test_ignores_columns_after_height(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            workbook = Workbook()
            worksheet = workbook.active
            worksheet.title = "FLOOR"
            worksheet.append(["Floor Line", "Height", "Ignored"])
            worksheet.append(["1F", 30, "metadata"])
            worksheet.append(["2F", 390, "metadata"])
            source = folder / "floor-lines.xlsx"
            workbook.save(source)
            workbook.close()

            table = load_floor_lines(source)

            self.assertEqual(table.storey_height_cm("1F"), 360.0)

    def test_missing_worksheet_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = self._write_workbook(
                Path(temporary),
                [("1F", 30), ("2F", 390)],
                worksheet_name="Levels",
            )

            with self.assertRaisesRegex(
                FloorLineError,
                "Worksheet 'FLOOR' was not found",
            ):
                load_floor_lines(source)

    def test_wrong_headers_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = self._write_workbook(
                Path(temporary),
                [("1F", 30), ("2F", 390)],
                headers=("Level", "Elevation"),
            )

            with self.assertRaisesRegex(
                FloorLineError,
                "Expected headers",
            ):
                load_floor_lines(source)

    def test_duplicate_floor_names_fail_case_insensitively(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = self._write_workbook(
                Path(temporary),
                [("1F", 30), ("1f", 390)],
            )

            with self.assertRaisesRegex(
                FloorLineError,
                "Duplicate floor name",
            ):
                load_floor_lines(source)

    def test_non_increasing_elevations_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = self._write_workbook(
                Path(temporary),
                [("1F", 390), ("2F", 390)],
            )

            with self.assertRaisesRegex(
                FloorLineError,
                "strictly increasing",
            ):
                load_floor_lines(source)

    def test_incomplete_row_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = self._write_workbook(
                Path(temporary),
                [("1F", 30), ("2F", None)],
            )

            with self.assertRaisesRegex(
                FloorLineError,
                "is blank for floor",
            ):
                load_floor_lines(source)

    def test_highest_floor_has_no_next_floor(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = self._write_workbook(
                Path(temporary),
                [("1F", 30), ("2F", 390)],
            )
            table = load_floor_lines(source)

            with self.assertRaisesRegex(
                FloorLineError,
                "has no next floor",
            ):
                table.next_floor("2F")


if __name__ == "__main__":
    unittest.main()
