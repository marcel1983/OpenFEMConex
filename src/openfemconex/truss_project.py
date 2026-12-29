# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Bolted support of a truss on an HSS column, saved in a project file.

An entry of ``openfemconex.connections`` with ``type`` ``truss_support`` holds the
column (a rectangular HSS), the plate welded to it (``column_plate``) with its
triangular stiffeners between the bolt rows (``stiffener``, optional), the plate
welded to the truss (``truss_plate``), the bolts that join the two plates (``bolts``)
and the truss members that reach the joint (``members``: top and bottom chord,
diagonal and vertical, each optional, with any section of the AISC catalogue). Every
length, section and weld is editable: the connection is parametric.

The load cases give, for each member, the six end forces in member axes (N tension
positive, Vy, Vz, Mx, My, Mz) and the column axial force and moment at the joint (for
Q_f). The analytic checks are those of OpenConex
(:mod:`openconex.connections.truss.support`); this module maps the project data to that
engine, runs every load combination, gathers the bolt layout checks (§J3.4 to §J3.6)
in a block of their own and writes the report.

Axes of the joint: x out of the column face into the truss, z up, y across the plates.
"""

from __future__ import annotations

import copy
import datetime as dt
import math
from dataclasses import dataclass, field
from typing import Any

from openconex.connections.truss.support import (
    BoltLayout,
    ColumnForces,
    ColumnSide,
    EndForces,
    MemberEnd,
    Panel,
    Plate,
    Stiffener,
    TrussSupport,
    WColumnSide,
    check_truss_support,
    detailing_checks,
    resultant,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import BOLTS, ELECTRODES, STEELS
from openconex.core.model import BoltSpec, IShape, Threads
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind, UnitSystem

from openfemconex import own_sections
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.end_plate_project import _Reader, _text
from openfemconex.i18n import tr
from openfemconex.own_sections import why
from openfemconex.verdict import CheckSet, summary_row

__all__ = ["CASE_KEYS", "COMPONENTS", "METHODS", "ROLES", "TEMPLATE", "TYPE", "Combination",
           "ComboResult", "TrussResults", "build", "case_values", "combinations",
           "member_geometry", "new_connection", "report_blocks", "report_docx", "report_html",
           "run", "summary"]

TYPE = "truss_support"
KIND = "truss_support_hss"
"""Key of the Agregar conexión dialog (and of its icon): HSS column."""
KIND_W = "truss_support_w"
"""The same with a W column (the truss plate bolted to its flange)."""
KINDS = (KIND, KIND_W)
W_TYPES = ("W", "HP", "M", "S")
"""Catalogue types taken as a W column."""

ROLES: dict[str, tuple[str, str]] = {
    "top_chord": ("CS", "Cuerda superior"),
    "bottom_chord": ("CI", "Cuerda inferior"),
    "diagonal": ("D", "Diagonal"),
    "vertical": ("MO", "Montante"),
}
"""Members that can reach the joint: (short name for the load columns, title)."""

COMPONENTS = ("N", "Vy", "Vz", "Mx", "My", "Mz")
"""End forces of a member, in member axes: N along it (tension positive), Vy across the
plates, Vz in the plane of the truss, Mx torsion, My in the plane of the truss, Mz out
of it."""

COLUMN_KEYS = ("Pc", "Mc")
"""Column axial force (tension positive) and moment at the joint, for Q_f (§K1.3)."""

CASE_KEYS = tuple(f"{ROLES[r][0]}_{c}" for r in ROLES for c in COMPONENTS) + COLUMN_KEYS

METHODS = ("LRFD", "ASD")
PROCESSES = ("SMAW", "GMAW")

STIFFENER_DEFAULT: dict[str, Any] = {"thickness": "3/8 in", "plate_leg": "",
                                     "wall_leg": "200 mm", "size": "5/16 in"}
"""Triangular stiffeners of a new connection; ``plate_leg`` empty: from the edge of the
column plate to the HSS wall."""

MEMBER_DEFAULTS: dict[str, dict[str, Any]] = {
    "top_chord": {"section": "2L6X6X3/8", "grade": "ASTM A36", "angle": 0.0, "z": "1050 mm",
                  "x": "", "weld_size": "5/16 in", "weld_length": "1200 mm",
                  "weld_modulus": "", "U": 1.0},
    "bottom_chord": {"section": "2L6X6X3/8", "grade": "ASTM A36", "angle": 0.0,
                     "z": "-1150 mm", "x": "", "weld_size": "5/16 in",
                     "weld_length": "1200 mm", "weld_modulus": "", "U": 1.0},
    "diagonal": {"section": "HSS3X3X3/16", "grade": "ASTM A500 Gr. B (rectangular)",
                 "angle": 53.9, "z": "-1150 mm", "x": "", "weld_size": "1/4 in",
                 "weld_length": "600 mm", "weld_modulus": "", "U": 1.0},
    "vertical": {"section": "2L6X6X3/8", "grade": "ASTM A36", "angle": 90.0, "z": "0 mm",
                 "x": "400 mm", "weld_size": "5/16 in", "weld_length": "600 mm",
                 "weld_modulus": "", "U": 1.0},
}
"""A member switched on in the data pages starts with these values."""

TEMPLATE: dict[str, Any] = {
    "type": TYPE, "name": "Apoyo de armadura",
    "column": "HSS12X12X1/4", "column_grade": "ASTM A500 Gr. B (rectangular)",
    "plate_grade": "ASTM A572 Gr. 50", "electrode": "E70XX", "process": "SMAW",
    "column_plate": {"width": "800 mm", "thickness": "3/4 in", "top": "1138 mm",
                     "bottom": "1138 mm", "corner_weld": ""},
    "truss_plate": {"width": "800 mm", "thickness": "3/4 in", "top": "1197 mm",
                    "bottom": "1267 mm", "c": "110 mm"},
    "bolts": {"bolt_diameter": "1 1/4 in", "bolt_grade": "ASTM F3125 Gr. A325",
              "bolt_threads": "N", "rows": 9, "columns": 2, "pitch": "270 mm",
              "gage": "600 mm", "slip_critical": False},
    "stiffener": dict(STIFFENER_DEFAULT),
    "members": {k: dict(MEMBER_DEFAULTS[k]) for k in ("top_chord", "bottom_chord", "diagonal")},
    "cases": [
        {"name": "D", "type": "D", "CS_N": "60 kN", "CS_Vz": "10 kN", "CI_N": "-100 kN",
         "CI_Vz": "-23 kN", "D_N": "-34 kN", "Pc": "-95 kN"},
        {"name": "L", "type": "L", "CS_N": "40 kN", "CS_Vz": "7 kN", "CI_N": "-65 kN",
         "CI_Vz": "-15 kN", "D_N": "-22 kN", "Pc": "-60 kN"},
        {"name": "W", "type": "W", "CS_N": "-75 kN", "CS_Vz": "13 kN", "CI_N": "145 kN",
         "CI_Vz": "-31 kN", "D_N": "34 kN"},
    ],
    "combinations": {"methods": ["LRFD"]},
    "curve": False, "curve_combination": "",
}
"""A new connection: the roof truss support of the validation case of OpenConex
(HSS12×12×1/4 column, two 3/4 in plates, 18 bolts of 1-1/4 in, stiffeners between the
rows; chords 2L6×6×3/8 and HSS3×3×3/16 diagonal), with illustrative load cases."""


W_TEMPLATE: dict[str, Any] = {
    **copy.deepcopy(TEMPLATE),
    "column": "W14X132", "column_grade": "ASTM A992", "column_near_end": False,
    "truss_plate": {"width": "400 mm", "thickness": "3/4 in", "top": "1197 mm",
                    "bottom": "1267 mm", "c": "110 mm"},
    "bolts": {"bolt_diameter": "1 1/4 in", "bolt_grade": "ASTM F3125 Gr. A325",
              "bolt_threads": "N", "rows": 9, "columns": 2, "pitch": "270 mm",
              "gage": "140 mm", "slip_critical": False},
    "stiffener": None,
}
"""A new connection on a W column: the same truss, its plate bolted to the flange of a
W14X132 (nine rows of two bolts at a 140 mm gage)."""


def new_connection(name: str = "", kind: str = KIND) -> dict[str, Any]:
    data = copy.deepcopy(W_TEMPLATE if kind == KIND_W else TEMPLATE)
    if name:
        data["name"] = name
    return data


def is_w(data: dict[str, Any]) -> bool:
    """Whether the column of an entry is a W (or HP, M, S) shape."""
    try:
        return aisc_shapes().get(data.get("column", "")).type in W_TYPES
    except Exception:
        return False


def kind_of(data: dict[str, Any]) -> str:
    """Key of the Agregar conexión dialog (and of its icon) of an entry."""
    return KIND_W if is_w(data) else KIND


# -- model ------------------------------------------------------------------------------
def _steel(grade: str, what: str):
    if grade not in STEELS:
        raise ValueError(f"acero desconocido para {what}: {grade}")
    return STEELS[grade]


def _section(name: str, what: str):
    try:
        return aisc_shapes().get(name)
    except Exception as exc:
        raise ValueError(f"perfil no válido para {what}: {name}{why(name)}") from exc


def _electrode(data: dict[str, Any]) -> float:
    name = data.get("electrode") or "E70XX"
    if name not in ELECTRODES:
        raise ValueError(f"electrodo desconocido: {name}")
    return ELECTRODES[name].FEXX


def _pretension(bolt: BoltSpec) -> float:
    """T_b of Table J3.1 (group 120 or 150 by the bolt grade)."""
    from openconex.core.bolting import min_pretension
    from openconex.units import from_internal, to_internal

    group = 150 if bolt.material.Fnt > to_internal(100.0, "ksi", Kind.STRESS) else 120
    return min_pretension(from_internal(bolt.diameter, Kind.LENGTH, "in"), group)


def _int(block: dict[str, Any], key: str, label: str) -> int:
    value = block.get(key)
    if value in (None, ""):
        raise ValueError(f"falta {label}")
    n = int(value)
    if n < 1:
        raise ValueError(f"{label} debe ser al menos 1")
    return n


def section_depth(row) -> float:
    """Depth of a section in the plane of the truss [mm]: the leg of an angle or a double
    angle, the height of an HSS, d of the other shapes."""
    p = row.properties
    for key in ("d", "Ht", "OD", "b"):
        if p.get(key):
            return float(p[key])
    raise ValueError(f"el perfil {row.label} no tiene peralte en el catálogo")


def weld_modulus(length: float, depth: float) -> float:
    """Default section modulus of the end welds for M_y [mm²]: two weld lines of half the
    length each, at the depth of the section (a couple)."""
    return length * depth / 2.0


@dataclass(frozen=True)
class MemberGeometry:
    """What the 3D view and the report need of a member, besides the engine data."""

    role: str
    section: str
    angle: float
    z: float
    x: float
    depth: float
    width: float


def member_geometry(data: dict[str, Any], units: UnitSystem) -> list[MemberGeometry]:
    r = _Reader(units)
    out = []
    for role, block in (data.get("members") or {}).items():
        if not block or role not in ROLES:
            continue
        row = _section(block.get("section", ""), ROLES[role][1].lower())
        p = row.properties
        width = float(p.get("B") or p.get("bf") or p.get("b") or p.get("d") or 50.0)
        if row.type == "2L":
            width = 2 * float(p.get("b") or 0.0) + 19.05
        out.append(MemberGeometry(role, row.label, float(block.get("angle") or 0.0),
                                  r.q(block.get("z"), Kind.LENGTH, 0.0),
                                  r.q(block.get("x"), Kind.LENGTH, 0.0),
                                  section_depth(row), width))
    return out


def _member(role: str, block: dict[str, Any], r: _Reader, FEXX: float) -> MemberEnd:
    title = ROLES[role][1].lower()
    row = _section(block.get("section", ""), f"la {title}")
    steel = _steel(block.get("grade") or "ASTM A36", f"la {title}")
    length = r.need(block, "weld_length", f"la longitud de soldadura de la {title}")
    modulus = r.q(block.get("weld_modulus"), Kind.AREA, 0.0) or \
        weld_modulus(length, section_depth(row))
    U = float(block.get("U") or 1.0)
    if not 0.0 < U <= 1.0:
        raise ValueError(f"U de la {title} debe estar entre 0 y 1")
    return MemberEnd(
        name=role, role=role, angle=float(block.get("angle") or 0.0),
        z=r.q(block.get("z"), Kind.LENGTH, 0.0), area=float(row.properties["A"]),
        Fy=steel.Fy, Fu=steel.Fu,
        weld_size=r.need(block, "weld_size", f"el filete de la {title}", Kind.THICKNESS),
        weld_length=length, weld_modulus=modulus, FEXX=FEXX,
        x=r.q(block.get("x"), Kind.LENGTH, 0.0), U=U)


def _plate(block: dict[str, Any], r: _Reader, steel, what: str) -> Plate:
    return Plate(width=r.need(block, "width", f"el ancho de la {what}"),
                 thickness=r.need(block, "thickness", f"el espesor de la {what}",
                                  Kind.THICKNESS),
                 Fy=steel.Fy, Fu=steel.Fu,
                 top=r.need(block, "top", f"la distancia de la {what} sobre los pernos"),
                 bottom=r.need(block, "bottom", f"la distancia de la {what} bajo los pernos"))


def build(data: dict[str, Any], units: UnitSystem) -> TrussSupport:
    """OpenConex model of one ``truss_support`` entry; ``units`` gives the unit of bare
    numbers."""
    r = _Reader(units)
    FEXX = _electrode(data)
    col_row = _section(data.get("column", ""), "la columna")
    if col_row.type in W_TYPES:
        return _build_w(data, r, col_row, FEXX)
    if col_row.type != "HSS" or not col_row.properties.get("Ht"):
        raise ValueError(f"la columna debe ser un HSS rectangular o una W: "
                         f"{data.get('column')}")
    col_steel = _steel(data.get("column_grade") or "ASTM A500 Gr. C (rectangular)",
                       "la columna")
    p = col_row.properties
    B, H = float(p["B"]), float(p["Ht"])
    t = float(p["tdes"])
    plate_steel = _steel(data.get("plate_grade") or "ASTM A572 Gr. 50", "las placas")
    layout = _layout(data, r)
    columns = layout.columns
    cp_block = data.get("column_plate") or {}
    tp_block = data.get("truss_plate") or {}
    cp = _plate(cp_block, r, plate_steel, "placa de columna")
    tp = _plate(tp_block, r, plate_steel, "placa de armadura")
    if cp.width < B:
        raise ValueError("la placa de columna es más angosta que la columna")
    s = data.get("stiffener")
    stiffener = None
    if s:
        ts = r.need(s, "thickness", "el espesor del atiezador", Kind.THICKNESS)
        stiffener = Stiffener(
            thickness=ts,
            plate_leg=r.q(s.get("plate_leg"), Kind.LENGTH, 0.0) or (cp.width - B) / 2,
            wall_leg=r.need(s, "wall_leg", "el lado del atiezador sobre la pared de la HSS"),
            weld_size=r.need(s, "size", "el filete del atiezador", Kind.THICKNESS),
            Fy=plate_steel.Fy, FEXX=FEXX)
        if layout.rows > 1 and ts >= layout.pitch:
            raise ValueError("el atiezador es más grueso que el paso entre filas")
    c_col = layout.gage / 2 - B / 2 if columns > 1 else 0.0
    if columns > 1 and c_col <= 0:
        raise ValueError("los pernos deben quedar fuera de la columna: aumente el gramil")
    col_panel = Panel(c=max(c_col, 1.0), stiffener_spacing=(
        layout.pitch - stiffener.thickness if stiffener else None))
    truss_panel = Panel(c=r.need(tp_block, "c", "la distancia de los pernos a la soldadura "
                                                "de las barras"))
    process = data.get("process") or "SMAW"
    if process not in PROCESSES:
        raise ValueError(f"proceso de soldadura desconocido: {process}")
    column = ColumnSide(B=B, H=H, t=t, Fy=col_steel.Fy, stiffener=stiffener,
                        corner_weld_length=r.q(cp_block.get("corner_weld"), Kind.LENGTH, 0.0)
                        or cp.top + cp.bottom, FEXX=FEXX, process=process)
    return TrussSupport(_members(data, r, FEXX), layout, cp, tp, col_panel, truss_panel,
                        column)


def _layout(data: dict[str, Any], r: _Reader) -> BoltLayout:
    b = data.get("bolts") or {}
    grade = b.get("bolt_grade") or "ASTM F3125 Gr. A325"
    if grade not in BOLTS:
        raise ValueError(f"grado de perno desconocido: {grade}")
    bolt = BoltSpec(diameter=r.need(b, "bolt_diameter", "el diámetro de los pernos"),
                    grade=grade, threads=Threads(b.get("bolt_threads") or "N"))
    slip = bool(b.get("slip_critical"))
    columns = _int(b, "columns", "el número de columnas de pernos")
    return BoltLayout(bolt, rows=_int(b, "rows", "el número de filas de pernos"),
                      columns=columns, pitch=r.need(b, "pitch", "el paso entre filas"),
                      gage=r.need(b, "gage", "el gramil") if columns > 1 else 0.0,
                      slip_critical=slip, pretension=_pretension(bolt) if slip else 0.0)


def _members(data: dict[str, Any], r: _Reader, FEXX: float) -> tuple[MemberEnd, ...]:
    members = tuple(_member(role, block, r, FEXX)
                    for role, block in (data.get("members") or {}).items()
                    if block and role in ROLES)
    if not members:
        raise ValueError("la armadura necesita al menos una barra")
    return members


def w_shape(data: dict[str, Any]) -> IShape:
    """The W column of an entry."""
    row = _section(data.get("column", ""), "la columna")
    grade = data.get("column_grade") or "ASTM A992"
    _steel(grade, "la columna")
    return row.to_ishape(grade)


def _build_w(data: dict[str, Any], r: _Reader, row, FEXX: float) -> TrussSupport:
    """W column: the truss plate is bolted to the flange; no column plate nor
    stiffeners (their blocks are kept in the entry but not used)."""
    shape = w_shape(data)
    layout = _layout(data, r)
    plate_steel = _steel(data.get("plate_grade") or "ASTM A572 Gr. 50", "las placas")
    tp_block = data.get("truss_plate") or {}
    tp = _plate(tp_block, r, plate_steel, "placa de armadura")
    if layout.columns > 1 and layout.gage / 2 <= shape.tw / 2 + layout.bolt.diameter / 2:
        raise ValueError("los pernos deben quedar fuera del alma de la columna: aumente el "
                         "gramil")
    if layout.columns > 1 and layout.gage / 2 >= shape.bf / 2:
        raise ValueError("los pernos deben quedar sobre el ala de la columna: reduzca el "
                         "gramil")
    column = WColumnSide(shape, near_end=bool(data.get("column_near_end")))
    c = layout.gage / 2 - shape.tw / 2 if layout.columns > 1 else shape.bf / 4
    truss_panel = Panel(c=r.need(tp_block, "c", "la distancia de los pernos a la soldadura "
                                                "de las barras"))
    face = column.face(max(tp.top, tp.bottom))
    return TrussSupport(_members(data, r, FEXX), layout, face, tp, Panel(c=c), truss_panel,
                        column)


# -- combinations and checks -------------------------------------------------------------
def _kind(key: str) -> Kind:
    return Kind.MOMENT if key.split("_")[-1].startswith("M") else Kind.FORCE


@dataclass
class Combination:
    name: str
    method: Method = Method.LRFD
    values: dict[str, float] = field(default_factory=dict)
    """Factored forces by ``CASE_KEYS``."""
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""
    seismic: bool = False
    overstrength: bool = False

    def forces(self) -> dict[str, EndForces]:
        out = {}
        for role, (short, _) in ROLES.items():
            v = {c: self.values.get(f"{short}_{c}", 0.0) for c in COMPONENTS}
            if any(v.values()):
                out[role] = EndForces(**v)
        return out

    def column(self) -> ColumnForces:
        return ColumnForces(P=self.values.get("Pc", 0.0), M=self.values.get("Mc", 0.0))

    def any_load(self) -> bool:
        return any(self.values.values())


@dataclass
class ComboResult(CheckSet):
    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results of this combination, when solved (phase 3)."""


@dataclass
class TrussResults:
    combos: list[ComboResult]
    detailing: list[CheckResult] = field(default_factory=list)
    """Bolt spacing and edge distances (§J3.4 to §J3.6), independent of the loads."""
    curve: Any = None
    """The moment-rotation curve (``truss_fem.TrussCurve``), once solved."""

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
                               factors=dict(combo.factors), source=combo.source,
                               seismic=combo.seismic, overstrength=combo.overstrength))
    return out


def check(conn: TrussSupport, c: Combination) -> list[CheckResult]:
    """Limit states of one combination."""
    return check_truss_support(conn, c.forces(), c.column(), c.method, c.name)


def run(data: dict[str, Any], units: UnitSystem) -> TrussResults:
    """Analytic checks of every combination and the bolt layout once."""
    conn = build(data, units)
    out = [ComboResult(c, check(conn, c)) for c in combinations(data, units)]
    layout = [x.model_copy(update={"combo": DETAIL_COMBO}) for x in detailing_checks(conn)]
    return TrussResults(out, layout)


def wants_curve(data: dict[str, Any]) -> bool:
    """Whether "Resolver" adds the moment-rotation curve of the support (optional,
    ``curve``)."""
    return bool(data.get("curve"))


def curve_combination(data: dict[str, Any], units: UnitSystem) -> Combination | None:
    """The combination of the curve: the one named in ``curve_combination`` or, empty,
    the one with the largest moment at the bolts."""
    from openfemconex.truss_fem import governing_combination

    combos = combinations(data, units)
    name = str(data.get("curve_combination") or "").strip()
    if name:
        found = next((c for c in combos if c.name == name), None)
        if found is None:
            raise ValueError(f"la combinación de la curva no existe: {name}")
        return found
    return governing_combination(build(data, units), combos)


def fem_connection(data: dict[str, Any], units: UnitSystem) -> tuple:
    """What ``truss_fem.solve_combination`` takes: the model and the member geometry."""
    return build(data, units), member_geometry(data, units)


def summary(data: dict[str, Any]) -> str:
    """One line for the project tree."""
    members = [tr(ROLES[k][1]).lower() for k, v in (data.get("members") or {}).items()
               if v and k in ROLES]
    b = data.get("bolts") or {}
    n = int(b.get("rows") or 0) * int(b.get("columns") or 0)
    return (tr("{column}, {n} pernos de {d}; ", column=data.get("column", "?"), n=n,
               d=b.get("bolt_diameter", "?")) + ", ".join(members))


# -- report ----------------------------------------------------------------------------
def _data_rows(data: dict[str, Any], conn: TrussSupport) -> list[list[str]]:
    cp, tp = data.get("column_plate") or {}, data.get("truss_plate") or {}
    b, s = data.get("bolts") or {}, data.get("stiffener")
    col = conn.column
    threads = tr("rosca excluida" if b.get("bolt_threads") == "X" else "rosca incluida")
    if conn.is_w:
        sh = col.shape
        rows = [["Columna", tr("{column}, {grade}: ala {bf} × {tf} mm, alma {tw} mm, k = {k} mm",
                               column=data.get("column"), grade=data.get("column_grade"),
                               bf=f"{sh.bf:.0f}", tf=f"{sh.tf:.1f}", tw=f"{sh.tw:.1f}",
                               k=f"{sh.k_des:.1f}")
                 + (tr("; termina en la unión") if col.near_end else "")],
                 ["Placa de columna", "No: la placa de armadura se aperna al ala de la W"]]
    else:
        rows = [["Columna", tr("{column}, {grade} (t de diseño {t} mm)",
                               column=data.get("column"), grade=data.get("column_grade"),
                               t=f"{col.t:.2f}")]]
    rows += [] if conn.is_w else [
        ["Placa de columna", tr("{width} × {t}, {grade}; {top} sobre y {bottom} bajo el centro "
                                "de los pernos; soldada a las esquinas de la HSS con ranura "
                                "acampanada de {length} mm por lado ({process})",
                                width=cp.get("width"), t=cp.get("thickness"),
                                grade=data.get("plate_grade"), top=cp.get("top"),
                                bottom=cp.get("bottom"),
                                length=f"{col.corner_weld_length:.0f}", process=col.process)]]
    rows += [
        ["Placa de armadura", tr("{width} × {t}, {grade}; {top} sobre y {bottom} bajo el "
                                 "centro de los pernos; pernos a {c} de la soldadura de las "
                                 "barras", width=tp.get("width"), t=tp.get("thickness"),
                                 grade=data.get("plate_grade"), top=tp.get("top"),
                                 bottom=tp.get("bottom"), c=tp.get("c"))],
        ["Pernos", tr("{rows} filas × {columns} columnas, paso {pitch}, gramil {gage}; {grade} "
                      "de {d}, {threads}", rows=b.get("rows"), columns=b.get("columns"),
                      pitch=b.get("pitch"), gage=b.get("gage"), grade=b.get("bolt_grade"),
                      d=b.get("bolt_diameter"), threads=threads)
                   + (tr("; de deslizamiento crítico") if b.get("slip_critical") else "")],
    ]
    if conn.is_w:
        pass
    elif s:
        st = conn.column.stiffener
        rows.append(["Atiezadores", tr("triangulares de {t} entre las filas de pernos: {plate} "
                                       "mm sobre la placa y {wall} mm sobre la pared de la "
                                       "HSS; filete {size} a los dos lados",
                                       t=s.get("thickness"), plate=f"{st.plate_leg:.0f}",
                                       wall=f"{st.wall_leg:.0f}", size=s.get("size"))])
    else:
        rows.append(["Atiezadores", "No (la placa trabaja como T de la Parte 9)"])
    for role, block in (data.get("members") or {}).items():
        if not block or role not in ROLES:
            continue
        m = conn.member(role)
        rows.append([ROLES[role][1], tr("{section}, {grade}; {angle}° sobre la horizontal, "
                                        "punto de trabajo a z = {z} mm, x = {x} mm; filete "
                                        "{size}, {length} mm en total; U = {U}",
                                        section=block.get("section"), grade=block.get("grade"),
                                        angle=f"{m.angle:g}", z=f"{m.z:.0f}", x=f"{m.x:.0f}",
                                        size=block.get("weld_size"),
                                        length=f"{m.weld_length:.0f}", U=f"{m.U:g}")])
    rows.append(["Electrodo", f"{data.get('electrode') or 'E70XX'}"])
    return rows


def _loads_blocks(data: dict[str, Any], results: TrussResults, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    values = case_values(data, units)
    keys = [k for k in CASE_KEYS if any(abs(v[k]) > 0 for v in values.values())]
    rows = [[name, str(c.get("type", "")), *[fmt(values[name][k], _kind(k), units)
                                              for k in keys]]
            for c in data.get("cases") or [] for name in [_text(c.get("name"))]]
    combos = [[r.combo.name, r.combo.method.value,
               combination_text(r.combo.factors) if r.combo.factors else "—",
               *[fmt(r.combo.values.get(k, 0.0), _kind(k), units) for k in keys]]
              for r in results.combos]
    heads = [k.replace("_", " ") for k in keys]
    return [
        ("h2", "Cargas"),
        ("p", "Fuerzas del extremo de cada barra en sus ejes: N axial (tracción positiva), "
              "Vy y Mz fuera del plano de la armadura, Vz y My en su plano, Mx torsión. "
              "CS cuerda superior, CI cuerda inferior, D diagonal, MO montante; Pc y Mc "
              "son la axial (tracción positiva) y el momento de la columna en el nudo. "
              "Solo se muestran las fuerzas que no son nulas.", ""),
        ("table", ["Caso", "Tipo", *heads], rows, set()),
        ("table", ["Combinación", "Método", "Factores", *heads], combos, set()),
    ]


def _resultant_text(conn: TrussSupport, c: Combination) -> str:
    R = resultant(conn, c.forces())
    return tr("Resultante en el centro de los pernos: N = {N} kN (tracción positiva), V = "
              "{V} kN, H = {H} kN, M = {M} kN·m, M fuera del plano = {M_out} kN·m, T = {T} "
              "kN·m.", N=f"{R.N / 1e3:.1f}", V=f"{R.V / 1e3:.1f}", H=f"{R.H / 1e3:.1f}",
              M=f"{R.M / 1e6:.1f}", M_out=f"{R.M_out / 1e6:.1f}", T=f"{R.T / 1e6:.1f}")


def _fem_blocks(side, units: UnitSystem, figures: dict | None, figure_base: str,
                analytic: list[CheckResult]) -> list:
    """Results, figures and checks of the CalculiX model of one combination, next to the
    analytic design of the same combination (``analytic``)."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block
    from openfemconex.shear_tab_fem import CONTACT_TENSION

    r, m = side.results, side.model
    F, L = Kind.FORCE, Kind.LENGTH
    by_id = {c.id: c for c in analytic if c.applicable}

    def ratio(*ids: str) -> str:
        found = [by_id[i].ratio for i in ids if i in by_id]
        return f"{max(found):.2f}" if found else "—"

    T = max(r.bolt_tension, default=0.0)
    rows = [["Perno más traccionado (con efecto palanca)", fmt(T, F, units), "—"],
            ["Perno con más cortante", fmt(max(r.bolt_shear, default=0.0), F, units), "—"],
            ["Separación máxima entre las placas", fmt(r.gap, L, units), "—"]]
    wall = [(w, f) for w, f in zip(m.welds, r.weld_forces) if w.kind == "stiffener_wall"]
    if wall:
        w, f = max(wall, key=lambda wf: math.hypot(*wf[1]))
        rows.append(["Atiezador más cargado: fuerza en la soldadura a la pared",
                     fmt(math.hypot(*f), F, units), "—"])
    corner = [math.hypot(*f) for w, f in zip(m.welds, r.weld_forces) if w.kind == "corner"]
    if corner:
        rows.append(["Soldadura de esquina más cargada (placa a la HSS)",
                     fmt(max(corner), F, units), "—"])
    p = r.peeq
    if not len(m.column_plate):  # W column: flanges and web are one body
        rows.append(["Deformación plástica máxima de la columna W (ala y alma, zona de la "
                     "conexión)", f"{100 * p['column']:.2f} %",
                     tr("razón {ratio}", ratio=ratio("truss.column_web_compression",
                                                     "truss.column_web_crippling",
                                                     "truss.column_web_tension"))])
    else:
        rows += [["Deformación plástica máxima de la pared de la HSS (zona de la conexión)",
                  f"{100 * p['column']:.2f} %",
                  tr("razón {ratio}", ratio=ratio("truss.column_wall_plastification"))],
                 ["Deformación plástica máxima de los atiezadores",
                  f"{100 * p['stiffeners']:.2f} %",
                  tr("razón {ratio}", ratio=ratio("truss.stiffener_yielding"))],
                 ["Deformación plástica máxima de la placa de columna",
                  f"{100 * p['column_plate']:.2f} %", "—"]]
    rows += [["Deformación plástica máxima de la placa de armadura",
              f"{100 * p['truss_plate']:.2f} %", "—"],
             ["Incrementos y tiempo de CalculiX", f"{r.increments}, {r.seconds:.0f} s", "—"]]
    state = ([] if r.converged else
             [("p", tr("El análisis no convergió: llegó al {percent} % de la carga. Los "
                       "resultados son los del último incremento resuelto.",
                       percent=f"{100 * r.fraction:.0f}"), "ng")])
    if r.converged and r.contact_tension > CONTACT_TENSION:
        state.append(("p", tr("CalculiX no terminó de soltar el contacto entre las placas, que "
                              "quedó con {t} MPa de tracción: la tracción de los pernos puede "
                              "salir baja. Pruebe con otro tamaño de malla.",
                              t=f"{r.contact_tension:g}"), "ng"))
    vtu = getattr(side, "vtu", None)
    figs = [(c, f"{figure_base}{f}") for c, f in (figures or {}).get(
        vtu.name if vtu is not None else "", []) if f]
    out = [("h3", "Modelo CalculiX"), *state,
           ("table", ["Resultado", "FEM", "Diseño analítico"], rows, {1, 2})]
    if figs:
        out.append(("figs", "Resultados del modelo", figs, False))
    out += [("h3", "Verificaciones con demandas del FEM"), _checks_block(side.checks, units)]
    return out


def report_blocks(data: dict[str, Any], results: TrussResults, units: UnitSystem,
                  info: dict[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: dict | None = None) -> list:
    """Calculation report of one truss support, as the blocks of
    ``openfemconex.report``: data, bolt layout, loads, the checks of each combination
    with their traces, and the common closing."""
    from openfemconex.report import (
        _checks_block,
        _traces_block,
        check_title,
        closing_blocks,
    )
    from openfemconex.truss_advice import installation_notes, limitations, recommendations

    conn = build(data, units)
    name = data.get("name") or tr("Apoyo de armadura")
    fem_figures = fem_figures or {}
    solved = any(r.fem for r in results.combos) or results.curve is not None
    live = [x for x in results.all_checks() if x.applicable]
    worst = max(live, key=lambda x: x.ratio, default=None)
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", tr("{name}: apoyo de armadura {where}", name=name,
                                   where=tr("apernado al ala de una columna W" if conn.is_w
                                            else "en columna HSS con placas pernadas"))),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", tr("AISC 360-22 (Capítulos J y K) y Manual AISC 16.ª ed. "
                                 "(Partes 7, 9 y 13)")),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", "Modelo de elementos finitos con CalculiX y verificaciones analíticas."
         if solved else "Cálculo analítico (sin modelo de elementos finitos: resuelva con "
                        "CalculiX para agregarlo).", "note"),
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
                       [("Cómo viaja la fuerza", f"{figures}/armadura_fuerzas.png")], False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    if results.detailing:
        blocks += [("h2", DETAIL_COMBO),
                   ("p", "Separación mínima y máxima entre pernos (§J3.4, §J3.6) y distancias "
                         "a los bordes de las dos placas (§J3.5, Tabla J3.4). No dependen de "
                         "las cargas: un perno fuera de estos límites es un error de la "
                         "disposición.", ""),
                   _checks_block(results.detailing, units),
                   _traces_block(results.detailing, units)]
    blocks += _loads_blocks(data, results, units)
    for r in results.combos:
        c = r.combo
        blocks += [("h2", tr("Combinación {name} ({method})", name=c.name,
                             method=c.method.value)),
                   ("p", _resultant_text(conn, c), "")]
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
        from openfemconex.truss_fem import curve_blocks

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


def report_html(data: dict[str, Any], results: TrussResults, units: UnitSystem,
                info: dict[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: dict | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: dict[str, Any], results: TrussResults,
                units: UnitSystem, info: dict[str, Any], figures: str = "",
                picture: bool = False, fem_figures: dict | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    blocks = report_blocks(data, results, units, info, figures, "", picture, fem_figures)
    return write_docx(blocks, path, figure_dir)
