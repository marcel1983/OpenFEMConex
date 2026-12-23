# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the embedded plate.

The checks of the shear tab keep their advice (:mod:`openfemconex.shear_tab_advice`). All
texts are the program's own words, not text of ACI or AISC.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from openconex.connections.embedded_plate.check import MemberKind
from openconex.core.checks import CheckResult

from openfemconex import bracing_advice, shear_tab_advice
from openfemconex.i18n import tr

__all__ = ["ADVICE", "advice_for", "installation_notes", "limitations", "recommendations"]

# check id -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    ("anchor.steel_tension", "Agregue pernos de cabeza, use un diámetro mayor o separe más las "
                             "filas para bajar la tracción que deja el momento."),
    ("anchor.steel_shear", "Agregue pernos de cabeza o use un diámetro mayor."),
    ("anchor.concrete_breakout_tension",
     "Use pernos de cabeza más largos, separe más las filas, acerque los pernos de la placa simple "
     "al concreto (a menor) o agregue refuerzo de anclaje a tracción."),
    ("anchor.pullout", "Agregue pernos de cabeza o use un diámetro mayor: su cabeza apoya en más "
                       "área de concreto."),
    ("anchor.side_face_blowout", "Aleje los pernos de cabeza del borde o sepárelos más."),
    ("anchor.pryout", "Use pernos de cabeza más largos o sepárelos más."),
    ("anchor.interaction", "Los pernos trabajan a tracción y corte a la vez: mejore primero la "
                           "verificación de tracción o de corte de mayor ratio."),
    ("anchor.ductile_steel", "El concreto rompe antes de que fluyan los pernos: use pernos más "
     "largos o de menor diámetro, sepárelos más, agregue refuerzo de anclaje o elija otra opción "
     "sísmica."),
    ("anchor.reinforcement_", "Alargue las barras del refuerzo de anclaje más allá de la "
                              "superficie de rotura, use barras más delgadas o acérquelas al "
                              "perno."),
    ("anchor.reinforcement", "Agregue ramas de refuerzo de anclaje o use barras de mayor "
                             "diámetro."),
    ("anchor.shear_reinforcement_development",
     "Alargue las horquillas más allá de la superficie de rotura o use barras más delgadas."),
    ("anchor.shear_reinforcement", "Agregue ramas de horquilla o use barras de mayor diámetro."),
    ("anchor.", "Agregue pernos de cabeza, use un diámetro mayor o pernos más largos."),
    ("embedded_plate.breakout_shear_edge",
     "Aleje la placa del borde hacia el que empuja el corte, agregue refuerzo de borde (ψ_c,V de "
     "1.2 o 1.4) o use horquillas de refuerzo de anclaje a corte."),
    ("embedded_plate.breakout_shear_side",
     "Use una columna más ancha, centre la placa, acerque las columnas de pernos o agregue "
     "refuerzo de borde (ψ_c,V de 1.2 o 1.4)."),
    ("embedded_plate.breakout_shear_couple",
     "Centre la placa simple en el grupo de pernos o separe más las filas: baja la torsión."),
    ("embedded_plate.bearing", "Use una placa embebida más gruesa: reparte la compresión en más "
                               "área de concreto."),
    ("embedded_plate.plate_bending", "Aumente el espesor de la placa embebida o acerque los pernos "
                                     "de cabeza a la placa simple."),
    ("embedded_plate.plate_bearing_bending", "Aumente el espesor de la placa embebida."),
    ("embedded_plate.member_flexure", "Agregue barras verticales, use un muro o una columna de "
                                      "mayor espesor o reduzca la distancia a."),
    ("embedded_plate.fem_plate_strain", "Aumente el espesor de la placa embebida."),
    ("embedded_plate.stretch_length", "Use pernos de cabeza más largos: a tracción sísmica deben "
     "poder estirarse en 8 diámetros."),
    ("embedded_plate.stud_spacing", "Separe los pernos de cabeza al menos 4 veces su diámetro."),
    ("embedded_plate.stud_diameter", "Use una placa embebida más gruesa o pernos de menor "
                                     "diámetro."),
    ("embedded_plate.stud_back_cover", "Use pernos de cabeza más cortos o un elemento de concreto "
                                       "más grueso: falta recubrimiento detrás de la cabeza."),
    ("embedded_plate.stud_side_cover", "Aleje los pernos de cabeza del borde del concreto: falta "
                                       "recubrimiento aun con la tolerancia de colocación."),
    ("embedded_plate.tab_on_plate", "Use una placa embebida más alta o una placa simple más corta: "
                                    "la soldadura debe caber aun con la tolerancia de colocación."),
    ("embedded_plate.reinforcement_distance", "Acerque el refuerzo de anclaje a los pernos: a no "
                                              "más de 0.5 h_ef."),
    ("_plate.support_thickness", "Use una placa embebida más gruesa."),
    ("_plate.compression", "Reduzca la distancia a o aumente el espesor de la placa simple."),
]


def advice_for(check_id: str) -> str:
    """What to change when the check ``check_id`` does not pass."""
    if check_id.startswith("embedded_plate.fem."):  # the same limit state, with FEM forces
        key = check_id.removeprefix("embedded_plate.fem.")
        check_id = ("embedded_plate." if key == "bearing" or key.startswith("breakout_")
                    else "anchor.") + key
    return next((text for part, text in [*ADVICE, *shear_tab_advice.ADVICE] if part in check_id),
                "Revise los datos que intervienen en esta verificación.")


def recommendations(checks: list[CheckResult]) -> list[tuple[str, list[str]]]:
    """(failing check, [what to change]), the worst first."""
    return bracing_advice.recommendations(checks, advice_for)


def installation_notes(data: Mapping[str, Any], model) -> list[str]:
    """What the construction must ensure for the analysis to be valid."""
    conn = model.conn
    e = data.get("embedded") or {}
    notes = [
        "Pernos de cabeza AWS D1.1 tipo B, soldados a la placa por arco con férula en todo su "
        "contorno, con las pruebas de doblado y la inspección visual de AWS D1.1.",
        "Placa embebida a ras de la cara del concreto, fija a la formaleta antes del colado y sin "
        "burbujas detrás: el concreto debe vibrarse alrededor de los pernos.",
        tr("Desviación máxima de la placa en el sitio: {x} a cada lado y {y} arriba o abajo. Si es "
           "mayor, repita el cálculo con la posición medida antes de soldar la viga.",
           x=e.get("tolerance_x") or "1 in", y=e.get("tolerance_y") or "1 in"),
        "Placa simple soldada en el sitio en la línea de la viga, no en el centro de la placa "
        "embebida, con filetes a ambos lados del tamaño de los datos y sin sobrecalentar el "
        "concreto.",
        "Refuerzo del muro o la columna colocado sin cortar barras para dar paso a los pernos.",
    ]
    if conn.tension_bars is not None:
        notes.append("Refuerzo de anclaje a tracción a los lados de cada perno, a no más de la "
                     "distancia de los datos y anclado a los dos lados de la superficie de rotura.")
    if conn.hairpins is not None:
        notes.append("Horquillas a corte en contacto con los pernos más alejados del borde y lo "
                     "más cerca posible de la cara del concreto.")
    if (data.get("member") or {}).get("edge_reinforcement") in ("bars", "stirrups"):
        notes.append("Barra de borde No. 4 o mayor entre los pernos y el borde, con los estribos "
                     "que indiquen los datos.")
    tab = shear_tab_advice.installation_notes(dict(data), model.tab)
    return notes + tab[1:]


def limitations(data: Mapping[str, Any], model) -> list[str]:
    """Scope of the calculation."""
    conn = model.conn
    out = [
        "Viga de acero con placa simple, convencional o extendida, soldada a una placa embebida "
        "con pernos de cabeza en un muro o una columna rectangular. La reacción actúa en los "
        "pernos de la placa simple: los pernos de cabeza toman el corte V y el momento V·a.",
        "Pernos de cabeza y concreto por ACI 318-19 Capítulo 17, con combinaciones LRFD.",
        "La tracción de los pernos sale de una placa rígida en la que el concreto solo trabaja a "
        "compresión, en el contorno de la placa simple más una franja a su alrededor "
        "(interpretación del programa). La palanca por flexión de la placa no se incluye.",
        "Cada verificación usa la peor posición de la placa dentro de la tolerancia de "
        "colocación.",
        "No se cuenta la fricción entre la placa y el concreto.",
        "Modelo CalculiX: concreto elástico que no se fisura, en contacto sin fricción con la "
        "espalda de la placa, y pernos de cabeza sin adherencia. Las roturas del concreto no salen "
        "del modelo: se verifican con ACI 318-19 y las fuerzas que el modelo da a cada perno.",
        "La curva momento-giro no incluye el giro por fisuras del concreto: es más rígida que un "
        "ensayo cerca de la rotura.",
        "El modelo CalculiX no cubre las reacciones hacia arriba: esas combinaciones son solo "
        "analíticas.",
    ]
    if (data.get("seismic") or {}).get("use"):
        out.append("El Capítulo 17 de ACI 318-19 no cubre anclajes en zonas de articulación "
                   "plástica (§17.10.2): revise que la placa quede fuera de ellas.")
        if (data.get("seismic") or {}).get("option") == "ductile":
            out.append("Pernos dúctiles: el vástago debe poder estirarse 8 diámetros sin "
                       "adherencia. El programa revisa el largo, no la forma de lograrlo.")
        if (data.get("seismic") or {}).get("option") == "yield":
            out.append("Fluencia de la placa simple: el modelo CalculiX no se carga hasta esa "
                       "fuerza; las fuerzas de los pernos se amplían en proporción.")
    else:
        out.append("Sin requisitos sísmicos de anclaje (ACI 318-19 §17.10): no use este resultado "
                   "para categorías de diseño sísmico C a F sin activar la página Sismo.")
    if conn.member.bars is None:
        out.append("La flexión del muro o la columna por el momento de la conexión no se verifica: "
                   "faltan sus barras verticales. Revísela en el diseño del concreto.")
    if conn.hairpins is not None and conn.member.kind is MemberKind.COLUMN:
        out.append("Las horquillas no reemplazan la rotura del concreto paralela a los bordes "
                   "laterales de la columna, que se verifica siempre.")
    return out
