"""Tests for the Phase 3 beam JSON to USDA converter."""

from __future__ import annotations

import json
import math
from pathlib import Path
import tempfile
import unittest

from openpyxl import Workbook
from pxr import Usd, UsdGeom

from column_usd.beam_cli import build_parser
from column_usd.beam_converter import convert_beams
from column_usd.converter import ConversionError


def _sample_document() -> dict:
    return {
        "schemaVersion": "1.1",
        "unit": "cm",
        "floor": {
            "name": "1F",
        },
        "elements": [
            {
                "type": "Beam",
                "id": "BEAM-H",
                "name": "G2",
                "sourceHandle": "H1",
                "sourceLayer": "BEAM",
                "geometry": {
                    "startX": 0,
                    "startY": 100,
                    "endX": 400,
                    "endY": 100,
                    "width": 60,
                    "depth": 80,
                    "rotationDegree": 180,
                },
                "revit": {
                    "category": "StructuralFraming",
                    "baseLevel": "1F",
                    "baseOffset": 0,
                    "comments": "horizontal",
                },
                "metadata": {
                    "entityType": "LinePair",
                },
            }
        ],
    }


class BeamConverterTests(unittest.TestCase):
    def _write_json(self, folder: Path, document: dict) -> Path:
        path = folder / "beams.json"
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

    def test_horizontal_beam_length_midpoint_and_zero_rotation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(folder, _sample_document())
            floors = self._write_floor_lines(folder)
            output = folder / "beams.usda"

            summary = convert_beams(
                source,
                output,
                floor_lines_path=floors,
            )
            self.assertEqual(summary.beam_count, 1)

            stage = Usd.Stage.Open(str(output))
            beam = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Beams/BEAM_H"
            )
            self.assertTrue(beam.IsValid())
            self.assertAlmostEqual(
                beam.GetAttribute("userProperties:lengthCm").Get(),
                400.0,
            )
            self.assertAlmostEqual(self._rotation_z(beam), 0.0, places=6)
            self._assert_vector_almost_equal(
                self._translation(beam),
                (2.0, 1.0, 3.5),
            )
            self._assert_vector_almost_equal(
                self._scale(
                    stage.GetPrimAtPath(
                        "/Building/Levels/Level_1F/Beams/BEAM_H/Geometry"
                    )
                ),
                (4.0, 0.6, 0.8),
            )
            # JSON rotation is preserved as metadata only.
            self.assertAlmostEqual(
                beam.GetAttribute(
                    "userProperties:sourceRotationDegree"
                ).Get(),
                180.0,
            )
            self.assertAlmostEqual(
                beam.GetAttribute(
                    "userProperties:derivedRotationDegree"
                ).Get(),
                0.0,
            )

    def test_vertical_beam_uses_atan2_ninety_degrees(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            beam = document["elements"][0]
            beam["id"] = "BEAM-V"
            beam["geometry"] = {
                "startX": 100,
                "startY": 0,
                "endX": 100,
                "endY": 500,
                "width": 35,
                "depth": 70,
                "rotationDegree": 0,
            }
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "beams.usda"

            convert_beams(source, output, floor_lines_path=floors)

            stage = Usd.Stage.Open(str(output))
            prim = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Beams/BEAM_V"
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:lengthCm").Get(),
                500.0,
            )
            self.assertAlmostEqual(self._rotation_z(prim), 90.0, places=6)

    def test_diagonal_beam_uses_atan2_not_json_rotation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            beam = document["elements"][0]
            beam["id"] = "BEAM-D"
            beam["geometry"] = {
                "startX": 0,
                "startY": 0,
                "endX": 300,
                "endY": 400,
                "width": 30,
                "depth": 60,
                "rotationDegree": 999,
            }
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "beams.usda"

            convert_beams(source, output, floor_lines_path=floors)

            expected = math.degrees(math.atan2(400, 300))
            stage = Usd.Stage.Open(str(output))
            prim = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Beams/BEAM_D"
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:lengthCm").Get(),
                500.0,
            )
            derived = prim.GetAttribute(
                "userProperties:derivedRotationDegree"
            ).Get()
            self.assertAlmostEqual(derived, expected, places=6)
            # RotateZ may be stored as float32; still must match atan2.
            self.assertAlmostEqual(
                self._rotation_z(prim),
                expected,
                places=5,
            )
            self.assertNotAlmostEqual(derived, 999.0, places=6)

    def test_reversed_endpoints_keep_midpoint_and_length(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            beam = document["elements"][0]
            beam["id"] = "BEAM-R"
            beam["geometry"] = {
                "startX": 400,
                "startY": 100,
                "endX": 0,
                "endY": 100,
                "width": 60,
                "depth": 80,
                "rotationDegree": 0,
            }
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "beams.usda"

            convert_beams(source, output, floor_lines_path=floors)

            stage = Usd.Stage.Open(str(output))
            prim = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Beams/BEAM_R"
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:lengthCm").Get(),
                400.0,
            )
            self._assert_vector_almost_equal(
                self._translation(prim),
                (2.0, 1.0, 3.5),
            )
            self.assertAlmostEqual(self._rotation_z(prim), 180.0, places=6)

    def test_floor_top_alignment_with_zero_offset(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(folder, _sample_document())
            floors = self._write_floor_lines(folder)
            output = folder / "beams.usda"

            convert_beams(source, output, floor_lines_path=floors)

            stage = Usd.Stage.Open(str(output))
            prim = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Beams/BEAM_H"
            )
            self.assertEqual(
                prim.GetAttribute("userProperties:nextFloor").Get(),
                "2F",
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:topZCm").Get(),
                390.0,
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:bottomZCm").Get(),
                310.0,
            )
            self.assertAlmostEqual(self._translation(prim)[2], 3.5)

    def test_negative_offset_lowers_beam_top(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"][0]["revit"]["baseOffset"] = -10
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "beams.usda"

            convert_beams(source, output, floor_lines_path=floors)

            stage = Usd.Stage.Open(str(output))
            prim = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Beams/BEAM_H"
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:offsetCm").Get(),
                -10.0,
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:topZCm").Get(),
                380.0,
            )
            self.assertAlmostEqual(
                prim.GetAttribute("userProperties:bottomZCm").Get(),
                300.0,
            )
            self.assertAlmostEqual(self._translation(prim)[2], 3.4)

    def test_zero_length_beam_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"][0]["geometry"]["endX"] = 0
            document["elements"][0]["geometry"]["endY"] = 100
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "beams.usda"

            with self.assertRaisesRegex(ConversionError, "coincident"):
                convert_beams(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

    def test_non_positive_width_or_depth_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"][0]["geometry"]["width"] = 0
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "beams.usda"

            with self.assertRaisesRegex(ConversionError, "width"):
                convert_beams(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

            document["elements"][0]["geometry"]["width"] = 60
            document["elements"][0]["geometry"]["depth"] = -1
            source = self._write_json(folder, document)

            with self.assertRaisesRegex(ConversionError, "depth"):
                convert_beams(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

    def test_missing_floor_or_next_floor_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["elements"][0]["revit"]["baseLevel"] = "RF"
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "beams.usda"

            with self.assertRaisesRegex(ConversionError, "RF"):
                convert_beams(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

            document["elements"][0]["revit"]["baseLevel"] = "2F"
            source = self._write_json(folder, document)

            with self.assertRaisesRegex(ConversionError, "no next floor"):
                convert_beams(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

    def test_non_cm_unit_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["unit"] = "mm"
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "beams.usda"

            with self.assertRaisesRegex(ConversionError, "only accepts 'cm'"):
                convert_beams(source, output, floor_lines_path=floors)

            self.assertFalse(output.exists())

    def test_unsupported_schema_version_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            document = _sample_document()
            document["schemaVersion"] = "1.0"
            source = self._write_json(folder, document)
            floors = self._write_floor_lines(folder)
            output = folder / "beams.usda"

            with self.assertRaisesRegex(
                ConversionError,
                "Unsupported schemaVersion",
            ):
                convert_beams(source, output, floor_lines_path=floors)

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


if __name__ == "__main__":
    unittest.main()
