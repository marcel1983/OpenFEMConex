# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a moment connection to the column flange: beam flanges CJP-welded
(AISC Design Example II.B-3, WUF-W and RBS of AISC 358-22) or flange plates welded
(II.B-2) or bolted (II.B-1, BFP of AISC 358-22).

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
  of the two fillets) and bolted to the beam web: the steel under the head
  of each bolt, around its real hole (:mod:`.holes`), is joined by springs with the first
  stiffness of the bolt law of AISC Manual Part 7 in the plane of the web and a stiff clamp
  across it. In WUF-W the plate is
  welded to the web as well (its face shares the nodes of the web);
* with **flange plates** (II.B-2 welded, II.B-1/BFP bolted) the beam stops 1/2 in. from
  the face and has no access holes; each plate is its own mesh on the outer face of its
  beam flange, welded to the column face with fillets (stiff springs, both fillets) or
  with CJP (bolted plates without a fillet size: shared nodes) and either
  fillet-welded to the flange along its longitudinal (and transverse) welds or bolted to
  it (around their real holes, with Part 7 springs in the plane of the flange, a stiff clamp
  through it). The line force of each plate weld is the FEM resultant spread over the
  whole weld (fillets redistribute, as AISC design assumes);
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
from openfemconex.holes import EDGE, Hole, follow, hole_diameter, open_holes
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

__all__ = ["WMFemModel", "FemLoads", "FemResult", "FemSide", "SeismicPush", "build_model",
           "fem_checks", "has_fem", "moment_rotation", "seismic_push", "solve_combination",
           "write_inp", "write_vtu"]

INCH = 25.4
EPS = 1e-3
BEAM, COLUMN, PLATE, CONTINUITY, DOUBLER, FLANGE_PLATE = 1, 2, 3, 4, 5, 6
"""Part numbers (cell data ``part`` of the .vtu)."""
PART_NAMES = {BEAM: "viga", COLUMN: "columna", PLATE: "placa del alma",
              CONTINUITY: "placas de continuidad", DOUBLER: "placa doble",
              FLANGE_PLATE: "placas de ala"}
WEB_GAP = 0.5 * INCH
"""Gap between the column face and the end of the beam web (not welded) [mm]."""
WELD_STIFFNESS = 20.0
"""Stiffness of each weld spring of the web plate, in each direction, times E·h."""
P = "moment"
CURVE = "curva_momento_rotacion"
"""File name of the CalculiX run of the moment-rotation curve."""
SEISMIC = "ensayo_sismico"
"""File name of the CalculiX run of the seismic criterion (AISC 341 §E3.6b, §E2.6b)."""
HARDENING_STRAIN = 0.15
"""Plastic strain at which the steel of the drift test reaches F_u (as ``Steel``)."""
SEISMIC_MOMENT = 0.80
"""Flexural resistance at the column face required at the drift angle, times M_p."""


def has_fem(mc: MomentConnection) -> bool:
    """Whether the connection has a CalculiX model: CJP-welded flanges (II.B-3, WUF-W,
    RBS) or flange plates, welded (II.B-2) or bolted (II.B-1, BFP), with a web plate, to
    a column flange no narrower than the beam flange and the plates; or CJP flanges to
    connection plates, or flange plates, fitted between the flanges of the column, the
    beam framing to its web (Design Guide 13, Appendix D; not seismic)."""
    if mc.web is None:
        return False
    weak = mc.support is ColumnFace.WEB
    if weak:
        clear = mc.column.d - 2 * mc.column.tf
        if mc.seismic is not None or mc.top is None or mc.beam.bf > clear + EPS:
            return False
        if mc.detail is FlangeDetail.WELDED_FLANGE:
            return mc.top.weld_to_column > 0
    elif mc.detail is FlangeDetail.WELDED_FLANGE:
        return mc.beam.bf <= mc.column.bf + EPS
    plates = flange_plates(mc)
    room = clear if weak else mc.column.bf
    if len(plates) != 2 or any(p.width > room + EPS for p, _ in plates):
        return False
    if weak:
        tip = (mc.column.bf - mc.column.tw) / 2
        if any(p.weld_to_column <= 0 or plate_length(mc, p) <= tip + EPS for p, _ in plates):
            return False
    if mc.detail is FlangeDetail.BOLTED_FLANGE_PLATE:
        return mc.bolt is not None and mc.rows > 0 and mc.gage > 0
    return all(p.weld_to_beam > 0 and p.weld_length > 0 for p, _ in plates)


def flange_plates(mc: MomentConnection) -> list:
    """(plate, +1 top / -1 bottom) of the flange-plated connections; empty for CJP."""
    if mc.detail is FlangeDetail.WELDED_FLANGE or mc.top is None:
        return []
    return [(mc.top, 1.0), (mc.bottom or mc.top, -1.0)]


def setback(mc: MomentConnection) -> float:
    """Gap between the column face and the beam end (as the 3D view)."""
    from openfemconex.wm_scene import setback as gap

    return gap(mc)


def plate_length(mc: MomentConnection, plate) -> float:
    """Length of a flange plate from the column face [mm] (as the 3D view)."""
    if mc.detail is FlangeDetail.BOLTED_FLANGE_PLATE:
        return setback(mc) + mc.beam_lev + (mc.rows - 1) * mc.spacing + mc.plate_lev
    return setback(mc) + plate.weld_length


def flange_bolts(mc: MomentConnection) -> list[tuple[float, float]]:
    """(x, y) of the bolts of each flange plate (bolted flange plates)."""
    if mc.detail is not FlangeDetail.BOLTED_FLANGE_PLATE:
        return []
    x0 = setback(mc) + mc.beam_lev
    return [(x0 + i * mc.spacing, y) for i in range(mc.rows)
            for y in (-mc.gage / 2, mc.gage / 2)]


def welded_web(mc: MomentConnection) -> bool:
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
    """Nodes under the head in the web plate or in a flange plate."""
    web: np.ndarray
    """Nodes under the head in the beam web or flange."""
    r_ult: float
    """Nominal strength of the bolt in shear [N]: its shear plane or bearing."""
    y: float = 0.0
    axis: int = 2
    """Direction of the bolt axis (2: across the web, 3: through a flange plate)."""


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
    flange_plates: np.ndarray = field(default_factory=lambda: np.zeros((0, 8), int))
    """Hexahedra of the flange plates (top and bottom)."""
    fp_steel: Steel | None = None
    fp_column_weld: list[list[tuple[int, int]]] = field(default_factory=list)
    """For each flange plate (top, bottom): (plate node, column node) pairs of its fillet
    welds to the column flange."""
    fp_beam_weld: list[list[tuple[int, int]]] = field(default_factory=list)
    """For each welded flange plate: (plate node, beam node) pairs of its fillet welds to
    the beam flange."""
    fp_data: list[dict] = field(default_factory=list)
    """For each flange plate: sign, width, length, weld sizes and weld geometry."""
    flange_bolts: list[Bolt] = field(default_factory=list)

    @property
    def weld_k(self) -> float:
        return WELD_STIFFNESS * E_STEEL * self.size

    @property
    def all_welds(self) -> list[tuple[int, int]]:
        """Every weld spring pair: web plate, flange plates to the column and the beam."""
        return self.weld + [p for g in self.fp_column_weld + self.fp_beam_weld for p in g]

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


def _fbolt_r_ult(mc: MomentConnection, plate) -> float:
    b = mc.bolt
    assert b is not None
    k = 2.4 if mc.deformation_considered else 3.0
    return min(b.Fnv * b.area, k * b.diameter * plate.thickness * mc.plate_Fu,
               k * b.diameter * mc.beam.tf * mc.beam.material.Fu)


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
    if mc.support is ColumnFace.WEB:
        return _build_weak(mc, size, fast)
    b, col, w = mc.beam, mc.column, mc.web
    assert w is not None
    d, bf, tf, tw = b.d, b.bf, b.tf, b.tw
    dc, bfc, tfc, twc = col.d, col.bf, col.tf, col.tw
    db = w.bolt.diameter
    h = size or max(db / 2.5, min(tf, 12.0), 8.0)
    if fast:
        h *= 1.6
    r = hole_diameter(db) / 2
    r_fl = hole_diameter(mc.bolt.diameter) / 2 if mc.bolt else r
    wuf = welded_web(mc)
    rbs = _rbs(mc)
    plates = flange_plates(mc)
    bolted = mc.detail is FlangeDetail.BOLTED_FLANGE_PLATE
    sb = setback(mc) if plates else 0.0
    hole_l, hole_h = (0.0, 0.0) if plates else _hole(mc)
    web_start = 0.0 if wuf else max(sb, WEB_GAP)
    t_top = plates[0][0].thickness if plates else 0.0
    t_bot = plates[1][0].thickness if plates else 0.0
    z_hi, z_lo = d / 2 + t_top, -d / 2 - t_bot
    fbolts = flange_bolts(mc)
    lengths = [plate_length(mc, p) for p, _ in plates]
    xb = web_bolt_line(mc)
    W = xb + w.leh
    bolts_xz = web_bolts(mc)
    zp0, zp1 = -w.length / 2, w.length / 2
    tp = w.thickness
    reach = max(W, hole_l, (rbs[0] + rbs[1]) if rbs else 0.0, *lengths)
    x_fine = reach + d / 2
    L = x_fine + d
    nodes: list = []
    # ------------------------------------------------------------ common lines
    tcp = mc.continuity_plate
    td = mc.doubler_plate
    z_cp = []
    if tcp > 0:
        for zc in ((d / 2 + t_top / 2, -d / 2 - t_bot / 2) if plates
                   else (d / 2 - tf / 2, -d / 2 + tf / 2)):
            z_cp += [zc - tcp / 2, zc + tcp / 2]
    half = (bf - tw) / 2
    y_req = [-bf / 2, -bf / 2 + half / 3, -bf / 2 + 2 * half / 3, -tw / 2, 0.0, tw / 2,
             tw / 2 + half / 3, tw / 2 + 2 * half / 3, bf / 2, tw / 2 + tp]
    for p, _ in plates:
        y_req += [-p.width / 2, p.width / 2, -min(p.width, bf) / 2, min(p.width, bf) / 2]
    for _, yb_ in fbolts[:2]:
        y_req += [yb_ - r_fl, yb_, yb_ + r_fl]
    y_col = [-bfc / 2, bfc / 2, -twc / 2, twc / 2] + ([twc / 2 + td] if td > 0 else [])
    ys = _merge(y_col, h, y_req)
    ys = _lines(ys, -bfc / 2, bfc / 2, 2 * h)
    ys = _merge(ys, h, y_req + y_col)
    z_holes = [] if plates else [d / 2 - tf - hole_h, -d / 2 + tf + hole_h]
    z_req = [-d / 2, -d / 2 + tf, d / 2 - tf, d / 2, zp0, zp1, *z_holes, *z_cp,
             *[z + f * r for _, z in bolts_xz for f in (-1, 0, 1)], z_lo, z_hi]
    zf = _lines(z_req, z_lo, z_hi, h)
    zf = _merge(zf, h, z_req)
    ext = max(dc, d)
    up = _graded(z_hi, z_hi + ext, 1.5 * h, largest=max(dc / 3, 4 * h))
    down = _graded(-z_lo, -z_lo + ext, 1.5 * h, largest=max(dc / 3, 4 * h))
    zs_col = sorted({*[round(v, 4) for v in zf], *[round(v, 4) for v in up],
                     *[round(-v, 4) for v in down]})
    # ------------------------------------------------------------ column
    column = _Grid(nodes, 1)
    xs_col = sorted({round(v, 4) for v in
                     [-dc, -dc + tfc, -tfc, 0.0]
                     + _lines([], -dc + tfc, -tfc, max(2 * h, (dc - 2 * tfc) / 6))})
    zc_lo, zc_hi = z_lo - (tcp if tcp > 0 else 0.0), z_hi + (tcp if tcp > 0 else 0.0)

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
        if plates:  # the beam is set back from the face
            break
        in_flange = abs(y) <= bf / 2 + EPS and abs(z) >= d / 2 - tf - EPS
        in_web = wuf and abs(y) <= tw / 2 + EPS and abs(z) <= d / 2 - tf + EPS
        if in_flange or in_web:
            beam.ids[(0.0, y, z)] = nid
    x_req = [0.0, web_start, hole_l, W, xb - r, xb, xb + r, sb, *lengths,
             *[x + f * r_fl for x, _ in fbolts[::2] for f in (-1, 0, 1)]]
    if rbs:
        a_, b_, _ = rbs
        x_req += [a_, a_ + b_ / 2, a_ + b_]
    xb_lines = _lines(x_req, 0.0, x_fine, h)
    xb_lines = _merge(xb_lines, h, x_req)
    xb_lines += _graded(x_fine, L, 1.5 * h, largest=max(d / 3, 4 * h))
    yb = [v for v in ys if -bf / 2 - EPS <= v <= bf / 2 + EPS]

    def beam_tag(cx: float, cy: float, cz: float) -> int | None:
        if abs(cz) > d / 2 or cx < sb:
            return None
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
                return ids[(np.abs(c[:, 0] - x) <= r + EDGE) & (np.abs(c[:, 2] - z) <= r + EDGE)]

            bolts.append(Bolt(x, z, near(plate_ids), near(web_ids), r_ult))
    # ------------------------------------------------------------ flange plates
    fp_cells: list = []
    fp_column_weld: list = []
    fp_beam_weld: list = []
    fp_data: list = []
    fbolt_list: list[Bolt] = []
    if plates:
        bc = coords[beam_ids - 1]
        beam_at = {(round(float(c[0]), 4), round(float(c[1]), 4), round(float(c[2]), 4)):
                   int(i) for i, c in zip(beam_ids, bc) if abs(abs(c[2]) - d / 2) < EPS}
        for (p, sign), Lp in zip(plates, lengths):
            grid = _Grid(nodes, len(nodes) + 1)
            zs_p = [v for v in zf if (d / 2 - EPS <= sign * v <= d / 2 + p.thickness + EPS)]
            cjp = p.weld_to_column <= 0
            if cjp:  # the CJP weld: the end of the plate shares the nodes of the column face
                for (y, z), nid in face.items():
                    if abs(y) <= p.width / 2 + EPS and \
                            d / 2 - EPS <= sign * z <= d / 2 + p.thickness + EPS:
                        grid.ids[(0.0, y, z)] = nid
            grid.fill([v for v in xb_lines if v <= Lp + EPS],
                      [v for v in ys if abs(v) <= p.width / 2 + EPS], sorted(zs_p),
                      lambda cx, cy, cz: True)
            fp_cells += grid.cells
            coords = np.array(nodes, dtype=float)
            ids = np.array(sorted(grid.ids.values()))
            pc = coords[ids - 1]
            col_pairs = []
            for nid, c in zip(ids, pc):
                if abs(c[0]) < EPS and not cjp:
                    partner = face.get((round(float(c[1]), 4), round(float(c[2]), 4)))
                    if partner:
                        col_pairs.append((int(nid), partner))
            fp_column_weld.append(col_pairs)
            z_face = sign * d / 2
            yw = min(p.width, bf) / 2
            on_face = np.abs(pc[:, 2] - z_face) < EPS
            info = {"sign": sign, "width": p.width, "length": Lp, "thickness": p.thickness,
                    "column_weld": p.weld_to_column, "beam_weld": p.weld_to_beam,
                    "weld_length": p.weld_length, "transverse": p.transverse_weld,
                    "yw": yw, "x0": Lp - p.weld_length}
            fp_data.append(info)
            if not bolted:
                pairs = []
                for nid, c in zip(ids[on_face], pc[on_face]):
                    x, y = float(c[0]), float(c[1])
                    longitudinal = abs(abs(y) - yw) < EPS and x >= Lp - p.weld_length - EPS
                    transverse = p.transverse_weld and abs(x - Lp) < EPS and abs(y) <= yw + EPS
                    if longitudinal or transverse:
                        partner = beam_at.get((round(x, 4), round(y, 4), round(z_face, 4)))
                        if partner:
                            pairs.append((int(nid), partner))
                fp_beam_weld.append(pairs)
                continue
            r_f = _fbolt_r_ult(mc, p)
            flange = beam_ids[sign * bc[:, 2] >= d / 2 - tf - EPS]
            for x, y in fbolts:
                def near(ids_: np.ndarray, x=x, y=y) -> np.ndarray:
                    c = coords[ids_ - 1]
                    return ids_[(np.abs(c[:, 0] - x) <= r_fl + EDGE)
                                & (np.abs(c[:, 1] - y) <= r_fl + EDGE)]

                fbolt_list.append(Bolt(x, sign * (d / 2 + p.thickness / 2), near(ids),
                                       near(flange), r_f, y=y, axis=3))
        coords = np.array(nodes, dtype=float)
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
    return _cut_holes(WMFemModel(
        nodes=coords, beam=beam_cells, beam_elastic=beam_elastic,
        column=np.array(column.cells, dtype=int), column_region=np.array(col_tags, dtype=int),
        plate=np.array(plate.cells, dtype=int), bolts=bolts, weld=weld,
        beam_end=beam_end, column_ends=column_ends, brace=brace, length=L, size=h,
        beam_steel=_steel(b), column_steel=_steel(col), plate_steel=Steel(w.Fy, w.Fu),
        weld_size=w.weld, FEXX=mc.FEXX, plate_length=w.length, reach=reach,
        rotation_x=float(x_rot), sections=sections, EI=E_STEEL * I,
        flange_plates=np.array(fp_cells, dtype=int).reshape(-1, 8),
        fp_steel=Steel(mc.plate_Fy, mc.plate_Fu) if plates else None,
        fp_column_weld=fp_column_weld, fp_beam_weld=fp_beam_weld, fp_data=fp_data,
        flange_bolts=fbolt_list), mc)


def _build_weak(mc: MomentConnection, size: float | None, fast: bool) -> WMFemModel:
    """The beam framing to the column web (Design Guide 13, Appendix D): the column with
    its web normal to the beam (x), a connection plate at each beam flange fitted between
    the column flanges and fillet-welded to their inner faces up to the flange tips (stiff
    springs; not tied to the web, as the design assumes), the beam flanges CJP-welded to
    the plate ends past the tips (shared nodes) and the web plate welded to the column web
    and bolted to the beam web. With flange plates (welded or bolted) the plates lie on the
    outer faces of the beam flanges, fill the space between the column flanges up to their
    tips (as the design assumes; their own width past them), and are fillet-welded or
    bolted to the beam set back from the web as on the strong axis."""
    b, col, w = mc.beam, mc.column, mc.web
    assert w is not None and mc.top is not None
    d, bf, tf, tw = b.d, b.bf, b.tf, b.tw
    dc, bfc, tfc, twc = col.d, col.bf, col.tf, col.tw
    db = w.bolt.diameter
    h = size or max(db / 2.5, min(tf, 12.0), 8.0)
    if fast:
        h *= 1.6
    r = hole_diameter(db) / 2
    r_fl = hole_diameter(mc.bolt.diameter) / 2 if mc.bolt else r
    clear = dc - 2 * tfc
    x_tip = (bfc - twc) / 2
    x_back = -(bfc + twc) / 2
    from openfemconex.wm_scene import beam_start

    x0 = beam_start(mc)
    plated = mc.detail is not FlangeDetail.WELDED_FLANGE
    bolted = mc.detail is FlangeDetail.BOLTED_FLANGE_PLATE
    hole_l, hole_h = (0.0, 0.0) if plated else _hole(mc)
    web_start = x0 if plated else x0 + WEB_GAP
    fbolts = flange_bolts(mc)
    xb = web_bolt_line(mc)
    W = xb + w.leh
    bolts_xz = web_bolts(mc)
    zp0, zp1 = -w.length / 2, w.length / 2
    tp = w.thickness
    plates = [(mc.top, 1.0), (mc.bottom or mc.top, -1.0)]
    zc = d / 2 - tf / 2
    lengths = [plate_length(mc, p) if plated else x0 for p, _ in plates]
    reach = max(W, x0 + hole_l, *lengths)
    x_fine = reach + d / 2
    L = x_fine + d
    nodes: list = []
    y_req = [-clear / 2, clear / 2, -bf / 2, bf / 2, -tw / 2, 0.0, tw / 2, tw / 2 + tp,
             -dc / 2, dc / 2]
    if plated:
        for p, _ in plates:
            y_req += [-p.width / 2, p.width / 2, -min(p.width, bf) / 2, min(p.width, bf) / 2]
        for _, yb_ in fbolts[:2]:
            y_req += [yb_ - r_fl, yb_, yb_ + r_fl]
    ys = _merge(_lines(y_req, -dc / 2, dc / 2, h), h, y_req)
    if plated:  # on the outer faces of the beam flanges
        z_plate = [(d / 2, d / 2 + plates[0][0].thickness),
                   (-d / 2 - plates[1][0].thickness, -d / 2)]
    else:  # centred on the beam flanges
        z_plate = [(zc - p.thickness / 2, zc + p.thickness / 2) if sign > 0
                   else (-zc - p.thickness / 2, -zc + p.thickness / 2) for p, sign in plates]
    z_hi = max(d / 2, z_plate[0][1])
    z_lo = min(-d / 2, z_plate[1][0])
    z_holes = [d / 2 - tf - hole_h, -d / 2 + tf + hole_h]
    z_req = [-d / 2, -d / 2 + tf, d / 2 - tf, d / 2, zp0, zp1, *z_holes,
             *[v for pair in z_plate for v in pair],
             *[z + f * r for _, z in bolts_xz for f in (-1, 0, 1)]]
    zf = _merge(_lines(z_req, z_lo, z_hi, h), h, z_req)
    ext = max(bfc, d)
    up = _graded(z_hi, z_hi + ext, 1.5 * h, largest=max(bfc / 3, 4 * h))
    down = _graded(-z_lo, -z_lo + ext, 1.5 * h, largest=max(bfc / 3, 4 * h))
    zs_col = sorted({*[round(v, 4) for v in zf], *[round(v, 4) for v in up],
                     *[round(-v, 4) for v in down]})
    x_req = [0.0, x_tip, x0, web_start, x0 + hole_l, W, xb - r, xb, xb + r, *lengths,
             *[x + f * r_fl for x, _ in fbolts[::2] for f in (-1, 0, 1)]]
    if plated and not bolted:
        x_req += [Lp - p.weld_length for (p, _), Lp in zip(plates, lengths)]
    xl = _merge(_lines(x_req, 0.0, x_fine, h), h, x_req)
    xl += _graded(x_fine, L, 1.5 * h, largest=max(d / 3, 4 * h))
    # ------------------------------------------------------------ column
    column = _Grid(nodes, 1)
    xs_col = sorted({*[round(v, 4) for v in _lines([x_back, -twc], x_back, -twc, 2 * h)],
                     *[round(v, 4) for v in xl if v <= x_tip + EPS]})

    def column_tag(cx: float, cy: float, cz: float) -> int | None:
        if abs(cy) > clear / 2:
            return 0
        if -twc < cx < 0:
            return 1
        return None

    col_tags = _fill(column, xs_col, ys, zs_col, column_tag)
    coords = np.array(nodes, dtype=float)
    col_ids = np.array(sorted(column.ids.values()))
    cc = coords[col_ids - 1]
    column_ends = col_ids[(np.abs(cc[:, 2] - zs_col[0]) < EPS)
                          | (np.abs(cc[:, 2] - zs_col[-1]) < EPS)]
    web_face = {(round(float(c[1]), 4), round(float(c[2]), 4)): int(i)
                for i, c in zip(col_ids, cc) if abs(c[0]) < EPS and abs(c[1]) <= clear / 2 + EPS}
    flange_face = {(round(float(c[0]), 4), round(float(c[1]), 4), round(float(c[2]), 4)):
                   int(i) for i, c in zip(col_ids, cc)
                   if abs(abs(c[1]) - clear / 2) < EPS and c[0] >= -EPS}
    # ------------------------------------------------------------ connection plates
    beam = _Grid(nodes, 0)  # ids preloaded below, first id set before filling
    fp_cells: list = []
    fp_column_weld: list = []
    fp_data: list = []
    plate_grids = []
    for (p, sign), (za, zb), Lp in zip(plates, z_plate, lengths):
        grid = _Grid(nodes, len(nodes) + 1)
        half = min(p.width, clear) / 2 if plated else clear / 2

        def keep(cx: float, cy: float, cz: float, half=half) -> bool:
            return abs(cy) < (clear / 2 if cx < x_tip else half)

        grid.fill([v for v in xl if v <= Lp + EPS],
                  [v for v in ys if abs(v) <= clear / 2 + EPS],
                  [v for v in zf if za - EPS <= v <= zb + EPS], keep)
        fp_cells += grid.cells
        plate_grids.append(grid)
        pairs = []
        for (x, y, z), nid in grid.ids.items():
            if abs(abs(y) - clear / 2) < EPS and x <= x_tip + EPS:
                partner = flange_face.get((x, y, z))
                if partner:
                    pairs.append((nid, partner))
            if not plated and abs(x - x0) < EPS and abs(y) <= bf / 2 + EPS \
                    and d / 2 - tf - EPS <= sign * z <= d / 2 + EPS:
                beam.ids[(x, y, z)] = nid  # the CJP weld of the beam flange
        fp_column_weld.append(pairs)
        yw = min(p.width, bf) / 2
        fp_data.append({"sign": sign, "width": clear, "length": Lp, "thickness": p.thickness,
                        "column_weld": p.weld_to_column,
                        "beam_weld": p.weld_to_beam if plated and not bolted else 0.0,
                        "weld_length": p.weld_length, "transverse": p.transverse_weld,
                        "yw": yw, "x0": Lp - p.weld_length, "weak": True})
    # ------------------------------------------------------------ beam
    beam.first = len(nodes) + 1

    def beam_tag(cx: float, cy: float, cz: float) -> int | None:
        if abs(cz) > d / 2 or cx < x0:
            return None
        if abs(cz) > d / 2 - tf:
            return 0 if abs(cy) < bf / 2 else None
        if abs(cy) >= tw / 2 or cx < web_start:
            return None
        if cx < x0 + hole_l and abs(cz) > d / 2 - tf - hole_h:
            return None
        return 0

    _fill(beam, [v for v in xl if v >= x0 - EPS],
          [v for v in ys if abs(v) <= bf / 2 + EPS], zf, beam_tag)
    # ------------------------------------------------------------ web plate
    plate = _Grid(nodes, len(nodes) + 1)
    plate.fill([v for v in xl if v <= W + EPS], [tw / 2, tw / 2 + tp],
               [v for v in zf if zp0 - EPS <= v <= zp1 + EPS], lambda cx, cy, cz: True)
    coords = np.array(nodes, dtype=float)
    beam_ids = np.array(sorted(set(beam.ids.values())))
    plate_ids = np.array(sorted(set(plate.ids.values())))
    weld = []
    for nid in plate_ids:
        x, y, z = coords[nid - 1]
        if abs(x) < EPS:
            partner = web_face.get((round(float(y), 4), round(float(z), 4)))
            if partner:
                weld.append((int(nid), partner))
    web_ids = beam_ids[np.abs(coords[beam_ids - 1, 1]) <= tw / 2 + EPS]
    r_ult = _bolt_r_ult(mc)
    bolts = []
    for x, z in bolts_xz:
        def near(ids: np.ndarray, x=x, z=z) -> np.ndarray:
            c = coords[ids - 1]
            return ids[(np.abs(c[:, 0] - x) <= r + EDGE) & (np.abs(c[:, 2] - z) <= r + EDGE)]

        bolts.append(Bolt(x, z, near(plate_ids), near(web_ids), r_ult))
    # ------------------------------------------------------------ flange plates to the beam
    fp_beam_weld: list = []
    fbolt_list: list[Bolt] = []
    if plated:
        bc = coords[beam_ids - 1]
        beam_at = {(round(float(c[0]), 4), round(float(c[1]), 4), round(float(c[2]), 4)):
                   int(i) for i, c in zip(beam_ids, bc) if abs(abs(c[2]) - d / 2) < EPS}
        for (p, sign), grid, Lp, info in zip(plates, plate_grids, lengths, fp_data):
            z_face, yw = round(sign * d / 2, 4), info["yw"]
            if not bolted:
                pairs = []
                for (x, y, z), nid in grid.ids.items():
                    if abs(z - z_face) > EPS:
                        continue
                    longitudinal = abs(abs(y) - yw) < EPS and x >= Lp - p.weld_length - EPS
                    transverse = p.transverse_weld and abs(x - Lp) < EPS and abs(y) <= yw + EPS
                    partner = beam_at.get((x, y, z)) if longitudinal or transverse else None
                    if partner:
                        pairs.append((nid, partner))
                fp_beam_weld.append(pairs)
                continue
            ids = np.array(sorted(grid.ids.values()))
            flange = beam_ids[sign * bc[:, 2] >= d / 2 - tf - EPS]
            r_f = _fbolt_r_ult(mc, p)
            for x, y in fbolts:
                def near_f(ids_: np.ndarray, x=x, y=y) -> np.ndarray:
                    c = coords[ids_ - 1]
                    return ids_[(np.abs(c[:, 0] - x) <= r_fl + EDGE)
                                & (np.abs(c[:, 1] - y) <= r_fl + EDGE)]

                fbolt_list.append(Bolt(x, sign * (d / 2 + p.thickness / 2), near_f(ids),
                                       near_f(flange), r_f, y=y, axis=3))
    # ------------------------------------------------------------ sets
    bc = coords[beam_ids - 1]
    beam_end = beam_ids[np.abs(bc[:, 0] - L) < EPS]
    brace = beam_ids[(np.abs(bc[:, 1]) < EPS) & (np.abs(bc[:, 2] - d / 2) < EPS)
                     & (bc[:, 0] < L - EPS)]
    beam_cells = np.array(beam.cells, dtype=int)
    beam_elastic = coords[beam_cells - 1, 0].mean(axis=1) > x_fine + d / 2
    x_rot = min(xl, key=lambda v: abs(v - (reach + d / 4)))

    def at(ids: np.ndarray, x: float, y: float, z: float) -> np.ndarray:
        c = coords[ids - 1]
        return ids[(np.abs(c[:, 0] - x) < EPS) & (np.abs(c[:, 1] - y) < EPS)
                   & (np.abs(c[:, 2] - z) < EPS)]

    z_near = min(zs_col, key=lambda v: abs(v))
    sections = {
        "top": at(beam_ids, x_rot, 0.0, d / 2), "bottom": at(beam_ids, x_rot, 0.0, -d / 2),
        # the plates are not tied to the web: the connection alone turns relative to the
        # tips of the column flanges at the beam flanges, where the plates are welded
        "face_top": at(col_ids, x_tip, clear / 2, d / 2),
        "face_bottom": at(col_ids, x_tip, clear / 2, -d / 2),
        "near": at(col_ids, x_tip, dc / 2, z_near), "far": at(col_ids, x_back, dc / 2, z_near),
    }
    I = (bf * d ** 3 - (bf - tw) * (d - 2 * tf) ** 3) / 12
    return _cut_holes(WMFemModel(
        nodes=coords, beam=beam_cells, beam_elastic=beam_elastic,
        column=np.array(column.cells, dtype=int), column_region=np.array(col_tags, dtype=int),
        plate=np.array(plate.cells, dtype=int), bolts=bolts, weld=weld,
        beam_end=beam_end, column_ends=column_ends, brace=brace, length=L, size=h,
        beam_steel=_steel(b), column_steel=_steel(col), plate_steel=Steel(w.Fy, w.Fu),
        weld_size=w.weld, FEXX=mc.FEXX, plate_length=w.length, reach=reach,
        rotation_x=float(x_rot), sections=sections, EI=E_STEEL * I,
        flange_plates=np.array(fp_cells, dtype=int).reshape(-1, 8),
        fp_steel=Steel(mc.plate_Fy, mc.plate_Fu), fp_column_weld=fp_column_weld,
        fp_beam_weld=fp_beam_weld, fp_data=fp_data, flange_bolts=fbolt_list), mc)


def _cut_holes(m: WMFemModel, mc: MomentConnection) -> WMFemModel:
    """The holes of the bolts in the beam, the web plate and the flange plates."""
    bolts = m.bolts + m.flange_bolts
    holes = []
    for b in bolts:
        spec = mc.web.bolt if b.axis == 2 else mc.bolt
        for part, ids in (("plate" if b.axis == 2 else "flange_plates", b.plate),
                          ("beam", b.web)):
            holes.append(Hole(part, ids, (b.x, b.y, b.z), b.axis - 1, spec.diameter,
                              hole_diameter(spec.diameter)))
    parts = {"beam": m.beam, "plate": m.plate, "flange_plates": m.flange_plates}
    keep, heads = open_holes(m.nodes, parts, holes)
    m.beam_elastic = m.beam_elastic[keep["beam"]]
    for name, cells in parts.items():
        setattr(m, name, cells[keep[name]])
    under = iter(heads)
    for b in bolts:
        b.plate, b.web = next(under), next(under)
    return m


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
              curve: bool = False, push: tuple[float, float] | None = None) -> Path:
    """The CalculiX deck of one combination. With ``curve`` it is the deck of the
    moment-rotation curve: the moment of ``loads`` alone, small increments, every one
    printed, the beam kept elastic past the connection. With ``push`` = (a, δ) it is the
    deck of the seismic test (``seismic_push``): a rigid lever of length a past the beam
    end, its tip pushed down by δ, every increment printed, geometric nonlinearity on."""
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

        bolt_refs = [[node(bt.x, bt.y, bt.z) for _ in range(4)]
                     for bt in m.bolts + m.flange_bolts]
        end_ref, end_rot = node(m.length, 0.0, 0.0), node(m.length, 0.0, 0.0)
        tip = node(m.length + push[0], 0.0, 0.0) if push else 0
        region = m.column_region
        groups = (("NEARBEAM", m.beam[~m.beam_elastic], "C3D8I"),
                  ("FARBEAM", m.beam[m.beam_elastic], "C3D8"),
                  ("COLFLANGE", m.column[region == 0], "C3D8I"),
                  ("COLWEB", m.column[region == 1], "C3D8I"),
                  ("CONTINUITY", m.column[region == 2], "C3D8I"),
                  ("DOUBLER", m.column[region == 3], "C3D8I"),
                  ("WEBPLATE", m.plate, "C3D8I"),
                  ("FLANGEPLATE", m.flange_plates, "C3D8I"))
        eid = 0
        for name, cells, etype in groups:
            if not len(cells):
                continue
            f.write(f"*ELEMENT, TYPE={etype}, ELSET={name}\n")
            for c in cells:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
        welds = m.all_welds
        for dof in (1, 2, 3):
            f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=WELD{dof}\n")
            for a, b in welds:
                eid += 1
                f.write(f"{eid}, {a}, {b}\n")
        nw = len(m.bolts)
        for prefix, refs in (("BOLT", bolt_refs[:nw]), ("FBOLT", bolt_refs[nw:])):
            if not refs:
                continue
            for dof in (1, 2, 3):
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET={prefix}{dof}\n")
                for ids in refs:
                    eid += 1
                    f.write(f"{eid}, {ids[0]}, {ids[2]}\n")
        for bt, ids in zip(m.bolts + m.flange_bolts, bolt_refs, strict=True):
            for under, ref in ((bt.plate, ids[0]), (bt.web, ids[2])):
                follow(f, m.nodes, [under], [(ref, (bt.x, bt.y, bt.z))])
        _set(f, "BEAMEND", m.beam_end)
        f.write(f"*RIGID BODY, NSET=BEAMEND, REF NODE={end_ref}, ROT NODE={end_rot}\n")
        _set(f, "COLENDS", m.column_ends)
        _set(f, "BRACE", m.brace)
        _set(f, "ENDREF", [end_ref, end_rot])
        if bolt_refs:
            _set(f, "BOLTREF", [v for ids in bolt_refs for v in (ids[0], ids[2])])
        _set(f, "WELDNODES", sorted({v for pair in welds for v in pair}))
        joint = sorted({int(v) for ids in m.sections.values() for v in ids})
        if joint:
            _set(f, "JOINT", joint)
        steels = (("BEAMSTEEL", m.beam_steel), ("COLSTEEL", m.column_steel),
                  ("PLSTEEL", m.plate_steel)) + ((("FPSTEEL", m.fp_steel),)
                                                 if m.fp_steel is not None else ())
        for name, steel in steels:
            # the drift test follows the strain hardening of the steel up to F_u (tests
            # show it); the design runs keep the flat law of the other models
            law = steel.plastic_curve(hardening=(steel.Fu - steel.Fy) / HARDENING_STRAIN) \
                if push else steel.plastic_curve()
            _material(f, name, steel.E, steel.nu, law)
        _material(f, "ELASTIC", m.beam_steel.E, m.beam_steel.nu)
        mats = {"NEARBEAM": "BEAMSTEEL", "FARBEAM": "ELASTIC", "COLFLANGE": "COLSTEEL",
                "COLWEB": "COLSTEEL", "CONTINUITY": "PLSTEEL", "DOUBLER": "PLSTEEL",
                "WEBPLATE": "PLSTEEL", "FLANGEPLATE": "FPSTEEL"}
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
        if m.flange_bolts:
            k_sh = bolt_stiffness(design_strength(m.flange_bolts[0].r_ult, loads.method))
            for dof in (1, 2):
                f.write(f"*SPRING, ELSET=FBOLT{dof}\n{dof}, {dof}\n{k_sh:.6e}\n")
            f.write(f"*SPRING, ELSET=FBOLT3\n3, 3\n{K_CLAMP:.6e}\n")
        f.write("*BOUNDARY\nCOLENDS, 1, 3\nBRACE, 2, 2\n")
        f.write(f"{end_ref}, 2, 2\n{end_rot}, 1, 1\n{end_rot}, 3, 3\n")
        if push:
            # the lever: u_ref,z = u_tip,z + a·θ_y (a rotation about y moves +x down)
            f.write(f"{tip}, 1, 2\n*EQUATION\n3\n{end_ref}, 3, 1.0, {tip}, 3, -1.0, "
                    f"{end_rot}, 2, {-push[0]:.6e}\n")
            _set(f, "TIP", [tip])
            f.write("*STEP, NLGEOM, INC=400\n*STATIC\n0.01, 1.0, 1e-4, 0.02\n")
            f.write("*CONTROLS, PARAMETERS=TIME INCREMENTATION\n8, 10, 9, 30, 15, 4, 0, 10\n")
            f.write(f"*BOUNDARY\n{tip}, 3, 3, {-push[1]:.6e}\n")
            f.write("*NODE PRINT, NSET=TIP, FREQUENCY=1\nU, RF\n")
            if joint:
                f.write("*NODE PRINT, NSET=JOINT, FREQUENCY=1\nU\n")
            f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
            return path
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
        if bolt_refs:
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
    flange_bolt_shear: list[float] = field(default_factory=list)
    """Shear of each flange bolt [N] (top plate first)."""
    fp_column_weld: list[tuple[float, float]] = field(default_factory=list)
    """(normal, shear) line force of the weld of each flange plate to the column (both
    fillets) [N/mm], top plate first."""
    fp_beam_weld: list[tuple[float, float]] = field(default_factory=list)
    """(normal, shear) line force of one fillet of each welded flange plate to the beam
    flange [N/mm], normal positive peeling the plate off the flange."""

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


def flange_bolt_shears(u: dict, m: WMFemModel, method: Method) -> list[float]:
    """Shear of each flange bolt: the bolt law stiffness times the slip of the plate on
    the beam flange (plane of the flange)."""
    if not m.flange_bolts:
        return []
    n, nw = len(m.nodes), len(m.bolts)
    k = bolt_stiffness(design_strength(m.flange_bolts[0].r_ult, method))
    out = []
    for i in range(len(m.flange_bolts)):
        a, c = u.get(n + 4 * (nw + i) + 1), u.get(n + 4 * (nw + i) + 3)
        out.append(0.0 if a is None or c is None
                   else k * math.hypot(float(a[0] - c[0]), float(a[1] - c[1])))
    return out


def _mean_flow(u: dict, m: WMFemModel, pairs, key) -> tuple[float, float]:
    """(normal, shear) line force of a weld group: the resultant of its springs over the
    whole length of its lines. ``key(a, f)`` gives, for the force f on the plate node a,
    (weld line, position along it, normal, shear components). Fillet welds yield and
    redistribute along the plate as AISC design assumes; the elastic peaks next to the
    column web or at the ends of a longitudinal weld are not taken as the demand."""
    zero = np.zeros(3)
    total = np.zeros(3)
    ends: dict = {}
    for a, b in pairs:
        f = m.weld_k * (np.asarray(u.get(b, zero)) - np.asarray(u.get(a, zero)))
        line, pos, normal, shear = key(a, f)
        total += (normal, *shear)
        lo, hi = ends.get(line, (pos, pos))
        ends[line] = (min(lo, pos), max(hi, pos))
    length = sum(hi - lo for lo, hi in ends.values())
    if length <= EPS:
        return 0.0, 0.0
    return float(total[0] / length), float(math.hypot(total[1], total[2]) / length)


def flange_plate_welds(u: dict, m: WMFemModel):
    """Line forces of the welds of the flange plates: to the column (both fillets,
    across the plate) and to the beam flange (one fillet, each longitudinal weld and the
    transverse one)."""
    column, beam = [], []
    for k, info in enumerate(m.fp_data):
        def col_key(a, f, info=info):
            x, y = m.nodes[a - 1, 0], m.nodes[a - 1, 1]
            if info.get("weak"):  # along the inner faces of the column flanges
                sy = 1.0 if y > 0 else -1.0
                return y > 0, x, sy * f[1], (f[0], f[2])
            return 0, y, -f[0], (f[1], f[2])

        pairs = m.fp_column_weld[k] if k < len(m.fp_column_weld) else []
        column.append(_mean_flow(u, m, pairs, col_key) if pairs else (0.0, 0.0))
        if k >= len(m.fp_beam_weld):
            continue
        sign, yw = info["sign"], info["yw"]

        def beam_key(a, f, sign=sign, yw=yw, info=info):
            x, y = m.nodes[a - 1, 0], m.nodes[a - 1, 1]
            normal = -sign * f[2]
            if info["transverse"] and abs(x - info["length"]) < EPS and abs(abs(y) - yw) > EPS:
                return "t", y, normal, (f[0], f[1])
            return ("l", y > 0), x, normal, (f[0], f[1])

        pairs = m.fp_beam_weld[k]
        beam.append(_mean_flow(u, m, pairs, beam_key) if pairs else (0.0, 0.0))
    return column, beam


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
    if len(m.flange_plates):
        out["flange_plate"] = worst(m.flange_plates)
    if (r == 2).any():
        out["continuity"] = worst(m.column[r == 2])
    if (r == 3).any():
        out["doubler"] = worst(m.column[r == 3])
    return out


def read_result(base: Path, m: WMFemModel, run, method: Method = Method.LRFD) -> FemResult:
    from openfemconex.results import read_dat, read_frd

    dat = read_dat(base.with_suffix(".dat"))
    refs = dat.get("displacements/BOLTREF", {})
    shears = bolt_shears(refs, m, method)
    welds = dat.get("displacements/WELDNODES", {})
    weld = weld_flow(welds, m)
    fp_col, fp_beam = flange_plate_welds(welds, m)
    frd = read_frd(base.with_suffix(".frd"))
    return FemResult(run.converged, run.step_time if run.step == 1 else 0.0, shears, weld,
                     _peeq(frd, m), run.seconds, run.increments,
                     flange_bolt_shears(refs, m, method), fp_col, fp_beam)


def write_vtu(path: Path, m: WMFemModel, frd: Path | None) -> Path:
    from openfemconex.results import read_frd, von_mises
    from openfemconex.vtk import _array

    n = len(m.nodes)
    region = m.column_region
    blocks_ = [(m.beam, BEAM), (m.column[region <= 1], COLUMN), (m.plate, PLATE),
               (m.column[region == 2], CONTINUITY), (m.column[region == 3], DOUBLER),
               (m.flange_plates, FLANGE_PLATE)]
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


def _flange_bolt_check(mc: MomentConnection, res: FemResult, m: WMFemModel, ed: Edition,
                       combo: str, method: Method) -> CheckResult | None:
    """The most loaded flange bolt: its FEM shear against one bolt in single shear, or
    bearing on the plate or the beam flange (§J3.7, §J3.11)."""
    if not res.flange_bolt_shear:
        return None
    clause = f"{ed.aisc} J3.7, J3.11; FEM"
    c = _calc(method, combo)
    k = int(np.argmax(res.flange_bolt_shear))
    V = c.step("V", r"\text{FEM: cortante del perno de ala más exigido}",
               res.flange_bolt_shear[k], Kind.FORCE, "FEM")
    rn = c.step("R_n", r"\min(F_{nv}A_b,\ 2.4 d t_p F_{up},\ 2.4 d t_f F_u)",
                m.flange_bolts[k].r_ult, Kind.FORCE, clause)
    from openconex.kernel.design import Resistance

    cap = c.available(rn, Resistance(0.75, 2.00), Kind.FORCE, clause, "R_n")
    return c.result(f"{P}.fem_flange_bolt", clause, V, cap, Kind.FORCE)


def _fp_weld_checks(res: FemResult, m: WMFemModel, ed: Edition, combo: str,
                    method: Method) -> list[CheckResult]:
    """The welds of the flange plates, the worse plate of each: to the column (two
    fillets across the plate) and to the beam flange (one fillet per line)."""
    out = []
    for id_, flows, size, fillets in (
            (f"{P}.fem_flange_plate_column_weld", res.fp_column_weld, "column_weld", 2),
            (f"{P}.fem_flange_plate_beam_weld", res.fp_beam_weld, "beam_weld", 1)):
        worst = None
        for (normal, shear), info in zip(flows, m.fp_data):
            if info[size] <= 0:
                continue
            r = fillet_weld_line(normal, shear, info[size], m.FEXX, fillets, ed, method,
                                 combo)
            if worst is None or r.ratio > worst.ratio:
                worst = r
        if worst is not None:
            out.append(worst.model_copy(update={"id": id_, "text_id": f"check.{id_}"}))
    return out


def fem_checks(mc: MomentConnection, res: FemResult, m: WMFemModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    """Checks with the forces and strains of the FEM of one combination. The CJP welds
    of the flanges are the flanges themselves (matching filler metal): their strain is
    that of the beam."""
    label = f"{combo} · FEM"
    out = [r for r in (_bolt_check(mc, res, ed, label, method),
                       _weld_check(mc, res, m, ed, label, method),
                       _flange_bolt_check(mc, res, m, ed, label, method)) if r is not None]
    out += _fp_weld_checks(res, m, ed, label, method)
    for key, id_ in (("beam", f"{P}.fem_beam_strain"),
                     ("plate", f"{P}.fem_web_plate_strain"),
                     ("flange_plate", f"{P}.fem_flange_plate_strain"),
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
         stage, started=None, curve: bool = False, push=None):
    from openfemconex.i18n import tr
    from openfemconex.runner import read_run, run_ccx

    previous = inp.read_text() if inp.exists() else None
    stage(tr("Escribiendo el archivo de CalculiX (.inp)"))
    write_inp(inp, m, loads, curve=curve, push=push)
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


# ------------------------------------------------------------------------- seismic
@dataclass
class SeismicPush:
    """The seismic criterion of AISC 341-22 §E3.6b(b) (SMF) or §E2.6b(b) (IMF) on the
    CalculiX model: the beam as a cantilever from the column face to the inflection point
    (half the span), its tip pushed down monotonically; the flexural resistance at the
    face at the required story drift angle must be at least 0.80 M_p of the beam."""

    points: list[tuple[float, float]]
    """(drift angle [rad], moment at the column face [N·mm])."""
    Mp: float
    drift: float
    """Required story drift angle: 0.04 (SMF) or 0.02 (IMF)."""
    system: str
    lever: float
    """Distance from the column face to the tip (inflection point) [mm]."""
    converged: bool
    vtu: Path | None = None

    @property
    def drift_max(self) -> float:
        return max((t for t, _ in self.points), default=0.0)

    @property
    def M_max(self) -> float:
        return max((M for _, M in self.points), default=0.0)

    def moment_at(self, drift: float) -> float | None:
        pts = self.points
        for (t0, m0), (t1, m1) in zip(pts, pts[1:]):
            if t0 <= drift <= t1 and t1 > t0:
                return m0 + (m1 - m0) * (drift - t0) / (t1 - t0)
        return None

    def check(self, label: str = "AISC 341 · FEM") -> CheckResult:
        smf = self.system == "smf"
        clause = "AISC 341-22 " + ("§E3.6b(b)" if smf else "§E2.6b(b)") + "; FEM"
        c = _calc(Method.LRFD, label)
        Mp = c.step("M_p", "F_y Z_x", self.Mp, Kind.MOMENT, clause)
        c.step(r"\theta", r"\text{deriva de entrepiso requerida}", self.drift,
               Kind.DIMENSIONLESS, clause)
        M = self.moment_at(self.drift)
        if M is None:  # the model does not get there: compare the drift reached
            c.step(r"\theta_{max}", r"\text{FEM: deriva alcanzada}", self.drift_max,
                   Kind.DIMENSIONLESS, "FEM")
            return c.result(f"{P}.fem_seismic_drift", clause, self.drift,
                            max(self.drift_max, 1e-9), Kind.DIMENSIONLESS)
        need = c.step(r"0.80 M_p", "", SEISMIC_MOMENT * Mp, Kind.MOMENT, clause)
        cap = c.step(r"M_{\theta}", r"\text{FEM: momento en la cara a la deriva requerida}",
                     M, Kind.MOMENT, "FEM")
        return c.result(f"{P}.fem_seismic_drift", clause, need, cap, Kind.MOMENT)


def seismic_applies(mc: MomentConnection) -> bool:
    return mc.seismic is not None and has_fem(mc)


def seismic_push(mc: MomentConnection, span: float, workdir: str | Path, *,
                 ccx: str | None = None, threads: int | None = None, reuse: bool = True,
                 cancel=None, progress=None, fast: bool = False, settings=None,
                 started=None) -> SeismicPush:
    """Monotonic push of the beam tip to 1.1 times the required drift angle (geometric
    nonlinearity on). The beam past the model end is a rigid lever to the inflection
    point; its elastic deflection is added to the drift analytically. The drift angle is
    the tip deflection over the lever from the face (the column ends stay fixed, so the
    drift of the column is not part of it)."""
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
    s = mc.seismic
    assert s is not None
    system = s.system.value
    drift = 0.04 if system == "smf" else 0.02
    lever = span / 2 if span / 2 > m.length + mc.beam.d else m.length + 3 * mc.beam.d
    a = lever - m.length
    b = mc.beam
    Z = b.bf * b.tf * (b.d - b.tf) + b.tw * (b.d - 2 * b.tf) ** 2 / 4
    Mp = b.material.Fy * Z
    inp = workdir / f"{file_stem(SEISMIC)}.inp"
    run = _run(m, FemLoads(SEISMIC), inp, ccx=ccx, threads=threads, reuse=reuse,
               cancel=cancel, stage=stage, started=started,
               push=(a, 1.1 * drift * lever))
    dat = inp.with_suffix(".dat")
    disp = read_dat_history(dat, "displacements/TIP") if dat.exists() else []
    force = read_dat_history(dat, "forces/TIP") if dat.exists() else []
    points = [(0.0, 0.0)]
    for (t, u), (_, f) in zip(disp, force):
        if t <= 0 or not u or not f:
            continue
        uz, rz = float(next(iter(u.values()))[2]), float(next(iter(f.values()))[2])
        V = -rz
        theta = (-uz + V * a ** 3 / (3 * m.EI)) / lever
        if theta > points[-1][0]:
            points.append((theta, V * lever))
    frd = inp.with_suffix(".frd")
    vtu = write_vtu(workdir / f"{file_stem(SEISMIC)}.vtu", m, frd if frd.exists() else None)
    inp.with_suffix(".json").write_text(json.dumps({"points": points}))
    return SeismicPush(points, Mp, drift, system, lever, run.converged, vtu)
