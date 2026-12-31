# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations and calculation report of a free joint."""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from typing import Any

from openconex.units import Kind, UnitSystem

from openfemconex import free_joint_checks as checks
from openfemconex import free_joint_project as fj
from openfemconex import free_joint_seismic as seismic
from openfemconex.free_joint import Cross, FreeJoint, Resolved, Shape, Slot, resolve
from openfemconex.free_joint.buckling import STOCKY
from openfemconex.free_joint.concrete import Block
from openfemconex.free_joint.shapes import family_of, own_sizes
from openfemconex.i18n import tr
from openfemconex.verdict import summary_row, worst

__all__ = ["advice_for", "installation_notes", "limitations", "report_blocks", "report_docx",
           "report_html", "without_formula"]

ADVICE = {
    "fem_converged": "El modelo no alcanzó toda la carga: la unión no la resiste o una pieza queda "
                     "suelta. Mire la deformada, refuerce lo que más se deforma y revise que cada "
                     "barra tenga sujetas las direcciones en que no trae fuerza.",
    "buckling": "La carga pasa de la crítica elástica: aumente el espesor de la pieza que se "
                "pandea, acorte su parte libre o póngale un rigidizador en el borde.",
    "strain": "Aumente el espesor de la pieza, agregue rigidizadores donde se concentra la "
              "deformación plástica o reparta la fuerza en más longitud de soldadura o más pernos. "
              "Si es de una barra, use un perfil de alma o alas más gruesas o placas de refuerzo.",
    "dent": "Use un tubo de pared más gruesa, ensanche la pieza que llega hasta cerca de las "
            "esquinas, o reparta la fuerza con una placa en la cara o una placa pasante.",
    "wall_yield": "Use un tubo de pared más gruesa o ensanche lo que llega a él: la resistencia "
                  "crece con el cuadrado del espesor y con el ancho de la pieza.",
    "wall_punching": "Use un tubo de pared más gruesa o una rama de mayor diámetro.",
    "prying": "Use ángulos más gruesos, acerque los pernos a la otra ala o agregue pernos.",
    "bolt_shear": "Agregue pernos, aumente su diámetro o use un grado mayor o la rosca fuera del "
                  "plano de corte (X).",
    "bolt_tension": "Aumente el diámetro o el grado, agregue pernos o acérquelos a la pieza que "
                    "tira. Una placa más gruesa reduce el efecto de palanca.",
    "bolt_combined": "Agregue pernos o aumente su diámetro: llevan tracción y cortante a la vez. "
                     "Los de la zona comprimida pueden tomar más cortante.",
    "bolt_slip": "El grupo llegó a su resistencia: agregue pernos o aumente su diámetro, o el "
                 "espesor de la pieza si limita el aplastamiento.",
    "bearing": "Aumente el espesor de la pieza en el agujero, el diámetro o el número de pernos.",
    "tearout": "Aumente la distancia del perno al borde o al agujero siguiente en la dirección de "
               "la fuerza, o el espesor de la pieza.",
    "weld_stretch": "El filete llegó a su resistencia en una parte de su largo: aumente su cateto "
                    "o su largo, o rigidice la pieza que lo recibe para que la fuerza se reparta.",
    "weld_min_size": "Use al menos el cateto mínimo de la Tabla J2.4.",
    "weld_max_size": "Reduzca el cateto o aumente el espesor de la pieza que se suelda por su "
                     "borde.",
    "weld_min_length": "Alargue el filete hasta cuatro veces su cateto, o reduzca el cateto.",
    "weld_throat": "Use al menos la garganta efectiva mínima de la Tabla J2.3.",
    "weld": "Aumente el cateto (o la garganta) o el largo de la soldadura, suelde por los dos "
            "lados o rigidice la pieza que la recibe.",
    "block_shear": "Aumente las distancias al borde, la separación entre pernos, su número en la "
                   "dirección de la fuerza o el espesor de la pieza.",
    "net_tension": "Aumente el ancho o el espesor de la pieza, o ponga menos pernos en cada fila.",
    "member_rupture": "Ponga menos pernos en cada fila o de menor diámetro, alargue el grupo de "
                      "pernos del alma, una también las alas o use una barra con más área.",
    "flange_rupture": "Ponga menos pernos en cada fila del ala o de menor diámetro, aleje los "
                      "pernos de donde el momento es mayor o use una viga con más ala.",
    "net_shear": "Aumente el alto o el espesor de la pieza, o use pernos de menor diámetro.",
    "bolt_spacing": "Separe los pernos al menos 2⅔ d.",
    "bolt_edge": "Aleje el perno del borde o agrande la pieza hasta la distancia de la Tabla J3.4.",
    "concrete_bearing": "Agrande o engruese la placa, para que la compresión se reparta, o use un "
                        "concreto de mayor resistencia o con los bordes más lejos.",
    "base_shear": "Marque Vy, Vz, My y Mz en las fuerzas que traen las barras: el extremo de una "
                  "se queda con parte del cortante y las anclas parecen menos cargadas.",
    "concrete_friction": "Dé el cortante a las anclas o a una llave: la fricción no alcanza con "
                         "la compresión de esta combinación.",
    "anchor_steel_tension": "Aumente el diámetro, el grado o el número de anclas, o aléjelas del "
                            "eje para que tomen el momento con menos fuerza.",
    "anchor_pullout": "Aumente el área de apoyo de la cabeza, con una tuerca mayor o una placa "
                      "soldada a ella, o la resistencia del concreto.",
    "anchor_breakout_tension": "Aumente la profundidad de las anclas, sepárelas entre sí y de los "
                               "bordes, o dé la tracción a un refuerzo de anclaje, que se diseña "
                               "aparte.",
    "anchor_blowout": "Aleje las anclas del borde o aumente el área de apoyo de su cabeza.",
    "anchor_steel_shear": "Aumente el diámetro o el número de anclas, o dé el cortante a una "
                          "llave.",
    "anchor_breakout_shear": "Aleje las anclas del borde hacia el que empuja el cortante, use una "
                             "llave o dé el cortante a un refuerzo de anclaje, que se diseña "
                             "aparte.",
    "anchor_pryout": "Aumente la profundidad o la separación de las anclas.",
    "anchor_interaction": "Reduzca la mayor de las dos relaciones, tracción o cortante; una llave "
                          "quita el cortante a las anclas.",
    "anchor_bending": "Use varillas de mayor diámetro o una placa más delgada con sus arandelas "
                      "soldadas, o dé el cortante a una llave.",
    "lug_bearing": "Ensanche o engruese la llave: apoya hasta dos espesores bajo la cara del "
                   "concreto, y más profundidad no ayuda.",
    "lug_breakout": "Aleje la llave del borde del concreto o hágala más profunda.",
    "lug_steel": "Aumente el espesor o el ancho de la llave, o reduzca su profundidad.",
    "lug_weld": "Aumente el cateto o el ancho de la llave, o use penetración completa.",
    "lug_anchor": "Dé a las anclas al menos 2.5 veces la profundidad de la llave.",
    "anchor_spacing": "Separe las anclas al menos cuatro diámetros.",
    "anchor_concrete_edge": "Aleje las anclas del borde: su cabeza no queda con el recubrimiento "
                            "mínimo.",
    "anchor_ductile": "Aumente la profundidad de las anclas o la separación a los bordes, o use un "
                      "diámetro menor: el concreto tiene que resistir más que el acero.",
    "anchor_stretch": "Dé a las anclas al menos ocho diámetros de longitud libre, sin adherencia, "
                      "o elija las fuerzas con Ω0 en el diseño sísmico del concreto.",
    "seismic_ductility": "Use un perfil de paredes más gruesas o más angostas, de la ductilidad "
                         "que pide la Tabla D1.1 de AISC 341-22.",
    "seismic_web_ductility": "Use un perfil de alma más gruesa o de menos altura.",
    "seismic_slenderness": "Use un arriostre de mayor radio de giro o acorte su longitud libre.",
    "seismic_net_area": "Suelde placas de refuerzo al tubo a los lados de la ranura, que pasen de "
                        "los dos extremos de la sección reducida, o alargue la soldadura.",
    "seismic_clearance": "Aleje el extremo del arriostre de los bordes sujetos de la cartela, o "
                         "use una cartela más delgada.",
    "seismic_gusset_weld": "Aumente el cateto de los filetes de la cartela o use penetración "
                           "completa.",
    "seismic_strong_column": "Use una columna de mayor módulo plástico o una viga menor, o reduzca "
                             "la sección de la viga en la rótula.",
    "seismic_panel_zone": "Engruese el alma de la columna o su placa de refuerzo, o fíjela al alma "
                          "con soldaduras de tapón.",
    "seismic_location": "Aleje el empalme de las alas de la viga.",
    "seismic_groove": "Aumente la garganta efectiva de la soldadura o use penetración completa.",
    "seismic_pjp": "Aumente la garganta: AISC 341-22 §D2.5b pide el doble de lo que tira de la "
                   "soldadura de penetración parcial.",
    "seismic_protected_zone": "Aleje el empalme hasta que quede fuera de la zona protegida.",
    "seismic_drift": "Refuerce lo que limita la rotación de la unión, o lleve la rótula a la viga: "
                     "mire en la curva qué falla primero.",
    "stud_diameter": "Use pernos de cabeza de hasta 2.5 veces el espesor de la placa, o una placa "
                     "más gruesa.",
}
"""What to change, by the key of the check."""

CODES = ("AISC 360-22 (Capítulo J y Apéndice 1), Manual de AISC 16.ª ed. (Partes 7 y 8) y EN "
         "1993-1-5 (Anexo C)")
CONCRETE_CODES = ("AISC 360-22 (Capítulo J y Apéndice 1), Manual de AISC 16.ª ed. (Partes 7 y 8), "
                  "EN 1993-1-5 (Anexo C), ACI 318-19 (Capítulo 17) y Guía de Diseño 1 de AISC")
SEISMIC_CODES = "AISC 341-22 y AISC 358-22"
YIELDED = 1e-4
"""Plastic strain of a piece under which the report only names it."""
BUCKLING = ("Pandeo: se busca la carga crítica elástica del nudo. Si es menor que 15 veces la "
            "carga, el nudo se resuelve con una curvatura inicial de 1/200 del lado menor de la "
            "pieza que se pandea, el valor de EN 1993-1-5 Tabla C.2, porque AISC no da uno para "
            "las placas de una conexión. No incluye el pandeo de las barras fuera del nudo.")
MODEL_ONLY = (
    "Fluencia y mecanismos de placas, alas y almas, incluida el alma de una columna entre las "
    "alas de una viga: deformación plástica con la fluencia reducida.",
    "Fluencia y rotura del metal base junto a las soldaduras. El modelo lo limita con la "
    "fluencia: en los aceros del programa 0.90 F_y es menor que 0.75 F_u.",
    "Soldaduras de penetración completa: se toman tan resistentes como la pieza que unen.",
    "Efecto de palanca: está en la tracción de los pernos del modelo.",
)
"""Limit states of every free joint that have no formula here."""


def advice_for(check_id: str) -> str:
    return ADVICE.get(check_id.split(".")[1],
                      "Revise los datos que intervienen en esta verificación.")


def installation_notes(source: Resolved) -> list[str]:
    """What the fabrication and the erection must ensure for the analysis to be valid."""
    notes = ["Barras en la posición, la dirección y la excentricidad de los datos: otra "
             "excentricidad cambia las fuerzas de la unión."]
    if source.bolts:
        notes.append("Pernos al menos ajustados (snug-tight), con las piezas en contacto: el "
                     "modelo no lleva holguras ni pretensión. Pretensados donde lo piden AISC "
                     "360-22 §J3.2 y la especificación del RCSC.")
        notes.append("Agujeros estándar de la Tabla J3.3, sin agrandarlos en obra.")
    for b in source.blocks:
        notes += _concrete_notes(b)
    if any(e.groove for e in source.edges):
        notes.append("Soldaduras de penetración parcial con la garganta efectiva de los datos y un "
                     "procedimiento que la asegure, según AWS D1.1.")
    if any(e.size and not e.groove for e in source.edges):
        notes.append("Filetes del cateto y el largo de los datos en todos los bordes indicados, "
                     "según AWS D1.1, con inspección visual.")
    if any(not e.size and not e.group.endswith(".rolled") for e in source.edges):
        notes.append("Soldaduras de penetración completa con procedimiento calificado, respaldo o "
                     "repelado de raíz, e inspección por ultrasonido.")
    if any(e.bearing for e in source.edges):
        notes.append("Bordes que apoyan por contacto: cortados a escuadra y cepillados o fresados, "
                     "en contacto pleno con la otra pieza (AISC 360-22 §M2.6).")
    if any(isinstance(op, Slot) for op in source.joint.operations):
        notes.append("Ranuras de los tubos: el modelo no lleva la holgura del montaje. Si queda "
                     "una separación entre la placa y la pared, aumente el cateto en lo que mida "
                     "(AWS D1.1).")
    if any(isinstance(op, Cross) for op in source.joint.operations):
        notes.append("Placas que cruzan un tubo: a escuadra con él y sin holgura. Si queda una "
                     "separación entre la placa y la pared, aumente el cateto en lo que mida (AWS "
                     "D1.1).")
    if any(getattr(op, "flare", "") for op in source.joint.operations):
        notes.append("Soldaduras de ranura acampanada en las esquinas de los tubos: la garganta "
                     "de la Tabla J2.2 supone un radio exterior de 2 t; confirme la del "
                     "procedimiento con una probeta.")
    if any(p.outside and p.holes for p in source.pieces.values()):
        notes.append("Pernos en la pared de un tubo: compruebe que se puede poner la tuerca por "
                     "dentro, por un extremo abierto o un registro. El programa no comprueba el "
                     "acceso ni modela pernos ciegos.")
    if any(own_sizes(m.section) for m in (*source.joint.members, *(
            op for op in source.joint.operations if isinstance(op, Shape)))):
        notes.append("Secciones con medidas propias: compruebe el material y las dimensiones en "
                     "obra. Las soldaduras entre las placas de una sección armada son continuas "
                     "en el modelo y se diseñan aparte.")
    notes.append("Las direcciones en que una barra no trae fuerza quedan sujetas en el modelo: el "
                 "resto de la estructura debe sujetarlas también, durante el montaje incluido.")
    return notes


def _concrete_notes(b: Block) -> list[str]:
    """What the erection of the anchors of a concrete needs."""
    kinds = {a.kind for a in b.anchors}
    out = [f"{b.name}: " + tr("concreto con la resistencia de los datos antes de cargar la unión.")]
    if b.grout:
        out.append(f"{b.name}: " + tr("mortero sin contracción que llene todo el espacio bajo la "
                                      "placa, con al menos la resistencia del concreto."))
    if "rod" in kinds:
        out.append(f"{b.name}: " + tr(
            "varillas colocadas con plantilla, a plomo y con la profundidad de los datos, medida "
            "hasta la tuerca o cabeza de abajo, que debe quedar fija."))
        if any(a.shear for a in b.anchors if a.kind == "rod"):
            out.append(f"{b.name}: " + tr("arandelas de placa soldadas a la placa base en las "
                                          "varillas que toman cortante."))
    if "stud" in kinds:
        out.append(f"{b.name}: " + tr("pernos de cabeza soldados con equipo de arco para pernos y "
                                      "ensayados según AWS D1.1; la placa, fija a la formaleta "
                                      "durante el vaciado."))
    if "through" in kinds:
        out.append(f"{b.name}: " + tr("pernos pasantes en vainas o perforaciones que no corten el "
                                      "refuerzo, con las dos placas en contacto pleno con el "
                                      "concreto."))
    if b.lug is not None:
        out.append(f"{b.name}: " + tr("nicho de la llave lleno de mortero sin contracción, sin "
                                      "vacíos: la placa lleva agujeros para verlo salir (ACI "
                                      "318-19 §17.11.1.2)."))
    return out


def limitations(seismic: bool = False) -> list[str]:
    """Scope of the calculation. ``seismic``: some member is part of the seismic system."""
    return [
        BUCKLING,
        "Método LRFD: la fluencia y la rigidez del acero se multiplican por 0.90, como pide AISC "
        "360-22 Apéndice 1, §1.3.3a, para un diseño por análisis inelástico. Método ASD: la "
        "fluencia se divide entre 1.67 y la rigidez se multiplica por 0.90; es un criterio del "
        "programa, porque ese apéndice solo admite LRFD.",
        "El límite de deformación plástica de 5 % es el de EN 1993-1-5 §C.8: AISC 360-22 no da "
        "un valor. Se compara con el promedio en un círculo de 12.5 mm de radio, que cambia menos "
        "con el tamaño de la malla que el valor máximo.",
        "Perfiles del catálogo o con medidas propias y placas planas, todos con "
        "paredes de espesor constante y esquinas vivas: sin los filetes de laminación ni las "
        "esquinas redondeadas de los tubos, y las alas inclinadas de un canal, con su espesor "
        "medio.",
        "El límite de hundimiento de la pared de un tubo, 3 % de su ancho, es el del IIW y de "
        "CIDECT: AISC 360-22 no da un valor.",
        "Las piezas que se tocan se apoyan una en otra sin fricción. El programa no detecta las "
        "que se atraviesan.",
        "Concreto: elástico, sin fisuras y sin su refuerzo. Las anclas son resortes sin "
        "adherencia de la placa a su cabeza; solo tiran, y toman cortante si los datos lo dicen. "
        "La placa se despega del concreto donde no hay compresión.",
        "Las cargas de la barra que sostiene el nudo no entran en el modelo, salvo la axial de una "
        "barra que sigue con extremos articulados: esa actúa en su extremo lejano. Sus demás "
        "esfuerzos son los que le traen las otras barras.",
        "Se verifica el nudo, no las barras fuera de él.",
        "Sin fatiga y sin deslizamiento crítico.",
        "Barras que fluyen por diseño sísmico: el modelo les da su resistencia esperada y no "
        "verifica su deformación plástica, porque es la que el sistema busca. No reproduce los "
        "ciclos del sismo ni la fractura." if seismic else
        "Sin requisitos sísmicos de AISC 341: ninguna barra tiene un papel en el sistema sísmico.",
    ]


def without_formula(source: Resolved, who: Mapping[str, seismic.Role] | None = None) -> list[str]:
    """Limit states that depend on the model alone, those of this joint first, and what of the
    seismic design is not checked."""
    return checks.unformulated(source, fj.piece_label) + list(MODEL_ONLY) \
        + seismic.notes(source, who or {})


# ------------------------------------------------------------------------- the report
def _section(m, units: UnitSystem) -> str:
    """Shape of a member or of a fitting, with the space of a double angle."""
    from openconex.report.builder import fmt

    return m.section + (tr(", separación {gap}", gap=fmt(m.gap, Kind.LENGTH, units))
                        if m.gap and family_of(m.section) == "2L" else "")


def _member_rows(joint: FreeJoint, units: UnitSystem) -> list[list[str]]:
    from openconex.report.builder import fmt

    rows = []
    for m in joint.members:
        place = tr("en planta {a}°, pendiente {s}°", a=f"{m.azimuth:g}", s=f"{m.slope:g}")
        if m.roll:
            place += tr(", giro {r}°", r=f"{m.roll:g}")
        if any(m.offset):
            place += tr(", excentricidad y = {y}, z = {z}",
                        y=fmt(m.offset[0], Kind.LENGTH, units),
                        z=fmt(m.offset[1], Kind.LENGTH, units))
        role = tr("sostiene el nudo") if m.supported else tr("trae") + " " + ", ".join(m.carries)
        if m.continuous:
            role += ", " + tr("continua")
        if m.reference == "back":
            place += ", " + tr("por su talón o espalda")
        rows.append([m.name, _section(m, units), m.grade, place, role])
    return rows


def _operation_rows(source: Resolved, units: UnitSystem) -> list[list[str]]:
    """The operations in words."""
    from openconex.report.builder import fmt

    def L(value: float) -> str:
        return fmt(value, Kind.LENGTH, units)

    rows = []
    for op in source.joint.operations:
        kind, name = type(op).__name__, getattr(op, "name", "")
        if kind == "Cut":
            name = op.member
            text = tr("con la cara de {piece}, holgura {gap}", piece=fj.piece_label(op.to),
                      gap=L(op.gap)) if op.to else tr("con un plano")
            if op.web:
                text += tr(" y {gap} más en el alma", gap=L(op.web))
        elif kind == "Cope":
            name = op.member
            text = tr("ala y alma" if op.flange else "solo el alma") + \
                f", {L(op.length)} × {L(op.depth)}, " + tr(
                    {1: "en el ala +z", -1: "en el ala −z"}.get(op.side, "en las dos alas"))
        elif kind == "Reduce":
            name = op.member
            text = f"a = {L(op.start)}, b = {L(op.length)}, c = {L(op.depth)}"
        elif kind == "Taper":
            name = op.member
            text = tr("el {flange} se inclina {angle}° desde {start}", angle=f"{op.angle:g}",
                      flange=tr(fj.PARTS[op.flange]), start=L(op.start)) + (
                f", {L(op.length)}" if op.length else "")
        elif kind == "Slot":
            name = op.member
            text = tr("para {piece}, de {length}", piece=fj.piece_label(op.to),
                      length=L(op.length))
        elif kind == "Cross":
            name = op.member
            text = tr("la placa {piece} rodea el tubo" if op.whole == "member" else
                      "la placa {piece} corta el tubo y pasa entera", piece=fj.piece_label(op.to))
        elif kind == "Shape":
            text = tr("{section}, {length} de largo, {grade}", section=_section(op, units),
                      length=L(op.length), grade=op.grade)
        elif kind in ("Plate", "EndPlate"):
            text = f"{L(op.thickness)}, {op.grade}"
            if kind == "EndPlate":
                text = f"{L(op.width)} × {L(op.top - op.bottom)} × " + text + ". " + tr(
                    "{member} contra {piece}", member=op.member, piece=fj.piece_label(op.to))
            else:
                x, y = zip(*source.pieces[op.name].outline, strict=True)
                text = f"{L(max(x) - min(x))} × {L(max(y) - min(y))} × " + text
        elif kind == "Bolts":
            text = tr("{n} pernos ciegos de {d}, en {pieces}", n=len(op.points), d=L(op.diameter),
                      pieces=", ".join(fj.piece_label(p) for p in op.pieces)) if op.shear else \
                tr("{n} pernos de {d}, {grade}-{threads}, en {pieces}", n=len(op.points),
                      d=L(op.diameter), grade=op.grade, threads=op.threads,
                      pieces=", ".join(fj.piece_label(p) for p in op.pieces))
        elif kind == "Concrete":
            edges = [L(e) if e else "—" for e in op.edges]
            text = tr("f'c {fc}, {t} de espesor, bajo {piece}; bordes −u, +u, −v, +v: {edges}",
                      fc=fmt(op.fc, Kind.STRESS, units), t=L(op.thickness),
                      piece=fj.piece_label(op.plate), edges=", ".join(edges))
            if op.grout:
                text += tr("; mortero de {t}", t=L(op.grout))
        elif kind == "Anchors":
            line = next(a for b in source.blocks for a in b.anchors if a.group == op.name)
            text = tr({"rod": "{n} varillas de {d}, {grade}", "stud": "{n} pernos de cabeza de {d}",
                       "through": "{n} pernos pasantes de {d}, {grade}"}[op.kind],
                      n=len(op.points), d=L(op.diameter), grade=op.grade)
            if op.kind != "through":
                text += tr(", h_ef = {h}, A_brg = {a}", h=L(op.hef),
                           a=fmt(line.head, Kind.AREA, units))
            text += tr("; toman cortante" if op.shear else "; sin cortante")
        elif kind == "Lug":
            text = f"{L(op.width)} × {L(op.embedment)} × {L(op.thickness)}, {op.grade}, " + (
                tr("dos filetes de {size}", size=L(op.weld)) if op.weld
                else tr("penetración completa"))
        else:
            what = tr("filete de {size}", size=L(op.size)) if op.size else \
                tr("penetración parcial con garganta de {size}", size=L(op.throat)) \
                if op.throat else \
                tr("ranura acampanada en las esquinas del tubo ({process})", process=op.flare) \
                if op.flare else \
                tr("penetración completa")
            text = tr("{piece} a {to}: {what}, {electrode}", piece=fj.piece_label(op.piece),
                      to=fj.piece_label(op.to), what=what, electrode=op.electrode)
            if op.length:
                text += tr(", {length} por borde", length=L(op.length))
            if op.start:
                text += tr(", desde {start} del extremo", start=L(op.start))
            if op.bearing:
                text += tr(", con el borde cepillado para apoyar por contacto")
        rows.append([tr(fj.OPERATION_NAMES[kind]), name, text])
    return rows


def _load_blocks(results: fj.JointResults, joint: FreeJoint, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    rows = []
    for r in results.combos:
        for name, f in r.combo.forces.items():
            rows.append([r.combo.name, name, *[
                fmt(getattr(f, k), Kind.MOMENT if k.startswith("M") else Kind.FORCE, units)
                for k in fj.CASE_KEYS]])
    out: list = [
        ("h2", "Cargas"),
        ("p", "Fuerzas de cada barra en sus ejes, con sus factores, en la sección que dan los "
              "datos: N positiva en tracción.", ""),
        ("table", ["Combinación", "Barra", *fj.CASE_KEYS], rows, set())]
    off = [r.combo.name for r in results.combos if fj.balance(joint, r.combo).unbalanced]
    if off:
        out.append(("p", tr("Las cargas no están en equilibrio en {names}: revise Cargas.",
                            names=", ".join(off)), "ng"))
    return out


def _seismic_blocks(who: Mapping[str, seismic.Role], results: fj.JointResults,
                    units: UnitSystem) -> list:
    """Role of each member, where each capacity-design combination comes from and the
    requirements."""
    from openfemconex.report import _checks_block, _traces_block

    if not who:
        return []
    made = [[r.combo.name, r.combo.source, ", ".join(r.combo.expected)] for r in results.combos
            if r.combo.expected]
    out: list = [
        ("h2", "Diseño sísmico"),
        ("p", "Las barras que fluyen en el sismo entregan a la unión su resistencia esperada, "
              "R_y F_y; en esas combinaciones el modelo se la da también a su acero (AISC 341-22 "
              "§A3.2). Lo demás conserva sus factores de siempre.", ""),
        ("table", ["Barra", "Papel en el sistema sísmico"],
         [[n, tr(seismic.ROLES[r.system])] for n, r in who.items()], set())]
    if made:
        out.append(("table", ["Combinación", "De dónde sale", "Con su resistencia esperada"], made,
                    set()))
    shown = [c for c in results.seismic if not c.id.startswith("free_joint.seismic_force.")]
    if shown:
        out += [("h3", "Requisitos que no dependen de las cargas"), _checks_block(shown, units)]
    if results.seismic:
        out += [("h3", "Traza de cálculo"), _traces_block(results.seismic, units)]
    return out


def _fem_blocks(side: fj.FemSide, units: UnitSystem, figures: Mapping[str, Any],
                figure_base: str) -> list:
    """Results, figures and checks of the CalculiX model of one combination."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block, _traces_block

    r = side.results
    out: list = [("h3", "Modelo CalculiX")]
    if not r.converged and checks.delivered(side.model, r):
        out.append(("p", tr("La barra que fluye a propósito llegó a su máximo con el {pct} % de la "
                            "carga: la unión ya recibió toda la fuerza que esa barra entrega.",
                            pct=f"{100 * r.fraction:.1f}")))
    elif not r.converged:
        out.append(("p", tr("El análisis no convergió: llegó al {pct} % de la carga. Los "
                            "resultados son los del último incremento resuelto.",
                            pct=f"{100 * r.fraction:.0f}"), "ng"))
    rows = [["Deformación plástica máxima", f"{100 * max(r.strain.values(), default=0.0):.2f} %"]]
    if side.model.contacts:
        rows.append(["Presión de contacto máxima", fmt(r.pressure, Kind.STRESS, units)])
    if r.buckling is not None:
        a, bow = r.buckling.factor, r.buckling.bow
        rows.append(["Carga crítica elástica de pandeo", tr("{a} veces la carga ({piece})",
                     a=f"{a:.1f}", piece=fj.piece_label(r.buckling.piece))
                     if a < 1e6 else tr("no hay")])
        rows.append(["Curvatura inicial de pandeo", fmt(bow, Kind.LENGTH, units) if bow else tr(
            "no hace falta: la carga crítica pasa de {n} veces la carga", n=f"{STOCKY:g}")])
    rows.append(["Nudos de la malla", f"{r.nodes}"])
    rows.append(["Incrementos y tiempo de CalculiX", f"{r.increments}, {r.seconds:.0f} s"])
    out.append(("table", ["Resultado", "FEM"], rows, {1}))
    figs = [(c, f"{figure_base}{f}") for c, f in figures.get(
        side.vtu.name if side.vtu is not None else "", []) if f]
    if figs:
        out.append(("figs", "Resultados del modelo", figs, False))
    forces = [[piece, tr(what), f"{100 * value:.2f} %" if kind is None else fmt(value, kind, units)]
              for piece, what, value, kind in fj.result_rows(side) if kind is not None]
    if forces:
        out += [("h3", "Fuerzas en pernos y soldaduras"),
                ("table", ["Pieza", "Resultado", "Valor"], forces, {2})]
    quiet = [c for c in side.checks if c.id.startswith("free_joint.strain.") and c.demand < YIELDED]
    shown = [c for c in side.checks if c not in quiet]
    out += [("h3", "Verificaciones con demandas del FEM"), _checks_block(shown, units)]
    if quiet:
        out.append(("p", tr("Sin deformación plástica apreciable (menos de {e} %): {names}.",
                            e=f"{100 * YIELDED:g}", names=", ".join(
                                fj.piece_label(c.id.split(".", 2)[2]) for c in quiet)), "note"))
    # the comparison of a strain or of a deformation with its limit has nothing to work out
    worked = [c for c in shown if not c.id.startswith(("free_joint.strain.",
                                                       "free_joint.weld_stretch."))]
    return [*out, ("h3", "Traza de cálculo"), _traces_block(worked, units)]




def report_blocks(data: Mapping[str, Any], results: fj.JointResults, units: UnitSystem,
                  info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> list:
    """Calculation report of a free joint, as the blocks of ``openfemconex.report``: data,
    loads, layout, the CalculiX model and the checks of each combination, the curves, the limit
    states without a formula and the common closing. ``fem_figures``: those of
    ``free_joint_scene.render_figures`` and, under ``curves``, those of
    ``free_joint_curves.curve_figures``."""
    from openfemconex.bracing_advice import recommendations
    from openfemconex.free_joint_curves import curve_blocks
    from openfemconex.report import _checks_block, _traces_block, check_title, closing_blocks

    joint = fj.build(data, units)
    source, who = resolve(joint), seismic.roles(data, units)
    codes = CONCRETE_CODES if source.blocks else CODES
    fem_figures = fem_figures or {}
    name = data.get("name") or tr("Nudo libre")
    top = worst(results.all_checks())
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", f"{name}: {tr('nudo libre')}, {fj.summary(data)}"),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", f"{tr(codes)}; {tr(SEISMIC_CODES)}" if who else codes),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", "Todas las fuerzas de pernos y soldaduras salen del modelo CalculiX: una "
              "combinación sin resolver no está verificada.", "note"),
        ("verdict", results.ok, tr(". Rige: {check} ({combo}), ratio {ratio}.",
                                   check=check_title(top), combo=tr(top.combo),
                                   ratio=f"{top.ratio:.2f}") if top else "."),
    ]
    if results.missing:
        blocks.append(("p", tr("Faltan por resolver con CalculiX: {names}. El nudo no puede "
                               "darse por bueno hasta resolverlas.",
                               names=", ".join(results.missing)), "ng"))
    blocks += [
        ("h2", "Datos"),
        ("h3", "Barras"),
        ("table", ["Barra", "Perfil", "Acero", "Posición", "Función"],
         _member_rows(joint, units), set()),
        ("h3", "Operaciones"),
        ("table", ["Operación", "Nombre", "Datos"], _operation_rows(source, units), set())]
    if picture:
        blocks.append(("figs", "Conexión", [("Vista 3D", f"{figure_base}conexion.png")], False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    if figures:
        blocks.append(("figs", "Esquemas", [
            ("Ley de pernos y soldaduras, y de dónde sale cada verificación",
             f"{figures}/fl_verificaciones.png"),
            ("Bloque de cortante y secciones netas de un grupo regular",
             f"{figures}/fl_bloque.png")], False))
    blocks += _load_blocks(results, joint, units)
    if results.detailing:
        blocks += [
            ("h2", "Disposición de pernos y soldaduras"),
            ("p", "Separaciones y bordes de los pernos (§J3.4 y §J3.5) y tamaños y largos de los "
                  "filetes (§J2.2b). No dependen de la carga; si una no cumple, el nudo no "
                  "cumple. Los bordes soldados y los extremos del modelo no cuentan como "
                  "bordes.", ""),
            _checks_block(results.detailing, units), _traces_block(results.detailing, units)]
    blocks += _seismic_blocks(who, results, units)
    for r in results.combos:
        if not r.fem:
            continue
        blocks += [("h2", tr("Combinación {name} ({method})", name=r.combo.name,
                             method=r.combo.method.value)),
                   ("verdict", r.ok, tr(" · rige: {check} (ratio {ratio})",
                                        check=check_title(r.worst), ratio=f"{r.worst.ratio:.2f}")
                    if r.worst else "")]
        for side in r.fem:
            blocks += _fem_blocks(side, units, fem_figures, figure_base)
    pngs = {k: f"{figure_base}{f}" for k, f in (fem_figures.get("curves") or {}).items()}
    blocks += curve_blocks(results.curves, units, pngs)
    blocks.append(("notes", "Estados límite sin fórmula: dependen solo del modelo",
                   without_formula(source, who)))
    rows = [summary_row(r.combo.name, True, r.fem_checks, []) for r in results.combos if r.fem]
    rows += [[n, tr("No"), "—", "—", "—", ("ng", tr("Sin verificar"))] for n in results.missing]
    if results.detailing:
        rows.append(summary_row(tr("Disposición de pernos y soldaduras"), False, [],
                                results.detailing))
    if results.seismic:
        rows.append(summary_row(tr("Requisitos sísmicos"), False, [], results.seismic))
    advice = recommendations(results.all_checks(), advice_for)
    if results.missing:
        advice.append((tr("Combinaciones sin resolver"),
                       ["Márquelas en Cargas y use Análisis › Resolver."]))
    return blocks + closing_blocks(results.ok, rows, advice, installation_notes(source),
                                   "Requisitos de instalación", limitations(bool(who)))


def report_html(data: Mapping[str, Any], results: fj.JointResults, units: UnitSystem,
                info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: Mapping[str, Any], results: fj.JointResults,
                units: UnitSystem, info: Mapping[str, Any], figures: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    return write_docx(report_blocks(data, results, units, info, figures, "", picture, fem_figures),
                      path, figure_dir)
