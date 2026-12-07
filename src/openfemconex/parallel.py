# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Several CalculiX runs at the same time.

The SPOOLES solver bundled with ccx gains little from more threads (DG1 example 4.7,
94 545 equations: 192 s with 1 thread, 162 s with 2, 164 s with 4), while two load
combinations solved side by side with 2 threads each both finish in 162 s instead of
311 s one after the other. So the combinations (and the moment-rotation curve) of a
connection run as separate ccx processes, a few at a time.
"""

from __future__ import annotations

import os
import sys
import threading
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

__all__ = ["RUN_MEMORY_GB", "Plan", "available_memory_gb", "plan", "run_all"]

RUN_MEMORY_GB = 1.0
"""Memory set aside for each ccx run (about twice the 0.5 GB of example 4.7 with the
normal mesh)."""

THREADS_PER_RUN = 2
"""Threads that pay off in one ccx run with SPOOLES; the rest go to other runs."""


def _guard_shape_catalog() -> None:
    """Let one thread at a time query the AISC shape catalog of OpenConex.

    The catalog is one SQLite connection shared by every thread; combinations that
    build their models at the same time read rows that were not theirs ("shape not
    found: W14X90", "W14X90 has no property 'd'"), and the run of that combination
    failed. Each query (and its row) now completes under a lock.
    """
    from openconex.core.shapes import ShapeDatabase

    if getattr(ShapeDatabase, "_openfemconex_lock", None) is not None:
        return
    lock = threading.RLock()

    def locked(method):
        def wrapper(self, *args, **kwargs):
            with lock:
                return method(self, *args, **kwargs)
        wrapper.__name__, wrapper.__doc__ = method.__name__, method.__doc__
        return wrapper

    for name in ("get", "_row", "labels", "types", "__contains__", "__len__"):
        if hasattr(ShapeDatabase, name):
            setattr(ShapeDatabase, name, locked(getattr(ShapeDatabase, name)))
    ShapeDatabase._openfemconex_lock = lock


_guard_shape_catalog()


@dataclass(frozen=True)
class Plan:
    runs: int
    """ccx processes at the same time."""
    threads: int
    """Threads of each one."""


def available_memory_gb() -> float | None:
    """Free physical memory, or None when the system does not tell."""
    try:
        if sys.platform == "win32":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong),
                            ("total", ctypes.c_ulonglong), ("avail", ctypes.c_ulonglong),
                            ("total_page", ctypes.c_ulonglong),
                            ("avail_page", ctypes.c_ulonglong),
                            ("total_virtual", ctypes.c_ulonglong),
                            ("avail_virtual", ctypes.c_ulonglong),
                            ("avail_extended", ctypes.c_ulonglong)]

            status = Status()
            status.length = ctypes.sizeof(Status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return status.avail / 2**30
            return None
        if sys.platform.startswith("linux"):
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemAvailable:"):
                        return int(line.split()[1]) / 2**20
        pages = os.sysconf("SC_AVPHYS_PAGES")
        return pages * os.sysconf("SC_PAGE_SIZE") / 2**30
    except (OSError, ValueError, AttributeError):
        return None


def plan(jobs: int, threads: int | None = None, parallel: int = 0, *,
         cpus: int | None = None, memory_gb: float | None = -1.0) -> Plan:
    """How many ccx runs at once and with how many threads each.

    ``threads`` is the most threads of one run (the "CalculiX threads" setting);
    ``parallel`` the runs at once, 0 for automatic: no more than the jobs and than
    the free memory allows. Every run gets at least two threads, so there are never
    more runs than half the logical processors, even when more are asked for.
    """
    cpus = cpus or os.cpu_count() or 2
    jobs = max(1, jobs)
    most = max(1, cpus // THREADS_PER_RUN)
    if parallel > 0:
        runs = min(parallel, jobs, most)
    else:
        runs = min(jobs, most)
        if memory_gb == -1.0:
            memory_gb = available_memory_gb()
        if memory_gb is not None:
            runs = min(runs, max(1, int(memory_gb // RUN_MEMORY_GB)))
    per_run = cpus // runs
    if threads:
        per_run = min(per_run, threads)
    return Plan(runs, max(per_run, min(THREADS_PER_RUN, cpus)))


def run_all(tasks: Iterable[Callable[[], None]], runs: int,
            cancel: threading.Event | None = None) -> None:
    """Call each task, ``runs`` at a time; tasks not started yet are skipped once
    ``cancel`` is set. Each task reports its own result and errors; an exception that
    escapes one is raised here after the others end."""
    tasks = list(tasks)

    def guarded(task: Callable[[], None]) -> None:
        if cancel is not None and cancel.is_set():
            return
        task()

    if runs <= 1 or len(tasks) <= 1:
        for task in tasks:
            guarded(task)
        return
    with ThreadPoolExecutor(max_workers=runs, thread_name_prefix="ccx") as pool:
        futures = [pool.submit(guarded, t) for t in tasks]
    for f in futures:
        f.result()
