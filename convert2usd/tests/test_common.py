"""Tests for shared conversion helpers."""

from __future__ import annotations

import math
import unittest

from column_usd.common import cm_to_m, finite_number, valid_identifier


class CommonTests(unittest.TestCase):
    def test_cm_to_m_converts_finite_values(self) -> None:
        self.assertAlmostEqual(cm_to_m(100), 1.0)
        self.assertAlmostEqual(cm_to_m(-350.5), -3.505)

    def test_finite_number_rejects_bool_and_non_finite_values(self) -> None:
        with self.assertRaisesRegex(ValueError, "must be a number"):
            finite_number(True, "height")

        for value in (math.inf, -math.inf, math.nan):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "must be finite"):
                    finite_number(value, "height")

    def test_valid_identifier_matches_existing_converter_rules(self) -> None:
        self.assertEqual(
            valid_identifier("COLUMN-0001", "Column"),
            "COLUMN_0001",
        )
        self.assertEqual(
            valid_identifier("2nd column", "Column"),
            "Column_2nd_column",
        )
        self.assertEqual(valid_identifier("  ", "Column"), "Column")


if __name__ == "__main__":
    unittest.main()
