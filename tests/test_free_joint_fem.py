# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Free joints solved with CalculiX: equilibrium, the shear tab of the catalogue and a test."""

import shutil

import numpy as np
import pytest
from openconex.core.shapes import aisc_shapes

from openfemconex.free_joint import Bolts, Forces, FreeJoint, Member, Plate, Weld, resolve
from openfemconex.free_joint import fem as free_fem
from openfemconex.free_joint.fem import Drive, solve
from openfemconex.free_joint.mesh import build
from openfemconex.free_joint.pieces import Joint3D, Resolved, _Resolver
from openfemconex.model import Steel
from test_free_joint import INCH, shear_tab

pytestmark = [pytest.mark.ccx,
              pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")]
KIP = 4448.2216


def shape_of(label):
    return aisc_shapes().get(label).to_ishape()


def test_shear_tab_by_pieces(tmp_path):
    """CS-1 of the examples with its reaction at the bolts, whose moment there is zero: each
    bolt takes a quarter, as in ``shear_tab_fem`` (54.6 to 55.9 kN)."""
    V, line = 49.6 * KIP, shape_of("W14X90").d / 2 + 3 * INCH
    m, r = solve(shear_tab(), [Forces("viga", Vz=-V, position=line)], tmp_path, size=25.0)
    assert r.converged
    assert [v for v, _ in r.bolts["pernos"]] == pytest.approx([V / 4] * 4, rel=0.03)
    welds = [w for w in r.welds if w.group == "soldadura"]
    assert len(welds) == 2
    # force of the column on the plate: the reaction, with its moment at the face
    total = sum(w.forces.sum(axis=0) for w in welds)
    assert total == pytest.approx([0.0, 0.0, V], abs=0.01 * V)
    z = [5.75 * INCH - w.station for w in welds]
    couple = abs(sum((w.forces[:, 0] * h).sum() for w, h in zip(welds, z, strict=True)))
    assert couple == pytest.approx(V * 3 * INCH, rel=0.05)
    assert 0 < max(w.ratios.max() for w in welds) < 1.6
    assert 0 < max(r.strain.values()) < 0.01


def t_stubs() -> Resolved:
    """Specimen WT1 of Girão Coelho, Bijlaard, Gresnigt and Simões da Silva (2004), J. Constr.
    Steel Res. 60: two T-stubs of 10 mm plates welded with 5 mm throats, 90 mm long, joined by
    four M12 bolts at 90 x 50 mm."""
    H, t = 100.0, 10.0
    members = [Member("arriba", "W8X21", slope=90, length=H, carries=("N",)),
               Member("abajo", "W8X21", slope=-90, length=H, supported=True)]
    operations = []
    for n, s in (("1", 1), ("2", -1)):
        z0, z1 = sorted((s * t, s * H))
        operations += [
            Plate(f"ala{n}", t, ((-75, -45), (75, -45), (75, 45), (-75, 45)),
                  origin=(0, 0, s * t / 2), v=(0, 1, 0), grade="ASTM A36"),
            Plate(f"alma{n}", t, ((-45, z0), (45, z0), (45, z1), (-45, z1)), u=(0, 1, 0),
                  grade="ASTM A992"),
            Weld(f"s{n}", f"alma{n}", f"ala{n}", 5 * 2**0.5)]
    operations.append(Bolts("pernos", ("ala2", "ala1"),
                            tuple((x, y) for x in (-45, 45) for y in (-25, 25)), 12.0,
                            hole=14.0, v=(0, 1, 0)))
    joint = FreeJoint("WT1", members, operations)
    r = _Resolver(joint)
    for op in operations:
        getattr(r, type(op).__name__)(op)
    pieces = {k: p for k, p in r.pieces.items() if "." not in k}  # the webs are the members
    pieces["alma1"].member, pieces["alma2"].member = "arriba", "abajo"
    ends = [Joint3D(name, 1, np.array([0, 0, s * H])) for name, s in (("arriba", 1), ("abajo", -1))]
    return Resolved(joint, pieces, r.edges, r.bolts, ends)


def test_tested_t_stub(tmp_path, monkeypatch):
    """Eight equal tests: initial stiffness of 96 to 147 kN/mm; at 1.5 mm they had passed their
    knee, at 115 to 155 kN. The model has the static yield stress and no strain rate. The same T of
    solids, with its fillets and its bolts, starts at 154 kN/mm."""
    steels = {"ASTM A36": Steel(340.1, 480.5), "ASTM A992": Steel(391.5, 493.8)}
    monkeypatch.setattr(free_fem, "steel_of", lambda grade, *_: steels[grade])
    source = t_stubs()
    m, r = solve(source.joint, [], tmp_path, mesh=build(source, 10.0), method=None,
                 drive=Drive("arriba", "N", 1.5), initial=0.05, largest=0.2)
    assert r.converged
    d, F = np.array(r.curve).T
    assert F[1] / d[1] / 1000 == pytest.approx(154, rel=0.05)
    assert F[-1] / 1000 == pytest.approx(114, rel=0.03)  # 0.9 of the mean of the knees
    # prying: the bolts take more than the load
    tension = [T for _, T in r.bolts["pernos"]]
    assert 1.3 < sum(tension) / F[-1] < 2.0
    assert max(tension) < 1.02 * m.planes[0].bolt.Fnt * m.planes[0].bolt.area


def test_the_deck_refuses_a_drive_that_the_member_does_not_carry(tmp_path):
    from openfemconex.free_joint import JointError
    from openfemconex.free_joint.fem import write_inp

    m = build(resolve(shear_tab()), 25.0)
    with pytest.raises(JointError, match="Mz"):
        write_inp(tmp_path / "x.inp", m, [], drive=Drive("viga", "Mz", 0.01))
