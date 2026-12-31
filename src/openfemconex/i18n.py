# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface and report language: Spanish (source texts) or English.

Texts are written in Spanish in the code and wrapped in :func:`tr`, which returns
the English text when English is active. Texts with values use named fields:
``tr("Malla: {n} nodos", n=12)``.
"""

from __future__ import annotations

__all__ = ["LANGUAGES", "language", "set_language", "tr"]

LANGUAGES = {"es": "Español", "en": "English"}
_current = "es"


def set_language(code: str) -> None:
    global _current
    _current = code if code in LANGUAGES else "es"


def language() -> str:
    return _current


ES: dict[str, str] = {"strong": "eje fuerte", "weak": "eje débil", "both": "ambas (en cruz)",
                      "90": "gancho de 90°", "180": "gancho de 180°", "recta": "recta",
                      # words of the traces of openconex.connections.bracing
                      "Table D3.1, Case 5": "Tabla D3.1, caso 5",
                      "bolts outside the gusset": "pernos fuera de la cartela",
                      "brace end to reduced section":
                          "del extremo del arriostre a la sección reducida",
                      "brace end to the beam or plate": "punta del arriostre a la viga o placa",
                      "brace end to the column": "punta del arriostre a la columna",
                      "brace to the plate or angles": "del arriostre a la placa o ángulos",
                      "corners of the joint outside the gusset":
                          "esquinas de la unión fuera de la cartela",
                      "inside the gusset": "dentro de la cartela",
                      "outstanding leg": "ala saliente",
                      "plate or angles": "placa o ángulos",
                      "slot gap": "holgura de la ranura",
                      "weld length": "largo de la soldadura",
                      "OpenConex (geometry)": "OpenConex (geometría)",
                      # words of the traces of openconex.connections.beam_on_column
                      "column, about the beam axis": "columna, alrededor del eje de la viga",
                      "from end": "desde el extremo",
                      "missing restraints: top flange; brace or full-depth stiffeners":
                          "sujeciones que faltan: ala superior; riostra o atiezadores de "
                          "altura completa",
                      "moment that compresses the bottom flange":
                          "momento que comprime el ala inferior"}
"""Spanish texts of the codes and trace words that come in English."""


def tr(text: str, context: str = "", **values: object) -> str:
    """Text in the active language; ``context`` tells apart equal Spanish texts."""
    if _current == "en":
        out = EN_CONTEXT.get((context, text)) or EN.get(text, text)
    else:
        out = ES.get(text, text)
    return out.format(**values) if values else out


EN_CONTEXT: dict[tuple[str, str], str] = {
    ("column", "Verificación"): "Check",
    ("family", "Placa base"): "Base plate",
    ("family", "Pernos pasantes"): "Through-bolts",
    ("family", "Corte simple"): "Simple shear",
    ("family", "Momento"): "Moment",
    ("family", "Empalmes"): "Splices",
    ("family", "Apoyos de armadura"): "Truss supports",
    ("family", "Arriostres"): "Braces",
    ("family", "Viga sobre columna"): "Beam over column",
    ("family", "Otras"): "Other",
}

EN: dict[str, str] = {
    "Arriostre: fluencia en tracción del área bruta":
        "Brace: tensile yielding of the gross area",
    "Arriostre: rotura en tracción del área neta efectiva":
        "Brace: tensile rupture of the effective net area",
    "Arriostre: soldaduras del HSS a la cartela":
        "Brace: welds of the HSS to the gusset",
    "Arriostre: rotura por cortante de la pared del HSS junto a las soldaduras":
        "Brace: shear rupture of the HSS wall along the welds",
    "Cartela: fluencia por cortante junto a las soldaduras del arriostre":
        "Gusset: shear yielding along the brace welds",
    "Cartela: rotura por cortante junto a las soldaduras del arriostre":
        "Gusset: shear rupture along the brace welds",
    "Soldadura arriostre-cartela: tamaño mínimo":
        "Brace-to-gusset weld: minimum size",
    "Soldadura arriostre-cartela: tamaño máximo":
        "Brace-to-gusset weld: maximum size",
    "Soldadura arriostre-cartela: largo mínimo":
        "Brace-to-gusset weld: minimum length",
    "Pernos del arriostre: cortante, aplastamiento y desgarramiento en los ángulos":
        "Brace bolts: shear, bearing and tearout on the angles",
    "Pernos del arriostre: cortante, aplastamiento y desgarramiento en la cartela":
        "Brace bolts: shear, bearing and tearout on the gusset",
    "Arriostre: bloque de cortante de los ángulos":
        "Brace: block shear of the angles",
    "Pernos del arriostre: separación mínima":
        "Brace bolts: minimum spacing",
    "Pernos del arriostre: separación máxima":
        "Brace bolts: maximum spacing",
    "Pernos del arriostre: distancia mínima al extremo de la pieza":
        "Brace bolts: minimum distance to the end of the connected part",
    "Pernos del arriostre: distancia máxima al borde":
        "Brace bolts: maximum edge distance",
    "Pernos del arriostre: distancia mínima a los bordes de la cartela":
        "Brace bolts: minimum distance to the gusset edges",
    "Cartela: fluencia en tracción de la sección de Whitmore":
        "Gusset: tensile yielding of the Whitmore section",
    "Cartela: rotura en tracción de la sección de Whitmore":
        "Gusset: tensile rupture of the Whitmore section",
    "Cartela: pandeo en compresión (Whitmore y longitud de Thornton)":
        "Gusset: compression buckling (Whitmore and Thornton length)",
    "Cartela: bloque de cortante":
        "Gusset: block shear",
    "Soldadura cartela-placa base (pico y 1.25 × promedio)":
        "Gusset-to-base plate weld (peak and 1.25 × average)",
    "Cartela: borde soldado a la placa base (N, V y M)":
        "Gusset: edge welded to the base plate (N, V and M)",
    "Soldadura cartela-placa base: tamaño mínimo":
        "Gusset-to-base plate weld: minimum size",
    "Soldadura cartela-placa base: largo mínimo":
        "Gusset-to-base plate weld: minimum length",
    "Soldadura cartela-columna (pico y 1.25 × promedio)":
        "Gusset-to-column weld (peak and 1.25 × average)",
    "Cartela: borde soldado a la columna (N, V y M)":
        "Gusset: edge welded to the column (N, V and M)",
    "Soldadura cartela-columna: tamaño mínimo":
        "Gusset-to-column weld: minimum size",
    "Soldadura cartela-columna: largo mínimo":
        "Gusset-to-column weld: minimum length",
    "Columna: fluencia local del alma bajo la cartela":
        "Column: web local yielding under the gusset",
    "Columna: aplastamiento local del alma bajo la cartela":
        "Column: web local crippling under the gusset",
    "Cartela: la unión del arriostre queda dentro de la cartela":
        "Gusset: the brace joint lies inside the gusset",
    "Cartela: el borde soldado queda dentro de la placa base":
        "Gusset: the welded edge stays on the base plate",
    "Cartela: holgura a las arandelas de los anclajes":
        "Gusset: clearance to the anchor plate washers",
    "Ninguno (fuerzas del análisis)": "None (forces of the analysis)",
    "OCBF: pórtico arriostrado ordinario (AISC 341-22 F1)":
        "OCBF: ordinary concentrically braced frame (AISC 341-22 F1)",
    "SCBF: pórtico arriostrado especial (AISC 341-22 F2)":
        "SCBF: special concentrically braced frame (AISC 341-22 F2)",
    "Sistema (todos los arriostres)": "System (all braces)",
    "Sistema sísmico de todos los arriostres del proyecto: fuerzas de capacidad de AISC "
    "341-22":
        "Seismic system of every brace of the project: capacity forces of AISC 341-22",
    "Longitud del arriostre": "Brace length",
    "Entre puntos de trabajo; da la resistencia esperada en compresión y KL/r (vacío: C_exp "
    "= R_y F_y A_g)":
        "Between work points; gives the expected compressive strength and KL/r (empty: "
        "C_exp = R_y F_y A_g)",
    "K del arriostre": "Brace K",
    "Diseño sísmico de los arriostres": "Seismic design of the braces",
    "{system} (AISC 341-22): fuerzas de capacidad de los arriostres; anclajes con 0.75 en "
    "tracción del concreto (ACI 318-19 17.10.5.4)":
        "{system} (AISC 341-22): capacity forces of the braces; anchors with 0.75 on concrete "
        "tension (ACI 318-19 17.10.5.4)",
    "Arriostre: fuerza de diseño por capacidad (AISC 341-22)":
        "Brace: capacity-design force (AISC 341-22)",
    "Arriostre SCBF: esbeltez KL/r ≤ 200":
        "SCBF brace: slenderness KL/r ≤ 200",
    "Arriostre SCBF: área neta efectiva no menor que el área bruta":
        "SCBF brace: effective net area not less than the gross area",
    "Cartela SCBF: zona libre lineal 2t para la rotación":
        "SCBF gusset: 2t linear clearance for rotation",
    "Placas de refuerzo SCBF: F_y no menor que la del arriostre":
        "SCBF reinforcing plates: F_y not less than that of the brace",
    "Placas de refuerzo: filetes del lado de la cartela":
        "Reinforcing plates: fillets on the gusset side",
    "Placas de refuerzo: filetes más allá de la sección reducida":
        "Reinforcing plates: fillets past the reduced section",
    "Placas de refuerzo: metal base del lado de la cartela":
        "Reinforcing plates: base metal on the gusset side",
    "Placas de refuerzo: metal base más allá de la sección reducida":
        "Reinforcing plates: base metal past the reduced section",
    "Placas de refuerzo: tamaño mínimo del filete": "Reinforcing plates: minimum fillet size",
    "Placas de refuerzo: tamaño máximo del filete": "Reinforcing plates: maximum fillet size",
    "Placas de refuerzo: largo mínimo del filete": "Reinforcing plates: minimum fillet length",
    "Placas de refuerzo: filetes no más cortos que el ancho de la placa":
        "Reinforcing plates: fillets not shorter than the plate width",
    "Placas de refuerzo: asiento sobre la pared o el ala":
        "Reinforcing plates: seat on the wall or the leg",
    "Placas de refuerzo: la placa no pasa del extremo del arriostre":
        "Reinforcing plates: the plate does not pass the end of the brace",
    "Refuerce la sección neta del arriostre con placas soldadas (AISC 341-22 F2.5b(c)): agregue "
    "o engrose las placas de refuerzo, o use una unión sin reducción de área.":
        "Reinforce the brace net section with welded plates (AISC 341-22 F2.5b(c)): add or "
        "thicken the reinforcing plates, or use a connection without area reduction.",
    "Use placas de refuerzo de un acero con F_y no menor que el del arriostre (AISC 341-22 "
    "F2.5b(c)).":
        "Use reinforcing plates of a steel with F_y not less than that of the brace (AISC "
        "341-22 F2.5b(c)).",
    "Alargue las placas de refuerzo hacia la cartela o aumente su filete.":
        "Lengthen the reinforcing plates towards the gusset or increase their fillet.",
    "Alargue las placas de refuerzo más allá de la sección reducida o aumente su filete.":
        "Lengthen the reinforcing plates past the reduced section or increase their fillet.",
    "Alargue las placas de refuerzo hacia la cartela.":
        "Lengthen the reinforcing plates towards the gusset.",
    "Alargue las placas de refuerzo más allá de la sección reducida.":
        "Lengthen the reinforcing plates past the reduced section.",
    "Use placas de refuerzo más angostas o un filete menor: placa y filetes deben caber en la "
    "parte plana de la pared o del ala. En un HSS redondo, use barras más angostas y gruesas.":
        "Use narrower reinforcing plates or a smaller fillet: plate and fillets must fit on "
        "the flat of the wall or the leg. In a round HSS, use narrower and thicker bars.",
    "Cada filete de la placa de refuerzo debe ser al menos tan largo como el ancho de la "
    "placa (J2.2b).":
        "Each fillet of a reinforcing plate must be at least as long as the plate width "
        "(J2.2b).",
    "Acorte la placa de refuerzo del lado de la cartela: no puede pasar del extremo del "
    "arriostre.":
        "Shorten the reinforcing plate on the gusset side: it cannot pass the end of the "
        "brace.",
    "Refuerzo de la sección neta": "Net section reinforcement",
    "Espesor de cada placa (vacío: sin refuerzo)": "Thickness of each plate (empty: none)",
    "Ancho de cada placa": "Width of each plate",
    "Largo del lado de la cartela": "Length on the gusset side",
    "Largo más allá de la sección reducida": "Length past the reduced section",
    "Acero de las placas": "Plate steel",
    "Filete de las placas": "Fillet of the plates",
    "HSS rectangular: una placa en cada pared paralela a la cartela; HSS redondo: una barra a "
    "cada lado, a 90° de la ranura; ángulos: una placa en la "
    "cara exterior del ala saliente de cada ángulo; W con ángulos empernados a las alas y "
    "placas en el alma: una placa en cada ala (AISC 341-22 F2.5b(c))":
        "Rectangular HSS: one plate on each wall parallel to the gusset; round HSS: one bar on "
        "each side, 90° from the slot; angles: one plate on the outer face of the outstanding "
        "leg of each angle; W shape with angles bolted to the flanges and plates on the web: "
        "one plate on each flange (AISC 341-22 F2.5b(c))",
    "Desde la sección reducida (fin de la ranura o perno más lejano) hacia el extremo del "
    "arriostre":
        "From the reduced section (end of the slot or farthest bolt) towards the end of the "
        "brace",
    "Vacío: ASTM A572 Gr. 50": "Empty: ASTM A572 Gr. 50",
    "; refuerzo de la sección neta: {n} placas de {t} × {b} × {L} ({grade}), filete {w}":
        "; net section reinforcement: {n} plates {t} × {b} × {L} ({grade}), fillet {w}",
    "; refuerzo de la sección neta: {n} barras de {t} × {b} × {L} ({grade}), filete {w}":
        "; net section reinforcement: {n} bars {t} × {b} × {L} ({grade}), fillet {w}",
    "Desde el fin de la ranura o el último perno": "From the end of the slot or the last bolt",
    "Soldadura cartela-placa base SCBF: 0.6 RyFy tp/αs":
        "SCBF gusset-to-base-plate weld: 0.6 RyFy tp/αs",
    "Soldadura cartela-columna SCBF: 0.6 RyFy tp/αs":
        "SCBF gusset-to-column weld: 0.6 RyFy tp/αs",
    "Use un arriostre de mayor radio de giro o reduzca su longitud no arriostrada.":
        "Use a brace with a larger radius of gyration or reduce its unbraced length.",
    "Aleje la punta del arriostre de la línea de restricción de la cartela al menos 2 veces su "
    "espesor.":
        "Move the brace end at least twice the gusset thickness away from the restraint line of "
        "the gusset.",
    "Aumente el filete de la cartela a la placa para desarrollar 0.6 RyFy tp (AISC 341-22 "
    "F2.6c.4).":
        "Increase the gusset-to-plate fillet to develop 0.6 RyFy tp (AISC 341-22 F2.6c.4).",
    "Aumente el filete de la cartela a la columna para desarrollar 0.6 RyFy tp (AISC 341-22 "
    "F2.6c.4).":
        "Increase the gusset-to-column fillet to develop 0.6 RyFy tp (AISC 341-22 F2.6c.4).",
    "ranurado, 4 filetes de {w} × {l}":
        "slotted, 4 fillets of {w} × {l}",
    "{n} pernos de {d} ({grade})":
        "{n} bolts of {d} ({grade})",
    "soldada a la placa y a la columna":
        "welded to the plate and the column",
    "soldada solo a la placa":
        "welded to the plate only",
    "{section} ({grade}) a {angle}° de la horizontal, {joint}; cartela de {t} ({ggrade}), "
    "{fixed}":
        "{section} ({grade}) at {angle}° from the horizontal, {joint}; gusset {t} ({ggrade}), "
        "{fixed}",
    "Use un perfil de arriostre de mayor área.":
        "Use a brace section of larger area.",
    "Use un perfil de mayor área o alargue la unión (filetes más largos o más pernos por línea) "
    "para mejorar el factor U.":
        "Use a section of larger area or lengthen the joint (longer fillets or more bolts per "
        "line) to improve the factor U.",
    "Alargue los filetes del HSS sobre la ranura o aumente su tamaño.":
        "Lengthen the HSS fillets along the slot or increase their size.",
    "Alargue los filetes del HSS sobre la ranura.":
        "Lengthen the HSS fillets along the slot.",
    "Alargue los filetes del HSS o aumente el espesor de la cartela.":
        "Lengthen the HSS fillets or increase the gusset thickness.",
    "Agregue pernos o use un diámetro o grado mayor.":
        "Add bolts or use a larger diameter or grade.",
    "Agregue pernos, use un diámetro mayor o aumente el espesor de la cartela.":
        "Add bolts, use a larger diameter or increase the gusset thickness.",
    "Agregue pernos por línea o aumente la distancia al extremo del ángulo.":
        "Add bolts per line or increase the distance to the end of the angle.",
    "Aumente el espesor de la cartela o alargue la unión.":
        "Increase the gusset thickness or lengthen the joint.",
    "Aumente el espesor de la cartela o acerque la unión a la esquina (menor punta) para "
    "acortar las longitudes de Thornton.":
        "Increase the gusset thickness or move the joint closer to the corner (shorter tip) to "
        "shorten the Thornton lengths.",
    "Aumente el filete de la cartela a la placa o alargue la cartela sobre la placa.":
        "Increase the gusset-to-plate fillet or lengthen the gusset along the plate.",
    "Aumente el filete de la cartela a la columna o aumente su altura.":
        "Increase the gusset-to-column fillet or the gusset height.",
    "Aumente el espesor de la cartela o alargue su borde sobre la placa.":
        "Increase the gusset thickness or lengthen its edge on the plate.",
    "Aumente el espesor de la cartela o su altura junto a la columna.":
        "Increase the gusset thickness or its height along the column.",
    "Alargue el borde de la cartela sobre la columna o agregue una placa de refuerzo del alma.":
        "Lengthen the gusset edge on the column or add a web doubler plate.",
    "Alargue el borde de la cartela sobre la columna o agregue rigidizadores del alma.":
        "Lengthen the gusset edge on the column or add web stiffeners.",
    "Agrande la cartela (largo, altura o bordes) para que contenga la unión.":
        "Enlarge the gusset (length, height or edges) so that it contains the joint.",
    "Aumente la punta del arriostre para separarlo de la placa y de la columna.":
        "Increase the brace tip to keep it clear of the plate and the column.",
    "Agrande la placa base en la dirección del arriostre o acorte la cartela.":
        "Enlarge the base plate in the direction of the brace or shorten the gusset.",
    "Mueva los anclajes fuera del plano de la cartela (más separación entre anclajes) o reduzca "
    "la arandela.":
        "Move the anchors off the gusset plane (wider anchor spacing) or use a smaller washer.",
    "Revise la separación y las distancias a los bordes de los pernos (AISC 360-22 J3.4 a J3.6).":
        "Review the bolt spacing and edge distances (AISC 360-22 J3.4 to J3.6).",
    "Aumente el tamaño o el largo del filete (J2.2b).":
        "Increase the fillet size or length (J2.2b).",
    "Cartela: deformación plástica equivalente (FEM)":
        "Gusset: equivalent plastic strain (FEM)",
    "Soldadura cartela-placa base (FEM, punto más solicitado)":
        "Gusset-to-base plate weld (FEM, most stressed point)",
    "Soldadura cartela-columna (FEM, punto más solicitado)":
        "Gusset-to-column weld (FEM, most stressed point)",
    "Holgura del arriostre a la placa base y a la columna":
        "Clearance of the brace to the base plate and the column",
    "Arriostre {face}": "Brace {face}",
    # braces at the base plate: page Geometría › Arriostres
    "Arriostre en la cara {face}": "Brace on face {face}", "Arriostres": "Braces",
    "Arriostre": "Brace", "Cartela": "Gusset", "Pernos del arriostre": "Brace bolts",
    "Cargas del arriostre": "Brace loads", "(por defecto)": "(default)",
    "Arriostres diagonales que llegan a la placa base mediante una cartela, uno por cara de "
    "la columna. Su fuerza se suma a la de la columna en cada combinación y la cartela, sus "
    "soldaduras y la unión del arriostre se verifican por separado (AISC 360-22, Manual "
    "16.ª ed. Parte 13).":
        "Diagonal braces that reach the base plate through a gusset, one per face of the "
        "column. Their force is added to the column force in each combination, and the "
        "gusset, its welds and the brace joint are checked separately (AISC 360-22, Manual "
        "16th ed. Part 13).",
    "Fuerza axial del arriostre en cada caso de carga (tracción +). Se combina con los "
    "mismos factores que las fuerzas de la columna.":
        "Axial force of the brace in each load case (tension +). It is combined with the "
        "same factors as the column forces.",
    "Fuerza axial": "Axial force",
    "Tubo HSS o PIPE ranurado y soldado": "Slotted and welded HSS or pipe",
    "Ángulo simple apernado": "Bolted single angle",
    "Ángulo doble apernado": "Bolted double angle",
    "Ángulo con la horizontal (°)": "Angle from the horizontal (°)",
    "Entre 15° y 75°": "Between 15° and 75°",
    "HSS, PIPE o W del catálogo AISC; para ángulos, el perfil de UN ángulo":
        "HSS, pipe or W of the AISC catalog; for angles, the shape of ONE angle",
    "Vacío: A500 Gr. C para HSS, A36 para ángulos y A992 para W":
        "Empty: A500 Gr. C for HSS, A36 for angles and A992 for W",
    "A992 en las T; en los ángulos, el de la cartela":
        "A992 in tees; in angles, that of the gusset",
    "Espacio entre el arriostre y la tuerca de los anclajes":
        "Room between the brace and the nut of the anchors",
    "Aleje la punta del arriostre o mueva los anclajes: la tuerca queda sin espacio bajo el "
    "arriostre o sus piezas.":
        "Move the tip of the brace farther or move the anchors: the nut has no room under the "
        "brace or its parts.",
    "Arriostre sísmico: relación ancho a espesor (tabla D1.1a)":
        "Seismic brace: width-to-thickness ratio (Table D1.1a)",
    "Arriostre W sísmico: relación altura a espesor del alma (tabla D1.1a)":
        "Seismic W-shape brace: depth-to-thickness ratio of the web (Table D1.1a)",
    "Punta (desde el punto de trabajo)": "Tip (from the work point)",
    "Distancia del punto de trabajo al extremo del arriostre, a lo largo de su eje; en un W, al "
    "extremo de sus piezas":
        "Distance from the work point to the end of the brace, along its axis; in a W shape, to "
        "the end of its parts",
    "e_b del punto de trabajo": "e_b of the work point",
    "Profundidad del punto de trabajo bajo la cara superior de la placa base":
        "Depth of the work point below the top face of the base plate",
    "Distancia al extremo del ángulo": "Distance to the end of the angle",
    "Filete del HSS a la cartela": "Fillet of the HSS to the gusset",
    "Largo de cada filete (l)": "Length of each fillet (l)",
    "Holgura de la ranura": "Slot clearance",
    "Ancho de la ranura menos el espesor de la cartela":
        "Slot width minus the gusset thickness",
    "Largo sobre la placa base": "Length on the base plate",
    "Borde más allá de la unión": "Edge beyond the joint",
    "Borde a cada lado de la unión": "Edge on each side of the joint",
    "Recorte de esquina": "Corner clip", "Soldada a la columna": "Welded to the column",
    "Solo en las caras ±x de una columna I; en otro caso va a la placa sola":
        "Only on faces ±x of an I-column; otherwise it goes to the plate only",
    "Separación a la columna": "Gap to the column",
    "Si no está soldada a la columna": "If not welded to the column",
    "Filete a la placa base": "Fillet to the base plate",
    "Filete a la columna": "Fillet to the column",
    "K de la franja de Whitmore": "K of the Whitmore strip",
    "Hilos": "Threads",
    "N: hilos incluidos en el plano de corte; X: excluidos":
        "N: threads included in the shear plane; X: excluded",
    "Pernos por línea": "Bolts per line", "Líneas de gramil": "Gage lines", "Paso": "Pitch",
    "Distancia entre líneas": "Distance between lines",
    "Gramil desde el talón": "Gage from the heel", "0: la mitad del ala": "0: half the leg",
    "Del perno más cercano al punto de trabajo al extremo del ángulo":
        "From the bolt nearest the work point to the end of the angle",
    # ribbon: tabs, groups and buttons
    "Proyecto": "Project", "Geometría": "Geometry", "Cargas": "Loads", "Análisis": "Analysis",
    "Verificación": "Checks", "Reporte": "Report", "Ayuda": "Help",
    "Archivo": "File", "Nuevo": "New", "Abrir": "Open", "Guardar": "Save",
    "Guardar como": "Save as", "Unidades y normas": "Units and codes",
    "Unidades de presentación": "Display units", "Normas": "Codes",
    "Componentes": "Components", "Columna": "Column", "Placa": "Plate", "Anclajes": "Anchors",
    "Concreto": "Concrete", "Soldadura": "Weld", "Rigidizadores": "Stiffeners",
    "Vista": "View", "Modelo": "Model", "Malla": "Mesh", "Casos": "Cases",
    "Combinaciones": "Combinations", "Ajustes": "Settings", "Generar malla": "Generate mesh",
    "Resolver": "Solve", "Detener": "Stop", "Resultados": "Results",
    "Combinación": "Combination", "Resultado": "Result", "Deformada": "Deformed shape",
    "Verificaciones": "Checks", "Resumen": "Summary", "Ver en 3D": "Show in 3D",
    "Memoria de cálculo": "Calculation report", "Generar": "Generate",
    "Exportar PDF": "Export PDF", "Apariencia": "Appearance", "Idioma": "Language",
    "Tema": "Theme", "Claro": "Light", "Oscuro": "Dark", "Manual": "Manual",
    "Acerca de": "About",
    "Resuelve las combinaciones marcadas en Cargas": "Solves the combinations ticked in Loads",
    "Abre el reporte completo en el navegador": "Opens the full report in the browser",
    "Manual de uso, verificaciones y validación": "User manual, checks and validation",
    # docks and tables
    "Propiedades": "Properties", "Registro del solver": "Solver log",
    "Demanda": "Demand", "Capacidad": "Capacity", "Ratio": "Ratio", "Estado": "Status",
    "Referencia": "Reference", "Cumple": "OK", "No cumple": "Not OK", "No rige": "Not governing",
    "Símbolo": "Symbol", "Expresión": "Expression", "Valor": "Value", "Dato": "Item",
    # status bar and log
    "Datos no válidos: {error}": "Invalid data: {error}",
    "Los resultados están desactualizados: cambió la geometría, las cargas o los ajustes. "
    "Vuelva a resolver.": "The results are out of date: the geometry, loads or settings "
                          "changed. Solve again.",
    "Gobierna: {check}, ratio {ratio} ({combo})": "Governs: {check}, ratio {ratio} ({combo})",
    "Listo. Sin resultados: use Análisis › Resolver.": "Ready. No results: use Analysis › Solve.",
    "No se pudo mallar: {error}": "Meshing failed: {error}",
    "Malla actual: {nodes} nodos y {elements} hexaedros (tamaño fino {size} mm).":
        "Current mesh: {nodes} nodes and {elements} hexahedra (fine size {size} mm).",
    "Malla: {nodes} nodos, {elements} hexaedros. Salida: {out}":
        "Mesh: {nodes} nodes, {elements} hexahedra. Output: {out}",
    "{name}: falló. {msg}": "{name}: failed. {msg}", "Análisis detenido.": "Analysis stopped.",
    "{name}: resolviendo con CalculiX…": "{name}: solving with CalculiX…",
    "convergió": "converged", "NO convergió ({pct} % de la carga)":
        "did NOT converge ({pct} % of the load)",
    " en {s} s. Tracción total en anclajes {t}, compresión {c}, equilibrio {e} %.":
        " in {s} s. Total anchor tension {t}, compression {c}, equilibrium {e} %.",
    " Gobierna {check}: {ratio}.": " Governs {check}: {ratio}.",
    "Marque al menos una combinación en la pestaña Cargas.":
        "Tick at least one combination in the Loads tab.",
    "Primero resuelva el modelo.": "Solve the model first.",
    "Generando los gráficos del reporte…": "Rendering the report figures…",
    "Reporte escrito en {path}": "Report written to {path}", "PDF escrito en {path}":
        "PDF written to {path}",
    "Cambios sin guardar": "Unsaved changes",
    "El proyecto tiene cambios sin guardar. ¿Descartarlos?":
        "The project has unsaved changes. Discard them?",
    "Abrir proyecto": "Open project", "Guardar proyecto": "Save project",
    "Proyecto OpenConex (*.ocnx *.json)": "OpenConex project (*.ocnx *.json)",
    "Proyecto OpenConex (*.ocnx)": "OpenConex project (*.ocnx)",
    "No se pudo abrir {path}:\n{error}": "Could not open {path}:\n{error}",
    "El idioma se aplica a toda la ventana.": "The language applies to the whole window.",
    # project tree
    "por coordenadas": "by coordinates", "{n} de {d}": "{n} of {d}",
    "filete mínimo": "minimum fillet", "ninguno": "none", "sin resolver": "not solved",
    "no convergió": "did not converge", "ratio máx. {ratio}": "max. ratio {ratio}",
    " (desactualizado)": " (out of date)", "sin título": "untitled",
    "proyecto no válido": "invalid project",
    # check detail
    "Combinación {name}. Referencia: {clause}.": "Combination {name}. Reference: {clause}.",
    "Demanda {d}, capacidad {c}, ratio <b>{r}</b>:": "Demand {d}, capacity {c}, ratio <b>{r}</b>:",
    "cumple": "OK", "no cumple": "not OK",
    "El reporte completo muestra las fórmulas con notación matemática.":
        "The full report shows the formulas in mathematical notation.",
    "<p>No hay verificaciones todavía. Resuelva el modelo en la pestaña Análisis.</p>":
        "<p>No checks yet. Solve the model in the Analysis tab.</p>",
    # forms
    "Perfil AISC": "AISC shape", "Acero": "Steel", "Largo N (dirección del peralte)":
        "Length N (along the depth)", "Ancho B": "Width B", "Espesor tp": "Thickness tp",
    "Diámetro": "Diameter", "Grado": "Grade", "Anclajes por lado": "Anchors per side",
    "Distancia f del eje a cada fila": "Distance f from the axis to each row",
    "Separación entre los extremos de la fila": "Spacing between the outer rods of a row",
    "Empotramiento hef": "Embedment hef", "Arandelas soldadas, espesor":
        "Welded plate washers, thickness",
    "Resistencia f'c": "Strength f'c", "Relación A2/A1": "Ratio A2/A1",
    "Pedestal, largo": "Pedestal, length", "Pedestal, ancho": "Pedestal, width",
    "Espesor de mortero": "Grout thickness", "Concreto fisurado": "Cracked concrete",
    "Fricción μ (verificación)": "Friction μ", "Tamaño del filete": "Fillet size",
    "Electrodo": "Electrode",
    "W, M, S, HP, HSS y Pipe del catálogo AISC": "W, M, S, HP, HSS and Pipe of the AISC catalog",
    "Vacío: sin arandelas soldadas y el cortante va por fricción":
        "Empty: no welded washers, the shear goes by friction",
    "Vacío: concreto sin bordes cercanos": "Empty: concrete without near edges",
    "Vacío: filete mínimo de la Tabla J2.4": "Empty: minimum fillet of Table J2.4",
    "Vacío: mínimo de la Tabla J2.4": "Empty: minimum of Table J2.4",
    "valor con unidad, p. ej. 22 in o 560 mm": "value with unit, e.g. 22 in or 560 mm",
    "Refuerzo del pedestal": "Pedestal reinforcement",
    "Barras longitudinales": "Longitudinal bars", "Diámetro de barra": "Bar diameter",
    "fy del refuerzo": "Reinforcement fy",
    "Recubrimiento libre a estribos": "Clear cover to the ties",
    "Barras con gancho arriba": "Bars hooked at the top", "Terminación arriba": "Top end",
    "90": "90° hook", "180": "180° hook", "recta": "straight",
    "Gancho estándar de 90° o de 180°, o barra recta":
        "Standard 90° or 180° hook, or straight bar", "Diámetro de estribo": "Tie diameter",
    "Separación de estribos": "Tie spacing", "Ramas por estribo": "Legs per tie",
    "Estribos superiores que toman cortante": "Top ties taking shear",
    "Altura del pedestal": "Pedestal height",
    "Se reparten por igual en el perímetro": "Spread evenly along the perimeter",
    "Estribos cerca del tope que encierran los anclajes":
        "Ties near the top enclosing the anchors",
    "El cortante suma V·h al momento en la base del pedestal":
        "The shear adds V·h to the moment at the base of the pedestal",
    "Disposición": "Layout", "Cantidad (radial)": "Count (radial)",
    "Largo desde la cara de la columna": "Length from the column face",
    "Alto junto a la columna": "Height at the column", "Alto en el extremo libre":
        "Height at the free end", "Espesor": "Thickness",
    "Perfiles W: en línea con el alma o tres por patín. Tubos: radial":
        "W shapes: in line with the web or three per flange. Tubes: radial",
    "alma": "web", "alma y bordes": "web and edges", "bordes": "edges only",
    "radial": "radial",
    "Posiciones por coordenadas": "Positions by coordinates",
    "x a lo largo del peralte de la columna, y a lo largo del patín, desde el centro de la "
    "placa": "x along the column depth, y along the flange, from the plate centre",
    "Agregar": "Add", "Quitar": "Remove", "Agregar caso": "Add case", "Quitar caso": "Remove case",
    "<b>Casos de carga</b> (valores con unidad, p. ej. 100 kip)":
        "<b>Load cases</b> (values with unit, e.g. 100 kip)",
    "<b>Combinaciones</b> (marque las que se resuelven)":
        "<b>Combinations</b> (tick the ones to solve)",
    "Combinaciones ASCE 7:": "ASCE 7 combinations:", "Caso": "Case", "Tipo": "Type",
    "P (compresión +)": "P (compression +)", "M (eje fuerte)": "M (strong axis)",
    "V eje débil": "V weak axis", "M eje débil": "M weak axis", "Método": "Method",
    "<b>Ajustes de malla y análisis</b>": "<b>Mesh and analysis settings</b>",
    "automático": "automatic", "Tamaño fino de malla": "Fine mesh size",
    "Tamaño de elemento junto a la columna y los agujeros. Automático: el menor espesor entre "
    "la pared de la columna y la placa.": "Element size next to the column and the holes. "
                                         "Automatic: the thinner of column wall and plate.",
    "Capas en el espesor de la placa": "Layers through the plate", "Hilos de CalculiX":
        "CalculiX threads", "Tuercas de nivelación": "Leveling nuts",
    "Los anclajes también toman compresión": "The anchors also take compression",
    "Límite de deformación plástica": "Plastic strain limit",
    "Visor 3D desactivado": "3D view disabled",
    "Modelo: {nodes} nodos, {elements} hexaedros": "Model: {nodes} nodes, {elements} hexahedra",
    "Resultados {combo}: {field}": "Results {combo}: {field}",
    "Llave de cortante": "Shear lug", "Dirección del cortante que resiste":
        "Direction of the shear it resists", "strong": "strong axis", "weak": "weak axis",
    "both": "both (cruciform)", "Ancho de la llave": "Lug width",
    "Empotramiento bajo el mortero": "Embedment below the grout",
    "Filete a la placa (ambas caras)": "Fillet to the plate (both faces)",
    "Eje fuerte: cortante a lo largo de N (la llave va a lo largo de B). Ambas: llave en cruz":
        "Strong axis: shear along N (the lug runs along B). Both: cruciform lug",
    "Fuerzas en anclajes": "Anchor forces", "Anclaje": "Anchor", "Axial": "Axial",
    "Cortante Vx": "Shear Vx", "Cortante Vy": "Shear Vy", "Cortante total": "Total shear",
    "N = {n} {u}": "N = {n} {u}", "sí": "yes",
    "La columna {col} no resiste las cargas de {combo}: uso plástico {u} (cortante {v}, "
    "axial y flexión {m}). El tramo de columna del modelo fluye por completo y CalculiX no "
    "puede converger. Revise el perfil o las cargas.":
        "Column {col} cannot carry the loads of {combo}: plastic usage {u} (shear {v}, axial "
        "and bending {m}). The modelled column stub yields completely and CalculiX cannot "
        "converge. Check the section or the loads.",
    "En {combo} hay cortante sin compresión: no hay fricción. Sin llave de cortante ni "
    "arandelas soldadas, el modelo supone que los anclajes toman el cortante después de "
    "deslizar la placa en los agujeros (DG1).":
        "In {combo} there is shear without compression: no friction. Without a shear lug or "
        "welded washers, the model assumes the anchors take the shear after the plate slides "
        "in the holes (DG1).",
    "Aviso: {msg}": "Warning: {msg}",
    "Reporte sin gráficos: el visor 3D (OpenGL) no está disponible.":
        "Report without figures: the 3D viewer (OpenGL) is not available.",
    "No se pudieron generar los gráficos del reporte: {error}":
        "The report figures could not be generated: {error}",
    "Filas frente al eje débil": "Rows facing the weak axis",
    "Sin marcar: las dos filas en x = ±f, frente a los patines (eje fuerte). Marcada: las filas en y = ±f, frente al eje débil, con los anclajes por lado repartidos a lo largo de N":  # noqa: E501
        "Unticked: the two rows at x = ±f, facing the flanges (strong axis). Ticked: the rows at y = ±f, facing the weak axis, with the anchors per side spread along N",  # noqa: E501
    "Malla actual: {nodes} nodos y {elements} hexaedros (tamaño fino {size}).":
        "Current mesh: {nodes} nodes and {elements} hexahedra (fine size {size}).",
    "{n} barras de {d}, estribos de {t} cada {s}, fy = {fy}":
        "{n} bars of {d}, ties of {t} every {s}, fy = {fy}",
    "{n} por anclaje de {d}, patas a {o} del anclaje, largo {L}, fy = {fy}":
        "{n} per anchor of {d}, legs at {o} from the anchor, length {L}, fy = {fy}",
    "cabeza de la columna {d}": "column top {d}",
    "Cortante de anclajes a través del mortero": "Anchor shear through the grout pad",
    "ACI 17.7.1.2.1: con mortero bajo la placa la resistencia del acero a cortante se multiplica por 0.80":  # noqa: E501
        "ACI 17.7.1.2.1: with grout under the plate the steel shear strength is multiplied by 0.80",
    'Exportar Word':
        'Export Word',
    'Word escrito en {path}':
        'Word file written to {path}',
    'Desarrollo de las verificaciones':
        'Check calculations',
    'Elevación acotada':
        'Dimensioned elevation',
    'Planta acotada':
        'Dimensioned plan',
    'Planta y elevación acotadas':
        'Dimensioned plan and elevation',
    'Cliente':
        'Client',
    'Conexión':
        'Connection',
    'Fecha':
        'Date',
    'Ingeniero':
        'Engineer',
    'Número de proyecto':
        'Project number',
    'Revisión':
        'Revision',
    'Columna {name} — {grade}':
        'Column {name} — {grade}',
    "Concreto f'c = {fc}":
        "Concrete f'c = {fc}",
    'Filete {w} a ambos lados del rigidizador':
        '{w} fillet on both sides of the stiffener',
    'Llave de cortante PL {w} × {t}, empotrada {e} — {grade}':
        'Shear lug PL {w} × {t}, embedded {e} — {grade}',
    'Memoria de cálculo: {name}':
        'Calculation report: {name}',
    'Mortero de nivelación {t}':
        'Grout {t}',
    "Pedestal {n} × {b}, f'c = {fc}":
        "Pedestal {n} × {b}, f'c = {fc}",
    'Placa base {n} × {b} × {t} — {grade}':
        'Base plate {n} × {b} × {t} — {grade}',
    'Soldadura de filete {w} ({e}) todo alrededor':
        '{w} fillet weld ({e}) all around',
    'Soldadura de penetración completa (CJP) columna-placa':
        'Complete-joint-penetration (CJP) column-to-plate weld',
    '{n} anclajes Ø {d} — {grade}, hef = {hef}':
        '{n} anchors Ø {d} — {grade}, hef = {hef}',
    '{n} rigidizadores PL {t} — {grade}':
        '{n} stiffeners PL {t} — {grade}',
    'Ficha':
        'Title block',
    'Identificación':
        'Identification',
    'Memoria editable en Word (.docx)':
        'Editable report in Word (.docx)',
    'Proyecto, conexión, ingeniero y revisión que encabezan el reporte':
        'Project, connection, engineer and revision at the head of the report',
    'Nombre de la conexión':
        'Connection name',
    'Por ejemplo: Placa base PB-1, eje A-3':
        'For example: Base plate BP-1, grid A-3',
    'Vacío: la fecha del día del reporte':
        'Empty: the date the report is generated',
    'Soldadura CJP columna-placa: metal base de la pared (punto más solicitado)':
        'CJP column-to-plate weld: base metal of the wall (most stressed point)',
    'Con penetración completa resiste la pared de la columna: aumentar su espesor o su grado de acero, o agregar rigidizadores que repartan la carga.':  # noqa: E501
        'With complete joint penetration the column wall governs: increase its thickness or steel grade, or add stiffeners that spread the load.',  # noqa: E501
    'Penetración completa (CJP)':
        'Complete joint penetration (CJP)',
    'Soldadura columna-placa de penetración completa: la resistencia es la del metal base de la pared de la columna (AISC Tabla J2.5) y no se usa el tamaño del filete':  # noqa: E501
        'Complete-joint-penetration column-to-plate weld: the strength is that of the base metal of the column wall (AISC Table J2.5) and the fillet size is not used',  # noqa: E501
    'Perfiles W: en línea con el alma, solo en los bordes de los patines o ambos. Cruciformes: en línea con las dos almas. Tubos rectangulares: al centro de cada cara, junto a las esquinas (bordes), ambos, o en diagonal en las esquinas (radial). Tubos circulares: radial':  # noqa: E501
        'W-shapes: in line with the web, only at the flange edges, or both. Cruciform: in line with both webs. Rectangular tubes: at the middle of each face, next to the corners (edges), both, or diagonal at the corners (radial). Round tubes: radial',  # noqa: E501
    'Cada combinación necesita al menos un factor distinto de cero.':
        'Every combination needs at least one non-zero factor.',
    'Cada combinación necesita un nombre.':
        'Every combination needs a name.',
    'Comb':
        'Comb',
    'Combinaciones de carga':
        'Load combinations',
    'Hay combinaciones con el mismo nombre.':
        'Several combinations have the same name.',
    'Incluir las combinaciones generadas de ASCE 7':
        'Include the generated ASCE 7 combinations',
    'Las combinaciones ASCE 7 se generan solas a partir de los tipos de caso. Para cambiar sus factores, cópielas como combinaciones propias y desmarque las generadas. Un factor negativo invierte el caso; una celda vacía o 0 lo omite.':  # noqa: E501
        'The ASCE 7 combinations are generated from the case types. To change their factors, copy them as your own combinations and untick the generated ones. A negative factor reverses the case; an empty cell or 0 leaves it out.',  # noqa: E501
    'Sin combinaciones: incluya las de ASCE 7 o defina alguna propia.':
        'No combinations: include the ASCE 7 ones or define your own.',
    'factor no válido en {name}, caso {case}: {text}':
        'invalid factor in {name}, case {case}: {text}',
    'Combinaciones propias con sus factores, o copia editable de las de ASCE 7':
        'Your own combinations with their factors, or an editable copy of the ASCE 7 ones',
    'Editar combinaciones…':
        'Edit combinations…',
    'Editar combinaciones':
        'Edit combinations',
    'Factores':
        'Factors',
    'Subir':
        'Move up',
    'Bajar':
        'Move down',
    'Copiar las de ASCE 7':
        'Copy the ASCE 7 ones',
    'Agrega las combinaciones generadas como combinaciones propias editables':
        'Adds the generated combinations as your own editable combinations',
    'Tubos circulares: rigidizadores alrededor. Tubos rectangulares: 4 en las esquinas, o 8 con uno más al centro de cada cara':  # noqa: E501
        'Round tubes: stiffeners all around. Rectangular tubes: 4 at the corners, or 8 with one more at the middle of each face',  # noqa: E501
    'Planta: dimensiones de la placa y del arreglo de anclajes':
        'Plan: dimensions of the plate and of the anchor layout',
    'Centrar':
        'Fit',
    'Cotas':
        'Dimensions',
    'Dimensiones de la placa y del arreglo de anclajes':
        'Dimensions of the plate and of the anchor layout',
    'Frente':
        'Front',
    'Isométrica':
        'Isometric',
    'Lateral':
        'Side',
    'Planta':
        'Plan',
    'Número de cada anclaje en posiciones libres (por coordenadas), como en la tabla de anclajes y en la de fuerzas':  # noqa: E501
        'Number of every anchor at free positions (by coordinates), as in the anchor table and the anchor forces table',  # noqa: E501
    'Números de anclaje':
        'Anchor numbers',
    'Acercar':
        'Zoom in',
    'Alejar':
        'Zoom out',
    'Centrar el modelo y ajustarlo a la vista':
        'Center the model and fit it to the view',
    'Vista isométrica':
        'Isometric view',
    'Vista en planta (desde arriba)':
        'Plan view (from above)',
    'Vista de frente (plano x-z)':
        'Front view (x-z plane)',
    'Vista lateral (plano y-z)':
        'Side view (y-z plane)',
    'Perfiles W: en línea con el alma o tres por patín. Cruciformes: en línea con las dos almas. Tubos rectangulares: al centro de cada cara, tres por cara o en diagonal en las esquinas (radial). Tubos circulares: radial':  # noqa: E501
        'W-shapes: in line with the web or three per flange. Cruciform: in line with both webs. Rectangular tubes: at the middle of each face, three per face or diagonal at the corners (radial). Round tubes: radial',  # noqa: E501
    "Resuelto con la malla rápida: las fuerzas en anclajes y el aplastamiento difieren menos de 3 % de la malla normal, pero la soldadura columna-placa puede quedar hasta 10 % por debajo y la deformación plástica bastante por debajo. Confirme con la malla normal antes de la memoria final.":  # noqa: E501
        "Solved with the fast mesh: anchor forces and bearing differ by less than 3 % from the normal mesh, but the column-to-plate weld may come out up to 10 % low and the plastic strain well below. Confirm with the normal mesh before the final report.",  # noqa: E501
    'Deteniendo CalculiX…':
        'Stopping CalculiX…',
    'Malla rápida.':
        'Fast mesh.',
    'Malla rápida (prioriza el tiempo de solución)':
        'Fast mesh (favours solution time)',
    'Sigue siendo automática, con elementos de unas dos veces el tamaño normal en la placa y tres capas en su espesor. En los ejemplos tardó entre un quinto y la mitad del tiempo (más ahorro cuanto más grande el modelo); anclajes y aplastamiento cambian menos de 3 %, la soldadura hasta 10 % por debajo. Útil para tantear; para la memoria final use la malla normal.':  # noqa: E501
        'Still automatic, with elements about twice the normal size in the plate and three layers through it. In the examples it took between a fifth and half of the time (more savings on larger models); anchors and bearing change by less than 3 %, the weld comes out up to 10 % low. Useful for trial designs; use the normal mesh for the final report.',  # noqa: E501
    'Análisis terminado.':
        'Analysis finished.',
    'CalculiX no convergió: se reintenta con la ley de anclaje suavizada':
        'CalculiX did not converge: retrying with the softened anchor law',
    'Cancelando…':
        'Cancelling…',
    'Cancelar':
        'Cancel',
    'Cerrar':
        'Close',
    'Combinación {i} de {n}: {name}':
        'Combination {i} of {n}: {name}',
    'El análisis sigue; el avance queda en la barra de estado':
        'The analysis goes on; the progress stays in the status bar',
    'Iteración {i} del incremento siguiente; residuo de fuerza máximo {r} N':
        'Iteration {i} of the next increment; largest residual force {r} N',
    'Malla de {elements} hexaedros y {nodes} nodos; {n} combinaciones; CalculiX con {t} hilos.':
        'Mesh of {elements} hexahedra and {nodes} nodes; {n} combinations; CalculiX with {t} threads.',  # noqa: E501
    'Ocultar':
        'Hide',
    'Paso {step} ({load}), incremento {n}: no convergió en {it} iteraciones; se reintenta con un incremento menor':  # noqa: E501
        'Step {step} ({load}), increment {n}: did not converge in {it} iterations; retrying with a smaller increment',  # noqa: E501
    'Paso {step} ({load}), incremento {n}: {pct} % aplicado, {it} iteraciones':
        'Step {step} ({load}), increment {n}: {pct} % applied, {it} iterations',
    'Resolviendo con CalculiX':
        'Solving with CalculiX',
    'Tiempo total {t}.':
        'Total time {t}.',
    'Tiempo: {t} en esta combinación, {all} en total':
        'Time: {t} in this combination, {all} in total',
    'Total':
        'Total',
    'carga axial':
        'axial load',
    'momentos y cortantes':
        'moments and shears',
    '— {name} —':
        '— {name} —',
    'CalculiX resolviendo':
        'CalculiX solving',
    'Escribiendo el archivo de CalculiX (.inp)':
        'Writing the CalculiX input file (.inp)',
    'Generando la malla':
        'Generating the mesh',
    'Leyendo los resultados':
        'Reading the results',
    'Los datos no cambiaron: se reutiliza la solución anterior':
        'The data did not change: the previous solution is reused',
    '(malla rápida)':
        '(fast mesh)',
    'Verificaciones de AISC y ACI':
        'AISC and ACI checks',
    'Avance':
        'Progress',
    'Muestra el avance detallado de CalculiX':
        'Shows the detailed progress of CalculiX',
    'A = {a}; Mp eje fuerte = {mpy}; Mp eje débil = {mpx}':
        'A = {a}; strong-axis Mp = {mpy}; weak-axis Mp = {mpx}',
    'Acero nuevo':
        'New steel',
    'Aceros':
        'Steels',
    'Copiar del catálogo':
        'Copy from catalog',
    'Corrija el grado {name}: falta o no es válido {error}':
        'Fix the grade {name}: {error} is missing or not valid',
    'Corrija el material {name}: {error}':
        'Fix the material {name}: {error}',
    'Corrija el perfil {name}: {error}':
        'Fix the section {name}: {error}',
    'Crea un perfil armado con las dimensiones de un perfil AISC':
        'Creates a built-up section with the dimensions of an AISC shape',
    'Cruciforme (perfil W + perfil cruzado en dos T)':
        'Cruciform (W-shape + cross shape split in two tees)',
    'Cruciforme: un segundo perfil I cortado por el alma y soldado a las dos caras del alma del principal; sus patines quedan a lo largo del eje y':  # noqa: E501
        'Cruciform: a second I-shape split along its web and welded to both faces of the main web; its flanges lie along the y axis',  # noqa: E501
    'El acero {name} está en uso en el proyecto.':
        'The steel {name} is used in the project.',
    'El grado {name} está en uso en el proyecto.':
        'The grade {name} is used in the project.',
    'El perfil es la columna del proyecto: elija otra columna antes de eliminarlo.':
        'This section is the column of the project: choose another column before deleting it.',
    'En el modelo de elementos finitos los anclajes son resortes elásticos que solo trabajan a tracción (y a compresión con tuercas de nivelación); sus resistencias se usan en las verificaciones de AISC y ACI.':  # noqa: E501
        'In the finite element model the anchors are elastic springs that only work in tension (and in compression with leveling nuts); their strengths are used in the AISC and ACI checks.',  # noqa: E501
    'Esfuerzo':
        'Stress',
    'Fu debe ser al menos Fy':
        'Fu must be at least Fy',
    'Fy, Fu y E deben ser positivos':
        'Fy, Fu and E must be positive',
    'Grado de la biblioteca AISC (Tabla J3.2), solo lectura.':
        'Grade of the AISC library (Table J3.2), read only.',
    'Grado del proyecto.':
        'Grade of the project.',
    'Grado nuevo':
        'New grade',
    'Hay perfiles con el mismo nombre.':
        'Several sections have the same name.',
    'Ley constitutiva (FEM)':
        'Constitutive law (FEM)',
    'Material de la biblioteca AISC: sus resistencias son fijas; la ley del modelo de elementos finitos sí se puede cambiar.':  # noqa: E501
        'Material of the AISC library: its strengths are fixed, but its law in the finite element model can be changed.',  # noqa: E501
    'Material del proyecto: todas sus propiedades se pueden editar.':
        'Material of the project: all its properties can be edited.',
    'Materiales':
        'Materials',
    'Materiales…':
        'Materials…',
    'Módulo de endurecimiento H':
        'Hardening modulus H',
    'Perfil':
        'Section',
    'Perfil I del catálogo o armado; sus patines deben caber entre los patines del perfil principal':  # noqa: E501
        'I-shape from the catalog or built-up; its flanges must fit between the flanges of the main shape',  # noqa: E501
    'Perfil armado':
        'Built-up section',
    'Perfil cruzado':
        'Cross shape',
    'Perfil simple':
        'Single shape',
    'Perfiles I doblemente simétricos formados por tres placas soldadas, sin radios de acuerdo. Se guardan con el proyecto y aparecen en la lista de perfiles de la columna y del perfil cruzado de una cruciforme.':  # noqa: E501
        'Doubly symmetric I-shapes made of three welded plates, without fillets. They are saved with the project and appear in the section lists of the column and of the cross shape of a cruciform.',  # noqa: E501
    'Perfiles armados':
        'Built-up sections',
    'Perfiles armados…':
        'Built-up sections…',
    'Perfiles del proyecto':
        'Sections of the project',
    'Puntos (esfuerzo verdadero, deformación plástica); el primero es la fluencia con deformación plástica 0':  # noqa: E501
        'Points (true stress, plastic strain); the first one is the yield point with plastic strain 0',  # noqa: E501
    'Usar como columna':
        'Use as column',
    'W, M, S, HP, HSS y Pipe del catálogo AISC, o un perfil armado del proyecto':
        'W, M, S, HP, HSS and Pipe of the AISC catalog, or a built-up section of the project',
    'armado':
        'built-up',
    'biblioteca':
        'library',
    'copia':
        'copy',
    'deformación unitaria total':
        'total strain',
    'eje x: fuerte (a lo largo de d)':
        'x axis: strong (along d)',
    'el alma es más gruesa que el ancho del patín':
        'the web is thicker than the flange width',
    'esfuerzo':
        'stress',
    'las dimensiones deben ser positivas':
        'the dimensions must be positive',
    'los patines son más gruesos que el peralte':
        'the flanges are thicker than the depth',
    'sin curva':
        'no curve',
    'sin sección':
        'no section',
    'εp al final del escalón de fluencia':
        'εp at the end of the yield plateau',
    'εp última (en Fu para la trilineal)':
        'ultimate εp (at Fu for the trilinear law)',
    'ν, coeficiente de Poisson':
        "ν, Poisson's ratio",
    'cruciforme {main} + {cross}':
        'cruciform {main} + {cross}',
    'cruciforme {main} + {cross} ({grade})':
        'cruciform {main} + {cross} ({grade})',
    'Nombre':
        'Name',
    'Peralte d':
        'Depth d',
    'Ancho de patín bf':
        'Flange width bf',
    'Espesor de patín tf':
        'Flange thickness tf',
    'Espesor de alma tw':
        'Web thickness tw',
    'Distancia k de diseño (opcional)':
        'Design distance k (optional)',
    'Fy, fluencia mínima':
        'Fy, minimum yield stress',
    'Fu, resistencia a tracción':
        'Fu, tensile strength',
    'E, módulo de elasticidad':
        'E, modulus of elasticity',
    'Fy, fluencia (opcional)':
        'Fy, yield stress (optional)',
    'Fnt, tracción nominal':
        'Fnt, nominal tensile stress',
    'Fnv, cortante con rosca en el plano':
        'Fnv, shear stress, threads included',
    'Fnv, cortante sin rosca en el plano':
        'Fnv, shear stress, threads excluded',
    'Bilineal (endurecimiento lineal)':
        'Bilinear (linear hardening)',
    'Elastoplástica perfecta':
        'Elastic-perfectly plastic',
    'Trilineal (escalón de fluencia y endurecimiento hasta Fu)':
        'Trilinear (yield plateau and hardening up to Fu)',
    'Tabla de puntos':
        'Table of points',
    'Biblioteca':
        'Library',
    'Perfiles':
        'Sections',
    'Perfiles W armados de placas, guardados con el proyecto':
        'W-shapes built up from plates, saved with the project',
    'Aceros y grados de anclaje, con la ley constitutiva del modelo FEM':
        'Steels and anchor rod grades, with the constitutive law of the FEM model',
    'Duplicar':
        'Duplicate',
    'Eliminar':
        'Delete',
    'Agregar punto':
        'Add point',
    'Quitar punto':
        'Remove point',
    'Perfiles W: en línea con el alma o tres por patín. Cruciformes: en línea con las dos almas. Tubos: radial':  # noqa: E501
        'W-shapes: in line with the web or three per flange. Cruciform: in line with both webs. Tubes: radial',  # noqa: E501
    'Aumentar el diámetro del anclaje a {d} ({grade}).':
        'Increase the anchor diameter to {d} ({grade}).',
    'O usar un grado más resistente con el mismo diámetro: {grade}.':
        'Or use a stronger grade with the same diameter: {grade}.',
    'Aumentar el empotramiento hef a {h} como mínimo.':
        'Increase the embedment hef to at least {h}.',
    'Aumentar hef no basta con los bordes actuales (hasta 25 in.): use refuerzo de anclaje o un pedestal mayor.':  # noqa: E501
        'Increasing hef is not enough with the current edges (up to 25 in.): use anchor reinforcement or a larger pedestal.',  # noqa: E501
    'O agregar refuerzo de anclaje (barras del pedestal a menos de 0.5·hef u horquillas en U) con As ≥ {a}, desarrollado a ambos lados del cono; así el arrancamiento deja de regir.':  # noqa: E501
        'Or add anchor reinforcement (pedestal bars within 0.5·hef or U hairpins) with As ≥ {a}, developed on both sides of the cone; breakout then no longer governs.',  # noqa: E501
    'O agregar anclajes para repartir la tracción.':
        'Or add anchors to share the tension.',
    'O tomar el cortante con una llave de cortante o por fricción (sin arandelas soldadas).':
        'Or carry the shear with a shear lug or by friction (without welded washers).',
    'O separar más los anclajes o alejarlos de los bordes del pedestal.':
        'Or space the anchors further apart or away from the pedestal edges.',
    'Aumentar el área de apoyo de la cabeza embebida a {a} (por ejemplo, una placa de {s} × {s} bajo la tuerca).':  # noqa: E501
        'Increase the bearing area of the embedded head to {a} (for instance a {s} × {s} plate under the nut).',  # noqa: E501
    'O usar un diámetro de anclaje mayor (tuerca más grande).':
        'Or use a larger anchor diameter (larger nut).',
    'Alejar los anclajes del borde lateral o agrandar el pedestal; también puede reducirse hef para que no supere 2.5 veces la distancia al borde.':  # noqa: E501
        'Move the anchors away from the side edge or enlarge the pedestal; hef may also be reduced so that it does not exceed 2.5 times the edge distance.',  # noqa: E501
    'Aumentar la distancia al borde en la dirección del cortante (pedestal más grande) o el espesor del pedestal.':  # noqa: E501
        'Increase the edge distance in the direction of the shear (larger pedestal) or the pedestal depth.',  # noqa: E501
    'O agregar estribos superiores como refuerzo de anclaje a cortante con Av ≥ {a}.':
        'Or add top ties as anchor reinforcement in shear with Av ≥ {a}.',
    'O tomar el cortante con una llave de cortante.':
        'Or carry the shear with a shear lug.',
    'Aumentar el empotramiento hef a {h} aproximadamente, o separar más los anclajes.':
        'Increase the embedment hef to about {h}, or space the anchors further apart.',
    'Bajar la mayor de las dos relaciones (tracción o cortante) con las recomendaciones de su verificación; la suma debe quedar en 1.2 o menos.':  # noqa: E501
        'Lower the larger of the two ratios (tension or shear) following the advice for its check; the sum must be 1.2 or less.',  # noqa: E501
    'Aumentar el diámetro del anclaje a {d} aproximadamente.':
        'Increase the anchor diameter to about {d}.',
    'O reducir el brazo de flexión: placa más delgada o arandela soldada más delgada, o tomar el cortante con una llave.':  # noqa: E501
        'Or reduce the bending lever: thinner plate or thinner welded washer, or carry the shear with a lug.',  # noqa: E501
    'Agrandar la placa: con el mismo largo N, el ancho B debería ser de {b} aproximadamente.':
        'Enlarge the plate: with the same length N, the width B should be about {b}.',
    'O un pedestal mayor que la placa (A2/A1 = {r}, máximo 4).':
        'Or a pedestal larger than the plate (A2/A1 = {r}, at most 4).',
    "O un concreto de f'c = {fc}.":
        "Or concrete with f'c = {fc}.",
    'Aumentar el espesor de la placa a {t}.':
        'Increase the plate thickness to {t}.',
    'O acercar los anclajes a la columna, o agregar rigidizadores.':
        'Or move the anchors closer to the column, or add stiffeners.',
    'Aumentar el espesor de la placa (la deformación plástica baja rápido con el espesor) o agregar rigidizadores; vuelva a resolver.':  # noqa: E501
        'Increase the plate thickness (plastic strain drops quickly with thickness) or add stiffeners; solve again.',  # noqa: E501
    'Aumentar el tamaño del filete a {w}.':
        'Increase the fillet size to {w}.',
    'Aumentar el tamaño del filete en proporción {r} (o usar soldadura de penetración completa).':
        'Increase the fillet size by a factor of {r} (or use a complete-joint-penetration weld).',
    'O un electrodo más resistente (E80XX).':
        'Or a stronger electrode (E80XX).',
    'Aumentar el espesor del rigidizador a {t} o acortar su largo.':
        'Increase the stiffener thickness to {t} or shorten it.',
    'Rigidizadores más gruesos o más altos; vuelva a resolver.':
        'Thicker or taller stiffeners; solve again.',
    'Agregar una llave de cortante, o arandelas soldadas para que los anclajes tomen el cortante.':
        'Add a shear lug, or welded washers so that the anchors take the shear.',
    'Aumentar el refuerzo de anclaje a As ≥ {a} (más barras a menos de 0.5·hef, más horquillas o de mayor diámetro).':  # noqa: E501
        'Increase the anchor reinforcement to As ≥ {a} (more bars within 0.5·hef, more or larger hairpins).',  # noqa: E501
    'Falta largo de desarrollo sobre el cono: aumentar hef en {d} como mínimo, usar barras más delgadas o con gancho.':  # noqa: E501
        'Development length above the cone is short: increase hef by at least {d}, or use thinner or hooked bars.',  # noqa: E501
    'Alargar las patas de las horquillas en {d} como mínimo.':
        'Lengthen the hairpin legs by at least {d}.',
    'Más estribos superiores, más ramas o de mayor diámetro: Av ≥ {a}.':
        'More top ties, more legs or larger ties: Av ≥ {a}.',
    'Más barras longitudinales o de mayor diámetro, o un pedestal mayor.':
        'More or larger longitudinal bars, or a larger pedestal.',
    'Usar al menos {n} barras del diámetro actual (1 % del área).':
        'Use at least {n} bars of the current diameter (1 % of the area).',
    'Aumentar el espesor, el ancho o el empotramiento de la llave de cortante, según el estado límite.':  # noqa: E501
        'Increase the thickness, width or embedment of the shear lug, depending on the limit state.',  # noqa: E501
    'Revise los datos de este componente; la relación es {r}.':
        'Review the data of this component; the ratio is {r}.',
    'Recomendaciones':
        'Recommendations',
    'Cambios posibles para que cumpla, uno a la vez; los valores son estimaciones: vuelva a resolver después de cambiar los datos.':  # noqa: E501
        'Possible changes to make it pass, one at a time; the values are estimates: solve again after changing the data.',  # noqa: E501
    'filete':
        'fillet',
    "barra más cercana a un anclaje en tracción": "bar closest to an anchor in tension",
    "distancia máxima para contar una barra": "largest distance for a bar to count",
    "barras con": "bars with", "distancia anclaje-barra contada": "anchor to counted bar distance",
    "No rige: ninguna barra del pedestal está a menos de 0.5·hef de un anclaje en tracción; "
    "rige el arrancamiento del concreto.": "Not governing: no pedestal bar is within 0.5·hef "
        "of an anchor in tension; concrete breakout governs.",
    "no rige": "not governing",
    "{n} barras de {d}": "{n} bars of {d}",
    "Las barras longitudinales a menos de 0.5·hef de los anclajes en tracción y desarrolladas "
    "sobre el cono trabajan como refuerzo de anclaje a tracción; los estribos superiores, como "
    "refuerzo de anclaje a cortante (ACI 318-19 §17.5.2.1). Si cumplen, reemplazan al "
    "arrancamiento del concreto. Requiere las dimensiones del pedestal (Geometría › Concreto).":
        "Longitudinal bars within 0.5·hef of the anchors in tension and developed above the "
        "cone work as anchor reinforcement in tension; the top ties, as anchor reinforcement "
        "in shear (ACI 318-19 §17.5.2.1). When they work they replace concrete breakout. It "
        "needs the pedestal dimensions (Geometry › Concrete).",
    "{name}: no se resolvió porque la columna no resiste las cargas.":
        "{name}: not solved because the column cannot carry the loads.",
    "no se resolvió porque la columna no resiste las cargas.":
        "not solved because the column cannot carry the loads.",
    # 3D fields and figures
    "von Mises": "von Mises", "Deformación plástica": "Plastic strain",
    "Presión de contacto": "Contact pressure", "Desplazamiento": "Displacement",
    "Contacto [MPa]": "Contact [MPa]", "Desplazamiento [mm]": "Displacement [mm]",
    "Geometría del modelo": "Model geometry", "Malla de elementos finitos": "Finite element mesh",
    "Esfuerzo de von Mises (deformada × {s})": "von Mises stress (deformation × {s})",
    "Deformación plástica equivalente": "Equivalent plastic strain",
    "Desplazamiento total (deformada × {s})": "Total displacement (deformation × {s})",
    "Presión de contacto bajo la placa": "Contact pressure under the plate",
    "Presión de contacto en la cara opuesta": "Contact pressure on the far face",
    "Reporte editable en Word (.docx), con los mismos gráficos":
        "Editable Word report (.docx) with the same figures",
    "Modelo de elementos finitos (vista isométrica)": "Finite element model (isometric view)",
    "Malla de elementos finitos (vista isométrica)": "Finite element mesh (isometric view)",
    "Esfuerzo de von Mises (deformada × {s}): máx. {v} MPa":
        "von Mises stress (deformation × {s}): max. {v} MPa",
    "Deformación plástica equivalente: máx. {p} %": "Equivalent plastic strain: max. {p} %",
    "Presión de contacto de la {plate} sobre el concreto: máx. {p} MPa":
        "Contact pressure of the {plate} on the concrete: max. {p} MPa",
    "placa de extremo": "end plate", " de la viga 1": " of beam 1",
    "placa de extremo de la viga 2": "end plate of beam 2", "placa posterior": "back plate",
    "placa opuesta": "far plate",
    "máx. placa {p}, columna {c}": "max. plate {p}, column {c}",
    "cabeza de la columna {d} mm": "column top {d} mm", "máx. {m}, media {a}": "max. {m}, mean {a}",
    # check titles
    "Aplastamiento del concreto (bloque centrado en la resultante FEM)":
        "Concrete bearing (block centred on the FEM resultant)",
    "Deformación plástica equivalente de la placa": "Equivalent plastic strain of the plate",
    "Flexión de la placa por tracción de anclajes": "Plate bending from anchor tension",
    "Soldadura columna-placa (punto más solicitado)": "Column-to-plate weld (most loaded point)",
    "Anclaje: resistencia del acero a tracción": "Anchor: steel strength in tension",
    "Anclaje: resistencia del acero a cortante": "Anchor: steel strength in shear",
    "Concreto: arrancamiento del grupo en tracción": "Concrete: group breakout in tension",
    "Anclaje: extracción (pullout)": "Anchor: pullout",
    "Concreto: desprendimiento lateral del anclaje más cargado":
        "Concrete: side-face blowout of the most loaded anchor",
    "Concreto: desprendimiento lateral del grupo junto al borde":
        "Concrete: side-face blowout of the group along the edge",
    "Concreto: arrancamiento del grupo en cortante": "Concrete: group breakout in shear",
    "Concreto: desprendimiento por palanca del grupo (pryout)": "Concrete: group pryout",
    "Anclaje: interacción tracción y cortante": "Anchor: tension and shear interaction",
    "Cortante por fricción": "Shear by friction",
    "Pernos pasantes: aplastamiento bajo la placa frontal, arriba":
        "Through-bolts: bearing under the end plate, top",
    "Pernos pasantes: hendimiento detrás de la placa frontal, arriba":
        "Through-bolts: bursting behind the end plate, top",
    "Pernos pasantes: aplastamiento bajo la placa frontal, abajo":
        "Through-bolts: bearing under the end plate, bottom",
    "Pernos pasantes: hendimiento detrás de la placa frontal, abajo":
        "Through-bolts: bursting behind the end plate, bottom",
    "Pernos pasantes: cortante por fricción en la placa frontal":
        "Through-bolts: shear by friction at the end plate",
    "Pernos pasantes: apoyo del perno en el grout, placa frontal":
        "Through-bolts: bolt bearing on the grout, end plate",
    "Pernos pasantes: aplastamiento bajo la placa del otro lado, arriba":
        "Through-bolts: bearing under the far plate, top",
    "Pernos pasantes: hendimiento detrás de la placa del otro lado, arriba":
        "Through-bolts: bursting behind the far plate, top",
    "Pernos pasantes: aplastamiento bajo la placa del otro lado, abajo":
        "Through-bolts: bearing under the far plate, bottom",
    "Pernos pasantes: hendimiento detrás de la placa del otro lado, abajo":
        "Through-bolts: bursting behind the far plate, bottom",
    "Pernos pasantes: cortante por fricción en la placa del otro lado":
        "Through-bolts: shear by friction at the far plate",
    "Pernos pasantes: apoyo del perno en el grout, placa del otro lado":
        "Through-bolts: bolt bearing on the grout, far plate",
    "Pernos pasantes: punzonamiento de la zona de arriba":
        "Through-bolts: punching shear of the top zone",
    "Puntal y tensor: nodo de arriba": "Strut-and-tie: top node",
    "Pernos pasantes: punzonamiento de la zona de abajo":
        "Through-bolts: punching shear of the bottom zone",
    "Puntal y tensor: nodo de abajo": "Strut-and-tie: bottom node",
    "Pernos pasantes: tracción, cortante y flexión del perno con grout":
        "Through-bolts: bolt tension, shear and bending with grout",
    "Puntal y tensor: ángulo entre puntal y tensor": "Strut-and-tie: angle between strut and tie",
    "Puntal y tensor: puntal diagonal del concreto": "Strut-and-tie: diagonal concrete strut",
    "Puntal y tensor: refuerzo vertical como tensor": "Strut-and-tie: vertical bars as tie",
    "Puntal y tensor: desarrollo del tensor más allá del nodo":
        "Strut-and-tie: development of the tie past the node",
    "Muro o columna: flexocompresión junto a la conexión":
        "Wall or column: flexure and axial force next to the connection",
    "Refuerzo de anclaje a tracción (barras y horquillas)":
        "Anchor reinforcement in tension (bars and hairpins)",
    "Horquillas: desarrollo sobre el cono (doblez)":
        "Hairpins: development above the cone (bend)",
    "Horquillas: desarrollo bajo el cono (patas)": "Hairpins: development below the cone (legs)",
    "patas de horquilla con": "hairpin legs with",
    "distancia anclaje-pata": "anchor to leg distance",
    "Horquillas en U": "U hairpins", "horquillas en U": "U hairpins",
    "{n} por anclaje de {d} mm, patas a {o} mm del anclaje, largo {L} mm, fy = {fy}":
        "{n} per anchor of {d} mm, legs {o} mm from the anchor, length {L} mm, fy = {fy}",
    "Horquillas por anclaje": "Hairpins per anchor",
    "Distancia del anclaje a cada pata": "Distance from the anchor to each leg",
    "Largo de cada pata": "Length of each leg", "Recubrimiento sobre el doblez":
        "Cover above the bend",
    "Debe ser menor que 0.5·hef para que cuente": "Must be less than 0.5·hef to count",
    "Horquillas en U invertida sobre cada anclaje, con sus dos patas a cada lado del anclaje. "
    "Cuentan como refuerzo de anclaje a tracción si las patas quedan a menos de 0.5·hef y se "
    "desarrollan sobre y bajo el cono (ACI 318-19 §17.5.2.1). No requieren pedestal.":
        "Inverted U hairpins over each anchor, with one leg on each side of it. They count as "
        "anchor reinforcement in tension when the legs are within 0.5·hef and developed above "
        "and below the cone (ACI 318-19 §17.5.2.1). No pedestal is needed.",
    "Refuerzo de anclaje: desarrollo sobre el cono":
        "Anchor reinforcement: development above the cone",
    "Refuerzo de anclaje a cortante (estribos superiores)":
        "Anchor reinforcement in shear (top ties)",
    "Pedestal: flexocompresión de la sección": "Pedestal: axial force and bending",
    "Pedestal: cuantía mínima longitudinal": "Pedestal: minimum longitudinal reinforcement",
    "Anclaje: tracción, cortante y flexión (arandela soldada)":
        "Anchor: tension, shear and bending (welded washer)",
    "Llave de cortante: aplastamiento del concreto": "Shear lug: concrete bearing",
    "Rigidizadores: deformación plástica equivalente": "Stiffeners: equivalent plastic strain",
    "Rigidizadores: soldadura (punto más solicitado)": "Stiffeners: weld (most loaded point)",
    "Rigidizadores: esbeltez del borde libre": "Stiffeners: slenderness of the free edge",
    # report
    "Verificación de placa base por elementos finitos (CalculiX). Normas: {codes}. Fecha: "
    "{date}.": "Base plate check by finite elements (CalculiX). Codes: {codes}. Date: {date}.",
    "Resultado global:": "Overall result:", "Gobierna: {check} ({combo}), ratio {ratio}.":
        "Governs: {check} ({combo}), ratio {ratio}.",
    "Datos": "Input", "Geometría y malla": "Geometry and mesh",
    "Gráficos de resultados": "Result figures",
    "Combinación {name} ({method})": "Combination {name} ({method})",
    "El análisis no convergió: llegó al {pct} % de momentos y cortantes.":
        "The analysis did not converge: it reached {pct} % of the moments and shears.",
    "Resultados del modelo FEM": "Results of the FEM model",
    "Verificaciones con demandas del FEM": "Checks with FEM demands",
    "Camino analítico (OpenConex: DG1 3.ª ed., AISC 360-22, ACI 318-19)":
        "Analytical path (OpenConex: DG1 3rd ed., AISC 360-22, ACI 318-19)",
    "Mismas cargas con el método de la guía (placa rígida y bloque de esfuerzos). Entra al "
    "veredicto igual que las verificaciones con demandas del FEM: en cada verificación rige la "
    "mayor razón.": "Same loads with the method of the guide (rigid plate and stress block). "
                    "It enters the verdict like the checks with FEM demands: in each check the "
                    "larger ratio governs.",
    "Alcance y limitaciones": "Scope and limitations",
    "Las demandas de anclajes, apoyo, placa y soldadura salen del modelo FEM; las capacidades, "
    "de las fórmulas de la norma indicada en cada fila.": "The demands on anchors, bearing, "
        "plate and weld come from the FEM model; the capacities from the code formulas named "
        "in each row.",
    "El aplastamiento reparte la compresión del FEM en el mayor bloque rectangular centrado en "
    "su resultante, como el bloque de esfuerzos de la guía. La presión media y el pico del "
    "modelo se informan aparte: el concreto del modelo es elástico y no redistribuye. Si la "
    "resultante cae en la última fila de elementos (placa inclinada sobre su borde, como con "
    "levantamiento y el par de una llave), el bloque parte del borde y debe caber en la "
    "longitud de contacto del FEM.":
        "Bearing spreads the FEM compression over the largest rectangular block centred on its "
        "resultant, like the stress block of the guide. The mean and peak pressures of the "
        "model are reported apart: the concrete of the model is elastic and does not "
        "redistribute. If the resultant falls in the outer row of elements (plate tipped onto "
        "its edge, as with uplift and the couple of a lug), the block starts at the edge and "
        "must fit in the FEM contact length.",
    "La deformación plástica de la placa usa la media por elemento y un límite de referencia "
    "configurable (5 %); AISC no fija ese límite.": "The plastic strain of the plate uses the "
        "element mean and a configurable reference limit (5 %); AISC sets no such limit.",
    "La soldadura se revisa a tracción y cortante en el punto más solicitado; la compresión se "
    "supone transmitida por contacto. Si el proyecto no da el tamaño del filete se usa el "
    "mínimo de la Tabla J2.4.": "The weld is checked for tension and shear at its most loaded "
        "point; compression is assumed to go through contact. Without a fillet size in the "
        "project the minimum of Table J2.4 is used.",
    "Las verificaciones del concreto (ACI) son de resistencia última y solo se evalúan en "
    "combinaciones LRFD.": "The concrete (ACI) checks are strength-level and are evaluated only "
                           "for LRFD combinations.",
    "Herramienta de apoyo: la responsabilidad del diseño es del profesional que lo firma.":
        "Support tool: the design is the responsibility of the engineer who signs it.",
    "FEM": "FEM", "DG1 (bloque rectangular)": "DG1 (rectangular block)",
    "Fuerzas en anclajes (FEM)": "Anchor forces (FEM)", "N.º": "No.", "Tracción": "Tension",
    "Cortante": "Shear", "Levantamiento": "Uplift",
    "Tracción total en anclajes": "Total anchor tension",
    "Compresión sobre el concreto": "Compression on the concrete",
    "Longitud de apoyo": "Bearing length", "Presión de contacto media": "Mean contact pressure",
    "Presión de contacto máxima (concreto elástico)": "Peak contact pressure (elastic concrete)",
    "von Mises máximo en la placa": "Maximum von Mises in the plate",
    "Deformación plástica en la placa (media por elemento / pico nodal)":
        "Plastic strain in the plate (element mean / nodal peak)",
    "Cortante transferido por fricción": "Shear transferred by friction",
    "Error de equilibrio vertical / de momento": "Vertical / moment equilibrium error",
    " (límite {limit})": " (limit {limit})", "Resultado FEM": "FEM result",
    "Columna_": "Column", "Fricción": "Friction", "Pedestal": "Pedestal",
    "{n} de {d} ({grade}), hef = {hef}": "{n} of {d} ({grade}), hef = {hef}",
    "{n} de {d} ({grade}) en posiciones libres, hef = {hef}":
        "{n} of {d} ({grade}) at free positions, hef = {hef}",
    "fisurado": "cracked", "no fisurado": "uncracked",
    "{nodes} nodos, {elements} hexaedros C3D8I": "{nodes} nodes, {elements} C3D8I hexahedra",
    "{n} barras de {d} mm, estribos de {t} mm cada {s} mm, fy = {fy}":
        "{n} bars of {d} mm, ties of {t} mm every {s} mm, fy = {fy}",
    # splices
    "Empalme de viga pernado": "Bolted beam splice",
    "Empalme de columna pernado": "Bolted column splice",
    "Empalme de viga soldado CJP": "CJP welded beam splice",
    "Empalme de viga con cubreplacas soldadas": "Beam splice with welded flange plates",
    "Empalme de columna soldado PJP o CJP": "PJP or CJP welded column splice",
    "Empalme de columna soldado en taller y pernado": "Shop-welded, field-bolted column splice",
    "Dos tramos de viga a tope, alas y alma con soldadura de penetración completa y "
    "agujeros de acceso. Cálculo analítico AISC 360-22 (§J1.6, Tabla J2.5).":
        "Two pieces of a beam butted, flanges and web with complete-joint-penetration welds "
        "and weld access holes. Analytic checks to AISC 360-22 (§J1.6, Table J2.5).",
    "Cubreplacas de ala soldadas con filete a los dos tramos y cubreplacas de alma "
    "pernadas. Cálculo analítico AISC 360-22 (§J2, Tabla D3.1) y Manual 16.ª ed., Partes 7 "
    "y 8.":
        "Flange plates fillet-welded to both pieces and bolted web plates. Analytic checks "
        "to AISC 360-22 (§J2, Table D3.1) and the 16th ed. Manual, Parts 7 and 8.",
    "Columna superior soldada directamente a la inferior con soldaduras de ranura de "
    "penetración parcial o completa, extremos fresados. Cálculo analítico AISC 360-22 "
    "(§J1.4, Tablas J2.3 y J2.5).":
        "Upper column welded straight to the lower one with partial or complete joint "
        "penetration groove welds, finished ends. Analytic checks to AISC 360-22 (§J1.4, "
        "Tables J2.3 and J2.5).",
    "Cubreplacas de ala soldadas en taller a la columna inferior y pernadas en obra a la "
    "superior, con rellenos. Cálculo analítico AISC 360-22 y Manual 16.ª ed., Parte 14.":
        "Flange plates shop-welded to the lower column and field-bolted to the upper one, "
        "with fillers. Analytic checks to AISC 360-22 and the 16th ed. Manual, Part 14.",
    "Longitud de cada filete longitudinal": "Length of each longitudinal fillet",
    "Por borde de la cubreplaca, a un lado del empalme":
        "Along each plate edge, on one side of the splice",
    "Cubreplacas soldadas: filete a lo largo de los bordes de la cubreplaca":
        "Welded plates: fillet along the plate edges",
    "Filete transversal en el extremo de la cubreplaca": "Transverse fillet at the plate end",
    "Extremo del miembro al inicio del filete": "Member end to the start of the fillet",
    "Vacío = 0: el filete empieza en el extremo del miembro":
        "Blank = 0: the fillet starts at the member end",
    "Soldadura de ranura": "Groove weld",
    "Penetración parcial (PJP)": "Partial joint penetration (PJP)",
    "Garganta efectiva de las alas (PJP)": "Effective throat of the flanges (PJP)",
    "Garganta efectiva del alma (PJP)": "Effective throat of the web (PJP)",
    "Según la Tabla J2.1 para el proceso y el bisel":
        "From Table J2.1 for the process and the groove",
    "Vacío o 0: el alma no se suelda": "Blank or 0: the web is not welded",
    "Largo del agujero de acceso": "Access hole length",
    "Alto del agujero de acceso": "Access hole height",
    "Solo se habilitan los datos de la configuración elegida: filetes de las cubreplacas "
    "soldadas, soldaduras de ranura de las columnas o agujeros de acceso de la viga CJP.":
        "Only the data of the chosen configuration are enabled: fillets of the welded "
        "plates, groove welds of the columns or access holes of the CJP beam.",
    "Dos tramos de viga unidos con cubreplacas de ala (exteriores y, si se quiere, "
    "interiores) y de alma, todas pernadas. Cálculo analítico AISC 360-22 y Manual 16.ª "
    "ed., Partes 7 y 11.":
        "Two pieces of a beam joined by flange plates (outer and, if wanted, inner) and web "
        "plates, all bolted. Analytic checks to AISC 360-22 and the 16th ed. Manual, Parts 7 "
        "and 11.",
    "Columna superior sobre la inferior con cubreplacas de ala pernadas, rellenos para "
    "distinto peralte, extremos fresados y cubreplacas de alma opcionales. Cálculo "
    "analítico AISC 360-22 y Manual 16.ª ed., Parte 14.":
        "Upper column on the lower one with bolted flange plates, fillers for different "
        "depths, finished ends and optional web plates. Analytic checks to AISC 360-22 and "
        "the 16th ed. Manual, Part 14.",
    "Empalmes": "Splices",
    "Miembros": "Members",
    "Cubreplacas de ala": "Flange plates",
    "Pernos de ala": "Flange bolts",
    "Cubreplacas de alma": "Web plates",
    "Pernos de alma": "Web bolts",
    "Columna superior": "Upper column",
    "Columna inferior": "Lower column",
    "Acero de las columnas": "Column steel",
    "Acero de las cubreplacas": "Plate steel",
    "Separación entre extremos": "Gap between the ends",
    "Extremos fresados (apoyo por contacto)": "Finished ends (bearing)",
    "Rellenos extendidos y desarrollados (§J5.2)": "Fillers extended and developed (§J5.2)",
    "Ancho de la cubreplaca exterior": "Width of the outer plate",
    "Espesor de la cubreplaca exterior": "Thickness of the outer plate",
    "Ancho de cada cubreplaca interior": "Width of each inner plate",
    "Espesor de las cubreplacas interiores": "Thickness of the inner plates",
    "Filas de pernos a cada lado": "Bolt rows on each side",
    "Paso entre filas": "Pitch between rows",
    "Extremo del miembro a la primera fila": "Member end to the first row",
    "Última fila al extremo de la cubreplaca": "Last row to the plate end",
    "Espesor de cada placa": "Thickness of each plate",
    "Paso vertical": "Vertical pitch",
    "Líneas a cada lado": "Lines on each side",
    "Separación entre líneas": "Spacing between lines",
    "Extremo del miembro a la primera línea": "Member end to the first line",
    "Última línea al extremo de la placa": "Last line to the plate end",
    "Lleva cubreplacas de alma": "Has web plates",
    "Empalme: {n} pernos": "Splice: {n} bolts",
    "Empalme: {n} combinaciones calculadas.": "Splice: {n} combinations computed.",
    "Empalmes: verificaciones analíticas listas; el modelo CalculiX llega en una fase "
    "posterior.": "Splices: analytic checks done; the CalculiX model comes in a later phase.",
    "La disposición de pernos no cumple los mínimos de AISC 360-22 §J3.4/§J3.5: revise el "
    "bloque {block}.": "The bolt layout does not meet the minimums of AISC 360-22 "
                       "§J3.4/§J3.5: see the block {block}.",
}

# several connections per project and the through-bolt connection in the interface
_CONNECTIONS: dict[str, str] = {
    "Conexiones": "Connections", "Agregar conexión": "Add connection",
    "Quitar conexión": "Remove connection", "Nuevo proyecto": "New project",
    "Agrega al proyecto una conexión de otro tipo, elegido con su imagen":
        "Adds a connection of another type to the project, picked from its picture",
    "Quita del proyecto la conexión seleccionada":
        "Removes the selected connection from the project",
    "¿Quitar la conexión {name} del proyecto?": "Remove connection {name} from the project?",
    "Edición": "Edit", "Deshacer": "Undo", "Rehacer": "Redo",
    "Deshace el último cambio del proyecto (Ctrl+Z)":
        "Undoes the last change of the project (Ctrl+Z)",
    "Rehace el último cambio deshecho (Ctrl+Y)": "Redoes the last undone change (Ctrl+Y)",
    "Espere a que termine el cálculo o deténgalo para deshacer o rehacer":
        "Wait for the analysis to finish, or stop it, to undo or redo",
    "Espere a que termine el cálculo o deténgalo para quitar una conexión":
        "Wait for the analysis to finish, or stop it, to remove a connection",
    "Duplicar conexión": "Duplicate connection",
    "Copia la conexión seleccionada con sus datos y cargas":
        "Copies the selected connection with its data and loads",
    "Espere a que termine el cálculo o deténgalo para pasar a otra placa base":
        "Wait for the analysis to finish, or stop it, to go to another base plate",
    "El proyecto define de otra forma estos materiales o secciones de la plantilla, y se "
    "usan los del proyecto: {names}. Revise la conexión antes de calcularla.":
        "The project defines these materials or sections of the template in another way, and "
        "the ones of the project are used: {names}. Review the connection before you "
        "analyse it.",
    "Guardar como plantilla": "Save as template",
    "Guarda la conexión seleccionada, con sus cargas, para agregarla en este u otros "
    "proyectos desde Mis plantillas":
        "Saves the selected connection, with its loads, to add it to this or other projects "
        "from My templates",
    "Nombre de la plantilla (guarda los datos y las cargas de la conexión):":
        "Name of the template (it keeps the data and the loads of the connection):",
    "Ya existe la plantilla {name}. ¿Reemplazarla?":
        "The template {name} already exists. Replace it?",
    "No se pudo guardar la plantilla: {error}": "The template could not be saved: {error}",
    "Plantilla guardada en {path}": "Template saved in {path}",
    "Mis plantillas": "My templates", "Eliminar plantilla": "Delete template",
    "Carpeta de las plantillas: {path}": "Folder of the templates: {path}",
    "¿Eliminar la plantilla {name}? Los proyectos que la usaron no cambian.":
        "Delete the template {name}? The projects that used it do not change.",
    "Plantilla suya: {kind}, con los datos y las cargas que guardó.":
        "Your template: {kind}, with the data and loads you saved.",
    "Elija la familia a la izquierda y el tipo de conexión a la derecha. Un proyecto "
    "puede tener varias conexiones; cada una tiene sus datos, cargas y reporte.":
        "Pick the family on the left and the connection type on the right. A project can "
        "hold several connections; each one has its own data, loads and report.",
    "(próximamente)": "(coming soon)",
    "Placa base": "Base plate", "Pernos pasantes en concreto": "Through-bolts in concrete",
    "Corte simple": "Shear tab", "Momento con placa de extremo": "Moment end plate",
    "Empalme de viga": "Beam splice",
    "Columna sobre placa base con anclajes en pedestal o fundación. Modelo de elementos "
    "finitos con CalculiX y verificaciones AISC 360, DG1 y ACI 318.":
        "Column on a base plate with anchors in a pedestal or footing. Finite element "
        "model with CalculiX and AISC 360, DG1 and ACI 318 checks.",
    "Viga con placa de extremo y pernos pasantes en un muro o columna nuevo de concreto, "
    "con placa posterior corrida o viga opuesta. Cálculo analítico y modelo CalculiX de la "
    "placa de extremo.":
        "Beam end plate with through-bolts across a new concrete wall or column, with a "
        "continuous back plate or an opposite beam. Analytic checks and a CalculiX model "
        "of the end plate.",
    "Placa simple a la columna. Próximamente.": "Single plate to the column. Coming soon.",
    "Viga a columna de acero. Próximamente.": "Beam to steel column. Coming soon.",
    "Empalme con cubreplacas. Próximamente.": "Splice with cover plates. Coming soon.",
    "el proyecto necesita al menos una conexión": "the project needs at least one connection",
    "el proyecto no tiene placa base": "the project has no base plate",
    "Identificación": "Identification", "Nombre de la conexión": "Connection name",
    "Por ejemplo: PP-1, muro eje 3": "For example: PP-1, wall on grid 3",
    "Viga": "Beam", "Perfil": "Shape", "Acero": "Steel",
    "Perfiles W, M, S y HP del catálogo AISC": "W, M, S and HP shapes of the AISC catalog",
    "Placa de extremo": "End plate", "Disposición": "Layout", "Ancho bp": "Width bp",
    "Espesor tp": "Thickness tp", "Diámetro de los pernos": "Bolt diameter",
    "Grado de los pernos": "Bolt grade", "Gramil g": "Gage g",
    "pf (fila interior a la cara del patín)": "pf (inner row to the flange face)",
    "pb (entre filas interiores)": "pb (between inner rows)",
    "Solo para las disposiciones con dos filas entre los patines":
        "Only for the layouts with two rows between the flanges",
    "pf,o (fila exterior al patín)": "pf,o (outer row to the flange)",
    "Placas extendidas": "Extended plates", "Extensión pext": "Extension pext",
    "Filete del alma": "Web fillet weld", "Filete de los patines": "Flange fillet weld",
    "Vacío: soldadura de penetración completa": "Empty: complete joint penetration weld",
    "Placa posterior": "Back plate", "Ancho": "Width", "Alto": "Height",
    "Espesor": "Thickness",
    "Vacío: el alto de la placa de extremo + 50 mm": "Empty: the end plate height + 50 mm",
    "Diámetro de arandela": "Washer diameter",
    "Vacío: el núcleo de apoyo es la placa misma": "Empty: the bearing core is the plate",
    "Muro o columna": "Wall or column", "Tipo": "Type", "Muro": "Wall",
    "Espesor h (dirección de los pernos)": "Thickness h (along the bolts)",
    "Ancho de la columna": "Column width",
    "Solo columnas; un muro es continuo a los lados":
        "Columns only; a wall is continuous at the sides",
    "f'c": "f'c", "Recubrimiento libre": "Clear cover",
    "Barras verticales, diámetro": "Vertical bars, diameter",
    "Barras verticales, separación": "Vertical bars, spacing",
    "Barras horizontales, diámetro": "Horizontal bars, diameter",
    "Barras horizontales, separación": "Horizontal bars, spacing",
    "fy del refuerzo": "Reinforcement fy",
    "Estribos que cruzan el espesor": "Ties across the thickness",
    "El puntal se revisa con βs = 0.75 en vez de 0.4":
        "The strut is checked with βs = 0.75 instead of 0.4",
    "Distancia al extremo superior": "Distance to the top end",
    "Distancia al extremo inferior": "Distance to the bottom end",
    "Vacío: el elemento continúa": "Empty: the member continues",
    "Carga axial (compresión +)": "Axial force (compression +)",
    "Viga opuesta": "Opposite beam",
    "Hay una viga del otro lado (conexión opuesta)":
        "There is a beam on the far side (opposite connection)",
    "Cortante": "Shear", "Transferencia": "Transfer", "Grout en las camisas": "Grout in sleeves",
    "Coeficiente de fricción μ": "Friction coefficient μ", "Largo con grout ℓg":
        "Grouted length ℓg", "f'c del grout": "Grout f'c",
    "Vacío: el f'c del concreto": "Empty: the concrete f'c",
    "Holgura g entre placa y grout": "Gap g between plate and grout",
    "Con viga del otro lado, su placa de extremo es la placa posterior: usa la misma placa y "
    "los mismos pernos que la viga 1 (filas, gramil y diámetro).":
        "With a beam on the far side, its end plate is the back plate: it uses the same plate "
        "and bolts as beam 1 (rows, gage and diameter).",
    "Fricción: el cortante pasa por la compresión de cada cara (solo la compresión permanente "
    "según ACI 318 §22.9). Grout: los pernos se apoyan en el grout de la camisa; vea la ayuda.":
        "Friction: the shear goes through the compression on each face (only the permanent "
        "compression per ACI 318 §22.9). Grout: the bolts bear on the grout in the sleeve; "
        "see the help.",
    "Placa corrida en la cara opuesta; no se usa cuando hay viga opuesta.":
        "Continuous plate on the far face; not used with an opposite beam.",
    "valor con unidad, p. ej. 1 in o 25 mm": "value with unit, e.g. 1 in or 25 mm",
    "valor con unidad, p. ej. 20 kip o 90 kN": "value with unit, e.g. 20 kip or 90 kN",
    "M (+ tracción arriba)": "M (+ tension at top)", "P (compresión +)": "P (compression +)",
    "Combinaciones mayoradas (LRFD) en la cara del muro o columna. V positivo hacia abajo, M "
    "positivo con tracción arriba, P positiva en compresión. V2, M2 y P2 son de la viga "
    "opuesta. Un número sin unidad se toma en las unidades del proyecto.":
        "Factored (LRFD) combinations at the face of the wall or column. V positive "
        "downwards, M positive with tension at the top, P positive in compression. V2, M2 and "
        "P2 belong to the opposite beam. A number without unit is taken in the project units.",
    "Agregar combinación": "Add combination", "Quitar": "Remove",
    "Cálculo analítico": "Analytic checks", "Calcular": "Calculate",
    "Verifica todas las combinaciones (AISC 360, DG16/DG4 y ACI 318)":
        "Checks every combination (AISC 360, DG16/DG4 and ACI 318)",
    "Modelo FEM": "FEM model",
    "El modelo de elementos finitos de esta conexión vendrá en una fase siguiente":
        "The finite element model of this connection will come in a later phase",
    "Nombre de la conexión; el proyecto, cliente e ingeniero son los del proyecto":
        "Connection name; the project, client and engineer are those of the project",
    "Pernos pasantes": "Through-bolts",
    "Camino de cargas, esquemas de cortante y verificaciones de esta conexión":
        "Load path, shear diagrams and checks of this connection",
    "No se pudo calcular: {error}": "Could not calculate: {error}",
    "<p>Sin verificaciones todavía: use Análisis › Resolver.</p>":
        "<p>No checks yet: use Analysis › Solve.</p>",
    "Los resultados están desactualizados: vuelva a calcular.":
        "The results are out of date: calculate again.",
    "Listo. Sin resultados: use Análisis › Resolver.":
        "Ready. No results: use Analysis › Solve.",
    "Al ras, 2 pernos (2F)": "Flush, 2 bolts (2F)", "Al ras, 4 pernos (4F)": "Flush, 4 bolts (4F)",
    "Extendida, 4 pernos (4E)": "Extended, 4 bolts (4E)",
    "Extendida rigidizada (4ES)": "Extended stiffened (4ES)",
    "Extendida rigidizada, 8 pernos (8ES)": "Extended stiffened, 8 bolts (8ES)",
    "FEM: tracción del perno más cargado (con efecto palanca)":
        "FEM: tension of the most loaded bolt (with prying)",
    "FEM: deformación plástica de la placa de extremo": "FEM: plastic strain of the end plate",
    "FEM: deformación plástica de la placa posterior": "FEM: plastic strain of the back plate",
    "FEM: aplastamiento del concreto bajo la placa posterior":
        "FEM: concrete bearing under the back plate",
    "FEM: aplastamiento del concreto bajo la placa de extremo":
        "FEM: concrete bearing under the end plate",
    "FEM: cortante por fricción con la compresión del modelo":
        "FEM: shear by friction with the compression of the model",
    "FEM: soldadura de los patines a la placa de extremo": "FEM: flange-to-end-plate weld",
    "FEM: soldadura del alma a la placa de extremo": "FEM: web-to-end-plate weld",
    "Malla rápida": "Fast mesh",
    "Elementos del doble de tamaño: resultados en segundos, para tantear":
        "Elements twice as large: results in seconds, for trial runs",
    "Resuelve cada combinación con CalculiX: placa de extremo sobre la cara del concreto, "
    "pernos sin adherencia y soldaduras":
        "Solves each combination with CalculiX: end plate on the concrete face, unbonded "
        "bolts and welds",
    "{name}: no se pudo resolver: {error}": "{name}: could not be solved: {error}",
    "sin calcular": "not calculated", "Pernos pasantes: {n} pernos": "Through-bolts: {n} bolts",
    # shared Loads and Analysis tabs
    "Casos de carga de servicio en la cara del muro o columna, como en la placa base: las "
    "combinaciones ASCE 7 (LRFD) se generan de sus tipos y se pueden editar o agregar "
    "propias. V positivo hacia abajo, M positivo con tracción arriba, P positiva en "
    "compresión; V2, M2 y P2 son de la viga opuesta. Un número sin unidad se toma en las "
    "unidades del proyecto.":
        "Service load cases at the face of the wall or column, as for the base plate: the "
        "ASCE 7 (LRFD) combinations come from their types and can be edited, or your own "
        "added. V positive downwards, M positive with tension at the top, P positive in "
        "compression; V2, M2 and P2 belong to the opposite beam. A number without a unit "
        "takes the project units.",
    "V (+ hacia abajo)": "V (+ downwards)",
    "Aceleración espectral de diseño de periodo corto: con casos E genera las combinaciones "
    "sísmicas de ASCE 7 (vacío: sin ellas)":
        "Short-period design spectral acceleration: with E cases it generates the ASCE 7 "
        "seismic combinations (empty: none)",
    "Factor de redundancia (1.0 por omisión)": "Redundancy factor (1.0 by default)",
    "Sobrerresistencia: agrega las combinaciones con Ω0 (vacío: sin ellas)":
        "Overstrength: adds the combinations with Ω0 (empty: none)",
    "valor no válido: {text}": "invalid value: {text}",
    "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: {error}":
        "Analytic checks done; the CalculiX model was not solved: {error}",
    "Verificaciones analíticas listas. Marque en Cargas las combinaciones que se resuelven "
    "con CalculiX.":
        "Analytic checks done. Check in Loads the combinations to solve with CalculiX.",
    "{n} combinaciones con CalculiX ({mesh}, {t} hilos). Salida: {out}":
        "{n} combinations with CalculiX ({mesh}, {t} threads). Output: {out}",
    "malla rápida": "fast mesh", "malla normal": "normal mesh",
    "{n} combinaciones; CalculiX con {t} hilos.": "{n} combinations; CalculiX with {t} threads.",
    "{r} análisis de CalculiX a la vez.": "{r} CalculiX analyses at once.",
    "{k} análisis en curso ({done} de {n} terminados): {names}":
        "{k} analyses running ({done} of {n} done): {names}",
    "Análisis simultáneos": "Simultaneous analyses", "Automático": "Automatic",
    "Solver de ecuaciones": "Equation solver", "SPOOLES (por defecto)": "SPOOLES (default)",
    "PaStiX (multihilo)": "PaStiX (multithreaded)",
    "Esta instalación no trae CalculiX con PaStiX.":
        "This installation does not include CalculiX with PaStiX.",
    "Solver de las ecuaciones de CalculiX. SPOOLES usa un hilo; PaStiX usa los hilos "
    "de cada análisis y rinde más en modelos grandes (22 % menos en la placa "
    "extremo). Da los mismos resultados; si PaStiX falla, el análisis se repite "
    "con SPOOLES.":
        "Solver of the CalculiX equations. SPOOLES uses one thread; PaStiX uses the threads "
        "of each analysis and pays off in large models (22 % less on the end plate). The "
        "results are the same; if PaStiX fails, the analysis is repeated with SPOOLES.",
    "Solver de ecuaciones: PaStiX (multihilo).": "Equation solver: PaStiX (multithreaded).",
    "PaStiX no está instalado: se usa SPOOLES.": "PaStiX is not installed: SPOOLES is used.",
    "CalculiX con PaStiX no está instalado; se usó SPOOLES":
        "CalculiX with PaStiX is not installed; SPOOLES was used",
    "PaStiX falló; se repitió con SPOOLES (detalle en el .pastix.log)":
        "PaStiX failed; the run was repeated with SPOOLES (details in the .pastix.log)",
    "Combinaciones (y la curva momento-rotación) que CalculiX resuelve a la vez, cada una en "
    "su propio proceso. Automático: la mitad de los procesadores, sin pasar de la memoria "
    "libre (1 GB por análisis). Cada análisis recibe al menos 2 hilos, así que nunca corren "
    "más que la mitad de los procesadores. Con 1 se resuelven una tras otra.":
        "Combinations (and the moment-rotation curve) that CalculiX solves at once, each in "
        "its own process. Automatic: half of the processors, within the free memory (1 GB "
        "per analysis). Each analysis gets at least 2 threads, so never more than half the "
        "processors run. With 1 they are solved one after the other.",
    " en {s} s. Tracción total en pernos {t}, compresión {c}.":
        " in {s} s. Total bolt tension {t}, compression {c}.",
    "sin carga": "no load",
    "Calcula las verificaciones analíticas y resuelve con CalculiX las combinaciones marcadas "
    "en Cargas: placas sobre el concreto, pernos sin adherencia y soldaduras":
        "Runs the analytic checks and solves with CalculiX the combinations checked in "
        "Loads: plates on the concrete, unbonded bolts and welds",
    "Tamaño de malla, malla rápida, capas, hilos de CalculiX y límite de deformación "
    "plástica (los mismos de la placa base)":
        "Mesh size, fast mesh, layers, CalculiX threads and plastic strain limit (the same "
        "as the base plate)",
    "Casos": "Cases", "todas las cargas": "all loads",
    'Requisitos de instalación de la placa base':
        'Base plate installation requirements',  # noqa: E501
    'Resumen de resultados':
        'Summary of results',  # noqa: E501
    'Todas las verificaciones cumplen: no hay recomendaciones de cambio.':
        'All checks pass: no changes are recommended.',  # noqa: E501
    'Sí':
        'Yes',  # noqa: E501
    'Incompleto':
        'Incomplete',  # noqa: E501
    'Rige (FEM)':
        'Governs (FEM)',  # noqa: E501
    'Rige (analítico)':
        'Governs (analytic)',  # noqa: E501
    'Cambios sugeridos para las verificaciones que no cumplen (un cambio a la vez; los valores son estimaciones: vuelva a resolver después):':  # noqa: E501
        'Suggested changes for the checks that fail (one change at a time; the values are estimates: solve again afterwards):',  # noqa: E501
    'Calcula las verificaciones analíticas y resuelve con CalculiX las combinaciones marcadas en Cargas':  # noqa: E501
        'Runs the analytic checks and solves with CalculiX the combinations checked in Loads',  # noqa: E501
    'Ver avance de CalculiX':
        'Show CalculiX progress',  # noqa: E501
    'Tamaño de malla, malla rápida, capas, hilos de CalculiX y límite de deformación plástica':
        'Mesh size, fast mesh, layers, CalculiX threads and plastic strain limit',  # noqa: E501
    'Resuelve con CalculiX las combinaciones marcadas en Cargas y calcula las verificaciones con sus demandas y el camino analítico de la guía':  # noqa: E501
        'Solves with CalculiX the combinations checked in Loads and runs the checks with their demands and the analytic path of the guide',  # noqa: E501
    'Anclajes colocados con plantilla rígida antes de colar, en la posición, la verticalidad y la longitud embebida hef = {hef} de los datos; el modelo y las verificaciones de ACI 318 Cap. 17 suponen esas posiciones y esa profundidad.':  # noqa: E501
        'Anchor rods set with a rigid template before casting, at the position, plumbness and embedment hef = {hef} of the data; the model and the ACI 318 Ch. 17 checks assume those positions and that depth.',  # noqa: E501
    'Agujeros de la placa de {hole} para anclajes de {d}: si en obra se agrandan o se cortan con soplete, el cortante ya no se reparte como en el modelo; consulte al ingeniero.':  # noqa: E501
        'Plate holes of {hole} for {d} anchor rods: if they are enlarged or torch-cut on site, the shear no longer spreads as in the model; consult the engineer.',  # noqa: E501
    "Concreto con la resistencia f'c de diseño antes de montar la columna y de apretar las tuercas; no cargue la conexión antes.":  # noqa: E501
        "Concrete at its design strength f'c before erecting the column and tightening the nuts; do not load the connection earlier.",  # noqa: E501
    'Tuercas apretadas al contacto firme (snug-tight) con la arandela de placa indicada; el análisis no cuenta con pretensión de los anclajes.':  # noqa: E501
        'Nuts snug-tight with the specified plate washer; the analysis does not count on anchor pretension.',  # noqa: E501
    "Mortero de nivelación sin retracción de {t}, de resistencia no menor que f'c, que llene todo el espacio bajo la placa sin vacíos (con agujeros de respiro si la placa es grande): el modelo apoya la placa en contacto continuo y la fricción usa μ = {mu} sobre ese mortero.":  # noqa: E501
        "Non-shrink grout of {t}, with strength not less than f'c, filling the whole space under the plate without voids (with vent holes if the plate is large): the model bears the plate in continuous contact and friction uses μ = {mu} on that grout.",  # noqa: E501
    'Placa apoyada directamente sobre el concreto, con la superficie plana y nivelada en toda el área de la placa: el modelo supone contacto continuo (μ = {mu}).':  # noqa: E501
        'Plate bearing directly on the concrete, with the surface flat and level over the whole plate area: the model assumes continuous contact (μ = {mu}).',  # noqa: E501
    'Tuercas de nivelación bajo la placa: el modelo cuenta con que los anclajes toman compresión. Verifique que las tuercas queden en contacto con la placa antes de colocar el mortero.':  # noqa: E501
        'Leveling nuts under the plate: the model counts on the rods taking compression. Check that the nuts bear on the plate before placing the grout.',  # noqa: E501
    'Sin tuercas de nivelación que tomen carga: nivele con calzas o lainas de acero que no impidan llenar el mortero, o retire las tuercas de nivelación después de que el mortero endurezca. El modelo supone que toda la compresión pasa por el contacto bajo la placa.':  # noqa: E501
        'No load-carrying leveling nuts: level with steel shims that do not prevent filling the grout, or back off the leveling nuts once the grout has hardened. The model assumes all compression goes through the contact under the plate.',  # noqa: E501
    'Arandelas de placa soldadas a la placa base después de nivelar, con la soldadura indicada: así todos los anclajes toman cortante, como en las verificaciones.':  # noqa: E501
        'Plate washers welded to the base plate after leveling, with the specified weld: so all rods take shear, as in the checks.',  # noqa: E501
    'Llave de cortante en una cajuela dejada en el concreto, con holgura para nivelar; llene la cajuela con el mismo mortero sin retracción, sin vacíos frente a la cara cargada de la llave (empotramiento {e}).':  # noqa: E501
        'Shear lug in a pocket left in the concrete, with clearance for leveling; fill the pocket with the same non-shrink grout, without voids in front of the loaded face of the lug (embedment {e}).',  # noqa: E501
    'Rigidizadores con las soldaduras indicadas en los dos lados; recorte las esquinas para no cruzar la soldadura columna-placa.':  # noqa: E501
        'Stiffeners with the specified welds on both sides; clip the corners so as not to cross the column-to-plate weld.',  # noqa: E501
    'Soldadura de penetración completa columna-placa con procedimiento calificado e inspección por ultrasonido, como supone la verificación CJP.':  # noqa: E501
        'Complete joint penetration column-to-plate weld with a qualified procedure and ultrasonic inspection, as the CJP check assumes.',  # noqa: E501
    'Soldadura de filete columna-placa de {w} todo alrededor del perfil, como en el modelo.':
        'Column-to-plate fillet weld of {w} all around the shape, as in the model.',  # noqa: E501
    'Refuerzo de anclaje (horquillas, estribos superiores del pedestal) colocado antes de colar, en contacto con los anclajes o a la distancia indicada, con su longitud de desarrollo completa a cada lado del cono de arrancamiento: las verificaciones solo cuentan con él en esas condiciones.':  # noqa: E501
        'Anchor reinforcement (hairpins, top ties of the pedestal) placed before casting, against the rods or at the specified distance, with its full development length on each side of the breakout cone: the checks only count on it under those conditions.',  # noqa: E501
}
EN.update({k: v for k, v in _CONNECTIONS.items() if k not in EN})

EN.update({
    # every connection solved together (gui.batch_window)
    "Todas las conexiones": "All connections",
    "Todas": "All",
    "Resolver todas": "Solve all",
    "Resuelve todas las conexiones del proyecto, con una tabla de resultados, su resumen "
    "en Excel y los reportes juntos":
        "Solves every connection of the project, with a table of results, its Excel "
        "summary and the reports together",
    "Verificación que gobierna": "Governing check",
    "Combinaciones con CalculiX": "Combinations with CalculiX",
    "Nota": "Note",
    "Sin resolver": "Not solved",
    "Desactualizada": "Out of date",
    "Resolviendo": "Solving",
    "Incompleta": "Incomplete",
    "CalculiX resolvió {n} de {total} combinaciones: {names}. Las demás están en el "
    "resumen con sus verificaciones analíticas, cuando la edición de la guía las tiene.":
        "CalculiX solved {n} of {total} combinations: {names}. The others are in the "
        "summary with their analytic checks, when the edition of the guide has them.",
    "Fecha: {date}. En cada verificación rige la mayor razón entre el cálculo analítico y "
    "CalculiX.":
        "Date: {date}. In each check the larger ratio of the analytic calculation and "
        "CalculiX governs.",
    "Reportes de las conexiones": "Connection reports",
    "{n} de {total}": "{n} of {total}",
    "Resumen de conexiones": "Summary of connections",
    "{n} reportes, reunidos en {path}": "{n} reports, gathered in {path}",
    "Las verificaciones analíticas se calculan en todas las combinaciones. A CalculiX van "
    "las que dan la mayor razón de alguna verificación, hasta este número":
        "The analytic checks are calculated for every combination. The ones that give the "
        "largest ratio of some check go to CalculiX, up to this number",
    "Volver a resolver las que ya tienen resultados": "Solve again the ones that have results",
    "Doble clic: abre la conexión": "Double click: opens the connection",
    "Exportar a Excel": "Export to Excel",
    "Generar reportes": "Generate reports",
    "Se resuelven todas las conexiones: {n}.": "Solving every connection: {n}.",
    "Conexión {n} de {total}: {name}": "Connection {n} of {total}: {name}",
    "Sin camino analítico para comparar las combinaciones: se resuelven las marcadas en Cargas.":
        "No analytic path to compare the combinations: the ones ticked in Loads are solved.",
    "Excel escrito en {path}": "Excel written to {path}",
    "Combinaciones con CalculiX por conexión, hasta":
        "Combinations with CalculiX per connection, up to",
    "Espere a que termine el cálculo o deténgalo": "Wait for the calculation to end or stop it",
    "Deteniendo…": "Stopping…",
    "no se pudo calcular: {error}": "it could not be calculated: {error}",
    "resumen_conexiones.xlsx": "connection_summary.xlsx",
    "Sin reporte: {names}": "Without report: {names}",
    "Solo verificaciones analíticas.": "Analytic checks only.",
    "Cálculo detenido.": "Calculation stopped.",
    "Sin modelo CalculiX para este caso: el resultado es analítico.":
        "No CalculiX model for this case: the result is analytic.",
    "la conexión {name} usa la misma carpeta de resultados: cambie el nombre de una de las dos":
        "connection {name} uses the same results folder: change the name of one of the two",
    "Detenido. Con Resolver todas continúa donde quedó.":
        "Stopped. Solve all goes on where it was left.",
    "No se pudo escribir {path}: {error}": "Could not write {path}: {error}",
    "Reporte {n} de {total}: {name}": "Report {n} of {total}: {name}",
})

EN.update({
    # moment end-plate connection: pages, fields and tips
    "Diseño sísmico": "Seismic design", "Pernos": "Bolts", "Soldaduras": "Welds",
    "Rigidización de la columna": "Column stiffening", "Rosca": "Threads", "Sistema": "System",
    "Por ejemplo: PE-1, eje B-3": "For example: PE-1, grid B-3",
    "Luz libre entre caras de columna": "Clear span between column faces",
    "Disposición de pernos": "Bolt layout",
    "Separe los anclajes al menos 4 d_a o use anclajes de menor diámetro.":
        "Space the anchors at least 4 d_a apart or use smaller anchors.",
    "Agrande la placa o acerque los anclajes al centro para dejar la distancia al borde de "
    "la Tabla J3.4 y media arandela.":
        "Enlarge the plate or move the anchors inwards to leave the Table J3.4 edge "
        "distance and half the washer.",
    "Separación mínima entre pernos": "Minimum bolt spacing",
    "Distancia mínima de los pernos al borde de la placa":
        "Minimum bolt edge distance in the plate",
    "Distancia mínima de los pernos al borde del ala de la columna":
        "Minimum bolt edge distance in the column flange",
    "Distancia mínima de los pernos al borde de la placa posterior":
        "Minimum bolt edge distance in the back plate",
    "Holgura de los pernos a las alas de la viga": "Bolt clearance to the beam flanges",
    "Distancia mínima de los pernos al borde superior e inferior de la placa":
        "Minimum bolt edge distance to the top and bottom of the plate",
    "Distancia mínima de los pernos al extremo de la placa":
        "Minimum bolt edge distance to the end of the plate",
    "Distancia mínima de los pernos al extremo del alma de la viga":
        "Minimum bolt edge distance to the end of the beam web",
    "Distancia mínima de los pernos al destaje superior":
        "Minimum bolt edge distance to the top cope",
    "Distancia mínima de los pernos al destaje inferior":
        "Minimum bolt edge distance to the bottom cope",
    "Placa convencional: 12 pernos como máximo (tabla 10-9)":
        "Conventional plate: 12 bolts at most (Table 10-9)",
    "Placa convencional: 2 pernos como mínimo (tabla 10-9)":
        "Conventional plate: 2 bolts at least (Table 10-9)",
    "Placa convencional: distancia a ≤ 3½ in (tabla 10-9)":
        "Conventional plate: distance a ≤ 3½ in. (Table 10-9)",
    "Placa convencional: separación de pernos de 3 in (tabla 10-9)":
        "Conventional plate: 3 in. bolt spacing (Table 10-9)",
    "FEM: deformación del perno más exigido": "FEM: deformation of the most loaded bolt",
    "FEM: soldadura de la placa al apoyo": "FEM: weld of the plate to the support",
    "FEM: deformación del perno al apoyo más exigido":
        "FEM: deformation of the most loaded bolt to the support",
    "FEM: perno más traccionado (tracción y corte)":
        "FEM: bolt with the largest tension (tension and shear)",
    "FEM: deformación plástica de la placa": "FEM: plastic strain of the plate",
    "FEM: deformación plástica del alma de la viga": "FEM: plastic strain of the beam web",
    "FEM: deformación plástica del apoyo": "FEM: plastic strain of the support",
    "FEM: deformación plástica del asiento": "FEM: plastic strain of the seat",
    "FEM: deformación plástica del ángulo superior": "FEM: plastic strain of the top angle",
    "FEM: deformación del perno del ángulo superior más exigido":
        "FEM: deformation of the most loaded top-angle bolt",
    "FEM: perno del ángulo superior más traccionado (tracción y corte)":
        "FEM: top-angle bolt with the largest tension (tension and shear)",
    "FEM: perno más exigido que atraviesa un ala de la viga":
        "FEM: most loaded bolt through a beam flange",
    "FEM: carga alcanzada": "FEM: load reached",
    "Curva momento-giro: giro disponible contra el requerido":
        "Moment-rotation curve: available against required rotation",
    "Curva momento-giro: rigidez de conexión simple (K_s·L/EI ≤ 2)":
        "Moment-rotation curve: stiffness of a simple connection (K_s·L/EI ≤ 2)",
    "Curva momento-giro": "Moment-rotation curve",
    "giro requerido {t} rad": "required rotation {t} rad",
    "rotura del primer perno {t} rad": "first bolt rupture {t} rad",
    "el ala toca el apoyo {t} rad": "flange touches the support {t} rad",
    "servicio: K_s·L/EI = {k}": "service: K_s·L/EI = {k}",
    "Giro θ [mrad]": "Rotation θ [mrad]",
    "Momento en la soldadura M [{unit}]": "Moment at the weld M [{unit}]",
    "Curva momento-giro: giro disponible {t} rad ({limit}), requerido {r} rad; "
    "K_s·L/EI = {k}: {name}.":
        "Moment-rotation curve: available rotation {t} rad ({limit}), required {r} rad; "
        "K_s·L/EI = {k}: {name}.",
    "Curva momento-giro: no se pudo resolver: {error}":
        "Moment-rotation curve: could not be solved: {error}",
    "Además, la curva momento-giro (un modelo más).":
        "Also the moment-rotation curve (one more model).",
    "Giro disponible {t} rad ({limit}).": "Available rotation {t} rad ({limit}).",
    "El giro disponible sale de la curva momento-giro, que se calcula con CalculiX: use "
    "Análisis › Resolver.":
        "The available rotation comes from the moment-rotation curve, computed with "
        "CalculiX: use Analysis › Solve.",
    "rotura del primer perno": "rupture of the first bolt",
    "rotura por tracción del primer perno": "tensile rupture of the first bolt",
    "rotura por tracción del primer perno {t} rad": "tensile rupture of the first bolt {t} rad",
    "el ala inferior toca el apoyo": "the bottom flange touches the support",
    "fin de la curva": "end of the curve",
    "el modelo no avanzó más": "the model went no further",
    "Modelo CalculiX": "CalculiX model",
    "{combo}: giro {r} rad": "{combo}: rotation {r} rad",
    " en {s} s. Momento en la soldadura {m}, giro {r} rad.":
        " in {s} s. Moment at the weld {m}, rotation {r} rad.",
    "Modelo": "Model",
    "Deformación plástica equivalente: máx. {p} % en la placa, {b} % en la viga":
        "Equivalent plastic strain: max. {p} % in the plate, {b} % in the beam",
    "Placa convencional: espesor máximo de la placa o del alma (tabla 10-9)":
        "Conventional plate: maximum thickness of the plate or the web (Table 10-9)",
    "Placa convencional: alma de la viga al perno ≥ 2d (tabla 10-9)":
        "Conventional plate: beam web edge distance ≥ 2d (Table 10-9)",
    "La placa queda bajo el radio o el destaje superior de la viga":
        "The plate is below the top fillet or cope of the beam",
    "La placa queda sobre el radio o el destaje inferior de la viga":
        "The plate is above the bottom fillet or cope of the beam",
    "La viga cabe entre las alas de la columna":
        "The beam fits between the column flanges",
    "Profundidad del destaje para librar el ala de la viga principal":
        "Cope depth to clear the girder flange",
    "Largo del destaje para librar el ala de la viga principal":
        "Cope length to clear the girder flange",
    "Acero de la viga":
        "Beam steel",
    "Acero del apoyo":
        "Support steel",
    "Agujero en la placa":
        "Hole in the plate",
    "Al menos 5tp/8 para que la placa fluya antes que la soldadura":
        "At least 5tp/8 so that the plate yields before the weld",
    "Ala de la columna":
        "Column flange",
    "Alma de la columna":
        "Column web",
    "Alma de una viga principal":
        "Girder web",
    "Aplastamiento 2.4dtFu (marcado) o 3.0dtFu (§J3.11)":
        "Bearing 2.4dtFu (checked) or 3.0dtFu (§J3.11)",
    "Apoyo (columna o viga principal)":
        "Support (column or girder)",
    "Con dos líneas":
        "With two lines",
    "Con el apoyo en una viga principal y los topes al mismo nivel, el destaje debe librar el "
    "ala y el radio de la principal.":
        "With a girder support and the tops flush, the cope must clear the girder flange and "
        "fillet.",
    "Configuración":
        "Configuration",
    "Configuración y perfiles":
        "Configuration and shapes",
    "Convencional: 2 a 12; asiento: filas de dos pernos (1 o 2)":
        "Conventional: 2 to 12; seat: rows of two bolts (1 or 2)",
    "Convencional: 3 in; mínimo 2⅔d":
        "Conventional: 3 in.; minimum 2⅔d",
    "Convencional: a ≤ 3½ in":
        "Conventional: a ≤ 3½ in.",
    "Convencional: al menos 2d":
        "Conventional: at least 2d",
    "Convencional: una línea de pernos cerca del apoyo (a ≤ 3½ in). Extendida: una o dos "
    "líneas lejos del apoyo, típica al alma de una columna":
        "Conventional: one bolt line close to the support (a ≤ 3½ in.). Extended: one or two "
        "lines far from the support, typical to a column web",
    "Define qué espesor del apoyo recibe la soldadura":
        "Sets which support thickness receives the weld",
    "Deformación en el agujero considerada":
        "Deformation at the hole considered",
    "Deja espacio para el giro; l_eh de la viga = a − separación":
        "Leaves room for the rotation; beam l_eh = a − setback",
    "Deriva de diseño Δ/h":
        "Design drift Δ/h",
    "Desnivel bajo el tope de la viga principal":
        "Drop below the top of the girder",
    "Destaje":
        "Cope",
    "Dos":
        "Two",
    "El giro requerido es el mayor entre el objetivo y el de la viga con su luz y la reacción "
    "mayor, más la deriva si se revisa.":
        "The required rotation is the larger of the target and that of the beam with its span "
        "and the largest reaction, plus the drift when checked.",
    "En rad (0.02) o en porcentaje (2 %)":
        "In rad (0.02) or as a percentage (2 %)",
    "En rad (0.03) o en porcentaje (3 %)":
        "In rad (0.03) or as a percentage (3 %)",
    "Estándar (STD)":
        "Standard (STD)",
    "Extremo de la viga":
        "Beam end",
    "Filete a ambos lados de la placa":
        "Fillet on both sides of the plate",
    "Giro":
        "Rotation",
    "Giro objetivo":
        "Target rotation",
    "Gramil entre líneas":
        "Gage between lines",
    "La placa o el alma de la viga deben cumplir el espesor máximo de la tabla 10-9 "
    "(convencional) o t_max (extendida)":
        "The plate or the beam web must meet the maximum thickness of Table 10-9 "
        "(conventional) or t_max (extended)",
    "La viga tiene destaje":
        "The beam is coped",
    "Largo de la placa":
        "Plate length",
    "Largo del destaje c":
        "Cope length c",
    "Los dos tipos que admite el Manual para la placa simple; la ranura da giro y tolerancia, "
    "y cambia la excentricidad y el espesor máximo":
        "The two types the Manual allows for the single plate; the slot gives rotation and "
        "tolerance, and changes the eccentricity and the maximum thickness",
    "Luz de la viga L":
        "Beam span L",
    "Líneas de pernos":
        "Bolt lines",
    "Número de pernos por línea":
        "Number of bolts per line",
    "Para el giro de su extremo con la reacción mayor":
        "For its end rotation with the largest reaction",
    "Placa simple convencional":
        "Conventional single plate",
    "Placa simple extendida":
        "Extended single plate",
    "Por ejemplo: CS-1, eje B-3":
        "For example: CS-1, grid B-3",
    "Primer perno desde el tope de la viga":
        "First bolt from the top of the beam",
    "Profundidad abajo":
        "Bottom depth",
    "Profundidad arriba dc":
        "Top depth dc",
    "Ranura corta horizontal (SSL)":
        "Horizontal short slot (SSL)",
    "Revisar deriva de piso":
        "Check story drift",
    "Separación de la viga al apoyo (setback)":
        "Setback of the beam from the support",
    "Separación s":
        "Spacing s",
    "Solo apoyo en viga principal; 0: topes al mismo nivel":
        "Girder support only; 0: tops flush",
    "Solo placa extendida":
        "Extended plate only",
    "Tipo de apoyo":
        "Support type",
    "Ubica la placa en el alto de la viga; asiento: desde el tope del asiento":
        "Places the plate in the beam depth; seat: from the top of the seat",
    "Una":
        "One",
    "Vacío: sin destaje abajo":
        "Empty: no bottom cope",
    "a (cara del apoyo a la primera línea de pernos)":
        "a (support face to the first bolt line)",
    "a, lev y leh se miden como en el esquema de cotas de la ayuda (F1).":
        "a, lev and leh are measured as in the dimensions sketch of the help (F1).",
    "leh (última línea de pernos al extremo de la placa)":
        "leh (last bolt line to the end of the plate)",
    "lev (perno extremo al borde superior e inferior)":
        "lev (end bolt to the top and bottom edges)",
    "Corte simple con ángulo doble": "Simple shear with double angle",
    'Placa doblada esviada':
        'Skewed bent plate',
    'Placas dobladas':
        'Bent plates',
    'Corte simple con placas dobladas esviadas':
        'Simple shear with skewed bent plates',
    'Viga esviada con dos placas dobladas soldadas a su alma y empernadas al alma de una viga'
    ' principal o a una columna, con destaje. Cálculo analítico AISC 360-22 y Manual 16.ª '
    'ed., Partes 8 y 10; giro requerido.':
        'Skewed beam with two bent plates welded to its web and bolted to a girder web or a '
        'column, with cope. Analytic checks per AISC 360-22 and Manual 16th ed., Parts 8 and '
        '10; required rotation.',
    'Esviaje':
        'Skew',
    'Pendiente (6:12) o ángulo (26.6deg) entre la viga y la normal al apoyo':
        'Slope (6:12) or angle (26.6deg) between the beam and the normal to the support',
    'Espesor de las placas':
        'Plate thickness',
    'Largo de las placas':
        'Plate length',
    'leh (fila de pernos al borde de la placa en el apoyo)':
        'leh (bolt row to the plate edge on the support)',
    'Distancia g entre las filas A y B':
        'Distance g between rows A and B',
    'Línea de carga a la fila B (e_B)':
        'Load line to row B (e_B)',
    'La placa A toma R·e_B/g y la B el resto':
        'Plate A takes R·e_B/g and plate B the rest',
    'Ancho de la placa A en el apoyo':
        'Width of plate A on the support',
    'Ala de la placa A en la viga':
        'Leg of plate A on the beam',
    'Ancho de la placa B en el apoyo':
        'Width of plate B on the support',
    'Ala de la placa B en la viga':
        'Leg of plate B on the beam',
    'Radio interior de doblado':
        'Inside bend radius',
    'Filete al alma de la viga':
        'Fillet to the beam web',
    'En C: la línea vertical y los dos retornos':
        'C-shaped: the vertical line and the two returns',
    'Largo de cada retorno kl':
        'Length kl of each return',
    'Soldadura vertical a la línea de carga':
        'Vertical weld to the load line',
    'Corte con placa doblada':
        'Shear with bent plate',
    'Asiento no rigidizado':
        'Unstiffened seat',
    'Asiento rigidizado':
        'Stiffened seat',
    'Asiento':
        'Seat',
    'Ángulo superior':
        'Top angle',
    'Corte simple con asiento':
        'Simple shear with seat',
    'Corte simple con asiento rigidizado':
        'Simple shear with stiffened seat',
    'Ángulo de asiento':
        'Seat angle',
    'Perfil L del catálogo AISC; la viga apoya en su ala horizontal':
        'L shape of the AISC catalogue; the beam bears on its horizontal leg',
    'Ala horizontal (de apoyo de la viga)':
        'Horizontal leg (the beam bears on it)',
    'La otra ala va contra el apoyo':
        'The other leg goes against the support',
    'Largo del ángulo':
        'Angle length',
    'A lo ancho del ala inferior de la viga':
        'Across the bottom flange of the beam',
    'Gramil de los pernos del ala vertical':
        'Gage of the bolts in the vertical leg',
    'Dos pernos por fila, centrados en el ángulo':
        'Two bolts per row, centred on the angle',
    'Filete al apoyo (vacío: apernado)':
        'Fillet to the support (empty: bolted)',
    'Soldado en cada extremo del ala vertical en vez de pernos':
        'Welded along each end of the vertical leg instead of bolts',
    'Ancho W del rigidizador':
        'Stiffener width W',
    'Desde la cara del apoyo; da el largo de apoyo de la viga':
        'From the support face; it gives the bearing length of the beam',
    'Largo l del rigidizador':
        'Stiffener length l',
    'Vertical; da el largo de la soldadura al apoyo':
        'Vertical; it gives the length of the weld to the support',
    'Espesor del rigidizador':
        'Stiffener thickness',
    'Filete del rigidizador al apoyo':
        'Fillet of the stiffener to the support',
    'A ambos lados del rigidizador':
        'On both sides of the stiffener',
    'Asientos a ambos lados del alma del apoyo':
        'Seats on both sides of the support web',
    'Exige más espesor del alma (Manual ec. 9-7)':
        'Needs a thicker web (Manual Eq. 9-7)',
    'Espesor de la placa de asiento':
        'Seat plate thickness',
    'Detalle estándar: 3/8 in':
        'Standard detail: 3/8 in',
    'Ancho de la placa de asiento':
        'Seat plate width',
    'Vacío: W + 1 in':
        'Empty: W + 1 in',
    'Filete de la placa de asiento':
        'Seat plate fillet',
    'Detalle estándar: 5/16 in':
        'Standard detail: 5/16 in',
    'Ángulo de estabilidad':
        'Stability angle',
    'Detalle estándar del Manual: L4X4X1/4; no toma la reacción':
        'Standard Manual detail: L4X4X1/4; it takes no part of the reaction',
    'Al menos 4 in':
        'At least 4 in',
    'Pernos por ala':
        'Bolts per leg',
    'Asiento apernado: al menos 2':
        'Bolted seat: at least 2',
    'Filete (asiento soldado)':
        'Fillet (welded seat)',
    'Vacío: 3/16 in':
        'Empty: 3/16 in',
    'Viga apoyada en un ángulo de asiento apernado o soldado al ala o al alma de una '
    'columna, con ángulo superior de estabilidad. Cálculo analítico AISC 360-22 y Manual '
    '16.ª ed., Parte 10; giro requerido.':
        'Beam on a seat angle bolted or welded to a column flange or web, with a top '
        'stability angle. Analytic checks per AISC 360-22 and Manual 16th ed., Part 10; '
        'required rotation.',
    'Viga apoyada en una placa de asiento sobre un rigidizador soldado al ala o al alma de '
    'una columna, con ángulo superior de estabilidad. Cálculo analítico AISC 360-22 y '
    'Manual 16.ª ed., Partes 9 y 10; giro requerido.':
        'Beam on a seat plate over a stiffener welded to a column flange or web, with a top'
        ' stability angle. Analytic checks per AISC 360-22 and Manual 16th ed., Parts 9 and'
        ' 10; required rotation.',
    'Asiento: el asiento sobre el apoyo':
        'Seat: the seat fits on the support',
    'El asiento cabe en el apoyo':
        'The seat fits on the support',
    'Distancia mínima de los pernos al borde inferior del ala vertical del asiento':
        'Minimum edge distance of the bolts to the bottom of the seat vertical leg',
    'Distancia mínima de los pernos a los extremos del ángulo de asiento':
        'Minimum edge distance of the bolts to the ends of the seat angle',
    'Asiento rigidizado apernado': 'Bolted stiffened seat',
    'Corte con asiento rigidizado apernado': 'Shear with bolted stiffened seat',
    'Corte simple con asiento rigidizado apernado': 'Simple shear with bolted stiffened seat',
    'Viga apoyada en una placa de asiento sobre dos ángulos rigidizadores apernados al ala o '
    'al alma de una columna, con ángulo superior de estabilidad. Cálculo analítico AISC '
    '360-22 y Manual 16.ª ed., Partes 7, 9 y 10 (tabla 10-7); giro requerido.':
        'Beam on a seat plate over two stiffener angles bolted to a column flange or web, '
        'with a top stability angle. Analytic checks per AISC 360-22 and Manual 16th ed., '
        'Parts 7, 9 and 10 (Table 10-7); required rotation.',
    'Ángulos rigidizadores': 'Stiffener angles',
    'Dos ángulos espalda con espalda, apernados al apoyo por su ala vertical':
        'Two angles back to back, bolted to the support through their vertical legs',
    'Ala saliente (W)': 'Outstanding leg (W)',
    'El ala perpendicular al apoyo, sobre la que apoya la placa de asiento':
        'The leg perpendicular to the support, on which the seat plate bears',
    'Largo de los ángulos': 'Length of the angles',
    'Vertical, bajo la placa de asiento': 'Vertical, under the seat plate',
    'Gramil: talón a la fila de pernos': 'Gage: heel to the bolt row',
    'En el ala vertical; la tabla 10-7 deja 1 3/8 in al borde':
        'In the vertical leg; Table 10-7 leaves 1 3/8 in to the edge',
    'Al menos 3/8 in': 'At least 3/8 in',
    'Vacío: las dos alas verticales': 'Empty: the two vertical legs',
    'Pernos de la viga a la cara del alma (B)': 'Beam bolts to the web face (B)',
    'Solo al alma de la columna; vacío: W/2. Criterio de punzonado del Manual':
        'Column web only; empty: W/2. Manual punching criterion',
    'Convencional: 2 a 12; asiento: filas de dos pernos (1 o 2); asiento rigidizado '
    'apernado: pernos de cada ángulo':
        'Conventional: 2 to 12; seat: rows of two bolts (1 or 2); bolted stiffened seat: '
        'bolts in each angle',
    'Ubica la placa en el alto de la viga; asiento: desde el tope del asiento; asiento '
    'rigidizado apernado: desde el tope de los ángulos':
        'Places the plate on the beam depth; seat: from the top of the seat; bolted '
        'stiffened seat: from the top of the angles',
    'Distancia mínima de los pernos al extremo superior de los ángulos rigidizadores':
        'Minimum edge distance of the bolts to the top end of the stiffener angles',
    'Distancia mínima de los pernos al extremo inferior de los ángulos rigidizadores':
        'Minimum edge distance of the bolts to the bottom end of the stiffener angles',
    'Distancia mínima de los pernos al borde del ala vertical de los ángulos rigidizadores':
        'Minimum edge distance of the bolts to the edge of the vertical leg of the '
        'stiffener angles',
    'el extremo superior de los ángulos rigidizadores': 'the top end of the stiffener angles',
    'el extremo inferior de los ángulos rigidizadores':
        'the bottom end of the stiffener angles',
    'el borde del ala vertical de los ángulos': 'the edge of the vertical leg of the angles',
    'Asiento rigidizado con dos ángulos rigidizadores apernados al apoyo y ángulo superior '
    'de estabilidad':
        'Stiffened seat with two stiffener angles bolted to the support and a top stability '
        'angle',
    'Ángulos rigidizadores espalda con espalda, ajustados para apoyar contra la placa de '
    'asiento (Manual, figura 10-11a); pernos de los ángulos al apoyo apretados al contacto '
    'firme.':
        'Stiffener angles back to back, fitted to bear against the seat plate (Manual Figure '
        '10-11a); bolts of the angles to the support snug-tightened.',
    'Ángulos rigidizadores según la tabla 10-7 del Manual: la excentricidad 0.8 W sobre sus '
    'pernos solo se considera en el alma de la columna (Caso II de la Parte 7, con '
    'palanca), como indica el Manual.':
        'Stiffener angles per Manual Table 10-7: the 0.8 W eccentricity on their bolts is '
        'only considered on the column web (Part 7, Case II, with prying), as the Manual '
        'says.',
    'Punzonado del alma de la columna con el criterio simplificado del Manual (Sputo y '
    'Ellifritt, 1991); fuera de su rango la verificación no cumple y se necesita un '
    'análisis detallado.':
        'Punching of the column web with the simplified criterion of the Manual (Sputo and '
        'Ellifritt, 1991); outside its range the check fails and a detailed analysis is '
        'needed.',
    'Use ángulos rigidizadores más gruesos o con el ala saliente más larga.':
        'Use thicker stiffener angles or angles with a longer outstanding leg.',
    'Agregue pernos a cada ángulo, use pernos de mayor diámetro o grado, o ángulos más '
    'gruesos si rige el aplastamiento o el desgarre.':
        'Add bolts to each angle, use bolts of a larger diameter or grade, or thicker angles '
        'if bearing or tearout governs.',
    'En el alma del apoyo los pernos superiores toman tracción por la excentricidad: '
    'agregue pernos (alarga el brazo), use ángulos más gruesos contra la palanca o pernos '
    'de mayor grado.':
        'On the support web the top bolts take tension from the eccentricity: add bolts '
        '(longer lever arm), use thicker angles against prying or bolts of a higher grade.',
    'Fuera del criterio simplificado del Manual para el alma de la columna: acerque los '
    'pernos de la viga al alma (B ≤ máx(W/2, 2 1/2 in)), use el ángulo superior de 1/4 in, '
    'o revise el punzonado del alma con un análisis detallado (Sputo y Ellifritt, 1991).':
        'Outside the simplified criterion of the Manual for the column web: move the beam '
        'bolts closer to the web (B ≤ max(W/2, 2 1/2 in)), use the 1/4 in top angle, or '
        'check the punching of the web with a detailed analysis (Sputo and Ellifritt, 1991).',
    'el gramil del talón a los pernos de los ángulos':
        'the gage from the heel to the bolts of the angles',
    'el gramil de los ángulos rigidizadores debe caber en su ala vertical':
        'the gage of the stiffener angles must fit in their vertical leg',
    'falta el número de pernos de cada ángulo': 'the number of bolts in each angle is missing',
    'el largo de los ángulos rigidizadores': 'the length of the stiffener angles',
    'el primer perno desde el tope de los ángulos': 'the first bolt from the top of the angles',
    "Corte simple con placa de extremo": "Simple shear with end plate",
    "Viga con placa de extremo soldada a su alma y empernada al ala o al alma de una columna "
    "o al alma de una viga principal, con destaje. Cálculo analítico AISC 360-22 y Manual "
    "16.ª ed., Parte 10; giro requerido.":
        "Beam with an end plate welded to its web and bolted to a column flange or web or a "
        "girder web, with cope. Analytic checks per AISC 360-22 and Manual 16th ed., Part 10; "
        "required rotation.",
    "Placa de extremo a corte": "Shear end plate",
    "Ancho de la placa bp": "Plate width bp",
    "Solo placa de extremo: l_eh = (bp − g)/2 a cada borde lateral":
        "End plate only: l_eh = (bp − g)/2 to each side edge",
    "Placa extendida con dos líneas; placa de extremo: 3½ a 5½ in":
        "Extended plate with two lines; end plate: 3½ to 5½ in",
    "Largo de los ángulos ≥ T/2 de la viga":
        "Angle length ≥ T/2 of the beam",
    "Espesor de los ángulos ≤ 5/8 in":
        "Angle thickness ≤ 5/8 in",
    "Ángulo doble: pernos del apoyo dentro del ala de la columna":
        "Double angle: support bolts within the column flange",
    "Separación mínima entre los pernos del apoyo":
        "Minimum spacing of the support bolts",
    "Distancia mínima de los pernos al borde del ala en el apoyo":
        "Minimum edge distance of the bolts on the support leg",
    "Placa de extremo: largo de la placa ≥ T/2 de la viga":
        "End plate: plate length ≥ T/2 of the beam",
    "Placa de extremo: espesor ≤ 3/8 in":
        "End plate: thickness ≤ 3/8 in",
    "Placa de extremo: espesor ≥ 1/4 in":
        "End plate: thickness ≥ 1/4 in",
    "Placa de extremo: gramil ≤ 5½ in":
        "End plate: gage ≤ 5½ in",
    "Placa de extremo: gramil ≥ 3½ in":
        "End plate: gage ≥ 3½ in",
    "Placa de extremo: la placa cabe en el apoyo":
        "End plate: the plate fits on the support",
    "Viga con dos ángulos empernados al alma y al ala o al alma de una columna o al alma de "
    "una viga principal, con destaje y carga axial. Cálculo analítico AISC 360-22 y Manual "
    "16.ª ed., Parte 10; giro requerido.":
        "Beam with two angles bolted to its web and to a column flange or web or a girder "
        "web, with cope and axial load. Analytic checks per AISC 360-22 and Manual 16th ed., "
        "Part 10; required rotation.",
    "Ángulo doble empernado": "Bolted double angle",
    "Ángulos": "Angles",
    "Ángulo": "Angle",
    "Perfil L del catálogo AISC; los dos ángulos son iguales":
        "L shape of the AISC catalogue; both angles are equal",
    "Ala en el apoyo": "Leg on the support",
    "Ala corta": "Short leg",
    "Ala larga": "Long leg",
    "La otra ala va empernada al alma de la viga": "The other leg is bolted to the beam web",
    "Largo l de los ángulos": "Length l of the angles",
    "Al menos T/2 de la viga": "At least T/2 of the beam",
    "leh en el ala de la viga (perno al borde del ala)":
        "leh on the beam leg (bolt to the edge of the leg)",
    "leh en el ala del apoyo (perno al borde del ala)":
        "leh on the support leg (bolt to the edge of the leg)",
    "Agujero en la placa o los ángulos": "Hole in the plate or the angles",
    "{c}: verificaciones analíticas listas; su modelo CalculiX llega en una fase posterior.":
        "{c}: analytic checks done; its CalculiX model comes in a later phase.",
    "Corte simple con placa":
        "Single-plate shear connection",
    "Viga con placa simple (shear tab) soldada al ala o al alma de una columna o al alma de "
    "una viga principal, configuración convencional o extendida, con destaje y carga axial. "
    "Cálculo analítico AISC 360-22 y Manual 16.ª ed.; giro requerido y revisión de deriva.":
        "Beam with a single plate (shear tab) welded to a column flange or web or to a girder "
        "web, conventional or extended configuration, with cope and axial load. Analytic AISC "
        "360-22 and Manual 16th ed. checks; required rotation and drift check.",
    "Giro requerido":
        "Required rotation",
    "Corte simple: {n} pernos":
        "Shear tab: {n} bolts",
    "Disposición de pernos no construible: {error}":
        "Bolt layout cannot be built: {error}",
    "objetivo {t} rad":
        "target {t} rad",
    "viga {b} rad":
        "beam {b} rad",
    "deriva {d} rad":
        "drift {d} rad",
    "Giro requerido {r} rad ({parts}).":
        "Required rotation {r} rad ({parts}).",
    "Corte simple: {n} combinaciones calculadas.":
        "Shear tab: {n} combinations calculated.",
    "La disposición de pernos no es construible: {error}":
        "The bolt layout cannot be built: {error}",
    "El modelo CalculiX da el giro de cada combinación resuelta (árbol del proyecto y "
    "reporte); la curva momento-giro llega en la siguiente fase.":
        "The CalculiX model gives the rotation of each solved combination (project tree and "
        "report); the moment-rotation curve comes in the next phase.",
    "No cumple: {check} ({combo})": "Fails: {check} ({combo})",
    "Separación mínima entre anclajes": "Minimum anchor spacing",
    "Distancia mínima de los anclajes al borde de la placa":
        "Minimum anchor edge distance in the plate",
    "Columna en el nudo": "Column at the joint",
    "Continua arriba y abajo": "Continuous above and below",
    "Termina en el nudo (extremo superior)": "Ends at the joint (top end)",
    "En el extremo se reducen las resistencias del alma (§J10) y la flexión del ala; el "
    "modelo CalculiX corta la columna en su tope":
        "At the end the web strengths (§J10) and the flange bending are reduced; the "
        "CalculiX model cuts the column at its top",
    "Tope de la columna sobre el borde superior de la placa":
        "Column top above the top edge of the plate",
    "0: la columna termina al ras de la placa": "0: the column ends flush with the plate",
    "Flexión del ala de la columna en su extremo (borde libre)":
        "Column flange bending at its end (free edge)",
    "Prolongue la columna por encima de la placa, agregue placas de continuidad o una "
    "placa de tapa en el tope, o use una columna de ala más gruesa.":
        "Extend the column above the plate, add continuity plates or a cap plate at the "
        "top, or use a column with a thicker flange.",
    "Apoyo rígido en el modelo CalculiX": "Rigid support in the CalculiX model",
    "Sin marcar (recomendado): el modelo incluye un tramo de la columna o de la viga "
    "principal, que se deforma como en los ensayos. Marcado: apoyo indeformable, que "
    "exagera la palanca y el momento":
        "Unticked (recommended): the model includes a segment of the column or girder, "
        "which deforms as in the tests. Ticked: an undeformable support, which overstates "
        "prying and moment",
    "Curva M-θ solo de la conexión (sin la zona de panel)":
        "M-θ curve of the connection only (without the panel zone)",
    "Sin marcar, la rotación de la curva incluye la distorsión de la zona de panel de la "
    "columna; el reporte muestra las dos curvas":
        "Unticked, the rotation of the curve includes the distortion of the column panel "
        "zone; the report shows both curves",
    "Diseño sísmico (rótula plástica) y clasificación por rigidez":
        "Seismic design (plastic hinge) and stiffness classification",
    "La viga se une al ala (eje fuerte)": "The beam frames to the flange (strong axis)",
    "Al ras, 1 fila por ala": "Flush, 1 row per flange",
    "Al ras, 2 filas por ala": "Flush, 2 rows per flange",
    "Al ras, 2 filas, rigidizador entre filas": "Flush, 2 rows, stiffener between the rows",
    "Al ras, 2 filas, rigidizador interior": "Flush, 2 rows, inside stiffener",
    "Extendida rigidizada, 4 pernos (4ES)": "Extended stiffened, 4 bolts (4ES)",
    "Extendida multifila 1/2": "Extended multiple row 1/2",
    "Extendida multifila 1/3": "Extended multiple row 1/3",
    "Extendida multifila 1/3 rigidizada": "Extended multiple row 1/3 stiffened",
    "pf,i (cara interior del ala a la primera fila)":
        "pf,i (inner face of the flange to the first row)",
    "pb (paso entre filas)": "pb (pitch between rows)",
    "Disposiciones con dos o más filas dentro del ala, y entre las dos filas exteriores de "
    "la 8ES": "Layouts with two or more rows inside the flange, and between the two outer "
              "rows of the 8ES",
    "pf,o (cara exterior del ala a la fila exterior)":
        "pf,o (outer face of the flange to the outer row)",
    "Extensión más allá del ala": "Extension past the flange",
    "ps,o (fila exterior al rigidizador)": "ps,o (outer row to the stiffener)",
    "Espesor del rigidizador entre filas": "Thickness of the stiffener between the rows",
    "Al ras con rigidizador entre las filas": "Flush with a stiffener between the rows",
    "ps (fila al rigidizador)": "ps (row to the stiffener)",
    "Al ras con rigidizador interior": "Flush with an inside stiffener",
    "Mismo patrón en las dos alas (momento reversible)":
        "Same pattern at both flanges (moment reversal)",
    "Sin marcar: solo dos pernos en el ala comprimida":
        "Unchecked: only two bolts at the compression flange",
    "Incluida en el plano de corte (N)": "Included in the shear plane (N)",
    "Excluida (X)": "Excluded (X)",
    "Ajustados sin pretensión (snug-tight)": "Snug-tightened (no pretension)",
    "La fuerza de pretensión de la acción de palanca es una fracción de la de la tabla J3.1":
        "The pretension used for prying is a fraction of that of Table J3.1",
    "Pretensión Tb": "Pretension Tb",
    "Vacío: la de la tabla J3.1 de AISC 360-22": "Empty: that of AISC 360-22 Table J3.1",
    "E70XX": "E70XX", "E80XX": "E80XX",
    "Filete de las alas": "Flange fillet weld",
    "Filete de refuerzo de la CJP": "Reinforcing fillet of the CJP weld",
    "Alas con penetración completa: N = tf + 2w en el alma de la columna":
        "CJP flange welds: N = tf + 2w on the column web",
    "Filete del alma (cada lado)": "Web fillet weld (each side)",
    "Espesor de las placas de continuidad": "Thickness of the continuity plates",
    "Un par a la altura de cada ala de la viga; vacío: sin placas":
        "A pair at each beam flange; empty: no plates",
    "Ancho de cada placa": "Width of each plate",
    "Vacío: (bf − tw)/2 de la columna": "Empty: (bf − tw)/2 of the column",
    "Filete de las placas a las alas": "Fillet weld of the plates to the flanges",
    "Vacío: penetración completa": "Empty: complete joint penetration",
    "Espesor de la placa doble": "Doubler plate thickness",
    "Vacío: sin placa doble": "Empty: no doubler plate",
    "Filete de la placa doble a las alas": "Fillet weld of the doubler to the flanges",
    "Vigas a ambos lados de la columna": "Beams on both sides of the column",
    "Revisa el pandeo del alma por compresión (§J10.5)":
        "Checks web compression buckling (§J10.5)",
    "Revisar la zona de panel": "Check the panel zone",
    "Con el cortante de piso Vc y la carga axial Pc de cada caso de carga":
        "With the story shear Vc and axial force Pc of each load case",
    "Deformación de la zona de panel considerada": "Panel-zone deformation considered",
    "En el análisis de estabilidad (§J10.6, Ec. J10-11 y J10-12)":
        "In the stability analysis (§J10.6, Eq. J10-11 and J10-12)",
    "Pórtico especial (SMF)": "Special moment frame (SMF)",
    "Pórtico intermedio (IMF)": "Intermediate moment frame (IMF)",
    "Carga de gravedad factorada en la viga": "Factored gravity load on the beam",
    "1.2D + f1 L + 0.15S, fuerza por longitud": "1.2D + f1 L + 0.15S, force per length",
    "Cortante de gravedad adicional en la rótula": "Additional gravity shear at the hinge",
    "Carga axial de la columna (compresión)": "Column axial force (compression)",
    "Para la relación columna-viga": "For the column-beam ratio",
    "La columna sigue arriba del nudo": "The column continues above the joint",
    "Espesor del rigidizador de la extensión": "Thickness of the extension stiffener",
    "BSEEP (4ES y 8ES)": "BSEEP (4ES and 8ES)",
    "Cortante de piso de la columna Vc": "Story shear of the column Vc",
    "Se resta del cortante de la zona de panel (SMF)":
        "Subtracted from the panel-zone shear (SMF)",
    "Altura al punto de inflexión arriba": "Height to the inflection point above",
    "Proyecta los momentos de columna al eje de la viga (SMF)":
        "Projects the column moments to the beam centreline (SMF)",
    "Altura al punto de inflexión abajo": "Height to the inflection point below",
    "pf,i, pf,o y pb se miden desde las caras del ala de la viga, como en las Guías de "
    "Diseño 4 y 16; vea los esquemas en la ayuda.":
        "pf,i, pf,o and pb are measured from the faces of the beam flange, as in Design "
        "Guides 4 and 16; see the sketches in the help.",
    "Con placas de continuidad, las revisiones del alma de la columna no aplican y la "
    "flexión del ala usa el mecanismo rigidizado.":
        "With continuity plates, the column web checks do not apply and the flange bending "
        "uses the stiffened mechanism.",
    "Conexión precalificada AISC 358-22 capítulo 6: 4E (BUEEP), 4ES y 8ES (BSEEP). Usa la "
    "luz libre de la viga (página Viga). Es diseño por capacidad: no depende de las "
    "combinaciones.":
        "AISC 358-22 Chapter 6 prequalified connection: 4E (BUEEP), 4ES and 8ES (BSEEP). "
        "It uses the clear span of the beam (Beam page). It is capacity design: it does "
        "not depend on the combinations.",
    "Conexión sísmica precalificada (AISC 358)": "Prequalified seismic connection (AISC 358)",
    "Configuraciones, camino de las fuerzas y estados límite de esta conexión":
        "Layouts, load path and limit states of this connection",
    "Calcula las verificaciones de AISC 360-22, las Guías de Diseño 16 y 4 y, si es "
    "sísmica, AISC 358-22 para todas las combinaciones, y resuelve con CalculiX las "
    "combinaciones marcadas en Cargas: placa, pernos pretensados, ala de la columna y "
    "soldaduras":
        "Runs the checks of AISC 360-22, Design Guides 16 and 4 and, when seismic, AISC "
        "358-22 for every combination, and solves with CalculiX the combinations ticked in "
        "Loads: plate, pretensioned bolts, column flange and welds",
    "Placa de extremo: {n} combinaciones calculadas.": "End plate: {n} combinations checked.",
    "Además, la curva momento-rotación (un modelo más).":
        "Also the moment-rotation curve (one more model).",
    "Curva momento-rotación: {n} puntos hasta {m}; K_s·L/EI = {r}: {name}.":
        "Moment-rotation curve: {n} points up to {m}; K_s·L/EI = {r}: {name}.",
    "Curva momento-rotación: no se pudo resolver: {error}":
        "Moment-rotation curve: could not be solved: {error}",
    "Curva momento-rotación": "Moment-rotation curve",
    "La curva se calcula con CalculiX: use Análisis › Resolver.":
        "The curve is computed with CalculiX: use Analysis › Solve.",
    "Curva M-θ": "M-θ curve",
    "Curva momento-rotación de la conexión y su clasificación (FR, PR o simple)":
        "Moment-rotation curve of the connection and its classification (FR, PR or simple)",
    "totalmente restringida (FR)": "fully restrained (FR)",
    "parcialmente restringida (PR)": "partially restrained (PR)",
    "simple": "simple",
    "FEM: perno más cargado, tracción con palanca y cortante (J3.7)":
        "FEM: most loaded bolt, tension with prying, and shear (J3.7)",
    "Presión de contacto de la placa de extremo sobre el ala de la columna: máx. {p} MPa":
        "Contact pressure of the end plate on the column flange: max. {p} MPa",
    "FEM: deformación plástica del ala de la columna":
        "FEM: plastic strain of the column flange",
    "FEM: deformación plástica de los rigidizadores": "FEM: plastic strain of the stiffeners",
    "FEM: deformación plástica del alma de la columna":
        "FEM: plastic strain of the column web",
    "FEM: deformación plástica de las placas de continuidad":
        "FEM: plastic strain of the continuity plates",
    "FEM: deformación plástica de la placa doble": "FEM: plastic strain of the doubler plate",
    "Agregue una placa doble en la zona de panel o placas de continuidad, o use una "
    "columna con alma más gruesa: el alma se plastifica en el nudo.":
        "Add a doubler plate in the panel zone or continuity plates, or use a column with "
        "a thicker web: the web yields in the joint.",
    "Aumente el espesor o el ancho de las placas de continuidad.":
        "Increase the thickness or the width of the continuity plates.",
    "Aumente el espesor de la placa doble o agregue placas de continuidad.":
        "Increase the thickness of the doubler plate or add continuity plates.",
    "FEM: soldadura de las alas de la viga a la placa":
        "FEM: weld of the beam flanges to the plate",
    "FEM: soldadura del alma de la viga a la placa": "FEM: weld of the beam web to the plate",
    "Aumente el diámetro o el grado de los pernos, o el espesor de la placa y del ala de la "
    "columna: el modelo muestra la fuerza de palanca que reciben.":
        "Increase the bolt diameter or grade, or the thickness of the plate and of the "
        "column flange: the model shows the prying force they get.",
    "Aumente el espesor de la placa de extremo o acerque los pernos a las alas de la viga.":
        "Increase the end-plate thickness or bring the bolts closer to the beam flanges.",
    "Agregue placas de continuidad, o use una columna de ala más gruesa: el ala se "
    "plastifica bajo los pernos.":
        "Add continuity plates, or use a column with a thicker flange: the flange yields "
        "under the bolts.",
    "Aumente el espesor o la longitud de los rigidizadores.":
        "Increase the thickness or the length of the stiffeners.",
    "Aumente el filete de la soldadura de la viga a la placa, o use penetración completa.":
        "Increase the fillet of the beam-to-plate weld, or use complete joint penetration.",
    "Placa de extremo: {n} pernos": "End plate: {n} bolts",
    "Viga de acero al ala de una columna con placa de extremo al ras o extendida (4E, 4ES, "
    "8ES, multifila), con diseño sísmico AISC 358. Cálculo analítico AISC 360-22 y Guías de "
    "Diseño 16 y 4.":
        "Steel beam to a column flange with a flush or extended end plate (4E, 4ES, 8ES, "
        "multiple row), with AISC 358 seismic design. Analytic checks to AISC 360-22 and "
        "Design Guides 16 and 4.",
    "Casos de carga de servicio de la viga en la cara de la columna: las combinaciones ASCE "
    "7 (LRFD o ASD) se generan de sus tipos y se pueden editar o agregar propias. M positivo "
    "con tracción arriba, P positiva en compresión; Vc y Pc son el cortante de piso y la "
    "carga axial de la columna, solo para la zona de panel. Un número sin unidad se toma en "
    "las unidades del proyecto.":
        "Service load cases of the beam at the column face: the ASCE 7 combinations (LRFD "
        "or ASD) are generated from their types and can be edited, or your own added. M "
        "positive with tension at the top, P positive in compression; Vc and Pc are the "
        "story shear and axial force of the column, for the panel zone only. A number "
        "without a unit is taken in the project units.",
})

# inclined column of the base plate
EN.update({
    "Inclinación en x-z (°)": "Inclination in x-z (°)",
    "Inclinación en y-z (°)": "Inclination in y-z (°)",
    "Ángulo del eje de la columna con la vertical visto en el plano x-z (dirección del "
    "peralte); positivo hacia +x. Hasta 30°. Las cargas se ingresan en los ejes de la "
    "columna":
        "Angle of the column axis from the vertical seen in the x-z plane (along the "
        "depth); positive towards +x. Up to 30°. The loads are entered in the column axes",
    "Ángulo del eje de la columna con la vertical visto en el plano y-z (dirección de los "
    "patines); positivo hacia +y. Hasta 30°":
        "Angle of the column axis from the vertical seen in the y-z plane (along the "
        "flanges); positive towards +y. Up to 30°",
    "Columna inclinada": "Inclined column",
    "{x}° en x-z y {y}° en y-z respecto a la vertical; cargas en los ejes de la columna; "
    "ángulo diedro mínimo columna-placa {psi}°":
        "{x}° in x-z and {y}° in y-z from the vertical; loads in the column axes; smallest "
        "column-to-plate dihedral angle {psi}°",
    "En los ejes de la columna inclinada: P = {P}, My = {My}, Mx = {Mx}, Vx = {Vx}, "
    "Vy = {Vy}.":
        "In the axes of the inclined column: P = {P}, My = {My}, Mx = {Mx}, Vx = {Vx}, "
        "Vy = {Vy}.",
    "Proyectadas a los ejes de la placa: ": "Projected on the plate axes: ",
})

# beam and column splices: the CalculiX model (phase 3)
EN.update({
    "FEM: deformación del perno de ala más exigido":
        "FEM: deformation of the most loaded flange bolt",
    "FEM: deformación del perno de alma más exigido":
        "FEM: deformation of the most loaded web bolt",
    "FEM: deformación plástica de las cubreplacas": "FEM: plastic strain of the splice plates",
    "FEM: deformación plástica de los miembros": "FEM: plastic strain of the members",
    " en {s} s. Perno más deformado {d} mm, giro {r} rad.":
        " in {s} s. Most deformed bolt {d} mm, rotation {r} rad.",
    "Deformación plástica equivalente: máx. {p} % en las cubreplacas, {b} % en los "
    "miembros":
        "Equivalent plastic strain: max. {p} % in the splice plates, {b} % in the members",
})

# beam and column splices: welded CalculiX model and moment-rotation curve (phase 4)
EN.update({
    "FEM: filete de las cubreplacas más exigido": "FEM: most loaded splice plate fillet",
    "FEM: soldadura de ranura del ala más traccionada":
        "FEM: flange groove weld with the largest tension",
    "Curva momento-giro con CalculiX": "Moment-rotation curve with CalculiX",
    "Las vigas la tienen siempre; en columnas es opcional (un modelo más al resolver)":
        "Beams always have it; for columns it is optional (one more model when solving)",
    "Curva momento-giro del empalme (siempre en vigas; en columnas si se marca en "
    "Miembros)":
        "Moment-rotation curve of the splice (always for beams; for columns when ticked in "
        "Members)",
    "Curva momento-giro: {n} puntos; M_u = {m} ({limit}), M_u/M_p = {r}, K_i·L/EI = {k}.":
        "Moment-rotation curve: {n} points; M_u = {m} ({limit}), M_u/M_p = {r}, "
        "K_i·L/EI = {k}.",
    "Curva momento-giro: no se pudo resolver: {error}":
        "Moment-rotation curve: could not be solved: {error}",
    "La curva se calcula con CalculiX: use Análisis › Resolver (en columnas, márquela "
    "antes en Miembros).":
        "The curve is computed with CalculiX: use Analysis › Solve (for columns, tick it "
        "first in Members).",
    "momento plástico del miembro M_p": "plastic moment of the member M_p",
    "Giro del empalme [mrad]": "Splice rotation [mrad]",
    "Momento [{unit}]": "Moment [{unit}]",
    "momento plástico del miembro": "plastic moment of the member",
})

# beam and column splices: AISC 341 (phase 5)
EN.update({
    "AISC 341: ubicación del empalme de columna": "AISC 341: location of the column splice",
    "AISC 341: soldadura PJP en tracción al 200 %": "AISC 341: PJP weld in tension at 200 %",
    "AISC 341: soldadura CJP en columnas de SMF": "AISC 341: CJP weld in SMF columns",
    "AISC 341: empalme fuera de la zona protegida":
        "AISC 341: splice out of the protected zone",
    "Diseño sísmico (AISC 341-22)": "Seismic design (AISC 341-22)",
    "Agrega las combinaciones de capacidad y los requisitos de AISC 341":
        "Adds the capacity combinations and the requirements of AISC 341",
    "Sin diseño sísmico": "No seismic design",
    "Sistema sismorresistente (§D2.5)": "Seismic force-resisting system (§D2.5)",
    "Pórtico especial a momento, SMF (§D2.5 y §E3)": "Special moment frame, SMF (§D2.5 and §E3)",
    "R_y del acero del miembro": "R_y of the member steel",
    "0: el de la Tabla A3.2 de AISC 341 para el acero elegido":
        "0: that of AISC 341 Table A3.2 for the chosen steel",
    "Empalme sobre la conexión viga-columna inferior":
        "Splice above the beam-to-column connection below",
    "§D2.5a: 4 ft (1.2 m) o más; vacío: no se verifica":
        "§D2.5a: 4 ft (1.2 m) or more; empty: not checked",
    "Altura libre de la columna entre conexiones": "Clear height of the column between connections",
    "Si es menor que 8 ft, el empalme va a la mitad de ella":
        "When under 8 ft, the splice goes at half of it",
    "Altura del piso H": "Storey height H",
    "Cortante requerido Mpc/H (§D2.5c) y ΣMpc/H (§E3.6g)":
        "Required shear Mpc/H (§D2.5c) and ΣMpc/H (§E3.6g)",
    "Cara de la columna al empalme": "Column face to the splice",
    "Vigas de SMF: el empalme debe quedar fuera de la zona protegida":
        "SMF beams: the splice must be out of the protected zone",
    "Largo de la zona protegida": "Length of the protected zone",
    "Desde la cara de la columna, según la conexión precalificada; vacío: 1.5 d":
        "From the column face, per the prequalified connection; empty: 1.5 d",
    "Diseñar para la resistencia esperada R_y F_y Z_x":
        "Design for the expected strength R_y F_y Z_x",
    "Vigas de SMF: agrega esa combinación de capacidad":
        "SMF beams: adds that capacity combination",
    ". Perno más traccionado {t}.": ". Most loaded bolt in tension {t}.",
    "Placas de extremo": "End plates",
    "Empalme de viga con placas de extremo": "Beam splice with end plates",
    "Una placa soldada al extremo de cada tramo y las dos pernadas entre sí, al ras o "
    "extendidas (4E, 4ES, 8ES, multifila). Cálculo analítico AISC 360-22 y Guía de Diseño 16.":
        "One plate welded to the end of each piece and the two bolted to each other, flush or "
        "extended (4E, 4ES, 8ES, multiple rows). Analytic design to AISC 360-22 and Design "
        "Guide 16.",
    "Placas de extremo pernadas": "Bolted end plates",
    "Espesor tp de cada placa": "Thickness tp of each plate",
    "Diámetro de los pernos": "Bolt diameter",
    "Grado de los pernos": "Bolt grade",
    "Filete de las alas a la placa": "Fillet of the flanges to the plate",
    "Filete del alma a la placa (cada lado)": "Fillet of the web to the plate (each side)",
    "Espesor del rigidizador": "Stiffener thickness",
    "Una placa soldada al extremo de cada tramo y las dos pernadas entre sí (Guía de Diseño "
    "16). El electrodo está en Soldaduras.":
        "One plate welded to the end of each piece and the two bolted to each other (Design "
        "Guide 16). The electrode is in Welds.",
    "AISC 341-22: las combinaciones de capacidad se calculan como las demás; las combinaciones "
    "con la carga sísmica amplificada (Ω0) se agregan en Cargas.":
        "AISC 341-22: the capacity combinations are computed like the others; the "
        "combinations with the amplified seismic load (Ω0) are added in Loads.",
})


# truss support on an HSS column (phase 2)
EN.update({
    "Apoyo de armadura en columna HSS": "Truss support on an HSS column",
    "Armadura soldada a una placa pernada a otra placa soldada a una columna HSS, con "
    "atiezadores entre las filas de pernos; barras y perfiles editables. AISC 360-22 "
    "(Capítulos J y K) y Manual 16.ª ed., Partes 7, 9 y 13, y modelo CalculiX.":
        "Truss welded to a plate bolted to another plate welded to an HSS column, with "
        "stiffeners between the bolt rows; editable members and sections. AISC 360-22 "
        "(Chapters J and K) and the 16th ed. Manual, Parts 7, 9 and 13, and a CalculiX "
        "model.",
    "Apoyo de armadura": "Truss support",
    "Apoyo de armadura: {n} pernos": "Truss support: {n} bolts",
    "Apoyo de armadura: {n} combinaciones calculadas.": "Truss support: {n} combinations "
                                                         "computed.",
    "Calcula las verificaciones de AISC 360-22 (Capítulos J y K) y del Manual (Partes 7, 9 "
    "y 13) para todas las combinaciones y la disposición de pernos, y resuelve con "
    "CalculiX las combinaciones marcadas en Cargas (columna, placas, atiezadores y pernos)":
        "Computes the checks of AISC 360-22 (Chapters J and K) and of the Manual (Parts 7, 9 "
        "and 13) for every combination and the bolt layout, and solves with CalculiX the "
        "combinations ticked in Loads (column, plates, stiffeners and bolts)",
    " en {s} s. Perno más traccionado {t}; deformación plástica de la columna {p} %.":
        " in {s} s. Most loaded bolt in tension {t}; plastic strain of the column {p} %.",
    "Deformación plástica equivalente: máx. {c} % en la columna W, {p} % en la placa de "
    "armadura":
        "Equivalent plastic strain: max. {c} % in the W column, {p} % in the truss plate",
    "Apoyo de armadura en columna W": "Truss support on a W column",
    "Curva momento-giro del apoyo (un modelo CalculiX más)":
        "Moment-rotation curve of the support (one more CalculiX model)",
    "Da el resorte de giro del apoyo para el modelo de la armadura":
        "Gives the rotational spring of the support for the truss model",
    "Combinación de la curva": "Combination of the curve",
    "Vacío: la de mayor momento en el centro de los pernos":
        "Empty: the one with the largest moment at the bolt-group centre",
    "Curva momento-giro del apoyo (si se marca en Identificación)":
        "Moment-rotation curve of the support (when ticked in Identification)",
    "Curva momento-giro: {error}": "Moment-rotation curve: {error}",
    "Además, la curva momento-giro con {c} (un modelo más).":
        "Also the moment-rotation curve with {c} (one more model).",
    "Curva momento-giro ({c}): {n} puntos; K_s = {k} / rad; λ_u = {l} ({limit}).":
        "Moment-rotation curve ({c}): {n} points; K_s = {k} / rad; λ_u = {l} ({limit}).",
    "La curva se calcula con CalculiX: márquela en Identificación y use Análisis › "
    "Resolver.":
        "The curve is computed with CalculiX: tick it in Identification and use Analysis › "
        "Solve.",
    "momento de la combinación {c}": "moment of combination {c}",
    "rotura del primer perno (λ = {l})": "first bolt rupture (λ = {l})",
    "Giro del apoyo [mrad]": "Rotation of the support [mrad]",
    "rotura del primer perno a tracción": "first bolt rupture in tension",
    "rotura del primer perno a cortante": "first bolt rupture in shear",
    "fluencia de la unión: el modelo no avanzó más": "yielding of the joint: the model went "
                                                     "no further",
    "Armadura soldada a una placa pernada directamente al ala de una columna W; barras y "
    "perfiles editables. AISC 360-22 (Capítulos J y K, §J10) y Manual 16.ª ed., Partes 7, "
    "9 y 13, y modelo CalculiX.":
        "Truss welded to a plate bolted directly to the flange of a W column; editable "
        "members and sections. AISC 360-22 (Chapters J and K, §J10) and the 16th ed. "
        "Manual, Parts 7, 9 and 13, and a CalculiX model.",
    "Columna (HSS rectangular o W)": "Column (rectangular HSS or W)",
    "HSS: la placa de columna va sobre la cara de ancho B. W: la placa de armadura va "
    "pernada al ala":
        "HSS: the column plate goes on the face of width B. W: the truss plate is bolted "
        "to the flange",
    "La columna W termina en el nudo": "The W column ends at the joint",
    "Extremo de la columna a menos de su peralte de los pernos (Ec. J10-3 y J10-5)":
        "Column end within its depth of the bolts (Eq. J10-3 and J10-5)",
    "HSS rectangular: placa de columna soldada a sus esquinas y atiezadores. W (también "
    "HP, M o S): la placa de armadura se perna directamente al ala; la placa de columna y "
    "los atiezadores no se usan.":
        "Rectangular HSS: column plate welded to its corners and stiffeners. W (also HP, M "
        "or S): the truss plate is bolted directly to the flange; the column plate and the "
        "stiffeners are not used.",
    "Modelo de elementos finitos (vista desde la columna)":
        "Finite element model (seen from the column)",
    "Malla de elementos finitos (vista desde la columna)":
        "Finite element mesh (seen from the column)",
    "Deformación plástica equivalente: máx. {c} % en la pared de la HSS, {s} % en los "
    "atiezadores, {p} % en las placas":
        "Equivalent plastic strain: max. {c} % in the HSS wall, {s} % in the stiffeners, "
        "{p} % in the plates",
    "Camino de las fuerzas y estados límite del apoyo de armadura (F1 en un campo abre su "
    "sección)":
        "Load path and limit states of the truss support (F1 in a field opens its section)",
    "Calcula las verificaciones de AISC 360-22 (Capítulos J y K) y del Manual (Partes 7, 9 "
    "y 13) para todas las combinaciones y la disposición de pernos":
        "Computes the checks of AISC 360-22 (Chapters J and K) and of the Manual (Parts 7, 9 "
        "and 13) for every combination and the bolt layout",
    "Opciones de análisis (las mismas de las otras conexiones)":
        "Analysis options (the same as for the other connections)",
    "Columna": "Column",
    "Columnas": "Columns",
    "Filas": "Rows",
    "Placa de columna": "Column plate",
    "Placa de armadura": "Truss plate",
    "Atiezadores": "Stiffeners",
    "El de la placa": "That of the plate",
    "Acero del rigidizador": "Stiffener steel",
    "Largo del rigidizador de la extensión": "Length of the extension stiffener",
    "Filete del rigidizador a la placa (a cada lado)":
        "Fillet of the stiffener to the plate (each side)",
    "Filete del rigidizador al ala (a cada lado)":
        "Fillet of the stiffener to the flange (each side)",
    "Al ras con rigidizador entre las filas; en 4ES, 1/3 y 8ES el de la extensión (vacío: "
    "el espesor del alma de la viga)":
        "Flush with a stiffener between the rows; in 4ES, 1/3 and 8ES the extension "
        "stiffener (empty: the beam web thickness)",
    "Cuerda superior": "Top chord",
    "Cuerda inferior": "Bottom chord",
    "Diagonal": "Diagonal",
    "Montante": "Vertical",
    "Acero de la columna": "Column steel",
    "Acero de placas y atiezadores": "Steel of plates and stiffeners",
    "Proceso de la ranura acampanada": "Process of the flare-bevel groove weld",
    "La garganta efectiva depende del proceso (Tabla J2.2)":
        "The effective throat depends on the process (Table J2.2)",
    "SMAW (electrodo revestido)": "SMAW (stick electrode)",
    "GMAW o FCAW (alambre)": "GMAW or FCAW (wire)",
    "Del centro de los pernos al borde superior": "From the bolt-group centre to the top edge",
    "Del centro de los pernos al borde inferior":
        "From the bolt-group centre to the bottom edge",
    "Longitud de la ranura en cada esquina": "Groove weld length at each corner",
    "Vacío: toda la altura de la placa": "Empty: the full height of the plate",
    "De los pernos a la soldadura de las barras": "From the bolts to the member welds",
    "Brazo del T de la Parte 9 en la placa de armadura":
        "Arm of the Part 9 tee on the truss plate",
    "Normalmente 2, una a cada lado de la columna": "Usually 2, one on each side of the column",
    "Gramil (entre columnas)": "Gage (between columns)",
    "De deslizamiento crítico": "Slip-critical",
    "Pretensados, clase A; agrega la verificación de deslizamiento":
        "Pretensioned, class A; adds the slip check",
    "Lleva atiezadores entre las filas de pernos": "Has stiffeners between the bolt rows",
    "Lado sobre la placa de columna": "Leg on the column plate",
    "Vacío: del borde de la placa a la pared de la HSS":
        "Empty: from the plate edge to the HSS wall",
    "Lado sobre la pared de la HSS": "Leg on the HSS wall",
    "Filete (a los dos lados)": "Fillet (both sides)",
    "La armadura tiene cuerda superior en este nudo": "The truss has a top chord at this joint",
    "La armadura tiene cuerda inferior en este nudo":
        "The truss has a bottom chord at this joint",
    "La armadura tiene diagonal en este nudo": "The truss has a diagonal at this joint",
    "La armadura tiene montante en este nudo": "The truss has a vertical at this joint",
    "Cualquier perfil del catálogo AISC: ángulo doble 2L, HSS, W, T...":
        "Any shape of the AISC catalogue: double angle 2L, HSS, W, T...",
    "Ángulo sobre la horizontal [°]": "Angle above the horizontal [°]",
    "Positivo hacia arriba, medido desde la columna hacia la armadura":
        "Positive upwards, measured from the column towards the truss",
    "Altura del punto de trabajo": "Height of the work point",
    "Sobre el centro de los pernos (negativo: debajo)":
        "Above the bolt-group centre (negative: below)",
    "Distancia del punto de trabajo a la placa": "Distance from the work point to the plate",
    "Vacío = 0: en la cara de la placa de armadura": "Empty = 0: on the face of the truss plate",
    "Filete del extremo": "End fillet weld",
    "Longitud total de soldadura": "Total weld length",
    "Módulo de las soldaduras para M_y": "Modulus of the welds for M_y",
    "Vacío: dos líneas de la mitad de la longitud separadas por el peralte del perfil":
        "Empty: two lines of half the length separated by the depth of the section",
    "Factor de rezago U (Tabla D3.1)": "Shear lag factor U (Table D3.1)",
    "1 con todos los elementos soldados": "1 with all elements welded",
    "Por ejemplo: AA-1, eje 3": "For example: AA-1, grid 3",
    "Soldada a las dos esquinas de la HSS con ranura acampanada; las distancias se miden "
    "desde el centro del grupo de pernos.":
        "Welded to both corners of the HSS with flare-bevel groove welds; the distances are "
        "measured from the centre of the bolt group.",
    "Filas a paso constante, centradas en el grupo; el gramil separa las columnas, que "
    "deben quedar fuera de la HSS (en una W, dentro del ala y a distancia del alma).":
        "Rows at a constant pitch, centred on the group; the gage separates the columns, "
        "which must be outside the HSS (on a W, within the flange and clear of the web).",
    "Triangulares, uno sobre y otro bajo cada fila de pernos, a los dos lados de la "
    "columna: llevan la tracción del perno a la pared lateral de la HSS.":
        "Triangular, one above and one below each bolt row, on both sides of the column: "
        "they carry the bolt tension to the HSS sidewall.",
    **{f"Fuerzas de la barra en Cargas, columnas {s} N … {s} Mz.":
       f"Member forces in Loads, columns {s} N … {s} Mz." for s in ("CS", "CI", "D", "MO")},
    "Casos de carga de servicio: fuerzas del extremo de cada barra en sus ejes, en su punto "
    "de trabajo, como las da el análisis de la armadura. N axial (tracción positiva), Vz y My "
    "en el plano de la armadura, Vy y Mz fuera de él, Mx torsión. CS cuerda superior, CI "
    "cuerda inferior, D diagonal, MO montante; Pc y Mc son la axial (tracción positiva) y el "
    "momento de la columna en el nudo (solo para Q_f). Las combinaciones ASCE 7 (LRFD o ASD) "
    "se generan de los tipos. Un número sin unidad se toma en las unidades del proyecto.":
        "Service load cases: end forces of each member in its axes, at its work point, as "
        "the truss analysis gives them. N axial (tension positive), Vz and My in the plane "
        "of the truss, Vy and Mz out of it, Mx torsion. CS top chord, CI bottom chord, D "
        "diagonal, MO vertical; Pc and Mc are the column axial force (tension positive) and "
        "moment at the joint (only for Q_f). The ASCE 7 combinations (LRFD or ASD) are "
        "generated from the types. A number without a unit is taken in the project units.",
    # bolted splice of single and double angles
    "Empalme de angular pernado": "Bolted angle splice",
    "Empalme de angular doble pernado": "Bolted double-angle splice",
    "Dos tramos de un ángulo sencillo unidos con cubreplacas en una o las dos alas o con un "
    "ángulo de empalme interior, todo pernado. Cálculo analítico AISC 360-22 (Capítulos D, H "
    "y J) y Manual 16.ª ed., Partes 7 y 9.":
        "Two lengths of a single angle joined with splice plates on one or both legs or with "
        "a nested splice angle, all bolted. Analytic AISC 360-22 (Chapters D, H and J) and "
        "Manual 16th ed., Parts 7 and 9.",
    "Cuerda o diagonal de dos ángulos espalda con espalda: cubreplacas por angular, placa "
    "central a doble corte o ángulos de empalme interiores, con rellenos. Cálculo analítico "
    "AISC 360-22 (Capítulos D, H y J) y Manual 16.ª ed., Partes 7 y 9.":
        "Chord or diagonal of two angles back to back: plates per angle, a central plate in "
        "double shear or nested splice angles, with fillers. Analytic AISC 360-22 (Chapters "
        "D, H and J) and Manual 16th ed., Parts 7 and 9.",
    "Empalme de angulares": "Angle splice",
    "Empalme de angulares: {n} pernos": "Angle splice: {n} bolts",
    "Empalme de angulares: {n} combinaciones calculadas.":
        "Angle splice: {n} combinations computed.",
    "Angulares": "Angles",
    "Ala vertical": "Vertical leg",
    "Ala horizontal": "Horizontal leg",
    "Empalme": "Splice",
    "L-1: Cubreplaca en un ala": "L-1: Plate on one leg",
    "L-2: Cubreplacas en ambas alas": "L-2: Plates on both legs",
    "L-3: Ángulo de empalme interior": "L-3: Nested splice angle",
    "2L-1: Cubreplacas por angular": "2L-1: Plates per angle",
    "2L-2: Placa central a doble corte": "2L-2: Central plate in double shear",
    "2L-3: Ángulos de empalme interiores": "2L-3: Nested splice angles",
    "Ángulo del tramo A": "Angle of member A",
    "Ángulo del tramo B": "Angle of member B",
    "Un ángulo del catálogo AISC; en 2L, cada uno de los dos":
        "An angle of the AISC catalogue; in a 2L, each of the two",
    "Vacío: el mismo del tramo A. Con otro espesor se ponen rellenos (§J5.2)":
        "Empty: the same as member A. With another thickness, fillers are added (§J5.2)",
    "Acero de los ángulos": "Steel of the angles",
    "Ala larga (ángulos desiguales)": "Long leg (unequal angles)",
    "Vertical (la de espalda en 2L)": "Vertical (the back-to-back leg in a 2L)",
    "Horizontal": "Horizontal",
    "Separación entre espaldas (2L)": "Gap between the backs (2L)",
    "La de la placa de nudo de la armadura": "That of the truss gusset plate",
    "Separación entre los extremos de los tramos": "Gap between the member ends",
    "Agujero": "Hole",
    "Agrandado (OVS)": "Oversized (OVS)",
    "Ranura corta (SSL)": "Short slot (SSL)",
    "Superficie": "Surface",
    "Clase A (μ = 0.30)": "Class A (μ = 0.30)",
    "Clase B (μ = 0.50)": "Class B (μ = 0.50)",
    "Pretensados; agrega la verificación de deslizamiento (§J3.9)":
        "Pretensioned; adds the slip check (§J3.9)",
    "Rellenos desarrollados": "Developed fillers",
    "Rellenos de más de 1/4 in prolongados y con pernos propios: sin la reducción de §J5.2":
        "Fillers over 1/4 in extended and with their own bolts: no §J5.2 reduction",
    "Filas por lado de la junta": "Rows on each side of the joint",
    "Pernos a lo largo del ángulo en cada tramo": "Bolts along the angle on each member",
    "1 o 2 líneas a lo largo del ala (Tabla 1-7A del Manual)":
        "1 or 2 lines along the leg (Manual Table 1-7A)",
    "Gramil desde el talón (primera línea)": "Gage from the heel (first line)",
    "Desde la espalda del ala opuesta": "From the back of the other leg",
    "Del perno extremo al extremo del tramo": "End bolt to the member end",
    "Distancia longitudinal al borde del ángulo, del lado de la junta":
        "Longitudinal edge distance on the angle, on the joint side",
    "Del último perno al extremo de la placa": "Last bolt to the plate end",
    "Ancho de la cubreplaca": "Width of the splice plate",
    "Espesor de la cubreplaca": "Thickness of the splice plate",
    "Del borde de la placa a la primera línea": "Plate edge to the first line",
    "Vacío: la placa centrada en las líneas de pernos":
        "Empty: the plate centred on the bolt lines",
    "Ala empalmada (L-1)": "Spliced leg (L-1)",
    "Cubreplacas en las alas horizontales (2L-2)": "Plates on the horizontal legs (2L-2)",
    "Sin ellas, la placa central lleva toda la fuerza":
        "Without them, the central plate carries the whole force",
    "Ángulo de empalme (L-3, 2L-3)": "Splice angle (L-3, 2L-3)",
    "Anidado dentro del ángulo principal; sus alas deben caber dentro":
        "Nested inside the main angle; its legs must fit inside",
    "Acero del ángulo de empalme": "Steel of the splice angle",
    "Por ejemplo: EA-1, cuerda inferior eje 3": "For example: EA-1, bottom chord grid 3",
    "Tramo A y tramo B a cada lado de la junta. Las alas se llaman vertical (la de espalda "
    "con espalda en un 2L) y horizontal.":
        "Member A and member B on each side of the joint. The legs are called vertical (the "
        "back-to-back one in a 2L) and horizontal.",
    "Los mismos pernos en todo el empalme; en las configuraciones de placas a los dos lados "
    "(2L-2) trabajan a doble corte.":
        "The same bolts in the whole splice; with plates on both sides (2L-2) they work in "
        "double shear.",
    "Disposición en cada tramo, igual a los dos lados de la junta. En 2L-2 la placa de esta "
    "ala es la placa central entre los dos ángulos.":
        "Layout on each member, the same on both sides of the joint. In 2L-2 the plate of "
        "this leg is the central plate between the two angles.",
    "Disposición en cada tramo, igual a los dos lados de la junta.":
        "Layout on each member, the same on both sides of the joint.",
    "Cubreplacas (L-1, L-2, 2L-1, 2L-2) o ángulo de empalme anidado (L-3, 2L-3), según la "
    "configuración.":
        "Splice plates (L-1, L-2, 2L-1, 2L-2) or a nested splice angle (L-3, 2L-3), "
        "according to the configuration.",
    "Calcula las verificaciones de AISC 360-22 (Capítulos D, H y J) y del Manual (Partes 7 "
    "y 9) para todas las combinaciones y la disposición de pernos":
        "Computes the checks of AISC 360-22 (Chapters D, H and J) and of the Manual (Parts "
        "7 and 9) for every combination and the bolt layout",
    "Tamaño de malla, malla rápida, hilos de CalculiX y límite de deformación plástica (los "
    "mismos de las otras conexiones)":
        "Mesh size, fast mesh, CalculiX threads and plastic strain limit (the same as the "
        "other connections)",
    "Configuraciones, camino de las fuerzas y estados límite del empalme de angulares (F1 "
    "en un campo abre su sección)":
        "Configurations, load path and limit states of the angle splice (F1 in a field "
        "opens its section)",
    "Casos de carga de servicio: fuerzas del miembro completo (el L o los dos ángulos del "
    "2L) en la junta. N axial (tracción positiva), Vy a lo largo de las alas horizontales, "
    "Vz a lo largo de las verticales, My en el plano de las alas verticales y Mz en el de "
    "las horizontales. Las combinaciones ASCE 7 (LRFD o ASD) se generan de los tipos. Un "
    "número sin unidad se toma en las unidades del proyecto.":
        "Service load cases: forces of the whole member (the L or both angles of the 2L) at "
        "the joint. N axial (tension positive), Vy along the horizontal legs, Vz along the "
        "vertical legs, My in the plane of the vertical legs and Mz in that of the "
        "horizontal legs. The ASCE 7 combinations (LRFD or ASD) are generated from the "
        "types. A number without a unit is taken in the project units.",
    "FEM: perno más exigido del ala vertical": "FEM: most loaded bolt of the vertical leg",
    "FEM: perno más exigido del ala horizontal": "FEM: most loaded bolt of the horizontal leg",
    "FEM: deformación plástica de las placas o ángulos de empalme":
        "FEM: plastic strain of the splice plates or angles",
    "FEM: deformación plástica de los ángulos": "FEM: plastic strain of the angles",
    "Deformación plástica equivalente: máx. {m} % en los ángulos, {e} % en los elementos de "
    "empalme": "Equivalent plastic strain: max. {m} % in the angles, {e} % in the splice "
               "elements",
    " en {s} s. Perno más cargado {f}; deformación plástica de los ángulos {p} %.":
        " in {s} s. Most loaded bolt {f}; plastic strain of the angles {p} %.",
    "Calcula las verificaciones de AISC 360-22 (Capítulos D, H y J) y del Manual (Partes 7 "
    "y 9) para todas las combinaciones y la disposición de pernos, y resuelve con CalculiX "
    "las combinaciones marcadas en Cargas (ángulos, placas o ángulos de empalme y pernos)":
        "Computes the checks of AISC 360-22 (Chapters D, H and J) and of the Manual (Parts "
        "7 and 9) for every combination and the bolt layout, and solves with CalculiX the "
        "combinations ticked in Loads (angles, splice plates or angles, and bolts)",
    "Modelo de elementos finitos": "Finite element model",
    "Curva fuerza-alargamiento": "Force-elongation curve",
    "Curva fuerza-alargamiento del empalme (un modelo CalculiX más)":
        "Force-elongation curve of the splice (one more CalculiX model)",
    "Da el resorte axial del empalme para el modelo de la estructura":
        "Gives the axial spring of the splice for the model of the structure",
    "Además, la curva fuerza-alargamiento (un modelo más).":
        "Also the force-elongation curve (one more model).",
    "Curva fuerza-alargamiento: {n} puntos; N_u = {nu} ({limit}), N_u / P_y = {r}; "
    "K_i = {k} / mm.":
        "Force-elongation curve: {n} points; N_u = {nu} ({limit}), N_u / P_y = {r}; "
        "K_i = {k} / mm.",
    "Curva fuerza-alargamiento: no se pudo resolver: {error}":
        "Force-elongation curve: could not be solved: {error}",
    "Curva N-δ": "N-δ curve",
    "Curva fuerza-alargamiento del empalme (márquela en Identificación)":
        "Force-elongation curve of the splice (tick it in Identificación)",
    "fluencia del miembro": "member yielding",
    "fluencia del miembro P_y = F_y A_g": "member yield P_y = F_y A_g",
    "rotura del primer perno {d} mm": "first bolt rupture {d} mm",
    "Alargamiento del empalme [mm]": "Splice elongation [mm]",
    "Fuerza axial [{unit}]": "Axial force [{unit}]",
})

EN.update({
    # splice of round, rectangular and square HSS
    "Empalme de HSS": "HSS splice",
    "Empalme de HSS: {n} pernos": "HSS splice: {n} bolts",
    "Empalme de HSS: {n} combinaciones calculadas.": "HSS splice: {n} combinations computed.",
    "La disposición no cumple los mínimos de AISC 360-22 (pernos o soldaduras): revise el "
    "bloque {block}.":
        "The layout does not meet the AISC 360-22 minimums (bolts or welds): see the block "
        "{block}.",
    "Configuraciones, camino de las fuerzas y estados límite del empalme de tubos HSS (F1 en "
    "un campo abre su sección)":
        "Configurations, force path and limit states of the HSS splice (F1 on a field opens "
        "its section)",
    "Empalme de HSS redondo con bridas": "Round HSS splice with flanges",
    "Empalme de HSS rectangular con bridas en dos lados":
        "Rectangular HSS splice with flanges on two sides",
    "Empalme de HSS rectangular con bridas en cuatro lados":
        "Rectangular HSS splice with flanges on four sides",
    "Empalme de HSS soldado directo": "HSS splice with direct groove weld",
    "Empalme de HSS con placa de tope": "HSS splice with butt plate",
    "Empalme de HSS con placa pasante": "HSS splice with through plate",
    "Viga o columna de tubo redondo: una brida circular soldada a cada tubo y pernada a la "
    "otra. Axial, cortes, torsión y momentos. AISC 360-22 y Guía de Diseño 24 de AISC.":
        "Beam or column of round tube: a circular flange welded to each tube and bolted to "
        "the other. Axial force, shears, torsion and moments. AISC 360-22 and AISC Design "
        "Guide 24.",
    "Viga o columna de tubo rectangular o cuadrado: bridas soldadas a los tubos con pernos "
    "en dos caras. AISC 360-22, Manual Parte 9 y Guía de Diseño 24.":
        "Beam or column of rectangular or square tube: flanges welded to the tubes with "
        "bolts on two faces. AISC 360-22, Manual Part 9 and Design Guide 24.",
    "Viga o columna de tubo rectangular o cuadrado: bridas soldadas a los tubos con pernos "
    "en las cuatro caras. AISC 360-22, Manual Parte 9 y Guía de Diseño 24.":
        "Beam or column of rectangular or square tube: flanges welded to the tubes with "
        "bolts on the four faces. AISC 360-22, Manual Part 9 and Design Guide 24.",
    "Tubos redondos o rectangulares soldados a tope con CJP o PJP, con transición si cambia "
    "el espesor. AISC 360-22 Capítulo J.":
        "Round or rectangular tubes butt-welded with CJP or PJP, tapered if the thickness "
        "changes. AISC 360-22 Chapter J.",
    "Columna de tubo con una placa entre los dos tramos, cada uno soldado a ella; admite "
    "cambio de sección. AISC 360-22 y Guía de Diseño 24.":
        "Tube column with a plate between the two lengths, each welded to it; allows a "
        "change of section. AISC 360-22 and Design Guide 24.",
    "Placa ranurada en los dos tubos y soldada a sus paredes, simple o en cruz. AISC 360-22 "
    "(Tabla D3.1) y Guía de Diseño 24.":
        "Plate slotted into both tubes and welded to their walls, single or in a cross. "
        "AISC 360-22 (Table D3.1) and Design Guide 24.",
    "Por ejemplo: ET-1, columna eje B-3, nivel 2": "For example: ET-1, column B-3, level 2",
    "Miembro": "Member",
    "Solo para los textos del reporte: las verificaciones son las mismas":
        "For the report texts only: the checks are the same",
    "Tubos": "Tubes",
    "R-1: Brida apernada redonda": "R-1: Round bolted flange",
    "C-1: Brida apernada en dos lados": "C-1: Bolted flange on two sides",
    "C-2: Brida apernada en cuatro lados": "C-2: Bolted flange on four sides",
    "W-1: Soldadura directa CJP o PJP": "W-1: Direct CJP or PJP weld",
    "P-1: Placa de tope entre tubos": "P-1: Butt plate between the tubes",
    "K-1: Placa pasante ranurada": "K-1: Slotted through plate",
    "Tubo A (inferior o izquierdo)": "Tube A (lower or left)",
    "HSS redondo, rectangular o cuadrado, o PIPE, del catálogo AISC":
        "Round, rectangular or square HSS, or PIPE, of the AISC catalogue",
    "Tubo B": "Tube B",
    "Vacío: el mismo del tubo A. Puede cambiar de tamaño o de espesor":
        "Empty: the same as tube A. It may change size or thickness",
    "Acero de los tubos": "Steel of the tubes",
    "ASTM A500 Gr. C del perfil (redondo o rectangular)":
        "ASTM A500 Gr. C of the shape (round or rectangular)",
    "Acero de las placas": "Steel of the plates",
    "Extremos cepillados (compresión por contacto)": "Finished ends (compression by bearing)",
    "Sin contacto, la compresión pasa por las soldaduras":
        "Without bearing, compression goes through the welds",
    "Agrega la verificación de deslizamiento (§J3.9) por el corte y la torsión":
        "Adds the slip check (§J3.9) for the shear and the torsion",
    "Bridas": "Flanges",
    "Del tubo A a la línea de pernos (b)": "From tube A to the bolt line (b)",
    "Desde la cara exterior del tubo A al centro de los pernos":
        "From the outer face of tube A to the bolt centres",
    "Ancho de la brida (diámetro en R-1)": "Flange width (diameter in R-1)",
    "Alto de la brida": "Flange depth",
    "Espesor de la brida del tubo A": "Thickness of the flange of tube A",
    "Espesor de la brida del tubo B": "Thickness of the flange of tube B",
    "Vacío: el mismo de la brida A": "Empty: the same as flange A",
    "Pernos en el círculo (R-1)": "Bolts on the circle (R-1)",
    "Caras con pernos (C-1)": "Faces with bolts (C-1)",
    "En las caras de ancho B (líneas a lo largo de y)": "On the B faces (lines along y)",
    "En las caras de alto H (líneas a lo largo de z)": "On the H faces (lines along z)",
    "Pernos por línea a lo ancho": "Bolts per line along the width",
    "En cada una de las dos líneas paralelas al ancho B":
        "On each of the two lines parallel to the width B",
    "Paso a lo ancho": "Pitch along the width",
    "Pernos por línea a lo alto": "Bolts per line along the depth",
    "En cada una de las dos líneas paralelas al alto H":
        "On each of the two lines parallel to the depth H",
    "Paso a lo alto": "Pitch along the depth",
    "Filete del tubo A a la placa": "Fillet of tube A to the plate",
    "Alrededor de todo el tubo": "All around the tube",
    "Filete del tubo B a la placa": "Fillet of tube B to the plate",
    "Vacío: el mismo del tubo A": "Empty: the same as tube A",
    "Soldadura directa (W-1)": "Direct weld (W-1)",
    "CJP (penetración completa)": "CJP (complete penetration)",
    "PJP (penetración parcial)": "PJP (partial penetration)",
    "Garganta efectiva de la PJP": "Effective throat of the PJP",
    "Transición biselada si cambia el espesor": "Tapered transition if the thickness changes",
    "Pendiente 1:2.5 en el tubo más grueso (AWS D1.1)":
        "1:2.5 slope on the thicker tube (AWS D1.1)",
    "Placa de tope": "Butt plate",
    "Ancho (diámetro en tubos redondos)": "Width (diameter for round tubes)",
    "Placa pasante": "Through plate",
    "Más ancha que el tubo para soldar por fuera": "Wider than the tube, to weld outside",
    "Ancho de la segunda placa (cruz)": "Width of the second plate (cross)",
    "Vacío: una sola placa": "Empty: one plate only",
    "Filete de la placa al tubo": "Fillet of the plate to the tube",
    "Largo de cada filete": "Length of each fillet",
    "Separación entre los extremos de los tubos": "Gap between the tube ends",
    "Holgura de la ranura": "Slot clearance",
    "Atiezadores": "Stiffeners",
    "Lleva atiezadores (cartelas)": "Has stiffeners (ribs)",
    "Espesor t_s": "Thickness t_s",
    "Guía de Diseño 39: al menos el espesor de la pared por F_y del tubo / F_ys":
        "Design Guide 39: at least the wall thickness times F_y of the tube / F_ys",
    "El de las placas": "That of the plates",
    "Alto h_st desde la cara del tubo": "Height h_st from the tube face",
    "Vacío: hasta el borde de la placa": "Empty: up to the plate edge",
    "Largo L_st a lo largo del tubo": "Length L_st along the tube",
    "Vacío: h_st/tan 30° (Guía de Diseño 39, Ec. 4-4)":
        "Empty: h_st/tan 30° (Design Guide 39, Eq. 4-4)",
    "Filete a la placa (a cada lado)": "Fillet to the plate (each side)",
    "Vacío: CJP. Debe desarrollar la fluencia en tracción del atiezador":
        "Empty: CJP. It must develop the tensile yield of the stiffener",
    "Filete al tubo (a cada lado)": "Fillet to the tube (each side)",
    "Vacío: CJP. Debe desarrollar la fluencia en corte del atiezador":
        "Empty: CJP. It must develop the shear yield of the stiffener",
    "Entre pernos consecutivos (bridas)": "Between consecutive bolts (flanges)",
    "Uno cada n espacios entre pernos": "One every n gaps between bolts",
    "1: entre todos los pernos consecutivos de la línea o del círculo":
        "1: between all consecutive bolts of the line or the circle",
    "En línea con las paredes del tubo (C-1, C-2)": "In line with the tube walls (C-1, C-2)",
    "En los extremos de cada cara con pernos": "At the ends of each bolted face",
    "Atiezadores por cara (P-1; en total si es redondo)":
        "Stiffeners per face (P-1; in all if round)",
    "En el tubo menor, sobre el desfase de las paredes":
        "On the smaller tube, over the wall offset",
    "Cartelas soldadas al tubo y a la placa (R-1, C-1, C-2 en los dos tubos; P-1 en el tubo "
    "menor). Espesor, esbeltez, largo y soldaduras según la Guía de Diseño 39; la brida "
    "entre atiezadores se calcula con líneas de fluencia (interpretación del programa) y el "
    "modelo CalculiX la confirma.":
        "Ribs welded to the tube and to the plate (R-1, C-1, C-2 on both tubes; P-1 on the "
        "smaller tube). Thickness, slenderness, length and welds per Design Guide 39; the "
        "flange between stiffeners is computed with yield lines (an interpretation of the "
        "program) and the CalculiX model confirms it.",
    "Tubo A (inferior en una columna, izquierdo en una viga) y tubo B a cada lado de la "
    "junta. Ejes: x a lo largo del miembro, y a lo ancho (B), z a lo alto (H).":
        "Tube A (the lower one of a column, the left one of a beam) and tube B on each "
        "side of the joint. Axes: x along the member, y along the width (B), z along the "
        "depth (H).",
    "Configuraciones R-1, C-1 y C-2: una brida soldada a cada tubo y pernada a la otra.":
        "Configurations R-1, C-1 and C-2: a flange welded to each tube and bolted to the "
        "other.",
    "Filetes de los tubos a las bridas (R-1, C-1, C-2) o a la placa de tope (P-1); "
    "soldadura directa en W-1. El electrodo vale también para la placa pasante.":
        "Fillets of the tubes to the flanges (R-1, C-1, C-2) or to the butt plate (P-1); "
        "direct weld in W-1. The electrode also applies to the through plate.",
    "Configuración P-1: una placa entre los dos tubos, cada uno soldado a ella.":
        "Configuration P-1: a plate between the two tubes, each welded to it.",
    "Configuración K-1: placa ranurada en los dos tubos y soldada a sus paredes.":
        "Configuration K-1: a plate slotted into both tubes and welded to their walls.",
    "Casos de carga de servicio: fuerzas en la junta. N axial (tracción positiva, "
    "compresión negativa), Vy a lo ancho (B), Vz a lo alto (H), T torsión, My con tracción "
    "del lado +z y Mz con tracción del lado +y. Todas las configuraciones toman las seis "
    "fuerzas. Las combinaciones ASCE 7 (LRFD o ASD) se generan de los tipos. Un número sin "
    "unidad se toma en las unidades del proyecto.":
        "Service load cases: forces at the joint. Axial N (tension positive, compression "
        "negative), Vy along the width (B), Vz along the depth (H), T torsion, My with "
        "tension on the +z side and Mz with tension on the +y side. Every configuration "
        "takes the six forces. The ASCE 7 combinations (LRFD or ASD) are generated from the "
        "types. A number without a unit is taken in the project units.",
    "FEM: tracción del perno más exigido (con palanca)":
        "FEM: tension of the most loaded bolt (with prying)",
    "FEM: cortante del perno más exigido": "FEM: shear of the most loaded bolt",
    "FEM: soldadura del tubo A a su placa": "FEM: weld of tube A to its plate",
    "FEM: soldadura del tubo B a su placa": "FEM: weld of tube B to its plate",
    "FEM: deformación plástica de los tubos": "FEM: plastic strain of the tubes",
    "FEM: deformación plástica de las placas": "FEM: plastic strain of the plates",
    "FEM: deformación plástica de los atiezadores": "FEM: plastic strain of the stiffeners",
    "FEM: soldadura de los atiezadores del tubo A a la placa":
        "FEM: weld of the stiffeners of tube A to the plate",
    "FEM: soldadura de los atiezadores del tubo B a la placa":
        "FEM: weld of the stiffeners of tube B to the plate",
    "Deformación plástica equivalente: máx. {m} % en los tubos, {e} % en las placas":
        "Equivalent plastic strain: max. {m} % in the tubes, {e} % in the plates",
    " en {s} s. Perno más traccionado {f}; deformación plástica de los tubos {p} %.":
        " in {s} s. Bolt with the largest tension {f}; plastic strain of the tubes {p} %.",
    "Esta configuración se verifica solo con el diseño analítico (sin modelo CalculiX).":
        "This configuration is checked with the analytic design only (no CalculiX model).",
    "Calcula las verificaciones de AISC 360-22 (Capítulos D a K), del Manual (Partes 7 y 9) "
    "y de la Guía de Diseño 24 para todas las combinaciones y la disposición, y resuelve "
    "con CalculiX las combinaciones marcadas en Cargas (bridas y placa de tope)":
        "Computes the checks of AISC 360-22 (Chapters D to K), of the Manual (Parts 7 and 9) "
        "and of Design Guide 24 for every combination and the layout, and solves with "
        "CalculiX the combinations ticked in Loads (flanges and butt plate)",
"R_y del acero del tubo": "R_y of the tube steel",
    "momento plástico del tubo M_p": "plastic moment of the tube M_p",
    "Giro del extremo [mrad]": "Rotation of the end [mrad]",
    "momento plástico del tubo": "plastic moment of the tube",
    "Curva momento-giro: {n} puntos; M_u = {mu} ({limit}), M_u / M_p = {r}; K_i = {k} / rad.":
        "Moment-rotation curve: {n} points; M_u = {mu} ({limit}), M_u / M_p = {r}; "
        "K_i = {k} / rad.",
    "La curva se calcula con CalculiX al resolver: las vigas siempre la tienen; en una "
    "columna, márquela en Identificación.":
        "The curve is computed with CalculiX when solving: beams always have it; for a "
        "column, tick it in Identification.",
    "Curva momento-giro de un empalme de columna (un modelo CalculiX más)":
        "Moment-rotation curve of a column splice (one more CalculiX model)",
    "Las vigas siempre la tienen. Da el resorte de giro del empalme para el modelo de la "
    "estructura": "Beams always have it. Gives the rotational spring of the splice for the "
                  "model of the structure",
    "Curva momento-giro del empalme (vigas siempre; columnas si se marca en Identificación)":
        "Moment-rotation curve of the splice (beams always; columns when ticked in "
        "Identification)",
    "Diseño sísmico de la columna (AISC 341-22)": "Seismic design of the column (AISC 341-22)",
    "Agrega las combinaciones de capacidad y los requisitos de AISC 341 (solo columnas)":
        "Adds the capacity combinations and the requirements of AISC 341 (columns only)",
    "Columna del sistema sismorresistente (§D2.5)":
        "Column of the seismic force-resisting system (§D2.5)",
    "Columna de pórtico especial a momento, SMF (§D2.5 y §E3.6g)":
        "Column of a special moment frame, SMF (§D2.5 and §E3.6g)",
    "Las verificaciones son las mismas; una viga tiene siempre la curva momento-giro y una "
    "columna puede tener diseño sísmico (AISC 341)":
        "The checks are the same; a beam always has the moment-rotation curve and a column "
        "may have seismic design (AISC 341)",
})

# The verdict rule shared by every connection (openfemconex.verdict)
EN.update({
    "Regla del veredicto: las verificaciones analíticas y las del modelo CalculiX entran "
    "juntas. En cada verificación rige la mayor razón de los dos métodos, y la conexión cumple "
    "solo si cumplen todas: si una no cumple, analítica o FEM, la conexión no cumple.":
        "Verdict rule: the analytic checks and those of the CalculiX model enter together. In "
        "each check the larger ratio of the two methods governs, and the connection passes "
        "only when all of them pass: if one fails, analytic or FEM, the connection fails.",
    "analítico": "analytic",
    "Gobierna": "Governs",
    "No": "No",
    "fracción de la carga alcanzada": "fraction of the load reached",
    "placa con rigidizadores: el método de DG1 no los considera; rige la verificación con el "
    "modelo CalculiX": "plate with stiffeners: the DG1 method does not include them; the "
                       "check with the CalculiX model governs",
})

EN.update({
    # column supported on a beam
    "Columna sobre viga": "Column on beam",
    "Columna sobre viga: {n} pernos": "Column on beam: {n} bolts",
    "Columna sobre viga: {n} combinaciones calculadas.":
        "Column on beam: {n} combinations computed.",
    "Esta conexión se verifica por ahora solo con el diseño analítico (el modelo CalculiX "
    "llega en la próxima versión).":
        "This connection is checked with the analytic design only for now (the CalculiX "
        "model comes in the next version).",
    "Columna inferior": "Lower column",
    "Configuraciones, camino de las fuerzas y estados límite de la columna apoyada sobre una "
    "viga (F1 en un campo abre su sección)":
        "Configurations, force path and limit states of the column supported on a beam (F1 "
        "on a field opens its section)",
    "Tamaño de malla, hilos de CalculiX y límite de deformación plástica (los mismos de las "
    "otras conexiones)":
        "Mesh size, CalculiX threads and plastic strain limit (the same as the other "
        "connections)",
    "Calcula las verificaciones de AISC 360-22 (§J10 y Capítulo J), del Manual (Partes 7 y "
    "9) y de las Guías de Diseño 9 y 13 para todas las combinaciones y la disposición":
        "Computes the checks of AISC 360-22 (§J10 and Chapter J), the Manual (Parts 7 and "
        "9) and Design Guides 9 and 13 for every combination and the layout",
    "Columna sobre viga con placa apernada": "Column on beam with bolted plate",
    "Columna sobre viga con atiezadores": "Column on beam with stiffeners",
    "Columna soldada sobre viga": "Column welded on beam",
    "Columna arriba y abajo de la viga": "Column above and below the beam",
    "Columna W o HSS soldada a una placa base apernada al ala superior de una viga W. AISC "
    "360-22 §J10, Manual Partes 7 y 9.":
        "W or HSS column welded to a base plate bolted to the top flange of a W beam. AISC "
        "360-22 §J10, Manual Parts 7 and 9.",
    "Placa base apernada al ala con atiezadores de apoyo a los dos lados del alma bajo la "
    "columna. AISC 360-22 §J10.8 y Guía de Diseño 13.":
        "Base plate bolted to the flange with bearing stiffeners on both sides of the web "
        "under the column. AISC 360-22 §J10.8 and Design Guide 13.",
    "Columna W o HSS soldada directamente al ala superior de la viga, con atiezadores "
    "opcionales. AISC 360-22 §J2 y §J10.":
        "W or HSS column welded directly to the beam top flange, with optional stiffeners. "
        "AISC 360-22 §J2 and §J10.",
    "La viga pasa entre una columna superior y una inferior con placas apernadas a las dos "
    "alas; pandeo del alma por compresión (§J10.5).":
        "The beam runs between an upper and a lower column with plates bolted to both "
        "flanges; web compression buckling (§J10.5).",
    "Por ejemplo: CV-1, columna eje C-4 sobre viga V-12":
        "For example: CV-1, column C-4 on beam V-12",
    "A-1: Placa base apernada al ala de la viga": "A-1: Base plate bolted to the beam flange",
    "A-2: Placa apernada con atiezadores de apoyo":
        "A-2: Bolted plate with bearing stiffeners",
    "A-3: Columna soldada al ala de la viga": "A-3: Column welded to the beam flange",
    "A-4: Columna arriba y abajo de la viga": "A-4: Column above and below the beam",
    "W, HSS rectangular, cuadrado o redondo, o PIPE, del catálogo AISC":
        "W, rectangular, square or round HSS, or PIPE, from the AISC catalogue",
    "Orientación de la columna": "Column orientation",
    "Alma (d) a lo largo de la viga": "Web (d) along the beam",
    "Girada 90° (alas a lo largo de la viga)": "Turned 90° (flanges along the beam)",
    "Del perfil (A992 en W, A500 Gr. C en HSS)": "Of the shape (A992 for W, A500 Gr. C for HSS)",
    "Columna inferior (A-4)": "Lower column (A-4)",
    "Vacío: la misma de arriba": "Empty: the same as above",
    "Columna inferior con fuerzas propias (A-4)": "Lower column with its own forces (A-4)",
    "Agrega las columnas Ni a Ti en Cargas; si no, la columna inferior toma las mismas "
    "fuerzas que la superior":
        "Adds the columns Ni to Ti in Loads; otherwise the lower column takes the same forces "
        "as the upper one",
    "Excentricidad del eje de la columna al alma": "Offset of the column axis from the web",
    "A lo ancho de la viga (y); 0 con la columna centrada sobre el alma":
        "Across the beam (y); 0 with the column centred on the web",
    "Extremo de la columna cepillado (compresión por contacto)":
        "Milled column end (compression by bearing)",
    "§J1.4 y §M2.6: la soldadura solo toma tracción y corte":
        "§J1.4 and §M2.6: the weld takes only tension and shear",
    "Distancia del eje de la columna al extremo de la viga":
        "Distance from the column axis to the beam end",
    "Vacío: la columna está en el vano (lejos del extremo)":
        "Empty: the column is in the span (away from the end)",
    "Alas arriostradas lateralmente en la columna": "Flanges laterally braced at the column",
    "Con las alas arriostradas no aplica el pandeo lateral del alma (§J10.4)":
        "With braced flanges, web sidesway buckling does not apply (§J10.4)",
    "Largo no arriostrado de las alas (l)": "Unbraced length of the flanges (l)",
    "Mayor largo sin arriostrar de cualquiera de las alas en la columna (§J10.4)":
        "Largest unbraced length of either flange at the column (§J10.4)",
    "Ala cargada restringida al giro": "Loaded flange restrained against rotation",
    "Ec. J10-6; si no, Ec. J10-7": "Eq. J10-6; otherwise Eq. J10-7",
    "Distancia entre restricciones a torsión": "Distance between torsional restraints",
    "Vigas transversales o puntales a cada lado de la columna. Vacío: ninguna (con torsión, "
    "la verificación no cumple)":
        "Transverse beams or kickers on both sides of the column. Empty: none (with torsion, "
        "the check fails)",
    "De una restricción a la columna": "From one restraint to the column",
    "Vacío: la columna en el centro": "Empty: the column at the centre",
    "Placa y pernos": "Plate and bolts",
    "Largo de la placa (a lo largo de la viga)": "Plate length (along the beam)",
    "Ancho de la placa (a lo ancho de la viga)": "Plate width (across the beam)",
    "Espesor de la placa": "Plate thickness",
    "Acero de las placas y atiezadores": "Steel of the plates and stiffeners",
    "Filas a lo largo de la viga": "Rows along the beam",
    "Las filas quedan fuera de la columna, a cada lado":
        "The rows lie outside the column, on each side",
    "Paso a lo largo de la viga": "Pitch along the beam",
    "Pernos por fila (a lo ancho)": "Bolts per row (across)",
    "Gramil a lo ancho": "Gage across",
    "Entre los pernos de una fila; los agujeros deben quedar fuera del filete del ala con el "
    "alma":
        "Between the bolts of a row; the holes must clear the flange-to-web fillet",
    "Agrega la verificación de deslizamiento (§J3.9), superficie clase A":
        "Adds the slip check (§J3.9), class A surface",
    "Soldadura de la columna": "Column weld",
    "Filete alrededor de la columna": "Fillet all around the column",
    "Filete": "Fillet",
    "Alrededor de toda la columna (alas y alma de una W)":
        "All around the column (flanges and web of a W)",
    "Con atiezadores de apoyo (A-3, A-4)": "With bearing stiffeners (A-3, A-4)",
    "Siempre en A-2; nunca en A-1": "Always in A-2; never in A-1",
    "Pares": "Pairs",
    "Dos pares, bajo las caras de la columna": "Two pairs, under the column faces",
    "Un par, bajo el eje": "One pair, under the axis",
    "Ancho de cada atiezador (desde el alma)": "Width of each stiffener (from the web)",
    "Recorte de la esquina": "Corner clip",
    "Filete al alma (en las dos caras)": "Fillet to the web (both faces)",
    "Vacío o 0: no se verifica": "Empty or 0: not checked",
    "Altura completa": "Full depth",
    "Ejes de la viga: x a lo largo, y a lo ancho, z hacia arriba; origen en la cara superior "
    "del ala, sobre el alma.":
        "Beam axes: x along, y across, z up; origin on the top face of the flange, on the "
        "web.",
    "Datos de la viga en la columna: cercanía al extremo (§J10), arriostramiento de las alas "
    "(§J10.4) y restricciones a la torsión (Guía de Diseño 9).":
        "Beam data at the column: closeness to the end (§J10), flange bracing (§J10.4) and "
        "torsional restraints (Design Guide 9).",
    "Configuraciones A-1, A-2 y A-4: placa soldada a la columna y apernada al ala. Las filas "
    "de pernos quedan a lo largo de la viga, centradas en el eje de la columna.":
        "Configurations A-1, A-2 and A-4: plate welded to the column and bolted to the "
        "flange. The bolt rows run along the beam, centred on the column axis.",
    "Atiezadores de apoyo a los dos lados del alma bajo la columna (§J10.8): toman toda la "
    "compresión.":
        "Bearing stiffeners on both sides of the web under the column (§J10.8): they take "
        "the full compression.",
    "Perfiles": "Shapes",
    "FEM: soldadura de la columna": "FEM: column weld",
    "FEM: deformación plástica de la viga": "FEM: plastic strain of the beam",
    "FEM: deformación plástica de la columna": "FEM: plastic strain of the column",
    "Deformación plástica equivalente: máx. {m} % en la viga, {c} % en la columna":
        "Equivalent plastic strain: max. {m} % in the beam, {c} % in the column",
    "Curva momento-giro (un modelo CalculiX más por eje)":
        "Moment-rotation curve (one more CalculiX model per axis)",
    "Ejes de la curva": "Axes of the curve",
    "y (M_y, en el plano de la viga)": "y (M_y, in the plane of the beam)",
    "x (M_x, alrededor del eje de la viga)": "x (M_x, about the beam axis)",
    "Los dos": "Both",
    "momento plástico de la columna M_p": "plastic moment of the column M_p",
    "Giro de la cabeza de la columna [mrad]": "Rotation of the column top [mrad]",
    "Columna sobre viga: {n} modelos CalculiX listos.": "Column on beam: {n} CalculiX models done.",
    "Curva momento-giro {axis}: {n} puntos; M_u = {mu} ({limit}), M_u / M_p = {r}; K_i = {k}.":
        "Moment-rotation curve {axis}: {n} points; M_u = {mu} ({limit}), M_u / M_p = {r}; "
        "K_i = {k}.",
    "Curva momento-giro {axis}: no se pudo resolver: {error}":
        "Moment-rotation curve {axis}: could not be solved: {error}",
    "La curva se calcula con CalculiX al resolver, si se marca en Identificación.":
        "The curve is solved with CalculiX when it is ticked in Identification.",
    "La huella de la columna redonda se sale de la placa o del ala donde se apoya.":
        "The footprint of the round column runs off the plate or flange it stands on.",
    "Además, el ensayo de deriva de AISC 341 (un modelo más).":
        "Also the AISC 341 drift test (one more model).",
    "Ensayo de deriva (AISC 341): deriva máxima {t} rad, momento en la cara a {d} rad {m} "
    "(0,80 M_p = {need}).":
        "Drift test (AISC 341): maximum drift {t} rad, moment at the face at {d} rad {m} "
        "(0.80 M_p = {need}).",
    "Ensayo de deriva (AISC 341): no se pudo resolver: {error}":
        "Drift test (AISC 341): could not be solved: {error}",
    "no se alcanza": "not reached",
    " en {s} s. Perno del alma más cargado {f}; deformación plástica de la viga {p} %.":
        " in {s} s. Most loaded web bolt {f}; beam plastic strain {p} %.",
    " en {s} s. Perno más traccionado {f}; deformación plástica de la viga {p} %.":
        " in {s} s. Most loaded bolt {f}; plastic strain of the beam {p} %.",
    "momento plástico de la columna": "plastic moment of the column",
    "rígida (giro de la junta despreciable)": "rigid (negligible joint rotation)",
})

EN.update({  # butt plate between W columns (splice_column_butt)
    "Placa de tope entre columnas": "Butt plate between columns",
    "Placa de tope": "Butt plate",
    "Empalme de columna con placa de tope": "Column splice with butt plate",
    "Columnas de distinto peralte soldadas con filete a una placa de tope entre ellas, con "
    "atiezadores opcionales sobre la menor. Cálculo analítico AISC 360-22 (§J2, §J4, §J7) y "
    "Guía de Diseño 39, y CalculiX.":
        "Columns of different depth fillet-welded to a butt plate between them, with "
        "optional stiffeners on the shallower one. Analytic design to AISC 360-22 (§J2, "
        "§J4, §J7) and Design Guide 39, and CalculiX.",
    "Espesor de la placa": "Plate thickness",
    "Ancho (a lo largo de las alas)": "Width (along the flanges)",
    "Largo (a lo largo del alma)": "Length (along the web)",
    "Al menos el peralte de la columna mayor más sus filetes":
        "At least the depth of the deeper column plus its fillets",
    "Acero de la placa": "Plate steel",
    "Filete de la columna superior (todo alrededor)": "Fillet of the upper column (all around)",
    "Filete de la columna inferior (todo alrededor)": "Fillet of the lower column (all around)",
    "Atiezadores por ala": "Stiffeners per flange",
    "Al menos 2: los exteriores en las puntas del ala de la columna menor":
        "At least 2: the outer ones at the flange tips of the shallower column",
    "Guía de Diseño 39 Ec. 3-36: al menos t_f F_y,col / F_y,st":
        "Design Guide 39 Eq. 3-36: at least t_f F_y,col / F_y,st",
    "Alto h_st desde el ala": "Height h_st from the flange",
    "Vacío: hasta la cara exterior del ala de la columna mayor":
        "Empty: up to the outer face of the deeper column flange",
    "Largo L_st a lo largo de la columna": "Length L_st along the column",
    "Filete a la placa (a cada lado)": "Fillet to the plate (each side)",
    "Filete al ala (a cada lado)": "Fillet to the flange (each side)",
    "Placa entre dos columnas de distinto peralte, cada una soldada a ella con filete todo "
    "alrededor. El ala de la columna menor apoya sobre la placa en voladizo hasta el ala de "
    "la mayor. El electrodo está en Soldaduras.":
        "Plate between two columns of different depth, each fillet-welded to it all "
        "around. The flange of the shallower column bears on the plate, which cantilevers "
        "to the flange of the deeper one. The electrode is on the Welds page.",
    "Cartelas sobre la columna menor, soldadas a sus alas y a la placa: la placa trabaja "
    "entre ellas (líneas de fluencia, interpretación del programa).":
        "Ribs on the shallower column, welded to its flanges and to the plate: the plate "
        "works between them (yield lines, program interpretation).",
    "FEM: filete más exigido de una columna a la placa de tope":
        "FEM: most loaded fillet of a column to the butt plate",
    "Soldaduras de las columnas a la placa": "Welds of the columns to the plate",
    "Atiezadores (cartelas)": "Stiffeners (ribs)",
    "Tamaño de la placa de tope: espacio para las dos columnas, sus filetes y los "
    "atiezadores. No depende de las cargas.":
        "Size of the butt plate: room for both columns, their fillets and the stiffeners. "
        "It does not depend on the loads.",
    "Inclinación de la columna en x-z (°)": "Column inclination in x-z (°)",
    "Pendiente de la viga (°)": "Slope of the beam (°)",
    "Hasta 15°; positiva si la viga sube hacia el lado 2 (+x). La placa sigue a la viga y la "
    "columna, vertical, se corta en bisel":
        "Up to 15°; positive when the beam rises toward side 2 (+x). The plate follows the "
        "beam and the vertical column is cut on a bevel",
    "Cargas verticales y horizontales (viga con pendiente)":
        "Vertical and horizontal loads (sloped beam)",
    "V1, V2 y P verticales y Hx horizontal. Si no, van en los ejes de la viga: "
    "perpendiculares a ella y a lo largo":
        "V1, V2 and P vertical and Hx horizontal. Otherwise they are in the axes of the beam: "
        "perpendicular to it and along it",
    "Altura de la viga": "Beam depth",
    "De altura constante": "Constant depth",
    "De altura variable, de tres placas (VC-7)": "Variable depth, built up of three plates (VC-7)",
    "Acartelada (VC-8)": "Haunched (VC-8)",
    "La acartelada es la viga W de Perfiles con una cartela debajo; la variable, una viga "
    "armada con las placas de esta página":
        "The haunched beam is the W beam of Shapes with a haunch under it; the one of "
        "variable depth, a built-up beam with the plates of this page",
    "Altura de la viga variable sobre la columna": "Depth of the variable beam over the column",
    "Altura total, donde es mayor": "Total depth, where it is largest",
    "Altura de la cartela bajo la viga": "Depth of the haunch under the beam",
    "Sobre la columna, con el espesor de su ala":
        "Over the column, with the thickness of its flange",
    "Ancho del ala de placa": "Width of the flange plate",
    "Las dos alas de la viga variable, o el ala de la cartela":
        "Both flanges of the variable beam, or the flange of the haunch",
    "Espesor del ala de placa": "Thickness of the flange plate",
    "Espesor del alma de placa": "Thickness of the web plate",
    "Acero de las placas de la viga": "Steel of the beam plates",
    "Largo del ala inferior plana sobre la columna":
        "Length of the flat bottom flange over the column",
    "Paralela a la placa superior y centrada en la columna; debe cubrir la placa":
        "Parallel to the cap plate and centered on the column; it must cover the plate",
    "Ángulo del ala inferior, lado 1 (°)": "Angle of the bottom flange, side 1 (°)",
    "Ángulo del ala inferior, lado 2 (°)": "Angle of the bottom flange, side 2 (°)",
    "Lo que sube al alejarse de la columna, hasta 30°":
        "How much it rises away from the column, up to 30°",
    "Ángulo del ala superior, lado 1 (°)": "Angle of the top flange, side 1 (°)",
    "Ángulo del ala superior, lado 2 (°)": "Angle of the top flange, side 2 (°)",
    "Positivo si baja al alejarse de la columna. Un ala recta con pendiente lleva ángulos "
    "opuestos en los dos lados":
        "Positive when it falls away from the column. A straight sloped flange has opposite "
        "angles on both sides",
    "Positivo si baja al alejarse de la columna": "Positive when it falls away from the column",
    "Del eje de la columna al final de la cartela, lado 1":
        "From the column axis to the end of the haunch, side 1",
    "Del eje de la columna al final de la cartela, lado 2":
        "From the column axis to the end of the haunch, side 2",
    "0 solo si la viga termina sobre el ala inferior plana":
        "0 only when the beam ends over the flat bottom flange",
    "Filete del alma a las alas (en las dos caras)":
        "Fillet of the web to the flanges (both faces)",
    "También el de la cartela a la viga W": "Also that of the haunch to the W beam",
    "Con atiezadores en los quiebres del ala inferior":
        "With stiffeners at the breaks of the bottom flange",
    "Toman la fuerza que la compresión o la tracción del ala deja a lo alto del alma donde "
    "cambia de dirección":
        "They take the force that the compression or tension of the flange leaves along the "
        "depth of the web where it changes direction",
    "Ancho de cada atiezador del quiebre": "Width of each stiffener at the break",
    "Espesor de los atiezadores del quiebre": "Thickness of the stiffeners at the break",
    "Recorte de la esquina de los atiezadores del quiebre":
        "Corner clip of the stiffeners at the break",
    "Filete de los atiezadores del quiebre al alma":
        "Fillet of the stiffeners at the break to the web",
    "La viga es más alta sobre la columna y su ala inferior sube a cada lado desde el final "
    "de la parte plana. El pandeo lateral de la viga variable como miembro va en el análisis "
    "global.":
        "The beam is deeper over the column and its bottom flange rises on each side from the"
        " end of the flat part. Lateral-torsional buckling of the variable beam as a member "
        "belongs to the global analysis.",
    "el ángulo de las alas de la viga está limitado a 30°: alargue la cartela o reduzca el "
    "ángulo":
        "the angle of the beam flanges is limited to 30°: lengthen the haunch or reduce the "
        "angle",
    "la viga debe tener su mayor altura sobre la columna: el ángulo del ala inferior es "
    "positivo o cero":
        "the beam must be deepest over the column: the angle of the bottom flange is positive"
        " or zero",
    "la cartela debe terminar más allá del ala inferior plana":
        "the haunch must end beyond the flat bottom flange",
    "el lado sin cartela debe terminar sobre el ala inferior plana":
        "the side without a haunch must end over the flat bottom flange",
    "la cartela debe ser más alta que el espesor de su ala":
        "the haunch must be deeper than the thickness of its flange",
    "las placas de la viga no forman una sección I: revise su altura, ancho y espesores":
        "the plates of the beam do not make an I section: check its depth, width and "
        "thicknesses",
    "la pendiente de la viga está limitada a 15°": "the slope of the beam is limited to 15°",
    "Inclinación de la columna en y-z (°)": "Column inclination in y-z (°)",
    "Ángulo con la vertical visto en la elevación a lo largo de la viga; positivo hacia "
    "+x. Máximo 30°":
        "Angle from the vertical seen in the elevation along the beam; positive towards "
        "+x. At most 30°",
    "Ángulo con la vertical visto en la elevación a lo ancho; positivo hacia +y. Máximo "
    "30°":
        "Angle from the vertical seen in the elevation across the beam; positive towards "
        "+y. At most 30°",
    "Gira la cabeza de la columna bajo momento puro: da el resorte de giro del apoyo para "
    "el modelo de la estructura":
        "Turns the column top under pure moment: gives the rotational spring of the "
        "support for the model of the structure",
})


EN.update({
    "Columna sobre viga HSS": "Column on HSS beam",
    "Columna W o HSS soldada a la cara superior de una viga HSS rectangular, directamente "
    "o con una placa soldada al tubo. AISC 360-22 Capítulo K.":
        "W or HSS column welded to the top face of a rectangular HSS beam, directly or "
        "through a plate welded to the tube. AISC 360-22 Chapter K.",
    "B-1: Columna soldada sobre viga HSS": "B-1: Column welded on an HSS beam",
    "Placa de apoyo": "Bearing plate",
    "Columna sobre una placa soldada al tubo (B-1)": "Column on a plate welded to the tube (B-1)",
    "Si no, la columna se suelda directamente a la cara del tubo":
        "Otherwise the column is welded directly to the face of the tube",
    "Si llega a las esquinas del tubo, se suelda a ellas con biseles abocinados":
        "When it reaches the corners of the tube it is welded to them with flare-bevel welds",
    "Filete de la placa al tubo": "Fillet of the plate to the tube",
    "W, M, S o HP del catálogo AISC; en B-1, HSS rectangular o cuadrado":
        "W, M, S or HP of the AISC catalogue; in B-1, rectangular or square HSS",
    "Configuración B-1 (viga HSS): placa entre la columna y la cara superior del tubo, "
    "soldada al tubo en todo su contorno. Reparte la carga sobre la cara y puede llegar a "
    "las paredes laterales.":
        "Configuration B-1 (HSS beam): plate between the column and the top face of the "
        "tube, welded to the tube all around. It spreads the load over the face and may "
        "reach the sidewalls.",
    "Casos de carga de servicio: fuerzas de la columna en la cara superior de la placa, en "
    "ejes de la viga (x a lo largo, y a lo ancho, z hacia arriba). N axial (tracción "
    "positiva, compresión negativa), Vx y Vy cortantes, Mx momento alrededor del eje de la "
    "viga, My momento en el plano de la viga, T torsión de la columna; Mb momento de la "
    "viga en la columna (§J10.4); sobre una viga HSS, Nb fuerza axial de la viga (Q_f de "
    "§K1.3). En A-4 con fuerzas propias, Ni a Ti son las de la columna inferior. Con la "
    "columna inclinada, N, V y M van en ejes de la columna (N a lo largo de su eje). Las "
    "combinaciones ASCE 7 (LRFD o ASD) se generan de los tipos. Un número sin unidad se "
    "toma en las unidades del proyecto.":
        "Service load cases: column forces at the top face of the plate, in beam axes (x "
        "along, y across, z up). N axial (tension positive, compression negative), Vx and "
        "Vy shears, Mx moment about the beam axis, My moment in the plane of the beam, T "
        "column torsion; Mb beam moment at the column (§J10.4); on an HSS beam, Nb axial "
        "force of the beam (Q_f of §K1.3). In A-4 with their own forces, Ni to Ti are those "
        "of the column below. With an inclined column, N, V and M are in column axes (N "
        "along its axis). The ASCE 7 combinations (LRFD or ASD) are generated from the "
        "types. A number without a unit is taken in the project units.",
})


EN.update({  # HSS splice with side plates (S-1)
    "Ancho de las cubreplacas (±z)":
        "Width of the side plates (±z)",
    "Espesor de las cubreplacas (±z)":
        "Thickness of the side plates (±z)",
    "De la última fila al borde de la cubreplaca (±z)":
        "Last row to the side plate end (±z)",
    "Del extremo del tubo a la primera fila (±z)":
        "Tube end to the first row (±z)",
    "Filas de pernos en cada tubo (±z)":
        "Bolt rows on each tube (±z)",
    "Gramil entre líneas (±z)":
        "Gage between lines (±z)",
    "Líneas de pernos (±z)":
        "Bolt lines (±z)",
    "Paso entre filas (±z)":
        "Pitch between rows (±z)",
    "Ancho de las cubreplacas (±y)":
        "Width of the side plates (±y)",
    "Espesor de las cubreplacas (±y)":
        "Thickness of the side plates (±y)",
    "De la última fila al borde de la cubreplaca (±y)":
        "Last row to the side plate end (±y)",
    "Del extremo del tubo a la primera fila (±y)":
        "Tube end to the first row (±y)",
    "Filas de pernos en cada tubo (±y)":
        "Bolt rows on each tube (±y)",
    "Gramil entre líneas (±y)":
        "Gage between lines (±y)",
    "Líneas de pernos (±y)":
        "Bolt lines (±y)",
    "Paso entre filas (±y)":
        "Pitch between rows (±y)",
    "0 con extremos cepillados: la compresión pasa por contacto":
        "0 with finished ends: compression goes by bearing",
    "A lo largo del miembro, en cada tubo":
        "Along the member, on each tube",
    "A través de la cara; con cuatro caras, no más que la cara del tubo":
        "Across the face; with four faces, no wider than the tube face",
    "A través de la cara; deben caber en la parte plana B − 3t":
        "Across the face; they must fit on the flat B − 3t",
    "Agujero del perno ciego":
        "Hole of the blind bolt",
    "Caras con cubreplacas":
        "Faces with side plates",
    "Ciegos (datos del fabricante)":
        "Blind (manufacturer's data)",
    "Con pernos pasantes en las cuatro caras, distinta en ±z y ±y para que los pernos no se "
    "crucen dentro del tubo":
        "With through bolts on the four faces, different on ±z and ±y so that the bolts do not "
        "cross inside the tube",
    "Distancia mínima al borde del fabricante":
        "Manufacturer's minimum edge distance",
    "Diámetro del agujero en la cubreplaca y en la pared":
        "Hole diameter in the side plate and in the wall",
    "En las cuatro caras":
        "On the four faces",
    "Pasantes (cruzan el tubo, AISC 360 §J3)":
        "Through bolts (across the tube, AISC 360 §J3)",
    "Perno ciego (fabricante y modelo)":
        "Blind bolt (manufacturer and model)",
    "Por ejemplo: Hollo-Bolt HB20, Huck BOM, Ajax ONESIDE":
        "For example: Hollo-Bolt HB20, Huck BOM, Ajax ONESIDE",
    "R_n del fabricante en un plano de corte (sin φ ni Ω)":
        "Manufacturer's R_n in one shear plane (without φ or Ω)",
    "Resistencia nominal al corte por perno":
        "Nominal shear strength per bolt",
    "Separación mínima del fabricante":
        "Manufacturer's minimum spacing",
    "Sin cubreplacas en ±y no hay camino para Vz; sin ellas en ±z, para Vy":
        "Without side plates on ±y, Vz has no load path; without them on ±z, Vy has none",
    "Solo en las caras de alto H (±y)":
        "Only on the faces of depth H (±y)",
    "Solo en las caras de ancho B (±z)":
        "Only on the faces of width B (±z)",
    "Tipo de perno":
        "Bolt type",
    "Vacío: la de §J3.4 para el diámetro del perno":
        "Empty: that of §J3.4 for the bolt diameter",
    "Vacío: la de §J3.5 para el diámetro del perno":
        "Empty: that of §J3.5 for the bolt diameter",
    "Ω del fabricante":
        "Manufacturer's Ω",
    "φ del fabricante":
        "Manufacturer's φ",
    "Cubreplacas":
        "Side plates",
    "Cubreplacas laterales":
        "Side plates",
    "Cubreplacas laterales empernadas":
        "Bolted side plates",
    "S-1: Cubreplacas laterales empernadas":
        "S-1: Bolted side plates",
    "Empalme de HSS con cubreplacas laterales":
        "HSS splice with side plates",
    "Tubo rectangular o cuadrado con cubreplacas en dos o cuatro caras, pernos pasantes o "
    "ciegos. AISC 360-22 Capítulo J.":
        "Rectangular or square tube with side plates on two or four faces, through or blind "
        "bolts. AISC 360-22 Chapter J.",
    "Configuración S-1 (tubos rectangulares o cuadrados): una cubreplaca en cada cara, "
    "empernada a los dos tubos. Pernos pasantes (apriete ajustado, un plano de corte por cara) "
    "o ciegos con los datos del fabricante. El diámetro y el grado del perno están en la página "
    "Pernos.":
        "Configuration S-1 (rectangular or square tubes): one side plate on each face, bolted "
        "to both tubes. Through bolts (snug-tight, one shear plane per face) or blind bolts "
        "with the manufacturer's data. The bolt diameter and grade are on the Bolts page.",
    "en las dos caras de ancho B":
        "on the two faces of width B",
    "en las dos caras de alto H":
        "on the two faces of depth H",
    "{rows} filas a {spacing} × {lines} líneas":
        "{rows} rows at {spacing} × {lines} lines",
    " a {gage}":
        " at {gage}",
    "{where}: {width} × {t}, {grade}; en cada tubo {layout}, a {lev} del extremo del tubo y "
    "{lev_p} del borde de la placa":
        "{where}: {width} × {t}, {grade}; on each tube {layout}, {lev} from the tube end and "
        "{lev_p} from the plate end",
    "{n} pernos pasantes {grade} de {d}, {threads}, agujero {hole}, apriete ajustado; cada "
    "perno cruza el tubo y une las cubreplacas de dos caras opuestas":
        "{n} through bolts {grade} of {d}, {threads}, {hole} holes, snug-tight; each bolt "
        "crosses the tube and joins the side plates of two opposite faces",
    "{n} pernos ciegos {name} de {d}: resistencia nominal al corte {shear} por perno (φ = "
    "{phi}, Ω = {omega}) y agujero {hole}, datos del fabricante":
        "{n} blind bolts {name} of {d}: nominal shear strength {shear} per bolt (φ = {phi}, Ω = "
        "{omega}) and hole {hole}, manufacturer's data",
    "Separación entre tubos":
        "Gap between tubes",
    "{gap} entre los extremos de los tubos":
        "{gap} between the tube ends",
    "AISC 341: pernos pretensados en el sistema sismorresistente (cubreplacas laterales)":
        "AISC 341: pretensioned bolts in the seismic force-resisting system (side plates)",
    "pernos ciegos: sin pretensado de §J3":
        "blind bolts: no §J3 pretension",
    "pernos pasantes ajustados: sin pretensado de §J3":
        "snug-tight through bolts: no §J3 pretension",
    "pernos":
        "bolts",
    "AISC 341 pide pernos pretensados en el sistema sismorresistente: los pernos pasantes de un "
    "tubo van ajustados y los ciegos no son pernos de §J3. Use bridas (R-1, C-1, C-2) o "
    "soldadura directa W-1.":
        "AISC 341 requires pretensioned bolts in the seismic force-resisting system: through "
        "bolts of a tube are snug-tight and blind bolts are not bolts of §J3. Use flanges (R-1, "
        "C-1, C-2) or the direct groove weld W-1.",
    "Cambie la distancia del extremo del tubo a la primera fila en un par de cubreplacas (o el "
    "paso) para que los pernos pasantes de ±z y ±y queden a distinta altura.":
        "Change the distance from the tube end to the first row on one pair of side plates (or "
        "the pitch) so that the through bolts of ±z and ±y are at different levels.",
    "Use pernos de mayor diámetro o más filas o líneas, cubreplacas más gruesas o mayor "
    "distancia a los extremos (aplastamiento y desgarro en la placa y en la pared del tubo).":
        "Use larger bolts or more rows or lines, thicker side plates or larger end distances "
        "(bearing and tearout in the plate and in the tube wall).",
    "El relleno pasa de 3/4 in: desarróllelo (prolónguelo con pernos propios) o use tubos de "
    "tamaño exterior más parecido.":
        "The filler is thicker than 3/4 in: develop it (extend it with its own bolts) or use "
        "tubes of closer outside size.",
    "Angoste las cubreplacas de las caras de ancho B para que no choquen en las esquinas con "
    "las de ±y.":
        "Narrow the side plates of the faces of width B so that they do not clash at the "
        "corners with those of ±y.",
    "Angoste las cubreplacas de las caras de alto H para que no choquen en las esquinas con las "
    "de ±z.":
        "Narrow the side plates of the faces of depth H so that they do not clash at the "
        "corners with those of ±z.",
    "Aumente el espesor o el ancho de las cubreplacas, o reduzca la separación entre los "
    "extremos de los tubos (compresión).":
        "Increase the thickness or the width of the side plates, or reduce the gap between the "
        "tube ends (compression).",
    "Separe más las líneas de pernos o aleje la primera fila del extremo del tubo, o use un "
    "tubo más grueso.":
        "Spread the bolt lines or move the first row away from the tube end, or use a thicker "
        "tube.",
    "Los agujeros debilitan el tubo: use pernos más chicos o menos por sección, cubreplacas en "
    "las cuatro caras (U = 1) o un tubo más grueso.":
        "The holes weaken the tube: use smaller bolts or fewer per section, side plates on the "
        "four faces (U = 1) or a thicker tube.",
    "Agregue cubreplacas en el otro par de caras: el corte en esa dirección no tiene por dónde "
    "pasar.":
        "Add side plates on the other pair of faces: the shear in that direction has no load "
        "path.",
    "Las cubreplacas o sus pernos no alcanzan en el modelo CalculiX: aumente el espesor de las "
    "cubreplacas, el diámetro o el número de pernos.":
        "The side plates or their bolts are not enough in the CalculiX model: increase the side "
        "plate thickness, the bolt diameter or the number of bolts.",
    "Extremos de los tubos cortados a escuadra y cepillados o fresados, en contacto pleno entre "
    "sí: la compresión pasa por contacto.":
        "Tube ends cut square and finished or milled, in full contact with each other: "
        "compression goes by bearing.",
    "Cubreplacas planas y en contacto con las caras del tubo (rellenos donde cambia el tamaño "
    "exterior); agujeros taladrados alineados entre la cubreplaca y la pared.":
        "Side plates flat and in contact with the tube faces (fillers where the outside size "
        "changes); drilled holes aligned between the side plate and the wall.",
    "Pernos pasantes con apriete ajustado (snug-tight): el pretensado aplastaría las paredes "
    "del tubo. Con cuatro caras, las filas de ±z y ±y van a distinta altura para que los pernos "
    "no se crucen.":
        "Through bolts snug-tight: pretension would crush the tube walls. With four faces, the "
        "rows of ±z and ±y are at different levels so that the bolts do not cross.",
    "Pernos ciegos instalados según el fabricante (agujero, torque, espesor de agarre y "
    "distancias mínimas de los datos). Su resistencia es la que declara el fabricante, no la de "
    "AISC 360.":
        "Blind bolts installed per the manufacturer (hole, torque, grip and minimum distances "
        "of the data). Their strength is the one the manufacturer declares, not that of AISC "
        "360.",
    "Selle el tubo o deje agujeros de drenaje: los agujeros de los pernos abren el interior del "
    "tubo a la humedad.":
        "Seal the tube or provide drain holes: the bolt holes open the inside of the tube to "
        "moisture.",
    "Cubreplacas laterales: N, M_y y M_z se reparten elásticamente entre las cubreplacas como "
    "sección propia; V_y va a las de ±z, V_z a las de ±y y la torsión como flujo de corte "
    "(Bredt). Pernos con el método elástico, un plano de corte por cara, aplastamiento y "
    "desgarro en la placa y en la pared (§J3.11); rellenos según §J5.2. Pernos pasantes según "
    "AISC 360 §J3; pernos ciegos con la resistencia del fabricante. No hay ejemplo publicado "
    "del empalme completo: es la aplicación de las reglas de §J3, §J4 y §D3.":
        "Side plates: N, M_y and M_z are shared elastically by the side plates as a section of "
        "their own; V_y goes to those on ±z, V_z to those on ±y and the torsion as a shear flow "
        "(Bredt). Bolts by the elastic method, one shear plane per face, bearing and tearout in "
        "the plate and in the wall (§J3.11); fillers per §J5.2. Through bolts per AISC 360 §J3; "
        "blind bolts with the manufacturer's strength. There is no published example of the "
        "whole splice: it is the application of the rules of §J3, §J4 and §D3.",
})

# Seats on HSS columns (shear_tab with support_kind hss_column)
EN.update({
    "Cara de una columna HSS": "Face of an HSS column",
    "Cara de ancho B": "Face of width B",
    "Cara de ancho H": "Face of width H",
    "Cara de la columna HSS": "Face of the HSS column",
    "en columna HSS": "on an HSS column",
    "N columna": "Column N",
    "M columna": "Column M",
    "Asientos sobre columnas HSS": "Seats on HSS columns",
    "Perfil I; en la cara de una columna HSS, una HSS rectangular o cuadrada":
        "I-shape; on the face of an HSS column, a rectangular or square HSS",
    "La cara que recibe el asiento: la de ancho B o la de ancho H del perfil del catálogo":
        "The face that carries the seat: the one of width B or of width H of the catalogue "
        "shape",
    "Corte simple con asiento en columna HSS": "Simple shear with seat on an HSS column",
    "Corte simple con asiento rigidizado en columna HSS":
        "Simple shear with stiffened seat on an HSS column",
    "Corte con asiento en columna HSS": "Shear seat on HSS column",
    "Corte con asiento rigidizado en columna HSS": "Shear stiffened seat on HSS column",
    "Viga apoyada en un ángulo de asiento soldado a la cara de una columna HSS rectangular o "
    "cuadrada, con ángulo superior soldado. Cálculo analítico AISC 360-22 y Manual 16.ª ed., "
    "Parte 10: rotura de la pared en las soldaduras y cara plana útil; giro requerido.":
        "Beam on a seat angle welded to the face of a rectangular or square HSS column, with "
        "a welded top angle. Analytic checks to AISC 360-22 and the 16th ed. Manual, Part "
        "10: rupture of the wall at the welds and workable flat; required rotation.",
    "Viga apoyada en una placa de asiento sobre un rigidizador soldado a la cara de una "
    "columna HSS rectangular o cuadrada. Cálculo analítico AISC 360-22 y Manual 16.ª ed., "
    "tablas 10-8 y 10-15 (pared del tubo, con la carga de la columna); giro requerido.":
        "Beam on a seat plate over a stiffener welded to the face of a rectangular or square "
        "HSS column. Analytic checks to AISC 360-22 and the 16th ed. Manual, Tables 10-8 and "
        "10-15 (tube wall, with the column load); required rotation.",
    "Casos de carga de servicio en el extremo de la viga: las combinaciones ASCE 7 (LRFD o "
    "ASD) se generan de sus tipos y se pueden editar o agregar propias. V es la reacción "
    "vertical y P la carga axial, positiva en compresión. En un asiento sobre una columna "
    "HSS, N columna es la compresión de la columna y M columna su momento que comprime la "
    "cara del asiento (parámetro Q_f). Un número sin unidad se toma en las unidades del "
    "proyecto.":
        "Service load cases at the beam end: the ASCE 7 combinations (LRFD or ASD) are "
        "generated from their types and can be edited or extended. V is the vertical "
        "reaction and P the axial load, positive in compression. On a seat on an HSS column, "
        "column N is the column compression and column M its moment that compresses the "
        "seat face (parameter Q_f). A bare number is taken in the project units.",
    "Acorte el ángulo de asiento o use una columna HSS más ancha o más delgada en sus "
    "esquinas: el ángulo y sus soldaduras deben caber en la cara plana.":
        "Shorten the seat angle or use a wider HSS column: the angle and its welds must fit "
        "on the flat of the face.",
    "Use una columna HSS de pared más gruesa o un ángulo con el ala vertical más larga "
    "(soldaduras más largas), o pase a un asiento rigidizado.":
        "Use an HSS column with a thicker wall or an angle with a longer vertical leg "
        "(longer welds), or change to a stiffened seat.",
    "Acorte el rigidizador o use una columna HSS más ancha: la soldadura de la placa de "
    "asiento (0.2 l a cada lado del rigidizador) debe caber en la cara plana.":
        "Shorten the stiffener or use a wider HSS column: the seat plate weld (0.2 l on each "
        "side of the stiffener) must fit on the flat of the face.",
    "Alargue el rigidizador, reduzca su ancho W o use una columna HSS de pared más gruesa; "
    "si no alcanza, refuerce la cara con una placa o use una placa pasante.":
        "Lengthen the stiffener, reduce its width W or use an HSS column with a thicker wall; "
        "if that is not enough, reinforce the face with a plate or use a through plate.",
    "Asiento soldado a la cara de una columna HSS rectangular (Manual AISC 16.ª ed., pág. "
    "10-97). La cara plana útil se toma como B − 3t (AISC 360-22 §B4.1b) y el asiento con "
    "sus soldaduras debe caber en ella.":
        "Seat welded to the face of a rectangular HSS column (AISC Manual 16th ed., p. "
        "10-97). The workable flat is taken as B − 3t (AISC 360-22 §B4.1b) and the seat with "
        "its welds must fit on it.",
    "Rotura por cortante de la pared en las dos soldaduras del ángulo, con dos planos por "
    "cordón (ec. 10-5 del Manual).":
        "Shear rupture of the wall at the two welds of the angle, two planes per weld "
        "(Manual Eq. 10-5).",
    "Resistencia de la pared con los valores de la tabla 10-15 del Manual, sin interpolar "
    "(largo redondeado hacia abajo y, entre dos anchos B, el menor); fuera de la tabla no "
    "cumple. Interpretación del programa: la escala por F_y/50 ksi y la reducción Q_f de "
    "AISC 360-22 §K1.3 con la compresión y el momento de la columna de cada combinación. Con "
    "una pared más delgada que 3.09 D/F_u la soldadura se reduce en proporción.":
        "Wall strength with the values of Manual Table 10-15, not interpolated (length "
        "rounded down and, between two widths B, the smaller); outside the table it fails. "
        "Program interpretation: the F_y/50 ksi scaling and the Q_f reduction of AISC 360-22 "
        "§K1.3 with the column compression and moment of each combination. With a wall "
        "thinner than 3.09 D/F_u the weld is reduced in proportion.",
})

EN.update({
    "La columna HSS entra en el modelo: el tubo un ancho de la HSS (al menos "
    "media viga) arriba y abajo del asiento, con el espesor de diseño y esquinas "
    "rectas (sin el radio de la esquina), en acero elastoplástico; la pared "
    "cargada recibe las soldaduras del asiento. El extremo inferior está fijo y "
    "el superior baja lo que acorta la columna con N_c y M_c de cada combinación "
    "(sección plana, interpretación del programa), así que la pared trabaja con "
    "la compresión de la columna. Su deformación plástica se revisa y entra al "
    "veredicto. No incluye otras conexiones en el mismo nudo.":
        "The HSS column enters the model: the tube one HSS width (at least half a beam "
        "depth) above and below the seat, with the design thickness and square corners "
        "(without the corner radius), in elastic-plastic steel; the loaded wall takes the "
        "welds of the seat. The lower end is fixed and the upper end moves down by the "
        "shortening of the column under N_c and M_c of each combination (plane section, "
        "program interpretation), so the wall works with the column compression. Its "
        "plastic strain is checked and enters the verdict. Other connections at the same "
        "joint are not included.",
})

from openfemconex import (  # noqa: E402
    i18n_bracing_hss,
    i18n_drawing,
    i18n_hss_moment,
    i18n_import,
    i18n_own_sections,
    i18n_shear_hss,
    i18n_updates,
)

EN.update({k: v for k, v in i18n_import.EN.items() if k not in EN})
EN.update({k: v for k, v in i18n_drawing.EN.items() if k not in EN})
EN.update({k: v for k, v in i18n_own_sections.EN.items() if k not in EN})
EN.update({k: v for k, v in i18n_hss_moment.EN.items() if k not in EN})
EN.update({k: v for k, v in i18n_shear_hss.EN.items() if k not in EN})
EN.update({k: v for k, v in i18n_bracing_hss.EN.items() if k not in EN})
EN.update({k: v for k, v in i18n_updates.EN.items() if k not in EN})

# the texts of the connection reports (they use EN above)
from openfemconex import i18n_reports  # noqa: E402,F401

