# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""W-shape braces of a project entry: the parts that join them to the gusset.

The web of the brace is in the plane of the gusset and the brace ends before it. Its block
(see :mod:`openfemconex.bracing_project`) has one of these values in ``kind``:

* ``w_web``: a tee or two angles on each side of the web (``w_part``: ``tee`` or
  ``angles``; ``w_section``, ``w_grade``, ``w_gage`` between its two bolt lines);
* ``w_flanges``: four angles on the outer faces of the flanges (``w_section``, ``w_grade``,
  ``w_gusset_gage`` and ``w_flange_gage`` from the heel to the bolts) and, with
  ``w_plates``, a plate on each side of the web (``w_plate_thickness``, ``w_plate_width``,
  ``w_plate_rows``, ``w_plate_lines``, ``w_plate_gage``).

Common data: ``w_long`` (angles: the long leg on the gusset), ``w_rows`` and ``w_pitch`` of
the bolts on the gusset, ``w_end`` (edge distance at the ends of the parts), ``w_free``
(from the last bolts of the gusset to the end of the brace) and ``w_joint``, the joint to
the brace: ``bolts`` (``w_brace_rows``, ``w_brace_pitch`` and ``w_edge``, the edge distance
of the brace) or ``weld`` (``w_weld``, ``w_weld_length``, ``w_weld_end`` for a
transverse fillet too and, with plates, ``w_plate_weld_length``). The bolts are those of the
brace (``bolt_diameter``...) and ``tip`` is the end of the parts. The engine is
:mod:`openconex.connections.bracing.wbrace`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from openconex.connections.bracing.brace import Brace, BraceBolts
from openconex.connections.bracing.wbrace import (
    ClawAngles,
    PartWeld,
    WebParts,
    WEnd,
    angle_part,
    plate_part,
    tee_part,
)
from openconex.core.materials import STEELS
from openconex.core.model import BoltSpec
from openconex.units import Kind

from openfemconex.end_plate_project import _Reader, _text
from openfemconex.i18n import tr

__all__ = ["DEFAULTS", "JOINTS", "KINDS", "PARTS", "TEE_GRADE", "end_text", "read_end",
           "reinforced", "texts_of"]

KINDS = {"w_web": "Perfil W unido por el alma", "w_flanges": "Perfil W unido por las alas"}
"""Values of ``kind`` of these braces and their Spanish titles."""
PARTS = {"tee": "Una T a cada lado", "angles": "Dos ángulos a cada lado"}
JOINTS = {"bolts": "Empernada", "weld": "Soldada"}
TEE_GRADE = "ASTM A992"
_COMMON = {"w_joint": "bolts", "w_long": True, "w_grade": "", "w_rows": 4, "w_pitch": "3 in",
           "w_end": "1 1/2 in", "w_free": "2 1/2 in", "w_brace_rows": 4,
           "w_brace_pitch": "3 in", "w_edge": "1 1/2 in", "w_weld": "5/16 in",
           "w_weld_length": "12 in", "w_weld_end": True}
DEFAULTS: dict[str, dict[str, Any]] = {
    "w_web": {**_COMMON, "section": "W10X33", "w_part": "tee", "w_section": "WT5X15",
              "w_gage": "3 1/2 in"},
    "w_flanges": {**_COMMON, "section": "W10X33", "w_section": "L4X4X1/2",
                  "w_gusset_gage": "2 1/2 in", "w_flange_gage": "2 1/2 in", "w_plates": False,
                  "w_plate_thickness": "3/8 in", "w_plate_width": "5 1/2 in", "w_plate_rows": 2,
                  "w_plate_lines": 2, "w_plate_gage": "3 in", "w_plate_weld_length": "6 in"},
}
"""Data that a brace gets when it is changed to one of these kinds."""


def reinforced(b: Mapping[str, Any]) -> bool:
    """Whether the data of the plates on the flanges apply (``plate_*``): angles bolted to
    them and plates on the web too."""
    return b.get("kind") == "w_flanges" and bool(b.get("w_plates")) \
        and str(b.get("w_joint") or "bolts") == "bolts"


def _int(b: Mapping[str, Any], key: str, label: str, low: int = 2) -> int:
    value = b.get(key)
    n = int(value) if value not in (None, "") else low
    if n < low:
        raise ValueError(f"{label} debe ser al menos {low}")
    return n


def _grade(b: Mapping[str, Any], default: str, who: str) -> str:
    grade = _text(b.get("w_grade")) or default
    if grade not in STEELS:
        raise ValueError(f"acero desconocido para las piezas del {who}: {grade}")
    return grade


class _Data:
    """Lengths of the block of a brace, with their messages."""

    def __init__(self, b: Mapping[str, Any], r: _Reader, who: str) -> None:
        self.b, self.r, self.who = b, r, who

    def need(self, key: str, label: str, kind: Kind = Kind.LENGTH) -> float:
        label = f"{label} del {self.who}"
        value = self.r.need(self.b, key, label, kind)
        if value <= 0:
            raise ValueError(f"{label} debe ser mayor que cero")
        return value


def _joint(d: _Data, bolt: BoltSpec, rows: str, lines: int, gage: float, heel: float,
           length: str) -> BraceBolts | PartWeld:
    """Joint of a part to the brace: its bolts or its fillets."""
    b = d.b
    if str(b.get("w_joint") or "bolts") == "weld":
        return PartWeld(d.need("w_weld", "el filete de las piezas", Kind.THICKNESS),
                        d.need(length, "el largo de los filetes de las piezas"),
                        end=bool(b.get("w_weld_end")))
    return BraceBolts(bolt, _int(b, rows, "los pernos por línea al arriostre"), lines,
                      d.need("w_brace_pitch", "el paso de los pernos en el arriostre"), gage,
                      heel, d.need("w_edge", "la distancia de los pernos al extremo"))


def read_end(b: Mapping[str, Any], bolt: BoltSpec, plates: str, who: str, r: _Reader) -> WEnd:
    """The parts of the block ``b`` of a W-shape brace, called ``who`` in the messages.
    ``plates``: steel of the plates and, by default, of the angles."""
    joint = str(b.get("w_joint") or "bolts")
    if joint not in JOINTS:
        raise ValueError(f"unión de las piezas al arriostre desconocida: {joint}")
    d = _Data(b, r, who)
    end = d.need("w_end", "la distancia de los pernos al extremo de las piezas")
    pitch = d.need("w_pitch", "el paso de los pernos en la cartela")
    free = d.need("w_free", "la distancia de los pernos de la cartela al arriostre")
    rows = _int(b, "w_rows", "los pernos por línea en la cartela")
    label = _text(b.get("w_section")).upper().replace(" ", "")
    long = bool(b.get("w_long", True))
    if b.get("kind") == "w_web":
        tee = str(b.get("w_part") or "tee") == "tee"
        try:
            part = tee_part(label) if tee else angle_part(label, long)
        except Exception as exc:
            what = "T no válida" if tee else "ángulo no válido"
            raise ValueError(f"{what} para las piezas del {who}: {b.get('w_section')}") from exc
        gage = d.need("w_gage", "la separación entre líneas de pernos")
        return WEnd(free, web=WebParts(
            part, BraceBolts(bolt, rows, 2, pitch, gage, 0.0, end),
            _joint(d, bolt, "w_brace_rows", 2, gage, 0.0, "w_weld_length"),
            _grade(b, TEE_GRADE if tee else plates, who)))
    try:
        angle_part(label)
    except Exception as exc:
        raise ValueError(f"ángulo no válido para las piezas del {who}: "
                         f"{b.get('w_section')}") from exc
    claws = ClawAngles(
        label, BraceBolts(bolt, rows, 1, pitch, 0.0,
                          d.need("w_gusset_gage", "el gramil de los ángulos en la cartela"), end),
        _joint(d, bolt, "w_brace_rows", 1, 0.0,
               d.need("w_flange_gage", "el gramil de los ángulos en el ala")
               if joint == "bolts" else 0.0, "w_weld_length"),
        _grade(b, plates, who), long)
    web = None
    if b.get("w_plates"):
        n = _int(b, "w_plate_rows", "los pernos por línea de las placas del alma")
        if n > rows:
            raise ValueError("las placas del alma no pueden entrar en la cartela más que los "
                             "ángulos de las alas: reduzca sus pernos por línea")
        lines = _int(b, "w_plate_lines", "las líneas de pernos de las placas del alma")
        gage = d.need("w_plate_gage", "la separación entre líneas de las placas del alma")
        web = WebParts(
            plate_part(d.need("w_plate_thickness", "el espesor de las placas del alma",
                              Kind.THICKNESS),
                       d.need("w_plate_width", "el ancho de las placas del alma")),
            BraceBolts(bolt, n, lines, pitch, gage, 0.0, end),
            _joint(d, bolt, "w_plate_rows", lines, gage, 0.0, "w_plate_weld_length"), plates)
    return WEnd(free, web, claws)


# ------------------------------------------------------------------------------- report
def _joint_text(b: Mapping[str, Any], joint: BraceBolts | PartWeld, length: str) -> str:
    if isinstance(joint, PartWeld):
        return tr("al arriostre, filetes de {w} × {l} y uno transversal en su extremo"
                  if joint.end else "al arriostre, filetes de {w} × {l}",
                  w=b.get("w_weld"), l=b.get(length))
    return tr("al arriostre, {lines} × {rows} pernos a {pitch}", lines=joint.lines,
              rows=joint.rows, pitch=b.get("w_brace_pitch"))


def end_text(b: Mapping[str, Any], brace: Brace, bolt: str) -> str:
    """The parts of a W-shape brace for the report; ``bolt`` describes its bolts."""
    end = brace.w_end
    if end is None:
        return ""
    out = []
    if end.flanges is not None:
        c = end.flanges
        out.append(tr("4 ángulos {section} ({grade}) en las alas: a la cartela, {rows} pernos a "
                      "{pitch} en cada uno; {joint}", section=c.label, grade=c.grade,
                      rows=c.gusset.rows, pitch=b.get("w_pitch"),
                      joint=_joint_text(b, c.brace, "w_weld_length")))
    if end.web is not None:
        w = end.web
        kind = str(w.section.kind.value)
        if kind == "plate":
            name = tr("placa de {t} × {b}", t=b.get("w_plate_thickness"), b=b.get("w_plate_width"))
        else:
            name = w.section.label if kind == "tee" else f"2{w.section.label}"
        out.append(tr("{part} ({grade}) a cada lado del alma: a la cartela, {lines} × {rows} "
                      "pernos a {pitch}; {joint}", part=name, grade=w.grade, lines=w.gusset.lines,
                      rows=w.gusset.rows, pitch=b.get("w_pitch"),
                      joint=_joint_text(b, w.brace, "w_plate_weld_length" if kind == "plate"
                                        else "w_weld_length")))
    return "; ".join([*out, tr("pernos de {bolt}; el arriostre termina a {free} de los pernos de "
                               "la cartela", bolt=bolt, free=b.get("w_free"))])


def texts_of(brace: Brace, length: Callable[[float], str], bolt: str) -> str:
    """:func:`end_text` of a brace without the texts of its data; ``length`` writes one."""
    end = brace.w_end
    if end is None:
        return ""
    main = end.flanges or end.web
    assert main is not None
    b: dict[str, Any] = {"w_pitch": length(main.gusset.pitch), "w_free": length(end.free)}
    for part, key in ((end.web, "w_plate_weld_length" if end.flanges else "w_weld_length"),
                      (end.flanges, "w_weld_length")):
        if part is None:
            continue
        if isinstance(part.brace, PartWeld):
            b.update({"w_weld": length(part.brace.size), key: length(part.brace.length)})
        else:
            b["w_brace_pitch"] = length(part.brace.pitch)
    if end.web is not None:
        b.update(w_plate_thickness=length(end.web.section.t),
                 w_plate_width=length(end.web.section.width))
    return end_text(b, brace, bolt)
