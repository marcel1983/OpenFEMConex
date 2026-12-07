# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Seismic design of the HSS column splices (AISC 341-22).

The same rules as the splices of W columns (:mod:`openfemconex.splice_seismic`),
for a tube:

* Location (§D2.5a): at least 4 ft (1.2 m) from the beam-to-column connections; with a
  clear height under 8 ft (2.4 m), at half of it. A splice with complete joint
  penetration (W-1 with CJP) may be closer, but not closer than the column depth.
* Required strength (§D2.5b): the combinations with the amplified seismic load (the
  overstrength combinations of the project). Welded splices with net tension under
  them: partial-joint-penetration groove welds with at least 200 % of the required
  strength, and each "flange" with at least ``0.5 RyFy bf tf / αs`` of the smaller
  column. AISC 341 writes these for W columns and says nothing of tubes: here each wall
  of the tube is taken as a flange, which is the axial tension ``0.5 RyFy A / αs`` of
  the smaller tube (combination ``D2.5b``).
* Required shear (§D2.5c): ``Mpc/(αs H)`` about each axis, with ``Mpc`` the smaller
  plastic moment ``Fy Z`` of the two tubes and ``H`` the storey height (combination
  ``D2.5c``).
* Columns of special moment frames (SMF, §E3.6g): welded splices with complete joint
  penetration (g.1), or PJP (g.2) when F_y ≤ 60 ksi, the thicker wall is at least 5 %
  thicker and the effective throat is at least 85 % of the thinner wall (the fillets
  of a butt plate or of a through plate do not qualify); bolted splices (flanges
  and side plates, g.5) for ``RyFy Zx / αs`` of the smaller tube and a shear
  ``ΣMpc/(αs Hc)``, ``Hc`` the clear height (combination ``E3.6g``).

The required strengths that come from expected strengths are divided by ``αs``
(1.0 LRFD, 1.5 ASD). Bolted joints of the SFRS use pretensioned bolts in standard
holes with class A faying surfaces or better (§D2.2).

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
from openfemconex.splice_seismic import (
    FLANGE_SHARE,
    LOCATION,
    PJP_FACTOR,
    SHORT_COLUMN,
    alpha_s,
)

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
    return not (s.kind.flange or s.kind is HSSSpliceKind.SIDE_PLATES)


def _net_tension(conn: HSSSplice, combos: list) -> bool:
    """Whether any seismic combination (the amplified ones if there are) puts part of
    the tube in tension; True without seismic combinations (not known: checked)."""
    seismic = [c for c in combos if getattr(c, "seismic", False)]
    strong = [c for c in seismic if getattr(c, "overstrength", False)] or seismic
    if not strong:
        return True
    sec = min((tube_section(t) for t in (conn.tube_a, conn.tube_b)), key=lambda x: x.A)
    for c in strong:
        f = c.forces()
        if sec.peak_stress(f.N, f.My, f.Mz)[0] > 0:
            return True
    return False


PJP_SMF_FY = 413.7
"""§E3.6g.2: PJP column splices of SMF only with F_y ≤ 60 ksi [MPa]."""


def _smf_pjp_ok(s: HSSSplice) -> bool:
    """§E3.6g.2 conditions on the steel and the walls (the throat is checked apart)."""
    ta, tb = s.tube_a.t, s.tube_b.t
    fy = max(s.tube_a.material.Fy, s.tube_b.material.Fy)
    return fy <= PJP_SMF_FY and max(ta, tb) >= 1.05 * min(ta, tb)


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
        if _welded(s) and _net_tension(s, [c for c in combos if c.method is method]):
            A = min(t.area for t in (s.tube_a, s.tube_b))
            Fy = min(t.material.Fy for t in (s.tube_a, s.tube_b))
            out.append(Combination(f"D2.5b{tag}", method,
                                   {"N": FLANGE_SHARE * seis.Ry * Fy * A / a},
                                   source=f"{SPEC} §D2.5b(b)(2), adaptado a tubos "
                                          "(interpretación del programa: cada pared como "
                                          "un ala): 0.5 RyFy A del tubo menor",
                                   capacity=True))
        if H > 0:
            out.append(Combination(f"D2.5c{tag}", method,
                                   {"Vz": mpc_y / H / a, "Vy": mpc_z / H / a},
                                   source=f"{SPEC} §D2.5c: Mpc/H en cada eje",
                                   capacity=True))
        if seis.system == "SMF" and not _welded(s):
            M = seis.Ry * small[1] / a
            Hc = seis.clear_height or H
            V = sum(r[1] for r in mp) / Hc / a if Hc > 0 else 0.0
            out.append(Combination(f"E3.6g{tag}", method, {"My": M, "Vz": V},
                                   source=f"{SPEC} §E3.6g.5: RyFy Zx y ΣMpc/Hc",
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
        if _cjp(s):  # exception (b): CJP splices may be closer, not under the depth
            need = min(need, max(s.tube_a.d, s.tube_b.d))
        req = c.step(r"h_{req}", r"\text{4 ft (1.2 m), o la mitad de la altura libre si es "
                     r"menor que 8 ft; con CJP, hasta el alto de la columna}", need,
                     Kind.LENGTH, clause)
        have = c.step("h_s", r"\text{empalme sobre la conexión viga-columna}",
                      seis.splice_height, Kind.LENGTH, "dato")
        out.append(c.result("hss_splice.seismic_location", clause, req, have, Kind.LENGTH))
    smf_pjp = (seis.system == "SMF" and s.kind is HSSSpliceKind.GROOVE
               and s.groove is not None and s.groove.weld == "pjp" and _smf_pjp_ok(s))
    if s.kind is HSSSpliceKind.GROOVE and s.groove is not None and s.groove.weld == "pjp" \
            and not smf_pjp:  # §D2.5b(b)(1) does not apply with the exception of E3.6g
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
    if s.kind is HSSSpliceKind.SIDE_PLATES and s.side is not None:
        # §D2.2: bolted joints of the SFRS with pretensioned high-strength bolts; through
        # bolts across a tube go snug-tight (pretension would crush the walls) and blind
        # bolts are not bolts of §J3
        c = Calc(Method.LRFD, SPEC)
        clause = f"{SPEC} §D2.2"
        kind = "pernos ciegos" if s.side.blind is not None else "pernos pasantes ajustados"
        c.step(r"\text{pernos}", rf"\text{{{kind}: sin pretensado de §J3}}", 0.0,
               Kind.DIMENSIONLESS, clause)
        out.append(c.result("hss_splice.seismic_side_bolts", clause, 1.0, 0.0,
                            Kind.DIMENSIONLESS))
    if seis.system == "SMF" and _welded(s):
        c = Calc(Method.LRFD, SPEC)
        t = min(s.tube_a.t, s.tube_b.t)
        if smf_pjp:
            clause = f"{SPEC} §E3.6g.2"
            need = c.step("E_{req}", r"0.85\,t", 0.85 * t, Kind.THICKNESS, clause,
                          t=(t, Kind.THICKNESS))
        else:
            clause = f"{SPEC} §E3.6g.1"
            need = c.step("t", r"\text{penetración completa: el espesor de la pared}", t,
                          Kind.THICKNESS, clause)
        throat = t if _cjp(s) else (s.groove.throat if s.kind is HSSSpliceKind.GROOVE
                                    and s.groove is not None else 0.0)
        have = c.step("E", r"\text{garganta de soldadura a tope (CJP o PJP; los filetes "
                      r"no cuentan)}", throat, Kind.THICKNESS, "dato")
        out.append(c.result("hss_splice.seismic_smf_cjp", clause, need, have,
                            Kind.THICKNESS))
    return out
