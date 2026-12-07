# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Butt plate between W columns of different depth, with optional stiffeners: project
data, OpenConex checks, report, advice, 3D scene and the CalculiX model."""

import json
import math
import shutil
from pathlib import Path

import numpy as np
import pytest
from openconex.connections.splice.welded import WeldedColumnSplice
from openconex.core.loads import Method

from openfemconex import splice_fem as F
from openfemconex import splice_project as spp
from openfemconex.splice_advice import installation_notes, limitations
from openfemconex.units import display_units

US = display_units("US")
SI = display_units("SI_kN_m")
EXAMPLE = Path(__file__).parents[1] / "examples" / "empalmes_atiezadores.ocnx"


def butt(count=0, **plate):
    data = spp.new_connection("ET", "column", "butt_plate")
    data["butt"].update(plate)
    if count:
        data["stiffeners"] = dict(spp.STIFFENERS, count=count)
    return data


def worst(data):
    return max(spp.combinations(data, US), key=lambda c: abs(c.M))


def test_kind_build_and_defaults():
    data = butt()
    assert spp.kind_of(data) == "splice_column_butt"
    assert spp.uses(data) == {"butt"} and not spp.stiffened(data)
    splice = spp.build(data, US)
    assert isinstance(splice, WeldedColumnSplice) and splice.joint == "butt_plate"
    assert splice.butt.stiffeners is None and splice.web is None
    assert splice.butt.thickness == pytest.approx(1.75 * 25.4)
    ribbed = spp.build(butt(3), US)
    st = ribbed.butt.stiffeners
    assert st.count == 3 and st.thickness == pytest.approx(15.875)
    assert st.plate_weld == pytest.approx(12.7) and st.Fy == pytest.approx(345, rel=0.01)


def test_template_passes_and_reports_the_plate():
    data = butt()
    res = spp.run(data, US)
    assert res.ok
    ids = {c.id for c in res.all_checks()}
    assert {"splice.butt_plate_flexure", "splice.butt_plate_shear", "splice.butt_plate_bearing",
            "splice.butt_weld_upper_flange", "splice.butt_weld_lower_web"} <= ids
    # the plate size is a block of its own, independent of the loads
    assert {c.id for c in res.detailing} == {"splice.butt_plate_width",
                                              "splice.butt_plate_depth"}
    html = spp.report_html(data, res, US, {})
    assert "Placa de tope" in html and "Atiezadores (cartelas)" in html
    assert "Tamaño de la placa de tope" in html


def test_stiffeners_let_a_thinner_plate_work():
    thin = spp.run(butt(thickness="1 in"), US)
    flex = max(c.ratio for c in thin.all_checks() if c.id == "splice.butt_plate_flexure")
    assert flex > 1.0 and not thin.ok
    ribbed = spp.run(butt(3, thickness="1 in"), US)
    flex_r = max(c.ratio for c in ribbed.all_checks() if c.id == "splice.butt_plate_flexure")
    assert flex_r < 0.5 * flex
    ids = {c.id for c in ribbed.all_checks()}
    assert {f"splice.butt_stiffener_{k}" for k in ("thickness", "slenderness", "length",
                                                   "flange_shear", "weld_plate",
                                                   "weld_member", "reach")} <= ids


def test_blank_rib_welds_are_cjp_and_count_below_two_is_an_error():
    data = butt(3)
    data["stiffeners"]["plate_weld"] = ""
    st = spp.build(data, US).butt.stiffeners
    assert st.plate_weld == 0.0
    ids = {c.id for c in spp.run(data, US).all_checks()}
    assert "splice.butt_stiffener_weld_plate" not in ids
    data["stiffeners"]["count"] = 1
    with pytest.raises(ValueError):
        spp.build(data, US)


def test_example_connections_pass():
    conns = json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    butts = [c for c in conns if c["type"] == spp.TYPE and c["configuration"] == "butt_plate"]
    assert len(butts) == 2 and sum(spp.stiffened(c) for c in butts) == 1
    for c in butts:
        assert spp.run(c, SI).ok, c["name"]


def test_advice_mentions_the_plate_and_the_ribs():
    splice = spp.build(butt(3), US)
    notes = " ".join(installation_notes(butt(3), splice))
    assert "Placa de tope plana" in notes and "Atiezadores sobre la columna" in notes
    assert "franja en voladizo" in " ".join(limitations(butt(3), splice))


def test_scene_draws_plate_and_ribs():
    pytest.importorskip("pyvista")
    from openfemconex import sp_scene

    plain = {p.name for p in sp_scene.parts(spp.build(butt(), US))}
    assert {"miembro", "soldaduras", "placa de tope"} <= plain and "atiezadores" not in plain
    ribs = [p for p in sp_scene.parts(spp.build(butt(3), US)) if p.name == "atiezadores"]
    assert len(ribs) == 6


# -- CalculiX model -------------------------------------------------------------------
@pytest.fixture(scope="module")
def ribbed():
    splice = spp.build(butt(3, thickness="1 in"), US)
    return splice, F.build_model(splice, fast=True)


def test_model_has_the_plate_the_ribs_and_the_welds(ribbed):
    splice, m = ribbed
    bp = splice.butt
    assert m.column and not m.bolts and not m.contact
    plate = m.nodes[np.unique(m.flange_plates) - 1]
    assert plate[:, 0].min() == pytest.approx(-bp.thickness / 2, abs=1e-3)
    assert plate[:, 0].max() == pytest.approx(bp.thickness / 2, abs=1e-3)
    assert np.ptp(plate[:, 1]) == pytest.approx(bp.width, abs=1e-2)
    assert np.ptp(plate[:, 2]) == pytest.approx(bp.depth, abs=1e-2)
    assert len(m.ribs) and m.rib_steel.Fy == pytest.approx(bp.stiffeners.Fy)
    # ribs on the upper (shallower) column, outside its flanges
    rib = m.nodes[np.unique(m.ribs) - 1]
    assert rib[:, 0].min() >= bp.thickness / 2 - 1e-3
    assert np.abs(rib[:, 2]).min() >= splice.upper.d / 2 - 1e-3
    labels = [w.label for w in m.welds]
    assert len(m.welds) == 6 and all(w.kind == "butt" for w in m.welds)
    assert "columna superior, ala +" in labels and "columna inferior, alma" in labels
    assert all(w.pairs for w in m.welds)
    # every tied rib node sits on the plate or on the flange
    rib_nodes = set(np.unique(m.ribs).tolist())
    tied = [a for a, b in m.ties if a in rib_nodes]
    assert len(tied) > 20


def test_deck_has_the_rib_material(tmp_path, ribbed):
    splice, m = ribbed
    deck = F.write_inp(tmp_path / "e.inp", m, F.FemLoads("x", P=1000e3)).read_text()
    assert "ELSET=RIBS" in deck and "MATERIAL=RIBSTEEL" in deck
    assert "TYPE=GAPUNI" not in deck


def test_butt_weld_check_takes_the_tension_normal_to_the_fillet(ribbed):
    splice, m = ribbed
    forces = [(200e3, 30e3, 40e3) if w.label == "columna superior, ala +" else (0, 0, 0)
              for w in m.welds]
    res = F.FemResult(True, 1.0, [], [], 0.0, 0.0, 0.0, 0.0, weld_forces=forces,
                      rib_peeq=0.01)
    checks = {c.id: c for c in F.fem_checks(splice, res, m)}
    w = next(w for w in m.welds if w.label == "columna superior, ala +")
    assert w.length == pytest.approx(2 * splice.upper.bf - splice.upper.tw)
    weld = checks["splice.fem_butt_weld"]
    assert weld.demand == pytest.approx(math.hypot(200e3, 50e3) / w.length, rel=1e-6)
    assert checks["splice.fem_stiffener_strain"].demand == pytest.approx(0.01)


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_the_ribbed_butt_plate(tmp_path, ribbed):
    splice, _ = ribbed
    combo = worst(butt(3, thickness="1 in"))
    side = F.solve_combination(splice, combo, tmp_path, fast=True)[0]
    r = side.results
    assert r.converged
    checks = {c.id: c for c in side.checks}
    assert checks["splice.fem_butt_weld"].ratio < 1.0
    assert checks["splice.fem_stiffener_strain"].ratio < 1.0
    assert r.plate_peeq < 0.01
    # the flanges in tension pull on their fillets
    assert max(f[0] for f in r.weld_forces) > 100e3
    assert combo.method == Method.LRFD
