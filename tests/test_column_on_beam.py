# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Column supported on a beam: project data, OpenConex engine and report."""

import json
import math
from pathlib import Path

import pytest

from openfemconex import column_on_beam_project as cp
from openfemconex.column_on_beam_advice import (
    installation_notes,
    limitations,
    recommendations,
)
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.report import check_title
from openfemconex.units import display_units

SI = display_units("SI_kN_m")
US = display_units("US")
EXAMPLE = Path(__file__).parents[1] / "examples" / "columna_sobre_viga.ocnx"


@pytest.mark.parametrize("kind", list(cp.KINDS))
def test_every_template_builds_runs_and_passes(kind):
    data = cp.new_connection("x", kind)
    assert data["configuration"] == cp.KINDS[kind]
    assert cp.kind_of(data) == kind
    conn = cp.build(data, SI)
    short = cp.CONFIGURATIONS[cp.KINDS[kind]][0]
    assert conn.configuration == short or (short == "A-3" and conn.plate is None)
    res = cp.run(data, SI)
    assert res.ok, [(c.id, c.ratio) for c in res.all_checks() if c.status.value == "ng"]
    assert res.detailing and all(c.combo == DETAIL_COMBO for c in res.detailing)
    ids = {c.id for c in res.combos[0].checks}
    other = ("column_on_beam.chord_interaction" if kind == "column_on_beam_hss"
             else "column_on_beam.beam_torsion")
    assert {"column_on_beam.column_weld", other} <= ids
    assert cp.summary(data)


def test_data_maps_to_the_engine():
    data = cp.new_connection("x", "column_on_beam_stiffened")
    data["orientation"] = "across"
    data["eccentricity"] = "20 mm"
    data["milled"] = True
    data["bolts"]["slip_critical"] = True
    conn = cp.build(data, SI)
    assert not conn.column.web_along_beam
    assert conn.eccentricity == pytest.approx(20.0)
    assert conn.milled
    assert conn.bolts.slip_critical and conn.bolts.pretension > 100e3  # 3/4 in A325
    assert conn.stiffeners.pairs == 2
    assert conn.beam.unbraced_length == pytest.approx(3048.0)
    assert conn.beam.torsion_span == pytest.approx(6096.0)
    ids = {c.id for c in cp.run(data, SI).combos[0].checks}
    assert "column_on_beam.bolt_slip" in ids
    data["beam_side"]["flanges_braced"] = True
    assert cp.build(data, SI).beam.unbraced_length is None


def test_beam_moment_reaches_sidesway_buckling():
    data = cp.new_connection("x", "column_on_beam_bolted")
    data["beam_side"]["unbraced_length"] = "15 ft"  # (h/t_w)/(l/b_f) < 2.3: §J10.4 applies
    data["cases"] = [{"name": "D", "type": "D", "N": "-200 kN", "Mb": "0 kN·m"}]
    low = {c.id: c for c in cp.run(data, SI).combos[0].checks}
    data["cases"][0]["Mb"] = "400 kN·m"  # 1.4 × 400 > M_y: C_r halves
    high = {c.id: c for c in cp.run(data, SI).combos[0].checks}
    key = "column_on_beam.web_sidesway_buckling"
    assert low[key].applicable and high[key].applicable
    assert high[key].capacity == pytest.approx(low[key].capacity / 2, rel=1e-6)


def test_lower_column_has_its_own_forces_only_when_asked():
    data = cp.new_connection("x", "column_on_beam_through")
    data["cases"] = [{"name": "D", "type": "D", "N": "-300 kN", "Ni": "-600 kN"}]
    same = {c.id: c for c in cp.run(data, SI).combos[0].checks}
    data["lower_forces"] = True
    own = {c.id: c for c in cp.run(data, SI).combos[0].checks}
    key = "column_on_beam.lower.column_weld"
    assert same[key].demand == pytest.approx(same["column_on_beam.column_weld"].demand)
    assert own[key].demand == pytest.approx(2 * same[key].demand, rel=1e-6)
    title = check_title(own[key])
    assert title.startswith("Columna inferior")
    assert title != check_title(own["column_on_beam.column_weld"])


def test_bad_data_says_what_to_fix():
    data = cp.new_connection("x", "column_on_beam_bolted")
    data["bolts"]["pitch"] = "6 in"
    with pytest.raises(ValueError, match="fuera de la columna"):
        cp.build(data, SI)
    data = cp.new_connection("x", "column_on_beam_bolted")
    data["plate"]["width"] = "8 in"
    with pytest.raises(ValueError, match="no cabe en la placa"):
        cp.build(data, SI)
    data = cp.new_connection("x", "column_on_beam_bolted")
    data["beam"] = "HSS8X8X1/2"
    with pytest.raises(ValueError, match="viga debe ser un perfil W"):
        cp.build(data, SI)
    data["beam"] = "W18X50"
    data["column"] = "L4X4X1/2"
    with pytest.raises(ValueError, match="columna debe ser"):
        cp.build(data, SI)


def test_torsion_without_restraints_fails_and_counts():
    """Marcel's rule: every check counts in the verdict, beam torsion included."""
    data = cp.new_connection("x", "column_on_beam_bolted")
    data["beam_side"]["torsion_span"] = ""
    data["cases"] = [{"name": "D", "type": "D", "N": "-100 kN", "Mx": "5 kN·m"}]
    res = cp.run(data, SI)
    assert not res.ok
    bad = {c.id for c in res.all_checks() if c.status.value == "ng"}
    assert bad == {"column_on_beam.beam_torsion"}
    advice = recommendations(res.all_checks())
    assert advice and "torsión" in advice[0][1][0]


def test_bad_layout_is_an_error_with_advice():
    data = cp.new_connection("x", "column_on_beam_bolted")
    data["bolts"]["gage"] = "1 3/4 in"
    res = cp.run(data, SI)
    assert not res.ok
    bad = {c.id for c in res.detailing if c.status.value == "ng"}
    assert "column_on_beam.beam_flange_gage" in bad
    assert recommendations(res.all_checks())


def test_advice_notes_and_limitations():
    for kind in cp.KINDS:
        data = cp.new_connection("x", kind)
        conn = cp.build(data, SI)
        assert installation_notes(data, conn)
        assert any("ASCE 7" in t for t in limitations(data, conn))


def test_report_html_and_docx(tmp_path):
    data = cp.new_connection("CV-9", "column_on_beam_through")
    data["lower_forces"] = True
    res = cp.run(data, SI)
    html = cp.report_html(data, res, SI, {"name": "P"}, figures="esquemas")
    assert "Reporte de verificación · CV-9" in html
    assert "Disposición de pernos" in html
    assert "esquemas/cv_configuraciones.png" in html
    assert "Columna inferior" in html and "Ni" in html
    path = cp.report_docx(tmp_path / "r.docx", tmp_path, data, res, SI, {"name": "P"})
    assert Path(path).exists()


def test_us_units():
    data = cp.new_connection("x", "column_on_beam_bolted")
    assert cp.run(data, US).ok


def test_example_has_the_five_configurations():
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    conns = data["openfemconex"]["connections"]
    assert {c["configuration"] for c in conns} == set(cp.CONFIGURATIONS)
    assert any(cp.is_tilted(c) for c in conns)  # CV-5, inclined
    for c in conns:
        assert cp.run(c, SI).ok, c["name"]


# -- inclined column --------------------------------------------------------------------
def tilted(tx: float, ty: float = 0.0, kind: str = "column_on_beam_bolted",
           cases: list | None = None) -> dict:
    data = cp.new_connection("x", kind)
    data.update(tilt_x=tx, tilt_y=ty)
    if "plate" in data:
        data["plate"]["length"] = "18 in"
    if cases is not None:
        data["cases"] = cases
        data["combinations"] = {"methods": ["LRFD"]}
    return data


def test_inclined_column_stretches_its_footprint_and_skews_the_weld():
    import math

    vertical = cp.build(tilted(0.0), SI)
    conn = cp.build(tilted(20.0), SI)
    assert isinstance(conn, cp.TiltedColumnOnBeam) and not isinstance(
        vertical, cp.TiltedColumnOnBeam)
    c = math.cos(math.radians(20.0))
    assert conn.column.length == pytest.approx(vertical.column.length / c)
    assert conn.column.width == pytest.approx(vertical.column.width)
    assert conn.weld_dihedral == pytest.approx(70.0)
    # a W has fillets on both faces: the mean throat w [cos 35° + sin 35°] / 2
    w = vertical.weld.size
    te = w * (math.cos(math.radians(35)) + math.sin(math.radians(35))) / 2
    assert conn.weld.size == pytest.approx(te * math.sqrt(2))
    # an HSS welded from outside: the smaller, w sin 35°
    hss = cp.build(tilted(20.0, kind="column_on_beam_welded"), SI)
    w = cp.build(tilted(0.0, kind="column_on_beam_welded"), SI).weld.size
    assert hss.weld.size == pytest.approx(w * math.sin(math.radians(35)) * math.sqrt(2))
    assert "inclinada 20° / 0°" in cp.summary(tilted(20.0))


def test_inclined_column_forces_are_projected_on_the_beam_axes():
    import math

    data = tilted(20.0, cases=[{"name": "D", "type": "D", "N": "-300 kN"}])
    conn = cp.build(data, SI)
    combo = cp.combinations(data, SI)[0]
    f = cp.beam_axes(conn, combo.forces())
    N = combo.values["N"]
    assert f.N == pytest.approx(N * math.cos(math.radians(20)))
    assert f.Vx == pytest.approx(N * math.sin(math.radians(20)))
    assert f.My == pytest.approx(0.0, abs=1e-6)
    checks = {c.id: c for c in cp.check(conn, combo)}
    # the horizontal component reaches the bolts in shear
    assert checks["column_on_beam.bolt_shear"].demand == pytest.approx(abs(f.Vx) / 4)
    steps = [s.symbol for s in checks["column_on_beam.column_weld"].steps]
    assert steps[:3] == [r"\psi", "t_e", "w_{eq}"]
    html = cp.report_html(data, cp.run(data, SI), SI, {})
    assert "Columna inclinada" in html


def test_inclined_column_limits():
    with pytest.raises(ValueError, match="30°"):
        cp.build(tilted(35.0), SI)
    # a round tube leaning both ways meets the plate at less than 60°
    with pytest.raises(ValueError, match="diedro"):
        cp.build({**tilted(25.0, 25.0), "column": "HSS8.625X0.375"}, SI)
    with pytest.raises(ValueError, match="A-4"):
        cp.build(tilted(10.0, kind="column_on_beam_through"), SI)
    with pytest.raises(ValueError, match="no válida"):
        cp.build({**tilted(0.0), "tilt_x": "abc"}, SI)


# -- B-1: HSS beam ----------------------------------------------------------------------
def hss(**kw) -> dict:
    data = cp.new_connection("x", "column_on_beam_hss")
    data.update(kw)
    return data


def test_hss_beam_builds_the_engine_model():
    from openconex.connections.column_on_beam.hss_beam import ColumnOnHSSBeam

    conn = cp.build(hss(), SI)
    assert isinstance(conn, ColumnOnHSSBeam) and conn.plate is None
    assert conn.beam.shape.name == "HSS12X8X1/2" and conn.footprint()[0] < conn.beam.B
    plated = cp.build(hss(hss_plate=True, column="W8X31"), SI)
    assert plated.plate is not None and plated.plate.weld_size > 0
    res = cp.run(hss(hss_plate=True, column="W8X31"), SI)
    ids = {c.id for c in res.combos[0].checks}
    assert {"column_on_beam.plate_weld", "column_on_beam.plate_overhang",
            "column_on_beam.chord_sidewall_yielding"} <= ids
    assert {c.id for c in res.detailing} == {"column_on_beam.hss_applicability"}


def test_hss_beam_bad_data():
    with pytest.raises(ValueError, match="HSS rectangular"):
        cp.build(hss(beam="W18X50"), SI)
    with pytest.raises(ValueError, match="HSS rectangular"):
        cp.build(hss(beam="HSS10.000X0.500"), SI)
    with pytest.raises(ValueError, match="excentricidad"):
        cp.build(hss(eccentricity="2 in"), SI)
    with pytest.raises(ValueError, match="no cabe"):
        cp.build(hss(hss_plate=True, column="W10X49",
                     plate={"length": "8 in", "width": "8 in", "thickness": "1 in",
                            "weld_size": "5/16 in"}), SI)


def test_hss_beam_axial_force_enters_qf():
    base = cp.run(hss(), SI).combos[-1].checks
    data = hss()
    for c in data["cases"]:
        c["Mb"] = "160 kN·m"
        c["Nb"] = "-300 kN"
    loaded = cp.run(data, SI).combos[-1].checks

    def cap(checks):
        return next(c.capacity for c in checks if c.id == "column_on_beam.chord_plastification")

    assert cap(loaded) < cap(base)


def test_hss_beam_inclined_column():
    conn = cp.build(hss(tilt_x=20.0), SI)
    assert isinstance(conn, cp.TiltedColumnOnHSSBeam)
    assert conn.branch_sin == pytest.approx(math.cos(math.radians(20.0)), rel=1e-6)
    assert conn.column.length > conn.true_column.length
    res = cp.run(hss(tilt_x=20.0), SI)
    weld = next(c for c in res.combos[0].checks if c.id == "column_on_beam.column_weld")
    assert any(s.symbol == r"\psi" for s in weld.steps)


def test_hss_beam_report_and_advice(tmp_path):
    from openfemconex.column_on_beam_advice import installation_notes, limitations

    data = hss(hss_plate=True, column="W8X31")
    res = cp.run(data, SI)
    html = cp.report_html(data, res, SI, {"name": "P"}, figures="esquemas")
    assert "B-1" in html and "Placa de apoyo" in html and "cv_viga_hss.png" in html
    conn = cp.build(data, SI)
    assert any("tubo" in n for n in installation_notes(data, conn))
    assert any("C-K1.1" in n for n in limitations(data, conn))
    path = cp.report_docx(tmp_path / "r.docx", tmp_path, data, res, SI, {})
    assert path.exists()
