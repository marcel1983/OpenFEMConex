# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Drawings: dimensions and quantities equal to the data, clean DXF files, all in English."""

import json
import math
from pathlib import Path

import ezdxf
import numpy as np
import pytest
import pyvista as pv

from openfemconex import i18n
from openfemconex.drawing import detail as dt
from openfemconex.drawing import export
from openfemconex.drawing.describe import DESCRIBERS
from openfemconex.drawing.sheet import Format
from openfemconex.drawing.solids import bodies, flat, shank
from openfemconex.drawing.views import project
from openfemconex.tb_scene import Part

EXAMPLES = Path(__file__).parents[1] / "examples"
MM, INCH = Format(), Format(True)
IN = 25.4


def load(name: str) -> dict:
    return json.loads((EXAMPLES / f"{name}.ocnx").read_text(encoding="utf-8"))


def drawable() -> list[tuple[str, int]]:
    out = []
    for path in sorted(EXAMPLES.glob("*.ocnx")):
        data = load(path.stem)
        out += [(path.stem, i) for i in export.indexes(data) if export.can_draw(data, i)]
    return out


def texts(doc) -> list[str]:
    """Texts of the sheets and the model, with those of the dimensions."""
    out = []
    for layout in doc.layouts:
        out += [t.dxf.text for t in layout.query("TEXT")]
        out += [t.text for t in layout.query("MTEXT")]
        for d in layout.query("DIMENSION"):
            block = d.get_geometry_block()
            out += [t.text if t.dxftype() == "MTEXT" else t.dxf.text
                    for t in block.query("TEXT MTEXT")]
    return out


# ------------------------------------------------------------------ geometry
def box(x0, x1, y0, y1, z0, z1, name="placa"):
    return Part(pv.Box(bounds=(x0, x1, y0, y1, z0, z1)), "", 1.0, name)


def test_a_box_is_a_plate_and_a_cylinder_a_bolt():
    f = flat(bodies([box(0, 12, 0, 300, 0, 200)])[0])
    assert f.thickness == pytest.approx(12)
    assert sorted(f.size) == pytest.approx([200, 300])
    rod = pv.Cylinder(center=(6, 40, 50), direction=(1, 0, 0), radius=10, height=60,
                      resolution=24)
    s = shank(bodies([Part(rod, "", 1.0, "pernos")])[0])
    assert s.diameter == pytest.approx(20, rel=1e-3)
    assert abs(s.axis[0]) == pytest.approx(1)


def test_hidden_lines_are_not_drawn():
    """A plate behind another shows only where it sticks out."""
    items = bodies([box(0, 10, 0, 100, 0, 100, "cerca"), box(-20, -10, 20, 80, 50, 160, "lejos")])
    lines = project(items, (1, 0, 0)).lines()
    heights = [q[1] for seg in lines["lejos"].segments for q in seg]
    assert min(heights) == pytest.approx(100, abs=0.1)
    assert max(heights) == pytest.approx(160, abs=0.1)
    clear = project(items, (1, 0, 0), clear={"cerca"}).lines()
    assert min(q[1] for seg in clear["lejos"].segments for q in seg) == pytest.approx(50, abs=0.1)


@pytest.mark.parametrize("mm, metric, imperial", [
    (304.8, "304.8", '12"'), (19.05, "19.1", '3/4"'), (463.55, "463.6", '18 1/4"'),
    (50.0, "50", '1.969"')])
def test_lengths(mm, metric, imperial):
    assert MM.length(mm) == metric
    assert INCH.length(mm) == imperial


def test_equal_spaces_are_written_together_but_not_the_edges():
    line = [0, 40, 80, 120, 160, 200, 240]
    out = dt.chain(line, MM)
    assert [t for *_, t in out] == ["", "4 @ 40 = 160", ""]
    assert [(i, j) for i, j, _ in out] == [(0, 1), (1, 5), (5, 6)]


# ------------------------------------------------------------------ every example
@pytest.mark.parametrize("name, index", drawable())
def test_examples(name, index):
    """No errors in the file, the dimensions of each plate add up, and one hole for each
    bolt that crosses it."""
    data = load(name)
    detail = export.detail_of(data, index)
    doc = dt.document(detail, MM)
    assert not doc.audit().errors
    for sheet in doc.layouts:
        if sheet.name == "Model":
            continue
        width, height = sheet.dxf.paper_width, sheet.dxf.paper_height
        assert (width, height) == (420, 297)
        for v in sheet.query("VIEWPORT"):
            if v.dxf.id == 1:
                continue
            c, w, h = v.dxf.center, v.dxf.width, v.dxf.height
            assert 19 <= c.x - w / 2 and c.x + w / 2 <= 346, v
            assert 9 <= c.y - h / 2 and c.y + h / 2 <= 288, v
    items = bodies(detail.parts)
    pieces = dt.plates(detail, items)
    assert not [n for n, i in detail.items.items()
                if not i.member and n not in {p.name for p in pieces}]
    written = " ".join(texts(doc))
    for p in pieces:
        assert p.mark in written
        for w in p.shape.size:
            if not p.shape.round:
                assert MM.length(w) in written
    for bolts, grip, n in dt.grips(detail, items):
        assert n > 0
        assert grip > 0 or bolts.name == "anclas" or bolts.stud, (bolts, grip)


def test_every_type_with_a_drawing_has_an_example():
    seen = set()
    for name, index in drawable():
        seen.add("base_plate" if index < 0 else
                 load(name)["openfemconex"]["connections"][index]["type"])
    assert seen >= set(DESCRIBERS) | {"base_plate"}


# ------------------------------------------------------------------ against the data
def _block(example, kind, **where):
    data = load(example)
    for i, c in enumerate(data["openfemconex"]["connections"]):
        if c["type"] == kind and all(c.get(k) == v for k, v in where.items()):
            return data, i, c
    raise LookupError(kind)


def _length(text) -> float:
    number, unit = str(text).rsplit(" ", 1)
    value = sum(float(a) / float(b) if b else float(a) for a, _, b in
                (p.partition("/") for p in number.split()))
    return value * {"in": IN, "mm": 1.0}[unit]


def test_base_plate_against_its_data():
    data = load("llave_de_cortante")
    detail = export.detail_of(data, -1)
    bp = data["base_plate"]
    plate, lug = dt.plates(detail)
    assert sorted(plate.shape.size) == pytest.approx([14 * IN, 14 * IN], abs=0.01)
    assert plate.shape.thickness == pytest.approx(1.5 * IN, abs=0.01)
    f, half = _length(bp["f"]), _length(bp["rod_spacing"]) / 2
    centre = plate.shape.outline.mean(axis=0)
    assert len(plate.shape.holes) == 4
    for x, y, _ in plate.shape.holes:
        assert sorted((abs(x - centre[0]), abs(y - centre[1]))) == pytest.approx(
            sorted((f, half)), abs=0.01)
    # 3 in in the concrete and 1.5 in of grout
    assert sorted(lug.shape.size) == pytest.approx([4.5 * IN, 8 * IN], abs=0.01)
    bill = {r.mark: r for r in dt.rows(detail, INCH)}
    assert bill["P1"].description == 'PLACA BASE: PL 1 1/2" x 14" x 14"'
    assert bill["P1"].mass == pytest.approx(14 * 14 * 1.5 * IN**3 * 7.85e-6, rel=1e-3)
    rods = next(r for r in dt.rows(detail, INCH) if "ANCLAS" in r.description)
    assert (rods.quantity, rods.material) == (4, bp["rod_grade"])
    assert '13"' in rods.description
    written = " ".join(texts(dt.document(detail, INCH)))
    for text in ("3/16", "5/16", "W10x45", "f'c = 4 ksi", "PROYECCIÓN", '4 AGUJ. Ø1 7/8"'):
        assert text in written, text


def test_a_long_name_stays_in_the_title_block():
    data, index, _ = _block("empalmes", "splice")
    detail = export.detail_of(data, index)
    detail.name = "Conexión con un nombre muy largo que no cabe en el cajetín " * 4
    doc = dt.document(detail, MM)
    sheet = doc.layout("S-501")
    box = [t for t in sheet.query("TEXT") if "NOMBRE" in t.dxf.text or "CAJETÍN" in t.dxf.text]
    assert box
    for t in box:  # between the lines of its cell
        y = t.get_placement()[1].y
        assert 32 < y - t.dxf.height / 2 and y + t.dxf.height / 2 < 58


def test_missing_data_say_so():
    """The weld that the program takes when the project has none is not a design."""
    detail = export.detail_of(load("rigidizadores_w"), -1)
    assert any("columna a la placa base" in p for p in detail.missing)
    assert any("rigidizadores" in p for p in detail.missing)
    assert all(w.size == 0 for w in detail.welds)
    assert "POR DEFINIR" in " ".join(texts(dt.document(detail, MM)))


def test_gussets_of_the_same_plate_are_one_piece():
    bill = dt.rows(export.detail_of(load("placa_base_arriostres_w"), -1), MM)
    assert [r.quantity for r in bill if r.description.startswith("CARTELA")] == [2]


def test_shear_plate_against_its_data():
    data = load("corte_simple")
    index, c = next((i, c) for i, c in enumerate(data["openfemconex"]["connections"])
                    if c.get("configuration", "conventional") == "conventional")
    detail = export.detail_of(data, index)
    plate = dt.plates(detail)[0]
    block = c["plate"]
    assert plate.shape.thickness == pytest.approx(_length(block["thickness"]), abs=0.01)
    assert len(plate.shape.holes) == int(c["bolts"].get("rows", 0) or block.get("rows"))
    ys = np.diff(sorted(h[1] for h in plate.shape.holes))
    assert ys == pytest.approx([_length(c["bolts"].get("spacing") or "3 in")] * len(ys), abs=0.1)
    weld = next(w for w in detail.welds if w.label == "Placa al apoyo")
    assert weld.size == pytest.approx(_length(block["weld"]), abs=0.01)


def _sheet_text(detail, fmt) -> str:
    return " ".join(texts(dt.document(detail, fmt)))


def test_gusset_of_a_brace_against_its_data():
    """Upper brace of two angles: its holes, their pitch along it and their angle."""
    data, index, c = _block("arriostres_viga_columna", "bracing", name="AR-5")
    detail = export.detail_of(data, index)
    brace, gusset = c["upper"], c["upper_gusset"]
    group = detail.slants[0]
    assert len(group.points) == int(brace["rows"])
    steps = np.linalg.norm(np.diff(np.array(group.points), axis=0), axis=1)
    assert steps == pytest.approx([_length(brace["pitch"])] * len(steps), abs=0.01)
    way = np.array(group.direction)
    assert math.degrees(math.atan2(abs(way[2]), abs(way[0]))) == pytest.approx(brace["angle"])
    plate = next(p for p in dt.plates(detail) if p.item.label == "Cartela")
    assert plate.shape.thickness == pytest.approx(_length(gusset["thickness"]), abs=0.01)
    on = [h for h in plate.shape.holes
          if any(math.dist(plate.shape.local(q)[:2], h[:2]) < 0.5 for q in group.points)]
    assert len(on) == int(brace["rows"])
    written = _sheet_text(detail, INCH)
    assert f"{brace['rows'] - 1} @ 3\" = 9\"" in written
    assert "45°" in written and '22"' in written


def test_braces_of_a_base_plate_have_their_joints():
    """Holes of the gusset, bolts, welds and slot of each brace at a base plate."""
    data = load("placa_base_arriostres")
    detail = export.detail_of(data, -1)
    hss, angles = data["openfemconex"]["braces"]
    bill = dt.rows(detail, MM)
    bolts = next(r for r in bill if "PERNOS DEL ARRIOSTRE" in r.description)
    holes = [len(p.shape.holes) for p in dt.plates(detail) if p.item.label == "Cartela"]
    assert bolts.quantity == max(holes) == len(detail.slants[0].points)
    assert min(holes) == 0
    weld = next(w for w in detail.welds if w.label == "Tubo a la cartela")
    assert weld.quantity == 4
    written = _sheet_text(detail, MM)
    assert "RANURA DE HSS6X6X3/8" in written
    assert "cartelas" not in " ".join(detail.missing)
    assert hss["section"] != angles["section"]


def test_hss_joint_against_its_data():
    data, index, c = _block("nudos_armadura_hss", "hss_joint", configuration="k_gap")
    detail = export.detail_of(data, index)
    feet = next(d for d in detail.dims if len(d.points) == 4)
    a, b, x, d = (p[0] for p in feet.points)
    assert x - b == pytest.approx(_length(c["noding"]["gap"]), abs=0.01)
    foot = 5 * IN / math.sin(math.radians(c["branch_1"]["angle"]))
    assert (b - a, d - x) == pytest.approx((foot, foot), abs=0.01)
    bill = [r.description for r in dt.rows(detail, INCH)]
    assert "CORDÓN: HSS8x8x3/8" in bill
    welds = [w for w in detail.welds if w.around]
    assert len(welds) == 2


def test_cap_plate_of_a_beam_on_a_column_against_its_data():
    data, index, c = _block("viga_sobre_columna", "beam_on_column", name="VSC-1")
    detail = export.detail_of(data, index)
    plate = dt.plates(detail)[0]
    assert plate.shape.thickness == pytest.approx(_length(c["plate"]["thickness"]), abs=0.01)
    assert sorted(plate.shape.size) == pytest.approx(
        [_length(c["plate"][k]) for k in ("width", "length")], abs=0.01)
    holes = np.array(plate.shape.holes)[:, :2]
    assert sorted(np.ptp(holes, axis=0)) == pytest.approx(
        [_length(c["bolts"][k]) for k in ("gage", "spacing")], abs=0.01)
    # the plan shows them: the top flange is not in it
    plan = next(v for v in detail.views if v.key == dt.PLAN)
    items = bodies(detail.parts)
    assert sum(b.name == "viga" for b in items) - sum(
        plan.show(b) for b in items if b.name == "viga") == 1


def test_connections_to_concrete_against_their_data():
    data, index, c = _block("pernos_pasantes", "through_bolt", opposite=None)
    detail = export.detail_of(data, index)
    front, back = dt.plates(detail)
    assert len(front.shape.holes) == len(back.shape.holes) == 8
    ep, bp = c["end_plate"], c["back_plate"]
    assert front.shape.thickness == pytest.approx(_length(ep["thickness"]), abs=0.01)
    assert min(back.shape.size) == pytest.approx(_length(bp["width"]), abs=0.01)
    grip = _length(ep["thickness"]) + _length(bp["thickness"]) + 500
    assert f"AGARRE CON EL CONCRETO {MM.length(grip)}" in " ".join(
        r.description for r in dt.rows(detail, MM))

    data, index, c = _block("placa_embebida", "embedded_plate", configuration="conventional")
    detail = export.detail_of(data, index)
    plate = next(p for p in dt.plates(detail) if p.item.label == "Placa embebida")
    studs = c["studs"]
    assert sorted(plate.shape.size) == pytest.approx([10 * IN, 14 * IN], abs=0.01)
    assert len(plate.shape.holes) == studs["cols"] * studs["rows"]
    xy = np.array(plate.shape.holes)[:, :2]
    assert sorted(np.ptp(xy, axis=0)) == pytest.approx(
        sorted(((studs["cols"] - 1) * _length(studs["gage"]),
                (studs["rows"] - 1) * _length(studs["pitch"]))), abs=0.01)
    written = _sheet_text(detail, INCH)
    assert '6 PERNOS DE CABEZA Ø3/4"' in written


def test_equal_pieces_of_a_splice_have_their_welds_once():
    """Each weld says how many there are: the same ones at both sides are one symbol."""
    data = load("apoyo_empalme_armadura")
    for index in export.indexes(data):
        welds = export.detail_of(data, index).welds
        seen = [(w.label, w.size, w.length, w.view, round(abs(w.point[0]), 1),
                 round(w.point[2], 1)) for w in welds]
        assert len(seen) == len(set(seen)), index


def test_outline_of_a_sloped_tube_is_drawn():
    """The sides of a round piece at 45° to the view."""
    tube = pv.CylinderStructured(radius=[45, 50], center=(0, 0, 0), direction=(1, 0, 1),
                                 height=400, theta_resolution=48, z_resolution=2)
    lines = project(bodies([Part(tube, "", 1.0, "tubo")]), (0, 0, 1), (0, 1, 0)).lines()["tubo"]
    long = [(p, q) for p, q in lines.segments if abs(q[0] - p[0]) > 150]
    assert sorted({round(p[1]) for p, _ in long}) == [-50, 50]


def test_round_flange_has_its_bolt_circle():
    for name, index in drawable():
        if name != "empalmes_hss":
            continue
        detail = export.detail_of(load(name), index)
        plates = [p for p in dt.plates(detail) if p.shape.round and p.shape.holes]
        if plates:
            break
    p = plates[0]
    radii = {round(math.hypot(*(np.array(h[:2]) - p.shape.outline.mean(axis=0))), 1)
             for h in p.shape.holes}
    assert len(radii) == 1
    written = " ".join(texts(dt.document(detail, MM)))
    assert f"CÍRCULO DE PERNOS Ø{MM.length(2 * radii.pop())}" in written


# ------------------------------------------------------------------ files
def test_export_numbers_the_sheets_and_reads_back(tmp_path, qtbot):
    data = load("empalmes")
    seen = []
    out = export.export(data, export.indexes(data), tmp_path / "planos", pdf="planos.pdf",
                        progress=lambda n, name: seen.append((n, name)) or True)
    assert not out.failed
    assert [n for n, _ in seen] == [0, 1]
    names = []
    for path in out.files:
        doc = ezdxf.readfile(path)
        assert not doc.audit().errors
        names += [n for n in doc.layout_names_in_taborder() if n != "Model"]
        assert data["info"]["name"].upper().split()[0].rstrip(":") in " ".join(
            texts(doc)).upper()
    assert names == [f"S-{501 + i}" for i in range(out.sheets)]
    assert out.pdf.read_bytes().startswith(b"%PDF")


def test_what_fails_does_not_stop_the_others(tmp_path):
    data = load("empalmes")
    data["openfemconex"]["connections"][0]["beam"] = "W99X999"
    out = export.export(data, [0, 1], tmp_path)
    assert list(out.failed) == [0]
    assert len(out.files) == 1
    stopped = export.export(data, [1], tmp_path / "x", progress=lambda *_: False)
    assert not stopped.files


def test_no_spanish_in_english(monkeypatch):
    """Every text of the sheets has its translation."""
    missing = set()
    real = i18n.tr

    def tr(text, context="", /, **values):
        if text not in i18n.EN and (context, text) not in i18n.EN_CONTEXT and (
                not text.isascii() or " " in text):
            missing.add(text)
        return real(text, context, **values)

    from openfemconex.drawing import base, common, gussets, sheet, supports, types

    for module in (base, common, dt, gussets, sheet, supports, types):
        if hasattr(module, "tr"):
            monkeypatch.setattr(module, "tr", tr)
    i18n.set_language("en")
    try:
        for name, index in (("empalmes", 1), ("placa_base_arriostres", -1),
                            ("momento_soldado", 2), ("empalmes_hss", 0), ("corte_simple", 1),
                            ("columna_sobre_viga", 0), ("apoyo_armadura", 0),
                            ("empalmes_angulares", 0), ("pedestal_anclajes_libres", -1),
                            ("arriostres_viga_columna", 12), ("arriostres_chevron", 7),
                            ("nudos_armadura_cartela", 0), ("nudos_armadura_hss", 1),
                            ("apoyo_empalme_armadura", 0), ("apoyo_empalme_armadura", 4),
                            ("viga_sobre_columna", 5), ("viga_sobre_columna", 7),
                            ("pernos_pasantes", 0), ("placa_embebida", 3)):
            detail = export.detail_of(load(name), index)
            dt.document(detail, INCH)
            own = {str(i.label) for i in detail.items.values()} | {detail.title}
            missing = {m for m in missing if not m.startswith("Brace ")} - {""}
            assert not missing & own
    finally:
        i18n.set_language("es")
    assert not missing
