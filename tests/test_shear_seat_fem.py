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
from test_shear_face_fem import moment_error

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
    assert stp.fem_available("stiffened_seat", "hss_column")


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
    # node to node at the same place, but for the edges of holes in grids that are not the same
    alive = m.alive()
    for a, b in ((a, b) for a, b, *_ in m.contacts if a in alive and b in alive):
        assert np.linalg.norm(m.nodes[a - 1] - m.nodes[b - 1]) < 0.25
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
    # the cube of each bolt to the support, midspan
    assert text.count("*RIGID BODY") == 6 + 1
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
    # the moment at the face is that of the equilibrium: the shear of the bolts keeps its arm
    assert abs(moment_error(sides[0].model, sides[0].vtu.with_suffix(".inp"), r)) < 0.15
    # the bolts of the seat, not only those of the top angle, take that moment
    # (28 kN; over 30 kN when each hole was a rigid block)
    assert max(r.bolt_tensions[:4]) > 25e3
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


# --- seats on an HSS column: the tube is the real support ---


def test_mesh_of_the_hss_column():
    """The HSS10X10X1/2 of the template (t_des 0.465 in.): the loaded wall on the face,
    the tube a tube depth above and below, always a real support."""
    data = stp.new_connection(configuration="stiffened_seat_hss")
    data["rigid_support"] = True  # ignored: the wall is what the model checks
    st = stp.build(data, US)
    assert stp.fem_available(st.configuration, st.support_kind)
    m = sf.build_model(st, fast=True)
    sup = m.support_mesh
    assert sup is not None and sup.kind == "hss_column"
    c = m.nodes[np.unique(m.support) - 1]
    t = 0.465 * INCH
    assert c[:, 0].max() == pytest.approx(0.0, abs=1e-3)
    assert c[:, 0].min() == pytest.approx(-10 * INCH, abs=1e-3)
    assert np.abs(c[:, 1]).max() == pytest.approx(5 * INCH, abs=1e-3)
    assert sup.thickness == pytest.approx(t, rel=1e-3)
    # hollow: no node inside the tube walls
    inside = ((c[:, 0] < -t - 1e-3) & (c[:, 0] > -10 * INCH + t + 1e-3)
              & (np.abs(c[:, 1]) < 5 * INCH - t - 1e-3))
    assert not inside.any()
    A, inertia, xc = sup.column
    B = 10 * INCH
    assert A == pytest.approx(B**2 - (B - 2 * t) ** 2)
    assert xc == pytest.approx(-5 * INCH)


def test_column_load_is_a_plane_shortening():
    """N_c gives the upper end a uniform push N L/(E A); M_c adds a linear one that
    shortens the loaded face (x = 0) and lengthens the back wall."""
    _, st = seated("stiffened_seat_hss")
    m = sf.build_model(st, fast=True)
    sup = m.support_mesh
    E = m.support_steel.E
    A, inertia, xc = sup.column
    N = 500e3
    push = sup.column_push(m.nodes, N, 0.0, E)
    assert set(push) == set(sup.top.tolist())
    assert np.allclose(list(push.values()), -N * sup.length / (E * A))
    bend = sup.column_push(m.nodes, 0.0, 50e6, E)
    front = [v for n, v in bend.items() if abs(m.nodes[n - 1, 0]) < 1e-3]
    back = [v for n, v in bend.items() if abs(m.nodes[n - 1, 0] - 2 * xc) < 1e-3]
    assert max(front) < 0 < min(back)
    assert sup.column_push(m.nodes, 0.0, 0.0, E) == {}


def test_column_load_in_the_deck(tmp_path):
    _, st = seated("stiffened_seat_hss")
    m = sf.build_model(st, fast=True)
    plain = sf.write_inp(tmp_path / "a.inp", m, sf.FemLoads("a", 100e3)).read_text()
    loaded = sf.write_inp(tmp_path / "b.inp", m,
                          sf.FemLoads("b", 100e3, Nc=500e3)).read_text()
    assert plain.count("*BOUNDARY") + 1 == loaded.count("*BOUNDARY")
    node = int(m.support_mesh.top[0])
    assert f"\n{node}, 3, 3, -" in loaded


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_the_stiffened_seat_on_hss(tmp_path):
    """The template (HSS10X10X1/2, LRFD-2 with 216 kip on the column): converges, the
    wall yields a little under the stiffener and stays within the strain limit."""
    data, st = seated("stiffened_seat_hss")
    combo = max(stp.combinations(data, US), key=lambda c: c.V)
    assert combo.Nc > 0
    sides = sf.solve_combination(st, combo, tmp_path, fast=True)
    r = sides[0].results
    assert r.converged and r.V == pytest.approx(combo.V, rel=1e-3)
    assert 0 < r.support_peeq
    checks = {c.id: c for c in sides[0].checks}
    assert checks["shear_tab.fem_support_strain"].status.value == "ok"
