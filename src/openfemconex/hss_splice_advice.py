# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the splice of round,
rectangular and square HSS.

The recommendations say what to change for every check that does not pass; they are
qualitative, so solve again after each change. The installation requirements are what
the construction must ensure for the assumptions of the analysis to hold. All texts are
the program's own words, not text of AISC.
"""

from __future__ import annotations

from typing import Any

from openconex.connections.splice.hss import HSSSplice, HSSSpliceKind
from openconex.core.checks import CheckResult

from openfemconex.i18n import tr

__all__ = ["ADVICE", "installation_notes", "limitations", "recommendations"]

P = "hss_splice."
# check id prefix -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    (P + "side_bolts_crossing", "Cambie la distancia del extremo del tubo a la primera fila "
                                "en un par de cubreplacas (o el paso) para que los pernos "
                                "pasantes de ±z y ±y queden a distinta altura."),
    (P + "side_bolts_", "Use pernos de mayor diámetro o más filas o líneas, cubreplacas más "
                         "gruesas o mayor distancia a los extremos (aplastamiento y "
                         "desgarro en la placa y en la pared del tubo)."),
    (P + "side_filler", "El relleno pasa de 3/4 in: desarróllelo (prolónguelo con pernos "
                        "propios) o use tubos de tamaño exterior más parecido."),
    (P + "side_plate_z_width", "Angoste las cubreplacas de las caras de ancho B para que "
                               "no choquen en las esquinas con las de ±y."),
    (P + "side_plate_y_width", "Angoste las cubreplacas de las caras de alto H para que "
                               "no choquen en las esquinas con las de ±z."),
    (P + "side_plate_", "Aumente el espesor o el ancho de las cubreplacas, o reduzca la "
                        "separación entre los extremos de los tubos (compresión)."),
    (P + "side_wall_", "Separe más las líneas de pernos o aleje la primera fila del extremo "
                       "del tubo, o use un tubo más grueso."),
    (P + "side_tube_", "Los agujeros debilitan el tubo: use pernos más chicos o menos por "
                       "sección, cubreplacas en las cuatro caras (U = 1) o un tubo más "
                       "grueso."),
    (P + "side_shear_path", "Agregue cubreplacas en el otro par de caras: el corte en esa "
                            "dirección no tiene por dónde pasar."),
    (P + "tube_a_net", "Alargue los filetes (menos rezago de cortante) o use un tubo más "
                       "grueso."),
    (P + "tube_b_net", "Alargue los filetes (menos rezago de cortante) o use un tubo más "
                       "grueso."),
    (P + "tube_a_base_metal", "Alargue los filetes de la placa pasante o use un tubo más "
                              "grueso (el corte en la pared junto al filete no alcanza)."),
    (P + "tube_b_base_metal", "Alargue los filetes de la placa pasante o use un tubo más "
                              "grueso (el corte en la pared junto al filete no alcanza)."),
    (P + "tube_", "La sección del tubo no alcanza en la junta: use un tubo más grueso o "
                  "mayor (el empalme no puede ser más resistente que el tubo)."),
    (P + "bolts_shear", "Use pernos de mayor diámetro, rosca excluida o más pernos."),
    (P + "bolts_tension", "Use más pernos o de mayor diámetro, o una brida más gruesa "
                          "(menos efecto palanca)."),
    (P + "round_plate", "Aumente el espesor de la brida circular o acerque los pernos al "
                        "tubo (b menor)."),
    (P + "prying_limit", "La brida es tan gruesa que no hay palanca: el límite de α' solo "
                         "avisa; puede reducir el espesor."),
    (P + "prying", "Aumente el espesor de la brida, use pernos mayores o más pernos por "
                   "línea, o acerque los pernos al tubo."),
    (P + "tributary", "Hay más largo de brida por perno del que trabaja con la palanca: "
                      "agregue pernos en la línea o reduzca la separación."),
    (P + "slip", "Use más pernos, de mayor diámetro o una superficie de clase B."),
    (P + "bolts_bearing", "Aumente el espesor de la brida o la distancia al borde."),
    (P + "weld_a_develops_wall", "Aumente el filete del tubo A hasta desarrollar la pared "
                                 "(o justifique con las fuerzas)."),
    (P + "weld_b_develops_wall", "Aumente el filete del tubo B hasta desarrollar la pared "
                                 "(o justifique con las fuerzas)."),
    (P + "weld_a_min", "Use al menos el filete mínimo de la Tabla J2.4 para el espesor de "
                       "la placa."),
    (P + "weld_b_min", "Use al menos el filete mínimo de la Tabla J2.4 para el espesor de "
                       "la placa."),
    (P + "weld_", "Aumente el filete entre el tubo y la placa, o use electrodo E80XX."),
    (P + "bolts_min_spacing", "Separe los pernos (al menos 2 2/3 d, preferible 3 d)."),
    (P + "bolts_max_spacing", "Reduzca la separación entre pernos (§J3.5)."),
    (P + "bolts_min_edge", "Agrande la brida para dar la distancia al borde de la Tabla "
                           "J3.4."),
    (P + "nut_clearance", "Aleje los pernos del tubo (b mayor) para que entre la llave "
                          "junto a la soldadura."),
    (P + "bolts_within_corners", "Acerque los pernos a las caras del tubo o agregue "
                                 "pernos en las otras caras (C-2)."),
    (P + "pjp_min", "Aumente la garganta de la PJP hasta el mínimo de la Tabla J2.3."),
    (P + "pjp_weld", "Aumente la garganta de la PJP o use CJP."),
    (P + "groove_alignment", "Las paredes no quedan alineadas: use tubos del mismo tamaño "
                             "exterior o una placa de tope (P-1)."),
    (P + "groove_transition", "Bisele el tubo más grueso con una pendiente de 1:2.5 "
                              "(transición) o use una placa de tope."),
    (P + "butt_plate_size", "Agrande la placa de tope para que asienten los dos tubos y "
                            "sus soldaduras."),
    (P + "butt_plate", "Aumente el espesor de la placa de tope (trabaja en voladizo entre "
                       "las paredes desfasadas)."),
    (P + "through_plate_weld_length", "Alargue los filetes de la placa pasante: el rezago "
                                      "de cortante necesita largo ≥ el ancho."),
    (P + "through_plate_weld_a_min", "Use el filete y el largo mínimos de §J2.2b."),
    (P + "through_plate_weld_b_min", "Use el filete y el largo mínimos de §J2.2b."),
    (P + "through_plate_weld", "Aumente el filete o el largo de las soldaduras de la placa "
                               "pasante."),
    (P + "through_plate_width", "La placa pasante debe ser más ancha que el tubo para "
                                "soldar por fuera; ajuste el ancho."),
    (P + "through_plate_cross", "Ajuste el ancho de la segunda placa de la cruz."),
    (P + "through_plate_", "Aumente el espesor o el ancho de la placa pasante, o reduzca la "
                           "separación entre los extremos de los tubos."),
    (P + "stiffened_panel", "Aumente el espesor de la brida, agregue atiezadores entre "
                            "pernos o en línea con las paredes, o use pernos mayores."),
    (P + "stiffener_thickness", "Use atiezadores más gruesos (al menos el espesor de la "
                                "pared del tubo por la razón de fluencias, DG39)."),
    (P + "stiffener_slenderness", "Use atiezadores más gruesos o más bajos (pandeo local "
                                  "de la cartela)."),
    (P + "stiffener_length", "Alargue los atiezadores hasta h/tan 30° (DG39 Ec. 4-4)."),
    (P + "stiffener_wall_shear", "La pared del tubo no toma el cortante del atiezador: use "
                                 "un tubo más grueso o un atiezador más largo."),
    (P + "stiffener_weld_plate", "Aumente el filete del atiezador a la placa o use CJP "
                                 "(obligatoria si el atiezador pasa de 3/8 in)."),
    (P + "stiffener_weld_member", "Aumente el filete del atiezador al tubo."),
    (P + "stiffener_nut_clearance", "Separe los pernos del atiezador para que entre la "
                                    "llave, o mueva el atiezador."),
    (P + "fem_stiffener", "Los atiezadores fluyen en el modelo: auméntelos de espesor."),
    (P + "fem_bolt_tension", "El perno más traccionado del modelo CalculiX no alcanza: "
                             "brida más gruesa (menos palanca), pernos mayores o más "
                             "pernos."),
    (P + "fem_bolt_shear", "Use pernos de mayor diámetro o más pernos."),
    (P + "fem_weld_", "La soldadura del tubo a su placa no alcanza en el modelo: aumente el "
                      "filete o use electrodo E80XX."),
    (P + "fem_tube_strain", "Los tubos se deforman plásticamente junto a la placa: use una "
                            "placa más gruesa (más rígida) o un tubo más grueso."),
    (P + "fem_plate_strain", "Las placas se deforman plásticamente: aumente su espesor."),
    (P + "seismic_side_bolts", "AISC 341 pide pernos pretensados en el sistema "
                               "sismorresistente: los pernos pasantes de un tubo van "
                               "ajustados y los ciegos no son pernos de §J3. Use bridas "
                               "(R-1, C-1, C-2) o soldadura directa W-1."),
    (P + "seismic_location", "Suba el empalme: al menos 4 ft (1.2 m) sobre la conexión "
                             "viga-columna, o a media altura libre si es menor que 8 ft."),
    (P + "seismic_pjp_tension", "Aumente la garganta de la PJP hasta el 200 % de la "
                                "demanda sísmica o use CJP."),
    (P + "seismic_smf_cjp", "En columnas de SMF los empalmes soldados van con CJP: use la "
                            "soldadura directa W-1 con CJP o un empalme pernado."),
    (P + "fem_converged", "El modelo no llegó a toda la carga: el empalme no la resiste; "
                          "refuércelo según las verificaciones que no cumplen."),
    (P, "Corrija los datos que intervienen en esta verificación."),
]


def recommendations(checks: list[CheckResult]) -> list[tuple[str, list[str]]]:
    """(failing check, [what to change]) for every applicable check that does not pass,
    the worst first, once per check."""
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


def installation_notes(data: dict[str, Any], conn: HSSSplice) -> list[str]:
    """What the construction must ensure for the analysis to be valid."""
    k = conn.kind
    notes = []
    side = k is HSSSpliceKind.SIDE_PLATES
    if side and conn.side is not None:
        if conn.finished_ends and conn.side.gap == 0:
            notes.append("Extremos de los tubos cortados a escuadra y cepillados o fresados, "
                         "en contacto pleno entre sí: la compresión pasa por contacto.")
        notes.append("Cubreplacas planas y en contacto con las caras del tubo (rellenos "
                     "donde cambia el tamaño exterior); agujeros taladrados alineados entre "
                     "la cubreplaca y la pared.")
        if conn.side.blind is None:
            notes.append("Pernos pasantes con apriete ajustado (snug-tight): el pretensado "
                         "aplastaría las paredes del tubo. Con cuatro caras, las filas de "
                         "±z y ±y van a distinta altura para que los pernos no se crucen.")
        else:
            notes.append("Pernos ciegos instalados según el fabricante (agujero, torque, "
                         "espesor de agarre y distancias mínimas de los datos). Su "
                         "resistencia es la que declara el fabricante, no la de AISC 360.")
        notes.append("Selle el tubo o deje agujeros de drenaje: los agujeros de los pernos "
                     "abren el interior del tubo a la humedad.")
    if conn.finished_ends and k not in (HSSSpliceKind.THROUGH_PLATE,
                                        HSSSpliceKind.SIDE_PLATES):
        notes.append("Extremos de los tubos cortados a escuadra y cepillados o fresados, en "
                     "contacto pleno con la placa (o con el otro tubo): la compresión pasa "
                     "por contacto y las soldaduras solo toman la tracción.")
    if k.flange:
        notes += [
            "Bridas planas después de soldar (enderezadas si la soldadura las deforma), "
            "con los agujeros alineados entre las dos bridas.",
            "Distancias entre pernos, a los bordes y al tubo según los datos; la llave "
            "debe entrar entre la tuerca y la soldadura.",
        ]
        if conn.flange is not None and conn.flange.slip_critical:
            notes.append("Pernos pretensados (Tabla J3.1) con un método aprobado y "
                         "superficies de contacto de la clase supuesta.")
        else:
            notes.append("Pernos pretensados (Tabla J3.1): trabajan a tracción con efecto "
                         "palanca; con cargas que invierten de signo o vibración, el "
                         "pretensado es obligatorio.")
    seismic = (data.get("seismic") or {}).get("system") and \
        data.get("member", "column") == "column"
    if seismic and k.flange:
        notes.append("AISC 341-22 §D2.2: pernos del sistema sismorresistente pretensados, en "
                     "agujeros estándar, con superficies de contacto de clase A o mejor.")
    if seismic:
        notes.append("AISC 341-22: identifique las soldaduras de demanda crítica del "
                     "empalme (§A3.4b) y ejecútelas según AWS D1.8.")
    if k is HSSSpliceKind.GROOVE:
        notes.append("Soldadura de ranura con respaldo o placa de respaldo interior (el "
                     "interior del tubo no es accesible), según un procedimiento "
                     "precalificado de AWS D1.1.")
    if k is HSSSpliceKind.THROUGH_PLATE:
        notes.append("Ranuras de los tubos con la holgura de los datos y extremos de la "
                     "ranura taladrados para evitar entallas; filetes en las cuatro "
                     "esquinas de cada placa con el largo de los datos.")
    from openconex.connections.splice.hss import stiffener_layout

    if stiffener_layout(conn):
        notes.append("Atiezadores (cartelas) en las posiciones de los datos, con despuntes de "
                     "1 in en la esquina contra el tubo y la placa (paso de las soldaduras "
                     "del tubo); soldados a la placa y al tubo con el filete de los datos, "
                     "o con CJP si el atiezador pasa de 3/8 in y el filete no alcanza "
                     "(Guía de Diseño 39 §3.7.5). Deje espacio para la llave junto a cada "
                     "perno.")
    if not side:
        notes.append("Soldaduras de filete alrededor de todo el tubo (o en las cuatro líneas "
                     "de la placa pasante), del tamaño de los datos, con inspección visual "
                     "según AWS D1.1.")
    return notes


def limitations(data: dict[str, Any], conn: HSSSplice) -> list[str]:
    """Scope of the calculation."""
    out = [
        "La sección de los dos tubos en la junta se verifica con las resistencias de la "
        "sección (§H1.1 y §H3.2, pandeo local incluido); el pandeo del miembro va en el "
        "análisis global. Las cargas son las de la junta.",
    ]
    if conn.kind.flange:
        out.append("Bridas según la Guía de Diseño 24 de AISC (2.ª ed.): redonda con la "
                   "línea de fluencia de Igarashi; rectangulares con el efecto palanca de "
                   "la Parte 9 del Manual. Esos métodos son para tracción axial: con "
                   "momento, la tracción de cada perno sale del método elástico con la "
                   "zona en contacto y la palanca se aplica al perno más cargado, fuera "
                   "del rango validado por la guía; el modelo CalculiX lo confirma.")
    from openconex.connections.splice.hss import stiffener_layout

    if stiffener_layout(conn):
        out.append("Atiezadores: espesor, esbeltez, largo y soldaduras según la Guía de "
                   "Diseño 39 de AISC (§3.7.4, §3.7.5 y Ec. 4-4), con la esbeltez exigida "
                   "siempre en los empalmes. La Guía de Diseño 24 y CIDECT no tienen método "
                   "para bridas de tubos con atiezadores: el programa reemplaza p/b' de la "
                   "palanca de la Parte 9 por el parámetro Y de líneas de fluencia del panel "
                   "entre atiezadores (interpretación del programa); el modelo CalculiX "
                   "lo confirma.")
    if conn.kind is HSSSpliceKind.THROUGH_PLATE:
        out.append("Placa pasante con el rezago de cortante de la Tabla D3.1 (casos 5 y 6); "
                   "la placa trabaja como sección rectangular en la separación entre los "
                   "extremos (tracción o compresión corta, flexión y corte).")
    if conn.kind is HSSSpliceKind.SIDE_PLATES:
        out.append("Cubreplacas laterales: N, M_y y M_z se reparten elásticamente entre las "
                   "cubreplacas como sección propia; V_y va a las de ±z, V_z a las de ±y y "
                   "la torsión como flujo de corte (Bredt). Pernos con el método elástico, "
                   "un plano de corte por cara, aplastamiento y desgarro en la placa y en la "
                   "pared (§J3.11); rellenos según §J5.2. Pernos pasantes según AISC 360 "
                   "§J3; pernos ciegos con la resistencia del fabricante. No hay ejemplo "
                   "publicado del empalme completo: es la aplicación de las reglas de §J3, "
                   "§J4 y §D3.")
    if conn.kind.value in ("round_flange", "flange_two_sides", "flange_four_sides",
                           "butt_plate"):
        out.append(tr("Modelo CalculiX: tubos y placas con un hexaedro C3D8I en el espesor de "
                   "la pared o de la placa, plásticos junto a la junta y elásticos lejos; "
                   "soldaduras como "
                   "resortes rígidos entre el tubo y la placa (la verificación toma la recta "
                   "de mejor ajuste a lo largo de cada cara, sin el pico local de las "
                   "esquinas); pernos como resortes entre los agujeros, ajustados sin "
                   "pretensión, y contacto entre las bridas. La tracción FEM de los pernos "
                   "(con la palanca elástica a carga mayorada) se verifica además de la "
                   "palanca de la Guía de Diseño 24 y suele gobernar: pide bridas más "
                   "gruesas que la guía.")
                   + (tr(" Atiezadores como placas de hexaedros en escalones, unidos al tubo "
                         "y a la placa con resortes rígidos.") if stiffener_layout(conn)
                      else ""))
    elif conn.kind is HSSSpliceKind.SIDE_PLATES:
        out.append("Modelo CalculiX: tubos y cubreplacas con un hexaedro C3D8I en el espesor "
                   "(los rellenos unidos a su cubreplaca), plásticos junto a la junta y "
                   "elásticos lejos; cada perno, en cada cara, como resortes entre el "
                   "agujero de la cubreplaca y el de la pared (uno a lo largo del perno y "
                   "dos de corte con la ley de perno), ajustado sin pretensión, y contacto "
                   "entre las cubreplacas y las paredes. Un perno pasante son dos de estos "
                   "conectores, uno por cara. Con extremos terminados y sin separación, los "
                   "tubos se apoyan entre sí por contacto. En pernos ciegos el modelo no "
                   "verifica la tracción del perno (el dato del fabricante no está).")
    else:
        out.append("Esta configuración no tiene modelo CalculiX: solo diseño analítico.")
    if conn.kind.value in ("round_flange", "flange_two_sides", "flange_four_sides",
                           "butt_plate"):
        out.append("Curva momento-giro (vigas siempre; columnas si se marca): momento puro "
                   "M_y sin factores con el mismo modelo; la rotura del primer perno se "
                   "marca cuando su tracción llega a F_nt A_b, no se modela.")
    elif conn.kind is HSSSpliceKind.SIDE_PLATES:
        out.append("Curva momento-giro (vigas siempre; columnas si se marca): momento puro "
                   "M_y sin factores con el mismo modelo; la rotura del primer perno se "
                   "marca cuando su cortante llega a su resistencia nominal (F_nv A_b, o la "
                   "del fabricante en pernos ciegos), no se modela.")
    if data.get("member", "column") == "column":
        out.append("AISC 341-22 solo para columnas (§D2.5 y §E3.6g): las combinaciones de "
                   "capacidad son analíticas (sin modelo CalculiX). Sin fatiga.")
    else:
        out.append("Sin requisitos sísmicos para vigas (AISC 341 §E3.5c es de vigas W de "
                   "SMF) ni fatiga.")
    return out
