# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Splice of round, rectangular or square HSS (beams and columns), saved in a project
file.

An entry of ``openfemconex.connections`` with ``type`` ``hss_splice`` holds the
configuration (``configuration``, one of :data:`CONFIGURATIONS`), the member
(``member``: ``column`` or ``beam``, for the texts), the tube of each side (``tube_a``,
the lower or left one, and ``tube_b``; empty is the same as ``tube_a``), their steel
(``grade``; empty is ASTM A500 Gr. C of the shape), the plate steel (``plate_grade``),
whether the ends bear (``finished_ends``) and one block per kind of joint:

* ``flange`` (R-1, C-1, C-2): distance ``b`` from the face of tube A to the bolt line,
  plate size ``width`` × ``depth`` (diameter for R-1), thicknesses ``thickness_a`` and
  ``thickness_b``, the bolts (``count`` on the circle; ``rows_y`` and ``pitch_y`` on the
  lines along the width, ``rows_z`` and ``pitch_z`` on the lines along the depth; C-1
  uses only the lines of ``sides``), with the bolt data in ``bolts``.
* ``groove`` (W-1): ``weld`` (``cjp`` or ``pjp``), ``throat`` and ``transition``.
* ``butt`` (P-1): plate ``thickness``, ``width`` and ``depth``.
* ``stiffeners`` (R-1, C-1, C-2 and P-1; absent or null: none): ribs welded to the
  tubes and to the plate: ``thickness``, steel ``grade`` (empty is ``plate_grade``),
  ``height`` and ``length`` (empty: up to the plate edge and h/tan 30°), fillets
  ``plate_weld`` and ``member_weld`` (empty: CJP), for flanges ``between`` (one between
  consecutive bolts, one every ``every`` gaps) and ``walls`` (C-1/C-2: in line with the
  side walls), for the butt plate ``count`` (per face, or in all for round tubes).
* ``through`` (K-1): plate ``thickness`` and ``width``, ``cross_width`` (a second plate
  in cross), ``weld_size``, ``weld_length``, ``gap`` and ``slot_clearance``.
* ``side`` (S-1, rectangular): side plates on the faces ``faces`` (``both``, ``z``: the
  two faces of width B, ``y``: the two faces of depth H), clear ``gap`` between the
  tube ends and, per pair (suffix ``_z`` or ``_y``), plate ``thickness`` and ``width``,
  bolt ``rows`` along the member on each tube at ``spacing``, ``lines`` across the face
  at ``gage``, ``lev_member`` (tube end to the first row) and ``lev_plate`` (last row to
  the plate end). ``bolt_type`` is ``through`` (bolts across the tube, AISC 360 §J3) or
  ``blind`` (one-sided bolts with the manufacturer's data ``blind_name``,
  ``blind_shear`` (nominal shear strength per bolt), ``blind_phi``, ``blind_omega``,
  ``blind_hole``, ``blind_min_spacing`` and ``blind_min_edge``). The bolt diameter,
  grade and threads are those of ``bolts``.

The fillet welds of the tubes to the plates are in ``weld`` (``electrode``, ``size_a``,
``size_b``). Every dimension is editable: the connection is parametric. A column
splice may have seismic design (``seismic``: ``system`` SFRS or SMF, ``Ry``,
``splice_height``, ``clear_height``, ``story_height``; :mod:`openfemconex.hss_seismic`)
and the moment-rotation curve (``curve``; always for a beam).

The load cases give the forces at the joint: N (tension positive), V_y and V_z, the
torsion T and the moments M_y (tension on +z, the depth) and M_z (tension on +y, the
width). Every configuration takes all of them. The analytic checks are those of
OpenConex (:mod:`openconex.connections.splice.hss`); this module maps the project data
to that engine, runs every load combination, keeps the layout checks in a block of their
own and writes the report.
"""

from __future__ import annotations

import copy
import datetime as dt
from dataclasses import dataclass, field
from typing import Any

from openconex.connections.splice.hss import (
    BlindBolt,
    ButtPlateJoint,
    FlangeJoint,
    GrooveJoint,
    HSSForces,
    HSSSplice,
    HSSSpliceKind,
    SidePlateJoint,
    SidePlates,
    SplicePlate,
    SpliceStiffeners,
    ThroughPlateJoint,
    TubeWeld,
    bolt_positions,
    check_hss_splice,
    detailing_checks,
    side_bolt_positions,
    stiffener_layout,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import BOLTS, ELECTRODES, STEELS
from openconex.core.model import BoltSpec, HoleType, HSSKind, HSSShape, Threads
from openconex.core.shapes import aisc_shapes
from openconex.kernel.bolts import SlipClass
from openconex.units import Kind, UnitSystem

from openfemconex.detailing import DETAIL_COMBO
from openfemconex.end_plate_project import _Reader, _text
from openfemconex.i18n import tr

__all__ = ["CASE_KEYS", "CONFIGURATIONS", "KINDS", "METHODS", "STIFFENERS", "TYPE",
           "Combination", "ComboResult", "HSSResults", "build", "case_values",
           "combinations", "is_round", "kind_of", "new_connection", "report_blocks",
           "report_docx", "report_html", "run", "seismic_data", "stiffened", "summary",
           "wants_curve"]

TYPE = "hss_splice"
CONFIGURATIONS: dict[str, tuple[str, str]] = {
    "round_flange": ("R-1", "Brida apernada redonda"),
    "flange_two_sides": ("C-1", "Brida apernada en dos lados"),
    "flange_four_sides": ("C-2", "Brida apernada en cuatro lados"),
    "groove": ("W-1", "Soldadura directa CJP o PJP"),
    "butt_plate": ("P-1", "Placa de tope entre tubos"),
    "through_plate": ("K-1", "Placa pasante ranurada"),
    "side_plates": ("S-1", "Cubreplacas laterales empernadas"),
}
"""Configuration: (short name, Spanish title)."""
KINDS: dict[str, str] = {f"splice_hss_{c}": c for c in CONFIGURATIONS}
"""Keys of the Agregar conexión dialog (and of their icons) and their configuration."""
FLANGES = ("round_flange", "flange_two_sides", "flange_four_sides")
ROUND_ONLY = ("round_flange",)
RECT_ONLY = ("flange_two_sides", "flange_four_sides", "side_plates")
BOLTED = ("round_flange", "flange_two_sides", "flange_four_sides", "side_plates")
"""Configurations with bolts (the Pernos page)."""
FACES = ("both", "z", "y")
BOLT_TYPES = ("through", "blind")
MEMBERS = {"column": "Columna", "beam": "Viga"}
CASE_KEYS = ("N", "Vy", "Vz", "T", "My", "Mz")
"""Forces at the joint: N (tension positive), shears, torsion and moments."""
METHODS = ("LRFD", "ASD")
HOLES = {"STD": HoleType.STANDARD, "OVS": HoleType.OVERSIZED, "SSL": HoleType.SHORT_SLOT}

_BOLTS = {"bolt_diameter": "3/4 in", "bolt_grade": "ASTM F3125 Gr. A325",
          "bolt_threads": "N", "hole": "STD", "slip_critical": False, "slip_class": "A"}
_FLANGE = {"b": "1 1/2 in", "width": "12 in", "depth": "12 in", "thickness_a": "5/8 in",
           "thickness_b": "", "count": 6, "sides": "y", "rows_y": 2, "rows_z": 2,
           "pitch_y": "3 in", "pitch_z": "3 in"}
_WELD = {"electrode": "E70XX", "size_a": "5/16 in", "size_b": ""}
_GROOVE = {"weld": "cjp", "throat": "", "transition": True}
_BUTT = {"thickness": "1 in", "width": "12 in", "depth": "12 in"}
STIFFENERS = {"thickness": "1/2 in", "grade": "", "height": "", "length": "",
              "plate_weld": "3/8 in", "member_weld": "3/8 in", "between": True,
              "walls": False, "every": 1, "count": 2}
"""The stiffener block written when the stiffeners are switched on (no block: none)."""
STIFFENED = ("round_flange", "flange_two_sides", "flange_four_sides", "butt_plate")
"""Configurations that take stiffeners (ribs)."""
_THROUGH = {"thickness": "3/8 in", "width": "7 in", "cross_width": "", "weld_size": "3/16 in",
            "weld_length": "6 in", "gap": "1 in", "slot_clearance": "1/16 in"}
_PAIR = {"thickness": "3/8 in", "width": "7 in", "rows": 3, "lines": 2, "spacing": "3 in",
         "gage": "4 in", "lev_member": "1 1/2 in", "lev_plate": "1 1/2 in"}
_SIDE: dict[str, Any] = {
    "faces": "both", "gap": "1/2 in", "bolt_type": "through",
    **{f"{k}_z": v for k, v in _PAIR.items()},
    # the rows of the ±y plates sit between those of the ±z plates: through bolts of the
    # two pairs must not cross inside the tube
    **{f"{k}_y": v for k, v in {**_PAIR, "lev_member": "3 in"}.items()},
    "blind_name": "", "blind_shear": "", "blind_phi": 0.75, "blind_omega": 2.0,
    "blind_hole": "", "blind_min_spacing": "", "blind_min_edge": ""}

BASE: dict[str, Any] = {
    "type": TYPE, "name": "Empalme de HSS", "configuration": "flange_four_sides",
    "member": "column", "tube_a": "HSS6X6X3/8", "tube_b": "", "grade": "",
    "plate_grade": "ASTM A572 Gr. 50", "finished_ends": True, "curve": False,
    "bolts": dict(_BOLTS), "flange": dict(_FLANGE), "weld": dict(_WELD),
    "groove": dict(_GROOVE), "butt": dict(_BUTT), "through": dict(_THROUGH),
    "side": copy.deepcopy(_SIDE), "stiffeners": None,
    "cases": [{"name": "D", "type": "D", "N": "180 kN", "My": "4 kN·m"},
              {"name": "L", "type": "L", "N": "320 kN", "My": "6 kN·m", "Vz": "10 kN"}],
    "combinations": {"methods": ["LRFD"]},
}

TEMPLATES: dict[str, dict[str, Any]] = {
    # DG24 Ex. 7.4 (four-sided end plate, HSS6×6×3/8, 8 bolts of 3/4 in.); flange of
    # 1 in so that the bolt tension of the CalculiX model (elastic prying) passes
    "flange_four_sides": {
        "flange": {**_FLANGE, "thickness_a": "1 in"}, "weld": {**_WELD, "size_a": "3/8 in"},
        "cases": [{"name": "D", "type": "D", "N": "120 kN", "My": "3 kN·m"},
                  {"name": "L", "type": "L", "N": "220 kN", "My": "4 kN·m", "Vz": "10 kN"}]},
    # DG24 Ex. 7.3 (round end plate, HSS6.625×0.375, 6 bolts of 7/8 in.); flange of
    # 1 1/4 in for the bolt tension of the CalculiX model
    "round_flange": {
        "tube_a": "HSS6.625X0.375",
        "bolts": {**_BOLTS, "bolt_diameter": "7/8 in"},
        "flange": {**_FLANGE, "width": "12 5/8 in", "depth": "", "thickness_a": "1 1/4 in"},
        "weld": {**_WELD, "size_a": "1/2 in"},
        "cases": [{"name": "D", "type": "D", "N": "140 kN", "My": "2 kN·m"},
                  {"name": "L", "type": "L", "N": "240 kN", "My": "3 kN·m", "Vy": "10 kN"}]},
    "flange_two_sides": {
        "member": "beam", "tube_a": "HSS8X4X3/8",
        "flange": {**_FLANGE, "width": "8 in", "depth": "13 in", "thickness_a": "1 in",
                   "rows_y": 2, "pitch_y": "2 1/2 in"},
        "weld": {**_WELD, "size_a": "3/8 in"},
        "cases": [{"name": "D", "type": "D", "My": "10 kN·m", "Vz": "15 kN"},
                  {"name": "L", "type": "L", "My": "16 kN·m", "Vz": "25 kN"}]},
    "groove": {
        "tube_a": "HSS8X8X1/2",
        "cases": [{"name": "D", "type": "D", "N": "-400 kN", "My": "20 kN·m"},
                  {"name": "W", "type": "W", "N": "150 kN", "Mz": "40 kN·m", "Vy": "30 kN"}],
        "combinations": {"methods": ["LRFD"]}},
    "butt_plate": {
        "tube_a": "HSS10X10X1/2", "tube_b": "HSS8X8X1/2",
        "butt": {**_BUTT, "thickness": "1 1/4 in", "width": "11 in", "depth": "11 in"},
        "weld": {**_WELD, "size_a": "3/8 in", "size_b": "3/8 in"},
        "cases": [{"name": "D", "type": "D", "N": "-500 kN", "My": "15 kN·m"},
                  {"name": "L", "type": "L", "N": "-400 kN", "My": "10 kN·m",
                   "Vz": "20 kN"}]},
    # side plates on the four faces of an HSS8×8×1/2 column with through bolts
    "side_plates": {
        "tube_a": "HSS8X8X1/2", "finished_ends": False,
        "cases": [{"name": "D", "type": "D", "N": "-250 kN", "My": "15 kN·m",
                   "Vz": "10 kN"},
                  {"name": "L", "type": "L", "N": "-180 kN", "My": "25 kN·m", "Vz": "20 kN",
                   "Vy": "10 kN", "T": "2 kN·m"},
                  {"name": "W", "type": "W", "N": "120 kN", "Mz": "20 kN·m",
                   "Vy": "20 kN"}]},
    # DG24 Ex. 7.2 (slotted round HSS6.000×0.250, plate 3/8 × 7 in.)
    "through_plate": {
        "member": "beam", "tube_a": "HSS6.000X0.250",
        "cases": [{"name": "D", "type": "D", "N": "80 kN"},
                  {"name": "L", "type": "L", "N": "110 kN", "Vz": "5 kN"}]},
}
"""What each configuration changes in :data:`BASE`: a new connection that passes."""


def new_connection(name: str = "", kind: str = "splice_hss_flange_four_sides"
                   ) -> dict[str, Any]:
    config = KINDS.get(kind, kind if kind in CONFIGURATIONS else "flange_four_sides")
    data = copy.deepcopy(BASE)
    data.update(copy.deepcopy(TEMPLATES.get(config, {})))
    data["configuration"] = config
    if name:
        data["name"] = name
    return data


def wants_curve(data: dict[str, Any]) -> bool:
    """Whether "Resolver" adds the moment-rotation curve: always for a beam splice,
    for a column splice when ``curve`` is set; only the configurations with a CalculiX
    model."""
    from openfemconex.hss_fem import wants_curve as fem_wants

    return fem_wants(data)


def kind_of(data: dict[str, Any]) -> str:
    """Key of the Agregar conexión dialog (and of its icon) of an entry."""
    config = str(data.get("configuration") or "flange_four_sides")
    return f"splice_hss_{config}" if config in CONFIGURATIONS else \
        "splice_hss_flange_four_sides"


def is_round(data: dict[str, Any]) -> bool:
    """Whether tube A is a round HSS or a pipe (False when it is not a valid shape)."""
    try:
        return _row(data.get("tube_a") or "", "el tubo A").properties.get("OD") is not None
    except ValueError:
        return False


# -- model ------------------------------------------------------------------------------
def _steel(grade: str, what: str):
    if grade not in STEELS:
        raise ValueError(f"acero desconocido para {what}: {grade}")
    return STEELS[grade]


def _row(name: str, what: str):
    label = _text(name).upper().replace(" ", "")
    try:
        row = aisc_shapes().get(label)
    except Exception as exc:
        raise ValueError(f"perfil no válido para {what}: {name}") from exc
    if row.type not in ("HSS", "PIPE"):
        raise ValueError(f"{what} debe ser un tubo HSS o PIPE: {name}")
    return row


def _tube(name: str, grade: str, what: str) -> HSSShape:
    row = _row(name, what)
    rnd = row.properties.get("OD") is not None
    grade = grade or ("ASTM A500 Gr. C (round)" if rnd else "ASTM A500 Gr. C (rectangular)")
    _steel(grade, what)
    return row.to_column(grade)


def _int(block: dict[str, Any], key: str, label: str, low: int = 1) -> int:
    value = block.get(key)
    n = int(value) if value not in (None, "") else low
    if n < low:
        raise ValueError(f"{label} debe ser al menos {low}")
    return n


def _bolt(data: dict[str, Any], r: _Reader) -> BoltSpec:
    b = data.get("bolts") or {}
    grade = b.get("bolt_grade") or "ASTM F3125 Gr. A325"
    if grade not in BOLTS:
        raise ValueError(f"grado de perno desconocido: {grade}")
    hole = HOLES.get(str(b.get("hole") or "STD"))
    if hole is None:
        raise ValueError(f"tipo de agujero desconocido: {b.get('hole')}")
    return BoltSpec(diameter=r.need(b, "bolt_diameter", "el diámetro de los pernos"),
                    grade=grade, threads=Threads(b.get("bolt_threads") or "N"), hole=hole)


def _fexx(w: dict[str, Any]) -> float:
    name = w.get("electrode") or "E70XX"
    if name not in ELECTRODES:
        raise ValueError(f"electrodo desconocido: {name}")
    return ELECTRODES[name].FEXX


def _welds(data: dict[str, Any], r: _Reader) -> tuple[TubeWeld, TubeWeld]:
    w = data.get("weld") or {}
    fexx = _fexx(w)
    a = r.need(w, "size_a", "el filete del tubo A", Kind.THICKNESS)
    b = r.q(w.get("size_b"), Kind.THICKNESS, 0.0) or a
    return TubeWeld(a, fexx), TubeWeld(b, fexx)


def stiffened(data: dict[str, Any]) -> bool:
    """Whether the entry has stiffeners in a configuration that takes them."""
    return str(data.get("configuration")) in STIFFENED and bool(data.get("stiffeners"))


def _stiffeners(data: dict[str, Any], r: _Reader) -> SpliceStiffeners | None:
    if not stiffened(data):
        return None
    s = data.get("stiffeners") or {}
    steel = _steel(_text(s.get("grade")) or data.get("plate_grade") or "ASTM A572 Gr. 50",
                   "los atiezadores")
    T = Kind.THICKNESS
    between, walls = bool(s.get("between", True)), bool(s.get("walls"))
    config = str(data.get("configuration"))
    if config in FLANGES and not between and not walls:
        raise ValueError("los atiezadores de la brida van entre pernos, en línea con las "
                         "paredes o en ambos lugares: marque al menos uno")
    return SpliceStiffeners(
        thickness=r.need(s, "thickness", "el espesor de los atiezadores", T),
        Fy=steel.Fy, FEXX=_fexx(data.get("weld") or {}),
        plate_weld=r.q(s.get("plate_weld"), T, 0.0),
        member_weld=r.q(s.get("member_weld"), T, 0.0),
        height=r.q(s.get("height"), Kind.LENGTH, 0.0),
        length=r.q(s.get("length"), Kind.LENGTH, 0.0),
        between=between, walls=walls and config in RECT_ONLY,
        every=_int(s, "every", "la frecuencia de los atiezadores"),
        count=_int(s, "count", "el número de atiezadores") if config == "butt_plate" else 0)


def build(data: dict[str, Any], units: UnitSystem) -> HSSSplice:
    """The OpenConex model of a project entry."""
    r = _Reader(units)
    config = str(data.get("configuration") or "flange_four_sides")
    if config not in CONFIGURATIONS:
        raise ValueError(f"configuración desconocida: {config}")
    kind = HSSSpliceKind(config)
    grade = _text(data.get("grade"))
    a = _tube(data.get("tube_a") or "", grade, "el tubo A")
    b = _tube(data["tube_b"], grade, "el tubo B") if _text(data.get("tube_b")) else a
    rnd = a.kind is HSSKind.ROUND
    if config in ROUND_ONLY and not rnd:
        raise ValueError("la brida redonda (R-1) es para tubos redondos; use C-1 o C-2")
    if config in RECT_ONLY and rnd:
        raise ValueError("las bridas C-1 y C-2 son para tubos rectangulares; use R-1")
    steel = _steel(data.get("plate_grade") or "ASTM A572 Gr. 50", "las placas")
    T = Kind.THICKNESS
    common = {"finished_ends": bool(data.get("finished_ends", True))}
    if kind.flange:
        f = data.get("flange") or {}
        bo = data.get("bolts") or {}
        ta = r.need(f, "thickness_a", "el espesor de la brida A", T)
        tb = r.q(f.get("thickness_b"), T, 0.0) or ta
        wa, wb = _welds(data, r)
        count = rows_y = rows_z = 0
        pitch_y = pitch_z = 0.0
        if rnd:
            count = _int(f, "count", "el número de pernos", 3)
        else:
            sides = str(f.get("sides") or "y")
            if config == "flange_four_sides" or sides == "y":
                rows_y = _int(f, "rows_y", "los pernos de cada línea a lo ancho")
                pitch_y = r.q(f.get("pitch_y"), Kind.LENGTH, 0.0)
            if config == "flange_four_sides" or sides == "z":
                rows_z = _int(f, "rows_z", "los pernos de cada línea a lo alto")
                pitch_z = r.q(f.get("pitch_z"), Kind.LENGTH, 0.0)
        joint = FlangeJoint(
            bolt=_bolt(data, r), b=r.need(f, "b", "la distancia del tubo a los pernos"),
            width=r.need(f, "width", "el ancho de la brida"),
            depth=0.0 if rnd else r.need(f, "depth", "el alto de la brida"),
            plate_a=SplicePlate(ta, steel.Fy, steel.Fu),
            plate_b=SplicePlate(tb, steel.Fy, steel.Fu), weld_a=wa, weld_b=wb,
            count=count, rows_y=rows_y, rows_z=rows_z, pitch_y=pitch_y, pitch_z=pitch_z,
            slip_critical=bool(bo.get("slip_critical")),
            slip_class=SlipClass(str(bo.get("slip_class") or "A")),
            stiffeners=_stiffeners(data, r))
        return HSSSplice(kind, a, b, flange=joint, **common)
    if kind is HSSSpliceKind.GROOVE:
        g = data.get("groove") or {}
        weld = str(g.get("weld") or "cjp")
        if weld not in ("cjp", "pjp"):
            raise ValueError(f"soldadura desconocida: {weld}")
        pjp = weld == "pjp"
        joint_g = GrooveJoint(
            weld="pjp" if pjp else "cjp",
            throat=r.need(g, "throat", "la garganta efectiva de la PJP", T) if pjp else 0.0,
            FEXX=_fexx(data.get("weld") or {}) if pjp else 0.0,
            transition=bool(g.get("transition", True)))
        return HSSSplice(kind, a, b, groove=joint_g, **common)
    if kind is HSSSpliceKind.BUTT_PLATE:
        p = data.get("butt") or {}
        wa, wb = _welds(data, r)
        joint_p = ButtPlateJoint(
            plate=SplicePlate(r.need(p, "thickness", "el espesor de la placa", T),
                              steel.Fy, steel.Fu),
            width=r.need(p, "width", "el ancho de la placa"),
            depth=0.0 if rnd else r.need(p, "depth", "el alto de la placa"),
            weld_a=wa, weld_b=wb, stiffeners=_stiffeners(data, r))
        return HSSSplice(kind, a, b, butt=joint_p, **common)
    if kind is HSSSpliceKind.SIDE_PLATES:
        return HSSSplice(kind, a, b, side=_side(data, r, steel), **common)
    t = data.get("through") or {}
    joint_t = ThroughPlateJoint(
        plate=SplicePlate(r.need(t, "thickness", "el espesor de la placa pasante", T),
                          steel.Fy, steel.Fu),
        width=r.need(t, "width", "el ancho de la placa pasante"),
        weld_size=r.need(t, "weld_size", "el filete de la placa pasante", T),
        FEXX=_fexx(data.get("weld") or {}),
        weld_length=r.need(t, "weld_length", "el largo de los filetes"),
        gap=r.q(t.get("gap"), Kind.LENGTH, 0.0),
        cross_width=r.q(t.get("cross_width"), Kind.LENGTH, 0.0),
        slot_clearance=r.q(t.get("slot_clearance"), Kind.LENGTH, 1.5875))
    return HSSSplice(kind, a, b, through=joint_t, **common)


def _side(data: dict[str, Any], r: _Reader, steel) -> SidePlateJoint:
    sd = data.get("side") or {}
    faces = str(sd.get("faces") or "both")
    if faces not in FACES:
        raise ValueError(f"caras desconocidas para las cubreplacas: {faces}")
    kind = str(sd.get("bolt_type") or "through")
    if kind not in BOLT_TYPES:
        raise ValueError(f"tipo de perno desconocido: {kind}")
    names = {"z": "de las caras de ancho B", "y": "de las caras de alto H"}

    def pair(p: str) -> SidePlates | None:
        if faces not in ("both", p):
            return None
        what = names[p]
        lines = _int(sd, f"lines_{p}", f"las líneas de pernos {what}")
        return SidePlates(
            plate=SplicePlate(r.need(sd, f"thickness_{p}", f"el espesor de las cubreplacas "
                                     f"{what}", Kind.THICKNESS), steel.Fy, steel.Fu),
            width=r.need(sd, f"width_{p}", f"el ancho de las cubreplacas {what}"),
            rows=_int(sd, f"rows_{p}", f"las filas de pernos {what}", 2),
            spacing=r.need(sd, f"spacing_{p}", f"el paso de los pernos {what}"),
            lev_member=r.need(sd, f"lev_member_{p}", f"la distancia del extremo del tubo a "
                              f"la primera fila {what}"),
            lev_plate=r.need(sd, f"lev_plate_{p}", f"la distancia de la última fila al "
                             f"borde de las cubreplacas {what}"),
            lines=lines,
            gage=r.need(sd, f"gage_{p}", f"el gramil de los pernos {what}") if lines > 1
            else 0.0)

    blind = None
    if kind == "blind":
        blind = BlindBolt(
            shear=r.need(sd, "blind_shear", "la resistencia nominal al corte del perno ciego",
                         Kind.FORCE),
            hole=r.need(sd, "blind_hole", "el agujero del perno ciego"),
            name=_text(sd.get("blind_name")),
            phi=float(sd.get("blind_phi") or 0.75), omega=float(sd.get("blind_omega") or 2.0),
            min_spacing=r.q(sd.get("blind_min_spacing"), Kind.LENGTH, 0.0),
            min_edge=r.q(sd.get("blind_min_edge"), Kind.LENGTH, 0.0))
    return SidePlateJoint(bolt=_bolt(data, r), gap=r.q(sd.get("gap"), Kind.LENGTH, 0.0),
                          plates_z=pair("z"), plates_y=pair("y"), blind=blind)


# -- combinations and checks -------------------------------------------------------------
def _kind(key: str) -> Kind:
    return Kind.MOMENT if key.startswith("M") or key == "T" else Kind.FORCE


@dataclass
class Combination:
    name: str
    method: Method = Method.LRFD
    values: dict[str, float] = field(default_factory=dict)
    """Factored forces by ``CASE_KEYS``."""
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""
    seismic: bool = False
    overstrength: bool = False
    """The seismic effect amplified by Ω0 (the "amplified seismic load" of AISC 341)."""
    capacity: bool = False
    """A capacity combination of AISC 341 (``hss_seismic``), not of the load cases."""

    def forces(self) -> HSSForces:
        return HSSForces(**{k: self.values.get(k, 0.0) for k in CASE_KEYS})

    def any_load(self) -> bool:
        return any(self.values.values())


@dataclass
class ComboResult:
    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results of this combination, when solved."""

    @property
    def all_checks(self) -> list[CheckResult]:
        return self.checks + [c for side in self.fem for c in side.checks]

    @property
    def ok(self) -> bool:
        return all(r.status.value != "ng" for r in self.all_checks)

    @property
    def worst(self) -> CheckResult | None:
        return max((r for r in self.all_checks if r.applicable), key=lambda r: r.ratio,
                   default=None)


@dataclass
class HSSResults:
    combos: list[ComboResult]
    detailing: list[CheckResult] = field(default_factory=list)
    """Bolt spacing and edges, weld sizes and fit, independent of the loads."""
    curve: Any = None
    """The moment-rotation curve (``hss_fem.HSSCurve``), once solved."""
    seismic: list[CheckResult] = field(default_factory=list)
    """AISC 341-22 requirements that are not a combination (``hss_seismic``)."""

    @property
    def ok(self) -> bool:
        return all(r.ok for r in self.combos) and all(
            c.status.value != "ng" for c in self.detailing + self.seismic)

    def all_checks(self) -> list[CheckResult]:
        return [c for r in self.combos for c in r.all_checks] + self.detailing + self.seismic


def case_values(data: dict[str, Any], units: UnitSystem) -> dict[str, dict[str, float]]:
    """Forces of each load case, in N and N·mm."""
    r = _Reader(units)
    return {_text(c.get("name")): {k: r.q(c.get(k), _kind(k), 0.0) for k in CASE_KEYS}
            for c in data.get("cases") or []}


def combinations(data: dict[str, Any], units: UnitSystem) -> list[Combination]:
    """Factored forces of every combination of the load cases."""
    from openfemconex.load_cases import factored, load_combinations

    values = case_values(data, units)
    out = []
    for combo in load_combinations(data.get("cases") or [], data.get("combinations"),
                                   METHODS):
        f = factored(combo, values)
        out.append(Combination(combo.name, combo.method,
                               {k: f.get(k, 0.0) for k in CASE_KEYS},
                               factors=dict(combo.factors), source=combo.source,
                               seismic=combo.seismic, overstrength=combo.overstrength))
    return out


def seismic_data(data: dict[str, Any], conn: HSSSplice, units: UnitSystem):
    """``hss_seismic.HSSSeismic`` of the entry, or None without seismic design (or for
    a beam: AISC 341 §D2.5 is for columns)."""
    from openfemconex import hss_seismic as hs

    s = data.get("seismic") or {}
    system = s.get("system") or ""
    if not system or data.get("member", "column") != "column":
        return None
    if system not in hs.SYSTEMS:
        raise ValueError(f"sistema sísmico desconocido: {system}")
    r = _Reader(units)
    Ry = float(s.get("Ry") or 0.0) or hs.expected_Ry(conn.tube_a.grade)
    if not Ry:
        raise ValueError(f"AISC 341 no da R_y para {conn.tube_a.grade}: escríbalo en el "
                         "diseño sísmico")
    return hs.HSSSeismic(system, Ry,
                         splice_height=r.q(s.get("splice_height"), Kind.LENGTH, 0.0),
                         clear_height=r.q(s.get("clear_height"), Kind.LENGTH, 0.0),
                         story_height=r.q(s.get("story_height"), Kind.LENGTH, 0.0))


def all_combinations(data: dict[str, Any], units: UnitSystem,
                     conn: HSSSplice | None = None) -> list[Combination]:
    """The combinations of the load cases and, with seismic design, the capacity
    combinations of AISC 341-22."""
    from openfemconex import hss_seismic as hs

    conn = conn or build(data, units)
    combos = combinations(data, units)
    s = seismic_data(data, conn, units)
    if s is None:
        return combos
    return combos + hs.capacity_combinations(conn, s, combos)


def check(conn: HSSSplice, c: Combination) -> list[CheckResult]:
    """Limit states of one combination."""
    return check_hss_splice(conn, c.forces(), c.method, c.name)


def run(data: dict[str, Any], units: UnitSystem) -> HSSResults:
    """Analytic checks of every combination and the layout once."""
    from openfemconex import hss_seismic as hs

    conn = build(data, units)
    out = [ComboResult(c, check(conn, c)) for c in all_combinations(data, units, conn)]
    layout = [x.model_copy(update={"combo": DETAIL_COMBO}) for x in detailing_checks(conn)]
    s = seismic_data(data, conn, units)
    seismic = hs.seismic_checks(conn, s, out) if s is not None else []
    return HSSResults(out, layout, seismic=seismic)


def bolt_count(conn: HSSSplice) -> int:
    """Bolts of the joint (side plates: each through bolt counted once)."""
    if conn.kind.flange:
        return len(bolt_positions(conn))
    if conn.side is not None:
        sp = conn.side
        per_face = sum(2 * len(side_bolt_positions(conn, p))
                       for p, pl in (("z", sp.plates_z), ("y", sp.plates_y)) if pl is not None)
        return per_face if sp.blind is None else 2 * per_face
    return 0


def summary(data: dict[str, Any]) -> str:
    """One line for the project tree."""
    config = str(data.get("configuration") or "")
    short, title = CONFIGURATIONS.get(config, ("?", "?"))
    a = _text(data.get("tube_a")) or "?"
    b = _text(data.get("tube_b"))
    tubes = f"{a} / {b}" if b and b.upper() != a.upper() else a
    member = tr(MEMBERS.get(str(data.get("member") or "column"), ""))
    text = f"{member} {tubes}, {short} {tr(title).lower()}"
    if config in BOLTED:
        text += tr(", pernos de {d}", d=(data.get("bolts") or {}).get("bolt_diameter", "?"))
    return text


# -- report ----------------------------------------------------------------------------
def _joint_rows(data: dict[str, Any], conn: HSSSplice) -> list[list[str]]:
    rows: list[list[str]] = []
    w = data.get("weld") or {}
    electrode = w.get("electrode") or "E70XX"
    welds = tr("filete de {a} en el tubo A y {b} en el tubo B, {electrode}, alrededor de todo "
               "el tubo", a=w.get("size_a"), b=_text(w.get("size_b")) or w.get("size_a"),
               electrode=electrode)
    if conn.flange is not None:
        f = data.get("flange") or {}
        bo = data.get("bolts") or {}
        threads = tr("rosca excluida" if bo.get("bolt_threads") == "X" else "rosca incluida")
        n = bolt_count(conn)
        if conn.kind is HSSSpliceKind.ROUND_FLANGE:
            layout = tr("{n} pernos en un círculo a {b} de la cara del tubo A; brida de "
                        "{width} de diámetro", n=n, b=f.get("b"), width=f.get("width"))
        else:
            lines = []
            if conn.flange.rows_y:
                lines.append(tr("{rows} por línea a {pitch} en las dos caras de ancho B",
                                rows=conn.flange.rows_y, pitch=f.get("pitch_y")))
            if conn.flange.rows_z:
                lines.append(tr("{rows} por línea a {pitch} en las dos caras de alto H",
                                rows=conn.flange.rows_z, pitch=f.get("pitch_z")))
            layout = tr("{n} pernos: {lines}, a {b} de la cara del tubo A; brida {width} × "
                        "{depth}", n=n, lines=tr(" y ").join(lines), b=f.get("b"),
                        width=f.get("width"), depth=f.get("depth"))
        thick = f.get("thickness_a")
        thick_b = _text(f.get("thickness_b")) or thick
        rows += [["Bridas", tr("{layout}; espesor {a} (A) y {b} (B), {grade}", layout=layout,
                               a=thick, b=thick_b, grade=data.get("plate_grade"))],
                 ["Pernos", tr("{grade} de {d}, {threads}, agujero {hole}",
                               grade=bo.get("bolt_grade"), d=bo.get("bolt_diameter"),
                               threads=threads, hole=bo.get("hole") or "STD")
                  + (tr("; de deslizamiento crítico, clase {cls}",
                        cls=bo.get("slip_class") or "A")
                     if conn.flange.slip_critical else "")],
                 ["Soldaduras", welds]]
    elif conn.groove is not None:
        g = data.get("groove") or {}
        text = (tr("CJP de penetración completa") if conn.groove.weld == "cjp" else
                tr("PJP con garganta efectiva {throat}, {electrode}", throat=g.get("throat"),
                   electrode=electrode))
        if conn.groove.transition:
            text += tr("; transición biselada si cambia el espesor")
        rows.append(["Soldadura", text])
    elif conn.butt is not None:
        p = data.get("butt") or {}
        size = p.get("width") if conn.tube_a.kind is HSSKind.ROUND else \
            f"{p.get('width')} × {p.get('depth')}"
        rows += [["Placa de tope", f"{size} × {p.get('thickness')}, "
                                   f"{data.get('plate_grade')}"],
                 ["Soldaduras", welds]]
    elif conn.through is not None:
        t = data.get("through") or {}
        cross = (tr(", con una segunda placa en cruz de {width}", width=t.get("cross_width"))
                 if conn.through.cross_width > 0 else "")
        rows += [["Placa pasante", tr("{width} × {t}{cross}, {grade}; separación entre "
                                      "extremos {gap}, holgura de la ranura {clearance}",
                                      width=t.get("width"), t=t.get("thickness"), cross=cross,
                                      grade=data.get("plate_grade"), gap=t.get("gap"),
                                      clearance=t.get("slot_clearance"))],
                 ["Soldaduras", tr("cuatro filetes de {size} × {length} por placa en cada "
                                   "tubo, {electrode}", size=t.get("weld_size"),
                                   length=t.get("weld_length"), electrode=electrode)]]
    elif conn.side is not None:
        rows += _side_rows(data, conn)
    rows += _stiffener_rows(data, conn, electrode)
    return rows


def _side_rows(data: dict[str, Any], conn: HSSSplice) -> list[list[str]]:
    sp = conn.side
    assert sp is not None
    sd = data.get("side") or {}
    bo = data.get("bolts") or {}
    rows: list[list[str]] = []
    for p, pl, where in (("z", sp.plates_z, "en las dos caras de ancho B"),
                         ("y", sp.plates_y, "en las dos caras de alto H")):
        if pl is None:
            continue
        layout = tr("{rows} filas a {spacing} × {lines} líneas", rows=pl.rows,
                    spacing=sd.get(f"spacing_{p}"), lines=pl.lines)
        if pl.lines > 1:
            layout += tr(" a {gage}", gage=sd.get(f"gage_{p}"))
        rows.append(["Cubreplacas", tr(
            "{where}: {width} × {t}, {grade}; en cada tubo {layout}, a {lev} del extremo del "
            "tubo y {lev_p} del borde de la placa", where=tr(where),
            width=sd.get(f"width_{p}"), t=sd.get(f"thickness_{p}"),
            grade=data.get("plate_grade"), layout=layout, lev=sd.get(f"lev_member_{p}"),
            lev_p=sd.get(f"lev_plate_{p}"))])
    threads = tr("rosca excluida" if bo.get("bolt_threads") == "X" else "rosca incluida")
    if sp.blind is None:
        text = tr("{n} pernos pasantes {grade} de {d}, {threads}, agujero {hole}, apriete "
                  "ajustado; cada perno cruza el tubo y une las cubreplacas de dos caras "
                  "opuestas", n=bolt_count(conn), grade=bo.get("bolt_grade"),
                  d=bo.get("bolt_diameter"), threads=threads, hole=bo.get("hole") or "STD")
    else:
        text = tr("{n} pernos ciegos {name} de {d}: resistencia nominal al corte {shear} "
                  "por perno (φ = {phi}, Ω = {omega}) y agujero {hole}, datos del fabricante",
                  n=bolt_count(conn), name=_text(sd.get("blind_name")) or "",
                  d=bo.get("bolt_diameter"), shear=sd.get("blind_shear"),
                  phi=sd.get("blind_phi") or 0.75, omega=sd.get("blind_omega") or 2.0,
                  hole=sd.get("blind_hole"))
    rows.append(["Pernos", text])
    rows.append(["Separación entre tubos", tr("{gap} entre los extremos de los tubos",
                                  gap=sd.get("gap") or "0")])
    return rows


def _stiffener_rows(data: dict[str, Any], conn: HSSSplice, electrode: str
                    ) -> list[list[str]]:
    ribs = stiffener_layout(conn)
    if not ribs:
        return []
    s = data.get("stiffeners") or {}
    grade = _text(s.get("grade")) or data.get("plate_grade")
    where = []
    if conn.flange is not None:
        if s.get("between", True):
            every = int(s.get("every") or 1)
            where.append(tr("entre pernos consecutivos") if every == 1 else
                         tr("entre pernos, uno cada {every} espacios", every=every))
        if s.get("walls") and conn.kind is not HSSSpliceKind.ROUND_FLANGE:
            where.append(tr("en línea con las paredes del tubo"))
        sides = tr("en cada tubo")
    else:
        where.append(tr("{count} por cara", count=s.get("count"))
                     if conn.tube_a.kind is not HSSKind.ROUND
                     else tr("{count} en total", count=s.get("count")))
        sides = tr("en el tubo menor")
    h, ln = _text(s.get("height")), _text(s.get("length"))
    size = tr("alto {height}, largo {length} (DG39 Ec. 4-4, con despuntes de 1 in)",
              height=h or tr("hasta el borde de la placa"), length=ln or "h/tan 30°")

    def weld(v: Any) -> str:
        return tr("filete de {size} a cada lado", size=v) if _text(v) else "CJP"

    return [["Atiezadores",
             tr("{n} cartelas de {t}, {grade}, {sides}, {where}; {size}. Soldadura a la "
                "placa: {plate}; al tubo: {tube}, {electrode}", n=len(ribs),
                t=s.get("thickness"), grade=grade, sides=sides, where=tr(" y ").join(where),
                size=size, plate=weld(s.get("plate_weld")), tube=weld(s.get("member_weld")),
                electrode=electrode)]]


def _data_rows(data: dict[str, Any], conn: HSSSplice) -> list[list[str]]:
    short, title = CONFIGURATIONS[str(data.get("configuration"))]
    a, b = conn.tube_a, conn.tube_b
    member = MEMBERS.get(str(data.get("member") or "column"), "Miembro")
    tubes = (tr("tubo A {a}, tubo B {b}", a=a.name, b=b.name) if b.name != a.name
             else tr("tubo A {a} a los dos lados", a=a.name))
    rows = [["Configuración", f"{short}: {tr(title)}"],
            [member, tr("{tubes}, {grade}; espesor de diseño {t} mm", tubes=tubes,
                        grade=a.grade, t=f"{a.t:.2f}")],
            ["Extremos", "cepillados: la compresión pasa por contacto"
             if conn.finished_ends else "sin contacto: la compresión pasa por las soldaduras"]]
    return rows + _joint_rows(data, conn)


def _loads_blocks(data: dict[str, Any], results: HSSResults, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    values = case_values(data, units)
    rows = [[name, str(c.get("type", "")), *[fmt(values[name][k], _kind(k), units)
                                              for k in CASE_KEYS]]
            for c in data.get("cases") or [] for name in [_text(c.get("name"))]]
    combos = [[r.combo.name, r.combo.method.value,
               combination_text(r.combo.factors) if r.combo.factors else "—",
               *[fmt(r.combo.values.get(k, 0.0), _kind(k), units) for k in CASE_KEYS]]
              for r in results.combos]
    return [
        ("h2", "Cargas"),
        ("p", "Fuerzas en la junta: N axial (tracción positiva), Vy a lo ancho (B), Vz a lo "
              "alto (H), T torsión, My con tracción del lado +z (flexión en el plano del "
              "alto) y Mz con tracción del lado +y.", ""),
        ("table", ["Caso", "Tipo", *CASE_KEYS], rows, set()),
        ("table", ["Combinación", "Método", "Factores", *CASE_KEYS], combos, set()),
    ]


def _fem_blocks(side, units: UnitSystem, figures: dict | None, figure_base: str,
                analytic: list[CheckResult]) -> list:
    """Results, figures and checks of the CalculiX model of one combination, next to the
    analytic design of the same combination (``analytic``)."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block

    r = side.results
    by_id = {c.id: c for c in analytic if c.applicable}

    def ratio(*ids: str) -> str:
        found = [by_id[i].ratio for i in ids if i in by_id]
        return tr("razón {ratio}", ratio=f"{max(found):.2f}") if found else "—"

    rows = []
    if r.bolt_tension:
        rows += [["Tracción del perno más cargado (con palanca)",
                  fmt(max(r.bolt_tension), Kind.FORCE, units),
                  ratio("hss_splice.bolts_tension", "hss_splice.prying_a",
                        "hss_splice.prying_b", "hss_splice.round_plate_a",
                        "hss_splice.round_plate_b", "hss_splice.stiffened_panel_a",
                        "hss_splice.stiffened_panel_b")],
                 ["Cortante del perno más cargado", fmt(max(r.bolt_shear), Kind.FORCE, units),
                  ratio("hss_splice.bolts_shear")],
                 ["Mayor separación entre las bridas", fmt(r.gap, Kind.LENGTH, units), "—"]]
    for w in ("a", "b"):
        if w in r.weld:
            n, v = r.weld[w]
            pn, pv = r.weld_peak.get(w, (n, v))
            rows.append([tr("Soldadura del tubo {tube}: fuerza normal y cortante por unidad "
                            "de largo (recta de ajuste; pico en una estación)",
                            tube=w.upper()),
                         f"{fmt(n, Kind.FORCE_PER_LENGTH, units)}, "
                         f"{fmt(v, Kind.FORCE_PER_LENGTH, units)} "
                         + tr("(pico {n}, {v})", n=fmt(pn, Kind.FORCE_PER_LENGTH, units),
                              v=fmt(pv, Kind.FORCE_PER_LENGTH, units)),
                         ratio(f"hss_splice.weld_{w}")])
    rows += [["Deformación plástica máxima de los tubos (zona de la junta)",
              f"{100 * r.peeq['tubes']:.2f} %", "—"],
             ["Deformación plástica máxima de las placas", f"{100 * r.peeq['plates']:.2f} %",
              "—"],
             *([["Deformación plástica máxima de los atiezadores",
                 f"{100 * r.peeq['stiffeners']:.2f} %", "—"]]
               if "stiffeners" in r.peeq else []),
             *[[tr("Soldadura de los atiezadores del tubo {tube} a la placa: fuerza normal y "
                   "cortante por unidad de largo (media en h_st del más cargado)",
                   tube=w.upper()),
                f"{fmt(n, Kind.FORCE_PER_LENGTH, units)}, "
                f"{fmt(v, Kind.FORCE_PER_LENGTH, units)}",
                ratio(f"hss_splice.stiffener_weld_plate_{w}")]
               for w, (n, v) in sorted(getattr(r, "rib_weld", {}).items())],
             ["Incrementos y tiempo de CalculiX", f"{r.increments}, {r.seconds:.0f} s", "—"]]
    state = ([] if r.converged else
             [("p", tr("El análisis no convergió: llegó al {percent} % de la carga. Los "
                       "resultados son los del último incremento resuelto.",
                       percent=f"{100 * r.fraction:.0f}"), "ng")])
    vtu = getattr(side, "vtu", None)
    figs = [(c, f"{figure_base}{f}") for c, f in (figures or {}).get(
        vtu.name if vtu is not None else "", []) if f]
    out = [("h3", "Modelo CalculiX"), *state,
           ("table", ["Resultado", "FEM", "Diseño analítico"], rows, {1, 2})]
    if figs:
        out.append(("figs", "Resultados del modelo", figs, False))
    out += [("h3", "Verificaciones con demandas del FEM"), _checks_block(side.checks, units)]
    return out


SEISMIC_COMBO = "AISC 341-22"
"""Name of the block of the seismic requirements in the checks table."""
SEISMIC_SYSTEMS = {"SFRS": "columna del sistema sismorresistente (§D2.5)",
                   "SMF": "columna de pórtico especial a momento, SMF (§D2.5 y §E3.6g)"}


def _seismic_blocks(data: dict[str, Any], results: HSSResults, units: UnitSystem) -> list:
    """The seismic design: system, capacity combinations and the requirements that do
    not depend on the loads."""
    from openfemconex.report import _checks_block, _traces_block

    system = (data.get("seismic") or {}).get("system") or ""
    if not system or data.get("member", "column") != "column":
        return []
    names = [r.combo.name for r in results.combos if r.combo.capacity]
    text = tr("Diseño sísmico según AISC 341-22: {system}. Las resistencias requeridas que "
              "vienen de resistencias esperadas se dividen por α_s (1.0 LRFD, 1.5 ASD). ",
              system=tr(SEISMIC_SYSTEMS.get(system, system)))
    text += (tr("Combinaciones de capacidad agregadas: {names} (se verifican como las demás, "
                "más abajo). ", names=", ".join(names)) if names else "")
    text += tr("Las combinaciones del proyecto con la carga sísmica amplificada (Ω0) dan la "
             "resistencia requerida de §D2.5b; agréguelas en Cargas si faltan. Los pernos "
             "del sistema sismorresistente van pretensados en agujeros estándar (§D2.2). "
             "AISC 341 no trata los tubos en §D2.5 ni en §E3.6g: el requisito de "
             "0.5 RyFy por ala de §D2.5b se aplica con cada pared del tubo como un ala, "
             "una adaptación del criterio hecha por el programa (combinación D2.5b).")
    out = [("h2", "Diseño sísmico (AISC 341-22)"), ("p", text, "")]
    if results.seismic:
        out += [_checks_block(results.seismic, units), _traces_block(results.seismic, units)]
    return out


def report_blocks(data: dict[str, Any], results: HSSResults, units: UnitSystem,
                  info: dict[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: dict | None = None) -> list:
    """Calculation report of one HSS splice, as the blocks of ``openfemconex.report``:
    data, layout, loads, the checks of each combination with their traces and the
    common closing."""
    from openfemconex.hss_splice_advice import installation_notes, limitations, recommendations
    from openfemconex.report import (
        _checks_block,
        _traces_block,
        check_title,
        closing_blocks,
        governing,
    )

    conn = build(data, units)
    name = data.get("name") or tr("Empalme de HSS")
    fem_figures = fem_figures or {}
    solved = any(r.fem for r in results.combos) or results.curve is not None
    live = [x for x in results.all_checks() if x.applicable]
    worst = max(live, key=lambda x: x.ratio, default=None)
    short, title = CONFIGURATIONS[str(data.get("configuration"))]
    member = tr("columna" if data.get("member", "column") == "column" else "viga")
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", tr("{name}: empalme de {member} HSS, {short} {title}",
                                   name=name, member=member, short=short,
                                   title=tr(title).lower())),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", tr("AISC 360-22 (Capítulos D a K), Manual AISC 16.ª ed. "
                                 "(Partes 7 y 9) y AISC Design Guide 24, 2.ª ed.")
                   + ("; AISC 341-22" if (data.get("seismic") or {}).get("system")
                      and data.get("member", "column") == "column" else "")),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", "Modelo de elementos finitos con CalculiX y verificaciones analíticas."
         if solved else "Cálculo analítico.", "note"),
        ("verdict", results.ok, tr(". Rige: {check} ({combo}), ratio {ratio}.",
                                   check=check_title(worst), combo=tr(worst.combo),
                                   ratio=f"{worst.ratio:.2f}") if worst else "."),
        ("h2", "Datos"),
        ("table", ["Elemento", "Datos"], _data_rows(data, conn), set()),
    ]
    if picture:
        blocks.append(("figs", "Conexión", [("Vista 3D", f"{figure_base}conexion.png")],
                       False))
    if figures:
        blocks.append(("figs", "Esquemas",
                       [("Configuraciones", f"{figures}/hss_configuraciones.png"),
                        ("Cómo viaja la fuerza", f"{figures}/hss_fuerzas.png")], False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    if results.detailing:
        blocks += [("h2", DETAIL_COMBO),
                   ("p", "Separación y distancias a los bordes de los pernos (§J3.3 a "
                         "§J3.5), espacio para la llave, tamaños mínimos de soldadura "
                         "(Tabla J2.4) y ajuste de las placas. No dependen de las cargas: "
                         "un valor fuera de estos límites es un error de la disposición.",
                    ""),
                   _checks_block(results.detailing, units),
                   _traces_block(results.detailing, units)]
    blocks += _seismic_blocks(data, results, units)
    blocks += _loads_blocks(data, results, units)
    for r in results.combos:
        c = r.combo
        blocks.append(("h2", tr("Combinación {name} ({method})", name=c.name,
                                method=c.method.value)))
        if c.capacity:
            blocks.append(("p", tr("Combinación de capacidad: {source}.", source=tr(c.source)),
                           "note"))
        if r.worst:
            blocks.append(("verdict", r.ok, tr(" · rige: {check} (ratio {ratio})",
                                               check=check_title(r.worst),
                                               ratio=f"{r.worst.ratio:.2f}")))
        for side in r.fem:
            blocks += _fem_blocks(side, units, fem_figures, figure_base, r.checks)
        if not r.fem:
            blocks.append(("p", "Esta combinación no se resolvió con CalculiX: solo tiene "
                                "las verificaciones analíticas.", "note"))
        blocks += [("h3", "Verificaciones analíticas"), _checks_block(r.checks, units),
                   ("h3", "Traza de cálculo"), _traces_block(r.all_checks, units)]
    rows = [[r.combo.name, "Sí" if r.fem else "No",
             governing([x for side in r.fem for x in side.checks]), governing(r.checks),
             "Cumple" if r.ok else "No cumple"] for r in results.combos]
    if results.curve is not None:
        from openfemconex.hss_fem import curve_blocks

        curve = fem_figures.get("curva", "")
        blocks += curve_blocks(results.curve, units, f"{figure_base}{curve}" if curve else "")
    if results.seismic:
        ok = all(c.status.value != "ng" for c in results.seismic)
        rows.insert(0, [SEISMIC_COMBO, "No", "—", governing(results.seismic),
                        "Cumple" if ok else "No cumple"])
    if results.detailing:
        ok = all(c.status.value != "ng" for c in results.detailing)
        rows.insert(0, [DETAIL_COMBO, "No", "—", governing(results.detailing),
                        "Cumple" if ok else "No cumple"])
    blocks += closing_blocks(results.ok, rows, recommendations(results.all_checks()),
                             installation_notes(data, conn), "Requisitos de instalación",
                             limitations(data, conn))
    return blocks


def report_html(data: dict[str, Any], results: HSSResults, units: UnitSystem,
                info: dict[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: dict | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: dict[str, Any], results: HSSResults,
                units: UnitSystem, info: dict[str, Any], figures: str = "",
                picture: bool = False, fem_figures: dict | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    blocks = report_blocks(data, results, units, info, figures, "", picture, fem_figures)
    return write_docx(blocks, path, figure_dir)
