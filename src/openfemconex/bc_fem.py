# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a beam continuous over a column.

The mesh is that of the column on a beam (:mod:`openfemconex.cb_fem`: members of
hexahedra, plate in contact, bolts and weld as springs) turned half a turn about the beam
axis, so that the column stands on the loaded flange. This module works in those turned
axes, (x, −y, −z) of :mod:`bc_scene`; only the result file for the viewer goes back to the
real position. What changes with respect to a column on a beam:

* the plate and its bolts are centred on the beam web and the column may be offset; in VC-3
  the plate is tied to the beam flange along its two welded edges; in VC-4 the beam stops at
  its end;
* the end of the column stub is fixed, and the combination is applied to the beam: shear
  and moment at the two cut sections (so that at the column axis they are those of the
  data), the load on the top flange over the column and the force along the beam at
  mid-depth. The reactions of the column are then those of the analytic design, by
  equilibrium;
* a beam with a slope keeps its own axes: the column leans in the model, its section is
  that of the cut by the plate and the combination comes in beam axes
  (``Combination.beam_values``);
* across the beam there are two cases, as in the analytic design. If the
  **stiffeners** restrain the joint, the top flange carries the lateral force of the
  combination plus the bracing force P_br of Appendix 6 and is free to move: the
  stiffened web, the weld or bolts and the column take that force and its moment. If a
  **brace** holds the bottom flange, the top flange carries only the lateral force of the
  combination and is then held where it is (a first step), before the other loads come.

Units: N, mm.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from openconex.connections.beam_on_column.support import BeamOnColumn
from openconex.connections.column_on_beam.support import (
    BeamSide,
    BoltGrid,
    ColumnOnBeam,
    ColumnSection,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.units import Kind

from openfemconex import cb_fem
from openfemconex.bc_varying import Varying, varying_of
from openfemconex.cb_fem import (
    CURVE,
    EPS,
    CBCurve,
    CBFemModel,
    FemLoads,
    FemResult,
    FemSide,
    Weld,
)
from openfemconex.checks import CURRENT, Edition, _calc
from openfemconex.model import Steel
from openfemconex.shear_tab_fem import STRAIN_LIMIT
from openfemconex.splice_fem import _set

__all__ = ["CURVE", "LATERAL_CURVE", "Lateral", "LateralCurve", "build_model", "fem_checks",
           "inverted", "lateral", "lateral_blocks", "lateral_curve", "lateral_figure",
           "moment_rotation", "solve_combination", "stiffness_checks",
           "wanted_curves", "write_inp", "write_vtu"]

P = "beam_on_column"
TURN = np.array([1.0, -1.0, -1.0])
"""From the axes of the model to those of the connection, and back."""


@dataclass(frozen=True)
class InvertedSupport(ColumnOnBeam):
    """The support turned upside down, as :mod:`cb_fem` meshes it."""

    plate_offset: float = 0.0
    """The plate and the bolts are centred on the beam web."""
    beam_reach: tuple[float, float] | None = None
    """Beam on the −x and +x sides of the column."""
    plate_weld: float = 0.0
    tilt_x: float = 0.0
    """Lean of the column from the perpendicular to the plate [degrees]."""
    true_column: ColumnSection | None = None
    """Section across the axis of a leaning column; ``column`` is its cut by the plate."""
    weld_size: float = 0.0
    weld_dihedral: float = 90.0
    varying: Varying | None = None

    def __post_init__(self) -> None:
        """The data were checked by :class:`BeamOnColumn`."""


def turn_of(conn: BeamOnColumn) -> np.ndarray:
    """From the axes of the model to the real ones: the half turn, and the slope of the
    beam (a matrix)."""
    if not conn.slope:
        return TURN
    a = math.radians(conn.slope)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0.0, -s], [0.0, 1.0, 0.0], [s, 0.0, c]]) * TURN


def axis_crossing(conn: BeamOnColumn) -> float:
    """x, along the beam from the centre of the plate, of the point where the axes of the
    beam and of the column cross: the forces of the data are given there. The column axis
    starts at the bottom of the plate."""
    return (conn.beam.shape.d / 2 + conn.tp) * math.tan(math.radians(conn.slope))


def inverted(conn: BeamOnColumn) -> InvertedSupport:
    beam, bolts, col = conn.beam, conn.bolts, conn.footprint
    half = max(conn.plate.length if conn.plate is not None else 0.0, col.length) / 2
    reach = max(cb_fem.BEAM_REACH * beam.shape.d, half + beam.shape.d)
    varying = varying_of(conn)
    left = right = reach
    if varying is not None:
        left, right = varying.reach(0, reach), varying.reach(1, reach)
    if beam.end_distance is not None:
        right = min(right, beam.end_distance)
    grid = None if bolts is None else BoltGrid(
        bolts.bolt, 2, 2, bolts.spacing, bolts.gage, bolts.slip_critical, bolts.pretension)
    return InvertedSupport(
        col, BeamSide(beam.shape, beam.end_distance), conn.weld, conn.plate, grid,
        conn.stiffeners, eccentricity=-conn.eccentricity, milled=conn.milled,
        beam_reach=(left, right), varying=varying, plate_weld=conn.plate_weld, tilt_x=-conn.slope,
        true_column=conn.column if conn.slope else None,
        weld_size=conn.weld.size if conn.slope else 0.0,
        weld_dihedral=90.0 - abs(conn.slope))


def _edge_weld(conn: InvertedSupport, m: CBFemModel) -> Weld:
    """VC-3: fillets of the plate along the two edges of the beam flange (or of the plate
    when it is the narrower): one station per pair of coincident nodes."""
    flange = {tuple(np.round(m.nodes[i - 1], 3)): int(i) for i in np.unique(m.beam)
              if abs(m.nodes[i - 1, 2]) < EPS}
    on = [int(i) for i in np.unique(m.plates) if abs(m.nodes[i - 1, 2]) < EPS
          and tuple(np.round(m.nodes[i - 1], 3)) in flange]
    # the outer line of common nodes on each side: the mesh may have merged the edges of the
    # flange, the plate and the column when they nearly meet
    y = m.nodes[np.array(on) - 1, 1]
    on = [i for i, v in zip(on, y) if min(v - y.min(), y.max() - v) < EPS]
    on.sort(key=lambda i: (m.nodes[i - 1, 1] > 0, m.nodes[i - 1, 0]))
    pairs, lengths, near, faces, position = [], [], [], [], []
    for side in (False, True):
        line = [i for i in on if (m.nodes[i - 1, 1] > 0) == side]
        x = m.nodes[np.array(line) - 1, 0]
        gaps = np.diff(x)
        first = len(pairs)
        for k, i in enumerate(line):
            pairs.append((i, flange[tuple(np.round(m.nodes[i - 1], 3))]))
            lengths.append(float((gaps[k - 1] if k else 0.0)
                                 + (gaps[k] if k < len(gaps) else 0.0)) / 2)
            near.append([first + j for j in (k - 1, k + 1) if 0 <= j < len(line)])
            faces.append(int(side))
            position.append(float(x[k]))
    return Weld("plate", pairs, [[k] for k in range(len(pairs))], lengths, near, 1.0,
                conn.plate_weld, conn.weld.FEXX, faces, position, both_sides=False)


def build_model(conn: BeamOnColumn, size: float | None = None,
                fast: bool = False) -> CBFemModel:
    """The mesh of :func:`cb_fem.build_model` with the weld of the plate in VC-3. In VC-4
    the end of the beam is a free edge."""
    turned = inverted(conn)
    m = cb_fem.build_model(turned, size, fast)
    if turned.varying is not None and turned.varying.base:
        # one steel for the beam and its haunch: the weaker
        m.beam_steel = min((cb_fem._steel(x.material) for x in
                            (conn.beam.shape, conn.beam.profile.haunch.beam)),
                           key=lambda x: x.Fy)
    if turned.plate is not None and turned.bolts is None:
        m.welds.append(_edge_weld(turned, m))
    if conn.stiffeners is not None and conn.plate is None:
        m.plate_steel = Steel(Fy=conn.stiffeners.Fy, Fu=max(1.1 * conn.stiffeners.Fy, 400.0))
    return m


# ------------------------------------------------------------------------- loads
@dataclass(frozen=True)
class Lateral:
    """How the joint is held across the beam in one combination."""

    held: bool
    """The top flange is held (a brace restrains the bottom flange); otherwise the
    stiffeners restrain the joint."""
    bracing: float = 0.0
    """P_br of Appendix 6 on the top flange [N], only when not held."""


def lateral(checks: list[CheckResult]) -> Lateral:
    """The case that the analytic design used for the combination of ``checks``, with its
    P_br."""
    by_key = {c.id.split(".")[-1]: c for c in checks}
    r = by_key.get("joint_stiffness")
    if r is None or not r.applicable:
        return Lateral(True)
    return Lateral(False, next(s.value for s in r.steps if s.symbol == "P_{br}"))


def end_moment(moment: float, shear: float, distance: float) -> float:
    """Beam moment at a cut a ``distance`` from the column whose shear pushes the column
    down, for a ``moment`` at the column axis (positive with the bottom flange in
    tension)."""
    return moment + shear * distance


def _top_nodes(conn: BeamOnColumn, m: CBFemModel) -> np.ndarray:
    """Nodes of the top flange over the plate end of the column, on the web."""
    s = conn.beam.shape
    ids = np.unique(m.beam)
    c = m.nodes[ids - 1]
    varying = varying_of(conn)
    top, tw = np.full(len(c), -s.d), s.tw
    if varying is not None:
        top, tw = varying.rises(c[:, 0])[1] - s.d, varying.upper[2]
    return ids[(np.abs(c[:, 2] - top) < 1e-3) & (np.abs(c[:, 1]) <= tw / 2 + 0.5)
               & (np.abs(c[:, 0]) <= conn.footprint.length / 2 + EPS)]


def _shares(m: CBFemModel, ids: np.ndarray) -> np.ndarray:
    """Part of a line load along x that goes to each node of a strip."""
    x = np.round(m.nodes[ids - 1, 0], 3)
    lines = np.unique(x)
    width = np.gradient(lines) if len(lines) > 1 else np.ones(1)
    width[[0, -1]] *= 0.5 if len(lines) > 1 else 1.0
    count = np.array([np.sum(x == v) for v in lines])
    share = (width / count)[np.searchsorted(lines, x)]
    return share / share.sum()


def _loaded_ends(m: CBFemModel, conn: BeamOnColumn, values: dict[str, float]) -> CBFemModel:
    """The model without the rigid section of a beam end that carries nothing (VC-4)."""
    if conn.beam.end_distance is None or values.get("V2") or values.get("M2"):
        return m
    return replace(m, beam_x=m.beam_x[:1], beam_ends=m.beam_ends[:1])


def write_inp(path: str | Path, m: CBFemModel, conn: BeamOnColumn, combo, hold: Lateral,
              *, displacement: float | None = None) -> Path:
    """The CalculiX deck of one combination (``beam_on_column_project.Combination``). With
    ``displacement`` it is that of the lateral curve: no loads, the top flange pushed across
    the beam and every increment printed."""
    v = combo.beam_values() if displacement is None else {}
    s = conn.beam.shape
    crossing = axis_crossing(conn)
    top = _top_nodes(conn, m)
    shares = _shares(m, top)
    # the side to which the offset of the column already bends the joint
    sign = -1.0 if conn.eccentricity < 0 else 1.0
    push = abs(v.get("Hy", 0.0)) + (0.0 if hold.held else hold.bracing)
    steps = 2 if displacement is None and hold.held and push > 0 else 1

    def load(f, node: int, dof: int, value: float) -> None:
        if abs(value) > 1e-9:
            f.write(f"{node}, {dof}, {value:.6e}\n")

    def lateral_load(f) -> None:
        for i, q in zip(top, shares):
            load(f, int(i), 2, sign * push * q)

    def beam_loads(f, beam_refs) -> None:
        both = len(beam_refs) == 2
        # P goes on the flange over the plate, not where the axes cross
        shift = v.get("P", 0.0) * (crossing - float(shares @ m.nodes[top - 1, 0]))
        for k, (ref, rot) in enumerate(beam_refs):
            V, M = v.get(f"V{k + 1}", 0.0), v.get(f"M{k + 1}", 0.0)
            if not both:  # the other side carries nothing but its share of Hx
                V += v.get("V2", 0.0)
            side = -1 if k == 0 else 1
            load(f, ref, 1, v.get("Hx", 0.0) / (2 if both else 1))
            load(f, ref, 3, V)
            load(f, rot, 2, side * end_moment(M, V, side * (m.beam_x[k] - crossing))
                 - (shift if k == 0 else 0.0))
        for i, q in zip(top, shares):
            load(f, int(i), 3, v.get("P", 0.0) * q)

    def begin(f, last: bool = True) -> None:
        f.write("*STEP, INC=200\n*STATIC\n0.25, 1.0, 1e-6, 0.5\n" if displacement is None
                else "*STEP, INC=400\n*STATIC\n"
                     f"{cb_fem.CURVE_INCREMENT / 2}, 1.0, {cb_fem.CURVE_MIN_INCREMENT:g}, "
                     f"{cb_fem.CURVE_INCREMENT}\n")
        f.write("*CONTROLS, PARAMETERS=TIME INCREMENTATION\n8, 10, 9, 30, 15, 4, 0, 10\n")

    def end(f) -> None:
        if m.bolts:
            f.write("*NODE PRINT, NSET=BOLTREF\nU\n")
        f.write("*NODE PRINT, NSET=COLREF\nRF\n*NODE PRINT, NSET=TOPFLANGE\nU, RF\n")
        if displacement is None:
            f.write("*NODE PRINT, NSET=WELDNODES\nU\n")
            if m.contact:
                f.write("*NODE PRINT, NSET=CONTACTNODES\nU\n")
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")

    def history(f, beam_refs, col_refs) -> None:
        _set(f, "TOPFLANGE", top)
        ref, rot = col_refs["top"]
        f.write(f"*BOUNDARY\n{ref}, 1, 3\n{rot}, 1, 3\n")
        if displacement is None and hold.held and steps == 1:
            f.write("TOPFLANGE, 2, 2\n")
        begin(f)
        if displacement is not None:
            f.write(f"*BOUNDARY\nTOPFLANGE, 2, 2, {sign * displacement:.6e}\n")
            end(f)
            return
        f.write("*CLOAD\n")
        lateral_load(f)
        if steps == 2:
            end(f)
            begin(f)
            f.write("*BOUNDARY, FIXED\nTOPFLANGE, 2, 2\n*CLOAD\n")
        beam_loads(f, beam_refs)
        end(f)

    return cb_fem.write_inp(path, m, FemLoads(combo.name, method=combo.method),
                            ref_z=-s.d / 2, history=history)


def steps_of(combo, hold: Lateral) -> int:
    """Steps of the deck of a combination: the lateral force goes first when the top
    flange is held afterwards."""
    return 2 if hold.held and combo.values.get("Hy") else 1


def write_vtu(path: Path, m: CBFemModel, frd: Path | None,
              turn: np.ndarray | None = None) -> Path:
    """Results for the viewer, in the real position."""
    return cb_fem.write_vtu(path, m, frd, turn=TURN if turn is None else turn)


# ------------------------------------------------------------------------- checks
def fem_checks(conn: BeamOnColumn, res: FemResult, m: CBFemModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    out = []
    for c in cb_fem.fem_checks(inverted(conn), res, m, ed, combo, method, strain_limit):
        out.append(c.model_copy(update={
            "id": c.id.replace(cb_fem.P, P, 1),
            "text_id": (c.text_id or "").replace(cb_fem.P, P, 1) or None}))
    return out


# ------------------------------------------------------------------------- solve
def solve_combination(conn: BeamOnColumn, combo, workdir: str | Path, *,
                      ed: Edition = CURRENT, ccx: str | None = None,
                      threads: int | None = None, reuse: bool = True, cancel=None,
                      progress=None, fast: bool = False, size: float | None = None,
                      strain_limit: float = STRAIN_LIMIT, started=None,
                      settings=None) -> list[FemSide]:
    """Solve one combination (``beam_on_column_project.Combination``) with CalculiX."""
    from openconex.connections.beam_on_column.support import check_beam_on_column

    from openfemconex.i18n import tr
    from openfemconex.runner import read_run, run_ccx
    from openfemconex.solve import file_stem

    if size is None and settings is not None and getattr(settings, "size_fine", None):
        size = settings.size_fine

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    if not combo.any_load():
        return []
    hold = lateral(check_beam_on_column(conn, combo.forces(), combo.method, combo.name))
    steps = steps_of(combo, hold)
    stage("Generando la malla")
    m = _loaded_ends(build_model(conn, size, fast), conn, combo.values)
    stem = file_stem(combo.name)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    stage("Escribiendo el archivo de CalculiX (.inp)")
    write_inp(inp, m, conn, combo, hold)
    done = workdir / f"{stem}.json"
    if started is not None:
        started(combo.name, workdir / f"{stem}.sta")
    frd = inp.with_suffix(".frd")
    solved = done.exists() and frd.exists() and done.stat().st_mtime >= frd.stat().st_mtime
    if reuse and solved and previous == inp.read_text():
        stage("Los datos no cambiaron: se reutiliza la solución anterior")
        run = read_run(inp, steps)
    else:
        stage("CalculiX resolviendo")
        run = run_ccx(inp, steps=steps, threads=threads, executable=ccx, cancel=cancel)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage("Leyendo los resultados")
    res = cb_fem.read_result(run.base, m, run, combo.method, steps)
    done.write_text(json.dumps(res.to_dict(), indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, frd, turn_of(conn))
    return [FemSide("viga", combo.name, res, m,
                    fem_checks(conn, res, m, ed, combo.name, combo.method, strain_limit),
                    vtu)]


# ------------------------------------------------------------------------- curves
LATERAL_CURVE = "Curva fuerza-desplazamiento lateral"
LATERAL_DRIFT = 0.03
"""Largest displacement of the lateral curve, over the depth of the beam."""


def wanted_curves(data: dict) -> tuple[str, ...]:
    """Curves asked for in the data: ``rotation`` (``curve``) and ``lateral``
    (``lateral_curve``)."""
    return tuple(k for k, name in (("rotation", "curve"), ("lateral", "lateral_curve"))
                 if data.get(name))


@dataclass
class LateralCurve:
    """Force across the beam at the top flange against its displacement, with the column
    stub fixed and no other load: the stiffness that the joint gives to the restraint of
    the support."""

    points: list[tuple[float, float]]
    """(displacement [mm], force [N]) from (0, 0), one per increment."""
    bolt_tensions: list[float]
    bolt_rupture: float
    """F_nt A_b of one bolt [N] (0 without bolts)."""
    column_flexibility: float
    """d² L_c / (3 E I_c): displacement of the top flange for a unit force with the column
    pinned at its base [mm/N]."""
    converged: bool
    vtu: Path | None = None

    @property
    def K_joint(self) -> float:
        """Initial stiffness of the joint with the column stub of the model [N/mm]."""
        for u, f in self.points[1:]:
            if u > 0:
                return f / u
        return 0.0

    @property
    def K_total(self) -> float:
        """Stiffness with the whole column, to compare with β_br [N/mm]."""
        k = self.K_joint
        return 1 / (1 / k + self.column_flexibility) if k > 0 else 0.0

    @property
    def F_max(self) -> float:
        return max((f for _, f in self.points), default=0.0)

    @property
    def u_bolt(self) -> float | None:
        """Displacement when the most loaded bolt reaches F_nt A_b."""
        if self.bolt_rupture <= 0:
            return None
        us = [u for u, _ in self.points]
        for (t0, u0), (t1, u1) in zip(zip(self.bolt_tensions, us),
                                      zip(self.bolt_tensions[1:], us[1:])):
            if t0 < self.bolt_rupture <= t1:
                return u0 + (u1 - u0) * (self.bolt_rupture - t0) / (t1 - t0)
        return None


def _curve_model(conn: BeamOnColumn, size: float | None, fast: bool, settings) -> CBFemModel:
    if size is None and settings is not None and getattr(settings, "size_fine", None):
        size = settings.size_fine
    return _loaded_ends(build_model(conn, size, fast), conn, {})


def moment_rotation(conn: BeamOnColumn, workdir: str | Path, *, size: float | None = None,
                    fast: bool = False, settings=None, **options) -> CBCurve:
    """Moment-rotation curve of the joint in the plane of the beam: the end of the column
    stub is turned with the beam fixed at its cut sections (only one in VC-4)."""
    m = _curve_model(conn, size, fast, settings)
    return cb_fem.moment_rotation(inverted(conn), workdir, axis="y", fast=fast, model=m,
                                  turn=turn_of(conn), **options)


def _column_flexibility(conn: BeamOnColumn) -> float:
    _, EI = cb_fem._bending(inverted(conn), "x")
    return conn.beam.shape.d ** 2 * conn.column_length / (3 * EI)


def lateral_curve(conn: BeamOnColumn, workdir: str | Path, *, ccx: str | None = None,
                  threads: int | None = None, reuse: bool = True, cancel=None,
                  progress=None, fast: bool = False, size: float | None = None,
                  settings=None, started=None) -> LateralCurve:
    """Solve the lateral force-displacement curve (see :class:`LateralCurve`)."""
    from openconex.core.materials import BOLTS

    from openfemconex.i18n import tr
    from openfemconex.results import read_dat_history
    from openfemconex.runner import read_run, run_ccx
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    @dataclass
    class _NoLoads:
        name: str = LATERAL_CURVE
        method: Method = Method.LRFD
        values: dict[str, float] = field(default_factory=dict)

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = _curve_model(conn, size, fast, settings)
    stem = file_stem(LATERAL_CURVE)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    write_inp(inp, m, conn, _NoLoads(), Lateral(False),
              displacement=LATERAL_DRIFT * conn.beam.shape.d)
    if started is not None:
        started(LATERAL_CURVE, workdir / f"{stem}.sta")
    frd, dat = inp.with_suffix(".frd"), inp.with_suffix(".dat")
    if reuse and previous == inp.read_text() and frd.exists() and dat.exists():
        stage("Los datos no cambiaron: se reutiliza la solución anterior")
        run = read_run(inp)
    else:
        stage("CalculiX resolviendo")
        run = run_ccx(inp, threads=threads, executable=ccx, cancel=cancel)
    stage("Leyendo los resultados")
    top = read_dat_history(dat, "displacements/TOPFLANGE")
    forces = read_dat_history(dat, "forces/TOPFLANGE")
    bolts = read_dat_history(dat, "displacements/BOLTREF")
    points, tensions = [(0.0, 0.0)], [0.0]
    for k, (_, rf) in enumerate(forces):
        u = top[k][1] if k < len(top) else {}
        points.append((abs(float(np.mean([v[1] for v in u.values()]))) if u else 0.0,
                       abs(float(sum(v[1] for v in rf.values())))))
        ts, _ = cb_fem.bolt_forces(bolts[k][1], m, Method.LRFD) if k < len(bolts) else ([], [])
        tensions.append(max(ts, default=0.0))
    rupture = 0.0
    if conn.bolts is not None and m.bolts:
        b = conn.bolts.bolt
        rupture = BOLTS[b.grade].Fnt * math.pi * b.diameter ** 2 / 4
    vtu = write_vtu(workdir / f"{stem}.vtu", m, frd, turn_of(conn))
    return LateralCurve(points, tensions, rupture, _column_flexibility(conn), run.converged,
                        vtu)


def stiffness_checks(curve: LateralCurve | None, combos: list) -> list[CheckResult]:
    """β_br of Appendix 6 against the stiffness of the model, for the combination that asks
    for the most (``combos``: ``ComboResult`` of the project). Only when the stiffeners
    restrain the joint."""
    if curve is None:
        return []
    asked = [c for r in combos for c in r.checks
             if c.id == f"{P}.joint_stiffness" and c.applicable]
    if not asked:
        return []
    worst = max(asked, key=lambda c: c.demand)
    clause = "AISC 360-22 Appendix 6 §6.2.2, §6.3.1b; FEM"
    c = _calc(Method.LRFD, LATERAL_CURVE)
    K = Kind.FORCE_PER_LENGTH
    beta = c.step(r"\beta_{br}", _step_text("rigidez exigida, combinación {name}", worst.combo),
                  worst.demand, K, clause)
    have = c.step(r"\beta", r"\left[\frac{1}{K_{FEM}} + \frac{d^2 L_c}{3 E I_c}\right]^{-1}",
                  curve.K_total, K, "FEM", K_FEM=(curve.K_joint, K))
    return [c.result(f"{P}.fem_joint_stiffness", clause, beta, have, K)]


def _step_text(text: str, name: str) -> str:
    from openfemconex.i18n import tr

    return r"\text{" + tr(text, name=name) + "}"


def lateral_figure(curve: LateralCurve, path: str | Path, units=None,
                   size: tuple[float, float] = (6.4, 4.2)) -> Path:
    """PNG of the lateral curve with its initial stiffness and the rupture of a bolt."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from openconex.report.builder import fmt
    from openconex.units import UnitSystem

    from openfemconex.i18n import tr

    units = units or UnitSystem()

    def scale(kind: Kind) -> tuple[float, str]:
        value, unit = fmt(1e3, kind, units, 6).split(maxsplit=1)
        return float(value) / 1e3, unit

    ku, unit_u = scale(Kind.LENGTH)
    kf, unit_f = scale(Kind.FORCE)
    us = [ku * u for u, _ in curve.points]
    fs = [kf * f for _, f in curve.points]
    top = max(fs) * 1.15 or 1.0
    fig, ax = plt.subplots(figsize=size, dpi=150)
    try:
        ax.plot(us, fs, color="#1f5fa8", lw=2, marker="o", ms=2.5, label="CalculiX")
        k = curve.K_joint * kf / ku
        ax.plot([0, top / k], [0, top], color="#2e9e4f", lw=1.2, ls="--",
                label=tr("rigidez inicial de la junta"))
        if curve.u_bolt is not None:
            ax.axvline(ku * curve.u_bolt, color="#d03040", lw=1,
                       label=tr("rotura del primer perno a tracción"))
        ax.set_xlabel(tr("Desplazamiento lateral del ala superior [{unit}]", unit=unit_u))
        ax.set_ylabel(tr("Fuerza lateral [{unit}]", unit=unit_f))
        ax.set_xlim(0, max(us) * 1.02)
        ax.set_ylim(0, top)
        ax.grid(True, color="#dddddd", lw=0.6)
        ax.legend(fontsize=7, loc="lower right")
        fig.tight_layout()
        fig.savefig(path)
    finally:
        plt.close(fig)
    return Path(path)


def lateral_blocks(curve: LateralCurve, checks: list[CheckResult], units,
                   figure: str = "") -> list:
    """Report blocks of the lateral curve and its stiffness check (``checks``)."""
    from openconex.report.builder import fmt

    from openfemconex.i18n import tr
    from openfemconex.report import _checks_block, _traces_block

    K = Kind.FORCE_PER_LENGTH
    title = tr(LATERAL_CURVE)
    rows = [["Rigidez inicial de la junta, con el tramo de columna del modelo",
             fmt(curve.K_joint, K, units)],
            ["Rigidez con la columna articulada en la base", fmt(curve.K_total, K, units)],
            ["Fuerza máxima de la curva", fmt(curve.F_max, Kind.FORCE, units)],
            ["Desplazamiento con la rotura del primer perno (F_nt A_b)",
             fmt(curve.u_bolt, Kind.LENGTH, units) if curve.u_bolt is not None
             else "no se alcanza"]]
    out = [("h2", title),
           ("p", "Fuerza a lo ancho de la viga en el ala superior contra su desplazamiento, "
                 "con el extremo del tramo de columna fijo, sin otras cargas y sin "
                 "factores. Da la rigidez con que la junta sujeta la cabeza de la columna; "
                 "la rigidez con la columna articulada en la base se compara con la que "
                 "pide el Apéndice 6 cuando la sujeción la hacen los atiezadores.", "note"),
           ("table", ["Resultado", "Valor"], rows, {1})]
    if not curve.converged:
        out.append(("p", "La curva se detuvo antes del desplazamiento previsto: el último "
                         "punto es el último incremento resuelto.", "ng"))
    if figure:
        out.append(("figs", title, [(title, figure)], False))
    if checks:
        out += [_checks_block(checks, units), _traces_block(checks, units)]
    return out
