# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Beam and column splices saved in a project file.

An entry of ``openfemconex.connections`` with ``type`` ``splice`` holds the spliced
member (``member``: ``beam`` or ``column``), the configuration (``configuration``:
``bolted`` for now), the sections, the flange and web splice plates with their
bolts and the load cases, as texts with units like the rest of the file.

The analytic checks of the bolted splices are those of OpenConex
(:mod:`openconex.connections.splice`): the flanges carry the moment as a couple and
their share of the axial force, the web plates the shear and the web share of the
axial force through an eccentric bolt group; a column splice with finished ends
transfers compression by bearing and its fillers reduce the bolt shear (§J5.2).
This module maps the project data to that engine, runs every load combination,
gathers the bolt layout checks (§J3.3 to §J3.5) in a block of their own and writes
the report.
"""

from __future__ import annotations

import copy
import datetime as dt
from dataclasses import dataclass, field
from typing import Any

from openconex.connections.splice.splice import (
    BeamSplice,
    ColumnSplice,
    FlangeSplice,
    WebSplice,
    check_beam_splice,
    check_column_splice,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import BOLTS, STEELS
from openconex.core.model import BoltSpec, Threads
from openconex.units import Kind, UnitSystem

from openfemconex.detailing import DETAIL_COMBO
from openfemconex.end_plate_project import _Reader, _shape, _text

__all__ = ["CASE_KEYS", "CONFIGURATIONS", "KINDS", "MEMBERS", "METHODS", "TYPE", "Combination",
           "ComboResult", "SpliceResults", "build", "case_values", "combinations",
           "new_connection", "report_blocks", "report_docx", "report_html", "run", "summary"]

TYPE = "splice"

MEMBERS = {"beam": "Viga", "column": "Columna"}
CONFIGURATIONS = {"bolted": "Cubreplacas pernadas"}
"""Configurations of a splice (welded ones follow)."""

KINDS: dict[str, tuple[str, str]] = {
    "splice_beam": ("beam", "bolted"),
    "splice_column": ("column", "bolted"),
}
"""Types of the Agregar conexión dialog: (member, configuration)."""

CASE_KEYS = ("V", "M", "P", "Vw")
"""Forces of a load case at the splice: strong-axis shear and moment, axial force
(positive in compression) and, for columns, the weak-axis shear."""

METHODS = ("LRFD", "ASD")

_BOLT = {"bolt_diameter": "7/8 in", "bolt_grade": "ASTM F3125 Gr. A325", "bolt_threads": "N"}

BEAM_TEMPLATE: dict[str, Any] = {
    "type": TYPE, "name": "Empalme de viga", "member": "beam", "configuration": "bolted",
    "beam": "W21X62", "beam_grade": "ASTM A992", "plate_grade": "ASTM A572 Gr. 50",
    "gap": "1/2 in",
    "flange": {**_BOLT, "rows": 4, "spacing": "3 in", "gage": "5 1/2 in", "width": "8 in",
               "thickness": "5/8 in", "lev_member": "1 1/2 in", "lev_plate": "1 1/2 in",
               "inner_width": "3 in", "inner_thickness": "5/8 in"},
    "web": {**_BOLT, "rows": 5, "spacing": "3 in", "columns": 1, "column_spacing": "",
            "height": "15 in", "thickness": "3/8 in", "lev_member": "1 1/2 in",
            "leh_plate": "1 1/2 in"},
    "cases": [{"name": "D", "type": "D", "V": "15 kip", "M": "75 kip*ft"},
              {"name": "L", "type": "L", "V": "30 kip", "M": "150 kip*ft"}],
    "combinations": {"methods": ["LRFD"]},
}
"""A new beam splice: the bolted example of OpenConex (W21X62, outer and inner flange
plates, two web plates)."""

COLUMN_TEMPLATE: dict[str, Any] = {
    "type": TYPE, "name": "Empalme de columna", "member": "column", "configuration": "bolted",
    "upper": "W14X90", "lower": "W14X132", "column_grade": "ASTM A992",
    "plate_grade": "ASTM A36", "gap": "", "finished_ends": True, "filler_developed": False,
    "flange": {**_BOLT, "rows": 3, "spacing": "3 in", "gage": "5 1/2 in", "width": "14 in",
               "thickness": "1/2 in", "lev_member": "1 1/2 in", "lev_plate": "1 1/2 in",
               "inner_width": "", "inner_thickness": ""},
    "web": {**_BOLT, "rows": 3, "spacing": "3 in", "columns": 1, "column_spacing": "",
            "height": "9 in", "thickness": "3/8 in", "lev_member": "1 1/2 in",
            "leh_plate": "1 1/2 in"},
    "cases": [{"name": "D", "type": "D", "P": "180 kip", "V": "4 kip", "M": "20 kip*ft"},
              {"name": "L", "type": "L", "P": "120 kip", "V": "6 kip", "M": "30 kip*ft"},
              {"name": "W", "type": "W", "P": "-60 kip", "V": "15 kip", "M": "140 kip*ft",
               "Vw": "10 kip"}],
    "combinations": {"methods": ["LRFD"]},
}
"""A new column splice: the OpenConex example W14X90 over W14X132 with fillers."""


def new_connection(name: str = "", member: str = "beam",
                   configuration: str = "bolted") -> dict[str, Any]:
    if member not in MEMBERS:
        raise ValueError(f"miembro desconocido: {member}")
    if configuration not in CONFIGURATIONS:
        raise ValueError(f"configuración desconocida: {configuration}")
    data = copy.deepcopy(BEAM_TEMPLATE if member == "beam" else COLUMN_TEMPLATE)
    data["configuration"] = configuration
    if name:
        data["name"] = name
    return data


def kind_of(data: dict[str, Any]) -> str:
    """Key of the Agregar conexión dialog (and of its icon) of a splice entry."""
    member = data.get("member") or "beam"
    return next((k for k, v in KINDS.items() if v == (member, data.get("configuration")
                                                       or "bolted")), f"splice_{member}")


def _bolt(block: dict[str, Any], r: _Reader) -> BoltSpec:
    grade = block.get("bolt_grade") or "ASTM F3125 Gr. A325"
    if grade not in BOLTS:
        raise ValueError(f"grado de perno desconocido: {grade}")
    return BoltSpec(diameter=r.need(block, "bolt_diameter", "el diámetro de los pernos"),
                    grade=grade, threads=Threads(block.get("bolt_threads") or "N"))


def _count(block: dict[str, Any], key: str, label: str, default: int | None = None) -> int:
    value = block.get(key)
    if value in (None, ""):
        if default is None:
            raise ValueError(f"falta {label}")
        return default
    n = int(value)
    if n < 1:
        raise ValueError(f"{label} debe ser al menos 1")
    return n


def _flange(f: dict[str, Any], r: _Reader, Fy: float, Fu: float) -> FlangeSplice:
    T = Kind.THICKNESS
    inner_w, inner_t = _text(f.get("inner_width")), _text(f.get("inner_thickness"))
    if bool(inner_w) != bool(inner_t):
        raise ValueError("las cubreplacas interiores necesitan ancho y espesor")
    return FlangeSplice(
        bolt=_bolt(f, r), rows=_count(f, "rows", "el número de filas de pernos del ala"),
        spacing=r.q(f.get("spacing"), Kind.LENGTH, 0.0),
        gage=r.need(f, "gage", "el gramil de las alas"),
        width=r.need(f, "width", "el ancho de la cubreplaca de ala"),
        thickness=r.need(f, "thickness", "el espesor de la cubreplaca de ala", T),
        lev_member=r.need(f, "lev_member", "la distancia del extremo del miembro a los pernos"),
        lev_plate=r.need(f, "lev_plate", "la distancia de los pernos al extremo de la placa"),
        Fy=Fy, Fu=Fu, inner_width=r.q(inner_w, Kind.LENGTH, 0.0),
        inner_thickness=r.q(inner_t, T, 0.0))


def _web(w: dict[str, Any], r: _Reader, Fy: float, Fu: float) -> WebSplice:
    columns = _count(w, "columns", "el número de líneas de pernos del alma", 1)
    return WebSplice(
        bolt=_bolt(w, r), rows=_count(w, "rows", "el número de pernos del alma por línea"),
        spacing=r.q(w.get("spacing"), Kind.LENGTH, 0.0),
        height=r.need(w, "height", "la altura de las cubreplacas del alma"),
        thickness=r.need(w, "thickness", "el espesor de las cubreplacas del alma",
                         Kind.THICKNESS),
        lev_member=r.need(w, "lev_member", "la distancia del extremo del miembro a los pernos "
                                           "del alma"),
        leh_plate=r.need(w, "leh_plate", "la distancia de los pernos del alma al extremo de "
                                         "la placa"),
        Fy=Fy, Fu=Fu, columns=columns,
        column_spacing=r.need(w, "column_spacing", "la separación entre líneas de pernos del "
                                                   "alma") if columns > 1 else 0.0)


def has_web(data: dict[str, Any]) -> bool:
    """Whether the splice has web plates (always for beams, optional for columns)."""
    return (data.get("member") or "beam") == "beam" or bool(data.get("web"))


def build(data: dict[str, Any], units: UnitSystem) -> BeamSplice | ColumnSplice:
    """OpenConex model of one ``splice`` entry; ``units`` gives the unit of bare
    numbers."""
    r = _Reader(units)
    configuration = data.get("configuration") or "bolted"
    if configuration not in CONFIGURATIONS:
        raise ValueError(f"configuración desconocida: {configuration}")
    grade = data.get("plate_grade") or "ASTM A572 Gr. 50"
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    steel = STEELS[grade]
    flange = _flange(data.get("flange") or {}, r, steel.Fy, steel.Fu)
    web = _web(data["web"], r, steel.Fy, steel.Fu) if data.get("web") else None
    if (data.get("member") or "beam") == "beam":
        row, beam = _shape(data.get("beam", ""), data.get("beam_grade") or "ASTM A992", "viga")
        if web is None:
            raise ValueError("el empalme de viga necesita cubreplacas de alma")
        return BeamSplice(beam=beam, beam_Sx=row["Sx"], flange=flange, web=web,
                          gap=r.q(data.get("gap"), Kind.LENGTH, 12.7))
    grade_c = data.get("column_grade") or "ASTM A992"
    _, upper = _shape(data.get("upper", ""), grade_c, "columna superior")
    _, lower = _shape(data.get("lower", ""), grade_c, "columna inferior")
    return ColumnSplice(upper=upper, lower=lower, flange=flange, web=web,
                        gap=r.q(data.get("gap"), Kind.LENGTH, 0.0),
                        finished_ends=bool(data.get("finished_ends", True)),
                        filler_developed=bool(data.get("filler_developed")))


# -- combinations and checks -------------------------------------------------------------
def _kind(key: str) -> Kind:
    return Kind.MOMENT if key.startswith("M") else Kind.FORCE


@dataclass
class Combination:
    name: str
    method: Method = Method.LRFD
    V: float = 0.0
    M: float = 0.0
    P: float = 0.0
    Vw: float = 0.0
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""


@dataclass
class ComboResult:
    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results, when solved (later phases)."""

    @property
    def all_checks(self) -> list[CheckResult]:
        return self.checks + [c for side in self.fem for c in side.checks]

    @property
    def ok(self) -> bool:
        return all(r.status.value != "ng" for r in self.all_checks)

    @property
    def worst(self) -> CheckResult | None:
        return max((r for r in self.all_checks if r.applicable), key=lambda r: r.ratio,
                   default=None)


@dataclass
class SpliceResults:
    combos: list[ComboResult]
    detailing: list[CheckResult] = field(default_factory=list)
    """Bolt spacing and edge distances (§J3.3 to §J3.5), independent of the loads."""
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
                               **{k: f.get(k, 0.0) for k in CASE_KEYS},
                               factors=dict(combo.factors), source=combo.source))
    return out


def is_detailing(check: CheckResult) -> bool:
    """A bolt layout check of OpenConex (spacing and edge distances, §J3.3 to §J3.5)."""
    tail = check.id.rsplit(".", 1)[-1]
    return tail.endswith(("_min_spacing", "_max_spacing", "_min_edge", "_max_edge"))


def check(splice: BeamSplice | ColumnSplice, c: Combination) -> list[CheckResult]:
    """Limit states of one combination."""
    if isinstance(splice, BeamSplice):
        return check_beam_splice(splice, c.V, c.M, c.P, c.method, c.name)
    return check_column_splice(splice, c.V, c.M, c.P, c.method, c.name, V_weak=c.Vw)


def _layout_checks(splice: BeamSplice | ColumnSplice) -> list[CheckResult]:
    """The layout checks, from a run with no load: they do not depend on it."""
    checks = check(splice, Combination(DETAIL_COMBO))
    return [x.model_copy(update={"combo": DETAIL_COMBO}) for x in checks if is_detailing(x)]


def run(data: dict[str, Any], units: UnitSystem) -> SpliceResults:
    """Analytic checks of every combination, and the bolt layout once."""
    splice = build(data, units)
    out = [ComboResult(c, [x for x in check(splice, c) if not is_detailing(x)])
           for c in combinations(data, units)]
    return SpliceResults(out, _layout_checks(splice))


def summary(data: dict[str, Any]) -> str:
    """One line for the project tree."""
    conf = CONFIGURATIONS.get(data.get("configuration") or "bolted", "?").lower()
    if (data.get("member") or "beam") == "beam":
        return f"{data.get('beam', '?')}, {conf}"
    return f"{data.get('upper', '?')} sobre {data.get('lower', '?')}, {conf}"


# -- report ----------------------------------------------------------------------------
def _plates_text(block: dict[str, Any], web: bool) -> str:
    if web:
        lines = int(block.get("columns") or 1)
        text = (f"dos de {block.get('height')} × {block.get('thickness')}; {lines} "
                f"línea(s) de {block.get('rows')} pernos a cada lado, paso "
                f"{block.get('spacing')}")
        if lines > 1:
            text += f", entre líneas {block.get('column_spacing')}"
        return text + (f"; bordes {block.get('lev_member')} al extremo del miembro y "
                       f"{block.get('leh_plate')} al de la placa")
    text = (f"exterior de {block.get('width')} × {block.get('thickness')}")
    if _text(block.get("inner_width")):
        text += (f" e interiores de {block.get('inner_width')} × "
                 f"{block.get('inner_thickness')} (pernos a doble corte)")
    return text + (f"; 2 líneas de {block.get('rows')} pernos a cada lado, gramil "
                   f"{block.get('gage')}, paso {block.get('spacing')}; bordes "
                   f"{block.get('lev_member')} al extremo del miembro y "
                   f"{block.get('lev_plate')} al de la placa")


def _bolts_text(block: dict[str, Any]) -> str:
    threads = "rosca excluida" if block.get("bolt_threads") == "X" else "rosca incluida"
    return f"{block.get('bolt_grade')} de {block.get('bolt_diameter')}, {threads}"


def _data_rows(data: dict[str, Any], splice: BeamSplice | ColumnSplice) -> list[list[str]]:
    f = data.get("flange") or {}
    rows = []
    if isinstance(splice, BeamSplice):
        rows.append(["Viga", f"{data.get('beam')}, {data.get('beam_grade')}; separación "
                             f"entre extremos {data.get('gap') or '1/2 in'}"])
    else:
        filler = splice.filler
        rows.append(["Columnas", f"{data.get('upper')} sobre {data.get('lower')}, "
                                 f"{data.get('column_grade')}"])
        rows.append(["Extremos", "Fresados para apoyo por contacto (§J1.4, §M2.6)"
                     if splice.finished_ends else
                     f"Sin fresar, separación {data.get('gap') or '0'}: las cubreplacas "
                     "llevan la compresión"])
        rows.append(["Rellenos", "No hacen falta (mismo peralte)" if filler < 0.5 else
                     f"{filler:.1f} mm en cada ala de la columna de menor peralte"
                     + (", extendidos y desarrollados (§J5.2)"
                        if splice.filler_developed else "")])
    rows.append(["Cubreplacas de ala", f"{data.get('plate_grade')}: " + _plates_text(f, False)])
    rows.append(["Pernos de ala", _bolts_text(f)])
    if splice.web is not None:
        w = data.get("web") or {}
        rows.append(["Cubreplacas de alma", _plates_text(w, True)])
        rows.append(["Pernos de alma", _bolts_text(w)])
    else:
        rows.append(["Cubreplacas de alma", "No (el cortante del eje fuerte lo toman las "
                                            "cubreplacas de ala por fricción y contacto)"])
    return rows


def _loads_blocks(data: dict[str, Any], results: SpliceResults, units: UnitSystem,
                  column: bool) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    keys = [k for k in CASE_KEYS if column or k != "Vw"]
    values = case_values(data, units)
    rows = [[name, str(c.get("type", "")), *[fmt(values[name][k], _kind(k), units)
                                              for k in keys]]
            for c in data.get("cases") or [] for name in [_text(c.get("name"))]]
    combos = [[r.combo.name, r.combo.method.value,
               combination_text(r.combo.factors) if r.combo.factors else "—",
               *[fmt(getattr(r.combo, k), _kind(k), units) for k in keys]]
              for r in results.combos]
    return [
        ("h2", "Cargas"),
        ("p", "Fuerzas en la sección del empalme: V cortante y M momento del eje fuerte, P "
              "axial positiva en compresión"
              + ("; Vw cortante del eje débil (lo toman los pernos de ala)" if column else "")
              + ".", ""),
        ("table", ["Caso", "Tipo", *keys], rows, set()),
        ("table", ["Combinación", "Método", "Factores", *keys], combos, set()),
    ]


def report_blocks(data: dict[str, Any], results: SpliceResults, units: UnitSystem,
                  info: dict[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: dict | None = None) -> list:
    """Calculation report of one splice, as the blocks of ``openfemconex.report``: data,
    bolt layout, loads, the checks of each combination with their traces, and the
    common closing (summary, recommendations, installation, scope)."""
    from openfemconex.report import (
        _checks_block,
        _traces_block,
        check_title,
        closing_blocks,
        governing,
    )
    from openfemconex.splice_advice import installation_notes, limitations, recommendations

    splice = build(data, units)
    column = isinstance(splice, ColumnSplice)
    name = data.get("name") or "Empalme"
    what = "empalme de columna" if column else "empalme de viga"
    fem_figures = fem_figures or {}
    solved = any(r.fem for r in results.combos)
    live = [x for x in results.all_checks() if x.applicable]
    worst = max(live, key=lambda x: x.ratio, default=None)
    blocks: list = [
        ("h1", f"Reporte de verificación · {name}"),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", f"{name}: {what} con cubreplacas pernadas"),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", "AISC 360-22 y Manual AISC 16.ª ed. (Partes 7, 11 y 14)"),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", "Modelo de elementos finitos con CalculiX y verificaciones analíticas."
         if solved else "Cálculo analítico (el modelo CalculiX de los empalmes llega en una "
                        "fase posterior).", "note"),
        ("verdict", results.ok, f". Rige: {check_title(worst)} ({worst.combo}), ratio "
                                f"{worst.ratio:.2f}." if worst else "."),
        ("h2", "Datos"),
        ("table", ["Elemento", "Datos"], _data_rows(data, splice), set()),
    ]
    if picture:
        blocks.append(("figs", "Conexión", [("Vista 3D", f"{figure_base}conexion.png")],
                       False))
    if figures:
        blocks.append(("figs", "Esquemas", [
            ("Cómo viaja la fuerza", f"{figures}/empalme_"
                                     f"{'columna' if column else 'viga'}_fuerzas.png")],
            False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    if results.detailing:
        blocks += [("h2", DETAIL_COMBO),
                   ("p", "Separación mínima y máxima entre pernos (§J3.3, §J3.5) y distancias "
                         "a los bordes de las cubreplacas y del miembro (§J3.4, Tabla J3.4). "
                         "No dependen de las cargas: un perno fuera de estos límites es un "
                         "error de la disposición.", ""),
                   _checks_block(results.detailing, units),
                   _traces_block(results.detailing, units)]
    blocks += _loads_blocks(data, results, units, column)
    for r in results.combos:
        c = r.combo
        text = f"V = {c.V / 1e3:.1f} kN, M = {c.M / 1e6:.1f} kN·m, P = {c.P / 1e3:.1f} kN"
        if column:
            text += f", Vw = {c.Vw / 1e3:.1f} kN"
        blocks += [("h2", f"Combinación {c.name} ({c.method.value})"), ("p", text + ".", "")]
        if r.worst:
            blocks.append(("verdict", r.ok, f" · rige: {check_title(r.worst)} "
                                            f"(ratio {r.worst.ratio:.2f})"))
        blocks += [("h3", "Verificaciones analíticas"), _checks_block(r.checks, units),
                   ("h3", "Traza de cálculo"), _traces_block(r.all_checks, units)]
    rows = [[r.combo.name, "Sí" if r.fem else "No",
             governing([x for side in r.fem for x in side.checks]), governing(r.checks),
             "Cumple" if r.ok else "No cumple"] for r in results.combos]
    if results.detailing:
        ok = all(c.status.value != "ng" for c in results.detailing)
        rows.insert(0, [DETAIL_COMBO, "No", "—", governing(results.detailing),
                        "Cumple" if ok else "No cumple"])
    blocks += closing_blocks(results.ok, rows, recommendations(results.all_checks()),
                             installation_notes(data, splice), "Requisitos de instalación",
                             limitations(data, splice))
    return blocks


def report_html(data: dict[str, Any], results: SpliceResults, units: UnitSystem,
                info: dict[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: dict | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: dict[str, Any], results: SpliceResults,
                units: UnitSystem, info: dict[str, Any], figures: str = "",
                picture: bool = False, fem_figures: dict | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    blocks = report_blocks(data, results, units, info, figures, "", picture, fem_figures)
    return write_docx(blocks, path, figure_dir)
