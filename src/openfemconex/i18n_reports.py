# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""English texts of the connection reports (data, loads, FEM results, curves,
recommendations, installation requirements and scope) of every connection type.

The report modules write their texts in Spanish; :func:`openfemconex.report.
translate_blocks` looks them up here when the interface is in English. Texts with values
keep their named fields. Imported at the end of :mod:`openfemconex.i18n`.
"""

from __future__ import annotations

from openfemconex.i18n import EN

# -- texts shared by the reports (clauses of the layout checks) -------------------------
_COMMON: dict[str, str] = {
    "AISC 360-22 §J3.4, Tabla J3.4": "AISC 360-22 §J3.4, Table J3.4",
    "AISC 360-22 Tabla J3.4": "AISC 360-22 Table J3.4",
    "AISC 360-22 §J3.4, Tablas J3.4 y J3.5": "AISC 360-22 §J3.4, Tables J3.4 and J3.5",
    "AISC Design Guide 4 y Design Guide 16 (p_f mínimo para el apriete)":
        "AISC Design Guides 4 and 16 (minimum p_f for tightening)",
}

# -- moment-rotation curve of the moment end plate ------------------------------------
_END_PLATE_CURVE: dict[str, str] = {
    "con la zona de panel": "with the panel zone",
    "solo la conexión": "connection only",
    "Rotación θ [mrad]": "Rotation θ [mrad]",
    "Momento M [{unit}]": "Moment M [{unit}]",
}

# -- column supported on a beam -------------------------------------------------------
_COLUMN_ON_BEAM: dict[str, str] = {
    "{col} sobre {beam}, {short} {title}": "{col} on {beam}, {short} {title}",
    ", inclinada {tx}° / {ty}°": ", inclined {tx}° / {ty}°",
    ", {n} pernos de {d}": ", {n} bolts of {d}",
    "Placa base apernada al ala de la viga": "Base plate bolted to the beam flange",
    "Placa apernada con atiezadores de apoyo": "Bolted plate with bearing stiffeners",
    "Columna soldada al ala de la viga": "Column welded to the beam flange",
    "alma (d) a lo largo de la viga": "web (d) along the beam",
    "girada 90°": "turned 90°",
    "Reporte de verificación · {name}": "Design check report · {name}",
    "{name}: columna sobre viga, {short} {title}": "{name}: column on a beam, {short} {title}",
    "AISC 360-22 (Capítulo J, §J10), Manual AISC 16.ª ed. (Partes 7 y 9) y Guías de "
    "Diseño 9 y 13 de AISC.":
        "AISC 360-22 (Chapter J, §J10), AISC Manual 16th ed. (Parts 7 and 9) and AISC "
        "Design Guides 9 and 13.",
    "Número": "Number",
    "Modelo de elementos finitos con CalculiX y verificaciones analíticas.":
        "Finite element model with CalculiX and analytic checks.",
    "Cálculo analítico.": "Analytic design.",
    "AWS D1.1 (unión en T oblicua)": "AWS D1.1 (skewed T-joint)",
    ". Rige: {check} ({combo}), ratio {ratio}.": ". Governs: {check} ({combo}), ratio {ratio}.",
    " · rige: {check} (ratio {ratio})": " · governs: {check} (ratio {ratio})",
    "Elemento": "Element",
    "Vista 3D": "3D view",
    "Esquemas": "Diagrams",
    "Configuraciones": "Configurations",
    "Cómo viaja la fuerza": "Load path",
    "Separación y distancias a los bordes de los pernos en la placa y en el ala de la viga "
    "(§J3.3 a §J3.5), agujeros fuera del filete del alma, columna dentro del ala (A-3) y "
    "proporciones de los atiezadores (§J10.8). No dependen de las cargas: un valor fuera de "
    "estos límites es un error de la disposición.":
        "Bolt spacing and edge distances in the plate and in the beam flange (§J3.3 to "
        "§J3.5), holes clear of the web fillet, column within the flange (A-3) and "
        "proportions of the stiffeners (§J10.8). They do not depend on the loads: a value "
        "outside these limits is an error of the layout.",
    "Verificaciones analíticas": "Analytic checks",
    "Traza de cálculo": "Calculation trace",
    "Esta combinación no se resolvió con CalculiX: solo tiene las verificaciones "
    "analíticas.":
        "This combination was not solved with CalculiX: it has the analytic checks only.",
    "Requisitos de instalación": "Installation requirements",
    # data
    "; huella {length} × {width} mm (a lo largo × a lo ancho)":
        "; footprint {length} × {width} mm (along × across)",
    "{tx}° en la elevación x-z y {ty}° en la y-z (con la vertical); sección {length} × "
    "{width} mm perpendicular al eje. Las fuerzas de las cargas están en ejes de la columna "
    "y se proyectan a los de la viga en la placa; ángulo diedro agudo de la soldadura "
    "ψ = {psi}°.":
        "{tx}° in the x-z elevation and {ty}° in the y-z elevation (from the vertical); "
        "section {length} × {width} mm normal to the axis. The load forces are in column "
        "axes and are projected to the beam axes at the plate; acute dihedral angle of the "
        "weld ψ = {psi}°.",
    "{name} (la misma de arriba)": "{name} (the same as above)",
    "alas arriostradas lateralmente en la columna": "flanges laterally braced at the column",
    "largo no arriostrado de las alas {length}": "unbraced length of the flanges {length}",
    "alas sin arriostrar declaradas": "no flange bracing declared",
    "restricciones a torsión a {span}": "torsional restraints at {span}",
    "sin restricciones a torsión declaradas": "no torsional restraints declared",
    "columna a {distance} del extremo de la viga": "column {distance} from the beam end",
    "columna en el vano": "column within the span",
    "Excentricidad": "Eccentricity",
    "{e} del eje de la columna al alma de la viga": "{e} from the column axis to the beam web",
    "Extremo de la columna": "Column end",
    "cepillado: la compresión pasa por contacto": "milled: compression is carried by bearing",
    "sin cepillar: la compresión pasa por la soldadura":
        "not milled: compression is carried by the weld",
    "CJP de penetración completa": "complete-joint-penetration (CJP) groove weld",
    "filete de {size} alrededor de la columna, {electrode}":
        "{size} fillet all around the column, {electrode}",
    "rosca excluida": "threads excluded",
    "rosca incluida": "threads included",
    "{n} {grade} de {d}: {rows} filas a {pitch} a lo largo de la viga y {cols} a {gage} a "
    "lo ancho; {threads}, agujero {hole}":
        "{n} {grade} of {d}: {rows} rows at {pitch} along the beam and {cols} at {gage} "
        "across; {threads}, {hole} holes",
    "; de deslizamiento crítico, clase A": "; slip-critical, class A",
    "Atiezadores de apoyo": "Bearing stiffeners",
    "{n} pares de {width} × {t}, recorte {clip}": "{n} pairs of {width} × {t}, clip {clip}",
    "{n} par de {width} × {t}, recorte {clip}": "{n} pair of {width} × {t}, clip {clip}",
    "altura completa": "full depth",
    "media altura": "half depth",
    ", filete de {size} al alma": ", {size} fillet to the web",
    # loads
    "Fuerzas de la columna en la cara superior de la placa (o en el ala de la viga en A-3), "
    "en ejes de la viga: x a lo largo de la viga, y a lo ancho, z hacia arriba. N axial "
    "(tracción positiva), Vx y Vy cortantes, Mx momento alrededor del eje de la viga "
    "(torsión de la viga), My momento en el plano de la viga, T torsión de la columna. Mb "
    "es el momento de la viga en la columna (pandeo lateral del alma, §J10.4).":
        "Column forces at the top face of the plate (or at the beam flange in A-3), in beam "
        "axes: x along the beam, y across, z up. N axial (tension positive), Vx and Vy "
        "shears, Mx moment about the beam axis (beam torsion), My moment in the plane of "
        "the beam, T column torsion. Mb is the beam moment at the column (web sidesway "
        "buckling, §J10.4).",
    "Las columnas terminadas en i son las fuerzas de la columna inferior.":
        "The columns ending in i are the forces of the column below.",
    "La columna inferior toma las mismas fuerzas que la superior.":
        "The column below takes the same forces as the column above.",
    # FEM results
    "razón {r}": "ratio {r}",
    "(columna inferior)": "(column below)",
    "Tracción del perno más cargado, con palanca": "Tension of the most loaded bolt, with prying",
    "Cortante del perno más cargado": "Shear of the most loaded bolt",
    "Mayor separación entre placa y ala": "Largest gap between plate and flange",
    "Soldadura de la columna: fuerza normal y cortante por unidad de largo (recta de ajuste "
    "por elemento; pico en una estación)":
        "Column weld: normal force and shear per unit length (line fitted per element; peak "
        "at one station)",
    "Soldadura de la columna inferior: fuerza normal y cortante por unidad de largo (recta "
    "de ajuste por elemento; pico en una estación)":
        "Weld of the column below: normal force and shear per unit length (line fitted per "
        "element; peak at one station)",
    "{n}, {v} (pico {pn}, {pv})": "{n}, {v} (peak {pn}, {pv})",
    "Deformación plástica máxima de la viga (zona de la junta)":
        "Maximum plastic strain of the beam (joint zone)",
    "Deformación plástica máxima de la columna": "Maximum plastic strain of the column",
    "Deformación plástica máxima de las placas": "Maximum plastic strain of the plates",
    "Deformación plástica máxima de los atiezadores":
        "Maximum plastic strain of the stiffeners",
    "Incrementos y tiempo de CalculiX": "CalculiX increments and time",
    "El análisis no convergió: llegó al {pct} % de la carga. Los resultados son los del "
    "último incremento resuelto.":
        "The analysis did not converge: it reached {pct} % of the load. The results are "
        "those of the last solved increment.",
    "Diseño analítico": "Analytic design",
    "Resultados del modelo": "Model results",
    # moment-rotation curve
    "Momento alcanzado M_u ({limit})": "Moment reached M_u ({limit})",
    "Giro de la cabeza de la columna alrededor del eje {axis} de la viga bajo momento puro, "
    "sin factores (el comportamiento de la junta, no su resistencia de diseño). K_i "
    "descuenta la flexión elástica del tramo de columna del modelo; la rotura del primer "
    "perno se marca cuando su tracción llega a F_nt A_b. Da el resorte de giro del apoyo "
    "para el modelo de la estructura.":
        "Rotation of the column top about the beam {axis} axis under pure moment, "
        "unfactored (the behaviour of the joint, not its design strength). K_i removes the "
        "elastic bending of the column segment of the model; the rupture of the first bolt "
        "is marked when its tension reaches F_nt A_b. Gives the rotational spring of the "
        "support for the model of the structure.",
    " / rad": " / rad",
    "Momento máximo de la curva": "Largest moment of the curve",
    "Momento plástico de la columna M_p = F_y Z": "Plastic moment of the column M_p = F_y Z",
    "Giro con la rotura del primer perno (F_nt A_b)":
        "Rotation at the rupture of the first bolt (F_nt A_b)",
    "no se alcanza": "not reached",
    "Rigidez inicial de la junta K_i (secante a M_p/3, sin la columna)":
        "Initial stiffness of the joint K_i (secant at M_p/3, without the column)",
    "K_i · L / EI (L de columna del modelo)": "K_i · L / EI (L of the column in the model)",
    "La curva se detuvo antes del giro previsto: el último punto es el último incremento "
    "resuelto.":
        "The curve stopped before the intended rotation: the last point is the last solved "
        "increment.",
    "rotura del primer perno a tracción": "tension rupture of the first bolt",
    "fin de la curva": "end of the curve",
    "momento plástico de la columna": "plastic moment of the column",
    "el modelo no avanzó más": "the model went no further",
    "rígida (giro de la junta despreciable)": "rigid (negligible joint rotation)",
    # recommendations
    "{check} ({combo}, ratio {ratio})": "{check} ({combo}, ratio {ratio})",
    "El modelo CalculiX da más tracción en el perno que el diseño analítico (palanca "
    "elástica): aumente el espesor de la placa, use pernos de mayor diámetro o más filas, o "
    "agregue atiezadores bajo los pernos.":
        "The CalculiX model gives more bolt tension than the analytic design (elastic "
        "prying): increase the plate thickness, use larger bolts or more rows, or add "
        "stiffeners under the bolts.",
    "Use pernos de mayor diámetro, rosca excluida o más pernos.":
        "Use larger bolts, threads excluded or more bolts.",
    "Aumente el filete de la columna o cepille el extremo para que la compresión vaya por "
    "contacto.":
        "Increase the column fillet or mill the end so that compression is carried by "
        "bearing.",
    "La viga fluye en la junta: agregue atiezadores de apoyo o use una viga de alma más "
    "gruesa.":
        "The beam yields at the joint: add bearing stiffeners or use a beam with a thicker "
        "web.",
    "La columna fluye junto a la placa: use una columna mayor.":
        "The column yields next to the plate: use a larger column.",
    "Aumente el espesor de la placa base.": "Increase the base plate thickness.",
    "Aumente el espesor o el ancho de los atiezadores.":
        "Increase the thickness or the width of the stiffeners.",
    "El modelo no llegó a toda la carga: la junta no la resiste; refuerce la parte que "
    "fluye (vea la deformación plástica).":
        "The model did not reach the full load: the joint cannot carry it; strengthen the "
        "part that yields (see the plastic strain).",
    "Use pernos de mayor diámetro o más filas, o aleje las filas de la columna (más brazo "
    "para el momento).":
        "Use larger bolts or more rows, or move the rows away from the column (a longer "
        "lever arm for the moment).",
    "Use pernos de mayor diámetro o más pernos (tracción y corte juntos).":
        "Use larger bolts or more bolts (tension and shear together).",
    "Use más pernos o de mayor diámetro.": "Use more or larger bolts.",
    "Aumente el espesor de la placa base o acerque los pernos a la columna (menos efecto "
    "palanca).":
        "Increase the base plate thickness or move the bolts closer to the column (less "
        "prying).",
    "El ala de la viga es delgada para la tracción de los pernos: acerque los pernos al "
    "alma, use más pernos o agregue atiezadores.":
        "The beam flange is thin for the bolt tension: move the bolts closer to the web, "
        "use more bolts or add stiffeners.",
    "Aumente el espesor de la placa o use pernos mayores.":
        "Increase the plate thickness or use larger bolts.",
    "Aumente la distancia al borde o el paso de los pernos en la placa.":
        "Increase the edge distance or the pitch of the bolts in the plate.",
    "Use pernos mayores o más pernos (el ala de la viga aplasta).":
        "Use larger or more bolts (the beam flange bears).",
    "Aleje los pernos del borde del ala o aumente el paso.":
        "Move the bolts away from the flange edge or increase the pitch.",
    "Agregue atiezadores bajo la tracción o reduzca la tracción con más brazo entre filas "
    "de pernos.":
        "Add stiffeners under the tension or reduce the tension with a longer lever arm "
        "between bolt rows.",
    "Agregue atiezadores o reparta la tracción en más filas.":
        "Add stiffeners or spread the tension over more rows.",
    "Aumente el espesor de la placa: la columna asienta fuera del ala y la placa trabaja "
    "en voladizo.":
        "Increase the plate thickness: the column sits outside the flange and the plate "
        "works as a cantilever.",
    "Aumente el filete de la columna, use E80XX, una CJP o cepille el extremo para que la "
    "compresión pase por contacto.":
        "Increase the column fillet, use E80XX or a CJP weld, or mill the end so that "
        "compression is carried by bearing.",
    "Use una placa (o atiezadores) de mayor resistencia o una columna de mayor área.":
        "Use a stronger plate (or stiffeners) or a column with a larger area.",
    "Agregue atiezadores de apoyo o una placa base más larga y gruesa (reparte la carga en "
    "más largo).":
        "Add bearing stiffeners or a longer and thicker base plate (spreads the load over "
        "a longer length).",
    "Agregue atiezadores de apoyo o una placa base más larga.":
        "Add bearing stiffeners or a longer base plate.",
    "Arriostre lateralmente las alas en la columna o agregue atiezadores.":
        "Brace the flanges laterally at the column or add stiffeners.",
    "Agregue atiezadores de altura completa entre las dos columnas.":
        "Add full-depth stiffeners between the two columns.",
    "Aumente el espesor o el ancho de los atiezadores, o use dos pares.":
        "Increase the thickness or the width of the stiffeners, or use two pairs.",
    "Aumente el ancho o el espesor de los atiezadores, o reduzca el recorte de la esquina.":
        "Increase the width or the thickness of the stiffeners, or reduce the corner clip.",
    "Aumente el filete de los atiezadores al alma.":
        "Increase the fillet of the stiffeners to the web.",
    "Ensanche los atiezadores (§J10.8: al menos b_f/3 − t_w/2).":
        "Widen the stiffeners (§J10.8: at least b_f/3 − t_w/2).",
    "Use atiezadores más gruesos (§J10.8 y relación ancho a espesor).":
        "Use thicker stiffeners (§J10.8 and width-to-thickness ratio).",
    "Declare o agregue restricciones a la torsión de la viga (vigas transversales o "
    "puntales) más cerca de la columna, o centre la columna sobre el alma.":
        "Declare or add torsional restraints of the beam (cross beams or struts) closer to "
        "the column, or center the column over the web.",
    "Agrande la placa o separe los pernos (Tablas J3.3 y J3.4).":
        "Enlarge the plate or spread the bolts (Tables J3.3 and J3.4).",
    "Reduzca la separación de los pernos en la placa (§J3.5).":
        "Reduce the bolt spacing in the plate (§J3.5).",
    "Acerque los pernos al alma (gramil menor): falta distancia al borde del ala.":
        "Move the bolts closer to the web (smaller gage): the flange edge distance is short.",
    "Separe los pernos (al menos 2 2/3 d, preferible 3 d).":
        "Spread the bolts (at least 2 2/3 d, preferably 3 d).",
    "Reduzca la separación de los pernos (§J3.5).": "Reduce the bolt spacing (§J3.5).",
    "Aumente el gramil: los agujeros deben quedar fuera del filete entre el ala y el alma.":
        "Increase the gage: the holes must be clear of the fillet between flange and web.",
    "La columna no cabe sobre el ala: use una placa base apernada (A-1) o gire la columna.":
        "The column does not fit on the flange: use a bolted base plate (A-1) or turn the "
        "column.",
    "Corrija los datos que intervienen en esta verificación.":
        "Correct the data that enter this check.",
    "Revise los datos que intervienen en esta verificación.":
        "Review the data that enter this check.",
    # installation requirements
    "Extremo de la columna cortado a escuadra y cepillado o fresado, en contacto pleno con "
    "la placa o el ala (§M2.6): la compresión pasa por contacto y la soldadura solo toma la "
    "tracción y el corte.":
        "Column end cut square and milled, in full contact with the plate or the flange "
        "(§M2.6): compression is carried by bearing and the weld takes only tension and "
        "shear.",
    "Placa base plana después de soldar la columna (enderezada si la soldadura la deforma) "
    "y asentada sobre el ala de la viga en todo su contacto.":
        "Base plate flat after welding the column (straightened if the weld distorts it) "
        "and seated on the beam flange over its whole contact.",
    "Agujeros de la placa y del ala de la viga alineados; los del ala fuera del filete "
    "entre el ala y el alma.":
        "Holes of the plate and of the beam flange aligned; the flange holes clear of the "
        "fillet between flange and web.",
    "Pernos pretensados (Tabla J3.1) con un método aprobado y superficies de contacto "
    "limpias, clase A.":
        "Bolts pretensioned (Table J3.1) with an approved method and clean faying "
        "surfaces, class A.",
    "Pernos al menos ajustados (snug-tight); pretensados si hay tracción que se invierte, "
    "vibración o fatiga.":
        "Bolts at least snug-tight; pretensioned under reversing tension, vibration or "
        "fatigue.",
    "Atiezadores de apoyo ajustados (o soldados) al ala cargada y soldados al alma con el "
    "filete de los datos, a cada lado del alma y bajo la columna.":
        "Bearing stiffeners fitted (or welded) to the loaded flange and welded to the web "
        "with the fillet of the data, on each side of the web and under the column.",
    "Restricciones a la torsión de la viga (vigas transversales, puntales o diafragmas) a "
    "la distancia de los datos, construidas antes de cargar la columna.":
        "Torsional restraints of the beam (cross beams, struts or diaphragms) at the "
        "distance of the data, built before the column is loaded.",
    "Alas de la viga arriostradas lateralmente en la columna, como se declaró (§J10.4 no "
    "aplica).":
        "Beam flanges laterally braced at the column, as declared (§J10.4 does not apply).",
    "Soldaduras de la columna del tamaño de los datos alrededor de todo el contorno, con "
    "inspección visual según AWS D1.1.":
        "Column welds of the size of the data all around the outline, with visual "
        "inspection per AWS D1.1.",
    # scope and limitations
    "Columna vertical o inclinada (hasta 30° por eje, no en A-4) sobre el ala superior de "
    "una viga W. Las fuerzas son las del extremo de la columna en la placa: en ejes de la "
    "viga, o de la columna si está inclinada (se proyectan a los de la viga). La "
    "resistencia de la columna y de la viga como miembros va en el análisis global.":
        "Vertical or inclined column (up to 30° per axis, not in A-4) on the top flange of "
        "a W beam. The forces are those of the column end at the plate: in beam axes, or "
        "in column axes when it is inclined (projected to the beam axes). The strength of "
        "the column and of the beam as members belongs to the global analysis.",
    "Pernos con el eje neutro elástico de la Parte 7 del Manual (zona en contacto igual al "
    "traslape de la placa con el ala) y efecto palanca de la Parte 9 en la placa y en el "
    "ala de la viga.":
        "Bolts with the elastic neutral axis of Manual Part 7 (contact zone equal to the "
        "overlap of the plate with the flange) and Part 9 prying in the plate and in the "
        "beam flange.",
    "Alma de la viga con §J10.2 a §J10.5; con atiezadores de apoyo, los atiezadores toman "
    "toda la compresión como columna con 25 t_w de alma (12 t_w en un extremo), "
    "L_c = 0.75 h (§J10.8, §J4.4), y las verificaciones del alma no aplican.":
        "Beam web per §J10.2 to §J10.5; with bearing stiffeners, the stiffeners take all "
        "the compression as a column with 25 t_w of web (12 t_w at an end), L_c = 0.75 h "
        "(§J10.8, §J4.4), and the web checks do not apply.",
    "Torsión de la viga con la analogía de flexión de las alas de la Guía de Diseño 9: con "
    "torsión y sin restricciones declaradas, la verificación no cumple. Cuenta en el "
    "veredicto como las demás.":
        "Beam torsion with the flange-bending analogy of Design Guide 9: with torsion and "
        "no declared restraints, the check fails. It counts in the verdict like the "
        "others.",
    "El veredicto es el peor entre el diseño analítico y el modelo CalculiX: si uno no "
    "cumple, la conexión no cumple. Modelo CalculiX para columnas W y HSS rectangulares "
    "(las HSS redondas solo con el diseño analítico): pernos ajustados sin pretensión, "
    "contacto sin fricción entre la placa y el ala, extremos de la viga empotrados a 1.5 d "
    "de la columna.":
        "The verdict is the worse of the analytic design and the CalculiX model: if either "
        "fails, the connection fails. CalculiX model for W and rectangular HSS columns "
        "(round HSS with the analytic design only): snug-tight bolts without pretension, "
        "frictionless contact between plate and flange, beam ends fixed at 1.5 d from the "
        "column.",
    "Sin requisitos sísmicos (AISC 341): para sistemas sísmicos, revise ASCE 7 §12.3.3.3 "
    "(elementos que soportan columnas discontinuas).":
        "No seismic requirements (AISC 341): for seismic systems, check ASCE 7 §12.3.3.3 "
        "(elements supporting discontinuous columns).",
}

# -- moment end plate ------------------------------------------------------------------
_END_PLATE: dict[str, str] = {
    ", sísmica": ", seismic",
    "{beam} a {column}, {layout}": "{beam} to {column}, {layout}",
    "gramil {g}": "gage {g}",
    "filete de {size} a cada lado": "{size} fillet on each side",
    "espesor {t}, {grade}, alto p_ext {h}, largo {length} (Guía de Diseño 39); soldadura "
    "a la placa: {plate}; al ala: {flange}":
        "thickness {t}, {grade}, height p_ext {h}, length {length} (Design Guide 39); weld "
        "to the plate: {plate}; to the flange: {flange}",
    "el del alma de la viga": "that of the beam web",
    "alas con filete de {size}": "flanges with {size} fillets",
    "alas con penetración completa y refuerzo de {size}":
        "flanges with complete joint penetration and {size} reinforcement",
    "alas con penetración completa": "flanges with complete joint penetration",
    "alma con filete de {size} a cada lado": "web with {size} fillets on each side",
    "alma con penetración completa": "web with complete joint penetration",
    "extensión": "extension",
    "rigidizador": "stiffener",
    "unión al ala": "connected to the flange",
    "; vigas a ambos lados": "; beams on both sides",
    "{grade} de {d}, {n} en el ala traccionada": "{grade} of {d}, {n} at the tension flange",
    ", ajustados sin pretensión": ", snug-tight without pretension",
    ", pretensados": ", pretensioned",
    "; solo 2 pernos en el ala comprimida": "; only 2 bolts at the compression flange",
    "placas de continuidad de {t}": "{t} continuity plates",
    "placa doble de {t}": "{t} doubler plate",
    "Columna rigidizada": "Stiffened column",
    "Continua arriba y abajo del nudo": "Continuous above and below the joint",
    "Termina en el nudo, {d} sobre el borde superior de la placa":
        "Ends at the joint, {d} above the top edge of the plate",
    " (§J10: resistencias del alma reducidas)": " (§J10: reduced web strengths)",
    "{system}, conexión precalificada {conn} (AISC 358-22 cap. 6), luz libre {span}":
        "{system}, prequalified connection {conn} (AISC 358-22 Ch. 6), clear span {span}",
    "Rigidizador de la extensión": "Extension stiffener",
    "Fuerzas de la viga en la cara de la columna: V cortante, M momento, P axial positiva "
    "en compresión; Vc y Pc cortante de piso y axial de la columna para la zona de panel.":
        "Beam forces at the column face: V shear, M moment, P axial positive in "
        "compression; Vc and Pc story shear and column axial force for the panel zone.",
    "Fuerzas de la viga en la cara de la columna: V cortante, M momento, P axial positiva "
    "en compresión.":
        "Beam forces at the column face: V shear, M moment, P axial positive in "
        "compression.",
    "Tracción total en los pernos": "Total bolt tension",
    "Tracción del perno más cargado (con acción de palanca)":
        "Tension of the most loaded bolt (with prying)",
    "Compresión de la placa sobre el ala de la columna":
        "Compression of the plate on the column flange",
    "Presión de contacto máxima": "Maximum contact pressure",
    "Deformación plástica de la placa (media por elemento)":
        "Plastic strain of the plate (element average)",
    "von Mises máximo en el ala de la columna": "Maximum von Mises stress in the column flange",
    "Deformación plástica del ala de la columna (media por elemento)":
        "Plastic strain of the column flange (element average)",
    "Deformación plástica de los rigidizadores (media por elemento)":
        "Plastic strain of the stiffeners (element average)",
    "Momento solo, creciente hasta 1.5 veces el mayor de las combinaciones, con los pernos "
    "pretensados (T_b = {tb} kN).":
        "Moment only, increasing up to 1.5 times the largest of the combinations, with "
        "pretensioned bolts (T_b = {tb} kN).",
    "La rotación es la del extremo de la viga, sin su deformación elástica, respecto de la "
    "sección de la columna en el eje de la viga: incluye la distorsión por cortante de la "
    "zona de panel.":
        "The rotation is that of the beam end, without its elastic deformation, relative "
        "to the column section at the beam axis: it includes the shear distortion of the "
        "panel zone.",
    "La rotación es la del extremo de la viga, sin su deformación elástica, respecto del "
    "ala de la columna sobre el alma entre las alas de la viga: solo la conexión (placa, "
    "pernos y flexión local del ala), sin la zona de panel.":
        "The rotation is that of the beam end, without its elastic deformation, relative "
        "to the column flange over the web between the beam flanges: the connection only "
        "(plate, bolts and local flange bending), without the panel zone.",
    "La flexión del tramo de columna del modelo no se incluye.":
        "The bending of the column segment of the model is not included.",
    "Clasificación según el comentario de AISC 360-22 §B3.4: FR si K_s·L/EI ≥ {fr}, simple "
    "si ≤ {simple}, PR entre ambos.":
        "Classification per the AISC 360-22 §B3.4 Commentary: FR if K_s·L/EI ≥ {fr}, simple "
        "if ≤ {simple}, PR in between.",
    "La curva se calcula con CalculiX: use Análisis › Resolver (se resuelve siempre, aunque "
    "no haya combinaciones marcadas).":
        "The curve is computed with CalculiX: use Analysis › Solve (it is always solved, "
        "even with no combination ticked).",
    "Momento de servicio M_s": "Service moment M_s",
    "Rotación en servicio θ_s": "Service rotation θ_s",
    "Rigidez secante K_s = M_s/θ_s": "Secant stiffness K_s = M_s/θ_s",
    "Rigidez inicial": "Initial stiffness",
    "Luz de la viga L": "Beam span L",
    "Clasificación": "Classification",
    "totalmente restringida (FR)": "fully restrained (FR)",
    "parcialmente restringida (PR)": "partially restrained (PR)",
    "K_s·L/EI {label} (comparación)": "K_s·L/EI {label} (comparison)",
    "Momento máximo alcanzado": "Largest moment reached",
    "{m} a {theta} mrad": "{m} at {theta} mrad",
    "(el modelo no resiste más)": "(the model carries no more)",
    "Momento a {theta} mrad": "Moment at {theta} mrad",
    "Curva momento-rotación": "Moment-rotation curve",
    "{name}: viga-columna a momento con placa de extremo":
        "{name}: beam-to-column moment end plate",
    "AISC 360-22, AISC Design Guide 16 y Design Guide 4":
        "AISC 360-22, AISC Design Guide 16 and Design Guide 4",
    "AISC 360-22, AISC Design Guide 16 y Design Guide 4, AISC 358-22 y AISC 341-22":
        "AISC 360-22, AISC Design Guides 16 and 4, AISC 358-22 and AISC 341-22",
    "Modelo de elementos finitos con CalculiX (viga elástica, placa y ala de la columna "
    "elastoplásticas, contacto placa-ala, pernos solo a tracción) y verificaciones "
    "analíticas.":
        "Finite element model with CalculiX (elastic beam, elastic-plastic plate and "
        "column flange, plate-to-flange contact, tension-only bolts) and analytic checks.",
    "Cálculo analítico (sin modelo de elementos finitos: resuelva con CalculiX para "
    "agregarlo).":
        "Analytic design (no finite element model: solve with CalculiX to add it).",
    "Estados límite de la columna": "Column limit states",
    "Separación mínima entre pernos (§J3.3), distancia mínima a los bordes de la placa y "
    "del ala de la columna (§J3.4, Tabla J3.4) y holgura de las filas a las alas de la "
    "viga. No dependen de las cargas.":
        "Minimum bolt spacing (§J3.3), minimum edge distance to the plate and to the "
        "column flange (§J3.4, Table J3.4) and clearance of the rows to the beam flanges. "
        "They do not depend on the loads.",
    "Diseño sísmico (AISC 358-22 y AISC 341-22)": "Seismic design (AISC 358-22 and AISC 341-22)",
    "Diseño por capacidad para el momento probable en la rótula plástica de la viga; no "
    "depende de las combinaciones de carga (LRFD).":
        "Capacity design for the probable moment at the beam plastic hinge; it does not "
        "depend on the load combinations (LRFD).",
    "Pórtico especial (SMF)": "Special moment frame (SMF)",
    "Pórtico intermedio (IMF)": "Intermediate moment frame (IMF)",
    # recommendations
    "Separe los pernos (gramil o paso entre filas) al menos 2⅔ d, mejor 3 d, o use pernos "
    "de menor diámetro.":
        "Spread the bolts (gage or pitch between rows) at least 2⅔ d, preferably 3 d, or "
        "use smaller bolts.",
    "Aumente el ancho o la extensión de la placa, o reduzca el gramil, para dejar la "
    "distancia al borde de la Tabla J3.4.":
        "Increase the width or the extension of the plate, or reduce the gage, to leave "
        "the edge distance of Table J3.4.",
    "Reduzca el gramil o use una columna de ala más ancha; si la columna termina en el "
    "nudo, prolónguela sobre la placa.":
        "Reduce the gage or use a column with a wider flange; if the column ends at the "
        "joint, extend it above the plate.",
    "Aleje las filas de pernos de las alas de la viga (p_f ≥ d_b + ½ in) para poder "
    "apretarlos.":
        "Move the bolt rows away from the beam flanges (p_f ≥ d_b + ½ in) so that they can "
        "be tightened.",
    "Aumente el espesor de la placa de extremo, acerque las filas de pernos a las alas de "
    "la viga (menor p_f) o cambie a una placa extendida rigidizada (4ES u 8ES).":
        "Increase the end-plate thickness, move the bolt rows closer to the beam flanges "
        "(smaller p_f) or change to a stiffened extended plate (4ES or 8ES).",
    "Aumente el diámetro o el grado de los pernos, o use una placa con más filas (8ES o "
    "multifila). Una placa más gruesa elimina la acción de palanca.":
        "Increase the bolt diameter or grade, or use a plate with more rows (8ES or "
        "multiple row). A thicker plate removes the prying action.",
    "Aumente el espesor o el ancho de la placa de extremo: la extensión no resiste el "
    "cortante de la mitad de la fuerza del ala.":
        "Increase the thickness or the width of the end plate: the extension cannot carry "
        "the shear of half the flange force.",
    "Aumente el diámetro o el grado de los pernos del lado comprimido, o el espesor de la "
    "placa y del ala de la columna (aplastamiento y desgarre).":
        "Increase the diameter or grade of the compression-side bolts, or the thickness of "
        "the plate and of the column flange (bearing and tearout).",
    "Aumente el filete de la soldadura del alma a la placa, o use penetración completa.":
        "Increase the fillet of the web-to-plate weld, or use complete joint penetration.",
    "Aumente el filete de las alas a la placa o use soldadura de penetración completa.":
        "Increase the flange-to-plate fillet or use a complete-joint-penetration weld.",
    "Agregue placas de continuidad a la altura de las alas de la viga o placas de respaldo "
    "del ala, o use una columna con ala más gruesa.":
        "Add continuity plates at the level of the beam flanges or flange backing plates, "
        "or use a column with a thicker flange.",
    "Agregue placas de continuidad a la altura de las alas de la viga, o use una columna "
    "con alma más gruesa.":
        "Add continuity plates at the level of the beam flanges, or use a column with a "
        "thicker web.",
    "Aumente el espesor o el ancho de las placas de continuidad, o sus soldaduras a la "
    "columna.":
        "Increase the thickness or the width of the continuity plates, or their welds to "
        "the column.",
    "Agregue una placa doble en el alma de la columna en la zona de panel, o use una "
    "columna con alma más gruesa.":
        "Add a doubler plate on the column web in the panel zone, or use a column with a "
        "thicker web.",
    "Aumente el espesor de la placa doble o su soldadura a las alas de la columna.":
        "Increase the doubler plate thickness or its weld to the column flanges.",
    "La viga no es de alta ductilidad: elija un perfil con alas más compactas (b_f/2t_f "
    "menor).":
        "The beam is not highly ductile: choose a shape with more compact flanges (smaller "
        "b_f/2t_f).",
    "La viga no es de alta ductilidad: elija un perfil con alma más compacta.":
        "The beam is not highly ductile: choose a shape with a more compact web.",
    "Elija una columna que cumpla los límites de la conexión precalificada y de ductilidad "
    "(alas y alma más compactas, peralte dentro del límite).":
        "Choose a column that meets the limits of the prequalified connection and of "
        "ductility (more compact flanges and web, depth within the limit).",
    "Aumente la columna (mayor Z_x) o reduzca la viga: la columna debe ser más fuerte que "
    "la viga en el nudo.":
        "Use a larger column (larger Z_x) or a smaller beam: the column must be stronger "
        "than the beam at the joint.",
    "Agregue una placa doble en la zona de panel o use una columna con alma más gruesa.":
        "Add a doubler plate in the panel zone or use a column with a thicker web.",
    "Aumente el espesor del rigidizador de la extensión o reduzca su esbeltez.":
        "Increase the thickness of the extension stiffener or reduce its slenderness.",
    "Ajuste la placa o los pernos a los límites de la conexión precalificada (espesor, "
    "ancho, gramil, distancias y diámetro de pernos) y vuelva a resolver.":
        "Bring the plate or the bolts within the limits of the prequalified connection "
        "(thickness, width, gage, distances and bolt diameter) and solve again.",
    "Revise los datos de la conexión precalificada que intervienen en esta verificación.":
        "Review the data of the prequalified connection that enter this check.",
    # installation requirements
    "Planitud: la placa de extremo debe quedar plana después de soldar la viga, para que "
    "apoye en el ala de la columna en toda la zona comprimida como supone el análisis. Si "
    "la soldadura la deforma, enderécela antes del montaje.":
        "Flatness: the end plate must be flat after welding the beam, so that it bears on "
        "the column flange over the whole compression zone as the analysis assumes. If the "
        "weld distorts it, straighten it before erection.",
    "Acerque la placa al ala de la columna hasta el contacto firme antes de apretar los "
    "pernos; no use los pernos para cerrar una holgura entre placa y columna.":
        "Bring the plate against the column flange until firm contact before tightening "
        "the bolts; do not use the bolts to close a gap between plate and column.",
    "Pernos ajustados sin pretensión (snug-tight), como en el cálculo. Si la conexión "
    "lleva cargas cíclicas, de fatiga o sísmicas, deben ir pretensados.":
        "Snug-tight bolts without pretension, as in the calculation. If the connection "
        "carries cyclic, fatigue or seismic loads, they must be pretensioned.",
    "Pernos pretensados según AISC 360-22 tabla J3.1 con un método aprobado (giro de "
    "tuerca, indicador directo de tensión o llave calibrada), apretando del centro hacia "
    "los bordes. El cálculo de la acción de palanca supone esa pretensión.":
        "Bolts pretensioned per AISC 360-22 Table J3.1 with an approved method (turn-of-nut, "
        "direct tension indicator or calibrated wrench), tightening from the center towards "
        "the edges. The prying calculation assumes that pretension.",
    "Soldadura de las alas de la viga a la placa de penetración completa, con inspección "
    "por ultrasonido; quite el respaldo y repase la raíz si el procedimiento lo pide.":
        "Complete-joint-penetration weld of the beam flanges to the plate, with ultrasonic "
        "testing; remove the backing and back-gouge the root if the procedure requires it.",
    "Placas de continuidad a la altura de las alas de la viga, ajustadas contra el alma y "
    "con los recortes de esquina indicados, soldadas a las alas de la columna como en los "
    "datos.":
        "Continuity plates at the level of the beam flanges, fitted against the web with "
        "the specified corner clips, welded to the column flanges as in the data.",
    "Placa doble del alma ajustada contra el alma de la columna y soldada a las alas en "
    "toda la altura de la zona de panel.":
        "Web doubler plate fitted against the column web and welded to the flanges over "
        "the full height of the panel zone.",
    "Conexión sísmica precalificada (AISC 358-22): respete los límites de precalificación "
    "de perfiles, placa y pernos, use pernos pretensados y las soldaduras de demanda "
    "crítica con su inspección y ensayos. La zona protegida de la viga no admite "
    "perforaciones, conectores ni soldaduras de otros elementos.":
        "Prequalified seismic connection (AISC 358-22): keep to the prequalification limits "
        "of shapes, plate and bolts, use pretensioned bolts and the demand-critical welds "
        "with their inspection and testing. The protected zone of the beam admits no holes, "
        "connectors or welds of other elements.",
    # scope and limitations
    "Viga unida al ala de la columna (eje fuerte), con dos pernos por fila.":
        "Beam connected to the column flange (strong axis), with two bolts per row.",
    "Resistencia de la placa por líneas de fluencia y fuerzas en los pernos con acción de "
    "palanca según AISC Design Guide 16 (y Design Guide 4 para 8ES); demás estados límite "
    "según AISC 360-22.":
        "Plate strength by yield lines and bolt forces with prying per AISC Design Guide 16 "
        "(and Design Guide 4 for 8ES); other limit states per AISC 360-22.",
    "La carga axial de la viga se convierte en un momento equivalente sumado al momento de "
    "la combinación.":
        "The axial force of the beam becomes an equivalent moment added to the moment of "
        "the combination.",
    "El cortante lo toman los pernos del lado comprimido.":
        "The shear is taken by the compression-side bolts.",
    "Modelo CalculiX: viga elástica; placa, rigidizadores y tramo de columna "
    "elastoplásticos (alas, alma, placas de continuidad de todo el peralte y placa doble), "
    "empotrado a un peralte de columna de la placa; pernos ajustados sin pretensión que "
    "toman el cortante. El alma, la zona de panel, las placas de continuidad y las "
    "soldaduras de penetración completa se verifican además de forma analítica.":
        "CalculiX model: elastic beam; elastic-plastic plate, stiffeners and column segment "
        "(flanges, web, full-depth continuity plates and doubler plate), fixed one column "
        "depth from the plate; snug-tight bolts without pretension that take the shear. "
        "The web, the panel zone, the continuity plates and the complete-joint-penetration "
        "welds are also checked analytically.",
    "Curva momento-rotación con pernos pretensados y momento solo; con la zona de panel o "
    "solo de la conexión según la opción del proyecto, sin la flexión del tramo de columna "
    "del modelo.":
        "Moment-rotation curve with pretensioned bolts and moment only; with the panel zone "
        "or of the connection only per the project option, without the bending of the "
        "column segment of the model.",
    "El diseño sísmico revisa la conexión precalificada para el momento probable de la "
    "viga; no reemplaza la revisión del pórtico.":
        "The seismic design checks the prequalified connection for the probable moment of "
        "the beam; it does not replace the check of the frame.",
}

for _texts in (_COMMON, _END_PLATE_CURVE, _COLUMN_ON_BEAM, _END_PLATE):
    for _es, _en in _texts.items():
        EN.setdefault(_es, _en)
