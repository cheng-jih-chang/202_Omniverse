"""Tests for the Phase 2 column JSON to USDA converter."""

from __future__ import annotations

import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from openpyxl import Workbook
from pxr import Usd, UsdGeom

from column_usd.cli import build_parser, main
from column_usd.converter import ConversionError, convert_columns


def _sample_document() -> dict:
    return {
        "schemaVersion": "1.0",
        "unit": "cm",
        "floor": {
            "name": "1F",
        },
        "elements": [
            {
                "type": "Column",
                "id": "COLUMN-0001",
                "name": "C26",
                "sourceHandle": "544AD",
                "sourceLayer": "COLUMN4",
                "geometry": {
                    "centerX": 2385,
                    "centerY": 0,
                    "width": 120,
                    "depth": 100,
                    "rotationDegree": 0,
                    "height": 0,
                },
                "revit": {
                    "category": "StructuralColumn",
                    "baseLevel": "1F",
                    "topLevel": "",
                    "baseOffset": 0,
                    "topOffset": 0,
                    "comments": "C26(120x100)",
                },
                "metadata": {
                    "entityType": "Polyline2d",
                },
            },
            {
                "type": "Column",
                "id": "2nd column",
                "name": "C99",
                "sourceHandle": "TEST02",
                "sourceLayer": "COLUMN4",
                "geometry": {
                    "centerX": -50,
                    "centerY": -350,
                    "width": 80,
                    "depth": 80,
                    "rotationDegree": 15,
                    "height": 400,
                },
                "revit": {
                    "category": "StructuralColumn",
                    "baseLevel": "1F",
                    "topLevel": "",
                    "baseOffset": 20,
                    "topOffset": 0,
                    "comments": "C99(80x80)",
                },
                "metadata": {
                    "entityType": "Polyline",
                },
            },
        ],
    }


class ConverterTests(unittest.TestCase):
    def _write_json(self, folder: Path, document: dict) -> Path:
        path = folder / "columns.json"
        path.write_text(
            json.dumps(document, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return path

    def _write_floor_lines(
        self,
        folder: Path,
        rows: list[tuple[object, object]] | None = None,
    ) -> Path:
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = "FLOOR"
        worksheet.append(["Floor Line", "Height"])
        for row in rows or [("1F", 30), ("2F", 390)]:
            worksheet.append(list(row))
        path = folder / "floor-lines.xlsx"
        workbook.save(path)
        workbook.close()
        return path

    def _assert_vector_almost_equal(
        self,
        actual,
        expected: tuple[float, float, float],
    ) -> None:
        self.assertEqual(len(actual), len(expected))
        for actual_value, expected_value in zip(actual, expected):
            self.assertAlmostEqual(
                float(actual_value),
                expected_value,
                places=6,
            )

    def _translation(self, prim) -> tuple[float, float, float]:
        ops = UsdGeom.Xformable(prim).GetOrderedXformOps()
        translation = next(
            operation.Get()
            for operation in ops
            if operation.GetOpName() == "xformOp:translate"
        )
        return tuple(float(value) for value in translation)

    def _scale(self, prim) -> tuple[float, float, float]:
        ops = UsdGeom.Xformable(prim).GetOrderedXformOps()
        scale = next(
            operation.Get()
            for operation in ops
            if operation.GetOpName() == "xformOp:scale"
        )
        return tuple(float(value) for value in scale)

    def test_zero_height_uses_next_floor_absolute_elevations(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"] = [document["elements"][0]]
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "columns.usda"

            summary = convert_columns(
                source,
                output,
                floor_lines_path=floors,
            )

            self.assertEqual(summary.column_count, 1)
            self.assertEqual(
                summary.height_source_counts,
                {"nextFloor": 1},
            )

            stage = Usd.Stage.Open(str(output))
            self.assertIsNotNone(stage)
            self.assertAlmostEqual(
                UsdGeom.GetStageMetersPerUnit(stage),
                1.0,
            )
            self.assertEqual(
                UsdGeom.GetStageUpAxis(stage),
                UsdGeom.Tokens.z,
            )

            first = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Columns/COLUMN_0001"
            )
            self.assertTrue(first.IsValid())
            self.assertEqual(
                first.GetAttribute(
                    "userProperties:heightSource"
                ).Get(),
                "nextFloor",
            )
            self.assertAlmostEqual(
                first.GetAttribute(
                    "userProperties:bottomZCm"
                ).Get(),
                30.0,
            )
            self.assertAlmostEqual(
                first.GetAttribute(
                    "userProperties:topZCm"
                ).Get(),
                390.0,
            )
            self.assertAlmostEqual(
                first.GetAttribute(
                    "userProperties:effectiveHeightCm"
                ).Get(),
                360.0,
            )
            self._assert_vector_almost_equal(
                self._translation(first),
                (23.85, 0.0, 2.1),
            )

            first_geometry = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Columns/"
                "COLUMN_0001/Geometry"
            )
            self._assert_vector_almost_equal(
                self._scale(first_geometry),
                (1.2, 1.0, 3.6),
            )

    def test_geometry_height_with_base_offset(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"] = [document["elements"][1]]
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "columns.usda"

            summary = convert_columns(
                source,
                output,
                floor_lines_path=floors,
            )

            self.assertEqual(
                summary.height_source_counts,
                {"geometryHeight": 1},
            )

            stage = Usd.Stage.Open(str(output))
            second = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Columns/"
                "Column_2nd_column"
            )
            self.assertTrue(second.IsValid())
            self.assertEqual(
                second.GetAttribute(
                    "userProperties:heightSource"
                ).Get(),
                "geometryHeight",
            )
            self.assertAlmostEqual(
                second.GetAttribute(
                    "userProperties:bottomZCm"
                ).Get(),
                50.0,
            )
            self.assertAlmostEqual(
                second.GetAttribute(
                    "userProperties:topZCm"
                ).Get(),
                450.0,
            )
            self._assert_vector_almost_equal(
                self._translation(second),
                (-0.5, -3.5, 2.5),
            )
            self._assert_vector_almost_equal(
                self._scale(
                    stage.GetPrimAtPath(
                        "/Building/Levels/Level_1F/Columns/"
                        "Column_2nd_column/Geometry"
                    )
                ),
                (0.8, 0.8, 4.0),
            )

    def test_top_level_takes_priority_over_geometry_height(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            column = document["elements"][0]
            column["geometry"]["height"] = 999
            column["revit"]["topLevel"] = "2F"
            column["revit"]["topOffset"] = 10
            document["elements"] = [column]
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "columns.usda"

            convert_columns(
                source,
                output,
                floor_lines_path=floors,
            )

            stage = Usd.Stage.Open(str(output))
            first = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Columns/COLUMN_0001"
            )
            self.assertEqual(
                first.GetAttribute(
                    "userProperties:heightSource"
                ).Get(),
                "topLevel",
            )
            self.assertAlmostEqual(
                first.GetAttribute(
                    "userProperties:topZCm"
                ).Get(),
                400.0,
            )
            self.assertAlmostEqual(
                first.GetAttribute(
                    "userProperties:effectiveHeightCm"
                ).Get(),
                370.0,
            )

    def test_base_and_top_offsets_apply_with_top_level(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            column = document["elements"][0]
            column["revit"]["baseOffset"] = 15
            column["revit"]["topLevel"] = "2F"
            column["revit"]["topOffset"] = -5
            document["elements"] = [column]
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "columns.usda"

            convert_columns(
                source,
                output,
                floor_lines_path=floors,
            )

            stage = Usd.Stage.Open(str(output))
            first = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Columns/COLUMN_0001"
            )
            self.assertAlmostEqual(
                first.GetAttribute(
                    "userProperties:baseOffsetCm"
                ).Get(),
                15.0,
            )
            self.assertAlmostEqual(
                first.GetAttribute(
                    "userProperties:topOffsetCm"
                ).Get(),
                -5.0,
            )
            self.assertAlmostEqual(
                first.GetAttribute(
                    "userProperties:bottomZCm"
                ).Get(),
                45.0,
            )
            self.assertAlmostEqual(
                first.GetAttribute(
                    "userProperties:topZCm"
                ).Get(),
                385.0,
            )
            self._assert_vector_almost_equal(
                self._translation(first),
                (23.85, 0.0, 2.15),
            )

    def test_missing_base_level_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"][0]["revit"]["baseLevel"] = "RF"
            document["elements"] = [document["elements"][0]]
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "columns.usda"

            with self.assertRaisesRegex(
                ConversionError,
                "RF",
            ):
                convert_columns(
                    source,
                    output,
                    floor_lines_path=floors,
                )

            self.assertFalse(output.exists())

    def test_missing_top_level_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"][0]["revit"]["topLevel"] = "RF"
            document["elements"] = [document["elements"][0]]
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "columns.usda"

            with self.assertRaisesRegex(
                ConversionError,
                "RF",
            ):
                convert_columns(
                    source,
                    output,
                    floor_lines_path=floors,
                )

            self.assertFalse(output.exists())

    def test_highest_floor_zero_height_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            column = document["elements"][0]
            column["revit"]["baseLevel"] = "2F"
            column["geometry"]["height"] = 0
            document["elements"] = [column]
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "columns.usda"

            with self.assertRaisesRegex(
                ConversionError,
                "no next floor",
            ):
                convert_columns(
                    source,
                    output,
                    floor_lines_path=floors,
                )

            self.assertFalse(output.exists())

    def test_top_not_above_bottom_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            column = document["elements"][0]
            column["revit"]["topLevel"] = "2F"
            column["revit"]["baseOffset"] = 400
            document["elements"] = [column]
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "columns.usda"

            with self.assertRaisesRegex(
                ConversionError,
                "must be greater than bottom",
            ):
                convert_columns(
                    source,
                    output,
                    floor_lines_path=floors,
                )

            self.assertFalse(
                output.exists(),
                "Failed conversion must not leave a partial USDA file.",
            )

    def test_non_cm_input_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["unit"] = "mm"
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)

            with self.assertRaisesRegex(
                ConversionError,
                "only accepts 'cm'",
            ):
                convert_columns(
                    source,
                    folder / "columns.usda",
                    floor_lines_path=floors,
                )

    def test_duplicate_sanitized_prim_paths_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            duplicate = dict(document["elements"][0])
            duplicate["id"] = "COLUMN_0001"
            duplicate["geometry"] = dict(
                document["elements"][0]["geometry"]
            )
            duplicate["revit"] = dict(
                document["elements"][0]["revit"]
            )
            duplicate["metadata"] = dict(
                document["elements"][0]["metadata"]
            )
            document["elements"].append(duplicate)

            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)

            with self.assertRaisesRegex(
                ConversionError,
                "same USD Prim path",
            ):
                convert_columns(
                    source,
                    folder / "columns.usda",
                    floor_lines_path=floors,
                )

    def test_cli_help_includes_floor_lines(self) -> None:
        parser = build_parser()
        help_text = parser.format_help()
        self.assertIn("--floor-lines", help_text)
        self.assertNotIn("--default-height-cm", help_text)

    def test_cli_requires_floor_lines(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(folder, _sample_document())
            output = folder / "columns.usda"

            with patch("sys.stderr", new_callable=io.StringIO):
                with self.assertRaises(SystemExit) as raised:
                    main(
                        [
                            "--input",
                            str(source),
                            "--output",
                            str(output),
                        ]
                    )

            self.assertEqual(raised.exception.code, 2)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
