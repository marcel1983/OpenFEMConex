# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the bolted splice of single
and double angles.

The recommendations say what to change for every check that does not pass; they are
qualitative, so solve again after each change. The installation requirements are what
the construction must ensure for the assumptions of the analysis to hold. All texts are
the program's own words, not text of AISC.
"""

from __future__ import annotations

from typing import Any

from openconex.connections.splice.angle import AngleSplice
from openconex.core.checks import CheckResult

__all__ = ["ADVICE", "installation_notes", "limitations", "recommendations"]

# check id prefix -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    ("angle_splice.v_bolts", "Use pernos de mayor diámetro, rosca excluida, más filas en el "
                             "ala vertical o más distancia al borde (el desgarro del perno "
                             "extremo suele gobernar)."),
    ("angle_splice.h_bolts", "Use pernos de mayor diámetro, rosca excluida, más filas en el "
                             "ala horizontal o más distancia al borde (el desgarro del perno "
                             "extremo suele gobernar)."),
    ("angle_splice.v_slip", "Use más pernos o una superficie de clase B."),
    ("angle_splice.h_slip", "Use más pernos o una superficie de clase B."),
    ("angle_splice.member_a_tension_yielding", "El angular A no alcanza: use un perfil "
                                               "mayor."),
    ("angle_splice.member_b_tension_yielding", "El angular B no alcanza: use un perfil "
                                               "mayor."),
    ("angle_splice.member_", "Empalme las dos alas (U mayor) o alargue el grupo de pernos "
                             "(más filas) para reducir el desfase x̄/l; si no basta, use un "
                             "angular mayor."),
    ("angle_splice.v_block_shear", "Alargue el grupo de pernos del ala vertical o aumente "
                                   "la distancia al extremo del angular."),
    ("angle_splice.h_block_shear", "Alargue el grupo de pernos del ala horizontal o aumente "
                                   "la distancia al extremo del angular."),
    ("angle_splice.v_element_interaction", "La placa de un solo lado trabaja excéntrica: "
                                           "aumente su espesor o su ancho, o empalme también "
                                           "la otra ala."),
    ("angle_splice.h_element_interaction", "La placa de un solo lado trabaja excéntrica: "
                                           "aumente su espesor o su ancho, o empalme también "
                                           "la otra ala."),
    ("angle_splice.v_element_compression", "Aumente el espesor de la placa del ala vertical "
                                           "o acerque las filas de pernos a la junta."),
    ("angle_splice.h_element_compression", "Aumente el espesor de la placa del ala "
                                           "horizontal o acerque las filas de pernos a la "
                                           "junta."),
    ("angle_splice.v_element", "Aumente el espesor, el ancho o el grado de la placa del ala "
                               "vertical."),
    ("angle_splice.h_element", "Aumente el espesor, el ancho o el grado de la placa del ala "
                               "horizontal."),
    ("angle_splice.nested", "Use un angular de empalme mayor o más grueso."),
    ("angle_splice.gap_fit", "La placa central no cabe entre los angulares: ajuste su "
                             "espesor a la separación entre espaldas (con rellenos si "
                             "hace falta)."),
    ("angle_splice.filler_thickness", "Con rellenos de más de 1/4 in, desarrolle el relleno "
                                      "(más pernos que lo atraviesen) o acepte la reducción "
                                      "de §J5.2 en el cortante de los pernos."),
    ("angle_splice.v_gage_fillet", "El gramil del ala vertical cae sobre el chaflán del "
                                   "angular: aléjelo de la espalda."),
    ("angle_splice.h_gage_fillet", "El gramil del ala horizontal cae sobre el chaflán del "
                                   "angular: aléjelo de la espalda."),
    ("angle_splice.fem_v_bolt", "El perno más cargado del ala vertical en el modelo "
                                "CalculiX no alcanza: use pernos mayores o más filas."),
    ("angle_splice.fem_h_bolt", "El perno más cargado del ala horizontal en el modelo "
                                "CalculiX no alcanza: use pernos mayores o más filas."),
    ("angle_splice.fem_element_strain", "Las placas o ángulos de empalme se deforman "
                                        "plásticamente en el modelo: aumente su espesor o su "
                                        "ancho."),
    ("angle_splice.fem_member_strain", "Los ángulos se deforman plásticamente en el modelo: "
                                       "empalme las dos alas o use un perfil mayor."),
    ("angle_splice.fem_converged", "El modelo no llegó a toda la carga: el empalme no la "
                                   "resiste; refuércelo según las verificaciones que no "
                                   "cumplen."),
    ("angle_splice.", "Corrija la disposición de pernos para cumplir las distancias de §J3.3 "
                      "a §J3.5."),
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


def installation_notes(data: dict[str, Any], conn: AngleSplice) -> list[str]:
    """What the construction must ensure for the analysis to be valid."""
    notes = [
        "Extremos de los angulares cortados a escuadra, con la separación en la junta de "
        "los datos; el empalme transmite toda la fuerza por los pernos, no por contacto.",
        "Agujeros del tipo de los datos, perforados o punzonados y escariados; las "
        "distancias entre pernos y a los bordes según los datos (no menores que las de "
        "§J3.3 y §J3.4).",
        "Placas o angular de empalme en contacto con las alas en toda su superficie, sin "
        "rebabas ni pintura gruesa entre las piezas.",
    ]
    if conn.kind.double:
        notes.append("Separación entre las espaldas de los angulares mantenida por la placa "
                     "central o por rellenos; los rellenos de los datos atravesados por los "
                     "pernos del empalme.")
    if conn.kind.nested:
        notes.append("Angular de empalme anidado con la arista del talón redondeada o "
                     "achaflanada para que asiente sobre el radio del angular principal.")
    if conn.slip_critical:
        notes.append("Pernos pretensados (Tabla J3.1) con un método aprobado y superficies "
                     "de contacto de la clase supuesta, sin pintura en la zona de los "
                     "pernos.")
    else:
        notes.append("Pernos ajustados al contacto firme (snug-tight) como mínimo; con "
                     "cargas que invierten de signo o vibración, pretensados.")
    return notes


def limitations(data: dict[str, Any], conn: AngleSplice) -> list[str]:
    """Scope of the calculation."""
    return [
        "Empalme por pernos de angulares sencillos o dobles con placas o angular de empalme "
        "en una o las dos alas; sin soldaduras.",
        "La fuerza de cada ala sale de la distribución elástica de la sección del angular "
        "(N, flexión en los dos ejes con el producto de inercia); el cortante V se reparte "
        "entre las alas paralelas a él. Las cargas son las de la junta, no las de la barra.",
        "La barra completa (pandeo, esbeltez) no se verifica: va en el análisis global. "
        "La tracción del angular usa U de la Tabla D3.1 y el bloque de cortante de §J4.3.",
        "Las placas comprimidas se verifican con §J4.4 (K = 0.65 entre las filas de pernos "
        "más cercanas a la junta); la placa de un solo lado, con la interacción de §H1 por "
        "la excentricidad.",
        "Rellenos según §J5.2; sin requisitos sísmicos (AISC 341).",
        "Modelo CalculiX: ángulos y elementos de empalme con un hexaedro en el espesor, sin "
        "redondeo del talón ni rellenos; los pernos son cubos con la ley de la Parte 7 "
        "entre los agujeros, sin holgura ni pretensión, y las chapas se mantienen juntas "
        "con resortes rígidos en cada perno (sin contacto entre ellas). El desgarro y el "
        "bloque de cortante se verifican solo en el diseño analítico.",
    ]
