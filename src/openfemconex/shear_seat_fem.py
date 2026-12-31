# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a seated beam (:mod:`openfemconex.shear_face_fem` for the face).

The beam does not hang from its web: its bottom flange bears on a seat angle bolted
or welded to the support, and a stability angle on the top flange keeps it upright
(AISC Manual Part 10, unstiffened seated connections). The model adds to the face
model of the end plate:

* the **seat angle**, its vertical leg on the support face (x ∈ [0, t]) and its
  outstanding leg under the beam (z ∈ [−d − t, −d]), its length across (y). The face
  of the vertical leg rests on the support through contact gaps and is held by its
  bolts to the support (real holes, tension spring, cube of bolt material), as
  the end plate; a welded seat is tied to the support along both ends of its vertical
  leg instead (the fillet welds of the Manual detail, checked analytically);
* the **top angle** the same way above the beam: its vertical leg on the support face
  (x ∈ [0, t_a], z ∈ [0, leg]) bolted to the support, its horizontal leg on the top
  flange; welded, tied along the toe of each leg;
* the **bearing of the beam**: each node of the bottom flange over the seat rests on
  the node of the seat at the same place through a contact gap (it presses, it does
  not pull, no friction); the top flange touches the top angle the same way;
* the **bolts through the flanges** (two through the seat, those of the top angle):
  the steel of the flange and that of the angle around their holes, joined by linear
  springs (shear stiffness of the Part 7 law, axial E A_b / grip). Their force is
  checked against the bolt shear and bearing strength.

The beam end sits at the setback from the support face; when it turns, the end of
the bottom flange moves towards the support (the event "flange contact" of the
moment-rotation curve) and the top flange pulls the top angle, whose bolts to the
support take tension (the event "bolt tension"). The rest (load, midspan, bracing,
curve) is that of the end plate. Same axes and units: x along the beam from the
support face, y across, z up from the top of the beam; N, mm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.connections.shear.stiffened_seat import seat_plate_width
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import STEELS
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind

from openfemconex.checks import CURRENT, Edition, _calc, rod_combined
from openfemconex.holes import EDGE, follow, hole_diameter
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_face_fem import (
    CONTACT,
    SMOOTH,
    FaceModel,
    FaceResult,
    _support_bolt_nodes,
    _support_rot_nodes,
    _with_support,
    bolt_shears,
    bolt_tensions,
    connection_forces,
    tension_rupture,
)
from openfemconex.shear_face_fem import read_result as _face_result
from openfemconex.shear_face_fem import write_inp as _face_inp
from openfemconex.shear_support_fem import build_support, uses_real_support
from openfemconex.shear_tab_fem import (
    BOLT_RESISTANCE,
    DELTA_MAX,
    EPS,
    STRAIN_LIMIT,
    FemLoads,
    _beam_grid,
    _beam_sets,
    _Grid,
    _lines,
    _strain,
    bolt_stiffness,
)
from openfemconex.shear_tab_project import ShearTab
from openfemconex.verdict import unconverged

__all__ = ["SeatModel", "bolt_shears", "bolt_tensions", "build_model", "connection_forces",
           "fem_checks", "read_result", "tension_rupture", "workable_gage", "write_inp"]

INCH = 25.4
BEAM_BOLT_NODES = 4
"""Extra nodes of each bolt through a flange: angle ref, angle rot, flange ref, flange
rot."""
_GAGES = ((8.0, 4.5), (7.0, 4.0), (6.0, 3.5), (5.0, 3.0), (4.0, 2.5), (3.5, 2.0),
          (3.0, 1.75), (2.5, 1.375), (2.0, 1.125))
"""Usual gage of an angle leg (leg, gage) [in], the workable gages of the Manual
Part 1 tables (numbers only)."""
TOP_ANGLE_STEEL = "ASTM A36"
"""Steel of the top angle (the standard detail does not name one)."""


def workable_gage(leg: float) -> float:
    """Usual gage of a leg of ``leg`` [mm]: heel to the bolt line [mm]."""
    for size, gage in _GAGES:
        if leg >= (size - 0.25) * INCH:
            return gage * INCH
    return 0.55 * leg


@dataclass
class SeatModel(FaceModel):
    """The face model of the seat angle and the top angle, plus the bearing of the
    flanges on them and the bolts through the flanges."""

    top_cells: np.ndarray = field(default_factory=lambda: np.zeros((0, 8), dtype=int))
    """Connectivity of the top angle hexahedra."""
    top_steel: Steel | None = None
    seat_bolts: int = 0
    """Bolts to the support of the seat (the first of ``bolt_yz``; the top angle's
    follow)."""
    contacts: list = field(default_factory=list)
    """(beam node, angle node, area, sign): the flange presses on the angle when it
    moves along sign·z (−1 bottom flange on the seat, +1 top flange on the top angle)."""
    tied_face: np.ndarray | None = None
    """Welded legs: mask over ``face_nodes`` of the nodes tied to the support."""
    flange_ties: list = field(default_factory=list)
    """Welded top angle: (angle node, flange node) tied along the toe of its leg."""
    beam_bolt_xy: list = field(default_factory=list)
    """Bolts through the flanges: (x, y, z of the joint)."""
    beam_bolt_holes: list = field(default_factory=list)
    """(angle patch, flange patch) of each bolt through a flange."""
    beam_bolt_r: list = field(default_factory=list)
    """Nominal shear (or bearing) strength of each bolt through a flange [N]."""
    beam_bolt_first: int = 0
    """Id of the first extra node of the bolts through the flanges."""
    beam_bolt_k: float = 0.0
    beam_bolt_kz: float = 0.0
    contact_k: float = 0.0
    """Stiffness of a closed flange contact per unit area [N/mm³]."""

    def beam_bolt_ids(self, k: int) -> list[int]:
        first = self.beam_bolt_first + BEAM_BOLT_NODES * k
        return list(range(first, first + BEAM_BOLT_NODES))

    def alive(self) -> set[int]:
        return super().alive() | set(np.unique(self.top_cells).tolist())

    def hole_parts(self) -> dict[str, np.ndarray]:
        return super().hole_parts() | {"top_cells": self.top_cells}

    def hole_lists(self) -> list[tuple[list, list]]:
        """Those of the face, where the top angle is a part of its own, and the bolts through the
        flanges."""
        (face, places), *others = super().hole_lists()
        places = [("top_cells" if k >= self.seat_bolts else part, point, axis)
                  for k, (part, point, axis) in enumerate(places)]
        lists = [(face, places), *others]
        for (x, y, z), pair in zip(self.beam_bolt_xy, self.beam_bolt_holes, strict=True):
            angle = "plate" if z < 0 else "top_cells"
            lists.append((pair, [(angle, (x, y, z), 2), ("beam", (x, y, z), 2)]))
        return lists

    # ------------------------------------------------------------------ deck hooks
    def write_extra_elements(self, f, eid: int, grounds: np.ndarray) -> int:
        if len(self.top_cells):
            f.write("*ELEMENT, TYPE=C3D8I, ELSET=TOPANGLE\n")
            for c in self.top_cells:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
        for k, (sign, area, pairs) in enumerate(self._contact_groups()):
            f.write(f"*ELEMENT, TYPE=GAPUNI, ELSET=SEATC{k + 1}\n")
            for a, b in pairs:
                eid += 1
                f.write(f"{eid}, {a}, {b}\n")
        bolts = [self.beam_bolt_ids(k) for k in range(len(self.beam_bolt_xy))]
        for name in ("BBX", "BBY", "BBZ"):
            if bolts:
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET={name}\n")
            for ids in bolts:
                eid += 1
                f.write(f"{eid}, {ids[0]}, {ids[2]}\n")
        for point, under, ids in zip(self.beam_bolt_xy, self.beam_bolt_holes, bolts, strict=True):
            for steel, ref in zip(under, (ids[0], ids[2]), strict=True):
                follow(f, self.nodes, [steel], [(ref, point)])
        ties = []
        if self.tied_face is not None and self.tied_face.any():
            ties += [(int(a), int(g)) for a, g, t in
                     zip(self.face_nodes, grounds, self.tied_face) if t]
        ties += [(int(a), int(b)) for a, b in self.flange_ties]
        alive = self.alive() | set(range(self.mesh_nodes + 1, len(self.nodes) + 1))
        ties = [p for p in ties if alive.issuperset(p)]
        if ties:  # the welds: the leg moves with the support (or the flange)
            f.write("*EQUATION\n")
            for a, b in ties:
                for dof in (1, 2, 3):
                    f.write(f"2\n{a}, {dof}, 1.0, {b}, {dof}, -1.0\n")
        if bolts:
            f.write("*NSET, NSET=BBOLT\n" + ",\n".join(f"{i[0]}, {i[2]}" for i in bolts)
                    + "\n")
        return eid

    def write_extra_sections(self, f, rotation: float | None, method: Method) -> None:
        from openfemconex.inp import _material

        if len(self.top_cells):
            s = self.top_steel or self.plate_steel
            _material(f, "TOPSTEEL", s.E, s.nu, s.plastic_curve())
            f.write("*SOLID SECTION, ELSET=TOPANGLE, MATERIAL=TOPSTEEL\n\n")
        for k, (_, area, _) in enumerate(self._contact_groups()):
            kc = self.contact_k * area
            f.write(f"*GAP, ELSET=SEATC{k + 1}\n0.0, {self._direction(k)}, , {kc:.6e}, "
                    f"{kc * SMOOTH:.6e}\n")
        if self.beam_bolt_xy:
            for name, dof, k in (("BBX", 1, self.beam_bolt_k), ("BBY", 2, self.beam_bolt_k),
                                 ("BBZ", 3, self.beam_bolt_kz)):
                f.write(f"*SPRING, ELSET={name}\n{dof}, {dof}\n{k:.6e}\n")

    def extra_prints(self) -> str:
        return "*NODE PRINT, NSET=BBOLT\nU\n" if self.beam_bolt_xy else ""

    def extra_results(self, dat: dict, peeq: np.ndarray, method: Method) -> dict:
        top = (float(peeq[self.top_cells - 1].mean(axis=1).max()) if len(self.top_cells)
               else 0.0)
        return {"top_peeq": top,
                "beam_bolts": beam_bolt_forces(dat.get("displacements/BBOLT", {}), self)}

    def _contact_groups(self) -> list[tuple[int, float, list[tuple[int, int]]]]:
        groups: dict[tuple[int, float], list[tuple[int, int]]] = {}
        alive = self.alive()
        for a, b, area, sign in self.contacts:
            if a not in alive or b not in alive:
                continue  # in the hole of a bolt
            groups.setdefault((int(sign), round(float(area), 3)), []).append((int(a), int(b)))
        return [(s, a, pairs) for (s, a), pairs in sorted(groups.items())]

    def _direction(self, k: int) -> str:
        sign = self._contact_groups()[k][0]
        return f"0, 0, {sign}"


def beam_bolt_forces(u: dict, m: SeatModel) -> list[tuple[float, float]]:
    """(shear, tension) of each bolt through a flange [N], from the springs between the
    angle patch and the flange patch."""
    out = []
    zero = (0.0, 0.0, 0.0)
    for k in range(len(m.beam_bolt_xy)):
        ids = m.beam_bolt_ids(k)
        a, b = u.get(ids[0], zero), u.get(ids[2], zero)
        shear = m.beam_bolt_k * math.hypot(b[0] - a[0], b[1] - a[1])
        # tension when the flange pulls away from the angle: up off the seat, down
        # from the top angle
        sign = 1.0 if m.beam_bolt_xy[k][2] < -EPS else -1.0
        out.append((shear, max(m.beam_bolt_kz * sign * (b[2] - a[2]), 0.0)))
    return out


def write_inp(path: str | Path, m: SeatModel, loads: FemLoads, **kwargs) -> Path:
    return _face_inp(path, m, loads, **kwargs)


def read_result(base: Path, m: SeatModel, run, method: Method = Method.LRFD) -> FaceResult:
    return _face_result(base, m, run, method)


# ------------------------------------------------------------------------- the mesh
def _r_bolt(st: ShearTab, t: float, Fu: float) -> float:
    """Nominal strength of one bolt to the support through a leg ``t`` thick: shear,
    or bearing on the leg or on the support (AISC 360-22 J3.7, J3.11a)."""
    b = st.bolt
    p = st.plate
    k = 2.4 if getattr(p, "deformation_considered", True) else 3.0
    return min(b.Fnv * b.area, k * b.diameter * t * Fu,
               k * b.diameter * p.support_t * p.support_Fu)


def _flange_gage(st: ShearTab, length: float) -> float:
    """Gage of the two bolts through the bottom flange and the seat: the workable
    gage of the beam flange, within the seat length less two edge distances."""
    row = aisc_shapes().get(st.beam.name)
    wg = (row.properties.get("WGi") or 0.0) if row is not None else 0.0
    g = wg or st.beam.bf - 2.5 * INCH
    return max(min(g, length - 2.5 * INCH), 2.5 * INCH)


def _area(xs: list[float], ys: list[float], x: float, y: float) -> float:
    """Tributary area of the grid node (x, y) over the lines ``xs`` and ``ys``."""
    def half(lines: list[float], v: float) -> float:
        i = int(np.argmin([abs(v - w) for w in lines]))
        lo = (lines[i] - lines[i - 1]) / 2 if i > 0 else 0.0
        hi = (lines[i + 1] - lines[i]) / 2 if i < len(lines) - 1 else 0.0
        return lo + hi

    return half(xs, x) * half(ys, y)


def _tributary_yz(c: np.ndarray, ys: list[float], zs: list[float]) -> np.ndarray:
    return np.array([_area(ys, zs, y, z) for _, y, z in c])


def _surface(ids: dict, z: float) -> dict[float, list[tuple[float, int]]]:
    """Nodes of a grid on the plane z, by x: [(y, id)]."""
    out: dict[float, list[tuple[float, int]]] = {}
    for (x, y, zz), nid in ids.items():
        if abs(zz - z) < EPS:
            out.setdefault(x, []).append((y, nid))
    return out


def _partner(surface: dict, x: float, y: float, snap: float) -> int:
    """Node of ``surface`` at x nearest to y, none farther than ``snap``; 0 if none."""
    row = surface.get(x)
    if not row:
        return 0
    yy, nid = min(row, key=lambda p: abs(p[0] - y))
    return nid if abs(yy - y) <= snap + EPS else 0


def _within(lines, lo: float, hi: float) -> list[float]:
    return [v for v in lines if lo - EPS <= v <= hi + EPS]


@dataclass
class _Part:
    """The seat of one configuration: what the beam bears on and how it holds on the
    support (z = 0 at the top of the beam, x from the support face)."""

    reach: float
    """Seat under the beam along x (outstanding leg, stiffener width W) [mm]."""
    half: float
    """Half the width across (y) the bottom flange bears on [mm]."""
    grid_half: float
    """Half the width across of the whole seat [mm]."""
    t_bear: float
    """Thickness of the part under the flange (seat leg, seat plate) [mm]."""
    bottom: float
    """Lowest z of the seat [mm]."""
    pts: list
    """Bolts to the support (y, z down)."""
    t_face: float
    """Thickness of the part the bolts to the support go through [mm]."""
    steel: Steel
    weld: str
    """``ends`` (welded seat angle), ``all`` (welded stiffened seat) or ``""``."""
    beam_x: float
    """x of the bolts through the bottom flange [mm]."""
    lines: tuple[list, list, list]
    """Grid lines the seat needs (x, y, z), besides those of the beam."""
    keep: object
    """keep(cx, cy, cz): whether the cell centred there is steel."""


def _angle_part(st: ShearTab, db: float, r: float) -> _Part:
    """Unstiffened seat angle: vertical leg on the face, outstanding leg under the beam."""
    sa, d = st.plate, st.beam.d
    t = sa.thickness
    osl, vl = st.legs
    L = sa.length
    pts = st.support_bolt_points()
    x_b = min(max(workable_gage(osl), st.setback + 1.5 * db), osl - 1.25 * db)
    return _Part(
        osl, L / 2, L / 2, t, -d - vl, pts, t, Steel(sa.Fy, sa.angle_Fu),
        "ends" if sa.support_weld > 0 else "", x_b,
        ([t / 2, t], [y + f * r for y, _ in pts for f in (-1, 0, 1)],
         [-d - t / 2, -d - t] + [-z + f * r for _, z in pts for f in (-1, 0, 1)]),
        lambda cx, cy, cz: cx < t or cz > -d - t)


def _stiffener_Fu(ss) -> float:
    return ss.stiffener_Fu or 1.3 * ss.stiffener_Fy


def _plate_part(st: ShearTab, db: float, r: float) -> _Part:
    """Welded stiffened seat: the seat plate on a stiffener plate (centred under the
    beam web), both welded to the support all along the face."""
    ss, d = st.plate, st.beam.d
    W, ln, ts = ss.width, ss.length, ss.thickness
    tsp = ss.seat_plate_thickness
    bsp = seat_plate_width(ss)
    x_b = ss.beam_bolts or W / 2
    return _Part(
        W, bsp / 2, bsp / 2, tsp, -d - ln, [], ts, Steel(ss.stiffener_Fy, _stiffener_Fu(ss)),
        "all", x_b, ([], [-ts / 2, 0.0, ts / 2], [-d - tsp / 2, -d - tsp]),
        lambda cx, cy, cz: (cz > -d - tsp and abs(cy) < bsp / 2) or abs(cy) < ts / 2)


def _angles_part(st: ShearTab, db: float, r: float) -> _Part:
    """Bolted stiffened seat: the seat plate on two angles back to back, their
    outstanding legs the stiffener, their other legs bolted to the support."""
    ss, d = st.plate, st.beam.d
    W, ln, t = ss.width, ss.length, ss.thickness
    leg = ss.angle_leg
    tsp = ss.seat_plate_thickness
    bsp = seat_plate_width(ss)
    top = -d - tsp
    pts = st.support_bolt_points()
    x_b = ss.beam_bolts or W / 2

    def keep(cx: float, cy: float, cz: float) -> bool:
        if cz > top:  # seat plate
            return abs(cy) < bsp / 2
        return abs(cy) < t or (cx < t and abs(cy) < leg)

    return _Part(
        W, bsp / 2, max(bsp / 2, leg), tsp, top - ln, pts, t,
        Steel(ss.stiffener_Fy, _stiffener_Fu(ss)), "", x_b,
        ([t / 2, t], [-t, 0.0, t, -leg, leg, -bsp / 2, bsp / 2]
         + [y + f * r for y, _ in pts for f in (-1, 0, 1)],
         [-d - tsp / 2, top] + [-z + f * r for _, z in pts for f in (-1, 0, 1)]),
        keep)


def build_model(st: ShearTab, size: float | None = None, fast: bool = False) -> SeatModel:
    """Hexahedra of the beam to midspan, the seat and the top angle (and the
    support), with the contacts, the bolts and the welds (see the module)."""
    sa, b = st.plate, st.beam
    d, tf = b.d, b.tf
    bolt = st.bolt
    db = bolt.diameter
    h = size or max(hole_diameter(db) / 3.0, 5.0)
    if fast:
        h *= 1.6
    r = hole_diameter(db) / 2
    tol = r + EDGE
    part = {"seated": _angle_part, "stiffened_seat": _plate_part,
            "bolted_stiffened_seat": _angles_part}[st.configuration](st, db, r)
    reach, half = part.reach, part.half
    t, pts = part.t_bear, part.pts
    welded_top = st.configuration == "stiffened_seat" or part.weld == "ends"
    ta, la, lta = sa.top_angle_thickness, sa.top_angle_leg, sa.top_angle_length
    g_top = workable_gage(la)
    n_top = 0 if welded_top else max(int(sa.top_angle_bolts), 1)
    top_y = [-lta / 2 + (i + 0.5) * lta / n_top for i in range(n_top)]
    gb = _flange_gage(st, 2 * half)
    x_bb = part.beam_x
    top_pts = [(y, -g_top) for y in top_y]
    span = st.span if st.span > 0 else 24 * d
    x_mid = max(span / 2, reach + 3 * d)
    nodes: list = []
    # ---------------------------------------------------------------- the beam, with
    # the lines of the seat and of the top angle across its flanges
    near_x = [reach, la, x_bb - r, x_bb, x_bb + r]
    if n_top:
        near_x += [g_top - r, g_top, g_top + r]
    near_y = [-half, half, -lta / 2, lta / 2] + [s * gb / 2 + f * r for s in (-1, 1)
                                                 for f in (-1, 0, 1)]
    near_y += [y + f * r for y in top_y for f in (-1, 0, 1)]
    beam, xb, _ = _beam_grid(st, nodes, h, max(reach, la), st.setback, near_x, [], x_mid,
                             near_y=near_y)
    bc = np.array(nodes, dtype=float)
    yb = sorted({round(float(v), 4) for v in bc[np.abs(bc[:, 2] + d) < EPS, 1]})
    # ---------------------------------------------------------------- the seat
    seat = _Grid(nodes, len(nodes) + 1)
    lx, ly, lz = part.lines
    gh = part.grid_half
    sx = _lines([*lx, *_within(xb, st.setback, reach)], 0.0, reach, h)
    sy = _lines([*_within(yb, -half, half), *ly], -gh, gh, h)
    sz = _lines(lz, part.bottom, -d, h)
    seat.fill(sx, sy, sz, part.keep)
    # ---------------------------------------------------------------- the top angle
    top = _Grid(nodes, len(nodes) + 1)
    tx = _lines([ta / 2, ta, *_within(xb, st.setback, la)], 0.0, la, h)
    ty = _lines([*_within(yb, -lta / 2, lta / 2)] + [y + f * r for y in top_y
                                                     for f in (-1, 0, 1)], -lta / 2, lta / 2, h)
    tz = _lines([ta / 2, ta] + ([g_top - r, g_top, g_top + r] if n_top else []), 0.0, la, h)
    top.fill(tx, ty, tz, lambda cx, cy, cz: cx < ta or cz < ta)
    sup = (build_support(st, nodes, sorted(set(sy) | set(ty)), sorted(set(sz) | set(tz)), h)
           if uses_real_support(st) else None)
    coords = np.array(nodes, dtype=float)
    seat_ids = np.array(sorted(seat.ids.values()))
    top_ids = np.array(sorted(top.ids.values()))
    cs, ct = coords[seat_ids - 1], coords[top_ids - 1]
    face_s = seat_ids[np.abs(cs[:, 0]) < EPS]
    face_t = top_ids[np.abs(ct[:, 0]) < EPS]
    face = np.concatenate([face_s, face_t])
    areas = np.concatenate([_tributary_yz(coords[face_s - 1], sy, sz),
                            _tributary_yz(coords[face_t - 1], ty, tz)])
    tied = np.zeros(len(face), dtype=bool)
    if part.weld == "ends":  # fillet welds along both ends of the vertical leg
        tied[:len(face_s)] = np.abs(np.abs(coords[face_s - 1, 1]) - half) < EPS
    elif part.weld == "all":  # stiffener and seat plate welded to the support
        tied[:len(face_s)] = True
    flange_ties = []
    if welded_top:  # along the toe of each leg of the top angle
        tied[len(face_s):] = np.abs(coords[face_t - 1, 2] - la) < EPS
        for key, nid in top.ids.items():
            if abs(key[0] - la) < EPS and abs(key[2]) < EPS and key in beam.ids:
                flange_ties.append((nid, beam.ids[key]))
    tf_ = part.t_face
    holes = [seat_ids[(cs[:, 0] <= tf_ + EPS) & (np.abs(cs[:, 1] - y) <= tol)
                      & (np.abs(cs[:, 2] + z) <= tol)] for y, z in pts]
    holes += [top_ids[(ct[:, 0] <= ta + EPS) & (np.abs(ct[:, 1] - y) <= tol)
                      & (np.abs(ct[:, 2] + z) <= tol)] for y, z in top_pts]
    # ---------------------------------------------------------------- the flanges bear
    # on the seat and the top angle: node to node at the same place
    tied_flange = {b_ for _, b_ in flange_ties}
    contacts = []
    # where the edge of the seat falls a hair inside the edge of the flange, the beam
    # keeps only its edge line (shear_tab_fem._beam_grid): that line bears on the edge
    # of the seat
    snap = 0.1 * (b.bf - b.tw) / 6 + EPS
    xs_c, ys_c = _within(xb, st.setback, reach), _within(yb, -half - snap, half + snap)
    xs_t, ys_t = _within(xb, st.setback, la), _within(yb, -lta / 2 - snap, lta / 2 + snap)
    on_seat = _surface(seat.ids, -d)
    on_top = _surface(top.ids, 0.0)
    for key, nid in beam.ids.items():
        x, y, z = key
        if abs(z + d) < EPS and x <= reach + EPS and abs(y) <= half + snap:
            other = _partner(on_seat, x, y, snap)
            if other:
                contacts.append((nid, other, _area(xs_c, ys_c, x, y), -1))
        elif (abs(z) < EPS and x <= la + EPS and abs(y) <= lta / 2 + snap
              and nid not in tied_flange):
            other = _partner(on_top, x, y, snap)
            if other:
                contacts.append((nid, other, _area(xs_t, ys_t, x, y), 1))
    # ---------------------------------------------------------------- bolts through the
    # flanges: two through the seat, those of the top angle (a bolted one)
    bb_xyz = [(x_bb, s * gb / 2, -d) for s in (-1, 1)]
    bb_xyz += [(g_top, y, 0.0) for y in top_y]
    beam_ids = np.array(sorted(beam.ids.values()))
    cb = coords[beam_ids - 1]
    bb_holes = []
    for x, y, z in bb_xyz:
        near = (np.abs(cb[:, 0] - x) <= tol) & (np.abs(cb[:, 1] - y) <= tol)
        if z < 0:  # bottom flange and the part under it
            fl = beam_ids[near & (cb[:, 2] <= -d + tf + EPS)]
            an = seat_ids[(np.abs(cs[:, 0] - x) <= tol) & (np.abs(cs[:, 1] - y) <= tol)
                          & (cs[:, 2] >= -d - t - EPS)]
        else:
            fl = beam_ids[near & (cb[:, 2] >= -tf - EPS)]
            an = top_ids[(np.abs(ct[:, 0] - x) <= tol) & (np.abs(ct[:, 1] - y) <= tol)
                         & (ct[:, 2] <= ta + EPS)]
        bb_holes.append([an, fl])
    k_bear = 2.4
    r_seat = _r_bolt(st, tf_, part.steel.Fu)
    top_steel = STEELS[TOP_ANGLE_STEEL]
    r_top = _r_bolt(st, ta, top_steel.Fu)
    shear = bolt.Fnv * bolt.area
    bb_r = [min(shear, k_bear * db * min(t, tf) * min(part.steel.Fu, b.material.Fu))] * 2
    bb_r += [min(shear, k_bear * db * min(ta, tf) * min(top_steel.Fu, b.material.Fu))] * \
        len(top_y)
    bs = _beam_sets(st, coords, beam, xb, max(reach, la), x_mid)
    mesh_n = len(coords)
    all_pts = list(pts) + top_pts
    extra = [coords[face - 1], *_support_bolt_nodes(pts),
             *_support_bolt_nodes(top_pts)]
    rot = _support_rot_nodes(sup, all_pts) if all_pts else []
    n_extra = sum(len(e) for e in extra) + sum(len(e) for e in rot)
    bb_nodes = [np.array([(x, y, z)] * BEAM_BOLT_NODES) for x, y, z in bb_xyz]
    coords = np.vstack([coords, *extra, *rot, *bb_nodes])
    z_top, z_bot = la, part.bottom
    m = SeatModel(
        coords, np.array(seat.cells, dtype=int), np.array(beam.cells, dtype=int),
        np.array([], dtype=int), bs.top_faces, bs.mid, holes, [], [],
        r_seat if pts else r_top, (bs.top, bs.bottom), bs.arm, span,
        part.steel, Steel(b.material.Fy, b.material.Fu),
        z_top - z_bot, (z_top + z_bot) / 2, 0.0, bs.flange_end, bs.x_end,
        face_nodes=face, face_areas=areas, mesh_nodes=mesh_n, bolt_yz=all_pts,
        bolt_d=db, bolt_Fnt=bolt.material.Fnt, bolt_Fnv=bolt.Fnv, grip=tf_ + sa.support_t,
        thickness=t, bolt_r=[r_seat] * len(pts) + [r_top] * len(top_pts),
        top_cells=np.array(top.cells, dtype=int),
        top_steel=Steel(top_steel.Fy, top_steel.Fu), seat_bolts=len(pts),
        contacts=contacts, tied_face=tied, flange_ties=flange_ties,
        beam_bolt_xy=bb_xyz, beam_bolt_holes=bb_holes, beam_bolt_r=bb_r,
        beam_bolt_first=mesh_n + n_extra + 1,
        beam_bolt_k=bolt_stiffness(shear),
        beam_bolt_kz=E_STEEL * bolt.area / (t + tf),
        contact_k=CONTACT * E_STEEL / t)
    return _with_support(m, sup, r)


# ------------------------------------------------------------------------- checks
def _deformation_check(res: FaceResult, m: SeatModel, ed: Edition, combo: str,
                       method: Method, picks: range, key: str) -> CheckResult:
    """The most deformed bolt of ``picks`` against Δ_max = 0.34 in (the Part 7 law
    with the available strength of that bolt)."""
    worst = max(picks, key=lambda i: res.bolt_deformations[i])
    c = _calc(method, combo)
    rn = c.step(r"R_{ult}", r"\min(F_{nv}A_b,\ k\,d\,t\,F_u)", m.r_of(worst), Kind.FORCE,
                f"{ed.aisc} J3.7, J3.11")
    c.available(rn, BOLT_RESISTANCE, Kind.FORCE, f"{ed.aisc} J3.7", "R_{ult}")
    c.step("r_u", r"\phi R_{ult}(1 - e^{-10\Delta})^{0.55}", res.bolt_forces[worst],
           Kind.FORCE, "AISC Manual Parte 7")
    delta = c.step(r"\Delta", r"\text{FEM}", res.bolt_deformations[worst], Kind.LENGTH, "FEM")
    cap = c.step(r"\Delta_{max}", "0.34 in", DELTA_MAX, Kind.LENGTH, "AISC Manual Parte 7")
    return c.result(key, f"{ed.aisc} J3.7, J3.11; AISC Manual Parte 7; FEM", delta, cap,
                    Kind.LENGTH)


def _tension(res: FaceResult, m: SeatModel, ed: Edition, combo: str, method: Method,
             picks: range, key: str) -> CheckResult:
    """The bolt of ``picks`` with the largest tension (prying of the leg included, from
    the contact of the face), with its shear: AISC 360-22 J3.8."""
    tensions = res.bolt_tensions or [0.0] * len(res.bolt_forces)
    k = max(picks, key=lambda i: tensions[i])
    r = rod_combined(tensions[k], res.bolt_forces[k], m.bolt_d, m.bolt_Fnt, m.bolt_Fnv, 0.0,
                     ed, method, combo)
    return r.model_copy(update={"id": key, "text_id": f"check.{key}",
                                "clause": r.clause.split(";")[0] + "; FEM"})


def _beam_bolt_check(res: FaceResult, m: SeatModel, ed: Edition, combo: str,
                     method: Method) -> CheckResult:
    """The bolt through a flange with the largest shear against its available
    strength (shear, or bearing on the flange or the angle, 2.4 d t F_u)."""
    forces = (res.extra or {}).get("beam_bolts") or [(0.0, 0.0)] * len(m.beam_bolt_xy)
    k = max(range(len(forces)), key=lambda i: forces[i][0] / m.beam_bolt_r[i])
    c = _calc(method, combo)
    rn = c.step("R_n", r"\min(F_{nv}A_b,\ 2.4\,d\,t\,F_u)", m.beam_bolt_r[k], Kind.FORCE,
                f"{ed.aisc} J3.7, J3.11")
    cap = c.available(rn, BOLT_RESISTANCE, Kind.FORCE, f"{ed.aisc} J3.7", "R_n")
    c.step("T", r"\text{FEM}", forces[k][1], Kind.FORCE, "FEM")
    v = c.step("V", r"\text{FEM}", forces[k][0], Kind.FORCE, "FEM")
    return c.result("shear_tab.fem_beam_bolts", f"{ed.aisc} J3.7, J3.11; FEM", v, cap,
                    Kind.FORCE)


def fem_checks(st: ShearTab, res: FaceResult, m: SeatModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    """Bolts to the support (deformation and tension; the top angle's apart), bolts
    through the flanges, plastic strain of the seat, the top angle, the beam and the
    support. Every one enters the verdict with the analytic checks."""
    label = f"{combo} · FEM"
    ns, nb = m.seat_bolts, len(m.bolt_yz)
    out = []
    if ns:
        out += [_deformation_check(res, m, ed, label, method, range(ns), "shear_tab.fem_bolt"),
                _tension(res, m, ed, label, method, range(ns), "shear_tab.fem_bolt_tension")]
    if nb > ns:
        out += [_deformation_check(res, m, ed, label, method, range(ns, nb),
                                   "shear_tab.fem_top_angle_bolt"),
                _tension(res, m, ed, label, method, range(ns, nb),
                         "shear_tab.fem_top_angle_bolt_tension")]
    if m.beam_bolt_xy:
        out.append(_beam_bolt_check(res, m, ed, label, method))
    extra = res.extra or {}
    out += [_strain("shear_tab.fem_seat_strain", res.plate_peeq, strain_limit, label),
            _strain("shear_tab.fem_top_angle_strain", extra.get("top_peeq", 0.0),
                    strain_limit, label),
            _strain("shear_tab.fem_beam_strain", res.beam_peeq, strain_limit, label)]
    if m.real_support:
        out.append(_strain("shear_tab.fem_support_strain", res.support_peeq, strain_limit,
                           label))
    if not res.converged:
        out.append(unconverged("shear_tab.fem_converged", res.fraction, label, method))
    return out
