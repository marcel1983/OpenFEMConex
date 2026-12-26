# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Through-bolt connections saved in a project file.

A project holds a list of connections in the OpenFEMConex block of the ``.ocnx``
file (``openfemconex.connections``). Each one is a dictionary with its ``type``,
its ``name`` and its data as texts with units, like the rest of the file. This
module turns a ``through_bolt`` entry into the model of :mod:`through_bolt`,
runs its checks and writes its report.
"""

from __future__ import annotations

import copy
import datetime as dt
import math
from dataclasses import dataclass, field
from typing import Any

from openconex.connections.moment.end_plate import EXTENDED, EndPlate, EndPlateLayout
from openconex.core.checks import CheckResult
from openconex.core.materials import BOLTS, STEELS
from openconex.core.model import BoltSpec
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind, UnitSystem, parse

from openfemconex.checks import EDITIONS
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.i18n import tr
from openfemconex.own_sections import notes as own_notes
from openfemconex.own_sections import why
from openfemconex.through_bolt import (
    BackPlate,
    ConcreteMember,
    OppositeBeam,
    Rebar,
    ShearTransfer,
    Support,
    ThroughBoltConnection,
    bolt_detailing,
    check_through_bolt,
    forces,
)
from openfemconex.through_bolt_advice import installation_notes, recommendations
from openfemconex.verdict import CheckSet, summary_row

TYPE = "through_bolt"

LAYOUTS = {
    EndPlateLayout.FLUSH_2: "Al ras, 2 pernos (2F)",
    EndPlateLayout.FLUSH_4: "Al ras, 4 pernos (4F)",
    EndPlateLayout.EXTENDED_4: "Extendida, 4 pernos (4E)",
    EndPlateLayout.EXTENDED_4_STIFFENED: "Extendida rigidizada (4ES)",
    EndPlateLayout.EXTENDED_8_STIFFENED: "Extendida rigidizada, 8 pernos (8ES)",
}
"""End-plate layouts offered for this connection."""

TEMPLATE: dict[str, Any] = {
    "type": TYPE,
    "name": "Pernos pasantes",
    "beam": "W18X50",
    "beam_grade": "ASTM A992",
    "end_plate": {
        "layout": "extended_4", "bolt_diameter": "1 in", "bolt_grade": "ASTM F3125 Gr. A325",
        "width": "8 in", "thickness": "1 in", "gage": "5.5 in", "pf": "1.75 in",
        "pb": "3.5 in", "pf_o": "1.75 in", "pext": "3.5 in", "grade": "ASTM A36",
        "web_weld": "5/16 in",
    },
    "back_plate": {"width": "10 in", "height": "", "thickness": "1 in", "grade": "ASTM A36",
                   "washer": ""},
    "member": {
        "kind": "wall", "thickness": "500 mm", "fc": "28 MPa", "cover": "40 mm",
        "vertical_diameter": "19 mm", "vertical_spacing": "150 mm",
        "horizontal_diameter": "12 mm", "horizontal_spacing": "200 mm", "fy": "420 MPa",
        "width": "", "top": "", "bottom": "", "axial": "", "cross_ties": True,
    },
    "shear": {"type": "friction", "mu": 0.55, "grout_length": "150 mm", "grout_fc": "",
              "gap": "6 mm"},
    "opposite": None,
    "cases": [
        {"name": "D", "type": "D", "V": "40 kN", "M": "70 kN*m"},
        {"name": "L", "type": "L", "V": "32.5 kN", "M": "60 kN*m"},
    ],
    "combinations": {"methods": ["LRFD"]},
}
"""A new through-bolt connection: the first example of the help topic."""

CASE_KEYS = ("V", "M", "P", "V2", "M2", "P2")
"""Forces of a load case: near beam, then the opposite one."""

METHODS = ("LRFD",)
"""The checks of this connection are LRFD."""

OPPOSITE: dict[str, Any] = {"beam": "W18X50", "beam_grade": "ASTM A992"}
"""Opposite beam when it is switched on: same end plate and bolts as the near beam."""


def new_connection(name: str = "") -> dict[str, Any]:
    data = copy.deepcopy(TEMPLATE)
    if name:
        data["name"] = name
    return data


@dataclass
class Combination:
    name: str
    V: float = 0.0
    M: float = 0.0
    P: float = 0.0
    V2: float = 0.0
    M2: float = 0.0
    P2: float = 0.0
    factors: dict[str, float] = field(default_factory=dict)
    """Factor of each load case (empty for a combination typed already factored)."""
    source: str = ""

    def loads(self) -> dict[str, float]:
        return {k: getattr(self, k) for k in ("V", "M", "P", "V2", "M2", "P2")}


@dataclass
class ComboResult(CheckSet):
    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    T: float = 0.0
    C: float = 0.0
    fem: list = field(default_factory=list)
    """CalculiX results of each beam (``through_bolt_fem.FemSide``), when solved."""


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


class _Reader:
    def __init__(self, units: UnitSystem) -> None:
        self.units = units

    def q(self, value: Any, kind: Kind = Kind.LENGTH, default: float | None = None) -> float:
        text = _text(value)
        if not text:
            if default is None:
                raise ValueError("falta un valor")
            return default
        return parse(text, kind, self.units)


def _beam(name: str, grade: str):
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    try:
        return aisc_shapes().get(name).to_ishape(grade)
    except Exception as exc:
        raise ValueError(f"perfil no válido para la viga: {name}{why(name)}") from exc


def _end_plate(e: dict[str, Any], r: _Reader) -> EndPlate:
    layout = EndPlateLayout(e.get("layout", "extended_4"))
    grade = e.get("grade", "ASTM A36")
    bolt_grade = e.get("bolt_grade", "ASTM F3125 Gr. A325")
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    if bolt_grade not in BOLTS:
        raise ValueError(f"grado de perno desconocido: {bolt_grade}")
    steel = STEELS[grade]
    T = Kind.THICKNESS
    extended = layout in EXTENDED
    two_rows = layout not in (EndPlateLayout.FLUSH_2, EndPlateLayout.EXTENDED_4,
                              EndPlateLayout.EXTENDED_4_STIFFENED)
    return EndPlate(
        layout=layout, bolt=BoltSpec(diameter=r.q(e.get("bolt_diameter")), grade=bolt_grade),
        width=r.q(e.get("width")), thickness=r.q(e.get("thickness"), T),
        gage=r.q(e.get("gage")), pf=r.q(e.get("pf")), Fy=steel.Fy, Fu=steel.Fu,
        pb=r.q(e.get("pb"), default=0.0) if two_rows else 0.0,
        pf_o=r.q(e.get("pf_o")) if extended else 0.0,
        pext=r.q(e.get("pext")) if extended else 0.0,
        web_weld=r.q(e.get("web_weld"), T, default=0.0),
        flange_weld=r.q(e.get("flange_weld"), T, default=0.0))


def build(data: dict[str, Any], units: UnitSystem) -> ThroughBoltConnection:
    """Model of one ``through_bolt`` entry; ``units`` gives the unit of bare numbers."""
    r = _Reader(units)
    beam = _beam(data.get("beam", ""), data.get("beam_grade", "ASTM A992"))
    ep = _end_plate(data.get("end_plate") or {}, r)
    m = data.get("member") or {}
    inf = math.inf
    member = ConcreteMember(
        kind=Support(m.get("kind", "wall")), thickness=r.q(m.get("thickness")),
        fc=r.q(m.get("fc"), Kind.STRESS), cover=r.q(m.get("cover")),
        vertical=Rebar(r.q(m.get("vertical_diameter")), r.q(m.get("vertical_spacing")),
                       r.q(m.get("fy"), Kind.STRESS, 420.0)),
        horizontal=Rebar(r.q(m.get("horizontal_diameter")), r.q(m.get("horizontal_spacing")),
                         r.q(m.get("fy"), Kind.STRESS, 420.0)),
        width=r.q(m.get("width"), default=inf), top=r.q(m.get("top"), default=inf),
        bottom=r.q(m.get("bottom"), default=inf),
        axial=r.q(m.get("axial"), Kind.FORCE, 0.0), cross_ties=bool(m.get("cross_ties")))
    if member.kind is Support.COLUMN and not math.isfinite(member.width):
        raise ValueError("falta el ancho de la columna")
    opposite = None
    o = data.get("opposite")
    if o:
        opposite = OppositeBeam(_beam(o.get("beam", ""), o.get("beam_grade", "ASTM A992")), ep)
    back = None
    if opposite is None:
        b = data.get("back_plate") or {}
        ext = ep.pext if ep.layout in EXTENDED else 0.0
        back = BackPlate(width=r.q(b.get("width")),
                         height=r.q(b.get("height"), default=beam.d + 2 * ext + 50.0),
                         thickness=r.q(b.get("thickness"), Kind.THICKNESS),
                         grade=b.get("grade", "ASTM A36"),
                         washer=r.q(b.get("washer"), default=0.0))
    s = data.get("shear") or {}
    scheme = ShearTransfer(s.get("type", "friction"))
    grout = scheme is ShearTransfer.GROUT
    return ThroughBoltConnection(
        beam, ep, back, member, shear=scheme, mu=float(s.get("mu", 0.55) or 0.55),
        opposite=opposite,
        grout_length=r.q(s.get("grout_length")) if grout else 0.0,
        grout_fc=r.q(s.get("grout_fc"), Kind.STRESS, 0.0) if grout else 0.0,
        gap=r.q(s.get("gap"), default=0.0) if grout else 0.0)


def _kind(key: str) -> Kind:
    return Kind.MOMENT if key.startswith("M") else Kind.FORCE


def migrate(data: dict[str, Any]) -> dict[str, Any]:
    """A connection of the first format, with its combinations typed already factored,
    in load cases: one case per combination, and a combination of that case alone."""
    old = data.get("combinations")
    if not isinstance(old, list):
        return data
    cases, custom = [], []
    for i, c in enumerate(old, start=1):
        name = _text(c.get("name")) or f"C{i}"
        cases.append({"name": name, "type": "D",
                      **{k: c[k] for k in CASE_KEYS if _text(c.get(k))}})
        custom.append({"name": name, "method": "LRFD", "factors": {name: 1.0}})
    data["cases"] = cases
    data["combinations"] = {"methods": ["LRFD"], "include_code": False, "custom": custom}
    return data


def case_values(data: dict[str, Any], units: UnitSystem) -> dict[str, dict[str, float]]:
    """Forces of each load case, in N and N·mm."""
    r = _Reader(units)
    return {_text(c.get("name")): {k: r.q(c.get(k), _kind(k), 0.0) for k in CASE_KEYS}
            for c in data.get("cases") or []}


def combinations(data: dict[str, Any], units: UnitSystem) -> list[Combination]:
    """Factored forces of every combination of the load cases (LRFD)."""
    from openfemconex.load_cases import factored, load_combinations

    data = migrate(copy.deepcopy(data))
    values = case_values(data, units)
    out = []
    for combo in load_combinations(data.get("cases") or [], data.get("combinations"),
                                   METHODS):
        f = factored(combo, values)
        out.append(Combination(combo.name, **{k: f.get(k, 0.0) for k in CASE_KEYS},
                               factors=dict(combo.factors), source=combo.source))
    return out


def run(data: dict[str, Any], units: UnitSystem, edition: str = "current"
        ) -> list[ComboResult]:
    """Checks of every combination of the connection (LRFD)."""
    conn = build(data, units)
    ed = EDITIONS.get(edition, EDITIONS["current"])
    out = []
    for combo in combinations(data, units):
        loads = combo.loads()
        if conn.opposite is None:
            loads = {k: v for k, v in loads.items() if not k.endswith("2")}
        res = check_through_bolt(conn, ed=ed, combo=combo.name, **loads)
        f = forces(conn, combo.V, combo.M, combo.P)
        out.append(ComboResult(combo, res, f.T, f.C))
    return out


def with_detailing(data: dict[str, Any], units: UnitSystem,
                   results: list[ComboResult]) -> list[ComboResult]:
    """``results`` headed by the bolt layout checks (``DETAIL_COMBO``), which do not
    depend on the loads; unchanged if they are there already."""
    if any(r.combo.name == DETAIL_COMBO for r in results):
        return results
    return [ComboResult(Combination(DETAIL_COMBO), bolt_detailing(build(data, units)))] \
        + list(results)


def _fem_blocks(side, units: UnitSystem, figures: dict | None = None, figure_base: str = "",
               reference: tuple[float, float] | None = None) -> list:
    """Results, bolt forces, figures and checks of the CalculiX model of one beam.

    ``figures`` maps the .vtu file name to its (caption, file) figures, which are put
    after ``figure_base``; ``reference`` = (T, C) of the analytic model of the beam."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block

    res = side.results
    model = getattr(side, "model", None)
    F, S = Kind.FORCE, Kind.STRESS
    state = ([] if res.converged else
             [("p", tr("El análisis no convergió: llegó al {percent} % de la carga. Los "
                       "resultados son los del último incremento resuelto.",
                       percent=f"{100 * res.load_fraction:.0f}"), "ng")])
    both = model is not None and model.opposite is not None
    vtu = getattr(side, "vtu", None)
    figs = [(c, f"{figure_base}{f}") for c, f in (figures or {}).get(
        vtu.name if vtu is not None else "", []) if f]
    if both and side.side == "viga 2":
        # the same solution as beam 1: its far face results
        rows = [["Compresión de su placa sobre el concreto",
                 fmt(res.far_bearing_force, F, units), "—"],
                ["Presión de contacto máxima (concreto elástico)",
                 fmt(res.far_pressure_max, S, units), "—"],
                ["von Mises máximo en su placa", fmt(res.far_von_mises_max, S, units), "—"],
                ["Deformación plástica de su placa (media por elemento)",
                 f"{100 * res.far_peeq_element:.2f} %", "—"]]
        return [
            ("h3", tr("Modelo CalculiX, {side}", side=tr(side.side))),
            ("p", "Mismo modelo y misma solución que la viga 1 (las dos vigas cargadas a la "
                  "vez); los gráficos están con la viga 1.", ""),
            *state,
            ("table", ["Resultado", "FEM", "Analítico"], rows, {1, 2}),
            ("h3", "Verificaciones con demandas del FEM"),
            _checks_block(side.checks, units),
        ]
    T_ref, C_ref = reference if reference is not None else (None, None)
    T_max = max((a.tension for a in res.anchors), default=0.0)
    rows = [
        ["Tracción total en los pernos", fmt(res.anchor_tension_total, F, units),
         fmt(T_ref, F, units) if T_ref is not None else "—"],
        ["Tracción del perno más cargado (con acción de palanca)", fmt(T_max, F, units), "—"],
        ["Compresión de la placa de extremo sobre el concreto",
         fmt(res.bearing_force, F, units), fmt(C_ref, F, units) if C_ref is not None else "—"],
        ["Presión de contacto media", fmt(res.bearing_pressure_mean, S, units), "—"],
        ["Presión de contacto máxima (concreto elástico)",
         fmt(res.bearing_pressure_max, S, units), "—"],
        ["von Mises máximo en la placa de extremo", fmt(res.plate_von_mises_max, S, units),
         "—"],
        ["von Mises máximo en la viga", fmt(res.column_von_mises_max, S, units), "—"],
        ["Deformación plástica de la placa (media por elemento / pico nodal)",
         f"{100 * res.plate_peeq_element:.2f} % / {100 * res.plate_peeq_max:.2f} %", "—"],
        ["Cortante transferido por fricción", fmt(math.hypot(*res.friction), F, units), "—"],
    ]
    if model is not None and (model.far is not None or both):
        name = tr("placa posterior" if model.far is not None else "placa de la viga 2")
        rows += [[tr("Compresión de la {plate} sobre la cara opuesta", plate=name),
                  fmt(res.far_bearing_force, F, units), "—"],
                 [tr("Presión de contacto máxima de la {plate}", plate=name),
                  fmt(res.far_pressure_max, S, units), "—"],
                 [tr("von Mises máximo en la {plate}", plate=name),
                  fmt(res.far_von_mises_max, S, units), "—"],
                 [tr("Deformación plástica de la {plate} (media por elemento)", plate=name),
                  f"{100 * res.far_peeq_element:.2f} %", "—"]]
    if model is not None and model.far is not None:
        text = ("La placa posterior es flexible y se apoya en la cara opuesta con contacto; "
                "el muro se apoya arriba y abajo.")
    elif both:
        text = ("La viga opuesta está en el mismo modelo, con su placa de extremo en la cara "
                "opuesta y sus cargas aplicadas a la vez; el muro se apoya arriba y abajo.")
    else:
        text = "La cara opuesta del concreto está fija (placa posterior rígida)."
    bolts = [[str(i), fmt(a.x, Kind.LENGTH, units), fmt(a.y, Kind.LENGTH, units),
              fmt(a.tension, F, units)] for i, a in enumerate(res.anchors, start=1)]
    out = [
        ("h3", tr("Modelo CalculiX, {side}", side=tr(side.side))),
        ("p", tr("Placa de extremo sobre la cara del concreto con contacto y pernos sin "
                 "adherencia como resortes de tracción.") + " " + tr(text), ""),
        *state,
        ("table", ["Resultado", "FEM", "Analítico"], rows, {1, 2}),
        ("h3", "Fuerzas en los pernos (FEM)"),
        ("table", ["Perno", "Altura x", "y", "Tracción"], bolts, {1, 2, 3}),
    ]
    if figs:
        out.append(("figs", "Gráficos de resultados", figs, False))
    out += [("h3", "Verificaciones con demandas del FEM"), _checks_block(side.checks, units)]
    return out


def _loads_blocks(data: dict[str, Any], results: list[ComboResult], conn, units: UnitSystem
                  ) -> list:
    """Load cases (service) and the factored combinations."""
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    data = migrate(copy.deepcopy(data))
    keys = [k for k in CASE_KEYS if conn.opposite is not None or not k.endswith("2")]
    heads = {"V": "V", "M": "M", "P": "P", "V2": "V2", "M2": "M2", "P2": "P2"}
    values = case_values(data, units)
    rows = [[name, str(c.get("type", "")), *[fmt(values[name][k], _kind(k), units)
                                              for k in keys]]
            for c in data.get("cases") or [] for name in [_text(c.get("name"))]]
    combos = [[r.combo.name, combination_text(r.combo.factors) if r.combo.factors else "—",
               *[fmt(getattr(r.combo, k), _kind(k), units) for k in keys]] for r in results
              if r.combo.name != DETAIL_COMBO]
    return [
        ("h2", "Cargas"),
        ("p", "Casos de carga de servicio en la cara del muro o columna: V positivo hacia "
              "abajo, M positivo con tracción arriba, P positiva en compresión; V2, M2 y P2 "
              "son de la viga opuesta.", ""),
        ("table", ["Caso", "Tipo", *[heads[k] for k in keys]], rows, set()),
        ("table", ["Combinación", "Factores", *[heads[k] for k in keys]], combos, set()),
    ]


def summary(data: dict[str, Any]) -> str:
    """One line for the project tree."""
    m = data.get("member") or {}
    kind = tr("columna" if m.get("kind") == "column" else "muro")
    opp = tr(" + viga opuesta") if data.get("opposite") else ""
    return f"{data.get('beam', '?')}{opp}, {kind} {m.get('thickness', '?')}"


def report_html(data: dict[str, Any], results: list[ComboResult], units: UnitSystem,
                info: dict[str, Any], edition: str = "current", figures: str = "",
                figure_base: str = "", fem_figures: dict | None = None,
                picture: bool = False) -> str:
    """Calculation report of one connection as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, edition, figures,
                                        figure_base, fem_figures, picture))


def report_docx(path, figure_dir, data: dict[str, Any], results: list[ComboResult],
                units: UnitSystem, info: dict[str, Any], edition: str = "current",
                figures: str = "", fem_figures: dict | None = None,
                picture: bool = False):
    """Editable Word report with the same content; the 3D picture and the FEM figures
    are read from ``figure_dir``, the help figures from the folder ``figures``."""
    from openfemconex.report_docx import write_docx

    blocks = report_blocks(data, results, units, info, edition, figures, "", fem_figures,
                           picture)
    return write_docx(blocks, path, figure_dir)


def report_blocks(data: dict[str, Any], results: list[ComboResult], units: UnitSystem,
                  info: dict[str, Any], edition: str = "current", figures: str = "",
                  figure_base: str = "", fem_figures: dict | None = None,
                  picture: bool = False) -> list:
    """Calculation report of one connection, as the blocks of ``openfemconex.report``.

    ``figures`` is the folder (or URL) of the help figures; ``figure_base`` is put
    in front of the 3D picture ``conexion.png`` (with ``picture``) and of the FEM
    figures ``fem_figures`` (see ``scenes.render_through_bolt_figures``).
    """
    results = with_detailing(data, units, results)
    from openfemconex.report import (
        _checks_block,
        _traces_block,
        check_title,
        closing_blocks,
    )

    ed = EDITIONS.get(edition, EDITIONS["current"])
    conn = build(data, units)
    e, m, s = data.get("end_plate") or {}, data.get("member") or {}, data.get("shear") or {}
    kind = "Columna" if m.get("kind") == "column" else "Muro"
    rows = [
        ["Viga", f"{data.get('beam')}, {data.get('beam_grade')}"],
        ["Placa de extremo", tr("{layout}, {width} × {t}, {grade}; pernos {bolt_grade} de {d} "
                                "({n} en total), gramil {gage}",
                                layout=tr(LAYOUTS.get(EndPlateLayout(e.get("layout")),
                                                      e.get("layout"))),
                                width=e.get("width"), t=e.get("thickness"),
                                grade=e.get("grade"), bolt_grade=e.get("bolt_grade"),
                                d=e.get("bolt_diameter"), n=conn.bolts, gage=e.get("gage"))],
    ]
    if conn.opposite is None:
        b = data.get("back_plate") or {}
        rows.append(["Placa posterior", tr("Corrida, {width} × {t}, alto {h} mm, {grade}",
                                           width=b.get("width"), t=b.get("thickness"),
                                           h=f"{conn.back_plate.height:.0f}",
                                           grade=b.get("grade"))])
    else:
        o = data["opposite"]
        rows.append(["Viga opuesta", tr("{beam}, {grade}, con la misma placa de extremo y los "
                                        "mismos pernos", beam=o.get("beam"),
                                        grade=o.get("beam_grade"))])
    rows.append([kind, tr("Nuevo, espesor {t}, f'c = {fc}, recubrimiento {cover}; vertical "
                          "Ø{vd} @ {vs} y horizontal Ø{hd} @ {hs} en cada cara",
                          t=m.get("thickness"), fc=m.get("fc"), cover=m.get("cover"),
                          vd=m.get("vertical_diameter"), vs=m.get("vertical_spacing"),
                          hd=m.get("horizontal_diameter"), hs=m.get("horizontal_spacing"))
                 + (tr("; con estribos que cruzan el espesor") if m.get("cross_ties") else "")])
    if conn.shear is ShearTransfer.GROUT:
        rows.append(["Cortante", tr("Grout en {length} de cada camisa, holgura {gap}",
                                    length=s.get("grout_length"), gap=s.get("gap"))])
    else:
        rows.append(["Cortante", tr("Fricción, μ = {mu}", mu=conn.mu)])
    name = data.get("name", tr("Pernos pasantes"))
    solved = [side for r in results for side in r.fem]
    if solved:
        method = tr("Cálculo analítico y modelo de elementos finitos (CalculiX) de las "
                    "combinaciones resueltas ({n} de {total}). Las verificaciones del concreto "
                    "son de resistencia (LRFD).", n=len({s.combo for s in solved}),
                    total=len([r for r in results if r.combo.name != DETAIL_COMBO]))
    else:
        method = ("Cálculo analítico (sin modelo de elementos finitos: resuelva con CalculiX "
                  "para agregarlo). Las verificaciones del concreto son de resistencia (LRFD).")
    fem_figures = fem_figures or {}
    ok_all = all(r.ok for r in results)
    worst = max((x for r in results for x in r.all_checks if x.applicable),
                key=lambda x: x.ratio, default=None)
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", tr("{name}: viga con placa de extremo y pernos pasantes",
                                   name=name)),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", f"{ed.aisc}, {ed.aci}, AISC DG16/DG4, {ed.guide}"),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", method, "note"),
        ("verdict", ok_all, tr(". Rige: {check} ({combo}), ratio {ratio}.",
                               check=check_title(worst), combo=tr(worst.combo),
                               ratio=f"{worst.ratio:.2f}") if worst else "."),
        ("h2", "Datos"),
        ("table", ["Elemento", "Datos"], rows, set()),
    ]
    if picture:
        blocks.append(("figs", "Conexión", [("Vista 3D", f"{figure_base}conexion.png")], False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    if figures:
        figs = [("Fuerzas sobre el concreto", f"{figures}/concreto_fuerzas.png"),
                ("Puntal y tensor del par de compresiones", f"{figures}/flexion_muro.png")]
        figs.insert(0, ("Camino de cargas: cortante con grout", f"{figures}/corte_grout.png")
                    if conn.shear is ShearTransfer.GROUT else
                    ("Camino de cargas: cortante por fricción", f"{figures}/corte_friccion.png"))
        if conn.opposite is not None:
            figs.append(("Casos de la conexión opuesta", f"{figures}/conexion_opuesta.png"))
        blocks.append(("figs", "Esquemas", figs, True))
    blocks += _loads_blocks(data, results, conn, units)
    for r in results:
        c = r.combo
        if c.name == DETAIL_COMBO:
            blocks += [("h2", DETAIL_COMBO),
                       ("p", "Separación mínima entre pernos (AISC 360 §J3.4), distancia mínima "
                             "a los bordes de las placas (§J3.5, Tabla J3.4) y holgura de las "
                             "filas a las alas de la viga. No dependen de las cargas.", ""),
                       _checks_block(r.checks, units),
                       _traces_block(r.checks, units)]
            continue
        blocks.append(("h2", tr("Combinación {name}", name=c.name)))
        extra = (tr("; viga 2: V2 = {V} kN, M2 = {M} kN·m", V=f"{c.V2 / 1e3:.0f}",
                    M=f"{c.M2 / 1e6:.0f}") if conn.opposite is not None else "")
        blocks.append(("p", tr("Viga 1: V = {V} kN, M = {M} kN·m, P = {P} kN",
                               V=f"{c.V / 1e3:.0f}", M=f"{c.M / 1e6:.0f}",
                               P=f"{c.P / 1e3:.0f}") + f"{extra}.", ""))
        if r.worst:
            blocks.append(("verdict", r.ok, tr(" · rige: {check} (ratio {ratio})",
                                               check=check_title(r.worst),
                                               ratio=f"{r.worst.ratio:.2f}")))
        if r.fem:
            for side in r.fem:
                blocks += _fem_blocks(side, units, fem_figures, figure_base,
                                      (r.T, r.C) if side.side == "viga 1" else None)
        else:
            blocks.append(("p", "Esta combinación no se resolvió con CalculiX: solo tiene "
                                "las verificaciones analíticas.", "note"))
        blocks.append(("h3", "Verificaciones analíticas"))
        blocks.append(("p", tr("Modelo analítico de la viga 1: tracción en los pernos "
                               "T = {T} kN, compresión sobre el concreto C = {C} kN (par de "
                               "fuerzas en las alas).", T=f"{r.T / 1e3:.0f}",
                               C=f"{r.C / 1e3:.0f}"), ""))
        blocks.append(_checks_block(r.checks, units))
        blocks.append(("h3", "Traza de cálculo"))
        blocks.append(_traces_block(r.all_checks, units))
    # summary, recommendations and installation: the closing shared by every connection
    summary_rows = [summary_row(r.combo.name, bool(r.fem), r.fem_checks, r.checks)
                    for r in results]
    advice = recommendations([x for r in results for x in r.all_checks], check_title)
    blocks += closing_blocks(
        ok_all, summary_rows, advice,
        [*installation_notes(grout=conn.shear is ShearTransfer.GROUT,
                             back_plate=conn.opposite is None,
                             opposite=conn.opposite is not None), *own_notes(data)],
        "Requisitos de instalación de los pernos pasantes", [
            "Modelo CalculiX: placa de extremo y viga de acero elastoplásticas, concreto elástico "
            "con contacto unilateral y fricción, pernos sin adherencia como resortes de solo "
            "tracción entre las dos caras. Las verificaciones del concreto (aplastamiento, "
            "hendimiento, punzonamiento, puntal y tensor) usan las fuerzas indicadas en cada fila "
            "y las fórmulas de ACI 318.",
            "La fricción solo puede contar con compresión permanente (ACI 318 §22.9): el "
            "ingeniero juzga cada combinación. En sismo se recomienda grout.",
            "Hendimiento con la zona de anclaje de §25.9 por analogía; apoyo del perno en el grout "
            "con ℓ = mín(ℓg, 4d), supuesto del programa.",
            "El diseño global del muro y el nudo de una columna con vigas a los dos lados quedan "
            "para el análisis global.",
            "Herramienta de apoyo: la responsabilidad del diseño es del profesional que lo firma.",
        ],
        "Cambios sugeridos para las verificaciones que no cumplen (un cambio a la vez; "
        "vuelva a resolver después):")
    return blocks
