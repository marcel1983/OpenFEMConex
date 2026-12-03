# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Run CalculiX (ccx) on an input deck."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, replace
from pathlib import Path

__all__ = ["SOLVERS", "CcxCancelled", "CcxError", "CcxRun", "find_ccx", "find_ccx_pastix",
           "read_run", "run_ccx", "set_solver", "solver"]

SOLVERS = ("spooles", "pastix")
"""Equation solvers the application offers: SPOOLES (the ccx default, one thread) and
PaStiX (multithreaded; needs the ccx built with PaStiX, bundled as ``ccx-pastix``)."""
_solver = "spooles"
_listeners: list = []
PASTIX_FAILED = ("PASTIX library is not linked", "PaStiX could not converge",
                 "Solution contains NaN")
"""What ccx prints when PaStiX cannot solve; the run is then repeated with SPOOLES."""


class CcxError(RuntimeError):
    pass


class CcxCancelled(CcxError):
    pass


@dataclass(frozen=True)
class CcxRun:
    inp: Path
    converged: bool
    step: int
    """Last step with a converged increment."""
    step_time: float
    """Fraction of that step reached (1.0 when it completed)."""
    increments: int
    iterations: int
    seconds: float
    log: Path
    solver: str = "spooles"
    """Equation solver that produced the results ("pastix" or "spooles")."""
    note: str = ""
    """Why the run fell back to SPOOLES, if it did."""

    @property
    def base(self) -> Path:
        return self.inp.with_suffix("")


def find_ccx(executable: str | None = None) -> str:
    """Path of the ccx executable.

    Order: argument, $OPENFEMCONEX_CCX, ccx* on PATH, and last the copy bundled with
    the packaged application (so a system CalculiX is preferred when there is one).
    """
    bundled = Path(getattr(sys, "_MEIPASS", "")) / "ccx" / ("ccx.exe" if os.name == "nt"
                                                            else "ccx")
    candidates = [executable, os.environ.get("OPENFEMCONEX_CCX"), "ccx", "ccx_2.22", "ccx_2.21",
                  "ccx_2.20", "ccx_dynamic", str(bundled) if bundled.is_file() else None]
    for c in candidates:
        if c and (found := shutil.which(c)):
            return found
    raise CcxError("CalculiX (ccx) not found; install it (e.g. 'sudo apt install calculix-ccx') "
                   "or set OPENFEMCONEX_CCX to the executable")


def _read_sta(path: Path) -> tuple[int, float, int, int]:
    step, step_time, incs, iters = 0, 0.0, 0, 0
    if not path.exists():
        return step, step_time, incs, iters
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) == 7 and parts[0].isdigit():
            attempt = parts[2]
            iters += int(parts[3])
            if not attempt.endswith("U"):
                incs += 1
                step, step_time = int(parts[0]), float(parts[5])
    return step, step_time, incs, iters


def _log_says(log: Path, text: str) -> bool:
    try:
        with log.open("rb") as f:
            f.seek(max(0, log.stat().st_size - 20000))
            return text.encode() in f.read()
    except OSError:
        return False


def set_solver(name: str) -> None:
    """Equation solver of the following runs: "spooles" (default) or "pastix"."""
    global _solver
    if name not in SOLVERS:
        raise ValueError(f"unknown solver {name!r}; use one of {SOLVERS}")
    _solver = name


def solver() -> str:
    """Equation solver chosen with :func:`set_solver`."""
    return _solver


def add_note_listener(listener) -> None:
    """Call ``listener(inp, note)`` when a run falls back from PaStiX to SPOOLES (from
    the thread of the run)."""
    _listeners.append(listener)


def remove_note_listener(listener) -> None:
    if listener in _listeners:
        _listeners.remove(listener)


def find_ccx_pastix() -> str | None:
    """Path of the ccx built with PaStiX, or None when there is none.

    Order: $OPENFEMCONEX_CCX_PASTIX, the copy bundled with the packaged application
    (``ccx-pastix/ccx-pastix``) and ``ccx-pastix`` on PATH.
    """
    name = "ccx-pastix.exe" if os.name == "nt" else "ccx-pastix"
    bundled = Path(getattr(sys, "_MEIPASS", "")) / "ccx-pastix" / name
    for c in (os.environ.get("OPENFEMCONEX_CCX_PASTIX"),
              str(bundled) if bundled.is_file() else None, "ccx-pastix"):
        if c and (found := shutil.which(c)):
            return found
    return None


def run_ccx(inp: str | Path, *, steps: int = 1, threads: int | None = None,
            executable: str | None = None, timeout: float | None = None,
            cancel: threading.Event | None = None, solver: str | None = None) -> CcxRun:
    """Run ccx on ``inp``.

    ``solver`` ("spooles" or "pastix"; default the one of :func:`set_solver`) picks the
    equation solver. PaStiX needs the ccx of :func:`find_ccx_pastix`; without it, or
    when an ``executable`` is given, or when PaStiX fails (crash, out of memory, no
    convergence of its own refinement), the run is done with SPOOLES and
    :attr:`CcxRun.note` says why.
    """
    inp = Path(inp).resolve()
    env = dict(os.environ)
    env["OMP_NUM_THREADS"] = str(threads or max(1, (os.cpu_count() or 2) // 2))
    name = solver or _solver
    note = ""
    if name == "pastix" and executable is None:
        pastix = find_ccx_pastix()
        if pastix is None:
            note = "CalculiX con PaStiX no está instalado; se usó SPOOLES"
        else:
            # PaStiX runs its own threads; a threaded BLAS inside them oversubscribes
            pastix_env = dict(env, OPENBLAS_NUM_THREADS="1")
            original = _with_solver(inp, "PASTIX")
            try:
                run, code = _run(inp, pastix, pastix_env, steps, timeout, cancel)
            finally:
                if original is not None:
                    inp.write_text(original)
            if not _pastix_failed(run, code):
                return replace(run, solver="pastix")
            note = "PaStiX falló; se repitió con SPOOLES (detalle en el .pastix.log)"
            run.log.replace(run.log.with_suffix(".pastix.log"))
    if note:
        for listener in list(_listeners):
            listener(inp, note)
    ccx = find_ccx(executable)
    original = _with_solver(inp, os.environ.get("OPENFEMCONEX_SOLVER", ""))
    try:
        run, _ = _run(inp, ccx, env, steps, timeout, cancel)
    finally:
        if original is not None:
            inp.write_text(original)
    return replace(run, note=note)


def _pastix_failed(run: CcxRun, code: int) -> bool:
    """True when the PaStiX run broke down for reasons of PaStiX: its own failures, or
    a crash (killed, out of memory) instead of the usual *ERROR exit of ccx."""
    if run.converged:
        return False
    text = run.log.read_text(errors="replace") if run.log.exists() else ""
    return any(t in text for t in PASTIX_FAILED) or (code != 0 and "*ERROR" not in text)


def _with_solver(inp: Path, solver: str) -> str | None:
    """Ask for ``solver`` (SPOOLES, PASTIX, PARDISO...) in every *STATIC step of ``inp``;
    returns the original text to put back (the reuse of a solution compares it), or None
    when nothing changed."""
    solver = solver.strip().upper()
    if not solver or solver == "DEFAULT":
        return None
    text = inp.read_text()
    lines = text.splitlines(keepends=True)
    changed = False
    for i, line in enumerate(lines):
        head = line.strip().upper()
        if head.startswith("*STATIC") and "SOLVER=" not in head.replace(" ", ""):
            lines[i] = line.rstrip("\r\n") + f", SOLVER={solver}\n"
            changed = True
    if not changed:
        return None
    inp.write_text("".join(lines))
    return text


def _run(inp: Path, ccx: str, env: dict, steps: int, timeout: float | None,
         cancel: threading.Event | None) -> tuple[CcxRun, int]:
    log = inp.with_suffix(".log")
    for ext in (".sta", ".dat", ".frd", ".cvg"):
        inp.with_suffix(ext).unlink(missing_ok=True)
    t0 = time.monotonic()
    with log.open("w") as out:
        proc = subprocess.Popen([ccx, "-i", inp.stem], cwd=inp.parent, env=env, stdout=out,
                                stderr=subprocess.STDOUT)
        polls = 0
        while proc.poll() is None:
            if cancel is not None and cancel.is_set():
                proc.kill()
                proc.wait()
                raise CcxCancelled("analysis cancelled")
            polls += 1
            if polls % 10 == 0 and _log_says(log, "nonpositive jacobian"):
                proc.kill()
                proc.wait()
                raise CcxError(f"CalculiX found distorted elements (nonpositive jacobian); "
                               f"use a smaller mesh size (see {log})")
            if timeout is not None and time.monotonic() - t0 > timeout:
                proc.kill()
                proc.wait()
                raise CcxError(f"ccx exceeded {timeout} s; see {log}")
            time.sleep(0.1)
    seconds = time.monotonic() - t0
    text = log.read_text(errors="replace")
    if "nonpositive jacobian" in text:
        raise CcxError(f"CalculiX found distorted elements (nonpositive jacobian); use a "
                       f"smaller mesh size (see {log})")
    if "*ERROR" in text and not inp.with_suffix(".sta").exists():
        first = next(line for line in text.splitlines() if "*ERROR" in line)
        raise CcxError(f"ccx rejected the input: {first.strip()} (see {log})")
    return read_run(inp, steps, seconds), proc.returncode


def read_run(inp: str | Path, steps: int = 1, seconds: float = 0.0) -> CcxRun:
    """Status of a finished ccx run from its .sta and .log files."""
    inp = Path(inp).resolve()
    log = inp.with_suffix(".log")
    text = log.read_text(errors="replace") if log.exists() else ""
    step, step_time, incs, iters = _read_sta(inp.with_suffix(".sta"))
    converged = step == steps and abs(step_time - 1.0) < 1e-9 and "Job finished" in text
    return CcxRun(inp=inp, converged=converged, step=step, step_time=step_time,
                  increments=incs, iterations=iters, seconds=seconds, log=log)
