# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Beam and column splices saved in a project file.

An entry of ``openfemconex.connections`` with ``type`` ``splice`` holds the spliced
member (``member``: ``beam`` or ``column``), the configuration (``configuration``, see
``CONFIGURATIONS``), the sections, the flange and web splice plates with their
bolts, the welds (``weld``) and the load cases, as texts with units like the rest
of the file.

The analytic checks are those of OpenConex (:mod:`openconex.connections.splice`,
``splice`` for the bolted splices and ``welded`` for the welded ones). In the
bolted splices the flanges carry the moment as a couple and
their share of the axial force, the web plates the shear and the web share of the
axial force through an eccentric bolt group; a column splice with finished ends
transfers compression by bearing and its fillers reduce the bolt shear (§J5.2).
This module maps the project data to that engine, runs every load combination,
gathers the bolt layout checks (§J3.4 to §J3.6) in a block of their own and writes
the report.
"""

from __future__ import annotations

import copy
import dataclasses
import datetime as dt
import math
import re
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
from openconex.connections.splice.welded import (
    AccessHole,
    ButtPlate,
    ButtStiffeners,
    PlateWeld,
    WeldedBeamSplice,
    WeldedColumnSplice,
    WeldedPlate,
    butt_plate_detailing,
    check_welded_beam_splice,
    check_welded_column_splice,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import BOLTS, ELECTRODES, STEELS
from openconex.core.model import BoltSpec, Threads
from openconex.units import Kind, UnitSystem

from openfemconex import own_sections
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.end_plate_project import _Reader, _shape, _text
from openfemconex.i18n import tr
from openfemconex.splice_end_plate import (
    EndPlateSplice,
    check_end_plate_splice,
    end_plate_detailing,
)
from openfemconex.verdict import CheckSet, summary_row

__all__ = ["CASE_KEYS", "CONFIGURATIONS", "KINDS", "MEMBERS", "METHODS", "MEMBER_CONFIGURATIONS",
           "TYPE", "Combination", "ComboResult", "Splice", "SpliceResults", "build",
           "case_values", "combinations", "is_column", "new_connection", "report_blocks",
           "report_docx", "report_html", "run", "summary", "uses"]

TYPE = "splice"

MEMBERS = {"beam": "Viga", "column": "Columna"}
CONFIGURATIONS = {
    "bolted": "Cubreplacas pernadas",
    "cjp": "Soldadura CJP directa",
    "welded_plates": "Cubreplacas de ala soldadas",
    "groove": "Soldadura de ranura directa (PJP o CJP)",
    "shop_welded": "Cubreplacas soldadas en taller y pernadas en obra",
    "end_plate": "Placas de extremo pernadas",
    "butt_plate": "Placa de tope entre columnas",
}
"""Configurations of a splice."""

MEMBER_CONFIGURATIONS = {"beam": ("bolted", "cjp", "welded_plates", "end_plate"),
                         "column": ("bolted", "groove", "shop_welded", "butt_plate")}

KINDS: dict[str, tuple[str, str]] = {
    "splice_beam": ("beam", "bolted"),
    "splice_beam_cjp": ("beam", "cjp"),
    "splice_beam_welded": ("beam", "welded_plates"),
    "splice_beam_end_plate": ("beam", "end_plate"),
    "splice_column": ("column", "bolted"),
    "splice_column_groove": ("column", "groove"),
    "splice_column_shop": ("column", "shop_welded"),
    "splice_column_butt": ("column", "butt_plate"),
}
"""Types of the Agregar conexión dialog: (member, configuration)."""

CASE_KEYS = ("V", "M", "P", "Vw", "Mw")
"""Forces of a load case at the splice: strong-axis shear and moment, axial force
(positive in compression) and, for columns, the weak-axis shear and moment."""

Splice = BeamSplice | ColumnSplice | WeldedBeamSplice | WeldedColumnSplice | EndPlateSplice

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
    "curve": False,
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

WELD_TEMPLATE: dict[str, Any] = {
    "electrode": "E70XX", "size": "5/16 in", "length": "12 in", "transverse": True,
    "setback": "", "joint": "pjp", "flange_throat": "3/8 in", "web_throat": "1/4 in",
    "access_length": "1 1/2 in", "access_height": "3/4 in",
}
"""Welds of a new splice: fillet welds of the flange plates (size, length of each
longitudinal weld on one side, transverse weld at the plate end, free length from the
member end), groove welds of the columns (PJP or CJP, effective throats) and the
weld access holes of a CJP beam splice (§J1.6)."""

_WELDED: dict[str, dict[str, Any]] = {
    "welded_plates": {"flange": {"width": "7 in", "thickness": "3/4 in", "inner_width": "",
                                 "inner_thickness": ""}},
    "shop_welded": {"weld": {"length": "10 in"}},
    "groove": {"web": None, "upper": "W14X120"},
    "butt_plate": {"upper": "W12X53", "lower": "W14X90", "web": None, "butt": {
        "thickness": "1 3/4 in", "width": "16 in", "depth": "16 in",
        "grade": "ASTM A572 Gr. 50",
        "weld_upper": "5/16 in", "weld_lower": "5/16 in"}, "stiffeners": None},
    "end_plate": {"end_plate": {
        "layout": "extended_4", "bolt_diameter": "1 1/8 in",
        "bolt_grade": "ASTM F3125 Gr. A490", "bolt_threads": "N", "width": "9 in",
        "thickness": "1 1/4 in", "gage": "5 1/2 in", "pf": "1 3/4 in", "pf_o": "1 3/4 in",
        "pext": "3 1/2 in", "pb": "", "grade": "ASTM A572 Gr. 50", "flange_weld": "",
        "web_weld": "5/16 in", "weld_reinforcement": "5/16 in", "snug_tight": False}},
}
"""What a welded configuration changes in the template of its member."""

STIFFENERS: dict[str, Any] = {
    "thickness": "5/8 in", "grade": "", "height": "", "length": "", "plate_weld": "1/2 in",
    "member_weld": "1/2 in", "count": 2,
}
"""Stiffeners (cartelas) of a new butt plate, when ticked: on the shallower column, welded
to its flanges and to the plate; ``count`` per flange, ``height`` and ``length`` empty
for the defaults (to the deeper flange, h/tan 30°), ``grade`` empty for the plate one."""


def new_connection(name: str = "", member: str = "beam",
                   configuration: str = "bolted") -> dict[str, Any]:
    if member not in MEMBERS:
        raise ValueError(f"miembro desconocido: {member}")
    if configuration not in MEMBER_CONFIGURATIONS[member]:
        raise ValueError(f"configuración desconocida: {configuration}")
    data = copy.deepcopy(BEAM_TEMPLATE if member == "beam" else COLUMN_TEMPLATE)
    data["configuration"] = configuration
    data["weld"] = copy.deepcopy(WELD_TEMPLATE)
    for key, value in copy.deepcopy(_WELDED.get(configuration, {})).items():
        if isinstance(value, dict) and isinstance(data.get(key), dict):
            data[key].update(value)
        else:
            data[key] = value
    if name:
        data["name"] = name
    return data


def wants_curve(data: dict[str, Any]) -> bool:
    """Whether "Resolver" adds the moment-rotation curve: always for beams, for columns
    when ``curve`` is ticked."""
    return (data.get("member") or "beam") == "beam" or bool(data.get("curve"))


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
    """Whether the splice has bolted web plates: always for bolted and plate-welded
    beams, never for CJP beams, optional for columns."""
    if (data.get("member") or "beam") == "beam":
        return (data.get("configuration") or "bolted") not in ("cjp", "end_plate")
    return bool(data.get("web"))


def uses(data: dict[str, Any]) -> set[str]:
    """Groups of data a splice uses: ``flange_plates``, ``flange_bolts``, ``inner``,
    ``fillet`` (welds of the plates), ``groove`` and ``access`` (CJP access holes)."""
    conf = data.get("configuration") or "bolted"
    beam = (data.get("member") or "beam") == "beam"
    return {
        "bolted": {"flange_plates", "flange_bolts"} | ({"inner"} if beam else set()),
        "cjp": {"access"},
        "welded_plates": {"flange_plates", "fillet"},
        "groove": {"groove"},
        "shop_welded": {"flange_plates", "flange_bolts", "fillet"},
        "end_plate": {"end_plate"},
        "butt_plate": {"butt"},
    }[conf]


def is_column(splice: Splice) -> bool:
    return isinstance(splice, (ColumnSplice, WeldedColumnSplice))


def _electrode(w: dict[str, Any]) -> float:
    name = w.get("electrode") or "E70XX"
    if name not in ELECTRODES:
        raise ValueError(f"electrodo desconocido: {name}")
    return ELECTRODES[name].FEXX


def _plate_weld(w: dict[str, Any], r: _Reader) -> PlateWeld:
    return PlateWeld(size=r.need(w, "size", "el tamaño de las soldaduras de filete",
                                 Kind.THICKNESS),
                     length=r.need(w, "length", "la longitud de las soldaduras de filete"),
                     FEXX=_electrode(w), transverse=bool(w.get("transverse")),
                     setback=r.q(w.get("setback"), Kind.LENGTH, 0.0))


def stiffened(data: dict[str, Any]) -> bool:
    """Whether a butt-plate splice carries stiffeners (``stiffeners`` block present)."""
    return (data.get("configuration") or "") == "butt_plate" and bool(data.get("stiffeners"))


def _butt(data: dict[str, Any], r: _Reader, plate_grade: str, FEXX: float) -> ButtPlate:
    b = data.get("butt") or {}
    grade = b.get("grade") or plate_grade
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    steel = STEELS[grade]
    ribs = None
    if stiffened(data):
        st = data["stiffeners"]
        rib_grade = st.get("grade") or grade
        if rib_grade not in STEELS:
            raise ValueError(f"acero desconocido: {rib_grade}")
        count = _count(st, "count", "el número de atiezadores por ala", 2)
        if count < 2:
            raise ValueError("hacen falta al menos 2 atiezadores por ala")
        T = Kind.THICKNESS
        ribs = ButtStiffeners(
            thickness=r.need(st, "thickness", "el espesor de los atiezadores", T),
            Fy=STEELS[rib_grade].Fy, FEXX=FEXX,
            plate_weld=r.q(st.get("plate_weld"), T, 0.0),
            member_weld=r.q(st.get("member_weld"), T, 0.0),
            height=r.q(st.get("height"), Kind.LENGTH, 0.0),
            length=r.q(st.get("length"), Kind.LENGTH, 0.0), count=count)
    T = Kind.THICKNESS
    return ButtPlate(
        thickness=r.need(b, "thickness", "el espesor de la placa de tope", T),
        width=r.need(b, "width", "el ancho de la placa de tope"),
        depth=r.need(b, "depth", "el largo de la placa de tope"),
        Fy=steel.Fy, Fu=steel.Fu, FEXX=FEXX,
        weld_upper=r.need(b, "weld_upper", "la soldadura de la columna superior", T),
        weld_lower=r.need(b, "weld_lower", "la soldadura de la columna inferior", T),
        stiffeners=ribs)


def build(data: dict[str, Any], units: UnitSystem) -> Splice:
    """OpenConex model of one ``splice`` entry; ``units`` gives the unit of bare
    numbers."""
    r = _Reader(units)
    member = data.get("member") or "beam"
    if member not in MEMBERS:
        raise ValueError(f"miembro desconocido: {member}")
    conf = data.get("configuration") or "bolted"
    if conf not in MEMBER_CONFIGURATIONS[member]:
        raise ValueError(f"configuración desconocida: {conf}")
    grade = data.get("plate_grade") or "ASTM A572 Gr. 50"
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    steel = STEELS[grade]
    f = data.get("flange") or {}
    w = data.get("weld") or {}
    web = _web(data["web"], r, steel.Fy, steel.Fu) if data.get("web") and has_web(data) \
        else None
    gap = r.q(data.get("gap"), Kind.LENGTH, 12.7 if member == "beam" else 0.0)
    if member == "beam":
        row, beam = _shape(data.get("beam", ""), data.get("beam_grade") or "ASTM A992", "viga")
        if conf == "end_plate":
            from openfemconex.end_plate_project import _end_plate

            e = data.get("end_plate") or {}
            ep = _end_plate(e, r, stiffener_slenderness=True)
            return EndPlateSplice(beam=beam, beam_Sx=row["Sx"], end_plate=ep,
                                  FEXX=_electrode(w), plate_grade=e.get("grade")
                                  or "ASTM A572 Gr. 50")
        if conf == "cjp":
            hole = AccessHole(
                r.need(w, "access_length", "la longitud de los agujeros de acceso"),
                r.need(w, "access_height", "la altura de los agujeros de acceso"))
            return WeldedBeamSplice(beam=beam, joint="cjp", access_hole=hole)
        if web is None:
            raise ValueError("el empalme de viga necesita cubreplacas de alma")
        if conf == "welded_plates":
            plate = WeldedPlate(
                width=r.need(f, "width", "el ancho de la cubreplaca de ala"),
                thickness=r.need(f, "thickness", "el espesor de la cubreplaca de ala",
                                 Kind.THICKNESS),
                Fy=steel.Fy, Fu=steel.Fu, weld=_plate_weld(w, r))
            return WeldedBeamSplice(beam=beam, joint="plates", plate=plate, web=web, gap=gap)
        return BeamSplice(beam=beam, beam_Sx=row["Sx"], flange=_flange(f, r, steel.Fy,
                                                                        steel.Fu),
                          web=web, gap=gap)
    grade_c = data.get("column_grade") or "ASTM A992"
    _, upper = _shape(data.get("upper", ""), grade_c, "columna superior")
    _, lower = _shape(data.get("lower", ""), grade_c, "columna inferior")
    finished = bool(data.get("finished_ends", True))
    developed = bool(data.get("filler_developed"))
    if conf == "groove":
        joint = w.get("joint") or "pjp"
        if joint not in ("pjp", "cjp"):
            raise ValueError(f"junta desconocida: {joint}")
        pjp = joint == "pjp"
        return WeldedColumnSplice(
            upper=upper, lower=lower, joint=joint, FEXX=_electrode(w),
            flange_throat=r.need(w, "flange_throat", "la garganta efectiva de las alas",
                                 Kind.THICKNESS) if pjp else 0.0,
            web_throat=r.q(w.get("web_throat"), Kind.THICKNESS, 0.0) if pjp else 0.0,
            web=web, finished_ends=finished, gap=gap)
    if conf == "butt_plate":
        return WeldedColumnSplice(upper=upper, lower=lower, joint="butt_plate",
                                  butt=_butt(data, r, grade, _electrode(w)), web=web,
                                  finished_ends=finished, gap=0.0)
    flange = _flange(f, r, steel.Fy, steel.Fu)
    if conf == "shop_welded":
        return WeldedColumnSplice(upper=upper, lower=lower, joint="shop_welded", flange=flange,
                                  weld=_plate_weld(w, r), web=web, finished_ends=finished,
                                  filler_developed=developed, gap=gap)
    return ColumnSplice(upper=upper, lower=lower, flange=flange, web=web, gap=gap,
                        finished_ends=finished, filler_developed=developed)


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
    Mw: float = 0.0
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""
    seismic: bool = False
    overstrength: bool = False
    """The seismic effect amplified by Ω0 (the "amplified seismic load" of AISC 341)."""
    capacity: bool = False
    """A capacity combination of AISC 341 (``splice_seismic``), not of the load cases."""


@dataclass
class ComboResult(CheckSet):
    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results of this combination (``splice_fem.FemSide``), when solved."""


@dataclass
class SpliceResults:
    combos: list[ComboResult]
    detailing: list[CheckResult] = field(default_factory=list)
    """Bolt spacing and edge distances (§J3.4 to §J3.6), independent of the loads."""
    curve: Any = None
    """The moment-rotation curve (``splice_fem.SpliceCurve``), once solved."""
    seismic: list[CheckResult] = field(default_factory=list)
    """AISC 341-22 requirements that are not a combination (``splice_seismic``)."""

    @property
    def ok(self) -> bool:
        return all(r.ok for r in self.combos) and all(
            c.status.value != "ng" for c in self.detailing + self.seismic)

    def all_checks(self) -> list[CheckResult]:
        return [c for r in self.combos for c in r.all_checks] + self.detailing + self.seismic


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
                               factors=dict(combo.factors), source=combo.source,
                               seismic=combo.seismic, overstrength=combo.overstrength))
    return out


def is_detailing(check: CheckResult) -> bool:
    """A bolt layout check of OpenConex (spacing and edge distances, §J3.4 to §J3.6)."""
    tail = check.id.rsplit(".", 1)[-1]
    return tail.endswith(("_min_spacing", "_max_spacing", "_min_edge", "_max_edge"))


def check(splice: Splice, c: Combination) -> list[CheckResult]:
    """Limit states of one combination."""
    if isinstance(splice, EndPlateSplice):
        return check_end_plate_splice(splice, c.V, c.M, c.P, c.method, c.name)
    if isinstance(splice, BeamSplice):
        return check_beam_splice(splice, c.V, c.M, c.P, c.method, c.name)
    if isinstance(splice, WeldedBeamSplice):
        return check_welded_beam_splice(splice, c.V, c.M, c.P, c.method, c.name)
    if isinstance(splice, WeldedColumnSplice):
        return check_welded_column_splice(splice, c.V, c.M, c.P, c.method, c.name,
                                          V_weak=c.Vw, M_weak=c.Mw)
    return check_column_splice(splice, c.V, c.M, c.P, c.method, c.name, V_weak=c.Vw,
                               M_weak=c.Mw)


def _layout_checks(splice: Splice) -> list[CheckResult]:
    """The layout checks, from a run with no load: they do not depend on it."""
    if isinstance(splice, EndPlateSplice):
        return [x.model_copy(update={"combo": DETAIL_COMBO})
                for x in end_plate_detailing(splice)]
    checks = check(splice, Combination(DETAIL_COMBO))
    plate = butt_plate_detailing(splice) if isinstance(splice, WeldedColumnSplice) else []
    return [x.model_copy(update={"combo": DETAIL_COMBO})
            for x in [c for c in checks if is_detailing(c)] + plate]


def seismic_data(data: dict[str, Any], splice: Splice, units: UnitSystem):
    """``splice_seismic.SpliceSeismic`` of the entry, or None without seismic design."""
    from openfemconex import splice_seismic as ss

    s = data.get("seismic") or {}
    system = s.get("system") or ""
    if not system:
        return None
    if system not in ss.SYSTEMS:
        raise ValueError(f"sistema sísmico desconocido: {system}")
    r = _Reader(units)
    member = data.get("member") or "beam"
    grade = (data.get("beam_grade") if member == "beam" else data.get("column_grade")) \
        or "ASTM A992"
    keys = ("beam",) if member == "beam" else ("upper", "lower")
    plates = bool(own_sections.used({k: data.get(k) for k in keys}))
    Ry = float(s.get("Ry") or 0.0) or ss.expected_Ry(grade, plates)
    if not Ry and plates and ss.expected_Ry(grade):
        raise ValueError(own_sections.rolled_steel(grade))
    if not Ry:
        raise ValueError(f"AISC 341 no da R_y para {grade}: escríbalo en los datos sísmicos")
    return ss.SpliceSeismic(
        system, Ry, splice_height=r.q(s.get("splice_height"), Kind.LENGTH, 0.0),
        clear_height=r.q(s.get("clear_height"), Kind.LENGTH, 0.0),
        story_height=r.q(s.get("story_height"), Kind.LENGTH, 0.0),
        distance=r.q(s.get("distance"), Kind.LENGTH, 0.0),
        protected=r.q(s.get("protected"), Kind.LENGTH, 0.0),
        expected=bool(s.get("expected")))


def all_combinations(data: dict[str, Any], units: UnitSystem,
                     splice: Splice | None = None) -> list[Combination]:
    """The combinations of the load cases and, with seismic design, the capacity
    combinations of AISC 341-22."""
    from openfemconex import splice_seismic as ss

    splice = splice or build(data, units)
    combos = combinations(data, units)
    s = seismic_data(data, splice, units)
    if s is None:
        return combos
    extra = [dataclasses.replace(c, capacity=True)
             for c in ss.capacity_combinations(splice, s, combos)]
    return combos + extra


def run(data: dict[str, Any], units: UnitSystem) -> SpliceResults:
    """Analytic checks of every combination (with the capacity combinations of AISC 341
    when the splice is seismic), the bolt layout once and the seismic requirements."""
    from openfemconex import splice_seismic as ss

    splice = build(data, units)
    out = [ComboResult(c, [x for x in check(splice, c) if not is_detailing(x)])
           for c in all_combinations(data, units, splice)]
    s = seismic_data(data, splice, units)
    seismic = ss.seismic_checks(splice, s, out) if s is not None else []
    return SpliceResults(out, _layout_checks(splice), seismic=seismic)


def summary(data: dict[str, Any]) -> str:
    """One line for the project tree."""
    conf = tr(CONFIGURATIONS.get(data.get("configuration") or "bolted", "?"))
    conf = conf[0].lower() + conf[1:]
    if (data.get("member") or "beam") == "beam":
        return f"{data.get('beam', '?')}, {conf}"
    return tr("{upper} sobre {lower}, {configuration}", upper=data.get("upper", "?"),
              lower=data.get("lower", "?"), configuration=conf)


# -- report ----------------------------------------------------------------------------
def _plates_text(block: dict[str, Any], web: bool) -> str:
    if web:
        lines = int(block.get("columns") or 1)
        text = tr("dos de {height} × {t}; {lines} línea(s) de {rows} pernos a cada lado, "
                  "paso {s}", height=block.get("height"), t=block.get("thickness"),
                  lines=lines, rows=block.get("rows"), s=block.get("spacing"))
        if lines > 1:
            text += tr(", entre líneas {s}", s=block.get("column_spacing"))
        return text + tr("; bordes {member} al extremo del miembro y {plate} al de la placa",
                         member=block.get("lev_member"), plate=block.get("leh_plate"))
    text = tr("exterior de {width} × {t}", width=block.get("width"),
              t=block.get("thickness"))
    if _text(block.get("inner_width")):
        text += tr(" e interiores de {width} × {t} (pernos a doble corte)",
                   width=block.get("inner_width"), t=block.get("inner_thickness"))
    return text + tr("; 2 líneas de {rows} pernos a cada lado, gramil {gage}, paso {s}; "
                     "bordes {member} al extremo del miembro y {plate} al de la placa",
                     rows=block.get("rows"), gage=block.get("gage"), s=block.get("spacing"),
                     member=block.get("lev_member"), plate=block.get("lev_plate"))


def _bolts_text(block: dict[str, Any]) -> str:
    threads = tr("rosca excluida" if block.get("bolt_threads") == "X" else "rosca incluida")
    return tr("{grade} de {d}, {threads}", grade=block.get("bolt_grade"),
              d=block.get("bolt_diameter"), threads=threads)


def _weld_text(w: dict[str, Any]) -> str:
    text = tr("filete de {size}, {electrode}: dos longitudinales de {length} por cubreplaca "
              "a cada lado", size=w.get("size"), electrode=w.get("electrode") or "E70XX",
              length=w.get("length"))
    if w.get("transverse"):
        text += tr(" y una transversal en el extremo de la cubreplaca")
    if _text(w.get("setback")):
        text += tr("; inicio a {setback} del extremo del miembro", setback=w.get("setback"))
    return text


def _data_rows(data: dict[str, Any], splice: Splice) -> list[list[str]]:
    f = data.get("flange") or {}
    w = data.get("weld") or {}
    electrode = w.get("electrode") or "E70XX"
    groups = uses(data)
    rows = []
    if not is_column(splice):
        gap = tr("a tope, sin separación") if "access" in groups else \
            tr("placas de extremo a tope entre sí") if "end_plate" in groups else \
            tr("separación entre extremos {gap}", gap=data.get("gap") or "1/2 in")
        rows.append(["Viga", f"{data.get('beam')}, {data.get('beam_grade')}; {gap}"])
    else:
        filler = splice.filler
        rows.append(["Columnas", tr("{upper} sobre {lower}, {grade}", upper=data.get("upper"),
                                    lower=data.get("lower"),
                                    grade=data.get("column_grade"))])
        plates = tr("las soldaduras" if groups & {"groove", "butt"} else "las cubreplacas")
        rows.append(["Extremos", "Fresados para apoyo por contacto (§J1.4, §M2.6)"
                     if splice.finished_ends else
                     tr("Sin fresar, separación {gap}: {plates} llevan la compresión",
                        gap=data.get("gap") or "0", plates=plates)])
        if "flange_bolts" in groups:
            rows.append(["Rellenos", "No hacen falta (mismo peralte)" if filler < 0.5 else
                         tr("{t} mm en cada ala de la columna de menor peralte",
                            t=f"{filler:.1f}")
                         + (tr(", extendidos y desarrollados (§J5.2)")
                            if splice.filler_developed else "")])
    if "end_plate" in groups:
        e = data.get("end_plate") or {}
        from openfemconex.end_plate_project import LAYOUTS, stiffener_row

        rows.append(["Placas de extremo", tr("{layout}, {width} × {t}, {grade}; gramil {gage}, "
                                             "p_f {pf}",
                                             layout=tr(LAYOUTS.get(e.get("layout"),
                                                                   e.get("layout"))),
                                             width=e.get("width"), t=e.get("thickness"),
                                             grade=e.get("grade"), gage=e.get("gage"),
                                             pf=e.get("pf"))
                                          + (f", p_ext {e.get('pext')}"
                                             if _text(e.get("pext")) else "")])
        rows.append(["Pernos", f"{e.get('bolt_diameter')} {e.get('bolt_grade')} "
                               f"({e.get('bolt_threads') or 'N'})"])
        welds = [tr("alas {size} filete", size=e.get("flange_weld"))
                 if _text(e.get("flange_weld")) else tr("alas CJP"),
                 tr("alma {size} filete a cada lado", size=e.get("web_weld"))
                 if _text(e.get("web_weld")) else tr("alma CJP")]
        rows.append(["Soldaduras de la viga a la placa", ", ".join(welds)
                     + f", {electrode}"])
        rows += stiffener_row(e)
    if "butt" in groups:
        rows += butt_rows(data)
    if "access" in groups:
        rows.append(["Soldaduras", tr("CJP en alas y alma, {electrode} compatible con el "
                                      "metal base", electrode=electrode)])
        rows.append(["Agujeros de acceso", tr("{length} de largo × {height} de alto (§J1.6)",
                                              length=w.get("access_length"),
                                              height=w.get("access_height"))])
    if "groove" in groups:
        if (w.get("joint") or "pjp") == "cjp":
            rows.append(["Soldaduras", tr("CJP en alas y alma, {electrode}",
                                          electrode=electrode)])
        else:
            web = (tr("alma con garganta {throat}", throat=w.get("web_throat"))
                   if _text(w.get("web_throat")) else tr("alma sin soldar"))
            rows.append(["Soldaduras", tr("PJP, {electrode}: alas con garganta efectiva "
                                          "{throat}; {web}", electrode=electrode,
                                          throat=w.get("flange_throat"), web=web)])
    if "flange_plates" in groups:
        if "flange_bolts" in groups:
            rows.append(["Cubreplacas de ala",
                         f"{data.get('plate_grade')}: " + _plates_text(f, False)])
            rows.append([tr("Pernos de ala") + (tr(" (columna superior)") if "fillet" in groups
                                                else ""), _bolts_text(f)])
        else:
            rows.append(["Cubreplacas de ala", tr("{grade}: {width} × {t} sobre cada ala",
                                                  grade=data.get("plate_grade"),
                                                  width=f.get("width"),
                                                  t=f.get("thickness"))])
    if "fillet" in groups:
        where = tr(" (columna inferior, en taller)") if is_column(splice) else ""
        rows.append([tr("Soldaduras de las cubreplacas") + where, _weld_text(w)])
    if splice.web is not None:
        wb = data.get("web") or {}
        rows.append(["Cubreplacas de alma", _plates_text(wb, True)])
        rows.append(["Pernos de alma", _bolts_text(wb)])
    elif is_column(splice) and not groups & {"groove", "butt"}:
        rows.append(["Cubreplacas de alma", "No (el cortante del eje fuerte lo toman las "
                                            "cubreplacas de ala por fricción y contacto)"])
    return rows


def butt_rows(data: dict[str, Any]) -> list[list[str]]:
    """Rows of the butt plate and its stiffeners in the data table."""
    b = data.get("butt") or {}
    w = data.get("weld") or {}
    grade = b.get("grade") or data.get("plate_grade") or "ASTM A572 Gr. 50"
    rows = [["Placa de tope", f"{b.get('width')} × {b.get('depth')} × {b.get('thickness')}, "
                              f"{grade}"],
            ["Soldaduras de las columnas a la placa",
             tr("filete todo alrededor, {electrode}: columna superior {upper}, inferior "
                "{lower}", electrode=w.get("electrode") or "E70XX", upper=b.get("weld_upper"),
                lower=b.get("weld_lower"))]]
    st = data.get("stiffeners") if stiffened(data) else None
    if st:
        height = st.get("height") or tr("hasta el ala de la columna mayor")
        length = st.get("length") or "h/tan 30°"
        welds = ", ".join(t for t in (
            tr("a la placa {size}", size=st.get("plate_weld")) if _text(st.get("plate_weld"))
            else tr("a la placa CJP"), tr("al ala {size}", size=st.get("member_weld"))
            if _text(st.get("member_weld")) else tr("al ala CJP")))
        rows.append(["Atiezadores (cartelas)",
                     tr("{count} por ala sobre la columna menor, {t}, {grade}; alto {height}, "
                        "largo {length}; filetes {welds}", count=st.get("count") or 2,
                        t=st.get("thickness"), grade=st.get("grade") or grade, height=height,
                        length=length, welds=welds)])
    else:
        rows.append(["Atiezadores (cartelas)", "No"])
    return rows


def _loads_blocks(data: dict[str, Any], results: SpliceResults, units: UnitSystem,
                  column: bool) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    keys = [k for k in CASE_KEYS if column or k not in ("Vw", "Mw")]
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
        ("p", tr("Fuerzas en la sección del empalme: V cortante y M momento del eje fuerte, P "
                 "axial positiva en compresión")
              + (tr("; Vw y Mw cortante y momento del eje débil (la mitad en cada ala)")
                 if column else "")
              + ".", ""),
        ("table", ["Caso", "Tipo", *keys], rows, set()),
        ("table", ["Combinación", "Método", "Factores", *keys], combos, set()),
    ]


def _weld_rows(side, units: UnitSystem, analytic: list[CheckResult]) -> list:
    """Rows of the welds in the FEM table: the force of the most loaded line, and the
    FEM check next to the analytic one of the same weld."""
    from openconex.report.builder import fmt

    r, m = side.results, side.model
    if not m.welds or not r.weld_forces:
        return []
    fem = {c.id: c for c in side.checks}
    rows = []

    def ratio(fem_id: str, suffixes: tuple[str, ...]) -> list:
        group = [c.ratio for c in analytic if c.applicable and c.id.endswith(suffixes)]
        mine = fem.get(fem_id)
        return [f"{mine.ratio:.2f}" if mine else "—", f"{max(group):.2f}" if group else "—"]

    fillets = [(wl, f) for wl, f in zip(m.welds, r.weld_forces) if wl.kind != "groove"]
    if fillets:
        wl, f = max(fillets, key=lambda g: math.hypot(*g[1]) / max(g[0].length, 1e-9))
        rows += [[tr("Filete más cargado ({label}): fuerza resultante", label=weld_label(wl.label)),
                  fmt(math.hypot(*f), Kind.FORCE, units), "—"],
                 ["Filetes: demanda / resistencia de diseño (línea más exigida; todos "
                  "los filetes de un lado en el diseño analítico)",
                  *ratio("splice.fem_fillet_weld", ("flange_weld",))]]
    grooves = [(wl, f) for wl, f in zip(m.welds, r.weld_forces) if wl.kind == "groove"]
    if grooves:
        wl, f = max(grooves, key=lambda g: g[1][0])
        rows += [[tr("Soldadura de ranura más traccionada ({label}): fuerza normal",
                     label=weld_label(wl.label)),
                  fmt(max(f[0], 0.0), Kind.FORCE, units), "—"],
                 ["Ranura del ala: demanda / resistencia de diseño",
                  *ratio("splice.fem_groove_weld", ("cjp_flange", "flange_pjp"))]]
    return rows


_WELD_WORDS = {"filete transversal": "transverse fillet", "filete": "fillet",
               "ranura del ala": "flange groove", "columna": "column", "ala": "flange",
               "alma": "web", "borde": "edge", "izquierda": "left", "derecha": "right",
               "superior": "upper", "inferior": "lower"}
_WELD_WORD = re.compile("|".join(rf"\b{w}\b" for w in _WELD_WORDS))


def weld_label(label: str) -> str:
    """The name of a weld line of the CalculiX model in the interface language."""
    from openfemconex.i18n import language

    if language() == "es":
        return label
    return _WELD_WORD.sub(lambda m: _WELD_WORDS[m.group(0)], label)


def is_end_plate_side(side) -> bool:
    """A CalculiX result of an end-plate splice (``end_plate_fem.FemSide``)."""
    return hasattr(side.results, "anchors")


def _end_plate_fem_blocks(side, units: UnitSystem, figures: dict | None,
                          figure_base: str, analytic: list[CheckResult]) -> list:
    """Results of the half model of an end-plate splice next to the analytic design."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block

    res = side.results
    F, S = Kind.FORCE, Kind.STRESS
    T_max = max((a.tension for a in res.anchors), default=0.0)
    rupture = next((c for c in analytic if c.id == "moment.end_plate_bolt_rupture"), None)
    fem_bolt = next((c for c in side.checks if c.id == "end_plate.fem_bolt_tension"), None)
    rows = [
        ["Tracción total en los pernos", fmt(res.anchor_tension_total, F, units), "—"],
        ["Tracción del perno más cargado (con acción de palanca)", fmt(T_max, F, units),
         "—"],
        ["Pernos: demanda / resistencia de diseño",
         f"{fem_bolt.ratio:.2f}" if fem_bolt else "—",
         tr("{ratio} (rotura de pernos)", ratio=f"{rupture.ratio:.2f}") if rupture
         else "—"],
        ["Compresión entre las dos placas", fmt(res.bearing_force, F, units), "—"],
        ["Presión de contacto máxima", fmt(res.bearing_pressure_max, S, units), "—"],
        ["von Mises máximo en la placa", fmt(res.plate_von_mises_max, S, units), "—"],
        ["Deformación plástica de la placa (media por elemento)",
         f"{100 * res.plate_peeq_element:.2f} %", "—"],
    ]
    out = [("h3", "Modelo CalculiX (media unión por simetría)")]
    if not res.converged:
        out.append(("p", tr("El análisis no convergió: llegó al {percent} % de la carga. "
                            "Los resultados son los del último incremento resuelto.",
                            percent=f"{100 * res.load_fraction:.0f}"), "ng"))
    out.append(("table", ["Resultado", "FEM", "Diseño analítico"], rows, {1, 2}))
    bolts = [[f"{a.x:.0f}", f"{a.y:.0f}", fmt(a.tension, F, units),
              fmt(math.hypot(a.Vx, a.Vy), F, units)] for a in res.anchors]
    out.append(("table", ["x [mm]", "y [mm]", "Tracción", "Cortante"], bolts, {2, 3}))
    vtu = side.vtu
    figs = [(c, f"{figure_base}{f}") for c, f in (figures or {}).get(
        vtu.name if vtu is not None else "", []) if f]
    if figs:
        out.append(("figs", "Resultados del modelo", figs, False))
    return out + [("h3", "Verificaciones con demandas del FEM"),
                  _checks_block(side.checks, units)]


def _fem_blocks(side, units: UnitSystem, figures: dict | None, figure_base: str,
                analytic: list[CheckResult], method: Method) -> list:
    """Results, figures and checks of the CalculiX model of one combination, next to the
    analytic design of the same combination (``analytic``)."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block
    from openfemconex.shear_tab_fem import DELTA_MAX, design_strength

    if is_end_plate_side(side):
        return _end_plate_fem_blocks(side, units, figures, figure_base, analytic)
    r, m = side.results, side.model
    F, L = Kind.FORCE, Kind.LENGTH
    rows = []
    for kind, label in (("flange", "de ala"), ("web", "de alma")):
        idx = [i for i, b in enumerate(m.bolts) if b.kind == kind]
        if not idx:
            continue
        worst = max(idx, key=lambda i: r.bolt_deformations[i])
        phi_r = design_strength(m.bolts[worst].r_ult, method)
        group = [c.ratio for c in analytic
                 if c.id.endswith(f"{kind}_bolts") and c.applicable]
        label = tr(label)
        rows += [[tr("Perno {label} más exigido: fuerza", label=label),
                  fmt(r.bolt_forces[worst], F, units), "—"],
                 [tr("Perno {label} más exigido: deformación", label=label),
                  fmt(r.bolt_deformations[worst], L, units),
                  tr("máx. {value}", value=fmt(DELTA_MAX, L, units))],
                 [tr("Pernos {label}: fuerza / resistencia de diseño (perno más exigido; "
                     "grupo en el diseño analítico)", label=label),
                  f"{r.bolt_forces[worst] / phi_r:.2f}" if phi_r > 0 else "—",
                  f"{max(group):.2f}" if group else "—"]]
    rows += _weld_rows(side, units, analytic)
    rows += [["Giro del empalme, eje fuerte (entre secciones a d/4 de las cubreplacas)",
              f"{r.rotation:.5f} rad", "—"],
             ["Acortamiento del empalme (entre las mismas secciones)",
              fmt(r.shortening, L, units), "—"]]
    if m.contact:
        rows.append(["Apoyo de los extremos de las columnas (elementos de contacto)",
                     tr("{n} pares de nodos", n=len(m.contact)), "—"])
    rows += [["Deformación plástica máxima de las cubreplacas", f"{100 * r.plate_peeq:.2f} %",
              "—"],
             ["Deformación plástica máxima de los miembros", f"{100 * r.member_peeq:.2f} %",
              "—"],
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


SEISMIC_COMBO = "AISC 341-22"
"""Name of the block of the seismic requirements in the checks table."""
SEISMIC_SYSTEMS = {"SFRS": "miembro del sistema sismorresistente (§D2.5)",
                   "SMF": "pórtico especial a momento, SMF (§D2.5 y §E3)"}


def _seismic_blocks(data: dict[str, Any], results: SpliceResults, units: UnitSystem) -> list:
    """The seismic design: system, capacity combinations and the requirements that do
    not depend on the loads."""
    from openfemconex.report import _checks_block, _traces_block

    system = (data.get("seismic") or {}).get("system") or ""
    if not system:
        return []
    names = [r.combo.name for r in results.combos if r.combo.capacity]
    text = tr("Diseño sísmico según AISC 341-22: {system}. Las resistencias requeridas que "
              "vienen de resistencias esperadas se dividen por α_s (1.0 LRFD, 1.5 ASD). ",
              system=tr(SEISMIC_SYSTEMS.get(system, system)))
    text += (tr("Combinaciones de capacidad agregadas: {names} (se verifican como las demás, "
                "más abajo). ", names=", ".join(names)) if names else "")
    text += tr("Las combinaciones del proyecto con la carga sísmica amplificada (Ω0) dan la "
               "resistencia requerida de §D2.5b; agréguelas en Cargas si faltan.")
    out = [("h2", "Diseño sísmico (AISC 341-22)"), ("p", text, "")]
    if results.seismic:
        out += [_checks_block(results.seismic, units), _traces_block(results.seismic, units)]
    return out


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
    )
    from openfemconex.splice_advice import installation_notes, limitations, recommendations

    splice = build(data, units)
    column = is_column(splice)
    name = data.get("name") or tr("Empalme")
    conf = tr(CONFIGURATIONS[data.get("configuration") or "bolted"]).lower()
    what = tr("empalme de columna" if column else "empalme de viga")
    fem_figures = fem_figures or {}
    solved = any(r.fem for r in results.combos) or results.curve is not None
    live = [x for x in results.all_checks() if x.applicable]
    worst = max(live, key=lambda x: x.ratio, default=None)
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", f"{name}: {what}, {conf}"),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", tr("AISC 360-22 y Guía de Diseño 16"
                                  if (data.get("configuration") or "") == "end_plate" else
                                  "AISC 360-22 y Manual AISC 16.ª ed. (Partes 7, 8, 11 y 14)")
                    + ("; AISC 341-22" if (data.get("seismic") or {}).get("system")
                       else "")),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", "Modelo de elementos finitos con CalculiX y verificaciones analíticas."
         if solved else "Cálculo analítico (sin modelo de elementos finitos: resuelva con "
                        "CalculiX para agregarlo).", "note"),
        ("verdict", results.ok, tr(". Rige: {check} ({combo}), ratio {ratio}.",
                                   check=check_title(worst), combo=tr(worst.combo),
                                   ratio=f"{worst.ratio:.2f}") if worst else "."),
        ("h2", "Datos"),
        ("table", ["Elemento", "Datos"], _data_rows(data, splice), set()),
    ]
    if picture:
        blocks.append(("figs", "Conexión", [("Vista 3D", f"{figure_base}conexion.png")],
                       False))
    if figures and (data.get("configuration") or "bolted") != "end_plate":
        schemes = [("Cómo viaja la fuerza", f"{figures}/empalme_"
                                            f"{'columna' if column else 'viga'}_fuerzas.png")]
        if (data.get("configuration") or "bolted") != "bolted":
            schemes.append(("Soldaduras", f"{figures}/empalme_soldaduras.png"))
        if solved:
            schemes.append(("Modelo CalculiX", f"{figures}/empalme_modelo.png"))
        blocks.append(("figs", "Esquemas", schemes, False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    butt = "butt" in uses(data)
    if results.detailing:
        blocks += [("h2", DETAIL_COMBO),
                   ("p", "Tamaño de la placa de tope: espacio para las dos columnas, sus "
                         "filetes y los atiezadores. No depende de las cargas." if butt else
                         "Separación mínima y máxima entre pernos (§J3.4, §J3.6) y distancias "
                         "a los bordes de las cubreplacas y del miembro (§J3.5, Tabla J3.4). "
                         "No dependen de las cargas: un perno fuera de estos límites es un "
                         "error de la disposición.", ""),
                   _checks_block(results.detailing, units),
                   _traces_block(results.detailing, units)]
    blocks += _seismic_blocks(data, results, units)
    if results.curve is not None:
        from openfemconex.splice_fem import curve_blocks

        curve = fem_figures.get("curva", "")
        blocks += curve_blocks(results.curve, units,
                               f"{figure_base}{curve}" if curve else "")
    blocks += _loads_blocks(data, results, units, column)
    for r in results.combos:
        c = r.combo
        text = f"V = {c.V / 1e3:.1f} kN, M = {c.M / 1e6:.1f} kN·m, P = {c.P / 1e3:.1f} kN"
        if column:
            text += f", Vw = {c.Vw / 1e3:.1f} kN, Mw = {c.Mw / 1e6:.1f} kN·m"
        blocks += [("h2", tr("Combinación {name} ({method})", name=c.name,
                             method=c.method.value)), ("p", text + ".", "")]
        if c.capacity:
            blocks.append(("p", tr("Combinación de capacidad: {source}.", source=tr(c.source)),
                           "note"))
        if r.worst:
            blocks.append(("verdict", r.ok, tr(" · rige: {check} (ratio {ratio})",
                                               check=check_title(r.worst),
                                               ratio=f"{r.worst.ratio:.2f}")))
        for side in r.fem:
            blocks += _fem_blocks(side, units, fem_figures, figure_base, r.checks, c.method)
        if not r.fem:
            blocks.append(("p", "Esta combinación no se resolvió con CalculiX: solo tiene "
                                "las verificaciones analíticas.", "note"))
        blocks += [("h3", "Verificaciones analíticas"), _checks_block(r.checks, units),
                   ("h3", "Traza de cálculo"), _traces_block(r.all_checks, units)]
    rows = [summary_row(r.combo.name, bool(r.fem), r.fem_checks, r.checks)
            for r in results.combos]
    if results.seismic:
        rows.insert(0, summary_row(SEISMIC_COMBO, False, [], results.seismic))
    if results.detailing:
        rows.insert(0, summary_row(DETAIL_COMBO, False, [], results.detailing))
    blocks += closing_blocks(results.ok, rows, recommendations(results.all_checks()),
                             [*installation_notes(data, splice), *own_sections.notes(data)],
                             "Requisitos de instalación",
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
