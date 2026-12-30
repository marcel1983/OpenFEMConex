# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Moment end-plate connections (beam to column flange) saved in a project file.

An entry of ``openfemconex.connections`` with ``type`` ``moment_end_plate`` holds
the beam, the column, the end plate, the column stiffening, the optional AISC 358
seismic data and the load cases, as texts with units like the rest of the file.

The analytic checks are those of OpenConex (:mod:`openconex.connections.moment`):
end-plate yield lines and bolt forces with prying (AISC Design Guide 16, and
Design Guide 4 for the 8ES plate), the remaining limit states of AISC 360-22 on
the beam side, the column side (flange bending, web yielding, crippling and
buckling, continuity and doubler plates, panel zone) and, when the connection is
seismic, the prequalified BUEEP/BSEEP checks of AISC 358-22 Chapter 6 with AISC
341-22. This module maps the project data to that engine, runs every load
combination and writes the report; the CalculiX model and the moment-rotation
curve are added on top of these results.
"""

from __future__ import annotations

import copy
import datetime as dt
import math
from dataclasses import dataclass, field, replace
from typing import Any

from openconex.connections.moment.end_plate import (
    EXTENDED,
    FLUSH,
    STIFFENED_EXTENSION,
    EndPlate,
    EndPlateLayout,
)
from openconex.connections.moment.fr_moment import (
    FlangeDetail,
    MomentConnection,
    check_moment_connection,
)
from openconex.connections.moment.seismic import (
    Prequalified,
    Seismic,
    SeismicSystem,
    expected_ratios,
    nominal_depth,
    seismic_checks,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import BOLTS, ELECTRODES, STEELS
from openconex.core.model import BoltSpec, Threads
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind, UnitSystem, parse, to_internal

from openfemconex import own_sections
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.i18n import tr
from openfemconex.own_sections import is_i, why
from openfemconex.verdict import CheckSet, summary_row

__all__ = ["CASE_KEYS", "LAYOUTS", "METHODS", "TEMPLATE", "TYPE", "Combination",
           "ComboResult", "EndPlateResults", "build", "case_values", "combinations",
           "new_connection", "prequalified", "report_blocks", "report_docx", "report_html",
           "SEISMIC", "run", "summary"]

TYPE = "moment_end_plate"

LAYOUTS: dict[EndPlateLayout, str] = {
    EndPlateLayout.FLUSH_2: "Al ras, 1 fila por ala",
    EndPlateLayout.FLUSH_4: "Al ras, 2 filas por ala",
    EndPlateLayout.FLUSH_4_STIFFENED_BETWEEN: "Al ras, 2 filas, rigidizador entre filas",
    EndPlateLayout.FLUSH_4_STIFFENED_INSIDE: "Al ras, 2 filas, rigidizador interior",
    EndPlateLayout.EXTENDED_4: "Extendida, 4 pernos (4E)",
    EndPlateLayout.EXTENDED_4_STIFFENED: "Extendida rigidizada, 4 pernos (4ES)",
    EndPlateLayout.EXTENDED_1_2: "Extendida multifila 1/2",
    EndPlateLayout.EXTENDED_1_3: "Extendida multifila 1/3",
    EndPlateLayout.EXTENDED_1_3_STIFFENED: "Extendida multifila 1/3 rigidizada",
    EndPlateLayout.EXTENDED_8_STIFFENED: "Extendida rigidizada, 8 pernos (8ES)",
}
"""Every end-plate layout of OpenConex, with its name in the program."""

PREQUALIFIED: dict[EndPlateLayout, Prequalified] = {
    EndPlateLayout.EXTENDED_4: Prequalified.BUEEP,
    EndPlateLayout.EXTENDED_4_STIFFENED: Prequalified.BSEEP,
    EndPlateLayout.EXTENDED_8_STIFFENED: Prequalified.BSEEP,
}
"""Layouts prequalified by AISC 358-22 Chapter 6 for seismic moment frames."""

CASE_KEYS = ("V", "M", "P", "Vc", "Pc")
"""Forces of a load case: beam shear, moment and axial force (positive in compression)
at the column face; story shear and axial force of the column (panel zone)."""

METHODS = ("LRFD", "ASD")
"""Design methods of the analytic checks (the seismic checks are LRFD)."""

SEISMIC_COMBO = "AISC 358"
"""Name of the capacity-design result block."""
SEISMIC_FEM_ID = "moment.fem_seismic_drift"
"""Check of the AISC 341 drift test of the welded connections (``wm_fem.SeismicPush``)."""

TEMPLATE: dict[str, Any] = {
    "type": TYPE,
    "name": "Placa de extremo",
    "beam": "W21X55",
    "beam_grade": "ASTM A992",
    "column": "W14X109",
    "column_grade": "ASTM A992",
    "electrode": "E70XX",
    "span": "30 ft",
    "end_plate": {
        "layout": "extended_4", "bolt_diameter": "1 1/4 in", "bolt_grade": "ASTM F3125 Gr. A490",
        "bolt_threads": "N",
        "width": "9 in", "thickness": "1 1/4 in", "gage": "5 1/2 in", "pf": "2 in",
        "pf_o": "2 in", "pext": "3 5/8 in", "pb": "", "grade": "ASTM A572 Gr. 50",
        "flange_weld": "", "web_weld": "5/16 in", "weld_reinforcement": "5/16 in",
        "snug_tight": False, "symmetric": True,
    },
    "column_side": {
        "continuity_plate": "5/8 in", "continuity_plate_weld": "", "doubler_plate": "",
        "two_sided": False, "column_end": "continuous", "column_end_distance": "",
        "panel_zone": False,
        "panel_zone_inelastic": False,
    },
    "seismic": None,
    "cases": [{"name": "U", "type": "D", "V": "40 kip", "M": "8039 kip*in"}],
    "combinations": {"methods": ["LRFD"], "include_code": False,
                     "custom": [{"name": "U", "method": "LRFD", "factors": {"U": 1.0}}]},
}
"""A new connection: AISC Design Guide 4 (2nd ed.) four-bolt extended Example A,
with its factored moment typed as one load case and 5/8 in. continuity plates (the
example uses 1/2 in. plates, thinner than the minimum of Design Guide 13 Eq. 4.3-3)."""

SEISMIC: dict[str, Any] = {
    "system": "smf", "gravity_load": "", "gravity_shear": "", "column_axial": "",
    "column_above": True, "stiffener_thickness": "", "column_shear": "",
    "column_height_above": "", "column_height_below": "",
}
"""Seismic block when the user switches it on (BUEEP for 4E, BSEEP for 4ES and 8ES)."""


def new_connection(name: str = "") -> dict[str, Any]:
    data = copy.deepcopy(TEMPLATE)
    if name:
        data["name"] = name
    return data


def prequalified(layout: EndPlateLayout | str) -> Prequalified | None:
    """AISC 358 connection of a layout, or ``None`` when it is not prequalified."""
    return PREQUALIFIED.get(EndPlateLayout(layout))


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

    def need(self, block: dict[str, Any], key: str, label: str,
             kind: Kind = Kind.LENGTH) -> float:
        if not _text(block.get(key)):
            raise ValueError(f"falta {label}")
        return self.q(block.get(key), kind)


def _shape(name: str, grade: str, role: str):
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    try:
        row = aisc_shapes().get(name)
    except Exception as exc:
        raise ValueError(f"perfil no válido para la {role}: {name}{why(name)}") from exc
    if not is_i(row):
        raise ValueError(f"la {role} debe ser un perfil I: {name}")
    return row, row.to_ishape(grade)


def _end_plate(e: dict[str, Any], r: _Reader, stiffener_slenderness: bool = False
               ) -> EndPlate:
    """The end plate of block ``e``. The stiffener of a stiffened extension (4ES, 8ES,
    1/3) takes ``stiffener_thickness`` (empty: the beam web), ``stiffener_grade`` (empty:
    the plate), ``stiffener_length`` (empty: h_st/tan 30°) and the fillets
    ``stiffener_plate_weld`` and ``stiffener_flange_weld`` (empty: CJP, not checked);
    ``stiffener_slenderness`` adds its outstand slenderness (always in splices)."""
    layout = EndPlateLayout(e.get("layout") or "extended_4")
    grade = e.get("grade") or "ASTM A572 Gr. 50"
    bolt_grade = e.get("bolt_grade") or "ASTM F3125 Gr. A325"
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    if bolt_grade not in BOLTS:
        raise ValueError(f"grado de perno desconocido: {bolt_grade}")
    steel = STEELS[grade]
    T = Kind.THICKNESS
    pitch = layout not in (EndPlateLayout.FLUSH_2, EndPlateLayout.EXTENDED_4,
                           EndPlateLayout.EXTENDED_4_STIFFENED)
    extended = layout in EXTENDED
    pretension = _text(e.get("pretension"))
    stiffened = layout in STIFFENED_EXTENSION
    stiffener_grade = _text(e.get("stiffener_grade")) or grade
    if stiffener_grade not in STEELS:
        raise ValueError(f"acero desconocido para el rigidizador: {stiffener_grade}")
    stiffener_Fy = STEELS[stiffener_grade].Fy
    return EndPlate(
        layout=layout,
        bolt=BoltSpec(diameter=r.need(e, "bolt_diameter", "el diámetro de los pernos"),
                      grade=bolt_grade, threads=Threads(e.get("bolt_threads") or "N")),
        width=r.need(e, "width", "el ancho de la placa"),
        thickness=r.need(e, "thickness", "el espesor de la placa", T),
        gage=r.need(e, "gage", "el gramil"),
        pf=r.need(e, "pf", "la distancia p_f del ala a la fila interior"),
        Fy=steel.Fy, Fu=steel.Fu,
        pb=r.need(e, "pb", "el paso p_b entre filas") if pitch else 0.0,
        pf_o=r.need(e, "pf_o", "la distancia p_f,o del ala a la fila exterior")
        if extended else 0.0,
        pext=r.need(e, "pext", "la extensión de la placa") if extended else 0.0,
        ps_o=r.need(e, "ps_o", "la distancia p_s,o al rigidizador")
        if layout is EndPlateLayout.FLUSH_4_STIFFENED_BETWEEN else 0.0,
        stiffener_thickness=r.need(e, "stiffener_thickness", "el espesor del rigidizador", T)
        if layout is EndPlateLayout.FLUSH_4_STIFFENED_BETWEEN else
        r.q(e.get("stiffener_thickness"), T, 0.0) if stiffened else 0.0,
        stiffener_Fy=stiffener_Fy,
        stiffener_length=r.q(e.get("stiffener_length"), Kind.LENGTH, 0.0) if stiffened
        else 0.0,
        stiffener_plate_weld=r.q(e.get("stiffener_plate_weld"), T, 0.0) if stiffened
        else 0.0,
        stiffener_flange_weld=r.q(e.get("stiffener_flange_weld"), T, 0.0) if stiffened
        else 0.0,
        stiffener_slenderness=stiffener_slenderness,
        ps=r.need(e, "ps", "la distancia p_s al rigidizador")
        if layout is EndPlateLayout.FLUSH_4_STIFFENED_INSIDE else 0.0,
        snug_tight=bool(e.get("snug_tight")),
        pretension=r.q(pretension, Kind.FORCE) if pretension else None,
        web_weld=r.q(e.get("web_weld"), T, 0.0),
        flange_weld=r.q(e.get("flange_weld"), T, 0.0),
        weld_reinforcement=r.q(e.get("weld_reinforcement"), T, 0.0),
        symmetric=bool(e.get("symmetric", True)))


def _expected(grade: str, value: Any, plate: bool = False, tensile: bool = False) -> float:
    text = _text(value)
    if text:
        return float(text)
    ratios = expected_ratios(grade, plate)
    if ratios is None and plate and expected_ratios(grade):
        raise ValueError(own_sections.rolled_steel(grade))
    if ratios is None:
        raise ValueError(f"AISC 341 no da R_y/R_t para {grade}: escríbalos en los datos "
                         "sísmicos")
    return ratios[1] if tensile else ratios[0]


def _seismic(data: dict[str, Any], s: dict[str, Any], r: _Reader, layout: EndPlateLayout,
             beam_row, column_row, plate_grade: str, continuity: float) -> Seismic:
    connection = prequalified(layout)
    if connection is None:
        raise ValueError(f"la placa {LAYOUTS[layout]} no está precalificada en AISC 358: "
                         "use 4E, 4ES u 8ES para el diseño sísmico")
    if connection is Prequalified.BSEEP and not _text(s.get("stiffener_thickness")):
        raise ValueError("falta el espesor del rigidizador de la extensión (sísmico)")
    weight = to_internal(beam_row["W"] * 9.80665, "N/m", Kind.FORCE_PER_LENGTH)
    beam_grade = data.get("beam_grade") or "ASTM A992"
    column_grade = data.get("column_grade") or "ASTM A992"
    F = Kind.FORCE
    return Seismic(
        connection=connection, system=SeismicSystem(s.get("system") or "smf"),
        span=r.need(data, "span", "la luz libre de la viga entre caras de columna"),
        beam_Zx=beam_row["Zx"], beam_A=beam_row["A"], beam_weight=weight,
        column_Zx=column_row["Zx"], column_A=column_row["A"],
        Ry_beam=_expected(beam_grade, s.get("Ry_beam"), plate=beam_row.own),
        Rt_beam=_expected(beam_grade, s.get("Rt_beam"), plate=beam_row.own, tensile=True),
        Ry_column=_expected(column_grade, s.get("Ry_column"), plate=column_row.own),
        beam_rolled=not beam_row.own,
        Ry_plate=_expected(plate_grade, s.get("Ry_plate"), plate=True) if continuity else 1.0,
        gravity_load=r.q(s.get("gravity_load"), Kind.FORCE_PER_LENGTH, 0.0),
        gravity_shear=r.q(s.get("gravity_shear"), F, 0.0),
        column_axial=r.q(s.get("column_axial"), F, 0.0),
        column_above=bool(s.get("column_above", True)),
        beam_depth_label=nominal_depth(beam_row.label),
        column_depth_label=nominal_depth(column_row.label),
        stiffener_thickness=r.q(s.get("stiffener_thickness"), Kind.THICKNESS, 0.0),
        stiffener_Fy=STEELS[plate_grade].Fy,
        column_shear=r.q(s.get("column_shear"), F, 0.0),
        column_height_above=r.q(s.get("column_height_above"), Kind.LENGTH, 0.0),
        column_height_below=r.q(s.get("column_height_below"), Kind.LENGTH, 0.0))


def is_end_plate(data: dict[str, Any]) -> bool:
    """Whether an entry is an end plate (``detail`` missing or ``end_plate``) rather than
    a welded or flange-plated connection (:mod:`openfemconex.welded_moment`)."""
    return (data.get("detail") or "end_plate") == "end_plate"


def build(data: dict[str, Any], units: UnitSystem) -> MomentConnection:
    """OpenConex model of one ``moment_end_plate`` entry; ``units`` gives the unit of
    bare numbers. Entries with another ``detail`` go to ``welded_moment.build``."""
    if not is_end_plate(data):
        from openfemconex import welded_moment

        return welded_moment.build(data, units)
    r = _Reader(units)
    beam_row, beam = _shape(data.get("beam", ""), data.get("beam_grade") or "ASTM A992",
                            "viga")
    column_row, column = _shape(data.get("column", ""),
                                data.get("column_grade") or "ASTM A992", "columna")
    e = data.get("end_plate") or {}
    ep = _end_plate(e, r)
    seismic_ts = r.q((data.get("seismic") or {}).get("stiffener_thickness"),
                     Kind.THICKNESS, 0.0)
    if ep.layout in STIFFENED_EXTENSION and not ep.stiffener_thickness and seismic_ts:
        # the extension stiffener of the seismic data (AISC 358) is the same plate
        ep = replace(ep, stiffener_thickness=seismic_ts)
    plate_grade = e.get("grade") or "ASTM A572 Gr. 50"
    electrode = data.get("electrode") or "E70XX"
    if electrode not in ELECTRODES:
        raise ValueError(f"electrodo desconocido: {electrode}")
    c = data.get("column_side") or {}
    T = Kind.THICKNESS
    continuity = r.q(c.get("continuity_plate"), T, 0.0)
    seismic = None
    if data.get("seismic"):
        seismic = _seismic(data, data["seismic"], r, ep.layout, beam_row, column_row,
                           plate_grade, continuity)
    # a column that ends at the joint: distance from the top edge of the plate to its top
    # (projects saved before carry only the flag "near the end": the top at the plate)
    end = c.get("column_end") or ("top" if c.get("column_near_end") else "continuous")
    top_distance = None
    if end == "top":
        top_distance = r.q(c.get("column_end_distance"), Kind.LENGTH, 0.0)
        if top_distance < 0:
            raise ValueError("la columna debe llegar al menos al borde superior de la placa")
    from openfemconex.ep_scene import plate_height

    near = False
    if top_distance is not None:
        # §J10.2: the flange force within d of the column end
        top, _ = plate_height(beam, ep)
        near = top_distance + top - (beam.d - beam.tf) / 2 <= column.d
    mc = MomentConnection(
        detail=FlangeDetail.END_PLATE, beam=beam, beam_Sx=beam_row["Sx"], column=column,
        end_plate=ep, plate_Fy=ep.Fy, plate_Fu=ep.Fu, FEXX=ELECTRODES[electrode].FEXX,
        continuity_plate=continuity,
        continuity_plate_width=r.q(c.get("continuity_plate_width"), Kind.LENGTH, 0.0),
        continuity_plate_weld=r.q(c.get("continuity_plate_weld"), T, 0.0),
        doubler_plate=r.q(c.get("doubler_plate"), T, 0.0),
        doubler_weld=r.q(c.get("doubler_weld"), T, 0.0),
        two_sided=bool(c.get("two_sided")), column_near_end=near,
        panel_zone=bool(c.get("panel_zone")),
        panel_zone_inelastic=bool(c.get("panel_zone_inelastic")), seismic=seismic)
    return with_column_top(mc, top_distance)


def with_column_top(mc: MomentConnection, distance: float | None) -> MomentConnection:
    """``mc`` carrying the distance from the top edge of the end plate to the top of a
    column that ends at the joint (None: a continuous column). OpenConex has only the
    flag ``column_near_end``; the distance rides on the frozen dataclass as an extra
    attribute, read with ``column_top``."""
    object.__setattr__(mc, "column_top_distance", distance)
    return mc


def column_top(mc: MomentConnection) -> float | None:
    """Distance from the top edge of the end plate to the top of the column [mm], or
    None for a continuous column."""
    return getattr(mc, "column_top_distance", None)


def end_distances(mc: MomentConnection) -> tuple[float, float] | None:
    """Of a column that ends at the joint: (distance from the force of the top beam
    flange to the column top, distance from the top bolt row to the column top) [mm]."""
    from openfemconex.ep_scene import bolt_rows, plate_height

    distance = column_top(mc)
    if distance is None or mc.end_plate is None:
        return None
    beam, ep = mc.beam, mc.end_plate
    top, _ = plate_height(beam, ep)
    return (distance + top - (beam.d - beam.tf) / 2,
            distance + top - max(bolt_rows(beam, ep)))


# §J10.3 and §J10.5 reduce the strength only within d/2 of the end, §J10.2 within d
HALF_DEPTH_CHECKS = ("moment.column_web_crippling", "moment.column_web_compression_buckling")


def _column_end_checks(mc: MomentConnection, checks: list[CheckResult], method: Method,
                       combo: str, run_far) -> list[CheckResult]:
    """Adjust the column checks of a column that ends at the joint.

    * Between d/2 and d from the end only web local yielding is reduced: the crippling
      and compression buckling come from a run without the end reduction (``run_far``).
    * Column flange bending (Design Guide 4, Tables 3.4 and 3.5) with the top bolt row
      closer to the column top than the yield line distance s: the yield line above
      that row cannot form, and the free end of the flange takes its place. Y_c loses
      the term of that line, b_fc/2 · h/s, and the diagonal lines reach the end
      instead of s: 2/g · h · (e − s). This end pattern is the program's own extension
      of the tabulated mechanisms, which assume a continuous column.
    """
    import dataclasses
    import math

    from openconex.connections.moment.end_plate import COLUMN_TABLE, _column_yield_parameter
    from openconex.kernel.design import Calc

    from openfemconex.ep_scene import bolt_rows

    ends = end_distances(mc)
    if ends is None:
        return checks
    a, e = ends
    col, beam, ep = mc.column, mc.beam, mc.end_plate
    if mc.column_near_end and a >= col.d / 2:
        far = run_far(with_column_top(dataclasses.replace(mc, column_near_end=False),
                                      column_top(mc)))
        by_id = {r.id: r for r in far}
        checks = [by_id.get(r.id, r) if r.id in HALF_DEPTH_CHECKS else r for r in checks]
    if ep.layout not in COLUMN_TABLE:
        return checks
    bending = next((r for r in checks if r.id == "moment.column_flange_bending"), None)
    s = 0.5 * math.sqrt(col.bf * ep.gage)
    if bending is None or e >= s:
        return checks
    clause = (f"AISC Design Guide 4, {COLUMN_TABLE[ep.layout]}, con el borde libre del "
              "extremo de la columna (patrón propio del programa)")
    c = Calc(method, combo)
    L = Kind.LENGTH
    plates = mc.continuity_plate > 0
    Y = c.step("Y_c", "", _column_yield_parameter(mc, Calc(method), plates), L,
               f"AISC Design Guide 4, {COLUMN_TABLE[ep.layout]}")
    s = c.step("s", r"\frac{1}{2}\sqrt{b_{fc} g}", s, L, clause)
    ee = c.step("e", "", e, L, clause)
    h = c.step("h_{ext}", "", max(bolt_rows(beam, ep)) + (beam.d - beam.tf) / 2, L, clause)
    Ye = c.step("Y_{c,ext}", r"Y_c - \frac{b_{fc}}{2}\frac{h_{ext}}{s}"
                             r" + \frac{2}{g} h_{ext}(e - s)",
                max(Y - col.bf / 2 * h / s + 2 / ep.gage * h * (ee - s), 1e-9), L, clause)
    treq = c.step("t_{fc,req}", r"t_{fc,req}\sqrt{Y_c/Y_{c,ext}}",
                  bending.demand * math.sqrt(Y / Ye), Kind.THICKNESS, clause)
    checks = list(checks)
    checks.append(c.result("end_plate.column_flange_end", clause, treq, col.tf,
                           Kind.THICKNESS))
    return checks


def _kind(key: str) -> Kind:
    return Kind.MOMENT if key.startswith("M") else Kind.FORCE


@dataclass
class Combination:
    name: str
    method: Method = Method.LRFD
    V: float = 0.0
    M: float = 0.0
    P: float = 0.0
    Vc: float = 0.0
    Pc: float = 0.0
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""


@dataclass
class ComboResult(CheckSet):
    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results, when solved (later phases)."""


@dataclass
class EndPlateResults:
    """Checks of every combination plus, for a seismic connection, the AISC 358 block."""

    combos: list[ComboResult]
    seismic: list[CheckResult] = field(default_factory=list)
    curve: Any = None
    """The moment-rotation curve (``end_plate_fem.MomentRotation``), once solved."""
    detailing: list[CheckResult] = field(default_factory=list)
    """Bolt spacing, edge distances and flange clearance (``bolt_detailing``)."""
    seismic_push: Any = None
    """AISC 341 drift test of a welded connection (``wm_fem.SeismicPush``), once solved;
    its check is in ``seismic``."""

    @property
    def ok(self) -> bool:
        return (all(r.ok for r in self.combos)
                and all(c.status.value != "ng" for c in self.seismic + self.detailing))

    def all_checks(self) -> list[CheckResult]:
        return [c for r in self.combos for c in r.all_checks] + self.seismic + self.detailing


def bolt_detailing(mc: MomentConnection) -> list[CheckResult]:
    """Layout of the bolts: spacing (§J3.4), edge distances (§J3.5) in the end plate and
    in the column flange (its tips and, at a column that ends at the joint, its top),
    and the clearance of the rows to the beam flanges."""
    from openfemconex.detailing import bolt_layout, flange_clearance
    from openfemconex.ep_scene import bolt_rows, plate_height

    beam, ep, col = mc.beam, mc.end_plate, mc.column
    rows = bolt_rows(beam, ep)
    g = ep.gage
    points = [(z, y) for z in rows for y in (-g / 2, g / 2)]
    top, bottom = plate_height(beam, ep)
    plate = min(top - max(rows), min(rows) - bottom, (ep.width - g) / 2)
    flange = (col.bf - g) / 2
    ends = end_distances(mc)
    if ends is not None:
        flange = min(flange, ends[1])
    out = bolt_layout(points, ep.bolt.diameter,
                      [("plate", "la placa de extremo", plate),
                       ("column_flange", "el ala de la columna"
                        + (" (puntas y tope)" if ends is not None else " (puntas)"), flange)])
    inner, outer = beam.d / 2 - beam.tf, beam.d / 2
    gaps = [abs(z) - outer if abs(z) > outer else inner - abs(z) for z in rows]
    out.append(flange_clearance(min(gaps), ep.bolt.diameter))
    return out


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


def run(data: dict[str, Any], units: UnitSystem) -> EndPlateResults:
    """Analytic checks of every combination and, if seismic, the AISC 358 checks."""
    mc = build(data, units)
    out = []
    for combo in combinations(data, units):
        column_shear = combo.Vc if mc.panel_zone else None
        def check(m, combo=combo, column_shear=column_shear):
            return check_moment_connection(m, combo.V, combo.M, combo.method, combo.name,
                                           column_shear=column_shear,
                                           column_axial=abs(combo.Pc), P=combo.P)

        checks = _column_end_checks(mc, check(mc), combo.method, combo.name, check)
        out.append(ComboResult(combo, checks))
    seismic = seismic_checks(mc) if mc.seismic is not None else []
    if mc.detail is FlangeDetail.END_PLATE:
        detail = bolt_detailing(mc)
    else:
        from openfemconex import welded_moment

        detail = welded_moment.detailing(mc)
    return EndPlateResults(out, seismic, detailing=detail)


def summary(data: dict[str, Any]) -> str:
    """One line for the project tree."""
    if not is_end_plate(data):
        from openfemconex import welded_moment

        return welded_moment.summary(data)
    e = data.get("end_plate") or {}
    try:
        layout = tr(LAYOUTS[EndPlateLayout(e.get("layout"))])
    except ValueError:
        layout = str(e.get("layout", "?"))
    seismic = tr(", sísmica") if data.get("seismic") else ""
    return tr("{beam} a {column}, {layout}", beam=data.get("beam", "?"),
              column=data.get("column", "?"), layout=layout) + seismic


# -- report ----------------------------------------------------------------------------
def stiffener_row(e: dict[str, Any]) -> list[list[str]]:
    """Report row of the extension stiffener of a 4ES, 1/3 or 8ES plate (empty for the
    other layouts)."""
    try:
        layout = EndPlateLayout(e.get("layout") or "")
    except ValueError:
        return []
    if layout not in STIFFENED_EXTENSION:
        return []

    def weld(key: str) -> str:
        return (tr("filete de {size} a cada lado", size=e.get(key)) if _text(e.get(key))
                else "CJP")

    return [["Rigidizador de la extensión",
             tr("espesor {t}, {grade}, alto p_ext {h}, largo {length} (Guía de Diseño 39); "
                "soldadura a la placa: {plate}; al ala: {flange}",
                t=_text(e.get("stiffener_thickness")) or tr("el del alma de la viga"),
                grade=_text(e.get("stiffener_grade")) or e.get("grade"), h=e.get("pext"),
                length=_text(e.get("stiffener_length")) or "h_st/tan 30°",
                plate=weld("stiffener_plate_weld"), flange=weld("stiffener_flange_weld"))]]


def _data_rows(data: dict[str, Any], mc: MomentConnection) -> list[list[str]]:
    e, c = data.get("end_plate") or {}, data.get("column_side") or {}
    ep = mc.end_plate
    assert ep is not None
    layout = tr(LAYOUTS[ep.layout])
    welds = []
    if _text(e.get("flange_weld")):
        welds.append(tr("alas con filete de {size}", size=e.get("flange_weld")))
    elif _text(e.get("weld_reinforcement")):
        welds.append(tr("alas con penetración completa y refuerzo de {size}",
                        size=e.get("weld_reinforcement")))
    else:
        welds.append(tr("alas con penetración completa"))
    welds.append(tr("alma con filete de {size} a cada lado", size=e.get("web_weld"))
                 if _text(e.get("web_weld")) else tr("alma con penetración completa"))
    dims = [tr("gramil {g}", g=e.get("gage")), f"p_f,i {e.get('pf')}"]
    for key, label in (("pb", "p_b"), ("pf_o", "p_f,o"), ("pext", tr("extensión")),
                       ("ps_o", "p_s,o"), ("ps", "p_s"),
                       ("stiffener_thickness", tr("rigidizador"))):
        if _text(e.get(key)):
            dims.append(f"{label} {e.get(key)}")
    rows = [
        ["Viga", f"{data.get('beam')}, {data.get('beam_grade')}"],
        ["Columna", f"{data.get('column')}, {data.get('column_grade')}; " + tr("unión al ala")
                    + (tr("; vigas a ambos lados") if c.get("two_sided") else "")],
        ["Placa de extremo", f"{layout}, {e.get('width')} × {e.get('thickness')}, "
                             f"{e.get('grade')}; " + ", ".join(dims)],
        ["Pernos", tr("{grade} de {d}, {n} en el ala traccionada", grade=e.get("bolt_grade"),
                      d=e.get("bolt_diameter"), n=ep.tension_bolts)
                   + tr(", ajustados sin pretensión" if ep.snug_tight else ", pretensados")
                   + ("" if ep.symmetric else tr("; solo 2 pernos en el ala comprimida"))],
        ["Soldaduras", f"{data.get('electrode') or 'E70XX'}: " + "; ".join(welds)],
        *stiffener_row(e),
    ]
    stiff = []
    if _text(c.get("continuity_plate")):
        stiff.append(tr("placas de continuidad de {t}", t=c.get("continuity_plate")))
    if _text(c.get("doubler_plate")):
        stiff.append(tr("placa doble de {t}", t=c.get("doubler_plate")))
    rows.append(["Columna rigidizada", ", ".join(stiff) if stiff else "No"])
    distance = column_top(mc)
    rows.append(["Extremo de la columna",
                 "Continua arriba y abajo del nudo" if distance is None else
                 tr("Termina en el nudo, {d} sobre el borde superior de la placa",
                    d=c.get("column_end_distance") or "0")
                 + (tr(" (§J10: resistencias del alma reducidas)") if mc.column_near_end
                    else "")])
    if data.get("seismic"):
        s = data["seismic"]
        system = "Pórtico especial (SMF)" if (s.get("system") or "smf") == "smf" else \
            "Pórtico intermedio (IMF)"
        conn = prequalified(ep.layout)
        rows.append(["Diseño sísmico", tr("{system}, conexión precalificada {conn} (AISC "
                                          "358-22 cap. 6), luz libre {span}",
                                          system=tr(system),
                                          conn=conn.value.upper() if conn else "—",
                                          span=data.get("span"))])
    return rows


def _loads_blocks(data: dict[str, Any], results: EndPlateResults, units: UnitSystem,
                  panel: bool) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    keys = [k for k in CASE_KEYS if panel or k not in ("Vc", "Pc")]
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
        ("p", "Fuerzas de la viga en la cara de la columna: V cortante, M momento, P axial "
              "positiva en compresión; Vc y Pc cortante de piso y axial de la columna para "
              "la zona de panel." if panel else
              "Fuerzas de la viga en la cara de la columna: V cortante, M momento, P axial "
              "positiva en compresión.", ""),
        ("table", ["Caso", "Tipo", *keys], rows, set()),
        ("table", ["Combinación", "Método", "Factores", *keys], combos, set()),
    ]


def _fem_blocks(side, units: UnitSystem, figures: dict | None = None,
                figure_base: str = "") -> list:
    """Results, bolt forces, figures and checks of the CalculiX model of one combination
    (``end_plate_fem.FemSide``)."""
    from openconex.report.builder import fmt

    from openfemconex import wm_fem
    from openfemconex.report import _checks_block

    if isinstance(side.model, wm_fem.WMFemModel):
        return _wm_fem_blocks(side, units, figures, figure_base)
    res = side.results
    F, S = Kind.FORCE, Kind.STRESS
    blocks: list = [("h3", "Modelo CalculiX")]
    if not res.converged:
        blocks.append(("p", tr("El análisis no convergió: llegó al {pct} % de la carga. Los "
                               "resultados son los del último incremento resuelto.",
                               pct=f"{100 * res.load_fraction:.0f}"), "ng"))
    T_max = max((a.tension for a in res.anchors), default=0.0)
    rows = [
        ["Tracción total en los pernos", fmt(res.anchor_tension_total, F, units)],
        ["Tracción del perno más cargado (con acción de palanca)", fmt(T_max, F, units)],
        ["Compresión de la placa sobre el ala de la columna", fmt(res.bearing_force, F, units)],
        ["Presión de contacto máxima", fmt(res.bearing_pressure_max, S, units)],
        ["von Mises máximo en la placa", fmt(res.plate_von_mises_max, S, units)],
        ["Deformación plástica de la placa (media por elemento)",
         f"{100 * res.plate_peeq_element:.2f} %"],
        ["von Mises máximo en el ala de la columna", fmt(res.flange_von_mises_max, S, units)],
        ["Deformación plástica del ala de la columna (media por elemento)",
         f"{100 * res.flange_peeq_element:.2f} %"],
    ]
    if side.model.stiffeners:
        rows.append(["Deformación plástica de los rigidizadores (media por elemento)",
                     f"{100 * res.stiffener_peeq_element:.2f} %"])
    blocks.append(("table", ["Resultado", "FEM"], rows, {1}))
    bolts = [[f"{a.x:.0f}", f"{a.y:.0f}", fmt(a.tension, F, units),
              fmt(math.hypot(a.Vx, a.Vy), F, units)] for a in res.anchors]
    blocks.append(("table", ["x [mm]", "y [mm]", tr("Tracción"), tr("Cortante")], bolts,
                   {2, 3}))
    vtu = side.vtu
    figs = [(c, f"{figure_base}{f}") for c, f in (figures or {}).get(
        vtu.name if vtu is not None else "", []) if f]
    if figs:
        blocks.append(("figs", "Resultados del modelo", figs, False))
    blocks += [("h3", "Verificaciones con demandas del FEM"), _checks_block(side.checks, units)]
    return blocks


def _wm_fem_blocks(side, units: UnitSystem, figures: dict | None = None,
                   figure_base: str = "") -> list:
    """Results, bolt forces, figures and checks of the CalculiX model of a welded moment
    connection (``wm_fem.FemSide``) for one combination."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block

    res = side.results
    blocks: list = [("h3", "Modelo CalculiX")]
    if not res.converged:
        blocks.append(("p", tr("El análisis no convergió: llegó al {pct} % de la carga. Los "
                               "resultados son los del último incremento resuelto.",
                               pct=f"{100 * res.fraction:.0f}"), "ng"))
    pct = {k: f"{100 * v:.2f} %" for k, v in res.peeq.items()}
    rows = [["Deformación plástica de la viga (media por elemento)", pct.get("beam", "—")],
            ["Deformación plástica del ala de la columna", pct.get("flange", "—")],
            ["Deformación plástica del alma de la columna", pct.get("web", "—")],
            ["Deformación plástica de la placa del alma", pct.get("plate", "—")]]
    if "continuity" in pct:
        rows.append(["Deformación plástica de las placas de continuidad", pct["continuity"]])
    if "doubler" in pct:
        rows.append(["Deformación plástica de la placa doble", pct["doubler"]])
    if "flange_plate" in pct:
        rows.append(["Deformación plástica de las placas de ala", pct["flange_plate"]])

    def flow(pair) -> str:
        return (f"{fmt(pair[0], Kind.FORCE_PER_LENGTH, units)}, "
                f"{fmt(pair[1], Kind.FORCE_PER_LENGTH, units)}")

    rows.append(["Soldadura de la placa del alma: fuerza normal y cortante por unidad de "
                 "largo", flow(res.weld)])
    fp_data = getattr(side.model, "fp_data", [])
    for k, (where, pair) in enumerate(zip(("superior", "inferior"),
                                          getattr(res, "fp_column_weld", []))):
        if k < len(fp_data) and fp_data[k]["column_weld"] <= 0:
            continue  # CJP weld: part of the plate, without a force of its own
        rows.append([f"Soldadura de la placa de ala {where} a la columna: fuerza normal y "
                     "cortante por unidad de largo", flow(pair)])
    for where, pair in zip(("superior", "inferior"), getattr(res, "fp_beam_weld", [])):
        rows.append([f"Soldadura de la placa de ala {where} a la viga (un filete): fuerza "
                     "normal y cortante por unidad de largo", flow(pair)])
    blocks.append(("table", ["Resultado", "FEM"], rows, {1}))
    if res.bolt_shear:
        bolts = [[str(k + 1), fmt(v, Kind.FORCE, units)] for k, v in enumerate(res.bolt_shear)]
        blocks.append(("table", [tr("Perno del alma"), tr("Cortante")], bolts, {1}))
    fbolts = getattr(res, "flange_bolt_shear", [])
    if fbolts:
        model = side.model
        rows_b = [[tr("superior") if b.z > 0 else tr("inferior"), f"{b.x:.0f}", f"{b.y:.0f}",
                   fmt(v, Kind.FORCE, units)] for b, v in zip(model.flange_bolts, fbolts)]
        blocks.append(("table", [tr("Placa"), "x [mm]", "y [mm]", tr("Cortante")], rows_b,
                       {3}))
    vtu = side.vtu
    figs = [(c, f"{figure_base}{f}") for c, f in (figures or {}).get(
        vtu.name if vtu is not None else "", []) if f]
    if figs:
        blocks.append(("figs", "Resultados del modelo", figs, False))
    blocks += [("h3", "Verificaciones con demandas del FEM"), _checks_block(side.checks, units)]
    return blocks


def _push_blocks(push, units: UnitSystem) -> list:
    """The AISC 341 drift test of a welded connection on the CalculiX model."""
    if push is None:
        return []
    from openconex.report.builder import fmt

    M = Kind.MOMENT
    at = push.moment_at(push.drift)
    rows = [
        ["Sistema", "SMF (§E3.6b)" if push.system == "smf" else "IMF (§E2.6b)"],
        ["Voladizo de la cara al punto de inflexión", fmt(push.lever, Kind.LENGTH, units)],
        ["M_p de la viga (F_y Z_x)", fmt(push.Mp, M, units)],
        ["Momento máximo en la cara", tr("{m} ({r} M_p)", m=fmt(push.M_max, M, units),
                                        r=f"{push.M_max / push.Mp:.2f}")],
        [tr("Momento en la cara a {d} rad", d=f"{push.drift:.2f}"),
         tr("{m} ({r} M_p)", m=fmt(at, M, units), r=f"{at / push.Mp:.2f}")
         if at is not None else "no se alcanza"],
        ["Deriva máxima alcanzada", f"{push.drift_max:.3f} rad"],
    ]
    step = max(1, len(push.points) // 10)
    pts = [[f"{t:.4f}", fmt(m, M, units), f"{m / push.Mp:.2f}"]
           for t, m in push.points[::step]]
    return [
        ("h3", "Ensayo de deriva con CalculiX"),
        ("p", "La viga es un voladizo desde la cara de la columna hasta el punto de inflexión "
              "(media luz) y su extremo se empuja hacia abajo de forma monótona, con no "
              "linealidad geométrica, hasta 1.1 veces la deriva requerida. La deriva es la "
              "flecha del extremo sobre el voladizo (la columna no se deforma lateralmente). "
              "AISC 341 pide al menos 0.80 M_p en la cara a esa deriva; el ensayo es monótono "
              "y no reemplaza los ensayos cíclicos ni la precalificación.", ""),
        ("table", ["Resultado", "FEM"], rows, {1}),
        ("table", [tr("Deriva [rad]"), tr("Momento en la cara"), "M/M_p"], pts, {1, 2}),
    ]


def _curve_blocks(curve, units: UnitSystem, figure: str = "", figure_base: str = "",
                  about: str = "") -> list:
    """The moment-rotation curve, its stiffness and the FR/PR classification. ``about``: how the
    curve was made, for the connections with a model of their own."""
    from openconex.report.builder import fmt

    blocks: list = [("h2", "Curva momento-rotación")]
    if curve is None:
        return blocks + [("p", "La curva se calcula con CalculiX: use Análisis › Resolver "
                               "(se resuelve siempre, aunque no haya combinaciones marcadas).",
                          "note")]
    from openfemconex.end_plate_fem import FR_LIMIT, ROTATION_REF, SIMPLE_LIMIT

    M = Kind.MOMENT
    name = {"FR": "totalmente restringida (FR)", "PR": "parcialmente restringida (PR)",
            "simple": "simple"}[curve.classification]
    made = [about] if about else [
        tr("Momento solo, creciente hasta 1.5 veces el mayor de las combinaciones, con los "
           "pernos pretensados (T_b = {tb} kN).", tb=f"{curve.pretension / 1e3:.0f}")
        if curve.pretension > 0 else
        tr("Momento solo, creciente hasta 1.5 veces el mayor de las combinaciones."),
        tr("La rotación es la del extremo de la viga, sin su deformación elástica, respecto "
           "de la sección de la columna en el eje de la viga: incluye la distorsión por "
           "cortante de la zona de panel." if curve.panel_zone else
           "La rotación es la del extremo de la viga, sin su deformación elástica, respecto "
           "del ala de la columna sobre el alma entre las alas de la viga: solo la conexión "
           "(placa, pernos y flexión local del ala), sin la zona de panel." if
           curve.pretension > 0 else
           "La rotación es la de la viga junto a la conexión, sin su deformación elástica, "
           "respecto de la cara de la columna: solo la conexión, sin la zona de panel."),
        tr("La flexión del tramo de columna del modelo no se incluye.")]
    blocks.append(("p", " ".join([
        *made,
        tr("Clasificación según el comentario de AISC 360-22 §B3.4: FR si K_s·L/EI ≥ {fr}, "
           "simple si ≤ {simple}, PR entre ambos.", fr=f"{FR_LIMIT:g}",
           simple=f"{SIMPLE_LIMIT:g}")]), ""))
    if figure:
        blocks.append(("figs", "", [("Curva momento-rotación", f"{figure_base}{figure}")],
                       False))
    theta_s = curve.rotation_at(curve.Ms) if curve.Ms > 0 else None
    M_ref = curve.M_ref
    rows = [
        ["Momento de servicio M_s", fmt(curve.Ms, M, units)],
        ["Rotación en servicio θ_s",
         f"{1000 * theta_s:.2f} mrad" if theta_s is not None else "—"],
        ["Rigidez secante K_s = M_s/θ_s", f"{fmt(curve.Ks, M, units)}/rad"],
        ["Rigidez inicial", f"{fmt(curve.initial_stiffness, M, units)}/rad"],
        ["Luz de la viga L", fmt(curve.span, Kind.LENGTH, units)],
        ["K_s·L/EI", f"{curve.stiffness_ratio:.1f}"],
        ["Clasificación", name],
    ]
    alt = curve.alternate
    if alt is not None:
        rows.append([tr("K_s·L/EI {label} (comparación)", label=alt.label),
                     (f"{alt.stiffness_ratio:.1f}" if math.isfinite(alt.stiffness_ratio)
                      else "∞") + f" ({alt.classification})"])
    rows += [
        ["Momento máximo alcanzado", tr("{m} a {theta} mrad", m=fmt(curve.M_max, M, units),
                                        theta=f"{1000 * curve.theta_max:.1f}")
                                     + ("" if curve.converged else
                                        " " + tr("(el modelo no resiste más)"))],
        [tr("Momento a {theta} mrad", theta=f"{1000 * ROTATION_REF:.0f}"),
         fmt(M_ref, M, units) if M_ref is not None else "no se alcanza"],
    ]
    blocks.append(("table", ["Resultado", "Valor"], rows, {1}))
    return blocks


def report_blocks(data: dict[str, Any], results: EndPlateResults, units: UnitSystem,
                  info: dict[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: dict | None = None) -> list:
    """Calculation report of one connection, as the blocks of ``openfemconex.report``:
    data, loads, then for each combination the CalculiX model (when solved), the
    analytic checks and their traces, the AISC 358 block, and the common closing
    (summary, recommendations, installation, scope). ``fem_figures`` are those of
    ``scenes.render_through_bolt_figures``."""
    from openfemconex.report import (
        _checks_block,
        _traces_block,
        check_title,
        closing_blocks,
    )

    mc = build(data, units)
    end_plate = mc.detail is FlangeDetail.END_PLATE
    name = data.get("name") or ("Placa de extremo" if end_plate else "Momento")
    seismic = bool(results.seismic)
    norms = ("AISC 360-22, AISC Design Guide 16 y Design Guide 4" if end_plate else
             "AISC 360-22 y AISC Steel Construction Manual 16.ª ed. (Partes 9 a 12)")
    if mc.support.value == "web":
        norms += ", AISC Design Guide 13"
    if seismic:
        norms += ", AISC 358-22 y AISC 341-22"
    if end_plate:
        from openfemconex.end_plate_advice import (
            installation_notes,
            limitations,
            recommendations,
        )
    else:
        from openfemconex.welded_moment_advice import (
            installation_notes,
            limitations,
            recommendations,
        )
    from openfemconex import welded_moment
    fem_figures = fem_figures or {}
    solved = any(r.fem for r in results.combos)
    method = ("Modelo de elementos finitos con CalculiX (viga elástica, placa y ala de la "
              "columna elastoplásticas, contacto placa-ala, pernos solo a tracción) y "
              "verificaciones analíticas." if solved else
              "Cálculo analítico (sin modelo de elementos finitos: resuelva con CalculiX "
              "para agregarlo).")
    live = [x for x in results.all_checks() if x.applicable]
    worst = max(live, key=lambda x: x.ratio, default=None)
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", tr("{name}: viga-columna a momento con placa de extremo",
                                   name=name) if end_plate else
                    tr("{name}: viga-columna a momento, {detail}", name=name,
                       detail=tr(welded_moment.DETAILS[mc.detail.value]).lower())),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", tr(norms)),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", method, "note"),
        ("verdict", results.ok, tr(". Rige: {check} ({combo}), ratio {ratio}.",
                                   check=check_title(worst), combo=tr(worst.combo),
                                   ratio=f"{worst.ratio:.2f}") if worst else "."),
        ("h2", "Datos"),
        ("table", ["Elemento", "Datos"],
         _data_rows(data, mc) if end_plate else welded_moment.data_rows(data, mc), set()),
    ]
    if picture:
        blocks.append(("figs", "Conexión", [("Vista 3D", f"{figure_base}conexion.png")],
                       False))
    if figures and end_plate:
        blocks.append(("figs", "Esquemas", [
            ("Cómo viaja la fuerza", f"{figures}/placa_extremo_fuerzas.png"),
            ("Estados límite de la columna", f"{figures}/placa_extremo_columna.png")], False))
    elif figures:
        blocks.append(("figs", "Esquemas", [
            ("Configuraciones de momento soldado", f"{figures}/ms_configuraciones.png"),
            ("Cómo viaja la fuerza", f"{figures}/ms_fuerzas.png")], False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    from openfemconex import wm_fem

    if end_plate or results.curve is not None or wm_fem.has_fem(mc):
        blocks += _curve_blocks(results.curve, units, fem_figures.get("curva", ""),
                                figure_base)
    if results.detailing:
        blocks += [("h2", DETAIL_COMBO),
                   ("p", "Separación mínima entre pernos (§J3.4), distancia mínima a los bordes "
                         "de la placa y del ala de la columna (§J3.5, Tabla J3.4) y holgura de "
                         "las filas a las alas de la viga. No dependen de las cargas." if end_plate
                    else "Separación mínima entre pernos (§J3.4) y distancias a los bordes "
                         "(§J3.5, Tabla J3.4) de la placa del alma y de las placas de ala, "
                         "agujeros de acceso (§J1.6) y tamaños de los filetes (§J2.2b, Tabla "
                         "J2.4). No dependen de las cargas.", ""),
                   _checks_block(results.detailing, units),
                   _traces_block(results.detailing, units)]
    blocks += _loads_blocks(data, results, units, mc.panel_zone)
    for r in results.combos:
        c = r.combo
        blocks += [("h2", tr("Combinación {name} ({method})", name=c.name,
                             method=c.method.value)),
                   ("p", f"V = {c.V / 1e3:.0f} kN, M = {c.M / 1e6:.0f} kN·m, "
                         f"P = {c.P / 1e3:.0f} kN.", "")]
        if r.worst:
            blocks.append(("verdict", r.ok, tr(" · rige: {check} (ratio {ratio})",
                                               check=check_title(r.worst),
                                               ratio=f"{r.worst.ratio:.2f}")))
        for side in r.fem:
            blocks += _fem_blocks(side, units, fem_figures, figure_base)
        if not r.fem:
            blocks.append(("p", "Esta combinación no se resolvió con CalculiX: solo tiene "
                                "las verificaciones analíticas.", "note"))
        blocks += [("h3", "Verificaciones analíticas"),
                   _checks_block(r.checks, units),
                   ("h3", "Traza de cálculo"),
                   _traces_block(r.all_checks, units)]
    if seismic:
        blocks += [
            ("h2", "Diseño sísmico (AISC 358-22 y AISC 341-22)"),
            ("p", "Diseño por capacidad para el momento probable en la rótula plástica de la "
                  "viga; no depende de las combinaciones de carga (LRFD).", ""),
            *_push_blocks(results.seismic_push, units),
            _checks_block(results.seismic, units),
            _traces_block(results.seismic, units),
        ]
    rows = [summary_row(r.combo.name, bool(r.fem), r.fem_checks, r.checks)
            for r in results.combos]
    if results.detailing:
        rows.insert(0, summary_row(DETAIL_COMBO, False, [], results.detailing))
    if seismic:
        rows.append(summary_row(SEISMIC_COMBO, False, [], results.seismic))
    blocks += closing_blocks(results.ok, rows, recommendations(results.all_checks()),
                             [*installation_notes(data, mc), *own_sections.notes(data)],
                             "Requisitos de instalación", limitations(data, mc))
    return blocks


def report_html(data: dict[str, Any], results: EndPlateResults, units: UnitSystem,
                info: dict[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: dict | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: dict[str, Any], results: EndPlateResults,
                units: UnitSystem, info: dict[str, Any], figures: str = "",
                picture: bool = False, fem_figures: dict | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    blocks = report_blocks(data, results, units, info, figures, "", picture, fem_figures)
    return write_docx(blocks, path, figure_dir)


# layouts by family, for the type picker and the help
FLUSH_LAYOUTS = tuple(sorted(FLUSH, key=list(EndPlateLayout).index))
EXTENDED_LAYOUTS = tuple(sorted(EXTENDED, key=list(EndPlateLayout).index))
STIFFENED_LAYOUTS = tuple(sorted(STIFFENED_EXTENSION, key=list(EndPlateLayout).index))
