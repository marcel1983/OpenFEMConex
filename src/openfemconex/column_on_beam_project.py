# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Column (W or HSS) supported on the top flange of a W beam, saved in a project file.

An entry of ``openfemconex.connections`` with ``type`` ``column_on_beam`` holds the
configuration (``configuration``, one of :data:`CONFIGURATIONS`), the column
(``column``, a W shape, a rectangular or round HSS or a PIPE of the AISC catalogue, its
steel ``column_grade`` and ``orientation``: ``along`` with its depth d along the beam,
``across`` turned 90°), the column below the beam (``lower_column``, A-4; empty is the
same as the upper one), the beam (``beam``, a W shape, with ``beam_grade``) and its
restraints (block ``beam_side``), the offset of the column axis from the beam web
(``eccentricity``), whether the column end is milled to bear (``milled``) and one block
per part:

* ``plate`` (A-1, A-2, A-4): ``length`` along the beam, ``width`` across it and
  ``thickness``; steel ``plate_grade``.
* ``bolts``: bolt data, ``rows`` along the beam at ``pitch`` and ``columns`` across it
  at ``gage``, centred on the column axis; ``slip_critical`` adds the slip check with
  the pretension of Table J3.1 (class A surface).
* ``weld``: column to plate (or to the beam flange in A-3), ``kind`` ``fillet`` or
  ``cjp``, ``size`` and ``electrode``.
* ``hss_plate`` (B-1, beam of rectangular HSS): the column stands on a plate welded to
  the tube (the ``plate`` block with its ``weld_size``) instead of being welded to it.
* ``stiffeners`` (A-2; optional in A-3 and A-4 with ``use``): bearing stiffeners on
  both sides of the beam web, ``thickness``, ``width`` from the web, ``pairs`` (1 under
  the column axis or 2 under the faces that cross the beam), corner ``clip``, fillet
  ``weld_size`` to the web and ``full_depth``.

The load cases give the column forces at the top of the plate (or at the flange in
A-3), in beam axes (x along the beam, y across it, z up): N (tension positive), V_x,
V_y, M_x (about the beam axis), M_y (in the plane of the beam) and T (about z), plus
the strong-axis moment of the beam at the column ``Mb`` (C_r of §J10.4). In A-4 the
column below has its own forces (keys ending in ``i``) when ``lower_forces`` is set;
otherwise it takes those of the upper column. The analytic checks are those of
OpenConex (:mod:`openconex.connections.column_on_beam.support`).
"""

from __future__ import annotations

import copy
import dataclasses
import datetime as dt
import math
from dataclasses import dataclass, field, replace
from typing import Any

from openconex.connections.column_on_beam.hss_beam import (
    CapPlate,
    ColumnOnHSSBeam,
    HSSBeamSide,
    check_column_on_hss_beam,
    hss_beam_detailing_checks,
)
from openconex.connections.column_on_beam.support import (
    BasePlate,
    BeamForces,
    BeamSide,
    BearingStiffeners,
    BoltGrid,
    ColumnBaseForces,
    ColumnOnBeam,
    ColumnSection,
    ColumnWeld,
    check_column_on_beam,
    detailing_checks,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import BOLTS, ELECTRODES, STEELS
from openconex.core.model import BoltSpec, HoleType, HSSKind, IShape, Threads
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind, UnitSystem

from openfemconex import own_sections
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.end_plate_project import _Reader, _text
from openfemconex.i18n import tr
from openfemconex.own_sections import why
from openfemconex.verdict import CheckSet, passes, summary_row

__all__ = ["CASE_KEYS", "CONFIGURATIONS", "KINDS", "LOWER_KEYS", "METHODS", "TYPE",
           "ColumnOnBeamResults", "Combination", "ComboResult", "build", "case_values",
           "combinations", "kind_of", "new_connection", "report_blocks", "report_docx",
           "report_html", "run", "summary"]

TYPE = "column_on_beam"
P = TYPE
CONFIGURATIONS: dict[str, tuple[str, str]] = {
    "bolted": ("A-1", "Placa base apernada al ala de la viga"),
    "stiffened": ("A-2", "Placa apernada con atiezadores de apoyo"),
    "welded": ("A-3", "Columna soldada al ala de la viga"),
    "through": ("A-4", "Columna arriba y abajo de la viga"),
    "hss": ("B-1", "Columna soldada sobre viga HSS"),
}
"""Configuration: (short name, Spanish title)."""
KINDS: dict[str, str] = {f"column_on_beam_{c}": c for c in CONFIGURATIONS}
"""Keys of the Agregar conexión dialog (and of their icons) and their configuration."""
PLATED = ("bolted", "stiffened", "through")
ORIENTATIONS = {"along": "alma (d) a lo largo de la viga", "across": "girada 90°"}
UPPER_KEYS = ("N", "Vx", "Vy", "Mx", "My", "T")
LOWER_KEYS = tuple(f"{k}i" for k in UPPER_KEYS)
CASE_KEYS = (*UPPER_KEYS, "Mb", "Nb", *LOWER_KEYS)
"""Column forces at the plate, beam moment at the column and forces of the column below
(A-4)."""
METHODS = ("LRFD", "ASD")
HOLES = {"STD": HoleType.STANDARD, "OVS": HoleType.OVERSIZED, "SSL": HoleType.SHORT_SLOT}

_BOLTS = {"bolt_diameter": "3/4 in", "bolt_grade": "ASTM F3125 Gr. A325",
          "bolt_threads": "N", "hole": "STD", "slip_critical": False,
          "rows": 2, "columns": 2, "pitch": "13 in", "gage": "4 in"}
_PLATE = {"length": "16 in", "width": "12 in", "thickness": "1 in", "weld_size": "5/16 in"}
_WELD = {"kind": "fillet", "size": "5/16 in", "electrode": "E70XX"}
_STIFF = {"use": False, "thickness": "5/8 in", "width": "3 1/4 in", "pairs": 2,
          "clip": "3/4 in", "weld_size": "1/4 in", "full_depth": True}
_BEAM_SIDE = {"end_distance": "", "flanges_braced": False, "unbraced_length": "10 ft",
              "loaded_flange_restrained": True, "torsion_span": "20 ft",
              "torsion_position": ""}

BASE: dict[str, Any] = {
    "type": TYPE, "name": "Columna sobre viga", "configuration": "bolted",
    "column": "W10X49", "column_grade": "", "orientation": "along", "lower_column": "",
    "beam": "W18X50", "beam_grade": "", "beam_side": dict(_BEAM_SIDE),
    "eccentricity": "0 in", "milled": False, "plate_grade": "ASTM A572 Gr. 50",
    "plate": dict(_PLATE), "bolts": dict(_BOLTS), "weld": dict(_WELD),
    "stiffeners": dict(_STIFF), "lower_forces": False, "curve": False, "curve_axes": "y",
    "tilt_x": 0.0, "tilt_y": 0.0, "hss_plate": False,
    "cases": [{"name": "D", "type": "D", "N": "-200 kN", "My": "15 kN·m", "Mb": "60 kN·m"},
              {"name": "L", "type": "L", "N": "-250 kN", "My": "25 kN·m", "Vx": "15 kN",
               "Mb": "80 kN·m"},
              {"name": "W", "type": "W", "N": "120 kN", "My": "40 kN·m", "Vx": "30 kN",
               "Vy": "10 kN"}],
    "combinations": {"methods": ["LRFD"]},
}

TEMPLATES: dict[str, dict[str, Any]] = {
    "stiffened": {
        "stiffeners": {**_STIFF, "use": True},
        "cases": [{"name": "D", "type": "D", "N": "-350 kN", "My": "8 kN·m",
                   "Mb": "120 kN·m"},
                  {"name": "L", "type": "L", "N": "-420 kN", "My": "12 kN·m", "Vx": "15 kN",
                   "Mb": "150 kN·m"}]},
    "welded": {
        "column": "HSS6X6X1/2", "beam_side": {**_BEAM_SIDE, "flanges_braced": True},
        "weld": {**_WELD, "size": "3/8 in"},
        "cases": [{"name": "D", "type": "D", "N": "-130 kN", "My": "4 kN·m"},
                  {"name": "L", "type": "L", "N": "-170 kN", "My": "6 kN·m",
                   "Vx": "10 kN"}]},
    "hss": {
        "column": "HSS6X6X1/2", "beam": "HSS12X8X1/2",
        "beam_side": {**_BEAM_SIDE, "flanges_braced": True},
        "plate": {"length": "10 in", "width": "10 in", "thickness": "1 in",
                  "weld_size": "5/16 in"},
        "weld": {**_WELD, "size": "7/16 in"},
        "cases": [{"name": "D", "type": "D", "N": "-120 kN", "My": "4 kN·m",
                   "Mb": "40 kN·m"},
                  {"name": "L", "type": "L", "N": "-150 kN", "My": "6 kN·m", "Vx": "10 kN",
                   "Mb": "50 kN·m"}]},
    "through": {
        "stiffeners": {**_STIFF, "use": True},
        "cases": [{"name": "D", "type": "D", "N": "-300 kN", "My": "6 kN·m"},
                  {"name": "L", "type": "L", "N": "-400 kN", "My": "10 kN·m",
                   "Vx": "12 kN"}]},
}
"""What each configuration changes in :data:`BASE`: a new connection that passes."""


def new_connection(name: str = "", kind: str = "column_on_beam_bolted") -> dict[str, Any]:
    config = KINDS.get(kind, kind if kind in CONFIGURATIONS else "bolted")
    data = copy.deepcopy(BASE)
    data.update(copy.deepcopy(TEMPLATES.get(config, {})))
    data["configuration"] = config
    if name:
        data["name"] = name
    return data


def kind_of(data: dict[str, Any]) -> str:
    """Key of the Agregar conexión dialog (and of its icon) of an entry."""
    config = str(data.get("configuration") or "bolted")
    return f"column_on_beam_{config}" if config in CONFIGURATIONS else \
        "column_on_beam_bolted"


def is_hss(data: dict[str, Any]) -> bool:
    """Whether the beam is a rectangular HSS (B-1)."""
    return str(data.get("configuration") or "") == "hss"


def hss_plate(data: dict[str, Any]) -> bool:
    """B-1 with the column on a plate welded to the tube."""
    return is_hss(data) and bool(data.get("hss_plate"))


def stiffened(data: dict[str, Any]) -> bool:
    """Whether the entry has bearing stiffeners (always in A-2, never in A-1)."""
    config = str(data.get("configuration") or "bolted")
    if config == "stiffened":
        return True
    if config in ("bolted", "hss"):
        return False
    return bool((data.get("stiffeners") or {}).get("use"))


# -- model ------------------------------------------------------------------------------
def _steel(grade: str, what: str):
    if grade not in STEELS:
        raise ValueError(f"acero desconocido para {what}: {grade}")
    return STEELS[grade]


def _row(name: str, what: str):
    label = _text(name).upper().replace(" ", "")
    try:
        return aisc_shapes().get(label)
    except Exception as exc:
        raise ValueError(f"perfil no válido para {what}: {name}{why(name)}") from exc


def _column(name: str, grade: str, what: str):
    row = _row(name, what)
    if row.type in ("W", "M", "S", "HP"):
        grade = grade or "ASTM A992"
    elif row.type in ("HSS", "PIPE"):
        rnd = row.properties.get("OD") is not None
        grade = grade or ("ASTM A500 Gr. C (round)" if rnd else
                          "ASTM A500 Gr. C (rectangular)")
    else:
        raise ValueError(f"{what} debe ser un perfil W, HSS o PIPE: {name}")
    _steel(grade, what)
    return row.to_column(grade)


def _beam(name: str, grade: str) -> IShape:
    row = _row(name, "la viga")
    if row.type not in ("W", "M", "S", "HP"):
        raise ValueError(f"la viga debe ser un perfil W: {name}")
    grade = grade or "ASTM A992"
    _steel(grade, "la viga")
    return row.to_ishape(grade)


def _hss_beam(name: str, grade: str) -> HSSBeamSide:
    row = _row(name, "la viga")
    if row.type != "HSS" or row.properties.get("OD") is not None:
        raise ValueError(f"la viga debe ser un HSS rectangular o cuadrado: {name}")
    grade = grade or "ASTM A500 Gr. C (rectangular)"
    _steel(grade, "la viga")
    return HSSBeamSide(row.to_column(grade))  # type: ignore[arg-type]


def _fexx(block: dict[str, Any]) -> float:
    name = block.get("electrode") or "E70XX"
    if name not in ELECTRODES:
        raise ValueError(f"electrodo desconocido: {name}")
    return ELECTRODES[name].FEXX


def _int(block: dict[str, Any], key: str, label: str, low: int = 1) -> int:
    value = block.get(key)
    n = int(value) if value not in (None, "") else low
    if n < low:
        raise ValueError(f"{label} debe ser al menos {low}")
    return n


def _bolt(b: dict[str, Any], r: _Reader) -> BoltSpec:
    grade = b.get("bolt_grade") or "ASTM F3125 Gr. A325"
    if grade not in BOLTS:
        raise ValueError(f"grado de perno desconocido: {grade}")
    hole = HOLES.get(str(b.get("hole") or "STD"))
    if hole is None:
        raise ValueError(f"tipo de agujero desconocido: {b.get('hole')}")
    return BoltSpec(diameter=r.need(b, "bolt_diameter", "el diámetro de los pernos"),
                    grade=grade, threads=Threads(b.get("bolt_threads") or "N"), hole=hole)


def _pretension(bolt: BoltSpec) -> float:
    """T_b of Table J3.1 (group 120 or 150 by the bolt grade)."""
    from openconex.core.bolting import min_pretension
    from openconex.units import from_internal, to_internal

    group = 150 if bolt.material.Fnt > to_internal(100.0, "ksi", Kind.STRESS) else 120
    return min_pretension(from_internal(bolt.diameter, Kind.LENGTH, "in"), group)


def _optional(r: _Reader, value: Any) -> float | None:
    return r.q(value, Kind.LENGTH) if _text(value) else None


@dataclass(frozen=True)
class TiltedColumnOnBeam(ColumnOnBeam):
    """A column on a beam whose (upper) column leans ``tilt_x`` and ``tilt_y`` degrees
    from the vertical in the x-z and y-z elevations (the convention of the inclined
    base plate column). ``column`` is its footprint on the plate (the section stretched
    by the cut, :func:`openfemconex.model.footprint_matrix`), ``true_column`` the shape
    itself, and the weld size the one of a square fillet with the throat of the skewed
    T-joint (``weld_dihedral``, the acute dihedral angle ψ)."""

    tilt_x: float = 0.0
    tilt_y: float = 0.0
    true_column: ColumnSection | None = None
    weld_size: float = 0.0
    """Leg w of the fillet as given (``weld.size`` holds the equivalent one)."""
    weld_dihedral: float = 90.0


@dataclass(frozen=True)
class TiltedColumnOnHSSBeam(ColumnOnHSSBeam):
    """An inclined column on a rectangular HSS beam: as :class:`TiltedColumnOnBeam`
    (``true_column`` and ``branch_sin`` are fields of the engine model)."""

    tilt_x: float = 0.0
    tilt_y: float = 0.0
    weld_size: float = 0.0
    weld_dihedral: float = 90.0


TILTED = (TiltedColumnOnBeam, TiltedColumnOnHSSBeam)
"""Models of an inclined column."""


def tilt(data: dict[str, Any]) -> tuple[float, float]:
    """(tilt_x, tilt_y) of the upper column [degrees]."""
    def angle(key: str) -> float:
        value = data.get(key)
        if value is None:
            return 0.0
        try:
            return float(str(value).replace("°", "").strip() or 0.0)
        except ValueError as exc:
            raise ValueError(f"inclinación de la columna no válida: {value}") from exc

    return angle("tilt_x"), angle("tilt_y")


def is_tilted(data: dict[str, Any]) -> bool:
    return any(abs(a) > 1e-9 for a in tilt(data))


def _skewed_throat(size: float, dihedral: float, both_sides: bool) -> float:
    """Throat of an equal-leg fillet in a skewed T-joint of acute dihedral ψ: w cos(ψ/2)
    on the acute side and w sin(ψ/2) on the obtuse one; the mean with fillets on both
    faces (a W), the smaller with one (an HSS welded from outside)."""
    psi = math.radians(dihedral)
    a, b = math.cos(psi / 2), math.sin(psi / 2)
    return size * ((a + b) / 2 if both_sides else min(a, b))


def _tilted(conn, tx: float, ty: float):
    """The model of an inclined column (see TiltedColumnOnBeam)."""
    from openfemconex.model import MAX_TILT, footprint_matrix, wall_dihedrals

    if max(abs(tx), abs(ty)) > MAX_TILT + 1e-9:
        raise ValueError(f"la inclinación de la columna está limitada a {MAX_TILT:g}° por "
                         "eje")
    if conn.through:
        raise ValueError("la columna inclinada no se combina con A-4 (columna arriba y "
                         "abajo de la viga)")
    col = conn.column
    angles = wall_dihedrals(tx, ty)
    psi = angles["pipe"] if col.is_round else min(angles["x"], angles["y"])
    if psi < 90.0 - MAX_TILT - 1e-6:
        raise ValueError("una pared de la columna forma con la placa un ángulo diedro menor "
                         f"que {90 - MAX_TILT:g}°: la soldadura de filete en una unión en T "
                         "oblicua no es precalificada (AWS D1.1)")
    footprint = col
    if not col.is_round:
        (a, _), (_, e) = footprint_matrix(tx, ty)
        along, across = (a, e) if col.web_along_beam else (e, a)
        shape = col.shape.model_copy(update={"d": col.shape.d * abs(along),
                                             "bf": col.shape.bf * abs(across)})
        footprint = replace(col, shape=shape)
    w = conn.weld
    size = w.size
    if w.kind == "fillet":
        te = _skewed_throat(w.size, psi, col.is_w)
        w = replace(w, size=te * math.sqrt(2))
    if isinstance(conn, ColumnOnHSSBeam):
        from openfemconex.model import column_axes

        fields = {f.name: getattr(conn, f.name) for f in dataclasses.fields(ColumnOnHSSBeam)}
        fields.update(column=footprint, weld=w, true_column=col,
                      branch_sin=abs(column_axes(tx, ty)[2][2]))
        try:
            return TiltedColumnOnHSSBeam(**fields, tilt_x=tx, tilt_y=ty, weld_size=size,
                                         weld_dihedral=psi)
        except ValueError as exc:
            raise ValueError(_SPANISH.get(str(exc), str(exc))) from exc
    fields = {f.name: getattr(conn, f.name) for f in dataclasses.fields(ColumnOnBeam)}
    fields.update(column=footprint, weld=w)
    return TiltedColumnOnBeam(**fields, tilt_x=tx, tilt_y=ty, true_column=col,
                              weld_size=size, weld_dihedral=psi)


def build(data: dict[str, Any], units: UnitSystem) -> ColumnOnBeam | ColumnOnHSSBeam:
    """The OpenConex model of a project entry (``TiltedColumnOnBeam`` when the column
    is inclined)."""
    conn = _build(data, units)
    if is_tilted(data):
        try:
            return _tilted(conn, *tilt(data))
        except ValueError as exc:
            raise ValueError(_SPANISH.get(str(exc), str(exc))) from exc
    return conn


def _weld(data: dict[str, Any], r: _Reader) -> ColumnWeld:
    w = data.get("weld") or {}
    kind = str(w.get("kind") or "fillet")
    if kind not in ("fillet", "cjp"):
        raise ValueError(f"soldadura desconocida: {kind}")
    return ColumnWeld("cjp" if kind == "cjp" else "fillet",
                      0.0 if kind == "cjp" else r.need(w, "size", "el filete de la columna",
                                                       Kind.THICKNESS), _fexx(w))


def _build_hss(data: dict[str, Any], r: _Reader) -> ColumnOnHSSBeam:
    """B-1: the column on a rectangular HSS beam."""
    grade = _text(data.get("column_grade"))
    along = str(data.get("orientation") or "along") != "across"
    column = ColumnSection(_column(data.get("column") or "", grade, "la columna"), along)
    beam = _hss_beam(data.get("beam") or "", _text(data.get("beam_grade")))
    s = data.get("beam_side") or {}
    beam = HSSBeamSide(beam.shape, end_distance=_optional(r, s.get("end_distance")))
    plate = None
    if hss_plate(data):
        steel = _steel(data.get("plate_grade") or "ASTM A572 Gr. 50", "las placas")
        p = data.get("plate") or {}
        plate = CapPlate(r.need(p, "length", "el largo de la placa"),
                         r.need(p, "width", "el ancho de la placa"),
                         r.need(p, "thickness", "el espesor de la placa", Kind.THICKNESS),
                         steel.Fy, steel.Fu,
                         r.need(p, "weld_size", "el filete de la placa al tubo",
                                Kind.THICKNESS), _fexx(data.get("weld") or {}))
    if r.q(data.get("eccentricity"), Kind.LENGTH, 0.0):
        raise ValueError("sobre una viga HSS la columna va centrada: excentricidad 0")
    try:
        return ColumnOnHSSBeam(column, beam, _weld(data, r), plate,
                               milled=bool(data.get("milled")))
    except ValueError as exc:
        raise ValueError(_SPANISH.get(str(exc), str(exc))) from exc


def _build(data: dict[str, Any], units: UnitSystem) -> ColumnOnBeam | ColumnOnHSSBeam:
    r = _Reader(units)
    config = str(data.get("configuration") or "bolted")
    if config not in CONFIGURATIONS:
        raise ValueError(f"configuración desconocida: {config}")
    if config == "hss":
        return _build_hss(data, r)
    T = Kind.THICKNESS
    grade = _text(data.get("column_grade"))
    along = str(data.get("orientation") or "along") != "across"
    column = ColumnSection(_column(data.get("column") or "", grade, "la columna"), along)
    lower = None
    if config == "through" and _text(data.get("lower_column")):
        lower = ColumnSection(_column(data["lower_column"], grade, "la columna inferior"),
                              along)
    s = data.get("beam_side") or {}
    braced = bool(s.get("flanges_braced"))
    beam = BeamSide(
        _beam(data.get("beam") or "", _text(data.get("beam_grade"))),
        end_distance=_optional(r, s.get("end_distance")),
        flanges_braced_at_load=braced,
        unbraced_length=None if braced else _optional(r, s.get("unbraced_length")),
        loaded_flange_restrained=bool(s.get("loaded_flange_restrained", True)),
        torsion_span=_optional(r, s.get("torsion_span")),
        torsion_position=_optional(r, s.get("torsion_position")))
    w = data.get("weld") or {}
    weld = _weld(data, r)
    plate_steel = _steel(data.get("plate_grade") or "ASTM A572 Gr. 50", "las placas")
    plate = bolts = None
    if config in PLATED:
        p = data.get("plate") or {}
        plate = BasePlate(r.need(p, "length", "el largo de la placa"),
                          r.need(p, "width", "el ancho de la placa"),
                          r.need(p, "thickness", "el espesor de la placa", T),
                          plate_steel.Fy, plate_steel.Fu)
        b = data.get("bolts") or {}
        spec = _bolt(b, r)
        slip = bool(b.get("slip_critical"))
        rows = _int(b, "rows", "las filas de pernos a lo largo de la viga")
        columns = _int(b, "columns", "las columnas de pernos a lo ancho", 2)
        bolts = BoltGrid(spec, rows, columns,
                         r.need(b, "pitch", "el paso a lo largo de la viga") if rows > 1
                         else 0.0, r.need(b, "gage", "el gramil a lo ancho"),
                         slip_critical=slip, pretension=_pretension(spec) if slip else 0.0)
        if rows == 1:
            raise ValueError("los pernos deben quedar fuera de la columna a lo largo de la "
                             "viga: use al menos dos filas")
    stiff = None
    if stiffened(data):
        t = data.get("stiffeners") or {}
        pairs = _int(t, "pairs", "los pares de atiezadores")
        if pairs not in (1, 2):
            raise ValueError("los atiezadores van en 1 o 2 pares")
        stiff = BearingStiffeners(
            r.need(t, "thickness", "el espesor de los atiezadores", T),
            r.need(t, "width", "el ancho de los atiezadores"), plate_steel.Fy,
            pairs=1 if pairs == 1 else 2, clip=r.q(t.get("clip"), Kind.LENGTH, 0.0),
            weld_size=r.q(t.get("weld_size"), T, 0.0), FEXX=_fexx(w),
            full_depth=bool(t.get("full_depth", True)))
    try:
        return ColumnOnBeam(column, beam, weld, plate, bolts, stiff, through=config == "through",
                            lower_column=lower,
                            eccentricity=r.q(data.get("eccentricity"), Kind.LENGTH, 0.0),
                            milled=bool(data.get("milled")))
    except ValueError as exc:
        raise ValueError(_SPANISH.get(str(exc), str(exc))) from exc


_SPANISH = {
    "the column does not fit on the base plate":
        "la columna no cabe en la placa: agrande el largo o el ancho de la placa",
    "at least two bolt columns across the beam are needed":
        "se necesitan al menos dos columnas de pernos a lo ancho de la viga",
    "the bolts must lie outside the column footprint along the beam":
        "los pernos deben quedar fuera de la columna a lo largo de la viga: aumente el paso",
    "the lower column does not fit on the base plate":
        "la columna inferior no cabe en la placa",
    "the bolts must lie outside the lower column footprint":
        "los pernos deben quedar fuera de la columna inferior: aumente el paso",
    "give the weld of the plate to the tube": "falta el filete de la placa al tubo",
}


# -- combinations and checks -------------------------------------------------------------
def _kind(key: str) -> Kind:
    return Kind.MOMENT if key.startswith("M") or key.startswith("T") else Kind.FORCE


@dataclass
class Combination:
    name: str
    method: Method = Method.LRFD
    values: dict[str, float] = field(default_factory=dict)
    """Factored forces by ``CASE_KEYS``."""
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""
    lower_forces: bool = False
    """The column below has its own forces (keys ending in ``i``)."""

    def forces(self) -> ColumnBaseForces:
        return ColumnBaseForces(**{k: self.values.get(k, 0.0) for k in UPPER_KEYS})

    def lower(self) -> ColumnBaseForces | None:
        if not self.lower_forces:
            return None
        return ColumnBaseForces(**{k: self.values.get(f"{k}i", 0.0) for k in UPPER_KEYS})

    def beam(self) -> BeamForces:
        return BeamForces(self.values.get("Mb", 0.0), self.values.get("Nb", 0.0))

    def any_load(self) -> bool:
        return any(self.values.values())


@dataclass
class ComboResult(CheckSet):
    """One combination: the verdict rule of :mod:`openfemconex.verdict` (analytic and
    FEM together, any failure fails)."""

    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results of this combination, when solved."""


@dataclass
class ColumnOnBeamResults:
    combos: list[ComboResult]
    detailing: list[CheckResult] = field(default_factory=list)
    """Bolt spacing and edges, holes clear of the web fillet, stiffener proportions."""
    curves: list = field(default_factory=list)
    """Moment-rotation curves (``cb_fem.CBCurve``), once solved."""

    @property
    def ok(self) -> bool:
        return all(r.ok for r in self.combos) and passes(self.detailing)

    def all_checks(self) -> list[CheckResult]:
        return [c for r in self.combos for c in r.all_checks] + self.detailing


def wants_curve(data: dict[str, Any]) -> bool:
    """Whether "Resolver" adds the moment-rotation curves (``curve``)."""
    return bool(data.get("curve"))


def curve_axes(data: dict[str, Any]) -> tuple[str, ...]:
    """Axes of the curves: ``curve_axes`` "y", "x" or "xy"."""
    from openfemconex.cb_fem import curve_axes as axes

    return axes(data)


def lower_forces(data: dict[str, Any]) -> bool:
    """Whether the column below has its own load columns (A-4 only)."""
    return str(data.get("configuration")) == "through" and bool(data.get("lower_forces"))


def case_values(data: dict[str, Any], units: UnitSystem) -> dict[str, dict[str, float]]:
    """Forces of each load case, in N and N·mm."""
    r = _Reader(units)
    return {_text(c.get("name")): {k: r.q(c.get(k), _kind(k), 0.0) for k in CASE_KEYS}
            for c in data.get("cases") or []}


def combinations(data: dict[str, Any], units: UnitSystem) -> list[Combination]:
    """Factored forces of every combination of the load cases."""
    from openfemconex.load_cases import factored, load_combinations

    values = case_values(data, units)
    own = lower_forces(data)
    out = []
    for combo in load_combinations(data.get("cases") or [], data.get("combinations"),
                                   METHODS):
        f = factored(combo, values)
        out.append(Combination(combo.name, combo.method,
                               {k: f.get(k, 0.0) for k in CASE_KEYS},
                               factors=dict(combo.factors), source=combo.source,
                               lower_forces=own))
    return out


def beam_axes(conn: ColumnOnBeam, forces: ColumnBaseForces) -> ColumnBaseForces:
    """Forces of an inclined column, given in its own axes (N along the axis, V_x and
    V_y across it, M_x, M_y about x_l and y_l, T about the axis) at the point of the axis
    on the top of the plate, in beam axes at the same point; unchanged for a vertical
    column."""
    tx, ty = getattr(conn, "tilt_x", 0.0), getattr(conn, "tilt_y", 0.0)
    if not (tx or ty):
        return forces
    from openfemconex.model import column_axes

    x, y, z = column_axes(tx, ty)
    f = forces
    F = [f.Vx * x[i] + f.Vy * y[i] + f.N * z[i] for i in range(3)]
    M = [f.Mx * x[i] + f.My * y[i] + f.T * z[i] for i in range(3)]
    return ColumnBaseForces(N=F[2], Vx=F[0], Vy=F[1], Mx=M[0], My=M[1], T=M[2])


def _skew_steps(conn: ColumnOnBeam, r: CheckResult) -> CheckResult:
    """The fillet of an inclined column in the trace of its weld check."""
    from openconex.kernel.design import Calc

    c = Calc(Method.LRFD, r.combo)
    clause = "AWS D1.1 (unión en T oblicua)"
    psi = c.step(r"\psi", r"\text{ángulo diedro agudo pared-placa}", conn.weld_dihedral,
                 clause=clause, tilt_x=(conn.tilt_x, Kind.DIMENSIONLESS),
                 tilt_y=(conn.tilt_y, Kind.DIMENSIONLESS))
    both = conn.true_column.is_w
    te = c.step("t_e", r"w\,[\cos(\psi/2) + \sin(\psi/2)]/2" if both
                else r"w\,\min[\cos(\psi/2), \sin(\psi/2)]",
                _skewed_throat(conn.weld_size, psi, both), Kind.THICKNESS, clause,
                w=(conn.weld_size, Kind.THICKNESS))
    c.step("w_{eq}", r"\sqrt{2}\,t_e", te * math.sqrt(2), Kind.THICKNESS, clause)
    return r.model_copy(update={"steps": tuple(c.steps) + tuple(r.steps)})


def check(conn: ColumnOnBeam | ColumnOnHSSBeam, c: Combination) -> list[CheckResult]:
    """Limit states of one combination (the forces of an inclined column projected on
    the beam axes)."""
    if isinstance(conn, ColumnOnHSSBeam):
        out = check_column_on_hss_beam(conn, beam_axes(conn, c.forces()), c.method, c.name,
                                       c.beam())
    else:
        out = check_column_on_beam(conn, beam_axes(conn, c.forces()), c.method, c.name,
                                   beam=c.beam(), lower=c.lower())
    if isinstance(conn, TILTED) and conn.weld.kind == "fillet":
        out = [_skew_steps(conn, r) if r.id == f"{P}.column_weld" else r for r in out]
    return out


def run(data: dict[str, Any], units: UnitSystem) -> ColumnOnBeamResults:
    """Analytic checks of every combination and the layout once."""
    conn = build(data, units)
    out = [ComboResult(c, check(conn, c)) for c in combinations(data, units)]
    rules = (hss_beam_detailing_checks(conn) if isinstance(conn, ColumnOnHSSBeam)
             else detailing_checks(conn))
    layout = [x.model_copy(update={"combo": DETAIL_COMBO}) for x in rules]
    return ColumnOnBeamResults(out, layout)


def summary(data: dict[str, Any]) -> str:
    """One line for the project tree."""
    config = str(data.get("configuration") or "")
    short, title = CONFIGURATIONS.get(config, ("?", "?"))
    col = _text(data.get("column")) or "?"
    beam = _text(data.get("beam")) or "?"
    title = tr(title)
    text = tr("{col} sobre {beam}, {short} {title}", col=col, beam=beam, short=short,
              title=title[:1].lower() + title[1:])
    try:
        tx, ty = tilt(data)
    except ValueError:
        tx = ty = 0.0
    if tx or ty:
        text += tr(", inclinada {tx}° / {ty}°", tx=f"{tx:g}", ty=f"{ty:g}")
    if config in PLATED:
        b = data.get("bolts") or {}
        try:
            n = int(b.get("rows") or 0) * int(b.get("columns") or 0)
        except (TypeError, ValueError):
            n = 0
        text += tr(", {n} pernos de {d}", n=n, d=b.get("bolt_diameter", "?"))
    return text


# -- report ----------------------------------------------------------------------------
def _data_rows(data: dict[str, Any], conn: ColumnOnBeam) -> list[list[str]]:
    short, title = CONFIGURATIONS[str(data.get("configuration"))]
    col = conn.column
    orient = tr(ORIENTATIONS["along" if col.web_along_beam else "across"])
    rows = [["Configuración", f"{short}: {tr(title)}"],
            ["Columna", f"{col.shape.name}, {col.shape.grade}"
             + ("" if col.is_round else f"; {orient}")
             + tr("; huella {length} × {width} mm (a lo largo × a lo ancho)",
                  length=f"{col.length:.0f}", width=f"{col.width:.0f}")]]
    if isinstance(conn, TILTED):
        true = conn.true_column
        rows.append(["Columna inclinada",
                     tr("{tx}° en la elevación x-z y {ty}° en la y-z (con la vertical); "
                        "sección {length} × {width} mm perpendicular al eje. Las fuerzas "
                        "de las cargas están en ejes de la columna y se proyectan a los de "
                        "la viga en la placa; ángulo diedro agudo de la soldadura "
                        "ψ = {psi}°.", tx=f"{conn.tilt_x:g}", ty=f"{conn.tilt_y:g}",
                        length=f"{true.length:.0f}", width=f"{true.width:.0f}",
                        psi=f"{conn.weld_dihedral:.1f}")])
    if isinstance(conn, ColumnOnHSSBeam):
        return rows + _hss_rows(data, conn)
    if conn.through:
        low = conn.lower_column or col
        rows.append(["Columna inferior", tr("{name} (la misma de arriba)", name=low.shape.name)
                     if conn.lower_column is None else low.shape.name])
    b = conn.beam
    s = data.get("beam_side") or {}
    restraint = ("alas arriostradas lateralmente en la columna" if b.flanges_braced_at_load
                 else tr("largo no arriostrado de las alas {length}",
                         length=_text(s.get("unbraced_length")))
                 if b.unbraced_length is not None else "alas sin arriostrar declaradas")
    torsion = (tr("restricciones a torsión a {span}", span=_text(s.get("torsion_span")))
               if b.torsion_span is not None else "sin restricciones a torsión declaradas")
    end = (tr("columna a {distance} del extremo de la viga",
              distance=_text(s.get("end_distance")))
           if b.end_distance is not None else "columna en el vano")
    rows.append(["Viga", f"{b.shape.name}, {b.shape.grade}; {tr(end)}; {tr(restraint)}; "
                         f"{tr(torsion)}"])
    if conn.eccentricity:
        rows.append(["Excentricidad", tr("{e} del eje de la columna al alma de la viga",
                                         e=_text(data.get("eccentricity")))])
    rows.append(["Extremo de la columna", "cepillado: la compresión pasa por contacto"
                 if conn.milled else "sin cepillar: la compresión pasa por la soldadura"])
    w = data.get("weld") or {}
    rows.append(["Soldadura de la columna", "CJP de penetración completa"
                 if conn.weld.kind == "cjp" else
                 tr("filete de {size} alrededor de la columna, {electrode}",
                    size=w.get("size"), electrode=w.get("electrode") or "E70XX")])
    if conn.plate is not None and conn.bolts is not None:
        p = data.get("plate") or {}
        bo = data.get("bolts") or {}
        threads = tr("rosca excluida" if bo.get("bolt_threads") == "X" else "rosca incluida")
        rows += [["Placa base", f"{p.get('length')} × {p.get('width')} × "
                                f"{p.get('thickness')}, {data.get('plate_grade')}"],
                 ["Pernos", tr("{n} {grade} de {d}: {rows} filas a {pitch} a lo largo de "
                               "la viga y {cols} a {gage} a lo ancho; {threads}, agujero "
                               "{hole}", n=conn.bolts.count, grade=bo.get("bolt_grade"),
                               d=bo.get("bolt_diameter"), rows=conn.bolts.rows,
                               pitch=bo.get("pitch"), cols=conn.bolts.columns,
                               gage=bo.get("gage"), threads=threads,
                               hole=bo.get("hole") or "STD")
                  + (tr("; de deslizamiento crítico, clase A") if conn.bolts.slip_critical
                     else "")]]
    if conn.stiffeners is not None:
        t = data.get("stiffeners") or {}
        st = conn.stiffeners
        rows.append(["Atiezadores de apoyo",
                     tr("{n} pares de {width} × {t}, recorte {clip}" if st.pairs == 2 else
                        "{n} par de {width} × {t}, recorte {clip}", n=st.pairs,
                        width=t.get("width"), t=t.get("thickness"), clip=t.get("clip"))
                     + ", " + tr("altura completa" if st.full_depth else "media altura")
                     + (tr(", filete de {size} al alma", size=t.get("weld_size"))
                        if st.weld_size else "")
                     + f", {data.get('plate_grade')}"])
    return rows


def _hss_rows(data: dict[str, Any], conn: ColumnOnHSSBeam) -> list[list[str]]:
    b = conn.beam
    s = data.get("beam_side") or {}
    end = (tr("columna a {distance} del extremo de la viga",
              distance=_text(s.get("end_distance")))
           if b.end_distance is not None else "columna en el vano")
    Bb, Hb = conn.footprint()
    rows = [["Viga", tr("{name}, {grade}; cara superior de {B} mm, alto {H} mm, pared "
                        "{t} mm; {end}", name=b.shape.name, grade=b.shape.grade,
                        B=f"{b.B:.0f}", H=f"{b.H:.0f}", t=f"{b.t:.1f}", end=tr(end))],
            ["Rama equivalente", tr("B_b × H_b = {Bb} × {Hb} mm, β = {beta}",
                                    Bb=f"{Bb:.0f}", Hb=f"{Hb:.0f}",
                                    beta=f"{Bb / b.B:.2f}")],
            ["Extremo de la columna", "cepillado: la compresión pasa por contacto"
             if conn.milled else "sin cepillar: la compresión pasa por la soldadura"]]
    w = data.get("weld") or {}
    where = "a la placa" if conn.plate is not None else "al tubo"
    rows.append(["Soldadura de la columna", "CJP de penetración completa"
                 if conn.weld.kind == "cjp" else
                 tr("filete de {size} alrededor de la columna, {electrode}",
                    size=w.get("size"), electrode=w.get("electrode") or "E70XX")
                 + " " + tr(where)])
    if conn.plate is not None:
        p = data.get("plate") or {}
        rows.append(["Placa de apoyo", tr("{length} × {width} × {t}, {grade}; filete de "
                                          "{w} al tubo", length=p.get("length"),
                                          width=p.get("width"), t=p.get("thickness"),
                                          grade=data.get("plate_grade"),
                                          w=p.get("weld_size"))])
    return rows


def _loads_blocks(data: dict[str, Any], results: ColumnOnBeamResults,
                  units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    keys = (*UPPER_KEYS, "Mb", *(("Nb",) if is_hss(data) else ()),
            *(LOWER_KEYS if lower_forces(data) else ()))
    values = case_values(data, units)
    rows = [[name, str(c.get("type", "")), *[fmt(values[name][k], _kind(k), units)
                                              for k in keys]]
            for c in data.get("cases") or [] for name in [_text(c.get("name"))]]
    combos = [[r.combo.name, r.combo.method.value,
               combination_text(r.combo.factors) if r.combo.factors else "—",
               *[fmt(r.combo.values.get(k, 0.0), _kind(k), units) for k in keys]]
              for r in results.combos]
    text = ("Fuerzas de la columna en la cara superior de la placa (o en el ala de la viga "
            "en A-3), en ejes de la viga: x a lo largo de la viga, y a lo ancho, z hacia "
            "arriba. N axial (tracción positiva), Vx y Vy cortantes, Mx momento alrededor "
            "del eje de la viga (torsión de la viga), My momento en el plano de la viga, T "
            "torsión de la columna. Mb es el momento de la viga en la columna (pandeo "
            "lateral del alma, §J10.4).",)
    if is_hss(data):
        text = text[:1] + ("Sobre una viga HSS: Mb y Nb son el momento y la fuerza axial "
                           "de la viga en la columna (Q_f de §K1.3).",)
    if lower_forces(data):
        text += ("Las columnas terminadas en i son las fuerzas de la columna inferior.",)
    elif str(data.get("configuration")) == "through":
        text += ("La columna inferior toma las mismas fuerzas que la superior.",)
    return [("h2", "Cargas"), ("p", " ".join(tr(t) for t in text), ""),
            ("table", ["Caso", "Tipo", *keys], rows, set()),
            ("table", ["Combinación", "Método", "Factores", *keys], combos, set())]


def _fem_blocks(side, units: UnitSystem, figures: dict | None, figure_base: str,
                analytic: list[CheckResult], prefix: str = P,
                plate_weld: str = "Soldadura de la placa al tubo: fuerza normal (tracción) y "
                                  "cortante por unidad de largo") -> list:
    """Results, figures and checks of the CalculiX model of one combination, next to the
    analytic design of the same combination (``analytic``, with ids of ``prefix``)."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block

    r = side.results
    by_id = {c.id: c for c in analytic if c.applicable}
    F, Q = Kind.FORCE, Kind.FORCE_PER_LENGTH

    def ratio(*ids: str) -> str:
        found = [by_id[i].ratio for i in ids if i in by_id]
        return tr("razón {r}", r=f"{max(found):.2f}") if found else "—"

    rows = []
    sides = sorted({b.side for b in side.model.bolts}, key=lambda v: v != "top")
    for where in sides:
        pre = f"{prefix}." if where == "top" else f"{prefix}.lower."
        label = "" if where == "top" else " " + tr("(columna inferior)")
        ks = [k for k, b in enumerate(side.model.bolts) if b.side == where]
        rows += [[tr("Tracción del perno más cargado, con palanca") + label,
                  fmt(max(r.bolt_tension[k] for k in ks), F, units),
                  ratio(pre + "bolt_tension", pre + "bolt_combined", pre + "plate_prying",
                        pre + "flange_prying")],
                 [tr("Cortante del perno más cargado") + label,
                  fmt(max(r.bolt_shear[k] for k in ks), F, units),
                  ratio(pre + "bolt_shear")]]
    if side.model.contact:
        rows.append(["Mayor separación entre placa y ala", fmt(r.gap, Kind.LENGTH, units),
                     "—"])
    for where in ("top", "bottom"):
        if where in r.weld:
            n, v = r.weld[where]
            pn, pv = r.weld_peak.get(where, (n, v))
            pre = f"{prefix}." if where == "top" else f"{prefix}.lower."
            rows.append([tr("Soldadura de la columna: fuerza normal y cortante por unidad "
                            "de largo (recta de ajuste por elemento; pico en una estación)"
                            if where == "top" else
                            "Soldadura de la columna inferior: fuerza normal y cortante por "
                            "unidad de largo (recta de ajuste por elemento; pico en una "
                            "estación)"),
                         tr("{n}, {v} (pico {pn}, {pv})", n=fmt(n, Q, units),
                            v=fmt(v, Q, units), pn=fmt(pn, Q, units), pv=fmt(pv, Q, units)),
                         ratio(pre + "column_weld")])
    if "plate" in r.weld:
        n, v = r.weld["plate"]
        rows.append([tr(plate_weld),
                     tr("{n}, {v}", n=fmt(max(n, 0.0), Q, units), v=fmt(v, Q, units)),
                     ratio(f"{prefix}.plate_weld")])
    names = {"beam": "Deformación plástica máxima de la viga (zona de la junta)",
             "column": "Deformación plástica máxima de la columna",
             "plate": "Deformación plástica máxima de las placas",
             "stiffeners": "Deformación plástica máxima de los atiezadores"}
    rows += [[names[k], f"{100 * v:.2f} %", "—"]
             for k, v in r.peeq.items()]
    rows.append(["Incrementos y tiempo de CalculiX", f"{r.increments}, {r.seconds:.0f} s",
                 "—"])
    state = ([] if r.converged else
             [("p", tr("El análisis no convergió: llegó al {pct} % de la carga. Los "
                       "resultados son los del último incremento resuelto.",
                       pct=f"{100 * r.fraction:.0f}"), "ng")])
    vtu = getattr(side, "vtu", None)
    figs = [(c, f"{figure_base}{f}") for c, f in (figures or {}).get(
        vtu.name if vtu is not None else "", []) if f]
    out = [("h3", "Modelo CalculiX"), *state,
           ("table", ["Resultado", "FEM", "Diseño analítico"], rows, {1, 2})]
    if figs:
        out.append(("figs", "Resultados del modelo", figs, False))
    out += [("h3", "Verificaciones con demandas del FEM"), _checks_block(side.checks, units)]
    return out


def report_blocks(data: dict[str, Any], results: ColumnOnBeamResults, units: UnitSystem,
                  info: dict[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: dict | None = None) -> list:
    """Calculation report of one column on a beam, as the blocks of
    ``openfemconex.report``: data, layout, loads, the checks of each combination with
    their traces and the common closing."""
    from openfemconex.column_on_beam_advice import (
        installation_notes,
        limitations,
        recommendations,
    )
    from openfemconex.report import (
        _checks_block,
        _traces_block,
        check_title,
        closing_blocks,
    )

    conn = build(data, units)
    name = data.get("name") or "Columna sobre viga"
    fem_figures = fem_figures or {}
    solved = any(r.fem for r in results.combos) or bool(results.curves)
    live = [x for x in results.all_checks() if x.applicable]
    worst = max(live, key=lambda x: x.ratio, default=None)
    short, title = CONFIGURATIONS[str(data.get("configuration"))]
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", tr("{name}: columna sobre viga, {short} {title}", name=name,
                                   short=short, title=tr(title)[:1].lower() + tr(title)[1:])),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", "AISC 360-22 (Capítulos J y K, §H3) y Guía de Diseño 3 de "
                              "CIDECT." if is_hss(data) else
                              "AISC 360-22 (Capítulo J, §J10), Manual AISC 16.ª ed. "
                              "(Partes 7 y 9) y Guías de Diseño 9 y 13 de AISC."),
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
    if figures and is_hss(data):
        blocks.append(("figs", "Esquemas",
                       [("Columna sobre viga HSS", f"{figures}/cv_viga_hss.png")], False))
    elif figures:
        blocks.append(("figs", "Esquemas",
                       [("Configuraciones", f"{figures}/cv_configuraciones.png"),
                        ("Cómo viaja la fuerza", f"{figures}/cv_fuerzas.png")], False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    if results.detailing:
        blocks += [("h2", DETAIL_COMBO),
                   ("p", "Límites de aplicación de las Tablas K3.2A/K4.2A, distancia al extremo "
                         "del tubo (Ec. K1-7) y columna dentro del ancho del tubo. No "
                         "dependen de las cargas: un valor fuera de estos límites es un "
                         "error de la disposición." if is_hss(data) else
                         "Separación y distancias a los bordes de los pernos en la placa y "
                         "en el ala de la viga (§J3.4 a §J3.6), agujeros fuera del filete "
                         "del alma, columna dentro del ala (A-3) y proporciones de los "
                         "atiezadores (§J10.8). No dependen de las cargas: un valor fuera "
                         "de estos límites es un error de la disposición.", ""),
                   _checks_block(results.detailing, units),
                   _traces_block(results.detailing, units)]
    blocks += _loads_blocks(data, results, units)
    for r in results.combos:
        c = r.combo
        blocks.append(("h2", tr("Combinación {name} ({method})", name=c.name,
                                method=c.method.value)))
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
    rows = [summary_row(r.combo.name, bool(r.fem), r.fem_checks, r.checks)
            for r in results.combos]
    if results.detailing:
        rows.insert(0, summary_row(DETAIL_COMBO, False, [], results.detailing))
    for curve in results.curves:
        from openfemconex.cb_fem import curve_blocks

        fig = fem_figures.get(f"curva_{curve.axis}", "")
        blocks += curve_blocks(curve, units, f"{figure_base}{fig}" if fig else "")
    blocks += closing_blocks(results.ok, rows, recommendations(results.all_checks()),
                             [*installation_notes(data, conn), *own_sections.notes(data)],
                             "Requisitos de instalación",
                             limitations(data, conn))
    return blocks


def report_html(data: dict[str, Any], results: ColumnOnBeamResults, units: UnitSystem,
                info: dict[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: dict | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: dict[str, Any], results: ColumnOnBeamResults,
                units: UnitSystem, info: dict[str, Any], figures: str = "",
                picture: bool = False, fem_figures: dict | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    blocks = report_blocks(data, results, units, info, figures, "", picture, fem_figures)
    return write_docx(blocks, path, figure_dir)


def is_round(data: dict[str, Any]) -> bool:
    """Whether the column is a round HSS or a pipe (False when it is not valid)."""
    try:
        col = _column(data.get("column") or "", "", "la columna")
    except ValueError:
        return False
    return getattr(col, "kind", None) is HSSKind.ROUND
