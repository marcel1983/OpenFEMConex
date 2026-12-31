# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Vertical braces at a joint with a rectangular HSS column.

It is the ``bracing`` entry of :mod:`openfemconex.bracing_project` with ``support`` ``hss``:

* ``column``: the tube, with ``column_grade`` (empty: ASTM A500 Gr. C), ``column_turned``
  (the joint is on the larger side) and ``column_end_distance`` (top flange of the beam to
  the end of the column; empty: it goes on);
* ``configuration`` is ``welded``: each gusset is fillet-welded to the face of the tube, or
  crosses it when its ``through`` is set and is welded to its two faces;
* ``beam_joint`` is ``plate``: a conventional single plate on the face, or through the tube
  with ``beam_link.through``;
* the load cases also have ``Mc``, the moment of the column that compresses the loaded face.

The checks are those of OpenConex (:mod:`openconex.connections.bracing.hss_corner`), from
AISC Design Guide 24, 2nd ed., Chapter 8. This joint has no CalculiX model yet.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping, Sequence
from typing import Any

from openconex.connections.bracing.corner import BeamColumnBrace
from openconex.connections.bracing.hss_corner import hss_wall
from openconex.connections.shear.check import ShearConnection, ShearType
from openconex.core.model import HSSKind, HSSShape

from openfemconex.end_plate_project import _Reader, _text
from openfemconex.i18n import tr

__all__ = ["CODES", "NO_FEM", "NO_SCBF", "THROUGH_END", "across", "any_through", "beam_plate",
           "column", "column_end", "column_text", "installation_notes", "limitations", "require",
           "templates"]

NO_FEM = ("La unión a una columna HSS todavía no tiene modelo CalculiX: esta combinación solo "
          "tiene las verificaciones analíticas.")
NO_SCBF = ("la unión a una columna HSS se calcula para pórticos ordinarios (OCBF): no hay "
           "un procedimiento publicado para que gire lo que pide un SCBF")
CODES = {
    False: "AISC 360-22 (Capítulos D, E, J y K), Manual AISC 16.ª ed. (Partes 7, 9, 10 y 13) y "
           "Guías de Diseño 24 (2.ª ed.) y 29 de AISC.",
    True: "AISC 360-22 (Capítulos D, E, J y K), AISC 341-22 (Capítulo F), Manual AISC 16.ª ed. "
          "(Partes 7, 9, 10 y 13) y Guías de Diseño 24 (2.ª ed.) y 29 de AISC.",
}
"""Codes of the report, without and with seismic design."""

DEFAULTS: dict[str, Any] = {"column": "HSS10X10X1/2", "column_grade": "", "column_turned": False,
                            "column_end_distance": "", "column_near_end": False,
                            "web_backed": False, "support": "hss", "configuration": "welded",
                            "beam_joint": "plate"}
"""What a W column needs changed to become an HSS."""


def templates(brace: Mapping[str, Any], gusset: Mapping[str, Any], link: Mapping[str, Any],
              beam_link: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """New connections of the Agregar conexión dialog, over the usual blocks."""
    brace = {**brace, "section": "HSS4X4X1/4", "weld": "1/4 in", "weld_length": "7 in",
             "tip": "20 in"}
    gusset = {**gusset, "thickness": "3/8 in", "length": "14 in", "height": "14 in",
              "beam_weld": "1/4 in", "column_weld": "1/4 in", "setback": "0 in"}
    beam = {**link, **beam_link, "thickness": "3/8 in", "weld": "1/4 in"}

    def cases(p: float, n: float) -> list[dict[str, str]]:
        return [{"name": "D", "type": "D", "P1": f"-{0.12 * p:g} kN", "V": "35 kN",
                 "Nc": "400 kN", "Mc": "8 kN·m"},
                {"name": "L", "type": "L", "P1": f"-{0.08 * p:g} kN", "V": "45 kN",
                 "Nc": "250 kN", "Mc": "6 kN·m"},
                {"name": "W", "type": "W", "P1": f"{p:g} kN", "N": f"-{n:g} kN", "Vc": "10 kN"}]

    common = {**DEFAULTS, "beam": "W16X40", "upper": brace, "upper_gusset": gusset,
              "lower": {**brace, "use": False}, "lower_gusset": gusset, "beam_link": beam}
    return {
        "bracing_hss": {**common, "cases": cases(220.0, 90.0)},
        "bracing_hss_through": {
            **common, "column": "HSS10X10X3/8",
            "upper_gusset": {**gusset, "through": True},
            "lower_gusset": {**gusset, "through": True},
            "beam_link": {**beam, "through": True}, "cases": cases(330.0, 150.0)},
    }


def require(configuration: str, beam_joint: str) -> None:
    """Refuse what has no procedure at a tube."""
    if configuration != "welded":
        raise ValueError("en una columna HSS las cartelas van soldadas a la columna, en su cara "
                         "o pasantes: elija «Cartelas soldadas a la columna»")
    if beam_joint != "plate":
        raise ValueError("en una columna HSS la viga de un nudo con arriostres se une con una "
                         "placa simple: los ángulos no tienen un procedimiento publicado para "
                         "la fuerza axial que deja el arriostre, y las alas CJP van en el tipo "
                         "Momento a columna HSS")


def column(data: Mapping[str, Any]) -> HSSShape:
    """The tube, with ``bf`` as the face that takes the joint."""
    from openfemconex.hss_splice_project import _tube

    shape = _tube(_text(data.get("column")), _text(data.get("column_grade")), tr("la columna"))
    if shape.kind is HSSKind.ROUND:
        raise ValueError("la columna debe ser un HSS cuadrado o rectangular")
    if data.get("column_turned"):  # the catalogue has the smaller side in ``bf``
        shape = shape.model_copy(update={"d": shape.bf, "width": shape.d})
    return shape


def column_end(data: Mapping[str, Any], r: _Reader) -> float | None:
    """From the top flange of the beam to the end of the column; None: it goes on."""
    return r.q(data.get("column_end_distance")) if _text(data.get("column_end_distance")) \
        else None


def beam_plate(conn: ShearConnection, tube: HSSShape, through: bool,
               FEXX: float) -> ShearConnection:
    """The single plate of the beam on the tube."""
    if conn.type is not ShearType.SINGLE_PLATE:
        raise ValueError("en una columna HSS la placa de la viga es convencional: una línea de "
                         "pernos a no más de 3 1/2 in de la columna")
    element = dataclasses.replace(conn.element, hss=hss_wall(tube, 0.0, 0.0), through=through,
                                  FEXX=FEXX)  # type: ignore[type-var]
    return dataclasses.replace(conn, element=element)


THROUGH_END = 13.0
"""What a through plate sticks out of the back face, for its fillets [mm] (drawings)."""


def across(poly: Sequence[tuple[float, float]], depth: float) -> list[tuple[float, float]]:
    """The outline of a gusset, (from the column, from the beam), that goes ``depth`` beyond
    its edge at the column."""
    out: list[tuple[float, float]] = []
    for p, q in zip(poly, [*poly[1:], poly[0]], strict=True):
        out.append(p)
        if abs(p[0]) < 1e-6 and abs(q[0]) < 1e-6:
            out += [(-depth, p[1]), (-depth, q[1])]
    return out


def any_through(conn: BeamColumnBrace) -> bool:
    """Whether a plate crosses the tube."""
    return getattr(conn.beam_column.element, "through", False) or any(  # type: ignore
        getattr(side.column, "through", False) for _, side in conn.sides())


def column_text(data: Mapping[str, Any], conn: BeamColumnBrace) -> str:
    text = tr("{name}, {grade}; la unión llega a su cara más ancha, con B/t = {s}"
              if conn.column.bf > conn.column.d + 1e-6 else
              "{name}, {grade}; la unión llega a su cara, con B/t = {s}",
              name=conn.column.name, grade=conn.column.grade,
              s=f"{conn.column.bf / conn.column.t:.1f}")
    if conn.column_end is not None:
        text += "; " + tr("la columna termina a {d} del ala superior de la viga",
                          d=data.get("column_end_distance"))
    return text


ADVICE: list[tuple[str, str]] = [
    ("column_wall_group", "La cartela y la placa de la viga empujan o tiran juntas de la pared "
                          "del tubo: use un tubo de pared más gruesa o de cara más angosta, o "
                          "haga pasantes la cartela y la placa de la viga."),
    ("column_wall_shear", "Alargue la cartela en la columna, use una pared más gruesa o haga "
                          "pasante la cartela."),
    ("column_wall_plastification_ip", "Acerque los centros de la cartela a los que dejan el "
                                      "borde sin momento (cambie su largo o su alto), alargue la "
                                      "cartela en la columna o use una pared más gruesa."),
    ("column_wall_plastification", "La pared del tubo se dobla con la fuerza normal de la "
                                   "cartela: haga pasante la cartela, alárguela en la columna o "
                                   "use una pared más gruesa o una cara más angosta."),
    ("column_wall_face", "La cartela arranca la pared del tubo: use una pared más gruesa, "
                         "alargue la cartela en la columna o hágala pasante."),
    ("column_flat_width", "La cartela con sus filetes no cabe en la parte plana de la cara: use "
                          "una cartela o un filete más delgado, o un tubo más ancho."),
    ("column_wall_slenderness", "La cara del tubo es más esbelta que B/t = 40, el límite de las "
                                "fórmulas: use una pared más gruesa o una cara más angosta."),
    ("column_material", "El acero del tubo queda fuera de los límites de la Guía 24: use ASTM "
                        "A500 Gr. C o A1085."),
    ("column_end_distance", "La columna termina muy cerca de la cartela: aleje el extremo o "
                            "cierre el tubo con una tapa y revise esa zona aparte."),
    ("column_web_shear", "Las dos paredes laterales del tubo no toman la fuerza normal de la "
                         "unión: use un tubo de pared más gruesa o más profundo."),
    ("hss_wall_yield", "Use un tubo de pared más gruesa o alargue la placa de la viga."),
    ("through_weld", "Aumente el filete de la placa pasante o alárguela."),
]
"""What to change, by the part of the check id after its last dot (first match wins)."""


def installation_notes(conn: BeamColumnBrace) -> list[str]:
    notes = ["Filetes a la columna HSS solo en la parte plana de la cara, sin rodear las "
             "esquinas del tubo."]
    if any_through(conn):
        notes.append("Ranuras de las dos caras del tubo rectas, alineadas y con la holgura "
                     "mínima para pasar la placa; soldar las dos caras antes de montar la viga.")
    return notes


def limitations(data: Mapping[str, Any], conn: BeamColumnBrace) -> list[str]:
    del data
    out = [
        "Columna HSS cuadrada o rectangular, sin concreto: la pared cargada se verifica con la "
        "Guía de Diseño 24 (2.ª ed., Capítulo 8) y AISC 360-22 Capítulo K, con la carga y el "
        "momento de la columna en el factor Q_f. La unión no tiene todavía modelo CalculiX.",
        "Criterios del programa en la columna HSS: las placas que empujan o tiran a la vez de la "
        "misma cara se revisan también como un solo mecanismo de líneas de fluencia, y las dos "
        "paredes laterales toman la fuerza normal de la unión a cortante (§J10.6 con el área "
        "de §G4).",
    ]
    if any_through(conn):
        out.append("Cartela pasante: las dos caras del tubo comparten la fuerza normal; el "
                   "cortante y el momento del borde se dejan completos en la cara de la unión.")
    return out
