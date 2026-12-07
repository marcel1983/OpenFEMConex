# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the truss support on an HSS
or W column.

The recommendations say what to change for every check that does not pass; they are
qualitative, so solve again after each change. The installation requirements are what
the construction must ensure for the assumptions of the analysis to hold. All texts
are the program's own words, not text of AISC.
"""

from __future__ import annotations

from typing import Any

from openconex.connections.truss.support import TrussSupport
from openconex.core.checks import CheckResult

__all__ = ["ADVICE", "installation_notes", "limitations", "recommendations"]

# check id prefix -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    ("truss.column_wall_plastification",
     "La pared de la HSS cede bajo los atiezadores: alargue el lado del atiezador sobre la "
     "pared, use una columna de pared más gruesa o agregue una placa de refuerzo en la cara "
     "lateral de la HSS."),
    ("truss.stiffener_wall_weld", "Aumente el filete o el lado del atiezador sobre la pared "
                                  "de la HSS."),
    ("truss.stiffener_plate_weld", "Aumente el filete o el lado del atiezador sobre la placa "
                                   "de columna."),
    ("truss.stiffener_yielding", "Use un atiezador más grueso o más largo sobre la pared."),
    ("truss.column_sidewall", "Las paredes laterales de la HSS no toman la fuerza: alargue la "
                              "placa de columna, use una HSS de pared más gruesa o agregue "
                              "placas de refuerzo en las paredes laterales."),
    ("truss.column_plate_weld", "Aumente la garganta de la ranura acampanada (proceso GMAW) "
                                "o alargue la placa de columna."),
    ("truss.column_plate_panel", "Aumente el espesor de la placa de columna o acerque los "
                                 "atiezadores (menos paso entre filas)."),
    ("truss.truss_plate_panel", "Aumente el espesor de la placa de armadura o acerque los "
                                "pernos a la soldadura de las barras."),
    ("truss.column_plate_prying", "Aumente el espesor de la placa de columna para reducir la "
                                  "acción de palanca."),
    ("truss.truss_plate_prying", "Aumente el espesor de la placa de armadura para reducir la "
                                 "acción de palanca."),
    ("truss.bolt_tension", "Use pernos de mayor diámetro o grado, o más filas de pernos."),
    ("truss.bolt_combined", "Use pernos de mayor diámetro o grado, o más pernos."),
    ("truss.bolt_shear", "Use pernos de mayor diámetro, rosca excluida o más pernos."),
    ("truss.bolt_slip", "Use más pernos o una superficie de clase B."),
    ("truss.column_plate_bearing", "Aumente el espesor de la placa de columna."),
    ("truss.truss_plate_bearing", "Aumente el espesor de la placa de armadura."),
    ("truss.column_plate_tearout", "Aumente la distancia al borde o el espesor de la placa."),
    ("truss.truss_plate_tearout", "Aumente la distancia al borde o el espesor de la placa."),
    ("truss.column_web_compression", "El alma de la W cede bajo la compresión de la placa: "
                                     "agregue atiezadores de continuidad o una placa de "
                                     "refuerzo del alma, o use una W de alma más gruesa."),
    ("truss.column_web_crippling", "El alma de la W se aplasta: agregue atiezadores de "
                                   "continuidad o use una W de alma más gruesa."),
    ("truss.column_web_tension", "El alma de la W cede bajo la tracción de los pernos: "
                                 "agregue atiezadores de continuidad o reparta los pernos "
                                 "en más filas."),
    ("truss.column_flange_bearing", "El ala de la columna es delgada para el aplastamiento: "
                                    "use una W de ala más gruesa o pernos mayores."),
    ("truss.column_flange_tearout", "Aumente la distancia al borde del ala o use una W de "
                                    "ala más gruesa."),
    ("truss.column_flange", "Aumente el ala de la columna (otra W) o agregue placas de "
                            "respaldo; reduzca el gramil para bajar la palanca."),
    ("truss.member_weld", "Alargue las soldaduras de la barra o aumente el filete."),
    ("truss.member_yielding", "La barra no alcanza: use un perfil mayor."),
    ("truss.member_rupture", "Suelde todos los elementos de la barra (U = 1) o use un perfil "
                             "mayor."),
    ("truss.fem_bolt_tension", "El perno más traccionado del modelo CalculiX (con la "
                               "acción de palanca) no alcanza: aumente el espesor de las "
                               "placas, ponga un atiezador junto a la fila más cargada o use "
                               "pernos mayores."),
    ("truss.fem_bolt_shear", "Use pernos de mayor diámetro o más pernos."),
    ("truss.fem_stiffener_wall_weld", "Aumente el filete o el lado del atiezador sobre la "
                                      "pared de la HSS."),
    ("truss.fem_stiffener_plate_weld", "Aumente el filete o el lado del atiezador sobre la "
                                       "placa de columna."),
    ("truss.fem_column_strain", "La pared de la HSS se deforma plásticamente en el modelo: "
                                "alargue el atiezador sobre la pared, use una HSS de pared más "
                                "gruesa o agregue una placa de refuerzo."),
    ("truss.fem_column_plate_strain", "Aumente el espesor de la placa de columna o acerque "
                                      "los atiezadores."),
    ("truss.fem_truss_plate_strain", "Aumente el espesor de la placa de armadura."),
    ("truss.fem_stiffener_strain", "Use atiezadores más gruesos o más largos."),
    ("truss.fem_converged", "El modelo no llegó a toda la carga: la conexión no la resiste; "
                            "refuércela según las verificaciones que no cumplen."),
    ("truss.", "Corrija la disposición de pernos para cumplir las distancias de §J3.3 a "
               "§J3.5."),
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
        text = next((a for prefix, a in ADVICE if r.id.startswith(prefix)),
                    "Revise los datos que intervienen en esta verificación.")
        out.append((tr("{check} ({combo}, ratio {ratio})", check=check_title(r), combo=tr(r.combo),
                          ratio=f"{r.ratio:.2f}"), [text]))
    return out


def installation_notes(data: dict[str, Any], conn: TrussSupport) -> list[str]:
    """What the construction must ensure for the analysis to be valid."""
    if conn.is_w:
        first = ("Placa de armadura apoyada directamente sobre el ala de la columna W, con "
                 "los agujeros del ala en la disposición de los datos (gramil dentro del "
                 "ala, a distancia del alma para la llave).")
    else:
        first = ("Placa de columna soldada en taller a las esquinas de la HSS con ranura "
                 "acampanada en todo su largo, del proceso de los datos (la garganta "
                 "efectiva depende de él, Tabla J2.2).")
    notes = [
        first,
        "Barras de la armadura soldadas a su placa con el filete y la longitud de los "
        "datos, con los ejes de las barras en los puntos de trabajo del modelo.",
        "La placa y la cara de apoyo planas y en contacto en toda la zona comprimida; "
        "pernos en agujeros estándar.",
        "Soldaduras con un procedimiento calificado (WPS) según AWS D1.1, electrodo de los "
        "datos y soldadores calificados; inspección visual de todas las soldaduras.",
    ]
    if getattr(conn.column, "stiffener", None) is not None:
        notes.insert(1, "Atiezadores triangulares entre las filas de pernos, soldados a la "
                        "placa de columna y a la pared lateral de la HSS a los dos lados, con "
                        "los lados y el filete de los datos; no los suelde a la cara de la "
                        "HSS bajo la placa.")
    if conn.bolts.slip_critical:
        notes.append("Pernos pretensados (Tabla J3.1) con un método aprobado y superficies "
                     "de contacto de la clase supuesta, sin pintura en la zona de los "
                     "pernos.")
    else:
        notes.append("Pernos ajustados al contacto firme (snug-tight) como mínimo; con "
                     "cargas que invierten de signo (viento), pretensados.")
    return notes


def limitations(data: dict[str, Any], conn: TrussSupport) -> list[str]:
    """Scope of the calculation."""
    if conn.is_w:
        return [
            "Columna W con la placa de armadura pernada a su ala, sin placa de columna ni "
            "atiezadores. El ala se verifica como placa (aplastamiento, desgarro, palanca y "
            "panel) y el alma con la fluencia local y el aplastamiento (§J10.2, §J10.3) "
            "frente a la fuerza de compresión y de tracción de las filas de pernos.",
            "La columna completa no se verifica como barra; verifíquela en el análisis "
            "global. Sin atiezadores de continuidad ni placas de refuerzo del alma: si el "
            "alma no cumple, agréguelos y revíselos aparte.",
            "Modelo CalculiX: alas y alma de la W con un hexaedro en el espesor, la placa de "
            "armadura en contacto con el ala, los pernos resortes (tracción E·A/L, cortante "
            "de la ley de la Parte 7 en su rigidez inicial) sin pretensión, y la columna "
            "elástica a más de un cuarto de su peralte de la placa, con el extremo inferior "
            "empotrado y el superior guiado; el momento M_c de la columna no se aplica.",
            "Las barras se verifican solo en la zona de la conexión (soldadura y tracción "
            "del extremo); el pandeo y la resistencia de las barras van en el análisis "
            "global.",
            "Sin bloque de cortante de la placa de armadura alrededor de las soldaduras de "
            "las barras ni requisitos sísmicos (AISC 341).",
            "Las fuerzas de las barras se dan en sus ejes, en los puntos de trabajo del "
            "modelo; el programa las suma en el centro de los pernos.",
        ]
    return [
        "Columna HSS rectangular con la placa sobre una cara (la columna W es el otro tipo "
        "de apoyo).",
        "La columna completa no se verifica como barra: su axial y su momento solo "
        "corrigen Q_f (§K1.3). Verifíquela en el análisis global.",
        "La plastificación de la pared de la HSS bajo los atiezadores es un análisis "
        "racional (§J3.13) con la línea de fluencia de la Ec. K2-13 de AISC 360-10; el "
        "panel de placa entre atiezadores, un mecanismo de líneas de fluencia. Ninguno "
        "tiene un ejemplo publicado: el modelo CalculiX los contrasta (deformación plástica "
        "de la pared, de los atiezadores y de las placas).",
        "Modelo CalculiX: las barras son cuerpos rígidos sobre su huella en la placa de "
        "armadura, los pernos resortes (tracción E·A/L, cortante de la ley de la Parte 7 en "
        "su rigidez inicial) sin pretensión, y la columna es elástica a más de B/4 de las "
        "placas, con el extremo inferior empotrado y el superior guiado; el momento M_c de "
        "la columna no se aplica en el modelo.",
        "Las barras se verifican solo en la zona de la conexión (soldadura y tracción del "
        "extremo); el pandeo y la resistencia de las barras van en el análisis global.",
        "Sin bloque de cortante de la placa de armadura alrededor de las soldaduras de las "
        "barras ni requisitos sísmicos (AISC 341).",
        "Las fuerzas de las barras se dan en sus ejes, en los puntos de trabajo del modelo; "
        "el programa las suma en el centro de los pernos.",
    ]
