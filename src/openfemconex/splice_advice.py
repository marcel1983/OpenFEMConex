# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of beam and column splices.

The recommendations say what to change for every check that does not pass; they are
qualitative, so solve again after each change. The installation requirements are what
the construction must ensure for the assumptions of the analysis to hold. All texts
are the program's own words, not text of AISC.
"""

from __future__ import annotations

from typing import Any

from openconex.connections.splice.splice import BeamSplice, ColumnSplice
from openconex.core.checks import CheckResult

__all__ = ["ADVICE", "installation_notes", "limitations", "recommendations"]

# check id prefix -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    ("splice.flange_min_spacing",
     "Aumente el paso entre filas o el gramil de las alas a por lo menos 2⅔ d (mejor 3 d)."),
    ("splice.flange_min_edge",
     "Aumente las distancias al borde de las cubreplacas de ala y al extremo del miembro, o "
     "ajuste el gramil para dejar el borde de la Tabla J3.4 en la placa y en el ala."),
    ("splice.web_min_spacing",
     "Aumente el paso de los pernos del alma a por lo menos 2⅔ d (mejor 3 d)."),
    ("splice.web_min_edge",
     "Aumente la altura de las cubreplacas del alma o las distancias a sus extremos."),
    ("splice.flange_max", "Reduzca el paso o las distancias al borde de las cubreplacas de ala "
                          "al máximo de §J3.5."),
    ("splice.web_max", "Reduzca el paso o las distancias al borde de las cubreplacas del alma "
                       "al máximo de §J3.5."),
    ("splice.flange_bolts",
     "Agregue filas de pernos en las alas, use pernos de mayor diámetro o grado, o "
     "cubreplacas interiores (pernos a doble corte)."),
    ("splice.upper_flange_bolts",
     "Agregue filas de pernos en las alas, use pernos de mayor diámetro o rellenos "
     "desarrollados (§J5.2) para evitar la reducción por rellenos."),
    ("splice.lower_flange_bolts",
     "Agregue filas de pernos en las alas o use pernos de mayor diámetro."),
    ("splice.flange_plate_tension",
     "Aumente el ancho o el espesor de las cubreplacas de ala."),
    ("splice.flange_plate_compression",
     "Aumente el espesor de las cubreplacas de ala o reduzca la distancia libre entre los "
     "pernos más cercanos a la separación."),
    ("splice.inner_plate", "Aumente el ancho o el espesor de las cubreplacas interiores."),
    ("splice.flange_plate", "Aumente el ancho o el espesor de las cubreplacas de ala, o la "
                            "distancia de los pernos a su extremo."),
    ("splice.beam_flange_block_shear",
     "Aumente el número de filas o el paso de los pernos de ala, o la distancia al extremo "
     "de la viga."),
    ("splice.upper_flange_block_shear",
     "Aumente el número de filas o el paso de los pernos de ala."),
    ("splice.lower_flange_block_shear",
     "Aumente el número de filas o el paso de los pernos de ala."),
    ("splice.beam_flexural_rupture",
     "Ubique el empalme en una zona de menor momento o use pernos de menor diámetro: los "
     "agujeros reducen el ala traccionada (§F13.1)."),
    ("splice.web_bolts",
     "Agregue pernos o una segunda línea de pernos en el alma, o use pernos de mayor "
     "diámetro: el grupo es excéntrico."),
    ("splice.web_plate_fit",
     "Reduzca la altura de las cubreplacas del alma para que quepan entre los filetes del "
     "perfil."),
    ("splice.web_plate", "Aumente la altura o el espesor de las cubreplacas del alma."),
    ("splice.column_flange_bearing",
     "Use columnas cuyas alas se superpongan, o una placa de apoyo entre ellas; si no, "
     "diseñe sin extremos fresados (las cubreplacas llevan la compresión)."),
    ("splice.column_web_bearing",
     "Revise la superposición de las almas o agregue una placa de apoyo."),
    ("splice.filler_thickness",
     "Use rellenos extendidos y desarrollados (§J5.2) o una placa de apoyo entre columnas "
     "de peralte muy distinto."),
]


def recommendations(checks: list[CheckResult]) -> list[tuple[str, list[str]]]:
    """(failing check, [what to change]) for every applicable check that does not pass,
    the worst first, once per check."""
    from openfemconex.report import check_title

    out: list[tuple[str, list[str]]] = []
    seen: set[str] = set()
    failing = [r for r in checks if r.applicable and r.status.value == "ng"]
    for r in sorted(failing, key=lambda r: r.ratio / (r.ratio_limit or 1.0), reverse=True):
        if r.id in seen:
            continue
        seen.add(r.id)
        text = next((a for prefix, a in ADVICE if r.id.startswith(prefix)),
                    "Revise los datos que intervienen en esta verificación.")
        out.append((f"{check_title(r)} ({r.combo}, ratio {r.ratio:.2f})", [text]))
    return out


def installation_notes(data: dict[str, Any], splice: BeamSplice | ColumnSplice) -> list[str]:
    """What the construction must ensure for the analysis to be valid."""
    notes = [
        "Agujeros estándar en cubreplacas y miembros, taladrados o punzonados según AISC "
        "360-22 §M2.5; arme las cubreplacas con pasadores antes de colocar los pernos.",
        "Pernos ajustados al menos hasta el contacto firme (snug-tight); preténselos con un "
        "método aprobado si la conexión lleva cargas cíclicas, de fatiga o sísmicas.",
    ]
    if isinstance(splice, BeamSplice):
        notes.append(
            "Deje entre los extremos de las vigas la separación de los datos: el cálculo "
            "supone que las alas no se tocan y que la compresión pasa por las cubreplacas.")
        if splice.flange.inner:
            notes.append("Cubreplacas interiores a ambos lados del alma, bajo el ala "
                         "superior y sobre la inferior, con los mismos pernos que las "
                         "exteriores.")
        return notes
    if splice.finished_ends:
        notes.append(
            "Extremos de las columnas fresados o cortados a escuadra para apoyo por contacto "
            "(§M2.6), con el contacto firme que pide la Tabla 14-2 del Manual; calce las "
            "holguras con lainas de acero si se exceden las tolerancias.")
    else:
        notes.append("Extremos sin fresar: mantenga la separación de los datos; las "
                     "cubreplacas llevan toda la compresión.")
    if splice.filler > 0.5:
        notes.append(
            f"Rellenos de {splice.filler:.1f} mm en las alas de la columna de menor "
            "peralte" + (", extendidos más allá de la cubreplaca y conectados con pernos "
                         "adicionales para desarrollarlos (§J5.2)."
                         if splice.filler_developed else "."))
    notes.append("Coloque el empalme a una altura cómoda para el montaje (habitualmente "
                 "1.2 m sobre el piso terminado) y prevea los elementos de izaje y "
                 "estabilidad durante el montaje (Manual, Parte 14).")
    return notes


def limitations(data: dict[str, Any], splice: BeamSplice | ColumnSplice) -> list[str]:
    """Scope and limitations of the report."""
    out = [
        "Empalme pernado con cubreplacas; verificaciones de AISC 360-22 y del Manual AISC "
        "16.ª ed. (Partes 7, 11 y 14) con el motor de OpenConex.",
        "Las alas toman el momento como un par de fuerzas y su parte de la carga axial "
        "(proporcional al área); el alma toma el cortante y su parte de la axial con un "
        "grupo excéntrico de pernos (centro instantáneo de rotación).",
        "No incluye empalmes soldados, empalmes con placa de extremo, placas de apoyo entre "
        "columnas, momento en el eje débil ni los requisitos sísmicos de AISC 341: llegan "
        "en fases posteriores.",
    ]
    if isinstance(splice, ColumnSplice):
        out.append("El cortante del eje débil lo toman los pernos de ala; sin cubreplacas "
                   "de alma, el cortante del eje fuerte no se verifica.")
        if not splice.finished_ends:
            out.append("Sin extremos fresados, la flexión se reparte como en las vigas y "
                       "las cubreplacas se revisan en compresión con K = 0.65.")
    return out
