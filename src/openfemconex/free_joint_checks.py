# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Checks of a free joint, AISC 360-22.

The forces of every bolt and weld are those of the CalculiX model, prying included:

* pieces: plastic strain (:func:`openfemconex.free_joint.fem.mean_strain`) up to the limit;
* bolts: tension, shear, both together, bearing and tearout (§J3), and the deformation of their
  shear planes, because the law of the model stops growing at the available strength;
* fillets: force per length (§J2.4) and deformation, averaged over a tenth of the weld;
* block shear (§J4.3) and rupture of the net section in tension (§J4.1) and in shear (§J4.2), or
  of the flange of a bent beam (§H4, §F13.1),
  of the pieces of a **regular** group of bolts: a complete grid whose pieces end in the
  direction of the force. For the others :func:`unformulated` says that only the model covers
  these limit states.

:func:`layout` does not depend on the loads: spacing and edge distances of the bolts, and size
and length of the fillets. The concrete and its anchors are in
:mod:`openfemconex.free_joint_anchors`.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace

import numpy as np
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.model import BoltSpec, Threads
from openconex.kernel import bolts as kernel_bolts
from openconex.kernel.design import FLEXURE, TENSION_RUPTURE, Calc, Resistance
from openconex.kernel.elements import HOLE_ALLOWANCE, block_shear, shear_rupture, tension_rupture
from openconex.kernel.welds import fillet_size_checks, fillet_weld_per_length
from openconex.units import Kind

from openfemconex import detailing
from openfemconex.free_joint.fem import FreeResult, WeldLine
from openfemconex.free_joint.mesh import FreeMesh
from openfemconex.free_joint.model import Forces, Reduce, Taper
from openfemconex.free_joint.pieces import (
    BoltLine,
    Edge,
    Piece,
    Resolved,
    is_facet,
    shape_of,
    standard_hole,
)
from openfemconex.free_joint.steels import grade_of, is_expected
from openfemconex.free_joint_seismic import Quake, area_of, plastic_of, tabulated
from openfemconex.shear_tab_fem import DELTA_MAX
from openfemconex.verdict import unconverged, worst

__all__ = ["PREFIX", "Grid", "fem_checks", "grid_of", "group_checks", "layout",
           "piece_forces", "unformulated", "weld_windows", "whole_welds"]

PREFIX = "free_joint"
GROOVE = Resistance(0.75, 2.00)
RING = 0.9
"""Cosine with the axis of a tube under which a weld goes around it, not along it."""
AISC = "AISC 360-22"
STRAIN_CLAUSE = f"FEM; {AISC} Apéndice 1, §1.3.3a; EN 1993-1-5 §C.8"
DENT = 0.03
"""Largest dent of the wall of a tube over its width (IIW, CIDECT); AISC 360-22 gives none."""
DENT_CLAUSE = "FEM; IIW, CIDECT (3 % b)"
BUCKLING_CLAUSE = f"FEM; {AISC} §E1, §E3, §J4.4"
COMPRESSION = Resistance(0.90, 1.67)
SMALL = 1e-3
"""Force of a group on a piece, over the strength of its bolts, that needs no formula."""
Vector = np.ndarray


def _named(r: CheckResult, key: str, *where: str) -> CheckResult:
    """``r`` as the check ``key`` of a piece or a group; the names go at the end of its id."""
    return r.model_copy(update={"id": f"{PREFIX}.{key}." + "|".join(where),
                                "text_id": f"check.{PREFIX}.{key}"})


def _worst(checks: Iterable[CheckResult]) -> CheckResult:
    found = worst(checks)
    assert found is not None
    return found


# ------------------------------------------------------------------------- edges of a piece
@dataclass
class Edges:
    """Which edges of the pieces are free: neither welded, nor the junction of a rolled shape,
    nor the end of the model, past which the member goes on."""

    source: Resolved
    joined: dict[str, list[Edge]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for e in self.source.edges:
            self.joined.setdefault(e.piece, []).append(e)

    def free(self, piece: Piece, index: int, point: Vector) -> bool:
        """Whether an edge is free at a point of it, in the axes of the piece."""
        q = piece.world(point)
        if any(e.index == index and self.source.pieces[e.to].holds(q)
               for e in self.joined.get(piece.name, ())):
            return False
        axes = self.source.joint.member(piece.member).axes() if piece.member else None
        return axes is None or not any(
            end.member == piece.member and abs(float((q - end.point) @ axes[0])) < 1.0
            for end in self.source.ends)

    def run(self, piece: Piece, start: Vector, way: Vector) -> tuple[float, bool]:
        """(distance from a point of the piece to its edge along ``way``, whether it is free)."""
        best, found = math.inf, False
        for i in piece.sides:
            a, b = (np.array(p) for p in piece.edge(i))
            d = b - a
            cross = way[0] * d[1] - way[1] * d[0]
            if abs(cross) < 1e-9:
                continue
            r = a - start
            t = (r[0] * d[1] - r[1] * d[0]) / cross
            s = (r[0] * way[1] - r[1] * way[0]) / cross
            if 1e-6 < t < best and -1e-9 <= s <= 1 + 1e-9:
                best, found = float(t), self.free(piece, i, start + t * way)
        return best, found

    def nearest(self, piece: Piece, point: Vector) -> float:
        """Distance to the closest free edge; infinite without one."""
        best = math.inf
        for i in piece.sides:
            a, b = (np.array(p) for p in piece.edge(i))
            d = b - a
            foot = a + min(max(float((point - a) @ d / (d @ d)), 0.0), 1.0) * d
            distance = float(np.linalg.norm(point - foot))
            if distance < best and self.free(piece, i, foot):
                best = distance
        return best


# ------------------------------------------------------------------------- bolts
def _spec(b: BoltLine) -> BoltSpec:
    if b.blind:  # only its diameter counts
        return BoltSpec(diameter=b.diameter, grade="ASTM F3125 Gr. A325")
    return BoltSpec(diameter=b.diameter, grade=b.grade, threads=Threads(b.threads))


def _bolt_shear(spec: BoltSpec, V: float, filler: float, method: Method,
                combo: str) -> CheckResult:
    """Shear of one plane of a bolt, reduced where it crosses loose fillers."""
    if filler >= 1:
        return kernel_bolts.bolt_shear(spec, V, method, combo=combo)
    clause = "AISC 360-22 §J3.7, §J5.2"
    c = Calc(method, combo)
    rn = c.step("R_n", r"[1 - 0.4\,(t - 0.25)]\,F_{nv} A_b", filler * spec.Fnv * spec.area,
                Kind.FORCE, clause, F_nv=(spec.Fnv, Kind.STRESS), A_b=(spec.area, Kind.AREA))
    return c.result("", clause, V, c.available(rn, kernel_bolts.BOLT, Kind.FORCE, clause),
                    Kind.FORCE)


def _blind_checks(b: BoltLine, group: str, rows, method: Method, combo: str
                  ) -> list[CheckResult]:
    """A blind bolt, with the strengths of its manufacturer. Together, shear and tension add up."""
    clause, factor = "Datos del fabricante", Resistance(b.phi, 1.5 / b.phi)
    V, T = max(v for v, _ in rows), max(t for _, t in rows)

    def one(key: str, demand: float, Rn: float) -> CheckResult:
        c = Calc(method, combo)
        return _named(c.result("", clause, demand, c.available(
            c.step("R_n", clause, Rn, Kind.FORCE, clause), factor, Kind.FORCE, clause),
            Kind.FORCE), key, group)

    out = [one("bolt_shear", V, b.shear)]
    if b.tension <= 0:
        return out
    c = Calc(method, combo)
    Vc, Tc = (c.available(R, factor, Kind.FORCE, clause) for R in (b.shear, b.tension))
    v, t = max(rows, key=lambda r: r[0] / Vc + r[1] / Tc)
    sums = c.step("V/V_c + T/T_c", "V/V_c + T/T_c", v / Vc + t / Tc, Kind.DIMENSIONLESS, clause)
    return [*out, one("bolt_tension", T, b.tension),
            _named(c.result("", clause, sums, 1.0, Kind.DIMENSIONLESS), "bolt_combined", group)]


def piece_forces(m: FreeMesh, planes: list[Vector]) -> dict[tuple[str, str],
                                                            list[tuple[BoltLine, Vector]]]:
    """(group, piece) -> each bolt and its force on the piece, in the axes of the plate [N]."""
    total: dict[tuple[int, str], Vector] = {}
    lines: dict[int, BoltLine] = {}
    for p, F in zip(m.planes, planes, strict=True):
        k, i = id(p.bolt), p.piece
        lines[k] = p.bolt
        for name, force in ((p.bolt.pieces[i], F), (p.bolt.pieces[i + 1], -F)):
            total[k, name] = total.get((k, name), np.zeros(3)) + force
    out: dict[tuple[str, str], list[tuple[BoltLine, Vector]]] = {}
    for (k, name), F in total.items():
        b = lines[k]
        out.setdefault((b.group, name), []).append((b, m.source.pieces[name].axes[:2] @ F))
    return out


def _clear(edges: Edges, piece: Piece, b: BoltLine, way: Vector) -> float | None:
    """Clear distance of §J3.11 from the hole of a bolt along ``way``, to the edge or to the next
    hole; None where the piece does not end."""
    at = piece.local(b.point)[:2]
    distance, free = edges.run(piece, at, way)
    clear = distance - b.hole / 2 if free else math.inf
    for x, y, d in piece.holes:
        rel = np.array([x, y]) - at
        along, off = float(rel @ way), abs(float(rel[0] * way[1] - rel[1] * way[0]))
        if along > 1.0 and off < d / 2:
            clear = min(clear, along - math.sqrt(d * d / 4 - off * off) - b.hole / 2)
    return max(clear, 0.0) if math.isfinite(clear) else None


def _bolt_checks(m: FreeMesh, res: FreeResult, edges: Edges, method: Method,
                 combo: str) -> list[CheckResult]:
    out: list[CheckResult] = []
    lines: dict[str, list[BoltLine]] = {}
    for b in m.source.bolts:
        lines.setdefault(b.group, []).append(b)
    slips: dict[str, float] = {}
    filler: dict[str, float] = {}
    for p, slip in zip(m.planes, res.slips, strict=True):
        slips[p.bolt.group] = max(slips.get(p.bolt.group, 0.0),
                                  p.series * float(np.linalg.norm(slip)))
        filler[p.bolt.group] = min(filler.get(p.bolt.group, 1.0), p.filler)
    for group, rows in res.bolts.items():
        spec = _spec(lines[group][0])
        V, T = max(v for v, _ in rows), max(t for _, t in rows)
        out += _blind_checks(lines[group][0], group, rows, method, combo) \
            if lines[group][0].blind else [
                _named(_bolt_shear(spec, V, filler[group], method, combo), "bolt_shear", group),
                _named(kernel_bolts.bolt_tension(spec, T, method, combo), "bolt_tension", group),
                _named(_worst(kernel_bolts.bolt_tension_shear(spec, t, v / filler[group],
                                                              method, combo=combo)
                              for v, t in rows), "bolt_combined", group)]
        c = Calc(method, combo)
        clause = "AISC Manual Parte 7; FEM"
        slip = c.step(r"\Delta", "FEM", slips[group], Kind.LENGTH, "FEM")
        limit = c.step(r"\Delta_{max}", "0.34 in", DELTA_MAX, Kind.LENGTH, clause)
        out.append(_named(c.result("", clause, slip, limit, Kind.LENGTH), "bolt_slip", group))
    for (group, name), forces in piece_forces(m, res.planes).items():
        piece = m.source.pieces[name]
        Fu, t = grade_of(piece.grade).Fu, piece.thickness
        bearing, tearout = [], []
        for b, F in forces:
            R = float(np.linalg.norm(F))
            bearing.append(kernel_bolts.bolt_bearing(_spec(b), t, Fu, R, method, combo=combo))
            clear = _clear(edges, piece, b, F / R) if R > 1e-6 else None
            if clear is not None:
                tearout.append(kernel_bolts.bolt_tearout(_spec(b), t, Fu, clear, R, method,
                                                         combo=combo))
        out.append(_named(_worst(bearing), "bearing", group, name))
        if tearout:
            out.append(_named(_worst(tearout), "tearout", group, name))
    return out


# ------------------------------------------------------------------------- regular groups
@dataclass
class Grid:
    """Bolts at every crossing of two families of perpendicular lines."""

    axes: Vector
    """Rows: the directions of the lines."""
    places: tuple[list[float], list[float]]
    """Coordinates of the bolts along each axis."""


def grid_of(points: Vector) -> Grid | None:
    """The grid that a group fills, or None."""
    points = np.asarray(points, dtype=float)
    ways = [np.array([1.0, 0.0])]
    if len(points) > 1:
        gaps = points[1:] - points[0]
        near = gaps[int(np.argmin(np.hypot(*gaps.T)))]
        ways.insert(0, near / np.linalg.norm(near))
    for a in ways:
        axes = np.array([a, [-a[1], a[0]]])
        places = []
        for x in np.sort(points @ axes.T, axis=0).T:
            places.append([float(x[0]), *(float(v) for u, v in zip(x, x[1:], strict=False)
                                          if v - u > 0.5)])
        if len(places[0]) * len(places[1]) == len(points):
            return Grid(axes, (places[0], places[1]))
    return None


@dataclass
class _Row:
    """A regular group seen along one of its directions, that of the force on the piece."""

    way: Vector
    across: Vector
    near: float
    far: float
    """First and last row of bolts along ``way``."""
    lines: list[float]
    """Lines of bolts along ``way``, by their coordinate across."""
    rows: int
    others: Vector
    """Bolts of other groups on the piece."""

    @property
    def width(self) -> float:
        return self.lines[-1] - self.lines[0]

    @property
    def length(self) -> float:
        return self.far - self.near

    def at(self, along: float, line: float) -> Vector:
        return along * self.way + line * self.across

    def beyond(self, way: Vector) -> bool:
        """Whether another group of the piece is past this one along ``way``."""
        if not len(self.others):
            return False
        own = max(float(self.at(a, c) @ way) for a in (self.near, self.far)
                  for c in (self.lines[0], self.lines[-1]))
        return bool((self.others @ way > own + 1.0).any())


def _seen(grid: Grid, k: int, sign: float, others: Vector) -> _Row:
    """The grid along its axis ``k``, positive in the sense ``sign``."""
    along = sorted(sign * v for v in grid.places[k])
    return _Row(sign * grid.axes[k], grid.axes[1 - k], along[0], along[-1],
                sorted(grid.places[1 - k]), len(along), others)


def _webs(source: Resolved, piece: Piece, s: _Row) -> list[float]:
    """Where the webs of the shape of a flange join its face along the force, by their coordinate
    across it: a block with tension there would have to tear the web too."""
    if not piece.body:
        return []
    out = []
    for e in source.edges:
        if e.group == f"{piece.body}.rolled" and e.to == piece.name:
            a, b = (piece.local(p)[:2] for p in (e.start, e.end))
            if abs(float((b - a) @ s.across)) < 0.01 * float(np.linalg.norm(b - a)):
                out.append(float(a @ s.across))
    return out


def _block(edges: Edges, piece: Piece, s: _Row, hole: float) -> tuple[float, float, float,
                                                                     float] | None:
    """(A_gv, A_nv, A_nt, U_bs) of the weakest block that the force can tear out; None when the
    piece does not end in the direction of the force."""
    t, dh = piece.thickness, hole + HOLE_ALLOWANCE
    ends = [edges.run(piece, s.at(s.far, c), s.way) for c in s.lines]
    if s.beyond(s.way) or not all(free for _, free in ends):
        return None
    shear = [s.length + run for run, _ in ends]
    lost, m = (s.rows - 0.5) * dh, len(s.lines)
    found = []
    if m > 1:
        gross = t * (shear[0] + shear[-1])
        found.append((gross, gross - 2 * t * lost, t * (s.width - (m - 1) * dh), 1.0))
    webs = _webs(edges.source, piece, s)
    halves = [[c for c in s.lines if c < w] for w in webs] if len(webs) == 1 else []
    if halves and 0 < len(halves[0]) < m:  # the two halves of a flange, off its web
        k = len(halves[0])
        sides = [edges.run(piece, s.at(s.near, s.lines[i]), w * s.across)
                 for i, w in ((0, -1.0), (-1, 1.0))]
        if all(free for _, free in sides) and not any(s.beyond(w * s.across) for w in (-1.0, 1.0)):
            gross = t * (shear[k - 1] + shear[k])
            wide = s.width - (s.lines[k] - s.lines[k - 1]) + sides[0][0] + sides[1][0]
            found.append((gross, gross - 2 * t * lost, t * (wide - (m - 1) * dh), 1.0))
    for line, other, way in ((0, -1, -1.0), (-1, 0, 1.0)):
        side, free = edges.run(piece, s.at(s.near, s.lines[line]), way * s.across)
        crossed = any(way * w > way * s.lines[other] for w in webs)
        if free and not s.beyond(way * s.across) and not crossed:
            gross = t * shear[other]
            # the tension is not uniform across several lines of bolts (Commentary J4.3)
            found.append((gross, gross - t * lost, t * (s.width + side - (m - 0.5) * dh),
                          0.5 if m > 1 else 1.0))
    if not found:
        return None
    steel = grade_of(piece.grade)

    def strength(b) -> float:
        return min(0.6 * steel.Fu * b[1], 0.6 * steel.Fy * b[0]) + b[3] * steel.Fu * b[2]

    return min(((gv, max(nv, 0.0), max(nt, 0.0), u) for gv, nv, nt, u in found), key=strength)


def _together(r: list[tuple[CheckResult, float]], demand: float) -> CheckResult:
    """One check for the two components of a force: their ratios combined as the root of the sum
    of the squares, with the steps of the larger one."""
    main = max((c for c, _ in r), key=lambda c: c.ratio)
    if len(r) == 1:
        return main
    ratio = math.hypot(*(c.ratio for c, _ in r))
    c = Calc(Method.LRFD, main.combo, list(main.steps))
    first, second = (x for x, _ in r)
    c.step("r", r"\sqrt{r_1^2 + r_2^2}", ratio, Kind.DIMENSIONLESS, "AISC Manual Parte 9",
           r_1=(first.ratio, Kind.DIMENSIONLESS), r_2=(second.ratio, Kind.DIMENSIONLESS))
    capacity = demand / ratio if ratio > 0 else main.capacity
    return c.result("", main.clause, demand, capacity, Kind.FORCE)


def _wrench(m: FreeMesh, name: str, at: Vector, forces: list[Forces]) -> tuple[Vector, Vector,
                                                                             Vector] | None:
    """(force, moment, point of its axis) that the far side of a member brings to the section
    that goes through ``at``; None where they are not known: a continuous member."""
    joint, bar = m.source.joint, m.source.joint.member(name)
    if bar.continuous:
        return None

    def axis(n: str, x: float) -> Vector:
        way = joint.member(n).axes()[0]
        end = next(e.point for e in m.source.ends if e.member == n and e.sign > 0)
        return end + (x - float(end @ way)) * way

    point = axis(name, float(at @ bar.axes()[0]))
    own = [f for f in forces if f.member == name]
    if not own and not bar.supported:
        return None
    sign = 1.0 if own else -1.0  # what holds the joint answers to the others
    F, M = np.zeros(3), np.zeros(3)
    for f in own or forces:
        a = joint.member(f.member).axes()
        force = np.array([f.N, f.Vy, f.Vz]) @ a
        F += sign * force
        M += sign * (np.array([f.Mx, f.My, f.Mz]) @ a
                     + np.cross(axis(f.member, f.position) - point, force))
    return F, M, point


def _flange(m: FreeMesh, piece: Piece, s: _Row, dh: float, forces: list[Forces], method: Method,
            combo: str) -> CheckResult | None:
    """Rupture of the flange of a bent I shape through its bolts, at the row next to the rest of
    the member (§H4, with §F13.1); None where it does not apply: the bending does not govern the
    flange, or it is not known."""
    source = m.source
    part = piece.name.rpartition(".")[2]
    if not piece.body or piece.body != piece.member or part not in ("top", "bottom"):
        return None
    bar = source.joint.member(piece.member)
    shape = shape_of(bar)
    if shape.kind not in ("W", "I") or any(isinstance(o, Taper | Reduce) and o.member == bar.name
                                for o in source.joint.operations):
        return None
    axes = bar.axes()
    if abs(float(s.way @ (piece.axes[:2] @ axes[0]))) < 0.99:
        return None
    middle = (s.lines[0] + s.lines[-1]) / 2
    found = _wrench(m, bar.name, piece.world(s.at(s.near, middle)), forces)
    if found is None:
        return None
    N, M = max(float(found[0] @ axes[0]), 0.0), abs(float(found[1] @ axes[1]))
    arm = shape.depth - piece.thickness
    if M / arm <= N / 2 or abs(float(found[1] @ axes[2])) > 0.05 * M:
        return None
    steel, t, lines = grade_of(piece.grade), piece.thickness, len(s.lines)
    length, area, moment = Kind.LENGTH, Kind.AREA, Kind.MOMENT
    holes = lines * dh * t
    Z = plastic_of(bar)
    c = Calc(method, combo)
    if is_expected(bar.grade):  # it yields by design: before it breaks
        clause = "AISC 358-22 §7.5, Eq. 7.5-1"
        c.step("M_u", "", M, moment, clause)
        net = c.step(r"Z_{net}", r"Z_x - n\,(d_h + 1/16)\,t_f (d - t_f)", Z - holes * arm,
                     Kind.SECTION_MODULUS, clause, Z_x=(Z, Kind.SECTION_MODULUS),
                     n=(lines, Kind.DIMENSIONLESS), t_f=(t, length))
        need = c.step(r"R_y F_y Z_x", "", steel.Fy * Z, moment, clause)
        cap = c.step(r"R_t F_u Z_{net}", "", steel.Fu * net, moment, clause)
        return c.result("", clause, need, cap, moment)
    clause = "AISC 360-22 §H4, §F13.1"
    wide = next(w.width for w in shape.walls if w.part == part)
    afg = c.step("A_{fg}", "b_f t_f", wide * t, area, clause)
    afn = c.step("A_{fn}", r"A_{fg} - n\,(d_h + 1/16)\,t_f", afg - holes, area, clause,
                 n=(lines, Kind.DIMENSIONLESS))
    Yt = 1.0 if steel.Fy / steel.Fu <= 0.8 else 1.1
    if steel.Fu * afn < Yt * steel.Fy * afg:
        S = float(tabulated(bar.section).get("Sx") or 2 * shape.inertia("y") / shape.depth)
        mn = c.step("M_n", r"\frac{F_u A_{fn}}{A_{fg}} S_x", steel.Fu * afn / afg * S, moment,
                    clause, S_x=(S, Kind.SECTION_MODULUS))
    else:
        mn = c.step("M_n", "F_y Z_x", steel.Fy * Z, moment, clause,
                    Z_x=(Z, Kind.SECTION_MODULUS))
    cap = c.available(mn, FLEXURE, moment, clause, "M_n")
    if N > 0:  # both flanges have holes; the least U of Table D3.1 for a W, its case 7
        ae = c.step("A_e", r"0.85\,(A_g - 2 n\,(d_h + 1/16)\,t_f)",
                    0.85 * (area_of(bar) - 2 * holes), area, clause)
        pn = c.step("P_n", "F_u A_e", steel.Fu * ae, Kind.FORCE, clause)
        pc = c.available(pn, TENSION_RUPTURE, Kind.FORCE, clause, "P_n")
        ratio = c.step("r", r"\frac{P_r}{P_c} + \frac{M_r}{M_c}", N / pc + M / cap,
                       Kind.DIMENSIONLESS, clause, P_r=(N, Kind.FORCE), M_r=(M, moment))
        return c.result("", clause, M, M / ratio, moment)
    return c.result("", clause, M, cap, moment)


def _through_web(m: FreeMesh, piece: Piece, s: _Row, forces: list[Forces], method: Method,
                 combo: str) -> CheckResult | None:
    """Rupture of a pulled I shape at the first row of the bolts of its web, with its whole net
    section and its shear lag (§D3); None where it does not apply."""
    source = m.source
    if not piece.body or piece.body != piece.member or piece.name.rpartition(".")[2] != "web":
        return None
    bar = source.joint.member(piece.member)
    shape = shape_of(bar)
    if shape.kind not in ("W", "I") or any(isinstance(o, Taper | Reduce) and o.member == bar.name
                                for o in source.joint.operations):
        return None
    axes = bar.axes()
    if abs(float(s.way @ (piece.axes[:2] @ axes[0]))) < 0.99:
        return None
    middle = (s.lines[0] + s.lines[-1]) / 2
    found = _wrench(m, bar.name, piece.world(s.at(s.near, middle)), forces)
    N = float(found[0] @ axes[0]) if found is not None else 0.0
    if N <= 0:
        return None
    # the holes of a row of each wall, and the walls that take part in the joint
    lost, joined = 0.0, set()
    for wall in source.pieces.values():
        if wall.body != bar.name:
            continue
        across = np.cross(wall.normal, axes[0])
        places: dict[float, float] = {}
        for b in source.bolts:
            if wall.name in b.pieces:
                places[round(float(b.point @ across))] = b.hole + HOLE_ALLOWANCE
        lost += wall.thickness * sum(places.values())
        if places:
            joined.add(wall.name.rpartition(".")[2])
    clause = "AISC 360-22 §D3, Table D3.1"
    c = Calc(method, combo)
    gross = area_of(bar)
    an = c.step("A_n", r"A_g - \sum (d_h + 1/16)\,t", gross - lost, Kind.AREA, clause,
                A_g=(gross, Kind.AREA))
    if joined >= {"web", "top", "bottom"}:
        U = c.step("U", "1.0", 1.0, clause=f"{clause}, case 1")
    else:  # half of the shape cut along the middle of its web; the fillets go with the web
        web = shape.wall("web").thickness
        flanges = [(w.width * w.thickness / 2, w.width / 4) for w in shape.walls
                   if w.part != "web"]
        rest = gross / 2 - sum(a for a, _ in flanges)
        x = (sum(a * y for a, y in flanges) + rest * web / 4) / (gross / 2)
        U = c.step("U", r"\max(1 - \bar{x}/l,\ 0.70\ (n \ge 4))",
                   max(1 - x / s.length if s.length > 0 else 0.0, 0.70 if s.rows >= 4 else 0.0),
                   clause=f"{clause}, cases 2 and 7", x=(x, Kind.LENGTH), l=(s.length, Kind.LENGTH))
    ae = c.step("A_e", "U A_n", U * an, Kind.AREA, clause)
    pn = c.step("P_n", "F_u A_e", grade_of(piece.grade).Fu * ae, Kind.FORCE, clause)
    return c.result("", clause, N, c.available(pn, TENSION_RUPTURE, Kind.FORCE, clause, "P_n"),
                    Kind.FORCE)


def group_checks(m: FreeMesh, planes: list[Vector], edges: Edges, method: Method,
                 combo: str, forces: Iterable[Forces] = ()) -> list[CheckResult]:
    """Block shear and net sections of each piece of each regular group. ``forces``: those of the
    members."""
    loads = list(forces)
    out: list[CheckResult] = []
    everything = piece_forces(m, planes)
    for (group, name), pulls in everything.items():
        piece, bolt = m.source.pieces[name], pulls[0][0]
        steel, t = grade_of(piece.grade), piece.thickness
        points = np.array([piece.local(b.point)[:2] for b, _ in pulls])
        grid = grid_of(points)
        total = np.sum([F for _, F in pulls], axis=0)
        size = float(np.linalg.norm(total))
        if grid is None or size < SMALL * len(pulls) * bolt.Fnv * bolt.area:
            continue
        others = np.array([piece.local(b.point)[:2] for b in m.source.bolts
                           if name in b.pieces and b.group != group]).reshape(-1, 2)
        dh = bolt.hole + HOLE_ALLOWANCE
        blocks: list[tuple[CheckResult, float]] = []
        for k in (0, 1):
            part = float(total @ grid.axes[k])
            demand = abs(part)
            if demand < 0.01 * size:
                continue
            s = _seen(grid, k, math.copysign(1.0, part), others)
            block = _block(edges, piece, s, bolt.hole)
            if block is None:
                continue
            gv, nv, nt, ubs = block
            blocks.append((block_shear(gv, nv, nt, steel.Fy, steel.Fu, demand, method, ubs,
                                       combo), demand))
            back = [edges.run(piece, s.at(s.near, c), -s.way) for c in s.lines]
            sides = [edges.run(piece, s.at(s.near, s.lines[i]), w * s.across)
                     for i, w in ((0, -1.0), (-1, 1.0))]
            held = [not free or s.beyond(w * s.across)
                    for (_, free), w in zip(sides, (-1.0, 1.0), strict=True)]
            if not all(free for _, free in back) or s.beyond(-s.way):
                bent = _flange(m, piece, s, dh, loads, method, combo)
                pulled = _through_web(m, piece, s, loads, method, combo)
                if bent is not None:
                    out.append(_named(bent, "flange_rupture", group, name))
                elif pulled is not None:
                    out.append(_named(pulled, "member_rupture", group, name))
                elif s.rows > 1:  # the group pulls the piece from what holds it
                    whole = s.width + sides[0][0] + sides[1][0]
                    spread = s.width + 2 * math.tan(math.radians(30)) * s.length
                    gross = t * min(whole, spread)
                    net = min(max(gross - len(s.lines) * dh * t, 0.0), 0.85 * gross)
                    out.append(_named(tension_rupture(net, steel.Fu, demand, method, combo),
                                      "net_tension", group, name))
            elif held[0] != held[1]:  # the group slides along what holds the piece at a side
                i = 0 if held[0] else -1
                start = s.at(s.near, s.lines[i])
                chord = (edges.run(piece, start, s.way)[0] + edges.run(piece, start, -s.way)[0])
                out.append(_named(shear_rupture(t * max(chord - s.rows * dh, 0.0), steel.Fu,
                                                demand, method, combo),
                                  "net_shear", group, name))
        if blocks:
            both = math.hypot(*(d for _, d in blocks))
            out.append(_named(_together(blocks, both), "block_shear", group, name))
    return out


# ------------------------------------------------------------------------- welds
def weld_windows(w: WeldLine) -> list[tuple[Vector, float, float]]:
    """(force per length, angle with the weld [°], deformation over that of fracture) averaged
    over every tenth of a weld: one node alone is noisy where the meshes do not match."""
    total, ends = float(w.lengths.sum()), np.cumsum(w.lengths)
    out = []
    for i in range(len(w.lengths)):
        j = int(np.searchsorted(ends, ends[i] - w.lengths[i] + total / 10 - 1e-6))
        if j >= len(ends):
            break
        L = w.lengths[i:j + 1]
        q = w.forces[i:j + 1].sum(axis=0) / L.sum()
        size = float(np.linalg.norm(q))
        cosine = min(abs(float(q @ w.along)) / size, 1.0) if size > 0 else 1.0
        out.append((q, math.degrees(math.acos(cosine)),
                    float(w.stretch[i:j + 1] @ L / L.sum())))
    return out


def whole_welds(m: FreeMesh, welds: Iterable[WeldLine]) -> list[WeldLine]:
    """The welds, with those that go around a round tube joined in one stretch for each wall of
    its polygon: the short lines where a wall crosses two of the other tube say little alone."""
    out, rings = [], {}
    for w in welds:
        p = m.source.pieces[w.piece]
        if is_facet(p) and abs(float(p.axes[0] @ w.along)) < RING:
            rings.setdefault((w.group, w.piece), []).append(w)
        else:
            out.append(w)
    for lines in rings.values():
        lengths = np.array([w.lengths.sum() for w in lines])
        along = sum(L * w.along * np.sign(w.along @ lines[0].along)
                    for L, w in zip(lengths, lines, strict=True))
        out.append(replace(
            lines[0], along=along / np.linalg.norm(along), station=np.array([0.0]),
            lengths=np.array([lengths.sum()]),
            forces=sum(w.forces.sum(axis=0) for w in lines)[None],
            stretch=np.array([sum(float(w.stretch @ w.lengths) for w in lines) / lengths.sum()])))
    return out


def _groove_check(w: WeldLine, q: float, method: Method, combo: str) -> CheckResult:
    """A groove weld of partial penetration (Table J2.5), with the strength of its throat in
    shear for a force of any direction: that in tension is higher."""
    c, clause = Calc(method, combo), "AISC 360-22 Tabla J2.5"
    throat = w.size / math.sqrt(2)
    Rn = c.step("R_n/L", r"0.60 F_{EXX} E", 0.60 * w.FEXX * throat, Kind.FORCE_PER_LENGTH, clause,
                F_EXX=(w.FEXX, Kind.STRESS), E=(throat, Kind.LENGTH))
    return c.result("", clause, q, c.available(Rn, GROOVE, Kind.FORCE_PER_LENGTH, clause),
                    Kind.FORCE_PER_LENGTH)


def _weld_checks(m: FreeMesh, res: FreeResult, method: Method, combo: str) -> list[CheckResult]:
    force: dict[str, list[CheckResult]] = {}
    stretch: dict[str, float] = {}
    for w in whole_welds(m, res.welds):
        for q, angle, moved in weld_windows(w):
            pull = float(np.linalg.norm(q))
            force.setdefault(w.group, []).append(
                _groove_check(w, pull, method, combo) if w.groove else
                fillet_weld_per_length(w.size, w.FEXX, pull, method, angle, combo))
            stretch[w.group] = max(stretch.get(w.group, 0.0), moved)
    out = []
    for group, checks in force.items():
        out.append(_named(_worst(checks), "weld", group))
        c = Calc(method, combo)
        clause = "AISC Manual Parte 8; FEM"
        value = c.step(r"\Delta/\Delta_u", "FEM", stretch[group], Kind.DIMENSIONLESS, clause)
        out.append(_named(c.result("", clause, value, 1.0, Kind.DIMENSIONLESS), "weld_stretch",
                          group))
    return out


# ------------------------------------------------------------------------- buckling
def _buckling(factor: float, piece: str, method: Method, combo: str) -> CheckResult:
    """The loads against the critical elastic one. It is an upper bound: what decides a plate that
    may buckle is the solution with its initial bow."""
    c = Calc(method, combo)
    c.step(r"\alpha_{cr}", "FEM", factor, Kind.DIMENSIONLESS, BUCKLING_CLAUSE)
    nominal = c.step("R_n", r"0.877\,\alpha_{cr}", 0.877 * factor, Kind.DIMENSIONLESS,
                     BUCKLING_CLAUSE)
    limit = c.available(nominal, COMPRESSION, Kind.DIMENSIONLESS, BUCKLING_CLAUSE)
    return _named(c.result("", BUCKLING_CLAUSE, 1.0, limit, Kind.DIMENSIONLESS), "buckling", piece)


# ------------------------------------------------------------------------- all together
def fem_checks(m: FreeMesh, res: FreeResult, method: Method, combo: str,
               strain_limit: float = 0.05, forces: Iterable[Forces] = (),
               quake: Quake | None = None, prequalified: bool = False) -> list[CheckResult]:
    """The checks of a solved combination. ``forces``: those of the members, for the stress of a
    tube along its axis. ``quake``: the earthquake in it. ``prequalified``: the strength of the
    bolts with φ_n = 0.90 (AISC 358-22 §2.4.1)."""
    from openfemconex.free_joint_anchors import concrete_checks
    from openfemconex.free_joint_walls import prying_checks, wall_checks

    out, forces = [], list(forces)
    if not res.converged:
        done = delivered(m, res)
        check = unconverged(f"{PREFIX}.fem_{'delivered' if done else 'converged'}", res.fraction,
                            combo, method)
        out.append(check.model_copy(update={"applicable": False}) if done else check)
    for name, strain in res.strain.items():
        if is_expected(m.source.pieces[name].grade):
            continue  # it yields by design (AISC 341-22)
        c = Calc(method, combo)
        c.step(r"\varepsilon_p", "FEM", strain, Kind.DIMENSIONLESS, STRAIN_CLAUSE)
        out.append(_named(c.result("", STRAIN_CLAUSE, strain, strain_limit, Kind.DIMENSIONLESS),
                          "strain", name))
    for name, (dent, width) in _dents(m, res).items():
        c = Calc(method, combo)
        value = c.step(r"\delta", "FEM", dent, Kind.LENGTH, DENT_CLAUSE)
        limit = c.step(r"\delta_{max}", r"0.03\,b", DENT * width, Kind.LENGTH, DENT_CLAUSE)
        out.append(_named(c.result("", DENT_CLAUSE, value, limit, Kind.LENGTH), "dent", name))
    if res.buckling is not None and math.isfinite(res.buckling.factor):
        out.append(_buckling(res.buckling.factor, res.buckling.piece, method, combo))
    edges = Edges(m.source)
    bolts = _bolt_checks(m, res, edges, method, combo)
    if prequalified:
        bolts = [_by_358(r) for r in bolts]
    return (out + bolts + _weld_checks(m, res, method, combo)
            + group_checks(m, res.planes, edges, method, combo, forces)
            + prying_checks(m, res.planes, method, combo)
            + wall_checks(m, res, forces, method, combo)
            + concrete_checks(m, res, method, combo, forces, quake))


DELIVERED = 0.98
"""Part of the load of a member that yields by design from which it has given all it can."""


def delivered(m: FreeMesh, res: FreeResult) -> bool:
    """Whether the model stopped because a member that yields by design (AISC 341-22) reached its
    peak: practically at the whole load, with the largest plastic strain of the joint in it. The
    joint has then taken all that the member can bring. Its walls buckle there, and no solution
    with imposed forces goes past it."""
    if res.fraction < DELIVERED or not res.strain:
        return False
    return is_expected(m.source.pieces[max(res.strain, key=lambda n: res.strain[n])].grade)


PHI_N = 0.90
"""AISC 358-22 §2.4.1: resistance factor of what breaks without yielding."""


def _by_358(r: CheckResult) -> CheckResult:
    """The strength of a bolt with the factor of a prequalified connection. The interaction keeps
    that of AISC 360: AISC 358 gives the shear to the bolts of the flange in compression."""
    if r.id.split(".")[1] not in ("bolt_shear", "bolt_tension", "bearing", "tearout"):
        return r
    c = Calc(Method.LRFD, r.combo)
    clause = "AISC 358-22 §2.4.1"
    limit = c.step(r"\phi_n R_n", r"0.90/0.75\ \phi R_n", r.capacity * PHI_N / 0.75, r.kind, clause)
    more = c.result("", clause, r.demand, limit, r.kind)
    return r.model_copy(update={"capacity": limit, "steps": (*r.steps, *more.steps),
                                "clause": f"{r.clause}; {clause}"})


def _dents(m: FreeMesh, res: FreeResult) -> dict[str, tuple[float, float]]:
    """(dent, width) of the walls of the tubes: of a round one only its worst wall, against its
    diameter."""
    out: dict[str, tuple[float, float]] = {}
    round_ones: dict[str, str] = {}
    for name, dent in res.dents.items():
        p = m.source.pieces[name]
        if is_facet(p):
            if dent > res.dents.get(round_ones.get(p.body, ""), -1.0):
                round_ones[p.body] = name
            continue
        y = [v for _, v in p.outline]
        out[name] = dent, max(y) - min(y)
    for body, name in round_ones.items():
        part = name.rpartition(".face_")[2].partition("_")[2]
        walls = [p for p in m.source.pieces.values() if p.body == body
                 and p.name.rpartition(".face_")[2].partition("_")[2] == part]
        around = sum(np.ptp([v for _, v in p.outline]) for p in walls)
        out[name] = res.dents[name], float(around) / math.pi + walls[0].thickness
    return out


def _by_group(source: Resolved) -> dict[str, list[BoltLine]]:
    out: dict[str, list[BoltLine]] = {}
    for b in source.bolts:
        out.setdefault(b.group, []).append(b)
    return out


def least_throat(t: float) -> float:
    """Smallest effective throat of a groove weld of partial penetration, for the thinner part
    [mm] (AISC 360-22 Table J2.3)."""
    return next((e for top, e in ((6, 3), (13, 5), (19, 6), (38, 8), (57, 10), (150, 13))
                 if t <= top), 16)


def layout(source: Resolved, label: Callable[[str], str] = str) -> list[CheckResult]:
    """Spacing (§J3.4) and edge distances (§J3.5) of the bolts, size and length of the fillets
    (§J2.2b). ``label``: name of a piece for the user."""
    edges, out = Edges(source), []
    for group, bolts in _by_group(source).items():
        d, spacing = bolts[0].diameter, []
        for name in bolts[0].pieces:
            piece = source.pieces[name]
            own = [piece.local(b.point)[:2] for b in bolts]
            others = [piece.local(b.point)[:2] for b in source.bolts
                      if name in b.pieces and b.group != group]
            pairs = [(p, q) for i, p in enumerate(own) for q in own[i + 1:] + others]
            if pairs:
                close = min(pairs, key=lambda pq: float(np.linalg.norm(pq[0] - pq[1])))
                spacing += detailing.bolt_layout([tuple(p) for p in close], d, ())
            distance = min(edges.nearest(piece, p) for p in own)
            if math.isfinite(distance):
                r = detailing.bolt_layout((), d, [("", label(name), distance)])[0]
                out.append(_named(r, "bolt_edge", group, name))
        if spacing:
            out.append(_named(_worst(spacing), "bolt_spacing", group))
    welds: dict[tuple[str, str], list[CheckResult]] = {}
    for e in source.edges:
        if e.size <= 0:
            continue
        a, b = source.pieces[e.piece], source.pieces[e.to]
        if e.groove:
            c, clause = Calc(Method.LRFD, detailing.DETAIL_COMBO), "AISC 360-22 Tabla J2.3"
            welds.setdefault((e.group, "weld_throat"), []).append(c.result(
                "", clause, least_throat(min(a.thickness, b.thickness)),
                e.size * len(e.faces) / math.sqrt(2), Kind.LENGTH))
            continue
        for r in fillet_size_checks(e.size, float(np.linalg.norm(e.end - e.start)),
                                    min(a.thickness, b.thickness),
                                    a.thickness if e.lap else None):
            key = "weld_" + r.id.rsplit(".", 1)[-1]
            r = r.model_copy(update={"combo": detailing.DETAIL_COMBO})
            welds.setdefault((e.group, key), []).append(r)
    from openfemconex.free_joint_anchors import concrete_layout

    out += [_named(_worst(rs), key, group) for (group, key), rs in welds.items()]
    return out + concrete_layout(source, label)


def unformulated(source: Resolved, label: Callable[[str], str] = str) -> list[str]:
    """Limit states of this joint that no formula covers: they depend on the model alone."""
    from openfemconex.free_joint_anchors import notes as concrete_notes
    from openfemconex.free_joint_walls import notes
    from openfemconex.i18n import tr

    out = []
    for group, bolts in _by_group(source).items():
        piece = source.pieces[bolts[0].pieces[0]]
        if grid_of(np.array([piece.local(b.point)[:2] for b in bolts])) is None:
            out.append(tr("{group}: los pernos no llenan una retícula; el bloque de cortante y la "
                          "sección neta de {pieces} dependen solo del modelo.", group=group,
                          pieces=", ".join(label(n) for n in bolts[0].pieces)))
        if bolts[0].blind:
            out.append(tr("{group}: la separación, la distancia al borde, el agujero y el apriete "
                          "de los pernos ciegos son los de su fabricante; revíselos en su ficha.",
                          group=group))
            if bolts[0].tension <= 0:
                out.append(tr("{group}: los datos no dan la resistencia a tracción de los pernos "
                              "ciegos, así que su tracción no se verifica.", group=group))
        elif bolts[0].hole > standard_hole(bolts[0].diameter) + 0.5:
            out.append(tr("{group}: con agujeros mayores que los estándar la unión debe ser de "
                          "deslizamiento crítico (AISC 360-22 §J3.3 y §J3.9), que el programa no "
                          "verifica en los nudos libres.", group=group))
    return out + notes(source, label) + concrete_notes(source)
