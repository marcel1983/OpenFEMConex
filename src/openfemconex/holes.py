# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Bolt holes of the models of the catalogue, whose meshes are hexahedra on tensor grids.

The builders put grid lines through the axis of each bolt and at the edges of its hole. The
nodes in that square are the *patch* of the bolt in one ply. :func:`open_holes` takes away the
elements of the patches and moves the nodes of their rim to the circle of the hole, so that the
net section across the hole is the real one. The hole is a polygon with as many sides as the grid
gives: eight in the usual mesh.

The bolt does not stiffen the plate: it follows the mean motion of the steel under its head, in
all the thickness (weights of least norm that reproduce any linear field, as in
:mod:`.free_joint.mesh`). :func:`follow` writes those equations. The model has no contact of the
shank with the edge of the hole; bearing and tearout are checked with AISC 360-22 §J3.11.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from openfemconex.mesh import distorted_elements

__all__ = ["EDGE", "HEAD", "SLAVE", "Hole", "follow", "head_nodes", "hole_diameter",
           "live_pairs", "open_holes", "reindex"]

EDGE = 0.3
"""Tolerance of the square of a hole [mm]: two grid lines closer than about this become one."""
HEAD = 0.8
"""Radius of the steel that follows the bolt (head or nut) over the diameter of the bolt."""
SLAVE = 1.03
"""Enlargement of the hole in the ply whose nodes are the slaves of a contact. With the rims of
the two plies on the same circle, each node of one rim projects right on the edge of the other
face, the contact opens and closes there and Newton does not converge."""


def hole_diameter(d: float) -> float:
    """Standard hole of a bolt [mm] (AISC 360-22 Table J3.3). Rounded to 0.01 mm: the meshes round
    their nodes to 1e-4 mm, and a longer figure would put the same line at two places."""
    return round(d + (1 / 8 if d >= 25.4 - 1e-6 else 1 / 16) * 25.4, 2)


@dataclass(frozen=True)
class Hole:
    """The hole of one bolt in one ply."""

    part: str
    """Group of elements it is cut from."""
    patch: np.ndarray
    """Nodes of the square of the hole, in all the thickness of the ply."""
    centre: tuple[float, float, float]
    axis: int
    """Direction of the bolt: 0, 1 or 2."""
    d: float
    """Diameter of the bolt [mm]."""
    diameter: float
    """Diameter of the hole [mm]."""
    slave: bool = False
    """The ply gives the slave nodes of a contact (``SLAVE``)."""

    @property
    def radius(self) -> float:
        """Radius of the circle of the rim [mm]."""
        return self.diameter / 2 * (SLAVE if self.slave else 1.0)


def open_holes(nodes: np.ndarray, parts: Mapping[str, np.ndarray], holes: Sequence[Hole],
               avoid: Iterable[int] = ()) -> tuple[dict[str, np.ndarray], list[np.ndarray]]:
    """Cuts the holes: moves the rims in ``nodes`` and gives the mask of the elements that stay in
    each part and, for each hole, the nodes under the head of its bolt. ``avoid``: nodes that
    cannot follow a bolt because something else already moves them."""
    keep = {name: np.ones(len(cells), bool) for name, cells in parts.items()}
    for h in holes:
        cells = parts[h.part]
        if len(cells):
            keep[h.part] &= ~np.isin(cells, h.patch).all(axis=1)
    left = {name: np.unique(cells[keep[name]]) for name, cells in parts.items()}
    for h in holes:
        rim = np.intersect1d(h.patch, left[h.part])
        if not len(rim):
            continue
        plane = [k for k in range(3) if k != h.axis]
        old = nodes[rim - 1].copy()
        arm = old[:, plane] - np.asarray(h.centre)[plane]
        r = np.hypot(*arm.T)
        cells = parts[h.part][keep[h.part]]
        near = cells[np.isin(cells, rim).any(axis=1)]
        for share in (1.0, 0.6, 0.3, 0.0):  # a sliver of the grid beside the hole may not allow it
            new = old.copy()
            new[:, plane] += share * (h.radius / r - 1)[:, None] * arm
            nodes[rim - 1] = new
            if not len(distorted_elements(nodes, near)):
                break
    avoided = np.fromiter((int(i) for i in avoid), int)
    return keep, [head_nodes(nodes, np.setdiff1d(left[h.part], avoided), h) for h in holes]


def head_nodes(nodes: np.ndarray, ids: np.ndarray, h: Hole) -> np.ndarray:
    """The nodes of a ply (among ``ids``) under the head of the bolt, in all its thickness."""
    plane = [k for k in range(3) if k != h.axis]
    xyz = nodes[ids - 1]
    along = nodes[h.patch - 1][:, h.axis]
    ids = ids[(xyz[:, h.axis] >= along.min() - 1e-3) & (xyz[:, h.axis] <= along.max() + 1e-3)]
    r = np.hypot(*(nodes[ids - 1][:, plane] - np.asarray(h.centre)[plane]).T)
    for reach in HEAD * h.d * np.array([1.0, 1.25, 1.6, 2.0, 2.5, 3.5]):
        near = ids[r <= max(reach, h.radius + 1e-3)]
        if len(near) >= 8 and _spans(nodes[near - 1]):
            return near
    raise RuntimeError(f"agujero sin nodos en {tuple(round(float(v)) for v in h.centre)}")


def _spans(xyz: np.ndarray) -> bool:
    return np.linalg.matrix_rank(xyz - xyz.mean(axis=0), tol=1.0) == 3


def reindex(rows: np.ndarray, keep: np.ndarray) -> np.ndarray:
    """New row numbers of the elements ``rows`` once those out of ``keep`` are gone."""
    rows = np.asarray(rows, dtype=int)
    return (np.cumsum(keep) - 1)[rows[keep[rows]]]


def live_pairs(pairs, *cells: np.ndarray) -> list:
    """The node pairs whose two nodes still belong to some element."""
    alive = np.unique(np.concatenate([np.asarray(c).ravel() for c in cells]))
    return [p for p in pairs if np.isin(p[:2], alive).all()]


def weights(xyz: np.ndarray, point: Iterable[float]) -> np.ndarray:
    """Weights of least norm of the nodes at ``xyz`` that give any linear field at ``point``."""
    return _fit(xyz, point)[:, 0]


def _fit(xyz: np.ndarray, point: Iterable[float]) -> np.ndarray:
    """Columns: weights of the value at ``point`` and of its derivatives along x, y and z."""
    rel = xyz - np.asarray(tuple(point), float)
    scale = np.abs(rel).max()
    A = np.vstack([np.ones(len(rel)), rel.T / scale])
    return A.T @ np.linalg.inv(A @ A.T) / np.array([1.0, scale, scale, scale])


def follow(f, nodes: np.ndarray, plies: Sequence[np.ndarray],
           followers: Iterable[tuple[int, Iterable[float]]], rotation: int = 0) -> None:
    """Equations that tie each of ``followers`` (node, position) to the mean motion of the nodes
    under the head of a bolt; with several ``plies`` (double shear), to the mean of them. The
    three degrees of freedom of the node ``rotation`` take the mean rotation of that steel, at
    the first follower."""
    f.write("*EQUATION\n")
    followers = [(node, tuple(float(v) for v in point)) for node, point in followers]
    for node, point in followers:
        fits = [weights(nodes[ids - 1], point) for ids in plies]
        for dof in (1, 2, 3):
            _equation(f, node, dof, [(i, dof, w / len(plies)) for ids, fit in
                                     zip(plies, fits, strict=True)
                                     for i, w in zip(ids, fit, strict=True)])
    if rotation:
        fits = [_fit(nodes[ids - 1], followers[0][1]) for ids in plies]
        for k in range(3):  # half the curl
            a, b = (k + 1) % 3, (k + 2) % 3
            _equation(f, rotation, k + 1, [
                (i, dof + 1, sign * w[1 + along] / 2 / len(plies))
                for ids, fit in zip(plies, fits, strict=True)
                for i, w in zip(ids, fit, strict=True)
                for dof, along, sign in ((b, a, 1.0), (a, b, -1.0))])


def _equation(f, node: int, dof: int, terms) -> None:
    rows = [f"{node}, {dof}, -1.0",
            *(f"{int(i)}, {d}, {w:.9e}" for i, d, w in terms if abs(w) > 1e-9)]
    f.write(f"{len(rows)}\n")
    for k in range(0, len(rows), 4):
        f.write(", ".join(rows[k:k + 4]) + "\n")
