"""Cut wall tops against overlapping beam and slab footprints."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

from pxr import Gf, Sdf, Usd, UsdGeom

from .beam_converter import SUPPORTED_SCHEMA_VERSION as BEAM_SCHEMA_VERSION
from .converter import ConversionError
from .floor_lines import FloorLineError, FloorLineTable, load_floor_lines
from .geometry2d import (
    GEOM_EPSILON_CM,
    beam_rectangle_corners,
    local_to_world,
    merge_x_intervals,
    overlap_x_interval,
    unique_breakpoints,
    wall_axes,
    world_to_local,
)
from .slab_converter import (
    Point2,
    SUPPORTED_SCHEMA_VERSION as SLAB_SCHEMA_VERSION,
    _triangulate_ear_clipping,
    normalize_boundary,
)
from .wall_converter import (
    SUPPORTED_SCHEMA_VERSION as WALL_SCHEMA_VERSION,
    WallHorizontal,
    _resolve_wall_horizontal,
    _resolve_wall_vertical,
)


CM_TO_M = 0.01
SUPPORTED_INPUT_UNIT = "cm"


@dataclass(frozen=True)
class ObstacleCapInterval:
    """One obstacle coverage interval along a wall local-X axis."""

    start_x_cm: float
    end_x_cm: float
    cap_z_cm: float
    source_type: str
    source_id: str


@dataclass(frozen=True)
class WallSegmentPlan:
    """One authored wall segment after cutting and merging."""

    start_x_cm: float
    end_x_cm: float
    bottom_z_cm: float
    top_z_cm: float
    cap_source_type: str
    cap_source_ids: tuple[str, ...]

    @property
    def length_cm(self) -> float:
        return self.end_x_cm - self.start_x_cm

    @property
    def height_cm(self) -> float:
        return self.top_z_cm - self.bottom_z_cm

    @property
    def center_z_cm(self) -> float:
        return (self.bottom_z_cm + self.top_z_cm) / 2.0


@dataclass(frozen=True)
class LoadedBeam:
    source_id: str
    corners: tuple[Point2, ...]
    bottom_z_cm: float
    base_floor: str


@dataclass(frozen=True)
class LoadedSlab:
    source_id: str
    triangles: tuple[tuple[Point2, Point2, Point2], ...]
    bottom_z_cm: float
    base_floor: str


@dataclass(frozen=True)
class WallCutConversionSummary:
    """Summary returned after a successful cut-wall conversion."""

    walls_path: Path
    beams_path: Path
    slabs_path: Path
    output_path: Path
    floor_name: str
    wall_count: int
    segment_count: int
    walls_cut_by_slabs: int
    walls_cut_by_beams: int
    uncut_walls: int
    skipped_wall_elements: int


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
    try:
        output_path.unlink(missing_ok=True)
    except OSError as exc:
        raise ConversionError(
            "Conversion failed and the partial output could not be "
            f"removed: {output_path}: {exc}"
        ) from exc


def _load_json_document(
    input_path: Path,
    *,
    expected_schema: str,
    kind: str,
) -> Mapping[str, Any]:
    if not input_path.is_file():
        raise ConversionError(f"{kind} file does not exist: {input_path}")

    try:
        with input_path.open("r", encoding="utf-8") as stream:
            document = json.load(stream)
    except json.JSONDecodeError as exc:
        raise ConversionError(
            f"{kind} is not valid JSON: {exc.msg} at line {exc.lineno}."
        ) from exc
    except OSError as exc:
        raise ConversionError(f"Unable to read {kind} file: {exc}") from exc

    document_mapping = _require_mapping(document, f"{kind} root")
    schema_version = _require_text(document_mapping, "schemaVersion", f"{kind} root")
    if schema_version != expected_schema:
        raise ConversionError(
            f"Unsupported {kind} schemaVersion {schema_version!r}; "
            f"expected {expected_schema!r}."
        )

    unit = _require_text(document_mapping, "unit", f"{kind} root")
    if unit.lower() != SUPPORTED_INPUT_UNIT:
        raise ConversionError(
            f"Unsupported {kind} unit {unit!r}; only 'cm' is accepted."
        )

    _require_mapping(document_mapping.get("floor"), f"{kind} root.floor")
    _require_list(document_mapping.get("elements"), f"{kind} root.elements")
    return document_mapping


def _load_floor_table(floor_lines_path: Path) -> FloorLineTable:
    try:
        return load_floor_lines(floor_lines_path)
    except FloorLineError as exc:
        raise ConversionError(str(exc)) from exc


def _member_bottom_z(
    *,
    source_id: str,
    floor_name: str,
    depth_or_thickness_cm: float,
    revit: Mapping[str, Any],
    floor_lines: FloorLineTable,
    element_label: str,
) -> tuple[str, float]:
    """Resolve beam/slab bottom using Phase 3/4 next-floor top alignment."""

    base_floor = _optional_text(revit, "baseLevel", "").strip() or floor_name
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
    bottom_z_cm = top_z_cm - depth_or_thickness_cm
    return base_floor, bottom_z_cm


def _load_beams(
    document: Mapping[str, Any],
    *,
    floor_lines: FloorLineTable,
) -> list[LoadedBeam]:
    floor = _require_mapping(document["floor"], "beam root.floor")
    floor_name = _require_text(floor, "name", "beam root.floor")
    elements = _require_list(document["elements"], "beam root.elements")
    beams: list[LoadedBeam] = []

    for index, raw_element in enumerate(elements):
        label = f"beam root.elements[{index}]"
        element = _require_mapping(raw_element, label)
        if _require_text(element, "type", label) != "Beam":
            continue

        source_id = _require_text(element, "id", label)
        geometry = _require_mapping(element.get("geometry"), f"{label}.geometry")
        revit = _require_mapping(element.get("revit", {}), f"{label}.revit")

        start_x = _mapping_number(geometry, "startX", f"{label}.geometry")
        start_y = _mapping_number(geometry, "startY", f"{label}.geometry")
        end_x = _mapping_number(geometry, "endX", f"{label}.geometry")
        end_y = _mapping_number(geometry, "endY", f"{label}.geometry")
        width = _mapping_number(geometry, "width", f"{label}.geometry")
        depth = _mapping_number(geometry, "depth", f"{label}.geometry")
        if width <= 0:
            raise ConversionError(f"{source_id}: geometry.width must be > 0.")
        if depth <= 0:
            raise ConversionError(f"{source_id}: geometry.depth must be > 0.")

        try:
            corners = beam_rectangle_corners(start_x, start_y, end_x, end_y, width)
        except ValueError as exc:
            raise ConversionError(f"{source_id}: {exc}") from exc

        base_floor, bottom_z = _member_bottom_z(
            source_id=source_id,
            floor_name=floor_name,
            depth_or_thickness_cm=depth,
            revit=revit,
            floor_lines=floor_lines,
            element_label=label,
        )
        beams.append(
            LoadedBeam(
                source_id=source_id,
                corners=tuple(corners),
                bottom_z_cm=bottom_z,
                base_floor=base_floor,
            )
        )

    return beams


def _load_slabs(
    document: Mapping[str, Any],
    *,
    floor_lines: FloorLineTable,
) -> list[LoadedSlab]:
    floor = _require_mapping(document["floor"], "slab root.floor")
    floor_name = _require_text(floor, "name", "slab root.floor")
    elements = _require_list(document["elements"], "slab root.elements")
    slabs: list[LoadedSlab] = []

    for index, raw_element in enumerate(elements):
        label = f"slab root.elements[{index}]"
        element = _require_mapping(raw_element, label)
        if _require_text(element, "type", label) != "Slab":
            continue

        source_id = _require_text(element, "id", label)
        geometry = _require_mapping(element.get("geometry"), f"{label}.geometry")
        revit = _require_mapping(element.get("revit", {}), f"{label}.revit")

        openings = geometry.get("openings", [])
        if openings:
            raise ConversionError(
                f"{source_id}: slab openings are not supported in Phase 6."
            )

        thickness = _mapping_number(geometry, "thickness", f"{label}.geometry")
        if thickness <= 0:
            raise ConversionError(
                f"{source_id}: geometry.thickness must be greater than 0."
            )

        boundary = _require_list(
            geometry.get("boundary"),
            f"{label}.geometry.boundary",
        )
        points = normalize_boundary(
            boundary,
            source_id=source_id,
            label=f"{label}.geometry.boundary",
        )
        triangles_idx = _triangulate_ear_clipping(points, source_id=source_id)
        triangles = tuple(
            (points[a], points[b], points[c]) for a, b, c in triangles_idx
        )

        base_floor, bottom_z = _member_bottom_z(
            source_id=source_id,
            floor_name=floor_name,
            depth_or_thickness_cm=thickness,
            revit=revit,
            floor_lines=floor_lines,
            element_label=label,
        )
        slabs.append(
            LoadedSlab(
                source_id=source_id,
                triangles=triangles,
                bottom_z_cm=bottom_z,
                base_floor=base_floor,
            )
        )

    return slabs


def _polygon_to_local(
    polygon: Sequence[Point2],
    *,
    origin_x: float,
    origin_y: float,
    ux: float,
    uy: float,
    px: float,
    py: float,
) -> list[Point2]:
    return [
        world_to_local(
            point.x,
            point.y,
            origin_x=origin_x,
            origin_y=origin_y,
            ux=ux,
            uy=uy,
            px=px,
            py=py,
        )
        for point in polygon
    ]


def _collect_wall_cap_intervals(
    *,
    horizontal: WallHorizontal,
    thickness_cm: float,
    wall_bottom_z_cm: float,
    wall_base_top_z_cm: float,
    beams: Sequence[LoadedBeam],
    slabs: Sequence[LoadedSlab],
) -> list[ObstacleCapInterval]:
    length, ux, uy, px, py = wall_axes(
        horizontal.start_x_cm,
        horizontal.start_y_cm,
        horizontal.end_x_cm,
        horizontal.end_y_cm,
    )
    intervals: list[ObstacleCapInterval] = []

    def maybe_add(
        local_poly: Sequence[Point2],
        *,
        cap_z: float,
        source_type: str,
        source_id: str,
    ) -> None:
        # Obstacles at or below the wall bottom cannot form a valid top cap.
        if cap_z <= wall_bottom_z_cm + GEOM_EPSILON_CM:
            return
        # Obstacles at or above the uncut wall top cannot lower the wall.
        if cap_z >= wall_base_top_z_cm - GEOM_EPSILON_CM:
            return

        span = overlap_x_interval(
            local_poly,
            wall_length=length,
            wall_thickness=thickness_cm,
        )
        if span is None:
            return
        start_x, end_x = span
        intervals.append(
            ObstacleCapInterval(
                start_x_cm=start_x,
                end_x_cm=end_x,
                cap_z_cm=cap_z,
                source_type=source_type,
                source_id=source_id,
            )
        )

    for beam in beams:
        local = _polygon_to_local(
            beam.corners,
            origin_x=horizontal.start_x_cm,
            origin_y=horizontal.start_y_cm,
            ux=ux,
            uy=uy,
            px=px,
            py=py,
        )
        maybe_add(
            local,
            cap_z=beam.bottom_z_cm,
            source_type="beam",
            source_id=beam.source_id,
        )

    for slab in slabs:
        # Concave slabs are handled triangle-by-triangle against the convex
        # wall footprint so footprint clipping stays exact.
        slab_spans: list[tuple[float, float]] = []
        for triangle in slab.triangles:
            local = _polygon_to_local(
                triangle,
                origin_x=horizontal.start_x_cm,
                origin_y=horizontal.start_y_cm,
                ux=ux,
                uy=uy,
                px=px,
                py=py,
            )
            span = overlap_x_interval(
                local,
                wall_length=length,
                wall_thickness=thickness_cm,
            )
            if span is not None:
                slab_spans.append(span)

        if not slab_spans:
            continue
        if slab.bottom_z_cm <= wall_bottom_z_cm + GEOM_EPSILON_CM:
            continue
        if slab.bottom_z_cm >= wall_base_top_z_cm - GEOM_EPSILON_CM:
            continue

        # Merge triangle coverage so one slab yields one logical interval set.
        for start_x, end_x in merge_x_intervals(slab_spans):
            intervals.append(
                ObstacleCapInterval(
                    start_x_cm=start_x,
                    end_x_cm=end_x,
                    cap_z_cm=slab.bottom_z_cm,
                    source_type="slab",
                    source_id=slab.source_id,
                )
            )

    return intervals


def _cap_source_type(types: set[str]) -> str:
    obstacle_types = {item for item in types if item in {"beam", "slab"}}
    if not obstacle_types:
        return "nextFloor"
    if obstacle_types == {"slab"}:
        return "slab"
    if obstacle_types == {"beam"}:
        return "beam"
    return "beam+slab"


def build_wall_segments(
    *,
    wall_length_cm: float,
    wall_bottom_z_cm: float,
    wall_base_top_z_cm: float,
    intervals: Sequence[ObstacleCapInterval],
) -> list[WallSegmentPlan]:
    """Split one wall into merged segments using obstacle cap intervals."""

    if wall_length_cm <= GEOM_EPSILON_CM:
        raise ConversionError("Wall length must be greater than 0.")
    if wall_base_top_z_cm <= wall_bottom_z_cm:
        raise ConversionError("Wall base top must be above wall bottom.")

    breakpoints = unique_breakpoints(
        [0.0, wall_length_cm]
        + [item.start_x_cm for item in intervals]
        + [item.end_x_cm for item in intervals]
    )

    raw: list[WallSegmentPlan] = []
    for index in range(len(breakpoints) - 1):
        start_x = breakpoints[index]
        end_x = breakpoints[index + 1]
        if end_x - start_x <= GEOM_EPSILON_CM:
            continue

        mid_x = (start_x + end_x) / 2.0
        active = [
            item
            for item in intervals
            if item.start_x_cm - GEOM_EPSILON_CM
            <= mid_x
            <= item.end_x_cm + GEOM_EPSILON_CM
        ]

        candidates: list[tuple[float, str, str]] = [
            (wall_base_top_z_cm, "nextFloor", "")
        ]
        candidates.extend(
            (item.cap_z_cm, item.source_type, item.source_id) for item in active
        )
        top_z = min(cap for cap, _, _ in candidates)
        winners = [
            (cap, source_type, source_id)
            for cap, source_type, source_id in candidates
            if abs(cap - top_z) <= GEOM_EPSILON_CM
        ]
        if top_z <= wall_bottom_z_cm + GEOM_EPSILON_CM:
            raise ConversionError(
                "Resolved wall segment top must be greater than wall bottom."
            )

        source_ids = tuple(
            sorted({source_id for _, _, source_id in winners if source_id})
        )
        cap_type = _cap_source_type({source_type for _, source_type, _ in winners})
        raw.append(
            WallSegmentPlan(
                start_x_cm=start_x,
                end_x_cm=end_x,
                bottom_z_cm=wall_bottom_z_cm,
                top_z_cm=top_z,
                cap_source_type=cap_type,
                cap_source_ids=source_ids,
            )
        )

    if not raw:
        raise ConversionError("Wall segmentation produced no segments.")

    merged: list[WallSegmentPlan] = [raw[0]]
    for segment in raw[1:]:
        previous = merged[-1]
        same_top = abs(previous.top_z_cm - segment.top_z_cm) <= GEOM_EPSILON_CM
        same_type = previous.cap_source_type == segment.cap_source_type
        same_ids = previous.cap_source_ids == segment.cap_source_ids
        contiguous = abs(previous.end_x_cm - segment.start_x_cm) <= GEOM_EPSILON_CM
        if same_top and same_type and same_ids and contiguous:
            merged[-1] = WallSegmentPlan(
                start_x_cm=previous.start_x_cm,
                end_x_cm=segment.end_x_cm,
                bottom_z_cm=previous.bottom_z_cm,
                top_z_cm=previous.top_z_cm,
                cap_source_type=previous.cap_source_type,
                cap_source_ids=previous.cap_source_ids,
            )
        else:
            merged.append(segment)

    # Coverage invariants.
    if abs(merged[0].start_x_cm) > GEOM_EPSILON_CM:
        raise ConversionError("Wall segments must start at local X = 0.")
    if abs(merged[-1].end_x_cm - wall_length_cm) > GEOM_EPSILON_CM:
        raise ConversionError("Wall segments must end at wall length.")
    for index in range(len(merged) - 1):
        if abs(merged[index].end_x_cm - merged[index + 1].start_x_cm) > GEOM_EPSILON_CM:
            raise ConversionError("Wall segments must be contiguous without gaps.")
        if merged[index].end_x_cm > merged[index + 1].start_x_cm + GEOM_EPSILON_CM:
            raise ConversionError("Wall segments must not overlap.")
    for segment in merged:
        if segment.length_cm <= GEOM_EPSILON_CM:
            raise ConversionError("Wall segments must have positive length.")
        if segment.height_cm <= GEOM_EPSILON_CM:
            raise ConversionError("Wall segments must have positive height.")

    return merged


def convert_cut_walls(
    *,
    walls_path: str | Path,
    beams_path: str | Path,
    slabs_path: str | Path,
    floor_lines_path: str | Path,
    output_path: str | Path,
    overwrite: bool = False,
) -> WallCutConversionSummary:
    """Convert walls with beam/slab top cutting into a USDA stage."""

    walls_source = Path(walls_path).expanduser().resolve()
    beams_source = Path(beams_path).expanduser().resolve()
    slabs_source = Path(slabs_path).expanduser().resolve()
    floors_path = Path(floor_lines_path).expanduser().resolve()
    destination_path = Path(output_path).expanduser().resolve()

    if destination_path.suffix.lower() != ".usda":
        raise ConversionError(
            "Cut-wall conversion output must use the .usda extension."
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

    wall_document = _load_json_document(
        walls_source,
        expected_schema=WALL_SCHEMA_VERSION,
        kind="wall",
    )
    beam_document = _load_json_document(
        beams_source,
        expected_schema=BEAM_SCHEMA_VERSION,
        kind="beam",
    )
    slab_document = _load_json_document(
        slabs_source,
        expected_schema=SLAB_SCHEMA_VERSION,
        kind="slab",
    )
    floor_table = _load_floor_table(floors_path)

    wall_floor = _require_mapping(wall_document["floor"], "wall root.floor")
    floor_name = _require_text(wall_floor, "name", "wall root.floor")
    wall_elements = _require_list(wall_document["elements"], "wall root.elements")

    beams = _load_beams(beam_document, floor_lines=floor_table)
    slabs = _load_slabs(slab_document, floor_lines=floor_table)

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
        walls_scope_path = f"{floor_path}/Walls"
        UsdGeom.Scope.Define(stage, walls_scope_path)

        authored_paths: set[str] = set()
        wall_count = 0
        segment_count = 0
        skipped_wall_elements = 0
        walls_cut_by_slabs = 0
        walls_cut_by_beams = 0
        uncut_walls = 0

        for index, raw_element in enumerate(wall_elements):
            element_label = f"wall root.elements[{index}]"
            element = _require_mapping(raw_element, element_label)
            element_type = _require_text(element, "type", element_label)
            if element_type != "Wall":
                skipped_wall_elements += 1
                continue

            source_id = _require_text(element, "id", element_label)
            wall_mark = _optional_text(element, "name")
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

            horizontal = _resolve_wall_horizontal(
                source_id=source_id,
                geometry=geometry,
                element_label=element_label,
            )
            thickness_cm = _mapping_number(
                geometry,
                "thickness",
                f"{element_label}.geometry",
            )
            if thickness_cm <= 0:
                raise ConversionError(
                    f"{source_id}: geometry.thickness must be greater than 0."
                )
            source_height_cm = _mapping_number(
                geometry,
                "height",
                f"{element_label}.geometry",
                default=0.0,
            )
            vertical = _resolve_wall_vertical(
                source_id=source_id,
                floor_name=floor_name,
                geometry_height_cm=source_height_cm,
                revit=revit,
                floor_lines=floor_table,
                element_label=element_label,
            )

            length, ux, uy, px, py = wall_axes(
                horizontal.start_x_cm,
                horizontal.start_y_cm,
                horizontal.end_x_cm,
                horizontal.end_y_cm,
            )

            intervals = _collect_wall_cap_intervals(
                horizontal=horizontal,
                thickness_cm=thickness_cm,
                wall_bottom_z_cm=vertical.bottom_z_cm,
                wall_base_top_z_cm=vertical.top_z_cm,
                beams=beams,
                slabs=slabs,
            )
            segments = build_wall_segments(
                wall_length_cm=length,
                wall_bottom_z_cm=vertical.bottom_z_cm,
                wall_base_top_z_cm=vertical.top_z_cm,
                intervals=intervals,
            )

            has_slab_cut = any(
                segment.cap_source_type in {"slab", "beam+slab"}
                for segment in segments
            )
            has_beam_cut = any(
                segment.cap_source_type in {"beam", "beam+slab"}
                for segment in segments
            )
            if has_slab_cut:
                walls_cut_by_slabs += 1
            if has_beam_cut:
                walls_cut_by_beams += 1
            if not has_slab_cut and not has_beam_cut:
                uncut_walls += 1

            wall_identifier = _valid_identifier(source_id, "Wall")
            wall_path = f"{walls_scope_path}/{wall_identifier}"
            if wall_path in authored_paths:
                raise ConversionError(
                    "Two source IDs resolve to the same USD Prim path: "
                    f"{wall_path}"
                )
            authored_paths.add(wall_path)

            wall_xform = UsdGeom.Xform.Define(stage, wall_path)
            wall_prim = wall_xform.GetPrim()
            _create_custom_attribute(
                wall_prim,
                "userProperties:sourceId",
                Sdf.ValueTypeNames.String,
                source_id,
            )
            _create_custom_attribute(
                wall_prim,
                "userProperties:wallMark",
                Sdf.ValueTypeNames.String,
                wall_mark,
            )
            _create_custom_attribute(
                wall_prim,
                "userProperties:sourceHandle",
                Sdf.ValueTypeNames.String,
                source_handle,
            )
            _create_custom_attribute(
                wall_prim,
                "userProperties:sourceLayer",
                Sdf.ValueTypeNames.String,
                source_layer,
            )
            _create_custom_attribute(
                wall_prim,
                "userProperties:sourceEntityType",
                Sdf.ValueTypeNames.String,
                _optional_text(metadata, "entityType"),
            )
            _create_custom_attribute(
                wall_prim,
                "userProperties:baseLevel",
                Sdf.ValueTypeNames.String,
                vertical.base_level,
            )
            _create_custom_attribute(
                wall_prim,
                "userProperties:topLevel",
                Sdf.ValueTypeNames.String,
                vertical.top_level,
            )
            _create_custom_attribute(
                wall_prim,
                "userProperties:lengthCm",
                Sdf.ValueTypeNames.Double,
                length,
            )
            _create_custom_attribute(
                wall_prim,
                "userProperties:thicknessCm",
                Sdf.ValueTypeNames.Double,
                thickness_cm,
            )
            _create_custom_attribute(
                wall_prim,
                "userProperties:bottomZCm",
                Sdf.ValueTypeNames.Double,
                vertical.bottom_z_cm,
            )
            _create_custom_attribute(
                wall_prim,
                "userProperties:baseTopZCm",
                Sdf.ValueTypeNames.Double,
                vertical.top_z_cm,
            )
            _create_custom_attribute(
                wall_prim,
                "userProperties:segmentCount",
                Sdf.ValueTypeNames.Int,
                len(segments),
            )
            _create_custom_attribute(
                wall_prim,
                "userProperties:derivedRotationDegree",
                Sdf.ValueTypeNames.Double,
                horizontal.derived_rotation_degree,
            )

            segments_path = f"{wall_path}/Segments"
            UsdGeom.Scope.Define(stage, segments_path)

            for segment_index, segment in enumerate(segments, start=1):
                center_local_x = (segment.start_x_cm + segment.end_x_cm) / 2.0
                center_world = local_to_world(
                    center_local_x,
                    0.0,
                    origin_x=horizontal.start_x_cm,
                    origin_y=horizontal.start_y_cm,
                    ux=ux,
                    uy=uy,
                    px=px,
                    py=py,
                )
                center_z_m = segment.center_z_cm * CM_TO_M
                length_m = segment.length_cm * CM_TO_M
                thickness_m = thickness_cm * CM_TO_M
                height_m = segment.height_cm * CM_TO_M

                segment_name = f"Segment_{segment_index:04d}"
                segment_path = f"{segments_path}/{segment_name}"
                segment_xform = UsdGeom.Xform.Define(stage, segment_path)
                segment_xform.AddTranslateOp().Set(
                    Gf.Vec3d(
                        center_world.x * CM_TO_M,
                        center_world.y * CM_TO_M,
                        center_z_m,
                    )
                )
                segment_xform.AddRotateZOp().Set(
                    horizontal.derived_rotation_degree
                )
                segment_prim = segment_xform.GetPrim()

                _create_custom_attribute(
                    segment_prim,
                    "userProperties:sourceWallId",
                    Sdf.ValueTypeNames.String,
                    source_id,
                )
                _create_custom_attribute(
                    segment_prim,
                    "userProperties:segmentIndex",
                    Sdf.ValueTypeNames.Int,
                    segment_index,
                )
                _create_custom_attribute(
                    segment_prim,
                    "userProperties:segmentStartCm",
                    Sdf.ValueTypeNames.Double,
                    segment.start_x_cm,
                )
                _create_custom_attribute(
                    segment_prim,
                    "userProperties:segmentEndCm",
                    Sdf.ValueTypeNames.Double,
                    segment.end_x_cm,
                )
                _create_custom_attribute(
                    segment_prim,
                    "userProperties:lengthCm",
                    Sdf.ValueTypeNames.Double,
                    segment.length_cm,
                )
                _create_custom_attribute(
                    segment_prim,
                    "userProperties:bottomZCm",
                    Sdf.ValueTypeNames.Double,
                    segment.bottom_z_cm,
                )
                _create_custom_attribute(
                    segment_prim,
                    "userProperties:topZCm",
                    Sdf.ValueTypeNames.Double,
                    segment.top_z_cm,
                )
                _create_custom_attribute(
                    segment_prim,
                    "userProperties:effectiveHeightCm",
                    Sdf.ValueTypeNames.Double,
                    segment.height_cm,
                )
                _create_custom_attribute(
                    segment_prim,
                    "userProperties:capSourceType",
                    Sdf.ValueTypeNames.String,
                    segment.cap_source_type,
                )
                _create_custom_attribute(
                    segment_prim,
                    "userProperties:capSourceIds",
                    Sdf.ValueTypeNames.String,
                    ",".join(segment.cap_source_ids),
                )

                geometry_path = f"{segment_path}/Geometry"
                cube = UsdGeom.Cube.Define(stage, geometry_path)
                cube.GetSizeAttr().Set(1.0)
                UsdGeom.Xformable(cube.GetPrim()).AddScaleOp().Set(
                    Gf.Vec3f(length_m, thickness_m, height_m)
                )
                segment_count += 1

            wall_count += 1

        if wall_count == 0:
            raise ConversionError("Input contains no Wall elements.")

        stage.GetRootLayer().Save()

        reopened = Usd.Stage.Open(str(destination_path))
        if reopened is None:
            raise ConversionError(
                f"Generated Stage could not be reopened: {destination_path}"
            )
        reopened_walls = reopened.GetPrimAtPath(walls_scope_path)
        if not reopened_walls.IsValid():
            raise ConversionError(
                f"Generated Stage is missing {walls_scope_path}."
            )
        reopened_count = sum(
            1
            for child in reopened_walls.GetChildren()
            if child.GetAttribute("userProperties:sourceId").IsValid()
        )
        if reopened_count != wall_count:
            raise ConversionError(
                "Generated Stage verification failed: "
                f"expected {wall_count} walls, reopened {reopened_count}."
            )

        return WallCutConversionSummary(
            walls_path=walls_source,
            beams_path=beams_source,
            slabs_path=slabs_source,
            output_path=destination_path,
            floor_name=floor_name,
            wall_count=wall_count,
            segment_count=segment_count,
            walls_cut_by_slabs=walls_cut_by_slabs,
            walls_cut_by_beams=walls_cut_by_beams,
            uncut_walls=uncut_walls,
            skipped_wall_elements=skipped_wall_elements,
        )

    except Exception:
        stage = None
        _remove_partial_output(destination_path)
        raise
