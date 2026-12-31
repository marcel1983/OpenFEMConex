# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Vertical braces with gussets at a beam-column joint, saved in a project file.

An entry of ``openfemconex.connections`` with ``type`` ``bracing`` holds one side of the
joint: the column (``column``, a W shape, with ``column_grade``), the face that takes the
joint (``support``, ``flange`` or ``web``; ``hss`` for a rectangular HSS column, see
:mod:`openfemconex.bracing_hss`), the beam (``beam``, ``beam_grade``), one or two
braces and how the parts reach the column:

* ``configuration``: gussets to the column with single ``plates``, double ``angles`` or
  ``welded`` (fillets on both faces);
* ``beam_joint``: the beam to the column with a single ``plate``, double ``angles`` or
  ``cjp`` (flanges with complete penetration welds and a bolted web plate);
* ``upper`` and ``lower``: brace above and below the beam, when ``use`` is set: ``kind``
  (``hss`` slotted and welded to the gusset; ``hss_bolted``, with a plate in its slot that
  is bolted to one side of the gusset; ``angle`` or ``double_angle`` bolted; ``w_web`` or
  ``w_flanges``, a W shape, see :mod:`openfemconex.bracing_w`), ``section``,
  ``grade``, ``angle`` from the horizontal, ``tip`` (work point to the end of the brace)
  and its weld (``weld``, ``weld_length``, ``slot_gap``) or bolts (``bolt_diameter``,
  ``rows``, ``lines``, ``pitch``, ``gage``, ``gage_heel``, ``end``); ``hss_bolted`` uses
  both and its plate (``lap_thickness``, ``lap_width`` and ``lap_free``, from the last bolt
  to the tube), and its ``tip`` is the end of the plate;
* ``upper_gusset`` and ``lower_gusset``: ``thickness``, ``length`` along the beam,
  ``height`` along the column, ``edge`` and ``side`` beyond the brace joint, corner
  ``clip``, ``k`` of the Whitmore strip, ``to_beam`` (``weld``, with ``beam_weld``, or
  ``angles``: bolted to the beam flange, with ``beam_rows`` bolts, ``beam_start`` from the
  column face and ``beam_gap`` over the flange), ``column_weld`` (welded),
  ``to_column`` (off: gusset welded only to the beam), ``setback`` from the column face,
  ``rows`` and ``bottom`` of its plate or angles, ``transfer`` (Special Case 2) and the
  work point ``work_x``, ``work_y`` (empty: on the member axes);
* ``bolts``: bolts of the plates and angles on the column, ``spacing`` and ``lev``;
* ``gusset_link`` and ``beam_link``: plates or angles of the gussets and of the beam:
  ``thickness``, ``a`` (column face to the first bolt line), ``leh``, ``lines``,
  ``line_gage``, ``weld``; angles also ``gage`` and ``outstanding_leg``; the beam also
  ``rows``, ``setback`` and, with ``cjp`` on a column web, the connection plates at its
  flanges (``plate_thickness``, ``plate_weld``);
* ``beam_angles``: angles of the gussets on the beam flange: ``thickness``, ``a`` (flange
  to the bolts of the gusset), ``leh``, ``gage`` and ``outstanding_leg`` on the flange;
* ``curves``: whether "Resolver" adds the curves of the joint (on when missing);
* ``seismic``: AISC 341-22. ``system`` (empty, ``OCBF`` or ``SCBF``), ``clearance`` of the
  gusset for the rotation of the brace end (``linear`` 2t or ``elliptical`` 8t) and
  ``clear_length`` of the beam (SCBF with ``cjp`` at the column flange). Each brace then uses
  its ``length`` and ``k_brace``. Its reinforcing plates (``plate_thickness``,
  ``plate_width``, ``plate_before``, ``plate_beyond``, ``plate_weld``; empty: none) also
  apply without seismic design; a W has them on its flanges, without ``plate_before``, when
  :func:`openfemconex.bracing_w.reinforced`.

The load cases give the brace forces ``P1`` (upper) and ``P2`` (lower), tension positive,
and at the end of the beam the reaction ``V`` (upward on the beam), the axial force ``N``
beyond the gussets (tension positive) and the moment ``M`` (``cjp`` only), plus the shear
``Vc`` and axial force ``Nc`` of the column and, for an HSS, its moment ``Mc``.
The analytic checks are those of OpenConex
(:mod:`openconex.connections.bracing.corner`); the joints also have a CalculiX
model (:mod:`openfemconex.ar_fem`).
"""

from __future__ import annotations

import copy
import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from openconex.connections.bracing.brace import (
    Brace,
    BraceBolts,
    BraceKind,
    Gusset,
    LapPlate,
    Reinforcement,
    section_of,
)
from openconex.connections.bracing.corner import (
    BeamColumnBrace,
    BracingForces,
    GussetAngles,
    GussetShear,
    GussetSide,
    GussetWeld,
    check_bracing,
    detailing_checks,
    joint_forces,
)
from openconex.connections.bracing.seismic import (
    BracedFrame,
    Clearance,
    SeismicFrame,
    capacity,
    capacity_forces,
    check_seismic_bracing,
    seismic_detailing,
)
from openconex.connections.moment.fr_moment import (
    ColumnFace,
    FlangeDetail,
    FlangePlate,
    MomentConnection,
    WebPlate,
)
from openconex.connections.shear.check import (
    ShearConnection,
    ShearType,
    validate_shear_connection,
)
from openconex.connections.shear.double_angle import DoubleAngle
from openconex.connections.shear.extended_single_plate import ExtendedSinglePlate
from openconex.connections.shear.single_plate import SinglePlate
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import BOLTS, ELECTRODES, STEELS, SteelGrade
from openconex.core.model import BoltSpec, HoleType, Threads
from openconex.units import Kind, UnitSystem, to_internal

from openfemconex import bracing_hss, bracing_w, own_sections
from openfemconex.ar_mesh import beam_start
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.end_plate_project import _Reader, _shape, _text
from openfemconex.i18n import tr
from openfemconex.verdict import CheckSet, passes, summary_row

__all__ = ["CASE_KEYS", "CONFIGURATIONS", "KINDS", "METHODS", "TYPE", "BracingResults",
           "Combination", "ComboResult", "build", "case_values", "combinations", "kind_of",
           "new_connection", "report_blocks", "report_docx", "report_html", "run", "summary"]

TYPE = "bracing"
P = TYPE
ROLES = ("upper", "lower")
CONFIGURATIONS: dict[str, tuple[str, str]] = {
    "plates": ("C-1", "Cartelas a la columna con placas simples"),
    "angles": ("C-2", "Cartelas a la columna con ángulos dobles"),
    "welded": ("C-3", "Cartelas soldadas a la columna"),
}
"""Gusset-to-column connection: (short name, Spanish title)."""
BEAM_JOINTS = {"plate": "Placa simple", "angles": "Ángulos dobles",
               "cjp": "Alas CJP y placa de alma empernada"}
"""Beam-to-column connection and its Spanish title."""
KINDS: dict[str, tuple[str, str]] = {
    "bracing_plates": ("plates", "flange"),
    "bracing_angles": ("angles", "flange"),
    "bracing_welded": ("welded", "flange"),
    "bracing_web": ("angles", "web"),
    "bracing_hss": ("welded", "hss"),
    "bracing_hss_through": ("welded", "hss"),
}
"""Keys of the Agregar conexión dialog (and of their icons): (configuration, support)."""
SECTION_KINDS = {"hss": "HSS o PIPE ranurado y soldado",
                 "hss_bolted": "HSS o PIPE empernado con una placa en su ranura",
                 "angle": "Ángulo sencillo empernado", "double_angle": "Ángulo doble empernado"}
HSS_KINDS = ("hss", "hss_bolted")
W_KINDS = bracing_w.KINDS
"""W-shape braces, only at a beam-column joint for now."""
TO_BEAM = {"weld": "Soldada con filetes", "angles": "Empernada con ángulos dobles"}
"""How a gusset is joined to the beam flange and its Spanish title."""
CASE_KEYS = ("P1", "P2", "V", "N", "M", "Vc", "Nc", "Mc")
METHODS = ("LRFD", "ASD")
HOLES = {"STD": HoleType.STANDARD, "SSL": HoleType.SHORT_SLOT}
CONVENTIONAL_A = to_internal(3.5, "in", Kind.LENGTH)
"""Largest ``a`` of the conventional single plate (Manual Part 10)."""

_BRACE = {"use": True, "name": "", "kind": "hss", "section": "HSS5X5X3/8", "grade": "",
          "angle": 48.0, "tip": "24 in", "weld": "5/16 in", "weld_length": "10 in",
          "slot_gap": "1/8 in", "bolt_diameter": "7/8 in",
          "bolt_grade": "ASTM F3125 Gr. A325", "bolt_threads": "X", "rows": 4, "lines": 1,
          "pitch": "3 in", "gage": "2 1/2 in", "gage_heel": "", "end": "1 1/2 in",
          "length": "", "k_brace": 1.0, "plate_thickness": "", "plate_width": "3 in",
          "plate_before": "6 in", "plate_beyond": "7 in", "plate_weld": "1/4 in",
          "lap_thickness": "3/4 in", "lap_width": "7 in", "lap_free": "2 1/2 in"}
_GUSSET = {"thickness": "5/8 in", "length": "16 in", "height": "14 in", "edge": "1 1/4 in",
           "side": "1 1/4 in", "clip": "3/4 in", "k": 0.65, "to_beam": "weld",
           "beam_weld": "5/16 in", "beam_rows": 4, "beam_start": "8 in", "beam_gap": "1/2 in",
           "column_weld": "5/16 in", "through": False, "to_column": True,
           "setback": "1/2 in", "rows": 3,
           "bottom": "3 in", "transfer": 0.0, "work_x": "", "work_y": ""}
_BOLTS = {"bolt_diameter": "7/8 in", "bolt_grade": "ASTM F3125 Gr. A325",
          "bolt_threads": "X", "hole": "STD", "spacing": "3 in", "lev": "1 1/2 in"}
_LINK = {"thickness": "1/2 in", "a": "3 in", "leh": "1 3/4 in", "lines": 1,
         "line_gage": "3 in", "weld": "5/16 in", "gage": "5 1/2 in",
         "outstanding_leg": "4 in"}
_BEAM_ANGLES = {"thickness": "1/2 in", "a": "2 1/2 in", "leh": "1 1/2 in", "gage": "5 in",
                "outstanding_leg": "4 in"}
_BEAM_LINK = {"rows": 4, "setback": "1/2 in", "plate_thickness": "1 in", "plate_weld": "3/8 in",
              "through": False}

BASE: dict[str, Any] = {
    "type": TYPE, "name": "Arriostres", "configuration": "plates", "beam_joint": "plate",
    "support": "flange", "beam": "W18X50", "beam_grade": "ASTM A992", "column": "W12X96",
    "column_grade": "ASTM A992", "column_turned": False, "column_end_distance": "",
    "column_near_end": False, "web_backed": False, "eta": "",
    "curves": True, "seismic": {"system": "", "clearance": "linear", "clear_length": ""},
    "plate_grade": "ASTM A572 Gr. 50", "electrode": "E70XX",
    "upper": dict(_BRACE), "upper_gusset": dict(_GUSSET),
    "lower": {**_BRACE, "use": False}, "lower_gusset": dict(_GUSSET),
    "bolts": dict(_BOLTS), "gusset_link": dict(_LINK),
    "beam_link": {**_LINK, **_BEAM_LINK}, "beam_angles": dict(_BEAM_ANGLES),
    "cases": [{"name": "D", "type": "D", "P1": "-40 kN", "V": "45 kN", "Nc": "600 kN"},
              {"name": "L", "type": "L", "P1": "-30 kN", "V": "60 kN", "Nc": "400 kN"},
              {"name": "W", "type": "W", "P1": "300 kN", "N": "-60 kN", "Vc": "20 kN"}],
    "combinations": {"methods": ["LRFD"]},
}
_ANGLE_LINK = {**_LINK, "a": "2 1/2 in", "leh": "1 1/2 in"}
_TWO_CASES = [
    {"name": "D", "type": "D", "P1": "-40 kN", "P2": "-50 kN", "V": "45 kN", "Nc": "600 kN"},
    {"name": "L", "type": "L", "P1": "-30 kN", "P2": "-40 kN", "V": "60 kN", "Nc": "400 kN"},
    {"name": "W", "type": "W", "P1": "250 kN", "P2": "-280 kN", "N": "-60 kN",
     "Vc": "20 kN"}]

TEMPLATES: dict[str, dict[str, Any]] = {
    "bracing_angles": {
        "beam_joint": "angles",
        "lower": {**_BRACE, "use": True}, "gusset_link": dict(_ANGLE_LINK),
        "beam_link": {**_ANGLE_LINK, **_BEAM_LINK}, "cases": _TWO_CASES},
    "bracing_welded": {
        "beam_joint": "cjp", "lower": {**_BRACE, "use": True},
        "upper_gusset": {**_GUSSET, "setback": "0 in"},
        "lower_gusset": {**_GUSSET, "setback": "0 in"},
        "cases": [{**c, "M": m} for c, m in
                  zip(_TWO_CASES, ("25 kN·m", "30 kN·m", "40 kN·m"), strict=True)]},
    "bracing_web": {
        "beam_joint": "angles", "gusset_link": dict(_ANGLE_LINK),
        "beam_link": {**_ANGLE_LINK, **_BEAM_LINK}},
    **bracing_hss.templates(_BRACE, _GUSSET, _LINK, _BEAM_LINK),
}
"""What each type of the dialog changes in :data:`BASE`: a new connection that passes."""


def new_connection(name: str = "", kind: str = "bracing_plates") -> dict[str, Any]:
    kind = kind if kind in KINDS else "bracing_plates"
    data = copy.deepcopy(BASE)
    data.update(copy.deepcopy(TEMPLATES.get(kind, {})))
    data["configuration"], data["support"] = KINDS[kind]
    if name:
        data["name"] = name
    return data


def on_web(data: Mapping[str, Any]) -> bool:
    return str(data.get("support") or "flange") == "web"


def on_hss(data: Mapping[str, Any]) -> bool:
    """Whether the column is an HSS."""
    return str(data.get("support") or "") == "hss"


def kind_of(data: Mapping[str, Any]) -> str:
    """Key of the Agregar conexión dialog (and of its icon) of an entry."""
    if on_hss(data):
        through = any(used(data, role) and (data.get(f"{role}_gusset") or {}).get("through")
                      for role in ROLES)
        return "bracing_hss_through" if through else "bracing_hss"
    if on_web(data):
        return "bracing_web"
    config = str(data.get("configuration") or "")
    return f"bracing_{config}" if config in CONFIGURATIONS else "bracing_plates"


def used(data: Mapping[str, Any], role: str) -> bool:
    """Whether the entry has the brace of ``role``."""
    return bool((data.get(role) or {}).get("use"))


def system(data: Mapping[str, Any]) -> str:
    """``OCBF``, ``SCBF`` or empty: no seismic design."""
    return str((data.get("seismic") or {}).get("system") or "")


def must_rotate(data: Mapping[str, Any]) -> bool:
    """Whether the beam connection has to turn 0.025 rad (AISC 341-22 F2.6b(a))."""
    return system(data) == "SCBF" and data.get("beam_joint") != "cjp"


def curve_keys(data: Mapping[str, Any], conn: BeamColumnBrace) -> list[str]:
    """Curves that "Resolver" adds (:func:`openfemconex.ar_curves.curve_keys`). The two
    moment-rotation curves of a joint that must turn are always solved."""
    from openfemconex import ar_curves

    keys = ar_curves.curve_keys(conn) if data.get("curves", True) else []
    return [k for k in keys if k != ar_curves.MOMENT] + list(ar_curves.ROTATION_KEYS) \
        if must_rotate(data) else keys


def used_keys(data: Mapping[str, Any]) -> tuple[str, ...]:
    """The load columns that apply to the entry."""
    skip = {key for key, role in zip(("P1", "P2"), ROLES, strict=True) if not used(data, role)}
    if data.get("beam_joint") != "cjp":
        skip.add("M")
    if not on_hss(data):
        skip.add("Mc")
    return tuple(k for k in CASE_KEYS if k not in skip)


# -- model ------------------------------------------------------------------------------
def _steel(grade: str, what: str) -> SteelGrade:
    if grade not in STEELS:
        raise ValueError(f"acero desconocido para {what}: {grade}")
    return STEELS[grade]


def _int(block: Mapping[str, Any], key: str, label: str, low: int = 1) -> int:
    value = block.get(key)
    n = int(value) if value not in (None, "") else low
    if n < low:
        raise ValueError(f"{label} debe ser al menos {low}")
    return n


def _number(block: Mapping[str, Any], key: str, default: float, label: str) -> float:
    text = _text(block.get(key))
    if not text:
        return default
    try:
        return float(text)
    except ValueError as exc:
        raise ValueError(f"{label} no es un número: {text}") from exc


def _positive(value: float, label: str) -> float:
    if value <= 0:
        raise ValueError(f"{label} debe ser mayor que cero")
    return value


def _bolt(b: Mapping[str, Any], r: _Reader, label: str) -> BoltSpec:
    grade = b.get("bolt_grade") or "ASTM F3125 Gr. A325"
    if grade not in BOLTS:
        raise ValueError(f"grado de perno desconocido: {grade}")
    hole = HOLES.get(str(b.get("hole") or "STD"))
    if hole is None:
        raise ValueError(f"tipo de agujero desconocido: {b.get('hole')}")
    d = _positive(r.need(b, "bolt_diameter", label), "el diámetro de los pernos")
    return BoltSpec(diameter=d, grade=grade, threads=Threads(b.get("bolt_threads") or "N"),
                    hole=hole)


ROLE_NAMES = {"upper": "arriostre superior", "lower": "arriostre inferior"}


def default_grade(section) -> str:
    """Steel of a brace whose ``grade`` is empty."""
    if section.kind is BraceKind.W:
        return "ASTM A572 Gr. 50" if own_sections.used({"w": section.label}) else "ASTM A992"
    if section.kind is not BraceKind.HSS:
        return "ASTM A572 Gr. 50"
    if section.label.upper().startswith("P"):
        return "ASTM A53 Gr. B" if "ASTM A53 Gr. B" in STEELS else "ASTM A500 Gr. C (round)"
    return "ASTM A500 Gr. C (round)" if section.round else "ASTM A500 Gr. C (rectangular)"


def _brace(data: Mapping[str, Any], role: str, r: _Reader) -> Brace:
    g, who = data.get(f"{role}_gusset") or {}, ROLE_NAMES[role]
    gusset = Gusset(
        _positive(r.need(g, "thickness", "el espesor de la cartela", Kind.THICKNESS),
                  "el espesor de la cartela"),
        r.need(g, "length", "el largo de la cartela en la viga"),
        r.need(g, "height", "el alto de la cartela en la columna"), plate_grade(data),
        edge=r.q(g.get("edge"), Kind.LENGTH, 32.0), side=r.q(g.get("side"), Kind.LENGTH, 32.0),
        clip=r.q(g.get("clip"), Kind.LENGTH, 0.0),
        k=_number(g, "k", 0.65, "el factor K de la cartela"))
    if min(gusset.length, gusset.height) <= gusset.clip:
        raise ValueError(f"la cartela del {who} es más corta que su recorte de esquina")
    return read_brace(data, data.get(role) or {}, gusset, role, who, r)


def plate_grade(data: Mapping[str, Any]) -> str:
    """Steel of the gussets, plates and angles of an entry."""
    grade = data.get("plate_grade") or "ASTM A572 Gr. 50"
    _steel(grade, "las cartelas")
    return grade


def read_brace(data: Mapping[str, Any], b: Mapping[str, Any], gusset: Gusset, face: str,
               who: str, r: _Reader) -> Brace:
    """The brace of the block ``b`` of an entry, called ``who`` in the messages."""
    T = Kind.THICKNESS
    kind = str(b.get("kind") or "hss")
    w = kind in W_KINDS
    if not w and kind not in SECTION_KINDS:
        raise ValueError(f"tipo de arriostre desconocido: {kind}")
    try:
        section = section_of(_text(b.get("section")).upper().replace(" ", ""),
                             "hss" if kind in HSS_KINDS else "w" if w else kind)
    except Exception as exc:
        raise ValueError(f"perfil no válido para el {who}: {b.get('section')}"
                         f"{own_sections.why(b.get('section'))}") from exc
    grade = _text(b.get("grade")) or default_grade(section)
    _steel(grade, f"el {who}")
    angle = _number(b, "angle", 45.0, "el ángulo del arriostre")
    if not 15.0 <= angle <= 75.0:
        raise ValueError("el ángulo del arriostre con la horizontal debe estar entre 15° y 75°")
    plates = gusset.grade
    tip = _positive(r.need(b, "tip", "la distancia del punto de trabajo a la punta del "
                                     "arriostre"), "la distancia a la punta del arriostre")
    bolts = lap = w_end = None
    if w:
        w_end = bracing_w.read_end(b, _bolt(b, r, "el diámetro de los pernos del arriostre"),
                                   plates, who, r)
    weld = weld_length = slot = 0.0
    if kind in HSS_KINDS:
        weld = _positive(r.need(b, "weld", "el filete del arriostre", T),
                         "el filete del arriostre")
        weld_length = _positive(r.need(b, "weld_length", "el largo del filete del arriostre"),
                                "el largo del filete del arriostre")
        slot = r.q(b.get("slot_gap"), Kind.LENGTH, 0.0)
    if kind == "hss_bolted":
        what = f"la placa del HSS del {who}"
        lap = LapPlate(*(_positive(r.need(b, key, f"{label} de {what}", quantity),
                                   f"{label} de {what}") for key, label, quantity in (
                             ("lap_thickness", "el espesor", T),
                             ("lap_width", "el ancho", Kind.LENGTH),
                             ("lap_free", "la distancia del último perno al tubo", Kind.LENGTH))),
                       plates)
    if kind != "hss" and not w:
        lines = _int(b, "lines", "las líneas de pernos del arriostre")
        if lines > 2:
            raise ValueError("el arriostre empernado lleva 1 o 2 líneas de pernos")
        bolts = BraceBolts(
            _bolt(b, r, "el diámetro de los pernos del arriostre"),
            _int(b, "rows", "los pernos por línea del arriostre", 2), lines,
            r.need(b, "pitch", "el paso de los pernos del arriostre"),
            r.need(b, "gage", "la separación entre líneas del arriostre") if lines > 1 else 0.0,
            r.q(b.get("gage_heel"), Kind.LENGTH, 0.0),
            r.need(b, "end", "la distancia del primer perno al extremo del arriostre"))
    return Brace(face, angle, section, gusset, tip, grade=grade, weld=weld,
                 weld_length=weld_length, slot_gap=slot, bolts=bolts,
                 electrode=data.get("electrode") or "E70XX", name=_text(b.get("name")),
                 length=r.q(b.get("length"), Kind.LENGTH, 0.0),
                 k=_positive(_number(b, "k_brace", 1.0, "el factor K del arriostre"),
                             "el factor K del arriostre"),
                 reinforcement=_reinforcement(b, plates, section, who, r)
                 if not w or bracing_w.reinforced(b) else None,
                 lap=lap, w_end=w_end)


def _reinforcement(b: Mapping[str, Any], grade: str, section, who: str,
                   r: _Reader) -> Reinforcement | None:
    """Plates on the net section of the brace; none without their thickness."""
    if not _text(b.get("plate_thickness")):
        return None
    what = f"las placas de refuerzo del {who}"
    T = Kind.THICKNESS

    def need(key: str, label: str, kind: Kind = Kind.LENGTH) -> float:
        return _positive(r.need(b, key, f"{label} de {what}", kind), f"{label} de {what}")

    out = Reinforcement(
        need("plate_thickness", "el espesor", T), need("plate_width", "el ancho"),
        # those of a W start at its end, wherever it is
        0.0 if section.kind is BraceKind.W else need("plate_before", "el largo hacia la cartela"),
        need("plate_beyond", "el largo hacia el arriostre"), grade,
        need("plate_weld", "el filete", T))
    if section.round and out.width >= section.height:
        raise ValueError(f"{what} deben ser más angostas que el tubo redondo")
    return out


def _link(data: Mapping[str, Any], block: str, style: str, rows: int, r: _Reader,
          what: str) -> ShearConnection:
    """Single plates or double angles of ``block``. The thickness and steel of the
    connected web and of the support are set by the engine."""
    e, b = data.get(block) or {}, data.get("bolts") or {}
    bolt = _bolt(b, r, "el diámetro de los pernos")
    s = r.need(b, "spacing", "la separación de los pernos")
    lev = r.need(b, "lev", "la distancia vertical al borde")
    t = _positive(r.need(e, "thickness", f"el espesor de {what}", Kind.THICKNESS),
                  f"el espesor de {what}")
    a = _positive(r.need(e, "a", f"la distancia de la columna a los pernos de {what}"),
                  f"la distancia de la columna a los pernos de {what}")
    leh = r.need(e, "leh", f"la distancia horizontal al borde de {what}")
    length = (rows - 1) * s + 2 * lev
    if style == "angles":
        steel = _steel(data.get("plate_grade") or "ASTM A572 Gr. 50", what)
        gage = r.need(e, "gage", f"el gramil en la columna de {what}")
        leg = r.need(e, "outstanding_leg", f"el ala a la columna de {what}")
        # half the gage less half the (thinnest) web leaves the edge of the leg
        edge = leg - gage / 2
        conn = ShearConnection(ShearType.DOUBLE_ANGLE, DoubleAngle(
            bolt, rows, s, length, t, lev, leh, edge, steel.Fy, steel.Fu, 1.0, 1.0, 1.0, 1.0),
            gage=gage, outstanding_leg=leg, beam_bolt_line=a)
    else:
        steel = _steel(data.get("plate_grade") or "ASTM A572 Gr. 50", what)
        weld = _positive(r.need(e, "weld", f"el filete de {what}", Kind.THICKNESS),
                         f"el filete de {what}")
        lines = _int(e, "lines", f"las líneas de pernos de {what}")
        common = (bolt, rows, s, length, t, lev, leh, a, steel.Fy, steel.Fu, 1.0, 1.0, weld,
                  1.0, 1.0)
        if lines == 1 and a <= CONVENTIONAL_A + 1e-6:
            conn = ShearConnection(ShearType.SINGLE_PLATE, SinglePlate(*common))
        else:
            gage = r.need(e, "line_gage", f"la separación entre líneas de {what}") \
                if lines > 1 else 0.0
            conn = ShearConnection(ShearType.EXTENDED_SINGLE_PLATE, ExtendedSinglePlate(
                *common, lines=lines, gage=gage))
    validate_shear_connection(conn)
    return conn


def _beam_angles(data: Mapping[str, Any], g: Mapping[str, Any], who: str,
                 r: _Reader) -> GussetAngles:
    """Angles of a gusset on the beam flange, with the bolts of ``bolts``."""
    rows = _int(g, "beam_rows", f"los pernos de la cartela del {who} a la viga", 2)
    link = _link(data, "beam_angles", "angles", rows, r, "los ángulos de la cartela a la viga")
    return GussetAngles(link, r.need(g, "beam_start", "la distancia de la columna a los ángulos "
                                                      "de la viga"),
                        _positive(r.need(g, "beam_gap", "la holgura de la cartela sobre la viga"),
                                  "la holgura de la cartela sobre la viga"))


def _moment(data: Mapping[str, Any], beam, column, r: _Reader, rows: int) -> MomentConnection:
    e, b = data.get("beam_link") or {}, data.get("bolts") or {}
    steel = _steel(data.get("plate_grade") or "ASTM A572 Gr. 50", "la placa del alma")
    s = r.need(b, "spacing", "la separación de los pernos")
    lev = r.need(b, "lev", "la distancia vertical al borde")
    web = WebPlate(_bolt(b, r, "el diámetro de los pernos"), rows, s, (rows - 1) * s + 2 * lev,
                   r.need(e, "thickness", "el espesor de la placa del alma", Kind.THICKNESS),
                   lev, r.need(e, "leh", "la distancia horizontal al borde de la placa del alma"),
                   r.need(e, "weld", "el filete de la placa del alma", Kind.THICKNESS),
                   steel.Fy, steel.Fu)
    plate = None
    if on_web(data):
        # connection plates between the column flanges, level with the beam flanges
        plate = FlangePlate(0.0, r.need(e, "plate_thickness", "el espesor de las placas de "
                                        "conexión", Kind.THICKNESS),
                            r.need(e, "plate_weld", "el filete de las placas de conexión",
                                   Kind.THICKNESS), 0.0)
    Sx = 2 * _inertia(beam) / beam.d
    return MomentConnection(FlangeDetail.WELDED_FLANGE, beam, Sx, column, web, steel.Fy,
                            steel.Fu, plate, plate, FEXX=_fexx(data),
                            support=ColumnFace.WEB if on_web(data) else ColumnFace.FLANGE,
                            column_near_end=bool(data.get("column_near_end")))


def _inertia(s) -> float:
    return (s.bf * s.d**3 - (s.bf - s.tw) * (s.d - 2 * s.tf) ** 3) / 12


def _fexx(data: Mapping[str, Any]) -> float:
    name = data.get("electrode") or "E70XX"
    if name not in ELECTRODES:
        raise ValueError(f"electrodo desconocido: {name}")
    return ELECTRODES[name].FEXX


def _side(data: Mapping[str, Any], role: str, r: _Reader) -> GussetSide:
    g = data.get(f"{role}_gusset") or {}
    who = ROLE_NAMES[role]
    config = str(data.get("configuration") or "plates")
    brace = _brace(data, role, r)
    link: GussetShear | GussetWeld | None = None
    setback = r.q(g.get("setback"), Kind.LENGTH, 0.0)
    if not g.get("to_column", True):
        pass
    elif config == "welded":
        link = GussetWeld(_positive(r.need(g, "column_weld", "el filete de la cartela a la "
                                                             "columna", Kind.THICKNESS),
                                    "el filete de la cartela a la columna"),
                          through=on_hss(data) and bool(g.get("through")))
        setback = 0.0
    else:
        rows = _int(g, "rows", f"las filas de pernos de la cartela del {who}", 2)
        link = GussetShear(_link(data, "gusset_link", config, rows, r,
                                 "los ángulos de las cartelas" if config == "angles"
                                 else "las placas de las cartelas"),
                           r.need(g, "bottom", "la distancia de la viga a la placa o ángulos"))
    work = None
    if _text(g.get("work_x")) or _text(g.get("work_y")):
        work = (r.need(g, "work_x", "la x del punto de trabajo"),
                r.need(g, "work_y", "la y del punto de trabajo"))
    transfer = _number(g, "transfer", 0.0, "la fracción de V_b que pasa a la columna")
    to_beam = str(g.get("to_beam") or "weld")
    if to_beam not in TO_BEAM:
        raise ValueError(f"unión de la cartela a la viga desconocida: {to_beam}")
    if to_beam == "angles":
        return GussetSide(brace, 0.0, link, setback, transfer, work,
                          _beam_angles(data, g, who, r))
    weld = _positive(r.need(g, "beam_weld", "el filete de la cartela a la viga", Kind.THICKNESS),
                     "el filete de la cartela a la viga")
    return GussetSide(brace, weld, link, setback, transfer, work)


def build(data: Mapping[str, Any], units: UnitSystem) -> BeamColumnBrace:
    """The OpenConex model of a project entry."""
    r = _Reader(units)
    config = str(data.get("configuration") or "plates")
    if config not in CONFIGURATIONS:
        raise ValueError(f"configuración desconocida: {config}")
    joint = str(data.get("beam_joint") or "plate")
    if joint not in BEAM_JOINTS:
        raise ValueError(f"unión de la viga desconocida: {joint}")
    if not any(used(data, role) for role in ROLES):
        raise ValueError("la conexión necesita al menos un arriostre: superior o inferior")
    _fexx(data)
    beam = _shape(_text(data.get("beam")).upper(), data.get("beam_grade") or "ASTM A992",
                  "viga")[1]
    hss = on_hss(data)
    if hss:
        bracing_hss.require(config, joint)
        column = bracing_hss.column(data)
    else:
        column = _shape(_text(data.get("column")).upper(),
                        data.get("column_grade") or "ASTM A992", "columna")[1]
    e = data.get("beam_link") or {}
    rows = _int(e, "rows", "las filas de pernos de la viga", 2)
    connection: ShearConnection | MomentConnection
    if joint == "cjp":
        connection = _moment(data, beam, column, r, rows)
        setback = 0.0
    else:
        connection = _link(data, "beam_link", joint, rows, r,
                           "los ángulos de la viga" if joint == "angles" else
                           "la placa de la viga")
        if hss:
            connection = bracing_hss.beam_plate(connection, column, bool(e.get("through")),
                                                _fexx(data))
        setback = r.q(e.get("setback"), Kind.LENGTH, 0.0)
    eta = _number(data, "eta", -1.0, "η")
    if eta > 1.0:
        raise ValueError("η debe estar entre 0 y 1")
    sides = {role: _side(data, role, r) for role in ROLES if used(data, role)}
    try:
        conn = BeamColumnBrace(
            beam, column, connection, sides.get("upper"), sides.get("lower"),
            support="hss" if hss else "web" if on_web(data) else "flange",
            beam_setback=setback,
            column_near_end=not hss and bool(data.get("column_near_end")),
            column_end=bracing_hss.column_end(data, r) if hss else None,
            web_backed=on_web(data) and bool(data.get("web_backed")),
            eta=eta if eta >= 0 else None)
        joint_forces(conn, BracingForces(1.0, 1.0))
        if on_web(data) and joint == "cjp" and any(
                s.beam_angles is not None and conn.ec + s.beam_angles.start < beam_start(conn)
                for s in sides.values()):
            raise ValueError("los ángulos de la cartela sobre la viga deben empezar después del "
                             "extremo de la viga, fuera de las alas de la columna")
    except ZeroDivisionError as exc:
        raise ValueError("la geometría de la cartela no permite repartir la fuerza del "
                         "arriostre") from exc
    except ValueError as exc:
        raise ValueError(_spanish(str(exc))) from exc
    return conn


_SPANISH = (
    ("the angles start before the end of the beam",
     "los ángulos de la cartela sobre la viga empiezan antes del extremo de la viga"),
    ("a gusset welded only to the beam at a column flange",
     "una cartela unida solo a la viga, en el ala de la columna, necesita la viga con alas "
     "CJP (caso especial 3 de la Parte 13 del Manual)"),
    ("the transfer must be between 0 and 1",
     "la fracción de V_b que pasa a la columna debe estar entre 0 y 1"),
    ("the connection to the column starts beyond the beam flange",
     "la placa o los ángulos de la cartela empiezan dentro de la viga: use una distancia "
     "positiva"),
    ("a gusset without connection to the column has no Special Case 2",
     "una cartela sin unión a la columna no admite pasar parte de V_b a la columna"),
    ("at an HSS column it is welded to the column",
     "en una columna HSS la cartela va soldada a la columna"),
)


def _spanish(message: str) -> str:
    return next((text for key, text in _SPANISH if key in message), message)


# -- seismic design ----------------------------------------------------------------------
SYSTEMS = {"OCBF": "pórtico arriostrado concéntrico ordinario, OCBF (§F1)",
           "SCBF": "pórtico arriostrado concéntrico especial, SCBF (§F2)"}
CLEARANCES = {"linear": "Lineal, 2t", "elliptical": "Elíptica, 8t"}
SEISMIC_COMBO = "AISC 341-22"
"""Name of the block of the seismic requirements in the checks table."""


def seismic_frame(data: Mapping[str, Any], units: UnitSystem) -> SeismicFrame | None:
    """Seismic data of the entry; None without seismic design."""
    name = system(data)
    if not name:
        return None
    s = data.get("seismic") or {}
    if name not in SYSTEMS:
        raise ValueError(f"sistema sísmico desconocido: {name}")
    if name == "SCBF" and on_hss(data):
        raise ValueError(bracing_hss.NO_SCBF)
    clearance = str(s.get("clearance") or "linear")
    if clearance not in CLEARANCES:
        raise ValueError(f"holgura de la cartela desconocida: {clearance}")
    length = 0.0
    if name == "SCBF" and data.get("beam_joint") == "cjp" and not on_web(data):
        length = _positive(_Reader(units).need(s, "clear_length", "la luz libre de la viga"),
                           "la luz libre de la viga")
    return SeismicFrame(BracedFrame(name), Clearance(clearance), length)


# -- combinations and checks -------------------------------------------------------------
def _kind(key: str) -> Kind:
    return Kind.MOMENT if key in ("M", "Mc") else Kind.FORCE


@dataclass
class Combination:
    name: str
    method: Method = Method.LRFD
    values: dict[str, float] = field(default_factory=dict)
    """Factored forces by ``CASE_KEYS``."""
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""
    base: str = ""
    """Capacity design (AISC 341-22): the combination of the load cases it replaces."""
    post: bool = False
    """Analysis (b) of F2.3: the braces in compression at their post-buckling strength."""

    @property
    def capacity(self) -> bool:
        """The brace forces are those of capacity design."""
        return bool(self.base)

    def forces(self) -> BracingForces:
        v = {k: self.values.get(k, 0.0) for k in CASE_KEYS}
        return BracingForces(upper=v["P1"], lower=v["P2"], R_beam=v["V"], N_beam=v["N"],
                             M_beam=v["M"], column_shear=v["Vc"], column_axial=v["Nc"],
                             column_moment=v["Mc"])

    def any_load(self) -> bool:
        return any(self.values.values())


@dataclass
class ComboResult(CheckSet):
    """One combination: the verdict rule of :mod:`openfemconex.verdict`."""

    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results of this combination, when solved."""


@dataclass
class BracingResults:
    combos: list[ComboResult]
    detailing: list[CheckResult] = field(default_factory=list)
    """Bolt spacing and edges, fillet sizes and geometry."""
    curves: list = field(default_factory=list)
    """Curves (``ar_curves.ARCurve``), once solved."""
    requirements: list[CheckResult] = field(default_factory=list)
    """AISC 341-22 requirements that do not depend on the loads."""
    rotation: bool = False
    """The joint has to turn 0.025 rad (:func:`must_rotate`)."""

    @property
    def seismic(self) -> list[CheckResult]:
        """The requirements and, once solved, the rotation reached by the curves."""
        from openfemconex.ar_curves import rotation_checks

        return self.requirements + (rotation_checks(self.curves) if self.rotation else [])

    @property
    def ok(self) -> bool:
        return all(r.ok for r in self.combos) and passes(self.detailing) \
            and passes(self.seismic)

    def all_checks(self) -> list[CheckResult]:
        return [c for r in self.combos for c in r.all_checks] + self.detailing + self.seismic


def case_values(data: Mapping[str, Any], units: UnitSystem) -> dict[str, dict[str, float]]:
    """Forces of each load case, in N and N·mm (0 in the columns that do not apply)."""
    r = _Reader(units)
    keys = used_keys(data)
    return {_text(c.get("name")): {k: r.q(c.get(k), _kind(k), 0.0) if k in keys else 0.0
                                   for k in CASE_KEYS}
            for c in data.get("cases") or []}


def combinations(data: Mapping[str, Any], units: UnitSystem,
                 conn: BeamColumnBrace | None = None) -> list[Combination]:
    """Factored forces of every combination of the load cases. With seismic design, the
    ones with the overstrength seismic load are replaced by those of capacity design
    (:func:`_capacity`)."""
    from openfemconex.load_cases import factored, load_combinations

    values = case_values(data, units)
    frame = seismic_frame(data, units)
    combos = load_combinations(data.get("cases") or [], data.get("combinations"), METHODS)
    strong: list[str] = []
    if frame is not None:
        seismic = [c for c in combos if c.seismic]
        strong = [c.name for c in seismic if c.overstrength]
        if not strong and frame.system is BracedFrame.SCBF:
            strong = [c.name for c in seismic]
        if not strong:
            raise ValueError("el diseño sísmico necesita combinaciones con sismo: agregue un "
                             "caso de tipo E y, en OCBF, las combinaciones con "
                             "sobrerresistencia (Ω0)")
        conn = conn or build(data, units)
    quakes = {_text(c.get("name")) for c in data.get("cases") or [] if c.get("type") == "E"}
    out = []
    for combo in combos:
        f = factored(combo, values)
        c = Combination(combo.name, combo.method, {k: f.get(k, 0.0) for k in CASE_KEYS},
                        factors=dict(combo.factors), source=combo.source)
        if combo.name in strong and frame is not None and conn is not None:
            quake = {k: sum(q * values[n][k] for n, q in combo.factors.items() if n in quakes)
                     for k in ("P1", "P2")}
            out += _capacity(conn, frame, c, quake)
        else:
            out.append(c)
    return out


def _capacity(conn: BeamColumnBrace, frame: SeismicFrame, c: Combination,
              quake: Mapping[str, float]) -> list[Combination]:
    """The capacity-design combinations of ``c``: one for an OCBF, with the brace forces
    limited to the expected strengths; the two analyses of F2.3 for an SCBF, each brace
    in the sense of its earthquake force."""
    signs = {role: quake[k] or c.values[k] for role, k in zip(ROLES, ("P1", "P2"), strict=True)}
    special = frame.system is BracedFrame.SCBF
    out = []
    for post, name in ((False, "SCBF-a"), (True, "SCBF-b")) if special else ((False, ""),):
        f = capacity_forces(conn, frame, c.forces(), signs, post, c.method)
        values = {**c.values, "P1": f.upper, "P2": f.lower, "N": f.N_beam}
        clause = f"{SEISMIC_COMBO} " + (f"F2.3({name[-1]})" if special else "F1.6a")
        out.append(Combination(f"{c.name} {name}".strip(), c.method, values, dict(c.factors),
                               f"{c.source}; {clause}" if c.source else clause, c.name, post))
    return out


def check(conn: BeamColumnBrace, c: Combination,
          frame: SeismicFrame | None = None) -> list[CheckResult]:
    """Limit states of one combination, without the checks of :func:`layout`."""
    if c.capacity and frame is not None:
        found = check_seismic_bracing(conn, frame, c.forces(), c.method, c.name, c.post)
    else:
        found = check_bracing(conn, c.forces(), c.method, c.name)
    return [r for r in found if r.combo]


def requirements(conn: BeamColumnBrace, frame: SeismicFrame | None,
                 combos: list[Combination]) -> list[CheckResult]:
    """AISC 341-22 requirements that do not depend on the loads, with the method of the
    capacity-design combinations (LRFD when both are used)."""
    if frame is None:
        return []
    methods = {c.method for c in combos if c.capacity}
    method = Method.ASD if methods == {Method.ASD} else Method.LRFD
    return [r.model_copy(update={"combo": SEISMIC_COMBO})
            for r in seismic_detailing(conn, frame, method)]


def layout(conn: BeamColumnBrace) -> list[CheckResult]:
    """Checks that do not depend on the loads: those of the engine and the fillet sizes,
    bolt spacing and clearances of the brace end, which come without a combination."""
    fixed = [r for r in check_bracing(conn, BracingForces(), combo=DETAIL_COMBO)
             if not r.combo]
    return [x.model_copy(update={"combo": DETAIL_COMBO})
            for x in fixed + detailing_checks(conn)]


def run(data: Mapping[str, Any], units: UnitSystem) -> BracingResults:
    """Analytic checks of every combination and the layout once."""
    conn, frame = build(data, units), seismic_frame(data, units)
    combos = combinations(data, units, conn)
    return BracingResults([ComboResult(c, check(conn, c, frame)) for c in combos],
                          layout(conn), requirements=requirements(conn, frame, combos),
                          rotation=must_rotate(data))


def summary(data: Mapping[str, Any]) -> str:
    """One line for the project tree."""
    config = str(data.get("configuration") or "")
    short = CONFIGURATIONS.get(config, ("?", "?"))[0]
    braces = [data.get(role) or {} for role in ROLES if used(data, role)]
    sections = [("2" if b.get("kind") == "double_angle" else "") + (_text(b.get("section"))
                or "?") for b in braces]
    if on_hss(data):
        return tr("{braces} en {beam} a la columna {column}, {short}",
                  braces=" + ".join(sections) or "?", beam=_text(data.get("beam")) or "?",
                  column=_text(data.get("column")) or "?",
                  short=tr("cartela pasante" if kind_of(data) == "bracing_hss_through" else
                           "cartela en la cara"))
    text = tr("{braces} en {beam} al alma de {column}, {short}" if on_web(data) else
              "{braces} en {beam} al ala de {column}, {short}",
              braces=" + ".join(sections) or "?", beam=_text(data.get("beam")) or "?",
              column=_text(data.get("column")) or "?", short=short)
    return text


# -- report ----------------------------------------------------------------------------
def _bolt_text(b: Mapping[str, Any]) -> str:
    threads = tr("rosca excluida" if b.get("bolt_threads") == "X" else "rosca incluida")
    return f"{b.get('bolt_diameter')} {b.get('bolt_grade')}, {threads}"


def brace_text(b: Mapping[str, Any], brace: Brace, g: Mapping[str, Any]) -> str:
    """The brace of the block ``b`` on the gusset of the block ``g``, for the report."""
    sec = brace.section
    double = "2" if sec.kind is BraceKind.DOUBLE_ANGLE else ""
    text = tr("{section}, {grade}, a {angle}° de la horizontal; punta a {tip} del punto de "
              "trabajo", section=double + sec.label, grade=brace.grade, angle=f"{brace.angle:g}",
              tip=b.get("tip"))
    if brace.lap is not None:
        text += tr("; placa de {t} × {b} soldada en su ranura con 4 filetes de {w} × {l}, el tubo "
                   "a {free} del último perno", t=b.get("lap_thickness"), b=b.get("lap_width"),
                   w=b.get("weld"), l=b.get("weld_length"), free=b.get("lap_free"))
    elif sec.kind is BraceKind.HSS:
        text += tr("; ranurado y soldado con 4 filetes de {w} × {l}", w=b.get("weld"),
                   l=b.get("weld_length"))
    if brace.w_end is not None:
        text += "; " + bracing_w.end_text(b, brace, _bolt_text(b))
    if brace.bolts is not None:
        bolts = brace.bolt_group
        text += tr("; {lines} × {rows} pernos de {bolt} a {pitch}", lines=bolts.lines,
                   rows=bolts.rows, bolt=_bolt_text(b), pitch=b.get("pitch"))
    if brace.reinforcement is not None and brace.w_end is not None:
        text += tr("; placas de refuerzo de {t} × {w} en la cara exterior de cada ala, desde el "
                   "extremo del arriostre hasta {l} después de su último perno, con filetes de "
                   "{f}", t=b.get("plate_thickness"), w=b.get("plate_width"),
                   l=b.get("plate_beyond"), f=b.get("plate_weld"))
    elif brace.reinforcement is not None:
        # past the welds, the slot runs as far as the gusset does
        lengths = [b.get("plate_before"), *([g.get("edge") or "32 mm"] if brace.slotted else []),
                   b.get("plate_beyond")]
        text += tr("; barras de refuerzo a 90° de la ranura de {t} × {w} × {l} con filetes de {f}"
                   if sec.round else "; placas de refuerzo de {t} × {w} × {l} con filetes de {f}",
                   t=b.get("plate_thickness"), w=b.get("plate_width"),
                   l=f"({' + '.join(map(str, lengths))})", f=b.get("plate_weld"))
    if brace.name:
        text = f"{brace.name}: {text}"
    return text


def _brace_rows(data: Mapping[str, Any], role: str, side: GussetSide) -> list[list[str]]:
    b, g = data[role], data[f"{role}_gusset"]
    brace = side.brace
    label = "Arriostre superior" if role == "upper" else "Arriostre inferior"
    gusset = "Cartela superior" if role == "upper" else "Cartela inferior"
    text = brace_text(b, brace, g)
    plate = tr("{t}, {grade}; {length} en la viga × {height} en la columna",
               t=g.get("thickness"), grade=brace.gusset.grade, length=g.get("length"),
               height=g.get("height"))
    if side.beam_angles is None:
        plate += tr("; filetes de {w} a la viga", w=g.get("beam_weld"))
    else:
        plate += tr("; {n} pernos a los ángulos de la viga, desde {start} de la columna y a {gap} "
                    "del ala", n=side.beam_angles.connection.element.rows,
                    start=g.get("beam_start"), gap=g.get("beam_gap"))
    if isinstance(side.column, GussetWeld):
        plate += tr("; pasante, con filetes de {w} a las dos caras de la columna"
                    if side.column.through else "; filetes de {w} a la columna",
                    w=g.get("column_weld"))
    elif side.column is None:
        plate += "; " + tr("sin unión a la columna (caso especial 3)")
    else:
        plate += tr("; {n} filas de pernos a la columna, a {setback} de su cara",
                    n=side.column.connection.element.rows, setback=g.get("setback") or "0")
    if side.transfer:
        plate += tr("; {f} de V_b pasa a la columna (caso especial 2)",
                    f=f"{100 * side.transfer:.0f} %")
    if side.work_point is not None:
        plate += tr("; punto de trabajo a {x} y {y} de la esquina (caso especial 1)",
                    x=g.get("work_x"), y=g.get("work_y"))
    return [[label, text], [gusset, plate]]


def _link_text(data: Mapping[str, Any], block: str, style: str, extended: bool) -> str:
    e, b = data.get(block) or {}, data.get("bolts") or {}
    if block == "beam_angles":
        return tr("ángulos dobles de {t}, ala a la viga {leg}, gramil {gage}; pernos de {bolt} a "
                  "{s}, a {a} del ala de la viga", t=e.get("thickness"),
                  leg=e.get("outstanding_leg"), gage=e.get("gage"), bolt=_bolt_text(b),
                  s=b.get("spacing"), a=e.get("a"))
    if style == "angles":
        text = tr("ángulos dobles de {t}, ala a la columna {leg}, gramil {gage}",
                  t=e.get("thickness"), leg=e.get("outstanding_leg"), gage=e.get("gage"))
    else:
        text = tr("placa simple extendida de {t}, filetes de {w}" if extended else
                  "placa simple de {t}, filetes de {w}", t=e.get("thickness"), w=e.get("weld"))
    return text + tr("; pernos de {bolt} a {s}, a {a} de la columna", bolt=_bolt_text(b),
                     s=b.get("spacing"), a=e.get("a"))


def _data_rows(data: Mapping[str, Any], conn: BeamColumnBrace) -> list[list[str]]:
    short, title = CONFIGURATIONS[str(data.get("configuration") or "plates")]
    if conn.on_hss:
        col = bracing_hss.column_text(data, conn)
    else:
        col = tr("{name}, {grade}; la unión llega al alma" if conn.on_web else
                 "{name}, {grade}; la unión llega al ala", name=conn.column.name,
                 grade=conn.column.grade)
    if conn.column_near_end:
        col += "; " + tr("la columna termina en la unión")
    if conn.web_backed:
        col += "; " + tr("con una unión igual del otro lado del alma")
    rows = [["Configuración", f"{short}: {tr(title)}"], ["Columna", col],
            ["Viga", f"{conn.beam.name}, {conn.beam.grade}"]]
    for role, side in conn.sides():
        rows += _brace_rows(data, role, side)

    def is_extended(c) -> bool:
        return isinstance(c, ShearConnection) and c.type is ShearType.EXTENDED_SINGLE_PLATE

    config = str(data.get("configuration") or "plates")
    linked = [s.column.connection for _, s in conn.sides() if isinstance(s.column, GussetShear)]
    if linked:
        rows.append(["Cartelas a la columna",
                     _link_text(data, "gusset_link", config, is_extended(linked[0]))])
    if any(s.beam_angles is not None for _, s in conn.sides()):
        rows.append(["Cartelas a la viga", _link_text(data, "beam_angles", "angles", False)])
    e = data.get("beam_link") or {}
    if isinstance(conn.beam_column, MomentConnection):
        text = tr("alas soldadas con CJP y placa de alma de {t} con {n} pernos de {bolt}",
                  t=e.get("thickness"), n=conn.beam_column.web.rows,
                  bolt=_bolt_text(data.get("bolts") or {}))
        if conn.on_web:
            text += tr("; placas de conexión de {t} con filetes de {w} entre las alas de la "
                       "columna", t=e.get("plate_thickness"), w=e.get("plate_weld"))
    else:
        text = tr("{n} filas, ", n=conn.beam_column.element.rows) + _link_text(
            data, "beam_link", str(data.get("beam_joint")), is_extended(conn.beam_column))
        if getattr(conn.beam_column.element, "through", False):
            text += tr("; la placa atraviesa la columna")
    rows.append(["Viga a la columna", text])
    return rows


def _seismic_blocks(data: Mapping[str, Any], conn: BeamColumnBrace, results: BracingResults,
                    units: UnitSystem) -> list:
    """The seismic design: system, expected strengths, capacity-design combinations and
    the requirements that do not depend on the loads."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block, _traces_block

    frame = seismic_frame(data, units)
    if frame is None:
        return []
    special = frame.system is BracedFrame.SCBF
    names = ", ".join(r.combo.name for r in results.combos if r.combo.capacity)
    text = tr("Diseño sísmico según AISC 341-22: {system}. Combinaciones con las fuerzas de "
              "capacidad de los arriostres, entre α_s (1.0 LRFD, 1.5 ASD): {names}. ",
              system=tr(SYSTEMS[frame.system.value]), names=names)
    text += tr("Cada arriostre llega a su resistencia esperada en el sentido del sismo; en el "
               "análisis (b), el que va a compresión queda en su resistencia después del pandeo. "
               if special else
               "La fuerza de cada arriostre se limita a su resistencia esperada. ")
    text += tr("La viga equilibra el cambio de fuerza de los arriostres: la fuerza horizontal que "
               "el nudo pasa a la columna es la de la combinación (interpretación del programa).")
    rows = []
    for role, side in conn.sides():
        cap = capacity(side.brace, frame.system, conn.library)
        F = Kind.FORCE
        rows.append(["Arriostre superior" if role == "upper" else "Arriostre inferior",
                     f"{cap.Ry:g}", f"{cap.Rt:g}", f"{cap.slenderness:.0f}" if cap.KL else "—",
                     fmt(cap.tension, F, units), fmt(cap.compression, F, units),
                     fmt(cap.post_buckling, F, units) if special else "—"])
    out: list = [("h2", "Diseño sísmico (AISC 341-22)"), ("p", text, ""),
                 ("table", ["Arriostre", "R_y", "R_t", "L_c/r", "Tracción esperada",
                            "Compresión esperada", "Después del pandeo"], rows,
                  {1, 2, 3, 4, 5, 6})]
    if any(not side.brace.length for _, side in conn.sides()):
        out.append(("p", "Sin el largo del arriostre, su compresión esperada se toma igual a la "
                         "fluencia y su esbeltez no se verifica.", "note"))
    if results.rotation and not any(".fem_rotation" in r.id for r in results.seismic):
        out.append(("p", "Falta comprobar el giro de 0.025 rad de la unión (§F2.6b(a)): resuelva "
                         "las curvas momento-giro con CalculiX.", "ng"))
    checks = results.seismic
    return [*out, _checks_block(checks, units), _traces_block(checks, units)]


def _loads_blocks(data: Mapping[str, Any], results: BracingResults, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    keys = used_keys(data)
    values = case_values(data, units)
    rows = [[name, str(c.get("type", "")), *[fmt(values[name][k], _kind(k), units)
                                              for k in keys]]
            for c in data.get("cases") or [] for name in [_text(c.get("name"))]]
    combos = [[r.combo.name, r.combo.method.value,
               combination_text(r.combo.factors) if r.combo.factors else "—",
               *[fmt(r.combo.values.get(k, 0.0), _kind(k), units) for k in keys]]
              for r in results.combos]
    text = ("P1 y P2 son las fuerzas de los arriostres superior e inferior (tracción "
            "positiva); V la reacción de la viga en su extremo (hacia arriba sobre la viga), N "
            "la fuerza axial de la viga más allá de las cartelas (tracción positiva), M el "
            "momento de la viga (solo con alas CJP; positivo con el ala superior en tracción), "
            "y Vc y Nc el cortante y la fuerza axial de la columna en la unión.")
    if on_hss(data):
        text = tr(text) + " " + tr("Nc es positiva en compresión y Mc es el momento de la "
                                   "columna que comprime la cara de la unión: los dos bajan "
                                   "la resistencia de esa pared (Q_f).")
    return [("h2", "Cargas"), ("p", text, ""),
            ("table", ["Caso", "Tipo", *keys], rows, set()),
            ("table", ["Combinación", "Método", "Factores", *keys], combos, set())]


def interface_table(conn: BeamColumnBrace, c: Combination, units: UnitSystem) -> tuple:
    """Table with the forces on every edge of the gussets and on the beam connection."""
    from openconex.report.builder import fmt

    jf = joint_forces(conn, c.forces())
    F, M = Kind.FORCE, Kind.MOMENT
    rows = []
    for role, side in conn.sides():
        u = jf.interfaces[role]
        name = tr("Cartela superior" if role == "upper" else "Cartela inferior")
        rows.append([f"{name} — {tr('a la viga')}", fmt(u["Hb"], F, units),
                     fmt(u["Vb"], F, units), fmt(u["Mb"], M, units)])
        if side.column is not None:
            rows.append([f"{name} — {tr('a la columna')}", fmt(u["Vc"], F, units),
                         fmt(u["Hc"], F, units), fmt(u["Mc"], M, units)])
    rows.append(["Viga a la columna", fmt(jf.V, F, units), fmt(jf.T, F, units),
                 fmt(jf.M, M, units)])
    return ("table", ["Borde", "Cortante", "Fuerza normal (tracción +)", "Momento"], rows, set())


EDGES = {
    "upper": (("Hb", "Cartela superior a la viga: cortante H_b"),
              ("Vb", "Cartela superior a la viga: normal V_b"),
              ("Mb", "Cartela superior a la viga: momento M_b"),
              ("Vc", "Cartela superior a la columna: cortante V_c"),
              ("Hc", "Cartela superior a la columna: normal H_c"),
              ("Mc", "Cartela superior a la columna: momento M_c")),
    "lower": (("Hb", "Cartela inferior a la viga: cortante H_b"),
              ("Vb", "Cartela inferior a la viga: normal V_b"),
              ("Mb", "Cartela inferior a la viga: momento M_b"),
              ("Vc", "Cartela inferior a la columna: cortante V_c"),
              ("Hc", "Cartela inferior a la columna: normal H_c"),
              ("Mc", "Cartela inferior a la columna: momento M_c")),
    "beam": (("V", "Viga a la columna: cortante V"), ("T", "Viga a la columna: normal T"),
             ("M", "Viga a la columna: momento M")),
}
"""Rows of the table that compares the uniform force method with the FEM."""


def _fem_blocks(conn: BeamColumnBrace, combo: Combination, side, units: UnitSystem,
                figures: Mapping[str, Any], figure_base: str) -> list:
    """Results, figures and checks of the CalculiX model of one combination."""
    from openconex.report.builder import fmt

    from openfemconex.ar_fem import interface_comparison
    from openfemconex.report import _checks_block

    r = side.results
    F, M = Kind.FORCE, Kind.MOMENT
    out: list = [("h3", "Modelo CalculiX")]
    if not r.converged:
        out.append(("p", tr("El análisis no convergió: llegó al {pct} % de la carga. Los "
                            "resultados son los del último incremento resuelto.",
                            pct=f"{100 * r.fraction:.0f}"), "ng"))
    titles = {(edge, key): text for edge, rows in EDGES.items() for key, text in rows}
    rows = [[titles[edge, key], fmt(ufm, M if key[0] == "M" else F, units),
             fmt(fem, M if key[0] == "M" else F, units)]
            for edge, key, ufm, fem in interface_comparison(conn, combo.forces(), r)]
    out += [("table", ["Fuerza en cada borde", "Fuerzas uniformes (Manual, Parte 13)", "FEM"],
             rows, {1, 2}),
            ("p", "El método de fuerzas uniformes es un reparto admisible, no el elástico: el FEM "
                  "reparte según la rigidez de cada borde. Las dos columnas equilibran la misma "
                  "fuerza del arriostre y cada una entra en sus propias verificaciones.", "note")]
    rows = []
    for role in r.sideways:
        up = role == "upper"
        rows += [["Arriostre superior: desplazamiento en su eje" if up else
                  "Arriostre inferior: desplazamiento en su eje",
                  fmt(r.axial[role], Kind.LENGTH, units)],
                 ["Arriostre superior: desplazamiento fuera del plano" if up else
                  "Arriostre inferior: desplazamiento fuera del plano",
                  fmt(abs(r.sideways[role]), Kind.LENGTH, units)]]
    names = {"upper": "Cartela superior: desplazamiento de la pared del tubo",
             "lower": "Cartela inferior: desplazamiento de la pared del tubo",
             "beam": "Placa de la viga: desplazamiento de la pared del tubo"}
    rows += [[names[k], fmt(abs(v), Kind.LENGTH, units)] for k, v in r.wall_indentation.items()]
    rows += [["Deformación plástica máxima", f"{100 * max(r.peeq.values(), default=0.0):.2f} %"],
             ["Presión de contacto máxima", fmt(r.pressure, Kind.STRESS, units)],
             ["Incrementos y tiempo de CalculiX", f"{r.increments}, {r.seconds:.0f} s"]]
    out.append(("table", ["Resultado", "FEM"], rows, {1}))
    if r.wall_indentation:
        out.append(("p", bracing_hss.FEM_NOTE, "note"))
        if combo.method is Method.ASD:
            out.append(("p", bracing_hss.ASD_NOTE, "note"))
    vtu = side.vtu
    figs = [(c, f"{figure_base}{f}") for c, f in figures.get(
        vtu.name if vtu is not None else "", []) if f]
    if figs:
        out.append(("figs", "Resultados del modelo", figs, False))
    return [*out, ("h3", "Verificaciones con demandas del FEM"), _checks_block(side.checks, units)]


def member_moments(conn: BeamColumnBrace, c: Combination) -> tuple[float, float]:
    """Couples that an eccentric work point leaves in the beam and in the column."""
    jf = joint_forces(conn, c.forces())
    return jf.member_beam, jf.member_column


def report_blocks(data: Mapping[str, Any], results: BracingResults, units: UnitSystem,
                  info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> list:
    """Calculation report of one bracing connection, as the blocks of
    ``openfemconex.report``: data, layout, loads, then for each combination the CalculiX
    results, the forces on every edge and the checks with their traces, the curves of the
    joint and the common closing. ``fem_figures``: those of ``ar_scene.render_figures`` and,
    under ``curves``, those of ``ar_curves.curve_figures``."""
    from openconex.report.builder import fmt

    from openfemconex.bracing_advice import (
        advice_for,
        hss_advice_for,
        installation_notes,
        limitations,
        recommendations,
    )
    from openfemconex.report import _checks_block, _traces_block, check_title, closing_blocks

    conn = build(data, units)
    name = data.get("name") or "Arriostres"
    fem_figures = fem_figures or {}
    solved = any(r.fem for r in results.combos) or bool(results.curves)
    live = [x for x in results.all_checks() if x.applicable]
    worst = max(live, key=lambda x: x.ratio, default=None)
    short, title = CONFIGURATIONS[str(data.get("configuration") or "plates")]
    title = tr(title)
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", tr("{name}: arriostres en la unión viga-columna, {short} "
                                   "{title}", name=name, short=short,
                                   title=title[:1].lower() + title[1:])),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", "AISC 360-22 (Capítulos D, E y J), Manual AISC 16.ª ed. "
                              "(Partes 7, 9, 10 y 13) y Guía de Diseño 29 de AISC."
                    if not (system(data) or conn.on_hss) else
                    "AISC 360-22 (Capítulos D, E y J), AISC 341-22 (Capítulo F), Manual AISC "
                    "16.ª ed. (Partes 7, 9, 10 y 13) y Guía de Diseño 29 de AISC."
                    if not conn.on_hss else bracing_hss.CODES[bool(system(data))]),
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
                       [("Cartela en la cara y pasante", f"{figures}/ar_hss.png")
                        if conn.on_hss else
                        ("Configuraciones", f"{figures}/ar_configuraciones.png"),
                        ("Cómo viaja la fuerza", f"{figures}/ar_fuerzas.png")], False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    if results.detailing:
        blocks += [("h2", DETAIL_COMBO),
                   ("p", "Tamaño y largo de los filetes (§J2.2b), separación y distancias a "
                         "los bordes de los pernos (§J3.4 a §J3.6) y espacio entre el "
                         "arriostre, la viga, la columna y las placas o ángulos. No dependen "
                         "de las cargas: un valor fuera de estos límites es un error de la "
                         "disposición.", ""),
                   _checks_block(results.detailing, units),
                   _traces_block(results.detailing, units)]
    blocks += _loads_blocks(data, results, units)
    blocks += _seismic_blocks(data, conn, results, units)
    for r in results.combos:
        c = r.combo
        blocks.append(("h2", tr("Combinación {name} ({method})", name=c.name,
                                method=c.method.value)))
        if r.worst:
            blocks.append(("verdict", r.ok, tr(" · rige: {check} (ratio {ratio})",
                                               check=check_title(r.worst),
                                               ratio=f"{r.worst.ratio:.2f}")))
        for side in r.fem:
            blocks += _fem_blocks(conn, c, side, units, fem_figures, figure_base)
        if not r.fem:
            blocks.append(("p", "Esta combinación no se resolvió con CalculiX: solo tiene "
                                "las verificaciones analíticas.", "note"))
        blocks += [("h3", "Fuerzas en los bordes de las cartelas"),
                   interface_table(conn, c, units)]
        mb, mc = member_moments(conn, c)
        if mb or mc:
            blocks.append(("p", tr("El punto de trabajo excéntrico deja {mb} en la viga y {mc} "
                                   "en la columna (repartido arriba y abajo): agréguelos al "
                                   "diseño de esos miembros.", mb=fmt(mb, Kind.MOMENT, units),
                                   mc=fmt(mc, Kind.MOMENT, units)), ""))
        blocks += [("h3", "Verificaciones analíticas"), _checks_block(r.checks, units),
                   ("h3", "Traza de cálculo"), _traces_block(r.all_checks, units)]
    rows = [summary_row(r.combo.name, bool(r.fem), r.fem_checks, r.checks)
            for r in results.combos]
    if results.detailing:
        rows.insert(0, summary_row(DETAIL_COMBO, False, [], results.detailing))
    if results.seismic:
        fem = [r for r in results.seismic if ".fem_rotation" in r.id]
        rows.insert(0, summary_row(SEISMIC_COMBO, bool(fem), fem,
                                   [r for r in results.seismic if r not in fem]))
    if results.curves:
        from openfemconex.ar_curves import curve_blocks

        pngs = {k: f"{figure_base}{f}" for k, f in (fem_figures.get("curves") or {}).items()}
        blocks += curve_blocks(results.curves, units, pngs)
    blocks += closing_blocks(results.ok, rows, recommendations(
        results.all_checks(), hss_advice_for if conn.on_hss else advice_for),
                             [*installation_notes(data, conn), *own_sections.notes(data)],
                             "Requisitos de instalación",
                             limitations(data, conn))
    return blocks


def report_html(data: Mapping[str, Any], results: BracingResults, units: UnitSystem,
                info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: Mapping[str, Any], results: BracingResults,
                units: UnitSystem, info: Mapping[str, Any], figures: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    return write_docx(report_blocks(data, results, units, info, figures, "", picture, fem_figures),
                      path, figure_dir)
