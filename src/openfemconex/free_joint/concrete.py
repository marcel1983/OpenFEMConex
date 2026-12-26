# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The concrete of a free joint: a block behind a plate, its anchors and its shear lug, placed
from the axes of the plate."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np
from openconex.connections.embedded_plate.plate import HeadedStud, headed_stud
from openconex.core.bolting import base_plate_hole
from openconex.core.materials import BOLTS, ELECTRODES, STEELS
from openconex.kernel.anchors import heavy_hex_bearing_area
from openconex.units import Kind, from_internal

from openfemconex.free_joint.model import ANCHOR_KINDS, Anchors, Concrete, JointError, Lug

if TYPE_CHECKING:
    from openfemconex.free_joint.pieces import Piece

__all__ = ["AnchorLine", "Block", "LugLine", "add_anchors", "add_lug", "place"]

INCH = 25.4
FAR = 1.0
"""The concrete goes on past an edge that is not given at least this many times its size."""


@dataclass
class AnchorLine:
    """An anchor in its block."""

    group: str
    number: int
    kind: str
    at: tuple[float, float]
    """From the centre of the plate, in the axes of the block."""
    diameter: float
    hole: float
    washer: float
    hef: float
    """0 for a bolt through the concrete."""
    head: float
    """Bearing area of its head [mm²]."""
    Fy: float
    Fu: float
    grade: str
    shear: bool

    @property
    def area(self) -> float:
        return math.pi * self.diameter ** 2 / 4

    @property
    def reach(self) -> float:
        """Radius of the plate that the nut, or the stud, presses or pulls."""
        return self.diameter if self.kind == "stud" else self.washer / 2


SEISMIC = ("", "overstrength", "ductile")
"""Options of ACI 318-19 §17.10.5.3 for the anchors."""


@dataclass
class LugLine:
    name: str
    width: float
    embedment: float
    thickness: float
    direction: str
    at: tuple[float, float]
    weld: float
    grade: str
    electrode: str


@dataclass
class Block:
    """A concrete with the plate on it. Its axes: u and v of the plate, and w = −(outwards), into
    the concrete; its origin, the centre of the plate on their common face."""

    name: str
    plate: str
    far: str
    origin: np.ndarray
    axes: np.ndarray
    """Rows: u, v and the direction out of the concrete, towards the plate."""
    sign: int
    """1 when the third axis goes along the normal of the plate."""
    size: tuple[float, float]
    """Of the plate along u and v."""
    fc: float
    thickness: float
    edges: tuple[float, float, float, float]
    held: str
    grout: float
    friction: float
    embedded: bool
    cracked: bool
    supplementary: bool
    lightweight: float
    area_ratio: float = 0.0
    front: float = 0.0
    """Level of the free face of the concrete over the origin: the thickness of an embedded
    plate."""
    plate_thickness: float = 0.0
    far_thickness: float = 0.0
    seismic: str = ""
    anchors: list[AnchorLine] = field(default_factory=list)
    lug: LugLine | None = None

    @property
    def plates(self) -> tuple[str, ...]:
        return (self.plate, self.far) if self.far else (self.plate,)

    @property
    def total(self) -> float:
        """Depth behind the plate."""
        return self.thickness + self.grout

    def world(self, u: float, v: float, w: float = 0.0) -> np.ndarray:
        return self.origin + np.array([u, v, w]) @ self.axes

    def local(self, p) -> np.ndarray:
        return self.axes @ (np.asarray(p, dtype=float) - self.origin)

    def head_level(self, a: AnchorLine) -> float:
        """Of the head of an anchor along the third axis."""
        if a.kind == "through":
            return -self.total
        return self.front - self.grout - a.hef

    @property
    def extent(self) -> tuple[float, float, float, float]:
        """(from u, to u, from v, to v) of the concrete that is modelled."""
        deep = max([a.hef for a in self.anchors] + [0.0])
        out = []
        for k, edge in enumerate(self.edges):
            half = self.size[k // 2] / 2
            size = edge or half + max(2.0 * deep, FAR * max(self.size), self.total)
            out.append(-size if k % 2 == 0 else size)
        return out[0], out[1], out[2], out[3]

    @property
    def held_sides(self) -> list[int]:
        """Its sides, in the order of ``edges``, where the rest of the structure holds it."""
        if self.held == "back":
            return []
        far = [k for k, e in enumerate(self.edges) if not e]
        if far:
            return far
        u0, u1, v0, v1 = self.extent
        return [0, 1] if u1 - u0 >= v1 - v0 else [2, 3]

    @property
    def by_anchors(self) -> bool:
        return any(a.shear for a in self.anchors)


def _frame(piece: Piece, side: int) -> tuple[np.ndarray, np.ndarray, tuple[float, float]]:
    """(centre of a face of a plate, axes with the third one towards the plate, size)."""
    p = np.array(piece.outline)
    low, high = p.min(axis=0), p.max(axis=0)
    centre = piece.world((low + high) / 2, side * piece.thickness / 2)
    out = -side * piece.normal
    axes = np.array([piece.axes[0], piece.axes[1], out])
    return centre, axes, (float(high[0] - low[0]), float(high[1] - low[1]))


def place(op: Concrete, plate: Piece, far: Piece | None) -> Block:
    if op.fc <= 0 or op.thickness <= 0:
        raise JointError(f"{op.name}: el concreto necesita una resistencia y un espesor")
    if op.held not in ("back", "sides") or op.side not in (-1, 1):
        raise JointError(f"{op.name}: el apoyo es «back» o «sides», y la cara de la placa −1 o 1")
    if min(op.edges) < 0 or op.grout < 0 or op.friction < 0:
        raise JointError(f"{op.name}: las distancias, el mortero y la fricción no son negativos")
    if op.embedded and op.grout:
        raise JointError(f"{op.name}: una placa embebida no lleva mortero")
    if op.held == "sides" and op.edges.count(0.0) == 1:
        raise JointError(f"{op.name}: el concreto quedaría sujeto por un solo lado")
    origin, axes, size = _frame(plate, op.side)
    for k, edge in enumerate(op.edges):
        if edge and edge < size[k // 2] / 2 - 1e-6:
            raise JointError(f"{op.name}: la placa se sale del concreto")
    b = Block(op.name, op.plate, op.far, origin, axes, -op.side, size, op.fc, op.thickness,
              tuple(op.edges), op.held, op.grout, op.friction, op.embedded, op.cracked,
              op.supplementary, op.lightweight, op.area_ratio,
              plate.thickness if op.embedded else 0.0, plate.thickness,
              far.thickness if far is not None else 0.0, op.seismic)
    if op.seismic not in SEISMIC:
        raise JointError(f"{op.name}: diseño sísmico desconocido «{op.seismic}»")
    if op.embedded:
        # the thickness of the concrete counts from its face
        b.thickness -= plate.thickness
        if b.thickness <= 0:
            raise JointError(f"{op.name}: la placa atraviesa el concreto")
        if abs(plate.area) < 0.999 * size[0] * size[1]:
            raise JointError(f"{op.name}: una placa embebida es un rectángulo")
    if far is not None:
        if abs(abs(far.normal @ axes[2]) - 1) > 1e-4:
            raise JointError(f"{op.name}: las dos placas no son paralelas")
        away = -float((far.origin - origin) @ axes[2]) - far.thickness / 2
        if abs(away - b.total) > 1.0:
            raise JointError(f"{op.name}: entre las dos placas hay {away:.0f} mm y el concreto "
                             f"mide {b.total:.0f} mm")
    return b


def _hole(op: Anchors) -> tuple[float, float]:
    """(hole, washer) by default."""
    if op.kind == "stud":
        return 0.0, 0.0
    if op.kind == "through":
        return op.diameter + (1 / 8 if op.diameter >= INCH - 1e-6 else 1 / 16) * INCH, \
            2 * op.diameter
    d = from_internal(op.diameter, Kind.LENGTH, "in")
    try:
        hole, washer, _ = base_plate_hole(d)
    except ValueError:
        return op.diameter + 5 / 16 * INCH, max(2.0, 1.5 * d + 0.125) * INCH
    return hole, washer


def standard_stud(diameter: float, length: float = 100.0) -> HeadedStud | None:
    try:
        return headed_stud(diameter, length)
    except ValueError:
        return None


def add_anchors(op: Anchors, block: Block, plates: list[Piece]) -> None:
    if op.kind not in ANCHOR_KINDS:
        raise JointError(f"{op.name}: tipo de ancla desconocido «{op.kind}»")
    if op.diameter <= 0 or not op.points:
        raise JointError(f"{op.name}: faltan el diámetro o las posiciones de las anclas")
    if any(a.group == op.name for a in block.anchors):
        raise JointError(f"ya hay anclas llamadas «{op.name}»")
    through = op.kind == "through"
    if through and not block.far:
        raise JointError(f"{op.name}: los pernos pasantes necesitan una placa en la otra cara")
    if not through and op.hef <= 0:
        raise JointError(f"{op.name}: falta la profundidad de las anclas")
    if op.kind == "stud":
        Fy, Fu = op.Fy, op.Fu
        if min(Fy, Fu) <= 0:
            raise JointError(f"{op.name}: faltan las resistencias del perno de cabeza")
    else:
        if op.grade not in BOLTS:
            raise JointError(f"{op.name}: material desconocido «{op.grade}»")
        Fu = BOLTS[op.grade].Fu
        Fy = BOLTS[op.grade].Fy or 0.8 * Fu
    hole, washer = _hole(op)
    hole, washer = (0.0, 0.0) if op.kind == "stud" else (op.hole or hole, op.washer or washer)
    head = op.head
    if not head and op.kind == "stud":
        stud = standard_stud(op.diameter)
        if stud is None:
            raise JointError(f"{op.name}: no hay un perno de cabeza estándar de ese diámetro; dé "
                             "el área de apoyo de su cabeza")
        head = stud.bearing_area
    elif not head:
        head = heavy_hex_bearing_area(op.diameter)
    u0, u1, v0, v1 = block.extent
    for number, (u, v) in enumerate(op.points, start=1):
        a = AnchorLine(op.name, number, op.kind, (float(u), float(v)), op.diameter, hole, washer,
                       0.0 if through else op.hef, head, Fy, Fu, op.grade, op.shear)
        if not through and -block.head_level(a) >= block.total - 1.0:
            raise JointError(f"{op.name}: las anclas son más largas que el espesor del concreto")
        if not (u0 < u < u1 and v0 < v < v1):
            raise JointError(f"{op.name}: el ancla {number} cae fuera del concreto")
        if any(math.dist(a.at, b.at) < a.diameter + b.diameter for b in block.anchors):
            raise JointError(f"{op.name}: el ancla {number} coincide con otra")
        for plate in plates if through else plates[:1]:
            q = plate.local(block.world(u, v))[:2]
            if not plate.covers(q) or min(
                    np.hypot(*(_foot(plate, i, q) - q)) for i in plate.sides) < \
                    max(hole, a.diameter) / 2 + 1.0:
                raise JointError(f"{op.name}: el ancla {number} cae fuera de «{plate.name}» o "
                                 "llega a su borde")
            if hole:
                if any(math.hypot(q[0] - x, q[1] - y) < (hole + d) / 2 + 1.0
                       for x, y, d in plate.holes):
                    raise JointError(f"{op.name}: el agujero {number} se cruza con otro de "
                                     f"«{plate.name}»")
                plate.holes.append((float(q[0]), float(q[1]), hole))
        block.anchors.append(a)


def _foot(plate: Piece, i: int, q: np.ndarray) -> np.ndarray:
    a, b = (np.array(p) for p in plate.edge(i))
    d = b - a
    return a + min(max(float((q - a) @ d / (d @ d)), 0.0), 1.0) * d


def add_lug(op: Lug, block: Block, plate: Piece) -> None:
    if block.lug is not None:
        raise JointError(f"{op.name}: «{block.name}» ya tiene una llave de cortante")
    if min(op.width, op.embedment, op.thickness) <= 0:
        raise JointError(f"{op.name}: la llave necesita ancho, profundidad y espesor")
    if op.grade not in STEELS or op.electrode not in ELECTRODES:
        raise JointError(f"{op.name}: material desconocido «{op.grade}» o «{op.electrode}»")
    if op.direction not in ("u", "v", "both"):
        raise JointError(f"{op.name}: la dirección de la llave es «u», «v» o «both»")
    if op.embedment + block.grout >= block.total or block.embedded:
        raise JointError(f"{op.name}: la llave no cabe en el concreto")
    if not plate.covers(plate.local(block.world(*op.at))[:2]):
        raise JointError(f"{op.name}: la llave cae fuera de la placa")
    block.lug = LugLine(op.name, op.width, op.embedment, op.thickness, op.direction, op.at,
                        op.weld, op.grade, op.electrode)
