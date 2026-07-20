"""Tests for the Phase 4 slab JSON to USDA converter."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from openpyxl import Workbook
from pxr import Usd, UsdGeom

from column_usd.converter import ConversionError
from column_usd.slab_cli import build_parser
from column_usd.slab_converter import convert_slabs


def _sample_document(
    boundary: list[dict[str, float]] | None = None,
    *,
    thickness: float = 20,
    base_offset: float = 0,
    openings: list | None = None,
    schema_version: str = "1.0",
    unit: str = "cm",
    base_level: str = "1F",
) -> dict:
    return {
        "schemaVersion": schema_version,
        "unit": unit,
        "floor": {"name": "1F"},
        "elements": [
            {
                "type": "Slab",
                "id": "SLAB-0001",
                "name": "S1",
                "sourceHandle": "H1",
                "sourceLayer": "SLAB",
                "geometry": {
                    "boundary": boundary
                    or [
                        {"x": 0, "y": 0},
                        {"x": 400, "y": 0},
                        {"x": 400, "y": 200},
                        {"x": 0, "y": 200},
                    ],
                    "openings": [] if openings is None else openings,
                    "thickness": thickness,
                },
                "revit": {
                    "category": "Floor",
                    "baseLevel": base_level,
                    "baseOffset": base_offset,
                    "comments": "test",
                },
                "metadata": {
                    "boundarySource": "TopologyLoop",
                },
            }
        ],
    }


class SlabConverterTests(unittest.TestCase):
    def _write_json(self, folder: Path, document: dict) -> Path:
        path = folder / "slabs.json"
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

    def _translation(self, prim) -> tuple[float, float, float]:
        ops = UsdGeom.Xformable(prim).GetOrderedXformOps()
        translation = next(
            operation.Get()
            for operation in ops
            if operation.GetOpName() == "xformOp:translate"
        )
        return tuple(float(value) for value in translation)

    def test_rectangular_slab_mesh(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(folder, _sample_document())
            floors = self._write_floor_lines(folder)
            output = folder / "slabs.usda"

            summary = convert_slabs(
                source,
                output,
                floor_lines_path=floors,
            )
            self.assertEqual(summary.slab_count, 1)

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

            slab = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Slabs/SLAB_0001"
            )
            self.assertTrue(slab.IsValid())
            self.assertAlmostEqual(
                slab.GetAttribute("userProperties:topZCm").Get(),
                390.0,
            )
            self.assertAlmostEqual(
                slab.GetAttribute("userProperties:bottomZCm").Get(),
                370.0,
            )
            self.assertAlmostEqual(self._translation(slab)[2], 3.8)

            mesh_prim = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Slabs/SLAB_0001/Geometry"
            )
            self.assertTrue(mesh_prim.IsValid())
            self.assertEqual(mesh_prim.GetTypeName(), "Mesh")
            mesh = UsdGeom.Mesh(mesh_prim)
            points = mesh.GetPointsAttr().Get()
            counts = mesh.GetFaceVertexCountsAttr().Get()
            indices = mesh.GetFaceVertexIndicesAttr().Get()
            self.assertEqual(len(points), 8)
            self.assertTrue(all(count == 3 for count in counts))
            self.assertEqual(len(indices), len(counts) * 3)
            zs = sorted({round(float(point[2]), 6) for point in points})
            self.assertEqual(zs, [-0.1, 0.1])

    def test_concave_polygon_triangulation(self) -> None:
        concave = [
            {"x": 0, "y": 0},
            {"x": 400, "y": 0},
            {"x": 400, "y": 300},
            {"x": 250, "y": 300},
            {"x": 250, "y": 150},
            {"x": 150, "y": 150},
            {"x": 150, "y": 300},
            {"x": 0, "y": 300},
        ]
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(
                folder,
                _sample_document(boundary=concave),
            )
            floors = self._write_floor_lines(folder)
            output = folder / "slabs.usda"

            convert_slabs(source, output, floor_lines_path=floors)

            stage = Usd.Stage.Open(str(output))
            slab = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Slabs/SLAB_0001"
            )
            self.assertEqual(
                slab.GetAttribute("userProperties:vertexCount").Get(),
                8,
            )
            self.assertGreaterEqual(
                slab.GetAttribute("userProperties:triangleCount").Get(),
                6,
            )
            mesh = UsdGeom.Mesh(
                stage.GetPrimAtPath(
                    "/Building/Levels/Level_1F/Slabs/SLAB_0001/Geometry"
                )
            )
            self.assertEqual(len(mesh.GetPointsAttr().Get()), 16)

    def test_clockwise_and_counterclockwise_boundaries(self) -> None:
        ccw = [
            {"x": 0, "y": 0},
            {"x": 100, "y": 0},
            {"x": 100, "y": 50},
            {"x": 0, "y": 50},
        ]
        cw = list(reversed(ccw))
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            floors = self._write_floor_lines(folder)

            for winding, boundary in (("ccw", ccw), ("cw", cw)):
                document = _sample_document(boundary=boundary)
                document["elements"][0]["id"] = f"SLAB-{winding}"
                source = self._write_json(folder, document)
                output = folder / f"{winding}.usda"
                convert_slabs(source, output, floor_lines_path=floors)
                stage = Usd.Stage.Open(str(output))
                slab = stage.GetPrimAtPath(
                    f"/Building/Levels/Level_1F/Slabs/SLAB_{winding}"
                )
                self.assertEqual(
                    slab.GetAttribute(
                        "userProperties:vertexCount"
                    ).Get(),
                    4,
                )

    def test_duplicate_closing_vertex_is_normalised(self) -> None:
        boundary = [
            {"x": 0, "y": 0},
            {"x": 100, "y": 0},
            {"x": 100, "y": 80},
            {"x": 0, "y": 80},
            {"x": 0, "y": 0},
        ]
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(
                folder,
                _sample_document(boundary=boundary),
            )
            floors = self._write_floor_lines(folder)
            output = folder / "slabs.usda"

            convert_slabs(source, output, floor_lines_path=floors)

            stage = Usd.Stage.Open(str(output))
            slab = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Slabs/SLAB_0001"
            )
            self.assertEqual(
                slab.GetAttribute("userProperties:vertexCount").Get(),
                4,
            )

    def test_zero_area_boundary_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(
                folder,
                _sample_document(
                    boundary=[
                        {"x": 0, "y": 0},
                        {"x": 100, "y": 0},
                        {"x": 200, "y": 0},
                    ]
                ),
            )
            floors = self._write_floor_lines(folder)
            output = folder / "slabs.usda"

            with self.assertRaisesRegex(ConversionError, "zero area"):
                convert_slabs(source, output, floor_lines_path=floors)
            self.assertFalse(output.exists())

    def test_self_intersecting_boundary_fails(self) -> None:
        bowtie = [
            {"x": 0, "y": 0},
            {"x": 100, "y": 100},
            {"x": 100, "y": 0},
            {"x": 0, "y": 100},
        ]
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(
                folder,
                _sample_document(boundary=bowtie),
            )
            floors = self._write_floor_lines(folder)
            output = folder / "slabs.usda"

            with self.assertRaisesRegex(
                ConversionError,
                "self-intersecting",
            ):
                convert_slabs(source, output, floor_lines_path=floors)
            self.assertFalse(output.exists())

    def test_non_positive_thickness_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(
                folder,
                _sample_document(thickness=0),
            )
            floors = self._write_floor_lines(folder)
            output = folder / "slabs.usda"

            with self.assertRaisesRegex(ConversionError, "thickness"):
                convert_slabs(source, output, floor_lines_path=floors)
            self.assertFalse(output.exists())

    def test_missing_floor_or_next_floor_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            floors = self._write_floor_lines(folder)
            output = folder / "slabs.usda"

            source = self._write_json(
                folder,
                _sample_document(base_level="RF"),
            )
            with self.assertRaisesRegex(ConversionError, "RF"):
                convert_slabs(source, output, floor_lines_path=floors)
            self.assertFalse(output.exists())

            source = self._write_json(
                folder,
                _sample_document(base_level="2F"),
            )
            with self.assertRaisesRegex(ConversionError, "no next floor"):
                convert_slabs(source, output, floor_lines_path=floors)
            self.assertFalse(output.exists())

    def test_positive_and_negative_offsets(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            floors = self._write_floor_lines(folder)

            source = self._write_json(
                folder,
                _sample_document(base_offset=10),
            )
            output = folder / "pos.usda"
            convert_slabs(source, output, floor_lines_path=floors)
            stage = Usd.Stage.Open(str(output))
            slab = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Slabs/SLAB_0001"
            )
            self.assertAlmostEqual(
                slab.GetAttribute("userProperties:topZCm").Get(),
                400.0,
            )
            self.assertAlmostEqual(
                slab.GetAttribute("userProperties:bottomZCm").Get(),
                380.0,
            )

            source = self._write_json(
                folder,
                _sample_document(base_offset=-10),
            )
            output = folder / "neg.usda"
            convert_slabs(source, output, floor_lines_path=floors)
            stage = Usd.Stage.Open(str(output))
            slab = stage.GetPrimAtPath(
                "/Building/Levels/Level_1F/Slabs/SLAB_0001"
            )
            self.assertAlmostEqual(
                slab.GetAttribute("userProperties:topZCm").Get(),
                380.0,
            )
            self.assertAlmostEqual(
                slab.GetAttribute("userProperties:bottomZCm").Get(),
                360.0,
            )
            self.assertAlmostEqual(self._translation(slab)[2], 3.7)

    def test_non_empty_openings_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(
                folder,
                _sample_document(
                    openings=[[{"x": 10, "y": 10}, {"x": 20, "y": 10}, {"x": 20, "y": 20}]]
                ),
            )
            floors = self._write_floor_lines(folder)
            output = folder / "slabs.usda"

            with self.assertRaisesRegex(
                ConversionError,
                "Slab openings are not supported in Phase 4",
            ):
                convert_slabs(source, output, floor_lines_path=floors)
            self.assertFalse(output.exists())

    def test_non_cm_unit_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(
                folder,
                _sample_document(unit="mm"),
            )
            floors = self._write_floor_lines(folder)
            output = folder / "slabs.usda"

            with self.assertRaisesRegex(ConversionError, "only accepts 'cm'"):
                convert_slabs(source, output, floor_lines_path=floors)
            self.assertFalse(output.exists())

    def test_unsupported_schema_version_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(
                folder,
                _sample_document(schema_version="2.0"),
            )
            floors = self._write_floor_lines(folder)
            output = folder / "slabs.usda"

            with self.assertRaisesRegex(
                ConversionError,
                "Unsupported schemaVersion",
            ):
                convert_slabs(source, output, floor_lines_path=floors)
            self.assertFalse(
                output.exists(),
                "Failed conversion must not leave a partial USDA file.",
            )

    def test_reopened_mesh_has_faces_and_thickness(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = self._write_json(folder, _sample_document(thickness=20))
            floors = self._write_floor_lines(folder)
            output = folder / "slabs.usda"

            convert_slabs(source, output, floor_lines_path=floors)

            stage = Usd.Stage.Open(str(output))
            mesh = UsdGeom.Mesh(
                stage.GetPrimAtPath(
                    "/Building/Levels/Level_1F/Slabs/SLAB_0001/Geometry"
                )
            )
            points = mesh.GetPointsAttr().Get()
            counts = mesh.GetFaceVertexCountsAttr().Get()
            indices = mesh.GetFaceVertexIndicesAttr().Get()
            self.assertGreater(len(points), 0)
            self.assertGreater(len(counts), 0)
            self.assertEqual(len(indices), sum(counts))
            self.assertTrue(
                all(0 <= int(index) < len(points) for index in indices)
            )
            zs = [float(point[2]) for point in points]
            self.assertAlmostEqual(max(zs) - min(zs), 0.2, places=6)

    def test_cli_help_includes_required_flags(self) -> None:
        help_text = build_parser().format_help()
        self.assertIn("--input", help_text)
        self.assertIn("--floor-lines", help_text)
        self.assertIn("--output", help_text)
        self.assertIn("--overwrite", help_text)


if __name__ == "__main__":
    unittest.main()
