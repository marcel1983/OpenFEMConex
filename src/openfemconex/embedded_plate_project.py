# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Steel beam on a plate embedded in a concrete wall or column, saved in a project file.

An entry of ``openfemconex.connections`` with ``type`` ``embedded_plate`` holds a beam with a
shear tab (single plate) welded to a plate cast flush with the concrete and anchored with
welded headed studs:

* ``configuration`` (``conventional`` or ``extended``), ``beam``, ``beam_grade``,
  ``electrode``, ``deformation_considered`` and the blocks ``plate`` (the shear tab),
  ``bolts`` and ``beam_end``: as in :mod:`openfemconex.shear_tab_project`;
* ``embedded``: ``width``, ``height``, ``thickness`` and ``grade`` of the embedded plate,
  ``tab_x`` and ``tab_y`` (centre of the tab from the centre of the plate, right and up),
  ``tolerance_x`` and ``tolerance_y`` (placement, each way; empty: 1 in) and ``projection``
  (strip around the tab that presses on the concrete; empty: 2 t);
* ``studs``: ``diameter`` (a standard one), ``length`` (nominal, before welding), ``cols``,
  ``rows``, ``gage`` (horizontal spacing), ``pitch`` (vertical), ``perimeter`` (without the
  inner studs), ``Fu`` and ``Fy``;
* ``member``: ``kind`` (``wall`` or ``column``), ``thickness`` in the direction of the studs,
  ``width`` and ``offset`` (columns: width of the face and centre of the plate to the right
  of its axis), ``left``, ``right`` (walls), ``top`` and ``bottom`` (from the centre of the
  plate to each edge; empty: far), ``fc``, ``cover``, ``cracked``, ``lightweight``,
  ``supplementary``, ``edge_reinforcement`` (``none``, ``bars`` or ``stirrups``: ψ_c,V of 1.2
  or 1.4) and ``corner_reinforcement``;
* ``bars``: ``use``, and the vertical bars of the wall or column for its own bending
  (``diameter``, ``spacing``, ``axis``, ``fy``, ``axial``, ``share``);
* ``tension_bars`` and ``hairpins``: ``use``, and the anchor reinforcement that replaces the
  breakout in tension (``diameter``, ``legs`` of each stud, ``distance``, ``cover``,
  ``straight``, ``spacing``, ``side_cover``, ``tied``, ``in_core``, ``fy``) and in shear
  toward the edge (``diameter``, ``legs`` in all, ``straight``, ``axis``, ``fy``);
* ``seismic``: ``use``, ``option``, ``Ry``, ``Vmax`` and ``Pmax`` for the seismic design
  categories C to F (:mod:`openfemconex.embedded_plate_seismic`).

The load cases give the reaction ``V`` (down) and the axial force ``P`` (compression
positive) at the bolts of the shear tab. The combinations are LRFD: ACI 318 is a strength
design code. The checks are those of OpenConex (:mod:`openconex.connections.embedded_plate`)
and, for the shear tab, the limits of :mod:`openfemconex.shear_tab_project`.
"""

from __future__ import annotations

import copy
import dataclasses
import datetime as dt
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from openconex.connections.embedded_plate.check import (
    ConcreteMember,
    EmbeddedConnection,
    MemberBars,
    MemberKind,
    SeismicDemand,
    SeismicScope,
    ShearHairpins,
    TensionBars,
    check_embedded_plate,
    embedded_detailing,
    seismic_scope,
)
from openconex.connections.embedded_plate.plate import (
    EmbeddedPlate,
    headed_stud,
    stud_grid,
    stud_shear,
    stud_tension,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Forces, Method
from openconex.core.materials import STEELS
from openconex.kernel.anchors import Edges
from openconex.units import Kind, UnitSystem, to_internal

from openfemconex import embedded_plate_seismic as eps
from openfemconex import own_sections
from openfemconex import shear_tab_project as stp
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.end_plate_project import _Reader, _text
from openfemconex.i18n import tr
from openfemconex.verdict import CheckSet, passes, summary_row

__all__ = ["CASE_KEYS", "CONFIGURATIONS", "KINDS", "METHODS", "TYPE", "Combination",
           "ComboResult", "Embedded", "EmbeddedResults", "build", "case_values",
           "combinations", "fem_combinations",
           "fem_model", "governing", "kind_of", "new_connection", "report_blocks", "report_docx",
           "report_html", "run", "summary"]

TYPE = "embedded_plate"
KINDS = {"embedded_wall": "wall", "embedded_column": "column"}
"""Keys of the Agregar conexión dialog (and of their icons) and kind of member."""
CONFIGURATIONS = {k: stp.CONFIGURATIONS[k] for k in ("conventional", "extended")}
MEMBERS = {"wall": "Muro", "column": "Columna rectangular"}
DIAMETERS = ("3/8 in", "1/2 in", "5/8 in", "3/4 in", "7/8 in", "1 in")
"""Standard headed studs."""
EDGE_REINFORCEMENT = {"none": "Sin refuerzo de borde",
                      "bars": "Barra No. 4 o mayor en el borde (ψ_c,V = 1.2)",
                      "stirrups": "Barra No. 4 o mayor con estribos a 4 in (ψ_c,V = 1.4)"}
EDGE_FACTORS = {"bars": 1.2, "stirrups": 1.4}
CONCRETES = {"1.0": "Normal (λ = 1.0)", "0.85": "Liviano con arena (λ = 0.85)",
             "0.75": "Liviano (λ = 0.75)"}
CASE_KEYS = ("V", "P")
METHODS = ("LRFD",)
INCH = to_internal(1.0, "in", Kind.LENGTH)

BASE: dict[str, Any] = {
    "type": TYPE, "name": "Placa embebida", "configuration": "conventional",
    "beam": "W16X50", "beam_grade": "ASTM A992", "electrode": "E70XX",
    "deformation_considered": True,
    "plate": {"thickness": "3/8 in", "length": "9 in", "grade": "ASTM A572 Gr. 50",
              "a": "3 in", "lev": "1 1/2 in", "leh": "1 1/2 in", "weld": "1/4 in",
              "lines": 1, "gage": ""},
    "bolts": {"diameter": "3/4 in", "grade": "ASTM F3125 Gr. A325", "threads": "N",
              "hole": "SSL", "rows": 3, "spacing": "3 in", "top": "5 in"},
    "beam_end": {"setback": "1/2 in", "cope": None},
    "embedded": {"width": "10 in", "height": "14 in", "thickness": "3/4 in",
                 "grade": "ASTM A572 Gr. 50", "tab_x": "0 in", "tab_y": "0 in",
                 "tolerance_x": "1 in", "tolerance_y": "1 in", "projection": ""},
    "studs": {"diameter": "3/4 in", "length": "6 3/16 in", "cols": 2, "rows": 3,
              "gage": "6 in", "pitch": "4 1/2 in", "perimeter": False, "Fu": "65 ksi",
              "Fy": "51 ksi"},
    "member": {"kind": "wall", "thickness": "10 in", "width": "20 in", "offset": "0 in",
               "left": "", "right": "", "top": "", "bottom": "", "fc": "4 ksi",
               "cover": "3/4 in", "cracked": True, "lightweight": "1.0",
               "supplementary": False, "edge_reinforcement": "none",
               "corner_reinforcement": False},
    "bars": {"use": False, "diameter": "0.625 in", "spacing": "12 in", "axis": "1 1/2 in",
             "fy": "60 ksi", "axial": "0 kip", "share": 1.0},
    "tension_bars": {"use": False, "diameter": "0.5 in", "legs": 2, "distance": "2 in",
                     "cover": "1 1/2 in", "straight": "14 in", "spacing": "4 in",
                     "side_cover": "2 in", "tied": False, "in_core": False, "fy": "60 ksi"},
    "hairpins": {"use": False, "diameter": "0.5 in", "legs": 4, "straight": "14 in",
                 "axis": "2 in", "fy": "60 ksi"},
    "rotation": {"span": "30 ft", "target": "0.03", "drift_check": False, "drift": ""},
    "seismic": {"use": False, "option": "overstrength", "Ry": "1.1", "Vmax": "", "Pmax": ""},
    "cases": [{"name": "D", "type": "D", "V": "6 kip"},
              {"name": "L", "type": "L", "V": "9 kip"}],
    "combinations": {"methods": ["LRFD"]},
}
_COLUMN: dict[str, Any] = {
    "embedded": {"width": "10 in", "height": "16 in"},
    "studs": {"gage": "6 in", "pitch": "6 in"},
    "member": {"kind": "column", "thickness": "20 in", "width": "20 in", "fc": "5 ksi",
               "cover": "1 1/2 in"},
    "bars": {"spacing": "5 in", "axis": "2 1/2 in", "diameter": "1 in"},
    "cases": [{"name": "D", "type": "D", "V": "5 kip"},
              {"name": "L", "type": "L", "V": "8 kip"}],
}
"""What a column changes in a new connection."""


def new_connection(name: str = "", kind: str = "embedded_wall") -> dict[str, Any]:
    data = copy.deepcopy(BASE)
    if KINDS.get(kind) == "column":
        for key, value in copy.deepcopy(_COLUMN).items():
            data[key] = {**data[key], **value} if isinstance(value, dict) else value
    if name:
        data["name"] = name
    return data


def is_column(data: Mapping[str, Any]) -> bool:
    return (data.get("member") or {}).get("kind") == "column"


def kind_of(data: Mapping[str, Any]) -> str:
    """Key of the Agregar conexión dialog (and of its icon) of an entry."""
    return "embedded_column" if is_column(data) else "embedded_wall"


def used(data: Mapping[str, Any], block: str) -> bool:
    """Whether an optional block (``bars``, ``tension_bars``, ``hairpins``) is on."""
    return bool((data.get(block) or {}).get("use"))


# -- model ------------------------------------------------------------------------------
@dataclass(frozen=True)
class Embedded:
    """The OpenConex model and the shear tab with its beam end."""

    conn: EmbeddedConnection
    tab: stp.ShearTab


def _positive(value: float, label: str) -> float:
    if value <= 0:
        raise ValueError(f"{label} debe ser mayor que cero")
    return value


def _count(block: Mapping[str, Any], key: str, label: str, least: int = 1) -> int:
    try:
        n = int(block.get(key) or 0)
    except (TypeError, ValueError):
        raise ValueError(f"{label} no válido: {block.get(key)!r}") from None
    if n < least:
        raise ValueError(f"{label} debe ser al menos {least}")
    return n


def _fraction(block: Mapping[str, Any], key: str, label: str, default: float) -> float:
    text = _text(block.get(key)).replace(",", ".")
    try:
        value = float(text) if text else default
    except ValueError:
        raise ValueError(f"{label} no válido: {text!r}") from None
    if not 0 < value <= 1:
        raise ValueError(f"{label} debe estar entre 0 y 1")
    return value


def _tab(data: Mapping[str, Any], units: UnitSystem, plate: EmbeddedPlate) -> stp.ShearTab:
    """The shear tab; the column shape of its reader only fills the place of the support."""
    configuration = data.get("configuration") or "conventional"
    if configuration not in CONFIGURATIONS:
        raise ValueError(f"configuración desconocida: {configuration}")
    keys = ("beam", "beam_grade", "electrode", "deformation_considered", "plate", "bolts",
            "beam_end", "rotation")
    st = stp.build({**{k: data[k] for k in keys if k in data}, "configuration": configuration,
                    "support": "W14X90", "support_grade": "ASTM A992",
                    "support_kind": "column_flange"}, units)
    element = dataclasses.replace(st.conn.element, support_t=plate.thickness,
                                  support_Fu=plate.Fu)
    return dataclasses.replace(st, conn=dataclasses.replace(st.conn, element=element,
                                                            support=None))


def _plate(data: Mapping[str, Any], r: _Reader) -> EmbeddedPlate:
    e, s = data.get("embedded") or {}, data.get("studs") or {}
    grade = e.get("grade") or "ASTM A572 Gr. 50"
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    width, height, thickness = (
        _positive(r.need(e, key, f"{label} de la placa embebida", kind),
                  f"{label} de la placa embebida")
        for key, label, kind in (("width", "el ancho", Kind.LENGTH),
                                 ("height", "el alto", Kind.LENGTH),
                                 ("thickness", "el espesor", Kind.THICKNESS)))
    cols = _count(s, "cols", "el número de columnas de pernos de cabeza")
    rows = _count(s, "rows", "el número de filas de pernos de cabeza")

    def pitch(key: str, label: str, n: int) -> float:
        return _positive(r.need(s, key, label), label) if n > 1 else 0.0

    diameter = r.need(s, "diameter", "el diámetro de los pernos de cabeza")
    stud = headed_stud(
        diameter, _positive(r.need(s, "length", "el largo de los pernos de cabeza"),
                            "el largo de los pernos de cabeza"),
        Fu=_positive(r.q(s.get("Fu"), Kind.STRESS, to_internal(65, "ksi", Kind.STRESS)), "F_u"),
        Fy=_positive(r.q(s.get("Fy"), Kind.STRESS, to_internal(51, "ksi", Kind.STRESS)), "F_y"))
    if stud.length <= stud.head_thickness + 2 * diameter:
        raise ValueError("los pernos de cabeza son demasiado cortos")
    steel = STEELS[grade]
    return EmbeddedPlate(
        width, height, thickness, steel.Fy, steel.Fu, stud,
        stud_grid(cols, rows, pitch("gage", "la separación horizontal de los pernos de cabeza",
                                    cols),
                  pitch("pitch", "la separación vertical de los pernos de cabeza", rows),
                  bool(s.get("perimeter"))))


def _member(data: Mapping[str, Any], r: _Reader) -> ConcreteMember:
    m = data.get("member") or {}
    try:
        kind = MemberKind(m.get("kind") or "wall")
    except ValueError:
        raise ValueError(f"elemento de concreto desconocido: {m.get('kind')}") from None

    def edge(key: str) -> float | None:
        if not _text(m.get(key)):
            return None
        return _positive(r.q(m.get(key)), "la distancia de la placa a un borde")

    left, right = edge("left"), edge("right")
    if kind is MemberKind.COLUMN:
        half = _positive(r.need(m, "width", "el ancho de la columna"),
                         "el ancho de la columna") / 2
        offset = r.q(m.get("offset"), Kind.LENGTH, 0.0)
        if abs(offset) >= half:
            raise ValueError("el centro de la placa embebida queda fuera de la columna")
        left, right = half + offset, half - offset
    reinforcement = str(m.get("edge_reinforcement") or "none")
    if reinforcement not in EDGE_REINFORCEMENT:
        raise ValueError(f"refuerzo de borde desconocido: {reinforcement}")
    bars = None
    if used(data, "bars"):
        b = data["bars"]
        bars = MemberBars(
            **{key: _positive(r.need(b, key, label, knd), label) for key, label, knd in (
                ("diameter", "el diámetro de las barras verticales", Kind.LENGTH),
                ("spacing", "la separación de las barras verticales", Kind.LENGTH),
                ("axis", "la distancia de la cara al eje de las barras", Kind.LENGTH),
                ("fy", "f_y de las barras verticales", Kind.STRESS))},
            axial=r.q(b.get("axial"), Kind.FORCE, 0.0),
            share=_fraction(b, "share", "la parte del momento α", 1.0))
    thickness = _positive(r.need(m, "thickness", "el espesor del concreto"),
                          "el espesor del concreto")
    if bars is not None and bars.axis >= thickness / 2:
        raise ValueError("el eje de las barras verticales debe quedar entre la cara y el centro "
                         "del concreto")
    return ConcreteMember(
        kind, _positive(r.need(m, "fc", "f'c", Kind.STRESS), "f'c"), thickness,
        Edges(left, right, edge("bottom"), edge("top")),
        cover=r.q(m.get("cover"), Kind.LENGTH, 1.5 * INCH),
        cracked=bool(m.get("cracked", True)),
        lightweight=_fraction(m, "lightweight", "λ", 1.0),
        supplementary=bool(m.get("supplementary")),
        edge_factor=EDGE_FACTORS.get(reinforcement),
        corner_reinforcement=bool(m.get("corner_reinforcement")), bars=bars)


def _tension_bars(data: Mapping[str, Any], r: _Reader) -> TensionBars | None:
    if not used(data, "tension_bars"):
        return None
    b, who = data["tension_bars"], "del refuerzo de anclaje a tracción"
    need = {key: _positive(r.need(b, key, f"{label} {who}", kind), f"{label} {who}")
            for key, label, kind in (("diameter", "el diámetro", Kind.LENGTH),
                                     ("distance", "la distancia al perno", Kind.LENGTH),
                                     ("cover", "el recubrimiento", Kind.LENGTH),
                                     ("straight", "el largo recto", Kind.LENGTH),
                                     ("fy", "f_y", Kind.STRESS))}
    return TensionBars(**need, legs=_count(b, "legs", f"el número de ramas {who}"),
                       spacing=r.q(b.get("spacing"), Kind.LENGTH, 0.0),
                       side_cover=r.q(b.get("side_cover"), Kind.LENGTH, 0.0),
                       tied=bool(b.get("tied")), in_core=bool(b.get("in_core")))


def _hairpins(data: Mapping[str, Any], r: _Reader) -> ShearHairpins | None:
    if not used(data, "hairpins"):
        return None
    b, who = data["hairpins"], "de las horquillas"
    need = {key: _positive(r.need(b, key, f"{label} {who}", kind), f"{label} {who}")
            for key, label, kind in (("diameter", "el diámetro", Kind.LENGTH),
                                     ("straight", "el largo recto", Kind.LENGTH),
                                     ("axis", "la distancia al eje", Kind.LENGTH),
                                     ("fy", "f_y", Kind.STRESS))}
    return ShearHairpins(**need, legs=_count(b, "legs", f"el número de ramas {who}"))


_SPANISH = (
    ("at least two studs", "la placa embebida necesita al menos dos pernos de cabeza"),
    ("outside the embedded plate",
     "hay pernos de cabeza o parte de la placa simple fuera de la placa embebida"),
    ("no standard headed stud", "no hay un perno de cabeza estándar de ese diámetro"),
    ("outside the concrete", "hay pernos de cabeza fuera del concreto: aleje la placa del borde "
                             "(cuenta la tolerancia de colocación)"),
    ("cannot be negative", "la tolerancia de colocación no puede ser negativa"),
    ("cannot balance", "los pernos de cabeza y el concreto no pueden equilibrar las fuerzas de "
                       "la placa"),
)


def _spanish(exc: ValueError) -> ValueError:
    message = str(exc)
    return ValueError(next((text for key, text in _SPANISH if key in message), message))


def build(data: Mapping[str, Any], units: UnitSystem) -> Embedded:
    """The OpenConex model of a project entry."""
    r = _Reader(units)
    e = data.get("embedded") or {}
    L = Kind.LENGTH
    try:
        plate, member = _plate(data, r), _member(data, r)
        st = _tab(data, units, plate)
        conn = EmbeddedConnection(
            plate, member, st.conn, r.q(e.get("tab_x"), L, 0.0), r.q(e.get("tab_y"), L, 0.0),
            r.q(e.get("tolerance_x"), L, INCH), r.q(e.get("tolerance_y"), L, INCH),
            _tension_bars(data, r), _hairpins(data, r),
            _positive(r.q(e.get("projection"), L), "la franja que apoya en el concreto")
            if _text(e.get("projection")) else None)
        _fits(conn)
    except ValueError as exc:
        raise _spanish(exc) from exc
    return Embedded(conn, st)


def _fits(conn: EmbeddedConnection) -> None:
    """The plate as it is meant to be placed: on the concrete, with the tab on it."""
    p, a, e = conn.plate, conn.attachment, conn.member.edges
    if abs(a.x) + a.width / 2 > p.width / 2 or abs(a.y) + a.height / 2 > p.height / 2:
        raise ValueError("la placa simple se sale de la placa embebida")
    if any(v is not None and v < half - 1e-6 for v, half in (
            (e.left, p.width / 2), (e.right, p.width / 2), (e.bottom, p.height / 2),
            (e.top, p.height / 2))):
        raise ValueError("la placa embebida se sale del concreto")
    if p.hef + p.stud.head_thickness >= conn.member.thickness:
        raise ValueError("los pernos de cabeza atraviesan el concreto")


# -- combinations and checks -------------------------------------------------------------
@dataclass
class Combination:
    name: str
    method: Method = Method.LRFD
    V: float = 0.0
    P: float = 0.0
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""
    demand: SeismicDemand | None = None
    """Earthquake of the combination, with the seismic design of the anchors."""
    base: str = ""
    """Combination it comes from, when its forces are those that the attachment delivers."""

    @property
    def forces(self) -> Forces:
        return Forces(V2=self.V, P=self.P)

    @property
    def yielding(self) -> bool:
        """Forces with which the shear tab yields."""
        return self.demand is not None and self.demand.yielding_tab


@dataclass
class ComboResult(CheckSet):
    """One combination: the verdict rule of :mod:`openfemconex.verdict`."""

    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results (:class:`.shear_tab_fem.FemSide`), once solved."""


@dataclass
class EmbeddedResults:
    combos: list[ComboResult]
    detailing: list[CheckResult] = field(default_factory=list)
    """Limits of the shear tab, bolt layout, and spacing and cover of the studs."""
    blocked: str = ""
    """OpenConex refused the bolt layout (the strength checks did not run): its message."""
    rotation: stp.Rotation | None = None
    curve: Any = None
    """The moment-rotation curve (:class:`.shear_tab_fem.ShearTabCurve`) once solved."""

    @property
    def ok(self) -> bool:
        return (not self.blocked and all(r.ok for r in self.combos)
                and passes(self.detailing + self.curve_checks()))

    def curve_checks(self) -> list[CheckResult]:
        """Rotation capacity and stiffness, from the moment-rotation curve."""
        if self.curve is None:
            return []
        from openfemconex.shear_tab_fem import curve_checks

        return curve_checks(self.curve)

    def all_checks(self) -> list[CheckResult]:
        return ([c for r in self.combos for c in r.all_checks] + self.detailing
                + self.curve_checks())


def governing(checks: list[CheckResult]) -> CheckResult | None:
    """The check that governs: a strength, unless a dimension does not pass (the dimensional
    limits sit at their value by design)."""
    live = [c for c in checks if c.applicable]
    strength = [c for c in live if c.kind not in (Kind.LENGTH, Kind.THICKNESS)
                and c.combo != DETAIL_COMBO]
    return max((c for c in live if c.status.value == "ng"), key=lambda c: c.ratio,
               default=max(strength or live, key=lambda c: c.ratio, default=None))


def case_values(data: Mapping[str, Any], units: UnitSystem) -> dict[str, dict[str, float]]:
    """Forces of each load case, in N."""
    r = _Reader(units)
    return {_text(c.get("name")): {k: r.q(c.get(k), Kind.FORCE, 0.0) for k in CASE_KEYS}
            for c in data.get("cases") or []}


def combinations(data: Mapping[str, Any], units: UnitSystem) -> list[Combination]:
    """Factored forces of every combination of the load cases. With seismic design, those
    with the earthquake carry its part and, when the option asks for it, one more is added
    with the forces that the attachment can deliver."""
    from openfemconex.load_cases import factored, load_combinations

    values = case_values(data, units)
    combos = load_combinations(data.get("cases") or [], data.get("combinations"), METHODS)
    option = eps.option(data)
    out = []
    for combo in combos:
        f = factored(combo, values)
        out.append(Combination(combo.name, combo.method, f.get("V", 0.0), f.get("P", 0.0),
                               dict(combo.factors), combo.source))
    if not option:
        return out
    strong = {c.name for c in combos if c.overstrength}
    if not any(c.seismic for c in combos) or (option in ("overstrength", "ductile")
                                              and not strong):
        raise ValueError("el diseño sísmico necesita combinaciones con sismo: agregue un caso de "
                         "tipo E y, con Ω0, las combinaciones con sobrerresistencia en Cargas")
    seismic = {c.name for c in combos if c.seismic}
    return _seismic(data, units, option, out, values, seismic, strong)


def _seismic(data: Mapping[str, Any], units: UnitSystem, option: str,
             combos: list[Combination], values: Mapping[str, Mapping[str, float]],
             seismic: set[str], strong: set[str]) -> list[Combination]:
    from openfemconex.load_cases import options

    opts = options(data.get("combinations"))
    kinds = {_text(c.get("name")): str(c.get("type") or "D") for c in data.get("cases") or []}
    quakes = {name for name, kind in kinds.items() if kind == "E"}
    r, block = _Reader(units), data.get("seismic") or {}
    conn = build(data, units).conn if option in eps.SUFFIXES else None
    Ry = _factor(block, "Ry", "R_y", 1.1) if option == "yield" else 1.0
    Vmax = Pmax = 0.0
    if option == "maximum":
        Vmax = _positive(r.need(block, "Vmax", "la reacción máxima que entrega la viga",
                                Kind.FORCE), "la reacción máxima que entrega la viga")
        Pmax = abs(r.q(block.get("Pmax"), Kind.FORCE, 0.0))
    out = []
    for c in combos:
        if c.name not in seismic:
            out.append(c)
            continue
        if c.name in strong and option in eps.SUFFIXES:
            continue  # the forces that the attachment delivers replace those with Ω0
        level = eps.strength_level(c.factors, quakes, opts.rho)
        part = {n: q for n, q in level.items() if n in quakes}
        if opts.SDS is not None:  # the vertical effect, 0.2 S_DS D
            part.update({n: math.copysign(0.2 * opts.SDS, q - 1.0) for n, q in level.items()
                         if kinds.get(n) == "D"})
        strength, quake = (Forces(**{key: sum(q * values[n][k] for n, q in f.items())
                                     for key, k in (("V2", "V"), ("P", "P"))})
                           for f in (level, part))
        demand = SeismicDemand(strength, quake, option == "ductile")
        out.append(dataclasses.replace(c, demand=demand))
        if conn is not None:
            grown = eps.grown(conn, option, strength, Ry, Vmax, Pmax)
            out.append(dataclasses.replace(
                c, name=f"{c.name} {eps.SUFFIXES[option]}", V=grown.V2, P=grown.P, base=c.name,
                demand=dataclasses.replace(demand, yielding_tab=option == "yield")))
    return out


def _factor(block: Mapping[str, Any], key: str, label: str, default: float) -> float:
    text = _text(block.get(key)).replace(",", ".")
    try:
        value = float(text) if text else default
    except ValueError:
        raise ValueError(f"{label} no válido: {text!r}") from None
    if value < 1:
        raise ValueError(f"{label} debe ser al menos 1")
    return value


def scope(model: Embedded, c: Combination) -> SeismicScope | None:
    """Part of the earthquake in the studs, for the combinations that have it."""
    if c.demand is None:
        return None
    try:
        return seismic_scope(model.conn, c.demand)
    except ValueError as exc:
        raise _spanish(exc) from exc


def layout(model: Embedded) -> list[CheckResult]:
    """Checks that do not depend on the loads."""
    found = [*embedded_detailing(model.conn), *stp.geometry_checks(model.tab),
             *stp.bolt_detailing(model.tab)]
    return [r.model_copy(update={"combo": DETAIL_COMBO}) for r in found]


def check(model: Embedded, c: Combination) -> list[CheckResult]:
    """Limit states of one combination, without the checks of :func:`layout`."""
    try:
        found = check_embedded_plate(model.conn, c.forces, c.method, c.name, c.demand)
    except ValueError as exc:
        raise _spanish(exc) from exc
    fixed = {r.id for r in embedded_detailing(model.conn)}
    return stp.apply_table_10_9(model.tab, [r for r in found if r.id not in fixed], c.method)


def run(data: Mapping[str, Any], units: UnitSystem) -> EmbeddedResults:
    """Analytic checks of every combination and the layout once."""
    model = build(data, units)
    out, blocked = [], ""
    for c in combinations(data, units):
        checks: list[CheckResult] = []
        if not blocked:
            try:
                checks = check(model, c)
            except ValueError as exc:
                # a bolt too close to another one or to an edge: the layout block shows it
                if not str(exc).startswith("Geometría de pernos"):
                    raise
                blocked = str(exc)
        out.append(ComboResult(c, checks))
    V = max((abs(r.combo.V) for r in out if not r.combo.base), default=0.0)
    return EmbeddedResults(out, layout(model), blocked, stp.rotation_demand(model.tab, V))


# -- CalculiX -----------------------------------------------------------------------------
def fem_combinations(combos: list[Combination]) -> list[Combination]:
    """Combinations that the CalculiX model solves: an upward reaction stays analytic, and
    the forces with which the shear tab yields are applied to the studs of the combination
    they come from (:func:`anchor_demands`)."""
    return [c for c in combos if not c.yielding and (c.V > 0 or (c.V == 0 and c.P))]


def anchor_demands(conn: EmbeddedConnection,
                   combos: list[Combination]) -> dict[str, eps.AnchorDemand]:
    """What §17.10 changes in the forces of the studs, by solved combination."""
    grown = {c.base: c for c in combos if c.yielding}
    out = {}
    for c in combos:
        if c.demand is not None and not c.yielding:
            design = grown.get(c.name, c)
            out[c.name] = eps.anchor_demand(conn, c.demand, c.forces, design.forces)
    return out


def fem_model(model: Embedded, combos: list[Combination]) -> stp.ShearTab:
    """The shear tab on its embedded plate for :mod:`.shear_tab_fem`, with the plate at the
    corner of its tolerance that demands the most from the studs and the concrete."""
    from openfemconex.embedded_plate_fem import moved

    conn = model.conn
    combos = [c for c in combos if c.V > 0 or (c.V == 0 and c.P)]

    def demand(corner: EmbeddedConnection) -> float:
        return max((r.ratio for c in combos
                    for r in check_embedded_plate(corner, c.forces, c.method, c.name, c.demand)
                    if r.applicable and r.kind not in (Kind.LENGTH, Kind.THICKNESS)
                    and r.id.startswith(("anchor.", "embedded_plate."))), default=0.0)

    corners = [moved(conn, sx * conn.tolerance_x, sy * conn.tolerance_y)
               for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1))]
    return dataclasses.replace(model.tab, anchorage=max(corners, key=demand),
                               anchor_demands=anchor_demands(conn, combos))


def design_forces(model: Embedded, c: Combination) -> tuple[Forces, Forces]:
    """Forces for the tension and for the shear of the studs: those of the combination or, by
    §17.10, those with the earthquake at strength level."""
    s = scope(model, c)
    if s is None or c.demand is None:
        return c.forces, c.forces
    strength = c.demand.strength
    return (c.forces if s.tension and not c.demand.ductile else strength,
            c.forces if s.shear else strength)


def stud_forces(model: Embedded, c: Combination) -> tuple[list[tuple[float, float]], float]:
    """(tension, shear) of each stud with the plate in its place, and the compression on the
    concrete. Tension at the top and on the side of the tab for a pull off its centre."""
    conn = model.conn
    pull, push = design_forces(model, c)
    a, N = conn.attachment, -pull.P
    d = stud_tension(conn.plate, a, conn.member.fc, N, pull.V2 * conn.lever + N * a.y, N * a.x,
                     conn.projection)
    shear = stud_shear(conn.plate.studs, push.V2, a.x)
    return [(t, math.hypot(*v)) for t, v in zip(d.tension, shear, strict=True)], d.compression


def summary(data: Mapping[str, Any]) -> str:
    """One line for the project tree."""
    s, e = data.get("studs") or {}, data.get("embedded") or {}
    try:
        grid = stud_grid(int(s.get("cols") or 0), int(s.get("rows") or 0), 1.0, 1.0,
                         bool(s.get("perimeter")))
    except (TypeError, ValueError):
        grid = ()
    text = ("{beam} a columna: placa {w} × {h} con {n} pernos de {d}" if is_column(data) else
            "{beam} a muro: placa {w} × {h} con {n} pernos de {d}")
    return tr(text, beam=_text(data.get("beam")) or "?", w=e.get("width", "?"),
              h=e.get("height", "?"), n=len(grid), d=s.get("diameter", "?"))


# -- report ----------------------------------------------------------------------------
def _yes(value: Any) -> str:
    return tr("sí") if value else tr("no")


def _reinforcement_rows(data: Mapping[str, Any]) -> list[list[str]]:
    rows = []
    if used(data, "tension_bars"):
        b = data["tension_bars"]
        rows.append(["Refuerzo de anclaje a tracción", tr(
            "{n} ramas de {d} por perno, a {g} del perno, f_y = {fy}; largo recto de {l} más "
            "allá de la superficie de rotura", n=b.get("legs"), d=b.get("diameter"),
            g=b.get("distance"), fy=b.get("fy"), l=b.get("straight"))])
    if used(data, "hairpins"):
        b = data["hairpins"]
        rows.append(["Horquillas a corte", tr(
            "{n} ramas de {d}, f_y = {fy}; largo recto de {l} más allá de la superficie de "
            "rotura", n=b.get("legs"), d=b.get("diameter"), fy=b.get("fy"),
            l=b.get("straight"))])
    if used(data, "bars"):
        b = data["bars"]
        rows.append(["Barras verticales", tr(
            "{d} cada {s} en cada cara, eje a {a} de la cara, f_y = {fy}; P_u = {p}, α = "
            "{share}", d=b.get("diameter"), s=b.get("spacing"), a=b.get("axis"),
            fy=b.get("fy"), p=b.get("axial") or "0", share=b.get("share"))])
    return rows


def _data_rows(data: Mapping[str, Any], model: Embedded, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    L = Kind.LENGTH
    conn, p = model.conn, model.conn.plate
    e, s, m = data["embedded"], data["studs"], data["member"]
    edges = conn.member.edges
    sides = "; ".join(f"{tr(name)} {fmt(v, L, units)}" for name, v in (
        ("izquierdo", edges.left), ("derecho", edges.right), ("superior", edges.top),
        ("inferior", edges.bottom)) if v is not None)
    tab = [row for row in stp._data_rows(dict(data), model.tab) if row[0] != "Apoyo"]
    size = (tr("columna de {b} × {h}", b=m.get("width"), h=m.get("thickness"))
            if is_column(data) else tr("muro de {h}", h=m.get("thickness")))
    return [
        *tab,
        ["Placa embebida", tr(
            "{t} × {w} × {h}, {grade}; placa simple a {x} a la derecha y {y} arriba de su "
            "centro; tolerancia de colocación ±{tx} y ±{ty}", t=e.get("thickness"),
            w=e.get("width"), h=e.get("height"), grade=e.get("grade"),
            x=fmt(conn.tab_x, L, units), y=fmt(conn.tab_y, L, units),
            tx=fmt(conn.tolerance_x, L, units), ty=fmt(conn.tolerance_y, L, units))],
        ["Pernos de cabeza", tr(
            "{n} de {d} × {l} (AWS D1.1, tipo B), F_u = {Fu}, F_y = {Fy}; {cols} columnas a "
            "{g} y {rows} filas a {s}; h_ef = {hef}", n=len(p.studs), d=s.get("diameter"),
            l=s.get("length"), Fu=s.get("Fu"), Fy=s.get("Fy"), cols=s.get("cols"),
            g=s.get("gage") or "—", rows=s.get("rows"), s=s.get("pitch") or "—",
            hef=fmt(p.hef, L, units))],
        ["Concreto", tr(
            "{size}, f'c = {fc}, recubrimiento {c}; fisurado: {cracked}; refuerzo "
            "suplementario: {sup}", size=size, fc=m.get("fc"), c=m.get("cover"),
            cracked=_yes(m.get("cracked", True)), sup=_yes(m.get("supplementary")))
         + ("; " + tr("λ = {v}", v=m.get("lightweight")) if conn.member.lightweight < 1
            else "")],
        ["Bordes del concreto", (tr("desde el centro de la placa: {sides}", sides=sides) + "; "
                                 if sides else tr("lejos; "))
         + tr(EDGE_REINFORCEMENT[str(m.get("edge_reinforcement") or "none")])],
        *_reinforcement_rows(data)]


def _loads_blocks(data: Mapping[str, Any], results: EmbeddedResults, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    F = Kind.FORCE
    values = case_values(data, units)
    rows = [[name, str(c.get("type", "")), *[fmt(values[name][k], F, units) for k in CASE_KEYS]]
            for c in data.get("cases") or [] for name in [_text(c.get("name"))]]
    combos = [[r.combo.name, r.combo.method.value,
               combination_text(r.combo.factors) if r.combo.factors else "—",
               fmt(r.combo.V, F, units), fmt(r.combo.P, F, units)] for r in results.combos]
    return [("h2", "Cargas"),
            ("p", "Fuerzas de la viga en los pernos de la placa simple: V reacción vertical "
                  "(positiva hacia abajo) y P axial (positiva en compresión). ACI 318 se usa con "
                  "combinaciones LRFD.", ""),
            ("table", ["Caso", "Tipo", *CASE_KEYS], rows, set()),
            ("table", ["Combinación", "Método", "Factores", *CASE_KEYS], combos, set())]


def seismic_blocks(data: Mapping[str, Any], model: Embedded, results: EmbeddedResults,
                   units: UnitSystem) -> list:
    """Option of §17.10 and part of the earthquake in each combination."""
    from openconex.report.builder import fmt

    option = eps.option(data)
    if not option:
        return []
    text = {"overstrength": "Los pernos y el concreto se diseñan para las combinaciones con Ω0.",
            "ductile": "Los pernos deben fluir a tracción antes de que rompa el concreto: su "
                       "tracción es la del sismo a nivel de resistencia, y su corte, el de las "
                       "combinaciones con Ω0.",
            "yield": "Los pernos y el concreto se diseñan para las fuerzas con que fluye la placa "
                     "simple, con 1.1 R_y F_y. La placa simple se verifica con el sismo a nivel de "
                     "resistencia.",
            "maximum": "Los pernos y el concreto se diseñan para la reacción máxima que entrega la "
                       "viga, dada por el ingeniero."}[option]
    rows = []
    for r in results.combos:
        s = scope(model, r.combo)
        if s is None:
            continue
        pull, push = design_forces(model, r.combo)
        rows.append([r.combo.name, f"{100 * s.tension_share:.0f} %", _yes(s.tension),
                     f"{100 * s.shear_share:.0f} %", _yes(s.shear),
                     fmt(pull.V2, Kind.FORCE, units), fmt(push.V2, Kind.FORCE, units)])
    return [("h2", "Diseño sísmico de los anclajes"),
            ("p", tr("ACI 318-19 §17.10, categorías de diseño sísmico C a F. Opción: {option}.",
                     option=tr(eps.OPTIONS[option])), ""),
            ("p", text, ""),
            ("table", ["Combinación", "Sismo en la tracción", "Más del 20 %",
                       "Sismo en el corte", "Más del 20 %", "V para la tracción",
                       "V para el corte"], rows, {1, 3, 5, 6}),
            ("p", "Donde el sismo da más del 20 % de la tracción, la resistencia del concreto a "
                  "tracción se multiplica por 0.75 (§17.10.5.4). Donde no pasa del 20 %, valen las "
                  "fuerzas con el sismo a nivel de resistencia y no hay reducción.", "note")]


def force_blocks(model: Embedded, c: Combination, units: UnitSystem) -> list:
    """Forces of the studs with the plate in its place."""
    from openconex.report.builder import fmt

    F, L = Kind.FORCE, Kind.LENGTH
    forces, C = stud_forces(model, c)
    pull, _ = design_forces(model, c)
    rows = [[str(i), fmt(x, L, units), fmt(y, L, units), fmt(t, F, units), fmt(v, F, units)]
            for i, ((x, y), (t, v)) in enumerate(zip(model.conn.plate.studs, forces,
                                                     strict=True), 1)]
    return [("p", tr("Momento en la cara del concreto: M = V·a = {M}, con a = {a}. Placa en su "
                     "lugar; las verificaciones usan la peor posición dentro de la tolerancia. "
                     "Compresión en el concreto: {C}.",
                     M=fmt(pull.V2 * model.conn.lever, Kind.MOMENT, units),
                     a=fmt(model.conn.lever, L, units), C=fmt(C, F, units)), ""),
            ("table", ["Perno de cabeza", "x", "y", "Tracción", "Corte"], rows, {1, 2, 3, 4})]


def anchor_blocks(side, units: UnitSystem) -> list:
    """Forces of the studs and of the concrete in the CalculiX model."""
    from openconex.report.builder import fmt

    a, mesh = side.results.anchorage, side.model.anchorage
    if a is None or mesh is None:
        return []
    F, L = Kind.FORCE, Kind.LENGTH
    rows = [[str(k), fmt(x, L, units), fmt(y, L, units), fmt(max(t, 0.0), F, units),
             fmt(math.hypot(*v), F, units)]
            for k, ((x, y), t, v) in enumerate(zip(mesh.conn.plate.studs, a.tension, a.shear,
                                                   strict=True), start=1)]
    return [("h3", "Pernos de cabeza en el modelo CalculiX"),
            ("table", ["Perno", "x", "y", "Tracción", "Corte"], rows, {1, 2, 3, 4}),
            ("p", tr("Placa en la esquina más exigente de la tolerancia: placa simple a {x} a la "
                     "derecha y {y} arriba de su centro. Compresión en el concreto: {C}. El "
                     "modelo cuenta el espesor de la placa en el momento de los pernos.",
                     x=fmt(mesh.conn.tab_x, L, units), y=fmt(mesh.conn.tab_y, L, units),
                     C=fmt(a.compression, F, units)), "")]


def report_blocks(data: Mapping[str, Any], results: EmbeddedResults, units: UnitSystem,
                  info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> list:
    """Calculation report of one connection, as the blocks of ``openfemconex.report``."""
    from openfemconex.embedded_plate_advice import (
        installation_notes,
        limitations,
        recommendations,
    )
    from openfemconex.report import _checks_block, _traces_block, check_title, closing_blocks

    model = build(data, units)
    name = data.get("name") or tr("Placa embebida")
    worst = governing(results.all_checks())
    solved = any(r.fem for r in results.combos)
    fem_figures = dict(fem_figures or {})
    member = tr("columna de concreto" if is_column(data) else "muro de concreto")
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", tr("{name}: viga de acero a {member} con placa embebida",
                                   name=name, member=member)),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", "ACI 318-19 (Capítulo 17), AISC 360-22, Manual AISC 16.ª ed. "
                              "(Parte 10) y AWS D1.1 (pernos de cabeza)."),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", "Modelo de elementos finitos con CalculiX y verificaciones analíticas." if solved
         else "Cálculo analítico (sin modelo de elementos finitos: resuelva con CalculiX para "
              "agregarlo).", "note"),
        ("verdict", results.ok, tr(". Rige: {check} ({combo}), ratio {ratio}.",
                                   check=check_title(worst), combo=tr(worst.combo),
                                   ratio=f"{worst.ratio:.2f}") if worst else "."),
        ("h2", "Datos"),
        ("table", ["Elemento", "Datos"], _data_rows(data, model, units), set()),
    ]
    if picture:
        blocks.append(("figs", "Conexión", [("Vista 3D", f"{figure_base}conexion.png")],
                       False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    if figures:
        blocks.append(("figs", "Esquemas",
                       [("Cómo viaja la fuerza", f"{figures}/pe_fuerzas.png"),
                        ("Roturas del concreto a tracción", f"{figures}/pe_traccion.png"),
                        ("Roturas del concreto a corte", f"{figures}/pe_corte.png")]
                       + [("Modelo CalculiX", f"{figures}/pe_modelo.png")] * solved, False))
    blocks += stp._rotation_blocks(results.rotation, results.curve, units,
                                   f"{figure_base}{fem_figures['curva']}"
                                   if fem_figures.get("curva") else "")
    blocks += [("h2", DETAIL_COMBO),
               ("p", "Límites de la placa simple (Manual, tabla 10-9), separación y distancias a "
                     "los bordes de sus pernos (§J3.4 y §J3.5), y separación, diámetro y "
                     "recubrimiento de los pernos de cabeza (ACI 318-19 Tabla 17.9.2(a)). No "
                     "dependen de las cargas: un valor fuera de estos límites es un error de la "
                     "disposición.", ""),
               _checks_block(results.detailing, units), _traces_block(results.detailing, units)]
    if results.blocked:
        blocks.append(("p", tr("Las resistencias no se calcularon porque la disposición de "
                               "los pernos no es construible: {reason}",
                               reason=tr(results.blocked)), "ng"))
    blocks += _loads_blocks(data, results, units)
    blocks += seismic_blocks(data, model, results, units)
    for r in results.combos:
        c = r.combo
        blocks.append(("h2", tr("Combinación {name} ({method})", name=c.name,
                                method=c.method.value)))
        worst = governing(r.all_checks)
        if worst:
            blocks.append(("verdict", r.ok, tr(" · rige: {check} (ratio {ratio})",
                                               check=check_title(worst),
                                               ratio=f"{worst.ratio:.2f}")))
        for side in r.fem:
            blocks += [*stp._fem_blocks(side, units, fem_figures, figure_base,
                                        stp._design_eccentricity(model.tab, r.checks)),
                       *anchor_blocks(side, units)]
        if solved and not r.fem:
            blocks.append(("p", "Esta combinación no se resolvió con CalculiX: solo tiene "
                                "las verificaciones analíticas.", "note"))
        blocks += [("h3", "Fuerzas en los pernos de cabeza"), *force_blocks(model, c, units),
                   ("h3", "Verificaciones analíticas"), _checks_block(r.checks, units),
                   ("h3", "Traza de cálculo"), _traces_block(r.all_checks, units)]
    rows = [summary_row(DETAIL_COMBO, False, [], results.detailing),
            *(summary_row(r.combo.name, bool(r.fem), r.fem_checks, r.checks)
              for r in results.combos)]
    if results.curve is not None:
        from openfemconex.shear_tab_fem import CURVE

        rows.insert(0, summary_row(CURVE, True, results.curve_checks(), []))
    return blocks + closing_blocks(
        results.ok, rows, recommendations(results.all_checks()),
        [*installation_notes(data, model), *own_sections.notes(data)],
        "Requisitos de instalación", limitations(data, model))


def report_html(data: Mapping[str, Any], results: EmbeddedResults, units: UnitSystem,
                info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: Mapping[str, Any], results: EmbeddedResults,
                units: UnitSystem, info: Mapping[str, Any], figures: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    return write_docx(report_blocks(data, results, units, info, figures, "", picture,
                                    fem_figures), path, figure_dir)
