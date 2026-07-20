"""Batch orchestration for column, beam, slab, and cut-wall USDA conversion."""

from __future__ import annotations

from dataclasses import dataclass
import os
import re
import shutil
import uuid
from pathlib import Path
from typing import Sequence

from pxr import Sdf, Usd, UsdGeom

from .beam_converter import BeamConversionSummary, convert_beams
from .converter import ConversionError, ConversionSummary, convert_columns
from .slab_converter import SlabConversionSummary, convert_slabs
from .wall_cut_converter import WallCutConversionSummary, convert_cut_walls

_WINDOWS_ABSOLUTE_PATH = re.compile(r"^[A-Za-z]:[/\\]")
_STAGING_DIR_MARKER = ".batch-"


class BatchConversionError(ConversionError):
    """Raised when a batch conversion step fails."""

    def __init__(self, message: str, *, stage: str) -> None:
        super().__init__(message)
        self.stage = stage


@dataclass(frozen=True)
class BatchConversionSummary:
    """Summary returned after a successful batch conversion."""

    floor_name: str
    main_output_path: Path
    column_output_path: Path
    beam_output_path: Path
    slab_output_path: Path
    wall_output_path: Path
    column_count: int
    beam_count: int
    slab_count: int
    wall_parent_count: int
    wall_segment_count: int
    staging_used: bool
    published: bool


@dataclass(frozen=True)
class _BatchPaths:
    floor_name: str
    columns_json: Path
    beams_json: Path
    slabs_json: Path
    walls_json: Path
    floor_lines: Path
    columns_usda: Path
    beams_usda: Path
    slabs_usda: Path
    walls_usda: Path
    main_usda: Path
    columns_filename: str
    beams_filename: str
    slabs_filename: str
    walls_filename: str
    main_filename: str
    level_prim_path: str


def _resolve_batch_paths(
    *,
    input_dir: str | Path,
    floor_lines_path: str | Path,
    floor_name: str,
    output_dir: str | Path,
) -> _BatchPaths:
    if not isinstance(floor_name, str) or not floor_name.strip():
        raise BatchConversionError(
            "floor_name must be a non-empty string.",
            stage="paths",
        )

    floor = floor_name.strip()
    source_dir = Path(input_dir).expanduser().resolve()
    output_root = Path(output_dir).expanduser().resolve()
    floors_path = Path(floor_lines_path).expanduser().resolve()
    prefix = f"{floor}_building"

    columns_filename = f"{prefix}-columns.usda"
    beams_filename = f"{prefix}-beams.usda"
    slabs_filename = f"{prefix}-slabs.usda"
    walls_filename = f"{prefix}-walls-cut.usda"
    main_filename = f"{prefix}.usda"

    return _BatchPaths(
        floor_name=floor,
        columns_json=source_dir / f"{prefix}-columns.json",
        beams_json=source_dir / f"{prefix}-beams.json",
        slabs_json=source_dir / f"{prefix}-slabs.json",
        walls_json=source_dir / f"{prefix}-walls.json",
        floor_lines=floors_path,
        columns_usda=output_root / columns_filename,
        beams_usda=output_root / beams_filename,
        slabs_usda=output_root / slabs_filename,
        walls_usda=output_root / walls_filename,
        main_usda=output_root / main_filename,
        columns_filename=columns_filename,
        beams_filename=beams_filename,
        slabs_filename=slabs_filename,
        walls_filename=walls_filename,
        main_filename=main_filename,
        level_prim_path=f"/Building/Levels/Level_{floor}",
    )


def _required_inputs(paths: _BatchPaths) -> list[tuple[str, Path]]:
    return [
        ("columns JSON", paths.columns_json),
        ("beams JSON", paths.beams_json),
        ("slabs JSON", paths.slabs_json),
        ("walls JSON", paths.walls_json),
        ("floor-lines XLSX", paths.floor_lines),
    ]


def _ensure_inputs_exist(paths: _BatchPaths) -> None:
    for label, path in _required_inputs(paths):
        if not path.exists():
            raise BatchConversionError(
                f"Missing {label}: {path}",
                stage="paths",
            )
        if not path.is_file():
            raise BatchConversionError(
                f"Expected {label} to be a file: {path}",
                stage="paths",
            )


def _ensure_overwrite_allowed(paths: _BatchPaths, *, overwrite: bool) -> None:
    if overwrite:
        return

    existing = [
        path
        for path in (
            paths.columns_usda,
            paths.beams_usda,
            paths.slabs_usda,
            paths.walls_usda,
            paths.main_usda,
        )
        if path.exists()
    ]
    if existing:
        joined = ", ".join(str(path) for path in existing)
        raise BatchConversionError(
            "One or more output files already exist and --overwrite was not "
            f"specified: {joined}",
            stage="paths",
        )


def _create_staging_dir(output_dir: Path, floor_name: str) -> Path:
    staging_dir = output_dir / f".batch-{floor_name}-{uuid.uuid4().hex}"
    staging_dir.mkdir(parents=True, exist_ok=False)
    return staging_dir


def _cleanup_staging_dir(staging_dir: Path | None) -> None:
    if staging_dir is None or not staging_dir.exists():
        return
    shutil.rmtree(staging_dir, ignore_errors=True)


def _compose_main_stage(
    *,
    main_path: Path,
    sublayer_filenames: Sequence[str],
) -> None:
    if main_path.exists():
        main_path.unlink()

    stage = Usd.Stage.CreateNew(str(main_path))
    if stage is None:
        raise BatchConversionError(
            f"OpenUSD could not create main Stage: {main_path}",
            stage="composition",
        )

    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)

    root_layer = stage.GetRootLayer()
    root_layer.subLayerPaths = list(sublayer_filenames)
    root_layer.defaultPrim = "Building"
    root_layer.Save()


def _is_relative_asset_path(path: str) -> bool:
    if not path:
        return False
    if path.startswith("/") or path.startswith("\\"):
        return False
    if _WINDOWS_ABSOLUTE_PATH.match(path):
        return False
    if path.startswith("\\\\"):
        return False
    if _STAGING_DIR_MARKER in path:
        return False
    return True


def _validate_component_stage(path: Path, label: str) -> None:
    stage = Usd.Stage.Open(str(path))
    if stage is None:
        raise BatchConversionError(
            f"Could not open {label} component Stage: {path}",
            stage="validation",
        )


def _count_direct_children(stage: Usd.Stage, prim_path: str) -> int:
    prim = stage.GetPrimAtPath(prim_path)
    if not prim or not prim.IsValid():
        raise BatchConversionError(
            f"Missing prim in composed Stage: {prim_path}",
            stage="validation",
        )
    return len([child for child in prim.GetChildren() if child.IsValid()])


def _count_wall_segments(stage: Usd.Stage, walls_prim_path: str) -> int:
    walls_prim = stage.GetPrimAtPath(walls_prim_path)
    if not walls_prim or not walls_prim.IsValid():
        raise BatchConversionError(
            f"Missing walls scope in composed Stage: {walls_prim_path}",
            stage="validation",
        )

    segment_count = 0
    for wall_prim in walls_prim.GetChildren():
        if not wall_prim.IsValid():
            continue
        segments_path = wall_prim.GetPath().AppendChild("Segments")
        segments_prim = stage.GetPrimAtPath(segments_path)
        if not segments_prim or not segments_prim.IsValid():
            continue
        for segment_prim in segments_prim.GetChildren():
            if not segment_prim.IsValid():
                continue
            geometry_path = segment_prim.GetPath().AppendChild("Geometry")
            geometry_prim = stage.GetPrimAtPath(geometry_path)
            if geometry_prim and geometry_prim.IsValid():
                segment_count += 1
    return segment_count


def _validate_main_stage_metadata(stage: Usd.Stage) -> None:
    meters_per_unit = UsdGeom.GetStageMetersPerUnit(stage)
    if abs(meters_per_unit - 1.0) > 1e-6:
        raise BatchConversionError(
            f"Expected metersPerUnit = 1.0, got {meters_per_unit}.",
            stage="validation",
        )

    up_axis = UsdGeom.GetStageUpAxis(stage)
    if up_axis != UsdGeom.Tokens.z:
        raise BatchConversionError(
            f"Expected upAxis = Z, got {up_axis}.",
            stage="validation",
        )

    default_prim = stage.GetDefaultPrim()
    if not default_prim or not default_prim.IsValid():
        raise BatchConversionError(
            "Composed Stage is missing defaultPrim.",
            stage="validation",
        )
    if default_prim.GetPath() != Sdf.Path("/Building"):
        raise BatchConversionError(
            f"Expected defaultPrim = /Building, got {default_prim.GetPath()}.",
            stage="validation",
        )


def _validate_sublayers(
    *,
    main_path: Path,
    expected_filenames: Sequence[str],
) -> list[str]:
    root_layer = Sdf.Layer.OpenAsAnonymous(str(main_path))
    if root_layer is None:
        raise BatchConversionError(
            f"Could not open main Stage layer: {main_path}",
            stage="validation",
        )

    sublayer_paths = list(root_layer.subLayerPaths)
    if len(sublayer_paths) != 4:
        raise BatchConversionError(
            f"Expected exactly 4 sublayers, got {len(sublayer_paths)}.",
            stage="validation",
        )

    if sublayer_paths != list(expected_filenames):
        raise BatchConversionError(
            "Sublayer order does not match the required component order.",
            stage="validation",
        )

    main_dir = main_path.parent
    for sublayer_path in sublayer_paths:
        if not _is_relative_asset_path(sublayer_path):
            raise BatchConversionError(
                f"Sublayer path must be relative and must not reference "
                f"staging directories: {sublayer_path!r}",
                stage="validation",
            )
        resolved = (main_dir / sublayer_path).resolve()
        if not resolved.is_file():
            raise BatchConversionError(
                f"Sublayer path does not resolve to an existing file: "
                f"{sublayer_path}",
                stage="validation",
            )

    serialized = root_layer.ExportToString()
    if _STAGING_DIR_MARKER in serialized:
        raise BatchConversionError(
            "Main Stage contains staging directory references.",
            stage="validation",
        )

    return sublayer_paths


def _validate_composed_stage(
    *,
    main_path: Path,
    paths: _BatchPaths,
    column_summary: ConversionSummary,
    beam_summary: BeamConversionSummary,
    slab_summary: SlabConversionSummary,
    wall_summary: WallCutConversionSummary,
) -> None:
    for component_path, label in (
        (main_path.parent / paths.columns_filename, "columns"),
        (main_path.parent / paths.beams_filename, "beams"),
        (main_path.parent / paths.slabs_filename, "slabs"),
        (main_path.parent / paths.walls_filename, "walls-cut"),
    ):
        _validate_component_stage(component_path, label)

    _validate_sublayers(
        main_path=main_path,
        expected_filenames=(
            paths.columns_filename,
            paths.beams_filename,
            paths.slabs_filename,
            paths.walls_filename,
        ),
    )

    stage = Usd.Stage.Open(str(main_path))
    if stage is None:
        raise BatchConversionError(
            f"Could not open composed main Stage: {main_path}",
            stage="validation",
        )

    for prim_path in (
        "/Building",
        "/Building/Levels",
        paths.level_prim_path,
        f"{paths.level_prim_path}/Columns",
        f"{paths.level_prim_path}/Beams",
        f"{paths.level_prim_path}/Slabs",
        f"{paths.level_prim_path}/Walls",
    ):
        prim = stage.GetPrimAtPath(prim_path)
        if not prim or not prim.IsValid():
            raise BatchConversionError(
                f"Missing required prim in composed Stage: {prim_path}",
                stage="validation",
            )

    _validate_main_stage_metadata(stage)

    column_count = _count_direct_children(
        stage,
        f"{paths.level_prim_path}/Columns",
    )
    beam_count = _count_direct_children(
        stage,
        f"{paths.level_prim_path}/Beams",
    )
    slab_count = _count_direct_children(
        stage,
        f"{paths.level_prim_path}/Slabs",
    )
    wall_parent_count = _count_direct_children(
        stage,
        f"{paths.level_prim_path}/Walls",
    )
    wall_segment_count = _count_wall_segments(
        stage,
        f"{paths.level_prim_path}/Walls",
    )

    if column_count != column_summary.column_count:
        raise BatchConversionError(
            "Composed column count "
            f"{column_count} != component summary {column_summary.column_count}.",
            stage="validation",
        )
    if beam_count != beam_summary.beam_count:
        raise BatchConversionError(
            "Composed beam count "
            f"{beam_count} != component summary {beam_summary.beam_count}.",
            stage="validation",
        )
    if slab_count != slab_summary.slab_count:
        raise BatchConversionError(
            "Composed slab count "
            f"{slab_count} != component summary {slab_summary.slab_count}.",
            stage="validation",
        )
    if wall_parent_count != wall_summary.wall_count:
        raise BatchConversionError(
            "Composed wall parent count "
            f"{wall_parent_count} != component summary {wall_summary.wall_count}.",
            stage="validation",
        )
    if wall_segment_count != wall_summary.segment_count:
        raise BatchConversionError(
            "Composed wall segment count "
            f"{wall_segment_count} != component summary "
            f"{wall_summary.segment_count}.",
            stage="validation",
        )


def _publish_staged_outputs(
    *,
    staging_dir: Path,
    output_dir: Path,
    paths: _BatchPaths,
    overwrite: bool,
) -> None:
    publish_order = (
        paths.columns_filename,
        paths.beams_filename,
        paths.slabs_filename,
        paths.walls_filename,
        paths.main_filename,
    )

    backups: dict[Path, Path] = {}
    replaced: list[Path] = []

    try:
        for filename in publish_order:
            source = staging_dir / filename
            destination = output_dir / filename

            if not source.is_file():
                raise BatchConversionError(
                    f"Missing staged output for publish: {source}",
                    stage="publish",
                )

            if destination.exists():
                if not overwrite:
                    raise BatchConversionError(
                        f"Refusing to publish over existing file without "
                        f"--overwrite: {destination}",
                        stage="publish",
                    )
                backup_path = destination.with_suffix(
                    f"{destination.suffix}.batch-backup"
                )
                shutil.copy2(destination, backup_path)
                backups[destination] = backup_path

            os.replace(source, destination)
            replaced.append(destination)
    except OSError as exc:
        for destination in reversed(replaced):
            backup_path = backups.get(destination)
            if backup_path and backup_path.is_file():
                try:
                    os.replace(backup_path, destination)
                except OSError:
                    pass
        raise BatchConversionError(
            f"Failed while publishing batch outputs: {exc}",
            stage="publish",
        ) from exc
    finally:
        for backup_path in backups.values():
            if backup_path.exists():
                backup_path.unlink(missing_ok=True)


def convert_building_batch(
    *,
    input_dir: str | Path,
    floor_lines_path: str | Path,
    floor_name: str,
    output_dir: str | Path,
    overwrite: bool = False,
) -> BatchConversionSummary:
    """Convert columns, beams, slabs, and cut walls, then publish a main Stage."""

    paths = _resolve_batch_paths(
        input_dir=input_dir,
        floor_lines_path=floor_lines_path,
        floor_name=floor_name,
        output_dir=output_dir,
    )
    output_root = Path(output_dir).expanduser().resolve()
    output_root.mkdir(parents=True, exist_ok=True)

    _ensure_inputs_exist(paths)
    _ensure_overwrite_allowed(paths, overwrite=overwrite)

    staging_dir: Path | None = None
    column_summary: ConversionSummary | None = None
    beam_summary: BeamConversionSummary | None = None
    slab_summary: SlabConversionSummary | None = None
    wall_summary: WallCutConversionSummary | None = None

    try:
        staging_dir = _create_staging_dir(output_root, paths.floor_name)

        try:
            column_summary = convert_columns(
                input_path=paths.columns_json,
                output_path=staging_dir / paths.columns_filename,
                floor_lines_path=paths.floor_lines,
                overwrite=True,
            )
        except ConversionError as exc:
            raise BatchConversionError(str(exc), stage="columns") from exc

        try:
            beam_summary = convert_beams(
                input_path=paths.beams_json,
                output_path=staging_dir / paths.beams_filename,
                floor_lines_path=paths.floor_lines,
                overwrite=True,
            )
        except ConversionError as exc:
            raise BatchConversionError(str(exc), stage="beams") from exc

        try:
            slab_summary = convert_slabs(
                input_path=paths.slabs_json,
                output_path=staging_dir / paths.slabs_filename,
                floor_lines_path=paths.floor_lines,
                overwrite=True,
            )
        except ConversionError as exc:
            raise BatchConversionError(str(exc), stage="slabs") from exc

        try:
            wall_summary = convert_cut_walls(
                walls_path=paths.walls_json,
                beams_path=paths.beams_json,
                slabs_path=paths.slabs_json,
                floor_lines_path=paths.floor_lines,
                output_path=staging_dir / paths.walls_filename,
                overwrite=True,
            )
        except ConversionError as exc:
            raise BatchConversionError(str(exc), stage="wall-cut") from exc

        main_staging_path = staging_dir / paths.main_filename
        try:
            _compose_main_stage(
                main_path=main_staging_path,
                sublayer_filenames=(
                    paths.columns_filename,
                    paths.beams_filename,
                    paths.slabs_filename,
                    paths.walls_filename,
                ),
            )
        except (ConversionError, BatchConversionError) as exc:
            if isinstance(exc, BatchConversionError):
                raise
            raise BatchConversionError(str(exc), stage="composition") from exc

        try:
            assert column_summary is not None
            assert beam_summary is not None
            assert slab_summary is not None
            assert wall_summary is not None
            _validate_composed_stage(
                main_path=main_staging_path,
                paths=paths,
                column_summary=column_summary,
                beam_summary=beam_summary,
                slab_summary=slab_summary,
                wall_summary=wall_summary,
            )
        except BatchConversionError:
            raise
        except ConversionError as exc:
            raise BatchConversionError(str(exc), stage="validation") from exc

        try:
            _publish_staged_outputs(
                staging_dir=staging_dir,
                output_dir=output_root,
                paths=paths,
                overwrite=overwrite,
            )
        except (BatchConversionError, OSError) as exc:
            if isinstance(exc, BatchConversionError):
                raise
            raise BatchConversionError(str(exc), stage="publish") from exc
    except BatchConversionError:
        raise
    finally:
        _cleanup_staging_dir(staging_dir)

    return BatchConversionSummary(
        floor_name=paths.floor_name,
        main_output_path=paths.main_usda,
        column_output_path=paths.columns_usda,
        beam_output_path=paths.beams_usda,
        slab_output_path=paths.slabs_usda,
        wall_output_path=paths.walls_usda,
        column_count=column_summary.column_count,
        beam_count=beam_summary.beam_count,
        slab_count=slab_summary.slab_count,
        wall_parent_count=wall_summary.wall_count,
        wall_segment_count=wall_summary.segment_count,
        staging_used=True,
        published=True,
    )
