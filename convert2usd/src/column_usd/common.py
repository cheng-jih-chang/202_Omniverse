"""Shared, side-effect-free helpers for BIM JSON to OpenUSD conversion."""

from __future__ import annotations

import math
import re
from typing import Any


CM_TO_M = 0.01


def finite_number(value: Any, label: str) -> float:
    """Return *value* as a finite float or raise a descriptive error."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number.")

    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{label} must be finite.")
    return number


def cm_to_m(value: Any, label: str = "value") -> float:
    """Convert a finite centimetre value to metres."""

    return finite_number(value, label) * CM_TO_M


def valid_identifier(value: str, prefix: str) -> str:
    """Return a deterministic USD-safe identifier."""

    if not isinstance(value, str):
        raise TypeError("value must be a string.")
    if not isinstance(prefix, str) or not prefix.strip():
        raise ValueError("prefix must be a non-empty string.")

    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", value.strip())
    cleaned = re.sub(r"_+", "_", cleaned)

    if not cleaned:
        cleaned = prefix.strip()
    if cleaned[0].isdigit():
        cleaned = f"{prefix.strip()}_{cleaned}"
    return cleaned
