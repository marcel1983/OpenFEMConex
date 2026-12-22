# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the braces at a beam-column
joint.

The recommendations say what to change for every check that does not pass; they are
qualitative, so solve again after each change. All texts are the program's own words, not
text of AISC.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from openconex.connections.bracing.brace import BraceKind
from openconex.connections.bracing.corner import BeamColumnBrace, GussetWeld
from openconex.connections.moment.fr_moment import MomentConnection
from openconex.core.checks import CheckResult

from openfemconex import shear_tab_advice, welded_moment_advice
from openfemconex.ar_mesh import has_fem

__all__ = ["ADVICE", "advice_for", "installation_notes", "limitations", "recommendations"]

FEM_SCOPE = (
    "Modelo CalculiX: tramos de la columna, de la viga y de los arriostres; pernos sin holgura en "
    "los agujeros y sin fricción; cartelas con una curvatura inicial fuera del plano de 1/200 de "
    "su longitud libre, al menos 2 mm; extremo del arriostre libre de moverse a un lado, pero no "
    "de girar fuera del plano. El cortante de la columna (Vc) solo entra en el cálculo analítico.")
"""What the CalculiX model assumes."""

# part of the check id after "bracing.<part>." -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    ("fem_brace_bolt", "Agregue pernos al arriostre, use un diámetro mayor o aumente el espesor "
                       "de la cartela."),
    ("fem_brace_weld", "Alargue los filetes del HSS sobre la ranura o aumente su tamaño."),
    ("fem_link_bolt", "Agregue filas de pernos en la placa o los ángulos, o use un diámetro o "
                      "grado mayor."),
    ("fem_link_weld", "Aumente el filete de la placa a la columna."),
    ("fem_support_bolt_tension", "Use ángulos más gruesos o un gramil menor, agregue filas o use "
                                 "pernos de mayor diámetro: el efecto palanca suma tracción."),
    ("fem_support_bolt", "Agregue filas de pernos o use un diámetro o grado mayor."),
    ("fem_beam_weld", "Aumente el filete de la cartela a la viga o alargue la cartela sobre la "
                      "viga."),
    ("fem_gusset_strain", "Aumente el espesor de la cartela o agrándela."),
    ("fem_link_strain", "Aumente el espesor de la placa o de los ángulos."),
    ("fem_brace_strain", "Use un arriostre de más espesor o alargue su unión a la cartela."),
    ("fem_beam_strain", "Alargue la cartela sobre la viga o use una viga de alma más gruesa."),
    ("fem_column_strain", "Use una columna de ala y alma más gruesas o agregue atiezadores."),
    ("fem_converged", "El modelo no llegó a toda la carga: revise la verificación del FEM con "
                      "mayor razón. Con el arriostre a compresión y un desplazamiento lateral "
                      "grande es el pandeo de la cartela: aumente su espesor o acerque la punta "
                      "del arriostre a la esquina."),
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
    ("bolt_max_", "Acerque los pernos del arriostre (§J3.5)."),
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
    ("clearance", "Aleje la punta del arriostre: queda demasiado cerca de la viga o de la "
                  "columna."),
    ("beam_weld_min_", "Aumente el filete de la cartela a la viga al mínimo de §J2.2b."),
    ("beam_weld", "Aumente el filete de la cartela a la viga o alargue la cartela sobre la "
                  "viga."),
    ("gusset_beam_edge", "Aumente el espesor de la cartela o alárguela sobre la viga."),
    ("beam_web_buckling", "Alargue las cartelas o agregue un atiezador en el alma de la viga "
                          "entre ellas."),
    ("beam_web_block_shear", "Agregue filas de pernos en la viga o aumente la distancia de los "
                             "pernos a su extremo."),
    ("beam_web_bolt_min_spacing", "Separe los pernos al menos 2⅔ d, mejor 3 d."),
    ("beam_web_bolt_min_edge", "Aumente la distancia a de los pernos a la columna o reduzca la "
                               "separación de la viga: el extremo del alma queda muy cerca de "
                               "los pernos."),
    ("beam_web_bolt_max_", "Acerque los pernos (§J3.5)."),
    ("beam_web_", "Alargue la cartela sobre la viga (reparte la fuerza en más largo de alma) o "
                  "agregue un atiezador."),
    ("column_weld_min_", "Aumente el filete de la cartela a la columna al mínimo de §J2.2b."),
    ("column_weld", "Aumente el filete de la cartela a la columna o la altura de la cartela."),
    ("gusset_column_bolt_min_spacing", "Separe los pernos al menos 2⅔ d, mejor 3 d."),
    ("gusset_column_bolt_min_edge", "Aumente la distancia a de los pernos a la columna, reduzca "
                                    "la separación de la cartela o aumente su altura."),
    ("gusset_column_bolt_max_", "Acerque los pernos (§J3.5)."),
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
                      "tracciona los pernos de la columna."),
    ("bolts", "Agregue filas de pernos o use un diámetro o grado mayor."),
    ("compression", "Aumente el espesor de los ángulos o acerque los pernos a la columna."),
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
        out.append((tr("{check} ({combo}, ratio {ratio})", check=check_title(r),
                       combo=tr(r.combo), ratio=f"{r.ratio:.2f}"), [advice_for(r.id)]))
    return out


def installation_notes(data: Mapping[str, Any], conn: BeamColumnBrace) -> list[str]:
    """What the construction must ensure for the analysis to be valid."""
    braces = [side.brace for _, side in conn.sides()]
    notes = ["Ejes de la viga, la columna y los arriostres en un mismo plano y cruzándose en el "
             "punto de trabajo de los datos: una excentricidad no prevista agrega momento a la "
             "cartela y a los miembros."]
    if any(b.section.kind is BraceKind.HSS for b in braces):
        notes.append("Ranura del HSS centrada, con la holgura de los datos y sin muescas en su "
                     "extremo; los cuatro filetes del largo completo, sin rodear el extremo de "
                     "la ranura.")
    if any(b.section.kind is not BraceKind.HSS for b in braces):
        notes.append("Pernos de los arriostres de ángulos al menos ajustados (snug-tight); "
                     "pretensados si la fuerza se invierte con frecuencia o hay sismo o fatiga.")
    notes.append("Filetes de las cartelas en las dos caras, del tamaño de los datos, desde el "
                 "recorte de la esquina, con inspección visual según AWS D1.1.")
    if any(isinstance(side.column, GussetWeld) for _, side in conn.sides()):
        notes.append("Cartela ajustada a la viga y a la columna antes de soldar; una abertura "
                     "mayor que 1/16 in se suma al tamaño del filete (AWS D1.1).")
    else:
        notes.append("Superficies de las placas o ángulos en contacto con la cartela, la viga y "
                     "la columna, con pernos al menos ajustados; pretensados donde trabajan a "
                     "tracción con la fuerza que se invierte.")
    if isinstance(conn.beam_column, MomentConnection):
        notes.append("Soldaduras de penetración completa de las alas de la viga con inspección "
                     "por ultrasonido.")
    if conn.web_backed:
        notes.append("La unión igual del otro lado del alma de la columna debe estar armada "
                     "antes de cargar los arriostres.")
    return notes


def limitations(data: Mapping[str, Any], conn: BeamColumnBrace) -> list[str]:
    """Scope of the calculation."""
    out = [
        "Uno o dos arriostres (HSS o PIPE ranurado y soldado, ángulo sencillo o doble "
        "empernado) en un lado de la columna, en el plano de la viga y la columna. La "
        "resistencia de los arriostres a compresión, y la de la viga y la columna como "
        "miembros, van en el análisis global.",
        "Fuerzas en los bordes de las cartelas por el método de fuerzas uniformes (Manual "
        "Parte 13) con los centroides reales: la excentricidad que queda da un momento en la "
        "soldadura a la viga (o en la columna si está soldada).",
        "Las fuerzas normales de las cartelas a la columna no se reducen por la deformación del "
        "pórtico, que abre y cierra el ángulo entre la viga y la columna: no se verifica ese "
        "efecto.",
        FEM_SCOPE if has_fem(conn) else
        "Cálculo analítico: el modelo CalculiX cubre por ahora las uniones empernadas al ala de "
        "la columna; las cartelas soldadas, las vigas con alas CJP y el alma de la columna "
        "todavía no.",
        "Sin requisitos sísmicos (AISC 341): no use este cálculo para pórticos arriostrados "
        "concéntricamente ordinarios o especiales (OCBF, SCBF) sin verificar sus reglas "
        "(capacidad del arriostre, holgura de la cartela para la rótula y giro de la unión).",
    ]
    if conn.on_web:
        out.insert(3, "En el alma de la columna, la flexión del alma por la fuerza normal de "
                      "cada unión se verifica con líneas de fluencia, una unión a la vez, salvo "
                      "que otra igual del otro lado la equilibre.")
    if any(side.brace.section.kind is BraceKind.ANGLE for _, side in conn.sides()):
        out.append(
            "Ángulo sencillo: la excentricidad fuera del plano de la cartela solo entra en el "
            "modelo CalculiX, no en las verificaciones analíticas." if has_fem(conn) else
            "Ángulo sencillo: la excentricidad fuera del plano de la cartela no se verifica en la "
            "cartela.")
    return out
