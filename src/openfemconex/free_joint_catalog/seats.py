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

from openfemconex.free_joint import Cut, FreeJoint, Member, Plate, Weld
from openfemconex.free_joint_catalog.common import (
    Conversion,
    NotYet,
    bolts,
    continuity,
    edge,
    flat_tube,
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
        if isinstance(s, HSSShape):
            flat_tube(s)
        m = Member(name, section, slope=90.0 - tilt if up else -90.0, carries=ALL, grade=s.grade,
                   length=abs(at[2]) + 1.25 * max(s.d, s.bf))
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

    def stiffeners(self, st, column, flange_weld: float, way: float, electrode: str) -> None:
        if st is None:
            return
        arm = (column.length - column.face_thickness) / 2
        xs = {"": 0.0} if st.pairs == 1 else {"1": -arm, "2": arm}
        s = self.shape
        self.joint.operations += continuity(
            "viga", s, {k: self.level(x) for k, x in xs.items()}, st.thickness,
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


def convert_beam_on_column(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import beam_on_column_project as project

    c = project.build(dict(data), units)
    if c.beam.profile is not None:
        raise NotYet(tr("las vigas de altura variable y las acarteladas todavía no se pueden "
                        "describir en un nudo libre"))
    if c.slope:
        raise NotYet(tr("la viga inclinada sobre una columna todavía no se convierte"))
    s, tp, h = c.beam.shape, c.tp, c.beam.shape.d / 2
    sums = _sums(project, data, units)
    arms = tuple(_arm(sums[f"M{i}"], sums[f"V{i}"], s.d) for i in (1, 2))
    o = _OverBeam(data, s, c.beam.end_distance, (arms[0], arms[1]))
    electrode, ops, face = _electrode(data), o.joint.operations, "viga.bottom"
    column = o.column("columna", c.column, (o.x(0.0), c.eccentricity, -h - tp), up=False,
                      section=str(data["column"]))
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
    o.stiffeners(c.stiffeners, c.footprint, c.stiffener_flange_weld
                 or (c.stiffeners.weld_size if c.stiffeners else 0.0), -1.0, electrode)
    up = (("columna", "N", -1.0),)
    turn = {f"M{i}": ("M", (0.0, 1.0, 0.0), f) for i, f in ((1, -1.0), (2, 1.0))}
    push = {"Hx": ("V", (1.0, 0.0, 0.0), -1.0), "Hy": ("V", (0.0, 1.0, 0.0), -1.0)}
    notes = [tr(BEAM_NOTE)]
    if c.brace is not None:
        notes.append(tr("la riostra del ala inferior"))
    return Conversion(o.joint, {"V1": up, "V2": up, "P": up, **_forces(column, {**turn, **push})},
                      {"columna": h + tp}, notes)
