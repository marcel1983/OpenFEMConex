# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Moment connections of W beams to square and rectangular HSS columns, saved in a project
file.

An entry of ``openfemconex.connections`` with ``type`` ``hss_moment`` holds:

* ``detail``: ``external_diaphragm``, ``welded_directly``, ``through_plate``, ``wt`` or
  ``internal_diaphragm``;
* ``beam``, ``beam_grade``; ``column`` (HSS label of the AISC catalogue), ``column_grade``
  (empty: A500 Gr. C), ``column_turned`` (the beam frames to the larger side),
  ``column_end_distance`` (from the beam flange to an open end; empty: far from it) and
  ``two_sided`` (the same beam on the opposite face);
* ``gap``: from the face of the column to the end of the beam (not for flanges on the face);
* ``web_plate``: as in :mod:`.welded_moment`, with ``bolt_distance`` (from the face of the
  column to the bolts) and ``wall_moment`` (the wall takes the moment of the shear: the
  punching of Manual Eq. 10-10 is checked);
* ``flange_weld`` (``welded_directly`` and ``internal_diaphragm``): ``cjp`` or
  ``fillet`` of ``flange_weld_size``;
* ``plates`` (diaphragms or through plates): ``joint`` to the beam (``bolted``, ``fillet`` or
  ``butt``), ``grade``, ``strip``, ``method`` (``aisc`` or ``cidect``), ``angle``,
  ``weld_sides``, the size and welds of the ``top_`` and ``bottom_`` plates (an empty bottom
  value repeats the top one). An internal diaphragm uses ``grade``, ``weld_sides``, the
  thickness and the weld to the column, empty for complete-joint-penetration welds;
* ``tee``: ``shape`` (WT of the catalogue), ``grade`` and ``length``; ``process`` of its welds;
* ``bolts`` of the beam flanges: ``rows`` per line, ``spacing``, ``gage`` and the end
  distances of the plate and of the beam (this one comes from the size of a WT);
* ``electrode``;
* ``seismic``: ``system`` (``none`` or ``omf``: AISC 341-22 §E1.6; ``imf`` and ``smf`` are
  rejected), ``restraint`` (``fr`` or ``pr``) and ``V_gravity``, the shear of the gravity loads
  in the seismic combination. The clear length of the beam is ``span``.

The load cases give the forces of the beam (``V``, ``M``, ``P``), those of the opposite one
(``V2``, ``M2``) and those of the column (``Pc`` in compression, ``Mc``, ``Vc``). The checks
are those of OpenConex (:mod:`openconex.connections.moment.hss_column`) and the bolt layout
of the web plate.
"""

from __future__ import annotations

import copy
import datetime as dt
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from openconex.connections.moment.fr_moment import FlangePlate
from openconex.connections.moment.hss_column import (
    FLANGES_ON_THE_FACE,
    OMF,
    BeamJoint,
    ColumnForces,
    DiaphragmMethod,
    HSSDetail,
    HSSMomentConnection,
    HSSMomentForces,
    OMFRestraint,
    Tee,
    check_hss_moment,
    hss_moment_detailing,
    omf_checks,
    omf_forces,
    omf_pr_strength,
)
from openconex.connections.moment.seismic import expected_ratios
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import STEELS
from openconex.core.model import HSSKind, HSSShape
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind, UnitSystem

from openfemconex import own_sections
from openfemconex.bracing_project import METHODS, _fexx, _number, _positive
from openfemconex.end_plate_project import _Reader, _shape, _text
from openfemconex.hss_splice_project import _tube
from openfemconex.i18n import tr
from openfemconex.verdict import CheckSet, passes, summary_row
from openfemconex.welded_moment import WEB_PLATE, _bolt, _web_plate

__all__ = ["CASE_KEYS", "CASE_LABELS", "DETAILS", "KINDS", "METHODS", "TYPE", "Combination",
           "ComboResult", "MomentResults", "build", "case_values", "combinations", "detail_of",
           "geometry", "governing", "is_limit", "kind_of", "new_connection", "report_blocks",
           "report_docx", "report_html", "run", "summary", "used_keys", "warnings"]

TYPE = "hss_moment"
DETAILS = {"external_diaphragm": "Diafragma externo",
           "welded_directly": "Alas soldadas a la cara de la columna",
           "through_plate": "Placas pasantes",
           "wt": "WT en cada ala",
           "internal_diaphragm": "Diafragma interno"}
KINDS = {"moment_hss_diaphragm": "external_diaphragm", "moment_hss_direct": "welded_directly",
         "moment_hss_through": "through_plate", "moment_hss_wt": "wt",
         "moment_hss_internal": "internal_diaphragm"}
"""Keys of the Agregar conexión dialog (and of their icons) and detail."""
JOINTS = {"bolted": "Apernada al ala de la viga", "fillet": "Traslapada y soldada con filetes",
          "butt": "A tope con el ala, penetración completa (CJP)"}
DIAPHRAGM_METHODS = {"aisc": "Franjas laterales, AISC 360-22 §J4 (Guía de Diseño 24)",
                     "cidect": "Ecuación de CIDECT, no es AISC (φ 0.75 del programa)"}
SYSTEMS = {"none": "Sin requisitos sísmicos", "omf": "OMF, marco ordinario (AISC 341-22 §E1)",
           "imf": "IMF, marco intermedio: no se permite",
           "smf": "SMF, marco especial: no se permite"}
RESTRAINTS = {"fr": "FR, totalmente restringida: 1.1 R_y M_p",
              "pr": "PR, parcialmente restringida: M_n ≥ 0.5 M_p"}
SEISMIC_COMBO = "AISC 341 · OMF"
"""Start of the name of the block of seismic checks, one for each method."""
PR_ROTATION = 0.02
"""Rotation of the nominal strength of a PR connection (AISC 360-22, commentary of §B3.4b)."""
FR_STIFFNESS = 20.0
"""K_s·L/EI of a fully restrained connection (same commentary)."""
PROCESSES = ("SMAW", "FCAW-G", "FCAW-S", "GMAW", "SAW")
CASE_KEYS = ("V", "M", "P", "V2", "M2", "Pc", "Mc", "Vc")
CASE_LABELS = {"V": "V", "M": "M", "P": "P", "V2": "V2", "M2": "M2", "Pc": "Pc", "Mc": "Mc",
               "Vc": "Vc"}
"""Heads of the load columns."""
INCH = 25.4
POSITIONS = ("top", "bottom")
PLATE_KEYS = ("width", "thickness", "weld_to_column", "weld_to_beam", "weld_length",
              "transverse_weld")

BASE: dict[str, Any] = {
    "type": TYPE, "name": "Momento a columna HSS", "detail": "external_diaphragm",
    "beam": "W18X35", "beam_grade": "ASTM A992", "column": "HSS10X10X1/2", "column_grade": "",
    "column_turned": False, "column_end_distance": "", "two_sided": False, "gap": "1/2 in",
    "span": "30 ft",
    "web_plate": {**WEB_PLATE, "bolt_diameter": "3/4 in", "length": "9 in",
                  "bolt_distance": "3 in", "wall_moment": False},
    "flange_weld": "cjp", "flange_weld_size": "",
    "plates": {
        "joint": "bolted", "grade": "ASTM A572 Gr. 50", "strip": "4 in", "method": "aisc",
        "angle": 0.0, "weld_sides": "2",
        "top_width": "", "top_thickness": "3/4 in", "top_weld_to_column": "1/4 in",
        "top_weld_to_beam": "5/16 in", "top_weld_length": "12 in", "top_transverse_weld": True,
        "bottom_width": "", "bottom_thickness": "", "bottom_weld_to_column": "",
        "bottom_weld_to_beam": "", "bottom_weld_length": "", "bottom_transverse_weld": False},
    "tee": {"shape": "WT8X28.5", "grade": "ASTM A992", "length": "10 in"}, "process": "SMAW",
    "bolts": {"bolt_diameter": "3/4 in", "bolt_grade": "ASTM F3125 Gr. A325",
              "bolt_threads": "N", "rows": 5, "spacing": "3 in", "gage": "3 1/2 in",
              "plate_lev": "1 1/4 in", "beam_lev": "3 1/2 in"},
    "electrode": "E70XX", "seismic": {"system": "none", "restraint": "fr", "V_gravity": ""},
    "cases": [], "combinations": {"methods": ["LRFD"]},
}


def new_connection(name: str = "", kind: str = "moment_hss_diaphragm") -> dict[str, Any]:
    """A new connection, with the sizes of Examples 6.2 to 6.5 of AISC Design Guide 24."""
    data = copy.deepcopy(BASE)
    data["detail"] = detail = KINDS.get(kind, "external_diaphragm")
    dead: dict[str, str] = {"V": "12 kip", "M": "60 kip*ft", "Pc": "80 kip"}
    live: dict[str, str] = {"V": "14 kip", "M": "70 kip*ft", "Pc": "60 kip"}
    if detail == "external_diaphragm":
        data["two_sided"] = True
        dead.update(V2="12 kip", M2="60 kip*ft")
        live.update(V2="10 kip", M2="45 kip*ft")
    elif detail == "welded_directly":
        data.update(beam="W16X57", gap="")
        dead, live = {"V": "10 kip", "M": "15 kip*ft", "Pc": "80 kip"}, \
            {"V": "12 kip", "M": "20 kip*ft", "Pc": "60 kip"}
    elif detail == "internal_diaphragm":
        data.update(beam="W16X36", column="HSS12X12X1/2", gap="", flange_weld="cjp")
        data["plates"].update(top_width="", top_thickness="1/2 in", top_weld_to_column="3/8 in")
        dead, live = {"V": "10 kip", "M": "50 kip*ft", "Pc": "80 kip"}, \
            {"V": "12 kip", "M": "55 kip*ft", "Pc": "60 kip"}
    elif detail == "through_plate":
        data.update(beam="W18X71", column="HSS20X12X1/2", two_sided=True)
        data["plates"].update(top_width="14 in", top_thickness="1/2 in",
                              top_weld_to_column="1/2 in")
        data["bolts"].update(bolt_diameter="1 in", rows=4, plate_lev="1 3/4 in",
                             beam_lev="2 in")
        dead, live = {"V": "18 kip", "M": "120 kip*ft", "Pc": "120 kip"}, \
            {"V": "16 kip", "M": "110 kip*ft", "Pc": "90 kip"}
        dead.update(V2="8 kip", M2="60 kip*ft")
    else:
        data.update(beam="W16X36", column="HSS12X8X1/2", gap="1 1/4 in")
        data["bolts"].update(bolt_diameter="7/8 in", rows=2, plate_lev="2 in", beam_lev="")
        dead, live = {"V": "10 kip", "M": "35 kip*ft", "Pc": "60 kip"}, \
            {"V": "10 kip", "M": "40 kip*ft", "Pc": "40 kip"}
    data["cases"] = [{"name": "D", "type": "D", **dead}, {"name": "L", "type": "L", **live}]
    if name:
        data["name"] = name
    return data


def detail_of(data: Mapping[str, Any]) -> str:
    return str(data.get("detail") or "external_diaphragm")


def kind_of(data: Mapping[str, Any]) -> str:
    """Key of the Agregar conexión dialog (and of its icon) of an entry."""
    return next((k for k, d in KINDS.items() if d == detail_of(data)), "moment_hss_diaphragm")


def has_plates(data: Mapping[str, Any]) -> bool:
    return detail_of(data) in ("external_diaphragm", "through_plate")


def on_face(data: Mapping[str, Any]) -> bool:
    """Whether the beam flanges are welded to the tube."""
    return detail_of(data) in [d.value for d in FLANGES_ON_THE_FACE]


def joint_of(data: Mapping[str, Any]) -> str:
    """How the plates are joined to the beam; a tee is always bolted."""
    return str((data.get("plates") or {}).get("joint") or "bolted") if has_plates(data) \
        else "bolted"


def has_flange_bolts(data: Mapping[str, Any]) -> bool:
    return detail_of(data) == "wt" or (has_plates(data) and joint_of(data) == "bolted")


def uses_cidect(data: Mapping[str, Any]) -> bool:
    return detail_of(data) == "external_diaphragm" \
        and (data.get("plates") or {}).get("method") == "cidect"


def used_keys(data: Mapping[str, Any]) -> tuple[str, ...]:
    """The load columns that apply to the entry."""
    return tuple(k for k in CASE_KEYS if k not in ("V2", "M2") or data.get("two_sided"))


# -- model ------------------------------------------------------------------------------
def _column(data: Mapping[str, Any]) -> HSSShape:
    shape = _tube(data.get("column") or "", _text(data.get("column_grade")), tr("la columna"))
    if shape.kind is HSSKind.ROUND:
        raise ValueError("la columna debe ser un HSS cuadrado o rectangular")
    if data.get("column_turned"):
        # the catalogue gives the larger side first: ``bf`` is the face of the beam
        shape = shape.model_copy(update={"d": shape.bf, "width": shape.d})
    return shape


def _parent(label: str) -> str:
    """W shape from which a WT is cut."""
    m = re.fullmatch(r"WT(\d+(?:\.\d+)?)X(\d+(?:\.\d+)?)", label)
    return f"W{2 * float(m[1]):g}X{2 * float(m[2]):g}" if m else ""


def _tee(data: Mapping[str, Any], r: _Reader) -> Tee:
    t = data.get("tee") or {}
    label = _text(t.get("shape")).upper().replace(" ", "")
    try:
        row = aisc_shapes().get(label)
        p = row.properties
        # one made of two plates has no rolled fillet
        k1 = p["tw"] / 2 if own_sections.used({"tee": label}) else \
            aisc_shapes().get(_parent(label)).properties["k1"]
    except Exception as exc:
        raise ValueError(tr("la WT debe ser un perfil WT del catálogo AISC: {name}",
                            name=label or "—")) from exc
    grade = t.get("grade") or "ASTM A992"
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    what = "el largo de la WT"
    return Tee(d=p["d"], tw=p["tw"], bf=p["bf"], tf=p["tf"], k=p["kdes"], k1=k1,
               length=_positive(r.need(t, "length", what), what),
               Fy=STEELS[grade].Fy, Fu=STEELS[grade].Fu)


def plate_value(plates: Mapping[str, Any], position: str, key: str) -> Any:
    """Value of a plate: the bottom one repeats the top one where it is empty. The welds
    across the ends of the plates do not have an empty value."""
    own = plates.get(f"{position}_{key}")
    if position == "bottom" and key != "transverse_weld" and not _text(own):
        return plates.get(f"top_{key}")
    return own


def _plate(data: Mapping[str, Any], position: str, free: float, column: HSSShape,
           strip: float, r: _Reader) -> FlangePlate:
    p = data.get("plates") or {}
    block = {k: plate_value(p, position, k) for k in PLATE_KEYS}
    name = tr("superior") if position == "top" else tr("inferior")
    T = Kind.THICKNESS

    def need(key: str, label: str, kind: Kind = Kind.LENGTH) -> float:
        what = tr("{label} de la placa {name}", label=tr(label), name=name)
        return _positive(r.need(block, key, what, kind), what)

    if detail_of(data) == "external_diaphragm" and not _text(block["width"]):
        width = column.bf + 2 * strip
    else:
        width = need("width", "el ancho")
    fillet = joint_of(data) == "fillet"
    return FlangePlate(
        width=width, thickness=need("thickness", "el espesor", T),
        weld_to_column=need("weld_to_column", "la soldadura a la columna", T),
        unbraced_length=free,
        weld_to_beam=need("weld_to_beam", "la soldadura a la viga", T) if fillet else 0.0,
        weld_length=need("weld_length", "el largo de soldadura") if fillet else 0.0,
        transverse_weld=bool(block["transverse_weld"]) and fillet)


def _internal(data: Mapping[str, Any], r: _Reader) -> dict[str, Any]:
    """The plates inside the tube. An empty weld is of complete joint penetration."""
    p = data.get("plates") or {}
    grade = p.get("grade") or "ASTM A572 Gr. 50"
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    plates = {}
    for position in POSITIONS:
        name = tr("superior") if position == "top" else tr("inferior")
        block = {k: plate_value(p, position, k) for k in PLATE_KEYS}
        what = tr("{label} de la placa {name}", label=tr("el espesor"), name=name)
        weld = r.q(block["weld_to_column"], Kind.THICKNESS, 0.0)
        if weld < 0:
            raise ValueError("la soldadura del diafragma interno no puede ser negativa")
        plates[position] = FlangePlate(
            width=0.0, thickness=_positive(r.need(block, "thickness", what, Kind.THICKNESS), what),
            weld_to_column=weld, unbraced_length=0.0)
    return {**plates, "plate_Fy": STEELS[grade].Fy, "plate_Fu": STEELS[grade].Fu,
            "diaphragm_weld_sides": 1 if str(p.get("weld_sides")) == "1" else 2}


def gap_of(data: Mapping[str, Any], units: UnitSystem) -> float:
    """From the face of the column to the end of the beam."""
    if on_face(data):
        return 0.0
    gap = _Reader(units).q(data.get("gap"), Kind.LENGTH, INCH / 2)
    if gap < 0:
        raise ValueError("la holgura entre la viga y la columna no puede ser negativa")
    return gap


def span_of(data: Mapping[str, Any], units: UnitSystem) -> float:
    """Clear span of the beam, that the stiffness of the connection is compared with."""
    return _positive(_Reader(units).q(data.get("span"), Kind.LENGTH, 360 * INCH),
                     "la luz libre de la viga entre caras de columna")


def web_bolt_distance(data: Mapping[str, Any], units: UnitSystem) -> float:
    """From the face of the column to the bolts of the web plate."""
    return _Reader(units).q((data.get("web_plate") or {}).get("bolt_distance"), Kind.LENGTH,
                            3 * INCH)


def layout(data: Mapping[str, Any], units: UnitSystem):
    """Distances that only the drawing needs (:class:`.hss_moment_scene.Layout`)."""
    from openfemconex.hss_moment_scene import Layout

    return Layout(gap_of(data, units), web_bolt_distance(data, units))


_SPANISH = (
    ("a through plate is bolted", "una placa pasante se une a la viga con pernos o con filetes"),
    ("needs the width of its strips", "falta el ancho de las franjas del diafragma"),
)


def build(data: Mapping[str, Any], units: UnitSystem) -> HSSMomentConnection:
    """The OpenConex model of a project entry."""
    r = _Reader(units)
    detail = detail_of(data)
    if detail not in DETAILS:
        raise ValueError(tr("detalle de ala desconocido: {detail}", detail=detail))
    beam_row, beam = _shape(data.get("beam", ""), data.get("beam_grade") or "ASTM A992", "viga")
    column = _column(data)
    w = dict(data.get("web_plate") or {})
    web = _web_plate(w, r)
    values: dict[str, Any] = {}
    b = dict(data.get("bolts") or {})
    if has_flange_bolts(data):
        rows = int(_number(b, "rows", 0.0, "las filas de pernos del ala"))
        if rows < 1:
            raise ValueError("faltan los pernos de ala (filas por línea)")
        labels = {"spacing": "la separación de los pernos del ala",
                  "gage": "el gramil de los pernos del ala",
                  "plate_lev": "la distancia del perno al extremo de la placa",
                  "beam_lev": "la distancia del perno al extremo de la viga"}
        if detail == "wt":
            del labels["beam_lev"]
        need = {key: _positive(r.need(b, key, label), label) for key, label in labels.items()}
        values.update(bolt=_bolt(b, r), rows=rows, **need)
    gap = gap_of(data, units)
    if detail == "internal_diaphragm":
        values.update(_internal(data, r))
    if has_plates(data):
        p = data.get("plates") or {}
        grade = p.get("grade") or "ASTM A572 Gr. 50"
        if grade not in STEELS:
            raise ValueError(f"acero desconocido: {grade}")
        strip = 0.0
        if detail == "external_diaphragm":
            strip = _positive(r.need(p, "strip", "el ancho de las franjas del diafragma"),
                              "el ancho de las franjas del diafragma")
            values.update(strip=strip, diaphragm_method=DiaphragmMethod(p.get("method") or "aisc"),
                          diaphragm_angle=_number(p, "angle", 0.0, "el ángulo del diafragma"),
                          diaphragm_weld_sides=1 if str(p.get("weld_sides")) == "1" else 2)
        # free length in compression: up to the first bolts or welds, or between the bolts
        free = max(gap + values["beam_lev"], values["spacing"]) if has_flange_bolts(data) \
            else gap
        top, bottom = (_plate(data, pos, free, column, strip, r) for pos in POSITIONS)
        values.update(joint=BeamJoint(joint_of(data)), top=top, bottom=bottom,
                      plate_Fy=STEELS[grade].Fy, plate_Fu=STEELS[grade].Fu)
    elif detail == "wt":
        tee = _tee(data, r)
        if gap < tee.tf - 1e-6:
            raise ValueError("la viga choca con el ala de la WT: aumente la holgura entre la viga "
                             "y la columna")
        # the stem fixes the bolts: what is left of the beam comes from the gap
        left = tee.d - values["plate_lev"] - (values["rows"] - 1) * values["spacing"] - gap
        if left <= 0:
            raise ValueError("los pernos no caben en el alma de la WT: use una WT de más peralte o "
                             "menos filas")
        values.update(tee=tee, beam_lev=left, weld_process=str(data.get("process") or "SMAW"))
    if on_face(data) and data.get("flange_weld") == "fillet":
        what = "el filete de las alas de la viga"
        values["flange_weld"] = _positive(
            r.need(dict(data), "flange_weld_size", what, Kind.THICKNESS), what)
    end = None
    if _text(data.get("column_end_distance")):
        what = "la distancia al extremo libre de la columna"
        end = _positive(r.need(dict(data), "column_end_distance", what), what)
    a = web_bolt_distance(data, units)
    omf_of(data, units)  # a moment frame that is not allowed is an error of the data
    try:
        return HSSMomentConnection(
            detail=HSSDetail(detail), beam=beam, beam_Sx=beam_row["Sx"], column=column, web=web,
            web_eccentricity=a if w.get("wall_moment") else 0.0, FEXX=_fexx(data),
            two_sided=bool(data.get("two_sided")), end_distance=end, **values)
    except ValueError as exc:
        text = str(exc)
        raise ValueError(next((es for key, es in _SPANISH if key in text), text)) from exc


# -- combinations and checks -------------------------------------------------------------
def key_kind(key: str) -> Kind:
    return Kind.MOMENT if key.startswith("M") else Kind.FORCE


@dataclass
class Combination:
    name: str
    method: Method = Method.LRFD
    values: dict[str, float] = field(default_factory=dict)
    """Factored forces by ``CASE_KEYS``."""
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""

    @property
    def M(self) -> float:
        """The larger moment of the two beams: the service moment of the curve."""
        return max(abs(self.values.get("M", 0.0)), abs(self.values.get("M2", 0.0)))

    def any_load(self) -> bool:
        return any(abs(v) > 1e-6 for v in self.values.values())

    def forces(self) -> HSSMomentForces:
        v = {k: self.values.get(k, 0.0) for k in CASE_KEYS}
        return HSSMomentForces(V=v["V"], M=v["M"], P=v["P"], V_opposite=v["V2"],
                               M_opposite=v["M2"],
                               column=ColumnForces(P=v["Pc"], M=v["Mc"], V=v["Vc"]))


LIMITS = re.compile(
    r"^(detail\.|hss_moment\.(limit_|internal_width|internal_thickness|bolt_|cidect_|diaphragm_slenderness|flange_width|tee_fit|"
    r"through_plate_fit|web_plate_fit|web_wall_slenderness|\w+_min_size$))")


def is_limit(check: CheckResult) -> bool:
    """A limit of applicability or of the detail, not a strength."""
    return LIMITS.match(check.id) is not None


def governing(checks: list[CheckResult]) -> CheckResult | None:
    """The check that governs: a strength, unless a limit does not pass (the limits sit near
    their value in any connection: F_y = 50 ksi against 52)."""
    live = [c for c in checks if c.applicable]
    limits = [c for c in live if is_limit(c) and c.status.value == "ng"]
    strength = [c for c in live if not is_limit(c)]
    return max(limits or strength or live, key=lambda c: c.ratio, default=None)


@dataclass
class ComboResult(CheckSet):
    """One combination: the verdict rule of :mod:`openfemconex.verdict`."""

    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results (``hc_fem.HCFemSide``)."""

    @property
    def fem_checks(self) -> list[CheckResult]:
        """With those that come from the curve, in the seismic block."""
        return [c for c in self.checks if c.id.startswith(f"{TYPE}.fem_")] \
            + [c for side in self.fem for c in side.checks]

    @property
    def all_checks(self) -> list[CheckResult]:
        return self.checks + [c for side in self.fem for c in side.checks]

    @property
    def worst(self) -> CheckResult | None:
        return governing(self.all_checks)


@dataclass
class MomentResults:
    combos: list[ComboResult]
    curve: Any = None
    """The moment-rotation curve (``end_plate_fem.MomentRotation``), once solved."""
    seismic: list[ComboResult] = field(default_factory=list)
    """Requirements of AISC 341-22 §E1.6, one block for each method."""

    @property
    def ok(self) -> bool:
        return all(r.ok for r in (*self.combos, *self.seismic))

    def all_checks(self) -> list[CheckResult]:
        return [c for r in (*self.combos, *self.seismic) for c in r.all_checks]

    @property
    def limits(self) -> list[CheckResult]:
        """The limits do not depend on the loads: those of the first combination."""
        return [c for c in self.combos[0].checks if is_limit(c)] if self.combos else []


def case_values(data: Mapping[str, Any], units: UnitSystem) -> dict[str, dict[str, float]]:
    """Forces of each load case, in N and N·mm (0 in the columns that do not apply)."""
    r = _Reader(units)
    keys = used_keys(data)
    return {_text(c.get("name")): {k: r.q(c.get(k), key_kind(k), 0.0) if k in keys else 0.0
                                   for k in CASE_KEYS}
            for c in data.get("cases") or []}


def combinations(data: Mapping[str, Any], units: UnitSystem) -> list[Combination]:
    """Factored forces of every combination of the load cases."""
    from openfemconex.load_cases import factored, load_combinations

    values = case_values(data, units)
    out = []
    for combo in load_combinations(data.get("cases") or [], data.get("combinations"), METHODS):
        f = factored(combo, values)
        out.append(Combination(combo.name, combo.method, {k: f.get(k, 0.0) for k in CASE_KEYS},
                               dict(combo.factors), combo.source))
    return out


# -- ordinary moment frames ---------------------------------------------------------------
def is_seismic(name: str) -> bool:
    return name.startswith(SEISMIC_COMBO)


def omf_of(data: Mapping[str, Any], units: UnitSystem) -> OMF | None:
    """The beam as part of an ordinary moment frame; None without seismic requirements."""
    s = data.get("seismic") or {}
    system = str(s.get("system") or "none")
    if system == "none":
        return None
    if system != "omf":
        raise ValueError("AISC 358-22 no precalifica ninguna conexión de este tipo para marcos "
                         "intermedios (IMF) ni especiales (SMF): solo se puede usar en marcos "
                         "ordinarios (OMF)")
    grade = data.get("beam_grade") or "ASTM A992"
    ratios = expected_ratios(grade)
    if ratios is None:
        raise ValueError(tr("AISC 341-22 no da R_y para el acero {grade} de la viga", grade=grade))
    row, _ = _shape(data.get("beam", ""), grade, "viga")
    V = _Reader(units).q(s.get("V_gravity"), Kind.FORCE, 0.0)
    return OMF(OMFRestraint(s.get("restraint") or "fr"), row["Zx"], *ratios,
               span_of(data, units), V)


def _omf_curve_check(mc: HSSMomentConnection, omf: OMF, curve, method: Method,
                     combo: str) -> CheckResult:
    """What the moment-rotation curve says about the class that the user chose."""
    from openconex.kernel.design import Calc

    c = Calc(method, f"{combo} · FEM")
    if omf.restraint is OMFRestraint.FR:
        clause = "AISC 341-22 §E1.6b; AISC 360-22 §B3.4b; FEM"
        k = c.step("K_s L/EI", r"\text{FEM}", curve.stiffness_ratio, clause="FEM")
        r = c.result("x", clause, FR_STIFFNESS, k, Kind.DIMENSIONLESS)
        key = "fem_omf_restraint"
    else:
        clause = "AISC 341-22 §E1.6c(c); FEM"
        Mp = c.step("M_p", "F_y Z_x", mc.beam.material.Fy * omf.beam_Zx, Kind.MOMENT, clause)
        reached = [m for t, m in curve.points if t <= PR_ROTATION]
        Mn = c.step("M_{n,PR}", r"\text{FEM: } \max M\ (\theta \le 0.02)",
                    max([*reached, curve.moment_at(PR_ROTATION) or 0.0]), Kind.MOMENT, clause)
        r = c.result("x", clause, 0.5 * Mp, Mn, Kind.MOMENT)
        key = "fem_omf_pr"
    return r.model_copy(update={"id": f"{TYPE}.{key}", "text_id": f"check.{TYPE}.{key}"})


def seismic_results(data: Mapping[str, Any], units: UnitSystem, curve=None) -> list[ComboResult]:
    """The block of AISC 341-22 §E1.6 for each method of the combinations, with the most
    compressed column of them; ``curve`` adds what the CalculiX model says."""
    omf = omf_of(data, units)
    if omf is None:
        return []
    mc = build(data, units)
    combos = combinations(data, units)
    out = []
    for method in sorted({c.method for c in combos}, key=lambda m: m.value, reverse=True):
        columns = [c.forces().column for c in combos if c.method is method]
        column = max(columns, key=lambda f: abs(f.P))
        name = f"{SEISMIC_COMBO} ({method.value})"
        Mn = omf_pr_strength(mc, omf, column) if omf.restraint is OMFRestraint.PR else 0.0
        f = omf_forces(mc, omf, method, column, Mn)
        checks = omf_checks(mc, omf, method, column, name)
        if curve is not None:
            checks.append(_omf_curve_check(mc, omf, curve, method, name))
        out.append(ComboResult(Combination(name, method, {
            "V": f.V, "M": f.M, "V2": f.V_opposite, "M2": f.M_opposite, "Pc": column.P}), checks))
    return out


def web_clearance(mc: HSSMomentConnection) -> tuple[float, float]:
    """(depth free for the web plate, its length): between the fillets of the beam, and
    between the flanges of the tees."""
    beam, length = mc.beam, mc.web.length if mc.web else 0.0
    free = beam.d - 2 * max(beam.k_des, beam.tf)
    if mc.tee is not None:
        free = min(free, beam.d + mc.tee.tw - mc.tee.bf)
    return free, length


def detailing(mc: HSSMomentConnection, web_edge: float | None = None) -> list[CheckResult]:
    """Limits of applicability and of the detail, and the bolts of the web plate.
    ``web_edge``: from those bolts to the end of the beam."""
    from openfemconex.detailing import bolt_layout

    out = list(hss_moment_detailing(mc))
    if (w := mc.web) is not None:
        points = [(0.0, i * w.spacing) for i in range(w.rows)]
        top = w.length - w.lev - (w.rows - 1) * w.spacing
        edges = [("web_plate", "la placa del alma", min(w.lev, w.leh, top))]
        if web_edge is not None:
            edges.append(("beam_web", "el alma de la viga", web_edge))
        out += bolt_layout(points, w.bolt.diameter, edges)
    return out


def check(mc: HSSMomentConnection, c: Combination,
          web_edge: float | None = None) -> list[CheckResult]:
    """Limit states of one combination, with the limits that do not depend on the loads."""
    fixed = [r.model_copy(update={"combo": c.name}) for r in detailing(mc, web_edge)]
    return [*check_hss_moment(mc, c.forces(), c.method, c.name), *fixed]


def run(data: Mapping[str, Any], units: UnitSystem) -> MomentResults:
    """Analytic checks of every combination."""
    mc = build(data, units)
    edge = web_bolt_distance(data, units) - gap_of(data, units)
    return MomentResults([ComboResult(c, check(mc, c, edge))
                          for c in combinations(data, units)],
                         seismic=seismic_results(data, units))


# -- geometry and warnings -----------------------------------------------------------------
def geometry(mc: HSSMomentConnection, units: UnitSystem) -> list[tuple[str, str]]:
    """(quantity, value) of the geometry that comes out of the data."""
    from openconex.report.builder import fmt

    L = Kind.LENGTH
    out = [("Cara de la columna B", fmt(mc.B, L, units)),
           ("Fondo de la columna H", fmt(mc.H, L, units)),
           ("Espesor de diseño t", fmt(mc.column.t, Kind.THICKNESS, units)),
           ("B/t", f"{mc.B / mc.column.t:.1f}")]
    if mc.detail is HSSDetail.WELDED_DIRECTLY:
        out.append(("β = b_f/B", f"{mc.beam.bf / mc.B:.2f}"))
    elif mc.detail is HSSDetail.EXTERNAL_DIAPHRAGM:
        top, _ = mc.plates
        out += [("Ancho total del diafragma", fmt(mc.B + 2 * mc.strip, L, units)),
                ("w_s/t_p", f"{mc.strip / top.thickness:.1f}")]
    elif mc.detail is HSSDetail.INTERNAL_DIAPHRAGM:
        t = mc.column.t
        out += [("Ancho plano del diafragma, B − 3t", fmt(mc.B - 3 * t, L, units)),
                ("Fondo plano del diafragma, H − 3t", fmt(mc.H - 3 * t, L, units))]
    elif mc.detail is HSSDetail.WT and mc.tee is not None:
        out += [("Peralte de la WT", fmt(mc.tee.d, L, units)),
                ("Ancho del ala de la WT", fmt(mc.tee.bf, L, units))]
    return out


def ignored_loads(data: Mapping[str, Any]) -> list[str]:
    """Labels of the load columns with a value that the connection does not take."""
    def written(value: Any) -> bool:
        number = re.match(r"\s*[-+]?[\d.]+(?:[eE][-+]?\d+)?", str(value or ""))
        try:
            return bool(_text(value)) and (number is None or float(number.group()) != 0)
        except ValueError:
            return True

    keys = used_keys(data)
    return [CASE_LABELS[k] for k in CASE_KEYS if k not in keys
            and any(written(c.get(k)) for c in data.get("cases") or [])]


def warnings(mc: HSSMomentConnection, data: Mapping[str, Any] | None = None) -> list[str]:
    """What the checks cannot decide and the user must confirm."""
    data = data or {}
    out = []
    if ignored := ignored_loads(data):
        out.append(tr("Los casos de carga tienen valores que esta conexión no toma y el cálculo no "
                      "los cuenta: {names}. Marque que hay vigas en las dos caras para usarlos.",
                      names=", ".join(ignored)))
    if mc.detail in FLANGES_ON_THE_FACE and mc.beam.bf > mc.B + 1e-6:
        out.append("El ala de la viga es más ancha que la cara de la columna: no se puede "
                   "soldar en todo su ancho. Use un diafragma externo o una columna más ancha.")
    if mc.detail is HSSDetail.INTERNAL_DIAPHRAGM:
        out.append("Para soldar el diafragma interno hay que cortar la columna o abrirle una "
                   "ventana, y su soldadura a la cara cargada casi no se puede inspeccionar "
                   "después. En un ensayo publicado esa soldadura se rompió de forma frágil: exija "
                   "un procedimiento calificado y ultrasonido, o use otro detalle.")
    if mc.detail is HSSDetail.WELDED_DIRECTLY:
        out.append("La cara del tubo es flexible: trate esta conexión como parcialmente "
                   "restringida (PR) en el análisis de la estructura.")
    clear, length = web_clearance(mc)
    if length > clear + 1e-6:
        out.append("La placa del alma no cabe entre los filetes de la viga o entre las alas de "
                   "las WT: redúzcala.")
    if mc.detail is HSSDetail.EXTERNAL_DIAPHRAGM and mc.joint is BeamJoint.BUTT \
            and mc.plates[0].unbraced_length < mc.strip - 1e-6:
        out.append("Con el diafragma a tope, la viga empieza donde él termina: la holgura entre la "
                   "viga y la columna debe ser al menos el ancho de las franjas.")
    if uses_cidect(data):
        out.append("La resistencia del diafragma es la de CIDECT, que no es AISC y no trae factor "
                   "de resistencia: φ = 0.75 y Ω = 2.00 los elige este programa.")
    return out


def summary(data: Mapping[str, Any]) -> str:
    """One line for the project tree."""
    text = tr("{beam} a {column}, {layout}", beam=data.get("beam") or "?",
              column=data.get("column") or "?",
              layout=tr(DETAILS.get(detail_of(data), "?")).lower())
    return text + (tr("; vigas a ambos lados") if data.get("two_sided") else "")


# -- report ----------------------------------------------------------------------------
def _plate_text(data: Mapping[str, Any], position: str, plate: FlangePlate,
                units: UnitSystem) -> str:
    from openconex.report.builder import fmt

    p = data.get("plates") or {}
    T = Kind.THICKNESS
    text = tr("{w} × {t}, {grade}; filete de {wc} a la columna",
              w=fmt(plate.width, Kind.LENGTH, units), t=fmt(plate.thickness, T, units),
              grade=p.get("grade"), wc=fmt(plate.weld_to_column, T, units))
    if joint_of(data) == "fillet":
        text += tr("; filete de {wb} a la viga, {l} por lado",
                   wb=fmt(plate.weld_to_beam, T, units),
                   l=fmt(plate.weld_length, Kind.LENGTH, units))
        if plate.transverse_weld:
            text += tr(" y en el extremo")
    return text


def _data_rows(data: Mapping[str, Any], mc: HSSMomentConnection, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    L, T = Kind.LENGTH, Kind.THICKNESS
    w = data.get("web_plate") or {}
    column = tr("{label}, {grade}; espesor de diseño {t}", label=data.get("column"),
                grade=mc.column.grade, t=fmt(mc.column.t, T, units))
    column += tr("; la viga llega a la cara de {b}", b=fmt(mc.B, L, units))
    if data.get("two_sided"):
        column += tr("; vigas a ambos lados")
    if mc.end_distance is not None:
        column += tr("; extremo libre a {d} del ala de la viga", d=fmt(mc.end_distance, L, units))
    rows = [["Viga", f"{data.get('beam')}, {data.get('beam_grade')}"], ["Columna", column],
            ["Detalle de las alas", tr(DETAILS[detail_of(data)])],
            ["Placa del alma", tr("{t} × {l}, {grade}; {n} pernos {bg} de {d} a {s}; l_ev {lev}, "
                                  "l_eh {leh}; filete de {weld} a cada lado en la columna",
                                  t=w.get("thickness"), l=w.get("length"), grade=w.get("grade"),
                                  n=w.get("rows"), bg=w.get("bolt_grade"),
                                  d=w.get("bolt_diameter"), s=w.get("spacing"),
                                  lev=w.get("lev"), leh=w.get("leh"), weld=w.get("weld"))]]
    if mc.detail in FLANGES_ON_THE_FACE:
        rows.append(["Soldaduras de ala", tr("penetración completa (CJP), {e}",
                                             e=data.get("electrode") or "E70XX")
                     if mc.flange_weld <= 0 else tr("filete de {w} en las dos caras del ala, {e}",
                                                    w=fmt(mc.flange_weld, T, units),
                                                    e=data.get("electrode") or "E70XX")])
    if has_plates(data):
        if mc.detail is HSSDetail.EXTERNAL_DIAPHRAGM:
            rows.append(["Diafragma", tr("franja de {s} a cada lado de la columna; soldado a ella "
                                         "por {n} de sus caras", s=fmt(mc.strip, L, units),
                                         n=mc.diaphragm_weld_sides)])
            rows.append(["Resistencia del diafragma",
                         tr(DIAPHRAGM_METHODS[mc.diaphragm_method.value])])
        rows.append(["Unión de las placas a la viga", tr(JOINTS[joint_of(data)])])
        top, bottom = mc.plates
        rows += [["Placa superior", _plate_text(data, "top", top, units)],
                 ["Placa inferior", _plate_text(data, "bottom", bottom, units)]]
    if mc.detail is HSSDetail.INTERNAL_DIAPHRAGM:
        for name, plate in zip(("Diafragma interno superior", "Diafragma interno inferior"),
                               mc.plates, strict=True):
            weld = tr("filete de {w} por {n} de sus caras", w=fmt(plate.weld_to_column, T, units),
                      n=mc.diaphragm_weld_sides) if plate.weld_to_column > 0 else \
                tr("penetración completa (CJP)")
            rows.append([name, tr("placa de {t}, {grade}; soldada por dentro a las cuatro paredes: "
                                  "{weld}", t=fmt(plate.thickness, T, units),
                                  grade=(data.get("plates") or {}).get("grade"), weld=weld)])
    if mc.tee is not None:
        t = data.get("tee") or {}
        rows.append(["WT", tr("{shape}, {grade}, de {l} de largo; soldada a las esquinas de la "
                              "columna ({process})", shape=t.get("shape"), grade=t.get("grade"),
                              l=fmt(mc.tee.length, L, units), process=mc.weld_process)])
    if has_flange_bolts(data):
        b = data.get("bolts") or {}
        rows.append(["Pernos de ala", tr("{bg} de {d}, 2 líneas de {n} a {s}, gramil {g}; "
                                         "borde de la placa {pl}, de la viga {bl}",
                                         bg=b.get("bolt_grade"), d=b.get("bolt_diameter"),
                                         n=b.get("rows"), s=b.get("spacing"), g=b.get("gage"),
                                         pl=b.get("plate_lev"), bl=b.get("beam_lev"))])
    if (omf := omf_of(data, units)) is not None:
        rows.append(["Sismo", tr("{system}; {restraint}; R_y = {ry}, luz libre {l}, cortante de "
                                 "gravedad {v}", system=tr(SYSTEMS["omf"]),
                                 restraint=tr(RESTRAINTS[omf.restraint.value]), ry=f"{omf.Ry:g}",
                                 l=fmt(omf.clear_length, L, units),
                                 v=fmt(omf.V_gravity, Kind.FORCE, units))])
    rows.append(["Geometría que resulta", "; ".join(
        f"{tr(name)} = {value}" for name, value in geometry(mc, units))])
    return rows


def _loads_blocks(data: Mapping[str, Any], results: MomentResults, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    keys = used_keys(data)
    heads = [CASE_LABELS[k] for k in keys]
    values = case_values(data, units)
    rows = [[name, str(c.get("type", "")), *[fmt(values[name][k], key_kind(k), units)
                                             for k in keys]]
            for c in data.get("cases") or [] for name in [_text(c.get("name"))]]
    combos = [[r.combo.name, r.combo.method.value,
               combination_text(r.combo.factors) if r.combo.factors else "—",
               *[fmt(r.combo.values.get(k, 0.0), key_kind(k), units) for k in keys]]
              for r in results.combos]
    text = ("V, M y P son el cortante, el momento y la fuerza axial de la viga en la cara de la "
            "columna. Pc es la carga axial de la columna, positiva en compresión; Mc, su momento "
            "en el plano de la viga del lado más cargado, y Vc, su cortante.")
    out: list = [("h2", "Cargas"), ("p", text, "")]
    if data.get("two_sided"):
        out.append(("p", "V2 y M2 son los de la viga opuesta. Con el mismo signo que M, los dos "
                         "momentos se equilibran, como con carga de gravedad; con signo contrario "
                         "se suman en la columna, como con viento o sismo.", ""))
    return [*out, ("table", ["Caso", "Tipo", *heads], rows, set()),
            ("table", ["Combinación", "Método", "Factores", *heads], combos, set())]


FEM_STRAINS = {"column": "Deformación plástica máxima de la columna",
               "beam": "Deformación plástica máxima de la viga (zona de la junta)",
               "diaphragm": "Deformación plástica máxima de los diafragmas",
               "through_plate": "Deformación plástica máxima de las placas pasantes",
               "tee": "Deformación plástica máxima de las WT",
               "internal": "Deformación plástica máxima de los diafragmas internos",
               "web_plate": "Deformación plástica máxima de la placa del alma"}


def _fem_blocks(r: ComboResult, units: UnitSystem, figures: Mapping[str, Any],
                figure_base: str) -> list:
    """Results, figures and checks of the CalculiX model of one combination, next to the
    analytic design of the same combination."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block

    if not r.fem:
        return [("p", "Esta combinación no se resolvió con CalculiX: solo tiene las "
                      "verificaciones analíticas.", "note")]
    by_id = {c.id: c.ratio for c in r.checks if c.applicable}
    F, Q = Kind.FORCE, Kind.FORCE_PER_LENGTH

    def ratio(*starts: str) -> str:
        found = [v for k, v in by_id.items() if k.startswith(tuple(f"{TYPE}.{s}" for s in starts))
                 and not k.endswith("_min_size")]
        return tr("razón {r}", r=f"{max(found):.2f}") if found else "—"

    out: list = []
    for side in r.fem:
        res = side.results
        rows = [["Mayor desplazamiento de la cara de la columna en un ala",
                 fmt(max(abs(v) for v in res.indentation), Kind.LENGTH, units),
                 ratio("wall_plastification")]]
        if res.web_bolt:
            rows.append(["Cortante del perno más cargado del alma", fmt(res.web_bolt, F, units),
                         ratio("web_bolts", "bolt_shear", "web_plate_bolt")])
        if res.flange_bolts:
            rows.append(["Cortante del perno más cargado de las alas",
                         fmt(max(res.flange_bolts), F, units), ratio("flange_bolts")])
        for name, flow, starts in (
                ("Filetes de la placa del alma: fuerza normal y cortante por unidad de largo",
                 res.web_weld, ("web_plate_weld", "web_weld")),
                ("Soldadura de las placas o de las WT a la columna: fuerza normal y cortante por "
                 "unidad de largo", res.column_weld, ("column_weld", "internal_front_weld")),
                ("Filetes de las placas a la viga: fuerza normal y cortante por unidad de largo",
                 res.beam_weld, ("top_plate_weld_to_beam", "bottom_plate_weld_to_beam")),
                ("Filetes de las alas a la columna: fuerza normal y cortante por unidad de largo",
                 res.flange_weld, ("flange_weld",))):
            if any(flow):
                rows.append([name, tr("{n}, {v}", n=fmt(flow[0], Q, units),
                                      v=fmt(flow[1], Q, units)), ratio(*starts)])
        rows += [[FEM_STRAINS[k], f"{100 * v:.2f} %", "—"] for k, v in res.peeq.items()]
        rows.append(["Incrementos y tiempo de CalculiX",
                     f"{res.increments}, {res.seconds:.0f} s", "—"])
        out.append(("h3", "Modelo CalculiX"))
        if not res.converged:
            out.append(("p", tr("El análisis no convergió: llegó al {pct} % de la carga. Los "
                                "resultados son los del último incremento resuelto.",
                                pct=f"{100 * res.fraction:.0f}"), "ng"))
        if r.combo.method is Method.ASD:
            out.append(("p", "El modelo lleva las cargas ASD multiplicadas por 1.5; las "
                             "verificaciones dividen otra vez las fuerzas entre 1.5.", ""))
        out.append(("table", ["Resultado", "FEM", "Diseño analítico"], rows, {1, 2}))
        figs = [(c, f"{figure_base}{f}") for c, f in figures.get(
            side.vtu.name if side.vtu is not None else "", []) if f]
        if figs:
            out.append(("figs", "Resultados del modelo", figs, False))
        out += [("h3", "Verificaciones con demandas del FEM"), _checks_block(side.checks, units)]
    return out


CURVE_TEXT = (
    "Giro creciente del extremo de la viga hasta 0.06 rad (0.025 rad con diafragmas o placas "
    "pasantes, donde la viga ya se plastificó), sin otra carga; con vigas en las "
    "dos caras giran las dos, como con carga de gravedad. La rotación es la de la viga junto a la "
    "conexión, sin su deformación elástica, respecto del eje de la columna: incluye la "
    "flexibilidad de la cara del tubo y la zona de panel. La otra curva la mide respecto de las "
    "paredes laterales, sin la zona de panel.")


def curve_blocks(curve, units: UnitSystem, figure: str = "") -> list:
    """The moment-rotation curve and what its class asks of the analysis of the frame."""
    from openfemconex.end_plate_project import _curve_blocks

    blocks = _curve_blocks(curve, units, figure, about=tr(CURVE_TEXT))
    if curve is not None and curve.classification == "PR":
        blocks.append(("p", "La conexión es parcialmente restringida: el análisis de la "
                            "estructura debe incluir su rigidez K_s (AISC 360-22 §B3.4b(b)).",
                       "note"))
    elif curve is not None and curve.classification == "simple":
        blocks.append(("p", "La conexión es tan flexible que casi no toma momento: con esta luz "
                            "no se puede contar como conexión a momento.", "note"))
    return blocks


def _seismic_blocks(data: Mapping[str, Any], results: MomentResults, units: UnitSystem) -> list:
    """AISC 341-22 §E1.6: required strengths, checks and traces."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block, _traces_block

    if not results.seismic:
        return []
    fr = (omf := omf_of(data, units)) is not None and omf.restraint is OMFRestraint.FR
    out: list = [
        ("h2", "Marco ordinario a momento (OMF), AISC 341-22 §E1.6"),
        ("p", "Conexión totalmente restringida: todos sus estados límite se revisan con 1.1 R_y "
              "M_p de la viga, dividido entre 1.5 en ASD, y con el cortante de la Ec. E1-1. La "
              "viga entra con sus resistencias esperadas (§A3.2). Con vigas en las dos caras, el "
              "sismo "
              "las dobla en sentidos opuestos. La zona de panel queda con las fuerzas del "
              "análisis, como dice la nota de §E1.6b, y la fluencia del ala de la viga no se "
              "revisa: es la viga la que debe fluir." if fr else
              "Conexión parcialmente restringida: su resistencia nominal debe llegar a 0.5 M_p de "
              "la viga, y el cortante sale de la Ec. E1-1 con esa resistencia en lugar de M_p. Los "
              "momentos son los de las combinaciones de carga, y el análisis de la estructura debe "
              "incluir la rigidez de la conexión.", "")]
    for r in results.seismic:
        v = r.combo.values
        head = [["Cortante requerido", fmt(v["V"], Kind.FORCE, units)]]
        if fr:
            head.append(["Momento requerido", fmt(v["M"], Kind.MOMENT, units)])
        out += [("h3", r.combo.name), ("table", ["Resistencia requerida", "Valor"], head, {1}),
                _checks_block(r.checks, units), _traces_block(r.checks, units)]
    if results.curve is None:
        out.append(("p", "Falta la curva momento-giro: con ella se comprueba también que la "
                         "conexión sea de la clase elegida. Resuelva con CalculiX.", "note"))
    return out


def report_blocks(data: Mapping[str, Any], results: MomentResults, units: UnitSystem,
                  info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> list:
    """Calculation report of one connection, as the blocks of ``openfemconex.report``: data,
    limits, loads, for each combination the CalculiX model (when solved) and the analytic checks
    with their traces, the moment-rotation curve and the common closing."""
    from openfemconex.hc_mesh import has_fem
    from openfemconex.hss_moment_advice import installation_notes, limitations, recommendations
    from openfemconex.report import _checks_block, _traces_block, check_title, closing_blocks

    mc = build(data, units)
    fem_figures = fem_figures or {}
    modelled = has_fem(mc)
    solved = any(r.fem for r in results.combos) or results.curve is not None
    name = data.get("name") or tr("Momento a columna HSS")
    worst = governing(results.all_checks())
    codes = "AISC 360-22 (Capítulos J y K), Manual de AISC 16.ª ed. y Guía de Diseño 24 de " \
            "AISC, 2.ª ed."
    if uses_cidect(data):
        codes = "AISC 360-22 (Capítulos J y K), Manual de AISC 16.ª ed., Guía de Diseño 24 de " \
                "AISC, 2.ª ed., y Guía de Diseño 9 de CIDECT para el diafragma"
    codes = tr(codes) + (tr("; AISC 341-22 §E1.6") if results.seismic else "")
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", tr("{name}: momento de viga a columna HSS, {title}", name=name,
                                   title=tr(DETAILS[detail_of(data)]).lower())),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", codes),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", "Modelo de elementos finitos con CalculiX (columna, viga y placas elastoplásticas, "
              "grandes desplazamientos, pernos como resortes) y verificaciones analíticas."
         if solved else "Cálculo analítico." if not modelled else
         "Cálculo analítico (sin modelo de elementos finitos: resuelva con CalculiX para "
         "agregarlo).", "note"),
        ("verdict", results.ok, tr(". Rige: {check} ({combo}), ratio {ratio}.",
                                   check=check_title(worst), combo=tr(worst.combo),
                                   ratio=f"{worst.ratio:.2f}") if worst else "."),
        ("h2", "Datos"),
        ("table", ["Elemento", "Datos"], _data_rows(data, mc, units), set()),
    ]
    blocks += [("p", text, "note") for text in warnings(mc, data)]
    if picture:
        blocks.append(("figs", "Conexión", [("Vista 3D", f"{figure_base}conexion.png")], False))
    if figures:
        detail = detail_of(data)
        blocks.append(("figs", "Esquemas",
                       [("Partes de la conexión", f"{figures}/mh_{detail}.png"),
                        ("Signos de las fuerzas", f"{figures}/mh_signos.png")], False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    limits = results.limits
    blocks += [("h2", "Límites de aplicación y detalle"),
               ("p", "Las resistencias solo valen dentro de estos límites y con estas medidas "
                     "mínimas: si uno no se cumple, la conexión no cumple. No dependen de las "
                     "cargas.", ""),
               _checks_block(limits, units), _traces_block(limits, units)]
    blocks += _loads_blocks(data, results, units)
    for r in results.combos:
        strength = [x for x in r.checks if not is_limit(x)]
        blocks.append(("h2", tr("Combinación {name} ({method})", name=r.combo.name,
                                method=r.combo.method.value)))
        if r.worst:
            blocks.append(("verdict", r.ok, tr(" · rige: {check} (ratio {ratio})",
                                               check=check_title(r.worst),
                                               ratio=f"{r.worst.ratio:.2f}")))
        if modelled:
            blocks += _fem_blocks(r, units, fem_figures, figure_base)
        blocks += [("h3", "Verificaciones analíticas"), _checks_block(strength, units),
                   ("h3", "Traza de cálculo"), _traces_block(strength, units)]
    if modelled:
        png = fem_figures.get("curva")
        blocks += curve_blocks(results.curve, units, f"{figure_base}{png}" if png else "")
    blocks += _seismic_blocks(data, results, units)
    rows = []
    for r in results.combos:  # the limits near their value do not govern: see governing()
        top = governing(r.checks)
        rows.append(summary_row(r.combo.name, bool(r.fem), r.fem_checks, [top] if top else []))
    for r in results.seismic:
        top = governing([c for c in r.checks if not c.id.startswith(f"{TYPE}.fem_")])
        rows.append(summary_row(r.combo.name, bool(r.fem_checks), r.fem_checks,
                                [top] if top else []))
    ok = passes(results.all_checks())
    return blocks + closing_blocks(
        ok, rows, recommendations(results.all_checks()),
        [*installation_notes(data, mc), *own_sections.notes(data)],
        "Requisitos de instalación", limitations(data, mc))


def report_html(data: Mapping[str, Any], results: MomentResults, units: UnitSystem,
                info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: Mapping[str, Any], results: MomentResults,
                units: UnitSystem, info: Mapping[str, Any], figures: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    return write_docx(report_blocks(data, results, units, info, figures, "", picture,
                                    fem_figures),
                      path, figure_dir)
