# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of beam and column splices.

The recommendations say what to change for every check that does not pass; they are
qualitative, so solve again after each change. The installation requirements are what
the construction must ensure for the assumptions of the analysis to hold. All texts
are the program's own words, not text of AISC.
"""

from __future__ import annotations

from typing import Any

from openconex.connections.splice.splice import BeamSplice, ColumnSplice
from openconex.connections.splice.welded import WeldedBeamSplice, WeldedColumnSplice
from openconex.core.checks import CheckResult

from openfemconex.i18n import tr
from openfemconex.splice_end_plate import EndPlateSplice

Splice = BeamSplice | ColumnSplice | WeldedBeamSplice | WeldedColumnSplice | EndPlateSplice

__all__ = ["ADVICE", "installation_notes", "limitations", "recommendations"]

# check id prefix -> what to change (first match wins)
ADVICE: list[tuple[str, str]] = [
    ("splice.flange_weld_min_size", "Aumente el tamaño del filete al mínimo de la Tabla J2.4."),
    ("splice.lower_flange_weld_min_size",
     "Aumente el tamaño del filete al mínimo de la Tabla J2.4."),
    ("splice.flange_weld_max_size", "Reduzca el filete o aumente el espesor de la cubreplaca."),
    ("splice.lower_flange_weld_max_size",
     "Reduzca el filete o aumente el espesor de la cubreplaca."),
    ("splice.flange_weld_length_vs_width",
     "Alargue las soldaduras longitudinales hasta el ancho de la cubreplaca o agregue la "
     "soldadura transversal en su extremo."),
    ("splice.lower_flange_weld_length_vs_width",
     "Alargue las soldaduras longitudinales hasta el ancho de la cubreplaca o agregue la "
     "soldadura transversal en su extremo."),
    ("splice.flange_weld_base_metal",
     "Alargue las soldaduras o use una cubreplaca más gruesa: el metal base se rompe por "
     "corte a lo largo del filete."),
    ("splice.lower_flange_weld_base_metal",
     "Alargue las soldaduras o use una cubreplaca más gruesa."),
    ("splice.flange_weld", "Alargue las soldaduras, aumente el filete o agregue la soldadura "
                           "transversal en el extremo de la cubreplaca."),
    ("splice.lower_flange_weld", "Alargue las soldaduras a la columna inferior, aumente el "
                                 "filete o agregue la soldadura transversal."),
    ("splice.access_hole", "Agrande los agujeros de acceso de la soldadura a los mínimos de "
                           "§J1.6."),
    ("splice.cjp_flange", "La soldadura CJP desarrolla el ala: si no alcanza, el perfil no "
                          "resiste la fuerza; use un perfil mayor o ubique el empalme donde "
                          "el momento sea menor."),
    ("splice.cjp_web_shear", "Use un perfil de alma más gruesa o agujeros de acceso más bajos."),
    ("splice.flange_pjp_min_throat",
     "Aumente la garganta efectiva de las alas al mínimo de la Tabla J2.3."),
    ("splice.web_pjp_min_throat",
     "Aumente la garganta efectiva del alma al mínimo de la Tabla J2.3."),
    ("splice.flange_pjp", "Aumente la garganta efectiva de las alas o cambie a CJP; con "
                          "tracciones altas considere cubreplacas."),
    ("splice.web_pjp", "Aumente la garganta del alma o agregue cubreplacas de alma pernadas."),
    ("splice.flange_min_spacing",
     "Aumente el paso entre filas o el gramil de las alas a por lo menos 2⅔ d (mejor 3 d)."),
    ("splice.flange_min_edge",
     "Aumente las distancias al borde de las cubreplacas de ala y al extremo del miembro, o "
     "ajuste el gramil para dejar el borde de la Tabla J3.4 en la placa y en el ala."),
    ("splice.web_min_spacing",
     "Aumente el paso de los pernos del alma a por lo menos 2⅔ d (mejor 3 d)."),
    ("splice.web_min_edge",
     "Aumente la altura de las cubreplacas del alma o las distancias a sus extremos."),
    ("splice.flange_max", "Reduzca el paso o las distancias al borde de las cubreplacas de ala "
                          "al máximo de §J3.5."),
    ("splice.web_max", "Reduzca el paso o las distancias al borde de las cubreplacas del alma "
                       "al máximo de §J3.5."),
    ("splice.flange_bolts",
     "Agregue filas de pernos en las alas, use pernos de mayor diámetro o grado, o "
     "cubreplacas interiores (pernos a doble corte)."),
    ("splice.upper_flange_bolts",
     "Agregue filas de pernos en las alas, use pernos de mayor diámetro o rellenos "
     "desarrollados (§J5.2) para evitar la reducción por rellenos."),
    ("splice.lower_flange_bolts",
     "Agregue filas de pernos en las alas o use pernos de mayor diámetro."),
    ("splice.flange_plate_tension",
     "Aumente el ancho o el espesor de las cubreplacas de ala."),
    ("splice.flange_plate_compression",
     "Aumente el espesor de las cubreplacas de ala o reduzca la distancia libre entre los "
     "pernos más cercanos a la separación."),
    ("splice.inner_plate", "Aumente el ancho o el espesor de las cubreplacas interiores."),
    ("splice.flange_plate", "Aumente el ancho o el espesor de las cubreplacas de ala, o la "
                            "distancia de los pernos a su extremo."),
    ("splice.beam_flange_block_shear",
     "Aumente el número de filas o el paso de los pernos de ala, o la distancia al extremo "
     "de la viga."),
    ("splice.upper_flange_block_shear",
     "Aumente el número de filas o el paso de los pernos de ala."),
    ("splice.lower_flange_block_shear",
     "Aumente el número de filas o el paso de los pernos de ala."),
    ("splice.beam_flexural_rupture",
     "Ubique el empalme en una zona de menor momento o use pernos de menor diámetro: los "
     "agujeros reducen el ala traccionada (§F13.1)."),
    ("splice.web_bolts",
     "Agregue pernos o una segunda línea de pernos en el alma, o use pernos de mayor "
     "diámetro: el grupo es excéntrico."),
    ("splice.web_plate_fit",
     "Reduzca la altura de las cubreplacas del alma para que quepan entre los filetes del "
     "perfil."),
    ("splice.web_plate", "Aumente la altura o el espesor de las cubreplacas del alma."),
    ("splice.column_flange_bearing",
     "Use columnas cuyas alas se superpongan, o una placa de apoyo entre ellas; si no, "
     "diseñe sin extremos fresados (las cubreplacas llevan la compresión)."),
    ("splice.column_web_bearing",
     "Revise la superposición de las almas o agregue una placa de apoyo."),
    ("moment.end_plate_yielding",
     "Aumente el espesor de las placas de extremo, acerque las filas de pernos a las alas "
     "(p_f) o pase a una disposición extendida o rigidizada."),
    ("moment.end_plate_bolt_rupture",
     "Use pernos de mayor diámetro o grado (A490), una disposición con más filas (8ES) o "
     "placas más gruesas para reducir la acción de palanca."),
    ("moment.end_plate_shear",
     "Aumente el ancho o el espesor de las placas de extremo."),
    ("moment.end_plate_bolt_shear",
     "Use pernos de mayor diámetro o agregue filas: el cortante lo toman los pernos del ala "
     "comprimida."),
    ("moment.end_plate_web_weld",
     "Aumente el filete de la soldadura del alma a la placa o use CJP."),
    ("moment.end_plate_flange_weld",
     "Aumente el filete de las alas a la placa o use CJP."),
    ("detail.bolt_flange_clearance",
     "Aleje las filas de pernos de las alas de la viga (p_f) para dejar espacio a la llave."),
    ("detail.bolt", "Ajuste el gramil, p_f, la extensión o el ancho de las placas a las "
                    "distancias mínimas de §J3.3 y §J3.4."),
    ("splice.filler_thickness",
     "Use rellenos extendidos y desarrollados (§J5.2) o una placa de apoyo entre columnas "
     "de peralte muy distinto."),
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


def _weld_notes(data: dict[str, Any], splice: Splice) -> list[str]:
    notes = ["Soldaduras con un procedimiento calificado (WPS) según AWS D1.1, electrodo de "
             "los datos y soldadores calificados; inspección visual de todas las soldaduras."]
    if isinstance(splice, WeldedBeamSplice) and splice.joint == "cjp" or \
            isinstance(splice, WeldedColumnSplice) and splice.joint == "cjp":
        notes.append("Soldaduras CJP con respaldo o resanado de raíz, inspeccionadas por "
                     "ultrasonido; precalentamiento según el espesor (AWS D1.1).")
    if isinstance(splice, WeldedBeamSplice) and splice.joint == "cjp":
        notes.append("Agujeros de acceso con las dimensiones de los datos, cortados lisos "
                     "y sin entallas (§J1.6); en perfiles de alas de más de 2 in, aplique "
                     "además §J1.5 (tenacidad y agujeros esmerilados).")
    if isinstance(splice, WeldedColumnSplice) and splice.joint == "pjp":
        notes.append("Garganta efectiva de las PJP según la Tabla J2.1 para el proceso y el "
                     "bisel elegidos; el bisel se prepara en la columna superior.")
    if isinstance(splice, WeldedColumnSplice) and splice.joint == "butt_plate":
        notes.append("Placa de tope plana, con las caras de apoyo fresadas o planas dentro de "
                     "las tolerancias de §M2.6; cada columna soldada a ella con filete todo "
                     "alrededor del tamaño de los datos (alas por fuera y por dentro, puntas "
                     "y alma a ambos lados).")
        if splice.butt.stiffeners is not None:
            notes.append("Atiezadores sobre la columna de menor peralte, alineados con los "
                         "datos, con los recortes de esquina (clips) para no cruzar los "
                         "filetes de la columna; soldados a la placa y al ala con los "
                         "filetes de los datos o con CJP cuando quedan vacíos.")
    if isinstance(splice, WeldedColumnSplice) and splice.joint == "shop_welded" or \
            isinstance(splice, WeldedBeamSplice) and splice.joint == "plates":
        notes.append("Cubreplacas soldadas con el filete, la longitud y, si corresponde, la "
                     "soldadura transversal de los datos; no suelde la cubreplaca a lo "
                     "largo de la separación entre los miembros.")
    return notes


def installation_notes(data: dict[str, Any], splice: Splice) -> list[str]:
    """What the construction must ensure for the analysis to be valid."""
    notes = _end_plate_notes(splice) if isinstance(splice, EndPlateSplice) \
        else _notes(data, splice)
    if (data.get("seismic") or {}).get("system"):
        notes += _seismic_notes(data, splice)
    return notes


def _end_plate_notes(splice: EndPlateSplice) -> list[str]:
    ep = splice.end_plate
    notes = [
        "Placas de extremo soldadas a la viga en taller (alas CJP o con el filete de los "
        "datos, alma con el filete de los datos), planas y a escuadra: las dos placas deben "
        "apoyar en toda su superficie, sin separación (AISC Guía de Diseño 16).",
        tr("Pernos {how} en agujeros estándar; en cargas cíclicas, de fatiga o sísmicas, "
           "pretensados.", how=tr("ajustados al contacto firme (snug-tight)" if ep.snug_tight
                                  else "pretensados según la Tabla J3.1 con un método "
                                  "aprobado")),
        "Soldaduras con un procedimiento calificado (WPS) según AWS D1.1 y soldadores "
        "calificados; precaliente según el espesor de la placa.",
    ]
    return notes


def _seismic_notes(data: dict[str, Any], splice: Splice) -> list[str]:
    """AISC 341-22 requirements on the construction of a seismic splice."""
    welded = isinstance(splice, (WeldedBeamSplice, WeldedColumnSplice))
    out = []
    if not (isinstance(splice, WeldedBeamSplice) and splice.joint == "cjp" or
            isinstance(splice, WeldedColumnSplice) and splice.joint != "shop_welded"):
        out.append("Sistema sismorresistente (AISC 341-22 §D2.2): pernos de alta "
                   "resistencia pretensados, en agujeros estándar (o de ranura corta "
                   "perpendicular a la fuerza), con las superficies de contacto preparadas "
                   "como Clase A o mejor; no combine pernos y soldaduras en una misma "
                   "superficie de falla.")
    if welded:
        out.append("Soldaduras de demanda crítica (AISC 341-22 §A3.4 y §I2.3): metal de "
                   "aporte con tenacidad especificada, inspección y ensayos no destructivos "
                   "según el Capítulo J de AISC 341; retire las platinas de respaldo y de "
                   "derrame donde AISC 341 lo pide.")
    if isinstance(splice, (ColumnSplice, WeldedColumnSplice)):
        out.append("Empalme de columna (AISC 341-22 §D2.5a): a 4 ft (1.2 m) o más de las "
                   "conexiones viga-columna; si la altura libre es menor que 8 ft (2.4 m), "
                   "a la mitad de ella.")
    else:
        out.append("Empalme de viga de un pórtico especial: fuera de la zona protegida "
                   "(AISC 341-22 §D1.3 y §E3.5c); no suelde ni fije accesorios dentro de "
                   "ella.")
    return out


def _notes(data: dict[str, Any], splice: Splice) -> list[str]:
    welded = isinstance(splice, (WeldedBeamSplice, WeldedColumnSplice))
    if isinstance(splice, WeldedBeamSplice) and splice.joint == "cjp" or \
            isinstance(splice, WeldedColumnSplice) and splice.joint != "shop_welded":
        notes = _weld_notes(data, splice)
        if isinstance(splice, WeldedColumnSplice):
            notes += _column_notes(splice, bolts=False)
        return notes
    notes = [
        "Agujeros estándar en cubreplacas y miembros, taladrados o punzonados según AISC "
        "360-22 §M2.5; arme las cubreplacas con pasadores antes de colocar los pernos.",
        "Pernos ajustados al menos hasta el contacto firme (snug-tight); preténselos con un "
        "método aprobado si la conexión lleva cargas cíclicas, de fatiga o sísmicas.",
    ]
    if welded:
        notes += _weld_notes(data, splice)
    if isinstance(splice, (BeamSplice, WeldedBeamSplice)):
        notes.append(
            "Deje entre los extremos de las vigas la separación de los datos: el cálculo "
            "supone que las alas no se tocan y que la compresión pasa por las cubreplacas.")
        if isinstance(splice, BeamSplice) and splice.flange.inner:
            notes.append("Cubreplacas interiores a ambos lados del alma, bajo el ala "
                         "superior y sobre la inferior, con los mismos pernos que las "
                         "exteriores.")
        return notes
    return notes + _column_notes(splice, bolts=True)


def _column_notes(splice, bolts: bool) -> list[str]:
    notes = []
    if splice.finished_ends:
        notes.append(
            "Extremos de las columnas fresados o cortados a escuadra para apoyo por contacto "
            "(§M2.6), con el contacto firme que pide la Tabla 14-2 del Manual; calce las "
            "holguras con lainas de acero si se exceden las tolerancias.")
    else:
        notes.append("Extremos sin fresar: mantenga la separación de los datos; las "
                     "cubreplacas llevan toda la compresión.")
    if bolts and splice.filler > 0.5:
        notes.append(
            tr("Rellenos de {t} mm en las alas de la columna de menor peralte",
               t=f"{splice.filler:.1f}")
            + (tr(", extendidos más allá de la cubreplaca y conectados con pernos "
                  "adicionales para desarrollarlos (§J5.2).")
               if splice.filler_developed else "."))
    notes.append("Coloque el empalme a una altura cómoda para el montaje (habitualmente "
                 "1.2 m sobre el piso terminado) y prevea los elementos de izaje y "
                 "estabilidad durante el montaje (Manual, Parte 14).")
    return notes


def limitations(data: dict[str, Any], splice: Splice) -> list[str]:
    """Scope and limitations of the report."""
    welded = isinstance(splice, (WeldedBeamSplice, WeldedColumnSplice))
    if isinstance(splice, EndPlateSplice):
        return _end_plate_limitations(data)
    out = [
        tr("{kind}; verificaciones de AISC 360-22 y del Manual AISC 16.ª ed. (Partes 7, 8, "
           "11 y 14) con el motor de OpenConex.",
           kind=tr("Empalme soldado" if welded else "Empalme pernado con cubreplacas")),
        tr("Las alas toman el momento como un par de fuerzas y su parte de la carga axial "
           "(proporcional al área); el alma toma el cortante")
        + tr(" con su soldadura." if not has_web_plates(splice) else
             " y su parte de la axial con un grupo excéntrico de pernos (centro instantáneo "
             "de rotación)."),
        tr("Placa de tope: el ala de la columna menor carga la placa como una franja en "
         "voladizo sobre el desfase hasta el ala de la mayor (interpretación del programa; "
         "con atiezadores, la franja entre ellos trabaja por líneas de fluencia, nunca por "
         "debajo del voladizo), y los atiezadores siguen las reglas de la Guía de Diseño "
         "39 con el ala de la columna como miembro."
         if isinstance(splice, WeldedColumnSplice) and splice.joint == "butt_plate" else
         "No incluye placas de apoyo entre columnas.")
        + ("" if (data.get("seismic") or {}).get("system") else
           tr(" Sin diseño sísmico: AISC 341-22 se activa en la página Diseño sísmico.")),
    ]
    if (data.get("seismic") or {}).get("system"):
        out.append("AISC 341-22: combinaciones de capacidad de §D2.5b, §D2.5c y §E3.6g (o la "
                   "resistencia esperada de la viga) con el motor analítico; ubicación del "
                   "empalme, soldaduras PJP al 200 % y CJP en pórticos especiales. Las "
                   "combinaciones con la carga sísmica amplificada son las del proyecto. No "
                   "se verifican los empalmes de columnas que no son del sistema "
                   "sismorresistente (§D2.5c para ellas) ni los arriostramientos.")
    if welded:
        out.append("Modelo CalculiX: las soldaduras son resortes rígidos entre los nodos "
                   "que unen (sin su propio material ni tensiones residuales); en las PJP, "
                   "la parte no soldada de los extremos apoya por contacto sin fricción; el "
                   "acero de los miembros es elástico a partir de d/4 más allá de las "
                   "cubreplacas o de la línea del empalme.")
    else:
        out.append("Modelo CalculiX: los pernos siguen la ley de la Parte 7 del Manual con "
                   "su resistencia de diseño y apoyan sin holgura; los rellenos no se "
                   "modelan (reducen la resistencia de los pernos, §J5.2); los extremos "
                   "fresados apoyan sin fricción; el acero de los miembros es elástico a "
                   "partir de d/4 más allá de las cubreplacas.")
    if (data.get("member") or "beam") == "beam" or data.get("curve"):
        out.append("Curva momento-giro: momento puro con los pernos a su resistencia "
                   "nominal; es el comportamiento del empalme, no su resistencia de diseño, "
                   "y no incluye el pandeo local de los miembros.")
    if welded:
        out.append("Las soldaduras CJP se verifican por el metal base (Tabla J2.5); no se "
                   "verifican la tenacidad del metal de aporte ni los requisitos de §J1.5 "
                   "para secciones pesadas, que van en las notas de instalación.")
    if isinstance(splice, (ColumnSplice, WeldedColumnSplice)):
        out.append("El cortante y el momento del eje débil se reparten por mitades entre las "
                   "dos alas (método elástico en los pernos, tensión de pico en cubreplacas y "
                   "soldaduras); sin cubreplacas ni soldadura de alma, el cortante del eje "
                   "fuerte no se verifica.")
        if not splice.finished_ends:
            out.append("Sin extremos fresados, la flexión se reparte como en las vigas y "
                       "las cubreplacas se revisan en compresión con K = 0.65.")
    return out


def has_web_plates(splice: Splice) -> bool:
    return getattr(splice, "web", None) is not None


def _end_plate_limitations(data: dict[str, Any]) -> list[str]:
    out = [
        "Empalme de viga con placas de extremo pernadas: AISC Guía de Diseño 16 con el motor "
        "de placa de extremo de OpenConex (fluencia de la placa por líneas de fluencia, "
        "rotura de pernos con y sin palanca, corte de la extensión, pernos de la zona "
        "comprimida, soldaduras) y AISC 360-22. La placa opuesta ocupa el lugar del ala de "
        "la columna: no hay estados límite de la columna.",
        "La carga axial se convierte en un momento equivalente (Guía de Diseño 16, §2.5.3); "
        "el cortante lo toman los pernos del lado comprimido.",
        "Modelo CalculiX: media unión por simetría; la placa apoya sin fricción sobre el "
        "plano de contacto entre las dos placas y cada perno es un resorte de la mitad de "
        "su longitud de agarre. Sin curva momento-giro para este tipo.",
    ]
    if (data.get("seismic") or {}).get("system"):
        out.append("AISC 341-22: combinaciones de capacidad y zona protegida como en los "
                   "demás empalmes de viga; un empalme con placas de extremo en un pórtico "
                   "especial debe además seguir AISC 358 si cae en una zona de "
                   "comportamiento inelástico, lo que el programa no verifica.")
    return out
