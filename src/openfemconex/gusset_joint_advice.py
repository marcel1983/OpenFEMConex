# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the truss joints with a gusset.

All texts are the program's own words, not text of AISC.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from openconex.connections.bracing.brace import BraceKind
from openconex.connections.truss.gusset_joint import AngleChord, GussetJoint, HSSChord, TeeChord
from openconex.core.checks import CheckResult

from openfemconex import bracing_advice, truss_end_advice
from openfemconex import truss_end_project as te

__all__ = ["ADVICE", "advice_for", "installation_notes", "limitations", "recommendations"]

# start of the last part of the check id -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    ("fem_brace_bolt", "Agregue pernos a la barra, use un diámetro mayor o aumente el espesor de "
                       "la cartela."),
    ("fem_brace_weld", "Alargue los filetes de la barra o aumente su tamaño."),
    ("fem_chord_bolt", "Agregue pernos en el cordón, aumente su diámetro o use un cordón o una "
                       "cartela más gruesos."),
    ("fem_chord_weld", "Alargue la cartela en el cordón o aumente su soldadura."),
    ("fem_chord_indentation", "La cara del cordón se hunde o se levanta demasiado: alargue la "
                              "cartela, pásela a través del tubo o use un tubo de pared más "
                              "gruesa."),
    ("fem_gusset_strain", "Aumente el espesor de la cartela o agrándela."),
    ("fem_lap_strain", "Aumente el espesor o el ancho de la placa del HSS: la excentricidad la "
                       "dobla."),
    ("fem_brace_strain", "Use una barra de más espesor o alargue su unión a la cartela."),
    ("fem_chord_strain", "Use un cordón de más área o de alma más gruesa, o alargue la cartela."),
    ("fem_converged", "El modelo no llegó a toda la carga: revise la verificación del FEM con el "
                      "ratio más alto. Si la barra comprimida se fue de lado, la cartela pandea: "
                      "aumente su espesor o acerque la barra al cordón."),
    ("member_yield", "Use una barra de más área o de un acero más resistente."),
    ("member_rupture", "Alargue la unión de la barra (baja el rezago de corte), use más pernos por "
                       "línea o una barra de más área."),
    ("brace_weld", "Alargue los filetes de la barra o aumente su tamaño sin pasar del máximo que "
                   "admite el espesor del ala o de la pared."),
    ("angle_base_metal", "Alargue los filetes de la barra o use ángulos más gruesos."),
    ("hss_wall_shear", "Alargue los filetes de la ranura o use un HSS de pared más gruesa."),
    ("gusset_shear_", "Alargue los filetes de la barra o aumente el espesor de la cartela."),
    ("weld_min_size", "Aumente el filete de la barra al mínimo de la Tabla J2.4 para el espesor "
                      "más delgado."),
    ("weld_max_size", "Reduzca el filete de la barra: en un borde de 1/4 in o más, el máximo es su "
                      "espesor menos 1/16 in (§J2.2b)."),
    ("weld_min_length", "Alargue los filetes de la barra: el mínimo es cuatro veces su tamaño."),
    ("bolts_angle", "Agregue pernos por línea, aumente su diámetro o use ángulos más gruesos."),
    ("bolts_gusset", "Agregue pernos por línea, aumente su diámetro o el espesor de la cartela."),
    ("bolts_lap", "Agregue pernos por línea, aumente su diámetro o el espesor de la placa del "
                  "HSS."),
    ("angle_block_shear", "Agregue pernos por línea, aumente el paso o use ángulos más gruesos."),
    ("gusset_block_shear", "Agregue pernos por línea, aumente el paso o el espesor de la "
                           "cartela."),
    ("lap_eccentric", "Aumente el espesor de la placa del HSS o acorte el tramo entre el último "
                      "perno y el tubo. El HSS soldado a la cartela no tiene esta excentricidad."),
    ("gusset_eccentric", "Aumente el espesor de la cartela. El HSS soldado a la cartela no tiene "
                         "esta excentricidad."),
    ("lap_width", "Aumente el ancho de la placa del HSS para que quepan los filetes a los dos "
                  "lados del tubo."),
    ("lap_", "Aumente el espesor o el ancho de la placa del HSS, o el largo de sus filetes."),
    ("tube_clearance", "Aumente la distancia del último perno al tubo: el HSS toca la cartela."),
    ("bolt_gage_min_spacing", "Separe más las dos líneas de pernos de la barra (mínimo 2⅔ d, "
                              "§J3.3)."),
    ("bolt_min_spacing", "Aumente el paso de los pernos de la barra (mínimo 2⅔ d, §J3.3)."),
    ("bolt_gage_max_spacing", "Acerque las dos líneas de pernos de la barra (máximo de §J3.5)."),
    ("bolt_max_spacing", "Reduzca el paso de los pernos de la barra (máximo de §J3.5)."),
    ("bolt_min_edge", "Aleje los pernos del borde de la barra (mínimo de la Tabla J3.4): aumente "
                      "la distancia al extremo o use un ala más ancha."),
    ("bolt_max_edge", "Acerque los pernos al borde de la barra (máximo de §J3.5)."),
    ("gusset_bolt_min_edge", "Aumente lo que la cartela sobresale de la unión de la barra: sus "
                             "pernos quedan muy cerca del borde (mínimo de la Tabla J3.4)."),
    ("whitmore_buckling", "Aumente el espesor de la cartela o acerque la punta de la barra al "
                          "cordón: el largo sin apoyo es lo que más cuenta."),
    ("whitmore_", "Aumente el espesor de la cartela o alargue la unión de la barra, para que la "
                  "fuerza se reparta en más ancho."),
    ("joint_inside", "La unión de la barra se sale de la cartela: alargue el borde de la cartela "
                     "en el cordón o lo que sobresale de la unión."),
    ("clearance_members", "Las dos barras chocan o quedan muy juntas: aleje del nudo la punta de "
                          "una de ellas, o deje la punta vacía para que la coloque el programa."),
    ("clearance", "La barra choca con el cordón o queda muy cerca: aleje su punta del nudo, o "
                  "déjela vacía para que la coloque el programa."),
    ("connector_spacing", "Acerque los conectores entre los dos ángulos (§E6.2)."),
    ("partial_shear", "Aumente el espesor de la cartela o el largo de su borde en el cordón: el "
                      "plano junto a la diagonal comprimida fluye por corte."),
    ("gusset_chord_rupture", "Aumente el espesor de la cartela, alárguela en el cordón o separe "
                             "más los pernos."),
    ("gusset_chord_edge", "Aumente el espesor de la cartela o su largo en el cordón."),
    ("gusset_middle", "Aumente el espesor de la cartela o su altura entre las dos barras."),
    ("gusset_free_edge", "Aumente el espesor de la cartela: su borde libre entre las dos barras "
                         "puede pandear."),
    ("chord_weld_min_size", "Aumente el filete de la cartela al cordón al mínimo de la Tabla "
                            "J2.4."),
    ("chord_weld_max_size", "Reduzca el filete de la cartela al cordón: el máximo es el espesor "
                            "del ala menos 1/16 in (§J2.2b)."),
    ("chord_weld_min_length", "Alargue los filetes de la cartela al cordón: el mínimo es cuatro "
                              "veces su tamaño."),
    ("chord_weld_fit", "La soldadura del cordón no cabe en la cartela: alargue la cartela o acorte "
                       "la soldadura (en un cordón T, reduzca la garganta)."),
    ("chord_weld", "Aumente el filete de la cartela al cordón o alargue la cartela: el momento de "
                   "la cartela baja con el cuadrado de su largo."),
    ("chord_base_metal", "Alargue la cartela en el cordón o use un cordón o una cartela más "
                         "gruesos."),
    ("chord_bolts", "Agregue pernos en el cordón (alargan también la cartela), aumente su diámetro "
                    "o use un cordón o una cartela más gruesos."),
    ("chord_bolt_gage_", "Corrija la distancia entre las dos líneas de pernos del cordón (§J3.3 y "
                         "§J3.5)."),
    ("chord_bolt_min_spacing", "Aumente el paso de los pernos del cordón (mínimo 2⅔ d, §J3.3)."),
    ("chord_bolt_max_spacing", "Reduzca el paso de los pernos del cordón (máximo de §J3.5)."),
    ("chord_bolt_min_edge", "Aleje los pernos del cordón del borde (mínimo de la Tabla J3.4): "
                            "alargue la cartela, corrija el gramil o reduzca lo que la cartela "
                            "queda hundida entre los ángulos."),
    ("chord_bolt_max_edge", "Acerque los pernos del cordón a los bordes (máximo de §J3.5)."),
    ("chord_stem_edge", "Alargue la cartela en el cordón o use una T de alma más gruesa."),
    ("chord_wall_shear", "Alargue la cartela en el cordón o use un HSS de pared más gruesa."),
    ("chord_plastification_ip", "Alargue la cartela en el cordón: la cara del HSS toma el momento "
                                "con muy poca rigidez. También sirve una pared más gruesa."),
    ("chord_plastification", "Use un HSS de pared más gruesa, alargue la cartela o hágala pasar a "
                             "través del tubo."),
    ("chord_face", "Alargue la cartela en el cordón (lo que más baja el momento sobre la cara), "
                   "use un HSS de pared más gruesa o haga pasar la cartela a través del tubo."),
    ("chord_section", "Use un cordón de más área: la fuerza axial y el momento junto al nudo "
                      "agotan su sección. Hacer coincidir los ejes de las barras en el eje del "
                      "cordón quita parte del momento."),
    ("chord_shear", "Use un cordón de más altura o de alma más gruesa, o alargue la cartela."),
    ("chord_rupture", "Use un cordón de más área, una sola línea de pernos o más pernos por "
                      "línea."),
    ("limit_chord_slenderness", "Fuera de los límites de la Guía de Diseño 24: use un HSS con B/t "
                                "de 40 o menos."),
    ("limit_material", "Fuera de los límites de la Guía de Diseño 24: use un acero de F_y no mayor "
                       "de 52 ksi y F_y/F_u no mayor de 0.8 (A500 Gr. C se acepta)."),
    ("chord_end_distance", "Aleje la cartela del extremo abierto del HSS o ciérrelo con una placa "
                           "de tapa."),
]


def advice_for(check_id: str) -> str:
    """What to change when the check ``check_id`` does not pass."""
    if own := truss_end_advice.advice_for(check_id):
        return own
    key = check_id.rsplit(".", 1)[-1]
    return next((text for part, text in ADVICE if key.startswith(part)),
                "Revise los datos que intervienen en esta verificación.")


def recommendations(checks: list[CheckResult]) -> list[tuple[str, list[str]]]:
    """(failing check, [what to change]), the worst first."""
    return bracing_advice.recommendations(checks, advice_for)


def installation_notes(data: Mapping[str, Any], joint: te.AnyJoint) -> list[str]:
    """What the fabrication and the erection must ensure for the analysis to be valid."""
    whole, joint = joint, te.base_of(joint)
    column = isinstance(whole, te.TrussColumnGusset)
    chord, members = None if column else joint.chord, list(joint.members.values())
    notes = ["Ejes de las barras en un mismo plano, con la posición de los datos: otra "
             "excentricidad agrega momento a la cartela y a su unión.",
             *te.notes(whole)] if te.is_end(data) else [
             "Cordón continuo en el nudo, y ejes de las barras y del cordón en un mismo plano, con "
             "la posición de los datos: otra excentricidad agrega momento a la cartela y al "
             "cordón."]
    if isinstance(chord, AngleChord):
        notes.append("Los dos ángulos del cordón en contacto con la cartela en todo su largo, con "
                     "separadores del espesor de la cartela entre los nudos.")
        if chord.bolts is None:
            notes.append("Filetes de la cartela al cordón en los dos ángulos y por sus dos lados, "
                         "del tamaño y largo de los datos.")
    elif isinstance(chord, TeeChord):
        notes.append("Borde de la cartela alineado con el alma de la T; soldadura a tope con "
                     "placas de respaldo o repelado, e inspección por ultrasonido si es de "
                     "penetración completa.")
    elif isinstance(chord, HSSChord):
        notes.append("Ranuras del cordón centradas en sus dos caras, soldadas en las dos: la "
                     "cartela pasante necesita las dos soldaduras." if chord.through else
                     "Cartela centrada en la cara del HSS, con un filete en cada lado en todo su "
                     "largo.")
    if any(m.fillets is not None for m in members):
        notes.append("Filetes de las barras de ángulos en el talón y en la punta del ala de cada "
                     "ángulo, del largo de los datos, y retornos en los extremos según §J2.2b.")
    if any(m.slotted for m in members):
        notes.append("Ranura del HSS centrada, con la holgura de los datos y sin muescas en su "
                     "extremo; los cuatro filetes del largo completo.")
    if any(m.bolts is not None for m in members) or \
            (isinstance(chord, AngleChord) and chord.bolts is not None):
        notes.append("Pernos al menos ajustados (snug-tight), con las superficies en contacto; "
                     "pretensados si la fuerza se invierte con frecuencia o hay fatiga.")
    if any(m.section.kind is BraceKind.DOUBLE_ANGLE for m in members):
        notes.append("Conectores entre los dos ángulos de cada barra a la separación de los datos "
                     "o del diseño de la barra (§E6 y §J3.5).")
    notes.append("Soldaduras según AWS D1.1, con inspección visual de todos los filetes.")
    return notes


def limitations(joint: te.AnyJoint) -> list[str]:
    """Scope of the calculation."""
    if not isinstance(joint, GussetJoint):
        return te.scope(joint)
    out = [
        "Nudos planos de una a tres barras (ángulos sencillos o dobles y HSS) con una sola "
        "cartela y cordón continuo. No cubre el empalme del cordón en el nudo ni el nudo de "
        "apoyo de la armadura.",
        "Se verifica el nudo y la sección del cordón a cada lado. El pandeo de las barras y del "
        "cordón corresponde al diseño de la armadura.",
        "La cartela pasa al cordón la resultante de las barras con esfuerzos uniformes por fuerza "
        "y de dos bloques por momento. La mitad del momento de las excentricidades va a cada lado "
        "del cordón.",
        "El plano parcial de corte junto a la diagonal comprimida no está en AISC 360-22 con ese "
        "nombre: viene de ensayos de cartelas de puentes (proyecto NCHRP 12-84). Cuenta en el "
        "veredicto.",
        "Sin fatiga ni requisitos sísmicos de AISC 341.",
    ]
    out.append("El modelo CalculiX toma el tramo del cordón junto al nudo, sin arriostre "
               "lateral en el nudo, y las puntas de las barras libres de moverse fuera del "
               "plano pero no de girar. Los pernos no tienen holgura y la rotura de pernos y "
               "soldaduras no se modela: se verifica con la fuerza de cada uno.")
    out.append("Si gobierna el pandeo de la cartela en el modelo CalculiX, use la malla "
               "normal: con la malla rápida la carga de pandeo de una cartela delgada "
               "sale entre 10 y 16 % mayor.")
    if isinstance(joint.chord, HSSChord):
        out.append("Cara del cordón HSS con líneas de fluencia de la Guía de Diseño 24 y suma "
                   "lineal de la fuerza y el momento. Con cartela pasante solo se duplica la "
                   "resistencia a la fuerza perpendicular: para el momento no hay un "
                   "valor publicado.")
        out.append("En el modelo CalculiX la cara del cordón HSS puede moverse hasta un 3 % del "
                   "ancho del tubo (IIW y CIDECT, no AISC 360-22). La cartela no se apoya en el "
                   "tubo: toda la fuerza pasa por los filetes.")
    if any(m.section.kind is BraceKind.ANGLE for m in joint.members.values()):
        out.append("Ángulo sencillo: su excentricidad fuera del plano de la cartela no entra en "
                   "las verificaciones.")
    return out
