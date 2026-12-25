# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Mesh of the concrete of a free joint and what joins it to its plates.

* The **concrete** is a grid of hexahedra (C3D8I), with small cells behind the plates that grow
  away from them. It is elastic, with E_c = 4700 √f'c (ACI 318-19 §19.2.2.1).
* The **contact** goes from each node of the face of a plate to the point of the concrete in front
  of it, without tension.
* An **anchor** pulls the plate around it, with four springs as those of a bolt, towards its head,
  a disc of the concrete at its depth, or the far plate. Its length is that from the nut (or the
  weld of a stud) to the head: it does not bond to the concrete. It yields at F_y and reaches F_u
  with a strain of 10 %.
* Its **shear**, when it takes any, goes to the concrete around it at the face: a stud follows the
  load-slip law of Ollgaard, Slutter and Fisher (1971), and a rod or a bolt is a bar fixed at both
  ends across the grout and half the plate.
* The **friction** is four soft links from the plate to the concrete. They only keep the plate in
  place: the check of friction says whether it can take that force.
* The **lug** is a very stiff link in its direction, at the middle of its depth in the concrete.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from openconex.connections.embedded_plate.plate import concrete_modulus

from openfemconex.ar_mesh import _Body
from openfemconex.embedded_plate_fem import stud_shear_law
from openfemconex.free_joint.concrete import AnchorLine, Block
from openfemconex.model import E_STEEL

__all__ = ["BlockMesh", "Link", "grid", "mean_terms", "modulus"]

CELL = 2.5
"""Side of the cells behind the plates over the element size of the joint."""
GROWTH = 1.35
LARGE = 4.0
"""Largest cell over that side."""
CONTACT = 2.0
"""Stiffness of the contact per unit area, times E_c / (side of the cells)."""
LEAK = 0.002
"""Pull of an open contact [MPa], from its smoothing."""
FRICTION = 4.0
"""Stiffness of each link of friction over E_c [mm]."""
ELONGATION = 0.10
"""Strain of an anchor when it reaches F_u."""
Terms = list[tuple[int, float]]
Law = list[tuple[float, float]]


def modulus(b: Block) -> float:
    return float(concrete_modulus(b.fc)) * b.lightweight


@dataclass
class BlockMesh:
    block: Block
    cells: np.ndarray
    """(m, 8) node ids from 1."""
    held: np.ndarray
    """Nodes that do not move."""
    cell: float


@dataclass
class Link:
    """What joins a plate to the concrete besides the contact."""

    kind: str
    """``anchor``, ``friction`` or ``lug``."""
    block: Block
    plate: str
    axis: np.ndarray
    """Out of the concrete."""
    point: np.ndarray
    across: np.ndarray
    """What part of a displacement it takes in shear: a projection."""
    a: int = 0
    b: int = 0
    """Auxiliary nodes of the plate and of the concrete for the shear; 0: it takes none."""
    law: Law = field(default_factory=list)
    """(force, displacement) in shear from (0, 0)."""
    tension: list[tuple[int, int]] = field(default_factory=list)
    """(head, plate) of the springs of an anchor."""
    pull: Law = field(default_factory=list)
    """(force, stretch) of the whole anchor from (0, 0)."""
    anchor: AnchorLine | None = None


def mean_terms(ids: np.ndarray, xyz: np.ndarray, point: np.ndarray, scale: float) -> Terms:
    """Weights of least norm of some nodes that give any linear field at a point, or at its
    projection when the nodes are on a plane."""
    rel = (xyz - point) / scale
    A = np.vstack([np.ones(len(ids)), rel.T])
    w = np.linalg.pinv(A, rcond=1e-6) @ np.array([1.0, 0.0, 0.0, 0.0])
    w = w / w.sum()
    return [(int(i), float(v)) for i, v in zip(ids, w, strict=True) if abs(v) > 1e-9]


def _between(marks: list[float], size: float) -> list[float]:
    """Lines through all the marks with cells of ``size`` at most."""
    kept: list[float] = []
    for m in sorted(marks):
        if not kept or m - kept[-1] > 0.2 * size:
            kept.append(m)
    kept[-1] = max(marks)
    out = [kept[0]]
    for a, b in zip(kept, kept[1:], strict=False):
        n = max(1, int(np.ceil((b - a) / size - 0.05)))
        out += [a + (b - a) * k / n for k in range(1, n + 1)]
    return out


def _away(start: float, end: float, size: float) -> list[float]:
    """Lines from ``start`` to ``end``, without the first one, with cells that grow."""
    room, sizes, total = abs(end - start), [], 0.0
    if room < 1e-6:
        return []
    step = size
    while total < room:
        sizes.append(step)
        total += step
        step = min(step * GROWTH, LARGE * size)
    way = np.sign(end - start) * room / total
    return [float(start + way * s) for s in np.cumsum(sizes)]


def _axis(low: float, high: float, marks: list[float], size: float) -> list[float]:
    """Lines over the concrete, with small cells between the marks."""
    inner = _between(marks, size)
    return [*_away(inner[0], low, size)[::-1], *inner, *_away(inner[-1], high, size)]


def grid(b: Block, sizes: list[tuple[tuple[float, float], tuple[float, float]]], first: int,
         size: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """(nodes, cells, held nodes, side of the small cells) of a concrete; node ids after
    ``first``. ``sizes``: (from, to) along u and v of each of its plates."""
    cell = CELL * size
    u0, u1, v0, v1 = b.extent
    us = _axis(u0, u1, [q for s in sizes for q in s[0]] + [a.at[0] for a in b.anchors], cell)
    vs = _axis(v0, v1, [q for s in sizes for q in s[1]] + [a.at[1] for a in b.anchors], cell)
    heads = sorted({-b.head_level(a) for a in b.anchors if a.kind != "through"})
    ws = [0.0]
    for level in [*heads, b.total]:
        ws += _away(ws[-1], level, max(cell, ws[-1] - ws[-2] if len(ws) > 1 else cell))
    levels = -np.array(ws)
    if b.front:
        levels = np.concatenate([[b.front], levels])
    nu, nv, nw = len(us), len(vs), len(levels)
    U, V, W = np.meshgrid(us, vs, levels, indexing="ij")
    local = np.stack([U, V, W], axis=-1).reshape(-1, 3)
    index = np.arange(nu * nv * nw).reshape(nu, nv, nw)

    def corner(i: int, j: int, k: int) -> np.ndarray:
        return index[i:nu - 1 + i, j:nv - 1 + j, k:nw - 1 + k].ravel()

    # the levels go down: the lower face of a cell is that of the next one
    cells = np.stack([corner(*q) for q in ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1),
                                           (0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0))], axis=1)
    if b.front:
        middle = local[cells].mean(axis=1)
        (x0, x1), (y0, y1) = sizes[0]
        inside = (middle[:, 2] > 0) & (middle[:, 0] > x0) & (middle[:, 0] < x1) & \
            (middle[:, 1] > y0) & (middle[:, 1] < y1)
        cells = cells[~inside]
    if np.linalg.det(b.axes) < 0:
        cells = np.hstack([cells[:, 4:], cells[:, :4]])
    used, cells = np.unique(cells, return_inverse=True)
    cells, local = cells.reshape(-1, 8), local[used]
    held = np.abs(local[:, 2] + b.total) < 1e-6 if b.held == "back" else \
        np.zeros(len(local), dtype=bool)
    for k in b.held_sides:
        held |= np.abs(local[:, k // 2] - b.extent[k]) < 1e-6
    return (b.origin + local @ b.axes, cells + first + 1, np.nonzero(held)[0] + first + 1, cell)


def shear_law(b: Block, a: AnchorLine, plate: float) -> Law:
    """Of an anchor that takes shear; ``plate``: thickness of the plate."""
    if a.kind == "stud":
        return stud_shear_law(a.area, a.Fu, b.fc * b.lightweight ** 2)
    length = max(b.grout + plate / 2, a.diameter)
    k = 12 * E_STEEL * np.pi * a.diameter ** 4 / 64 / length ** 3
    top = 0.6 * a.Fu * a.area
    return [(0.0, 0.0), (top, top / k), (1.02 * top, top / k + 10.0)]


def pull_law(b: Block, a: AnchorLine, plate: float, far: float) -> Law:
    """Of an anchor in tension; ``far``: thickness of the far plate."""
    length = -b.head_level(a)
    if a.kind != "stud":
        length += plate + (far if a.kind == "through" else 0.0)
    first = a.Fy * length / E_STEEL
    return [(0.0, 0.0), (a.Fy * a.area, first),
            (a.Fu * a.area, max(ELONGATION * length, 2 * first))]


def head_terms(b: Block, a: AnchorLine, body: _Body, cell: float) -> Terms:
    """The concrete that the head of an anchor presses."""
    at = b.world(*a.at, b.head_level(a))
    return _disc(b, body, at, max(1.5 * a.diameter, 1.05 * cell), 0.0)


def root_terms(b: Block, at: np.ndarray, body: _Body, cell: float, radius: float) -> Terms:
    """The concrete around an anchor at its face."""
    return _disc(b, body, at, max(radius, 1.05 * cell), 1.1 * cell)


def _disc(b: Block, body: _Body, at: np.ndarray, radius: float, depth: float) -> Terms:
    rel = (body.xyz - at) @ b.axes.T
    inside = (np.abs(rel[:, 2]) <= depth + 1e-3)
    far = np.hypot(rel[:, 0], rel[:, 1])
    for grow in (1.0, 1.3, 1.7, 2.3):
        near = np.nonzero(inside & (far <= grow * radius))[0]
        if len(near) >= 5 and np.linalg.matrix_rank(rel[near][:, :2] - rel[near][:, :2].mean(
                axis=0), tol=1e-3) == 2:
            break
    return mean_terms(body.ids[near], body.xyz[near], at, radius)
