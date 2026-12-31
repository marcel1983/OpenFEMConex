# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""English texts of the shear connections to HSS columns."""

from __future__ import annotations

__all__ = ["EN"]

EN: dict[str, str] = {
    "Espesor mínimo del ángulo para sus pernos": "Minimum angle thickness for its bolts",
    "Use un ángulo de 3/8 in con pernos de hasta 7/8 in, y de 1/2 in con pernos de 1 in.":
        "Use a 3/8 in. angle with bolts up to 7/8 in., and a 1/2 in. angle with 1 in. bolts.",
    "Un ángulo en columna HSS": "Single angle on an HSS column",
    "Placa pasante en columna HSS": "Through plate on an HSS column",
    "Filete en la cara plana": "Fillet on the flat face",
    "Ranura acampanada en las esquinas, SMAW o FCAW-S":
        "Flare-bevel groove at the corners, SMAW or FCAW-S",
    "Ranura acampanada en las esquinas, GMAW o FCAW-G":
        "Flare-bevel groove at the corners, GMAW or FCAW-G",
    "Corte con placa en columna HSS": "Shear tab on an HSS column",
    "Corte con placa pasante en columna HSS": "Shear through plate on an HSS column",
    "Corte con ángulo doble en columna HSS": "Double-angle shear on an HSS column",
    "Corte con un ángulo en columna HSS": "Single-angle shear on an HSS column",
    "sobre una columna HSS se calculan la placa simple convencional, la placa pasante, uno o dos "
    "ángulos soldados y los asientos soldados":
        "on an HSS column the program designs the conventional single plate, the through plate, "
        "one or two welded angles and the welded seats",
    "la placa pasante y el ángulo soldado van en una columna HSS":
        "the through plate and the welded angle go on an HSS column",
    "el filete de los ángulos a la columna HSS": "the fillet of the angles to the HSS column",
    "{n}{angle} × {length}, {grade}, ala {osl} soldada a la columna; l_ev = {lev}, l_eh = "
    "{leh_beam} en la viga":
        "{n}{angle} × {length}, {grade}, {osl} leg welded to the column; l_ev = {lev}, l_eh = "
        "{leh_beam} on the beam",
    "{electrode}, ranura acampanada de cada ángulo a la esquina del tubo ({process})":
        "{electrode}, flare-bevel groove from each angle to the corner of the tube ({process})",
    "{electrode}, filete de {size} en la punta y el borde inferior del ángulo":
        "{electrode}, {size} fillet along the toe and the bottom edge of the angle",
    "{electrode}, filete de {size} en la punta de cada ángulo":
        "{electrode}, {size} fillet along the toe of each angle",
    "{electrode}, filete de {size} a ambos lados de la placa, en las dos caras del tubo":
        "{electrode}, {size} fillet on both sides of the plate, at both faces of the tube",
    "SMAW o FCAW-S": "SMAW or FCAW-S",
    "GMAW o FCAW-G": "GMAW or FCAW-G",
    "{rows} en el alma de la viga (corte simple)": "{rows} in the beam web (single shear)",
    "{rows} en el alma de la viga (corte doble)": "{rows} in the beam web (double shear)",
    "Ángulo doble empernado al alma de la viga y soldado a la cara de una columna HSS":
        "Double angle bolted to the beam web and welded to the face of an HSS column",
    "Un ángulo empernado al alma de la viga y soldado a la cara de una columna HSS":
        "Single angle bolted to the beam web and welded to the face of an HSS column",
    "Con carga axial, la plastificación de la pared (AISC 360-22 §K1, con Q_f de la compresión y "
    "el momento de la columna) entra al veredicto.":
        "With axial load, the plastification of the wall (AISC 360-22 §K1, with Q_f from the "
        "compression and the moment of the column) counts in the verdict.",
    "El ala o el alma del apoyo se plastifica demasiado bajo la conexión: use un apoyo más "
    "grueso, un gramil menor (pernos más cerca del alma de la columna), una placa o ángulos más "
    "largos (reparten la carga) o una placa de refuerzo en el apoyo. En una columna HSS, la "
    "pared se plastifica bajo la conexión: use una HSS de pared más gruesa, una placa, un "
    "asiento o un rigidizador más largo, la placa pasante, o reduzca la carga de la columna.":
        "The flange or the web of the support yields too much under the connection: use a "
        "thicker support, a smaller gage (bolts closer to the column web), a longer plate or "
        "longer angles (they spread the load) or a reinforcing plate on the support. On an HSS "
        "column the wall yields under the connection: use an HSS with a thicker wall, a longer "
        "plate, seat or stiffener, the through plate, or reduce the load of the column.",
    "Los ángulos con sus filetes no caben en la cara plana de la columna HSS: use un ala más "
    "corta en el apoyo, una columna más ancha o suelde las puntas a las esquinas del tubo con "
    "ranura acampanada.":
        "The angles with their fillets do not fit on the flat face of the HSS column: use a "
        "shorter leg on the support, a wider column or weld the toes to the corners of the tube "
        "with flare-bevel grooves.",
    "Los ángulos no llegan a las esquinas del tubo: use un ala más larga en el apoyo o, si caben "
    "en la cara plana, suéldelos con filete.":
        "The angles do not reach the corners of the tube: use a longer leg on the support or, if "
        "they fit on the flat face, weld them with fillets.",
    "Aumente el filete o el largo de los ángulos; con ranura acampanada en las esquinas, use "
    "GMAW o FCAW-G, una pared más gruesa o ángulos más largos.":
        "Increase the fillet or the length of the angles; with flare-bevel grooves at the "
        "corners, use GMAW or FCAW-G, a thicker wall or longer angles.",
    "La cara de la columna HSS es esbelta y la placa simple no se permite en ella: use la placa "
    "pasante, otra cara del tubo o una pared más gruesa.":
        "The face of the HSS column is slender and the single plate is not allowed on it: use "
        "the through plate, another face of the tube or a thicker wall.",
    "La placa es más fuerte que el punzonado de la pared del tubo: use una placa más delgada o "
    "de menor F_y, una columna de pared más gruesa o la placa pasante.":
        "The plate is stronger than the punching of the tube wall: use a thinner plate or one "
        "with a lower F_y, a column with a thicker wall or the through plate.",
    "La placa con sus filetes no cabe en la cara plana del tubo: use una columna más ancha.":
        "The plate with its fillets does not fit on the flat face of the tube: use a wider "
        "column.",
    "La pared del tubo no resiste: use una columna HSS de pared más gruesa, una placa más larga "
    "o, con carga axial, la placa pasante, que la reparte en las dos caras.":
        "The wall of the tube is not enough: use an HSS column with a thicker wall, a longer "
        "plate or, with axial load, the through plate, which shares it between both faces.",
    "Aumente el filete de la placa pasante o el largo de la placa: cada cara del tubo toma la "
    "reacción y el par que equilibra la excentricidad.":
        "Increase the fillet of the through plate or the length of the plate: each face of the "
        "tube takes the reaction and the couple that balances the eccentricity.",
    "La columna HSS entra en el modelo: el tubo un ancho de la HSS (al menos media viga) arriba "
    "y abajo de la conexión, con el espesor de diseño y esquinas rectas (sin el radio de la "
    "esquina), en acero elastoplástico; la pared cargada recibe las soldaduras de la conexión. "
    "El extremo inferior está fijo y el superior baja lo que acorta la columna con N_c y M_c de "
    "cada combinación (sección plana, interpretación del programa), así que la pared trabaja con "
    "la compresión de la columna. Su deformación plástica se revisa y entra al veredicto. No "
    "incluye otras conexiones en el mismo nudo.":
        "The HSS column is part of the model: the tube one HSS width (at least half a beam "
        "depth) above and below the connection, with the design thickness and square corners "
        "(without the corner radius), in elastic-plastic steel; the loaded wall takes the welds "
        "of the connection. The lower end is fixed and the upper end moves down by the "
        "shortening of the column under N_c and M_c of each combination (plane section, program "
        "interpretation), so the wall works with the compression of the column. Its plastic "
        "strain is checked and counts in the verdict. It does not include other connections at "
        "the same joint.",
    "Solo carga vertical: no hay un procedimiento publicado para la carga axial en ángulos "
    "soldados.":
        "Vertical load only: there is no published procedure for axial load on welded angles.",
    "Modelo CalculiX: ángulos y viga elastoplásticos (hexaedros). Resortes rígidos unen al tubo "
    "la línea de cada soldadura; el resto del ala se apoya en la pared por contacto sin "
    "fricción. La fuerza y el par que recibe cada línea, con una distribución plástica en su "
    "largo, se revisan contra la soldadura. Los pernos del alma siguen la ley carga-deformación "
    "del Manual Parte 7 con la holgura horizontal de los agujeros.":
        "CalculiX model: elastic-plastic angles and beam (hexahedra). Stiff springs tie the line "
        "of each weld to the tube; the rest of the leg bears on the wall through frictionless "
        "contact. The force and the couple that each line takes, with a plastic distribution "
        "along it, are checked against the weld. The web bolts follow the load-deformation law "
        "of Manual Part 7 with the horizontal clearance of the holes.",
    "Placa en la cara de una columna HSS (Manual, pág. 10-95 a 10-99): la pared no puede ser "
    "esbelta y la placa debe fluir antes de punzonarla (ec. 10-10).":
        "Plate on the face of an HSS column (Manual, pp. 10-95 to 10-99): the wall cannot be "
        "slender and the plate must yield before it punches the wall (Eq. 10-10).",
    "ranura acampanada (flare bevel) entre la punta de cada ángulo y la esquina del tubo, con el "
    "proceso de los datos: la garganta depende de él":
        "flare-bevel groove between the toe of each angle and the corner of the tube, with the "
        "process of the data: the throat depends on it",
    "Placa pasante en una columna HSS y apernada al alma de la viga (Manual AISC 16.ª ed., Parte "
    "10, y Guía de Diseño 24, 2.ª ed.); resistencias según AISC 360-22.":
        "Through plate in an HSS column, bolted to the beam web (AISC Manual 16th ed., Part 10, "
        "and Design Guide 24, 2nd ed.); strengths per AISC 360-22.",
    "Ranura acampanada en las esquinas: garganta de la tabla J2.2 de AISC 360-22 con radio "
    "exterior 2t, según el proceso. La Guía de Diseño 24 (ejemplo 5.2) la calcula con la "
    "excentricidad hasta los pernos; en el modelo, puesta en la esquina recta del tubo, toma "
    "además el par de la reacción por el ala del apoyo, y suele gobernar.":
        "Flare-bevel groove at the corners: throat of AISC 360-22 Table J2.2 with an outside "
        "radius of 2t, by process. Design Guide 24 (Example 5.2) designs it with the "
        "eccentricity to the bolts; in the model, placed at the square corner of the tube, it "
        "also takes the couple of the reaction over the leg on the support, and it often governs.",
    "Placa pasante: cada cara del tubo toma la mitad de la carga axial y, por la excentricidad "
    "a, un par vertical entre las dos caras. Se revisan los filetes, la fluencia y la rotura por "
    "cortante de la pared en los bordes de la ranura. Se permite con pared esbelta.":
        "Through plate: each face of the tube takes half of the axial load and, from the "
        "eccentricity a, a vertical couple between both faces. The fillets and the shear "
        "yielding and rupture of the wall at the edges of the slot are checked. It is allowed "
        "with a slender wall.",
    "Modelo CalculiX de la placa pasante: las dos caras ranuradas, unidas a la placa por "
    "resortes rígidos en los bordes de la ranura. La fuerza y el par de cada línea de filetes se "
    "revisan con una distribución plástica en su largo.":
        "CalculiX model of the through plate: both slotted faces, tied to the plate by stiff "
        "springs at the edges of the slot. The force and the couple of each fillet line are "
        "checked with a plastic distribution along it.",
    "filete en la punta y en el borde inferior del ángulo, no en el superior":
        "fillet along the toe and the bottom edge of the angle, not along the top",
    "filete en la punta de cada ángulo, con un retorno corto arriba":
        "fillet along the toe of each angle, with a short return at the top",
    "Soldadura de taller a la columna HSS: {weld}. El talón no se suelda, para que las alas "
    "puedan doblarse al girar la viga.":
        "Shop weld to the HSS column: {weld}. The heel is not welded, so the legs can bend when "
        "the beam end rotates.",
    "Filetes en las puntas con la excentricidad del Manual (par por el ala del apoyo); los "
    "ángulos con sus filetes deben caber en la cara plana, B − 3t.":
        "Fillets at the toes with the eccentricity of the Manual (couple from the leg on the "
        "support); the angles with their fillets must fit on the flat face, B − 3t.",
    "Un solo ángulo (Manual, tabla 10-12): la soldadura en L toma la reacción con excentricidad "
    "en su plano. Los pernos se calculan sin excentricidad hasta 3 in del talón, como el Manual.":
        "Single angle (Manual, Table 10-12): the L-shaped weld takes the reaction with an "
        "in-plane eccentricity. The bolts are designed without eccentricity up to 3 in. from the "
        "heel, as in the Manual.",
    "Placa pasante: ranura en las dos caras de la columna HSS, placa pasada y soldada en taller "
    "con filete a ambos lados en las dos caras. La ranura no debe ser más ancha que lo que cubre "
    "el filete (AWS D1.1, abertura de raíz).":
        "Through plate: slot in both faces of the HSS column, plate passed through and shop "
        "welded with fillets on both sides at both faces. The slot must not be wider than what "
        "the fillet covers (AWS D1.1, root opening).",
    "Placas y ángulos en columnas HSS": "Plates and angles on HSS columns",
    "Convencional: una línea de pernos cerca del apoyo (a ≤ 3½ in). Extendida: una o dos líneas "
    "lejos del apoyo, típica al alma de una columna. Placa pasante y un ángulo: solo en una "
    "columna HSS":
        "Conventional: one line of bolts close to the support (a ≤ 3½ in). Extended: one or two "
        "lines far from the support, typical at a column web. Through plate and single angle: "
        "only on an HSS column",
    "La cara que recibe la conexión: la de ancho B o la de ancho H del perfil del catálogo":
        "The face that takes the connection: the one of width B or the one of width H of the "
        "catalogue shape",
    "Perfil L del catálogo AISC; si son dos, son iguales":
        "L shape of the AISC catalogue; if there are two, they are the same",
    "Filete si los ángulos caben en la cara plana; ranura acampanada si las alas llegan a las "
    "esquinas de un tubo angosto":
        "Fillet if the angles fit on the flat face; flare-bevel groove if the legs reach the "
        "corners of a narrow tube",
    "En la punta de cada ángulo; con un solo ángulo, también en su borde inferior":
        "Along the toe of each angle; with a single angle, also along its bottom edge",
    "Casos de carga de servicio en el extremo de la viga: las combinaciones ASCE 7 (LRFD o ASD) "
    "se generan de sus tipos y se pueden editar o agregar propias. V es la reacción vertical y P "
    "la carga axial, positiva en compresión. En una columna HSS, N columna es la compresión de "
    "la columna y M columna su momento que comprime la cara de la conexión (parámetro Q_f). Un "
    "número sin unidad se toma en las unidades del proyecto.":
        "Service load cases at the end of the beam: the ASCE 7 combinations (LRFD or ASD) are "
        "generated from their types and can be edited or added to. V is the vertical reaction "
        "and P the axial load, positive in compression. On an HSS column, N column is the "
        "compression of the column and M column its moment that compresses the face of the "
        "connection (parameter Q_f). A number without a unit is taken in the units of the "
        "project.",
    "Viga con placa simple soldada a la cara de una columna HSS rectangular o cuadrada. AISC "
    "360-22, Manual 16.ª ed. y Guía de Diseño 24: esbeltez y punzonado de la pared; carga axial "
    "con la carga de la columna; modelo CalculiX del tubo y giro requerido.":
        "Beam with a single plate welded to the face of a rectangular or square HSS column. AISC "
        "360-22, Manual 16th ed. and Design Guide 24: slenderness and punching of the wall; "
        "axial load with the load of the column; CalculiX model of the tube and required "
        "rotation.",
    "Viga con placa que atraviesa una columna HSS y se suelda a sus dos caras, para paredes "
    "esbeltas o más carga axial. AISC 360-22 y Guía de Diseño 24: filetes y pared en las dos "
    "caras; modelo CalculiX con el tubo ranurado.":
        "Beam with a plate that goes through an HSS column and is welded to both of its faces, "
        "for slender walls or more axial load. AISC 360-22 and Design Guide 24: fillets and wall "
        "at both faces; CalculiX model with the slotted tube.",
    "Viga con dos ángulos empernados a su alma y soldados a una columna HSS, con filetes en la "
    "cara plana o ranura acampanada en las esquinas. AISC 360-22, Manual 16.ª ed. y Guía de "
    "Diseño 24; modelo CalculiX del tubo.":
        "Beam with two angles bolted to its web and welded to an HSS column, with fillets on the "
        "flat face or flare-bevel grooves at the corners. AISC 360-22, Manual 16th ed. and "
        "Design Guide 24; CalculiX model of the tube.",
    "Viga con un ángulo empernado a su alma y soldado a la cara de una columna HSS. AISC 360-22 "
    "y Manual 16.ª ed., tabla 10-12; modelo CalculiX del tubo.":
        "Beam with one angle bolted to its web and welded to the face of an HSS column. AISC "
        "360-22 and Manual 16th ed., Table 10-12; CalculiX model of the tube.",
    "Corte simple con placa en columna HSS": "Simple shear with plate on an HSS column",
    "Corte simple con placa pasante en columna HSS":
        "Simple shear with through plate on an HSS column",
    "Corte simple con ángulo doble en columna HSS":
        "Simple shear with double angle on an HSS column",
    "Corte simple con un ángulo en columna HSS": "Simple shear with single angle on an HSS column",
    "Conexión a corte con placa pasante": "Shear connection with through plate",
    "Conexión a corte con un ángulo": "Shear connection with single angle",
    "Columna HSS con ranura en las dos caras para la placa pasante.":
        "HSS column with a slot in both faces for the through plate.",
    "los ángulos soldados a las esquinas del tubo: el nudo libre no tiene la ranura acampanada":
        "the angles welded to the corners of the tube: the free joint does not have the "
        "flare-bevel groove",
    "Soldadura a la columna HSS": "Weld to the HSS column",
    "Filete a la columna HSS": "Fillet to the HSS column",
    "Solo con el ala apernada al apoyo": "Only with the leg bolted to the support",
    "Ángulos a las esquinas del tubo": "Angles to the corners of the tube",
    "Ángulo al apoyo": "Angle to the support",
    "Borde inferior del ángulo al apoyo": "Bottom edge of the angle to the support",
    "Placa a la cara posterior": "Plate to the back face",
    "Placa pasante": "Through plate",
}
