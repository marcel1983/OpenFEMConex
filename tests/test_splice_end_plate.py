# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Beam splice with bolted end plates (AISC Design Guide 16): the end-plate engine with
the opposite plate as the "column", its detailing and the CalculiX half model, against
hand calculations with the template (W21X62, 4E, 1 1/8 in A490, plate 9 x 1 1/4 in)."""

import math
import shutil

import pytest
from openconex.core.loads import Method

from openfemconex import end_plate_fem as epf
from openfemconex import splice_project as spp
from openfemconex.splice_end_plate import EndPlateSplice
from openfemconex.units import display_units

US = display_units("US")
IN = 25.4
KIP = 4448.2216


def template():
    data = spp.new_connection("E", "beam", "end_plate")
    return data, spp.build(data, US)


def test_template_builds_an_end_plate_splice():
    data, splice = template()
    assert isinstance(splice, EndPlateSplice)
    assert spp.uses(data) == {"end_plate"} and not spp.has_web(data)
    opposite = splice.opposite  # the "column" is the plate across the joint
    assert (opposite.bf, opposite.tf) == (pytest.approx(9 * IN), pytest.approx(1.25 * IN))
    assert opposite.grade == splice.plate_grade
    assert not spp.wants_curve(data)


def test_bolt_rupture_without_prying_by_hand():
    # DG16 / DG4: φMnp = φ 2 Pt (h0 + h1), Pt = Fnt Ab, 4E with pf = 1 3/4 in
    _, splice = template()
    d, tf = 21.0, 0.615  # W21X62 [in]
    Pt = 113 * math.pi / 4 * 1.125 ** 2  # A490, Fnt = 113 ksi [kip]
    h0 = d - tf / 2 + 1.75
    h1 = d - 1.5 * tf - 1.75
    phi_Mnp = 0.75 * 2 * Pt * (h0 + h1) * KIP * IN
    combo = spp.Combination("a", Method.LRFD, M=300e6, V=100e3)
    checks = {c.id: c for c in spp.check(splice, combo)}
    rupture = checks["moment.end_plate_bolt_rupture"]
    assert rupture.capacity == pytest.approx(phi_Mnp, rel=0.01)
    assert rupture.demand == pytest.approx(300e6)
    # no limit state of a column flange or web: the opposite piece is a plate
    assert not any(k.startswith(("moment.column", "moment.panel")) for k in checks)
    assert "moment.end_plate_yielding" in checks


def test_detailing_of_the_template():
    _, splice = template()
    ids = {c.id: c.status.value for c in spp._layout_checks(splice)}
    assert ids == {"detail.bolt_spacing": "ok", "detail.bolt_edge_plate": "ok",
                   "detail.bolt_flange_clearance": "ok"}


def test_bad_gage_is_an_error():
    data, _ = template()
    data["end_plate"]["gage"] = "8 in"  # 1/2 in to the plate edge
    splice = spp.build(data, US)
    edge = {c.id: c for c in spp._layout_checks(splice)}["detail.bolt_edge_plate"]
    assert edge.status.value == "ng"


def test_half_model_on_the_plane_of_symmetry():
    _, splice = template()
    model = epf.fem_model(splice.mc, symmetric=True)
    assert model.flange is None and model.anchor.hef == 0.0
    assert model.concrete.fc == epf.SYMMETRY_FC
    assert len(model.anchors) == 8
    assert "empalme" in model.title


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_the_end_plate_splice(tmp_path):
    from openfemconex import splice_fem as F

    _, splice = template()
    M = 447e6
    combo = spp.Combination("LRFD-2", Method.LRFD, M=M, V=150e3)
    sides = F.solve_combination(splice, combo, tmp_path, fast=True)
    assert len(sides) == 1
    bolt = {c.id: c for c in sides[0].checks}["end_plate.fem_bolt_tension"]
    beam = splice.beam
    nominal = M / (beam.d - beam.tf) / 4  # two bolts at each flange, each side of it
    assert 0.95 * nominal < bolt.demand < 1.4 * nominal  # prying adds a little
    assert bolt.status.value == "ok"
