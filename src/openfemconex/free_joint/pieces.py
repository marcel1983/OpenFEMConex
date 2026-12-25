# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""From the description of a free joint to its pieces: flat plates placed in space, with their
holes, and what joins them. A shape is one piece for each of its walls: ``<member>.web``,
``<member>.top`` and ``<member>.bottom`` in a W (its flanges at the positive and the negative side
of its z axis); see :mod:`openfemconex.free_joint.shapes` for the others."""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from itertools import combinations

import numpy as np
from openconex.core.materials import BOLTS, ELECTRODES, STEELS

from openfemconex.free_joint.model import (
    Bolts,
    Cope,
    Cut,
    EndPlate,
    FreeJoint,
    JointError,
    Member,
    Plate,
    Shape,
    Slot,
    Weld,
)
from openfemconex.free_joint.shapes import Profile, profile_of

__all__ = ["BoltLine", "Edge", "Joint3D", "Partial", "Piece", "Resolved", "centroid", "partial",
           "resolve", "shape_of"]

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
    body: str = ""
    """Member or fitting whose wall it is; empty for a plate."""
    outside: int = 0
    """In the wall of a tube, the sign of its normal that points out of it."""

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

    def inward(self, i: int) -> np.ndarray:
        """Direction from an edge to the inside of the piece, square to it."""
        a, b = (np.array(q) for q in self.edge(i))
        d = (b - a) / np.linalg.norm(b - a)
        return d[0] * self.axes[1] - d[1] * self.axes[0]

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
    bearing: bool = False
    """Besides its fillets, the edge presses on ``to``."""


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

    def touching(self) -> list[tuple[str, str]]:
        """Pairs of pieces with a face against the other's, that press each other: those of the
        bolts and any other two of different shapes."""
        out = dict.fromkeys(pair for b in self.bolts
                            for pair in zip(b.pieces, b.pieces[1:], strict=False))
        for p, q in combinations(self.pieces.values(), 2):
            if (p.body and p.body == q.body) or (p.name, q.name) in out \
                    or (q.name, p.name) in out or abs(p.normal @ q.normal) < 1 - 1e-4:
                continue
            apart = abs(float((q.origin - p.origin) @ p.normal))
            if abs(apart - (p.thickness + q.thickness) / 2) < TOUCH and _facing(p, q):
                out[p.name, q.name] = None
        return list(out)

    def bearing(self) -> list[tuple[str, str, int]]:
        """(piece, other one, edge) where an edge without weld, or finished to bear, stands on
        the face of another piece."""
        welded = {(e.piece, e.to, e.index) for e in self.edges if not e.bearing}
        out = []
        for p in self.pieces.values():
            for q in self.pieces.values():
                if p.name == q.name or (p.body and p.body == q.body) \
                        or abs(p.normal @ q.normal) > 0.9:
                    continue
                for i in range(len(p.outline)):
                    a, b = (p.world(c) for c in p.edge(i))
                    away = [float((c - q.origin) @ q.normal) for c in (a, b)]
                    if (p.name, q.name, i) not in welded and away[0] * away[1] > 0 \
                            and max(abs(abs(h) - q.thickness / 2) for h in away) < TOUCH \
                            and np.linalg.norm(b - a) > SHORT and overlap(q, a, b):
                        out.append((p.name, q.name, i))
        return out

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
    if _to_edge(outline, p) <= tolerance:
        return True
    q = np.asarray(outline, dtype=float)
    r = np.roll(q, -1, axis=0)
    d = r - q
    crosses = (q[:, 1] > p[1]) != (r[:, 1] > p[1])
    with np.errstate(divide="ignore", invalid="ignore"):
        x = q[:, 0] + (p[1] - q[:, 1]) * d[:, 0] / d[:, 1]
    return bool(np.count_nonzero(crosses & (p[0] < x)) % 2)


def _to_edge(outline, p) -> float:
    """Distance from a point to the border of a polygon."""
    q = np.asarray(outline, dtype=float)
    d = np.roll(q, -1, axis=0) - q
    t = np.clip(((p - q) * d).sum(axis=1) / np.maximum((d * d).sum(axis=1), 1e-12), 0, 1)
    return float(np.hypot(*(q + t[:, None] * d - p).T).min())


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


def _facing(p: Piece, q: Piece) -> bool:
    """Whether two parallel pieces are one in front of the other in some area."""
    a = np.array(p.outline)
    b = np.array([p.local(q.world(c))[:2] for c in q.outline])
    if (np.minimum(a.max(axis=0), b.max(axis=0)) - np.maximum(a.min(axis=0), b.min(axis=0))
            < SHORT).any():
        return False
    low, high = (np.maximum(a.min(axis=0), b.min(axis=0)),
                 np.minimum(a.max(axis=0), b.max(axis=0)))
    grid = [low + (high - low) * np.array([(i + 0.5) / 12, (j + 0.5) / 12])
            for i in range(12) for j in range(12)]
    return any(inside(a, c) and inside(b, c) for c in grid)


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


def _slotted(wall: Piece, plate: Piece, x: np.ndarray, length: float
             ) -> list[tuple[float, float]] | None:
    """Outline of a wall with a slot from its near end where a plate square to it goes; None when
    the plate does not cross that end."""
    along, across = wall.axes[:2] @ x, wall.axes[:2] @ plate.normal
    middle = float((plate.origin - wall.origin) @ plate.normal)
    points = np.array(wall.outline)
    best = None
    for i, a in enumerate(points):
        b = points[(i + 1) % len(points)]
        s, t = a @ across - middle, b @ across - middle
        half = plate.thickness / 2
        if min(s, t) < -half - SHORT and max(s, t) > half + SHORT:
            where = float((a + (b - a) * s / (s - t)) @ along)
            if best is None or where < best[0]:
                best = (where, i, a, b, s, t)
    if best is None:
        return None
    where, i, a, b, s, t = best
    if where + length >= float((points @ along).max()) - SHORT:
        raise JointError(f"«{wall.name}»: la ranura es más larga que la barra")
    first = math.copysign(half, s)
    mouth = [a + (b - a) * (s - h) / (s - t) for h in (first, -first)]
    deep = [q + (where + length - q @ along) * along for q in mouth]
    new = [*points[:i + 1], mouth[0], deep[0], deep[1], mouth[1], *points[i + 1:]]
    return [(float(p), float(q)) for p, q in new]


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
def shape_of(m: Member | Shape) -> Profile:
    """The section of a member or of a fitting."""
    return profile_of(m.section, m.gap)


def lengths(m: Member) -> tuple[float, float]:
    """(start, end) of the member along its axis from the node."""
    s = shape_of(m)
    far = m.length or 3.0 * max(s.depth, s.width)
    return (-(m.back_length or far) if m.continuous else 0.0), far


def centroid(m: Member) -> tuple[float, float]:
    """Of its section, from the node along its y and z axes: there its forces act."""
    if m.reference != "back":
        return m.offset
    back = shape_of(m).back
    return m.offset[0] - back[0], m.offset[1] - back[1]


def _walls(name: str, s: Profile, axes: np.ndarray, middle: np.ndarray, a: float, b: float,
           grade: str, member: str = "") -> list[Piece]:
    """The walls of a shape from ``a`` to ``b`` along its axis; ``middle``: its centroid."""
    x, y, z = axes
    out = []
    for w in s.walls:
        way, half = y if w.way == "y" else z, w.width / 2
        box = [(a, -half), (b, -half), (b, half), (a, half)]
        out.append(Piece(f"{name}.{w.part}", middle + w.y * y + w.z * z,
                         np.array([x, way, np.cross(x, way)]), box, w.thickness, grade, member,
                         body=name, outside=w.outward if w.way == "y" else -w.outward))
    return out


class _Resolver:
    def __init__(self, joint: FreeJoint) -> None:
        self.joint = joint
        self.pieces: dict[str, Piece] = {}
        self.shapes: dict[str, Profile] = {}
        """Of the members and the fittings."""
        self.edges: list[Edge] = []
        self.bolts: list[BoltLine] = []
        names = [m.name for m in joint.members]
        if len(set(names)) != len(names):
            raise JointError("hay barras con el mismo nombre")
        if not any(m.supported for m in joint.members):
            raise JointError("ninguna barra sostiene el nudo")
        for m in joint.members:
            axes, at = m.axes(), centroid(m)
            s = shape_of(m)
            self.shapes[m.name] = s
            for p in _walls(m.name, s, axes, at[0] * axes[1] + at[1] * axes[2], *lengths(m),
                            m.grade, m.name):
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

    def group(self, name: str) -> list[Piece]:
        """A piece, or all the walls of a member or a fitting."""
        if name in self.shapes:
            return [p for p in self.pieces.values() if p.body == name]
        return [self.piece(name)]

    def rolled(self, body: str) -> list[tuple[str, str, int]]:
        """(wall, the other one, edge) of the junctions of a shape."""
        out = []
        for a, b in self.shapes[body].junctions:
            wall, to = self.pieces[f"{body}.{a}"], self.pieces[f"{body}.{b}"]
            for i in range(len(wall.outline)):
                ends = [wall.world(q) for q in wall.edge(i)]
                if all(abs(abs((q - to.origin) @ to.normal) - to.thickness / 2) < 1e-6
                       for q in ends):
                    out.append((wall.name, to.name, i))
        return out

    def frame(self, op: Plate | Bolts | Shape) -> tuple[np.ndarray, np.ndarray]:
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
        shape = self.shapes[m.name]
        if shape.kind not in ("W", "C"):
            raise JointError(f"{op.member}: el recorte es para perfiles con alma y dos alas")
        depth = op.depth - (shape.wall("top").thickness if op.flange else 0.0)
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

    def Slot(self, op: Slot) -> None:
        m, plate = self.joint.member(op.member), self.piece(op.to)
        if self.shapes[m.name].kind != "HSS":
            raise JointError(f"{op.member}: la ranura es para tubos")
        if m.continuous:
            raise JointError(f"{op.member}: una barra continua no tiene extremo en el nudo")
        if op.length <= 0:
            raise JointError(f"{op.member}: la ranura necesita un largo")
        x = m.axes()[0]
        if abs(plate.normal @ x) > 1e-4:
            raise JointError(f"{op.member}: la placa «{op.to}» no es paralela a la barra")
        found = False
        for wall in self.group(m.name):
            if abs(wall.normal @ plate.normal) > 1e-4:
                continue
            outline = _slotted(wall, plate, x, op.length)
            if outline is not None:
                self.pieces[wall.name] = replace(wall, outline=outline)
                found = True
        if not found:
            raise JointError(f"{op.member}: la placa «{op.to}» no entra en el extremo del tubo")

    def Shape(self, op: Shape) -> None:
        if op.name in self.shapes or op.name in self.pieces:
            raise JointError(f"ya hay una pieza llamada «{op.name}»")
        if op.length <= 0:
            raise JointError(f"{op.name}: el largo debe ser positivo")
        origin, (u, v, n) = self.frame(op)
        s = shape_of(op)
        walls = _walls(op.name, s, np.array([u, -n, v]), origin + s.back[0] * n - s.back[1] * v,
                       -op.length / 2, op.length / 2, op.grade)
        for p in walls:
            for name in op.cut_to:
                p = clip(p, *self.face(self.piece(name), origin))
                if len(p.outline) < 3:
                    raise JointError(f"el corte elimina por completo la pieza «{p.name}»")
            self.add(p)
        self.shapes[op.name] = s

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
                if _to_edge(p.outline, (s, t)) < hole / 2 + 1.0:
                    raise JointError(f"{op.name}: el agujero {number} llega al borde de "
                                     f"«{p.name}»")
                if any(math.hypot(s - x, t - y) < (hole + d) / 2 + 1.0 for x, y, d in p.holes):
                    raise JointError(f"{op.name}: el agujero {number} se cruza con otro de "
                                     f"«{p.name}»")
                p.holes.append((float(s), float(t), hole))
                planes.append(q + (z + p.thickness / 2) * axis)
            self.bolts.append(BoltLine(op.name, number, names, q, axis, op.diameter, hole,
                                       op.grade, op.threads, planes[:-1]))

    def Weld(self, op: Weld) -> None:
        if op.electrode not in ELECTRODES:
            raise JointError(f"{op.name}: electrodo desconocido «{op.electrode}»")
        ones, others = self.group(op.piece), self.group(op.to)
        found = [e for p in ones for to in others if p.name != to.name
                 for e in self.welded(op, p, to)]
        if not found:
            raise JointError(f"{op.name}: ningún borde de «{op.piece}» toca a «{op.to}»")
        self.edges += found

    def welded(self, op: Weld, p: Piece, to: Piece) -> list[Edge]:
        """The welds of a piece, or of a wall, along its edges that touch ``to``."""
        lap = abs(p.normal @ to.normal) > 1 - 1e-4
        reach = to.thickness / 2 + (p.thickness / 2 if lap else 0.0)
        joined = {i for wall, _, i in self.rolled(p.body) if wall == p.name} if p.body else set()
        out = []
        for i in op.edges or range(len(p.outline)):
            if i in joined:
                continue
            a, b = (p.world(q) for q in p.edge(i))
            if np.linalg.norm(b - a) < TOUCH:
                continue
            # both ends on the same face: the bottom of a slot goes from one to the other
            away = [float((q - to.origin) @ to.normal) for q in (a, b)]
            if away[0] * away[1] <= 0 or max(abs(abs(h) - reach) for h in away) >= TOUCH:
                continue
            faces: tuple[int, ...] = ()
            if op.size > 0:
                if lap:
                    faces = (1 if (to.origin - p.origin) @ p.normal > 0 else -1,)
                else:
                    faces = (1, -1) if op.sides == 2 else (1 if op.sides > 0 else -1,)
                    faces = tuple(f for f in faces if self.reached(p, i, f))
                if not faces:
                    continue
            for s, t in overlap(to, a, b):
                ends = _stretch(a + s * (b - a), a + t * (b - a), op.start, op.length)
                if ends is not None:
                    out.append(Edge(op.name, p.name, to.name, i, *ends, faces, op.size,
                                    ELECTRODES[op.electrode].FEXX, lap,
                                    op.bearing and op.size > 0 and not lap))
        return out

    def reached(self, p: Piece, i: int, face: int) -> bool:
        """Whether an edge can be welded at one face of the wall: not inside a tube, nor where
        another wall of the shape covers it. The web of a W only takes the middle of the inner
        face of its flanges."""
        if p.outside:
            return face == p.outside
        if not p.body:
            return True
        a, b = (np.array(q) for q in p.edge(i))
        others = [q for q in self.group(p.body) if q.name != p.name]

        def free(s: float) -> bool:
            point = p.world(a + s * (b - a), face * (p.thickness / 2 + TOUCH)) + \
                TOUCH * p.inward(i)
            return not any(abs((point - q.origin) @ q.normal) < q.thickness / 2
                           and q.holds(point) for q in others)

        return sum(free(s) for s in (0.1, 0.3, 0.5, 0.7, 0.9)) >= 3


def _stretch(a: np.ndarray, b: np.ndarray, start: float, length: float
             ) -> tuple[np.ndarray, np.ndarray] | None:
    """The part of an edge from ``start`` on, ``length`` long, counted from its end closest to
    the node."""
    long = float(np.linalg.norm(b - a))
    end = min(start + length, long) if length > 0 else long
    if end - start < SHORT:
        return None
    way = (b - a) / long
    if np.linalg.norm(b) < np.linalg.norm(a) - TOUCH:
        return b - end * way, b - start * way
    return a + start * way, a + end * way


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
    for body in r.shapes:  # the walls of a shape are one body
        for wall, to, i in r.rolled(body):
            a, b = (r.pieces[wall].world(q) for q in r.pieces[wall].edge(i))
            r.edges.append(Edge(f"{body}.rolled", wall, to, i, a, b, ()))
    ends = []
    for m in joint.members:
        x, y, z = m.axes()
        o = centroid(m)[0] * y + centroid(m)[1] * z
        a, b = lengths(m)
        ends.append(Joint3D(m.name, 1, o + b * x))
        if m.continuous:
            ends.append(Joint3D(m.name, -1, o + a * x))
    out = Resolved(joint, r.pieces, r.edges, r.bolts, ends)
    loose = out.loose()
    if loose:
        raise JointError("piezas sin unir al resto del nudo: " + ", ".join(loose))
    return out
