# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The joints of trusses as free joints: welded tubes, members on a gusset and the support on a
column. The chord holds the joint; its left end takes the force that the catalogue has there."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

import numpy as np
from openconex.connections.truss.gusset_joint import (
    AngleChord,
    GussetJoint,
    HSSChord,
    TeeChord,
    placed_members,
)
from openconex.kernel import hss
from openconex.units import UnitSystem

from openfemconex.free_joint import Cut, FreeJoint, Member, Plate, Slot, Weld
from openfemconex.free_joint.pieces import shape_of
from openfemconex.free_joint_catalog.common import (
    Conversion,
    bolts,
    double,
    pieces_of,
    rect,
    rib,
    ring,
    square,
)
from openfemconex.free_joint_catalog.gussets import brace_end
from openfemconex.i18n import tr

__all__ = ["convert_gusset_joint", "convert_hss_joint", "convert_truss_support"]

ALL = ("N", "Vy", "Vz", "Mx", "My", "Mz")
ACROSS = {"u": (0.0, 1.0, 0.0), "v": (0.0, 0.0, 1.0)}
REST = 6.0
"""Length of the branches of a K joint, over their depth: the rest of each one, pinned at the next
joint, holds its turn a little."""


def _chord(section: str, grade: str, left: float, right: float, **more: Any) -> Member:
    """A chord along x whose far end is the left one: the force given to it acts there."""
    return Member("cordón", section, azimuth=180.0, continuous=True, length=left,
                  back_length=right, supported=True, grade=grade, **more)


def _facing(joint: FreeJoint, member: str, way) -> str:
    """The wall of a tube that looks to a side."""
    if not square(shape_of(joint.member(member))):
        return member  # a round tube is cut and welded all around
    walls = pieces_of(FreeJoint("", [replace(joint.member(member), supported=True)]))
    way = np.asarray(way, dtype=float)
    return max(walls, key=lambda k: float(abs(walls[k].normal @ way) + 1e-3 * np.sign(
        (walls[k].origin - _middle(walls)) @ way)))


def _middle(walls) -> np.ndarray:
    return np.mean([p.origin for p in walls.values()], axis=0)


# ------------------------------------------------------------------------- welded tubes
def convert_hss_joint(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import hss_joint_project as project

    j = project.build(dict(data), units)
    e, notes = j.eccentricity, []
    axes, reach = [], [0.0, 0.0]
    for i, b in enumerate(j.branches):
        up, way = j.face(i), j.leans[i]
        d = np.array([way * math.cos(b.theta), 0.0, up * b.sin])
        axes.append(d)
        middle = way * (j.H / 2 + e) / math.tan(b.theta) if b.angle < 90 else 0.0
        reach = [max(reach[0], b.footprint / 2 - middle), max(reach[1], b.footprint / 2 + middle)]
    free = 1.5 * max(j.B, j.H)
    joint = FreeJoint(str(data.get("name") or ""), [
        _chord(j.chord.name, j.chord.grade, reach[0] + free, reach[1] + free,
               roll=0.0 if j.H >= j.B else 90.0)])
    if j.end_distance is not None:
        notes.append(tr("el extremo libre del cordón, que aquí sigue a los dos lados"))
    loads: dict[str, tuple] = {"N0": (("cordón", "N", 1.0),)}
    faces, names = [], []
    for i, (b, d) in enumerate(zip(j.branches, axes, strict=True)):
        name = "rama" if j.kind == "TY" else ("izquierda", "derecha")[i] if j.kind == "K" else \
            ("arriba", "abajo")[i]
        n = i + 1
        m = Member(name, b.shape.name, grade=b.shape.grade,
                   azimuth=180.0 if d[0] < -1e-9 else 0.0,
                   slope=math.degrees(math.atan2(d[2], abs(d[0]))),
                   roll=0.0 if b.H >= b.B else 90.0,
                   length=(j.H / 2 + abs(e)) / b.sin + b.footprint / 2
                   + (REST if j.kind == "K" else 2.0) * max(b.H, b.B),
                   carries=("N", "My") if j.kind == "K" else ALL)
        x, y, z = m.axes()
        node = np.array([0.0, 0.0, -e])
        m.offset = (float(node @ y), float(node @ z))
        joint.members.append(m)
        names.append(name)
        loads[f"N{n}"] = ((name, "N", 1.0),)
        # both turn about an axis of the joint: counter-clockwise in the drawing, that is -y,
        # and about x
        for key, about in ((f"Mi{n}", (0.0, -1.0, 0.0)), (f"Mo{n}", (1.0, 0.0, 0.0))):
            loads[key] = tuple((name, c, float(np.dot(about, a)))
                               for c, a in (("Mx", x), ("My", y), ("Mz", z))
                               if abs(np.dot(about, a)) > 1e-6)
        faces.append(_facing(joint, "cordón", (0.0, 0.0, j.face(i))))
    order = range(len(names))
    if j.overlapped:  # the branch that goes over the other one is cut by it too
        order = (1 - j.overlapping, j.overlapping)
    for i in order:
        name, weld = names[i], j.branches[i].weld
        kw = {"electrode": str(data.get("electrode") or "E70XX")}
        size = 0.0 if weld.method == "cjp" else weld.size or weld.effective_throat * math.sqrt(2)
        joint.operations.append(Cut(name, faces[i]))
        if j.overlapped and i == j.overlapping:
            other = _facing(joint, names[1 - i], np.array([1.0, 0.0, 0.0]) * j.leans[i])
            joint.operations += [Cut(name, other),
                                 Weld(f"filete {name} sobre {names[1 - i]}", name, other, size,
                                      **kw)]
        joint.operations.append(Weld(f"filete {name}", name, faces[i], size, **kw))
    return Conversion(joint, loads, {}, notes)


# ------------------------------------------------------------------------- with a gusset
def convert_gusset_joint(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import gusset_joint_project as project

    j = project.build(dict(data), units)
    if not isinstance(j, GussetJoint):
        from openfemconex.free_joint_catalog.truss_ends import convert_end

        return convert_end(data, units, j)
    chord, t, node = j.chord, j.thickness, j.chord.e
    outline = project.plate_outline(j)
    us = [u for u, _ in outline]
    depth = chord.leg if isinstance(chord, AngleChord) else \
        chord.d if isinstance(chord, TeeChord) else chord.shape.d
    left, right = 2.0 * depth - min(us), max(us) + 2.0 * depth
    if isinstance(chord, HSSChord):
        s = chord.shape
        bar = _chord(s.name, s.grade, left, right, roll=0.0 if s.d >= s.bf else 90.0)
    elif isinstance(chord, TeeChord):
        bar = _chord(chord.label, chord.grade, left, right)
    else:
        other = float(chord._shape["d"] + chord._shape["b"]) - chord.leg
        bar = _chord(double(chord.label, chord.leg, other), chord.grade, left, right, gap=t,
                     reference="back", offset=(0.0, node - chord.leg))
    joint = FreeJoint(str(data.get("name") or ""), [bar])
    done = Conversion(joint, {"N0": (("cordón", "N", 1.0),)})
    if isinstance(chord, HSSChord) and chord.end is not None:
        done.notes.append(tr("el extremo libre del cordón, que aquí sigue a los dos lados"))
    joint.operations.append(Plate("cartela", t, tuple((float(u), float(w)) for u, w in outline),
                                  origin=(0.0, 0.0, node), grade=j.grade))
    _to_chord(j, joint)
    for (side, m), key, name in zip(placed_members(j).items(), _keys(j),
                                    _names(j), strict=True):
        way = -1.0 if side == "left" else 1.0
        brace_end(done, name, m, -m.offset, lambda u, w, way=way: (way * u, node + w), "cartela")
        done.loads[key] = ((name, "N", 1.0),)  # type: ignore[index]
    return done


SIDES = {"left": ("PL", "diagonal izquierda"), "middle": ("PM", "montante"),
         "right": ("PR", "diagonal derecha")}


def _keys(j: GussetJoint) -> list[str]:
    return [SIDES[s][0] for s in j.members]


def _names(j: GussetJoint) -> list[str]:
    return [SIDES[s][1] for s in j.members]


def _to_chord(j: GussetJoint, joint: FreeJoint) -> None:
    """The welds or the bolts of the gusset to the chord."""
    chord, ops, um = j.chord, joint.operations, j.middle_edge
    kw = {"electrode": j.electrode}
    if isinstance(chord, HSSChord) and chord.through:
        _through(joint, chord.weld, j.electrode)
        return
    if isinstance(chord, HSSChord):
        ops.append(Weld("filetes cordón", "cartela", _facing(joint, "cordón", (0.0, 0.0, 1.0)),
                        chord.weld, **kw))
        return
    if isinstance(chord, TeeChord):
        ops.append(Weld("cartela a cordón", "cartela", "cordón.stem", throat=chord.throat, **kw))
        return
    legs = ("cordón.leg_z1", "cordón.leg_z2")
    if (b := chord.bolts) is not None:
        ops.append(bolts("pernos cordón", ("cartela", *legs),
                         [(x, chord.e - chord.leg + chord.heel + k * b.gage)
                          for x in ring(b.pitch, b.rows, um) for k in range(b.lines)], b.bolt))
        return
    for text, i, length in (("punta", 2, chord.toe_length), ("talón", 0, chord.heel_length)):
        if text == "talón" and length <= 0:
            continue
        run = {"start": (j.length - length) / 2, "length": length} if length else {}
        ops += [Weld(f"{text} cordón {k}", leg, "cartela", chord.weld, edges=(i,), **run, **kw)
                for k, leg in enumerate(legs, start=1)]


def _through(joint: FreeJoint, weld: float, electrode: str) -> None:
    """A gusset that goes through a tube, welded to both walls."""
    joint.operations += [Slot("cordón", "cartela"),
                         Weld("filetes cordón", "cordón", "cartela", weld, electrode=electrode)]


# ------------------------------------------------------------------------- on a column
MEMBERS = {"top_chord": "cordón superior", "bottom_chord": "cordón inferior",
           "diagonal": "diagonal", "vertical": "montante"}


def convert_truss_support(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import truss_project as project
    from openfemconex.tr_scene import bolt_points, stiffener_levels

    data = dict(data)
    s = project.build(data, units)
    column, tp, cp = s.column, s.truss_plate, s.column_plate
    electrode = str(data.get("electrode") or "E70XX")
    grade = str(data.get("plate_grade") or "ASTM A572 Gr. 50")
    if s.is_w:
        label, steel, depth = column.shape.name, column.shape.grade, column.shape.d
        f, face, roll = depth / 2, "columna.top", 0.0
    else:
        label, depth = str(data["column"]), column.H
        steel = str(data.get("column_grade") or "ASTM A500 Gr. C (rectangular)")
        f, face, roll = depth / 2 + cp.thickness, "placa columna", \
            0.0 if column.H >= column.B else 90.0
    t, free = tp.thickness, 1.2 * depth
    # an inclined member can only start past the node: the node is at the level of the diagonal
    geometry = project.member_geometry(data, units)
    level = next((g.z for g in geometry if g.role == "diagonal"), 0.0)
    joint = FreeJoint(str(data.get("name") or ""), [
        Member("columna", label, slope=90.0, roll=roll, continuous=True, supported=True,
               length=tp.top - level + free, back_length=tp.bottom + level + free, grade=steel)])
    if not s.is_w:
        _column_plate(joint, s, level, grade, electrode, stiffener_levels(s))
    joint.operations += [
        Plate("placa", t, rect(-tp.width / 2, tp.width / 2, -tp.bottom - level, tp.top - level),
              origin=(f + t / 2, 0.0, 0.0), grade=grade, **ACROSS),
        bolts("pernos", ("placa", face), [(y, z - level) for y, z in
                                                    bolt_points(s)], s.bolts.bolt, **ACROSS)]
    loads: dict[str, tuple] = {"Pc": (("columna", "N", 1.0),)}
    notes, load_at = [], {}
    ends = {m.role: m for m in s.members}
    blocks = data.get("members") or {}
    for g in geometry:
        name = MEMBERS[g.role]
        if g.x > 1.0:
            notes.append(tr("la barra «{name}», que no llega a la placa", name=name))
            continue
        m = Member(name, g.section, slope=g.angle,
                   carries=ALL,
                   grade=str((blocks.get(g.role) or {}).get("grade") or "ASTM A36"))
        x, y, z = m.axes()
        at = np.array([f + t, 0.0, g.z - level])
        load_at[name] = float(at @ x)
        m.length = load_at[name] + 3.0 * g.depth + 100.0
        m.offset = (float(at @ y), float(at @ z))
        joint.members.append(m)
        joint.operations += [Cut(name, "placa"),
                             Weld(f"filetes {name}", name, "placa", ends[g.role].weld_size,
                                  electrode=electrode)]
        short = project.ROLES[g.role][0]
        loads |= {f"{short}_{c}": ((name, c, 1.0),) for c in ALL}
    if s.bolts.slip_critical:
        notes.append(tr("la fricción de los pernos de deslizamiento crítico"))
    return Conversion(joint, loads, load_at, notes)


def _column_plate(joint: FreeJoint, s, level: float, grade: str, electrode: str,
                  levels: list[float]) -> None:
    """The plate welded to the corners of a tube, wider than it, with its triangular stiffeners
    to the side walls."""
    column, cp, kw = s.column, s.column_plate, {"electrode": electrode}
    ops, back = joint.operations, column.H / 2
    throat = hss.flare_bevel_throat(column.t, column.process)
    short = cp.bottom + cp.top - column.corner_weld_length
    run = {"start": short / 2, "length": column.corner_weld_length} if short > 1 else {}
    ops += [Plate("placa columna", cp.thickness,
                  rect(-cp.width / 2, cp.width / 2, -cp.bottom - level, cp.top - level),
                  origin=(back + cp.thickness / 2, 0.0, 0.0), grade=grade, **ACROSS),
            Weld("esquinas del tubo", _facing(joint, "columna", (1.0, 0.0, 0.0)),
                 "placa columna", throat=throat, edges=(0, 2), **run, **kw)]
    if (st := column.stiffener) is None:
        return
    for n, z in enumerate(levels, start=1):
        for side, sign in ((1.0, "+"), (-1.0, "−")):
            key = f"atiezador {n}{sign}"
            ops += [rib(key, st.thickness, (back, side * column.B / 2, z - level),
                        (0.0, side, 0.0), (-1.0, 0.0, 0.0), st.plate_leg, st.wall_leg, grade),
                    Weld(f"filetes {key} placa", key, "placa columna", st.weld_size, **kw),
                    Weld(f"filetes {key} tubo", key, _facing(joint, "columna", (0.0, side, 0.0)),
                         st.weld_size, **kw)]
