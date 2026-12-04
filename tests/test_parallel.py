# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Several CalculiX runs at the same time."""

import threading
import time

import pytest

from openfemconex.parallel import Plan, available_memory_gb, plan, run_all


def test_plan_automatic_uses_two_threads_per_run():
    assert plan(4, 4, 0, cpus=8, memory_gb=None) == Plan(4, 2)
    assert plan(2, 4, 0, cpus=8, memory_gb=None) == Plan(2, 4)
    assert plan(1, 2, 0, cpus=8, memory_gb=None) == Plan(1, 2)  # the threads setting caps
    assert plan(4, 1, 0, cpus=8, memory_gb=None) == Plan(4, 2)  # but never below two
    assert plan(6, 2, 0, cpus=4, memory_gb=None) == Plan(2, 2)
    assert plan(3, None, 0, cpus=1, memory_gb=None) == Plan(1, 1)


def test_plan_memory_and_user_choice():
    assert plan(8, 4, 0, cpus=16, memory_gb=2.5) == Plan(2, 4)
    assert plan(8, 4, 0, cpus=16, memory_gb=0.2) == Plan(1, 4)
    assert plan(8, 8, 1, cpus=16) == Plan(1, 8)  # one after the other, as before
    assert plan(2, 8, 5, cpus=16) == Plan(2, 8)  # no more runs than jobs
    assert plan(8, 8, 8, cpus=8) == Plan(4, 2)  # at least two threads per run
    assert plan(0, 2, 0, cpus=4, memory_gb=None) == Plan(1, 2)


def test_available_memory():
    gb = available_memory_gb()
    assert gb is None or gb > 0


def test_run_all_runs_at_the_same_time():
    lock, now, peak, done = threading.Lock(), [0], [0], []

    def task(i):
        with lock:
            now[0] += 1
            peak[0] = max(peak[0], now[0])
        time.sleep(0.05)
        with lock:
            now[0] -= 1
            done.append(i)

    run_all([lambda i=i: task(i) for i in range(6)], 3)
    assert sorted(done) == list(range(6)) and peak[0] == 3
    done.clear()
    peak[0] = 0
    run_all([lambda i=i: task(i) for i in range(3)], 1)
    assert done == [0, 1, 2] and peak[0] == 1


def test_run_all_skips_tasks_after_cancel():
    cancel, done = threading.Event(), []

    def task(i):
        done.append(i)
        if i == 0:
            cancel.set()

    run_all([lambda i=i: task(i) for i in range(4)], 1, cancel)
    assert done == [0]


def test_run_all_raises_after_the_others_end():
    done = []

    def bad():
        raise ValueError("x")

    with pytest.raises(ValueError):
        run_all([bad, lambda: done.append(1), lambda: done.append(2)], 2)
    assert sorted(done) == [1, 2]


def test_shape_catalog_from_several_threads():
    """Combinations that build their models at the same time read the AISC catalog
    (one SQLite connection) together."""
    from openconex.core.shapes import aisc_shapes

    db = aisc_shapes()
    errors = []

    def work():
        for _ in range(200):
            try:
                s = db.get("W14X90")
                assert s["d"] > 0 and s["tf"] > 0
            except Exception as exc:  # noqa: BLE001 - every failure counts
                errors.append(repr(exc))

    threads = [threading.Thread(target=work) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
