# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Buckling of the plates of a free joint, in three steps:

1. The joint is solved flat, as it is drawn (:func:`openfemconex.free_joint.fem.solve`).
2. **Critical load.** An elastic buckling analysis (``*BUCKLE``) with the contacts that are closed
   and the bolts that pull in that solution gives the factor α by which the loads would have to
   grow for a flat, elastic joint to buckle, and the shape in which it does.
3. If α is less than :data:`STOCKY`, the joint is solved again with that shape as an initial
   bow. As the model has large displacements and plasticity, a plate that buckles bends, yields and
   stops taking load: the plastic strain, the bolts, the welds and the load reached already carry
   the effect of buckling, and they are the results of the combination.

The bow is 1/200 of the shorter side of the piece that moves most in that shape, the
value of EN 1993-1-5 Table C.2 for a panel; AISC gives none for a plate of a connection. It goes to
the side in which the joint already moves.

With ASD the second-order effects belong to 1.6 times the loads (AISC 360-22 §C2.1); as the
model works with the loads of the combination, its stiffness is divided by 1.6 instead, which
gives the same amplification.

A member that yields by design (AISC 341-22) is not bowed. At its probable maximum moment or
expected strength its walls are already about to buckle, and what AISC 341 asks of them is their
width to thickness. The shape used is the first one of another piece, which those walls follow.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from openconex.core.loads import Method

from openfemconex.free_joint.fem import write_inp
from openfemconex.free_joint.mesh import FreeMesh, PlateMesh
from openfemconex.free_joint.model import Forces
from openfemconex.free_joint.steels import is_expected

__all__ = ["Buckling", "bowed", "read_buckling", "stiffness_factor", "with_bow",
           "write_buckling"]

STOCKY = 15.0
"""Factor α from which the bow is not needed. With α = 15 the bow and the deflections grow 7 %; a
plate that yields at that load has L_c/r = 20 for F_y = 50 ksi, under the 25 up to which AISC
360-22 §J4.4 takes the yield stress in compression."""
BOW = 1 / 200
"""Bow over the shorter side of the piece."""
LEAST_BOW = 1.0
"""[mm]"""
MODES = 4
"""Shapes asked for: the first ones may belong to loads in the opposite direction."""
MORE_MODES = 12
"""The same when a member yields by design: the first ones may be of its walls."""
FOLLOWS = 0.5
"""Movement of the walls of a member that yields by design, over that of the piece that moves most,
up to which the shape is of that piece."""


@dataclass
class Buckling:
    factor: float
    """α: critical elastic load over the load of the combination; ∞ if none was found."""
    piece: str = ""
    """The one that moves most in the shape."""
    shape: np.ndarray | None = None
    """(solid nodes, 3) displacement of the shape; its largest value across a piece is 1."""
    bow: float = 0.0
    """Bow used in the solution [mm]; 0: solved flat."""


def write_buckling(path: str | Path, m: FreeMesh, forces: Iterable[Forces], dat: dict, *,
                   method: Method | None = Method.LRFD) -> Path:
    """Deck of the critical load. ``dat``: the results printed by the solution of the flat joint
    (:func:`openfemconex.results.read_dat`)."""
    u, points = dat.get("displacements/CONTACTS", {}), dat.get("displacements/BOLTPOINTS", {})

    def moved(table: dict, node: int) -> np.ndarray:
        return np.asarray(table.get(node, np.zeros(3)))[:3]

    closed = [k for k, c in enumerate(m.contacts)
              if (moved(u, c.slave) - moved(u, c.master)) @ c.normal < 0]
    points = {**points, **dat.get("displacements/LINKPOINTS", {})}
    taut = [k for k, (p, a, b) in enumerate(m.pulled)
            if (moved(points, b) - moved(points, a)) @ p.axis > 0]
    modes = MORE_MODES if any(_yields(p) for p in m.plates.values()) else MODES
    return write_inp(path, m, forces, method=method, yield_scale=1.0, modes=modes, closed=closed,
                     taut=taut)


def _yields(p: PlateMesh) -> bool:
    """Whether it is of a member that yields by design."""
    return is_expected(p.piece.grade)


def _factors(dat: Path) -> list[float]:
    text = dat.read_text(errors="replace") if dat.exists() else ""
    _, _, table = text.partition("B U C K L I N G   F A C T O R")
    return [float(v) for v in re.findall(r"^\s+\d+\s+(-?\d\.\d+E[+-]\d+)\s*$", table, re.M)]


def _shapes(frd: Path) -> list[tuple[np.ndarray, np.ndarray]]:
    """The displacements of each step or shape, in order."""
    out, on = [], False
    ids: list[int] = []
    rows: list[list[float]] = []
    with frd.open(errors="replace") as f:
        for line in f:
            key = line[:3]
            if key == " -4":
                on, ids, rows = line.split()[1] == "DISP", [], []
            elif on and key == " -1":
                ids.append(int(line[3:13]))
                rows.append([float(line[13 + 12 * k:25 + 12 * k]) for k in range(3)])
            elif on and key == " -3":
                out.append((np.asarray(ids), np.asarray(rows)))
                on = False
    return out


def solid_values(m: FreeMesh, ids: np.ndarray, values: np.ndarray) -> np.ndarray:
    """(solid nodes, 3) of a table by node."""
    out = np.zeros((m.solid, 3))
    keep = ids <= m.solid
    out[ids[keep] - 1] = values[keep]
    return out


def _across(p: PlateMesh, u: np.ndarray) -> float:
    """Largest movement of a piece across itself, apart from that of the piece as a rigid
    body."""
    ids = p.ids(np.arange(len(p.points)), 0) - 1
    w = u[ids] @ p.piece.normal
    plane = np.column_stack([np.ones(len(ids)), p.points])
    return float(np.abs(w - plane @ np.linalg.lstsq(plane, w, rcond=None)[0]).max())


def read_buckling(base: Path, m: FreeMesh) -> Buckling:
    """The lowest critical load for the loads in their own direction and its shape, apart from
    those in which only a member that yields by design buckles."""
    factors = _factors(base.with_suffix(".dat"))
    found = [(a, k) for k, a in enumerate(factors) if a > 0]
    if not found:
        return Buckling(float("inf"))
    shapes = _shapes(base.with_suffix(".frd"))
    for factor, k in sorted(found):
        # ccx writes first the solution of the loads
        u = solid_values(m, *shapes[k - len(factors)])
        bent = {name: _across(p, u) for name, p in m.plates.items()}
        ours = {name: v for name, v in bent.items() if not _yields(m.plates[name])}
        if not ours:
            break
        piece = max(ours, key=lambda name: ours[name])
        if all(v <= FOLLOWS * bent[piece] for name, v in bent.items() if name not in ours):
            return Buckling(factor, piece, u / max(bent[piece], 1e-30))
    return Buckling(float("inf"))


def _shorter_side(p: PlateMesh) -> float:
    """Shorter side of the smallest rectangle around a piece."""
    best = np.inf
    for a in np.radians(np.arange(0, 90, 3)):
        turned = p.points @ np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        best = min(best, float(np.ptp(turned, axis=0).min()))
    return best


def bowed(m: FreeMesh, b: Buckling, u: np.ndarray | None = None) -> FreeMesh:
    """The mesh with the initial bow; sets ``b.bow``. ``u``: displacements of the flat joint, by
    solid node, which give its side."""
    assert b.shape is not None
    p = m.plates[b.piece]
    b.bow = max(BOW * _shorter_side(p), LEAST_BOW)
    side = 1.0
    if u is not None:
        ids, n = p.ids(np.arange(len(p.points)), 0) - 1, p.piece.normal
        side = -1.0 if (b.shape[ids] @ n) @ (u[ids] @ n) < 0 else 1.0
    b.shape = side * b.shape
    nodes = m.nodes.copy()
    nodes[:m.solid] += b.bow * b.shape
    # the points of the joints follow their pieces
    moved = {i: np.sum([w * b.bow * b.shape[k - 1] for k, w in terms], axis=0)
             for i, terms in m.ties}
    for i, d in moved.items():
        nodes[i - 1] += d
    return replace(m, nodes=nodes)


def stiffness_factor(method: Method | None) -> float:
    """What multiplies the stiffness of the steel in the solution with the bow."""
    return 1 / 1.6 if method is Method.ASD else 1.0


def with_bow(m: FreeMesh, forces: Iterable[Forces], base: Path, method: Method | None,
             solve) -> tuple[Buckling, FreeMesh]:
    """Critical load of a joint solved flat and, if it needs one, its mesh with the bow; without
    it the same mesh. ``base``: files of the flat solution. ``solve(path, write)`` runs the deck
    that ``write(path)`` writes."""
    from openfemconex.results import read_dat

    dat = read_dat(base.with_suffix(".dat"))
    path = base.with_name(f"{base.name}_pandeo.inp")
    solve(path, lambda p: write_buckling(p, m, forces, dat, method=method))
    found = read_buckling(path.with_suffix(""), m)
    if found.factor >= STOCKY or found.shape is None:
        return found, m
    return found, bowed(m, found, solid_values(m, *_shapes(base.with_suffix(".frd"))[-1]))
