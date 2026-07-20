"""Convert CadToBuilding beam JSON into an OpenUSD USDA stage."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
from typing import Any, Mapping

from pxr import Gf, Sdf, Usd, UsdGeom

from .converter import ConversionError
from .floor_lines import FloorLineError, FloorLineTable, load_floor_lines


CM_TO_M = 0.01
SUPPORTED_SCHEMA_VERSION = "1.1"
SUPPORTED_INPUT_UNIT = "cm"


@dataclass(frozen=True)
class BeamHorizontal:
    """Plan geometry derived from beam endpoints, in centimetres / degrees."""

    start_x_cm: float
    start_y_cm: float
    end_x_cm: float
    end_y_cm: float
    length_cm: float
    center_x_cm: float
    center_y_cm: float
    derived_rotation_degree: float


@dataclass(frozen=True)
class BeamVertical:
    """Absolute vertical extents for one beam, in centimetres."""

    base_floor: str
    next_floor: str
    offset_cm: float
    top_z_cm: float
    bottom_z_cm: float
    center_z_cm: float


@dataclass(frozen=True)
class BeamConversionSummary:
    """Summary returned after a successful beam conversion."""

    input_path: Path
    output_path: Path
    floor_name: str
    beam_count: int
    skipped_element_count: int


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
            f"Unsupported input unit {unit!r}; beam conversion only accepts "
            "'cm'."
        )

    _require_mapping(document_mapping.get("floor"), "root.floor")
    _require_list(document_mapping.get("elements"), "root.elements")

    return document_mapping


def _load_floor_table(floor_lines_path: Path) -> FloorLineTable:
    try:
        return load_floor_lines(floor_lines_path)
    except FloorLineError as exc:
        raise ConversionError(str(exc)) from exc


def _resolve_beam_horizontal(
    *,
    source_id: str,
    geometry: Mapping[str, Any],
    element_label: str,
) -> BeamHorizontal:
    """Derive length, centre, and Z rotation from endpoints only."""

    start_x_cm = _mapping_number(
        geometry,
        "startX",
        f"{element_label}.geometry",
    )
    start_y_cm = _mapping_number(
        geometry,
        "startY",
        f"{element_label}.geometry",
    )
    end_x_cm = _mapping_number(
        geometry,
        "endX",
        f"{element_label}.geometry",
    )
    end_y_cm = _mapping_number(
        geometry,
        "endY",
        f"{element_label}.geometry",
    )

    dx = end_x_cm - start_x_cm
    dy = end_y_cm - start_y_cm
    length_cm = math.hypot(dx, dy)
    if length_cm <= 0:
        raise ConversionError(
            f"{source_id}: beam start and end points are coincident; "
            "length must be greater than 0."
        )

    return BeamHorizontal(
        start_x_cm=start_x_cm,
        start_y_cm=start_y_cm,
        end_x_cm=end_x_cm,
        end_y_cm=end_y_cm,
        length_cm=length_cm,
        center_x_cm=(start_x_cm + end_x_cm) / 2.0,
        center_y_cm=(start_y_cm + end_y_cm) / 2.0,
        derived_rotation_degree=math.degrees(math.atan2(dy, dx)),
    )


def _resolve_beam_vertical(
    *,
    source_id: str,
    floor_name: str,
    depth_cm: float,
    revit: Mapping[str, Any],
    floor_lines: FloorLineTable,
    element_label: str,
) -> BeamVertical:
    """Resolve beam top against the next floor line, then subtract depth."""

    base_floor = _optional_text(revit, "baseLevel", "").strip()
    if not base_floor:
        base_floor = floor_name

    # CadToBuilding beam JSON stores vertical offset as revit.baseOffset.
    # Positive raises the beam top above the next floor line; negative lowers it.
    # When the field is absent, offset defaults to 0.
    offset_cm = _mapping_number(
        revit,
        "baseOffset",
        f"{element_label}.revit",
        default=0.0,
    )

    try:
        next_floor = floor_lines.next_floor(base_floor)
    except FloorLineError as exc:
        raise ConversionError(f"{source_id}: {exc}") from exc

    top_z_cm = next_floor.elevation_cm + offset_cm
    bottom_z_cm = top_z_cm - depth_cm
    center_z_cm = top_z_cm - (depth_cm / 2.0)

    return BeamVertical(
        base_floor=base_floor,
        next_floor=next_floor.name,
        offset_cm=offset_cm,
        top_z_cm=top_z_cm,
        bottom_z_cm=bottom_z_cm,
        center_z_cm=center_z_cm,
    )


def convert_beams(
    input_path: str | Path,
    output_path: str | Path,
    *,
    floor_lines_path: str | Path,
    overwrite: bool = False,
) -> BeamConversionSummary:
    """Convert one CadToBuilding beam JSON file to USDA."""

    source_path = Path(input_path).expanduser().resolve()
    destination_path = Path(output_path).expanduser().resolve()
    floors_path = Path(floor_lines_path).expanduser().resolve()

    if destination_path.suffix.lower() != ".usda":
        raise ConversionError(
            "Beam conversion output must use the .usda extension."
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

        floor_identifier = _valid_identifier(floor_name, "Level")
        if not floor_identifier.lower().startswith("level_"):
            floor_identifier = f"Level_{floor_identifier}"

        floor_path = f"/Building/Levels/{floor_identifier}"
        UsdGeom.Xform.Define(stage, floor_path)

        beams_path = f"{floor_path}/Beams"
        UsdGeom.Scope.Define(stage, beams_path)

        authored_paths: set[str] = set()
        beam_count = 0
        skipped_element_count = 0

        for index, raw_element in enumerate(elements):
            element_label = f"root.elements[{index}]"
            element = _require_mapping(raw_element, element_label)

            element_type = _require_text(element, "type", element_label)
            if element_type != "Beam":
                skipped_element_count += 1
                continue

            source_id = _require_text(element, "id", element_label)
            beam_mark = _optional_text(element, "name")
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

            horizontal = _resolve_beam_horizontal(
                source_id=source_id,
                geometry=geometry,
                element_label=element_label,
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
            if width_cm <= 0:
                raise ConversionError(
                    f"{source_id}: geometry.width must be greater than 0."
                )
            if depth_cm <= 0:
                raise ConversionError(
                    f"{source_id}: geometry.depth must be greater than 0."
                )

            # JSON rotationDegree is metadata only; geometry rotation comes
            # exclusively from atan2(end - start) to avoid double rotation.
            source_rotation_degree: float | None = None
            if "rotationDegree" in geometry:
                source_rotation_degree = _mapping_number(
                    geometry,
                    "rotationDegree",
                    f"{element_label}.geometry",
                )

            vertical = _resolve_beam_vertical(
                source_id=source_id,
                floor_name=floor_name,
                depth_cm=depth_cm,
                revit=revit,
                floor_lines=floor_table,
                element_label=element_label,
            )

            center_x_m = horizontal.center_x_cm * CM_TO_M
            center_y_m = horizontal.center_y_cm * CM_TO_M
            center_z_m = vertical.center_z_cm * CM_TO_M
            length_m = horizontal.length_cm * CM_TO_M
            width_m = width_cm * CM_TO_M
            depth_m = depth_cm * CM_TO_M

            beam_identifier = _valid_identifier(source_id, "Beam")
            beam_path = f"{beams_path}/{beam_identifier}"

            if beam_path in authored_paths:
                raise ConversionError(
                    "Two source IDs resolve to the same USD Prim path: "
                    f"{beam_path}"
                )
            authored_paths.add(beam_path)

            beam_xform = UsdGeom.Xform.Define(stage, beam_path)
            beam_xform.AddTranslateOp().Set(
                Gf.Vec3d(center_x_m, center_y_m, center_z_m)
            )
            beam_xform.AddRotateZOp().Set(horizontal.derived_rotation_degree)

            beam_prim = beam_xform.GetPrim()

            _create_custom_attribute(
                beam_prim,
                "userProperties:sourceId",
                Sdf.ValueTypeNames.String,
                source_id,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:beamMark",
                Sdf.ValueTypeNames.String,
                beam_mark,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:sourceHandle",
                Sdf.ValueTypeNames.String,
                source_handle,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:sourceLayer",
                Sdf.ValueTypeNames.String,
                source_layer,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:sourceEntityType",
                Sdf.ValueTypeNames.String,
                _optional_text(metadata, "entityType"),
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:baseFloor",
                Sdf.ValueTypeNames.String,
                vertical.base_floor,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:nextFloor",
                Sdf.ValueTypeNames.String,
                vertical.next_floor,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:startXCm",
                Sdf.ValueTypeNames.Double,
                horizontal.start_x_cm,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:startYCm",
                Sdf.ValueTypeNames.Double,
                horizontal.start_y_cm,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:endXCm",
                Sdf.ValueTypeNames.Double,
                horizontal.end_x_cm,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:endYCm",
                Sdf.ValueTypeNames.Double,
                horizontal.end_y_cm,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:lengthCm",
                Sdf.ValueTypeNames.Double,
                horizontal.length_cm,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:widthCm",
                Sdf.ValueTypeNames.Double,
                width_cm,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:depthCm",
                Sdf.ValueTypeNames.Double,
                depth_cm,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:offsetCm",
                Sdf.ValueTypeNames.Double,
                vertical.offset_cm,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:bottomZCm",
                Sdf.ValueTypeNames.Double,
                vertical.bottom_z_cm,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:topZCm",
                Sdf.ValueTypeNames.Double,
                vertical.top_z_cm,
            )
            _create_custom_attribute(
                beam_prim,
                "userProperties:derivedRotationDegree",
                Sdf.ValueTypeNames.Double,
                horizontal.derived_rotation_degree,
            )
            if source_rotation_degree is not None:
                _create_custom_attribute(
                    beam_prim,
                    "userProperties:sourceRotationDegree",
                    Sdf.ValueTypeNames.Double,
                    source_rotation_degree,
                )

            geometry_path = f"{beam_path}/Geometry"
            cube = UsdGeom.Cube.Define(stage, geometry_path)
            cube.GetSizeAttr().Set(1.0)

            geometry_xformable = UsdGeom.Xformable(cube.GetPrim())
            geometry_xformable.AddScaleOp().Set(
                Gf.Vec3f(length_m, width_m, depth_m)
            )

            beam_count += 1

        if beam_count == 0:
            raise ConversionError("Input contains no Beam elements.")

        stage.GetRootLayer().Save()

        reopened_stage = Usd.Stage.Open(str(destination_path))
        if reopened_stage is None:
            raise ConversionError(
                f"Generated Stage could not be reopened: {destination_path}"
            )

        reopened_beams = reopened_stage.GetPrimAtPath(beams_path)
        if not reopened_beams.IsValid():
            raise ConversionError(
                f"Generated Stage is missing {beams_path}."
            )

        reopened_count = sum(
            1
            for child in reopened_beams.GetChildren()
            if child.GetAttribute("userProperties:sourceId").IsValid()
        )
        if reopened_count != beam_count:
            raise ConversionError(
                "Generated Stage verification failed: "
                f"expected {beam_count} beams, reopened {reopened_count}."
            )

        return BeamConversionSummary(
            input_path=source_path,
            output_path=destination_path,
            floor_name=floor_name,
            beam_count=beam_count,
            skipped_element_count=skipped_element_count,
        )

    except Exception:
        stage = None
        _remove_partial_output(destination_path)
        raise
