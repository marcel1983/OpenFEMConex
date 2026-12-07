# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the column supported on a
beam.

The recommendations say what to change for every check that does not pass; they are
qualitative, so solve again after each change. The installation requirements are what
the construction must ensure for the assumptions of the analysis to hold. All texts are
the program's own words, not text of AISC.
"""

from __future__ import annotations

from typing import Any

from openconex.connections.column_on_beam.hss_beam import ColumnOnHSSBeam
from openconex.core.checks import CheckResult

__all__ = ["ADVICE", "installation_notes", "limitations", "recommendations"]

P = "column_on_beam."
# check id prefix (without ".lower") -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    (P + "fem_bolt_tension", "El modelo CalculiX da más tracción en el perno que el diseño "
                             "analítico (palanca elástica): aumente el espesor de la "
                             "placa, use pernos de mayor diámetro o más filas, o agregue "
                             "atiezadores bajo los pernos."),
    (P + "fem_bolt_shear", "Use pernos de mayor diámetro, rosca excluida o más pernos."),
    (P + "fem_column_weld", "Aumente el filete de la columna o cepille el extremo para que "
                            "la compresión vaya por contacto."),
    (P + "fem_beam_strain", "La viga fluye en la junta: agregue atiezadores de apoyo o use "
                            "una viga de alma más gruesa."),
    (P + "fem_column_strain", "La columna fluye junto a la placa: use una columna mayor."),
    (P + "fem_plate_strain", "Aumente el espesor de la placa base."),
    (P + "fem_stiffener_strain", "Aumente el espesor o el ancho de los atiezadores."),
    (P + "fem_converged", "El modelo no llegó a toda la carga: la junta no la resiste; "
                          "refuerce la parte que fluye (vea la deformación plástica)."),
    (P + "bolt_tension", "Use pernos de mayor diámetro o más filas, o aleje las filas de "
                         "la columna (más brazo para el momento)."),
    (P + "bolt_shear", "Use pernos de mayor diámetro, rosca excluida o más pernos."),
    (P + "bolt_combined", "Use pernos de mayor diámetro o más pernos (tracción y corte "
                          "juntos)."),
    (P + "bolt_slip", "Use más pernos o de mayor diámetro."),
    (P + "plate_prying", "Aumente el espesor de la placa base o acerque los pernos a la "
                         "columna (menos efecto palanca)."),
    (P + "flange_prying", "El ala de la viga es delgada para la tracción de los pernos: "
                          "acerque los pernos al alma, use más pernos o agregue "
                          "atiezadores."),
    (P + "plate_bearing", "Aumente el espesor de la placa o use pernos mayores."),
    (P + "plate_tearout", "Aumente la distancia al borde o el paso de los pernos en la "
                          "placa."),
    (P + "flange_bearing", "Use pernos mayores o más pernos (el ala de la viga aplasta)."),
    (P + "flange_tearout", "Aleje los pernos del borde del ala o aumente el paso."),
    (P + "flange_local_bending", "Agregue atiezadores bajo la tracción o reduzca la "
                                 "tracción con más brazo entre filas de pernos."),
    (P + "web_tension", "Agregue atiezadores o reparta la tracción en más filas."),
    (P + "plate_overhang", "Aumente el espesor de la placa: la columna asienta fuera del "
                           "ala y la placa trabaja en voladizo."),
    (P + "column_weld", "Aumente el filete de la columna, use E80XX, una CJP o cepille el "
                        "extremo para que la compresión pase por contacto."),
    (P + "column_bearing", "Use una placa (o atiezadores) de mayor resistencia o una "
                           "columna de mayor área."),
    (P + "web_yielding", "Agregue atiezadores de apoyo o una placa base más larga y "
                         "gruesa (reparte la carga en más largo)."),
    (P + "web_crippling", "Agregue atiezadores de apoyo o una placa base más larga."),
    (P + "web_sidesway_buckling", "Arriostre lateralmente las alas en la columna o agregue "
                                  "atiezadores."),
    (P + "web_compression_buckling", "Agregue atiezadores de altura completa entre las "
                                     "dos columnas."),
    (P + "stiffener_compression", "Aumente el espesor o el ancho de los atiezadores, o use "
                                  "dos pares."),
    (P + "stiffener_bearing", "Aumente el ancho o el espesor de los atiezadores, o reduzca "
                              "el recorte de la esquina."),
    (P + "stiffener_weld", "Aumente el filete de los atiezadores al alma."),
    (P + "stiffener_width", "Ensanche los atiezadores (§J10.8: al menos b_f/3 − t_w/2)."),
    (P + "stiffener_thickness", "Use atiezadores más gruesos (§J10.8 y relación ancho a "
                                "espesor)."),
    (P + "beam_torsion", "Declare o agregue restricciones a la torsión de la viga (vigas "
                         "transversales o puntales) más cerca de la columna, o centre la "
                         "columna sobre el alma."),
    (P + "plate_min_", "Agrande la placa o separe los pernos (Tablas J3.3 y J3.4)."),
    (P + "plate_max_", "Reduzca la separación de los pernos en la placa (§J3.5)."),
    (P + "flange_min_edge", "Acerque los pernos al alma (gramil menor): falta distancia al "
                            "borde del ala."),
    (P + "flange_min_", "Separe los pernos (al menos 2 2/3 d, preferible 3 d)."),
    (P + "flange_max_", "Reduzca la separación de los pernos (§J3.5)."),
    (P + "beam_flange_gage", "Aumente el gramil: los agujeros deben quedar fuera del filete "
                             "entre el ala y el alma."),
    (P + "chord_plastification", "La cara del tubo se plastifica: use una columna más "
                                 "ancha (β mayor), una viga HSS de pared más gruesa, o una "
                                 "placa de apoyo que llegue a las paredes laterales."),
    (P + "chord_punching", "Aumente el espesor de la pared de la viga HSS."),
    (P + "chord_sidewall", "Las paredes laterales del tubo fluyen o se aplastan: use una "
                           "viga HSS de pared más gruesa o una placa más larga."),
    (P + "chord_distortion", "La sección del tubo se distorsiona bajo M_x: use una viga HSS "
                             "de pared más gruesa o reduzca el momento alrededor de la "
                             "viga."),
    (P + "chord_interaction", "Reduzca N o los momentos de la columna, o refuerce la cara "
                              "del tubo (columna más ancha, pared más gruesa o placa de "
                              "apoyo)."),
    (P + "branch_yielding", "La columna no reparte la carga en todo su contorno: use una "
                            "columna de pared más gruesa o una placa de apoyo."),
    (P + "hss_beam_section", "La viga HSS no resiste la flexión, el corte y la torsión en "
                             "la unión: use un tubo mayor."),
    (P + "plate_weld", "Aumente el filete de la placa al tubo (los biseles de las esquinas "
                       "dependen del espesor del tubo)."),
    (P + "hss_applicability", "Fuera de los límites de las Tablas K3.2A/K4.2A: cambie la viga HSS "
                              "(B/t y H/t ≤ 35) o la columna (β ≥ 0.25)."),
    (P + "hss_end_distance", "Aleje la columna del extremo del tubo (Ec. K1-7) o cierre el "
                             "extremo con una placa."),
    (P + "footprint_on_face", "La columna no cabe sobre el tubo: use una placa de apoyo "
                              "soldada al tubo."),
    (P + "fem_plate_weld", "Aumente el filete de la placa al tubo."),
    (P + "footprint_on_flange", "La columna no cabe sobre el ala: use una placa base "
                                "apernada (A-1) o gire la columna."),
    (P, "Corrija los datos que intervienen en esta verificación."),
]


def _base_id(check_id: str) -> str:
    return check_id.replace(P + "lower.", P)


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
        key = _base_id(r.id)
        text = next((a for prefix, a in ADVICE if key.startswith(prefix)),
                    "Revise los datos que intervienen en esta verificación.")
        out.append((tr("{check} ({combo}, ratio {ratio})", check=check_title(r),
                       combo=tr(r.combo), ratio=f"{r.ratio:.2f}"), [text]))
    return out


def _hss_notes(conn: ColumnOnHSSBeam) -> list[str]:
    notes = []
    if conn.milled:
        notes.append("Extremo de la columna cortado a escuadra y cepillado o fresado, en "
                     "contacto pleno con la placa o el tubo (§M2.6): la compresión pasa por "
                     "contacto y la soldadura solo toma la tracción y el corte.")
    if conn.plate is not None:
        notes.append("Placa de apoyo plana después de soldar la columna y asentada sobre la "
                     "cara del tubo; soldada al tubo en todo su contorno con el filete de "
                     "los datos (biseles abocinados en las esquinas si la placa llega a "
                     "ellas).")
    notes.append("Soldaduras de la columna del tamaño de los datos alrededor de todo el "
                 "contorno, con inspección visual según AWS D1.1; sobre la cara del tubo, "
                 "detalles de la Sección 9 de AWS D1.1 para uniones de tubos.")
    if conn.beam.end_distance is not None:
        notes.append("Extremo del tubo cerrado con una placa si la columna queda cerca del "
                     "extremo.")
    return notes


def installation_notes(data: dict[str, Any], conn) -> list[str]:
    """What the construction must ensure for the analysis to be valid."""
    if isinstance(conn, ColumnOnHSSBeam):
        return _hss_notes(conn)
    notes = []
    if conn.milled:
        notes.append("Extremo de la columna cortado a escuadra y cepillado o fresado, en "
                     "contacto pleno con la placa o el ala (§M2.6): la compresión pasa por "
                     "contacto y la soldadura solo toma la tracción y el corte.")
    if conn.plate is not None:
        notes += ["Placa base plana después de soldar la columna (enderezada si la "
                  "soldadura la deforma) y asentada sobre el ala de la viga en todo su "
                  "contacto.",
                  "Agujeros de la placa y del ala de la viga alineados; los del ala fuera "
                  "del filete entre el ala y el alma."]
        if conn.bolts is not None and conn.bolts.slip_critical:
            notes.append("Pernos pretensados (Tabla J3.1) con un método aprobado y "
                         "superficies de contacto limpias, clase A.")
        else:
            notes.append("Pernos al menos ajustados (snug-tight); pretensados si hay "
                         "tracción que se invierte, vibración o fatiga.")
    if conn.stiffeners is not None:
        notes.append("Atiezadores de apoyo ajustados (o soldados) al ala cargada y soldados "
                     "al alma con el filete de los datos, a cada lado del alma y bajo la "
                     "columna.")
    if conn.beam.torsion_span is not None:
        notes.append("Restricciones a la torsión de la viga (vigas transversales, puntales "
                     "o diafragmas) a la distancia de los datos, construidas antes de cargar "
                     "la columna.")
    if conn.beam.flanges_braced_at_load:
        notes.append("Alas de la viga arriostradas lateralmente en la columna, como se "
                     "declaró (§J10.4 no aplica).")
    notes.append("Soldaduras de la columna del tamaño de los datos alrededor de todo el "
                 "contorno, con inspección visual según AWS D1.1.")
    return notes


HSS_LIMITS = [
    "Columna vertical o inclinada (hasta 30° por eje) sobre la cara superior de una viga "
    "HSS rectangular o cuadrada, soldada directamente al tubo o a una placa soldada al "
    "tubo; sin pernos. La resistencia de la columna y de la viga como miembros va en el "
    "análisis global.",
    "Cara del tubo como unión en T (AISC 360-22: Ec. K4-6 a K4-9, §J10 y, para la cara y la "
    "rama, la Tabla C-K1.1 del Comentario con las ecuaciones de la 360-16) con la huella de la "
    "columna como rama (con placa, repartida 1:1 en su espesor). Una columna W es una rama "
    "rectangular equivalente y una redonda, una cuadrada de lado D con las resistencias "
    "por π/4 (Guía de Diseño 3 de CIDECT); entre β = 0.85 y 1 la plastificación se "
    "interpola. Q_f con la cara comprimida y el momento y la fuerza axial de la viga.",
    "Viga en la unión con la torsión completa M_x − (H/2) V_y y la mitad de las fuerzas "
    "de la columna a cada lado (§H1.1, §H3.2).",
    "El veredicto es el peor entre el diseño analítico y el modelo CalculiX: si uno no "
    "cumple, la conexión no cumple. Modelo CalculiX con el tubo de esquinas vivas, extremos "
    "empotrados a 1.5 H de la columna (columnas W y HSS rectangulares; las redondas solo "
    "con el diseño analítico).",
    "Sin requisitos sísmicos (AISC 341): para sistemas sísmicos, revise ASCE 7 §12.3.3.3 "
    "(elementos que soportan columnas discontinuas).",
]


def limitations(data: dict[str, Any], conn) -> list[str]:
    """Scope of the calculation."""
    if isinstance(conn, ColumnOnHSSBeam):
        return list(HSS_LIMITS)
    out = [
        "Columna vertical o inclinada (hasta 30° por eje, no en A-4) sobre el ala superior "
        "de una viga W. Las fuerzas son las del extremo de la columna en la placa: en ejes "
        "de la viga, o de la columna si está inclinada (se proyectan a los de la viga). La "
        "resistencia de la columna y de la viga como miembros va en el análisis global.",
        "Pernos con el eje neutro elástico de la Parte 7 del Manual (zona en contacto "
        "igual al traslape de la placa con el ala) y efecto palanca de la Parte 9 en la "
        "placa y en el ala de la viga.",
        "Alma de la viga con §J10.2 a §J10.5; con atiezadores de apoyo, los atiezadores "
        "toman toda la compresión como columna con 25 t_w de alma (12 t_w en un extremo), "
        "L_c = 0.75 h (§J10.8, §J4.4), y las verificaciones del alma no aplican.",
        "Torsión de la viga con la analogía de flexión de las alas de la Guía de Diseño 9: "
        "con torsión y sin restricciones declaradas, la verificación no cumple. Cuenta en "
        "el veredicto como las demás.",
        "El veredicto es el peor entre el diseño analítico y el modelo CalculiX: si uno no "
        "cumple, la conexión no cumple. Modelo CalculiX para columnas W y HSS "
        "rectangulares (las HSS redondas solo con el diseño analítico): pernos ajustados "
        "sin pretensión, contacto sin fricción entre la placa y el ala, extremos de la "
        "viga empotrados a 1.5 d de la columna.",
        "Sin requisitos sísmicos (AISC 341): para sistemas sísmicos, revise ASCE 7 "
        "§12.3.3.3 (elementos que soportan columnas discontinuas).",
    ]
    return out
