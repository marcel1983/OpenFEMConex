# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Mesh of the CalculiX model of the braces at a beam-column joint (:mod:`.ar_fem`).

Every part is made of hexahedra (C3D8I) and meshed on its own: the column segment, the
beam segment, the gussets (quadrilaterals of Gmsh in their plane, two layers), the plates
or double angles and the end of each brace (the slotted tube, or the angles). A beam with
CJP flanges has its web plate, its access holes and, at a column web, the plates between
the column flanges that take its flanges. The meshes
do not match where the parts meet. They are joined through *auxiliary points*, whose
displacement is a linear combination of the nodes of one part (``*EQUATION``):

* a weld ties each node of the welded edge to the point of the other part in front of it,
  with the shape functions of the element that holds the point;
* a bolt takes one point per joined part, on the faying surface, that follows the mean
  motion of the nodes around the hole in all the thickness (weights of least norm that
  reproduce any linear field, so forces and moments are transmitted exactly);
* a contact ties each node of a plate or leg to the point of the face it bears on.

Axes: x along the beam away from the column, y across and z up, from the point where the
axes of the beam and the column cross (as in :mod:`.ar_scene`). Units: N, mm.

An **HSS column** is a tube with square corners and two layers in its walls. A gusset or
plate that goes through it is one part from its free edge to behind the back wall; the
walls have a slot where it crosses them and only the fillets of its two faces, at the outer
side of each wall, join them. When the column ends near the joint the tube ends there too,
open, and is held at its lower end.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from openconex.connections.bracing.brace import (
    Brace,
    BraceKind,
    Frame,
    frame_of,
    gusset_polygon,
    joint_of,
    reinforcement_layout,
    steel_grade,
    welded_edges,
    whitmore,
)
from openconex.connections.bracing.corner import (
    BeamColumnBrace,
    GussetAngles,
    GussetShear,
    GussetWeld,
    placed_brace,
)
from openconex.connections.moment.fr_moment import MomentConnection
from openconex.connections.shear.check import ShearConnection, ShearType
from openconex.core.materials import ELECTRODES

from openfemconex import bracing_hss
from openfemconex.ar_w_mesh import build_w
from openfemconex.holes import HEAD, Hole, hole_diameter, open_holes
from openfemconex.mesh import MeshError, _polygon_quads, distorted_elements
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_tab_fem import K_CLAMP, _graded, _Grid, _lines
from openfemconex.wm_fem import WEB_GAP, _hole, _merge, _steel

__all__ = ["ARModel", "Bolt", "Part", "Weld", "build_model", "imperfection"]

SIZE = 12.0
"""Default element size of the gussets and plates [mm]."""
FAST_SIZE = 20.0
SLOT_CLEARANCE = 10.0
"""From the edge of the gusset to the end of the slot of the tube [mm]."""
IMPERFECTION_RATIO = 1 / 200
"""Out-of-plane bow of a gusset over its unsupported length (EN 1993-1-5 Annex C, an
equivalent imperfection that includes the residual stresses)."""
IMPERFECTION_MIN = 2.0
"""Least bow of a gusset, adopted by the program [mm]."""
WALL_REACH = 12.0
"""How far the edge of a slot may be from the plate that crosses it: their lines are fitted
to those of the other plates [mm]."""
ON_BRACE = ("brace", "lap", "web_part", "claw")
"""Kinds of the parts that move with the end of a brace in the initial bow of its gusset."""
Point = tuple[float, float, float]
Terms = list[tuple[int, float]]


# ------------------------------------------------------------------------- the model
@dataclass
class Part:
    name: str
    cells: np.ndarray
    """(n, 8) node ids, from 1."""
    steel: Steel
    kind: str
    """``column``, ``beam``, ``gusset``, ``link`` (plates and angles), ``lap`` (plate in the
    slot of a bolted HSS), ``web_part`` or ``claw`` (parts of a W shape), ``stiffener`` or
    ``brace``."""
    elastic: np.ndarray
    """Cells far from the joint, kept elastic."""
    role: str = ""


@dataclass
class Bolt:
    """One shear plane of a bolt: the two parts it joins at the faying surface."""

    group: str
    """``<role>.link``, ``<role>.brace``, ``<role>.support``, ``<role>.beam_link`` and
    ``<role>.beam_support`` (angles on the beam flange), ``beam.link`` or
    ``beam.support``."""
    number: int
    """Bolt of the group (a bolt in double shear has two planes)."""
    axis: int
    """Direction of the bolt: 0 (x), 1 (y) or 2 (z)."""
    a: int
    """Auxiliary node of the plate, leg or brace."""
    b: int
    """Auxiliary node of the gusset, beam web or column flange."""
    r_ult: float
    """Nominal strength of the plane: shear, or bearing on either part [N]."""
    k_axial: float
    point: Point
    d: float
    Fnt: float
    Fnv: float
    sense: float = 1.0
    """Sign along ``axis`` of the direction from ``b`` to ``a``: the bolt is in tension when
    ``a`` moves that way."""
    frame: np.ndarray | None = None
    """Rows: two directions across an inclined bolt and that of the bolt, which goes along
    the row ``axis``; None when it is parallel to an axis of the model."""

    @property
    def directions(self) -> np.ndarray:
        return np.eye(3) if self.frame is None else self.frame


@dataclass
class Weld:
    """Fillets of one welded edge: pairs of (node of the edge, auxiliary node)."""

    group: str
    """``<role>.beam``, ``<role>.column``, ``<role>.link``, ``<role>.column_back`` and
    ``beam.link_back`` (to the back wall of a tube), ``<role>.stiffener`` (to the web),
    ``<role>.stiffener_flange``, ``beam.link``, ``beam.plate``
    (plates between the column flanges), ``<role>.brace`` or ``beam.cjp`` (the beam flanges,
    as strong as they are: not checked)."""
    pairs: list[tuple[int, int]]
    station: np.ndarray
    """Station of each pair along the weld."""
    face: np.ndarray
    """Share of each pair that goes to the fillet of the first face (the rest goes to
    that of the second face)."""
    position: np.ndarray
    """Position of each station along the weld [mm]."""
    lengths: np.ndarray
    along: np.ndarray
    """Unit vector along the weld."""
    size: float
    FEXX: float
    mean: bool = False
    """The weld is checked with its mean force (the welds along the slot of a tube),
    not with the linear distribution along its length."""
    line: int = 0
    """Weld of its group (the four of a slotted tube)."""
    plastic: bool = False
    """Weld of a plate along a tube: checked with a plastic distribution of the force and
    the couple of the line."""


@dataclass(kw_only=True)
class JointModel:
    """What the models of the joints of braces have in common (also :mod:`.ch_mesh`)."""

    nodes: np.ndarray
    """Mesh nodes with the initial bow, then the auxiliary nodes (``mesh_nodes`` on)."""
    mesh_nodes: int
    parts: list[Part]
    equations: list[tuple[int, Terms]]
    """Auxiliary node = Σ weight × node."""
    bolts: list[Bolt]
    welds: list[Weld]
    contacts: list[tuple[int, int, int | Point, int, float, float]]
    """(node, auxiliary node of the face, axis, sign of the outward normal of the face,
    stiffness [N/mm], area [mm²]). The axis of an inclined face is a unit vector."""
    brace_ends: dict[str, np.ndarray]
    brace_points: dict[str, Point]
    """Centroid of the end section of each brace, where its force is applied."""
    brace_axes: dict[str, tuple[float, float]]
    """(x, z) of the unit vector along each brace, away from the joint."""
    brace_lengths: dict[str, float]
    """From the start of the brace joint to the end of its segment [mm]."""
    size: float
    bow: dict[str, float] = field(default_factory=dict)
    """Initial out-of-plane bow at the end of each brace [mm]."""
    turn: tuple[float, float, float] = (1.0, 1.0, 1.0)
    """Signs that take the axes of the model to those of the pictures of its results."""

    def part(self, name: str) -> Part:
        return next(p for p in self.parts if p.name == name)


@dataclass(kw_only=True)
class ARModel(JointModel):
    column_ends: tuple[np.ndarray, np.ndarray]
    beam_end: np.ndarray
    beam_x: float
    column_line: tuple[np.ndarray, np.ndarray]
    """Nodes of the back flange of the column at the level of the top and bottom of the
    beam: the rotation of the column."""
    column_axis: np.ndarray
    """Nodes of the column web at the level of the beam axis."""
    wall: dict[str, list[tuple[np.ndarray, np.ndarray, float]]] = field(default_factory=dict)
    """HSS column: by plate (``upper``, ``lower``, ``beam``), at each level of the mesh along
    its edge, the nodes of the wall next to the plate, those of the side walls and the sign
    of the outward normal of the wall."""
    free_top: list[tuple[int, float]] = field(default_factory=list)
    """HSS column that ends near the joint: nodes of its open end and their share of its
    area. Its lower end is then fixed."""
    web_fixed: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=int))
    """Nodes of the middle of the column web that do not move along x: a matching
    connection on the other side balances the force."""


# ------------------------------------------------------------------------- shape functions
_XI = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], dtype=float)


def _shape(xi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(N (k, 8), dN (k, 8, 3)) of the trilinear hexahedron at ``xi`` (k, 3)."""
    f = 1 + xi[:, None, :] * _XI
    n = f.prod(axis=2) / 8
    dn = np.stack([_XI[:, 0] * f[:, :, 1] * f[:, :, 2], _XI[:, 1] * f[:, :, 0] * f[:, :, 2],
                   _XI[:, 2] * f[:, :, 0] * f[:, :, 1]], axis=2) / 8
    return n, dn


def _natural(p: np.ndarray, corners: np.ndarray) -> np.ndarray:
    """Natural coordinates of ``p`` in each hexahedron of ``corners`` (k, 8, 3)."""
    xi = np.zeros((len(corners), 3))
    for _ in range(12):
        n, dn = _shape(xi)
        r = p - np.einsum("ki,kij->kj", n, corners)
        jac = np.einsum("kia,kij->kja", dn, corners)
        step = np.linalg.solve(jac, r[:, :, None])[:, :, 0]
        xi = np.clip(xi + step, -6, 6)
        if np.abs(step).max() < 1e-10:
            break
    return xi


class _Body:
    """A meshed part that can follow points of its surface."""

    def __init__(self, coords: np.ndarray, cells: np.ndarray) -> None:
        self.cells = cells
        self.corners = coords[cells - 1]
        self.lo = self.corners.min(axis=1)
        self.hi = self.corners.max(axis=1)
        self.ids = np.unique(cells)
        self.xyz = coords[self.ids - 1]

    def at(self, point: Iterable[float], reach: float = 4.0) -> Terms:
        """Weights of the element that holds ``point`` (extrapolated when the point is
        off the part by less than ``reach``, as at the root of a gap)."""
        p = np.asarray(tuple(point), dtype=float)
        near = np.nonzero(((self.lo - reach) <= p).all(axis=1)
                          & (p <= (self.hi + reach)).all(axis=1))[0]
        if not len(near):
            raise MeshError(f"no element next to the point {p.round(1)}")
        xi = _natural(p, self.corners[near])
        best = int(np.argmin(np.abs(xi).max(axis=1)))
        n = _shape(xi[best:best + 1])[0][0]
        return [(int(i), float(w)) for i, w in zip(self.cells[near[best]], n, strict=True)
                if abs(w) > 1e-9]

    def around(self, point: Iterable[float], axis: int, d: float,
               frame: np.ndarray | None = None, depth: float = 80.0) -> Terms:
        """Weights of the nodes around a hole of a bolt along ``axis`` through ``point``:
        under its head, in all the thickness. They reproduce any linear field at ``point``.
        ``frame``: that of an inclined bolt; ``depth``: how far along the bolt."""
        p = np.asarray(tuple(point), dtype=float)
        rel = self.xyz - p if frame is None else (self.xyz - p) @ frame.T
        plane = [k for k in range(3) if k != axis]
        dist = np.hypot(*rel[:, plane].T)
        thick = np.abs(rel[:, axis]) < depth
        for r in HEAD * d * np.array([1.0, 1.25, 1.6, 2.0, 2.5, 3.5]):
            sel = np.nonzero((dist <= r) & thick)[0]
            if len(sel) < 8:
                continue
            A = np.vstack([np.ones(len(sel)), rel[sel].T / d])
            if np.linalg.matrix_rank(A, tol=1e-3) < 4:
                continue
            w = A.T @ np.linalg.solve(A @ A.T, np.array([1.0, 0.0, 0.0, 0.0]))
            return [(int(i), float(v)) for i, v in zip(self.ids[sel], w, strict=True)
                    if abs(v) > 1e-9]
        raise MeshError(f"no nodes around the bolt at {p.round(1)}")


# ------------------------------------------------------------------------- the parts
@dataclass(frozen=True)
class _Bore:
    """The hole of a bolt in one part."""

    point: Point
    axis: int
    d: float
    frame: np.ndarray | None
    depth: float

    def local(self, xyz: np.ndarray) -> np.ndarray:
        """From ``point``, with the bolt along ``axis``."""
        rel = np.asarray(xyz, float) - np.asarray(self.point)
        return rel if self.frame is None else rel @ self.frame.T

    def same(self, other: _Bore) -> bool:
        """Whether both go through the same ply along the same line."""
        if self.axis != other.axis:
            return False
        rel = np.abs(self.local(np.asarray(other.point)))
        return np.delete(rel, self.axis).max() < 1.0 and rel[self.axis] < self.depth


class _Builder:
    """The mesh as it grows. The parts are meshed before the bolts that go through them are known,
    so :func:`holed` builds the model twice: the first time (``bores`` is None) only to know them.
    """

    def __init__(self, size: float, bores: dict[str, list[_Bore]] | None = None) -> None:
        self.size = size
        self.sketch = bores is None
        self.bores: dict[str, list[_Bore]] = bores or {}
        self.nodes: list[Point] = []
        self.parts: list[Part] = []
        self.bodies: dict[str, _Body] = {}
        self.pending: list[Terms] = []
        self.aux: list[Point] = []
        self.bolts: list[Bolt] = []
        self.welds: list[Weld] = []
        self.contacts: list = []

    def add(self, name: str, cells, steel: Steel, kind: str, far=None, role: str = "") -> _Body:
        cells = np.asarray(cells, dtype=int)
        xyz = np.asarray(self.nodes)
        bad = distorted_elements(xyz, cells)
        cells[bad] = np.hstack([cells[bad][:, 4:], cells[bad][:, :4]])
        if len(distorted_elements(xyz, cells)):
            raise MeshError(f"distorted elements in {name}; use a smaller mesh size")
        if not self.sketch and kind not in ("gusset", "concrete"):  # the gusset has its holes
            cells = self._cut(name, cells)
            xyz = np.asarray(self.nodes)
        center = xyz[cells - 1].mean(axis=1)
        elastic = np.zeros(len(cells), bool) if far is None else np.asarray(
            [far(*c) for c in center], dtype=bool)
        self.parts.append(Part(name, cells, steel, kind, elastic, role))
        self.bodies[name] = _Body(xyz, cells)
        return self.bodies[name]

    def _cut(self, name: str, cells: np.ndarray) -> np.ndarray:
        """Opens the holes of a part (and of the plates that reinforce it, which share its
        nodes) and returns its elements."""
        plates = f"{name}.plates"
        done: list[_Bore] = []
        for bore in self.bores.get(name, []):
            if any(bore.same(other) for other in done):  # a bolt in double shear
                continue
            done.append(bore)
            both = [cells, self.part(plates).cells] if plates in self.bodies else [cells]
            every = np.vstack(both)
            xyz = bore.local(np.asarray(self.nodes))
            turn = _grid_turn(xyz, every, bore)
            xyz = xyz @ turn.T
            centre = xyz[every - 1].mean(axis=1)
            plane = [k for k in range(3) if k != bore.axis]
            D = hole_diameter(bore.d)
            inside = (np.abs(centre[:, plane]) < D / 2).all(axis=1) \
                & (np.abs(centre[:, bore.axis]) < bore.depth)
            if not inside.any():
                raise MeshError(f"no elements in the hole of a bolt of {name}")
            keep, _ = open_holes(xyz, {name: every}, [Hole(
                name, np.unique(every[inside]), (0.0, 0.0, 0.0), bore.axis, bore.d, D)])
            back = xyz @ turn
            back = (back if bore.frame is None else back @ bore.frame) + np.asarray(bore.point)
            for i in np.unique(every[inside]):
                self.nodes[i - 1] = tuple(float(v) for v in back[i - 1])
            n = len(cells)
            cells = cells[keep[name][:n]]
            if len(both) > 1:
                part = self.part(plates)
                part.cells, part.elastic = part.cells[keep[name][n:]], part.elastic[keep[name][n:]]
                self.bodies[plates] = _Body(np.asarray(self.nodes), part.cells)
        return cells

    def part(self, name: str) -> Part:
        return next(p for p in self.parts if p.name == name)

    def rims(self, name: str, axis: int) -> list[float]:
        """Mesh lines across ``axis`` at the edges and the middle of the holes of a part."""
        return [bore.point[axis] + k * hole_diameter(bore.d) / 2
                for bore in self.bores.get(name, []) if not self.sketch for k in (-1, 0, 1)]

    def _over_hole(self, name: str, point: Point) -> bool:
        """Whether the point is well inside a hole of the part, where nothing bears on it."""
        for bore in self.bores.get(name, []) if not self.sketch else []:
            rel = np.abs(bore.local(np.asarray(point)))
            if rel[bore.axis] < bore.depth and np.hypot(
                    *np.delete(rel, bore.axis)) < 0.45 * hole_diameter(bore.d):
                return True
        return False

    def openings(self, name: str, local) -> list[tuple[float, float, float]]:
        """Holes (u, w, diameter) of a gusset, once each; ``local(x, z)`` gives (u, w)."""
        out: dict[tuple[float, float], tuple[float, float, float]] = {}
        for bore in self.bores.get(name, []):
            u, w = local(bore.point[0], bore.point[2])
            out.setdefault((round(u, 1), round(w, 1)), (u, w, hole_diameter(bore.d)))
        return list(out.values())

    def point(self, xyz: Iterable[float], terms: Terms) -> int:
        """Auxiliary node; its final number is set when the mesh is complete."""
        self.aux.append(tuple(float(v) for v in xyz))
        self.pending.append(terms)
        return -len(self.aux)

    def select(self, name: str, test) -> np.ndarray:
        body = self.bodies[name]
        return body.ids[np.asarray([bool(test(*p)) for p in body.xyz])]

    def bolt(self, group: str, number: int, axis: int, point: Point, spec, a: str, b: str,
             r_ult: float, k_axial: float, sense: float = 1.0,
             frame: np.ndarray | None = None, depth: float = 80.0,
             through: tuple[str, ...] = ()) -> None:
        """``through``: other parts with a hole for the bolt, welded to ``a`` or ``b``."""
        from openconex.core.materials import BOLTS

        d = spec.diameter
        if self.sketch:
            for name in (a, b, *through):
                self.bores.setdefault(name, []).append(_Bore(point, axis, d, frame, depth))
        ia = self.point(point, self.bodies[a].around(point, axis, d, frame, depth))
        ib = self.point(point, self.bodies[b].around(point, axis, d, frame, depth))
        self.bolts.append(Bolt(group, number, axis, ia, ib, r_ult, k_axial, point, d,
                               BOLTS[spec.grade].Fnt, spec.Fnv, sense, frame))

    def weld(self, group: str, ids: np.ndarray, along: np.ndarray, other, target,
             face, size: float, FEXX: float, *, mean: bool = False, line: int = 0,
             reach: float = 4.0, plastic: bool = False) -> None:
        """Tie the nodes ``ids`` to the part ``other`` (a name, or a function of the node
        that gives it) at ``target(x, y, z)``."""
        xyz = np.asarray([self.nodes[i - 1] for i in ids])
        s = xyz @ along
        order = np.argsort(s)
        jump = np.concatenate([[0], np.cumsum(np.diff(s[order]) > 0.05)])
        station = np.empty(len(s), dtype=int)
        station[order] = jump
        keys = np.array([s[station == k].mean() for k in range(jump[-1] + 1)])
        ends = np.concatenate([[keys[0]], (keys[1:] + keys[:-1]) / 2, [keys[-1]]])
        lengths = np.diff(ends)
        pairs = []
        for i, p in zip(ids, xyz, strict=True):
            # the auxiliary node sits on the node, tied to the element of the other part
            # by the shape functions there: the gap between both adds no moment
            body = self.bodies[other(*p) if callable(other) else other]
            terms = [(int(i), 1.0)] if self.sketch else body.at(target(*p), reach)
            pairs.append((int(i), self.point(p, terms)))
        self.welds.append(Weld(group, pairs, station, np.asarray([face(*p) for p in xyz]),
                               keys, lengths, along, size, FEXX, mean, line, plastic))

    def contact(self, slave: str, on_face, axis: int | Point, sign: int, master: str, inside,
                stiffness: float, reach: float = 4.0) -> None:
        """Gaps between the nodes of ``slave`` on a face and the part ``master``. ``sign``:
        direction from the master to the slave along ``axis``."""
        body = self.bodies[slave]
        cells = body.cells
        flag = np.zeros(len(self.nodes) + 1, bool)
        ids = self.select(slave, on_face)
        flag[ids] = True
        area = np.zeros(len(self.nodes) + 1)
        xyz = np.asarray(self.nodes)
        for local in ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6),
                      (3, 0, 4, 7)):
            q = cells[:, local]
            q = q[flag[q].all(axis=1)]
            if not len(q):
                continue
            p = xyz[q - 1]
            a = 0.5 * np.linalg.norm(np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1]), axis=1)
            for k in range(4):
                np.add.at(area, q[:, k], a / 4)
        for i in ids:
            p = self.nodes[i - 1]
            if area[i] > 0 and inside(*p) and not self._over_hole(master, p):
                aux = self.point(p, [(int(i), 1.0)] if self.sketch
                                 else self.bodies[master].at(p, reach))
                self.contacts.append((int(i), aux, axis, sign, float(area[i] * stiffness),
                                      float(area[i])))


def pierced(poly, size: float, holes) -> tuple[np.ndarray, np.ndarray]:
    """All-quad mesh of a gusset (points (n, 2), quads (m, 4)) with its round ``holes``
    (u, w, diameter). When an element is folded it tries again with a slightly smaller size."""
    from openfemconex.free_joint.mesh import plane_mesh

    if not holes:
        return _polygon_quads(poly, size)
    for factor in (1.0, 0.95, 0.9, 0.85, 0.8, 0.7):
        uw, quads = plane_mesh(poly, holes, factor * size, factor * size, ())
        p = uw[quads]
        a, b = np.roll(p, -1, axis=1) - p, np.roll(p, 1, axis=1) - p
        if (a[:, :, 0] * b[:, :, 1] - a[:, :, 1] * b[:, :, 0]).min() > 0:
            break
    return uw, quads


def _grid_turn(xyz: np.ndarray, cells: np.ndarray, bore: _Bore) -> np.ndarray:
    """Rows: the directions of the grid lines of a part around a bolt, in the axes of the bolt
    (``xyz``: coordinates in them)."""
    centre = xyz[cells - 1].mean(axis=1)
    c = cells[int(np.argmin((centre**2).sum(axis=1)))]
    edges = xyz[c[[1, 3, 4]] - 1] - xyz[c[0] - 1]
    edges /= np.linalg.norm(edges, axis=1)[:, None]
    u = edges[int(np.argmin(np.abs(edges[:, bore.axis])))]
    u = np.where(np.arange(3) == bore.axis, 0.0, u)
    u /= np.linalg.norm(u)
    n = np.eye(3)[bore.axis]
    out = np.empty((3, 3))
    i, j = (bore.axis + 1) % 3, (bore.axis + 2) % 3
    out[bore.axis], out[i], out[j] = n, u, np.cross(n, u)
    if bore.frame is not None and np.linalg.det(bore.frame) < 0:  # keep the cells right-handed
        out[j] = -out[j]
    return out


def holed(size: float, model):
    """``model(builder)`` with the holes of its bolts, that a first pass finds."""
    first = _Builder(size)
    model(first)
    return model(_Builder(size, first.bores))


def _span(keys, size: float) -> list[float]:
    keys = _merge(keys, size, (min(keys), max(keys)))
    return _lines(keys, keys[0], keys[-1], size)


def _layers(a: float, b: float, n: int) -> list[float]:
    return [a + (b - a) * i / n for i in range(n + 1)]


def _w_section(s, h: float, across: list[float], back: int = 2,
               inner: tuple[float, ...] | list[float] = ()):
    """(depth lines, width lines) of a W section centred at the origin, with two layers in
    its flange on the positive side and ``back`` in the other; ``inner``: lines of the web."""
    d, tf, tw, bf = s.d, s.tf, s.tw, s.bf
    depth = (_layers(-d / 2, -d / 2 + tf, back)[:-1]
             + _lines(_merge(inner, h), -d / 2 + tf, d / 2 - tf, 2.4 * h)
             + _layers(d / 2 - tf, d / 2, 2)[1:])
    keys = [-bf / 2, bf / 2, -tw / 2, tw / 2]
    width = _merge([v for v in across if abs(v) < bf / 2], h, keys)
    return depth, _lines(width, -bf / 2, bf / 2, 2.2 * h)


def _in_section(s, depth: float, width: float) -> bool:
    return abs(depth) > s.d / 2 - s.tf or abs(width) < s.tw / 2


def _refined(keys: list[float], lo: float, hi: float, near: tuple[float, float],
             size: float) -> list[float]:
    """Lines through ``keys`` of ``size`` within ``near``, growing towards the ends."""
    a, b = near
    mid = _lines(_merge([k for k in keys if a < k < b], size, (a, b)), a, b, size)
    before = [] if a - lo < 1.0 else [-v for v in _graded(-a, -lo, 1.3 * size, 1.3,
                                                          6 * size)][::-1]
    after = [] if hi - b < 1.0 else _graded(b, hi, 1.3 * size, 1.3, 6 * size)
    return before + mid + after


def _link_info(link: ShearConnection) -> tuple[Any, bool, list[float], float]:
    """(element, double angle, bolt lines from the column face, edge beyond the last)."""
    el: Any = link.element
    if link.type is ShearType.DOUBLE_ANGLE:
        return el, True, [link.beam_bolt_line], el.leh_beam
    n, gage = getattr(el, "lines", 1), getattr(el, "gage", 0.0)
    return el, False, [el.a + i * gage for i in range(n)], el.leh


def _support(conn: BeamColumnBrace) -> tuple[float, float]:
    """(thickness, half width) of the face of the column that takes the joint."""
    s = conn.column
    return (s.tw, s.d / 2 - s.tf) if conn.on_web else (s.tf, s.bf / 2)


def _bearing(bolt, t: float, Fu: float) -> float:
    return 2.4 * bolt.diameter * t * Fu


def _build_link(b: _Builder, conn: BeamColumnBrace, link: ShearConnection, name: str,
                web: str, web_t: float, web_Fu: float, z0: float, inside, FEXX: float) -> None:
    """Single plate or double angles between the column face and the part ``web`` (a
    gusset or the beam), with their welds, bolts and contacts."""
    el, double, lines, edge = _link_info(link)
    h, ec, z1 = b.size, conn.ec, z0 + el.length
    t, bolt, d = el.thickness, el.bolt, hole_diameter(el.bolt.diameter)
    zb = [z0 + el.lev + i * el.spacing for i in range(el.rows)]
    zs = _span([z0, z1, *[z + s * d / 2 for z in zb for s in (-1, 0, 1)]], 1.2 * h)
    xb = [ec + v for v in lines]
    x1 = xb[-1] + edge
    k_c = E_STEEL / t
    support, reach = _support(conn)
    Fu, col = getattr(el, "angle_Fu", 0.0) or getattr(el, "plate_Fu", 0.0), conn.column
    Fy = getattr(el, "angle_Fy", 0.0) or getattr(el, "plate_Fy", 0.0)
    shear = bolt.Fnv * bolt.area
    names = []
    if not double:
        grid = _Grid(b.nodes, 0)
        xs = _span([ec, x1, *[x + s * d / 2 for x in xb for s in (-1, 0, 1)]], 1.2 * h)
        through = getattr(el, "through", False)
        if through:
            xs = _behind(ec, h)[:-1] + xs
        y0 = -web_t / 2
        grid.fill(xs, _layers(y0 - t, y0, 2), zs, lambda *_: True)
        b.add(f"{name}.link", grid.cells, Steel(Fy, Fu), "link", role=name)
        names.append((f"{name}.link", -1.0))
        for tail, x_w in (("", ec), ("_back", -ec))[:1 + through]:
            edge_ids = b.select(f"{name}.link", lambda x, y, z, x_w=x_w: abs(x - x_w) < 1e-3
                                and not (through and abs(y - y0 + t / 2) < 0.4 * t))
            b.weld(f"{name}.link{tail}", edge_ids, np.array([0.0, 0.0, 1.0]), "column",
                   lambda x, y, z: (x, y, z), lambda x, y, z: (y - y0 + t) / t, el.weld, FEXX,
                   reach=WALL_REACH if through else 4.0, plastic=getattr(conn, "on_hss", False))
        r_ult = min(shear, _bearing(bolt, t, Fu), _bearing(bolt, web_t, web_Fu))
    else:
        r_ult = min(shear, _bearing(bolt, t, Fu), _bearing(bolt, web_t, web_Fu) / 2)
        g = link.gage / 2
        xs, ys = _angle_lines(link, web_t, h)
        for k, s in enumerate((1.0, -1.0)):
            grid = _Grid(b.nodes, 0)
            grid.fill([ec + v for v in xs], sorted(s * y for y in ys), zs,
                      lambda x, y, z: x < ec + t or abs(y) < web_t / 2 + t)
            part = f"{name}.link{k + 1}"
            b.add(part, grid.cells, Steel(Fy, Fu), "link", role=name)
            names.append((part, s))
            grip = t + support
            k_t = E_STEEL * bolt.area / grip
            r_col = min(shear, _bearing(bolt, t, Fu),
                        _bearing(bolt, support, col.material.Fu))
            for i, z in enumerate(zb):
                b.bolt(f"{name}.support", i + k * el.rows, 0, (ec, s * g, z), bolt, part,
                       "column", r_col, k_t)
            b.contact(part, lambda x, y, z: abs(x - ec) < 1e-3, 0, 1, "column",
                      lambda x, y, z: abs(y) <= reach + 1e-6, k_c)
    for part, s in names:
        y = s * web_t / 2
        for i, (x, z) in enumerate((x, z) for x in xb for z in zb):
            b.bolt(f"{name}.link", i, 1, (x, y, z), bolt, part, web, r_ult, K_CLAMP)
        b.contact(part, lambda x, yy, z, y=y: abs(yy - y) < 1e-3, 1, int(s), web, inside, k_c)


def _behind(ec: float, h: float) -> list[float]:
    """Lines of a through plate from its end, behind the back wall, to the loaded face."""
    return _lines([-ec], -ec - bracing_hss.THROUGH_END, ec, 1.6 * h)


def _angle_lines(link: ShearConnection, web_t: float, h: float
                 ) -> tuple[list[float], list[float]]:
    """Mesh lines of one angle of a pair: from the face of the support, and from the middle
    of the connected web (positive side)."""
    el: Any = link.element
    t, d, half, g = el.thickness, hole_diameter(el.bolt.diameter), web_t / 2, link.gage / 2
    x = link.beam_bolt_line
    out = _layers(0.0, t, 2)[:-1] + _span([t, x + el.leh_beam, x - d / 2, x, x + d / 2], 1.2 * h)
    ys = _layers(half, half + t, 2)[:-1] + _span(
        [half + t, half + link.outstanding_leg, g - d / 2, g, g + d / 2], 1.2 * h)
    return out, ys


def flange_bolt_keys(angles: GussetAngles, origin: float) -> tuple[list[float], list[float]]:
    """Mesh lines of the beam at the bolts of the angles on its flange: along the beam and
    across it."""
    el: Any = angles.connection.element
    d, g = hole_diameter(el.bolt.diameter), angles.connection.gage / 2
    return ([origin + angles.start + el.lev + i * el.spacing + k * d / 2
             for i in range(el.rows) for k in (-1, 0, 1)],
            [k * (g + j * d / 2) for k in (-1, 1) for j in (-1, 0, 1)])


def _build_beam_angles(b: _Builder, conn, p: _Placed, angles: GussetAngles, inside,
                       origin: float, x0: float) -> None:
    """Double angles between the beam flange and the gusset, with bolts and contacts.
    ``origin``: x from which their ``start`` is measured; ``x0``: start of the beam."""
    link, beam = angles.connection, conn.beam
    el: Any = link.element
    g = p.brace.gusset
    h, t, bolt, d = b.size, el.thickness, el.bolt, hole_diameter(el.bolt.diameter)
    gus = steel_grade(g.grade, conn.library)
    xa = origin + angles.start
    role = p.gusset.removesuffix(".gusset")
    xb = [xa + el.lev + i * el.spacing for i in range(el.rows)]
    xs = _span([xa, xa + el.length, *[x + s * d / 2 for x in xb for s in (-1, 0, 1)]], 1.2 * h)
    up, ys = _angle_lines(link, g.thickness, h)
    face = p.sign * beam.d / 2
    zs = sorted(face + p.sign * v for v in up)
    shear = bolt.Fnv * bolt.area
    r_web = min(shear, _bearing(bolt, t, el.angle_Fu),
                _bearing(bolt, g.thickness, gus.Fu) / 2)
    r_beam = min(shear, _bearing(bolt, t, el.angle_Fu),
                 _bearing(bolt, beam.tf, beam.material.Fu))
    k_t = E_STEEL * bolt.area / (t + beam.tf)
    for k, s in enumerate((1.0, -1.0)):
        grid = _Grid(b.nodes, 0)
        grid.fill(xs, sorted(s * y for y in ys), zs,
                  lambda x, y, z: abs(z - face) < t or abs(y) < g.thickness / 2 + t)
        part = f"{role}.beam_link{k + 1}"
        b.add(part, grid.cells, Steel(el.angle_Fy, el.angle_Fu), "link", role=role)
        for i, x in enumerate(xb):
            b.bolt(f"{role}.beam_support", i + k * el.rows, 2, (x, s * link.gage / 2, face),
                   bolt, part, "beam", r_beam, k_t, p.sign)
            b.bolt(f"{role}.beam_link", i, 1,
                   (x, s * g.thickness / 2, face + p.sign * link.beam_bolt_line), bolt, part,
                   p.gusset, r_web, K_CLAMP)
        b.contact(part, lambda x, y, z: abs(z - face) < 1e-3, 2, int(p.sign), "beam",
                  lambda x, y, z: x >= x0 - 1e-6 and abs(y) <= beam.bf / 2 + 1e-6, E_STEEL / t)
        b.contact(part, lambda x, y, z, y0=s * g.thickness / 2: abs(y - y0) < 1e-3, 1, int(s),
                  p.gusset, inside, E_STEEL / t)


def _slots(conn: BeamColumnBrace, placed) -> list[tuple[str, float, float, float, float, bool]]:
    """(plate, y from, y to, z from, z to, through) of what is welded to an HSS column."""
    out = []
    for role, (p, ec) in placed.items():
        column = dict(conn.sides())[role].column
        if column is None:
            continue
        w = [w for u, w in _clipped(gusset_polygon(p.brace, ec), p.brace.gusset.clip)
             if abs(u) < 1e-6]
        z = sorted(p.at(0.0, v)[2] for v in (min(w), max(w)))
        t = p.brace.gusset.thickness
        out.append((role, -t / 2, t / 2, z[0], z[1], column.through))
    el: Any = conn.beam_column.element  # type: ignore[union-attr]
    y = -conn.beam.tw / 2
    out.append(("beam", y - el.thickness, y, -el.length / 2, el.length / 2,
                getattr(el, "through", False)))
    return out


def _build_hss_column(b: _Builder, conn: BeamColumnBrace, lo: float, hi: float,
                      near: tuple[float, float], slots) -> None:
    """The tube, with the slots of its through plates. The edges of the slots of plates of
    different thickness are fitted to the same lines when they are close."""
    s, h = conn.column, b.size
    t, D, B = s.t, s.d / 2, s.bf / 2

    def across(half: float, keys: list[float], size: float) -> list[float]:
        """Two layers in each wall, whatever its thickness, and lines between them."""
        a = half - t
        return (_layers(-half, -a, 2)[:-1] + _lines(_merge(keys, h, (-a, a)), -a, a, size)
                + _layers(a, half, 2)[1:])

    xs = across(D, [], 2.4 * h)
    ys = across(B, [v for q in slots for v in q[1:3]], 1.5 * h)
    zs = _refined([v for q in slots for v in q[3:5]], lo, hi, near, 1.5 * h)

    def solid(x: float, y: float, z: float) -> bool:
        if abs(x) < D - t:
            return abs(y) > B - t
        return not any(through and y0 < y < y1 and z0 < z < z1
                       for _, y0, y1, z0, z1, through in slots)

    grid = _Grid(b.nodes, 0)
    grid.fill(xs, ys, zs, solid)
    b.add("column", grid.cells, _steel(s), "column",
          lambda x, y, z: not near[0] <= z <= near[1])


def _wall_points(b: _Builder, conn: BeamColumnBrace, slots
                 ) -> dict[str, list[tuple[np.ndarray, np.ndarray, float]]]:
    """See :attr:`ARModel.wall`."""
    s = conn.column
    xyz, ids = b.bodies["column"].xyz, b.bodies["column"].ids
    D, B = s.d / 2, s.bf / 2
    side = np.abs(xyz[:, 1]) > B - s.t - 1e-3
    side &= np.abs(xyz[:, 0]) < D - s.t + 1e-3
    levels = np.unique(xyz[:, 2])
    out: dict[str, list[tuple[np.ndarray, np.ndarray, float]]] = {}
    for name, y0, y1, z0, z1, through in slots:
        rows = out.setdefault(name, [])
        for sign in (1.0, -1.0)[:1 + through]:
            face = np.abs(xyz[:, 0] - sign * D) < 1e-3
            lines = np.unique(xyz[face, 1])
            near = [lines[int(np.argmin(np.abs(lines - v)))] for v in (y0, y1)]
            edge = face & (np.isclose(xyz[:, 1], near[0]) | np.isclose(xyz[:, 1], near[1]))
            for z in levels[(levels > z0 - 1e-3) & (levels < z1 + 1e-3)]:
                row = np.abs(xyz[:, 2] - z) < 1e-3
                rows.append((ids[edge & row], ids[side & row], sign))
    return out


def _free_end(b: _Builder, hi: float) -> list[tuple[int, float]]:
    """Nodes of the open end of the tube and their share of its area."""
    area: dict[int, float] = {}
    xyz = np.asarray(b.nodes)
    for c in b.bodies["column"].cells:
        q = [i for i in c if abs(xyz[i - 1, 2] - hi) < 1e-3]
        if len(q) == 4:
            size = np.ptp(xyz[np.array(q) - 1], axis=0)
            for i in q:
                area[int(i)] = area.get(int(i), 0.0) + float(size[0] * size[1]) / 4
    total = sum(area.values())
    return [(i, a / total) for i, a in sorted(area.items())]


def _build_column(b: _Builder, conn: BeamColumnBrace, lo: float, hi: float,
                  near: tuple[float, float]) -> None:
    s, h = conn.column, b.size
    across = [v * k for v in _gages(conn) for k in (-1, 1)]
    depth, width = _w_section(s, h, across, 1)
    eb = conn.eb
    zs = _refined([-eb, eb, 0.0, -eb + conn.beam.tf, eb - conn.beam.tf, *b.rims("column", 2)],
                  lo, hi, near, 2.0 * h)
    grid = _Grid(b.nodes, 0)
    if conn.on_web:  # the web normal to the beam, in two layers
        depth, _ = _w_section(s, h, [], 1, across)
        half = _lines([], s.tw / 2, s.bf / 2, 2.2 * h)
        grid.fill([-v for v in half[::-1]] + [0.0] + half, depth, zs,
                  lambda x, y, z: _in_section(s, y, x))
    else:
        grid.fill(depth, width, zs, lambda x, y, z: _in_section(s, x, y))
    b.add("column", grid.cells, _steel(s), "column",
          lambda x, y, z: not near[0] <= z <= near[1])


def _gages(conn: BeamColumnBrace) -> list[float]:
    """Lines of the column flange next to the bolts, plates and gussets."""
    out = [conn.beam.tw / 2, *[s.brace.gusset.thickness / 2 for _, s in conn.sides()
                               if isinstance(s.column, GussetWeld)]]
    links = [conn.beam_column] + [s.column.connection for _, s in conn.sides()
                                  if isinstance(s.column, GussetShear)]
    for link in links:
        if isinstance(link, ShearConnection) and link.type is ShearType.DOUBLE_ANGLE:
            d = hole_diameter(link.element.bolt.diameter)
            out += [link.gage / 2 + k * d / 2 for k in (-1, 0, 1)]
    return out


def beam_start(conn: BeamColumnBrace) -> float:
    """End of the beam: at its setback, or at the connection plates of a column web."""
    if conn.on_web and isinstance(conn.beam_column, MomentConnection):
        return conn.column.bf / 2 + conn.beam_column.plate_extension
    return conn.ec + conn.beam_setback


def web_plate_bolts(conn: BeamColumnBrace) -> tuple[float, list[float]]:
    """(x, [z]) of the bolts of the web plate of a beam with CJP flanges."""
    assert isinstance(conn.beam_column, MomentConnection)
    w: Any = conn.beam_column.web
    x = beam_start(conn) + 1.5 * w.bolt.diameter + w.leh
    return x, [-w.length / 2 + w.lev + i * w.spacing for i in range(w.rows)]


def _build_moment(b: _Builder, conn: BeamColumnBrace, mc: MomentConnection, FEXX: float) -> None:
    """Web plate of a beam with CJP flanges, the welds of the flanges and, at a column web,
    the plates between the column flanges that take them (welded to those flanges, not to
    the web, as the design assumes)."""
    w: Any = mc.web
    s, col, h = conn.beam, conn.column, b.size
    ec, edge, t = conn.ec, beam_start(conn), w.thickness
    d = hole_diameter(w.bolt.diameter)
    xb, zb = web_plate_bolts(conn)
    # ---- web plate
    grid = _Grid(b.nodes, 0)
    y0 = -s.tw / 2
    grid.fill(_span([ec, xb + w.leh, xb - d / 2, xb, xb + d / 2], 1.2 * h), _layers(y0 - t, y0, 2),
              _span([-w.length / 2, w.length / 2, *[z + k * d / 2 for z in zb for k in (-1, 0, 1)]],
                    1.2 * h), lambda *_: True)
    b.add("beam.link", grid.cells, Steel(w.Fy, w.Fu), "link", role="beam")
    b.weld("beam.link", b.select("beam.link", lambda x, y, z: abs(x - ec) < 1e-3),
           np.array([0.0, 0.0, 1.0]), "column", lambda x, y, z: (x, y, z),
           lambda x, y, z: (y - y0 + t) / t, w.weld, FEXX)
    r_ult = min(w.bolt.Fnv * w.bolt.area, _bearing(w.bolt, t, w.Fu),
                _bearing(w.bolt, s.tw, s.material.Fu))
    for i, z in enumerate(zb):
        b.bolt("beam.link", i, 1, (xb, y0, z), w.bolt, "beam.link", "beam", r_ult, K_CLAMP)
    hole_l, hole_h = _hole(mc)

    def on_web(x: float, y: float, z: float) -> bool:
        """The beam web behind the plate, past its gap and out of the access holes."""
        free = x < edge + hole_l - 1e-6 and abs(z) > s.d / 2 - s.tf - hole_h + 1e-6
        return x >= edge + WEB_GAP - 1e-6 and abs(z) <= s.d / 2 - s.tf and not free

    b.contact("beam.link", lambda x, y, z: abs(y - y0) < 1e-3, 1, -1, "beam", on_web, E_STEEL / t)
    # ---- the beam flanges
    zc = s.d / 2 - s.tf / 2
    across = np.array([0.0, 1.0, 0.0])
    tp = 0.0
    if conn.on_web:
        assert mc.top is not None
        half, tp = col.d / 2 - col.tf, mc.top.thickness
        ys = _span([-half, half, -s.bf / 2, s.bf / 2], 1.6 * h)
        for k, sign in enumerate((1.0, -1.0)):
            grid = _Grid(b.nodes, 0)
            grid.fill(_span([ec, edge, col.bf / 2], 1.6 * h), ys,
                      _layers(sign * zc - tp / 2, sign * zc + tp / 2, 2), lambda *_: True)
            name = f"beam.plate{k + 1}"
            b.add(name, grid.cells, Steel(w.Fy, w.Fu), "link", role="beam")
            for j, side in enumerate((1.0, -1.0)):
                ids = b.select(name, lambda x, y, z, side=side: abs(y - side * half) < 1e-3
                               and x <= col.bf / 2 + 1e-3)
                b.weld("beam.plate", ids, np.array([1.0, 0.0, 0.0]), "column",
                       lambda x, y, z: (x, y, z),
                       lambda x, y, z, c=sign * zc: (z - c) / tp + 0.5, mc.top.weld_to_column,
                       FEXX, line=2 * k + j)
    for k, sign in enumerate((1.0, -1.0)):
        ids = b.select("beam", lambda x, y, z, sign=sign: abs(x - edge) < 1e-3
                       and sign * z >= s.d / 2 - s.tf - 1e-3)
        c = sign * zc
        if conn.on_web:
            b.weld("beam.cjp", ids, across, f"beam.plate{k + 1}",
                   lambda x, y, z, c=c: (x, y, min(max(z, c - tp / 2), c + tp / 2)),
                   lambda *_: 1.0, s.tf, FEXX, line=k)
        else:
            b.weld("beam.cjp", ids, across, "column", lambda x, y, z: (x, y, z), lambda *_: 1.0,
                   s.tf, FEXX, line=k)


def _build_beam(b: _Builder, conn: BeamColumnBrace, x1: float, near: float) -> None:
    s, h = conn.beam, b.size
    x0 = beam_start(conn)
    half = max((side.brace.gusset.thickness / 2 for _, side in conn.sides()), default=0.0)
    keys, rows = [], []
    gap = hole_l = hole_h = 0.0
    if isinstance(conn.beam_column, MomentConnection):
        d = hole_diameter(conn.beam_column.web.bolt.diameter)
        xb, zb = web_plate_bolts(conn)
        hole_l, hole_h = _hole(conn.beam_column)
        gap = WEB_GAP
        keys = [x0 + gap, x0 + hole_l, xb - d / 2, xb, xb + d / 2]
        rows = [z + k * d / 2 for z in zb for k in (-1, 0, 1)]
        rows += [k * (s.d / 2 - s.tf - hole_h) for k in (-1, 1)]
    else:
        el, _, lines, _ = _link_info(conn.beam_column)
        d = hole_diameter(el.bolt.diameter)
        keys = [conn.ec + v + k * d / 2 for v in lines for k in (-1, 0, 1)]
        zb = [-el.length / 2 + el.lev + i * el.spacing for i in range(el.rows)]
        rows = [z + k * d / 2 for z in zb for k in (-1, 0, 1)]
    across = [-half, half]
    for _, side in conn.sides():
        if side.beam_angles is None:
            continue
        along, wide = flange_bolt_keys(side.beam_angles, conn.ec)
        keys += along
        across += wide
    depth, width = _w_section(s, h, across, inner=rows)
    xs = _refined([k for k in keys if gap or k > x0 + 0.3 * h], x0, x1, (x0, near), 1.5 * h)

    def solid(x: float, y: float, z: float) -> bool:
        if abs(z) > s.d / 2 - s.tf:
            return True
        cut = x < x0 + gap or (x < x0 + hole_l and abs(z) > s.d / 2 - s.tf - hole_h)
        return abs(y) < s.tw / 2 and not cut

    grid = _Grid(b.nodes, 0)
    grid.fill(xs, width, depth, solid)
    b.add("beam", grid.cells, _steel(s), "beam", lambda x, y, z: x > near)


def _plate_face(conn: BeamColumnBrace) -> float:
    """|z| of the outer face of the connection plates of a column web (0: there are none)."""
    mc = conn.beam_column
    if not (conn.on_web and isinstance(mc, MomentConnection) and mc.top is not None):
        return 0.0
    return conn.beam.d / 2 - conn.beam.tf / 2 + mc.top.thickness / 2


def _clipped(poly: list, clip: float) -> list:
    """The outline of the gusset with its corner cut."""
    if clip <= 0:
        return poly
    out = []
    for u, w in poly:
        if abs(u) < 1e-6 and abs(w) < 1e-6:
            out += [(0.0, clip), (clip, 0.0)]
        else:
            out.append((u, w))
    return out


@dataclass
class _Placed:
    """One brace in global coordinates."""

    role: str
    brace: Brace
    frame: Frame
    x0: float
    """Edge of the gusset next to the column."""
    sign: float
    eb: float
    """Edge of the gusset next to the beam, from the axis of the beam."""
    shared: str = ""
    """Name of the gusset when two braces share it (:mod:`.ch_mesh`)."""

    @property
    def gusset(self) -> str:
        """Name of the part of the gusset."""
        return self.shared or f"{self.role}.gusset"

    @property
    def off(self) -> float:
        """``y`` of the axis of the brace: that of the gusset, except in an HSS whose plate
        is bolted to one side of it (the side of the single plates)."""
        lap = self.brace.lap
        return 0.0 if lap is None else -(self.brace.gusset.thickness + lap.thickness) / 2

    def at(self, u: float, w: float, y: float = 0.0) -> Point:
        return (self.x0 + u, y, self.sign * (self.eb + w))

    def along(self, s: float, t: float = 0.0, y: float = 0.0) -> Point:
        return self.at(*self.frame.at(s, t), y)

    def local(self, x: float, z: float) -> tuple[float, float]:
        """(u, w) of the gusset plane."""
        return x - self.x0, self.sign * z - self.eb

    def axis(self, x: float, z: float) -> tuple[float, float]:
        """(s, t) of a point: along the brace from the work point and across it."""
        u, w = self.local(x, z)
        f = self.frame
        du, dw = u - f.wp[0], w - f.wp[1]
        return du * f.e[0] + dw * f.e[1], du * f.n[0] + dw * f.n[1]


def _place(conn: BeamColumnBrace, role: str) -> tuple[_Placed, float]:
    side = dict(conn.sides())[role]
    brace, ec = placed_brace(conn, role)
    return _Placed(role, brace, frame_of(brace, ec), conn.ec + side.setback,
                   1.0 if role == "upper" else -1.0, conn.eb + side.gap), ec


def _build_gusset(b: _Builder, conn: BeamColumnBrace, p: _Placed, ec: float) -> list:
    g = p.brace.gusset
    poly = _clipped(gusset_polygon(p.brace, ec), g.clip)
    uw, quads = pierced(poly, b.size, b.openings(p.gusset, p.local))
    first = len(b.nodes)
    for y in (-g.thickness / 2, 0.0, g.thickness / 2):
        b.nodes += [p.at(u, w, y) for u, w in uw]
    n = len(uw)
    ids = first + 1 + quads
    cells = np.vstack([np.hstack([ids + k * n, ids + (k + 1) * n]) for k in (0, 1)])
    if getattr(dict(conn.sides())[p.role].column, "through", False):
        cells = np.vstack([cells, _tongue(b, conn, p, np.asarray(uw), first)])
    mat = steel_grade(g.grade, conn.library)
    b.add(f"{p.role}.gusset", cells, Steel(mat.Fy, mat.Fu), "gusset", role=p.role)
    return poly


def _tongue(b: _Builder, conn: BeamColumnBrace, p: _Placed, uw: np.ndarray, first: int
            ) -> np.ndarray:
    """Cells of a through gusset inside and behind the tube, on the nodes of its edge at the
    loaded face (``first``: nodes before those of the gusset)."""
    g, n = p.brace.gusset, len(uw)
    edge = np.nonzero(np.abs(uw[:, 0]) < 1e-6)[0]
    edge = edge[np.argsort(uw[edge, 1])]
    us = [x - conn.ec for x in _behind(conn.ec, b.size)][::-1]  # from the face
    ids = np.empty((3, len(us), len(edge)), dtype=int)
    for k, y in enumerate((-g.thickness / 2, 0.0, g.thickness / 2)):
        ids[k, 0] = first + 1 + k * n + edge
        for i, u in enumerate(us[1:], start=1):
            for j, w in enumerate(uw[edge, 1]):
                b.nodes.append(p.at(u, w, y))
                ids[k, i, j] = len(b.nodes)
    q = [np.stack([ids[k, :-1, :-1], ids[k, 1:, :-1], ids[k, 1:, 1:], ids[k, :-1, 1:]],
                  axis=-1).reshape(-1, 4) for k in range(3)]
    return np.vstack([np.hstack([q[k], q[k + 1]]) for k in (0, 1)])


def _build_tube(b: _Builder, conn: BeamColumnBrace, p: _Placed, end: float, FEXX: float) -> None:
    """HSS or pipe slotted over the gusset, or over the plate bolted to it, with its four
    fillets along the slot."""
    brace, h = p.brace, b.size
    sec, tip, off = brace.section, brace.section_end, p.off
    slot = (brace.slot_plate + brace.slot_gap) / 2
    weld_end = tip + brace.weld_length
    slot_end = weld_end + (brace.gusset.edge if brace.lap is None else 0.0) + SLOT_CLEARANCE
    plates = plate_span(brace)
    ss = _refined([weld_end, slot_end, *plates], tip, end,
                  (tip, slot_end + sec.height / 2), 1.3 * h)
    # the ends of the slot, of the welds and of the plates are lines of the mesh
    for v in (weld_end, slot_end, *plates):
        ss[int(np.argmin(np.abs(np.asarray(ss) - v)))] = v
    first = len(b.nodes)
    grid = _Grid(b.nodes, 0)
    if sec.round:
        R, m = (sec.height - sec.t) / 2, 4 * max(4, math.ceil(math.pi * sec.height / 4 / 1.5 / h))
        # the slot crosses the tube at t = ±R (θ = 0 and π), y = ±slot
        a = math.asin(min(slot / R, 0.9))
        # half the angle that a reinforcing bar covers, 90° from the slot
        cover = math.asin(brace.plates.width / 2 / (sec.height / 2)) if plates else 0.0
        quarter = _lines([math.pi / 2 - cover] if plates else [], a, math.pi / 2,
                         2 * math.pi / m)
        th = [-a, *quarter, *[math.pi - v for v in quarter[::-1]][1:]]
        th += [v + math.pi for v in quarter] + [2 * math.pi - v for v in quarter[::-1]][1:-1]
        th.append(2 * math.pi - a)
        rs = _layers(sec.height / 2 - sec.t, sec.height / 2, 2)
        cuts = (0, 2 * len(quarter) - 1)

        def node(s: float, i: int, r: float) -> int:
            v = th[i % (len(th) - 1)]
            return grid.node(*p.along(s, r * math.cos(v), off + r * math.sin(v)))

        for s0, s1 in zip(ss, ss[1:], strict=False):
            for i in range(len(th) - 1):
                if i in cuts and s1 <= slot_end + 1e-6:
                    continue
                for r0, r1 in zip(rs, rs[1:], strict=False):
                    grid.cells.append([node(s0, i, r0), node(s1, i, r0), node(s1, i + 1, r0),
                                       node(s0, i + 1, r0), node(s0, i, r1), node(s1, i, r1),
                                       node(s1, i + 1, r1), node(s0, i + 1, r1)])
        if plates:
            _round_bars(b, conn, p, _within(ss, *plates), th, cover, node, grid)
    else:
        H, W, t = sec.height / 2, sec.width / 2, sec.t
        half = min(brace.plates.width / 2, H - t) if plates else 0.0
        ts = _layers(-H, -H + t, 2)[:-1] \
            + _lines([-half, half] if plates else [], -H + t, H - t, 1.6 * h) \
            + _layers(H - t, H, 2)[1:]
        inner = _lines([-slot, slot], -W + t, W - t, 1.6 * h)
        ys = _layers(-W, -W + t, 2)[:-1] + inner + _layers(W - t, W, 2)[1:]
        for s0, s1 in zip(ss, ss[1:], strict=False):
            for t0, t1 in zip(ts, ts[1:], strict=False):
                for y0, y1 in zip(ys, ys[1:], strict=False):
                    ct, cy = (t0 + t1) / 2, (y0 + y1) / 2
                    if abs(ct) < H - t and abs(cy) < W - t:
                        continue
                    if abs(cy) < slot and s1 <= slot_end + 1e-6:
                        continue
                    c = [p.along(s, tt, off + y) for y in (y0, y1)
                         for s, tt in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))]
                    grid.cells.append([grid.node(*q) for q in c])
        if plates:
            r = brace.plates
            cells = [[grid.node(*p.along(s, tt, off + y)) for y in pair
                      for s, tt in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))]
                     for s0, s1 in _within(ss, *plates) for t0, t1 in _within(ts, -half, half)
                     for pair in ((-W - r.thickness, -W), (W, W + r.thickness))]
            _add_plates(b, conn, p, cells, f"{p.role}.brace.plates")
    steel = steel_grade(brace.grade, conn.library)
    name = f"{p.role}.brace"
    near = max(slot_end + sec.height, plates[1] + sec.height / 2 if plates else 0.0)
    b.add(name, grid.cells, Steel(steel.Fy, steel.Fu), "brace",
          lambda x, y, z: p.axis(x, z)[0] > near, p.role)
    # the edges of the slot: |y| = slot in the wall, up to the end of the weld
    e = np.array([p.frame.e[0], 0.0, p.sign * p.frame.e[1]])
    xyz = np.asarray(b.nodes[first:])
    st = np.asarray([p.axis(x, z) for x, _, z in xyz])
    slack = 0.6 * sec.t if sec.round else 1e-3
    line = 0
    inner_part = p.gusset if brace.lap is None else f"{p.role}.lap"
    for side in (1.0, -1.0):
        for face in (1.0, -1.0):
            y = face * (xyz[:, 1] - off)
            wall = side * st[:, 1] > sec.height / 2 - sec.t - (sec.t if sec.round else 1e-3)
            edge = (np.abs(y - slot) < (1e-3 if not sec.round else slack)) & wall
            if sec.round:
                r = np.hypot(st[:, 1], xyz[:, 1] - off)
                edge &= np.abs(y / r - math.sin(a)) < 1e-4
            sel = np.nonzero(edge & (st[:, 0] <= weld_end + 1e-3))[0]
            b.weld(f"{p.role}.brace", first + 1 + sel, e, inner_part,
                   lambda x, y, z: (x, y, z), lambda x, y, z: 1.0, brace.weld, FEXX,
                   mean=True, line=line)
            line += 1


def _build_lap(b: _Builder, conn: BeamColumnBrace, p: _Placed, inside) -> None:
    """Plate in the slot of an HSS, bolted to one side of the gusset."""
    brace, h = p.brace, b.size
    lap, g = brace.lap, brace.bolt_group
    assert lap is not None
    bolt, d, tg = g.bolt, hole_diameter(g.bolt.diameter), brace.gusset.thickness
    rows, lines = bolt_lines(brace)
    ss = _span([brace.tip, brace.section_end, brace.section_end + brace.weld_length,
                *[s + k * d / 2 for s in rows for k in (-1, 0, 1)]], 1.2 * h)
    ts = _span([-lap.width / 2, lap.width / 2, *[v + k * d / 2 for v in lines for k in (-1, 0, 1)]],
               1.2 * h)
    ys = _layers(-tg / 2 - lap.thickness, -tg / 2, 2)
    grid = _Grid(b.nodes, 0)
    for s0, s1 in zip(ss, ss[1:], strict=False):
        for t0, t1 in zip(ts, ts[1:], strict=False):
            for y0, y1 in zip(ys, ys[1:], strict=False):
                grid.cells.append([grid.node(*p.along(s, v, y)) for y in (y0, y1)
                                   for s, v in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))])
    steel = steel_grade(lap.grade, conn.library)
    gus = steel_grade(brace.gusset.grade, conn.library)
    name = f"{p.role}.lap"
    b.add(name, grid.cells, Steel(steel.Fy, steel.Fu), "lap", role=p.role)
    r_ult = min(bolt.Fnv * bolt.area, _bearing(bolt, lap.thickness, steel.Fu),
                _bearing(bolt, tg, gus.Fu))
    for i, (s, v) in enumerate((s, v) for s in rows for v in lines):
        b.bolt(f"{p.role}.brace", i, 1, p.along(s, v, -tg / 2), bolt, name, p.gusset,
               r_ult, K_CLAMP)
    b.contact(name, lambda x, y, z: abs(y + tg / 2) < 1e-3, 1, -1, p.gusset, inside,
              E_STEEL / lap.thickness)


def bolt_lines(brace: Brace) -> tuple[list[float], list[float]]:
    """Bolts of a brace: along its axis from the work point, and across it."""
    g = brace.bolt_group
    first = brace.tip + g.end
    return ([first + i * g.pitch for i in range(g.rows)],
            [(i - (g.lines - 1) / 2) * g.gage for i in range(g.lines)])


def plate_span(brace) -> tuple[float, ...]:
    """Ends of the reinforcing plates of a brace along its axis; empty without them."""
    if brace.w_end is not None and brace.reinforcement is not None:  # they start at its end
        return brace.section_end, brace.reduced_section + brace.plates.beyond
    lay = reinforcement_layout(brace)
    if lay is None:
        return ()
    r = brace.plates
    start = lay.s_reduced - r.before
    return max(start, brace.section_end), start + lay.length


def _within(lines: list[float], lo: float, hi: float) -> list[tuple[float, float]]:
    """Consecutive pairs of mesh lines between ``lo`` and ``hi``."""
    return [(a, b) for a, b in zip(lines, lines[1:], strict=False)
            if lo - 1e-3 <= a and b <= hi + 1e-3]


def _round_bars(b: _Builder, conn: BeamColumnBrace, p: _Placed, spans, th: list[float],
                cover: float, node, grid: _Grid) -> None:
    """Reinforcing bars of a round tube, 90° from the slot. The gap between the flat bar and
    the tube is filled and the outer face lowered to keep the area of the bar."""
    r, R = p.brace.plates, p.brace.section.height / 2
    # area of the meshed tube, a polygon, between its axis and the bar
    under = sum(R**2 * (math.cos(t0) - math.cos(t1)) * (math.sin(t0) + math.sin(t1)) / 2
                for t0, t1 in zip(th, th[1:], strict=False)
                if abs((t0 + t1) / 2 - math.pi / 2) < cover)
    top = r.thickness + under / r.width
    cells = []
    for middle, side in ((math.pi / 2, 1.0), (3 * math.pi / 2, -1.0)):
        for i, (t0, t1) in enumerate(zip(th, th[1:], strict=False)):
            if abs((t0 + t1) / 2 - middle) > cover:
                continue

            def outer(s: float, k: int) -> int:
                return grid.node(*p.along(s, R * math.cos(th[k]), p.off + side * top))

            cells += [[node(s0, i, R), node(s1, i, R), node(s1, i + 1, R), node(s0, i + 1, R),
                       outer(s0, i), outer(s1, i), outer(s1, i + 1), outer(s0, i + 1)]
                      for s0, s1 in spans]
    _add_plates(b, conn, p, cells, f"{p.role}.brace.plates")


def _add_plates(b: _Builder, conn: BeamColumnBrace, p: _Placed, cells: list, name: str) -> None:
    """Reinforcing plates as a part of the brace. They share its nodes: their fillets are
    checked by hand, not here."""
    steel = steel_grade(p.brace.plates.grade, conn.library)
    b.add(name, cells, Steel(steel.Fy, steel.Fu), "brace", None, p.role)


def _build_angles(b: _Builder, conn: BeamColumnBrace, p: _Placed, end: float, poly) -> None:
    """One or two angles bolted to the gusset by their long legs."""
    from openconex.connections.bracing.brace import _inside

    brace, h = p.brace, b.size
    sec, bolts = brace.section, brace.bolt_group.bolt
    d, t, c = hole_diameter(bolts.diameter), sec.t, brace.gusset.thickness / 2
    double = sec.kind is BraceKind.DOUBLE_ANGLE
    rows, lines = bolt_lines(brace)
    down = brace.axis_heel
    near = joint_of(brace).s_start + brace.gusset.edge + sec.leg
    plates = plate_span(brace)
    ss = _refined([*[s + k * d / 2 for s in rows for k in (-1, 0, 1)], *plates], brace.tip, end,
                  (brace.tip, min(near, end)), 1.3 * h)
    ts = _layers(-down, -down + t, 2)[:-1] + _span(
        [-down + t, sec.leg - down, *[v + k * d / 2 for v in lines for k in (-1, 0, 1)]], 1.3 * h)
    for v in plates:
        ss[int(np.argmin(np.abs(np.asarray(ss) - v)))] = v
    middle = c + sec.width / 2
    half = min(brace.plates.width, sec.width) / 2 if plates else 0.0
    sides = [v for v in (middle - half, middle + half) if v > c + t + 1.0] if plates else []
    ys = _layers(c, c + t, 2)[:-1] + _lines(sides, c + t, c + sec.width, 1.5 * h)
    steel = steel_grade(brace.grade, conn.library)
    gus = steel_grade(brace.gusset.grade, conn.library)
    r_ult = min(bolts.Fnv * bolts.area, _bearing(bolts, t, steel.Fu),
                _bearing(bolts, 2 * c, gus.Fu) / (2 if double else 1))
    for k, side in enumerate((-1.0, 1.0) if double else (-1.0,)):
        grid = _Grid(b.nodes, 0)
        for s0, s1 in zip(ss, ss[1:], strict=False):
            for t0, t1 in zip(ts, ts[1:], strict=False):
                for y0, y1 in zip(ys, ys[1:], strict=False):
                    if (t0 + t1) / 2 > -down + t and (y0 + y1) / 2 > c + t:
                        continue
                    grid.cells.append([grid.node(*p.along(s, tt, side * y)) for y in (y0, y1)
                                       for s, tt in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))])
        name = f"{p.role}.brace{k + 1}" if double else f"{p.role}.brace"
        if plates:
            cells = [[grid.node(*p.along(s, tt, side * y)) for y in (y0, y1)
                      for s, tt in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))]
                     for s0, s1 in _within(ss, *plates)
                     for y0, y1 in _within(ys, middle - half, middle + half)
                     for t0, t1 in ((-down - brace.plates.thickness, -down),)]
            _add_plates(b, conn, p, cells, f"{name}.plates")
        b.add(name, grid.cells, Steel(steel.Fy, steel.Fu), "brace",
              lambda x, y, z: p.axis(x, z)[0] > near, p.role)
        for i, (s, v) in enumerate((s, v) for s in rows for v in lines):
            b.bolt(f"{p.role}.brace", i, 1, p.along(s, v, side * c), bolts, name,
                   p.gusset, r_ult, K_CLAMP)
        b.contact(name, lambda x, y, z, y0=side * c: abs(y - y0) < 1e-3, 1, int(side),
                  p.gusset, lambda x, y, z: _inside(poly, p.local(x, z)), E_STEEL / t)


def _centroid(p: _Placed) -> tuple[float, float]:
    """(t, y) of the centroid of the brace section: a single angle is off the gusset."""
    sec, brace = p.brace.section, p.brace
    if sec.kind in (BraceKind.HSS, BraceKind.W):
        return 0.0, p.off
    a1, a2 = sec.leg * sec.t, (sec.width - sec.t) * sec.t
    down = brace.axis_heel
    t = (a1 * (sec.leg / 2 - down) + a2 * (sec.t / 2 - down)) / (a1 + a2)
    if sec.kind is BraceKind.DOUBLE_ANGLE:
        return t, 0.0
    c = brace.gusset.thickness / 2
    return t, -(c + (a1 * sec.t / 2 + a2 * (sec.t + sec.width) / 2) / (a1 + a2))


def _build_brace(b: _Builder, conn, p: _Placed, poly: list, inside, FEXX: float
                 ) -> tuple[np.ndarray, Point, float]:
    """End of a brace: (nodes of its cut section, centroid of that section, length from the
    start of its joint). Of ``conn`` only its ``library`` of steels is used."""
    brace, g = p.brace, p.brace.gusset
    sec, j = brace.section, joint_of(brace)
    across = max(sec.height, sec.width, sec.leg)
    detached = brace.lap is not None or brace.w_end is not None  # it ends off the gusset
    far = brace.reduced_section if detached else j.s_start + g.edge
    end = far + SLOT_CLEARANCE + 2.0 * across
    if brace.reinforcement is not None:
        end = max(end, plate_span(brace)[1] + 1.5 * across)
    if sec.kind is BraceKind.HSS:
        if brace.lap is not None:
            _build_lap(b, conn, p, inside)
        _build_tube(b, conn, p, end, FEXX)
    elif brace.w_end is not None:
        build_w(b, conn, p, end, poly, FEXX)
    else:
        _build_angles(b, conn, p, end, poly)
    ids = np.concatenate([b.select(q.name, lambda x, y, z: abs(p.axis(x, z)[0] - end) < 1e-3)
                          for q in b.parts if q.kind == "brace" and q.role == p.role])
    ct, cy = _centroid(p)
    return ids, p.along(end, ct, cy), end - (brace.section_end if detached
                                             else j.s_start)


def _numbered(b: _Builder, moved: np.ndarray) -> tuple[np.ndarray, list, list]:
    """(nodes with the auxiliary ones, equations, contacts) once the mesh, with its bow, is
    complete: the auxiliary nodes of the bolts and welds take their final number."""
    n = len(moved)

    def final(i: int) -> int:
        return n - i if i < 0 else i

    equations = [(n + 1 + k, terms) for k, terms in enumerate(b.pending)]
    aux = [np.einsum("i,ij->j", np.array([w for _, w in terms]),
                     moved[np.array([i for i, _ in terms]) - 1]) for _, terms in equations]
    for bolt in b.bolts:
        bolt.a, bolt.b = final(bolt.a), final(bolt.b)
    for weld in b.welds:
        weld.pairs = [(i, final(a)) for i, a in weld.pairs]
    contacts = [(i, final(a), *rest) for i, a, *rest in b.contacts]
    return np.vstack([moved, np.asarray(aux)]), equations, contacts


# ------------------------------------------------------------------------- the bow
def imperfection(conn: BeamColumnBrace, role: str) -> float:
    """Initial out-of-plane bow of a gusset at the end of its brace [mm]: 1/200 of the
    unsupported length (Thornton), at least 2 mm. Towards the side that the eccentricity
    of the joint pushes it: that of a single angle or of the plate of a bolted HSS, or away
    from the single plate."""
    brace, ec = placed_brace(conn, role)
    amount = max(whitmore(brace, ec)[3] * IMPERFECTION_RATIO, IMPERFECTION_MIN)
    one_side = brace.section.kind is BraceKind.ANGLE or brace.lap is not None
    return -amount if one_side else amount


def _bow(p: _Placed, u1: float, w1: float, half: float, xyz: np.ndarray) -> np.ndarray:
    """Shape of the bow, from 0 at the welded edge and the plate or angles (``u`` ≤ ``u1``,
    ``w`` ≤ ``w1``) to 1 where the brace covers the gusset."""
    out = np.empty(len(xyz))
    for i, (x, _, z) in enumerate(xyz):
        u, w = p.local(x, z)
        s, t = p.axis(x, z)
        edge = max(min(w - w1, u - u1), 0.0)
        tongue = math.hypot(max(p.brace.tip - s, 0.0), max(abs(t) - half, 0.0))
        out[i] = edge / (edge + tongue) if edge > 0 else 0.0
    return out


# ------------------------------------------------------------------------- everything
def build_model(conn: BeamColumnBrace, size: float | None = None, fast: bool = False
                ) -> ARModel:
    """Column, beam, gussets, plates or angles, brace ends and what joins them."""
    return holed(size or (FAST_SIZE if fast else SIZE), lambda b: _assemble(b, conn))


def _assemble(b: _Builder, conn: BeamColumnBrace) -> ARModel:
    from openconex.connections.bracing.brace import _inside

    eb, ec = conn.eb, conn.ec
    placed = {role: _place(conn, role) for role, _ in conn.sides()}
    outline = {role: gusset_polygon(p.brace, e) for role, (p, e) in placed.items()}
    reach = {role: eb + max(w for _, w in poly) for role, poly in outline.items()}
    top, bottom = reach.get("upper", eb), reach.get("lower", eb)
    edges = [welded_edges(poly)[0] + placed[role][0].x0 for role, poly in outline.items()]
    d = conn.column.d
    slots = []
    hi = 0.0
    if conn.on_hss:  # the yield lines of the wall go past the plates
        d = max(d, conn.column.bf)
        hi = top + 1.75 * d
        slots = _slots(conn, placed)
        if conn.column_end is not None:
            hi = min(hi, max(eb + conn.column_end, max(q[4] for q in slots) + b.size))
        _build_hss_column(b, conn, -bottom - 1.75 * d, hi,
                          (-bottom - 0.75 * d, min(top + 0.75 * d, hi)), slots)
    else:
        _build_column(b, conn, -bottom - 1.5 * d, top + 1.5 * d,
                      (-bottom - 0.25 * d, top + 0.25 * d))
    open_end = conn.on_hss and hi < top + 1.75 * d - 1e-3
    near = max(edges) + 0.5 * conn.beam.d
    beam_x = near + 1.0 * conn.beam.d
    _build_beam(b, conn, beam_x, near)
    FEXX = ELECTRODES[conn.sides()[0][1].brace.electrode].FEXX
    s = conn.beam
    link = conn.beam_column
    x0 = beam_start(conn)
    if isinstance(link, MomentConnection):
        _build_moment(b, conn, link, FEXX)
    else:
        _build_link(b, conn, link, "beam", "beam", s.tw, s.material.Fu,
                    -link.element.length / 2,
                    lambda x, y, z: x >= x0 - 1e-6 and abs(z) <= s.d / 2 - s.tf, FEXX)
    plate_z = _plate_face(conn)
    ends, points, axes, lengths, bow = {}, {}, {}, {}, {}
    shift = []
    for role, side in conn.sides():
        p, e = placed[role]
        brace, g = p.brace, p.brace.gusset
        fexx = ELECTRODES[brace.electrode].FEXX
        poly = _build_gusset(b, conn, p, e)
        name = f"{role}.gusset"
        t = g.thickness

        def inside(x, y, z, p=p, poly=poly) -> bool:
            return _inside(poly, p.local(x, z))

        ids = b.select(name, lambda x, y, z, p=p: abs(p.local(x, z)[1]) < 1e-3
                       and x > p.x0 - 1e-3)
        over = f"beam.plate{1 if role == 'upper' else 2}"
        low = 0.0
        if side.beam_angles is not None:
            _build_beam_angles(b, conn, p, side.beam_angles, inside, conn.ec, x0)
            on_beam: Any = side.beam_angles.connection
            low = on_beam.beam_bolt_line + on_beam.element.leh_beam - side.gap
        else:
            b.weld(f"{role}.beam", ids, np.array([1.0, 0.0, 0.0]),
                   lambda x, y, z, over=over: over if plate_z and x < x0 else "beam",
                   lambda x, y, z, k=p.sign: (x, y, k * plate_z if plate_z and x < x0 else z),
                   lambda x, y, z, t=t: y / t + 0.5, side.beam_weld,
                   fexx)
        held = -math.inf  # gusset welded only to the beam
        if isinstance(side.column, GussetShear):
            shear = side.column.connection
            el, _, lines, edge = _link_info(shear)
            z = eb + side.column.bottom
            z0 = z if role == "upper" else -z - el.length
            mat = steel_grade(g.grade, conn.library)
            _build_link(b, conn, shear, role, name, t, mat.Fu, z0,
                        inside, fexx)
            held = ec + lines[-1] + edge - p.x0
        elif side.column is not None:
            through = side.column.through
            for tail, x_w in (("", p.x0), ("_back", -ec))[:1 + through]:
                ids = b.select(name, lambda x, y, z, x_w=x_w, through=through:
                               abs(x - x_w) < 1e-3 and not (through and abs(y) < 1e-3))
                b.weld(f"{role}.column{tail}", ids, np.array([0.0, 0.0, 1.0]), "column",
                       lambda x, y, z: (x, y, z), lambda x, y, z, t=t: y / t + 0.5,
                       side.column.size, fexx, reach=WALL_REACH if through else 4.0,
                       plastic=getattr(conn, "on_hss", False))
            held = 0.0
        ends[role], points[role], lengths[role] = _build_brace(b, conn, p, poly, inside, fexx)
        axes[role] = (p.frame.e[0], p.sign * p.frame.e[1])
        bow[role] = imperfection(conn, role)
        shift.append((role, p, held, low, joint_of(brace).half_width + g.side))
    # ---- the initial bow of each gusset and its brace
    xyz = np.asarray(b.nodes, dtype=float)
    moved = xyz.copy()
    for role, p, u1, w1, half in shift:
        ids = b.bodies[f"{role}.gusset"].ids
        moved[ids - 1, 1] += bow[role] * _bow(p, u1, w1, half, xyz[ids - 1])
        ids = np.unique(np.concatenate([q.cells.ravel() for q in b.parts
                                        if q.kind in ON_BRACE and q.role == role]))
        moved[ids - 1, 1] += bow[role]
        x, y, z = points[role]
        points[role] = (x, y + bow[role], z)
    n = len(xyz)
    nodes, equations, contacts = _numbered(b, moved)
    col = b.bodies["column"]
    lo, hi = col.xyz[:, 2].min(), col.xyz[:, 2].max()

    def level(z: float, test) -> np.ndarray:
        rows = col.xyz[:, 2]
        z = rows[int(np.argmin(np.abs(rows - z)))]
        return b.select("column", lambda x, y, zz: abs(zz - z) < 1e-3 and test(x, y))

    def back(x: float, y: float) -> bool:
        if conn.on_hss:  # the side walls, without the bending of the others
            return x < -conn.column.d / 2 + 1e-3 and abs(y) > conn.column.bf / 2 - 1e-3
        if conn.on_web:  # the flanges, without the bending of the web
            return abs(y) > conn.column.d / 2 - conn.column.tf - 1e-3
        return abs(x + conn.column.d / 2) < 1e-3

    def middle(x: float, y: float) -> bool:
        if conn.on_hss:
            return abs(x) < conn.column.d / 2 - conn.column.t - 1e-3
        if conn.on_web:
            return back(x, y)
        return abs(x) < conn.column.d / 2 - conn.column.tf - 1e-3

    fixed = b.select("column", lambda x, y, z: abs(x) < 1e-3 and lo + 1 < z < hi - 1
                     and abs(y) < conn.column.d / 2 - conn.column.tf - 1e-3) \
        if conn.web_backed else np.zeros(0, dtype=int)
    return ARModel(
        nodes=nodes, mesh_nodes=n, parts=b.parts, equations=equations, bolts=b.bolts,
        welds=b.welds, contacts=contacts,
        column_ends=(b.select("column", lambda x, y, z: abs(z - lo) < 1e-3),
                     b.select("column", lambda x, y, z: abs(z - hi) < 1e-3)),
        beam_end=b.select("beam", lambda x, y, z: abs(x - beam_x) < 1e-3), beam_x=beam_x,
        brace_ends=ends, brace_points=points, brace_axes=axes, brace_lengths=lengths,
        column_line=(level(eb, back), level(-eb, back)), column_axis=level(0.0, middle),
        size=b.size, web_fixed=fixed, bow=bow,
        wall=_wall_points(b, conn, slots) if conn.on_hss else {},
        free_top=_free_end(b, hi) if open_end else [])
