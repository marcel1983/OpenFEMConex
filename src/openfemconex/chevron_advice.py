# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the chevron braces.

The checks shared with the braces at a beam-column joint keep their advice
(:mod:`openfemconex.bracing_advice`), except where it speaks of the column. All texts are
the program's own words, not text of AISC.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from openconex.connections.bracing.brace import BraceKind
from openconex.connections.bracing.chevron import ChevronJoint
from openconex.core.checks import CheckResult

from openfemconex import bracing_advice

__all__ = ["ADVICE", "advice_for", "installation_notes", "limitations", "recommendations"]

# last part of the check id -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    ("fem_converged", "El modelo no llegó a toda la carga: revise la verificación del FEM con "
                      "mayor razón. Si es la viga, alargue la cartela o use un alma más gruesa; "
                      "con un desplazamiento lateral grande es el pandeo de la cartela: aumente "
                      "su espesor o acerque la punta de los arriostres a la viga."),
    ("fem_beam_strain", "Alargue la cartela sobre la viga o use una viga de alma más gruesa: el "
                        "alma fluye con el cortante del efecto chevrón o bajo los extremos de la "
                        "cartela."),
    ("beam_shear", "Alargue la cartela sobre la viga: el cortante del efecto chevrón baja en "
                   "proporción a su largo. También sirve el método de esfuerzo concentrado, que "
                   "acerca las fuerzas a los extremos de la cartela, o una viga de alma más "
                   "gruesa."),
    ("beam_flexure", "Use una viga de mayor módulo plástico, reduzca la longitud sin arriostrar "
                     "L_b o equilibre las fuerzas verticales de los dos arriostres."),
    ("beam_compression", "Use una viga de mayor área o reduzca las longitudes de pandeo L_y y "
                         "L_z con arriostramiento lateral."),
    ("beam_interaction", "Use una viga más resistente o agregue arriostramiento lateral: la fuerza "
                         "axial y el momento de los arriostres se suman a sus propias cargas."),
    ("beam_web_buckling", "Alargue las cartelas o agregue atiezadores de todo el peralte entre "
                          "ellas."),
    ("beam_web_", "Alargue la cartela sobre la viga (reparte el momento en más largo de alma) o "
                  "agregue atiezadores en los extremos de la cartela, con el método de esfuerzo "
                  "concentrado."),
    ("beam_bolts_inside", "Alargue la cartela sobre la viga o reduzca los pernos de los ángulos."),
    ("gusset_middle", "Aumente el espesor de la cartela o su alto entre los dos arriostres."),
    ("gusset_free_edge", "Aumente el espesor de la cartela, acorte su borde libre entre los "
                         "arriostres o póngale un atiezador en ese borde."),
    ("clearance_braces", "Los dos arriostres se tocan: aleje sus puntas del punto de trabajo o "
                         "separe más sus ángulos."),
    ("clearance_beam_connection", "El arriostre choca con los ángulos de la viga: aleje su punta "
                                  "o acorte los ángulos."),
    ("clearance", "Aleje la punta del arriostre: queda demasiado cerca de la viga."),
    ("angles_on_gusset", "Los ángulos sobresalen de la cartela: alárguela o cambie el inicio o la "
                         "cantidad de pernos de los ángulos."),
    ("whitmore_buckling", "Aumente el espesor de la cartela o acerque la punta del arriostre a la "
                          "viga para acortar la longitud de pandeo."),
    ("gusset_eccentric", "Aumente el espesor de la cartela o acerque la punta del arriostre a la "
                         "viga: la fuerza del HSS empernado a un lado también la dobla."),
    ("stiffener_width", "Use atiezadores más angostos: no deben pasar del ala de la viga."),
    ("stiffener_thickness", "Aumente el espesor de los atiezadores o reduzca su ancho."),
    ("stiffener_weld_min_length", "Use atiezadores de todo el peralte de la viga."),
    ("stiffener_flange_weld", "Aumente el filete o el ancho de los atiezadores: en el extremo de "
                              "la cartela que tira cuelgan del ala."),
    ("stiffener_weld", "Aumente el filete de los atiezadores al alma o úselos de todo el "
                       "peralte."),
    ("stiffener_web_shear", "Use atiezadores de todo el peralte o una viga de alma más gruesa."),
    ("stiffener_", "Aumente el espesor o el ancho de los atiezadores."),
]


def advice_for(check_id: str) -> str:
    """What to change when the check ``check_id`` does not pass."""
    key = check_id.rsplit(".", 1)[-1]
    found = "" if ".double_angle." in check_id else next(
        (text for prefix, text in ADVICE if key.startswith(prefix)), "")
    return found or bracing_advice.advice_for(check_id)


def recommendations(checks: list[CheckResult]) -> list[tuple[str, list[str]]]:
    """(failing check, [what to change]), the worst first."""
    return bracing_advice.recommendations(checks, advice_for)


def installation_notes(data: Mapping[str, Any], joint: ChevronJoint) -> list[str]:
    """What the construction must ensure for the analysis to be valid."""
    gussets = [g for _, g in joint.gussets()]
    braces = [b for g in gussets for b in (g.right, g.left)]
    notes = ["Ejes de la viga y de los arriostres en un mismo plano y cruzándose en el punto de "
             "trabajo de los datos: una excentricidad no prevista cambia el momento de la "
             "cartela y de la viga."]
    notes += bracing_advice.brace_notes(braces)
    angles = [g.angles is not None for g in gussets]
    if any(angles):
        notes.append("Ángulos de la viga apretados primero contra el ala de la viga y luego contra "
                     "la cartela; la holgura entre la cartela y el ala queda libre, sin "
                     "soldadura. Pernos del ala pretensados si la fuerza se invierte.")
    if not all(angles):
        notes.append("Cartela ajustada al ala de la viga antes de soldar, con filetes en las dos "
                     "caras de todo su largo e inspección visual según AWS D1.1; una abertura "
                     "mayor que 1/16 in se suma al tamaño del filete.")
    if any(g.stiffeners is not None for g in gussets):
        notes.append("Atiezadores a los dos lados del alma, ajustados al ala que recibe la "
                     "cartela para que apoyen en ella, y soldados a esa ala y al alma con filetes "
                     "en sus dos caras antes de montar los arriostres.")
    if joint.span is not None:
        notes.append("Arriostramiento lateral de la viga colocado, según las longitudes sin "
                     "arriostrar de los datos, antes de cargar los arriostres.")
    notes += bracing_advice.reinforcement_notes(braces)
    return notes


def limitations(data: Mapping[str, Any], joint: ChevronJoint) -> list[str]:
    """Scope of the calculation."""
    braces = [b for _, g in joint.gussets() for b in (g.right, g.left)]
    out = [
        "Dos arriostres (HSS o PIPE ranurado y soldado, o empernado con una placa; ángulo sencillo "
        "o doble empernado) en una sola cartela, en el plano del alma de la viga. La resistencia "
        "de los arriostres a compresión como miembros va en el análisis global.",
        "El momento de los arriostres entra en la viga a lo largo de la cartela, con el método de "
        "reparto elegido en los datos: esfuerzo uniforme en cada mitad o esfuerzo concentrado en "
        "los extremos. Los dos son repartos admisibles en equilibrio, no el elástico.",
        "Modelo CalculiX: un tramo de la viga con sus atiezadores, las cartelas con sus ángulos o "
        "filetes y el extremo real de cada arriostre; la viga recibe en sus cortes los momentos "
        "del vano simplemente apoyado y se sostiene a un lado en el punto de trabajo. No incluye "
        "la losa.",
        "Sin requisitos sísmicos (AISC 341): para pórticos OCBF o SCBF faltan las fuerzas de "
        "capacidad, la viga con los arriostres pandeados y la zona libre de la cartela.",
    ]
    if joint.span is None:
        out.insert(2, "Sin la luz de la viga no se verifican su flexión, su fuerza axial ni la "
                      "interacción: solo el cortante que dejan los arriostres dentro de la "
                      "cartela.")
    else:
        out.insert(2, "Viga simplemente apoyada, sin acción compuesta con la losa. Su "
                      "arriostramiento lateral se supone suficiente: su resistencia y su rigidez "
                      "no se verifican.")
    if any(b.lap is not None for b in braces):
        out.append(
            "HSS empernado a un lado de la cartela: la excentricidad entre la placa y la cartela "
            "se reparte entre las dos según su rigidez y las dobla a compresión; a tracción esa "
            "flexión no se verifica.")
    if any(g.angles is not None for _, g in joint.gussets()):
        out.append(
            "Cartela empernada a la viga: los agujeros del ala reducen la resistencia a flexión de "
            "la viga (§F13.1), que debe revisarse en su diseño.")
    if any(b.section.kind is BraceKind.ANGLE for b in braces):
        out.append(
            "Ángulo sencillo: la excentricidad fuera del plano de la cartela no se verifica.")
    return out
