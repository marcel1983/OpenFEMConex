# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the plate embedded in concrete: laws of the studs, mesh, deck, checks
with the FEM forces, and one solution."""

import math
import shutil

import numpy as np
import pytest
from openconex.units import UnitSystem

from openfemconex import embedded_plate_advice as ea
from openfemconex import embedded_plate_fem as ef
from openfemconex import embedded_plate_project as ep
from openfemconex import shear_tab_fem as sf
from openfemconex.report import check_title

US = UnitSystem()
INCH = 25.4


def solvable(data: dict):
    model = ep.build(data, US)
    combos = ep.fem_combinations(ep.combinations(data, US))
    return ep.fem_model(model, combos), max(combos, key=lambda c: c.V)


@pytest.fixture(scope="module")
def wall():
    st, combo = solvable(ep.new_connection("PE-1", "embedded_wall"))
    return st, combo, sf.build_model(st, fast=True)


def test_stud_laws():
    axial = ef.stud_axial_law(285.0, 150.0, 350.0, 450.0)
    assert axial[1] == pytest.approx((350.0 * 285.0, 350.0 * 150.0 / ef.E_STEEL))
    assert ef.law_force(axial, -10.0 * axial[-1][1]) == pytest.approx(450.0 * 285.0)
    shear = ef.stud_shear_law(285.0, 450.0, 27.6)
    q = ef.stud_shear_strength(285.0, 450.0, 27.6)
    # Ollgaard et al.: half an inch of slip is practically the strength
    assert ef.law_force(shear, 0.2 * INCH) == pytest.approx(q * (1 - math.exp(-3.6)) ** 0.4,
                                                            rel=2e-3)
    assert q <= 285.0 * 450.0
    for law in (axial, shear):
        E, curve = ef.block_material(law)
        force, slip = law[2]
        tau = curve[1][0] / math.sqrt(3)
        gamma = tau / (E / 2) + math.sqrt(3) * curve[1][1]
        assert tau * ef.BLOCK**2 == pytest.approx(force)
        assert gamma * ef.BLOCK == pytest.approx(slip)


def test_mesh(wall):
    st, _, m = wall
    a = m.anchorage
    p = a.conn.plate
    assert (m.partners > 0).all()  # every node of the weld has the plate in front
    assert sum(area for *_, area in a.contacts) == pytest.approx(p.width * p.height, rel=1e-6)
    for x, y, _ in a.contacts:
        assert np.allclose(m.nodes[x - 1], m.nodes[y - 1], atol=1e-3)
    for patches, count in ((a.plate_patches, 27), (a.head_patches, 9), (a.root_patches, 18)):
        assert [len(q) for q in patches] == [count] * len(p.studs)
    # volumes: the plate, and the concrete with its pocket
    def volume(cells):
        c = m.nodes[cells - 1]
        return float(np.prod(c.max(axis=1) - c.min(axis=1), axis=1).sum())

    assert volume(m.support) == pytest.approx(p.width * p.height * p.thickness, rel=1e-6)
    ids = np.unique(a.concrete)
    box = m.nodes[ids - 1]
    whole = float(np.prod(box.max(axis=0) - box.min(axis=0)))
    assert volume(a.concrete) == pytest.approx(whole - volume(m.support), rel=1e-6)
    assert -box[:, 0].min() == pytest.approx(a.conn.member.thickness)


def test_a_free_edge_is_not_fixed():
    data = ep.new_connection("PE-1", "embedded_wall")
    data["member"]["bottom"] = "14 in"
    st, _ = solvable(data)
    m = sf.build_model(st, fast=True)
    z = m.nodes[np.unique(m.anchorage.concrete) - 1, 2]
    fixed = m.nodes[m.support_ends - 1, 2]
    middle = fixed[(fixed > z.min() + 1.0) & (fixed < z.max() - 1.0)]
    assert len(middle)  # the lateral faces hold the wall
    y = m.nodes[m.support_ends - 1, 1]
    bottom = np.abs(fixed - z.min()) < 1e-3
    assert set(np.round(y[bottom], 3)) == {round(y.min(), 3), round(y.max(), 3)}


def test_the_plate_goes_to_the_worst_corner():
    data = ep.new_connection("PE-1", "embedded_column")
    st, _ = solvable(data)
    conn = st.anchorage
    assert abs(conn.tab_x) == pytest.approx(INCH) and abs(conn.tab_y) == pytest.approx(INCH)
    assert conn.tolerance_x == conn.tolerance_y == 0.0
    e = conn.member.edges
    assert e.left + e.right == pytest.approx(20 * INCH)
    assert e.left - conn.tab_x * -1 != e.right  # the plate moved, the column did not
    data["cases"] = [{"name": "W", "type": "W", "V": "-10 kip"}]
    combos = ep.combinations(data, US)
    assert all(c.V >= 0 for c in ep.fem_combinations(combos))


def test_deck(wall, tmp_path):
    _, combo, m = wall
    path = sf.write_inp(tmp_path / "a.inp", m, sf.FemLoads(combo.name, combo.V))
    text = path.read_text()
    n = len(m.anchorage.stud_yz)
    for word in ("ELSET=CONCRETE", "ELSET=STUDAXIAL", "ELSET=STUDSHEAR", "ELSET=PRESS1",
                 f"NSET=STUDH{n},", "NSET=STUDREF"):
        assert word in text, word


def test_checks_with_the_forces_of_the_model(wall):
    _, _, m = wall
    a = m.anchorage
    n = len(a.stud_yz)
    res = ef.AnchorResult([0.0, 0.0, 5e3, 5e3, 20e3, 20e3], [(0.0, -16e3)] * n, 50e3, 15e3,
                          (0.0, -90.0))
    found = {r.id: r for r in ef.anchor_checks(a, res, "LRFD-2")}
    assert found["embedded_plate.fem.interaction"].ratio > 0.2
    # 50 kN on 15 000 mm², 4 ksi: 0.65 (0.85 f'c A)
    assert found["embedded_plate.fem.bearing"].ratio == pytest.approx(
        50e3 / (0.65 * 0.85 * 27.579 * 15e3), rel=1e-3)
    default = ea.advice_for("nothing")
    for r in found.values():
        assert check_title(r).startswith("FEM: ") and "check." not in check_title(r), r.id
        assert ea.advice_for(r.id) != default, r.id
    # without φ the anchorage has more left, and doubling the forces doubles the ratio
    q = ef.nominal_ratio(a, res)
    assert 0 < q < found["embedded_plate.fem.interaction"].ratio
    double = ef.AnchorResult([2 * t for t in res.tension],
                             [(2 * x, 2 * y) for x, y in res.shear], 0.0, 0.0, (0.0, 0.0))
    assert ef.nominal_ratio(a, double) == pytest.approx(2 * q, rel=1e-6)



def test_seismic_forces_of_the_studs():
    """§17.10 with the forces of the model: amplified in proportion, and 0.75 in the concrete."""
    data = ep.new_connection("PE-1", "embedded_wall")
    data["seismic"].update(use=True, option="yield")
    data["cases"].append({"name": "E", "type": "E", "V": "6 kip"})
    data["combinations"].update(SDS=1.0, rho=1.0)
    model, combos = ep.build(data, US), ep.combinations(data, US)
    solved = ep.fem_combinations(combos)
    c = next(c for c in solved if c.demand and c.factors["E"] > 0 and "L" in c.factors)
    grown = next(g for g in combos if g.base == c.name)
    st = ep.fem_model(model, combos)
    q = st.anchor_demands[c.name]
    assert q.push == pytest.approx(grown.V / c.V) and q.pull == pytest.approx(q.push, rel=0.02)
    assert q.reduced and not q.ductile
    m = sf.build_model(st, fast=True)
    n = len(m.anchorage.stud_yz)
    res = ef.AnchorResult([4e3] * n, [(0.0, -c.V / n)] * n, 0.0, 0.0, (0.0, 0.0))
    # the caller names the checks "LRFD-5 · FEM"
    found = {r.id: r for r in ef.anchor_checks(m.anchorage, res, f"{c.name} · FEM")}
    plain = {r.id: r for r in ef.anchor_checks(m.anchorage, res, "otra")}
    cone, steel = "embedded_plate.fem.concrete_breakout_tension", "embedded_plate.fem.steel_shear"
    assert found[cone].ratio == pytest.approx(plain[cone].ratio * q.pull / 0.75)
    assert found[steel].ratio == pytest.approx(plain[steel].ratio * q.push)
    data["seismic"]["option"] = "ductile"
    data["combinations"].update(omega0=2.5)
    combos = ep.combinations(data, US)
    st = ep.fem_model(model, combos)
    q = next(q for name, q in st.anchor_demands.items() if "Ω0" in name and "+E" in name)
    assert q.ductile and q.reduced and q.pull < 1 and q.push == 1.0
    m.anchorage.demands = {"x": q}
    found = {r.id for r in ef.anchor_checks(m.anchorage, res, "x")}
    assert "embedded_plate.fem.ductile_steel" in found
    assert "embedded_plate.fem.stretch_length" not in found


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")
def test_solution_in_equilibrium(wall, tmp_path):
    st, combo, m = wall
    side = sf.solve_combination(st, combo, tmp_path, fast=True, threads=2)[0]
    r, a = side.results, side.results.anchorage
    assert r.converged
    assert r.V == pytest.approx(combo.V, rel=1e-3)
    assert -sum(v for _, v in a.shear) == pytest.approx(combo.V, rel=1e-3)
    assert sum(a.tension) == pytest.approx(a.compression, rel=0.01)
    # moment at the back of the plate: that of the weld plus the shear times the thickness
    conn = side.model.anchorage.conn
    back = r.M + combo.V * conn.plate.thickness
    M = sum(t * y for t, (_, y) in zip(a.tension, conn.plate.studs, strict=True))
    M -= a.compression * a.centre[1]
    at_tab = combo.V * 0.0 + back
    assert M == pytest.approx(at_tab - r.N * conn.tab_y, rel=0.03)
    assert all(c.ratio < 1 for c in side.checks), [(c.id, c.ratio) for c in side.checks]

    data = ep.new_connection("PE-1", "embedded_wall")
    results = ep.run(data, US)
    next(q for q in results.combos if q.combo.name == combo.name).fem = [side]
    assert results.ok
    html = ep.report_html(data, results, US, {})
    assert "Pernos de cabeza en el modelo CalculiX" in html
