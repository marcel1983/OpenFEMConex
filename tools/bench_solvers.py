# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Time CalculiX on the example models with several ccx builds and solvers.

    python tools/bench_solvers.py --ccx spooles=/usr/bin/ccx --ccx pastix=build/ccx:PASTIX \\
        --threads 1 2 4 --out bench

Each ``--ccx`` is ``label=path`` or ``label=path:SOLVER`` (the SOLVER parameter of
*STATIC, through $OPENFEMCONEX_SOLVER). Prints a table, writes ``bench.json`` and, on
GitHub Actions, one notice per run.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from openconex.units import UnitSystem

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def _connection(example: str, index: int) -> dict:
    data = json.loads((EXAMPLES / example).read_text(encoding="utf-8"))
    return data["openfemconex"]["connections"][index]


def base_plate(out: Path, ccx: str, threads: int, fast: bool):
    from openfemconex.extras import load_extended
    from openfemconex.mesh import build_mesh
    from openfemconex.model import MeshSettings
    from openfemconex.openconex_bridge import model_of, project_loads
    from openfemconex.solve import solve

    project, extras = load_extended(EXAMPLES / "dg1_2ed_ej_4_7.ocnx")
    model = model_of(project, extras=extras)
    combo, loads = next((c, ld) for c, ld in project_loads(project, extras, model)
                        if c.name == "LRFD-2")
    mesh = build_mesh(model, MeshSettings(fast=fast))
    res = solve(model, loads, out, mesh=mesh, threads=threads, ccx=ccx, reuse=False)
    return res.converged, res.solver


def end_plate(out: Path, ccx: str, threads: int, fast: bool):
    from openfemconex import end_plate_fem as epf
    from openfemconex import end_plate_project as epp

    data = _connection("placa_extremo.ocnx", 0)
    mc = epp.build(data, UnitSystem())
    combo = epp.combinations(data, UnitSystem())[0]
    sides = epf.solve_combination(mc, combo, out, ccx=ccx, threads=threads, fast=fast,
                                  reuse=False)
    return all(s.results.converged for s in sides), sides[0].results.solver


def shear_tab(out: Path, ccx: str, threads: int, fast: bool):
    from openfemconex import shear_tab_fem as sf
    from openfemconex import shear_tab_project as stp

    data = _connection("corte_simple.ocnx", 0)
    st = stp.build(data, UnitSystem())
    combo = stp.combinations(data, UnitSystem())[0]
    sides = sf.solve_combination(st, combo, out, ccx=ccx, threads=threads, fast=fast,
                                 reuse=False)
    res = sides[0].results
    info = dict(getattr(res, "solver", None) or {})
    info.setdefault("seconds", getattr(res, "seconds", 0.0))
    return getattr(res, "converged", True), info


CASES = {"placa_base_4_7": base_plate, "placa_extremo": end_plate, "corte_simple": shear_tab}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ccx", action="append", required=True, help="label=path[:SOLVER]")
    p.add_argument("--threads", type=int, nargs="+", default=[2])
    p.add_argument("--case", action="append", choices=sorted(CASES))
    p.add_argument("--fast", action="store_true", help="fast mesh")
    p.add_argument("--out", type=Path, default=Path("bench"))
    args = p.parse_args(argv)
    rows = []
    for spec in args.ccx:
        label, _, rest = spec.partition("=")
        path, _, solver = rest.partition(":")
        for case in args.case or list(CASES):
            for threads in args.threads:
                out = args.out / f"{case}_{label}_{threads}"
                os.environ["OPENFEMCONEX_SOLVER"] = solver
                t0 = time.monotonic()
                try:
                    converged, info = CASES[case](out, path, threads, args.fast)
                    error = ""
                except Exception as exc:  # noqa: BLE001 - reported in the table
                    converged, info, error = False, {}, f"{type(exc).__name__}: {exc}"
                seconds = time.monotonic() - t0
                row = dict(case=case, ccx=label, solver=solver or "default", threads=threads,
                           seconds=round(seconds, 1),
                           ccx_seconds=round(float(info.get("seconds", 0.0)), 1),
                           increments=info.get("increments"),
                           iterations=info.get("iterations"), converged=converged,
                           error=error[:300])
                rows.append(row)
                print(json.dumps(row), flush=True)
                if os.environ.get("GITHUB_ACTIONS"):
                    print(f"::notice title={case} {label} {threads}t::"
                          f"{row['ccx_seconds']} s ccx ({row['seconds']} s total), "
                          f"converged={converged} {error[:150]}")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "bench.json").write_text(json.dumps(rows, indent=1))
    print(f"\n{'case':16} {'ccx':10} {'thr':>3} {'ccx s':>8} {'total s':>8}  ok")
    for r in rows:
        print(f"{r['case']:16} {r['ccx']:10} {r['threads']:>3} {r['ccx_seconds']:>8} "
              f"{r['seconds']:>8}  {r['converged']} {r['error'][:60]}")
    return 0 if all(r["converged"] for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
