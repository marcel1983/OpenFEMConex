# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""English texts of the import from Excel (gui.import_dialog, support_import, load_sheets)."""

EN: dict[str, str] = {
    "falta la barra a la que corresponden las fuerzas":
        "the member that the forces belong to is missing",
    "el caso {name} tiene dos tipos distintos": "case {name} has two different types",
    "el nudo no tiene estas barras: {names}": "the joint does not have these members: {names}",
    "Barra: solo en los nudos libres. Cada fila tiene las fuerzas de una barra en un caso; el "
    "caso se repite en una fila por barra.":
        "Member: only in free joints. Each row has the forces of a member in a case; the case "
        "is repeated in a row for each member.",
    "Importar": "Import",
    "Plantilla": "Template",
    "Importar de Excel": "Import from Excel",
    "Tablas exportadas a Excel por ETABS o SAP2000 (placas base y vigas a corte simple), o "
    "la plantilla de Excel de este programa (todos los tipos). Nada se agrega hasta aceptar.":
        "Tables exported to Excel by ETABS or SAP2000 (base plates and simple shear "
        "connections), or the Excel template of this program (every type). Nothing is "
        "added until you accept.",
    "Archivo de Excel (.xlsx)": "Excel file (.xlsx)",
    "Elegir archivo…": "Choose file…",
    "<b>Suma de reacciones</b> de todos los apoyos, en los ejes globales, contra la "
    "reacción total del modelo":
        "<b>Sum of reactions</b> of every support, in the global axes, against the total "
        "reaction of the model",
    "Casos de carga (el programa forma las combinaciones)":
        "Load cases (the program forms the combinations)",
    "Combinaciones del modelo, ya factorizadas": "Combinations of the model, already factored",
    "Placa base de la que se toman la placa, el concreto, los anclajes y las soldaduras; "
    "la columna y las cargas son las del archivo":
        "Base plate that gives the plate, the concrete, the anchors and the welds; the "
        "column and the loads are those of the file",
    "Ajustar la placa y los anclajes al tamaño de cada columna":
        "Fit the plate and the anchors to the size of each column",
    "Conserva las distancias de la base modelo a las caras de la columna. Es un punto de "
    "partida, no un diseño":
        "Keeps the distances of the model base to the faces of the column. It is a "
        "starting point, not a design",
    "Separar los grupos: una conexión por cada base":
        "Split the groups: one connection for each base",
    "Sin marcar, las bases con la misma columna y el mismo apoyo son una sola conexión con "
    "las cargas de todas, combinadas nodo por nodo":
        "When not ticked, the bases with the same column and the same support are a single "
        "connection with the loads of all of them, combined joint by joint",
    "En cada grupo, dejar solo las combinaciones que pueden gobernar":
        "In each group, keep only the combinations that can govern",
    "Quita una combinación cuando otras tienen cortantes y momentos iguales o mayores, una "
    "con más carga axial y otra con menos. No depende de la placa ni de los anclajes":
        "Leaves out a combination when others have equal or larger shears and moments, one "
        "with more axial load and another with less. It does not depend on the plate or "
        "the anchors",
    "Base modelo": "Model base",
    "La suma de reacciones no es la del modelo en {names}: puede haber apoyos que no están "
    "en las tablas, como resortes.":
        "The sum of reactions is not that of the model in {names}: there may be supports "
        "that are not in the tables, such as springs.",
    "Agregar ({n})": "Add ({n})",
    "Plantilla de Excel": "Excel template",
    "Elija los tipos de conexión. El archivo lleva una hoja por tipo, con las columnas de "
    "sus cargas; después se lee con Importar de Excel.":
        "Choose the connection types. The file has a sheet for each type, with the columns "
        "of its loads; Import from Excel reads it later.",
    "Escribir las cargas que ya tiene el proyecto": "Write the loads that the project already has",
    "Conexiones importadas: {n}. Con Deshacer se quitan todas.":
        "Connections imported: {n}. Undo removes all of them.",
    "No se pudo leer el archivo: {error}.": "The file could not be read: {error}.",
    "El proyecto define de otra forma estos materiales o secciones, y se usan los del "
    "proyecto: {names}. Revise las conexiones antes de calcularlas.":
        "The project defines these materials or sections in another way, and those of the "
        "project are used: {names}. Check the connections before solving them.",
    "la plantilla no tiene filas con cargas": "the template has no rows with loads",
    "Casos que se importan": "Cases to import",
    "Combinaciones que se importan": "Combinations to import",
    "No se importa": "Not imported",
    "El archivo no tiene la tabla Base Reactions":
        "The file does not have the table Base Reactions",
    "Sin cambios": "No changes",
    "Igual": "Equal",
    "No coincide": "Different",
    "cargas_conexiones.xlsx": "connection_loads.xlsx",
    "Nueva": "New",
    "Cambia sus cargas": "Its loads change",
    "Casos sin fuerzas: {names}.": "Cases without forces: {names}.",
    "Esta conexión no usa {names}.": "This connection does not use {names}.",
    "Sin S_DS los casos E no entran en las combinaciones.":
        "Without S_DS the E cases are not in the combinations.",
    "Datos iniciales del programa": "Initial data of the program",
    "La columna no cabe en la placa: hay que agrandarla.":
        "The column does not fit in the plate: make it larger.",
    "el proyecto ya tiene {name}, que es de otro tipo: {title}":
        "the project already has {name}, which is of another type: {title}",
    "Empotrado": "Fixed",
    "Articulado": "Pinned",
    "Hay que revisar la geometría: {error}.": "The geometry has to be revised: {error}.",
    "Se quitan las combinaciones propias de casos que ya no están.":
        "The own combinations of cases that are no longer there are removed.",
    "no se puede copiar de {name}: es de otro tipo":
        "{name} cannot be copied: it is of another type",
    "no hay una conexión ni una plantilla llamada {name}":
        "there is no connection or template called {name}",
    "plantilla": "template",
    "Instrucciones": "Instructions",
    "Cargas de las conexiones": "Loads of the connections",
    "Cada hoja es de un tipo de conexión y cada fila es un caso de carga de una conexión. "
    "Escriba las filas de una conexión seguidas; si deja el nombre vacío, la fila es de la "
    "conexión de arriba.":
        "Each sheet is for a connection type and each row is a load case of a connection. "
        "Write the rows of a connection together; a row without a name belongs to the "
        "connection above.",
    "Conexión: el nombre. Si ya existe en el proyecto, se cambian sus cargas; si no, se "
    "agrega una nueva.":
        "Connection: the name. If the project already has it, its loads change; if not, a "
        "new one is added.",
    "Ubicación: opcional. Sirve cuando la misma conexión se repite en varios nodos o ejes: "
    "las combinaciones se forman en cada ubicación por separado y la conexión se revisa "
    "con todas.":
        "Location: optional. For a connection that repeats in several joints or axes: the "
        "combinations are formed in each location on its own and the connection is checked "
        "with all of them.",
    "Copiar de: opcional, para una conexión nueva. El nombre de una conexión del proyecto, "
    "o de una de sus plantillas, de la que toma la geometría y los materiales. Vacío: los "
    "datos iniciales del tipo.":
        "Copy from: optional, for a new connection. The name of a connection of the "
        "project, or of one of your templates, that gives the geometry and the materials. "
        "Empty: the initial data of the type.",
    "Tipo: D, L, Lr, S, R, W, WT o E para un caso de servicio, con el que se forman las "
    "combinaciones de ASCE 7. LRFD o ASD para fuerzas que ya son de una combinación.":
        "Type: D, L, Lr, S, R, W, WT or E for a service case, which goes into the ASCE 7 "
        "combinations. LRFD or ASD for forces that already are those of a combination.",
    "La fila amarilla tiene la unidad de cada columna y se puede cambiar. Una celda "
    "también acepta un número con su unidad, como 12 kip.":
        "The yellow row has the unit of each column and can be changed. A cell also takes "
        "a number with its unit, such as 12 kip.",
    "No borre las dos primeras filas, que están ocultas: identifican el tipo y las columnas.":
        "Do not delete the first two rows, which are hidden: they identify the type and "
        "the columns.",
    "hoja {sheet}: este programa no conoce el tipo de conexión {kind}":
        "sheet {sheet}: this program does not know the connection type {kind}",
    "hoja {sheet}: faltan columnas de la plantilla: {names}":
        "sheet {sheet}: columns of the template are missing: {names}",
    "falta el nombre de la combinación": "the name of the combination is missing",
    "el caso {name} está repetido": "case {name} is repeated",
    "una conexión no puede mezclar casos de servicio con fuerzas LRFD o ASD":
        "a connection cannot mix service cases with LRFD or ASD forces",
    "la conexión {name} está en dos hojas": "connection {name} is in two sheets",
    "hoja {sheet}, fila {row}: falta el nombre de la conexión":
        "sheet {sheet}, row {row}: the name of the connection is missing",
    "hoja {sheet}: a unas filas de {name} les falta la ubicación":
        "sheet {sheet}: some rows of {name} do not have their location",
    "el tipo tiene que ser uno de {names}": "the type has to be one of {names}",
    "falta el tipo del caso": "the type of the case is missing",
    "hoja {sheet}, fila {row}: {error}": "sheet {sheet}, row {row}: {error}",
    "{name} no es un número con una unidad válida: {value}":
        "{name} is not a number with a valid unit: {value}",
    "hoja {sheet}: la unidad de la columna {name} no es válida: {unit}":
        "sheet {sheet}: the unit of column {name} is not valid: {unit}",
    "Nodo {joint}: llegan varias columnas; se usa la barra {frame}.":
        "Joint {joint}: several columns reach it; frame {frame} is used.",
    "Falta la tabla {table}: no se sabe qué columna llega a cada apoyo.":
        "The table {table} is missing: the column of each support is not known.",
    "Casos sin un juego único de fuerzas, no se importan: {names}.":
        "Cases without a single set of forces, not imported: {names}.",
    "Casos con muchos pasos, se usa solo el último: {names}.":
        "Cases with many steps, only the last one is used: {names}.",
    "la sección {name} ({shape}) no es una columna de acero W, HSS o tubo":
        "section {name} ({shape}) is not a steel W, HSS or pipe column",
    "ninguno de los casos elegidos tiene reacciones en estos nodos":
        "none of the chosen cases has reactions in these joints",
    "la tabla {table} usa una unidad desconocida: {unit}":
        "table {table} uses an unknown unit: {unit}",
    "el archivo no tiene tablas de ETABS ni de SAP2000: expórtelas desde el programa a "
    "Excel, con sus títulos y unidades":
        "the file has no tables of ETABS or SAP2000: export them from the program to "
        "Excel, with their titles and units",
    "Los espectros de respuesta entran como un caso E con sus valores máximos, en los dos "
    "sentidos.":
        "The response spectra go in as an E case with their maximum values, in both directions.",
    "Casos sin un tipo de carga que se pueda combinar, no entran como casos: {names}.":
        "Cases without a load type that can be combined, not taken as cases: {names}.",
    "Apoyos sin columna, no se importan: {names}.":
        "Supports without a column, not imported: {names}.",
    "Material {name} desconocido: se usa {grade}.": "Unknown material {name}: {grade} is used.",
    "La torsión de la base (hasta {value}) no se importa.":
        "The torsion of the base (up to {value}) is not imported.",
    "falta la columna {name} en las tablas": "column {name} is missing in the tables",
    "faltan estas tablas en el archivo: {names}": "these tables are missing in the file: {names}",
    "{name} (P máx)": "{name} (max P)",
    "{name} (P mín)": "{name} (min P)",
    "empotrada": "fixed",
    "articulada": "pinned",
    "hay casos E: escriba S_DS para formar las combinaciones sísmicas (con 0 se omite el "
    "efecto vertical)":
        "there are E cases: write S_DS to form the seismic combinations (0 leaves out the "
        "vertical effect)",
    "Agrega placas base desde las tablas de ETABS o SAP2000, o conexiones de cualquier "
    "tipo desde la plantilla, con una vista previa":
        "Adds base plates from the tables of ETABS or SAP2000, or connections of any type "
        "from the template, with a preview",
    "Escribe un Excel con las columnas de cargas de cada tipo de conexión, para llenarlo y "
    "después importarlo":
        "Writes an Excel file with the load columns of each connection type, to fill it in "
        "and import it later",
    "Casos de carga de servicio en la base de la columna, en sus ejes: P positiva en "
    "compresión, V y M en la dirección del peralte (eje fuerte), y V y M del eje débil. M "
    "positivo comprime el lado +x y V positivo va hacia +x.":
        "Service load cases at the base of the column, in its axes: P positive in "
        "compression, V and M along the depth (strong axis), and V and M of the weak axis. "
        "A positive M compresses the +x side and a positive V goes towards +x.",
    "Tipo o columna": "Type or column",
    "Ubicación": "Location",
    "Acción": "Action",
    "Compresión": "Compression",
    "Modelo Fx": "Model Fx",
    "Modelo Fy": "Model Fy",
    "Modelo Fz": "Model Fz",
    "Comparación": "Comparison",
    "Copiar de": "Copy from",
    "Placas base (reacciones de los apoyos)": "Base plates (reactions of the supports)",
    "Vigas a corte simple (fuerzas en sus extremos)":
        "Beams with simple shear connections (forces at their ends)",
    "Vigas a corte simple": "Beams with simple shear connections",
    "Viga y apoyo": "Beam and support",
    "Qué importar": "What to import",
    "Conexión modelo": "Model connection",
    "Conexión de la que se toman el tipo, la placa o los ángulos, los pernos y las "
    "soldaduras; la viga, el apoyo y las cargas son los del archivo":
        "Connection that gives the type, the plate or the angles, the bolts and the welds; "
        "the beam, the support and the loads are those of the file",
    "Ajustar los pernos y el destaje al tamaño de cada viga":
        "Fit the bolts and the cope to the size of each beam",
    "Las filas de pernos siguen el peralte de la viga, y una viga sobre otra se destaja "
    "para librar su ala. Es un punto de partida, no un diseño":
        "The rows of bolts follow the depth of the beam, and a beam on a girder is coped to "
        "clear its flange. It is a starting point, not a design",
    "Separar los grupos: una conexión por cada extremo":
        "Separate the groups: one connection for each end",
    "Sin marcar, los extremos con la misma viga y el mismo apoyo son una sola conexión con "
    "las cargas de todos, combinadas extremo por extremo":
        "Unchecked, the ends with the same beam and the same support are a single connection "
        "with the loads of all of them, combined end by end",
    "Quita una combinación cuando otras tienen un cortante igual o mayor en el mismo "
    "sentido, una con más carga axial y otra con menos":
        "Leaves out a combination when others have the same or more shear in the same "
        "direction, one of them with more axial load and another with less",
    "<b>Fuerzas leídas</b> en los extremos, para compararlas con el programa. En cada viga, "
    "el cambio de momento entre sus extremos es el área de sus cortantes":
        "<b>Forces read</b> at the ends, to compare them with the program. In each beam, the "
        "change of moment between its ends is the area of its shears",
    "Los momentos y los cortantes de una viga no concuerdan en {names}: faltan estaciones en "
    "la tabla o sus valores cambiaron.":
        "The moments and the shears of a beam do not agree in {names}: the table lacks "
        "stations or its values were changed.",
    "No coincide en {name}": "Does not match in {name}",
    "Extremo": "End",
    "Mayor V": "Largest V",
    "Mayor P": "Largest P",
    "Diferencia ΔM y ∫V": "Difference ΔM and ∫V",
    "{name} (datos iniciales)": "{name} (initial data)",
    "la tabla {table} no tiene las columnas {names}":
        "the table {table} does not have the columns {names}",
    "No hay extremos de viga articulados que lleguen a una columna o a otra viga.":
        "There are no pinned beam ends that arrive at a column or at another beam.",
    "Falta la tabla de extremos liberados (Frame Releases): se toman los extremos sin momento "
    "en todos los casos.":
        "The table of releases (Frame Releases) is missing: the ends without moment in every "
        "case are taken.",
    "Faltan la tabla de extremos liberados (Frame Releases) y la columna M3: se toman todos "
    "los extremos de viga.":
        "The table of releases (Frame Releases) and the column M3 are missing: every beam end "
        "is taken.",
    "Extremos con momento, no son de corte simple y no se importan: {n}.":
        "Ends with moment, not simple shear, not imported: {n}.",
    "Extremos que no llegan a una columna ni a otra viga, no se importan: {names}.":
        "Ends that do not arrive at a column or at another beam, not imported: {names}.",
    "Vigas o extremos sin fuerzas en las tablas, no se importan: {names}.":
        "Beams or ends without forces in the tables, not imported: {names}.",
    "Vigas con los ejes locales girados, no se importan: {names}.":
        "Beams with rotated local axes, not imported: {names}.",
    "Los espectros de respuesta entran como dos casos E con sus valores máximos: con la axial "
    "de compresión y con la de tracción.":
        "The response spectra come in as two E cases with their largest values: with the "
        "axial force in compression and in tension.",
    "{name} (compresión)": "{name} (compression)",
    "{name} (tracción)": "{name} (tension)",
    "P máx": "max P",
    "P mín": "min P",
    "V máx": "max V",
    "V mín": "min V",
    "ala": "flange",
    "la viga": "the beam",
    "la viga principal": "the girder",
    "{role} {name} ({shape}) no es un perfil del catálogo AISC que esta conexión pueda usar":
        "{role} {name} ({shape}) is not a section of the AISC catalogue that this connection "
        "can use",
    "la columna {name} es redonda: esta conexión usa HSS rectangulares":
        "the column {name} is round: this connection uses rectangular HSS",
    "Escriba la axial y el momento de la columna HSS (Nc y Mc): no se importan.":
        "Enter the axial force and the moment of the HSS column (Nc and Mc): they are not "
        "imported.",
    "ninguno de los casos elegidos tiene fuerzas en estos extremos":
        "none of the chosen cases has forces at these ends",
    "Luces de {a} a {b}: se usa la del extremo con más cortante.":
        "Spans from {a} to {b}: that of the end with the largest shear is used.",
    "La viga llega esviada {angle}° y esta conexión es a escuadra.":
        "The beam arrives skewed {angle}° and this connection is square.",
    "Hay combinaciones que levantan la viga.": "Some combinations lift the beam.",
}
