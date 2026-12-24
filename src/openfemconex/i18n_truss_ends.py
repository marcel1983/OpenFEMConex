# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""English texts of the spliced chord and of the supports of a truss (window and report).

:mod:`openfemconex.i18n_reports` adds them to its table.
"""

from __future__ import annotations

__all__ = ["TRUSS_ENDS"]

TRUSS_ENDS: dict[str, str] = {
    "diagonal izquierda": "left diagonal",
    "diagonal inferior": "lower diagonal",
    "diagonal superior": "upper diagonal",
    "montante": "post",
    "diagonal derecha": "right diagonal",
    "Diagonal inferior": "Lower diagonal",
    "Diagonal superior": "Upper diagonal",
    "Placa superior de una columna": "Cap plate of a column",
    "Ala de una viga W": "Flange of a W beam",
    "Placa simple empernada": "Bolted single plate",
    "Ángulos dobles empernados": "Bolted double angles",
    "AISC 360-22 (Capítulos D, E, F, G, H y J), Manual de AISC 16.ª ed., Guía de Diseño 29 de "
    "AISC y proyecto NCHRP 12-84":
        "AISC 360-22 (Chapters D, E, F, G, H and J), AISC Manual 16th ed., AISC Design Guide "
        "29 and NCHRP project 12-84",
    "AISC 360-22 (Capítulos D, E, F, G, H, J y K), Manual de AISC 16.ª ed. y Guía de Diseño 29 "
    "de AISC":
        "AISC 360-22 (Chapters D, E, F, G, H, J and K), AISC Manual 16th ed. and AISC Design "
        "Guide 29",
    "AISC 360-22 (Capítulos D, E, F, G, H, J y K), Manual de AISC 16.ª ed., Guía de Diseño 29 "
    "de AISC y ACI 318-19 (Capítulo 17)":
        "AISC 360-22 (Chapters D, E, F, G, H, J and K), AISC Manual 16th ed., AISC Design "
        "Guide 29 and ACI 318-19 (Chapter 17)",
    "AISC 360-22 (Capítulos D, E y J), Manual de AISC 16.ª ed. y Guía de Diseño 29 de AISC":
        "AISC 360-22 (Chapters D, E and J), AISC Manual 16th ed. and AISC Design Guide 29",
    "Una diagonal": "A diagonal",
    "Un montante y una diagonal": "A post and a diagonal",
    "Cordón y diagonal inferior": "Chord and lower diagonal",
    "Cordón y diagonal superior": "Chord and upper diagonal",
    "Cordón y dos diagonales": "Chord and two diagonals",
    "nudo de armadura con el cordón empalmado en la cartela, {title}":
        "truss joint with the chord spliced at the gusset, {title}",
    "un tramo del cordón no llega a la cartela: alargue sus bordes":
        "a piece of the chord does not reach the gusset: lengthen its edges",
    "la pendiente de cada tramo del cordón debe ser de 30° o menos":
        "the slope of each piece of the chord must be 30° or less",
    "el asiento pasa del extremo del cordón: aumente la distancia del nudo a ese extremo":
        "the seat goes beyond the end of the chord: increase the distance from the node to "
        "that end",
    "este asiento necesita una placa soldada al cordón":
        "this seat needs a plate welded to the chord",
    "el asiento del lado de la cartela debe terminar antes de ella: aléjelo del nudo":
        "the seat on the side of the gusset must end before it: move it away from the node",
    "los rigidizadores van sobre un asiento del lado opuesto a la cartela":
        "the stiffeners go over a seat away from the gusset",
    "la parte del momento que toma la diagonal debe estar entre 0 y 100 %":
        "the share of the moment that the diagonal takes must be between 0 and 100 %",
    "la ranura es más corta que el perno": "the slot is shorter than the bolt",
    "un asiento fijo sin placa necesita pernos": "a fixed seat without a plate needs bolts",
    "los pernos no caben en la placa de extremo": "the bolts do not fit on the end plate",
    "la unión a la columna necesita al menos dos filas de pernos":
        "the joint to the column needs at least two rows of bolts",
    "la distancia del talón a los pernos de la placa de las alas":
        "the distance from the heel to the bolts of the flange plate",
    "el largo del asiento": "the length of the seat",
    "La unión queda centrada en el borde de la cartela. No se verifica la columna como "
    "elemento.":
        "The joint is centred on the edge of the gusset. The column is not checked as a member.",
    "apoyo de armadura sobre un asiento, {title}": "truss support on a seat, {title}",
    "apoyo de armadura contra una columna, {title}": "truss support against a column, {title}",
    "la distancia del primer perno al extremo del tramo":
        "the distance from the first bolt to the end of the piece",
    "la placa de las alas": "the flange plate",
    "la distancia del último perno al extremo de la placa":
        "the distance from the last bolt to the end of the plate",
    "la separación entre los tramos del cordón no puede ser negativa":
        "the gap between the pieces of the chord cannot be negative",
    "la relación A2/A1": "the ratio A2/A1",
    "la relación A2/A1 del concreto debe ser 1 o mayor":
        "the ratio A2/A1 of the concrete must be 1 or more",
    "la resistencia del concreto": "the strength of the concrete",
    "la columna": "the column",
    "la columna de este apoyo debe ser un perfil W": "the column of this support must be a W shape",
    "la unión a la columna": "the joint to the column",
    "la holgura entre la cartela y la columna": "the gap between the gusset and the column",
    "el espesor de la placa de extremo": "the thickness of the end plate",
    "N es positiva si tira de la columna. El momento en el eje de la columna es el que las "
    "barras dejan en ella: inclúyalo en su diseño.":
        "N is positive if it pulls on the column. The moment on the axis of the column is what "
        "the members leave in it: include it in its design.",
    "cortado a {cut} del nudo, con {gap} entre los tramos":
        "cut at {cut} from the node, with {gap} between the pieces",
    "{section}, unión al alma": "{section}, joint to the web",
    "{section}, unión al ala": "{section}, joint to the flange",
    ", de {w} por los dos lados": ", {w} on both sides",
    "; {n} filas de pernos de {bolt} a {pitch}, espesor de {t}":
        "; {n} rows of {bolt} bolts at {pitch}, thickness of {t}",
    "Unión a la columna": "Joint to the column",
    "Nudo": "Node",
    "Cordón empalmado: sección en el corte": "Spliced chord: section at the cut",
    "Apoyo sobre un asiento: reacción y excentricidad":
        "Support on a seat: reaction and eccentricity",
    "Apoyo contra una columna: fuerzas en el borde": "Support against a column: forces at the edge",
    "Tramos del cordón alineados según los datos, con su separación en el corte: el cálculo no "
    "cuenta el contacto entre ellos.":
        "Pieces of the chord lined up as in the data, with their gap at the cut: the design "
        "does not count contact between them.",
    "Asiento nivelado, con todo su largo en contacto con el apoyo y centrado en la posición de "
    "los datos: otra posición cambia el momento del cordón.":
        "Seat levelled, bearing over its whole length and centred at the position of the data: "
        "another position changes the moment of the chord.",
    "La sección en el corte usa el método del proyecto NCHRP 12-84, de cartelas de puentes, "
    "con las resistencias de AISC 360-22: no está en AISC. No se encontró un ejemplo publicado "
    "ni ensayos hasta la rotura con los que compararlo.":
        "The section at the cut uses the method of NCHRP project 12-84, for bridge gussets, "
        "with the strengths of AISC 360-22: it is not in AISC. No published example and no "
        "tests to failure were found to compare it with.",
    "Se verifica el nudo y la sección de cada tramo. El pandeo de las barras y del cordón "
    "corresponde al diseño de la armadura.":
        "The joint and the section of each piece are checked. Buckling of the members and of "
        "the chord belongs to the design of the truss.",
    "El asiento es paralelo al cordón y no toma momento ni fuerzas perpendiculares a la "
    "armadura.":
        "The seat is parallel to the chord and takes no moment and no forces normal to the "
        "truss.",
    "Las alas verticales, el alma o las paredes del cordón sobre el asiento se verifican por "
    "analogía con el alma de una viga (AISC 360-22 §J10).":
        "The vertical legs, the stem or the walls of the chord over the seat are checked by "
        "analogy with the web of a beam (AISC 360-22 §J10).",
    "No se verifican la columna, la viga ni el pedestal como elementos.":
        "The column, the beam and the pedestal are not checked as members.",
    "asiento centrado bajo el nudo": "seat centred under the node",
    "la pendiente del cordón": "the slope of the chord",
    "el ancho de la placa de las alas": "the width of the flange plate",
    "el espesor de la placa de las alas": "the thickness of the flange plate",
    "la placa de apoyo": "the bearing plate",
    "el espesor de la placa de apoyo": "the thickness of the bearing plate",
    "el ancho de la placa de apoyo": "the width of the bearing plate",
    "el filete de la placa de apoyo": "the fillet of the bearing plate",
    "las filas de pernos del asiento": "the rows of bolts of the seat",
    "la separación de los pernos a través de la armadura":
        "the spacing of the bolts across the truss",
    "el coeficiente de fricción": "the friction coefficient",
    "el coeficiente de fricción debe estar entre 0 y 1":
        "the friction coefficient must be between 0 and 1",
    "el largo de la ranura": "the length of the slot",
    "los rigidizadores": "the stiffeners",
    "la parte del momento que toma la diagonal": "the share of the moment that the diagonal takes",
    "el factor K de la franja de la cartela": "the K factor of the strip of the gusset",
    "la placa superior de la columna": "the cap plate of the column",
    "apoyo desconocido: {kind}": "unknown support: {kind}",
    "la profundidad de los anclajes": "the embedment of the anchors",
    "unión a la columna desconocida: {kind}": "unknown joint to the column: {kind}",
    "las filas de pernos de la unión a la columna": "the rows of bolts of the joint to the column",
    "Cordón empalmado sin placa en las alas: la cartela sola pasa toda la fuerza del cordón, "
    "con su excentricidad.":
        "Spliced chord without a plate on its outstanding legs: the gusset alone carries the "
        "whole force of the chord, with its eccentricity.",
    "En el corte del cordón, la cartela y la placa de las alas trabajan como una sola sección "
    "con toda la fuerza que pasa de un lado al otro.":
        "At the cut of the chord, the gusset and the flange plate work as one section with the "
        "whole force that goes from one side to the other.",
    "La reacción y la fuerza horizontal salen del equilibrio del nudo. La excentricidad entre "
    "la reacción y el nudo la toma el cordón.":
        "The reaction and the horizontal force come from the equilibrium of the joint. The "
        "chord takes the eccentricity between the reaction and the node.",
    "N, perpendicular a la columna": "N, normal to the column",
    "V, a lo largo de la columna": "V, along the column",
    "Momento en el eje de la columna": "Moment on the axis of the column",
    "Fuerzas de la cartela a la columna": "Forces of the gusset on the column",
    "; tramo derecho {section}": "; right piece {section}",
    "; pendientes de {a}° y {b}°": "; slopes of {a}° and {b}°",
    "Empalme del cordón": "Chord splice",
    "{t}, {grade}": "{t}, {grade}",
    "de {l} de largo, del lado de la cartela": "{l} long, on the side of the gusset",
    "de {l} de largo, del lado opuesto a la cartela": "{l} long, on the side away from the gusset",
    "; placa de {t} × {b} con filetes de {w}": "; plate of {t} × {b} with {w} fillets",
    "; {n} pernos de {bolt}, a {g} entre sí": "; {n} {bolt} bolts, {g} apart",
    "; deslizante, ranuras de {slot}, μ = {mu}": "; sliding, slots of {slot}, μ = {mu}",
    "; fijo": "; fixed",
    "; dos rigidizadores de {t} × {b} × {l}": "; two stiffeners of {t} × {b} × {l}",
    "columna {section} con placa superior de {t} × {b} × {l}":
        "column {section} with a cap plate of {t} × {b} × {l}",
    "Placa de las alas en contacto con los dos tramos; con rellenos donde sus caras queden a "
    "distinta altura.":
        "Flange plate in contact with both pieces; with fillers where their faces are at "
        "different heights.",
    "Placa de las alas doblada en el corte del cordón, sin fisuras en el doblez.":
        "Flange plate bent at the cut of the chord, without cracks at the bend.",
    "Asiento deslizante: superficies limpias, pernos en el centro de las ranuras, tuerca sin "
    "apretar y contratuerca, arandela que cubra la ranura.":
        "Sliding seat: clean surfaces, bolts at the middle of the slots, nut left loose with a "
        "lock nut, washer that covers the slot.",
    "Rigidizadores del asiento ajustados contra las alas del cordón.":
        "Stiffeners of the seat fitted against the outstanding legs of the chord.",
    "Mortero sin retracción bajo el asiento antes de cargar la armadura.":
        "Non-shrink grout under the seat before the truss is loaded.",
    "Armadura apuntalada hasta terminar la unión a la columna.":
        "Truss shored until the joint to the column is finished.",
    "placa de {t} en las alas": "plate of {t} under the legs",
    "el filete de la placa de las alas": "the fillet of the flange plate",
    "el largo de los filetes de la placa de las alas":
        "the length of the fillets of the flange plate",
    "la columna de apoyo": "the supporting column",
    "el filete de la columna a su placa superior": "the fillet of the column to its cap plate",
    "la distancia vertical al borde": "the vertical edge distance",
    "el filete de la cartela a la columna": "the fillet of the gusset to the column",
    "el largo de la placa de extremo": "the length of the end plate",
    "el gramil en la columna": "the gage on the column",
    "el ancho de la placa de extremo": "the width of the end plate",
    "el filete de la cartela a la placa de extremo": "the fillet of the gusset to the end plate",
    "Del corte al extremo de la cartela, a la izquierda":
        "From the cut to the end of the gusset, on the left",
    "Del corte al extremo de la cartela, a la derecha":
        "From the cut to the end of the gusset, on the right",
    "Del nudo al centro del asiento": "From the node to the middle of the seat",
    "Del nudo al extremo del cordón": "From the node to the end of the chord",
    "Los anclajes al concreto (ACI 318-19 Capítulo 17) solo se verifican con combinaciones "
    "LRFD.":
        "Anchors in concrete (ACI 318-19 Chapter 17) are only checked with LRFD combinations.",
    "Viga de apoyo con rigidizadores: el programa no los verifica ni verifica el alma de la "
    "viga.":
        "Supporting beam with stiffeners: the program does not check them or the web of the "
        "beam.",
    "Nudo en la cara de la columna: la unión no toma el momento de la excentricidad. Súmelo al "
    "diseño de la columna; el reporte lo da en cada combinación.":
        "Node at the face of the column: the joint does not take the moment of the "
        "eccentricity. Add it to the design of the column; the report gives it in each "
        "combination.",
    "Alma de la columna con otra armadura igual al otro lado: el programa no verifica las "
    "líneas de fluencia del alma. Confirme que las dos fuerzas actúan a la vez.":
        "Web of the column with another equal truss on the other side: the program does not "
        "check the yield lines of the web. Confirm that both forces act at the same time.",
    "N en el corte": "N at the cut",
    "M respecto al centro de la sección": "M about the centre of the section",
    "Área de cartela y placa": "Area of gusset and plate",
    "Esfuerzo mayor en la cartela": "Largest stress in the gusset",
    "Reacción del asiento (compresión positiva)": "Reaction of the seat (compression positive)",
    "Fuerza horizontal en el asiento": "Horizontal force on the seat",
    "Momento que toman el cordón y las barras": "Moment taken by the chord and the members",
    "De la cartela al cordón: N, V, M": "From the gusset to the chord: N, V, M",
    "Fuerzas en el apoyo": "Forces at the support",
    "Placa de las alas": "Flange plate",
    "; filetes de {w} × {l} en cada tramo": "; fillets of {w} × {l} on each piece",
    "; {n} pernos de {bolt} a {pitch} en cada tramo": "; {n} {bolt} bolts at {pitch} on each piece",
    "concreto de f'c = {fc}, A2/A1 = {ratio}": "concrete of f'c = {fc}, A2/A1 = {ratio}",
    "en la cara de la columna": "at the face of the column",
    "en el eje de la columna": "on the axis of the column",
    "{n} filas de pernos en la unión": "{n} rows of bolts in the joint",
    "Ancho de la placa de las alas": "Width of the flange plate",
    "Largo de la placa de las alas": "Length of the flange plate",
    "Largo de la placa de extremo": "Length of the end plate",
    "Fricción del asiento deslizante, μR": "Friction of the sliding seat, μR",
    "sin placa": "no plate",
    "ala de una viga {section}, a lo largo de la armadura":
        "flange of a {section} beam, along the truss",
    "ala de una viga {section}, a través de la armadura":
        "flange of a {section} beam, across the truss",
    "; anclajes con cabeza a {h} de profundidad": "; headed anchors with an embedment of {h}",
    "Use un cordón de más área o de alas más gruesas.":
        "Use a chord with more area or thicker outstanding legs.",
    "Aumente el paso o la separación entre las líneas de pernos (mínimo 2⅔ d, §J3.3).":
        "Increase the pitch or the distance between the lines of bolts (minimum 2⅔ d, §J3.3).",
    "Acerque los pernos entre sí o a los bordes (máximos de §J3.5).":
        "Move the bolts closer to each other or to the edges (maxima of §J3.5).",
    "Aleje los pernos del borde (mínimo de la Tabla J3.4).":
        "Move the bolts away from the edge (minimum of Table J3.4).",
    "Aumente el filete al mínimo de la Tabla J2.4 para el espesor más delgado.":
        "Increase the fillet to the minimum of Table J2.4 for the thinner part.",
    "Reduzca el filete: en un borde de 1/4 in o más, el máximo es su espesor menos 1/16 in "
    "(§J2.2b).":
        "Reduce the fillet: on an edge of 1/4 in or more, the maximum is its thickness less "
        "1/16 in (§J2.2b).",
    "Alargue el filete: el mínimo es cuatro veces su tamaño.":
        "Lengthen the fillet: the minimum is four times its size.",
    "Agregue pernos o aumente su diámetro, o use partes más gruesas.":
        "Add bolts or increase their diameter, or use thicker parts.",
    "Agregue filas de pernos o aumente el espesor de la placa o de los ángulos que unen la "
    "cartela a la columna.":
        "Add rows of bolts or increase the thickness of the plate or angles that join the "
        "gusset to the column.",
    "Aumente el filete de la placa a la columna: debe ser al menos 5/8 de su espesor.":
        "Increase the fillet of the plate to the column: it must be at least 5/8 of its "
        "thickness.",
    "Use una columna de ala o de alma más gruesa, o alargue la unión.":
        "Use a column with a thicker flange or web, or lengthen the joint.",
    "Ponga una placa en las alas del cordón o hágala más gruesa o más ancha: baja el centro de "
    "la sección hasta la fuerza. Una cartela más gruesa ayuda menos, porque la excentricidad "
    "queda igual.":
        "Put a plate on the outstanding legs of the chord, or make it thicker or wider: it "
        "brings the centre of the section down to the force. A thicker gusset helps less, "
        "because the eccentricity stays the same.",
    "Aumente el espesor de la cartela.": "Increase the thickness of the gusset.",
    "Aumente el espesor o el ancho de la placa de las alas, o acerque los primeros pernos al "
    "corte si pandea.":
        "Increase the thickness or the width of the flange plate, or move the first bolts "
        "closer to the cut if it buckles.",
    "Los filetes del tramo no caben: alargue los bordes de la cartela o acorte los filetes de "
    "los talones.":
        "The fillets of the piece do not fit: lengthen the edges of the gusset or shorten the "
        "fillets at the heels.",
    "Aumente el filete del cordón a la cartela o alargue la cartela.":
        "Increase the fillet of the chord to the gusset or lengthen the gusset.",
    "Alargue la cartela a los dos lados del corte o use un cordón o una cartela más gruesos.":
        "Lengthen the gusset on both sides of the cut or use a thicker chord or gusset.",
    "Agregue pernos del cordón a la cartela o aumente su diámetro.":
        "Add bolts from the chord to the gusset or increase their diameter.",
    "Alargue la cartela o aumente su espesor.": "Lengthen the gusset or increase its thickness.",
    "Aumente el espesor de la cartela: su borde libre puede pandear.":
        "Increase the thickness of the gusset: its free edge can buckle.",
    "Alargue la cartela o use una T de alma más gruesa.":
        "Lengthen the gusset or use a tee with a thicker stem.",
    "Use un cordón de alas más gruesas o una placa de menos área: las alas salientes no pueden "
    "darle toda su fuerza.":
        "Use a chord with thicker outstanding legs or a plate with less area: the legs cannot "
        "give it its whole force.",
    "Agregue pernos por línea en la placa de las alas, o aumente el paso.":
        "Add bolts per line in the flange plate, or increase the pitch.",
    "Deje un escalón de dos veces el filete entre la placa y las alas: cambie el ancho de la "
    "placa.":
        "Leave a shelf of twice the fillet between the plate and the legs: change the width of "
        "the plate.",
    "Alargue o aumente los filetes de la placa de las alas.":
        "Lengthen or increase the fillets of the flange plate.",
    "Alargue los filetes de la placa de las alas o use partes más gruesas.":
        "Lengthen the fillets of the flange plate or use thicker parts.",
    "Aumente la distancia del talón a los pernos de la placa: la tuerca toca el ala vertical o "
    "el alma.":
        "Increase the distance from the heel to the bolts of the plate: the nut touches the "
        "vertical leg or the stem.",
    "Agregue pernos a la placa de las alas o aumente su diámetro.":
        "Add bolts to the flange plate or increase their diameter.",
    "Agregue pernos por línea, aumente el paso o el espesor de la placa.":
        "Add bolts per line, increase the pitch or the thickness of the plate.",
    "Aumente el espesor de la placa de las alas o acerque los primeros pernos al quiebre.":
        "Increase the thickness of the flange plate or move the first bolts closer to the kink.",
    "Use un cordón de más altura o de alma más gruesa.":
        "Use a deeper chord or one with a thicker stem.",
    "Aumente la distancia del nudo a la punta de la barra.":
        "Increase the distance from the node to the end of the member.",
    "La cartela sobresale de los talones y la placa no apoya: ponga la cartela a ras o hundida.":
        "The gusset projects beyond the heels and the plate does not bear: set the gusset "
        "flush or recessed.",
    "Alargue el asiento, use un tubo de pared más gruesa o ciérrelo con una placa de tapa.":
        "Lengthen the seat, use a tube with a thicker wall or close it with an end plate.",
    "Alargue el asiento, agregue rigidizadores sobre él o use un cordón más grueso.":
        "Lengthen the seat, add stiffeners over it or use a thicker chord.",
    "Aumente el espesor de la cartela, alargue el asiento o agregue rigidizadores.":
        "Increase the thickness of the gusset, lengthen the seat or add stiffeners.",
    "Aumente la unión de la cartela al cordón en la zona del asiento, o agregue rigidizadores.":
        "Increase the joint of the gusset to the chord near the seat, or add stiffeners.",
    "Acerque el asiento a la cartela o use un cordón de más área.":
        "Move the seat closer to the gusset or use a chord with more area.",
    "Aumente el espesor de los rigidizadores.": "Increase the thickness of the stiffeners.",
    "Mueva el asiento o acorte los rigidizadores: chocan con una barra.":
        "Move the seat or shorten the stiffeners: they clash with a member.",
    "Alargue los rigidizadores o aumente su filete.":
        "Lengthen the stiffeners or increase their fillet.",
    "Alargue los rigidizadores o aumente el espesor de la cartela.":
        "Lengthen the stiffeners or increase the thickness of the gusset.",
    "Aumente el espesor o el ancho de los rigidizadores.":
        "Increase the thickness or the width of the stiffeners.",
    "Asigne a la diagonal una parte menor del momento o use una barra más resistente.":
        "Give the diagonal a smaller share of the moment or use a stronger member.",
    "Ensanche la placa de apoyo para que quepan sus filetes.":
        "Widen the bearing plate so that its fillets fit.",
    "Aumente el filete de la placa de apoyo o alargue el asiento.":
        "Increase the fillet of the bearing plate or lengthen the seat.",
    "Aumente el espesor de la placa de apoyo.": "Increase the thickness of the bearing plate.",
    "Agregue una placa de apoyo o aumente su espesor.":
        "Add a bearing plate or increase its thickness.",
    "Alargue o ensanche el asiento, o use un concreto más resistente.":
        "Lengthen or widen the seat, or use a stronger concrete.",
    "Separe más los pernos del asiento: la tuerca toca el cordón o la soldadura.":
        "Move the bolts of the seat further apart: the nut touches the chord or the weld.",
    "Aumente el diámetro o la cantidad de pernos del asiento.":
        "Increase the diameter or the number of bolts of the seat.",
    "Aumente el espesor de la placa de apoyo o acerque los pernos al cordón: el levantamiento "
    "la dobla.":
        "Increase the thickness of the bearing plate or move the bolts closer to the chord: "
        "uplift bends it.",
    "La fuerza horizontal pasa de la fricción y el asiento se desliza: use un asiento fijo o "
    "lleve esa fuerza por otro camino.":
        "The horizontal force exceeds the friction and the seat slides: use a fixed seat or "
        "take that force along another path.",
    "Alargue la ranura: la mitad que sobra del perno debe cubrir el movimiento.":
        "Lengthen the slot: the half left over by the bolt must cover the movement.",
    "Agregue pernos al asiento: nada toma el levantamiento o la fuerza horizontal.":
        "Add bolts to the seat: nothing takes the uplift or the horizontal force.",
    "Acerque los pernos al alma de la viga o use un ala más gruesa.":
        "Move the bolts closer to the web of the beam or use a thicker flange.",
    "Alargue el asiento, use una viga de alma más gruesa o póngale rigidizadores.":
        "Lengthen the seat, use a beam with a thicker web or stiffen it.",
    "Aumente el espesor de la placa superior o de la pared de la columna.":
        "Increase the thickness of the cap plate or of the wall of the column.",
    "Aumente el filete de la columna a su placa superior.":
        "Increase the fillet of the column to its cap plate.",
    "Aumente el espesor de la placa superior de la columna.":
        "Increase the thickness of the cap plate of the column.",
    "Use combinaciones LRFD: ACI 318-19 no tiene resistencias ASD.":
        "Use LRFD combinations: ACI 318-19 has no ASD strengths.",
    "Separe más los anclajes (mínimo de ACI 318-19 Tabla 17.9.2).":
        "Move the anchors further apart (minimum of ACI 318-19 Table 17.9.2).",
    "Aleje los anclajes del borde del concreto.":
        "Move the anchors away from the edge of the concrete.",
    "Reduzca la profundidad de los anclajes o aumente el espesor del concreto.":
        "Reduce the embedment of the anchors or increase the thickness of the concrete.",
    "Aumente el diámetro, el grado o la cantidad de anclajes.":
        "Increase the diameter, the grade or the number of anchors.",
    "Aumente la profundidad de los anclajes o su distancia al borde, o reduzca el "
    "levantamiento o la fuerza horizontal.":
        "Increase the embedment of the anchors or their edge distance, or reduce the uplift or "
        "the horizontal force.",
    "Corrija la separación de los pernos: la tuerca toca la columna o la viga de apoyo.":
        "Correct the spacing of the bolts: the nut touches the column or the supporting beam.",
    "Agrande la placa superior de la columna o acorte el asiento.":
        "Enlarge the cap plate of the column or shorten the seat.",
    "Aumente el filete de la cartela o alargue su borde en la columna.":
        "Increase the fillet of the gusset or lengthen its edge at the column.",
    "Alargue el borde de la cartela en la columna o aumente su espesor.":
        "Lengthen the edge of the gusset at the column or increase its thickness.",
    "Agregue filas de pernos o aumente el espesor de la cartela.":
        "Add rows of bolts or increase the thickness of the gusset.",
    "Use una unión más alta o una columna de alma más gruesa: el alma se dobla con la fuerza "
    "normal.":
        "Use a deeper joint or a column with a thicker web: the normal force bends the web.",
    "Alargue la unión o use una columna de alma más gruesa.":
        "Lengthen the joint or use a column with a thicker web.",
    "Acerque los pernos al alma de la columna o use una columna de ala más gruesa.":
        "Move the bolts closer to the web of the column or use a column with a thicker flange.",
    "Use ángulos más gruesos o acerque los pernos al talón.":
        "Use thicker angles or move the bolts closer to the heel.",
    "Aumente el gramil: la tuerca toca la soldadura de la cartela.":
        "Increase the gage: the nut touches the weld of the gusset.",
    "Aumente el gramil: la tuerca toca el alma de la columna.":
        "Increase the gage: the nut touches the web of the column.",
    "Agregue filas de pernos, aumente su diámetro o el espesor de la placa de extremo.":
        "Add rows of bolts, increase their diameter or the thickness of the end plate.",
    "Agregue filas de pernos o use una columna de ala más gruesa.":
        "Add rows of bolts or use a column with a thicker flange.",
    "Alargue la placa de extremo hasta cubrir el borde de la cartela.":
        "Lengthen the end plate until it covers the edge of the gusset.",
    "Aumente el espesor de la placa de extremo o reduzca el gramil.":
        "Increase the thickness of the end plate or reduce the gage.",
    "Aumente el espesor o el largo de la placa de extremo.":
        "Increase the thickness or the length of the end plate.",
    "La unión no cabe en la columna: reduzca su ancho o use una columna más ancha.":
        "The joint does not fit on the column: reduce its width or use a wider column.",
    "Alargue el borde de la cartela o quite filas de pernos.":
        "Lengthen the edge of the gusset or remove rows of bolts.",
    "Aumente la distancia del nudo a la punta de las barras.":
        "Increase the distance from the node to the ends of the members.",
    "Apoyo y cordón": "Support and chord",
    "Estructura de apoyo": "Supporting structure",
    "Cartela contra la columna": "Gusset against the column",
    "Cordón empalmado en el nudo": "Chord spliced at the joint",
    "Apoyo sobre un asiento": "Support on a seat",
    "Apoyo contra una columna": "Support against a column",
    "Solo cordones 2L y T. En el corte, la cartela y la placa trabajan juntas; el contacto "
    "entre los tramos no se cuenta.":
        "2L and tee chords only. At the cut, the gusset and the plate work together; contact "
        "between the pieces is not counted.",
    "La armadura termina a la izquierda del nudo. El nudo es el punto donde se cruzan los ejes.":
        "The truss ends to the left of the node. The node is the point where the axes cross.",
    "El asiento es paralelo al cordón. La reacción y la fuerza horizontal salen del equilibrio "
    "de las cargas.":
        "The seat is parallel to the chord. The reaction and the horizontal force come from "
        "the equilibrium of the loads.",
    "Los datos que no aplican al tipo de apoyo quedan desactivados.":
        "The data that do not apply to the type of support are disabled.",
    "El cordón es una barra más que llega a la cartela. Los ángulos de las diagonales se miden "
    "desde él.":
        "The chord is one more member that reaches the gusset. The angles of the diagonals are "
        "measured from it.",
    "La unión va centrada en el borde de la cartela.":
        "The joint is centred on the edge of the gusset.",
    "El contorno se cierra solo alrededor de las barras y de la unión. Con los bordes vacíos "
    "el programa da el tamaño; escríbalos para fijarlo.":
        "The outline closes by itself around the members and the joint. With the edges left "
        "empty the program gives the size; type them to fix it.",
    "Barras del apoyo": "Members of the support",
    "Cordón empalmado en la cartela": "Chord spliced at the gusset",
    "Perfil del tramo derecho": "Section of the right piece",
    "Pendiente del tramo izquierdo": "Slope of the left piece",
    "Pendiente del tramo derecho": "Slope of the right piece",
    "Del nudo al corte": "From the node to the cut",
    "Separación entre los tramos": "Gap between the pieces",
    "Desfase entre los talones": "Shift between the heels",
    "Cordón: del primer perno a su extremo":
        "Chord: from the first bolt to its end",
    "Placa bajo las alas del cordón": "Plate under the outstanding legs of the chord",
    "Placa: espesor": "Plate: thickness",
    "Placa: ancho": "Plate: width",
    "Placa: acero": "Plate: steel",
    "Placa: unión a las alas": "Plate: joint to the legs",
    "Pernos: del talón a la primera línea": "Bolts: from the heel to the first line",
    "Pernos: del primero al extremo del tramo": "Bolts: from the first to the end of the piece",
    "Pernos: del último al extremo de la placa": "Bolts: from the last to the end of the plate",
    "Filetes de la placa": "Fillets of the plate",
    "Rellenos unidos más allá de la placa": "Fillers joined beyond the plate",
    "Cara del cordón que apoya": "Face of the chord that bears",
    "Largo del asiento": "Length of the seat",
    "K de la franja de la cartela": "K of the strip of the gusset",
    "Momento que toma la diagonal": "Moment taken by the diagonal",
    "Placa de apoyo soldada al cordón": "Bearing plate welded to the chord",
    "Placa: filetes al cordón": "Plate: fillets to the chord",
    "Pernos o anclajes en el asiento": "Bolts or anchors at the seat",
    "Pernos: filas a lo largo del cordón": "Bolts: rows along the chord",
    "Pernos: entre los dos lados": "Bolts: between both sides",
    "Asiento deslizante": "Sliding seat",
    "Deslizante: largo de la ranura": "Sliding: length of the slot",
    "Deslizante: movimiento a cada lado": "Sliding: movement each way",
    "Deslizante: coeficiente de fricción": "Sliding: friction coefficient",
    "Rigidizadores sobre el asiento": "Stiffeners over the seat",
    "Rigidizadores: espesor": "Stiffeners: thickness",
    "Rigidizadores: ancho": "Stiffeners: width",
    "Rigidizadores: largo sobre la cartela": "Stiffeners: length on the gusset",
    "Rigidizadores: filetes": "Stiffeners: fillets",
    "Rigidizadores: acero": "Stiffeners: steel",
    "Apoya sobre": "Bears on",
    "Perfil de la columna o de la viga": "Section of the column or beam",
    "Acero del perfil": "Steel of the section",
    "Columna: alma a través de la armadura": "Column: web across the truss",
    "Placa superior: largo": "Cap plate: length",
    "Placa superior: acero": "Cap plate: steel",
    "Filete de la columna a su placa": "Fillet of the column to its plate",
    "Viga: a lo largo de la armadura": "Beam: along the truss",
    "Viga: el asiento está en su extremo": "Beam: the seat is at its end",
    "Viga: con rigidizadores bajo el asiento": "Beam: stiffened under the seat",
    "Concreto: f'c": "Concrete: f'c",
    "Concreto: A2/A1": "Concrete: A2/A1",
    "Anclajes: profundidad efectiva": "Anchors: effective embedment",
    "Concreto: al borde, hacia el extremo del cordón":
        "Concrete: to the edge, towards the end of the chord",
    "Concreto: al borde, hacia el vano": "Concrete: to the edge, towards the span",
    "Concreto: al borde, a un lado de la armadura":
        "Concrete: to the edge, on one side of the truss",
    "Concreto: al borde, al otro lado": "Concrete: to the edge, on the other side",
    "Concreto: espesor": "Concrete: thickness",
    "Mortero bajo el asiento": "Grout under the seat",
    "Perfil de la columna": "Section of the column",
    "La cartela llega a": "The gusset reaches",
    "El nudo está en": "The node is at",
    "La unión está en el extremo de la columna": "The joint is at the end of the column",
    "Alma: otra armadura igual al otro lado": "Web: another equal truss on the other side",
    "Unión": "Joint",
    "Holgura entre la cartela y la columna": "Gap between the gusset and the column",
    "Pernos: filas": "Bolts: rows",
    "Pernos: al borde de arriba y de abajo": "Bolts: to the top and bottom edges",
    "Pernos: al borde vertical": "Bolts: to the vertical edge",
    "Pernos: de la columna a los de la cartela": "Bolts: from the column to those of the gusset",
    "Espesor de la placa o de los ángulos": "Thickness of the plate or angles",
    "Acero de la placa o de los ángulos": "Steel of the plate or angles",
    "Ángulos: ala contra la columna": "Angles: leg against the column",
    "Gramil en la columna": "Gage on the column",
    "Placa de extremo: ancho": "End plate: width",
    "Placa de extremo: largo": "End plate: length",
    "El cordón se corta en el nudo y la cartela lo une. Sin marcar, pasa continuo":
        "The chord is cut at the joint and the gusset joins it. Unticked, it runs through",
    "Vacío: el mismo del tramo izquierdo": "Empty: the same as the left piece",
    "Positiva si el tramo sube hacia el lado de la cartela al alejarse del nudo":
        "Positive if the piece rises towards the side of the gusset away from the node",
    "Positiva a la derecha": "Positive to the right",
    "Del tramo derecho respecto al izquierdo, positivo hacia la cartela":
        "Of the right piece from the left one, positive towards the gusset",
    "Opcional. Une las alas salientes de los dos tramos y centra la sección del corte con la "
    "fuerza":
        "Optional. It joins the outstanding legs of both pieces and centres the section of the "
        "cut on the force",
    "Vacío: el del cordón, con escalón para los filetes si va soldada":
        "Empty: that of the chord, with a shelf for the fillets if it is welded",
    "En cada ala y en cada tramo": "In each leg and in each piece",
    "En cada ala": "In each leg",
    "En una T, desde el eje del alma": "In a tee, from the axis of the stem",
    "Por los dos bordes de la placa, en cada tramo": "Along both edges of the plate, on each piece",
    "Sin marcar, un relleno de más de 6 mm reduce la resistencia de los pernos (AISC 360-22 "
    "§J5.2)":
        "Unticked, a filler of more than 6 mm reduces the strength of the bolts (AISC 360-22 "
        "§J5.2)",
    "Vacío: hasta donde terminan la cartela y el asiento":
        "Empty: to where the gusset and the seat end",
    "A lo largo del cordón": "Along the chord",
    "Positivo hacia el vano. Vacío: en el nudo, o más allá de la cartela si apoya por su lado. "
    "La reacción fuera del nudo dobla el cordón":
        "Positive towards the span. Empty: at the node, or beyond the gusset if it bears on "
        "its side. A reaction away from the node bends the chord",
    "Longitud efectiva de la cartela que carga la reacción":
        "Effective length of the gusset that carries the reaction",
    "Del momento entre la reacción y el nudo. Con 0 % lo toma todo el cordón":
        "Of the moment between the reaction and the node. With 0 % the chord takes all of it",
    "Obligatoria con un cordón HSS que lleve pernos en el asiento":
        "Required with an HSS chord that has bolts at the seat",
    "A través de la armadura": "Across the truss",
    "Cada fila lleva dos pernos, uno a cada lado": "Each row has two bolts, one on each side",
    "Ranuras largas a lo largo del cordón: no pasa fuerza horizontal más que la fricción":
        "Long slots along the chord: no horizontal force goes through other than friction",
    "Un par, a los dos lados de la cartela": "A pair, on both sides of the gusset",
    "W o HSS si es columna, W si es viga": "W or HSS for a column, W for a beam",
    "A lo largo de la armadura": "Along the truss",
    "Resistencias menores del alma (Ec. J10-3 y J10-5)":
        "Lower strengths of the web (Eq. J10-3 and J10-5)",
    "El programa no los verifica": "The program does not check them",
    "Relación de áreas de AISC 360-22 §J8, de 1 a 4":
        "Ratio of areas of AISC 360-22 §J8, from 1 to 4",
    "Anclajes con cabeza, colados en sitio": "Headed anchors, cast in place",
    "Desde el anclaje. Vacío: sin borde cercano": "From the anchor. Empty: no edge nearby",
    "Vacío: muy grande": "Empty: very thick",
    "Reduce el cortante de los anclajes (ACI 318-19 §17.7.1.2.1)":
        "Reduces the shear strength of the anchors (ACI 318-19 §17.7.1.2.1)",
    "Un perfil W": "A W shape",
    "Donde se cruzan los ejes del cordón y de las diagonales. En la cara, la columna toma el "
    "momento de la excentricidad":
        "Where the axes of the chord and the diagonals cross. At the face, the column takes "
        "the moment of the eccentricity",
    "De la cartela a la columna o a la placa de extremo, o de la placa simple a la columna; "
    "por los dos lados":
        "From the gusset to the column or to the end plate, or from the single plate to the "
        "column; on both sides",
    "Entre los pernos de los dos lados de la cartela":
        "Between the bolts on both sides of the gusset",
    "Vacío: el del borde de la cartela": "Empty: that of the edge of the gusset",
    "La opuesta a la cartela (cordón inferior)": "The one away from the gusset (bottom chord)",
    "La del lado de la cartela (cordón superior)": "The one on the side of the gusset (top chord)",
    "El ala de la columna": "The flange of the column",
    "El alma de la columna": "The web of the column",
    "La cara de la columna": "The face of the column",
    "El eje de la columna": "The axis of the column",
    "Las combinaciones ASCE 7 (LRFD o ASD) se generan de los tipos. Un número sin unidad se "
    "toma en las unidades del proyecto.":
        "The ASCE 7 combinations (LRFD or ASD) are generated from the types. A number without "
        "a unit is taken in the units of the project.",
    "Borde en la columna, bajo el nudo": "Edge at the column, below the node",
    "Borde en la columna, sobre el nudo": "Edge at the column, above the node",
    "Casos de carga de servicio, del análisis de la armadura. P: fuerza de cada barra "
    "(tracción positiva, compresión negativa). Del cordón, a la izquierda del nudo: N0 "
    "(tracción positiva), M0 (positivo si comprime el lado de la cartela) y V0 (positivo hacia "
    "la cartela); el lado derecho sale del equilibrio. Sin V0, la fuerza perpendicular se "
    "reparte por mitades. Carga aplicada en el nudo: F0 perpendicular al cordón, positiva "
    "hacia la cartela, y H0 a lo largo de él, positiva a la derecha.":
        "Service load cases, from the analysis of the truss. P: force of each member (tension "
        "positive, compression negative). Of the chord, to the left of the node: N0 (tension "
        "positive), M0 (positive if it compresses the side of the gusset) and V0 (positive "
        "towards the gusset); the right side comes from equilibrium. Without V0, the normal "
        "force is shared in halves. Load applied at the node: F0 normal to the chord, positive "
        "towards the gusset, and H0 along it, positive to the right.",
    "Casos de carga de servicio, del análisis de la armadura. P: fuerza de cada barra "
    "(tracción positiva, compresión negativa). Del cordón, al lado del vano: N0 (tracción "
    "positiva) y V0 (positivo hacia la cartela). La reacción y la fuerza horizontal del "
    "asiento salen del equilibrio.":
        "Service load cases, from the analysis of the truss. P: force of each member (tension "
        "positive, compression negative). Of the chord, on the side of the span: N0 (tension "
        "positive) and V0 (positive towards the gusset). The reaction and the horizontal force "
        "of the seat come from equilibrium.",
    "Casos de carga de servicio, del análisis de la armadura. P: fuerza del cordón y de cada "
    "diagonal (tracción positiva, compresión negativa). Las fuerzas en la columna salen del "
    "equilibrio.":
        "Service load cases, from the analysis of the truss. P: force of the chord and of each "
        "diagonal (tension positive, compression negative). The forces on the column come from "
        "equilibrium.",
    "La punta de la barra se mide desde el nudo, sobre su eje.":
        "The end of the member is measured from the node, along its axis.",
    "Igual a la diagonal inferior, salvo el ángulo": "Same as the lower diagonal, except the angle",
    "Vacío: hasta donde cubre las barras y la unión":
        "Empty: to where it covers the members and the joint",
    "Calcula las verificaciones de AISC 360-22, del Manual y de las Guías de Diseño 24 y 29 "
    "para todas las combinaciones, y la disposición de pernos, soldaduras y barras. Con el "
    "cordón continuo resuelve además con CalculiX las combinaciones marcadas en Cargas y las "
    "curvas":
        "Calculates the checks of AISC 360-22, the Manual and Design Guides 24 and 29 for all "
        "the combinations, and the layout of bolts, welds and members. With a continuous chord "
        "it also solves with CalculiX the combinations ticked in Loads and the curves",
    "{members} con cartela contra {column}": "{members} with a gusset against {column}",
    "{members} con cartela sobre {chord}, en un asiento":
        "{members} with a gusset on {chord}, on a seat",
    "{members} en {config} con cartela sobre {chord} empalmado":
        "{members} in {config} with a gusset on spliced {chord}",
    "{section}, {grade}; punta a {tip} del nudo": "{section}, {grade}; end {tip} from the node",
    "nudo de armadura con cartela, {title}": "truss joint with a gusset, {title}",
    "P es la fuerza de cada barra y N0 la del cordón, positivas en tracción; V0, el cortante "
    "del cordón, positivo hacia la cartela. La reacción y la fuerza horizontal del asiento "
    "salen del equilibrio.":
        "P is the force of each member and N0 that of the chord, positive in tension; V0, the "
        "shear of the chord, positive towards the gusset. The reaction and the horizontal "
        "force of the seat come from equilibrium.",
    "P es la fuerza de cada barra, positiva en tracción. Las fuerzas en la columna salen del "
    "equilibrio.":
        "P is the force of each member, positive in tension. The forces on the column come "
        "from equilibrium.",
    "P diagonal inferior": "P lower diagonal",
    "P cordón": "P chord",
    "P diagonal superior": "P upper diagonal",
    "Ancho de la cartela": "Width of the gusset",
    "Ejes de las barras en un mismo plano, con la posición de los datos: otra excentricidad "
    "agrega momento a la cartela y a su unión.":
        "Axes of the members in one plane, at the position of the data: another eccentricity "
        "adds moment to the gusset and to its joint.",
    "Apoyo de armadura sobre un asiento": "Truss support on a seat",
    "Extremo de una armadura con cartela que se apoya sobre una columna, una viga o concreto, "
    "por el cordón inferior o por el superior. Asiento fijo o deslizante, con placa de apoyo y "
    "rigidizadores opcionales. Cálculo analítico AISC 360-22, Manual 16.ª ed. y ACI 318-19.":
        "End of a truss with a gusset that bears on a column, a beam or concrete, on its "
        "bottom or its top chord. Fixed or sliding seat, with optional bearing plate and "
        "stiffeners. Analytic design to AISC 360-22, Manual 16th ed. and ACI 318-19.",
    "Apoyo de armadura contra una columna": "Truss support against a column",
    "Extremo de una armadura cuya cartela se une al ala o al alma de una columna W: soldada, "
    "con placa simple, con ángulos o con placa de extremo. Cálculo analítico AISC 360-22 y "
    "Manual 16.ª ed.":
        "End of a truss whose gusset is joined to the flange or the web of a W column: welded, "
        "with a single plate, with angles or with an end plate. Analytic design to AISC 360-22 "
        "and Manual 16th ed.",
    "el espesor de los rigidizadores del asiento": "the thickness of the stiffeners of the seat",
    "el ancho de los rigidizadores del asiento": "the width of the stiffeners of the seat",
    "el largo de los rigidizadores del asiento": "the length of the stiffeners of the seat",
    "el filete de los rigidizadores del asiento": "the fillet of the stiffeners of the seat",
    "el largo de la placa superior de la columna": "the length of the cap plate of the column",
    "el ancho de la placa superior de la columna": "the width of the cap plate of the column",
    "el espesor de la placa superior de la columna": "the thickness of the cap plate of the column",
    "los pernos del asiento quedan fuera de las alas del cordón: acérquelos o ponga una placa "
    "de apoyo":
        "the bolts of the seat are outside the legs of the chord: move them closer or add a "
        "bearing plate",
    "cordón": "chord",
    "entre la diagonal inferior y el cordón": "between the lower diagonal and the chord",
    "entre el cordón y la diagonal superior": "between the chord and the upper diagonal",
    "entre la diagonal inferior y la superior": "between the lower and the upper diagonals",
    "FEM: perno más exigido del tramo a la cartela":
        "FEM: most loaded bolt of the piece to the gusset",
    "FEM: soldadura del tramo a la cartela": "FEM: weld of the piece to the gusset",
    "FEM: perno más exigido de la placa de las alas": "FEM: most loaded bolt of the flange plate",
    "FEM: tracción y corte de los pernos de la placa": "FEM: tension and shear of the plate bolts",
    "FEM: filetes de la placa de las alas": "FEM: fillets of the flange plate",
    "FEM: deformación plástica de la placa de las alas": "FEM: plastic strain of the flange plate",
    ", {p} % en la placa de las alas": ", {p} % in the flange plate",
    "Ponga una placa en las alas del cordón o hágala más gruesa; una cartela más gruesa ayuda "
    "menos.":
        "Add a plate on the flanges of the chord or make it thicker; a thicker gusset helps less.",
    "Aumente el ancho o el espesor de la placa de las alas.":
        "Increase the width or the thickness of the flange plate.",
    "El modelo no llegó a toda la carga: revise la verificación del FEM con el mayor ratio y la "
    "placa de las alas.":
        "The model did not reach the whole load: review the FEM check with the largest ratio and "
        "the flange plate.",
    "En el modelo CalculiX los pernos no tienen holgura ni apriete: con agujeros estándar la "
    "placa puede tomar carga después de un pequeño deslizamiento.":
        "In the CalculiX model the bolts have neither clearance nor pretension: with standard "
        "holes the plate may take load after a small slip.",
    "Del cordón a la cartela y a la placa": "From the chord to the gusset and the plate",
    "Cálculo": "Calculation",
    "Tramo izquierdo, a lo largo de su eje (tracción +)":
        "Left piece, along its axis (tension +)",
    "Tramo izquierdo, perpendicular a su eje": "Left piece, normal to its axis",
    "Tramo derecho, a lo largo de su eje (tracción +)":
        "Right piece, along its axis (tension +)",
    "Tramo derecho, perpendicular a su eje": "Right piece, normal to its axis",
    "Placa de las alas en el corte (tracción +)": "Flange plate at the cut (tension +)",
    "Las fuerzas de los tramos salen del equilibrio y deben coincidir. Comprueban que el modelo "
    "lleva las cargas de la combinación.":
        "The forces of the pieces come from equilibrium and must agree. They show that the model "
        "carries the loads of the combination.",
    "La fuerza de la placa puede ser distinta. El cálculo toma la cartela y la placa como una "
    "sola sección; en el modelo la placa recibe menos si sus pernos ceden más que la soldadura "
    "de la cartela, y la cartela toma la diferencia.":
        "The force of the plate may differ. The calculation takes the gusset and the plate as one "
        "section; in the model the plate gets less if its bolts give more than the weld of the "
        "gusset, and the gusset takes the difference.",
    "Curva con el cordón en tracción": "Curve with the chord in tension",
    "Curva con el cordón en compresión": "Curve with the chord in compression",
    "Cordón en tracción": "Chord in tension",
    "Cordón en compresión": "Chord in compression",
    "Alargamiento del cordón en la unión [mm]": "Elongation of the chord at the joint [mm]",
    "Fuerza del cordón, tracción + [{unit}]": "Force of the chord, tension + [{unit}]",
    "fluencia del tramo menor del cordón F_y A_g": "yielding of the smaller piece F_y A_g",
    "Curvas fuerza-desplazamiento del cordón": "Force-displacement curves of the chord",
    "Curvas del cordón": "Curves of the chord",
    "Los dos tramos del cordón, tirados o empujados sobre su eje sin otra carga, hasta pasar la "
    "resistencia de la unión y sin factores. Describe el comportamiento, no la resistencia de "
    "diseño. El desplazamiento es el alargamiento entre los extremos de la cartela o de la "
    "placa. K_i (la secante a un tercio de P_u) da el resorte axial de la unión para el modelo "
    "de la armadura, en lugar de ese largo de cordón.":
        "Both pieces of the chord, pulled or pushed along their axis with no other load, past the "
        "strength of the joint and without factors. It describes the behaviour, not the design "
        "strength. The displacement is the elongation between the ends of the gusset or of the "
        "plate. K_i (the secant at a third of P_u) gives the axial spring of the joint for the "
        "model of the truss, instead of that length of chord.",
    "FEM: perno más exigido del asiento a corte": "FEM: most loaded bolt of the seat in shear",
    "FEM: tracción y corte de los pernos del asiento":
        "FEM: tension and shear of the bolts of the seat",
    "FEM: anclajes a tracción": "FEM: anchors in tension",
    "FEM: anclajes a corte": "FEM: anchors in shear",
    "FEM: anclajes a tracción y corte": "FEM: anchors in tension and shear",
    "FEM: aplastamiento del concreto": "FEM: bearing on the concrete",
    "FEM: filetes de la placa de apoyo": "FEM: fillets of the bearing plate",
    "FEM: filetes de los rigidizadores del asiento": "FEM: fillets of the stiffeners of the seat",
    "FEM: filete de la columna a su placa superior": "FEM: fillet of the column to its cap plate",
    "FEM: deformación plástica de la placa de apoyo": "FEM: plastic strain of the bearing plate",
    "FEM: deformación plástica de los rigidizadores": "FEM: plastic strain of the stiffeners",
    "FEM: deformación plástica de la placa superior de la columna":
        "FEM: plastic strain of the cap plate of the column",
    "FEM: deformación plástica de la columna o viga de apoyo":
        "FEM: plastic strain of the supporting column or beam",
    "FEM: perno más exigido de la cartela a la columna":
        "FEM: most loaded bolt from the gusset to the column",
    "FEM: perno más exigido en la columna a corte": "FEM: most loaded bolt at the column in shear",
    "FEM: tracción y corte de los pernos en la columna":
        "FEM: tension and shear of the bolts at the column",
    "FEM: filetes de la cartela a la placa de extremo":
        "FEM: fillets of the gusset to the end plate",
    "FEM: deformación plástica de la placa o los ángulos de la columna":
        "FEM: plastic strain of the plate or angles at the column",
    "Agregue filas de pernos o aumente su diámetro entre la cartela y la placa o los ángulos.":
        "Add rows of bolts or increase their diameter between the gusset and the plate or angles.",
    "Agregue filas de pernos a la columna o aumente su diámetro; si la tracción viene del "
    "apalancamiento, use una placa, ángulos o un ala más gruesos.":
        "Add rows of bolts at the column or increase their diameter; if the tension comes from"
        " prying, use a thicker plate, angles or flange.",
    "Aumente el filete de la cartela a la placa de extremo o alargue su borde en la columna.":
        "Increase the fillet of the gusset to the end plate or lengthen its edge at the column.",
    "Aumente el filete de la placa a la columna o alargue la placa.":
        "Increase the fillet of the plate to the column or lengthen the plate.",
    "Aumente el espesor de la placa o de los ángulos que unen la cartela a la columna.":
        "Increase the thickness of the plate or angles that join the gusset to the column.",
    "Alargue la unión o use una columna de ala o de alma más gruesa.":
        "Lengthen the joint or use a column with a thicker flange or web.",
    "En el modelo CalculiX la columna es un tramo articulado en sus extremos, sin su propia "
    "carga axial, y los pernos no tienen holgura ni apriete. No se encontraron ensayos de esta"
    " unión con los que compararlo.":
        "In the CalculiX model the column is a segment pinned at its ends, without its own "
        "axial load, and the bolts have no slack or pretension. No tests of this joint were "
        "found to compare it with.",
    "De la cartela a la columna": "From the gusset to the column",
    "Deformación plástica equivalente: máx. {c} % en la columna, {g} % en la cartela, {b} % en"
    " las barras":
        "Equivalent plastic strain: max. {c} % in the column, {g} % in the gusset, {b} % in "
        "the members",
    ", {p} % en la placa o los ángulos que la unen a la columna":
        ", {p} % in the plate or angles that join it to the column",
    "Curva con la diagonal inferior en tracción": "Curve with the lower diagonal in tension",
    "Curva con la diagonal inferior en compresión": "Curve with the lower diagonal in compression",
    "Curva con la diagonal superior en tracción": "Curve with the upper diagonal in tension",
    "Curva con la diagonal superior en compresión": "Curve with the upper diagonal in compression",
    "Diagonal inferior en tracción": "Lower diagonal in tension",
    "Diagonal inferior en compresión": "Lower diagonal in compression",
    "Diagonal superior en tracción": "Upper diagonal in tension",
    "Diagonal superior en compresión": "Upper diagonal in compression",
    ", {p} % en el asiento y su apoyo": ", {p} % in the seat and its support",
    "Aumente el diámetro o la cantidad de pernos del asiento, o una placa más gruesa si el "
    "levantamiento la dobla.":
        "Increase the diameter or the number of bolts of the seat, or use a thicker plate if the "
        "uplift bends it.",
    "Aumente el diámetro, la profundidad o la distancia al borde de los anclajes, o reduzca el "
    "levantamiento o la fuerza horizontal.":
        "Increase the diameter, the depth or the edge distance of the anchors, or reduce the "
        "uplift or the horizontal force.",
    "Use una columna o una viga de alma más gruesa, o póngale rigidizadores bajo el asiento.":
        "Use a column or a beam with a thicker web, or give it stiffeners under the seat.",
    "En el modelo CalculiX el asiento se apoya en contacto sin fricción. No se encontraron ensayos "
    "de esta unión con los que compararlo.":
        "In the CalculiX model the seat bears by contact without friction. No tests of this joint "
        "were found to compare it with.",
    "El concreto del modelo es elástico: su aplastamiento y los anclajes se verifican con AISC "
    "360-22 §J8 y ACI 318-19 con las fuerzas del modelo.":
        "The concrete of the model is elastic: its bearing and the anchors are checked with AISC "
        "360-22 §J8 and ACI 318-19 with the forces of the model.",
    "Fuerzas en el apoyo y de la cartela al cordón":
        "Forces at the support and from the gusset to the chord",
    "Fuerza horizontal en los pernos del asiento": "Horizontal force on the bolts of the seat",
    "Centro de la presión, desde el centro del asiento":
        "Centre of the pressure, from the middle of the seat",
    "Tracción del perno más cargado del asiento": "Tension of the most loaded bolt of the seat",
    "Estas fuerzas salen del equilibrio y deben coincidir. Comprueban que el modelo lleva las "
    "cargas de la combinación.":
        "These forces come from equilibrium and must agree. They show that the model carries the "
        "loads of the combination.",
    "Con rigidizadores, N y M del borde de la cartela son distintos: una parte de la reacción "
    "entra a la cartela por los rigidizadores.":
        "With stiffeners, N and M on the edge of the gusset are different: a part of the reaction"
        " enters the gusset through the stiffeners.",
    "los rigidizadores son más altos que la cartela sobre el asiento ({room} mm): acórtelos o "
    "agrande la cartela":
        "the stiffeners are taller than the gusset over the seat ({room} mm): shorten them or "
        "make the gusset larger",
}
