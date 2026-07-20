"""Tests for the Phase 5 wall JSON to USDA converter."""

from __future__ import annotations

import json
import math
from pathlib import Path
import tempfile
import unittest

from openpyxl import Workbook
from pxr import Usd, UsdGeom

from column_usd.converter import ConversionError
from column_usd.wall_cli import build_parser
from column_usd.wall_converter import convert_walls


def _sample_document() -> dict:
    return {
        "schemaVersion": "1.0",
        "unit": "cm",
        "floor": {
            "name": "1F",
        },
        "elements": [
            {
                "type": "Wall",
                "id": "WALL-H",
                "name": "W1",
                "sourceHandle": "H1",
                "sourceLayer": "WALL",
                "geometry": {
                    "startX": 0,
                    "startY": 100,
                    "endX": 400,
                    "endY": 100,
                    "thickness": 20,
                    "height": 0,
                    "rotationDegree": 180,
                },
                "revit": {
                    "category": "Wall",
                    "baseLevel": "1F",
                    "baseOffset": 0,
                    "topLevel": "",
                    "topOffset": 0,
                },
                "metadata": {
                    "entityType": "LinePair",
                },
            }
        ],
    }


class WallConverterTests(unittest.TestCase):
    def _write_json(self, folder: Path, document: dict) -> Path:
        path = folder / "walls.json"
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

    def _rotation_z(self, prim) -> float:
        ops = UsdGeom.Xformable(prim).GetOrderedXformOps()
        rotation = next(
            operation.Get()
            for operation in ops
            if operation.GetOpName() == "xformOp:rotateZ"
        )
        return float(rotation)

    def _scale(self, prim) -> tuple[float, float, float]:
        ops = UsdGeom.Xformable(prim).GetOrderedXformOps()
        scale = next(
            operation.Get()
            for operation in ops
            if operation.GetOpName() == "xformOp:scale"
        )
        return tuple(float(value) for value in scale)

    def test_horizontal_wall_length_midpoint_and_zero_rotation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(folder, _sample_document())
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            summary = convert_walls(
                source,
                output,
                floor_lines_path=floors,
            )
            self.assertEqual(summary.wall_count, 1)

            stage = Usd.Stage.Open(str(output))
            wall = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Walls/WALL_H"
            )
            self.assertTrue(wall.IsValid())
            self.assertAlmostEqual(
                wall.GetAttribute("userProperties:lengthCm").Get(),
                400.0,
            )
            self.assertAlmostEqual(self._rotation_z(wall), 0.0, places=6)
            self._assert_vector_almost_equal(
                self._translation(wall),
                (2.0, 1.0, 2.1),
            )
            self._assert_vector_almost_equal(
                self._scale(
                    stage.GetPrimAtPath(
                        "/Building/Levels/Level_1F/Walls/WALL_H/Geometry"
                    )
                ),
                (4.0, 0.2, 3.6),
            )

    def test_json_rotation_is_metadata_only_not_applied(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(folder, _sample_document())
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            convert_walls(source, output, floor_lines_path=floors)

            stage = Usd.Stage.Open(str(output))
            wall = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Walls/WALL_H"
            )
            self.assertAlmostEqual(
                wall.GetAttribute(
                    "userProperties:sourceRotationDegree"
                ).Get(),
                180.0,
            )
            self.assertAlmostEqual(
                wall.GetAttribute(
                    "userProperties:derivedRotationDegree"
                ).Get(),
                0.0,
            )
            self.assertAlmostEqual(self._rotation_z(wall), 0.0, places=6)

    def test_vertical_wall_uses_atan2_ninety_degrees(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            wall = document["elements"][0]
            wall["id"] = "WALL-V"
            wall["geometry"] = {
                "startX": 100,
                "startY": 0,
                "endX": 100,
                "endY": 500,
                "thickness": 15,
                "height": 0,
                "rotationDegree": 0,
            }
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            convert_walls(source, output, floor_lines_path=floors)

            stage = Usd.Stage.Open(str(output))
            prim = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Walls/WALL_V"
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:lengthCm").Get(),
                500.0,
            )
            self.assertAlmostEqual(self._rotation_z(prim), 90.0, places=6)

    def test_vertical_wall_negative_ninety_when_reversed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            wall = document["elements"][0]
            wall["id"] = "WALL-VN"
            wall["geometry"] = {
                "startX": 100,
                "startY": 500,
                "endX": 100,
                "endY": 0,
                "thickness": 15,
                "height": 0,
                "rotationDegree": 90,
            }
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            convert_walls(source, output, floor_lines_path=floors)

            stage = Usd.Stage.Open(str(output))
            prim = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Walls/WALL_VN"
            )
            self.assertAlmostEqual(self._rotation_z(prim), -90.0, places=6)

    def test_diagonal_wall_uses_atan2_not_json_rotation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            wall = document["elements"][0]
            wall["id"] = "WALL-D"
            wall["geometry"] = {
                "startX": 0,
                "startY": 0,
                "endX": 300,
                "endY": 400,
                "thickness": 30,
                "height": 0,
                "rotationDegree": 999,
            }
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            convert_walls(source, output, floor_lines_path=floors)

            expected = math.degrees(math.atan2(400, 300))
            stage = Usd.Stage.Open(str(output))
            prim = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Walls/WALL_D"
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:lengthCm").Get(),
                500.0,
            )
            derived = prim.GetAttribute(
                "userProperties:derivedRotationDegree"
            ).Get()
            self.assertAlmostEqual(derived, expected, places=6)
            self.assertAlmostEqual(
                self._rotation_z(prim),
                expected,
                places=5,
            )
            self.assertNotAlmostEqual(derived, 999.0, places=6)

    def test_next_floor_zero_height_wall(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(folder, _sample_document())
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            summary = convert_walls(
                source,
                output,
                floor_lines_path=floors,
            )
            self.assertEqual(
                summary.height_source_counts,
                {"nextFloor": 1},
            )

            stage = Usd.Stage.Open(str(output))
            prim = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Walls/WALL_H"
            )
            self.assertEqual(
                prim.GetAttribute("userProperties:heightSource").Get(),
                "nextFloor",
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:bottomZCm").Get(),
                30.0,
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:topZCm").Get(),
                390.0,
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:effectiveHeightCm").Get(),
                360.0,
            )
            self.assertAlmostEqual(self._translation(prim)[2], 2.1)
            self._assert_vector_almost_equal(
                self._scale(
                    stage.GetPrimAtPath(
                        "/Building/Levels/Level_1F/Walls/WALL_H/Geometry"
                    )
                ),
                (4.0, 0.2, 3.6),
            )

    def test_geometry_height_path_ignores_top_offset(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            wall = document["elements"][0]
            wall["geometry"]["height"] = 250
            wall["revit"]["topOffset"] = 50
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            convert_walls(source, output, floor_lines_path=floors)

            stage = Usd.Stage.Open(str(output))
            prim = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Walls/WALL_H"
            )
            self.assertEqual(
                prim.GetAttribute("userProperties:heightSource").Get(),
                "geometryHeight",
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:bottomZCm").Get(),
                30.0,
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:topZCm").Get(),
                280.0,
            )
            self.assertAlmostEqual(self._translation(prim)[2], 1.55)

    def test_top_level_takes_priority_over_geometry_height(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            wall = document["elements"][0]
            wall["geometry"]["height"] = 999
            wall["revit"]["topLevel"] = "2F"
            wall["revit"]["topOffset"] = 10
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            convert_walls(source, output, floor_lines_path=floors)

            stage = Usd.Stage.Open(str(output))
            prim = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Walls/WALL_H"
            )
            self.assertEqual(
                prim.GetAttribute("userProperties:heightSource").Get(),
                "topLevel",
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:topZCm").Get(),
                400.0,
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:effectiveHeightCm").Get(),
                370.0,
            )

    def test_base_and_top_offsets(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            wall = document["elements"][0]
            wall["revit"]["baseOffset"] = 20
            wall["revit"]["topOffset"] = -10
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            convert_walls(source, output, floor_lines_path=floors)

            stage = Usd.Stage.Open(str(output))
            prim = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Walls/WALL_H"
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:bottomZCm").Get(),
                50.0,
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:topZCm").Get(),
                380.0,
            )
            self.assertAlmostEqual(self._translation(prim)[2], 2.15)

    def test_zero_length_wall_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"][0]["geometry"]["endX"] = 0
            document["elements"][0]["geometry"]["endY"] = 100
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            with self.assertRaisesRegex(ConversionError, "coincident"):
                convert_walls(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

    def test_non_positive_thickness_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"][0]["geometry"]["thickness"] = 0
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            with self.assertRaisesRegex(ConversionError, "thickness"):
                convert_walls(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

            document["elements"][0]["geometry"]["thickness"] = -5
            source = self._write_json(folder, document)

            with self.assertRaisesRegex(ConversionError, "thickness"):
                convert_walls(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

    def test_negative_geometry_height_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"][0]["geometry"]["height"] = -10
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            with self.assertRaisesRegex(ConversionError, "negative"):
                convert_walls(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

    def test_missing_floor_or_next_floor_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"][0]["revit"]["baseLevel"] = "RF"
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            with self.assertRaisesRegex(ConversionError, "RF"):
                convert_walls(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

            document["elements"][0]["revit"]["baseLevel"] = "2F"
            source = self._write_json(folder, document)

            with self.assertRaisesRegex(ConversionError, "no next floor"):
                convert_walls(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

    def test_missing_top_level_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"][0]["revit"]["topLevel"] = "RF"
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            with self.assertRaisesRegex(ConversionError, "RF"):
                convert_walls(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

    def test_top_not_above_bottom_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"][0]["revit"]["topLevel"] = "2F"
            document["elements"][0]["revit"]["baseOffset"] = 400
            document["elements"][0]["revit"]["topOffset"] = 0
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            with self.assertRaisesRegex(
                ConversionError,
                "must be greater than bottom",
            ):
                convert_walls(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

    def test_failed_conversion_leaves_no_usda(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["unit"] = "mm"
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"
            output.write_text("pre-existing", encoding="utf-8")

            with self.assertRaisesRegex(ConversionError, "only accepts 'cm'"):
                convert_walls(
                    source,
                    output,
                    floor_lines_path=floors,
                    overwrite=True,
                )

            self.assertFalse(
                output.exists(),
                "Failed conversion must not leave a partial USDA file.",
            )

    def test_cli_help_includes_required_flags(self) -> None:
        help_text = build_parser().format_help()
        self.assertIn("--input", help_text)
        self.assertIn("--floor-lines", help_text)
        self.assertIn("--output", help_text)
        self.assertIn("--overwrite", help_text)

    def test_usda_reopen_wall_count_and_scale(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"].append(
                {
                    "type": "Wall",
                    "id": "WALL-V2",
                    "sourceHandle": "V2",
                    "sourceLayer": "WALL",
                    "geometry": {
                        "startX": 50,
                        "startY": 0,
                        "endX": 50,
                        "endY": 200,
                        "thickness": 10,
                        "height": 0,
                        "rotationDegree": 90,
                    },
                    "revit": {
                        "baseLevel": "1F",
                        "baseOffset": 0,
                        "topLevel": "",
                        "topOffset": 0,
                    },
                    "metadata": {"entityType": "LinePair"},
                }
            )
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "walls.usda"

            summary = convert_walls(
                source,
                output,
                floor_lines_path=floors,
            )
            self.assertEqual(summary.wall_count, 2)

            stage = Usd.Stage.Open(str(output))
            walls = stage.GetPrimAtPath("/Building/Levels/Level_1F/Walls")
            children = [
                child
                for child in walls.GetChildren()
                if child.GetAttribute("userProperties:sourceId").IsValid()
            ]
            self.assertEqual(len(children), 2)

            for child in children:
                scale = self._scale(
                    stage.GetPrimAtPath(f"{child.GetPath()}/Geometry")
                )
                self.assertTrue(all(value > 0 for value in scale))


if __name__ == "__main__":
    unittest.main()
