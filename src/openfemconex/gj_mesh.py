# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Mesh of the CalculiX model of the truss joints with a gusset plate (:mod:`.gj_fem`).

A segment of the chord (two angles back to back, a WT or a rectangular HSS), the gusset and
the end of each member, made and joined as those of the braces (:mod:`.ar_mesh`), plus what
those do not have: angles welded to the gusset, and the joint of the gusset to the chord.
The segment of the chord goes half a depth past the gusset with plastic steel and then
grows, elastic, up to its two cut sections. The wall of an HSS has two elements through it,
which give the plastic moment of its face, and rounded corners.

Axes: x along the chord to the right from the node, y across the truss and z from the axis
of the chord towards the members (as in :mod:`.gusset_joint_scene`). Units: N, mm.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
from openconex.connections.bracing.brace import (
    BraceKind,
    Frame,
    _inside,
    frame_of,
    joint_of,
    steel_grade,
    whitmore,
)
from openconex.connections.truss.gusset_joint import (
    AngleChord,
    GussetJoint,
    HSSChord,
    TeeChord,
    _bolt_points,
    gusset_outline,
    placed_members,
)
from openconex.core.materials import ELECTRODES

from openfemconex.ar_fem import CJP
from openfemconex.ar_mesh import (
    FAST_SIZE,
    IMPERFECTION_MIN,
    IMPERFECTION_RATIO,
    ON_BRACE,
    SIZE,
    SLOT_CLEARANCE,
    JointModel,
    Terms,
    _bearing,
    _bow,
    _build_brace,
    _Builder,
    _centroid,
    _layers,
    _numbered,
    _Placed,
    _refined,
    _span,
    holed,
    pierced,
)
from openfemconex.gusset_joint_project import inside_depth, plate_outline
from openfemconex.hj_fem import tube_of
from openfemconex.hj_mesh import LAYERS
from openfemconex.holes import hole_diameter
from openfemconex.mesh import MeshError
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_tab_fem import K_CLAMP, _Grid, _lines

__all__ = ["CHORD_WELD", "ChordEnd", "GJModel", "build_model", "imperfection", "place"]

CHORD_WELD = "chord.weld"
"""Fillets, or PJP grooves, of the gusset to the chord."""
CHORD_BOLTS = "chord.bolts"
GUSSET = "gusset"
HSS_NEAR, HSS_FREE = 1.0, 2.5
"""Plastic length of an HSS chord past the gusset, and length up to its cut sections, over its
larger side: its face yields up to about half of its width past the gusset."""


@dataclass(kw_only=True)
class GJModel(JointModel):
    """The roles of ``brace_ends`` and the like are ``left``, ``middle`` and ``right``. The
    chord is the part, or the two parts, of kind ``beam``."""

    beam_ends: tuple[np.ndarray, np.ndarray]
    """Left and right cut sections of the chord."""
    beam_x: tuple[float, float]
    """x of each cut section."""
    axis: Terms
    """Weights of the nodes of the section of the chord at the node that give the motion of
    its axis; the load applied at the node is shared with them."""
    face: np.ndarray
    """Rows of nodes (middle of a welded face, middle of each side) of an HSS chord along the
    gusset: the face moves into the tube by the first one with respect to the other two."""
    open_end: int = 0
    """-1 or +1: the side of the chord that ends next to the gusset; 0 when it is continuous."""


@dataclass
class ChordEnd:
    """A chord that ends on the left, over the support of a truss (:mod:`.gj_seat_mesh`)."""

    x: float
    """Of its end."""
    keys: list[float]
    """More mesh lines along the chord."""
    across: list[float]
    """And across its outstanding legs or flange, from the plane of the truss."""
    join: Callable[[_Builder, list[str]], None]
    """Adds the support, once the chord (its parts) and the gusset are there."""


def place(joint: GussetJoint) -> dict[str, _Placed]:
    """The members by side, in global coordinates."""
    out = {}
    for side, m in placed_members(joint).items():
        f = frame_of(m, -m.offset)
        if side == "left":
            f = Frame((-f.wp[0], f.wp[1]), (-f.e[0], f.e[1]), (-f.n[0], f.n[1]))
        out[side] = _Placed(side, m, f, 0.0, 1.0, joint.chord.e, shared=GUSSET)
    return out


def imperfection(joint: GussetJoint) -> float:
    """Initial out-of-plane bow of the gusset where its members cover it [mm], as in
    :func:`.ar_mesh.imperfection`; all of them move with it."""
    members = placed_members(joint).values()
    amount = max(max(whitmore(m, -m.offset)[3] for m in members) * IMPERFECTION_RATIO,
                 IMPERFECTION_MIN)
    one_side = any(m.section.kind is BraceKind.ANGLE or m.lap is not None for m in members)
    return -amount if one_side else amount


# ------------------------------------------------------------------------- the chord
def _chord_keys(joint: GussetJoint) -> list[float]:
    """Mesh lines along the chord: the ends of the gusset and of its welds, the bolts and
    the node."""
    chord, um = joint.chord, joint.middle_edge
    keys = [0.0, -joint.left_edge, joint.right_edge]
    if isinstance(chord, AngleChord):
        if chord.bolts is not None:
            d = hole_diameter(chord.bolts.bolt.diameter)
            keys += [u + k * d / 2 for u, _ in _bolt_points(joint, chord) for k in (-1, 0, 1)]
        else:
            keys += [um + k * L / 2 for L in (chord.toe_length, chord.heel_length) if L > 0
                     for k in (-1, 1)]
    return keys


def _build_tee(b: _Builder, joint: GussetJoint, chord: TeeChord, xs: list[float], far,
               across: list[float]) -> None:
    h, z0, e = b.size, chord.e - chord.d, chord.e
    grid = _Grid(b.nodes, 0)
    half = _lines(across, chord.tw / 2, chord.bf / 2, 2.0 * h)
    grid.fill(xs, [-v for v in half[::-1]] + [0.0] + half,
              _layers(z0, z0 + chord.tf, 2)[:-1] + _lines([], z0 + chord.tf, e, 1.3 * h),
              lambda x, y, z: z < z0 + chord.tf or abs(y) < chord.tw / 2)
    mat = steel_grade(chord.grade, joint.library)
    b.add("chord", grid.cells, Steel(mat.Fy, mat.Fu), "beam", far)


def _build_angle_chord(b: _Builder, joint: GussetJoint, chord: AngleChord, xs: list[float], far,
                       poly: list, across: list[float]) -> None:
    """The two angles of the chord with their bolts and contacts with the gusset."""
    h, t, c = b.size, chord.t, joint.thickness / 2
    z0 = chord.e - chord.leg
    shape = chord._shape
    other = shape["d"] + shape["b"] - chord.leg
    mat, gus = steel_grade(chord.grade, joint.library), steel_grade(joint.grade, joint.library)
    points = [] if chord.bolts is None else _bolt_points(joint, chord)
    keys = []
    if chord.bolts is not None:
        d = hole_diameter(chord.bolts.bolt.diameter)
        keys = [chord.e + w + k * d / 2 for w in {w for _, w in points} for k in (-1, 0, 1)]
    zs = _layers(z0, z0 + t, 2)[:-1] + _span([z0 + t, chord.e, *keys], 1.3 * h)
    ys = _layers(c, c + t, 2)[:-1] + _lines(across, c + t, c + other, 1.5 * h)
    for k, side in enumerate((1.0, -1.0)):
        grid = _Grid(b.nodes, 0)
        grid.fill(xs, sorted(side * y for y in ys), zs,
                  lambda x, y, z: z < z0 + t or abs(y) < c + t)
        name = f"chord{k + 1}"
        b.add(name, grid.cells, Steel(mat.Fy, mat.Fu), "beam", far)
        if chord.bolts is not None:
            bolt = chord.bolts.bolt
            r_ult = min(bolt.Fnv * bolt.area, _bearing(bolt, t, mat.Fu),
                        _bearing(bolt, 2 * c, gus.Fu) / 2)
            for i, (u, w) in enumerate(points):
                b.bolt(CHORD_BOLTS, i, 1, (u, side * c, chord.e + w), bolt, name, GUSSET, r_ult,
                       K_CLAMP)
        b.contact(name, lambda x, y, z, y0=side * c: abs(y - y0) < 1e-3, 1, int(side), GUSSET,
                  lambda x, y, z: _inside(poly, (x, z - chord.e)), E_STEEL / t)


def _build_tube(b: _Builder, joint: GussetJoint, chord: HSSChord, xs: list[float], far
                ) -> np.ndarray:
    """The HSS chord; returns the rows of :attr:`GJModel.face`."""
    tube, h = tube_of(chord.shape), b.size
    foot = [0.0, joint.thickness / 2, joint.thickness / 2 + chord.weld]
    arc = math.pi * tube.radius / 2
    if foot[-1] > tube.flat:
        raise MeshError("the fillets of the gusset do not fit on the flat part of the chord")

    def quarter(fine: float, first: list[float]) -> list[float]:
        """Lengths around the tube from the middle of a face to that of the side."""
        out = _lines(first, 0.0, first[-1], fine)[:-1] if len(first) > 1 else []
        out += _lines([], first[-1], tube.flat, fine)
        out += [tube.flat + arc * k / 3 for k in (1, 2)]
        return out + _lines([], tube.flat + arc, tube.flat + arc + tube.side, max(fine, 1.3 * h))

    fine = min(h, tube.t * h / SIZE)
    top = quarter(fine, foot)
    low = quarter(fine, foot) if chord.through else quarter(max(fine, 1.3 * h), [0.0])
    around = tube.perimeter / 2
    half = top + [around - v for v in low[::-1][1:]]  # from the top to the bottom
    s = np.array(half + [2 * around - v for v in half[-2:0:-1]])
    out, normal = tube.outline(s + 1.5 * around)  # the outline starts at a side, by the bottom
    ids = np.zeros((len(xs), len(s), LAYERS + 1), int)
    for i, x in enumerate(xs):
        for j in range(len(s)):
            for k in range(LAYERS + 1):
                y, z = out[j] - normal[j] * tube.t * k / LAYERS
                b.nodes.append((x, float(y), float(z)))
                ids[i, j, k] = len(b.nodes)
    after = np.roll(ids, -1, axis=1)
    cells = np.stack([q[i0:i1, :, k0:k1] for k0, k1 in ((0, -1), (1, None)) for q, i0, i1 in (
        (ids, 0, -1), (ids, 1, None), (after, 1, None), (after, 0, -1))], axis=-1).reshape(-1, 8)
    mat = steel_grade(chord.shape.grade, joint.library)
    b.add("chord", cells, Steel(mat.Fy, mat.Fu), "beam", far)
    side = len(top) - 1
    on = [i for i, x in enumerate(xs) if -joint.left_edge - 1e-3 < x < joint.right_edge + 1e-3]
    faces = [0, len(half) - 1] if chord.through else [0]
    return np.array([(ids[i, j, 0], ids[i, side, 0], ids[i, len(s) - side, 0])
                     for j in faces for i in on])


def _weld_chord(b: _Builder, joint: GussetJoint) -> None:
    """Welds of the gusset to the chord."""
    chord, along = joint.chord, np.array([1.0, 0.0, 0.0])
    FEXX = ELECTRODES[joint.electrode].FEXX
    if isinstance(chord, HSSChord):
        # each fillet pulls from the middle of its leg on the face of the tube
        c, out = joint.thickness / 2, chord.weld / 2
        for j, level in enumerate((chord.e, -chord.e) if chord.through else (chord.e,)):
            for k, side in enumerate((1.0, -1.0)):
                ids = b.select(GUSSET, lambda x, y, z, level=level, side=side: abs(
                    z - level) < 1e-3 and abs(y - side * c) < 1e-3)
                b.weld(CHORD_WELD, ids, along, "chord",
                       lambda x, y, z, side=side: (x, y + side * out, z), lambda *_: 1.0,
                       chord.weld, FEXX, line=2 * j + k)
        return
    if isinstance(chord, TeeChord):
        ids = b.select(GUSSET, lambda x, y, z: abs(z - chord.e) < 1e-3)
        half = chord.tw / 2
        b.weld(CJP if chord.throat <= 0 else CHORD_WELD, ids, along, "chord",
               lambda x, y, z: (x, min(max(y, -half), half), z), lambda *_: 1.0,
               chord.throat or joint.thickness, FEXX)
        return
    assert isinstance(chord, AngleChord)
    if chord.bolts is not None:
        return
    um, c = joint.middle_edge, joint.thickness / 2
    lines = [(chord.toe_length or joint.length, chord.e)]
    if chord.heel_length > 0:
        lines.append((chord.heel_length, chord.e - chord.leg))
    for k in (0, 1):
        for j, (length, level) in enumerate(lines):
            ids = b.select(f"chord{k + 1}", lambda x, y, z, length=length, level=level: abs(
                z - level) < 1e-3 and abs(abs(y) - c) < 1e-3 and abs(x - um) < length / 2 + 1e-3)
            # the gusset may end short of the heels: its element is extended to the line
            b.weld(CHORD_WELD, ids, along, GUSSET, lambda x, y, z: (x, y, z), lambda *_: 1.0,
                   chord.weld, FEXX, line=2 * k + j, reach=max(chord.recess, 0.0) + 4.0)


# ------------------------------------------------------------------------- the members
def _build_welded_angles(b: _Builder, joint: GussetJoint, p: _Placed, end: float, poly,
                         FEXX: float) -> None:
    """One or two angles with fillets to the gusset along the heel and the toe of their
    connected legs and, if any, across their end."""
    m, h = p.brace, b.size
    sec, w, c = m.section, m.fillets, m.gusset.thickness / 2
    assert w is not None
    t, down, up = sec.t, m.axis_heel, sec.leg - m.axis_heel
    double = sec.kind is BraceKind.DOUBLE_ANGLE
    near = joint_of(m).s_start + m.gusset.edge + sec.leg
    stops = [m.tip + w.heel, m.tip + w.toe]
    ss = _refined(stops, m.tip, end, (m.tip, min(near, end)), 1.3 * h)
    for v in stops:  # the ends of the fillets are lines of the mesh
        ss[int(np.argmin(np.abs(np.asarray(ss) - v)))] = v
    ts = _layers(-down, -down + t, 2)[:-1] + _span([-down + t, up], 1.3 * h)
    ys = _layers(c, c + t, 2)[:-1] + _lines([], c + t, c + sec.width, 1.5 * h)
    steel = steel_grade(m.grade, joint.library)
    along = np.array([p.frame.e[0], 0.0, p.frame.e[1]])
    across = np.array([p.frame.n[0], 0.0, p.frame.n[1]])
    line = 0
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
        b.add(name, grid.cells, Steel(steel.Fy, steel.Fu), "brace",
              lambda x, y, z: p.axis(x, z)[0] > near, p.role)
        b.contact(name, lambda x, y, z, y0=side * c: abs(y - y0) < 1e-3, 1, int(side),
                  p.gusset, lambda x, y, z: _inside(poly, p.local(x, z)), E_STEEL / t)

        def on_line(x, y, z, level: float, length: float, y0=side * c) -> bool:
            s, v = p.axis(x, z)
            return abs(y - y0) < 1e-3 and abs(v - level) < 1e-3 and s < m.tip + length + 1e-3

        fillets: list[tuple[Any, np.ndarray]] = [
            (lambda x, y, z, f=on_line: f(x, y, z, -down, w.heel), along),
            (lambda x, y, z, f=on_line: f(x, y, z, up, w.toe), along)]
        if w.end:
            def on_end(x, y, z, y0=side * c) -> bool:
                s, v = p.axis(x, z)
                return abs(y - y0) < 1e-3 and s < m.tip + 1e-3 and -down + 1e-3 < v < up - 1e-3

            fillets.append((on_end, across))
        for test, way in fillets:
            b.weld(f"{p.role}.brace", b.select(name, test), way, p.gusset,
                   lambda x, y, z: (x, y, z), lambda *_: 1.0, m.weld, FEXX, mean=True, line=line)
            line += 1


def _build_member(b: _Builder, joint: GussetJoint, p: _Placed, poly: list, FEXX: float):
    """(nodes of the cut section, its centroid, length from the start of the joint) of the
    end of a member, as :func:`.ar_mesh._build_brace`."""
    m = p.brace
    if m.fillets is None:
        return _build_brace(b, joint, p, poly, lambda x, y, z: _inside(poly, p.local(x, z)), FEXX)
    j, sec = joint_of(m), m.section
    end = j.s_start + m.gusset.edge + SLOT_CLEARANCE + 2.0 * max(sec.width, sec.leg)
    _build_welded_angles(b, joint, p, end, poly, FEXX)
    ids = np.concatenate([b.select(q.name, lambda x, y, z: abs(p.axis(x, z)[0] - end) < 1e-3)
                          for q in b.parts if q.kind == "brace" and q.role == p.role])
    ct, cy = _centroid(p)
    return ids, p.along(end, ct, cy), end - j.s_start


# ------------------------------------------------------------------------- everything
def _axis_weights(b: _Builder, names: list[str], at: float = 0.0) -> Terms:
    """Weights of the nodes of the chord at the node (x = ``at``) that reproduce any linear
    field on the axis of the chord, of least norm."""
    ids = np.concatenate([b.select(n, lambda x, y, z: abs(x - at) < 1e-3) for n in names])
    if not len(ids):
        raise MeshError("no section of the chord at the node of the joint")
    xyz = np.asarray([b.nodes[i - 1] for i in ids])
    A = np.vstack([np.ones(len(ids)), xyz[:, 1] / 100, xyz[:, 2] / 100])
    w = A.T @ np.linalg.solve(A @ A.T, np.array([1.0, 0.0, 0.0]))
    return [(int(i), float(v)) for i, v in zip(ids, w, strict=True)]


def _plate_mesh(joint: GussetJoint, size: float, holes=()) -> tuple[np.ndarray, np.ndarray]:
    """Nodes (u, w) and quadrilaterals of the gusset. A gusset that passes through an HSS goes
    on past its edge in rows, with nodes on both faces of the tube."""
    chord = joint.chord
    if not (isinstance(chord, HSSChord) and chord.through):
        return pierced(plate_outline(joint), size, holes)
    uw, quads = pierced(gusset_outline(joint), size, holes)
    edge = np.nonzero(np.abs(uw[:, 1]) < 1e-3)[0]
    edge = edge[np.argsort(uw[edge, 0])]
    rows, last = [], edge
    levels = _lines([chord.shape.d], 0.0, inside_depth(joint), size)[1:]
    for w in levels:
        new = np.arange(len(edge)) + len(uw)
        uw = np.vstack([uw, np.column_stack([uw[edge, 0], np.full(len(edge), -w)])])
        rows.append(np.column_stack([new[:-1], new[1:], last[1:], last[:-1]]))
        last = new
    return uw, np.vstack([quads, *rows])


def build_model(joint: GussetJoint, size: float | None = None, fast: bool = False,
                open_end: int = 0, end: ChordEnd | None = None) -> GJModel:
    """Chord, gusset, ends of the members and the welds and bolts that join them. ``open_end``:
    the side where the chord ends (:attr:`GJModel.open_end`), with ``HSSChord.end``. ``end``:
    of the chord of any kind that ends over its support."""
    return holed(size or (FAST_SIZE if fast else SIZE),
                 lambda b: _assemble(b, joint, open_end, end))


def _assemble(b: _Builder, joint: GussetJoint, open_end: int, end: ChordEnd | None) -> GJModel:
    chord = joint.chord
    h, t = b.size, joint.thickness
    hollow = isinstance(chord, HSSChord)
    poly = plate_outline(joint)
    uw, quads = _plate_mesh(joint, h, b.openings(GUSSET, lambda x, z: (x, z - chord.e)))
    for y in (-t / 2, 0.0, t / 2):
        b.nodes += [(u, y, chord.e + w) for u, w in uw]
    n, ids = len(uw), 1 + quads
    mat = steel_grade(joint.grade, joint.library)
    b.add(GUSSET, np.vstack([np.hstack([ids + k * n, ids + (k + 1) * n]) for k in (0, 1)]),
          Steel(mat.Fy, mat.Fu), "gusset", role="joint")
    keys = _chord_keys(joint)
    if isinstance(chord, HSSChord):
        depth, short, long = max(chord.shape.d, chord.shape.width), HSS_NEAR, HSS_FREE
    else:
        depth, short, long = chord.leg if isinstance(chord, AngleChord) else chord.d, 0.5, 1.5
    near = [min(keys) - short * depth, max(keys) + short * depth]
    ends_x = [min(keys) - long * depth, max(keys) + long * depth]
    if hollow and open_end:
        k = 0 if open_end < 0 else 1
        stop = max(min(chord.end or 0.0, long * depth), h)
        ends_x[k] = keys[1 + k] + open_end * stop
        near[k] = max(near[0], ends_x[0]) if k == 0 else min(near[1], ends_x[1])
    if end is not None:
        keys += end.keys
        near = [end.x, max(near[1], max(keys) + short * depth)]
        ends_x = [end.x, max(ends_x[1], max(keys) + long * depth)]
    cuts = (ends_x[0], ends_x[1])
    xs = _refined(keys, *cuts, (near[0], near[1]), 1.3 * h)
    k = int(np.argmin(np.abs(xs)))
    if cuts[0] < -1.0 or end is None:
        xs[k] = 0.0
    axis = xs[k]

    def far(x, y, z) -> bool:
        return not near[0] <= x <= near[1]

    face, across = np.zeros((0, 3), int), end.across if end is not None else []
    if isinstance(chord, AngleChord):
        _build_angle_chord(b, joint, chord, xs, far, poly, across)
    elif isinstance(chord, HSSChord):
        face = _build_tube(b, joint, chord, xs, far)
    else:
        assert isinstance(chord, TeeChord)
        _build_tee(b, joint, chord, xs, far, across)
    _weld_chord(b, joint)
    names = [p.name for p in b.parts if p.kind == "beam"]
    if end is not None:
        end.join(b, names)
    placed, ends, points, axes, lengths = place(joint), {}, {}, {}, {}
    for side, p in placed.items():
        ends[side], points[side], lengths[side] = _build_member(
            b, joint, p, poly, ELECTRODES[p.brace.electrode].FEXX)
        axes[side] = (p.frame.e[0], p.frame.e[1])
    # ---- the initial bow of the gusset with its members
    bow, xyz = imperfection(joint), np.asarray(b.nodes, dtype=float)
    moved = xyz.copy()
    plate = b.bodies[GUSSET].ids
    moved[plate - 1, 1] += bow * np.max(
        [_bow(p, -math.inf, 0.0, joint_of(p.brace).half_width + p.brace.gusset.side,
              xyz[plate - 1]) for p in placed.values()], axis=0)
    on = np.unique(np.concatenate([q.cells.ravel() for q in b.parts if q.kind in ON_BRACE]))
    moved[on - 1, 1] += bow
    points = {k: (x, y + bow, z) for k, (x, y, z) in points.items()}
    nodes, equations, contacts = _numbered(b, moved)
    sections = [np.concatenate([b.select(q, lambda x, y, z, at=at: abs(x - at) < 1e-3)
                                for q in names]) for at in cuts]
    return GJModel(
        nodes=nodes, mesh_nodes=len(xyz), parts=b.parts, equations=equations, bolts=b.bolts,
        welds=b.welds, contacts=contacts, brace_ends=ends, brace_points=points,
        brace_axes=axes, brace_lengths=lengths, size=h, bow=dict.fromkeys(placed, bow),
        beam_ends=(sections[0], sections[1]), beam_x=cuts, axis=_axis_weights(b, names, axis),
        face=face, open_end=-1 if end is not None else open_end if hollow else 0)
