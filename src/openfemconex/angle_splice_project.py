# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Bolted splice of single angles (L) or double angles back to back (2L), saved in a
project file.

An entry of ``openfemconex.connections`` with ``type`` ``angle_splice`` holds the
configuration (``configuration``, one of :data:`CONFIGURATIONS`), the angle of each
member (``angle_a`` and ``angle_b``, a single angle of the AISC catalogue; ``angle_b``
empty is the same as ``angle_a``), their steel, which leg is the long one
(``long_leg``), the gap between the backs of a 2L (``back_gap``) and between the member
ends (``joint_gap``), the bolts, and one block per leg (``v`` the vertical leg, the
back-to-back leg of a 2L; ``h`` the horizontal leg) with its bolt lines and its splice
plate. Nested configurations take the splice angle from ``splice_angle``. Every
dimension is editable: the connection is parametric.

The load cases give the forces of the whole member at the joint: N (tension positive),
V_y and V_z, M_y (in the plane of the vertical legs) and M_z (in the plane of the
horizontal legs). The analytic checks are those of OpenConex
(:mod:`openconex.connections.splice.angle`); this module maps the project data to that
engine, runs every load combination, keeps the bolt layout checks (§J3.4 to §J3.6) in a
block of their own and writes the report.
"""

from __future__ import annotations

import copy
import datetime as dt
from dataclasses import dataclass, field
from typing import Any

from openconex.connections.splice.angle import (
    Angle,
    AngleForces,
    AngleSplice,
    AngleSpliceKind,
    LegSplice,
    SpliceAngle,
    check_angle_splice,
    detailing_checks,
    leg_forces,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import BOLTS, STEELS
from openconex.core.model import BoltSpec, HoleType, Threads
from openconex.core.shapes import aisc_shapes
from openconex.kernel.bolts import SlipClass
from openconex.units import Kind, UnitSystem

from openfemconex import own_sections
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.end_plate_project import _Reader, _text
from openfemconex.i18n import tr
from openfemconex.own_sections import why
from openfemconex.verdict import CheckSet, summary_row

__all__ = ["CASE_KEYS", "CONFIGURATIONS", "KINDS", "METHODS", "TEMPLATE", "TYPE",
           "AngleResults", "ComboResult", "Combination", "build", "case_values",
           "combinations", "is_double", "kind_of", "new_connection", "report_blocks",
           "report_docx", "report_html", "run", "summary", "wants_curve"]

TYPE = "angle_splice"
KIND_L = "splice_angle"
"""Key of the Agregar conexión dialog (and of its icon): single angle."""
KIND_2L = "splice_double_angle"
"""The same with two angles back to back."""
KINDS = (KIND_L, KIND_2L)

CONFIGURATIONS: dict[str, tuple[str, str]] = {
    "one_leg": ("L-1", "Cubreplaca en un ala"),
    "both_legs": ("L-2", "Cubreplacas en ambas alas"),
    "nested": ("L-3", "Ángulo de empalme interior"),
    "double_plates": ("2L-1", "Cubreplacas por angular"),
    "double_central": ("2L-2", "Placa central a doble corte"),
    "double_nested": ("2L-3", "Ángulos de empalme interiores"),
}
"""Configuration: (short name, Spanish title)."""
SINGLE = ("one_leg", "both_legs", "nested")
DOUBLE = ("double_plates", "double_central", "double_nested")

LEGS = {"v": "Ala vertical", "h": "Ala horizontal"}
CASE_KEYS = ("N", "Vy", "Vz", "My", "Mz")
"""Forces of the member at the joint: N (tension positive), shears and moments."""
METHODS = ("LRFD", "ASD")
HOLES = {"STD": HoleType.STANDARD, "OVS": HoleType.OVERSIZED, "SSL": HoleType.SHORT_SLOT}

LEG_DEFAULTS: dict[str, dict[str, Any]] = {
    "v": {"rows": 3, "lines": 1, "spacing": "50 mm", "gage": "76.2 mm", "gage2": "",
          "lev_member": "28.75 mm", "lev_plate": "30 mm", "width": "5 1/2 in",
          "thickness": "5/8 in", "edge": ""},
    "h": {"rows": 2, "lines": 2, "spacing": "50 mm", "gage": "50 mm", "gage2": "65 mm",
          "lev_member": "23.4 mm", "lev_plate": "34.5 mm", "width": "5 1/2 in",
          "thickness": "5/8 in", "edge": ""},
}

TEMPLATE: dict[str, Any] = {
    "type": TYPE, "name": "Empalme de angulares",
    "configuration": "double_plates",
    "angle_a": "L6X6X3/8", "angle_b": "", "grade": "ASTM A36", "long_leg": "v",
    "back_gap": "3 in", "joint_gap": "1/8 in", "curve": False,
    "plate_grade": "ASTM A572 Gr. 50",
    "one_leg": "h", "h_plates": True,
    "splice_angle": "L5X5X3/8", "splice_angle_grade": "ASTM A36",
    "bolts": {"bolt_diameter": "5/8 in", "bolt_grade": "ASTM F3125 Gr. A325",
              "bolt_threads": "N", "hole": "STD", "slip_critical": False,
              "slip_class": "A", "filler_developed": False},
    "v": dict(LEG_DEFAULTS["v"]),
    "h": dict(LEG_DEFAULTS["h"]),
    "cases": [{"name": "LE1", "type": "D", "N": "421 kN"}],
    "combinations": {"methods": ["LRFD"], "include_code": False,
                     "custom": [{"name": "LE1", "method": "LRFD",
                                 "factors": {"LE1": 1.0}}]},
}
"""A new connection: the bottom chord splice of the validation case (2L6×6×3/8 A36 with
3 in. between the backs, 5/8 in. plates on each leg of each angle, 28 A325 bolts of
5/8 in.) under its factored tension N = 421 kN."""

L_TEMPLATE: dict[str, Any] = {
    **copy.deepcopy(TEMPLATE), "configuration": "both_legs", "angle_a": "L4X4X3/8",
    "v": {**LEG_DEFAULTS["v"], "rows": 3, "gage": "2 1/2 in", "lev_member": "1 1/4 in",
          "lev_plate": "1 1/4 in", "spacing": "3 in", "width": "3 1/2 in",
          "thickness": "3/8 in"},
    "h": {**LEG_DEFAULTS["h"], "rows": 3, "lines": 1, "gage": "2 1/2 in", "gage2": "",
          "lev_member": "1 1/4 in", "lev_plate": "1 1/4 in", "spacing": "3 in",
          "width": "3 1/2 in", "thickness": "3/8 in"},
    "splice_angle": "L3X3X3/8",
    "cases": [{"name": "D", "type": "D", "N": "40 kN"},
              {"name": "L", "type": "L", "N": "60 kN"}],
    "combinations": {"methods": ["LRFD"]},
}
"""A new single-angle splice: an L4×4×3/8 diagonal with plates on both legs."""


def new_connection(name: str = "", kind: str = KIND_2L) -> dict[str, Any]:
    data = copy.deepcopy(L_TEMPLATE if kind == KIND_L else TEMPLATE)
    if name:
        data["name"] = name
    return data


def wants_curve(data: dict[str, Any]) -> bool:
    """Whether "Resolver" adds the force-elongation curve of the splice (optional,
    ``curve``)."""
    return bool(data.get("curve"))


def is_double(data: dict[str, Any]) -> bool:
    return str(data.get("configuration") or "") in DOUBLE


def kind_of(data: dict[str, Any]) -> str:
    """Key of the Agregar conexión dialog (and of its icon) of an entry."""
    return KIND_2L if is_double(data) else KIND_L


# -- model ------------------------------------------------------------------------------
def _steel(grade: str, what: str):
    if grade not in STEELS:
        raise ValueError(f"acero desconocido para {what}: {grade}")
    return STEELS[grade]


def _angle_row(name: str, what: str):
    label = _text(name).upper().replace(" ", "")
    if label.startswith("2L"):
        label = label[1:]
    try:
        row = aisc_shapes().get(label)
    except Exception as exc:
        raise ValueError(f"perfil no válido para {what}: {name}{why(name)}") from exc
    if row.type != "L":
        raise ValueError(f"{what} debe ser un ángulo (L): {name}")
    return row


def _angle(name: str, grade: str, long_leg: str, what: str) -> Angle:
    row = _angle_row(name, what)
    steel = _steel(grade, what)
    long, short = max(row["d"], row["b"]), min(row["d"], row["b"])
    v, h = (long, short) if long_leg != "h" else (short, long)
    return Angle(v, h, row["t"], steel.Fy, steel.Fu, kdes=row.properties.get("kdes") or 0.0,
                 name=row.label, A=row["A"])


def _int(block: dict[str, Any], key: str, label: str, default: int = 1) -> int:
    value = block.get(key)
    if value in (None, ""):
        return default
    n = int(value)
    if n < 1:
        raise ValueError(f"{label} debe ser al menos 1")
    return n


def _bolt(data: dict[str, Any], r: _Reader) -> BoltSpec:
    b = data.get("bolts") or {}
    grade = b.get("bolt_grade") or "ASTM F3125 Gr. A325"
    if grade not in BOLTS:
        raise ValueError(f"grado de perno desconocido: {grade}")
    hole = HOLES.get(str(b.get("hole") or "STD"))
    if hole is None:
        raise ValueError(f"tipo de agujero desconocido: {b.get('hole')}")
    return BoltSpec(diameter=r.need(b, "bolt_diameter", "el diámetro de los pernos"),
                    grade=grade, threads=Threads(b.get("bolt_threads") or "N"), hole=hole)


def _leg(key: str, data: dict[str, Any], r: _Reader, bolt: BoltSpec, steel,
         plate: bool) -> LegSplice:
    block = data.get(key) or {}
    name = LEGS[key].lower()
    lines = _int(block, "lines", f"líneas del {name}")
    return LegSplice(
        bolt, rows=_int(block, "rows", f"filas del {name}"),
        spacing=r.q(block.get("spacing"), Kind.LENGTH, 0.0),
        gage=r.need(block, "gage", f"el gramil del {name}"),
        lev_member=r.need(block, "lev_member", f"la distancia al extremo del tramo ({name})"),
        lev_plate=r.need(block, "lev_plate", f"la distancia al extremo de la placa ({name})"),
        lines=lines, gage2=r.q(block.get("gage2"), Kind.LENGTH, 0.0) if lines > 1 else 0.0,
        width=r.need(block, "width", f"el ancho de la cubreplaca ({name})") if plate else 0.0,
        thickness=(r.need(block, "thickness", f"el espesor de la cubreplaca ({name})",
                          Kind.THICKNESS) if plate else 0.0),
        Fy=steel.Fy if plate else 0.0, Fu=steel.Fu if plate else 0.0,
        edge=r.q(block.get("edge"), Kind.LENGTH, 0.0) or None if plate else None)


def build(data: dict[str, Any], units: UnitSystem) -> AngleSplice:
    """The OpenConex model of a project entry."""
    r = _Reader(units)
    config = str(data.get("configuration") or "double_plates")
    if config not in CONFIGURATIONS:
        raise ValueError(f"configuración desconocida: {config}")
    kind = AngleSpliceKind(config)
    grade = data.get("grade") or "ASTM A36"
    long_leg = str(data.get("long_leg") or "v")
    a = _angle(data.get("angle_a") or "", grade, long_leg, "el tramo A")
    b = (_angle(data["angle_b"], grade, long_leg, "el tramo B")
         if _text(data.get("angle_b")) else a)
    if abs(a.leg_v - b.leg_v) > 1.0 or abs(a.leg_h - b.leg_h) > 1.0:
        raise ValueError("los dos tramos deben tener las mismas alas (solo puede cambiar el "
                         "espesor)")
    bolt = _bolt(data, r)
    steel = _steel(data.get("plate_grade") or "ASTM A572 Gr. 50", "las cubreplacas")
    nested = kind.nested
    v = h = None
    if config == "one_leg":
        which = str(data.get("one_leg") or "h")
        if which == "v":
            v = _leg("v", data, r, bolt, steel, True)
        else:
            h = _leg("h", data, r, bolt, steel, True)
    else:
        v = _leg("v", data, r, bolt, steel, not nested)
        if config != "double_central" or data.get("h_plates", True):
            h = _leg("h", data, r, bolt, steel, not nested)
    splice_angle = None
    if nested:
        sa = _angle(data.get("splice_angle") or "", data.get("splice_angle_grade")
                    or "ASTM A36", long_leg, "el ángulo de empalme")
        splice_angle = SpliceAngle(sa.leg_v, sa.leg_h, sa.t, sa.Fy, sa.Fu)
    bo = data.get("bolts") or {}
    return AngleSplice(
        kind, a, b, v=v, h=h, splice_angle=splice_angle,
        back_gap=r.q(data.get("back_gap"), Kind.LENGTH, 0.0) if kind.double else 0.0,
        joint_gap=r.q(data.get("joint_gap"), Kind.LENGTH, 0.0),
        filler_developed=bool(bo.get("filler_developed")),
        slip_critical=bool(bo.get("slip_critical")),
        slip_class=SlipClass(str(bo.get("slip_class") or "A")))


# -- combinations and checks -------------------------------------------------------------
def _kind(key: str) -> Kind:
    return Kind.MOMENT if key.startswith("M") else Kind.FORCE


@dataclass
class Combination:
    name: str
    method: Method = Method.LRFD
    values: dict[str, float] = field(default_factory=dict)
    """Factored forces by ``CASE_KEYS``."""
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""

    def forces(self) -> AngleForces:
        return AngleForces(**{k: self.values.get(k, 0.0) for k in CASE_KEYS})

    def any_load(self) -> bool:
        return any(self.values.values())


@dataclass
class ComboResult(CheckSet):
    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results of this combination, when solved."""


@dataclass
class AngleResults:
    combos: list[ComboResult]
    detailing: list[CheckResult] = field(default_factory=list)
    """Bolt spacing and edge distances (§J3.4 to §J3.6) and fit, independent of the
    loads."""
    curve: Any = None

    @property
    def ok(self) -> bool:
        return all(r.ok for r in self.combos) and all(
            c.status.value != "ng" for c in self.detailing)

    def all_checks(self) -> list[CheckResult]:
        return [c for r in self.combos for c in r.all_checks] + self.detailing


def case_values(data: dict[str, Any], units: UnitSystem) -> dict[str, dict[str, float]]:
    """Forces of each load case, in N and N·mm."""
    r = _Reader(units)
    return {_text(c.get("name")): {k: r.q(c.get(k), _kind(k), 0.0) for k in CASE_KEYS}
            for c in data.get("cases") or []}


def combinations(data: dict[str, Any], units: UnitSystem) -> list[Combination]:
    """Factored forces of every combination of the load cases."""
    from openfemconex.load_cases import factored, load_combinations

    values = case_values(data, units)
    out = []
    for combo in load_combinations(data.get("cases") or [], data.get("combinations"),
                                   METHODS):
        f = factored(combo, values)
        out.append(Combination(combo.name, combo.method,
                               {k: f.get(k, 0.0) for k in CASE_KEYS},
                               factors=dict(combo.factors), source=combo.source))
    return out


def check(conn: AngleSplice, c: Combination) -> list[CheckResult]:
    """Limit states of one combination."""
    return check_angle_splice(conn, c.forces(), c.method, c.name)


def run(data: dict[str, Any], units: UnitSystem) -> AngleResults:
    """Analytic checks of every combination and the bolt layout once."""
    conn = build(data, units)
    out = [ComboResult(c, check(conn, c)) for c in combinations(data, units)]
    layout = [x.model_copy(update={"combo": DETAIL_COMBO}) for x in detailing_checks(conn)]
    return AngleResults(out, layout)


def bolt_count(conn: AngleSplice) -> int:
    """Bolts of the whole splice (both sides, every angle; the central plate bolts go
    through both angles)."""
    n = 0
    for leg, sp in conn.legs():
        per_angle = 1 if conn.central(leg) else conn.angles
        n += 2 * sp.rows * sp.lines * per_angle
    return n


def summary(data: dict[str, Any]) -> str:
    """One line for the project tree."""
    config = str(data.get("configuration") or "")
    short, title = CONFIGURATIONS.get(config, ("?", "?"))
    angle = _text(data.get("angle_a")) or "?"
    member = f"2{angle}" if config in DOUBLE else angle
    b = data.get("bolts") or {}
    return f"{member}, {short} {tr(title).lower()}" + tr(", pernos de {d}",
                                                         d=b.get("bolt_diameter", "?"))


# -- report ----------------------------------------------------------------------------
def _leg_text(key: str, block: dict[str, Any], sp, conn: AngleSplice) -> str:
    lines = (tr("{lines} líneas (gramil {gage} desde el talón, {gage2} entre líneas)",
                lines=sp.lines, gage=block.get("gage"), gage2=block.get("gage2"))
             if sp.lines > 1 else tr("1 línea a {gage} del talón", gage=block.get("gage")))
    text = tr("{rows} filas por lado a {s}, {lines}; a {member} del extremo del tramo y "
              "{plate} del extremo de la placa", rows=sp.rows, s=block.get("spacing"),
              lines=lines, member=block.get("lev_member"), plate=block.get("lev_plate"))
    if not conn.kind.nested:
        where = tr("placa central entre las alas verticales" if conn.central(key)
                   else "cubreplaca")
        text += f"; {where} {block.get('width')} × {block.get('thickness')}"
    return text


def _data_rows(data: dict[str, Any], conn: AngleSplice) -> list[list[str]]:
    config = str(data.get("configuration"))
    short, title = CONFIGURATIONS[config]
    a, b = conn.member_a, conn.member_b
    bo = data.get("bolts") or {}
    threads = tr("rosca excluida" if bo.get("bolt_threads") == "X" else "rosca incluida")
    member = tr("2L espalda con espalda" if conn.kind.double else "L sencillo")
    parts = (tr("tramo A {a}, tramo B {b}", a=a.name, b=b.name) if b is not a
             else tr("tramo A {a} a los dos lados", a=a.name))
    rows = [["Configuración", f"{short}: {tr(title)}"],
            ["Miembro", tr("{member}; {parts}, {grade}; ala vertical {v} mm, horizontal "
                           "{h} mm", member=member, parts=parts, grade=data.get("grade"),
                           v=f"{a.leg_v:.1f}", h=f"{a.leg_h:.1f}")]]
    if conn.kind.double:
        rows.append(["Separación entre espaldas", f"{data.get('back_gap')}"])
    rows.append(["Separación entre tramos", f"{data.get('joint_gap')}"])
    rows.append(["Pernos", tr("{grade} de {d}, {threads}, agujero {hole}",
                              grade=bo.get("bolt_grade"), d=bo.get("bolt_diameter"),
                              threads=threads, hole=bo.get("hole") or "STD")
                 + (tr("; de deslizamiento crítico, clase {cls}",
                       cls=bo.get("slip_class") or "A") if conn.slip_critical else "")
                 + tr("; {n} en total", n=bolt_count(conn))])
    for key, sp in conn.legs():
        rows.append([LEGS[key], _leg_text(key, data.get(key) or {}, sp, conn)])
    if conn.kind.nested:
        rows.append(["Ángulo de empalme", f"{data.get('splice_angle')}, "
                                          f"{data.get('splice_angle_grade')}"])
    else:
        rows.append(["Acero de las cubreplacas", f"{data.get('plate_grade')}"])
    return rows


def _loads_blocks(data: dict[str, Any], results: AngleResults, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    values = case_values(data, units)
    rows = [[name, str(c.get("type", "")), *[fmt(values[name][k], _kind(k), units)
                                              for k in CASE_KEYS]]
            for c in data.get("cases") or [] for name in [_text(c.get("name"))]]
    combos = [[r.combo.name, r.combo.method.value,
               combination_text(r.combo.factors) if r.combo.factors else "—",
               *[fmt(r.combo.values.get(k, 0.0), _kind(k), units) for k in CASE_KEYS]]
              for r in results.combos]
    heads = ["N", "Vy", "Vz", "My", "Mz"]
    return [
        ("h2", "Cargas"),
        ("p", "Fuerzas del miembro completo en la junta: N axial (tracción positiva), Vy a "
              "lo largo de las alas horizontales, Vz a lo largo de las verticales, My en el "
              "plano de las alas verticales y Mz en el de las horizontales.", ""),
        ("table", ["Caso", "Tipo", *heads], rows, set()),
        ("table", ["Combinación", "Método", "Factores", *heads], combos, set()),
    ]


def _legs_text(conn: AngleSplice, c: Combination) -> str:
    parts = []
    for side, member in (("A", conn.member_a), ("B", conn.member_b)):
        lf = leg_forces(conn, member, c.forces(), c.method, c.name)
        legs = ", ".join(f"{tr(LEGS[k]).lower()} {v.F / 1e3:.1f} kN" for k, v in lf.items())
        parts.append(tr("tramo {side}: {legs}", side=side, legs=legs))
    per = tr(" por angular") if conn.kind.double else ""
    return tr("Fuerza axial de cada ala{per} — ", per=per) + "; ".join(parts) + "."


def _fem_blocks(side, units: UnitSystem, figures: dict | None, figure_base: str,
                analytic: list[CheckResult]) -> list:
    """Results, figures and checks of the CalculiX model of one combination, next to the
    analytic design of the same combination (``analytic``)."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block

    r, m = side.results, side.model
    by_id = {c.id: c for c in analytic if c.applicable}
    rows = []
    for leg in ("v", "h"):
        forces = [f for b, f in zip(m.bolts, r.bolt_forces) if b.leg == leg]
        if not forces:
            continue
        found = [by_id[i].ratio for i in (f"angle_splice.{leg}_bolts_a",
                                          f"angle_splice.{leg}_bolts_b") if i in by_id]
        rows.append([tr("Perno más cargado del {leg} (un plano de corte)",
                        leg=tr(LEGS[leg]).lower()),
                     fmt(max(forces), Kind.FORCE, units),
                     tr("razón {ratio}", ratio=f"{max(found):.2f}") if found else "—"])
    rows += [["Alargamiento del empalme (entre las secciones de medida)",
              fmt(r.elongation, Kind.LENGTH, units), "—"],
             ["Deformación plástica máxima de los ángulos (zona del empalme)",
              f"{100 * r.member_peeq:.2f} %", "—"],
             ["Deformación plástica máxima de las placas o ángulos de empalme",
              f"{100 * r.element_peeq:.2f} %", "—"],
             ["Incrementos y tiempo de CalculiX", f"{r.increments}, {r.seconds:.0f} s", "—"]]
    state = ([] if r.converged else
             [("p", tr("El análisis no convergió: llegó al {percent} % de la carga. Los "
                       "resultados son los del último incremento resuelto.",
                       percent=f"{100 * r.fraction:.0f}"), "ng")])
    vtu = getattr(side, "vtu", None)
    figs = [(c, f"{figure_base}{f}") for c, f in (figures or {}).get(
        vtu.name if vtu is not None else "", []) if f]
    out = [("h3", "Modelo CalculiX"), *state,
           ("table", ["Resultado", "FEM", "Diseño analítico"], rows, {1, 2})]
    if figs:
        out.append(("figs", "Resultados del modelo", figs, False))
    out += [("h3", "Verificaciones con demandas del FEM"), _checks_block(side.checks, units)]
    return out


def report_blocks(data: dict[str, Any], results: AngleResults, units: UnitSystem,
                  info: dict[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: dict | None = None) -> list:
    """Calculation report of one angle splice, as the blocks of ``openfemconex.report``:
    data, bolt layout, loads, the checks of each combination with their traces and the
    common closing."""
    from openfemconex.angle_splice_advice import (
        installation_notes,
        limitations,
        recommendations,
    )
    from openfemconex.report import (
        _checks_block,
        _traces_block,
        check_title,
        closing_blocks,
    )

    conn = build(data, units)
    name = data.get("name") or tr("Empalme de angulares")
    fem_figures = fem_figures or {}
    solved = any(r.fem for r in results.combos) or results.curve is not None
    live = [x for x in results.all_checks() if x.applicable]
    worst = max(live, key=lambda x: x.ratio, default=None)
    short, title = CONFIGURATIONS[str(data.get("configuration"))]
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", tr("{name}: empalme apernado de {member}, {short} {title}",
                                   name=name, member=tr("angulares dobles" if conn.kind.double
                                                        else "angular"),
                                   short=short, title=tr(title).lower())),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", "AISC 360-22 (Capítulos D, H y J) y Manual AISC 16.ª ed. "
                              "(Partes 7 y 9)"),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", "Modelo de elementos finitos con CalculiX y verificaciones analíticas."
         if solved else "Cálculo analítico.", "note"),
        ("verdict", results.ok, tr(". Rige: {check} ({combo}), ratio {ratio}.",
                                   check=check_title(worst), combo=tr(worst.combo),
                                   ratio=f"{worst.ratio:.2f}") if worst else "."),
        ("h2", "Datos"),
        ("table", ["Elemento", "Datos"], _data_rows(data, conn), set()),
    ]
    if picture:
        blocks.append(("figs", "Conexión", [("Vista 3D", f"{figure_base}conexion.png")],
                       False))
    if figures:
        blocks.append(("figs", "Esquemas",
                       [("Configuraciones", f"{figures}/angulares_configuraciones.png"),
                        ("Cómo viaja la fuerza", f"{figures}/angulares_fuerzas.png")],
                       False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    if results.detailing:
        blocks += [("h2", DETAIL_COMBO),
                   ("p", "Separación mínima y máxima entre pernos (§J3.4, §J3.6), distancias "
                         "a los bordes de los angulares y de las cubreplacas (§J3.5, Tabla "
                         "J3.4), gramil fuera del filete y ajuste de las placas en la "
                         "separación del 2L. No dependen de las cargas: un perno fuera de "
                         "estos límites es un error de la disposición.", ""),
                   _checks_block(results.detailing, units),
                   _traces_block(results.detailing, units)]
    blocks += _loads_blocks(data, results, units)
    for r in results.combos:
        c = r.combo
        blocks += [("h2", tr("Combinación {name} ({method})", name=c.name,
                             method=c.method.value)),
                   ("p", _legs_text(conn, c), "")]
        if r.worst:
            blocks.append(("verdict", r.ok, tr(" · rige: {check} (ratio {ratio})",
                                               check=check_title(r.worst),
                                               ratio=f"{r.worst.ratio:.2f}")))
        for side in r.fem:
            blocks += _fem_blocks(side, units, fem_figures, figure_base, r.checks)
        if not r.fem:
            blocks.append(("p", "Esta combinación no se resolvió con CalculiX: solo tiene "
                                "las verificaciones analíticas.", "note"))
        blocks += [("h3", "Verificaciones analíticas"), _checks_block(r.checks, units),
                   ("h3", "Traza de cálculo"), _traces_block(r.all_checks, units)]
    if results.curve is not None:
        from openfemconex.angle_fem import curve_blocks

        curve = fem_figures.get("curva", "")
        blocks += curve_blocks(results.curve, units, f"{figure_base}{curve}" if curve else "")
    rows = [summary_row(r.combo.name, bool(r.fem), r.fem_checks, r.checks)
            for r in results.combos]
    if results.detailing:
        rows.insert(0, summary_row(DETAIL_COMBO, False, [], results.detailing))
    blocks += closing_blocks(results.ok, rows, recommendations(results.all_checks()),
                             [*installation_notes(data, conn), *own_sections.notes(data)],
                             "Requisitos de instalación",
                             limitations(data, conn))
    return blocks


def report_html(data: dict[str, Any], results: AngleResults, units: UnitSystem,
                info: dict[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: dict | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: dict[str, Any], results: AngleResults,
                units: UnitSystem, info: dict[str, Any], figures: str = "",
                picture: bool = False, fem_figures: dict | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    blocks = report_blocks(data, results, units, info, figures, "", picture, fem_figures)
    return write_docx(blocks, path, figure_dir)
