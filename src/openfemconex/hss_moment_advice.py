# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the moment connections to HSS
columns.

All texts are the program's own words, not text of AISC.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from openconex.connections.moment.hss_column import HSSDetail, HSSMomentConnection
from openconex.core.checks import CheckResult

from openfemconex import bracing_advice
from openfemconex.hc_mesh import has_fem
from openfemconex.i18n import tr

__all__ = ["ADVICE", "advice_for", "installation_notes", "limitations", "recommendations"]

# start of the check id, without "hss_moment." -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    ("fem_convergence", "El modelo no llegó a la carga completa: la conexión se agotó antes. Vea "
                        "en el modelo qué parte fluye y refuércela, o aumente la columna."),
    ("fem_indentation", "La cara del tubo se deforma demasiado: use una columna de pared más "
                        "gruesa, un ala casi tan ancha como la columna o un diafragma externo."),
    ("fem_strain_column", "Use una columna de pared más gruesa, o diafragmas más anchos o más "
                          "gruesos que lleven la fuerza a las paredes laterales."),
    ("fem_strain_beam", "Use una viga mayor o reduzca el momento en la conexión."),
    ("fem_strain_diaphragm", "Aumente el espesor del diafragma o el ancho de sus franjas."),
    ("fem_strain_through_plate", "Aumente el espesor o el ancho de las placas pasantes."),
    ("fem_strain_tee", "Use una WT de ala o de alma más gruesa."),
    ("fem_strain_internal", "Aumente el espesor de los diafragmas internos."),
    ("fem_omf_restraint", "La curva momento-giro dice que la conexión no es totalmente "
                          "restringida: elija la clase PR, o "
                          "rigidícela con diafragmas, placas pasantes o una "
                          "columna de pared más gruesa."),
    ("fem_omf_pr", "La conexión no llega a la mitad del momento plástico de la viga: refuércela, "
                   "use una columna de pared más gruesa o una viga menor."),
    ("omf_pr_strength", "La conexión no llega a la mitad del momento plástico de la viga: "
                        "refuércela, use una columna de pared más gruesa o una viga menor."),
    ("fem_strain_web_plate", "Aumente el espesor o el largo de la placa del alma."),
    ("fem_web_bolts", "Agregue pernos en el alma o aumente su diámetro."),
    ("fem_flange_bolts", "Agregue filas de pernos en las alas o aumente su diámetro."),
    ("fem_web_weld", "Aumente el filete o el largo de la placa del alma."),
    ("fem_column_weld", "Aumente la soldadura de las placas o de las WT a la columna, y suelde "
                        "los diafragmas por las dos caras."),
    ("fem_plate_weld", "Aumente el filete de las placas a la viga o su largo."),
    ("fem_flange_weld", "Aumente el filete del ala o use penetración completa: junto a las "
                        "esquinas del tubo la fuerza se concentra."),
    ("beam_flexural_rupture", "Los agujeros debilitan el ala de la viga: use pernos de menor "
                              "diámetro, una viga con más ala o placas soldadas a la viga."),
    ("flange_bolts", "Agregue filas de pernos en el ala, aumente su diámetro o use pernos con la "
                     "rosca fuera del plano de corte."),
    ("flange_plate_block_shear", "Aumente el espesor de la placa, el gramil o la separación de los "
                                 "pernos."),
    ("flange_plate_compression", "Aumente el espesor de la placa o reduzca la distancia de la "
                                 "columna al primer perno."),
    ("flange_plate", "Aumente el espesor o el ancho de la placa."),
    ("beam_flange_block_shear", "Aumente la separación de los pernos o su distancia al extremo de "
                                "la viga."),
    ("top_plate_weld_to_beam", "Aumente el filete de la placa superior a la viga o su largo."),
    ("bottom_plate_weld_to_beam", "Aumente el filete de la placa inferior a la viga o su largo."),
    ("weld_base_metal", "Reduzca el filete y alargue la soldadura: el metal base es delgado."),
    ("beam_flange_rupture_at_welds", "Alargue la soldadura de las placas al ala de la viga."),
    ("beam_flange_yielding", "El ala de la viga fluye en la cara de la columna: use una viga mayor "
                             "o reduzca el momento."),
    ("internal_front_weld", "Aumente los filetes del diafragma interno a la cara cargada, suéldelo "
                            "por las dos caras o use penetración completa."),
    ("internal_width", "La columna es muy angosta para el ala de esta viga: use una más ancha."),
    ("internal_", "Aumente el espesor de los diafragmas internos."),
    ("flange_yielding", "El ala solo trabaja cerca de los bordes del tubo: use una columna de "
                        "pared más gruesa o más angosta, o un diafragma externo."),
    ("wall_plastification", "La cara del tubo es muy flexible: use una columna de pared más "
                            "gruesa o cambie a diafragma externo o placas pasantes."),
    ("wall_punching", "Use una columna de pared más gruesa, un ala casi tan ancha como la "
                      "columna o un diafragma externo."),
    ("sidewall_", "Use una columna de pared más gruesa, o un diafragma externo que reparta la "
                  "fuerza."),
    ("flange_weld_min_size", "Aumente el filete al mínimo de la tabla J2.4."),
    ("flange_weld", "Aumente el filete del ala o use penetración completa."),
    ("diaphragm_slenderness", "Aumente el espesor del diafragma o reduzca el ancho de la franja."),
    ("diaphragm_cidect", "Aumente el espesor o el ancho del diafragma, o el espesor de la "
                         "columna."),
    ("diaphragm_", "Aumente el ancho de la franja lateral o el espesor del diafragma."),
    ("cidect_", "La ecuación de CIDECT no vale con estas medidas: ajústelas o use las franjas de "
                "AISC."),
    ("column_weld_min_size", "Aumente el filete al mínimo de la tabla J2.4."),
    ("column_weld", "Aumente la soldadura a la columna."),
    ("column_wall", "Use una columna de pared más gruesa o reduzca la fuerza de su soldadura."),
    ("stem_block_shear", "Use una WT de alma más gruesa o aumente la separación de los pernos."),
    ("stem_", "Use una WT de alma más gruesa o más larga."),
    ("tee_flange_bending", "Use una WT de ala más gruesa o más larga."),
    ("tee_stem_yielding", "Use una WT de alma más gruesa."),
    ("tee_fit", "Alargue la WT hasta las esquinas de la columna, donde van sus soldaduras."),
    ("panel_zone", "Use una columna de pared más gruesa o de más fondo: sus dos paredes laterales "
                   "toman la diferencia entre las fuerzas de las alas."),
    ("web_bolts", "Agregue pernos en el alma o aumente su diámetro."),
    ("web_plate_fit", "Use una placa del alma más delgada o una columna más ancha."),
    ("web_plate", "Aumente el espesor o el largo de la placa del alma."),
    ("web_weld_min_size", "Aumente el filete al mínimo de la tabla J2.4."),
    ("web_weld", "Aumente el filete de la placa del alma o su largo."),
    ("web_support_rupture", "Use una columna de pared más gruesa o una placa del alma más larga."),
    ("web_wall_punching", "Use una columna de pared más gruesa, una placa del alma más larga "
                          "o acerque sus pernos a la "
                          "columna."),
    ("web_wall_slenderness", "La cara es esbelta y no puede recibir una placa sola: use una "
                             "columna de pared más gruesa."),
    ("limit_yield_stress", "Fuera de los límites del Capítulo K: use un acero de F_y no mayor de "
                           "52 ksi."),
    ("limit_ductility", "Fuera de los límites del Capítulo K: use un acero con F_y/F_u no mayor "
                        "de 0.8 (A500 Gr. C se acepta)."),
    ("limit_wall_slenderness", "Fuera de los límites de este detalle: use una columna de pared más "
                               "gruesa, un diafragma externo o placas pasantes."),
    ("flange_width", "El ala no cabe en la cara de la columna: use un diafragma externo o una "
                     "columna más ancha."),
    ("through_plate_fit", "Ensanche la placa pasante: sus filetes necesitan apoyo a los lados de "
                          "la columna."),
    ("bolt_min_spacing", "Aumente la separación de los pernos del ala."),
    ("bolt_max_spacing", "Reduzca la separación de los pernos del ala."),
    ("bolt_min_edge", "Aumente la distancia de los pernos del ala al borde."),
    ("bolt_max_edge", "Reduzca la distancia de los pernos del ala al borde."),
    ("detail.bolt_spacing", "Aumente la separación de los pernos del alma."),
    ("detail.bolt_edge_beam_web", "Aleje de la columna los pernos del alma, o reduzca la holgura "
                                  "de la viga."),
    ("detail.bolt_edge", "Aumente la distancia de los pernos del alma al borde de su placa."),
]


def advice_for(check_id: str) -> str:
    """What to change when the check ``check_id`` does not pass."""
    key = check_id.removeprefix("hss_moment.")
    return next((text for part, text in ADVICE if key.startswith(part)),
                "Revise los datos que intervienen en esta verificación.")


def recommendations(checks: list[CheckResult]) -> list[tuple[str, list[str]]]:
    """(failing check, [what to change]), the worst first."""
    return bracing_advice.recommendations(checks, advice_for)


def installation_notes(data: Mapping[str, Any], mc: HSSMomentConnection) -> list[str]:
    """What the fabrication must ensure for the analysis to be valid."""
    from openfemconex.hss_moment_project import has_flange_bolts

    detail = mc.detail
    notes = []
    if detail is HSSDetail.WELDED_DIRECTLY:
        notes.append("Alas de la viga soldadas a la cara de la columna en todo su ancho. Con "
                     "penetración completa, use respaldo y agujeros de acceso según AISC 360-22 "
                     "§J1.6.")
    elif detail is HSSDetail.INTERNAL_DIAPHRAGM:
        notes += ["Alas de la viga soldadas a la cara de la columna en todo su ancho. Con "
                  "penetración completa, use respaldo y agujeros de acceso según AISC 360-22 "
                  "§J1.6.",
                  "Diafragmas internos en el plano de las alas de la viga, soldados a las cuatro "
                  "paredes antes de cerrar la columna. El corte o la ventana de la columna se "
                  "cierra con penetración completa.",
                  "Inspección con ultrasonido de la soldadura de cada diafragma a la cara cargada, "
                  "antes de cerrar la columna: es la que se rompió en el ensayo publicado."]
    elif detail is HSSDetail.EXTERNAL_DIAPHRAGM:
        notes += ["El diafragma rodea la columna sin cortarla. Suéldelo a ella en todo el "
                  "contorno: el cálculo solo cuenta los filetes de las dos paredes laterales.",
                  "Si el diafragma se hace en dos mitades, únalas con penetración completa fuera "
                  "de las franjas laterales."]
    elif detail is HSSDetail.THROUGH_PLATE:
        notes += ["La columna se corta en cada placa pasante: suelde a la placa los dos tramos "
                  "en todo el contorno, por encima y por debajo.",
                  "Compruebe la rectitud de la columna después de soldar: cada corte introduce "
                  "distorsión."]
    else:
        notes += ["Las WT se sueldan a las dos esquinas de la columna con soldaduras de ranura "
                  "acampanada en todo el ancho de su ala.",
                  tr("Garganta de esas soldaduras según la tabla J2.2 para el proceso {process}: "
                     "si el taller usa otro, recalcule.", process=mc.weld_process)]
    if has_flange_bolts(data):
        notes.append("Pernos del ala y del alma apretados según lo que indique el proyecto; en el "
                     "ala se calculan en aplastamiento, con agujeros estándar.")
    notes.append("Placa del alma centrada en la parte plana de la cara de la columna, con filetes "
                 "a los dos lados.")
    if mc.end_distance is not None:
        notes.append("Distancia del ala de la viga al extremo libre de la columna no menor que la "
                     "de los datos.")
    return notes


def limitations(data: Mapping[str, Any], mc: HSSMomentConnection) -> list[str]:
    """Scope of the calculation."""
    out = [
        "Columnas HSS cuadradas o rectangulares, sin relleno de concreto, con vigas W en una cara "
        "o en dos caras opuestas.",
        "Sismo: solo los requisitos de la conexión en un marco ordinario (OMF), AISC 341-22 §E1.6, "
        "si se eligen. AISC 358-22 no precalifica estas conexiones para marcos intermedios ni "
        "especiales. Sin fatiga.",
        "Zona de panel: §J10.6 con el área de corte de §G4, 2t(H − 3t). Ni AISC 360-22 ni la Guía "
        "de Diseño 24 dan una regla para el tubo: es un criterio de este programa.",
        "Se revisan la conexión y las paredes de la columna. La columna completa y la viga fuera "
        "de la conexión se diseñan aparte.",
    ]
    if mc.detail is HSSDetail.EXTERNAL_DIAPHRAGM:
        out.append("Soldadura del diafragma a la columna: los filetes de las dos paredes laterales "
                   "toman la diferencia entre las fuerzas de las alas de los dos lados. Es un "
                   "criterio de este programa.")
    if mc.detail is HSSDetail.INTERNAL_DIAPHRAGM:
        out.append("Diafragma interno: la Guía de Diseño 24 no lo trata. Se revisa como el "
                   "rigidizador de AISC 360-22 §J10.8 con toda la fuerza del ala, sin descontar lo "
                   "que resiste la cara. Es un criterio de este programa.")
    if mc.detail is HSSDetail.WT:
        out.append("WT: ni el cálculo ni el modelo cuentan el apoyo de su ala contra la cara de la "
                   "columna; el modelo no la une al tubo más que en sus soldaduras.")
    if mc.detail is HSSDetail.THROUGH_PLATE:
        out.append("Soldadura de la placa pasante: a la fuerza axial y al momento de la columna se "
                   "suma la diferencia entre las fuerzas de las alas, repartida en el perímetro. "
                   "Esa parte es un criterio de este programa.")
    if mc.detail is HSSDetail.WELDED_DIRECTLY:
        out.append("La flexibilidad de la cara no está en el cálculo analítico: la rotación de la "
                   "conexión se debe incluir en el análisis de la estructura.")
    if not has_fem(mc):
        out.append("Con estas medidas las piezas no llegan a unirse y no hay modelo CalculiX: el "
                   "veredicto es solo analítico.")
    else:
        out.append("Modelo CalculiX: aceros con sus esfuerzos mínimos especificados, sin "
                   "esfuerzos residuales ni fractura. La rotura de una soldadura o del borde del "
                   "ala solo se mide con los límites de las verificaciones.")
    return out
