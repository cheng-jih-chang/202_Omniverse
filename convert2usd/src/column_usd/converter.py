"""Convert CadToBuilding column JSON into an OpenUSD USDA stage."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
from typing import Any, Mapping

from pxr import Gf, Sdf, Usd, UsdGeom

from .floor_lines import FloorLineError, FloorLineTable, load_floor_lines


CM_TO_M = 0.01
SUPPORTED_SCHEMA_VERSION = "1.0"
SUPPORTED_INPUT_UNIT = "cm"


class ConversionError(ValueError):
    """Raised when the input cannot be converted safely."""


@dataclass(frozen=True)
class ColumnVertical:
    """Resolved vertical extents for one column, in centimetres."""

    base_level: str
    top_level: str
    base_offset_cm: float
    top_offset_cm: float
    bottom_z_cm: float
    top_z_cm: float
    effective_height_cm: float
    height_source: str


@dataclass(frozen=True)
class ConversionSummary:
    """Summary returned after a successful conversion."""

    input_path: Path
    output_path: Path
    floor_name: str
    column_count: int
    skipped_element_count: int
    height_source_counts: Mapping[str, int]


def _require_mapping(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ConversionError(f"{label} must be a JSON object.")
    return value


def _require_list(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise ConversionError(f"{label} must be a JSON array.")
    return value


def _require_text(
    mapping: Mapping[str, Any],
    key: str,
    label: str,
) -> str:
    value = mapping.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ConversionError(f"{label}.{key} must be a non-empty string.")
    return value.strip()


def _optional_text(
    mapping: Mapping[str, Any],
    key: str,
    default: str = "",
) -> str:
    value = mapping.get(key, default)
    if value is None:
        return default
    if not isinstance(value, str):
        raise ConversionError(f"{key} must be a string when provided.")
    return value


def _finite_number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConversionError(f"{label} must be a number.")

    number = float(value)
    if not math.isfinite(number):
        raise ConversionError(f"{label} must be finite.")
    return number


def _mapping_number(
    mapping: Mapping[str, Any],
    key: str,
    label: str,
    *,
    default: float | None = None,
) -> float:
    if key not in mapping:
        if default is None:
            raise ConversionError(f"{label}.{key} is required.")
        return default
    return _finite_number(mapping[key], f"{label}.{key}")


def _valid_identifier(value: str, prefix: str) -> str:
    """Return a deterministic USD-safe identifier."""

    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", value.strip())
    cleaned = re.sub(r"_+", "_", cleaned)

    if not cleaned:
        cleaned = prefix
    if cleaned[0].isdigit():
        cleaned = f"{prefix}_{cleaned}"
    return cleaned


def _create_custom_attribute(
    prim: Usd.Prim,
    name: str,
    type_name: Sdf.ValueTypeName,
    value: Any,
) -> None:
    attribute = prim.CreateAttribute(name, type_name, custom=True)
    if not attribute.Set(value):
        raise ConversionError(
            f"Failed to author attribute {name} on {prim.GetPath()}."
        )


def _remove_partial_output(output_path: Path) -> None:
    """Remove an output file left behind by a failed conversion."""

    try:
        output_path.unlink(missing_ok=True)
    except OSError as exc:
        raise ConversionError(
            "Conversion failed and the partial output could not be "
            f"removed: {output_path}: {exc}"
        ) from exc


def _load_document(input_path: Path) -> Mapping[str, Any]:
    if not input_path.is_file():
        raise ConversionError(f"Input file does not exist: {input_path}")

    try:
        with input_path.open("r", encoding="utf-8") as stream:
            document = json.load(stream)
    except json.JSONDecodeError as exc:
        raise ConversionError(
            f"Input is not valid JSON: {exc.msg} at line {exc.lineno}."
        ) from exc
    except OSError as exc:
        raise ConversionError(f"Unable to read input file: {exc}") from exc

    document_mapping = _require_mapping(document, "root")

    schema_version = _require_text(
        document_mapping,
        "schemaVersion",
        "root",
    )
    if schema_version != SUPPORTED_SCHEMA_VERSION:
        raise ConversionError(
            "Unsupported schemaVersion "
            f"{schema_version!r}; expected {SUPPORTED_SCHEMA_VERSION!r}."
        )

    unit = _require_text(document_mapping, "unit", "root")
    if unit.lower() != SUPPORTED_INPUT_UNIT:
        raise ConversionError(
            f"Unsupported input unit {unit!r}; Phase 1 only accepts 'cm'."
        )

    _require_mapping(document_mapping.get("floor"), "root.floor")
    _require_list(document_mapping.get("elements"), "root.elements")

    return document_mapping


def _load_floor_table(floor_lines_path: Path) -> FloorLineTable:
    try:
        return load_floor_lines(floor_lines_path)
    except FloorLineError as exc:
        raise ConversionError(str(exc)) from exc


def _resolve_column_vertical(
    *,
    source_id: str,
    floor_name: str,
    geometry_height_cm: float,
    revit: Mapping[str, Any],
    floor_lines: FloorLineTable,
    element_label: str,
) -> ColumnVertical:
    """Resolve absolute bottom/top elevations from floor lines and Revit data."""

    base_level = _optional_text(revit, "baseLevel", "").strip()
    if not base_level:
        base_level = floor_name

    top_level = _optional_text(revit, "topLevel", "").strip()
    base_offset_cm = _mapping_number(
        revit,
        "baseOffset",
        f"{element_label}.revit",
        default=0.0,
    )
    top_offset_cm = _mapping_number(
        revit,
        "topOffset",
        f"{element_label}.revit",
        default=0.0,
    )

    try:
        bottom_z_cm = floor_lines.elevation_cm(base_level) + base_offset_cm
    except FloorLineError as exc:
        raise ConversionError(f"{source_id}: {exc}") from exc

    authored_top_level = top_level

    if top_level:
        try:
            top_z_cm = floor_lines.elevation_cm(top_level) + top_offset_cm
        except FloorLineError as exc:
            raise ConversionError(f"{source_id}: {exc}") from exc
        height_source = "topLevel"
    elif geometry_height_cm > 0:
        top_z_cm = bottom_z_cm + geometry_height_cm
        height_source = "geometryHeight"
    elif geometry_height_cm < 0:
        raise ConversionError(
            f"{source_id}: geometry.height cannot be negative."
        )
    else:
        try:
            next_floor = floor_lines.next_floor(base_level)
        except FloorLineError as exc:
            raise ConversionError(f"{source_id}: {exc}") from exc
        top_z_cm = next_floor.elevation_cm + top_offset_cm
        height_source = "nextFloor"
        authored_top_level = next_floor.name

    if top_z_cm <= bottom_z_cm:
        raise ConversionError(
            f"{source_id}: resolved top elevation "
            f"({top_z_cm:g} cm) must be greater than bottom elevation "
            f"({bottom_z_cm:g} cm)."
        )

    effective_height_cm = top_z_cm - bottom_z_cm
    return ColumnVertical(
        base_level=base_level,
        top_level=authored_top_level,
        base_offset_cm=base_offset_cm,
        top_offset_cm=top_offset_cm,
        bottom_z_cm=bottom_z_cm,
        top_z_cm=top_z_cm,
        effective_height_cm=effective_height_cm,
        height_source=height_source,
    )


def convert_columns(
    input_path: str | Path,
    output_path: str | Path,
    *,
    floor_lines_path: str | Path,
    overwrite: bool = False,
) -> ConversionSummary:
    """Convert one CadToBuilding column JSON file to USDA."""

    source_path = Path(input_path).expanduser().resolve()
    destination_path = Path(output_path).expanduser().resolve()
    floors_path = Path(floor_lines_path).expanduser().resolve()

    if destination_path.suffix.lower() != ".usda":
        raise ConversionError(
            "Phase 1 output must use the .usda extension."
        )

    if destination_path.exists():
        if not overwrite:
            raise ConversionError(
                f"Output already exists: {destination_path}. "
                "Use --overwrite to replace it."
            )
        if not destination_path.is_file():
            raise ConversionError(
                f"Output path exists but is not a file: {destination_path}"
            )
        destination_path.unlink()

    document = _load_document(source_path)
    floor_table = _load_floor_table(floors_path)
    floor = _require_mapping(document["floor"], "root.floor")
    floor_name = _require_text(floor, "name", "root.floor")
    elements = _require_list(document["elements"], "root.elements")

    destination_path.parent.mkdir(parents=True, exist_ok=True)

    stage: Usd.Stage | None = None

    try:
        stage = Usd.Stage.CreateNew(str(destination_path))
        if stage is None:
            raise ConversionError(
                f"OpenUSD could not create Stage: {destination_path}"
            )

        UsdGeom.SetStageMetersPerUnit(stage, 1.0)
        UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)

        building = UsdGeom.Xform.Define(stage, "/Building")
        if not building:
            raise ConversionError("Failed to create /Building.")
        stage.SetDefaultPrim(building.GetPrim())

        UsdGeom.Scope.Define(stage, "/Building/Levels")

        floor_identifier = _valid_identifier(
            floor_name,
            "Level",
        )

        if not floor_identifier.lower().startswith("level_"):
            floor_identifier = f"Level_{floor_identifier}"

        floor_path = f"/Building/Levels/{floor_identifier}"
        UsdGeom.Xform.Define(stage, floor_path)

        columns_path = f"{floor_path}/Columns"
        UsdGeom.Scope.Define(stage, columns_path)

        authored_paths: set[str] = set()
        column_count = 0
        skipped_element_count = 0
        height_source_counts: Counter[str] = Counter()

        for index, raw_element in enumerate(elements):
            element_label = f"root.elements[{index}]"
            element = _require_mapping(raw_element, element_label)

            element_type = _require_text(element, "type", element_label)
            if element_type != "Column":
                skipped_element_count += 1
                continue

            source_id = _require_text(element, "id", element_label)
            column_mark = _optional_text(element, "name")
            source_handle = _optional_text(element, "sourceHandle")
            source_layer = _optional_text(element, "sourceLayer")

            geometry = _require_mapping(
                element.get("geometry"),
                f"{element_label}.geometry",
            )
            revit = _require_mapping(
                element.get("revit", {}),
                f"{element_label}.revit",
            )
            metadata = _require_mapping(
                element.get("metadata", {}),
                f"{element_label}.metadata",
            )

            center_x_cm = _mapping_number(
                geometry,
                "centerX",
                f"{element_label}.geometry",
            )
            center_y_cm = _mapping_number(
                geometry,
                "centerY",
                f"{element_label}.geometry",
            )
            width_cm = _mapping_number(
                geometry,
                "width",
                f"{element_label}.geometry",
            )
            depth_cm = _mapping_number(
                geometry,
                "depth",
                f"{element_label}.geometry",
            )
            rotation_degree = _mapping_number(
                geometry,
                "rotationDegree",
                f"{element_label}.geometry",
                default=0.0,
            )
            source_height_cm = _mapping_number(
                geometry,
                "height",
                f"{element_label}.geometry",
                default=0.0,
            )

            if width_cm <= 0:
                raise ConversionError(
                    f"{source_id}: geometry.width must be greater than 0."
                )
            if depth_cm <= 0:
                raise ConversionError(
                    f"{source_id}: geometry.depth must be greater than 0."
                )

            vertical = _resolve_column_vertical(
                source_id=source_id,
                floor_name=floor_name,
                geometry_height_cm=source_height_cm,
                revit=revit,
                floor_lines=floor_table,
                element_label=element_label,
            )
            height_source_counts[vertical.height_source] += 1

            center_x_m = center_x_cm * CM_TO_M
            center_y_m = center_y_cm * CM_TO_M
            width_m = width_cm * CM_TO_M
            depth_m = depth_cm * CM_TO_M
            height_m = vertical.effective_height_cm * CM_TO_M
            center_z_m = (
                (vertical.bottom_z_cm + vertical.top_z_cm) / 2.0
            ) * CM_TO_M

            column_identifier = _valid_identifier(source_id, "Column")
            column_path = f"{columns_path}/{column_identifier}"

            if column_path in authored_paths:
                raise ConversionError(
                    "Two source IDs resolve to the same USD Prim path: "
                    f"{column_path}"
                )
            authored_paths.add(column_path)

            column_xform = UsdGeom.Xform.Define(stage, column_path)
            column_xform.AddTranslateOp().Set(
                Gf.Vec3d(center_x_m, center_y_m, center_z_m)
            )
            column_xform.AddRotateZOp().Set(rotation_degree)

            column_prim = column_xform.GetPrim()

            _create_custom_attribute(
                column_prim,
                "userProperties:sourceId",
                Sdf.ValueTypeNames.String,
                source_id,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:columnMark",
                Sdf.ValueTypeNames.String,
                column_mark,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:sourceHandle",
                Sdf.ValueTypeNames.String,
                source_handle,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:sourceLayer",
                Sdf.ValueTypeNames.String,
                source_layer,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:sourceEntityType",
                Sdf.ValueTypeNames.String,
                _optional_text(metadata, "entityType"),
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:baseLevel",
                Sdf.ValueTypeNames.String,
                vertical.base_level,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:topLevel",
                Sdf.ValueTypeNames.String,
                vertical.top_level,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:revitCategory",
                Sdf.ValueTypeNames.String,
                _optional_text(revit, "category"),
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:comments",
                Sdf.ValueTypeNames.String,
                _optional_text(revit, "comments"),
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:sourceUnit",
                Sdf.ValueTypeNames.String,
                SUPPORTED_INPUT_UNIT,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:widthCm",
                Sdf.ValueTypeNames.Double,
                width_cm,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:depthCm",
                Sdf.ValueTypeNames.Double,
                depth_cm,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:baseOffsetCm",
                Sdf.ValueTypeNames.Double,
                vertical.base_offset_cm,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:topOffsetCm",
                Sdf.ValueTypeNames.Double,
                vertical.top_offset_cm,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:bottomZCm",
                Sdf.ValueTypeNames.Double,
                vertical.bottom_z_cm,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:topZCm",
                Sdf.ValueTypeNames.Double,
                vertical.top_z_cm,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:effectiveHeightCm",
                Sdf.ValueTypeNames.Double,
                vertical.effective_height_cm,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:heightSource",
                Sdf.ValueTypeNames.String,
                vertical.height_source,
            )
            _create_custom_attribute(
                column_prim,
                "userProperties:rotationDegree",
                Sdf.ValueTypeNames.Double,
                rotation_degree,
            )

            geometry_path = f"{column_path}/Geometry"
            cube = UsdGeom.Cube.Define(stage, geometry_path)
            cube.GetSizeAttr().Set(1.0)

            geometry_xformable = UsdGeom.Xformable(cube.GetPrim())
            geometry_xformable.AddScaleOp().Set(
                Gf.Vec3f(width_m, depth_m, height_m)
            )

            column_count += 1

        if column_count == 0:
            raise ConversionError("Input contains no Column elements.")

        stage.GetRootLayer().Save()

        reopened_stage = Usd.Stage.Open(str(destination_path))
        if reopened_stage is None:
            raise ConversionError(
                f"Generated Stage could not be reopened: {destination_path}"
            )

        reopened_columns = reopened_stage.GetPrimAtPath(columns_path)
        if not reopened_columns.IsValid():
            raise ConversionError(
                f"Generated Stage is missing {columns_path}."
            )

        reopened_count = sum(
            1
            for child in reopened_columns.GetChildren()
            if child.GetAttribute("userProperties:sourceId").IsValid()
        )
        if reopened_count != column_count:
            raise ConversionError(
                "Generated Stage verification failed: "
                f"expected {column_count} columns, reopened {reopened_count}."
            )

        return ConversionSummary(
            input_path=source_path,
            output_path=destination_path,
            floor_name=floor_name,
            column_count=column_count,
            skipped_element_count=skipped_element_count,
            height_source_counts=dict(height_source_counts),
        )

    except Exception:
        stage = None
        _remove_partial_output(destination_path)
        raise
