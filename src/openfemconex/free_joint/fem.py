# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a free joint: deck, run and results.

* **Steel** elastic-plastic, with its yield stress multiplied by 0.90 (LRFD) or divided by
  1.67 (ASD) and its stiffness by 0.90: there is no formula of the code that covers a joint of
  any shape, so the margin goes in the model. AISC 360-22 App. 1, §1.3.3a, asks for the two 0.90
  in a design by inelastic analysis; the appendix is for LRFD alone, and the values for ASD are
  a criterion of this program. After yielding the stress grows E/1000, 3 % of F_y at the limit
  of plastic strain, for the solution to be stable. In the capacity-design combinations of
  AISC 341-22 the bar that yields has its expected strength, R_y F_y, without that margin, and
  hardens up to R_t F_u. The members stay elastic at more than their
  depth from the joint.
* **Bolts**: each shear plane is a block of an elastic-plastic "bolt material" with the
  load-deformation law of AISC Manual Part 7, as in :mod:`openfemconex.shear_tab_fem`; along
  the bolt, four springs with E·A over the grip that only pull, up to the tensile
  strength of the bolt.
* **Fillets**: each length of weld is a block that follows the load-deformation curve of
  AISC Manual Part 8 for a longitudinal weld, so the peaks at the ends spread along the weld.
  Across, the block takes up to √3 times that force (von Mises); the check of the weld uses the
  strength of the code for the direction of the force.
* **Contact** without friction between bolted pieces.
* **Concrete**, elastic, with its anchors, friction and lug
  (:mod:`openfemconex.free_joint.concrete_mesh`): nominal, because the formulas of ACI 318-19
  that check it have their own factors.
* **Large displacements**, with an initial bow if the plates can buckle
  (:mod:`openfemconex.free_joint.buckling`).

The ends of the members are rigid sections. The loads of a member go to its end with the
moment that gives the forces asked for at their section.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from openconex.core.loads import Method

from openfemconex.embedded_plate_fem import block_material
from openfemconex.free_joint.concrete import AnchorLine, Block
from openfemconex.free_joint.concrete_mesh import Link, modulus
from openfemconex.free_joint.mesh import BoltPlane, FreeMesh, PlateMesh, build
from openfemconex.free_joint.model import COMPONENTS, Forces, FreeJoint, JointError
from openfemconex.free_joint.pieces import is_facet, resolve
from openfemconex.free_joint.steels import grade_of, is_expected
from openfemconex.model import E_STEEL, Steel

if TYPE_CHECKING:
    from openfemconex.free_joint.buckling import Buckling

__all__ = ["Drive", "FreeResult", "WeldLine", "read_result", "solve", "steel_of", "weld_strength",
           "write_inp", "write_vtu"]

BLOCK = 200.0
"""Side of the blocks of the bolts and height of those of the welds [mm]: large next to their
deformation, so that the large displacements do not change their law."""
TIE = 20.0
"""Stiffness of a joint without deformation over E × element size."""
LOOSE = 1e-4
"""Stiffness of a bolt in compression over that in tension: the pieces press each other."""
SOFT = 0.9
"""What multiplies the stiffness of the steel in a design (AISC 360-22 App. 1, §1.3.3a)."""
STRAINED = 0.05
"""Plastic strain at which a bar with its expected strength reaches R_t F_u: by design it yields,
and its strain hardening is what the joint has to take."""
AVERAGE = 12.5
"""Radius of the area over which the plastic strain is averaged [mm]. At the toe of a weld the
strain of one element grows as the mesh is refined; its mean over this area does not: 3.0 to
3.6 % with elements from 20 to 8 mm in a beam welded to the web of a column."""
SMOOTH = 2e-5
"""Smoothing of the contact gaps [mm]."""
_CUBE = [(-1, -1, -1), (-1, 1, -1), (-1, 1, 1), (-1, -1, 1),
         (1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)]
"""Corners of a block along (its axis, two directions across), in the C3D8 order."""


def steel_of(grade: str, factor: float = 1.0, stiffness: float = 1.0) -> Steel:
    s = grade_of(grade)
    if is_expected(grade):  # it yields by design, and goes on to its strength at STRAINED
        return Steel(s.Fy, s.Fu, stiffness * E_STEEL, name=grade,
                     curve=((s.Fy, 0.0), (s.Fu, STRAINED), (1.001 * s.Fu, 1.0)))
    return Steel(factor * s.Fy, s.Fu, stiffness * E_STEEL, name=grade)


def yield_factor(method: Method | None) -> float:
    """What multiplies the yield stress; ``None``: nominal strengths."""
    return 1.0 if method is None else 0.9 if method is Method.LRFD else 1 / 1.67


# ------------------------------------------------------------------------- the weld law
def weld_strength(size: float, FEXX: float, angle: float = 0.0) -> float:
    """Nominal strength of a fillet per length [N/mm], AISC 360-22 §J2.4: 0.60 F_EXX on its
    throat, more when the force makes an ``angle`` [°] with the weld."""
    return 0.60 * FEXX * size * math.sqrt(0.5) * \
        (1 + 0.5 * math.sin(math.radians(angle)) ** 1.5)


def weld_limit(size: float, angle: float) -> float:
    """Deformation of a fillet at its fracture [mm] (AISC Manual Part 8)."""
    return min(1.087 * size * (angle + 6) ** -0.65, 0.17 * size)


def weld_curve(r: float, size: float, points: int = 14) -> list[tuple[float, float]]:
    """(force, deformation) of a longitudinal fillet of strength ``r`` (AISC Manual Part 8):
    R = r (p (1.9 − 0.9 p))^0.3, with p over the deformation at its strength."""
    peak = 0.209 * size * 2 ** -0.32
    ps = [0.005 * (1 / 0.005) ** (k / points) for k in range(points + 1)]
    return [(r * (p * (1.9 - 0.9 * p)) ** 0.3, p * peak) for p in ps]


def weld_material(r: float, size: float) -> tuple[float, list[tuple[float, float]]]:
    """(E, plastic curve) of the block of a fillet; its section is BLOCK × its length."""
    law = weld_curve(r, size)
    G = law[0][0] / law[0][1]  # F / (length · BLOCK) over Δ / BLOCK
    curve = []
    for force, delta in law:
        tau = force / BLOCK
        curve.append((math.sqrt(3) * tau, max(delta / BLOCK - tau / G, 0.0) / math.sqrt(3)))
    curve[0] = (curve[0][0], 0.0)
    return 2 * G, curve


# ------------------------------------------------------------------------- the deck
@dataclass
class Drive:
    """Displacement imposed at the end of a member instead of the load along it."""

    member: str
    component: str
    """One of the forces that the member carries: ``N`` moves its end along its axis."""
    amount: float
    """[mm] or [rad]."""


@dataclass
class _Numbers:
    ends: dict[tuple[str, int], tuple[int, int]]
    """(member, sign) -> reference and rotation nodes."""
    control: int
    axial: int
    """First of the nodes of the springs along the bolts, two for each spring."""
    bolts: int
    """First corner of the blocks of the bolts, followed by those of the links."""
    welds: int
    pressed: int
    """First of the nodes of the springs that stand for closed contacts, in a buckling deck."""


def _numbers(m: FreeMesh) -> _Numbers:
    n = len(m.nodes) + 1
    ends = {(e.member, e.sign): (n + 2 * k, n + 2 * k + 1) for k, e in enumerate(m.ends)}
    control = n + 2 * len(m.ends)
    bolts = control + 1 + 2 * len(m.pulled)
    welds = bolts + 8 * (len(m.planes) + len(m.sheared))
    return _Numbers(ends, control, control + 1, bolts, welds,
                    welds + 8 * sum(len(w.pairs) for w in m.fillets if w.face))


def _block(axis: np.ndarray, height: float, side: float) -> np.ndarray:
    """Corners of a block with its height along ``axis``; the first four at its lower end."""
    e = np.eye(3)[int(np.argmin(np.abs(axis)))]
    e1 = np.cross(axis, e)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(axis, e1)
    return np.array([a * height / 2 * axis + side / 2 * (b * e1 + c * e2) for a, b, c in _CUBE])


def _lines(f, ids: Iterable[int], per_line: int = 12) -> None:
    ids = [str(int(i)) for i in ids]
    for k in range(0, len(ids), per_line):
        f.write(", ".join(ids[k:k + per_line]) + ",\n")


def _set(f, name: str, ids: Iterable[int]) -> None:
    f.write(f"*NSET, NSET={name}\n")
    _lines(f, ids)


def _equation(f, terms: list[tuple[int, int, float]]) -> None:
    """Σ coefficient × displacement = 0; the first term is the dependent one."""
    f.write(f"{len(terms)}\n")
    for k in range(0, len(terms), 4):
        f.write(", ".join(f"{i}, {dof}, {c:.10f}" for i, dof, c in terms[k:k + 4]) + "\n")


def _tension_law(k: float, strength: float) -> list[tuple[float, float]]:
    """(force, stretch) of a spring of a bolt: it does not push, and it yields at its share of
    the tensile strength."""
    return [(-LOOSE * k * 10.0, -10.0), (0.0, 0.0), (strength, strength / k),
            (1.02 * strength, strength / k + 10.0)]


def _bolt_springs(p: BoltPlane, method: Method | None) -> tuple[float, float]:
    """(stiffness, strength) of each spring of a bolt (AISC 360-22 Table J3.2)."""
    n = max(len(p.tension), 1)
    return round(p.stiffness / n, 3), round(_phi(method) * p.bolt.Fnt * p.bolt.area / n, 3)


def _pull_law(p: BoltPlane | Link, method: Method | None) -> tuple[tuple[float, float], ...]:
    """(force, stretch) of each spring of a bolt or of an anchor. An anchor stays elastic in a
    design, where ACI 318-19 lets it reach less than its yield stress: with the yielding in its law
    ccx takes many more iterations. It yields in the curves (``method`` None)."""
    if isinstance(p, BoltPlane):
        return tuple(_tension_law(*_bolt_springs(p, method)))
    n = len(p.tension)
    k = p.pull[1][0] / p.pull[1][1] / n
    if method is not None:
        return ((-LOOSE * k * 10.0, -10.0), (0.0, 0.0), (round(k * 1e3, 3), 1e3))
    return ((-LOOSE * k * 10.0, -10.0), *((round(F / n, 3), round(d, 6)) for F, d in p.pull),
            (1.02 * p.pull[-1][0] / n, p.pull[-1][1] + 10.0))


def _phi(method: Method | None) -> float:
    """Resistance factor of bolts and welds."""
    return 1.0 if method is None else 0.75 if method is Method.LRFD else 0.5


def _held(directions: list[np.ndarray]) -> list[list[tuple[int, float]]]:
    """Equations, as (axis, coefficient) with the dependent axis first, that keep a vector from
    having components along ``directions``. No dependent axis appears in another equation."""
    a = np.array(directions, dtype=float)
    pivots: list[int] = []
    for row in range(len(a)):
        free = [k for k in range(3) if k not in pivots]
        pivot = max(free, key=lambda k: abs(a[row, k]))
        a[row] /= a[row, pivot]
        for other in range(len(a)):
            if other != row:
                a[other] -= a[other, pivot] * a[row]
        pivots.append(pivot)
    return [[(p, 1.0)] + [(k, float(a[i, k])) for k in range(3)
                          if k != p and abs(a[i, k]) > 1e-9] for i, p in enumerate(pivots)]


def held(joint: FreeJoint, member: str, sign: int) -> tuple[list[int], list[int]]:
    """Axes of the member along which its end does not move, and about which it does not
    turn. The ends of the member that holds the joint are pinned; a continuous one can shorten
    at its far end."""
    m = joint.member(member)
    if m.supported:
        if not m.continuous or m.ends == "fixed":
            return [0, 1, 2], [0, 1, 2]
        return ([1, 2] if sign > 0 else [0, 1, 2]), [0]
    if sign < 0:
        return [], []
    return ([k for k in range(3) if COMPONENTS[k] not in m.carries],
            [k for k in range(3) if COMPONENTS[3 + k] not in m.carries])


def swayless(forces: Iterable[Forces], joint: FreeJoint | None = None) -> dict[str, list[int]]:
    """Axes across each member in compression along which its end does not move because the
    combination brings nothing in that plane: the rest of the frame keeps it from swaying.

    On a concrete that holds the ``joint`` alone, that end would take to the frame the shear that
    the other members (the braces of a base plate) bring to the anchors, so there it stays free
    along the axes in which they push."""
    forces = list(forces)
    total: dict[str, np.ndarray] = {}
    for q in forces:
        total[q.member] = total.get(q.member, np.zeros(6)) + [getattr(q, c) for c in COMPONENTS]
    out = {name: [k for k in (1, 2) if not v[k] and not v[6 - k]]
           for name, v in total.items() if v[0] < 0}
    if joint is None or any(m.supported for m in joint.members):
        return out
    pushes = {name: v[:3] @ joint.member(name).axes() for name, v in total.items()}
    small = 1e-3 * max((float(np.linalg.norm(F)) for F in pushes.values()), default=0.0)
    for name, axes in out.items():
        others = sum((F for other, F in pushes.items() if other != name), np.zeros(3))
        across = joint.member(name).axes()
        out[name] = [k for k in axes if abs(float(others @ across[k])) <= small]
    return out


def end_loads(m: FreeMesh, forces: Iterable[Forces]) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """(force, moment) on the far end of each member, in the axes of the joint."""
    joint = m.source.joint
    out: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for q in forces:
        axes = joint.member(q.member).axes()
        end = next(e for e in m.ends if e.member == q.member and e.sign > 0)
        F = np.array([q.N, q.Vy, q.Vz]) @ axes
        arm = (float(end.point @ axes[0]) - q.position) * axes[0]
        M = np.array([q.Mx, q.My, q.Mz]) @ axes - np.cross(arm, F)
        moves, turns = held(joint, q.member, 1)
        for k in moves:
            F = F - (F @ axes[k]) * axes[k]
        for k in turns:
            M = M - (M @ axes[k]) * axes[k]
        F0, M0 = out.get(q.member, (np.zeros(3), np.zeros(3)))
        out[q.member] = (F0 + F, M0 + M)
    return out


def write_inp(path: str | Path, m: FreeMesh, forces: Iterable[Forces], *,
              method: Method | None = Method.LRFD, drive: Drive | None = None,
              yield_scale: float | None = None, stiffness: float = 1.0,
              increments: int = 300, initial: float = 0.1, largest: float = 0.25,
              least: float = 1e-5, history: bool = False,
              modes: int = 0, closed: Iterable[int] = (), taut: Iterable[int] = ()) -> Path:
    """The deck of one combination. ``method`` None: nominal strengths, for the curves.
    ``yield_scale``: another factor on the yield stress than that of the method, with the whole
    stiffness, to compare with other models. ``stiffness``: a further factor on that of the
    steel.

    ``modes``: instead, the deck of that many elastic buckling modes under these loads. It is
    linear, so the state of what only pushes or only pulls has to be given: the contacts of
    ``closed`` and the springs of bolts of ``taut``, by their order, work both ways and the others
    not at all (:mod:`openfemconex.free_joint.buckling`)."""
    from openfemconex.inp import _material
    from openfemconex.shear_tab_fem import bolt_material, design_strength

    path, num, joint, forces = Path(path), _numbers(m), m.source.joint, list(forces)
    still = swayless(forces, joint)
    phi = _phi(method)
    welds = [(k, i) for k, w in enumerate(m.fillets) if w.face for i in range(len(w.pairs))]
    solid = [q for w in m.fillets if not w.face for q in w.pairs]
    with path.open("w") as f:
        # ------------------------------------------------------------- nodes
        f.write("** OpenFEMConex: free joint\n*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(m.nodes, start=1):
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")
        for e in m.ends:
            for i in num.ends[e.member, e.sign]:
                f.write(f"{i}, " + ", ".join(f"{v:.5f}" for v in e.point) + "\n")
        f.write(f"{num.control}, 0., 0., 0.\n")
        springs = m.pulled
        for k, (p, _, _) in enumerate(springs):
            for i in (num.axial + 2 * k, num.axial + 2 * k + 1):
                f.write(f"{i}, " + ", ".join(f"{v:.5f}" for v in p.point) + "\n")
        closed, taut = [m.contacts[k] for k in closed] if modes else [], set(taut)
        for k, c in enumerate(closed):
            for i, node in enumerate((c.slave, c.master)):
                f.write(f"{num.pressed + 2 * k + i}, "
                        + ", ".join(f"{v:.5f}" for v in m.nodes[node - 1]) + "\n")
        shears = [*m.planes, *m.sheared]
        blocks = [_block(p.axis, BLOCK, BLOCK) for p in shears]
        blocks += [_block(m.fillets[k].normal, BLOCK, math.sqrt(m.fillets[k].lengths[i] * BLOCK))
                   for k, i in welds]
        for k, corners in enumerate(blocks):
            for j, c in enumerate(corners):
                f.write(f"{num.bolts + 8 * k + j}, " + ", ".join(f"{v:.5f}" for v in c) + "\n")
        # ------------------------------------------------------------- elements
        eid = 0
        sections = []
        soft = stiffness * (1.0 if method is None or yield_scale is not None else SOFT)
        for k, (name, p) in enumerate(m.plates.items(), start=1):
            factor = yield_factor(method) if yield_scale is None else yield_scale
            for tag, cells, plastic in ((f"P{k}", p.cells[~p.elastic], True),
                                        (f"F{k}", p.cells[p.elastic], False)):
                if not len(cells):
                    continue
                f.write(f"** {name}\n*ELEMENT, TYPE=C3D8I, ELSET={tag}\n")
                for c in cells:
                    eid += 1
                    f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
                sections.append((tag, steel_of(p.piece.grade, factor, soft) if plastic else None))

        for k, b in enumerate(m.blocks, start=1):
            f.write(f"** {b.block.name}\n*ELEMENT, TYPE=C3D8I, ELSET=CONCRETE{k}\n")
            for c in b.cells:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")

        def write_blocks(tag: str, which: list[int]) -> None:
            nonlocal eid
            f.write(f"*ELEMENT, TYPE=C3D8, ELSET={tag}\n")
            for k in which:
                eid += 1
                first = num.bolts + 8 * k
                f.write(f"{eid}, " + ", ".join(str(first + j) for j in range(8)) + "\n")

        laws: dict[str, tuple] = {}
        by_strength: dict[tuple[float, int], list[int]] = {}
        for k, p in enumerate(m.planes):
            by_strength.setdefault(_bolt_key(p), []).append(k)
        for j, ((r, series), which) in enumerate(by_strength.items(), start=1):
            write_blocks(f"BOLTS{j}", which)
            E, plastic = bolt_material(r if method is None else design_strength(r, method), BLOCK)
            # the surfaces at both sides of a loose filler share the deformation of one
            laws[f"BOLTS{j}"] = (series * E, [(s, e / series) for s, e in plastic])
        by_law: dict[tuple, list[int]] = {}
        for k, link in enumerate(m.sheared, start=len(m.planes)):
            by_law.setdefault(tuple(link.law), []).append(k)
        for j, (law, which) in enumerate(by_law.items(), start=1):
            write_blocks(f"LINKS{j}", which)
            E, plastic = block_material(list(law), BLOCK)
            laws[f"LINKS{j}"] = (E, plastic if len(law) > 2 else None)
        by_size: dict[tuple[float, float], list[int]] = {}
        for n, (k, _) in enumerate(welds):
            e = m.fillets[k].edge
            by_size.setdefault((e.size, e.FEXX), []).append(len(shears) + n)
        for j, ((size, FEXX), which) in enumerate(by_size.items(), start=1):
            write_blocks(f"WELDS{j}", which)
            laws[f"WELDS{j}"] = weld_material(phi * weld_strength(size, FEXX), size)
        axial: dict[tuple, list[int]] = {}
        for k, (p, _, _) in enumerate(springs):
            key: tuple = _pull_law(p, method)
            if modes:
                stiffness_k = key[2][0] / key[2][1]
                key = (stiffness_k if k in taut else LOOSE * stiffness_k,)
            axial.setdefault(key, []).append(k)
        for j, which in enumerate(axial.values(), start=1):
            f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=AXIAL{j}\n")
            for k in which:
                eid += 1
                # its stretch is the displacement of the first node less that of the second
                f.write(f"{eid}, {num.axial + 2 * k + 1}, {num.axial + 2 * k}\n")
        for dof in (1, 2, 3) if solid else ():
            f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=TIE{dof}\n")
            for a, b in solid:
                eid += 1
                f.write(f"{eid}, {a}, {b}\n")
        gaps: dict[tuple, list] = {}
        for c in () if modes else m.contacts:
            key = (*(round(float(v), 8) for v in c.normal), float(f"{c.stiffness:.1e}"),
                   c.smooth or SMOOTH)
            gaps.setdefault(key, []).append(c)
        for j, group in enumerate(gaps.values(), start=1):
            f.write(f"*ELEMENT, TYPE=GAPUNI, ELSET=GAP{j}\n")
            for c in group:
                eid += 1
                f.write(f"{eid}, {c.slave}, {c.master}\n")
        pressed: dict[float, list[int]] = {}
        for k, c in enumerate(closed):
            pressed.setdefault(float(f"{c.stiffness:.1e}"), []).append(k)
        for j, which in enumerate(pressed.values(), start=1):
            f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=PRESSED{j}\n")
            for k in which:
                eid += 1
                f.write(f"{eid}, {num.pressed + 2 * k}, {num.pressed + 2 * k + 1}\n")
        # ------------------------------------------------------------- constraints
        f.write("*EQUATION\n")
        for node, terms in m.ties:
            for dof in (1, 2, 3):
                _equation(f, [(node, dof, -1.0), *[(i, dof, w) for i, w in terms]])
        fixed: list[tuple[int, int]] = []
        for k, p in enumerate(shears):
            n = p.axis  # the block takes the shear alone
            across = p.across if isinstance(p, Link) else np.eye(3) - np.outer(n, n)
            for j in range(8):
                corner, node = num.bolts + 8 * k + j, p.a if j < 4 else p.b
                for dof in range(3):
                    terms = [(node, i + 1, -float(across[dof, i])) for i in range(3)
                             if abs(across[dof, i]) > 1e-9]
                    if terms:
                        _equation(f, [(corner, dof + 1, 1.0), *terms])
                    else:
                        fixed.append((corner, dof + 1))
        for k, (p, a, b) in enumerate(springs):
            n = p.axis
            for i, node in ((num.axial + 2 * k, a), (num.axial + 2 * k + 1, b)):
                _equation(f, [(i, 1, 1.0), *[(node, dof + 1, -float(n[dof])) for dof in range(3)
                                             if abs(n[dof]) > 1e-9]])
                fixed += [(i, 2), (i, 3)]
        for k, c in enumerate(closed):
            for i, node in ((num.pressed + 2 * k, c.slave), (num.pressed + 2 * k + 1, c.master)):
                _equation(f, [(i, 1, 1.0), *[(node, dof + 1, -float(c.normal[dof]))
                                             for dof in range(3) if abs(c.normal[dof]) > 1e-9]])
                fixed += [(i, 2), (i, 3)]
        for q, (k, i) in enumerate(welds):
            a, b = m.fillets[k].pairs[i]
            for j in range(8):  # the normal of the face goes from the other piece (b) to a
                corner = num.bolts + 8 * (len(shears) + q) + j
                for dof in (1, 2, 3):
                    _equation(f, [(corner, dof, 1.0), (b if j < 4 else a, dof, -1.0)])
        for e in m.ends:
            ref, rot = num.ends[e.member, e.sign]
            axes = joint.member(e.member).axes()
            moves, turns = held(joint, e.member, e.sign)
            driven = COMPONENTS.index(drive.component) if drive and drive.member == e.member \
                and e.sign > 0 else -1
            if e.sign > 0 and not joint.member(e.member).supported:
                moves = sorted({*moves, *(k for k in still.get(e.member, ())
                                          if driven not in (k, 6 - k))})
            for node, held_axes, first in ((ref, moves, 0), (rot, turns, 3)):
                control = first <= driven < first + 3
                rows = [axes[k] for k in held_axes]
                if control:
                    if driven - first in held_axes:
                        raise JointError(f"la barra «{e.member}» no transmite {drive.component}")
                    rows.append(axes[driven - first])
                if not rows:
                    continue
                for equation, row in zip(_held(rows), range(len(rows)), strict=True):
                    terms = [(node, axis + 1, c) for axis, c in equation]
                    if control:
                        # value of the pivot when the vector is that of the drive
                        value = sum(c * axes[driven - first][axis] for axis, c in equation)
                        if abs(value) > 1e-9:
                            terms.append((num.control, 1, -value))
                    if len(terms) == 1:
                        fixed.append((node, terms[0][1]))
                    else:
                        _equation(f, terms)
        for j, e in enumerate(m.ends, start=1):
            ref, rot = num.ends[e.member, e.sign]
            _set(f, f"END{j}", e.nodes)
            f.write(f"*RIGID BODY, NSET=END{j}, REF NODE={ref}, ROT NODE={rot}\n")
        f.write(f"*BOUNDARY\n{num.control}, 2, 3\n")
        if drive is None:
            f.write(f"{num.control}, 1, 1\n")
        for k, b in enumerate(m.blocks, start=1):
            _set(f, f"HELD{k}", b.held)
            f.write(f"*BOUNDARY\nHELD{k}, 1, 3\n")
        if m.blocks:
            f.write("*BOUNDARY\n")
        for node, dof in fixed:
            f.write(f"{node}, {dof}, {dof}\n")
        # ------------------------------------------------------------- materials
        _material(f, "ELASTIC", soft * E_STEEL, 0.3)
        for tag, steel in sections:
            if steel is not None:
                _material(f, f"M{tag}", steel.E, steel.nu,
                          None if modes else steel.plastic_curve())
            f.write(f"*SOLID SECTION, ELSET={tag}, "
                    f"MATERIAL={'ELASTIC' if steel is None else 'M' + tag}\n\n")
        for k, b in enumerate(m.blocks, start=1):
            _material(f, f"MCONCRETE{k}", modulus(b.block), 0.2)
            f.write(f"*SOLID SECTION, ELSET=CONCRETE{k}, MATERIAL=MCONCRETE{k}\n\n")
        for tag, (E, curve) in laws.items():
            _material(f, f"M{tag}", E, 0.0, None if modes else curve)
            f.write(f"*SOLID SECTION, ELSET={tag}, MATERIAL=M{tag}\n\n")
        for name, springs_of in (("AXIAL", axial), ("PRESSED", pressed)) if modes else ():
            for j, spring in enumerate(springs_of, start=1):
                k = spring[0] if isinstance(spring, tuple) else spring
                f.write(f"*SPRING, ELSET={name}{j}\n1, 1\n{k:.6e}\n")
        for j, spring in enumerate(axial, start=1) if not modes else ():
            f.write(f"*SPRING, NONLINEAR, ELSET=AXIAL{j}\n1, 1\n" + "".join(
                f"{force:.6e}, {stretch}\n" for force, stretch in spring))
        for dof in (1, 2, 3) if solid else ():
            f.write(f"*SPRING, ELSET=TIE{dof}\n{dof}, {dof}\n{TIE * E_STEEL * m.size:.6e}\n")
        for j, (nx, ny, nz, k, smooth) in enumerate(gaps, start=1):
            f.write(f"*GAP, ELSET=GAP{j}\n0.0, {-nx:.8f}, {-ny:.8f}, {-nz:.8f}, , {k:.6e}, "
                    f"{k * smooth:.6e}\n")
        # ------------------------------------------------------------- the step
        for tag in ("BOLTS", "LINKS", "WELDS"):
            sets = [name for name in laws if name.startswith(tag)]
            if sets:
                f.write(f"*ELSET, ELSET={tag}\n" + ",\n".join(sets) + "\n")
        if modes:
            f.write(f"*STEP\n*BUCKLE\n{modes}\n")
        else:
            f.write(f"*STEP, NLGEOM, INC={increments}\n*STATIC\n{initial}, 1.0, {least:g}, "
                    f"{largest}\n*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
                    "8, 10, 9, 30, 15, 4, 0, 10\n"
                    # forces in balance to 0.2 % are enough: a member with a free end keeps on
                    # moving by microns, which the criterion of the corrections does not take
                    "*CONTROLS, PARAMETERS=FIELD\n0.005, 0.01, 0., 0., 0.02, 1e-5, 1e-3, 2e-3\n")
        if drive is not None:
            f.write(f"*BOUNDARY\n{num.control}, 1, 1, {drive.amount:.6e}\n")
        loads = [(node, dof + 1, float(vector[dof]))
                 for name, (F, M) in end_loads(m, forces).items()
                 for node, vector in zip(num.ends[name, 1], (F, M), strict=True)
                 for dof in range(3) if abs(vector[dof]) > 1e-9]
        if loads:
            f.write("*CLOAD\n")
            for node, dof, value in loads:
                f.write(f"{node}, {dof}, {value:.6e}\n")
        if modes:
            f.write("*NODE FILE\nU\n*END STEP\n")
            return path
        every = ", FREQUENCY=1" if history else ""
        _set(f, "ENDS", [*(i for q in num.ends.values() for i in q), num.control])
        f.write(f"*NODE PRINT, NSET=ENDS{every}\nU, RF\n")
        if m.planes:
            _set(f, "BOLTPOINTS", [i for p in m.planes
                                    for q in dict.fromkeys(p.tension + p.around) for i in q])
            f.write(f"*NODE PRINT, NSET=BOLTPOINTS{every}\nU\n*EL PRINT, ELSET=BOLTS{every}\nS\n")
        if m.links:
            _set(f, "LINKPOINTS", sorted({i for q in m.links for pair in q.tension for i in pair}
                                         | {i for q in m.sheared for i in (q.a, q.b)}))
            f.write(f"*NODE PRINT, NSET=LINKPOINTS{every}\nU\n")
            if m.sheared:
                f.write(f"*EL PRINT, ELSET=LINKS{every}\nS\n")
        if welds:
            _set(f, "WELDPOINTS", [i for k, j in welds for i in m.fillets[k].pairs[j]])
            f.write(f"*NODE PRINT, NSET=WELDPOINTS{every}\nU\n*EL PRINT, ELSET=WELDS{every}\nS\n")
        if m.contacts:
            _set(f, "CONTACTS", sorted({i for c in m.contacts for i in (c.slave, c.master)}))
            f.write("*NODE PRINT, NSET=CONTACTS\nU\n")
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


# ------------------------------------------------------------------------- the results
@dataclass
class WeldLine:
    """Forces along one fillet, on the piece it belongs to."""

    group: str
    piece: str
    to: str
    station: np.ndarray
    """Position of each length from the start of the edge [mm]."""
    lengths: np.ndarray
    forces: np.ndarray
    """(n, 3) force of the other piece on each length [N], in the axes of the joint."""
    angles: np.ndarray
    """Between each force and the weld [°]."""
    ratios: np.ndarray
    """Force over the available strength of that length for its direction (§J2.4)."""
    stretch: np.ndarray
    """Deformation over that of fracture for the direction of the force."""
    along: np.ndarray
    """Direction of the weld, in the axes of the joint."""
    size: float
    FEXX: float
    start: np.ndarray | None = None
    """Start of the edge, in the axes of the joint."""
    groove: bool = False
    """Of partial penetration: its strength does not depend on the direction of the force."""


@dataclass
class FreeResult:
    converged: bool
    fraction: float
    """Share of the loads reached."""
    bolts: dict[str, list[tuple[float, float]]]
    """Group -> (largest shear of its planes, tension) of each bolt [N]."""
    planes: list[np.ndarray]
    """Force of the second piece on the first one at each shear plane [N]."""
    welds: list[WeldLine]
    strain: dict[str, float]
    """Largest equivalent plastic strain of each piece (:func:`mean_strain`)."""
    ends: dict[str, tuple[np.ndarray, np.ndarray]]
    """Displacement and rotation of the far end of each member."""
    drive: tuple[float, float] = (0.0, 0.0)
    """Imposed displacement and the force that it takes."""
    pressure: float = 0.0
    """Largest contact pressure [MPa]."""
    seconds: float = 0.0
    increments: int = 0
    nodes: int = 0
    curve: list[tuple[float, float]] = field(default_factory=list)
    """(displacement, force) of the drive along the run."""
    slips: list[np.ndarray] = field(default_factory=list)
    """Displacement of the first piece from the second one, across the bolt, at each shear plane
    [mm]."""
    dents: dict[str, float] = field(default_factory=dict)
    """Largest displacement of each wall of a tube across it, from the line between its two
    corners [mm]."""
    concrete: list[ConcreteForces] = field(default_factory=list)
    """What each concrete takes."""
    buckling: Buckling | None = None
    """Critical elastic load and initial bow of this solution."""


def _blocks(m: FreeMesh) -> tuple[int, int, list[tuple[int, int]]]:
    """(first element of the bolts, first one of the welds, weld lengths in order), following
    :func:`write_inp`."""
    first = 1 + sum(len(p.cells) for p in (*m.plates.values(), *m.blocks))
    welds = [(k, i) for k, w in enumerate(m.fillets) if w.face for i in range(len(w.pairs))]
    return first, first + len(m.planes) + len(m.sheared), welds


def _bolt_key(p: BoltPlane) -> tuple[float, int]:
    return round(p.strength, 3), p.series


def _order(keys: list) -> list[int]:
    """Position of each item once the items are grouped by key, as in the deck."""
    groups: dict = {}
    for k, key in enumerate(keys):
        groups.setdefault(key, []).append(k)
    position = [0] * len(keys)
    for n, k in enumerate(i for g in groups.values() for i in g):
        position[k] = n
    return position


def _force(row: np.ndarray, n: np.ndarray, area: float) -> np.ndarray:
    """Force on the upper face of a block from its (uniform) stress."""
    xx, yy, zz, xy, xz, yz = row[1:7]
    return np.array([[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]]) @ n * area


def bolt_forces(m: FreeMesh, stress: dict, u: dict, method: Method | None
                ) -> tuple[list[np.ndarray], list[float]]:
    """(force of the second piece on the first one, tension) at each plane."""
    first, _, _ = _blocks(m)
    order = _order([_bolt_key(p) for p in m.planes])
    shears, tensions = [], []
    for p, k in zip(m.planes, order, strict=True):
        n = p.bolt.axis
        row = stress.get(first + k)
        shear = _force(row, n, BLOCK ** 2) if row is not None else np.zeros(3)
        apart = [float((np.asarray(u.get(b, np.zeros(3)))[:3]
                        - np.asarray(u.get(a, np.zeros(3)))[:3]) @ n) for a, b in p.tension]
        shears.append(shear - (shear @ n) * n)
        force, stretch = zip(*_tension_law(*_bolt_springs(p, method))[1:], strict=True)
        tensions.append(float(np.interp(apart, stretch, force).sum()))
    return shears, tensions


@dataclass
class AnchorForce:
    """Forces of an anchor."""

    line: AnchorLine
    tension: float
    shear: np.ndarray
    """Of the plate on the anchor, along the axes of the block [N]."""
    far: np.ndarray
    """The same of the far plate."""


@dataclass
class ConcreteForces:
    """What a plate and its anchors do to a concrete."""

    block: Block
    anchors: list[AnchorForce]
    pressed: dict[str, tuple[float, np.ndarray, float, float]]
    """Plate -> (compression [N], its place from the centre of the plate along the axes of the
    block, C² / Σ(F²/A) [mm²], largest pressure [MPa]) of its contact."""
    slid: dict[str, np.ndarray]
    """Plate -> force that its friction links give to the concrete, along the axes of the
    block."""
    lug: np.ndarray
    """Force of the lug on the concrete."""


def link_forces(m: FreeMesh, stress: dict, u: dict, method: Method | None
                ) -> list[tuple[float, np.ndarray]]:
    """(tension, force of the plate on the concrete in shear) of each link."""
    first = _blocks(m)[0] + len(m.planes)
    order = _order([tuple(q.law) for q in m.sheared])
    shear = {}
    for q, k in zip(m.sheared, order, strict=True):
        row = stress.get(first + k)  # the upper face is that of the concrete
        F = -_force(row, q.axis, BLOCK ** 2) if row is not None else np.zeros(3)
        shear[id(q)] = q.across @ F
    out = []
    for q in m.links:
        tension = 0.0
        if q.tension:
            force, stretch = zip(*_pull_law(q, method)[1:], strict=True)
            apart = [float((np.asarray(u.get(b, np.zeros(3)))[:3]
                            - np.asarray(u.get(a, np.zeros(3)))[:3]) @ q.axis)
                     for a, b in q.tension]
            tension = float(np.interp(apart, stretch, force).sum())
        out.append((tension, shear.get(id(q), np.zeros(3))))
    return out


def concrete_forces(m: FreeMesh, dat: dict, method: Method | None) -> list[ConcreteForces]:
    links = link_forces(m, dat.get("stresses/LINKS", {}), dat.get("displacements/LINKPOINTS", {}),
                        method)
    u, out = dat.get("displacements/CONTACTS", {}), []
    for mesh in m.blocks:
        b = mesh.block
        pressed = {}
        owner = {int(i): name for name in b.plates
                 for i in np.unique(m.plates[name].cells)}
        sums = {name: [0.0, np.zeros(2), 0.0, 0.0] for name in b.plates}
        for c in m.contacts:
            if c.block != b.name or c.slave not in u or c.master not in u:
                continue
            gap = float((np.asarray(u[c.slave])[:3] - np.asarray(u[c.master])[:3]) @ c.normal)
            push = float(f"{c.stiffness:.1e}") * max(-gap, 0.0)
            row = sums[owner[c.slave]]
            row[0] += push
            row[1] = row[1] + push * b.local(m.nodes[c.slave - 1])[:2]
            row[2] += push ** 2 / c.area
            row[3] = max(row[3], push / c.area)
        for name, (C, moment, squares, peak) in sums.items():
            pressed[name] = (C, moment / C if C > 0 else np.zeros(2),
                             C * C / squares if squares > 0 else 0.0, peak)
        anchors: dict[tuple[str, int], AnchorForce] = {}
        slid = {name: np.zeros(2) for name in b.plates}
        lug = np.zeros(2)
        for q, (T, F) in zip(m.links, links, strict=True):
            if q.block is not b:
                continue
            V = b.axes[:2] @ F
            if q.kind == "friction":
                slid[q.plate] = slid[q.plate] + V
            elif q.kind == "lug":
                lug = lug + V
            else:
                assert q.anchor is not None
                row = anchors.setdefault((q.anchor.group, q.anchor.number), AnchorForce(
                    q.anchor, 0.0, np.zeros(2), np.zeros(2)))
                if q.tension:
                    row.tension = max(T, 0.0)
                if q.plate == b.plate:
                    row.shear = row.shear + V
                else:
                    row.far = row.far + V
        out.append(ConcreteForces(b, list(anchors.values()), pressed, slid, lug))
    return out


def bolt_slips(m: FreeMesh, u: dict) -> list[np.ndarray]:
    """Deformation of each shear plane: the mean of the points around the bolt [mm]."""
    out = []
    for p in m.planes:
        moved = np.mean([np.asarray(u.get(a, np.zeros(3)))[:3]
                         - np.asarray(u.get(b, np.zeros(3)))[:3] for a, b in p.around], axis=0)
        out.append(moved - (moved @ p.bolt.axis) * p.bolt.axis)
    return out


def mean_strain(p: PlateMesh, peeq: np.ndarray, radius: float = AVERAGE) -> float:
    """Largest plastic strain of a piece: at each layer of elements, the mean weighted by area of
    the elements with their centre within ``radius``. ``peeq``: by node, from 1."""
    corners = p.points[p.quads]
    centres = corners.mean(axis=1)
    d1, d2 = corners[:, 2] - corners[:, 0], corners[:, 3] - corners[:, 1]
    areas = 0.5 * np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0])
    values = np.where(p.elastic, 0.0, peeq[p.cells - 1].mean(axis=1)).reshape(p.layers, -1)
    worst = 0.0
    for layer in values:
        for k in np.nonzero(layer > 1e-6)[0]:
            near = np.hypot(*(centres - centres[k]).T) <= radius
            worst = max(worst, float(layer[near] @ areas[near] / areas[near].sum()))
    return worst


def wall_dent(p: PlateMesh, u: np.ndarray) -> float:
    """Largest displacement of a wall across it, from the straight line between its edges at the
    same section of the tube. ``u``: by node, from 1."""
    across = np.mean([u[p.ids(np.arange(len(p.points)), k) - 1] @ p.piece.normal
                      for k in range(p.layers + 1)], axis=0)
    x, y = p.points.T
    low, high = y.min(), y.max()
    edges = []
    for side in (low, high):
        on = np.nonzero(np.abs(y - side) < 1e-6)[0]
        on = on[np.argsort(x[on])]
        edges.append(np.interp(x, x[on], across[on]))
    part = (y - low) / (high - low)
    return float(np.abs(across - (1 - part) * edges[0] - part * edges[1]).max())


def tube_dents(m: FreeMesh, u: np.ndarray) -> dict[str, float]:
    """Largest indentation of each round tube, by its wall: how much more a wall moves across
    itself than the two sides of the tube at a right angle to it, at the same section."""
    tubes: dict[tuple[str, str], list[PlateMesh]] = {}
    for p in m.plates.values():
        if is_facet(p.piece):
            part = p.piece.name.rpartition(".face_")[2].partition("_")[2]  # between two plates
            tubes.setdefault((p.piece.body, part), []).append(p)
    out = {}
    for walls in tubes.values():
        n = len(walls)
        axis = np.cross(walls[0].piece.normal, walls[n // 4].piece.normal)
        axis /= np.linalg.norm(axis)
        lines = []
        for p in walls:
            at = np.array([p.piece.world(c) for c in p.points])
            t = (at - p.piece.origin) @ np.cross(axis, p.piece.normal)
            s = at @ axis
            near = np.abs(t) <= max(np.ptp(t) / 8, 2 * np.abs(t).min())
            moved = np.mean([u[p.ids(np.arange(len(at)), k) - 1] for k in range(p.layers + 1)],
                            axis=0)
            order = np.argsort(s[near])
            lines.append((s[near][order], moved[near][order]))
        for k, p in enumerate(walls):
            s, own = lines[k]
            sides = []
            for q in ((k + n // 4) % n, (k - n // 4) % n):
                x, v = lines[q]
                sides.append(np.array([np.interp(s, x, v[:, i]) for i in range(3)]).T)
            inside = (s >= max(lines[q][0].min() for q in ((k + n // 4) % n, (k - n // 4) % n)))
            dent = np.abs((own - (sides[0] + sides[1]) / 2) @ p.piece.normal)[inside]
            out[p.piece.name] = float(dent.max()) if len(dent) else 0.0
    return out


def weld_lines(m: FreeMesh, stress: dict, u: dict, method: Method | None) -> list[WeldLine]:
    _, first, welds = _blocks(m)
    order = _order([(m.fillets[k].edge.size, m.fillets[k].edge.FEXX) for k, _ in welds])
    phi = _phi(method)
    found: dict[int, list] = {}
    for (k, i), n in zip(welds, order, strict=True):
        w = m.fillets[k]
        row = stress.get(first + n)
        # the upper face of the block moves with the welded piece
        F = -_force(row, w.normal, w.lengths[i] * BLOCK) if row is not None else np.zeros(3)
        a, b = w.pairs[i]
        moved = np.asarray(u.get(a, np.zeros(3)))[:3] - np.asarray(u.get(b, np.zeros(3)))[:3]
        found.setdefault(k, []).append((F, float(np.linalg.norm(moved))))
    out = []
    for k, rows in found.items():
        w, e = m.fillets[k], m.fillets[k].edge
        along = (e.end - e.start) / np.linalg.norm(e.end - e.start)
        F = np.array([r[0] for r in rows]).reshape(-1, w.rows, 3).sum(axis=1)
        moved = np.array([r[1] for r in rows]).reshape(-1, w.rows).max(axis=1)
        lengths = w.lengths.reshape(-1, w.rows).sum(axis=1)
        size = np.linalg.norm(F, axis=1)
        angles = np.degrees(np.arccos(np.clip(np.abs(F @ along) / np.maximum(size, 1e-9), 0, 1)))
        strength = np.array([phi * weld_strength(e.size, e.FEXX, 0.0 if e.groove else a)
                             for a in angles])
        limits = np.array([weld_limit(e.size, a) for a in angles])
        out.append(WeldLine(e.group, e.piece, e.to, w.station[::w.rows], lengths, F, angles,
                            size / np.maximum(lengths * strength, 1e-9), moved / limits,
                            along, e.size, e.FEXX, e.start, e.groove))
    return out


def drive_curve(dat: Path, m: FreeMesh) -> list[tuple[float, float]]:
    """(displacement, force) of the drive at each increment printed, from (0, 0)."""
    from openfemconex.results import read_dat_history

    control = _numbers(m).control
    us, fs = (read_dat_history(dat, f"{kind}/ENDS") for kind in ("displacements", "forces"))
    return [(0.0, 0.0)] + [(float(a[control][0]), float(b[control][0]))
                           for (_, a), (_, b) in zip(us, fs, strict=False)]


def read_result(base: Path, m: FreeMesh, run, method: Method | None = Method.LRFD,
                drive: Drive | None = None) -> FreeResult:
    from openfemconex.results import read_dat, read_frd

    dat, num = read_dat(base.with_suffix(".dat")), _numbers(m)
    shears, tensions = bolt_forces(m, dat.get("stresses/BOLTS", {}),
                                   dat.get("displacements/BOLTPOINTS", {}), method)
    bolts: dict[str, dict[int, tuple[float, float]]] = {}
    for p, F, T in zip(m.planes, shears, tensions, strict=True):
        group = bolts.setdefault(p.bolt.group, {})
        V0, T0 = group.get(p.bolt.number, (0.0, 0.0))
        group[p.bolt.number] = (max(V0, float(np.linalg.norm(F))), max(T0, T))
    frd = read_frd(base.with_suffix(".frd"))
    peeq = np.zeros(m.solid)
    if "PE" in frd:
        ids, values = frd["PE"]
        keep = ids <= m.solid
        peeq[ids[keep] - 1] = values[keep][:, 0]
    moved = np.zeros((m.solid, 3))
    if "DISP" in frd:
        ids, values = frd["DISP"]
        keep = ids <= m.solid
        moved[ids[keep] - 1] = values[keep][:, :3]
    dents = {name: wall_dent(p, moved) for name, p in m.plates.items()
             if p.piece.outside and not is_facet(p.piece)}
    dents |= tube_dents(m, moved)
    strain = {name: mean_strain(p, peeq) for name, p in m.plates.items()}
    ends_u = dat.get("displacements/ENDS", {})
    ends = {name: tuple(np.asarray(ends_u.get(i, np.zeros(3)))[:3] for i in nodes)
            for (name, sign), nodes in num.ends.items() if sign > 0}
    cu = dat.get("displacements/CONTACTS", {})
    pressure = 0.0
    for c in m.contacts:
        if c.slave in cu and c.master in cu and not c.block:
            closed = -float((cu[c.slave][:3] - cu[c.master][:3]) @ c.normal)
            pressure = max(pressure, c.stiffness * closed / c.area)
    curve: list[tuple[float, float]] = []
    if drive is not None:
        curve = drive_curve(base.with_suffix(".dat"), m)
    return FreeResult(
        run.converged, run.step_time if run.step else 0.0,
        {g: [rows[k] for k in sorted(rows)] for g, rows in bolts.items()}, shears,
        weld_lines(m, dat.get("stresses/WELDS", {}), dat.get("displacements/WELDPOINTS", {}),
                   method),
        strain, ends, curve[-1] if curve else (0.0, 0.0), pressure, run.seconds, run.increments,
        len(m.nodes), curve, bolt_slips(m, dat.get("displacements/BOLTPOINTS", {})), dents,
        concrete_forces(m, dat, method))


def solve(joint: FreeJoint, forces: Iterable[Forces], workdir: str | Path, *,
          name: str = "nudo", method: Method | None = Method.LRFD, size: float = 0.0,
          drive: Drive | None = None, threads: int | None = None, cancel=None,
          timeout: float | None = None, mesh: FreeMesh | None = None, **step
          ) -> tuple[FreeMesh, FreeResult]:
    """Mesh the joint and solve one combination."""
    from openfemconex.runner import run_ccx

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    m = mesh or build(resolve(joint), size)
    inp = write_inp(workdir / f"{name}.inp", m, list(forces), method=method, drive=drive,
                    history=drive is not None, **step)
    run = run_ccx(inp, threads=threads, cancel=cancel, timeout=timeout)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    return m, read_result(run.base, m, run, method, drive)


def write_vtu(path: str | Path, m: FreeMesh, frd: str | Path | None = None) -> Path:
    """The mesh and its nodal results for the 3D view. Cell data: ``part``, 1 for the member that
    holds the joint, 2 for the others, 4 for the plates and 5 for the concrete; ``near``, 0 where
    the members stay
    elastic."""
    from openfemconex.results import read_frd, von_mises
    from openfemconex.vtk import _array

    path, n = Path(path), m.solid
    plates = list(m.plates.values())
    joint = m.source.joint
    conn = np.vstack([p.cells for p in (*plates, *m.blocks)]) - 1
    codes = [4 if not p.piece.member else 1 if joint.member(p.piece.member).supported else 2
             for p in plates]
    part = np.concatenate([np.full(len(p.cells), c) for p, c in zip(plates, codes, strict=True)]
                          + [np.full(len(b.cells), 5) for b in m.blocks])
    near = np.concatenate([~p.elastic for p in plates]
                          + [np.zeros(len(b.cells), dtype=bool) for b in m.blocks]).astype(int)
    fields: dict[str, np.ndarray] = {}
    if frd is not None and Path(frd).exists():
        blocks = read_frd(frd)

        def nodal(name: str, width: int) -> np.ndarray:
            out = np.zeros((n, width))
            if name in blocks:
                ids, values = blocks[name]
                keep = ids <= n
                out[ids[keep] - 1] = values[keep][:, :width]
            return out

        fields["U"] = nodal("DISP", 3)
        fields["von_Mises"] = von_mises(nodal("STRESS", 6))
        fields["PEEQ"] = nodal("PE", 1)[:, 0]
    with path.open("w") as f:
        f.write('<?xml version="1.0"?>\n<VTKFile type="UnstructuredGrid" version="0.1" '
                'byte_order="LittleEndian">\n<UnstructuredGrid>\n')
        f.write(f'<Piece NumberOfPoints="{n}" NumberOfCells="{len(conn)}">\n<Points>\n')
        _array(f, "Points", m.nodes[:n], "%.6f")
        f.write("</Points>\n<Cells>\n")
        _array(f, "connectivity", conn, "%d", "Int64", components=1)
        _array(f, "offsets", 8 * np.arange(1, len(conn) + 1), "%d", "Int64")
        _array(f, "types", np.full(len(conn), 12), "%d", "UInt8")
        f.write("</Cells>\n<CellData>\n")
        _array(f, "part", part, "%d", "Int32")
        _array(f, "near", near, "%d", "Int32")
        f.write("</CellData>\n<PointData>\n")
        for name, data in fields.items():
            _array(f, name, data, "%.6e")
        f.write("</PointData>\n</Piece>\n</UnstructuredGrid>\n</VTKFile>\n")
    return path
