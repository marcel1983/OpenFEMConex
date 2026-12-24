# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of a spliced chord and of the supports of a truss (PyVista, no solver).

Axes of :mod:`openfemconex.gusset_joint_scene`: x along the chord to the right from the node,
y across the truss and z from the axis of the chord towards the members. Against a column, x
goes from the face of the column and z up along it. Units: mm.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from openconex.connections.bracing.corner import GussetShear, GussetWeld
from openconex.connections.shear.double_angle import DoubleAngle
from openconex.connections.truss.chord_splice import (
    ChordPiece,
    SplicedChordJoint,
    _axes,
)
from openconex.connections.truss.column_gusset import GussetEndPlate, TrussColumnGusset
from openconex.connections.truss.gusset_joint import (
    AngleChord,
    GussetJoint,
    HSSChord,
    gusset_outline,
    placed_members,
)
from openconex.connections.truss.seat import SeatBeam, SeatColumn, TrussSeat

from openfemconex.ar_scene import GUSSET, _cylinder, _prism, beam_parts, brace_end
from openfemconex.gusset_joint_project import plate_outline
from openfemconex.tb_scene import BOLT, CONCRETE, PLATE, STEEL, Part, _box
from openfemconex.truss_end_project import plate_run

__all__ = ["parts"]


def _members(base: GussetJoint, place: Callable[[float, float, float], Any]) -> list[Part]:
    """The members, with ``place(u, w, y)`` giving the points of the model."""
    from openfemconex.gusset_joint_scene import _member_welds

    out = []
    for side, m in placed_members(base).items():
        way = -1.0 if side == "left" else 1.0

        def at(p, y: float = 0.0, way: float = way):
            return place(way * p[0], p[1], y)

        out += brace_end(m, -m.offset, at, "barras") + _member_welds(m, at)
    return out


def _gusset(points, t: float, place: Callable[[float, float, float], Any]) -> Part:
    return Part(_prism([place(u, w, -t / 2) for u, w in points], (0.0, t, 0.0)), GUSSET, 1.0,
                "cartela")


def _frame(node: float) -> Callable[[float, float, float], Any]:
    import numpy as np

    return lambda u, w, y=0.0: np.array([u, y, node + w])


# -- spliced chord
def _piece(joint: SplicedChordJoint, side: str, far: float) -> list[Part]:
    """One piece of the chord with its part of the plate, drawn along x and then placed."""
    from openfemconex.gusset_joint_scene import _bead, _chord

    p: ChordPiece = joint.pieces[side]
    c, t = p.chord, joint.base.thickness
    base = GussetJoint(c, 100.0, 100.0, **joint.base.members)
    heel = c.e - (c.leg if isinstance(c, AngleChord) else c.d)
    out = _chord(base, p.setback, far)
    half = t / 2
    if isinstance(c, AngleChord) and c.bolts is None:
        run = p.reach - p.setback
        lines = [(c.toe_length or run, c.e)] + ([(c.heel_length, heel)] if c.heel_length else [])
        out += [_bead((p.setback, s * half, z), (p.setback + n, s * half, z), c.weld)
                for n, z in lines for s in (1.0, -1.0)]
    elif isinstance(c, AngleChord) and c.bolts is not None:
        b, grip = c.bolts, half + c.t + 0.7 * c.bolts.bolt.diameter
        out += [Part(_cylinder((x, -grip, z), (x, grip, z), b.bolt.diameter), BOLT, 1.0,
                     "pernos del cordón")
                for x in (p.setback + b.end + i * b.pitch for i in range(b.rows))
                for z in (heel + c.heel + k * b.gage for k in range(b.lines))]
    if joint.plate is not None:
        pl, s = joint.plate, getattr(joint.plate, side)
        fill = joint.filler[0 if side == "left" else 1]
        top = heel - fill
        end = plate_run(joint, side)
        out.append(Part(_box(0.0, end, -pl.width / 2, pl.width / 2, top - pl.thickness, top),
                        PLATE, 1.0, "placa de las alas"))
        if fill > 0:
            out.append(Part(_box(p.setback, end, -pl.width / 2, pl.width / 2, top, heel), PLATE,
                            1.0, "relleno"))
        if s.bolts is None:
            out += [_bead((p.setback, k * pl.width / 2, top), (end, k * pl.width / 2, top),
                          s.weld) for k in (1.0, -1.0)]
        else:
            b, d = s.bolts, s.bolts.bolt.diameter
            back = half if isinstance(c, AngleChord) else 0.0
            low, high = top - pl.thickness - 0.7 * d, heel + p.flange[0] + 0.7 * d
            out += [Part(_cylinder((x, k * y, low), (x, k * y, high), d), BOLT, 1.0,
                         "pernos de la placa")
                    for x in (p.setback + b.end + i * b.pitch for i in range(b.rows))
                    for y in (back + b.gage_heel + n * b.gage for n in range(b.lines))
                    for k in (1.0, -1.0)]
    return [Part(q.mesh.translate((0.0, 0.0, -heel), inplace=False), q.color, q.opacity, q.name)
            for q in out]


def _spliced(joint: SplicedChordJoint) -> list[Part]:
    base = joint.base
    node = joint.chord_left.chord.e
    place = _frame(node)
    points = gusset_outline(base)
    whole = _spliced_plate(joint, points)
    far = max(p.reach for p in joint.pieces.values()) * 1.45
    out = [_gusset(whole, base.thickness, place)]
    for side in joint.pieces:
        ax = _axes(joint, side)
        turn = -math.degrees(math.atan2(ax.d[1], ax.d[0]))
        for q in _piece(joint, side, far):
            mesh = q.mesh
            if side == "left":  # mirrored, then turned with its slope
                mesh = mesh.reflect((1.0, 0.0, 0.0), point=(0.0, 0.0, 0.0), inplace=False)
                turn_ = turn - 180.0
            else:
                turn_ = turn
            mesh = mesh.rotate_y(turn_, point=(0.0, 0.0, 0.0), inplace=False)
            mesh = mesh.translate((ax.o[0], 0.0, node + ax.o[1]), inplace=False)
            out.append(Part(mesh, q.color, q.opacity, q.name))
    return out + _members(base, place)


def _spliced_plate(joint: SplicedChordJoint, points) -> list[tuple[float, float]]:
    """Outline of the gusset with its part between the angles of both pieces."""
    if not isinstance(joint.chord_left.chord, AngleChord):
        return points
    left, right = (_axes(joint, s) for s in ("left", "right"))
    a, b = joint.chord_left, joint.chord_right
    top = [q for q in points if left.of(q)[1] > a.depth + 1.0 or q[0] >= joint.cut]
    top = [q for q in top if right.of(q)[1] > b.depth + 1.0 or q[0] < joint.cut]
    top.sort(key=lambda q: -math.atan2(q[1] - left.o[1], q[0] - joint.cut))
    return [left.at(a.reach, a.low), left.at(a.reach, a.depth), *top,
            right.at(b.reach, b.depth), right.at(b.reach, b.low), right.at(0.0, b.low),
            left.at(0.0, a.low)]


# -- seat
def _seated(seat: TrussSeat) -> list[Part]:
    from openfemconex.cb_scene import _column
    from openfemconex.gusset_joint_scene import _bead, _chord, _chord_joint

    j, node = seat.joint, seat.joint.chord.e
    place = _frame(node)
    outline = plate_outline(j)
    x1 = max(max(u for u, _ in outline), seat.offset + seat.length / 2) * 1.5
    out = _chord(j, -seat.end, x1)
    out.append(_gusset(outline, j.thickness, place))
    out += _members(j, place) + _chord_joint(j)
    up = -1.0 if seat.gusset_side else 1.0
    level = node + seat.level
    a, b = seat.offset - seat.length / 2, seat.offset + seat.length / 2
    grip = seat.plate_t
    if seat.plate is not None:
        w = seat.plate.width / 2
        face = level + up * seat.plate_t
        out.append(Part(_box(a, b, -w, w, level, face), PLATE, 1.0, "placa de apoyo"))
        half = _half_width(seat)
        out += [_bead((a, k * half, face), (b, k * half, face), seat.plate.weld)
                for k in (1.0, -1.0)]
    if seat.stiffeners is not None:
        s, t = seat.stiffeners, j.thickness / 2
        out += [Part(_box(seat.offset - s.thickness / 2, seat.offset + s.thickness / 2, k * t,
                          k * (t + s.width), 0.0 + _toe(seat), node + s.length), PLATE, 1.0,
                     "rigidizadores") for k in (1.0, -1.0)]
    sup, below = seat.support, 300.0
    if isinstance(sup, SeatColumn):
        cap = sup.cap
        out.append(Part(_box(seat.offset - cap.length / 2, seat.offset + cap.length / 2,
                             -cap.width / 2, cap.width / 2, level - up * cap.thickness, level),
                        PLATE, 1.0, "placa superior"))
        for q in _column(sup.column, 0.0, level - up * cap.thickness,
                         level - up * (cap.thickness + below), "columna"):
            out.append(Part(q.mesh.translate((seat.offset, 0.0, 0.0), inplace=False), q.color,
                            q.opacity, q.name))
        grip += cap.thickness
    elif isinstance(sup, SeatBeam):
        half = 1.5 * seat.length + 150.0
        for q in beam_parts(sup.beam, -half, half):
            mesh = q.mesh if sup.parallel else q.mesh.rotate_z(90.0, inplace=False)
            mesh = mesh.translate((seat.offset, 0.0, level - up * sup.beam.d / 2), inplace=False)
            out.append(Part(mesh, q.color, q.opacity, "viga de apoyo"))
        grip += sup.beam.tf
    else:
        wide = 1.6 * (seat.plate.width if seat.plate is not None else 2 * _half_width(seat))
        deep = min(sup.depth or 400.0, 500.0)
        out.append(Part(_box(seat.offset - 0.9 * seat.length, seat.offset + 0.9 * seat.length,
                             -wide / 2, wide / 2, level - up * deep, level), CONCRETE, 0.45,
                        "concreto"))
        grip += sup.hef
    if seat.bolts is not None:
        g, d = seat.bolts, seat.bolts.bolt.diameter
        first = seat.offset - g.run / 2
        z0, z1 = level - up * (grip - seat.plate_t + 0.7 * d), \
            level + up * (seat.plate_t + _flange(seat) + 0.7 * d)
        out += [Part(_cylinder((first + i * g.spacing, k * g.gage / 2, z0),
                               (first + i * g.spacing, k * g.gage / 2, z1), d), BOLT, 1.0,
                     "pernos del asiento") for i in range(g.rows) for k in (1.0, -1.0)]
    return out


def _half_width(seat: TrussSeat) -> float:
    c = seat.joint.chord
    if isinstance(c, HSSChord):
        return c.shape.bf / 2
    piece = ChordPiece(c, 1e4)
    full = piece.flange[1] + (seat.joint.thickness / 2 if isinstance(c, AngleChord) else 0.0)
    return full if not seat.gusset_side else full - piece.flange[1] + 2 * piece.flange[0]


def _flange(seat: TrussSeat) -> float:
    c = seat.joint.chord
    if seat.through_plate or isinstance(c, HSSChord):
        return 0.0
    return ChordPiece(c, 1e4).flange[0]


def _toe(seat: TrussSeat) -> float:
    """Ordinate of the inner face of the outstanding legs, flange or face of the chord."""
    c = seat.joint.chord
    depth = c.shape.d if isinstance(c, HSSChord) else ChordPiece(c, 1e4).depth
    return c.e if isinstance(c, HSSChord) else c.e - depth + ChordPiece(c, 1e4).flange[0]


# -- column
def _against_column(joint: TrussColumnGusset) -> list[Part]:
    import numpy as np

    from openfemconex.gusset_joint_scene import _bead

    base, col, side = joint.joint, joint.column, joint.connection
    t = base.thickness

    def place(u: float, w: float, y: float = 0.0):
        return np.array([joint.setback + w, y, u])

    reach = max(joint.top_edge, joint.bottom_edge) + 1.2 * col.d
    # the face of the flange, or that of the web, at x = 0
    rects = [(-col.d, -col.d + col.tf, -col.bf / 2, col.bf / 2),
             (-col.tf, 0.0, -col.bf / 2, col.bf / 2),
             (-col.d + col.tf, -col.tf, -col.tw / 2, col.tw / 2)]
    if joint.on_web:
        rects = [(y0 - col.tw / 2, y1 - col.tw / 2, x0 + col.d / 2, x1 + col.d / 2)
                 for x0, x1, y0, y1 in rects]
    out = [Part(_box(*r, -reach, reach), STEEL, 1.0, "columna") for r in rects]
    out.append(_gusset(gusset_outline(base), t, place))
    out += _members(base, place)
    low, high = -joint.bottom_edge, joint.top_edge
    middle = (low + high) / 2
    if isinstance(side, GussetWeld):
        out += [_bead((0.0, k * t / 2, low), (0.0, k * t / 2, high), side.size)
                for k in (1.0, -1.0)]
        return out
    if isinstance(side, GussetEndPlate):
        d = side.bolt.diameter
        out.append(Part(_box(0.0, side.thickness, -side.width / 2, side.width / 2,
                             middle - side.length / 2, middle + side.length / 2), PLATE, 1.0,
                        "placa de extremo"))
        out += [_bead((side.thickness, k * t / 2, low), (side.thickness, k * t / 2, high),
                      side.weld) for k in (1.0, -1.0)]
        inner = (col.tw if joint.on_web else col.tf) + 0.7 * d
        out += [Part(_cylinder((-inner, k * side.gage / 2, middle + z),
                               (side.thickness + 0.7 * d, k * side.gage / 2, middle + z), d),
                     BOLT, 1.0, "pernos a la columna") for z in side.heights()
                for k in (1.0, -1.0)]
        return out
    assert isinstance(side, GussetShear)
    el: Any = side.connection.element
    z0 = low + side.bottom
    d, p = el.bolt.diameter, el.thickness if hasattr(el, "thickness") else el.t
    rows = [z0 + el.lev + i * el.spacing for i in range(el.rows)]
    if isinstance(el, DoubleAngle):
        a, leg = side.connection.beam_bolt_line, side.connection.outstanding_leg
        inner = (col.tw if joint.on_web else col.tf) + 0.7 * d
        for k in (1.0, -1.0):
            out += [Part(_box(0.0, a + el.leh_beam, k * t / 2, k * (t / 2 + p), z0,
                              z0 + el.length), PLATE, 1.0, "ángulos"),
                    Part(_box(0.0, p, k * (t / 2 + p), k * (t / 2 + leg), z0, z0 + el.length),
                         PLATE, 1.0, "ángulos")]
            y = k * side.connection.gage / 2
            out += [Part(_cylinder((-inner, y, z), (p + 0.7 * d, y, z), d), BOLT, 1.0,
                         "pernos a la columna") for z in rows]
        grip = t / 2 + p + 0.7 * d
    else:
        a = el.a
        out.append(Part(_box(0.0, a + el.leh, t / 2, t / 2 + p, z0, z0 + el.length), PLATE, 1.0,
                        "placa simple"))
        out += [_bead((0.0, y, z0), (0.0, y, z0 + el.length), el.weld)
                for y in (t / 2, t / 2 + p)]
        grip = t / 2 + p + 0.7 * d
    out += [Part(_cylinder((a, -grip, z), (a, grip, z), d), BOLT, 1.0, "pernos de la cartela")
            for z in rows]
    return out


def parts(joint: SplicedChordJoint | TrussSeat | TrussColumnGusset) -> list[Part]:
    if isinstance(joint, SplicedChordJoint):
        return _spliced(joint)
    if not isinstance(joint, TrussSeat):
        return _against_column(joint)
    out = _seated(joint)
    if joint.gusset_side:  # the top chord: its members hang from it
        out = [Part(q.mesh.rotate_x(180.0, point=(0.0, 0.0, 0.0), inplace=False), q.color,
                    q.opacity, q.name) for q in out]
    return out
