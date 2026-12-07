# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Add up where CalculiX with PaStiX spends its time, from the ccx logs.

    python tools/pastix_times.py bench bench-double

Each argument is an output folder of ``tools/bench_solvers.py``. For every run the
script adds up the times that ccx prints after each PaStiX call (CSC conversion,
init = ordering and symbolic analysis, factorization, solve with refinement) and
counts how often the ordering was reused, how often mixed precision failed and
ccx fell back to double precision. Runs without PaStiX lines (SPOOLES) only show
their total. On GitHub Actions each run is also printed as a notice.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

TIMES = {"CSC Conversion Time": "csc", "Init Time": "init",
         "Factorize Time": "factor", "Solve Time": "solve", "Clean up Time": "cleanup"}
COUNTS = {"Reusing csc": "reused", "Not reusing csc": "not_reused",
          "falling back to double precision": "to_double",
          "turning diagonal scaling off": "no_scaling",
          "could not converge": "failed"}
TIME_LINE = re.compile(r"^\s*(" + "|".join(TIMES) + r"):\s*([0-9.eE+-]+)")


def parse(log: Path) -> dict:
    row = {k: 0.0 for k in TIMES.values()} | {k: 0 for k in COUNTS.values()}
    row["calls"] = 0
    for line in log.read_text(errors="replace").splitlines():
        m = TIME_LINE.match(line)
        if m:
            row[TIMES[m.group(1)]] += float(m.group(2))
            if m.group(1) == "Init Time":
                row["calls"] += 1
            continue
        for text, key in COUNTS.items():
            if text in line:
                row[key] += 1
    return row


def main(argv: list[str]) -> int:
    rows = []
    for folder in map(Path, argv):
        bench = folder / "bench.json"
        totals = {}
        if bench.exists():
            for r in json.loads(bench.read_text()):
                totals[f"{r['case']}_{r['ccx']}_{r['threads']}"] = r["ccx_seconds"]
        for run in sorted(p for p in folder.glob("*") if p.is_dir()):
            for log in sorted(run.rglob("*.log")):
                row = parse(log)
                row["run"] = f"{run.name}/{log.stem}"
                row["ccx_seconds"] = totals.get(run.name)
                rows.append(row)
    head = (f"{'run':44} {'ccx s':>7} {'calls':>5} {'init':>7} {'factor':>7} "
            f"{'solve':>7} {'csc':>6}  reused/not  ->double")
    print(head)
    for r in rows:
        if not r["calls"]:
            print(f"{r['run']:44} {r['ccx_seconds'] or '':>7}  (no PaStiX lines)")
            continue
        line = (f"{r['run']:44} {r['ccx_seconds'] or '':>7} {r['calls']:>5} "
                f"{r['init']:7.1f} {r['factor']:7.1f} {r['solve']:7.1f} {r['csc']:6.1f}  "
                f"{r['reused']:>4}/{r['not_reused']:<4}  {r['to_double']:>6}")
        print(line)
        if os.environ.get("GITHUB_ACTIONS"):
            print(f"::notice title=PaStiX {r['run']}::ccx {r['ccx_seconds']} s, "
                  f"{r['calls']} calls: init {r['init']:.1f} s, factor {r['factor']:.1f} s, "
                  f"solve {r['solve']:.1f} s, csc {r['csc']:.1f} s; ordering reused "
                  f"{r['reused']} not {r['not_reused']}; fell back to double "
                  f"{r['to_double']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
