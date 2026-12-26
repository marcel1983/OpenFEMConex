# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Seismic design of the beam and column splices (AISC 341-22).

A splice of a member of the seismic force-resisting system (SFRS) is designed for
more than the forces of the analysis. This module adds, to the combinations of the
project, the *capacity combinations* that AISC 341-22 asks for and checks the
requirements that do not depend on the loads. The capacity combinations go through
the same analytic engine as the others, so every limit state of the splice is
checked for them.

Columns of the SFRS (§D2.5):

* Location (§D2.5a): at least 4 ft (1.2 m) from the beam-to-column flange
  connections; with a clear height under 8 ft (2.4 m), at half of it.
* Required strength (§D2.5b): the combinations with the amplified seismic load (the
  overstrength combinations of the project); partial-joint-penetration groove welds
  in tension with at least 200 % of the required strength; each flange splice
  with at least ``0.5 RyFy Af`` of the smaller flange (combination ``D2.5b``).
* Required shear (§D2.5c): ``Mpc/H`` about each axis, with ``Mpc`` the smaller
  plastic moment ``Fy Z`` of the two columns and ``H`` the storey height
  (combination ``D2.5c``).

Columns of special moment frames (SMF, §E3.6g): welded splices with complete joint
penetration groove welds; bolted splices for ``RyFy Zx`` of the smaller column and a
shear ``ΣMpc/H`` (combination ``E3.6g``).

Beams of special moment frames (§E3.5c): the splice must stay out of the protected
zone. Optionally the splice is designed for the expected flexural strength of the
beam, ``RyFy Zx`` (combination ``RyFyZx``).

The required strengths that come from expected strengths are divided by ``αs``
(1.0 LRFD, 1.5 ASD). Bolted joints of the SFRS use pretensioned bolts in standard
holes (§D2.2): they go in the installation notes.

Units: N, mm, MPa.
"""

from __future__ import annotations

from dataclasses import dataclass

from openconex.connections.moment.seismic import PLATES, SHAPES
from openconex.connections.splice.welded import WeldedColumnSplice
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.kernel.design import Calc
from openconex.units import Kind

__all__ = ["SPEC", "SYSTEMS", "SpliceSeismic", "alpha_s", "capacity_combinations",
           "plastic_moduli", "seismic_checks"]

SPEC = "AISC 341-22"
SYSTEMS = ("", "SFRS", "SMF")
"""No seismic design; member of the seismic force-resisting system (§D2.5); member of
a special moment frame (§D2.5 and §E3)."""
LOCATION = 1219.2
"""§D2.5a: 4 ft from the beam-to-column flange connections [mm]."""
SHORT_COLUMN = 2438.4
"""§D2.5a: below 8 ft of clear height the splice goes at half of it [mm]."""
PJP_FACTOR = 2.0
"""§D2.5b: PJP groove welds in tension with 200 % of the required strength."""
FLANGE_SHARE = 0.5
"""§D2.5b: each flange splice with at least 0.5 RyFy Af."""


def alpha_s(method: Method) -> float:
    """Force level adjustment factor αs (AISC 341-22 A3.2; 1.0 LRFD, 1.5 ASD)."""
    return 1.0 if method is Method.LRFD else 1.5


def plastic_moduli(shape) -> tuple[float, float]:
    """(Zx, Zy) of an I-shape from its plates [mm³] (without the fillets)."""
    d, bf, tf, tw = shape.d, shape.bf, shape.tf, shape.tw
    hw = d - 2 * tf
    return bf * tf * (d - tf) + tw * hw ** 2 / 4, tf * bf ** 2 / 2 + hw * tw ** 2 / 4


@dataclass(frozen=True)
class SpliceSeismic:
    """Seismic data of one splice."""

    system: str
    """``SFRS`` or ``SMF`` (see ``SYSTEMS``)."""
    Ry: float
    """Expected yield ratio of the member steel (Table A3.2)."""
    splice_height: float = 0.0
    """Column: distance from the beam-to-column flange connection below to the
    splice [mm] (0: not checked)."""
    clear_height: float = 0.0
    """Column: clear height between the beam-to-column connections [mm]."""
    story_height: float = 0.0
    """Column: storey height H for the required shear [mm] (0: no D2.5c combination)."""
    distance: float = 0.0
    """Beam: distance from the face of the column to the splice [mm]."""
    protected: float = 0.0
    """Beam: length of the protected zone from the face of the column [mm]."""
    expected: bool = False
    """Beam: design the splice for RyFy Zx."""


def expected_Ry(grade: str, plates: bool = False) -> float | None:
    """R_y of a shape, rolled or made of ``plates``; None if the grade is not tabulated."""
    row = (PLATES if plates else SHAPES).get(grade)
    return row[0] if row else None


def _column(splice) -> bool:
    return hasattr(splice, "upper")


def capacity_combinations(splice, s: SpliceSeismic, combos: list) -> list:
    """The capacity combinations of AISC 341-22 for this splice, one set per design
    method of the project (``splice_project.Combination``)."""
    from openfemconex.splice_project import Combination

    if not s.system:
        return []
    methods = sorted({c.method for c in combos}, key=lambda m: m.value) or [Method.LRFD]
    out = []
    for method in methods:
        a = alpha_s(method)
        tag = "" if len(methods) == 1 else f" {method.value}"
        if _column(splice):
            up, low = splice.upper, splice.lower
            small = min((up, low), key=lambda sh: plastic_moduli(sh)[0])
            Fy = small.material.Fy
            Af = min(up.bf * up.tf, low.bf * low.tf)
            T = FLANGE_SHARE * s.Ry * Fy * Af / a
            out.append(Combination(f"D2.5b{tag}", method, M=T * up.d,
                                   source=f"{SPEC} §D2.5b: 0.5 RyFy Af por ala"))
            Mpc = [min(plastic_moduli(sh)[k] * sh.material.Fy for sh in (up, low))
                   for k in (0, 1)]
            if s.story_height > 0:
                out.append(Combination(f"D2.5c{tag}", method, V=Mpc[0] / s.story_height / a,
                                       Vw=Mpc[1] / s.story_height / a,
                                       source=f"{SPEC} §D2.5c: Mpc/H en cada eje"))
            bolted = not (isinstance(splice, WeldedColumnSplice) and splice.joint != "shop_welded")
            if s.system == "SMF" and bolted:
                M = s.Ry * Fy * plastic_moduli(small)[0] / a
                sum_mpc = sum(plastic_moduli(sh)[0] * sh.material.Fy for sh in (up, low))
                V = sum_mpc / s.story_height / a if s.story_height > 0 else 0.0
                out.append(Combination(f"E3.6g{tag}", method, M=M, V=V,
                                       source=f"{SPEC} §E3.6g: RyFy Zx y ΣMpc/H"))
        elif s.system == "SMF" and s.expected:
            beam = splice.beam
            M = s.Ry * beam.material.Fy * plastic_moduli(beam)[0] / a
            V = max((abs(c.V) for c in combos if c.method is method), default=0.0)
            out.append(Combination(f"RyFyZx{tag}", method, M=M, V=V,
                                   source=f"{SPEC} §E3: resistencia esperada de la viga"))
    return out


def seismic_checks(splice, s: SpliceSeismic, results: list) -> list[CheckResult]:
    """The requirements of AISC 341-22 that are not a capacity combination: location of
    the splice, PJP welds in tension at 200 % and CJP welds in SMF columns.
    ``results`` are the ``ComboResult`` of the project combinations."""
    if not s.system:
        return []
    out: list[CheckResult] = []
    combo = f"{SPEC}"
    if _column(splice):
        if s.splice_height > 0:
            c = Calc(Method.LRFD, combo)
            clause = f"{SPEC} §D2.5a"
            need = LOCATION
            if 0 < s.clear_height < SHORT_COLUMN:
                need = s.clear_height / 2
            req = c.step(r"h_{req}", r"\text{4 ft (1.2 m), o la mitad de la altura libre si "
                         r"es menor que 8 ft}", need, Kind.LENGTH, clause)
            have = c.step("h_s", r"\text{empalme sobre la conexión viga-columna}",
                          s.splice_height, Kind.LENGTH, "dato")
            out.append(c.result("splice.seismic_location", clause, req, have, Kind.LENGTH))
        pjp = isinstance(splice, WeldedColumnSplice) and splice.joint == "pjp"
        if pjp:
            seismic = [r for r in results if getattr(r.combo, "seismic", False)]
            strong = [r for r in seismic if getattr(r.combo, "overstrength", False)] or seismic
            worst = None
            for r in strong:
                for x in r.checks:
                    if x.id == "splice.flange_pjp" and x.applicable and x.demand > 0:
                        if worst is None or x.ratio > worst.ratio:
                            worst = x
            if worst is not None:
                c = Calc(Method.LRFD, worst.combo)
                clause = f"{SPEC} §D2.5b"
                T = c.step("T", r"\text{tracción del ala en la combinación sísmica}",
                           worst.demand, Kind.FORCE, worst.clause)
                need = c.step(r"T_{req}", r"2.0\,T", PJP_FACTOR * T, Kind.FORCE, clause)
                cap = c.step(r"\phi R_n", r"\text{soldadura PJP del ala}", worst.capacity,
                             Kind.FORCE, worst.clause)
                out.append(c.result("splice.seismic_pjp_tension", clause, need, cap,
                                    Kind.FORCE))
        if s.system == "SMF" and isinstance(splice, WeldedColumnSplice) \
                and splice.joint != "shop_welded":
            c = Calc(Method.LRFD, combo)
            clause = f"{SPEC} §E3.6g"
            tf = min(splice.upper.tf, splice.lower.tf)
            need = c.step("t_f", r"\text{penetración completa: el espesor del ala}", tf,
                          Kind.THICKNESS, clause)
            throat = tf if splice.joint == "cjp" else splice.flange_throat
            have = c.step("E", r"\text{garganta efectiva de la soldadura del ala}", throat,
                          Kind.THICKNESS, "dato")
            out.append(c.result("splice.seismic_smf_cjp", clause, need, have,
                                Kind.THICKNESS))
    elif s.system == "SMF":
        c = Calc(Method.LRFD, combo)
        clause = f"{SPEC} §E3.5c"
        zone = c.step("L_{pz}", r"\text{zona protegida desde la cara de la columna}",
                      s.protected or splice.beam.d * 1.5, Kind.LENGTH,
                      "dato" if s.protected else f"{clause}: 1.5 d si no se indica")
        have = c.step("x_s", r"\text{cara de la columna al empalme}", s.distance,
                      Kind.LENGTH, "dato")
        out.append(c.result("splice.seismic_protected_zone", clause, zone, have,
                            Kind.LENGTH))
    return out
