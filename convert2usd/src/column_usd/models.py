"""Shared immutable data models for BIM JSON to OpenUSD conversion."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FloorElevation:
    """One named floor line and its absolute elevation in centimetres."""

    name: str
    elevation_cm: float
    source_row: int


@dataclass(frozen=True)
class FloorInterval:
    """The vertical interval from one floor line to the next."""

    base: FloorElevation
    top: FloorElevation

    @property
    def height_cm(self) -> float:
        return self.top.elevation_cm - self.base.elevation_cm
