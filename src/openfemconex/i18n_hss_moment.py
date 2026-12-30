# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""English texts of the moment connections to HSS columns."""

from __future__ import annotations

__all__ = ["EN"]

EN: dict[str, str] = {
    "Distancia mínima de los pernos al borde de la placa del alma":
        "Minimum distance from the bolts to the edge of the web plate",
    "Diafragma externo": "External diaphragm",
    "Alas soldadas a la cara de la columna": "Flanges welded to the column face",
    "Placas pasantes": "Through plates",
    "WT en cada ala": "WT on each flange",
    "Apernada al ala de la viga": "Bolted to the beam flange",
    "Traslapada y soldada con filetes": "Lapped and welded with fillets",
    "A tope con el ala, penetración completa (CJP)":
        "Butt welded to the flange, complete penetration (CJP)",
    "Franjas laterales, AISC 360-22 §J4 (Guía de Diseño 24)":
        "Side strips, AISC 360-22 §J4 (Design Guide 24)",
    "Ecuación de CIDECT, no es AISC (φ 0.75 del programa)":
        "CIDECT equation, not AISC (φ 0.75 by the program)",
    "Momento a columna HSS": "Moment to HSS column",
    "el largo de la WT": "the length of the WT",
    "V, M y P son el cortante, el momento y la fuerza axial de la viga en la cara de la columna. "
    "Pc es la carga axial de la columna, positiva en compresión; Mc, su momento en el plano de "
    "la viga del lado más cargado, y Vc, su cortante.":
        "V, M and P are the shear, the moment and the axial force of the beam at the column "
        "face. Pc is the axial load of the column, positive in compression; Mc, its moment in "
        "the plane of the beam on the more loaded side, and Vc, its shear.",
    "AISC 360-22 (Capítulos J y K), Manual de AISC 16.ª ed. y Guía de Diseño 24 de AISC, 2.ª ed.":
        "AISC 360-22 (Chapters J and K), AISC Manual 16th ed. and AISC Design Guide 24, 2nd ed.",
    "una placa pasante se une a la viga con pernos o con filetes":
        "a through plate is joined to the beam with bolts or with fillets",
    "falta el ancho de las franjas del diafragma": "the width of the diaphragm strips is missing",
    "la distancia al extremo libre de la columna": "the distance to the free end of the column",
    "; la viga llega a la cara de {b}": "; the beam reaches the {b} face",
    "AISC 360-22 (Capítulos J y K), Manual de AISC 16.ª ed., Guía de Diseño 24 de AISC, 2.ª ed., "
    "y Guía de Diseño 9 de CIDECT para el diafragma":
        "AISC 360-22 (Chapters J and K), AISC Manual 16th ed., AISC Design Guide 24, 2nd ed., "
        "and CIDECT Design Guide 9 for the diaphragm",
    "la columna debe ser un HSS cuadrado o rectangular":
        "the column must be a square or rectangular HSS",
    "{label} de la placa {name}": "{label} of the plate {name}",
    "la holgura entre la viga y la columna no puede ser negativa":
        "the gap between the beam and the column cannot be negative",
    "la separación de los pernos del ala": "the spacing of the flange bolts",
    "el gramil de los pernos del ala": "the gage of the flange bolts",
    "la distancia del perno al extremo de la placa":
        "the distance from the bolt to the end of the plate",
    "la distancia del perno al extremo de la viga":
        "the distance from the bolt to the end of the beam",
    "Cara de la columna B": "Column face B",
    "Fondo de la columna H": "Column depth H",
    "Espesor de diseño t": "Design thickness t",
    "La cara del tubo es flexible: trate esta conexión como parcialmente restringida (PR) en el "
    "análisis de la estructura.":
        "The face of the tube is flexible: treat this connection as partially restrained (PR) in "
        "the analysis of the structure.",
    "La placa del alma no cabe entre los filetes de la viga o entre las alas de las WT: "
    "redúzcala.":
        "The web plate does not fit between the fillets of the beam or between the flanges of "
        "the WTs: make it shorter.",
    "Con el diafragma a tope, la viga empieza donde él termina: la holgura entre la viga y la "
    "columna debe ser al menos el ancho de las franjas.":
        "With a butt welded diaphragm the beam starts where it ends: the gap between the beam "
        "and the column must be at least the width of the strips.",
    "La resistencia del diafragma es la de CIDECT, que no es AISC y no trae factor de "
    "resistencia: φ = 0.75 y Ω = 2.00 los elige este programa.":
        "The strength of the diaphragm is that of CIDECT, which is not AISC and gives no "
        "resistance factor: φ = 0.75 and Ω = 2.00 are chosen by this program.",
    "; extremo libre a {d} del ala de la viga": "; free end at {d} from the beam flange",
    "Límites de aplicación y detalle": "Limits of applicability and detailing",
    "Las resistencias solo valen dentro de estos límites y con estas medidas mínimas: si uno no "
    "se cumple, la conexión no cumple. No dependen de las cargas.":
        "The strengths are only valid within these limits and with these minimum sizes: if one "
        "is not met, the connection does not comply. They do not depend on the loads.",
    "la soldadura a la columna": "the weld to the column",
    "detalle de ala desconocido: {detail}": "unknown flange detail: {detail}",
    "las filas de pernos del ala": "the rows of flange bolts",
    "faltan los pernos de ala (filas por línea)": "the flange bolts are missing (rows per line)",
    "el ancho de las franjas del diafragma": "the width of the diaphragm strips",
    "el filete de las alas de la viga": "the fillet of the beam flanges",
    "la placa del alma": "the web plate",
    "Los casos de carga tienen valores que esta conexión no toma y el cálculo no los cuenta: "
    "{names}. Marque que hay vigas en las dos caras para usarlos.":
        "The load cases have values that this connection does not take and the calculation does "
        "not count: {names}. Tick that there are beams on both faces to use them.",
    "El ala de la viga es más ancha que la cara de la columna: no se puede soldar en todo su "
    "ancho. Use un diafragma externo o una columna más ancha.":
        "The beam flange is wider than the column face: it cannot be welded over its whole "
        "width. Use an external diaphragm or a wider column.",
    "Unión de las placas a la viga": "Joint of the plates to the beam",
    "V2 y M2 son los de la viga opuesta. Con el mismo signo que M, los dos momentos se "
    "equilibran, como con carga de gravedad; con signo contrario se suman en la columna, como "
    "con viento o sismo.":
        "V2 and M2 are those of the opposite beam. With the same sign as M, the two moments "
        "balance each other, as with gravity load; with the opposite sign they add up in the "
        "column, as with wind or earthquake.",
    "la WT debe ser un perfil WT del catálogo AISC: {name}":
        "the WT must be a WT shape of the AISC catalogue: {name}",
    "la soldadura a la viga": "the weld to the beam",
    "el largo de soldadura": "the weld length",
    "la viga choca con el ala de la WT: aumente la holgura entre la viga y la columna":
        "the beam hits the flange of the WT: increase the gap between the beam and the column",
    "los pernos no caben en el alma de la WT: use una WT de más peralte o menos filas":
        "the bolts do not fit in the stem of the WT: use a deeper WT or fewer rows",
    "el alma de la viga": "the beam web",
    "Ancho total del diafragma": "Total width of the diaphragm",
    "Diafragma": "Diaphragm",
    "Resistencia del diafragma": "Strength of the diaphragm",
    "{shape}, {grade}, de {l} de largo; soldada a las esquinas de la columna ({process})":
        "{shape}, {grade}, {l} long; welded to the corners of the column ({process})",
    "el ángulo del diafragma": "the angle of the diaphragm",
    "Peralte de la WT": "Depth of the WT",
    "Ancho del ala de la WT": "Flange width of the WT",
    "filete de {w} en las dos caras del ala, {e}": "{w} fillet on both faces of the flange, {e}",
    "franja de {s} a cada lado de la columna; soldado a ella por {n} de sus caras":
        "{s} strip on each side of the column; welded to it on {n} of its faces",
    "{name}: momento de viga a columna HSS, {title}": "{name}: beam moment to HSS column, {title}",
    "Partes de la conexión": "Parts of the connection",
    "Los agujeros debilitan el ala de la viga: use pernos de menor diámetro, una viga con más "
    "ala o placas soldadas a la viga.":
        "The holes weaken the beam flange: use smaller bolts, a beam with more flange or plates "
        "welded to the beam.",
    "Agregue filas de pernos en el ala, aumente su diámetro o use pernos con la rosca fuera del "
    "plano de corte.":
        "Add rows of bolts in the flange, increase their diameter or use bolts with the threads "
        "out of the shear plane.",
    "Aumente el espesor de la placa, el gramil o la separación de los pernos.":
        "Increase the thickness of the plate, the gage or the spacing of the bolts.",
    "Aumente el espesor de la placa o reduzca la distancia de la columna al primer perno.":
        "Increase the thickness of the plate or reduce the distance from the column to the first "
        "bolt.",
    "Aumente el espesor o el ancho de la placa.":
        "Increase the thickness or the width of the plate.",
    "Aumente la separación de los pernos o su distancia al extremo de la viga.":
        "Increase the spacing of the bolts or their distance to the end of the beam.",
    "Aumente el filete de la placa superior a la viga o su largo.":
        "Increase the fillet of the top plate to the beam or its length.",
    "Aumente el filete de la placa inferior a la viga o su largo.":
        "Increase the fillet of the bottom plate to the beam or its length.",
    "Reduzca el filete y alargue la soldadura: el metal base es delgado.":
        "Reduce the fillet and lengthen the weld: the base metal is thin.",
    "Alargue la soldadura de las placas al ala de la viga.":
        "Lengthen the weld of the plates to the beam flange.",
    "El ala solo trabaja cerca de los bordes del tubo: use una columna de pared más gruesa o más "
    "angosta, o un diafragma externo.":
        "The flange only works near the edges of the tube: use a column with a thicker wall or a "
        "narrower one, or an external diaphragm.",
    "La cara del tubo es muy flexible: use una columna de pared más gruesa o cambie a diafragma "
    "externo o placas pasantes.":
        "The face of the tube is very flexible: use a column with a thicker wall or change to an "
        "external diaphragm or through plates.",
    "Use una columna de pared más gruesa, un ala casi tan ancha como la columna o un diafragma "
    "externo.":
        "Use a column with a thicker wall, a flange almost as wide as the column or an external "
        "diaphragm.",
    "Use una columna de pared más gruesa, o un diafragma externo que reparta la fuerza.":
        "Use a column with a thicker wall, or an external diaphragm that spreads the force.",
    "Aumente el filete al mínimo de la tabla J2.4.":
        "Increase the fillet to the minimum of Table J2.4.",
    "Aumente el filete del ala o use penetración completa.":
        "Increase the fillet of the flange or use complete penetration.",
    "Aumente el espesor del diafragma o reduzca el ancho de la franja.":
        "Increase the thickness of the diaphragm or reduce the width of the strip.",
    "Aumente el espesor o el ancho del diafragma, o el espesor de la columna.":
        "Increase the thickness or the width of the diaphragm, or the thickness of the column.",
    "Aumente el ancho de la franja lateral o el espesor del diafragma.":
        "Increase the width of the side strip or the thickness of the diaphragm.",
    "La ecuación de CIDECT no vale con estas medidas: ajústelas o use las franjas de AISC.":
        "The CIDECT equation is not valid with these sizes: adjust them or use the AISC strips.",
    "Aumente la soldadura a la columna.": "Increase the weld to the column.",
    "Use una WT de alma más gruesa o aumente la separación de los pernos.":
        "Use a WT with a thicker stem or increase the spacing of the bolts.",
    "Use una WT de alma más gruesa o más larga.": "Use a WT with a thicker stem or a longer one.",
    "Use una WT de ala más gruesa o más larga.": "Use a WT with a thicker flange or a longer one.",
    "Use una WT de alma más gruesa.": "Use a WT with a thicker stem.",
    "Alargue la WT hasta las esquinas de la columna, donde van sus soldaduras.":
        "Lengthen the WT to the corners of the column, where its welds go.",
    "Use una columna de pared más gruesa o de más fondo: sus dos paredes laterales toman la "
    "diferencia entre las fuerzas de las alas.":
        "Use a column with a thicker wall or a deeper one: its two side walls take the "
        "difference between the flange forces.",
    "Agregue pernos en el alma o aumente su diámetro.":
        "Add bolts in the web or increase their diameter.",
    "Use una placa del alma más delgada o una columna más ancha.":
        "Use a thinner web plate or a wider column.",
    "Aumente el espesor o el largo de la placa del alma.":
        "Increase the thickness or the length of the web plate.",
    "Aumente el filete de la placa del alma o su largo.":
        "Increase the fillet of the web plate or its length.",
    "La cara es esbelta y no puede recibir una placa sola: use una columna de pared más gruesa.":
        "The face is slender and cannot take a single plate: use a column with a thicker wall.",
    "Fuera de los límites del Capítulo K: use un acero de F_y no mayor de 52 ksi.":
        "Outside the limits of Chapter K: use a steel with F_y not above 52 ksi.",
    "Fuera de los límites del Capítulo K: use un acero con F_y/F_u no mayor de 0.8 (A500 Gr. C "
    "se acepta).":
        "Outside the limits of Chapter K: use a steel with F_y/F_u not above 0.8 (A500 Gr. C is "
        "accepted).",
    "Fuera de los límites de este detalle: use una columna de pared más gruesa, un diafragma "
    "externo o placas pasantes.":
        "Outside the limits of this detail: use a column with a thicker wall, an external "
        "diaphragm or through plates.",
    "El ala no cabe en la cara de la columna: use un diafragma externo o una columna más ancha.":
        "The flange does not fit on the column face: use an external diaphragm or a wider column.",
    "Ensanche la placa pasante: sus filetes necesitan apoyo a los lados de la columna.":
        "Widen the through plate: its fillets need room at the sides of the column.",
    "Aumente la separación de los pernos del ala.": "Increase the spacing of the flange bolts.",
    "Reduzca la separación de los pernos del ala.": "Reduce the spacing of the flange bolts.",
    "Aumente la distancia de los pernos del ala al borde.":
        "Increase the distance from the flange bolts to the edge.",
    "Reduzca la distancia de los pernos del ala al borde.":
        "Reduce the distance from the flange bolts to the edge.",
    "Aumente la separación de los pernos del alma.": "Increase the spacing of the web bolts.",
    "Aleje de la columna los pernos del alma, o reduzca la holgura de la viga.":
        "Move the web bolts away from the column, or reduce the gap of the beam.",
    "Aumente la distancia de los pernos del alma al borde de su placa.":
        "Increase the distance from the web bolts to the edge of their plate.",
    "Placa del alma centrada en la parte plana de la cara de la columna, con filetes a los dos "
    "lados.":
        "Web plate centred on the flat part of the column face, with fillets on both sides.",
    "Columnas HSS cuadradas o rectangulares, sin relleno de concreto, con vigas W en una cara o "
    "en dos caras opuestas.":
        "Square or rectangular HSS columns, without concrete fill, with W beams on one face or "
        "on two opposite faces.",
    "Zona de panel: §J10.6 con el área de corte de §G4, 2t(H − 3t). Ni AISC 360-22 ni la Guía de "
    "Diseño 24 dan una regla para el tubo: es un criterio de este programa.":
        "Panel zone: §J10.6 with the shear area of §G4, 2t(H − 3t). Neither AISC 360-22 nor "
        "Design Guide 24 gives a rule for the tube: it is a criterion of this program.",
    "Se revisan la conexión y las paredes de la columna. La columna completa y la viga fuera de "
    "la conexión se diseñan aparte.":
        "The connection and the walls of the column are checked. The whole column and the beam "
        "outside the connection are designed separately.",
    "Alas de la viga soldadas a la cara de la columna en todo su ancho. Con penetración "
    "completa, use respaldo y agujeros de acceso según AISC 360-22 §J1.6.":
        "Beam flanges welded to the column face over their whole width. With complete "
        "penetration, use backing and access holes to AISC 360-22 §J1.6.",
    "Pernos del ala y del alma apretados según lo que indique el proyecto; en el ala se calculan "
    "en aplastamiento, con agujeros estándar.":
        "Flange and web bolts tightened as the project requires; the flange ones are calculated "
        "in bearing, with standard holes.",
    "Distancia del ala de la viga al extremo libre de la columna no menor que la de los datos.":
        "Distance from the beam flange to the free end of the column not less than that of the "
        "data.",
    "Soldadura del diafragma a la columna: los filetes de las dos paredes laterales toman la "
    "diferencia entre las fuerzas de las alas de los dos lados. Es un criterio de este programa.":
        "Weld of the diaphragm to the column: the fillets of the two side walls take the "
        "difference between the flange forces of both sides. It is a criterion of this program.",
    "Soldadura de la placa pasante: a la fuerza axial y al momento de la columna se suma la "
    "diferencia entre las fuerzas de las alas, repartida en el perímetro. Esa parte es un "
    "criterio de este programa.":
        "Weld of the through plate: the difference between the flange forces, spread around the "
        "perimeter, is added to the axial force and the moment of the column. That part is a "
        "criterion of this program.",
    "La flexibilidad de la cara no está en el cálculo analítico: la rotación de la conexión se "
    "debe incluir en el análisis de la estructura.":
        "The flexibility of the face is not in the analytic calculation: the rotation of the "
        "connection must be included in the analysis of the structure.",
    "El diafragma rodea la columna sin cortarla. Suéldelo a ella en todo el contorno: el cálculo "
    "solo cuenta los filetes de las dos paredes laterales.":
        "The diaphragm goes around the column without cutting it. Weld it to the column all "
        "around: the calculation only counts the fillets of the two side walls.",
    "Si el diafragma se hace en dos mitades, únalas con penetración completa fuera de las "
    "franjas laterales.":
        "If the diaphragm is made in two halves, join them with complete penetration outside the "
        "side strips.",
    "La columna se corta en cada placa pasante: suelde a la placa los dos tramos en todo el "
    "contorno, por encima y por debajo.":
        "The column is cut at each through plate: weld both pieces to the plate all around, "
        "above and below.",
    "Compruebe la rectitud de la columna después de soldar: cada corte introduce distorsión.":
        "Check the straightness of the column after welding: each cut brings distortion.",
    "Las WT se sueldan a las dos esquinas de la columna con soldaduras de ranura acampanada en "
    "todo el ancho de su ala.":
        "The WTs are welded to the two corners of the column with flare bevel groove welds over "
        "the whole width of their flange.",
    "Garganta de esas soldaduras según la tabla J2.2 para el proceso {process}: si el taller usa "
    "otro, recalcule.":
        "Throat of those welds to Table J2.2 for the process {process}: if the shop uses another "
        "one, recalculate.",
    "Vacío: igual a la superior": "Empty: same as the top one",
    "La columna HSS": "The HSS column",
    "Alas soldadas a la cara": "Flanges welded to the face",
    "Pernos del ala": "Flange bolts",
    "Signos de las cargas": "Signs of the loads",
    "Columna HSS": "HSS column",
    "Soldadura de las alas": "Weld of the flanges",
    "Diafragmas o placas pasantes": "Diaphragms or through plates",
    "Con el detalle cambian las páginas de datos. Los límites de aplicación y las distancias "
    "mínimas aparecen como verificaciones.":
        "The data pages change with the detail. The limits of applicability and the minimum "
        "distances appear as checks.",
    "Los campos vacíos de la placa inferior repiten los de la superior.":
        "The empty fields of the bottom plate repeat those of the top one.",
    "Ancho de la placa": "Plate width",
    "Filete a la columna, placa": "Fillet to the column, plate",
    "Filete a la viga, placa": "Fillet to the beam, plate",
    "Largo del filete a la viga, placa": "Length of the fillet to the beam, plate",
    "Vigas en las dos caras opuestas": "Beams on the two opposite faces",
    "Holgura de la viga a la columna": "Gap from the beam to the column",
    "La viga llega a la cara más ancha": "The beam reaches the wider face",
    "Del ala de la viga al extremo libre": "From the beam flange to the free end",
    "Largo (vertical)": "Length (vertical)",
    "Separación de los pernos": "Bolt spacing",
    "Borde vertical l_ev": "Vertical edge l_ev",
    "Borde horizontal l_eh": "Horizontal edge l_eh",
    "De la columna a los pernos": "From the column to the bolts",
    "Filete a la columna, a cada lado": "Fillet to the column, each side",
    "La pared toma el momento del cortante": "The wall takes the moment of the shear",
    "Soldadura de cada ala": "Weld of each flange",
    "Ancho de la franja w_s": "Strip width w_s",
    "Ángulo de la transición": "Angle of the transition",
    "Caras del diafragma soldadas a la columna": "Faces of the diaphragm welded to the column",
    "Perfil WT": "WT shape",
    "Largo de la WT": "WT length",
    "Proceso de soldadura": "Welding process",
    "Filas en cada una de las dos líneas": "Rows in each of the two lines",
    "Gramil": "Gage",
    "Al extremo de la placa o de la WT": "To the end of the plate or the WT",
    "Al extremo de la viga": "To the end of the beam",
    "En la viga. Vacío en un diafragma: la columna más las dos franjas":
        "At the beam. Empty in a diaphragm: the column plus the two strips",
    "A cada lado": "On each side",
    "Por ejemplo: MT-1, eje B-3": "For example: MT-1, grid B-3",
    "La misma viga y el mismo detalle. Agrega V2 y M2 a los casos de carga":
        "The same beam and the same detail. Adds V2 and M2 to the load cases",
    "De la cara de la columna al extremo de la viga. Con WT, mayor que el espesor de su ala; con "
    "diafragma a tope, hasta donde llega él":
        "From the column face to the end of the beam. With a WT, more than the thickness of its "
        "flange; with a butt welded diaphragm, up to where it ends",
    "HSS cuadrado o rectangular del catálogo AISC":
        "Square or rectangular HSS of the AISC catalogue",
    "Solo rectangulares. Sin marcar, la viga llega a la cara angosta":
        "Rectangular only. If not ticked, the beam reaches the narrow face",
    "Vacío: la columna continúa. Cerca del extremo las paredes resisten la mitad (AISC 360-22 "
    "§K1.4)":
        "Empty: the column continues. Near the end the walls resist half (AISC 360-22 §K1.4)",
    "De la cara de la columna a la línea de pernos": "From the column face to the bolt line",
    "Revisa el punzonado de la pared (Manual Ec. 10-10). Sin marcar, las alas toman ese momento":
        "Checks the punching of the wall (Manual Eq. 10-10). If not ticked, the flanges take "
        "that moment",
    "Una placa pasante se une con pernos o con filetes":
        "A through plate is joined with bolts or with fillets",
    "Lo que sobresale el diafragma a cada lado de la columna":
        "What the diaphragm sticks out on each side of the column",
    "Entre la franja y el ala de la viga. CIDECT pide 30° o menos":
        "Between the strip and the beam flange. CIDECT asks for 30° or less",
    "WT del catálogo AISC": "WT of the AISC catalogue",
    "A lo ancho de la columna: debe llegar a sus dos esquinas":
        "Across the column: it must reach its two corners",
    "Fija la garganta de las soldaduras de las esquinas (Tabla J2.2)":
        "Sets the throat of the corner welds (Table J2.2)",
    "Entre las dos líneas de pernos": "Between the two bolt lines",
    "Con WT sale de su peralte y de la holgura": "With a WT it comes from its depth and the gap",
    "Casos de carga de servicio, en la cara de la columna. V, M y P: cortante, momento y fuerza "
    "axial de la viga. V2 y M2: los de la viga opuesta; con el mismo signo que M los momentos se "
    "equilibran (gravedad) y con signo contrario se suman en la columna (viento o sismo). Pc: "
    "carga axial de la columna, positiva en compresión. Mc: su momento en el plano de la viga. "
    "Vc: su cortante, positivo si alivia la zona de panel. Las combinaciones ASCE 7 (LRFD o ASD) "
    "se generan de los tipos. Un número sin unidad se toma en las unidades del proyecto.":
        "Service load cases, at the column face. V, M and P: shear, moment and axial force of "
        "the beam. V2 and M2: those of the opposite beam; with the same sign as M the moments "
        "balance each other (gravity) and with the opposite sign they add up in the column (wind "
        "or earthquake). Pc: axial load of the column, positive in compression. Mc: its moment "
        "in the plane of the beam. Vc: its shear, positive if it relieves the panel zone. The "
        "ASCE 7 combinations (LRFD or ASD) are generated from the types. A number without a unit "
        "is taken in the units of the project.",
    "Filete en las dos caras del ala": "Fillet on both faces of the flange",
    "Las dos: por encima y por debajo": "Both: above and below",
    "Momento a columna HSS: {n} combinaciones calculadas.":
        "Moment to HSS column: {n} combinations calculated.",
    "La conexión está fuera de los límites de aplicación o de las medidas mínimas: no cumple.":
        "The connection is outside the limits of applicability or of the minimum sizes: it does "
        "not comply.",
    "Viga a columna HSS con diafragma externo": "Beam to HSS column with external diaphragm",
    "Una placa rodea la columna HSS a la altura de cada ala y pasa la fuerza por sus costados. "
    "Pernos, filetes o soldadura a tope con la viga. AISC 360-22 y Guía de Diseño 24; CIDECT "
    "opcional.":
        "A plate goes around the HSS column at each flange and takes the force around its sides. "
        "Bolts, fillets or butt weld to the beam. AISC 360-22 and Design Guide 24; CIDECT "
        "optional.",
    "Viga soldada a columna HSS": "Beam welded to HSS column",
    "Alas soldadas a la cara de la columna HSS y placa simple en el alma. La cara es flexible: "
    "conexión parcialmente restringida. AISC 360-22 Capítulo K y Guía de Diseño 24.":
        "Flanges welded to the face of the HSS column and single plate on the web. The face is "
        "flexible: partially restrained connection. AISC 360-22 Chapter K and Design Guide 24.",
    "Viga a columna HSS con placas pasantes": "Beam to HSS column with through plates",
    "Una placa atraviesa la columna HSS a la altura de cada ala, unida a la viga con pernos o "
    "filetes. AISC 360-22 y Guía de Diseño 24.":
        "A plate goes through the HSS column at each flange, joined to the beam with bolts or "
        "fillets. AISC 360-22 and Design Guide 24.",
    "Viga a columna HSS con WT": "Beam to HSS column with WTs",
    "Una WT en cada ala, soldada a las esquinas de la columna HSS y apernada a la viga. AISC "
    "360-22 y Guía de Diseño 24.":
        "A WT on each flange, welded to the corners of the HSS column and bolted to the beam. "
        "AISC 360-22 and Design Guide 24.",
    "Conexión a momento con diafragma externo a columna HSS":
        "Moment connection with external diaphragm to HSS column",
    "Conexión a momento con alas soldadas a columna HSS":
        "Moment connection with flanges welded to HSS column",
    "Conexión a momento con placas pasantes en columna HSS":
        "Moment connection with through plates in HSS column",
    "Conexión a momento con WT a columna HSS": "Moment connection with WTs to HSS column",
    "Alas de la viga a la columna": "Beam flanges to the column",
    "Diafragma a la columna": "Diaphragm to the column",
    "Placa pasante a la columna": "Through plate to the column",
    "Placa del alma a la columna": "Web plate to the column",
    "WT a las esquinas de la columna": "WT to the corners of the column",
    "RANURA ACAMPANADA": "FLARE BEVEL GROOVE",
    "Placa de ala a la viga": "Flange plate to the beam",
    "TODO EL CONTORNO": "ALL AROUND",
    "Diafragma al ala de la viga": "Diaphragm to the beam flange",
    "placas pasantes": "through plates",
    "β = b_f/B": "β = b_f/B",
    "Use una columna de pared más gruesa o reduzca la fuerza de su soldadura.":
        "Use a column with a thicker wall or reduce the force of its weld.",
    "Use una columna de pared más gruesa o una placa del alma más larga.":
        "Use a column with a thicker wall or a longer web plate.",
    "Use una columna de pared más gruesa, una placa del alma más larga o acerque sus pernos a la "
    "columna.":
        "Use a column with a thicker wall, a longer web plate, or move its bolts closer to the "
        "column.",
    "Deformación plástica máxima de los diafragmas": "Largest plastic strain of the diaphragms",
    "Deformación plástica máxima de la placa del alma": "Largest plastic strain of the web plate",
    "la luz libre de la viga entre caras de columna":
        "the clear span of the beam between column faces",
    "Mayor desplazamiento de la cara de la columna en un ala":
        "Largest displacement of the column face at a flange",
    "Filetes de la placa del alma: fuerza normal y cortante por unidad de largo":
        "Fillets of the web plate: normal force and shear per unit length",
    "Filetes de las alas a la columna: fuerza normal y cortante por unidad de largo":
        "Fillets of the flanges to the column: normal force and shear per unit length",
    "La conexión es parcialmente restringida: el análisis de la estructura debe incluir su "
    "rigidez K_s (AISC 360-22 §B3.4b(b)).":
        "The connection is partially restrained: the analysis of the structure must include its "
        "stiffness K_s (AISC 360-22 §B3.4b(b)).",
    "Modelo de elementos finitos con CalculiX (columna, viga y placas elastoplásticas, grandes "
    "desplazamientos, pernos como resortes) y verificaciones analíticas.":
        "Finite element model with CalculiX (elastoplastic column, beam and plates, large "
        "displacements, bolts as springs) and analytic checks.",
    "Cortante del perno más cargado del alma": "Shear of the most loaded bolt of the web",
    "Cortante del perno más cargado de las alas": "Shear of the most loaded bolt of the flanges",
    "El modelo lleva las cargas ASD multiplicadas por 1.5; las verificaciones dividen otra vez "
    "las fuerzas entre 1.5.":
        "The model carries the ASD loads multiplied by 1.5; the checks divide the forces by 1.5 "
        "again.",
    "La conexión es tan flexible que casi no toma momento: con esta luz no se puede contar como "
    "conexión a momento.":
        "The connection is so flexible that it takes almost no moment: with this span it cannot "
        "count as a moment connection.",
    "El modelo no llegó a la carga completa: la conexión se agotó antes. Vea en el modelo qué "
    "parte fluye y refuércela, o aumente la columna.":
        "The model did not reach the full load: the connection gave out first. See in the model "
        "which part yields and strengthen it, or use a larger column.",
    "La cara del tubo se deforma demasiado: use una columna de pared más gruesa, un ala casi tan "
    "ancha como la columna o un diafragma externo.":
        "The tube face deforms too much: use a column with a thicker wall, a flange almost as "
        "wide as the column or an external diaphragm.",
    "Use una columna de pared más gruesa, o diafragmas más anchos o más gruesos que lleven la "
    "fuerza a las paredes laterales.":
        "Use a column with a thicker wall, or wider or thicker diaphragms that carry the force "
        "to the side walls.",
    "Use una viga mayor o reduzca el momento en la conexión.":
        "Use a larger beam or reduce the moment at the connection.",
    "Aumente el espesor del diafragma o el ancho de sus franjas.":
        "Increase the thickness of the diaphragm or the width of its strips.",
    "Agregue filas de pernos en las alas o aumente su diámetro.":
        "Add rows of bolts in the flanges or increase their diameter.",
    "Aumente el filete o el largo de la placa del alma.":
        "Increase the fillet or the length of the web plate.",
    "Aumente el filete del ala o use penetración completa: junto a las esquinas del tubo la "
    "fuerza se concentra.":
        "Increase the flange fillet or use complete penetration: the force concentrates next to "
        "the corners of the tube.",
    "Modelo CalculiX: aceros con sus esfuerzos mínimos especificados, sin esfuerzos residuales "
    "ni fractura. La rotura de una soldadura o del borde del ala solo se mide con los límites de "
    "las verificaciones.":
        "CalculiX model: steels at their specified minimum strengths, without residual stresses "
        "or fracture. The rupture of a weld or of the edge of the flange is measured only with "
        "the limits of the checks.",
    "Para clasificar la conexión con la curva momento-giro: K_s·L/EI":
        "To classify the connection with the moment-rotation curve: K_s·L/EI",
    " en {s} s. Desplazamiento de la cara {f}; deformación plástica de la columna {p} %.":
        " in {s} s. Displacement of the face {f}; plastic strain of the column {p} %.",
    "este tipo de conexión no tiene modelo CalculiX":
        "this type of connection has no CalculiX model",
    "los pernos de la placa del alma no llegan a la viga: aumente su distancia a la columna":
        "the bolts of the web plate do not reach the beam: increase their distance to the column",
    "FEM: desplazamiento de la cara de la columna (3 % de B)":
        "FEM: displacement of the column face (3 % of B)",
    "FEM: deformación plástica de los diafragmas": "FEM: plastic strain of the diaphragms",
    "FEM: perno más exigido del alma": "FEM: most loaded bolt of the web",
    "FEM: perno más exigido de las alas": "FEM: most loaded bolt of the flanges",
    "FEM: filetes de la placa del alma a la columna": "FEM: fillets of the web plate to the column",
    "FEM: filetes de las alas a la columna": "FEM: fillets of the flanges to the column",
    "unión": "joint",
    "Giro creciente del extremo de la viga hasta 0.06 rad (0.025 rad con diafragmas o placas "
    "pasantes, donde la viga ya se plastificó), sin otra carga; con vigas en las dos caras giran "
    "las dos, como con carga de gravedad. La rotación es la de la viga junto a la conexión, sin "
    "su deformación elástica, respecto del eje de la columna: incluye la flexibilidad de la cara "
    "del tubo y la zona de panel. La otra curva la mide respecto de las paredes laterales, sin "
    "la zona de panel.":
        "Increasing rotation of the end of the beam up to 0.06 rad (0.025 rad with diaphragms or "
        "through plates, where the beam is already plastic), with no other load; with beams on "
        "both faces, both turn, as under gravity load. The rotation is that of the beam next to "
        "the connection, without its elastic deformation, from the axis of the column: it "
        "includes the flexibility of the face of the tube and the panel zone. The other curve "
        "measures it from the side walls, without the panel zone.",
    "Diafragma interno": "Internal diaphragm",
    "Sin requisitos sísmicos": "No seismic requirements",
    "OMF, marco ordinario (AISC 341-22 §E1)": "OMF, ordinary moment frame (AISC 341-22 §E1)",
    "IMF, marco intermedio: no se permite": "IMF, intermediate moment frame: not allowed",
    "SMF, marco especial: no se permite": "SMF, special moment frame: not allowed",
    "FR, totalmente restringida: 1.1 R_y M_p": "FR, fully restrained: 1.1 R_y M_p",
    "PR, parcialmente restringida: M_n ≥ 0.5 M_p": "PR, partially restrained: M_n ≥ 0.5 M_p",
    "Deformación plástica máxima de las placas pasantes":
        "Largest plastic strain of the through plates",
    "Deformación plástica máxima de las WT": "Largest plastic strain of the WTs",
    "Deformación plástica máxima de los diafragmas internos":
        "Largest plastic strain of the internal diaphragms",
    "AISC 358-22 no precalifica ninguna conexión de este tipo para marcos intermedios (IMF) ni "
    "especiales (SMF): solo se puede usar en marcos ordinarios (OMF)":
        "AISC 358-22 does not prequalify any connection of this type for intermediate (IMF) or "
        "special (SMF) moment frames: it can only be used in ordinary ones (OMF)",
    "Para soldar el diafragma interno hay que cortar la columna o abrirle una ventana, y su "
    "soldadura a la cara cargada casi no se puede inspeccionar después. En un ensayo publicado "
    "esa soldadura se rompió de forma frágil: exija un procedimiento calificado y ultrasonido, o "
    "use otro detalle.":
        "To weld the internal diaphragm the column has to be cut, or a window opened in it, and "
        "its weld to the loaded face can hardly be inspected afterwards. In a published test "
        "that weld fractured without warning: require a qualified procedure and ultrasonic "
        "testing, or use another detail.",
    "Marco ordinario a momento (OMF), AISC 341-22 §E1.6":
        "Ordinary moment frame (OMF), AISC 341-22 §E1.6",
    "la soldadura del diafragma interno no puede ser negativa":
        "the weld of the internal diaphragm cannot be negative",
    "AISC 341-22 no da R_y para el acero {grade} de la viga":
        "AISC 341-22 gives no R_y for the steel {grade} of the beam",
    "Diafragma interno superior": "Top internal diaphragm",
    "Diafragma interno inferior": "Bottom internal diaphragm",
    "Soldadura de las placas o de las WT a la columna: fuerza normal y cortante por unidad de "
    "largo":
        "Welds of the plates or WTs to the column: normal and shear force per unit length",
    "Filetes de las placas a la viga: fuerza normal y cortante por unidad de largo":
        "Fillets of the plates to the beam: normal and shear force per unit length",
    "Conexión totalmente restringida: todos sus estados límite se revisan con 1.1 R_y M_p de la "
    "viga, dividido entre 1.5 en ASD, y con el cortante de la Ec. E1-1. La viga entra con sus "
    "resistencias esperadas (§A3.2). Con vigas en las dos caras, el sismo las dobla en sentidos "
    "opuestos. La zona de panel queda con las fuerzas del análisis, como dice la nota de §E1.6b, "
    "y la fluencia del ala de la viga no se revisa: es la viga la que debe fluir.":
        "Fully restrained connection: all its limit states are checked with 1.1 R_y M_p of the "
        "beam, divided by 1.5 in ASD, and with the shear of Eq. E1-1. The beam has its expected "
        "strengths (§A3.2). With beams on both faces, the earthquake bends them in opposite "
        "directions. The panel zone stays with the forces of the analysis, as the note of §E1.6b "
        "says, and the yielding of the beam flange is not checked: it is the beam that has to "
        "yield.",
    "Conexión parcialmente restringida: su resistencia nominal debe llegar a 0.5 M_p de la viga, "
    "y el cortante sale de la Ec. E1-1 con esa resistencia en lugar de M_p. Los momentos son los "
    "de las combinaciones de carga, y el análisis de la estructura debe incluir la rigidez de la "
    "conexión.":
        "Partially restrained connection: its nominal strength must reach 0.5 M_p of the beam, "
        "and the shear comes from Eq. E1-1 with that strength instead of M_p. The moments are "
        "those of the load combinations, and the analysis of the structure must include the "
        "stiffness of the connection.",
    "Cortante requerido": "Required shear",
    "Falta la curva momento-giro: con ella se comprueba también que la conexión sea de la clase "
    "elegida. Resuelva con CalculiX.":
        "The moment-rotation curve is missing: with it, the class chosen for the connection is "
        "checked too. Solve with CalculiX.",
    "filete de {w} por {n} de sus caras": "{w} fillet on {n} of its faces",
    "penetración completa (CJP)": "complete joint penetration (CJP)",
    "{system}; {restraint}; R_y = {ry}, luz libre {l}, cortante de gravedad {v}":
        "{system}; {restraint}; R_y = {ry}, clear span {l}, gravity shear {v}",
    "Momento requerido": "Required moment",
    "Resistencia requerida": "Required strength",
    "Ancho plano del diafragma, B − 3t": "Flat width of the diaphragm, B − 3t",
    "Fondo plano del diafragma, H − 3t": "Flat depth of the diaphragm, H − 3t",
    "placa de {t}, {grade}; soldada por dentro a las cuatro paredes: {weld}":
        "{t} plate, {grade}; welded inside to the four walls: {weld}",
    "Aumente el espesor o el ancho de las placas pasantes.":
        "Increase the thickness or the width of the through plates.",
    "Use una WT de ala o de alma más gruesa.": "Use a WT with a thicker flange or stem.",
    "Aumente el espesor de los diafragmas internos.":
        "Increase the thickness of the internal diaphragms.",
    "La curva momento-giro dice que la conexión no es totalmente restringida: elija la clase PR, "
    "o rigidícela con diafragmas, placas pasantes o una columna de pared más gruesa.":
        "The moment-rotation curve says that the connection is not fully restrained: choose the "
        "PR class, or stiffen it with diaphragms, through plates or a column with a thicker wall.",
    "La conexión no llega a la mitad del momento plástico de la viga: refuércela, use una "
    "columna de pared más gruesa o una viga menor.":
        "The connection does not reach half of the plastic moment of the beam: strengthen it, "
        "use a column with a thicker wall or a smaller beam.",
    "Aumente la soldadura de las placas o de las WT a la columna, y suelde los diafragmas por "
    "las dos caras.":
        "Increase the welds of the plates or WTs to the column, and weld the diaphragms on both "
        "faces.",
    "Aumente el filete de las placas a la viga o su largo.":
        "Increase the fillet of the plates to the beam or its length.",
    "El ala de la viga fluye en la cara de la columna: use una viga mayor o reduzca el momento.":
        "The beam flange yields at the face of the column: use a larger beam or reduce the "
        "moment.",
    "Aumente los filetes del diafragma interno a la cara cargada, suéldelo por las dos caras o "
    "use penetración completa.":
        "Increase the fillets of the internal diaphragm to the loaded face, weld it on both "
        "faces or use complete joint penetration.",
    "La columna es muy angosta para el ala de esta viga: use una más ancha.":
        "The column is too narrow for the flange of this beam: use a wider one.",
    "Sismo: solo los requisitos de la conexión en un marco ordinario (OMF), AISC 341-22 §E1.6, "
    "si se eligen. AISC 358-22 no precalifica estas conexiones para marcos intermedios ni "
    "especiales. Sin fatiga.":
        "Seismic: only the requirements of the connection in an ordinary moment frame (OMF), "
        "AISC 341-22 §E1.6, if they are chosen. AISC 358-22 does not prequalify these "
        "connections for intermediate or special moment frames. No fatigue.",
    "Diafragma interno: la Guía de Diseño 24 no lo trata. Se revisa como el rigidizador de AISC "
    "360-22 §J10.8 con toda la fuerza del ala, sin descontar lo que resiste la cara. Es un "
    "criterio de este programa.":
        "Internal diaphragm: Design Guide 24 does not cover it. It is checked as the stiffener "
        "of AISC 360-22 §J10.8 with the whole flange force, without taking off what the face "
        "resists. This is a criterion of this program.",
    "WT: ni el cálculo ni el modelo cuentan el apoyo de su ala contra la cara de la columna; el "
    "modelo no la une al tubo más que en sus soldaduras.":
        "WT: neither the calculation nor the model counts the bearing of its flange on the face "
        "of the column; in the model only its welds join it to the tube.",
    "Con estas medidas las piezas no llegan a unirse y no hay modelo CalculiX: el veredicto es "
    "solo analítico.":
        "With these sizes the pieces do not meet and there is no CalculiX model: the verdict is "
        "analytical only.",
    "Diafragmas internos en el plano de las alas de la viga, soldados a las cuatro paredes antes "
    "de cerrar la columna. El corte o la ventana de la columna se cierra con penetración "
    "completa.":
        "Internal diaphragms in the plane of the beam flanges, welded to the four walls before "
        "the column is closed. The cut or the window of the column is closed with complete joint "
        "penetration.",
    "Inspección con ultrasonido de la soldadura de cada diafragma a la cara cargada, antes de "
    "cerrar la columna: es la que se rompió en el ensayo publicado.":
        "Ultrasonic testing of the weld of each diaphragm to the loaded face, before the column "
        "is closed: it is the one that fractured in the published test.",
    "Los cinco detalles": "The five details",
    "Marcos ordinarios (OMF)": "Ordinary moment frames (OMF)",
    "Clase de la conexión": "Class of the connection",
    "Cortante de gravedad": "Gravity shear",
    "Diafragma: en cada cara soldada. Placa pasante: por encima y por debajo de ella. Diafragma "
    "interno, vacío: penetración completa (CJP)":
        "Diaphragm: on each welded face. Through plate: above and below it. Internal diaphragm, "
        "empty: complete joint penetration (CJP)",
    "AISC 358-22 no precalifica estas conexiones: solo marcos ordinarios":
        "AISC 358-22 does not prequalify these connections: ordinary moment frames only",
    "La curva momento-giro comprueba que la conexión sea de esta clase":
        "The moment-rotation curve checks that the connection is of this class",
    "El de la combinación sísmica, en la cara de la columna. Se suma al de la Ec. E1-1":
        "That of the seismic combination, at the face of the column. It is added to that of Eq. "
        "E1-1",
    "Los cinco detalles, camino de las fuerzas, verificaciones y límites de las vigas a columna "
    "HSS (F1 en un campo abre su sección)":
        "The five details, load paths, checks and limits of the beams to HSS columns (F1 in a "
        "field opens its section)",
    "Calcula las verificaciones de AISC 360-22, del Manual y de la Guía de Diseño 24, y los "
    "límites de aplicación, para todas las combinaciones. Resuelve además con CalculiX las "
    "combinaciones marcadas en Cargas y la curva momento-giro":
        "Calculates the checks of AISC 360-22, the Manual and Design Guide 24, and the limits of "
        "applicability, for every combination. It also solves with CalculiX the combinations "
        "ticked in Loads and the moment-rotation curve",
    "Viga a columna HSS con diafragma interno": "Beam to HSS column with internal diaphragm",
    "Alas soldadas a la cara de la columna HSS y una placa dentro del tubo a la altura de cada "
    "una. Hay que cortar la columna para soldarla. AISC 360-22 §J10.8 y Guía de Diseño 24.":
        "Flanges welded to the face of the HSS column and a plate inside the tube at the height "
        "of each one. The column has to be cut to weld it. AISC 360-22 §J10.8 and Design Guide "
        "24.",
    "Conexión a momento con diafragma interno en columna HSS":
        "Moment connection with internal diaphragm in an HSS column",
    "Diafragma interno a la columna": "Internal diaphragm to the column",
    "POR DENTRO, LAS CUATRO PAREDES": "INSIDE, THE FOUR WALLS",
    "FEM: deformación plástica de las placas pasantes": "FEM: plastic strain of the through plates",
    "FEM: deformación plástica de las WT": "FEM: plastic strain of the WTs",
    "FEM: deformación plástica de los diafragmas internos":
        "FEM: plastic strain of the internal diaphragms",
    "FEM: la conexión es totalmente restringida, K_s·L/EI ≥ 20":
        "FEM: the connection is fully restrained, K_s·L/EI ≥ 20",
    "FEM: resistencia de la conexión PR hasta 0.02 rad, al menos 0.5 M_p":
        "FEM: strength of the PR connection up to 0.02 rad, at least 0.5 M_p",
    "FEM: soldadura de las placas o de las WT a la columna":
        "FEM: welds of the plates or WTs to the column",
    "FEM: filetes de las placas a la viga": "FEM: fillets of the plates to the beam",
}
