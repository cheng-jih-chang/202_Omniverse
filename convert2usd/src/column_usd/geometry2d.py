"""2D geometry helpers for wall footprint clipping and local intervals."""

from __future__ import annotations

import math
from typing import Sequence

from .slab_converter import Point2, _signed_area


GEOM_EPSILON_CM = 1e-6


def unit_perpendicular(ux: float, uy: float) -> tuple[float, float]:
    """Return the left-hand unit perpendicular of a unit direction."""

    return (-uy, ux)


def wall_axes(
    start_x: float,
    start_y: float,
    end_x: float,
    end_y: float,
) -> tuple[float, float, float, float, float]:
    """Return (length, ux, uy, px, py) for a wall centreline."""

    dx = end_x - start_x
    dy = end_y - start_y
    length = math.hypot(dx, dy)
    if length <= GEOM_EPSILON_CM:
        raise ValueError("Wall length must be greater than 0.")
    ux = dx / length
    uy = dy / length
    px, py = unit_perpendicular(ux, uy)
    return length, ux, uy, px, py


def world_to_local(
    x: float,
    y: float,
    *,
    origin_x: float,
    origin_y: float,
    ux: float,
    uy: float,
    px: float,
    py: float,
) -> Point2:
    """Transform a world XY point into wall-local coordinates."""

    vx = x - origin_x
    vy = y - origin_y
    return Point2(x=vx * ux + vy * uy, y=vx * px + vy * py)


def local_to_world(
    local_x: float,
    local_y: float,
    *,
    origin_x: float,
    origin_y: float,
    ux: float,
    uy: float,
    px: float,
    py: float,
) -> Point2:
    """Transform a wall-local point into world XY."""

    return Point2(
        x=origin_x + ux * local_x + px * local_y,
        y=origin_y + uy * local_x + py * local_y,
    )


def beam_rectangle_corners(
    start_x: float,
    start_y: float,
    end_x: float,
    end_y: float,
    width: float,
) -> list[Point2]:
    """Return the four corners of a beam footprint rectangle (CCW)."""

    if width <= 0:
        raise ValueError("Beam width must be greater than 0.")

    dx = end_x - start_x
    dy = end_y - start_y
    length = math.hypot(dx, dy)
    if length <= GEOM_EPSILON_CM:
        raise ValueError("Beam length must be greater than 0.")

    ux = dx / length
    uy = dy / length
    px, py = unit_perpendicular(ux, uy)
    half = width / 2.0

    corners = [
        Point2(start_x + px * half, start_y + py * half),
        Point2(end_x + px * half, end_y + py * half),
        Point2(end_x - px * half, end_y - py * half),
        Point2(start_x - px * half, start_y - py * half),
    ]
    # Ensure CCW winding for consistent clipping.
    if _signed_area(corners) < 0:
        corners.reverse()
    return corners


def wall_footprint_corners(length: float, thickness: float) -> list[Point2]:
    """Return the wall footprint rectangle in local coordinates (CCW)."""

    if length <= 0 or thickness <= 0:
        raise ValueError("Wall length and thickness must be greater than 0.")
    half = thickness / 2.0
    return [
        Point2(0.0, -half),
        Point2(length, -half),
        Point2(length, half),
        Point2(0.0, half),
    ]


def _unique_sorted(values: Sequence[float], eps: float = GEOM_EPSILON_CM) -> list[float]:
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return []
    unique = [ordered[0]]
    for value in ordered[1:]:
        if abs(value - unique[-1]) > eps:
            unique.append(value)
    return unique


def _clip_polygon_with_plane(
    subject: Sequence[Point2],
    *,
    inside,
    intersect,
) -> list[Point2]:
    if not subject:
        return []

    output: list[Point2] = []
    previous = subject[-1]
    prev_inside = inside(previous)

    for current in subject:
        curr_inside = inside(current)
        if curr_inside:
            if not prev_inside:
                output.append(intersect(previous, current))
            output.append(current)
        elif prev_inside:
            output.append(intersect(previous, current))
        previous = current
        prev_inside = curr_inside

    return output


def clip_polygon_to_aabb(
    subject: Sequence[Point2],
    *,
    x_min: float,
    x_max: float,
    y_min: float,
    y_max: float,
) -> list[Point2]:
    """Clip a polygon against an axis-aligned rectangle (Sutherland–Hodgman)."""

    def lerp(a: Point2, b: Point2, t: float) -> Point2:
        return Point2(x=a.x + (b.x - a.x) * t, y=a.y + (b.y - a.y) * t)

    polygon = list(subject)
    if len(polygon) < 3:
        return []

    polygon = _clip_polygon_with_plane(
        polygon,
        inside=lambda p: p.x >= x_min - GEOM_EPSILON_CM,
        intersect=lambda a, b: lerp(
            a,
            b,
            0.0 if abs(b.x - a.x) <= GEOM_EPSILON_CM else (x_min - a.x) / (b.x - a.x),
        ),
    )
    polygon = _clip_polygon_with_plane(
        polygon,
        inside=lambda p: p.x <= x_max + GEOM_EPSILON_CM,
        intersect=lambda a, b: lerp(
            a,
            b,
            0.0 if abs(b.x - a.x) <= GEOM_EPSILON_CM else (x_max - a.x) / (b.x - a.x),
        ),
    )
    polygon = _clip_polygon_with_plane(
        polygon,
        inside=lambda p: p.y >= y_min - GEOM_EPSILON_CM,
        intersect=lambda a, b: lerp(
            a,
            b,
            0.0 if abs(b.y - a.y) <= GEOM_EPSILON_CM else (y_min - a.y) / (b.y - a.y),
        ),
    )
    polygon = _clip_polygon_with_plane(
        polygon,
        inside=lambda p: p.y <= y_max + GEOM_EPSILON_CM,
        intersect=lambda a, b: lerp(
            a,
            b,
            0.0 if abs(b.y - a.y) <= GEOM_EPSILON_CM else (y_max - a.y) / (b.y - a.y),
        ),
    )

    if len(polygon) < 3:
        return []

    cleaned: list[Point2] = []
    for point in polygon:
        if cleaned and cleaned[-1].almost_equal(point, eps=GEOM_EPSILON_CM):
            continue
        cleaned.append(point)
    if len(cleaned) >= 2 and cleaned[0].almost_equal(cleaned[-1], eps=GEOM_EPSILON_CM):
        cleaned.pop()

    if len(cleaned) < 3:
        return []
    if abs(_signed_area(cleaned)) <= GEOM_EPSILON_CM:
        return []
    return cleaned


def overlap_x_interval(
    obstacle_local: Sequence[Point2],
    *,
    wall_length: float,
    wall_thickness: float,
) -> tuple[float, float] | None:
    """
    Return the local-X coverage of obstacle ∩ wall footprint, or None.

    The obstacle polygon must already be expressed in wall-local coordinates.
    Only positive-length, positive-area intersections are returned.
    """

    half = wall_thickness / 2.0
    clipped = clip_polygon_to_aabb(
        obstacle_local,
        x_min=0.0,
        x_max=wall_length,
        y_min=-half,
        y_max=half,
    )
    if len(clipped) < 3:
        return None

    xs = [point.x for point in clipped]
    start = max(0.0, min(xs))
    end = min(wall_length, max(xs))
    if end - start <= GEOM_EPSILON_CM:
        return None
    return (start, end)


def merge_x_intervals(
    intervals: Sequence[tuple[float, float]],
    *,
    eps: float = GEOM_EPSILON_CM,
) -> list[tuple[float, float]]:
    """Merge overlapping or touching X intervals."""

    if not intervals:
        return []

    ordered = sorted(
        (min(a, b), max(a, b)) for a, b in intervals if max(a, b) - min(a, b) > eps
    )
    if not ordered:
        return []

    merged = [ordered[0]]
    for start, end in ordered[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end + eps:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def unique_breakpoints(
    values: Sequence[float],
    *,
    eps: float = GEOM_EPSILON_CM,
) -> list[float]:
    """Sort and collapse near-duplicate breakpoint values."""

    return _unique_sorted(values, eps=eps)
