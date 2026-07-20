"""Tests for Phase 7 batch building conversion and sublayer main Stage."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from openpyxl import Workbook
from pxr import Sdf, Usd, UsdGeom

from column_usd.batch_cli import build_parser, main
from column_usd.batch_converter import (
    BatchConversionError,
    convert_building_batch,
)


def _floor_lines(folder: Path) -> Path:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "FLOOR"
    worksheet.append(["Floor Line", "Height"])
    worksheet.append(["1F", 30])
    worksheet.append(["2F", 390])
    path = folder / "floor-lines.xlsx"
    workbook.save(path)
    workbook.close()
    return path


def _write_json(folder: Path, name: str, document: dict) -> Path:
    path = folder / name
    path.write_text(
        json.dumps(document, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def _column_doc() -> dict:
    return {
        "schemaVersion": "1.0",
        "unit": "cm",
        "floor": {"name": "1F"},
        "elements": [
            {
                "type": "Column",
                "id": "COLUMN-1",
                "geometry": {
                    "centerX": 100,
                    "centerY": 100,
                    "width": 80,
                    "depth": 80,
                    "rotationDegree": 0,
                    "height": 360,
                },
                "revit": {
                    "baseLevel": "1F",
                    "topLevel": "",
                    "baseOffset": 0,
                    "topOffset": 0,
                },
                "metadata": {"entityType": "Polyline2d"},
            }
        ],
    }


def _beam_doc() -> dict:
    return {
        "schemaVersion": "1.1",
        "unit": "cm",
        "floor": {"name": "1F"},
        "elements": [
            {
                "type": "Beam",
                "id": "BEAM-1",
                "geometry": {
                    "startX": 0,
                    "startY": 100,
                    "endX": 400,
                    "endY": 100,
                    "width": 60,
                    "depth": 80,
                    "rotationDegree": 0,
                },
                "revit": {"baseLevel": "1F", "baseOffset": 0},
                "metadata": {"entityType": "LinePair"},
            }
        ],
    }


def _slab_doc() -> dict:
    return {
        "schemaVersion": "1.0",
        "unit": "cm",
        "floor": {"name": "1F"},
        "elements": [
            {
                "type": "Slab",
                "id": "SLAB-1",
                "geometry": {
                    "boundary": [
                        {"x": 0, "y": 0},
                        {"x": 400, "y": 0},
                        {"x": 400, "y": 200},
                        {"x": 0, "y": 200},
                    ],
                    "openings": [],
                    "thickness": 20,
                },
                "revit": {"baseLevel": "1F", "baseOffset": 0},
                "metadata": {"boundarySource": "test"},
            }
        ],
    }


def _wall_doc() -> dict:
    return {
        "schemaVersion": "1.0",
        "unit": "cm",
        "floor": {"name": "1F"},
        "elements": [
            {
                "type": "Wall",
                "id": "WALL-1",
                "geometry": {
                    "startX": 0.0,
                    "startY": 0.0,
                    "endX": 500.0,
                    "endY": 0.0,
                    "thickness": 20.0,
                    "height": 0,
                    "rotationDegree": 0,
                },
                "revit": {
                    "baseLevel": "1F",
                    "baseOffset": 0,
                    "topLevel": "",
                    "topOffset": 0,
                },
                "metadata": {"entityType": "LinePair"},
            }
        ],
    }


def _write_batch_inputs(folder: Path) -> Path:
    _write_json(folder, "1F_building-columns.json", _column_doc())
    _write_json(folder, "1F_building-beams.json", _beam_doc())
    _write_json(folder, "1F_building-slabs.json", _slab_doc())
    _write_json(folder, "1F_building-walls.json", _wall_doc())
    return _floor_lines(folder)


class BatchConverterTests(unittest.TestCase):
    def _run_batch(self, folder: Path, *, overwrite: bool = False):
        input_dir = folder / "input"
        output_dir = folder / "output"
        input_dir.mkdir(exist_ok=True)
        output_dir.mkdir(exist_ok=True)
        floors = _write_batch_inputs(input_dir)
        return convert_building_batch(
            input_dir=input_dir,
            floor_lines_path=floors,
            floor_name="1F",
            output_dir=output_dir,
            overwrite=overwrite,
        )

    def test_successful_batch_creates_all_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            summary = self._run_batch(folder)

            self.assertTrue(summary.published)
            self.assertTrue(summary.staging_used)
            self.assertEqual(summary.floor_name, "1F")
            self.assertEqual(summary.column_count, 1)
            self.assertEqual(summary.beam_count, 1)
            self.assertEqual(summary.slab_count, 1)
            self.assertEqual(summary.wall_parent_count, 1)
            self.assertGreaterEqual(summary.wall_segment_count, 1)

            for path in (
                summary.column_output_path,
                summary.beam_output_path,
                summary.slab_output_path,
                summary.wall_output_path,
                summary.main_output_path,
            ):
                self.assertTrue(path.is_file(), msg=str(path))

            self.assertFalse(
                any(
                    child.name.startswith(".batch-")
                    for child in summary.main_output_path.parent.iterdir()
                )
            )

    def test_composed_stage_contains_all_member_types(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            summary = self._run_batch(folder)

            stage = Usd.Stage.Open(str(summary.main_output_path))
            self.assertIsNotNone(stage)
            level = "/Building/Levels/Level_1F"
            self.assertTrue(stage.GetPrimAtPath(f"{level}/Columns").IsValid())
            self.assertTrue(stage.GetPrimAtPath(f"{level}/Beams").IsValid())
            self.assertTrue(stage.GetPrimAtPath(f"{level}/Slabs").IsValid())
            self.assertTrue(stage.GetPrimAtPath(f"{level}/Walls").IsValid())

    def test_main_stage_sublayers_are_relative_and_ordered(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            summary = self._run_batch(folder)

            layer = Sdf.Layer.OpenAsAnonymous(str(summary.main_output_path))
            self.assertIsNotNone(layer)
            sublayers = list(layer.subLayerPaths)
            self.assertEqual(
                sublayers,
                [
                    "1F_building-columns.usda",
                    "1F_building-beams.usda",
                    "1F_building-slabs.usda",
                    "1F_building-walls-cut.usda",
                ],
            )
            for sublayer in sublayers:
                self.assertFalse(Path(sublayer).is_absolute())
                self.assertNotRegex(sublayer, r"^[A-Za-z]:[/\\]")
                self.assertNotIn(".batch-", sublayer)

    def test_main_stage_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            summary = self._run_batch(folder)

            stage = Usd.Stage.Open(str(summary.main_output_path))
            self.assertIsNotNone(stage)
            self.assertAlmostEqual(UsdGeom.GetStageMetersPerUnit(stage), 1.0)
            self.assertEqual(UsdGeom.GetStageUpAxis(stage), UsdGeom.Tokens.z)
            self.assertEqual(stage.GetDefaultPrim().GetPath(), Sdf.Path("/Building"))

    def test_main_stage_has_no_staging_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            summary = self._run_batch(folder)

            text = summary.main_output_path.read_text(encoding="utf-8")
            self.assertNotIn(".batch-", text)
            self.assertNotRegex(text, r"[A-Za-z]:\\\\")

    def test_missing_json_fails_before_publish(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            input_dir = folder / "input"
            output_dir = folder / "output"
            input_dir.mkdir()
            output_dir.mkdir()
            floors = _write_batch_inputs(input_dir)
            (input_dir / "1F_building-beams.json").unlink()

            with self.assertRaises(BatchConversionError) as ctx:
                convert_building_batch(
                    input_dir=input_dir,
                    floor_lines_path=floors,
                    floor_name="1F",
                    output_dir=output_dir,
                )
            self.assertEqual(ctx.exception.stage, "paths")
            self.assertFalse(any(output_dir.iterdir()))

    def test_missing_floor_lines_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            input_dir = folder / "input"
            output_dir = folder / "output"
            input_dir.mkdir()
            output_dir.mkdir()
            _write_batch_inputs(input_dir)
            missing = folder / "missing.xlsx"

            with self.assertRaises(BatchConversionError) as ctx:
                convert_building_batch(
                    input_dir=input_dir,
                    floor_lines_path=missing,
                    floor_name="1F",
                    output_dir=output_dir,
                )
            self.assertEqual(ctx.exception.stage, "paths")

    def test_existing_outputs_without_overwrite_fail(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            self._run_batch(folder)

            with self.assertRaises(BatchConversionError) as ctx:
                self._run_batch(folder, overwrite=False)
            self.assertEqual(ctx.exception.stage, "paths")

    def test_component_converter_failure_preserves_existing_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            input_dir = folder / "input"
            output_dir = folder / "output"
            input_dir.mkdir()
            output_dir.mkdir()
            floors = _floor_lines(input_dir)
            _write_json(input_dir, "1F_building-columns.json", _column_doc())
            _write_json(input_dir, "1F_building-beams.json", _beam_doc())
            _write_json(input_dir, "1F_building-slabs.json", _slab_doc())
            _write_json(input_dir, "1F_building-walls.json", _wall_doc())

            summary = convert_building_batch(
                input_dir=input_dir,
                floor_lines_path=floors,
                floor_name="1F",
                output_dir=output_dir,
            )
            original_main = summary.main_output_path.read_bytes()

            bad_beams = _beam_doc()
            bad_beams["schemaVersion"] = "9.9"
            _write_json(input_dir, "1F_building-beams.json", bad_beams)

            with self.assertRaises(BatchConversionError) as ctx:
                convert_building_batch(
                    input_dir=input_dir,
                    floor_lines_path=floors,
                    floor_name="1F",
                    output_dir=output_dir,
                    overwrite=True,
                )
            self.assertEqual(ctx.exception.stage, "beams")
            self.assertEqual(
                summary.main_output_path.read_bytes(),
                original_main,
            )

    def test_validation_failure_does_not_publish(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            input_dir = folder / "input"
            output_dir = folder / "output"
            input_dir.mkdir()
            output_dir.mkdir()
            floors = _write_batch_inputs(input_dir)

            with patch(
                "column_usd.batch_converter._validate_composed_stage",
                side_effect=BatchConversionError(
                    "forced validation failure",
                    stage="validation",
                ),
            ):
                with self.assertRaises(BatchConversionError) as ctx:
                    convert_building_batch(
                        input_dir=input_dir,
                        floor_lines_path=floors,
                        floor_name="1F",
                        output_dir=output_dir,
                    )
            self.assertEqual(ctx.exception.stage, "validation")
            self.assertFalse(any(output_dir.iterdir()))

    def test_publish_failure_rolls_back_existing_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            summary = self._run_batch(folder)
            original = {
                path.name: path.read_bytes()
                for path in (
                    summary.column_output_path,
                    summary.beam_output_path,
                    summary.slab_output_path,
                    summary.wall_output_path,
                    summary.main_output_path,
                )
            }

            real_replace = os.replace
            calls = {"count": 0}

            def flaky_replace(src, dst) -> None:
                calls["count"] += 1
                if calls["count"] == 3:
                    raise OSError("simulated publish failure")
                real_replace(src, dst)

            with patch("column_usd.batch_converter.os.replace", side_effect=flaky_replace):
                with self.assertRaises(BatchConversionError) as ctx:
                    convert_building_batch(
                        input_dir=folder / "input",
                        floor_lines_path=folder / "input" / "floor-lines.xlsx",
                        floor_name="1F",
                        output_dir=folder / "output",
                        overwrite=True,
                    )
            self.assertEqual(ctx.exception.stage, "publish")

            for name, content in original.items():
                restored = folder / "output" / name
                self.assertTrue(restored.is_file(), msg=name)
                self.assertEqual(restored.read_bytes(), content, msg=name)

    def test_cli_help_includes_required_arguments(self) -> None:
        parser = build_parser()
        options = {action.dest for action in parser._actions if action.dest != "help"}
        self.assertEqual(
            options,
            {
                "input_dir",
                "floor_lines",
                "floor",
                "output_dir",
                "overwrite",
            },
        )

    def test_cli_success_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            input_dir = folder / "input"
            output_dir = folder / "output"
            input_dir.mkdir()
            output_dir.mkdir()
            floors = _write_batch_inputs(input_dir)

            exit_code = main(
                [
                    "--input-dir",
                    str(input_dir),
                    "--floor-lines",
                    str(floors),
                    "--floor",
                    "1F",
                    "--output-dir",
                    str(output_dir),
                    "--overwrite",
                ]
            )
            self.assertEqual(exit_code, 0)

    def test_cli_failure_reports_stage(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            input_dir = folder / "input"
            output_dir = folder / "output"
            input_dir.mkdir()
            output_dir.mkdir()
            floors = _write_batch_inputs(input_dir)
            (input_dir / "1F_building-slabs.json").unlink()

            with patch("sys.stderr") as stderr:
                exit_code = main(
                    [
                        "--input-dir",
                        str(input_dir),
                        "--floor-lines",
                        str(floors),
                        "--floor",
                        "1F",
                        "--output-dir",
                        str(output_dir),
                    ]
                )
            self.assertEqual(exit_code, 2)
            self.assertTrue(
                any(
                    "paths" in str(call.args[0])
                    for call in stderr.write.call_args_list
                )
            )


if __name__ == "__main__":
    unittest.main()
