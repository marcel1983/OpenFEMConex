# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Mesh of the CalculiX model of the support of a truss on a seat (:mod:`.gj_seat_fem`).

The gusset, the chord, the members and their fasteners are those of :mod:`.gj_mesh`, with the
chord cut at its end. This module adds the plate under the chord, the stiffeners over the seat,
the bolts and what is below:

* a **column**: its cap plate and a stub of the W or HSS section, tied to the cap along its
  fillet, with its lower end fixed;
* a **beam**: a segment of the W section, across the truss or along it, fixed at its cuts one
  depth away from the seat. A beam that ends next to the seat is fixed at one cut only;
* **concrete**: an elastic block up to the edges given in the data, fixed below. It does not
  crack: the anchors are checked with ACI 318.

The chord or its plate only presses on the support: both are in contact, without friction.

Axes: those of :mod:`.gj_mesh`. The support is below (z < 0) or, when the truss hangs from its
top chord, above: the real joint is then upside down. Units: N, mm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from openconex.connections.bracing.brace import steel_grade
from openconex.connections.embedded_plate.plate import concrete_modulus
from openconex.connections.truss.gusset_joint import HSSChord
from openconex.connections.truss.seat import (
    SeatBeam,
    SeatColumn,
    SeatConcrete,
    TrussSeat,
    _shape,
)
from openconex.core.loads import Method
from openconex.core.materials import ELECTRODES
from openconex.core.model import IShape
from openconex.kernel import anchors

from openfemconex.ar_mesh import (
    FAST_SIZE,
    SIZE,
    _bearing,
    _Builder,
    _in_section,
    _layers,
    _refined,
    _w_section,
)
from openfemconex.gj_mesh import GUSSET, ChordEnd, GJModel
from openfemconex.gj_mesh import build_model as build_joint
from openfemconex.hj_fem import tube_of
from openfemconex.holes import hole_diameter
from openfemconex.mesh import MeshError
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_tab_fem import _Grid, _lines
from openfemconex.wm_fem import _merge, _steel

__all__ = ["BOLTS", "COLUMN_WELD", "PLATE_WELD", "SLIDING", "STIFFENER_WELD", "SeatModel",
           "build_model", "level_of", "up_of"]

BOLTS = "seat.bolts"
SLIDING = "seat.sliding"
"""Bolts in slots: they only work in tension."""
PLATE_WELD = "seat.plate"
STIFFENER_WELD = "seat.stiffener"
COLUMN_WELD = "seat.column"
PLATE, CAP, SUPPORT = "seat_plate", "cap", "support"
FREE_SHEAR = 10.0
"""Strength of the shear plane of a bolt in a slot [N]: next to nothing."""
CONTACT = 10.0
"""Stiffness of the contact on concrete, times E_c over the size of its elements."""
STUB = 1.2
"""Length of the stub of the column over its larger side."""


@dataclass(kw_only=True)
class SeatModel(GJModel):
    held: np.ndarray = field(default_factory=lambda: np.zeros(0, int))
    """Nodes of the support that do not move."""
    bearing: tuple[int, int] = (0, 0)
    """First contact pair of the seat on its support, and the one after the last."""


def up_of(seat: TrussSeat) -> int:
    """Direction from the support to the truss along z."""
    return -1 if seat.gusset_side else 1


def level_of(seat: TrussSeat) -> float:
    """z of the surface of the support."""
    return seat.joint.chord.e + seat.level


def _bolt_xy(seat: TrussSeat) -> list[tuple[float, float]]:
    b = seat.bolts
    if b is None:
        return []
    first = seat.offset - b.run / 2
    return [(first + i * b.spacing, k * b.gage / 2) for i in range(b.rows) for k in (1, -1)]


def _around(values, d: float) -> list[float]:
    """Mesh lines at the edges and the middle of the holes at ``values``."""
    return [v + k * d / 2 for v in sorted(set(values)) for k in (-1, 0, 1)]


def _mirrored(half: list[float]) -> list[float]:
    """Lines from 0 out, to both sides."""
    return [-v for v in half[:0:-1]] + half


class _Seat:
    """Adds the seat and its support to the mesh of the joint."""

    def __init__(self, seat: TrussSeat) -> None:
        self.seat = seat
        self.up, self.level = up_of(seat), level_of(seat)
        self.a, self.b = seat.offset - seat.length / 2, seat.offset + seat.length / 2
        self.xy = _bolt_xy(seat)
        self.d = hole_diameter(seat.bolts.bolt.diameter) if seat.bolts is not None else 0.0
        self.held = np.zeros(0, int)
        self.bearing = (0, 0)
        shape = _shape(seat.joint)
        self.half = shape.back if seat.gusset_side else shape.half
        """Half of the width of the chord on the seat."""
        self.stiffened = seat.stiffeners is not None and not shape.closed

    def end(self) -> ChordEnd:
        s = self.seat
        keys, across = [self.a, self.b], []
        if self.xy and not s.through_plate:
            keys += _around([x for x, _ in self.xy], self.d)
            across = _around([y for _, y in self.xy if y > 0], self.d)
        if self.stiffened and s.stiffeners is not None:
            t = s.stiffeners.thickness
            keys += [s.offset - t / 2, s.offset + t / 2]
        return ChordEnd(-s.end, [k for k in keys if k > -s.end - 1e-6], across, self.join)

    # ---------------------------------------------------------------- the seat
    def join(self, b: _Builder, chord: list[str]) -> None:
        if self.seat.plate is not None:
            self._plate(b, chord)
        if self.stiffened:
            self._stiffeners(b, chord)
        sup = self.seat.support
        if isinstance(sup, SeatColumn):
            self._column(b, sup)
        elif isinstance(sup, SeatBeam):
            self._beam(b, sup)
        else:
            self._concrete(b, sup)
        self._bearing(b, chord)
        self._bolts(b, chord)

    def _of_side(self, chord: list[str], y: float) -> str:
        return chord[0] if len(chord) == 1 or y > 0 else chord[1]

    def _plate(self, b: _Builder, chord: list[str]) -> None:
        s, h = self.seat, b.size
        pl, joint = s.plate, s.joint
        assert pl is not None
        face, half = self.level + self.up * pl.thickness, pl.width / 2
        weld_y = min(self.half, half)
        keys = _merge(_around([y for _, y in self.xy if y > 0], self.d), h, [0.0, weld_y, half])
        xs = _lines(_merge(_around([x for x, _ in self.xy], self.d), h, [self.a, self.b]), self.a,
                    self.b, 1.3 * h)
        grid = _Grid(b.nodes, 0)
        grid.fill(xs, _mirrored(_lines(keys, 0.0, half, 1.3 * h)),
                  _layers(*sorted((self.level, face)), 2), lambda *_: True)
        mat = steel_grade(pl.grade, joint.library)
        b.add(PLATE, grid.cells, Steel(mat.Fy, mat.Fu), "link", role="seat")
        # the corners of a tube are round: the fillet pulls from the end of its side
        c = joint.chord
        rise = tube_of(c.shape).radius if isinstance(c, HSSChord) else 0.0
        for k, sign in enumerate((1.0, -1.0)):
            ids = b.select(PLATE, lambda x, y, z, sign=sign: abs(z - face) < 1e-3 and abs(
                y - sign * weld_y) < 1e-3)
            b.weld(PLATE_WELD, ids, np.array([1.0, 0.0, 0.0]), self._of_side(chord, sign),
                   lambda x, y, z: (x, y, z + self.up * rise), lambda *_: 1.0, pl.weld,
                   ELECTRODES[joint.electrode].FEXX, line=k)
        for name in chord:
            b.contact(name, lambda x, y, z: abs(z - face) < 1e-3, 2, self.up, PLATE,
                      lambda x, y, z: self.a - 1e-3 < x < self.b + 1e-3 and abs(y) < half + 1e-3,
                      E_STEEL / pl.thickness)

    def _stiffeners(self, b: _Builder, chord: list[str]) -> None:
        """A pair of plates over the seat, notched around the vertical legs or stem."""
        s, h, joint = self.seat, b.size, self.seat.joint
        st, shape = s.stiffeners, _shape(joint)
        assert st is not None
        e, tg = joint.chord.e, joint.thickness / 2
        low, x0 = e - shape.depth + shape.tf, s.offset - st.thickness / 2
        out, back = tg + st.width, shape.back
        ys = _lines([back, tg], min(tg, back), out, h)
        zs = _lines([e], low, e + st.length, 1.2 * h)
        mat = steel_grade(st.grade, joint.library)
        FEXX, along = ELECTRODES[joint.electrode].FEXX, np.array([0.0, 0.0, 1.0])

        def share(x, y, z) -> float:
            return (x - x0) / st.thickness

        for k, sign in enumerate((1.0, -1.0)):
            grid = _Grid(b.nodes, 0)
            grid.fill(_layers(x0, x0 + st.thickness, 2), sorted(sign * y for y in ys), zs,
                      lambda x, y, z: abs(y) > (tg if z > e else back))
            name = f"seat_stiffener{k + 1}"
            b.add(name, grid.cells, Steel(mat.Fy, mat.Fu), "stiffener", role="seat")
            leg = self._of_side(chord, sign)
            b.weld(STIFFENER_WELD, b.select(name, lambda x, y, z: abs(
                abs(y) - tg) < 1e-3 and z > e - 1e-3), along, GUSSET, lambda x, y, z: (x, y, z),
                share, st.weld, FEXX, line=2 * k)
            b.weld(STIFFENER_WELD, b.select(name, lambda x, y, z: abs(
                abs(y) - back) < 1e-3 and z < e - 1e-3), along, leg, lambda x, y, z: (x, y, z),
                share, st.weld, FEXX, line=2 * k + 1)
            b.contact(name, lambda x, y, z: abs(z - low) < 1e-3, 2, 1, leg,
                      lambda x, y, z: abs(y) < shape.half + 1e-3, E_STEEL / shape.tf)

    # ---------------------------------------------------------------- below
    def _down(self, depth: float) -> float:
        """z at that depth in the support."""
        return self.level - self.up * depth

    def _column(self, b: _Builder, sup: SeatColumn) -> None:
        s, h, cap, col = self.seat, b.size, sup.cap, sup.column
        L, B, t = cap.length / 2, cap.width / 2, cap.thickness
        shape = col.shape
        xw, yw = ([k * v for v in (shape.d / 2, shape.d / 2 - shape.tf) for k in (-1, 1)],
                  [shape.tw / 2]) if isinstance(shape, IShape) else ([], [])
        if not col.web_along_beam:
            xw, yw = [shape.tw / 2, -shape.tw / 2] if xw else [], [v for v in xw if v > 0]
        x0 = s.offset
        xs = _lines([x0 + v for v in xw if abs(v) < L] + _merge(
            [*_around([x for x, _ in self.xy], self.d), self.a, self.b], h, [x0 - L, x0 + L]),
            x0 - L, x0 + L, 1.3 * h)
        ys = _lines([v for v in yw if v < B] + _merge(_around(
            [y for _, y in self.xy if y > 0], self.d), h, [0.0, B]), 0.0, B, 1.3 * h)
        grid = _Grid(b.nodes, 0)
        grid.fill(xs, _mirrored(ys), _layers(*sorted((self.level, self._down(t))), 2),
                  lambda *_: True)
        b.add(CAP, grid.cells, Steel(cap.Fy, cap.Fu), "link", role="cap")
        top, length = self._down(t), max(STUB * max(shape.d, shape.bf), 200.0)
        zs = sorted(top - self.up * v for v in [0.0, *_refined([], 0.0, length, (0.0, 4 * h),
                                                               1.5 * h)[1:]])
        if isinstance(shape, IShape):
            lines = self._w_stub(b, shape, col.web_along_beam, zs, top)
        else:
            lines = self._tube_stub(b, shape, col.web_along_beam, zs, top)
        for k, (ids, along, share) in enumerate(lines):
            b.weld(COLUMN_WELD, ids, along, CAP, lambda x, y, z: (x, y, z), share, sup.weld.size,
                   sup.weld.FEXX, line=k)
        end = top - self.up * length
        self.held = b.select(SUPPORT, lambda x, y, z: abs(z - end) < 1e-3)

    def _w_stub(self, b: _Builder, shape: IShape, along_x: bool, zs: list[float], top: float
                ) -> list:
        """Stub of a W column; the lines of its weld: (nodes, direction, share of a face)."""
        x0 = self.seat.offset
        depth, width = _w_section(shape, b.size, [], 2)

        def own(x, y) -> tuple[float, float]:
            """(along the depth, across it) of a point."""
            return (x - x0, y) if along_x else (y, x - x0)

        grid = _Grid(b.nodes, 0)
        xs, ys = (depth, width) if along_x else (width, depth)
        grid.fill([x0 + v for v in xs], ys, zs, lambda x, y, z: _in_section(shape, *own(x, y)))
        b.add(SUPPORT, grid.cells, _steel(shape), "column")
        inner = shape.d / 2 - shape.tf
        deep, wide = np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])
        if not along_x:
            deep, wide = wide, deep

        def web(x, y) -> bool:
            """The web goes up to the inner faces of the flanges: that is its fillet."""
            u, v = own(x, y)
            return abs(u) < inner + 1e-3 and abs(v) < shape.tw / 2 + 1e-3

        out = []
        for sign in (1.0, -1.0):
            out.append((b.select(SUPPORT, lambda x, y, z, sign=sign: abs(
                z - top) < 1e-3 and sign * own(x, y)[0] > inner - 1e-3 and not web(x, y)), wide,
                lambda x, y, z, sign=sign: (sign * own(x, y)[0] - inner) / shape.tf))
        out.append((b.select(SUPPORT, lambda x, y, z: abs(z - top) < 1e-3 and web(x, y)), deep,
                    lambda x, y, z: own(x, y)[1] / shape.tw + 0.5))
        return out

    def _tube_stub(self, b: _Builder, shape, along_x: bool, zs: list[float], top: float) -> list:
        """Stub of an HSS column; its fillet goes on the outer face only."""
        tube, x0, size = tube_of(shape), self.seat.offset, 1.3 * b.size
        if tube.is_round:
            n = 8 * max(4, math.ceil(tube.perimeter / 8 / size))
            s = np.arange(n) * tube.perimeter / n
        else:
            folds = [0.0, *tube.folds, tube.perimeter]
            s = np.concatenate([np.linspace(p, q, 1 + (3 if k % 2 else max(
                2, math.ceil((q - p) / size))))[:-1] for k, (p, q) in enumerate(
                    zip(folds, folds[1:], strict=False)) if q - p > 1e-6])
        p, normal = tube.outline(s)
        ids = np.zeros((len(zs), len(s), 3), int)
        for i, z in enumerate(zs):
            for j in range(len(s)):
                for k in range(3):
                    w, d = p[j] - normal[j] * tube.t * k / 2
                    x, y = (d, w) if along_x else (w, d)
                    b.nodes.append((float(x0 + x), float(y), float(z)))
                    ids[i, j, k] = len(b.nodes)
        after = np.roll(ids, -1, axis=1)
        cells = np.stack([q[i0:i1, :, k0:k1] for k0, k1 in ((0, -1), (1, None)) for q, i0, i1 in (
            (ids, 0, -1), (ids, 1, None), (after, 1, None), (after, 0, -1))], axis=-1)
        b.add(SUPPORT, cells.reshape(-1, 8), Steel(shape.material.Fy, shape.material.Fu), "column")
        row = int(np.argmin(np.abs(np.asarray(zs) - top)))
        # one straight line for each wall, or eight around a round tube
        angle = np.arctan2(normal[:, 1], normal[:, 0])
        parts = 8 if tube.is_round else 4
        which = np.round(angle / (2 * math.pi / parts)).astype(int) % parts
        out = []
        for k in range(parts):
            a = 2 * math.pi * k / parts
            w, d = -math.sin(a), math.cos(a)
            way = np.array([d, w, 0.0]) if along_x else np.array([w, d, 0.0])
            out.append((ids[row, which == k].ravel(), way, lambda *_: 1.0))
        return out

    def _beam(self, b: _Builder, sup: SeatBeam) -> None:
        s, h, beam = self.seat, b.size, sup.beam
        plate = s.plate
        wide = plate.width / 2 if plate is not None else self.half
        x0 = s.offset
        if sup.parallel:  # along the beam, from the middle of the seat
            half, bolts = s.length / 2, sorted({x - x0 for x, _ in self.xy})
            across = _around([y for _, y in self.xy], self.d)
        else:
            half, bolts = wide, sorted({y for _, y in self.xy})
            across = _around([x - x0 for x, _ in self.xy], self.d)
        keys = [-half, half, 0.0, *_around(bolts, self.d)]
        ts = max(10.0, beam.tw) if sup.stiffened else 0.0
        if ts:
            keys = [k for k in keys if abs(k) > ts / 2 + 0.2 * h] + [-ts / 2, ts / 2]
        far = half + beam.d
        low = -(half + 25.0) if sup.near_end else -far
        us = _refined(keys, low, far, (max(-half - 2 * h, low), half + 2 * h), 1.3 * h)
        depth, width = _w_section(beam, h, across, 1)

        def own(x, y) -> tuple[float, float]:
            """(along the beam, across it)."""
            return (x - x0, y) if sup.parallel else (y, x - x0)

        def solid(x, y, z) -> bool:
            u, v = own(x, y)
            return _in_section(beam, self._depth(z) - beam.d / 2, v) or abs(u) < ts / 2

        grid = _Grid(b.nodes, 0)
        # the flange with two layers is the one under the seat
        zs = sorted(self.level - self.up * (beam.d / 2 - v) for v in depth)
        xs, ys = (us, width) if sup.parallel else (width, us)
        grid.fill([x0 + v for v in xs], ys, zs, solid)
        b.add(SUPPORT, grid.cells, _steel(beam), "column")
        cuts = [far] if sup.near_end else [far, low]
        self.held = b.select(SUPPORT, lambda x, y, z: any(
            abs(own(x, y)[0] - u) < 1e-3 for u in cuts))

    def _depth(self, z: float) -> float:
        return self.up * (self.level - z)

    def _concrete(self, b: _Builder, sup: SeatConcrete) -> None:
        s, h = self.seat, 1.5 * b.size
        plate, x0 = s.plate, s.offset
        wide = plate.width / 2 if plate is not None else self.half
        big = max(s.length, 2 * wide)
        run, gage = (s.bolts.run / 2, s.bolts.gage / 2) if s.bolts is not None \
            else (s.length / 2, wide)

        def limit(seat: float, anchor: float, edge: float | None) -> float:
            """From the middle of the seat to the side of the block."""
            far = seat + 0.75 * big
            return far if edge is None else max(min(far, anchor + edge), seat + 1.0)

        e = sup.edges
        x_lo, x_hi = (limit(s.length / 2, run, v) for v in (e.bottom, e.top))
        y_lo, y_hi = (limit(wide, gage, v) for v in (e.left, e.right))
        deep = min(big, sup.depth or math.inf)
        xs = _refined([*_around([x - x0 for x, _ in self.xy], self.d), 0.0], -x_lo, x_hi,
                      (-s.length / 2, s.length / 2), h)
        ys = _refined([*_around([y for _, y in self.xy], self.d), 0.0], -y_lo, y_hi,
                      (-wide, wide), h)
        zs = _refined([], 0.0, deep, (0.0, min(3 * h, deep)), h)
        grid = _Grid(b.nodes, 0)
        grid.fill([x0 + x for x in xs], ys, sorted(self._down(v) for v in zs), lambda *_: True)
        steel = Steel(1e4, 1e4, E=concrete_modulus(sup.fc), nu=0.2)
        b.add(SUPPORT, grid.cells, steel, "concrete")
        self.held = b.select(SUPPORT, lambda x, y, z: abs(self._depth(z) - deep) < 1e-3)

    # ---------------------------------------------------------------- contact and bolts
    def _bearing(self, b: _Builder, chord: list[str]) -> None:
        s, sup = self.seat, self.seat.support
        master = CAP if isinstance(sup, SeatColumn) else SUPPORT
        t = s.plate.thickness if s.plate is not None else _shape(s.joint).tf
        stiffness = E_STEEL / t
        if isinstance(sup, SeatConcrete):
            stiffness = CONTACT * concrete_modulus(sup.fc) / (1.5 * b.size)
        body = b.bodies[master]
        top = body.xyz[np.abs(body.xyz[:, 2] - self.level) < 1e-3]
        (x0, y0), (x1, y1) = top[:, :2].min(axis=0), top[:, :2].max(axis=0)

        def on(x, y, z) -> bool:
            return max(self.a, x0) - 1e-3 < x < min(self.b, x1) + 1e-3 \
                and y0 - 1e-3 < y < y1 + 1e-3

        first = len(b.contacts)
        for name in [PLATE] if s.plate is not None else chord:
            b.contact(name, lambda x, y, z: abs(z - self.level) < 1e-3, 2, self.up, master, on,
                      stiffness)
        self.bearing = (first, len(b.contacts))
        if first == len(b.contacts):
            raise MeshError("the seat does not touch its support")

    def _bolts(self, b: _Builder, chord: list[str]) -> None:
        s, sup = self.seat, self.seat.support
        if s.bolts is None:
            return
        bolt, shape, pl = s.bolts.bolt, _shape(s.joint), s.plate
        grade = steel_grade(pl.grade, s.joint.library) if pl is not None else None
        parts = [(s.plate_t, grade.Fu)] if grade is not None else []
        if not s.through_plate:
            parts.append((shape.tf, shape.Fu))
        grip = sum(t for t, _ in parts)
        shear, other = bolt.Fnv * bolt.area, CAP
        if isinstance(sup, SeatColumn):
            parts.append((sup.cap.thickness, sup.cap.Fu))
            length = grip + sup.cap.thickness
        elif isinstance(sup, SeatBeam):
            other = SUPPORT
            parts.append((sup.beam.tf, sup.beam.material.Fu))
            length = grip + sup.beam.tf
        else:
            other, length = SUPPORT, grip + sup.hef
            m = bolt.material
            r = anchors.steel_shear(bolt.diameter, m.Fu, m.Fy or m.Fu, 1.0, grout_pad=sup.grout,
                                    method=Method.LRFD)
            shear = [x.value for x in r.steps if x.symbol == "V_{sa}"][-1]
        # the chord and its plate are one part in bearing
        own = sum(_bearing(bolt, t, Fu) for t, Fu in parts[:-1]) if not isinstance(
            sup, SeatConcrete) else math.inf
        r_ult = min(shear, own, *([_bearing(bolt, *parts[-1])] if parts else []))
        k = E_STEEL * bolt.area / length
        for i, (x, y) in enumerate(self.xy):
            part = PLATE if s.through_plate else self._of_side(chord, y)
            b.bolt(SLIDING if s.slide is not None else BOLTS, i, 2, (x, y, self.level), bolt,
                   part, other, FREE_SHEAR if s.slide is not None else r_ult, k, float(self.up),
                   depth=max(2.0 * grip, 4.0 * b.size),
                   through=(PLATE,) if pl is not None and not s.through_plate else ())


def build_model(seat: TrussSeat, size: float | None = None, fast: bool = False) -> SeatModel:
    """The joint with its seat and the support below."""
    parts = _Seat(seat)
    m = build_joint(seat.joint, size or (FAST_SIZE if fast else SIZE), end=parts.end())
    if seat.gusset_side:
        m.turn = (1.0, -1.0, -1.0)
    return SeatModel(**vars(m), held=parts.held, bearing=parts.bearing)
