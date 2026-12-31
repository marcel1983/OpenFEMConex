# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the braces at a beam-column
joint.

The recommendations say what to change for every check that does not pass; they are
qualitative, so solve again after each change. All texts are the program's own words, not
text of AISC.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from openconex.connections.bracing.brace import Brace, BraceKind
from openconex.connections.bracing.corner import BeamColumnBrace, GussetWeld
from openconex.connections.bracing.wbrace import PartWeld
from openconex.connections.moment.fr_moment import MomentConnection
from openconex.core.checks import CheckResult

from openfemconex import bracing_hss, shear_tab_advice, welded_moment_advice

__all__ = ["ADVICE", "advice_for", "installation_notes", "limitations", "recommendations"]

FEM_SCOPE = (
    "Modelo CalculiX: tramos de la columna, de la viga y de los arriostres; pernos sin holgura en "
    "los agujeros y sin fricción; soldaduras CJP tan resistentes como el ala de la viga; "
    "cartelas con una curvatura inicial fuera del plano de 1/200 de "
    "su longitud libre, al menos 2 mm; extremo del arriostre libre de moverse a un lado, pero no "
    "de girar fuera del plano. El cortante de la columna (Vc) solo entra en el cálculo analítico.")
"""What the CalculiX model assumes."""

# part of the check id after "bracing.<part>." -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    ("fem_rotation", "La unión se rompe antes de girar lo que pide AISC 341: aleje los pernos "
                     "del borde de la viga y de la cartela, use placas o ángulos más delgados y "
                     "largos hasta el primer perno, o filetes más grandes; la otra opción es la "
                     "viga con alas CJP."),
    ("reinforcement_grade", "Use placas de refuerzo de un acero con F_y igual o mayor que el del "
                            "arriostre."),
    ("reinforcement_fit", "Use placas de refuerzo más angostas: deben caber con sus filetes en "
                          "la parte plana de la cara del arriostre. En un HSS redondo, use "
                          "barras más angostas y gruesas."),
    ("reinforcement_", "Alargue las placas de refuerzo a los dos lados de la sección reducida o "
                       "aumente su filete."),
    ("net_area", "Agregue placas de refuerzo en la sección reducida del arriostre, o aumente su "
                 "espesor o su ancho. En un perfil W, una las alas y el alma con piezas soldadas "
                 "que lleven también el filete transversal, o con piezas empernadas y placas de "
                 "refuerzo en las alas."),
    ("web_ductility", "Use un arriostre W de alma más gruesa (menor relación altura a espesor)."),
    ("ductility", "Use un perfil de arriostre de paredes más gruesas (menor relación ancho a "
                  "espesor)."),
    ("slenderness", "Use un arriostre de mayor radio de giro o más corto."),
    ("hinge_clearance", "Agrande la cartela, aleje la punta del arriostre de la esquina o use la "
                        "zona libre elíptica: la cartela debe poder doblarse fuera del plano sin "
                        "que la viga, la columna o las placas la sujeten."),
    ("weld_ductility", "Aumente el filete de la cartela para que sea más resistente que la "
                       "cartela, o use una cartela más delgada."),
    ("rotation_gap", "Aleje la viga y la cartela de la columna (separación) o acorte el alto de "
                     "la unión: al girar 0.025 rad no deben tocarse."),
    ("seismic_web_plate_weld", "Aumente el filete de la placa del alma a la columna."),
    ("seismic_web_plate", "Aumente el espesor o el alto de la placa del alma: debe tomar el "
                          "cortante de las rótulas de la viga junto con la fuerza horizontal."),
    ("seismic_web_", "Agregue filas de pernos o use un diámetro o grado mayor en la placa del "
                     "alma."),
    ("fem_web_part_gusset_bolt", "Agregue filas de pernos de las piezas del alma a la cartela, o "
                                 "use un diámetro o grado mayor."),
    ("fem_web_part_brace_bolt", "Agregue filas de pernos de las piezas al alma del arriostre, o "
                                "use un diámetro mayor: el alma es delgada."),
    ("fem_claw_gusset_bolt", "Agregue filas de pernos de los ángulos a la cartela, o use un "
                             "diámetro o grado mayor."),
    ("fem_claw_brace_bolt", "Agregue filas de pernos de los ángulos a las alas del arriostre, o "
                            "use un diámetro o grado mayor."),
    ("fem_web_part_weld", "Alargue los filetes de las piezas al alma del arriostre."),
    ("fem_claw_weld", "Alargue los filetes de los ángulos a las alas o aumente su tamaño."),
    ("fem_web_part_strain", "Use piezas del alma de más espesor o acerque el arriostre a la "
                            "cartela."),
    ("fem_claw_strain", "Use ángulos de más espesor en las alas o acerque el arriostre a la "
                        "cartela."),
    ("fem_brace_bolt", "Agregue pernos al arriostre, use un diámetro mayor o aumente el espesor "
                       "de la cartela."),
    ("fem_brace_weld", "Alargue los filetes del HSS sobre la ranura o aumente su tamaño."),
    ("fem_link_bolt", "Agregue filas de pernos en la placa o los ángulos, o use un diámetro o "
                      "grado mayor."),
    ("fem_link_weld", "Aumente el filete de la placa a la columna."),
    ("fem_support_bolt_tension", "Use ángulos más gruesos o un gramil menor, agregue filas o use "
                                 "pernos de mayor diámetro: el efecto palanca suma tracción."),
    ("fem_support_bolt", "Agregue filas de pernos o use un diámetro o grado mayor."),
    ("fem_column_weld", "Aumente el filete de la cartela a la columna o el alto de la cartela."),
    ("fem_plate_weld", "Aumente el filete de las placas de conexión a las alas de la columna."),
    ("fem_beam_weld", "Aumente el filete de la cartela a la viga o alargue la cartela sobre la "
                      "viga."),
    ("fem_gusset_strain", "Aumente el espesor de la cartela o agrándela."),
    ("fem_link_strain", "Aumente el espesor de la placa o de los ángulos."),
    ("fem_brace_strain", "Use un arriostre de más espesor o alargue su unión a la cartela."),
    ("fem_beam_link_bolt", "Agregue pernos entre la cartela y los ángulos de la viga, o use un "
                           "diámetro o grado mayor."),
    ("fem_beam_support_bolt_tension", "Use ángulos más gruesos o un gramil menor en el ala de la "
                                      "viga, o agregue pernos: el efecto palanca suma tracción."),
    ("fem_beam_support_bolt", "Agregue pernos entre los ángulos y el ala de la viga, o use un "
                              "diámetro o grado mayor."),
    ("fem_lap_strain", "Aumente el espesor o el ancho de la placa del HSS: la excentricidad la "
                       "dobla."),
    ("lap_eccentric", "Aumente el espesor o el ancho de la placa del HSS, o acerque el último "
                      "perno al tubo: la excentricidad con la cartela la dobla."),
    ("gusset_eccentric", "Aumente el espesor de la cartela o acerque la punta del arriostre a la "
                         "esquina: la fuerza del HSS empernado a un lado también la dobla."),
    ("lap_width", "Aumente el ancho de la placa del HSS: sus filetes deben caber a los dos lados "
                  "del tubo."),
    ("lap_block_shear", "Aumente el espesor de la placa del HSS o la separación y las distancias "
                        "al borde de sus pernos."),
    ("lap_", "Aumente el espesor o el ancho de la placa del HSS."),
    ("bolts_lap", "Agregue pernos al arriostre, use un diámetro mayor o aumente el espesor de la "
                  "placa del HSS."),
    ("bolt_gage_max_", "Acerque los pernos del arriostre (§J3.6)."),
    ("bolt_gage_min_", "Separe las líneas de pernos del arriostre al menos 2⅔ d, mejor 3 d."),
    ("tube_clearance", "Aleje el tubo de la cartela: aumente la distancia del último perno al "
                       "tubo o reduzca lo que la cartela sobresale de los pernos."),
    ("fem_beam_strain", "Alargue la cartela sobre la viga o use una viga de alma más gruesa."),
    ("fem_column_strain", "Use una columna de ala y alma más gruesas o agregue atiezadores."),
    ("fem_converged", "El modelo no llegó a toda la carga: revise la verificación del FEM con "
                      "mayor razón. Con el arriostre a compresión y un desplazamiento lateral "
                      "grande es el pandeo de la cartela: aumente su espesor o acerque la punta "
                      "del arriostre a la esquina."),
    ("bolts_brace_web", "Agregue pernos entre las piezas y el alma del arriostre, aumente su "
                        "paso o use un arriostre de alma más gruesa."),
    ("bolts_web_part", "Agregue pernos a las piezas del alma, use un diámetro mayor o piezas más "
                       "gruesas."),
    ("web_block_shear", "Aumente el paso o la cantidad de los pernos en el alma del arriostre, o "
                        "use un perfil de alma más gruesa."),
    ("web_part_fit", "Use piezas del alma más angostas: deben caber entre los filetes de "
                     "laminación del arriostre."),
    ("web_part_compression", "Use una T o ángulos más rígidos en el alma, o acerque el arriostre "
                             "a la cartela."),
    ("web_part_weld_max", "Reduzca el filete de las piezas o úselas más gruesas (§J2.2b)."),
    ("claw_weld_max", "Reduzca el filete de los ángulos o úselos más gruesos (§J2.2b)."),
    ("web_part_weld", "Alargue o aumente el filete de las piezas del alma; la diferencia de "
                      "espesor entre la cartela y el alma se descuenta del filete."),
    ("web_part_base_metal", "Alargue los filetes de las piezas del alma: rige el alma del "
                            "arriostre o la pieza."),
    ("web_part_block_shear", "Agregue pernos por línea en las piezas del alma, o úselas más "
                             "gruesas o más anchas."),
    ("web_part_", "Use piezas del alma de mayor área o agregue pernos por línea, que mejoran el "
                  "factor U."),
    ("bolts_gusset_claw", "Agregue pernos por línea en los ángulos de las alas, use un diámetro "
                          "mayor o aumente el espesor de la cartela."),
    ("gusset_claw_strip", "Aumente el espesor de la cartela o agregue pernos por línea en los "
                          "ángulos de las alas."),
    ("gusset_claw_", "Aumente el espesor de la cartela, agregue pernos por línea en los ángulos "
                     "de las alas o agrande la cartela a los lados."),
    ("bolts_brace_flange", "Agregue pernos entre los ángulos y las alas del arriostre o use un "
                           "diámetro mayor."),
    ("bolts_claw", "Agregue pernos por línea en los ángulos de las alas o úselos más gruesos."),
    ("flange_block_shear", "Agregue pernos por línea en las alas del arriostre o aumente su "
                           "distancia al extremo."),
    ("claw_eccentricity", "Aleje entre sí los pernos de los ángulos en la cartela y en el ala, "
                          "con más pernos por línea o más tramo libre, o reduzca el gramil: así "
                          "la excentricidad de los ángulos no cuenta."),
    ("claw_fit", "Use ángulos de ala más corta sobre el arriostre: no caben en su ala con la "
                 "soldadura."),
    ("claw_weld", "Alargue o aumente el filete de los ángulos a las alas del arriostre."),
    ("claw_base_metal", "Alargue los filetes de los ángulos a las alas del arriostre."),
    ("claw_block_shear", "Agregue pernos por línea en los ángulos de las alas o úselos más "
                         "gruesos."),
    ("claw_", "Use ángulos de mayor área en las alas del arriostre."),
    ("brace_flange_gage", "Aumente el gramil de los ángulos en el ala del arriostre: la tuerca no "
                          "cabe junto al alma."),
    ("brace_gap", "Aleje el arriostre de la cartela: aumente la distancia de los pernos de la "
                  "cartela al arriostre o reduzca lo que la cartela sobresale de ellos."),
    ("member_yield", "Use un perfil de arriostre de mayor área."),
    ("member_rupture", "Use un perfil de mayor área o alargue la unión (filetes más largos o "
                       "más pernos por línea) para mejorar el factor U."),
    ("brace_weld", "Alargue los filetes del HSS sobre la ranura o aumente su tamaño."),
    ("hss_wall_shear", "Alargue los filetes del HSS sobre la ranura."),
    ("gusset_shear_", "Alargue los filetes del HSS o aumente el espesor de la cartela."),
    ("weld_min_length", "Alargue los filetes del HSS sobre la ranura."),
    ("weld_min_size", "Aumente el filete del arriostre al mínimo de la Tabla J2.4."),
    ("bolts_angle", "Agregue pernos al arriostre o use un diámetro o grado mayor."),
    ("bolts_gusset", "Agregue pernos al arriostre, use un diámetro mayor o aumente el espesor "
                     "de la cartela."),
    ("angle_block_shear", "Agregue pernos por línea o aumente la distancia al extremo del "
                          "ángulo."),
    ("bolt_min_spacing", "Separe los pernos del arriostre al menos 2⅔ d, mejor 3 d."),
    ("bolt_min_edge", "Aumente la distancia de los pernos al extremo del ángulo hasta el "
                      "mínimo de la Tabla J3.4."),
    ("bolt_max_", "Acerque los pernos del arriostre (§J3.6)."),
    ("gusset_bolt_min_edge", "Aumente lo que la cartela sobresale de los pernos del arriostre "
                             "(borde y lados)."),
    ("whitmore_buckling", "Aumente el espesor de la cartela o acerque la punta del arriostre a "
                          "la esquina para acortar las longitudes de Thornton."),
    ("whitmore_", "Aumente el espesor de la cartela o alargue la unión del arriostre (ensancha "
                  "la sección de Whitmore)."),
    ("gusset_block_shear", "Aumente el espesor de la cartela o alargue la unión del arriostre."),
    ("joint_inside", "Agrande la cartela o acerque el arriostre: parte de su unión queda fuera "
                     "de la cartela."),
    ("clearance_connection", "El arriostre choca con la placa o los ángulos de la cartela: "
                             "aleje su punta, baje las filas de pernos o cambie el ángulo."),
    ("clearance_beam_connection", "El arriostre choca con los ángulos de la viga: aleje su punta, "
                                  "acerque los ángulos a la columna o cambie el ángulo."),
    ("clearance_angles", "Los ángulos de la viga chocan con la placa o los ángulos de la columna: "
                         "empiece los ángulos de la viga más lejos de la columna o suba los de la "
                         "columna."),
    ("clearance", "Aleje la punta del arriostre: queda demasiado cerca de la viga o de la "
                  "columna."),
    ("beam_weld_min_", "Aumente el filete de la cartela a la viga al mínimo de §J2.2b."),
    ("beam_weld", "Aumente el filete de la cartela a la viga o alargue la cartela sobre la "
                  "viga."),
    ("gusset_beam_edge", "Aumente el espesor de la cartela o alárguela sobre la viga."),
    ("gusset_beam_bolt_min_spacing", "Separe los pernos al menos 2⅔ d, mejor 3 d."),
    ("gusset_beam_bolt_min_edge", "Aumente la distancia a de los pernos al ala de la viga, reduzca "
                                  "la holgura bajo la cartela o alargue la cartela."),
    ("gusset_beam_bolt_max_", "Acerque los pernos (§J3.6)."),
    ("gusset_beam_", "Aumente el espesor o el largo de la cartela, o agregue pernos a los ángulos "
                     "de la viga."),
    ("beam_flange_prying", "El ala de la viga es delgada para la tracción de los pernos: reduzca "
                           "el gramil, agregue pernos o use una viga de ala más gruesa."),
    ("beam_flange_bolt_min_spacing", "Separe los pernos al menos 2⅔ d, mejor 3 d."),
    ("beam_flange_bolt_min_edge", "Reduzca el gramil de los ángulos de la viga, use un ala mayor "
                                  "en los ángulos o una viga de ala más ancha."),
    ("beam_flange_bolt_max_", "Acerque los pernos (§J3.6)."),
    ("beam_flange_gage", "Aumente el gramil de los ángulos de la viga: sus pernos no caben junto "
                         "al alma de la viga."),
    ("beam_bolts_inside", "Alargue la cartela sobre la viga o acerque los ángulos a la "
                          "columna."),
    ("beam_web_buckling", "Alargue las cartelas o agregue un atiezador en el alma de la viga "
                          "entre ellas."),
    ("beam_web_block_shear", "Agregue filas de pernos en la viga o aumente la distancia de los "
                             "pernos a su extremo."),
    ("beam_web_bolt_min_spacing", "Separe los pernos al menos 2⅔ d, mejor 3 d."),
    ("beam_web_bolt_min_edge", "Aumente la distancia a de los pernos a la columna o reduzca la "
                               "separación de la viga: el extremo del alma queda muy cerca de "
                               "los pernos."),
    ("beam_web_bolt_max_", "Acerque los pernos (§J3.6)."),
    ("beam_web_", "Alargue la cartela sobre la viga (reparte la fuerza en más largo de alma) o "
                  "agregue un atiezador."),
    ("column_weld_min_", "Aumente el filete de la cartela a la columna al mínimo de §J2.2b."),
    ("column_weld", "Aumente el filete de la cartela a la columna o la altura de la cartela."),
    ("gusset_column_bolt_min_spacing", "Separe los pernos al menos 2⅔ d, mejor 3 d."),
    ("gusset_column_bolt_min_edge", "Aumente la distancia a de los pernos a la columna, reduzca "
                                    "la separación de la cartela o aumente su altura."),
    ("gusset_column_bolt_max_", "Acerque los pernos (§J3.6)."),
    ("gusset_column_", "Aumente el espesor o la altura de la cartela, o agregue filas de "
                       "pernos."),
    ("column_bolts_inside", "Aumente la altura de la cartela en la columna o acerque la placa o "
                            "los ángulos a la viga."),
    ("column_web_yield_line", "El alma de la columna se dobla con la fuerza normal de la "
                              "unión: use una columna de alma más gruesa, refuércela, o ponga "
                              "una unión igual del otro lado."),
    ("column_web_shear", "Use una columna de alma más gruesa, agregue una placa doble en el "
                         "alma o alargue la cartela en la columna."),
    ("column_web_", "Alargue la unión en la columna o agregue atiezadores en la columna."),
    ("column_flange_prying", "El ala de la columna es delgada para la tracción de los pernos: "
                             "reduzca el gramil, agregue filas o use una columna de ala más "
                             "gruesa."),
    ("angles_without_prying", "Use ángulos más gruesos o un gramil menor: el alma flexible de "
                              "la columna no toma el efecto palanca."),
    ("fits_beam_web", "Reduzca las filas de pernos de la viga: la placa o los ángulos no caben "
                      "en la parte recta del alma."),
    ("beam_fits_column", "La viga no cabe entre las alas de la columna: aléjela (placa "
                         "extendida) o use una viga más angosta."),
]

ANGLE_ADVICE: list[tuple[str, str]] = [
    ("bolts_tension", "Agregue filas de pernos o use un diámetro mayor: la fuerza normal "
                      "tracciona los pernos del ala o del alma donde se apoyan los ángulos."),
    ("bolts", "Agregue filas de pernos o use un diámetro o grado mayor."),
    ("compression", "Aumente el espesor de los ángulos o acerque los pernos a su apoyo."),
    ("beam_", "La viga o la cartela no resiste junto a los ángulos: use un alma más gruesa o "
              "agregue filas de pernos."),
    ("", "Aumente el espesor o el largo de los ángulos (más filas de pernos)."),
]


def advice_for(check_id: str) -> str:
    """What to change when the check ``check_id`` does not pass."""
    if ".double_angle." in check_id:
        key = check_id.split(".double_angle.", 1)[1]
        return next(text for prefix, text in ANGLE_ADVICE if key.startswith(prefix))
    if "_plate." in check_id or ".shear_connection." in check_id:
        found = next((a for prefix, a in shear_tab_advice.ADVICE if prefix in check_id), "")
        if found:
            return found
    if ".moment." in check_id:
        key = "moment." + check_id.split(".moment.", 1)[1]
        table = [*welded_moment_advice.ADVICE,
                 ("moment.web_weld", "Aumente el filete de la placa del alma de la viga."),
                 ("moment.column_flange", "Agregue placas de continuidad en la columna o use una "
                                          "columna de ala más gruesa."),
                 ("moment.column_web", "Agregue placas de continuidad en la columna o use una "
                                       "columna de alma más gruesa.")]
        found = next((a for prefix, a in table if key.startswith(prefix)), "")
        if found:
            return found
    key = check_id.rsplit(".", 1)[-1]
    return next((text for prefix, text in ADVICE if key.startswith(prefix)),
                "Revise los datos que intervienen en esta verificación.")


def hss_advice_for(check_id: str) -> str:
    """As :func:`advice_for`, at an HSS column."""
    key = check_id.rsplit(".", 1)[-1]
    return next((text for prefix, text in bracing_hss.ADVICE if key.startswith(prefix)),
                "") or advice_for(check_id)


def recommendations(checks: list[CheckResult],
                    advice: Callable[[str], str] = advice_for) -> list[tuple[str, list[str]]]:
    """(failing check, [what to change]) for every applicable check that does not pass,
    the worst first, once per check. ``advice``: what to change, by check id."""
    from openfemconex.i18n import tr
    from openfemconex.report import check_title

    out: list[tuple[str, list[str]]] = []
    seen: set[str] = set()
    failing = [r for r in checks if r.applicable and r.status.value == "ng"]
    for r in sorted(failing, key=lambda r: r.ratio / (r.ratio_limit or 1.0), reverse=True):
        if r.id in seen:
            continue
        seen.add(r.id)
        out.append((tr("{check} ({combo}, ratio {ratio})", check=check_title(r),
                       combo=tr(r.combo), ratio=f"{r.ratio:.2f}"), [advice(r.id)]))
    return out


def brace_notes(braces: Sequence[Brace]) -> list[str]:
    """Installation notes of the joints of the braces to their gussets."""
    notes: list[str] = []
    if any(b.section.kind is BraceKind.HSS and b.lap is None for b in braces):
        notes.append("Ranura del HSS centrada, con la holgura de los datos y sin muescas en su "
                     "extremo; los cuatro filetes del largo completo, sin rodear el extremo de "
                     "la ranura.")
    if any(b.lap is not None for b in braces):
        notes.append("Placa del HSS centrada en su ranura y soldada en taller con cuatro "
                     "filetes del largo completo; en obra va empernada al lado de la cartela que "
                     "indica el modelo, con los pernos al menos ajustados y las caras en contacto.")
    if any(b.section.kind is BraceKind.W for b in braces):
        notes.append("Arriostre W con el alma en el plano de la cartela; rellenos del espesor "
                     "exacto entre las piezas y el alma o la cartela, y pernos al menos ajustados "
                     "(pretensados si la fuerza se invierte con frecuencia).")
        if any(b.w_end is not None and isinstance(p.brace, PartWeld) for b in braces
               for p in (b.w_end.web, b.w_end.flanges) if b.w_end is not None and p is not None):
            notes.append("Piezas soldadas al arriostre en taller; en obra solo se emperna a la "
                         "cartela.")
    if any(b.section.kind in (BraceKind.ANGLE, BraceKind.DOUBLE_ANGLE) for b in braces):
        notes.append("Pernos de los arriostres de ángulos al menos ajustados (snug-tight); "
                     "pretensados si la fuerza se invierte con frecuencia o hay sismo o fatiga.")
    return notes


def reinforcement_notes(braces: Sequence[Brace]) -> list[str]:
    """Installation notes of the plates on the net section of the braces."""
    notes: list[str] = []
    reinforced = [b for b in braces if b.reinforcement is not None]
    if any(b.section.round for b in reinforced):
        notes.append("Barras de refuerzo de los HSS redondos soldadas con filete en sus dos bordes "
                     "largos, a 90° de la ranura, antes del montaje. Donde la separación entre el "
                     "borde de la barra y el tubo pase de 1/16 in, el filete ya descuenta esa "
                     "separación en el cálculo.")
    if any(b.section.kind is BraceKind.W for b in reinforced):
        notes.append("Placas de refuerzo del arriostre W en la cara exterior de sus alas, "
                     "perforadas junto con ellas y soldadas en taller con filete en sus dos bordes "
                     "largos; los ángulos van empernados encima.")
    if any(not b.section.round and b.section.kind is not BraceKind.W for b in reinforced):
        notes.append("Placas de refuerzo del arriostre soldadas con filete en sus dos bordes "
                     "largos, centradas en la sección reducida, antes del montaje.")
    return notes


W_SEISMIC_BOLTS = (
    "Pernos de los arriostres W pretensados, en agujeros estándar o de ranura "
    "corta perpendicular a la fuerza, con superficies de contacto Clase A o "
    "mejor (AISC 341-22 §D2.2).")
W_SCOPE = (
    "Arriostre de perfil W: las fórmulas reparten la fuerza entre las alas y el alma "
    "según sus áreas, solo por las que tienen piezas; el modelo CalculiX, según la "
    "rigidez de las piezas. El modelo no tiene los agujeros ni el filete transversal: la "
    "sección neta y el bloque de corte se verifican solo con las fórmulas.")
"""Notes also used by the chevron braces."""


def installation_notes(data: Mapping[str, Any], conn: BeamColumnBrace) -> list[str]:
    """What the construction must ensure for the analysis to be valid."""
    braces = [side.brace for _, side in conn.sides()]
    notes = ["Ejes de la viga, la columna y los arriostres en un mismo plano y cruzándose en el "
             "punto de trabajo de los datos: una excentricidad no prevista agrega momento a la "
             "cartela y a los miembros."]
    notes += brace_notes(braces)
    angles = [side.beam_angles is not None for _, side in conn.sides()]
    if any(angles):
        notes.append("Ángulos de la viga apretados primero contra el ala de la viga y luego contra "
                     "la cartela; la holgura bajo la cartela queda libre, sin soldadura. Pernos "
                     "del ala pretensados si la fuerza se invierte.")
    if not all(angles):
        notes.append("Filetes de las cartelas en las dos caras, del tamaño de los datos, desde el "
                     "recorte de la esquina, con inspección visual según AWS D1.1.")
    if any(isinstance(side.column, GussetWeld) for _, side in conn.sides()):
        notes.append("Cartela ajustada a la viga y a la columna antes de soldar; una abertura "
                     "mayor que 1/16 in se suma al tamaño del filete (AWS D1.1).")
    else:
        notes.append("Superficies de las placas o ángulos en contacto con la cartela, la viga y "
                     "la columna, con pernos al menos ajustados; pretensados donde trabajan a "
                     "tracción con la fuerza que se invierte.")
    if conn.on_hss:
        notes += bracing_hss.installation_notes(conn)
    if isinstance(conn.beam_column, MomentConnection):
        notes.append("Soldaduras de penetración completa de las alas de la viga con inspección "
                     "por ultrasonido.")
    system = data.get("seismic", {}).get("system")
    if system:
        notes.append("Soldaduras del sistema sísmico con metal de aporte de tenacidad garantizada "
                     "(AISC 341-22 §A3.4a, AWS D1.8).")
        if any(b.section.kind is BraceKind.W for b in braces):
            notes.append(W_SEISMIC_BOLTS)
    if system == "SCBF":
        if isinstance(conn.beam_column, MomentConnection):
            notes.append("Soldaduras de penetración completa de las alas de la viga: de demanda "
                         "crítica (AISC 341-22 §F2.6a).")
        notes.append("Zonas protegidas sin soldaduras, taladros ni fijaciones ajenas (AISC 341-22 "
                     "§F2.5c): el cuarto central del arriostre, un tramo junto a cada unión igual "
                     "a su dimensión en el plano de pandeo, y las cartelas y sus uniones.")
        notes.append("Losa y protección contra el fuego separadas de la zona libre de la cartela, "
                     "para que pueda doblarse fuera del plano.")
    notes += reinforcement_notes(braces)
    if conn.web_backed:
        notes.append("La unión igual del otro lado del alma de la columna debe estar armada "
                     "antes de cargar los arriostres.")
    return notes


def limitations(data: Mapping[str, Any], conn: BeamColumnBrace) -> list[str]:
    """Scope of the calculation."""
    out = [
        "Uno o dos arriostres (HSS o PIPE ranurado y soldado, o empernado con una placa; "
        "ángulo sencillo o doble empernado; perfil W con el alma en el plano de la cartela) en un "
        "lado de la columna, en el plano de la viga y "
        "la columna. La resistencia de los arriostres a compresión, y la de la viga y la columna "
        "como miembros, van en el análisis global.",
        "Fuerzas en los bordes de las cartelas por el método de fuerzas uniformes (Manual "
        "Parte 13) con los centroides reales: la excentricidad que queda da un momento en la "
        "soldadura a la viga (o en la columna si está soldada).",
        "Las fuerzas normales de las cartelas a la columna no se reducen por la deformación del "
        "pórtico, que abre y cierra el ángulo entre la viga y la columna: no se verifica ese "
        "efecto.",
        FEM_SCOPE, *(bracing_hss.limitations(data, conn) if conn.on_hss else []),
    ]
    if any(side.brace.section.kind is BraceKind.W for _, side in conn.sides()):
        out.append(W_SCOPE)
    system = data.get("seismic", {}).get("system")
    if system:
        out.append(
            "Requisitos sísmicos de AISC 341-22 para la unión. Fuera del alcance: las fuerzas de "
            "capacidad en el análisis de la viga y la columna, la esbeltez de esos miembros, la "
            "relación ancho a espesor de sus perfiles, el empalme de la columna y el "
            "arriostramiento lateral de la viga.")
        if isinstance(conn.beam_column, MomentConnection) and system == "SCBF":
            out.append(
                "Con la viga de alas CJP, el momento que sus rótulas o el pórtico llevan a la "
                "columna se verifica solo con las fórmulas, no en el modelo CalculiX.")
    else:
        out.append(
            "Sin requisitos sísmicos (AISC 341): para un pórtico arriostrado concéntrico "
            "ordinario o especial (OCBF, SCBF) elija el sistema en la página Sismo.")
    if conn.on_web:
        out.insert(3, "En el alma de la columna, la flexión del alma por la fuerza normal de "
                      "cada unión se verifica con líneas de fluencia, una unión a la vez, salvo "
                      "que otra igual del otro lado la equilibre: entonces el modelo CalculiX "
                      "tampoco deja que el alma se doble.")
    if any(side.brace.lap is not None for _, side in conn.sides()):
        out.append(
            "HSS empernado a un lado de la cartela: la excentricidad entre la placa y la cartela "
            "se reparte entre las dos según su rigidez y dobla a ambas a compresión; a tracción "
            "esa flexión solo entra en el modelo CalculiX. Para arriostres que deben "
            "pandear en un sismo (SCBF) prefiera el HSS soldado a la cartela, sin "
            "excentricidad.")
    if any(side.beam_angles is not None for _, side in conn.sides()):
        out.append(
            "Cartela empernada a la viga: los agujeros del ala reducen la resistencia a flexión de "
            "la viga (§F13.1), que debe revisarse en su diseño.")
    if any(side.brace.section.kind is BraceKind.ANGLE for _, side in conn.sides()):
        out.append(
            "Ángulo sencillo: la excentricidad fuera del plano de la cartela solo entra en el "
            "modelo CalculiX, no en las verificaciones analíticas.")
    return out
