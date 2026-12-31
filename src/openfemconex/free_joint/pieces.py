# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""From the description of a free joint to its pieces: flat plates placed in space, with their
holes, and what joins them. A shape is one piece for each of its walls: ``<member>.web``,
``<member>.top`` and ``<member>.bottom`` in a W (its flanges at the positive and the negative side
of its z axis); see :mod:`openfemconex.free_joint.shapes` for the others."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace
from itertools import combinations, pairwise, product

import numpy as np
from openconex.core.materials import BOLTS, ELECTRODES
from openconex.kernel.hss import flare_bevel_throat

from openfemconex.free_joint.concrete import Block, add_anchors, add_lug, place
from openfemconex.free_joint.model import (
    Anchors,
    Bolts,
    Concrete,
    Cope,
    Cross,
    Cut,
    EndPlate,
    FreeJoint,
    JointError,
    Lug,
    Member,
    Plate,
    Reduce,
    Shape,
    Slot,
    Taper,
    Weld,
)
from openfemconex.free_joint.shapes import Profile, profile_of
from openfemconex.free_joint.steels import known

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
    openings: list[list[tuple[float, float]]] = field(default_factory=list)
    """Clockwise corners of the openings where another plate goes through. Their edges come after
    those of the outline."""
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

    @property
    def sides(self) -> range:
        """The numbers of its edges."""
        return range(len(self.outline) + sum(map(len, self.openings)))

    def edge(self, i: int) -> tuple[tuple[float, float], tuple[float, float]]:
        for ring in (self.outline, *self.openings):
            if i < len(ring):
                return ring[i], ring[(i + 1) % len(ring)]
            i -= len(ring)
        raise IndexError(self.name)

    def inward(self, i: int) -> np.ndarray:
        """Direction from an edge to the inside of the piece, square to it."""
        a, b = (np.array(q) for q in self.edge(i))
        d = (b - a) / np.linalg.norm(b - a)
        return d[0] * self.axes[1] - d[1] * self.axes[0]

    def holds(self, p, tolerance: float = TOUCH) -> bool:
        """Whether the projection of ``p`` falls on the plate (holes apart)."""
        return self.covers(self.local(p)[:2], tolerance)

    def covers(self, q, tolerance: float = 0.0) -> bool:
        """Whether a point in its axes is on the plate (holes apart)."""
        return inside(self.outline, q, tolerance) and not any(
            inside(ring, q) and _to_edge(ring, q) > tolerance for ring in self.openings)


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
    groove: bool = False
    """Partial penetration: ``size`` is that of the fillet with the throat of each side."""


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
    gap: int = -1
    """Position of the wall after which the bolt crosses the inside of a tube; -1: it does not."""
    shear: float = 0.0
    tension: float = 0.0
    phi: float = 0.75
    """Strengths of a blind bolt [N] and their resistance factor."""

    @property
    def pairs(self) -> list[tuple[int, np.ndarray]]:
        """(position of the piece before it, point) of each faying surface."""
        return [(i, q) for i, q in enumerate(self.planes) if i != self.gap]

    @property
    def blind(self) -> bool:
        return self.shear > 0

    @property
    def area(self) -> float:
        return math.pi * self.diameter ** 2 / 4

    @property
    def Fnv(self) -> float:
        if self.blind:  # over the factor that the model applies to every bolt
            return self.shear / self.area * self.phi / 0.75
        b = BOLTS[self.grade]
        return b.Fnv_X if self.threads == "X" else b.Fnv_N

    @property
    def Fnt(self) -> float:
        if self.tension > 0:
            return self.tension / self.area * self.phi / 0.75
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
    blocks: list[Block] = field(default_factory=list)

    def touching(self) -> list[tuple[str, str]]:
        """Pairs of pieces with a face against the other's, that press each other: those of the
        bolts and any other two of different shapes."""
        out = dict.fromkeys(pair for b in self.bolts
                            for pair in ((b.pieces[i], b.pieces[i + 1]) for i, _ in b.pairs))
        for p, q in combinations(self.pieces.values(), 2):
            if (p.body and p.body == q.body) or (p.name, q.name) in out \
                    or (q.name, p.name) in out or abs(p.normal @ q.normal) < 1 - 1e-4:
                continue
            apart = abs(float((q.origin - p.origin) @ p.normal))
            if abs(apart - (p.thickness + q.thickness) / 2) < TOUCH and _facing(p, q):
                out[p.name, q.name] = None
        return list(out)

    def fillers(self) -> set[str]:
        """Loose fillers: plates held by nothing but bolts that always join the same two pieces
        through them. No force ends in them, so they take no bearing from their bolts."""
        held = {name for e in self.edges for name in (e.piece, e.to)}
        beside: dict[str, set[tuple[str, ...]]] = {}
        for b in self.bolts:
            for i, name in enumerate(b.pieces):
                beside.setdefault(name, set()).add(b.pieces[max(i - 1, 0):i + 2])
        return {name for name, near in beside.items()
                if len({frozenset(q) for q in near}) == 1 and all(len(q) == 3 for q in near)
                and not self.pieces[name].body and name not in held}

    def bearing(self) -> list[tuple[str, str, int]]:
        """(piece, other one, edge) where an edge without weld, or finished to bear, stands on
        the face of another piece or against its edge. Edge to edge the first one is the
        thinner, which lies whole on the other: a filler covers only part of the end of a web."""
        welded = {(e.piece, e.to, e.index) for e in self.edges if not e.bearing}
        out = []
        for p in self.pieces.values():
            for q in self.pieces.values():
                if p.name == q.name or (p.body and p.body == q.body):
                    continue
                if abs(p.normal @ q.normal) > 0.9:
                    if p.thickness < q.thickness + 1e-6 \
                            and (p.name, q.name) not in [(b, a) for a, b, _ in out]:
                        out += [(p.name, q.name, i) for i in p.sides
                                if (p.name, q.name, i) not in welded and flush(p, i, q)
                                and (q.name, p.name) not in {w[:2] for w in welded}]
                    continue
                for i in p.sides:
                    a, b = (p.world(c) for c in p.edge(i))
                    away = [float((c - q.origin) @ q.normal) for c in (a, b)]
                    if (p.name, q.name, i) not in welded and away[0] * away[1] > 0 \
                            and max(abs(abs(h) - q.thickness / 2) for h in away) < TOUCH \
                            and np.linalg.norm(b - a) > SHORT and overlap(q, a, b):
                        out.append((p.name, q.name, i))
        return out

    def _ends_in(self, p: Piece) -> bool:
        """Whether a wall of a member reaches an end of the model: the stretch of a tube between
        two plates that cut it does not."""
        x = self.joint.member(p.member).axes()[0]
        along = [float(p.world(q) @ x) for q in p.outline]
        return any(min(abs(s - float(e.point @ x)) for s in along) < TOUCH
                   for e in self.ends if e.member == p.member)

    def loose(self) -> list[str]:
        """Pieces that nothing joins to the member that holds the joint."""
        held = {p.name for p in self.pieces.values()
                if p.member and self.joint.member(p.member).supported and self._ends_in(p)}
        held |= {name for b in self.blocks for name in b.plates}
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
    for i in piece.sides:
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
        if not piece.covers(p + (s + t) / 2 * d, TOUCH):
            continue
        if out and out[-1][1] == s:
            s = out.pop()[0]
        out.append((s, t))
    return [(s, t) for s, t in out if (t - s) * long > SHORT]


def is_facet(p: Piece) -> bool:
    """Whether a piece is one of the walls of the polygon of a round tube."""
    return bool(p.outside) and re.search(r"\.face_\d+(_\d+)?$", p.name) is not None


def flush(p: Piece, i: int, q: Piece) -> list[tuple[int, float, float]]:
    """Where an edge of a piece runs along an edge of another one, in a joint edge to edge:
    (edge of the other one, start and end as fractions of the first). A step between their
    faces is allowed when the thicker one covers the other."""
    a, b = (p.world(c) for c in p.edge(i))
    long = float(np.linalg.norm(b - a))
    if long < SHORT:
        return []
    step = abs(p.thickness - q.thickness) / 2 + TOUCH
    out = []
    for j in q.sides:
        c, d = (q.world(e) for e in q.edge(j))
        if (width := float(np.linalg.norm(d - c))) < SHORT:
            continue
        x = (d - c) / width
        off = [e - c - ((e - c) @ x) * x for e in (a, b)]
        if any(abs(v @ q.normal) > step or
               np.linalg.norm(v - (v @ q.normal) * q.normal) > TOUCH for v in off):
            continue
        way = (b - a) / long
        s, t = sorted(float((e - a) @ way) / long for e in (c, d))
        s, t = max(s, 0.0), min(t, 1.0)
        if (t - s) * long > SHORT:
            out.append((j, s, t))
    return out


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
    return any(p.covers(c) and inside(b, c) for c in grid)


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


def _hollowed(piece: Piece, body: list[Piece], x: np.ndarray) -> Piece:
    """What remains of a wall of a member with axis ``x`` when its near end is cut to the profile
    of a round tube, which is inside all the planes of the faces of its walls. The end becomes a
    broken line, with one stretch on each wall of the tube."""
    along, across = piece.axes[:2] @ x, piece.axes[:2] @ np.cross(piece.normal, x)
    points = np.array(piece.outline) @ np.array([along, across]).T
    planes = []  # height of each plane over the wall, as a line of the position across it
    for q in body:
        n = q.outside * q.normal
        rise, side = n @ x, n @ np.cross(piece.normal, x)
        if rise > 1e-6:
            planes.append(((q.origin - piece.origin) @ n / rise + q.thickness / 2 / rise,
                           -side / rise))
    if not planes:
        raise JointError(f"«{piece.name}» no llega al tubo que la corta")
    height, n = np.array(planes), len(points)
    low, high = points[:, 1].min(), points[:, 1].max()
    ends = [min((k for k in range(n) if abs(points[k, 1] - v) < 1e-6), key=lambda k: points[k, 0])
            for v in (low, high)]
    ways = [[(ends[0] + way * k) % n for k in range((way * (ends[1] - ends[0])) % n + 1)]
            for way in (1, -1)]
    near = min(ways, key=lambda w: points[w, 0].mean())
    chain = points[near]
    if (np.diff(chain[:, 1]) <= 1e-9).any():
        raise JointError(f"«{piece.name}»: su extremo ya no es recto; corte la barra con el tubo "
                         "antes de las demás operaciones")
    if (height @ np.array([[1.0, 1.0], [low, high]])).min(axis=0).max() >= points[:, 0].max():
        raise JointError(f"«{piece.name}»: el corte con el tubo se lleva toda la barra")
    lines = [*height, *(((p[0] * q[1] - q[0] * p[1]) / (q[1] - p[1]),
                         (q[0] - p[0]) / (q[1] - p[1])) for p, q in pairwise(chain))]
    turns = {low, high} | {-(p - r) / (q - s) for p, q in lines for r, s in lines
                           if abs(q - s) > 1e-9}

    def end(v: float) -> float:
        return max(float((height[:, 0] + height[:, 1] * v).min()),
                   float(np.interp(v, chain[:, 1], chain[:, 0])))

    new: list[tuple[float, float]] = []
    for v in sorted(v for v in turns if low <= v <= high):
        if new and v - new[-1][1] < (SHORT if v < high else 1e-6):
            continue
        new.append((end(v), float(v)))
    if len(new) > 2 and new[-1][1] - new[-2][1] < SHORT:
        del new[-2]
    k = 1
    while k < len(new) - 1:  # a corner that does not turn is not one
        p, q, r = new[k - 1:k + 2]
        flat = p[0] + (r[0] - p[0]) * (q[1] - p[1]) / (r[1] - p[1])
        if abs(flat - q[0]) < 1e-3:
            del new[k]
        else:
            k += 1
    other = ways[1] if near is ways[0] else ways[0]
    rest = [(float(c[0]), float(c[1])) for c in points[other[1:-1]]]
    turn = np.array([along, across])
    out = np.array([*new, *rest[::-1]]) @ turn
    if near is ways[1]:
        out = out[::-1]
    return replace(piece, outline=[(float(c[0]), float(c[1])) for c in out])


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


def _opening(wall: Piece, plate: Piece) -> list[tuple[float, float]] | None:
    """The opening of a wall for a plate square to it that goes through; None when it does not."""
    way = np.cross(plate.normal, wall.normal)
    corners = [plate.world(q) for q in plate.outline]
    depth = [float((q - wall.origin) @ wall.normal) for q in corners]
    marks = []
    for level in (-wall.thickness / 2, wall.thickness / 2):
        cross = []
        for i, h in enumerate(depth):
            k = (i + 1) % len(depth)
            if (h - level) * (depth[k] - level) < 0:
                s = (level - h) / (depth[k] - h)
                cross.append(float((corners[i] + s * (corners[k] - corners[i])) @ way))
        if len(cross) != 2:
            return None
        marks.append(sorted(cross))
    first, last = min(m[0] for m in marks), max(m[1] for m in marks)
    middle = plate.origin @ plate.normal
    ring = []
    for a, b in ((first, 1), (last, 1), (last, -1), (first, -1)):
        q = a * way + (middle + b * plate.thickness / 2) * plate.normal
        ring.append(wall.local(q)[:2])
        if not inside(wall.outline, ring[-1]) or _to_edge(wall.outline, ring[-1]) < SHORT:
            raise JointError(f"«{wall.name}»: la placa «{plate.name}» sale de esa cara del tubo")
    x, y = np.array(ring).T
    if x @ np.roll(y, -1) - y @ np.roll(x, -1) > 0:
        ring.reverse()
    return [(float(p), float(q)) for p, q in ring]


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
        way, half = w.along[0] * y + w.along[1] * z, w.width / 2
        box = [(a, -half), (b, -half), (b, half), (a, half)]
        out.append(Piece(f"{name}.{w.part}", middle + w.y * y + w.z * z,
                         np.array([x, way, np.cross(x, way)]), box, w.thickness, grade, member,
                         body=name, outside=w.outward if w.way == "y" else -w.outward))
    return out


class _Resolver:
    def __init__(self, joint: FreeJoint) -> None:
        self.joint = joint
        self.pieces: dict[str, Piece] = {}
        self.extra: dict[str, list[tuple[str, str]]] = {}
        """(flange, its next stretch) of the members of variable depth."""
        self.stretches: dict[str, list[str]] = {}
        """Ending of the names of the walls of each stretch of a tube that plates cut."""
        self.shapes: dict[str, Profile] = {}
        """Of the members and the fittings."""
        self.edges: list[Edge] = []
        self.bolts: list[BoltLine] = []
        self.blocks: list[Block] = []
        names = [m.name for m in joint.members]
        if len(set(names)) != len(names):
            raise JointError("hay barras con el mismo nombre")
        if not any(m.supported for m in joint.members) and not any(
                isinstance(o, Concrete) for o in joint.operations):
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
        if not known(p.grade):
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
        for (a, b), part in product(self.shapes[body].junctions,
                                    self.stretches.get(body, [""])):
            wall, to = self.pieces[f"{body}.{a}{part}"], self.pieces[f"{body}.{b}{part}"]
            if self.shapes[body].kind == "O":
                out += [(wall.name, to.name, i) for i in range(len(wall.outline))
                        if flush(wall, i, to)]
                continue
            for i in range(len(wall.outline)):
                ends = [wall.world(q) for q in wall.edge(i)]
                if all(abs(abs((q - to.origin) @ to.normal) - to.thickness / 2) < 1e-6
                       for q in ends):
                    out.append((wall.name, to.name, i))
        for a, b in self.extra.get(body, ()):  # the stretches of a flange that turns
            p, q, web = (self.pieces[f"{body}.{k}"] for k in (b, a, "web"))
            out += [(p.name, q.name, i) for i in range(len(p.outline)) if flush(p, i, q)]
            out += [(web.name, p.name, i) for i in range(len(web.outline))
                    if all(abs(abs((web.world(c) - p.origin) @ p.normal) - p.thickness / 2) < 1e-3
                           for c in web.edge(i))]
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
        if op.to in self.shapes and self.shapes[op.to].kind == "O":
            if op.gap:
                raise JointError(f"{op.member}: el corte con la forma de un tubo no lleva holgura")
            for p in self.group(m.name):
                self.pieces[p.name] = _hollowed(p, self.group(op.to), m.axes()[0])
            return
        if op.to:
            far = lengths(m)[1] * m.axes()[0]
            point, normal = self.face(self.piece(op.to), far, op.gap)
        else:
            point, normal = np.asarray(op.point, dtype=float), _unit(op.normal)
        self.cut_member(m.name, point, normal)
        if op.web:
            name = f"{m.name}.web"
            if op.web < 0 or name not in self.pieces:
                raise JointError(f"{op.member}: el alma más corta que las alas es para perfiles "
                                 "con alma y necesita una medida positiva")
            self.pieces[name] = clip(self.pieces[name], point + op.web * _unit(normal), normal)

    def Cope(self, op: Cope) -> None:
        m = self.joint.member(op.member)
        shape = self.shapes[m.name]
        if shape.kind not in ("W", "I", "C"):
            raise JointError(f"{op.member}: el recorte es para perfiles con alma y dos alas")
        sides = (op.side,) if op.side else (1, -1)
        depths = [op.depth - (shape.wall("top" if k > 0 else "bottom").thickness if op.flange
                              else 0.0) for k in sides]
        if op.length <= 0 or min(depths) <= 0:
            raise JointError(f"{op.member}: el recorte necesita un largo y una profundidad que "
                             "lleguen al alma")
        if m.continuous:
            raise JointError(f"{op.member}: una barra continua no tiene extremo en el nudo")
        x = m.axes()[0]
        for side, depth in zip(sides, depths, strict=True):
            web = self.piece(f"{m.name}.web")
            corner, outline = _notched(web, m.axes(), side, op.length, depth, op.member)
            self.pieces[web.name] = replace(web, outline=outline)
            if op.flange:
                key = f"{m.name}.{'top' if side > 0 else 'bottom'}"
                self.pieces[key] = clip(self.piece(key), web.world(corner) + op.length * x, x)

    def Reduce(self, op: Reduce) -> None:
        m = self.joint.member(op.member)
        shape = self.shapes[m.name]
        if shape.kind not in ("W", "I") or m.continuous:
            raise JointError(f"{op.member}: la sección reducida es para el extremo de una viga W")
        width = min(shape.wall(k).width for k in ("top", "bottom"))
        if min(op.start, op.length, op.depth) <= 0 or 2 * op.depth > 0.6 * width:
            raise JointError(f"{op.member}: la sección reducida necesita a, b y c positivos, y "
                             "que quede al menos el 40 % del ala")
        radius = (4 * op.depth ** 2 + op.length ** 2) / (8 * op.depth)
        half = math.asin(min(op.length / 2 / radius, 1.0))
        arc = [(op.start + op.length / 2 + radius * math.sin(t),
                op.depth - radius * (1 - math.cos(t))) for t in np.linspace(-half, half, 9)]
        for part in ("top", "bottom"):
            p = self.piece(f"{m.name}.{part}")
            x = p.axes[:2] @ m.axes()[0]
            points = np.array(p.outline)
            end = float((points @ x).min())
            out: list[np.ndarray] = []
            for i, a in enumerate(points):
                b = points[(i + 1) % len(points)]
                out.append(a)
                s, t = sorted((float(a @ x) - end, float(b @ x) - end))
                if np.linalg.norm(b - a) < 0.999 * (t - s) + 1e-9 or \
                        abs(np.linalg.norm(b - a) - (t - s)) > 1e-3 or \
                        not (s < arc[0][0] and arc[-1][0] < t):
                    continue
                inward = -np.sign((a - points.mean(axis=0)) @ [-x[1], x[0]]) * \
                    np.array([-x[1], x[0]])
                cut = [a + (end + u - a @ x) * x + d * inward for u, d in arc]
                out += cut if (b - a) @ x > 0 else cut[::-1]
            if len(out) != len(points) + 2 * len(arc):
                raise JointError(f"{op.member}: la sección reducida no cabe en las alas")
            self.pieces[p.name] = replace(p, outline=[(float(q[0]), float(q[1])) for q in out])

    def Taper(self, op: Taper) -> None:
        m = self.joint.member(op.member)
        shape = self.shapes[m.name]
        if shape.kind not in ("W", "I") or op.flange not in ("top", "bottom"):
            raise JointError(f"{op.member}: la altura variable es para el ala de un perfil W o "
                             "armado")
        if op.back and not m.continuous:
            raise JointError(f"{op.member}: solo una barra continua sigue detrás del nudo")
        if not 0 < op.angle <= 45 or op.start < 0:
            raise JointError(f"{op.member}: el ala se inclina entre 0 y 45 grados, hacia la otra")
        far = abs(lengths(m)[0 if op.back else 1])
        length = op.length or far - op.start - shape.depth / 4
        if length < SHORT or op.start + length > far - SHORT:
            raise JointError(f"{op.member}: el tramo inclinado no cabe en la barra")
        flange, web = self.piece(f"{m.name}.{op.flange}"), self.piece(f"{m.name}.web")
        x = m.axes()[0] * (-1 if op.back else 1)
        out = m.axes()[2] * (1 if op.flange == "top" else -1)
        node = m.offset[0] * m.axes()[1] + m.offset[1] * m.axes()[2]
        sine, cosine = math.sin(math.radians(op.angle)), math.cos(math.radians(op.angle))
        t, height = flange.thickness, float((flange.origin - node) @ out)
        low = height - length * sine / cosine  # of the flange, past the slope
        other = shape.wall("bottom" if op.flange == "top" else "top")
        if low + abs(other.z) + other.thickness / 2 < 0.25 * shape.depth:
            raise JointError(f"{op.member}: el ala inclinada deja menos de un cuarto de la altura")
        across = flange.axes[:2] @ np.cross(out, x)
        v = np.array(flange.outline) @ across
        side = (float(v.min()), float(v.max()))
        base = node + float((flange.origin - node) @ np.cross(out, x)) * np.cross(out, x)
        flat = clip(flange, node + op.start * x, -x)
        if np.ptp([flat.world(q) @ x for q in flat.outline] or [0.0]) < SHORT:
            raise JointError(f"{op.member}: antes del tramo inclinado el ala necesita un tramo "
                             "recto")
        self.pieces[flange.name] = flat
        extra = self.extra.setdefault(m.name, [])
        count, before = len(extra), op.flange
        for k, (a, h, way, long) in enumerate((
                (op.start, height, cosine * x - sine * out, length / cosine),
                (op.start + length, low, x, far - op.start - length)), start=1):
            part = f"{op.flange}_{count + k + 1}"  # the first stretch keeps its name
            u = _unit(way)
            basis = np.array([u, np.cross(out, x), np.cross(u, np.cross(out, x))])
            self.pieces[f"{m.name}.{part}"] = replace(
                flange, name=f"{m.name}.{part}", origin=base + a * x + h * out, axes=basis,
                outline=[(0.0, side[0]), (long, side[0]), (long, side[1]), (0.0, side[1])],
                holes=[])
            extra.append((before, part))
            before = part
        # the inner faces of two stretches of the flange meet at the same distance of both breaks
        shift = t / 2 * (math.tan(math.radians(op.angle) / 2) * cosine - sine)
        turn = [node + (a + shift) * x + (h - t / 2) * out
                for a, h in ((op.start, height), (op.start + length, low))]
        new = [web.local(q)[:2] for q in (*turn, node + far * x + (low - t / 2) * out)]
        points = [np.array(q) for q in web.outline]
        ways = web.axes[:2] @ np.array([x, out]).T
        corner = max(range(len(points)), key=lambda i: tuple(np.round(points[i] @ ways, 3)))
        after = points[(corner + 1) % len(points)]
        if abs(float((after - points[corner]) @ ways[:, 1])) < 1e-6:  # it goes on by the flange
            new.reverse()
        points[corner:corner + 1] = new
        self.pieces[web.name] = replace(web, outline=[(float(q[0]), float(q[1])) for q in points])

    def Slot(self, op: Slot) -> None:
        m, plate = self.joint.member(op.member), self.piece(op.to)
        if self.shapes[m.name].kind not in ("HSS", "B", "O"):
            raise JointError(f"{op.member}: la ranura es para tubos")
        if op.length <= 0 and not m.continuous:
            raise JointError(f"{op.member}: la ranura necesita un largo")
        x = m.axes()[0]
        if abs(plate.normal @ x) > 1e-4:
            raise JointError(f"{op.member}: la placa «{op.to}» no es paralela a la barra")
        found = False
        for wall in self.group(m.name):
            if abs(wall.normal @ plate.normal) > 1e-4:
                continue
            if m.continuous:
                if (ring := _opening(wall, plate)) is not None:
                    self.pieces[wall.name] = replace(wall, openings=[*wall.openings, ring])
                    found = True
                continue
            outline = _slotted(wall, plate, x, op.length)
            if outline is not None:
                self.pieces[wall.name] = replace(wall, outline=outline)
                found = True
        if not found:
            raise JointError(f"{op.member}: la placa «{op.to}» no atraviesa ninguna cara del tubo"
                             if m.continuous else
                             f"{op.member}: la placa «{op.to}» no entra en el extremo del tubo")

    def Cross(self, op: Cross) -> None:
        m, plate = self.joint.member(op.member), self.piece(op.to)
        shape, x = self.shapes[m.name], m.axes()[0]
        if shape.kind not in ("HSS", "B", "O"):
            raise JointError(f"{op.member}: el cruce es para tubos")
        if op.whole not in ("member", "plate"):
            raise JointError(f"{op.member}: elija qué queda entero en el cruce, el tubo o la placa")
        if plate.body or abs(plate.normal @ x) < 1 - 1e-6:
            raise JointError(f"{op.member}: la placa «{op.to}» no es perpendicular a la barra")
        level = float(plate.origin @ x)
        walls = [p for p in self.group(m.name) if self._crossed(p, x, level, plate.thickness)]
        if len(walls) != len(shape.walls):
            raise JointError(f"{op.member}: la placa «{op.to}» no cruza todas las caras del tubo")
        corners = self._contour(m, walls)
        ring = [plate.local(q)[:2] for q in corners]
        if op.whole == "member":
            if any(not plate.covers(q) or _to_edge(plate.outline, q) < SHORT for q in ring):
                raise JointError(f"{op.member}: la placa «{op.to}» no rodea el tubo")
            u, v = np.array(ring).T
            if u @ np.roll(v, -1) - v @ np.roll(u, -1) > 0:
                ring.reverse()
            self.pieces[plate.name] = replace(
                plate, openings=[*plate.openings, [(float(a), float(b)) for a, b in ring]])
            return
        if any(not plate.covers(q, TOUCH) for q in ring):
            raise JointError(f"{op.member}: la placa «{op.to}» no cubre todo el tubo")
        parts = self.stretches.setdefault(m.name, [""])
        new = f"_{len(parts) + 1}"
        for wall in walls:
            if wall.openings or wall.holes:
                raise JointError(f"{op.member}: el cruce va antes de los agujeros y las aberturas "
                                 "del tubo")
            near = 1.0 if level > 0 else -1.0  # the node is on this side of the plate
            face = near * plate.thickness / 2
            own, far = (clip(wall, plate.origin - side * face * x, -side * near * x)
                        for side in (1.0, -1.0))
            stem = wall.name.removesuffix(parts_of(wall.name, parts))
            self.pieces[wall.name] = own
            self.pieces[stem + new] = replace(far, name=stem + new)
        parts.append(new)

    @staticmethod
    def _crossed(p: Piece, x: np.ndarray, level: float, thickness: float) -> bool:
        """Whether a wall goes on at both sides of a plate at ``level`` along ``x``."""
        along = [float(p.world(q) @ x) for q in p.outline]
        half = thickness / 2 + SHORT
        return min(along) < level - half and max(along) > level + half

    def _contour(self, m: Member, walls: list[Piece]) -> list[np.ndarray]:
        """Corners of the outer face of a tube, in order around it."""
        x, y, z = m.axes()
        middle = np.mean([p.origin for p in walls], axis=0)
        faces = sorted(((p.outside * p.normal, p) for p in walls),
                       key=lambda f: math.atan2(float(f[0] @ z), float(f[0] @ y)))
        out = []
        for (n, p), (k, q) in zip(faces, faces[1:] + faces[:1], strict=True):
            a = np.array([n, k, x])
            out.append(middle + np.linalg.solve(a, [
                float((p.origin - middle) @ n) + p.thickness / 2,
                float((q.origin - middle) @ k) + q.thickness / 2, 0.0]))
        return out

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
        if op.shear <= 0 and op.grade not in BOLTS:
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
        gap = -1
        for i, (a, b, za, zb) in enumerate(zip(stack, stack[1:], place, place[1:],
                                               strict=False)):
            if abs(abs(a.normal @ b.normal) - 1) > 1e-4:
                raise JointError(f"{op.name}: «{a.name}» y «{b.name}» no son paralelas")
            if abs(zb - za - (a.thickness + b.thickness) / 2) > TOUCH:
                if a.body and a.body == b.body and a.outside and gap < 0 and len(stack) > 2:
                    gap = i
                    continue
                raise JointError(f"{op.name}: «{a.name}» y «{b.name}» no están en contacto")
        if gap >= 0 and op.shear > 0:
            raise JointError(f"{op.name}: un perno ciego no atraviesa el tubo")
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
                                       op.grade, op.threads, planes[:-1], gap, op.shear,
                                       op.tension, op.phi))

    def block(self, name: str) -> Block:
        for b in self.blocks:
            if b.name == name:
                return b
        raise JointError(f"no hay ningún concreto llamado «{name}»")

    def Concrete(self, op: Concrete) -> None:
        if op.name in self.pieces or any(b.name == op.name for b in self.blocks):
            raise JointError(f"ya hay una pieza llamada «{op.name}»")
        plate = self.piece(op.plate)
        self.blocks.append(place(op, plate, self.piece(op.far) if op.far else None))

    def Anchors(self, op: Anchors) -> None:
        block = self.block(op.concrete)
        add_anchors(op, block, [self.pieces[n] for n in block.plates])

    def Lug(self, op: Lug) -> None:
        block = self.block(op.concrete)
        add_lug(op, block, self.pieces[block.plate])

    def Weld(self, op: Weld) -> None:
        if op.electrode not in ELECTRODES:
            raise JointError(f"{op.name}: electrodo desconocido «{op.electrode}»")
        ones, others = self.group(op.piece), self.group(op.to)
        found = [e for p in ones for to in others if p.name != to.name
                 for e in self.welded(op, p, to)]
        if not found:
            raise JointError(f"{op.name}: ningún borde de «{op.piece}» toca a «{op.to}»" if not
                             op.flare else f"{op.name}: la ranura acampanada va de la cara de un "
                             "tubo rectangular a una pieza plana que llega a sus esquinas")
        self.edges += found

    def welded(self, op: Weld, p: Piece, to: Piece) -> list[Edge]:
        """The welds of a piece, or of a wall, along its edges that touch ``to``."""
        lap = abs(p.normal @ to.normal) > 1 - 1e-4
        reach = to.thickness / 2 + (p.thickness / 2 if lap else 0.0)
        joined = {i for wall, _, i in self.rolled(p.body) if wall == p.name} if p.body else set()
        if p.body and self.shapes[p.body].kind == "O":
            joined |= {i for i in range(len(p.outline)) for q in self.group(p.body)
                       if q.name != p.name and flush(p, i, q)}
        # the corners of a tube can be welded to a plate that lies on its wall
        corners = lap and p.body and self.shapes[p.body].kind in ("HSS", "B")
        if op.flare:
            return self.flared(op, p, to) if lap else []
        out = []
        for i in op.edges or p.sides:
            if i in joined and not corners:
                continue
            a, b = (p.world(q) for q in p.edge(i))
            if np.linalg.norm(b - a) < TOUCH:
                continue
            # both ends on the same face: the bottom of a slot goes from one to the other
            away = [float((q - to.origin) @ to.normal) for q in (a, b)]
            if away[0] * away[1] <= 0 or max(abs(abs(h) - reach) for h in away) >= TOUCH:
                if op.size == 0:  # edge to edge
                    for _, s, t in flush(p, i, to):
                        ends = _stretch(a + s * (b - a), a + t * (b - a), op.start, op.length)
                        if ends is not None:
                            out.append(_groove(op, p, to, i, ends))
                continue
            if op.throat > 0:
                side = (1 if (to.origin - p.origin) @ p.normal > 0 else -1) if lap else op.sides
                for s, t in overlap(to, a, b):
                    ends = _stretch(a + s * (b - a), a + t * (b - a), op.start, op.length)
                    if ends is not None:
                        out.append(_groove(replace(op, sides=side), p, to, i, ends))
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

    def flared(self, op: Weld, p: Piece, to: Piece) -> list[Edge]:
        """The flare-bevel groove welds of a wall of a rectangular tube to a flat piece on it: at
        the corners that the piece reaches or, when its edge ends in front of the round of a
        corner, along that edge. A box of plates has no rounded corners."""
        if not p.outside or self.shapes[p.body].kind != "HSS" \
                or (to.origin - p.origin) @ p.normal * p.outside < 0:
            return []
        x, t = p.axes[0], p.thickness
        op = replace(op, flare="", size=0.0, throat=flare_bevel_throat(t, op.flare))
        along = [i for i in p.sides if abs(p.inward(i) @ x) < 1e-6]
        corners = tuple(i for i in op.edges or along if i in along)
        found = self.welded(replace(op, edges=corners), p, to) if corners else []
        if found:
            return found
        # a wall between the two others does not have their thickness in its width
        half = max(abs(v) for _, v in p.outline) + (t if ".face_y" in p.name else 0.0)
        toes = tuple(i for i in to.sides if abs(to.inward(i) @ x) < 1e-6 and
                     half - 2 * t - TOUCH < abs(p.local(to.world(to.edge(i)[0]))[1]) < half + TOUCH)
        return self.welded(replace(op, edges=toes), to, p) if toes else []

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


def parts_of(name: str, parts: list[str]) -> str:
    """The ending of a wall among those of the stretches of its tube."""
    return next((k for k in parts if k and name.endswith(k)), "")


def _groove(op: Weld, p: Piece, to: Piece, i: int, ends) -> Edge:
    """A groove weld along an edge: of partial penetration when it has a throat."""
    if op.throat <= 0:
        return Edge(op.name, p.name, to.name, i, *ends, ())
    faces = (1, -1) if op.sides == 2 else (1 if op.sides > 0 else -1,)
    return Edge(op.name, p.name, to.name, i, *ends, faces, op.throat / len(faces) * math.sqrt(2),
                ELECTRODES[op.electrode].FEXX, bearing=op.bearing, groove=True)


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
    blocks: list[Block] = field(default_factory=list)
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
    return Partial(r.pieces, r.edges, r.bolts, r.blocks, failed, message)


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
    for b in r.blocks:
        if not b.anchors and b.friction <= 0 and b.lug is None:
            raise JointError(f"{b.name}: nada sujeta la placa a lo largo del concreto; dé anclas, "
                             "una llave de cortante o un coeficiente de fricción")
    out = Resolved(joint, r.pieces, r.edges, r.bolts, ends, r.blocks)
    loose = out.loose()
    if loose:
        raise JointError("piezas sin unir al resto del nudo: " + ", ".join(loose))
    return out
