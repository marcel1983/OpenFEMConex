# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""English texts of the drawings: the sheets and the window that writes them."""

from __future__ import annotations

EN: dict[str, str] = {
    "proyección y longitud de rosca de las anclas":
        "projection and thread length of the anchor rods",
    "soldadura de la columna a la placa base": "weld of the column to the base plate",
    "La unión de cada arriostre con su cartela no está en este plano: sus pernos, agujeros y "
    "soldaduras son los del diseño del arriostre.":
        "The joint of each brace to its gusset is not on this drawing: its bolts, holes and "
        "welds are those of the design of the brace.",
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
    "agujeros de las cartelas para los pernos del arriostre":
        "holes of the gussets for the bolts of the brace",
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
    "Carpeta de los planos": "Folder of the drawings",
    "Dibujando…": "Drawing…",
    "Dibujando {name}…": "Drawing {name}…",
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
}
