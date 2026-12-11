# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a moment connection with the beam flanges CJP-welded to the column
flange (AISC Design Example II.B-3, WUF-W and RBS of AISC 358-22).

The model follows the connection as built, made of hexahedra (C3D8I) on tensor grids:

* the **column**: a W segment (axis z) one column depth (at least one beam depth) above
  and below the beam, both ends fixed: the flange the beam frames to, the web, the far
  flange and, when the project has them, the **continuity plates** at the beam flanges
  and the **doubler plate** on the web in the panel zone, sharing the nodes of the
  column (welded all along);
* the **beam** from the column face, two depths past the connection, its end section a
  rigid face where the forces are applied (shear, moment and axial force that give V,
  M and P at the column face). The **CJP welds** of the flanges are the flange ends
  sharing the nodes of the column face (a CJP weld with matching filler metal is the
  flange itself). The web stops short of the face (1/2 in.) except in WUF-W, where it
  is CJP-welded too, and the **weld access holes** are cut out of the web next to each
  flange. In RBS the flanges are cut in a circular arc with a, b and c of the data.
  Past one beam depth beyond the connection the beam stays elastic;
* the **web plate**, welded to the column face by its edge (stiff springs between each
  node of the edge and the face node at the same place; their forces give the line force
  of the two fillets) and bolted to the beam web: the nodes of each hole are rigid
  bodies joined by springs with the first stiffness of the bolt law of AISC Manual
  Part 7 in the plane of the web and a stiff clamp across it. In WUF-W the plate is
  welded to the web as well (its face shares the nodes of the web);
* the top flange is braced laterally along its centre line (a floor) and the end
  section of the beam is held against lateral movement and twist;
* steel elastic-plastic (bilinear, as in the other models).

Axes: x along the beam from the column face, y across (the web plate on the +y side),
z up with z = 0 at mid-depth of the beam. Units: N, mm.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.connections.moment.fr_moment import ColumnFace, FlangeDetail, MomentConnection
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.units import Kind

from openfemconex.checks import CURRENT, Edition, _calc, fillet_weld_line
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_tab_fem import (
    K_CLAMP,
    STRAIN_LIMIT,
    _graded,
    _Grid,
    _lines,
    _strain,
    bolt_stiffness,
    design_strength,
)
from openfemconex.splice_fem import _set
from openfemconex.verdict import unconverged

__all__ = ["WMFemModel", "FemLoads", "FemResult", "FemSide", "build_model", "fem_checks",
           "has_fem", "moment_rotation", "solve_combination", "write_inp", "write_vtu"]

INCH = 25.4
EPS = 1e-3
BEAM, COLUMN, PLATE, CONTINUITY, DOUBLER = 1, 2, 3, 4, 5
"""Part numbers (cell data ``part`` of the .vtu)."""
PART_NAMES = {BEAM: "viga", COLUMN: "columna", PLATE: "placa del alma",
              CONTINUITY: "placas de continuidad", DOUBLER: "placa doble"}
WEB_GAP = 0.5 * INCH
"""Gap between the column face and the end of the beam web (not welded) [mm]."""
WELD_STIFFNESS = 20.0
"""Stiffness of each weld spring of the web plate, in each direction, times E·h."""
P = "moment"
CURVE = "curva_momento_rotacion"
"""File name of the CalculiX run of the moment-rotation curve."""


def has_fem(mc: MomentConnection) -> bool:
    """Whether the connection has a CalculiX model: CJP-welded flanges (II.B-3, WUF-W,
    RBS) to a column flange no narrower than the beam flange. Flange plates and the
    beam framing to the column web stay analytic for now."""
    return (mc.detail is FlangeDetail.WELDED_FLANGE and mc.support is ColumnFace.FLANGE
            and mc.web is not None and mc.beam.bf <= mc.column.bf + EPS)


def _wuf_w(mc: MomentConnection) -> bool:
    return mc.seismic is not None and mc.seismic.connection.value == "wuf_w"


def _rbs(mc: MomentConnection) -> tuple[float, float, float] | None:
    s = mc.seismic
    if s is None or s.connection.value != "rbs" or s.rbs_b <= 0 or s.rbs_c <= 0:
        return None
    return s.rbs_a, s.rbs_b, s.rbs_c


def rbs_cut(x: float, a: float, b: float, c: float) -> float:
    """Depth of the circular RBS cut at x [mm] (0 outside it): the arc through the two
    ends of the cut with depth c at its centre."""
    if not a < x < a + b:
        return 0.0
    R = (4 * c ** 2 + b ** 2) / (8 * c)
    dx = x - (a + b / 2)
    return max(c - (R - math.sqrt(max(R ** 2 - dx ** 2, 0.0))), 0.0)


def web_bolt_line(mc: MomentConnection) -> float:
    """Distance from the column face to the bolt line of the web plate (as the 3D view)."""
    from openfemconex.wm_scene import web_bolt_line as line

    return line(mc)


def web_bolts(mc: MomentConnection) -> list[tuple[float, float]]:
    """(x, z) of the bolts of the web plate, top to bottom."""
    w = mc.web
    assert w is not None
    z_top = w.length / 2 - (w.length - w.lev - (w.rows - 1) * w.spacing)
    xb = web_bolt_line(mc)
    return [(xb, z_top - i * w.spacing) for i in range(w.rows)]


def _hole(mc: MomentConnection) -> tuple[float, float]:
    """(length, height) of the weld access holes; the §J1.6 minimums without data."""
    tw = mc.beam.tw
    if mc.access_hole is not None and mc.access_hole.length > 0:
        return mc.access_hole.length, mc.access_hole.height
    return max(1.5 * tw, 1.5 * INCH), min(max(tw, 0.75 * INCH), 2 * INCH)


@dataclass
class Bolt:
    x: float
    z: float
    plate: np.ndarray
    """Nodes of the hole in the web plate."""
    web: np.ndarray
    """Nodes of the hole in the beam web."""
    r_ult: float
    """Nominal strength of the bolt in shear [N]: its shear plane or bearing."""


@dataclass
class WMFemModel:
    """Mesh, sets and data of the CalculiX model of one welded moment connection."""

    nodes: np.ndarray
    beam: np.ndarray
    """Connectivity (one-based node ids) of the beam hexahedra."""
    beam_elastic: np.ndarray
    """Mask over ``beam``: the cells kept elastic (far from the connection)."""
    column: np.ndarray
    column_region: np.ndarray
    """Region of each column cell: 0 flanges, 1 web, 2 continuity plates, 3 doubler."""
    plate: np.ndarray
    bolts: list[Bolt]
    weld: list[tuple[int, int]]
    """(plate node, column node) pairs of the weld of the web plate to the column."""
    beam_end: np.ndarray
    column_ends: np.ndarray
    brace: np.ndarray
    length: float
    """Beam length from the column face to its loaded end [mm]."""
    size: float
    beam_steel: Steel
    column_steel: Steel
    plate_steel: Steel
    weld_size: float
    FEXX: float
    plate_length: float
    reach: float
    """Distance from the column face to the end of the connection (plate, holes, RBS)."""
    rotation_x: float
    """Section of the beam where its rotation is measured [mm]."""
    sections: dict[str, np.ndarray] = field(default_factory=dict)
    """Node sets of the rotation of the curve: ``top``/``bottom`` (beam flanges at
    rotation_x), ``face_top``/``face_bottom`` (column face at the beam flanges, on the
    web line), ``near``/``far`` (column flanges at the beam axis)."""
    EI: float = 0.0
    """Strong-axis stiffness of the beam as meshed [N·mm²]."""

    @property
    def weld_k(self) -> float:
        return WELD_STIFFNESS * E_STEEL * self.size

    @property
    def continuity(self) -> np.ndarray:
        return self.column[self.column_region == 2]

    @property
    def doubler(self) -> np.ndarray:
        return self.column[self.column_region == 3]


def _steel(shape) -> Steel:
    m = shape.material
    return Steel(m.Fy, m.Fu)


def _bolt_r_ult(mc: MomentConnection) -> float:
    w = mc.web
    assert w is not None
    b = w.bolt
    k = 2.4 if mc.deformation_considered else 3.0
    beam_Fu = mc.beam.material.Fu
    return min(b.Fnv * b.area, k * b.diameter * w.thickness * w.Fu,
               k * b.diameter * mc.beam.tw * beam_Fu)


def _merge(values, size: float, required=()) -> list[float]:
    """Sorted lines with every ``required`` value kept exactly and the others dropped
    when closer than 0.15 ``size`` to a kept one."""
    req = sorted({round(v, 4) for v in required})
    out = list(req)
    for v in sorted({round(v, 4) for v in values}):
        if all(abs(v - r) > 0.15 * size for r in out):
            out.append(v)
    return sorted(out)


def _fill(grid: _Grid, xs, ys, zs, tag) -> list[int]:
    """``grid.fill`` keeping the tag of each cell (``tag`` returns None to skip)."""
    tags: list[int] = []

    def keep(cx: float, cy: float, cz: float) -> bool:
        t = tag(cx, cy, cz)
        if t is None:
            return False
        tags.append(t)
        return True

    grid.fill(xs, ys, zs, keep)
    return tags


def build_model(mc: MomentConnection, size: float | None = None,
                fast: bool = False) -> WMFemModel:
    """Hexahedra of the column, the beam and the web plate (see the module)."""
    if not has_fem(mc):
        raise ValueError("este tipo de conexión no tiene modelo CalculiX")
    b, col, w = mc.beam, mc.column, mc.web
    assert w is not None
    d, bf, tf, tw = b.d, b.bf, b.tf, b.tw
    dc, bfc, tfc, twc = col.d, col.bf, col.tf, col.tw
    db = w.bolt.diameter
    h = size or max(db / 2.5, min(tf, 12.0), 8.0)
    if fast:
        h *= 1.6
    r = db / 2
    wuf = _wuf_w(mc)
    rbs = _rbs(mc)
    hole_l, hole_h = _hole(mc)
    web_start = 0.0 if wuf else WEB_GAP
    xb = web_bolt_line(mc)
    W = xb + w.leh
    bolts_xz = web_bolts(mc)
    zp0, zp1 = -w.length / 2, w.length / 2
    tp = w.thickness
    reach = max(W, hole_l, (rbs[0] + rbs[1]) if rbs else 0.0)
    x_fine = reach + d / 2
    L = x_fine + d
    nodes: list = []
    # ------------------------------------------------------------ common lines
    tcp = mc.continuity_plate
    td = mc.doubler_plate
    z_cp = []
    if tcp > 0:
        for zc in (d / 2 - tf / 2, -d / 2 + tf / 2):
            z_cp += [zc - tcp / 2, zc + tcp / 2]
    half = (bf - tw) / 2
    y_req = [-bf / 2, -bf / 2 + half / 3, -bf / 2 + 2 * half / 3, -tw / 2, 0.0, tw / 2,
             tw / 2 + half / 3, tw / 2 + 2 * half / 3, bf / 2, tw / 2 + tp]
    y_col = [-bfc / 2, bfc / 2, -twc / 2, twc / 2] + ([twc / 2 + td] if td > 0 else [])
    ys = _merge(y_col, h, y_req)
    ys = _lines(ys, -bfc / 2, bfc / 2, 2 * h)
    ys = _merge(ys, h, y_req + y_col)
    z_holes = [d / 2 - tf - hole_h, -d / 2 + tf + hole_h]
    z_req = [-d / 2, -d / 2 + tf, d / 2 - tf, d / 2, zp0, zp1, *z_holes, *z_cp,
             *[z + f * r for _, z in bolts_xz for f in (-1, 0, 1)]]
    zf = _lines(z_req, -d / 2, d / 2, h)
    zf = _merge(zf, h, z_req)
    ext = max(dc, d)
    up = _graded(d / 2, d / 2 + ext, 1.5 * h, largest=max(dc / 3, 4 * h))
    zs_col = sorted({*[round(v, 4) for v in zf], *[round(v, 4) for v in up],
                     *[round(-v, 4) for v in up]})
    # ------------------------------------------------------------ column
    column = _Grid(nodes, 1)
    xs_col = sorted({round(v, 4) for v in
                     [-dc, -dc + tfc, -tfc, 0.0]
                     + _lines([], -dc + tfc, -tfc, max(2 * h, (dc - 2 * tfc) / 6))})
    zc_lo, zc_hi = -d / 2 - (tcp if tcp > 0 else 0.0), d / 2 + (tcp if tcp > 0 else 0.0)

    def column_tag(cx: float, cy: float, cz: float) -> int | None:
        if abs(cy) < bfc / 2 and (cx > -tfc or cx < -dc + tfc):
            return 0
        if abs(cy) < twc / 2:
            return 1
        if not -dc + tfc < cx < -tfc:
            return None
        if tcp > 0 and abs(cy) < bfc / 2 and any(
                z_cp[i] < cz < z_cp[i + 1] for i in range(0, len(z_cp), 2)):
            return 2
        if td > 0 and twc / 2 < cy < twc / 2 + td and zc_lo < cz < zc_hi:
            return 3
        return None

    col_tags = _fill(column, xs_col, ys, zs_col, column_tag)
    coords = np.array(nodes, dtype=float)
    col_ids = np.array(sorted(column.ids.values()))
    cc = coords[col_ids - 1]
    column_ends = col_ids[(np.abs(cc[:, 2] - zs_col[0]) < EPS)
                          | (np.abs(cc[:, 2] - zs_col[-1]) < EPS)]
    face = {(round(float(c[1]), 4), round(float(c[2]), 4)): int(i)
            for i, c in zip(col_ids, cc) if abs(c[0]) < EPS}
    # ------------------------------------------------------------ beam
    beam = _Grid(nodes, len(nodes) + 1)
    for (y, z), nid in face.items():
        in_flange = abs(y) <= bf / 2 + EPS and abs(z) >= d / 2 - tf - EPS
        in_web = wuf and abs(y) <= tw / 2 + EPS and abs(z) <= d / 2 - tf + EPS
        if in_flange or in_web:
            beam.ids[(0.0, y, z)] = nid
    x_req = [0.0, web_start, hole_l, W, xb - r, xb, xb + r]
    if rbs:
        a_, b_, _ = rbs
        x_req += [a_, a_ + b_ / 2, a_ + b_]
    xb_lines = _lines(x_req, 0.0, x_fine, h)
    xb_lines = _merge(xb_lines, h, x_req)
    xb_lines += _graded(x_fine, L, 1.5 * h, largest=max(d / 3, 4 * h))
    yb = [v for v in ys if -bf / 2 - EPS <= v <= bf / 2 + EPS]

    def beam_tag(cx: float, cy: float, cz: float) -> int | None:
        if abs(cz) > d / 2 - tf:
            if abs(cy) >= bf / 2:
                return None
            if rbs and abs(cy) > bf / 2 - rbs_cut(cx, *rbs):
                return None
            return 0
        if abs(cy) >= tw / 2 or cx < web_start:
            return None
        if cx < hole_l and abs(cz) > d / 2 - tf - hole_h:
            return None
        return 0

    _fill(beam, xb_lines, yb, zf, beam_tag)
    # ------------------------------------------------------------ web plate
    plate = _Grid(nodes, len(nodes) + 1)
    coords = np.array(nodes, dtype=float)
    beam_ids = np.array(sorted(set(beam.ids.values())))
    if wuf:  # welded to the web all around: the plate shares the face of the web
        bc = coords[beam_ids - 1]
        on = (np.abs(bc[:, 1] - tw / 2) < EPS) & (bc[:, 0] <= W + EPS) \
            & (bc[:, 2] >= zp0 - EPS) & (bc[:, 2] <= zp1 + EPS)
        for nid, c in zip(beam_ids[on], bc[on]):
            plate.ids[(round(float(c[0]), 4), round(float(c[1]), 4),
                       round(float(c[2]), 4))] = int(nid)
    xp = [v for v in xb_lines if v <= W + EPS]
    zp = [v for v in zf if zp0 - EPS <= v <= zp1 + EPS]
    plate.fill(xp, [tw / 2, tw / 2 + tp], zp, lambda cx, cy, cz: True)
    coords = np.array(nodes, dtype=float)
    plate_ids = np.array(sorted(set(plate.ids.values()) - set(beam.ids.values())))
    # the weld: each node of the plate edge on the column face, tied to the face node
    weld = []
    for nid in plate_ids:
        x, y, z = coords[nid - 1]
        if abs(x) < EPS:
            partner = face.get((round(float(y), 4), round(float(z), 4)))
            if partner:
                weld.append((int(nid), partner))
    # bolts (not in WUF-W, where the plate is welded to the web)
    bolts = []
    if not wuf:
        web_ids = beam_ids[np.abs(coords[beam_ids - 1, 1]) <= tw / 2 + EPS]
        r_ult = _bolt_r_ult(mc)
        for x, z in bolts_xz:
            def near(ids: np.ndarray) -> np.ndarray:
                c = coords[ids - 1]
                return ids[(np.abs(c[:, 0] - x) <= r + EPS) & (np.abs(c[:, 2] - z) <= r + EPS)]

            bolts.append(Bolt(x, z, near(plate_ids), near(web_ids), r_ult))
    # ------------------------------------------------------------ sets
    bc = coords[beam_ids - 1]
    beam_end = beam_ids[np.abs(bc[:, 0] - L) < EPS]
    brace = beam_ids[(np.abs(bc[:, 1]) < EPS) & (np.abs(bc[:, 2] - d / 2) < EPS)
                     & (bc[:, 0] < L - EPS)]
    beam_cells = np.array(beam.cells, dtype=int)
    beam_elastic = coords[beam_cells - 1, 0].mean(axis=1) > x_fine + d / 2
    x_rot = min(xb_lines, key=lambda v: abs(v - (reach + d / 4)))

    def at(ids: np.ndarray, x: float, y: float, z: float) -> np.ndarray:
        c = coords[ids - 1]
        return ids[(np.abs(c[:, 0] - x) < EPS) & (np.abs(c[:, 1] - y) < EPS)
                   & (np.abs(c[:, 2] - z) < EPS)]

    z_near = min(zs_col, key=lambda v: abs(v))
    sections = {
        "top": at(beam_ids, x_rot, 0.0, d / 2), "bottom": at(beam_ids, x_rot, 0.0, -d / 2),
        "face_top": at(col_ids, 0.0, 0.0, d / 2), "face_bottom": at(col_ids, 0.0, 0.0, -d / 2),
        "near": at(col_ids, 0.0, 0.0, z_near), "far": at(col_ids, -dc, 0.0, z_near),
    }
    I = (bf * d ** 3 - (bf - tw) * (d - 2 * tf) ** 3) / 12
    return WMFemModel(
        nodes=coords, beam=beam_cells, beam_elastic=beam_elastic,
        column=np.array(column.cells, dtype=int), column_region=np.array(col_tags, dtype=int),
        plate=np.array(plate.cells, dtype=int), bolts=bolts, weld=weld,
        beam_end=beam_end, column_ends=column_ends, brace=brace, length=L, size=h,
        beam_steel=_steel(b), column_steel=_steel(col), plate_steel=Steel(w.Fy, w.Fu),
        weld_size=w.weld, FEXX=mc.FEXX, plate_length=w.length, reach=reach,
        rotation_x=float(x_rot), sections=sections, EI=E_STEEL * I)


# ------------------------------------------------------------------------- the deck
@dataclass(frozen=True)
class FemLoads:
    name: str
    V: float = 0.0
    """Beam shear at the column face [N] (the beam end load, positive downwards)."""
    M: float = 0.0
    """Moment at the column face [N·mm], positive with the top flange in tension."""
    P: float = 0.0
    """Axial force [N], positive in compression."""
    method: Method = Method.LRFD


def end_loads(m: WMFemModel, loads: FemLoads) -> dict[tuple[str, int], float]:
    """Forces (``ref``) and moment (``rot``) at the end section of the beam that give V,
    M and P at the column face. A downward end load V gives V·L of hogging moment at
    the face; a positive rotation about y moves the top of the section away from the
    column (top flange in tension)."""
    return {("ref", 3): -loads.V, ("ref", 1): -loads.P,
            ("rot", 2): loads.M - loads.V * m.length}


def write_inp(path: str | Path, m: WMFemModel, loads: FemLoads, *, increments: int = 200,
              initial: float = 0.25, max_increment: float = 0.5, min_increment: float = 1e-6,
              curve: bool = False) -> Path:
    """The CalculiX deck of one combination. With ``curve`` it is the deck of the
    moment-rotation curve: the moment of ``loads`` alone, small increments, every one
    printed, the beam kept elastic past the connection."""
    from openfemconex.inp import _material

    path = Path(path)
    extra = len(m.nodes)
    with path.open("w") as f:
        f.write("** OpenFEMConex: welded moment connection\n*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(m.nodes, start=1):
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")

        def node(x: float, y: float, z: float) -> int:
            nonlocal extra
            extra += 1
            f.write(f"{extra}, {x:.5f}, {y:.5f}, {z:.5f}\n")
            return extra

        bolt_refs = [[node(bt.x, 0.0, bt.z) for _ in range(4)] for bt in m.bolts]
        end_ref, end_rot = node(m.length, 0.0, 0.0), node(m.length, 0.0, 0.0)
        region = m.column_region
        groups = (("NEARBEAM", m.beam[~m.beam_elastic], "C3D8I"),
                  ("FARBEAM", m.beam[m.beam_elastic], "C3D8"),
                  ("COLFLANGE", m.column[region == 0], "C3D8I"),
                  ("COLWEB", m.column[region == 1], "C3D8I"),
                  ("CONTINUITY", m.column[region == 2], "C3D8I"),
                  ("DOUBLER", m.column[region == 3], "C3D8I"),
                  ("WEBPLATE", m.plate, "C3D8I"))
        eid = 0
        for name, cells, etype in groups:
            if not len(cells):
                continue
            f.write(f"*ELEMENT, TYPE={etype}, ELSET={name}\n")
            for c in cells:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
        for dof in (1, 2, 3):
            f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=WELD{dof}\n")
            for a, b in m.weld:
                eid += 1
                f.write(f"{eid}, {a}, {b}\n")
        if m.bolts:
            for dof in (1, 2, 3):
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=BOLT{dof}\n")
                for ids in bolt_refs:
                    eid += 1
                    f.write(f"{eid}, {ids[0]}, {ids[2]}\n")
        for k, (bt, ids) in enumerate(zip(m.bolts, bolt_refs)):
            for tag, holes, ref, rot in (("P", bt.plate, ids[0], ids[1]),
                                         ("W", bt.web, ids[2], ids[3])):
                _set(f, f"H{tag}{k + 1}", holes)
                f.write(f"*RIGID BODY, NSET=H{tag}{k + 1}, REF NODE={ref}, ROT NODE={rot}\n")
        _set(f, "BEAMEND", m.beam_end)
        f.write(f"*RIGID BODY, NSET=BEAMEND, REF NODE={end_ref}, ROT NODE={end_rot}\n")
        _set(f, "COLENDS", m.column_ends)
        _set(f, "BRACE", m.brace)
        _set(f, "ENDREF", [end_ref, end_rot])
        if m.bolts:
            _set(f, "BOLTREF", [v for ids in bolt_refs for v in (ids[0], ids[2])])
        _set(f, "WELDNODES", sorted({v for pair in m.weld for v in pair}))
        joint = sorted({int(v) for ids in m.sections.values() for v in ids})
        if joint:
            _set(f, "JOINT", joint)
        steels = (("BEAMSTEEL", m.beam_steel), ("COLSTEEL", m.column_steel),
                  ("PLSTEEL", m.plate_steel))
        for name, steel in steels:
            _material(f, name, steel.E, steel.nu, steel.plastic_curve())
        _material(f, "ELASTIC", m.beam_steel.E, m.beam_steel.nu)
        mats = {"NEARBEAM": "BEAMSTEEL", "FARBEAM": "ELASTIC", "COLFLANGE": "COLSTEEL",
                "COLWEB": "COLSTEEL", "CONTINUITY": "PLSTEEL", "DOUBLER": "PLSTEEL",
                "WEBPLATE": "PLSTEEL"}
        for name, cells, _ in groups:
            if len(cells):
                f.write(f"*SOLID SECTION, ELSET={name}, MATERIAL={mats[name]}\n\n")
        for dof in (1, 2, 3):
            f.write(f"*SPRING, ELSET=WELD{dof}\n{dof}, {dof}\n{m.weld_k:.6e}\n")
        if m.bolts:
            k_sh = bolt_stiffness(design_strength(m.bolts[0].r_ult, loads.method))
            for dof in (1, 3):
                f.write(f"*SPRING, ELSET=BOLT{dof}\n{dof}, {dof}\n{k_sh:.6e}\n")
            f.write(f"*SPRING, ELSET=BOLT2\n2, 2\n{K_CLAMP:.6e}\n")
        f.write("*BOUNDARY\nCOLENDS, 1, 3\nBRACE, 2, 2\n")
        f.write(f"{end_ref}, 2, 2\n{end_rot}, 1, 1\n{end_rot}, 3, 3\n")
        if curve:
            increments, initial, max_increment, min_increment = 400, 0.025, 0.05, 1e-3
        f.write(f"*STEP, INC={increments}\n*STATIC\n{initial}, 1.0, {min_increment:g}, "
                f"{max_increment}\n")
        f.write("*CONTROLS, PARAMETERS=TIME INCREMENTATION\n8, 10, 9, 30, 15, 4, 0, 10\n")
        f.write("*CLOAD\n")
        for (which, dof), v in end_loads(m, loads).items():
            if abs(v) > 1e-9:
                f.write(f"{end_ref if which == 'ref' else end_rot}, {dof}, {v:.6e}\n")
        every = ", FREQUENCY=1" if curve else ""
        f.write(f"*NODE PRINT, NSET=ENDREF{every}\nU\n")
        if joint:
            f.write(f"*NODE PRINT, NSET=JOINT{every}\nU\n")
        if m.bolts:
            f.write("*NODE PRINT, NSET=BOLTREF\nU\n")
        f.write("*NODE PRINT, NSET=WELDNODES\nU\n")
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


# ------------------------------------------------------------------------- results
@dataclass
class FemResult:
    """What the checks and the report need from one CalculiX run."""

    converged: bool
    fraction: float
    """Fraction of the load reached."""
    bolt_shear: list[float]
    """Shear of each bolt of the web plate [N] (top to bottom)."""
    weld: tuple[float, float]
    """(normal, shear) force per unit length of the web plate weld where the resultant is
    largest [N/mm], over stretches of a tenth of the plate length (both fillets)."""
    peeq: dict[str, float]
    """Largest equivalent plastic strain (element mean) of each part near the joint."""
    seconds: float = 0.0
    increments: int = 0

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def bolt_shears(u: dict, m: WMFemModel, method: Method) -> list[float]:
    """Shear of each bolt: the first stiffness of the Part 7 law times the slip of the
    plate on the web in the plane of the web."""
    n = len(m.nodes)
    if not m.bolts:
        return []
    k = bolt_stiffness(design_strength(m.bolts[0].r_ult, method))
    out = []
    for i in range(len(m.bolts)):
        a, c = u.get(n + 4 * i + 1), u.get(n + 4 * i + 3)
        if a is None or c is None:
            out.append(0.0)
            continue
        out.append(k * math.hypot(float(a[0] - c[0]), float(a[2] - c[2])))
    return out


def weld_flow(u: dict, m: WMFemModel, parts: int = 10) -> tuple[float, float]:
    """(normal, shear) line force of the web plate weld [N/mm] on the stretch where the
    resultant is largest; the spring forces are summed over stretches of a tenth of the
    plate length (one node alone would show the peak at the corner of a fixed edge).
    Normal: tension positive (the column pulls the plate)."""
    if not m.weld or not u:
        return 0.0, 0.0
    top = m.plate_length / 2
    width = m.plate_length / parts
    sums = np.zeros((parts, 3))
    zero = np.zeros(3)
    for a, b in m.weld:
        f = m.weld_k * (np.asarray(u.get(b, zero)) - np.asarray(u.get(a, zero)))
        z = m.nodes[a - 1, 2]
        k = min(max(int((top - z) / width), 0), parts - 1)
        sums[k] += (-f[0], f[1], f[2])
    flows = sums / width
    normal = flows[:, 0]
    shear = np.hypot(flows[:, 1], flows[:, 2])
    k = int(np.argmax(np.hypot(np.maximum(normal, 0.0), shear)))
    return float(normal[k]), float(shear[k])


def _peeq(frd: dict, m: WMFemModel) -> dict[str, float]:
    n = len(m.nodes)
    peeq = np.zeros(n)
    if "PE" in frd:
        ids, values = frd["PE"]
        keep = ids <= n
        peeq[ids[keep] - 1] = values[keep][:, 0]

    def worst(cells: np.ndarray) -> float:
        return float(peeq[cells - 1].mean(axis=1).max()) if len(cells) else 0.0

    r = m.column_region
    out = {"beam": worst(m.beam[~m.beam_elastic]), "flange": worst(m.column[r == 0]),
           "web": worst(m.column[r == 1]), "plate": worst(m.plate)}
    if (r == 2).any():
        out["continuity"] = worst(m.column[r == 2])
    if (r == 3).any():
        out["doubler"] = worst(m.column[r == 3])
    return out


def read_result(base: Path, m: WMFemModel, run, method: Method = Method.LRFD) -> FemResult:
    from openfemconex.results import read_dat, read_frd

    dat = read_dat(base.with_suffix(".dat"))
    shears = bolt_shears(dat.get("displacements/BOLTREF", {}), m, method)
    weld = weld_flow(dat.get("displacements/WELDNODES", {}), m)
    frd = read_frd(base.with_suffix(".frd"))
    return FemResult(run.converged, run.step_time if run.step == 1 else 0.0, shears, weld,
                     _peeq(frd, m), run.seconds, run.increments)


def write_vtu(path: Path, m: WMFemModel, frd: Path | None) -> Path:
    from openfemconex.results import read_frd, von_mises
    from openfemconex.vtk import _array

    n = len(m.nodes)
    region = m.column_region
    blocks_ = [(m.beam, BEAM), (m.column[region <= 1], COLUMN), (m.plate, PLATE),
               (m.column[region == 2], CONTINUITY), (m.column[region == 3], DOUBLER)]
    conn = np.vstack([c for c, _ in blocks_ if len(c)]) - 1
    part = np.concatenate([np.full(len(c), p) for c, p in blocks_ if len(c)])
    near = np.concatenate([~m.beam_elastic,
                           np.ones(len(conn) - len(m.beam), bool)]).astype(int)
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
def _bolt_check(mc: MomentConnection, res: FemResult, ed: Edition, combo: str,
                method: Method) -> CheckResult | None:
    """The most loaded bolt of the web plate: its FEM shear against the available
    strength of one bolt (shear, or bearing on the plate or the web, §J3.7, §J3.11)."""
    if not res.bolt_shear:
        return None
    clause = f"{ed.aisc} J3.7, J3.11; FEM"
    c = _calc(method, combo)
    V = c.step("V", r"\text{FEM: cortante del perno más exigido}", max(res.bolt_shear),
               Kind.FORCE, "FEM")
    rn = c.step("R_n", r"\min(F_{nv}A_b,\ 2.4 d t F_u)", _bolt_r_ult(mc), Kind.FORCE, clause)
    from openconex.kernel.design import Resistance

    cap = c.available(rn, Resistance(0.75, 2.00), Kind.FORCE, clause, "R_n")
    return c.result(f"{P}.fem_web_bolt", clause, V, cap, Kind.FORCE)


def _weld_check(mc: MomentConnection, res: FemResult, m: WMFemModel, ed: Edition,
                combo: str, method: Method) -> CheckResult | None:
    if m.weld_size <= 0:
        return None
    normal, shear = res.weld
    r = fillet_weld_line(normal, shear, m.weld_size, m.FEXX, 2, ed, method, combo)
    return r.model_copy(update={"id": f"{P}.fem_web_plate_weld",
                                "text_id": f"check.{P}.fem_web_plate_weld"})


def fem_checks(mc: MomentConnection, res: FemResult, m: WMFemModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    """Checks with the forces and strains of the FEM of one combination. The CJP welds
    of the flanges are the flanges themselves (matching filler metal): their strain is
    that of the beam."""
    label = f"{combo} · FEM"
    out = [r for r in (_bolt_check(mc, res, ed, label, method),
                       _weld_check(mc, res, m, ed, label, method)) if r is not None]
    for key, id_ in (("beam", f"{P}.fem_beam_strain"),
                     ("plate", f"{P}.fem_web_plate_strain"),
                     ("flange", "end_plate.fem_flange_strain"),
                     ("web", "end_plate.fem_column_web_strain"),
                     ("continuity", "end_plate.fem_continuity_strain"),
                     ("doubler", "end_plate.fem_doubler_strain")):
        if key in res.peeq:
            out.append(_strain(id_, res.peeq[key], strain_limit, label))
    if not res.converged:
        out.append(unconverged("end_plate.fem_converged", res.fraction, label, method))
    return out


# ------------------------------------------------------------------------- solve
@dataclass
class FemSide:
    """FEM of one combination (the name keeps the shape of the other connections)."""

    side: str
    combo: str
    results: FemResult
    model: WMFemModel
    checks: list[CheckResult] = field(default_factory=list)
    vtu: Path | None = None


def _run(m: WMFemModel, loads: FemLoads, inp: Path, *, ccx, threads, reuse, cancel,
         stage, started=None, curve: bool = False):
    from openfemconex.i18n import tr
    from openfemconex.runner import read_run, run_ccx

    previous = inp.read_text() if inp.exists() else None
    stage(tr("Escribiendo el archivo de CalculiX (.inp)"))
    write_inp(inp, m, loads, curve=curve)
    done = inp.with_suffix(".json")
    if started is not None:
        started(loads.name, inp.with_suffix(".sta"))
    frd = inp.with_suffix(".frd")
    solved = done.exists() and frd.exists() and done.stat().st_mtime >= frd.stat().st_mtime
    if reuse and solved and previous == inp.read_text():
        stage(tr("Los datos no cambiaron: se reutiliza la solución anterior"))
        return read_run(inp, 1)
    stage(tr("CalculiX resolviendo"))
    return run_ccx(inp, steps=1, threads=threads, executable=ccx, cancel=cancel)


def solve_combination(mc: MomentConnection, combo, workdir: str | Path, *,
                      ed: Edition = CURRENT, ccx: str | None = None,
                      threads: int | None = None, reuse: bool = True, cancel=None,
                      progress=None, fast: bool = False, size: float | None = None,
                      strain_limit: float = STRAIN_LIMIT, started=None,
                      settings=None) -> list[FemSide]:
    """Solve one combination (``end_plate_project.Combination``) with CalculiX."""
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    if size is None and settings is not None and getattr(settings, "size_fine", None):
        size = settings.size_fine
    if settings is not None and getattr(settings, "fast", False):
        fast = True

    def stage(text: str) -> None:
        if progress is not None:
            progress(text)

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    if not (combo.V or combo.M or combo.P) or not has_fem(mc):
        return []
    stage(tr("Generando la malla"))
    m = build_model(mc, size, fast)
    stem = file_stem(combo.name)
    inp = workdir / f"{stem}.inp"
    loads = FemLoads(combo.name, combo.V, combo.M, combo.P, combo.method)
    run = _run(m, loads, inp, ccx=ccx, threads=threads, reuse=reuse, cancel=cancel,
               stage=stage, started=started)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage(tr("Leyendo los resultados"))
    res = read_result(run.base, m, run, combo.method)
    inp.with_suffix(".json").write_text(json.dumps(res.to_dict(), indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, inp.with_suffix(".frd"))
    return [FemSide("viga", combo.name, res, m,
                    fem_checks(mc, res, m, ed, combo.name, combo.method, strain_limit), vtu)]


# ------------------------------------------------------------------------- the curve
def _rotations(m: WMFemModel, u: dict) -> tuple[float, float, float]:
    """(beam, column section, column face) rotations about y [rad] from the displacements
    of the joint sets, positive with the top of the beam moving away from the column."""
    def mean(name: str, dof: int) -> float:
        ids = [int(i) for i in m.sections.get(name, []) if int(i) in u]
        return float(np.mean([u[i][dof] for i in ids])) if ids else 0.0

    def coord(name: str, axis: int, default: float) -> float:
        ids = m.sections.get(name, [])
        return float(m.nodes[ids[0] - 1, axis]) if len(ids) else default

    d_beam = coord("top", 2, 0.5) - coord("bottom", 2, -0.5)
    beam = (mean("top", 0) - mean("bottom", 0)) / d_beam
    face = (mean("face_top", 0) - mean("face_bottom", 0)) / d_beam
    x_near, x_far = coord("near", 0, 0.0), coord("far", 0, -1.0)
    # a section of the column (normal z) turning by θ about y: u_z = −θ·x
    section = -(mean("near", 2) - mean("far", 2)) / (x_near - x_far)
    return beam, section, face


def moment_rotation(mc: MomentConnection, span: float, combos, workdir: str | Path, *,
                    ccx: str | None = None, threads: int | None = None, reuse: bool = True,
                    cancel=None, progress=None, fast: bool = False, settings=None,
                    started=None, factor: float = 1.5, panel_zone: bool = True):
    """Moment-rotation curve (``end_plate_fem.MomentRotation``): a moment alone, up to
    ``factor`` times the largest of the combinations (or the plastic moment of the beam
    without them), in steps of at most 5 %. The rotation is that of the beam section
    just past the connection minus the elastic bending of the beam up to it, relative
    to the column section at the beam axis (``panel_zone``) or to the column face (the
    connection alone); the curve with the other choice is kept in ``other``."""
    from openconex.core.materials import STEELS

    from openfemconex.end_plate_fem import MomentRotation, service_moment
    from openfemconex.results import read_dat_history
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(text)

    size = getattr(settings, "size_fine", None) if settings is not None else None
    fast = fast or bool(getattr(settings, "fast", False))
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    m = build_model(mc, size, fast)
    M_design = max((abs(c.M) for c in combos), default=0.0)
    if M_design <= 0:
        b = mc.beam
        Z = b.bf * b.tf * (b.d - b.tf) + b.tw * (b.d - 2 * b.tf) ** 2 / 4
        M_design = STEELS[b.grade].Fy * Z / factor
    target = factor * M_design
    inp = workdir / f"{file_stem(CURVE)}.inp"
    run = _run(m, FemLoads(CURVE, M=target), inp, ccx=ccx, threads=threads, reuse=reuse,
               cancel=cancel, stage=stage, started=started, curve=True)
    dat = inp.with_suffix(".dat")
    joint = read_dat_history(dat, "displacements/JOINT") if dat.exists() else []
    with_panel, without = [(0.0, 0.0)], [(0.0, 0.0)]
    for t, u in joint:
        if t <= 0 or t * target <= with_panel[-1][1] + 1e-9:
            continue
        M = t * target
        beam, section, face_rot = _rotations(m, u)
        theta = beam - M * m.rotation_x / m.EI
        with_panel.append((theta - section, M))
        without.append((theta - face_rot, M))
    points, other = (with_panel, without) if panel_zone else (without, with_panel)
    frd = inp.with_suffix(".frd")
    vtu = write_vtu(workdir / f"{file_stem(CURVE)}.vtu", m, frd if frd.exists() else None)
    inp.with_suffix(".json").write_text(json.dumps({"points": points}))
    return MomentRotation(points=points, target=target, converged=run.converged, span=span,
                          EI=m.EI, Ms=service_moment(combos), pretension=0.0, vtu=vtu,
                          panel_zone=panel_zone, other=other)
