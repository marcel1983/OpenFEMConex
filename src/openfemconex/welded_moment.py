# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Welded and flange-plated moment connections (beam to column) saved in a project file.

They share the entry ``moment_end_plate`` of ``openfemconex.connections`` with the end
plate (same window, loads, column side and report) and are told apart by ``detail``:

* ``welded_flange``: beam flanges CJP-welded to the column and a single plate on the web
  (AISC Design Example II.B-3); with ``seismic.connection`` ``wuf_w`` or ``rbs`` it is
  the prequalified WUF-W (AISC 358-22 Ch. 8) or RBS (Ch. 5) connection.
* ``welded_flange_plate``: flange plates fillet-welded to the beam and to the column
  (Design Example II.B-2).
* ``bolted_flange_plate``: flange plates bolted to the beam and welded to the column
  (Design Example II.B-1); seismic: BFP (AISC 358-22 Ch. 7).

``support`` ``web`` frames the beam to the column web (AISC Design Guide 13, App. D).
The analytic checks are those of OpenConex (:mod:`openconex.connections.moment`); this
module maps the project data to that engine and adds the bolt layout checks.
"""

from __future__ import annotations

import copy
from typing import Any

from openconex.connections.moment.fr_moment import (
    AccessHole,
    ColumnFace,
    FlangeDetail,
    FlangePlate,
    MomentConnection,
    WebPlate,
    detailing_checks,
)
from openconex.connections.moment.seismic import (
    Prequalified,
    Seismic,
    SeismicSystem,
    nominal_depth,
)
from openconex.core.checks import CheckResult
from openconex.core.materials import BOLTS, ELECTRODES, STEELS
from openconex.core.model import BoltSpec, Threads
from openconex.units import Kind, UnitSystem, to_internal

from openfemconex.i18n import tr

__all__ = ["DETAILS", "KINDS", "PREQUALIFIED", "build", "data_rows", "detailing", "kind",
           "new_connection", "summary"]

DETAILS: dict[str, str] = {
    "welded_flange": "Alas soldadas con penetración completa",
    "welded_flange_plate": "Placas de ala soldadas",
    "bolted_flange_plate": "Placas de ala apernadas",
}
"""Flange details other than the end plate, with their name in the program."""

PREQUALIFIED: dict[str, tuple[str, ...]] = {
    "welded_flange": ("wuf_w", "rbs"),
    "bolted_flange_plate": ("bfp",),
}
"""AISC 358-22 connections of each detail."""

PREQUALIFIED_NAMES = {"wuf_w": "WUF-W (AISC 358-22 cap. 8)", "rbs": "RBS (AISC 358-22 cap. 5)",
                      "bfp": "BFP (AISC 358-22 cap. 7)"}

KINDS: dict[str, tuple[str, str]] = {
    "moment_welded_flange": ("welded_flange", ""),
    "moment_wuf_w": ("welded_flange", "wuf_w"),
    "moment_rbs": ("welded_flange", "rbs"),
    "moment_welded_flange_plate": ("welded_flange_plate", ""),
    "moment_bfp": ("bolted_flange_plate", "bfp"),
}
"""Picker key -> (detail, AISC 358 connection or "")."""

PREFIX = "MS"
"""Name prefix of a new welded or flange-plated moment connection."""

WEB_PLATE: dict[str, Any] = {
    "bolt_diameter": "7/8 in", "bolt_grade": "ASTM F3125 Gr. A325", "bolt_threads": "N",
    "rows": 3, "spacing": "3 in", "length": "9 in", "thickness": "3/8 in", "lev": "1 1/2 in",
    "leh": "2 in", "weld": "1/4 in", "grade": "ASTM A572 Gr. 50",
}
FLANGE_PLATES: dict[str, Any] = {
    "grade": "ASTM A572 Gr. 50",
    "top_width": "", "top_thickness": "", "top_weld_to_column": "", "top_weld_to_beam": "",
    "top_weld_length": "", "top_transverse_weld": False, "top_unbraced_length": "",
    "bottom_width": "", "bottom_thickness": "", "bottom_weld_to_column": "",
    "bottom_weld_to_beam": "", "bottom_weld_length": "", "bottom_transverse_weld": False,
    "bottom_unbraced_length": "",
    "bolt_diameter": "7/8 in", "bolt_grade": "ASTM F3125 Gr. A325", "bolt_threads": "N",
    "rows": 0, "spacing": "", "gage": "", "plate_lev": "", "beam_lev": "",
}
COLUMN_SIDE: dict[str, Any] = {
    "continuity_plate": "", "continuity_plate_weld": "", "doubler_plate": "",
    "two_sided": False, "column_end": "continuous", "column_end_distance": "",
    "panel_zone": False, "panel_zone_inelastic": False,
}
SEISMIC: dict[str, Any] = {
    "system": "smf", "gravity_load": "", "gravity_shear": "", "column_axial": "",
    "column_above": True, "column_shear": "", "column_height_above": "",
    "column_height_below": "", "rbs_a": "", "rbs_b": "", "rbs_c": "", "bfp_s1": "",
    "slab": True,
}
"""Seismic block of a welded or flange-plated connection (``connection`` is set by the
kind)."""


def _base(name: str, detail: str) -> dict[str, Any]:
    return {
        "type": "moment_end_plate", "detail": detail, "name": name,
        "beam": "W18X50", "beam_grade": "ASTM A992", "column": "W14X99",
        "column_grade": "ASTM A992", "electrode": "E70XX", "span": "30 ft",
        "support": "flange", "plate_extension": "3/4 in",
        "web_plate": copy.deepcopy(WEB_PLATE),
        "flange_plates": copy.deepcopy(FLANGE_PLATES),
        "access_hole": {"length": "2 1/2 in", "height": "1 in", "radius": "3/8 in"},
        "column_side": copy.deepcopy(COLUMN_SIDE),
        "seismic": None,
        "cases": [{"name": "U", "type": "D", "V": "42 kip", "M": "252 kip*ft"}],
        "combinations": {"methods": ["LRFD"], "include_code": False,
                         "custom": [{"name": "U", "method": "LRFD", "factors": {"U": 1.0}}]},
    }


def _seismic(connection: str, **values: Any) -> dict[str, Any]:
    s = copy.deepcopy(SEISMIC)
    s.update(values, connection=connection)
    return s


def new_connection(name: str = "", kind: str = "moment_welded_flange") -> dict[str, Any]:
    """A new connection of a picker ``kind``, from a published example:

    * CJP flanges: AISC Design Example II.B-3 (W18X50 to W14X99, V = 42 kip, M = 252
      kip·ft LRFD, PL3/8 x 9 single plate with three 7/8 in. bolts), with 5/8 in.
      continuity plates (the column flange alone takes 171 kip < 174 kip).
    * Welded flange plates: Design Example II.B-2, same beam, column and loads.
    * WUF-W and RBS: the OpenConex examples (W24X62 and W24X76 to W14X257, SMF, 26 ft).
    * BFP: AISC Seismic Design Manual 3rd ed. Example 4.3.7 (W24X76 to W14X311 here).
    """
    detail, prequalified = KINDS.get(kind, KINDS["moment_welded_flange"])
    data = _base(name or PREFIX, detail)
    if kind == "moment_welded_flange_plate":
        data["flange_plates"].update(
            top_width="6 in", top_thickness="1 in", top_weld_to_column="7/16 in",
            top_weld_to_beam="5/16 in", top_weld_length="8.94 in", top_transverse_weld=True,
            bottom_width="8 3/4 in", bottom_thickness="3/4 in", bottom_weld_to_column="5/16 in",
            bottom_weld_to_beam="5/16 in", bottom_weld_length="12 1/2 in",
            bottom_unbraced_length="1 3/4 in")
        data["access_hole"] = None
    elif kind == "moment_wuf_w":
        data.update(beam="W24X62", column="W14X257", span="26 ft")
        data["web_plate"].update(rows=6, length="18 in", thickness="1/2 in", weld="7/16 in")
        data["column_side"].update(doubler_plate="1/2 in", two_sided=True, panel_zone=True,
                                   panel_zone_inelastic=True)
        data["seismic"] = _seismic("wuf_w", gravity_load="2.0 kip/ft", column_axial="400 kip")
        data["cases"] = [{"name": "U", "type": "D", "V": "45 kip", "M": "470 kip*ft",
                          "Vc": "90 kip", "Pc": "350 kip"}]
    elif kind == "moment_rbs":
        data.update(beam="W24X76", column="W14X257", span="26 ft")
        data["web_plate"].update(rows=6, length="18 in", thickness="1/2 in", weld="5/16 in")
        data["column_side"].update(doubler_plate="1/2 in", two_sided=True, panel_zone=True,
                                   panel_zone_inelastic=True)
        data["seismic"] = _seismic("rbs", gravity_load="2.0 kip/ft", column_axial="400 kip",
                                   rbs_a="5 in", rbs_b="18 in", rbs_c="2 in")
        data["cases"] = [{"name": "U", "type": "D", "V": "45 kip", "M": "470 kip*ft",
                          "Vc": "90 kip", "Pc": "350 kip"}]
    elif kind == "moment_bfp":
        data.update(beam="W24X76", column="W14X311", span="28 ft")
        data["web_plate"].update(rows=6, length="18 in", thickness="1/2 in", weld="5/16 in")
        data["flange_plates"].update(
            top_width="11 in", top_thickness="1 1/4 in", top_weld_to_column="",
            top_unbraced_length="3 in", bolt_grade="ASTM F3125 Gr. A490", bolt_threads="X",
            rows=7, spacing="3 in", gage="4 in", plate_lev="1 3/4 in", beam_lev="1 3/4 in")
        data["access_hole"] = None
        data["column_side"].update(continuity_plate="1 1/4 in", doubler_plate="3/4 in",
                                   two_sided=True, panel_zone=True, panel_zone_inelastic=True)
        data["seismic"] = _seismic("bfp", gravity_load="2.0 kip/ft", column_axial="400 kip",
                                   bfp_s1="2 1/2 in")
        data["cases"] = [{"name": "U", "type": "D", "V": "45 kip", "M": "470 kip*ft",
                          "Vc": "90 kip", "Pc": "350 kip"}]
    else:
        # II.B-3: the flange force M/(d - t_f) = 174 kip exceeds the column flange local
        # bending (171 kip): continuity plates at both beam flanges
        data["column_side"].update(continuity_plate="5/8 in")
    if prequalified and data["seismic"] is None:
        data["seismic"] = _seismic(prequalified)
    return data


def kind(data: dict[str, Any]) -> str:
    """Picker key of a stored connection (for its icon and title in the tree)."""
    detail = data.get("detail") or "end_plate"
    if detail == "end_plate":
        return "moment_end_plate"
    conn = (data.get("seismic") or {}).get("connection") or ""
    return next((k for k, v in KINDS.items() if v == (detail, conn)),
                next(k for k, v in KINDS.items() if v[0] == detail))


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _grade(name: str, what: str) -> str:
    if name not in STEELS:
        raise ValueError(f"acero desconocido para {what}: {name}")
    return name


def _bolt(block: dict[str, Any], r) -> BoltSpec:
    grade = block.get("bolt_grade") or "ASTM F3125 Gr. A325"
    if grade not in BOLTS:
        raise ValueError(f"grado de perno desconocido: {grade}")
    return BoltSpec(diameter=r.need(block, "bolt_diameter", "el diámetro de los pernos"),
                    grade=grade, threads=Threads(block.get("bolt_threads") or "N"))


def _web_plate(w: dict[str, Any], r) -> WebPlate:
    steel = STEELS[_grade(w.get("grade") or "ASTM A572 Gr. 50", "la placa del alma")]
    rows = int(float(_text(w.get("rows")) or 0))
    if rows < 1:
        raise ValueError("la placa del alma necesita al menos una fila de pernos")
    T = Kind.THICKNESS
    return WebPlate(
        bolt=_bolt(w, r), rows=rows, spacing=r.need(w, "spacing", "la separación de los pernos "
                                                    "del alma"),
        length=r.need(w, "length", "el largo de la placa del alma"),
        thickness=r.need(w, "thickness", "el espesor de la placa del alma", T),
        lev=r.need(w, "lev", "la distancia vertical al borde de la placa del alma"),
        leh=r.need(w, "leh", "la distancia horizontal al borde de la placa del alma"),
        weld=r.need(w, "weld", "la soldadura de la placa del alma", T),
        Fy=steel.Fy, Fu=steel.Fu)


def _flange_plate(f: dict[str, Any], pos: str, r, welded: bool, width: bool = True,
                  cjp: bool = False) -> FlangePlate:
    """``cjp``: an empty weld to the column is a complete-joint-penetration weld (0)."""
    name = tr("superior") if pos == "top" else tr("inferior")
    T = Kind.THICKNESS

    def need(key: str, label: str, kind: Kind = Kind.LENGTH) -> float:
        return r.need(f, f"{pos}_{key}", tr("{label} de la placa {name}", label=label,
                                            name=name), kind)

    return FlangePlate(
        width=need("width", "el ancho") if width else r.q(f.get(f"{pos}_width"),
                                                          Kind.LENGTH, 0.0),
        thickness=need("thickness", "el espesor", T),
        weld_to_column=r.q(f.get(f"{pos}_weld_to_column"), T, 0.0) if cjp
        else need("weld_to_column", "la soldadura a la columna", T),
        unbraced_length=r.q(f.get(f"{pos}_unbraced_length"), Kind.LENGTH, 0.0),
        weld_to_beam=need("weld_to_beam", "la soldadura a la viga", T) if welded else 0.0,
        weld_length=need("weld_length", "el largo de soldadura") if welded else 0.0,
        transverse_weld=bool(f.get(f"{pos}_transverse_weld")) if welded else False)


def _seismic_model(data: dict[str, Any], r, beam_row, column_row, detail: str,
                   plate_grade: str, web_grade: str, continuity: float) -> Seismic:
    from openfemconex.end_plate_project import _expected

    s = data["seismic"]
    connection = Prequalified(s.get("connection") or PREQUALIFIED.get(detail, ("",))[0])
    if connection.value not in PREQUALIFIED.get(detail, ()):
        raise ValueError(tr("la conexión {conn} no corresponde a {detail}",
                            conn=connection.value.upper(), detail=tr(DETAILS[detail])))
    if (data.get("support") or "flange") != "flange":
        raise ValueError("el diseño sísmico precalificado es solo para vigas al ala de la "
                         "columna")
    weight = to_internal(beam_row["W"] * 9.80665, "N/m", Kind.FORCE_PER_LENGTH)
    beam_grade = data.get("beam_grade") or "ASTM A992"
    column_grade = data.get("column_grade") or "ASTM A992"
    if connection is Prequalified.BFP:
        ry_grade = plate_grade
    elif connection is Prequalified.WUF_W:
        ry_grade = web_grade
    else:
        ry_grade = plate_grade
    plate_ratio = connection in (Prequalified.BFP, Prequalified.WUF_W) or continuity > 0
    F, L = Kind.FORCE, Kind.LENGTH
    rbs = connection is Prequalified.RBS
    return Seismic(
        connection=connection, system=SeismicSystem(s.get("system") or "smf"),
        span=r.need(data, "span", "la luz libre de la viga entre caras de columna"),
        beam_Zx=beam_row["Zx"], beam_A=beam_row["A"], beam_weight=weight,
        column_Zx=column_row["Zx"], column_A=column_row["A"],
        Ry_beam=_expected(beam_grade, s.get("Ry_beam"), plate=beam_row.own),
        Rt_beam=_expected(beam_grade, s.get("Rt_beam"), plate=beam_row.own, tensile=True),
        Ry_column=_expected(column_grade, s.get("Ry_column"), plate=column_row.own),
        beam_rolled=not beam_row.own,
        Ry_plate=_expected(ry_grade, s.get("Ry_plate"), plate=True) if plate_ratio else 1.0,
        Rt_plate=_expected(ry_grade, s.get("Rt_plate"), plate=True, tensile=True)
        if connection is Prequalified.BFP else 1.0,
        gravity_load=r.q(s.get("gravity_load"), Kind.FORCE_PER_LENGTH, 0.0),
        gravity_shear=r.q(s.get("gravity_shear"), F, 0.0),
        column_axial=r.q(s.get("column_axial"), F, 0.0),
        column_above=bool(s.get("column_above", True)),
        beam_depth_label=nominal_depth(beam_row.label),
        column_depth_label=nominal_depth(column_row.label),
        rbs_a=r.need(s, "rbs_a", "la distancia a de la RBS") if rbs else 0.0,
        rbs_b=r.need(s, "rbs_b", "el largo b de la RBS") if rbs else 0.0,
        rbs_c=r.need(s, "rbs_c", "la profundidad c del corte de la RBS") if rbs else 0.0,
        bfp_s1=r.need(s, "bfp_s1", "la distancia S1 de la cara de la columna al primer perno")
        if connection is Prequalified.BFP else 0.0,
        slab=bool(s.get("slab", True)),
        column_shear=r.q(s.get("column_shear"), F, 0.0),
        column_height_above=r.q(s.get("column_height_above"), L, 0.0),
        column_height_below=r.q(s.get("column_height_below"), L, 0.0))


def build(data: dict[str, Any], units: UnitSystem) -> MomentConnection:
    """OpenConex model of a welded or flange-plated moment connection."""
    from openfemconex.end_plate_project import _Reader, _shape, with_column_top

    r = _Reader(units)
    detail = data.get("detail") or "welded_flange"
    if detail not in DETAILS:
        raise ValueError(f"detalle de ala desconocido: {detail}")
    beam_row, beam = _shape(data.get("beam", ""), data.get("beam_grade") or "ASTM A992",
                            "viga")
    column_row, column = _shape(data.get("column", ""),
                                data.get("column_grade") or "ASTM A992", "columna")
    electrode = data.get("electrode") or "E70XX"
    if electrode not in ELECTRODES:
        raise ValueError(f"electrodo desconocido: {electrode}")
    support = ColumnFace(data.get("support") or "flange")
    w = data.get("web_plate") or {}
    web = _web_plate(w, r)
    f = data.get("flange_plates") or {}
    plate_grade = _grade(f.get("grade") or "ASTM A572 Gr. 50", "las placas de ala")
    steel = STEELS[plate_grade]
    top = bottom = None
    bolt, rows = None, 0
    if detail == "welded_flange_plate":
        top, bottom = _flange_plate(f, "top", r, True), _flange_plate(f, "bottom", r, True)
    elif detail == "bolted_flange_plate":
        cjp = support is ColumnFace.FLANGE
        top = _flange_plate(f, "top", r, False, cjp=cjp)
        bottom = _flange_plate(f, "bottom", r, False, cjp=cjp) if _text(f.get("bottom_thickness")) \
            else top
        bolt = _bolt(f, r)
        rows = int(float(_text(f.get("rows")) or 0))
        if rows < 1:
            raise ValueError("faltan los pernos de ala (filas por línea)")
    elif support is ColumnFace.WEB:
        # CJP flanges to the column web: connection plates between the column flanges
        top = _flange_plate(f, "top", r, False, width=False)
        bottom = _flange_plate(f, "bottom", r, False, width=False)
    c = data.get("column_side") or {}
    T = Kind.THICKNESS
    continuity = r.q(c.get("continuity_plate"), T, 0.0)
    seismic = None
    if data.get("seismic"):
        seismic = _seismic_model(data, r, beam_row, column_row, detail, plate_grade,
                                 w.get("grade") or "ASTM A572 Gr. 50", continuity)
    hole = data.get("access_hole") if detail == "welded_flange" else None
    access = None
    if hole and _text(hole.get("length")):
        access = AccessHole(length=r.q(hole.get("length")), height=r.q(hole.get("height")),
                            radius=r.q(hole.get("radius"), Kind.LENGTH,
                                       to_internal(0.375, "in", Kind.LENGTH)))
    end = c.get("column_end") or "continuous"
    top_distance = None
    near = False
    if end == "top":
        # distance from the top of the beam to the top of the column
        top_distance = r.q(c.get("column_end_distance"), Kind.LENGTH, 0.0)
        if top_distance < 0:
            raise ValueError("la columna debe llegar al menos al ala superior de la viga")
        near = top_distance + beam.tf / 2 <= column.d
    get = r.q
    mc = MomentConnection(
        detail=FlangeDetail(detail), beam=beam, beam_Sx=beam_row["Sx"], column=column,
        web=web, plate_Fy=steel.Fy, plate_Fu=steel.Fu, top=top, bottom=bottom, bolt=bolt,
        rows=rows, spacing=get(f.get("spacing"), Kind.LENGTH, 0.0),
        gage=get(f.get("gage"), Kind.LENGTH, 0.0),
        plate_lev=get(f.get("plate_lev"), Kind.LENGTH, 0.0),
        beam_lev=get(f.get("beam_lev"), Kind.LENGTH, 0.0),
        FEXX=ELECTRODES[electrode].FEXX,
        continuity_plate=continuity,
        continuity_plate_width=get(c.get("continuity_plate_width"), Kind.LENGTH, 0.0),
        continuity_plate_weld=get(c.get("continuity_plate_weld"), T, 0.0),
        doubler_plate=get(c.get("doubler_plate"), T, 0.0),
        doubler_weld=get(c.get("doubler_weld"), T, 0.0),
        two_sided=bool(c.get("two_sided")), column_near_end=near,
        panel_zone=bool(c.get("panel_zone")) and support is ColumnFace.FLANGE,
        panel_zone_inelastic=bool(c.get("panel_zone_inelastic")), support=support,
        plate_extension=get(data.get("plate_extension"), Kind.LENGTH,
                            to_internal(0.75, "in", Kind.LENGTH)),
        seismic=seismic, access_hole=access)
    return with_column_top(mc, top_distance)


def detailing(mc: MomentConnection) -> list[CheckResult]:
    """Bolt layout of the web plate (and of the flange plates of a BFP connection) and
    the detail checks of OpenConex (weld access holes, fillet weld sizes)."""
    from openfemconex.detailing import bolt_layout

    out: list[CheckResult] = []
    w = mc.web
    if w is not None:
        points = [(0.0, i * w.spacing) for i in range(w.rows)]
        top_edge = w.length - w.lev - (w.rows - 1) * w.spacing
        out += bolt_layout(points, w.bolt.diameter,
                           [("web_plate", "la placa del alma", min(w.lev, w.leh, top_edge))])
    if mc.detail is FlangeDetail.BOLTED_FLANGE_PLATE and mc.bolt is not None and mc.top:
        b, plate = mc.bolt, mc.top
        points = [(x * mc.spacing, y) for x in range(mc.rows)
                  for y in (-mc.gage / 2, mc.gage / 2)]
        flange = [r.model_copy(update={"id": r.id.replace("detail.bolt_spacing",
                                                          "detail.bolt_spacing_flange")})
                  for r in bolt_layout(points, b.diameter, [
                      ("flange_plate", "las placas de ala",
                       min(mc.plate_lev, (plate.width - mc.gage) / 2)),
                      ("beam_flange", "el ala de la viga",
                       min(mc.beam_lev - mc.underrun, (mc.beam.bf - mc.gage) / 2))])]
        out += flange
    return out + detailing_checks(mc)


def summary(data: dict[str, Any]) -> str:
    detail = data.get("detail") or "welded_flange"
    name = tr(DETAILS.get(detail, detail))
    conn = (data.get("seismic") or {}).get("connection") if data.get("seismic") else ""
    if conn:
        name = conn.upper().replace("_", "-") + ", " + tr("sísmica")
    web = tr(", al alma de la columna") if data.get("support") == "web" else ""
    return tr("{beam} a {column}, {layout}", beam=data.get("beam", "?"),
              column=data.get("column", "?"), layout=name) + web


def _bolted_plate(f: dict[str, Any], pos: str) -> str:
    size = _text(f.get(f"{pos}_weld_to_column"))
    values = {"w": f.get(f"{pos}_width"), "t": f.get(f"{pos}_thickness"),
              "grade": f.get("grade")}
    if size:
        return tr("{w} × {t}, {grade}; filete de {wc} a la columna", wc=size, **values)
    return tr("{w} × {t}, {grade}; penetración completa (CJP) a la columna", **values)


def data_rows(data: dict[str, Any], mc: MomentConnection) -> list[list[str]]:
    """Rows of the Data table of the report."""
    w, f, c = data.get("web_plate") or {}, data.get("flange_plates") or {}, \
        data.get("column_side") or {}
    detail = data.get("detail") or "welded_flange"
    web_face = mc.support is ColumnFace.WEB
    rows = [
        ["Viga", f"{data.get('beam')}, {data.get('beam_grade')}"],
        ["Columna", f"{data.get('column')}, {data.get('column_grade')}; "
                    + (tr("unión al alma (eje débil)") if web_face else tr("unión al ala"))
                    + (tr("; vigas a ambos lados") if c.get("two_sided") else "")],
        ["Detalle de las alas", tr(DETAILS[detail])],
        ["Placa del alma", tr("{t} × {l}, {grade}; {n} pernos {bg} de {d} a {s}; l_ev {lev}, "
                              "l_eh {leh}; filete de {weld} a cada lado en la columna",
                              t=w.get("thickness"), l=w.get("length"), grade=w.get("grade"),
                              n=w.get("rows"), bg=w.get("bolt_grade"), d=w.get("bolt_diameter"),
                              s=w.get("spacing"), lev=w.get("lev"), leh=w.get("leh"),
                              weld=w.get("weld"))],
    ]
    if detail == "welded_flange_plate" or (detail == "welded_flange" and web_face):
        for pos, label in (("top", "Placa superior"), ("bottom", "Placa inferior")):
            text = tr("{w} × {t}, {grade}; filete de {wc} a la columna",
                      w=f.get(f"{pos}_width") or "—", t=f.get(f"{pos}_thickness"),
                      grade=f.get("grade"), wc=f.get(f"{pos}_weld_to_column"))
            if detail == "welded_flange_plate":
                text += tr("; filete de {wb} a la viga, {l} por lado",
                           wb=f.get(f"{pos}_weld_to_beam"), l=f.get(f"{pos}_weld_length"))
                if f.get(f"{pos}_transverse_weld"):
                    text += tr(" y en el extremo")
            rows.append([label, text])
    if detail == "bolted_flange_plate":
        rows.append(["Placas de ala", _bolted_plate(f, "top")])
        if _text(f.get("bottom_thickness")):
            rows[-1][0] = "Placa superior"
            rows.append(["Placa inferior", _bolted_plate(f, "bottom")])
        rows.append(["Pernos de ala", tr("{bg} de {d}, 2 líneas de {n} a {s}, gramil {g}; "
                                         "borde de la placa {pl}, de la viga {bl}",
                                         bg=f.get("bolt_grade"), d=f.get("bolt_diameter"),
                                         n=f.get("rows"), s=f.get("spacing"), g=f.get("gage"),
                                         pl=f.get("plate_lev"), bl=f.get("beam_lev"))])
    if detail == "welded_flange" and not web_face:
        hole = data.get("access_hole") or {}
        rows.append(["Soldaduras de ala", tr("penetración completa (CJP), {e}",
                                             e=data.get("electrode") or "E70XX")])
        if _text(hole.get("length")):
            rows.append(["Agujero de acceso", tr("largo {l}, alto {h}, radio {r}",
                                                 l=hole.get("length"), h=hole.get("height"),
                                                 r=hole.get("radius") or "3/8 in")])
    stiff = []
    if _text(c.get("continuity_plate")):
        stiff.append(tr("placas de continuidad de {t}", t=c.get("continuity_plate")))
    if _text(c.get("doubler_plate")):
        stiff.append(tr("placa doble de {t}", t=c.get("doubler_plate")))
    rows.append(["Columna rigidizada", ", ".join(stiff) if stiff else "No"])
    if data.get("seismic"):
        s = data["seismic"]
        system = "Pórtico especial (SMF)" if (s.get("system") or "smf") == "smf" else \
            "Pórtico intermedio (IMF)"
        conn = s.get("connection") or ""
        extra = ""
        if conn == "rbs":
            extra = tr("; a = {a}, b = {b}, c = {c}", a=s.get("rbs_a"), b=s.get("rbs_b"),
                       c=s.get("rbs_c"))
        elif conn == "bfp":
            extra = tr("; S1 = {s1}", s1=s.get("bfp_s1"))
        rows.append(["Diseño sísmico", tr("{system}, conexión precalificada {conn}, luz libre "
                                          "{span}", system=tr(system),
                                          conn=PREQUALIFIED_NAMES.get(conn, conn),
                                          span=data.get("span")) + extra])
    return rows
