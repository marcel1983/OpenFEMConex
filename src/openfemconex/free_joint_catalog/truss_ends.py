# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The gusset of a truss where it meets something else than a continuous chord, as a free joint:
the chord spliced at the gusset, the seat of the truss on a column, a beam or concrete, and its
support against a column.

What the catalogue gets from statics is given here to one end, so that both models carry the same:

* in a **splice** the left piece of the chord holds the joint, and the end of the right one takes
  its force, shear and moment;
* on a **seat** the support holds the joint. The end of the chord is held across it and takes the
  moment with which the reaction acts at the middle of the seat;
* against a **column**, the column holds the joint and each member brings its force.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any

import numpy as np
from openconex.connections.bracing.corner import GussetShear, GussetWeld
from openconex.connections.truss.chord_splice import SplicedChordJoint, _axes, piece_actions
from openconex.connections.truss.column_gusset import GussetEndPlate, TrussColumnGusset
from openconex.connections.truss.gusset_joint import (
    AngleChord,
    GussetJoint,
    HSSChord,
    gusset_outline,
    placed_members,
)
from openconex.connections.truss.seat import SeatBeam, SeatColumn, SeatConcrete, TrussSeat, _shape
from openconex.core.model import HSSShape
from openconex.units import UnitSystem

from openfemconex.free_joint import Anchors, Concrete, Cut, FreeJoint, Member, Plate, Weld
from openfemconex.free_joint_catalog.bracing import _link, _outline
from openfemconex.free_joint_catalog.common import (
    Conversion,
    NotYet,
    bolts,
    double,
    pieces_of,
    rect,
    ring,
)
from openfemconex.free_joint_catalog.gussets import brace_end
from openfemconex.i18n import tr

__all__ = ["convert_end"]

FLAT = {"u": (1.0, 0.0, 0.0), "v": (0.0, 1.0, 0.0)}
KEYS = {"left": "PL", "middle": "PM", "right": "PR"}
INNER = {"left": "diagonal izquierda", "middle": "montante", "right": "diagonal derecha"}
OUTER = {"left": "diagonal inferior", "middle": "cordón", "right": "diagonal superior"}
GROUT = 25.0
"""Of a seat that says that it has a pad, not how thick."""
Place = Callable[[float, float], tuple[float, float]]


def convert_end(data: Mapping[str, Any], units: UnitSystem, joint: Any) -> Conversion:
    if isinstance(joint, SplicedChordJoint):
        return _splice(data, units, joint)
    if isinstance(joint, TrussSeat):
        return _seat(data, joint)
    return _against_column(data, joint)


def _start(data: Mapping[str, Any]) -> Conversion:
    return Conversion(FreeJoint(str(data.get("name") or "")), {})


def _vector(v) -> tuple[float, float, float]:
    return tuple(float(q) for q in v)  # type: ignore[return-value]


def _gusset(done: Conversion, points, j: GussetJoint, place: Place) -> None:
    done.joint.operations.append(
        Plate("cartela", j.thickness, _outline(points, place), grade=j.grade))


def _members(done: Conversion, j: GussetJoint, place: Place, names: Mapping[str, str]) -> None:
    for side, m in placed_members(j).items():
        way = -1.0 if side == "left" else 1.0
        brace_end(done, names[side], m, -m.offset, lambda u, w, way=way: place(way * u, w),
                  "cartela")
        done.loads[KEYS[side]] = ((names[side], "N", 1.0),)  # type: ignore[index]


def _chord_bar(name: str, chord, thickness: float, heel: float, centroid: float, **place: Any
               ) -> Member:
    """The chord with its section across the plane of the truss: ``heel`` and ``centroid``, along
    its own z axis."""
    if isinstance(chord, HSSChord):
        s = chord.shape
        return Member(name, s.name, grade=s.grade, offset=(0.0, centroid), **place)
    if isinstance(chord, AngleChord):
        other = float(chord._shape["d"] + chord._shape["b"]) - chord.leg
        return Member(name, double(chord.label, chord.leg, other), grade=chord.grade,
                      gap=thickness, reference="back", offset=(0.0, heel), **place)
    return Member(name, chord.label, grade=chord.grade, offset=(0.0, centroid), **place)


def _alone(joint: FreeJoint, member: str):
    """The walls of one member, before any operation."""
    return pieces_of(FreeJoint("", [replace(joint.member(member), supported=True)]))


def _halves(joint: FreeJoint, member: str, chord) -> dict[float, str]:
    """The wall at each side of the plane of the truss that lies across it: the outstanding legs,
    or the flange for both."""
    if not isinstance(chord, AngleChord):
        return {1.0: f"{member}.flange", -1.0: f"{member}.flange"}
    pieces = _alone(joint, member)
    legs = [n for n in pieces if ".leg_y" in n]
    return {side: max(legs, key=lambda n: side * float(pieces[n].world(np.mean(
        pieces[n].outline, axis=0))[1])) for side in (1.0, -1.0)}


def _to_gusset(done: Conversion, name: str, chord, electrode: str, bolted: dict[str, Any]) -> None:
    """What joins one piece of a chord of angles or of a tee to the gusset. ``bolted``: the axes
    from its heel at the node, and ``first``, where its first bolt is."""
    ops, kw = done.joint.operations, {"electrode": electrode}
    if not isinstance(chord, AngleChord):
        ops.append(Weld(f"cartela a {name}", "cartela", f"{name}.stem", throat=chord.throat, **kw))
        return
    legs = (f"{name}.leg_z1", f"{name}.leg_z2")
    if (b := chord.bolts) is not None:
        first = bolted.pop("first")
        ops.append(bolts(f"pernos {name}", ("cartela", *legs),
                         [(first + i * b.pitch, chord.heel + k * b.gage) for i in range(b.rows)
                          for k in range(b.lines)], b.bolt, **bolted))
        return
    for text, i, length in (("punta", 2, chord.toe_length), ("talón", 0, chord.heel_length)):
        if text == "punta" or length > 0:
            ops += [Weld(f"{text} {name} {k}", leg, "cartela", chord.weld, edges=(i,),
                         length=length, **kw) for k, leg in enumerate(legs, start=1)]


# ------------------------------------------------------------------------- spliced chord
def _splice(data: Mapping[str, Any], units: UnitSystem, joint: SplicedChordJoint) -> Conversion:
    from openfemconex.truss_end_project import spliced_plate_outline

    done, base, node = _start(data), joint.base, joint.chord_left.chord.e
    names = {"left": "cordón izquierdo", "right": "cordón derecho"}

    def place(u: float, w: float) -> tuple[float, float]:
        return u, node + w

    axes = {side: _axes(joint, side) for side in names}
    frames = {}
    for side, p in joint.pieces.items():
        ax, name = axes[side], names[side]
        d, n = np.array([ax.d[0], 0.0, ax.d[1]]), np.array([ax.n[0], 0.0, ax.n[1]])
        o = np.array([ax.o[0], 0.0, node + ax.o[1]])  # the heel at the cut
        frames[side] = o, d, n
        level = float(o @ n)
        m = _chord_bar(name, p.chord, base.thickness, level, level + p.y,
                       azimuth=180.0 if side == "left" else 0.0, slope=p.slope,
                       length=p.reach + float(o @ d) + 2.0 * p.depth)
        m.supported = side == "left"
        m.carries = ("N", "Vz", "My")
        done.joint.members.append(m)
        done.joint.operations.append(
            Cut(name, point=_vector(o + p.setback * d), normal=_vector(d)))
    _gusset(done, spliced_plate_outline(joint), base, place)
    for side, p in joint.pieces.items():
        o, d, n = frames[side]
        first = p.setback + (p.chord.bolts.end if getattr(p.chord, "bolts", None) else 0.0)
        _to_gusset(done, names[side], p.chord, joint.electrode,
                   {"first": first, "origin": _vector(o), "u": _vector(d), "v": _vector(n)})
    if joint.plate is not None:
        _flange_plate(done, joint, names, frames)
    _members(done, base, place, INNER)
    _right_piece(done, data, units, joint, names["right"], node)
    return done


def _flange_plate(done: Conversion, joint: SplicedChordJoint, names: Mapping[str, str],
                  frames: Mapping[str, tuple[np.ndarray, np.ndarray, np.ndarray]]) -> None:
    """The plate under the outstanding legs: one, or two that meet at the bend of the chord."""
    from openfemconex.truss_end_project import plate_run

    pl, ops, kw = joint.plate, done.joint.operations, {"electrode": joint.electrode}
    assert pl is not None
    fills = dict(zip(("left", "right"), joint.filler, strict=True))
    lines = {s: (o - (fills[s] + pl.thickness / 2) * n, d) for s, (o, d, n) in frames.items()}
    (a, da), (b, db) = lines["left"], lines["right"]
    half, ends = pl.width / 2, {s: plate_run(joint, s) for s in names}
    straight = abs(joint.kink) < 1e-9
    plates = {s: "placa de las alas" if straight else f"placa de las alas {s_text}"
              for s, s_text in (("left", "izquierda"), ("right", "derecha"))}
    if straight:
        ops.append(Plate(plates["right"], pl.thickness, rect(-ends["left"], ends["right"], -half,
                                                             half),
                         origin=_vector(b), u=_vector(db), v=(0.0, 1.0, 0.0), grade=pl.grade))
    else:
        # both middle planes meet at the bend
        s, t = np.linalg.solve(np.array([[da[0], -db[0]], [da[2], -db[2]]]),
                               np.array([b[0] - a[0], b[2] - a[2]]))
        for side, first in (("left", float(s)), ("right", float(t))):
            p, d = lines[side]
            ops.append(Plate(plates[side], pl.thickness, rect(first, ends[side], -half, half),
                             origin=_vector(p), u=_vector(d), v=(0.0, 1.0, 0.0),
                             grade=pl.grade))
        ops.append(Weld("doblez de la placa", plates["left"], plates["right"], **kw))
    for side, name in names.items():
        piece, fast, (o, d, n) = joint.pieces[side], getattr(pl, side), frames[side]
        walls, stack = _halves(done.joint, name, piece.chord), [plates[side]]
        if (fill := fills[side]) > 0:
            if fast.bolts is None:
                raise NotYet(tr("un relleno soldado bajo un cordón empalmado todavía no se "
                                "convierte"))
            stack.insert(0, "relleno")
            ops.append(Plate("relleno", fill, rect(piece.setback, ends[side], -half, half),
                             origin=_vector(o - fill / 2 * n), u=_vector(d), v=(0.0, 1.0, 0.0),
                             grade=pl.grade))
        if (g := fast.bolts) is not None:
            back = joint.base.thickness / 2 if isinstance(piece.chord, AngleChord) else 0.0
            for sign, text in ((1.0, "+"), (-1.0, "−")):
                ops.append(bolts(
                    f"pernos placa {name} {text}", (walls[sign], *stack),
                    [(piece.setback + g.end + i * g.pitch,
                      sign * (back + g.gage_heel + k * g.gage))
                     for i in range(g.rows) for k in range(g.lines)], g.bolt,
                    origin=_vector(o), u=_vector(d), v=(0.0, 1.0, 0.0)))
            continue
        _sides(done, f"filetes placa {name}", plates[side], walls, half, fast.weld,
               joint.electrode, length=fast.length)


def _sides(done: Conversion, title: str, plate: str, walls: Mapping[float, str], half: float,
           size: float, electrode: str, length: float = 0.0) -> None:
    """The two fillets along a plate against what crosses the truss: on the narrower one."""
    chord = walls[1.0].split(".")[0]
    pieces = _alone(done.joint, chord) | {plate: pieces_of(FreeJoint(
        "", [replace(done.joint.member(chord), supported=True)],
        [q for q in done.joint.operations if getattr(q, "name", "") == plate]))[plate]}
    for sign, text in ((1.0, "+"), (-1.0, "−")):
        wall = pieces[walls[sign]]
        out = max(sign * wall.world(q)[1] for q in wall.outline)
        one, to = (walls[sign], plate) if out <= half + 1e-6 else (plate, walls[sign])
        p = pieces[one]
        i = max(p.sides, key=lambda k: sign * float(p.world(np.mean(p.edge(k), axis=0))[1]))
        done.joint.operations.append(Weld(f"{title} {text}", one, to, size, edges=(i,),
                                          length=length, electrode=electrode))


def _right_piece(done: Conversion, data: Mapping[str, Any], units: UnitSystem,
                 joint: SplicedChordJoint, name: str, node: float) -> None:
    """The force, shear and moment of the right piece for a unit of each force of the cases."""
    from openfemconex import gusset_joint_project as project

    m = done.joint.member(name)
    x, y, z = m.axes()
    end = m.length * x + m.offset[1] * z
    if m.reference == "back":  # the forces act at the centroid
        end = end + joint.chord_right.y * z
    done.load_at[name] = m.length  # type: ignore[index]
    keys = [k for k in project.used_keys(data) if k not in ("F0", "H0")]
    shear = project.shear_given(data)
    for key in keys:
        unit = 1e3
        f = project.Combination("", values={key: unit}, shear=shear).forces(joint)
        a = piece_actions(joint, f)[0]["right"]
        F = np.array([a.H, 0.0, a.W]) / unit
        about = a.moment((float(end[0]), float(end[2]) - node)) / unit
        found = {"N": F @ x, "Vz": F @ z, "My": -about * y[1]}
        done.loads[key] = (*done.loads.get(key, ()), *(  # type: ignore[index]
            (name, c, float(v)) for c, v in found.items() if abs(v) > 1e-9))


# ------------------------------------------------------------------------- seat
def _seat(data: Mapping[str, Any], seat: TrussSeat) -> Conversion:
    from openfemconex.gusset_joint_project import plate_outline

    concrete = isinstance(seat.support, SeatConcrete)
    if concrete and seat.plate is None:
        raise NotYet(tr("un apoyo sobre concreto sin placa todavía no se convierte"))
    if seat.slide is not None and not concrete:
        raise NotYet(tr("un asiento deslizante todavía no se convierte: un nudo libre no tiene "
                        "agujeros alargados"))
    done, j = _start(data), seat.joint
    chord, node, up = j.chord, j.chord.e, -1.0 if seat.gusset_side else 1.0

    def place(u: float, w: float) -> tuple[float, float]:
        """The truss hangs from the seat of a top chord: its drawing goes upside down."""
        return u, up * (node + w)

    outline, shape = plate_outline(j), _shape(j)
    right = max(max(u for u, _ in outline), seat.offset + seat.length / 2) + 2.0 * shape.depth
    turned = isinstance(chord, HSSChord) and chord.shape.d < chord.shape.bf
    bar = _chord_bar("cordón", chord, j.thickness, node - shape.depth, 0.0, length=right,
                     roll=(0.0 if up > 0 else 180.0) + (90.0 if turned else 0.0),
                     carries=("N", "My"))
    done.joint.members.append(bar)
    if seat.end > 1.0:
        bar.continuous, bar.back_length = True, seat.end
    else:
        done.joint.operations.append(Cut("cordón", point=(-seat.end, 0.0, 0.0),
                                         normal=(1.0, 0.0, 0.0)))
    _gusset(done, outline, j, place)
    if isinstance(chord, HSSChord):
        _tube_chord(done, chord, j.electrode, up)
    else:
        middle = getattr(j, "middle_edge", 0.0)
        g = getattr(chord, "bolts", None)
        _to_gusset(done, "cordón", chord, j.electrode, {
            "first": middle - (g.rows - 1) * g.pitch / 2 if g else 0.0,
            "origin": (0.0, 0.0, up * (node - shape.depth)), "u": (1.0, 0.0, 0.0),
            "v": (0.0, 0.0, up)})
        if g is None and isinstance(chord, AngleChord):
            _centred(done, j, chord)
    _under(done, seat, place, up)
    _members(done, j, place, INNER)
    _reaction(done, seat, bar, up)
    if seat.member_shares:
        done.notes.append(tr("la parte del momento de la reacción que toman las diagonales: aquí "
                             "la toma el cordón"))
    return done


def _tube_chord(done: Conversion, chord: HSSChord, electrode: str, up: float) -> None:
    from openfemconex.free_joint_catalog.trusses import _facing, _through

    if chord.through:
        _through(done.joint, chord.weld, electrode)
        return
    done.joint.operations.append(Weld(
        "filetes cordón", "cartela", _facing(done.joint, "cordón", (0.0, 0.0, up)), chord.weld,
        electrode=electrode))


def _centred(done: Conversion, j: GussetJoint, chord: AngleChord) -> None:
    """The fillets of a chord that goes through are at the middle of the gusset."""
    for op in done.joint.operations:
        if isinstance(op, Weld) and op.length and op.name.split()[1] == "cordón":
            op.start = (j.length - op.length) / 2


def _under(done: Conversion, seat: TrussSeat, place: Place, up: float) -> None:
    """The plate, the stiffeners and the bolts of the seat, and what is below."""
    j, ops, chord = seat.joint, done.joint.operations, seat.joint.chord
    kw = {"electrode": j.electrode}
    a, b = seat.offset - seat.length / 2, seat.offset + seat.length / 2
    level = place(0.0, seat.level)[1]
    tube = isinstance(chord, HSSChord)
    walls = {} if tube else _halves(done.joint, "cordón", chord)
    if seat.plate is not None:
        p = seat.plate
        ops.append(Plate("placa de apoyo", p.thickness, rect(a, b, -p.width / 2, p.width / 2),
                         origin=(0.0, 0.0, level + p.thickness / 2), grade=p.grade, **FLAT))
        if tube:
            from openfemconex.free_joint_catalog.trusses import _facing

            face = _facing(done.joint, "cordón", (0.0, 0.0, -1.0))
            ops.append(Weld("filetes placa de apoyo", face, "placa de apoyo", p.weld,
                            edges=(0, 2), **kw))
        elif not seat.gusset_side:
            _sides(done, "filetes placa de apoyo", "placa de apoyo", walls, p.width / 2, p.weld,
                   j.electrode)
        elif isinstance(chord, AngleChord):  # on the toes of the legs, from outside
            done.joint.operations += [
                Weld(f"filetes placa de apoyo {k}", f"cordón.leg_z{k}", "placa de apoyo", p.weld,
                     sides=_outer(done.joint, f"cordón.leg_z{k}"), edges=(2,), **kw)
                for k in (1, 2)]
        else:
            ops.append(Weld("filetes placa de apoyo", "cordón.stem", "placa de apoyo", p.weld,
                            **kw))
    if seat.stiffeners is not None:
        _stiffeners(done, seat, place, up, walls)
    if isinstance(seat.support, SeatConcrete):
        _on_concrete(done, seat)
        return
    support = _support(done, seat, level)
    if (g := seat.bolts) is None:
        return
    xs = ring(g.spacing, g.rows, seat.offset)
    plates = ["placa de apoyo"] if seat.plate is not None else []
    if seat.through_plate:
        ops.append(bolts("pernos del asiento", (*plates, support),
                         [(x, y) for x in xs for y in ring(g.gage, 2)], g.bolt, **FLAT))
        return
    for sign, text in ((1.0, "+"), (-1.0, "−")):
        ops.append(bolts(f"pernos del asiento {text}", (walls[sign], *plates, support),
                         [(x, sign * g.gage / 2) for x in xs], g.bolt, **FLAT))


def _on_concrete(done: Conversion, seat: TrussSeat) -> None:
    """The block under the plate of the seat and its anchors."""
    sup, p, g = seat.support, seat.plate, seat.bolts
    assert isinstance(sup, SeatConcrete) and p is not None
    e, half = sup.edges, (seat.length / 2, p.width / 2)

    def far(edge: float | None, anchor: float, side: float) -> float:
        return 0.0 if edge is None else max(anchor + edge, side + 1.0)

    run, gage = (g.run / 2, g.gage / 2) if g is not None else half
    edges = (far(e.bottom, run, half[0]), far(e.top, run, half[0]), far(e.left, gage, half[1]),
             far(e.right, gage, half[1]))
    deep = sup.depth or max(2.0 * max(half), 1.5 * sup.hef)
    done.joint.operations.append(
        Concrete("concreto", "placa de apoyo", fc=sup.fc, thickness=deep, edges=edges,
                 grout=GROUT if sup.grout else 0.0, cracked=sup.cracked,
                 area_ratio=sup.area_ratio,
                 friction=seat.slide.friction if seat.slide is not None else 0.0))
    if g is not None:
        points = tuple((x, y) for x in ring(g.spacing, g.rows) for y in ring(g.gage, 2))
        done.joint.operations.append(
            Anchors("anclas", "concreto", points, g.bolt.diameter, hef=sup.hef,
                    grade=g.bolt.grade, shear=seat.slide is None))
    if seat.slide is not None:
        done.notes.append(tr("los agujeros alargados y el recorrido del asiento deslizante: aquí "
                             "la placa solo tiene la fricción"))
    if sup.grout:
        done.notes.append(tr("el espesor del mortero, que el apoyo de armadura no da"))


def _outer(joint: FreeJoint, leg: str) -> int:
    """The face of a leg that looks away from the plane of the truss."""
    p = _alone(joint, leg.split(".")[0])[leg]
    return 1 if p.normal[1] * p.origin[1] > 0 else -1


def _stiffeners(done: Conversion, seat: TrussSeat, place: Place, up: float,
                walls: Mapping[float, str]) -> None:
    s, j, chord, shape = seat.stiffeners, seat.joint, seat.joint.chord, _shape(seat.joint)
    assert s is not None
    ops, tube, half = done.joint.operations, isinstance(chord, HSSChord), j.thickness / 2
    foot = 0.0 if tube else -shape.depth + shape.tf  # of the drawing, from the gusset's edge
    back = half if tube else shape.back
    c = min(s.clip, s.width / 2)
    points = [(back + c, foot), (half + s.width, foot), (half + s.width, s.length),
              (half, s.length), (half, 0.0), (back, 0.0), (back, foot + c)]
    points = [q for i, q in enumerate(points) if math.dist(q, points[i - 1]) > 1e-6]
    kw = {"electrode": j.electrode}
    for sign, text in ((1.0, "+"), (-1.0, "−")):
        key = f"rigidizador {text}"
        ops += [Plate(key, s.thickness, tuple((sign * y, place(0.0, w)[1]) for y, w in points),
                      origin=(seat.offset, 0.0, 0.0), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0),
                      grade=s.grade),
                Weld(f"filetes {key} cartela", key, "cartela", s.weld, **kw)]
        if tube:
            from openfemconex.free_joint_catalog.trusses import _facing

            ops.append(Weld(f"filetes {key} cordón", key,
                            _facing(done.joint, "cordón", (0.0, 0.0, up)), s.weld, **kw))
            continue
        web = next(n for n in ("cordón.leg_z1", "cordón.leg_z2", "cordón.stem")
                   if _at_side(done.joint, n, sign))
        ops += [Weld(f"filetes {key} ala", key, walls[sign], s.weld, **kw),
                Weld(f"filetes {key} alma", key, web, s.weld, **kw)]


def _at_side(joint: FreeJoint, name: str, sign: float) -> bool:
    p = _alone(joint, "cordón").get(name)
    return p is not None and (abs(p.origin[1]) < 1e-6 or sign * p.origin[1] > 0)


def _support(done: Conversion, seat: TrussSeat, level: float) -> str:
    """The column with its cap or the beam under the seat, which holds the joint; the name of what
    the bolts go through."""
    sup, joint = seat.support, done.joint
    if isinstance(sup, SeatColumn):
        cap, s = sup.cap, sup.column.shape
        top = level - cap.thickness
        joint.operations.append(Plate(
            "placa superior", cap.thickness,
            rect(seat.offset - cap.length / 2, seat.offset + cap.length / 2, -cap.width / 2,
                 cap.width / 2), origin=(0.0, 0.0, level - cap.thickness / 2),
            grade=_like(cap), **FLAT))
        tube = isinstance(s, HSSShape)
        along = (s.d >= s.bf) == sup.column.web_along_beam if tube else sup.column.web_along_beam
        m = Member("columna", s.name, slope=-90.0, roll=0.0 if along else 90.0, supported=True,
                   ends="fixed", grade=s.grade, length=abs(top) + 2.0 * max(s.d, s.bf))
        _, y, z = m.axes()
        m.offset = (seat.offset * float(y[0]), seat.offset * float(z[0]))
        joint.members.append(m)
        size = 0.0 if sup.weld.kind == "cjp" else sup.weld.size
        joint.operations += [Cut("columna", "placa superior"),
                             Weld("soldadura columna", "columna", "placa superior", size,
                                  electrode=seat.joint.electrode)]
        return "placa superior"
    assert isinstance(sup, SeatBeam)
    b = sup.beam
    reach = seat.length / 2 + 2.0 * b.d
    m = Member("viga de apoyo", b.name, azimuth=0.0 if sup.parallel else 90.0, continuous=True,
               length=reach, back_length=reach, supported=True, ends="fixed", grade=b.grade)
    if sup.parallel:
        m.length, m.back_length = reach + seat.offset, reach - seat.offset
    _, y, z = m.axes()
    at = np.array([seat.offset, 0.0, level - b.d / 2])
    m.offset = (float(at @ y), float(at @ z))
    joint.members.append(m)
    if sup.near_end:
        done.notes.append(tr("el extremo de la viga de apoyo: aquí la viga sigue"))
    if sup.stiffened:
        done.notes.append(tr("los rigidizadores de la viga de apoyo"))
    return "viga de apoyo.top"


def _like(plate) -> str:
    """The plate steel with the strength of a plate that does not give its name."""
    return "ASTM A36" if plate.Fy < 300.0 else "ASTM A572 Gr. 50"


def _reaction(done: Conversion, seat: TrussSeat, bar: Member, up: float) -> None:
    """The moment at the end of the chord with which the support gives its reaction at the middle
    of the seat, for a unit of each force."""
    middle = np.array([seat.offset, 0.0, up * (seat.joint.chord.e + seat.level)])
    end = np.array([bar.length, 0.0, 0.0])
    down = np.array([0.0, 0.0, -up])
    acts: dict[str, list[tuple[np.ndarray, np.ndarray]]] = {
        "N0": [(end, np.array([1.0, 0.0, 0.0]))], "V0": [(end, down)]}
    for side in seat.joint.members:
        m = done.joint.member(INNER[side])
        x, y, z = m.axes()
        from openfemconex.free_joint.pieces import centroid

        a, b = centroid(m)
        acts[KEYS[side]] = [(a * y + b * z, x)]
    way = float(bar.axes()[1][1])
    for key, parts in acts.items():
        turn = sum(float(np.cross(p - middle, f)[1]) for p, f in parts)
        own = (("cordón", "N", 1.0),) if key == "N0" else ()
        done.loads[key] = (*done.loads.get(key, ()), *own,  # type: ignore[index]
                           ("cordón", "My", -turn * way))
    done.load_at["cordón"] = bar.length  # type: ignore[index]


# ------------------------------------------------------------------------- column
def _against_column(data: Mapping[str, Any], joint: TrussColumnGusset) -> Conversion:
    done, base, col = _start(data), joint.joint, joint.column
    f = joint.axis
    face = "columna.web" if joint.on_web else "columna.top"

    def place(u: float, w: float) -> tuple[float, float]:
        return f + joint.setback + w, u

    free = 1.5 * col.d
    done.joint.members.append(Member(
        "columna", col.name, slope=90.0, roll=90.0 if joint.on_web else 0.0, continuous=True,
        length=joint.top_edge + free, back_length=joint.bottom_edge + free, supported=True,
        grade=col.grade))
    _gusset(done, gusset_outline(base), base, place)
    side, ops, kw = joint.connection, done.joint.operations, {"electrode": base.electrode}
    grade = str((data.get("column") or {}).get("plate_grade") or "ASTM A572 Gr. 50")
    if isinstance(side, GussetWeld):
        ops.append(Weld("filetes cartela", "cartela", face, side.size, **kw))
    elif isinstance(side, GussetEndPlate):
        middle = (joint.top_edge - joint.bottom_edge) / 2
        across = {"u": (0.0, 1.0, 0.0), "v": (0.0, 0.0, 1.0)}
        ops += [Plate("placa de extremo", side.thickness,
                      rect(-side.width / 2, side.width / 2, middle - side.length / 2,
                           middle + side.length / 2),
                      origin=(f + side.thickness / 2, 0.0, 0.0), grade=side.grade, **across),
                Weld("filetes cartela", "cartela", "placa de extremo", side.weld, **kw),
                bolts("pernos columna", ("placa de extremo", face),
                      [(y, middle + z) for z in side.heights() for y in ring(side.gage, 2)],
                      side.bolt, **across)]
    else:
        assert isinstance(side, GussetShear)
        _link(done, side.connection, "cartela", "cartela", face, base.thickness, f,
              side.bottom - joint.bottom_edge, grade, base.electrode)
    _members(done, base, place, OUTER)
    if joint.column_near_end:
        done.notes.append(tr("el final de la columna sobre la armadura: aquí la columna sigue"))
    if joint.web_backed:
        done.notes.append(tr("la armadura del otro lado del alma de la columna"))
    return done
