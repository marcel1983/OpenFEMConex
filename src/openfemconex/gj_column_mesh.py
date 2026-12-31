# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Mesh of the CalculiX model of a truss against a column (:mod:`.gj_column_fem`).

The members with their fasteners are those of :mod:`.gj_mesh`; the plate or the angles at the
column, with their welds, bolts and contact, are those of :mod:`.ar_mesh`. This module adds the
gusset that stands on its edge at the column, the segment of the W column and the end plate.

The column goes on 1.5 depths past the gusset at both sides. When it ends at the joint, its
upper end is just over the edge of the gusset.

Axes: x away from the axis of the column, z up along it, from the level of the node, and y
across the truss. Units: N, mm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from openconex.connections.bracing.brace import _inside, steel_grade
from openconex.connections.bracing.corner import GussetShear, GussetWeld
from openconex.connections.shear.check import ShearType
from openconex.connections.truss.column_gusset import GussetEndPlate, TrussColumnGusset
from openconex.connections.truss.gusset_joint import gusset_outline
from openconex.core.materials import ELECTRODES
from openconex.core.model import IShape

from openfemconex.ar_mesh import (
    FAST_SIZE,
    ON_BRACE,
    SIZE,
    Frame,
    Terms,
    _bearing,
    _bow,
    _build_link,
    _Builder,
    _in_section,
    _layers,
    _link_info,
    _numbered,
    _Placed,
    _refined,
    _span,
    _w_section,
    holed,
    joint_of,
    pierced,
)
from openfemconex.gj_mesh import GUSSET, GJModel, _build_member, imperfection
from openfemconex.gj_mesh import place as place_joint
from openfemconex.holes import hole_diameter
from openfemconex.mesh import MeshError
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_tab_fem import _Grid, _lines
from openfemconex.wm_fem import _steel

__all__ = ["COLUMN_WELD", "LINK", "PLATE_WELD", "SUPPORT", "ColumnModel", "build_model"]

NAME = "column"
COLUMN_WELD = f"{NAME}.weld"
"""Fillets of the gusset to the column."""
PLATE_WELD = f"{NAME}.plate"
"""Fillets of the gusset to its end plate."""
LINK = f"{NAME}.link"
"""Bolts of the plate or the angles to the gusset, and fillets of the plate to the column."""
SUPPORT = f"{NAME}.support"
"""Bolts to the column."""
FREE = 1.5
"""Length of the column past the gusset, over its depth."""
NEAR = 0.25
"""Part of that length that may yield, over the depth."""
OVER = 25.0
"""From the gusset or its connection to the end of a column that ends at the joint [mm]."""


@dataclass(kw_only=True)
class ColumnModel(GJModel):
    """``beam_ends`` and ``beam_x`` are the lower and the upper end of the column and their
    z; ``axis``, that of the column at the node."""

    top_held: np.ndarray = field(default_factory=lambda: np.zeros(0, int))
    """Nodes that hold the upper end of a column that ends at the joint."""
    web_fixed: np.ndarray = field(default_factory=lambda: np.zeros(0, int))
    """Nodes of the middle of the web that do not move along x: the truss on the other side
    balances the force."""


@dataclass(frozen=True)
class _Face:
    """What :func:`.ar_mesh._build_link` reads of a joint."""

    column: IShape
    on_web: bool
    ec: float


def place(joint: TrussColumnGusset) -> dict[str, _Placed]:
    """The members by side, in the axes of the model: (u, w) of the gusset are (z, x)."""
    out = {}
    for side, p in place_joint(joint.joint).items():
        f = p.frame
        out[side] = _Placed(side, p.brace, Frame(f.wp[::-1], f.e[::-1], f.n[::-1]),
                            joint.axis + joint.setback, 1.0, 0.0, shared=GUSSET)
    return out


def _connection_span(joint: TrussColumnGusset) -> tuple[float, float]:
    """z of the ends of the connection to the column."""
    low, c = -joint.bottom_edge, joint.connection
    if isinstance(c, GussetShear):
        return low + c.bottom, low + c.bottom + c.connection.element.length
    if isinstance(c, GussetEndPlate):
        middle = (joint.top_edge - joint.bottom_edge) / 2
        return middle - c.length / 2, middle + c.length / 2
    return low, joint.top_edge


def _across(joint: TrussColumnGusset) -> list[float]:
    """Mesh lines of the face of the column, from the plane of the truss."""
    c, half = joint.connection, joint.joint.thickness / 2
    if isinstance(c, GussetWeld):
        out = [half]
    elif isinstance(c, GussetEndPlate):
        out = [c.gage / 2 + k * hole_diameter(c.bolt.diameter) / 2 for k in (-1, 0, 1)]
    elif c.connection.type is ShearType.DOUBLE_ANGLE:
        d = hole_diameter(c.connection.element.bolt.diameter)
        out = [c.connection.gage / 2 + k * d / 2 for k in (-1, 0, 1)]
    else:
        out = [half]
    return [k * v for v in out for k in (-1, 1)]


def _build_column(b: _Builder, joint: TrussColumnGusset, lo: float, hi: float,
                  near: tuple[float, float]) -> None:
    s, h, across = joint.column, b.size, _across(joint)
    zs = _refined([0.0, *_connection_span(joint), *b.rims("column", 2)], lo, hi, near, 1.6 * h)
    zs[int(np.argmin(np.abs(zs)))] = 0.0  # the node of the joint
    grid = _Grid(b.nodes, 0)
    if joint.on_web:  # the web normal to the truss, in two layers
        depth, _ = _w_section(s, h, [], 1, across)
        half = _lines([], s.tw / 2, s.bf / 2, 2.2 * h)
        grid.fill([-v for v in half[::-1]] + [0.0] + half, depth, zs,
                  lambda x, y, z: _in_section(s, y, x))
    else:
        depth, width = _w_section(s, h, across, 1)
        grid.fill(depth, width, zs, lambda x, y, z: _in_section(s, x, y))
    b.add("column", grid.cells, _steel(s), "column",
          lambda x, y, z: not near[0] <= z <= near[1])


def _build_end_plate(b: _Builder, joint: TrussColumnGusset, p: GussetEndPlate) -> None:
    s, h, ec, t = joint.column, b.size, joint.axis, p.thickness
    d = hole_diameter(p.bolt.diameter)
    z0, z1 = _connection_span(joint)
    bolts = [(z0 + z1) / 2 + z for z in p.heights()]
    steel = steel_grade(p.grade, joint.library)
    half = joint.joint.thickness / 2
    ys = _span([-p.width / 2, p.width / 2, -half, half,
                *[k * p.gage / 2 + j * d / 2 for k in (-1, 1) for j in (-1, 0, 1)]], 1.2 * h)
    zs = _span([z0, z1, *[z + k * d / 2 for z in bolts for k in (-1, 0, 1)]], 1.2 * h)
    grid = _Grid(b.nodes, 0)
    grid.fill(_layers(ec, ec + t, 2), ys, zs, lambda *_: True)
    b.add(LINK, grid.cells, Steel(steel.Fy, steel.Fu), "link", role=NAME)
    ts, flat = (s.tw, s.d / 2 - s.tf) if joint.on_web else (s.tf, s.bf / 2)
    r_ult = min(p.bolt.Fnv * p.bolt.area, _bearing(p.bolt, t, steel.Fu),
                _bearing(p.bolt, ts, s.material.Fu))
    for i, (y, z) in enumerate((k * p.gage / 2, z) for z in bolts for k in (-1, 1)):
        b.bolt(SUPPORT, i, 0, (ec, y, z), p.bolt, LINK, "column", r_ult,
               E_STEEL * p.bolt.area / (t + ts))
    b.contact(LINK, lambda x, y, z: abs(x - ec) < 1e-3, 0, 1, "column",
              lambda x, y, z: abs(y) <= flat + 1e-6, E_STEEL / t)


def _axis_weights(b: _Builder, joint: TrussColumnGusset) -> Terms:
    """Weights of the nodes of the column at the level of the node that give the motion of its
    axis. The flange or web of the joint is left out: it bends."""
    s = joint.column
    z = b.bodies["column"].xyz[:, 2]
    at = z[int(np.argmin(np.abs(z)))]

    def test(x, y, zz) -> bool:
        if abs(zz - at) > 1e-3:
            return False
        if joint.on_web:
            return abs(y) > s.d / 2 - s.tf - 1e-3
        return abs(x) < s.d / 2 - s.tf - 1e-3

    ids = b.select("column", test)
    if not len(ids):
        raise MeshError("no section of the column at the node of the joint")
    xyz = np.asarray([b.nodes[i - 1] for i in ids])
    A = np.vstack([np.ones(len(ids)), xyz[:, 0] / 100, xyz[:, 1] / 100])
    w = A.T @ np.linalg.pinv(A @ A.T) @ np.array([1.0, 0.0, 0.0])
    return [(int(i), float(v)) for i, v in zip(ids, w, strict=True)]


def build_model(joint: TrussColumnGusset, size: float | None = None, fast: bool = False
                ) -> ColumnModel:
    """Column, gusset, its connection, the ends of the members and what joins them."""
    return holed(size or (FAST_SIZE if fast else SIZE), lambda b: _assemble(b, joint))


def _assemble(b: _Builder, joint: TrussColumnGusset) -> ColumnModel:
    h, inner, link = b.size, joint.joint, joint.connection
    s, t, x0 = joint.column, inner.thickness, joint.axis + joint.setback
    outline = gusset_outline(inner)
    uw, quads = pierced(outline, h, b.openings(GUSSET, lambda x, z: (z, x - x0)))
    for y in (-t / 2, 0.0, t / 2):
        b.nodes += [(x0 + w, y, u) for u, w in uw]
    n, ids = len(uw), 1 + quads
    mat = steel_grade(inner.grade, joint.library)
    b.add(GUSSET, np.vstack([np.hstack([ids + k * n, ids + (k + 1) * n]) for k in (0, 1)]),
          Steel(mat.Fy, mat.Fu), "gusset", role="joint")
    poly = [(w, u) for u, w in outline]
    ends = [*_connection_span(joint), -joint.bottom_edge, joint.top_edge]
    lo, hi = min(ends) - FREE * s.d, max(ends) + FREE * s.d
    near = (min(ends) - NEAR * s.d, max(ends) + NEAR * s.d)
    if joint.column_near_end:
        hi = max(ends) + OVER
        near = (near[0], hi)
    _build_column(b, joint, lo, hi, near)
    FEXX, up = ELECTRODES[joint.electrode].FEXX, np.array([0.0, 0.0, 1.0])
    held = 0.0
    if isinstance(link, GussetShear):
        _build_link(b, _Face(s, joint.on_web, joint.axis), link.connection,  # type: ignore[arg-type]
                    NAME, GUSSET, t, mat.Fu, _connection_span(joint)[0],
                    lambda x, y, z: _inside(poly, (x - x0, z)), FEXX)
        _, _, lines, edge = _link_info(link.connection)
        held = lines[-1] + edge - joint.setback
    else:
        edge_ids = b.select(GUSSET, lambda x, y, z: abs(x - x0) < 1e-3)
        plate = isinstance(link, GussetEndPlate)
        if isinstance(link, GussetEndPlate):
            _build_end_plate(b, joint, link)
        b.weld(PLATE_WELD if plate else COLUMN_WELD, edge_ids, up, LINK if plate else "column",
               lambda x, y, z: (x, y, z), lambda x, y, z: y / t + 0.5,
               link.weld if isinstance(link, GussetEndPlate) else link.size, FEXX)
    placed, cuts, points, axes, lengths = place(joint), {}, {}, {}, {}
    for side, p in placed.items():
        cuts[side], points[side], lengths[side] = _build_member(
            b, inner, p, poly, ELECTRODES[p.brace.electrode].FEXX)
        axes[side] = (p.frame.e[0], p.frame.e[1])
    # ---- the initial bow of the gusset with its members
    bow, xyz = imperfection(inner), np.asarray(b.nodes, dtype=float)
    moved = xyz.copy()
    plate_ids = b.bodies[GUSSET].ids
    moved[plate_ids - 1, 1] += bow * np.max(
        [_bow(p, held, -math.inf, joint_of(p.brace).half_width + p.brace.gusset.side,
              xyz[plate_ids - 1]) for p in placed.values()], axis=0)
    on = np.unique(np.concatenate([q.cells.ravel() for q in b.parts if q.kind in ON_BRACE]))
    moved[on - 1, 1] += bow
    points = {k: (x, y + bow, z) for k, (x, y, z) in points.items()}
    nodes, equations, contacts = _numbered(b, moved)

    def level(z: float, test=lambda x, y: True) -> np.ndarray:
        return b.select("column", lambda x, y, zz: abs(zz - z) < 1e-3 and test(x, y))

    def back(x: float, y: float) -> bool:
        """What is far from the joint: the flanges of a joint to the web, or the back one."""
        if joint.on_web:
            return abs(y) > s.d / 2 - s.tf - 1e-3
        return x < -s.d / 2 + s.tf + 1e-3

    none = np.zeros(0, int)
    return ColumnModel(
        nodes=nodes, mesh_nodes=len(xyz), parts=b.parts, equations=equations, bolts=b.bolts,
        welds=b.welds, contacts=contacts, brace_ends=cuts, brace_points=points,
        brace_axes=axes, brace_lengths=lengths, size=h, bow=dict.fromkeys(placed, bow),
        beam_ends=(level(lo), none if joint.column_near_end else level(hi)), beam_x=(lo, hi),
        axis=_axis_weights(b, joint), face=np.zeros((0, 3), int),
        top_held=level(hi, back) if joint.column_near_end else none,
        web_fixed=b.select("column", lambda x, y, z: abs(x) < 1e-3 and lo + 1 < z < hi - 1
                           and abs(y) < s.d / 2 - s.tf - 1e-3)
        if joint.on_web and joint.web_backed else none)
