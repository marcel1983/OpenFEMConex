# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Seismic design of the HSS column splices (AISC 341-22).

The same rules as the splices of W columns (:mod:`openfemconex.splice_seismic`),
for a tube:

* Location (§D2.5a): at least 4 ft (1.2 m) from the beam-to-column connections; with a
  clear height under 8 ft (2.4 m), at half of it.
* Required strength (§D2.5b): the combinations with the amplified seismic load (the
  overstrength combinations of the project); partial-joint-penetration groove welds
  in tension with at least 200 % of the required strength.
* Required shear (§D2.5c): ``Mpc/H`` about each axis, with ``Mpc`` the smaller
  plastic moment ``Fy Z`` of the two tubes and ``H`` the storey height (combination
  ``D2.5c``).
* Columns of special moment frames (SMF, §E3.6g): welded splices with complete joint
  penetration groove welds (only W-1 with CJP qualifies: the fillets of a butt plate
  or of a through plate do not); bolted splices (flanges) for ``RyFy Z`` of the
  smaller tube and a shear ``ΣMpc/H`` (combination ``E3.6g``).

The required strengths that come from expected strengths are divided by ``αs``
(1.0 LRFD, 1.5 ASD). Bolted joints of the SFRS use pretensioned bolts in standard
holes (§D2.2). The flange requirement ``0.5 RyFy Af`` of §D2.5b is for the flanges of
W columns and has no counterpart in a tube.

Units: N, mm, MPa.
"""

from __future__ import annotations

from dataclasses import dataclass

from openconex.connections.splice.hss import HSSSplice, HSSSpliceKind
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.kernel.design import Calc
from openconex.kernel.hss_section import tube_section
from openconex.units import Kind

from openfemconex.brace_seismic import HSS as RATIOS
from openfemconex.splice_seismic import LOCATION, PJP_FACTOR, SHORT_COLUMN, alpha_s

__all__ = ["SPEC", "SYSTEMS", "HSSSeismic", "capacity_combinations", "expected_Ry",
           "plastic_moments", "seismic_checks"]

SPEC = "AISC 341-22"
SYSTEMS = ("", "SFRS", "SMF")
"""No seismic design; column of the seismic force-resisting system (§D2.5); column of
a special moment frame (§D2.5 and §E3.6g)."""


@dataclass(frozen=True)
class HSSSeismic:
    """Seismic data of one HSS column splice."""

    system: str
    """``SFRS`` or ``SMF`` (see ``SYSTEMS``)."""
    Ry: float
    """Expected yield ratio of the tube steel (Table A3.2)."""
    splice_height: float = 0.0
    """Distance from the beam-to-column connection below to the splice [mm] (0: not
    checked)."""
    clear_height: float = 0.0
    """Clear height between the beam-to-column connections [mm]."""
    story_height: float = 0.0
    """Storey height H for the required shear [mm] (0: no D2.5c combination)."""


def expected_Ry(grade: str) -> float | None:
    """R_y of an HSS steel (AISC 341-22 Table A3.2), None if not tabulated."""
    row = RATIOS.get(grade)
    return row[0] if row else None


def plastic_moments(s: HSSSplice) -> list[tuple[float, float, float]]:
    """(Fy, Fy Zy, Fy Zz) of tube A and tube B [MPa, N·mm, N·mm]."""
    out = []
    for t in (s.tube_a, s.tube_b):
        sec = tube_section(t)
        out.append((sec.Fy, sec.Fy * sec.Zy, sec.Fy * sec.Zz))
    return out


def _cjp(s: HSSSplice) -> bool:
    return s.kind is HSSSpliceKind.GROOVE and s.groove is not None and s.groove.weld == "cjp"


def _welded(s: HSSSplice) -> bool:
    return not s.kind.flange


def capacity_combinations(s: HSSSplice, seis: HSSSeismic, combos: list) -> list:
    """The capacity combinations of AISC 341-22 for this splice, one set per design
    method of the project (``hss_splice_project.Combination``)."""
    from openfemconex.hss_splice_project import Combination

    if not seis.system:
        return []
    methods = sorted({c.method for c in combos}, key=lambda m: m.value) or [Method.LRFD]
    mp = plastic_moments(s)
    small = min(mp, key=lambda row: row[1])
    mpc_y, mpc_z = min(r[1] for r in mp), min(r[2] for r in mp)
    H = seis.story_height
    out = []
    for method in methods:
        a = alpha_s(method)
        tag = "" if len(methods) == 1 else f" {method.value}"
        if H > 0:
            out.append(Combination(f"D2.5c{tag}", method,
                                   {"Vz": mpc_y / H / a, "Vy": mpc_z / H / a},
                                   source=f"{SPEC} §D2.5c: Mpc/H en cada eje",
                                   capacity=True))
        if seis.system == "SMF" and not _welded(s):
            M = seis.Ry * small[1] / a
            V = sum(r[1] for r in mp) / H / a if H > 0 else 0.0
            out.append(Combination(f"E3.6g{tag}", method, {"My": M, "Vz": V},
                                   source=f"{SPEC} §E3.6g: RyFy Z y ΣMpc/H",
                                   capacity=True))
    return out


def seismic_checks(s: HSSSplice, seis: HSSSeismic, results: list) -> list[CheckResult]:
    """The requirements of AISC 341-22 that are not a capacity combination: location of
    the splice, PJP welds in tension at 200 % and CJP welds in SMF columns.
    ``results`` are the ``ComboResult`` of the project combinations."""
    if not seis.system:
        return []
    out: list[CheckResult] = []
    if seis.splice_height > 0:
        c = Calc(Method.LRFD, SPEC)
        clause = f"{SPEC} §D2.5a"
        need = LOCATION
        if 0 < seis.clear_height < SHORT_COLUMN:
            need = seis.clear_height / 2
        req = c.step(r"h_{req}", r"\text{4 ft (1.2 m), o la mitad de la altura libre si es "
                     r"menor que 8 ft}", need, Kind.LENGTH, clause)
        have = c.step("h_s", r"\text{empalme sobre la conexión viga-columna}",
                      seis.splice_height, Kind.LENGTH, "dato")
        out.append(c.result("hss_splice.seismic_location", clause, req, have, Kind.LENGTH))
    if s.kind is HSSSpliceKind.GROOVE and s.groove is not None and s.groove.weld == "pjp":
        seismic = [r for r in results if getattr(r.combo, "seismic", False)]
        strong = [r for r in seismic if getattr(r.combo, "overstrength", False)] or seismic
        worst = None
        for r in strong:
            for x in r.checks:
                if x.id == "hss_splice.pjp_weld" and x.applicable and x.demand > 0:
                    if worst is None or x.ratio > worst.ratio:
                        worst = x
        if worst is not None:
            c = Calc(Method.LRFD, worst.combo)
            clause = f"{SPEC} §D2.5b"
            q = c.step("q", r"\text{tracción de la PJP en la combinación sísmica}",
                       worst.demand, Kind.FORCE_PER_LENGTH, worst.clause)
            need = c.step(r"q_{req}", r"2.0\,q", PJP_FACTOR * q, Kind.FORCE_PER_LENGTH,
                          clause)
            cap = c.step(r"\phi R_n", r"\text{soldadura PJP}", worst.capacity,
                         Kind.FORCE_PER_LENGTH, worst.clause)
            out.append(c.result("hss_splice.seismic_pjp_tension", clause, need, cap,
                                Kind.FORCE_PER_LENGTH))
    if seis.system == "SMF" and _welded(s):
        c = Calc(Method.LRFD, SPEC)
        clause = f"{SPEC} §E3.6g"
        t = min(s.tube_a.t, s.tube_b.t)
        need = c.step("t", r"\text{penetración completa: el espesor de la pared}", t,
                      Kind.THICKNESS, clause)
        throat = t if _cjp(s) else (s.groove.throat if s.kind is HSSSpliceKind.GROOVE
                                    and s.groove is not None else 0.0)
        have = c.step("E", r"\text{garganta de soldadura a tope (CJP o PJP; los filetes "
                      r"no cuentan)}", throat, Kind.THICKNESS, "dato")
        out.append(c.result("hss_splice.seismic_smf_cjp", clause, need, have,
                            Kind.THICKNESS))
    return out
