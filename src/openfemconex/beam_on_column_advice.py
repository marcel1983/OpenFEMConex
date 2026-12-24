# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the beam continuous over a
column.

The recommendations say what to change for every check that does not pass; they are
qualitative, so calculate again after each change. All texts are the program's own words,
not text of AISC.
"""

from __future__ import annotations

from typing import Any

from openconex.connections.beam_on_column.support import BeamOnColumn
from openconex.core.checks import CheckResult

__all__ = ["ADVICE", "installation_notes", "limitations", "recommendations"]

P = "beam_on_column."
# check id prefix -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    (P + "fem_bolt_tension", "El modelo CalculiX da más tracción en el perno que el diseño "
                             "analítico (palanca elástica): aumente el espesor de la placa, "
                             "use pernos de mayor diámetro o agregue atiezadores."),
    (P + "fem_bolt_shear", "Use pernos de mayor diámetro o con la rosca excluida."),
    (P + "fem_column_weld", "Aumente el filete de la columna o cepille el extremo para que "
                            "la compresión vaya por contacto."),
    (P + "fem_plate_weld", "Aumente el filete o el largo de la placa superior."),
    (P + "fem_beam_strain", "La viga fluye en la junta: agregue atiezadores sobre las caras "
                            "de la columna o use una viga de alma más gruesa."),
    (P + "fem_column_strain", "La columna fluye junto a la placa: use una columna de pared "
                              "más gruesa o una placa superior más gruesa."),
    (P + "fem_plate_strain", "Aumente el espesor de la placa superior."),
    (P + "fem_stiffener_strain", "Aumente el espesor o el ancho de los atiezadores."),
    (P + "fem_joint_stiffness", "La junta del modelo es poco rígida a lo ancho de la viga: "
                                "use una placa o un ala más gruesa, atiezadores más anchos, "
                                "dos pares o una columna mayor, o ponga una riostra al ala "
                                "inferior."),
    (P + "fem_converged", "El modelo no llegó a toda la carga: la junta no la resiste; "
                          "refuerce la parte que fluye (vea la deformación plástica)."),
    (P + "support_restraint", "El apoyo no tiene sujeción lateral: sujete el ala superior en "
                              "la columna y agregue una riostra al ala inferior o "
                              "atiezadores de altura completa en la viga."),
    (P + "brace_strength", "Use una riostra del ala inferior más resistente, o atiezadores "
                           "de altura completa que hagan la sujeción."),
    (P + "brace_stiffness", "Use una riostra del ala inferior más rígida (más área, más "
                            "corta o más horizontal), o atiezadores de altura completa."),
    (P + "joint_stiffness", "Los atiezadores con la columna son poco rígidos: use "
                            "atiezadores más anchos, dos pares o una columna mayor, acerque "
                            "el próximo arriostre del ala inferior o ponga una riostra."),
    (P + "bolt_tension", "Use pernos de mayor diámetro o aumente la separación a lo largo "
                         "de la viga (más brazo para el momento)."),
    (P + "bolt_shear", "Use pernos de mayor diámetro o con la rosca excluida."),
    (P + "bolt_combined", "Use pernos de mayor diámetro (tracción y corte juntos)."),
    (P + "bolt_slip", "Use pernos de mayor diámetro."),
    (P + "flange_prying", "El ala de la viga es delgada para la tracción de los pernos: "
                          "reduzca el gramil, agregue atiezadores o separe más las filas."),
    (P + "plate_prying", "Aumente el espesor de la placa superior o acerque los pernos a la "
                         "columna (menos efecto palanca)."),
    (P + "plate_bearing", "Aumente el espesor de la placa o use pernos mayores."),
    (P + "plate_tearout", "Aumente la distancia al borde de la placa."),
    (P + "flange_bearing", "Use pernos mayores (el ala de la viga aplasta)."),
    (P + "flange_tearout", "Aleje los pernos del borde del ala o del extremo de la viga."),
    (P + "flange_local_bending", "Agregue atiezadores en la viga o separe más las filas de "
                                 "pernos (menos tracción)."),
    (P + "web_tension", "Agregue atiezadores en la viga o separe más las filas de pernos."),
    (P + "web_yielding", "Agregue atiezadores sobre las caras de la columna o aumente el "
                         "espesor de la placa superior (reparte la carga en más largo)."),
    (P + "web_crippling", "Agregue atiezadores sobre las caras de la columna o una viga de "
                          "alma más gruesa."),
    (P + "web_compression_buckling", "Agregue atiezadores de altura completa bajo la carga "
                                     "sobre la columna."),
    (P + "web_bending", "El alma sola no lleva el momento fuera del plano: agregue "
                        "atiezadores de altura completa soldados al ala inferior."),
    (P + "column_wall", "Aumente el espesor de la placa superior, use una columna de pared "
                        "más gruesa o ponga los atiezadores sobre las caras de la columna "
                        "(reparten la carga en más ancho)."),
    (P + "column_weld_min_size", "Aumente el filete de la columna al mínimo de la Tabla "
                                 "J2.4."),
    (P + "column_weld", "Aumente el filete de la columna, use E80XX, una CJP o cepille el "
                        "extremo para que la compresión pase por contacto."),
    (P + "plate_weld", "Aumente el filete o el largo de la placa superior."),
    (P + "column_bearing", "Aumente el espesor de la placa superior o use una columna de "
                           "pared más gruesa."),
    (P + "column_section", "La sección de la columna no lleva la compresión con los momentos "
                           "de la junta: use una columna mayor."),
    (P + "stiffener_compression", "Aumente el espesor o el ancho de los atiezadores."),
    (P + "stiffener_flexure", "Use atiezadores más anchos o más gruesos, dos pares, o una "
                              "riostra al ala inferior que tome la fuerza de la sujeción."),
    (P + "stiffener_bearing", "Aumente el ancho o el espesor de los atiezadores, o reduzca "
                              "el recorte de la esquina."),
    (P + "stiffener_weld", "Aumente el filete de los atiezadores al alma."),
    (P + "stiffener_flange_weld", "Suelde los atiezadores al ala inferior (o aumente ese "
                                  "filete): por ahí pasa el momento de la sujeción lateral."),
    (P + "stiffener_width", "Ensanche los atiezadores (§J10.8: al menos b/3 − t_w/2)."),
    (P + "stiffener_thickness", "Use atiezadores más gruesos (§J10.8 y relación ancho a "
                                "espesor)."),
    (P + "stiffener_fit", "Los atiezadores salen del ala: reduzca su ancho."),
    (P + "beam_flange_gage", "Aumente el gramil: los agujeros deben quedar fuera del filete "
                             "entre el ala y el alma."),
    (P + "beam_flange_rupture", "Los agujeros debilitan el ala inferior en tracción: use "
                                "pernos de menor diámetro o una viga de ala más gruesa."),
    (P + "kink_stiffener_weld", "Aumente el filete de los atiezadores del quiebre al alma."),
    (P + "kink_stiffener", "Aumente el espesor o el ancho de los atiezadores del quiebre, o "
                           "reduzca el ángulo del ala."),
    (P + "kink_", "El alma o el ala no toman la fuerza del quiebre del ala inferior: ponga "
                  "atiezadores en los quiebres, alargue la cartela o reduzca el ángulo."),
    (P + "ridge_", "Reduzca el ángulo del ala superior, ponga atiezadores de altura completa "
                   "en el eje de la columna o use un alma más gruesa."),
    (P + "haunch_end_", "Alargue la cartela (menos ángulo y menos momento en su extremo) o "
                        "use una viga de alma más gruesa."),
    (P + "web_flange_weld", "Aumente el filete del alma a las alas de la viga armada (o de "
                            "la cartela)."),
    (P + "web_weld_min_size", "Aumente el filete del alma al mínimo de la Tabla J2.4."),
    (P + "flat_length", "Alargue la parte plana del ala inferior: debe cubrir la placa "
                        "superior."),
    (P + "beam_", "La sección de la viga sobre la columna no resiste: use una viga mayor o "
                  "revise los momentos del análisis."),
    (P + "plate_min_", "Agrande la placa o separe los pernos (Tablas J3.3 y J3.4)."),
    (P + "plate_max_", "Reduzca la placa: el borde queda lejos de los pernos (§J3.5)."),
    (P + "flange_min_edge", "Reduzca el gramil o aleje los pernos del extremo de la viga: "
                            "falta distancia al borde del ala."),
    (P + "flange_min_", "Separe los pernos (al menos 2 2/3 d, preferible 3 d)."),
    (P + "flange_max_", "Aumente el gramil: el borde del ala queda lejos de los pernos "
                        "(§J3.5)."),
    (P, "Corrija los datos que intervienen en esta verificación."),
]


def recommendations(checks: list[CheckResult]) -> list[tuple[str, list[str]]]:
    """(failing check, [what to change]) for every applicable check that does not pass,
    the worst first, once per check."""
    from openfemconex.i18n import tr
    from openfemconex.report import check_title

    out: list[tuple[str, list[str]]] = []
    seen: set[str] = set()
    failing = [r for r in checks if r.applicable and r.status.value == "ng"]
    for r in sorted(failing, key=lambda r: r.ratio / (r.ratio_limit or 1.0), reverse=True):
        if r.id in seen:
            continue
        seen.add(r.id)
        text = next(a for prefix, a in ADVICE if r.id.startswith(prefix))
        out.append((tr("{check} ({combo}, ratio {ratio})", check=check_title(r),
                       combo=tr(r.combo), ratio=f"{r.ratio:.2f}"), [text]))
    return out


def installation_notes(data: dict[str, Any], conn: BeamOnColumn) -> list[str]:
    """What the construction must ensure for the analysis to be valid."""
    notes = ["Ala superior de la viga sujeta lateralmente en la columna (cubierta, correa o "
             "puntal) antes de cargar la viga."]
    if conn.brace is not None:
        notes.append("Riostra del ala inferior en la columna con la resistencia y la rigidez "
                     "de los datos, conectada a un punto fijo de la estructura; diséñela "
                     "aparte.")
    if conn.full_stiffeners:
        notes.append("Atiezadores de altura completa soldados al alma y al ala inferior con "
                     "los filetes de los datos: por ellos pasa la fuerza que sujeta la "
                     "cabeza de la columna.")
    elif conn.stiffeners is not None:
        notes.append("Atiezadores ajustados (o soldados) al ala inferior y soldados al alma.")
    if conn.milled:
        notes.append("Extremo de la columna cortado en bisel con la pendiente de la viga y "
                     "cepillado o fresado, en contacto pleno con la placa o la viga "
                     "(§M2.6): la compresión pasa por contacto y la soldadura toma la "
                     "tracción y el corte." if conn.slope else
                     "Extremo de la columna cortado a escuadra y cepillado o fresado, en "
                     "contacto pleno con la placa o la viga (§M2.6): la compresión pasa por "
                     "contacto y la soldadura toma la tracción y el corte.")
    if conn.bolts is not None:
        notes.append("Placa superior plana después de soldar la columna; agujeros de la "
                     "placa y del ala alineados, fuera del filete entre el ala y el alma.")
        notes.append("Pernos pretensados (Tabla J3.1) con un método aprobado y superficies "
                     "de contacto limpias, clase A." if conn.bolts.slip_critical else
                     "Pernos al menos ajustados (snug-tight); pretensados si hay tracción "
                     "que se invierte, vibración o fatiga.")
    if conn.beam.profile is not None:
        notes.append("Ala inferior de la viga plana y paralela a la placa superior en todo su "
                     "largo; ala doblada o empalmada con penetración completa en cada "
                     "quiebre, y alma cortada siguiendo el ala.")
    notes.append("Soldaduras de la columna del tamaño de los datos alrededor de todo el "
                 "contorno, con inspección visual según AWS D1.1.")
    if conn.slope:
        notes.append("Columna cortada en bisel con la pendiente de la viga; los filetes de "
                     "las caras de adelante y de atrás son de una unión en T oblicua: "
                     "verifique la garganta en los dos lados (AWS D1.1).")
    return notes


def limitations(data: dict[str, Any], conn: BeamOnColumn) -> list[str]:
    """Scope of the calculation."""
    varying = [] if conn.beam.profile is None else [
        "Viga de altura variable o acartelada: se verifica la sección sobre la columna por "
        "teoría elástica (§F4, §F5), los quiebres de las alas y la soldadura del alma. La "
        "fuerza de cada quiebre sale del momento en la columna, dividido entre la altura: es "
        "un límite superior. El pandeo lateral de la viga variable y sus secciones lejos de "
        "la columna van en el diseño del miembro (Guía de Diseño 25). El modelo CalculiX "
        "termina antes del extremo de la cartela."]
    return varying + [
        "Viga W recta, horizontal o con pendiente de hasta 15°, continua sobre una columna "
        "vertical W o HSS o que termina cerca de ella. La viga y la columna como miembros "
        "(pandeo lateral de la viga entre arriostres, pandeo de la columna) van en el "
        "análisis global.",
        "Un apoyo sin sujeción lateral declarada no cumple. La fuerza y la rigidez de la "
        "sujeción son las del Apéndice 6 de AISC 360-22 para la columna más las del ala "
        "inferior comprimida de la viga, sumadas como en una viga-columna (§6.4(b)). La "
        "riostra y lo que sujeta el ala superior no se diseñan aquí.",
        "Los pernos giran sobre la cara comprimida de la columna (Guía de Diseño 24, "
        "ejemplo 6.1). En la pared de la columna solo trabaja la franja bajo el alma de la "
        "viga, o el ancho de los atiezadores que quedan sobre ella.",
        "Un par de atiezadores en el eje de una columna HSS sujeta la junta, pero no descarga "
        "el alma sobre las caras de la columna: para eso hacen falta dos pares.",
        "Modelo CalculiX: un tramo corto de la viga y de la columna, con el extremo de la "
        "columna fijo. La soldadura de los atiezadores no se modela (comparten nodos con la "
        "viga) y se verifica con el cálculo analítico.",
        "Sin requisitos sísmicos (AISC 341): el nudo no se diseña como conexión a momento de "
        "un pórtico sísmico.",
    ]
