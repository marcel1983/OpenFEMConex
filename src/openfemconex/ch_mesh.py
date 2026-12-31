# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Mesh of the CalculiX model of the chevron braces (:mod:`.ch_fem`).

A segment of the beam with its stiffeners, the gusset on each flange, welded or with its
angles, and the end of each brace, made and joined as those of the braces at a beam-column
joint (:mod:`.ar_mesh`). The segment goes half a depth past the gussets with plastic steel
and then grows, elastic, up to its two cut sections.

Axes: x along the beam to the right, y across and z up, from the point of the beam axis
above or below the work point (as in :mod:`.chevron_scene`). Units: N, mm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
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
from openconex.connections.bracing.chevron import (
    ChevronJoint,
    EndStiffeners,
    placed_braces,
    plate_outline,
)
from openconex.core.materials import ELECTRODES

from openfemconex.ar_mesh import (
    FAST_SIZE,
    IMPERFECTION_MIN,
    IMPERFECTION_RATIO,
    ON_BRACE,
    SIZE,
    JointModel,
    _bow,
    _build_beam_angles,
    _build_brace,
    _Builder,
    _in_section,
    _layers,
    _numbered,
    _Placed,
    _refined,
    _span,
    _w_section,
    flange_bolt_keys,
    holed,
    pierced,
)
from openfemconex.mesh import MeshError
from openfemconex.model import Steel
from openfemconex.shear_tab_fem import _Grid
from openfemconex.wm_fem import _steel

__all__ = ["CHModel", "build_model", "imperfection", "place", "stiffener_pairs"]


@dataclass(kw_only=True)
class CHModel(JointModel):
    """The roles of ``brace_ends`` and the like are ``<upper, lower>.<right, left>``."""

    beam_ends: tuple[np.ndarray, np.ndarray]
    """Left and right cut sections of the beam."""
    beam_x: float
    """Distance from the work point to each cut section."""
    beam_axis: np.ndarray
    """Nodes of the beam web at the work point: the displacements are measured from them."""
    lateral: np.ndarray
    """Nodes of the two flanges at the work point, held sideways: the lateral bracing that
    the design assumes."""


def place(joint: ChevronJoint, role: str) -> dict[str, _Placed]:
    """The two braces of a gusset by side, in global coordinates."""
    g = dict(joint.gussets())[role]
    out = {}
    for side, brace in placed_braces(joint, role).items():
        frame = frame_of(brace, 0.0)
        if side == "left":
            frame = Frame(frame.wp, (-frame.e[0], frame.e[1]), (-frame.n[0], frame.n[1]))
        out[side] = _Placed(f"{role}.{side}", brace, frame, 0.0, 1.0 if role == "upper" else -1.0,
                            joint.beam.d / 2 + g.gap, shared=f"{role}.gusset")
    return out


def imperfection(joint: ChevronJoint, role: str) -> float:
    """Initial out-of-plane bow of a gusset where its braces cover it [mm], as in
    :func:`.ar_mesh.imperfection`; both braces move with it."""
    braces = placed_braces(joint, role).values()
    amount = max(max(whitmore(b, 0.0)[3] for b in braces) * IMPERFECTION_RATIO, IMPERFECTION_MIN)
    one_side = any(b.section.kind is BraceKind.ANGLE or b.lap is not None for b in braces)
    return -amount if one_side else amount


def _build_beam(b: _Builder, joint: ChevronJoint, x1: float, near: tuple[float, float]) -> None:
    s, h = joint.beam, b.size
    across = sorted({k * g.thickness / 2 for _, g in joint.gussets() for k in (-1, 1)})
    keys = [0.0, *[x for _, g in joint.gussets() for x in (-g.left_edge, g.right_edge)]]
    for _, g in joint.gussets():
        if g.angles is not None:
            along, wide = flange_bolt_keys(g.angles, -g.left_edge)
            keys += along
            across += wide
    depth, width = _w_section(s, h, across, inner=[0.0])
    grid = _Grid(b.nodes, 0)
    grid.fill(_refined(keys, -x1, x1, near, 1.5 * h), width, depth,
              lambda x, y, z: _in_section(s, z, y))
    b.add("beam", grid.cells, _steel(s), "beam", lambda x, y, z: not near[0] <= x <= near[1])


def _build_gusset(b: _Builder, joint: ChevronJoint, role: str, p: _Placed) -> list:
    g = p.brace.gusset
    poly = plate_outline(joint, role)
    uw, quads = pierced(poly, b.size, b.openings(p.gusset, p.local))
    first, n = len(b.nodes), len(uw)
    for y in (-g.thickness / 2, 0.0, g.thickness / 2):
        b.nodes += [p.at(u, w, y) for u, w in uw]
    ids = first + 1 + quads
    cells = np.vstack([np.hstack([ids + k * n, ids + (k + 1) * n]) for k in (0, 1)])
    mat = steel_grade(g.grade, joint.library)
    b.add(p.gusset, cells, Steel(mat.Fy, mat.Fu), "gusset", role=role)
    return poly


@dataclass(frozen=True)
class _Pair:
    """A pair of stiffeners across the beam web."""

    x: float
    spec: EndStiffeners
    roles: tuple[str, ...]
    """Gussets at whose ends they are: the flanges they are welded to."""


def stiffener_pairs(joint: ChevronJoint) -> list[_Pair]:
    """Pairs of stiffeners of the beam. Those of full depth of an upper and a lower gusset
    at the same place are one pair, welded to both flanges."""
    out: list[_Pair] = []
    for role, g in joint.gussets():
        st = g.stiffeners
        for x in () if st is None else (st.inset - g.left_edge, g.right_edge - st.inset):
            twin = next((q for q in out if role not in q.roles and abs(q.x - x)
                         < (q.spec.thickness + st.thickness) / 2 + 1.0), None)
            if twin is None or not (st.full_depth or twin.spec.full_depth):
                out.append(_Pair(x, st, (role,)))
            elif twin.spec == st and abs(twin.x - x) < 1.0:
                out[out.index(twin)] = replace(twin, roles=(*twin.roles, role))
            else:
                raise MeshError("los atiezadores de las dos cartelas se cruzan: iguale los "
                                "extremos de las cartelas o sepárelos más que su espesor")
    return out


def _build_stiffeners(b: _Builder, joint: ChevronJoint) -> None:
    """Stiffeners with their fillets to the web and to the flange of their gusset. The other
    flange of a full-depth one is left free."""
    s = joint.beam
    top = s.d / 2 - s.tf
    for n, pair in enumerate(stiffener_pairs(joint)):
        st, t = pair.spec, pair.spec.thickness
        mat, fexx = steel_grade(st.grade, joint.library), ELECTRODES[st.electrode].FEXX
        role = pair.roles[0]
        lo, hi = -top, top
        if not st.full_depth:
            lo, hi = (0.0, top) if role == "upper" else (-top, 0.0)
        # the clip clears the fillet of the beam at the ends next to a flange
        clips = [z for z, end in ((lo + st.clip, -top), (hi - st.clip, top))
                 if min(abs(lo - end), abs(hi - end)) < 1e-6]
        for k, y in enumerate((1.0, -1.0)):
            face = s.tw / 2

            def solid(_x, v, z, face=face, st=st) -> bool:
                return abs(v) > face + st.clip or abs(z) < top - st.clip

            grid = _Grid(b.nodes, 0)
            grid.fill(_layers(pair.x - t / 2, pair.x + t / 2, 2),
                      sorted(y * v for v in _span([face, face + st.clip, face + st.width],
                                                  1.2 * b.size)),
                      _span([lo, *clips, hi], 1.5 * b.size), solid)
            name = f"{role}.stiffener{2 * n + k + 1}"
            b.add(name, grid.cells, Steel(mat.Fy, mat.Fu), "stiffener", role=role)

            def side(x, _y, _z, x0=pair.x - t / 2, t=t) -> float:
                return (x - x0) / t

            b.weld(f"{role}.stiffener",
                   b.select(name, lambda x, v, z, face=face: abs(abs(v) - face) < 1e-3),
                   np.array([0.0, 0.0, 1.0]), "beam", lambda x, v, z: (x, v, z), side,
                   st.weld_size, fexx, line=2 * n + k)
            for r in pair.roles:
                z0 = top if r == "upper" else -top
                b.weld(f"{r}.stiffener_flange",
                       b.select(name, lambda x, v, z, z0=z0: abs(z - z0) < 1e-3),
                       np.array([0.0, 1.0, 0.0]), "beam", lambda x, v, z: (x, v, z), side,
                       st.weld_size, fexx, line=2 * n + k)


def build_model(joint: ChevronJoint, size: float | None = None, fast: bool = False) -> CHModel:
    """Beam, gussets, brace ends and the welds and bolts that join them."""
    return holed(size or (FAST_SIZE if fast else SIZE), lambda b: _assemble(b, joint))


def _assemble(b: _Builder, joint: ChevronJoint) -> CHModel:
    d = joint.beam.d
    left = max(g.left_edge for _, g in joint.gussets())
    right = max(g.right_edge for _, g in joint.gussets())
    near = (-left - 0.5 * d, right + 0.5 * d)
    beam_x = max(left, right) + 1.5 * d
    _build_beam(b, joint, beam_x, near)
    _build_stiffeners(b, joint)
    ends, points, axes, lengths, bow = {}, {}, {}, {}, {}
    low: dict[str, float] = {}
    placed = {role: place(joint, role) for role, _ in joint.gussets()}
    for role, g in joint.gussets():
        pair = placed[role]
        any_brace = pair["right"]
        poly = _build_gusset(b, joint, role, any_brace)
        t = g.thickness
        low[role] = 0.0
        if g.angles is not None:
            _build_beam_angles(b, joint, any_brace, g.angles,
                               lambda x, y, z, p=any_brace, poly=poly: _inside(
                                   poly, p.local(x, z)), -g.left_edge, -beam_x)
            link: Any = g.angles.connection
            low[role] = link.beam_bolt_line + link.element.leh_beam - g.gap
        else:
            edge = b.select(any_brace.gusset,
                            lambda x, y, z, p=any_brace: abs(p.local(x, z)[1]) < 1e-3)
            b.weld(f"{role}.beam", edge, np.array([1.0, 0.0, 0.0]), "beam",
                   lambda x, y, z: (x, y, z), lambda x, y, z, t=t: y / t + 0.5, g.weld,
                   ELECTRODES[g.right.electrode].FEXX)
        for p in pair.values():
            def inside(x, y, z, p=p, poly=poly) -> bool:
                return _inside(poly, p.local(x, z))

            ends[p.role], points[p.role], lengths[p.role] = _build_brace(
                b, joint, p, poly, inside, ELECTRODES[p.brace.electrode].FEXX)
            axes[p.role] = (p.frame.e[0], p.sign * p.frame.e[1])
            bow[p.role] = imperfection(joint, role)
    # ---- the initial bow of each gusset with its braces
    xyz = np.asarray(b.nodes, dtype=float)
    moved = xyz.copy()
    for role, pair in placed.items():
        ids = b.bodies[f"{role}.gusset"].ids
        shape = np.max([_bow(p, -math.inf, low[role], joint_of(p.brace).half_width
                             + p.brace.gusset.side, xyz[ids - 1]) for p in pair.values()], axis=0)
        moved[ids - 1, 1] += bow[f"{role}.right"] * shape
        for p in pair.values():
            ids = np.unique(np.concatenate([q.cells.ravel() for q in b.parts
                                            if q.kind in ON_BRACE and q.role == p.role]))
            moved[ids - 1, 1] += bow[p.role]
            x, y, z = points[p.role]
            points[p.role] = (x, y + bow[p.role], z)
    nodes, equations, contacts = _numbered(b, moved)
    web = joint.beam.d / 2 - joint.beam.tf
    return CHModel(
        nodes=nodes, mesh_nodes=len(xyz), parts=b.parts, equations=equations, bolts=b.bolts,
        welds=b.welds, contacts=contacts, brace_ends=ends, brace_points=points,
        brace_axes=axes, brace_lengths=lengths, size=b.size, bow=bow,
        beam_ends=(b.select("beam", lambda x, y, z: abs(x + beam_x) < 1e-3),
                   b.select("beam", lambda x, y, z: abs(x - beam_x) < 1e-3)),
        beam_x=beam_x,
        beam_axis=b.select("beam", lambda x, y, z: abs(x) < 1e-3 and abs(z) < 1e-3),
        lateral=b.select("beam", lambda x, y, z: abs(x) < 1e-3 and abs(z) > web - 1e-3
                         and abs(y) <= joint.beam.tw / 2 + 1e-3))
