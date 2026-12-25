# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""What to change in a spliced chord or in a support of a truss when a check does not pass.

All texts are the program's own words, not text of AISC or ACI.
"""

from __future__ import annotations

__all__ = ["ADVICE", "advice_for"]

_CHORD = "Use un cordón de más área o de alas más gruesas."
_SPACING = "Aumente el paso o la separación entre las líneas de pernos (mínimo 2⅔ d, §J3.4)."
_FAR = "Acerque los pernos entre sí o a los bordes (máximos de §J3.6)."
_EDGE = "Aleje los pernos del borde (mínimo de la Tabla J3.4)."
_MIN = "Aumente el filete al mínimo de la Tabla J2.4 para el espesor más delgado."
_MAX = "Reduzca el filete: en un borde de 1/4 in o más, el máximo es su espesor menos 1/16 in " \
       "(§J2.2b)."
_SHORT = "Alargue el filete: el mínimo es cuatro veces su tamaño."
_BOLTS = "Agregue pernos o aumente su diámetro, o use partes más gruesas."


def _sizes(*prefixes: str) -> list[tuple[str, str]]:
    return [(p + key, text) for p in prefixes for key, text in (
        ("min_size", _MIN), ("max_size", _MAX), ("min_length", _SHORT))]


def _layout(*prefixes: str) -> list[tuple[str, str]]:
    return [(p + key, text) for p in prefixes for key, text in (
        ("gage_min_spacing", _SPACING), ("gage_max_spacing", _FAR), ("min_spacing", _SPACING),
        ("max_spacing", _FAR), ("min_edge", _EDGE), ("max_edge", _FAR))]


# start of the last part of the check id -> what to change (first match wins)
ADVICE: dict[str, list[tuple[str, str]]] = {
    "chord_splice": [
        ("fem_web_bolts", "Agregue pernos del cordón a la cartela o aumente su diámetro."),
        ("fem_web_weld", "Aumente el filete del cordón a la cartela o alargue la cartela."),
        ("fem_plate_bolts", "Agregue pernos a la placa de las alas o aumente su diámetro."),
        ("fem_plate_weld", "Alargue o aumente los filetes de la placa de las alas."),
        ("fem_plate_strain", "Aumente el ancho o el espesor de la placa de las alas."),
        ("fem_gusset_strain", "Ponga una placa en las alas del cordón o hágala más gruesa; una "
                              "cartela más gruesa ayuda menos."),
        ("fem_chord_strain", _CHORD),
        ("fem_converged", "El modelo no llegó a toda la carga: revise la verificación del FEM con "
                          "el mayor ratio y la placa de las alas."),
        ("cut_gusset", "Ponga una placa en las alas del cordón o hágala más gruesa o más ancha: "
                       "baja el centro de la sección hasta la fuerza. Una cartela más gruesa ayuda "
                       "menos, porque la excentricidad queda igual."),
        ("cut_shear", "Aumente el espesor de la cartela."),
        ("cut_plate", "Aumente el espesor o el ancho de la placa de las alas, o acerque los "
                      "primeros pernos al corte si pandea."),
        *_sizes("web_weld_", "plate_weld_"), *_layout("web_bolt_", "plate_bolt_"),
        ("web_weld_fit", "Los filetes del tramo no caben: alargue los bordes de la cartela o "
                         "acorte los filetes de los talones."),
        ("web_weld", "Aumente el filete del cordón a la cartela o alargue la cartela."),
        ("web_base_metal", "Alargue la cartela a los dos lados del corte o use un cordón o una "
                           "cartela más gruesos."),
        ("web_bolts", "Agregue pernos del cordón a la cartela o aumente su diámetro."),
        ("web_block_shear", "Agregue pernos por línea, aumente el paso o use ángulos más gruesos."),
        ("gusset_block_shear", "Agregue pernos por línea, aumente el paso o el espesor de la "
                               "cartela."),
        ("gusset_edge", "Alargue la cartela o aumente su espesor."),
        ("gusset_middle", "Aumente el espesor de la cartela."),
        ("gusset_free_edge", "Aumente el espesor de la cartela: su borde libre puede pandear."),
        ("stem_edge", "Alargue la cartela o use una T de alma más gruesa."),
        ("flange_yield", "Use un cordón de alas más gruesas o una placa de menos área: las alas "
                         "salientes no pueden darle toda su fuerza."),
        ("flange_block_shear", "Agregue pernos por línea en la placa de las alas, o aumente el "
                               "paso."),
        ("plate_weld_fit", "Deje un escalón de dos veces el filete entre la placa y las alas: "
                           "cambie el ancho de la placa."),
        ("plate_weld", "Alargue o aumente los filetes de la placa de las alas."),
        ("plate_base_metal", "Alargue los filetes de la placa de las alas o use partes más "
                             "gruesas."),
        ("plate_bolt_clearance", "Aumente la distancia del talón a los pernos de la placa: la "
                                 "tuerca toca el ala vertical o el alma."),
        ("plate_bolts", "Agregue pernos a la placa de las alas o aumente su diámetro."),
        ("plate_block_shear", "Agregue pernos por línea, aumente el paso o el espesor de la "
                              "placa."),
        ("plate_rupture", "Aumente el ancho o el espesor de la placa de las alas."),
        ("plate_bend", "Aumente el espesor de la placa de las alas o acerque los primeros pernos "
                       "al quiebre."),
        ("chord_shear", "Use un cordón de más altura o de alma más gruesa."),
        ("chord_", _CHORD),
        ("clearance", "Aumente la distancia del nudo a la punta de la barra."),
        ("gusset_recess", "La cartela sobresale de los talones y la placa no apoya: ponga la "
                          "cartela a ras o hundida."),
    ],
    "truss_seat": [
        ("fem_bolt", "Aumente el diámetro o la cantidad de pernos del asiento, o una placa más "
                     "gruesa si el levantamiento la dobla."),
        ("fem_anchor", "Aumente el diámetro, la profundidad o la distancia al borde de los "
                       "anclajes, o reduzca el levantamiento o la fuerza horizontal."),
        ("fem_concrete_bearing", "Alargue o ensanche el asiento, o use un concreto más "
                                 "resistente."),
        ("fem_plate_weld", "Aumente el filete de la placa de apoyo o alargue el asiento."),
        ("fem_stiffener_weld", "Alargue los rigidizadores o aumente su filete."),
        ("fem_column_weld", "Aumente el filete de la columna a su placa superior."),
        ("fem_plate_strain", "Aumente el espesor de la placa de apoyo."),
        ("fem_stiffener_strain", "Aumente el espesor o el ancho de los rigidizadores."),
        ("fem_cap_strain", "Aumente el espesor de la placa superior de la columna."),
        ("fem_support_strain", "Use una columna o una viga de alma más gruesa, o póngale "
                               "rigidizadores bajo el asiento."),
        ("web_buckling", "Alargue el asiento, use un tubo de pared más gruesa o ciérrelo con una "
                         "placa de tapa."),
        ("web_", "Alargue el asiento, agregue rigidizadores sobre él o use un cordón más grueso."),
        ("gusset_strip", "Aumente el espesor de la cartela, alargue el asiento o agregue "
                         "rigidizadores."),
        ("edge_near_seat", "Aumente la unión de la cartela al cordón en la zona del asiento, o "
                           "agregue rigidizadores."),
        ("chord_overhang", "Acerque el asiento a la cartela o use un cordón de más área."),
        *_sizes("stiffener_weld_", "plate_weld_"),
        *_layout("chord_bolt_", "support_bolt_"),
        ("stiffener_slenderness", "Aumente el espesor de los rigidizadores."),
        ("stiffener_clearance", "Mueva el asiento o acorte los rigidizadores: chocan con una "
                                "barra."),
        ("stiffener_weld", "Alargue los rigidizadores o aumente su filete."),
        ("stiffener_gusset_shear", "Alargue los rigidizadores o aumente el espesor de la "
                                   "cartela."),
        ("stiffener_", "Aumente el espesor o el ancho de los rigidizadores."),
        ("member_bending", "Asigne a la diagonal una parte menor del momento o use una barra más "
                           "resistente."),
        ("plate_weld_fit", "Ensanche la placa de apoyo para que quepan sus filetes."),
        ("plate_weld", "Aumente el filete de la placa de apoyo o alargue el asiento."),
        ("plate_bending", "Aumente el espesor de la placa de apoyo."),
        ("legs_bending", "Agregue una placa de apoyo o aumente su espesor."),
        ("concrete_bearing", "Alargue o ensanche el asiento, o use un concreto más resistente."),
        ("bolt_clearance", "Separe más los pernos del asiento: la tuerca toca el cordón o la "
                           "soldadura."),
        ("bolt_", "Aumente el diámetro o la cantidad de pernos del asiento."),
        ("uplift_bending", "Aumente el espesor de la placa de apoyo o acerque los pernos al "
                           "cordón: el levantamiento la dobla."),
        ("chord_bearing", _BOLTS), ("chord_tearout", _BOLTS),
        ("support_bearing", _BOLTS), ("support_tearout", _BOLTS),
        ("slide_friction", "La fuerza horizontal pasa de la fricción y el asiento se desliza: use "
                           "un asiento fijo o lleve esa fuerza por otro camino."),
        ("slot_length", "Alargue la ranura: la mitad que sobra del perno debe cubrir el "
                        "movimiento."),
        ("not_held", "Agregue pernos al asiento: nada toma el levantamiento o la fuerza "
                     "horizontal."),
        ("beam_flange_prying", "Acerque los pernos al alma de la viga o use un ala más gruesa."),
        ("beam_web_", "Alargue el asiento, use una viga de alma más gruesa o póngale "
                      "rigidizadores."),
        ("column_wall_", "Aumente el espesor de la placa superior o de la pared de la columna."),
        ("column_weld", "Aumente el filete de la columna a su placa superior."),
        ("cap_prying", "Aumente el espesor de la placa superior de la columna."),
        ("anchors_lrfd_only", "Use combinaciones LRFD: ACI 318-19 no tiene resistencias ASD."),
        ("anchor_spacing", "Separe más los anclajes (mínimo de ACI 318-19 Tabla 17.9.2)."),
        ("anchor_edge", "Aleje los anclajes del borde del concreto."),
        ("anchor_depth", "Reduzca la profundidad de los anclajes o aumente el espesor del "
                         "concreto."),
        ("anchor_steel", "Aumente el diámetro, el grado o la cantidad de anclajes."),
        ("anchor_", "Aumente la profundidad de los anclajes o su distancia al borde, o reduzca el "
                    "levantamiento o la fuerza horizontal."),
        ("support_bolt_clearance", "Corrija la separación de los pernos: la tuerca toca la "
                                   "columna o la viga de apoyo."),
        ("seat_on_support", "Agrande la placa superior de la columna o acorte el asiento."),
    ],
    "truss_column": [
        *_sizes("column_weld_"),
        *_layout("gusset_column_bolt_", "plate_bolt_", "column_bolt_"),
        ("fem_link_bolt", "Agregue filas de pernos o aumente su diámetro entre la cartela y la "
                          "placa o los ángulos."),
        ("fem_support_bolt", "Agregue filas de pernos a la columna o aumente su diámetro; si la "
                             "tracción viene del apalancamiento, use una placa, ángulos o un ala "
                             "más gruesos."),
        ("fem_column_weld", "Aumente el filete de la cartela o alargue su borde en la columna."),
        ("fem_plate_weld", "Aumente el filete de la cartela a la placa de extremo o alargue su "
                           "borde en la columna."),
        ("fem_link_weld", "Aumente el filete de la placa a la columna o alargue la placa."),
        ("fem_link_strain", "Aumente el espesor de la placa o de los ángulos que unen la cartela "
                            "a la columna."),
        ("fem_column_strain", "Alargue la unión o use una columna de ala o de alma más gruesa."),
        ("fem_gusset_strain", "Aumente el espesor de la cartela."),
        ("column_weld", "Aumente el filete de la cartela o alargue su borde en la columna."),
        ("gusset_column_edge", "Alargue el borde de la cartela en la columna o aumente su "
                               "espesor."),
        ("gusset_column_", "Agregue filas de pernos o aumente el espesor de la cartela."),
        ("column_web_yield_line", "Use una unión más alta o una columna de alma más gruesa: el "
                                  "alma se dobla con la fuerza normal."),
        ("column_web_", "Alargue la unión o use una columna de alma más gruesa."),
        ("column_flange_prying", "Acerque los pernos al alma de la columna o use una columna de "
                                 "ala más gruesa."),
        ("angles_without_prying", "Use ángulos más gruesos o acerque los pernos al talón."),
        ("plate_bolt_clearance", "Aumente el gramil: la tuerca toca la soldadura de la cartela."),
        ("column_bolt_clearance", "Aumente el gramil: la tuerca toca el alma de la columna."),
        ("plate_bolt_", "Agregue filas de pernos, aumente su diámetro o el espesor de la placa de "
                        "extremo."),
        ("column_bolt_", "Agregue filas de pernos o use una columna de ala más gruesa."),
        ("plate_covers_edge", "Alargue la placa de extremo hasta cubrir el borde de la cartela."),
        ("plate_prying", "Aumente el espesor de la placa de extremo o reduzca el gramil."),
        ("plate_", "Aumente el espesor o el largo de la placa de extremo."),
        ("connection_width", "La unión no cabe en la columna: reduzca su ancho o use una columna "
                             "más ancha."),
        ("connection_on_edge", "Alargue el borde de la cartela o quite filas de pernos."),
        ("clearance_connection", "Aumente la distancia del nudo a la punta de las barras."),
    ]}
_LINK = "Agregue filas de pernos o aumente el espesor de la placa o de los ángulos que unen la " \
        "cartela a la columna."
_LINK_KEYS = {
    "weld_size": "Aumente el filete de la placa a la columna: debe ser al menos 5/8 de su espesor.",
    "support_": "Use una columna de ala o de alma más gruesa, o alargue la unión."}


def advice_for(check_id: str) -> str:
    """Of a check of these joints; "" when the id is not theirs."""
    parts = check_id.split(".")
    if parts[:2] == ["truss_column", "connection"]:
        return next((t for k, t in _LINK_KEYS.items() if parts[-1].startswith(k)), _LINK)
    return next((text for part, text in ADVICE.get(parts[0], [])
                 if parts[-1].startswith(part)), "")
