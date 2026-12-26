# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""W beam continuous over the cap plate of a W or HSS column, saved in a project file.

An entry of ``openfemconex.connections`` with ``type`` ``beam_on_column`` holds the
configuration (``configuration``, one of :data:`CONFIGURATIONS`), the column (``column``,
a W shape, an HSS or a PIPE of the AISC catalogue, its ``column_grade``, its
``orientation``: ``along`` with its depth d along the beam, ``across`` turned 90°, and its
unbraced length ``column_length``), the beam (``beam``, a W shape, with ``beam_grade``),
the offset of the column axis from the beam web (``eccentricity``), whether the column end
is milled to bear (``milled``) and one block per part:

* ``beam_side``: ``flange_brace_spacing`` (from the column to the next lateral brace of the
  bottom flange), ``top_flange_braced``, ``end_distance`` (from the column axis to the end
  of the beam, needed in VC-4) and ``Cd``.
* ``plate``: cap plate, ``length`` along the beam, ``width`` across it and ``thickness``;
  steel ``plate_grade``. In VC-3 ``cap_plate`` says whether there is one, and
  ``weld_size`` is its fillet to the two edges of the beam flange.
* ``bolts``: four bolts, ``spacing`` along the beam and ``gage`` across it.
* ``weld``: column to plate (or to the beam flange), ``kind`` ``fillet`` or ``cjp``,
  ``size`` and ``electrode``.
* ``stiffeners`` (VC-2; optional in VC-3 and VC-4 with ``use``): on both sides of the beam
  web, ``thickness``, ``width``, ``pairs`` (1 on the column axis or 2 over its faces),
  corner ``clip``, fillets ``weld_size`` to the web and ``flange_weld`` to the bottom
  flange, and ``full_depth``.
* ``slope``: angle of the beam with the horizontal in degrees, up to 15, positive when it
  rises toward +x (VC-5 of the documents: the plate follows the beam and the vertical column
  is cut on a bevel), and ``vertical_loads``: whether the shears and ``P`` of a sloped beam
  are vertical and ``Hx`` horizontal (True) or in beam axes.
* ``profile``: how the depth of the beam varies next to the column. ``kind`` is
  ``constant``, ``tapered`` (VC-7: beam of three plates, deepest over the column, with its
  ``depth`` there; ``beam`` is not used) or ``haunched`` (VC-8: ``beam`` with a haunch of
  ``haunch_depth`` under it that ends at ``haunch_left`` and ``haunch_right`` from the
  column axis). ``flange_width``, ``flange_thickness`` and ``web_thickness`` are the plates
  of the tapered beam or of the haunch, of ``grade``; ``flat`` is the length of the bottom
  flange parallel to the cap plate, centred on the column; ``bottom_left``,
  ``bottom_right``, ``top_left`` and ``top_right``, the angles of the flanges of a tapered
  beam in degrees; ``web_weld``, the fillet of the web to the flanges; and ``stiffeners``,
  whether there is a pair at each break of the bottom flange (``stiffener_thickness``,
  ``stiffener_width``, ``stiffener_clip``, ``stiffener_weld``).
* ``curve`` and ``lateral_curve``: whether "Resolver" adds the moment-rotation and the
  lateral force-displacement curves with CalculiX.
* ``brace``: lateral brace of the bottom flange at the column (``use``), with its available
  ``strength`` and its ``stiffness``.

The load cases give the forces that the beam brings to the column (:data:`CASE_KEYS`): the
shear of each side ``V1`` (-x side) and ``V2`` (+x side), positive when it pushes the
column down; the beam moment on each side ``M1`` and ``M2``, positive with the bottom
flange in tension; the load on the top flange over the column ``P``; and the horizontal
forces ``Hx`` along the beam at mid-depth and ``Hy`` across it at the top flange. The
analytic checks are those of OpenConex
(:mod:`openconex.connections.beam_on_column.support`).
"""

from __future__ import annotations

import copy
import datetime as dt
from dataclasses import dataclass, field
from typing import Any

from openconex.connections.beam_on_column.support import (
    BeamAtColumn,
    BeamOnColumn,
    CapBolts,
    FlangeBrace,
    SupportForces,
    check_beam_on_column,
    column_forces,
    detailing_checks,
    from_vertical,
)
from openconex.connections.beam_on_column.variable_depth import Haunch, VariableDepth
from openconex.connections.column_on_beam.support import (
    BasePlate,
    BearingStiffeners,
    ColumnSection,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.model import IShape
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind, UnitSystem

from openfemconex import own_sections
from openfemconex.column_on_beam_project import (
    _beam,
    _bolt,
    _column,
    _fexx,
    _int,
    _optional,
    _pretension,
    _steel,
    _weld,
    is_round,
)
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.end_plate_project import _Reader, _text
from openfemconex.i18n import tr
from openfemconex.verdict import CheckSet, passes, summary_row

__all__ = ["CASE_KEYS", "CONFIGURATIONS", "KINDS", "METHODS", "TYPE", "BeamOnColumnResults",
           "Combination", "ComboResult", "braced", "build", "case_values", "combinations",
           "has_plate", "is_round", "kind_of", "new_connection", "report_blocks",
           "report_docx", "report_html", "run", "stiffened", "summary"]

TYPE = "beam_on_column"
P = TYPE
CONFIGURATIONS: dict[str, tuple[str, str]] = {
    "bolted": ("VC-1", "Placa superior apernada al ala de la viga"),
    "stiffened": ("VC-2", "Placa apernada con atiezadores en la viga"),
    "welded": ("VC-3", "Viga soldada a la columna"),
    "end": ("VC-4", "Columna cerca del extremo de la viga"),
}
"""Configuration: (short name, Spanish title)."""
KINDS: dict[str, str] = {f"beam_on_column_{c}": c for c in CONFIGURATIONS}
"""Keys of the Agregar conexión dialog (and of their icons) and their configuration."""
ORIENTATIONS = {"along": "alma (d) a lo largo de la viga", "across": "girada 90°"}
PROFILES = {"constant": "de altura constante",
            "tapered": "de altura variable, de tres placas (VC-7)",
            "haunched": "acartelada (VC-8)"}
"""How the depth of the beam varies next to the column."""
CASE_KEYS = ("V1", "V2", "M1", "M2", "P", "Hx", "Hy")
"""Shear and moment of each side of the beam, load over the column, horizontal forces."""
METHODS = ("LRFD", "ASD")

_BEAM_SIDE = {"flange_brace_spacing": "3 m", "top_flange_braced": True, "end_distance": "",
              "Cd": 1.0}
_PLATE = {"length": "14 in", "width": "8 in", "thickness": "3/4 in", "weld_size": "1/4 in"}
_BOLTS = {"bolt_diameter": "3/4 in", "bolt_grade": "ASTM F3125 Gr. A325",
          "bolt_threads": "N", "hole": "STD", "slip_critical": False,
          "spacing": "11 in", "gage": "4 in"}
_WELD = {"kind": "fillet", "size": "1/4 in", "electrode": "E70XX"}
_STIFF = {"use": False, "thickness": "1/2 in", "width": "3 1/4 in", "pairs": 2,
          "clip": "3/4 in", "weld_size": "3/16 in", "flange_weld": "1/4 in",
          "full_depth": True}
_PROFILE = {"kind": "constant", "flat": "16 in", "depth": "24 in", "flange_width": "8 in",
            "flange_thickness": "1/2 in", "web_thickness": "5/16 in",
            "grade": "ASTM A572 Gr. 50", "bottom_left": 5.0, "bottom_right": 5.0,
            "top_left": 0.0, "top_right": 0.0, "haunch_depth": "8 in",
            "haunch_left": "36 in", "haunch_right": "36 in", "web_weld": "1/4 in",
            "stiffeners": True, "stiffener_thickness": "3/8 in", "stiffener_width": "3 in",
            "stiffener_clip": "3/4 in", "stiffener_weld": "3/16 in"}
_BRACE = {"use": True, "strength": "15 kN", "stiffness": "5 kN/mm"}

BASE: dict[str, Any] = {
    "type": TYPE, "name": "Viga sobre columna", "configuration": "bolted",
    "column": "HSS8X8X3/8", "column_grade": "", "orientation": "along",
    "column_length": "4 m", "beam": "W18X50", "beam_grade": "",
    "profile": dict(_PROFILE), "beam_side": dict(_BEAM_SIDE), "slope": 0.0, "vertical_loads": True,
    "eccentricity": "0 in", "milled": True,
    "plate_grade": "ASTM A572 Gr. 50", "cap_plate": True, "plate": dict(_PLATE),
    "bolts": dict(_BOLTS), "weld": dict(_WELD), "stiffeners": dict(_STIFF),
    "brace": dict(_BRACE), "curve": True, "lateral_curve": True,
    "cases": [{"name": "D", "type": "D", "V1": "40 kN", "V2": "45 kN", "M1": "-60 kN·m",
               "M2": "-66 kN·m"},
              {"name": "L", "type": "L", "V1": "50 kN", "V2": "60 kN", "M1": "-75 kN·m",
               "M2": "-90 kN·m"},
              {"name": "W", "type": "W", "V1": "-30 kN", "V2": "-30 kN", "M1": "45 kN·m",
               "M2": "45 kN·m", "Hx": "5 kN"}],
    "combinations": {"methods": ["LRFD"]},
}

TEMPLATES: dict[str, dict[str, Any]] = {
    "stiffened": {
        "stiffeners": {**_STIFF, "use": True}, "brace": {**_BRACE, "use": False}},
    "welded": {
        "stiffeners": {**_STIFF, "use": True}, "brace": {**_BRACE, "use": False},
        "plate": {**_PLATE, "length": "10 in", "width": "9 in",
                  "weld_size": "5/16 in"}},
    "end": {
        "stiffeners": {**_STIFF, "use": True}, "brace": {**_BRACE, "use": False},
        "beam_side": {**_BEAM_SIDE, "end_distance": "10 in"},
        "cases": [{"name": "D", "type": "D", "V1": "60 kN"},
                  {"name": "L", "type": "L", "V1": "80 kN"},
                  {"name": "W", "type": "W", "V1": "-40 kN", "Hx": "5 kN"}]},
}
"""What each configuration changes in :data:`BASE`: a new connection that passes."""


def new_connection(name: str = "", kind: str = "beam_on_column_bolted") -> dict[str, Any]:
    config = KINDS.get(kind, kind if kind in CONFIGURATIONS else "bolted")
    data = copy.deepcopy(BASE)
    data.update(copy.deepcopy(TEMPLATES.get(config, {})))
    data["configuration"] = config
    if name:
        data["name"] = name
    return data


def _config(data: dict[str, Any]) -> str:
    return str(data.get("configuration") or "bolted")


def kind_of(data: dict[str, Any]) -> str:
    """Key of the Agregar conexión dialog (and of its icon) of an entry."""
    config = _config(data)
    return f"{TYPE}_{config}" if config in CONFIGURATIONS else f"{TYPE}_bolted"


def is_bolted(data: dict[str, Any]) -> bool:
    return _config(data) != "welded"


def has_plate(data: dict[str, Any]) -> bool:
    """Whether there is a cap plate (always with bolts)."""
    return is_bolted(data) or bool(data.get("cap_plate", True))


def stiffened(data: dict[str, Any]) -> bool:
    """Whether the beam has stiffeners (always in VC-2, never in VC-1)."""
    config = _config(data)
    if config in ("bolted", "stiffened"):
        return config == "stiffened"
    return bool((data.get("stiffeners") or {}).get("use"))


def braced(data: dict[str, Any]) -> bool:
    """Whether the bottom flange has its own lateral brace at the column."""
    return bool((data.get("brace") or {}).get("use"))


def profile_kind(data: dict[str, Any]) -> str:
    """``constant``, ``tapered`` or ``haunched`` (an entry without the block: constant)."""
    kind = str((data.get("profile") or {}).get("kind") or "constant")
    if kind not in PROFILES:
        raise ValueError(f"tipo de viga desconocido: {kind}")
    return kind


# -- model ------------------------------------------------------------------------------
def _k1(name: str) -> float | None:
    """k_1 of the AISC catalogue, when it gives one."""
    value = aisc_shapes().get(_text(name).upper().replace(" ", "")).properties.get("k1")
    return float(value) if value else None


def _number(value: Any, label: str, default: float) -> float:
    text = _text(value)
    if not text:
        return default
    try:
        number = float(text)
    except ValueError as exc:
        raise ValueError(f"{label} no es un número: {value}") from exc
    if number <= 0:
        raise ValueError(f"{label} debe ser mayor que cero")
    return number


def slope(data: dict[str, Any]) -> float:
    """Angle of the beam with the horizontal [degrees]."""
    text = str(data.get("slope") or 0.0).replace("°", "").strip()
    try:
        return float(text or 0.0)
    except ValueError as exc:
        raise ValueError(f"pendiente de la viga no válida: {data.get('slope')}") from exc


def _angle(block: dict[str, Any], key: str) -> float:
    text = str(block.get(key) or 0.0).replace("°", "").strip()
    try:
        return float(text or 0.0)
    except ValueError as exc:
        raise ValueError(f"ángulo del ala no válido: {block.get(key)}") from exc


def _profile(data: dict[str, Any], r: _Reader
             ) -> tuple[IShape, float | None, VariableDepth | None]:
    """The section of the beam over the column, its k_1 and how its depth varies."""
    kind = profile_kind(data)
    grade = _text(data.get("beam_grade"))
    if kind == "constant":
        return _beam(data.get("beam") or "", grade), _k1(data["beam"]), None
    p, T = data.get("profile") or {}, Kind.THICKNESS
    steel = p.get("grade") or "ASTM A572 Gr. 50"
    Fy = _steel(steel, "las placas de la viga").Fy
    bf = r.need(p, "flange_width", "el ancho del ala de placa de la viga")
    tf = r.need(p, "flange_thickness", "el espesor del ala de placa de la viga", T)
    tw = r.need(p, "web_thickness", "el espesor del alma de placa de la viga", T)
    weld = r.need(p, "web_weld", "el filete del alma a las alas", T)
    fexx = _fexx(data.get("weld") or {})
    stiff = None
    if p.get("stiffeners"):
        stiff = BearingStiffeners(
            r.need(p, "stiffener_thickness", "el espesor de los atiezadores del quiebre", T),
            r.need(p, "stiffener_width", "el ancho de los atiezadores del quiebre"), Fy,
            pairs=1, clip=r.q(p.get("stiffener_clip"), Kind.LENGTH, 0.0),
            weld_size=r.q(p.get("stiffener_weld"), T, 0.0), FEXX=fexx)
    flat = r.need(p, "flat", "el largo del ala inferior plana sobre la columna")
    haunch = None
    angles: dict[str, float] = {}
    if kind == "tapered":
        depth = r.need(p, "depth", "la altura de la viga sobre la columna")
        name = f"I {depth:.0f}×{bf:.0f}×{tw:.3g}×{tf:.3g}"
        angles = {"left": _angle(p, "bottom_left"), "right": _angle(p, "bottom_right"),
                  "top_left": _angle(p, "top_left"), "top_right": _angle(p, "top_right")}
    else:
        rolled = _beam(data.get("beam") or "", grade)
        under = r.need(p, "haunch_depth", "la altura de la cartela")
        depth = rolled.d + under
        name = f"{rolled.name} + {under:.0f} mm"
        haunch = Haunch(rolled, r.q(p.get("haunch_left"), Kind.LENGTH, 0.0),
                        r.q(p.get("haunch_right"), Kind.LENGTH, 0.0))
    if depth <= 2 * tf or bf <= tw:
        raise ValueError("las placas de la viga no forman una sección I: revise su altura, "
                         "ancho y espesores")
    shape = IShape(name=name, d=depth, bf=bf, tf=tf, tw=tw, k_des=tf + weld, grade=steel)
    return shape, None, VariableDepth(flat, web_weld=weld, FEXX=fexx, stiffeners=stiff,
                                      haunch=haunch, **angles)


def build(data: dict[str, Any], units: UnitSystem) -> BeamOnColumn:
    """The OpenConex model of a project entry."""
    r = _Reader(units)
    T = Kind.THICKNESS
    config = _config(data)
    if config not in CONFIGURATIONS:
        raise ValueError(f"configuración desconocida: {config}")
    along = str(data.get("orientation") or "along") != "across"
    column = ColumnSection(_column(data.get("column") or "", _text(data.get("column_grade")),
                                   "la columna"), along)
    s = data.get("beam_side") or {}
    end = _optional(r, s.get("end_distance"))
    if config == "end" and end is None:
        raise ValueError("falta la distancia del eje de la columna al extremo de la viga")
    if end is not None and end < column.length / 2:
        raise ValueError("el extremo de la viga queda sobre la columna: aumente la distancia "
                         "al extremo")
    try:
        shape, k1, profile = _profile(data, r)
    except ValueError as exc:
        raise ValueError(_SPANISH.get(str(exc), str(exc))) from exc
    own_sections.check_web(shape)
    beam = BeamAtColumn(
        shape,
        flange_brace_spacing=r.need(s, "flange_brace_spacing",
                                    "la distancia al próximo arriostre del ala inferior"),
        top_flange_braced=bool(s.get("top_flange_braced", True)), end_distance=end,
        k1=k1, profile=profile, Cd=_number(s.get("Cd"), "C_d", 1.0))
    steel = _steel(data.get("plate_grade") or "ASTM A572 Gr. 50", "las placas")
    e = r.q(data.get("eccentricity"), Kind.LENGTH, 0.0)
    plate = bolts = None
    plate_weld = 0.0
    if has_plate(data):
        p = data.get("plate") or {}
        plate = BasePlate(r.need(p, "length", "el largo de la placa"),
                          r.need(p, "width", "el ancho de la placa"),
                          r.need(p, "thickness", "el espesor de la placa", T),
                          steel.Fy, steel.Fu)
        if not is_bolted(data):
            plate_weld = r.need(p, "weld_size", "el filete de la placa al ala de la viga", T)
    if is_bolted(data):
        b = data.get("bolts") or {}
        spec = _bolt(b, r)
        slip = bool(b.get("slip_critical"))
        bolts = CapBolts(spec, r.need(b, "spacing", "la separación a lo largo de la viga"),
                         r.need(b, "gage", "el gramil a lo ancho"), slip_critical=slip,
                         pretension=_pretension(spec) if slip else 0.0)
    stiff, flange_weld = None, 0.0
    if stiffened(data):
        t = data.get("stiffeners") or {}
        pairs = _int(t, "pairs", "los pares de atiezadores")
        if pairs not in (1, 2):
            raise ValueError("los atiezadores van en 1 o 2 pares")
        stiff = BearingStiffeners(
            r.need(t, "thickness", "el espesor de los atiezadores", T),
            r.need(t, "width", "el ancho de los atiezadores"), steel.Fy,
            pairs=1 if pairs == 1 else 2, clip=r.q(t.get("clip"), Kind.LENGTH, 0.0),
            weld_size=r.q(t.get("weld_size"), T, 0.0), FEXX=_fexx(data.get("weld") or {}),
            full_depth=bool(t.get("full_depth", True)))
        flange_weld = r.q(t.get("flange_weld"), T, 0.0)
    brace = None
    if braced(data):
        k = data.get("brace") or {}
        brace = FlangeBrace(
            r.need(k, "strength", "la resistencia de la riostra del ala inferior", Kind.FORCE),
            r.need(k, "stiffness", "la rigidez de la riostra del ala inferior",
                   Kind.FORCE_PER_LENGTH))
    try:
        return BeamOnColumn(
            column, beam, _weld(data, r),
            r.need(data, "column_length", "el largo no arriostrado de la columna"),
            plate=plate, bolts=bolts, plate_weld=plate_weld, stiffeners=stiff,
            stiffener_flange_weld=flange_weld, brace=brace, eccentricity=e,
            milled=bool(data.get("milled")), slope=slope(data))
    except ValueError as exc:
        raise ValueError(_SPANISH.get(str(exc), str(exc))) from exc


_SPANISH = {
    "the slope of the beam is limited to 15 degrees":
        "la pendiente de la viga está limitada a 15°",
    "the column does not fit under the cap plate":
        "la columna no cabe bajo la placa superior: agrande la placa o "
        "reduzca la excentricidad",
    "the bolts must lie outside the column along the beam":
        "los pernos deben quedar fuera de la columna a lo largo de la viga: aumente la "
        "separación",
    "the unbraced lengths must be positive":
        "los largos no arriostrados deben ser mayores que cero",
    "the angle of the flanges is limited to 30 degrees":
        "el ángulo de las alas de la viga está limitado a 30°: alargue la cartela o reduzca "
        "el ángulo",
    "the beam must be deepest over the column":
        "la viga debe tener su mayor altura sobre la columna: el ángulo del ala inferior es "
        "positivo o cero",
    "give the length of the flat bottom flange over the column":
        "falta el largo del ala inferior plana sobre la columna",
    "the haunch must go beyond the flat bottom flange":
        "la cartela debe terminar más allá del ala inferior plana",
    "a side without a haunch must end over the flat bottom flange":
        "el lado sin cartela debe terminar sobre el ala inferior plana",
    "the section over the column must be deeper than the beam with its haunch flange":
        "la cartela debe ser más alta que el espesor de su ala",
}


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
    slope: float = 0.0
    """Slope of the beam when the shears and ``P`` are vertical and ``Hx`` horizontal; 0
    when they are already in beam axes."""

    def forces(self) -> SupportForces:
        """The forces in beam axes."""
        v = self.values
        f = SupportForces(V_left=v.get("V1", 0.0), V_right=v.get("V2", 0.0),
                          M_left=v.get("M1", 0.0), M_right=v.get("M2", 0.0),
                          P_top=v.get("P", 0.0), Hx=v.get("Hx", 0.0), Hy=v.get("Hy", 0.0))
        return from_vertical(f, self.slope) if self.slope else f

    def beam_values(self) -> dict[str, float]:
        """:meth:`forces` by ``CASE_KEYS``."""
        f = self.forces()
        return dict(zip(CASE_KEYS, (f.V_left, f.V_right, f.M_left, f.M_right, f.P_top, f.Hx,
                                    f.Hy)))

    def any_load(self) -> bool:
        return any(self.values.values())


@dataclass
class ComboResult(CheckSet):
    """One combination: the verdict rule of :mod:`openfemconex.verdict`."""

    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)


@dataclass
class BeamOnColumnResults:
    combos: list[ComboResult]
    detailing: list[CheckResult] = field(default_factory=list)
    """Bolt spacing and edges, holes clear of the web fillet, minimum weld, stiffeners."""
    curves: dict[str, Any] = field(default_factory=dict)
    """``rotation`` (``cb_fem.CBCurve``) and ``lateral`` (``bc_fem.LateralCurve``), once
    solved."""

    @property
    def ok(self) -> bool:
        return (all(r.ok for r in self.combos)
                and passes(self.detailing + self.curve_checks()))

    def curve_checks(self) -> list[CheckResult]:
        """The stiffness that Appendix 6 asks for against that of the lateral curve."""
        if "lateral" not in self.curves:
            return []
        from openfemconex.bc_fem import stiffness_checks

        return stiffness_checks(self.curves["lateral"], self.combos)

    def all_checks(self) -> list[CheckResult]:
        return ([c for r in self.combos for c in r.all_checks] + self.detailing
                + self.curve_checks())


def governing(checks: list[CheckResult]) -> CheckResult | None:
    """The check that governs: a strength, unless a dimension does not pass (the dimensional
    limits sit near their value by design)."""
    live = [c for c in checks if c.applicable]
    strength = [c for c in live if c.combo != DETAIL_COMBO]
    return max((c for c in live if c.status.value == "ng"), key=lambda c: c.ratio,
               default=max(strength or live, key=lambda c: c.ratio, default=None))


def case_values(data: dict[str, Any], units: UnitSystem) -> dict[str, dict[str, float]]:
    """Forces of each load case, in N and N·mm."""
    r = _Reader(units)
    return {_text(c.get("name")): {k: r.q(c.get(k), _kind(k), 0.0) for k in CASE_KEYS}
            for c in data.get("cases") or []}


def combinations(data: dict[str, Any], units: UnitSystem) -> list[Combination]:
    """Factored forces of every combination of the load cases."""
    from openfemconex.load_cases import factored, load_combinations

    values = case_values(data, units)
    angle = slope(data) if data.get("vertical_loads", True) else 0.0
    out = []
    for combo in load_combinations(data.get("cases") or [], data.get("combinations"),
                                   METHODS):
        f = factored(combo, values)
        out.append(Combination(combo.name, combo.method,
                               {k: f.get(k, 0.0) for k in CASE_KEYS},
                               factors=dict(combo.factors), source=combo.source,
                               slope=angle))
    return out


def run(data: dict[str, Any], units: UnitSystem) -> BeamOnColumnResults:
    """Analytic checks of every combination and the layout once."""
    conn = build(data, units)
    out = [ComboResult(c, check_beam_on_column(conn, c.forces(), c.method, c.name))
           for c in combinations(data, units)]
    layout = [x.model_copy(update={"combo": DETAIL_COMBO}) for x in detailing_checks(conn)]
    return BeamOnColumnResults(out, layout)


def _beam_name(data: dict[str, Any]) -> str:
    try:
        kind = profile_kind(data)
    except ValueError:
        return "?"
    name = _text(data.get("beam")) or "?"
    if kind == "tapered":
        return tr("Viga variable de {depth}",
                  depth=_text((data.get("profile") or {}).get("depth")) or "?")
    return tr("{beam} acartelada", beam=name) if kind == "haunched" else name


def summary(data: dict[str, Any]) -> str:
    """One line for the project tree."""
    short, title = CONFIGURATIONS.get(_config(data), ("?", "?"))
    title = tr(title)
    text = tr("{beam} sobre {col}, {short} {title}", col=_text(data.get("column")) or "?",
              beam=_beam_name(data), short=short,
              title=title[:1].lower() + title[1:])
    if is_bolted(data):
        b = data.get("bolts") or {}
        text += tr(", {n} pernos de {d}", n=4, d=b.get("bolt_diameter", "?"))
    try:
        angle = slope(data)
    except ValueError:
        angle = 0.0
    if angle:
        text += tr(", pendiente {angle}°", angle=f"{angle:g}")
    return text


# -- report ----------------------------------------------------------------------------
def _data_rows(data: dict[str, Any], conn: BeamOnColumn) -> list[list[str]]:
    short, title = CONFIGURATIONS[_config(data)]
    col = conn.column
    b = conn.beam
    s = data.get("beam_side") or {}
    w = data.get("weld") or {}
    end = (tr("columna a {distance} del extremo de la viga",
              distance=_text(s.get("end_distance")))
           if b.end_distance is not None else tr("columna en el vano"))
    rows = [
        ["Configuración", f"{short}: {tr(title)}"],
        ["Viga", f"{b.shape.name}, {b.shape.grade}; {end}"],
        ["Columna", f"{col.shape.name}, {col.shape.grade}"
         + ("" if col.is_round else
            "; " + tr(ORIENTATIONS["along" if col.web_along_beam else "across"]))
         + "; " + tr("largo no arriostrado a lo ancho de la viga {length}",
                     length=_text(data.get("column_length")))],
    ]
    if b.profile is not None:
        rows += _profile_rows(data, conn)
    if conn.slope:
        rows.append(["Pendiente de la viga (VC-5)",
                     tr("{angle}° (sube hacia el lado {side}). La placa superior sigue a la "
                        "viga y la columna vertical se corta en bisel: huella de {length} × "
                        "{width} mm y ángulo agudo de la soldadura ψ = {psi}°.",
                        angle=f"{abs(conn.slope):g}", side=2 if conn.slope > 0 else 1,
                        length=f"{conn.footprint.length:.0f}",
                        width=f"{conn.footprint.width:.0f}",
                        psi=f"{90 - abs(conn.slope):g}")])
    if conn.eccentricity:
        rows.append(["Excentricidad", tr("{e} del eje de la columna al alma de la viga",
                                         e=_text(data.get("eccentricity")))])
    restraint = [tr("ala superior sujeta" if b.top_flange_braced else
                    "ala superior sin sujetar")]
    if conn.brace is not None:
        k = data.get("brace") or {}
        restraint.append(tr("riostra al ala inferior de {strength} y {stiffness}",
                            strength=_text(k.get("strength")),
                            stiffness=_text(k.get("stiffness"))))
    if conn.full_stiffeners:
        restraint.append(tr("atiezadores de altura completa"))
    restraint.append(tr("próximo arriostre del ala inferior a {length}",
                        length=_text(s.get("flange_brace_spacing"))))
    rows.append(["Sujeción lateral en el apoyo", "; ".join(restraint)])
    rows.append(["Extremo de la columna", "cepillado: la compresión pasa por contacto"
                 if conn.milled else "sin cepillar: la compresión pasa por la soldadura"])
    rows.append(["Soldadura de la columna", "CJP de penetración completa"
                 if conn.weld.kind == "cjp" else
                 tr("filete de {size} alrededor de la columna, {electrode}",
                    size=w.get("size"), electrode=w.get("electrode") or "E70XX")])
    if conn.plate is not None:
        p = data.get("plate") or {}
        text = (f"{p.get('length')} × {p.get('width')} × {p.get('thickness')}, "
                f"{data.get('plate_grade')}")
        if conn.bolts is None:
            text += "; " + tr("filete de {size} a los dos bordes del ala",
                              size=p.get("weld_size"))
        rows.append(["Placa superior", text])
    if conn.bolts is not None:
        bo = data.get("bolts") or {}
        threads = tr("rosca excluida" if bo.get("bolt_threads") == "X" else "rosca incluida")
        rows.append(["Pernos", tr("4 {grade} de {d}: separación {spacing} a lo largo de la "
                                  "viga y gramil {gage}; {threads}, agujero {hole}",
                                  grade=bo.get("bolt_grade"), d=bo.get("bolt_diameter"),
                                  spacing=bo.get("spacing"), gage=bo.get("gage"),
                                  threads=threads, hole=bo.get("hole") or "STD")
                     + (tr("; de deslizamiento crítico, clase A") if conn.bolts.slip_critical
                        else "")])
    if conn.stiffeners is not None:
        t = data.get("stiffeners") or {}
        st = conn.stiffeners
        rows.append(["Atiezadores de la viga",
                     tr("{n} pares de {width} × {t}, recorte {clip}" if st.pairs == 2 else
                        "{n} par de {width} × {t}, recorte {clip}", n=st.pairs,
                        width=t.get("width"), t=t.get("thickness"), clip=t.get("clip"))
                     + ", " + tr("altura completa" if st.full_depth else "media altura")
                     + (tr(", filete de {size} al alma", size=t.get("weld_size"))
                        if st.weld_size else "")
                     + (tr(", filete de {size} al ala inferior", size=t.get("flange_weld"))
                        if conn.stiffener_flange_weld else "")
                     + f", {data.get('plate_grade')}"])
    return rows


def _profile_rows(data: dict[str, Any], conn: BeamOnColumn) -> list[list[str]]:
    """The beam of variable depth: plates, angles or haunch, weld and stiffeners."""
    p, profile = data.get("profile") or {}, conn.beam.profile
    assert profile is not None
    s = conn.beam.shape
    left, right = (f"{a:.3g}" for a in profile.bottom(s))
    plates = dict(bf=p.get("flange_width"), tf=p.get("flange_thickness"),
                  tw=p.get("web_thickness"), grade=s.grade)
    if profile.haunch is None:
        head = "Viga de altura variable (VC-7)"
        text = tr("{depth} de altura sobre la columna, alas de {bf} × {tf} y alma de {tw}, "
                  "{grade}. El ala inferior sube {left}° hacia el lado 1 y {right}° hacia el "
                  "lado 2", depth=p.get("depth"), left=left, right=right, **plates)
        if profile.top_left or profile.top_right:
            text += tr("; la superior baja {left}° y {right}°", left=f"{profile.top_left:g}",
                       right=f"{profile.top_right:g}")
    else:
        head = "Cartela de la viga (VC-8)"
        text = tr("{depth} de altura bajo la viga, ala de {bf} × {tf} y alma de {tw}, "
                  "{grade}. Termina a {left} del eje de la columna en el lado 1 y a {right} "
                  "en el lado 2", depth=p.get("haunch_depth"),
                  left=_text(p.get("haunch_left")) or "0",
                  right=_text(p.get("haunch_right")) or "0", **plates)
        text += tr("; el ala sube {left}° y {right}°", left=left, right=right)
    text += ". " + tr("Ala inferior plana en {flat}, centrada en la columna",
                      flat=_text(p.get("flat")))
    if profile.web_weld:
        text += tr("; filete de {size} del alma a las alas en las dos caras",
                   size=_text(p.get("web_weld")))
    if profile.stiffeners is not None:
        text += tr("; un par de atiezadores de {width} × {t} en cada quiebre",
                   width=p.get("stiffener_width"), t=p.get("stiffener_thickness"))
    return [[head, text + "."]]


def _loads_blocks(data: dict[str, Any], conn: BeamOnColumn, results: BeamOnColumnResults,
                  units: UnitSystem) -> list:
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
    tops = []
    for r in results.combos:
        t = column_forces(conn, r.combo.forces())
        tops.append([r.combo.name, fmt(t.N, Kind.FORCE, units), fmt(t.V, Kind.FORCE, units),
                     fmt(t.Vy, Kind.FORCE, units), fmt(t.Mx, Kind.MOMENT, units),
                     fmt(t.My, Kind.MOMENT, units),
                     *((fmt(t.P, Kind.FORCE, units), fmt(t.Vx, Kind.FORCE, units))
                       if conn.slope else ())])
    sloped: list = []
    if conn.slope:
        sloped = [("p", "La viga tiene pendiente: V1, V2 y P son verticales y Hx es "
                        "horizontal; el programa los pasa a los ejes de la viga."
                   if data.get("vertical_loads", True) else
                   "La viga tiene pendiente: V1, V2 y P son perpendiculares a la viga y Hx va "
                   "a lo largo de ella.", "")]
    return [
        ("h2", "Cargas"),
        ("p", "Fuerzas que la viga trae a la columna. Lado 1: −x; lado 2: +x (en VC-4, el "
              "del extremo). V1 y V2 son los cortes de cada lado, positivos si empujan la "
              "columna hacia abajo; M1 y M2, los momentos de la viga a cada lado, positivos "
              "si traccionan el ala inferior (sobre un apoyo interior son negativos). P es "
              "la carga sobre el ala superior justo en la columna; Hx, la fuerza a lo largo "
              "de la viga a media altura; Hy, la fuerza a lo ancho en el ala superior.", ""),
        *sloped,
        ("table", ["Caso", "Tipo", *CASE_KEYS], rows, set()),
        ("table", ["Combinación", "Método", "Factores", *CASE_KEYS], combos, set()),
        ("p", "Fuerzas en la cabeza de la columna, por equilibrio de la junta: P es la "
              "compresión, My el momento en el plano de la viga (positivo comprime el lado "
              "+x) y Mx el momento alrededor del eje de la viga, sin el de la sujeción "
              "lateral.", ""),
        *([("p", "P y Vx van en los ejes de la columna. Pn es la compresión perpendicular a "
                 "la placa y Vp, la fuerza a lo largo de ella, que toman los pernos y las "
                 "soldaduras.", "")] if conn.slope else []),
        ("table", ["Combinación", "P", "Vx", "Vy", "Mx", "My",
                   *(("Pn", "Vp") if conn.slope else ())], tops, set())]


def _fem_blocks(r: ComboResult, units: UnitSystem, figures: dict, figure_base: str) -> list:
    """The CalculiX results of one combination and how the model is held across the beam."""
    from openconex.report.builder import fmt

    from openfemconex.bc_fem import lateral
    from openfemconex.column_on_beam_project import _fem_blocks as blocks_of

    if not r.fem:
        return [("p", "Esta combinación no se resolvió con CalculiX: solo tiene las "
                      "verificaciones analíticas.", "note")]
    hold = lateral(r.checks)
    out: list = []
    for side in r.fem:
        head, *rest = blocks_of(
            side, units, figures, figure_base, r.checks, P,
            "Soldadura de la placa al ala de la viga: fuerza normal (tracción) y cortante "
            "por unidad de largo")
        out += [head, ("p", "A lo ancho de la viga, el modelo tiene el ala superior sujeta "
                            "sobre la columna: la riostra sujeta el ala inferior." if hold.held
                       else tr("A lo ancho de la viga, el ala superior del modelo queda libre "
                               "y lleva la fuerza del arriostramiento, P_br = {force}: la "
                               "sujetan los atiezadores.",
                               force=fmt(hold.bracing, Kind.FORCE, units)), ""), *rest]
    return out


def report_blocks(data: dict[str, Any], results: BeamOnColumnResults, units: UnitSystem,
                  info: dict[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: dict | None = None) -> list:
    """Calculation report of one beam on a column, as the blocks of
    ``openfemconex.report``: data, layout, loads, the checks of each combination with
    their traces and the common closing."""
    from openfemconex.beam_on_column_advice import (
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
    fem_figures = fem_figures or {}
    solved = any(r.fem for r in results.combos) or bool(results.curves)
    name = data.get("name") or "Viga sobre columna"
    worst = governing(results.all_checks())
    short, title = CONFIGURATIONS[_config(data)]
    title = tr(title)
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", tr("{name}: viga continua sobre columna, {short} {title}",
                                   name=name, short=short,
                                   title=title[:1].lower() + title[1:])),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", "AISC 360-22 (Capítulo J y Apéndice 6), Manual AISC 16.ª ed. "
                              "(Partes 7 a 9) y Guías de Diseño 13 y 24 de AISC."),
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
                       [("Cómo viaja la fuerza", f"{figures}/vc_fuerzas.png"),
                        ("Sujeción lateral en el apoyo", f"{figures}/vc_sujecion.png")],
                       False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    if results.detailing:
        blocks += [("h2", DETAIL_COMBO),
                   ("p", "Separación y distancias a los bordes de los pernos en la placa y en "
                         "el ala de la viga (§J3.4 a §J3.6), agujeros fuera del filete del "
                         "alma, filete mínimo de la columna (§J2.2b) y proporciones de los "
                         "atiezadores (§J10.8). No dependen de las cargas: un valor fuera de "
                         "estos límites es un error de la disposición.", ""),
                   _checks_block(results.detailing, units),
                   _traces_block(results.detailing, units)]
    blocks += _loads_blocks(data, conn, results, units)
    for r in results.combos:
        c = r.combo
        blocks.append(("h2", tr("Combinación {name} ({method})", name=c.name,
                                method=c.method.value)))
        if r.worst:
            blocks.append(("verdict", r.ok, tr(" · rige: {check} (ratio {ratio})",
                                               check=check_title(r.worst),
                                               ratio=f"{r.worst.ratio:.2f}")))
        blocks += _fem_blocks(r, units, fem_figures, figure_base)
        blocks += [("h3", "Verificaciones analíticas"), _checks_block(r.checks, units),
                   ("h3", "Traza de cálculo"), _traces_block(r.all_checks, units)]
    rows = [summary_row(r.combo.name, bool(r.fem), r.fem_checks, r.checks)
            for r in results.combos]
    if results.detailing:
        rows.insert(0, summary_row(DETAIL_COMBO, False, [], results.detailing))
    curve_checks = results.curve_checks()
    pngs = {k: f"{figure_base}{fem_figures[f'curva_{k}']}" for k in results.curves
            if fem_figures.get(f"curva_{k}")}
    if "rotation" in results.curves:
        from openfemconex.cb_fem import curve_blocks

        blocks += curve_blocks(results.curves["rotation"], units, pngs.get("rotation", ""))
    if "lateral" in results.curves:
        from openfemconex.bc_fem import LATERAL_CURVE, lateral_blocks

        blocks += lateral_blocks(results.curves["lateral"], curve_checks, units,
                                 pngs.get("lateral", ""))
        if curve_checks:
            rows.append(summary_row(LATERAL_CURVE, True, curve_checks, []))
    blocks += closing_blocks(results.ok, rows, recommendations(results.all_checks()),
                             [*installation_notes(data, conn), *own_sections.notes(data)],
                             "Requisitos de instalación",
                             limitations(data, conn))
    return blocks


def report_html(data: dict[str, Any], results: BeamOnColumnResults, units: UnitSystem,
                info: dict[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: dict | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: dict[str, Any], results: BeamOnColumnResults,
                units: UnitSystem, info: dict[str, Any], figures: str = "",
                picture: bool = False, fem_figures: dict | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    return write_docx(report_blocks(data, results, units, info, figures, "", picture,
                                    fem_figures), path, figure_dir)
