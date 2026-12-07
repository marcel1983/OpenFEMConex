# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Braces that reach the column base through a gusset plate (analytic checks).

Up to four diagonal braces, one on each face of the column (``+x`` and ``-x`` in
the plane of the column web, ``+y`` and ``-y`` in the plane of the flanges),
arrive at the base through a vertical gusset plate. The gusset is welded to the
base plate and, on the ``±x`` faces of an I-shaped column, also to the outer face
of the column flange. The help topic "Arriostres en la placa base" explains the
load path with figures.

Gusset coordinates. Each gusset is drawn in its own plane: ``u`` runs along the
base plate away from the column, from the column-side edge of the gusset, and
``w`` runs up from the top of the base plate. The work point (WP) lies on the
column axis at ``eb`` below the top of the plate (``eb = 0``: WP on the top of the
plate), so it sits at ``(-ec, -eb)``, with ``ec`` the distance from the column axis
to the column-side edge of the gusset. The brace axis leaves the WP with the angle
``θ`` measured from the vertical, as in AISC Manual Part 13.

Forces. The brace axial force ``P`` (tension positive) is shared between the two
gusset edges with the Uniform Force Method (AISC Manual 16th ed., Part 13): ideal
centroids that minimise the eccentricities of the actual ones when the gusset is
welded on both edges (Eq. 13-26 to 13-29) and the couples that the actual
geometry leaves on each edge (Eq. 13-22 and 13-24). A gusset welded only to the
base plate takes the whole force on that edge, with the moment of the brace force
about the weld centroid (Special Case 3, Eq. 13-14, extended with ``ec``). The base
plate receives the brace force at the WP, added to the column forces of the same
load case.

Checks, AISC 360-22 and Manual 16th ed.:

* brace end: tension yielding (D2), rupture of the net section with the shear lag
  factor of Table D3.1 (slotted HSS, Case 5; angles, Cases 2 and 8), the
  brace-to-gusset welds (J2) or bolts (J3.7, J3.11) and block shear of the angles
  (J4.3);
* gusset: Whitmore section in tension and compression (Part 9; J4.1, J4.4 with
  the average of Thornton's three lengths), block shear (J4.3), shear yielding and
  rupture along the welds of the brace (J4.2), the interfaces with the plate and
  the column under N, V and M (Manual Eq. 9-1);
* welds of the gusset to the plate and to the column, designed for the larger of
  the peak stress and 1.25 times the average stress (Manual Part 13);
* column web: local yielding and crippling under the normal force of the
  gusset-to-column interface (J10.2, J10.3; at the column end);
* detailing: fillet sizes (J2.2b), bolt spacing and edge distances (J3.3, J3.4),
  the joint inside the gusset, and the brace clear of the plate and the column.

Units: N, mm, MPa.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from openconex.core.checks import CheckResult
from openconex.core.loads import Forces, LoadCombination, Method
from openconex.core.materials import ELECTRODES, STEELS, SteelGrade
from openconex.core.model import BoltSpec, IShape
from openconex.core.shapes import aisc_shapes
from openconex.kernel import bolts as kb
from openconex.kernel import elements as ke
from openconex.kernel import local as kl
from openconex.kernel import welds as kw
from openconex.kernel.design import (
    BOLT,
    SHEAR_YIELD,
    TENSION_RUPTURE,
    TENSION_YIELD,
    WELD,
    Calc,
    Resistance,
)
from openconex.units import Kind, to_internal

from openfemconex.model import GussetPlate

__all__ = [
    "ADVICE", "FACES", "Brace", "BraceBolts", "BraceKind", "BraceSection", "Gusset",
    "GussetForces", "Reinforcement", "ReinforcementLayout", "anchor_clearance", "brace_advice",
    "brace_axial", "brace_forces", "braces_of_model", "check_brace", "check_braces",
    "gusset_plate", "gusset_plate_of", "gusset_polygon", "interface_forces", "net_area",
    "plate_edges", "reinforcement_layout", "section_of", "welded_edges", "whitmore",
]

SPEC = "AISC 360-22"
MANUAL = "AISC Manual 16th ed."
FACES = ("+x", "-x", "+y", "-y")
TAN30 = math.tan(math.radians(30))
SIXTEENTH = to_internal(1 / 16, "in", Kind.LENGTH)
INTERFACE_YIELD = Resistance(0.90, 1.67)
CLEARANCE = 10.0
"""Clear gap between the brace and the base plate or the column adopted by the program [mm]."""


class BraceKind(StrEnum):
    HSS = "hss"
    """Rectangular or round HSS (or pipe) slotted over the gusset and welded."""
    ANGLE = "angle"
    """Single angle bolted to one side of the gusset by its long leg."""
    DOUBLE_ANGLE = "double_angle"
    """Two angles back to back, the gusset between them, bolted."""


@dataclass(frozen=True)
class BraceSection:
    """Cross section of the brace from the AISC catalog (single angle for 2L)."""

    label: str
    kind: BraceKind
    area: float
    """Gross area of the whole brace (both angles of a 2L)."""
    t: float
    """Wall (HSS, design thickness) or leg thickness."""
    height: float = 0.0
    """HSS: dimension in the plane of the gusset (H, or D for round)."""
    width: float = 0.0
    """HSS: dimension perpendicular to the gusset (B, or D for round); angle: the
    outstanding (short) leg."""
    round: bool = False
    leg: float = 0.0
    """Angle: connected (long) leg."""
    xbar: float = 0.0
    """Angle: distance from the back of the connected leg to the centroid."""
    r: float = 0.0
    """Least radius of gyration: HSS, min(r_x, r_y); one angle, r_z."""
    i_long: float = 0.0
    """Angle: moment of inertia of one angle about the centroidal axis parallel to the
    connected (long) leg."""
    i_short: float = 0.0
    """Angle: the same about the axis parallel to the outstanding (short) leg."""

    def radius(self, gap: float = 0.0) -> float:
        """Least radius of gyration of the brace; a 2L with its angles ``gap`` apart
        (the gusset thickness), as one section (AISC 360-22 E6 not applied)."""
        if self.kind is not BraceKind.DOUBLE_ANGLE:
            return self.r
        a1 = self.area / 2
        normal = 2 * (self.i_long + a1 * (self.xbar + gap / 2) ** 2)
        return math.sqrt(min(normal, 2 * self.i_short) / self.area)


def section_of(label: str, kind: BraceKind | str) -> BraceSection:
    """Brace section from the AISC catalog; a 2L is given by the label of one angle."""
    kind = BraceKind(kind)
    s = aisc_shapes().get(label)
    p = s.properties
    if kind is BraceKind.HSS:
        if s.type not in ("HSS", "PIPE"):
            raise ValueError(f"{label} no es un perfil HSS o tubo")
        t = p["tdes"]
        r = min(p["rx"], p["ry"])
        if p.get("OD"):
            return BraceSection(s.label, kind, p["A"], t, p["OD"], p["OD"], round=True, r=r)
        return BraceSection(s.label, kind, p["A"], t, p["Ht"], p["B"], r=r)
    if s.type != "L":
        raise ValueError(f"{label} no es un ángulo")
    long_leg = max(p["d"], p["b"])
    # x is measured from the back of the leg d; for the long leg b > d use y
    xbar = p["x"] if p["d"] >= p["b"] else p["y"]
    # Iy is about the axis parallel to the leg d, Ix about the one parallel to b
    i_long, i_short = (p["Iy"], p["Ix"]) if p["d"] >= p["b"] else (p["Ix"], p["Iy"])
    n = 2 if kind is BraceKind.DOUBLE_ANGLE else 1
    return BraceSection(s.label, kind, n * p["A"], p["t"], width=min(p["d"], p["b"]),
                        leg=long_leg, xbar=xbar, r=p["rz"], i_long=i_long, i_short=i_short)


@dataclass(frozen=True)
class BraceBolts:
    """Bolts of an angle brace: ``rows`` bolts along each of ``lines`` gage lines."""

    bolt: BoltSpec
    rows: int
    lines: int = 1
    pitch: float = 75.0
    gage: float = 0.0
    """Between the two gage lines (``lines = 2``)."""
    gage_heel: float = 0.0
    """From the heel of the angle to the first gage line; 0 = half the leg."""
    end: float = 40.0
    """From the bolt nearest the work point to the end of the angle."""


@dataclass(frozen=True)
class Gusset:
    """Gusset plate in its own plane (see the module docstring for ``u`` and ``w``).

    The outline is the convex hull of the corner (0, 0), the ends of the two welded
    edges, (``length``, 0) and (0, ``height``), and the tongue that carries the brace
    joint: it reaches ``edge`` beyond the far end of the joint and ``side`` beyond the
    joint on each side. The hull is cut at the top of the plate and at the column.
    """

    thickness: float
    length: float
    """Minimum length along the base plate."""
    height: float
    """Minimum height along the column."""
    grade: str = "ASTM A572 Gr. 50"
    edge: float = 25.0
    """Beyond the far end of the joint, along the brace (bolts: edge distance)."""
    side: float = 25.0
    """Beyond the joint on each side, across the brace."""
    clip: float = 20.0
    """Corner clip: the welds start at this distance from the corner."""
    to_column: bool = True
    """Welded to the column flange (``±x`` faces of an I-shaped column only)."""
    gap: float = 0.0
    """Gusset not welded to the column: gap between the column and the gusset."""
    weld_plate: float = 8.0
    weld_column: float = 8.0
    k: float = 0.65
    """Effective length factor of the Whitmore strip in compression."""


@dataclass(frozen=True)
class Reinforcement:
    """Plates welded on the brace across its reduced section (AISC 341-22 F2.5b(c)).

    Rectangular HSS: one plate on each wall parallel to the gusset (the walls that are
    not slotted). Angles: one plate on the outer face of the outstanding leg of each
    angle. Each plate is centred on its wall or leg, crosses the reduced section (the
    end of the slot, or the bolt farthest from the work point) and is welded to the
    brace with a fillet along each long edge: ``before`` on the gusset side of the
    reduced section and ``beyond`` past it.
    """

    thickness: float
    width: float
    before: float
    """Length of the plate (and of its welds) on the gusset side of the reduced section."""
    beyond: float
    """Length of the plate (and of its welds) past the reduced section."""
    grade: str = "ASTM A572 Gr. 50"
    weld: float = 8.0

    @property
    def length(self) -> float:
        return self.before + self.beyond


@dataclass(frozen=True)
class Brace:
    face: str
    angle: float
    """Brace axis from the horizontal [deg]."""
    section: BraceSection
    gusset: Gusset
    tip: float
    """From the work point to the end of the brace, along its axis."""
    grade: str = "ASTM A500 Gr. C (rectangular)"
    weld: float = 8.0
    """HSS: fillet size of the four welds to the gusset."""
    weld_length: float = 200.0
    """HSS: length of each weld along the slot."""
    slot_gap: float = 3.0
    """HSS: slot width minus the gusset thickness."""
    bolts: BraceBolts | None = None
    eb: float = 0.0
    """Work point below the top of the base plate."""
    electrode: str = "E70XX"
    forces: Mapping[str, float] = field(default_factory=dict)
    """Axial force of each load case, tension positive [N]."""
    name: str = ""
    length: float = 0.0
    """Brace length between work points, for its expected compressive strength and
    slenderness in seismic design (0 = not given)."""
    k: float = 1.0
    """Effective length factor of the brace."""
    reinforcement: Reinforcement | None = None
    """Plates on the net section of the brace (AISC 341-22 F2.5b(c))."""

    @property
    def theta(self) -> float:
        """Angle between the brace axis and the vertical [rad] (Manual Part 13)."""
        return math.radians(90.0 - self.angle)

    @property
    def label(self) -> str:
        return self.name or self.face


# --------------------------------------------------------------------------- geometry
def _hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _clip(poly, axis: int):
    """Keep the part of a convex polygon with coordinate ``axis`` ≥ 0."""
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ina, inb = a[axis] >= -1e-9, b[axis] >= -1e-9
        if ina:
            out.append(a)
        if ina != inb:
            t = a[axis] / (a[axis] - b[axis])
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
    return out


def gusset_polygon(brace: Brace, ec: float) -> list[tuple[float, float]]:
    """Outline of the gusset, counter-clockwise, in (u, w)."""
    g = brace.gusset
    f = frame_of(brace, ec)
    j = joint_of(brace)
    half = j.half_width + g.side
    far = j.s_start + g.edge
    pts = [(0.0, 0.0), (g.length, 0.0), (0.0, g.height),
           f.at(far, half), f.at(far, -half), f.at(j.s_end, half), f.at(j.s_end, -half)]
    poly = _clip(_clip(_hull(pts), 0), 1)
    return [(round(u, 9) + 0.0, round(w, 9) + 0.0) for u, w in poly]


def gusset_plate(brace: Brace, column, steel=None) -> GussetPlate:
    """Geometry of the gusset and of the end of the brace, for the 3D view and the FEM
    model (``steel``: :class:`openfemconex.model.Steel` of the gusset)."""
    ec, _, welded = column_edge(column, brace.face, brace.gusset)
    return gusset_plate_of(brace, ec, steel, welded)


def gusset_plate_of(brace: Brace, ec: float, steel=None, welded: bool = True) -> GussetPlate:
    f = frame_of(brace, ec)
    sec = brace.section
    j = joint_of(brace)
    kind = ("pipe" if sec.round else "hss") if sec.kind is BraceKind.HSS else sec.kind.value
    depth = sec.height if sec.kind is BraceKind.HSS else sec.leg
    return GussetPlate(
        face=brace.face, outline=tuple(gusset_polygon(brace, ec)),
        thickness=brace.gusset.thickness, ec=ec, wp=f.wp, direction=f.e, start=brace.tip,
        length=(j.s_start - brace.tip) + 2.5 * max(depth, 100.0), kind=kind, depth=depth,
        width=sec.width, wall=sec.t, steel=steel, joint=(j.s_end, j.s_start, j.half_width),
        clip=brace.gusset.clip, welded_column=welded, weld_plate=brace.gusset.weld_plate,
        weld_column=brace.gusset.weld_column, electrode=brace.electrode,
        reinforcement=_drawn_reinforcement(brace))


def _drawn_reinforcement(brace: Brace) -> tuple[float, float, float, float] | None:
    """(s from, s to, width, thickness) of the reinforcing plates, for the 3D view."""
    lay = reinforcement_layout(brace)
    if lay is None:
        return None
    r = brace.reinforcement
    return (lay.s_reduced - r.before, lay.s_reduced + r.beyond, r.width, r.thickness)


def welded_edges(poly) -> tuple[float, float]:
    """Lengths of the gusset edges on the plate (w = 0) and on the column side (u = 0)."""
    plate = max((u for u, w in poly if abs(w) < 1e-6), default=0.0)
    column = max((w for u, w in poly if abs(u) < 1e-6), default=0.0)
    return plate, column


def _inside(poly, p, tol: float = 1e-6) -> bool:
    x, y = p
    inside = False
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        # on the edge counts as inside
        cross = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)
        if abs(cross) <= tol * max(1.0, math.dist((x1, y1), (x2, y2))) and \
                min(x1, x2) - tol <= x <= max(x1, x2) + tol and \
                min(y1, y2) - tol <= y <= max(y1, y2) + tol:
            return True
        if (y1 > y) != (y2 > y):
            if x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
    return inside


def _exit(poly, p, d) -> float:
    """Distance from ``p`` (inside) along the unit vector ``d`` to the outline."""
    best = math.inf
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        ex, ey = x2 - x1, y2 - y1
        den = d[0] * ey - d[1] * ex
        if abs(den) < 1e-12:
            continue
        qx, qy = x1 - p[0], y1 - p[1]
        t = (qx * ey - qy * ex) / den
        s = (qx * d[1] - qy * d[0]) / den
        if t >= -1e-9 and -1e-9 <= s <= 1 + 1e-9:
            best = min(best, max(t, 0.0))
    return 0.0 if best is math.inf else best


@dataclass(frozen=True)
class Frame:
    """Work point and directions of one brace in its gusset plane."""

    wp: tuple[float, float]
    e: tuple[float, float]
    """Unit vector along the brace, away from the work point."""
    n: tuple[float, float]
    """Unit vector across the brace, in the gusset plane."""

    def at(self, s: float, t: float = 0.0) -> tuple[float, float]:
        return (self.wp[0] + s * self.e[0] + t * self.n[0],
                self.wp[1] + s * self.e[1] + t * self.n[1])


def column_edge(column, face: str, g: Gusset) -> tuple[float, float, bool]:
    """(ec, column face from the gusset origin, welded to the column).

    ``ec`` is the distance from the column axis to the column-side edge of the gusset.
    """
    along_x = face in ("+x", "-x")
    if isinstance(column, IShape):
        if along_x:
            half = column.d / 2
            if g.to_column:
                return half, 0.0, True
            return half + g.gap, -g.gap, False
        # beside the web, between the flanges: the flange tips reach bf/2
        ec = column.tw / 2 + g.gap
        return ec, column.bf / 2 - ec, False
    # HSS column: outside dimension in the plane of the gusset
    if getattr(column, "kind", None) is not None and str(column.kind) == "round":
        half = column.d / 2
    else:
        half = (column.d if along_x else (column.width or column.d)) / 2
    return half + g.gap, -g.gap, False


def frame_of(brace: Brace, ec: float) -> Frame:
    th = brace.theta
    return Frame((-ec, -brace.eb), (math.sin(th), math.cos(th)), (math.cos(th), -math.sin(th)))


@dataclass(frozen=True)
class Joint:
    """Where the brace joint sits along the axis: force enters at ``s_start`` and
    is fully in the gusset at ``s_end`` (the Whitmore section)."""

    s_start: float
    s_end: float
    width0: float
    """Width of the joint at its start (across the brace)."""
    half_width: float
    """Half width of the region of the gusset covered by the joint."""


def joint_of(brace: Brace) -> Joint:
    sec = brace.section
    if sec.kind is BraceKind.HSS:
        return Joint(brace.tip + brace.weld_length, brace.tip, sec.height, sec.height / 2)
    b = brace.bolts
    assert b is not None
    s1 = brace.tip + b.end
    spread = (b.lines - 1) * b.gage
    return Joint(s1 + (b.rows - 1) * b.pitch, s1, spread, spread / 2)


def whitmore(brace: Brace, ec: float) -> tuple[float, float, float, float]:
    """(full width, width inside the gusset, offset of its centre, Thornton length).

    The full width spreads 30° to each side from the start of the joint. The part
    inside the gusset is kept (it cannot spread past a free edge). Thornton's
    length is the average of the distances from the centre and the two ends of the
    section, back towards the work point, to the edge of the gusset.
    """
    f = frame_of(brace, ec)
    poly = gusset_polygon(brace, ec)
    j = joint_of(brace)
    lw = j.width0 + 2 * (j.s_start - j.s_end) * TAN30
    c = f.at(j.s_end)
    if not _inside(poly, c):
        # the brace reaches the plate or the column: flagged by the detail checks
        return lw, 0.0, 0.0, 0.0
    up = min(_exit(poly, c, f.n), lw / 2)
    down = min(_exit(poly, c, (-f.n[0], -f.n[1])), lw / 2)
    back = (-f.e[0], -f.e[1])
    lengths = [_exit(poly, f.at(j.s_end, t), back) for t in (0.0, up, -down)]
    return lw, up + down, (up - down) / 2, sum(lengths) / 3


# --------------------------------------------------------------------------- forces
@dataclass(frozen=True)
class GussetForces:
    """Interface forces for a unit brace force (multiply by P), Manual Part 13.

    ``Hb``/``Vb``/``Mb``: shear, normal (tension positive) and moment on the
    gusset-to-plate edge; ``Vc``/``Hc``/``Mc`` on the gusset-to-column edge.
    """

    Hb: float
    Vb: float
    Mb: float
    Vc: float
    Hc: float
    Mc: float
    alpha: float
    beta: float
    alpha_bar: float
    beta_bar: float
    ec: float
    eb: float
    welded_column: bool

    def scaled(self, P: float) -> dict[str, float]:
        return {k: P * getattr(self, k) for k in ("Hb", "Vb", "Mb", "Vc", "Hc", "Mc")}


def interface_forces(brace: Brace, column) -> GussetForces:
    g = brace.gusset
    ec, _, welded = column_edge(column, brace.face, g)
    eb = brace.eb
    th = brace.theta
    tan = math.tan(th)
    lp, lc = welded_edges(gusset_polygon(brace, ec))
    a_bar = (g.clip + lp) / 2
    b_bar = (g.clip + lc) / 2
    if not welded:
        # Special Case 3 extended with ec: the whole force on the plate edge
        m = eb * math.sin(th) - (ec + a_bar) * math.cos(th)
        return GussetForces(math.sin(th), math.cos(th), m, 0.0, 0.0, 0.0, eb * tan - ec, 0.0,
                            a_bar, 0.0, ec, eb, False)
    K = eb * tan - ec
    ratio = a_bar / b_bar
    D = tan**2 + ratio**2
    Kp = a_bar * (tan + ratio)
    alpha = (Kp * tan + K * ratio**2) / D
    beta = (Kp - K * tan) / D
    r = math.hypot(alpha + ec, beta + eb)
    Vc, Hc, Vb, Hb = beta / r, ec / r, eb / r, alpha / r
    Mb = Vb * (alpha - a_bar)
    Mc = Hc * (beta - b_bar)
    return GussetForces(Hb, Vb, Mb, Vc, Hc, Mc, alpha, beta, a_bar, b_bar, ec, eb, True)


def _direction(face: str, theta: float) -> tuple[float, float, float]:
    h, v = math.sin(theta), math.cos(theta)
    return {"+x": (h, 0.0, v), "-x": (-h, 0.0, v), "+y": (0.0, h, v), "-y": (0.0, -h, v)}[face]


def brace_forces(brace: Brace, P: float, plate_thickness: float) -> Forces:
    """Forces on the base plate (at the plate-concrete interface, column axes) of a
    brace force ``P`` (tension positive) acting at the work point."""
    fx, fy, fz = (P * c for c in _direction(brace.face, brace.theta))
    z = plate_thickness - brace.eb
    # P compression positive; M = r × F about the centre of the interface
    return Forces(P=-fz, V2=fx, V3=fy, M3=z * fx, M2=-z * fy)


def brace_axial(brace: Brace, combo: LoadCombination, seismic=None) -> float:
    """Axial force of the brace in ``combo`` (tension positive); with ``seismic``
    (:class:`openfemconex.brace_seismic.BraceSeismic`) the capacity-design force of
    AISC 341-22 where it applies."""
    if seismic is not None:
        return seismic.axial(brace, combo)
    return sum(f * brace.forces.get(case, 0.0) for case, f in combo.factors.items())


def total_brace_forces(braces, combo: LoadCombination, plate_thickness: float,
                       seismic=None) -> Forces:
    total = Forces()
    for b in braces:
        total = total + brace_forces(b, brace_axial(b, combo, seismic), plate_thickness)
    return total


# --------------------------------------------------------------------------- checks
def _grade(name: str, library: Mapping[str, SteelGrade] | None) -> SteelGrade:
    if library and name in library:
        return library[name]
    if name in STEELS:
        return STEELS[name]
    raise ValueError(f"acero desconocido: {name}")


def _rename(result: CheckResult, check_id: str, clause: str | None = None) -> CheckResult:
    update = {"id": check_id, "text_id": f"check.{check_id}"}
    if clause:
        update["clause"] = clause
    return result.model_copy(update=update)


def _fillet_line(N: float, V: float, M: float, L: float, size: float, FEXX: float,
                 method: Method, combo: str, check_id: str) -> CheckResult:
    """Double fillet along an edge of length ``L`` under N (normal), V (shear) and M
    in the plane of the gusset: the larger of the peak and 1.25 × the average."""
    clause = f"{SPEC} J2.4; {MANUAL} Part 13 (1.25 average)"
    c = Calc(method, combo)
    c.step("L", r"\text{largo de la soldadura}", L, Kind.LENGTH, clause)
    fv = c.step("f_v", "V/L", abs(V) / L, Kind.FORCE_PER_LENGTH, clause, V=(V, Kind.FORCE))
    fa = c.step("f_{n,avg}", "N/L", abs(N) / L, Kind.FORCE_PER_LENGTH, clause, N=(N, Kind.FORCE))
    fp = c.step("f_{n,peak}", r"|N|/L + 6|M|/L^2", abs(N) / L + 6 * abs(M) / L**2,
                Kind.FORCE_PER_LENGTH, clause, M=(M, Kind.MOMENT))
    peak = math.hypot(fp, fv)
    avg = math.hypot(fa, fv)
    r = c.step("r_u", r"\max\left(\sqrt{f_{n,peak}^2 + f_v^2},\ 1.25\sqrt{f_{n,avg}^2 + "
               r"f_v^2}\right)", max(peak, 1.25 * avg), Kind.FORCE_PER_LENGTH, clause)
    fn = fp if peak >= 1.25 * avg else fa
    theta = math.atan2(fn, fv) if fn or fv else 0.0
    kd = c.step("k_{ds}", r"1.0 + 0.50 \sin^{1.5}\theta", 1.0 + 0.5 * math.sin(theta) ** 1.5,
                clause=f"{SPEC} Eq. J2-5")
    rn = c.step("r_n", r"2 \times 0.60 F_{EXX} k_{ds} (0.707 w)",
                2 * 0.6 * FEXX * kd * size / math.sqrt(2), Kind.FORCE_PER_LENGTH, clause,
                w=(size, Kind.THICKNESS))
    cap = c.available(rn, WELD, Kind.FORCE_PER_LENGTH, clause, "r_n")
    return c.result(check_id, clause, r, cap, Kind.FORCE_PER_LENGTH)


def _interface_yield(N: float, V: float, M: float, L: float, t: float, Fy: float,
                     method: Method, combo: str, check_id: str) -> CheckResult:
    """Gusset at a welded edge: Mr/Mc + (Pr/Pc)² + (Vr/Vc)⁴ ≤ 1 (Manual Eq. 9-1)."""
    clause = f"{MANUAL} Eq. 9-1; {SPEC} J4.1, J4.2, J4.5"
    c = Calc(method, combo)
    pc = c.available(c.step("P_n", "F_y t L", Fy * t * L, Kind.FORCE, clause,
                            t=(t, Kind.THICKNESS), L=(L, Kind.LENGTH)),
                     INTERFACE_YIELD, Kind.FORCE, clause, "P_n")
    vc = c.available(c.step("V_n", "0.60 F_y t L", 0.6 * Fy * t * L, Kind.FORCE, clause),
                     SHEAR_YIELD, Kind.FORCE, clause, "V_n")
    mc = c.available(c.step("M_n", "F_y t L^2/4", Fy * t * L * L / 4, Kind.MOMENT, clause),
                     INTERFACE_YIELD, Kind.MOMENT, clause, "M_n")
    ratio = c.step(r"\eta", r"\frac{M_r}{M_c} + \left(\frac{P_r}{P_c}\right)^2 + "
                   r"\left(\frac{V_r}{V_c}\right)^4",
                   abs(M) / mc + (N / pc) ** 2 + (V / vc) ** 4, clause=clause,
                   M_r=(M, Kind.MOMENT), P_r=(N, Kind.FORCE), V_r=(V, Kind.FORCE))
    return c.result(check_id, clause, ratio, 1.0, Kind.DIMENSIONLESS)


def _hss_U(brace: Brace, tg: float) -> tuple[float, float]:
    """Shear lag factor of a slotted HSS (Table D3.1, Case 5) and x̄."""
    sec = brace.section
    t, l = sec.t, brace.weld_length
    if sec.round:
        R = (sec.height - t) / 2
        th = math.pi / 2 - (tg + brace.slot_gap) / 2 / R
        xbar = R * math.sin(th) / th - tg / 2
        return (1 + (xbar / l) ** 3.2) ** -10, xbar
    H, b = sec.height, sec.width / 2
    xbar = b - (2 * b * b + t * H - 2 * t * t) / (2 * H + 4 * b - 4 * t)
    return 1 - xbar / l, xbar


def _net_brace(brace: Brace) -> tuple[float, float, float, float]:
    """(A_n, U, x̄, l) of the brace alone at its reduced section (B4.3b, D3)."""
    sec, g = brace.section, brace.gusset
    if sec.kind is BraceKind.HSS:
        an = sec.area - 2 * sec.t * (g.thickness + brace.slot_gap)
        U, xbar = _hss_U(brace, g.thickness)
        return an, U, xbar, brace.weld_length
    b = brace.bolts
    n_ang = 2 if sec.kind is BraceKind.DOUBLE_ANGLE else 1
    an = sec.area - n_ang * b.lines * (b.bolt.hole_dimensions[0] + SIXTEENTH) * sec.t
    l = (b.rows - 1) * b.pitch
    u = max(1 - sec.xbar / l if l > 0 else 0.0,
            0.8 if b.rows >= 4 else 0.6 if b.rows == 3 else 0.0)
    return an, u, sec.xbar, l


@dataclass(frozen=True)
class ReinforcementLayout:
    """Where the reinforcing plates of a brace sit (see :class:`Reinforcement`)."""

    count: int
    """Number of plates: two on an HSS or a double angle, one on a single angle."""
    area: float
    """Area of all the plates across the reduced section."""
    distance: float
    """From the plane of the connection (the gusset centre for an HSS, the back of the
    connected leg for angles) to the centroid of a plate, the x̄ of the plate."""
    flat: float
    """Flat width of the wall (H − 3t) or the outstanding leg that receives a plate."""
    wall: float
    """Thickness of the wall or leg under the plate."""
    room: float
    """Length of the brace on the gusset side of the reduced section, from its end."""
    s_reduced: float
    """Reduced section along the brace axis, from the work point."""


def reinforcement_layout(brace: Brace) -> ReinforcementLayout | None:
    """Layout of the reinforcing plates of ``brace``; None without reinforcement."""
    r = brace.reinforcement
    if r is None:
        return None
    sec = brace.section
    s_red = joint_of(brace).s_start
    if sec.kind is BraceKind.HSS:
        if sec.round:
            raise ValueError("el refuerzo de la sección neta solo se modela en HSS "
                             "rectangulares y en ángulos")
        n = 2
        distance = sec.width / 2 + r.thickness / 2
        flat = sec.height - 3 * sec.t
    else:
        n = 2 if sec.kind is BraceKind.DOUBLE_ANGLE else 1
        distance = sec.width / 2
        flat = sec.width
    return ReinforcementLayout(n, n * r.thickness * r.width, distance, flat, sec.t,
                               s_red - brace.tip, s_red)


def net_area(brace: Brace) -> tuple[float, float]:
    """(A_n, A_e) of the brace at its connection (AISC 360-22 B4.3b, D3), with the
    reinforcing plates when there are some: ``A_e = U (A_n + A_r)``, ``U = 1 − x̄/l``
    with the x̄ of the brace and the plates together."""
    an, U, xbar, l = _net_brace(brace)
    lay = reinforcement_layout(brace)
    if lay is None:
        return an, U * an
    total = an + lay.area
    xr = (an * xbar + lay.area * lay.distance) / total
    Ur = max(1 - xr / l, 0.0) if l > 0 else 0.0
    return total, Ur * total


REINFORCEMENT_CLAUSE = "AISC 341-22 F2.5b(c)"


def _reinforced_steps(c: Calc, brace: Brace, an: float, xbar: float, l: float, ae: float,
                      Fu: float, library) -> tuple[float, float]:
    """Steps of the effective net area with the reinforcing plates; (A_e, F_u) of the
    reinforced section (F_u: the lesser of the brace and the plates)."""
    lay = reinforcement_layout(brace)
    if lay is None:
        return ae, Fu
    r = brace.reinforcement
    clause = f"{SPEC} D3; {REINFORCEMENT_CLAUSE}"
    ar = c.step("A_r", r"n_r t_r b_r", lay.area, Kind.AREA, clause,
                n_r=(lay.count, Kind.DIMENSIONLESS), t_r=(r.thickness, Kind.THICKNESS),
                b_r=(r.width, Kind.LENGTH))
    xr = c.step(r"\bar{x}_r", r"\frac{A_n \bar{x} + A_r d_r}{A_n + A_r}",
                (an * xbar + ar * lay.distance) / (an + ar), Kind.LENGTH, clause,
                d_r=(lay.distance, Kind.LENGTH))
    U = c.step("U_r", r"1 - \bar{x}_r/l", max(1 - xr / l, 0.0) if l > 0 else 0.0,
               clause=clause, l=(l, Kind.LENGTH))
    ae = c.step("A_e", "U_r (A_n + A_r)", U * (an + ar), Kind.AREA, clause)
    fu = c.step("F_u", r"\min(F_{u,arriostre},\ F_{u,placa})",
                min(Fu, _grade(r.grade, library).Fu), Kind.STRESS, clause)
    return ae, fu


def reinforcement_checks(brace: Brace, P: float, method: Method, combo: str, library,
                         steel: SteelGrade | None = None,
                         force: float | None = None, label: str = "") -> list[CheckResult]:
    """Checks of the reinforcing plates of ``brace``: the fillets and the base metal on
    each side of the reduced section and the detailing of the plates.

    Each plate takes its share of ``P`` by area at the reduced section, or ``force``
    (per plate) when given: the expected strength of the plate in seismic design.
    """
    lay = reinforcement_layout(brace)
    if lay is None:
        return []
    r = brace.reinforcement
    pre = f"brace.{brace.face}."
    st = steel or _grade(brace.grade, library)
    rs = _grade(r.grade, library)
    an = _net_brace(brace)[0]
    out: list[CheckResult] = []
    FEXX = ELECTRODES[brace.electrode].FEXX
    a1 = r.thickness * r.width
    for side, length in (("near", r.before), ("far", r.beyond)):
        clause = f"{SPEC} J2.4; {REINFORCEMENT_CLAUSE}"
        c = Calc(method, combo)
        if force is None:
            demand = c.step("R_r", r"|P| \frac{t_r b_r}{A_n + A_r}",
                            abs(P) * a1 / (an + lay.area), Kind.FORCE, clause,
                            P=(P, Kind.FORCE), A_n=(an, Kind.AREA), A_r=(lay.area, Kind.AREA))
        else:
            demand = c.step("R_r", label, force, Kind.FORCE, clause)
        le = c.step("l_e", r"\beta l\ (l > 100 w)",
                    kw.fillet_effective_length(r.weld, length, True), Kind.LENGTH, clause,
                    l=(length, Kind.LENGTH))
        rn = c.step("R_n", r"2 \times 0.60 F_{EXX} (0.707 w) l_e",
                    2 * 0.6 * FEXX * r.weld / math.sqrt(2) * le, Kind.FORCE, clause,
                    w=(r.weld, Kind.THICKNESS))
        out.append(c.result(pre + f"reinforcement_weld_{side}", clause, demand,
                            c.available(rn, WELD, Kind.FORCE, clause), Kind.FORCE))
        # base metal along the two fillets: the thinner of the brace wall and the plate
        if lay.wall * st.Fu <= r.thickness * rs.Fu:
            t, Fu = lay.wall, st.Fu
        else:
            t, Fu = r.thickness, rs.Fu
        out.append(_rename(ke.shear_rupture(2 * length * t, Fu, demand, method, combo),
                           pre + f"reinforcement_base_metal_{side}",
                           f"{SPEC} J4.2(b); {REINFORCEMENT_CLAUSE}"))
    out.extend(_rename(x, pre + "reinforcement_weld_" + x.id.split(".")[-1])
               for x in kw.fillet_size_checks(r.weld, min(r.before, r.beyond),
                                              min(lay.wall, r.thickness), r.thickness))
    # detailing: the plate and its fillets on the flat of the wall or leg, the welds
    # at least as long as the distance between them and the plate on the brace
    clause = "Geometría"
    c = Calc(Method.LRFD)
    need = c.step("b_r + 2w", r"b_r + 2 w", r.width + 2 * r.weld, Kind.LENGTH, clause,
                  b_r=(r.width, Kind.LENGTH), w=(r.weld, Kind.THICKNESS))
    flat = c.step("b_{plano}", (r"H - 3t" if brace.section.kind is BraceKind.HSS
                                else r"\text{ala saliente}"), lay.flat, Kind.LENGTH, clause)
    out.append(c.result(pre + "reinforcement_fit", clause, need, flat, Kind.LENGTH))
    clause = f"{SPEC} J2.2b"
    c = Calc(Method.LRFD)
    lmin = c.step("l", r"\min(l_{antes},\ l_{después})", min(r.before, r.beyond),
                  Kind.LENGTH, clause)
    out.append(c.result(pre + "reinforcement_weld_vs_width", clause, r.width, lmin,
                        Kind.LENGTH))
    c = Calc(Method.LRFD)
    room = c.step("l_{disp}", r"\text{del extremo del arriostre a la sección reducida}",
                  lay.room, Kind.LENGTH, "Geometría")
    out.append(c.result(pre + "reinforcement_on_brace", "Geometría", r.before, room,
                        Kind.LENGTH))
    return out


def _member_checks(brace: Brace, P: float, method: Method, combo: str,
                   library, ec: float, steel: SteelGrade | None = None) -> list[CheckResult]:
    sec, g = brace.section, brace.gusset
    pre = f"brace.{brace.face}."
    st = steel or _grade(brace.grade, library)
    gs = _grade(g.grade, library)
    out: list[CheckResult] = []
    T = max(P, 0.0)
    out.append(_rename(ke.tension_yielding(sec.area, st.Fy, T, method, combo),
                       pre + "member_yield"))
    if sec.kind is BraceKind.HSS:
        clause = f"{SPEC} D3, Table D3.1 Case 5"
        c = Calc(method, combo)
        w_slot = g.thickness + brace.slot_gap
        an = c.step("A_n", r"A_g - 2 t (t_g + \text{holgura})", sec.area - 2 * sec.t * w_slot,
                    Kind.AREA, f"{SPEC} B4.3b", A_g=(sec.area, Kind.AREA))
        U, xbar = _hss_U(brace, g.thickness)
        c.step(r"\bar{x}", r"\text{Tabla D3.1, caso 5}", xbar, Kind.LENGTH, clause)
        if sec.round:
            U = c.step("U", r"\left[1 + (\bar{x}/l)^{3.2}\right]^{-10}", U, clause=clause,
                       l=(brace.weld_length, Kind.LENGTH))
        else:
            U = c.step("U", r"1 - \bar{x}/l", U, clause=clause, l=(brace.weld_length, Kind.LENGTH))
        ae = c.step("A_e", "U A_n", U * an, Kind.AREA, clause)
        ae, Fu = _reinforced_steps(c, brace, an, xbar, brace.weld_length, ae, st.Fu, library)
        rn = c.step("R_n", "F_u A_e", Fu * ae, Kind.FORCE, f"{SPEC} Eq. D2-2")
        out.append(c.result(pre + "member_rupture", clause, T,
                            c.available(rn, TENSION_RUPTURE, Kind.FORCE, clause), Kind.FORCE))
        out.extend(reinforcement_checks(brace, P, method, combo, library, st))
        # four longitudinal fillets along the slot
        FEXX = ELECTRODES[brace.electrode].FEXX
        clause = f"{SPEC} J2.2b, J2.4"
        c = Calc(method, combo)
        le = c.step("l_e", r"\beta l\ (l > 100 w)",
                    kw.fillet_effective_length(brace.weld, brace.weld_length, True),
                    Kind.LENGTH, clause, l=(brace.weld_length, Kind.LENGTH))
        rn = c.step("R_n", r"4 \times 0.60 F_{EXX} (0.707 w) l_e",
                    4 * 0.6 * FEXX * brace.weld / math.sqrt(2) * le, Kind.FORCE, clause,
                    w=(brace.weld, Kind.THICKNESS))
        out.append(c.result(pre + "brace_weld", clause, abs(P),
                            c.available(rn, WELD, Kind.FORCE, clause), Kind.FORCE))
        out.append(_rename(ke.shear_rupture(4 * sec.t * brace.weld_length, st.Fu, abs(P),
                                            method, combo), pre + "hss_wall_shear"))
        out.append(_rename(ke.shear_yielding(2 * g.thickness * brace.weld_length, gs.Fy,
                                             abs(P), method, combo), pre + "gusset_shear_yield"))
        out.append(_rename(ke.shear_rupture(2 * g.thickness * brace.weld_length, gs.Fu,
                                            abs(P), method, combo), pre + "gusset_shear_rupture"))
        out.extend(_rename(r, pre + "weld_" + r.id.split(".")[-1])
                   for r in kw.fillet_size_checks(brace.weld, brace.weld_length,
                                                  min(sec.t, g.thickness)))
        return out
    # bolted angles
    b = brace.bolts
    assert b is not None
    n_ang = 2 if sec.kind is BraceKind.DOUBLE_ANGLE else 1
    dh = b.bolt.hole_dimensions[0]
    clause = f"{SPEC} D3, Table D3.1 Cases 2 and 8"
    c = Calc(method, combo)
    an = c.step("A_n", r"A_g - n_a n_l (d_h + 1/16) t",
                sec.area - n_ang * b.lines * (dh + SIXTEENTH) * sec.t, Kind.AREA,
                f"{SPEC} B4.3b", A_g=(sec.area, Kind.AREA))
    l = (b.rows - 1) * b.pitch
    u2 = c.step("U_2", r"1 - \bar{x}/l", 1 - sec.xbar / l if l > 0 else 0.0, clause=clause,
                x=(sec.xbar, Kind.LENGTH), l=(l, Kind.LENGTH))
    u8 = c.step("U_8", r"0.80\ (n \ge 4),\ 0.60\ (n = 3)",
                0.8 if b.rows >= 4 else 0.6 if b.rows == 3 else 0.0, clause=clause)
    U = c.step("U", r"\max(U_2, U_8)", max(u2, u8), clause=clause)
    ae = c.step("A_e", "U A_n", U * an, Kind.AREA, clause)
    ae, Fu = _reinforced_steps(c, brace, an, sec.xbar, l, ae, st.Fu, library)
    rn = c.step("R_n", "F_u A_e", Fu * ae, Kind.FORCE, f"{SPEC} Eq. D2-2")
    out.append(c.result(pre + "member_rupture", clause, T,
                        c.available(rn, TENSION_RUPTURE, Kind.FORCE, clause), Kind.FORCE))
    out.extend(reinforcement_checks(brace, P, method, combo, library, st))
    planes = n_ang
    out.append(_bolt_group(brace, P, sec.t * n_ang, st.Fu, b.end, planes, method,
                           combo, pre + "bolts_angle"))
    edge_g = _gusset_bolt_edge(brace, ec)
    out.append(_bolt_group(brace, P, g.thickness, gs.Fu, edge_g, planes, method,
                           combo, pre + "bolts_gusset"))
    # block shear of the angle(s): shear along the bolt line from the angle end,
    # tension from the outer line to the toe of the leg
    g1 = b.gage_heel or sec.leg / 2
    lgv = b.end + (b.rows - 1) * b.pitch
    hole = dh + SIXTEENTH
    agv = n_ang * lgv * sec.t
    anv = n_ang * (lgv - (b.rows - 0.5) * hole) * sec.t
    toe = sec.leg - g1 - (b.lines - 1) * b.gage
    ant = n_ang * (toe - 0.5 * hole) * sec.t
    out.append(_rename(ke.block_shear(agv, anv, ant, st.Fy, st.Fu, T, method, 1.0, combo),
                       pre + "angle_block_shear"))
    out.extend(_rename(r, pre + "bolt_" + r.id.split(".")[-1])
               for r in kb.bolt_spacing_checks(b.bolt, b.pitch, b.end, sec.t))
    # edge distances on the gusset: beyond the last bolt and to the sides of the tongue
    out.extend(_rename(r, pre + "gusset_bolt_" + r.id.split(".")[-1])
               for r in kb.bolt_spacing_checks(b.bolt, None, min(edge_g, g.side), g.thickness)
               if r.id == "bolt.min_edge")
    return out


def _gusset_bolt_edge(brace: Brace, ec: float) -> float:
    """From the outermost bolt to the edge of the gusset along the brace axis."""
    f = frame_of(brace, ec)
    p = f.at(joint_of(brace).s_start)
    poly = gusset_polygon(brace, ec)
    return _exit(poly, p, f.e) if _inside(poly, p) else 0.0


def _bolt_group(brace: Brace, P: float, t: float, Fu: float, edge: float,
                planes: int, method: Method, combo: str, check_id: str) -> CheckResult:
    """Strength of the bolt group on one part: Σ min(shear, bearing, tearout) of each
    bolt (Manual Part 7). Tearout uses the edge only in tension."""
    b = brace.bolts
    assert b is not None
    bolt = b.bolt
    clause = f"{SPEC} J3.7, J3.11"
    c = Calc(method, combo)
    dh = bolt.hole_dimensions[0]
    shear = c.step("r_v", r"n_s F_{nv} A_b", planes * bolt.Fnv * bolt.area, Kind.FORCE, clause,
                   n_s=(planes, Kind.DIMENSIONLESS))
    bearing = c.step("r_b", "2.4 d t F_u", 2.4 * bolt.diameter * t * Fu, Kind.FORCE, clause,
                     t=(t, Kind.THICKNESS), F_u=(Fu, Kind.STRESS))
    if P > 0:
        lc_end = c.step("l_{c,ext}", r"l_e - d_h/2", edge - dh / 2, Kind.LENGTH, clause,
                        l_e=(edge, Kind.LENGTH))
        lc_in = c.step("l_{c,int}", "s - d_h", b.pitch - dh, Kind.LENGTH, clause)
        end = min(shear, bearing, 1.2 * max(lc_end, 0.0) * t * Fu)
        inner = min(shear, bearing, 1.2 * lc_in * t * Fu)
        rn = c.step("R_n", r"n_l\left[r_{ext} + (n-1) r_{int}\right],\ "
                    r"r = \min(r_v, r_b, 1.2 l_c t F_u)",
                    b.lines * (end + (b.rows - 1) * inner), Kind.FORCE, clause)
    else:
        rn = c.step("R_n", r"n_l\,n\,\min(r_v, r_b)", b.lines * b.rows * min(shear, bearing),
                    Kind.FORCE, clause)
    cap = c.available(rn, BOLT, Kind.FORCE, clause)
    return c.result(check_id, clause, abs(P), cap, Kind.FORCE)


def check_brace(brace: Brace, P: float, column, method: Method = Method.LRFD,
                combo: str = "", library: Mapping[str, SteelGrade] | None = None,
                plate_edge: float | None = None,
                brace_steel: SteelGrade | None = None) -> list[CheckResult]:
    """All the checks of one brace and its gusset for the brace force ``P``
    (``brace_steel``: the steel of the brace, e.g. with expected properties)."""
    g = brace.gusset
    pre = f"brace.{brace.face}."
    gs = _grade(g.grade, library)
    ec, col_face, welded = column_edge(column, brace.face, g)
    out = _member_checks(brace, P, method, combo, library, ec, brace_steel)
    lw, lw_in, _, lavg = whitmore(brace, ec)
    # Whitmore in tension and compression
    clause = f"{MANUAL} Part 9 (Whitmore); {SPEC} J4.1(a)"
    c = Calc(method, combo)
    c.step("l_w", r"b_0 + 2 l \tan 30^\circ", lw, Kind.LENGTH, clause)
    lwe = c.step("l_{w,ef}", r"\text{dentro de la cartela}", lw_in, Kind.LENGTH, clause)
    rn = c.step("R_n", "F_y l_{w,ef} t_g", gs.Fy * lwe * g.thickness, Kind.FORCE, clause,
                t_g=(g.thickness, Kind.THICKNESS))
    out.append(c.result(pre + "whitmore_yield", clause, max(P, 0.0),
                        c.available(rn, TENSION_YIELD, Kind.FORCE, clause), Kind.FORCE))
    if brace.bolts is not None:
        b = brace.bolts
        hole = b.bolt.hole_dimensions[0] + SIXTEENTH
        clause = f"{MANUAL} Part 9 (Whitmore); {SPEC} J4.1(b)"
        c = Calc(method, combo)
        an = c.step("A_n", r"(l_{w,ef} - n_l (d_h + 1/16)) t_g",
                    (lw_in - b.lines * hole) * g.thickness, Kind.AREA, clause)
        rn = c.step("R_n", "F_u A_n", gs.Fu * an, Kind.FORCE, clause)
        out.append(c.result(pre + "whitmore_rupture", clause, max(P, 0.0),
                            c.available(rn, TENSION_RUPTURE, Kind.FORCE, clause), Kind.FORCE))
    if P < 0:
        clause = f"{SPEC} J4.4; {MANUAL} Part 9 (Whitmore); Thornton (1984)"
        c = Calc(method, combo)
        lc = c.step("L_c", r"K \frac{L_1 + L_2 + L_3}{3}", g.k * lavg, Kind.LENGTH, clause,
                    K=(g.k, Kind.DIMENSIONLESS))
        slender = c.step("L_c/r", r"L_c \sqrt{12}/t_g", lc * math.sqrt(12) / g.thickness,
                         clause=clause)
        r = ke.compression(lw_in * g.thickness, gs.Fy, slender, -P, method, combo)
        r = r.model_copy(update={"steps": tuple(c.steps) + r.steps})
        out.append(_rename(r, pre + "whitmore_buckling"))
    # block shear of the gusset
    if brace.section.kind is BraceKind.HSS:
        L = brace.weld_length
        agv = 2 * L * g.thickness
        out.append(_rename(ke.block_shear(agv, agv, brace.section.height * g.thickness, gs.Fy,
                                          gs.Fu, max(P, 0.0), method, 1.0, combo),
                           pre + "gusset_block_shear"))
    elif brace.bolts.lines >= 2:
        b = brace.bolts
        hole = b.bolt.hole_dimensions[0] + SIXTEENTH
        lgv = _gusset_bolt_edge(brace, ec) + (b.rows - 1) * b.pitch
        agv = 2 * lgv * g.thickness
        anv = 2 * (lgv - (b.rows - 0.5) * hole) * g.thickness
        ant = ((b.lines - 1) * (b.gage - hole)) * g.thickness
        out.append(_rename(ke.block_shear(agv, anv, ant, gs.Fy, gs.Fu, max(P, 0.0), method,
                                          1.0, combo), pre + "gusset_block_shear"))
    # interfaces
    uf = interface_forces(brace, column).scaled(P)
    FEXX = ELECTRODES[brace.electrode].FEXX
    edge_plate, edge_column = welded_edges(gusset_polygon(brace, ec))
    lp = edge_plate - g.clip
    out.append(_fillet_line(uf["Vb"], uf["Hb"], uf["Mb"], lp, g.weld_plate, FEXX, method,
                            combo, pre + "weld_plate"))
    out.append(_interface_yield(uf["Vb"], uf["Hb"], uf["Mb"], lp, g.thickness, gs.Fy, method,
                                combo, pre + "gusset_plate_edge"))
    out.extend(_rename(r, pre + "weld_plate_" + r.id.split(".")[-1])
               for r in kw.fillet_size_checks(g.weld_plate, lp, g.thickness))
    if welded:
        lcw = edge_column - g.clip
        out.append(_fillet_line(uf["Hc"], uf["Vc"], uf["Mc"], lcw, g.weld_column, FEXX,
                                method, combo, pre + "weld_column"))
        out.append(_interface_yield(uf["Hc"], uf["Vc"], uf["Mc"], lcw, g.thickness, gs.Fy,
                                    method, combo, pre + "gusset_column_edge"))
        out.extend(_rename(r, pre + "weld_column_" + r.id.split(".")[-1])
                   for r in kw.fillet_size_checks(g.weld_column, lcw,
                                                  min(g.thickness, column.tf)))
        Hc = uf["Hc"]
        out.append(_rename(kl.web_local_yielding(column, lcw, abs(Hc), method, True, combo),
                           pre + "column_web_yielding"))
        if Hc < 0:
            out.append(_rename(kl.web_local_crippling(column, lcw, -Hc, method, True, combo),
                               pre + "column_web_crippling"))
    out.extend(_detail_checks(brace, ec, col_face, plate_edge))
    return out


def _detail_checks(brace: Brace, ec: float, col_face: float,
                   plate_edge: float | None = None) -> list[CheckResult]:
    """The joint inside the gusset, the brace clear of the plate and the column and,
    with ``plate_edge`` (distance from the column axis to the edge of the base plate on
    the side of the brace), the gusset on the plate."""
    pre = f"brace.{brace.face}."
    f = frame_of(brace, ec)
    poly = gusset_polygon(brace, ec)
    j = joint_of(brace)
    out = []
    # joint region (welds of the slot or bolt lines) inside the gusset
    outside = sum(not _inside(poly, f.at(s, t)) for s in (j.s_end, j.s_start)
                  for t in (-j.half_width, j.half_width))
    clause = "Geometría"
    c = Calc(Method.LRFD)
    c.step(r"n_{fuera}", r"\text{esquinas de la unión fuera de la cartela}", outside,
           clause=clause)
    out.append(c.result(pre + "joint_inside", clause, float(outside > 0),
                        float(outside == 0), Kind.DIMENSIONLESS))
    # corners of the brace end: above the plate and away from the column
    sec = brace.section
    half = sec.height / 2 if sec.kind is BraceKind.HSS else (
        sec.leg - (brace.bolts.gage_heel or sec.leg / 2) if brace.bolts else 0.0)
    heel = sec.height / 2 if sec.kind is BraceKind.HSS else (
        brace.bolts.gage_heel or sec.leg / 2) if brace.bolts else 0.0
    corners = [f.at(brace.tip, half), f.at(brace.tip, -heel)]
    lay = reinforcement_layout(brace)
    if lay is not None and sec.kind is not BraceKind.HSS:
        # the plate on the outstanding leg stands out of the heel
        corners.append(f.at(lay.s_reduced - brace.reinforcement.before,
                            -heel - brace.reinforcement.thickness))
    gap_plate = min(p[1] for p in corners)
    gap_column = min(p[0] for p in corners) - col_face
    c = Calc(Method.LRFD)
    gp = c.step("g_p", r"\text{punta del arriostre a la placa}", gap_plate, Kind.LENGTH, clause)
    gc = c.step("g_c", r"\text{punta del arriostre a la columna}", gap_column, Kind.LENGTH,
                clause)
    out.append(c.result(pre + "clearance", clause, CLEARANCE, min(gp, gc), Kind.LENGTH))
    if plate_edge is not None:
        c = Calc(Method.LRFD)
        reach = c.step("e_c + L_p", r"\text{borde de la cartela desde el eje de la columna}",
                       ec + welded_edges(poly)[0], Kind.LENGTH, clause)
        room = c.step("a_p", r"\text{borde de la placa menos el filete}",
                      plate_edge - brace.gusset.weld_plate, Kind.LENGTH, clause)
        out.append(c.result(pre + "on_plate", clause, reach, room, Kind.LENGTH))
    return out


def anchor_clearance(brace: Brace, ec: float, anchors, washer: float,
                     axis: tuple[float, float] = (0.0, 0.0)) -> CheckResult | None:
    """Plate washers of the anchor rods clear of the gusset and its fillet to the plate.

    ``anchors`` are (x, y) in plan and ``axis`` the column axis, in the same axes.
    Only the anchors whose washer reaches the length of the gusset on the plate count;
    None when there is none. The distance from the gusset plane to the rod axis must be
    at least half the washer plus half the gusset plus the fillet.
    """
    poly = gusset_polygon(brace, ec)
    length = welded_edges(poly)[0]
    g = brace.gusset
    sign = 1.0 if brace.face[0] == "+" else -1.0
    along_x = brace.face[1] == "x"
    near = []
    for x, y in anchors:
        a, b = (x - axis[0], y - axis[1]) if along_x else (y - axis[1], x - axis[0])
        u = sign * a - ec
        if -washer / 2 <= u <= length + washer / 2:
            near.append(abs(b))
    if not near:
        return None
    clause = "Geometría"
    c = Calc(Method.LRFD)
    need = c.step(r"d_{req}", r"\frac{d_{arandela}}{2} + \frac{t_g}{2} + w",
                  washer / 2 + g.thickness / 2 + g.weld_plate, Kind.LENGTH, clause)
    have = c.step(r"d_{anc}", r"\text{eje del anclaje más cercano al plano de la cartela}",
                  min(near), Kind.LENGTH, clause)
    return c.result(f"brace.{brace.face}.anchor_clearance", clause, need, have, Kind.LENGTH)


def plate_edges(N: float, B: float, ex: float = 0.0, ey: float = 0.0) -> dict[str, float]:
    """Distance from the column axis to each edge of the base plate, by brace face
    (``ex``, ``ey``: the column axis from the plate centre)."""
    return {"+x": N / 2 - ex, "-x": N / 2 + ex, "+y": B / 2 - ey, "-y": B / 2 + ey}


def check_braces(braces, combo: LoadCombination, column,
                 library: Mapping[str, SteelGrade] | None = None,
                 edges: Mapping[str, float] | None = None, anchors=(), washer: float = 0.0,
                 axis: tuple[float, float] = (0.0, 0.0), seismic=None) -> list[CheckResult]:
    """Checks of every brace for ``combo``; ``edges`` from :func:`plate_edges`,
    ``anchors``, ``washer`` and ``axis`` for :func:`anchor_clearance` and ``seismic``
    (:class:`openfemconex.brace_seismic.BraceSeismic`) for AISC 341-22."""
    out: list[CheckResult] = []
    for b in braces:
        if seismic is not None and seismic.applies(combo):
            out.extend(seismic.checks(b, combo, column, library, (edges or {}).get(b.face)))
        else:
            out.extend(check_brace(b, brace_axial(b, combo), column, combo.method, combo.name,
                                   library, (edges or {}).get(b.face)))
        if anchors:
            ec = column_edge(column, b.face, b.gusset)[0]
            r = anchor_clearance(b, ec, anchors, washer, axis)
            if r is not None:
                out.append(r)
    return out


def braces_of_model(braces, combo: LoadCombination, column, model,
                    library: Mapping[str, SteelGrade] | None = None,
                    seismic=None) -> list[CheckResult]:
    """:func:`check_braces` with the plate, the anchors and the column axis of the FEM
    model (:class:`openfemconex.model.BasePlateModel`)."""
    return check_braces(braces, combo, column, library,
                        plate_edges(model.N, model.B, model.ex, model.ey),
                        [(a.x, a.y) for a in model.anchors], model.anchor.washer,
                        (model.ex, model.ey), seismic)


ADVICE: dict[str, str] = {
    "member_yield": "Use un perfil de arriostre de mayor área.",
    "member_rupture": "Use un perfil de mayor área o alargue la unión (filetes más largos o "
                      "más pernos por línea) para mejorar el factor U.",
    "brace_weld": "Alargue los filetes del HSS sobre la ranura o aumente su tamaño.",
    "hss_wall_shear": "Alargue los filetes del HSS sobre la ranura.",
    "gusset_shear_yield": "Alargue los filetes del HSS o aumente el espesor de la cartela.",
    "gusset_shear_rupture": "Alargue los filetes del HSS o aumente el espesor de la cartela.",
    "bolts_angle": "Agregue pernos o use un diámetro o grado mayor.",
    "bolts_gusset": "Agregue pernos, use un diámetro mayor o aumente el espesor de la "
                    "cartela.",
    "angle_block_shear": "Agregue pernos por línea o aumente la distancia al extremo del "
                         "ángulo.",
    "whitmore_yield": "Aumente el espesor de la cartela o alargue la unión.",
    "whitmore_rupture": "Aumente el espesor de la cartela o alargue la unión.",
    "whitmore_buckling": "Aumente el espesor de la cartela o acerque la unión a la esquina "
                         "(menor punta) para acortar las longitudes de Thornton.",
    "gusset_block_shear": "Aumente el espesor de la cartela o alargue la unión.",
    "weld_plate": "Aumente el filete de la cartela a la placa o alargue la cartela sobre la "
                  "placa.",
    "weld_column": "Aumente el filete de la cartela a la columna o aumente su altura.",
    "gusset_plate_edge": "Aumente el espesor de la cartela o alargue su borde sobre la placa.",
    "gusset_column_edge": "Aumente el espesor de la cartela o su altura junto a la columna.",
    "column_web_yielding": "Alargue el borde de la cartela sobre la columna o agregue una "
                           "placa de refuerzo del alma.",
    "column_web_crippling": "Alargue el borde de la cartela sobre la columna o agregue "
                            "rigidizadores del alma.",
    "joint_inside": "Agrande la cartela (largo, altura o bordes) para que contenga la unión.",
    "clearance": "Aumente la punta del arriostre para separarlo de la placa y de la columna.",
    "on_plate": "Agrande la placa base en la dirección del arriostre o acorte la cartela.",
    "anchor_clearance": "Mueva los anclajes fuera del plano de la cartela (más separación "
                        "entre anclajes) o reduzca la arandela.",
    "slenderness": "Use un arriostre de mayor radio de giro o reduzca su longitud no "
                   "arriostrada.",
    "net_area": "Refuerce la sección neta del arriostre con placas soldadas (AISC 341-22 "
                "F2.5b(c)): agregue o engrose las placas de refuerzo, o use una unión sin "
                "reducción de área.",
    "reinforcement_grade": "Use placas de refuerzo de un acero con F_y no menor que el del "
                           "arriostre (AISC 341-22 F2.5b(c)).",
    "reinforcement_weld_near": "Alargue las placas de refuerzo hacia la cartela o aumente "
                               "su filete.",
    "reinforcement_weld_far": "Alargue las placas de refuerzo más allá de la sección "
                              "reducida o aumente su filete.",
    "reinforcement_base_metal_near": "Alargue las placas de refuerzo hacia la cartela.",
    "reinforcement_base_metal_far": "Alargue las placas de refuerzo más allá de la sección "
                                    "reducida.",
    "reinforcement_fit": "Use placas de refuerzo más angostas o un filete menor: placa y "
                         "filetes deben caber en la parte plana de la pared o del ala.",
    "reinforcement_weld_vs_width": "Cada filete de la placa de refuerzo debe ser al menos "
                                   "tan largo como el ancho de la placa (J2.2b).",
    "reinforcement_on_brace": "Acorte la placa de refuerzo del lado de la cartela: no puede "
                              "pasar del extremo del arriostre.",
    "hinge_clearance": "Aleje la punta del arriostre de la línea de restricción de la cartela "
                       "al menos 2 veces su espesor.",
    "weld_plate_ductility": "Aumente el filete de la cartela a la placa para desarrollar "
                            "0.6 RyFy tp (AISC 341-22 F2.6c.4).",
    "weld_column_ductility": "Aumente el filete de la cartela a la columna para desarrollar "
                             "0.6 RyFy tp (AISC 341-22 F2.6c.4).",
}
"""Recommendation for a brace check that does not pass, by the key of its id."""


def brace_advice(checks) -> dict[str, list[str]]:
    """Recommendations for the brace checks that do not pass, by check id."""
    out: dict[str, list[str]] = {}
    for r in checks:
        if r.status.value != "ng":
            continue
        key = r.id.split(".", 2)[-1]
        text = ADVICE.get(key) or ("Revise la separación y las distancias a los bordes de los "
                                   "pernos (AISC 360-22 J3.3 a J3.5)." if "bolt" in key
                                   else ("Aumente el tamaño o el largo del filete (J2.2b)."
                                         if "weld" in key else ""))
        if text:
            out[r.id] = [text]
    return out
