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
    assert spp.wants_curve(data)  # beams always get the curve, end plates too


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
    assert model.pretension == 0.0 and model.bolt_pretension == 0.0


def test_pretensioned_half_model_presses_the_plate(tmp_path):
    """The pretension of the half model: a force T0 under each washer in a first step
    (no column flange takes the other force of the pair), and T0 in the bolt force."""
    from openfemconex.inp import anchor_stiffness, rod_force
    from openfemconex.model import Loads, MeshSettings
    from openfemconex.solve import solve

    _, splice = template()
    model = epf.fem_model(splice.mc, pretension=True, symmetric=True)
    T0 = epf.bolt_pretension(splice.mc)
    assert model.flange is None and model.pretension == pytest.approx(T0)
    assert T0 == pytest.approx(80 * KIP, rel=1e-3)  # Table J3.1: A490 1 1/8 in
    assert rod_force(model, anchor_stiffness(model), 0.0) == pytest.approx(T0)
    inp = solve(model, Loads(My=-100e6, name="T"), tmp_path,
                settings=MeshSettings(fast=True), only_write=True)
    text = inp.read_text()
    assert text.count("*STEP") == 2  # the pretension first, then the moment
    first = text.split("*STEP")[1].split("*CLOAD\n")[1].split("*")[0]
    total = sum(float(line.split(",")[2]) for line in first.strip().splitlines())
    assert total == pytest.approx(-8 * T0, rel=1e-6)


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


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_moment_rotation_of_the_end_plate_splice(tmp_path):
    """The curve of the template: pretensioned joint stiff up to the decompression of
    the tension bolts, the first bolt breaks at F_nt·A_b above M_p (the beam stub of the
    model is elastic), stiffness close to that of the uncut beam."""
    from openconex.core.materials import BOLTS

    from openfemconex import splice_fem as F

    _, splice = template()
    curve = F.moment_rotation(splice, tmp_path, fast=True)
    assert curve.end_plate and curve.converged and len(curve.points) > 10
    bolt = splice.end_plate.bolt
    assert curve.bolt_limit == pytest.approx(BOLTS[bolt.grade].Fnt * math.pi
                                             * bolt.diameter ** 2 / 4)
    T0 = epf.bolt_pretension(splice.mc)
    assert curve.bolt_deformations[1] == pytest.approx(T0, rel=0.01)  # still closed
    assert curve.theta_bolt is not None and curve.limit == "rotura del primer perno"
    assert curve.Mp < curve.M_u < F.END_PLATE_CURVE_FACTOR * curve.Mp
    assert 0.7 < curve.stiffness_ratio < 1.1
    assert curve.length == pytest.approx(2 * 2.0 * splice.beam.d)
    blocks = F.curve_blocks(curve, US)
    assert "media unión" in blocks[1][1]
