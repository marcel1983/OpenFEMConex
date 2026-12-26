# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Bolt and anchor layout limits (AISC 360-22 §J3.4, §J3.5; ACI 318-19 §17.9.2)."""

import copy
import json
from pathlib import Path

import pytest
from openconex.units import UnitSystem

from openfemconex import detailing
from openfemconex import end_plate_project as epp
from openfemconex import through_bolt_project as tbp

US = UnitSystem()
IN = 25.4


def test_limits():
    assert detailing.edge_distance_min(1.25 * IN) == pytest.approx(1.625 * IN)
    assert detailing.edge_distance_min(3 * IN) == pytest.approx(3.75 * IN)  # 1¼ d
    checks = detailing.bolt_layout([(0, 0), (0, 2 * IN)], IN, [("plate", "la placa", IN)])
    spacing, edge = checks
    assert spacing.id == "detail.bolt_spacing" and spacing.status.value == "ng"
    assert spacing.demand == pytest.approx(8 / 3 * IN)
    assert edge.status.value == "ng"  # 1 in < 1¼ in of Table J3.4 for a 1 in bolt
    anchors = detailing.anchor_layout([(-100, 0), (100, 0)], 25.0, 400, 400, 60)
    assert [r.id for r in anchors] == ["detail.anchor_spacing", "detail.anchor_plate_edge"]
    assert all(r.status.value == "ok" for r in anchors)
    assert anchors[1].demand == pytest.approx(max(detailing.edge_distance_min(25.0), 30))


def test_sections_of_each_edition():
    # AISC 360-22 moved the spacing to §J3.4 and the edge distance to §J3.5
    spacing, edge = detailing.bolt_layout([(0, 0), (0, 80)], 20.0, [("plate", "la placa", 40)])
    assert spacing.clause == "AISC 360-22 §J3.4" and edge.clause == "AISC 360-22 §J3.5, Tabla J3.4"
    points = [(-100, 0), (100, 0)]
    current = detailing.anchor_layout(points, 25.0, 400, 400, 60)[1]
    assert current.clause.startswith("AISC 360-22 §J3.5;")
    old = detailing.anchor_layout(points, 25.0, 400, 400, 60, "ACI 318-08 §D.8.1",
                                  "AISC 360-05 §J3.4")[1]
    assert old.clause.startswith("AISC 360-05 §J3.4;")
    assert {s.clause.split(" ")[1] for s in old.steps} == {"360-05"}


def test_end_plate_layout():
    data = copy.deepcopy(epp.TEMPLATE)
    res = epp.run(data, US)
    ids = [r.id for r in res.detailing]
    assert ids == ["detail.bolt_spacing", "detail.bolt_edge_plate",
                   "detail.bolt_edge_column_flange", "detail.bolt_flange_clearance"]
    # the Design Guide 4 example has exactly the Table J3.4 distance to the plate end
    assert all(r.status.value == "ok" for r in res.detailing)
    data["end_plate"]["gage"] = "3 in"
    tight = epp.run(data, US)
    assert not tight.ok
    assert {r.id for r in tight.detailing if r.status.value == "ng"} == {"detail.bolt_spacing"}
    html = epp.report_html(data, tight, US, {})
    assert epp.DETAIL_COMBO in html and "Separación mínima entre pernos" in html


def test_through_bolt_layout():
    path = Path(__file__).parents[1] / "examples" / "pernos_pasantes.ocnx"
    conns = json.loads(path.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    data = next(c for c in conns if c.get("type") == tbp.TYPE)
    results = tbp.with_detailing(data, US, tbp.run(data, US))
    assert results[0].combo.name == detailing.DETAIL_COMBO
    assert {r.id for r in results[0].checks} >= {"detail.bolt_spacing",
                                                 "detail.bolt_flange_clearance"}
    assert tbp.with_detailing(data, US, results) is results
    html = tbp.report_html(data, tbp.run(data, US), US, {})
    assert detailing.DETAIL_COMBO in html
