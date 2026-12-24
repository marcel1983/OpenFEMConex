# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Truss joints with a gusset whose chord is spliced or that support the truss.

They are entries of :mod:`openfemconex.gusset_joint_project` (``type`` ``gusset_joint``) with
these data:

* ``role``: ``joint`` (default), ``seat`` (the truss rests on a seat) or ``column`` (its gusset
  is joined to a W column). The chord of a seat ends on the left; ``configuration`` is ``d``
  (a diagonal) or ``n`` (a post and a diagonal). Against a column, ``middle`` is the chord,
  ``left`` the lower diagonal and ``right`` the upper one (``configuration`` ``lower``,
  ``upper`` or ``both``), with their ``angle`` from the chord;
* ``splice`` (``role`` ``joint``, chord of angles or of a WT): ``on``; ``section_right`` (empty:
  that of ``chord``), ``slope_left`` and ``slope_right`` [°], ``cut`` from the node, ``gap``
  between the pieces, ``shift`` between their heels, ``web_end`` of the bolts of the chord, and
  the plate under the outstanding legs, optional: ``plate``, ``plate_thickness``,
  ``plate_width``, ``plate_grade``, ``plate_joint`` (``bolts`` or ``weld``), ``bolt_*``,
  ``rows``, ``lines``, ``pitch``, ``gage``, ``gage_heel``, ``end``, ``edge``, ``weld``,
  ``weld_length`` and ``filler_developed``;
* ``seat``: ``side`` (``away``: on the face of the chord away from the gusset; ``gusset``:
  beyond the gusset, on its side), ``length``, ``offset`` and ``chord_end`` (empty: chosen by
  the program); ``plate`` with ``plate_*``; ``bolts`` with ``bolt_*``, ``rows``, ``pitch`` and
  ``gage``; ``sliding`` with ``slot``, ``movement`` and ``friction``; ``stiffeners`` with
  ``stiffener_*``; ``k``; ``share`` of the moment that the diagonal takes [%]; and ``support``
  (``column``, ``beam`` or ``concrete``) with its data;
* ``column``: ``section``, ``grade``, ``side`` (``flange`` or ``web``), ``near_end``,
  ``backed``, ``node`` (``face`` or ``axis``), ``connection`` (``weld``, ``plate``, ``angles``
  or ``end_plate``) and its data.

The checks are those of OpenConex (:mod:`openconex.connections.truss.chord_splice`,
:mod:`~openconex.connections.truss.seat` and :mod:`~openconex.connections.truss.column_gusset`).
Each one has a CalculiX model (:mod:`openfemconex.gj_splice_fem`,
:mod:`openfemconex.gj_seat_fem` and :mod:`openfemconex.gj_column_fem`).
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any

from openconex.connections.bracing.corner import GussetShear, GussetWeld
from openconex.connections.column_on_beam.support import BasePlate, ColumnSection, ColumnWeld
from openconex.connections.truss.chord_splice import (
    ChordPiece,
    FlangePlate,
    PlateSide,
    SplicedChordJoint,
    _axes,
    check_spliced_chord,
    chord_beyond,
    cut_forces,
    spliced_chord_detailing,
)
from openconex.connections.truss.column_gusset import (
    GussetEndPlate,
    TrussColumnGusset,
    check_truss_column_gusset,
    column_moment,
    truss_column_detailing,
)
from openconex.connections.truss.gusset_joint import (
    AngleChord,
    GussetJoint,
    GussetJointForces,
    HSSChord,
    JointMember,
    TeeChord,
    edge_forces,
    gusset_outline,
)
from openconex.connections.truss.seat import (
    SeatBeam,
    SeatBolts,
    SeatColumn,
    SeatConcrete,
    SeatForces,
    SeatPlate,
    SeatStiffeners,
    Slide,
    TrussSeat,
    check_truss_seat,
    seat_joint_forces,
    seat_reaction,
    truss_seat_detailing,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.model import IShape
from openconex.kernel.anchors import Edges
from openconex.units import Kind, UnitSystem

from openfemconex.bracing_project import _bolt, _bolt_text, _int, _link, _number, _steel
from openfemconex.column_on_beam_project import _beam, _column
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.end_plate_project import _Reader, _text
from openfemconex.i18n import tr

__all__ = ["COLUMN", "CONFIGURATIONS", "KINDS", "MEMBER_TITLES", "SEAT", "SPLICE", "AnyJoint",
           "alternatives", "base_of", "block", "build", "case_keys", "check", "data_rows",
           "force_blocks", "forces", "geometry", "is_end", "layout", "member_title",
           "new_connection", "notes", "role", "scope", "spliced", "support_data", "title",
           "warnings"]

AnyJoint = GussetJoint | SplicedChordJoint | TrussSeat | TrussColumnGusset
KINDS = {"plate_joint_seat": "seat", "plate_joint_column": "column"}
"""Keys of the Agregar conexión dialog of the supports of the truss, and their role."""
CONFIGURATIONS = {
    "seat": {"d": "Una diagonal", "n": "Un montante y una diagonal"},
    "column": {"lower": "Cordón y diagonal inferior", "upper": "Cordón y diagonal superior",
               "both": "Cordón y dos diagonales"}}
SIDES = {"d": ("right",), "n": ("middle", "right"), "lower": ("left", "middle"),
         "upper": ("middle", "right"), "both": ("left", "middle", "right")}
MEMBER_TITLES = {"left": "Diagonal inferior", "middle": "Cordón", "right": "Diagonal superior"}
"""Of the members of a joint to a column."""
SUPPORTS = {"column": "Placa superior de una columna", "beam": "Ala de una viga W",
            "concrete": "Concreto"}
CONNECTIONS = {"weld": "Soldada con filetes", "plate": "Placa simple empernada",
               "angles": "Ángulos dobles empernados", "end_plate": "Placa de extremo"}
_BOLTS = {"bolt_diameter": "3/4 in", "bolt_grade": "ASTM F3125 Gr. A325", "bolt_threads": "X"}
PLATE_GRADE = "ASTM A572 Gr. 50"

SPLICE: dict[str, Any] = {
    "on": False, "section_right": "", "slope_left": 0.0, "slope_right": 0.0, "cut": "0 in",
    "gap": "1/2 in", "shift": "0 in", "web_end": "1 1/2 in", "plate": True,
    "plate_thickness": "1/2 in", "plate_width": "", "plate_grade": PLATE_GRADE,
    "plate_joint": "bolts", **_BOLTS, "rows": 3, "lines": 1, "pitch": "3 in",
    "gage": "2 1/2 in", "gage_heel": "1 3/4 in", "end": "1 1/2 in", "edge": "1 1/2 in",
    "weld": "1/4 in", "weld_length": "8 in", "filler_developed": False}
SEAT: dict[str, Any] = {
    "side": "away", "length": "6 in", "offset": "", "chord_end": "", "k": 1.2, "share": 0.0,
    "plate": False, "plate_thickness": "1/2 in", "plate_width": "10 in", "plate_weld": "1/4 in",
    "plate_grade": PLATE_GRADE, "bolts": True, **_BOLTS, "rows": 1, "pitch": "3 in",
    "gage": "4 in", "sliding": False, "slot": "2 1/2 in", "movement": "3/4 in", "friction": 0.2,
    "stiffeners": False, "stiffener_thickness": "3/8 in", "stiffener_width": "2 1/2 in",
    "stiffener_length": "5 in", "stiffener_weld": "3/16 in", "stiffener_grade": PLATE_GRADE,
    "support": "column", "section": "W8X31", "grade": "", "turned": False,
    "cap_length": "10 in", "cap_width": "10 in", "cap_thickness": "1/2 in",
    "cap_grade": PLATE_GRADE, "column_weld": "1/4 in",
    "parallel": False, "beam_end": False, "beam_stiffened": False,
    "fc": "4 ksi", "area_ratio": 2.0, "hef": "8 in", "edge_end": "8 in", "edge_inner": "",
    "edge_left": "8 in", "edge_right": "8 in", "depth": "18 in", "cracked": True,
    "grout": False}
COLUMN: dict[str, Any] = {
    "section": "W10X49", "grade": "", "side": "flange", "near_end": False, "backed": False,
    "node": "face", "connection": "plate", "weld": "1/4 in", "setback": "1/2 in", **_BOLTS,
    "rows": 4, "pitch": "3 in", "lev": "1 1/2 in", "leh": "1 1/2 in", "a": "3 in",
    "thickness": "3/8 in", "plate_grade": PLATE_GRADE, "angle_leg": "4 in",
    "gage": "5 1/2 in", "plate_width": "8 in", "plate_length": ""}
_BLOCKS = {"splice": SPLICE, "seat": SEAT, "column": COLUMN}
_SUPPORT_SECTIONS = {"column": "W8X31", "beam": "W12X40", "concrete": ""}
TUBE_SEAT = {"plate": True, "plate_width": "14 in", "gage": "11 in", "cap_width": "16 in",
             "chord_end": "12 in"}
"""Data of a seat under a tube: a wide plate, with its bolts beside the tube, and the end of
the tube far from the gusset."""


def support_data(kind: str) -> dict[str, Any]:
    """Usual data of a seat on a column, a beam or concrete."""
    out = {"support": kind, "section": _SUPPORT_SECTIONS[kind], "grade": "",
           **{k: SEAT[k] for k in ("bolt_grade", "grout", "length", "rows", "pitch", "gage")}}
    if kind == "concrete":
        out.update(bolt_grade="ASTM F1554 Gr. 36", grout=True, plate=True, length="8 in")
    if kind == "beam":  # two rows, one on each side of its web
        out.update(length="8 in", rows=2, pitch="5 in")
    return out


def role(data: Mapping[str, Any]) -> str:
    found = str(data.get("role") or "joint")
    return found if found in CONFIGURATIONS else "joint"


def block(data: Mapping[str, Any], name: str) -> dict[str, Any]:
    """The data of ``splice``, ``seat`` or ``column``, with those that are not given."""
    return {**_BLOCKS[name], **(data.get(name) or {})}


def can_splice(data: Mapping[str, Any]) -> bool:
    return role(data) == "joint" and (data.get("chord") or {}).get("kind") != "hss"


def spliced(data: Mapping[str, Any]) -> bool:
    return can_splice(data) and bool(block(data, "splice")["on"])


def is_end(data: Mapping[str, Any]) -> bool:
    """The entry is of this module."""
    return role(data) != "joint" or spliced(data)


def configuration(data: Mapping[str, Any]) -> str:
    """Of a support: the first one of its role when the given one is not of it."""
    known = CONFIGURATIONS[role(data)]
    given = str(data.get("configuration") or "")
    return given if given in known else next(iter(known))


def sides(data: Mapping[str, Any]) -> tuple[str, ...]:
    return SIDES[configuration(data)]


def member_title(data: Mapping[str, Any], side: str) -> str:
    from openfemconex.gusset_joint_project import MEMBER_TITLES as INNER

    return (MEMBER_TITLES if role(data) == "column" else INNER)[side]


def title(data: Mapping[str, Any]) -> str:
    """What the joint is, for the report."""
    if role(data) == "seat":
        return tr("apoyo de armadura sobre un asiento, {title}",
                  title=tr(CONFIGURATIONS["seat"][configuration(data)]).lower())
    if role(data) == "column":
        return tr("apoyo de armadura contra una columna, {title}",
                  title=tr(CONFIGURATIONS["column"][configuration(data)]).lower())
    from openfemconex.gusset_joint_project import CONFIGURATIONS as INNER
    from openfemconex.gusset_joint_project import configuration as inner

    return tr("nudo de armadura con el cordón empalmado en la cartela, {title}",
              title=tr(INNER[inner(data)]))


def case_keys(data: Mapping[str, Any]) -> tuple[str, ...]:
    """Load columns of a support, besides those of its members."""
    return ("N0", "V0") if role(data) == "seat" else ()


_CASES: dict[str, dict[str, dict[str, str]]] = {
    "seat": {"D": {"PR": "-80 kN", "N0": "56.6 kN"}, "L": {"PR": "-60 kN", "N0": "42.4 kN"}},
    "column": {"D": {"PL": "60 kN", "PM": "-42.4 kN"}, "L": {"PL": "45 kN", "PM": "-31.8 kN"}},
}


def new_connection(name: str, kind: str) -> dict[str, Any]:
    from openfemconex import gusset_joint_project as gj

    data = gj.new_connection(name)
    which = KINDS[kind]
    data.update(role=which, configuration=next(iter(CONFIGURATIONS[which])))
    data[which] = copy.deepcopy(_BLOCKS[which])
    data["right"]["same"] = False
    if which == "seat":
        data["chord"]["heel_length"] = "8 in"
    data["cases"] = [{"name": n, "type": n, **v} for n, v in _CASES[which].items()]
    return data


# -- models ------------------------------------------------------------------------------
def base_of(joint: AnyJoint) -> GussetJoint:
    """The gusset with its members. Against a column, its chord is only a stand-in."""
    if isinstance(joint, SplicedChordJoint):
        return joint.base
    return joint if isinstance(joint, GussetJoint) else joint.joint


def _q(b: Mapping[str, Any], key: str, label: str, r: _Reader,
       kind: Kind = Kind.LENGTH) -> float:
    """A value that must be positive."""
    from openfemconex.gusset_joint_project import _need

    return _need(b, key, label, r, kind)


def _pull(joint: AnyJoint, clear: float, units: UnitSystem, free: set[str],
          key: str, rebuild: Callable[[dict[str, JointMember]], AnyJoint]) -> AnyJoint:
    """The members ``free`` moved away until the clearance ``key`` of the layout is
    ``clear``."""
    from openfemconex.gusset_joint_project import _round_up

    for _ in range(40):
        gaps = {(c.id.split(".")[1] if c.id.count(".") > 1 else ""): c.capacity
                for c in _detailing(joint) if c.id.rsplit(".", 1)[-1] == key}
        members = base_of(joint).members
        short = {side: clear - gap for name, gap in gaps.items() if gap < clear - 1e-6
                 for side in ([name] if name else members) if side in free}
        if not short:
            break
        joint = rebuild({side: replace(members[side], tip=_round_up(
            members[side].tip + max(missing, 5.0), units)) for side, missing in short.items()})
    return joint


def _detailing(joint: AnyJoint) -> list[CheckResult]:
    if isinstance(joint, SplicedChordJoint):
        return spliced_chord_detailing(joint)
    if isinstance(joint, TrussSeat):
        return truss_seat_detailing(joint)
    return truss_column_detailing(joint)  # type: ignore[arg-type]


_SPANISH = (
    ("does not reach the gusset", "un tramo del cordón no llega a la cartela: alargue sus bordes"),
    ("limited to 30 degrees", "la pendiente de cada tramo del cordón debe ser de 30° o menos"),
    ("goes beyond the end of the chord", "el asiento pasa del extremo del cordón: aumente la "
                                         "distancia del nudo a ese extremo"),
    ("this seat needs a plate", "este asiento necesita una placa soldada al cordón"),
    ("side of the gusset must end before it", "el asiento del lado de la cartela debe terminar "
                                              "antes de ella: aléjelo del nudo"),
    ("stiffeners go over a seat away", "los rigidizadores van sobre un asiento del lado opuesto a "
                                       "la cartela"),
    ("shares of the moment", "la parte del momento que toma la diagonal debe estar entre 0 y "
                             "100 %"),
    ("slot is shorter", "la ranura es más corta que el perno"),
    ("seat needs bolts", "un asiento fijo sin placa necesita pernos"),
    ("bolts do not fit on the end plate", "los pernos no caben en la placa de extremo"),
    ("at least two rows", "la unión a la columna necesita al menos dos filas de pernos"),
)


def spanish(message: str) -> str:
    return next((tr(text) for key, text in _SPANISH if key in message), message)


def build(data: Mapping[str, Any], units: UnitSystem, r: _Reader,
          members: dict[str, JointMember], free: set[str], clear: float) -> AnyJoint:
    """The OpenConex model of an entry, with its members already read. ``free``: those whose
    end the program places."""
    g = data.get("gusset") or {}
    given = {key: r.need(g, key, "") for key in ("left_edge", "right_edge")  # type: ignore[arg-type]
             if _text(g.get(key))}
    electrode = str(data.get("electrode") or "E70XX")
    make = {"seat": _seat, "column": _column_gusset}.get(role(data), _spliced)
    joint = make(data, units, r, members, free, clear, given, electrode)
    # the geometry has to give the forces of the gusset
    check(joint, GussetJointForces(1.0, 1.0, -1.0), Method.LRFD, "x")
    return joint


# -- spliced chord
def _plate_side(s: Mapping[str, Any], r: _Reader) -> PlateSide:
    from openfemconex.gusset_joint_project import _bolts

    if s["plate_joint"] == "weld":
        return PlateSide(weld=_q(s, "weld", "el filete de la placa de las alas", r,
                                 Kind.THICKNESS),
                         length=_q(s, "weld_length", "el largo de los filetes de la placa de las "
                                                     "alas", r))
    b = _bolts(s, r, _q(s, "end", "la distancia del primer perno al extremo del tramo", r),
               tr("la placa de las alas"))
    _q(s, "gage_heel", "la distancia del talón a los pernos de la placa de las alas", r)
    return PlateSide(b, _q(s, "edge", "la distancia del último perno al extremo de la placa", r))


def _spliced(data: Mapping[str, Any], units: UnitSystem, r: _Reader,
             members: dict[str, JointMember], free: set[str], clear: float,
             given: Mapping[str, float], electrode: str) -> SplicedChordJoint:
    from openfemconex import gusset_joint_project as gj

    s, L = block(data, "splice"), Kind.LENGTH
    c = dict(data.get("chord") or {})
    chords = []
    for label in (c.get("section"), _text(s["section_right"]) or c.get("section")):
        chord = gj._chord({**data, "chord": {**c, "section": label}}, r)
        if isinstance(chord, AngleChord) and chord.bolts is not None:
            chord = replace(chord, bolts=replace(chord.bolts, end=_q(
                s, "web_end", "la distancia del primer perno al extremo del tramo", r)))
        chords.append(chord)
    slopes = [_number(s, f"slope_{side}", 0.0, tr("la pendiente del cordón"))
              for side in ("left", "right")]
    if any(abs(x) > 30 for x in slopes):
        raise ValueError("la pendiente de cada tramo del cordón debe ser de 30° o menos")
    cut, setback = r.q(s["cut"], L, 0.0), r.q(s["gap"], L, 0.0) / 2
    if setback < 0:
        raise ValueError("la separación entre los tramos del cordón no puede ser negativa")
    plate = None
    if s["plate"]:
        grade = _text(s["plate_grade"]) or PLATE_GRADE
        _steel(grade, tr("la placa de las alas"))
        side = _plate_side(s, r)
        first = next(iter(members.values())).gusset.thickness
        width = _q(s, "plate_width", "el ancho de la placa de las alas", r) \
            if _text(s["plate_width"]) else _plate_width(chords, first, side, units)
        plate = FlangePlate(_q(s, "plate_thickness", "el espesor de la placa de las alas", r,
                               Kind.THICKNESS), width, side, side, grade)

    def pieces(plain: GussetJoint) -> list[ChordPiece]:
        out = []
        for i, (chord, slope) in enumerate(zip(chords, slopes, strict=True)):
            key, sign = ("left_edge", 1) if i == 0 else ("right_edge", -1)
            cos = math.cos(math.radians(slope))
            reach = (given.get(key, getattr(plain, key)) + sign * cut) / cos
            if key not in given:
                reach = max(reach, gj._round_up(setback + _fastened(chord), units))
            out.append(ChordPiece(chord, reach, slope, setback))
        return out

    def rebuild(moved: dict[str, JointMember]) -> SplicedChordJoint:
        now = {**members, **moved}
        members.update(now)
        plain = GussetJoint(chords[0], 100.0, 100.0, **now, electrode=electrode)
        left, right = gj._edges(plain, units)
        plain = replace(plain, left_edge=left, right_edge=right)
        return SplicedChordJoint(*pieces(plain), plate, **now, cut=cut,
                                 shift=r.q(s["shift"], L, 0.0),
                                 filler_developed=bool(s["filler_developed"]),
                                 electrode=electrode)

    plain = GussetJoint(chords[0], 100.0, 100.0, **members, electrode=electrode)
    if free:
        members.update(gj._tips(plain, free, clear, units).members)
    joint = rebuild({})
    return _pull(joint, clear, units, free, "clearance", rebuild) if free else joint  # type: ignore[return-value]


def _fastened(chord: AngleChord | TeeChord) -> float:
    """Length of a piece that its fasteners to the gusset need."""
    if isinstance(chord, TeeChord):
        return 200.0
    if chord.bolts is None:
        return max(chord.heel_length, chord.toe_length, 100.0)
    b = chord.bolts
    return b.end + (b.rows - 1) * b.pitch + 1.75 * b.bolt.diameter


def _plate_width(chords: list, tg: float, side: PlateSide, units: UnitSystem) -> float:
    """As wide as the legs with bolts, and a shelf narrower with fillets."""
    from openfemconex.gusset_joint_project import _round_up

    full = []
    for c in chords:
        p = ChordPiece(c, 1e4)
        full.append(2 * p.flange[1] + (tg if isinstance(c, AngleChord) else 0.0))
    if side.bolts is not None:
        return _round_up(min(full) - 5.0, units)
    step = 6.35 if units.length in ("in", "ft") else 5.0
    return step * math.floor((min(full) - 2 * side.weld) / step + 1e-6)


# -- seat
def _seat(data: Mapping[str, Any], units: UnitSystem, r: _Reader,
          members: dict[str, JointMember], free: set[str], clear: float,
          given: Mapping[str, float], electrode: str) -> TrussSeat:
    from openfemconex import gusset_joint_project as gj

    s, L, T = block(data, "seat"), Kind.LENGTH, Kind.THICKNESS
    chord = gj._chord(data, r)
    if isinstance(chord, HSSChord) and chord.end is None:
        chord = replace(chord, end=0.0)
    joint = GussetJoint(chord, 100.0, 100.0, **members, electrode=electrode)
    if free:
        joint = gj._tips(joint, free, clear, units)
    left, right = gj._edges(joint, units)
    length = _q(s, "length", "el largo del asiento", r)
    hung = s["side"] == "gusset"
    if hung:
        left = given.get("left_edge", left)
        offset = r.q(s["offset"], L, -left - length / 2 - gj._round_up(clear, units))
    else:
        offset = r.q(s["offset"], L, 0.0)
        # the gusset stiffens the chord over the seat
        left = max(left, gj._round_up(length / 2 - offset, units))
        right = max(right, gj._round_up(offset + length / 2, units))
    left, right = given.get("left_edge", left), given.get("right_edge", right)
    end = r.q(s["chord_end"], L, max(left, length / 2 - offset))
    if isinstance(chord, HSSChord):
        chord = replace(chord, end=max(end - left, 0.0))
    joint = replace(joint, chord=chord, left_edge=left, right_edge=right)
    plate = bolts = slide = stiffeners = None
    if s["plate"]:
        grade = _text(s["plate_grade"]) or PLATE_GRADE
        _steel(grade, tr("la placa de apoyo"))
        plate = SeatPlate(_q(s, "plate_thickness", "el espesor de la placa de apoyo", r, T),
                          _q(s, "plate_width", "el ancho de la placa de apoyo", r),
                          _q(s, "plate_weld", "el filete de la placa de apoyo", r, T), grade)
    if s["bolts"]:
        rows = _int(s, "rows", tr("las filas de pernos del asiento"), 1)
        bolts = SeatBolts(_bolt(s, r, tr("el diámetro de los pernos")),
                          _q(s, "gage", "la separación de los pernos a través de la armadura", r),
                          rows, _q(s, "pitch", "el paso de los pernos", r) if rows > 1 else 0.0)
    if s["sliding"]:
        mu = _number(s, "friction", 0.2, tr("el coeficiente de fricción"))
        if not 0 <= mu <= 1:
            raise ValueError("el coeficiente de fricción debe estar entre 0 y 1")
        slide = Slide(_q(s, "slot", "el largo de la ranura", r),
                      r.q(s["movement"], L, 0.0), mu)
    if s["stiffeners"] and not hung:
        grade = _text(s["stiffener_grade"]) or PLATE_GRADE
        _steel(grade, tr("los rigidizadores"))
        what = "de los rigidizadores del asiento"
        stiffeners = SeatStiffeners(
            _q(s, "stiffener_thickness", f"el espesor {what}", r, T),
            _q(s, "stiffener_width", f"el ancho {what}", r),
            _q(s, "stiffener_length", f"el largo {what}", r),
            _q(s, "stiffener_weld", f"el filete {what}", r, T), grade)
        room = min(_gusset_height(joint, offset + k * stiffeners.thickness / 2) for k in (-1, 1))
        if stiffeners.length > room + 0.5:
            raise ValueError(tr("los rigidizadores son más altos que la cartela sobre el asiento "
                                "({room} mm): acórtelos o agrande la cartela",
                                room=f"{room:.0f}"))
    share = _number(s, "share", 0.0, tr("la parte del momento que toma la diagonal")) / 100
    seat = TrussSeat(joint, length, _support(s, r), end, offset, plate, bolts, slide, stiffeners,
                     hung, _number(s, "k", 1.2, tr("el factor K de la franja de la cartela")),
                     {"right": share} if share else {})
    if plate is None and seat.through_plate:
        raise ValueError("los pernos del asiento quedan fuera de las alas del cordón: acérquelos o "
                         "ponga una placa de apoyo")
    return seat


def _gusset_height(joint: GussetJoint, x: float) -> float:
    """Height of the gusset over the chord at ``x`` from the node."""
    points = gusset_outline(joint)
    return max((w0 + (w1 - w0) * (x - u0) / (u1 - u0)
                for (u0, w0), (u1, w1) in zip(points, points[1:] + points[:1], strict=True)
                if u0 != u1 and min(u0, u1) <= x <= max(u0, u1)), default=0.0)


def _support(s: Mapping[str, Any], r: _Reader) -> SeatColumn | SeatBeam | SeatConcrete:
    L, T, kind = Kind.LENGTH, Kind.THICKNESS, s["support"]
    if kind == "beam":
        return SeatBeam(_beam(_text(s["section"]), _text(s["grade"])), bool(s["parallel"]),
                        bool(s["beam_end"]), bool(s["beam_stiffened"]))
    if kind == "column":
        column = ColumnSection(_column(_text(s["section"]), _text(s["grade"]),
                                       tr("la columna de apoyo")), not s["turned"])
        grade = _text(s["cap_grade"]) or PLATE_GRADE
        steel = _steel(grade, tr("la placa superior de la columna"))
        what = "de la placa superior de la columna"
        cap = BasePlate(_q(s, "cap_length", f"el largo {what}", r),
                        _q(s, "cap_width", f"el ancho {what}", r),
                        _q(s, "cap_thickness", f"el espesor {what}", r, T), steel.Fy, steel.Fu)
        return SeatColumn(column, cap, ColumnWeld(
            "fillet", _q(s, "column_weld", "el filete de la columna a su placa superior", r, T)))
    if kind != "concrete":
        raise ValueError(tr("apoyo desconocido: {kind}", kind=kind))

    def edge(key: str) -> float | None:
        return r.q(s[key], L) if _text(s[key]) else None

    ratio = _number(s, "area_ratio", 1.0, tr("la relación A2/A1"))
    if ratio < 1:
        raise ValueError("la relación A2/A1 del concreto debe ser 1 o mayor")
    return SeatConcrete(_q(s, "fc", "la resistencia del concreto", r, Kind.STRESS), ratio,
                        _q(s, "hef", "la profundidad de los anclajes", r) if s["bolts"] else 0.0,
                        Edges(edge("edge_left"), edge("edge_right"), edge("edge_end"),
                              edge("edge_inner")),
                        edge("depth"), bool(s["cracked"]), bool(s["grout"]))


# -- column
def _column_gusset(data: Mapping[str, Any], units: UnitSystem, r: _Reader,
                   members: dict[str, JointMember], free: set[str], clear: float,
                   given: Mapping[str, float], electrode: str) -> TrussColumnGusset:
    from openfemconex import gusset_joint_project as gj

    s, T = block(data, "column"), Kind.THICKNESS
    shape = _column(_text(s["section"]), _text(s["grade"]), tr("la columna"))
    if not isinstance(shape, IShape):
        raise ValueError("la columna de este apoyo debe ser un perfil W")
    kind = s["connection"]
    if kind not in CONNECTIONS:
        raise ValueError(tr("unión a la columna desconocida: {kind}", kind=kind))
    grade = _text(s["plate_grade"]) or PLATE_GRADE
    _steel(grade, tr("la unión a la columna"))
    length = setback = 0.0
    connection: Any = None
    rows = 0
    if kind != "weld":
        rows = _int(s, "rows", tr("las filas de pernos de la unión a la columna"), 2)
        length = (rows - 1) * _q(s, "pitch", "el paso de los pernos", r) \
            + 2 * _q(s, "lev", "la distancia vertical al borde", r)
    if kind in ("plate", "angles"):
        setback = _q(s, "setback", "la holgura entre la cartela y la columna", r)
        connection = _link(
            {"bolts": {**s, "spacing": s["pitch"]}, "plate_grade": grade,
             "link": {**s, "outstanding_leg": s["angle_leg"], "lines": 1}},
            "link", "angles" if kind == "angles" else "plates", rows, r,
            tr("la unión a la columna"))
    if kind == "end_plate":
        setback = _q(s, "thickness", "el espesor de la placa de extremo", r, T)

    def link(edge: float) -> Any:
        """The connection on an edge of that length, centred on it."""
        if kind == "weld":
            return GussetWeld(_q(s, "weld", "el filete de la cartela a la columna", r, T))
        if kind == "end_plate":
            long = _q(s, "plate_length", "el largo de la placa de extremo", r) \
                if _text(s["plate_length"]) else max(length, edge)
            return GussetEndPlate(
                _bolt(s, r, tr("el diámetro de los pernos")), rows,
                _q(s, "pitch", "el paso de los pernos", r),
                _q(s, "gage", "el gramil en la columna", r), setback,
                _q(s, "plate_width", "el ancho de la placa de extremo", r), long,
                _q(s, "weld", "el filete de la cartela a la placa de extremo", r, T), grade)
        return GussetShear(connection, (edge - length) / 2)

    def model(now: dict[str, JointMember], top: float, bottom: float) -> TrussColumnGusset:
        return TrussColumnGusset(
            shape, now["middle"], link(top + bottom), now.get("right"), now.get("left"), top,
            bottom, str(s["side"]), setback, 0.0 if s["node"] == "face" else None,
            bool(s["near_end"]), bool(s["backed"]), electrode=electrode)

    def make(now: dict[str, JointMember]) -> TrussColumnGusset:
        # the edge of the gusset covers the members and the connection
        bottom, top = gj._edges(model(now, 100.0, 100.0).joint, units)
        margin = 0.0 if kind == "end_plate" else 25.0
        short = length + margin - top - bottom if length else 0.0
        extra = gj._round_up(short / 2, units) if short > 0 else 0.0
        return model(now, given.get("right_edge", top + extra),
                     given.get("left_edge", bottom + extra))

    def rebuild(moved: dict[str, JointMember]) -> TrussColumnGusset:
        members.update(moved)
        return make(members)

    joint = make(members)
    if free:
        members.update(gj._tips(joint.joint, free, clear, units).members)
        joint = make(members)
        if kind in ("plate", "angles"):
            return _pull(joint, clear, units, free, "clearance_connection", rebuild)  # type: ignore[return-value]
    return joint


# -- forces and checks -------------------------------------------------------------------
def shared_shear(joint: SplicedChordJoint, f: GussetJointForces) -> GussetJointForces:
    """The same forces with equal and opposite shears in both pieces of the chord: they take by
    halves what the members, the load and the bend of the chord leave across it."""
    right = chord_beyond(joint, replace(f, chord=replace(f.chord, V=0.0))).V
    turn = math.radians(joint.chord_left.slope + joint.chord_right.slope)
    return replace(f, chord=replace(f.chord, V=-right / (1.0 + math.cos(turn))))


def forces(joint: AnyJoint, v: Mapping[str, float]) -> GussetJointForces | SeatForces:
    """Forces of a support of the truss, from the load columns."""
    if isinstance(joint, TrussSeat):
        f = SeatForces(v["PL"], v["PM"], v["PR"], v["N0"], v["V0"])
        largest = max(abs(x) for x in (f.left, f.middle, f.right, f.chord))
        H = seat_reaction(joint, f).H
        if joint.slide is not None and abs(H) <= 0.01 * largest:
            # what rounding leaves of forces that balance; nothing holds it in uplift
            f = replace(f, chord=f.chord + H)
        return f
    return GussetJointForces(v["PL"], v["PM"], v["PR"])


_ROLES = {"left": "lower", "middle": "chord", "right": "upper", "left_middle": "lower_chord",
          "middle_right": "chord_upper", "left_right": "lower_upper"}


def _named(joint: AnyJoint, checks: list[CheckResult]) -> list[CheckResult]:
    """Against a column the members are the chord and the diagonals above and below it."""
    if not isinstance(joint, TrussColumnGusset):
        return checks
    out = []
    for c in checks:
        parts = c.id.split(".")
        if parts[0] == "gusset_joint" and len(parts) == 3 and parts[1] in _ROLES:
            c = c.model_copy(update={"id": f"gusset_joint.{_ROLES[parts[1]]}.{parts[2]}"})
        out.append(c)
    return out


def check(joint: AnyJoint, f: Any, method: Method, name: str) -> list[CheckResult]:
    """Limit states of one combination and the checks of each member end without one."""
    if isinstance(joint, SplicedChordJoint):
        found = check_spliced_chord(joint, f, method, name)
    elif isinstance(joint, TrussSeat):
        if isinstance(f, GussetJointForces):
            f = SeatForces(f.left, f.middle, f.right)
        found = check_truss_seat(joint, f, method, name)
    else:
        found = check_truss_column_gusset(joint, f, method, name)  # type: ignore[arg-type]
    return _named(joint, found)


def without_loads(c: CheckResult) -> bool:
    """A size of the plate or angles to a column, which the engine gives with the loads."""
    return c.id.startswith("truss_column.connection.") and c.id.endswith((
        ".weld_size", "_spacing", "_edge", ".support_thickness"))


def count_unchecked(checks: list[CheckResult]) -> list[CheckResult]:
    """Loaded anchors that no LRFD combination checks: the joint does not pass (the engine only
    leaves a note, as the anchors have no ASD strength)."""
    return [c.model_copy(update={"applicable": True})
            if c.id == "truss_seat.anchors_lrfd_only" and c.demand > 0 else c for c in checks]


def layout(joint: AnyJoint) -> list[CheckResult]:
    fixed = [c for c in check(joint, GussetJointForces(), Method.LRFD, DETAIL_COMBO)
             if not c.combo or without_loads(c)]
    return fixed + _named(joint, _detailing(joint))


# -- texts -------------------------------------------------------------------------------
def geometry(joint: AnyJoint, units: UnitSystem) -> list[tuple[str, str]]:
    """(quantity, value) that only these joints have."""
    from openconex.report.builder import fmt

    def size(value: float) -> str:
        return fmt(value, Kind.LENGTH, units)

    if isinstance(joint, SplicedChordJoint):
        out = [(tr("Del corte al extremo de la cartela, a la izquierda"),
                size(joint.chord_left.reach)),
               (tr("Del corte al extremo de la cartela, a la derecha"),
                size(joint.chord_right.reach))]
        if joint.plate is not None:
            p = joint.plate
            out += [(tr("Ancho de la placa de las alas"), size(p.width)),
                    (tr("Largo de la placa de las alas"), size(plate_run(joint, "left")
                                                              + plate_run(joint, "right")))]
        return out
    if isinstance(joint, TrussSeat):
        return [(tr("Del nudo al centro del asiento"), size(joint.offset)),
                (tr("Del nudo al extremo del cordón"), size(joint.end))]
    if isinstance(joint, TrussColumnGusset):
        out = [(tr("Del borde de la cartela al nudo"), size(joint.node))]
        if isinstance(joint.connection, GussetEndPlate):
            out.append((tr("Largo de la placa de extremo"), size(joint.connection.length)))
        return out
    return []


def plate_run(joint: SplicedChordJoint, side: str) -> float:
    """Of the flange plate, from the cut to its end."""
    assert joint.plate is not None
    p, piece = getattr(joint.plate, side), joint.pieces[side]
    if p.bolts is None:
        return piece.setback + p.length
    return piece.setback + p.bolts.end + (p.bolts.rows - 1) * p.bolts.pitch + p.edge


def spliced_plate_outline(joint: SplicedChordJoint) -> list[tuple[float, float]]:
    """Outline of the gusset in (u, w) with its part between the angles of both pieces."""
    points = gusset_outline(joint.base)
    if not isinstance(joint.chord_left.chord, AngleChord):
        return points
    left, right = (_axes(joint, s) for s in ("left", "right"))
    a, b = joint.chord_left, joint.chord_right
    top = [q for q in points if left.of(q)[1] > a.depth + 1.0 or q[0] >= joint.cut]
    top = [q for q in top if right.of(q)[1] > b.depth + 1.0 or q[0] < joint.cut]
    top.sort(key=lambda q: -math.atan2(q[1] - left.o[1], q[0] - joint.cut))
    out = [left.at(a.reach, a.low), left.at(a.reach, a.depth), *top,
           right.at(b.reach, b.depth), right.at(b.reach, b.low), right.at(0.0, b.low),
           left.at(0.0, a.low)]
    return [q for i, q in enumerate(out) if math.dist(q, out[i - 1]) > 1e-3]


def warnings(joint: AnyJoint, data: Mapping[str, Any]) -> list[str]:
    """What the checks cannot decide and the user must confirm."""
    out = []
    if isinstance(joint, SplicedChordJoint) and joint.plate is None:
        out.append(tr("Cordón empalmado sin placa en las alas: la cartela sola pasa toda la fuerza "
                      "del cordón, con su excentricidad."))
    if isinstance(joint, TrussSeat):
        if isinstance(joint.support, SeatConcrete) and joint.bolts is not None:
            out.append(tr("Los anclajes al concreto (ACI 318-19 Capítulo 17) solo se verifican con "
                          "combinaciones LRFD."))
        if isinstance(joint.support, SeatBeam) and joint.support.stiffened:
            out.append(tr("Viga de apoyo con rigidizadores: el programa no los verifica ni "
                          "verifica el alma de la viga."))
    if isinstance(joint, TrussColumnGusset):
        if joint.work_point == 0.0:
            out.append(tr("Nudo en la cara de la columna: la unión no toma el momento de la "
                          "excentricidad. Súmelo al diseño de la columna; el reporte lo da en cada "
                          "combinación."))
        if joint.web_backed:
            out.append(tr("Alma de la columna con otra armadura igual al otro lado: el programa no "
                          "verifica las líneas de fluencia del alma. Confirme que las dos fuerzas "
                          "actúan a la vez."))
    return out


def force_blocks(data: Mapping[str, Any], joint: AnyJoint, f: Any, units: UnitSystem) -> list:
    """Forces of the joint in one combination, by equilibrium."""
    from openconex.report.builder import fmt as number

    F, M = Kind.FORCE, Kind.MOMENT

    def fmt(value: float, kind: Kind = F) -> str:
        return number(0.0 if abs(value) < (1.0 if kind is F else 100.0) else value, kind, units)

    members = base_of(joint).members
    rows = [[tr(member_title(data, side)), fmt(f.of(side))] for side in members]
    out: list = [("table", ["Barra", "P"], rows, {1})]
    if isinstance(joint, SplicedChordJoint):
        right = chord_beyond(joint, f)
        out.append(("table", ["Fuerzas en el nudo", "N", "V", "M"], [
            [tr("Cordón a la izquierda"), fmt(f.chord.N), fmt(f.chord.V), fmt(f.chord.M, M)],
            [tr("Cordón a la derecha"), fmt(right.N), fmt(right.V), fmt(right.M, M)]],
            {1, 2, 3}))
        cuts = []
        for x in cut_forces(joint, f):
            row = [fmt(x.N), fmt(x.M, M), number(x.A, Kind.AREA, units),
                   number(max((x.stress(w) for w in (x.low, x.top)), key=abs), Kind.STRESS, units)]
            if row not in cuts:
                cuts.append(row)
        out += [("table", ["N en el corte", "M respecto al centro de la sección",
                           "Área de cartela y placa", "Esfuerzo mayor en la cartela"], cuts,
                 {0, 1, 2, 3}),
                ("p", "En el corte del cordón, la cartela y la placa de las alas trabajan como una "
                      "sola sección con toda la fuerza que pasa de un lado al otro.", "note")]
        return out
    if isinstance(joint, TrussSeat):
        r = seat_reaction(joint, f)
        rows = [[tr("Reacción del asiento (compresión positiva)"), fmt(r.R)],
                [tr("Fuerza horizontal en el asiento"), fmt(r.H)],
                [tr("Momento que toman el cordón y las barras"), fmt(r.M, M)]]
        if joint.slide is not None:
            rows.append([tr("Fricción del asiento deslizante, μR"), fmt(r.friction)])
        e = edge_forces(joint.joint, seat_joint_forces(joint, f))
        rows.append([tr("De la cartela al cordón: N, V, M"),
                     f"{fmt(e.N)}; {fmt(e.V)}; {fmt(e.M, M)}"])
        return [*out, ("table", ["Fuerzas en el apoyo", "Valor"], rows, {1}),
                ("p", "La reacción y la fuerza horizontal salen del equilibrio del nudo. La "
                      "excentricidad entre la reacción y el nudo la toma el cordón.", "note")]
    assert isinstance(joint, TrussColumnGusset)
    e = edge_forces(joint.joint, f)
    rows = [[tr("N, perpendicular a la columna"), fmt(e.N)],
            [tr("V, a lo largo de la columna"), fmt(e.V)],
            [tr("M, respecto al centro del borde"), fmt(e.M, M)],
            [tr("Momento en el eje de la columna"), fmt(column_moment(joint, f), M)]]
    return [*out, ("table", ["Fuerzas de la cartela a la columna", "Valor"], rows, {1}),
            ("p", "N es positiva si tira de la columna. El momento en el eje de la columna es el "
                  "que las barras dejan en ella: inclúyalo en su diseño.", "note")]


def data_rows(data: Mapping[str, Any], joint: AnyJoint) -> list[list[str]]:
    """Rows of the table of data of the splice, the seat or the column."""
    if isinstance(joint, SplicedChordJoint):
        s = block(data, "splice")
        text = tr("cortado a {cut} del nudo, con {gap} entre los tramos", cut=s["cut"],
                  gap=s["gap"])
        if _text(s["section_right"]):
            text += tr("; tramo derecho {section}", section=s["section_right"])
        if joint.kink or any(p.slope for p in joint.pieces.values()):
            text += tr("; pendientes de {a}° y {b}°", a=f"{joint.chord_left.slope:g}",
                       b=f"{joint.chord_right.slope:g}")
        rows = [["Empalme del cordón", text]]
        if joint.plate is None:
            rows.append(["Placa de las alas", tr("sin placa")])
        else:
            p = joint.plate
            text = tr("{t}, {grade}", t=s["plate_thickness"], grade=p.grade)
            text += tr("; filetes de {w} × {l} en cada tramo", w=s["weld"], l=s["weld_length"]) \
                if p.left.bolts is None else tr(
                    "; {n} pernos de {bolt} a {pitch} en cada tramo", n=p.left.count,
                    bolt=_bolt_text(s), pitch=s["pitch"])
            rows.append(["Placa de las alas", text])
        return rows
    if isinstance(joint, TrussSeat):
        s = block(data, "seat")
        text = tr("de {l} de largo, del lado de la cartela" if joint.gusset_side else
                  "de {l} de largo, del lado opuesto a la cartela", l=s["length"])
        if joint.plate is not None:
            text += tr("; placa de {t} × {b} con filetes de {w}", t=s["plate_thickness"],
                       b=s["plate_width"], w=s["plate_weld"])
        if joint.bolts is not None:
            text += tr("; {n} pernos de {bolt}, a {g} entre sí", n=joint.bolts.count,
                       bolt=_bolt_text(s), g=s["gage"])
        text += tr("; deslizante, ranuras de {slot}, μ = {mu}", slot=s["slot"],
                   mu=f"{joint.slide.friction:g}") if joint.slide is not None else tr("; fijo")
        if joint.stiffeners is not None:
            text += tr("; dos rigidizadores de {t} × {b} × {l}", t=s["stiffener_thickness"],
                       b=s["stiffener_width"], l=s["stiffener_length"])
        sup = joint.support
        if isinstance(sup, SeatColumn):
            below = tr("columna {section} con placa superior de {t} × {b} × {l}",
                       section=s["section"], t=s["cap_thickness"], b=s["cap_width"],
                       l=s["cap_length"])
        elif isinstance(sup, SeatBeam):
            below = tr("ala de una viga {section}, a lo largo de la armadura" if sup.parallel else
                       "ala de una viga {section}, a través de la armadura",
                       section=s["section"])
        else:
            below = tr("concreto de f'c = {fc}, A2/A1 = {ratio}", fc=s["fc"],
                       ratio=f"{sup.area_ratio:g}")
            if joint.bolts is not None:
                below += tr("; anclajes con cabeza a {h} de profundidad", h=s["hef"])
        return [["Asiento", text], ["Apoyo", below]]
    s = block(data, "column")
    assert isinstance(joint, TrussColumnGusset)
    text = tr("{section}, unión al alma" if joint.on_web else "{section}, unión al ala",
              section=s["section"])
    kind = s["connection"]
    link = tr(CONNECTIONS[kind])
    if kind == "weld":
        link += tr(", de {w} por los dos lados", w=s["weld"])
    else:
        link += tr("; {n} filas de pernos de {bolt} a {pitch}, espesor de {t}", n=s["rows"],
                   bolt=_bolt_text(s), pitch=s["pitch"], t=s["thickness"])
    return [["Columna", text], ["Unión a la columna", link],
            ["Nudo", tr("en la cara de la columna" if s["node"] == "face" else
                        "en el eje de la columna")]]


NORMS = {
    "splice": "AISC 360-22 (Capítulos D, E, F, G, H y J), Manual de AISC 16.ª ed., Guía de Diseño "
              "29 de AISC y proyecto NCHRP 12-84",
    "seat": "AISC 360-22 (Capítulos D, E, F, G, H, J y K), Manual de AISC 16.ª ed. y Guía de "
            "Diseño 29 de AISC",
    "concrete": "AISC 360-22 (Capítulos D, E, F, G, H, J y K), Manual de AISC 16.ª ed., Guía de "
                "Diseño 29 de AISC y ACI 318-19 (Capítulo 17)",
    "column": "AISC 360-22 (Capítulos D, E y J), Manual de AISC 16.ª ed. y Guía de Diseño 29 de "
              "AISC"}


def norms(joint: AnyJoint) -> str:
    if isinstance(joint, SplicedChordJoint):
        return NORMS["splice"]
    if isinstance(joint, TrussColumnGusset):
        return NORMS["column"]
    assert isinstance(joint, TrussSeat)
    return NORMS["concrete" if isinstance(joint.support, SeatConcrete) else "seat"]


FIGURES = {"splice": [("Cordón empalmado: sección en el corte", "gj_empalme.png")],
           "seat": [("Apoyo sobre un asiento: reacción y excentricidad", "gj_asiento.png")],
           "column": [("Apoyo contra una columna: fuerzas en el borde", "gj_columna.png")]}


def figures(data: Mapping[str, Any]) -> list[tuple[str, str]]:
    return FIGURES[role(data) if role(data) != "joint" else "splice"]


def notes(joint: AnyJoint) -> list[str]:
    """What the fabrication and the erection must ensure."""
    if isinstance(joint, SplicedChordJoint):
        out = ["Tramos del cordón alineados según los datos, con su separación en el corte: el "
               "cálculo no cuenta el contacto entre ellos."]
        if joint.plate is not None:
            out.append("Placa de las alas en contacto con los dos tramos; con rellenos donde sus "
                       "caras queden a distinta altura.")
        if joint.kink:
            out.append("Placa de las alas doblada en el corte del cordón, sin fisuras en el "
                       "doblez.")
        return out
    if isinstance(joint, TrussSeat):
        out = ["Asiento nivelado, con todo su largo en contacto con el apoyo y centrado en la "
               "posición de los datos: otra posición cambia el momento del cordón."]
        if joint.slide is not None:
            out.append("Asiento deslizante: superficies limpias, pernos en el centro de las "
                       "ranuras, tuerca sin apretar y contratuerca, arandela que cubra la ranura.")
        if joint.stiffeners is not None:
            out.append("Rigidizadores del asiento ajustados contra las alas del cordón.")
        if isinstance(joint.support, SeatConcrete):
            out.append("Mortero sin retracción bajo el asiento antes de cargar la armadura.")
        return out
    if isinstance(joint, TrussColumnGusset):
        return ["Armadura apuntalada hasta terminar la unión a la columna."] \
            if isinstance(joint.connection, GussetWeld) else []
    return []


def scope(joint: AnyJoint) -> list[str]:
    """Scope of the calculation of these joints."""
    seismic = "Sin fatiga ni requisitos sísmicos de AISC 341."
    if isinstance(joint, SplicedChordJoint):
        return ["La sección en el corte usa el método del proyecto NCHRP 12-84, de cartelas de "
                "puentes, con las resistencias de AISC 360-22: no está en AISC. No se encontró un "
                "ejemplo publicado ni ensayos hasta la rotura con los que compararlo.",
                "Se verifica el nudo y la sección de cada tramo. El pandeo de las barras y del "
                "cordón corresponde al diseño de la armadura.",
                "En el modelo CalculiX los pernos no tienen holgura ni apriete: con agujeros "
                "estándar la placa puede tomar carga después de un pequeño deslizamiento.", seismic]
    if isinstance(joint, TrussSeat):
        concrete = ["El concreto del modelo es elástico: su aplastamiento y los anclajes se "
                    "verifican con AISC 360-22 §J8 y ACI 318-19 con las fuerzas del modelo."] \
            if isinstance(joint.support, SeatConcrete) else []
        return ["El asiento es paralelo al cordón y no toma momento ni fuerzas perpendiculares a "
                "la armadura.",
                "Las alas verticales, el alma o las paredes del cordón sobre el asiento se "
                "verifican por analogía con el alma de una viga (AISC 360-22 §J10).",
                "No se verifican la columna, la viga ni el pedestal como elementos.",
                "En el modelo CalculiX el asiento se apoya en contacto sin fricción. No se "
                "encontraron ensayos de esta unión con los que compararlo.", *concrete, seismic]
    return ["La unión queda centrada en el borde de la cartela. No se verifica la columna como "
            "elemento.",
            "En el modelo CalculiX la columna es un tramo articulado en sus extremos, sin su "
            "propia carga axial, y los pernos no tienen holgura ni apriete. No se encontraron "
            "ensayos de esta unión con los que compararlo.", seismic]


# -- changes that would pass ----------------------------------------------------------------
def _sized(data: dict[str, Any], where: str, key: str, now: float) -> str:
    from openfemconex.gusset_joint_project import PLATES, _next

    size = _next(PLATES, now)
    if size:
        data[where] = {**(data.get(where) or {}), key: size}
    return size


def alternatives(data: Mapping[str, Any], units: UnitSystem) -> list[str]:
    """For a joint that fails: each single change with which every combination passes."""
    from openfemconex import gusset_joint_project as gj

    Change = Callable[[AnyJoint, dict[str, Any]], str]

    def gusset(joint: AnyJoint, new: dict[str, Any]) -> str:
        size = _sized(new, "gusset", "thickness", base_of(joint).thickness)
        return size and tr("cartela de {t}", t=size)

    def chord(joint: AnyJoint, new: dict[str, Any]) -> str:
        label = gj._heavier_chord(base_of(joint), new)
        new["chord"]["section"] = label
        return label and tr("cordón {label}", label=label)

    def plate(joint: AnyJoint, new: dict[str, Any]) -> str:
        assert isinstance(joint, SplicedChordJoint)
        s = block(new, "splice")
        if joint.plate is None:
            new["splice"] = {**s, "plate": True}
            return tr("placa de {t} en las alas", t=s["plate_thickness"])
        size = _sized(new, "splice", "plate_thickness", joint.plate.thickness)
        return size and tr("placa de {t} en las alas", t=size)

    def bolts(where: str) -> Change:
        def more(joint: AnyJoint, new: dict[str, Any]) -> str:
            s = block(new, where)
            n = int(s["rows"]) + 1
            new[where] = {**s, "rows": n}
            return tr("{n} filas de pernos en la unión", n=n) if n <= 10 else ""
        return more

    def centred(joint: AnyJoint, new: dict[str, Any]) -> str:
        assert isinstance(joint, TrussSeat)
        if joint.gusset_side or abs(joint.offset) < 1:
            return ""
        new["seat"] = {**block(new, "seat"), "offset": "", "chord_end": ""}
        return tr("asiento centrado bajo el nudo")

    options: dict[str, tuple[Change, ...]] = {
        "seat": (centred, gusset, chord), "column": (gusset, bolts("column")),
        "joint": (plate, gusset, chord, bolts("splice"))}
    found = []
    for change in options[role(data)]:
        new, text = copy.deepcopy(dict(data)), ""
        try:
            for _ in range(8):
                text = change(gj.build(new, units), new)
                if not text or gj.run(new, units).ok:
                    break
            else:
                text = ""
        except ValueError:
            continue
        if text and text not in found:
            found.append(text)
    return [tr("Con este cambio cumple en todas las combinaciones: {change}.", change=t)
            for t in found]
