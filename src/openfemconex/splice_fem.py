# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a bolted beam or column splice.

The model reproduces the load path the analytic checks assume, with nothing but the
splice in it:

* the **two members**, hexahedra (C3D8I) on tensor grids, from the splice to one and a
  half depths past the plates. Each member is its own mesh: the members touch only
  through the plates and, in a column splice with finished ends, through the bearing of
  their ends (unilateral gap elements between the nodes of the two end faces, no
  friction). Past a quarter of a depth beyond the plates the members stay elastic: the
  model is about the splice, not about the members away from it;
* the **splice plates**: an outer plate on each flange (on the deeper member: the
  fillers are not meshed, they reduce the bolt strength as in §J5.2), the inner plates
  of a beam splice and the two web plates;
* the **bolts**: as in the single-plate model (:mod:`shear_tab_fem`), each bolt is a
  small cube of a "bolt material" sheared between the nodes of the hole in the member
  and the nodes of the holes in its plates (rigid bodies), whose shear follows the load-
  deformation law of AISC Manual Part 7, R = R_d (1 − e^(−10Δ))^0.55, with R_d the
  available strength of one bolt (φ R_ult or R_ult/Ω: shear of all its planes, reduced
  for fillers, and bearing on the member and on the plates). A stiff spring along the
  bolt holds the plies together. The bolts bear from the start (no hole clearance): the
  analytic checks assume the same;
* the far end of the lower (left) member is fixed; the far end of the upper (right)
  member is a rigid section that carries the forces of the combination, applied at the
  centre of the splice: V, M and P (and V_weak, M_weak in a column) are exactly the
  forces at the splice line, as in the analytic checks.

Axes: x along the member with the splice line at x = 0 (a column is turned afterwards
so that x is up, the upper column on top), y across the flanges, z along the web; the
flanges are at ±z. Units: N, mm.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.connections.splice.splice import BeamSplice, ColumnSplice, filler_factor
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.units import Kind

from openfemconex import sp_scene
from openfemconex.checks import CURRENT, Edition, _calc
from openfemconex.model import Steel
from openfemconex.shear_tab_fem import (
    BLOCK,
    BOLT_RESISTANCE,
    DELTA_MAX,
    K_CLAMP,
    STRAIN_LIMIT,
    _graded,
    _Grid,
    _lines,
    _strain,
    bolt_force,
    bolt_material,
    design_strength,
)

__all__ = ["FemLoads", "FemResult", "FemSide", "SpliceModel", "build_model", "fem_checks",
           "solve_combination", "write_inp"]

EPS = 1e-3
LOWER, UPPER, FLANGE_PLATES, WEB_PLATES = 1, 2, 3, 4
"""Part numbers (cell data ``part`` of the .vtu): the lower (left) member, the upper
(right) member, the flange plates and the web plates."""
BOLT_NODES = 12
"""Extra nodes of each bolt: member ref, member rot, plate ref, plate rot and the 8
corners of the cube (the first 4 on the member side)."""
_CUBE = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
         (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
"""Corners of the cube as (u, v, a) signs, a along the bolt from the member to the
plate, in the C3D8 order."""
CONTACT_STIFFNESS = 1.0
"""Stiffness of a closed gap element between the column ends, times E·h."""


@dataclass
class Bolt:
    kind: str
    """``flange`` or ``web``."""
    center: tuple[float, float, float]
    """Centre of the cube: on the bolt axis, at the face of the member."""
    frame: tuple[tuple[float, float, float], ...]
    """(u, v, a): a along the bolt from the member towards the plate."""
    member: np.ndarray
    """Nodes of the hole in the member (flange or web)."""
    plates: np.ndarray
    """Nodes of the holes in the plates (outer and inner plate, or both web plates)."""
    r_ult: float
    """Nominal strength of the bolt [N]: shear of its planes or bearing."""
    side: int
    """−1 on the lower (left) member, +1 on the upper (right) one."""

    @property
    def axis_dof(self) -> int:
        return int(np.argmax(np.abs(self.frame[2]))) + 1


@dataclass
class SpliceModel:
    """Mesh, sets and data of the CalculiX model of one splice."""

    nodes: np.ndarray
    lower: np.ndarray
    """Connectivity (one-based node ids) of the lower (left) member hexahedra."""
    upper: np.ndarray
    flange_plates: np.ndarray
    web_plates: np.ndarray
    elastic: np.ndarray
    """Mask over ``vstack(lower, upper)``: the cells kept elastic, far from the splice."""
    bolts: list[Bolt]
    fixed_end: np.ndarray
    loaded_end: np.ndarray
    contact: list[tuple[int, int]]
    """(lower, upper) node pairs on the bearing end faces."""
    size: float
    lower_steel: Steel
    upper_steel: Steel
    plate_steel: Steel
    column: bool
    reach: float
    """Distance from the splice line to each far end [mm]."""
    sections: tuple = ()
    """Nodes of the flanges at the two measuring sections, a quarter of a depth past the
    plates: (lower top, lower bottom, upper top, upper bottom)."""
    arms: tuple[float, float] = (1.0, 1.0)
    """Distance between the flange centres of the lower and of the upper member [mm]."""
    measure: float = 0.0
    """|x| of the measuring sections [mm]."""

    @property
    def members(self) -> np.ndarray:
        return np.vstack([self.lower, self.upper])


# ------------------------------------------------------------------------- the mesh
def _bearing_k(splice) -> float:
    return 2.4 if splice.deformation_considered else 3.0


def _mirror(lines: list[float]) -> list[float]:
    return sorted(-v for v in lines)


def _member(nodes: list, shape, xs: list[float], ykeys, zkeys, h: float) -> _Grid:
    d, bf, tf, tw = shape.d, shape.bf, shape.tf, shape.tw
    grid = _Grid(nodes, len(nodes) + 1)
    ys = _lines(ykeys, -bf / 2, bf / 2, h)
    zs = _lines(zkeys, -d / 2, d / 2, h)

    def steel(cx: float, cy: float, cz: float) -> bool:
        return abs(cz) > d / 2 - tf or abs(cy) < tw / 2

    grid.fill(xs, ys, zs, steel)
    return grid


def _plate(nodes: list, xs, ys, zs) -> _Grid:
    grid = _Grid(nodes, len(nodes) + 1)
    grid.fill(xs, ys, zs, lambda cx, cy, cz: True)
    return grid


def _ids(grid: _Grid) -> np.ndarray:
    return np.array(sorted(grid.ids.values()), dtype=int)


def build_model(splice, size: float | None = None, fast: bool = False) -> SpliceModel:
    """Hexahedra of the two members and of the plates, the bolts with their holes, the
    two far ends and the bearing of the ends (bolted splices, ``BeamSplice`` and
    ``ColumnSplice``)."""
    if not isinstance(splice, (BeamSplice, ColumnSplice)):
        raise NotImplementedError("el modelo de CalculiX de este empalme llega en la fase 4")
    left, right = sp_scene._shapes(splice)
    fl, w, g = splice.flange, splice.web, splice.gap
    db = fl.bolt.diameter
    h = size or max(db / 2.0, 8.0)
    if fast:
        h *= 1.6
    r = db / 2
    column = isinstance(splice, ColumnSplice)
    dmax = max(left.d, right.d)
    Lf = fl.length
    Lw = w.length if w is not None else 0.0
    fine = g / 2 + max(Lf, Lw) + dmax / 4
    reach = g / 2 + max(Lf, Lw) + 1.5 * dmax
    fb = sp_scene.flange_bolts(splice)
    wb = sp_scene.web_bolts(splice)
    # ------------------------------------------------------------- grid lines
    xkeys = [g / 2, g / 2 + Lf, fine] + [x + f * r for x, _ in fb if x > 0 for f in (-1, 0, 1)]
    if w is not None:
        xkeys += [g / 2 + Lw] + [x + f * r for x, _ in wb if x > 0 for f in (-1, 0, 1)]
    xs_r = _lines(xkeys, g / 2, fine, h)
    xs_r += _graded(fine, reach, 1.5 * h, largest=max(dmax / 3, 4 * h))
    xs_l = _mirror(xs_r)
    ykeys = [fl.width / 2, -fl.width / 2]
    for s in (left, right):
        ykeys += [s.bf / 2, -s.bf / 2, s.tw / 2, -s.tw / 2]
    ykeys += [y + f * r for _, y in fb for f in (-1, 0, 1)]
    if fl.inner:
        ykeys += [s * (fl.gage / 2 + f * fl.inner_width / 2) for s in (-1, 1) for f in (-1, 1)]
    zkeys = [0.0]
    for s in (left, right):
        for zs in (1, -1):
            zkeys += [zs * s.d / 2, zs * (s.d / 2 - s.tf)]
    if fl.inner:
        for zs in (1, -1):
            z_in = left.d / 2 - left.tf
            zkeys.append(zs * (z_in - fl.inner_thickness))
    if w is not None:
        zkeys += [w.height / 2, -w.height / 2] + [z + f * r for _, z in wb for f in (-1, 0, 1)]
    nodes: list = []
    # ------------------------------------------------------------- members
    lower = _member(nodes, left, xs_l, ykeys, zkeys, h)
    upper = _member(nodes, right, xs_r, ykeys, zkeys, h)

    # ------------------------------------------------------------- plates
    def span(length: float) -> list[float]:
        inner = [v for v in xs_r if v <= g / 2 + length + EPS]
        mid = _lines([], -g / 2, g / 2, h) if g > EPS else [0.0]
        return sorted(set(_mirror(inner)) | set(mid) | set(inner))

    half, t = dmax / 2, fl.thickness
    flange_grids = []
    xf = span(Lf)
    yf = _lines(ykeys, -fl.width / 2, fl.width / 2, h)
    for zs in (1, -1):
        zz = sorted([zs * half, zs * (half + t)])
        flange_grids.append(_plate(nodes, xf, yf, zz))
    inner_grids = []
    if fl.inner:
        z_in, ti = left.d / 2 - left.tf, fl.inner_thickness
        for zs in (1, -1):
            zz = sorted([zs * (z_in - ti), zs * z_in])
            for ys in (1, -1):
                yc = ys * fl.gage / 2
                yy = _lines(ykeys, yc - fl.inner_width / 2, yc + fl.inner_width / 2, h)
                inner_grids.append((zs, _plate(nodes, xf, yy, zz)))
    web_grids = []
    tw_max = max(left.tw, right.tw)
    if w is not None:
        xw = span(Lw)
        zw = _lines(zkeys, -w.height / 2, w.height / 2, h)
        for ys in (1, -1):
            yy = sorted([ys * tw_max / 2, ys * (tw_max / 2 + w.thickness)])
            web_grids.append(_plate(nodes, xw, yy, zw))
    coords = np.array(nodes, dtype=float)

    # ------------------------------------------------------------- holes and bolts
    tol = r + EPS

    def patch(ids: np.ndarray, centre: dict[int, float]) -> np.ndarray:
        c = coords[ids - 1]
        keep = np.ones(len(ids), dtype=bool)
        for axis, value in centre.items():
            keep &= np.abs(c[:, axis] - value) <= tol
        return ids[keep]

    k = _bearing_k(splice)
    plate_steel = Steel(fl.Fy, fl.Fu)
    shallow = splice.shallow if column else None
    bolts: list[Bolt] = []
    for x, y in fb:
        side = 1 if x > 0 else -1
        shape, grid = (right, upper) if side > 0 else (left, lower)
        ids = _ids(grid)
        cz = coords[ids - 1, 2]
        for zs in (1, -1):
            flange = ids[zs * cz >= shape.d / 2 - shape.tf - EPS]
            member = patch(flange, {0: x, 1: y})
            plate_grid = flange_grids[0 if zs > 0 else 1]
            plates = [patch(_ids(plate_grid), {0: x, 1: y})]
            t_plates = t
            for zi, gi in inner_grids:
                if zi == zs:
                    hole = patch(_ids(gi), {0: x, 1: y})
                    if len(hole):
                        plates.append(hole)
                        t_plates += fl.inner_thickness
            planes = 2 if fl.inner else 1
            factor = filler_factor(splice.filler, splice.filler_developed) \
                if column and shape is shallow else 1.0
            mat = shape.material
            r_ult = min(planes * fl.bolt.Fnv * fl.bolt.area * factor,
                        k * db * shape.tf * mat.Fu, k * db * t_plates * fl.Fu)
            frame = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)) if zs > 0 else \
                ((1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, -1.0))
            bolts.append(Bolt("flange", (x, y, zs * shape.d / 2), frame, member,
                              np.concatenate(plates), r_ult, side))
    for x, z in wb:
        side = 1 if x > 0 else -1
        shape, grid = (right, upper) if side > 0 else (left, lower)
        ids = _ids(grid)
        web = ids[np.abs(coords[ids - 1, 1]) <= shape.tw / 2 + EPS]
        member = patch(web, {0: x, 2: z})
        plates = np.concatenate([patch(_ids(gw), {0: x, 2: z}) for gw in web_grids])
        mat = shape.material
        r_ult = min(2 * w.bolt.Fnv * w.bolt.area, k * w.bolt.diameter * shape.tw * mat.Fu,
                    k * w.bolt.diameter * 2 * w.thickness * w.Fu)
        frame = ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
        bolts.append(Bolt("web", (x, shape.tw / 2, z), frame, member, plates, r_ult, side))
    for b in bolts:
        if not len(b.member) or not len(b.plates):
            raise RuntimeError(f"agujero sin nodos en {b.center}")

    # ------------------------------------------------------------- ends and contact
    lo_ids, up_ids = _ids(lower), _ids(upper)
    fixed = lo_ids[np.abs(coords[lo_ids - 1, 0] + reach) < EPS]
    loaded = up_ids[np.abs(coords[up_ids - 1, 0] - reach) < EPS]
    contact: list[tuple[int, int]] = []
    if column and splice.finished_ends and g < EPS:
        face = {tuple(np.round(coords[i - 1, 1:], 3)): int(i)
                for i in lo_ids[np.abs(coords[lo_ids - 1, 0]) < EPS]}
        for i in up_ids[np.abs(coords[up_ids - 1, 0]) < EPS]:
            j = face.get(tuple(np.round(coords[i - 1, 1:], 3)))
            if j is not None:
                contact.append((j, int(i)))
    sections = []
    for ids, shape, sign in ((lo_ids, left, -1), (up_ids, right, 1)):
        c = coords[ids - 1]
        at = ids[np.abs(c[:, 0] - sign * fine) < EPS]
        z = coords[at - 1, 2]
        sections += [at[z > shape.d / 2 - shape.tf - EPS], at[z < -shape.d / 2 + shape.tf + EPS]]
    lower_cells = np.array(lower.cells, dtype=int)
    upper_cells = np.array(upper.cells, dtype=int)
    members = np.vstack([lower_cells, upper_cells])
    elastic = np.abs(coords[members - 1, 0].mean(axis=1)) > fine
    plates = [gr.cells for gr in flange_grids] + [gr.cells for _, gr in inner_grids]
    flange_cells = np.array([c for cells in plates for c in cells], dtype=int)
    web_cells = np.array([c for gr in web_grids for c in gr.cells], dtype=int).reshape(-1, 8)
    return SpliceModel(coords, lower_cells, upper_cells, flange_cells, web_cells, elastic,
                       bolts, fixed, loaded, contact, h,
                       Steel(left.material.Fy, left.material.Fu),
                       Steel(right.material.Fy, right.material.Fu), plate_steel, column,
                       reach, tuple(sections), (left.d - left.tf, right.d - right.tf), fine)


# ------------------------------------------------------------------------- the deck
@dataclass(frozen=True)
class FemLoads:
    name: str
    V: float = 0.0
    """Shear along the web (strong axis) [N]."""
    M: float = 0.0
    """Strong-axis moment at the splice line [N·mm]."""
    P: float = 0.0
    """Axial force [N], compression positive."""
    Vw: float = 0.0
    Mw: float = 0.0
    """Weak-axis shear and moment (columns)."""
    method: Method = Method.LRFD


def _set(f, name: str, ids) -> None:
    ids = [int(v) for v in ids]
    f.write(f"*NSET, NSET={name}\n")
    for i in range(0, len(ids), 12):
        f.write(", ".join(str(v) for v in ids[i:i + 12]) + ",\n")


def write_inp(path: str | Path, m: SpliceModel, loads: FemLoads, *, increments: int = 200,
              initial: float = 0.1, max_increment: float = 0.2) -> Path:
    """The CalculiX deck of one combination."""
    from openfemconex.inp import _material

    path = Path(path)
    n = len(m.nodes)
    extra = n
    h = BLOCK / 2
    with path.open("w") as f:
        f.write("** OpenFEMConex: bolted splice\n*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(m.nodes, start=1):
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")
        refs = []
        for b in m.bolts:
            ids = list(range(extra + 1, extra + BOLT_NODES + 1))
            c = np.array(b.center)
            u, v, a = (np.array(e) for e in b.frame)
            for _ in range(4):  # member ref, member rot, plate ref, plate rot
                extra += 1
                f.write(f"{extra}, {c[0]:.5f}, {c[1]:.5f}, {c[2]:.5f}\n")
            for su, sv, sa in _CUBE:
                extra += 1
                p = c + h * (su * u + sv * v + (sa + 1) * a)
                f.write(f"{extra}, {p[0]:.5f}, {p[1]:.5f}, {p[2]:.5f}\n")
            refs.append(ids)
        end = {}
        for name, x in (("FIXREF", -m.reach), ("FIXROT", -m.reach), ("LOADREF", 0.0),
                        ("LOADROT", 0.0)):
            extra += 1
            end[name] = extra
            f.write(f"{extra}, {x:.5f}, 0.0, 0.0\n")
        eid = 0
        nl = len(m.lower)
        sets = (("NEARLOWER", m.lower[~m.elastic[:nl]]), ("NEARUPPER", m.upper[~m.elastic[nl:]]),
                ("FAR", m.members[m.elastic]), ("FLANGEPL", m.flange_plates),
                ("WEBPL", m.web_plates))
        for name, cells in sets:
            if not len(cells):
                continue
            kind = "C3D8" if name == "FAR" else "C3D8I"
            f.write(f"*ELEMENT, TYPE={kind}, ELSET={name}\n")
            for c in cells:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
        laws = sorted({round(b.r_ult, 3) for b in m.bolts})
        for k, r in enumerate(laws):
            f.write(f"*ELEMENT, TYPE=C3D8, ELSET=BOLTS{k + 1}\n")
            for b, ids in zip(m.bolts, refs):
                if round(b.r_ult, 3) == r:
                    eid += 1
                    f.write(f"{eid}, " + ", ".join(str(v) for v in ids[4:]) + "\n")
        for dof in (2, 3):
            pairs = [ids for b, ids in zip(m.bolts, refs) if b.axis_dof == dof]
            if pairs:
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=CLAMP{dof}\n")
                for ids in pairs:
                    eid += 1
                    f.write(f"{eid}, {ids[0]}, {ids[2]}\n")
        if m.contact:
            f.write("*ELEMENT, TYPE=GAPUNI, ELSET=BEARING\n")
            for a, b in m.contact:
                eid += 1
                f.write(f"{eid}, {a}, {b}\n")
        for k, (b, ids) in enumerate(zip(m.bolts, refs)):
            for tag, holes, ref, rot in (("M", np.concatenate([b.member, ids[4:8]]), ids[0],
                                          ids[1]),
                                         ("P", np.concatenate([b.plates, ids[8:]]), ids[2],
                                          ids[3])):
                _set(f, f"H{tag}{k + 1}", holes)
                f.write(f"*RIGID BODY, NSET=H{tag}{k + 1}, REF NODE={ref}, ROT NODE={rot}\n")
        _set(f, "FIXED", m.fixed_end)
        f.write(f"*RIGID BODY, NSET=FIXED, REF NODE={end['FIXREF']}, "
                f"ROT NODE={end['FIXROT']}\n")
        _set(f, "LOADED", m.loaded_end)
        f.write(f"*RIGID BODY, NSET=LOADED, REF NODE={end['LOADREF']}, "
                f"ROT NODE={end['LOADROT']}\n")
        _set(f, "BOLTREF", [v for ids in refs for v in (ids[0], ids[2])])
        _set(f, "LOADREF", [end["LOADREF"], end["LOADROT"]])
        _set(f, "FIXREF", [end["FIXREF"], end["FIXROT"]])
        if m.sections:
            _set(f, "SECTIONS", np.concatenate(m.sections))
        for name, steel in (("LOWERSTEEL", m.lower_steel), ("UPPERSTEEL", m.upper_steel),
                            ("PLATESTEEL", m.plate_steel)):
            _material(f, name, steel.E, steel.nu, steel.plastic_curve())
        _material(f, "ELASTIC", m.lower_steel.E, m.lower_steel.nu)
        f.write("*SOLID SECTION, ELSET=NEARLOWER, MATERIAL=LOWERSTEEL\n\n")
        f.write("*SOLID SECTION, ELSET=NEARUPPER, MATERIAL=UPPERSTEEL\n\n")
        if m.elastic.any():
            f.write("*SOLID SECTION, ELSET=FAR, MATERIAL=ELASTIC\n\n")
        f.write("*SOLID SECTION, ELSET=FLANGEPL, MATERIAL=PLATESTEEL\n\n")
        if len(m.web_plates):
            f.write("*SOLID SECTION, ELSET=WEBPL, MATERIAL=PLATESTEEL\n\n")
        for k, r in enumerate(laws):
            E, curve = bolt_material(design_strength(r, loads.method), BLOCK)
            _material(f, f"BOLTLAW{k + 1}", E, 0.0, curve)
            f.write(f"*SOLID SECTION, ELSET=BOLTS{k + 1}, MATERIAL=BOLTLAW{k + 1}\n\n")
        for dof in (2, 3):
            if any(b.axis_dof == dof for b in m.bolts):
                f.write(f"*SPRING, ELSET=CLAMP{dof}\n{dof}, {dof}\n{K_CLAMP:.6e}\n")
        if m.contact:
            k_gap = CONTACT_STIFFNESS * m.lower_steel.E * m.size
            f.write(f"*GAP, ELSET=BEARING\n0.0, 1, 0, 0, , {k_gap:.6e}\n")
        f.write(f"*BOUNDARY\n{end['FIXREF']}, 1, 3\n{end['FIXROT']}, 1, 3\n")
        f.write(f"*STEP, INC={increments}\n*STATIC\n{initial}, 1.0, 1e-6, {max_increment}\n")
        f.write("*CONTROLS, PARAMETERS=TIME INCREMENTATION\n8, 10, 9, 30, 15, 4, 0, 10\n")
        f.write("*CLOAD\n")
        ref, rot = end["LOADREF"], end["LOADROT"]
        for node, dof, value in ((ref, 1, -loads.P), (ref, 2, loads.Vw), (ref, 3, -loads.V),
                                 (rot, 2, -loads.M), (rot, 3, loads.Mw)):
            if value:
                f.write(f"{node}, {dof}, {value:.6e}\n")
        f.write("*NODE PRINT, NSET=BOLTREF\nU\n*NODE PRINT, NSET=LOADREF\nU\n"
                "*NODE PRINT, NSET=FIXREF\nRF\n")
        if m.sections:
            f.write("*NODE PRINT, NSET=SECTIONS\nU\n")
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


# ------------------------------------------------------------------------- results
@dataclass
class FemResult:
    """What the checks and the report need from one CalculiX run."""

    converged: bool
    fraction: float
    """Fraction of the load reached."""
    bolt_forces: list[float]
    """Shear of each bolt from the Part 7 law [N] (order of ``SpliceModel.bolts``)."""
    bolt_deformations: list[float]
    """Shear deformation of each bolt [mm]."""
    rotation: float
    """Strong-axis rotation of the splice [rad]: the upper (right) measuring section
    relative to the lower (left) one, a quarter of a depth past the plates."""
    shortening: float
    """Approach of the two measuring sections along the member [mm] (shortening
    positive)."""
    member_peeq: float
    plate_peeq: float
    seconds: float = 0.0
    increments: int = 0

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def bolt_shears(u: dict, m: SpliceModel) -> list[float]:
    """Shear deformation of each bolt: the slip of the plate side of its cube relative
    to the member side, across the bolt."""
    n = len(m.nodes)
    out = []
    for k, b in enumerate(m.bolts):
        base = n + BOLT_NODES * k
        um, up = u.get(base + 1), u.get(base + 3)
        if um is None or up is None:
            out.append(0.0)
            continue
        slip = np.asarray(up[:3]) - np.asarray(um[:3])
        a = np.array(b.frame[2])
        out.append(float(np.linalg.norm(slip - slip.dot(a) * a)))
    return out


def _peeq(frd: dict, m: SpliceModel) -> tuple[float, float]:
    n = len(m.nodes)
    peeq = np.zeros(n)
    if "PE" in frd:
        ids, values = frd["PE"]
        keep = ids <= n
        peeq[ids[keep] - 1] = values[keep][:, 0]
    near = m.members[~m.elastic]
    member = float(peeq[near - 1].mean(axis=1).max()) if len(near) else 0.0
    plates = [c for c in (m.flange_plates, m.web_plates) if len(c)]
    plate = max((float(peeq[c - 1].mean(axis=1).max()) for c in plates), default=0.0)
    return member, plate


def read_result(base: Path, m: SpliceModel, run, method: Method = Method.LRFD) -> FemResult:
    from openfemconex.results import read_dat, read_frd

    dat = read_dat(base.with_suffix(".dat"))
    defs = bolt_shears(dat.get("displacements/BOLTREF", {}), m)
    forces = [bolt_force(design_strength(b.r_ult, method), d) for b, d in zip(m.bolts, defs)]
    rotation, shortening = section_motion(dat.get("displacements/SECTIONS", {}), m)
    member, plate = _peeq(read_frd(base.with_suffix(".frd")), m)
    return FemResult(run.converged, run.step_time if run.step else 0.0, forces, defs,
                     rotation, shortening, member, plate, run.seconds, run.increments)


def section_motion(u: dict, m: SpliceModel) -> tuple[float, float]:
    """(rotation [rad], shortening [mm]) of the splice from the displacements along the
    member of the flanges at the two measuring sections: each section turns by
    (u_bottom − u_top)/arm; the rotation of the splice is the difference, the
    shortening the approach of the centres."""
    if not u or len(m.sections) != 4:
        return 0.0, 0.0

    def mean(ids) -> float:
        values = [u[i][0] for i in ids if i in u]
        return float(np.mean(values)) if values else 0.0

    lt, lb, ut, ub = (mean(ids) for ids in m.sections)
    theta_l = (lb - lt) / m.arms[0]
    theta_u = (ub - ut) / m.arms[1]
    return float(theta_u - theta_l), float((lt + lb) / 2 - (ut + ub) / 2)


def _turn(points: np.ndarray, column: bool) -> np.ndarray:
    """A column stands up: x (its axis) becomes z, as in :mod:`sp_scene`."""
    if not column:
        return points
    x, y, z = points.T
    return np.column_stack([-z, y, x])


def write_vtu(path: Path, m: SpliceModel, frd: Path | None) -> Path:
    from openfemconex.results import read_frd, von_mises
    from openfemconex.vtk import _array

    n = len(m.nodes)
    blocks_ = [(m.lower, LOWER), (m.upper, UPPER), (m.flange_plates, FLANGE_PLATES),
               (m.web_plates, WEB_PLATES)]
    conn = np.vstack([c for c, _ in blocks_ if len(c)]) - 1
    part = np.concatenate([np.full(len(c), p) for c, p in blocks_ if len(c)])
    near = np.concatenate([~m.elastic, np.ones(len(m.flange_plates) + len(m.web_plates),
                                                bool)]).astype(int)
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

        fields["U"] = _turn(nodal("DISP", 3), m.column)
        fields["von_Mises"] = von_mises(nodal("STRESS", 6))
        fields["PEEQ"] = nodal("PE", 1)[:, 0]
    with path.open("w") as f:
        f.write('<?xml version="1.0"?>\n<VTKFile type="UnstructuredGrid" version="0.1" '
                'byte_order="LittleEndian">\n<UnstructuredGrid>\n')
        f.write(f'<Piece NumberOfPoints="{n}" NumberOfCells="{len(conn)}">\n<Points>\n')
        _array(f, "Points", _turn(m.nodes, m.column), "%.6f")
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
def _bolt_check(kind: str, res: FemResult, m: SpliceModel, ed: Edition, combo: str,
                method: Method) -> CheckResult | None:
    """The most loaded bolt of a group: its shear from the FEM against the available
    strength of one bolt (φ R_ult or R_ult/Ω). The law of each bolt reaches that strength
    at Δ_max = 0.34 in. and stays there; past Δ_max the demand grows with Δ/Δ_max, so a
    bolt that ruptures shows a ratio above one."""
    idx = [i for i, b in enumerate(m.bolts) if b.kind == kind]
    if not idx:
        return None
    worst = max(idx, key=lambda i: res.bolt_deformations[i])
    clause = f"{ed.aisc} J3.7, J3.10; AISC Manual Parte 7; FEM"
    c = _calc(method, combo)
    rn = c.step(r"R_{ult}", r"\min(n_s F_{nv}A_b h_f,\ k\,d\,t\,F_u)", m.bolts[worst].r_ult,
                Kind.FORCE, f"{ed.aisc} J3.7, J3.10, J5.2")
    cap = c.available(rn, BOLT_RESISTANCE, Kind.FORCE, f"{ed.aisc} J3.7", "R_{ult}")
    delta = c.step(r"\Delta", "FEM", res.bolt_deformations[worst], Kind.LENGTH, "FEM")
    c.step(r"\Delta_{max}", "0.34 in", DELTA_MAX, Kind.LENGTH, "AISC Manual Parte 7")
    if delta <= DELTA_MAX:
        demand = c.step("r_u", r"\phi R_{ult}(1 - e^{-10\Delta})^{0.55}", res.bolt_forces[worst],
                        Kind.FORCE, "AISC Manual Parte 7")
    else:
        demand = c.step("r_u", r"\phi R_{ult}\,\Delta/\Delta_{max}", cap * delta / DELTA_MAX,
                        Kind.FORCE, "FEM")
    return c.result(f"splice.fem_{kind}_bolt", clause, demand, cap, Kind.FORCE)


def fem_checks(splice, res: FemResult, m: SpliceModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    label = f"{combo} · FEM"
    out = [c for c in (_bolt_check("flange", res, m, ed, label, method),
                       _bolt_check("web", res, m, ed, label, method)) if c is not None]
    out += [_strain("splice.fem_plate_strain", res.plate_peeq, strain_limit, label),
            _strain("splice.fem_member_strain", res.member_peeq, strain_limit, label)]
    if not res.converged:
        c = _calc(method, label)
        c.step(r"\lambda", "fracción de la carga alcanzada", res.fraction)
        out.append(c.result("splice.fem_converged", "FEM", 1.0, res.fraction,
                            Kind.DIMENSIONLESS))
    return out


# ------------------------------------------------------------------------- solve
@dataclass
class FemSide:
    """FEM of one combination (the name keeps the shape of the other connections)."""

    side: str
    combo: str
    results: FemResult
    model: SpliceModel
    checks: list[CheckResult] = field(default_factory=list)
    vtu: Path | None = None


def solve_combination(splice, combo, workdir: str | Path, *, ed: Edition = CURRENT,
                      ccx: str | None = None, threads: int | None = None,
                      reuse: bool = True, cancel=None, progress=None, fast: bool = False,
                      size: float | None = None, strain_limit: float = STRAIN_LIMIT,
                      started=None, settings=None) -> list[FemSide]:
    """Solve one combination (``splice_project.Combination``) with CalculiX.
    ``settings`` (``model.MeshSettings``) gives the element size next to the holes when
    it sets one."""
    import json

    from openfemconex.i18n import tr
    from openfemconex.runner import read_run, run_ccx
    from openfemconex.solve import file_stem

    if size is None and settings is not None and settings.size_fine:
        size = settings.size_fine

    def stage(text: str) -> None:
        if progress is not None:
            progress(text)

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    if not any((combo.V, combo.M, combo.P, combo.Vw, combo.Mw)):
        return []
    stage(tr("Generando la malla"))
    m = build_model(splice, size, fast)
    stem = file_stem(combo.name)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    stage(tr("Escribiendo el archivo de CalculiX (.inp)"))
    column = m.column
    write_inp(inp, m, FemLoads(combo.name, combo.V, combo.M, combo.P,
                               combo.Vw if column else 0.0, combo.Mw if column else 0.0,
                               combo.method))
    done = workdir / f"{stem}.json"
    if started is not None:
        started(combo.name, workdir / f"{stem}.sta")
    frd = inp.with_suffix(".frd")
    solved = done.exists() and frd.exists() and done.stat().st_mtime >= frd.stat().st_mtime
    if reuse and solved and previous == inp.read_text():
        stage(tr("Los datos no cambiaron: se reutiliza la solución anterior"))
        run = read_run(inp)
    else:
        stage(tr("CalculiX resolviendo"))
        run = run_ccx(inp, threads=threads, executable=ccx, cancel=cancel)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage(tr("Leyendo los resultados"))
    res = read_result(run.base, m, run, combo.method)
    done.write_text(json.dumps(res.to_dict(), indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, frd)
    side = "columna" if column else "viga"
    return [FemSide(side, combo.name, res, m,
                    fem_checks(splice, res, m, ed, combo.name, combo.method, strain_limit),
                    vtu)]

