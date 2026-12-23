# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Seismic design of the brace connections at the column base (AISC 341-22).

The braces belong to a special (SCBF, Chapter F2) or ordinary (OCBF, Chapter F1)
concentrically braced frame. Their connections, and the base plate that receives
them (D2.6), are designed for the forces the braces can deliver rather than for the
forces of the analysis:

* SCBF (F2.3, F2.6c). Expected strengths of the brace: tension ``RyFyAg``;
  compression ``min(RyFyAg, FneAg/0.877)`` with ``Fne`` of Specification Chapter E
  using ``RyFy`` (the ``1.14 Fcre`` of older editions); post-buckling 0.3 times the
  compression strength. Two analyses (F2.3): (a) every brace at its expected
  strength in tension or compression, (b) the compression braces at their
  post-buckling strength. Each seismic combination (the overstrength ones, when the
  project has them) is replaced by the two analyses; the sign of each brace follows
  the seismic part of its force in that combination. The required strengths are
  divided by ``αs`` (1.0 LRFD, 1.5 ASD). The brace itself is designed with the other
  combinations: in these ones its own yielding and net section rupture are not
  checked (F2.6c.1, exception to Specification J4.1), the effective net area must not
  be less than the gross area (F2.5b(c)) and its other limit states use the expected
  properties ``RyFy`` and ``RtFu`` (A3.2). Detailing: ``KL/r ≤ 200`` (F2.5b(a)), the
  linear ``2t`` clearance of the gusset (F2.6c.3(b)), from the end of the parts that join
  it in a W shape, and the welds of the gusset for ``0.6RyFy tp/αs`` (F2.6c.4).
* OCBF (F1.6a). The connections are designed for the overstrength seismic load,
  not more than ``RyFyAg/αs`` in tension and ``min(RyFyAg, FneAg)/αs`` in
  compression: the brace force of the overstrength combinations is capped at those
  values. The project needs those combinations (Ω0).
* Both: width-to-thickness ratios of the brace, Table D1.1a (moderately ductile in an
  OCBF, F1.5a; highly ductile in an SCBF, F2.5a), with those of the engine
  (:func:`openconex.connections.bracing.seismic.brace_ductility`).

Units: N, mm, MPa.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

from openconex.connections.bracing.seismic import (
    BracedFrame,
    brace_ductility,
    web_ductility,
)
from openconex.connections.moment.seismic import PLATES, SHAPES
from openconex.core.checks import CheckResult
from openconex.core.loads import LoadCombination, Method
from openconex.core.materials import ELECTRODES, SteelGrade
from openconex.kernel.design import WELD, Calc
from openconex.units import Kind

from openfemconex import brace as br

__all__ = ["ANALYSES", "HSS", "SYSTEMS", "BraceSeismic", "Capacity", "alpha_s",
           "capacity", "capacity_combinations", "expected_ratios", "seismic_checks"]

SPEC = "AISC 341-22"
SYSTEMS = ("", "OCBF", "SCBF")
"""No seismic design, ordinary or special concentrically braced frame."""
ANALYSES = {"a": "F2.3(a)", "b": "F2.3(b)"}
"""SCBF analyses: every brace at its expected strength; compression braces at their
post-buckling strength."""
SLENDERNESS = 200.0
POST_BUCKLING = 0.3

HSS: dict[str, tuple[float, float]] = {
    # grade: (R_y, R_t) of hollow structural sections; AISC 341-22 Table A3.2
    "ASTM A500 Gr. B (rectangular)": (1.4, 1.3),
    "ASTM A500 Gr. B (round)": (1.4, 1.3),
    "ASTM A500 Gr. C (rectangular)": (1.3, 1.2),
    "ASTM A500 Gr. C (round)": (1.3, 1.2),
    "ASTM A53 Gr. B": (1.6, 1.2),
    "ASTM A1085": (1.25, 1.15),
}
"""R_y and R_t of HSS and pipe (AISC 341-22 Table A3.2)."""


def expected_ratios(grade: str, kind: str = "shape") -> tuple[float, float] | None:
    """(R_y, R_t) of ``grade`` for ``kind`` ``hss``, ``shape`` or ``plate``."""
    table = {"hss": HSS, "shape": SHAPES, "plate": PLATES}[kind]
    return table.get(grade)


def alpha_s(method: Method) -> float:
    """Force level adjustment factor αs (AISC 341-22 A3.2; 1.0 LRFD, 1.5 ASD)."""
    return 1.0 if method is Method.LRFD else 1.5


@dataclass(frozen=True)
class Capacity:
    """Expected strengths of one brace (nominal, not divided by αs)."""

    Ry: float
    Rt: float
    Fy: float
    Fu: float
    Ag: float
    r: float
    KL: float
    """0: the brace length is not given."""
    Fne: float
    tension: float
    """R_y F_y A_g."""
    compression: float
    """SCBF: min(RyFyAg, FneAg/0.877); OCBF: min(RyFyAg, FneAg)."""
    system: str

    @property
    def post_buckling(self) -> float:
        return POST_BUCKLING * self.compression

    @property
    def slenderness(self) -> float:
        return self.KL / self.r if self.KL and self.r else 0.0


def _section_kind(brace: br.Brace) -> str:
    return "hss" if brace.section.kind is br.BraceKind.HSS else "shape"


def capacity(brace: br.Brace, system: str, steel: SteelGrade) -> Capacity:
    """Expected strengths of ``brace`` of ``steel`` in ``system`` (OCBF or SCBF)."""
    ratios = expected_ratios(steel.name, _section_kind(brace))
    if ratios is None:
        raise ValueError(f"AISC 341-22 Tabla A3.2 no da R_y, R_t para {steel.name}")
    Ry, Rt = ratios
    sec = brace.section
    Ag = sec.area
    r = sec.radius(brace.gusset.thickness)
    KL = brace.k * brace.length
    Fye = Ry * steel.Fy
    T = Fye * Ag
    if KL > 0 and r > 0:
        Fe = math.pi**2 * steel.E / (KL / r) ** 2
        Fne = 0.658 ** (Fye / Fe) * Fye if Fye / Fe <= 2.25 else 0.877 * Fe
    else:
        Fne = Fye / (0.877 if system == "SCBF" else 1.0)  # no length: yield governs
    C = min(T, Fne * Ag / (0.877 if system == "SCBF" else 1.0))
    return Capacity(Ry, Rt, steel.Fy, steel.Fu, Ag, r, KL, Fne, T, C, system)


def capacity_combinations(combos: list[LoadCombination], system: str) -> list[LoadCombination]:
    """The combinations of a project with SCBF braces: each seismic combination (the
    overstrength ones when there are some) becomes the two analyses of F2.3."""
    if system != "SCBF":
        return list(combos)
    seismic = [c for c in combos if c.seismic]
    base = [c for c in seismic if c.overstrength] or seismic
    out = []
    for c in combos:
        if c not in base:
            out.append(c)
            continue
        for key, clause in ANALYSES.items():
            source = f"{c.source}; {SPEC} {clause}" if c.source else f"{SPEC} {clause}"
            out.append(c.model_copy(update={"name": f"{c.name} SCBF-{key}", "source": source}))
    return out


def analysis_of(combo: LoadCombination) -> str:
    """``a`` or ``b`` for the SCBF capacity combinations, else ``""``."""
    for key, clause in ANALYSES.items():
        if combo.source.endswith(f"{SPEC} {clause}"):
            return key
    return ""


@dataclass(frozen=True)
class BraceSeismic:
    """Seismic design of the braces of a project (see the module docstring)."""

    system: str
    quakes: frozenset[str] = frozenset()
    """Names of the seismic load cases (type E)."""
    library: Mapping[str, SteelGrade] = field(default_factory=dict)

    def steel(self, brace: br.Brace) -> SteelGrade:
        return br._grade(brace.grade, self.library)

    def capacity(self, brace: br.Brace) -> Capacity:
        return capacity(brace, self.system, self.steel(brace))

    def applies(self, combo: LoadCombination) -> bool:
        """True for the combinations whose brace forces come from capacity design."""
        if self.system == "SCBF":
            return bool(analysis_of(combo))
        return self.system == "OCBF" and combo.seismic and combo.overstrength

    def _sign(self, brace: br.Brace, combo: LoadCombination) -> float:
        quake = sum(f * brace.forces.get(case, 0.0) for case, f in combo.factors.items()
                    if case in self.quakes)
        total = sum(f * brace.forces.get(case, 0.0) for case, f in combo.factors.items())
        value = quake or total
        return 0.0 if value == 0 else math.copysign(1.0, value)

    def axial(self, brace: br.Brace, combo: LoadCombination) -> float:
        """Brace force of ``combo``, tension positive, divided by αs where it is a
        capacity-design force."""
        P = sum(f * brace.forces.get(case, 0.0) for case, f in combo.factors.items())
        if not self.applies(combo):
            return P
        cap = self.capacity(brace)
        a = alpha_s(combo.method)
        if self.system == "OCBF":
            return min(P, cap.tension / a) if P > 0 else max(P, -cap.compression / a)
        sign = self._sign(brace, combo)
        if sign > 0:
            return cap.tension / a
        if sign < 0:
            post = analysis_of(combo) == "b"
            return -(cap.post_buckling if post else cap.compression) / a
        return 0.0

    def checks(self, brace: br.Brace, combo: LoadCombination, column, library,
               plate_edge: float | None = None) -> list[CheckResult]:
        """Checks of one brace in a capacity-design combination."""
        cap = self.capacity(brace)
        steel = self.steel(brace)
        expected = steel.model_copy(update={"Fy": cap.Ry * steel.Fy, "Fu": cap.Rt * steel.Fu})
        P = self.axial(brace, combo)
        out = br.check_brace(brace, P, column, combo.method, combo.name, library, plate_edge,
                             expected, on_axis=self.system == "SCBF")
        # the brace itself is designed with the other combinations (F2.6c.1 exception)
        skip = {f"brace.{brace.face}.{k}" for k in ("member_yield", "member_rupture")}
        lay = br.reinforcement_layout(brace)
        if lay is not None and self.system == "SCBF":
            # F2.5b(c): the plates are developed on each side of the reduced section
            skip |= {f"brace.{brace.face}.reinforcement_{k}_{side}"
                     for k in ("weld", "base_metal") for side in ("near", "far")}
        out = [r for r in out if r.id not in skip]
        out.insert(0, _force_check(brace, cap, P, combo))
        out.extend(seismic_checks(brace, cap, column, combo, library))
        if lay is not None and self.system == "SCBF":
            out.extend(_reinforcement_development(brace, combo, library))
        return out


def _force_check(brace: br.Brace, cap: Capacity, P: float,
                 combo: LoadCombination) -> CheckResult:
    """Trace of the capacity-design force of the brace (always passes)."""
    pre = f"brace.{brace.face}."
    a = alpha_s(combo.method)
    sys_clause = "F2.3, F2.6c" if cap.system == "SCBF" else "F1.6a"
    clause = f"{SPEC} {sys_clause}, A3.2"
    c = Calc(combo.method, combo.name)
    c.step("R_y", r"\text{Tabla A3.2}", cap.Ry, clause=f"{SPEC} Table A3.2")
    c.step("R_t", r"\text{Tabla A3.2}", cap.Rt, clause=f"{SPEC} Table A3.2")
    T = c.step("T_{exp}", "R_y F_y A_g", cap.tension, Kind.FORCE, clause,
               F_y=(cap.Fy, Kind.STRESS), A_g=(cap.Ag, Kind.AREA))
    if cap.KL:
        c.step("KL/r", "KL/r", cap.slenderness, clause=clause, r=(cap.r, Kind.LENGTH),
               KL=(cap.KL, Kind.LENGTH))
        c.step("F_{ne}", r"\text{AISC 360-22 E3 con } R_y F_y", cap.Fne, Kind.STRESS, clause)
    else:
        c.step("F_{ne}", r"\text{sin longitud: } C_{exp} = R_y F_y A_g", cap.Fne, Kind.STRESS,
               clause)
    if cap.system == "SCBF":
        C = c.step("C_{exp}", r"\min(R_y F_y A_g,\ F_{ne} A_g/0.877)", cap.compression,
                   Kind.FORCE, clause)
        c.step("C_{pb}", r"0.3 C_{exp}", cap.post_buckling, Kind.FORCE, clause)
    else:
        C = c.step("C_{exp}", r"\min(R_y F_y A_g,\ F_{ne} A_g)", cap.compression, Kind.FORCE,
                   clause)
    c.step(r"\alpha_s", r"1.0\ \text{LRFD},\ 1.5\ \text{ASD}", a, clause=f"{SPEC} A3.2")
    if cap.system == "OCBF":
        expr = r"\Omega_0\text{ combinación, limitada a } T_{exp}/\alpha_s,\ C_{exp}/\alpha_s"
    elif P > 0:
        expr = r"T_{exp}/\alpha_s"
    else:
        expr = (r"C_{pb}/\alpha_s" if analysis_of(combo) == "b" else r"C_{exp}/\alpha_s")
    pr = c.step("P_r", expr, P, Kind.FORCE, clause)
    # a trace of the required strength, not a check
    return c.result(pre + "seismic_force", clause, abs(pr), max(T, C) / a, Kind.FORCE,
                    applicable=False)


def _reinforcement_development(brace: br.Brace, combo: LoadCombination,
                               library) -> list[CheckResult]:
    """Fillets and base metal of each reinforcing plate, on each side of the reduced
    section, for the expected strength of the plate R_y F_y t_r b_r/αs (F2.5b(c))."""
    r = brace.reinforcement
    ratios = expected_ratios(r.grade, "plate")
    Ry = ratios[0] if ratios else 1.0
    Fy = br._grade(r.grade, library).Fy
    force = Ry * Fy * r.thickness * r.width / alpha_s(combo.method)
    out = br.reinforcement_checks(brace, 0.0, combo.method, combo.name, library,
                                  force=force, label=r"R_y F_y t_r b_r/\alpha_s")
    keep = ("weld_near", "weld_far", "base_metal_near", "base_metal_far")
    return [x for x in out if x.id.rsplit(".", 1)[-1].removeprefix("reinforcement_") in keep]


def _restrained_s(brace: br.Brace, ec: float, welded: bool) -> float:
    """Largest distance along the brace axis, from the work point, of the restrained
    ends of the gusset edges welded to the plate and to the column."""
    f = br.frame_of(brace, ec)
    edge_plate, edge_column = br.welded_edges(br.gusset_polygon(brace, ec))
    points = [(edge_plate, 0.0)] + ([(0.0, edge_column)] if welded else [])
    return max((u - f.wp[0]) * f.e[0] + (w - f.wp[1]) * f.e[1] for u, w in points)


def seismic_checks(brace: br.Brace, cap: Capacity, column, combo: LoadCombination,
                   library) -> list[CheckResult]:
    """Detailing of AISC 341-22 for the brace (width-to-thickness ratios) and, in an SCBF,
    for the brace and its gusset."""
    pre = f"brace.{brace.face}."
    g = brace.gusset
    system = BracedFrame(cap.system)
    out = [brace_ductility(brace, system, pre, library)]
    if brace.section.kind is br.BraceKind.W:
        out.append(web_ductility(brace, system, pre, library))
    out = [r.model_copy(update={"combo": combo.name}) for r in out]
    if cap.system != "SCBF":
        return out
    # F2.5b(a): slenderness
    if cap.KL:
        clause = f"{SPEC} F2.5b(a)"
        c = Calc(combo.method, combo.name)
        s = c.step("KL/r", "K L / r", cap.slenderness, clause=clause,
                   K=(brace.k, Kind.DIMENSIONLESS), L=(brace.length, Kind.LENGTH),
                   r=(cap.r, Kind.LENGTH))
        out.append(c.result(pre + "slenderness", clause, s, SLENDERNESS, Kind.DIMENSIONLESS))
    # F2.5b(c): effective net area not less than the gross area
    clause = f"{SPEC} F2.5b(c)"
    an, ae = br.net_area(brace)
    lay = br.reinforcement_layout(brace)
    c = Calc(combo.method, combo.name)
    if lay is None:
        c.step("A_n", r"\text{AISC 360-22 B4.3b}", an, Kind.AREA, clause)
        ae = c.step("A_e", r"U A_n\ \text{(AISC 360-22 D3)}", ae, Kind.AREA, clause)
    else:
        c.step("A_n", r"\text{AISC 360-22 B4.3b}", an - lay.area, Kind.AREA, clause)
        c.step("A_r", r"n_r t_r b_r\ \text{(placas de refuerzo)}" if brace.w_end is None
               else r"2 (b_r - 2 (d_h + 1/16)) t_r\ \text{(placas de refuerzo)}", lay.area,
               Kind.AREA, clause)
        ae = c.step("A_e", r"U_r (A_n + A_r)\ \text{(AISC 360-22 D3, } \bar{x}\text{ con "
                    r"las placas)}", ae, Kind.AREA, clause)
    out.append(c.result(pre + "net_area", clause, cap.Ag, ae, Kind.AREA))
    if lay is not None:
        # the plates are at least as strong as the brace
        r = brace.reinforcement
        c = Calc(combo.method, combo.name)
        fyb = c.step("F_{y,arriostre}", r"\text{acero del arriostre}", cap.Fy, Kind.STRESS,
                     clause)
        fyr = c.step("F_{y,placa}", r"\text{acero de las placas}", br._grade(r.grade, library).Fy,
                     Kind.STRESS, clause)
        out.append(c.result(pre + "reinforcement_grade", clause, fyb, fyr, Kind.STRESS))
    # F2.6c.3(b): linear 2t clearance from the brace end to the restraint line
    ec, _, welded = br.column_edge(column, brace.face, g)
    clause = f"{SPEC} F2.6c.3(b)"
    c = Calc(combo.method, combo.name)
    sr = c.step("s_r", r"\text{línea de restricción, desde el punto de trabajo}",
                _restrained_s(brace, ec, welded), Kind.LENGTH, clause)
    gap = c.step("L_{libre}", r"s_{punta} - s_r", brace.tip - sr, Kind.LENGTH, clause,
                 s_punta=(brace.tip, Kind.LENGTH))
    need = c.step("2t", r"2 t_g", 2 * g.thickness, Kind.LENGTH, clause,
                  t_g=(g.thickness, Kind.THICKNESS))
    out.append(c.result(pre + "hinge_clearance", clause, need, gap, Kind.LENGTH))
    # F2.6c.4: welds of the gusset for the shear yield strength of the gusset
    ratios = expected_ratios(g.grade, "plate")
    gs = br._grade(g.grade, library)
    Ry = ratios[0] if ratios else 1.0
    FEXX = ELECTRODES[brace.electrode].FEXX
    a = alpha_s(combo.method)
    edges = [("weld_plate_ductility", g.weld_plate)]
    if welded:
        edges.append(("weld_column_ductility", g.weld_column))
    for key, size in edges:
        clause = f"{SPEC} F2.6c.4"
        c = Calc(combo.method, combo.name)
        c.step("R_y", r"\text{Tabla A3.2 (placas)}", Ry, clause=f"{SPEC} Table A3.2")
        ru = c.step("r_u", r"0.6 R_y F_y t_g / \alpha_s", 0.6 * Ry * gs.Fy * g.thickness / a,
                    Kind.FORCE_PER_LENGTH, clause, F_y=(gs.Fy, Kind.STRESS),
                    t_g=(g.thickness, Kind.THICKNESS))
        rn = c.step("r_n", r"2 \times 0.60 F_{EXX} (0.707 w)",
                    2 * 0.6 * FEXX * size / math.sqrt(2), Kind.FORCE_PER_LENGTH,
                    "AISC 360-22 J2.4", w=(size, Kind.THICKNESS))
        cap_w = c.available(rn, WELD, Kind.FORCE_PER_LENGTH, clause, "r_n")
        out.append(c.result(pre + key, clause, ru, cap_w, Kind.FORCE_PER_LENGTH))
    return out
