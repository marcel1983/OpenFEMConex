# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Mesh of a free joint: each piece is a plane mesh of quadrilaterals, with its real holes,
extruded into hexahedra (C3D8I) through its thickness.

The meshes of two pieces do not match where they meet. They are joined through *auxiliary
points*, whose displacement is a linear combination of the nodes of one piece, as in
:mod:`openfemconex.ar_mesh`:

* a fillet joins each node of the welded edge, on the face where the fillet is, to the point
  of the other piece in front of it;
* a bolt takes one point per piece, on each faying surface, that follows the mean motion of
  the nodes under its head and nut;
* two bolted pieces touch at the nodes of the smaller one that lie over the other.

The concrete and what joins it to its plates: :mod:`openfemconex.free_joint.concrete_mesh`.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from openconex.connections.splice.splice import filler_factor

from openfemconex.ar_mesh import _Body
from openfemconex.free_joint.concrete_mesh import (
    CONTACT,
    FRICTION,
    LEAK,
    BlockMesh,
    Link,
    grid,
    head_terms,
    mean_terms,
    modulus,
    pull_law,
    root_terms,
    shear_law,
)
from openfemconex.free_joint.pieces import BoltLine, Edge, Piece, Resolved, shape_of
from openfemconex.mesh import MeshError, _gmsh_locked, distorted_elements

__all__ = ["BoltPlane", "Contact", "EndSection", "Fillet", "FreeMesh", "build", "plane_mesh"]

SIZE = 12.0
"""Default element size at the joint [mm]."""
COARSE = 4.0
"""Largest element, far from what joins the pieces, over that size."""
LAYERS = 2
"""Elements through the thickness of a piece."""
HEAD = 0.8
"""Radius of the head of a bolt over its diameter."""
Terms = list[tuple[int, float]]


@dataclass
class PlateMesh:
    piece: Piece
    first: int
    """Node id before the first one of the piece."""
    points: np.ndarray
    """(n, 2) nodes of the plane mesh in the axes of the piece."""
    quads: np.ndarray
    layers: int
    cells: np.ndarray
    """(m, 8) node ids from 1."""
    elastic: np.ndarray
    """Cells far from the joint, kept elastic: the member is not part of the connection."""

    def ids(self, points, layer: int) -> np.ndarray:
        """Node ids of plane nodes at a layer (0: face of the negative normal; -1: the other)."""
        layer = layer % (self.layers + 1)
        return self.first + 1 + np.asarray(points) + layer * len(self.points)

    def areas(self) -> np.ndarray:
        """Area of the face that belongs to each plane node [mm²]."""
        p = self.points[self.quads]
        d1, d2 = p[:, 2] - p[:, 0], p[:, 3] - p[:, 1]
        a = 0.5 * np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0])
        out = np.zeros(len(self.points))
        np.add.at(out, self.quads, a[:, None] / 4)
        return out


@dataclass
class Fillet:
    """The line of one fillet, or the joint of an edge as strong as the piece."""

    edge: Edge
    face: int
    """Face of the piece with the fillet; 0: complete penetration or rolled junction."""
    pairs: list[tuple[int, int]]
    """(node of the piece, auxiliary node of the other one)."""
    lengths: np.ndarray
    """Length of weld of each pair [mm]."""
    station: np.ndarray
    """Position of each pair from the start of the edge [mm]."""
    normal: np.ndarray
    """Outward normal of the face of the other piece."""
    rows: int = 1
    """Pairs at each position along the edge, one after the other."""


@dataclass
class BoltPlane:
    """A faying surface of a bolt."""

    bolt: BoltLine
    a: int
    b: int
    """Auxiliary nodes of the pieces before and after the surface."""
    point: np.ndarray
    strength: float
    """Nominal: shear of the bolt, or bearing on either piece [N]."""
    stiffness: float
    """Along the bolt [N/mm]."""
    tension: list[tuple[int, int]]
    """Points of both pieces around the bolt, for the springs of its tension; in a bolt that
    crosses a tube, those of its two ends, in its first surface alone."""
    piece: int = 0
    """Position in the bolt of the piece before the surface."""
    around: list[tuple[int, int]] = field(default_factory=list)
    """The points of the two pieces that meet in the surface."""
    series: int = 1
    """Surfaces, this one included, that loose fillers put between the same two pieces."""
    filler: float = 1.0
    """Factor of the shear of the bolt for those fillers (AISC 360-22 §J5.2)."""

    @property
    def axis(self) -> np.ndarray:
        return self.bolt.axis


@dataclass
class Contact:
    slave: int
    master: int
    normal: np.ndarray
    """From the master to the slave."""
    stiffness: float
    area: float
    block: str = ""
    """Concrete that it presses, if any."""
    smooth: float = 0.0
    """Smoothing of the gap [mm]; 0: that of the steel."""


@dataclass
class EndSection:
    member: str
    sign: int
    point: np.ndarray
    nodes: np.ndarray


@dataclass
class FreeMesh:
    source: Resolved
    size: float
    nodes: np.ndarray
    """Nodes of the solids, then the auxiliary ones (``solid`` on)."""
    solid: int
    plates: dict[str, PlateMesh]
    ties: list[tuple[int, Terms]]
    """Auxiliary node = Σ weight × node."""
    fillets: list[Fillet] = field(default_factory=list)
    planes: list[BoltPlane] = field(default_factory=list)
    contacts: list[Contact] = field(default_factory=list)
    ends: list[EndSection] = field(default_factory=list)
    blocks: list[BlockMesh] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)

    @property
    def sheared(self) -> list[Link]:
        """The links that take shear."""
        return [q for q in self.links if q.a]

    @property
    def pulled(self) -> list[tuple[BoltPlane | Link, int, int]]:
        """(bolt or anchor, node, node) of each spring along one."""
        return [(p, a, b) for p in (*self.planes, *self.links) for a, b in p.tension]


@_gmsh_locked
def plane_mesh(outline, holes, size: float, coarse: float, lines, openings=()
               ) -> tuple[np.ndarray, np.ndarray]:
    """All-quadrilateral mesh (points, quads) of a polygon with round holes and with openings.
    The elements have ``size`` next to the ``lines`` (pairs of points) and the holes, and grow to
    ``coarse``. When the mesher leaves a triangle it tries again with elements a little smaller, and
    when a side is too short for it, with the number of elements of the short sides given."""
    for given in (False, True):
        for factor in (1.0, 0.93, 0.86, 0.8):
            try:
                found = _quads((outline, *openings), holes, factor * size, factor * coarse, lines,
                               given)
            except Exception:
                if given:
                    raise
                break
            if found is not None:
                return found
    raise MeshError("the mesh of a piece is not all quadrilaterals")


def _quads(rings, holes, size: float, coarse: float, lines, given: bool
           ) -> tuple[np.ndarray, np.ndarray] | None:
    import gmsh

    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("piece")
        geo = gmsh.model.geo
        sides, spans, loops = [], [], []
        for ring in rings:
            points = [geo.addPoint(x, y, 0) for x, y in ring]
            own = [geo.addLine(p, q) for p, q in zip(points, [*points[1:], points[0]],
                                                     strict=True)]
            loops.append(geo.addCurveLoop(own))
            sides += own
            spans += [math.dist(p, q) for p, q in zip(ring, [*ring[1:], ring[0]], strict=True)]
        rims = []
        for x, y, d in holes:
            c = geo.addPoint(x, y, 0)
            q = [geo.addPoint(x + d / 2 * math.cos(k * math.pi / 2),
                              y + d / 2 * math.sin(k * math.pi / 2), 0) for k in range(4)]
            arcs = [geo.addCircleArc(q[k], c, q[(k + 1) % 4]) for k in range(4)]
            rims += arcs
            loops.append(geo.addCurveLoop(arcs))
        geo.addPlaneSurface(loops)
        near = []
        for (x0, y0), (x1, y1) in lines:
            parts = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0) / size))
            near += [geo.addPoint(x0 + (x1 - x0) * k / parts, y0 + (y1 - y0) * k / parts, 0)
                     for k in range(parts + 1)]
        geo.synchronize()
        for side, long in zip(sides, spans, strict=True):
            if given and long < 2 * coarse:  # the mesher needs two elements or more on every side
                gmsh.model.mesh.setTransfiniteCurve(side, 2 * max(1, math.ceil(
                    long / (2.5 * size))) + 1)
        fields = gmsh.model.mesh.field
        limits = []

        def grow(kind: str, tags, first: float, start: float) -> None:
            d = fields.add("Distance")
            fields.setNumbers(d, kind, tags)
            if kind == "CurvesList":
                fields.setNumber(d, "Sampling", 20)
            t = fields.add("Threshold")
            for key, value in (("InField", d), ("SizeMin", first), ("SizeMax", coarse),
                               ("DistMin", start), ("DistMax", start + 3 * (coarse - first))):
                fields.setNumber(t, key, value)
            limits.append(t)

        if near:
            grow("PointsList", near, size, 2 * size)
        if rims:
            around = min(d for _, _, d in holes) * math.pi  # 8 elements around a hole, or more
            rim = min(size, around / 8, max(around / 16, size / 3))
            grow("CurvesList", rims, rim, rim)
        if limits:
            least = fields.add("Min")
            fields.setNumbers(least, "FieldsList", limits)
            fields.setAsBackgroundMesh(least)
        for key, value in (("Mesh.MeshSizeExtendFromBoundary", 0), ("Mesh.MeshSizeFromPoints", 0),
                           ("Mesh.MeshSizeFromCurvature", 0), ("Mesh.MeshSizeMax", coarse),
                           ("Mesh.Algorithm", 8), ("Mesh.RecombineAll", 1),
                           ("Mesh.RecombinationAlgorithm", 3), ("Mesh.Smoothing", 5)):
            gmsh.option.setNumber(key, value)
        gmsh.model.mesh.generate(2)
        tags, xyz, _ = gmsh.model.mesh.getNodes()
        kinds, _, found = gmsh.model.mesh.getElements(2)
        if list(kinds) != [3]:
            return None
        index = np.zeros(int(max(tags)) + 1, dtype=int)
        index[np.asarray(tags, dtype=int)] = np.arange(len(tags))
        quads = index[np.asarray(found[0], dtype=int)].reshape(-1, 4)
    finally:
        gmsh.finalize()
    used, quads = np.unique(quads, return_inverse=True)
    quads = quads.reshape(-1, 4)
    points = xyz.reshape(-1, 3)[used, :2]
    p = points[quads]
    d1, d2 = p[:, 2] - p[:, 0], p[:, 3] - p[:, 1]
    turned = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0] < 0
    quads[turned] = quads[turned][:, ::-1]
    return points, quads


def _on_segment(points: np.ndarray, a, b, tolerance: float = 1e-3) -> np.ndarray:
    """Indices of the points on a segment, from ``a`` to ``b``."""
    a, d = np.asarray(a), np.asarray(b) - np.asarray(a)
    length = np.hypot(*d)
    d = d / length
    r = points - a
    s = r @ d
    on = (np.abs(r[:, 0] * d[1] - r[:, 1] * d[0]) < tolerance) & (s > -tolerance) & \
        (s < length + tolerance)
    found = np.nonzero(on)[0]
    return found[np.argsort(s[found])]


HEAD_ARM = 0.4
"""Distance from the axis of a bolt to the four springs that carry its tension, over its
diameter. When the plate turns under the head the force moves towards the side that opens, up to
this distance: a quarter of the width of the head, as in EN 1993-1-8 Table 6.2 (method 2). The
four springs have, together, about the bending stiffness of the shank."""
FOOT = (0.25, 0.75)
"""Where the rows of blocks of a fillet stand, from its root, over its leg. A fillet holds the
plate under its whole foot: with one row at the face of the piece the plate bends as if there
were no weld (EN 1993-1-8 takes the hinge of a T-stub at 0.8 of the leg)."""


def _follow(body: _Body, point: np.ndarray, reach: float) -> Terms:
    """Weights of nodes of ``body`` that follow a point on it or next to it. Off a distorted
    element its shape functions may not find the point: then the nearest one gives the weights of
    least norm that reproduce any linear field, so that forces keep their moment."""
    terms = body.at(point, reach)
    index = np.searchsorted(body.ids, [i for i, _ in terms])
    if np.abs(np.array([w for _, w in terms]) @ body.xyz[index] - point).max() < 1e-6:
        return terms
    nearest = int(np.argmin(np.linalg.norm(body.corners.mean(axis=1) - point, axis=1)))
    x = body.corners[nearest]
    A = np.vstack([np.ones(len(x)), (x - point).T])
    w = A.T @ np.linalg.solve(A @ A.T, np.array([1.0, 0.0, 0.0, 0.0]))
    return [(int(i), float(v)) for i, v in zip(body.cells[nearest], w, strict=True)]


def _section(xyz: np.ndarray, ids: np.ndarray, point: np.ndarray) -> Terms:
    """Weights of the nodes through the thickness of a plate that follow a point in line with them,
    turning with the whole thickness: with those of its outer layer alone, the couple of a fillet
    larger than a thin wall that yields shears that layer. Empty if the point is not in line."""
    x = xyz[ids - 1]
    middle, across = x.mean(axis=0), x[-1] - x[0]
    across = across / np.linalg.norm(across)
    along, at = (x - middle) @ across, float((point - middle) @ across)
    if np.linalg.norm(point - middle - at * across) > 1e-6:
        return []
    weights = 1 / len(x) + at * along / float(along @ along)
    return [(int(i), float(w)) for i, w in zip(ids, weights, strict=True)]


class _Builder:
    def __init__(self, source: Resolved, size: float, layers: int) -> None:
        self.source, self.size, self.layers = source, size, layers
        self.nodes: list[np.ndarray] = []
        self.count = 0
        self.plates: dict[str, PlateMesh] = {}
        self.bodies: dict[str, _Body] = {}
        self.aux: list[np.ndarray] = []
        self.terms: list[Terms] = []

    # ------------------------------------------------------------- the solids
    def lines(self, piece: Piece) -> list:
        """Segments of the piece, in its axes, where something joins it."""
        out = []
        for e in self.source.edges:
            if e.piece == piece.name or e.to == piece.name:
                a, b = piece.local(e.start)[:2], piece.local(e.end)[:2]
                if not e.group.endswith(".rolled"):
                    out.append((tuple(a), tuple(b)))
        for bolt in self.source.bolts:
            if piece.name in bolt.pieces:
                p = tuple(piece.local(bolt.point)[:2])
                out.append((p, p))
        for block in self.source.blocks:
            for a in block.anchors if piece.name in block.plates else ():
                if piece.name == block.plate or a.kind == "through":
                    p = tuple(piece.local(block.world(*a.at))[:2])
                    out.append((p, p))
        return out + self.lines_behind(piece)

    def lines_behind(self, piece: Piece) -> list:
        """What joins the other plates of the same shape next to this one, such as a weld on a
        flange in front of the web: with large elements behind it, its force comes in lumps."""
        if not piece.member:
            return []
        low, high = np.min(piece.outline, axis=0), np.max(piece.outline, axis=0)
        same = {n for n, p in self.source.pieces.items() if p.member == piece.member}
        found = [(e.start, e.end) for e in self.source.edges if not e.group.endswith(".rolled")
                 and piece.name not in (e.piece, e.to) and same & {e.piece, e.to}]
        found += [(b.point, b.point) for b in self.source.bolts
                  if piece.name not in b.pieces and same & set(b.pieces)]
        out = []
        for line in found:
            ends = [np.clip(piece.local(q)[:2], low, high) for q in line]
            if all(np.linalg.norm(piece.world(p) - q) < 2 * self.size
                   for p, q in zip(ends, line, strict=True)):
                out.append(tuple(tuple(p) for p in ends))
        return out

    def solids(self, elastic: Callable[[Piece, np.ndarray], np.ndarray]) -> None:
        for name, piece in self.source.pieces.items():
            lines = self.lines(piece)
            coarse = COARSE * self.size if piece.member else 1.5 * self.size
            try:
                points, quads = plane_mesh(piece.outline, piece.holes, self.size, coarse, lines,
                                           piece.openings)
            except MeshError:
                raise
            except Exception as error:
                raise MeshError(f"{name}: {error}") from error
            n, layers = len(points), self.layers
            levels = [(k / layers - 0.5) * piece.thickness for k in range(layers + 1)]
            flat = piece.origin + points @ piece.axes[:2]
            self.nodes += [flat + w * piece.normal for w in levels]
            low = np.vstack([quads + k * n for k in range(layers)]) + self.count + 1
            cells = np.hstack([low, low + n])
            far = np.tile(elastic(piece, flat[quads].mean(axis=1)), layers)
            self.plates[name] = PlateMesh(piece, self.count, points, quads, layers, cells, far)
            self.count += n * (layers + 1)
        xyz = np.vstack(self.nodes)
        for name, p in self.plates.items():
            if len(distorted_elements(xyz, p.cells)):
                raise MeshError(f"elementos distorsionados en «{name}»; usa una malla más fina")
            self.bodies[name] = _Body(xyz, p.cells)
        self.xyz = xyz

    def point(self, xyz: np.ndarray, terms: Terms) -> int:
        self.aux.append(np.asarray(xyz, dtype=float))
        self.terms.append(terms)
        return self.count + len(self.aux)

    # ------------------------------------------------------------- what joins them
    def fillets(self, sections: set[int]) -> list[Fillet]:
        out = []
        for e in self.source.edges:
            mesh, to = self.plates[e.piece], self.source.pieces[e.to]
            a, b = (mesh.piece.local(q)[:2] for q in (e.start, e.end))
            line = _on_segment(mesh.points, a, b)
            if not len(line):
                raise MeshError(f"{e.group}: la soldadura es más corta que los elementos de "
                                f"«{e.piece}»; usa una malla más fina")
            s = (mesh.points[line] - a) @ (np.subtract(b, a) / math.dist(a, b))
            ends = np.concatenate([[0.0], (s[1:] + s[:-1]) / 2, [math.dist(a, b)]])
            share = np.diff(ends)
            middle = (e.start + e.end) / 2
            normal = to.normal
            if (middle - to.origin if e.lap else mesh.piece.inward(e.index)) @ normal < 0:
                normal = -normal
            for face in e.faces or (0,):
                if face and not e.groove:
                    out.append(self.foot(e, face, line, share, s, sections, normal))
                    continue
                layers = range(mesh.layers + 1) if face == 0 else (-1 if face > 0 else 0,)
                pairs, lengths, station = [], [], []
                for layer in layers:
                    for i, share_i, s_i in zip(mesh.ids(line, layer), share, s, strict=True):
                        if int(i) in sections:
                            continue
                        p = self.xyz[i - 1]
                        reach = mesh.piece.thickness + 5.0
                        terms = _follow(self.bodies[e.to], p, reach)
                        pairs.append((int(i), self.point(p, terms)))
                        lengths.append(share_i / len(layers))
                        station.append(s_i)
                out.append(Fillet(e, face, pairs, np.array(lengths), np.array(station), normal))
        return out

    def foot(self, e: Edge, face: int, line, share, s, sections: set[int], normal) -> Fillet:
        """The rows of a fillet: points at its foot that follow the piece and those that
        follow the other one."""
        mesh = self.plates[e.piece]
        if e.lap:  # outwards from the edge
            out = np.cross(e.end - e.start, mesh.piece.normal)
            if out @ (e.start - mesh.piece.world(np.mean(mesh.piece.outline, axis=0))) < 0:
                out = -out
        else:
            out = face * mesh.piece.normal
        out = out - (out @ normal) * normal
        out /= np.linalg.norm(out)
        reach = e.size + 5.0
        pairs, lengths, station = [], [], []
        layers = np.arange(mesh.layers + 1)
        for i_at, i, share_i, s_i in zip(line, mesh.ids(line, -1 if face > 0 else 0), share, s,
                                         strict=True):
            if int(i) in sections:
                continue
            for k in FOOT:
                p = self.xyz[i - 1] + k * e.size * out
                own = _section(self.xyz, mesh.ids(np.array([i_at]), layers).ravel(), p) \
                    or _follow(self.bodies[e.piece], p, reach)
                pairs.append((self.point(p, own),
                              self.point(p, _follow(self.bodies[e.to], p, reach))))
                lengths.append(share_i / len(FOOT))
                station.append(s_i)
        return Fillet(e, face, pairs, np.array(lengths), np.array(station), normal, len(FOOT))

    def bolt_points(self, name: str, bolt: BoltLine, point: np.ndarray,
                    around: np.ndarray) -> list[int]:
        """Points that follow the nodes of a piece under the head of a bolt, in all its
        thickness: weights of least norm that reproduce any linear field. The first one is
        on the axis and the others around it, where the springs of its tension go."""
        return self.points_around(name, bolt.group, bolt.diameter, bolt.hole,
                                  HEAD * bolt.diameter, point, around)

    def points_around(self, name: str, group: str, d: float, hole: float, reach: float,
                      point: np.ndarray, around: np.ndarray) -> list[int]:
        """:meth:`bolt_points` for a head of radius ``reach``."""
        mesh = self.plates[name]
        r = np.hypot(*(mesh.points - mesh.piece.local(point)[:2]).T)
        for radius in reach * np.array([1.0, 1.25, 1.6, 2.0, 2.5]):  # the last ones, in a fast mesh
            near = np.nonzero(r <= max(radius, hole / 2 + 1e-3))[0]
            if len(near) >= 6:
                break
        else:
            raise MeshError(f"{group}: no hay nodos alrededor del perno en «{name}»")
        ids = np.concatenate([mesh.ids(near, k) for k in range(mesh.layers + 1)])
        rel = (self.xyz[ids - 1] - point) / d
        A = np.vstack([np.ones(len(ids)), rel.T])
        weights = A.T @ np.linalg.inv(A @ A.T)
        u, v = around
        out = []
        for arm in (0 * u, u, v, -u, -v):
            w = weights @ np.array([1.0, *(HEAD_ARM * arm)])
            out.append(self.point(point + HEAD_ARM * d * arm,
                                  [(int(i), float(x)) for i, x in zip(ids, w, strict=True)
                                   if abs(x) > 1e-9]))
        return out

    def bolt_planes(self) -> list[BoltPlane]:
        from openfemconex.free_joint.fem import steel_of
        from openfemconex.model import E_STEEL

        out = []
        loose = self.source.fillers()
        for bolt in self.source.bolts:
            parts = [self.source.pieces[n] for n in bolt.pieces]
            bearing = [2.4 * bolt.diameter * p.thickness * steel_of(p.grade).Fu for p in parts]
            k = E_STEEL * bolt.area / sum(p.thickness for p in parts) * (len(parts) - 1)
            ends = None
            if bolt.gap >= 0:
                far = float((parts[-1].origin - parts[0].origin) @ bolt.axis)
                k = E_STEEL * bolt.area / far
                around = parts[0].axes[:2]
                ends = [self.bolt_points(p.name, bolt, bolt.point + z * bolt.axis, around)[1:]
                        for p, z in ((parts[0], 0.0), (parts[-1], far))]
            for i, point in bolt.pairs:
                inner = [b / (2 if 0 < j < len(parts) - 1 else 1) for j, b in enumerate(bearing)]
                one, two = i, i + 1  # the pieces that bear on the bolt beyond the fillers
                while bolt.pieces[one] in loose:
                    one -= 1
                while bolt.pieces[two] in loose:
                    two += 1
                factor = filler_factor(sum(p.thickness for p in parts[one + 1:two]))
                strength = min(factor * bolt.Fnv * bolt.area, inner[one], inner[two])
                around = parts[0].axes[:2]
                a = self.bolt_points(parts[i].name, bolt, point, around)
                b = self.bolt_points(parts[i + 1].name, bolt, point, around)
                near = list(zip(a[1:], b[1:], strict=True))
                pull = near if ends is None else \
                    list(zip(*ends, strict=True)) if i == 0 else []
                out.append(BoltPlane(bolt, a[0], b[0], point, strength, k, pull, i, near,
                                     two - one, factor))
        return out

    def contacts(self, sections: set[int]) -> list[Contact]:
        from openfemconex.model import E_STEEL

        out = []
        for one, two in self.source.touching():
            a, b = self.plates[one], self.plates[two]
            slave, master = (a, b) if a.piece.area <= b.piece.area else (b, a)
            n = slave.piece.normal
            up = (master.piece.origin - slave.piece.origin) @ n > 0
            areas = slave.areas()
            ids = slave.ids(np.arange(len(slave.points)), -1 if up else 0)
            k = E_STEEL / min(slave.piece.thickness, master.piece.thickness)
            for i, area in zip(ids, areas, strict=True):
                if int(i) in sections:
                    continue
                p = self.xyz[i - 1]
                q = master.piece.local(p)[:2]
                if not master.piece.covers(q, 1e-3) or any(
                        math.hypot(q[0] - x, q[1] - y) < d / 2 - 1e-3
                        for x, y, d in master.piece.holes):
                    continue
                self.press(out, int(i), master.piece.name, -n if up else n, area, k, sections)
        for one, two, index in self.source.bearing():
            slave, master = self.plates[one], self.plates[two]
            a, b = (np.array(q) for q in slave.piece.edge(index))
            line = _on_segment(slave.points, a, b)
            s = (slave.points[line] - a) @ (b - a) / math.dist(a, b)
            ends = np.concatenate([[0.0], (s[1:] + s[:-1]) / 2, [math.dist(a, b)]])
            n, inward = master.piece.normal, slave.piece.inward(index)
            butt = abs(n @ inward) < 0.5  # edge against edge
            n = inward if butt else n if inward @ n > 0 else -n
            layers, t = slave.layers, slave.piece.thickness
            for layer in range(layers + 1):
                part = t / layers / (2 if layer in (0, layers) else 1)
                for i, share in zip(slave.ids(line, layer), np.diff(ends), strict=True):
                    p = self.xyz[i - 1]
                    if int(i) not in sections and master.piece.holds(
                            p, 1.0 if butt else 1e-3):
                        self.press(out, int(i), two, n, share * part,
                                   E_STEEL / master.piece.thickness, sections)
        return out

    def press(self, out: list[Contact], node: int, master: str, normal: np.ndarray, area: float,
              k: float, sections: set[int], block: str = "", smooth: float = 0.0) -> None:
        """Contact of a node with the point of ``master`` in front of it."""
        p = self.xyz[node - 1]
        terms = _follow(self.bodies[master], p, 5.0)
        if not any(i in sections for i, _ in terms):
            out.append(Contact(node, self.point(p, terms), normal, float(area * k), float(area),
                               block, smooth))

    # ------------------------------------------------------------- the concrete
    def concretes(self) -> list[BlockMesh]:
        out = []
        for b in self.source.blocks:
            sizes = []
            for name in b.plates:
                p = self.source.pieces[name]
                q = np.array([b.local(p.world(c))[:2] for c in p.outline])
                sizes.append(((float(q[:, 0].min()), float(q[:, 0].max())),
                              (float(q[:, 1].min()), float(q[:, 1].max()))))
            nodes, cells, held, cell = grid(b, sizes, self.count, self.size)
            self.xyz = np.vstack([self.xyz, nodes])
            self.count += len(nodes)
            if len(distorted_elements(self.xyz, cells)):
                raise MeshError(f"elementos distorsionados en «{b.name}»; usa otra malla")
            self.bodies[b.name] = _Body(self.xyz, cells)
            out.append(BlockMesh(b, cells, held, cell))
        return out

    def on_concrete(self, m: BlockMesh, sections: set[int], contacts: list[Contact]
                    ) -> list[Link]:
        """Contact, anchors, friction and lug of a concrete."""
        b, body, out = m.block, self.bodies[m.block.name], []
        k = CONTACT * modulus(b) / m.cell
        for name in b.plates:
            mesh = self.plates[name]
            near = name == b.plate
            out_of = b.axes[2] if near else -b.axes[2]
            layer = 0 if out_of @ mesh.piece.normal > 0 else -1
            for i, area in zip(mesh.ids(np.arange(len(mesh.points)), layer), mesh.areas(),
                               strict=True):
                self.press(contacts, int(i), b.name, out_of, area, k, sections, b.name, LEAK / k)
            out += self.friction(m, name, 0.0 if near else -b.total)
        turn = b.axes[:2]
        plate = self.source.pieces[b.plate]
        far = self.source.pieces[b.far] if b.far else None
        for a in b.anchors:
            at = b.world(*a.at)
            top = self.points_around(b.plate, a.group, a.diameter, a.hole, a.reach, at, turn)
            if a.kind == "through":
                assert far is not None
                low = b.world(*a.at, -b.total)
                end = self.points_around(far.name, a.group, a.diameter, a.hole, a.reach, low,
                                         turn)
            else:
                head = self.point(b.world(*a.at, b.head_level(a)),
                                  head_terms(b, a, body, m.cell))
                end = [head] * 5
            line = Link("anchor", b, b.plate, b.axes[2], at, _square(b.axes[2]),
                        tension=list(zip(end[1:], top[1:], strict=True)), anchor=a,
                        pull=pull_law(b, a, plate.thickness, far.thickness if far else 0.0))
            out.append(line)
            if not a.shear:
                continue
            line.law = shear_law(b, a, plate.thickness)
            line.a = top[0]
            line.b = self.point(at, root_terms(b, at, body, m.cell, a.diameter))
            if a.kind == "through":
                assert far is not None
                out.append(Link("anchor", b, far.name, b.axes[2], low, _square(b.axes[2]),
                                end[0], self.point(low, root_terms(b, low, body, m.cell,
                                                                   a.diameter)),
                                shear_law(b, a, far.thickness), anchor=a))
        if b.lug is not None:
            out += self.lug(m)
        return out

    def friction(self, m: BlockMesh, name: str, level: float) -> list[Link]:
        """Four links at the middles of the quarters of a plate, in the directions where neither
        the anchors nor a lug take the shear: friction is not counted together with them."""
        b, mesh = m.block, self.plates[name]
        across = _square(b.axes[2])
        for key, e in zip("uv", b.axes[:2], strict=True):
            if b.by_anchors or (b.lug is not None and b.lug.direction in (key, "both")):
                across = across - np.outer(e, e)
        if np.abs(across).max() < 1e-9:
            return []
        q = np.array([b.local(mesh.piece.world(c))[:2] for c in mesh.piece.outline])
        low, high = q.min(axis=0), q.max(axis=0)
        k, out = FRICTION * modulus(b), []
        ids = mesh.ids(np.arange(len(mesh.points)), 0)
        own = np.array([b.local(p)[:2] for p in self.xyz[ids - 1]])
        for s, t in ((0.25, 0.25), (0.75, 0.25), (0.75, 0.75), (0.25, 0.75)):
            u = low + np.array([s, t]) * (high - low)
            near = np.argsort(np.hypot(*(own - u).T))[:12]
            all_ids = np.concatenate([mesh.ids(near, k) for k in range(mesh.layers + 1)])
            at = b.world(float(u[0]), float(u[1]), level)
            out.append(Link(
                "friction", b, name, b.axes[2], at, across,
                self.point(at, mean_terms(all_ids, self.xyz[all_ids - 1], at, m.cell)),
                self.point(at, root_terms(b, at, self.bodies[b.name], m.cell, 0.0)),
                [(0.0, 0.0), (k, 1.0)]))
        return out

    def lug(self, m: BlockMesh) -> list[Link]:
        b, lug, mesh = m.block, m.block.lug, self.plates[m.block.plate]
        assert lug is not None
        at = b.world(*lug.at, -(b.grout + lug.embedment / 2))
        body, out = self.bodies[b.name], []
        half = max(lug.thickness, 2 * self.size) / 2
        for way, (hu, hv) in (("u", (half, lug.width / 2)), ("v", (lug.width / 2, half))):
            if lug.direction not in (way, "both"):
                continue

            def inside(xyz: np.ndarray, hu=hu, hv=hv, grow: float = 0.0) -> np.ndarray:
                rel = np.array([b.local(p) for p in xyz]) - [*lug.at, 0.0]
                return (np.abs(rel[:, 0]) <= hu + grow) & (np.abs(rel[:, 1]) <= hv + grow)

            ids = mesh.ids(np.arange(len(mesh.points)), 0)
            near = np.nonzero(inside(self.xyz[ids - 1], grow=self.size))[0]
            top = np.concatenate([mesh.ids(near, k) for k in range(mesh.layers + 1)])
            levels = (body.xyz - b.origin) @ b.axes[2]
            deep = (levels <= 1e-3) & (levels >= -(b.grout + lug.embedment) - 0.5 * m.cell)
            held = body.ids[deep & inside(body.xyz, grow=0.75 * m.cell)]
            e = b.axes[0 if way == "u" else 1]
            k = modulus(b) * lug.width
            out.append(Link("lug", b, b.plate, b.axes[2], at, np.outer(e, e),
                            self.point(at, mean_terms(top, self.xyz[top - 1], at, m.cell)),
                            self.point(at, mean_terms(held, self.xyz[held - 1], at, m.cell)),
                            [(0.0, 0.0), (k, 1.0)]))
        return out

    def end_sections(self) -> list[EndSection]:
        out = []
        for e in self.source.ends:
            x = self.source.joint.member(e.member).axes()[0]
            ids = [np.unique(p.cells) for p in self.plates.values() if p.piece.member == e.member]
            nodes = np.concatenate(ids)
            nodes = nodes[np.abs((self.xyz[nodes - 1] - e.point) @ x) < 1e-3]
            if not len(nodes):
                raise MeshError(f"el corte alcanza el extremo de la barra «{e.member}»")
            out.append(EndSection(e.member, e.sign, e.point, nodes))
        return out


def _square(n: np.ndarray) -> np.ndarray:
    """The part of a vector square to ``n``."""
    return np.eye(3) - np.outer(n, n)


def _far(source: Resolved) -> Callable[[Piece, np.ndarray], np.ndarray]:
    """Cells of a member farther than its depth from anything that joins it."""
    near: dict[str, list[np.ndarray]] = {}
    for e in source.edges:
        if e.group.endswith(".rolled"):
            continue
        for name in (e.piece, e.to):
            near.setdefault(source.pieces[name].member, []).extend((e.start, e.end))
    for b in source.bolts:
        for name in b.pieces:
            near.setdefault(source.pieces[name].member, []).append(b.point)
    for c in source.blocks:
        for name in c.plates:
            near.setdefault(source.pieces[name].member, []).append(c.origin)

    def far(piece: Piece, centres: np.ndarray) -> np.ndarray:
        if not piece.member:
            return np.zeros(len(centres), dtype=bool)
        x = source.joint.member(piece.member).axes()[0]
        s = np.array([p @ x for p in near.get(piece.member, ())])
        if not len(s):
            return np.ones(len(centres), dtype=bool)
        depth = shape_of(source.joint.member(piece.member)).depth
        t = centres @ x
        return (t < s.min() - depth) | (t > s.max() + depth)

    return far


def build(source: Resolved, size: float = 0.0, layers: int = LAYERS) -> FreeMesh:
    b = _Builder(source, size or SIZE, layers)
    b.solids(_far(source))
    blocks = b.concretes()
    ends = b.end_sections()
    sections = {int(i) for e in ends for i in e.nodes}
    fillets, planes, contacts = b.fillets(sections), b.bolt_planes(), b.contacts(sections)
    links = [q for m in blocks for q in b.on_concrete(m, sections, contacts)]
    ties = [(b.count + k, terms) for k, terms in enumerate(b.terms, start=1)]
    nodes = np.vstack([b.xyz, *b.aux]) if b.aux else b.xyz
    return FreeMesh(source, b.size, nodes, b.count, b.plates, ties, fillets, planes, contacts,
                    ends, blocks, links)
