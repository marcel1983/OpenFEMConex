# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""From the meshes of the 3D view to pieces: flat plates with their outline, thickness and
holes, and bolts with their axis. Units: mm."""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import cached_property

import numpy as np

__all__ = ["Body", "Flat", "Shank", "bodies", "congruent", "drill", "flat", "round_of",
           "shank", "triangles_of"]

ROUND = 12
"""An outline with this many equal sides or more is a circle."""


@dataclass
class Body:
    """A solid of the 3D view, with flat faces."""

    name: str
    points: np.ndarray
    faces: list[np.ndarray]
    """Corners of each face, as indexes of ``points``."""

    @cached_property
    def normals(self) -> np.ndarray:
        """Unit outward normal of each face."""
        out = []
        for f in self.faces:
            p = self.points[f]
            n = np.cross(p, np.roll(p, -1, axis=0)).sum(axis=0)
            out.append(n / max(np.linalg.norm(n), 1e-12))
        normals = np.array(out)
        # the volume is positive when the normals point outwards
        volume = sum(self.points[f].mean(axis=0) @ n * self.area(i)
                     for i, (f, n) in enumerate(zip(self.faces, normals, strict=True)))
        return normals if volume >= 0 else -normals

    def area(self, i: int) -> float:
        p = self.points[self.faces[i]]
        return float(np.linalg.norm(np.cross(p, np.roll(p, -1, axis=0)).sum(axis=0))) / 2

    @cached_property
    def triangles(self) -> tuple[np.ndarray, np.ndarray]:
        """Corners (n, 3, 3) and normals (n, 3)."""
        corners, normals = [], []
        for f, n in zip(self.faces, self.normals, strict=True):
            p = self.points[f]
            for i, j in triangles_of(p, n):
                corners.append(p[[i[0], i[1], j]])
                normals.append(n)
        return np.array(corners), np.array(normals)

    @cached_property
    def edges(self) -> dict[tuple[int, int], list[int]]:
        """Faces at each edge."""
        out: dict[tuple[int, int], list[int]] = {}
        for i, f in enumerate(self.faces):
            for a, b in zip(f, np.roll(f, -1), strict=True):
                if a != b:
                    out.setdefault((min(a, b), max(a, b)), []).append(i)
        return out


def triangles_of(p: np.ndarray, n: np.ndarray) -> list[tuple[tuple[int, int], int]]:
    """Triangles of a flat polygon, convex or not."""
    if len(p) == 3:
        return [((0, 1), 2)]
    k = int(np.argmax(np.abs(n)))
    q = np.delete(p, k, axis=1)
    if (np.cross(p, np.roll(p, -1, axis=0)).sum(axis=0)[k] > 0) != (k != 1):
        q = q * [1.0, -1.0]  # counterclockwise
    index = list(range(len(p)))
    out = []

    def cross(a, b, c) -> float:
        return float((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))

    while len(index) > 3:
        for m in range(len(index)):
            a, b, c = index[m - 1], index[m], index[(m + 1) % len(index)]
            if cross(q[a], q[b], q[c]) <= 1e-9:
                continue
            if any(cross(q[a], q[b], q[r]) > -1e-9 and cross(q[b], q[c], q[r]) > -1e-9
                   and cross(q[c], q[a], q[r]) > -1e-9 for r in index if r not in (a, b, c)):
                continue
            out.append(((a, b), c))
            index.pop(m)
            break
        else:  # collinear corners only
            index.pop()
    out.append(((index[0], index[1]), index[2]))
    return out


def bodies(parts: Iterable) -> list[Body]:
    """The solids of the parts of a scene (``tb_scene.Part``)."""
    out = []
    for part in parts:
        mesh = part.mesh
        if not hasattr(mesh, "faces") or type(mesh).__name__ != "PolyData":
            try:
                mesh = mesh.extract_surface(algorithm=None)
            except TypeError:  # before pyvista 0.47
                mesh = mesh.extract_surface()
        if mesh.n_strips:  # the sides of an extruded shape
            mesh = mesh.triangulate().clean().compute_normals(
                cell_normals=True, point_normals=False, split_vertices=False,
                consistent_normals=True, auto_orient_normals=True)
        points = np.round(np.asarray(mesh.points, dtype=float), 3)
        _, first, same = np.unique(points, axis=0, return_index=True,
                                   return_inverse=True)
        same = np.ravel(same)
        flat_faces = np.asarray(mesh.faces)
        faces, i = [], 0
        while i < len(flat_faces):
            n = int(flat_faces[i])
            face = same[flat_faces[i + 1:i + 1 + n]]
            face = face[face != np.roll(face, 1)]
            if len(face) > 2:
                faces.append(face)
            i += n + 1
        body = Body(part.name, points[first], faces)
        body.faces = [f for k, f in enumerate(faces) if body.area(k) > 1e-6]
        out.append(body)
    return out


# ---------------------------------------------------------------- flat pieces
@dataclass
class Flat:
    """A plate: an outline of constant thickness."""

    name: str
    origin: np.ndarray
    """Point of the back face."""
    axes: np.ndarray
    """Rows: the two directions of the outline and the normal."""
    outline: np.ndarray
    """Counterclockwise corners in the first two axes."""
    thickness: float
    inner: list[np.ndarray] = field(default_factory=list)
    """Openings of the mesh itself."""
    holes: list[tuple[float, float, float]] = field(default_factory=list)
    """First and second coordinate and diameter of the bolt in each hole."""

    @property
    def area(self) -> float:
        return _area(self.outline) - sum(abs(_area(i)) for i in self.inner)

    @property
    def round(self) -> float:
        """Diameter of a round outline; 0 for any other."""
        return round_of(self.outline)

    @property
    def size(self) -> tuple[float, float]:
        w, h = np.ptp(self.outline, axis=0)
        return float(w), float(h)

    def world(self, p) -> np.ndarray:
        return self.origin + p[0] * self.axes[0] + p[1] * self.axes[1]

    def local(self, p) -> np.ndarray:
        return self.axes @ (np.asarray(p, dtype=float) - self.origin)

    def holds(self, p) -> bool:
        return _inside(self.outline, p) and not any(_inside(i, p) for i in self.inner)


@dataclass
class Shank:
    """A bolt or rod."""

    name: str
    start: np.ndarray
    end: np.ndarray
    diameter: float

    @property
    def axis(self) -> np.ndarray:
        d = self.end - self.start
        return d / np.linalg.norm(d)


def _area(q: np.ndarray) -> float:
    r = np.roll(q, -1, axis=0)
    return 0.5 * float(q[:, 0] @ r[:, 1] - q[:, 1] @ r[:, 0])


def _inside(q: np.ndarray, p) -> bool:
    r = np.roll(q, -1, axis=0)
    crosses = (q[:, 1] > p[1]) != (r[:, 1] > p[1])
    with np.errstate(divide="ignore", invalid="ignore"):
        x = q[:, 0] + (p[1] - q[:, 1]) * (r - q)[:, 0] / (r - q)[:, 1]
    return bool(np.count_nonzero(crosses & (p[0] < x)) % 2)


def round_of(q: np.ndarray) -> float:
    """Diameter of a regular polygon that stands for a circle; 0 for any other outline."""
    if len(q) < ROUND:
        return 0.0
    radius = np.linalg.norm(q - q.mean(axis=0), axis=1)
    sides = np.linalg.norm(q - np.roll(q, 1, axis=0), axis=1)
    even = np.ptp(radius) < 0.01 * radius.mean() and np.ptp(sides) < 0.05 * sides.mean()
    return 2.0 * float(radius.mean()) if even else 0.0


def _loops(edges: list[tuple[int, int]]) -> list[list[int]]:
    follow = dict(edges)
    out = []
    while follow:
        start, at = follow.popitem()
        loop = [start]
        while at != start:
            loop.append(at)
            if at not in follow:
                return []
            at = follow.pop(at)
        out.append(loop)
    return out


def _straight(q: np.ndarray) -> np.ndarray:
    """The outline without the corners in the middle of a side."""
    a, b = q - np.roll(q, 1, axis=0), np.roll(q, -1, axis=0) - q
    turn = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])
    return q[turn > 1e-4 * np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1)]


def _turned(q: np.ndarray) -> np.ndarray | None:
    """The turn that puts the longest side of an outline upright, or level when that is
    nearer; None when it has a side that already is."""
    if len(q) >= ROUND:
        return None
    sides = np.roll(q, -1, axis=0) - q
    size = np.linalg.norm(sides, axis=1)
    slope = np.abs(sides).min(axis=1) / size
    if (slope[size > 0.05 * size.sum()] < 0.005).any():
        return None
    x, y = sides[int(np.argmax(size))] / size.max()
    if abs(y) >= abs(x):  # to (0, ±1)
        k = 1.0 if y > 0 else -1.0
        return np.array([[k * y, -k * x], [k * x, k * y]])
    k = 1.0 if x > 0 else -1.0
    return np.array([[k * x, k * y], [-k * y, k * x]])


def flat(body: Body, up=(0.0, 0.0, 1.0)) -> Flat | None:
    """The body as a plate, its second axis along ``up`` when it can be; None when it does
    not have a constant thickness."""
    n = body.normals
    best: tuple[float, np.ndarray] | None = None
    seen: list[np.ndarray] = []
    for normal in n:
        if any(abs(normal @ s) > 0.9999 for s in seen):
            continue
        seen.append(normal)
        dots = np.abs(n @ normal)
        if not ((dots > 0.9999) | (dots < 1e-3)).all():
            continue
        thick = float(np.ptp(body.points @ normal))
        if best is None or thick < best[0] - 1e-6:
            best = thick, normal
    if best is None:
        return None
    thickness, normal = best
    level = body.points @ normal
    top = [i for i in range(len(body.faces)) if n[i] @ normal > 0.9999]
    if any(np.ptp(level[body.faces[i]]) > 1e-3 or level[body.faces[i][0]] < level.max() - 1e-2
           for i in top):
        return None  # steps
    vertical = np.asarray(up, dtype=float)
    vertical = vertical - (vertical @ normal) * normal
    if np.linalg.norm(vertical) < 0.05:
        vertical = np.array([0.0, 1.0, 0.0]) - normal[1] * normal
    if np.linalg.norm(vertical) < 0.05:
        vertical = np.array([1.0, 0.0, 0.0])
    vertical = vertical / np.linalg.norm(vertical)
    axes = np.array([np.cross(vertical, normal), vertical, normal])
    directed: dict[tuple[int, int], None] = {}
    for i in top:
        f = body.faces[i]
        for a, b in zip(f, np.roll(f, -1), strict=True):
            if (b, a) in directed:
                del directed[(b, a)]
            else:
                directed[(int(a), int(b))] = None
    loops = [body.points[loop] @ axes[:2].T for loop in _loops(list(directed))]
    if not loops:
        return None
    loops.sort(key=lambda q: -abs(_area(q)))
    outline = _straight(loops[0])
    inner = [_straight(q) for q in loops[1:]]
    if _area(outline) < 0:
        outline, inner = outline[::-1], [q[::-1] for q in inner]
    turned = _turned(outline)
    if turned is not None:  # a piece with every side sloped goes along its longest one
        outline, inner = outline @ turned.T, [q @ turned.T for q in inner]
        axes = np.array([*(turned @ axes[:2]), normal])
    origin = (float(level.min())) * normal
    return Flat(body.name, origin, axes, outline, thickness, inner)


def shank(body: Body) -> Shank | None:
    """The body as the shank of a bolt; None for a head, a nut or a washer."""
    n = body.normals
    sizes = np.array([len(f) for f in body.faces])
    if not len(sizes) or sizes.max() < ROUND:
        return None
    axis = n[int(np.argmax(sizes))]
    sides = np.array([body.points[j] - body.points[i] for i, j in body.edges])
    size = np.linalg.norm(sides, axis=1)
    side = sides[int(np.argmax(size))] / size.max()
    if np.count_nonzero(np.abs(sides @ side) > 0.9999 * size) >= ROUND:
        axis = side if side @ axis > 0 else -side  # the ends may be cut at a slope
    level = body.points @ axis
    middle = body.points.mean(axis=0)
    away = body.points - middle
    away = away - np.outer(away @ axis, axis)
    diameter = 2.0 * float(np.linalg.norm(away, axis=1).max())
    if np.ptp(level) < diameter:
        return None
    return Shank(body.name, middle + (level.min() - middle @ axis) * axis,
                 middle + (level.max() - middle @ axis) * axis, diameter)


def drill(plate: Flat, shanks: Iterable[Shank]) -> None:
    """Make the holes of the bolts that cross a plate."""
    for s in shanks:
        if abs(s.axis @ plate.axes[2]) < 0.999:
            continue
        a, b = sorted((plate.local(s.start)[2], plate.local(s.end)[2]))
        if b < plate.thickness / 2 or a > plate.thickness / 2:
            continue
        p = plate.local(s.start)[:2]
        if plate.holds(p):
            plate.holes.append((float(p[0]), float(p[1]), s.diameter))


def _signature(plate: Flat) -> tuple:
    center = plate.outline.mean(axis=0)

    def far(points) -> list[float]:
        return sorted(float(v) for v in np.linalg.norm(np.asarray(points) - center, axis=1))

    return (plate.thickness, plate.area, *far(plate.outline),
            *(far([h[:2] for h in plate.holes]) if plate.holes else ()))


def congruent(a: Flat, b: Flat) -> bool:
    """Whether two plates are the same piece, perhaps turned over."""
    x, y = _signature(a), _signature(b)
    return len(a.outline) == len(b.outline) and len(x) == len(y) and all(
        math.isclose(p, q, rel_tol=2e-3, abs_tol=0.5) for p, q in zip(x, y, strict=True))
