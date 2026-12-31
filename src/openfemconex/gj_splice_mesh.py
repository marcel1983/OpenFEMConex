# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Mesh of the CalculiX model of a truss joint whose chord is spliced at the gusset
(:mod:`.gj_splice_fem`).

The gusset, the members and their fasteners are those of :mod:`.gj_mesh`. The chord is in two
pieces that end at the cut without touching each other, each one meshed along its own axis, so
that they may differ in size and in slope. The plate under the outstanding legs, or on the
flange of a WT, is one part across the cut, bent there when the chord is; the filler under a
shallower piece is part of it.

Axes: those of :mod:`.gj_mesh`, with z from the axis of the left piece. Along each piece, s
goes from the cut and t from its heel towards the gusset, as in the engine. Units: N, mm.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from openconex.connections.bracing.brace import _inside, steel_grade
from openconex.connections.splice.splice import filler_factor
from openconex.connections.truss.chord_splice import (
    ChordPiece,
    SplicedChordJoint,
    _Axes,
    _axes,
)
from openconex.connections.truss.gusset_joint import AngleChord, TeeChord
from openconex.core.materials import ELECTRODES

from openfemconex.ar_fem import CJP
from openfemconex.ar_mesh import (
    FAST_SIZE,
    ON_BRACE,
    SIZE,
    JointModel,
    Terms,
    _bearing,
    _bow,
    _Builder,
    _layers,
    _numbered,
    _refined,
    _span,
    holed,
    joint_of,
    pierced,
)
from openfemconex.gj_mesh import GUSSET, _build_member, imperfection, place
from openfemconex.holes import hole_diameter
from openfemconex.mesh import MeshError
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_tab_fem import K_CLAMP, _Grid, _lines
from openfemconex.truss_end_project import plate_run, spliced_plate_outline

__all__ = ["PLATE", "SpliceModel", "build_model", "plate_group", "stations",
           "web_group"]

PLATE = "plate"
"""Part of the plate on the outstanding legs or on the flange."""
NEAR, FREE = 0.5, 1.5
"""Plastic length of a piece past its last fastener and length up to its cut section, over its
depth."""


def web_group(side: str) -> str:
    """Welds or bolts of a piece to the gusset."""
    return f"chord_{side}.web"


def plate_group(side: str) -> str:
    """Welds or bolts of the plate to a piece."""
    return f"chord_{side}.plate"


@dataclass(kw_only=True)
class SpliceModel(JointModel):
    """The roles of ``brace_ends`` are ``left``, ``middle`` and ``right``; the pieces of the
    chord are the parts of kind ``beam``."""

    beam_ends: dict[str, np.ndarray]
    """Outer cut section of each piece."""
    beam_points: dict[str, tuple[float, float]]
    """(u, w) of the centroid of each one, in the axes of the engine."""
    axis: Terms
    """Weights of the nodes of the gusset around the node of the joint that give the motion of
    that point; the load applied at the node is shared with them."""


def _on_piece(b: _Builder, ax: _Axes, node: float, first: int) -> None:
    """Move the nodes added after ``first`` from (s, y, t) to the axes of the model."""
    for i in range(first, len(b.nodes)):
        s, y, t = b.nodes[i]
        u, w = ax.at(s, t)
        b.nodes[i] = (u, y, node + w)


def _local(ax: _Axes, node: float) -> Callable[[float, float], tuple[float, float]]:
    return lambda x, z: ax.of((x, z - node))


def _normal(ax: _Axes) -> tuple[float, float, float] | int:
    """Direction from the plate to the chord: an axis of the model without slope."""
    return 2 if abs(ax.n[0]) < 1e-9 else (ax.n[0], 0.0, ax.n[1])


def _frame(ax: _Axes) -> np.ndarray | None:
    """Axes of the bolts through the outstanding legs of a piece with slope."""
    if abs(ax.n[0]) < 1e-9:
        return None
    e = np.array([ax.n[1], 0.0, -ax.n[0]])
    return np.array([e, [0.0, 1.0, 0.0], [ax.n[0], 0.0, ax.n[1]]])


def _plate_bolts(joint: SplicedChordJoint, side: str) -> list[tuple[float, float]]:
    """(s, y) of the bolts of the plate to a piece."""
    p = joint.pieces[side]
    b = getattr(joint.plate, side).bolts if joint.plate is not None else None
    if b is None:
        return []
    back = joint.base.thickness / 2 if isinstance(p.chord, AngleChord) else 0.0
    return [(p.setback + b.end + i * b.pitch, k * (back + b.gage_heel + n * b.gage))
            for i in range(b.rows) for n in range(b.lines) for k in (1, -1)]


def _web_bolts(p: ChordPiece) -> list[tuple[float, float]]:
    """(s, t) of the bolts of a piece to the gusset."""
    c = p.chord
    b = c.bolts if isinstance(c, AngleChord) else None
    if b is None:
        return []
    assert isinstance(c, AngleChord)
    return [(p.setback + b.end + i * b.pitch, c.heel + k * b.gage)
            for i in range(b.rows) for k in range(b.lines)]


def _fillets(p: ChordPiece) -> list[tuple[float, float]]:
    """(length, level) of the fillets of each angle to the gusset, from the end of the piece."""
    c = p.chord
    if not isinstance(c, AngleChord) or c.bolts is not None:
        return []
    out = [(c.toe_length or p.reach - p.setback, p.depth)]
    return out + ([(c.heel_length, 0.0)] if c.heel_length > 0 else [])


def stations(joint: SplicedChordJoint, side: str) -> list[float]:
    """Mesh lines along a piece: its fasteners and the ends of the gusset and of the plate."""
    p = joint.pieces[side]
    keys = [p.setback, p.reach]
    keys += [p.setback + n for n, _ in _fillets(p)]
    if isinstance(p.chord, AngleChord) and p.chord.bolts is not None:
        d = hole_diameter(p.chord.bolts.bolt.diameter)
        keys += [s + k * d / 2 for s, _ in _web_bolts(p) for k in (-1, 0, 1)]
    if joint.plate is not None:
        keys.append(plate_run(joint, side))
        b = getattr(joint.plate, side).bolts
        if b is not None:
            r = hole_diameter(b.bolt.diameter) / 2
            keys += [s + k * r for s, _ in _plate_bolts(joint, side) for k in (-1, 0, 1)]
    return sorted({round(v, 4) for v in keys if v >= p.setback - 1e-6})


def _build_piece(b: _Builder, joint: SplicedChordJoint, side: str, node: float) -> list[str]:
    """One piece of the chord; the names of its parts."""
    p, ax, h, tg = joint.pieces[side], _axes(joint, side), b.size, joint.base.thickness
    c, keys = p.chord, stations(joint, side)
    end = keys[-1] + FREE * p.depth
    near = keys[-1] + NEAR * p.depth
    ss = _refined(keys, keys[0], end, (keys[0], near), 1.3 * h)
    of, mat = _local(ax, node), steel_grade(c.grade, joint.library)
    steel = Steel(mat.Fy, mat.Fu)
    bolts = _plate_bolts(joint, side)
    d = hole_diameter(getattr(joint.plate, side).bolts.bolt.diameter) if bolts else 0.0
    lines = [y + k * d / 2 for _, y in bolts if y > 0 for k in (-1, 0, 1)]

    def far(x, y, z) -> bool:
        return of(x, z)[0] > near

    tf, half = p.flange
    if isinstance(c, TeeChord):
        first, grid = len(b.nodes), _Grid(b.nodes, 0)
        ys = _lines(lines, c.tw / 2, half, 2.0 * h)
        grid.fill(ss, [-v for v in ys[::-1]] + [0.0] + ys,
                  _layers(0.0, tf, 2)[:-1] + _lines([], tf, c.d, 1.3 * h),
                  lambda s, y, t: t < tf or abs(y) < c.tw / 2)
        _on_piece(b, ax, node, first)
        b.add(f"chord_{side}", grid.cells, steel, "beam", far)
        return [f"chord_{side}"]
    assert isinstance(c, AngleChord)
    y0, names = tg / 2, []
    holes = [t + k * hole_diameter(c.bolts.bolt.diameter) / 2 for _, t in _web_bolts(p)
             for k in (-1, 0, 1)] \
        if c.bolts is not None else []
    ts = _layers(0.0, tf, 2)[:-1] + _span([tf, p.depth, *holes], 1.3 * h)
    ys = _layers(y0, y0 + tf, 2)[:-1] + _lines(lines, y0 + tf, y0 + half, 1.5 * h)
    for k, sign in enumerate((1.0, -1.0)):
        first, grid = len(b.nodes), _Grid(b.nodes, 0)
        grid.fill(ss, sorted(sign * y for y in ys), ts,
                  lambda s, y, t: t < tf or abs(y) < y0 + tf)
        _on_piece(b, ax, node, first)
        name = f"chord_{side}{k + 1}"
        b.add(name, grid.cells, steel, "beam", far)
        names.append(name)
    return names


def _join_web(b: _Builder, joint: SplicedChordJoint, side: str, node: float, names: list[str],
              poly: list) -> None:
    """Welds, or bolts and contact, of a piece to the gusset."""
    p, ax, base = joint.pieces[side], _axes(joint, side), joint.base
    c, y0, of = p.chord, base.thickness / 2, _local(ax, node)
    along, FEXX = np.array([ax.d[0], 0.0, ax.d[1]]), ELECTRODES[joint.electrode].FEXX
    group = web_group(side)
    if isinstance(c, TeeChord):
        half = c.tw / 2

        def on_edge(x, y, z) -> bool:
            s, t = of(x, z)
            return abs(t - p.depth) < 1e-3 and p.setback - 1e-3 < s < p.reach + 1e-3

        b.weld(CJP if c.throat <= 0 else group, b.select(GUSSET, on_edge), along, names[0],
               lambda x, y, z: (x, min(max(y, -half), half), z), lambda *_: 1.0,
               c.throat or base.thickness, FEXX, line=0 if side == "left" else 1)
        return
    assert isinstance(c, AngleChord)
    st, gs = steel_grade(c.grade, joint.library), steel_grade(base.grade, joint.library)
    for k, (name, sign) in enumerate(zip(names, (1.0, -1.0), strict=True)):
        if c.bolts is not None:
            bolt = c.bolts.bolt
            r_ult = min(bolt.Fnv * bolt.area, _bearing(bolt, c.t, st.Fu),
                        _bearing(bolt, base.thickness, gs.Fu) / 2)
            for i, (s, t) in enumerate(_web_bolts(p)):
                u, w = ax.at(s, t)
                b.bolt(group, i, 1, (u, sign * y0, node + w), bolt, name, GUSSET, r_ult, K_CLAMP)
        for j, (length, level) in enumerate(_fillets(p)):

            def on_line(x, y, z, length=length, level=level) -> bool:
                s, t = of(x, z)
                return abs(t - level) < 1e-3 and abs(abs(y) - y0) < 1e-3 \
                    and s < p.setback + length + 1e-3

            # the gusset may end short of the heels: its element is extended to the line
            b.weld(group, b.select(name, on_line), along, GUSSET, lambda x, y, z: (x, y, z),
                   lambda *_: 1.0, c.weld, FEXX, line=2 * k + j, reach=max(c.recess, 0.0) + 4.0)
        b.contact(name, lambda x, y, z, at=sign * y0: abs(y - at) < 1e-3, 1, int(sign), GUSSET,
                  lambda x, y, z: _inside(poly, (x, z - node)), E_STEEL / c.t)


def _build_plate(b: _Builder, joint: SplicedChordJoint, node: float) -> None:
    """The plate across the cut, with its fillers, in two layers."""
    pl, h = joint.plate, b.size
    assert pl is not None
    axes = {s: _axes(joint, s) for s in joint.pieces}
    fill = dict(zip(("left", "right"), joint.filler, strict=True))
    steel = steel_grade(pl.grade, joint.library)
    bolts = [q for s in joint.pieces for q in _plate_bolts(joint, s)]
    sizes = [hole_diameter(getattr(pl, s).bolts.bolt.diameter) for s in joint.pieces
             if getattr(pl, s).bolts is not None]
    lines = sorted({round(y + k * max(sizes) / 2, 4) for _, y in bolts for k in (-1, 0, 1)}) \
        if bolts else []
    half = [v for v in lines if 0 < v < pl.width / 2]
    ys = _lines(half, 0.0, pl.width / 2, 1.5 * h)
    ys = [-v for v in ys[:0:-1]] + ys
    way = {"left": -1.0, "right": 1.0}
    ss: list[float] = [0.0]
    for side, k in way.items():
        run = plate_run(joint, side)
        keys = [v for v in stations(joint, side) if v <= run + 1e-6]
        ss += [k * v for v in _lines(keys, 0.0, run, 1.3 * h)[1:]]
    first, grid = len(b.nodes), _Grid(b.nodes, 0)
    levels = _layers(-pl.thickness, 0.0, 2)
    grid.fill(sorted(ss), ys, levels, lambda *_: True)
    for side, k in way.items():
        if fill[side] > 0:
            grid.fill([v for v in sorted(ss) if k * v >= joint.pieces[side].setback - 1e-6], ys,
                      [0.0, fill[side]], lambda *_: True)
    slopes = {s: math.radians(p.slope) for s, p in joint.pieces.items()}
    for i in range(first, len(b.nodes)):
        s, y, t = b.nodes[i]
        if abs(s) < 1e-6:  # the fold: a vertical section, shared by both sides
            w = np.mean([axes[q].o[1] + (t - fill[q]) / math.cos(slopes[q]) for q in way])
            b.nodes[i] = (joint.cut, y, node + float(w))
        else:
            side = "left" if s < 0 else "right"
            u, w = axes[side].at(abs(s), t - fill[side])
            b.nodes[i] = (u, y, node + w)
    b.add(PLATE, grid.cells, Steel(steel.Fy, steel.Fu), "link", role="chord_plate")


def _join_plate(b: _Builder, joint: SplicedChordJoint, side: str, node: float,
                names: list[str]) -> None:
    """Fasteners of the plate to a piece and the contact between both."""
    pl, p, ax = joint.plate, joint.pieces[side], _axes(joint, side)
    assert pl is not None
    fasteners, of = getattr(pl, side), _local(ax, node)
    tf, group = p.flange[0], plate_group(side)
    st, ps = steel_grade(p.chord.grade, joint.library), steel_grade(pl.grade, joint.library)
    run, half = plate_run(joint, side), pl.width / 2

    def of_leg(y: float) -> str:
        return names[0] if len(names) == 1 or y > 0 else names[1]

    if fasteners.bolts is not None:
        bolt = fasteners.bolts.bolt
        fill = joint.filler[0 if side == "left" else 1]
        r_ult = min(filler_factor(fill, joint.filler_developed) * bolt.Fnv * bolt.area,
                    _bearing(bolt, tf, st.Fu), _bearing(bolt, pl.thickness, ps.Fu))
        k_axial = E_STEEL * bolt.area / (tf + fill + pl.thickness)
        for i, (s, y) in enumerate(_plate_bolts(joint, side)):
            u, w = ax.at(s, 0.0)
            b.bolt(group, i, 2, (u, y, node + w), bolt, of_leg(y), PLATE, r_ult, k_axial,
                   frame=_frame(ax), depth=1.5 * (tf + fill + pl.thickness))
    else:
        FEXX, along = ELECTRODES[joint.electrode].FEXX, np.array([ax.d[0], 0.0, ax.d[1]])
        for k, sign in enumerate((1.0, -1.0)):
            def on_side(x, y, z, sign=sign) -> bool:
                s, t = of(x, z)
                return abs(y - sign * half) < 1e-3 and abs(t) < 1e-3 and \
                    (s - p.setback) * (p.setback + fasteners.length - s) > -1e-2

            b.weld(group, b.select(PLATE, on_side), along, of_leg(sign),
                   lambda x, y, z: (x, y, z), lambda *_: 1.0, fasteners.weld, FEXX, line=k)

    def under(x, y, z) -> bool:
        return of(x, z)[0] < run + 1e-3 and abs(y) < half + 1e-3

    for name in names:
        b.contact(name, lambda x, y, z: abs(of(x, z)[1]) < 1e-3, _normal(ax), 1, PLATE, under,
                  E_STEEL / tf)


def _node_weights(b: _Builder) -> Terms:
    """Weights of the nodes of the gusset next to the node of the joint that reproduce any
    linear field there, of least norm."""
    body = b.bodies[GUSSET]
    for r in (1.5, 2.0, 3.0, 4.0):
        near = np.abs(body.xyz[:, 0]) < r * b.size
        if near.any():
            low = body.xyz[near, 2].min()
            near &= body.xyz[:, 2] < max(low, 0.0) + r * b.size
            q = body.xyz[near]
            A = np.vstack([np.ones(len(q)), q.T / 100])
            if len(q) >= 8 and np.linalg.matrix_rank(A, tol=1e-3) == 4:
                w = A.T @ np.linalg.solve(A @ A.T, np.array([1.0, 0.0, 0.0, 0.0]))
                return [(int(i), float(v)) for i, v in zip(body.ids[near], w, strict=True)]
    raise MeshError("no part of the gusset at the node of the joint")


def build_model(joint: SplicedChordJoint, size: float | None = None,
                fast: bool = False) -> SpliceModel:
    """Both pieces of the chord, their plate, the gusset, the ends of the members and the welds
    and bolts that join them."""
    return holed(size or (FAST_SIZE if fast else SIZE), lambda b: _assemble(b, joint))


def _assemble(b: _Builder, joint: SplicedChordJoint) -> SpliceModel:
    base = joint.base
    node, t = base.chord.e, base.thickness
    poly = spliced_plate_outline(joint)
    uw, quads = pierced(poly, b.size, b.openings(GUSSET, lambda x, z: (x, z - node)))
    for y in (-t / 2, 0.0, t / 2):
        b.nodes += [(u, y, node + w) for u, w in uw]
    n, ids = len(uw), 1 + quads
    mat = steel_grade(base.grade, joint.library)
    b.add(GUSSET, np.vstack([np.hstack([ids + k * n, ids + (k + 1) * n]) for k in (0, 1)]),
          Steel(mat.Fy, mat.Fu), "gusset", role="joint")
    names = {side: _build_piece(b, joint, side, node) for side in joint.pieces}
    if joint.plate is not None:
        _build_plate(b, joint, node)
    cuts, points = {}, {}
    for side, p in joint.pieces.items():
        _join_web(b, joint, side, node, names[side], poly)
        if joint.plate is not None:
            _join_plate(b, joint, side, node, names[side])
        ax = _axes(joint, side)
        of = _local(ax, node)
        far = stations(joint, side)[-1] + FREE * p.depth
        cuts[side] = np.concatenate([b.select(q, lambda x, y, z, of=of, far=far: abs(
            of(x, z)[0] - far) < 1e-2) for q in names[side]])
        points[side] = ax.at(far, p.y)
    axis = _node_weights(b)
    placed, ends, tips, axes, lengths = place(base), {}, {}, {}, {}
    for side, m in placed.items():
        ends[side], tips[side], lengths[side] = _build_member(
            b, base, m, poly, ELECTRODES[m.brace.electrode].FEXX)
        axes[side] = (m.frame.e[0], m.frame.e[1])
    # ---- the initial bow of the gusset with its members
    bow, xyz = imperfection(base), np.asarray(b.nodes, dtype=float)
    moved, plate = xyz.copy(), b.bodies[GUSSET].ids
    moved[plate - 1, 1] += bow * np.max(
        [_bow(m, -math.inf, 0.0, joint_of(m.brace).half_width + m.brace.gusset.side,
              xyz[plate - 1]) for m in placed.values()], axis=0)
    on = np.unique(np.concatenate([q.cells.ravel() for q in b.parts if q.kind in ON_BRACE]))
    moved[on - 1, 1] += bow
    tips = {k: (x, y + bow, z) for k, (x, y, z) in tips.items()}
    nodes, equations, contacts = _numbered(b, moved)
    return SpliceModel(
        nodes=nodes, mesh_nodes=len(xyz), parts=b.parts, equations=equations, bolts=b.bolts,
        welds=b.welds, contacts=contacts, brace_ends=ends, brace_points=tips, brace_axes=axes,
        brace_lengths=lengths, size=b.size, bow=dict.fromkeys(placed, bow), beam_ends=cuts,
        beam_points=points, axis=axis)
