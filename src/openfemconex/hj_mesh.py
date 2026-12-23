# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Mesh of a welded HSS truss joint for CalculiX: a chord with branches welded to its faces.

Every tube, round or rectangular, is a **rounded rectangle** (a round one has a corner radius
of half its diameter), so one procedure covers all of them:

* the outer surface of the chord is **developed** on the plane (x, s), s being the length
  around its outline. Each line of the wall of a branch is followed until it meets the chord,
  which gives the footprint of the branch on that plane, also for inclined branches, on the
  rounded corners of the chord and on a round chord (the saddle curve);
* the footprint of the wall and that of its fillet are rings of quadrilaterals; the rest of
  the plane is filled by gmsh with quadrilaterals (and a few triangles) that grow away from
  the branches. The plane mesh is folded back on the chord with ``LAYERS`` elements through
  its wall;
* the wall of the branch rises from its ring, so it **shares its nodes** with the chord. The
  fillet is a ring of wedges between the chord and the branch.

Two elements through the wall of the chord give its exact plastic moment, which governs the
plastification of its face (a single one of eight points overestimates it by 15 %). Axes of
:mod:`hss_joint_scene`: x along the chord, y across the truss, z from the axis of the chord to
the first branch. Units: mm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from openfemconex.mesh import _gmsh_locked

__all__ = ["BranchMesh", "HJModel", "Leg", "Tube", "build_mesh"]

LAYERS = 2
"""Elements through the wall of the chord."""


@dataclass(frozen=True)
class Tube:
    """A tube as a rounded rectangle: ``depth`` in the plane of the truss, ``width`` across
    it, wall ``t`` and outer corner ``radius``."""

    depth: float
    width: float
    t: float
    radius: float

    @classmethod
    def round(cls, diameter: float, t: float) -> Tube:
        return cls(diameter, diameter, t, diameter / 2)

    @property
    def is_round(self) -> bool:
        return abs(self.radius - min(self.depth, self.width) / 2) < 1e-6

    @property
    def flat(self) -> float:
        """Half of the flat part of the face that is ``width`` wide."""
        return self.width / 2 - self.radius

    @property
    def side(self) -> float:
        """Half of the flat part of the side that is ``depth`` deep."""
        return self.depth / 2 - self.radius

    @property
    def perimeter(self) -> float:
        return 4 * (self.flat + self.side) + 2 * math.pi * self.radius

    @property
    def folds(self) -> list[float]:
        """Lengths of :meth:`outline` at the ends of the rounded corners."""
        if self.is_round:
            return []
        quarter = math.pi * self.radius / 2
        steps = [self.side, quarter, 2 * self.flat, quarter, 2 * self.side, quarter,
                 2 * self.flat, quarter]
        return list(np.cumsum(steps))

    def height(self, y: float) -> float:
        """Distance of the outer surface from the middle plane at ``y``."""
        over = min(abs(y) - self.flat, self.radius)
        return self.depth / 2 if over <= 0 else \
            self.side + math.sqrt(max(self.radius ** 2 - over ** 2, 0.0))

    def along(self, y: float) -> float:
        """Length on the outer surface from the middle of a face to ``y``, with its sign."""
        over = min(abs(y) - self.flat, self.radius)
        s = abs(y) if over <= 0 else self.flat + self.radius * math.asin(over / self.radius)
        return math.copysign(s, y)

    def outline(self, s: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Points (y, z) of the outer surface and outward normals at the lengths ``s`` from
        the middle of the side at -y, by the bottom to the side at +y and back by the top."""
        r, quarter = self.radius, math.pi * self.radius / 2
        runs = [(self.side, None), (quarter, 180.0), (2 * self.flat, None), (quarter, 270.0),
                (2 * self.side, None), (quarter, 0.0), (2 * self.flat, None), (quarter, 90.0),
                (self.side, None)]
        starts = [(-self.width / 2, 0.0, -1.0, 0.0), (-self.flat, -self.side, 0, 0),
                  (-self.flat, -self.depth / 2, 0.0, -1.0), (self.flat, -self.side, 0, 0),
                  (self.width / 2, -self.side, 1.0, 0.0), (self.flat, self.side, 0, 0),
                  (self.flat, self.depth / 2, 0.0, 1.0), (-self.flat, self.side, 0, 0),
                  (-self.width / 2, self.side, -1.0, 0.0)]
        s = np.asarray(s, float) % self.perimeter
        points, normals = np.zeros((len(s), 2)), np.zeros((len(s), 2))
        at = 0.0
        for k, ((length, angle), (py, pz, ny, nz)) in enumerate(zip(runs, starts, strict=True)):
            here = (s >= at) & ((s < at + length) | (k == len(runs) - 1))
            d = s[here] - at
            if angle is None:
                normals[here] = (ny, nz)
                points[here] = np.column_stack([py - nz * d, pz + ny * d])
            else:
                a = math.radians(angle) + d / max(r, 1e-12)
                normals[here] = np.column_stack([np.cos(a), np.sin(a)])
                points[here] = np.array([py, pz]) + r * normals[here]
            at += length
        return points, normals

    def section(self, n: int) -> tuple[np.ndarray, np.ndarray]:
        """``n`` points (a, y) around the outside, evenly spaced, and their normals; a in
        the plane of the truss, across the tube."""
        p, normal = self.outline((np.arange(n) + 0.5) * self.perimeter / n)
        return np.column_stack([p[:, 1], p[:, 0]]), np.column_stack([normal[:, 1], normal[:, 0]])


@dataclass(frozen=True)
class Leg:
    """A branch: its tube, the angle with the chord [deg], the face (+1 top, -1 bottom), the
    side it leans to (+1 right, -1 left), where its axis meets that face and its fillet."""

    tube: Tube
    angle: float
    face: int = 1
    lean: int = 1
    x: float = 0.0
    fillet: float = 0.0
    """Leg of the fillet across the branch [mm]; 0: none is modelled."""
    length: float = 0.0
    """Length from the chord along its axis (0: 2.5 times its larger side)."""


@dataclass
class BranchMesh:
    cells: np.ndarray
    """Hexahedra of the wall, (level, station), 1-based nodes."""
    welds: np.ndarray
    """Wedges of the fillet, 1-based nodes."""
    outer: np.ndarray
    """Nodes of the outside, (level, station)."""
    inner: np.ndarray
    end: np.ndarray
    """Nodes of the far section."""
    toe: np.ndarray
    """Nodes of the toe of the fillet on the chord (of the outside of the wall without it)."""
    axis: tuple[float, float]
    """(x, z) of the unit vector along the branch, away from the chord."""
    centre: tuple[float, float, float]
    """Centre of the far section."""


@dataclass
class HJModel:
    nodes: np.ndarray
    chord: np.ndarray
    """Hexahedra of the chord, 1-based nodes."""
    chord_wedges: np.ndarray
    """Wedges of the chord (triangles of the plane mesh)."""
    branches: list[BranchMesh]
    left: np.ndarray
    """Nodes of the left end of the chord."""
    right: np.ndarray
    outer: np.ndarray
    """Nodes of the outer surface of the chord."""
    ends: tuple[float, float]
    tube: Tube
    legs: list[Leg]
    size: float
    near: np.ndarray = field(default_factory=lambda: np.zeros(0, bool))
    """Chord hexahedra near the branches, with plastic steel (filled by :mod:`.hj_fem`)."""
    near_wedges: np.ndarray = field(default_factory=lambda: np.zeros(0, bool))


def _foot(chord: Tube, leg: Leg, section: np.ndarray, normal: np.ndarray, inset: float
          ) -> tuple[np.ndarray, np.ndarray]:
    """Where the lines of the wall of a branch, ``inset`` from its outside, meet the chord:
    points (x, y, z) and their place (x, s) on its developed surface."""
    theta = math.radians(leg.angle)
    dx, dz = leg.lean * math.cos(theta), leg.face * math.sin(theta)
    a, y = (section - inset * normal).T
    y = np.clip(y, -chord.width / 2 * (1 - 1e-6), chord.width / 2 * (1 - 1e-6))
    z = leg.face * np.array([chord.height(v) for v in y])
    # the axis passes by (leg.x, face at the middle); a is measured along (-dz, dx)
    s = (z - leg.face * chord.depth / 2 - a * dx) / dz
    x = leg.x - a * dz + s * dx
    side = np.array([chord.along(v) for v in y])
    half = chord.perimeter / 2
    around = half * 1.5 - side if leg.face > 0 else half * 0.5 + side
    return np.column_stack([x, y, z]), np.column_stack([x, around])


@_gmsh_locked
def _plane(x0: float, x1: float, perimeter: float, rings: list[np.ndarray],
           holes: list[np.ndarray], size: float, far: float, reach: float,
           folds: list[float]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Mesh of the developed chord outside ``rings`` (outlines of the footprints) and inside
    ``holes`` (their inner outlines): points, quadrilaterals and triangles. The edges of the
    elements follow the ``folds`` (s of the ends of the rounded corners), except where a
    branch lies on them."""
    import gmsh

    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("chord")
        geo = gmsh.model.geo

        def loop(points: np.ndarray) -> tuple[int, list[int]]:
            tags = [geo.addPoint(x, y, 0.0) for x, y in points]
            lines = [geo.addLine(a, b) for a, b in zip(tags, tags[1:] + tags[:1], strict=True)]
            for line in lines:
                geo.mesh.setTransfiniteCurve(line, 2)
            return geo.addCurveLoop(lines), lines

        right = [geo.addPoint(x1, s, 0.0) for s in (0.0, *folds, perimeter)]
        left = [geo.addPoint(x0, s, 0.0) for s in (0.0, *folds, perimeter)]
        corners = [*right, *left[::-1]]
        sides = [geo.addLine(a, b) for a, b in zip(corners, corners[1:] + corners[:1],
                                                   strict=True)]
        frame = geo.addCurveLoop(sides)
        lines = []
        for s, a, b in zip(folds, left[1:-1], right[1:-1], strict=True):
            on = [r[:, 0] for r in rings if r[:, 1].min() - size / 2 < s < r[:, 1].max() + size / 2]
            x = x0
            for lo, hi in sorted((x.min() - size, x.max() + size) for x in on):
                if hi > lo > max(x + size, x0 + size):  # else the gap is left without a line
                    lines.append(geo.addLine(a, geo.addPoint(lo, s, 0.0)))
                a, x = geo.addPoint(hi, s, 0.0), hi
            lines.append(geo.addLine(a, b))
        outlines = [loop(r) for r in rings]
        surfaces = [geo.addPlaneSurface([frame, *[t for t, _ in outlines]])]
        surfaces += [geo.addPlaneSurface([loop(h)[0]]) for h in holes]
        geo.synchronize()
        gmsh.model.mesh.embed(1, lines, 2, surfaces[0])
        # the seam: the same divisions on both edges
        shift = [1, 0, 0, 0, 0, 1, 0, perimeter, 0, 0, 1, 0, 0, 0, 0, 1]
        gmsh.model.mesh.setPeriodic(1, [sides[len(folds) + 1]], [sides[-1]], shift)
        fields = gmsh.model.mesh.field
        distance = fields.add("Distance")
        fields.setNumbers(distance, "CurvesList", [v for _, lines in outlines for v in lines])
        fields.setNumber(distance, "Sampling", 3)
        grow = fields.add("Threshold")
        for key, value in (("InField", distance), ("SizeMin", size), ("SizeMax", far),
                           ("DistMin", reach), ("DistMax", 4 * reach)):
            fields.setNumber(grow, key, value)
        fields.setAsBackgroundMesh(grow)
        for key, value in (("Mesh.MeshSizeExtendFromBoundary", 0), ("Mesh.Algorithm", 8),
                           ("Mesh.MeshSizeFromPoints", 0), ("Mesh.RecombinationAlgorithm", 1)):
            gmsh.option.setNumber(key, value)
        for s in surfaces:
            gmsh.model.mesh.setRecombine(2, s)
        gmsh.model.mesh.generate(2)
        tags, xyz, _ = gmsh.model.mesh.getNodes()
        index = {int(t): i for i, t in enumerate(tags)}
        quads, triangles = [], []
        for s in surfaces:
            kinds, found, nodes = gmsh.model.mesh.getElements(2, s)
            if not len(kinds):
                raise RuntimeError("the chord could not be meshed: the welds of the branches "
                                   "may touch")
            for kind, _, conn in zip(kinds, found, nodes, strict=True):
                cells = np.array([index[int(v)] for v in conn])
                (triangles if kind == 2 else quads).append(cells.reshape(-1, 3 if kind == 2
                                                                         else 4))
    finally:
        gmsh.finalize()
    empty3, empty4 = np.zeros((0, 3), int), np.zeros((0, 4), int)
    return (xyz.reshape(-1, 3)[:, :2], np.vstack([empty4, *quads]),
            np.vstack([empty3, *triangles]))


class _Nodes:
    """Nodes merged by position on the developed surface (the seam is one line)."""

    def __init__(self, perimeter: float) -> None:
        self.perimeter, self.ids, self.points = perimeter, {}, []

    def __call__(self, points: np.ndarray) -> np.ndarray:
        out = np.zeros(len(points), int)
        for i, (x, s) in enumerate(points):
            s = 0.0 if abs(s - self.perimeter) < 1e-4 or abs(s) < 1e-4 else s
            key = (round(x, 3), round(s, 3))
            for near in ((a, b) for a in (0, -0.001, 0.001) for b in (0, -0.001, 0.001)):
                found = self.ids.get((round(key[0] + near[0], 3), round(key[1] + near[1], 3)))
                if found is not None:
                    break
            else:
                found = self.ids[key] = len(self.points)
                self.points.append((x, s))
            out[i] = found
        return out


def _levels(first: float, length: float, size: float) -> np.ndarray:
    """Distances from the chord of the rings of nodes of a branch: fine near it."""
    out, step = [0.0, first], max(first, 0.6 * size)
    while out[-1] < length - 1e-9:
        step = min(step * 1.3, 4 * size)
        left = length - out[-1]
        out.append(length if left < 1.5 * step else out[-1] + step)
    return np.array(out)


def _oriented(nodes: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Hexahedra or wedges with the first face seen from inside, as CalculiX numbers them."""
    if not len(cells):
        return cells
    half = cells.shape[1] // 2
    p = nodes[cells - 1]
    normal = np.cross(p[:, 1] - p[:, 0], p[:, half - 1] - p[:, 0])
    up = p[:, half:].mean(axis=1) - p[:, :half].mean(axis=1)
    wrong = (normal * up).sum(axis=1) < 0
    cells = cells.copy()
    cells[wrong] = np.hstack([cells[wrong, half:], cells[wrong, :half]])
    return cells


def build_mesh(chord: Tube, legs: list[Leg], ends: tuple[float, float], size: float,
               layers: int = LAYERS, bow: float = 0.0) -> HJModel:
    """Mesh of a chord between ``ends`` (x of both) with its branches; ``size`` is that of
    the elements next to them. ``bow``: initial outward bow of the side walls of a
    rectangular chord over the height of their flat part."""
    merge = _Nodes(chord.perimeter)
    feet, rings, holes = [], [], []
    for leg in legs:
        n = max(8 * round(leg.tube.perimeter / size / 8), 16)
        section, normal = leg.tube.section(n)
        outlines = [_foot(chord, leg, section, normal, inset)
                    for inset in ([-leg.fillet] if leg.fillet else []) + [0.0, leg.tube.t]]
        feet.append((n, section, normal, outlines))
        rings.append(outlines[0][1])
        holes.append(outlines[-1][1])
    x0, x1 = ends
    reach = 0.35 * chord.width
    far = max(2.5 * size, min(chord.perimeter / 24, 5 * size))
    points, quads, triangles = _plane(x0, x1, chord.perimeter, rings, holes, size, far, reach,
                                      chord.folds)
    ids = [merge(o[1]) for f in feet for o in f[3]]  # rings first, at their exact place
    plane = merge(points)
    quads, triangles = [plane[quads]], plane[triangles]
    k = 0
    for f in feet:
        for a, b in zip(ids[k:k + len(f[3]) - 1], ids[k + 1:k + len(f[3])], strict=True):
            quads.append(np.column_stack([a, np.roll(a, -1), np.roll(b, -1), b]))
        k += len(f[3])
    quads = np.vstack(quads)
    flat = np.array(merge.points)
    yz, normal = chord.outline(flat[:, 1])
    count = len(flat)
    if bow and chord.side > 0:
        side = np.abs(normal[:, 1]) < 1e-9
        wave = np.cos(math.pi * yz[side, 1] / (2 * chord.side))
        yz[side, 0] += normal[side, 0] * 2 * chord.side * bow * wave
    nodes = [np.column_stack([flat[:, 0], yz - normal * chord.t * j / layers])
             for j in range(layers + 1)]

    def through(cells: np.ndarray) -> np.ndarray:
        return np.vstack([np.hstack([cells + count * j, cells + count * (j + 1)]) + 1
                          for j in range(layers)])

    hexes, wedges = through(quads), through(triangles)
    total = count * (layers + 1)
    branches, k = [], 0
    for leg, (n, section, wall_normal, outlines) in zip(legs, feet, strict=True):
        theta = math.radians(leg.angle)
        d = np.array([leg.lean * math.cos(theta), 0.0, leg.face * math.sin(theta)])
        length = leg.length or 2.5 * max(leg.tube.depth, leg.tube.width)
        middle = np.array([leg.x, 0.0, leg.face * chord.depth / 2])
        first = leg.fillet or 0.6 * size
        levels = _levels(first, length, size)
        sides = []
        here = ids[k:k + len(outlines)]
        k += len(outlines)
        for (foot, _), foot_ids in zip(outlines[-2:], here[-2:], strict=True):
            to_end = (middle + d * length - foot) @ d
            grid = [foot_ids + 1]
            for level in levels[1:]:
                # from its own foot near the chord to a plane section at the end
                along = first + (to_end - first) * (level - first) / (length - first)
                nodes.append(foot + along[:, None] * d)
                grid.append(np.arange(total, total + n) + 1)
                total += n
            sides.append(np.array(grid))
        outer, inner = sides
        nxt = np.roll(np.arange(n), -1)
        cells = np.stack([np.column_stack([outer[j], outer[j][nxt], inner[j][nxt], inner[j],
                                           outer[j + 1], outer[j + 1][nxt], inner[j + 1][nxt],
                                           inner[j + 1]]) for j in range(len(levels) - 1)])
        toe = here[0] + 1
        welds = np.zeros((0, 6), int)
        if leg.fillet:
            welds = np.column_stack([outer[0], toe, outer[1],
                                     outer[0][nxt], toe[nxt], outer[1][nxt]])
        branches.append(BranchMesh(cells, welds, outer, inner,
                                   np.concatenate([outer[-1], inner[-1]]), toe,
                                   (float(d[0]), float(d[2])), tuple(middle + d * length)))
    xyz = np.vstack(nodes)
    hexes, wedges = _oriented(xyz, hexes), _oriented(xyz, wedges)
    for b in branches:
        shape = b.cells.shape
        b.cells = _oriented(xyz, b.cells.reshape(-1, 8)).reshape(shape)
        b.welds = _oriented(xyz, b.welds)
    chord_nodes = np.arange(count * (layers + 1))
    x = xyz[chord_nodes, 0]
    return HJModel(xyz, hexes, wedges, branches, chord_nodes[np.abs(x - x0) < 1e-3] + 1,
                   chord_nodes[np.abs(x - x1) < 1e-3] + 1, np.arange(count) + 1, ends, chord,
                   legs, size)
