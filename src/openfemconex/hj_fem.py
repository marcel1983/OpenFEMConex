# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a welded HSS truss joint in T, Y, cross (X) or K.

The mesh is that of :mod:`.hj_mesh`: a piece of the chord, the end of each branch, which
shares its nodes with the chord, and its fillet. The branch that overlaps the other one in a K
joint is tied to it and to the chord, and the weld of the one below is taken as complete. This
module writes the deck, reads the results and checks them.

* **Steel** elastic-plastic, with large displacements; the chord and the branches stay
  elastic away from the joint, whose design is not part of the connection.
* **Imperfection**: the side walls of a rectangular chord start with an outward bow
  (``BOW``), since they may buckle under wide branches.
* **Loads**, all together: the axial force and the moments of each branch at the end of its
  segment; the axial force, the shear and the moment of the chord at its left end, with the
  moment that gives the one of the load cases at the joint; and the force on the face
  without branches, spread over the length of the footprint of the first branch. The right end
  of the chord is held, so it takes the forces that equilibrium gives there. The left end does not
  move sideways nor twist. With the chord open on one side, that end is free. The axes of a K
  joint cross at its eccentricity, so its moment is in the model; when the forces of the
  chord do not include it, each side of the chord takes half. The two branches turn the face
  between them, and their feet with it: the rest of each branch, up to the next joint, holds
  them back. It is a spring at the end of its segment (``REST``), without shear.
* **Indentation**: displacement of the foot of the branch, normal to the chord, relative to
  the middle of the side walls of the chord, which follow its bending. Its limit is 3 % of
  the width of the chord, the ultimate deformation limit of the IIW and CIDECT rules: AISC
  360-22 has no such limit in numbers. The largest value of the plane fitted to the foot
  counts, so the rotation of a branch with moment is limited too. An overlapping branch has an
  indentation if at least ``FOOT_PART`` of its foot is on the chord.
* **Weld**: force per length of the foot from the stresses of the wall just above the
  fillet, averaged over a quarter of the foot (a corner with half of the sides next to it).
  The elastic peak at the corners is shorter: a fillet deforms enough before it breaks to
  spread it, which is also what the effective lengths of AISC 360-22 K5 count on.

The strengths of AISC 360-22 Chapter K are those of the tests, so the loads of ASD
combinations are taken 1.5 times larger: the behaviour of the joint is not linear.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.connections.truss.hss_joint import HSSBranch, HSSJoint, JointForces
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.model import HSSKind, HSSShape
from openconex.units import Kind

from openfemconex.ar_fem import _size, solve_deck
from openfemconex.checks import CURRENT, Edition, _calc, fillet_weld_line
from openfemconex.hj_mesh import HJModel, Leg, Tube, build_mesh
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_tab_fem import STRAIN_LIMIT, _strain
from openfemconex.splice_fem import _set
from openfemconex.verdict import unconverged

__all__ = ["HJFemResult", "HJFemSide", "INDENTATION", "SERVICE", "build_model", "fem_checks",
           "solve_combination", "write_deck", "write_vtu"]

INDENTATION = 0.03
"""Limit of the indentation of the chord over its width (IIW, CIDECT)."""
SERVICE = 0.01
"""Indentation over the width of the chord that those rules allow at service load."""
ASD_FACTOR = 1.5
"""Loads of the model over those of an ASD combination."""
CORNER = 2.0
"""Outer corner radius of a rectangular HSS over its wall thickness."""
BOW = 1 / 200
"""Initial outward bow of the side walls of a rectangular chord over their flat height, the
geometric imperfection of EN 1993-1-5 Annex C for a plate panel."""
FREE = 2.0
"""Chord beyond the footprints on each side, over its larger side."""
NEAR = 1.25
"""Part of it, and of the branches, that may yield."""
WELD_PART = 0.25
"""Part of the foot of a branch over which the force of its weld is averaged."""
FOOT_PART = 0.25
"""Smallest part of the foot of an overlapping branch on the chord that has an indentation."""
REST = 20.0
"""Length of a branch of a K joint beyond its segment, over its depth. The result hardly depends
on it: a branch is much stiffer than the face of the chord."""
STATIONS = 56
"""Elements around a branch with the default size."""


# ------------------------------------------------------------------------- the mesh
def tube_of(shape: HSSShape) -> Tube:
    if shape.kind is HSSKind.ROUND:
        return Tube.round(shape.d, shape.t)
    return Tube(shape.d, shape.bf, shape.t, min(CORNER * shape.t, 0.49 * min(shape.d, shape.bf)))


def _fillet(joint: HSSJoint, b: HSSBranch) -> float:
    """Leg of the fillet in the mesh. A branch as wide as the chord has no room for it on
    its sides, where the weld is a flare groove: its wall is joined without one. In the gap
    of a K joint the two fillets share it, so they may be smaller than the real ones."""
    if b.weld.method == "cjp":
        return 0.0
    leg = b.weld.effective_throat * math.sqrt(2)
    room = joint.B / 2 - (0.02 * joint.B if joint.is_round else 0.0) - b.B / 2
    if room <= 1.05 * leg:
        return 0.0
    if joint.kind == "K" and not joint.overlapped:
        # half of the gap for each one, with a strip of the face between them
        short = min(leg, (joint.gap / 2 - joint.t / 4) * b.sin)
        return short if short > leg / 3 else 0.0
    return leg


def legs_of(joint: HSSJoint) -> list[Leg]:
    """The branches, with x = 0 where their axes cross: on the axis of the chord, or at the
    eccentricity of a K joint from it."""
    depth = joint.H / 2 + joint.eccentricity
    return [Leg(tube_of(b.shape), b.angle, joint.face(i), joint.leans[i],
                joint.leans[i] * depth / math.tan(b.theta), _fillet(joint, b))
            for i, b in enumerate(joint.branches)]


def default_size(joint: HSSJoint) -> float:
    """Element size next to the branches: the wall of the chord, or what gives each branch
    its ``STATIONS``."""
    return max(joint.t, min(tube_of(b.shape).perimeter for b in joint.branches) / STATIONS)


def open_side(joint: HSSJoint, forces: JointForces | None) -> int:
    """-1 or +1: the side of the chord that ends next to the joint, without forces; 0 when it
    is continuous."""
    if joint.end_distance is None or forces is None:
        return 0
    scale = max((abs(b.N) for b in forces.branches), default=0.0) + 1.0
    for side, f in ((1, forces.right), (-1, forces.left)):
        if abs(f.N) < 1e-6 * scale and abs(f.M) < 1e-3 * scale:
            return side
    return 0


def build_model(joint: HSSJoint, size: float | None = None, fast: bool = False,
                end: int = 0) -> HJModel:
    """Mesh of a joint; ``end``: the open side of the chord (:func:`open_side`)."""
    legs = legs_of(joint)
    size = size or default_size(joint) * (1.5 if fast else 1.0)
    # the footprints, with their fillets
    lo = min(leg.x - b.footprint / 2 - leg.fillet / b.sin for leg, b in zip(legs, joint.branches,
                                                                   strict=True))
    hi = max(leg.x + b.footprint / 2 + leg.fillet / b.sin for leg, b in zip(legs, joint.branches,
                                                                   strict=True))
    free = FREE * max(joint.B, joint.H)
    ends = [lo - free, hi + free]
    if end and joint.end_distance is not None:
        short = min(max(joint.end_distance, 1.5 * size), free)
        ends[0 if end < 0 else 1] = lo - short if end < 0 else hi + short
    m = build_mesh(tube_of(joint.chord), legs, (ends[0], ends[1]), size, bow=BOW,
                   overlapping=joint.overlapping if joint.overlapped else None)
    reach = NEAR * max(joint.B, joint.H)
    for name, cells in (("near", m.chord), ("near_wedges", m.chord_wedges)):
        x = m.nodes[cells - 1, 0].mean(axis=1) if len(cells) else np.zeros(0)
        near = (x > lo - reach) & (x < hi + reach)
        for side, x_end in ((-1, ends[0]), (1, ends[1])):
            if side != end:  # a held section would yield around its corners
                near &= np.abs(x - x_end) > 0.3 * free
        setattr(m, name, near)
    return m


def steels(joint: HSSJoint) -> list[Steel]:
    """Steel of the chord and of each branch."""
    return [Steel(s.material.Fy, s.material.Fu)
            for s in (joint.chord, *(b.shape for b in joint.branches))]


# ------------------------------------------------------------------------- the deck
@dataclass
class Push:
    """A run with imposed displacements instead of the loads: that of the end of each branch
    along its axis [mm], tension positive, or its rotations [rad], in and out of the plane.

    The chord is held at both ends. In a K joint one end is free and the other can move across
    the chord, so it takes the axial force and no shear. The ends of the branches are held only
    along their axes, as under the loads of a combination: their forces have no shear and
    balance on the face."""

    axial: tuple[float, ...] = ()
    ip: tuple[float, ...] = ()
    op: tuple[float, ...] = ()


@dataclass
class Numbering:
    """Extra nodes, (reference, rotation), after those of the mesh."""

    left: tuple[int, int]
    right: tuple[int, int]
    branches: list[tuple[int, int]]


def k_joint(m: HJModel) -> bool:
    return len(m.legs) == 2 and m.legs[0].face == m.legs[1].face


def noding(m: HJModel) -> float:
    """Eccentricity of a K joint: its axes cross at x = 0, this far below that of the chord."""
    leg = m.legs[0]
    return abs(leg.x) * math.tan(math.radians(leg.angle)) - m.tube.depth / 2


def rest_stiffness(tube: Tube) -> float:
    """Rotational stiffness [N·mm/rad] of the rest of a branch, pinned at the next joint."""
    def inertia(h: float, b: float) -> float:
        return math.pi / 64 * h ** 4 if tube.is_round else b * h ** 3 / 12

    value = inertia(tube.depth, tube.width) - inertia(tube.depth - 2 * tube.t,
                                                      tube.width - 2 * tube.t)
    return 3 * E_STEEL * value / (REST * tube.depth)


def numbering(m: HJModel) -> Numbering:
    n = len(m.nodes)
    return Numbering((n + 1, n + 2), (n + 3, n + 4),
                     [(n + 5 + 2 * i, n + 6 + 2 * i) for i in range(len(m.branches))])


def _axis_nodes(m: HJModel) -> np.ndarray:
    """Outer nodes at the middle of the side walls of the chord, next to the footprints."""
    toes = np.concatenate([b.toe for b in m.branches])
    x = m.nodes[toes - 1, 0]
    p = m.nodes[m.outer - 1]
    band = max(0.06 * m.tube.depth, 2 * m.size)
    return m.outer[(np.abs(p[:, 2]) < band) & (p[:, 0] > x.min()) & (p[:, 0] < x.max())]


def _loads(m: HJModel, num: Numbering, forces: JointForces, end: int, factor: float
           ) -> list[tuple[int, int, float]]:
    """Point loads (node, dof, value): see the axes in :mod:`.hj_mesh`. A moment that turns
    counter-clockwise in the drawing of the truss turns about -y."""
    out = []
    if end == 0:  # with an open end the other one is held and takes what equilibrium gives
        (ref, rot), x, side = num.left, m.ends[0], forces.left
        M = side.M
        if k_joint(m) and not forces.eccentricity_moment_included:
            M -= noding(m) * (forces.right.N - side.N) / 2
        out += [(ref, 1, -side.N), (ref, 3, side.V), (rot, 2, M + x * side.V)]
    for b, (r, rot), f in zip(m.branches, num.branches, forces.branches, strict=True):
        dx, dz = b.axis
        out += [(r, 1, f.N * dx), (r, 3, f.N * dz), (rot, 2, -f.Mip), (rot, 1, f.Mop)]
    if forces.opposite:
        # on the joint, like the forces of the chord, and as long as the footprint
        half = np.ptp(m.nodes[m.branches[0].toe - 1, 0]) / 2
        p = m.nodes[m.outer - 1]
        rows = (p[:, 2] < -m.tube.depth / 2 + 0.35 * m.tube.radius) & (np.abs(p[:, 0]) < half)
        A = np.column_stack([np.ones(rows.sum()), p[rows, 0], p[rows, 1]])
        share = A @ np.linalg.solve(A.T @ A, [1.0, 0.0, 0.0])  # resultant on the axis, x = 0
        out += [(int(i), 3, -forces.opposite * w)
                for i, w in zip(m.outer[rows], share, strict=True)]
    return [(n, d, factor * v) for n, d, v in out if abs(v) > 1e-9]


def write_deck(path: str | Path, m: HJModel, steel: list[Steel], *,
               forces: JointForces | None = None, push: Push | None = None, end: int = 0,
               factor: float = 1.0, increments: int = 300, initial: float = 0.1,
               max_increment: float = 0.2, min_increment: float = 1e-5) -> Path:
    """The CalculiX deck of the ``forces`` of a combination, or of a ``push``."""
    from openfemconex.inp import _material

    path = Path(path)
    num = numbering(m)
    with path.open("w") as f:
        f.write("** OpenFEMConex: welded HSS truss joint\n*NODE, NSET=NALL\n")
        points = [(m.ends[0], 0.0, 0.0)] * 2 + [(m.ends[1], 0.0, 0.0)] * 2
        points += [b.centre for b in m.branches for _ in range(2)]
        for i, (x, y, z) in enumerate([*m.nodes, *points], start=1):
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")
        eid = 0

        def cells(kind: str, name: str, rows: np.ndarray) -> None:
            nonlocal eid
            if len(rows):
                f.write(f"*ELEMENT, TYPE={kind}, ELSET={name}\n")
            for row in rows:
                eid += 1
                f.write(f"{eid}, " + ", ".join(map(str, row)) + "\n")

        near, wedge = m.near, m.near_wedges
        cells("C3D8I", "CHORD", m.chord[near])
        cells("C3D6", "CHORD", m.chord_wedges[wedge])
        cells("C3D8I", "FAR", m.chord[~near])
        cells("C3D6", "FAR", m.chord_wedges[~wedge])
        for k, b in enumerate(m.branches, start=1):
            yields = branch_near(m, k - 1)
            n = weld_level(m, k - 1)
            for name, rows in ((f"BRANCH{k}", b.cells[:n]), (f"FOOT{k}", b.cells[n:n + 1]),
                               (f"BRANCH{k}", b.cells[n + 1:yields]), ("FAR", b.cells[yields:])):
                cells("C3D8I", name, rows.reshape(-1, 8))
            cells("C3D6", f"BRANCH{k}", b.welds)
        ends = [("LEFT", m.left, num.left), ("RIGHT", m.right, num.right)]
        ends = [e for e, side in zip(ends, (-1, 1), strict=True) if side != end]
        ends += [(f"END{k}", b.end, num.branches[k - 1]) for k, b in enumerate(m.branches, 1)]
        for name, ids, (ref, rot) in ends:
            _set(f, name, ids)
            f.write(f"*RIGID BODY, NSET={name}, REF NODE={ref}, ROT NODE={rot}\n")
        for k, s in enumerate(steel):
            _material(f, f"STEEL{k}", s.E, s.nu, s.plastic_curve())
            for name in ("CHORD",) if k == 0 else (f"BRANCH{k}", f"FOOT{k}"):
                if name != f"BRANCH{k}" or len(m.branches[k - 1].welds) or \
                        branch_near(m, k - 1) > 1:
                    f.write(f"*SOLID SECTION, ELSET={name}, MATERIAL=STEEL{k}\n\n")
        _material(f, "ELASTIC", E_STEEL, 0.3)
        f.write("*SOLID SECTION, ELSET=FAR, MATERIAL=ELASTIC\n\n")
        if k_joint(m):
            for k, ((_, rot), leg) in enumerate(zip(num.branches, m.legs, strict=True), 1):
                eid += 1
                f.write(f"*ELEMENT, TYPE=SPRING1, ELSET=REST{k}\n{eid}, {rot}\n"
                        f"*SPRING, ELSET=REST{k}\n2\n{rest_stiffness(leg.tube):.6e}\n\n")
        if m.ties:  # the foot of the overlapping branch follows the surface under it
            f.write("*EQUATION\n")
        for node, held, weight in m.ties:
            pairs = [(i, w) for i, w in zip(held, weight, strict=True) if abs(w) > 1e-6]
            for dof in (1, 2, 3):
                f.write(f"{len(pairs) + 1}\n{node}, {dof}, -1.0" +
                        "".join(f", {i}, {dof}, {w:.8f}" for i, w in pairs) + "\n")
        _set(f, "AXIS", _axis_nodes(m))
        _set(f, "FEET", np.unique(np.concatenate([b.outer[0] for b in m.branches])))
        _set(f, "ENDS", [v for q in (num.left, num.right, *num.branches) for v in q])
        if push is not None and k_joint(m):
            for k, (b, (ref, _)) in enumerate(zip(m.branches, num.branches, strict=True), 1):
                f.write(f"*NSET, NSET=AXIAL{k}\n{ref}\n*TRANSFORM, NSET=AXIAL{k}, TYPE=R\n"
                        f"{b.axis[0]:.8f}, 0.0, {b.axis[1]:.8f}, 0.0, 1.0, 0.0\n")
        f.write("*BOUNDARY\n")
        free = {-1: num.left, 1: num.right}.get(end)
        if free is not None:  # nodes of an end that is not there
            f.writelines(f"{n}, 1, 3\n" for n in free)
        fixed = num.left if end > 0 else num.right
        if push is not None and k_joint(m):
            f.write(f"{fixed[0]}, 1, 2\n{fixed[1]}, 1, 3\n")
        else:
            f.writelines(f"{n}, 1, 3\n" for n in fixed)
        if push is not None and k_joint(m):
            pass  # the left end is free: see Push
        elif end == 0:
            ref, rot = num.left
            f.write(f"{ref}, 1, 3\n{rot}, 1, 3\n" if push is not None
                    else f"{ref}, 2, 2\n{rot}, 1, 1\n{rot}, 3, 3\n")
        f.write(f"*STEP, NLGEOM, INC={increments}\n*STATIC\n{initial}, 1.0, {min_increment:g}, "
                f"{max_increment}\n*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
                "8, 10, 9, 30, 15, 4, 0, 10\n")
        if push is None:
            f.write("*CLOAD\n")
            f.writelines(f"{n}, {d}, {v:.6e}\n"
                         for n, d, v in _loads(m, num, forces, end, factor))
        else:
            f.write("*BOUNDARY\n")
            for i, (b, (ref, rot)) in enumerate(zip(m.branches, num.branches, strict=True)):
                if k_joint(m):  # in local axes: see *TRANSFORM
                    f.write(f"{ref}, 1, 1, {push.axial[i]:.6e}\n{ref}, 2, 2\n"
                            f"{rot}, 1, 1\n{rot}, 3, 3\n")
                elif push.axial:
                    u = push.axial[i]
                    f.write(f"{ref}, 1, 1, {u * b.axis[0]:.6e}\n{ref}, 2, 2\n"
                            f"{ref}, 3, 3, {u * b.axis[1]:.6e}\n{rot}, 1, 3\n")
                elif push.ip:
                    f.write(f"{ref}, 2, 2\n{rot}, 1, 1\n{rot}, 3, 3\n"
                            f"{rot}, 2, 2, {-push.ip[i]:.6e}\n")
                else:
                    f.write(f"{ref}, 1, 1\n{rot}, 2, 3\n{rot}, 1, 1, {push.op[i]:.6e}\n")
        every = ", FREQUENCY=1"
        f.write(f"*NODE PRINT, NSET=FEET{every}\nU\n*NODE PRINT, NSET=AXIS{every}\nU\n"
                f"*NODE PRINT, NSET=ENDS{every}\nU, RF\n")
        for k in range(1, len(m.branches) + 1):
            f.write(f"*EL PRINT, ELSET=FOOT{k}{every}\nS\n")
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


def weld_level(m: HJModel, i: int) -> int:
    """Ring of elements of the wall of a branch whose stresses give the force of its weld:
    the one above the fillet."""
    return 1 if len(m.branches[i].welds) else 0


def branch_near(m: HJModel, i: int) -> int:
    """Rings of elements of a branch, from the chord, that may yield."""
    b, leg = m.branches[i], m.legs[i]
    p = m.nodes[b.cells - 1].mean(axis=(1, 2))
    along = np.linalg.norm(p - np.array([leg.x, 0.0, leg.face * m.tube.depth / 2]), axis=1)
    reach = NEAR * max(leg.tube.depth, leg.tube.width)
    return max(int((along < reach).sum()), weld_level(m, i) + 1)


# ------------------------------------------------------------------------- results
@dataclass
class HJFemResult:
    """What the checks and the report need from one CalculiX run."""

    converged: bool
    fraction: float
    indentation: list[tuple[float, float, float]]
    """Of each branch: mean displacement of its foot normal to the chord [mm], positive away
    from it, and rotations [rad] of the foot in and out of the plane, all relative to the
    chord."""
    deepest: list[float]
    """Largest displacement of the plane fitted to each foot [mm]."""
    peeq: dict[str, float]
    """Largest equivalent plastic strain (element mean) of ``chord`` and ``branch_1``..."""
    welds: list[tuple[float, float]]
    """(normal, shear) force of the most loaded length of the weld of each branch [N/mm]."""
    seconds: float = 0.0
    increments: int = 0

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def _plane_fit(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> np.ndarray:
    return np.linalg.lstsq(np.column_stack([np.ones(len(x)), x, y]), w, rcond=None)[0]


def foot_motion(m: HJModel, feet: dict, axis: dict) -> tuple[list[tuple[float, float, float]],
                                                              list[float]]:
    """:attr:`HJFemResult.indentation` and :attr:`HJFemResult.deepest` from the displacements
    of the feet and of the middle of the side walls."""
    ids = np.array(sorted(axis))
    p, w = m.nodes[ids - 1], np.array([axis[i][2] for i in ids])
    base = _plane_fit(p[:, 0], p[:, 1], w)
    rows, deepest = [], []
    for b, leg in zip(m.branches, m.legs, strict=True):
        ids = b.on_chord
        if len(ids) < FOOT_PART * b.outer.shape[1]:  # on the other branch: it has no foot here
            rows.append((0.0, 0.0, 0.0))
            deepest.append(0.0)
            continue
        x, y = m.nodes[ids - 1, 0], m.nodes[ids - 1, 1]
        rel = np.array([feet[int(i)][2] for i in ids]) - base @ np.array([np.ones(len(x)), x, y])
        x = x - (leg.x if len(ids) == b.outer.shape[1] else x.mean())
        c = _plane_fit(x, y, rel)
        fitted = c @ np.array([np.ones(len(x)), x, y])
        rows.append((float(leg.face * c[0]), float(c[1]), float(c[2])))
        deepest.append(float(np.abs(fitted).max()))
    return rows, deepest


def read_foot_stress(path: Path, name: str) -> list[np.ndarray]:
    """Mean stress (xx, yy, zz, xy, xz, yz) of each element of a set, in the order of the
    elements, for every increment printed."""
    out: list[np.ndarray] = []
    rows: dict[int, list] | None = None

    def close() -> None:
        if rows:
            out.append(np.array([np.mean(rows[e], axis=0) for e in sorted(rows)]))

    for line in path.read_text().splitlines():
        if " for set " in line:
            close()
            on = line.strip().startswith("stresses") and \
                line.split(" for set ")[1].split()[0] == name
            rows = {} if on else None
        elif rows is not None and line.strip():
            parts = line.split()
            try:
                rows.setdefault(int(parts[0]), []).append([float(v) for v in parts[2:8]])
            except ValueError:
                close()
                rows = None
    close()
    return out


def ring_forces(m: HJModel, i: int, stress: np.ndarray) -> np.ndarray:
    """Force (x, y, z) [N] that each element of the ring above the weld of branch ``i``
    passes to it: its stress on its middle section, parallel to the foot, which is not
    perpendicular to an inclined branch."""
    s = np.zeros((len(stress), 3, 3))
    for k, (p, q) in enumerate(((0, 0), (1, 1), (2, 2), (0, 1), (0, 2), (1, 2))):
        s[:, p, q] = s[:, q, p] = stress[:, k]
    corners = m.nodes[m.branches[i].cells[weld_level(m, i)] - 1]
    c = (corners[:, :4] + corners[:, 4:]) / 2
    area = np.cross(c[:, 2] - c[:, 0], c[:, 3] - c[:, 1]) / 2
    return np.einsum("eij,ej->ei", s, area)


def weld_forces(m: HJModel, i: int, stress: np.ndarray, part: float = WELD_PART
                ) -> tuple[float, float]:
    """(normal, shear) force per length of the most loaded ``part`` of the weld of branch
    ``i``, from the stresses of the ring of elements above it."""
    force = ring_forces(m, i, stress)
    b = m.branches[i]
    foot = m.nodes[b.outer[0] - 1]
    along = np.roll(foot, -1, axis=0) - foot
    length = np.linalg.norm(along, axis=1)
    n = len(foot)
    window = part * length.sum()
    worst = (0.0, 0.0)
    for k in range(n):
        idx, total = [k], length[k]
        while total < window and len(idx) < n:
            idx.append((idx[-1] + 1) % n)
            total += length[idx[-1]]
        q = force[idx].sum(axis=0) / total
        t = along[idx].sum(axis=0)
        t = t / max(np.linalg.norm(t), 1e-9)
        shear = float(q @ t)
        normal = float(np.linalg.norm(q - shear * t))
        if math.hypot(normal, shear) > math.hypot(*worst):
            worst = (normal, abs(shear))
    return worst


def peeq_by_part(peeq: np.ndarray, m: HJModel) -> dict[str, float]:
    def top(*groups: np.ndarray) -> float:
        return max((float(peeq[c - 1].mean(axis=1).max()) for c in groups if len(c)),
                   default=0.0)

    out = {"chord": top(m.chord[m.near], m.chord_wedges[m.near_wedges])}
    for i, b in enumerate(m.branches):
        out[f"branch_{i + 1}"] = top(b.cells[:branch_near(m, i)].reshape(-1, 8))
    return out


def _nodal(blocks: dict, name: str, width: int, n: int) -> np.ndarray:
    out = np.zeros((n, width))
    if name in blocks:
        ids, values = blocks[name]
        keep = ids <= n
        out[ids[keep] - 1] = values[keep][:, :width]
    return out


def read_result(base: Path, m: HJModel, joint: HSSJoint, run) -> HJFemResult:
    from openfemconex.results import read_dat, read_frd

    dat_path = base.with_suffix(".dat")
    dat = read_dat(dat_path)
    motion, deepest = foot_motion(m, dat["displacements/FEET"], dat["displacements/AXIS"])
    peeq = _nodal(read_frd(base.with_suffix(".frd")), "PE", 1, len(m.nodes))[:, 0]
    welds = [weld_forces(m, i, read_foot_stress(dat_path, f"FOOT{i + 1}")[-1])
             for i in range(len(joint.branches))]
    return HJFemResult(run.converged, run.step_time if run.step else 0.0, motion, deepest,
                       peeq_by_part(peeq, m), welds, run.seconds, run.increments)


def write_vtu(path: Path, m: HJModel, frd: Path | None) -> Path:
    """Mesh and nodal results for PyVista; part 1 is the chord, 2 and 3 the branches and 4
    the fillets."""
    from openfemconex.results import read_frd, von_mises
    from openfemconex.vtk import _array

    n = len(m.nodes)
    groups = [(m.chord, 1, m.near), (m.chord_wedges, 1, m.near_wedges)]
    for i, b in enumerate(m.branches):
        near = np.repeat(np.arange(len(b.cells)) < branch_near(m, i), b.cells.shape[1])
        groups += [(b.cells.reshape(-1, 8), 2 + i, near),
                   (b.welds, 4, np.ones(len(b.welds), bool))]
    groups = [g for g in groups if len(g[0])]
    sizes = np.concatenate([np.full(len(c), c.shape[1]) for c, _, _ in groups])
    fields: dict[str, np.ndarray] = {}
    if frd is not None and Path(frd).exists():
        blocks = read_frd(frd)
        fields["U"] = _nodal(blocks, "DISP", 3, n)
        fields["von_Mises"] = von_mises(_nodal(blocks, "STRESS", 6, n))
        fields["PEEQ"] = _nodal(blocks, "PE", 1, n)[:, 0]
    with path.open("w") as f:
        f.write('<?xml version="1.0"?>\n<VTKFile type="UnstructuredGrid" version="0.1" '
                'byte_order="LittleEndian">\n<UnstructuredGrid>\n')
        f.write(f'<Piece NumberOfPoints="{n}" NumberOfCells="{len(sizes)}">\n<Points>\n')
        _array(f, "Points", m.nodes, "%.6f")
        f.write("</Points>\n<Cells>\n")
        _array(f, "connectivity", np.concatenate([c.ravel() for c, _, _ in groups]) - 1, "%d",
               "Int64", components=1)
        _array(f, "offsets", np.cumsum(sizes), "%d", "Int64")
        _array(f, "types", np.where(sizes == 8, 12, 13), "%d", "UInt8")
        f.write("</Cells>\n<CellData>\n")
        _array(f, "part", np.concatenate([np.full(len(c), p) for c, p, _ in groups]), "%d",
               "Int32")
        _array(f, "near", np.concatenate([q for _, _, q in groups]).astype(int), "%d", "Int32")
        f.write("</CellData>\n<PointData>\n")
        for name, data in fields.items():
            _array(f, name, data, "%.6e")
        f.write("</PointData>\n</Piece>\n</UnstructuredGrid>\n</VTKFile>\n")
    return path


# ------------------------------------------------------------------------- checks
def _check(r: CheckResult, key: str, i: int | None = None) -> CheckResult:
    suffix = "" if i is None else f".{i + 1}"
    return r.model_copy(update={"id": f"hss_joint.{key}{suffix}",
                                "text_id": f"check.hss_joint.{key}"})


def _indentation(joint: HSSJoint, res: HJFemResult, i: int, combo: str, method: Method
                 ) -> CheckResult:
    clause = "FEM criterion (IIW, CIDECT: 3 %)"
    c = _calc(method, combo)
    mean, ip, op = res.indentation[i]
    c.step(r"\delta_m", r"\text{FEM}", abs(mean), Kind.LENGTH, "FEM")
    if abs(ip) + abs(op) > 1e-5:
        c.step(r"\varphi", r"\text{FEM}", math.hypot(ip, op), Kind.DIMENSIONLESS, "FEM")
    demand = c.step(r"\delta", r"\text{FEM}", res.deepest[i], Kind.LENGTH, "FEM")
    limit = c.step(r"\delta_{lim}", r"0.03\,B", INDENTATION * joint.B, Kind.LENGTH, clause)
    return _check(c.result("hss_joint.fem_indentation", clause, demand, limit, Kind.LENGTH),
                  "fem_indentation", i)


def fem_checks(joint: HSSJoint, res: HJFemResult, ed: Edition = CURRENT, combo: str = "",
               method: Method = Method.LRFD, strain_limit: float = STRAIN_LIMIT
               ) -> list[CheckResult]:
    out = []
    if not res.converged:
        out.append(_check(unconverged("hss_joint.fem_convergence", res.fraction, combo, method),
                          "fem_convergence"))
    out += [_indentation(joint, res, i, combo, method) for i in range(len(joint.branches))]
    out.append(_check(_strain("hss_joint.fem_strain_chord", res.peeq["chord"], strain_limit,
                              combo), "fem_strain_chord"))
    scale = ASD_FACTOR if method is Method.ASD else 1.0
    for i, b in enumerate(joint.branches):
        out.append(_check(_strain("hss_joint.fem_strain_branch", res.peeq[f"branch_{i + 1}"],
                                  strain_limit, combo), "fem_strain_branch", i))
        if b.weld.method == "cjp":
            continue
        normal, shear = (v / scale for v in res.welds[i])
        r = fillet_weld_line(normal, shear, b.weld.effective_throat * math.sqrt(2), b.weld.FEXX,
                             1, ed, method, combo)
        out.append(_check(r, "fem_weld", i))
    return out


@dataclass
class HJFemSide:
    """One combination solved with CalculiX."""

    side: str
    combo: str
    results: HJFemResult
    model: HJModel
    checks: list[CheckResult] = field(default_factory=list)
    vtu: Path | None = None


def solve_combination(joint: HSSJoint, combo, workdir: str | Path, *, included: bool = False,
                      ed: Edition = CURRENT, fast: bool = False, size: float | None = None,
                      settings=None, ccx: str | None = None, threads: int | None = None,
                      reuse: bool = True, cancel=None, progress=None,
                      strain_limit: float = STRAIN_LIMIT, started=None) -> list[HJFemSide]:
    """Solve one combination (``hss_joint_project.Combination``) with CalculiX."""
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    if not any(combo.values.values()):
        return []

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    forces = combo.forces(joint, included)
    end = open_side(joint, forces)
    m = build_model(joint, _size(size, settings), fast, end)
    stem = file_stem(combo.name)
    inp = workdir / f"{stem}.inp"
    if started is not None:
        started(combo.name, workdir / f"{stem}.sta")
    factor = ASD_FACTOR if combo.method is Method.ASD else 1.0
    run = solve_deck(inp, lambda path: write_deck(path, m, steels(joint), forces=forces, end=end,
                                                  factor=factor),
                     ccx=ccx, threads=threads, reuse=reuse, cancel=cancel, stage=stage)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage("Leyendo los resultados")
    res = read_result(run.base, m, joint, run)
    inp.with_suffix(".json").write_text(json.dumps(res.to_dict(), indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, inp.with_suffix(".frd"))
    return [HJFemSide("unión", combo.name, res, m,
                      fem_checks(joint, res, ed, combo.name, combo.method, strain_limit), vtu)]
