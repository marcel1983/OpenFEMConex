# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations, installation requirements and scope of the welded and flange-plated
moment connections (CJP flanges, WUF-W, RBS, welded and bolted flange plates).

Same rules as :mod:`openfemconex.end_plate_advice`: qualitative advice for each failing
check, in the program's own words (no text of AISC or AWS).
"""

from __future__ import annotations

from typing import Any

from openconex.connections.moment.fr_moment import ColumnFace, FlangeDetail, MomentConnection
from openconex.core.checks import CheckResult

from openfemconex import end_plate_advice, wm_fem

__all__ = ["ADVICE", "installation_notes", "limitations", "recommendations"]

ADVICE: list[tuple[str, str]] = [
    ("moment.access_hole",
     "Agrande el agujero de acceso hasta la geometría mínima (largo, alto y radio) y "
     "detállelo en los planos de taller."),
    ("moment.web_weld_",
     "Ajuste el filete de la placa del alma: al menos el mínimo de la Tabla J2.4 para la "
     "pieza más delgada."),
    ("moment.top_plate_weld_to_beam_max", "Reduzca el filete a lo largo del borde de la placa "
     "o del ala (máximo t − 1/16 in) o use una placa más gruesa."),
    ("moment.bottom_plate_weld_to_beam_max", "Reduzca el filete a lo largo del borde de la "
     "placa o del ala (máximo t − 1/16 in) o use una placa más gruesa."),
    ("moment.top_plate_weld", "Aumente el filete o el largo de la soldadura de la placa "
     "superior, o agregue la soldadura transversal en su extremo."),
    ("moment.bottom_plate_weld", "Aumente el filete o el largo de la soldadura de la placa "
     "inferior."),
    ("moment.flange_plate_weld", "Aumente el filete de la placa de ala a la columna o use "
     "penetración completa."),
    ("moment.flange_plate_compression", "Use una placa de ala más gruesa o acorte su largo "
     "libre (primer perno o soldadura más cerca de la columna)."),
    ("moment.flange_plate", "Aumente el espesor o el ancho de las placas de ala."),
    ("moment.flange_bolts", "Agregue pernos de ala (más filas) o use pernos de mayor "
     "diámetro o grado."),
    ("moment.beam_flange", "El ala de la viga no alcanza: aleje o agregue pernos, o use una "
     "viga con ala más gruesa."),
    ("moment.beam_flexural_rupture", "Reduzca los agujeros en el ala de la viga (pernos de "
     "menor diámetro) o use una viga mayor."),
    ("moment.weld_base_metal", "La placa o el ala son delgadas para ese filete: reduzca la "
     "soldadura o aumente el espesor."),
    ("moment.web_bolts", "Agregue pernos a la placa del alma o use pernos de mayor diámetro."),
    ("moment.web_plate", "Use una placa del alma más gruesa o más larga."),
    ("moment.web_support_rupture", "El apoyo de la placa del alma es delgado: reparta la "
     "soldadura en más largo."),
    ("moment.web_connection", "Ajuste las placas de conexión al alma de la columna a los "
     "mínimos de la Guía de Diseño 13 (espesor, extensión y soldaduras)."),
    ("seismic.rbs", "Ajuste a, b y c de la sección reducida a sus límites o aumente el corte "
     "c para bajar el momento en la cara de la columna."),
    ("seismic.wuf_w", "Engruese la placa del alma (al menos t_w de la viga) o su soldadura a "
     "la columna."),
    ("seismic.bfp_flange_plate_weld", "Suelde las placas de ala a la columna con penetración "
     "completa: deje vacío el filete a la columna. La conexión BFP no está precalificada con "
     "filetes."),
    ("seismic.bfp", "Ajuste las placas y pernos de ala a los límites de la conexión BFP "
     "(diámetro máximo, espesor, largo) y vuelva a resolver."),
]


def recommendations(checks: list[CheckResult]) -> list[tuple[str, list[str]]]:
    """Like ``end_plate_advice.recommendations``, with the advice of these connections
    first."""
    return end_plate_advice.recommendations(checks, ADVICE)


def installation_notes(data: dict[str, Any], mc: MomentConnection) -> list[str]:
    notes: list[str] = []
    if mc.detail is FlangeDetail.WELDED_FLANGE:
        notes += [
            "Soldaduras de penetración completa de las alas de la viga a la columna con "
            "inspección por ultrasonido. En conexiones sísmicas son de demanda crítica: "
            "retire el respaldo inferior, repase la raíz y agregue el filete de refuerzo; "
            "el respaldo superior puede quedar con un filete a la columna.",
            "Agujeros de acceso con la geometría de los datos, sin muescas y con las "
            "superficies cortadas lisas (esmeriladas en perfiles pesados).",
        ]
        conn = (data.get("seismic") or {}).get("connection")
        if conn == "wuf_w":
            notes.append("WUF-W: el alma de la viga se suelda a la columna con penetración "
                         "completa de agujero a agujero y la placa simple sirve de respaldo y "
                         "se suelda a la columna y al alma; el agujero de acceso sigue la "
                         "geometría especial de AWS D1.8 (no la verifica el programa).")
        if conn == "rbs":
            notes.append("RBS: corte de las alas en arco con la geometría a, b, c de los "
                         "datos, superficies esmeriladas y sin muescas; la sección reducida "
                         "es zona protegida.")
    elif mc.detail is FlangeDetail.WELDED_FLANGE_PLATE:
        notes.append("Placas de ala soldadas a la columna en taller o en obra con los "
                     "filetes de los datos; la placa superior se coloca antes de montar la "
                     "viga y la inferior sirve de asiento de montaje.")
    elif mc.detail is FlangeDetail.BOLTED_FLANGE_PLATE:
        if any(p is not None and p.weld_to_column <= 0 for p in (mc.top, mc.bottom)):
            notes.append("Placas de ala soldadas a la columna con penetración completa e "
                         "inspección por ultrasonido. En la conexión sísmica (BFP) son de "
                         "demanda crítica: retire el respaldo, si lo hay, repele la raíz "
                         "hasta metal sano y ciérrela con soldadura.")
        notes.append("Placas de ala soldadas a la columna en taller; pernos de ala "
                     "pretensados (conexión de deslizamiento crítico o de aplastamiento según "
                     "el diseño), con agujeros estándar en el ala de la viga.")
    notes.append("Placa del alma soldada a la columna con los filetes de los datos; pernos "
                 "del alma apretados antes de soldar las alas.")
    if mc.continuity_plate:
        notes.append("Placas de continuidad a la altura de las alas de la viga, con los "
                     "recortes de esquina indicados, soldadas a las alas de la columna como "
                     "en los datos.")
    if mc.doubler_plate:
        notes.append("Placa doble del alma ajustada contra el alma de la columna y soldada "
                     "a las alas en toda la altura de la zona de panel.")
    if data.get("seismic"):
        notes.append("Conexión sísmica precalificada (AISC 358-22): respete sus límites de "
                     "perfiles y detalles, use soldaduras de demanda crítica con su "
                     "inspección y no perfore ni suelde elementos en la zona protegida.")
    return notes


def limitations(data: dict[str, Any], mc: MomentConnection) -> list[str]:
    out = []
    if mc.support is ColumnFace.WEB:
        out.append("Viga al alma de la columna (eje débil) según la Guía de Diseño 13, "
                   "Apéndice D: no se verifican la zona de panel ni los rigidizadores.")
    else:
        out.append("Viga al ala de la columna (eje fuerte).")
    out += [
        "Fuerza de ala P_f = M/d_m (Manual Parte 12) más la mitad de la carga axial de la "
        "viga en cada ala; el cortante lo toma la placa del alma.",
        "Las soldaduras de penetración completa con metal de aporte compatible desarrollan "
        "el ala o la placa y no se verifican por resistencia.",
    ]
    if wm_fem.has_fem(mc) and mc.support is ColumnFace.WEB \
            and mc.detail is not FlangeDetail.WELDED_FLANGE:
        out.append("Modelo CalculiX de sólidos: placas de ala soldadas a las caras interiores "
                   "de las alas de la columna hasta sus puntas (no al alma) y unidas a la viga "
                   "con filetes o con pernos de la Parte 7; la fuerza de las soldaduras de las "
                   "placas es la resultante del FEM repartida en su largo.")
    elif wm_fem.has_fem(mc) and mc.support is ColumnFace.WEB:
        out.append("Modelo CalculiX de sólidos: placas de conexión soldadas a las caras "
                   "interiores de las alas de la columna hasta sus puntas (no al alma), alas "
                   "de la viga con CJP a las placas como nodos compartidos; la fuerza de las "
                   "soldaduras de las placas es la resultante del FEM repartida en su largo.")
    elif wm_fem.has_fem(mc) and mc.detail is not FlangeDetail.WELDED_FLANGE:
        out.append("Modelo CalculiX de sólidos: placas de ala con sus filetes a la columna, o "
                   "con nodos compartidos si la soldadura es de penetración completa, unidas a "
                   "la viga con filetes o con pernos de la Parte 7, viga separada de "
                   "la cara; la fuerza de cada filete de las placas es la resultante del "
                   "FEM repartida en todo su largo. La curva momento-rotación no lleva "
                   "pretensión.")
    elif wm_fem.has_fem(mc):
        out.append("Modelo CalculiX de sólidos: soldaduras CJP como nodos compartidos con la "
                   "cara de la columna, agujeros de acceso recortados, pernos del alma con la "
                   "rigidez de la Parte 7; la curva momento-rotación no lleva pretensión.")
    else:
        out.append("Este tipo todavía no tiene modelo CalculiX ni curva momento-rotación: el "
                   "reporte es analítico.")
    if data.get("seismic"):
        out.append("El diseño sísmico revisa la conexión precalificada para el momento "
                   "probable de la viga; no reemplaza la revisión del pórtico.")
        if wm_fem.seismic_applies(mc):
            out.append("Ensayo de deriva de AISC 341 con CalculiX: empuje monótono del "
                       "voladizo hasta el punto de inflexión, sin ciclos ni fractura; no "
                       "reemplaza los ensayos que respaldan la precalificación.")
    return out
