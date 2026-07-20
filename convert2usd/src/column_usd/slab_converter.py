"""Convert CadToBuilding slab JSON into an OpenUSD USDA stage of meshes."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

from pxr import Gf, Sdf, Usd, UsdGeom, Vt

from .converter import ConversionError
from .floor_lines import FloorLineError, FloorLineTable, load_floor_lines


CM_TO_M = 0.01
SUPPORTED_SCHEMA_VERSION = "1.0"
SUPPORTED_INPUT_UNIT = "cm"
_AREA_EPSILON = 1e-9
_POINT_EPSILON = 1e-9


@dataclass(frozen=True)
class Point2:
    """A 2D point in centimetres."""

    x: float
    y: float

    def almost_equal(self, other: Point2, eps: float = _POINT_EPSILON) -> bool:
        return abs(self.x - other.x) <= eps and abs(self.y - other.y) <= eps


@dataclass(frozen=True)
class SlabVertical:
    """Absolute vertical extents for one slab, in centimetres."""

    base_floor: str
    next_floor: str
    offset_cm: float
    thickness_cm: float
    top_z_cm: float
    bottom_z_cm: float
    center_z_cm: float


@dataclass(frozen=True)
class SolidMeshData:
    """Triangulated solid slab mesh in local metres."""

    points: tuple[Gf.Vec3f, ...]
    face_vertex_counts: tuple[int, ...]
    face_vertex_indices: tuple[int, ...]
    vertex_count_2d: int
    triangle_count: int


@dataclass(frozen=True)
class SlabConversionSummary:
    """Summary returned after a successful slab conversion."""

    input_path: Path
    output_path: Path
    floor_name: str
    slab_count: int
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
            f"Unsupported input unit {unit!r}; slab conversion only accepts "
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


def _cross(a: Point2, b: Point2, c: Point2) -> float:
    return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)


def _signed_area(points: Sequence[Point2]) -> float:
    total = 0.0
    count = len(points)
    for index, point in enumerate(points):
        nxt = points[(index + 1) % count]
        total += point.x * nxt.y - nxt.x * point.y
    return total / 2.0


def _segments_intersect(
    a1: Point2,
    a2: Point2,
    b1: Point2,
    b2: Point2,
) -> bool:
    """Return True when proper or improper segment intersections occur."""

    def orientation(p: Point2, q: Point2, r: Point2) -> int:
        value = _cross(p, q, r)
        if abs(value) <= _POINT_EPSILON:
            return 0
        return 1 if value > 0 else 2

    def on_segment(p: Point2, q: Point2, r: Point2) -> bool:
        return (
            min(p.x, r.x) - _POINT_EPSILON <= q.x <= max(p.x, r.x) + _POINT_EPSILON
            and min(p.y, r.y) - _POINT_EPSILON
            <= q.y
            <= max(p.y, r.y) + _POINT_EPSILON
        )

    o1 = orientation(a1, a2, b1)
    o2 = orientation(a1, a2, b2)
    o3 = orientation(b1, b2, a1)
    o4 = orientation(b1, b2, a2)

    if o1 != o2 and o3 != o4:
        # Shared endpoints of adjacent polygon edges are allowed by callers.
        if a1.almost_equal(b1) or a1.almost_equal(b2) or a2.almost_equal(b1) or a2.almost_equal(b2):
            return False
        return True

    if o1 == 0 and on_segment(a1, b1, a2):
        return not (b1.almost_equal(a1) or b1.almost_equal(a2))
    if o2 == 0 and on_segment(a1, b2, a2):
        return not (b2.almost_equal(a1) or b2.almost_equal(a2))
    if o3 == 0 and on_segment(b1, a1, b2):
        return not (a1.almost_equal(b1) or a1.almost_equal(b2))
    if o4 == 0 and on_segment(b1, a2, b2):
        return not (a2.almost_equal(b1) or a2.almost_equal(b2))
    return False


def _has_self_intersection(points: Sequence[Point2]) -> bool:
    count = len(points)
    for i in range(count):
        a1 = points[i]
        a2 = points[(i + 1) % count]
        for j in range(i + 1, count):
            # Skip the same edge and adjacent edges that share a vertex.
            if abs(i - j) <= 1 or (i == 0 and j == count - 1):
                continue
            if (i + 1) % count == j or (j + 1) % count == i:
                continue
            b1 = points[j]
            b2 = points[(j + 1) % count]
            if _segments_intersect(a1, a2, b1, b2):
                return True
    return False


def _point_in_triangle(point: Point2, a: Point2, b: Point2, c: Point2) -> bool:
    d1 = _cross(a, b, point)
    d2 = _cross(b, c, point)
    d3 = _cross(c, a, point)
    has_neg = (d1 < -_POINT_EPSILON) or (d2 < -_POINT_EPSILON) or (d3 < -_POINT_EPSILON)
    has_pos = (d1 > _POINT_EPSILON) or (d2 > _POINT_EPSILON) or (d3 > _POINT_EPSILON)
    return not (has_neg and has_pos)


def _is_convex_vertex(prev: Point2, curr: Point2, nxt: Point2) -> bool:
    # Polygon is normalised to CCW, so positive cross means a left turn.
    return _cross(prev, curr, nxt) > _POINT_EPSILON


def _triangulate_ear_clipping(
    points: Sequence[Point2],
    *,
    source_id: str,
) -> list[tuple[int, int, int]]:
    """Return CCW triangles as index triples into *points*."""

    count = len(points)
    if count < 3:
        raise ConversionError(
            f"{source_id}: polygon must contain at least 3 vertices."
        )

    indices = list(range(count))
    triangles: list[tuple[int, int, int]] = []

    guard = 0
    max_guard = count * count
    while len(indices) > 3:
        guard += 1
        if guard > max_guard:
            raise ConversionError(
                f"{source_id}: ear-clipping triangulation failed."
            )

        ear_found = False
        for position in range(len(indices)):
            prev_i = indices[position - 1]
            curr_i = indices[position]
            next_i = indices[(position + 1) % len(indices)]
            prev_p = points[prev_i]
            curr_p = points[curr_i]
            next_p = points[next_i]

            if not _is_convex_vertex(prev_p, curr_p, next_p):
                continue

            contains_point = False
            for other_i in indices:
                if other_i in (prev_i, curr_i, next_i):
                    continue
                if _point_in_triangle(points[other_i], prev_p, curr_p, next_p):
                    contains_point = True
                    break
            if contains_point:
                continue

            triangles.append((prev_i, curr_i, next_i))
            del indices[position]
            ear_found = True
            break

        if not ear_found:
            raise ConversionError(
                f"{source_id}: ear-clipping triangulation failed."
            )

    triangles.append((indices[0], indices[1], indices[2]))
    return triangles


def normalize_boundary(
    raw_points: Sequence[Mapping[str, Any]],
    *,
    source_id: str,
    label: str,
) -> list[Point2]:
    """Validate and normalise a slab boundary to a CCW ring."""

    if not raw_points:
        raise ConversionError(f"{source_id}: geometry.boundary is empty.")

    points: list[Point2] = []
    for index, raw_point in enumerate(raw_points):
        point_label = f"{label}[{index}]"
        mapping = _require_mapping(raw_point, point_label)
        point = Point2(
            x=_mapping_number(mapping, "x", point_label),
            y=_mapping_number(mapping, "y", point_label),
        )
        if points and points[-1].almost_equal(point):
            continue
        points.append(point)

    if len(points) >= 2 and points[0].almost_equal(points[-1]):
        points.pop()

    distinct_count = 0
    seen: list[Point2] = []
    for point in points:
        if not any(existing.almost_equal(point) for existing in seen):
            seen.append(point)
            distinct_count += 1
    if distinct_count < 3 or len(points) < 3:
        raise ConversionError(
            f"{source_id}: geometry.boundary must contain at least 3 "
            "distinct vertices."
        )

    if _has_self_intersection(points):
        raise ConversionError(
            f"{source_id}: geometry.boundary is self-intersecting."
        )

    area = _signed_area(points)
    if abs(area) <= _AREA_EPSILON:
        raise ConversionError(
            f"{source_id}: geometry.boundary has zero area."
        )

    # Unify winding to CCW for right-handed top faces.
    if area < 0:
        points.reverse()

    return points


def build_solid_mesh(
    points_cm: Sequence[Point2],
    *,
    thickness_cm: float,
    source_id: str,
) -> tuple[SolidMeshData, float, float]:
    """Build a closed solid mesh centred on the polygon average XY."""

    if thickness_cm <= 0:
        raise ConversionError(
            f"{source_id}: geometry.thickness must be greater than 0."
        )

    center_x_cm = sum(point.x for point in points_cm) / len(points_cm)
    center_y_cm = sum(point.y for point in points_cm) / len(points_cm)

    try:
        triangles = _triangulate_ear_clipping(points_cm, source_id=source_id)
    except ConversionError:
        raise

    for a, b, c in triangles:
        tri_area = abs(_signed_area([points_cm[a], points_cm[b], points_cm[c]]))
        if tri_area <= _AREA_EPSILON:
            raise ConversionError(
                f"{source_id}: triangulation produced a zero-area triangle."
            )

    half_thickness_m = (thickness_cm * CM_TO_M) / 2.0
    local_xy = [
        (
            (point.x - center_x_cm) * CM_TO_M,
            (point.y - center_y_cm) * CM_TO_M,
        )
        for point in points_cm
    ]

    top_points = [
        Gf.Vec3f(x, y, half_thickness_m) for x, y in local_xy
    ]
    bottom_points = [
        Gf.Vec3f(x, y, -half_thickness_m) for x, y in local_xy
    ]
    mesh_points = tuple(top_points + bottom_points)

    face_counts: list[int] = []
    face_indices: list[int] = []
    vertex_count = len(points_cm)

    for a, b, c in triangles:
        face_counts.append(3)
        face_indices.extend((a, b, c))

    for a, b, c in triangles:
        face_counts.append(3)
        # Reverse winding for the bottom face (outward = -Z).
        face_indices.extend((a + vertex_count, c + vertex_count, b + vertex_count))

    for index in range(vertex_count):
        nxt = (index + 1) % vertex_count
        top_i = index
        top_j = nxt
        bottom_i = index + vertex_count
        bottom_j = nxt + vertex_count
        face_counts.append(3)
        face_indices.extend((top_i, top_j, bottom_j))
        face_counts.append(3)
        face_indices.extend((top_i, bottom_j, bottom_i))

    return (
        SolidMeshData(
            points=mesh_points,
            face_vertex_counts=tuple(face_counts),
            face_vertex_indices=tuple(face_indices),
            vertex_count_2d=vertex_count,
            triangle_count=len(triangles),
        ),
        center_x_cm,
        center_y_cm,
    )


def _resolve_slab_vertical(
    *,
    source_id: str,
    floor_name: str,
    thickness_cm: float,
    revit: Mapping[str, Any],
    floor_lines: FloorLineTable,
    element_label: str,
) -> SlabVertical:
    base_floor = _optional_text(revit, "baseLevel", "").strip()
    if not base_floor:
        base_floor = floor_name

    # CadToBuilding slab JSON stores vertical offset as revit.baseOffset.
    # Positive raises the slab top above the next floor line; negative lowers it.
    # When omitted, offset defaults to 0.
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
    bottom_z_cm = top_z_cm - thickness_cm
    center_z_cm = (top_z_cm + bottom_z_cm) / 2.0

    return SlabVertical(
        base_floor=base_floor,
        next_floor=next_floor.name,
        offset_cm=offset_cm,
        thickness_cm=thickness_cm,
        top_z_cm=top_z_cm,
        bottom_z_cm=bottom_z_cm,
        center_z_cm=center_z_cm,
    )


def convert_slabs(
    input_path: str | Path,
    output_path: str | Path,
    *,
    floor_lines_path: str | Path,
    overwrite: bool = False,
) -> SlabConversionSummary:
    """Convert one CadToBuilding slab JSON file to USDA."""

    source_path = Path(input_path).expanduser().resolve()
    destination_path = Path(output_path).expanduser().resolve()
    floors_path = Path(floor_lines_path).expanduser().resolve()

    if destination_path.suffix.lower() != ".usda":
        raise ConversionError(
            "Slab conversion output must use the .usda extension."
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

        slabs_path = f"{floor_path}/Slabs"
        UsdGeom.Scope.Define(stage, slabs_path)

        authored_paths: set[str] = set()
        slab_count = 0
        skipped_element_count = 0

        for index, raw_element in enumerate(elements):
            element_label = f"root.elements[{index}]"
            element = _require_mapping(raw_element, element_label)

            element_type = _require_text(element, "type", element_label)
            if element_type != "Slab":
                skipped_element_count += 1
                continue

            source_id = _require_text(element, "id", element_label)
            slab_mark = _optional_text(element, "name")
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

            openings = geometry.get("openings", [])
            if openings is None:
                openings = []
            openings_list = _require_list(
                openings,
                f"{element_label}.geometry.openings",
            )
            if openings_list:
                raise ConversionError(
                    f"{source_id}: Slab openings are not supported in Phase 4."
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

            boundary = _require_list(
                geometry.get("boundary"),
                f"{element_label}.geometry.boundary",
            )
            points_cm = normalize_boundary(
                boundary,
                source_id=source_id,
                label=f"{element_label}.geometry.boundary",
            )

            vertical = _resolve_slab_vertical(
                source_id=source_id,
                floor_name=floor_name,
                thickness_cm=thickness_cm,
                revit=revit,
                floor_lines=floor_table,
                element_label=element_label,
            )

            mesh_data, center_x_cm, center_y_cm = build_solid_mesh(
                points_cm,
                thickness_cm=thickness_cm,
                source_id=source_id,
            )

            slab_identifier = _valid_identifier(source_id, "Slab")
            slab_path = f"{slabs_path}/{slab_identifier}"
            if slab_path in authored_paths:
                raise ConversionError(
                    "Two source IDs resolve to the same USD Prim path: "
                    f"{slab_path}"
                )
            authored_paths.add(slab_path)

            slab_xform = UsdGeom.Xform.Define(stage, slab_path)
            slab_xform.AddTranslateOp().Set(
                Gf.Vec3d(
                    center_x_cm * CM_TO_M,
                    center_y_cm * CM_TO_M,
                    vertical.center_z_cm * CM_TO_M,
                )
            )

            slab_prim = slab_xform.GetPrim()
            _create_custom_attribute(
                slab_prim,
                "userProperties:sourceId",
                Sdf.ValueTypeNames.String,
                source_id,
            )
            _create_custom_attribute(
                slab_prim,
                "userProperties:slabMark",
                Sdf.ValueTypeNames.String,
                slab_mark,
            )
            _create_custom_attribute(
                slab_prim,
                "userProperties:sourceHandle",
                Sdf.ValueTypeNames.String,
                source_handle,
            )
            _create_custom_attribute(
                slab_prim,
                "userProperties:sourceLayer",
                Sdf.ValueTypeNames.String,
                source_layer,
            )
            entity_type = _optional_text(metadata, "boundarySource")
            if entity_type:
                _create_custom_attribute(
                    slab_prim,
                    "userProperties:sourceEntityType",
                    Sdf.ValueTypeNames.String,
                    entity_type,
                )
            _create_custom_attribute(
                slab_prim,
                "userProperties:baseFloor",
                Sdf.ValueTypeNames.String,
                vertical.base_floor,
            )
            _create_custom_attribute(
                slab_prim,
                "userProperties:nextFloor",
                Sdf.ValueTypeNames.String,
                vertical.next_floor,
            )
            _create_custom_attribute(
                slab_prim,
                "userProperties:thicknessCm",
                Sdf.ValueTypeNames.Double,
                vertical.thickness_cm,
            )
            _create_custom_attribute(
                slab_prim,
                "userProperties:offsetCm",
                Sdf.ValueTypeNames.Double,
                vertical.offset_cm,
            )
            _create_custom_attribute(
                slab_prim,
                "userProperties:bottomZCm",
                Sdf.ValueTypeNames.Double,
                vertical.bottom_z_cm,
            )
            _create_custom_attribute(
                slab_prim,
                "userProperties:topZCm",
                Sdf.ValueTypeNames.Double,
                vertical.top_z_cm,
            )
            _create_custom_attribute(
                slab_prim,
                "userProperties:vertexCount",
                Sdf.ValueTypeNames.Int,
                mesh_data.vertex_count_2d,
            )
            _create_custom_attribute(
                slab_prim,
                "userProperties:triangleCount",
                Sdf.ValueTypeNames.Int,
                mesh_data.triangle_count,
            )

            geometry_path = f"{slab_path}/Geometry"
            mesh = UsdGeom.Mesh.Define(stage, geometry_path)
            mesh.CreatePointsAttr(Vt.Vec3fArray(mesh_data.points))
            mesh.CreateFaceVertexCountsAttr(
                Vt.IntArray(mesh_data.face_vertex_counts)
            )
            mesh.CreateFaceVertexIndicesAttr(
                Vt.IntArray(mesh_data.face_vertex_indices)
            )
            mesh.CreateSubdivisionSchemeAttr().Set(UsdGeom.Tokens.none)
            mesh.CreateOrientationAttr().Set(UsdGeom.Tokens.rightHanded)

            xs = [float(point[0]) for point in mesh_data.points]
            ys = [float(point[1]) for point in mesh_data.points]
            zs = [float(point[2]) for point in mesh_data.points]
            mesh.CreateExtentAttr(
                Vt.Vec3fArray(
                    [
                        Gf.Vec3f(min(xs), min(ys), min(zs)),
                        Gf.Vec3f(max(xs), max(ys), max(zs)),
                    ]
                )
            )

            point_count = len(mesh_data.points)
            if any(
                index < 0 or index >= point_count
                for index in mesh_data.face_vertex_indices
            ):
                raise ConversionError(
                    f"{source_id}: mesh face indices are out of range."
                )

            slab_count += 1

        if slab_count == 0:
            raise ConversionError("Input contains no Slab elements.")

        stage.GetRootLayer().Save()

        reopened_stage = Usd.Stage.Open(str(destination_path))
        if reopened_stage is None:
            raise ConversionError(
                f"Generated Stage could not be reopened: {destination_path}"
            )

        reopened_slabs = reopened_stage.GetPrimAtPath(slabs_path)
        if not reopened_slabs.IsValid():
            raise ConversionError(
                f"Generated Stage is missing {slabs_path}."
            )

        reopened_count = sum(
            1
            for child in reopened_slabs.GetChildren()
            if child.GetAttribute("userProperties:sourceId").IsValid()
        )
        if reopened_count != slab_count:
            raise ConversionError(
                "Generated Stage verification failed: "
                f"expected {slab_count} slabs, reopened {reopened_count}."
            )

        return SlabConversionSummary(
            input_path=source_path,
            output_path=destination_path,
            floor_name=floor_name,
            slab_count=slab_count,
            skipped_element_count=skipped_element_count,
        )

    except Exception:
        stage = None
        _remove_partial_output(destination_path)
        raise
