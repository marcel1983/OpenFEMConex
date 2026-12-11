# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the seats (shear_seat_fem)."""

import shutil

import numpy as np
import pytest
from openconex.units import UnitSystem

from openfemconex import shear_seat_fem as sm
from openfemconex import shear_tab_fem as sf
from openfemconex import shear_tab_project as stp

US = UnitSystem()
INCH = 25.4
KIP = 4448.2216


def seated(configuration="seated", **changes):
    """Design Example II.A-12A: W16X50 on an L6X4X5/8 seat 8 in. long, bolted to a
    W14X90 column web with four 3/4 in. bolts, L4X4X1/4 top angle (or the template of
    another seat)."""
    data = stp.new_connection(configuration=configuration)
    for key, value in changes.items():
        block, _, field = key.partition("__")
        data[block][field] = value
    return data, stp.build(data, US)


def test_the_seats_have_a_calculix_model():
    assert not set(stp.SEATS) & set(stp.NO_FEM)


def test_workable_gages():
    assert sm.workable_gage(4 * INCH) == pytest.approx(2.5 * INCH)
    assert sm.workable_gage(6 * INCH) == pytest.approx(3.5 * INCH)
    assert sm.workable_gage(3.5 * INCH) == pytest.approx(2.0 * INCH)


def test_mesh_of_the_bolted_seat():
    _, st = seated()
    m = sf.build_model(st, fast=True)
    assert isinstance(m, sm.SeatModel)
    d = st.beam.d
    t = st.plate.thickness
    # the seat angle under the beam, the top angle on it, both on the support face
    cs = m.nodes[np.unique(m.plate) - 1]
    assert cs[:, 0].max() == pytest.approx(4 * INCH, abs=1e-3)  # outstanding leg
    assert cs[:, 2].max() == pytest.approx(-d, abs=1e-3)
    assert cs[:, 2].min() == pytest.approx(-d - 6 * INCH, abs=1e-3)  # vertical leg
    ct = m.nodes[np.unique(m.top_cells) - 1]
    assert ct[:, 2].min() == pytest.approx(0.0, abs=1e-3)
    assert ct[:, 2].max() == pytest.approx(4 * INCH, abs=1e-3)
    assert np.allclose(m.nodes[m.face_nodes - 1, 0], 0.0)
    # tributary areas of the vertical legs: 6 in. × 8 in. seat, 4 in. × 4 in. top angle
    assert m.face_areas.sum() == pytest.approx((6 * 8 + 4 * 4) * INCH ** 2, rel=1e-6)
    # four seat bolts (two rows of two on a 5 1/2 in. gage) and two of the top angle
    assert m.seat_bolts == 4 and len(m.bolt_yz) == 6
    assert sorted({round(y / INCH, 3) for y, _ in m.bolt_yz[:4]}) == [-2.75, 2.75]
    # the bolts of the seat bear on its 5/8 in. leg, those of the top angle on 1/4 in.
    assert m.r_of(0) > m.r_of(5)
    assert m.r_of(5) / KIP == pytest.approx(2.4 * 0.75 * 0.25 * 58, rel=0.02)
    # the bottom flange bears on the seat beyond the setback, the top flange touches
    # the top angle over its length
    bottom = sum(a for *_, a, s in m.contacts if s < 0)
    top = sum(a for *_, a, s in m.contacts if s > 0)
    setback = st.setback
    assert bottom == pytest.approx(st.beam.bf * (4 * INCH - setback), rel=1e-6)
    assert top == pytest.approx(4 * INCH * (4 * INCH - setback), rel=1e-6)
    for a, b, *_ in m.contacts:  # node to node at the same place
        assert np.allclose(m.nodes[a - 1], m.nodes[b - 1])
    # two bolts through the bottom flange and the seat, two through the top angle
    assert len(m.beam_bolt_xy) == 4
    assert all(len(a) and len(f) for a, f in m.beam_bolt_holes)
    assert m.beam_bolt_xy[0][2] == pytest.approx(-d) and m.beam_bolt_xy[2][2] == 0.0
    assert m.flange_gap == pytest.approx(setback, abs=1e-3)
    assert m.grip == pytest.approx(t + st.plate.support_t)
    # the cells use only the mesh nodes; the extra nodes of the flange bolts last
    assert max(m.plate.max(), m.top_cells.max(), m.beam.max(), m.support.max()) <= \
        m.mesh_nodes
    assert m.beam_bolt_ids(3)[-1] == len(m.nodes)


def test_seat_deck(tmp_path):
    _, st = seated()
    m = sf.build_model(st, fast=True)
    V = 50 * KIP
    text = sf.write_inp(tmp_path / "a.inp", m, sf.FemLoads("LRFD-2", V)).read_text()
    assert "*ELEMENT, TYPE=C3D8I, ELSET=TOPANGLE" in text
    assert "*SOLID SECTION, ELSET=TOPANGLE, MATERIAL=TOPSTEEL" in text
    # one bolt law for the seat bolts, one for the thinner top angle
    assert "ELSET=BOLTS, MATERIAL=BOLTLAW\n" in text and "ELSET=BOLTS2, MATERIAL=BOLTLAW2" in text
    # contacts of the flanges: the bottom one closes downwards, the top one upwards
    gaps = [blk.splitlines()[1].split(",") for blk in text.split("*GAP, ELSET=SEATC")[1:]]
    signs = {float(g[3]) for g in gaps}
    assert signs == {-1.0, 1.0}
    assert all(float(g[6]) == pytest.approx(float(g[5]) * sm.SMOOTH) for g in gaps)
    for name in ("BBX", "BBY", "BBZ"):
        assert f"*SPRING, ELSET={name}" in text
    # hole, cube and support patch of each bolt to the support, two patches per flange
    # bolt, midspan
    assert text.count("*RIGID BODY") == 3 * 6 + 2 * 4 + 1
    cload = text.split("*CLOAD\n")[1].split("*")[0].strip().splitlines()
    assert sum(float(line.split(",")[2]) for line in cload) == pytest.approx(-V, rel=1e-6)
    assert "*NODE PRINT, NSET=BBOLT" in text


def test_welded_seat_is_tied_and_has_no_bolts_to_the_support(tmp_path):
    _, st = seated(seat__weld="5/16 in")
    m = sf.build_model(st, fast=True)
    assert m.seat_bolts == 0 and not m.bolt_yz
    assert m.tied_face.any() and m.flange_ties
    tied = m.nodes[m.face_nodes[m.tied_face] - 1]
    L = st.plate.length
    on_seat = tied[:, 2] < -st.beam.d + 1e-3
    assert np.allclose(np.abs(tied[on_seat, 1]), L / 2)  # both ends of the vertical leg
    assert np.allclose(tied[~on_seat, 2], st.plate.top_angle_leg)  # toe of the top angle
    assert len(m.beam_bolt_xy) == 2  # only the seat bolts through the bottom flange
    text = sf.write_inp(tmp_path / "w.inp", m, sf.FemLoads("LRFD-2", 40 * KIP)).read_text()
    assert "ELSET=BOLTS" not in text
    assert "*EQUATION" in text and "TENSION" not in text


def test_beam_bolt_forces_from_the_springs():
    _, st = seated()
    m = sf.build_model(st, fast=True)
    ids = [m.beam_bolt_ids(k) for k in range(4)]
    # the flange slides 0.1 mm over the angle and lifts 0.01 mm off the seat; the top
    # flange drops 0.01 mm from the top angle: both pull on their bolts
    u = {i[0]: (0.0, 0.0, 0.0) for i in ids} | {i[2]: (0.1, 0.0, 0.01) for i in ids[:2]}
    u |= {i[2]: (0.1, 0.0, -0.01) for i in ids[2:]}
    forces = sm.beam_bolt_forces(u, m)
    assert [f[0] for f in forces] == pytest.approx([0.1 * m.beam_bolt_k] * 4)
    assert [f[1] for f in forces] == pytest.approx([0.01 * m.beam_bolt_kz] * 4)


def test_seat_checks_split_the_top_angle():
    _, st = seated()
    m = sf.build_model(st, fast=True)
    n = len(m.bolt_yz)
    res = sm.FaceResult(True, 1.0, [10 * KIP] * n, [0.5, 0.5, 0.5, 0.5, 2.0, 2.0],
                        50 * KIP, 0.0, 0.0, 0.0, 0.0, 0.02, 0.01, 0.02,
                        bolt_tensions=[1 * KIP] * 4 + [15 * KIP] * 2,
                        extra={"top_peeq": 0.07, "beam_bolts": [(5 * KIP, 0.0)] * 4})
    checks = {c.id: c for c in sm.fem_checks(st, res, m, combo="LRFD-2")}
    assert set(checks) >= {"shear_tab.fem_bolt", "shear_tab.fem_bolt_tension",
                           "shear_tab.fem_top_angle_bolt",
                           "shear_tab.fem_top_angle_bolt_tension", "shear_tab.fem_beam_bolts",
                           "shear_tab.fem_seat_strain", "shear_tab.fem_top_angle_strain",
                           "shear_tab.fem_beam_strain", "shear_tab.fem_support_strain"}
    assert checks["shear_tab.fem_top_angle_strain"].status.value == "ng"
    assert checks["shear_tab.fem_top_angle_bolt"].demand == pytest.approx(2.0)
    assert checks["shear_tab.fem_bolt"].demand == pytest.approx(0.5)


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_the_seat(tmp_path):
    data, st = seated(rotation__span="20 ft")
    combo = max(stp.combinations(data, US), key=lambda c: c.V)
    sides = sf.solve_combination(st, combo, tmp_path, fast=True)
    r = sides[0].results
    assert r.converged and r.fraction == pytest.approx(1.0)
    assert r.V == pytest.approx(combo.V, rel=1e-3)  # the reaction at the support
    # the beam end turns about as a simple span (θ = R L² / 12 E I)
    theta = combo.V * st.span ** 2 / (12 * 200e3 * st.beam_Ix)
    assert r.rotation == pytest.approx(theta, rel=0.25)
    # the top flange pulls the top angle: its bolts to the support take tension
    assert min(r.bolt_tensions[4:]) > 0
    ids = {c.id for c in sides[0].checks}
    assert {"shear_tab.fem_bolt", "shear_tab.fem_top_angle_bolt_tension",
            "shear_tab.fem_beam_bolts", "shear_tab.fem_top_angle_strain"} <= ids
    assert sides[0].vtu.exists()


def test_mesh_of_the_welded_stiffened_seat():
    """II.A-14/15: PL 5/8 × 7 × 15 stiffener under a 3/8 in. seat plate 8 in. wide,
    welded to the column web; welded top angle."""
    _, st = seated("stiffened_seat")
    m = sf.build_model(st, fast=True)
    ss = st.plate
    d = st.beam.d
    c = m.nodes[np.unique(m.plate) - 1]
    assert c[:, 0].max() == pytest.approx(ss.width, abs=1e-3)
    assert c[:, 2].min() == pytest.approx(-d - ss.length, abs=1e-3)
    assert np.abs(c[:, 1]).max() == pytest.approx(4 * INCH, abs=1e-3)  # seat plate
    # below the seat plate only the stiffener, centred under the web
    low = c[c[:, 2] < -d - ss.seat_plate_thickness - 1e-3]
    assert np.abs(low[:, 1]).max() == pytest.approx(ss.thickness / 2, abs=1e-3)
    # no bolts to the support: all of its face is welded, and so is the top angle
    assert not m.bolt_yz and m.tied_face[:m.tied_face.size].any()
    seat_face = m.face_nodes[m.nodes[m.face_nodes - 1, 2] < -d + 1e-3]
    tied = set(m.face_nodes[m.tied_face].tolist())
    assert set(seat_face.tolist()) <= tied
    assert m.flange_ties
    # the bottom flange bears on the 8 in. seat plate beyond the setback
    bottom = sum(a for *_, a, s in m.contacts if s < 0)
    assert bottom == pytest.approx(8 * INCH * (ss.width - st.setback), rel=1e-6)
    assert len(m.beam_bolt_xy) == 2


def test_mesh_of_the_bolted_stiffened_seat():
    """Two L4X3-1/2X3/8 back to back (4 in. outstanding), three bolts each at 3 in.,
    under a 3/8 × 7 in. seat plate, on the column flange."""
    _, st = seated("bolted_stiffened_seat")
    m = sf.build_model(st, fast=True)
    ss = st.plate
    d = st.beam.d
    c = m.nodes[np.unique(m.plate) - 1]
    assert c[:, 0].max() == pytest.approx(4 * INCH, abs=1e-3)
    top = -d - ss.seat_plate_thickness
    assert c[:, 2].min() == pytest.approx(top - 9 * INCH, abs=1e-3)
    # the legs on the support reach 3 1/2 in. each side; the outstanding legs back to
    # back are 2 t thick
    low = c[c[:, 2] < top - 1e-3]
    assert np.abs(low[:, 1]).max() == pytest.approx(3.5 * INCH, abs=1e-3)
    away = low[low[:, 0] > ss.thickness + 1e-3]
    assert np.abs(away[:, 1]).max() == pytest.approx(ss.thickness, abs=1e-3)
    # six bolts to the support on a 2 in. gage, two of the top angle
    assert m.seat_bolts == 6 and len(m.bolt_yz) == 8
    assert sorted({round(abs(y) / INCH, 3) for y, _ in m.bolt_yz[:6]}) == [2.0]
    assert not m.tied_face.any()
    assert m.grip == pytest.approx(ss.thickness + st.plate.support_t)
    bottom = sum(a for *_, a, s in m.contacts if s < 0)
    assert bottom == pytest.approx(st.beam.bf * (4 * INCH - st.setback), rel=0.02)


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
@pytest.mark.parametrize("configuration", ["stiffened_seat", "bolted_stiffened_seat"])
def test_solve_the_stiffened_seats(tmp_path, configuration):
    data, st = seated(configuration)
    combo = max(stp.combinations(data, US), key=lambda c: c.V)
    sides = sf.solve_combination(st, combo, tmp_path, fast=True)
    r = sides[0].results
    assert r.converged and r.V == pytest.approx(combo.V, rel=1e-3)
    assert all(c.status.value == "ok" for c in sides[0].checks)
