# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a W-shape brace: the parts on its web and on its flanges."""

import copy
import math
import shutil

import numpy as np
import pytest
from openconex.connections.bracing.wbrace import claw_angle, flange_share
from openconex.core.loads import Method
from openconex.units import UnitSystem

from openfemconex import ar_fem, ar_mesh, ar_w_mesh, bracing_w
from openfemconex import bracing_project as bp
from openfemconex.holes import hole_diameter
from openfemconex.mesh import MeshError

UNITS = UnitSystem()
IN, KIP = 25.4, 4448.222
ANGLES = {"w_part": "angles", "w_section": "L3X3X1/2", "w_gage": "3 1/2 in"}
WELDED = {"w_joint": "weld", "w_plates": True, "w_section": "L4X3X1/2", "w_flange_gage": "1 3/4 in"}
PLATES = {"w_plates": True, "plate_thickness": "1/2 in", "plate_width": "7 in",
          "plate_beyond": "12 in", "plate_weld": "5/16 in"}
CASES = {
    "tees": ("w_web", {}), "angles": ("w_web", ANGLES),
    "welded tees": ("w_web", {"w_joint": "weld"}),
    "claws": ("w_flanges", {}), "claws, web plates": ("w_flanges", {"w_plates": True}),
    "welded claws": ("w_flanges", WELDED), "reinforced": ("w_flanges", PLATES),
}
needs_ccx = pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")


def joint(name):
    kind, changes = CASES[name]
    data = bp.new_connection("AR-1", "bracing_plates")
    data["lower"]["use"] = False
    data["upper"].update(copy.deepcopy(bracing_w.DEFAULTS[kind]), kind=kind, **changes)
    return bp.build(data, UNITS)


def volumes(nodes, cells):
    x = nodes[cells - 1]
    s = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                  [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]]) / 8.0
    return 8.0 * np.linalg.det(np.einsum("na,enb->eab", s, x))


@pytest.fixture(scope="module", params=CASES)
def model(request):
    conn = joint(request.param)
    return request.param, conn, ar_mesh.build_model(conn, fast=True)


def test_volume_of_every_part(model):
    name, conn, m = model
    brace = conn.upper.brace
    end, sec = brace.w_end, brace.section

    def holes(group: str) -> float:
        """Area of the holes of the bolts of a group."""
        return sum(math.pi / 4 * hole_diameter(b.d)**2 for b in m.bolts
                   if b.group == f"upper.{group}")

    for part in m.parts:
        v = volumes(m.nodes, part.cells)
        assert (v > 0).all(), part.name
        if part.kind == "web_part":
            s0, s1 = ar_w_mesh.part_ends(brace, end.web)
            # the catalogue has the fillets of the root, and the rounded toes of the angles
            assert v.sum() == pytest.approx(
                end.web.section.area * (s1 - s0) - end.web.section.t / 2 * (
                    holes("part_gusset") + holes("part_brace")), rel=0.03)
        elif part.kind == "claw":
            s0, s1 = ar_w_mesh.part_ends(brace, end.flanges)
            assert v.sum() == pytest.approx(
                claw_angle(end.flanges).area * (s1 - s0) - claw_angle(end.flanges).t / 4 * (
                    holes("claw_gusset") + holes("claw_brace")), rel=0.03)
        elif part.name == "upper.brace":
            assert v.sum() == pytest.approx(
                sec.area * m.brace_lengths["upper"] - sec.tw * holes("part_brace") / 2
                - sec.t * holes("claw_brace"), rel=0.03)
        elif part.name.endswith("brace.plates"):
            r = brace.plates
            length = brace.reduced_section + r.beyond - brace.section_end
            assert v.sum() == pytest.approx(r.thickness * (
                2 * r.width * length - holes("claw_brace")), rel=0.02)
            others = np.unique(m.part("upper.brace").cells)
            assert np.isin(part.cells, others).any()
    assert sum(p.kind == "claw" for p in m.parts) == (4 if end.flanges else 0)
    assert sum(p.kind == "web_part" for p in m.parts) == (2 if end.web else 0)


def test_bolts_and_fillets(model):
    name, conn, m = model
    end = conn.upper.brace.w_end
    count = {}
    for b in m.bolts:
        count[b.group] = count.get(b.group, 0) + 1
    if end.web is not None:
        g = end.web.gusset
        assert count["upper.part_gusset"] == 2 * g.rows * g.lines
    if end.flanges is not None:
        assert count["upper.claw_gusset"] == 4 * end.flanges.gusset.rows
    welds = {w.group: [] for w in m.welds}
    for w in m.welds:
        welds[w.group].append(w)
    assert ("upper.part_weld" in welds) == (name in ("welded tees", "welded claws"))
    if name == "welded claws":
        assert "upper.claw_brace" not in count and "upper.part_brace" not in count
        # heel and toe of four angles
        assert len(welds["upper.claw_weld"]) == 8
        for w in welds["upper.claw_weld"]:
            assert w.lengths.sum() == pytest.approx(end.flanges.brace.length)
    if name == "claws":
        assert count["upper.claw_brace"] == 4 * end.flanges.brace.rows


def test_auxiliary_points_follow_a_linear_field(model):
    _, _, m = model
    for node, terms in m.equations:
        w = np.array([a for _, a in terms])
        x = m.nodes[[i - 1 for i, _ in terms]]
        assert w.sum() == pytest.approx(1.0, abs=1e-6)
        assert np.abs(w @ x - m.nodes[node - 1])[[0, 2]].max() < 0.05


def test_bolts_of_a_flange_work_in_their_own_axes(tmp_path):
    conn = joint("claws")
    m = ar_mesh.build_model(conn, fast=True)
    ex, ez = m.brace_axes["upper"]
    b = next(b for b in m.bolts if b.group == "upper.claw_brace")
    along, across, out = b.directions
    assert along == pytest.approx([ex, 0, ez])
    assert abs(out @ along) < 1e-12 and np.linalg.norm(out) == pytest.approx(1.0)
    # slip along the brace: shear; separation from the flange: only the axial spring
    k = m.bolts.index(b)
    force, slip, tension = ar_fem.plane_forces({b.a: 2.0 * along}, m, None)[k]
    assert slip == pytest.approx(2.0) and tension == pytest.approx(0.0, abs=1e-6)
    assert force / np.linalg.norm(force) == pytest.approx(along)
    force, slip, tension = ar_fem.plane_forces({b.a: 0.01 * out}, m, None)[k]
    assert slip == pytest.approx(0.0, abs=1e-9)
    assert tension == pytest.approx(0.01 * b.k_axial)
    # the contact of the flange is along the same direction
    normals = {c[2] for c in m.contacts if isinstance(c[2], tuple)}
    assert any(np.allclose(n, out) for n in normals) and len(normals) == 2
    combo = bp.Combination("U", Method.LRFD, {"P1": 100e3})
    path = ar_fem.write_inp(tmp_path / "m.inp", m, combo.forces(), conn.ec)
    num = ar_fem.numbering(m)
    first, second = ar_fem._axial_nodes(m, num, k)
    assert first >= num.blocks + 8 * len(m.bolts)
    assert f", {first}, {second}\n" in path.read_text()


def test_angles_wider_than_the_flange_cannot_be_welded():
    data = bp.new_connection("AR-1", "bracing_plates")
    data["lower"]["use"] = False
    data["upper"].update(copy.deepcopy(bracing_w.DEFAULTS["w_flanges"]), kind="w_flanges",
                         w_joint="weld", w_section="L6X6X1/2")
    with pytest.raises(MeshError, match="sobresalen"):
        ar_mesh.build_model(bp.build(data, UNITS), fast=True)


@pytest.mark.ccx
@needs_ccx
@pytest.mark.parametrize("name, P", [("tees", 60 * KIP), ("claws, web plates", -60 * KIP),
                                     ("welded claws", 60 * KIP)])
def test_the_parts_carry_the_brace(tmp_path, name, P):
    conn = joint(name)
    combo = bp.Combination("U", Method.LRFD, {"P1": P, "V": 50e3})
    side = ar_fem.solve_combination(conn, combo, tmp_path, fast=True, threads=1)[0]
    res = side.results
    assert res.converged
    angle = math.radians(conn.upper.brace.angle)
    e = res.interfaces["upper"]
    assert e["Hb"] + e["Hc"] == pytest.approx(P * math.cos(angle), rel=0.02)
    assert e["Vb"] + e["Vc"] == pytest.approx(P * math.sin(angle), rel=0.02)

    def total(group):
        return sum(f for f, _, _ in res.bolts.get(group, []))

    web, flanges = total("upper.part_gusset"), total("upper.claw_gusset")
    assert web + flanges == pytest.approx(abs(P), rel=0.03)
    if name == "claws, web plates":
        assert total("upper.part_brace") == pytest.approx(web, rel=0.05)
        assert total("upper.claw_brace") == pytest.approx(flanges, rel=0.05)
        # by stiffness, close to the sharing by areas of the formulas
        assert flanges / abs(P) == pytest.approx(flange_share(conn.upper.brace), abs=0.1)
    assert max(res.peeq.values()) < 0.01
