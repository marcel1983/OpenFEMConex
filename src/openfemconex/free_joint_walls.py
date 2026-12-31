# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Formulas for the walls of a free joint that bend: the wall of a rectangular tube under a branch
or a plate welded to it, and the legs of a pair of angles that pull from their support.

The model already covers both with its plastic strain and with the dent of the wall, and its
bolts carry the prying. AISC gives a lower strength for some of these cases, so where the
geometry is one of those of its formulas, they are checked too:

* **wall of a tube** (AISC 360-22 Chapter K, Design Guide 24): plastification of the connecting
  face, with the yield lines of a rigid patch, and the formula of a K-connection with gap for the
  part of the force that another branch of the same face balances. The forces are those of the
  welds in the model;
* **wall of a round tube** (AISC 360-22 Tables K2.1, K3.1 and K4.1): plastification under a round
  branch, as a T-, cross- or K-connection by the part of its force that the others balance, its
  punching, and local yielding under a plate along the tube or across it;
* **pair of angles** (AISC Manual Part 9): tension of their bolts to the support with prying. The
  force is what the plate between them pulls, shared by the bolts, as the manual does.

What stays out is named by :func:`notes`.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.model import BoltSpec, Threads
from openconex.kernel import bolts as kernel_bolts
from openconex.kernel import hss, hss_truss
from openconex.kernel.design import Calc, Resistance
from openconex.kernel.prying import prying_tension
from openconex.units import Kind

from openfemconex.free_joint.fem import FreeResult
from openfemconex.free_joint.mesh import FreeMesh
from openfemconex.free_joint.model import Forces
from openfemconex.free_joint.pieces import BoltLine, Edge, Piece, Resolved, centroid, shape_of
from openfemconex.free_joint.steels import grade_of

__all__ = ["notes", "prying_checks", "wall_checks"]

DG24 = "AISC Design Guide 24"
WALL_CLAUSE = f"AISC 360-22 §K1, §K3; {DG24}"
WIDEST = 0.85
"""Largest width ratio with yield lines on the connecting face; past it, the side walls and the
edges of the patch decide (AISC 360-22 Table K3.2)."""
BALANCED = 0.20
"""Part of its force that a branch of a K-connection may have without balance (§K3)."""
SMALL = 1e-3
Vector = np.ndarray


# ------------------------------------------------------------------------- patches on a tube
@dataclass
class Patch:
    """What one member, fitting or plate covers of a wall of a tube."""

    wall: Piece
    body: str
    edges: list[Edge]
    low: Vector
    high: Vector
    """Corners of the patch: along the tube and across it, in the axes of the wall."""
    B: float
    """Width of the wall."""
    branch: bool
    """It is another tube, welded all around."""

    @property
    def t(self) -> float:
        return self.wall.thickness

    @property
    def beta(self) -> float:
        return float(self.high[1] - self.low[1]) / self.B

    @property
    def eta(self) -> float:
        return float(self.high[0] - self.low[0]) / self.B

    @property
    def yields(self) -> bool:
        """Whether the yield lines of the connecting face apply."""
        return self.beta <= WIDEST + 1e-9


def _footprint(edge: Edge, piece: Piece, wall: Piece) -> tuple[Vector, Vector]:
    points = np.array([wall.local(p)[:2] for p in (edge.start, edge.end)])
    n = (wall.axes @ piece.axes[2])[:2]  # half of the thickness on the wall, longer if it leans
    size = float(n @ n)
    half = np.abs(n) / size * piece.thickness / 2 if size > 0.03 else np.zeros(2)
    return points.min(axis=0) - half, points.max(axis=0) + half


def patches(source: Resolved) -> list[Patch]:
    """What is welded to the walls of the tubes, by wall and body."""
    found: dict[tuple[str, str], list[Edge]] = {}
    for e in source.edges:
        wall, piece = source.pieces[e.to], source.pieces[e.piece]
        if e.index >= len(piece.outline):  # the opening of a wall where the plate goes through
            wall, piece = piece, wall
        if wall.outside and not e.group.endswith(".rolled") and not e.lap \
                and not is_round(source, wall.body):
            body = piece.body or piece.name
            if body != wall.body:
                found.setdefault((wall.name, body), []).append(e)
    out = []
    for (name, body), edges in found.items():
        wall = source.pieces[name]
        boxes = [_footprint(e, wall if e.piece == name else source.pieces[e.piece], wall)
                 for e in edges]
        ys = [y for _, y in wall.outline]
        width = max(ys) - min(ys)
        out.append(Patch(wall, body, edges, np.min([a for a, _ in boxes], axis=0),
                         np.max([b for _, b in boxes], axis=0),
                         width + (2 * wall.thickness if _between(wall) else 0.0),
                         _branch(source, edges)))
    return out


def _branch(source: Resolved, edges: list[Edge]) -> bool:
    walls = {e.piece for e in edges if source.pieces[e.piece].outside}
    return len(walls) >= 3 and all(source.pieces[n].member for n in walls)


def _between(wall: Piece) -> bool:
    """Whether a wall goes between the two others of its tube, without their thickness."""
    return ".face_yp" in wall.name or ".face_yn" in wall.name


# ------------------------------------------------------------------------- the tube itself
def _use(source: Resolved, member: str, out: Vector, forces: Iterable[Forces], method: Method,
         Fy: float) -> tuple[float, bool]:
    """(U of Eq. K1-6, whether the wall is compressed) of a tube at the node, on the side that
    looks to ``out``. A tube that holds the joint works as a beam pinned at the ends of the
    model."""
    if not member:
        return 0.0, False
    joint = source.joint
    own = joint.member(member)
    axes, shape = own.axes(), shape_of(own)
    turn = np.cross(axes[0], out)
    N = m = across = push = 0.0
    for f in forces:
        bar = joint.member(f.member)
        a = bar.axes()
        F = np.array([f.N, f.Vy, f.Vz]) @ a
        if bar is own and own.carried_through:
            N += f.N
            continue
        if bar is not own and own.supported is False or bar is own and own.supported:
            continue  # its own forces are enough, or those are the reactions
        arm = np.array([f.position, *centroid(bar)]) @ a
        M = np.array([f.Mx, f.My, f.Mz]) @ a + np.cross(arm, F)
        push, across, m = push + float(F @ axes[0]), across + float(F @ out), m + float(M @ turn)
    dims = (shape.inertia("y"), shape.depth) if abs(float(out @ axes[2])) > 0.7 else \
        (shape.inertia("z"), shape.width)
    S = 2 * dims[0] / dims[1]
    if own.supported:
        far = own.length or 3 * max(shape.depth, shape.width)
        back = (own.back_length or far) if own.continuous else 0.0
        if back:
            Ra = -(back * across + m) / (far + back)
            sides = [(N, far * Ra), (N + push, back * (-across - Ra))]
        else:
            sides = [(push, m)]
    else:
        sides = [(push, m)]
    if shape.kind == "O":  # §K1.3: the side with the lower compression
        worst = max(sides, key=lambda s: s[0] / shape.area - s[1] / S)
        stress = worst[0] / shape.area - worst[1] / S
        return min(abs(stress) / (Fy if method is Method.LRFD else 0.6 * Fy), 1.0), stress < 0
    worst = max(sides, key=lambda s: abs(s[0]) / shape.area + abs(s[1]) / S)
    stress = worst[0] / shape.area - worst[1] / S
    return hss.chord_utilization(worst[0], worst[1], shape.area, S, Fy, method), stress < 0


# ------------------------------------------------------------------------- plastification
@dataclass
class Pull:
    """Resultant of the welds of a patch at its centre: away from the tube, and the moments in the
    plane of the tube and across it."""

    P: float = 0.0
    along: float = 0.0
    across: float = 0.0


def _pull(patch: Patch, res: FreeResult) -> Pull | None:
    """None when a weld is of complete penetration: the model does not give its force."""
    if any(e.size <= 0 for e in patch.edges):
        return None
    out, wall = Pull(), patch.wall
    middle = (patch.low + patch.high) / 2
    names = {(e.group, e.piece) for e in patch.edges}
    n = np.array([0.0, 0.0, 1.0]) * wall.outside
    for w in res.welds:
        if wall.name not in (w.to, w.piece) or (w.group, w.piece) not in names \
                or w.start is None:
            continue
        way = 1.0 if w.piece == wall.name else -1.0  # the weld gives the force on the piece
        for x, F in zip(w.station, w.forces, strict=True):
            at = wall.local(w.start + x * w.along)[:2] - middle
            pull = way * float((wall.axes @ F) @ n)
            out.P += pull
            out.along += pull * float(at[0])
            out.across += pull * float(at[1])
    return out


def _gap(a: Patch, b: Patch) -> float:
    return max(float(b.low[0] - a.high[0]), float(a.low[0] - b.high[0]))


def _k_pair(source: Resolved, a: Patch, others: list[Patch]) -> tuple[Patch, float] | None:
    """The branch that makes a K-connection with ``a``, and their effective width ratio, within
    the limits of a joint with gap (AISC 360-22 Table K3.2A)."""
    for b in others:
        if not (a.branch and b.branch):
            continue
        shapes = [shape_of(source.joint.member(p.body)) for p in (a, b)]
        beff = hss_truss.beta_eff(a.B, [(s.width, s.depth) for s in shapes])
        gap = _gap(a, b)
        if 0.5 * (1 - beff) - 1e-6 <= gap / a.B <= 1.5 * (1 - beff) + 1e-6 and beff >= 0.35:
            return b, beff
    return None


def wall_checks(m: FreeMesh, res: FreeResult, forces: Iterable[Forces], method: Method,
                combo: str) -> list[CheckResult]:
    """Plastification of the walls of the tubes under what is welded to them."""
    out, forces = [], list(forces)
    found = [(p, _pull(p, res)) for p in patches(m.source)]
    for patch, pull in found:
        if pull is None or not patch.yields:
            continue
        Fy = grade_of(patch.wall.grade).Fy
        U, compressed = _use(m.source, patch.wall.member, patch.wall.axes[2] * patch.wall.outside,
                             forces, method, Fy)
        same = [(q, v) for q, v in found if q.wall is patch.wall and q is not patch
                and v is not None]
        balance = 0.0
        pair = _k_pair(m.source, patch, [q for q, _ in same])
        if pair is not None and pull.P:
            other = next(v for q, v in same if q is pair[0])
            balance = min(max(-other.P / pull.P, 0.0), 1.0)
            if balance >= 1 - BALANCED:
                balance = 1.0
        out.append(_plastification(patch, pull, Fy, U, compressed, balance,
                                   pair[1] if pair else 0.0, method, combo))
    return [c for c in out if c is not None] + round_checks(m, res, forces, method, combo)


def _plastification(p: Patch, f: Pull, Fy: float, U: float, compressed: bool, balance: float,
                    beff: float, method: Method, combo: str) -> CheckResult | None:
    c = Calc(method, combo)
    size = Fy * p.t ** 2
    if abs(f.P) < SMALL * size and abs(f.along) + abs(f.across) < SMALL * size * p.B:
        return None
    one, length = Kind.DIMENSIONLESS, Kind.LENGTH
    c.step(r"\beta", "b/B", p.beta, one, WALL_CLAUSE, b=(p.beta * p.B, length), B=(p.B, length))
    c.step(r"\eta", "l_b/B", p.eta, one, WALL_CLAUSE, l_b=(p.eta * p.B, length))
    c.step("U", "§K1.3", U, one, "AISC 360-22 Eq. K1-6")
    ratio = 0.0
    if balance < 1:
        if p.branch or p.beta > 0.3:
            Qf = hss.qf_transverse(U, p.beta, compressed)
            text = r"1.3 - 0.4 U/\beta \le 1.0"
        else:
            Qf, text = hss.qf_longitudinal(U, compressed), "1 - 0.3 U (1 + U)"
        c.step("Q_f", text if compressed else "1.0", Qf, one, WALL_CLAUSE)
        Rn = c.step("R_n", r"F_y t^2 \left[\frac{2\eta}{1-\beta} + \frac{4}{\sqrt{1-\beta}}"
                    r"\right] Q_f", hss_truss.rect_plastification_n(Fy, p.t, p.beta, p.eta, Qf),
                    Kind.FORCE, WALL_CLAUSE, F_y=(Fy, Kind.STRESS), t=(p.t, Kind.THICKNESS))
        Pc = c.available(Rn, hss.PLASTIFICATION, Kind.FORCE, WALL_CLAUSE)
        ratio += c.step("P/P_c", r"|P|/P_c", (1 - balance) * abs(f.P) / Pc, one, WALL_CLAUSE,
                        P=((1 - balance) * abs(f.P), Kind.FORCE))
        moments = [("ip", f.along, r"F_y t^2 l_b \left[\frac{1}{2\eta} + "
                    r"\frac{2}{\sqrt{1-\beta}} + \frac{\eta}{1-\beta}\right] Q_f",
                    hss_truss.rect_moment_plastification_ip(Fy, p.t, p.beta, p.eta,
                                                            p.eta * p.B, Qf))]
        if p.branch:  # a plate along the tube bends across it before the wall does
            moments.append(("op", f.across, r"F_y t^2 \left[\frac{l_b (1+\beta)}{2(1-\beta)} + "
                            r"\sqrt{\frac{2 B b (1+\beta)}{1-\beta}}\right] Q_f",
                            hss_truss.rect_moment_plastification_op(
                                Fy, p.t, p.B, p.beta * p.B, p.eta * p.B, Qf)))
        for key, value, text, Mn in moments:
            if abs(value) < SMALL * size * p.B:
                continue
            Mc = c.available(c.step(f"M_{{n,{key}}}", text, Mn, Kind.MOMENT, DG24),
                             hss.PLASTIFICATION, Kind.MOMENT, DG24)
            ratio += c.step(f"M_{{{key}}}/M_c", "|M|/M_c", abs(value) / Mc, one, DG24,
                            M=(abs(value), Kind.MOMENT))
    if balance > 0:
        Qf = hss.qf_transverse(U, beff, compressed)
        c.step(r"\beta_{eff}", "§K3", beff, one, "AISC 360-22 Eq. K3-16")
        Rk = c.step("R_{n,K}", r"9.8 F_y t^2 \beta_{eff} \sqrt{\gamma} Q_f",
                    hss_truss.rect_k_plastification_n(Fy, p.t, beff, p.B / (2 * p.t), Qf),
                    Kind.FORCE, "AISC 360-22 Eq. K3-7")
        Pk = c.available(Rk, RK, Kind.FORCE, "AISC 360-22 §K3")
        ratio += c.step("P_K/P_c", r"|P_K|/P_c", balance * abs(f.P) / Pk, one, "AISC 360-22 §K3",
                        P_K=(balance * abs(f.P), Kind.FORCE))
    r = c.result("", WALL_CLAUSE, ratio, 1.0, one)
    return r.model_copy(update={"id": f"free_joint.wall_yield.{p.wall.name}|{p.body}",
                                "text_id": "check.free_joint.wall_yield"})


RK = hss.J10_090
"""φ = 0.90 and Ω = 1.67 of Eq. K3-7."""


# ------------------------------------------------------------------------- round tubes
ROUND_CLAUSE = "AISC 360-22 §K1.3, §K3.2, §K4.2"
PLATE_CLAUSE = "AISC 360-22 §K1.3, §K2.2"
PUNCHING = Resistance(0.95, 1.58)
OPPOSITE = 0.9
"""Cosine between the sides of two pieces that are in one plane with the tube."""


def is_round(source: Resolved, body: str) -> bool:
    return any(m.name == body and shape_of(m).kind == "O" for m in source.joint.members)


@dataclass
class Spot:
    """What a piece covers of a round tube, with its resultant."""

    tube: str
    body: str
    edges: list[Edge]
    axis: Vector
    out: Vector
    """From the axis of the tube to the piece."""
    centre: Vector
    along: tuple[float, float]
    """Where it starts and ends on the axis of the tube."""
    across: float
    """Width across the tube."""
    kind: str
    """``round`` (a round branch), ``along`` or ``across`` (a plate), or empty: no formula."""
    P: float = 0.0
    """Away from the tube."""
    inside: float = 0.0
    outside: float = 0.0
    """Moments in the plane of the tube and the piece, and out of it."""

    @property
    def length(self) -> float:
        return self.along[1] - self.along[0]


def spots(source: Resolved) -> list[Spot]:
    """What is welded to the round tubes of the joint, by tube and body."""
    found: dict[tuple[str, str], list[Edge]] = {}
    for e in source.edges:
        wall, piece = source.pieces[e.to], source.pieces[e.piece]
        body = piece.body or piece.name
        if body != wall.body and not e.lap and is_round(source, wall.body):
            found.setdefault((wall.body, body), []).append(e)
    out = []
    for (tube, body), edges in found.items():
        m = source.joint.member(tube)
        x, y, z = m.axes()
        node = m.offset[0] * y + m.offset[1] * z
        ends = np.array([p for e in edges for p in (e.start, e.end)])
        if is_round(source, body):
            other = source.joint.member(body).axes()[0]
            side, kind = other - (other @ x) * x, "round"
        else:
            points = np.array([p for q in source.pieces.values() if (q.body or q.name) == body
                               for p in map(q.world, q.outline)])
            side = points.mean(axis=0) - node
            side = side - (side @ x) * x
            n = [source.pieces[e.piece].normal for e in edges]
            walls = {e.piece for e in edges}
            kind = "" if len(walls) != 1 else "along" if abs(n[0] @ x) < 0.05 else \
                "across" if abs(n[0] @ x) > 0.995 else ""
        if np.linalg.norm(side) < 1e-2:
            continue
        side = side / np.linalg.norm(side)
        s = (ends - node) @ x
        t = (ends - node) @ np.cross(x, side)
        half = source.pieces[edges[0].piece].thickness / 2 if kind == "across" else 0.0
        out.append(Spot(tube, body, edges, x, side, ends.mean(axis=0),
                        (float(s.min()) - half, float(s.max()) + half), float(np.ptp(t)), kind))
    return out


def _load(spot: Spot, res: FreeResult) -> bool:
    """Add up the forces of the welds; False when the model does not give them."""
    if any(e.size <= 0 for e in spot.edges):
        return False
    names = {(e.group, e.piece, e.to) for e in spot.edges}
    F, M = np.zeros(3), np.zeros(3)
    for w in res.welds:
        if (w.group, w.piece, w.to) not in names or w.start is None:
            continue
        for x, f in zip(w.station, w.forces, strict=True):
            F -= f
            M -= np.cross(w.start + x * w.along - spot.centre, f)
    spot.P = float(F @ spot.out)
    spot.inside = float(M @ np.cross(spot.axis, spot.out))
    spot.outside = float(M @ spot.axis)
    return True


def _shares(spot: Spot, others: list[Spot]) -> tuple[dict[str, float], float]:
    """How much of the force of a branch works in each type of connection (§K3), and the gap of
    its K-connection."""
    if not spot.P:
        return {"y": 1.0}, 0.0
    k = x = gap = 0.0
    for o in others:
        plane, part = float(o.out @ spot.out), o.P / spot.P
        if plane > OPPOSITE and part < 0 and o.kind == "round":
            if -part > k:
                k, gap = -part, max(o.along[0] - spot.along[1], spot.along[0] - o.along[1])
        elif plane < -OPPOSITE and part > 0 and \
                min(o.along[1], spot.along[1]) > max(o.along[0], spot.along[0]):
            x += part
    k = 1.0 if k >= 1 - BALANCED else k
    x = min(x, 1 - k)
    return {"k": k, "x": x, "y": 1 - k - x}, gap


def round_checks(m: FreeMesh, res: FreeResult, forces: list[Forces], method: Method, combo: str
                 ) -> list[CheckResult]:
    """The walls of the round tubes under what is welded to them."""
    out = []
    found = [s for s in spots(m.source) if _load(s, res)]
    for s in found:
        tube = shape_of(m.source.joint.member(s.tube))
        D, t = tube.depth, tube.walls[0].thickness
        Fy = grade_of(m.source.joint.member(s.tube).grade).Fy
        if not s.kind or abs(s.P) < SMALL * Fy * t ** 2 and \
                abs(s.inside) + abs(s.outside) < SMALL * Fy * t ** 2 * D:
            continue
        U, compressed = _use(m.source, s.tube, s.out, forces, method, Fy)
        others = [o for o in found if o is not s and o.tube == s.tube]
        c = Calc(method, combo)
        c.step("U", "§K1.3", U, Kind.DIMENSIONLESS, "AISC 360-22 Eq. K1-6")
        Qf = c.step("Q_f", "1 - 0.3 U (1 + U)" if compressed else "1.0",
                    hss.qf_longitudinal(U, compressed), Kind.DIMENSIONLESS,
                    "AISC 360-22 Eq. K1-3")
        rows = [_round_branch(c, m.source, s, others, D, t, Fy, Qf)] if s.kind == "round" else \
            [_round_plate(c, s, D, t, Fy, Qf)]
        if s.kind == "round":
            rows.append(_round_punching(Calc(method, combo), m.source, s, D, t, Fy))
        for key, r in rows:
            if r is not None:
                out.append(r.model_copy(update={"id": f"free_joint.{key}.{s.tube}|{s.body}",
                                                "text_id": f"check.free_joint.{key}"}))
    return out


def _round_branch(c: Calc, source: Resolved, s: Spot, others: list[Spot], D: float, t: float,
                  Fy: float, Qf: float) -> tuple[str, CheckResult]:
    one, gamma = Kind.DIMENSIONLESS, D / (2 * t)
    size = shape_of(source.joint.member(s.body)).depth
    beta = c.step(r"\beta", "D_b/D", size / D, one, ROUND_CLAUSE, D_b=(size, Kind.LENGTH),
                  D=(D, Kind.LENGTH))
    c.step(r"\gamma", "D/2t", gamma, one, ROUND_CLAUSE, t=(t, Kind.THICKNESS))
    parts, gap = _shares(s, others)
    ratio = 0.0
    if parts.get("k"):  # Eq. K3-5: both branches have the strength of the compressed one
        pushed = s if s.P < 0 else min((o for o in others if o.out @ s.out > OPPOSITE),
                                       key=lambda o: o.P)
        beta_c = shape_of(source.joint.member(pushed.body)).depth / D
        Qg = c.step("Q_g", "Eq. K3-6", hss_truss.round_gap_factor(gamma, gap, t), one,
                    "AISC 360-22 Eq. K3-6", g=(gap, Kind.LENGTH))
    texts = {"y": (r"F_y t^2 (3.1 + 15.6 \beta^2) \gamma^{0.2} Q_f", "K3-2",
                   lambda: hss_truss.round_ty_plastification_n(Fy, t, beta, gamma, Qf)),
             "x": (r"F_y t^2 \frac{5.7}{1 - 0.81 \beta} Q_f", "K3-3",
                   lambda: hss_truss.round_x_plastification_n(Fy, t, beta, Qf)),
             "k": (r"F_y t^2 (2.0 + 11.33 D_b/D) Q_g Q_f", "K3-4",
                   lambda: hss_truss.round_k_plastification_n(Fy, t, beta_c, Qg, Qf))}
    for key, share in parts.items():
        if share < 1e-6:
            continue
        text, eq, strength = texts[key]
        clause = f"AISC 360-22 Eq. {eq}"
        Rn = c.step(r"P_n \sin\theta", text, strength(), Kind.FORCE, clause,
                    F_y=(Fy, Kind.STRESS))
        Pc = c.available(Rn, hss.J10_090, Kind.FORCE, clause)
        ratio += c.step("P/P_c", "|P|/P_c", share * abs(s.P) / Pc, one, clause,
                        P=(share * abs(s.P), Kind.FORCE))
    for key, value, power, text, eq, Mn in (
            ("ip", s.inside, 2, r"5.39 F_y t^2 \gamma^{0.5} \beta D_b Q_f", "K4-1",
             hss_truss.round_moment_plastification_ip(Fy, t, beta, gamma, size, math.pi / 2, Qf)),
            ("op", s.outside, 1, r"F_y t^2 D_b \frac{3.0}{1 - 0.81 \beta} Q_f", "K4-3",
             hss_truss.round_moment_plastification_op(Fy, t, beta, size, math.pi / 2, Qf))):
        if abs(value) < SMALL * Fy * t ** 2 * D:
            continue
        clause = f"AISC 360-22 Eq. {eq}"
        Mc = c.available(c.step(f"M_{{n,{key}}}", text, Mn, Kind.MOMENT, clause), hss.J10_090,
                         Kind.MOMENT, clause)
        ratio += c.step(f"(M_{{{key}}}/M_c)^{power}", f"(|M|/M_c)^{power}",
                        (abs(value) / Mc) ** power, one, "AISC 360-22 Eq. K4-5",
                        M=(abs(value), Kind.MOMENT))
    return "wall_yield", c.result("", ROUND_CLAUSE, ratio, 1.0, one)


def _round_punching(c: Calc, source: Resolved, s: Spot, D: float, t: float, Fy: float
                    ) -> tuple[str, CheckResult | None]:
    """Eq. K3-1, for the force along the branch."""
    size = shape_of(source.joint.member(s.body)).depth
    way = source.joint.member(s.body).axes()[0]
    sine = float(way @ s.out)
    if size >= D - 2 * t or sine < 0.2:
        return "wall_punching", None
    clause = "AISC 360-22 Eq. K3-1"
    Rn = c.step("P_n", r"0.6 F_y t \pi D_b \frac{1 + \sin\theta}{2 \sin^2\theta}",
                hss_truss.round_punching(Fy, t, size, math.asin(min(sine, 1.0))), Kind.FORCE,
                clause, F_y=(Fy, Kind.STRESS), t=(t, Kind.THICKNESS), D_b=(size, Kind.LENGTH))
    return "wall_punching", c.result("", clause, abs(s.P) / sine,
                                     c.available(Rn, PUNCHING, Kind.FORCE, clause), Kind.FORCE)


def _round_plate(c: Calc, s: Spot, D: float, t: float, Fy: float, Qf: float
                 ) -> tuple[str, CheckResult | None]:
    """Table K2.1: a plate along the tube or across it."""
    one, along = Kind.DIMENSIONLESS, s.kind == "along"
    if along:
        size, text, eq = s.length, r"5.5 F_y t^2 (1 + 0.25 l_b/D) Q_f", "K2-2"
        Rn = 5.5 * Fy * t ** 2 * (1 + 0.25 * size / D) * Qf
        moment, Mn, how = s.inside, 0.8 * size * Rn, "0.8 l_b R_n"
    else:
        size, text, eq = s.across, r"F_y t^2 \frac{5.5}{1 - 0.81 B_b/D} Q_f", "K2-1"
        if not 0.2 <= size / D <= 1.0:
            return "wall_yield", None
        Rn = Fy * t ** 2 * 5.5 / (1 - 0.81 * size / D) * Qf
        moment, Mn, how = s.outside, 0.5 * size * Rn, "0.5 B_b R_n"
    clause = f"AISC 360-22 Eq. {eq}"
    c.step("R_n", text, Rn, Kind.FORCE, f"{clause}a", F_y=(Fy, Kind.STRESS),
           t=(t, Kind.THICKNESS), D=(D, Kind.LENGTH),
           **{"l_b" if along else "B_b": (size, Kind.LENGTH)})
    Pc = c.available(Rn, hss.J10_090, Kind.FORCE, clause)
    ratio = c.step("P/P_c", "|P|/P_c", abs(s.P) / Pc, one, clause, P=(abs(s.P), Kind.FORCE))
    Mc = c.available(c.step("M_n", how, Mn, Kind.MOMENT, f"{clause}b"), hss.J10_090,
                     Kind.MOMENT, clause)
    ratio += c.step("M/M_c", "|M|/M_c", abs(moment) / Mc, one, clause,
                    M=(abs(moment), Kind.MOMENT))
    return "wall_yield", c.result("", PLATE_CLAUSE, ratio, 1.0, one)


# ------------------------------------------------------------------------- pairs of angles
@dataclass
class Pair:
    """Two angles on both sides of a plate, each with a leg bolted to the same support."""

    through: list[BoltLine]
    legs: list[tuple[Piece, Piece, list[BoltLine]]]
    """(leg on the plate, leg on the support, bolts of the latter)."""
    support: str


def _legs(source: Resolved) -> dict[str, list[Piece]]:
    """The two legs of each angle, by angle: those of a double angle apart."""
    out: dict[str, list[Piece]] = {}
    for p in source.pieces.values():
        wall = p.name.rsplit(".", 1)[-1]
        if p.body and wall.startswith("leg_"):
            out.setdefault(f"{p.body}|{wall[5:]}", []).append(p)
    return {k: v for k, v in out.items() if len(v) == 2}


def pairs(source: Resolved) -> list[Pair]:
    legs = _legs(source)
    other = {a.name: b for two in legs.values() for a, b in (two, two[::-1])}
    groups: dict[tuple[str, ...], list[BoltLine]] = {}
    for b in source.bolts:
        ends = (b.pieces[0], b.pieces[-1])
        if len(b.pieces) >= 3 and not b.blind and all(n in other for n in ends):
            groups.setdefault(ends, []).append(b)
    out = []
    for ends, through in groups.items():
        found, supports = [], set()
        for name in ends:
            back = other[name]
            own = [b for b in source.bolts if back.name in b.pieces]
            supports |= {n for b in own for n in b.pieces if n != back.name}
            found.append((source.pieces[name], back, own))
        if all(own for *_, own in found) and len(supports) == 1:
            out.append(Pair(through, found, supports.pop()))
    return out


def prying_checks(m: FreeMesh, planes: list[Vector], method: Method, combo: str
                  ) -> list[CheckResult]:
    """Tension of the bolts of each pair of angles to its support, with prying."""
    from openfemconex.free_joint_checks import piece_forces

    out = []
    by_piece: dict[str, Vector] = {}
    for (_, name), rows in piece_forces(m, planes).items():
        axes = m.source.pieces[name].axes[:2]
        by_piece[name] = by_piece.get(name, np.zeros(3)) + sum(F for _, F in rows) @ axes
    for pair in pairs(m.source):
        T, n = 0.0, 0
        for web, back, own in pair.legs:
            away = back.axes[2] * np.sign((_middle(web) - back.origin) @ back.axes[2])
            T += float(by_piece.get(web.name, np.zeros(3)) @ away)
            n += len(own)
        if T <= 0:
            continue
        worst = max((c for leg in pair.legs if (c := _prying(leg, T / n, method, combo))
                     is not None), key=lambda c: c.ratio, default=None)
        if worst is not None:
            groups = dict.fromkeys(b.group for *_, own in pair.legs for b in own)
            out.append(worst.model_copy(update={
                "id": f"free_joint.prying.{'|'.join(groups)}",
                "text_id": "check.free_joint.prying"}))
    return out


def _middle(p: Piece) -> Vector:
    return p.world(np.mean(p.outline, axis=0))


def _prying(leg: tuple[Piece, Piece, list[BoltLine]], T: float, method: Method, combo: str
            ) -> CheckResult | None:
    """AISC Manual Part 9 for an angle: b from the middle of the other leg to the bolts, a from
    them to the edge of the leg."""
    web, back, own = leg
    across = back.axes @ web.axes[2]  # in the leg, away from the other one
    across = across[:2] / np.linalg.norm(across[:2])
    heel = float(back.local(web.origin)[:2] @ across)
    corners = np.array(back.outline) @ across
    if abs(corners.min() - heel) > abs(corners.max() - heel):
        across, heel, corners = -across, -heel, -corners
    lines = {round(float(back.local(b.point)[:2] @ across), 1) for b in own}
    along = np.array([-across[1], across[0]])
    ends = np.array(back.outline) @ along
    s = sorted(float(back.local(b.point)[:2] @ along) for b in own)
    if len(lines) != 1 or own[0].blind:
        return None  # two lines of bolts: the manual has no formula
    b = lines.pop() - heel
    a = float(corners.max()) - heel - b
    pitch = min([q - p for p, q in zip(s, s[1:], strict=False)], default=math.inf)
    p = min(pitch, 2 * b, 2 * min(s[0] - ends.min(), ends.max() - s[-1]) if len(s) == 1
            else pitch)
    bolt = own[0]
    if b <= bolt.diameter / 2 or a <= 0 or p <= bolt.hole:
        return None
    spec = BoltSpec(diameter=bolt.diameter, grade=bolt.grade, threads=Threads(bolt.threads))
    B = kernel_bolts.bolt_tension(spec, T, method, combo).capacity
    return prying_tension(B, back.thickness, b, a, p, bolt.diameter, bolt.hole,
                          grade_of(back.grade).Fu, T, method, combo)


# ------------------------------------------------------------------------- what stays out
def notes(source: Resolved, label=str) -> list[str]:
    """What the formulas of this module do not cover of a joint."""
    from openfemconex.i18n import tr

    out = []
    found = patches(source)
    for p in found:
        where = {"wall": label(p.wall.name), "body": label(p.body)}
        if any(e.size <= 0 for e in p.edges):
            out.append(tr("{wall}: {body} llega con penetración completa y el modelo no da la "
                          "fuerza de esa soldadura; la fluencia de la pared del tubo depende "
                          "solo del modelo.", **where))
        elif not p.yields:
            out.append(tr("{wall}: {body} cubre más de 0.85 del ancho; la fluencia local, el "
                          "punzonamiento y las paredes laterales del tubo dependen solo del "
                          "modelo.", **where))
        elif any(q.wall is p.wall and q is not p and _gap(p, q) < 0 for q in found):
            out.append(tr("{wall}: {body} se traslapa con otra barra; la fluencia de la pared se "
                          "verifica como si estuviera sola.", **where))
    for s in spots(source):
        where = {"tube": label(s.tube), "body": label(s.body)}
        if any(e.size <= 0 for e in s.edges):
            out.append(tr("{tube}: {body} llega con penetración completa y el modelo no da la "
                          "fuerza de esa soldadura; la fluencia de la pared del tubo depende "
                          "solo del modelo.", **where))
        elif not s.kind or s.kind == "across" and not \
                0.2 <= s.across / shape_of(source.joint.member(s.tube)).depth <= 1.0:
            out.append(tr("{tube}: no hay fórmula de la AISC para lo que {body} le hace a la pared "
                          "de un tubo redondo; depende solo del modelo.", **where))
        elif s.kind != "round":
            out.append(tr("{tube}: la fluencia de la pared bajo {body} se verifica sin el momento "
                          "que la dobla fuera de su plano, que no tiene fórmula.", **where))
    bolted = dict.fromkeys(n for b in source.bolts for n in b.pieces if source.pieces[n].outside)
    if bolted:
        out.append(tr("{walls}: la pared de un tubo con pernos depende solo del modelo.",
                      walls=", ".join(label(n) for n in bolted)))
    return out
