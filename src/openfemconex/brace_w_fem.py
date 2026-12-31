# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a W-shape brace at the base plate: the gusset, the end of the brace and
the parts that join them.

The model of the base plate (:mod:`.mesh`) takes the force of the brace on the gusset, over the
region of its bolts, and does not see the brace. This one is apart: one run per brace and force,
with the bolts, fillets, contacts, bow and checks of the braces at a beam-column joint
(:mod:`.ar_fem`, :mod:`.ar_w_mesh`).

* The welded edges of the gusset, from the corner clip on, are fixed: the base plate and the
  column are much stiffer than the gusset out of its plane. Their welds and the plate are checked
  in the model of the base plate.
* The brace is loaded at the end of its segment, along its axis; it moves freely sideways but
  does not turn out of plane nor twist.
* The gusset has the initial bow of the other models, 1/200 of its unsupported length.

A run depends only on the brace, its force and its steel, so the combinations with the same force
share it. In the capacity-design combinations of AISC 341-22 the brace has its expected strength.

Axes: x away from the column, z up from the top of the base plate, y out of the gusset; the origin
of x is the axis of the column. Units: N, mm.
"""

from __future__ import annotations

import json
import math
import threading
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from openconex.connections.bracing.brace import (
    Brace,
    frame_of,
    gusset_polygon,
    joint_of,
    steel_grade,
    whitmore,
)
from openconex.core.loads import Method
from openconex.core.materials import ELECTRODES, SteelGrade

from openfemconex.ar_curves import (
    COMPRESSION,
    DISPLACEMENT,
    INCREMENT,
    TENSION,
    ARCurve,
    _bolt_ratio,
    weld_ratio,
)
from openfemconex.ar_fem import (
    STRAIN_LIMIT,
    ARFemResult,
    fem_checks,
    read_joint,
    solve_deck,
    write_joint,
    write_vtu,
)
from openfemconex.ar_mesh import (
    FAST_SIZE,
    IMPERFECTION_MIN,
    IMPERFECTION_RATIO,
    ON_BRACE,
    SIZE,
    JointModel,
    _bow,
    _build_brace,
    _Builder,
    _clipped,
    _numbered,
    _Placed,
    holed,
    pierced,
)
from openfemconex.checks import CURRENT, Edition
from openfemconex.model import E_STEEL, Steel
from openfemconex.splice_fem import _set
from openfemconex.verdict import unconverged

__all__ = ["ROLE", "BraceRun", "WModel", "build_model", "curve_blocks", "curve_title",
           "draw_results", "failed_run", "imperfection", "render_curves", "render_figures",
           "run_blocks", "solve_brace", "solve_curve", "write_inp"]

ROLE = "brace"
"""Role of the brace in the names of parts, bolts and fillets."""


@dataclass
class _Steels:
    """What the mesh of the brace needs of a connection."""

    library: Mapping[str, SteelGrade] | None


@dataclass(kw_only=True)
class WModel(JointModel):
    fixed: np.ndarray
    """Nodes of the welded edges of the gusset."""


def imperfection(brace: Brace, ec: float) -> float:
    """Initial out-of-plane bow of the gusset at the end of the brace [mm]."""
    return max(whitmore(brace, ec)[3] * IMPERFECTION_RATIO, IMPERFECTION_MIN)


def build_model(brace: Brace, ec: float, welded: bool,
                library: Mapping[str, SteelGrade] | None = None, size: float | None = None,
                fast: bool = False) -> WModel:
    """``ec``: from the axis of the column to the gusset; ``welded``: to the column too."""
    if brace.w_end is None:
        raise ValueError("this model is that of a W-shape brace")
    return holed(size or (FAST_SIZE if fast else SIZE),
                 lambda b: _assemble(b, brace, ec, welded, library))


def _assemble(b: _Builder, brace: Brace, ec: float, welded: bool,
              library: Mapping[str, SteelGrade] | None) -> WModel:
    conn, g = _Steels(library), brace.gusset
    p = _Placed(ROLE, brace, frame_of(brace, ec), ec, 1.0, 0.0)
    # the corner clip is that of the welds; the gusset welded only to the plate has it too
    poly = _clipped(gusset_polygon(brace, ec), g.clip)
    uw, quads = pierced(poly, b.size, b.openings(p.gusset, p.local))
    first, n = len(b.nodes), len(uw)
    for y in (-g.thickness / 2, 0.0, g.thickness / 2):
        b.nodes += [p.at(u, w, y) for u, w in uw]
    ids = first + 1 + quads
    cells = np.vstack([np.hstack([ids + k * n, ids + (k + 1) * n]) for k in (0, 1)])
    mat = steel_grade(g.grade, library)
    b.add(p.gusset, cells, Steel(mat.Fy, mat.Fu), "gusset", role=ROLE)

    def edge(x, y, z) -> bool:
        u, w = p.local(x, z)
        return abs(w) < 1e-3 or welded and abs(u) < 1e-3

    fixed = b.select(p.gusset, edge)
    end, point, length = _build_brace(b, conn, p, poly, None, ELECTRODES[brace.electrode].FEXX)
    bow = imperfection(brace, ec)
    xyz = np.asarray(b.nodes, dtype=float)
    moved = xyz.copy()
    plate = b.bodies[p.gusset].ids
    moved[plate - 1, 1] += bow * _bow(p, 0.0 if welded else -math.inf, 0.0,
                                      joint_of(brace).half_width + g.side, xyz[plate - 1])
    on_brace = np.unique(np.concatenate([q.cells.ravel() for q in b.parts
                                         if q.kind in ON_BRACE]))
    moved[on_brace - 1, 1] += bow
    nodes, equations, contacts = _numbered(b, moved)
    return WModel(
        nodes=nodes, mesh_nodes=len(xyz), parts=b.parts, equations=equations, bolts=b.bolts,
        welds=b.welds, contacts=contacts, brace_ends={ROLE: end},
        brace_points={ROLE: (point[0], point[1] + bow, point[2])},
        brace_axes={ROLE: (p.frame.e[0], p.frame.e[1])}, brace_lengths={ROLE: length},
        size=b.size, bow={ROLE: bow}, fixed=fixed)


# ------------------------------------------------------------------------- the deck
@dataclass
class _Numbering:
    braces: dict[str, tuple[int, int, int]]
    """Reference, rotation and control (displacement along the brace)."""
    blocks: int


def numbering(m: WModel) -> _Numbering:
    n = len(m.nodes)
    return _Numbering({ROLE: (n + 1, n + 2, n + 3)}, n + 4)


def write_inp(path: str | Path, m: WModel, P: float, *, method: Method = Method.LRFD,
              push: float | None = None, increments: int = 300, initial: float = 0.1,
              max_increment: float = 0.2, min_increment: float = 1e-5) -> Path:
    """The deck of the force ``P`` (tension positive) or of the displacement ``push`` of the
    end of the brace (bolts with their nominal strength, every increment printed)."""
    path, num = Path(path), numbering(m)
    _, turn, control = num.braces[ROLE]
    with path.open("w") as f:
        write_joint(f, m, num, {}, [], "W-shape brace at the base plate",
                    None if push is not None else method)
        _set(f, "WELDED", m.fixed)
        f.write("*BOUNDARY\nWELDED, 1, 3\n")
        f.write(f"{turn}, 1, 1\n{turn}, 3, 3\n{control}, 2, 3\n")
        _set(f, "JOINTS", sorted({v for w in m.welds for q in w.pairs for v in q}
                                 | {v for b in m.bolts for v in (b.a, b.b)}))
        _set(f, "CONTACTS", sorted({v for c in m.contacts for v in c[:2]}))
        _set(f, "ENDS", num.braces[ROLE])
        f.write(f"*STEP, NLGEOM, INC={increments}\n*STATIC\n{initial}, 1.0, {min_increment:g}, "
                f"{max_increment}\n*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
                "8, 10, 9, 30, 15, 4, 0, 10\n")
        every = ""
        if push is None:
            f.write(f"*CLOAD\n{control}, 1, {P:.6e}\n")
        else:
            f.write(f"*BOUNDARY\n{control}, 1, 1, {push:.6e}\n")
            every = ", FREQUENCY=1"
        f.write(f"*NODE PRINT, NSET=JOINTS{every}\nU\n*NODE PRINT, NSET=ENDS{every}\nU, RF\n"
                "*NODE PRINT, NSET=CONTACTS\nU\n*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


# ------------------------------------------------------------------------- solve
_LOCKS: dict[Path, threading.Lock] = {}
_GUARD = threading.Lock()


def _lock(path: Path) -> threading.Lock:
    """One solution at a time of each deck: the combinations that share it may run at once."""
    with _GUARD:
        return _LOCKS.setdefault(path.resolve(), threading.Lock())


def expected_brace(brace: Brace, library: Mapping[str, SteelGrade] | None
                   ) -> tuple[Brace, dict[str, SteelGrade]]:
    """The brace with its expected strength, R_y F_y and R_t F_u (AISC 341-22 A3.2)."""
    from openconex.connections.bracing.seismic import expected_steel

    name = f"{brace.grade} (R_y F_y)"  # the gusset may have the same grade
    return replace(brace, grade=name), {**(library or {}), name: expected_steel(brace, library)}


@dataclass
class BraceRun:
    """One solution of a brace, for the checks of any combination with its force."""

    face: str
    force: float
    results: ARFemResult | None
    model: WModel | None
    vtu: Path | None = None
    checks: list = field(default_factory=list)
    error: str = ""
    """Why there are no results."""


def failed_run(face: str, P: float, error: str, combo: str, method: Method) -> BraceRun:
    """A brace that CalculiX could not solve: it does not pass."""
    check = unconverged(f"brace.{face}.fem_converged", 0.0, combo, method)
    return BraceRun(face, P, None, None, None, [check], error)


def _checks(face: str, brace: Brace, res: ARFemResult, m: WModel, ed: Edition, combo: str,
            method: Method, strain_limit: float) -> list:
    """The checks of :func:`.ar_fem.fem_checks` with the ids of the braces at the base."""
    out = []
    for r in fem_checks(brace, res, m, ed, combo, method, strain_limit):
        key = r.id.split(".")[-1]
        out.append(r.model_copy(update={"id": f"brace.{face}.{key}"}))
    return out


def solve_brace(brace: Brace, ec: float, welded: bool, P: float, workdir: str | Path, *,
                combo: str = "", method: Method = Method.LRFD, expected: bool = False,
                library: Mapping[str, SteelGrade] | None = None, ed: Edition = CURRENT,
                fast: bool = False, size: float | None = None, ccx: str | None = None,
                threads: int | None = None, reuse: bool = True, cancel=None, progress=None,
                strain_limit: float = STRAIN_LIMIT, solved: set[Path] | None = None) -> BraceRun:
    """Solve the brace for the axial force ``P`` [N] and check its parts and its gusset.
    ``expected``: a capacity-design combination of AISC 341-22. ``solved``: the decks already
    solved in this analysis, which are read again even without ``reuse``."""
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(f"{tr('Arriostre')} {brace.face}: {tr(text)}")

    face, workdir = brace.face, Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    if expected:
        brace, library = expected_brace(brace, library)
    stem = file_stem(f"arriostre {'mas' if face[0] == '+' else 'menos'} {face[1]} "
                     f"{method.value}{' esperada' if expected else ''} {P / 1e3:.1f}")
    inp = workdir / f"{stem}.inp"
    with _lock(inp):
        stage("Generando la malla")
        m = build_model(brace, ec, welded, library, size, fast)
        run = solve_deck(inp, lambda path: write_inp(path, m, P, method=method), ccx=ccx,
                         threads=threads, reuse=reuse or inp in (solved or ()), cancel=cancel,
                         stage=stage)
        if run.step == 0:
            raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
        if solved is not None:
            solved.add(inp)
        stage("Leyendo los resultados")
        res = read_joint(run.base, m, numbering(m), run, method, lambda u: {})
        inp.with_suffix(".json").write_text(json.dumps(res.to_dict(), indent=1))
        vtu = write_vtu(workdir / f"{stem}.vtu", m, inp.with_suffix(".frd"))
    return BraceRun(face, P, res, m, vtu,
                    _checks(face, brace, res, m, ed, combo, method, strain_limit))


# ------------------------------------------------------------------------- the curves
def curve_title(key: str) -> str:
    """Spanish name of the curve ``<face>.<tension, compression>``."""
    face, way = key.split(".")
    return f"Curva del arriostre {face}" + (" en tracción" if way == TENSION
                                            else " en compresión")


def solve_curve(brace: Brace, ec: float, welded: bool, way: str, workdir: str | Path, *,
                library: Mapping[str, SteelGrade] | None = None, fast: bool = False,
                size: float | None = None, ccx: str | None = None, threads: int | None = None,
                reuse: bool = True, cancel=None, progress=None) -> ARCurve:
    """Force-displacement of the joint of the brace pulled (``tension``) or pushed
    (``compression``), without resistance factors and with nominal steels. The elastic stretch
    of the brace segment is taken out."""
    from openfemconex.i18n import tr
    from openfemconex.results import read_dat_history

    def stage(text: str) -> None:
        if progress is not None:
            progress(f"{tr('Arriostre')} {brace.face}: {tr(text)}")

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    sign = -1.0 if way == COMPRESSION else 1.0
    stage("Generando la malla")
    m = build_model(brace, ec, welded, library, size, fast)
    inp = workdir / f"curva_{'mas' if brace.face[0] == '+' else 'menos'}_{brace.face[1]}_{way}.inp"
    with _lock(inp):
        run = solve_deck(
            inp, lambda path: write_inp(path, m, 0.0, push=sign * DISPLACEMENT, initial=0.02,
                                        max_increment=INCREMENT, min_increment=1e-4),
            ccx=ccx, threads=threads, reuse=reuse, cancel=cancel, stage=stage)
        if run.step == 0:
            raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
        stage("Leyendo los resultados")
        dat = inp.with_suffix(".dat")
        area, (ref, _, control) = brace.section.area, numbering(m).braces[ROLE]
        data: dict = {"points": [(0.0, 0.0)], "bolt": [0.0], "weld": [0.0], "sideways": [0.0],
                      "reference": steel_grade(brace.grade, library).Fy * area}
        for (_, u), (_, ue), (_, rf) in zip(read_dat_history(dat, "displacements/JOINTS"),
                                            read_dat_history(dat, "displacements/ENDS"),
                                            read_dat_history(dat, "forces/ENDS"), strict=False):
            F = float(rf[control][0])
            x = float(ue[control][0]) - F * m.brace_lengths[ROLE] / (E_STEEL * area)
            data["points"].append((sign * x, sign * F))
            data["bolt"].append(_bolt_ratio(u, m))
            data["weld"].append(weld_ratio(u, m))
            data["sideways"].append(float(ue[ref][1]))
        inp.with_suffix(".json").write_text(json.dumps(data, indent=1))
        vtu = write_vtu(inp.with_suffix(".vtu"), m, inp.with_suffix(".frd"))
    return ARCurve(f"{brace.face}.{way}", converged=run.converged, vtu=vtu, **data)


# ------------------------------------------------------------------------- the report
def run_blocks(runs: list[BraceRun], units, figures: Mapping[str, list] | None = None) -> list:
    """Report blocks of the models of one combination; their checks go with those of the
    base plate."""
    from openconex.report.builder import fmt
    from openconex.units import Kind

    from openfemconex.i18n import tr

    figures = figures or {}
    out: list = [("h3", tr("Modelo CalculiX del extremo de los arriostres W")),
                 ("p", tr("Cartela, pernos, piezas y extremo del arriostre con la fuerza de la "
                          "combinación, en un modelo aparte del de la placa base. Los bordes "
                          "soldados de la cartela están fijos."), "note")]
    for run in runs:
        name = f"{tr('Arriostre')} {run.face}"
        r = run.results
        if r is None:
            out.append(("p", f"{name}: " + tr("no se pudo resolver. {error}", error=run.error),
                        "ng"))
            continue
        if not r.converged:
            out.append(("p", f"{name}: " + tr(
                "El análisis no convergió: llegó al {pct} % de la carga. Los resultados son los "
                "del último incremento resuelto.", pct=f"{100 * r.fraction:.0f}"), "ng"))
        rows = [
            [tr("Fuerza axial (tracción +)"), fmt(run.force, Kind.FORCE, units)],
            [tr("Desplazamiento en su eje"), fmt(r.axial[ROLE], Kind.LENGTH, units)],
            [tr("Desplazamiento fuera del plano"),
             fmt(abs(r.sideways[ROLE]), Kind.LENGTH, units)],
            [tr("Deformación plástica máxima"),
             f"{100 * max(r.peeq.values(), default=0.0):.2f} %"],
            [tr("Presión de contacto máxima"), fmt(r.pressure, Kind.STRESS, units)],
            [tr("Incrementos y tiempo de CalculiX"), f"{r.increments}, {r.seconds:.0f} s"]]
        out.append(("table", [name, "FEM"], rows, {1}))
        shots = figures.get(run.vtu.name if run.vtu is not None else "", [])
        if shots:
            out.append(("figs", name, [(c, f) for c, f in shots if f], False))
    return out


def curve_blocks(curves: list[ARCurve], units, figures: Mapping[str, str] | None = None) -> list:
    """Report blocks of the force-displacement curves; ``figures`` by face."""
    from openconex.report.builder import fmt
    from openconex.units import Kind

    from openfemconex.ar_curves import _stiffness
    from openfemconex.i18n import tr

    rows = []
    for c in curves:
        side = c.sideways[-1] if c.sideways else 0.0
        rows.append([tr(curve_title(c.key)), fmt(c.y_u, Kind.FORCE, units), tr(c.limit),
                     fmt(c.x_u, Kind.LENGTH, units), f"{c.y_u / c.reference:.2f}",
                     _stiffness(c, units), fmt(abs(side), Kind.LENGTH, units)])
    out: list = [
        ("h2", tr("Curvas fuerza-desplazamiento de los arriostres")),
        ("p", tr("Cada arriostre W, solo, tirado y empujado hasta pasar la resistencia de su "
                 "unión a la cartela, sin factores: describe el comportamiento, no la "
                 "resistencia de diseño, y no entra al veredicto. El desplazamiento descuenta "
                 "el alargamiento elástico del tramo de arriostre. K_i (la secante a un tercio "
                 "de P_u) da el resorte axial de la unión para el modelo de la estructura."),
         "note"),
        ("table", [tr("Curva"), "P_u", tr("Límite"), tr("Desplazamiento en P_u"),
                   "P_u / F_y A_g", tr("Rigidez K_i"), tr("Desplazamiento lateral final")],
         rows, set())]
    shots = [(f"{tr('Arriostre')} {face}", png) for face, png in (figures or {}).items()]
    if shots:
        out.append(("figs", tr("Curvas fuerza-desplazamiento de los arriostres"), shots, False))
    if any(not c.converged for c in curves):
        out.append(("p", tr("Una curva que se detuvo antes del final previsto termina en el "
                            "último incremento resuelto."), ""))
    return out


# ------------------------------------------------------------------------- the pictures
def draw_results(plotter, vtu: str | Path, field: str = "von Mises", scale: float = 20.0,
                 reset: bool = True, edges: bool = False) -> None:
    """One field of a solved brace on its deformed shape (:func:`.cb_scene.draw_results`)."""
    from openfemconex import ar_scene, cb_scene

    cb_scene.draw_results(plotter, vtu, field, scale, reset, edges, whole=True,
                          colors=ar_scene.PART_COLORS, view=ar_scene.isometric)


def render_figures(folder: str | Path, runs: list[BraceRun], prefix: str,
                   errors: list[str] | None = None) -> dict[str, list[tuple[str, str]]]:
    """Report figures by .vtu file name; the paths start with ``prefix``, the name of
    ``folder`` seen from the report."""
    from openfemconex import cb_scene
    from openfemconex.i18n import tr

    once = {r.vtu.name: r for r in runs if r.vtu is not None and r.results is not None}
    figures = cb_scene.render_figures(
        folder, list(once.values()), draw=draw_results, contact=True, errors=errors,
        plastic=lambda r: tr("Deformación plástica equivalente: máx. {p} %",
                             p=f"{100 * max(r.peeq.values(), default=0.0):.2f}"))
    figures.pop("", None)
    return {name: [(caption, f"{prefix}/{png}") for caption, png in shots]
            for name, shots in figures.items()}


def render_curves(folder: str | Path, curves: list[ARCurve], units, prefix: str
                  ) -> dict[str, str]:
    """PNG of the curves by face, as :func:`render_figures`."""
    from openfemconex.ar_curves import curve_figures

    out, folder = {}, Path(folder)
    for face, png in curve_figures(curves, folder, units).items():
        name = png.replace("+", "mas_").replace("-", "menos_")
        (folder / png).replace(folder / name)
        out[face] = f"{prefix}/{name}"
    return out
