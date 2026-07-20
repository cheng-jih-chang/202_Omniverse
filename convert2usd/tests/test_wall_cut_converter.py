"""Tests for Phase 6 wall cutting against beams and slabs."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from openpyxl import Workbook
from pxr import Usd, UsdGeom

from column_usd.converter import ConversionError
from column_usd.geometry2d import (
    beam_rectangle_corners,
    overlap_x_interval,
    wall_axes,
    world_to_local,
)
from column_usd.wall_cut_cli import build_parser
from column_usd.wall_cut_converter import (
    ObstacleCapInterval,
    build_wall_segments,
    convert_cut_walls,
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


def _wall_doc(
    *,
    start=(0.0, 0.0),
    end=(500.0, 0.0),
    thickness=20.0,
    wall_id="WALL-1",
) -> dict:
    return {
        "schemaVersion": "1.0",
        "unit": "cm",
        "floor": {"name": "1F"},
        "elements": [
            {
                "type": "Wall",
                "id": wall_id,
                "sourceHandle": "W",
                "sourceLayer": "WALL",
                "geometry": {
                    "startX": start[0],
                    "startY": start[1],
                    "endX": end[0],
                    "endY": end[1],
                    "thickness": thickness,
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


def _beam_doc(
    *,
    start=(200.0, -50.0),
    end=(300.0, -50.0),
    width=100.0,
    depth=70.0,
    beam_id="BEAM-1",
) -> dict:
    return {
        "schemaVersion": "1.1",
        "unit": "cm",
        "floor": {"name": "1F"},
        "elements": [
            {
                "type": "Beam",
                "id": beam_id,
                "geometry": {
                    "startX": start[0],
                    "startY": start[1],
                    "endX": end[0],
                    "endY": end[1],
                    "width": width,
                    "depth": depth,
                    "rotationDegree": 0,
                },
                "revit": {"baseLevel": "1F", "baseOffset": 0},
                "metadata": {"entityType": "LinePair"},
            }
        ],
    }


def _slab_doc(
    boundary: list[tuple[float, float]],
    *,
    thickness=20.0,
    slab_id="SLAB-1",
) -> dict:
    return {
        "schemaVersion": "1.0",
        "unit": "cm",
        "floor": {"name": "1F"},
        "elements": [
            {
                "type": "Slab",
                "id": slab_id,
                "geometry": {
                    "boundary": [{"x": x, "y": y} for x, y in boundary],
                    "openings": [],
                    "thickness": thickness,
                },
                "revit": {"baseLevel": "1F", "baseOffset": 0},
                "metadata": {"boundarySource": "test"},
            }
        ],
    }


def _empty_beams() -> dict:
    return {
        "schemaVersion": "1.1",
        "unit": "cm",
        "floor": {"name": "1F"},
        "elements": [],
    }


def _empty_slabs() -> dict:
    return {
        "schemaVersion": "1.0",
        "unit": "cm",
        "floor": {"name": "1F"},
        "elements": [],
    }


class WallCutConverterTests(unittest.TestCase):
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

    def _segments(self, stage, wall_id: str = "WALL_1"):
        parent = stage.GetPrimAtPath(
            f"/Building/Levels/Level_1F/Walls/{wall_id}/Segments"
        )
        return [
            child
            for child in parent.GetChildren()
            if child.GetAttribute("userProperties:segmentIndex").IsValid()
        ]

    def test_slab_fully_covers_wall_lowers_entire_wall(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            walls = _write_json(folder, "walls.json", _wall_doc())
            beams = _write_json(folder, "beams.json", _empty_beams())
            slabs = _write_json(
                folder,
                "slabs.json",
                _slab_doc([(-50, -50), (550, -50), (550, 50), (-50, 50)]),
            )
            floors = _floor_lines(folder)
            output = folder / "cut.usda"

            summary = convert_cut_walls(
                walls_path=walls,
                beams_path=beams,
                slabs_path=slabs,
                floor_lines_path=floors,
                output_path=output,
            )
            self.assertEqual(summary.wall_count, 1)
            self.assertEqual(summary.segment_count, 1)
            self.assertEqual(summary.walls_cut_by_slabs, 1)
            self.assertEqual(summary.uncut_walls, 0)

            stage = Usd.Stage.Open(str(output))
            segments = self._segments(stage)
            self.assertEqual(len(segments), 1)
            seg = segments[0]
            self.assertEqual(
                seg.GetAttribute("userProperties:capSourceType").Get(),
                "slab",
            )
            self.assertAlmostEqual(
                seg.GetAttribute("userProperties:topZCm").Get(),
                370.0,
            )
            self.assertAlmostEqual(self._translation(seg)[2], 2.0)

    def test_beam_covers_middle_produces_three_segments(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            # Beam along wall X from 200-300, width large enough to cover wall.
            walls = _write_json(folder, "walls.json", _wall_doc())
            beams = _write_json(
                folder,
                "beams.json",
                _beam_doc(
                    start=(200.0, 0.0),
                    end=(300.0, 0.0),
                    width=40.0,
                    depth=90.0,
                ),
            )
            slabs = _write_json(
                folder,
                "slabs.json",
                _slab_doc([(-50, -50), (550, -50), (550, 50), (-50, 50)]),
            )
            floors = _floor_lines(folder)
            output = folder / "cut.usda"

            convert_cut_walls(
                walls_path=walls,
                beams_path=beams,
                slabs_path=slabs,
                floor_lines_path=floors,
                output_path=output,
            )

            stage = Usd.Stage.Open(str(output))
            segments = sorted(
                self._segments(stage),
                key=lambda prim: prim.GetAttribute(
                    "userProperties:segmentStartCm"
                ).Get(),
            )
            self.assertEqual(len(segments), 3)

            left, mid, right = segments
            self.assertAlmostEqual(
                left.GetAttribute("userProperties:segmentStartCm").Get(),
                0.0,
            )
            self.assertAlmostEqual(
                left.GetAttribute("userProperties:segmentEndCm").Get(),
                200.0,
            )
            self.assertAlmostEqual(
                left.GetAttribute("userProperties:topZCm").Get(),
                370.0,
            )
            self.assertEqual(
                left.GetAttribute("userProperties:capSourceType").Get(),
                "slab",
            )

            self.assertAlmostEqual(
                mid.GetAttribute("userProperties:segmentStartCm").Get(),
                200.0,
            )
            self.assertAlmostEqual(
                mid.GetAttribute("userProperties:segmentEndCm").Get(),
                300.0,
            )
            self.assertAlmostEqual(
                mid.GetAttribute("userProperties:topZCm").Get(),
                300.0,
            )
            self.assertEqual(
                mid.GetAttribute("userProperties:capSourceType").Get(),
                "beam",
            )
            self.assertAlmostEqual(self._translation(mid)[2], 1.65)

            self.assertAlmostEqual(
                right.GetAttribute("userProperties:segmentStartCm").Get(),
                300.0,
            )
            self.assertAlmostEqual(
                right.GetAttribute("userProperties:segmentEndCm").Get(),
                500.0,
            )
            self.assertAlmostEqual(
                right.GetAttribute("userProperties:topZCm").Get(),
                370.0,
            )

    def test_beam_covers_wall_end_produces_two_segments(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            walls = _write_json(folder, "walls.json", _wall_doc())
            beams = _write_json(
                folder,
                "beams.json",
                _beam_doc(
                    start=(400.0, 0.0),
                    end=(500.0, 0.0),
                    width=40.0,
                    depth=90.0,
                ),
            )
            slabs = _write_json(folder, "slabs.json", _empty_slabs())
            floors = _floor_lines(folder)
            output = folder / "cut.usda"

            convert_cut_walls(
                walls_path=walls,
                beams_path=beams,
                slabs_path=slabs,
                floor_lines_path=floors,
                output_path=output,
            )

            stage = Usd.Stage.Open(str(output))
            segments = sorted(
                self._segments(stage),
                key=lambda prim: prim.GetAttribute(
                    "userProperties:segmentStartCm"
                ).Get(),
            )
            self.assertEqual(len(segments), 2)
            self.assertAlmostEqual(
                segments[0].GetAttribute("userProperties:topZCm").Get(),
                390.0,
            )
            self.assertEqual(
                segments[0].GetAttribute("userProperties:capSourceType").Get(),
                "nextFloor",
            )
            self.assertAlmostEqual(
                segments[1].GetAttribute("userProperties:segmentStartCm").Get(),
                400.0,
            )
            self.assertAlmostEqual(
                segments[1].GetAttribute("userProperties:topZCm").Get(),
                300.0,
            )

    def test_rotated_beam_and_rotated_wall_intersect(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            # Wall along diagonal; beam crossing it.
            walls = _write_json(
                folder,
                "walls.json",
                _wall_doc(start=(0.0, 0.0), end=(300.0, 400.0), thickness=20.0),
            )
            beams = _write_json(
                folder,
                "beams.json",
                _beam_doc(
                    start=(50.0, 200.0),
                    end=(250.0, 200.0),
                    width=40.0,
                    depth=90.0,
                ),
            )
            slabs = _write_json(folder, "slabs.json", _empty_slabs())
            floors = _floor_lines(folder)
            output = folder / "cut.usda"

            summary = convert_cut_walls(
                walls_path=walls,
                beams_path=beams,
                slabs_path=slabs,
                floor_lines_path=floors,
                output_path=output,
            )
            self.assertGreaterEqual(summary.segment_count, 2)
            self.assertEqual(summary.walls_cut_by_beams, 1)

            stage = Usd.Stage.Open(str(output))
            tops = [
                seg.GetAttribute("userProperties:topZCm").Get()
                for seg in self._segments(stage)
            ]
            self.assertTrue(any(abs(top - 300.0) < 1e-6 for top in tops))
            self.assertTrue(any(abs(top - 390.0) < 1e-6 for top in tops))

    def test_aabb_overlap_without_footprint_overlap_does_not_cut(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            # Wall on X axis. Beam AABB overlaps wall AABB in X, but the beam
            # footprint stays above the wall thickness and never intersects.
            walls = _write_json(
                folder,
                "walls.json",
                _wall_doc(start=(0.0, 0.0), end=(500.0, 0.0), thickness=20.0),
            )
            beams = _write_json(
                folder,
                "beams.json",
                _beam_doc(
                    start=(100.0, 50.0),
                    end=(200.0, 50.0),
                    width=20.0,
                    depth=90.0,
                ),
            )
            slabs = _write_json(folder, "slabs.json", _empty_slabs())
            floors = _floor_lines(folder)
            output = folder / "cut.usda"

            # Confirm AABB overlaps while footprints do not.
            wall_min_y, wall_max_y = -10.0, 10.0
            beam_min_y, beam_max_y = 40.0, 60.0
            self.assertTrue(100.0 < 500.0 and 0.0 < 200.0)  # X AABB overlap
            self.assertFalse(
                wall_max_y >= beam_min_y and beam_max_y >= wall_min_y
            )

            summary = convert_cut_walls(
                walls_path=walls,
                beams_path=beams,
                slabs_path=slabs,
                floor_lines_path=floors,
                output_path=output,
            )
            self.assertEqual(summary.segment_count, 1)
            self.assertEqual(summary.walls_cut_by_beams, 0)
            self.assertEqual(summary.uncut_walls, 1)

            stage = Usd.Stage.Open(str(output))
            seg = self._segments(stage)[0]
            self.assertEqual(
                seg.GetAttribute("userProperties:capSourceType").Get(),
                "nextFloor",
            )
            self.assertAlmostEqual(
                seg.GetAttribute("userProperties:topZCm").Get(),
                390.0,
            )

    def test_concave_slab_cuts_only_true_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            # Concave C-shaped slab: left/right lobes cover the wall, but the
            # bridge stays above the wall thickness so the middle stays uncut.
            walls = _write_json(folder, "walls.json", _wall_doc())
            beams = _write_json(folder, "beams.json", _empty_beams())
            slabs = _write_json(
                folder,
                "slabs.json",
                _slab_doc(
                    [
                        (-50, -40),
                        (150, -40),
                        (150, 20),
                        (350, 20),
                        (350, -40),
                        (550, -40),
                        (550, 40),
                        (-50, 40),
                    ]
                ),
            )
            floors = _floor_lines(folder)
            output = folder / "cut.usda"

            convert_cut_walls(
                walls_path=walls,
                beams_path=beams,
                slabs_path=slabs,
                floor_lines_path=floors,
                output_path=output,
            )

            stage = Usd.Stage.Open(str(output))
            segments = sorted(
                self._segments(stage),
                key=lambda prim: prim.GetAttribute(
                    "userProperties:segmentStartCm"
                ).Get(),
            )
            tops = [
                (
                    seg.GetAttribute("userProperties:segmentStartCm").Get(),
                    seg.GetAttribute("userProperties:segmentEndCm").Get(),
                    seg.GetAttribute("userProperties:topZCm").Get(),
                    seg.GetAttribute("userProperties:capSourceType").Get(),
                )
                for seg in segments
            ]
            # Must include an uncut (nextFloor) middle region under the bridge.
            self.assertTrue(
                any(cap == "nextFloor" and top == 390.0 for _, _, top, cap in tops),
                msg=f"Expected uncut notch segment, got {tops}",
            )
            self.assertTrue(
                any(cap == "slab" and top == 370.0 for _, _, top, cap in tops),
                msg=f"Expected slab-cut segments, got {tops}",
            )

    def test_beam_and_slab_overlap_uses_lower_bottom(self) -> None:
        intervals = [
            ObstacleCapInterval(0, 500, 370, "slab", "SLAB-1"),
            ObstacleCapInterval(100, 200, 300, "beam", "BEAM-1"),
        ]
        segments = build_wall_segments(
            wall_length_cm=500,
            wall_bottom_z_cm=30,
            wall_base_top_z_cm=390,
            intervals=intervals,
        )
        mid = next(
            segment
            for segment in segments
            if segment.start_x_cm < 150 < segment.end_x_cm
        )
        self.assertAlmostEqual(mid.top_z_cm, 300.0)
        self.assertEqual(mid.cap_source_type, "beam")

    def test_multiple_beams_create_multiple_segments(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            walls = _write_json(folder, "walls.json", _wall_doc())
            beams_doc = _empty_beams()
            beams_doc["elements"] = [
                _beam_doc(
                    start=(50.0, 0.0),
                    end=(100.0, 0.0),
                    width=40.0,
                    depth=90.0,
                    beam_id="BEAM-A",
                )["elements"][0],
                _beam_doc(
                    start=(300.0, 0.0),
                    end=(350.0, 0.0),
                    width=40.0,
                    depth=80.0,
                    beam_id="BEAM-B",
                )["elements"][0],
            ]
            beams = _write_json(folder, "beams.json", beams_doc)
            slabs = _write_json(folder, "slabs.json", _empty_slabs())
            floors = _floor_lines(folder)
            output = folder / "cut.usda"

            summary = convert_cut_walls(
                walls_path=walls,
                beams_path=beams,
                slabs_path=slabs,
                floor_lines_path=floors,
                output_path=output,
            )
            self.assertGreaterEqual(summary.segment_count, 5)
            stage = Usd.Stage.Open(str(output))
            beam_segments = [
                seg
                for seg in self._segments(stage)
                if seg.GetAttribute("userProperties:capSourceType").Get()
                == "beam"
            ]
            self.assertEqual(len(beam_segments), 2)

    def test_adjacent_equal_segments_are_merged(self) -> None:
        intervals = [
            ObstacleCapInterval(0, 100, 370, "slab", "SLAB-1"),
            ObstacleCapInterval(100, 200, 370, "slab", "SLAB-1"),
            ObstacleCapInterval(200, 500, 370, "slab", "SLAB-1"),
        ]
        segments = build_wall_segments(
            wall_length_cm=500,
            wall_bottom_z_cm=30,
            wall_base_top_z_cm=390,
            intervals=intervals,
        )
        self.assertEqual(len(segments), 1)
        self.assertAlmostEqual(segments[0].start_x_cm, 0.0)
        self.assertAlmostEqual(segments[0].end_x_cm, 500.0)

    def test_point_contact_does_not_cut(self) -> None:
        # Beam rectangle touches the wall footprint only at y = +thickness/2.
        length, ux, uy, px, py = wall_axes(0.0, 0.0, 500.0, 0.0)
        corners = beam_rectangle_corners(100.0, 20.0, 200.0, 20.0, 20.0)
        local = [
            world_to_local(
                point.x,
                point.y,
                origin_x=0.0,
                origin_y=0.0,
                ux=ux,
                uy=uy,
                px=px,
                py=py,
            )
            for point in corners
        ]
        # Wall thickness 20 => y in [-10, 10]; beam y in [10, 30] => touch only.
        span = overlap_x_interval(local, wall_length=500.0, wall_thickness=20.0)
        self.assertIsNone(span)

    def test_no_obstacles_keeps_base_wall_height(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            walls = _write_json(folder, "walls.json", _wall_doc())
            beams = _write_json(folder, "beams.json", _empty_beams())
            slabs = _write_json(folder, "slabs.json", _empty_slabs())
            floors = _floor_lines(folder)
            output = folder / "cut.usda"

            summary = convert_cut_walls(
                walls_path=walls,
                beams_path=beams,
                slabs_path=slabs,
                floor_lines_path=floors,
                output_path=output,
            )
            self.assertEqual(summary.segment_count, 1)
            self.assertEqual(summary.uncut_walls, 1)

            stage = Usd.Stage.Open(str(output))
            seg = self._segments(stage)[0]
            self.assertAlmostEqual(
                seg.GetAttribute("userProperties:topZCm").Get(),
                390.0,
            )
            self.assertAlmostEqual(self._translation(seg)[2], 2.1)
            self.assertEqual(
                tuple(round(v, 6) for v in self._scale(
                    stage.GetPrimAtPath(f"{seg.GetPath()}/Geometry")
                )),
                (5.0, 0.2, 3.6),
            )

    def test_segments_have_no_zero_negative_or_overlap(self) -> None:
        intervals = [
            ObstacleCapInterval(50, 120, 350, "beam", "B1"),
            ObstacleCapInterval(200, 260, 340, "beam", "B2"),
            ObstacleCapInterval(0, 500, 370, "slab", "S1"),
        ]
        segments = build_wall_segments(
            wall_length_cm=500,
            wall_bottom_z_cm=30,
            wall_base_top_z_cm=390,
            intervals=intervals,
        )
        for segment in segments:
            self.assertGreater(segment.length_cm, 0.0)
            self.assertGreater(segment.height_cm, 0.0)
        for left, right in zip(segments, segments[1:]):
            self.assertAlmostEqual(left.end_x_cm, right.start_x_cm)
            self.assertLessEqual(left.end_x_cm, right.start_x_cm + 1e-9)

    def test_usda_reopen_wall_parent_count(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            walls_doc = _wall_doc(wall_id="WALL-A")
            walls_doc["elements"].append(
                _wall_doc(
                    start=(0.0, 100.0),
                    end=(200.0, 100.0),
                    wall_id="WALL-B",
                )["elements"][0]
            )
            walls = _write_json(folder, "walls.json", walls_doc)
            beams = _write_json(folder, "beams.json", _empty_beams())
            slabs = _write_json(
                folder,
                "slabs.json",
                _slab_doc([(-50, -50), (550, -50), (550, 150), (-50, 150)]),
            )
            floors = _floor_lines(folder)
            output = folder / "cut.usda"

            summary = convert_cut_walls(
                walls_path=walls,
                beams_path=beams,
                slabs_path=slabs,
                floor_lines_path=floors,
                output_path=output,
            )
            self.assertEqual(summary.wall_count, 2)

            stage = Usd.Stage.Open(str(output))
            walls_prim = stage.GetPrimAtPath("/Building/Levels/Level_1F/Walls")
            parents = [
                child
                for child in walls_prim.GetChildren()
                if child.GetAttribute("userProperties:sourceId").IsValid()
            ]
            self.assertEqual(len(parents), 2)

    def test_failed_conversion_leaves_no_usda(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            walls = _write_json(folder, "walls.json", _wall_doc())
            bad_beams = _empty_beams()
            bad_beams["unit"] = "mm"
            beams = _write_json(folder, "beams.json", bad_beams)
            slabs = _write_json(folder, "slabs.json", _empty_slabs())
            floors = _floor_lines(folder)
            output = folder / "cut.usda"
            output.write_text("pre-existing", encoding="utf-8")

            with self.assertRaisesRegex(ConversionError, "only 'cm'"):
                convert_cut_walls(
                    walls_path=walls,
                    beams_path=beams,
                    slabs_path=slabs,
                    floor_lines_path=floors,
                    output_path=output,
                    overwrite=True,
                )
            self.assertFalse(output.exists())

    def test_cli_help_includes_required_flags(self) -> None:
        help_text = build_parser().format_help()
        self.assertIn("--walls", help_text)
        self.assertIn("--beams", help_text)
        self.assertIn("--slabs", help_text)
        self.assertIn("--floor-lines", help_text)
        self.assertIn("--output", help_text)
        self.assertIn("--overwrite", help_text)


if __name__ == "__main__":
    unittest.main()
