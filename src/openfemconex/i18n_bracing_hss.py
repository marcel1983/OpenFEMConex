# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""English texts of the vertical braces at HSS columns."""

from __future__ import annotations

__all__ = ["EN"]

EN: dict[str, str] = {
    "en una columna HSS la cartela va soldada a la columna":
        "at an HSS column the gusset is welded to the column",
    "{braces} en {beam} a la columna {column}, {short}":
        "{braces} on {beam} to the column {column}, {short}",
    "; pasante, con filetes de {w} a las dos caras de la columna":
        "; through the column, with {w} fillets to its two faces",
    "; la placa atraviesa la columna":
        "; the plate goes through the column",
    "Nc es positiva en compresión y Mc es el momento de la columna que comprime la cara de la "
    "unión: los dos bajan la resistencia de esa pared (Q_f).":
        "Nc is positive in compression and Mc is the moment of the column that compresses the "
        "face of the joint: both lower the strength of that wall (Q_f).",
    "cartela pasante":
        "through gusset",
    "cartela en la cara":
        "gusset on the face",
    "Cartela en la cara y pasante":
        "Gusset on the face and through",
    "Columna HSS con ranuras en las dos caras para las placas pasantes.":
        "HSS column with slots in both faces for the through plates.",
    "Cartela a la cara posterior":
        "Gusset to the back face",
    "el momento de la columna, que aquí es la barra que sostiene el nudo":
        "the moment of the column, which here is the member that holds the joint",
    "Cartela pasante":
        "Gusset through the column",
    "HSS: la unión llega a la cara más ancha":
        "HSS: the joint reaches the wider face",
    "HSS: del ala superior de la viga al extremo":
        "HSS: from the top flange of the beam to the end",
    "Atraviesa la columna HSS y se suelda a sus dos caras, que comparten la fuerza normal":
        "It goes through the HSS column and is welded to its two faces, which share the normal "
        "force",
    "Un perfil W o, si la unión llega a una columna HSS, un tubo cuadrado o rectangular del "
    "catálogo AISC":
        "A W shape or, when the joint reaches an HSS column, a square or rectangular tube of the "
        "AISC catalogue",
    "Solo rectangulares. Sin marcar, llega a la cara angosta":
        "Rectangular only. Unticked, it reaches the narrow face",
    "Vacío: la columna continúa. Cerca del extremo la pared resiste menos (AISC 360-22, Ec. K1-7)":
        "Empty: the column goes on. Near its end the wall resists less (AISC 360-22, Eq. K1-7)",
    "Atraviesa la columna HSS y se suelda a sus dos caras":
        "It goes through the HSS column and is welded to its two faces",
    "Cara de una columna HSS":
        "Face of an HSS column",
    "Del perfil (A992 en W, A500 Gr. C en HSS)":
        "Of the shape (A992 for W, A500 Gr. C for HSS)",
    "Casos de carga de servicio. P1 y P2: fuerza de los arriostres superior e inferior (tracción "
    "positiva, compresión negativa). En el extremo de la viga: V reacción (hacia arriba sobre la "
    "viga), N fuerza axial de la viga más allá de las cartelas (tracción positiva) y M momento "
    "(solo con alas CJP; positivo con el ala superior en tracción). Vc y Nc: cortante y fuerza "
    "axial de la columna en la unión, con Nc positiva en compresión. Mc: momento de una columna "
    "HSS que comprime la cara de la unión. Las combinaciones ASCE 7 (LRFD o ASD) se generan de "
    "los tipos, con el viento y el sismo en los dos sentidos. Un número sin unidad se toma en "
    "las unidades del proyecto.":
        "Service load cases. P1 and P2: force of the upper and lower braces (tension positive, "
        "compression negative). At the end of the beam: V reaction (upward on the beam), N axial "
        "force of the beam beyond the gussets (tension positive) and M moment (only with CJP "
        "flanges; positive with the top flange in tension). Vc and Nc: shear and axial force of "
        "the column at the joint, with Nc positive in compression. Mc: moment of an HSS column "
        "that compresses the face of the joint. The ASCE 7 combinations (LRFD or ASD) are "
        "generated from the types, with wind and seismic in both directions. A number without "
        "unit is taken in the units of the project.",
    "Arriostres en columna HSS":
        "Braces at an HSS column",
    "Uno o dos arriostres con cartela soldada a la cara de una columna HSS cuadrada o "
    "rectangular, y viga con placa simple. Pared del tubo por líneas de fluencia. Cálculo "
    "analítico AISC 360-22, Manual 16.ª ed. Parte 13 y Guías de Diseño 24 y 29, y modelo CalculiX.":
        "One or two braces with a gusset welded to the face of a square or rectangular HSS "
        "column, and a beam with a single plate. Wall of the tube with yield lines. Analytic "
        "calculation to AISC 360-22, Manual 16th ed. Part 13 and Design Guides 24 and 29, and a "
        "CalculiX model.",
    "Arriostres con cartela pasante en columna HSS":
        "Braces with a through gusset at an HSS column",
    "La cartela y la placa de la viga atraviesan la columna HSS y se sueldan a sus dos caras, "
    "que comparten la fuerza normal: para arriostres con más carga o paredes más delgadas. "
    "Cálculo analítico AISC 360-22 y Guías de Diseño 24 y 29, y modelo CalculiX.":
        "The gusset and the plate of the beam go through the HSS column and are welded to its "
        "two faces, which share the normal force: for braces with more load or thinner walls. "
        "Analytic calculation to AISC 360-22 and Design Guides 24 and 29, and a CalculiX model.",
    "El desplazamiento de la pared es el mayor junto a cada placa, respecto a las paredes "
    "laterales del tubo. Su límite, 3 % del ancho de la cara, es el que IIW y CIDECT usan para la "
    "resistencia última; no es de AISC.":
        "The displacement of the wall is the largest next to each plate, relative to the side "
        "walls of the tube. Its limit, 3 % of the width of the face, is the one that IIW and "
        "CIDECT use for the ultimate strength; it is not from AISC.",
    "En ASD el modelo lleva 1.5 veces las cargas de la combinación y las resistencias de diseño "
    "LRFD: es la misma seguridad (Ω φ = 1.5), y así los límites de deformación valen para la "
    "resistencia. Las fuerzas de los bordes se dan sin ese factor.":
        "In ASD the model takes 1.5 times the loads of the combination and the LRFD design "
        "strengths: it is the same safety (Ω φ = 1.5), and so the deformation limits are valid "
        "for the strength. The forces on the edges are given without that factor.",
    "Modelo CalculiX en la columna HSS: tubo de esquinas rectas, sin su radio; sin contacto de "
    "una placa pasante con el canto de su ranura, así que solo la unen sus filetes; filetes a lo "
    "largo del tubo con un reparto plástico de su fuerza y su par.":
        "CalculiX model at the HSS column: tube with square corners, without their radius; no "
        "contact of a through plate with the edge of its slot, so only its fillets join it; "
        "fillets along the tube with a plastic distribution of their force and couple.",
    "La pared del tubo se hunde o se levanta más de 3 % de su ancho: haga pasante la cartela y la "
    "placa de la viga, use una pared más gruesa o una cara más angosta, o alargue la cartela en "
    "la columna.":
        "The wall of the tube moves in or out more than 3 % of its width: take the gusset and "
        "the plate of the beam through, use a thicker wall or a narrower face, or make the "
        "gusset longer on the column.",
    "Use un tubo de pared más gruesa, alargue la cartela en la columna o haga pasantes la "
    "cartela y la placa de la viga.":
        "Use a tube with a thicker wall, make the gusset longer on the column or take the gusset "
        "and the plate of the beam through.",
    "Aumente el filete de la cartela a la columna o su alto en ella.":
        "Increase the fillet of the gusset to the column or its height on it.",
    "Cartela superior: desplazamiento de la pared del tubo":
        "Upper gusset: displacement of the wall of the tube",
    "Cartela inferior: desplazamiento de la pared del tubo":
        "Lower gusset: displacement of the wall of the tube",
    "Placa de la viga: desplazamiento de la pared del tubo":
        "Plate of the beam: displacement of the wall of the tube",
    "FEM: filetes de la cartela pasante a la cara posterior":
        "FEM: fillets of the through gusset to the back face",
    "FEM: filetes de la placa pasante a la cara posterior":
        "FEM: fillets of the through plate to the back face",
    "FEM: desplazamiento de la pared del tubo (3 % de B)":
        "FEM: displacement of the wall of the tube (3 % of B)",
    "pared de la columna HSS desplazada 3 % de su ancho":
        "wall of the HSS column moved 3 % of its width",
    "la unión a una columna HSS se calcula para pórticos ordinarios (OCBF): no hay un "
    "procedimiento publicado para que gire lo que pide un SCBF":
        "the joint at an HSS column is calculated for ordinary frames (OCBF): there is no "
        "published procedure for it to turn what an SCBF asks for",
    "AISC 360-22 (Capítulos D, E, J y K), Manual AISC 16.ª ed. (Partes 7, 9, 10 y 13) y Guías de "
    "Diseño 24 (2.ª ed.) y 29 de AISC.":
        "AISC 360-22 (Chapters D, E, J and K), AISC Manual 16th ed. (Parts 7, 9, 10 and 13) and "
        "AISC Design Guides 24 (2nd ed.) and 29.",
    "AISC 360-22 (Capítulos D, E, J y K), AISC 341-22 (Capítulo F), Manual AISC 16.ª ed. (Partes "
    "7, 9, 10 y 13) y Guías de Diseño 24 (2.ª ed.) y 29 de AISC.":
        "AISC 360-22 (Chapters D, E, J and K), AISC 341-22 (Chapter F), AISC Manual 16th ed. "
        "(Parts 7, 9, 10 and 13) and AISC Design Guides 24 (2nd ed.) and 29.",
    "{name}, {grade}; la unión llega a su cara más ancha, con B/t = {s}":
        "{name}, {grade}; the joint reaches its wider face, with B/t = {s}",
    "{name}, {grade}; la unión llega a su cara, con B/t = {s}":
        "{name}, {grade}; the joint reaches its face, with B/t = {s}",
    "la columna termina a {d} del ala superior de la viga":
        "the column ends {d} above the top flange of the beam",
    "La cartela y la placa de la viga empujan o tiran juntas de la pared del tubo: use un tubo "
    "de pared más gruesa o de cara más angosta, o haga pasantes la cartela y la placa de la viga.":
        "The gusset and the plate of the beam push or pull the wall of the tube together: use a "
        "tube with a thicker wall or a narrower face, or take the gusset and the plate of the "
        "beam through it.",
    "Alargue la cartela en la columna, use una pared más gruesa o haga pasante la cartela.":
        "Make the gusset longer on the column, use a thicker wall or take the gusset through.",
    "Acerque los centros de la cartela a los que dejan el borde sin momento (cambie su largo o "
    "su alto), alargue la cartela en la columna o use una pared más gruesa.":
        "Bring the centers of the gusset closer to those that leave the edge without moment "
        "(change its length or its height), make the gusset longer on the column or use a "
        "thicker wall.",
    "La pared del tubo se dobla con la fuerza normal de la cartela: haga pasante la cartela, "
    "alárguela en la columna o use una pared más gruesa o una cara más angosta.":
        "The wall of the tube bends under the normal force of the gusset: take the gusset "
        "through, make it longer on the column or use a thicker wall or a narrower face.",
    "La cartela arranca la pared del tubo: use una pared más gruesa, alargue la cartela en la "
    "columna o hágala pasante.":
        "The gusset tears the wall of the tube: use a thicker wall, make the gusset longer on "
        "the column or take it through.",
    "La cartela con sus filetes no cabe en la parte plana de la cara: use una cartela o un "
    "filete más delgado, o un tubo más ancho.":
        "The gusset with its fillets does not fit on the flat of the face: use a thinner gusset "
        "or fillet, or a wider tube.",
    "La cara del tubo es más esbelta que B/t = 40, el límite de las fórmulas: use una pared más "
    "gruesa o una cara más angosta.":
        "The face of the tube is more slender than B/t = 40, the limit of the formulas: use a "
        "thicker wall or a narrower face.",
    "El acero del tubo queda fuera de los límites de la Guía 24: use ASTM A500 Gr. C o A1085.":
        "The steel of the tube is outside the limits of Design Guide 24: use ASTM A500 Gr. C or "
        "A1085.",
    "La columna termina muy cerca de la cartela: aleje el extremo o cierre el tubo con una tapa "
    "y revise esa zona aparte.":
        "The column ends very close to the gusset: move its end away or close the tube with a "
        "cap and check that zone apart.",
    "Las dos paredes laterales del tubo no toman la fuerza normal de la unión: use un tubo de "
    "pared más gruesa o más profundo.":
        "The two side walls of the tube do not take the normal force of the joint: use a tube "
        "with a thicker wall or a deeper one.",
    "Use un tubo de pared más gruesa o alargue la placa de la viga.":
        "Use a tube with a thicker wall or a longer plate on the beam.",
    "Aumente el filete de la placa pasante o alárguela.":
        "Use a larger fillet on the through plate or make the plate longer.",
    "Filetes a la columna HSS solo en la parte plana de la cara, sin rodear las esquinas del "
    "tubo.":
        "Fillets to the HSS column only on the flat of the face, without going around the "
        "corners of the tube.",
    "Ranuras de las dos caras del tubo rectas, alineadas y con la holgura mínima para pasar la "
    "placa; soldar las dos caras antes de montar la viga.":
        "Slots of the two faces of the tube straight, aligned and with the least clearance to "
        "pass the plate; weld both faces before erecting the beam.",
    "Columna HSS cuadrada o rectangular, sin concreto: la pared cargada se verifica con la Guía "
    "de Diseño 24 (2.ª ed., Capítulo 8) y AISC 360-22 Capítulo K, con la carga y el momento de "
    "la columna en el factor Q_f.":
        "Square or rectangular HSS column, without concrete: the loaded wall is checked with "
        "Design Guide 24 (2nd ed., Chapter 8) and AISC 360-22 Chapter K, with the axial force "
        "and the moment of the column in the factor Q_f.",
    "Criterios del programa en la columna HSS: las placas que empujan o tiran a la vez de la "
    "misma cara se revisan también como un solo mecanismo de líneas de fluencia, y las dos "
    "paredes laterales toman la fuerza normal de la unión a cortante (§J10.6 con el área de §G4).":
        "Criteria of the program at the HSS column: the plates that push or pull the same face "
        "at the same time are also checked as a single mechanism of yield lines, and the two "
        "side walls take the normal force of the joint in shear (§J10.6 with the area of §G4).",
    "Cartela pasante: las dos caras del tubo comparten la fuerza normal; el cortante y el "
    "momento del borde se dejan completos en la cara de la unión.":
        "Through gusset: the two faces of the tube share the normal force; the shear and the "
        "moment of the edge stay whole on the face of the joint.",
    "en una columna HSS las cartelas van soldadas a la columna, en su cara o pasantes: elija "
    "«Cartelas soldadas a la columna»":
        "at an HSS column the gussets are welded to the column, on its face or through it: "
        "choose «Gussets welded to the column»",
    "en una columna HSS la viga de un nudo con arriostres se une con una placa simple: los "
    "ángulos no tienen un procedimiento publicado para la fuerza axial que deja el arriostre, y "
    "las alas CJP van en el tipo Momento a columna HSS":
        "at an HSS column the beam of a joint with braces is joined with a single plate: angles "
        "have no published procedure for the axial force that the brace leaves, and CJP flanges "
        "are in the type Moment to an HSS column",
    "en una columna HSS la placa de la viga es convencional: una línea de pernos a no más de 3 "
    "1/2 in de la columna":
        "at an HSS column the plate of the beam is a conventional one: one line of bolts no more "
        "than 3 1/2 in. from the column",
}
