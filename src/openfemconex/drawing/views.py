# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Visible lines of a view of the pieces, without the hidden ones.

Every edge is cut where another one crosses it in the view. Each stretch is drawn when no
surface is in front of it and something changes there: the depth, the slope or the piece at
each side. So the seams between the parts of one shape do not appear.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from openfemconex.drawing.solids import Body

__all__ = ["Lines", "Projection", "project"]

SIDE = 0.2
"""Distance from a line to where its two sides are looked at [mm]."""
DEPTH = 0.4
"""Difference of depth that counts as another surface [mm]."""
ROUNDING = 6.0
"""How far behind the surface at its side the outline of a round piece may be [mm]."""
STEEP = 15.0
"""The same where the outline is one of its facets seen edge on, such as in a round piece that
is sloped to the view [mm]."""
BEND = 0.906
"""Cosine of the smallest angle between two faces that draws their edge (25°)."""


@dataclass
class Lines:
    """Visible lines of one name."""

    segments: list[tuple[np.ndarray, np.ndarray]] = field(default_factory=list)


class Projection:
    """Pieces seen from ``toward``, with ``up`` upwards."""

    def __init__(self, items: list[Body], toward, up, clear=()) -> None:
        """``clear``: names of the pieces that hide nothing, as the concrete."""
        w = np.asarray(toward, dtype=float)
        w = w / np.linalg.norm(w)
        v = np.asarray(up, dtype=float)
        v = v - (v @ w) * w
        v = v / np.linalg.norm(v)
        self.axes = np.array([np.cross(v, w), v, w])
        self.bodies = items
        self._surfaces = []
        for b in items:
            corners, normals = b.triangles
            q = corners @ self.axes.T
            slope = normals @ self.axes[2]
            seen = slope > 1e-6  # those that look at the viewer
            q, slope, n = q[seen], slope[seen], (normals @ self.axes.T)[seen]
            box = ((q[:, :, :2].min(axis=(0, 1)), q[:, :, :2].max(axis=(0, 1)))
                   if len(q) and b.name not in clear else None)
            self._surfaces.append((q, n, box))

    def flat(self, p) -> np.ndarray:
        """Point of the view of a point of the model."""
        return np.asarray(p, dtype=float) @ self.axes[:2].T

    def front(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Depth, normal and index of the body of the first surface at each point."""
        depth = np.full(len(points), -np.inf)
        normal = np.zeros((len(points), 3))
        owner = np.full(len(points), -1)
        for k, (tri, n, box) in enumerate(self._surfaces):
            if box is None:
                continue
            near = np.nonzero(((points >= box[0]) & (points <= box[1])).all(axis=1))[0]
            for part in np.array_split(near, max(1, len(near) * len(tri) // 2_000_000 + 1)):
                if not len(part):
                    continue
                p = points[part][:, None, :]
                a, b, c = tri[:, 0, :2], tri[:, 1, :2], tri[:, 2, :2]

                def side(u, v, p=p):
                    return ((v - u)[:, 0] * (p[..., 1] - u[:, 1])
                            - (v - u)[:, 1] * (p[..., 0] - u[:, 0]))

                s = np.stack([side(a, b), side(b, c), side(c, a)])
                hit = (s >= -1e-6).all(axis=0) | (s <= 1e-6).all(axis=0)
                z = tri[:, 0, 2] - ((p - a) * n[:, :2]).sum(axis=2) / n[:, 2]
                z = np.where(hit, z, -np.inf)
                best = z.argmax(axis=1)
                value = z[np.arange(len(part)), best]
                closer = value > depth[part] + 1e-6
                at = part[closer]
                depth[at], normal[at], owner[at] = value[closer], n[best[closer]], k
        return depth, normal, owner

    def _edges(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Edges that may be seen (n, 2, 3) in the axes of the view, their body and how far
        behind the surface at their side they may be."""
        out, owner, behind = [], [], []
        for k, b in enumerate(self.bodies):
            n = b.normals
            slope = n @ self.axes[2]
            q = b.points @ self.axes.T
            for (i, j), at in b.edges.items():
                if max(slope[at]) < -1e-6:
                    continue  # at the back
                curved = len(at) == 2 and n[at[0]] @ n[at[1]] > BEND
                if curved and (min(slope[at]) > 1e-6 or max(slope[at]) < 1e-6):
                    continue  # a facet of a curved face
                if np.linalg.norm(q[i, :2] - q[j, :2]) > 0.05:
                    out.append((q[i], q[j]))
                    owner.append(k)
                    behind.append(STEEP if curved else ROUNDING)
        return (np.array(out).reshape(-1, 2, 3), np.array(owner, dtype=int),
                np.array(behind))

    def lines(self) -> dict[str, Lines]:
        """Visible lines by the name of the piece."""
        edges, owner, behind = self._edges()
        if not len(edges):
            return {}
        a, b = edges[:, 0], edges[:, 1]
        d = b[:, :2] - a[:, :2]
        starts, ends, source = [], [], []
        low, high = np.minimum(a, b)[:, :2] - 0.1, np.maximum(a, b)[:, :2] + 0.1
        for i in range(len(edges)):
            near = np.nonzero((low <= high[i]).all(axis=1) & (high >= low[i]).all(axis=1))[0]
            e = d[near]
            r = a[near, :2] - a[i, :2]
            det = d[i, 0] * e[:, 1] - d[i, 1] * e[:, 0]
            size2 = float(d[i] @ d[i])
            size = np.sqrt(size2) * np.linalg.norm(e, axis=1)
            cuts = [np.array([0.0, 1.0])]
            crossing = np.abs(det) > 1e-6 * size
            with np.errstate(divide="ignore", invalid="ignore"):
                t = (r[:, 0] * e[:, 1] - r[:, 1] * e[:, 0]) / det
                s = (r[:, 0] * d[i, 1] - r[:, 1] * d[i, 0]) / det
            cuts.append(t[crossing & (s > -1e-3) & (s < 1.001) & (t > 0) & (t < 1)])
            along = ~crossing  # on the same line: their ends
            for end in (a[near][along, :2], b[near][along, :2]):
                t = (end - a[i, :2]) @ d[i] / size2
                cuts.append(t[(t > 0) & (t < 1)])
            t = np.unique(np.round(np.concatenate(cuts), 7))
            t = t[np.concatenate([[True], np.diff(t) * np.sqrt(size2) > 0.02])]
            t[-1] = 1.0
            starts.append(t[:-1])
            ends.append(t[1:])
            source.append(np.full(len(t) - 1, i))
        t0, t1, index = (np.concatenate(v) for v in (starts, ends, source))
        middle = (t0 + t1)[:, None] / 2 * (b - a)[index] + a[index]
        normal = np.stack([-d[:, 1], d[:, 0]], axis=1) / np.linalg.norm(d, axis=1)[:, None]
        one = self.front(middle[:, :2] + SIDE * normal[index])
        two = self.front(middle[:, :2] - SIDE * normal[index])
        names = np.array([b_.name for b_ in self.bodies] + [""])

        seen = middle[:, 2] >= np.maximum(one[0], two[0]) - behind[index]
        same = ((np.abs(np.where(np.isfinite(one[0]), one[0], -1e9)
                        - np.where(np.isfinite(two[0]), two[0], -1e9)) < DEPTH)
                & ((one[1] * two[1]).sum(axis=1) > BEND) & (names[one[2]] == names[two[2]]))
        # a stretch belongs to the body of the surface at its depth
        keep = seen & ~same
        out: dict[str, Lines] = {}
        done: dict[tuple, None] = {}
        for i in np.unique(index[keep]):
            mine = np.nonzero(keep & (index == i))[0]
            runs: list[list[float]] = []
            for k in mine:
                if runs and abs(runs[-1][1] - t0[k]) < 1e-6:
                    runs[-1][1] = t1[k]
                else:
                    runs.append([t0[k], t1[k]])
            for s, t in runs:
                p, q = a[i, :2] + s * d[i], a[i, :2] + t * d[i]
                key = tuple(sorted([tuple(np.round(p, 1)), tuple(np.round(q, 1))]))
                if key in done or np.linalg.norm(q - p) < 0.05:
                    continue
                done[key] = None
                out.setdefault(self.bodies[owner[i]].name, Lines()).segments.append((p, q))
        return out

    def visible(self, step: int = 90) -> tuple[np.ndarray, np.ndarray]:
        """Points of a grid of the view and the index of the body seen at each one."""
        boxes = [s[2] for s in self._surfaces if s[2] is not None]
        low = np.min([b[0] for b in boxes], axis=0)
        high = np.max([b[1] for b in boxes], axis=0)
        x, y = (np.linspace(low[i], high[i], step + 2)[1:-1] for i in (0, 1))
        grid = np.stack(np.meshgrid(x, y), axis=2).reshape(-1, 2)
        return grid, self.front(grid)[2]


def project(items: list[Body], toward, up=(0.0, 0.0, 1.0), clear=()) -> Projection:
    return Projection(items, toward, up, clear)
