# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Truss joints with a gusset plate (K, N, KT and T), saved in a project file.

An entry of ``openfemconex.connections`` with ``type`` ``gusset_joint`` holds a chord that
runs through the joint and the members that meet it at one gusset:

* ``configuration``: ``k`` (two diagonals), ``n`` (a post and a diagonal), ``kt`` (two
  diagonals and a post) or ``t`` (a post); ``lean`` (N): side of the diagonal;
* ``chord``: ``kind`` (``angles``: two angles back to back; ``tee``: a WT; ``hss``: a
  rectangular tube), ``section``, ``grade`` (empty: the usual one) and

  - angles: ``short_leg`` (the short legs hold the gusset), ``joint`` (``weld`` or
    ``bolts``), ``weld`` with ``toe_length`` (empty: all of the edge) and ``heel_length``
    (empty: none), or ``bolt_*``, ``hole``, ``rows``, ``lines``, ``pitch``, ``gage`` and
    ``gage_heel``; ``recess`` from the heels to the edge of the gusset;
  - tee: ``throat`` of the groove welds to the stem (empty: CJP);
  - tube: ``turned`` (the larger side across the truss), ``weld``, ``through`` (the gusset
    passes through it) and ``end_distance`` to an open end (empty: continuous);

* ``left``, ``middle`` and ``right``: the members, with ``kind`` (``MEMBERS``), ``section``,
  ``grade``, ``angle`` with the chord (not in ``middle``), ``offset`` of its axis from the
  node, ``tip`` (from the node to its end; empty: chosen by the program) and the data of its
  joint. ``same`` in ``right`` repeats everything of ``left`` but the angle;
* ``gusset``: ``thickness``, ``grade``, ``left_edge`` and ``right_edge`` (from the node to
  each end of the edge at the chord; empty: chosen by the program), ``edge`` and ``side``
  beyond the joint of each member, ``clearance`` that the program leaves around the members
  it places, ``k`` of the Whitmore strip and ``work_point`` (from the edge into the chord;
  empty: the axis of the chord);
* ``electrode``;
* ``curves``: "Resolver" adds the force-displacement curves of the members.

The load cases give the axial force of each member (``PL``, ``PM``, ``PR``), the axial
force, moment and shear of the chord to the left of the joint (``N0``, ``M0``, ``V0``) and
the load applied at the node, normal to the chord and along it (``F0``, ``H0``). The right
side of the chord comes from equilibrium. The checks are those of OpenConex
(:mod:`openconex.connections.truss.gusset_joint`); with a chord of angles or of a WT there is
also a CalculiX model (:mod:`openfemconex.gj_fem`).

``role`` turns the entry into a support of the truss and ``splice`` splices its chord at the
gusset: their data and models are in :mod:`openfemconex.truss_end_project`.
"""

from __future__ import annotations

import copy
import datetime as dt
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from openconex.connections.bracing.brace import (
    AngleWelds,
    BraceBolts,
    BraceKind,
    Gusset,
    LapPlate,
    end_corners,
    frame_of,
    joint_of,
    section_of,
)
from openconex.connections.truss.gusset_joint import (
    AngleChord,
    ChordForces,
    GussetJoint,
    GussetJointForces,
    HSSChord,
    JointMember,
    TeeChord,
    check_gusset_joint,
    chord_right,
    edge_forces,
    gusset_joint_detailing,
    gusset_outline,
    node_moment,
    placed_members,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.model import HSSKind
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind, UnitSystem, from_internal, to_internal

from openfemconex import own_sections
from openfemconex import truss_end_project as te
from openfemconex.bracing_project import (
    HSS_KINDS,
    METHODS,
    _bolt,
    _bolt_text,
    _fexx,
    _int,
    _number,
    _positive,
    _steel,
    default_grade,
)
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.end_plate_project import _Reader, _text
from openfemconex.hss_splice_project import _tube
from openfemconex.i18n import tr
from openfemconex.verdict import CheckSet, passes, summary_row

__all__ = ["ALL_KINDS", "CASE_KEYS", "CHORDS", "CONFIGURATIONS", "KINDS", "MEMBERS", "METHODS",
           "SIDES", "TYPE", "Combination", "ComboResult", "JointResults", "alternatives", "build",
           "case_values", "combinations", "curve_runs", "geometry", "governing",
           "kind_of", "member_block", "new_connection", "plate_outline", "report_blocks",
           "report_docx", "report_html", "run", "sides", "summary", "used_keys", "warnings"]

TYPE = "gusset_joint"
SIDES = ("left", "middle", "right")
"""Blocks of the members, from left to right."""
CONFIGURATIONS = {"k": "K: dos diagonales", "n": "N: un montante y una diagonal",
                  "kt": "KT: dos diagonales y un montante", "t": "T: un montante"}
CHORDS = {"angles": "Dos ángulos espalda con espalda (2L)", "tee": "Perfil T (WT)",
          "hss": "Tubo HSS cuadrado o rectangular"}
KINDS = {"plate_joint_angles": "angles", "plate_joint_tee": "tee", "plate_joint_hss": "hss"}
"""Keys of the Agregar conexión dialog (and of their icons) and kind of chord."""
ALL_KINDS = (*KINDS, *te.KINDS)
"""The former and the supports of the truss."""
MEMBERS = {"double_angle_welded": "Ángulo doble soldado",
           "double_angle": "Ángulo doble empernado",
           "angle_welded": "Ángulo sencillo soldado", "angle": "Ángulo sencillo empernado",
           "hss": "HSS o PIPE ranurado y soldado",
           "hss_bolted": "HSS o PIPE empernado con una placa en su ranura"}
WELDED_ANGLES = ("double_angle_welded", "angle_welded")
FORCE_KEYS = {"PL": "left", "PM": "middle", "PR": "right"}
"""Load column of each member."""
CASE_KEYS = (*FORCE_KEYS, "N0", "M0", "V0", "F0", "H0")
CASE_LABELS = {"PL": "P izquierda", "PM": "P montante", "PR": "P derecha", "N0": "N0 cordón",
               "M0": "M0 cordón", "V0": "V0 cordón", "F0": "F0 nudo ⊥", "H0": "H0 nudo ∥"}
"""Heads of the load columns."""

CHORD_SECTIONS = {"angles": "L5X3X3/8", "tee": "WT5X15", "hss": "HSS8X8X3/8"}
CHORD_GRADES = {"angles": "ASTM A572 Gr. 50", "tee": "ASTM A992", "hss": ""}
"""Steel of a chord whose ``grade`` is empty (tubes: A500 Gr. C)."""
MEMBER_SECTIONS = {"hss": "HSS4X4X1/4", "angle": "L4X3X3/8"}
_BOLTS = {"bolt_diameter": "3/4 in", "bolt_grade": "ASTM F3125 Gr. A325", "bolt_threads": "X"}
MEMBER: dict[str, Any] = {
    "kind": "double_angle_welded", "section": "L4X3X3/8", "grade": "", "angle": 45.0,
    "offset": "0 in", "tip": "", "weld": "1/4 in", "weld_heel": "6 in", "weld_toe": "4 in",
    "weld_end": False, "weld_length": "6 in", "slot_gap": "1/8 in", **_BOLTS, "rows": 4,
    "lines": 1, "pitch": "3 in", "gage": "2 1/2 in", "gage_heel": "", "end": "1 1/2 in",
    "lap_thickness": "5/8 in", "lap_width": "6 in", "lap_free": "2 1/2 in",
    "length": "", "connector_spacing": ""}
"""Data of a new member."""
CHORD: dict[str, Any] = {
    "kind": "angles", "section": "L5X3X3/8", "grade": "", "short_leg": False, "joint": "weld",
    "weld": "1/4 in", "toe_length": "", "heel_length": "10 in", "recess": "0 in", **_BOLTS,
    "hole": "STD", "rows": 5, "lines": 1, "pitch": "3 in", "gage": "2 1/2 in", "gage_heel": "",
    "throat": "", "turned": False, "through": False, "end_distance": ""}
BASE: dict[str, Any] = {
    "type": TYPE, "name": "Nudo con cartela", "configuration": "k", "lean": "right",
    "chord": dict(CHORD),
    "left": dict(MEMBER), "middle": dict(MEMBER), "right": {**MEMBER, "same": True},
    "gusset": {"thickness": "1/2 in", "grade": "ASTM A572 Gr. 50", "left_edge": "",
               "right_edge": "", "edge": "1 1/4 in", "side": "1 in", "clearance": "1 in",
               "k": 0.65, "work_point": ""},
    "electrode": "E70XX", "curves": True, "cases": [], "combinations": {"methods": ["LRFD"]},
}
_CASES: dict[str, dict[str, dict[str, str]]] = {
    "k": {"D": {"PL": "60 kN", "PR": "-60 kN", "N0": "100 kN"},
          "L": {"PL": "50 kN", "PR": "-50 kN", "N0": "80 kN"}},
    "n": {"D": {"PM": "-42 kN", "PR": "60 kN", "N0": "100 kN"},
          "L": {"PM": "-35 kN", "PR": "50 kN", "N0": "80 kN"}},
    "kt": {"D": {"PL": "60 kN", "PM": "-20 kN", "PR": "-32 kN", "N0": "100 kN"},
           "L": {"PL": "50 kN", "PM": "-15 kN", "PR": "-29 kN", "N0": "80 kN"}},
    "t": {"D": {"PM": "-20 kN", "N0": "100 kN"}, "L": {"PM": "-15 kN", "N0": "80 kN"}},
}


def new_connection(name: str = "", kind: str = "plate_joint_angles",
                   configuration: str = "k") -> dict[str, Any]:
    if kind in te.KINDS:
        return te.new_connection(name, kind)
    data = copy.deepcopy(BASE)
    chord = KINDS.get(kind, "angles")
    data["chord"].update(kind=chord, section=CHORD_SECTIONS[chord])
    if chord == "hss":
        for side in SIDES:
            data[side].update(kind="hss", section=MEMBER_SECTIONS["hss"], weld="3/16 in")
    data["configuration"] = configuration
    if configuration == "n":
        data["right"]["same"] = False
    data["cases"] = [{"name": n, "type": n, **v} for n, v in _CASES[configuration].items()]
    if name:
        data["name"] = name
    return data


# -- what applies ------------------------------------------------------------------------
def configuration(data: Mapping[str, Any]) -> str:
    return str(data.get("configuration") or "k")


def chord_kind(data: Mapping[str, Any]) -> str:
    return str((data.get("chord") or {}).get("kind") or "angles")


def kind_of(data: Mapping[str, Any]) -> str:
    """Key of the Agregar conexión dialog (and of its icon) of an entry."""
    if te.role(data) != "joint":
        return next(k for k, r in te.KINDS.items() if r == te.role(data))
    return next((k for k, c in KINDS.items() if c == chord_kind(data)), "plate_joint_angles")


def sides(data: Mapping[str, Any]) -> tuple[str, ...]:
    """Blocks of the members of the entry."""
    if te.role(data) != "joint":
        return te.sides(data)
    config = configuration(data)
    if config == "n":
        return ("left", "middle") if data.get("lean") == "left" else ("middle", "right")
    return {"kt": SIDES, "t": ("middle",)}.get(config, ("left", "right"))


def member_block(data: Mapping[str, Any], side: str) -> Mapping[str, Any]:
    """The data of a member: the right one may repeat the left one but for its angle."""
    block = data.get(side) or {}
    if side == "right" and block.get("same"):
        return {**(data.get("left") or {}), "angle": block.get("angle")}
    return block


def bolted_chord(data: Mapping[str, Any]) -> bool:
    return chord_kind(data) == "angles" and (data.get("chord") or {}).get("joint") == "bolts"


def used_keys(data: Mapping[str, Any]) -> tuple[str, ...]:
    """The load columns that apply to the entry."""
    used = sides(data)
    if te.role(data) != "joint":
        return (*(k for k, side in FORCE_KEYS.items() if side in used), *te.case_keys(data))
    return (*(k for k, side in FORCE_KEYS.items() if side in used), "N0", "M0", "V0", "F0", "H0")


# -- model ------------------------------------------------------------------------------
NAMES = {"left": "la diagonal izquierda", "middle": "el montante",
         "right": "la diagonal derecha"}


def _need(b: Mapping[str, Any], key: str, label: str, r: _Reader,
          kind: Kind = Kind.LENGTH) -> float:
    return _positive(r.need(b, key, tr(label), kind), tr(label))  # type: ignore[arg-type]


def _bolts(b: Mapping[str, Any], r: _Reader, end: float, who: str) -> BraceBolts:
    rows = _int(b, "rows", tr("la cantidad de pernos por línea de {who}", who=who), 1)
    lines = _int(b, "lines", tr("la cantidad de líneas de pernos de {who}", who=who), 1)
    if lines > 2:
        raise ValueError(tr("{who} lleva 1 o 2 líneas de pernos", who=who))
    return BraceBolts(
        _bolt(b, r, tr("el diámetro de los pernos")), rows, lines,
        _need(b, "pitch", "el paso de los pernos", r) if rows > 1 else 0.0,
        _need(b, "gage", "la separación entre las líneas de pernos", r) if lines > 1 else 0.0,
        r.q(b.get("gage_heel"), Kind.LENGTH, 0.0), end)


def _member(data: Mapping[str, Any], side: str, plate: Gusset, tip: float,
            r: _Reader) -> JointMember:
    b, who = member_block(data, side), tr(NAMES[side])
    T = Kind.THICKNESS
    kind = str(b.get("kind") or "double_angle_welded")
    if kind not in MEMBERS:
        raise ValueError(tr("tipo de barra desconocido: {kind}", kind=kind))
    try:
        section = section_of(_text(b.get("section")).upper().replace(" ", ""),
                             "hss" if kind in HSS_KINDS else kind.removesuffix("_welded"))
    except Exception as exc:
        raise ValueError(tr("perfil no válido para {who}: {section}", who=who,
                            section=b.get("section")) + own_sections.why(b.get("section"))) from exc
    grade = _text(b.get("grade")) or default_grade(section)
    _steel(grade, who)
    angle = 90.0
    if side != "middle":
        angle = _number(b, "angle", 45.0, tr("el ángulo de {who}", who=who))
        if not 15.0 <= angle <= 90.0:
            raise ValueError(tr("el ángulo de {who} debe estar entre 15° y 90°", who=who))
    weld = weld_length = slot = 0.0
    bolts = lap = fillets = None
    if kind in HSS_KINDS or kind in WELDED_ANGLES:
        weld = _need(b, "weld", "el filete de la barra", r, T)
    if kind in HSS_KINDS:
        weld_length = _need(b, "weld_length", "el largo de los filetes en la ranura", r)
        slot = r.q(b.get("slot_gap"), Kind.LENGTH, 0.0)
    if kind in WELDED_ANGLES:
        fillets = AngleWelds(_need(b, "weld_heel", "el largo del filete en el talón", r),
                             _need(b, "weld_toe", "el largo del filete en la punta del ala", r),
                             bool(b.get("weld_end")))
    if kind == "hss_bolted":
        lap = LapPlate(_need(b, "lap_thickness", "el espesor de la placa del HSS", r, T),
                       _need(b, "lap_width", "el ancho de la placa del HSS", r),
                       _need(b, "lap_free", "la distancia del último perno al tubo", r),
                       plate.grade)
    if kind in ("hss_bolted", "angle", "double_angle"):
        bolts = _bolts(b, r, _need(b, "end", "la distancia del primer perno al extremo", r), who)
    length = r.q(b.get("length"), Kind.LENGTH, 0.0)
    spacing = r.q(b.get("connector_spacing"), Kind.LENGTH, 0.0) \
        if kind.startswith("double") else 0.0
    if spacing > 0 and length <= 0:
        raise ValueError(tr("la separación de los conectores de {who} necesita el largo de la "
                            "barra", who=who))
    return JointMember("", angle, section, plate, tip, grade=grade, weld=weld,
                       weld_length=weld_length, slot_gap=slot, bolts=bolts, lap=lap,
                       fillets=fillets, electrode=str(data.get("electrode") or "E70XX"),
                       length=length, offset=r.q(b.get("offset"), Kind.LENGTH, 0.0),
                       connector_spacing=spacing)


def _catalog(label: str, families: tuple[str, ...], what: str) -> str:
    """The label in the catalogue, of one of the ``families``."""
    name = label.upper().replace(" ", "")
    try:
        if aisc_shapes().get(name).type in families:
            return name
    except Exception:
        pass
    raise ValueError(tr("perfil no válido para el cordón: {section}. Debe ser {what}",
                        section=label, what=tr(what)) + own_sections.why(label))


def _chord(data: Mapping[str, Any], r: _Reader) -> AngleChord | TeeChord | HSSChord:
    c, kind, T = data.get("chord") or {}, chord_kind(data), Kind.THICKNESS
    if kind not in CHORDS:
        raise ValueError(tr("tipo de cordón desconocido: {kind}", kind=kind))
    label, grade = _text(c.get("section")), _text(c.get("grade")) or CHORD_GRADES[kind]
    fillet = "el filete de la cartela al cordón"
    if kind == "hss":
        shape = _tube(label, grade, tr("el cordón"))
        if shape.kind is HSSKind.ROUND:
            raise ValueError("el cordón con cartela debe ser un HSS cuadrado o rectangular")
        if c.get("turned"):  # the catalogue gives the larger side first
            shape = shape.model_copy(update={"d": shape.bf, "width": shape.d})
        end = _need(c, "end_distance", "la distancia al extremo abierto del cordón", r) \
            if _text(c.get("end_distance")) else None
        return HSSChord(shape, _need(c, "weld", fillet, r, T), bool(c.get("through")), end)
    _steel(grade, tr("el cordón"))
    if kind == "tee":
        return TeeChord(_catalog(label, ("WT", "MT", "ST"), "un perfil T (WT)"), grade,
                        _need(c, "throat", "la garganta de la soldadura al alma de la T", r, T)
                        if _text(c.get("throat")) else 0.0)
    label = _catalog(label, ("L",), "un ángulo (L)")
    common: dict[str, Any] = {"short_leg": bool(c.get("short_leg")),
                              "recess": r.q(c.get("recess"), Kind.LENGTH, 0.0)}
    if bolted_chord(data):
        return AngleChord(label, grade, bolts=_bolts(c, r, 0.0, tr("el cordón")), **common)
    return AngleChord(label, grade, weld=_need(c, "weld", fillet, r, T),
                      toe_length=r.q(c.get("toe_length"), Kind.LENGTH, 0.0),
                      heel_length=r.q(c.get("heel_length"), Kind.LENGTH, 0.0), **common)


# -- size of the gusset --------------------------------------------------------------------
def _round_up(value: float, units: UnitSystem) -> float:
    """``value`` [mm] up to the next 1/4 in or 5 mm."""
    step = 0.25 if units.length in ("in", "ft") else 5.0
    unit = "in" if units.length in ("in", "ft") else "mm"
    return to_internal(step * math.ceil(from_internal(value, Kind.LENGTH, unit) / step - 1e-6),
                       unit, Kind.LENGTH)


def _gaps(joint: GussetJoint) -> dict[tuple[str, str], float]:
    """Clear distance between each two neighbours."""
    out = {}
    for c in gusset_joint_detailing(joint):
        if c.id.endswith(".clearance_members"):
            a, b = c.id.split(".")[1].split("_")
            out[a, b] = c.capacity
    return out


def _tips(joint: GussetJoint, free: set[str], clear: float, units: UnitSystem) -> GussetJoint:
    """The members ``free`` at the shortest distance from the node that leaves ``clear`` to
    the chord and to their neighbours. When two clash, the post gives way to the diagonal
    and two diagonals move alike."""
    def moved(tips: Mapping[str, float]) -> GussetJoint:
        new = {s: replace(joint.members[s], tip=t) for s, t in tips.items()}
        return replace(joint, **new)  # type: ignore[arg-type]

    tips = {}
    for side, m in placed_members(joint).items():
        if side in free:
            low = min(w for _, w in end_corners(m, -m.offset))
            tips[side] = max(m.tip + (clear - low) / math.sin(math.radians(m.angle)), clear)
    out = moved(tips)
    for _ in range(80):
        short = {pair: clear - gap for pair, gap in _gaps(out).items() if gap < clear - 1e-6}
        push: dict[str, float] = {}
        for pair, missing in short.items():
            movable = [s for s in pair if s in free]
            for s in (["middle"] if "middle" in movable else movable):
                push[s] = max(push.get(s, 0.0), missing, 2.0)
        if not push:
            break
        tips = {s: t + push.get(s, 0.0) for s, t in tips.items()}
        out = moved(tips)
    return moved({s: _round_up(t, units) for s, t in tips.items()})


def _edges(joint: GussetJoint, units: UnitSystem) -> tuple[float, float]:
    """(left, right) edge at the chord that reaches under the near end of the joint of every
    member and, in a bolted 2L chord, past its bolts."""
    us = []
    for side, m in placed_members(joint).items():
        f, j = frame_of(m, -m.offset), joint_of(m)
        half = j.half_width + m.gusset.side
        us += [(-1 if side == "left" else 1) * f.at(j.s_end, t)[0] for t in (half, -half)]
    left, right = -min(us), max(us)
    chord = joint.chord
    if isinstance(chord, AngleChord):
        need = max(chord.toe_length, chord.heel_length)
        if chord.bolts is not None:
            b = chord.bolts
            need = (b.rows - 1) * b.pitch + 3.5 * b.bolt.diameter
        extra = max(need - left - right, 0.0) / 2
        left, right = left + extra, right + extra
    return tuple(math.copysign(_round_up(abs(x), units), x) for x in (left, right))  # type: ignore[return-value]


def inside_depth(joint: GussetJoint) -> float:
    """How far the gusset goes into the chord, or through it, from its edge."""
    chord = joint.chord
    if isinstance(chord, AngleChord):
        return chord.leg - chord.recess
    if isinstance(chord, HSSChord) and chord.through:
        return chord.shape.d + max(25.0, 2 * chord.weld)
    return 0.0


def plate_outline(joint: GussetJoint) -> list[tuple[float, float]]:
    """Whole outline of the gusset in (u, w), with the part inside the chord."""
    poly, h = gusset_outline(joint), inside_depth(joint)
    if h <= 0:
        return poly
    left, right = -joint.left_edge, joint.right_edge
    i = min(range(len(poly)), key=lambda k: (abs(poly[k][1]), -poly[k][0]))
    poly = poly[i:] + poly[:i]  # from the right end of the edge round to the left one
    return [*poly, (left, -h), (right, -h)]


_SPANISH = (
    ("edge of the gusset has no length", "el borde de la cartela en el cordón no tiene largo"),
    ("one bolt cannot take the moment", "un solo perno no puede tomar el momento de la cartela: "
                                        "agregue pernos al cordón"),
    ("no positive", "la geometría de la cartela no es válida"),
)


def _spanish(exc: Exception) -> ValueError:
    message = te.spanish(str(exc))
    return ValueError(next((tr(text) for key, text in _SPANISH if key in message), message))


def build(data: Mapping[str, Any], units: UnitSystem) -> te.AnyJoint:
    """The OpenConex model of a project entry, with the ends of the members and the edges of
    the gusset that the data leave to the program."""
    r = _Reader(units)
    if te.role(data) == "joint" and configuration(data) not in CONFIGURATIONS:
        raise ValueError(tr("configuración desconocida: {config}", config=configuration(data)))
    _fexx(data)
    g, L = data.get("gusset") or {}, Kind.LENGTH
    grade = _text(g.get("grade")) or "ASTM A572 Gr. 50"
    _steel(grade, tr("la cartela"))
    plate = Gusset(_need(g, "thickness", "el espesor de la cartela", r, Kind.THICKNESS), 0.0, 0.0,
                   grade, edge=r.q(g.get("edge"), L, 32.0), side=r.q(g.get("side"), L, 25.0),
                   k=_positive(_number(g, "k", 0.65, tr("el factor K de la cartela")),
                               tr("el factor K de la cartela")))
    free, members = set(), {}
    for side in sides(data):
        tip = 0.0
        if _text(member_block(data, side).get("tip")):
            tip = _need(member_block(data, side), "tip", "la distancia del nudo a la punta de la "
                                                         "barra", r)
        else:
            free.add(side)
        members[side] = _member(data, side, plate, tip or 100.0, r)
    if te.role(data) == "column":  # the angles are from the chord, those of the engine are not
        members = {side: m if side == "middle" else replace(m, angle=90.0 - m.angle)
                   for side, m in members.items()}
    if te.is_end(data):
        try:
            return te.build(data, units, r, members, free,
                            max(r.q(g.get("clearance"), L, 25.0), 10.0))
        except ZeroDivisionError as exc:
            raise ValueError("la geometría de la cartela no es válida") from exc
        except ValueError as exc:
            raise _spanish(exc) from exc
    chord = _chord(data, r)
    work = r.need(g, "work_point", "la distancia del borde al nudo") \
        if _text(g.get("work_point")) else None  # type: ignore[arg-type]
    given = {key: r.need(g, key, "") for key in ("left_edge", "right_edge")  # type: ignore[arg-type]
             if _text(g.get(key))}
    try:
        joint = GussetJoint(chord, 100.0, 100.0, **members, work_point=work,
                            electrode=str(data.get("electrode") or "E70XX"))
        if free:
            joint = _tips(joint, free, max(r.q(g.get("clearance"), L, 25.0), 10.0), units)
        left, right = _edges(joint, units)
        joint = replace(joint, left_edge=given.get("left_edge", left),
                        right_edge=given.get("right_edge", right))
        # the geometry has to give the forces of the gusset
        check_gusset_joint(joint, GussetJointForces(1.0, 1.0, -1.0))
    except ZeroDivisionError as exc:
        raise ValueError("la geometría de la cartela no es válida") from exc
    except ValueError as exc:
        raise _spanish(exc) from exc
    return joint


def solve_combination(joint: te.AnyJoint, combo: Combination, workdir, **options) -> list:
    """Solve one combination with the CalculiX model of the joint."""
    from openfemconex import gj_column_fem, gj_fem, gj_seat_fem, gj_splice_fem

    module = gj_splice_fem if isinstance(joint, te.SplicedChordJoint) else \
        gj_seat_fem if isinstance(joint, te.TrussSeat) else \
        gj_column_fem if isinstance(joint, te.TrussColumnGusset) else gj_fem
    return module.solve_combination(joint, combo, workdir, **options)


def curve_runs(data: Mapping[str, Any], joint: te.AnyJoint) -> list[str]:
    """Runs of the curves that "Resolver" adds (:func:`openfemconex.gj_curves.runs`)."""
    from openfemconex.gj_curves import run_keys

    return run_keys(joint) if data.get("curves", True) else []


# -- combinations and checks -------------------------------------------------------------
def key_kind(key: str) -> Kind:
    return Kind.MOMENT if key == "M0" else Kind.FORCE


@dataclass
class Combination:
    name: str
    method: Method = Method.LRFD
    values: dict[str, float] = field(default_factory=dict)
    """Factored forces by ``CASE_KEYS``."""
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""
    shear: bool = False
    """The load cases give the shear of the chord."""

    def any_load(self) -> bool:
        return any(abs(v) > 1e-6 for v in self.values.values())

    def forces(self, joint: te.AnyJoint) -> Any:
        """Forces of the engine. Without the shear of the chord, half of the force normal to
        it, with the pull of the bend of a spliced chord, goes to each side."""
        v = {k: self.values.get(k, 0.0) for k in CASE_KEYS}
        if not isinstance(joint, GussetJoint | te.SplicedChordJoint):
            return te.forces(joint, v)
        f = GussetJointForces(v["PL"], v["PM"], v["PR"], ChordForces(v["N0"], v["M0"], v["V0"]),
                              load_normal=v["F0"], load_axial=v["H0"])
        if not self.shear and isinstance(joint, te.SplicedChordJoint):
            f = te.shared_shear(joint, f)
        elif not self.shear:
            half = (edge_forces(te.base_of(joint), f).N + v["F0"]) / 2
            f = replace(f, chord=ChordForces(v["N0"], v["M0"], -half))
        return f


def is_limit(check: CheckResult) -> bool:
    """A limit of applicability of the resistances of a tube, not a strength."""
    return check.id.startswith("gusset_joint.limit_")


def governing(checks: list[CheckResult]) -> CheckResult | None:
    """The check that governs: a strength, unless one of the layout does not pass (the
    spacings and limits sit near their value in any joint)."""
    live = [c for c in checks if c.applicable]
    layout = [c for c in live if c.combo == DETAIL_COMBO]
    failing = [c for c in layout if c.status.value == "ng"]
    strength = [c for c in live if c.combo != DETAIL_COMBO]
    return max(failing + strength or live, key=lambda c: c.ratio, default=None)


@dataclass
class ComboResult(CheckSet):
    """One combination: the verdict rule of :mod:`openfemconex.verdict`."""

    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results of this combination (``ar_fem.ARFemSide``), when solved."""


@dataclass
class JointResults:
    combos: list[ComboResult]
    detailing: list[CheckResult] = field(default_factory=list)
    """Bolt spacing and edges, fillet sizes, clearances and limits of the tubes."""
    curves: list = field(default_factory=list)
    """Curves of the members (``ar_curves.ARCurve``), once solved."""

    @property
    def ok(self) -> bool:
        return all(r.ok for r in self.combos) and passes(self.detailing)

    def all_checks(self) -> list[CheckResult]:
        return [c for r in self.combos for c in r.all_checks] + self.detailing


def case_values(data: Mapping[str, Any], units: UnitSystem) -> dict[str, dict[str, float]]:
    """Forces of each load case, in N and N·mm (0 in the columns that do not apply)."""
    r = _Reader(units)
    keys = used_keys(data)
    return {_text(c.get("name")): {k: r.q(c.get(k), key_kind(k), 0.0) if k in keys else 0.0
                                   for k in CASE_KEYS}
            for c in data.get("cases") or []}


def case_label(data: Mapping[str, Any], key: str) -> str:
    """Head of a load column: against a column the members have other names."""
    if te.role(data) == "column":
        return {"PL": "P diagonal inferior", "PM": "P cordón",
                "PR": "P diagonal superior"}.get(key, CASE_LABELS[key])
    return CASE_LABELS[key]


def shear_given(data: Mapping[str, Any]) -> bool:
    return any(_text(c.get("V0")) for c in data.get("cases") or [])


def combinations(data: Mapping[str, Any], units: UnitSystem) -> list[Combination]:
    """Factored forces of every combination of the load cases."""
    from openfemconex.load_cases import factored, load_combinations

    values, shear = case_values(data, units), shear_given(data)
    out = []
    for combo in load_combinations(data.get("cases") or [], data.get("combinations"), METHODS):
        f = factored(combo, values)
        out.append(Combination(combo.name, combo.method, {k: f.get(k, 0.0) for k in CASE_KEYS},
                               dict(combo.factors), combo.source, shear))
    return out


def check(joint: GussetJoint, c: Combination) -> list[CheckResult]:
    """Limit states of one combination, without the checks of :func:`layout`."""
    try:
        found = check_gusset_joint(joint, c.forces(joint), c.method, c.name) \
            if isinstance(joint, GussetJoint) else te.check(joint, c.forces(joint), c.method,
                                                            c.name)
    except ValueError as exc:
        raise _spanish(exc) from exc
    return [r for r in found if r.combo and not te.without_loads(r)]


def layout(joint: GussetJoint) -> list[CheckResult]:
    """Checks that do not depend on the loads: those of the joint and the ones of each
    member end, which come without a combination."""
    if not isinstance(joint, GussetJoint):
        return [x.model_copy(update={"combo": DETAIL_COMBO}) for x in te.layout(joint)]
    fixed = [r for r in check_gusset_joint(joint, GussetJointForces(), combo=DETAIL_COMBO)
             if not r.combo]
    return [x.model_copy(update={"combo": DETAIL_COMBO})
            for x in fixed + gusset_joint_detailing(joint)]


def run(data: Mapping[str, Any], units: UnitSystem) -> JointResults:
    """Analytic checks of every combination and the layout once."""
    joint = build(data, units)
    combos = [ComboResult(c, check(joint, c)) for c in combinations(data, units)]
    if not any(c.combo.method is Method.LRFD for c in combos):
        combos = [replace(c, checks=te.count_unchecked(c.checks)) for c in combos]
    return JointResults(combos, layout(joint))


# -- geometry and warnings -----------------------------------------------------------------
MEMBER_TITLES = {"left": "Diagonal izquierda", "middle": "Montante", "right": "Diagonal derecha"}


def geometry(joint: GussetJoint, units: UnitSystem) -> list[tuple[str, str]]:
    """(quantity, value) of the geometry that comes out of the data."""
    from openconex.report.builder import fmt

    L, whole = Kind.LENGTH, joint
    joint, column = te.base_of(joint), isinstance(joint, te.TrussColumnGusset)
    names = te.MEMBER_TITLES if column else MEMBER_TITLES
    out = [(f"{tr('Punta de la barra')} · {tr(names[side]).lower()}", fmt(m.tip, L, units))
           for side, m in joint.members.items()]
    points = gusset_outline(joint)
    if column:
        return [*out, (tr("Borde en la columna, bajo el nudo"), fmt(joint.left_edge, L, units)),
                (tr("Borde en la columna, sobre el nudo"), fmt(joint.right_edge, L, units)),
                (tr("Ancho de la cartela"), fmt(max(w for _, w in points), L, units)),
                *te.geometry(whole, units)]
    out += [(tr("Borde en el cordón, a la izquierda del nudo"), fmt(joint.left_edge, L, units)),
            (tr("Borde en el cordón, a la derecha del nudo"), fmt(joint.right_edge, L, units)),
            (tr("Altura de la cartela"), fmt(max(w for _, w in points), L, units))]
    if abs(joint.eccentricity) > 0.05:
        out.append((tr("Excentricidad del nudo con el eje del cordón"),
                    fmt(joint.eccentricity, L, units)))
    return out + te.geometry(whole, units)


def ignored_loads(data: Mapping[str, Any]) -> list[str]:
    """Labels of the load columns with a value that the joint does not take."""
    keys = used_keys(data)
    return [case_label(data, k) for k in CASE_KEYS if k not in keys
            and any(_text(c.get(k)) and not _zero(c.get(k)) for c in data.get("cases") or [])]


def _zero(value: Any) -> bool:
    try:
        return float(_text(value).split()[0]) == 0.0
    except ValueError:
        return False


def warnings(joint: GussetJoint, data: Mapping[str, Any] | None = None) -> list[str]:
    """What the checks cannot decide and the user must confirm."""
    data, whole, joint = data or {}, joint, te.base_of(joint)
    out = te.warnings(whole, data)
    titles = {side: te.member_title(data, side) for side in SIDES}
    column = isinstance(whole, te.TrussColumnGusset)
    if ignored := ignored_loads(data):
        out.append(tr("Los casos de carga tienen valores que este nudo no toma y el cálculo no los "
                      "cuenta: {names}.", names=", ".join(tr(name) for name in ignored)))
    out += [tr("{member}: ángulo sencillo. La excentricidad fuera del plano de la cartela no "
               "entra en las verificaciones.", member=tr(titles[side]))
            for side, m in joint.members.items() if m.section.kind is BraceKind.ANGLE]
    out += [tr("{member} a {angle}° del cordón: con menos de 30° la cartela resulta larga y su "
               "soldadura, difícil de alcanzar.", member=tr(titles[side]),
               angle=f"{m.angle:g}")
            for side, m in joint.members.items() if m.angle < 30 and not column]
    return out


# -- changes that would pass ----------------------------------------------------------------
PLATES = ("1/4", "5/16", "3/8", "1/2", "5/8", "3/4", "7/8", "1", "1 1/8", "1 1/4", "1 1/2")
FILLETS = ("3/16", "1/4", "5/16", "3/8", "7/16", "1/2", "5/8", "3/4")
MAX_STEPS = 30


def _next(sizes: tuple[str, ...], current: float) -> str:
    """The next of the usual sizes [in] over ``current`` [mm]; "" beyond the last one."""
    from fractions import Fraction

    return next((f"{s} in" for s in sizes
                 if 25.4 * float(sum(Fraction(p) for p in s.split())) > current + 0.1), "")


def _heavier_chord(joint: GussetJoint, data: Mapping[str, Any]) -> str:
    """Label of the chord with the same outside and the next thickness."""
    db, label = aisc_shapes(), _text(data["chord"].get("section")).upper().replace(" ", "")
    chord = joint.chord
    if isinstance(chord, TeeChord):
        # the next tee of the same nominal depth
        family = label.split("X")[0] + "X"
        found = [(db.get(n).properties["A"], n) for n in db.labels("WT") if n.startswith(family)]
        area = chord.area
    else:
        outside, _, wall = label.rpartition("X")
        if not wall:
            return ""
        family = "HSS" if isinstance(chord, HSSChord) else "L"
        found = [(db.get(n).properties["A"], n) for n in db.labels(family)
                 if n.rpartition("X")[0] == outside]
        area = db.get(label).properties["A"]
    return min(((a, n) for a, n in found if a > area + 1.0), default=(0.0, ""))[1]


def _longer(joint: GussetJoint, new: dict[str, Any], units: UnitSystem) -> bool:
    """Edge of the gusset at the chord 2 in (50 mm) longer, half to each side."""
    inch = units.length in ("in", "ft")
    unit, step = ("in", 1.0) if inch else ("mm", 25.0)
    if joint.length > 1500:
        return False
    for key, have in (("left_edge", joint.left_edge), ("right_edge", joint.right_edge)):
        new["gusset"][key] = f"{from_internal(have, Kind.LENGTH, unit) + step:g} {unit}"
    return True


def _member_step(joint: GussetJoint, new: dict[str, Any], side: str) -> bool:
    """Longer fillets, or one more bolt per line, in the joint of a member."""
    target = "left" if side == "right" and new["right"].get("same") else side
    block, m = new[target], joint.members[side]
    if m.bolts is not None and m.bolts.rows < 10:
        block["rows"] = m.bolts.rows + 1
        return True
    if m.bolts is not None:
        return False
    keys = {"weld_heel": m.fillets.heel, "weld_toe": m.fillets.toe} if m.fillets is not None \
        else {"weld_length": m.weld_length}
    if max(keys.values()) > 600:
        return False
    for key, have in keys.items():
        block[key] = f"{have / 25.4 + 1:g} in"
    return True


def _chord_joint_step(joint: GussetJoint, new: dict[str, Any], units: UnitSystem) -> bool:
    chord = joint.chord
    if isinstance(chord, AngleChord) and chord.bolts is not None:
        if chord.bolts.rows >= 12:
            return False
        new["chord"]["rows"] = chord.bolts.rows + 1
        new["gusset"].update(left_edge="", right_edge="")
        return True
    if isinstance(chord, TeeChord):
        if chord.throat <= 0:
            return False
        new["chord"]["throat"] = ""
        return True
    wall = chord.t if isinstance(chord, AngleChord) else chord.shape.t
    size = _next(FILLETS, chord.weld)
    if size and 25.4 * float(_fraction(size)) <= max(wall - 1.5, 5.0):
        new["chord"]["weld"] = size
        return True
    return _longer(joint, new, units)


def _fraction(size: str) -> float:
    from fractions import Fraction

    return float(sum(Fraction(p) for p in size.removesuffix(" in").split()))


_ON_CHORD = ("chord_wall_shear", "chord_plastification", "chord_face", "chord_section",
             "chord_shear", "chord_rupture", "chord_stem_edge", "limit_chord")
_ON_MEMBER = ("brace_weld", "angle_base_metal", "hss_wall_shear", "bolts_", "gusset_shear_",
              "member_rupture", "gusset_block_shear", "angle_block_shear", "lap_shear_")


def _step(check_: CheckResult, joint: GussetJoint, new: dict[str, Any],
          units: UnitSystem) -> bool:
    """One change of the data against a check that does not pass; False if none is known."""
    parts = check_.id.split(".")
    key = parts[-1]
    if key.startswith(("chord_weld", "chord_bolts", "chord_base_metal")):
        return _chord_joint_step(joint, new, units)
    if key.startswith(_ON_CHORD):
        if key.startswith(("chord_face", "chord_plastification", "chord_wall_shear",
                           "chord_stem_edge")) and joint.length < 500:
            return _longer(joint, new, units)
        label = _heavier_chord(joint, new)
        if label:
            new["chord"]["section"] = label
        return bool(label)
    if key == "gusset_chord_edge" and joint.thickness > 19:
        return _longer(joint, new, units)
    if len(parts) == 3 and parts[1] in SIDES and key.startswith(_ON_MEMBER):
        return _member_step(joint, new, parts[1])
    if key.startswith(("gusset_", "whitmore_", "partial_shear", "chord_edge")):
        size = _next(PLATES, joint.thickness)
        if size:
            new["gusset"]["thickness"] = size
        return bool(size)
    return False


def _changes(data: Mapping[str, Any], old: GussetJoint, new: Mapping[str, Any],
             units: UnitSystem) -> list[str]:
    """What differs between the data and the ones that pass."""
    from openconex.report.builder import fmt

    L, T, joint = Kind.LENGTH, Kind.THICKNESS, build(new, units)
    out = []
    if joint.thickness != old.thickness:
        out.append(tr("cartela de {t}", t=fmt(joint.thickness, T, units)))
    if (new["chord"].get("section")) != data["chord"].get("section"):
        out.append(tr("cordón {label}", label=new["chord"]["section"]))
    if abs(joint.length - old.length) > 1 and new["gusset"].get("left_edge"):
        out.append(tr("borde de la cartela en el cordón de {l}", l=fmt(joint.length, L, units)))
    chord, before = joint.chord, old.chord
    if getattr(chord, "weld", 0.0) != getattr(before, "weld", 0.0):
        out.append(tr("filete de la cartela al cordón de {w}",
                      w=fmt(chord.weld, T, units)))  # type: ignore[union-attr]
    if isinstance(chord, TeeChord) and chord.throat != before.throat:  # type: ignore[union-attr]
        out.append(tr("penetración completa (CJP) entre la cartela y el cordón"))
    if isinstance(chord, AngleChord) and chord.bolts is not None:
        if chord.bolts.rows != before.bolts.rows:  # type: ignore[union-attr]
            out.append(tr("{n} pernos por línea en el cordón", n=chord.bolts.rows))
    for side, m in joint.members.items():
        b, name = old.members[side], tr(MEMBER_TITLES[side]).lower()
        if m.bolts is not None and b.bolts is not None and m.bolts.rows != b.bolts.rows:
            out.append(tr("{n} pernos por línea en: {member}", n=m.bolts.rows, member=name))
        if m.fillets is not None and b.fillets is not None and m.fillets != b.fillets:
            out.append(tr("filetes de {a} en el talón y {b} en la punta del ala en: {member}",
                          a=fmt(m.fillets.heel, L, units), b=fmt(m.fillets.toe, L, units),
                          member=name))
        if m.weld_length != b.weld_length:
            out.append(tr("filetes de {a} de largo en: {member}",
                          a=fmt(m.weld_length, L, units), member=name))
    return out


def alternatives(data: Mapping[str, Any], units: UnitSystem) -> list[str]:
    """For a joint that fails: each single change (gusset, chord, edge or weld) with which
    every combination passes or, when none is enough, several together."""
    if te.is_end(data):
        return te.alternatives(data, units)
    old = build(data, units)

    def attempt(change: Callable[[GussetJoint, dict[str, Any], CheckResult], bool],
                steps: int) -> list[str]:
        new, joint = copy.deepcopy(dict(data)), old
        for _ in range(steps):
            res = run(new, units)
            if res.ok:
                return _changes(data, old, new, units)
            failing = [c for c in res.all_checks() if c.applicable and c.status.value == "ng"]
            if not change(joint, new, max(failing, key=lambda c: c.ratio)):
                return []
            joint = build(new, units)
        return []

    def thicker(joint: GussetJoint, new: dict[str, Any], _: CheckResult) -> bool:
        size = _next(PLATES, joint.thickness)
        new["gusset"]["thickness"] = size
        return bool(size)

    def heavier(joint: GussetJoint, new: dict[str, Any], _: CheckResult) -> bool:
        label = _heavier_chord(joint, new)
        new["chord"]["section"] = label
        return bool(label)

    singles: tuple[Callable[[GussetJoint, dict[str, Any], CheckResult], bool], ...] = (
        thicker, heavier, lambda j, n, _: _longer(j, n, units),
        lambda j, n, _: _chord_joint_step(j, n, units))
    found: list[str] = []
    for change in singles:
        try:
            text = ", ".join(attempt(change, 8))
        except ValueError:
            continue
        if text and text not in found:
            found.append(text)
    if found:
        return [tr("Con este cambio cumple en todas las combinaciones: {change}.", change=t)
                for t in found]
    try:
        both = attempt(lambda j, n, c: _step(c, j, n, units), MAX_STEPS)
    except ValueError:
        both = []
    return [tr("Con estos cambios juntos cumple en todas las combinaciones: {change}.",
               change="; ".join(both))] if both else []


def _label(block: Mapping[str, Any]) -> str:
    return ("2" if str(block.get("kind")).startswith("double") else "") \
        + (_text(block.get("section")) or "?")


def _chord_label(data: Mapping[str, Any]) -> str:
    return ("2" if chord_kind(data) == "angles" else "") \
        + (_text((data.get("chord") or {}).get("section")) or "?")


def summary(data: Mapping[str, Any]) -> str:
    """One line for the project tree."""
    names = list(dict.fromkeys(_label(member_block(data, s)) for s in sides(data)))
    if te.role(data) == "column":
        return tr("{members} con cartela contra {column}", members=" + ".join(names),
                  column=te.block(data, "column")["section"])
    if te.role(data) == "seat":
        return tr("{members} con cartela sobre {chord}, en un asiento",
                  members=" + ".join(names), chord=_chord_label(data))
    if te.spliced(data):
        return tr("{members} en {config} con cartela sobre {chord} empalmado",
                  members=" + ".join(names), config=configuration(data).upper(),
                  chord=_chord_label(data))
    return tr("{members} en {config} con cartela sobre {chord}", members=" + ".join(names),
              config=configuration(data).upper(), chord=_chord_label(data))


# -- report ----------------------------------------------------------------------------
def _chord_text(data: Mapping[str, Any], joint: GussetJoint, ends: bool = False) -> str:
    c, chord = data["chord"], joint.chord
    grade = chord.shape.grade if isinstance(chord, HSSChord) else chord.grade
    text = f"{_chord_label(data)}, {grade}; "
    if isinstance(chord, HSSChord):
        text += tr("la cartela atraviesa el tubo y se suelda a sus dos caras con filetes de {w}"
                   if chord.through else "cartela soldada a la cara con dos filetes de {w}",
                   w=c.get("weld"))
        if ends:
            return text
        return text + (tr("; continuo") if chord.end is None else
                       tr("; extremo abierto a {d} de la cartela", d=c.get("end_distance")))
    if isinstance(chord, TeeChord):
        return text + (tr("cartela a tope con el alma, con penetración completa (CJP)")
                       if chord.throat <= 0 else
                       tr("cartela a tope con el alma, con garganta de {t}", t=c.get("throat")))
    text += tr("cartela entre las alas menores" if chord.short_leg else
               "cartela entre las alas mayores")
    if chord.bolts is not None:
        return text + tr("; {lines} × {rows} pernos de {bolt} a {pitch}", lines=chord.bolts.lines,
                         rows=chord.bolts.rows, bolt=_bolt_text(c), pitch=c.get("pitch"))
    text += tr("; filetes de {w} en las puntas de las alas", w=c.get("weld"))
    if chord.heel_length > 0:
        text += tr(" y de {l} de largo en los talones", l=c.get("heel_length"))
    return text


def _member_text(b: Mapping[str, Any], m: JointMember, units: UnitSystem,
                 chord: bool = False) -> str:
    from openconex.report.builder import fmt

    text = tr("{section}, {grade}; punta a {tip} del nudo" if chord else
              "{section}, {grade}, a {angle}° del cordón; punta a {tip} del nudo",
              section=_label(b), grade=m.grade, angle=f"{m.angle:g}",
              tip=fmt(m.tip, Kind.LENGTH, units))
    if m.offset:
        text += tr("; su eje cruza el del cordón a {d} del nudo", d=b.get("offset"))
    if m.lap is not None:
        text += tr("; placa de {t} × {b} soldada en su ranura con 4 filetes de {w} × {l}, el tubo "
                   "a {free} del último perno", t=b.get("lap_thickness"), b=b.get("lap_width"),
                   w=b.get("weld"), l=b.get("weld_length"), free=b.get("lap_free"))
    elif m.section.kind is BraceKind.HSS:
        text += tr("; ranurado y soldado con 4 filetes de {w} × {l}", w=b.get("weld"),
                   l=b.get("weld_length"))
    if m.fillets is not None:
        text += tr("; filetes de {w}, {a} en el talón y {b} en la punta del ala de cada ángulo",
                   w=b.get("weld"), a=b.get("weld_heel"), b=b.get("weld_toe"))
        if m.fillets.end:
            text += tr(", y transversal en su extremo")
    if m.bolts is not None:
        text += tr("; {lines} × {rows} pernos de {bolt} a {pitch}", lines=m.bolts.lines,
                   rows=m.bolts.rows, bolt=_bolt_text(b), pitch=b.get("pitch"))
    if m.connector_spacing > 0:
        text += tr("; conectores cada {s}", s=b.get("connector_spacing"))
    return text


def _data_rows(data: Mapping[str, Any], joint: te.AnyJoint, units: UnitSystem) -> list:
    g, whole, joint = data["gusset"], joint, te.base_of(joint)
    config = tr(CONFIGURATIONS[configuration(data)]) if te.role(data) == "joint" else \
        tr(te.CONFIGURATIONS[te.role(data)][te.configuration(data)])
    rows = [["Configuración", config]]
    if te.role(data) != "column":
        rows.append(["Cordón", _chord_text(data, joint, te.role(data) == "seat")])
    for side, m in joint.members.items():
        if te.role(data) == "column" and side != "middle":
            m = replace(m, angle=90.0 - m.angle)
        rows.append([te.member_title(data, side),
                     _member_text(member_block(data, side), m, units,
                                  te.role(data) == "column" and side == "middle")])
    if te.is_end(data):
        rows += te.data_rows(data, whole)
    rows.append(["Cartela", tr("{t}, {grade}; {edge} más allá de cada unión y {side} a sus lados",
                               t=g.get("thickness"), grade=joint.grade, edge=g.get("edge"),
                               side=g.get("side"))])
    rows.append(["Geometría que resulta", "; ".join(
        f"{name} = {value}" for name, value in geometry(whole, units))])
    return rows


def _loads_blocks(data: Mapping[str, Any], results: JointResults, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    keys = [k for k in used_keys(data) if k != "V0" or shear_given(data)]
    heads = [case_label(data, k) for k in keys]
    values = case_values(data, units)
    rows = [[name, str(c.get("type", "")), *[fmt(values[name][k], key_kind(k), units)
                                             for k in keys]]
            for c in data.get("cases") or [] for name in [_text(c.get("name"))]]
    combos = [[r.combo.name, r.combo.method.value,
               combination_text(r.combo.factors) if r.combo.factors else "—",
               *[fmt(r.combo.values.get(k, 0.0), key_kind(k), units) for k in keys]]
              for r in results.combos]
    end = {"seat": "P es la fuerza de cada barra y N0 la del cordón, positivas en tracción; V0, el "
                   "cortante del cordón, positivo hacia la cartela. La reacción y la fuerza "
                   "horizontal del asiento salen del equilibrio.",
           "column": "P es la fuerza de cada barra, positiva en tracción. Las fuerzas en la "
                     "columna salen del equilibrio."}.get(te.role(data))
    out: list = [("h2", "Cargas"), ("p", end, "")] if end else [
        ("h2", "Cargas"),
        ("p", "P es la fuerza de cada barra y N0 la del cordón a la izquierda del nudo, positivas "
              "en tracción. M0 es el momento del cordón a la izquierda, positivo si comprime el "
              "lado de la cartela. F0 y H0 son la carga aplicada en el nudo: perpendicular al "
              "cordón, positiva hacia la cartela, y a lo largo de él, positiva a la derecha. El "
              "lado derecho del cordón sale del equilibrio.", "")]
    if not end and not shear_given(data):
        out.append(("p", "Sin V0 en los casos de carga, la fuerza perpendicular al cordón se "
                         "reparte por mitades a cada lado del nudo.", "note"))
    return [*out, ("table", ["Caso", "Tipo", *heads], rows, set()),
            ("table", ["Combinación", "Método", "Factores", *heads], combos, set())]


def force_blocks(joint: GussetJoint, f: GussetJointForces, units: UnitSystem) -> list:
    """What the gusset hands to the chord and the forces of the chord on each side."""
    from openconex.report.builder import fmt as number

    F, M = Kind.FORCE, Kind.MOMENT

    def fmt(value: float, kind: Kind) -> str:
        return number(0.0 if abs(value) < (1.0 if kind is F else 100.0) else value, kind, units)

    e, right = edge_forces(joint, f), chord_right(joint, f)
    rows = [[tr(MEMBER_TITLES[side]), fmt(f.of(side), F)] for side in joint.members]
    return [("table", ["Barra", "P"], rows, {1}),
            ("table", ["Fuerzas en el nudo", "N", "V", "M"], [
                [tr("De la cartela al cordón, en su borde"), fmt(e.N, F), fmt(e.V, F),
                 fmt(e.M, M)],
                [tr("Cordón a la izquierda"), fmt(f.chord.N, F), fmt(f.chord.V, F),
                 fmt(f.chord.M, M)],
                [tr("Cordón a la derecha"), fmt(right.N, F), fmt(right.V, F), fmt(right.M, M)]],
             {1, 2, 3}),
            ("p", tr("Momento de las barras respecto al eje del cordón en el nudo: {m}. La mitad "
                     "se suma al momento del cordón a cada lado.",
                     m=fmt(node_moment(joint, f), M)), "note"),
            ("p", "En la cartela, N es perpendicular al cordón (positiva si se aleja de él) y V va "
                  "a lo largo de él; en el cordón, N es su fuerza axial y V su cortante.", "note")]


PARTIAL = (
    "Plano parcial de corte: AISC 360-22 no trae esta verificación con ese nombre. Sale de los "
    "ensayos de cartelas de puentes del proyecto NCHRP 12-84: junto a una diagonal comprimida, la "
    "cartela compacta puede fluir por corte a lo largo del cordón o de la barra vecina antes de "
    "que su sección de Whitmore pandee. El programa usa 0.60 F_y L t / cos θ con los factores de "
    "compresión (φ = 0.90, Ω = 1.67), y su resultado cuenta en el veredicto.")


EDGE_TITLES = {"N": "N, perpendicular al cordón", "V": "V, a lo largo del cordón",
               "M": "M, respecto al centro del borde"}
COLUMN_TITLES = {**EDGE_TITLES, "N": "N, perpendicular a la columna",
                 "V": "V, a lo largo de la columna"}


def _statics_blocks(joint: te.AnyJoint, combo: Combination, r, units: UnitSystem) -> list:
    """Forces of the model next to those of the calculation."""
    from openconex.report.builder import fmt

    if isinstance(joint, te.SplicedChordJoint):
        from openfemconex.gj_splice_fem import comparison

        rows = [[PIECE_TITLES[part, key], fmt(a, Kind.FORCE, units), fmt(b, Kind.FORCE, units)]
                for part, key, a, b in comparison(joint, combo.forces(joint), r)]
        out: list = [
            ("table", ["Del cordón a la cartela y a la placa", "Cálculo", "FEM"], rows, {1, 2}),
            ("p", "Las fuerzas de los tramos salen del equilibrio y deben coincidir. Comprueban "
                  "que el modelo lleva las cargas de la combinación.", "note")]
        if joint.plate is not None:
            out.append(("p", "La fuerza de la placa puede ser distinta. El cálculo toma la "
                             "cartela y la placa como una sola sección; en el modelo la placa "
                             "recibe menos si sus pernos ceden más que la soldadura de la "
                             "cartela, y la cartela toma la diferencia.", "note"))
        return out
    if isinstance(joint, te.TrussSeat):
        from openfemconex import gj_seat_fem

        rows = [[SEAT_TITLES.get(key) or EDGE_TITLES[key],
                 *(fmt(v, Kind.MOMENT if key == "M" else Kind.FORCE, units) for v in values)]
                for key, *values in gj_seat_fem.comparison(joint, combo.forces(joint), r)]
        rows.append(["Centro de la presión, desde el centro del asiento", "0",
                     fmt(r.centre[0], Kind.LENGTH, units) if r.pressed > 1.0 else "—"])
        out = [("table", ["Fuerzas en el apoyo y de la cartela al cordón", "Equilibrio", "FEM"],
                rows, {1, 2}),
               ("p", "Estas fuerzas salen del equilibrio y deben coincidir. Comprueban que el "
                     "modelo lleva las cargas de la combinación.", "note")]
        if joint.stiffeners is not None:
            out.append(("p", "Con rigidizadores, N y M del borde de la cartela son distintos: una "
                             "parte de la reacción entra a la cartela por los rigidizadores.",
                        "note"))
        return out
    column = isinstance(joint, te.TrussColumnGusset)
    if column:
        from openfemconex.gj_column_fem import comparison as interface_comparison
    else:
        from openfemconex.gj_fem import interface_comparison

    titles = COLUMN_TITLES if column else EDGE_TITLES
    rows = [[titles[key], *(fmt(v, Kind.MOMENT if key == "M" else Kind.FORCE, units)
                            for v in values)]
            for key, *values in interface_comparison(joint, combo.forces(joint), r)]
    return [("table", ["De la cartela a la columna" if column else "De la cartela al cordón",
                       "Equilibrio", "FEM"], rows, {1, 2}),
            ("p", "El nudo tiene una sola cartela: estas fuerzas salen del equilibrio y deben "
                  "coincidir. Comprueban que el modelo lleva las cargas de la combinación.",
             "note")]


SEAT_TITLES = {"R": "Reacción del asiento (compresión positiva)",
               "H": "Fuerza horizontal en los pernos del asiento"}
PIECE_TITLES = {
    ("left", "N"): "Tramo izquierdo, a lo largo de su eje (tracción +)",
    ("left", "V"): "Tramo izquierdo, perpendicular a su eje",
    ("right", "N"): "Tramo derecho, a lo largo de su eje (tracción +)",
    ("right", "V"): "Tramo derecho, perpendicular a su eje",
    ("plate", "F"): "Placa de las alas en el corte (tracción +)"}


def _fem_blocks(joint: te.AnyJoint, combo: Combination, side, units: UnitSystem,
                figures: Mapping[str, Any], figure_base: str) -> list:
    """Results, figures and checks of the CalculiX model of one combination."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block

    r = side.results
    out: list = [("h3", "Modelo CalculiX")]
    if not r.converged:
        out.append(("p", tr("El análisis no convergió: llegó al {pct} % de la carga. Los "
                            "resultados son los del último incremento resuelto.",
                            pct=f"{100 * r.fraction:.0f}"), "ng"))
    out += _statics_blocks(joint, combo, r, units)
    rows, column = [], isinstance(joint, te.TrussColumnGusset)
    for who in r.sideways:
        title = tr((te.MEMBER_TITLES if column else MEMBER_TITLES)[who])
        rows += [[tr("{member}: desplazamiento en su eje", member=title),
                  fmt(r.axial[who], Kind.LENGTH, units)],
                 [tr("{member}: desplazamiento fuera del plano", member=title),
                  fmt(abs(r.sideways[who]), Kind.LENGTH, units)]]
    rows += [["Deformación plástica máxima", f"{100 * max(r.peeq.values(), default=0.0):.2f} %"],
             ["Incrementos y tiempo de CalculiX", f"{r.increments}, {r.seconds:.0f} s"]]
    if side.model.contacts:
        rows.insert(-1, ["Presión de contacto máxima", fmt(r.pressure, Kind.STRESS, units)])
    if pulls := getattr(r, "seat_bolts", None):
        rows.insert(-1, ["Tracción del perno más cargado del asiento",
                         fmt(max(q[0] for q in pulls), Kind.FORCE, units)])
    if not (column or isinstance(joint, te.SplicedChordJoint)) and isinstance(
            te.base_of(joint).chord, HSSChord):
        rows.insert(-1, ["Indentación de la cara del cordón",
                         fmt(r.indentation, Kind.LENGTH, units)])
    out.append(("table", ["Resultado", "FEM"], rows, {1}))
    vtu = side.vtu
    figs = [(c, f"{figure_base}{f}") for c, f in figures.get(
        vtu.name if vtu is not None else "", []) if f]
    if figs:
        out.append(("figs", "Resultados del modelo", figs, False))
    return [*out, ("h3", "Verificaciones con demandas del FEM"), _checks_block(side.checks, units)]


def report_blocks(data: Mapping[str, Any], results: JointResults, units: UnitSystem,
                  info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> list:
    """Calculation report of one joint, as the blocks of ``openfemconex.report``: data, loads,
    layout, then for each combination the CalculiX model, the forces and the checks with their
    traces, the curves of the members and the common closing. ``fem_figures``: those of
    ``gusset_joint_scene.render_figures`` and, under ``curves``, those of
    ``gj_curves.curve_figures``."""
    from openfemconex.gusset_joint_advice import (
        installation_notes,
        limitations,
        recommendations,
    )
    from openfemconex.report import _checks_block, _traces_block, check_title, closing_blocks

    joint = build(data, units)
    fem_figures = fem_figures or {}
    solved = any(r.fem for r in results.combos) or bool(results.curves)
    name = data.get("name") or tr("Nudo con cartela")
    worst = governing(results.all_checks())
    title = tr("nudo de armadura con cartela, {title}",
               title=tr(CONFIGURATIONS[configuration(data)])) if not te.is_end(data) \
        else te.title(data)
    norms = "AISC 360-22 (Capítulos D, E, F, G, H y J), Manual de AISC 16.ª ed. y Guía de " \
            "Diseño 29 de AISC"
    if te.is_end(data):
        norms = te.norms(joint)
    elif isinstance(joint.chord, HSSChord):
        norms = "AISC 360-22 (Capítulos D, E, F, G, H, J y K), Manual de AISC 16.ª ed. y Guías " \
                "de Diseño 24 (2.ª ed.) y 29 de AISC"
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", f"{name}: {title}"),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", norms),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", "Modelo CalculiX de las combinaciones marcadas y cálculo analítico de todas."
         if solved else "Cálculo analítico.", "note"),
        ("verdict", results.ok, tr(". Rige: {check} ({combo}), ratio {ratio}.",
                                   check=check_title(worst), combo=tr(worst.combo),
                                   ratio=f"{worst.ratio:.2f}") if worst else "."),
        ("h2", "Datos"),
        ("table", ["Elemento", "Datos"], _data_rows(data, joint, units), set()),
    ]
    blocks += [("p", text, "ng") for text in warnings(joint, data)]
    if picture:
        blocks.append(("figs", "Conexión", [("Vista 3D", f"{figure_base}conexion.png")], False))
    if figures:
        blocks.append(("figs", "Esquemas",
                       [(t, f"{figures}/{png}") for t, png in te.figures(data)]
                       if te.is_end(data) else
                       [("Geometría del nudo", f"{figures}/gj_geometria.png"),
                        ("Signos de las fuerzas", f"{figures}/gj_signos.png"),
                        ("Secciones de la cartela que se verifican",
                         f"{figures}/gj_cartela.png")], False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    blocks += _loads_blocks(data, results, units)
    blocks += [("h2", "Disposición y límites"),
               ("p", "Separaciones y bordes de los pernos (§J3.4 y §J3.5), tamaños y largos de los "
                     "filetes (§J2.2b), barras que chocan o que se salen de la cartela y límites "
                     "del cordón. No dependen de la carga; si una no cumple, el nudo no cumple.",
                ""),
               _checks_block(results.detailing, units), _traces_block(results.detailing, units)]
    for r in results.combos:
        c = r.combo
        blocks.append(("h2", tr("Combinación {name} ({method})", name=c.name,
                                method=c.method.value)))
        if r.worst:
            blocks.append(("verdict", r.ok, tr(" · rige: {check} (ratio {ratio})",
                                               check=check_title(r.worst),
                                               ratio=f"{r.worst.ratio:.2f}")))
        for side in r.fem:
            blocks += _fem_blocks(joint, c, side, units, fem_figures, figure_base)
        if solved and not r.fem:
            blocks.append(("p", "Esta combinación no se resolvió con CalculiX: solo tiene "
                                "las verificaciones analíticas.", "note"))
        blocks += [("h3", "Fuerzas en el nudo"),
                   *(te.force_blocks(data, joint, c.forces(joint), units) if te.is_end(data) else
                     force_blocks(joint, c.forces(joint), units)),
                   ("h3", "Verificaciones analíticas"), _checks_block(r.checks, units)]
        if any(x.id.endswith(".partial_shear") for x in r.checks):
            blocks.append(("p", PARTIAL, "note"))
        blocks += [("h3", "Traza de cálculo"), _traces_block(r.checks, units)]
    if results.curves:
        from openfemconex.gj_curves import curve_blocks

        pngs = {k: f"{figure_base}{f}" for k, f in (fem_figures.get("curves") or {}).items()}
        blocks += curve_blocks(results.curves, units, pngs)
    rows = [summary_row(r.combo.name, bool(r.fem), r.fem_checks, r.checks)
            for r in results.combos]
    rows.append(summary_row(tr("Disposición y límites"), False, [], results.detailing))
    advice = recommendations(results.all_checks())
    if not results.ok:
        found = alternatives(data, units)
        if found:
            advice.append((tr("Cambios con los que cumplen las verificaciones analíticas"), found))
    return blocks + closing_blocks(results.ok, rows, advice,
                                   [*installation_notes(data, joint), *own_sections.notes(data)],
                                   "Requisitos de instalación", limitations(joint))


def report_html(data: Mapping[str, Any], results: JointResults, units: UnitSystem,
                info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: Mapping[str, Any], results: JointResults,
                units: UnitSystem, info: Mapping[str, Any], figures: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    return write_docx(report_blocks(data, results, units, info, figures, "", picture, fem_figures),
                      path, figure_dir)
