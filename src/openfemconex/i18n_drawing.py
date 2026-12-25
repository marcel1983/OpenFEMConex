# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""English texts of the drawings: the sheets and the window that writes them."""

from __future__ import annotations

EN: dict[str, str] = {
    "proyección y longitud de rosca de las anclas":
        "projection and thread length of the anchor rods",
    "soldadura de la columna a la placa base": "weld of the column to the base plate",
    "longitud embebida de las anclas": "embedment length of the anchor rods",
    "dimensiones del pedestal o de la zapata": "dimensions of the pedestal or footing",
    "Tuerca y arandela de placa en cada ancla: {w} x {w}, espesor {t}.":
        "Nut and plate washer on each anchor rod: {w} x {w}, thickness {t}.",
    "Arandelas de placa soldadas a la placa base; el tamaño de la soldadura está por definir.":
        "Plate washers welded to the base plate; the size of the weld is to be defined.",
    "Columna inclinada: {x}° en la elevación y {y}° en la vista lateral.":
        "Inclined column: {x}° in the elevation and {y}° in the side view.",
    "Dejar en el concreto un hueco para la llave de cortante, que se rellena con el mortero.":
        "Leave a pocket in the concrete for the shear lug, to be filled with the grout.",
    "soldadura de los rigidizadores": "weld of the stiffeners",
    "embebido {h}": "embedded {h}",
    "Refuerzo del pedestal: {n} barras Ø{d}; estribos Ø{t} @ {s}, {k} en la parte superior; "
    "recubrimiento {c}.":
        "Pedestal reinforcement: {n} bars Ø{d}; ties Ø{t} @ {s}, {k} at the top; cover {c}.",
    "Horquillas sobre cada ancla: {n} Ø{d}, ramas de {l}.":
        "Hairpins over each anchor rod: {n} Ø{d}, legs of {l}.",
    "CONCRETO f'c = {fc}": "CONCRETE f'c = {fc}",
    "MORTERO DE NIVELACIÓN {t}": "GROUT {t}",
    "POR DEFINIR": "TBD",
    "Vista lateral": "Side view",
    "VISTA LATERAL": "SIDE VIEW",
    "{n} AGUJ. PARA Ø{d}: POR DEFINIR": "{n} HOLES FOR Ø{d}: TBD",
    "VISTA ISOMÉTRICA": "ISOMETRIC VIEW",
    "SIN ESCALA": "NO SCALE",
    "LISTA DE MATERIALES": "BILL OF MATERIALS",
    "NOTAS": "NOTES",
    "agarre {g}": "grip {g}",
    "{n} AGUJ. {size} {kind}": "{n} HOLES {size} {kind}",
    "TÍP.": "TYP.",
    "MARCA": "MARK",
    "CANT.": "QTY",
    "DESCRIPCIÓN": "DESCRIPTION",
    "MATERIAL": "MATERIAL",
    "PESO": "WEIGHT",
    "PESO DE PLACAS Y ÁNGULOS": "WEIGHT OF PLATES AND ANGLES",
    "COTAS EN PULGADAS.": "DIMENSIONS IN INCHES.",
    "COTAS EN MILÍMETROS.": "DIMENSIONS IN MILLIMETRES.",
    "SOLDADURAS CON ELECTRODO {e}. SÍMBOLOS SEGÚN AWS A2.4.":
        "WELDS WITH {e} ELECTRODES. SYMBOLS PER AWS A2.4.",
    "El agarre es el espesor de acero que aprieta cada perno; el largo del perno lo define el "
    "taller.":
        "The grip is the thickness of steel that each bolt clamps; the shop sets the length of "
        "the bolt.",
    "INDICADA": "AS NOTED",
    "CANT. {n}": "QTY {n}",
    "material de «{p}»": "material of “{p}”",
    "ABERTURA {size}": "OPENING {size}",
    "CÍRCULO DE PERNOS Ø{d}, CADA {a}°": "BOLT CIRCLE Ø{d}, EVERY {a}°",
    "ala {n}": "leg {n}",
    "agujeros {k}": "{k} holes",
    "agujeros por definir": "holes to be defined",
    "Dibujo de detalle para preparar el plano de taller. Lo revisa y aprueba el ingeniero "
    "responsable.":
        "Detail drawing to prepare the shop drawing. The engineer in charge reviews and "
        "approves it.",
    "Empalme de ángulos": "Angle splice",
    "Las barras se dibujan como cajas con el alto y el ancho de su sección; las alturas van al "
    "punto de trabajo de cada barra.":
        "The members are drawn as boxes with the depth and width of their section; the heights "
        "go to the work point of each member.",
    "Apoyo de armadura en columna": "Truss support on a column",
    "Destaje de la viga: {c} de largo, {t} arriba y {b} abajo; esquinas con radio.":
        "Beam cope: {c} long, {t} at the top and {b} at the bottom; rounded corners.",
    "Placas de continuidad con esquinas recortadas {c} junto al alma.":
        "Continuity plates with corners clipped {c} next to the web.",
    "Conexión sismorresistente ({s}): respetar la zona protegida y las soldaduras de demanda "
    "crítica del diseño.":
        "Seismic connection ({s}): keep the protected zone and the demand critical welds of the"
        " design.",
    "Extremos de las columnas cepillados para trabajar por contacto.":
        "Ends of the columns finished to bear.",
    "Separación entre las espaldas de los dos ángulos: {g}.":
        "Gap between the backs of the two angles: {g}.",
    "Extremos de los tubos cepillados para trabajar por contacto.":
        "Ends of the tubes finished to bear.",
    "Columna inclinada: {x}° a lo largo de la viga y {y}° a través.":
        "Inclined column: {x}° along the beam and {y}° across it.",
    "Extremo de la columna cepillado para trabajar por contacto.":
        "End of the column finished to bear.",
    "Alas de la viga: penetración completa con filete de refuerzo de {w}.":
        "Beam flanges: complete joint penetration with a {w} reinforcing fillet.",
    "Sección reducida (RBS): a = {a}, b = {b}, c = {c}, con corte circular; el dibujo la "
    "muestra con lados rectos.":
        "Reduced beam section (RBS): a = {a}, b = {b}, c = {c}, with a circular cut; the "
        "drawing shows it with straight sides.",
    "Agujeros de acceso para soldar en el alma de la viga, con la geometría del proyecto.":
        "Weld access holes in the beam web, with the geometry of the project.",
    "soldadura de las placas de continuidad al alma de la columna":
        "weld of the continuity plates to the column web",
    "Atiezadores con esquinas recortadas {c} junto al alma.":
        "Stiffeners with corners clipped {c} next to the web.",
    "Agujeros de acceso en el alma: {l} de largo y {h} de alto.":
        "Access holes in the web: {l} long and {h} high.",
    "placas o ángulos de montaje": "erection plates or angles",
    "Pernos de la brida: {n} a igual separación en un círculo de {d} de diámetro.":
        "Flange bolts: {n} evenly spaced on a circle of {d} diameter.",
    "Respaldo de la soldadura de penetración completa según el procedimiento de soldadura.":
        "Backing of the complete joint penetration weld as in the welding procedure.",
    "Ángulo de estabilidad apernado: {n} pernos en cada ala.":
        "Bolted stability angle: {n} bolts in each leg.",
    "Placas dobladas: el dibujo muestra cada ala por separado y el doblez como una esquina; "
    "radio de doblez según el taller.":
        "Bent plates: the drawing shows each leg on its own and the bend as a corner; bend "
        "radius as set by the shop.",
    "Y EN EL EXTREMO": "AND AT THE END",
    "Ranura de los tubos: espesor de la placa más {c} de holgura.":
        "Slot of the tubes: thickness of the plate plus {c} of clearance.",
    "Planos escritos: {n} archivos DXF, {s} láminas.":
        "Drawings written: {n} DXF files, {s} sheets.",
    "Planos DXF": "DXF drawings",
    "Planos": "Drawings",
    "Elija las conexiones. Cada una sale en un archivo DXF con sus láminas: vistas con cotas y "
    "soldaduras, detalle de cada placa y lista de materiales.":
        "Choose the connections. Each one goes to a DXF file with its sheets: views with "
        "dimensions and welds, detail of each plate and bill of materials.",
    "Milímetros, lámina A3": "Millimetres, A3 sheet",
    "Pulgadas, lámina ANSI B (11 x 17 in)": "Inches, ANSI B sheet (11 x 17 in)",
    "Cotas y láminas": "Dimensions and sheets",
    "Primera lámina": "First sheet",
    "Elegir…": "Choose…",
    "Carpeta": "Folder",
    "Escribir también un PDF con todas las láminas": "Also write a PDF with all the sheets",
    "Exportar": "Export",
    "Carpeta de los archivos": "Folder of the files",
    "Escribiendo…": "Writing…",
    "Escribiendo {name}…": "Writing {name}…",
    "Piezas en STEP": "Pieces in STEP",
    "Elija las conexiones. Cada una sale en un archivo STEP, en milímetros, con sus perfiles, "
    "placas y pernos como sólidos con nombre y las placas con sus agujeros. Las soldaduras no "
    "se incluyen.":
        "Choose the connections. Each one goes to a STEP file, in millimetres, with its shapes, "
        "plates and bolts as solids with a name, and the plates with their holes. The welds are "
        "not included.",
    "Escribe las piezas de una o de todas las conexiones como sólidos con nombre en un archivo "
    "STEP, para abrirlas en otro programa de CAD":
        "Writes the pieces of one or all the connections as solids with a name in a STEP file, "
        "to open them in another CAD program",
    "Archivos STEP escritos: {n}, con {s} piezas.": "STEP files written: {n}, with {s} pieces.",
    "No se pudieron escribir los archivos: {error}": "The files could not be written: {error}",
    "No se pudo escribir {name}: {error}": "{name} could not be written: {error}",
    "agujeros para {b} Ø{d}: con el diámetro del perno":
        "holes for {b} Ø{d}: with the diameter of the bolt",
    "no es un solo sólido": "it is not one solid",
    "sus partes no se unieron": "its parts were not joined",
    "no se cortaron todos sus agujeros": "not all its holes were cut",
    "no se pudo formar «{p}»: {e}": "\"{p}\" could not be formed: {e}",
    "el archivo leído de nuevo no tiene las mismas piezas":
        "the file, read again, does not have the same pieces",
    "No se pudo dibujar {name}: {error}": "{name} could not be drawn: {error}",
    "{name}, por definir: {what}.": "{name}, to be defined: {what}.",
    "Abrir carpeta": "Open folder",
    "No se pudieron escribir los planos: {error}": "The drawings could not be written: {error}",
    "sin plano por ahora": "no drawing yet",
    "Escribe los planos de detalle de una o de todas las conexiones en DXF y PDF: vistas "
    "acotadas, soldaduras, detalle de placas y lista de materiales":
        "Writes the detail drawings of one or all the connections in DXF and PDF: views with "
        "dimensions, welds, detail of the plates and bill of materials",
    "ELEVACIÓN": "ELEVATION",
    "PLANTA": "PLAN",
    "PLANTA BAJO EL ALA SUPERIOR": "PLAN BELOW THE TOP FLANGE",
    "VISTA DESDE LA VIGA": "VIEW FROM THE BEAM",
    "VISTA DESDE EL EXTREMO": "END VIEW",
    "VISTA DE LA PLACA": "VIEW OF THE PLATE",
    "ELEVACIÓN DEL ALMA": "WEB ELEVATION",
    "ELEVACIÓN DEL ALA": "FLANGE ELEVATION",
    "LÁMINA": "SHEET",
    "CONTENIDO": "CONTENT",
    "ESCALA": "SCALE",
    "FECHA": "DATE",
    "REVISÓ": "CHECKED",
    "DIBUJÓ": "DRAWN",
    "DISEÑÓ": "DESIGNED",
    "REVISIÓN": "REVISION",
    "NÚMERO DE PROYECTO": "PROJECT NUMBER",
    "UBICACIÓN": "LOCATION",
    "CLIENTE": "CLIENT",
    "PROYECTO": "PROJECT",
    "TAMAÑO REAL": "FULL SIZE",
    "2 ángulos, tramo A": "2 angles, segment A",
    "2 ángulos, tramo B": "2 angles, segment B",
    "Ángulo, tramo A": "Angle, segment A",
    "Ángulo, tramo B": "Angle, segment B",
    "Anclas": "Anchor rods",
    "Atiezador del alma": "Web stiffener",
    "Atiezador": "Stiffener",
    "Brida": "Flange plate",
    "Brida del tubo A": "Flange plate of tube A",
    "Brida del tubo B": "Flange plate of tube B",
    "Conexión a corte con asiento rigidizado apernado":
        "Bolted stiffened seated shear connection",
    "Conexión a corte con asiento rigidizado": "Stiffened seated shear connection",
    "Conexión a corte con placa de extremo": "Shear end plate connection",
    "Conexión a corte con placa simple extendida": "Extended single plate shear connection",
    "Conexión a corte con placa simple": "Single plate shear connection",
    "Conexión a corte con placas dobladas": "Bent plate shear connection",
    "Conexión a corte con ángulo de asiento": "Unstiffened seated shear connection",
    "Conexión a corte con ángulo doble": "Double angle shear connection",
    "Conexión a momento con alas soldadas": "Welded flange moment connection",
    "Conexión a momento con placa de extremo": "End plate moment connection",
    "Conexión a momento con placas de ala apernadas": "Bolted flange plate moment connection",
    "Conexión a momento con placas de ala soldadas": "Welded flange plate moment connection",
    "Cubreplaca de ala": "Flange splice plate",
    "Cubreplaca del ala horizontal": "Splice plate of the horizontal leg",
    "Cubreplaca del ala vertical": "Splice plate of the vertical leg",
    "Cubreplaca del alma": "Web splice plate",
    "Cubreplaca interior de ala": "Inner flange splice plate",
    "Cubreplaca": "Splice plate",
    "Empalme de columna con penetración parcial": "Column splice with partial joint penetration",
    "Empalme de columna con penetración completa":
        "Column splice with complete joint penetration",
    "Empalme de columna con placas soldadas en taller y apernadas en obra":
        "Column splice with plates shop welded and field bolted",
    "Empalme de columna": "Column splice",
    "Empalme de tubos HSS": "HSS splice",
    "Empalme de tubos HSS con bridas": "HSS splice with flange plates",
    "Empalme de tubos HSS con cubreplacas": "HSS splice with side plates",
    "Empalme de tubos HSS con penetración completa": "HSS splice with complete joint penetration",
    "Empalme de tubos HSS con penetración parcial": "HSS splice with partial joint penetration",
    "Empalme de tubos HSS con placa de tope": "HSS splice with butt plate",
    "Empalme de tubos HSS con placa pasante": "HSS splice with through plate",
    "Empalme de viga con penetración completa": "Beam splice with complete joint penetration",
    "Empalme de viga con placas de ala soldadas": "Beam splice with welded flange plates",
    "Pernos de las alas": "Flange bolts",
    "Pernos del ala horizontal": "Bolts of the horizontal leg",
    "Pernos del ala vertical": "Bolts of the vertical leg",
    "Pernos del alma": "Web bolts",
    "Pernos ciegos": "Blind bolts",
    "Placa base de la columna": "Column base plate",
    "Placa central": "Centre plate",
    "Placa de ala": "Flange plate",
    "Placa de conexión": "Connection plate",
    "Placa de continuidad": "Continuity plate",
    "Placa de corte": "Shear plate",
    "Placa de refuerzo del alma": "Web doubler plate",
    "Placa de relleno": "Filler plate",
    "Placa doblada A": "Bent plate A",
    "Placa doblada B": "Bent plate B",
    "Rigidizador del asiento": "Seat stiffener",
    "Rigidizador del alma": "Web stiffener",
    "Tubo A": "Tube A",
    "Viga de apoyo": "Supporting beam",
    "Viga, tramo derecho": "Beam, right segment",
    "Viga, tramo izquierdo": "Beam, left segment",
    "pretensados": "pretensioned",
    "ajuste apretado (snug-tight)": "snug-tight",
    "deslizamiento crítico": "slip-critical",
    "Ángulo rigidizador": "Stiffener angle",
    "Mortero": "Grout",
    "Pernos de la barra": "Member bolts",
    "Placa en la ranura": "Plate in the slot",
    "Placa de refuerzo del arriostre": "Brace reinforcing plate",
    "Pernos del arriostre a la cartela": "Bolts of the brace to the gusset",
    "Ángulo de ala": "Claw angle",
    "Pernos a la columna": "Bolts to the column",
    "Pernos a la viga": "Bolts to the beam",
    "Las cotas de la elevación salen del nudo: el cruce de los ejes de las barras con el eje "
    "del cordón.":
        "The dimensions of the elevation start at the work point: where the axes of the "
        "members meet the axis of the chord.",
    "Placa superior de la columna": "Column cap plate",
    "Agujeros de acceso para soldar las alas en el alma de la viga, según el procedimiento de "
    "soldadura.":
        "Weld access holes for the flanges in the web of the beam, according to the welding "
        "procedure.",
    "La elevación no muestra el ala de la columna que queda delante.":
        "The elevation does not show the near flange of the column.",
    "Cordón, tramo izquierdo": "Chord, left segment",
    "Cordón, tramo derecho": "Chord, right segment",
    "Pernos de la placa": "Plate bolts",
    "Cordón en quiebre: {a}° el tramo izquierdo y {b}° el derecho (negativo si baja al "
    "alejarse del nudo).":
        "Kinked chord: {a}° the left segment and {b}° the right one (negative when it goes "
        "down away from the joint).",
    "Separación entre los dos tramos del cordón: {g}.":
        "Gap between the two segments of the chord: {g}.",
    "Los pernos del asiento van por fuera del cordón.":
        "The bolts of the seat are outside the chord.",
    "Pernos de la cartela": "Gusset bolts",
    "Pernos del asiento": "Seat bolts",
    "Ranura de {s}: {w} de ancho y {l} de largo como mínimo.":
        "Slot of the {s}: {w} wide and at least {l} long.",
    "Te del alma": "Web tee",
    "Ángulo del alma": "Web angle",
    "Pernos de los ángulos a las alas": "Bolts of the angles to the flanges",
    "Pernos del cordón": "Chord bolts",
    "Placa de las alas doblada en el quiebre del cordón: el dibujo muestra cada tramo por "
    "separado; radio de doblez según el taller.":
        "Flange plate bent at the kink of the chord: the drawing shows each part on its own; "
        "bend radius by the shop.",
    "Los dos ángulos de cada lado del alma se dibujan como una sola pieza.":
        "The two angles at each side of the web are drawn as one piece.",
    "La cartela pasa por una ranura del cordón y se suelda a sus dos caras.":
        "The gusset passes through a slot of the chord and is welded to both of its faces.",
    "Mortero de nivelación entre la placa y el concreto; espesor por definir.":
        "Grout between the plate and the concrete; thickness to be defined.",
    "espesor del mortero de nivelación": "thickness of the grout",
    "Apoyo deslizante: agujeros alargados de {s} a lo largo del cordón, para un movimiento de "
    "{m} a cada lado. Pernos sin apretar.":
        "Sliding support: {s} slots along the chord, for a movement of {m} to each side. Bolts "
        "not tightened.",
    "PJP, SUMA DE LOS DOS LADOS": "PJP, SUM OF BOTH SIDES",
    "Viga en placa embebida en concreto": "Beam on a plate embedded in concrete",
    "VISTA DE LA PLACA EMBEBIDA": "VIEW OF THE EMBEDDED PLATE",
    "Extremos de las barras cortados a la forma del cordón.":
        "Ends of the branches cut to the shape of the chord.",
    "Atiezador en el quiebre": "Stiffener at the kink",
    "PLANTA BAJO LA VIGA": "PLAN BELOW THE BEAM",
    "Viga armada": "Built-up beam",
    "VIGA ARMADA": "BUILT-UP BEAM",
    "Cartela de la viga": "Beam haunch",
    "CARTELA DE LA VIGA": "BEAM HAUNCH",
    "Placa de la viga opuesta": "Plate of the opposite beam",
    "agarre con el concreto {g}": "grip with the concrete {g}",
    "diámetro de los conductos de los pernos en el concreto":
        "diameter of the ducts of the bolts in the concrete",
    "Colocar los conductos con plantilla antes de vaciar el concreto.":
        "Set the ducts with a template before placing the concrete.",
    "Conexión con pernos pasantes en concreto": "Connection with through-bolts in concrete",
    "Soldar la placa simple después de colocar la embebida, a la posición real de la viga.":
        "Weld the single plate after the embedded plate is in place, at the actual position of "
        "the beam.",
    "Viga con pendiente de {a}°; la columna queda vertical y se corta a la pendiente de la "
    "viga. La planta mira en ángulo recto a la viga.":
        "Beam with a slope of {a}°; the column stays vertical and is cut to the slope of the "
        "beam. The plan looks square to the beam.",
    "Riostra del ala inferior de la viga sobre la columna: no está en el dibujo; debe tener la "
    "resistencia y la rigidez del diseño.":
        "Brace of the bottom flange of the beam over the column: it is not in the drawing; it "
        "must have the strength and the stiffness of the design.",
    "El corte pasa por fricción entre la placa y el concreto, con μ = {mu}: superficies "
    "limpias y pernos apretados.":
        "Shear goes by friction between the plate and the concrete, with μ = {mu}: clean "
        "surfaces and tightened bolts.",
    "Refuerzo que supone el diseño, en cada cara: vertical Ø{v} cada {sv} y horizontal Ø{h} "
    "cada {sh}, con recubrimiento de {c}. El armado completo va en los planos de concreto.":
        "Reinforcement that the design assumes, at each face: vertical Ø{v} at {sv} and "
        "horizontal Ø{h} at {sh}, with a cover of {c}. The whole reinforcement is on the "
        "concrete drawings.",
    "Con ganchos a través del espesor en la zona de la conexión.":
        "With cross ties through the thickness at the connection.",
    "Cara de la placa embebida al ras del concreto. Tolerancia de colocación que cubre el "
    "diseño: {x} a los lados y {z} en altura.":
        "Face of the embedded plate flush with the concrete. Placing tolerance that the design "
        "covers: {x} sideways and {z} in height.",
    "Atiezadores ajustados al ala inferior para trabajar por contacto.":
        "Stiffeners fitted to the bottom flange to work in bearing.",
    "Viga de altura variable de placas: {d} de altura sobre la columna, alas de {b} x {tf} y "
    "alma de {tw}. El ala inferior sube {l}° a la izquierda y {r}° a la derecha.{top}":
        "Tapered beam of plates: {d} deep over the column, {b} x {tf} flanges and {tw} web. "
        "The bottom flange rises {l}° to the left and {r}° to the right.{top}",
    "COLUMNA DE CONCRETO, f'c = {fc}": "CONCRETE COLUMN, f'c = {fc}",
    "MURO DE CONCRETO, f'c = {fc}": "CONCRETE WALL, f'c = {fc}",
    "Nudo de armadura con cartela": "Truss joint with a gusset",
    " La superior baja {l}° y {r}°.": " The top one goes down {l}° and {r}°.",
    "Cartela de la viga: {h} de altura, ala de {b} x {tf} y alma de {tw}. Termina a {l} del "
    "eje de la columna a la izquierda y a {r} a la derecha.":
        "Beam haunch: {h} deep, {b} x {tf} flange and {tw} web. It ends {l} from the axis of "
        "the column to the left and {r} to the right.",
    "Arandelas de {w} en la placa posterior.": "{w} washers on the back plate.",
    "Conductos rellenos de mortero en {l} junto a cada cara cargada{f}.":
        "Ducts filled with grout for {l} next to each loaded face{f}.",
    "Fu = {fu}": "Fu = {fu}",
    ", f'c = {fc}": ", f'c = {fc}",
    "Refuerzo vertical que supone el diseño, en cada cara: Ø{d} cada {s}, con el eje a {a} de "
    "la cara. El armado completo va en los planos de concreto.":
        "Vertical reinforcement that the design assumes, at each face: Ø{d} at {s}, with its "
        "axis at {a} from the face. The whole reinforcement is on the concrete drawings.",
    "Refuerzo de anclaje a tracción: {n} ramas Ø{d} por perno de cabeza, a no más de {s} del "
    "perno, con {l} rectos más allá del cono de concreto.":
        "Tension anchor reinforcement: {n} legs Ø{d} for each headed stud, no more than {s} "
        "from the stud, with {l} straight beyond the concrete cone.",
    "Refuerzo de anclaje a corte: {n} ramas de horquillas Ø{d} alrededor de los pernos de "
    "cabeza, con {l} rectos más allá del cono de concreto.":
        "Shear anchor reinforcement: {n} legs of hairpins Ø{d} around the headed studs, with "
        "{l} straight beyond the concrete cone.",
    "Barras con traslape de {o} %: la {b} va sobre la otra. Completar la soldadura de la barra "
    "que queda debajo antes de colocarla.":
        "Branches with an overlap of {o} %: the {b} goes over the other one. Complete the weld "
        "of the branch below before placing it.",
    "Separación entre las barras en la cara del cordón: {g}.":
        "Gap between the branches at the face of the chord: {g}.",
    "Los ejes de las barras se cruzan a {e} del eje del cordón.":
        "The axes of the branches meet at {e} from the axis of the chord.",
    "largo {l} después de soldar": "length {l} after welding",
    "{n} PERNOS DE CABEZA Ø{d}": "{n} HEADED STUDS Ø{d}",
    "Pernos de cabeza Ø{d} soldados a la placa por arco.":
        "Headed studs Ø{d} arc welded to the plate.",
    "Apoyo de armadura en columna con cartela": "Truss support at a column with a gusset",
    "Nudo de armadura con el cordón empalmado": "Truss joint with a spliced chord",
    "Barra derecha": "Right member",
    "Barra inferior": "Bottom member",
    "Barra izquierda": "Left member",
    "Barra superior": "Top member",
    "VISTA DESDE LA ARMADURA": "VIEW FROM THE TRUSS",
    "{names}: eje a {a}° de la horizontal; el extremo de la pieza queda a {d} del punto de "
    "trabajo, sobre su eje.":
        "{names}: axis at {a}° from the horizontal; the end of the piece is at {d} from the "
        "work point, along its axis.",
    "{names}: eje a {a}° de la vertical; el extremo de la pieza queda a {d} del punto de "
    "trabajo, sobre su eje.":
        "{names}: axis at {a}° from the vertical; the end of the piece is at {d} from the work "
        "point, along its axis.",
    "Ángulo de la cartela a la columna": "Angle of the gusset to the column",
    "Ángulo de la cartela a la viga": "Angle of the gusset to the beam",
    "Ángulo de la viga a la columna": "Angle of the beam to the column",
}
