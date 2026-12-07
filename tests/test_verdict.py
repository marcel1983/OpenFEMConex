# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The verdict rule of every connection: FEM and analytic together, the larger governs."""

from dataclasses import dataclass, field, replace

from openconex.core.checks import CheckResult
from openconex.units import Kind

from openfemconex import verdict
from openfemconex.checks import analytic_scope
from openfemconex.extras import Extras
from openfemconex.report import ComboReport, closing_blocks


def _check(cid: str, ratio: float, combo: str = "LRFD-1",
           applicable: bool = True) -> CheckResult:
    return CheckResult(id=cid, text_id=f"check.{cid}", clause="", demand=ratio, capacity=1.0,
                       kind=Kind.FORCE, combo=combo, applicable=applicable)


@dataclass
class _Side:
    checks: list[CheckResult]


@dataclass
class _Combo(verdict.CheckSet):
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)


def test_analytic_failure_fails_the_connection():
    fem = [_check("x.fem_bolt", 0.6, "LRFD-1 · FEM")]
    analytic = [_check("bolt.shear", 1.2)]
    combo = _Combo(analytic, [_Side(fem)])
    assert not combo.ok
    assert combo.worst is analytic[0]
    assert combo.governs == verdict.ANALYTIC


def test_fem_failure_fails_the_connection():
    fem = [_check("x.fem_bolt", 1.05, "LRFD-1 · FEM")]
    combo = _Combo([_check("bolt.shear", 0.9)], [_Side(fem)])
    assert not combo.ok
    assert combo.governs == verdict.FEM


def test_larger_ratio_governs_and_passes():
    fem = [_check("x.fem_bolt", 0.8, "LRFD-1 · FEM")]
    combo = _Combo([_check("bolt.shear", 0.5)], [_Side(fem)])
    assert combo.ok and combo.governs == verdict.FEM
    assert combo.worst.ratio == 0.8


def test_not_applicable_does_not_count_and_keeps_its_reason():
    c = verdict.not_applicable(_check("weld.strength", 2.0), "motivo")
    assert verdict.passes([c]) and verdict.worst([c]) is None
    assert c.steps[-1].expression == "motivo"


def test_unconverged_fails():
    c = verdict.unconverged("base_plate.fem_converged", 0.7, "LRFD-1")
    assert c.status.value == "ng" and not verdict.passes([c])


def test_summary_row_names_the_method():
    row = verdict.summary_row("LRFD-1", True, [_check("a.fem_x", 0.4)], [_check("b", 0.9)])
    assert len(row) == 6
    assert row[4] == verdict.ANALYTIC and row[5] == ("ok", "Cumple")


def test_closing_blocks_accepts_old_rows():
    blocks = closing_blocks(True, [["X", "No", "—", "—", "Cumple"]], [], [], "", [])
    table = next(b for b in blocks if b[0] == "table")
    assert len(table[1]) == 6 and table[2][0][4] == "—"


def test_base_plate_analytic_path_decides():
    class _Res:
        converged = True
        load = "LRFD-1"
    rep = ComboReport(_Res(), "LRFD", [_check("anchor.steel_tension", 0.5)],
                      [_check("base_plate.friction", 1.4)])
    assert rep.analytical[0] in rep.decisive
    assert not rep.ok and rep.governs == verdict.ANALYTIC


def test_stiffeners_leave_out_only_the_unstiffened_plate_checks():
    checks = [_check("base_plate.thickness_compression", 1.3), _check("weld.strength", 1.2),
              _check("anchor.steel_tension", 1.1)]
    assert analytic_scope(checks, Extras()) == checks
    stiff = replace(Extras(), stiffeners=object())
    out = analytic_scope(checks, stiff)
    assert [c.applicable for c in out] == [False, False, True]
    assert not verdict.passes(out)
