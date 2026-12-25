# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""From the description of a free joint to its pieces: flat plates placed in space, with their
holes, and what joins them. A W shape is three pieces: ``<member>.web``, ``<member>.top`` and
``<member>.bottom`` (its flanges at the positive and the negative side of its z axis)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from functools import cache

import numpy as np
from openconex.core.materials import BOLTS, ELECTRODES, STEELS
from openconex.core.shapes import aisc_shapes

from openfemconex.free_joint.model import (
    Bolts,
    Cope,
    Cut,
    EndPlate,
    FreeJoint,
    JointError,
    Member,
    Plate,
    Weld,
)

__all__ = ["BoltLine", "Edge", "Joint3D", "Partial", "Piece", "Resolved", "partial", "resolve",
           "shape_of"]

TOUCH = 1.0
"""Two pieces closer than this touch each other [mm]."""
SHORT = 5.0
"""An edge that touches another piece along less than this is not welded to it [mm]."""
INCH = 25.4


@dataclass
class Piece:
    """A flat plate of constant thickness."""

    name: str
    origin: np.ndarray
    """Point of the middle plane."""
    axes: np.ndarray
    """Rows: the two directions of the outline and the normal (their cross product)."""
    outline: list[tuple[float, float]]
    """Counterclockwise corners in the first two axes."""
    thickness: float
    grade: str
    member: str = ""
    """Member it belongs to; empty for a plate."""
    holes: list[tuple[float, float, float]] = field(default_factory=list)
    """(first coordinate, second coordinate, diameter)."""

    def world(self, p, w: float = 0.0) -> np.ndarray:
        return self.origin + p[0] * self.axes[0] + p[1] * self.axes[1] + w * self.axes[2]

    def local(self, p) -> np.ndarray:
        return self.axes @ (np.asarray(p, dtype=float) - self.origin)

    @property
    def normal(self) -> np.ndarray:
        return self.axes[2]

    @property
    def area(self) -> float:
        x, y = np.array(self.outline).T
        return 0.5 * float(x @ np.roll(y, -1) - y @ np.roll(x, -1))

    def edge(self, i: int) -> tuple[tuple[float, float], tuple[float, float]]:
        return self.outline[i], self.outline[(i + 1) % len(self.outline)]

    def holds(self, p, tolerance: float = TOUCH) -> bool:
        """Whether the projection of ``p`` falls on the plate (holes apart)."""
        return inside(self.outline, self.local(p)[:2], tolerance)


@dataclass
class Edge:
    """A welded edge of ``piece`` against the face of ``to``."""

    group: str
    piece: str
    to: str
    index: int
    start: np.ndarray
    end: np.ndarray
    """Ends of the weld on the middle plane of the piece: only the part of the edge in front of
    ``to``."""
    faces: tuple[int, ...]
    """Faces of the piece with a fillet, by the sign of its normal; empty: complete
    penetration (or the rolled junction of a shape)."""
    size: float = 0.0
    FEXX: float = 0.0
    lap: bool = False
    """The piece lies flat on the other one."""


@dataclass
class BoltLine:
    """A bolt through its pieces."""

    group: str
    number: int
    pieces: tuple[str, ...]
    point: np.ndarray
    """On the middle plane of the first piece."""
    axis: np.ndarray
    """From the first piece to the last one."""
    diameter: float
    hole: float
    grade: str
    threads: str
    planes: list[np.ndarray] = field(default_factory=list)
    """Points of the bolt at the faying surfaces."""

    @property
    def area(self) -> float:
        return math.pi * self.diameter ** 2 / 4

    @property
    def Fnv(self) -> float:
        b = BOLTS[self.grade]
        return b.Fnv_X if self.threads == "X" else b.Fnv_N

    @property
    def Fnt(self) -> float:
        return BOLTS[self.grade].Fnt


@dataclass
class Joint3D:
    """End of a member at the limit of the model."""

    member: str
    sign: int
    """1: the far end; -1: that of a continuous member at the other side of the node."""
    point: np.ndarray


@dataclass
class Resolved:
    joint: FreeJoint
    pieces: dict[str, Piece]
    edges: list[Edge]
    bolts: list[BoltLine]
    ends: list[Joint3D]

    def loose(self) -> list[str]:
        """Pieces that nothing joins to the member that holds the joint."""
        held = {p.name for p in self.pieces.values()
                if p.member and self.joint.member(p.member).supported}
        links = [{e.piece, e.to} for e in self.edges] + [set(b.pieces) for b in self.bolts]
        grown = True
        while grown:
            grown = False
            for link in links:
                if link & held and not link <= held:
                    held |= link
                    grown = True
        return [name for name in self.pieces if name not in held]


# ------------------------------------------------------------------------- plane geometry
def inside(outline, p, tolerance: float = 0.0) -> bool:
    """Whether a point is in a polygon, or closer than ``tolerance`` to its edges."""
    q = np.asarray(outline, dtype=float)
    r = np.roll(q, -1, axis=0)
    d = r - q
    t = np.clip(((p - q) * d).sum(axis=1) / np.maximum((d * d).sum(axis=1), 1e-12), 0, 1)
    if np.hypot(*(q + t[:, None] * d - p).T).min() <= tolerance:
        return True
    crosses = (q[:, 1] > p[1]) != (r[:, 1] > p[1])
    with np.errstate(divide="ignore", invalid="ignore"):
        x = q[:, 0] + (p[1] - q[:, 1]) * d[:, 0] / d[:, 1]
    return bool(np.count_nonzero(crosses & (p[0] < x)) % 2)


def overlap(piece: Piece, a: np.ndarray, b: np.ndarray) -> list[tuple[float, float]]:
    """The stretches of the line from ``a`` to ``b`` in front of a plate, as fractions of it;
    those shorter than ``SHORT`` are left out, such as a corner that touches."""
    p, q = piece.local(a)[:2], piece.local(b)[:2]
    d, long = q - p, float(np.linalg.norm(b - a))
    marks = {0.0, 1.0}
    for i in range(len(piece.outline)):
        c, e = (np.array(x) for x in piece.edge(i))
        side = e - c
        cross = d[0] * side[1] - d[1] * side[0]
        if abs(cross) < 1e-9 * long * np.linalg.norm(side):
            continue
        s = ((c - p)[0] * side[1] - (c - p)[1] * side[0]) / cross
        if TOUCH / long < s < 1 - TOUCH / long:
            marks.add(float(s))
    ordered = sorted(marks)
    out: list[tuple[float, float]] = []
    for s, t in zip(ordered, ordered[1:], strict=False):
        if not inside(piece.outline, p + (s + t) / 2 * d, TOUCH):
            continue
        if out and out[-1][1] == s:
            s = out.pop()[0]
        out.append((s, t))
    return [(s, t) for s, t in out if (t - s) * long > SHORT]


def clip(piece: Piece, point: np.ndarray, normal: np.ndarray) -> Piece:
    """What remains of a piece at the side of a plane its normal points to. The cut is square
    to the plate, through the line where the plane meets its middle plane."""
    g = piece.axes[:2] @ normal
    c = float((piece.origin - point) @ normal)
    if np.hypot(*g) < 1e-9:
        return piece
    out: list[tuple[float, float]] = []
    corners = [np.array(p, dtype=float) for p in piece.outline]
    for i, a in enumerate(corners):
        b = corners[(i + 1) % len(corners)]
        fa, fb = c + a @ g, c + b @ g
        if fa >= -1e-9:
            out.append((float(a[0]), float(a[1])))
        if (fa > 1e-9 and fb < -1e-9) or (fa < -1e-9 and fb > 1e-9):
            q = a + fa / (fa - fb) * (b - a)
            out.append((float(q[0]), float(q[1])))
    return replace(piece, outline=out)


def _notched(web: Piece, axes: np.ndarray, side: int, length: float, depth: float,
             member: str) -> tuple[np.ndarray, list[tuple[float, float]]]:
    """(corner, outline without it) of a web next to its near end at one of its flanges."""
    x, z = web.axes[:2] @ axes[0], side * (web.axes[:2] @ axes[2])
    points = np.array(web.outline)
    top = float((points @ z).max())
    near = [i for i, p in enumerate(points) if p @ z > top - 1e-6]
    i = min(near, key=lambda k: float(points[k] @ x))
    corner, before, after = points[i], points[i - 1], points[(i + 1) % len(points)]
    back = after if before @ z > top - 1e-6 else before  # the end of the member goes this way
    along = after if back is before else before
    down = float((corner - back) @ z)
    if len(near) < 2 or length >= (along - corner) @ x - 1.0 or depth >= down - 1.0:
        raise JointError(f"{member}: el recorte no cabe en el alma")
    first = corner + length * x
    notch = [corner + depth / down * (back - corner), first - depth * z, first]
    if back is after:
        notch.reverse()
    outline = [*points[:i], *notch, *points[i + 1:]]
    return corner, [(float(a), float(b)) for a, b in outline]


def _unit(v) -> np.ndarray:
    v = np.asarray(v, dtype=float)
    n = np.linalg.norm(v)
    if n < 1e-12:
        raise JointError("una dirección no puede ser nula")
    return v / n


def _basis(u, v) -> np.ndarray:
    a = _unit(u)
    b = np.asarray(v, dtype=float)
    b = _unit(b - (b @ a) * a)
    return np.array([a, b, np.cross(a, b)])


# ------------------------------------------------------------------------- the pieces
@cache
def shape_of(section: str):
    try:
        return aisc_shapes().get(section).to_ishape()
    except Exception as error:
        raise JointError(f"no se encontró el perfil W «{section}»") from error


def lengths(m: Member) -> tuple[float, float]:
    """(start, end) of the member along its axis from the node."""
    s = shape_of(m.section)
    far = m.length or 3.0 * max(s.d, s.bf)
    return (-(m.back_length or far) if m.continuous else 0.0), far


def _member_pieces(m: Member) -> list[Piece]:
    s = shape_of(m.section)
    axes = m.axes()
    x, y, z = axes
    o = m.offset[0] * y + m.offset[1] * z
    a, b = lengths(m)
    h = s.d / 2 - s.tf
    box = [(a, -h), (b, -h), (b, h), (a, h)]
    out = [Piece(f"{m.name}.web", o, np.array([x, z, np.cross(x, z)]), box, s.tw, m.grade, m.name)]
    for name, sign in (("top", 1.0), ("bottom", -1.0)):
        flange = [(a, -s.bf / 2), (b, -s.bf / 2), (b, s.bf / 2), (a, s.bf / 2)]
        out.append(Piece(f"{m.name}.{name}", o + sign * (s.d - s.tf) / 2 * z,
                         np.array([x, y, np.cross(x, y)]), flange, s.tf, m.grade, m.name))
    return out


class _Resolver:
    def __init__(self, joint: FreeJoint) -> None:
        self.joint = joint
        self.pieces: dict[str, Piece] = {}
        self.edges: list[Edge] = []
        self.bolts: list[BoltLine] = []
        names = [m.name for m in joint.members]
        if len(set(names)) != len(names):
            raise JointError("hay barras con el mismo nombre")
        if not any(m.supported for m in joint.members):
            raise JointError("ninguna barra sostiene el nudo")
        for m in joint.members:
            for p in _member_pieces(m):
                self.pieces[p.name] = p

    def piece(self, name: str) -> Piece:
        if name not in self.pieces:
            raise JointError(f"no hay ninguna pieza llamada «{name}»")
        return self.pieces[name]

    def add(self, p: Piece) -> None:
        if p.name in self.pieces:
            raise JointError(f"ya hay una pieza llamada «{p.name}»")
        if p.grade not in STEELS:
            raise JointError(f"{p.name}: acero desconocido «{p.grade}»")
        if p.thickness <= 0:
            raise JointError(f"{p.name}: el espesor debe ser positivo")
        if len(p.outline) < 3 or abs(p.area) < 1.0:
            raise JointError(f"{p.name}: el contorno no encierra ningún área")
        if p.area < 0:
            p.outline = p.outline[::-1]
        self.pieces[p.name] = p

    def frame(self, op: Plate | Bolts) -> tuple[np.ndarray, np.ndarray]:
        """(origin, rows of the basis) of an operation in the axes of the joint."""
        origin, basis = np.asarray(op.origin, dtype=float), _basis(op.u, op.v)
        if op.member:
            m = self.joint.member(op.member)
            axes = m.axes()
            origin = m.offset[0] * axes[1] + m.offset[1] * axes[2] + origin @ axes
            basis = basis @ axes
        return origin, basis

    def face(self, target: Piece, side: np.ndarray, gap: float = 0.0
             ) -> tuple[np.ndarray, np.ndarray]:
        """(point, outward normal) of the face of a piece that looks at ``side``."""
        sign = 1.0 if (side - target.origin) @ target.normal >= 0 else -1.0
        n = sign * target.normal
        return target.origin + (target.thickness / 2 + gap) * n, n

    # ------------------------------------------------------------- operations
    def cut_member(self, name: str, point: np.ndarray, normal: np.ndarray) -> None:
        for key, p in self.pieces.items():
            if p.member == name:
                new = clip(p, point, normal)
                if len(new.outline) < 3:
                    raise JointError(f"el corte elimina por completo la pieza «{key}»")
                self.pieces[key] = new

    def Cut(self, op: Cut) -> None:
        m = self.joint.member(op.member)
        if op.to:
            far = lengths(m)[1] * m.axes()[0]
            point, normal = self.face(self.piece(op.to), far, op.gap)
        else:
            point, normal = np.asarray(op.point, dtype=float), _unit(op.normal)
        self.cut_member(m.name, point, normal)

    def Cope(self, op: Cope) -> None:
        m = self.joint.member(op.member)
        shape = shape_of(m.section)
        depth = op.depth - (shape.tf if op.flange else 0.0)
        if op.length <= 0 or depth <= 0:
            raise JointError(f"{op.member}: el recorte necesita un largo y una profundidad que "
                             "lleguen al alma")
        if m.continuous:
            raise JointError(f"{op.member}: una barra continua no tiene extremo en el nudo")
        x = m.axes()[0]
        for side in (op.side,) if op.side else (1, -1):
            web = self.piece(f"{m.name}.web")
            corner, outline = _notched(web, m.axes(), side, op.length, depth, op.member)
            self.pieces[web.name] = replace(web, outline=outline)
            if op.flange:
                key = f"{m.name}.{'top' if side > 0 else 'bottom'}"
                self.pieces[key] = clip(self.piece(key), web.world(corner) + op.length * x, x)

    def Plate(self, op: Plate) -> None:
        origin, basis = self.frame(op)
        p = Piece(op.name, origin, basis, list(op.outline), op.thickness, op.grade)
        remains = p.world(np.mean(p.outline, axis=0))
        if op.member:
            m = self.joint.member(op.member)
            remains = lengths(m)[1] * m.axes()[0]
        for name in op.cut_to:
            p = clip(p, *self.face(self.piece(name), remains))
        self.add(p)

    def EndPlate(self, op: EndPlate) -> None:
        m = self.joint.member(op.member)
        x, y, z = m.axes()
        far = lengths(m)[1] * x
        point, n = self.face(self.piece(op.to), far)
        axis = m.offset[0] * y + m.offset[1] * z
        if abs(x @ n) < 0.1:
            raise JointError(f"{op.name}: la barra es paralela a la cara de «{op.to}»")
        middle = point + op.thickness / 2 * n
        origin = axis + ((middle - axis) @ n) / (x @ n) * x
        v = _unit(z - (z @ n) * n)
        u = np.cross(v, n)
        half = op.width / 2
        self.cut_member(m.name, point + op.thickness * n, n)
        self.add(Piece(op.name, origin, np.array([u, v, n]),
                       [(-half, op.bottom), (half, op.bottom), (half, op.top), (-half, op.top)],
                       op.thickness, op.grade))

    def Bolts(self, op: Bolts) -> None:
        if op.grade not in BOLTS:
            raise JointError(f"{op.name}: perno desconocido «{op.grade}»")
        if len(op.pieces) < 2:
            raise JointError(f"{op.name}: un perno une dos piezas o más")
        stack = [self.piece(n) for n in op.pieces]
        origin, basis = self.frame(op)
        axis = stack[0].normal
        if (stack[-1].origin - stack[0].origin) @ axis < 0:
            axis = -axis
        stack.sort(key=lambda p: float(p.origin @ axis))
        names = tuple(p.name for p in stack)
        place = [float((p.origin - stack[0].origin) @ axis) for p in stack]
        for a, b, za, zb in zip(stack, stack[1:], place, place[1:], strict=False):
            if abs(abs(a.normal @ b.normal) - 1) > 1e-4:
                raise JointError(f"{op.name}: «{a.name}» y «{b.name}» no son paralelas")
            if abs(zb - za - (a.thickness + b.thickness) / 2) > TOUCH:
                raise JointError(f"{op.name}: «{a.name}» y «{b.name}» no están en contacto")
        hole = op.hole or standard_hole(op.diameter)
        for number, (u, v) in enumerate(op.points, start=1):
            q = origin + u * basis[0] + v * basis[1]
            direction = basis[2] if abs(basis[2] @ axis) > 1e-6 else axis
            # the point goes along the axis given by u × v up to the first piece
            q = q + ((stack[0].origin - q) @ axis) / (direction @ axis) * direction
            planes = []
            for p, z in zip(stack, place, strict=True):
                s, t, _ = p.local(q)
                if not inside(p.outline, (s, t)):
                    raise JointError(f"{op.name}: el perno {number} cae fuera de «{p.name}»")
                p.holes.append((float(s), float(t), hole))
                planes.append(q + (z + p.thickness / 2) * axis)
            self.bolts.append(BoltLine(op.name, number, names, q, axis, op.diameter, hole,
                                       op.grade, op.threads, planes[:-1]))

    def Weld(self, op: Weld) -> None:
        p, to = self.piece(op.piece), self.piece(op.to)
        if op.electrode not in ELECTRODES:
            raise JointError(f"{op.name}: electrodo desconocido «{op.electrode}»")
        lap = abs(p.normal @ to.normal) > 1 - 1e-4
        found = []
        for i in op.edges or range(len(p.outline)):
            a, b = (p.world(q) for q in p.edge(i))
            if np.linalg.norm(b - a) < TOUCH:
                continue
            reach = to.thickness / 2 + (p.thickness / 2 if lap else 0.0)
            away = [abs(abs(float((q - to.origin) @ to.normal)) - reach) for q in (a, b)]
            if max(away) < TOUCH:
                found += [(i, a + s * (b - a), a + t * (b - a)) for s, t in overlap(to, a, b)]
        if not found:
            raise JointError(f"{op.name}: ningún borde de «{op.piece}» toca a «{op.to}»")
        faces: tuple[int, ...] = ()
        if op.size > 0:
            if lap:
                faces = (1 if (to.origin - p.origin) @ p.normal > 0 else -1,)
            else:
                faces = (1, -1) if op.sides == 2 else (1 if op.sides > 0 else -1,)
        self.edges += [Edge(op.name, p.name, to.name, i, a, b, faces, op.size,
                            ELECTRODES[op.electrode].FEXX, lap) for i, a, b in found]


def standard_hole(d: float) -> float:
    """Diameter of a standard hole (AISC 360-22 Table J3.3)."""
    return d + (1 / 8 if d >= INCH - 1e-6 else 1 / 16) * INCH


@dataclass
class Partial:
    """What the operations before the first one that fails leave, to draw a joint that is not
    finished."""

    pieces: dict[str, Piece] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    bolts: list[BoltLine] = field(default_factory=list)
    failed: int | None = None
    """Position of the operation that cannot be done."""
    error: str = ""


def partial(joint: FreeJoint) -> Partial:
    """The pieces of a joint as far as its operations can be done."""
    try:
        r = _Resolver(joint)
    except JointError as error:
        return Partial(error=str(error))
    failed, message = None, ""
    for k, op in enumerate(joint.operations):
        try:
            getattr(r, type(op).__name__)(op)
        except JointError as error:
            failed, message = k, str(error)
            break
    return Partial(r.pieces, r.edges, r.bolts, failed, message)


def resolve(joint: FreeJoint) -> Resolved:
    """Apply the operations in order; :class:`JointError` when one of them cannot be done."""
    r = _Resolver(joint)
    for op in joint.operations:
        getattr(r, type(op).__name__)(op)
    for m in joint.members:  # the web and the flanges of a shape are one body
        for flange in ("top", "bottom"):
            web, to = r.pieces[f"{m.name}.web"], r.pieces[f"{m.name}.{flange}"]
            for i in range(len(web.outline)):
                a, b = (web.world(q) for q in web.edge(i))
                reach = to.thickness / 2
                if all(abs(abs((q - to.origin) @ to.normal) - reach) < 1e-6 for q in (a, b)):
                    r.edges.append(Edge(f"{m.name}.rolled", web.name, to.name, i, a, b, ()))
    ends = []
    for m in joint.members:
        x, y, z = m.axes()
        o = m.offset[0] * y + m.offset[1] * z
        a, b = lengths(m)
        ends.append(Joint3D(m.name, 1, o + b * x))
        if m.continuous:
            ends.append(Joint3D(m.name, -1, o + a * x))
    out = Resolved(joint, r.pieces, r.edges, r.bolts, ends)
    loose = out.loose()
    if loose:
        raise JointError("piezas sin unir al resto del nudo: " + ", ".join(loose))
    return out
