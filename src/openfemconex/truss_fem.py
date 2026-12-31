# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the truss support on an HSS or W column.

The model follows the load path of the analytic design (``openconex.connections.truss
.support``), with nothing but the joint in it:

* the **column**: the four walls of the HSS, one hexahedron (C3D8I) through the wall,
  from one column width below the column plate to one above it. Past a quarter of a
  width beyond the plate the column stays elastic: the model is about the joint, not
  about the column away from it (the column is checked with the frame). The bottom
  end is fixed; the top end is guided (it may only move along the column, where the
  axial force P_c of the combination is applied);
* the **column plate**, against the near wall of the HSS: it bears on the wall
  (node-to-surface contact, linear penalty, no friction) and is
  welded to the two corners of the HSS (the flare-bevel groove welds, as stiff
  springs);
* the **stiffeners**: horizontal triangles between the overhang of the column plate and
  the sidewalls of the HSS, welded to both (stiff springs on the two legs). A triangle
  on the tensor grid is a staircase of hexahedra;
* the **truss plate**, against the column plate (the same contact), and
  the **bolts**: each bolt joins the steel of the two plates under the head and under
  the nut, around its real holes (:mod:`.holes`), by a spring along the bolt that only works in
  (E A_b / grip, snug tight as in the strength models of AISC Manual Part 9: the bolt
  tension includes prying; where the plates are pressed together the contact, far
  stiffer, carries the compression) and two linear springs across it (the first
  stiffness of the Part 7 law of a bolt in shear);
* the **truss members**: each one is a rigid body over its weld footprint on the front
  face of the truss plate, loaded at its work point with the forces of the combination
  (the same point and the same forces as the resultant of the analytic design).

On a **W column** the truss plate bears on the near flange and the bolts go through
it: the flanges and the web are one body (one hexahedron through each), with no column
plate, stiffeners or column welds; the rest is the same.

Axes (those of ``tr_scene``): the faying surface of the two plates is the plane
x = 0, the column behind it (x < 0) and the truss in front (x > 0); z up from the
bolt-group centroid, y across. Units: N, mm.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.connections.truss.support import TrussSupport
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import BOLTS
from openconex.units import Kind

from openfemconex.checks import CURRENT, Edition, _calc, fillet_weld_line
from openfemconex.holes import EDGE, Hole, follow, hole_diameter, live_pairs, open_holes, reindex
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_tab_fem import (
    CONTACT_TENSION,
    STRAIN_LIMIT,
    _graded,
    _Grid,
    _lines,
    _strain,
    bolt_stiffness,
    design_strength,
)
from openfemconex.tr_scene import stiffener_levels
from openfemconex.verdict import unconverged

__all__ = ["CURVE", "FemLoads", "FemResult", "FemSide", "TrussCurve", "TrussFemModel",
           "build_model", "curve_blocks", "curve_figure", "fem_checks", "fem_loads",
           "governing_combination", "moment_rotation", "solve_combination", "write_inp",
           "write_vtu"]

EPS = 1e-3
COLUMN, COLUMN_PLATE, TRUSS_PLATE, STIFFENERS = 1, 2, 3, 4
"""Part numbers (cell data ``part`` of the .vtu)."""
PART_NAMES = {COLUMN: "columna", COLUMN_PLATE: "placa de columna",
              TRUSS_PLATE: "placa de armadura", STIFFENERS: "atiezadores"}
CONTACT_STIFFNESS = 1 / 20
"""Penalty slope of the contacts, times E per mm (0.05 mm of overclosure at 500 MPa,
as in the end-plate model)."""
CONTACT_STAGES = (0.5, 0.1, CONTACT_TENSION)
"""σ∞ of the contacts of an HSS column, step by step [MPa]. Its large plates bear on each
other and on the wall, and with the last value from the start CalculiX needs dozens of
tiny increments. The loads go in with the first one, and the next steps lower it with the
loads in place."""
TIE_STIFFNESS = 20.0
"""Stiffness of the springs of a weld, in each direction, times E·h."""
REACH = 1.0
"""Column modelled beyond each end of the column plate, in column widths."""
NEAR = 0.25
"""The column stays elastic past this many widths beyond the column plate."""


@dataclass
class Bolt:
    y: float
    z: float
    column: np.ndarray
    """Nodes under the head in the column plate."""
    truss: np.ndarray
    """Nodes under the head in the truss plate."""
    k_axial: float
    """E A_b / grip [N/mm]."""
    r_ult: float
    """Nominal strength of the bolt in shear [N]: its shear plane or bearing."""


@dataclass
class MemberLoad:
    role: str
    point: tuple[float, float, float]
    """Work point, where the forces are applied."""
    nodes: np.ndarray
    """Nodes of the weld footprint on the front face of the truss plate."""


@dataclass
class WeldLine:
    """A weld of the model: node pairs joined by stiff springs (the first node on the
    welded part, the second on the part it is welded to)."""

    kind: str
    """``corner`` (column plate to the HSS corner), ``stiffener_plate`` or
    ``stiffener_wall``."""
    label: str
    pairs: list[tuple[int, int]]
    length: float
    size: float
    FEXX: float
    axis: int
    """Direction of the weld line (0 x, 1 y, 2 z)."""
    fillets: int = 2


@dataclass
class TrussFemModel:
    """Mesh, sets and data of the CalculiX model of one truss support."""

    nodes: np.ndarray
    column: np.ndarray
    """Connectivity (one-based node ids) of the HSS hexahedra."""
    elastic: np.ndarray
    """Mask over ``column``: the cells kept elastic, far from the plates."""
    column_plate: np.ndarray
    truss_plate: np.ndarray
    stiffeners: np.ndarray
    bolts: list[Bolt]
    members: list[MemberLoad]
    plate_contact: list[tuple[int, int]]
    """(column plate, truss plate) node pairs on the faying surface (to measure its
    opening)."""
    surfaces: dict
    """Faces of the contacts: name -> (body, cell indices, face number of C3D8):
    ``CPFRONT``/``TPBACK`` (faying surface) and ``WALL``/``CPBACK`` (column plate on
    the HSS)."""
    welds: list[WeldLine]
    bottom: np.ndarray
    top: np.ndarray
    size: float
    column_steel: Steel
    column_plate_steel: Steel
    truss_plate_steel: Steel
    stiffener_steel: Steel
    z_ends: tuple[float, float]

    @property
    def ties(self) -> list[tuple[int, int]]:
        return [p for w in self.welds for p in w.pairs]


def _ids(grid: _Grid) -> np.ndarray:
    return np.array(sorted(grid.ids.values()), dtype=int)


def _steel(Fy: float, Fu: float) -> Steel:
    return Steel(Fy=Fy, Fu=Fu)


_hole = hole_diameter


def build_model(conn: TrussSupport, geometry: list, size: float | None = None,
                fast: bool = False) -> TrussFemModel:
    """Hexahedra of the column, the two plates and the stiffeners on one set of grid
    lines (so that the faces in contact and the welded edges share coordinates), the
    bolts, the member footprints, the welds and the two ends of the column.
    ``geometry``: ``truss_project.member_geometry`` (depth and width of each member)."""
    if conn.is_w:
        return _build_w_model(conn, geometry, size, fast)
    col, cp, tp, lay = conn.column, conn.column_plate, conn.truss_plate, conn.bolts
    st = col.stiffener
    d = lay.bolt.diameter
    # about 1.5 bolt diameters (the plates are 0.5 to 1.5 m wide and twice as tall: a finer
    # mesh is slow and changes the bolt forces little); never below 0.6 d, the hole
    # patches need a few nodes across
    h = max(size or min(max(1.5 * d, 25.0), 50.0), 0.6 * d)
    if fast:
        h *= 1.6
    r = _hole(d) / 2
    B, H, t = col.B, col.H, col.t
    xc = -cp.thickness  # back face of the column plate = outer face of the near wall
    z0 = -max(cp.bottom, tp.bottom)
    z1 = max(cp.top, tp.top)
    reach = REACH * max(B, H)
    ze0, ze1 = z0 - reach, z1 + reach
    bolts_yz = [(y, z) for z in lay.row_z() for y in (lay.column_y() if lay.columns > 1
                                                       else [0.0])]
    levels = stiffener_levels(conn) if st is not None else []
    ts = st.thickness if st is not None else 0.0

    # ------------------------------------------------------------- grid lines
    ykeys = [0.0, cp.width / 2, -cp.width / 2, tp.width / 2, -tp.width / 2, B / 2, -B / 2,
             B / 2 - t, -B / 2 + t]
    ykeys += [y + f * r for y, _ in bolts_yz for f in (-1, 0, 1)]
    if st is not None:
        ykeys += [s * (B / 2 + st.plate_leg) for s in (1, -1)]
    for g in geometry:
        ykeys += [g.width / 2, -g.width / 2]
    wide = max(cp.width, tp.width, B) / 2
    ys = _lines(ykeys, -wide, wide, h)
    zkeys = [-cp.bottom, cp.top, -tp.bottom, tp.top]
    zkeys += [z + f * r for _, z in bolts_yz for f in (-1, 0, 1)]
    zkeys += [z + f * ts / 2 for z in levels for f in (-1, 1)]
    feet = _footprints(conn, geometry)
    for _, zc, a, _ in feet:
        zkeys += [zc - a, zc + a]
    zs = _lines(zkeys, z0, z1, h)
    below = [z0 - v for v in _graded(0.0, reach, h, largest=max(B / 3, 3 * h))]
    above = [z1 + v for v in _graded(0.0, reach, h, largest=max(B / 3, 3 * h))]
    zs_col = sorted(set(below) | set(zs) | set(above))
    xs_tp = _lines([], 0.0, tp.thickness, tp.thickness)
    xs_cp = _lines([], xc, 0.0, cp.thickness)
    xkeys = [xc, xc - t, xc - H + t, xc - H]
    if st is not None:
        xkeys.append(xc - st.wall_leg)
    xs_col = _lines(xkeys, xc - H, xc, h)

    # ------------------------------------------------------------- bodies
    nodes: list = []
    column = _Grid(nodes, 1)

    def wall(cx: float, cy: float, cz: float) -> bool:
        return abs(cy) < B / 2 and (abs(cy) > B / 2 - t or cx > xc - t or cx < xc - H + t)

    column.fill(xs_col, [y for y in ys if abs(y) <= B / 2 + EPS], zs_col, wall)
    cplate = _Grid(nodes, len(nodes) + 1)
    cplate.fill(xs_cp, [y for y in ys if abs(y) <= cp.width / 2 + EPS],
                [z for z in zs if -cp.bottom - EPS <= z <= cp.top + EPS],
                lambda cx, cy, cz: True)
    tplate = _Grid(nodes, len(nodes) + 1)
    tplate.fill(xs_tp, [y for y in ys if abs(y) <= tp.width / 2 + EPS],
                [z for z in zs if -tp.bottom - EPS <= z <= tp.top + EPS],
                lambda cx, cy, cz: True)
    stiff = _Grid(nodes, len(nodes) + 1)
    if st is not None:
        xs_st = [x for x in xs_col if x >= xc - st.wall_leg - EPS]
        ys_st = [y for y in ys if B / 2 - EPS <= abs(y) <= B / 2 + st.plate_leg + EPS]

        def triangle(cx: float, cy: float, cz: float) -> bool:
            if abs(cy) < B / 2:
                return False
            return (abs(cy) - B / 2) / st.plate_leg + (xc - cx) / st.wall_leg <= 1.0 + EPS

        for zl in levels:
            stiff.fill(xs_st, ys_st, [zl - ts / 2, zl + ts / 2], triangle)
    coords = np.array(nodes, dtype=float)
    col_ids, cp_ids, tp_ids = _ids(column), _ids(cplate), _ids(tplate)
    st_ids = _ids(stiff) if stiff.ids else np.array([], dtype=int)

    def at(ids: np.ndarray) -> dict:
        return {tuple(np.round(coords[i - 1], 3)): int(i) for i in ids}

    # ------------------------------------------------------------- contact
    tp_at = at(tp_ids[np.abs(coords[tp_ids - 1, 0]) < EPS])
    plate_contact = []
    for i in cp_ids[np.abs(coords[cp_ids - 1, 0]) < EPS]:
        j = tp_at.get(tuple(np.round(coords[i - 1], 3)))
        if j is not None:
            plate_contact.append((int(i), j))
    cp_back = at(cp_ids[np.abs(coords[cp_ids - 1, 0] - xc) < EPS])
    corners = {1: [], -1: []}
    for i in col_ids[np.abs(coords[col_ids - 1, 0] - xc) < EPS]:
        j = cp_back.get(tuple(np.round(coords[i - 1], 3)))
        y = coords[i - 1, 1]
        if j is not None and abs(abs(y) - B / 2) < EPS:
            corners[1 if y > 0 else -1].append((j, int(i)))

    # ------------------------------------------------------------- welds
    welds: list[WeldLine] = []
    for s in (1, -1):
        welds.append(WeldLine("corner", f"esquina {'+' if s > 0 else '−'} de la HSS",
                              corners[s], col.corner_weld_length, 0.0, col.FEXX, 2, 1))
    if st is not None:
        col_at = at(col_ids)
        for k, zl in enumerate(levels):
            for s in (1, -1):
                on_plate, on_wall = [], []
                for i in st_ids:
                    x, y, z = coords[i - 1]
                    if abs(z - zl) > ts / 2 + EPS or y * s < B / 2 - EPS:
                        continue
                    key = (round(x, 3), round(y, 3), round(z, 3))
                    if abs(x - xc) < EPS and (j := cp_back.get(key)) is not None:
                        on_plate.append((int(i), j))
                    elif abs(abs(y) - B / 2) < EPS and (j := col_at.get(key)) is not None:
                        on_wall.append((int(i), j))
                side = "+" if s > 0 else "−"
                welds.append(WeldLine("stiffener_plate", f"atiezador {k + 1}{side} a la placa",
                                      on_plate, st.plate_leg, st.weld_size, st.FEXX, 1))
                welds.append(WeldLine("stiffener_wall", f"atiezador {k + 1}{side} a la pared",
                                      on_wall, st.wall_leg, st.weld_size, st.FEXX, 0))

    # ------------------------------------------------------------- bolts
    grip = cp.thickness + tp.thickness
    area = math.pi * d * d / 4
    r_ult = _bolt_r_ult(conn)

    def hole(ids: np.ndarray, y: float, z: float) -> np.ndarray:
        c = coords[ids - 1]
        return ids[(np.abs(c[:, 1] - y) <= r + EDGE) & (np.abs(c[:, 2] - z) <= r + EDGE)]

    bolts = []
    for y, z in bolts_yz:
        a, b = hole(cp_ids, y, z), hole(tp_ids, y, z)
        if not len(a) or not len(b):
            raise RuntimeError(f"agujero sin nodos en y = {y:.0f}, z = {z:.0f} mm")
        bolts.append(Bolt(y, z, a, b, E_STEEL * area / grip, r_ult))

    # ------------------------------------------------------------- members
    members = _member_loads(coords, tp_ids, tp, feet, bolts)

    # ------------------------------------------------------------- ends
    bottom = col_ids[np.abs(coords[col_ids - 1, 2] - ze0) < EPS]
    top = col_ids[np.abs(coords[col_ids - 1, 2] - ze1) < EPS]
    cells = np.array(column.cells, dtype=int)
    cp_cells = np.array(cplate.cells, dtype=int).reshape(-1, 8)
    tp_cells = np.array(tplate.cells, dtype=int).reshape(-1, 8)
    # faces of the C3D8 of _Grid: 4 on x = x1 (nodes 2, 3, 7, 6), 6 on x = x0
    z_cp = (-cp.bottom - EPS, cp.top + EPS)

    def faces(c: np.ndarray, x: float, node: int) -> np.ndarray:
        return np.nonzero(np.abs(coords[c[:, node] - 1, 0] - x) < EPS)[0]

    wall = faces(cells, xc, 1)
    wall = wall[(coords[cells[wall, 0] - 1, 2] >= z_cp[0]) &
                (coords[cells[wall, 4] - 1, 2] <= z_cp[1])]
    surfaces = {"CPFRONT": ("COLPLATE", faces(cp_cells, 0.0, 1), 4),
                "TPBACK": ("TRUSSPLATE", faces(tp_cells, 0.0, 0), 6),
                "WALL": ("COLUMN", wall, 4),
                "CPBACK": ("COLPLATE", faces(cp_cells, xc, 0), 6)}
    cz = coords[cells - 1, 2].mean(axis=1)
    margin = NEAR * max(B, H)
    elastic = (cz < z0 - margin) | (cz > z1 + margin)
    return _cut_holes(TrussFemModel(
        coords, cells, elastic, cp_cells, tp_cells,
        np.array(stiff.cells, dtype=int).reshape(-1, 8), bolts, members, plate_contact,
        surfaces, welds, bottom, top, h, _steel(col.Fy, col.Fy * 1.3),
        _steel(cp.Fy, cp.Fu), _steel(tp.Fy, tp.Fu),
        _steel(st.Fy, st.Fy * 1.3) if st is not None else _steel(cp.Fy, cp.Fu), (ze0, ze1)), d)


def _member_loads(coords: np.ndarray, tp_ids: np.ndarray, tp, feet: list,
                  bolts: list) -> list[MemberLoad]:
    """Front-face nodes of the truss plate under each member footprint (out of the bolt
    holes; a node under two footprints goes to the nearer member axis)."""
    in_holes = set(np.concatenate([b.truss for b in bolts]).tolist())
    front = tp_ids[np.abs(coords[tp_ids - 1, 0] - tp.thickness) < EPS]
    owner: dict[int, int] = {}
    for i in front:
        if int(i) in in_holes:
            continue
        _, y, z = coords[i - 1]
        best = None
        for k, (_, zc, a, w) in enumerate(feet):
            if abs(y) <= w / 2 + EPS and abs(z - zc) <= a + EPS:
                dist = abs(z - zc)
                if best is None or dist < best[0]:
                    best = (dist, k)
        if best is not None:
            owner[int(i)] = best[1]
    members = []
    for k, (m, _, _, _) in enumerate(feet):
        ids = np.array(sorted(i for i, o in owner.items() if o == k), dtype=int)
        if not len(ids):
            raise RuntimeError(f"la barra {m.role} no toca la placa de armadura")
        members.append(MemberLoad(m.name, (m.x, 0.0, m.z), ids))
    return members


def _bolt_r_ult(conn: TrussSupport) -> float:
    """Ultimate shear of one bolt for its load-deformation law: bolt shear or bearing of
    the thinner ply (§J3.10, 2.4 d t Fu with deformation considered)."""
    cp, tp, d = conn.column_face, conn.truss_plate, conn.bolts.bolt.diameter
    k_bearing = 2.4 if conn.deformation_considered else 3.0
    return min(conn.bolts.bolt.Fnv * math.pi * d * d / 4,
               k_bearing * d * min(cp.thickness * cp.Fu, tp.thickness * tp.Fu))


def _build_w_model(conn: TrussSupport, geometry: list, size: float | None,
                   fast: bool) -> TrussFemModel:
    """W column: flanges and web of the column as one body (the near flange is the
    plate the bolts go through, its face on x = 0), the truss plate in contact with it
    and the bolts through both; no column plate, stiffeners or welds of the column."""
    s, tp, lay = conn.column.shape, conn.truss_plate, conn.bolts
    mat = s.material
    d = lay.bolt.diameter
    h = max(size or min(max(1.5 * d, 25.0), 50.0), 0.6 * d)
    if fast:
        h *= 1.6
    r = _hole(d) / 2
    bf, D, tf, tw = s.bf, s.d, s.tf, s.tw
    z0, z1 = -tp.bottom, tp.top
    reach = REACH * max(bf, D)
    ze0, ze1 = z0 - reach, z1 + reach
    bolts_yz = [(y, z) for z in lay.row_z() for y in (lay.column_y() if lay.columns > 1
                                                       else [0.0])]
    ykeys = [0.0, tp.width / 2, -tp.width / 2, bf / 2, -bf / 2, tw / 2, -tw / 2]
    ykeys += [y + f * r for y, _ in bolts_yz for f in (-1, 0, 1)]
    for g in geometry:
        ykeys += [g.width / 2, -g.width / 2]
    wide = max(tp.width, bf) / 2
    ys = _lines(ykeys, -wide, wide, h)
    zkeys = [z0, z1]
    zkeys += [z + f * r for _, z in bolts_yz for f in (-1, 0, 1)]
    feet = _footprints(conn, geometry)
    for _, zc, a, _ in feet:
        zkeys += [zc - a, zc + a]
    zs = _lines(zkeys, z0, z1, h)
    below = [z0 - v for v in _graded(0.0, reach, h, largest=max(bf / 3, 3 * h))]
    above = [z1 + v for v in _graded(0.0, reach, h, largest=max(bf / 3, 3 * h))]
    zs_col = sorted(set(below) | set(zs) | set(above))
    xs_tp = _lines([], 0.0, tp.thickness, tp.thickness)
    xs_col = _lines([0.0, -tf, -D + tf, -D], -D, 0.0, h)

    nodes: list = []
    column = _Grid(nodes, 1)

    def section(cx: float, cy: float, cz: float) -> bool:
        return abs(cy) < bf / 2 and (cx > -tf or cx < -D + tf or abs(cy) < tw / 2)

    column.fill(xs_col, [y for y in ys if abs(y) <= bf / 2 + EPS], zs_col, section)
    tplate = _Grid(nodes, len(nodes) + 1)
    tplate.fill(xs_tp, [y for y in ys if abs(y) <= tp.width / 2 + EPS],
                [z for z in zs if z0 - EPS <= z <= z1 + EPS], lambda cx, cy, cz: True)
    coords = np.array(nodes, dtype=float)
    col_ids, tp_ids = _ids(column), _ids(tplate)
    flange = col_ids[coords[col_ids - 1, 0] > -tf - EPS]

    col_front = {tuple(np.round(coords[i - 1], 3)): int(i)
                 for i in col_ids[np.abs(coords[col_ids - 1, 0]) < EPS]}
    plate_contact = []
    for j in tp_ids[np.abs(coords[tp_ids - 1, 0]) < EPS]:
        i = col_front.get(tuple(np.round(coords[j - 1], 3)))
        if i is not None:
            plate_contact.append((i, int(j)))

    grip = tf + tp.thickness
    area = math.pi * d * d / 4
    r_ult = _bolt_r_ult(conn)

    def hole(ids: np.ndarray, y: float, z: float) -> np.ndarray:
        c = coords[ids - 1]
        return ids[(np.abs(c[:, 1] - y) <= r + EDGE) & (np.abs(c[:, 2] - z) <= r + EDGE)]

    bolts = []
    for y, z in bolts_yz:
        a, b = hole(flange, y, z), hole(tp_ids, y, z)
        if not len(a) or not len(b):
            raise RuntimeError(f"agujero sin nodos en y = {y:.0f}, z = {z:.0f} mm")
        bolts.append(Bolt(y, z, a, b, E_STEEL * area / grip, r_ult))
    members = _member_loads(coords, tp_ids, tp, feet, bolts)

    bottom = col_ids[np.abs(coords[col_ids - 1, 2] - ze0) < EPS]
    top = col_ids[np.abs(coords[col_ids - 1, 2] - ze1) < EPS]
    cells = np.array(column.cells, dtype=int)
    tp_cells = np.array(tplate.cells, dtype=int).reshape(-1, 8)
    front = np.nonzero(np.abs(coords[cells[:, 1] - 1, 0]) < EPS)[0]
    front = front[(coords[cells[front, 0] - 1, 2] >= z0 - h - EPS) &
                  (coords[cells[front, 4] - 1, 2] <= z1 + h + EPS)]
    back = np.nonzero(np.abs(coords[tp_cells[:, 0] - 1, 0]) < EPS)[0]
    surfaces = {"CPFRONT": ("COLUMN", front, 4), "TPBACK": ("TRUSSPLATE", back, 6),
                "WALL": ("COLUMN", np.array([], dtype=int), 4),
                "CPBACK": ("COLPLATE", np.array([], dtype=int), 6)}
    cz = coords[cells - 1, 2].mean(axis=1)
    margin = NEAR * max(bf, D)
    elastic = (cz < z0 - margin) | (cz > z1 + margin)
    empty = np.zeros((0, 8), dtype=int)
    steel = _steel(mat.Fy, mat.Fu)
    return _cut_holes(TrussFemModel(
        coords, cells, elastic, empty, tp_cells, empty, bolts, members, plate_contact,
        surfaces, [], bottom, top, h, steel, steel, _steel(tp.Fy, tp.Fu), steel, (ze0, ze1)), d)


def _cut_holes(m: TrussFemModel, d: float) -> TrussFemModel:
    """The holes of the bolts in the truss plate and in the column plate (or in the flange of a
    W column)."""
    parts = {"COLUMN": m.column, "COLPLATE": m.column_plate, "TRUSSPLATE": m.truss_plate}
    near = "COLPLATE" if len(m.column_plate) else "COLUMN"
    holes = [Hole(part, ids, (0.0, b.y, b.z), 0, d, _hole(d), part == "TRUSSPLATE") for b in m.bolts
             for part, ids in ((near, b.column), ("TRUSSPLATE", b.truss))]
    keep, heads = open_holes(m.nodes, parts, holes,
                             avoid=np.concatenate([ml.nodes for ml in m.members]))
    m.column, m.column_plate, m.truss_plate = (parts[k][keep[k]] for k in parts)
    m.elastic = m.elastic[keep["COLUMN"]]
    m.surfaces = {name: (body, reindex(rows, keep[body]), face)
                  for name, (body, rows, face) in m.surfaces.items()}
    m.plate_contact = live_pairs(m.plate_contact, m.column, m.column_plate, m.truss_plate)
    under = iter(heads)
    for b in m.bolts:
        b.column, b.truss = next(under), next(under)
    return m


def _footprints(conn: TrussSupport, geometry: list) -> list:
    """(member, z of the centre of its footprint on the front face of the truss plate,
    half height, width) of every member: the member axis crosses the face at the centre;
    the half height is the depth over cos θ (a vertical member: half its weld length),
    at most half the weld length."""
    tp = conn.truss_plate
    sizes = {g.role: g for g in geometry}
    out = []
    for m in conn.members:
        g = sizes.get(m.role)
        depth = g.depth if g is not None else 100.0
        width = g.width if g is not None else 100.0
        th = math.radians(m.angle)
        c = math.cos(th)
        zc = m.z + (tp.thickness - m.x) * math.tan(th) if abs(c) > 0.2 else m.z
        a = depth / (2 * abs(c)) if abs(c) > 0.2 else m.weld_length / 2
        a = min(a, max(m.weld_length / 2, depth / 2))
        zc = min(max(zc, -tp.bottom + a), tp.top - a)
        out.append((m, zc, a, min(width, tp.width)))
    return out


# ------------------------------------------------------------------------- the deck
@dataclass(frozen=True)
class FemLoads:
    name: str
    members: dict = field(default_factory=dict)
    """Role -> (Fx, Fy, Fz, Mx, My, Mz) that the member applies to the joint, at its
    work point, in the axes of the model [N, N·mm]."""
    P: float = 0.0
    """Axial force of the column at its top [N], positive upwards (compression
    negative, as in ``ColumnForces``)."""
    method: Method = Method.LRFD


def fem_loads(conn: TrussSupport, combo) -> FemLoads:
    """Forces of a ``truss_project.Combination`` in the axes of the model (the member
    forces as in ``support.resultant``)."""
    forces = combo.forces()
    out = {}
    for m in conn.members:
        f = forces.get(m.name)
        if f is None:
            continue
        th = math.radians(m.angle)
        u = (math.cos(th), 0.0, math.sin(th))
        w = (-math.sin(th), 0.0, math.cos(th))
        y = (0.0, 1.0, 0.0)
        fv = [f.N * u[i] + f.Vy * y[i] + f.Vz * w[i] for i in range(3)]
        mv = [f.Mx * u[i] + f.My * y[i] + f.Mz * w[i] for i in range(3)]
        out[m.name] = tuple(fv + mv)
    return FemLoads(combo.name, out, combo.column().P, combo.method)


def _set(f, name: str, ids) -> None:
    ids = [int(v) for v in ids]
    f.write(f"*NSET, NSET={name}\n")
    for i in range(0, len(ids), 12):
        f.write(", ".join(str(v) for v in ids[i:i + 12]) + ",\n")


def tie_stiffness(m: TrussFemModel) -> float:
    return TIE_STIFFNESS * E_STEEL * m.size


def contact_stages(m: TrussFemModel) -> tuple[float, ...]:
    """σ∞ of the contacts in each step of a combination (``CONTACT_STAGES``)."""
    return CONTACT_STAGES if len(m.column_plate) else CONTACT_STAGES[-1:]


def write_inp(path: str | Path, m: TrussFemModel, loads: FemLoads, *, increments: int = 200,
              initial: float = 0.25, max_increment: float = 0.5,
              min_increment: float = 1e-6, extra_print: list[int] | None = None,
              stages: tuple[float, ...] | None = None) -> Path:
    """The CalculiX deck of one combination (``extra_print``: more nodes whose
    displacements go to the .dat, set FARNODES; ``stages``: σ∞ of the contacts in each
    step, ``contact_stages`` by default)."""
    from openfemconex.inp import _material

    path = Path(path)
    stages = stages or contact_stages(m)
    extra = len(m.nodes)
    with path.open("w") as f:
        f.write("** OpenFEMConex: truss support on a column\n*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(m.nodes, start=1):
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")

        def node(x: float, y: float, z: float) -> int:
            nonlocal extra
            extra += 1
            f.write(f"{extra}, {x:.5f}, {y:.5f}, {z:.5f}\n")
            return extra

        bolt_refs = []
        for b in m.bolts:  # column ref, column rot, truss ref, truss rot
            bolt_refs.append([node(-0.0, b.y, b.z) for _ in range(4)])
        member_refs = [(node(*ml.point), node(*ml.point)) for ml in m.members]
        bx = float(np.mean(m.nodes[m.bottom - 1, 0]))
        ends = {name: (node(bx, 0.0, z), node(bx, 0.0, z))
                for name, z in (("BOTTOM", m.z_ends[0]), ("TOP", m.z_ends[1]))}
        eid = 0
        groups = (("NEARCOL", m.column[~m.elastic]), ("FARCOL", m.column[m.elastic]),
                  ("COLPLATE", m.column_plate), ("TRUSSPLATE", m.truss_plate),
                  ("STIFF", m.stiffeners))
        # element id of each cell of each body
        order = np.concatenate([np.nonzero(~m.elastic)[0], np.nonzero(m.elastic)[0]])
        elements = {"COLUMN": np.empty(len(m.column), dtype=int)}
        elements["COLUMN"][order] = np.arange(1, len(m.column) + 1)
        start = len(m.column)
        for name, cells in groups[2:]:
            elements[name] = np.arange(start + 1, start + len(cells) + 1)
            start += len(cells)
        for name, cells in groups:
            if not len(cells):
                continue
            f.write(f"*ELEMENT, TYPE={'C3D8' if name == 'FARCOL' else 'C3D8I'}, "
                    f"ELSET={name}\n")
            for c in cells:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
        for dof in (1, 2, 3):
            f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=BOLT{dof}\n")
            for ids in bolt_refs:
                eid += 1
                f.write(f"{eid}, {ids[0]}, {ids[2]}\n")
        ties = m.ties
        if ties:
            for dof in (1, 2, 3):
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=TIE{dof}\n")
                for a, b in ties:
                    eid += 1
                    f.write(f"{eid}, {a}, {b}\n")
        for b, ids in zip(m.bolts, bolt_refs, strict=True):
            for under, ref in ((b.column, ids[0]), (b.truss, ids[2])):
                follow(f, m.nodes, [under], [(ref, (0.0, b.y, b.z))])
        for k, (ml, (ref, rot)) in enumerate(zip(m.members, member_refs)):
            _set(f, f"MEMBER{k + 1}", ml.nodes)
            f.write(f"*RIGID BODY, NSET=MEMBER{k + 1}, REF NODE={ref}, ROT NODE={rot}\n")
        for name, ids in (("BOTTOM", m.bottom), ("TOP", m.top)):
            _set(f, name, ids)
            ref, rot = ends[name]
            f.write(f"*RIGID BODY, NSET={name}, REF NODE={ref}, ROT NODE={rot}\n")
        _set(f, "BOLTREF", [v for ids in bolt_refs for v in (ids[0], ids[2])])
        _set(f, "ENDREF", [ends["BOTTOM"][0], ends["TOP"][0]])
        if ties:
            _set(f, "WELDNODES", sorted({v for pair in ties for v in pair}))
        if extra_print:
            _set(f, "FARNODES", sorted(set(extra_print)))
        for name, steel in (("COLSTEEL", m.column_steel), ("CPSTEEL", m.column_plate_steel),
                            ("TPSTEEL", m.truss_plate_steel), ("STSTEEL", m.stiffener_steel)):
            _material(f, name, steel.E, steel.nu, steel.plastic_curve())
        _material(f, "ELASTIC", m.column_steel.E, m.column_steel.nu)
        for name, mat in (("NEARCOL", "COLSTEEL"), ("FARCOL", "ELASTIC"),
                          ("COLPLATE", "CPSTEEL"), ("TRUSSPLATE", "TPSTEEL"),
                          ("STIFF", "STSTEEL")):
            if dict(groups)[name].size:
                f.write(f"*SOLID SECTION, ELSET={name}, MATERIAL={mat}\n\n")
        k_ax = m.bolts[0].k_axial if m.bolts else 1.0
        f.write(f"*SPRING, ELSET=BOLT1\n1, 1\n{k_ax:.6e}\n")
        k_sh = bolt_stiffness(design_strength(m.bolts[0].r_ult, loads.method)) \
            if m.bolts else 1.0
        for dof in (2, 3):
            f.write(f"*SPRING, ELSET=BOLT{dof}\n{dof}, {dof}\n{k_sh:.6e}\n")
        if ties:
            for dof in (1, 2, 3):
                f.write(f"*SPRING, ELSET=TIE{dof}\n{dof}, {dof}\n{tie_stiffness(m):.6e}\n")
        for name, (body, cells, face) in m.surfaces.items():
            if not len(cells):
                continue
            f.write(f"*SURFACE, NAME={name}, TYPE=ELEMENT\n")
            for e in elements[body][cells]:
                f.write(f"{int(e)}, S{face}\n")
        laws = ["*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR\n"
                f"{CONTACT_STIFFNESS * E_STEEL:.6e}, {tension:.6e}\n" for tension in stages]
        f.write("*SURFACE INTERACTION, NAME=STEEL\n" + laws[0])
        # the truss plate on the column plate, the column plate on the HSS wall. Node to
        # surface: the plates start touching with no pressure, and with surface to
        # surface their contact status chatters and Newton stalls (as in inp.py)
        for slave, master in (("TPBACK", "CPFRONT"), ("CPBACK", "WALL")):
            if len(m.surfaces[slave][1]) and len(m.surfaces[master][1]):
                f.write("*CONTACT PAIR, INTERACTION=STEEL, TYPE=NODE TO SURFACE\n"
                        f"{slave}, {master}\n")
        bref, brot = ends["BOTTOM"]
        tref, trot = ends["TOP"]
        f.write(f"*BOUNDARY\n{bref}, 1, 3\n{brot}, 1, 3\n{tref}, 1, 2\n{trot}, 1, 3\n")
        f.write(f"*STEP, INC={increments}\n*STATIC\n{initial}, 1.0, {min_increment:g}, "
                f"{max_increment}\n")
        controls = "*CONTROLS, PARAMETERS=TIME INCREMENTATION\n8, 10, 9, 30, 15, 4, 0, 10\n"
        f.write(controls + "*CLOAD\n")
        if loads.P:
            f.write(f"{tref}, 3, {loads.P:.6e}\n")
        for ml, (ref, rot) in zip(m.members, member_refs):
            values = loads.members.get(ml.role)
            if values is None:
                continue
            for k, v in enumerate(values):
                if v:
                    f.write(f"{ref if k < 3 else rot}, {k % 3 + 1}, {v:.6e}\n")
        output = "*NODE PRINT, NSET=BOLTREF\nU\n*NODE PRINT, NSET=ENDREF\nU\n"
        if extra_print:
            output += "*NODE PRINT, NSET=FARNODES\nU\n"
        if ties:
            output += "*NODE PRINT, NSET=WELDNODES\nU\n"
        output += "*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n"
        f.write(output)
        for law in laws[1:]:  # the loads stay; only the contact law changes
            # its change is not gradual, so shorter increments do not help: only iterations
            f.write("*STEP, INC=20\n*STATIC\n1.0, 1.0, 0.1, 1.0\n"
                    "*CONTROLS, PARAMETERS=TIME INCREMENTATION\n8, 10, 9, 60, 50, 4, 0, 10\n"
                    + "*CHANGE SURFACE BEHAVIOR, INTERACTION=STEEL\n" + law + output)
    return path


# ------------------------------------------------------------------------- results
@dataclass
class FemResult:
    """What the checks and the report need from one CalculiX run."""

    converged: bool
    fraction: float
    bolt_tension: list[float]
    """Tension of each bolt [N] (order of ``TrussFemModel.bolts``), prying included."""
    bolt_shear: list[float]
    """Shear of each bolt [N]."""
    peeq: dict[str, float]
    """Largest equivalent plastic strain (element mean) of each part."""
    weld_forces: list = field(default_factory=list)
    """Force (Fx, Fy, Fz) of each ``WeldLine`` [N]."""
    gap: float = 0.0
    """Largest opening between the two plates [mm]."""
    seconds: float = 0.0
    increments: int = 0
    contact_tension: float = CONTACT_TENSION
    """σ∞ of the contacts in this solution [MPa]; above ``CONTACT_TENSION`` if CalculiX
    did not converge in every step, and then the bolt tension may be low."""

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def bolt_forces(u: dict, m: TrussFemModel, method: Method) -> tuple[list, list]:
    """(tensions, shears) of the bolts from the motion of the truss washer relative to
    the column washer."""
    n = len(m.nodes)
    k_sh = bolt_stiffness(design_strength(m.bolts[0].r_ult, method)) if m.bolts else 0.0
    tensions, shears = [], []
    for k, b in enumerate(m.bolts):
        a, c = u.get(n + 4 * k + 1), u.get(n + 4 * k + 3)
        if a is None or c is None:
            tensions.append(0.0)
            shears.append(0.0)
            continue
        du = np.asarray(c[:3]) - np.asarray(a[:3])
        tensions.append(float(b.k_axial * max(du[0], 0.0)))
        shears.append(float(k_sh * math.hypot(du[1], du[2])))
    return tensions, shears


def weld_forces(u: dict, m: TrussFemModel) -> list[tuple[float, float, float]]:
    k = tie_stiffness(m)
    out = []
    for wl in m.welds:
        total = np.zeros(3)
        for a, b in wl.pairs:
            if a in u and b in u:
                total += np.asarray(u[a][:3]) - np.asarray(u[b][:3])
        out.append(tuple(float(v) for v in k * total))
    return out


def _peeq(frd: dict, m: TrussFemModel) -> dict[str, float]:
    n = len(m.nodes)
    peeq = np.zeros(n)
    if "PE" in frd:
        ids, values = frd["PE"]
        keep = ids <= n
        peeq[ids[keep] - 1] = values[keep][:, 0]

    def worst(cells: np.ndarray) -> float:
        return float(peeq[cells - 1].mean(axis=1).max()) if len(cells) else 0.0

    return {"column": worst(m.column[~m.elastic]), "column_plate": worst(m.column_plate),
            "truss_plate": worst(m.truss_plate), "stiffeners": worst(m.stiffeners)}


def _gap(u: dict, m: TrussFemModel) -> float:
    out = 0.0
    for a, b in m.plate_contact:
        if a in u and b in u:
            out = max(out, float(u[b][0] - u[a][0]))
    return out


def read_result(base: Path, m: TrussFemModel, run, method: Method = Method.LRFD) -> FemResult:
    from openfemconex.results import read_dat, read_frd

    dat = read_dat(base.with_suffix(".dat"))
    tensions, shears = bolt_forces(dat.get("displacements/BOLTREF", {}), m, method)
    frd = read_frd(base.with_suffix(".frd"))
    welds = weld_forces(dat.get("displacements/WELDNODES", {}), m)
    gap = 0.0
    if "DISP" in frd:
        ids, values = frd["DISP"]
        gap = _gap({int(i): v for i, v in zip(ids, values)}, m)
    # the loads are complete at the end of the first step: if a later one, which only lowers
    # the tension of the contacts, does not converge, the last solution stands
    loaded = run.converged or run.step > 1 or (run.step == 1 and run.step_time > 1 - 1e-9)
    fraction = 1.0 if loaded else (run.step_time if run.step else 0.0)
    return FemResult(loaded, fraction, tensions, shears, _peeq(frd, m), welds, gap,
                     run.seconds, run.increments, contact_stages(m)[max(run.step, 1) - 1])


def write_vtu(path: Path, m: TrussFemModel, frd: Path | None) -> Path:
    from openfemconex.results import read_frd, von_mises
    from openfemconex.vtk import _array

    n = len(m.nodes)
    blocks_ = [(m.column, COLUMN), (m.column_plate, COLUMN_PLATE),
               (m.truss_plate, TRUSS_PLATE), (m.stiffeners, STIFFENERS)]
    conn = np.vstack([c for c, _ in blocks_ if len(c)]) - 1
    part = np.concatenate([np.full(len(c), p) for c, p in blocks_ if len(c)])
    near = np.concatenate([~m.elastic, np.ones(len(conn) - len(m.column), bool)]).astype(int)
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
        _array(f, "Points", m.nodes, "%.6f")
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


# ------------------------------------------------------------------------- checks
def _bolt_check(conn: TrussSupport, res: FemResult, ed: Edition, combo: str,
                method: Method) -> CheckResult | None:
    """The bolt with the largest tension (prying included) with its shear: φ F'nt A_b
    of §J3.7."""
    if not res.bolt_tension:
        return None
    i = max(range(len(res.bolt_tension)),
            key=lambda k: (res.bolt_tension[k], res.bolt_shear[k]))
    bolt = conn.bolts.bolt
    clause = f"{ed.aisc} J3.6, J3.7; FEM"
    c = _calc(method, combo)
    ab = c.step("A_b", r"\pi d_b^2/4", math.pi * bolt.diameter ** 2 / 4, Kind.AREA, clause)
    T = c.step("T", r"\text{FEM: tracción del perno (con palanca)}", res.bolt_tension[i],
               Kind.FORCE, "FEM")
    V = c.step("V", r"\text{FEM: cortante del perno}", res.bolt_shear[i], Kind.FORCE, "FEM")
    fnt, fnv = BOLTS[bolt.grade].Fnt, bolt.Fnv
    frv = c.step("f_{rv}", "V/A_b", V / ab, Kind.STRESS, clause)
    phi = ed.steel_tension.phi if method is Method.LRFD else 1.0
    omega = 1.0 if method is Method.LRFD else ed.steel_tension.omega
    f_prime = 1.3 * fnt - (fnt / (phi * fnv) if method is Method.LRFD
                           else omega * fnt / fnv) * frv
    f_prime = c.step("F'_{nt}", r"1.3F_{nt}-\frac{F_{nt}}{\phi F_{nv}}f_{rv}\le F_{nt}",
                     min(max(f_prime, 0.0), fnt), Kind.STRESS, clause,
                     F_nt=(fnt, Kind.STRESS), F_nv=(fnv, Kind.STRESS))
    rn = c.step("R_n", r"F'_{nt} A_b", f_prime * ab, Kind.FORCE, clause)
    cap = c.available(rn, ed.steel_tension, Kind.FORCE, clause, "R_n")
    return c.result("truss.fem_bolt_tension", clause, T, cap, Kind.FORCE)


def _bolt_shear_check(conn: TrussSupport, res: FemResult, ed: Edition, combo: str,
                      method: Method) -> CheckResult | None:
    if not res.bolt_shear:
        return None
    bolt = conn.bolts.bolt
    clause = f"{ed.aisc} J3.7; FEM"
    c = _calc(method, combo)
    V = c.step("V", r"\text{FEM: cortante del perno más exigido}", max(res.bolt_shear),
               Kind.FORCE, "FEM")
    ab = c.step("A_b", r"\pi d_b^2/4", math.pi * bolt.diameter ** 2 / 4, Kind.AREA, clause)
    rn = c.step("R_n", r"F_{nv} A_b", bolt.Fnv * ab, Kind.FORCE, clause,
                F_nv=(bolt.Fnv, Kind.STRESS))
    cap = c.available(rn, ed.steel_tension, Kind.FORCE, clause, "R_n")
    return c.result("truss.fem_bolt_shear", clause, V, cap, Kind.FORCE)


def _weld_check(kind: str, res: FemResult, m: TrussFemModel, ed: Edition, combo: str,
                method: Method) -> CheckResult | None:
    """The most loaded stiffener weld of one kind, with its force spread along its
    length (directional strength, J2.4; the two fillets of the stiffener share it)."""
    out = []
    for wl, force in zip(m.welds, res.weld_forces):
        if wl.kind != kind or wl.length <= 0 or not wl.pairs:
            continue
        along = force[wl.axis]
        across = math.hypot(*(force[i] for i in range(3) if i != wl.axis))
        out.append(fillet_weld_line(across / wl.length, along / wl.length, wl.size,
                                    wl.FEXX, wl.fillets, ed, method, combo))
    if not out:
        return None
    worst = max(out, key=lambda r: r.ratio)
    id_ = f"truss.fem_{kind}_weld"
    return worst.model_copy(update={"id": id_, "text_id": f"check.{id_}"})


def fem_checks(conn: TrussSupport, res: FemResult, m: TrussFemModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    label = f"{combo} · FEM"
    out = [c for c in (_bolt_check(conn, res, ed, label, method),
                       _bolt_shear_check(conn, res, ed, label, method),
                       _weld_check("stiffener_wall", res, m, ed, label, method),
                       _weld_check("stiffener_plate", res, m, ed, label, method))
           if c is not None]
    out += [_strain("truss.fem_column_strain", res.peeq["column"], strain_limit, label),
            _strain("truss.fem_truss_plate_strain", res.peeq["truss_plate"], strain_limit,
                    label)]
    if len(m.column_plate):
        out.insert(-1, _strain("truss.fem_column_plate_strain", res.peeq["column_plate"],
                               strain_limit, label))
    if len(m.stiffeners):
        out.append(_strain("truss.fem_stiffener_strain", res.peeq["stiffeners"], strain_limit,
                           label))
    if not res.converged:
        out.append(unconverged("truss.fem_converged", res.fraction, label, method))
    return out


# ------------------------------------------------------------------------- solve
@dataclass
class FemSide:
    """FEM of one combination (the name keeps the shape of the other connections)."""

    side: str
    combo: str
    results: FemResult
    model: TrussFemModel
    checks: list[CheckResult] = field(default_factory=list)
    vtu: Path | None = None


def solve_combination(conn, combo, workdir: str | Path, *, ed: Edition = CURRENT,
                      ccx: str | None = None, threads: int | None = None,
                      reuse: bool = True, cancel=None, progress=None, fast: bool = False,
                      size: float | None = None, strain_limit: float = STRAIN_LIMIT,
                      started=None, settings=None) -> list[FemSide]:
    """Solve one combination (``truss_project.Combination``) with CalculiX. ``conn`` is
    a (TrussSupport, member geometry) pair, as ``truss_project.fem_connection`` gives
    it."""
    from openfemconex.i18n import tr
    from openfemconex.runner import read_run, run_ccx
    from openfemconex.solve import file_stem

    support, geometry = conn
    if size is None and settings is not None and getattr(settings, "size_fine", None):
        size = settings.size_fine

    def stage(text: str) -> None:
        if progress is not None:
            progress(text)

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    if not combo.any_load():
        return []
    stage(tr("Generando la malla"))
    m = build_model(support, geometry, size, fast)
    stem = file_stem(combo.name)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    stage(tr("Escribiendo el archivo de CalculiX (.inp)"))
    write_inp(inp, m, fem_loads(support, combo))
    steps = len(contact_stages(m))
    done = workdir / f"{stem}.json"
    if started is not None:
        started(combo.name, workdir / f"{stem}.sta")
    frd = inp.with_suffix(".frd")
    solved = done.exists() and frd.exists() and done.stat().st_mtime >= frd.stat().st_mtime
    if reuse and solved and previous == inp.read_text():
        stage(tr("Los datos no cambiaron: se reutiliza la solución anterior"))
        run = read_run(inp, steps)
    else:
        stage(tr("CalculiX resolviendo"))
        run = run_ccx(inp, steps=steps, threads=threads, executable=ccx, cancel=cancel)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage(tr("Leyendo los resultados"))
    res = read_result(run.base, m, run, combo.method)
    done.write_text(json.dumps(res.to_dict(), indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, frd)
    return [FemSide("apoyo", combo.name, res, m,
                    fem_checks(support, res, m, ed, combo.name, combo.method, strain_limit),
                    vtu)]


# ------------------------------------------------------------------------- curve
CURVE = "Curva momento-giro"
"""Name of the moment-rotation run (file stem and progress label)."""
CURVE_FACTOR = 3.0
"""Smallest factor of the combination at the end of the curve."""
CURVE_FACTOR_MAX = 10.0


def curve_factor(conn: TrussSupport, combo) -> float:
    """Load factor at the end of the curve: 1.5 times the inverse of the governing
    analytic ratio of the combination (past the expected failure), between
    CURVE_FACTOR and CURVE_FACTOR_MAX."""
    from openconex.connections.truss.support import check_truss_support

    checks = check_truss_support(conn, combo.forces(), combo.column(), combo.method,
                                 combo.name)
    worst = max((c.ratio for c in checks if c.applicable), default=0.0)
    if worst <= 0:
        return CURVE_FACTOR
    return min(max(1.5 / worst, CURVE_FACTOR), CURVE_FACTOR_MAX)


@dataclass
class TrussCurve:
    """Moment-rotation curve of the support from CalculiX: the forces of one combination
    grow in proportion from zero to ``factor`` times (``curve_factor``); the moment is the one of
    their resultant at the bolt-group centroid (λ M) and the rotation, that of the
    truss plate relative to the column (between the top and bottom bolt rows: the
    truss washers against the far face of the column, which leaves out the bending of
    the column itself). The bolts keep their linear law: their rupture is marked where
    the most loaded one reaches F_nt A_b, not modelled."""

    combo: str
    M: float
    """Moment of the resultant of the combination (λ = 1) [N·mm]."""
    points: list[tuple[float, float]]
    """(rotation [rad], moment [N·mm]) from (0, 0), one per increment."""
    bolt_tensions: list[float]
    """Largest bolt tension at each point [N]."""
    bolt_rupture: float
    """F_nt A_b of one bolt [N]."""
    converged: bool
    factor: float = CURVE_FACTOR
    """Load factor at the end of the curve."""

    @property
    def lambdas(self) -> list[float]:
        return [m / self.M if self.M else 0.0 for _, m in self.points]

    @property
    def lambda_bolt(self) -> float | None:
        """Load factor at which the first bolt reaches F_nt A_b, None if never."""
        for (l0, t0), (l1, t1) in zip(zip(self.lambdas, self.bolt_tensions),
                                      zip(self.lambdas[1:], self.bolt_tensions[1:])):
            if t0 < self.bolt_rupture <= t1:
                return l0 + (l1 - l0) * (self.bolt_rupture - t0) / (t1 - t0)
        return None

    @property
    def lambda_max(self) -> float:
        """Largest load factor reached (the model stops when the joint yields)."""
        return max(self.lambdas, default=0.0)

    @property
    def lambda_u(self) -> float:
        """Load factor the support reaches: the first bolt rupture or the end of the
        curve."""
        return self.lambda_bolt if self.lambda_bolt is not None else self.lambda_max

    @property
    def limit(self) -> str:
        if self.lambda_bolt is not None:
            return "rotura del primer perno a tracción"
        if self.converged:
            return "fin de la curva"
        return "fluencia de la unión: el modelo no avanzó más"

    def rotation_at(self, lam: float) -> float | None:
        for (t0, _), (t1, _), l0, l1 in zip(self.points, self.points[1:], self.lambdas,
                                             self.lambdas[1:]):
            if l0 <= lam <= l1 and l1 > l0:
                return t0 + (t1 - t0) * (lam - l0) / (l1 - l0)
        return None

    @property
    def theta(self) -> float | None:
        """Rotation under the combination itself (λ = 1)."""
        return self.rotation_at(1.0)

    @property
    def K_s(self) -> float:
        """Secant stiffness under the combination, M / θ (λ = 1) [N·mm/rad]: the spring
        of the support for the global model."""
        theta = self.theta
        return abs(self.M) / theta if theta else 0.0

    @property
    def K_i(self) -> float:
        """Initial stiffness, secant to the first point [N·mm/rad]."""
        for t, m in self.points[1:]:
            if t > 0:
                return abs(m) / t
        return 0.0


def _far_nodes(m: TrussFemModel) -> tuple[int, int, float]:
    """Nodes of the far face of the column, on its axis, at the top and bottom bolt
    rows, and the distance between them."""
    c = m.nodes[m.column - 1].reshape(-1, 3)
    ids = m.column.reshape(-1)
    x0 = c[:, 0].min()
    far = np.unique(ids[np.abs(c[:, 0] - x0) < EPS])
    xyz = m.nodes[far - 1]
    zs = [b.z for b in m.bolts]

    def nearest(z: float) -> int:
        d = np.abs(xyz[:, 2] - z) + 10 * np.abs(xyz[:, 1])
        return int(far[np.argmin(d)])

    top, bottom = nearest(max(zs)), nearest(min(zs))
    return top, bottom, float(m.nodes[top - 1, 2] - m.nodes[bottom - 1, 2])


def _rotation(u: dict, m: TrussFemModel, far: tuple[int, int, float]) -> float:
    """Rotation of the truss plate relative to the column (positive opening at the top
    row)."""
    n = len(m.nodes)
    top_z, bot_z = max(b.z for b in m.bolts), min(b.z for b in m.bolts)
    tops = [k for k, b in enumerate(m.bolts) if b.z == top_z]
    bots = [k for k, b in enumerate(m.bolts) if b.z == bot_z]

    def ux(ks: list[int]) -> float:
        vals = [u[n + 4 * k + 3][0] for k in ks if n + 4 * k + 3 in u]
        return float(np.mean(vals)) if vals else 0.0

    plate = (ux(tops) - ux(bots)) / (top_z - bot_z) if top_z > bot_z else 0.0
    a, b, dz = far
    column = (u[a][0] - u[b][0]) / dz if a in u and b in u and dz else 0.0
    return plate - column


def moment_rotation(conn, combo, workdir: str | Path, *, ccx: str | None = None,
                    threads: int | None = None, reuse: bool = True, cancel=None,
                    progress=None, fast: bool = False, size: float | None = None,
                    settings=None, started=None) -> TrussCurve:
    """Solve the moment-rotation curve of the support under ``combo`` (see TrussCurve).
    ``conn`` is a (TrussSupport, member geometry) pair."""
    from openconex.connections.truss.support import resultant

    from openfemconex.results import read_dat_history
    from openfemconex.runner import read_run, run_ccx
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(text)

    support, geometry = conn
    if size is None and settings is not None and getattr(settings, "size_fine", None):
        size = settings.size_fine
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = build_model(support, geometry, size, fast)
    base = fem_loads(support, combo)
    factor = curve_factor(support, combo)
    loads = FemLoads(CURVE, {k: tuple(factor * v for v in vals)
                             for k, vals in base.members.items()},
                     factor * base.P, base.method)
    far = _far_nodes(m)
    stem = file_stem(CURVE)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    # the curve stops where the joint yields: no long creep of tiny increments there.
    # One step, so the contacts of an HSS column keep the first σ∞: it matters only at the
    # foot of the curve
    write_inp(inp, m, loads, increments=200, initial=0.04, max_increment=0.04,
              min_increment=2e-3, extra_print=[far[0], far[1]],
              stages=contact_stages(m)[:1])
    if started is not None:
        started(CURVE, workdir / f"{stem}.sta")
    dat = inp.with_suffix(".dat")
    if reuse and previous == inp.read_text() and dat.exists():
        stage("Los datos no cambiaron: se reutiliza la solución anterior")
        run = read_run(inp)
    else:
        stage("CalculiX resolviendo")
        run = run_ccx(inp, threads=threads, executable=ccx, cancel=cancel)
    stage("Leyendo los resultados")
    refs = read_dat_history(dat, "displacements/BOLTREF")
    cols = read_dat_history(dat, "displacements/FARNODES")
    R = resultant(support, combo.forces())
    M = abs(R.M)
    points, tensions = [(0.0, 0.0)], [0.0]
    for k, (time, u) in enumerate(refs):
        both = dict(u)
        if k < len(cols):
            both.update(cols[k][1])
        points.append((float(abs(_rotation(both, m, far))), float(time * factor * M)))
        t, _ = bolt_forces(u, m, combo.method)
        tensions.append(float(max(t, default=0.0)))
    bolt = support.bolts.bolt
    rupture = BOLTS[bolt.grade].Fnt * math.pi * bolt.diameter ** 2 / 4
    return TrussCurve(combo.name, M, points, tensions, rupture, run.converged, factor)


def governing_combination(conn: TrussSupport, combos: list):
    """The combination with the largest resultant moment at the bolts (the default of
    the curve)."""
    from openconex.connections.truss.support import resultant

    loaded = [c for c in combos if c.any_load()]
    return max(loaded, key=lambda c: abs(resultant(conn, c.forces()).M), default=None)


def curve_figure(curve: TrussCurve, path: str | Path, units=None,
                 size: tuple[float, float] = (6.4, 4.2)) -> Path:
    """PNG of the curve with the moment of the combination and the first bolt rupture."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from openconex.report.builder import fmt
    from openconex.units import UnitSystem

    from openfemconex.i18n import tr

    units = units or UnitSystem()
    value, unit = fmt(1e6, Kind.MOMENT, units, 6).split(maxsplit=1)
    k = float(value) / 1e6
    th = [1000 * t for t, _ in curve.points]
    ms = [k * mm for _, mm in curve.points]
    fig, ax = plt.subplots(figsize=size, dpi=150)
    try:
        ax.plot(th, ms, color="#1f5fa8", lw=2, marker="o", ms=2.5, label="CalculiX")
        ax.axhline(k * curve.M, color="#2e9e4f", lw=1.2, ls="--",
                   label=tr("momento de la combinación {c}", c=curve.combo))
        if curve.lambda_bolt is not None:
            ax.axhline(k * curve.M * curve.lambda_bolt, color="#d03040", lw=1,
                       label=tr("rotura del primer perno (λ = {l})",
                                l=f"{curve.lambda_bolt:.2f}"))
        ax.set_xlabel(tr("Giro del apoyo [mrad]"))
        ax.set_ylabel(tr("Momento [{unit}]", unit=unit))
        ax.set_xlim(left=0)
        ax.set_ylim(bottom=0, top=max(ms + [k * curve.M]) * 1.15)
        ax.grid(True, color="#dddddd", lw=0.6)
        ax.legend(fontsize=7, loc="lower right")
        fig.tight_layout()
        fig.savefig(path)
    finally:
        plt.close(fig)
    return Path(path)


def curve_blocks(curve: TrussCurve, units, figure: str = "") -> list:
    """Report blocks of the curve: stiffness for the global model and what limits it."""
    from openconex.report.builder import fmt

    from openfemconex.i18n import tr

    theta = curve.theta
    rows = [["Combinación", curve.combo],
            ["Momento de la combinación en el centro de los pernos M",
             fmt(curve.M, Kind.MOMENT, units)],
            ["Giro con la combinación θ", f"{theta:.5f} rad" if theta else "—"],
            ["Rigidez secante K_s = M/θ (resorte del apoyo en el modelo global)",
             fmt(curve.K_s, Kind.MOMENT, units) + " / rad"],
            ["Rigidez inicial K_i", fmt(curve.K_i, Kind.MOMENT, units) + " / rad"],
            [tr("Factor de carga alcanzado λ_u ({limit})", limit=tr(curve.limit)),
             f"{curve.lambda_u:.2f}"],
            ["Rotura del primer perno a tracción (F_nt A_b)",
             f"λ = {curve.lambda_bolt:.2f}" if curve.lambda_bolt is not None
             else "no se alcanza"]]
    out = [("h2", CURVE),
           ("p", tr("Las fuerzas de la combinación crecen en proporción hasta {factor} "
                    "veces; el giro es el de la placa de armadura respecto de la columna "
                    "entre las filas extremas de pernos (sin la flexión de la columna). Los "
                    "pernos siguen su ley lineal: su rotura se marca donde el más traccionado "
                    "llega a F_nt A_b. K_s es el resorte de giro del apoyo para el modelo de "
                    "la armadura.", factor=f"{curve.factor:g}"), "note"),
           ("table", ["Resultado", "Valor"], rows, {1})]
    if not curve.converged:
        out.append(("p", "La curva se detuvo antes del factor previsto: el último punto es "
                         "el último incremento resuelto.", "ng"))
    if figure:
        out.append(("figs", CURVE, [(CURVE, figure)], False))
    return out
