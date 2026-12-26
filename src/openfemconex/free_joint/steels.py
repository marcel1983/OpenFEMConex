# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Steels of a free joint: those of the program and, in a capacity-design combination of
AISC 341-22, the same ones with their expected strength, R_y F_y and R_t F_u (A3.2)."""

from __future__ import annotations

from openconex.connections.moment.seismic import SHAPES
from openconex.core.materials import STEELS, SteelGrade

from openfemconex.brace_seismic import HSS

__all__ = ["EXPECTED", "expected", "grade_of", "is_expected", "known", "ratios"]

EXPECTED = " · R_y F_y"
"""What the name of a steel with its expected strength ends with."""


def ratios(grade: str) -> tuple[float, float] | None:
    """(R_y, R_t) of the steel of a rolled shape or of a tube (AISC 341-22 Table A3.2)."""
    grade = grade.removesuffix(EXPECTED)
    return HSS.get(grade) or SHAPES.get(grade)


def is_expected(grade: str) -> bool:
    return grade.endswith(EXPECTED)


def expected(grade: str) -> str:
    """The name of ``grade`` with its expected strength."""
    if ratios(grade) is None:
        raise ValueError(f"AISC 341-22 Tabla A3.2 no da R_y, R_t para {grade}")
    return grade if is_expected(grade) else grade + EXPECTED


def known(grade: str) -> bool:
    return grade.removesuffix(EXPECTED) in STEELS


def grade_of(grade: str) -> SteelGrade:
    """The properties of a steel by its name."""
    s = STEELS[grade.removesuffix(EXPECTED)]
    if not is_expected(grade):
        return s
    found = ratios(grade)
    assert found is not None
    return s.model_copy(update={"name": grade, "Fy": found[0] * s.Fy, "Fu": found[1] * s.Fu})
