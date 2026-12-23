# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the HSS truss joints.

All texts are the program's own words, not text of AISC.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from openconex.connections.truss.hss_joint import HSSJoint
from openconex.core.checks import CheckResult

from openfemconex import bracing_advice
from openfemconex.i18n import tr

__all__ = ["ADVICE", "advice_for", "installation_notes", "limitations", "recommendations"]

# start of the check id, without "hss_joint." -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    ("fem_convergence", "El modelo no llegó a toda la carga: el nudo no la resiste o se deforma "
                        "demasiado. Aumente el espesor del cordón o el ancho de las diagonales."),
    ("fem_indentation", "La cara del cordón se hunde o se levanta demasiado: aumente el espesor "
                        "del cordón (es lo que más cuenta) o use diagonales más anchas."),
    ("fem_strain_chord", "Aumente el espesor del cordón o use diagonales más anchas: la pared del "
                         "cordón fluye demasiado junto a la diagonal."),
    ("fem_strain_branch", "Aumente el espesor de la diagonal, o el del cordón para que la fuerza "
                          "se reparta en todo su contorno."),
    ("fem_weld", "Aumente el filete donde la fuerza se concentra (las esquinas y los lados "
                 "transversales) o use un cordón de pared más gruesa, que la reparte mejor."),
    ("chord_plastification", "Aumente el espesor del cordón (la resistencia crece casi con su "
                             "cuadrado) o use diagonales más anchas: β cerca de 0.7 a 0.8 suele "
                             "ser lo más económico."),
    ("chord_punching", "Aumente el espesor del cordón o use diagonales más anchas."),
    ("branch_yielding", "Aumente el espesor de la diagonal, use un cordón de pared más gruesa o, "
                        "en un nudo traslapado, aumente el traslape."),
    ("sidewall_yielding", "Use un cordón de pared más gruesa: con diagonales casi tan anchas como "
                          "él, la fuerza baja por sus paredes laterales."),
    ("sidewall_", "Use un cordón de pared más gruesa o de menor altura."),
    ("chord_shear", "Use un cordón de más altura o de pared más gruesa: entre las dos diagonales "
                    "toma toda la fuerza perpendicular."),
    ("chord_distortion", "Aumente el espesor del cordón o reduzca el momento fuera del plano con "
                         "arriostramiento."),
    ("chord_section", "Use un cordón de más área: la fuerza axial y el momento junto al nudo "
                      "agotan su sección. En un nudo K, reducir la excentricidad baja el momento."),
    ("interaction", "Es la suma de la fuerza axial y los momentos de la diagonal: aumente el "
                    "espesor del cordón, el ancho de la diagonal o reduzca los momentos."),
    ("weld_min_size", "Aumente el filete al mínimo de la tabla J2.4 para el espesor más delgado."),
    ("weld", "Aumente el filete, dé la garganta que resulta del bisel o use penetración completa."),
    ("end_distance", "Aleje las diagonales del extremo libre del cordón o ciérrelo con una placa "
                     "de tapa."),
    ("limit_chord_slenderness", "Fuera de los límites del Capítulo K: use un cordón de pared más "
                                "gruesa."),
    ("limit_branch_slenderness", "Fuera de los límites del Capítulo K: use diagonales de pared "
                                 "más gruesa."),
    ("limit_width_ratio", "Fuera de los límites del Capítulo K: use diagonales más anchas o un "
                          "cordón más angosto. Una diagonal redonda en un cordón rectangular "
                          "tampoco puede ser demasiado ancha."),
    ("limit_aspect_ratio", "Fuera de los límites del Capítulo K: use tubos cuyo lado mayor no pase "
                           "del doble del menor."),
    ("limit_material", "Fuera de los límites del Capítulo K: use un acero de F_y no mayor de 52 "
                       "ksi y F_y/F_u no mayor de 0.8 (A500 Gr. C se acepta)."),
    ("limit_eccentricity", "Fuera de los límites del Capítulo K: acerque las diagonales para bajar "
                           "la excentricidad, o sepárelas si es negativa."),
    ("limit_gap", "Fuera de los límites del Capítulo K: ajuste la separación entre las diagonales. "
                  "Debe dejar lugar a las soldaduras y no ser tan grande que cada una trabaje "
                  "sola."),
    ("limit_overlap", "Fuera de los límites del Capítulo K: use un traslape entre 25 y 100 %."),
    ("limit_branch_ratio", "Fuera de los límites del Capítulo K: use diagonales de tamaño más "
                           "parecido y, si se traslapan, suelde la más angosta y delgada sobre la "
                           "otra."),
    ("limit_out_of_plane_angle", "Las resistencias con momento fuera del plano solo valen para una "
                                 "diagonal a 90° del cordón."),
]


def advice_for(check_id: str) -> str:
    """What to change when the check ``check_id`` does not pass."""
    key = check_id.removeprefix("hss_joint.")
    return next((text for part, text in ADVICE if key.startswith(part)),
                "Revise los datos que intervienen en esta verificación.")


def recommendations(checks: list[CheckResult]) -> list[tuple[str, list[str]]]:
    """(failing check, [what to change]), the worst first."""
    return bracing_advice.recommendations(checks, advice_for)


def installation_notes(data: Mapping[str, Any], joint: HSSJoint) -> list[str]:
    """What the fabrication must ensure for the analysis to be valid."""
    notes = [
        "Cordón continuo y sin agujeros en el nudo; diagonales cortadas a la forma de la cara del "
        "cordón, con sus ejes en el plano de la armadura.",
        "Soldadura en todo el contorno de cada diagonal, sin empezar ni terminar en las esquinas, "
        "con procedimiento y soldadores calificados para uniones de tubos según AWS D1.1.",
        "Los ángulos entre las caras cambian alrededor de la diagonal: la garganta de los datos "
        "debe lograrse también en el talón y en la punta.",
    ]
    if joint.kind == "K" and joint.overlapped:
        notes.append(tr("La diagonal {n} se suelda sobre la otra. Suelde primero todo el contorno "
                        "de la que va por debajo, también la parte que queda oculta.",
                        n=joint.overlapping + 1))
        notes.append("Si la parte oculta no se suelda, las componentes de las diagonales "
                     "perpendiculares al cordón no deben diferir en más de 20 %.")
    elif joint.kind == "K":
        notes.append("Separación entre las diagonales con la tolerancia de fabricación: medida "
                     "entre las puntas, sobre la cara del cordón y sin contar las soldaduras.")
    if joint.end_distance is not None:
        notes.append("Distancia del extremo libre del cordón a la diagonal no menor que la de los "
                     "datos.")
    return notes


def limitations(joint: HSSJoint) -> list[str]:
    """Scope of the calculation."""
    out = [
        "Nudos planos de tubos HSS soldados directamente, sin placas de refuerzo del cordón, "
        "según AISC 360-22 Capítulo K y la Guía de Diseño 24 de AISC (2.ª ed.).",
        "Se verifica el nudo y la sección del cordón a cada lado. El pandeo de las barras "
        "corresponde al diseño de la armadura.",
        "Cada diagonal suma las utilizaciones de las partes de su fuerza que trabajan como K, "
        "como Y y como X en cada combinación.",
        "Sin fatiga ni requisitos sísmicos de AISC 341.",
    ]
    if joint.kind == "K":
        out.append("En los nudos K las diagonales solo llevan fuerza axial: el Capítulo K no da "
                   "resistencias con momento.")
    if joint.overlapped:
        out.append("El modelo une la diagonal de encima a la otra y al cordón en todo su contorno, "
                   "y la de abajo al cordón en todo el suyo, también en la parte que queda tapada: "
                   "esa soldadura debe hacerse antes de montar la segunda.")
    out.append("El modelo CalculiX no incluye tensiones residuales, defectos ni la rotura del "
               "acero o de la soldadura; su límite de indentación es del IIW y de CIDECT, no "
               "de AISC.")
    if any(1.0 - b.B / joint.B < 0.1 for b in joint.branches):
        out.append("Una diagonal casi tan ancha como el cordón se une en el modelo por su "
                   "pared, sin el cordón de soldadura de los lados.")
    if any(b.is_round for b in joint.branches) and not joint.is_round:
        out.append("Una diagonal redonda en un cordón rectangular se calcula como una cuadrada de "
                   "lado igual a su diámetro, con π/4 de su resistencia.")
    return out
