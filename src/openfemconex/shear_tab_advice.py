# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the single-plate shear
connection.

The recommendations say what to change for every check that does not pass. In a
shear tab strength and ductility pull in opposite directions: a thicker plate or
more bolts add strength but make the connection stiffer and less able to rotate,
so the advice prefers changes that keep the plate thin (more bolts in the line,
larger bolts, a longer plate) and says so. All texts are the program's own words,
not text of AISC.
"""

from __future__ import annotations

from typing import Any

from openconex.core.checks import CheckResult

from openfemconex.i18n import tr

__all__ = ["ADVICE", "installation_notes", "limitations", "recommendations"]

# check id prefix -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    ("detail.bolt_spacing",
     "Separe los pernos al menos 2⅔ d, mejor 3 d, o use pernos de menor diámetro."),
    ("detail.bolt_edge_plate",
     "Aumente el largo de la placa o la distancia l_ev, o la distancia l_eh al extremo de "
     "la placa, hasta el mínimo de la Tabla J3.4."),
    ("detail.bolt_edge_beam_web",
     "Aumente la distancia a o reduzca la separación de la viga al apoyo: el extremo del "
     "alma queda demasiado cerca de los pernos."),
    ("detail.bolt_edge_cope",
     "Baje el primer perno o reduzca la profundidad del destaje."),
    ("shear_tab.rows_max",
     "Con más de 12 pernos la configuración convencional no aplica: use la placa "
     "extendida o un doble ángulo."),
    ("shear_tab.rows_min",
     "Use al menos dos pernos en la línea."),
    ("shear_tab.a_max",
     "Acerque la línea de pernos al apoyo (a ≤ 3½ in) o cambie a la configuración "
     "extendida, que admite a mayor."),
    ("shear_tab.beam_leh",
     "Aumente la distancia a o reduzca la separación de la viga al apoyo: el alma de la "
     "viga necesita 2d al extremo para girar sin desgarrarse."),
    ("shear_tab.plate_fit",
     "Mueva el primer perno o acorte la placa para que quede en el alma recta de la viga "
     "(entre los radios de las alas o bajo el destaje)."),
    ("shear_tab.fit_between_flanges",
     "La viga no cabe entre las alas de la columna: destaje sus alas o conecte al ala de "
     "la columna."),
    ("shear_tab.cope_depth",
     "Aumente la profundidad del destaje para librar el ala y el radio de la viga "
     "principal, o baje la viga."),
    ("shear_tab.cope_length",
     "Aumente el largo del destaje para librar el ala de la viga principal."),
    ("shear_tab.max_thickness",
     "La placa y el alma son gruesos para la configuración convencional (tabla 10-9): use "
     "una placa más delgada, agujeros de ranura corta horizontal (con 2 a 5 pernos no "
     "tienen límite de espesor y con 6 a 12 el límite sube a d/2 + 1/16 in) o pernos más "
     "grandes, o la configuración extendida, que revisa la ductilidad con t_max."),
    ("shear_tab.spacing",
     "La tabla 10-9 supone pernos cada 3 in: baje la separación a 3 in o use la "
     "configuración extendida."),
    ("extended_plate.max_thickness",
     "Reduzca el espesor de la placa por debajo de t_max para que fluya antes que los "
     "pernos se corten; compense con una placa más larga o más pernos."),
    ("shear_tab.fem_bolt",
     "En el modelo CalculiX un perno llega a su deformación de rotura: agregue pernos, use "
     "pernos de mayor diámetro o grado, o agujeros de ranura corta horizontal, que dan "
     "holgura para el giro."),
    ("shear_tab.fem_weld",
     "La soldadura recibe el momento que la placa transmite en el modelo: aumente el "
     "filete (5/8 del espesor de la placa desarrolla la placa) o use una placa más "
     "delgada, que gira con menos momento."),
    ("shear_tab.fem_bolt_support",
     "Un perno al apoyo llega a su deformación de rotura en el modelo: agregue filas de "
     "pernos o use pernos de mayor diámetro o grado."),
    ("shear_tab.fem_bolt_tension",
     "En el modelo la placa de extremo hace palanca sobre los pernos superiores al girar "
     "la viga: use una placa más delgada o más corta (gira con menos momento), un gramil "
     "mayor o pernos de mayor grado o diámetro."),
    ("shear_tab.fem_seat_strain",
     "El asiento se plastifica demasiado en el modelo: use un ángulo más grueso o un ala "
     "saliente más corta, o pase a un asiento rigidizado."),
    ("shear_tab.fem_top_angle_strain",
     "El ángulo superior se plastifica demasiado al girar la viga: use un ángulo más "
     "grueso o con alas más largas (es flexible por diseño, pero no debe romperse), o "
     "acorte el vano libre de la viga."),
    ("shear_tab.fem_top_angle_bolt",
     "Un perno del ángulo superior al apoyo llega a su deformación de rotura: use pernos "
     "de mayor diámetro o grado."),
    ("shear_tab.fem_top_angle_bolt_tension",
     "La viga al girar tira del ángulo superior y sus pernos al apoyo no alcanzan a "
     "tracción: use pernos de mayor diámetro o grado, o un ángulo más delgado (más "
     "flexible, tira menos)."),
    ("shear_tab.fem_beam_bolts",
     "Un perno que atraviesa un ala de la viga no alcanza a corte o aplastamiento: use "
     "pernos de mayor diámetro o grado."),
    ("shear_tab.fem_plate_strain",
     "La placa se plastifica demasiado en el modelo: aumente su espesor o su largo, o "
     "reduzca la distancia a."),
    ("shear_tab.fem_beam_strain",
     "El alma de la viga se plastifica demasiado junto a los pernos: revise el "
     "aplastamiento en el alma, la separación al extremo y el destaje."),
    ("shear_tab.fem_support_strain",
     "El ala o el alma del apoyo se plastifica demasiado bajo la conexión: use un apoyo "
     "más grueso, un gramil menor (pernos más cerca del alma de la columna), una placa o "
     "ángulos más largos (reparten la carga) o una placa de refuerzo en el apoyo. En una "
     "columna HSS, la pared se plastifica bajo la conexión: use una HSS de pared más "
     "gruesa, una placa, un asiento o un rigidizador más largo, la placa pasante, o reduzca "
     "la carga de la columna."),
    ("shear_tab.rotation_capacity",
     "La conexión no alcanza el giro requerido: use agujeros de ranura corta horizontal, "
     "una placa más delgada, más separación entre la viga y el apoyo (si toca el ala) o "
     "pernos de mayor diámetro; una placa más corta (menos pernos) también gira más."),
    ("shear_tab.simple_stiffness",
     "La conexión es demasiado rígida para suponerla simple (K_s·L/EI > 2): use una placa "
     "más delgada, agujeros de ranura corta o menos pernos, o diséñela como parcialmente "
     "restringida con su momento."),
    ("shear_tab.fem_converged",
     "El modelo no llegó a la carga completa: la conexión no la resiste o falta "
     "refinar la malla. Revise las verificaciones analíticas y la deformación plástica."),
    ("skewed_bent_plate.beam_web_thickness",
     "El alma de la viga es delgada para ese filete: use un filete menor con placas más "
     "largas."),
    ("skewed_bent_plate.plate_thickness",
     "Use placas más gruesas o un filete menor (§J2.2b)."),
    ("skewed_bent_plate.",
     "Use placas más gruesas o más largas, o más pernos por fila; acercar la línea de carga "
     "al centro entre las filas reparte mejor la reacción."),
    ("double_angle.hss_flat_width",
     "Los ángulos con sus filetes no caben en la cara plana de la columna HSS: use un ala "
     "más corta en el apoyo, una columna más ancha o suelde las puntas a las esquinas del "
     "tubo con ranura acampanada."),
    ("double_angle.hss_corner_reach",
     "Los ángulos no llegan a las esquinas del tubo: use un ala más larga en el apoyo o, si "
     "caben en la cara plana, suéldelos con filete."),
    ("double_angle.weld_support",
     "Aumente el filete o el largo de los ángulos; con ranura acampanada en las esquinas, "
     "use GMAW o FCAW-G, una pared más gruesa o ángulos más largos."),
    ("double_angle.bolts",
     "Agregue pernos con ángulos más largos, o use pernos de mayor diámetro o grado."),
    ("double_angle.",
     "Use ángulos más largos o más gruesos (sin pasar de 5/8 in), o un acero de mayor "
     "resistencia."),
    ("end_plate.bolts",
     "Agregue filas de pernos con una placa más larga, o use pernos de mayor diámetro o "
     "grado."),
    ("end_plate.beam_web_thickness",
     "El alma de la viga es delgada para ese filete: use un filete menor con una placa más "
     "larga."),
    ("end_plate.weld", "Aumente el filete o el largo de la placa."),
    ("end_plate.",
     "Alargue la placa (sin pasar de 3/8 in de espesor) o use un acero de mayor resistencia."),
    ("seated.bearing_length",
     "Use un ángulo de asiento con el ala horizontal más larga o reduzca la separación de la "
     "viga al apoyo."),
    ("seated.top_angle",
     "Use el ángulo superior estándar: L4X4X1/4 de 4 in con dos pernos por ala, o soldado "
     "con filete de 3/16 in."),
    ("seated.bolts", "Agregue una fila de pernos o use pernos de mayor diámetro o grado."),
    ("seated.hss_flat_width",
     "Acorte el ángulo de asiento o use una columna HSS más ancha o más delgada en sus "
     "esquinas: el ángulo y sus soldaduras deben caber en la cara plana."),
    ("seated.hss_wall_rupture",
     "Use una columna HSS de pared más gruesa o un ángulo con el ala vertical más larga "
     "(soldaduras más largas), o pase a un asiento rigidizado."),
    ("seated.weld", "Aumente el filete o use un ángulo con el ala vertical más larga."),
    ("seated.",
     "Use un ángulo de asiento más grueso o más largo, o un acero de mayor resistencia; si "
     "no alcanza, use un asiento rigidizado."),
    ("stiffened_seat.hss_flat_width",
     "Acorte el rigidizador o use una columna HSS más ancha: la soldadura de la placa de "
     "asiento (0.2 l a cada lado del rigidizador) debe caber en la cara plana."),
    ("stiffened_seat.hss_wall",
     "Alargue el rigidizador, reduzca su ancho W o use una columna HSS de pared más gruesa; "
     "si no alcanza, refuerce la cara con una placa o use una placa pasante."),
    ("stiffened_seat.width", "Aumente el ancho W del rigidizador."),
    ("stiffened_seat.weld", "Aumente el filete o el largo l del rigidizador."),
    ("stiffened_seat.stiffener_thickness", "Aumente el espesor del rigidizador."),
    ("stiffened_seat.support_thickness",
     "El apoyo es delgado para la soldadura: use un filete menor con un rigidizador más "
     "largo, o refuerce el alma del apoyo."),
    ("stiffened_seat.angle_bearing",
     "Use ángulos rigidizadores más gruesos o con el ala saliente más larga."),
    ("stiffened_seat.bolts",
     "Agregue pernos a cada ángulo, use pernos de mayor diámetro o grado, o ángulos más "
     "gruesos si rige el aplastamiento o el desgarre."),
    ("stiffened_seat.bolt_tension",
     "En el alma del apoyo los pernos superiores toman tracción por la excentricidad: "
     "agregue pernos (alarga el brazo), use ángulos más gruesos contra la palanca o pernos "
     "de mayor grado."),
    ("stiffened_seat.column_web_punching",
     "Fuera del criterio simplificado del Manual para el alma de la columna: acerque los "
     "pernos de la viga al alma (B ≤ máx(W/2, 2 1/2 in)), use el ángulo superior de 1/4 in, "
     "o revise el punzonado del alma con un análisis detallado (Sputo y Ellifritt, 1991)."),
    ("stiffened_seat.seat_plate",
     "Use la placa de asiento estándar: 3/8 in de espesor, 1 in más ancha que el "
     "rigidizador y soldada con filete de 5/16 in en al menos 0.2 l."),
    ("shear_tab.angle_thickness_min",
     "Use un ángulo de 3/8 in con pernos de hasta 7/8 in, y de 1/2 in con pernos de 1 in."),
    ("shear_tab.angle_", "Ajuste los ángulos a los límites del Manual: largo de al menos "
                         "T/2 de la viga y espesor de 5/8 in como máximo."),
    ("shear_tab.plate_length_min", "Alargue la placa de extremo hasta T/2 de la viga."),
    ("shear_tab.plate_thickness",
     "Use una placa de extremo de 1/4 a 3/8 in: más gruesa no da el giro del extremo."),
    ("shear_tab.gage", "Use un gramil entre 3½ y 5½ in."),
    ("shear_tab.plate_width_fit", "Reduzca el ancho de la placa para que quepa en el apoyo."),
    ("shear_tab.seat_width_fit", "Reduzca el largo del asiento para que quepa en el apoyo."),
    ("shear_tab.support_gage_fit",
     "Use ángulos con el ala del apoyo más corta o reduzca l_eh en esa ala."),
    ("single_plate.leh", "Aumente l_eh de la placa a 2d como pide la configuración."),
    ("single_plate.lev", "Aumente l_ev de la placa al mínimo de la Tabla J3.4."),
    ("single_plate.bolts",
     "Agregue pernos a la línea, use pernos de mayor diámetro o grado (roscas excluidas), "
     "o una placa más larga. Evite engrosar la placa: pierde ductilidad."),
    ("extended_plate.bolts",
     "Agregue pernos o una segunda línea, o use pernos de mayor diámetro o grado."),
    ("_plate.hss_wall_slenderness",
     "La cara de la columna HSS es esbelta y la placa simple no se permite en ella: use la "
     "placa pasante, otra cara del tubo o una pared más gruesa."),
    ("_plate.hss_wall_punching",
     "La placa es más fuerte que el punzonado de la pared del tubo: use una placa más "
     "delgada o de menor F_y, una columna de pared más gruesa o la placa pasante."),
    ("_plate.hss_flat_width",
     "La placa con sus filetes no cabe en la cara plana del tubo: use una columna más "
     "ancha."),
    ("_plate.hss_wall_",
     "La pared del tubo no resiste: use una columna HSS de pared más gruesa, una placa más "
     "larga o, con carga axial, la placa pasante, que la reparte en las dos caras."),
    ("_plate.through_weld",
     "Aumente el filete de la placa pasante o el largo de la placa: cada cara del tubo toma "
     "la reacción y el par que equilibra la excentricidad."),
    ("_plate.weld_size",
     "Aumente el filete a 5/8 del espesor de la placa, a ambos lados, para que la placa "
     "fluya antes que la soldadura."),
    ("_plate.support_thickness",
     "El apoyo es delgado para la soldadura: reduzca el filete (con una placa más "
     "delgada) o refuerce el alma del apoyo."),
    ("_plate.flexural", "Aumente el espesor o el largo de la placa extendida, o reduzca a."),
    ("_plate.compression",
     "La placa pandea a compresión: aumente el espesor, reduzca a o agregue "
     "rigidizadores al apoyo."),
    ("_plate.interaction", "Aumente el largo o el espesor de la placa."),
    ("_plate.", "Aumente el largo o el espesor de la placa, o use un acero de mayor "
                "resistencia; vuelva a revisar los límites de ductilidad."),
    ("coped_beam.",
     "Reduzca el largo o la profundidad del destaje, o refuerce el alma destajada con "
     "una placa doble o un rigidizador longitudinal."),
    ("shear_connection.beam_shear_yielding",
     "La viga no resiste el cortante: use una viga con alma más gruesa o más peralte."),
    ("shear_connection.axial",
     "Esta carga axial no está prevista para esta conexión: revise el signo de P."),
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
        text = next((a for prefix, a in ADVICE if prefix in r.id),
                    "Revise los datos que intervienen en esta verificación.")
        out.append((tr("{check} ({combo}, ratio {ratio})", check=check_title(r), combo=tr(r.combo),
                          ratio=f"{r.ratio:.2f}"), [text]))
    return out


def installation_notes(data: dict[str, Any], st) -> list[str]:
    """What the construction must ensure for the analysis to be valid."""
    setback = (data.get("beam_end") or {}).get("setback") or "1/2 in"
    snug = ("Pernos ajustados sin pretensión (snug-tight). La conexión es de aplastamiento: "
            "no hace falta pretensar salvo que lo pida otra razón (fatiga, vibración, sismo).")
    gap = tr("Separación entre el extremo de la viga y el apoyo de {setback}: con la "
             "tolerancia de largo de la viga (1/4 in) el alma no debe tocar el apoyo, y el "
             "ala inferior no debe tocarlo al girar.", setback=setback)
    if st.welded_angles:
        weld = ("ranura acampanada (flare bevel) entre la punta de cada ángulo y la esquina "
                "del tubo, con el proceso de los datos: la garganta depende de él" if
                st.corner_weld else
                "filete en la punta y en el borde inferior del ángulo, no en el superior" if
                st.single_angle else
                "filete en la punta de cada ángulo, con un retorno corto arriba")
        notes = [tr("Soldadura de taller a la columna HSS: {weld}. El talón no se suelda, para "
                    "que las alas puedan doblarse al girar la viga.", weld=tr(weld)), snug, gap]
    elif st.double_angle:
        notes = ["Ángulos iguales a ambos lados del alma, con el talón contra la cara del "
                 "apoyo.", snug, gap]
    elif st.end_plate:
        notes = ["Placa soldada en taller al extremo del alma con filete a ambos lados en "
                 "todo su largo; las alas de la viga no se sueldan a la placa (la placa "
                 "debe doblarse para dar el giro).", snug,
                 "Corte de la viga a escuadra: la placa debe quedar plana contra el apoyo; "
                 "rellene con lainas si queda una abertura."]
    elif st.bent_plate:
        notes = ["Placas dobladas en frío al ángulo del esviaje con el radio interior de los "
                 "datos, soldadas en taller a ambas caras del alma con el filete en C de los "
                 "datos (retornos incluidos).", snug,
                 "Las dos filas de pernos a la distancia g y la línea de carga (eje del alma) "
                 "a e_B de la fila B, como supone el reparto de la reacción entre las "
                 "placas.", gap]
    elif st.seat:
        notes = ["Asiento montado antes que la viga, a la cota exacta: el ala inferior debe "
                 "apoyar en todo el ancho del asiento.",
                 "Ángulo superior de estabilidad en el ala superior, ajustado sin "
                 "pretensión: solo sostiene la viga lateralmente y debe dejarla girar. No "
                 "lo reemplace por una conexión rígida."]
        if st.bolted_seat:
            notes.append(snug)
        if st.angle_stiffener:
            notes.append("Ángulos rigidizadores espalda con espalda, ajustados para apoyar "
                         "contra la placa de asiento (Manual, figura 10-11a); pernos de "
                         "los ángulos al apoyo apretados al contacto firme.")
        if st.configuration == "stiffened_seat":
            notes.append("Rigidizador y placa de asiento soldados en taller con los "
                         "filetes de los datos; la placa de asiento centrada sobre el "
                         "rigidizador.")
        notes.append(gap)
    else:
        notes = [
            "Placa soldada en taller al apoyo con filete a ambos lados, del tamaño de los "
            "datos. No reemplace por un filete de un solo lado: la placa debe poder fluir "
            "antes que la soldadura.", snug, gap]
        if st.plate.bolt.hole.value == "SSL":
            notes.append("Agujeros de ranura corta horizontales (perpendiculares a la carga) "
                         "en la placa o en el alma, como supone el cálculo; dan tolerancia "
                         "de montaje y giro.")
        if st.through:
            notes[0] = ("Placa pasante: ranura en las dos caras de la columna HSS, placa "
                        "pasada y soldada en taller con filete a ambos lados en las dos "
                        "caras. La ranura no debe ser más ancha que lo que cubre el filete "
                        "(AWS D1.1, abertura de raíz).")
    if st.cope is not None:
        notes.append("Destaje con la esquina interior redondeada y sin entallas (AISC "
                     "360-22 §J1.6); repase con esmeril los cortes con soplete.")
    if st.support_kind == "column_web":
        notes.append("Viga entre las alas de la columna: prevea la secuencia de montaje y "
                     "el espacio para la llave en los pernos.")
    if st.drift is not None:
        notes.append("Conexión de gravedad en una estructura con sistema sísmico: no agregue "
                     "elementos (ángulos, losas ancladas al ala) que restrinjan el giro "
                     "supuesto en el cálculo.")
    return notes


def limitations(data: dict[str, Any], st) -> list[str]:
    """Scope and limitations of the report."""
    if not st.fem_available:
        return _analytic_limitations(st)
    if st.seat:
        return _seat_limitations(st)
    if st.end_plate:
        return _end_plate_limitations(st)
    if st.welded_angles:
        return _welded_angle_limitations(st)
    if st.double_angle:
        return _double_angle_limitations(st)
    out = [
        "Placa pasante en una columna HSS y apernada al alma de la viga (Manual AISC 16.ª ed., "
        "Parte 10, y Guía de Diseño 24, 2.ª ed.); resistencias según AISC 360-22."
        if st.through else
        tr("Placa simple soldada al apoyo y apernada al alma de la viga, configuración "
           "{configuration} del Manual AISC (16.ª ed.) Parte 10; resistencias según AISC "
           "360-22.", configuration=tr("extendida" if st.extended else "convencional")),
        "Grupo de pernos por centro instantáneo con la excentricidad del Manual; carga "
        "axial según la Parte 12.",
        "Las comprobaciones geométricas del apoyo (viga entre alas, destaje que libra la "
        "viga principal, placa en el alma recta) son condiciones del programa, no "
        "cláusulas de AISC.",
        "El giro requerido usa una viga simplemente apoyada con carga repartida "
        "(θ = R·L²/12EI). El giro disponible se obtiene con el modelo CalculiX.",
        "Modelo CalculiX: placa y viga elastoplásticas (hexaedros), la placa soldada a la "
        "cara del apoyo, la viga hasta el centro del vano con simetría, el ala superior "
        "arriostrada lateralmente por el piso, y cada perno como un cubo elastoplástico a "
        "corte entre la placa y el alma con la ley carga-deformación del Manual Parte 7, "
        "con la resistencia disponible (φ R_ult o R_ult/Ω) y la holgura "
        "horizontal de los agujeros.",
        support_note(st),
    ]
    if st.hss:
        out += _hss_plate_notes(st)
    if st.drift is not None:
        out.append("La revisión de deriva es monotónica: muestra si la conexión alcanza el "
                   "giro, no la degradación por ciclos. No es una conexión precalificada "
                   "AISC 358.")
    return out


def support_note(st) -> str:
    """How the CalculiX model takes the support (real segment or rigid)."""
    if getattr(st, "rigid_support", False):
        return ("El apoyo (columna o viga principal) se modela rígido, como pidió el "
                "usuario: su flexión local, que en la realidad deja girar más a la conexión "
                "y reduce la palanca sobre los pernos y el momento, no se incluye.")
    if st.support_kind == "hss_column":
        return ("La columna HSS entra en el modelo: el tubo un ancho de la HSS (al menos "
                "media viga) arriba y abajo de la conexión, con el espesor de diseño y "
                "esquinas rectas (sin el radio de la esquina), en acero elastoplástico; la "
                "pared cargada recibe las soldaduras de la conexión. El extremo inferior está fijo "
                "y el superior baja lo que acorta la columna con N_c y M_c de cada combinación "
                "(sección plana, interpretación del programa), así que la pared trabaja con "
                "la compresión de la columna. Su deformación plástica se revisa y entra al "
                "veredicto. No incluye otras conexiones en el mismo nudo.")
    segment = {"column_flange": "la columna un peralte de columna arriba y abajo de la "
                                "conexión, con el ala en la cara",
               "column_web": "la columna un peralte de columna arriba y abajo de la "
                             "conexión, con el alma en la cara entre sus alas",
               "girder": "la viga principal un peralte a cada lado de la conexión, con el "
                         "alma en la cara entre sus alas"}.get(st.support_kind, "")
    return tr("El apoyo real entra en el modelo: {segment}, en acero elastoplástico y con "
              "sus extremos empotrados. Su flexión local entra en el giro, la palanca sobre "
              "los pernos y el momento, y su deformación plástica se revisa. No incluye las "
              "cargas propias del apoyo (carga axial de la columna, flexión de la viga "
              "principal) ni otras conexiones en el mismo nudo.", segment=tr(segment))


def _scope(configuration: str) -> str:
    return tr("{scope}, según el Manual AISC (16.ª ed.) Partes 9 y 10; resistencias según "
              "AISC 360-22 con el motor de OpenConex.", scope=tr(SCOPE[configuration]))


SCOPE = {
    "double_angle": "Ángulo doble empernado al alma de la viga y al apoyo",
    "double_angle_hss": "Ángulo doble empernado al alma de la viga y soldado a la cara de una "
                        "columna HSS",
    "single_angle": "Un ángulo empernado al alma de la viga y soldado a la cara de una "
                    "columna HSS",
    "end_plate": "Placa de extremo a corte soldada al alma de la viga y empernada al apoyo",
    "seated": "Asiento no rigidizado (ángulo apernado o soldado al apoyo) con ángulo "
              "superior de estabilidad",
    "stiffened_seat": "Asiento rigidizado soldado al apoyo con ángulo superior de "
                      "estabilidad",
    "bolted_stiffened_seat": "Asiento rigidizado con dos ángulos rigidizadores apernados "
                             "al apoyo y ángulo superior de estabilidad",
    "bent_plate": "Placas dobladas esviadas soldadas al alma de la viga y empernadas al "
                  "apoyo, con el reparto estático de la reacción entre las dos filas de "
                  "pernos",
}


def _end_plate_limitations(st) -> list[str]:
    out = [_scope("end_plate"),
           "Las comprobaciones geométricas del apoyo son condiciones del programa, no "
           "cláusulas de AISC.",
           "El giro requerido usa una viga simplemente apoyada con carga repartida "
           "(θ = R·L²/12EI). El giro disponible se obtiene con el modelo CalculiX.",
           "Modelo CalculiX: placa y viga elastoplásticas (hexaedros), el alma unida a la "
           "placa en todo su largo (las soldaduras se revisan analíticamente), la cara de "
           "la placa apoyada en el apoyo por contacto sin fricción (comprime, no tracciona), "
           "la viga hasta el centro del vano con simetría y el ala superior arriostrada. "
           "Cada perno al apoyo toma la tracción con su rigidez axial E·A_b/agarre (el "
           "efecto palanca sale del contacto) y el corte con un cubo elastoplástico que "
           "sigue la ley carga-deformación del Manual Parte 7.",
           support_note(st),
           "Pernos ajustados sin pretensión: el modelo no incluye pretensión."]
    if st.drift is not None:
        out.append("La revisión de deriva es monotónica y no es una conexión precalificada "
                   "AISC 358.")
    return out


def _double_angle_limitations(st) -> list[str]:
    out = [_scope("double_angle"),
           "Las comprobaciones geométricas del apoyo son condiciones del programa, no "
           "cláusulas de AISC.",
           "El giro requerido usa una viga simplemente apoyada con carga repartida "
           "(θ = R·L²/12EI). El giro disponible se obtiene con el modelo CalculiX.",
           "Modelo CalculiX: ángulos y viga elastoplásticos (hexaedros), las alas de los "
           "ángulos apoyadas en el apoyo por contacto sin fricción, la viga hasta el centro "
           "del vano con simetría y el ala superior arriostrada. Los pernos del alma "
           "trabajan a corte doble con la ley carga-deformación del Manual Parte 7 y la "
           "holgura horizontal de los agujeros; los pernos al apoyo, a corte simple con la "
           "misma ley y a tracción con su rigidez axial.",
           "La tracción de los pernos al apoyo (con el efecto palanca de las alas) entra al "
           "veredicto como cualquier verificación: el Manual diseña esos pernos solo a "
           "corte, pero si el modelo da una tracción que no cumple, la conexión no cumple. "
           "La palanca del perno superior es local a las alas delgadas de los ángulos y casi "
           "no baja con el apoyo real. La rotura del primer perno por tracción también corta "
           "la curva momento-giro.",
           support_note(st),
           "Pernos ajustados sin pretensión: el modelo no incluye pretensión."]
    if st.drift is not None:
        out.append("La revisión de deriva es monotónica y no es una conexión precalificada "
                   "AISC 358.")
    return out


def _welded_angle_limitations(st) -> list[str]:
    """One or two angles welded to an HSS column."""
    out = [_scope("single_angle" if st.single_angle else "double_angle_hss"),
           "Las comprobaciones geométricas del apoyo son condiciones del programa, no "
           "cláusulas de AISC.",
           "El giro requerido usa una viga simplemente apoyada con carga repartida "
           "(θ = R·L²/12EI). El giro disponible se obtiene con el modelo CalculiX.",
           "Solo carga vertical: no hay un procedimiento publicado para la carga axial en "
           "ángulos soldados.",
           "Modelo CalculiX: ángulos y viga elastoplásticos (hexaedros). Resortes rígidos unen "
           "al tubo la línea de cada soldadura; el resto del ala se apoya en la pared por "
           "contacto sin fricción. La fuerza y el par que recibe cada línea, con una "
           "distribución plástica en su largo, se revisan contra la soldadura. Los pernos del alma "
           "siguen la ley carga-deformación del Manual Parte 7 con la holgura horizontal de "
           "los agujeros."]
    if st.corner_weld:
        out.append("Ranura acampanada en las esquinas: garganta de la tabla J2.2 de AISC "
                   "360-22 con radio exterior 2t, según el proceso. La Guía de Diseño 24 "
                   "(ejemplo 5.2) la calcula con la excentricidad hasta los pernos; en el "
                   "modelo, puesta en la esquina recta del tubo, toma además el par de la "
                   "reacción por el ala del apoyo, y suele gobernar.")
    elif not st.single_angle:
        out.append("Filetes en las puntas con la excentricidad del Manual (par por el ala del "
                   "apoyo); los ángulos con sus filetes deben caber en la cara plana, B − 3t.")
    else:
        out.append("Un solo ángulo (Manual, tabla 10-12): la soldadura en L toma la reacción "
                   "con excentricidad en su plano. Los pernos se calculan sin excentricidad "
                   "hasta 3 in del talón, como el Manual.")
    out += [support_note(st),
            "Pernos ajustados sin pretensión: el modelo no incluye pretensión."]
    if st.drift is not None:
        out.append("La revisión de deriva es monotónica y no es una conexión precalificada "
                   "AISC 358.")
    return out


def _hss_plate_notes(st) -> list[str]:
    """What the checks of a plate on an HSS column take from the Manual."""
    axial = ("Con carga axial, la plastificación de la pared (AISC 360-22 §K1, con Q_f de la "
             "compresión y el momento de la columna) entra al veredicto.")
    if st.through:
        return ["Placa pasante: cada cara del tubo toma la mitad de la carga axial y, por la "
                "excentricidad a, un par vertical entre las dos caras. Se revisan los "
                "filetes, la fluencia y la rotura por cortante de la pared en los bordes de "
                "la ranura. Se permite con pared esbelta.", axial,
                "Modelo CalculiX de la placa pasante: las dos caras ranuradas, unidas a la "
                "placa por resortes rígidos en los bordes de la ranura. La fuerza y el par de "
                "cada línea de filetes se revisan con una distribución plástica en su largo."]
    return ["Placa en la cara de una columna HSS (Manual, pág. 10-95 a 10-99): la pared no "
            "puede ser esbelta y la placa debe fluir antes de punzonarla (ec. 10-10).", axial]


def _seat_limitations(st) -> list[str]:
    """Scope of the seats with a CalculiX model."""
    out = [_scope(st.configuration),
           "Las comprobaciones geométricas del apoyo son condiciones del programa, no "
           "cláusulas de AISC.",
           "El giro requerido usa una viga simplemente apoyada con carga repartida "
           "(θ = R·L²/12EI). El giro disponible se obtiene con el modelo CalculiX.",
           "Solo carga vertical: el asiento no toma carga axial.",
           "Modelo CalculiX: asiento, ángulo superior y viga elastoplásticos (hexaedros). "
           "El ala inferior de la viga se apoya en el asiento y el ala superior toca el "
           "ángulo superior por contacto sin fricción; los pernos que atraviesan las alas "
           "son resortes lineales (rigidez a corte de la ley del Manual Parte 7 y axial "
           "E·A_b/agarre) y su fuerza se revisa contra el corte y el aplastamiento. Las "
           "alas verticales se apoyan en el apoyo por contacto; cada perno al apoyo toma la "
           "tracción con su rigidez axial (la palanca sale del contacto) y el corte con un "
           "cubo elastoplástico que sigue la ley del Manual Parte 7. Un asiento soldado se "
           "une al apoyo a lo largo de los dos extremos de su ala vertical, y el ángulo "
           "superior soldado a lo largo del talón de cada ala.",
           "El ángulo superior se modela y se revisa como el resto: su deformación plástica "
           "y la tracción de sus pernos al apoyo entran al veredicto. Se supone de acero "
           "ASTM A36, con los pernos en su gramil usual; los pernos del asiento a la viga, "
           "en el gramil del ala de la viga.",
           "La abolladura y la fluencia local del alma de la viga se revisan solo "
           "analíticamente (J10).",
           support_note(st),
           "Pernos ajustados sin pretensión: el modelo no incluye pretensión."]
    if st.configuration == "stiffened_seat":
        out.append("El rigidizador y la placa de asiento se unen al apoyo en toda su cara "
                   "(sus soldaduras se revisan analíticamente). Con asientos a ambos lados "
                   "del alma de la columna se modela solo este lado.")
    out += _stiffener_notes(st)
    if st.hss is not None:
        out += _hss_notes(st)
    if st.drift is not None:
        out.append("La revisión de deriva es monotónica y no es una conexión precalificada "
                   "AISC 358.")
    return out


def _stiffener_notes(st) -> list[str]:
    """What the analytic checks of a stiffened seat take from the Manual."""
    out = []
    if st.angle_stiffener:
        out.append("Ángulos rigidizadores según la tabla 10-7 del Manual: la excentricidad "
                   "0.8 W sobre sus pernos solo se considera en el alma de la columna "
                   "(Caso II de la Parte 7, con palanca), como indica el Manual.")
    if st.seat and st.support_kind == "column_web" and st.configuration != "seated":
        out.append("Punzonado del alma de la columna con el criterio simplificado del "
                   "Manual (Sputo y Ellifritt, 1991); fuera de su rango la verificación no "
                   "cumple y se necesita un análisis detallado.")
    return out


def _hss_notes(st) -> list[str]:
    """What the checks of a seat on an HSS column take from the Manual and what the
    program adds."""
    out = ["Asiento soldado a la cara de una columna HSS rectangular (Manual AISC 16.ª ed., "
           "pág. 10-97). La cara plana útil se toma como B − 3t (AISC 360-22 §B4.1b) y el "
           "asiento con sus soldaduras debe caber en ella."]
    if st.configuration == "seated":
        out.append("Rotura por cortante de la pared en las dos soldaduras del ángulo, con "
                   "dos planos por cordón (ec. 10-5 del Manual).")
    else:
        out.append("Resistencia de la pared con los valores de la tabla 10-15 del Manual, "
                   "sin interpolar (largo redondeado hacia abajo y, entre dos anchos B, el "
                   "menor); fuera de la tabla no cumple. Interpretación del programa: la "
                   "escala por F_y/50 ksi y la reducción Q_f de AISC 360-22 §K1.3 con la "
                   "compresión y el momento de la columna de cada combinación. Con una "
                   "pared más delgada que 3.09 D/F_u la soldadura se reduce en proporción.")
    return out


def _analytic_limitations(st) -> list[str]:
    """Scope of the configurations without a CalculiX model yet."""
    out = [_scope(st.configuration),
           "Cálculo analítico: el modelo CalculiX y la curva momento-giro de esta "
           "configuración llegarán en una versión posterior, así que el giro disponible no "
           "se calcula.",
           "Las comprobaciones geométricas del apoyo son condiciones del programa, no "
           "cláusulas de AISC.",
           "El giro requerido usa una viga simplemente apoyada con carga repartida "
           "(θ = R·L²/12EI)."]
    if st.seat:
        out.append("Solo carga vertical: el asiento no toma carga axial.")
    out += _stiffener_notes(st)
    if st.hss:
        out += _hss_notes(st)
    if st.bent_plate:
        out.append("Solo carga vertical. El reparto entre las placas es una hipótesis "
                   "estática (Manual, ejemplo II.A-10), no un análisis de rigidez, y cada "
                   "placa se revisa como una placa recta equivalente.")
    if st.drift is not None:
        out.append("La revisión de deriva es monotónica y no es una conexión precalificada "
                   "AISC 358.")
    return out
