# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""English texts of the free joint."""

from __future__ import annotations

__all__ = ["FREE_JOINT"]

FREE_JOINT: dict[str, str] = {
    " Carga crítica elástica de pandeo: {a} veces la carga.":
        " Critical elastic buckling load: {a} times the load.",
    " en {s} s. Deformación plástica máxima {e} %.": " in {s} s. Largest plastic strain {e} %.",
    ", con el borde cepillado para apoyar por contacto": ", with the edge finished to bear",
    ", desde {start} del extremo": ", from {start} off the end",
    ", excentricidad y = {y}, z = {z}": ", eccentricity y = {y}, z = {z}",
    ", giro {r}°": ", turn {r}°",
    ", h_ef = {h}, A_brg = {a}": ", h_ef = {h}, A_brg = {a}",
    ", separación {gap}": ", spacing {gap}",
    ", {length} por borde": ", {length} on each edge",
    "0: (F_y + F_u)/(2 F_y), hasta 1.2. En una WUF-W es 1.4":
        "0: (F_y + F_u)/(2 F_y), up to 1.2. In a WUF-W it is 1.4",
    "1 en concreto de peso normal": "1 in normal weight concrete",
    "; mortero de {t}": "; grout of {t}",
    "; sin cortante": "; no shear",
    "; toman cortante": "; they take shear",
    "<b>Barra</b>": "<b>Member</b>",
    "<b>Lo que llega al nudo</b> (ejes del nudo)":
        "<b>What reaches the node</b> (axes of the joint)",
    "A la cara de": "To the face of",
    "A lo largo de la barra. Vacío: casi hasta su extremo":
        "Along the member. Empty: almost up to its end",
    "A lo largo de la viga: media columna más S_h de AISC 358-22":
        "Along the beam: half the column plus S_h of AISC 358-22",
    "A media longitud: el talón de un ángulo, la espalda de un canal, la cara exterior del ala "
    "de una T o el centro de un W o un tubo":
        "At half its length: the heel of an angle, the back of a channel, the outer face of the "
        "flange of a tee or the centre of a W or a tube",
    "ACI 318-19 §17.10: 0.75 de la resistencia del concreto en las combinaciones donde el sismo "
    "pasa del 20 %":
        "ACI 318-19 §17.10: 0.75 of the strength of the concrete in the combinations where the "
        "earthquake is over 20 %",
    "AISC 341-22 y AISC 358-22": "AISC 341-22 and AISC 358-22",
    "AISC 341-22 §E2.6c y §E3.6c piden que la conexión de un IMF o de un SMF esté precalificada "
    "o ensayada: este modelo no lo reemplaza. Los límites de medidas de AISC 358-22 se verifican "
    "en la conexión del catálogo.":
        "AISC 341-22 §E2.6c and §E3.6c ask for the connection of an IMF or of an SMF to be "
        "prequalified or tested: this model does not replace it. The limits of sizes of AISC "
        "358-22 are checked in the connection of the catalogue.",
    "AISC 360-22 (Capítulo J y Apéndice 1), Manual de AISC 16.ª ed. (Partes 7 y 8) y EN 1993-1-5 "
    "(Anexo C)":
        "AISC 360-22 (Chapter J and Appendix 1), AISC Manual 16th ed. (Parts 7 and 8) and EN "
        "1993-1-5 (Annex C)",
    "AISC 360-22 (Capítulo J y Apéndice 1), Manual de AISC 16.ª ed. (Partes 7 y 8), EN 1993-1-5 "
    "(Anexo C), ACI 318-19 (Capítulo 17) y Guía de Diseño 1 de AISC":
        "AISC 360-22 (Chapter J and Appendix 1), AISC Manual 16th ed. (Parts 7 and 8), EN "
        "1993-1-5 (Annex C), ACI 318-19 (Chapter 17) and AISC Design Guide 1",
    "Acero de la llave de cortante": "Steel of the shear lug",
    "Acero del ancla en cortante": "Steel of the anchor in shear",
    "Acero del ancla en tracción": "Steel of the anchor in tension",
    "Agrande o engruese la placa, para que la compresión se reparta, o use un concreto de mayor "
    "resistencia o con los bordes más lejos.":
        "Make the plate larger or thicker, so that the compression spreads, or use a stronger "
        "concrete or one with its edges farther.",
    "Agregue pernos o aumente su diámetro: llevan tracción y cortante a la vez. Los de la zona "
    "comprimida pueden tomar más cortante.":
        "Add bolts or increase their diameter: they take tension and shear together. Those of "
        "the compression zone can take more shear.",
    "Agregue pernos, aumente su diámetro o use un grado mayor o la rosca fuera del plano de "
    "corte (X).":
        "Add bolts, increase their diameter or use a higher grade or threads excluded from the "
        "shear plane (X).",
    "Agujeros estándar de la Tabla J3.3, sin agrandarlos en obra.":
        "Standard holes of Table J3.3, not enlarged on site.",
    "Al cambiar a una propia, empieza con las medidas del perfil elegido":
        "When it changes to one of your own, it starts with the sizes of the chosen shape",
    "Ala +z": "+z flange",
    "Ala en y, b": "Leg along y, b",
    "Ala en z, a": "Leg along z, a",
    "Ala que se inclina": "Flange that slopes",
    "Ala y alma": "Flange and web",
    "Ala −z": "−z flange",
    "Alargue el filete hasta cuatro veces su cateto, o reduzca el cateto.":
        "Lengthen the fillet to four times its leg, or reduce the leg.",
    "Aleje el empalme de las alas de la viga.":
        "Move the splice away from the flanges of the beam.",
    "Aleje el empalme hasta que quede fuera de la zona protegida.":
        "Move the splice until it is outside the protected zone.",
    "Aleje el extremo del arriostre de los bordes sujetos de la cartela, o use una cartela más "
    "delgada.":
        "Move the end of the brace away from the held edges of the gusset, or use a thinner "
        "gusset.",
    "Aleje el perno del borde o agrande la pieza hasta la distancia de la Tabla J3.4.":
        "Move the bolt away from the edge or enlarge the piece to the distance of Table J3.4.",
    "Aleje la llave del borde del concreto o hágala más profunda.":
        "Move the lug away from the edge of the concrete or make it deeper.",
    "Aleje las anclas del borde hacia el que empuja el cortante, use una llave o dé el cortante "
    "a un refuerzo de anclaje, que se diseña aparte.":
        "Move the anchors away from the edge that the shear pushes to, use a lug or give the "
        "shear to anchor reinforcement, which is designed apart.",
    "Aleje las anclas del borde o aumente el área de apoyo de su cabeza.":
        "Move the anchors away from the edge or increase the bearing area of their head.",
    "Aleje las anclas del borde: su cabeza no queda con el recubrimiento mínimo.":
        "Move the anchors away from the edge: their head does not have the minimum cover.",
    "Alto (en v)": "Height (along v)",
    "Altura d": "Depth d",
    "Altura de entrepiso H": "Story height H",
    "Altura del empalme sobre las alas de la viga":
        "Height of the splice over the flanges of the beam",
    "Altura libre de la columna": "Clear height of the column",
    "Altura variable": "Variable depth",
    "Ancho (en u)": "Width (along u)",
    "Ancho b": "Width b",
    "Ancho de las alas b_f": "Width of the flanges b_f",
    "Ancho del ala +z, b_1": "Width of the +z flange, b_1",
    "Ancho del ala −z, b_2": "Width of the −z flange, b_2",
    "Anclas dúctiles a tracción": "Anchors ductile in tension",
    "Anclas en el concreto": "Anchors in the concrete",
    "Aplastamiento del concreto": "Bearing of the concrete",
    "Aplastamiento del concreto contra la llave": "Bearing of the lug on the concrete",
    "Aplastamiento en el agujero": "Bearing at the hole",
    "Apoya en": "Bears on",
    "Arandela": "Washer",
    "Arrancamiento del concreto en cortante": "Concrete breakout in shear",
    "Arrancamiento del concreto en tracción": "Concrete breakout in tension",
    "Arrancamiento del concreto por la llave": "Concrete breakout by the lug",
    "Arriostre de un OCBF": "Brace of an OCBF",
    "Arriostre de un SCBF": "Brace of an SCBF",
    "Articulados": "Pinned",
    "Aumente el alto o el espesor de la pieza, o use pernos de menor diámetro.":
        "Increase the depth or the thickness of the piece, or use bolts of smaller diameter.",
    "Aumente el ancho o el espesor de la pieza, o ponga menos pernos en cada fila.":
        "Increase the width or the thickness of the piece, or use fewer bolts in each row.",
    "Aumente el cateto (o la garganta) o el largo de la soldadura, suelde por los dos lados o "
    "rigidice la pieza que la recibe.":
        "Increase the leg (or the throat) or the length of the weld, weld at both sides or "
        "stiffen the piece that takes it.",
    "Aumente el cateto de los filetes de la cartela o use penetración completa.":
        "Increase the leg of the fillets of the gusset or use complete penetration.",
    "Aumente el cateto o el ancho de la llave, o use penetración completa.":
        "Increase the leg or the width of the lug, or use complete penetration.",
    "Aumente el diámetro o el grado, agregue pernos o acérquelos a la pieza que tira. Una placa "
    "más gruesa reduce el efecto de palanca.":
        "Increase the diameter or the grade, add bolts or bring them closer to the piece that "
        "pulls. A thicker plate reduces prying.",
    "Aumente el diámetro o el número de anclas, o dé el cortante a una llave.":
        "Increase the diameter or the number of anchors, or give the shear to a lug.",
    "Aumente el diámetro, el grado o el número de anclas, o aléjelas del eje para que tomen el "
    "momento con menos fuerza.":
        "Increase the diameter, the grade or the number of anchors, or move them away from the "
        "axis so that they take the moment with less force.",
    "Aumente el espesor de la pieza en el agujero, el diámetro o el número de pernos.":
        "Increase the thickness of the piece at the hole, the diameter or the number of bolts.",
    "Aumente el espesor de la pieza, agregue rigidizadores donde se concentra la deformación "
    "plástica o reparta la fuerza en más longitud de soldadura o más pernos. Si es de una barra, "
    "use un perfil de alma o alas más gruesas o placas de refuerzo.":
        "Increase the thickness of the piece, add stiffeners where the plastic strain "
        "concentrates or spread the force over more weld length or more bolts. If it belongs to "
        "a member, use a shape with thicker web or flanges or reinforcing plates.",
    "Aumente el espesor o el ancho de la llave, o reduzca su profundidad.":
        "Increase the thickness or the width of the lug, or reduce its depth.",
    "Aumente el área de apoyo de la cabeza, con una tuerca mayor o una placa soldada a ella, o "
    "la resistencia del concreto.":
        "Increase the bearing area of the head, with a larger nut or a plate welded to it, or "
        "the strength of the concrete.",
    "Aumente la distancia del perno al borde o al agujero siguiente en la dirección de la "
    "fuerza, o el espesor de la pieza.":
        "Increase the distance from the bolt to the edge or to the next hole in the direction of "
        "the force, or the thickness of the piece.",
    "Aumente la garganta efectiva de la soldadura o use penetración completa.":
        "Increase the effective throat of the weld or use complete penetration.",
    "Aumente la garganta: AISC 341-22 §D2.5b pide el doble de lo que tira de la soldadura de "
    "penetración parcial.":
        "Increase the throat: AISC 341-22 §D2.5b asks for twice what pulls on the partial "
        "penetration weld.",
    "Aumente la profundidad de las anclas o la separación a los bordes, o use un diámetro menor: "
    "el concreto tiene que resistir más que el acero.":
        "Increase the depth of the anchors or their distance to the edges, or use a smaller "
        "diameter: the concrete must be stronger than the steel.",
    "Aumente la profundidad de las anclas, sepárelas entre sí y de los bordes, o dé la tracción "
    "a un refuerzo de anclaje, que se diseña aparte.":
        "Make the anchors deeper, space them farther from each other and from the edges, or give "
        "the tension to anchor reinforcement, which is designed apart.",
    "Aumente la profundidad o la separación de las anclas.":
        "Increase the depth or the spacing of the anchors.",
    "Aumente las distancias al borde, la separación entre pernos, su número en la dirección de "
    "la fuerza o el espesor de la pieza.":
        "Increase the edge distances, the spacing of the bolts, their number in the direction of "
        "the force or the thickness of the piece.",
    "Aviso: las cargas dadas para la barra que sostiene el nudo no cierran el equilibrio en "
    "{names}. El modelo usa las de las demás barras.":
        "Warning: the loads given for the member that holds the joint do not balance the others "
        "in {names}. The model uses those of the other members.",
    "Bajo el mortero. Apoya hasta dos espesores (ACI 318-19 §17.11.2.1.1)":
        "Under the grout. It bears down to two thicknesses (ACI 318-19 §17.11.2.1.1)",
    "Barra que se corta": "Member to cut",
    "Barras en la posición, la dirección y la excentricidad de los datos: otra excentricidad "
    "cambia las fuerzas de la unión.":
        "Members at the position, direction and eccentricity of the data: another eccentricity "
        "changes the forces of the joint.",
    "Barras que fluyen por diseño sísmico: el modelo les da su resistencia esperada y no "
    "verifica su deformación plástica, porque es la que el sistema busca. No reproduce los "
    "ciclos del sismo ni la fractura.":
        "Members that yield by seismic design: the model gives them their expected strength and "
        "does not check their plastic strain, because it is what the system looks for. It does "
        "not reproduce the cycles of the earthquake or fracture.",
    "Barras que llegan al nudo. Al menos una lo sostiene.":
        "Members that meet at the node. At least one holds the joint.",
    "Bloque de cortante": "Block shear",
    "Bloque de cortante y secciones netas de un grupo regular":
        "Block shear and net sections of a regular group",
    "Borde cepillado: apoya por contacto": "Edge finished to bear",
    "Bordes": "Edges",
    "Bordes que apoyan por contacto: cortados a escuadra y cepillados o fresados, en contacto "
    "pleno con la otra pieza (AISC 360-22 §M2.6).":
        "Edges in bearing: cut square and milled, in full contact with the other piece (AISC "
        "360-22 §M2.6).",
    "Cajón de placas": "Box of plates",
    "Canal": "Channel",
    "Cara de la placa": "Face of the plate",
    "Cara de la placa que toca el concreto": "Face of the plate that touches the concrete",
    "Carga crítica elástica de pandeo": "Critical elastic buckling load",
    "Cartela del arriostre": "Gusset of the brace",
    "Cateto": "Leg",
    "Cateto de sus dos filetes": "Leg of its two fillets",
    "Cateto máximo del filete": "Maximum leg of the fillet",
    "Cateto mínimo del filete": "Minimum leg of the fillet",
    "Centro del grupo: u": "Centre of the group: u",
    "Centro del grupo: v": "Centre of the group: v",
    "Centro: u": "Centre: u",
    "Centro: v": "Centre: v",
    "Centro: x": "Centre: x",
    "Centro: y": "Centre: y",
    "Centro: z": "Centre: z",
    "Centroide": "Centroid",
    "Ciego": "Blind",
    "Cierra": "Balanced",
    "Columna empalmada de un SMF": "Spliced column of an SMF",
    "Columna empalmada del sistema sísmico": "Spliced column of the seismic system",
    "Columna fuerte y viga débil": "Strong column and weak beam",
    "Columnas (en u)": "Columns (along u)",
    "Combinaciones sin resolver": "Unsolved combinations",
    "Compresión de la columna": "Compression of the column",
    "Compresión en el concreto": "Compression in the concrete",
    "Con 0 el alma queda en un plano vertical": "With 0 the web is in a vertical plane",
    "Con el eje de la barra, hacia la otra ala":
        "With the axis of the member, towards the other flange",
    "Con refuerzo suplementario": "With supplementary reinforcement",
    "Con su resistencia esperada": "With their expected strength",
    "Con tuerca": "With nut",
    "Con él, el programa agrega las combinaciones con la fuerza que la barra entrega al fluir y "
    "los requisitos de AISC 341-22":
        "With it, the program adds the combinations with the force that the member delivers when "
        "it yields and the requirements of AISC 341-22",
    "Concreto fisurado en servicio": "Concrete cracked in service",
    "Concreto: elástico, sin fisuras y sin su refuerzo. Las anclas son resortes sin adherencia "
    "de la placa a su cabeza; solo tiran, y toman cortante si los datos lo dicen. La placa se "
    "despega del concreto donde no hay compresión.":
        "Concrete: elastic, without cracks and without its reinforcement. The anchors are "
        "springs without bond from the plate to their head; they only pull, and take shear if "
        "the data say so. The plate leaves the concrete where there is no compression.",
    "Conexión precalificada de AISC 358": "Prequalified connection of AISC 358",
    "Contorno por vértices": "Outline by its corners",
    "Contra la placa. Vacío: soldadura de penetración completa":
        "Against the plate. Empty: complete penetration weld",
    "Convertir en nudo libre": "Convert to free joint",
    "Copia la conexión seleccionada como nudo libre, con sus piezas y cargas, para cambiar lo "
    "que su tipo no permite":
        "Copies the selected connection as a free joint, with its pieces and loads, to change "
        "what its type does not let change",
    "Cortante de gravedad en la rótula": "Shear of the gravity load at the hinge",
    "Cortante en el perno": "Bolt shear",
    "Cortante por fricción bajo la placa": "Shear by friction under the plate",
    "Cortante que no llega al concreto": "Shear that does not reach the concrete",
    "Cortar con": "Cut with",
    "Corte": "Cut",
    "Corte en el ancla": "Shear in the anchor",
    "Corte en el perno": "Bolt shear",
    "Cortes, placas, pernos y soldaduras, en orden": "Cuts, plates, bolts and welds, in order",
    "Curva fuerza-desplazamiento de {member}, {force}":
        "Force-displacement curve of {member}, {force}",
    "Curva momento-giro de {member}, {force}": "Moment-rotation curve of {member}, {force}",
    "Curva momento-giro o fuerza-desplazamiento de cada barra":
        "Moment-rotation or force-displacement curve of each member",
    "Curva, 8 t (6 t si hay un solo borde soldado)": "Curved, 8 t (6 t with a single welded edge)",
    "Curvas de las barras con CalculiX": "Curves of the members with CalculiX",
    "Curvatura inicial de pandeo": "Initial bow for buckling",
    "Cómo se describe un nudo con barras y operaciones (F1 en un campo abre su sección)":
        "How to describe a joint with members and operations (F1 in a field opens its section)",
    "Datos del fabricante": "Data of the manufacturer",
    "De 1.2D + f1 L + 0.2S. Vacío: el de las combinaciones":
        "Of 1.2D + f1 L + 0.2S. Empty: that of the combinations",
    "De dónde sale": "Where it comes from",
    "De la cara de la columna al empalme": "From the face of the column to the splice",
    "De la cara del concreto a la cara de la cabeza que apoya":
        "From the face of the concrete to the bearing face of the head",
    "De u hacia v": "From u towards v",
    "Deformación del filete": "Deformation of the fillet",
    "Deformación del perno y su agujero": "Deformation of the bolt and its hole",
    "Deformación plástica de la pieza": "Plastic strain of the piece",
    "Deformación plástica equivalente: máx. {e} % en {piece}":
        "Equivalent plastic strain: max. {e} % in {piece}",
    "Del catálogo de AISC": "Of the AISC catalogue",
    "Del centro de la placa al borde +u": "From the centre of the plate to the +u edge",
    "Del centro de la placa al borde +v": "From the centre of the plate to the +v edge",
    "Del centro de la placa al borde −u": "From the centre of the plate to the −u edge",
    "Del centro de la placa al borde −v": "From the centre of the plate to the −v edge",
    "Del eje de la barra al borde inferior": "From the axis of the member to the bottom edge",
    "Del eje de la barra al borde superior": "From the axis of the member to the top edge",
    "Del eje de la barra al nudo": "From the axis of the member to the node",
    "Del extremo de las alas al principio del corte":
        "From the end of the flanges to the start of the cut",
    "Del fabricante, por perno": "From the manufacturer, per bolt",
    "Del fabricante, por perno. Vacío: no se verifica":
        "From the manufacturer, per bolt. Empty: it is not checked",
    "Desde el centro de la placa": "From the centre of the plate",
    "Desde el eje x del nudo hacia el eje y": "From the x axis of the joint towards the y axis",
    "Desde el extremo del alma, a lo largo de la barra":
        "From the end of the web, along the member",
    "Desde el extremo del tubo, a lo largo de él. En un tubo continuo no se usa: la placa abre "
    "las paredes que atraviesa":
        "From the end of the tube, along it. It is not used in a continuous tube: the plate "
        "opens the walls that it goes through",
    "Desde el nudo, a lo largo de la barra; antes queda un tramo recto":
        "From the node, along the member; a straight stretch remains before it",
    "Desde el talón, en el eje y de la barra": "From the heel, along the y axis of the member",
    "Desde el talón, en el eje z de la barra": "From the heel, along the z axis of the member",
    "Desde la cara de la columna": "From the face of the column",
    "Desde la cara exterior del ala o, si el ala queda, desde su cara interior":
        "From the outer face of the flange or, when the flange stays, from its inner face",
    "Desgarre en el agujero": "Tearout at the hole",
    "Desplazamiento del extremo de la barra [mm]": "Displacement of the end of the member [mm]",
    "Desprendimiento lateral del concreto": "Side-face blowout of the concrete",
    "Desprendimiento por palanca (pryout)": "Pryout of the concrete",
    "Detrás del nudo solo hay barra si es continua":
        "There is a member behind the node only when it is continuous",
    "Dirección de lo que queda": "Direction of what remains",
    "Dirección de su eje z": "Direction of its z axis",
    "Dirección de su largo": "Direction of its length",
    "Dirección en planta (°)": "Direction in plan (°)",
    "Diseño sísmico de las anclas": "Seismic design of the anchors",
    "Disposición de pernos y soldaduras": "Layout of bolts and welds",
    "Distancia a": "Distance a",
    "Distancia entre rótulas L_h": "Distance between hinges L_h",
    "Distancia mínima del ancla al borde del concreto":
        "Minimum distance from the anchor to the edge of the concrete",
    "Distancia mínima del perno al borde": "Minimum edge distance of the bolt",
    "Distancia, a lo largo de la barra, de la sección donde se dan sus fuerzas. Vacío: en el nudo":
        "Distance along the member to the section where its forces are given. Empty: at the node",
    "Diámetro exterior D": "Outside diameter D",
    "Diámetro máximo del perno de cabeza": "Maximum diameter of the headed stud",
    "Diámetro o lado. Vacío: la de la Tabla 14-2 del Manual AISC":
        "Diameter or side. Empty: that of AISC Manual Table 14-2",
    "Dos o más, paralelas y en contacto. Un perno puede atravesar un tubo de lado a lado: marque "
    "sus dos paredes":
        "Two or more, parallel and in contact. A bolt can go through a tube from side to side: "
        "tick its two walls",
    "Ductilidad de las paredes o alas": "Ductility of the walls or flanges",
    "Ductilidad del alma": "Ductility of the web",
    "Dé a las anclas al menos 2.5 veces la profundidad de la llave.":
        "Give the anchors at least 2.5 times the depth of the lug.",
    "Dé a las anclas al menos ocho diámetros de longitud libre, sin adherencia, o elija las "
    "fuerzas con Ω0 en el diseño sísmico del concreto.":
        "Give the anchors at least eight diameters of free length, without bond, or choose the "
        "forces with Ω0 in the seismic design of the concrete.",
    "Dé el cortante a las anclas o a una llave: la fricción no alcanza con la compresión de esta "
    "combinación.":
        "Give the shear to the anchors or to a lug: friction is not enough with the compression "
        "of this combination.",
    "Efecto de palanca: está en la tracción de los pernos del modelo.":
        "Prying action: it is in the bolt tension of the model.",
    "Eje de los datos": "Axis of the data",
    "Eje u": "Axis u",
    "Eje v": "Axis v",
    "Eje z": "z axis",
    "El acero del ancla antes que el concreto": "The steel of the anchor before the concrete",
    "El ala larga de un ángulo va del talón hacia aquí":
        "The long leg of an angle goes from the heel this way",
    "El arriostre se pandea fuera del plano y la cartela tiene que poder doblarse ahí":
        "The brace buckles out of the plane and the gusset must be able to bend there",
    "El de diseño: en un tubo A500 es 0.93 veces el nominal":
        "The design one: in an A500 tube it is 0.93 times the nominal one",
    "El de la barra": "That of the member",
    "El extremo de una barra se mueve o gira en el sentido de su carga mayor, sin otras cargas y "
    "sin factores, hasta pasar la resistencia de la unión. Describe el comportamiento, no la "
    "resistencia de diseño. Del giro y del desplazamiento axial se descuenta lo elástico de la "
    "barra; incluyen lo que se deforma la barra que sostiene el nudo. K_i es la secante a un "
    "tercio del máximo.":
        "The end of a member moves or turns in the sense of its largest load, without other "
        "loads and without factors, until the strength of the joint is passed. It describes the "
        "behaviour, not the design strength. The elastic part of the member is taken off the "
        "rotation and the axial displacement; both include what the member that holds the joint "
        "deforms. K_i is the secant at a third of the maximum.",
    "El filete llegó a su resistencia en una parte de su largo: aumente su cateto o su largo, o "
    "rigidice la pieza que lo recibe para que la fuerza se reparta.":
        "The fillet reached its strength over part of its length: increase its leg or its "
        "length, or stiffen the piece that receives it so that the force spreads.",
    "El grupo llegó a su resistencia: agregue pernos o aumente su diámetro, o el espesor de la "
    "pieza si limita el aplastamiento.":
        "The group reached its strength: add bolts or increase their diameter, or the thickness "
        "of the piece if bearing governs.",
    "El límite de deformación plástica de 5 % es el de EN 1993-1-5 §C.8: AISC 360-22 no da un "
    "valor. Se compara con el promedio en un círculo de 12.5 mm de radio, que cambia menos con "
    "el tamaño de la malla que el valor máximo.":
        "The 5 % limit of plastic strain is that of EN 1993-1-5 §C.8: AISC 360-22 gives no "
        "value. It is compared with the average in a circle of 12.5 mm radius, which changes "
        "less with the size of the mesh than the largest value.",
    "El límite de hundimiento de la pared de un tubo, 3 % de su ancho, es el del IIW y de "
    "CIDECT: AISC 360-22 no da un valor.":
        "The limit of the dent of the wall of a tube, 3 % of its width, is that of IIW and "
        "CIDECT: AISC 360-22 gives no value.",
    "El modelo CalculiX no se resolvió: {error}": "The CalculiX model was not solved: {error}",
    "El modelo no alcanzó toda la carga: la unión no la resiste o una pieza queda suelta. Mire "
    "la deformada, refuerce lo que más se deforma y revise que cada barra tenga sujetas las "
    "direcciones en que no trae fuerza.":
        "The model did not reach the full load: the joint does not resist it or a piece is "
        "loose. Look at the deformed shape, reinforce what deforms most and review that each "
        "member is held in the directions in which it brings no force.",
    "El nombre no puede estar vacío, repetirse ni llevar puntos.":
        "The name cannot be empty, repeated or have full stops.",
    "El nudo libre no incluye lo siguiente. Revíselo antes de calcular:":
        "The free joint does not include the following. Review it before calculating:",
    "El nudo: x e y horizontales, z hacia arriba. Una barra: x a lo largo, alejándose del nudo; "
    "z en el plano de su alma":
        "The joint: x and y horizontal, z up. A member: x along it, away from the node; z in the "
        "plane of its web",
    "El otro": "The other one",
    "El que sigue detrás": "The one that goes on behind",
    "El sentido decide a qué lado queda el ala en y: es el producto de z por el largo":
        "Its sense tells the side of the leg along y: it is the product of z times the length",
    "Empalme fuera de la zona protegida": "Splice outside the protected zone",
    "Empalme para R_y F_y Z de la viga": "Splice for R_y F_y Z of the beam",
    "Empieza a": "Starts at",
    "Empieza un nudo libre con las barras, placas, pernos, soldaduras y cargas de este tipo, "
    "para cambiar después lo que haga falta.":
        "Starts a free joint with the members, plates, bolts, welds and loads of this type, to "
        "change later whatever is needed.",
    "Empotrados": "Fixed",
    "En cada borde, desde ahí. Vacío: hasta su otro extremo":
        "On each edge, from there. Empty: up to its other end",
    "En cada borde, desde su extremo más cercano al nudo. Vacío: nada":
        "On each edge, from its end closest to the node. Empty: none",
    "En las otras direcciones el extremo de la barra queda sujeto, como lo sujeta el resto de la "
    "estructura":
        "In the other directions the end of the member is held, as the rest of the structure "
        "holds it",
    "En orden, alrededor de la placa": "In order, around the plate",
    "Engruese el alma de la columna o su placa de refuerzo, o fíjela al alma con soldaduras de "
    "tapón.":
        "Thicken the web of the column or its doubler plate, or fix it to the web with plug "
        "welds.",
    "Ensanche o engruese la llave: apoya hasta dos espesores bajo la cara del concreto, y más "
    "profundidad no ayuda.":
        "Make the lug wider or thicker: it bears down to two thicknesses under the face of the "
        "concrete, and more depth does not help.",
    "Entre las espaldas del ángulo doble. Vacío: la de su designación":
        "Between the backs of the double angle. Empty: that of its label",
    "Esbeltez del arriostre": "Slenderness of the brace",
    "Espesor de la zona de panel": "Thickness of the panel zone",
    "Espesor de las alas t_f": "Thickness of the flanges t_f",
    "Espesor de las placas ±y, t_2": "Thickness of the ±y plates, t_2",
    "Espesor de las placas ±z, t_1": "Thickness of the ±z plates, t_1",
    "Espesor del ala +z, t_1": "Thickness of the +z flange, t_1",
    "Espesor del ala −z, t_2": "Thickness of the −z flange, t_2",
    "Espesor del alma t_w": "Thickness of the web t_w",
    "Espesor t": "Thickness t",
    "Espesor. Vacío: sin mortero": "Thickness. Empty: no grout",
    "Esquina": "Corner",
    "Estados límite sin fórmula: dependen solo del modelo":
        "Limit states without a formula: they depend on the model alone",
    "Excentricidad en y": "Eccentricity along y",
    "Excentricidad en z": "Eccentricity along z",
    "Extracción del ancla": "Pullout of the anchor",
    "FEM: carga alcanzada por el modelo": "FEM: load reached by the model",
    "FEM: la barra entregó toda su resistencia": "FEM: the member gave all its strength",
    "Faltan combinaciones por resolver con CalculiX: sin su modelo no están verificadas.":
        "There are combinations still to be solved with CalculiX: without their model they are "
        "not checked.",
    "Faltan por resolver con CalculiX: {names}. El nudo no puede darse por bueno hasta "
    "resolverlas.":
        "Still to be solved with CalculiX: {names}. The joint cannot be accepted until they are "
        "solved.",
    "Filas (en v)": "Rows (along v)",
    "Filetes del cateto y el largo de los datos en todos los bordes indicados, según AWS D1.1, "
    "con inspección visual.":
        "Fillets with the leg and the length of the data on all the edges indicated, to AWS "
        "D1.1, with visual inspection.",
    "Fluencia de la pared del tubo, por fórmula": "Yielding of the wall of the tube, by formula",
    "Fluencia y mecanismos de placas, alas y almas, incluida el alma de una columna entre las "
    "alas de una viga: deformación plástica con la fluencia reducida.":
        "Yielding and mechanisms of plates, flanges and webs, including the web of a column "
        "between the flanges of a beam: plastic strain with the reduced yield stress.",
    "Fluencia y rotura del metal base junto a las soldaduras. El modelo lo limita con la "
    "fluencia: en los aceros del programa 0.90 F_y es menor que 0.75 F_u.":
        "Yielding and rupture of the base metal next to the welds. The model limits it with "
        "yielding: in the steels of the program 0.90 F_y is less than 0.75 F_u.",
    "Forma": "Shape",
    "Fricción en el concreto": "Friction on the concrete",
    "Fuerza de la llave en el concreto": "Force of the lug on the concrete",
    "Fuerza en cada perno y soldadura, y deformación plástica de cada pieza":
        "Force on each bolt and weld, and plastic strain of each piece",
    "Fuerza máxima en un filete": "Largest force on a fillet",
    "Fuerza que entrega la barra al fluir": "Force that the member delivers when it yields",
    "Fuerzas con Ω0": "Forces with Ω0",
    "Fuerzas de cada barra en sus ejes, con sus factores, en la sección que dan los datos: N "
    "positiva en tracción.":
        "Forces of each member in its axes, with their factors, at the section given by the "
        "data: N positive in tension.",
    "Fuerzas de servicio de cada barra, en sus propios ejes y en la sección que se da en sus "
    "datos: N positiva en tracción, Vy y Vz a lo largo de sus ejes y y z, Mx, My y Mz alrededor "
    "de ellos, tal como actúan sobre el extremo de la barra. Un número sin unidad se toma en las "
    "unidades del proyecto.":
        "Service forces of each member, in its own axes and at the section given in its data: N "
        "positive in tension, Vy and Vz along its y and z axes, Mx, My and Mz about its axes, as "
        "they act on the end of the member. A number without a unit takes those of the project.",
    "Fuerzas en pernos y soldaduras": "Forces on bolts and welds",
    "Fuerzas que trae": "Forces that it brings",
    "Función": "Role",
    "Garganta de las soldaduras de ranura": "Throat of the groove welds",
    "Garganta mínima de la penetración parcial": "Smallest throat of the partial penetration",
    "Giro de la unión [mrad]": "Rotation of the joint [mrad]",
    "Giro en su plano (°)": "Turn in its plane (°)",
    "Giro sobre su eje (°)": "Turn about its axis (°)",
    "Giro sobre su largo (°)": "Turn about its length (°)",
    "Hay errores en la disposición: separaciones, bordes o filetes. El nudo no cumple.":
        "There are errors in the layout: spacing, edges or fillets. The joint is not adequate.",
    "Holgura": "Gap",
    "Holgura para la rótula en la cartela": "Room for the hinge in the gusset",
    "Hundimiento de la pared del tubo": "Dent of the wall of the tube",
    "I armada, alas distintas": "Built-up I, different flanges",
    "I armada, alas iguales": "Built-up I, equal flanges",
    "Incompleto: falta resolver con CalculiX {names}.":
        "Incomplete: still to be solved with CalculiX: {names}.",
    "Interacción de tracción y cortante en las anclas": "Tension and shear together in the anchors",
    "La barra que fluye a propósito llegó a su máximo con el {pct} % de la carga: la unión ya "
    "recibió toda la fuerza que esa barra entrega.":
        "The member that yields by design reached its peak at {pct} % of the load: the joint "
        "already took all the force that it brings.",
    "La barra se corta contra la placa": "The member is cut to the plate",
    "La cara de cada pieza marcada recorta el trozo": "The face of each ticked piece cuts it",
    "La cara de cada pieza marcada recorta la placa":
        "The face of each ticked piece cuts the plate",
    "La cara de una pieza": "The face of a piece",
    "La carga pasa de la crítica elástica: aumente el espesor de la pieza que se pandea, acorte "
    "su parte libre o póngale un rigidizador en el borde.":
        "The load is over the critical elastic one: increase the thickness of the piece that "
        "buckles, shorten its free part or put a stiffener on its edge.",
    "La compresión pasa por contacto y el filete toma lo demás":
        "The compression goes in bearing and the fillet takes the rest",
    "La de atrás (contra u × v)": "The back one (against u × v)",
    "La de delante (hacia u × v)": "The front one (towards u × v)",
    "La de los dos lados juntos": "That of both sides together",
    "La mayor, a la mitad del corte, en cada borde de las dos alas":
        "The largest one, at the middle of the cut, in each edge of both flanges",
    "La placa queda embebida a ras": "The plate is embedded, flush",
    "La que se reconozca": "The one that is recognised",
    "La rotación de la unión viga-columna de un SCBF (AISC 341-22 F2.6b) y el arriostramiento "
    "lateral de su viga (F2.4b) no se verifican aquí.":
        "The rotation of the beam-to-column connection of an SCBF (AISC 341-22 F2.6b) and the "
        "lateral bracing of its beam (F2.4b) are not checked here.",
    "Lado b": "Side b",
    "Lado del nudo": "Side of the node",
    "Lados": "Sides",
    "Largo al otro lado": "Length on the other side",
    "Largo b": "Length b",
    "Largo del tramo inclinado": "Length of the sloping stretch",
    "Largo desde el nudo": "Length from the node",
    "Largo mínimo del filete": "Minimum length of the fillet",
    "Largo soldado": "Welded length",
    "Las barras que fluyen en el sismo entregan a la unión su resistencia esperada, R_y F_y; en "
    "esas combinaciones el modelo se la da también a su acero (AISC 341-22 §A3.2). Lo demás "
    "conserva sus factores de siempre.":
        "The members that yield in the earthquake deliver their expected strength, R_y F_y, to "
        "the joint; in those combinations the model gives it to their steel too (AISC 341-22 "
        "§A3.2). Everything else keeps its usual factors.",
    "Las cargas de la barra que sostiene el nudo no entran en el modelo, salvo la axial de una "
    "barra que sigue con extremos articulados: esa actúa en su extremo lejano. Sus demás "
    "esfuerzos son los que le traen las otras barras.":
        "The loads of the member that holds the joint are not in the model, except the axial "
        "force of a continuous member with pinned ends: it acts at its far end. Its other "
        "stresses are those that the other members bring.",
    "Las cargas no están en equilibrio en {names}: revise Cargas.":
        "The loads are not in equilibrium in {names}: review Loads.",
    "Las direcciones en que una barra no trae fuerza quedan sujetas en el modelo: el resto de la "
    "estructura debe sujetarlas también, durante el montaje incluido.":
        "The directions in which a member brings no force are held in the model: the rest of the "
        "structure must hold them too, also during erection.",
    "Las dos": "Both",
    "Las dos (en cruz)": "Both (in a cross)",
    "Las piezas que se tocan se apoyan una en otra sin fricción. El programa no detecta las que "
    "se atraviesan.":
        "The pieces that touch bear on each other without friction. The program does not detect "
        "those that go through each other.",
    "Las placas de continuidad (§E3.6f), el arriostramiento lateral de la viga y la zona "
    "protegida se revisan aparte; el alma y las alas de la columna, con la deformación plástica "
    "del modelo.":
        "The continuity plates (§E3.6f), the lateral bracing of the beam and the protected zone "
        "are checked apart; the web and the flanges of the column, with the plastic strain of "
        "the model.",
    "Las uniones empernadas del sistema sísmico llevan pernos pretensados en agujeros estándar y "
    "no reparten su fuerza con soldaduras (AISC 341-22 §D2.2). La tenacidad y la inspección de "
    "las soldaduras críticas van según AISC 341-22 §A3.4 y Capítulo J.":
        "The bolted joints of the seismic system have pretensioned bolts in standard holes and "
        "do not share their force with welds (AISC 341-22 §D2.2). The toughness and the "
        "inspection of the demand critical welds follow AISC 341-22 §A3.4 and Chapter J.",
    "Las varillas lo toman si sus arandelas van soldadas a la placa":
        "The rods take it if their washers are welded to the plate",
    "Ley de pernos y soldaduras, y de dónde sale cada verificación":
        "Law of bolts and welds, and where each check comes from",
    "Longitud del ancla que se estira": "Length of the anchor that stretches",
    "Longitud del arriostre, entre rótulas": "Length of the brace, between hinges",
    "Los rigidizadores van en la barra que sostiene el nudo: revise sus datos.":
        "The stiffeners go in the member that holds the joint: review its data.",
    "Marque Vy, Vz, My y Mz en las fuerzas que traen las barras: el extremo de una se queda con "
    "parte del cortante y las anclas parecen menos cargadas.":
        "Tick Vy, Vz, My and Mz in the forces that the members bring: the end of one keeps part "
        "of the shear and the anchors look less loaded.",
    "Medida en los ejes de": "Measured in the axes of",
    "Momento en la deriva requerida": "Moment at the required drift",
    "Momento-giro o fuerza-desplazamiento de cada barra con carga: un modelo más por barra":
        "Moment-rotation or force-displacement of each loaded member: one more model per member",
    "Mortero bajo la placa": "Grout under the plate",
    "Márquelas en Cargas y use Análisis › Resolver.":
        "Tick them in Loads and use Analysis › Solve.",
    "Máximo / fluencia": "Maximum / yield",
    "Método LRFD: la fluencia y la rigidez del acero se multiplican por 0.90, como pide AISC "
    "360-22 Apéndice 1, §1.3.3a, para un diseño por análisis inelástico. Método ASD: la fluencia "
    "se divide entre 1.67 y la rigidez se multiplica por 0.90; es un criterio del programa, "
    "porque ese apéndice solo admite LRFD.":
        "LRFD method: the yield stress and the stiffness of steel are multiplied by 0.90, as "
        "AISC 360-22 Appendix 1, §1.3.3a asks for a design by inelastic analysis. ASD method: "
        "the yield stress is divided by 1.67 and the stiffness multiplied by 0.90; it is a "
        "criterion of the program, because that appendix admits LRFD only.",
    "Ninguna": "None",
    "Ninguna combinación marcada tiene cargas.": "No ticked combination has loads.",
    "No cierra": "Not balanced",
    "No se puede convertir {name}: {why}.": "{name} cannot be converted: {why}.",
    "Nudo": "Joint",
    "Nudo armado por piezas: barras en cualquier dirección, y cortes, placas, pernos y "
    "soldaduras en el orden que se elija. Modelo CalculiX del nudo completo, con el pandeo de "
    "sus placas, y verificaciones de AISC 360-22 con sus fuerzas. Puede empezar desde un tipo de "
    "esta lista.":
        "Joint built from pieces: members in any direction, and cuts, plates, bolts and welds in "
        "the order you choose. CalculiX model of the whole joint, with the buckling of its "
        "plates, and AISC 360-22 checks with its forces. It can start from a type of this list.",
    "Nudo libre": "Free joint",
    "Nudo libre desde el catálogo": "Free joint from the catalogue",
    "Nudo libre: {n} piezas": "Free joint: {n} pieces",
    "Nudos de la malla": "Nodes of the mesh",
    "Operaciones": "Operations",
    "Operación": "Operation",
    "Orientación": "Orientation",
    "Otra dirección": "Another direction",
    "Pandeo: se busca la carga crítica elástica del nudo. Si es menor que 15 veces la carga, el "
    "nudo se resuelve con una curvatura inicial de 1/200 del lado menor de la pieza que se "
    "pandea, el valor de EN 1993-1-5 Tabla C.2, porque AISC no da uno para las placas de una "
    "conexión. No incluye el pandeo de las barras fuera del nudo.":
        "Buckling: the critical elastic load of the joint is found. When it is under 15 times "
        "the load, the joint is solved with an initial bow of 1/200 of the shorter side of the "
        "piece that buckles, the value of EN 1993-1-5 Table C.2, because AISC gives none for the "
        "plates of a connection. The buckling of the members outside the joint is not included.",
    "Papel en el sistema sísmico": "Role in the seismic system",
    "Par de rigidizadores": "Pair of stiffeners",
    "Para comparar los momentos de la columna y de la viga":
        "To compare the moments of the column and of the beam",
    "Para el cortante M_pc/H. Vacío: no se agrega esa combinación":
        "For the shear M_pc/H. Empty: that combination is not added",
    "Para los pernos que atraviesan el concreto": "For the bolts that go through the concrete",
    "Para su pandeo. Vacío: su compresión se toma igual a R_y F_y A_g":
        "For its buckling. Empty: its compression is taken as R_y F_y A_g",
    "Pendiente (°)": "Slope (°)",
    "Penetración completa": "Complete penetration",
    "Penetración parcial": "Partial penetration",
    "Penetración parcial con el doble de la tracción": "Partial penetration with twice the tension",
    "Perfil, dirección, giro y excentricidad de cada barra":
        "Shape, direction, turn and eccentricity of each member",
    "Perfiles del catálogo o con medidas propias y placas planas, todos con paredes de espesor "
    "constante y esquinas vivas: sin los filetes de laminación ni las esquinas redondeadas de "
    "los tubos, y las alas inclinadas de un canal, con su espesor medio.":
        "Shapes of the catalogue or by their own sizes and flat plates, all with walls of "
        "constant thickness and sharp corners: without the rolling fillets or the round corners "
        "of the tubes, and the sloping flanges of a channel with their mean thickness.",
    "Perno de cabeza soldado": "Welded headed stud",
    "Perno que atraviesa el concreto": "Bolt through the concrete",
    "Pernos al menos ajustados (snug-tight), con las piezas en contacto: el modelo no lleva "
    "holguras ni pretensión. Pretensados donde lo piden AISC 360-22 §J3.2 y la especificación "
    "del RCSC.":
        "Bolts at least snug-tight, with the pieces in contact: the model has neither clearances "
        "nor pretension. Pretensioned where AISC 360-22 §J3.2 and the RCSC specification ask for "
        "it.",
    "Pernos en la pared de un tubo: compruebe que se puede poner la tuerca por dentro, por un "
    "extremo abierto o un registro. El programa no comprueba el acceso ni modela pernos ciegos.":
        "Bolts in the wall of a tube: make sure that the nut can be placed from inside, through "
        "an open end or a hand hole. The program neither checks the access nor models blind "
        "bolts.",
    "Perpendicular a la placa: la altura de la cimentación o el espesor del muro":
        "Perpendicular to the plate: the depth of the footing or the thickness of the wall",
    "Perpendicular al plano: tres números separados por comas, en ejes del nudo":
        "Square to the plane: three numbers separated by commas, in the axes of the joint",
    "Pieza que se suelda por su borde": "Piece welded by its edge",
    "Piezas que une": "Pieces that they join",
    "Placa de la otra cara": "Plate of the other face",
    "Placa que apoya en él": "Plate that bears on it",
    "Placa que entra": "Plate that goes in",
    "Plano que contiene la placa o la retícula de pernos: sus ejes u y v son, en ese orden, los "
    "dos que lo nombran":
        "Plane of the plate or of the grid of bolts: its u and v axes are, in that order, the "
        "two that name it",
    "Plano x-y": "x-y plane",
    "Plano x-z": "x-z plane",
    "Plano y-z": "y-z plane",
    "Ponga menos pernos en cada fila del ala o de menor diámetro, aleje los pernos de donde el "
    "momento es mayor o use una viga con más ala.":
        "Use fewer bolts in each row of the flange or smaller ones, move the bolts away from "
        "where the moment is larger, or use a beam with a larger flange.",
    "Ponga menos pernos en cada fila o de menor diámetro, alargue el grupo de pernos del alma, "
    "una también las alas o use una barra con más área.":
        "Use fewer bolts in each row or smaller ones, make the group of bolts of the web longer, "
        "connect the flanges too or use a member with a larger area.",
    "Por detrás, sobre el terreno": "From behind, on the ground",
    "Por ejemplo: NL-1, nudo eje C-4": "For example: NL-1, joint at axis C-4",
    "Por fuera": "Outside",
    "Por sus lados, como un muro": "By its sides, as a wall",
    "Posiciones": "Positions",
    "Posición": "Position",
    "Posición de cada perno": "Position of each bolt",
    "Posición del empalme": "Position of the splice",
    "Presión máxima en el concreto": "Largest pressure on the concrete",
    "Profundidad": "Depth",
    "Profundidad c": "Depth c",
    "Profundidad de las anclas junto a la llave": "Depth of the anchors next to the lug",
    "Profundidad efectiva h_ef": "Effective depth h_ef",
    "Profundidad en el concreto": "Depth in the concrete",
    "Punto de la sección que va al nudo y desde el que se miden las piezas. Las fuerzas actúan "
    "siempre en el centroide":
        "Point of the section that goes to the node and from which the pieces are measured. The "
        "forces always act at the centroid",
    "Punto del plano: x": "Point of the plane: x",
    "Punto del plano: y": "Point of the plane: y",
    "Punto del plano: z": "Point of the plane: z",
    "Punzonamiento de la pared del tubo, por fórmula": "Punching of the tube wall, by formula",
    "Queda el lado del extremo lejano de la barra": "The side of the far end of the member remains",
    "Ranura en un tubo": "Slot in a tube",
    "Ranuras de los tubos: el modelo no lleva la holgura del montaje. Si queda una separación "
    "entre la placa y la pared, aumente el cateto en lo que mida (AWS D1.1).":
        "Slots of the tubes: the model has no erection clearance. When a space remains between "
        "the plate and the wall, increase the leg by its size (AWS D1.1).",
    "Recortar con": "Cut with the face of",
    "Recorte en el extremo": "End corner cut",
    "Recta, 2 t": "Straight, 2 t",
    "Rectángulo": "Rectangle",
    "Reduzca el cateto o aumente el espesor de la pieza que se suelda por su borde.":
        "Reduce the leg or increase the thickness of the piece welded by its edge.",
    "Reduzca la mayor de las dos relaciones, tracción o cortante; una llave quita el cortante a "
    "las anclas.":
        "Reduce the larger of the two ratios, tension or shear; a lug takes the shear off the "
        "anchors.",
    "Refuerce lo que limita la rotación de la unión, o lleve la rótula a la viga: mire en la "
    "curva qué falla primero.":
        "Strengthen what limits the rotation of the joint, or take the hinge to the beam: see in "
        "the curve what fails first.",
    "Requisitos que no dependen de las cargas": "Requirements that do not depend on the loads",
    "Requisitos sísmicos": "Seismic requirements",
    "Resistencia de la soldadura": "Weld strength",
    "Resistencia nominal a corte": "Nominal shear strength",
    "Resistencia nominal a tracción": "Nominal tension strength",
    "Retícula": "Grid",
    "Rotura de la barra en la sección neta de su alma":
        "Rupture of the member at the net section of its web",
    "Rotura de la sección neta en cortante": "Shear rupture of the net section",
    "Rotura de la sección neta en tracción": "Tensile rupture of the net section",
    "Rotura del ala de la viga en sus agujeros": "Rupture of the flange of the beam at its holes",
    "Rótula plástica, desde el nudo": "Plastic hinge, from the node",
    "Se apoya": "Supported",
    "Se hacen en este orden: cada una puede usar las piezas de las anteriores.":
        "They are done in this order: each one can use the pieces of those before it.",
    "Se quita": "What is removed",
    "Se verifica el nudo, no las barras fuera de él.":
        "The joint is checked, not the members away from it.",
    "Secciones con medidas propias: compruebe el material y las dimensiones en obra. Las "
    "soldaduras entre las placas de una sección armada son continuas en el modelo y se diseñan "
    "aparte.":
        "Sections by their own sizes: check the material and the dimensions on site. The welds "
        "between the plates of a built-up section are continuous in the model and are designed "
        "apart.",
    "Sección": "Section",
    "Sección de las cargas, desde el nudo": "Section of the loads, from the node",
    "Sección reducida": "Reduced section",
    "Sección reducida (RBS)": "Reduced section (RBS)",
    "Separaciones y bordes de los pernos (§J3.4 y §J3.5) y tamaños y largos de los filetes "
    "(§J2.2b). No dependen de la carga; si una no cumple, el nudo no cumple. Los bordes soldados "
    "y los extremos del modelo no cuentan como bordes.":
        "Spacing and edges of the bolts (§J3.4 and §J3.5) and sizes and lengths of the fillets "
        "(§J2.2b). They do not depend on the load; if one is not adequate, neither is the joint. "
        "Welded edges and the ends of the model do not count as edges.",
    "Separación entre columnas": "Spacing of the columns",
    "Separación entre filas": "Spacing of the rows",
    "Separación entre los ángulos": "Space between the angles",
    "Separación mínima entre anclas": "Minimum spacing of the anchors",
    "Separe las anclas al menos cuatro diámetros.": "Space the anchors at least four diameters.",
    "Separe los pernos al menos 2⅔ d.": "Space the bolts at least 2⅔ d.",
    "Sigue al otro lado del nudo": "It goes past the node",
    "Sin deformación plástica apreciable (menos de {e} %): {names}.":
        "Without appreciable plastic strain (less than {e} %): {names}.",
    "Sin fatiga y sin deslizamiento crítico.": "No fatigue and no slip-critical connections.",
    "Sin requisitos sísmicos de AISC 341: ninguna barra tiene un papel en el sistema sísmico.":
        "No seismic requirements of AISC 341: no member has a role in the seismic system.",
    "Sin soldar al principio": "Without weld at the start",
    "Sin verificar": "Not checked",
    "Sobre la horizontal; 90 es una columna hacia arriba":
        "Above the horizontal; 90 is a column going up",
    "Soldadura de la cartela para su fluencia": "Weld of the gusset for its yielding",
    "Soldadura de la llave de cortante": "Weld of the shear lug",
    "Soldaduras de penetración completa con procedimiento calificado, respaldo o repelado de "
    "raíz, e inspección por ultrasonido.":
        "Complete penetration welds with a qualified procedure, backing or back gouging, and "
        "ultrasonic inspection.",
    "Soldaduras de penetración completa: se toman tan resistentes como la pieza que unen.":
        "Complete penetration welds: taken as strong as the piece that they join.",
    "Soldaduras de penetración parcial con la garganta efectiva de los datos y un procedimiento "
    "que la asegure, según AWS D1.1.":
        "Partial penetration welds with the effective throat of the data and a procedure that "
        "ensures it, according to AWS D1.1.",
    "Solo alma (agujero de acceso)": "Web only (access hole)",
    "Sostiene el nudo": "Holds the joint",
    "Sube φ del arrancamiento del concreto (ACI 318-19, Tabla 17.5.3)":
        "It raises φ of the concrete breakout (ACI 318-19, Table 17.5.3)",
    "Suelde placas de refuerzo al tubo a los lados de la ranura, que pasen de los dos extremos "
    "de la sección reducida, o alargue la soldadura.":
        "Weld reinforcing plates to the tube at the sides of the slot, past both ends of the "
        "reduced section, or lengthen the weld.",
    "Sus extremos son los apoyos del modelo; las demás barras traen las fuerzas":
        "Its ends are the supports of the model; the other members bring the forces",
    "T": "Tee",
    "Tabla": "Table",
    "Talón o centro: x": "Heel or centre: x",
    "Talón o centro: y": "Heel or centre: y",
    "Talón o centro: z": "Heel or centre: z",
    "Talón o espalda": "Heel or back",
    "Todas las fuerzas de pernos y soldaduras salen del modelo CalculiX: una combinación sin "
    "resolver no está verificada.":
        "All the forces of bolts and welds come from the CalculiX model: a combination that is "
        "not solved is not checked.",
    "Toma el cortante en": "It takes the shear in",
    "Toma el cortante en las direcciones donde no lo toman las anclas ni la llave. Con 0 no hay "
    "fricción":
        "It takes the shear in the directions where neither the anchors nor the lug take it. "
        "With 0 there is no friction",
    "Toman cortante": "They take shear",
    "Total, por fuera": "Whole, outside",
    "Tracción de pernos con palanca en los ángulos": "Tension of bolts with prying in the angles",
    "Tracción en el ancla": "Tension in the anchor",
    "Tracción en el perno": "Bolt tension",
    "Tracción y cortante en el perno": "Bolt tension and shear",
    "Tracción, cortante y flexión de la varilla": "Tension, shear and bending of the rod",
    "Tres números separados por comas": "Three numbers separated by commas",
    "Trozo de perfil": "Length of a shape",
    "Tubo cuadrado": "Square tube",
    "Tubo rectangular": "Rectangular tube",
    "Tubo redondo": "Round tube",
    "Un plano": "A plane",
    "Una pieza, o un perfil entero: todas sus paredes que toquen la otra":
        "A piece, or a whole shape: all its walls that touch the other one",
    "Uno": "One",
    "Usa los φ de AISC 358-22 §2.4.1 en las combinaciones con la rótula":
        "It uses the φ of AISC 358-22 §2.4.1 in the combinations with the hinge",
    "Use al menos el cateto mínimo de la Tabla J2.4.":
        "Use at least the minimum leg of Table J2.4.",
    "Use al menos la garganta efectiva mínima de la Tabla J2.3.":
        "Use at least the smallest effective throat of Table J2.3.",
    "Use pernos de cabeza de hasta 2.5 veces el espesor de la placa, o una placa más gruesa.":
        "Use headed studs of up to 2.5 times the thickness of the plate, or a thicker plate.",
    "Use un arriostre de mayor radio de giro o acorte su longitud libre.":
        "Use a brace with a larger radius of gyration or shorten its free length.",
    "Use un perfil de alma más gruesa o de menos altura.":
        "Use a shape with a thicker web or less depth.",
    "Use un perfil de paredes más gruesas o más angostas, de la ductilidad que pide la Tabla "
    "D1.1 de AISC 341-22.":
        "Use a shape with thicker or narrower walls, of the ductility that Table D1.1 of AISC "
        "341-22 asks for.",
    "Use un tubo de pared más gruesa o ensanche lo que llega a él: la resistencia crece con el "
    "cuadrado del espesor y con el ancho de la pieza.":
        "Use a tube with a thicker wall or widen what reaches it: the strength grows with the "
        "square of the thickness and with the width of the piece.",
    "Use un tubo de pared más gruesa o una rama de mayor diámetro.":
        "Use a tube with a thicker wall or a branch of larger diameter.",
    "Use un tubo de pared más gruesa, ensanche la pieza que llega hasta cerca de las esquinas, o "
    "reparta la fuerza con una placa en la cara o una placa pasante.":
        "Use a tube with a thicker wall, widen the piece that reaches it to near the corners, or "
        "spread the force with a plate on the face or a through plate.",
    "Use una columna de mayor módulo plástico o una viga menor, o reduzca la sección de la viga "
    "en la rótula.":
        "Use a column with a larger plastic modulus or a smaller beam, or reduce the section of "
        "the beam at the hinge.",
    "Use varillas de mayor diámetro o una placa más delgada con sus arandelas soldadas, o dé el "
    "cortante a una llave.":
        "Use rods of larger diameter or a thinner plate with its washers welded, or give the "
        "shear to a lug.",
    "Use ángulos más gruesos, acerque los pernos a la otra ala o agregue pernos.":
        "Use thicker angles, bring the bolts closer to the other leg or add bolts.",
    "Vacío o 0: se calcula con los bordes y el espesor":
        "Empty or 0: it is worked out with the edges and the thickness",
    "Vacío: el concreto sigue y no hay borde cerca":
        "Empty: the concrete goes on and there is no edge near",
    "Vacío: el de la Tabla 14-2 del Manual AISC para placas base":
        "Empty: that of AISC Manual Table 14-2 for base plates",
    "Vacío: el mismo": "Empty: the same",
    "Vacío: estándar (AISC 360-22, Tabla J3.3). En un perno ciego, el de su fabricante":
        "Empty: standard (AISC 360-22, Table J3.3). In a blind bolt, that of its manufacturer",
    "Vacío: todos los que tocan la otra pieza. O sus números separados por comas, contados desde "
    "el primer vértice":
        "Empty: all those that touch the other piece. Or their numbers separated by commas, "
        "counted from the first corner",
    "Vacío: tres veces la mayor dimensión del perfil":
        "Empty: three times the largest size of the shape",
    "Vacío: tuerca hexagonal pesada, o la cabeza estándar del perno soldado":
        "Empty: heavy hex nut, or the standard head of the welded stud",
    "Varilla con tuerca o cabeza": "Rod with a nut or a head",
    "Verifica la disposición de pernos y soldaduras y resuelve con CalculiX las combinaciones "
    "marcadas en Cargas y las curvas: las verificaciones de AISC 360-22 usan las fuerzas del "
    "modelo":
        "Checks the layout of bolts and welds and solves with CalculiX the combinations ticked "
        "in Loads and the curves: the checks of AISC 360-22 use the forces of the model",
    "Viga de un IMF": "Beam of an IMF",
    "Viga de un SMF": "Beam of an SMF",
    "Viga empalmada de un SMF": "Spliced beam of an SMF",
    "Viga que equilibra los arriostres": "Beam that balances the braces",
    "Vértices": "Corners",
    "W, T (WT, MT, ST), canal (C, MC), ángulo (L), ángulo doble (2L), HSS o tubo (Pipe). Para "
    "otras medidas, elija arriba una sección propia":
        "W, tee (WT, MT, ST), channel (C, MC), angle (L), double angle (2L), HSS or Pipe. For "
        "other sizes, choose a section of your own above",
    "\\text{4 ft, o la mitad de la altura libre si es menor que 8 ft}":
        "\\text{4 ft, or half the clear height if it is under 8 ft}",
    "\\text{AISC 360-22 §E3 con } R_y F_y": "\\text{AISC 360-22 §E3 with } R_y F_y",
    "\\text{alcanzada en el modelo}": "\\text{reached in the model}",
    "\\text{dato}": "\\text{given}",
    "\\text{de la banda junto a los bordes sujetos}": "\\text{of the band next to the held edges}",
    "\\text{deriva requerida}": "\\text{required drift}",
    "\\text{en la rótula}": "\\text{at the hinge}",
    "\\text{línea de restricción, desde el nudo}": "\\text{restraint line, from the node}",
    "\\text{placas de refuerzo}": "\\text{reinforcing plates}",
    "\\text{tubo en la ranura}": "\\text{tube at the slot}",
    "\\text{zona protegida desde la cara de la columna}":
        "\\text{protected zone from the face of the column}",
    "ala +z": "+z flange",
    "ala +z, tramo {n}": "+z flange, stretch {n}",
    "ala en y": "leg along y",
    "ala en y, lado +y": "leg along y, +y side",
    "ala en y, lado −y": "leg along y, −y side",
    "ala en z": "leg along z",
    "ala en z, lado +y": "leg along z, +y side",
    "ala en z, lado −y": "leg along z, −y side",
    "ala y alma": "flange and web",
    "ala −z": "−z flange",
    "ala −z, tramo {n}": "−z flange, stretch {n}",
    "arandelas de placa soldadas a la placa base en las varillas que toman cortante.":
        "plate washers welded to the base plate at the rods that take shear.",
    "cara +y": "+y face",
    "cara +z": "+z face",
    "cara a {n}°": "face at {n}°",
    "cara −y": "−y face",
    "cara −z": "−z face",
    "con la cara de {piece}, holgura {gap}": "with the face of {piece}, gap {gap}",
    "con un plano": "with a plane",
    "concreto con la resistencia de los datos antes de cargar la unión.":
        "concrete with the strength of the data before the connection is loaded.",
    "continua": "continuous",
    "dos filetes de {size}": "two fillets of {size}",
    "el acero «{name}» del proyecto: queda «{other}», el más parecido del catálogo":
        "the steel «{name}» of the project: it becomes «{other}», the closest one of the "
        "catalogue",
    "el ala superior inclinada de la viga todavía no se convierte":
        "the sloping top flange of the beam is not converted yet",
    "el apoyo directo de una columna sobre la otra: aquí toda la compresión pasa por las "
    "cubreplacas":
        "the direct bearing of one column on the other: here all the compression goes through "
        "the splice plates",
    "el diseño sísmico de los anclajes por la fluencia de la placa simple o por lo que entrega "
    "la viga: aquí va con Ω0 o con anclas dúctiles":
        "the seismic design of the anchors by the yielding of the single plate or by what the "
        "beam delivers: here it goes with Ω0 or with ductile anchors",
    "el espesor del concreto, que la placa base no da: queda en {what} y puede cambiarlo":
        "the thickness of the concrete, which the base plate does not give: it is {what} and you "
        "can change it",
    "el espesor del mortero, que el apoyo de armadura no da":
        "the thickness of the grout, which the truss support does not give",
    "el extremo de la viga de apoyo: aquí la viga sigue":
        "the end of the support beam: here the beam goes on",
    "el extremo libre del cordón, que aquí sigue a los dos lados":
        "the free end of the chord, which here goes on to both sides",
    "el final de la columna sobre la armadura: aquí la columna sigue":
        "the end of the column above the truss: here the column goes on",
    "el final de la columna sobre la viga: aquí la columna sigue":
        "the end of the column over the beam: here the column goes on",
    "el giro del extremo de la viga, que en la conexión del catálogo se impone":
        "the rotation of the beam end, which the catalogue connection imposes",
    "el giro del extremo de la viga: aquí su momento es cero a {what} del nudo, y puede "
    "cambiarlo en la sección de las cargas de la viga":
        "the rotation of the end of the beam: here its moment is zero at {what} from the node, "
        "and you can change it in the section of the loads of the beam",
    "el momento de la viga de cada caso: aquí sale del largo de la viga hasta sus apoyos, "
    "elegido con la suma de los casos":
        "the moment of the beam in each case: here it comes from the length of the beam to its "
        "supports, chosen with the sum of the cases",
    "el método de los esfuerzos concentrados: el modelo reparte la fuerza de la cartela por sí "
    "mismo":
        "the method of the concentrated stresses: the model shares the force of the gusset by "
        "itself",
    "el radio de las placas dobladas: el doblez queda con esquina viva":
        "the radius of the bent plates: the bend has a sharp corner",
    "el refuerzo de anclaje a tracción": "the anchor reinforcement in tension",
    "el refuerzo del pedestal": "the reinforcement of the pedestal",
    "el {flange} se inclina {angle}° desde {start}": "the {flange} slopes {angle}° from {start}",
    "en el ala +z": "at the +z flange",
    "en el ala −z": "at the −z flange",
    "en las dos alas": "at both flanges",
    "en planta {a}°, pendiente {s}°": "in plan {a}°, slope {s}°",
    "esta conexión no se puede convertir en nudo libre":
        "this connection cannot be converted to a free joint",
    "esta conexión ya es un nudo libre": "this connection is already a free joint",
    "f'c {fc}, {t} de espesor, bajo {piece}; bordes −u, +u, −v, +v: {edges}":
        "f'c {fc}, {t} thick, under {piece}; edges −u, +u, −v, +v: {edges}",
    "filete de {size}": "fillet of {size}",
    "fluencia de la barra": "yield of the member",
    "la armadura del otro lado del alma de la columna":
        "the truss at the other side of the web of the column",
    "la barra «{name}», que no llega a la placa":
        "the member “{name}”, which does not reach the plate",
    "la cara de la cartela en que está el ángulo «{name}»: aquí, la otra":
        "the face of the gusset where the angle “{name}” is: here, the other one",
    "la flexión de los pernos en la luz entre la placa y el mortero":
        "the bending of the bolts in the gap between the plate and the grout",
    "la flexión del muro o de la columna de concreto": "the bending of the concrete wall or column",
    "la fricción de los pernos de deslizamiento crítico": "the friction of the slip-critical bolts",
    "la fuerza de arriostramiento del ala superior (AISC 360-22, Apéndice 6)":
        "the bracing force of the top flange (AISC 360-22, Appendix 6)",
    "la geometría de esta conexión no se pudo rehacer: {error}":
        "the geometry of this connection could not be rebuilt: {error}",
    "la parte del momento de la reacción que toman las diagonales: aquí la toma el cordón":
        "the part of the moment of the reaction that the diagonals take: here the chord takes it",
    "la posición: el modelo tiene los ejes de la viga, y la que se inclina es la columna":
        "the position: the model has the axes of the beam, and the column is the one that leans",
    "la riostra del ala inferior": "the brace of the bottom flange",
    "la rotación de la unión viga-columna de AISC 341 F2.6b":
        "the rotation of the beam-to-column connection of AISC 341 F2.6b",
    "la tolerancia de colocación de la placa embebida: aquí está en su sitio":
        "the placing tolerance of the embedded plate: here it is in its place",
    "la viga del otro lado de la columna": "the beam on the other side of the column",
    "las cubreplacas interiores, que no coinciden en las dos columnas":
        "the inner splice plates, which do not match in the two columns",
    "las fuerzas de la columna, que aquí es la barra que sostiene el nudo":
        "the forces of the column, which here is the member that holds the joint",
    "las fuerzas {names} de los casos de carga": "the forces {names} of the load cases",
    "las horquillas de las anclas": "the hairpins of the anchors",
    "las horquillas del borde": "the hairpins of the edge",
    "las medidas exactas de los ángulos: aquí son {what}":
        "the exact dimensions of the angles: here they are {what}",
    "las ranuras cortas: los agujeros quedan estándar": "the short slots: the holes are standard",
    "las verificaciones del muro o de la columna de concreto: su flexión, su cortante y su "
    "refuerzo":
        "the checks of the concrete wall or column: its bending, its shear and its reinforcement",
    "los agujeros alargados y el recorrido del asiento deslizante: aquí la placa solo tiene la "
    "fricción":
        "the slotted holes and the travel of the sliding seat: here the plate only has friction",
    "los límites de medidas y las verificaciones propias de la conexión precalificada de AISC 358":
        "the limits of sizes and the checks of the prequalified connection of AISC 358",
    "los pares de ángulos en el alma de un arriostre W todavía no se convierten":
        "the pairs of angles on the web of a W brace are not converted yet",
    "los perfiles T del arriostre «{name}», que aquí son dos placas con soldadura completa":
        "the tees of the brace “{name}”, which here are two plates with a complete weld",
    "los refuerzos de un arriostre de ángulos todavía no se convierten":
        "the reinforcement of a brace of angles is not converted yet",
    "los requisitos de AISC 341 para la viga: su esbeltez y su arriostramiento lateral":
        "the requirements of AISC 341 for the beam: its slenderness and its lateral bracing",
    "los rigidizadores de la viga de apoyo": "the stiffeners of the support beam",
    "los ángulos de la conexión no se parecen a ninguno del catálogo de AISC":
        "the angles of the connection are not like any of the AISC catalogue",
    "mortero sin contracción que llene todo el espacio bajo la placa, con al menos la "
    "resistencia del concreto.":
        "non-shrink grout that fills all the space under the plate, at least as strong as the "
        "concrete.",
    "nicho de la llave lleno de mortero sin contracción, sin vacíos: la placa lleva agujeros "
    "para verlo salir (ACI 318-19 §17.11.1.2).":
        "pocket of the lug full of non-shrink grout, without voids: the plate has holes to see "
        "it come out (ACI 318-19 §17.11.1.2).",
    "no hace falta: la carga crítica pasa de {n} veces la carga":
        "not needed: the critical load is over {n} times the load",
    "no hay": "there is none",
    "nudo libre": "free joint",
    "para {piece}, de {length}": "for {piece}, {length} long",
    "penetración completa": "complete penetration",
    "penetración parcial con garganta de {size}": "partial penetration with a throat of {size}",
    "pernos de cabeza soldados con equipo de arco para pernos y ensayados según AWS D1.1; la "
    "placa, fija a la formaleta durante el vaciado.":
        "headed studs welded with arc stud equipment and tested to AWS D1.1; the plate, fixed to "
        "the formwork while the concrete is placed.",
    "pernos pasantes en vainas o perforaciones que no corten el refuerzo, con las dos placas en "
    "contacto pleno con el concreto.":
        "through-bolts in sleeves or drilled holes that do not cut the reinforcement, with both "
        "plates in full contact with the concrete.",
    "por su talón o espalda": "by its heel or back",
    "primer filete en su resistencia o deformación última":
        "first fillet at its strength or ultimate deformation",
    "primer perno en su resistencia a tracción": "first bolt at its tensile strength",
    "revise primero sus datos: {error}": "review its data first: {error}",
    "solo el alma": "web only",
    "sostiene el nudo": "holds the joint",
    "sostiene el nudo: N es la fuerza que sigue por la barra":
        "holds the joint: N is the force that goes on along the member",
    "sostiene el nudo: solo para comprobar el equilibrio":
        "holds the joint: only to check the equilibrium",
    "torsión Mx": "torsion Mx",
    "trae": "brings",
    "un angular simple de alas desiguales todavía no se convierte":
        "a single angle with unequal legs is not converted yet",
    "un apoyo sobre concreto sin placa todavía no se convierte":
        "a support on concrete without a plate is not converted yet",
    "un asiento deslizante todavía no se convierte: un nudo libre no tiene agujeros alargados":
        "a sliding seat is not converted yet: a free joint has no slotted holes",
    "un relleno soldado bajo un cordón empalmado todavía no se convierte":
        "a welded filler under a spliced chord is not converted yet",
    "un rigidizador en la esquina de un tubo rectangular todavía no se convierte":
        "a stiffener at the corner of a rectangular tube is not converted yet",
    "una barra de refuerzo más ancha que las caras del polígono de un tubo redondo todavía no se "
    "puede soldar en un nudo libre":
        "a reinforcement bar wider than the faces of the polygon of a round tube cannot be "
        "welded in a free joint yet",
    "una base embebida o de eje débil en un nudo empotrado todavía no se convierte":
        "an embedded base or one with weak-axis rows is not converted yet",
    "una columna inclinada hacia el lado de la viga todavía no se convierte":
        "a column that leans to the side of the beam is not converted yet",
    "una placa de extremo contra el alma de la columna todavía no se convierte":
        "an end plate against the web of the column is not converted yet",
    "valor con unidad, p. ej. 28 MPa o 4 ksi": "value with unit, e.g. 28 MPa or 4 ksi",
    "valor con unidad, p. ej. 600 mm² o 1 in²": "value with unit, e.g. 600 mm² or 1 in²",
    "valor con unidad, p. ej. 80 kN": "value with unit, e.g. 80 kN",
    "varillas colocadas con plantilla, a plomo y con la profundidad de los datos, medida hasta "
    "la tuerca o cabeza de abajo, que debe quedar fija.":
        "rods placed with a template, plumb and with the depth of the data, measured to the "
        "lower nut or head, which must stay fixed.",
    "{a} veces la carga ({piece})": "{a} times the load ({piece})",
    "{group}: con agujeros mayores que los estándar la unión debe ser de deslizamiento crítico "
    "(AISC 360-22 §J3.3 y §J3.9), que el programa no verifica en los nudos libres.":
        "{group}: with holes larger than standard the joint must be slip-critical (AISC 360-22 "
        "§J3.3 and §J3.9), which the program does not check in free joints.",
    "{group}: la separación, la distancia al borde, el agujero y el apriete de los pernos ciegos "
    "son los de su fabricante; revíselos en su ficha.":
        "{group}: the spacing, the edge distance, the hole and the tightening of the blind bolts "
        "are those of their manufacturer; check them in its data sheet.",
    "{group}: los datos no dan la resistencia a tracción de los pernos ciegos, así que su "
    "tracción no se verifica.":
        "{group}: the data do not give the tension strength of the blind bolts, so their tension "
        "is not checked.",
    "{group}: los pernos no llenan una retícula; el bloque de cortante y la sección neta de "
    "{pieces} dependen solo del modelo.":
        "{group}: the bolts do not fill a grid; the block shear and the net section of {pieces} "
        "depend on the model alone.",
    "{member} contra {piece}": "{member} against {piece}",
    "{name}: ACI 318 es de resistencia (LRFD). En las combinaciones ASD solo se verifican el "
    "acero de las varillas y el aplastamiento bajo la placa.":
        "{name}: ACI 318 is a strength design code (LRFD). In the ASD combinations only the "
        "steel of the rods and the bearing under the plate are checked.",
    "{name}: diseño sísmico de las anclas (ACI 318-19 §17.10) sin activar; actívelo en el "
    "concreto si la estructura es de categoría C o mayor.":
        "{name}: seismic design of the anchors (ACI 318-19 §17.10) not turned on; turn it on in "
        "the concrete if the structure is of category C or higher.",
    "{name}: el aplastamiento del mortero alrededor de los pernos y su flexión en la holgura no "
    "se verifican.":
        "{name}: the bearing of the grout around the bolts and their bending in the gap are not "
        "checked.",
    "{name}: el concreto del modelo es elástico y no se fisura. Su flexión, su cortante, su "
    "punzonamiento y su refuerzo no se verifican aquí: van en el diseño de la cimentación, el "
    "muro o la columna.":
        "{name}: the concrete of the model is elastic and does not crack. Its bending, its "
        "shear, its punching and its reinforcement are not checked here: they belong to the "
        "design of the footing, the wall or the column.",
    "{name}: el refuerzo de anclaje y las anclas posinstaladas no se verifican.":
        "{name}: the anchor reinforcement and the post-installed anchors are not checked.",
    "{name}: el refuerzo que asegura el cono de concreto en un sismo (ACI 318-19 §17.10.5.4) y "
    "las piezas que la placa sujeta se revisan aparte.":
        "{name}: the reinforcement that holds the concrete cone in an earthquake (ACI 318-19 "
        "§17.10.5.4) and what the plate holds are checked apart.",
    "{name}: el área neta efectiva de un arriostre de SCBF (AISC 341-22 F2.5b(c)) solo tiene "
    "fórmula aquí en un tubo ranurado; en este la revisa el modelo, con el arriostre en su "
    "resistencia esperada.":
        "{name}: the effective net area of a brace of an SCBF (AISC 341-22 F2.5b(c)) only has a "
        "formula here in a slotted tube; in this one the model checks it, with the brace at its "
        "expected strength.",
    "{name}: la soldadura de los pernos de cabeza a la placa va según AWS D1.1 y no se verifica.":
        "{name}: the weld of the headed studs to the plate goes to AWS D1.1 and is not checked.",
    "{name}: las varillas toman el cortante solo si sus arandelas van soldadas a la placa; esa "
    "soldadura no se verifica.":
        "{name}: the rods take the shear only if their washers are welded to the plate; that "
        "weld is not checked.",
    "{name}: no se reconoce su cartela, así que ni su holgura ni sus soldaduras tienen "
    "verificación sísmica: elíjala en la barra.":
        "{name}: its gusset is not recognised, so neither its room nor its welds have a seismic "
        "check: choose it in the member.",
    "{name}: todo el perfil": "{name}: the whole shape",
    "{n} pernos ciegos de {d}, en {pieces}": "{n} blind bolts of {d}, in {pieces}",
    "{n} pernos de cabeza de {d}": "{n} headed studs of {d}",
    "{n} pernos de {d}, {grade}-{threads}, en {pieces}":
        "{n} bolts of {d}, {grade}-{threads}, in {pieces}",
    "{n} pernos pasantes de {d}, {grade}": "{n} through-bolts of {d}, {grade}",
    "{n} varillas de {d}, {grade}": "{n} rods of {d}, {grade}",
    "{piece} a {to}: {what}, {electrode}": "{piece} to {to}: {what}, {electrode}",
    "{section}, {length} de largo, {grade}": "{section}, {length} long, {grade}",
    "{tube}: la fluencia de la pared bajo {body} se verifica sin el momento que la dobla fuera "
    "de su plano, que no tiene fórmula.":
        "{tube}: the yielding of the wall under {body} is checked without the moment that bends "
        "it out of its plane, which has no formula.",
    "{tube}: no hay fórmula de la AISC para lo que {body} le hace a la pared de un tubo redondo; "
    "depende solo del modelo.":
        "{tube}: there is no AISC formula for what {body} does to the wall of a round tube; it "
        "depends on the model alone.",
    "{tube}: {body} llega con penetración completa y el modelo no da la fuerza de esa soldadura; "
    "la fluencia de la pared del tubo depende solo del modelo.":
        "{tube}: {body} arrives with complete penetration and the model does not give the force "
        "of that weld; the yielding of the tube wall depends on the model alone.",
    "{walls}: la pared de un tubo con pernos depende solo del modelo.":
        "{walls}: the wall of a tube with bolts depends on the model alone.",
    "{wall}: {body} cubre más de 0.85 del ancho; la fluencia local, el punzonamiento y las "
    "paredes laterales del tubo dependen solo del modelo.":
        "{wall}: {body} covers more than 0.85 of the width; the local yielding, the punching and "
        "the side walls of the tube depend on the model alone.",
    "{wall}: {body} llega con penetración completa y el modelo no da la fuerza de esa soldadura; "
    "la fluencia de la pared del tubo depende solo del modelo.":
        "{wall}: {body} is joined with complete penetration and the model does not give the "
        "force of that weld; the yielding of the wall of the tube depends on the model alone.",
    "{wall}: {body} se traslapa con otra barra; la fluencia de la pared se verifica como si "
    "estuviera sola.":
        "{wall}: {body} overlaps another member; the yielding of the wall is checked as if it "
        "were alone.",
    "«{value}» no es una medida.": "“{value}” is not a size.",
    "Ángulo (°)": "Angle (°)",
    "Ángulo doble": "Double angle",
    "Área de apoyo de la cabeza A_brg": "Bearing area of the head A_brg",
    "Área neta efectiva del arriostre": "Effective net area of the brace",
    "λ del concreto ligero": "λ of lightweight concrete",
    # tubes that plates cross, flare-bevel welds and moment to HSS columns
    "Cruce de tubo y placa": "Tube and plate crossing",
    "Placa que lo cruza": "Plate that crosses it",
    "Perpendicular al tubo; va antes en la lista":
        "Square to the tube; it goes before in the list",
    "Queda entero": "Stays whole",
    "El tubo: la placa lo rodea": "The tube: the plate goes around it",
    "La placa: corta el tubo": "The plate: it cuts the tube",
    "Ranura acampanada en la esquina de un tubo": "Flare-bevel groove at the corner of a tube",
    "Da la garganta (AISC 360-22, Tabla J2.2). La pieza es la cara del tubo":
        "Gives the throat (AISC 360-22, Table J2.2). The piece is the face of the tube",
    "{piece}, tramo {n}": "{piece}, stretch {n}",
    "Placas que cruzan un tubo: a escuadra con él y sin holgura. Si queda una separación entre "
    "la placa y la pared, aumente el cateto en lo que mida (AWS D1.1).":
        "Plates that cross a tube: square to it and without clearance. If a gap is left between"
        " the plate and the wall, increase the leg by its size (AWS D1.1).",
    "Soldaduras de ranura acampanada en las esquinas de los tubos: la garganta de la Tabla J2.2"
    " supone un radio exterior de 2 t; confirme la del procedimiento con una probeta.":
        "Flare-bevel groove welds at the corners of the tubes: the throat of Table J2.2 assumes"
        " an outside radius of 2 t; confirm that of the procedure with a test piece.",
    "la placa {piece} rodea el tubo": "plate {piece} goes around the tube",
    "la placa {piece} corta el tubo y pasa entera": "plate {piece} cuts the tube and passes whole",
    "ranura acampanada en las esquinas del tubo ({process})":
        "flare-bevel groove at the corners of the tube ({process})",
    "el nombre de catálogo de la columna girada: aquí es un tubo con sus medidas y su espesor "
    "de diseño":
        "the catalogue name of the turned column: here it is a tube with its sizes and its "
        "design thickness",
    "los requisitos de AISC 341 para el marco ordinario":
        "the requirements of AISC 341 for the ordinary moment frame",
    "las placas o las WT son más angostas que la columna: no llegan a soldarse a sus esquinas":
        "the plates or the tees are narrower than the column: they do not reach its corners to be "
        "welded there",
    "el momento y el cortante de la columna, Mc y Vc: aquí, como en el modelo del catálogo, solo "
    "lleva su fuerza axial":
        "the moment and the shear of the column, Mc and Vc: here, as in the model of the "
        "catalogue, it only carries its axial force",
    " y {gap} más en el alma": " and {gap} more in the web",
    "Holgura adicional del alma": "Additional gap of the web",
    "Para un alma que no se suelda a la cara donde llegan las alas. Vacío: ninguna":
        "For a web that is not welded to the face where the flanges arrive. Empty: none",
    "la holgura entre las placas y la columna: la compresión pasa por contacto, como en el "
    "catálogo; si no van a tocarse, desmarque el borde cepillado en sus soldaduras":
        "the clearance between the plates and the column: the compression goes in bearing, as in "
        "the catalogue; if they will not touch, untick the finished edge of their welds",
}
