# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""A column on a beam and a beam over a column as free joints. The beam holds the joint: its ends
are as far as they give, with the forces of the load cases together, the moment that the catalogue
has in the beam at the column."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import numpy as np
from openconex.core.model import HSSShape
from openconex.units import UnitSystem

from openfemconex.free_joint import Cut, FreeJoint, Member, Plate, Taper, Weld
from openfemconex.free_joint_catalog.common import (
    Conversion,
    NotYet,
    bolts,
    continuity,
    edge,
    rect,
    ring,
)
from openfemconex.i18n import tr

__all__ = ["convert_beam_on_column", "convert_column_on_beam"]

ALL = ("N", "Vy", "Vz", "Mx", "My", "Mz")
FLAT = {"u": (1.0, 0.0, 0.0), "v": (0.0, 1.0, 0.0)}


class _OverBeam:
    """A beam along x with its depth centred at z = 0, and what stands on or hangs from it. ``x``
    is measured from the axis of the column; a beam that ends beside it starts at the node."""

    def __init__(self, data: Mapping[str, Any], shape, end: float | None,
                 reach: tuple[float, float]) -> None:
        self.joint = FreeJoint(str(data.get("name") or ""))
        self.shape, self.end = shape, end
        self.shift = 0.0 if end is None else -end
        if end is None:
            beam = Member("viga", shape.name, continuous=True, length=reach[1],
                          back_length=reach[0], supported=True, grade=shape.grade)
        else:
            beam = Member("viga", shape.name, azimuth=180.0, length=reach[0] + end,
                          supported=True, ends="fixed", grade=shape.grade)
        beam.roll = 90.0 if isinstance(shape, HSSShape) and shape.d < shape.bf else 0.0
        self.beam = beam
        self.joint.members.append(beam)

    def x(self, x: float) -> float:
        return x + self.shift

    def level(self, x: float) -> float:
        """The same section along the axis of the member."""
        return x if self.end is None else self.end - x

    def face(self, top: bool) -> str:
        """The flange or the wall of the beam that looks up or down."""
        if not isinstance(self.shape, HSSShape):
            return "viga.top" if top else "viga.bottom"
        from openfemconex.free_joint_catalog.common import pieces_of

        walls = {n: p for n, p in pieces_of(FreeJoint("", [self.beam])).items()
                 if abs(p.normal[2]) > 0.9}
        return (max if top else min)(walls, key=lambda n: walls[n].origin[2])

    def column(self, name: str, column, at: tuple[float, float, float], *, up: bool,
               section: str, tilt: float = 0.0) -> Member:
        """A column that starts at a point of its axis; ``tilt``: degrees that it leans to +x. It
        is short: its free end sways, and there the rest of the building would hold it."""
        s = column.shape
        m = Member(name, section, slope=90.0 - tilt if up else -90.0 + tilt, carries=ALL,
                   grade=s.grade, length=abs(at[2]) + 1.25 * max(s.d, s.bf))
        along = column.web_along_beam if not isinstance(s, HSSShape) else \
            (s.d >= s.bf) == column.web_along_beam
        m.roll = 0.0 if along else 90.0
        _, y, z = m.axes()
        m.offset = (float(np.dot(at, y)), float(np.dot(at, z)))
        self.joint.members.append(m)
        return m

    def plate(self, name: str, p, z: float, y: float, grade: str) -> None:
        """A horizontal plate centred under or over the column."""
        self.joint.operations.append(
            Plate(name, p.thickness, rect(self.x(-p.length / 2), self.x(p.length / 2),
                                          y - p.width / 2, y + p.width / 2), (0.0, 0.0, z),
                  grade=grade, **FLAT))

    def around(self, column: str, to: str, weld, electrode: str, milled: bool) -> None:
        size = 0.0 if weld.kind == "cjp" else weld.size
        self.joint.operations.append(Weld(f"soldadura {column}", column, to, size,
                                          electrode=electrode, bearing=milled and size > 0))

    def levels(self, st, column) -> dict[str, float]:
        """Of the stiffeners over or under the column, along the beam."""
        arm = (column.length - column.face_thickness) / 2
        xs = {"": 0.0} if st.pairs == 1 else {"1": -arm, "2": arm}
        return {k: self.level(x) for k, x in xs.items()}

    def stiffeners(self, st, column, flange_weld: float, way: float, electrode: str) -> None:
        if st is None:
            return
        s = self.shape
        self.joint.operations += continuity(
            "viga", s, self.levels(st, column), st.thickness,
            width=st.width, length=0.0 if st.full_depth else s.d / 2 - s.tf, clip=st.clip,
            weld=flange_weld, web_weld=st.weld_size, way=way, electrode=electrode)


def _forces(m: Member, keys: Mapping[str, tuple[str, tuple[float, float, float], float]]
            ) -> dict[str, tuple[tuple[str, str, float], ...]]:
    """What each key is in the axes of a member: ``keys`` gives the kind (``V`` or ``M``), the
    direction in the axes of the joint and a factor. In a leaning column its nearest axis."""
    out = {}
    for key, (kind, way, factor) in keys.items():
        parts = [(axis, round(float(np.dot(way, u)))) for axis, u in zip("xyz", m.axes(),
                                                                       strict=True)]
        out[key] = tuple((m.name, ("N" if kind == "V" and a == "x" else kind + a), factor * f)
                         for a, f in parts if f)
    return out


def _electrode(data: Mapping[str, Any]) -> str:
    return str((data.get("weld") or {}).get("electrode") or "E70XX")


def _sums(module, data, units: UnitSystem) -> dict[str, float]:
    """Each force added over the load cases, those that pull up the column apart."""
    out: dict[str, float] = {}
    for case in module.case_values(dict(data), units).values():
        for key, value in case.items():
            out[key] = out.get(key, 0.0) + abs(value)
    return out


def _arm(moment: float, force: float, depth: float) -> float:
    """Distance to the point of the beam without moment, within what can be modelled."""
    return min(max(moment / force if force else 0.0, 1.5 * depth), 6.0 * depth)


BEAM_NOTE = ("el momento de la viga de cada caso: aquí sale del largo de la viga hasta sus "
             "apoyos, elegido con la suma de los casos")


def convert_column_on_beam(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import column_on_beam_project as project

    c = project.build(dict(data), units)
    tx, ty = project.tilt(dict(data))
    if ty:
        raise NotYet(tr("una columna inclinada hacia el lado de la viga todavía no se convierte"))
    s = c.beam.shape
    tube = isinstance(s, HSSShape)
    sums = _sums(project, data, units)
    arm = _arm(2 * sums["Mb"], sums["N"], s.d)
    o = _OverBeam(data, s, c.beam.end_distance, (arm, arm))
    h, tp, e = s.d / 2, c.plate_thickness, c.eccentricity
    electrode = _electrode(data)
    grade = str(data.get("plate_grade") or "ASTM A572 Gr. 50")
    base = c.true_column if getattr(c, "true_column", None) is not None else c.column
    upper = o.column("columna", base, (o.x(0.0), e, h + tp), up=True, tilt=tx,
                     section=str(data["column"]))
    loads = {"N": (("columna", "N", 1.0),), **_forces(upper, _keys(""))}
    ops = o.joint.operations
    notes = [tr(BEAM_NOTE)]
    low = None
    if c.through:
        low = o.column("columna inferior", c.lower_column or c.column,
                       (o.x(0.0), e, -h - tp), up=False,
                       section=str(data.get("lower_column") or data["column"]))
        if data.get("lower_forces"):
            loads |= {"Ni": ((low.name, "N", 1.0),), **_forces(low, _keys("i"))}
        else:  # the axial force goes through; the beam takes the rest
            loads["N"] = (*loads["N"], (low.name, "N", 1.0))
    for column, top in (("columna", True), ("columna inferior", False))[:1 + c.through]:
        face, z = o.face(top), (1.0 if top else -1.0) * (h + tp / 2)
        mark = "" if top else " inferior"
        if c.plate is None:
            ops.append(Cut(column, face))
            o.around(column, face, c.weld, electrode, c.milled)
            continue
        o.plate(f"placa{mark}", c.plate, z, e, grade)
        ops.append(Cut(column, f"placa{mark}"))
        o.around(column, f"placa{mark}", c.weld, electrode, c.milled)
        if c.bolts is not None:
            points = [(o.x(x), e + y) for x in c.bolts.xs() for y in c.bolts.ys()]
            ops.append(bolts(f"pernos{mark}", (f"placa{mark}", face), points, c.bolts.bolt,
                             **FLAT))
        else:
            ops.append(Weld(f"soldadura placa{mark}", f"placa{mark}", face, c.plate.weld_size,
                            electrode=electrode))
    if not tube:
        o.stiffeners(c.stiffeners, c.column, c.stiffeners.weld_size if c.stiffeners else 0.0,
                     1.0, electrode)
    at = {"columna": (h + tp) / math.cos(math.radians(tx))}
    if low is not None:
        at["columna inferior"] = h + tp
    loads["Mb"] = ()  # in the length of the beam
    return Conversion(o.joint, loads, at, notes)


def _keys(mark: str) -> dict[str, tuple[str, tuple[float, float, float], float]]:
    x, y, z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    return {f"Vx{mark}": ("V", x, 1.0), f"Vy{mark}": ("V", y, 1.0), f"Mx{mark}": ("M", x, 1.0),
            f"My{mark}": ("M", y, 1.0), f"T{mark}": ("M", z, 1.0)}


def _taper(o: _OverBeam, start: float, angle: float, back: bool) -> None:
    """The bottom flange goes up from the end of its flat part until the end of the beam, or
    until a quarter of its depth is left."""
    long = o.beam.back_length if back else o.beam.length
    start = start if o.end is None else o.end + start
    slope = math.tan(math.radians(angle))
    length = min(long - start - o.shape.d / 4, 0.7 * o.shape.d / slope)
    o.joint.operations.append(Taper("viga", "bottom", start, angle, length, back))


def _haunch(o: _OverBeam, s, profile) -> str:
    """Plates of a haunch under the beam; the name of its flange over the column."""
    b, half = profile.haunch.beam, profile.flat / 2
    top, deep = -b.d / 2, s.d - b.d  # of the haunch, and its depth
    grade, ops = getattr(s, "grade", "") or b.grade, o.joint.operations
    z = top - deep + s.tf / 2
    ends = [x if o.end is None or -side * x < o.end else 0.0
            for side, x in ((-1, profile.haunch.left), (1, profile.haunch.right))]
    ops.append(Plate("acartela ala", s.tf, rect(o.x(-half), o.x(half), -s.bf / 2, s.bf / 2),
                     (0.0, 0.0, z), grade=grade, **FLAT))
    names, web = ["acartela ala"], [(o.x(-half), top - deep + s.tf), (o.x(half), top - deep + s.tf)]
    for side, x in zip((-1, 1), ends, strict=True):
        if not x:
            continue
        angle = math.atan2(deep, x - half)
        long = (x - half) / math.cos(angle) + s.tf
        name = f"acartela ala {'izquierda' if side < 0 else 'derecha'}"
        ops.append(Plate(name, s.tf, rect(0.0, long, -s.bf / 2, s.bf / 2),
                         (o.x(side * half), 0.0, z),
                         (side * math.cos(angle), 0.0, math.sin(angle)), (0.0, 1.0, 0.0),
                         cut_to=("viga.bottom",), grade=grade))
        names.append(name)
        # its inner face, over the flat part and at the beam
        turn = half - s.tf / 2 * math.tan(angle / 2)
        inner = z + s.tf / 2
        point = (o.x(side * turn), inner)
        tip = (o.x(side * (turn + (top - inner) / math.tan(angle))), top)
        web[0 if side < 0 else -1] = point
        web = [tip, *web] if side < 0 else [*web, tip]
    if not ends[1]:
        web.append((web[-1][0], top))
    if not ends[0]:
        web.insert(0, (web[0][0], top))
    ops.append(Plate("acartela alma", s.tw, tuple(web), grade=grade))
    electrode = f"E{round(profile.FEXX / 6.894757)}XX"
    for name in names:
        ops.append(Weld(f"soldadura {name} alma", "acartela alma", name, profile.web_weld,
                        electrode=electrode))
    ops.append(Weld("soldadura acartela alma", "acartela alma", "viga.bottom", profile.web_weld,
                    electrode=electrode))
    for name in names[1:]:
        ops.append(Weld(f"soldadura {name} quiebre", name, names[0], 0.0, electrode=electrode))
        ops.append(Weld(f"soldadura {name} viga", name, "viga.bottom", 0.0, electrode=electrode))
    return names[0]


def _at_breaks(o: _OverBeam, s, profile, electrode: str) -> None:
    """The pairs of stiffeners where the bottom flange turns, at the side of the flat part."""
    st, half = profile.stiffeners, (profile.flat - profile.stiffeners.thickness) / 2
    levels = {k: o.level(side * half) for k, side, a in
              zip(("quiebre 1", "quiebre 2"), (-1, 1), profile.bottom(s), strict=True) if a}
    b = profile.haunch.beam if profile.haunch else s
    length = 0.0 if st.full_depth or profile.haunch else s.d / 2 - s.tf
    size = {"clip": st.clip, "weld": st.weld_size, "web_weld": st.weld_size,
            "electrode": electrode, "width": st.width}
    if not profile.haunch or st.full_depth:
        o.joint.operations += continuity("viga", b, levels, st.thickness, length=length, way=-1.0,
                                         **size)
    if profile.haunch:
        _in_haunch(o, s, b, levels, st, st.weld_size, electrode)


def _in_haunch(o: _OverBeam, s, b, levels: Mapping[str, float], st, weld: float,
               electrode: str) -> None:
    """Pairs of stiffeners between the flange of a haunch and the beam."""
    low, high = -(s.d - b.d / 2) + s.tf, -b.d / 2
    y0, y1 = s.tw / 2, s.tw / 2 + st.width
    half = ((y1, high), (y0 + st.clip, high), (y0, high - st.clip), (y0, low + st.clip),
            (y0 + st.clip, low), (y1, low))
    for key, x in levels.items():
        for side in (1, -1):
            name = f"rigidizador acartela {key}{'+' if side > 0 else '−'}"
            o.joint.operations += [
                Plate(name, st.thickness, tuple((side * y, z) for y, z in half), (x, 0.0, 0.0),
                      (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), member="viga"),
                Weld(f"{name} ala", name, "acartela ala", weld, electrode=electrode),
                Weld(f"{name} viga", name, "viga.bottom", weld, electrode=electrode),
                Weld(f"{name} alma", name, "acartela alma", st.weld_size, electrode=electrode)]


def convert_beam_on_column(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import beam_on_column_project as project

    c = project.build(dict(data), units)
    s, tp, h = c.beam.shape, c.tp, c.beam.shape.d / 2
    profile = c.beam.profile
    haunch = profile.haunch if profile else None
    if profile and (profile.top_left or profile.top_right):
        raise NotYet(tr("el ala superior inclinada de la viga todavía no se convierte"))
    if haunch:  # the member is the beam; the haunch goes under it
        h = s.d - haunch.beam.d / 2
    sums = _sums(project, data, units)
    arms = tuple(_arm(sums[f"M{i}"], sums[f"V{i}"], s.d) for i in (1, 2))
    o = _OverBeam(data, haunch.beam if haunch else s, c.beam.end_distance, (arms[0], arms[1]))
    electrode, ops, face = _electrode(data), o.joint.operations, "viga.bottom"
    notes = [tr(BEAM_NOTE)]
    if haunch:
        face = _haunch(o, s, profile)
    elif profile:
        if not o.shape.name.startswith("W"):
            o.beam.section = "PL{:g}X{:g}X{:g}X{:g}".format(
                *(round(v, 4) for v in (s.d, s.bf, s.tf, s.tw)))
        for angle, back in ((profile.left, True), (profile.right, False)):
            if angle and (o.end is None or back):
                _taper(o, profile.flat / 2, angle, o.end is None and back)
    column = o.column("columna", c.column, (o.x(0.0), c.eccentricity, -h - tp), up=False,
                      section=str(data["column"]), tilt=-c.slope)
    if c.slope:
        notes.append(tr("la posición: el modelo tiene los ejes de la viga, y la que se inclina es "
                        "la columna"))
    if c.plate is None:
        ops.append(Cut("columna", face))
        o.around("columna", face, c.weld, electrode, c.milled)
    else:
        o.plate("placa", c.plate, -h - tp / 2, 0.0,
                str(data.get("plate_grade") or "ASTM A572 Gr. 50"))
        ops.append(Cut("columna", "placa"))
        o.around("columna", "placa", c.weld, electrode, c.milled)
        if c.bolts is not None:
            ops.append(bolts("pernos", ("placa", face),
                             [(o.x(x), y) for x in ring(c.bolts.spacing, 2)
                              for y in ring(c.bolts.gage, 2)], c.bolts.bolt, **FLAT))
        else:
            wide = c.plate.width > s.bf
            piece, to = (face, "placa") if wide else ("placa", face)
            ops.append(Weld("soldadura placa", piece, to, c.plate_weld, electrode=electrode,
                            edges=tuple(edge(o.joint, piece, (0, q, 0)) for q in (1, -1))))
    size = c.stiffener_flange_weld or (c.stiffeners.weld_size if c.stiffeners else 0.0)
    if not haunch or (c.stiffeners and c.stiffeners.full_depth):
        o.stiffeners(c.stiffeners, c.footprint, size, -1.0, electrode)
    if haunch and c.stiffeners:
        _in_haunch(o, s, haunch.beam, o.levels(c.stiffeners, c.footprint), c.stiffeners, size,
                   electrode)
    if profile and profile.stiffeners:
        _at_breaks(o, s, profile, electrode)
    if c.brace is not None:
        notes.append(tr("la riostra del ala inferior"))
    else:
        notes.append(tr("la fuerza de arriostramiento del ala superior (AISC 360-22, Apéndice 6)"))
    top = np.array([o.x(0.0), c.eccentricity, -h - tp])
    loads = _from_column(column, top, math.radians(c.slope), s.d - h,
                         bool(data.get("vertical_loads", True)))
    return Conversion(o.joint, loads, {"columna": float(top @ column.axes()[0])}, notes)


def _from_column(m: Member, top: np.ndarray, slope: float, above: float,
                 vertical: bool) -> dict[str, tuple[tuple[str, str, float], ...]]:
    """What the column gives at its ``top`` for a unit of each force of the beam. The forces go
    through the point where the axes of the beam and of the column cross; ``Hy`` goes through the
    top flange, ``above`` that point."""
    turn = slope if vertical else 0.0
    up = np.array([math.sin(turn), 0.0, math.cos(turn)])
    along = np.array([math.cos(turn), 0.0, -math.sin(turn)])
    across = np.array([0.0, 1.0, 0.0])
    cross = np.array([-top[2] * math.tan(slope), 0.0, -top[2]])  # from the top of the column
    zero = np.zeros(3)
    given = {**{k: (up, cross, zero) for k in ("V1", "V2", "P")},
             "Hx": (-along, cross, zero),
             "Hy": (-across, cross + [0.0, 0.0, above], zero),
             "M1": (zero, zero, -across), "M2": (zero, zero, across)}
    axes, out = m.axes(), {}
    for key, (force, at, moment) in given.items():
        values = [*(axes @ force), *(axes @ (moment + np.cross(at, force)))]
        out[key] = tuple((m.name, c, float(v)) for c, v in zip(
            ("N", "Vy", "Vz", "Mx", "My", "Mz"), values, strict=True) if abs(v) > 1e-9)
    return out
