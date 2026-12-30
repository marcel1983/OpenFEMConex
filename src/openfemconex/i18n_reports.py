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
from openfemconex.i18n_free_joint import FREE_JOINT
from openfemconex.i18n_truss_ends import TRUSS_ENDS

# -- texts shared by the reports (clauses of the layout checks) -------------------------
_COMMON: dict[str, str] = {
    "AISC 360-22 §J3.5, Tabla J3.4": "AISC 360-22 §J3.5, Table J3.4",
    "AISC 360-22 Tabla J3.4": "AISC 360-22 Table J3.4",
    "AISC 360-22 §J3.5, Tablas J3.4 y J3.5": "AISC 360-22 §J3.5, Tables J3.4 and J3.5",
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
    "(§J3.4 a §J3.6), agujeros fuera del filete del alma, columna dentro del ala (A-3) y "
    "proporciones de los atiezadores (§J10.8). No dependen de las cargas: un valor fuera de "
    "estos límites es un error de la disposición.":
        "Bolt spacing and edge distances in the plate and in the beam flange (§J3.4 to "
        "§J3.6), holes clear of the web fillet, column within the flange (A-3) and "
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
    "Reduzca la separación de los pernos en la placa (§J3.6).":
        "Reduce the bolt spacing in the plate (§J3.6).",
    "Acerque los pernos al alma (gramil menor): falta distancia al borde del ala.":
        "Move the bolts closer to the web (smaller gage): the flange edge distance is short.",
    "Separe los pernos (al menos 2 2/3 d, preferible 3 d).":
        "Spread the bolts (at least 2 2/3 d, preferably 3 d).",
    "Reduzca la separación de los pernos (§J3.6).": "Reduce the bolt spacing (§J3.6).",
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
    "cumple, la conexión no cumple. Modelo CalculiX: pernos ajustados sin pretensión, "
    "contacto sin fricción entre la placa y el ala, extremos de la viga empotrados a 1.5 d "
    "de la columna.":
        "The verdict is the worse of the analytic design and the CalculiX model: if either "
        "fails, the connection fails. CalculiX model: snug-tight bolts without pretension, "
        "frictionless contact between plate and flange, beam ends fixed at 1.5 d from the "
        "column.",
    "Sin requisitos sísmicos (AISC 341): para sistemas sísmicos, revise ASCE 7 §12.3.3.3 "
    "(elementos que soportan columnas discontinuas).":
        "No seismic requirements (AISC 341): for seismic systems, check ASCE 7 §12.3.3.3 "
        "(elements supporting discontinuous columns).",
}

# -- moment end plate ------------------------------------------------------------------
_COLUMN_ON_HSS: dict[str, str] = {
    "Columna soldada sobre viga HSS": "Column welded on an HSS beam",
    "Rama equivalente": "Equivalent branch",
    "Placa de apoyo": "Bearing plate",
    "a la placa": "to the plate",
    "al tubo": "to the tube",
    "{n}, {v}": "{n}, {v}",
    "{name}, {grade}; cara superior de {B} mm, alto {H} mm, pared {t} mm; {end}":
        "{name}, {grade}; top face {B} mm wide, {H} mm deep, wall {t} mm; {end}",
    "B_b × H_b = {Bb} × {Hb} mm, β = {beta}": "B_b × H_b = {Bb} × {Hb} mm, β = {beta}",
    "{length} × {width} × {t}, {grade}; filete de {w} al tubo":
        "{length} × {width} × {t}, {grade}; {w} fillet to the tube",
    "Sobre una viga HSS: Mb y Nb son el momento y la fuerza axial de la viga en la columna "
    "(Q_f de §K1.3).":
        "On an HSS beam: Mb and Nb are the moment and the axial force of the beam at the "
        "column (Q_f of §K1.3).",
    "AISC 360-22 (Capítulos J y K, §H3) y Guía de Diseño 3 de CIDECT.":
        "AISC 360-22 (Chapters J and K, §H3) and CIDECT Design Guide 3.",
    "Límites de aplicación de las Tablas K3.2A/K4.2A, distancia al extremo del tubo (Ec. K1-7) y "
    "columna dentro del ancho del tubo. No dependen de las cargas: un valor fuera de estos "
    "límites es un error de la disposición.":
        "Limits of applicability of Tables K3.2A/K4.2A, distance to the end of the tube (Eq. K1-7) "
        "and column within the tube width. They do not depend on the loads: a value outside "
        "these limits is a layout error.",
    "Soldadura de la placa al tubo: fuerza normal (tracción) y cortante por unidad de "
    "largo":
        "Weld of the plate to the tube: normal (tension) and shear force per unit length",
    "FEM: soldadura de la placa al tubo": "FEM: weld of the plate to the tube",
    "Columna vertical o inclinada (hasta 30° por eje) sobre la cara superior de una viga "
    "HSS rectangular o cuadrada, soldada directamente al tubo o a una placa soldada al "
    "tubo; sin pernos. La resistencia de la columna y de la viga como miembros va en el "
    "análisis global.":
        "Vertical or inclined column (up to 30° per axis) on the top face of a rectangular or "
        "square HSS beam, welded directly to the tube or to a plate welded to the tube; no "
        "bolts. The strength of the column and of the beam as members belongs to the global "
        "analysis.",
    "Cara del tubo como unión en T (AISC 360-22: Ec. K4-6 a K4-9, §J10 y, para la cara y la "
    "rama, la Tabla C-K1.1 del Comentario con las ecuaciones de la 360-16) con la huella de la "
    "columna como rama (con placa, repartida 1:1 en su espesor). Una columna W es una rama "
    "rectangular equivalente y una redonda, una cuadrada de lado D con las resistencias "
    "por π/4 (Guía de Diseño 3 de CIDECT); entre β = 0.85 y 1 la plastificación se "
    "interpola. Q_f con la cara comprimida y el momento y la fuerza axial de la viga.":
        "Face of the tube as a T-connection (AISC 360-22: Eqs. K4-6 to K4-9, §J10 and, for the "
        "face and the branch, Commentary Table C-K1.1 with the 360-16 equations) with the "
        "column footprint as the branch (with a plate, spread 1:1 through its thickness). A "
        "W column is an equivalent rectangular branch and a round one a square of side D "
        "with the strengths times π/4 (CIDECT Design Guide 3); between β = 0.85 and 1 the "
        "plastification is interpolated. Q_f with the face in compression and the moment "
        "and axial force of the beam.",
    "Viga en la unión con la torsión completa M_x − (H/2) V_y y la mitad de las fuerzas "
    "de la columna a cada lado (§H1.1, §H3.2).":
        "Beam at the joint with the full torque M_x − (H/2) V_y and half of the column "
        "forces on each side (§H1.1, §H3.2).",
    "El veredicto es el peor entre el diseño analítico y el modelo CalculiX: si uno no "
    "cumple, la conexión no cumple. Modelo CalculiX con el tubo de esquinas vivas, extremos "
    "empotrados a 1.5 H de la columna.":
        "The verdict is the worse of the analytic design and the CalculiX model: if either "
        "fails, the connection fails. CalculiX model with sharp corners on the tube and its "
        "ends fixed 1.5 H from the column.",
    "Extremo de la columna cortado a escuadra y cepillado o fresado, en contacto pleno con "
    "la placa o el tubo (§M2.6): la compresión pasa por contacto y la soldadura solo toma "
    "la tracción y el corte.":
        "Column end cut square and planed or milled, in full contact with the plate or the "
        "tube (§M2.6): the compression goes by bearing and the weld takes only tension and "
        "shear.",
    "Placa de apoyo plana después de soldar la columna y asentada sobre la cara del tubo; "
    "soldada al tubo en todo su contorno con el filete de los datos (biseles abocinados en "
    "las esquinas si la placa llega a ellas).":
        "Bearing plate flat after welding the column and seated on the face of the tube; "
        "welded to the tube all around with the fillet of the data (flare-bevel welds on the "
        "corners when the plate reaches them).",
    "Soldaduras de la columna del tamaño de los datos alrededor de todo el contorno, con "
    "inspección visual según AWS D1.1; sobre la cara del tubo, detalles de la Sección 9 de "
    "AWS D1.1 para uniones de tubos.":
        "Column welds of the size in the data all around the outline, visually inspected "
        "per AWS D1.1; on the face of the tube, the tubular details of AWS D1.1 Section 9.",
    "Extremo del tubo cerrado con una placa si la columna queda cerca del extremo.":
        "End of the tube closed with a plate when the column is near the end.",
    "La cara del tubo se plastifica: use una columna más ancha (β mayor), una viga HSS de "
    "pared más gruesa, o una placa de apoyo que llegue a las paredes laterales.":
        "The face of the tube plastifies: use a wider column (larger β), an HSS beam with a "
        "thicker wall, or a bearing plate that reaches the sidewalls.",
    "Aumente el espesor de la pared de la viga HSS.": "Use an HSS beam with a thicker wall.",
    "Las paredes laterales del tubo fluyen o se aplastan: use una viga HSS de pared más "
    "gruesa o una placa más larga.":
        "The sidewalls of the tube yield or cripple: use an HSS beam with a thicker wall or "
        "a longer plate.",
    "La sección del tubo se distorsiona bajo M_x: use una viga HSS de pared más gruesa o "
    "reduzca el momento alrededor de la viga.":
        "The tube section distorts under M_x: use an HSS beam with a thicker wall or reduce "
        "the moment about the beam.",
    "Reduzca N o los momentos de la columna, o refuerce la cara del tubo (columna más "
    "ancha, pared más gruesa o placa de apoyo).":
        "Reduce N or the column moments, or strengthen the face of the tube (wider column, "
        "thicker wall or a bearing plate).",
    "La columna no reparte la carga en todo su contorno: use una columna de pared más "
    "gruesa o una placa de apoyo.":
        "The column does not spread the load over its whole outline: use a column with a "
        "thicker wall or a bearing plate.",
    "La viga HSS no resiste la flexión, el corte y la torsión en la unión: use un tubo "
    "mayor.":
        "The HSS beam does not resist the flexure, shear and torsion at the joint: use a "
        "larger tube.",
    "Aumente el filete de la placa al tubo (los biseles de las esquinas dependen del "
    "espesor del tubo).":
        "Increase the fillet of the plate to the tube (the flare-bevel welds of the corners "
        "depend on the tube wall).",
    "Fuera de los límites de las Tablas K3.2A/K4.2A: cambie la viga HSS (B/t y H/t ≤ 35) o la "
    "columna (β ≥ 0.25).":
        "Outside the limits of Tables K3.2A/K4.2A: change the HSS beam (B/t and H/t ≤ 35) or the "
        "column (β ≥ 0.25).",
    "Aleje la columna del extremo del tubo (Ec. K1-7) o cierre el extremo con una placa.":
        "Move the column away from the end of the tube (Eq. K1-7) or close the end with a "
        "plate.",
    "La columna no cabe sobre el tubo: use una placa de apoyo soldada al tubo.":
        "The column does not fit on the tube: use a bearing plate welded to the tube.",
    "Aumente el filete de la placa al tubo.": "Increase the fillet of the plate to the tube.",
    "sobre una viga HSS la columna va centrada: excentricidad 0":
        "on an HSS beam the column is centred: eccentricity 0",
    "falta el filete de la placa al tubo": "the fillet of the plate to the tube is missing",
}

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
    "Separación mínima entre pernos (§J3.4), distancia mínima a los bordes de la placa y "
    "del ala de la columna (§J3.5, Tabla J3.4) y holgura de las filas a las alas de la "
    "viga. No dependen de las cargas.":
        "Minimum bolt spacing (§J3.4), minimum edge distance to the plate and to the "
        "column flange (§J3.5, Table J3.4) and clearance of the rows to the beam flanges. "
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

# -- simple shear (Manual Part 10) ------------------------------------------------------
_SHEAR_TAB: dict[str, str] = {
    "{beam} a {support} ({kind}), {configuration}":
        "{beam} to {support} ({kind}), {configuration}",
    "incluidas": "included",
    "excluidas": "excluded",
    "corta": "short",
    "larga": "long",
    "convencional": "conventional",
    "extendida": "extended",
    "estándar": "standard",
    "de ranura corta horizontal": "short-slotted horizontal",
    "sin destaje": "not coped",
    "destaje de {length} de largo, {top} arriba":
        "cope {length} long, {top} at the top",
    "destaje de {length} de largo, {top} arriba y {bottom} abajo":
        "cope {length} long, {top} at the top and {bottom} at the bottom",
    "separación al apoyo {setback}": "setback {setback}",
    "extremo soldado a la placa": "end welded to the plate",
    "deriva de piso de diseño {drift} (se suma al giro requerido)":
        "design story drift {drift} (added to the required rotation)",
    "{rows} en el alma de la viga (corte doble) y 2 × {rows} en el apoyo (corte simple)":
        "{rows} in the beam web (double shear) and 2 × {rows} in the support (single "
        "shear)",
    "{rows} × 2 líneas en el apoyo (corte simple)":
        "{rows} × 2 lines in the support (single shear)",
    "{rows} × {lines} líneas con gramil {gage}": "{rows} × {lines} lines at gage {gage}",
    "{rows} × 1 línea": "{rows} × 1 line",
    "{layout}, {grade} de {d} (roscas {threads}), separación {s}, agujeros {hole}; primer "
    "perno a {top} del tope de la viga":
        "{layout}, {grade} {d} (threads {threads}), spacing {s}, {hole} holes; first bolt "
        "{top} below the top of the beam",
    "{electrode}, filete de {size} a ambos lados de la placa":
        "{electrode}, {size} fillet on both sides of the plate",
    "{electrode}, filete de {size} a ambos lados del alma de la viga":
        "{electrode}, {size} fillet on both sides of the beam web",
    "2{angle} × {length}, {grade}, ala {osl} en el apoyo; l_ev = {lev}, l_eh = {leh_beam} "
    "en la viga y {leh_support} en el apoyo":
        "2{angle} × {length}, {grade}, {osl} leg on the support; l_ev = {lev}, l_eh = "
        "{leh_beam} on the beam and {leh_support} on the support",
    "{t} × {width} × {length}, {grade}; gramil {gage}, l_ev = {lev}":
        "{t} × {width} × {length}, {grade}; gage {gage}, l_ev = {lev}",
    "{beam}, {grade}; esviaje {skew} ({angle}°)": "{beam}, {grade}; skew {skew} ({angle}°)",
    "PL {t} × {length}, {grade}; A: ancho {a_width}, ala en la viga {a_leg}; B: ancho "
    "{b_width}, ala en la viga {b_leg}; l_ev = {lev}, l_eh = {leh}":
        "PL {t} × {length}, {grade}; A: width {a_width}, leg on the beam {a_leg}; B: width "
        "{b_width}, leg on the beam {b_leg}; l_ev = {lev}, l_eh = {leh}",
    "{rows} por fila en las filas A y B, {grade} de {d} (roscas {threads}), separación {s}, "
    "agujeros {hole}; primer perno a {top} del tope de la viga":
        "{rows} per row in rows A and B, {grade} {d} (threads {threads}), spacing {s}, "
        "{hole} holes; first bolt {top} below the top of the beam",
    "filas a g = {g}, línea de carga a e_B = {e} de la fila B: la placa A toma {a} % y la "
    "B {b} %":
        "rows at g = {g}, load line at e_B = {e} from row B: plate A takes {a} % and B "
        "{b} %",
    "{electrode}, filete de {size} en C (retornos de {ret}) al alma de la viga, a {offset} "
    "de la línea de carga":
        "{electrode}, {size} C-shaped fillet (returns {ret}) to the beam web, {offset} from "
        "the load line",
    "; asientos a ambos lados del alma": "; seats on both sides of the web",
    "{angle} × {length}, {grade}, ala {osl} horizontal":
        "{angle} × {length}, {grade}, {osl} leg horizontal",
    "{rows} × 2 en el ala vertical, {grade} de {d} (roscas {threads}), gramil {gage}, "
    "separación {s}; primera fila a {top} del tope del asiento":
        "{rows} × 2 in the vertical leg, {grade} {d} (threads {threads}), gage {gage}, "
        "spacing {s}; first row {top} below the top of the seat",
    "{electrode}, filete de {size} en cada extremo del ala vertical":
        "{electrode}, {size} fillet at each end of the vertical leg",
    "{electrode}, filete de {size} a ambos lados del rigidizador":
        "{electrode}, {size} fillet on both sides of the stiffener",
    "{angle} × {length}, de estabilidad (no toma la reacción)":
        "{angle} × {length}, for stability (it does not take the reaction)",
    "Apoyo": "Support",
    "Revisión de deriva": "Drift check",
    "Reparto de la reacción": "Reaction split",
    "Rigidizador": "Stiffener",
    "Placa de asiento": "Seat plate",
    "La conexión debe dejar girar el extremo de la viga sin romper pernos ni tomar un "
    "momento importante. El giro requerido es el mayor del objetivo y del giro elástico de "
    "una viga simplemente apoyada con carga repartida":
        "The connection must let the beam end rotate without breaking bolts or taking a "
        "significant moment. The required rotation is the larger of the target and the "
        "elastic end rotation of a simply supported beam with a uniform load",
    ", más la deriva de piso de diseño": ", plus the design story drift",
    ". El giro disponible y la curva momento-giro salen del modelo CalculiX.":
        ". The available rotation and the moment-rotation curve come from the CalculiX "
        "model.",
    "— (falta la luz)": "— (span missing)",
    "no llega hasta {theta} rad": "not reached up to {theta} rad",
    "Reacción máxima de las combinaciones R": "Largest reaction of the combinations R",
    "Giro del extremo de la viga θ_v = R·L²/(12 E I)": "Beam end rotation θ_v = R·L²/(12 E I)",
    "Giro objetivo del proyecto": "Project target rotation",
    "Deriva de piso de diseño Δ/h": "Design story drift Δ/h",
    "Curva momento-giro: se agrega cuando la conexión se resuelve con CalculiX.":
        "Moment-rotation curve: added when the connection is solved with CalculiX.",
    "Reacción mantenida mientras gira": "Reaction held while rotating",
    "Giro al romper el primer perno (Δ = 0.34 in)": "Rotation at first bolt rupture "
                                                    "(Δ = 0.34 in)",
    "Giro al tocar el ala inferior el apoyo": "Rotation when the bottom flange touches the "
                                              "support",
    "Giro al romper un perno por tracción (T = F_nt A_b)":
        "Rotation at bolt tension rupture (T = F_nt A_b)",
    "Giro disponible": "Available rotation",
    "Momento máximo en la soldadura": "Largest moment at the weld",
    "Rigidez de servicio K_s·L/EI": "Service stiffness K_s·L/EI",
    "Curva momento-giro del modelo CalculiX: la viga se carga hasta la mayor reacción de "
    "las combinaciones y luego, con esa carga, se hace girar su extremo sobre la conexión. "
    "Los pernos llevan su resistencia nominal R_ult (el comportamiento real, no la "
    "resistencia de diseño). El giro disponible es el primero entre la rotura del primer "
    "perno y el contacto del ala con el apoyo (en la placa de extremo, también la rotura por "
    "tracción de un perno). La rigidez K_s es la secante con la reacción de servicio; "
    "K_s·L/EI ≤ 2 es una conexión simple (AISC 360-22, Comentario B3.4).":
        "Moment-rotation curve of the CalculiX model: the beam is loaded up to the largest "
        "reaction of the combinations and then, with that load, its end is rotated over "
        "the connection. The bolts carry their nominal strength R_ult (the real behaviour, "
        "not the design strength). The available rotation is the first of the first bolt "
        "rupture and the contact of the flange with the support (with the end plate, also "
        "the tension rupture of a bolt). The stiffness K_s is the secant at the service "
        "reaction; K_s·L/EI ≤ 2 is a simple connection (AISC 360-22, Commentary B3.4).",
    "Curva": "Curve",
    "Momento en la soldadura contra el giro": "Moment at the weld against rotation",
    "Fuerzas en el extremo de la viga: V reacción vertical, P axial positiva en compresión.":
        "Forces at the beam end: V vertical reaction, P axial force positive in "
        "compression.",
    "en el apoyo": "at the support",
    "en la soldadura": "at the weld",
    "Cortante {at} V": "Shear {at} V",
    "Fuerza axial {at} N (tracción +)": "Axial force {at} N (tension +)",
    "Momento {at} M": "Moment {at} M",
    "Excentricidad e = M/V": "Eccentricity e = M/V",
    "Giro del extremo de la viga": "Beam end rotation",
    "Holgura horizontal de cada perno": "Horizontal clearance of each bolt",
    " en el alma": " in the web",
    "Perno más deformado: fuerza": "Most deformed bolt: force",
    "Perno más deformado: deformación": "Most deformed bolt: deformation",
    " (más allá de la holgura)": " (beyond the clearance)",
    "máx. {value}": "max. {value}",
    "Tracción máxima de un perno al apoyo (con el efecto palanca)":
        "Largest tension of a bolt to the support (with prying)",
    "Soldadura: fuerza normal por unidad de largo": "Weld: normal force per unit length",
    "Soldadura: fuerza cortante por unidad de largo": "Weld: shear force per unit length",
    "Deformación plástica máxima de la placa": "Largest plastic strain of the plate",
    "Deformación plástica máxima de la viga": "Largest plastic strain of the beam",
    "CalculiX no terminó de soltar el contacto entre las placas, que quedó con {t} MPa de "
    "tracción: la tracción de los pernos puede salir baja. Pruebe con otro tamaño de malla.":
        "CalculiX did not finish releasing the contact between the plates, which kept {t} MPa "
        "of tension: the bolt tension may be low. Try another mesh size.",
    "El análisis no convergió: llegó al {percent} % de la carga. Los resultados son los del "
    "último incremento resuelto.":
        "The analysis did not converge: it reached {percent} % of the load. The results "
        "are those of the last solved increment.",
    "{name}: corte simple con {configuration}": "{name}: simple shear with {configuration}",
    "AISC 360-22 y AISC Manual 16.ª ed. (Partes 7, 9, 10 y 12)":
        "AISC 360-22 and AISC Manual 16th ed. (Parts 7, 9, 10 and 12)",
    "Modelo CalculiX y ley de los pernos": "CalculiX model and bolt law",
    "Límites de la configuración y condiciones geométricas del apoyo. No dependen de las "
    "cargas.":
        "Limits of the configuration and geometric conditions of the support. They do not "
        "depend on the loads.",
    "Separación mínima entre pernos (§J3.4) y distancia mínima a los bordes de la placa, "
    "del alma de la viga y del destaje (§J3.5, Tabla J3.4). No dependen de las cargas.":
        "Minimum bolt spacing (§J3.4) and minimum edge distance to the plate, the beam web "
        "and the cope (§J3.5, Table J3.4). They do not depend on the loads.",
    "Las resistencias no se calcularon porque la disposición de los pernos no es "
    "construible: {reason}":
        "The strengths were not computed because the bolt layout cannot be built: {reason}",
    # recommendations
    "Separe los pernos al menos 2⅔ d, mejor 3 d, o use pernos de menor diámetro.":
        "Space the bolts at least 2⅔ d, better 3 d, or use smaller bolts.",
    "Aumente el largo de la placa o la distancia l_ev, o la distancia l_eh al extremo de la "
    "placa, hasta el mínimo de la Tabla J3.4.":
        "Increase the plate length or the distance l_ev, or the distance l_eh to the end of "
        "the plate, up to the minimum of Table J3.4.",
    "Aumente la distancia a o reduzca la separación de la viga al apoyo: el extremo del "
    "alma queda demasiado cerca de los pernos.":
        "Increase the distance a or reduce the setback of the beam: the end of the web is "
        "too close to the bolts.",
    "Baje el primer perno o reduzca la profundidad del destaje.":
        "Lower the first bolt or reduce the cope depth.",
    "Con más de 12 pernos la configuración convencional no aplica: use la placa extendida "
    "o un doble ángulo.":
        "With more than 12 bolts the conventional configuration does not apply: use the "
        "extended plate or a double angle.",
    "Use al menos dos pernos en la línea.": "Use at least two bolts in the line.",
    "Acerque la línea de pernos al apoyo (a ≤ 3½ in) o cambie a la configuración "
    "extendida, que admite a mayor.":
        "Move the bolt line closer to the support (a ≤ 3½ in) or change to the extended "
        "configuration, which allows a larger a.",
    "Aumente la distancia a o reduzca la separación de la viga al apoyo: el alma de la viga "
    "necesita 2d al extremo para girar sin desgarrarse.":
        "Increase the distance a or reduce the setback of the beam: the beam web needs 2d "
        "to its end to rotate without tearing.",
    "Mueva el primer perno o acorte la placa para que quede en el alma recta de la viga "
    "(entre los radios de las alas o bajo el destaje).":
        "Move the first bolt or shorten the plate so that it stays on the flat web of the "
        "beam (between the flange fillets or below the cope).",
    "La viga no cabe entre las alas de la columna: destaje sus alas o conecte al ala de la "
    "columna.":
        "The beam does not fit between the column flanges: cope its flanges or connect to "
        "the column flange.",
    "Aumente la profundidad del destaje para librar el ala y el radio de la viga principal, "
    "o baje la viga.":
        "Increase the cope depth to clear the flange and fillet of the girder, or lower "
        "the beam.",
    "Aumente el largo del destaje para librar el ala de la viga principal.":
        "Increase the cope length to clear the girder flange.",
    "La placa y el alma son gruesos para la configuración convencional (tabla 10-9): use "
    "una placa más delgada, agujeros de ranura corta horizontal (con 2 a 5 pernos no tienen "
    "límite de espesor y con 6 a 12 el límite sube a d/2 + 1/16 in) o pernos más grandes, o "
    "la configuración extendida, que revisa la ductilidad con t_max.":
        "The plate and the web are too thick for the conventional configuration (Table "
        "10-9): use a thinner plate, short-slotted horizontal holes (with 2 to 5 bolts they "
        "have no thickness limit and with 6 to 12 the limit rises to d/2 + 1/16 in) or "
        "larger bolts, or the extended configuration, which checks ductility with t_max.",
    "La tabla 10-9 supone pernos cada 3 in: baje la separación a 3 in o use la "
    "configuración extendida.":
        "Table 10-9 assumes bolts every 3 in: reduce the spacing to 3 in or use the extended "
        "configuration.",
    "Reduzca el espesor de la placa por debajo de t_max para que fluya antes que los pernos "
    "se corten; compense con una placa más larga o más pernos.":
        "Reduce the plate thickness below t_max so that it yields before the bolts shear; "
        "make up with a longer plate or more bolts.",
    "En el modelo CalculiX un perno llega a su deformación de rotura: agregue pernos, use "
    "pernos de mayor diámetro o grado, o agujeros de ranura corta horizontal, que dan "
    "holgura para el giro.":
        "In the CalculiX model a bolt reaches its rupture deformation: add bolts, use larger "
        "or higher grade bolts, or short-slotted horizontal holes, which give clearance for "
        "the rotation.",
    "La soldadura recibe el momento que la placa transmite en el modelo: aumente el filete "
    "(5/8 del espesor de la placa desarrolla la placa) o use una placa más delgada, que "
    "gira con menos momento.":
        "The weld takes the moment that the plate carries in the model: increase the fillet "
        "(5/8 of the plate thickness develops the plate) or use a thinner plate, which "
        "rotates with less moment.",
    "Un perno al apoyo llega a su deformación de rotura en el modelo: agregue filas de "
    "pernos o use pernos de mayor diámetro o grado.":
        "A bolt to the support reaches its rupture deformation in the model: add bolt rows "
        "or use larger or higher grade bolts.",
    "En el modelo la placa de extremo hace palanca sobre los pernos superiores al girar la "
    "viga: use una placa más delgada o más corta (gira con menos momento), un gramil mayor "
    "o pernos de mayor grado o diámetro.":
        "In the model the end plate pries the top bolts as the beam rotates: use a thinner "
        "or shorter plate (it rotates with less moment), a larger gage or higher grade or "
        "larger bolts.",
    "La placa se plastifica demasiado en el modelo: aumente su espesor o su largo, o "
    "reduzca la distancia a.":
        "The plate yields too much in the model: increase its thickness or length, or reduce "
        "the distance a.",
    "El alma de la viga se plastifica demasiado junto a los pernos: revise el aplastamiento "
    "en el alma, la separación al extremo y el destaje.":
        "The beam web yields too much next to the bolts: check the bearing on the web, the "
        "end distance and the cope.",
    "El ala o el alma del apoyo se plastifica demasiado bajo la conexión: use un apoyo más "
    "grueso, un gramil menor (pernos más cerca del alma de la columna), una placa o ángulos "
    "más largos (reparten la carga) o una placa de refuerzo en el apoyo. En una columna HSS, "
    "la pared se plastifica bajo el asiento: use una HSS de pared más gruesa, un asiento o "
    "rigidizador más largo, o reduzca la carga de la columna.":
        "The flange or web of the support yields too much under the connection: use a "
        "thicker support, a smaller gage (bolts closer to the column web), a longer plate or "
        "angles (they spread the load) or a reinforcing plate on the support. On an HSS "
        "column the wall yields under the seat: use an HSS with a thicker wall, a longer "
        "seat or stiffener, or reduce the column load.",
    "La conexión no alcanza el giro requerido: use agujeros de ranura corta horizontal, una "
    "placa más delgada, más separación entre la viga y el apoyo (si toca el ala) o pernos "
    "de mayor diámetro; una placa más corta (menos pernos) también gira más.":
        "The connection does not reach the required rotation: use short-slotted horizontal "
        "holes, a thinner plate, a larger setback of the beam (if the flange touches) or "
        "larger bolts; a shorter plate (fewer bolts) also rotates more.",
    "La conexión es demasiado rígida para suponerla simple (K_s·L/EI > 2): use una placa "
    "más delgada, agujeros de ranura corta o menos pernos, o diséñela como parcialmente "
    "restringida con su momento.":
        "The connection is too stiff to be taken as simple (K_s·L/EI > 2): use a thinner "
        "plate, short-slotted holes or fewer bolts, or design it as partially restrained "
        "with its moment.",
    "El modelo no llegó a la carga completa: la conexión no la resiste o falta refinar la "
    "malla. Revise las verificaciones analíticas y la deformación plástica.":
        "The model did not reach the full load: the connection does not resist it or the "
        "mesh needs refining. Check the analytic checks and the plastic strain.",
    "El alma de la viga es delgada para ese filete: use un filete menor con placas más "
    "largas.":
        "The beam web is thin for that fillet: use a smaller fillet with longer plates.",
    "Use placas más gruesas o un filete menor (§J2.2b).":
        "Use thicker plates or a smaller fillet (§J2.2b).",
    "Use placas más gruesas o más largas, o más pernos por fila; acercar la línea de carga "
    "al centro entre las filas reparte mejor la reacción.":
        "Use thicker or longer plates, or more bolts per row; moving the load line towards "
        "the middle between the rows splits the reaction better.",
    "Agregue pernos con ángulos más largos, o use pernos de mayor diámetro o grado.":
        "Add bolts with longer angles, or use larger or higher grade bolts.",
    "Use ángulos más largos o más gruesos (sin pasar de 5/8 in), o un acero de mayor "
    "resistencia.":
        "Use longer or thicker angles (not over 5/8 in), or a stronger steel.",
    "Agregue filas de pernos con una placa más larga, o use pernos de mayor diámetro o "
    "grado.":
        "Add bolt rows with a longer plate, or use larger or higher grade bolts.",
    "El alma de la viga es delgada para ese filete: use un filete menor con una placa más "
    "larga.":
        "The beam web is thin for that fillet: use a smaller fillet with a longer plate.",
    "Aumente el filete o el largo de la placa.": "Increase the fillet or the plate length.",
    "Alargue la placa (sin pasar de 3/8 in de espesor) o use un acero de mayor resistencia.":
        "Lengthen the plate (not over 3/8 in thick) or use a stronger steel.",
    "Use un ángulo de asiento con el ala horizontal más larga o reduzca la separación de la "
    "viga al apoyo.":
        "Use a seat angle with a longer horizontal leg or reduce the setback of the beam.",
    "Use el ángulo superior estándar: L4X4X1/4 de 4 in con dos pernos por ala, o soldado "
    "con filete de 3/16 in.":
        "Use the standard top angle: L4X4X1/4, 4 in long, with two bolts per leg, or welded "
        "with a 3/16 in fillet.",
    "Agregue una fila de pernos o use pernos de mayor diámetro o grado.":
        "Add a bolt row or use larger or higher grade bolts.",
    "Aumente el filete o use un ángulo con el ala vertical más larga.":
        "Increase the fillet or use an angle with a longer vertical leg.",
    "Use un ángulo de asiento más grueso o más largo, o un acero de mayor resistencia; si no "
    "alcanza, use un asiento rigidizado.":
        "Use a thicker or longer seat angle, or a stronger steel; if that is not enough, use "
        "a stiffened seat.",
    "Aumente el ancho W del rigidizador.": "Increase the width W of the stiffener.",
    "Aumente el filete o el largo l del rigidizador.":
        "Increase the fillet or the length l of the stiffener.",
    "Aumente el espesor del rigidizador.": "Increase the stiffener thickness.",
    "El apoyo es delgado para la soldadura: use un filete menor con un rigidizador más "
    "largo, o refuerce el alma del apoyo.":
        "The support is thin for the weld: use a smaller fillet with a longer stiffener, or "
        "reinforce the support web.",
    "Use la placa de asiento estándar: 3/8 in de espesor, 1 in más ancha que el rigidizador "
    "y soldada con filete de 5/16 in en al menos 0.2 l.":
        "Use the standard seat plate: 3/8 in thick, 1 in wider than the stiffener and welded "
        "with a 5/16 in fillet over at least 0.2 l.",
    "Ajuste los ángulos a los límites del Manual: largo de al menos T/2 de la viga y "
    "espesor de 5/8 in como máximo.":
        "Keep the angles within the Manual limits: length at least T/2 of the beam and "
        "thickness 5/8 in at most.",
    "Alargue la placa de extremo hasta T/2 de la viga.":
        "Lengthen the end plate to T/2 of the beam.",
    "Use una placa de extremo de 1/4 a 3/8 in: más gruesa no da el giro del extremo.":
        "Use an end plate 1/4 to 3/8 in thick: a thicker one does not give the end "
        "rotation.",
    "Use un gramil entre 3½ y 5½ in.": "Use a gage between 3½ and 5½ in.",
    "Reduzca el ancho de la placa para que quepa en el apoyo.":
        "Reduce the plate width so that it fits on the support.",
    "Reduzca el largo del asiento para que quepa en el apoyo.":
        "Reduce the seat length so that it fits on the support.",
    "Use ángulos con el ala del apoyo más corta o reduzca l_eh en esa ala.":
        "Use angles with a shorter support leg or reduce l_eh on that leg.",
    "Aumente l_eh de la placa a 2d como pide la configuración.":
        "Increase l_eh of the plate to 2d as the configuration requires.",
    "Aumente l_ev de la placa al mínimo de la Tabla J3.4.":
        "Increase l_ev of the plate to the minimum of Table J3.4.",
    "Agregue pernos a la línea, use pernos de mayor diámetro o grado (roscas excluidas), o "
    "una placa más larga. Evite engrosar la placa: pierde ductilidad.":
        "Add bolts to the line, use larger or higher grade bolts (threads excluded), or a "
        "longer plate. Avoid a thicker plate: it loses ductility.",
    "Agregue pernos o una segunda línea, o use pernos de mayor diámetro o grado.":
        "Add bolts or a second line, or use larger or higher grade bolts.",
    "Aumente el filete a 5/8 del espesor de la placa, a ambos lados, para que la placa "
    "fluya antes que la soldadura.":
        "Increase the fillet to 5/8 of the plate thickness, on both sides, so that the plate "
        "yields before the weld.",
    "El apoyo es delgado para la soldadura: reduzca el filete (con una placa más delgada) o "
    "refuerce el alma del apoyo.":
        "The support is thin for the weld: reduce the fillet (with a thinner plate) or "
        "reinforce the support web.",
    "Aumente el espesor o el largo de la placa extendida, o reduzca a.":
        "Increase the thickness or length of the extended plate, or reduce a.",
    "La placa pandea a compresión: aumente el espesor, reduzca a o agregue rigidizadores al "
    "apoyo.":
        "The plate buckles in compression: increase its thickness, reduce a or add "
        "stiffeners to the support.",
    "Aumente el largo o el espesor de la placa.": "Increase the plate length or thickness.",
    "Aumente el largo o el espesor de la placa, o use un acero de mayor resistencia; vuelva "
    "a revisar los límites de ductilidad.":
        "Increase the plate length or thickness, or use a stronger steel; check the "
        "ductility limits again.",
    "Reduzca el largo o la profundidad del destaje, o refuerce el alma destajada con una "
    "placa doble o un rigidizador longitudinal.":
        "Reduce the cope length or depth, or reinforce the coped web with a doubler plate or "
        "a longitudinal stiffener.",
    "La viga no resiste el cortante: use una viga con alma más gruesa o más peralte.":
        "The beam does not resist the shear: use a beam with a thicker web or more depth.",
    "Esta carga axial no está prevista para esta conexión: revise el signo de P.":
        "This axial load is not foreseen for this connection: check the sign of P.",
    # installation requirements
    "Pernos ajustados sin pretensión (snug-tight). La conexión es de aplastamiento: no "
    "hace falta pretensar salvo que lo pida otra razón (fatiga, vibración, sismo).":
        "Snug-tight bolts. The connection is bearing-type: no pretension is needed unless "
        "another reason calls for it (fatigue, vibration, seismic).",
    "Separación entre el extremo de la viga y el apoyo de {setback}: con la tolerancia de "
    "largo de la viga (1/4 in) el alma no debe tocar el apoyo, y el ala inferior no debe "
    "tocarlo al girar.":
        "Setback of {setback} between the beam end and the support: with the beam length "
        "tolerance (1/4 in) the web must not touch the support, and the bottom flange must "
        "not touch it while rotating.",
    "Ángulos iguales a ambos lados del alma, con el talón contra la cara del apoyo.":
        "Equal angles on both sides of the web, with the heel against the face of the "
        "support.",
    "Destaje con la esquina interior redondeada y sin entallas (AISC 360-22 §J1.6); repase "
    "con esmeril los cortes con soplete.":
        "Cope with a rounded re-entrant corner and no notches (AISC 360-22 §J1.6); grind "
        "the flame-cut edges.",
    "Viga entre las alas de la columna: prevea la secuencia de montaje y el espacio para la "
    "llave en los pernos.":
        "Beam between the column flanges: plan the erection sequence and the wrench "
        "clearance at the bolts.",
    "Conexión de gravedad en una estructura con sistema sísmico: no agregue elementos "
    "(ángulos, losas ancladas al ala) que restrinjan el giro supuesto en el cálculo.":
        "Gravity connection in a structure with a seismic system: do not add elements "
        "(angles, slabs anchored to the flange) that restrain the rotation assumed in the "
        "design.",
    "Placa soldada en taller al extremo del alma con filete a ambos lados en todo su largo; "
    "las alas de la viga no se sueldan a la placa (la placa debe doblarse para dar el "
    "giro).":
        "Plate shop-welded to the end of the web with fillets on both sides over its full "
        "length; the beam flanges are not welded to the plate (the plate must bend to give "
        "the rotation).",
    "Corte de la viga a escuadra: la placa debe quedar plana contra el apoyo; rellene con "
    "lainas si queda una abertura.":
        "Square cut of the beam: the plate must sit flat against the support; fill any gap "
        "with shims.",
    "Placas dobladas en frío al ángulo del esviaje con el radio interior de los datos, "
    "soldadas en taller a ambas caras del alma con el filete en C de los datos (retornos "
    "incluidos).":
        "Plates cold-bent to the skew angle with the inside radius of the data, shop-welded "
        "to both faces of the web with the C-shaped fillet of the data (returns included).",
    "Las dos filas de pernos a la distancia g y la línea de carga (eje del alma) a e_B de "
    "la fila B, como supone el reparto de la reacción entre las placas.":
        "The two bolt rows at the distance g and the load line (web axis) at e_B from row "
        "B, as the split of the reaction between the plates assumes.",
    "Asiento montado antes que la viga, a la cota exacta: el ala inferior debe apoyar en "
    "todo el ancho del asiento.":
        "Seat erected before the beam, at the exact elevation: the bottom flange must bear "
        "over the full width of the seat.",
    "Ángulo superior de estabilidad en el ala superior, ajustado sin pretensión: solo "
    "sostiene la viga lateralmente y debe dejarla girar. No lo reemplace por una conexión "
    "rígida.":
        "Top stability angle at the top flange, snug-tight: it only braces the beam "
        "laterally and must let it rotate. Do not replace it with a rigid connection.",
    "Placa soldada en taller al apoyo con filete a ambos lados, del tamaño de los datos. No "
    "reemplace por un filete de un solo lado: la placa debe poder fluir antes que la "
    "soldadura.":
        "Plate shop-welded to the support with fillets on both sides, of the size in the "
        "data. Do not replace it with a one-sided fillet: the plate must be able to yield "
        "before the weld.",
    "Rigidizador y placa de asiento soldados en taller con los filetes de los datos; la "
    "placa de asiento centrada sobre el rigidizador.":
        "Stiffener and seat plate shop-welded with the fillets of the data; the seat plate "
        "centred on the stiffener.",
    "Agujeros de ranura corta horizontales (perpendiculares a la carga) en la placa o en el "
    "alma, como supone el cálculo; dan tolerancia de montaje y giro.":
        "Short-slotted horizontal holes (perpendicular to the load) in the plate or the "
        "web, as the design assumes; they give erection tolerance and rotation.",
    # scope and limitations
    "Placa simple soldada al apoyo y apernada al alma de la viga, configuración "
    "{configuration} del Manual AISC (16.ª ed.) Parte 10; resistencias según AISC 360-22.":
        "Single plate welded to the support and bolted to the beam web, {configuration} "
        "configuration of the AISC Manual (16th ed.) Part 10; strengths per AISC 360-22.",
    "Grupo de pernos por centro instantáneo con la excentricidad del Manual; carga axial "
    "según la Parte 12.":
        "Bolt group by the instantaneous center with the Manual eccentricity; axial load per "
        "Part 12.",
    "Las comprobaciones geométricas del apoyo (viga entre alas, destaje que libra la viga "
    "principal, placa en el alma recta) son condiciones del programa, no cláusulas de "
    "AISC.":
        "The geometric checks of the support (beam between flanges, cope clearing the "
        "girder, plate on the flat web) are conditions of the program, not AISC clauses.",
    "El giro requerido usa una viga simplemente apoyada con carga repartida "
    "(θ = R·L²/12EI). El giro disponible se obtiene con el modelo CalculiX.":
        "The required rotation uses a simply supported beam with a uniform load "
        "(θ = R·L²/12EI). The available rotation comes from the CalculiX model.",
    "Modelo CalculiX: placa y viga elastoplásticas (hexaedros), la placa soldada a la cara "
    "del apoyo, la viga hasta el centro del vano con simetría, el ala superior arriostrada "
    "lateralmente por el piso, y cada perno como un cubo elastoplástico a corte entre la "
    "placa y el alma con la ley carga-deformación del Manual Parte 7, con la resistencia "
    "disponible (φ R_ult o R_ult/Ω) y la holgura horizontal de los agujeros.":
        "CalculiX model: elastoplastic plate and beam (hexahedra), the plate welded to the "
        "face of the support, the beam up to midspan with symmetry, the top flange braced "
        "laterally by the floor, and each bolt as an elastoplastic shear cube between the "
        "plate and the web with the load-deformation law of Manual Part 7, with the "
        "available strength (φ R_ult or R_ult/Ω) and the horizontal clearance of the "
        "holes.",
    "La revisión de deriva es monotónica: muestra si la conexión alcanza el giro, no la "
    "degradación por ciclos. No es una conexión precalificada AISC 358.":
        "The drift check is monotonic: it shows whether the connection reaches the "
        "rotation, not the cyclic degradation. It is not an AISC 358 prequalified "
        "connection.",
    "El apoyo (columna o viga principal) se modela rígido, como pidió el usuario: su "
    "flexión local, que en la realidad deja girar más a la conexión y reduce la palanca "
    "sobre los pernos y el momento, no se incluye.":
        "The support (column or girder) is modelled rigid, as the user asked: its local "
        "bending, which in reality lets the connection rotate more and reduces the prying "
        "on the bolts and the moment, is not included.",
    "la columna un peralte de columna arriba y abajo de la conexión, con el ala en la cara":
        "the column one column depth above and below the connection, with the flange on "
        "the face",
    "la columna un peralte de columna arriba y abajo de la conexión, con el alma en la "
    "cara entre sus alas":
        "the column one column depth above and below the connection, with the web on the "
        "face between its flanges",
    "la viga principal un peralte a cada lado de la conexión, con el alma en la cara entre "
    "sus alas":
        "the girder one depth on each side of the connection, with the web on the face "
        "between its flanges",
    "El apoyo real entra en el modelo: {segment}, en acero elastoplástico y con sus "
    "extremos empotrados. Su flexión local entra en el giro, la palanca sobre los pernos y "
    "el momento, y su deformación plástica se revisa. No incluye las cargas propias del "
    "apoyo (carga axial de la columna, flexión de la viga principal) ni otras conexiones "
    "en el mismo nudo.":
        "The real support is in the model: {segment}, in elastoplastic steel with fixed "
        "ends. Its local bending enters the rotation, the prying on the bolts and the "
        "moment, and its plastic strain is checked. It does not include the support's own "
        "loads (axial load of the column, bending of the girder) or other connections at "
        "the same joint.",
    "{scope}, según el Manual AISC (16.ª ed.) Partes 9 y 10; resistencias según AISC "
    "360-22 con el motor de OpenConex.":
        "{scope}, per the AISC Manual (16th ed.) Parts 9 and 10; strengths per AISC 360-22 "
        "with the OpenConex engine.",
    "Ángulo doble empernado al alma de la viga y al apoyo":
        "Double angle bolted to the beam web and to the support",
    "Placa de extremo a corte soldada al alma de la viga y empernada al apoyo":
        "Shear end plate welded to the beam web and bolted to the support",
    "Asiento no rigidizado (ángulo apernado o soldado al apoyo) con ángulo superior de "
    "estabilidad":
        "Unstiffened seat (angle bolted or welded to the support) with a top stability "
        "angle",
    "Asiento rigidizado soldado al apoyo con ángulo superior de estabilidad":
        "Stiffened seat welded to the support with a top stability angle",
    "Placas dobladas esviadas soldadas al alma de la viga y empernadas al apoyo, con el "
    "reparto estático de la reacción entre las dos filas de pernos":
        "Skewed bent plates welded to the beam web and bolted to the support, with the "
        "static split of the reaction between the two bolt rows",
    "Las comprobaciones geométricas del apoyo son condiciones del programa, no cláusulas "
    "de AISC.":
        "The geometric checks of the support are conditions of the program, not AISC "
        "clauses.",
    "Modelo CalculiX: placa y viga elastoplásticas (hexaedros), el alma unida a la placa en "
    "todo su largo (las soldaduras se revisan analíticamente), la cara de la placa apoyada "
    "en el apoyo por contacto sin fricción (comprime, no tracciona), la viga hasta el "
    "centro del vano con simetría y el ala superior arriostrada. Cada perno al apoyo toma "
    "la tracción con su rigidez axial E·A_b/agarre (el efecto palanca sale del contacto) y "
    "el corte con un cubo elastoplástico que sigue la ley carga-deformación del Manual "
    "Parte 7.":
        "CalculiX model: elastoplastic plate and beam (hexahedra), the web joined to the "
        "plate over its full length (the welds are checked analytically), the face of the "
        "plate bearing on the support by frictionless contact (compression only), the beam "
        "up to midspan with symmetry and the top flange braced. Each bolt to the support "
        "takes tension with its axial stiffness E·A_b/grip (prying comes from the contact) "
        "and shear with an elastoplastic cube that follows the load-deformation law of "
        "Manual Part 7.",
    "Pernos ajustados sin pretensión: el modelo no incluye pretensión.":
        "Snug-tight bolts: the model does not include pretension.",
    "La revisión de deriva es monotónica y no es una conexión precalificada AISC 358.":
        "The drift check is monotonic and is not an AISC 358 prequalified connection.",
    "Modelo CalculiX: ángulos y viga elastoplásticos (hexaedros), las alas de los ángulos "
    "apoyadas en el apoyo por contacto sin fricción, la viga hasta el centro del vano con "
    "simetría y el ala superior arriostrada. Los pernos del alma trabajan a corte doble con "
    "la ley carga-deformación del Manual Parte 7 y la holgura horizontal de los agujeros; "
    "los pernos al apoyo, a corte simple con la misma ley y a tracción con su rigidez "
    "axial.":
        "CalculiX model: elastoplastic angles and beam (hexahedra), the angle legs bearing "
        "on the support by frictionless contact, the beam up to midspan with symmetry and "
        "the top flange braced. The web bolts work in double shear with the "
        "load-deformation law of Manual Part 7 and the horizontal clearance of the holes; "
        "the bolts to the support, in single shear with the same law and in tension with "
        "their axial stiffness.",
    "La tracción de los pernos al apoyo (con el efecto palanca de las alas) entra al "
    "veredicto como cualquier verificación: el Manual diseña esos pernos solo a corte, pero "
    "si el modelo da una tracción que no cumple, la conexión no cumple. La palanca del "
    "perno superior es local a las alas delgadas de los ángulos y casi no baja con el apoyo "
    "real. La rotura del primer perno por tracción también corta la curva momento-giro.":
        "The tension of the bolts to the support (with the prying of the legs) enters the "
        "verdict like any other check: the Manual designs those bolts for shear only, but "
        "if the model gives a tension that fails, the connection fails. The prying of the "
        "top bolt is local to the thin angle legs and barely drops with the real support. "
        "The tension rupture of the first bolt also ends the moment-rotation curve.",
    "Cálculo analítico: el modelo CalculiX y la curva momento-giro de esta configuración "
    "llegarán en una versión posterior, así que el giro disponible no se calcula.":
        "Analytic design: the CalculiX model and the moment-rotation curve of this "
        "configuration will come in a later version, so the available rotation is not "
        "computed.",
    "El giro requerido usa una viga simplemente apoyada con carga repartida "
    "(θ = R·L²/12EI).":
        "The required rotation uses a simply supported beam with a uniform load "
        "(θ = R·L²/12EI).",
    "Solo carga vertical: el asiento no toma carga axial.":
        "Vertical load only: the seat takes no axial load.",
    "Solo carga vertical. El reparto entre las placas es una hipótesis estática (Manual, "
    "ejemplo II.A-10), no un análisis de rigidez, y cada placa se revisa como una placa "
    "recta equivalente.":
        "Vertical load only. The split between the plates is a static assumption (Manual, "
        "Example II.A-10), not a stiffness analysis, and each plate is checked as an "
        "equivalent straight plate.",
}

_M, _MEN = "AISC Manual 16.ª ed., Parte 10", "AISC Manual 16th ed., Part 10"
_SHEAR_TAB.update({
    "El rigidizador y la placa de asiento se unen al apoyo en toda su cara (sus "
    "soldaduras se revisan analíticamente). Con asientos a ambos lados del alma de la "
    "columna se modela solo este lado.":
        "The stiffener and the seat plate are joined to the support over their whole face "
        "(their welds are checked analytically). With seats on both sides of the column web "
        "only this side is modelled.",
    "Deformación plástica máxima del asiento": "Largest plastic strain of the seat",
    "Deformación plástica máxima del ángulo superior": "Largest plastic strain of the top angle",
    "Perno más exigido en un ala de la viga: corte":
        "Most loaded bolt through a beam flange: shear",
    "Modelo CalculiX: asiento, ángulo superior y viga elastoplásticos (hexaedros). El ala "
    "inferior de la viga se apoya en el asiento y el ala superior toca el ángulo superior "
    "por contacto sin fricción; los pernos que atraviesan las alas son resortes lineales "
    "(rigidez a corte de la ley del Manual Parte 7 y axial E·A_b/agarre) y su fuerza se "
    "revisa contra el corte y el aplastamiento. Las alas verticales se apoyan en el apoyo "
    "por contacto; cada perno al apoyo toma la tracción con su rigidez axial (la palanca "
    "sale del contacto) y el corte con un cubo elastoplástico que sigue la ley del Manual "
    "Parte 7. Un asiento soldado se une al apoyo a lo largo de los dos extremos de su ala "
    "vertical, y el ángulo superior soldado a lo largo del talón de cada ala.":
        "CalculiX model: elastoplastic seat, top angle and beam (hexahedra). The beam bottom "
        "flange bears on the seat and the top flange touches the top angle by frictionless "
        "contact; the bolts through the flanges are linear springs (shear stiffness of the "
        "Manual Part 7 law and axial E·A_b/grip) and their force is checked against shear "
        "and bearing. The vertical legs bear on the support by contact; each bolt to the "
        "support takes tension with its axial stiffness (prying comes from the contact) and "
        "shear with an elastoplastic cube that follows the Manual Part 7 law. A welded seat "
        "is joined to the support along both ends of its vertical leg, and a welded top "
        "angle along the toe of each leg.",
    "El ángulo superior se modela y se revisa como el resto: su deformación plástica y la "
    "tracción de sus pernos al apoyo entran al veredicto. Se supone de acero ASTM A36, con "
    "los pernos en su gramil usual; los pernos del asiento a la viga, en el gramil del ala "
    "de la viga.":
        "The top angle is modelled and checked like the rest: its plastic strain and the "
        "tension of its bolts to the support enter the verdict. It is taken as ASTM A36 "
        "steel, with the bolts at its usual gage; the seat-to-beam bolts at the workable "
        "gage of the beam flange.",
    "La abolladura y la fluencia local del alma de la viga se revisan solo analíticamente "
    "(J10).":
        "Web crippling and web local yielding of the beam are checked analytically only "
        "(J10).",
    "El asiento se plastifica demasiado en el modelo: use un ángulo más grueso o un ala "
    "saliente más corta, o pase a un asiento rigidizado.":
        "The seat yields too much in the model: use a thicker angle or a shorter "
        "outstanding leg, or change to a stiffened seat.",
    "El ángulo superior se plastifica demasiado al girar la viga: use un ángulo más grueso "
    "o con alas más largas (es flexible por diseño, pero no debe romperse), o acorte el "
    "vano libre de la viga.":
        "The top angle yields too much as the beam end turns: use a thicker angle or longer "
        "legs (it is flexible by design, but it must not tear), or shorten the beam span.",
    "Un perno del ángulo superior al apoyo llega a su deformación de rotura: use pernos de "
    "mayor diámetro o grado.":
        "A bolt of the top angle to the support reaches its rupture deformation: use larger "
        "or higher-grade bolts.",
    "La viga al girar tira del ángulo superior y sus pernos al apoyo no alcanzan a "
    "tracción: use pernos de mayor diámetro o grado, o un ángulo más delgado (más "
    "flexible, tira menos).":
        "The turning beam pulls the top angle and its bolts to the support fall short in "
        "tension: use larger or higher-grade bolts, or a thinner angle (more flexible, it "
        "pulls less).",
    "Un perno que atraviesa un ala de la viga no alcanza a corte o aplastamiento: use "
    "pernos de mayor diámetro o grado.":
        "A bolt through a beam flange falls short in shear or bearing: use larger or "
        "higher-grade bolts.",
})

_SHEAR_TAB.update({
    _M: _MEN,
    f"{_M}, tabla 10-9": f"{_MEN}, Table 10-9",
    f"{_M}, tabla 10-9 (configuración convencional)":
        f"{_MEN}, Table 10-9 (conventional configuration)",
    f"{_M} (ángulo doble)": f"{_MEN} (double angle)",
    f"{_M} (placa de extremo a corte)": f"{_MEN} (shear end plate)",
    f"{_M}, tabla 10-9; AISC 360-22 §J3.7, §J3.11":
        f"{_MEN}, Table 10-9; AISC 360-22 §J3.7, §J3.11",
    f"{_M}, excepción a t_max de la placa extendida; {_M}, tabla 10-9":
        f"{_MEN}, exception to t_max of the extended plate; {_MEN}, Table 10-9",
    **{f"{_M}, tabla 10-9 ({rows} pernos, {kind})":
       f"{_MEN}, Table 10-9 ({rows_en} bolts, {kind_en})"
       for rows, rows_en in (("2 a 5", "2 to 5"), ("6 a 12", "6 to 12"))
       for kind, kind_en in (("ranura corta horizontal", "short-slotted horizontal"),
                             ("agujero estándar", "standard hole"))},
    "Geometría: la placa dentro del alma recta de la viga (condición del programa)":
        "Geometry: the plate within the flat web of the beam (program condition)",
    "Geometría: la viga entra entre las alas de la columna (condición del programa)":
        "Geometry: the beam fits between the column flanges (program condition)",
    "Geometría: el destaje libra el ala de la viga principal con los topes a nivel más "
    "1/2 in de holgura (condición del programa)":
        "Geometry: the cope clears the girder flange with the tops level plus 1/2 in "
        "clearance (program condition)",
    "Geometría: las dos líneas de pernos del apoyo dentro del ala de la columna "
    "(condición del programa)":
        "Geometry: the two support bolt lines within the column flange (program condition)",
    "Geometría: la placa de extremo sobre el apoyo (condición del programa)":
        "Geometry: the end plate on the support (program condition)",
    "Geometría: el asiento sobre el apoyo (condición del programa)":
        "Geometry: the seat on the support (program condition)",
})

# -- W beam and column splices ----------------------------------------------------------
_SPLICE: dict[str, str] = {
    "{upper} sobre {lower}, {configuration}": "{upper} on {lower}, {configuration}",
    "{upper} sobre {lower}, {grade}": "{upper} on {lower}, {grade}",
    "exterior de {width} × {t}": "outer {width} × {t}",
    " e interiores de {width} × {t} (pernos a doble corte)":
        " and inner {width} × {t} (bolts in double shear)",
    "{grade} de {d}, {threads}": "{grade} {d}, {threads}",
    "rosca incluida": "threads included",
    "rosca excluida": "threads excluded",
    "filete de {size}, {electrode}: dos longitudinales de {length} por cubreplaca a cada "
    "lado":
        "{size} fillet, {electrode}: two longitudinal welds {length} long per splice plate "
        "on each side",
    " y una transversal en el extremo de la cubreplaca":
        " and a transverse one at the end of the splice plate",
    "; inicio a {setback} del extremo del miembro":
        "; starting {setback} from the end of the member",
    "dos de {height} × {t}; {lines} línea(s) de {rows} pernos a cada lado, paso {s}":
        "two of {height} × {t}; {lines} line(s) of {rows} bolts on each side, pitch {s}",
    ", entre líneas {s}": ", {s} between lines",
    "; bordes {member} al extremo del miembro y {plate} al de la placa":
        "; edges {member} to the end of the member and {plate} to the end of the plate",
    "; 2 líneas de {rows} pernos a cada lado, gramil {gage}, paso {s}; bordes {member} al "
    "extremo del miembro y {plate} al de la placa":
        "; 2 lines of {rows} bolts on each side, gage {gage}, pitch {s}; edges {member} to "
        "the end of the member and {plate} to the end of the plate",
    "Diseño sísmico según AISC 341-22: {system}. Las resistencias requeridas que vienen de "
    "resistencias esperadas se dividen por α_s (1.0 LRFD, 1.5 ASD). ":
        "Seismic design per AISC 341-22: {system}. The required strengths that come from "
        "expected strengths are divided by α_s (1.0 LRFD, 1.5 ASD). ",
    "Combinaciones de capacidad agregadas: {names} (se verifican como las demás, más "
    "abajo). ":
        "Capacity combinations added: {names} (checked like the others, below). ",
    "Las combinaciones del proyecto con la carga sísmica amplificada (Ω0) dan la "
    "resistencia requerida de §D2.5b; agréguelas en Cargas si faltan.":
        "The project combinations with the overstrength seismic load (Ω0) give the required "
        "strength of §D2.5b; add them in Loads if they are missing.",
    "Cubreplacas pernadas": "Bolted splice plates",
    "Soldadura CJP directa": "Direct CJP weld",
    "Cubreplacas de ala soldadas": "Welded flange plates",
    "Soldadura de ranura directa (PJP o CJP)": "Direct groove weld (PJP or CJP)",
    "Cubreplacas soldadas en taller y pernadas en obra":
        "Splice plates shop-welded and field-bolted",
    "empalme de columna": "column splice",
    "empalme de viga": "beam splice",
    "las soldaduras": "the welds",
    "las cubreplacas": "the splice plates",
    "a tope, sin separación": "butted, no gap",
    "placas de extremo a tope entre sí": "end plates butted against each other",
    "separación entre extremos {gap}": "gap between ends {gap}",
    " (columna inferior, en taller)": " (lower column, in the shop)",
    " (columna superior)": " (upper column)",
    "filete todo alrededor, {electrode}: columna superior {upper}, inferior {lower}":
        "fillet all around, {electrode}: upper column {upper}, lower {lower}",
    "hasta el ala de la columna mayor": "up to the flange of the larger column",
    "alas {size} filete": "flanges {size} fillet",
    "alas CJP": "flanges CJP",
    "alma {size} filete a cada lado": "web {size} fillet on each side",
    "alma CJP": "web CJP",
    "CJP en alas y alma, {electrode} compatible con el metal base":
        "CJP in flanges and web, {electrode} matching the base metal",
    "CJP en alas y alma, {electrode}": "CJP in flanges and web, {electrode}",
    "{length} de largo × {height} de alto (§J1.6)": "{length} long × {height} high (§J1.6)",
    "alma con garganta {throat}": "web with throat {throat}",
    "alma sin soldar": "web not welded",
    "PJP, {electrode}: alas con garganta efectiva {throat}; {web}":
        "PJP, {electrode}: flanges with effective throat {throat}; {web}",
    "{count} por ala sobre la columna menor, {t}, {grade}; alto {height}, largo {length}; "
    "filetes {welds}":
        "{count} per flange on the smaller column, {t}, {grade}; height {height}, length "
        "{length}; fillets {welds}",
    "a la placa {size}": "to the plate {size}",
    "a la placa CJP": "to the plate CJP",
    "al ala {size}": "to the flange {size}",
    "al ala CJP": "to the flange CJP",
    "Filete más cargado ({label}): fuerza resultante":
        "Most loaded fillet ({label}): resultant force",
    "Soldadura de ranura más traccionada ({label}): fuerza normal":
        "Groove weld with most tension ({label}): normal force",
    "{ratio} (rotura de pernos)": "{ratio} (bolt rupture)",
    "de ala": "flange",
    "de alma": "web",
    "Perno {label} más exigido: fuerza": "Most loaded {label} bolt: force",
    "Perno {label} más exigido: deformación": "Most loaded {label} bolt: deformation",
    "Pernos {label}: fuerza / resistencia de diseño (perno más exigido; grupo en el diseño "
    "analítico)":
        "{label} bolts: force / design strength (most loaded bolt; group in the analytic "
        "design)",
    "{n} pares de nodos": "{n} node pairs",
    "Sin fresar, separación {gap}: {plates} llevan la compresión":
        "Not milled, gap {gap}: {plates} carry the compression",
    "{layout}, {width} × {t}, {grade}; gramil {gage}, p_f {pf}":
        "{layout}, {width} × {t}, {grade}; gage {gage}, p_f {pf}",
    "{grade}: {width} × {t} sobre cada ala": "{grade}: {width} × {t} on each flange",
    "Soldaduras de las cubreplacas": "Splice plate welds",
    "Fuerzas en la sección del empalme: V cortante y M momento del eje fuerte, P axial "
    "positiva en compresión":
        "Forces at the splice section: V shear and M moment about the strong axis, P axial "
        "positive in compression",
    "; Vw y Mw cortante y momento del eje débil (la mitad en cada ala)":
        "; Vw and Mw shear and moment about the weak axis (half in each flange)",
    "Combinación de capacidad: {source}.": "Capacity combination: {source}.",
    "AISC 360-22 y Guía de Diseño 16": "AISC 360-22 and Design Guide 16",
    "AISC 360-22 y Manual AISC 16.ª ed. (Partes 7, 8, 11 y 14)":
        "AISC 360-22 and AISC Manual 16th ed. (Parts 7, 8, 11 and 14)",
    "{t} mm en cada ala de la columna de menor peralte":
        "{t} mm on each flange of the shallower column",
    ", extendidos y desarrollados (§J5.2)": ", extended and developed (§J5.2)",
    "Extremos": "Ends",
    "Soldaduras de la viga a la placa": "Beam to plate welds",
    "Agujeros de acceso": "Access holes",
    "Fresados para apoyo por contacto (§J1.4, §M2.6)": "Milled for bearing (§J1.4, §M2.6)",
    "Rellenos": "Fillers",
    "No (el cortante del eje fuerte lo toman las cubreplacas de ala por fricción y "
    "contacto)":
        "No (the strong-axis shear is taken by the flange plates by friction and bearing)",
    "No hacen falta (mismo peralte)": "Not needed (same depth)",
    "Filetes: demanda / resistencia de diseño (línea más exigida; todos los filetes de un "
    "lado en el diseño analítico)":
        "Fillets: demand / design strength (most loaded line; all the fillets of one side "
        "in the analytic design)",
    "Ranura del ala: demanda / resistencia de diseño": "Flange groove: demand / design "
                                                       "strength",
    "Pernos: demanda / resistencia de diseño": "Bolts: demand / design strength",
    "Compresión entre las dos placas": "Compression between the two plates",
    "Modelo CalculiX (media unión por simetría)": "CalculiX model (half joint by symmetry)",
    "Giro del empalme, eje fuerte (entre secciones a d/4 de las cubreplacas)":
        "Splice rotation, strong axis (between sections d/4 from the splice plates)",
    "Acortamiento del empalme (entre las mismas secciones)":
        "Splice shortening (between the same sections)",
    "Deformación plástica máxima de las cubreplacas": "Largest plastic strain of the splice "
                                                      "plates",
    "Deformación plástica máxima de los miembros": "Largest plastic strain of the members",
    "Apoyo de los extremos de las columnas (elementos de contacto)":
        "Bearing of the column ends (contact elements)",
    "Separación mínima y máxima entre pernos (§J3.4, §J3.6) y distancias a los bordes de "
    "las cubreplacas y del miembro (§J3.5, Tabla J3.4). No dependen de las cargas: un perno "
    "fuera de estos límites es un error de la disposición.":
        "Minimum and maximum bolt spacing (§J3.4, §J3.6) and edge distances to the splice "
        "plates and the member (§J3.5, Table J3.4). They do not depend on the loads: a bolt "
        "outside these limits is a layout error.",
    "; AISC 341-22": "; AISC 341-22",
    "miembro del sistema sismorresistente (§D2.5)":
        "member of the seismic force-resisting system (§D2.5)",
    "pórtico especial a momento, SMF (§D2.5 y §E3)": "special moment frame, SMF (§D2.5 and "
                                                     "§E3)",
    "AISC 341-22 §D2.5b: 0.5 RyFy Af por ala": "AISC 341-22 §D2.5b: 0.5 RyFy Af per flange",
    "AISC 341-22 §D2.5c: Mpc/H en cada eje": "AISC 341-22 §D2.5c: Mpc/H about each axis",
    "AISC 341-22 §E3.6g: RyFy Zx y ΣMpc/H": "AISC 341-22 §E3.6g: RyFy Zx and ΣMpc/H",
    "AISC 341-22 §E3: resistencia esperada de la viga":
        "AISC 341-22 §E3: expected strength of the beam",
    "Pernos {how} en agujeros estándar; en cargas cíclicas, de fatiga o sísmicas, "
    "pretensados.":
        "Bolts {how} in standard holes; pretensioned under cyclic, fatigue or seismic "
        "loads.",
    "ajustados al contacto firme (snug-tight)": "snug-tight",
    "pretensados según la Tabla J3.1 con un método aprobado":
        "pretensioned per Table J3.1 with an approved method",
    "{kind}; verificaciones de AISC 360-22 y del Manual AISC 16.ª ed. (Partes 7, 8, 11 y "
    "14) con el motor de OpenConex.":
        "{kind}; checks of AISC 360-22 and the AISC Manual 16th ed. (Parts 7, 8, 11 and 14) "
        "with the OpenConex engine.",
    "Empalme soldado": "Welded splice",
    "Empalme pernado con cubreplacas": "Bolted splice with splice plates",
    "Las alas toman el momento como un par de fuerzas y su parte de la carga axial "
    "(proporcional al área); el alma toma el cortante":
        "The flanges take the moment as a force couple and their share of the axial load "
        "(in proportion to the area); the web takes the shear",
    " con su soldadura.": " with its weld.",
    " y su parte de la axial con un grupo excéntrico de pernos (centro instantáneo de "
    "rotación).":
        " and its share of the axial force with an eccentric bolt group (instantaneous "
        "center of rotation).",
    "Placa de tope: el ala de la columna menor carga la placa como una franja en voladizo "
    "sobre el desfase hasta el ala de la mayor (interpretación del programa; con "
    "atiezadores, la franja entre ellos trabaja por líneas de fluencia, nunca por debajo "
    "del voladizo), y los atiezadores siguen las reglas de la Guía de Diseño 39 con el ala "
    "de la columna como miembro.":
        "Butt plate: the flange of the smaller column loads the plate as a cantilever strip "
        "over the offset to the flange of the larger one (program interpretation; with "
        "stiffeners, the strip between them works by yield lines, never below the "
        "cantilever), and the stiffeners follow the rules of Design Guide 39 with the "
        "column flange as the member.",
    "No incluye placas de apoyo entre columnas.": "Bearing plates between columns are not "
                                                  "included.",
    " Sin diseño sísmico: AISC 341-22 se activa en la página Diseño sísmico.":
        " No seismic design: AISC 341-22 is enabled on the Seismic design page.",
    "Rellenos de {t} mm en las alas de la columna de menor peralte":
        "Fillers of {t} mm on the flanges of the shallower column",
    ", extendidos más allá de la cubreplaca y conectados con pernos adicionales para "
    "desarrollarlos (§J5.2).":
        ", extended beyond the splice plate and connected with additional bolts to develop "
        "them (§J5.2).",
    # recommendations
    "Aumente el tamaño del filete al mínimo de la Tabla J2.4.":
        "Increase the fillet size to the minimum of Table J2.4.",
    "Reduzca el filete o aumente el espesor de la cubreplaca.":
        "Reduce the fillet or increase the splice plate thickness.",
    "Alargue las soldaduras longitudinales hasta el ancho de la cubreplaca o agregue la "
    "soldadura transversal en su extremo.":
        "Lengthen the longitudinal welds to the width of the splice plate or add the "
        "transverse weld at its end.",
    "Alargue las soldaduras o use una cubreplaca más gruesa: el metal base se rompe por "
    "corte a lo largo del filete.":
        "Lengthen the welds or use a thicker splice plate: the base metal ruptures in shear "
        "along the fillet.",
    "Alargue las soldaduras o use una cubreplaca más gruesa.":
        "Lengthen the welds or use a thicker splice plate.",
    "Alargue las soldaduras, aumente el filete o agregue la soldadura transversal en el "
    "extremo de la cubreplaca.":
        "Lengthen the welds, increase the fillet or add the transverse weld at the end of "
        "the splice plate.",
    "Alargue las soldaduras a la columna inferior, aumente el filete o agregue la "
    "soldadura transversal.":
        "Lengthen the welds to the lower column, increase the fillet or add the transverse "
        "weld.",
    "Agrande los agujeros de acceso de la soldadura a los mínimos de §J1.6.":
        "Enlarge the weld access holes to the minimums of §J1.6.",
    "La soldadura CJP desarrolla el ala: si no alcanza, el perfil no resiste la fuerza; use "
    "un perfil mayor o ubique el empalme donde el momento sea menor.":
        "The CJP weld develops the flange: if it is not enough, the shape does not resist "
        "the force; use a larger shape or place the splice where the moment is smaller.",
    "Use un perfil de alma más gruesa o agujeros de acceso más bajos.":
        "Use a shape with a thicker web or lower access holes.",
    "Aumente la garganta efectiva de las alas al mínimo de la Tabla J2.3.":
        "Increase the effective throat of the flanges to the minimum of Table J2.3.",
    "Aumente la garganta efectiva del alma al mínimo de la Tabla J2.3.":
        "Increase the effective throat of the web to the minimum of Table J2.3.",
    "Aumente la garganta efectiva de las alas o cambie a CJP; con tracciones altas "
    "considere cubreplacas.":
        "Increase the effective throat of the flanges or change to CJP; with high tension "
        "consider splice plates.",
    "Aumente la garganta del alma o agregue cubreplacas de alma pernadas.":
        "Increase the web throat or add bolted web splice plates.",
    "Aumente el paso entre filas o el gramil de las alas a por lo menos 2⅔ d (mejor 3 d).":
        "Increase the pitch between rows or the flange gage to at least 2⅔ d (better 3 d).",
    "Aumente las distancias al borde de las cubreplacas de ala y al extremo del miembro, o "
    "ajuste el gramil para dejar el borde de la Tabla J3.4 en la placa y en el ala.":
        "Increase the edge distances of the flange plates and to the end of the member, or "
        "adjust the gage to leave the edge distance of Table J3.4 on the plate and the "
        "flange.",
    "Aumente el paso de los pernos del alma a por lo menos 2⅔ d (mejor 3 d).":
        "Increase the pitch of the web bolts to at least 2⅔ d (better 3 d).",
    "Aumente la altura de las cubreplacas del alma o las distancias a sus extremos.":
        "Increase the height of the web plates or the distances to their ends.",
    "Reduzca el paso o las distancias al borde de las cubreplacas de ala al máximo de "
    "§J3.6.":
        "Reduce the pitch or the edge distances of the flange plates to the maximum of "
        "§J3.6.",
    "Reduzca el paso o las distancias al borde de las cubreplacas del alma al máximo de "
    "§J3.6.":
        "Reduce the pitch or the edge distances of the web plates to the maximum of §J3.6.",
    "Agregue filas de pernos en las alas, use pernos de mayor diámetro o grado, o "
    "cubreplacas interiores (pernos a doble corte).":
        "Add bolt rows in the flanges, use larger or higher grade bolts, or inner plates "
        "(bolts in double shear).",
    "Agregue filas de pernos en las alas, use pernos de mayor diámetro o rellenos "
    "desarrollados (§J5.2) para evitar la reducción por rellenos.":
        "Add bolt rows in the flanges, use larger bolts or developed fillers (§J5.2) to "
        "avoid the filler reduction.",
    "Agregue filas de pernos en las alas o use pernos de mayor diámetro.":
        "Add bolt rows in the flanges or use larger bolts.",
    "Aumente el ancho o el espesor de las cubreplacas de ala.":
        "Increase the width or thickness of the flange plates.",
    "Aumente el espesor de las cubreplacas de ala o reduzca la distancia libre entre los "
    "pernos más cercanos a la separación.":
        "Increase the thickness of the flange plates or reduce the clear distance between "
        "the bolts closest to the gap.",
    "Aumente el ancho o el espesor de las cubreplacas interiores.":
        "Increase the width or thickness of the inner plates.",
    "Aumente el ancho o el espesor de las cubreplacas de ala, o la distancia de los pernos "
    "a su extremo.":
        "Increase the width or thickness of the flange plates, or the distance from the "
        "bolts to their end.",
    "Aumente el número de filas o el paso de los pernos de ala, o la distancia al extremo "
    "de la viga.":
        "Increase the number of rows or the pitch of the flange bolts, or the distance to "
        "the end of the beam.",
    "Aumente el número de filas o el paso de los pernos de ala.":
        "Increase the number of rows or the pitch of the flange bolts.",
    "Ubique el empalme en una zona de menor momento o use pernos de menor diámetro: los "
    "agujeros reducen el ala traccionada (§F13.1).":
        "Place the splice where the moment is smaller or use smaller bolts: the holes "
        "reduce the tension flange (§F13.1).",
    "Agregue pernos o una segunda línea de pernos en el alma, o use pernos de mayor "
    "diámetro: el grupo es excéntrico.":
        "Add bolts or a second bolt line in the web, or use larger bolts: the group is "
        "eccentric.",
    "Reduzca la altura de las cubreplacas del alma para que quepan entre los filetes del "
    "perfil.":
        "Reduce the height of the web plates so that they fit between the fillets of the "
        "shape.",
    "Aumente la altura o el espesor de las cubreplacas del alma.":
        "Increase the height or thickness of the web plates.",
    "Use columnas cuyas alas se superpongan, o una placa de apoyo entre ellas; si no, "
    "diseñe sin extremos fresados (las cubreplacas llevan la compresión).":
        "Use columns whose flanges overlap, or a bearing plate between them; otherwise, "
        "design without milled ends (the splice plates carry the compression).",
    "Revise la superposición de las almas o agregue una placa de apoyo.":
        "Check the overlap of the webs or add a bearing plate.",
    "Aumente el espesor de las placas de extremo, acerque las filas de pernos a las alas "
    "(p_f) o pase a una disposición extendida o rigidizada.":
        "Increase the end plate thickness, move the bolt rows closer to the flanges (p_f) "
        "or change to an extended or stiffened layout.",
    "Use pernos de mayor diámetro o grado (A490), una disposición con más filas (8ES) o "
    "placas más gruesas para reducir la acción de palanca.":
        "Use larger or higher grade bolts (A490), a layout with more rows (8ES) or thicker "
        "plates to reduce prying.",
    "Aumente el ancho o el espesor de las placas de extremo.":
        "Increase the width or thickness of the end plates.",
    "Use pernos de mayor diámetro o agregue filas: el cortante lo toman los pernos del ala "
    "comprimida.":
        "Use larger bolts or add rows: the shear is taken by the bolts at the compression "
        "flange.",
    "Aumente el filete de la soldadura del alma a la placa o use CJP.":
        "Increase the fillet of the web-to-plate weld or use CJP.",
    "Aumente el filete de las alas a la placa o use CJP.":
        "Increase the fillet of the flanges to the plate or use CJP.",
    "Aleje las filas de pernos de las alas de la viga (p_f) para dejar espacio a la llave.":
        "Move the bolt rows away from the beam flanges (p_f) to leave wrench clearance.",
    "Ajuste el gramil, p_f, la extensión o el ancho de las placas a las distancias mínimas "
    "de §J3.4 y §J3.5.":
        "Adjust the gage, p_f, the extension or the plate width to the minimum distances of "
        "§J3.4 and §J3.5.",
    "Use rellenos extendidos y desarrollados (§J5.2) o una placa de apoyo entre columnas de "
    "peralte muy distinto.":
        "Use extended and developed fillers (§J5.2) or a bearing plate between columns of "
        "very different depth.",
    # installation requirements
    "Soldaduras con un procedimiento calificado (WPS) según AWS D1.1, electrodo de los "
    "datos y soldadores calificados; inspección visual de todas las soldaduras.":
        "Welds with a qualified procedure (WPS) per AWS D1.1, the electrode of the data and "
        "qualified welders; visual inspection of all welds.",
    "Soldaduras CJP con respaldo o resanado de raíz, inspeccionadas por ultrasonido; "
    "precalentamiento según el espesor (AWS D1.1).":
        "CJP welds with backing or back-gouging, inspected by ultrasound; preheat according "
        "to thickness (AWS D1.1).",
    "Agujeros de acceso con las dimensiones de los datos, cortados lisos y sin entallas "
    "(§J1.6); en perfiles de alas de más de 2 in, aplique además §J1.5 (tenacidad y "
    "agujeros esmerilados).":
        "Access holes with the dimensions of the data, cut smooth and without notches "
        "(§J1.6); in shapes with flanges over 2 in, also apply §J1.5 (toughness and ground "
        "holes).",
    "Garganta efectiva de las PJP según la Tabla J2.1 para el proceso y el bisel elegidos; "
    "el bisel se prepara en la columna superior.":
        "Effective throat of the PJP welds per Table J2.1 for the chosen process and "
        "groove; the groove is prepared in the upper column.",
    "Placa de tope plana, con las caras de apoyo fresadas o planas dentro de las "
    "tolerancias de §M2.6; cada columna soldada a ella con filete todo alrededor del tamaño "
    "de los datos (alas por fuera y por dentro, puntas y alma a ambos lados).":
        "Flat butt plate, with the bearing faces milled or flat within the tolerances of "
        "§M2.6; each column welded to it with a fillet all around of the size in the data "
        "(flanges outside and inside, tips and web on both sides).",
    "Cubreplacas soldadas con el filete, la longitud y, si corresponde, la soldadura "
    "transversal de los datos; no suelde la cubreplaca a lo largo de la separación entre "
    "los miembros.":
        "Splice plates welded with the fillet, length and, where it applies, the transverse "
        "weld of the data; do not weld the splice plate along the gap between the members.",
    "Atiezadores sobre la columna de menor peralte, alineados con los datos, con los "
    "recortes de esquina (clips) para no cruzar los filetes de la columna; soldados a la "
    "placa y al ala con los filetes de los datos o con CJP cuando quedan vacíos.":
        "Stiffeners on the shallower column, aligned as in the data, with corner clips so "
        "they do not cross the column fillets; welded to the plate and the flange with the "
        "fillets of the data or with CJP when left empty.",
    "Placas de extremo soldadas a la viga en taller (alas CJP o con el filete de los datos, "
    "alma con el filete de los datos), planas y a escuadra: las dos placas deben apoyar en "
    "toda su superficie, sin separación (AISC Guía de Diseño 16).":
        "End plates shop-welded to the beam (flanges CJP or with the fillet of the data, web "
        "with the fillet of the data), flat and square: the two plates must bear over their "
        "whole surface, with no gap (AISC Design Guide 16).",
    "Soldaduras con un procedimiento calificado (WPS) según AWS D1.1 y soldadores "
    "calificados; precaliente según el espesor de la placa.":
        "Welds with a qualified procedure (WPS) per AWS D1.1 and qualified welders; preheat "
        "according to the plate thickness.",
    "Sistema sismorresistente (AISC 341-22 §D2.2): pernos de alta resistencia "
    "pretensados, en agujeros estándar (o de ranura corta perpendicular a la fuerza), con "
    "las superficies de contacto preparadas como Clase A o mejor; no combine pernos y "
    "soldaduras en una misma superficie de falla.":
        "Seismic force-resisting system (AISC 341-22 §D2.2): pretensioned high-strength "
        "bolts, in standard holes (or short slots perpendicular to the force), with the "
        "faying surfaces prepared as Class A or better; do not combine bolts and welds on "
        "the same failure surface.",
    "Soldaduras de demanda crítica (AISC 341-22 §A3.4 y §I2.3): metal de aporte con "
    "tenacidad especificada, inspección y ensayos no destructivos según el Capítulo J de "
    "AISC 341; retire las platinas de respaldo y de derrame donde AISC 341 lo pide.":
        "Demand-critical welds (AISC 341-22 §A3.4 and §I2.3): filler metal with specified "
        "toughness, inspection and nondestructive testing per Chapter J of AISC 341; remove "
        "backing bars and weld tabs where AISC 341 requires it.",
    "Empalme de columna (AISC 341-22 §D2.5a): a 4 ft (1.2 m) o más de las conexiones "
    "viga-columna; si la altura libre es menor que 8 ft (2.4 m), a la mitad de ella.":
        "Column splice (AISC 341-22 §D2.5a): 4 ft (1.2 m) or more from the beam-to-column "
        "connections; if the clear height is less than 8 ft (2.4 m), at its mid-height.",
    "Empalme de viga de un pórtico especial: fuera de la zona protegida (AISC 341-22 §D1.3 "
    "y §E3.5c); no suelde ni fije accesorios dentro de ella.":
        "Beam splice of a special moment frame: outside the protected zone (AISC 341-22 "
        "§D1.3 and §E3.5c); do not weld or attach anything inside it.",
    "Agujeros estándar en cubreplacas y miembros, taladrados o punzonados según AISC "
    "360-22 §M2.5; arme las cubreplacas con pasadores antes de colocar los pernos.":
        "Standard holes in splice plates and members, drilled or punched per AISC 360-22 "
        "§M2.5; fit up the splice plates with drift pins before placing the bolts.",
    "Pernos ajustados al menos hasta el contacto firme (snug-tight); preténselos con un "
    "método aprobado si la conexión lleva cargas cíclicas, de fatiga o sísmicas.":
        "Bolts at least snug-tight; pretension them with an approved method if the "
        "connection carries cyclic, fatigue or seismic loads.",
    "Deje entre los extremos de las vigas la separación de los datos: el cálculo supone que "
    "las alas no se tocan y que la compresión pasa por las cubreplacas.":
        "Leave the gap of the data between the beam ends: the design assumes that the "
        "flanges do not touch and that the compression goes through the splice plates.",
    "Cubreplacas interiores a ambos lados del alma, bajo el ala superior y sobre la "
    "inferior, con los mismos pernos que las exteriores.":
        "Inner plates on both sides of the web, under the top flange and over the bottom "
        "one, with the same bolts as the outer plates.",
    "Coloque el empalme a una altura cómoda para el montaje (habitualmente 1.2 m sobre el "
    "piso terminado) y prevea los elementos de izaje y estabilidad durante el montaje "
    "(Manual, Parte 14).":
        "Place the splice at a convenient height for erection (usually 1.2 m above the "
        "finished floor) and provide lifting and stability devices during erection "
        "(Manual, Part 14).",
    "Extremos de las columnas fresados o cortados a escuadra para apoyo por contacto "
    "(§M2.6), con el contacto firme que pide la Tabla 14-2 del Manual; calce las holguras "
    "con lainas de acero si se exceden las tolerancias.":
        "Column ends milled or square-cut for bearing (§M2.6), with the firm contact "
        "required by Manual Table 14-2; fill gaps with steel shims if the tolerances are "
        "exceeded.",
    "Extremos sin fresar: mantenga la separación de los datos; las cubreplacas llevan toda "
    "la compresión.":
        "Ends not milled: keep the gap of the data; the splice plates carry all the "
        "compression.",
    # scope and limitations
    "AISC 341-22: combinaciones de capacidad de §D2.5b, §D2.5c y §E3.6g (o la resistencia "
    "esperada de la viga) con el motor analítico; ubicación del empalme, soldaduras PJP al "
    "200 % y CJP en pórticos especiales. Las combinaciones con la carga sísmica amplificada "
    "son las del proyecto. No se verifican los empalmes de columnas que no son del sistema "
    "sismorresistente (§D2.5c para ellas) ni los arriostramientos.":
        "AISC 341-22: capacity combinations of §D2.5b, §D2.5c and §E3.6g (or the expected "
        "strength of the beam) with the analytic engine; splice location, PJP welds at "
        "200 % and CJP in special frames. The combinations with the overstrength seismic "
        "load are those of the project. Splices of columns that are not part of the "
        "seismic force-resisting system (§D2.5c for them) and braces are not checked.",
    "Modelo CalculiX: las soldaduras son resortes rígidos entre los nodos que unen (sin su "
    "propio material ni tensiones residuales); en las PJP, la parte no soldada de los "
    "extremos apoya por contacto sin fricción; el acero de los miembros es elástico a "
    "partir de d/4 más allá de las cubreplacas o de la línea del empalme.":
        "CalculiX model: the welds are rigid springs between the nodes they join (without "
        "their own material or residual stresses); in PJP welds, the unwelded part of the "
        "ends bears by frictionless contact; the steel of the members is elastic from d/4 "
        "beyond the splice plates or the splice line.",
    "Modelo CalculiX: los pernos siguen la ley de la Parte 7 del Manual con su resistencia "
    "de diseño y apoyan sin holgura; los rellenos no se modelan (reducen la resistencia de "
    "los pernos, §J5.2); los extremos fresados apoyan sin fricción; el acero de los "
    "miembros es elástico a partir de d/4 más allá de las cubreplacas.":
        "CalculiX model: the bolts follow the law of Manual Part 7 with their design "
        "strength and bear without clearance; fillers are not modelled (they reduce the "
        "bolt strength, §J5.2); milled ends bear without friction; the steel of the "
        "members is elastic from d/4 beyond the splice plates.",
    "Curva momento-giro: momento puro con los pernos a su resistencia nominal; es el "
    "comportamiento del empalme, no su resistencia de diseño, y no incluye el pandeo local "
    "de los miembros.":
        "Moment-rotation curve: pure moment with the bolts at their nominal strength; it is "
        "the behaviour of the splice, not its design strength, and it does not include "
        "local buckling of the members.",
    "Las soldaduras CJP se verifican por el metal base (Tabla J2.5); no se verifican la "
    "tenacidad del metal de aporte ni los requisitos de §J1.5 para secciones pesadas, que "
    "van en las notas de instalación.":
        "CJP welds are checked through the base metal (Table J2.5); the toughness of the "
        "filler metal and the requirements of §J1.5 for heavy sections are not checked; "
        "they are in the installation notes.",
    "El cortante y el momento del eje débil se reparten por mitades entre las dos alas "
    "(método elástico en los pernos, tensión de pico en cubreplacas y soldaduras); sin "
    "cubreplacas ni soldadura de alma, el cortante del eje fuerte no se verifica.":
        "The weak-axis shear and moment are split in halves between the two flanges "
        "(elastic method for the bolts, peak stress in splice plates and welds); without "
        "web plates or a web weld, the strong-axis shear is not checked.",
    "Sin extremos fresados, la flexión se reparte como en las vigas y las cubreplacas se "
    "revisan en compresión con K = 0.65.":
        "Without milled ends, bending is split as in beams and the splice plates are "
        "checked in compression with K = 0.65.",
    "Empalme de viga con placas de extremo pernadas: AISC Guía de Diseño 16 con el motor de "
    "placa de extremo de OpenConex (fluencia de la placa por líneas de fluencia, rotura de "
    "pernos con y sin palanca, corte de la extensión, pernos de la zona comprimida, "
    "soldaduras) y AISC 360-22. La placa opuesta ocupa el lugar del ala de la columna: no "
    "hay estados límite de la columna.":
        "Beam splice with bolted end plates: AISC Design Guide 16 with the OpenConex end "
        "plate engine (plate yielding by yield lines, bolt rupture with and without prying, "
        "shear of the extension, bolts in the compression zone, welds) and AISC 360-22. The "
        "opposite plate takes the place of the column flange: there are no column limit "
        "states.",
    "La carga axial se convierte en un momento equivalente (Guía de Diseño 16, §2.5.3); el "
    "cortante lo toman los pernos del lado comprimido.":
        "The axial load is turned into an equivalent moment (Design Guide 16, §2.5.3); the "
        "shear is taken by the bolts on the compression side.",
    "Modelo CalculiX: media unión por simetría; la placa apoya sin fricción sobre el plano "
    "de contacto entre las dos placas y cada perno es un resorte de la mitad de su longitud "
    "de agarre. Sin curva momento-giro para este tipo.":
        "CalculiX model: half joint by symmetry; the plate bears without friction on the "
        "contact plane between the two plates and each bolt is a spring of half its grip "
        "length. No moment-rotation curve for this type.",
    "AISC 341-22: combinaciones de capacidad y zona protegida como en los demás empalmes de "
    "viga; un empalme con placas de extremo en un pórtico especial debe además seguir AISC "
    "358 si cae en una zona de comportamiento inelástico, lo que el programa no verifica.":
        "AISC 341-22: capacity combinations and protected zone as in the other beam "
        "splices; an end plate splice in a special frame must also follow AISC 358 if it "
        "falls in a zone of inelastic behaviour, which the program does not check.",
    # moment-rotation curve
    "Momento plástico del miembro más débil M_p": "Plastic moment of the weaker member M_p",
    "Giro con la rotura del primer perno": "Rotation at the first bolt rupture",
    "Rigidez inicial K_i (secante a M_p/3)": "Initial stiffness K_i (secant at M_p/3)",
    "K_i · L / EI (L entre las secciones de medida; 1 = miembro sin cortar)":
        "K_i · L / EI (L between the measuring sections; 1 = uncut member)",
    "Giro del empalme bajo momento puro, con los pernos a su resistencia nominal R_ult (el "
    "comportamiento del empalme, no su resistencia de diseño). El giro se mide entre dos "
    "secciones a d/4 más allá de las cubreplacas; incluye la flexión elástica de los "
    "miembros en ese tramo.":
        "Rotation of the splice under pure moment, with the bolts at their nominal strength "
        "R_ult (the behaviour of the splice, not its design strength). The rotation is "
        "measured between two sections d/4 beyond the splice plates; it includes the "
        "elastic bending of the members in that length.",
    "Giro del empalme bajo momento puro, con los pernos pretensados y elásticos; el primer "
    "perno se rompe cuando su tracción llega a la resistencia nominal F_nt·A_b (el "
    "comportamiento del empalme, no su resistencia de diseño). Modelo de media unión: el "
    "giro es el doble del de una placa sobre el plano de simetría, medido a L_c de la placa "
    "en cada pieza; incluye la flexión elástica de la viga en ese tramo. La viga del modelo "
    "es elástica: un M_u mayor que M_p indica que la unión es más resistente que la viga.":
        "Rotation of the splice under pure moment, with the bolts pretensioned and elastic; "
        "the first bolt breaks when its tension reaches the nominal strength F_nt·A_b (the "
        "behaviour of the splice, not its design strength). Half model of the joint: the "
        "rotation is twice that of one plate on the plane of symmetry, measured L_c from the "
        "plate on each piece; it includes the elastic bending of the beam in that length. "
        "The beam of the model is elastic: M_u above M_p means that the joint is stronger "
        "than the beam.",
}

# -- HSS splices -----------------------------------------------------------------------
_HSS_SPLICE: dict[str, str] = {
    "filete de {a} en el tubo A y {b} en el tubo B, {electrode}, alrededor de todo el tubo":
        "{a} fillet on tube A and {b} on tube B, {electrode}, all around the tube",
    "alto {height}, largo {length} (DG39 Ec. 4-4, con despuntes de 1 in)":
        "height {height}, length {length} (DG39 Eq. 4-4, with 1 in clips)",
    "Las combinaciones del proyecto con la carga sísmica amplificada (Ω0) dan la "
    "resistencia requerida de §D2.5b; agréguelas en Cargas si faltan. Los pernos del "
    "sistema sismorresistente van pretensados en agujeros estándar (§D2.2). AISC 341 no "
    "trata los tubos en §D2.5 ni en §E3.6g: el requisito de 0.5 RyFy por ala de §D2.5b se "
    "aplica con cada pared del tubo como un ala, una adaptación del criterio hecha por el "
    "programa (combinación D2.5b).":
        "The project combinations with the overstrength seismic load (Ω0) give the required "
        "strength of §D2.5b; add them in Loads if they are missing. The bolts of the seismic "
        "force-resisting system are pretensioned in standard holes (§D2.2). AISC 341 does "
        "not address tubes in §D2.5 or §E3.6g: the 0.5 RyFy per flange requirement of "
        "§D2.5b is applied with each tube wall as a flange, an adaptation of the criterion "
        "made by the program (combination D2.5b).",
    ", pernos de {d}": ", {d} bolts",
    "columna": "column",
    "viga": "beam",
    "empalme": "splice",
    "apoyo": "support",
    "en cada tubo": "on each tube",
    "en el tubo menor": "on the smaller tube",
    "tubo A {a}, tubo B {b}": "tube A {a}, tube B {b}",
    "tubo A {a} a los dos lados": "tube A {a} on both sides",
    "{n} pernos en un círculo a {b} de la cara del tubo A; brida de {width} de diámetro":
        "{n} bolts on a circle {b} from the face of tube A; flange {width} in diameter",
    "{n} pernos: {lines}, a {b} de la cara del tubo A; brida {width} × {depth}":
        "{n} bolts: {lines}, {b} from the face of tube A; flange {width} × {depth}",
    " y ": " and ",
    "{n} cartelas de {t}, {grade}, {sides}, {where}; {size}. Soldadura a la placa: {plate}; "
    "al tubo: {tube}, {electrode}":
        "{n} stiffeners of {t}, {grade}, {sides}, {where}; {size}. Weld to the plate: "
        "{plate}; to the tube: {tube}, {electrode}",
    "{tubes}, {grade}; espesor de diseño {t} mm": "{tubes}, {grade}; design thickness {t} mm",
    "razón {ratio}": "ratio {ratio}",
    "{layout}; espesor {a} (A) y {b} (B), {grade}":
        "{layout}; thickness {a} (A) and {b} (B), {grade}",
    "PJP con garganta efectiva {throat}, {electrode}":
        "PJP with effective throat {throat}, {electrode}",
    "; transición biselada si cambia el espesor": "; beveled transition if the thickness "
                                                  "changes",
    "en línea con las paredes del tubo": "in line with the tube walls",
    "{count} por cara": "{count} per face",
    "{count} en total": "{count} in total",
    "hasta el borde de la placa": "up to the plate edge",
    "{rows} por línea a {pitch} en las dos caras de ancho B":
        "{rows} per line at {pitch} on the two faces of width B",
    "{rows} por línea a {pitch} en las dos caras de alto H":
        "{rows} per line at {pitch} on the two faces of height H",
    "{grade} de {d}, {threads}, agujero {hole}": "{grade} {d}, {threads}, {hole} hole",
    "entre pernos consecutivos": "between consecutive bolts",
    "entre pernos, uno cada {every} espacios": "between bolts, one every {every} spaces",
    "Soldadura del tubo {tube}: fuerza normal y cortante por unidad de largo (recta de "
    "ajuste; pico en una estación)":
        "Weld of tube {tube}: normal and shear force per unit length (fitted line; peak at "
        "one station)",
    "(pico {n}, {v})": "(peak {n}, {v})",
    "Soldadura de los atiezadores del tubo {tube} a la placa: fuerza normal y cortante por "
    "unidad de largo (media en h_st del más cargado)":
        "Weld of the stiffeners of tube {tube} to the plate: normal and shear force per unit "
        "length (mean over h_st of the most loaded one)",
    "{name}: empalme de {member} HSS, {short} {title}":
        "{name}: HSS {member} splice, {short} {title}",
    "; de deslizamiento crítico, clase {cls}": "; slip-critical, class {cls}",
    ", con una segunda placa en cruz de {width}": ", with a second cross plate {width} wide",
    "AISC 360-22 (Capítulos D a K), Manual AISC 16.ª ed. (Partes 7 y 9) y AISC Design "
    "Guide 24, 2.ª ed.":
        "AISC 360-22 (Chapters D to K), AISC Manual 16th ed. (Parts 7 and 9) and AISC "
        "Design Guide 24, 2nd ed.",
    "{width} × {t}{cross}, {grade}; separación entre extremos {gap}, holgura de la ranura "
    "{clearance}":
        "{width} × {t}{cross}, {grade}; gap between ends {gap}, slot clearance {clearance}",
    "cuatro filetes de {size} × {length} por placa en cada tubo, {electrode}":
        "four {size} × {length} fillets per plate on each tube, {electrode}",
    "cepillados: la compresión pasa por contacto": "milled: compression passes by bearing",
    "sin contacto: la compresión pasa por las soldaduras":
        "no bearing: compression passes through the welds",
    "Fuerzas en la junta: N axial (tracción positiva), Vy a lo ancho (B), Vz a lo alto (H), "
    "T torsión, My con tracción del lado +z (flexión en el plano del alto) y Mz con "
    "tracción del lado +y.":
        "Forces at the joint: N axial (tension positive), Vy along the width (B), Vz along "
        "the height (H), T torsion, My with tension on the +z side (bending in the plane of "
        "the height) and Mz with tension on the +y side.",
    "Deformación plástica máxima de los tubos (zona de la junta)":
        "Largest plastic strain of the tubes (joint zone)",
    "Tracción del perno más cargado (con palanca)": "Tension of the most loaded bolt (with "
                                                    "prying)",
    "Mayor separación entre las bridas": "Largest gap between the flanges",
    "Separación y distancias a los bordes de los pernos (§J3.4 a §J3.6), espacio para la "
    "llave, tamaños mínimos de soldadura (Tabla J2.4) y ajuste de las placas. No dependen "
    "de las cargas: un valor fuera de estos límites es un error de la disposición.":
        "Bolt spacing and edge distances (§J3.4 to §J3.6), wrench clearance, minimum weld "
        "sizes (Table J2.4) and fit of the plates. They do not depend on the loads: a value "
        "outside these limits is a layout error.",
    "Brida apernada redonda": "Round bolted flange",
    "Brida apernada en dos lados": "Flange bolted on two sides",
    "Brida apernada en cuatro lados": "Flange bolted on four sides",
    "Soldadura directa CJP o PJP": "Direct CJP or PJP weld",
    "Placa de tope entre tubos": "Butt plate between tubes",
    "Placa pasante ranurada": "Slotted through plate",
    "columna del sistema sismorresistente (§D2.5)":
        "column of the seismic force-resisting system (§D2.5)",
    "columna de pórtico especial a momento, SMF (§D2.5 y §E3.6g)":
        "column of a special moment frame, SMF (§D2.5 and §E3.6g)",
    "AISC 341-22 §D2.5b(b)(2), adaptado a tubos (interpretación del programa: cada pared "
    "como un ala): 0.5 RyFy A del tubo menor":
        "AISC 341-22 §D2.5b(b)(2), adapted to tubes (program interpretation: each wall as a "
        "flange): 0.5 RyFy A of the smaller tube",
    "AISC 341-22 §E3.6g.5: RyFy Zx y ΣMpc/Hc": "AISC 341-22 §E3.6g.5: RyFy Zx and ΣMpc/Hc",
    "Modelo CalculiX: tubos y placas con un hexaedro C3D8I en el espesor de la pared o de "
    "la placa, plásticos junto a la junta y elásticos lejos; soldaduras como resortes "
    "rígidos entre el tubo y la placa (la verificación toma la recta de mejor ajuste a lo "
    "largo de cada cara, sin el pico local de las esquinas); pernos como resortes entre los "
    "agujeros, ajustados sin pretensión, y contacto entre las bridas. La tracción FEM de "
    "los pernos (con la palanca elástica a carga mayorada) se verifica además de la palanca "
    "de la Guía de Diseño 24 y suele gobernar: pide bridas más gruesas que la guía.":
        "CalculiX model: tubes and plates with one C3D8I hexahedron through the wall or "
        "plate thickness, plastic next to the joint and elastic away from it; welds as rigid "
        "springs between the tube and the plate (the check takes the best-fit line along "
        "each face, without the local peak at the corners); bolts as springs between the "
        "holes, snug-tight, and contact between the flanges. The FEM bolt tension (with "
        "elastic prying at factored load) is checked in addition to the prying of Design "
        "Guide 24 and usually governs: it asks for thicker flanges than the guide.",
    " Atiezadores como placas de hexaedros en escalones, unidos al tubo y a la placa con "
    "resortes rígidos.":
        " Stiffeners as stepped hexahedron plates, joined to the tube and the plate with "
        "rigid springs.",
    # recommendations
    "Alargue los filetes (menos rezago de cortante) o use un tubo más grueso.":
        "Lengthen the fillets (less shear lag) or use a thicker tube.",
    "Alargue los filetes de la placa pasante o use un tubo más grueso (el corte en la pared "
    "junto al filete no alcanza).":
        "Lengthen the fillets of the through plate or use a thicker tube (the shear in the "
        "wall next to the fillet is not enough).",
    "La sección del tubo no alcanza en la junta: use un tubo más grueso o mayor (el empalme "
    "no puede ser más resistente que el tubo).":
        "The tube section is not enough at the joint: use a thicker or larger tube (the "
        "splice cannot be stronger than the tube).",
    "Use más pernos o de mayor diámetro, o una brida más gruesa (menos efecto palanca).":
        "Use more or larger bolts, or a thicker flange (less prying).",
    "Aumente el espesor de la brida circular o acerque los pernos al tubo (b menor).":
        "Increase the thickness of the circular flange or move the bolts closer to the tube "
        "(smaller b).",
    "La brida es tan gruesa que no hay palanca: el límite de α' solo avisa; puede reducir "
    "el espesor.":
        "The flange is so thick that there is no prying: the α' limit is only a warning; "
        "you can reduce the thickness.",
    "Aumente el espesor de la brida, use pernos mayores o más pernos por línea, o acerque "
    "los pernos al tubo.":
        "Increase the flange thickness, use larger bolts or more bolts per line, or move the "
        "bolts closer to the tube.",
    "Hay más largo de brida por perno del que trabaja con la palanca: agregue pernos en la "
    "línea o reduzca la separación.":
        "There is more flange length per bolt than works with prying: add bolts to the line "
        "or reduce the spacing.",
    "Use más pernos, de mayor diámetro o una superficie de clase B.":
        "Use more or larger bolts, or a class B surface.",
    "Aumente el espesor de la brida o la distancia al borde.":
        "Increase the flange thickness or the edge distance.",
    "Aumente el filete del tubo A hasta desarrollar la pared (o justifique con las "
    "fuerzas).":
        "Increase the fillet of tube A until it develops the wall (or justify it with the "
        "forces).",
    "Aumente el filete del tubo B hasta desarrollar la pared (o justifique con las "
    "fuerzas).":
        "Increase the fillet of tube B until it develops the wall (or justify it with the "
        "forces).",
    "Use al menos el filete mínimo de la Tabla J2.4 para el espesor de la placa.":
        "Use at least the minimum fillet of Table J2.4 for the plate thickness.",
    "Aumente el filete entre el tubo y la placa, o use electrodo E80XX.":
        "Increase the fillet between the tube and the plate, or use E80XX electrode.",
    "Reduzca la separación entre pernos (§J3.6).": "Reduce the bolt spacing (§J3.6).",
    "Agrande la brida para dar la distancia al borde de la Tabla J3.4.":
        "Enlarge the flange to give the edge distance of Table J3.4.",
    "Aleje los pernos del tubo (b mayor) para que entre la llave junto a la soldadura.":
        "Move the bolts away from the tube (larger b) so that the wrench fits next to the "
        "weld.",
    "Acerque los pernos a las caras del tubo o agregue pernos en las otras caras (C-2).":
        "Move the bolts closer to the tube faces or add bolts on the other faces (C-2).",
    "Aumente la garganta de la PJP hasta el mínimo de la Tabla J2.3.":
        "Increase the PJP throat to the minimum of Table J2.3.",
    "Aumente la garganta de la PJP o use CJP.": "Increase the PJP throat or use CJP.",
    "Las paredes no quedan alineadas: use tubos del mismo tamaño exterior o una placa de "
    "tope (P-1).":
        "The walls do not line up: use tubes of the same outside size or a butt plate "
        "(P-1).",
    "Bisele el tubo más grueso con una pendiente de 1:2.5 (transición) o use una placa de "
    "tope.":
        "Bevel the thicker tube with a 1:2.5 slope (transition) or use a butt plate.",
    "Agrande la placa de tope para que asienten los dos tubos y sus soldaduras.":
        "Enlarge the butt plate so that both tubes and their welds sit on it.",
    "Aumente el espesor de la placa de tope (trabaja en voladizo entre las paredes "
    "desfasadas).":
        "Increase the butt plate thickness (it works as a cantilever between the offset "
        "walls).",
    "Alargue los filetes de la placa pasante: el rezago de cortante necesita largo ≥ el "
    "ancho.":
        "Lengthen the fillets of the through plate: shear lag needs a length ≥ the width.",
    "Use el filete y el largo mínimos de §J2.2b.": "Use the minimum fillet and length of "
                                                   "§J2.2b.",
    "Aumente el filete o el largo de las soldaduras de la placa pasante.":
        "Increase the fillet or the length of the through plate welds.",
    "La placa pasante debe ser más ancha que el tubo para soldar por fuera; ajuste el "
    "ancho.":
        "The through plate must be wider than the tube to be welded outside; adjust the "
        "width.",
    "Ajuste el ancho de la segunda placa de la cruz.": "Adjust the width of the second cross "
                                                       "plate.",
    "Aumente el espesor o el ancho de la placa pasante, o reduzca la separación entre los "
    "extremos de los tubos.":
        "Increase the thickness or width of the through plate, or reduce the gap between the "
        "tube ends.",
    "Aumente el espesor de la brida, agregue atiezadores entre pernos o en línea con las "
    "paredes, o use pernos mayores.":
        "Increase the flange thickness, add stiffeners between bolts or in line with the "
        "walls, or use larger bolts.",
    "Use atiezadores más gruesos (al menos el espesor de la pared del tubo por la razón de "
    "fluencias, DG39).":
        "Use thicker stiffeners (at least the tube wall thickness times the yield ratio, "
        "DG39).",
    "Use atiezadores más gruesos o más bajos (pandeo local de la cartela).":
        "Use thicker or lower stiffeners (local buckling of the stiffener).",
    "Alargue los atiezadores hasta h/tan 30° (DG39 Ec. 4-4).":
        "Lengthen the stiffeners to h/tan 30° (DG39 Eq. 4-4).",
    "La pared del tubo no toma el cortante del atiezador: use un tubo más grueso o un "
    "atiezador más largo.":
        "The tube wall does not take the stiffener shear: use a thicker tube or a longer "
        "stiffener.",
    "Aumente el filete del atiezador a la placa o use CJP (obligatoria si el atiezador pasa "
    "de 3/8 in).":
        "Increase the stiffener-to-plate fillet or use CJP (required if the stiffener is "
        "over 3/8 in).",
    "Aumente el filete del atiezador al tubo.": "Increase the stiffener-to-tube fillet.",
    "Separe los pernos del atiezador para que entre la llave, o mueva el atiezador.":
        "Move the bolts away from the stiffener so that the wrench fits, or move the "
        "stiffener.",
    "Los atiezadores fluyen en el modelo: auméntelos de espesor.":
        "The stiffeners yield in the model: make them thicker.",
    "El perno más traccionado del modelo CalculiX no alcanza: brida más gruesa (menos "
    "palanca), pernos mayores o más pernos.":
        "The bolt with most tension in the CalculiX model is not enough: thicker flange "
        "(less prying), larger bolts or more bolts.",
    "Use pernos de mayor diámetro o más pernos.": "Use larger bolts or more bolts.",
    "La soldadura del tubo a su placa no alcanza en el modelo: aumente el filete o use "
    "electrodo E80XX.":
        "The weld of the tube to its plate is not enough in the model: increase the fillet "
        "or use E80XX electrode.",
    "Los tubos se deforman plásticamente junto a la placa: use una placa más gruesa (más "
    "rígida) o un tubo más grueso.":
        "The tubes deform plastically next to the plate: use a thicker (stiffer) plate or a "
        "thicker tube.",
    "Las placas se deforman plásticamente: aumente su espesor.":
        "The plates deform plastically: increase their thickness.",
    "Suba el empalme: al menos 4 ft (1.2 m) sobre la conexión viga-columna, o a media "
    "altura libre si es menor que 8 ft.":
        "Raise the splice: at least 4 ft (1.2 m) above the beam-to-column connection, or at "
        "mid clear height if it is less than 8 ft.",
    "Aumente la garganta de la PJP hasta el 200 % de la demanda sísmica o use CJP.":
        "Increase the PJP throat to 200 % of the seismic demand or use CJP.",
    "En columnas de SMF los empalmes soldados van con CJP: use la soldadura directa W-1 con "
    "CJP o un empalme pernado.":
        "In SMF columns welded splices use CJP: use the direct weld W-1 with CJP or a bolted "
        "splice.",
    "El modelo no llegó a toda la carga: el empalme no la resiste; refuércelo según las "
    "verificaciones que no cumplen.":
        "The model did not reach the full load: the splice does not resist it; strengthen "
        "it according to the failing checks.",
    # installation requirements
    "Soldaduras de filete alrededor de todo el tubo (o en las cuatro líneas de la placa "
    "pasante), del tamaño de los datos, con inspección visual según AWS D1.1.":
        "Fillet welds all around the tube (or on the four lines of the through plate), of "
        "the size in the data, with visual inspection per AWS D1.1.",
    "Extremos de los tubos cortados a escuadra y cepillados o fresados, en contacto pleno "
    "con la placa (o con el otro tubo): la compresión pasa por contacto y las soldaduras "
    "solo toman la tracción.":
        "Tube ends square-cut and milled, in full contact with the plate (or the other "
        "tube): compression passes by bearing and the welds only take tension.",
    "Bridas planas después de soldar (enderezadas si la soldadura las deforma), con los "
    "agujeros alineados entre las dos bridas.":
        "Flanges flat after welding (straightened if the weld distorts them), with the holes "
        "lined up between the two flanges.",
    "Distancias entre pernos, a los bordes y al tubo según los datos; la llave debe entrar "
    "entre la tuerca y la soldadura.":
        "Distances between bolts, to the edges and to the tube as in the data; the wrench "
        "must fit between the nut and the weld.",
    "AISC 341-22 §D2.2: pernos del sistema sismorresistente pretensados, en agujeros "
    "estándar, con superficies de contacto de clase A o mejor.":
        "AISC 341-22 §D2.2: bolts of the seismic force-resisting system pretensioned, in "
        "standard holes, with class A faying surfaces or better.",
    "AISC 341-22: identifique las soldaduras de demanda crítica del empalme (§A3.4b) y "
    "ejecútelas según AWS D1.8.":
        "AISC 341-22: identify the demand-critical welds of the splice (§A3.4b) and make "
        "them per AWS D1.8.",
    "Soldadura de ranura con respaldo o placa de respaldo interior (el interior del tubo no "
    "es accesible), según un procedimiento precalificado de AWS D1.1.":
        "Groove weld with backing or an inside backing plate (the inside of the tube is not "
        "accessible), per a prequalified AWS D1.1 procedure.",
    "Ranuras de los tubos con la holgura de los datos y extremos de la ranura taladrados "
    "para evitar entallas; filetes en las cuatro esquinas de cada placa con el largo de los "
    "datos.":
        "Tube slots with the clearance of the data and drilled slot ends to avoid notches; "
        "fillets at the four corners of each plate with the length of the data.",
    "Atiezadores (cartelas) en las posiciones de los datos, con despuntes de 1 in en la "
    "esquina contra el tubo y la placa (paso de las soldaduras del tubo); soldados a la "
    "placa y al tubo con el filete de los datos, o con CJP si el atiezador pasa de 3/8 in y "
    "el filete no alcanza (Guía de Diseño 39 §3.7.5). Deje espacio para la llave junto a "
    "cada perno.":
        "Stiffeners at the positions of the data, with 1 in clips at the corner against "
        "the tube and the plate (passage of the tube welds); welded to the plate and the "
        "tube with the fillet of the data, or with CJP if the stiffener is over 3/8 in and "
        "the fillet is not enough (Design Guide 39 §3.7.5). Leave wrench clearance next to "
        "each bolt.",
    "Pernos pretensados (Tabla J3.1) con un método aprobado y superficies de contacto de la "
    "clase supuesta.":
        "Bolts pretensioned (Table J3.1) with an approved method and faying surfaces of the "
        "assumed class.",
    "Pernos pretensados (Tabla J3.1): trabajan a tracción con efecto palanca; con cargas "
    "que invierten de signo o vibración, el pretensado es obligatorio.":
        "Bolts pretensioned (Table J3.1): they work in tension with prying; with load "
        "reversal or vibration, pretension is mandatory.",
    # scope and limitations
    "La sección de los dos tubos en la junta se verifica con las resistencias de la sección "
    "(§H1.1 y §H3.2, pandeo local incluido); el pandeo del miembro va en el análisis "
    "global. Las cargas son las de la junta.":
        "The section of both tubes at the joint is checked with the section strengths (§H1.1 "
        "and §H3.2, local buckling included); member buckling belongs to the global "
        "analysis. The loads are those at the joint.",
    "Bridas según la Guía de Diseño 24 de AISC (2.ª ed.): redonda con la línea de fluencia "
    "de Igarashi; rectangulares con el efecto palanca de la Parte 9 del Manual. Esos "
    "métodos son para tracción axial: con momento, la tracción de cada perno sale del "
    "método elástico con la zona en contacto y la palanca se aplica al perno más cargado, "
    "fuera del rango validado por la guía; el modelo CalculiX lo confirma.":
        "Flanges per AISC Design Guide 24 (2nd ed.): round with the Igarashi yield line; "
        "rectangular with the prying of Manual Part 9. Those methods are for axial tension: "
        "with moment, the tension of each bolt comes from the elastic method with the "
        "contact zone and prying is applied to the most loaded bolt, outside the range "
        "validated by the guide; the CalculiX model confirms it.",
    "Atiezadores: espesor, esbeltez, largo y soldaduras según la Guía de Diseño 39 de AISC "
    "(§3.7.4, §3.7.5 y Ec. 4-4), con la esbeltez exigida siempre en los empalmes. La Guía "
    "de Diseño 24 y CIDECT no tienen método para bridas de tubos con atiezadores: el "
    "programa reemplaza p/b' de la palanca de la Parte 9 por el parámetro Y de líneas de "
    "fluencia del panel entre atiezadores (interpretación del programa); el modelo "
    "CalculiX lo confirma.":
        "Stiffeners: thickness, slenderness, length and welds per AISC Design Guide 39 "
        "(§3.7.4, §3.7.5 and Eq. 4-4), with the slenderness always required in splices. "
        "Design Guide 24 and CIDECT have no method for tube flanges with stiffeners: the "
        "program replaces p/b' of the Part 9 prying with the yield-line parameter Y of the "
        "panel between stiffeners (program interpretation); the CalculiX model confirms it.",
    "Placa pasante con el rezago de cortante de la Tabla D3.1 (casos 5 y 6); la placa "
    "trabaja como sección rectangular en la separación entre los extremos (tracción o "
    "compresión corta, flexión y corte).":
        "Through plate with the shear lag of Table D3.1 (cases 5 and 6); the plate works as "
        "a rectangular section in the gap between the ends (tension or short compression, "
        "bending and shear).",
    "Esta configuración no tiene modelo CalculiX: solo diseño analítico.":
        "This configuration has no CalculiX model: analytic design only.",
    "Curva momento-giro (vigas siempre; columnas si se marca): momento puro M_y sin "
    "factores con el mismo modelo; la rotura del primer perno se marca cuando su tracción "
    "llega a F_nt A_b, no se modela.":
        "Moment-rotation curve (beams always; columns if checked): unfactored pure moment "
        "M_y with the same model; the first bolt rupture is marked when its tension reaches "
        "F_nt A_b, it is not modelled.",
    "Curva momento-giro (vigas siempre; columnas si se marca): momento puro M_y sin "
    "factores con el mismo modelo; la rotura del primer perno se marca cuando su cortante "
    "llega a su resistencia nominal (F_nv A_b, o la del fabricante en pernos ciegos), no se "
    "modela.":
        "Moment-rotation curve (beams always; columns if checked): unfactored pure moment "
        "M_y with the same model; the first bolt rupture is marked when its shear reaches "
        "its nominal strength (F_nv A_b, or the manufacturer's for blind bolts), it is not "
        "modelled.",
    "Modelo CalculiX: tubos y cubreplacas con un hexaedro C3D8I en el espesor (los rellenos "
    "unidos a su cubreplaca), plásticos junto a la junta y elásticos lejos; cada perno, en "
    "cada cara, como resortes entre el agujero de la cubreplaca y el de la pared (uno a lo "
    "largo del perno y dos de corte con la ley de perno), ajustado sin pretensión, y "
    "contacto entre las cubreplacas y las paredes. Un perno pasante son dos de estos "
    "conectores, uno por cara. Con extremos terminados y sin separación, los tubos se "
    "apoyan entre sí por contacto. En pernos ciegos el modelo no verifica la tracción del "
    "perno (el dato del fabricante no está).":
        "CalculiX model: tubes and side plates with one C3D8I hexahedron through the "
        "thickness (fillers joined to their plate), plastic next to the joint and elastic "
        "away from it; each bolt, at each face, as springs between the hole of the plate "
        "and that of the wall (one along the bolt and two in shear with the bolt law), snug "
        "tight, and contact between the plates and the walls. A through bolt is two such "
        "connectors, one per face. With finished ends and no gap, the tubes bear on each "
        "other by contact. With blind bolts the model does not check the bolt tension (the "
        "manufacturer's value is not in the data).",
    "AISC 341-22 solo para columnas (§D2.5 y §E3.6g): las combinaciones de capacidad son "
    "analíticas (sin modelo CalculiX). Sin fatiga.":
        "AISC 341-22 for columns only (§D2.5 and §E3.6g): the capacity combinations are "
        "analytic (without a CalculiX model). No fatigue.",
    "Sin requisitos sísmicos para vigas (AISC 341 §E3.5c es de vigas W de SMF) ni fatiga.":
        "No seismic requirements for beams (AISC 341 §E3.5c is for W beams of SMF) and no "
        "fatigue.",
    # moment-rotation curve
    "Momento plástico del tubo más débil M_p = F_y Z": "Plastic moment of the weaker tube "
                                                       "M_p = F_y Z",
    "K_i · L / EI (L del modelo; 1 = tubo sin cortar)":
        "K_i · L / EI (L of the model; 1 = uncut tube)",
    "Giro del extremo del tubo B bajo momento puro M_y, sin factores (el comportamiento del "
    "empalme, no su resistencia de diseño). Incluye la flexión elástica de los dos tramos de "
    "tubo del modelo; la rotura del primer perno se marca cuando su tracción llega a F_nt "
    "A_b. Da el resorte de giro del empalme para el modelo de la estructura.":
        "End rotation of tube B under unfactored pure moment M_y (the behaviour of the "
        "splice, not its design strength). It includes the elastic bending of both tube "
        "segments of the model; the first bolt rupture is marked when its tension reaches "
        "F_nt A_b. It gives the rotational spring of the splice for the structural model.",
    "Giro del extremo del tubo B bajo momento puro M_y, sin factores (el comportamiento del "
    "empalme, no su resistencia de diseño). Incluye la flexión elástica de los dos tramos de "
    "tubo del modelo; la rotura del primer perno se marca cuando su cortante llega a su "
    "resistencia nominal (F_nv A_b, o la del fabricante en pernos ciegos). Da el resorte de "
    "giro del empalme para el modelo de la estructura.":
        "End rotation of tube B under unfactored pure moment M_y (the behaviour of the "
        "splice, not its design strength). It includes the elastic bending of both tube "
        "segments of the model; the first bolt rupture is marked when its shear reaches its "
        "nominal strength (F_nv A_b, or the manufacturer's for blind bolts). It gives the "
        "rotational spring of the splice for the structural model.",
    "Giro con la rotura del primer perno (F_nv A_b a cortante)":
        "Rotation at the rupture of the first bolt (F_nv A_b in shear)",
    "rotura del primer perno a cortante": "shear rupture of the first bolt",
}

# -- angle splices ---------------------------------------------------------------------
_ANGLE_SPLICE: dict[str, str] = {
    "{rows} filas por lado a {s}, {lines}; a {member} del extremo del tramo y {plate} del "
    "extremo de la placa":
        "{rows} rows per side at {s}, {lines}; {member} from the end of the member and "
        "{plate} from the end of the plate",
    "2L espalda con espalda": "2L back to back",
    "L sencillo": "single L",
    "{lines} líneas (gramil {gage} desde el talón, {gage2} entre líneas)":
        "{lines} lines (gage {gage} from the heel, {gage2} between lines)",
    "1 línea a {gage} del talón": "1 line {gage} from the heel",
    "placa central entre las alas verticales": "central plate between the vertical legs",
    "cubreplaca": "splice plate",
    "tramo A {a}, tramo B {b}": "member A {a}, member B {b}",
    "tramo A {a} a los dos lados": "member A {a} on both sides",
    " por angular": " per angle",
    "{member}; {parts}, {grade}; ala vertical {v} mm, horizontal {h} mm":
        "{member}; {parts}, {grade}; vertical leg {v} mm, horizontal {h} mm",
    "tramo {side}: {legs}": "member {side}: {legs}",
    "Fuerza axial de cada ala{per} — ": "Axial force of each leg{per} — ",
    "; {n} en total": "; {n} in total",
    "Perno más cargado del {leg} (un plano de corte)":
        "Most loaded bolt of the {leg} (one shear plane)",
    "{name}: empalme apernado de {member}, {short} {title}":
        "{name}: bolted splice of {member}, {short} {title}",
    "angulares dobles": "double angles",
    "angular": "single angle",
    "Separación entre tramos": "Gap between members",
    "Separación entre espaldas": "Gap between backs",
    "Ángulo de empalme": "Splice angle",
    "Fuerzas del miembro completo en la junta: N axial (tracción positiva), Vy a lo largo "
    "de las alas horizontales, Vz a lo largo de las verticales, My en el plano de las alas "
    "verticales y Mz en el de las horizontales.":
        "Forces of the whole member at the joint: N axial (tension positive), Vy along the "
        "horizontal legs, Vz along the vertical ones, My in the plane of the vertical legs "
        "and Mz in that of the horizontal ones.",
    "Alargamiento del empalme (entre las secciones de medida)":
        "Splice elongation (between the measuring sections)",
    "Deformación plástica máxima de los ángulos (zona del empalme)":
        "Largest plastic strain of the angles (splice zone)",
    "Deformación plástica máxima de las placas o ángulos de empalme":
        "Largest plastic strain of the splice plates or angles",
    "Separación mínima y máxima entre pernos (§J3.4, §J3.6), distancias a los bordes de los "
    "angulares y de las cubreplacas (§J3.5, Tabla J3.4), gramil fuera del filete y ajuste "
    "de las placas en la separación del 2L. No dependen de las cargas: un perno fuera de "
    "estos límites es un error de la disposición.":
        "Minimum and maximum bolt spacing (§J3.4, §J3.6), edge distances of the angles and "
        "the splice plates (§J3.5, Table J3.4), gage clear of the fillet and fit of the "
        "plates in the 2L gap. They do not depend on the loads: a bolt outside these limits "
        "is a layout error.",
    "AISC 360-22 (Capítulos D, H y J) y Manual AISC 16.ª ed. (Partes 7 y 9)":
        "AISC 360-22 (Chapters D, H and J) and AISC Manual 16th ed. (Parts 7 and 9)",
    "Cubreplaca en un ala": "Splice plate on one leg",
    "Cubreplacas en ambas alas": "Splice plates on both legs",
    "Ángulo de empalme interior": "Inner splice angle",
    "Cubreplacas por angular": "Splice plates per angle",
    "Placa central a doble corte": "Central plate in double shear",
    "Ángulos de empalme interiores": "Inner splice angles",
    # recommendations
    "Use pernos de mayor diámetro, rosca excluida, más filas en el ala vertical o más "
    "distancia al borde (el desgarro del perno extremo suele gobernar).":
        "Use larger bolts, threads excluded, more rows in the vertical leg or more edge "
        "distance (tearout of the end bolt usually governs).",
    "Use pernos de mayor diámetro, rosca excluida, más filas en el ala horizontal o más "
    "distancia al borde (el desgarro del perno extremo suele gobernar).":
        "Use larger bolts, threads excluded, more rows in the horizontal leg or more edge "
        "distance (tearout of the end bolt usually governs).",
    "Use más pernos o una superficie de clase B.": "Use more bolts or a class B surface.",
    "El angular A no alcanza: use un perfil mayor.": "Angle A is not enough: use a larger "
                                                     "shape.",
    "El angular B no alcanza: use un perfil mayor.": "Angle B is not enough: use a larger "
                                                     "shape.",
    "Empalme las dos alas (U mayor) o alargue el grupo de pernos (más filas) para reducir "
    "el desfase x̄/l; si no basta, use un angular mayor.":
        "Splice both legs (larger U) or lengthen the bolt group (more rows) to reduce the "
        "eccentricity x̄/l; if that is not enough, use a larger angle.",
    "Alargue el grupo de pernos del ala vertical o aumente la distancia al extremo del "
    "angular.":
        "Lengthen the bolt group of the vertical leg or increase the distance to the end of "
        "the angle.",
    "Alargue el grupo de pernos del ala horizontal o aumente la distancia al extremo del "
    "angular.":
        "Lengthen the bolt group of the horizontal leg or increase the distance to the end "
        "of the angle.",
    "La placa de un solo lado trabaja excéntrica: aumente su espesor o su ancho, o empalme "
    "también la otra ala.":
        "The one-sided plate works eccentrically: increase its thickness or width, or also "
        "splice the other leg.",
    "Aumente el espesor de la placa del ala vertical o acerque las filas de pernos a la "
    "junta.":
        "Increase the thickness of the vertical leg plate or move the bolt rows closer to "
        "the joint.",
    "Aumente el espesor de la placa del ala horizontal o acerque las filas de pernos a la "
    "junta.":
        "Increase the thickness of the horizontal leg plate or move the bolt rows closer to "
        "the joint.",
    "Aumente el espesor, el ancho o el grado de la placa del ala vertical.":
        "Increase the thickness, width or grade of the vertical leg plate.",
    "Aumente el espesor, el ancho o el grado de la placa del ala horizontal.":
        "Increase the thickness, width or grade of the horizontal leg plate.",
    "Use un angular de empalme mayor o más grueso.": "Use a larger or thicker splice angle.",
    "La placa central no cabe entre los angulares: ajuste su espesor a la separación entre "
    "espaldas (con rellenos si hace falta).":
        "The central plate does not fit between the angles: match its thickness to the gap "
        "between backs (with fillers if needed).",
    "Con rellenos de más de 1/4 in, desarrolle el relleno (más pernos que lo atraviesen) o "
    "acepte la reducción de §J5.2 en el cortante de los pernos.":
        "With fillers over 1/4 in, develop the filler (more bolts through it) or accept the "
        "reduction of §J5.2 in the bolt shear.",
    "El gramil del ala vertical cae sobre el chaflán del angular: aléjelo de la espalda.":
        "The gage of the vertical leg falls on the angle fillet: move it away from the back.",
    "El gramil del ala horizontal cae sobre el chaflán del angular: aléjelo de la espalda.":
        "The gage of the horizontal leg falls on the angle fillet: move it away from the "
        "back.",
    "El perno más cargado del ala vertical en el modelo CalculiX no alcanza: use pernos "
    "mayores o más filas.":
        "The most loaded bolt of the vertical leg in the CalculiX model is not enough: use "
        "larger bolts or more rows.",
    "El perno más cargado del ala horizontal en el modelo CalculiX no alcanza: use pernos "
    "mayores o más filas.":
        "The most loaded bolt of the horizontal leg in the CalculiX model is not enough: use "
        "larger bolts or more rows.",
    "Las placas o ángulos de empalme se deforman plásticamente en el modelo: aumente su "
    "espesor o su ancho.":
        "The splice plates or angles deform plastically in the model: increase their "
        "thickness or width.",
    "Los ángulos se deforman plásticamente en el modelo: empalme las dos alas o use un "
    "perfil mayor.":
        "The angles deform plastically in the model: splice both legs or use a larger shape.",
    "Corrija la disposición de pernos para cumplir las distancias de §J3.4 a §J3.6.":
        "Correct the bolt layout to meet the distances of §J3.4 to §J3.6.",
    # installation requirements
    "Extremos de los angulares cortados a escuadra, con la separación en la junta de los "
    "datos; el empalme transmite toda la fuerza por los pernos, no por contacto.":
        "Angle ends square-cut, with the joint gap of the data; the splice transfers all the "
        "force through the bolts, not by bearing.",
    "Agujeros del tipo de los datos, perforados o punzonados y escariados; las distancias "
    "entre pernos y a los bordes según los datos (no menores que las de §J3.4 y §J3.5).":
        "Holes of the type in the data, drilled or punched and reamed; bolt spacing and edge "
        "distances as in the data (not less than those of §J3.4 and §J3.5).",
    "Placas o angular de empalme en contacto con las alas en toda su superficie, sin "
    "rebabas ni pintura gruesa entre las piezas.":
        "Splice plates or angle in contact with the legs over their whole surface, without "
        "burrs or thick paint between the parts.",
    "Separación entre las espaldas de los angulares mantenida por la placa central o por "
    "rellenos; los rellenos de los datos atravesados por los pernos del empalme.":
        "Gap between the backs of the angles kept by the central plate or by fillers; the "
        "fillers of the data crossed by the splice bolts.",
    "Angular de empalme anidado con la arista del talón redondeada o achaflanada para que "
    "asiente sobre el radio del angular principal.":
        "Nested splice angle with the heel edge rounded or chamfered so that it sits on the "
        "fillet of the main angle.",
    "Pernos pretensados (Tabla J3.1) con un método aprobado y superficies de contacto de la "
    "clase supuesta, sin pintura en la zona de los pernos.":
        "Bolts pretensioned (Table J3.1) with an approved method and faying surfaces of the "
        "assumed class, without paint in the bolt zone.",
    "Pernos ajustados al contacto firme (snug-tight) como mínimo; con cargas que invierten "
    "de signo o vibración, pretensados.":
        "Bolts at least snug-tight; with load reversal or vibration, pretensioned.",
    # scope and limitations
    "Empalme por pernos de angulares sencillos o dobles con placas o angular de empalme en "
    "una o las dos alas; sin soldaduras.":
        "Bolted splice of single or double angles with splice plates or angle on one or both "
        "legs; no welds.",
    "La fuerza de cada ala sale de la distribución elástica de la sección del angular (N, "
    "flexión en los dos ejes con el producto de inercia); el cortante V se reparte entre "
    "las alas paralelas a él. Las cargas son las de la junta, no las de la barra.":
        "The force of each leg comes from the elastic distribution over the angle section "
        "(N, bending about both axes with the product of inertia); the shear V is split "
        "between the legs parallel to it. The loads are those at the joint, not those of "
        "the member.",
    "La barra completa (pandeo, esbeltez) no se verifica: va en el análisis global. La "
    "tracción del angular usa U de la Tabla D3.1 y el bloque de cortante de §J4.3.":
        "The whole member (buckling, slenderness) is not checked: it belongs to the global "
        "analysis. The tension of the angle uses U of Table D3.1 and the block shear of "
        "§J4.3.",
    "Las placas comprimidas se verifican con §J4.4 (K = 0.65 entre las filas de pernos más "
    "cercanas a la junta); la placa de un solo lado, con la interacción de §H1 por la "
    "excentricidad.":
        "Plates in compression are checked with §J4.4 (K = 0.65 between the bolt rows "
        "closest to the joint); the one-sided plate, with the interaction of §H1 for the "
        "eccentricity.",
    "Rellenos según §J5.2; sin requisitos sísmicos (AISC 341).":
        "Fillers per §J5.2; no seismic requirements (AISC 341).",
    "Modelo CalculiX: ángulos y elementos de empalme con un hexaedro en el espesor, sin "
    "redondeo del talón ni rellenos; los pernos son cubos con la ley de la Parte 7 entre "
    "los agujeros, sin holgura ni pretensión, y las chapas se mantienen juntas con resortes "
    "rígidos en cada perno (sin contacto entre ellas). El desgarro y el bloque de cortante "
    "se verifican solo en el diseño analítico.":
        "CalculiX model: angles and splice elements with one hexahedron through the "
        "thickness, without heel rounding or fillers; the bolts are cubes with the Part 7 "
        "law between the holes, without clearance or pretension, and the plates are held "
        "together with rigid springs at each bolt (no contact between them). Tearout and "
        "block shear are checked only in the analytic design.",
    # force-elongation curve
    "Fuerza alcanzada N_u ({limit})": "Force reached N_u ({limit})",
    "Fuerza máxima de la curva": "Largest force of the curve",
    "Fluencia del miembro más débil P_y = F_y A_g": "Yielding of the weaker member "
                                                    "P_y = F_y A_g",
    "Alargamiento con la rotura del primer perno": "Elongation at the first bolt rupture",
    "Rigidez inicial K_i (secante a P_y/3)": "Initial stiffness K_i (secant at P_y/3)",
    "K_i · L / EA (L entre las secciones de medida; 1 = miembro sin cortar)":
        "K_i · L / EA (L between the measuring sections; 1 = uncut member)",
    "Alargamiento del empalme bajo tracción pura, con los pernos a su resistencia nominal "
    "R_ult (el comportamiento del empalme, no su resistencia de diseño). Se mide entre dos "
    "secciones a un cuarto de ala más allá de las placas; incluye el alargamiento elástico "
    "de los ángulos en ese tramo. Da el resorte axial del empalme para el modelo de la "
    "estructura.":
        "Elongation of the splice under pure tension, with the bolts at their nominal "
        "strength R_ult (the behaviour of the splice, not its design strength). It is "
        "measured between two sections a quarter of a leg beyond the plates; it includes the "
        "elastic elongation of the angles in that length. It gives the axial spring of the "
        "splice for the structural model.",
    "La curva se detuvo antes del alargamiento previsto: el último punto es el último "
    "incremento resuelto.":
        "The curve stopped before the expected elongation: the last point is the last solved "
        "increment.",
    "fluencia del miembro": "yielding of the member",
}

# -- through-bolts across a concrete wall or column ------------------------------------
_THROUGH_BOLT: dict[str, str] = {
    "muro": "wall",
    " + viga opuesta": " + opposite beam",
    "viga 1": "beam 1",
    "viga 2": "beam 2",
    "placa posterior": "back plate",
    "placa de la viga 2": "plate of beam 2",
    "Cálculo analítico y modelo de elementos finitos (CalculiX) de las combinaciones "
    "resueltas ({n} de {total}). Las verificaciones del concreto son de resistencia (LRFD).":
        "Analytic design and finite element model (CalculiX) of the solved combinations ({n} "
        "of {total}). The concrete checks are strength checks (LRFD).",
    "Cálculo analítico (sin modelo de elementos finitos: resuelva con CalculiX para "
    "agregarlo). Las verificaciones del concreto son de resistencia (LRFD).":
        "Analytic design (no finite element model: solve with CalculiX to add it). The "
        "concrete checks are strength checks (LRFD).",
    "Modelo CalculiX, {side}": "CalculiX model, {side}",
    "{layout}, {width} × {t}, {grade}; pernos {bolt_grade} de {d} ({n} en total), gramil "
    "{gage}":
        "{layout}, {width} × {t}, {grade}; {bolt_grade} {d} bolts ({n} in total), gage "
        "{gage}",
    "; viga 2: V2 = {V} kN, M2 = {M} kN·m": "; beam 2: V2 = {V} kN, M2 = {M} kN·m",
    "Viga 1: V = {V} kN, M = {M} kN·m, P = {P} kN": "Beam 1: V = {V} kN, M = {M} kN·m, "
                                                    "P = {P} kN",
    "Compresión de la {plate} sobre la cara opuesta":
        "Compression of the {plate} on the opposite face",
    "Presión de contacto máxima de la {plate}": "Largest contact pressure of the {plate}",
    "von Mises máximo en la {plate}": "Largest von Mises in the {plate}",
    "Deformación plástica de la {plate} (media por elemento)":
        "Plastic strain of the {plate} (element mean)",
    "Corrida, {width} × {t}, alto {h} mm, {grade}": "Continuous, {width} × {t}, {h} mm high, "
                                                    "{grade}",
    "{beam}, {grade}, con la misma placa de extremo y los mismos pernos":
        "{beam}, {grade}, with the same end plate and the same bolts",
    "Nuevo, espesor {t}, f'c = {fc}, recubrimiento {cover}; vertical Ø{vd} @ {vs} y "
    "horizontal Ø{hd} @ {hs} en cada cara":
        "New, thickness {t}, f'c = {fc}, cover {cover}; vertical Ø{vd} @ {vs} and horizontal "
        "Ø{hd} @ {hs} on each face",
    "; con estribos que cruzan el espesor": "; with ties across the thickness",
    "Grout en {length} de cada camisa, holgura {gap}": "Grout over {length} of each sleeve, "
                                                       "clearance {gap}",
    "Fricción, μ = {mu}": "Friction, μ = {mu}",
    "Combinación {name}": "Combination {name}",
    "Modelo analítico de la viga 1: tracción en los pernos T = {T} kN, compresión sobre el "
    "concreto C = {C} kN (par de fuerzas en las alas).":
        "Analytic model of beam 1: bolt tension T = {T} kN, compression on the concrete "
        "C = {C} kN (force couple at the flanges).",
    "Placa de extremo sobre la cara del concreto con contacto y pernos sin adherencia como "
    "resortes de tracción.":
        "End plate on the concrete face with contact and unbonded bolts as tension springs.",
    "{name}: viga con placa de extremo y pernos pasantes":
        "{name}: beam with end plate and through-bolts",
    "La placa posterior es flexible y se apoya en la cara opuesta con contacto; el muro se "
    "apoya arriba y abajo.":
        "The back plate is flexible and bears on the opposite face with contact; the wall is "
        "supported at the top and bottom.",
    "La viga opuesta está en el mismo modelo, con su placa de extremo en la cara opuesta y "
    "sus cargas aplicadas a la vez; el muro se apoya arriba y abajo.":
        "The opposite beam is in the same model, with its end plate on the opposite face and "
        "its loads applied at the same time; the wall is supported at the top and bottom.",
    "La cara opuesta del concreto está fija (placa posterior rígida).":
        "The opposite face of the concrete is fixed (rigid back plate).",
    "Compresión de la placa de extremo sobre el concreto": "Compression of the end plate on "
                                                           "the concrete",
    "von Mises máximo en la placa de extremo": "Largest von Mises in the end plate",
    "von Mises máximo en la viga": "Largest von Mises in the beam",
    "Deformación plástica de la placa (media por elemento / pico nodal)":
        "Plastic strain of the plate (element mean / nodal peak)",
    "Fuerzas en los pernos (FEM)": "Bolt forces (FEM)",
    "Compresión de su placa sobre el concreto": "Compression of its plate on the concrete",
    "von Mises máximo en su placa": "Largest von Mises in its plate",
    "Deformación plástica de su placa (media por elemento)": "Plastic strain of its plate "
                                                             "(element mean)",
    "Mismo modelo y misma solución que la viga 1 (las dos vigas cargadas a la vez); los "
    "gráficos están con la viga 1.":
        "Same model and same solution as beam 1 (both beams loaded at the same time); the "
        "plots are with beam 1.",
    "Analítico": "Analytic",
    "Perno": "Bolt",
    "Altura x": "Height x",
    "Casos de carga de servicio en la cara del muro o columna: V positivo hacia abajo, M "
    "positivo con tracción arriba, P positiva en compresión; V2, M2 y P2 son de la viga "
    "opuesta.":
        "Service load cases at the face of the wall or column: V positive downwards, M "
        "positive with tension at the top, P positive in compression; V2, M2 and P2 belong "
        "to the opposite beam.",
    "Requisitos de instalación de los pernos pasantes": "Installation requirements of the "
                                                        "through-bolts",
    "Cambios sugeridos para las verificaciones que no cumplen (un cambio a la vez; vuelva a "
    "resolver después):":
        "Suggested changes for the failing checks (one change at a time; solve again "
        "afterwards):",
    "Modelo CalculiX: placa de extremo y viga de acero elastoplásticas, concreto elástico "
    "con contacto unilateral y fricción, pernos sin adherencia como resortes de solo "
    "tracción entre las dos caras. Las verificaciones del concreto (aplastamiento, "
    "hendimiento, punzonamiento, puntal y tensor) usan las fuerzas indicadas en cada fila y "
    "las fórmulas de ACI 318.":
        "CalculiX model: elastoplastic steel end plate and beam, elastic concrete with "
        "unilateral contact and friction, unbonded bolts as tension-only springs between the "
        "two faces. The concrete checks (bearing, splitting, punching, strut and tie) use the "
        "forces given in each row and the ACI 318 formulas.",
    "La fricción solo puede contar con compresión permanente (ACI 318 §22.9): el ingeniero "
    "juzga cada combinación. En sismo se recomienda grout.":
        "Friction can only count on permanent compression (ACI 318 §22.9): the engineer "
        "judges each combination. Grout is recommended for seismic loads.",
    "Hendimiento con la zona de anclaje de §25.9 por analogía; apoyo del perno en el grout "
    "con ℓ = mín(ℓg, 4d), supuesto del programa.":
        "Splitting with the anchorage zone of §25.9 by analogy; bolt bearing on the grout "
        "with ℓ = min(ℓg, 4d), a program assumption.",
    "El diseño global del muro y el nudo de una columna con vigas a los dos lados quedan "
    "para el análisis global.":
        "The global design of the wall and the joint of a column with beams on both sides "
        "are left to the global analysis.",
    "Fuerzas sobre el concreto": "Forces on the concrete",
    "Puntal y tensor del par de compresiones": "Strut and tie of the compression couple",
    "Camino de cargas: cortante con grout": "Load path: shear with grout",
    "Camino de cargas: cortante por fricción": "Load path: shear by friction",
    "Casos de la conexión opuesta": "Cases of the opposite connection",
    "Separación mínima entre pernos (AISC 360 §J3.4), distancia mínima a los bordes de las "
    "placas (§J3.5, Tabla J3.4) y holgura de las filas a las alas de la viga. No dependen "
    "de las cargas.":
        "Minimum bolt spacing (AISC 360 §J3.4), minimum edge distance of the plates (§J3.5, "
        "Table J3.4) and clearance of the rows to the beam flanges. They do not depend on the "
        "loads.",
    # recommendations
    "Aumente el ancho o la altura de la placa, o reduzca el gramil, para dejar la distancia "
    "al borde de la Tabla J3.4.":
        "Increase the plate width or height, or reduce the gage, to leave the edge distance "
        "of Table J3.4.",
    "Aumente el diámetro o el grado de los pernos, o agregue filas de pernos. Una placa de "
    "extremo más gruesa reduce la acción de palanca que suma tracción a los pernos.":
        "Increase the bolt diameter or grade, or add bolt rows. A thicker end plate reduces "
        "the prying that adds tension to the bolts.",
    "Aumente el diámetro o el grado de los pernos, o agregue pernos: la tracción y el "
    "cortante combinados superan la resistencia del perno.":
        "Increase the bolt diameter or grade, or add bolts: combined tension and shear "
        "exceed the bolt strength.",
    "Aumente el espesor de la placa de extremo, o acerque los pernos a las alas de la viga "
    "(menor gramil y distancia al ala) para reducir la flexión de la placa.":
        "Increase the end plate thickness, or move the bolts closer to the beam flanges "
        "(smaller gage and distance to the flange) to reduce plate bending.",
    "Aumente el espesor de la placa posterior o su ancho; la placa trabaja en flexión entre "
    "los pernos y la zona apoyada en el concreto.":
        "Increase the back plate thickness or width; the plate works in bending between the "
        "bolts and the zone bearing on the concrete.",
    "Aumente la soldadura de la viga a la placa de extremo (filete mayor o penetración "
    "completa en las alas).":
        "Increase the beam-to-end-plate weld (larger fillet or complete joint penetration "
        "in the flanges).",
    "Aumente el área de la placa posterior o la resistencia f'c del concreto: el "
    "aplastamiento bajo la placa posterior supera la capacidad.":
        "Increase the back plate area or the concrete strength f'c: bearing under the back "
        "plate exceeds the capacity.",
    "Aumente el ancho o el alto de la placa de extremo, o la resistencia f'c: la presión de "
    "contacto sobre el concreto supera la capacidad de aplastamiento.":
        "Increase the width or height of the end plate, or the strength f'c: the contact "
        "pressure on the concrete exceeds the bearing capacity.",
    "Aumente el área de apoyo (placa de extremo o placa posterior más grandes) o f'c.":
        "Increase the bearing area (larger end plate or back plate) or f'c.",
    "Coloque refuerzo de hendimiento detrás de la zona cargada (zona de anclaje, ACI 318 "
    "§25.9 por analogía) o amplíe la placa para bajar la fuerza por unidad de área.":
        "Place splitting reinforcement behind the loaded zone (anchorage zone, ACI 318 §25.9 "
        "by analogy) or enlarge the plate to lower the force per unit area.",
    "Aumente el espesor del muro o columna, o f'c, o amplíe la placa posterior para "
    "aumentar el perímetro crítico de punzonamiento.":
        "Increase the wall or column thickness, or f'c, or enlarge the back plate to increase "
        "the critical punching perimeter.",
    "La fricción no alcanza para el cortante: use grout en las camisas (cortante por "
    "aplastamiento del perno) o cuente solo con la compresión permanente que exista.":
        "Friction is not enough for the shear: use grout in the sleeves (shear by bolt "
        "bearing) or count only on the permanent compression that exists.",
    "Aumente la longitud con grout en las camisas o el diámetro de los pernos.":
        "Increase the grouted length of the sleeves or the bolt diameter.",
    "Aumente el refuerzo vertical del muro o columna junto a la conexión (tensor del modelo "
    "de puntal y tensor) y verifique su anclaje más allá de la zona comprimida.":
        "Increase the vertical reinforcement of the wall or column next to the connection "
        "(tie of the strut-and-tie model) and check its anchorage beyond the compression "
        "zone.",
    "Aumente el espesor del muro o columna o f'c: el puntal diagonal entre las zonas "
    "comprimidas de las dos caras no tiene capacidad suficiente.":
        "Increase the wall or column thickness or f'c: the diagonal strut between the "
        "compression zones of the two faces does not have enough capacity.",
    "Aumente el refuerzo de flexión del muro o columna en la zona de la conexión, o su "
    "espesor.":
        "Increase the flexural reinforcement of the wall or column at the connection, or its "
        "thickness.",
    "Revise la placa de extremo y los pernos (espesor, diámetro, grado o disposición) según "
    "la verificación que no cumple.":
        "Review the end plate and bolts (thickness, diameter, grade or layout) according to "
        "the failing check.",
    # installation requirements
    "Camisas sin adherencia: cada perno pasa por una camisa (tubo de PVC o acero) que "
    "atraviesa todo el espesor del muro o columna. Selle los extremos de las camisas antes "
    "de colar para que no entre lechada: el perno debe quedar libre para alargarse en toda "
    "su longitud, como en el modelo (resorte de tracción EA/L entre las dos caras).":
        "Unbonded sleeves: each bolt passes through a sleeve (PVC or steel pipe) across the "
        "full thickness of the wall or column. Seal the sleeve ends before casting so that "
        "no grout gets in: the bolt must be free to elongate over its full length, as in the "
        "model (tension spring EA/L between the two faces).",
    "Coloque las camisas con plantilla, coaxiales y perpendiculares a las caras, en la "
    "posición de los agujeros de las placas. Fíjelas al refuerzo sin cortar ni desplazar "
    "barras; el refuerzo de hendimiento y los tensores verticales van alrededor de ellas.":
        "Place the sleeves with a template, coaxial and perpendicular to the faces, at the "
        "position of the plate holes. Tie them to the reinforcement without cutting or "
        "moving bars; the splitting reinforcement and the vertical ties go around them.",
    "Cara de apoyo: la placa debe apoyarse en toda su superficie. Si la cara del concreto "
    "no es plana, asiente la placa sobre mortero de nivelación sin retracción de "
    "resistencia no menor que f'c, de poco espesor; el modelo supone contacto directo "
    "placa-concreto.":
        "Bearing face: the plate must bear over its whole surface. If the concrete face is "
        "not flat, set the plate on a thin non-shrink levelling mortar with a strength not "
        "less than f'c; the model assumes direct plate-to-concrete contact.",
    "No cargue la conexión ni apriete los pernos hasta que el concreto alcance la "
    "resistencia f'c de diseño.":
        "Do not load the connection or tighten the bolts until the concrete reaches the "
        "design strength f'c.",
    "Apriete las tuercas al contacto firme (snug-tight) en ambas caras, con arandelas "
    "endurecidas. El análisis no cuenta con pretensión de los pernos: no la use para "
    "resistir el cortante por fricción.":
        "Tighten the nuts snug-tight on both faces, with hardened washers. The analysis does "
        "not count on bolt pretension: do not use it to resist shear by friction.",
    "Longitud del perno: tuerca completa en cada extremo y al menos dos hilos fuera de ella; "
    "use la tuerca y el grado de perno indicados en los datos.":
        "Bolt length: a full nut at each end and at least two threads beyond it; use the nut "
        "and bolt grade given in the data.",
    "Cortante con grout: inyecte grout sin retracción en la longitud indicada de cada "
    "camisa desde la cara cargada, sin aire atrapado, y deje el resto de la camisa sin "
    "adherencia. Coloque el grout con las tuercas al contacto, antes de cargar.":
        "Shear with grout: inject non-shrink grout over the given length of each sleeve from "
        "the loaded face, without trapped air, and leave the rest of the sleeve unbonded. "
        "Place the grout with the nuts snug, before loading.",
    "Cortante por fricción: las camisas quedan vacías (sin grout). La fricción solo cuenta "
    "con la compresión permanente sobre el concreto (ACI 318 §22.9): no use este esquema si "
    "la compresión puede desaparecer (sismo, inversión de momento).":
        "Shear by friction: the sleeves stay empty (no grout). Friction only counts on the "
        "permanent compression on the concrete (ACI 318 §22.9): do not use this scheme if "
        "the compression can disappear (seismic, moment reversal).",
    "Placa posterior corrida: debe quedar asentada en la cara opuesta en toda su superficie "
    "(mortero de nivelación si hace falta) y con los agujeros alineados con las camisas; es "
    "continua en todo su alto, como en el modelo.":
        "Continuous back plate: it must sit on the opposite face over its whole surface "
        "(levelling mortar if needed) with the holes lined up with the sleeves; it is "
        "continuous over its full height, as in the model.",
    "Viga opuesta: los mismos pernos sujetan las dos placas de extremo. Monte y asiente las "
    "dos placas antes de apretar las tuercas, y apriete en ambas caras de forma alternada "
    "para no desplazar las placas.":
        "Opposite beam: the same bolts hold both end plates. Erect and seat both plates "
        "before tightening the nuts, and tighten alternately on both faces so as not to "
        "shift the plates.",
}

# -- truss-to-column support -----------------------------------------------------------
_TRUSS: dict[str, str] = {
    'FEM: perno más traccionado, con palanca y cortante (J3.7)':
        'FEM: most tensioned bolt, with prying and shear (J3.7)',
    'FEM: soldadura del atiezador a la pared de la HSS':
        'FEM: stiffener weld to the HSS wall',
    'FEM: soldadura del atiezador a la placa de columna':
        'FEM: stiffener weld to the column plate',
    'FEM: deformación plástica de la pared de la HSS':
        'FEM: plastic strain of the HSS wall',
    'FEM: deformación plástica de la placa de columna':
        'FEM: plastic strain of the column plate',
    'FEM: deformación plástica de la placa de armadura':
        'FEM: plastic strain of the truss plate',
    "Resultante en el centro de los pernos: N = {N} kN (tracción positiva), V = {V} kN, "
    "H = {H} kN, M = {M} kN·m, M fuera del plano = {M_out} kN·m, T = {T} kN·m.":
        "Resultant at the center of the bolts: N = {N} kN (tension positive), V = {V} kN, "
        "H = {H} kN, M = {M} kN·m, out-of-plane M = {M_out} kN·m, T = {T} kN·m.",
    "{column}, {n} pernos de {d}; ": "{column}, {n} {d} bolts; ",
    "{width} × {t}, {grade}; {top} sobre y {bottom} bajo el centro de los pernos; pernos a "
    "{c} de la soldadura de las barras":
        "{width} × {t}, {grade}; {top} above and {bottom} below the center of the bolts; "
        "bolts {c} from the weld of the members",
    "{column}, {grade} (t de diseño {t} mm)": "{column}, {grade} (design t {t} mm)",
    "{width} × {t}, {grade}; {top} sobre y {bottom} bajo el centro de los pernos; soldada a "
    "las esquinas de la HSS con ranura acampanada de {length} mm por lado ({process})":
        "{width} × {t}, {grade}; {top} above and {bottom} below the center of the bolts; "
        "welded to the HSS corners with a flare groove {length} mm long per side ({process})",
    "{rows} filas × {columns} columnas, paso {pitch}, gramil {gage}; {grade} de {d}, "
    "{threads}":
        "{rows} rows × {columns} columns, pitch {pitch}, gage {gage}; {grade} {d}, {threads}",
    "{section}, {grade}; {angle}° sobre la horizontal, punto de trabajo a z = {z} mm, x = "
    "{x} mm; filete {size}, {length} mm en total; U = {U}":
        "{section}, {grade}; {angle}° above the horizontal, work point at z = {z} mm, x = "
        "{x} mm; fillet {size}, {length} mm in total; U = {U}",
    "{column}, {grade}: ala {bf} × {tf} mm, alma {tw} mm, k = {k} mm":
        "{column}, {grade}: flange {bf} × {tf} mm, web {tw} mm, k = {k} mm",
    "; de deslizamiento crítico": "; slip-critical",
    "triangulares de {t} entre las filas de pernos: {plate} mm sobre la placa y {wall} mm "
    "sobre la pared de la HSS; filete {size} a los dos lados":
        "triangular, {t}, between the bolt rows: {plate} mm on the plate and {wall} mm on "
        "the HSS wall; {size} fillet on both sides",
    "{name}: apoyo de armadura {where}": "{name}: truss support {where}",
    "AISC 360-22 (Capítulos J y K) y Manual AISC 16.ª ed. (Partes 7, 9 y 13)":
        "AISC 360-22 (Chapters J and K) and AISC Manual 16th ed. (Parts 7, 9 and 13)",
    "; termina en la unión": "; ends at the joint",
    "apernado al ala de una columna W": "bolted to the flange of a W column",
    "en columna HSS con placas pernadas": "on an HSS column with bolted plates",
    "No: la placa de armadura se aperna al ala de la W":
        "No: the truss plate is bolted to the flange of the W",
    "No (la placa trabaja como T de la Parte 9)": "No (the plate works as a Part 9 tee)",
    "Fuerzas del extremo de cada barra en sus ejes: N axial (tracción positiva), Vy y Mz "
    "fuera del plano de la armadura, Vz y My en su plano, Mx torsión. CS cuerda superior, "
    "CI cuerda inferior, D diagonal, MO montante; Pc y Mc son la axial (tracción positiva) "
    "y el momento de la columna en el nudo. Solo se muestran las fuerzas que no son "
    "nulas.":
        "Forces at the end of each member in its axes: N axial (tension positive), Vy and Mz "
        "out of the truss plane, Vz and My in its plane, Mx torsion. CS top chord, CI bottom "
        "chord, D diagonal, MO vertical; Pc and Mc are the axial force (tension positive) "
        "and the moment of the column at the joint. Only nonzero forces are shown.",
    "Perno más traccionado (con efecto palanca)": "Bolt with most tension (with prying)",
    "Perno con más cortante": "Bolt with most shear",
    "Separación máxima entre las placas": "Largest gap between the plates",
    "Deformación plástica máxima de la placa de armadura": "Largest plastic strain of the "
                                                           "truss plate",
    "Atiezador más cargado: fuerza en la soldadura a la pared":
        "Most loaded stiffener: force in the weld to the wall",
    "Soldadura de esquina más cargada (placa a la HSS)": "Most loaded corner weld (plate to "
                                                         "HSS)",
    "Deformación plástica máxima de la columna W (ala y alma, zona de la conexión)":
        "Largest plastic strain of the W column (flange and web, connection zone)",
    "Deformación plástica máxima de la pared de la HSS (zona de la conexión)":
        "Largest plastic strain of the HSS wall (connection zone)",
    "Deformación plástica máxima de la placa de columna": "Largest plastic strain of the "
                                                          "column plate",
    "Separación mínima y máxima entre pernos (§J3.4, §J3.6) y distancias a los bordes de "
    "las dos placas (§J3.5, Tabla J3.4). No dependen de las cargas: un perno fuera de estos "
    "límites es un error de la disposición.":
        "Minimum and maximum bolt spacing (§J3.4, §J3.6) and edge distances of both plates "
        "(§J3.5, Table J3.4). They do not depend on the loads: a bolt outside these limits "
        "is a layout error.",
    # recommendations
    "La pared de la HSS cede bajo los atiezadores: alargue el lado del atiezador sobre la "
    "pared, use una columna de pared más gruesa o agregue una placa de refuerzo en la cara "
    "lateral de la HSS.":
        "The HSS wall yields under the stiffeners: lengthen the stiffener leg on the wall, "
        "use a column with a thicker wall or add a reinforcing plate on the side face of the "
        "HSS.",
    "Aumente el filete o el lado del atiezador sobre la pared de la HSS.":
        "Increase the fillet or the stiffener leg on the HSS wall.",
    "Aumente el filete o el lado del atiezador sobre la placa de columna.":
        "Increase the fillet or the stiffener leg on the column plate.",
    "Use un atiezador más grueso o más largo sobre la pared.":
        "Use a thicker stiffener or a longer one on the wall.",
    "Las paredes laterales de la HSS no toman la fuerza: alargue la placa de columna, use "
    "una HSS de pared más gruesa o agregue placas de refuerzo en las paredes laterales.":
        "The side walls of the HSS do not take the force: lengthen the column plate, use an "
        "HSS with a thicker wall or add reinforcing plates on the side walls.",
    "Aumente la garganta de la ranura acampanada (proceso GMAW) o alargue la placa de "
    "columna.":
        "Increase the flare groove throat (GMAW process) or lengthen the column plate.",
    "Aumente el espesor de la placa de columna o acerque los atiezadores (menos paso entre "
    "filas).":
        "Increase the column plate thickness or bring the stiffeners closer (smaller pitch "
        "between rows).",
    "Aumente el espesor de la placa de armadura o acerque los pernos a la soldadura de las "
    "barras.":
        "Increase the truss plate thickness or move the bolts closer to the weld of the "
        "members.",
    "Aumente el espesor de la placa de columna para reducir la acción de palanca.":
        "Increase the column plate thickness to reduce prying.",
    "Aumente el espesor de la placa de armadura para reducir la acción de palanca.":
        "Increase the truss plate thickness to reduce prying.",
    "Use pernos de mayor diámetro o grado, o más filas de pernos.":
        "Use larger or higher grade bolts, or more bolt rows.",
    "Use pernos de mayor diámetro o grado, o más pernos.":
        "Use larger or higher grade bolts, or more bolts.",
    "Aumente el espesor de la placa de columna.": "Increase the column plate thickness.",
    "Aumente el espesor de la placa de armadura.": "Increase the truss plate thickness.",
    "Aumente la distancia al borde o el espesor de la placa.":
        "Increase the edge distance or the plate thickness.",
    "El alma de la W cede bajo la compresión de la placa: agregue atiezadores de "
    "continuidad o una placa de refuerzo del alma, o use una W de alma más gruesa.":
        "The W web yields under the compression of the plate: add continuity plates or a "
        "web doubler plate, or use a W with a thicker web.",
    "El alma de la W se aplasta: agregue atiezadores de continuidad o use una W de alma más "
    "gruesa.":
        "The W web cripples: add continuity plates or use a W with a thicker web.",
    "El alma de la W cede bajo la tracción de los pernos: agregue atiezadores de "
    "continuidad o reparta los pernos en más filas.":
        "The W web yields under the bolt tension: add continuity plates or spread the bolts "
        "over more rows.",
    "El ala de la columna es delgada para el aplastamiento: use una W de ala más gruesa o "
    "pernos mayores.":
        "The column flange is thin for bearing: use a W with a thicker flange or larger "
        "bolts.",
    "Aumente la distancia al borde del ala o use una W de ala más gruesa.":
        "Increase the edge distance on the flange or use a W with a thicker flange.",
    "Aumente el ala de la columna (otra W) o agregue placas de respaldo; reduzca el gramil "
    "para bajar la palanca.":
        "Increase the column flange (another W) or add backing plates; reduce the gage to "
        "lower prying.",
    "Alargue las soldaduras de la barra o aumente el filete.":
        "Lengthen the welds of the member or increase the fillet.",
    "La barra no alcanza: use un perfil mayor.": "The member is not enough: use a larger "
                                                 "shape.",
    "Suelde todos los elementos de la barra (U = 1) o use un perfil mayor.":
        "Weld all the elements of the member (U = 1) or use a larger shape.",
    "El perno más traccionado del modelo CalculiX (con la acción de palanca) no alcanza: "
    "aumente el espesor de las placas, ponga un atiezador junto a la fila más cargada o use "
    "pernos mayores.":
        "The bolt with most tension in the CalculiX model (with prying) is not enough: "
        "increase the plate thickness, place a stiffener next to the most loaded row or use "
        "larger bolts.",
    "La pared de la HSS se deforma plásticamente en el modelo: alargue el atiezador sobre "
    "la pared, use una HSS de pared más gruesa o agregue una placa de refuerzo.":
        "The HSS wall deforms plastically in the model: lengthen the stiffener on the wall, "
        "use an HSS with a thicker wall or add a reinforcing plate.",
    "Aumente el espesor de la placa de columna o acerque los atiezadores.":
        "Increase the column plate thickness or bring the stiffeners closer.",
    "Use atiezadores más gruesos o más largos.": "Use thicker or longer stiffeners.",
    "El modelo no llegó a toda la carga: la conexión no la resiste; refuércela según las "
    "verificaciones que no cumplen.":
        "The model did not reach the full load: the connection does not resist it; "
        "strengthen it according to the failing checks.",
    # installation requirements
    "Placa de armadura apoyada directamente sobre el ala de la columna W, con los agujeros "
    "del ala en la disposición de los datos (gramil dentro del ala, a distancia del alma "
    "para la llave).":
        "Truss plate bearing directly on the flange of the W column, with the flange holes in "
        "the layout of the data (gage within the flange, clear of the web for the wrench).",
    "Placa de columna soldada en taller a las esquinas de la HSS con ranura acampanada en "
    "todo su largo, del proceso de los datos (la garganta efectiva depende de él, Tabla "
    "J2.2).":
        "Column plate shop-welded to the HSS corners with a flare groove over its full "
        "length, with the process of the data (the effective throat depends on it, Table "
        "J2.2).",
    "Barras de la armadura soldadas a su placa con el filete y la longitud de los datos, "
    "con los ejes de las barras en los puntos de trabajo del modelo.":
        "Truss members welded to their plate with the fillet and length of the data, with "
        "the member axes at the work points of the model.",
    "La placa y la cara de apoyo planas y en contacto en toda la zona comprimida; pernos en "
    "agujeros estándar.":
        "The plate and the bearing face flat and in contact over the whole compression zone; "
        "bolts in standard holes.",
    "Atiezadores triangulares entre las filas de pernos, soldados a la placa de columna y a "
    "la pared lateral de la HSS a los dos lados, con los lados y el filete de los datos; no "
    "los suelde a la cara de la HSS bajo la placa.":
        "Triangular stiffeners between the bolt rows, welded to the column plate and to the "
        "side wall of the HSS on both sides, with the legs and fillet of the data; do not "
        "weld them to the HSS face under the plate.",
    "Pernos ajustados al contacto firme (snug-tight) como mínimo; con cargas que invierten "
    "de signo (viento), pretensados.":
        "Bolts at least snug-tight; with load reversal (wind), pretensioned.",
    # scope and limitations
    "Columna HSS rectangular con la placa sobre una cara (la columna W es el otro tipo de "
    "apoyo).":
        "Rectangular HSS column with the plate on one face (the W column is the other "
        "support type).",
    "La columna completa no se verifica como barra: su axial y su momento solo corrigen Q_f "
    "(§K1.3). Verifíquela en el análisis global.":
        "The whole column is not checked as a member: its axial force and moment only "
        "correct Q_f (§K1.3). Check it in the global analysis.",
    "La plastificación de la pared de la HSS bajo los atiezadores es un análisis racional "
    "(§J3.13) con la línea de fluencia de la Ec. K2-13 de AISC 360-10; el panel de placa "
    "entre atiezadores, un mecanismo de líneas de fluencia. Ninguno tiene un ejemplo "
    "publicado: el modelo CalculiX los contrasta (deformación plástica de la pared, de los "
    "atiezadores y de las placas).":
        "The plastification of the HSS wall under the stiffeners is a rational analysis "
        "(§J3.13) with the yield line of Eq. K2-13 of AISC 360-10; the plate panel between "
        "stiffeners, a yield-line mechanism. Neither has a published example: the CalculiX "
        "model checks them (plastic strain of the wall, the stiffeners and the plates).",
    "Modelo CalculiX: las barras son cuerpos rígidos sobre su huella en la placa de "
    "armadura, los pernos resortes (tracción E·A/L, cortante de la ley de la Parte 7 en su "
    "rigidez inicial) sin pretensión, y la columna es elástica a más de B/4 de las placas, "
    "con el extremo inferior empotrado y el superior guiado; el momento M_c de la columna "
    "no se aplica en el modelo.":
        "CalculiX model: the members are rigid bodies on their footprint on the truss plate, "
        "the bolts springs (tension E·A/L, shear from the Part 7 law at its initial "
        "stiffness) without pretension, and the column is elastic beyond B/4 from the "
        "plates, with the bottom end fixed and the top guided; the column moment M_c is not "
        "applied in the model.",
    "Las barras se verifican solo en la zona de la conexión (soldadura y tracción del "
    "extremo); el pandeo y la resistencia de las barras van en el análisis global.":
        "The members are checked only at the connection (weld and tension at the end); "
        "buckling and strength of the members belong to the global analysis.",
    "Sin bloque de cortante de la placa de armadura alrededor de las soldaduras de las "
    "barras ni requisitos sísmicos (AISC 341).":
        "No block shear of the truss plate around the member welds and no seismic "
        "requirements (AISC 341).",
    "Las fuerzas de las barras se dan en sus ejes, en los puntos de trabajo del modelo; el "
    "programa las suma en el centro de los pernos.":
        "The member forces are given in their axes, at the work points of the model; the "
        "program adds them up at the center of the bolts.",
    "Columna W con la placa de armadura pernada a su ala, sin placa de columna ni "
    "atiezadores. El ala se verifica como placa (aplastamiento, desgarro, palanca y panel) "
    "y el alma con la fluencia local y el aplastamiento (§J10.2, §J10.3) frente a la fuerza "
    "de compresión y de tracción de las filas de pernos.":
        "W column with the truss plate bolted to its flange, without column plate or "
        "stiffeners. The flange is checked as a plate (bearing, tearout, prying and panel) "
        "and the web for local yielding and crippling (§J10.2, §J10.3) under the compression "
        "and tension force of the bolt rows.",
    "La columna completa no se verifica como barra; verifíquela en el análisis global. Sin "
    "atiezadores de continuidad ni placas de refuerzo del alma: si el alma no cumple, "
    "agréguelos y revíselos aparte.":
        "The whole column is not checked as a member; check it in the global analysis. No "
        "continuity plates or web doubler plates: if the web fails, add them and check them "
        "separately.",
    "Modelo CalculiX: alas y alma de la W con un hexaedro en el espesor, la placa de "
    "armadura en contacto con el ala, los pernos resortes (tracción E·A/L, cortante de la "
    "ley de la Parte 7 en su rigidez inicial) sin pretensión, y la columna elástica a más "
    "de un cuarto de su peralte de la placa, con el extremo inferior empotrado y el "
    "superior guiado; el momento M_c de la columna no se aplica.":
        "CalculiX model: W flanges and web with one hexahedron through the thickness, the "
        "truss plate in contact with the flange, the bolts springs (tension E·A/L, shear "
        "from the Part 7 law at its initial stiffness) without pretension, and the column "
        "elastic beyond a quarter of its depth from the plate, with the bottom end fixed and "
        "the top guided; the column moment M_c is not applied.",
    # moment-rotation curve
    "Factor de carga alcanzado λ_u ({limit})": "Load factor reached λ_u ({limit})",
    "Las fuerzas de la combinación crecen en proporción hasta {factor} veces; el giro es el "
    "de la placa de armadura respecto de la columna entre las filas extremas de pernos (sin "
    "la flexión de la columna). Los pernos siguen su ley lineal: su rotura se marca donde "
    "el más traccionado llega a F_nt A_b. K_s es el resorte de giro del apoyo para el "
    "modelo de la armadura.":
        "The forces of the combination grow in proportion up to {factor} times; the "
        "rotation is that of the truss plate relative to the column between the outer bolt "
        "rows (without column bending). The bolts follow their linear law: their rupture is "
        "marked where the one with most tension reaches F_nt A_b. K_s is the rotational "
        "spring of the support for the truss model.",
    "Momento de la combinación en el centro de los pernos M":
        "Moment of the combination at the center of the bolts M",
    "Giro con la combinación θ": "Rotation under the combination θ",
    "Rigidez secante K_s = M/θ (resorte del apoyo en el modelo global)":
        "Secant stiffness K_s = M/θ (spring of the support in the global model)",
    "Rigidez inicial K_i": "Initial stiffness K_i",
    "Rotura del primer perno a tracción (F_nt A_b)": "First bolt tension rupture (F_nt A_b)",
    "La curva se detuvo antes del factor previsto: el último punto es el último incremento "
    "resuelto.":
        "The curve stopped before the expected factor: the last point is the last solved "
        "increment.",
    "fluencia de la unión: el modelo no avanzó más":
        "yielding of the joint: the model did not advance further",
}

# -- words of the trace expressions --------------------------------------------------
_EXPRESSIONS: dict[str, str] = {
    'FEM: cortante del perno':
        'FEM: bolt shear',
    'FEM: tracción del perno (con palanca)':
        'FEM: bolt tension (with prying)',
    'FEM: tracción en la soldadura del ala':
        'FEM: tension in the flange weld',
    'FEM, más allá de ':
        'FEM, beyond ',
    'ángulo diedro agudo':
        'acute dihedral angle',
    ' combinación, limitada a ':
        ' combination, limited to ',
    "Arriostres y cartelas (AISC 360-22, Manual 16.ª ed. Parte 13)":
        "Braces and gussets (AISC 360-22, Manual 16th ed. Part 13)",
    "Fuerzas de las cartelas por el método de fuerzas uniformes; la fuerza de cada arriostre "
    "también está sumada a las cargas de la placa base de esta combinación.":
        "Gusset forces by the uniform force method; the force of each brace is also added to the "
        "loads of the base plate in this combination.",
    'del arriostre a la placa base, sobre el anclaje':
        'from the brace to the base plate, over the anchor',
    '(placas de refuerzo)':
        '(reinforcing plates)',
    'AISC 360-22 E3 con ':
        'AISC 360-22 E3 with ',
    '(AISC 360-22 D3, ':
        '(AISC 360-22 D3, ',
    ' con las placas)':
        ' with the plates)',
    'acero de las placas':
        'plate steel',
    'acero del arriostre':
        'brace steel',
    'línea de restricción, desde el punto de trabajo':
        'restraint line, from the work point',
    'soldadura PJP':
        'PJP weld',
    'soldadura PJP del ala':
        'flange PJP weld',
    'tracción de la PJP en la combinación sísmica':
        'PJP tension in the seismic combination',
    'tracción del ala en la combinación sísmica':
        'flange tension in the seismic combination',
    'ala saliente':
        'outstanding leg',
    'borde de la cartela desde el eje de la columna':
        'gusset edge from the column axis',
    'borde de la placa menos el filete':
        'plate edge minus the fillet',
    'del extremo del arriostre a la sección reducida':
        'from the brace end to the reduced section',
    'dentro de la cartela':
        'inside the gusset',
    'eje del anclaje más cercano al plano de la cartela':
        'axis of the nearest anchor to the gusset plane',
    'esquinas de la unión fuera de la cartela':
        'joint corners outside the gusset',
    'largo de la soldadura':
        'weld length',
    'punta del arriostre a la columna':
        'brace tip to the column',
    'punta del arriostre a la placa':
        'brace tip to the plate',
    'menor distancia del eje al borde de ':
        'smallest distance from the bolt axis to ',
    'menor distancia entre ejes de ':
        'smallest distance between the axes of ',
    'pernos':
        'bolts',
    'anclajes':
        'anchors',
    'la placa de extremo':
        'the end plate',
    'la placa posterior':
        'the back plate',
    'el ala de la columna (puntas)':
        'the column flange (tips)',
    'las placas de extremo':
        'the end plates',
    'los bordes superior e inferior de las placas':
        'the top and bottom edges of the plates',
    'el borde de las placas en el apoyo':
        'the edge of the plates at the support',
    'los bordes superior e inferior de la placa':
        'the top and bottom edges of the plate',
    'el extremo de la placa (menos C_2 de la ranura, Tabla J3.5)':
        'the end of the plate (minus C_2 of the slot, Table J3.5)',
    'el extremo del alma de la viga, con 1/4 in de tolerancia de largo (menos C_2 de la ranura, '
    'Tabla J3.5)':
        'the end of the beam web, with 1/4 in length tolerance (minus C_2 of the slot, Table J3.5)',
    'el extremo de la placa':
        'the end of the plate',
    'el extremo del alma de la viga, con 1/4 in de tolerancia de largo':
        'the end of the beam web, with 1/4 in length tolerance',
    'los bordes superior e inferior de los ángulos':
        'the top and bottom edges of the angles',
    'el borde del ala de los ángulos en la viga':
        'the edge of the angle legs on the beam',
    'el borde del ala de los ángulos en el apoyo':
        'the edge of the angle legs on the support',
    'los bordes laterales de la placa':
        'the side edges of the plate',
    'el borde inferior del ala vertical del asiento':
        'the bottom edge of the vertical leg of the seat',
    'los extremos del ángulo de asiento':
        'the ends of the seat angle',
    'menor distancia de una fila de pernos a la cara de un ala de la viga':
        'smallest distance from a bolt row to the face of a beam flange',
    'sin límite':
        'no limit',
    'Tabla J3.4':
        'Table J3.4',
    'borde superior de la placa desde el tope de la viga':
        'top edge of the plate from the top of the beam',
    'límite inferior del alma recta':
        'bottom limit of the flat web',
    'ángulo diedro agudo pared-placa':
        'acute wall-to-plate dihedral angle',
    'penetración completa: el espesor de la pared':
        'complete penetration: the wall thickness',
    'garganta de soldadura a tope (CJP o PJP; los filetes no cuentan)':
        'groove weld throat (CJP or PJP; fillets do not count)',
    '4 ft (1.2 m), o la mitad de la altura libre si es menor que 8 ft; con CJP, hasta el alto de '
    'la columna':
        '4 ft (1.2 m), or half the clear height if it is less than 8 ft; with CJP, up to the '
        'column depth',
    '4 ft (1.2 m), o la mitad de la altura libre si es menor que 8 ft':
        '4 ft (1.2 m), or half the clear height if it is less than 8 ft',
    'zona protegida desde la cara de la columna':
        'protected zone from the column face',
    'cara de la columna al empalme':
        'column face to the splice',
    'empalme sobre la conexión viga-columna':
        'splice above the beam-to-column connection',
    'penetración completa: el espesor del ala':
        'complete penetration: the flange thickness',
    'garganta efectiva de la soldadura del ala':
        'effective throat of the flange weld',
}

# -- welded and flange-plated moment connections (interface and report) --------------
_WELDED_MOMENT: dict[str, str] = {
    # picker
    "Momento con alas soldadas (CJP)": "Moment with welded flanges (CJP)",
    "Momento WUF-W (sísmica)": "WUF-W moment (seismic)",
    "Momento con sección reducida (RBS)": "Reduced beam section moment (RBS)",
    "Momento con placas de ala soldadas": "Moment with welded flange plates",
    "Momento con placas de ala apernadas (BFP)": "Moment with bolted flange plates (BFP)",
    "Alas de la viga soldadas a la columna con penetración completa y placa de corte "
    "empernada en el alma, al ala o al alma de la columna. AISC 360-22 y Manual 16.ª ed. "
    "Parte 12 (ejemplo II.B-3).":
        "Beam flanges welded to the column with complete joint penetration and a shear "
        "plate bolted to the web, to the column flange or web. AISC 360-22 and 16th ed. "
        "Manual Part 12 (Example II.B-3).",
    "Ala sin refuerzo soldada y alma soldada: alas y alma con penetración completa y placa "
    "soldada. Conexión precalificada AISC 358-22 cap. 8 para pórticos especiales e "
    "intermedios.":
        "Welded unreinforced flange, welded web: flanges and web with complete joint "
        "penetration and a welded plate. AISC 358-22 Ch. 8 prequalified connection for "
        "special and intermediate moment frames.",
    "Alas soldadas con penetración completa y alas de la viga recortadas en arco. Conexión "
    "precalificada AISC 358-22 cap. 5 para pórticos especiales e intermedios.":
        "Complete-joint-penetration welded flanges and beam flanges cut in an arc. AISC "
        "358-22 Ch. 5 prequalified connection for special and intermediate moment frames.",
    "Placas de ala soldadas con filetes a la viga y a la columna, y placa de corte en el "
    "alma. AISC 360-22 y Manual 16.ª ed. Partes 9 y 12 (ejemplo II.B-2).":
        "Flange plates fillet-welded to the beam and to the column, and a shear plate on "
        "the web. AISC 360-22 and 16th ed. Manual Parts 9 and 12 (Example II.B-2).",
    "Placas de ala soldadas a la columna y apernadas a la viga. Manual 16.ª ed. Parte 12 "
    "(ejemplo II.B-1) y, sísmica, AISC 358-22 cap. 7.":
        "Flange plates welded to the column and bolted to the beam. 16th ed. Manual Part "
        "12 (Example II.B-1) and, seismic, AISC 358-22 Ch. 7.",
    # pages, fields and notes
    "Placa del alma": "Web plate",
    "Alas y placas de ala": "Flanges and flange plates",
    "Agujero de acceso": "Access hole",
    "Momento soldado": "Welded moment",
    "Configuraciones de momento soldado": "Welded moment configurations",
    "Placas de ala": "Flange plates",
    "Diseño sísmico de las conexiones soldadas": "Seismic design of the welded connections",
    "Cara de la columna": "Column face",
    "Ala (eje fuerte)": "Flange (strong axis)",
    "Alma (eje débil, Guía de Diseño 13)": "Web (weak axis, Design Guide 13)",
    "Solo conexiones soldadas o con placas de ala; al alma no hay zona de panel ni placas "
    "de continuidad":
        "Welded or flange-plated connections only; at the web there is no panel zone and "
        "no continuity plates",
    "Extensión de las placas más allá de las puntas del ala":
        "Plate extension past the flange tips",
    "Viga al alma de la columna (mínimo 3/4 in)": "Beam to the column web (3/4 in minimum)",
    "0: la columna termina al ras de la placa (soldadas: sobre el ala superior de la viga)":
        "0: the column ends flush with the plate (welded: at the beam top flange)",
    "Largo (alto)": "Length (height)",
    "Pernos (una línea vertical)": "Bolts (one vertical line)",
    "Número de pernos": "Number of bolts",
    "Separación entre pernos": "Bolt spacing",
    "Distancia vertical al borde (perno inferior)": "Vertical edge distance (bottom bolt)",
    "Filete a la columna (cada lado)": "Fillet to the column (each side)",
    "Acero de las placas de ala": "Flange plate steel",
    "Placa superior: ancho": "Top plate: width",
    "Placa superior: espesor": "Top plate: thickness",
    "Placa superior: filete a la columna (cada lado)": "Top plate: fillet to the column "
                                                       "(each side)",
    "Placa superior: filete a la viga": "Top plate: fillet to the beam",
    "Placa superior: largo de cada filete longitudinal": "Top plate: length of each "
                                                         "longitudinal fillet",
    "Placa superior: soldadura también en el extremo": "Top plate: weld across the end too",
    "Placa superior: largo libre a compresión": "Top plate: unbraced length in compression",
    "Placa inferior: ancho": "Bottom plate: width",
    "Placa inferior: espesor": "Bottom plate: thickness",
    "Placa inferior: filete a la columna (cada lado)": "Bottom plate: fillet to the column "
                                                       "(each side)",
    "Placa inferior: filete a la viga": "Bottom plate: fillet to the beam",
    "Placa inferior: largo de cada filete longitudinal": "Bottom plate: length of each "
                                                         "longitudinal fillet",
    "Placa inferior: largo libre a compresión": "Bottom plate: unbraced length in "
                                                "compression",
    "De la columna a la soldadura o al primer perno": "From the column to the weld or the "
                                                      "first bolt",
    "Placas apernadas: vacío = igual a la superior": "Bolted plates: empty = same as the top",
    "Pernos de ala: diámetro": "Flange bolts: diameter",
    "Pernos de ala: grado": "Flange bolts: grade",
    "Pernos de ala: rosca": "Flange bolts: threads",
    "Pernos de ala por línea": "Flange bolts per line",
    "Dos líneas por ala": "Two lines per flange",
    "Separación de los pernos de ala": "Flange bolt spacing",
    "Placas apernadas: separación entre pernos": "Bolted plates: bolt spacing",
    "Gramil entre las dos líneas": "Gage between the two lines",
    "Del extremo de la placa al último perno": "From the plate end to the last bolt",
    "Del extremo de la viga al primer perno": "From the beam end to the first bolt",
    "Largo desde el pie de la preparación": "Length from the toe of the weld preparation",
    "Al menos tw y 3/4 in (no hace falta más de 2 in)":
        "At least tw and 3/4 in (it need not exceed 2 in)",
    "Radio mínimo de los arcos": "Minimum radius of the arcs",
    "Conexión precalificada": "Prequalified connection",
    "Placas de extremo: según la disposición. Alas CJP: WUF-W o RBS":
        "End plates: from the layout. CJP flanges: WUF-W or RBS",
    "BUEEP (placa 4E)": "BUEEP (4E plate)",
    "BSEEP (placa 4ES u 8ES)": "BSEEP (4ES or 8ES plate)",
    "RBS (sección reducida)": "RBS (reduced beam section)",
    "RBS: a (cara de la columna al inicio del corte)":
        "RBS: a (column face to the start of the cut)",
    "RBS: b (largo del corte)": "RBS: b (length of the cut)",
    "RBS: c (profundidad del corte)": "RBS: c (depth of the cut)",
    "BFP: cara de la columna al primer perno S1": "BFP: column face to the first bolt S1",
    "BFP: hay losa de concreto estructural": "BFP: there is a concrete structural slab",
    "Sin losa la columna se limita a W14 (§7.3.2)":
        "Without a slab the column is limited to W14 (§7.3.2)",
    "Al alma de la columna con alas CJP: placa de conexión (mínimo tf + 1/4 in)":
        "To the column web with CJP flanges: connection plate (minimum tf + 1/4 in)",
    "Agujeros en el alma de la viga junto a las soldaduras de penetración completa de las "
    "alas (AISC 360-22 §J1.6). En WUF-W rige además la geometría especial de AWS D1.8.":
        "Holes in the beam web next to the complete-joint-penetration flange welds (AISC "
        "360-22 §J1.6). WUF-W also needs the special AWS D1.8 geometry.",
    "Placas de ala soldadas: superior (de tracción) e inferior. Apernadas: la superior vale "
    "para las dos si la inferior queda vacía. Alas CJP al alma de la columna: los espesores "
    "y filetes son los de las placas de conexión entre las alas de la columna.":
        "Welded flange plates: top (tension) and bottom. Bolted: the top plate applies to "
        "both if the bottom one is empty. CJP flanges to the column web: the thicknesses "
        "and fillets are those of the connection plates between the column flanges.",
    "Conexión precalificada AISC 358-22: placas de extremo 4E (BUEEP), 4ES y 8ES (BSEEP), "
    "alas CJP con WUF-W o RBS, y placas de ala apernadas (BFP). Usa la luz libre de la viga "
    "(página Viga). Es diseño por capacidad: no depende de las combinaciones.":
        "AISC 358-22 prequalified connection: end plates 4E (BUEEP), 4ES and 8ES (BSEEP), "
        "CJP flanges with WUF-W or RBS, and bolted flange plates (BFP). It uses the clear "
        "span of the beam (Beam page). It is capacity design: it does not depend on the "
        "combinations.",
    # window, viewer, tree
    "Conexión de momento: {n} combinaciones calculadas.":
        "Moment connection: {n} combinations computed.",
    "Este tipo de conexión todavía no tiene modelo CalculiX: el resultado es analítico.":
        "This connection type has no CalculiX model yet: the result is analytic.",
    "Conexión de momento: {detail}": "Moment connection: {detail}",
    "sísmica": "seismic",
    "Momento": "Moment",
    ", al alma de la columna": ", to the column web",
    # report
    "{name}: viga-columna a momento, {detail}": "{name}: beam-to-column moment, {detail}",
    "Alas soldadas con penetración completa": "Complete-joint-penetration welded flanges",
    "Placas de ala soldadas": "Welded flange plates",
    "Placas de ala apernadas": "Bolted flange plates",
    "Detalle de las alas": "Flange detail",
    "Placa superior": "Top plate",
    "Placa inferior": "Bottom plate",
    "Pernos de ala": "Flange bolts",
    "Soldaduras de ala": "Flange welds",
    "unión al alma (eje débil)": "framing to the web (weak axis)",
    "{t} × {l}, {grade}; {n} pernos {bg} de {d} a {s}; l_ev {lev}, l_eh {leh}; filete de "
    "{weld} a cada lado en la columna":
        "{t} × {l}, {grade}; {n} {bg} bolts of {d} at {s}; l_ev {lev}, l_eh {leh}; {weld} "
        "fillet on each side at the column",
    "{w} × {t}, {grade}; filete de {wc} a la columna":
        "{w} × {t}, {grade}; {wc} fillet to the column",
    "{w} × {t}, {grade}; penetración completa (CJP) a la columna":
        "{w} × {t}, {grade}; complete joint penetration (CJP) to the column",
    "Placas apernadas al ala de la columna: vacío = penetración completa (CJP), obligatoria "
    "en la BFP sísmica":
        "Plates bolted to the beam on the column flange: empty = complete joint penetration "
        "(CJP), required in the seismic BFP",
    "; filete de {wb} a la viga, {l} por lado": "; {wb} fillet to the beam, {l} per side",
    " y en el extremo": " and across the end",
    "{bg} de {d}, 2 líneas de {n} a {s}, gramil {g}; borde de la placa {pl}, de la viga {bl}":
        "{bg} of {d}, 2 lines of {n} at {s}, gage {g}; plate end {pl}, beam end {bl}",
    "penetración completa (CJP), {e}": "complete joint penetration (CJP), {e}",
    "largo {l}, alto {h}, radio {r}": "length {l}, height {h}, radius {r}",
    "{system}, conexión precalificada {conn}, luz libre {span}":
        "{system}, prequalified connection {conn}, clear span {span}",
    "WUF-W (AISC 358-22 cap. 8)": "WUF-W (AISC 358-22 Ch. 8)",
    "RBS (AISC 358-22 cap. 5)": "RBS (AISC 358-22 Ch. 5)",
    "BFP (AISC 358-22 cap. 7)": "BFP (AISC 358-22 Ch. 7)",
    "Separación mínima entre pernos (§J3.4) y distancias a los bordes (§J3.5, Tabla J3.4) "
    "de la placa del alma y de las placas de ala, agujeros de acceso (§J1.6) y tamaños de "
    "los filetes (§J2.2b, Tabla J2.4). No dependen de las cargas.":
        "Minimum bolt spacing (§J3.4) and edge distances (§J3.5, Table J3.4) of the web "
        "plate and the flange plates, access holes (§J1.6) and fillet sizes (§J2.2b, Table "
        "J2.4). They do not depend on the loads.",
    # CalculiX model
    "FEM: perno más exigido de la placa del alma": "FEM: most loaded bolt of the web plate",
    "FEM: soldadura de la placa del alma a la columna":
        "FEM: weld of the web plate to the column",
    "FEM: deformación plástica de la viga": "FEM: plastic strain of the beam",
    "FEM: deformación plástica de la placa del alma": "FEM: plastic strain of the web plate",
    "Deformación plástica de la viga (media por elemento)":
        "Plastic strain of the beam (element mean)",
    "Deformación plástica del ala de la columna": "Plastic strain of the column flange",
    "Deformación plástica del alma de la columna": "Plastic strain of the column web",
    "Deformación plástica de la placa del alma": "Plastic strain of the web plate",
    "Deformación plástica de las placas de continuidad":
        "Plastic strain of the continuity plates",
    "Deformación plástica de la placa doble": "Plastic strain of the doubler plate",
    "Soldadura de la placa del alma: fuerza normal y cortante por unidad de largo":
        "Web plate weld: normal and shear force per unit length",
    "Perno del alma": "Web bolt",
    "FEM: perno de ala más exigido": "FEM: most loaded flange bolt",
    "FEM: momento en la cara a la deriva de AISC 341 (0.80 M_p)":
        "FEM: moment at the face at the AISC 341 drift (0.80 M_p)",
    "Ensayo de deriva con CalculiX": "Drift test with CalculiX",
    "La viga es un voladizo desde la cara de la columna hasta el punto de inflexión (media "
    "luz) y su extremo se empuja hacia abajo de forma monótona, con no linealidad "
    "geométrica, hasta 1.1 veces la deriva requerida. La deriva es la flecha del extremo "
    "sobre el voladizo (la columna no se deforma lateralmente). AISC 341 pide al menos 0.80 "
    "M_p en la cara a esa deriva; el ensayo es monótono y no reemplaza los ensayos cíclicos "
    "ni la precalificación.":
        "The beam is a cantilever from the column face to the inflection point (half the "
        "span) and its tip is pushed down monotonically, with geometric nonlinearity, up to "
        "1.1 times the required drift. The drift is the tip deflection over the cantilever "
        "(the column does not sway). AISC 341 asks for at least 0.80 M_p at the face at that "
        "drift; the test is monotonic and does not replace cyclic tests or prequalification.",
    "Sistema": "System",
    "Voladizo de la cara al punto de inflexión": "Cantilever from the face to the inflection "
    "point",
    "M_p de la viga (F_y Z_x)": "M_p of the beam (F_y Z_x)",
    "Momento máximo en la cara": "Maximum moment at the face",
    "Momento en la cara a {d} rad": "Moment at the face at {d} rad",
    "{m} ({r} M_p)": "{m} ({r} M_p)",
    "no se alcanza": "not reached",
    "Deriva máxima alcanzada": "Maximum drift reached",
    "Deriva [rad]": "Drift [rad]",
    "Momento en la cara": "Moment at the face",
    "\\text{deriva de entrepiso requerida}": "\\text{required story drift angle}",
    "\\text{FEM: deriva alcanzada}": "\\text{FEM: drift reached}",
    "\\text{FEM: momento en la cara a la deriva requerida}":
        "\\text{FEM: moment at the face at the required drift}",
    "FEM: soldadura de las placas de ala a la columna":
        "FEM: weld of the flange plates to the column",
    "FEM: soldadura de las placas de ala a la viga": "FEM: weld of the flange plates to the beam",
    "FEM: deformación plástica de las placas de ala": "FEM: plastic strain of the flange plates",
    "Deformación plástica de las placas de ala": "Plastic strain of the flange plates",
    "Soldadura de la placa de ala superior a la columna: fuerza normal y cortante por "
    "unidad de largo":
        "Weld of the top flange plate to the column: normal and shear force per unit length",
    "Soldadura de la placa de ala inferior a la columna: fuerza normal y cortante por "
    "unidad de largo":
        "Weld of the bottom flange plate to the column: normal and shear force per unit "
        "length",
    "Soldadura de la placa de ala superior a la viga (un filete): fuerza normal y cortante "
    "por unidad de largo":
        "Weld of the top flange plate to the beam (one fillet): normal and shear force per "
        "unit length",
    "Soldadura de la placa de ala inferior a la viga (un filete): fuerza normal y cortante "
    "por unidad de largo":
        "Weld of the bottom flange plate to the beam (one fillet): normal and shear force "
        "per unit length",
    "Perno de ala": "Flange bolt",
    "Placa": "Plate",
    "superior": "top",
    "inferior": "bottom",
    "\\text{FEM: cortante del perno de ala más exigido}":
        "\\text{FEM: shear of the most loaded flange bolt}",
    "\\text{FEM: cortante del perno más exigido}": "\\text{FEM: shear of the most loaded bolt}",
    "Deformación plástica equivalente: máx. {m} % en la viga, {c} % en la columna, {p} % "
    "en la placa del alma":
        "Equivalent plastic strain: max. {m} % in the beam, {c} % in the column, {p} % in "
        "the web plate",
    "Momento solo, creciente hasta 1.5 veces el mayor de las combinaciones.":
        "Moment alone, increasing up to 1.5 times the largest of the combinations.",
    "La rotación es la de la viga junto a la conexión, sin su deformación elástica, "
    "respecto de la cara de la columna: solo la conexión, sin la zona de panel.":
        "The rotation is that of the beam next to the connection, without its elastic "
        "deformation, relative to the column face: the connection alone, without the "
        "panel zone.",
    # recommendations
    "Agrande el agujero de acceso hasta la geometría mínima (largo, alto y radio) y "
    "detállelo en los planos de taller.":
        "Enlarge the access hole to the minimum geometry (length, height and radius) and "
        "detail it on the shop drawings.",
    "Ajuste el filete de la placa del alma: al menos el mínimo de la Tabla J2.4 para la "
    "pieza más delgada.":
        "Adjust the web plate fillet: at least the Table J2.4 minimum for the thinner part.",
    "Reduzca el filete a lo largo del borde de la placa o del ala (máximo t − 1/16 in) o use "
    "una placa más gruesa.":
        "Reduce the fillet along the plate or flange edge (t − 1/16 in maximum) or use a "
        "thicker plate.",
    "Aumente el filete o el largo de la soldadura de la placa superior, o agregue la "
    "soldadura transversal en su extremo.":
        "Increase the fillet or the weld length of the top plate, or add the transverse "
        "weld across its end.",
    "Aumente el filete o el largo de la soldadura de la placa inferior.":
        "Increase the fillet or the weld length of the bottom plate.",
    "Aumente el filete de la placa de ala a la columna o use penetración completa.":
        "Increase the fillet of the flange plate to the column or use complete joint "
        "penetration.",
    "Use una placa de ala más gruesa o acorte su largo libre (primer perno o soldadura más "
    "cerca de la columna).":
        "Use a thicker flange plate or shorten its unbraced length (first bolt or weld "
        "closer to the column).",
    "Aumente el espesor o el ancho de las placas de ala.":
        "Increase the thickness or the width of the flange plates.",
    "Agregue pernos de ala (más filas) o use pernos de mayor diámetro o grado.":
        "Add flange bolts (more rows) or use bolts of larger diameter or grade.",
    "El ala de la viga no alcanza: aleje o agregue pernos, o use una viga con ala más "
    "gruesa.":
        "The beam flange falls short: move or add bolts, or use a beam with a thicker "
        "flange.",
    "Reduzca los agujeros en el ala de la viga (pernos de menor diámetro) o use una viga "
    "mayor.":
        "Reduce the holes in the beam flange (smaller bolts) or use a larger beam.",
    "La placa o el ala son delgadas para ese filete: reduzca la soldadura o aumente el "
    "espesor.":
        "The plate or the flange is thin for that fillet: reduce the weld or increase the "
        "thickness.",
    "Agregue pernos a la placa del alma o use pernos de mayor diámetro.":
        "Add bolts to the web plate or use bolts of larger diameter.",
    "Use una placa del alma más gruesa o más larga.": "Use a thicker or longer web plate.",
    "El apoyo de la placa del alma es delgado: reparta la soldadura en más largo.":
        "The support of the web plate is thin: spread the weld over a longer length.",
    "Ajuste las placas de conexión al alma de la columna a los mínimos de la Guía de Diseño "
    "13 (espesor, extensión y soldaduras).":
        "Bring the connection plates at the column web to the Design Guide 13 minimums "
        "(thickness, extension and welds).",
    "Ajuste a, b y c de la sección reducida a sus límites o aumente el corte c para bajar "
    "el momento en la cara de la columna.":
        "Bring a, b and c of the reduced section within their limits or increase the cut c "
        "to lower the moment at the column face.",
    "Engruese la placa del alma (al menos t_w de la viga) o su soldadura a la columna.":
        "Thicken the web plate (at least the beam t_w) or its weld to the column.",
    "Suelde las placas de ala a la columna con penetración completa: deje vacío el filete a la "
    "columna. La conexión BFP no está precalificada con filetes.":
        "Weld the flange plates to the column with complete joint penetration: leave the "
        "fillet to the column empty. The BFP connection is not prequalified with fillets.",
    "Ajuste las placas y pernos de ala a los límites de la conexión BFP (diámetro máximo, "
    "espesor, largo) y vuelva a resolver.":
        "Bring the flange plates and bolts within the BFP limits (maximum diameter, "
        "thickness, length) and solve again.",
    # installation and scope
    "Soldaduras de penetración completa de las alas de la viga a la columna con inspección "
    "por ultrasonido. En conexiones sísmicas son de demanda crítica: retire el respaldo "
    "inferior, repase la raíz y agregue el filete de refuerzo; el respaldo superior puede "
    "quedar con un filete a la columna.":
        "Complete-joint-penetration welds of the beam flanges to the column with "
        "ultrasonic testing. In seismic connections they are demand critical: remove the "
        "bottom backing, backgouge the root and add the reinforcing fillet; the top backing "
        "may stay with a fillet to the column.",
    "Agujeros de acceso con la geometría de los datos, sin muescas y con las superficies "
    "cortadas lisas (esmeriladas en perfiles pesados).":
        "Access holes with the geometry of the data, free of notches and with smooth cut "
        "surfaces (ground on heavy shapes).",
    "WUF-W: el alma de la viga se suelda a la columna con penetración completa de agujero a "
    "agujero y la placa simple sirve de respaldo y se suelda a la columna y al alma; el "
    "agujero de acceso sigue la geometría especial de AWS D1.8 (no la verifica el "
    "programa).":
        "WUF-W: the beam web is welded to the column with complete joint penetration from "
        "hole to hole and the single plate serves as backing and is welded to the column "
        "and to the web; the access hole follows the special AWS D1.8 geometry (not "
        "checked by the program).",
    "RBS: corte de las alas en arco con la geometría a, b, c de los datos, superficies "
    "esmeriladas y sin muescas; la sección reducida es zona protegida.":
        "RBS: flange cuts in an arc with the a, b, c geometry of the data, ground surfaces "
        "free of notches; the reduced section is a protected zone.",
    "Placas de ala soldadas a la columna en taller o en obra con los filetes de los datos; "
    "la placa superior se coloca antes de montar la viga y la inferior sirve de asiento de "
    "montaje.":
        "Flange plates welded to the column in the shop or the field with the fillets of "
        "the data; the top plate is placed before erecting the beam and the bottom one "
        "serves as an erection seat.",
    "Placas de ala soldadas a la columna con penetración completa e inspección por "
    "ultrasonido. En la conexión sísmica (BFP) son de demanda crítica: retire el respaldo, si "
    "lo hay, repele la raíz hasta metal sano y ciérrela con soldadura.":
        "Flange plates welded to the column with complete joint penetration and ultrasonic "
        "testing. In the seismic connection (BFP) they are demand critical: remove the "
        "backing, if any, backgouge the root to sound metal and weld it closed.",
    "Placas de ala soldadas a la columna en taller; pernos de ala pretensados (conexión de "
    "deslizamiento crítico o de aplastamiento según el diseño), con agujeros estándar en el "
    "ala de la viga.":
        "Flange plates shop-welded to the column; pretensioned flange bolts (slip-critical "
        "or bearing as designed), with standard holes in the beam flange.",
    "Placa del alma soldada a la columna con los filetes de los datos; pernos del alma "
    "apretados antes de soldar las alas.":
        "Web plate welded to the column with the fillets of the data; web bolts tightened "
        "before welding the flanges.",
    "Placas de continuidad a la altura de las alas de la viga, con los recortes de esquina "
    "indicados, soldadas a las alas de la columna como en los datos.":
        "Continuity plates level with the beam flanges, with the corner clips shown, "
        "welded to the column flanges as in the data.",
    "Placa doble del alma ajustada contra el alma de la columna y soldada a las alas en "
    "toda la altura de la zona de panel.":
        "Web doubler plate fitted against the column web and welded to the flanges over the "
        "full panel zone height.",
    "Conexión sísmica precalificada (AISC 358-22): respete sus límites de perfiles y "
    "detalles, use soldaduras de demanda crítica con su inspección y no perfore ni suelde "
    "elementos en la zona protegida.":
        "Prequalified seismic connection (AISC 358-22): keep its member and detailing "
        "limits, use demand-critical welds with their inspection and do not drill or weld "
        "attachments in the protected zone.",
    "Viga al alma de la columna (eje débil) según la Guía de Diseño 13, Apéndice D: no se "
    "verifican la zona de panel ni los rigidizadores.":
        "Beam to the column web (weak axis) per Design Guide 13, Appendix D: the panel zone "
        "and the stiffeners are not checked.",
    "Viga al ala de la columna (eje fuerte).": "Beam to the column flange (strong axis).",
    "Fuerza de ala P_f = M/d_m (Manual Parte 12) más la mitad de la carga axial de la viga "
    "en cada ala; el cortante lo toma la placa del alma.":
        "Flange force P_f = M/d_m (Manual Part 12) plus half the beam axial load on each "
        "flange; the web plate takes the shear.",
    "Las soldaduras de penetración completa con metal de aporte compatible desarrollan el "
    "ala o la placa y no se verifican por resistencia.":
        "Complete-joint-penetration welds with matching filler metal develop the flange or "
        "the plate and are not checked for strength.",
    "Modelo CalculiX de sólidos: soldaduras CJP como nodos compartidos con la cara de la "
    "columna, agujeros de acceso recortados, pernos del alma con la rigidez de la Parte 7; "
    "la curva momento-rotación no lleva pretensión.":
        "Solid CalculiX model: CJP welds as nodes shared with the column face, access holes "
        "cut out, web bolts with the Part 7 stiffness; the moment-rotation curve has no "
        "pretension.",
    "Modelo CalculiX de sólidos: placas de ala con sus filetes a la columna, o con nodos "
    "compartidos si la soldadura es de penetración completa, unidas a la viga con filetes o "
    "con pernos de la Parte 7, viga separada de la cara; la fuerza de cada filete de las "
    "placas es la resultante del FEM repartida en todo su largo. La curva momento-rotación no "
    "lleva pretensión.":
        "Solid CalculiX model: flange plates with their fillets to the column, or with shared "
        "nodes if the weld is complete joint penetration, joined to the beam by fillets or by "
        "Part 7 bolts, beam set back from the face; the force of each plate fillet "
        "is the FEM resultant spread over its whole length. The moment-rotation "
        "curve has no pretension.",
    "Modelo CalculiX de sólidos: placas de conexión soldadas a las caras interiores de las "
    "alas de la columna hasta sus puntas (no al alma), alas de la viga con CJP a las placas "
    "como nodos compartidos; la fuerza de las soldaduras de las placas es la resultante del "
    "FEM repartida en su largo.":
        "Solid CalculiX model: connection plates welded to the inner faces of the column "
        "flanges up to their tips (not to the web), beam flanges CJP-welded to the plates "
        "as shared nodes; the force of the plate welds is the FEM resultant spread over "
        "their length.",
    "Modelo CalculiX de sólidos: placas de ala soldadas a las caras interiores de las alas de "
    "la columna hasta sus puntas (no al alma) y unidas a la viga con filetes o con pernos de "
    "la Parte 7; la fuerza de las soldaduras de las placas es la resultante del FEM repartida "
    "en su largo.":
        "Solid CalculiX model: flange plates welded to the inner faces of the column flanges "
        "up to their tips (not to the web) and tied to the beam by fillets or Part 7 bolts; "
        "the force of the plate welds is the FEM resultant spread over their length.",
    "Ensayo de deriva de AISC 341 con CalculiX: empuje monótono del voladizo hasta el punto "
    "de inflexión, sin ciclos ni fractura; no reemplaza los ensayos que respaldan la "
    "precalificación.":
        "AISC 341 drift test with CalculiX: monotonic push of the cantilever to the "
        "inflection point, without cycles or fracture; it does not replace the tests behind "
        "the prequalification.",
    "Este tipo todavía no tiene modelo CalculiX ni curva momento-rotación: el reporte es "
    "analítico.":
        "This type has no CalculiX model or moment-rotation curve yet: the report is "
        "analytic.",
    "El diseño sísmico revisa la conexión precalificada para el momento probable de la "
    "viga; no reemplaza la revisión del pórtico.":
        "The seismic design checks the prequalified connection for the probable moment of "
        "the beam; it does not replace the frame design.",
}

_BRACING: dict[str, str] = {
    # data and report
    "Cartelas a la columna con placas simples": "Gussets to the column with single plates",
    "Cartelas a la columna con ángulos dobles": "Gussets to the column with double angles",
    "Cartelas soldadas a la columna": "Gussets welded to the column",
    "C-1: Cartelas a la columna con placas simples":
        "C-1: Gussets to the column with single plates",
    "C-2: Cartelas a la columna con ángulos dobles":
        "C-2: Gussets to the column with double angles",
    "C-3: Cartelas soldadas a la columna": "C-3: Gussets welded to the column",
    "Placa simple": "Single plate",
    "Ángulos dobles": "Double angles",
    "Alas CJP y placa de alma empernada": "CJP flanges and bolted web plate",
    "HSS o PIPE ranurado y soldado": "HSS or PIPE, slotted and welded",
    "Ángulo sencillo empernado": "Bolted single angle",
    "Ángulo doble empernado": "Bolted double angle",
    "Arriostre superior": "Upper brace",
    "Arriostre inferior": "Lower brace",
    "Cartela superior": "Upper gusset",
    "Cartela inferior": "Lower gusset",
    "Cartela superior a la columna": "Upper gusset to the column",
    "Cartela inferior a la columna": "Lower gusset to the column",
    "Cartela a la columna": "Gusset to the column",
    "Cartelas a la columna": "Gussets to the column",
    "Viga a la columna": "Beam to the column",
    "a la viga": "to the beam",
    "a la columna": "to the column",
    "Borde": "Edge",
    "Fuerza normal (tracción +)": "Normal force (tension +)",
    "{name}: arriostres en la unión viga-columna, {short} {title}":
        "{name}: braces at the beam-column joint, {short} {title}",
    "{name}, {grade}; la unión llega al ala": "{name}, {grade}; joint at the flange",
    "{name}, {grade}; la unión llega al alma": "{name}, {grade}; joint at the web",
    "la columna termina en la unión": "the column ends at the joint",
    "con una unión igual del otro lado del alma":
        "with an equal joint on the other side of the web",
    "{section}, {grade}, a {angle}° de la horizontal; punta a {tip} del punto de trabajo":
        "{section}, {grade}, at {angle}° from the horizontal; end at {tip} from the work point",
    "; ranurado y soldado con 4 filetes de {w} × {l}":
        "; slotted and welded with 4 fillets of {w} × {l}",
    "; {lines} × {rows} pernos de {bolt} a {pitch}": "; {lines} × {rows} bolts {bolt} at {pitch}",
    "; filetes de {w} a la columna": "; {w} fillets to the column",
    "; {n} filas de pernos a la columna, a {setback} de su cara":
        "; {n} rows of bolts to the column, {setback} from its face",
    "sin unión a la columna (caso especial 3)": "not connected to the column (Special Case 3)",
    "; {f} de V_b pasa a la columna (caso especial 2)":
        "; {f} of V_b goes to the column (Special Case 2)",
    "; punto de trabajo a {x} y {y} de la esquina (caso especial 1)":
        "; work point at {x} and {y} from the corner (Special Case 1)",
    "ángulos dobles de {t}, ala a la columna {leg}, gramil {gage}":
        "double angles {t} thick, outstanding leg {leg}, gage {gage}",
    "placa simple de {t}, filetes de {w}": "single plate {t} thick, {w} fillets",
    "placa simple extendida de {t}, filetes de {w}": "extended single plate {t} thick, {w} fillets",
    "; pernos de {bolt} a {s}, a {a} de la columna": "; bolts {bolt} at {s}, {a} from the column",
    "{n} filas, ": "{n} rows, ",
    "alas soldadas con CJP y placa de alma de {t} con {n} pernos de {bolt}":
        "CJP welded flanges and web plate {t} thick with {n} bolts {bolt}",
    "; placas de conexión de {t} con filetes de {w} entre las alas de la columna":
        "; connection plates {t} thick with {w} fillets between the column flanges",
    "El punto de trabajo excéntrico deja {mb} en la viga y {mc} en la columna (repartido "
    "arriba y abajo): agréguelos al diseño de esos miembros.":
        "The eccentric work point leaves {mb} in the beam and {mc} in the column (shared above "
        "and below): add them in the design of those members.",
    "{braces} en {beam} al ala de {column}, {short}":
        "{braces} on {beam} to the flange of {column}, {short}",
    "{braces} en {beam} al alma de {column}, {short}":
        "{braces} on {beam} to the web of {column}, {short}",
    # recommendations
    "Use un perfil de arriostre de mayor área.": "Use a brace shape with a larger area.",
    "Use un perfil de mayor área o alargue la unión (filetes más largos o más pernos por "
    "línea) para mejorar el factor U.":
        "Use a shape with a larger area or lengthen the joint (longer fillets or more bolts "
        "per line) to improve the factor U.",
    "Alargue los filetes del HSS sobre la ranura o aumente su tamaño.":
        "Lengthen the HSS fillets along the slot or increase their size.",
    "Alargue los filetes del HSS sobre la ranura.": "Lengthen the HSS fillets along the slot.",
    "Alargue los filetes del HSS o aumente el espesor de la cartela.":
        "Lengthen the HSS fillets or thicken the gusset.",
    "Aumente el filete del arriostre al mínimo de la Tabla J2.4.":
        "Increase the brace fillet to the minimum of Table J2.4.",
    "Agregue pernos al arriostre o use un diámetro o grado mayor.":
        "Add bolts to the brace or use a larger diameter or grade.",
    "Agregue pernos al arriostre, use un diámetro mayor o aumente el espesor de la cartela.":
        "Add bolts to the brace, use a larger diameter or thicken the gusset.",
    "Agregue pernos por línea o aumente la distancia al extremo del ángulo.":
        "Add bolts per line or increase the distance to the end of the angle.",
    "Separe los pernos del arriostre al menos 2⅔ d, mejor 3 d.":
        "Space the brace bolts at least 2⅔ d, better 3 d.",
    "Aumente la distancia de los pernos al extremo del ángulo hasta el mínimo de la Tabla "
    "J3.4.":
        "Increase the distance from the bolts to the end of the angle to the minimum of Table "
        "J3.4.",
    "Acerque los pernos del arriostre (§J3.6).": "Bring the brace bolts closer (§J3.6).",
    "Aumente lo que la cartela sobresale de los pernos del arriostre (borde y lados).":
        "Increase how far the gusset extends beyond the brace bolts (edge and sides).",
    "Aumente el espesor de la cartela o acerque la punta del arriostre a la esquina para "
    "acortar las longitudes de Thornton.":
        "Thicken the gusset or bring the end of the brace closer to the corner to shorten the "
        "Thornton lengths.",
    "Aumente el espesor de la cartela o alargue la unión del arriostre (ensancha la sección "
    "de Whitmore).":
        "Thicken the gusset or lengthen the brace joint (it widens the Whitmore section).",
    "Aumente el espesor de la cartela o alargue la unión del arriostre.":
        "Thicken the gusset or lengthen the brace joint.",
    "Agrande la cartela o acerque el arriostre: parte de su unión queda fuera de la cartela.":
        "Enlarge the gusset or bring the brace closer: part of its joint is outside the gusset.",
    "El arriostre choca con la placa o los ángulos de la cartela: aleje su punta, baje las "
    "filas de pernos o cambie el ángulo.":
        "The brace hits the plate or angles of the gusset: move its end away, lower the bolt "
        "rows or change the angle.",
    "Aleje la punta del arriostre: queda demasiado cerca de la viga o de la columna.":
        "Move the end of the brace away: it is too close to the beam or the column.",
    "Aumente el filete de la cartela a la viga al mínimo de §J2.2b.":
        "Increase the fillet of the gusset to the beam to the minimum of §J2.2b.",
    "Aumente el filete de la cartela a la viga o alargue la cartela sobre la viga.":
        "Increase the fillet of the gusset to the beam or lengthen the gusset on the beam.",
    "Aumente el espesor de la cartela o alárguela sobre la viga.":
        "Thicken the gusset or lengthen it on the beam.",
    "Alargue las cartelas o agregue un atiezador en el alma de la viga entre ellas.":
        "Lengthen the gussets or add a stiffener to the beam web between them.",
    "Agregue filas de pernos en la viga o aumente la distancia de los pernos a su extremo.":
        "Add bolt rows in the beam or increase the distance from the bolts to its end.",
    "Separe los pernos al menos 2⅔ d, mejor 3 d.":
        "Space the bolts at least 2⅔ d, better 3 d.",
    "Aumente la distancia a de los pernos a la columna o reduzca la separación de la viga: el "
    "extremo del alma queda muy cerca de los pernos.":
        "Increase the distance a from the bolts to the column or reduce the setback of the "
        "beam: the end of the web is too close to the bolts.",
    "Acerque los pernos (§J3.6).": "Bring the bolts closer (§J3.6).",
    "Alargue la cartela sobre la viga (reparte la fuerza en más largo de alma) o agregue un "
    "atiezador.":
        "Lengthen the gusset on the beam (it spreads the force over a longer web) or add a "
        "stiffener.",
    "Aumente el filete de la cartela a la columna al mínimo de §J2.2b.":
        "Increase the fillet of the gusset to the column to the minimum of §J2.2b.",
    "Aumente el filete de la cartela a la columna o la altura de la cartela.":
        "Increase the fillet of the gusset to the column or the height of the gusset.",
    "Aumente la distancia a de los pernos a la columna, reduzca la separación de la cartela o "
    "aumente su altura.":
        "Increase the distance a from the bolts to the column, reduce the setback of the gusset "
        "or increase its height.",
    "Aumente el espesor o la altura de la cartela, o agregue filas de pernos.":
        "Increase the thickness or the height of the gusset, or add bolt rows.",
    "Aumente la altura de la cartela en la columna o acerque la placa o los ángulos a la viga.":
        "Increase the height of the gusset on the column or bring the plate or angles closer to "
        "the beam.",
    "El alma de la columna se dobla con la fuerza normal de la unión: use una columna de alma "
    "más gruesa, refuércela, o ponga una unión igual del otro lado.":
        "The column web bends under the normal force of the joint: use a column with a thicker "
        "web, reinforce it, or place an equal joint on the other side.",
    "Use una columna de alma más gruesa, agregue una placa doble en el alma o alargue la "
    "cartela en la columna.":
        "Use a column with a thicker web, add a web doubler plate or lengthen the gusset on the "
        "column.",
    "Alargue la unión en la columna o agregue atiezadores en la columna.":
        "Lengthen the connection on the column or add stiffeners to the column.",
    "El ala de la columna es delgada para la tracción de los pernos: reduzca el gramil, "
    "agregue filas o use una columna de ala más gruesa.":
        "The column flange is thin for the tension of the bolts: reduce the gage, add rows or "
        "use a column with a thicker flange.",
    "Use ángulos más gruesos o un gramil menor: el alma flexible de la columna no toma el "
    "efecto palanca.":
        "Use thicker angles or a smaller gage: the flexible column web does not take prying.",
    "Reduzca las filas de pernos de la viga: la placa o los ángulos no caben en la parte recta "
    "del alma.":
        "Reduce the bolt rows of the beam: the plate or angles do not fit in the flat part of "
        "the web.",
    "La viga no cabe entre las alas de la columna: aléjela (placa extendida) o use una viga "
    "más angosta.":
        "The beam does not fit between the column flanges: move it away (extended plate) or use "
        "a narrower beam.",
    "Agregue filas de pernos o use un diámetro mayor: la fuerza normal tracciona los pernos del "
    "ala o del alma donde se apoyan los ángulos.":
        "Add bolt rows or use a larger diameter: the normal force puts in tension the bolts of the "
        "flange or web that supports the angles.",
    "Agregue filas de pernos o use un diámetro o grado mayor.":
        "Add bolt rows or use a larger diameter or grade.",
    "Aumente el espesor de los ángulos o acerque los pernos a su apoyo.":
        "Thicken the angles or bring the bolts closer to their support.",
    "La viga o la cartela no resiste junto a los ángulos: use un alma más gruesa o agregue "
    "filas de pernos.":
        "The beam or the gusset fails next to the angles: use a thicker web or add bolt rows.",
    "Aumente el espesor o el largo de los ángulos (más filas de pernos).":
        "Increase the thickness or the length of the angles (more bolt rows).",
    "Aumente el filete de la placa del alma de la viga.":
        "Increase the fillet of the beam web plate.",
    "Agregue placas de continuidad en la columna o use una columna de ala más gruesa.":
        "Add continuity plates to the column or use a column with a thicker flange.",
    "Agregue placas de continuidad en la columna o use una columna de alma más gruesa.":
        "Add continuity plates to the column or use a column with a thicker web.",
    # interface
    "Por ejemplo: AR-1, eje B-3, nivel 2": "For example: AR-1, grid B-3, level 2",
    "Por ejemplo: D-3, eje B": "For example: D-3, grid B",
    "La unión llega a": "Joint at the",
    "Acero de cartelas, placas y ángulos": "Steel of gussets, plates and angles",
    "La columna termina en la unión": "The column ends at the joint",
    "Resistencias menores del alma de la columna (Ec. J10-3 y J10-5)":
        "Lower strengths of the column web (Eq. J10-3 and J10-5)",
    "Alma: unión igual del otro lado": "Web: same joint on the other side",
    "El alma de la columna no se dobla si otra unión igual equilibra la fuerza":
        "The column web does not bend when another equal joint balances the force",
    "η: parte del momento excéntrico en la viga": "η: share of the eccentric moment in the beam",
    "Caso especial 1, de 0 a 1. Vacío: según los módulos plásticos de la viga y la columna":
        "Special Case 1, from 0 to 1. Empty: from the plastic moduli of the beam and the column",
    "La viga y los arriostres llegan por el mismo lado de la columna, en un mismo plano.":
        "The beam and the braces reach the same side of the column, in one plane.",
    "Hay arriostre superior, sobre la viga": "Upper brace, above the beam",
    "Hay arriostre inferior, bajo la viga": "Lower brace, below the beam",
    "HSS rectangular, cuadrado o redondo, o PIPE; o un ángulo L del catálogo AISC (se conecta "
    "por su ala mayor)":
        "Rectangular, square or round HSS, or PIPE; or an L from the AISC catalogue (connected "
        "through its longer leg)",
    "Del perfil (A500 Gr. C en HSS, A572 Gr. 50 en ángulos)":
        "Of the shape (A500 Gr. C for HSS, A572 Gr. 50 for angles)",
    "Ángulo con la horizontal": "Angle from the horizontal",
    "Entre 15° y 75°": "Between 15° and 75°",
    "Del punto de trabajo a la punta del arriostre": "From the work point to the end of the brace",
    "Sobre el eje del arriostre, desde el cruce de los ejes de la viga y la columna":
        "Along the axis of the brace, from the crossing of the beam and column axes",
    "Cuatro filetes": "Four fillets",
    "HSS: largo de cada filete": "HSS: length of each fillet",
    "HSS: holgura de la ranura": "HSS: slot clearance",
    "Ángulos: del talón a la primera línea": "Angles: from the heel to the first line",
    "Vacío: la mitad del ala": "Empty: half the leg",
    "El ángulo y la punta se miden desde el punto de trabajo, donde se cruzan los ejes de la "
    "viga y la columna.":
        "The angle and the end are measured from the work point, where the axes of the beam and "
        "the column cross.",
    "Largo en la viga": "Length on the beam",
    "El contorno se cierra solo alrededor de la unión del arriostre":
        "The outline closes by itself around the brace joint",
    "Alto en la columna": "Height on the column",
    "Más allá de la unión, a lo largo del arriostre": "Beyond the joint, along the brace",
    "Más allá de la unión, a cada lado": "Beyond the joint, on each side",
    "Los filetes empiezan en el recorte": "The fillets start at the clip",
    "K de la cartela a compresión": "K of the gusset in compression",
    "Factor de longitud efectiva de la franja de Whitmore":
        "Effective length factor of the Whitmore strip",
    "Filete a la viga (dos caras)": "Fillet to the beam (both faces)",
    "Filete a la columna (dos caras)": "Fillet to the column (both faces)",
    "Unida a la columna": "Connected to the column",
    "Solo con cartelas soldadas a la columna": "Only with gussets welded to the column",
    "Separación a la cara de la columna": "Setback from the column face",
    "Filas de pernos a la columna": "Rows of bolts to the column",
    "De la viga a la placa o ángulos": "From the beam to the plate or angles",
    "Fracción de V_b que pasa a la columna": "Fraction of V_b moved to the column",
    "Caso especial 2: de 0 a 1; descarga la unión de la viga":
        "Special Case 2: from 0 to 1; relieves the beam connection",
    "Punto de trabajo: x desde la esquina": "Work point: x from the corner",
    "Punto de trabajo: y desde la esquina": "Work point: y from the corner",
    "Caso especial 1: de la cara de la columna hacia su eje. Vacío: en los ejes":
        "Special Case 1: from the column face towards its axis. Empty: on the axes",
    "Caso especial 1: del ala de la viga hacia su eje. Vacío: en los ejes":
        "Special Case 1: from the beam flange towards its axis. Empty: on the axes",
    "El largo y el alto son mínimos: la cartela crece para envolver la unión del arriostre.":
        "The length and the height are minimums: the gusset grows to enclose the brace joint.",
    "Los mismos pernos en las cartelas y en la viga": "The same bolts in the gussets and the beam",
    "Separación vertical": "Vertical spacing",
    "Distancia vertical al borde (l_ev)": "Vertical edge distance (l_ev)",
    "De la columna a la primera línea de pernos (a)":
        "From the column to the first bolt line (a)",
    "Con a mayor que 3 1/2 in o dos líneas, la placa simple es extendida":
        "With a over 3 1/2 in or two lines, the single plate is extended",
    "De los pernos al borde (l_eh)": "From the bolts to the edge (l_eh)",
    "Placa: líneas de pernos": "Plate: bolt lines",
    "Placa: entre líneas": "Plate: between lines",
    "Placa: filete a la columna": "Plate: fillet to the column",
    "Ángulos: gramil en la columna": "Angles: gage on the column",
    "Ángulos: ala a la columna": "Angles: leg on the column",
    "Pernos comunes a las cartelas y a la viga; placas o ángulos de las cartelas.":
        "Bolts shared by the gussets and the beam; plates or angles of the gussets.",
    "Filas de pernos": "Bolt rows",
    "Separación de la viga a la columna": "Setback of the beam from the column",
    "Alma y alas CJP: espesor de las placas de conexión":
        "Web and CJP flanges: thickness of the connection plates",
    "Alma y alas CJP: filete de las placas de conexión":
        "Web and CJP flanges: fillet of the connection plates",
    "Entre las alas de la columna, a nivel de las alas de la viga":
        "Between the column flanges, at the level of the beam flanges",
    "Usa los pernos de «Cartela a la columna».": "It uses the bolts of “Gusset to the column”.",
    "Calcula las verificaciones de AISC 360-22 (Capítulos D, E y J), del Manual (Partes 7, 9, "
    "10 y 13) y de la Guía de Diseño 29 para todas las combinaciones y la disposición":
        "Runs the checks of AISC 360-22 (Chapters D, E and J), the Manual (Parts 7, 9, 10 and "
        "13) and Design Guide 29 for every combination and the layout",
    "Configuraciones, reparto de fuerzas y estados límite de los arriostres en la unión "
    "viga-columna (F1 en un campo abre su sección)":
        "Configurations, forces on the edges and limit states of the braces at a beam-column "
        "joint (F1 in a field opens its section)",
    "Arriostres en la unión viga-columna": "Braces at a beam-column joint",
    "Arriostres: {n} combinaciones calculadas.": "Braces: {n} combinations calculated.",
    "Arriostres con placas simples": "Braces with single plates",
    "Arriostres con ángulos dobles": "Braces with double angles",
    "Arriostres con cartela soldada": "Braces with welded gusset",
    "Arriostres al alma de la columna": "Braces at the column web",
    "Uno o dos arriostres (HSS, L o 2L) con cartela en la unión viga-columna; cartelas y viga "
    "con placas simples empernadas al ala de la columna. Reparto de fuerzas uniformes. "
    "Cálculo analítico AISC 360-22, Manual 16.ª ed. Parte 13 y Guía de Diseño 29.":
        "One or two braces (HSS, L or 2L) with a gusset at the beam-column joint; gussets and "
        "beam bolted to single plates on the column flange. Uniform force method. Analytic "
        "design to AISC 360-22, Manual 16th ed. Part 13 and Design Guide 29.",
    "Uno o dos arriostres con cartela en la unión viga-columna; cartelas y viga con ángulos "
    "dobles empernados al ala de la columna. Cálculo analítico AISC 360-22, Manual 16.ª ed. "
    "Parte 13 y Guía de Diseño 29.":
        "One or two braces with a gusset at the beam-column joint; gussets and beam with double "
        "angles bolted to the column flange. Analytic design to AISC 360-22, Manual 16th ed. "
        "Part 13 and Design Guide 29.",
    # notes, scope and introductions
    "Cartela ajustada a la viga y a la columna antes de soldar; una abertura mayor que "
    "1/16 in se suma al tamaño del filete (AWS D1.1).":
        "Gusset fitted to the beam and the column before welding; a gap over 1/16 in is"
        " added to the fillet size (AWS D1.1).",
    "Cálculo analítico: el modelo CalculiX de esta conexión todavía no está disponible.":
        "Analytic calculation: the CalculiX model of this connection is not available "
        "yet.",
    "Ejes de la viga, la columna y los arriostres en un mismo plano y cruzándose en el "
    "punto de trabajo de los datos: una excentricidad no prevista agrega momento a la "
    "cartela y a los miembros.":
        "Axes of the beam, the column and the braces in one plane and crossing at the "
        "work point of the data: an eccentricity not accounted for adds moment to the "
        "gusset and the members.",
    "Filetes de las cartelas en las dos caras, del tamaño de los datos, desde el "
    "recorte de la esquina, con inspección visual según AWS D1.1.":
        "Gusset fillets on both faces, of the size in the data, from the corner clip, "
        "with visual inspection to AWS D1.1.",
    "Fuerzas en los bordes de las cartelas":
        "Forces on the gusset edges",
    "Fuerzas en los bordes de las cartelas por el método de fuerzas uniformes (Manual "
    "Parte 13) con los centroides reales: la excentricidad que queda da un momento en "
    "la soldadura a la viga (o en la columna si está soldada).":
        "Forces on the gusset edges by the uniform force method (Manual Part 13) with "
        "the actual centroids: the eccentricity that is left gives a moment in the weld"
        " to the beam (or at the column when welded).",
    "La unión igual del otro lado del alma de la columna debe estar armada antes de "
    "cargar los arriostres.":
        "The equal joint on the other side of the column web must be in place before "
        "the braces are loaded.",
    "Las fuerzas normales de las cartelas a la columna no se reducen por la deformación"
    " del pórtico, que abre y cierra el ángulo entre la viga y la columna: no se "
    "verifica ese efecto.":
        "The normal forces of the gussets on the column do not include the deformation "
        "of the frame, which opens and closes the angle between the beam and the "
        "column: that effect is not checked.",
    "Pernos de los arriostres de ángulos al menos ajustados (snug-tight); pretensados "
    "si la fuerza se invierte con frecuencia o hay sismo o fatiga.":
        "Bolts of angle braces at least snug-tight; pretensioned when the force "
        "reverses often or there is seismic load or fatigue.",
    "Ranura del HSS centrada, con la holgura de los datos y sin muescas en su extremo; "
    "los cuatro filetes del largo completo, sin rodear el extremo de la ranura.":
        "Slot of the HSS centered, with the clearance of the data and no notches at its"
        " end; the four fillets of full length, without wrapping around the end of the "
        "slot.",
    "Sin requisitos sísmicos (AISC 341): no use este cálculo para pórticos arriostrados"
    " concéntricamente ordinarios o especiales (OCBF, SCBF) sin verificar sus reglas "
    "(capacidad del arriostre, holgura de la cartela para la rótula y giro de la "
    "unión).":
        "No seismic requirements (AISC 341): do not use this calculation for ordinary "
        "or special concentrically braced frames (OCBF, SCBF) without checking their "
        "rules (brace capacity, gusset clearance for the hinge and joint rotation).",
    "Soldaduras de penetración completa de las alas de la viga con inspección por "
    "ultrasonido.":
        "Complete penetration welds of the beam flanges with ultrasonic inspection.",
    "Superficies de las placas o ángulos en contacto con la cartela, la viga y la "
    "columna, con pernos al menos ajustados; pretensados donde trabajan a tracción con "
    "la fuerza que se invierte.":
        "Surfaces of the plates or angles in contact with the gusset, the beam and the "
        "column, with bolts at least snug-tight; pretensioned where they work in "
        "tension with a force that reverses.",
    "Tamaño y largo de los filetes (§J2.2b), separación y distancias a los bordes de "
    "los pernos (§J3.4 a §J3.6) y espacio entre el arriostre, la viga, la columna y las"
    " placas o ángulos. No dependen de las cargas: un valor fuera de estos límites es "
    "un error de la disposición.":
        "Size and length of the fillets (§J2.2b), spacing and edge distances of the "
        "bolts (§J3.4 to §J3.6) and room between the brace, the beam, the column and "
        "the plates or angles. They do not depend on the loads: a value outside these "
        "limits is a layout error.",
}

_BRACING_BOLTED: dict[str, str] = {
    # tube with a plate in its slot and gusset with double angles on the beam
    "HSS o PIPE empernado con una placa en su ranura":
        "HSS or PIPE, bolted with a plate in its slot",
    "HSS empernado con una placa": "HSS bolted with a plate",
    "AISC 360-22 (Capítulos D, E y J), Manual AISC 16.ª ed. (Partes 7, 9, 10 y 13) y Guía de "
    "Diseño 29 de AISC.":
        "AISC 360-22 (Chapters D, E and J), AISC Manual 16th ed. (Parts 7, 9, 10 and 13) and "
        "AISC Design Guide 29.",
    "Cartela empernada a la viga": "Gusset bolted to the beam",
    "Cartela a la viga": "Gusset to the beam",
    "Cartelas a la viga": "Gussets to the beam",
    "Cartela superior a la viga": "Upper gusset to the beam",
    "Cartela inferior a la viga": "Lower gusset to the beam",
    "Soldada con filetes": "Welded with fillets",
    "Empernada con ángulos dobles": "Bolted with double angles",
    "Pernos: diámetro de los pernos": "Bolts: diameter",
    "Pernos: grado de los pernos": "Bolts: grade",
    "Pernos: rosca": "Bolts: threads",
    "Pernos: cantidad por línea": "Bolts: number per line",
    "Pernos: líneas": "Bolts: lines",
    "Pernos: paso": "Bolts: pitch",
    "Pernos: entre líneas": "Bolts: between lines",
    "Pernos: del primero al extremo del arriostre": "Bolts: from the first one to the brace end",
    "HSS: filete en la ranura": "HSS: fillet in the slot",
    "Cuatro filetes: a la cartela o, si es empernado, a su placa":
        "Four fillets: to the gusset or, when it is bolted, to its plate",
    "Ancho de la ranura menos el espesor de la cartela o de la placa":
        "Width of the slot minus the thickness of the gusset or of the plate",
    "HSS empernado: espesor de la placa": "Bolted HSS: plate thickness",
    "HSS empernado: ancho de la placa": "Bolted HSS: plate width",
    "HSS empernado: del último perno al tubo": "Bolted HSS: from the last bolt to the tube",
    "Va soldada en la ranura del tubo y empernada a un lado de la cartela":
        "Welded in the slot of the tube and bolted to one side of the gusset",
    "Más que la altura del tubo, para que quepan los filetes":
        "More than the height of the tube, so that the fillets fit",
    "Unión a la viga": "Connection to the beam",
    "Ángulos a la viga: pernos por línea": "Angles on the beam: bolts per line",
    "Ángulos a la viga: desde la cara de la columna": "Angles on the beam: from the column face",
    "Ángulos a la viga: holgura bajo la cartela": "Angles on the beam: gap under the gusset",
    "Entre el borde de la cartela y el ala de la viga":
        "Between the edge of the gusset and the beam flange",
    "Si no, la cartela solo se une a la viga (caso especial 3)":
        "If not, the gusset is connected only to the beam (Special Case 3)",
    "Espesor de los ángulos": "Thickness of the angles",
    "Del ala de la viga a los pernos de la cartela (a)":
        "From the beam flange to the bolts of the gusset (a)",
    "De los pernos de la cartela al borde (l_eh)":
        "From the bolts of the gusset to the edge (l_eh)",
    "Del ángulo; el borde de la cartela queda a la distancia a menos la holgura":
        "Of the angle; the edge of the gusset is at the distance a minus the gap",
    "Gramil en el ala de la viga": "Gage on the beam flange",
    "Entre las dos líneas de pernos del ala, a cada lado del alma":
        "Between the two bolt lines of the flange, one on each side of the web",
    "Ala del ángulo sobre la viga": "Leg of the angle on the beam",
    "Ángulos dobles sobre el ala de la viga. Usa los pernos de «Cartela a la columna»; la "
    "cantidad y el inicio se dan en cada cartela.":
        "Double angles on the beam flange. They use the bolts of “Gusset to the column”; their "
        "number and start are given in each gusset.",
    "{t}, {grade}; {length} en la viga × {height} en la columna":
        "{t}, {grade}; {length} on the beam × {height} on the column",
    "; filetes de {w} a la viga": "; {w} fillets to the beam",
    "; {n} pernos a los ángulos de la viga, desde {start} de la columna y a {gap} del ala":
        "; {n} bolts to the angles of the beam, from {start} of the column and {gap} off the "
        "flange",
    "; placa de {t} × {b} soldada en su ranura con 4 filetes de {w} × {l}, el tubo a {free} del "
    "último perno":
        "; plate {t} × {b} welded in its slot with 4 fillets of {w} × {l}, the tube {free} from "
        "the last bolt",
    "ángulos dobles de {t}, ala a la viga {leg}, gramil {gage}; pernos de {bolt} a {s}, a {a} "
    "del ala de la viga":
        "double angles {t} thick, leg on the beam {leg}, gage {gage}; bolts {bolt} at {s}, {a} "
        "from the beam flange",
    "una cartela unida solo a la viga, en el ala de la columna, necesita la viga con alas CJP "
    "(caso especial 3 de la Parte 13 del Manual)":
        "a gusset connected only to the beam, at the column flange, needs a beam with CJP "
        "flanges (Special Case 3 of Part 13 of the Manual)",
    "los ángulos de la cartela sobre la viga deben empezar después del extremo de la viga, fuera "
    "de las alas de la columna":
        "the angles of the gusset on the beam must start after the end of the beam, outside the "
        "column flanges",
    "los ángulos de la cartela sobre la viga empiezan antes del extremo de la viga":
        "the angles of the gusset on the beam start before the end of the beam",
    "el arriostre empernado lleva 1 o 2 líneas de pernos": "a bolted brace has 1 or 2 bolt lines",
    "placa del HSS": "plate of the HSS",
    "pernos a la viga": "bolts to the beam",
    "FEM: perno más exigido de la cartela a los ángulos de la viga":
        "FEM: most loaded bolt of the gusset to the angles of the beam",
    "FEM: cortante del perno más exigido del ala de la viga":
        "FEM: shear of the most loaded bolt of the beam flange",
    "FEM: tracción (con palanca) y cortante del perno más exigido del ala de la viga":
        "FEM: tension (with prying) and shear of the most loaded bolt of the beam flange",
    "FEM: filetes del arriostre a la cartela o a su placa":
        "FEM: fillets of the brace to the gusset or to its plate",
    "FEM: deformación plástica de la placa del HSS": "FEM: plastic strain of the plate of the HSS",
    "Agregue pernos entre la cartela y los ángulos de la viga, o use un diámetro o grado mayor.":
        "Add bolts between the gusset and the angles of the beam, or use a larger diameter or "
        "grade.",
    "Use ángulos más gruesos o un gramil menor en el ala de la viga, o agregue pernos: el efecto "
    "palanca suma tracción.":
        "Use thicker angles or a smaller gage on the beam flange, or add bolts: prying adds "
        "tension.",
    "Agregue pernos entre los ángulos y el ala de la viga, o use un diámetro o grado mayor.":
        "Add bolts between the angles and the beam flange, or use a larger diameter or grade.",
    "Aumente el espesor o el ancho de la placa del HSS: la excentricidad la dobla.":
        "Increase the thickness or the width of the plate of the HSS: the eccentricity bends it.",
    "Aumente el espesor o el ancho de la placa del HSS, o acerque el último perno al tubo: la "
    "excentricidad con la cartela la dobla.":
        "Increase the thickness or the width of the plate of the HSS, or move the last bolt "
        "closer to the tube: the eccentricity with the gusset bends it.",
    "Aumente el espesor de la cartela o acerque la punta del arriostre a la esquina: la fuerza "
    "del HSS empernado a un lado también la dobla.":
        "Increase the thickness of the gusset or move the end of the brace closer to the corner: "
        "the force of the HSS bolted to one side bends it too.",
    "Aumente el ancho de la placa del HSS: sus filetes deben caber a los dos lados del tubo.":
        "Increase the width of the plate of the HSS: its fillets must fit on both sides of the "
        "tube.",
    "Aumente el espesor de la placa del HSS o la separación y las distancias al borde de sus "
    "pernos.":
        "Increase the thickness of the plate of the HSS or the spacing and edge distances of its "
        "bolts.",
    "Aumente el espesor o el ancho de la placa del HSS.":
        "Increase the thickness or the width of the plate of the HSS.",
    "Agregue pernos al arriostre, use un diámetro mayor o aumente el espesor de la placa del HSS.":
        "Add bolts to the brace, use a larger diameter or increase the thickness of the plate of "
        "the HSS.",
    "Separe las líneas de pernos del arriostre al menos 2⅔ d, mejor 3 d.":
        "Space the bolt lines of the brace at least 2⅔ d, better 3 d.",
    "Aleje el tubo de la cartela: aumente la distancia del último perno al tubo o reduzca lo que "
    "la cartela sobresale de los pernos.":
        "Move the tube away from the gusset: increase the distance from the last bolt to the "
        "tube or reduce what the gusset extends beyond the bolts.",
    "El arriostre choca con los ángulos de la viga: aleje su punta, acerque los ángulos a la "
    "columna o cambie el ángulo.":
        "The brace hits the angles of the beam: move its end away, move the angles closer to the "
        "column or change the angle.",
    "Los ángulos de la viga chocan con la placa o los ángulos de la columna: empiece los ángulos "
    "de la viga más lejos de la columna o suba los de la columna.":
        "The angles of the beam hit the plate or the angles of the column: start the angles of "
        "the beam farther from the column or raise those of the column.",
    "Aumente la distancia a de los pernos al ala de la viga, reduzca la holgura bajo la cartela "
    "o alargue la cartela.":
        "Increase the distance a from the bolts to the beam flange, reduce the gap under the "
        "gusset or lengthen the gusset.",
    "Aumente el espesor o el largo de la cartela, o agregue pernos a los ángulos de la viga.":
        "Increase the thickness or the length of the gusset, or add bolts to the angles of the "
        "beam.",
    "El ala de la viga es delgada para la tracción de los pernos: reduzca el gramil, agregue "
    "pernos o use una viga de ala más gruesa.":
        "The beam flange is thin for the tension of the bolts: reduce the gage, add bolts or use "
        "a beam with a thicker flange.",
    "Reduzca el gramil de los ángulos de la viga, use un ala mayor en los ángulos o una viga de "
    "ala más ancha.":
        "Reduce the gage of the angles of the beam, use a longer leg in the angles or a beam "
        "with a wider flange.",
    "Aumente el gramil de los ángulos de la viga: sus pernos no caben junto al alma de la viga.":
        "Increase the gage of the angles of the beam: their bolts do not fit next to the beam "
        "web.",
    "Alargue la cartela sobre la viga o acerque los ángulos a la columna.":
        "Lengthen the gusset on the beam or move the angles closer to the column.",
    "Placa del HSS centrada en su ranura y soldada en taller con cuatro filetes del largo "
    "completo; en obra va empernada al lado de la cartela que indica el modelo, con los pernos "
    "al menos ajustados y las caras en contacto.":
        "Plate of the HSS centered in its slot and shop welded with four full-length fillets; on "
        "site it is bolted to the side of the gusset shown in the model, with the bolts at least "
        "snug-tight and the faces in contact.",
    "Ángulos de la viga apretados primero contra el ala de la viga y luego contra la cartela; la "
    "holgura bajo la cartela queda libre, sin soldadura. Pernos del ala pretensados si la fuerza "
    "se invierte.":
        "Angles of the beam tightened first against the beam flange and then against the gusset; "
        "the gap under the gusset stays free, without a weld. Pretensioned bolts in the flange "
        "when the force reverses.",
    "Uno o dos arriostres (HSS o PIPE ranurado y soldado, o empernado con una placa; ángulo "
    "sencillo o doble empernado) en un lado de la columna, en el plano de la viga y la columna. "
    "La resistencia de los arriostres a compresión, y la de la viga y la columna como miembros, "
    "van en el análisis global.":
        "One or two braces (HSS or PIPE, slotted and welded, or bolted with a plate; bolted "
        "single or double angle) on one side of the column, in the plane of the beam and the "
        "column. The compressive strength of the braces, and that of the beam and the column as "
        "members, belong to the global analysis.",
    "Cartela empernada a la viga: los agujeros del ala reducen la resistencia a flexión de la "
    "viga (§F13.1), que debe revisarse en su diseño.":
        "Gusset bolted to the beam: the holes of the flange reduce the flexural strength of the "
        "beam (§F13.1), which must be checked in its design.",
    "HSS empernado a un lado de la cartela: la excentricidad entre la placa y la cartela se "
    "reparte entre las dos según su rigidez y dobla a ambas a compresión; a tracción esa flexión "
    "solo entra en el modelo CalculiX. Para arriostres que deben pandear en un sismo (SCBF) "
    "prefiera el HSS soldado a la cartela, sin excentricidad.":
        "HSS bolted to one side of the gusset: the eccentricity between the plate and the gusset "
        "is shared by both according to their stiffness and bends them in compression; in tension "
        "that bending is only in the CalculiX model. For braces that must buckle in an "
        "earthquake (SCBF) prefer the HSS welded to the gusset, without eccentricity.",
}


_BRACING_SEISMIC: dict[str, str] = {
    "Giro antes de una rotura ({limit}), sin contar los filetes de las cartelas":
        "Rotation before a failure ({limit}), without the fillets of the gussets",
    "deformación plástica límite de una pieza":
        "limit plastic strain of a part",
    "pérdida de resistencia":
        "loss of strength",
    "giro requerido, 0.025 rad":
        "required rotation, 0.025 rad",
    "Sismo":
        "Seismic",
    "FEM: giro de la unión antes de una rotura":
        "FEM: rotation of the joint before a failure",
    "FEM: giro de la unión antes de una rotura, en el otro sentido":
        "FEM: rotation of the joint before a failure, in the other direction",
    "Curva momento-giro en el otro sentido":
        "Moment-rotation curve in the other direction",
    "; placas de refuerzo de {t} × {w} × {l} con filetes de {f}":
        "; reinforcing plates {t} × {w} × {l} with {f} fillets",
    "; barras de refuerzo a 90° de la ranura de {t} × {w} × {l} con filetes de {f}":
        "; reinforcing bars 90° from the slot, {t} × {w} × {l} with {f} fillets",
    "placas de refuerzo":
        "reinforcing plates",
    "pórtico arriostrado concéntrico ordinario, OCBF (§F1)":
        "ordinary concentrically braced frame, OCBF (§F1)",
    "pórtico arriostrado concéntrico especial, SCBF (§F2)":
        "special concentrically braced frame, SCBF (§F2)",
    "Lineal, 2t":
        "Linear, 2t",
    "Elíptica, 8t":
        "Elliptical, 8t",
    "Diseño sísmico según AISC 341-22: {system}. Combinaciones con las fuerzas de capacidad de "
    "los arriostres, entre α_s (1.0 LRFD, 1.5 ASD): {names}. ":
        "Seismic design to AISC 341-22: {system}. Combinations with the capacity forces of the "
        "braces, over α_s (1.0 LRFD, 1.5 ASD): {names}. ",
    "Cada arriostre llega a su resistencia esperada en el sentido del sismo; en el análisis "
    "(b), el que va a compresión queda en su resistencia después del pandeo. ":
        "Every brace reaches its expected strength in the direction of the earthquake; in "
        "analysis (b), the one in compression stays at its strength after buckling. ",
    "La fuerza de cada arriostre se limita a su resistencia esperada. ":
        "The force of every brace is limited to its expected strength. ",
    "La viga equilibra el cambio de fuerza de los arriostres: la fuerza horizontal que el nudo "
    "pasa a la columna es la de la combinación (interpretación del programa).":
        "The beam balances the change in the brace forces: the horizontal force that the joint "
        "passes to the column is that of the combination (interpretation of the program).",
    "Tracción esperada":
        "Expected tension",
    "Compresión esperada":
        "Expected compression",
    "Después del pandeo":
        "After buckling",
    "Sin el largo del arriostre, su compresión esperada se toma igual a la fluencia y su "
    "esbeltez no se verifica.":
        "Without the length of the brace, its expected compression is taken as its yielding "
        "force and its slenderness is not checked.",
    "Falta comprobar el giro de 0.025 rad de la unión (§F2.6b(a)): resuelva las curvas "
    "momento-giro con CalculiX.":
        "The 0.025 rad rotation of the joint (§F2.6b(a)) is still to be checked: solve the "
        "moment-rotation curves with CalculiX.",
    "AISC 360-22 (Capítulos D, E y J), AISC 341-22 (Capítulo F), Manual AISC 16.ª ed. (Partes "
    "7, 9, 10 y 13) y Guía de Diseño 29 de AISC.":
        "AISC 360-22 (Chapters D, E and J), AISC 341-22 (Chapter F), AISC Manual 16th ed. "
        "(Parts 7, 9, 10 and 13) and AISC Design Guide 29.",
    "Ordinario, OCBF (AISC 341-22 §F1)":
        "Ordinary, OCBF (AISC 341-22 §F1)",
    "Especial, SCBF (AISC 341-22 §F2)":
        "Special, SCBF (AISC 341-22 §F2)",
    "Refuerzo: espesor de cada placa":
        "Reinforcement: thickness of each plate",
    "Refuerzo: ancho de cada placa":
        "Reinforcement: width of each plate",
    "Refuerzo: largo hacia la cartela":
        "Reinforcement: length towards the gusset",
    "Refuerzo: largo hacia el arriostre":
        "Reinforcement: length towards the brace",
    "Refuerzo: filete de las placas":
        "Reinforcement: fillet of the plates",
    "Sismo: largo del arriostre":
        "Seismic: length of the brace",
    "Sismo: K del arriostre":
        "Seismic: K of the brace",
    "Vacío: sin placas. En HSS rectangulares, una en cada cara paralela a la cartela; en HSS "
    "redondos, una barra a cada lado, a 90° de la ranura; en ángulos, una sobre cada ala "
    "saliente":
        "Empty: no plates. In rectangular HSS, one on each face parallel to the gusset; in "
        "round HSS, one bar on each side, 90° from the slot; in angles, one on each "
        "outstanding leg",
    "Desde el fin de la ranura o el último perno":
        "From the end of the slot or the last bolt",
    "Desde la sección reducida (fin de la soldadura o último perno)":
        "From the reduced section (end of the weld or last bolt)",
    "De extremo a extremo. Vacío: la compresión esperada se toma igual a la fluencia":
        "End to end. Empty: the expected compression is taken as the yielding force",
    "Pórtico arriostrado":
        "Braced frame",
    "Zona libre de la cartela":
        "Free zone of the gusset",
    "Luz libre de la viga":
        "Clear span of the beam",
    "Agrega las fuerzas de capacidad de los arriostres y los requisitos de la unión":
        "Adds the capacity forces of the braces and the requirements of the joint",
    "Para que el extremo del arriostre gire fuera del plano (SCBF)":
        "So that the end of the brace can rotate out of plane (SCBF)",
    "SCBF con alas CJP al ala de la columna: corte de las rótulas de la viga":
        "SCBF with CJP flanges to the column flange: shear of the beam hinges",
    "Necesita un caso de carga de tipo E y, en OCBF, combinaciones con sobrerresistencia (Ω0). "
    "El largo y el refuerzo se dan en cada arriostre.":
        "It needs a load case of type E and, for an OCBF, combinations with overstrength (Ω0). "
        "The length and the reinforcement are given in each brace.",
    "La unión se rompe antes de girar lo que pide AISC 341: aleje los pernos del borde de la "
    "viga y de la cartela, use placas o ángulos más delgados y largos hasta el primer perno, o "
    "filetes más grandes; la otra opción es la viga con alas CJP.":
        "The joint fails before the rotation that AISC 341 asks for: move the bolts away from "
        "the edge of the beam and of the gusset, use thinner plates or angles with more length "
        "to the first bolt, or larger fillets; the other option is the beam with CJP flanges.",
    "Use placas de refuerzo de un acero con F_y igual o mayor que el del arriostre.":
        "Use reinforcing plates of a steel with F_y equal to or greater than that of the brace.",
    "Use placas de refuerzo más angostas: deben caber con sus filetes en la parte plana de la "
    "cara del arriostre. En un HSS redondo, use barras más angostas y gruesas.":
        "Use narrower reinforcing plates: they must fit with their fillets on the flat part of "
        "the face of the brace. In a round HSS, use narrower and thicker bars.",
    "Alargue las placas de refuerzo a los dos lados de la sección reducida o aumente su filete.":
        "Lengthen the reinforcing plates on both sides of the reduced section or increase their "
        "fillet.",
    "Agregue placas de refuerzo en la sección reducida del arriostre, o aumente su espesor o su "
    "ancho.":
        "Add reinforcing plates at the reduced section of the brace, or increase their "
        "thickness or width.",
    "Use un perfil de arriostre de paredes más gruesas (menor relación ancho a espesor).":
        "Use a brace shape with thicker walls (lower width-to-thickness ratio).",
    "Use un arriostre de mayor radio de giro o más corto.":
        "Use a brace with a larger radius of gyration or a shorter one.",
    "Agrande la cartela, aleje la punta del arriostre de la esquina o use la zona libre "
    "elíptica: la cartela debe poder doblarse fuera del plano sin que la viga, la columna o las "
    "placas la sujeten.":
        "Enlarge the gusset, move the end of the brace away from the corner or use the "
        "elliptical free zone: the gusset must be able to bend out of plane without being held "
        "by the beam, the column or the plates.",
    "Aumente el filete de la cartela para que sea más resistente que la cartela, o use una "
    "cartela más delgada.":
        "Increase the fillet of the gusset so that it is stronger than the gusset, or use a "
        "thinner gusset.",
    "Aleje la viga y la cartela de la columna (separación) o acorte el alto de la unión: al "
    "girar 0.025 rad no deben tocarse.":
        "Move the beam and the gusset away from the column (setback) or shorten the height of "
        "the joint: they must not touch when it rotates 0.025 rad.",
    "Aumente el filete de la placa del alma a la columna.":
        "Increase the fillet of the web plate to the column.",
    "Aumente el espesor o el alto de la placa del alma: debe tomar el cortante de las rótulas "
    "de la viga junto con la fuerza horizontal.":
        "Increase the thickness or the height of the web plate: it must take the shear of the "
        "beam hinges together with the horizontal force.",
    "Agregue filas de pernos o use un diámetro o grado mayor en la placa del alma.":
        "Add bolt rows or use a larger diameter or grade in the web plate.",
    "Soldaduras del sistema sísmico con metal de aporte de tenacidad garantizada (AISC 341-22 "
    "§A3.4a, AWS D1.8).":
        "Welds of the seismic system with filler metal of guaranteed toughness (AISC 341-22 "
        "§A3.4a, AWS D1.8).",
    "Soldaduras de penetración completa de las alas de la viga: de demanda crítica (AISC 341-22 "
    "§F2.6a).":
        "Complete joint penetration welds of the beam flanges: demand critical (AISC 341-22 "
        "§F2.6a).",
    "Zonas protegidas sin soldaduras, taladros ni fijaciones ajenas (AISC 341-22 §F2.5c): el "
    "cuarto central del arriostre, un tramo junto a cada unión igual a su dimensión en el plano "
    "de pandeo, y las cartelas y sus uniones.":
        "Protected zones without unrelated welds, holes or attachments (AISC 341-22 §F2.5c): "
        "the middle quarter of the brace, a length next to each connection equal to its "
        "dimension in the plane of buckling, and the gussets and their connections.",
    "Losa y protección contra el fuego separadas de la zona libre de la cartela, para que pueda "
    "doblarse fuera del plano.":
        "Slab and fireproofing kept apart from the free zone of the gusset, so that it can bend "
        "out of plane.",
    "Placas de refuerzo del arriostre soldadas con filete en sus dos bordes largos, centradas "
    "en la sección reducida, antes del montaje.":
        "Reinforcing plates of the brace fillet welded along their two long edges, at the "
        "reduced section, before erection.",
    "Barras de refuerzo de los HSS redondos soldadas con filete en sus dos bordes largos, a 90° "
    "de la ranura, antes del montaje. Donde la separación entre el borde de la barra y el tubo "
    "pase de 1/16 in, el filete ya descuenta esa separación en el cálculo.":
        "Reinforcing bars of the round HSS fillet welded along their two long edges, 90° from "
        "the slot, before erection. Where the gap between the edge of the bar and the tube is "
        "more than 1/16 in, the calculation already takes it off the fillet.",
    "Requisitos sísmicos de AISC 341-22 para la unión. Fuera del alcance: las fuerzas de "
    "capacidad en el análisis de la viga y la columna, la esbeltez de esos miembros, la "
    "relación ancho a espesor de sus perfiles, el empalme de la columna y el arriostramiento "
    "lateral de la viga.":
        "Seismic requirements of AISC 341-22 for the joint. Outside the scope: the capacity "
        "forces in the analysis of the beam and the column, the slenderness of those members, "
        "the width-to-thickness ratio of their shapes, the column splice and the lateral "
        "bracing of the beam.",
    "Con la viga de alas CJP, el momento que sus rótulas o el pórtico llevan a la columna se "
    "verifica solo con las fórmulas, no en el modelo CalculiX.":
        "With the CJP flange beam, the moment that its hinges or the frame bring to the column "
        "is checked only with the formulas, not in the CalculiX model.",
    "Sin requisitos sísmicos (AISC 341): para un pórtico arriostrado concéntrico ordinario o "
    "especial (OCBF, SCBF) elija el sistema en la página Sismo.":
        "Without seismic requirements (AISC 341): for an ordinary or special concentrically "
        "braced frame (OCBF, SCBF) choose the system on the Seismic page.",
}

_BRACING_FEM: dict[str, str] = {
    "Casos de carga de servicio. P1 y P2: fuerza de los arriostres superior e inferior "
    "(tracción positiva, compresión negativa). En el extremo de la viga: V reacción "
    "(hacia arriba sobre la viga), N fuerza axial de la viga más allá de las cartelas "
    "(tracción positiva) y M momento (solo con alas CJP; positivo con el ala superior en "
    "tracción). Vc y Nc: cortante y fuerza axial de la columna en la unión. Las "
    "combinaciones ASCE 7 (LRFD o ASD) se generan de los tipos, con el viento y el sismo "
    "en los dos sentidos. Un número sin unidad se toma en las unidades del proyecto.":
        "Service load cases. P1 and P2: force of the upper and lower braces (tension "
        "positive, compression negative). At the end of the beam: V reaction (upward on "
        "the beam), N axial force of the beam beyond the gussets (tension positive) and "
        "M moment (only with CJP flanges; positive with the top flange in tension). Vc "
        "and Nc: shear and axial force of the column at the joint. The ASCE 7 "
        "combinations (LRFD or ASD) are generated from the types, with wind and seismic "
        "in both directions. A number without a unit is taken in the project units.",
    "Cartelas soldadas a la columna y a la viga, y viga con alas soldadas con "
    "penetración completa (CJP), en una unión de momento. Cálculo analítico AISC 360-22, "
    "Manual 16.ª ed. Partes 12 y 13 y Guía de Diseño 29, y modelo CalculiX.":
        "Gussets welded to the column and the beam, and beam with complete penetration "
        "(CJP) flange welds, in a moment joint. Analytic design to AISC 360-22, Manual "
        "16th ed. Parts 12 and 13 and Design Guide 29, and CalculiX model.",
    "Uno o dos arriostres con cartela y viga unidas al alma de la columna, con placas "
    "simples, ángulos dobles o soldadura. Cálculo analítico AISC 360-22, Manual 16.ª ed. "
    "Parte 13 y Guía de Diseño 29, y modelo CalculiX.":
        "One or two braces with the gusset and the beam connected to the column web, "
        "with single plates, double angles or welds. Analytic design to AISC 360-22, "
        "Manual 16th ed. Part 13 and Design Guide 29, and CalculiX model.",
    "En el alma de la columna, la flexión del alma por la fuerza normal de cada unión se "
    "verifica con líneas de fluencia, una unión a la vez, salvo que otra igual del otro "
    "lado la equilibre: entonces el modelo CalculiX tampoco deja que el alma se doble.":
        "At the column web, the bending of the web under the normal force of each "
        "connection is checked with yield lines, one connection at a time, unless an "
        "equal one on the other side balances it: then the CalculiX model does not let "
        "the web bend either.",
    "P1 y P2 son las fuerzas de los arriostres superior e inferior (tracción positiva); "
    "V la reacción de la viga en su extremo (hacia arriba sobre la viga), N la fuerza "
    "axial de la viga más allá de las cartelas (tracción positiva), M el momento de la "
    "viga (solo con alas CJP; positivo con el ala superior en tracción), y Vc y Nc el "
    "cortante y la fuerza axial de la columna en la unión.":
        "P1 and P2 are the forces of the upper and lower braces (tension positive); V "
        "the reaction at the end of the beam (upward on the beam), N the axial force of "
        "the beam beyond the gussets (tension positive), M the moment of the beam (only "
        "with CJP flanges; positive with the top flange in tension), and Vc and Nc the "
        "shear and axial force of the column at the joint.",
    "Calcula las verificaciones de AISC 360-22 (Capítulos D, E y J), del Manual (Partes "
    "7, 9, 10 y 13) y de la Guía de Diseño 29 para todas las combinaciones y la "
    "disposición, y resuelve con CalculiX las combinaciones marcadas en Cargas y las "
    "curvas":
        "Runs the checks of AISC 360-22 (Chapters D, E and J), the Manual (Parts 7, 9, "
        "10 and 13) and Design Guide 29 for every combination and the layout, and solves "
        "with CalculiX the combinations ticked in Loads and the curves",
    "Modelo CalculiX: tramos de la columna, de la viga y de los arriostres; pernos sin "
    "holgura en los agujeros y sin fricción; soldaduras CJP tan resistentes como el ala "
    "de la viga; cartelas con una curvatura inicial fuera del plano de 1/200 de su "
    "longitud libre, al menos 2 mm; extremo del arriostre libre de moverse a un lado, "
    "pero no de girar fuera del plano. El cortante de la columna (Vc) solo entra en el "
    "cálculo analítico.":
        "CalculiX model: segments of the column, the beam and the braces; bolts without "
        "clearance in the holes and without friction; CJP welds as strong as the beam "
        "flange; gussets with an initial out-of-plane bow of 1/200 of their unsupported "
        "length, at least 2 mm; brace end free to move sideways but not to turn out of "
        "plane. The column shear (Vc) only enters the analytic calculation.",
    "Viga a la columna: momento M":
        "Beam to the column: moment M",
    "FEM: filetes de la cartela a la columna":
        "FEM: fillets of the gusset to the column",
    "FEM: filetes de las placas de conexión a la columna":
        "FEM: fillets of the connection plates to the column",
    "Aumente el filete de la cartela a la columna o el alto de la cartela.":
        "Increase the fillet of the gusset to the column or the height of the gusset.",
    "Aumente el filete de las placas de conexión a las alas de la columna.":
        "Increase the fillet of the connection plates to the column flanges.",
    "primer perno en su deformación última":
        "first bolt at its ultimate deformation",
    "primer filete en su resistencia nominal":
        "first fillet at its nominal strength",
    "pandeo de la cartela":
        "gusset buckling",
    "resistencia máxima":
        "maximum strength",
    "Curva del arriostre superior en tracción":
        "Curve of the upper brace in tension",
    "Curva del arriostre superior en compresión":
        "Curve of the upper brace in compression",
    "Curva del arriostre inferior en tracción":
        "Curve of the lower brace in tension",
    "Curva del arriostre inferior en compresión":
        "Curve of the lower brace in compression",
    "rígida":
        "rigid",
    "Límite":
        "Limit",
    "Desplazamiento en P_u":
        "Displacement at P_u",
    "Rigidez K_i":
        "Stiffness K_i",
    "Desplazamiento lateral final":
        "Final sideways displacement",
    "Curvas fuerza-desplazamiento de los arriostres":
        "Force-displacement curves of the braces",
    "Cada arriostre, solo, tirado y empujado hasta pasar la resistencia de la unión, sin "
    "factores: describe el comportamiento, no la resistencia de diseño. El "
    "desplazamiento es el de la unión: descuenta el alargamiento elástico del tramo de "
    "arriostre y el movimiento de la columna. K_i (la secante a un tercio de P_u) da el "
    "resorte axial de la unión para el modelo de la estructura.":
        "Each brace alone, pulled and pushed until it passes the strength of the joint, "
        "without factors: it describes the behavior, not the design strength. The "
        "displacement is that of the joint: it leaves out the elastic stretch of the "
        "brace segment and the motion of the column. K_i (the secant at a third of P_u) "
        "gives the axial spring of the joint for the model of the structure.",
    "Momento plástico de la viga M_p = F_y Z":
        "Plastic moment of the beam M_p = F_y Z",
    "Giro en M_u":
        "Rotation at M_u",
    "Rigidez inicial K_i (secante a M_u/3)":
        "Initial stiffness K_i (secant at M_u/3)",
    "Rígida (K_i L / EI ≥ 20) con vigas de más de":
        "Rigid (K_i L / EI ≥ 20) with beams longer than",
    "Simple (K_i L / EI ≤ 2) con vigas de menos de":
        "Simple (K_i L / EI ≤ 2) with beams shorter than",
    "Giro de la viga respecto a la columna bajo momento puro, con los arriostres libres "
    "y sin factores. Las cartelas rigidizan la esquina: aunque la unión de la viga sea "
    "de cortante, el nudo toma momento cuando el pórtico se deforma. El giro descuenta "
    "la flexión elástica del tramo de viga.":
        "Rotation of the beam relative to the column under pure moment, with free braces "
        "and without factors. The gussets stiffen the corner: even when the beam has a "
        "shear connection, the joint takes moment when the frame deforms. The rotation "
        "leaves out the elastic bending of the beam segment.",
    "Una curva que se detuvo antes del final previsto termina en el último incremento "
    "resuelto.":
        "A curve that stopped before its planned end finishes at the last solved "
        "increment.",
    "momento plástico de la viga M_p":
        "plastic moment of the beam M_p",
    "fluencia del arriostre F_y A_g":
        "yielding of the brace F_y A_g",
    "Giro de la viga respecto a la columna [mrad]":
        "Rotation of the beam relative to the column [mrad]",
    "Desplazamiento de la unión en el eje del arriostre [mm]":
        "Displacement of the joint along the brace [mm]",
    "Fuerza del arriostre, tracción + [{unit}]":
        "Brace force, tension + [{unit}]",
    "Deformación plástica equivalente: máx. {g} % en las cartelas, {p} % en las placas o "
    "ángulos, {a} % en los arriostres":
        "Equivalent plastic strain: max. {g} % in the gussets, {p} % in the plates or "
        "angles, {a} % in the braces",
    "Presión de contacto: máx. {p} MPa":
        "Contact pressure: max. {p} MPa",
    "Cartela superior a la viga: cortante H_b":
        "Upper gusset to the beam: shear H_b",
    "El método de fuerzas uniformes es un reparto admisible, no el elástico: el FEM "
    "reparte según la rigidez de cada borde. Las dos columnas equilibran la misma fuerza "
    "del arriostre y cada una entra en sus propias verificaciones.":
        "The uniform force method is an admissible distribution, not the elastic one: "
        "the FEM distributes by the stiffness of each edge. Both columns balance the "
        "same brace force and each one enters its own checks.",
    "Deformación plástica máxima":
        "Largest plastic strain",
    "Fuerza en cada borde":
        "Force on each edge",
    "Fuerzas uniformes (Manual, Parte 13)":
        "Uniform force method (Manual, Part 13)",
    "FEM: perno más exigido del arriostre":
        "FEM: most loaded bolt of the brace",
    "FEM: filetes del arriostre a la cartela":
        "FEM: fillets of the brace to the gusset",
    "FEM: perno más exigido de la placa o los ángulos":
        "FEM: most loaded bolt of the plate or angles",
    "FEM: filetes de la placa a la columna":
        "FEM: fillets of the plate to the column",
    "FEM: cortante del perno más exigido de la columna":
        "FEM: shear of the most loaded bolt of the column",
    "FEM: tracción (con palanca) y cortante del perno más exigido de la columna":
        "FEM: tension (with prying) and shear of the most loaded bolt of the column",
    "FEM: filetes de la cartela a la viga":
        "FEM: fillets of the gusset to the beam",
    "FEM: deformación plástica de la cartela":
        "FEM: plastic strain of the gusset",
    "FEM: deformación plástica de la placa o los ángulos":
        "FEM: plastic strain of the plate or angles",
    "FEM: deformación plástica del arriostre":
        "FEM: plastic strain of the brace",
    "FEM: carga alcanzada (pandeo de la cartela o agotamiento)":
        "FEM: load reached (gusset buckling or exhaustion)",
    "Curvas de la unión":
        "Curves of the joint",
    "Curvas de la unión con CalculiX":
        "Curves of the joint with CalculiX",
    "Fuerza-desplazamiento de cada arriostre en tracción y en compresión, y momento-giro "
    "de la unión: dos modelos más por arriostre y otro del giro":
        "Force-displacement of each brace in tension and compression, and "
        "moment-rotation of the joint: two more models for each brace and another for "
        "the rotation",
    "Curvas":
        "Curves",
    "Curvas fuerza-desplazamiento de los arriostres y momento-giro de la unión":
        "Force-displacement curves of the braces and moment-rotation of the joint",
    "{title}: {n} puntos; máximo {v} ({limit}).":
        "{title}: {n} points; maximum {v} ({limit}).",
    "Momento-giro":
        "Moment-rotation",
    "Hilos, malla y opciones del modelo CalculiX":
        "Threads, mesh and options of the CalculiX model",
    "Además, {n} curvas de la unión (un modelo cada una).":
        "Also, {n} curves of the joint (one model each).",
    "Las curvas se calculan con CalculiX al resolver, si se marcan en Identificación.":
        "The curves are calculated with CalculiX when solving, if ticked in "
        "Identification.",
    " en {s} s. Deformación plástica máxima {p} %.":
        " in {s} s. Largest plastic strain {p} %.",
    "Agregue filas de pernos en la placa o los ángulos, o use un diámetro o grado mayor.":
        "Add rows of bolts in the plate or angles, or use a larger diameter or grade.",
    "Aumente el filete de la placa a la columna.":
        "Increase the fillet of the plate to the column.",
    "Use ángulos más gruesos o un gramil menor, agregue filas o use pernos de mayor "
    "diámetro: el efecto palanca suma tracción.":
        "Use thicker angles or a smaller gage, add rows or use larger bolts: prying adds "
        "tension.",
    "Aumente el espesor de la cartela o agrándela.":
        "Increase the thickness or the size of the gusset.",
    "Aumente el espesor de la placa o de los ángulos.":
        "Increase the thickness of the plate or the angles.",
    "Use un arriostre de más espesor o alargue su unión a la cartela.":
        "Use a thicker brace or lengthen its joint to the gusset.",
    "Alargue la cartela sobre la viga o use una viga de alma más gruesa.":
        "Lengthen the gusset on the beam or use a beam with a thicker web.",
    "Use una columna de ala y alma más gruesas o agregue atiezadores.":
        "Use a column with thicker flange and web or add stiffeners.",
    "El modelo no llegó a toda la carga: revise la verificación del FEM con mayor razón. "
    "Con el arriostre a compresión y un desplazamiento lateral grande es el pandeo de la "
    "cartela: aumente su espesor o acerque la punta del arriostre a la esquina.":
        "The model did not reach the full load: look at the FEM check with the largest "
        "ratio. With the brace in compression and a large sideways displacement it is "
        "gusset buckling: increase its thickness or bring the end of the brace closer to "
        "the corner.",
    "Ángulo sencillo: la excentricidad fuera del plano de la cartela solo entra en el "
    "modelo CalculiX, no en las verificaciones analíticas.":
        "Single angle: the eccentricity out of the plane of the gusset only enters the "
        "CalculiX model, not the analytic checks.",
    "Uno o dos arriostres (HSS, L o 2L) con cartela en la unión viga-columna; cartelas y "
    "viga con placas simples empernadas al ala de la columna. Reparto de fuerzas "
    "uniformes. Cálculo analítico AISC 360-22, Manual 16.ª ed. Parte 13 y Guía de Diseño "
    "29, y modelo CalculiX.":
        "One or two braces (HSS, L or 2L) with a gusset at the beam-column joint; "
        "gussets and beam with single plates bolted at the column flange. Uniform force "
        "method. Analytic design to AISC 360-22, Manual 16th ed. Part 13 and Design "
        "Guide 29, and CalculiX model.",
    "Uno o dos arriostres con cartela en la unión viga-columna; cartelas y viga con "
    "ángulos dobles empernados al ala de la columna. Cálculo analítico AISC 360-22, "
    "Manual 16.ª ed. Parte 13 y Guía de Diseño 29, y modelo CalculiX.":
        "One or two braces with a gusset at the beam-column joint; gussets and beam with "
        "double angles bolted to the column flange. Analytic design to AISC 360-22, "
        "Manual 16th ed. Part 13 and Design Guide 29, and CalculiX model.",
    "Cartela superior a la viga: normal V_b":
        "Upper gusset to the beam: normal V_b",
    "Cartela superior a la viga: momento M_b":
        "Upper gusset to the beam: moment M_b",
    "Cartela superior a la columna: cortante V_c":
        "Upper gusset to the column: shear V_c",
    "Cartela superior a la columna: normal H_c":
        "Upper gusset to the column: normal H_c",
    "Cartela superior a la columna: momento M_c":
        "Upper gusset to the column: moment M_c",
    "Arriostre superior: desplazamiento en su eje":
        "Upper brace: displacement along its axis",
    "Arriostre superior: desplazamiento fuera del plano":
        "Upper brace: out-of-plane displacement",
    "Cartela inferior a la viga: cortante H_b":
        "Lower gusset to the beam: shear H_b",
    "Cartela inferior a la viga: normal V_b":
        "Lower gusset to the beam: normal V_b",
    "Cartela inferior a la viga: momento M_b":
        "Lower gusset to the beam: moment M_b",
    "Cartela inferior a la columna: cortante V_c":
        "Lower gusset to the column: shear V_c",
    "Cartela inferior a la columna: normal H_c":
        "Lower gusset to the column: normal H_c",
    "Cartela inferior a la columna: momento M_c":
        "Lower gusset to the column: moment M_c",
    "Arriostre inferior: desplazamiento en su eje":
        "Lower brace: displacement along its axis",
    "Arriostre inferior: desplazamiento fuera del plano":
        "Lower brace: out-of-plane displacement",
    "Viga a la columna: cortante V":
        "Beam to the column: shear V",
    "Viga a la columna: normal T":
        "Beam to the column: normal T",
}

# -- braces in V, inverted V and two-storey X (openfemconex.chevron_project) ---------------------
_BRACING_W: dict[str, str] = {
    # W-shape braces
    "Soldadas: filete transversal en el extremo":
        "Welded: transverse fillet at the end",
    "Evita que los filetes solo a lo largo reduzcan el área efectiva del arriostre; "
    "su resistencia no se cuenta":
        "It keeps longitudinal fillets alone from reducing the effective area of the "
        "brace; its strength is not counted",
    "al arriostre, filetes de {w} × {l} y uno transversal en su extremo":
        "to the brace, {w} × {l} fillets and a transverse one at its end",
    "; placas de refuerzo de {t} × {w} en la cara exterior de cada ala, desde el "
    "extremo del arriostre hasta {l} después de su último perno, con filetes de {f}":
        "; {t} × {w} reinforcing plates on the outer face of each flange, from the "
        "end of the brace to {l} past its last bolt, with {f} fillets",
    "Agregue placas de refuerzo en la sección reducida del arriostre, o aumente su "
    "espesor o su ancho. En un perfil W, una las alas y el alma con piezas soldadas "
    "que lleven también el filete transversal, o con piezas empernadas y placas de "
    "refuerzo en las alas.":
        "Add reinforcing plates at the reduced section of the brace, or make them "
        "thicker or wider. In a W shape, join the flanges and the web with welded "
        "parts that have the transverse fillet too, or with bolted parts and "
        "reinforcing plates on the flanges.",
    "Use un arriostre W de alma más gruesa (menor relación altura a espesor).":
        "Use a W-shape brace with a thicker web (smaller height-to-thickness ratio).",
    "Placas de refuerzo del arriostre W en la cara exterior de sus alas, perforadas "
    "junto con ellas y soldadas en taller con filete en sus dos bordes largos; los "
    "ángulos van empernados encima.":
        "Reinforcing plates of the W-shape brace on the outer face of its flanges, "
        "drilled together with them and shop welded with fillets along both long "
        "edges; the angles are bolted over them.",
    "Pernos de los arriostres W pretensados, en agujeros estándar o de ranura corta "
    "perpendicular a la fuerza, con superficies de contacto Clase A o mejor (AISC "
    "341-22 §D2.2).":
        "Bolts of the W-shape braces pretensioned, in standard holes or short slots "
        "perpendicular to the force, with Class A or better faying surfaces (AISC "
        "341-22 §D2.2).",
    "Vacío: sin placas. En HSS rectangulares, una en cada cara paralela a la "
    "cartela; en HSS redondos, una barra a cada lado, a 90° de la ranura; en "
    "ángulos, una sobre cada ala saliente; en un W unido por las alas con ángulos "
    "empernados y placas en el alma, una en la cara exterior de cada ala":
        "Empty: no plates. In rectangular HSS, one on each face parallel to the "
        "gusset; in round HSS, one bar on each side, at 90° from the slot; in "
        "angles, one on each outstanding leg; in a W joined at its flanges with "
        "bolted angles and with plates on the web, one on the outer face of each "
        "flange",
    "Perfil W unido por el alma":
        "W shape joined at its web",
    "Perfil W unido por las alas":
        "W shape joined at its flanges",
    "Una T a cada lado":
        "One tee on each side",
    "Dos ángulos a cada lado":
        "Two angles on each side",
    "Empernada":
        "Bolted",
    "Soldada":
        "Welded",
    "Arriostre de perfil W":
        "W-shape brace",
    "Piezas del W superior":
        "Upper W parts",
    "Piezas del W inferior":
        "Lower W parts",
    "Piezas del W inferior derecho":
        "Lower right W parts",
    "Piezas del W inferior izquierdo":
        "Lower left W parts",
    "Piezas del W superior derecho":
        "Upper right W parts",
    "Piezas del W superior izquierdo":
        "Upper left W parts",
    "Del perfil (A500 Gr. C en HSS, A572 Gr. 50 en ángulos, A992 en W)":
        "Of the shape (A500 Gr. C for HSS, A572 Gr. 50 for angles, A992 for W)",
    "HSS rectangular, cuadrado o redondo, o PIPE; un ángulo L del catálogo AISC (se conecta "
    "por su ala mayor); o un W, con el alma en el plano de la cartela":
        "Rectangular, square or round HSS, or PIPE; an L angle of the AISC catalogue "
        "(connected by its longer leg); or a W, with its web in the plane of the gusset",
    "Alma: piezas":
        "Web: parts",
    "Perfil de las piezas":
        "Shape of the parts",
    "Una T (WT, MT o ST) o un ángulo L; en las alas, siempre ángulos":
        "A tee (WT, MT or ST) or an L angle; always angles on the flanges",
    "Acero de las piezas":
        "Steel of the parts",
    "A992 en las T; en los ángulos, el de las placas":
        "A992 for tees; that of the plates for angles",
    "Ángulos: ala larga en la cartela":
        "Angles: long leg on the gusset",
    "Con ángulos de alas desiguales; en las piezas del alma, la que toca el alma":
        "With unequal-leg angles; for the web parts, the leg on the web",
    "Alma: entre las dos líneas de pernos":
        "Web: between the two bolt lines",
    "Alas: del talón a los pernos en la cartela":
        "Flanges: from the heel to the bolts in the gusset",
    "Alas: del talón a los pernos en el ala":
        "Flanges: from the heel to the bolts in the flange",
    "En la cartela: pernos por línea":
        "In the gusset: bolts per line",
    "Los pernos son los del arriostre: diámetro, grado y rosca":
        "The bolts are those of the brace: diameter, grade and threads",
    "En la cartela: paso":
        "In the gusset: pitch",
    "Del último perno al extremo de las piezas":
        "From the last bolt to the end of the parts",
    "De los pernos de la cartela al arriostre":
        "From the bolts of the gusset to the brace",
    "Hasta el extremo del perfil W, que no debe tocar la cartela":
        "To the end of the W shape, which must not touch the gusset",
    "Unión de las piezas al arriostre":
        "Joint of the parts to the brace",
    "En el arriostre: pernos por línea":
        "In the brace: bolts per line",
    "En el arriostre: paso":
        "In the brace: pitch",
    "En el arriostre: del primer perno a su extremo":
        "In the brace: from the first bolt to its end",
    "Soldadas: filete":
        "Welded: fillet",
    "El espesor del relleno entre la pieza y el alma se descuenta del filete":
        "The thickness of the filler between the part and the web is taken off the fillet",
    "Soldadas: largo de cada filete":
        "Welded: length of each fillet",
    "Agregar placas en el alma":
        "Add plates on the web",
    "Con ángulos en las alas: una placa a cada lado del alma toma su parte de la fuerza":
        "With angles on the flanges: a plate on each side of the web takes its share of the "
        "force",
    "Placas del alma: espesor":
        "Web plates: thickness",
    "Placas del alma: ancho":
        "Web plates: width",
    "Placas del alma: pernos por línea":
        "Web plates: bolts per line",
    "Los mismos en la cartela y en el arriostre":
        "The same in the gusset and in the brace",
    "Placas del alma: líneas":
        "Web plates: lines",
    "Placas del alma: entre líneas":
        "Web plates: between lines",
    "Placas del alma soldadas: largo de cada filete":
        "Welded web plates: length of each fillet",
    "El arriostre termina antes de la cartela y estas piezas pasan su fuerza. La punta del "
    "arriostre es aquí el extremo de las piezas.":
        "The brace ends before the gusset and these parts carry its force. The tip of the "
        "brace is here the end of the parts.",
    "las placas del alma no pueden entrar en la cartela más que los ángulos de las alas: "
    "reduzca sus pernos por línea":
        "the web plates cannot reach farther into the gusset than the flange angles: reduce "
        "their bolts per line",
    "al arriostre, filetes de {w} × {l}":
        "to the brace, {w} × {l} fillets",
    "al arriostre, {lines} × {rows} pernos a {pitch}":
        "to the brace, {lines} × {rows} bolts at {pitch}",
    "4 ángulos {section} ({grade}) en las alas: a la cartela, {rows} pernos a {pitch} en cada "
    "uno; {joint}":
        "4 {section} angles ({grade}) on the flanges: to the gusset, {rows} bolts at {pitch} "
        "in each; {joint}",
    "placa de {t} × {b}":
        "{t} × {b} plate",
    "{part} ({grade}) a cada lado del alma: a la cartela, {lines} × {rows} pernos a {pitch}; "
    "{joint}":
        "{part} ({grade}) on each side of the web: to the gusset, {lines} × {rows} bolts at "
        "{pitch}; {joint}",
    "pernos de {bolt}; el arriostre termina a {free} de los pernos de la cartela":
        "{bolt} bolts; the brace ends at {free} from the bolts of the gusset",
    "Agregue pernos entre las piezas y el alma del arriostre, aumente su paso o use un "
    "arriostre de alma más gruesa.":
        "Add bolts between the parts and the web of the brace, increase their pitch or use a "
        "brace with a thicker web.",
    "Agregue pernos a las piezas del alma, use un diámetro mayor o piezas más gruesas.":
        "Add bolts to the web parts, use a larger diameter or thicker parts.",
    "Aumente el paso o la cantidad de los pernos en el alma del arriostre, o use un perfil de "
    "alma más gruesa.":
        "Increase the pitch or the number of bolts in the web of the brace, or use a shape "
        "with a thicker web.",
    "Use piezas del alma más angostas: deben caber entre los filetes de laminación del "
    "arriostre.":
        "Use narrower web parts: they must fit between the fillets of the rolled brace.",
    "Use una T o ángulos más rígidos en el alma, o acerque el arriostre a la cartela.":
        "Use a stiffer tee or angles on the web, or bring the brace closer to the gusset.",
    "Reduzca el filete de las piezas o úselas más gruesas (§J2.2b).":
        "Reduce the fillet of the parts or use thicker ones (§J2.2b).",
    "Reduzca el filete de los ángulos o úselos más gruesos (§J2.2b).":
        "Reduce the fillet of the angles or use thicker ones (§J2.2b).",
    "Alargue o aumente el filete de las piezas del alma; la diferencia de espesor entre la "
    "cartela y el alma se descuenta del filete.":
        "Lengthen or increase the fillet of the web parts; the difference in thickness "
        "between the gusset and the web is taken off the fillet.",
    "Alargue los filetes de las piezas del alma: rige el alma del arriostre o la pieza.":
        "Lengthen the fillets of the web parts: the web of the brace or the part governs.",
    "Agregue pernos por línea en las piezas del alma, o úselas más gruesas o más anchas.":
        "Add bolts per line in the web parts, or use thicker or wider ones.",
    "Use piezas del alma de mayor área o agregue pernos por línea, que mejoran el factor U.":
        "Use web parts with a larger area or add bolts per line, which improve the U factor.",
    "Agregue pernos por línea en los ángulos de las alas, use un diámetro mayor o aumente el "
    "espesor de la cartela.":
        "Add bolts per line in the flange angles, use a larger diameter or increase the "
        "thickness of the gusset.",
    "Aumente el espesor de la cartela o agregue pernos por línea en los ángulos de las alas.":
        "Increase the thickness of the gusset or add bolts per line in the flange angles.",
    "Aumente el espesor de la cartela, agregue pernos por línea en los ángulos de las alas o "
    "agrande la cartela a los lados.":
        "Increase the thickness of the gusset, add bolts per line in the flange angles or "
        "make the gusset wider at the sides.",
    "Agregue pernos entre los ángulos y las alas del arriostre o use un diámetro mayor.":
        "Add bolts between the angles and the flanges of the brace or use a larger diameter.",
    "Agregue pernos por línea en los ángulos de las alas o úselos más gruesos.":
        "Add bolts per line in the flange angles or use thicker ones.",
    "Agregue pernos por línea en las alas del arriostre o aumente su distancia al extremo.":
        "Add bolts per line in the flanges of the brace or increase their distance to the end.",
    "Aleje entre sí los pernos de los ángulos en la cartela y en el ala, con más pernos por "
    "línea o más tramo libre, o reduzca el gramil: así la excentricidad de los ángulos no "
    "cuenta.":
        "Move the bolts of the angles in the gusset and in the flange farther apart, with "
        "more bolts per line or a longer free length, or reduce the gage: then the "
        "eccentricity of the angles does not count.",
    "Use ángulos de ala más corta sobre el arriostre: no caben en su ala con la soldadura.":
        "Use angles with a shorter leg on the brace: they do not fit on its flange with the "
        "weld.",
    "Alargue o aumente el filete de los ángulos a las alas del arriostre.":
        "Lengthen or increase the fillet of the angles to the flanges of the brace.",
    "Alargue los filetes de los ángulos a las alas del arriostre.":
        "Lengthen the fillets of the angles to the flanges of the brace.",
    "Use ángulos de mayor área en las alas del arriostre.":
        "Use angles with a larger area on the flanges of the brace.",
    "Aumente el gramil de los ángulos en el ala del arriostre: la tuerca no cabe junto al "
    "alma.":
        "Increase the gage of the angles on the flange of the brace: the nut does not fit "
        "next to the web.",
    "Aleje el arriostre de la cartela: aumente la distancia de los pernos de la cartela al "
    "arriostre o reduzca lo que la cartela sobresale de ellos.":
        "Move the brace away from the gusset: increase the distance from the bolts of the "
        "gusset to the brace or reduce how far the gusset extends past them.",
    "Arriostre W con el alma en el plano de la cartela; rellenos del espesor exacto entre las "
    "piezas y el alma o la cartela, y pernos al menos ajustados (pretensados si la fuerza se "
    "invierte con frecuencia).":
        "W brace with its web in the plane of the gusset; fillers of the exact thickness "
        "between the parts and the web or the gusset, and bolts at least snug-tight "
        "(pretensioned if the force reverses often).",
    "Piezas soldadas al arriostre en taller; en obra solo se emperna a la cartela.":
        "Parts welded to the brace in the shop; on site it is only bolted to the gusset.",
    "Arriostre de perfil W: las fórmulas reparten la fuerza entre las alas y el alma según sus "
    "áreas, solo por las que tienen piezas; el modelo CalculiX, según la rigidez de las piezas. "
    "El modelo no tiene los agujeros ni el filete transversal: la sección neta y el bloque de "
    "corte se verifican solo con las fórmulas.":
        "W-shape brace: the formulas share the force between the flanges and the web by their "
        "areas, only through those that have parts; the CalculiX model, by the stiffness of the "
        "parts. The model has neither the holes nor the transverse fillet: the net section and "
        "block shear are checked only with the formulas.",
    "los ángulos sobresalen del ala del arriostre: no hay dónde soldar su punta; use un ala "
    "de ángulo más corta":
        "the angles stick out of the flange of the brace: their toe cannot be welded; use a "
        "shorter angle leg",
    "FEM: perno más exigido de la cartela a las piezas del alma":
        "FEM: most loaded bolt from the gusset to the web parts",
    "FEM: perno más exigido del alma del arriostre": "FEM: most loaded bolt of the brace web",
    "FEM: perno más exigido de la cartela a los ángulos de las alas":
        "FEM: most loaded bolt from the gusset to the angles of the flanges",
    "FEM: perno más exigido de las alas del arriostre":
        "FEM: most loaded bolt of the brace flanges",
    "FEM: filetes de las piezas del alma al arriostre":
        "FEM: fillets of the web parts to the brace",
    "FEM: filetes de los ángulos a las alas del arriostre":
        "FEM: fillets of the angles to the brace flanges",
    "FEM: deformación plástica de las piezas del alma": "FEM: plastic strain of the web parts",
    "FEM: deformación plástica de los ángulos de las alas":
        "FEM: plastic strain of the angles of the flanges",
    "Agregue filas de pernos de las piezas del alma a la cartela, o use un diámetro o grado "
    "mayor.":
        "Add rows of bolts from the web parts to the gusset, or use a larger diameter or grade.",
    "Agregue filas de pernos de las piezas al alma del arriostre, o use un diámetro mayor: el "
    "alma es delgada.":
        "Add rows of bolts from the parts to the brace web, or use a larger diameter: the web is "
        "thin.",
    "Agregue filas de pernos de los ángulos a la cartela, o use un diámetro o grado mayor.":
        "Add rows of bolts from the angles to the gusset, or use a larger diameter or grade.",
    "Agregue filas de pernos de los ángulos a las alas del arriostre, o use un diámetro o grado "
    "mayor.":
        "Add rows of bolts from the angles to the brace flanges, or use a larger diameter or "
        "grade.",
    "Alargue los filetes de las piezas al alma del arriostre.":
        "Lengthen the fillets of the parts to the brace web.",
    "Alargue los filetes de los ángulos a las alas o aumente su tamaño.":
        "Lengthen the fillets of the angles to the flanges or make them larger.",
    "Use piezas del alma de más espesor o acerque el arriostre a la cartela.":
        "Use thicker web parts or move the brace closer to the gusset.",
    "Use ángulos de más espesor en las alas o acerque el arriostre a la cartela.":
        "Use thicker angles on the flanges or move the brace closer to the gusset.",
    "Uno o dos arriostres (HSS o PIPE ranurado y soldado, o empernado con una placa; ángulo "
    "sencillo o doble empernado; perfil W con el alma en el plano de la cartela) en un lado "
    "de la columna, en el plano de la viga y la columna. La resistencia de los arriostres a "
    "compresión, y la de la viga y la columna como miembros, van en el análisis global.":
        "One or two braces (HSS or PIPE slotted and welded, or bolted with a plate; bolted "
        "single or double angle; W shape with its web in the plane of the gusset) on one side "
        "of the column, in the plane of the beam and the column. The strength of the braces "
        "in compression, and that of the beam and the column as members, belong to the global "
        "analysis.",
}


# -- CalculiX model of the W-shape braces at the base plate -------------------------------
_BRACE_W_FEM = {
    "Pieza": "Part",
    "El modelo de la placa base o el del extremo de un arriostre W":
        "The model of the base plate or that of the end of a W-shape brace",
    "Curvas fuerza-desplazamiento (todos los arriostres W)":
        "Force-displacement curves (all the W-shape braces)",
    "\"Resolver\" agrega la curva de cada arriostre W en tracción y en compresión con CalculiX":
        "\"Solve\" adds the curve of each W-shape brace in tension and in compression with "
        "CalculiX",
    "{curve}: P_u = {P} ({limit}).": "{curve}: P_u = {P} ({limit}).",
    "Modelo CalculiX del extremo de los arriostres W":
        "CalculiX model of the end of the W-shape braces",
    "Cartela, pernos, piezas y extremo del arriostre con la fuerza de la combinación, en un "
    "modelo aparte del de la placa base. Los bordes soldados de la cartela están fijos.":
        "Gusset, bolts, parts and end of the brace with the force of the combination, in a model "
        "apart from that of the base plate. The welded edges of the gusset are fixed.",
    "no se pudo resolver. {error}": "could not be solved. {error}",
    "Fuerza axial (tracción +)": "Axial force (tension +)",
    "Desplazamiento en su eje": "Displacement along its axis",
    "Desplazamiento fuera del plano": "Out-of-plane displacement",
    "Cada arriostre W, solo, tirado y empujado hasta pasar la resistencia de su unión a la "
    "cartela, sin factores: describe el comportamiento, no la resistencia de diseño, y no entra "
    "al veredicto. El desplazamiento descuenta el alargamiento elástico del tramo de arriostre. "
    "K_i (la secante a un tercio de P_u) da el resorte axial de la unión para el modelo de la "
    "estructura.":
        "Each W-shape brace, alone, pulled and pushed until past the strength of its joint to "
        "the gusset, without factors: it describes the behavior, not the design strength, and "
        "does not enter the verdict. The displacement leaves out the elastic stretch of the "
        "brace segment. K_i (the secant at a third of P_u) gives the axial spring of the joint "
        "for the model of the structure.",
    **{f"Curva del arriostre {f} {es}": f"Curve of brace {f} {en}"
       for f in ("+x", "-x", "+y", "-y")
       for es, en in (("en tracción", "in tension"), ("en compresión", "in compression"))},
}
_BRACING_W.update(_BRACE_W_FEM)

_CHEVRON: dict[str, str] = {
    "V invertida: arriostres bajo la viga": "Inverted V: braces below the beam",
    "V: arriostres sobre la viga": "V: braces above the beam",
    "X de dos pisos: arriostres sobre y bajo la viga":
        "Two-storey X: braces above and below the beam",
    "Esfuerzo uniforme (Manual, Parte 13)": "Uniform stress (Manual, Part 13)",
    "Esfuerzo concentrado (Sabelli y Saxey, 2021)": "Concentrated stress (Sabelli and Saxey, 2021)",
    "Arriostres en chevrón": "Chevron braces",
    "arriostre inferior derecho": "lower right brace",
    "arriostre inferior izquierdo": "lower left brace",
    "arriostre superior derecho": "upper right brace",
    "arriostre superior izquierdo": "upper left brace",
    "la cartela inferior": "the lower gusset",
    "la cartela superior": "the upper gusset",
    "Arriostre inferior derecho": "Lower right brace",
    "Arriostre inferior izquierdo": "Lower left brace",
    "Arriostre superior derecho": "Upper right brace",
    "Arriostre superior izquierdo": "Upper left brace",
    "P inf. der.": "P low. right",
    "P inf. izq.": "P low. left",
    "P sup. der.": "P up. right",
    "P sup. izq.": "P up. left",
    "V viga": "V beam",
    "M viga": "M beam",
    "N viga": "N beam",
    "los ángulos de la cartela a la viga": "the angles of the gusset to the beam",
    "el punto de trabajo queda fuera de la luz de la viga":
        "the work point is outside the span of the beam",
    "el método de esfuerzo concentrado necesita la cartela soldada a la viga":
        "the concentrated stress method needs a gusset welded to the beam",
    "los atiezadores deben quedar en el cuarto de cada extremo de la cartela: reduzca su "
    "distancia al extremo o alargue la cartela":
        "the stiffeners must be within the quarter at each end of the gusset: reduce their "
        "distance to the end or lengthen the gusset",
    "z debe ser menor que la mitad del largo de la cartela":
        "z must be less than half the length of the gusset",
    "{braces} en V invertida bajo {beam}": "{braces} in inverted V below {beam}",
    "la holgura de la cartela a la viga": "the gap between the gusset and the beam",
    "el recorte de los atiezadores debe ser menor que su ancho":
        "the clip of the stiffeners must be smaller than their width",
    "C_b debe ser al menos 1.0": "C_b must be at least 1.0",
    "Reparto del momento en la viga": "Distribution of the moment in the beam",
    "{t}, {grade}; {right} a la derecha y {left} a la izquierda del punto de trabajo":
        "{t}, {grade}; {right} to the right and {left} to the left of the work point",
    "P es la fuerza de cada arriostre (tracción positiva). V, M y N son las fuerzas de la viga "
    "en el punto de trabajo por sus propias cargas, sin los arriostres: el programa suma las "
    "que dejan los arriostres. M es positivo con tracción abajo y N es la fuerza axial a la "
    "izquierda de la unión (tracción positiva).":
        "P is the force of each brace (tension positive). V, M and N are the forces of the beam "
        "at the work point from its own loads, without the braces: the program adds those the "
        "braces leave. M is positive with tension at the bottom and N is the axial force on the "
        "left of the joint (tension positive).",
    "Cortante de los arriostres": "Shear from the braces",
    "Borde de la cartela en la viga. V: horizontal, positiva a la derecha; N: perpendicular a "
    "la viga, positiva si la cartela tira del ala; M: el momento que produce el efecto "
    "chevrón, positivo con tracción en la mitad derecha.":
        "Edge of the gusset at the beam. V: horizontal, positive to the right; N: normal to the "
        "beam, positive if the gusset pulls the flange; M: the moment that produces the chevron "
        "effect, positive with tension in the right half.",
    "Tamaño y largo de los filetes (§J2.2b), separación y distancias a los bordes de los "
    "pernos (§J3.4 a §J3.6), proporciones de los atiezadores y espacio entre los arriostres, "
    "la viga y los ángulos. No dependen de las cargas: un valor fuera de estos límites es un "
    "error de la disposición.":
        "Size and length of the fillets (§J2.2b), bolt spacing and edge distances (§J3.4 to "
        "§J3.6), proportions of the stiffeners and clearance between the braces, the beam and "
        "the angles. They do not depend on the loads: a value outside these limits is an error "
        "of the layout.",
    "el factor K de la cartela": "the K factor of the gusset",
    "la luz de la viga": "the span of the beam",
    "la distancia del apoyo al punto de trabajo": "the distance from the support to the work point",
    "la geometría de la cartela no permite repartir la fuerza de los arriostres":
        "the geometry of the gusset does not allow the force of the braces to be distributed",
    "{braces} en V sobre {beam}": "{braces} in V above {beam}",
    "{braces} en X de dos pisos en {beam}": "{braces} in two-storey X at {beam}",
    "Viga como miembro": "Beam as a member",
    "sin la luz de la viga: solo se verifica su cortante dentro de la cartela":
        "without the span of the beam: only its shear within the gusset is checked",
    "; {n} pernos a los ángulos de la viga, que empiezan a {start} de su extremo izquierdo; "
    "holgura de {gap} al ala":
        "; {n} bolts to the angles of the beam, starting {start} from its left end; gap of {gap} "
        "to the flange",
    "; punto de trabajo a {e} del ala de la viga":
        "; work point at {e} from the flange of the beam",
    "Atiezadores de la viga": "Beam stiffeners",
    "Sin N en los casos de carga, la viga reparte por mitades, a cada lado, la fuerza "
    "horizontal de los arriostres.":
        "Without N in the load cases, the beam takes half of the horizontal force of the braces "
        "to each side.",
    "Momento de los arriostres: tracción abajo": "Moment from the braces: tension at the bottom",
    "Momento de los arriostres: tracción arriba": "Moment from the braces: tension at the top",
    "Momento total": "Total moment",
    "Fuerza axial a la izquierda": "Axial force on the left",
    "Fuerza axial a la derecha": "Axial force on the right",
    "Borde en la viga": "Edge at the beam",
    "Largo": "Length",
    "Mitad o zona izquierda": "Left half or zone",
    "Mitad o zona derecha": "Right half or zone",
    "Sección vertical de la cartela": "Vertical section of the gusset",
    "Fuerzas en la viga": "Forces in the beam",
    "Máximo": "Maximum",
    "Fuerzas en la cartela y en la viga": "Forces in the gusset and in the beam",
    "el espesor": "the thickness",
    "el ancho": "the width",
    "la distancia al extremo de la cartela": "the distance to the end of the gusset",
    "el filete": "the fillet",
    "el largo z de las zonas de los extremos": "the length z of the end zones",
    "la distancia del punto de trabajo": "the distance of the work point",
    "luz {span}, arriostres a {at} del apoyo izquierdo; L_b = {Lb}, C_b = {Cb}, L_y = {Ly}, "
    "L_z = {Lz}":
        "span {span}, braces at {at} from the left support; L_b = {Lb}, C_b = {Cb}, L_y = {Ly}, "
        "L_z = {Lz}",
    "AISC 360-22 (Capítulos D a H y J), Manual AISC 16.ª ed. (Partes 7, 9, 10 y 13) y Guía de "
    "Diseño 29 de AISC.":
        "AISC 360-22 (Chapters D to H and J), AISC Manual 16th ed. (Parts 7, 9, 10 and 13) and "
        "AISC Design Guide 29.",
    "igual al derecho": "same as the right one",
    "de todo el peralte, a los dos lados del alma: {t} × {b}, a {inset} de cada extremo de la "
    "cartela, con filetes de {w} al alma":
        "full depth, on both sides of the web: {t} × {b}, {inset} from each end of the gusset, "
        "with {w} fillets to the web",
    "de medio peralte, a los dos lados del alma: {t} × {b}, a {inset} de cada extremo de la "
    "cartela, con filetes de {w} al alma":
        "half depth, on both sides of the web: {t} × {b}, {inset} from each end of the gusset, "
        "with {w} fillets to the web",
    "{name}: arriostres en chevrón, {title}": "{name}: chevron braces, {title}",
    "Fuerzas de la cartela": "Forces of the gusset",
    "Efecto chevrón": "Chevron effect",
    "Alargue la cartela sobre la viga: el cortante del efecto chevrón baja en proporción a su "
    "largo. También sirve el método de esfuerzo concentrado, que acerca las fuerzas a los "
    "extremos de la cartela, o una viga de alma más gruesa.":
        "Lengthen the gusset on the beam: the shear of the chevron effect drops in proportion to "
        "its length. The concentrated stress method, which moves the forces towards the ends of "
        "the gusset, or a beam with a thicker web also help.",
    "Use una viga de mayor módulo plástico, reduzca la longitud sin arriostrar L_b o equilibre "
    "las fuerzas verticales de los dos arriostres.":
        "Use a beam with a larger plastic modulus, reduce the unbraced length L_b or balance the "
        "vertical forces of the two braces.",
    "Use una viga de mayor área o reduzca las longitudes de pandeo L_y y L_z con "
    "arriostramiento lateral.":
        "Use a beam with a larger area or reduce the buckling lengths L_y and L_z with lateral "
        "bracing.",
    "Use una viga más resistente o agregue arriostramiento lateral: la fuerza axial y el "
    "momento de los arriostres se suman a sus propias cargas.":
        "Use a stronger beam or add lateral bracing: the axial force and the moment from the "
        "braces add to its own loads.",
    "Alargue las cartelas o agregue atiezadores de todo el peralte entre ellas.":
        "Lengthen the gussets or add full-depth stiffeners between them.",
    "Alargue la cartela sobre la viga (reparte el momento en más largo de alma) o agregue "
    "atiezadores en los extremos de la cartela, con el método de esfuerzo concentrado.":
        "Lengthen the gusset on the beam (it spreads the moment over a longer web) or add "
        "stiffeners at the ends of the gusset, with the concentrated stress method.",
    "Alargue la cartela sobre la viga o reduzca los pernos de los ángulos.":
        "Lengthen the gusset on the beam or reduce the bolts of the angles.",
    "Aumente el espesor de la cartela o su alto entre los dos arriostres.":
        "Thicken the gusset or increase its height between the two braces.",
    "Aumente el espesor de la cartela, acorte su borde libre entre los arriostres o póngale un "
    "atiezador en ese borde.":
        "Thicken the gusset, shorten its free edge between the braces or add a stiffener on that "
        "edge.",
    "Los dos arriostres se tocan: aleje sus puntas del punto de trabajo o separe más sus "
    "ángulos.":
        "The two braces touch: move their ends away from the work point or spread their angles.",
    "El arriostre choca con los ángulos de la viga: aleje su punta o acorte los ángulos.":
        "The brace hits the angles of the beam: move its end away or shorten the angles.",
    "Aleje la punta del arriostre: queda demasiado cerca de la viga.":
        "Move the end of the brace away: it is too close to the beam.",
    "Los ángulos sobresalen de la cartela: alárguela o cambie el inicio o la cantidad de "
    "pernos de los ángulos.":
        "The angles stick out of the gusset: lengthen it or change the start or the number of "
        "bolts of the angles.",
    "Aumente el espesor de la cartela o acerque la punta del arriostre a la viga para acortar "
    "la longitud de pandeo.":
        "Thicken the gusset or bring the end of the brace closer to the beam to shorten the "
        "buckling length.",
    "Aumente el espesor de la cartela o acerque la punta del arriostre a la viga: la fuerza "
    "del HSS empernado a un lado también la dobla.":
        "Thicken the gusset or bring the end of the brace closer to the beam: the force of the "
        "HSS bolted to one side also bends it.",
    "Use atiezadores más angostos: no deben pasar del ala de la viga.":
        "Use narrower stiffeners: they must not extend beyond the flange of the beam.",
    "Aumente el espesor de los atiezadores o reduzca su ancho.":
        "Thicken the stiffeners or reduce their width.",
    "Use atiezadores de todo el peralte de la viga.":
        "Use stiffeners over the full depth of the beam.",
    "Aumente el filete de los atiezadores al alma o úselos de todo el peralte.":
        "Increase the fillet of the stiffeners to the web or use full-depth stiffeners.",
    "Use atiezadores de todo el peralte o una viga de alma más gruesa.":
        "Use full-depth stiffeners or a beam with a thicker web.",
    "Ejes de la viga y de los arriostres en un mismo plano y cruzándose en el punto de trabajo "
    "de los datos: una excentricidad no prevista cambia el momento de la cartela y de la viga.":
        "Axes of the beam and of the braces in the same plane, crossing at the work point of the "
        "data: an unforeseen eccentricity changes the moment of the gusset and of the beam.",
    "Dos arriostres (HSS o PIPE ranurado y soldado, o empernado con una placa; ángulo sencillo "
    "o doble empernado; perfil W con el alma en el plano de la cartela) en una sola cartela, "
    "en el plano del alma de la viga. La resistencia de los arriostres a compresión como "
    "miembros va en el análisis global.":
        "Two braces (HSS or PIPE slotted and welded, or bolted with a plate; single or double "
        "angle, bolted; W shape with its web in the plane of the gusset) on a single gusset, in "
        "the plane of the web of the beam. The compressive strength of the braces as members "
        "belongs to the global analysis.",
    "El momento de los arriostres entra en la viga a lo largo de la cartela, con el método de "
    "reparto elegido en los datos: esfuerzo uniforme en cada mitad o esfuerzo concentrado en "
    "los extremos. Los dos son repartos admisibles en equilibrio, no el elástico.":
        "The moment of the braces enters the beam along the gusset, with the distribution method "
        "chosen in the data: uniform stress in each half or concentrated stress at the ends. "
        "Both are admissible distributions in equilibrium, not the elastic one.",
    "Cálculo solo analítico: esta conexión todavía no tiene modelo CalculiX.":
        "Analytic design only: this connection does not have a CalculiX model yet.",
    "En cada cartela un arriostre tira y el otro empuja, en el sentido del sismo. V y M de la "
    "viga deben ser los de sus cargas sin el apoyo de los arriostres.":
        "In each gusset one brace pulls and the other pushes, in the direction of the "
        "earthquake. V and M of the beam must be those of its loads without the support of the "
        "braces.",
    "el diseño sísmico necesita la luz de la viga (página Viga como miembro)":
        "the seismic design needs the span of the beam (page Beam as a member)",
    "el diseño sísmico necesita el largo de cada arriostre: sin él, la fuerza que queda después "
    "del pandeo no se conoce":
        "the seismic design needs the length of every brace: without it, the force left after "
        "buckling is not known",
    "En el análisis (a) los dos arriostres llegan a su resistencia esperada; en el (b), el que "
    "va a compresión queda en su resistencia después del pandeo y la fuerza vertical que no se "
    "equilibra dobla la viga. ":
        "In analysis (a) the two braces reach their expected strength; in analysis (b), the one "
        "in compression stays at its strength after buckling and the unbalanced vertical force "
        "bends the beam. ",
    "La fuerza de cada arriostre se limita a su resistencia esperada. En las combinaciones "
    "OCBF-b la viga lleva la tracción con sobrerresistencia de un arriostre y solo 0.3 P_n del "
    "que va a compresión (§F1.4a). ":
        "The force of every brace is limited to its expected strength. In the OCBF-b "
        "combinations the beam takes the overstrength tension of one brace and only 0.3 P_n of "
        "the one in compression (§F1.4a). ",
    "el arriostramiento lateral de la viga necesita su resistencia y su rigidez, o ninguna de "
    "las dos":
        "the lateral bracing of the beam needs its strength and its stiffness, or neither",
    "la resistencia del arriostramiento lateral":
        "the strength of the lateral bracing",
    "la rigidez del arriostramiento lateral":
        "the stiffness of the lateral bracing",
    "la resistencia y la rigidez del arriostramiento lateral deben ser mayores que cero":
        "the strength and the stiffness of the lateral bracing must be greater than zero",
    "Viga con la Excepción (d) de §F2.3: para su flexión y su fuerza axial, la tracción no pasa "
    "de la compresión esperada. La viga puede fluir junto a la cartela; la unión y el cortante "
    "conservan la tracción completa.":
        "Beam with Exception (d) of §F2.3: for its flexure and its axial force, the tension does "
        "not exceed the expected compression. The beam may yield next to the gusset; the joint "
        "and the shear keep the full tension.",
    "Arriostramiento lateral de la viga en el punto de trabajo, en cada ala: fuerza de {P} y "
    "rigidez de {beta} como mínimo (AISC 360-22 Apéndice 6).":
        "Lateral bracing of the beam at the work point, at each flange: force of {P} and "
        "stiffness of {beta} as a minimum (AISC 360-22 Appendix 6).",
    "Use una viga de alas más gruesas (menor b_f/2t_f).":
        "Use a beam with thicker flanges (smaller b_f/2t_f).",
    "Use una viga de alma más gruesa o reduzca su fuerza axial.":
        "Use a beam with a thicker web or reduce its axial force.",
    "Agregue arriostramiento lateral a la viga: en un SCBF las dos alas deben quedar sujetas a "
    "una separación menor.":
        "Add lateral bracing to the beam: in an SCBF both flanges must be held at a closer "
        "spacing.",
    "Use un arriostramiento lateral más resistente y rígido en el punto de trabajo, en las dos "
    "alas de la viga.":
        "Use a stronger and stiffer lateral brace at the work point, at both flanges of the beam.",
    "Aumente el filete de la cartela a la viga para que sea más resistente que la cartela, o use "
    "una cartela más delgada.":
        "Increase the fillet of the gusset to the beam so that it is stronger than the gusset, "
        "or use a thinner gusset.",
    "Aleje la punta del arriostre de la viga o reduzca el espesor de la cartela: debe poder "
    "doblarse fuera del plano junto a la viga.":
        "Move the end of the brace away from the beam or reduce the thickness of the gusset: it "
        "must be able to bend out of plane next to the beam.",
    "Viga continua en el punto de trabajo, con las dos alas sujetas a los lados allí (AISC "
    "341-22 §F1.4a y §F2.4b).":
        "Beam continuous at the work point, with both flanges held sideways there (AISC 341-22 "
        "§F1.4a and §F2.4b).",
    "Requisitos sísmicos de AISC 341-22 para la unión y la viga. Fuera del alcance: las "
    "columnas, las uniones de la viga a ellas, la torsión que el pandeo de un arriostre lleva a "
    "la viga y la distribución de los arriostres en el edificio (§F2.4a).":
        "Seismic requirements of AISC 341-22 for the joint and the beam. Out of scope: the "
        "columns, the connections of the beam to them, the torsion that the buckling of a brace "
        "brings to the beam and the distribution of the braces in the building (§F2.4a).",
    "También es zona protegida la viga, en un largo igual a su peralte a cada lado de la cartela "
    "(§F2.5c(c)).":
        "The beam is also a protected zone, over a length equal to its depth on each side of the "
        "gusset (§F2.5c(c)).",
    "Viga simplemente apoyada, sin acción compuesta con la losa. Su arriostramiento lateral en "
    "el punto de trabajo se verifica con los datos de la página Sismo.":
        "Simply supported beam, without composite action with the slab. Its lateral bracing at "
        "the work point is checked with the data of the Seismic page.",
    "AISC 341-22 (Tabla A3.2) no da R_y ni R_t para uno de los aceros: use otro acero en los "
    "arriostres, la viga o las cartelas":
        "AISC 341-22 (Table A3.2) does not give R_y nor R_t for one of the steels: use another "
        "steel in the braces, the beam or the gussets",
    "el diseño sísmico necesita combinaciones con sismo: agregue un caso de tipo E y, en OCBF, "
    "las combinaciones con sobrerresistencia (Ω0)":
        "the seismic design needs combinations with earthquake: add a case of type E and, in "
        "OCBF, the combinations with overstrength (Ω0)",
    "En el análisis (b), el modelo lleva la tracción limitada a la compresión esperada "
    "(Excepción (d) de §F2.3): la viga no puede sostener más.":
        "In analysis (b), the model has the tension limited to the expected compression "
        "(Exception (d) of §F2.3): the beam cannot hold more.",
    "AISC 360-22 (Capítulos D a H y J), AISC 341-22 (Capítulo F), Manual AISC 16.ª ed. (Partes "
    "7, 9, 10 y 13) y Guía de Diseño 29 de AISC.":
        "AISC 360-22 (Chapters D to H and J), AISC 341-22 (Chapter F), AISC Manual 16th ed. "
        "(Parts 7, 9, 10 and 13) and AISC Design Guide 29.",
    "Necesita un caso de carga de tipo E, la luz de la viga, el largo de cada arriostre y, en "
    "OCBF, combinaciones con sobrerresistencia (Ω0).":
        "It needs a load case of type E, the span of the beam, the length of every brace and, in "
        "OCBF, combinations with overstrength (Ω0).",
    "Viga: tracción limitada a la compresión esperada":
        "Beam: tension limited to the expected compression",
    "Arriostramiento lateral de la viga: resistencia":
        "Lateral bracing of the beam: strength",
    "Arriostramiento lateral de la viga: rigidez":
        "Lateral bracing of the beam: stiffness",
    "Agrega las fuerzas de capacidad de los arriostres y los requisitos de la unión y de la viga":
        "Adds the capacity forces of the braces and the requirements of the joint and of the beam",
    "SCBF, Excepción (d) de §F2.3: viga más ligera, que puede fluir junto a la cartela":
        "SCBF, Exception (d) of §F2.3: lighter beam, which may yield next to the gusset",
    "Disponible en cada ala, en el punto de trabajo. Vacío: solo se informa la que necesita":
        "Available at each flange, at the work point. Empty: only the one it needs is reported",
    "Por ejemplo, 20 kN/mm. Vacío: solo se informa la que necesita":
        "For example, 20 kN/mm. Empty: only the one it needs is reported",
    "De extremo a extremo. El diseño sísmico lo necesita":
        "From end to end. The seismic design needs it",
    "Ángulos de la viga apretados primero contra el ala de la viga y luego contra la cartela; "
    "la holgura entre la cartela y el ala queda libre, sin soldadura. Pernos del ala "
    "pretensados si la fuerza se invierte.":
        "Angles of the beam tightened first against the flange of the beam and then against the "
        "gusset; the gap between the gusset and the flange is left free, without weld. "
        "Pretensioned bolts in the flange if the force reverses.",
    "Cartela ajustada al ala de la viga antes de soldar, con filetes en las dos caras de todo "
    "su largo e inspección visual según AWS D1.1; una abertura mayor que 1/16 in se suma al "
    "tamaño del filete.":
        "Gusset fitted to the flange of the beam before welding, with fillets on both faces over "
        "its whole length and visual inspection per AWS D1.1; a gap larger than 1/16 in is added "
        "to the size of the fillet.",
    "Arriostramiento lateral de la viga colocado, según las longitudes sin arriostrar de los "
    "datos, antes de cargar los arriostres.":
        "Lateral bracing of the beam in place, according to the unbraced lengths of the data, "
        "before the braces are loaded.",
    "Sin la luz de la viga no se verifican su flexión, su fuerza axial ni la interacción: solo "
    "el cortante que dejan los arriostres dentro de la cartela.":
        "Without the span of the beam, its flexure, its axial force and their interaction are "
        "not checked: only the shear that the braces leave within the gusset.",
    "Viga simplemente apoyada, sin acción compuesta con la losa. Su arriostramiento lateral se "
    "supone suficiente: su resistencia y su rigidez no se verifican.":
        "Simply supported beam, without composite action with the slab. Its lateral bracing is "
        "assumed to be sufficient: its strength and stiffness are not checked.",
    "HSS empernado a un lado de la cartela: la excentricidad entre la placa y la cartela se "
    "reparte entre las dos según su rigidez y las dobla a compresión; a tracción esa flexión "
    "no se verifica.":
        "HSS bolted to one side of the gusset: the eccentricity between the plate and the gusset "
        "is shared by both according to their stiffness and bends them in compression; in "
        "tension that bending is not checked.",
    "Ángulo sencillo: la excentricidad fuera del plano de la cartela no se verifica.":
        "Single angle: the eccentricity out of the plane of the gusset is not checked.",
    "Cargas y reporte": "Loads and report",
    "Métodos de reparto": "Distribution methods",
    "Los dos arriostres de cada cartela llegan en el plano del alma de la viga.":
        "The two braces of each gusset arrive in the plane of the web of the beam.",
    "Viga simplemente apoyada. En Cargas, V y M son los de sus propias cargas en el punto de "
    "trabajo: los de los arriostres los agrega el programa.":
        "Simply supported beam. In Loads, V and M are those of its own loads at the work point: "
        "the program adds those of the braces.",
    "El ángulo y la punta se miden desde el punto de trabajo, en el eje de la viga si no se da "
    "otro.":
        "The angle and the tip are measured from the work point, on the axis of the beam unless "
        "another is given.",
    "Un largo mayor sobre la viga reduce el efecto chevrón.":
        "A longer gusset on the beam reduces the chevron effect.",
    "Ángulos dobles sobre el ala de la viga, iguales en las dos cartelas; la cantidad de "
    "pernos y el inicio se dan en cada cartela.":
        "Double angles on the flange of the beam, equal on both gussets; the number of bolts and "
        "the start are given in each gusset.",
    "Un par en cada extremo de la cartela, a los dos lados del alma: toman las fuerzas "
    "concentradas del momento.":
        "A pair at each end of the gusset, on both sides of the web: they take the concentrated "
        "forces of the moment.",
    "Largo en la viga a la derecha": "Length on the beam to the right",
    "Largo en la viga a la izquierda": "Length on the beam to the left",
    "Ángulos a la viga: desde el extremo izquierdo": "Angles to the beam: from the left end",
    "Largo z de las zonas de los extremos": "Length z of the end zones",
    "Del ala de la viga al punto de trabajo": "From the beam flange to the work point",
    "Acero de cartelas, ángulos y atiezadores": "Steel of gussets, angles and stiffeners",
    "Luz de la viga": "Span of the beam",
    "Del apoyo izquierdo al punto de trabajo": "From the left support to the work point",
    "L_b: longitud sin arriostrar, flexión": "L_b: unbraced length, flexure",
    "L_y: longitud de pandeo, eje débil": "L_y: buckling length, weak axis",
    "L_z: longitud de pandeo, torsión": "L_z: buckling length, torsion",
    "Separación a lo largo de la viga": "Spacing along the beam",
    "Del último perno al extremo del ángulo": "From the last bolt to the end of the angle",
    "Atiezadores en los extremos de la cartela": "Stiffeners at the ends of the gusset",
    "Ancho desde el alma": "Width from the web",
    "Del extremo de la cartela al atiezador": "From the end of the gusset to the stiffener",
    "De todo el peralte de la viga": "Over the full depth of the beam",
    "Igual al arriostre derecho": "Same as the right brace",
    "Desde el punto de trabajo. El contorno se cierra solo alrededor de los arriostres":
        "From the work point. The outline closes by itself around the braces",
    "Vacío: igual que a la derecha": "Empty: same as to the right",
    "Desde el extremo izquierdo de la cartela. Vacío: centrados":
        "From the left end of the gusset. Empty: centered",
    "Solo con el método de esfuerzo concentrado, sin atiezadores. Vacío: el que mejor "
    "equilibra la viga, la cartela y la soldadura":
        "Only with the concentrated stress method, without stiffeners. Empty: the one that best "
        "balances the beam, the gusset and the weld",
    "Hacia dentro de la viga. Vacío: en su eje":
        "Towards the inside of the beam. Empty: on its axis",
    "Por ejemplo: CH-1, eje B, nivel 2": "For example: CH-1, grid B, level 2",
    "Vacío: no se verifican la flexión ni la fuerza axial de la viga":
        "Empty: the flexure and the axial force of the beam are not checked",
    "Vacío: en el centro de la luz": "Empty: at midspan",
    "Entre puntos con arriostramiento lateral. Vacío: la luz":
        "Between points with lateral bracing. Empty: the span",
    "Vacío: 1.0": "Empty: 1.0",
    "Vacío: igual a L_b": "Empty: same as L_b",
    "Vacío: igual a L_y": "Empty: same as L_y",
    "Solo con el método de esfuerzo concentrado": "Only with the concentrated stress method",
    "Al centro del atiezador; las zonas de los extremos miden el doble":
        "To the center of the stiffener; the end zones are twice as long",
    "Casos de carga de servicio. P: fuerza de cada arriostre, inferior o superior, a la "
    "derecha o a la izquierda (tracción positiva, compresión negativa). De la viga, en el "
    "punto de trabajo y solo por sus propias cargas: V cortante, M momento (positivo con "
    "tracción abajo) y N fuerza axial a la izquierda de la unión (tracción positiva). Sin N, "
    "la viga reparte por mitades la fuerza horizontal de los arriostres. Las combinaciones "
    "ASCE 7 (LRFD o ASD) se generan de los tipos, con el viento y el sismo en los dos "
    "sentidos. Un número sin unidad se toma en las unidades del proyecto.":
        "Service load cases. P: force of each brace, lower or upper, on the right or on the left "
        "(tension positive, compression negative). Of the beam, at the work point and only from "
        "its own loads: V shear, M moment (positive with tension at the bottom) and N axial "
        "force on the left of the joint (tension positive). Without N, the beam takes half of "
        "the horizontal force of the braces to each side. The ASCE 7 combinations (LRFD or ASD) "
        "are generated from the types, with wind and earthquake in both senses. A number without "
        "a unit is taken in the units of the project.",
    "Sobre el eje del arriostre, desde el punto de trabajo":
        "On the axis of the brace, from the work point",
    "Chevrón": "Chevron",
    "Configuraciones, efecto chevrón, viga y estados límite de los arriostres en chevrón (F1 "
    "en un campo abre su sección)":
        "Configurations, chevron effect, beam and limit states of the chevron braces (F1 in a "
        "field opens its section)",
    "Opciones de CalculiX; esta conexión todavía no las usa: su cálculo es analítico":
        "CalculiX options; this connection does not use them yet: its design is analytic",
    "Arriostres en chevrón: {n} combinaciones calculadas.":
        "Chevron braces: {n} combinations computed.",
    "Arriostres en V invertida": "Inverted V braces",
    "Dos arriostres (HSS, L o 2L) que llegan desde abajo a una cartela en el ala inferior de "
    "la viga, soldada o empernada con ángulos dobles. Efecto chevrón y viga con la fuerza "
    "desequilibrada. Cálculo analítico AISC 360-22, Manual 16.ª ed. Parte 13 y Guía de Diseño "
    "29.":
        "Two braces (HSS, L or 2L) that come from below to a gusset on the bottom flange of the "
        "beam, welded or bolted with double angles. Chevron effect and beam with the unbalanced "
        "force. Analytic design per AISC 360-22, Manual 16th ed. Part 13 and Design Guide 29.",
    "Arriostres en V": "V braces",
    "Dos arriostres que llegan desde arriba a una cartela en el ala superior de la viga, "
    "soldada o empernada con ángulos dobles. Cálculo analítico AISC 360-22, Manual 16.ª ed. "
    "Parte 13 y Guía de Diseño 29.":
        "Two braces that come from above to a gusset on the top flange of the beam, welded or "
        "bolted with double angles. Analytic design per AISC 360-22, Manual 16th ed. Part 13 and "
        "Design Guide 29.",
    "Arriostres en X de dos pisos": "Two-storey X braces",
    "Cuatro arriostres en la misma viga, dos por encima y dos por debajo, con una cartela en "
    "cada ala. Cálculo analítico AISC 360-22, Manual 16.ª ed. Parte 13 y Guía de Diseño 29.":
        "Four braces on the same beam, two above and two below, with a gusset on each flange. "
        "Analytic design per AISC 360-22, Manual 16th ed. Part 13 and Design Guide 29.",
    # CalculiX model and curves
    "Modelo CalculiX: un tramo de la viga con sus atiezadores, las cartelas con sus ángulos "
    "o filetes y el extremo real de cada arriostre; la viga recibe en sus cortes los "
    "momentos del vano simplemente apoyado y se sostiene a un lado en el punto de trabajo. "
    "No incluye la losa.":
        "CalculiX model: a segment of the beam with its stiffeners, the gussets with their "
        "angles or fillets and the real end of each brace; the beam takes at its cuts the "
        "moments of the simply supported span and is held sideways at the work point. It "
        "does not include the slab.",
    "Atiezadores a los dos lados del alma, ajustados al ala que recibe la cartela para que "
    "apoyen en ella, y soldados a esa ala y al alma con filetes en sus dos caras antes de "
    "montar los arriostres.":
        "Stiffeners on both sides of the web, fitted to the flange that receives the gusset "
        "so that they bear on it, and welded to that flange and to the web with fillets on "
        "both faces before the braces are erected.",
    "Aumente el filete o el ancho de los atiezadores: en el extremo de la cartela que tira "
    "cuelgan del ala.":
        "Increase the fillet or the width of the stiffeners: at the end of the gusset that "
        "pulls they hang from the flange.",
    "Deformación plástica equivalente: máx. {v} % en la viga, {g} % en las cartelas, {p} % "
    "en ángulos y atiezadores, {b} % en los arriostres":
        "Equivalent plastic strain: max. {v} % in the beam, {g} % in the gussets, {p} % in "
        "angles and stiffeners, {b} % in the braces",
    "En los arriostres de ángulo, M incluye en el FEM la distancia entre la línea de pernos "
    "y el eje del ángulo, que el cálculo analítico no cuenta (§J1.7).":
        "In the angle braces, M includes in the FEM the distance between the bolt line and "
        "the axis of the angle, which the analytic design does not count (§J1.7).",
    "Filete al alma y al ala (dos caras)": "Fillet to the web and the flange (both faces)",
    "FEM: filetes del atiezador al alma de la viga":
        "FEM: fillets of the stiffener to the beam web",
    "FEM: filetes del atiezador al ala de la viga":
        "FEM: fillets of the stiffener to the beam flange",
    "Arriostre inferior derecho en tracción": "Lower right brace in tension",
    "Arriostre inferior derecho en compresión": "Lower right brace in compression",
    "Arriostre inferior izquierdo en tracción": "Lower left brace in tension",
    "Arriostre inferior izquierdo en compresión": "Lower left brace in compression",
    "Arriostre superior derecho en tracción": "Upper right brace in tension",
    "Arriostre superior derecho en compresión": "Upper right brace in compression",
    "Arriostre superior izquierdo en tracción": "Upper left brace in tension",
    "Arriostre superior izquierdo en compresión": "Upper left brace in compression",
    "Curva de la cartela inferior, arriostre derecho en tracción":
        "Curve of the lower gusset, right brace in tension",
    "Curva de la cartela inferior, arriostre izquierdo en tracción":
        "Curve of the lower gusset, left brace in tension",
    "Cartela inferior: V": "Lower gusset: V",
    "Cartela inferior: N": "Lower gusset: N",
    "Cartela inferior: M": "Lower gusset: M",
    "Cartela inferior: fuerza normal en la mitad izquierda":
        "Lower gusset: normal force on the left half",
    "Cartela inferior: fuerza normal en la mitad derecha":
        "Lower gusset: normal force on the right half",
    "Curva de la cartela superior, arriostre derecho en tracción":
        "Curve of the upper gusset, right brace in tension",
    "Curva de la cartela superior, arriostre izquierdo en tracción":
        "Curve of the upper gusset, left brace in tension",
    "Cartela superior: V": "Upper gusset: V",
    "Cartela superior: N": "Upper gusset: N",
    "Cartela superior: M": "Upper gusset: M",
    "Cartela superior: fuerza normal en la mitad izquierda":
        "Upper gusset: normal force on the left half",
    "Cartela superior: fuerza normal en la mitad derecha":
        "Upper gusset: normal force on the right half",
    "Los dos arriostres de cada cartela a la vez, uno tirado y el otro empujado la misma "
    "distancia, hasta pasar la resistencia de la unión y sin factores: describe el "
    "comportamiento, no la resistencia de diseño. El desplazamiento es el de la unión: "
    "descuenta el alargamiento elástico del tramo de arriostre y el movimiento del eje de la "
    "viga. K_i (la secante a un tercio de P_u) da el resorte axial de la unión para el "
    "modelo de la estructura.":
        "The two braces of each gusset at once, one pulled and the other pushed the same "
        "distance, until the strength of the joint is passed and without factors: it "
        "describes the behaviour, not the design strength. The displacement is that of the "
        "joint: it leaves out the elastic stretch of the brace segment and the motion of the "
        "beam axis. K_i (the secant at a third of P_u) gives the axial spring of the joint "
        "for the model of the structure.",
    "V, N y M salen del equilibrio y deben coincidir. La fuerza normal de cada mitad depende "
    "del reparto: el analítico la supone según el método elegido y el FEM la encuentra con "
    "la rigidez de la cartela y del alma de la viga. Su diferencia entre las dos mitades es "
    "la que produce el efecto chevrón.":
        "V, N and M come from equilibrium and must agree. The normal force of each half "
        "depends on the distribution: the analytic design assumes it with the chosen method "
        "and the FEM finds it from the stiffness of the gusset and the beam web. Its "
        "difference between the two halves is what produces the chevron effect.",
    "{brace}: desplazamiento en su eje": "{brace}: displacement along its axis",
    "{brace}: desplazamiento fuera del plano": "{brace}: out-of-plane displacement",
    "El modelo no llegó a toda la carga: revise la verificación del FEM con mayor razón. Si "
    "es la viga, alargue la cartela o use un alma más gruesa; con un desplazamiento lateral "
    "grande es el pandeo de la cartela: aumente su espesor o acerque la punta de los "
    "arriostres a la viga.":
        "The model did not reach the full load: see the FEM check with the largest ratio. If "
        "it is the beam, lengthen the gusset or use a thicker web; with a large lateral "
        "displacement it is the buckling of the gusset: increase its thickness or bring the "
        "ends of the braces closer to the beam.",
    "Alargue la cartela sobre la viga o use una viga de alma más gruesa: el alma fluye con "
    "el cortante del efecto chevrón o bajo los extremos de la cartela.":
        "Lengthen the gusset along the beam or use a beam with a thicker web: the web yields "
        "under the shear of the chevron effect or at the ends of the gusset.",
    "Curvas fuerza-desplazamiento": "Force-displacement curves",
    "Fuerza-desplazamiento de los dos arriostres de cada cartela, uno tirado y el otro "
    "empujado: un modelo más por cartela, o dos si los arriostres son distintos":
        "Force-displacement of the two braces of each gusset, one pulled and the other "
        "pushed: one more model per gusset, or two when the braces differ",
    "Curvas fuerza-desplazamiento de los arriostres de cada cartela":
        "Force-displacement curves of the braces of each gusset",
    "{title}: no se pudo resolver: {error}": "{title}: could not be solved: {error}",
}

# -- welded HSS truss joints (openfemconex.hss_joint_project) ------------------------------------
_HSS_JOINT: dict[str, str] = {
    "Con 1 %": "At 1 %",
    "Con 3 %": "At 3 %",
    "Con diagonales más largas que la primera columna el nudo se comporta como rígido (K_i L / EI "
    "≥ 20) y con las más cortas que la segunda, como simple (K_i L / EI ≤ 2), con los límites del "
    "comentario de AISC 360-22 B3.4.":
        "With branches longer than the first column the joint behaves as rigid (K_i L / EI ≥ 20) "
        "and with those shorter than the second, as simple (K_i L / EI ≤ 2), with the limits of "
        "the commentary of AISC 360-22 B3.4.",
    "Curva fuerza-indentación, diagonal en compresión":
        "Force-indentation curve, branch in compression",
    "Curva fuerza-indentación, diagonal en tracción": "Force-indentation curve, branch in tension",
    "Curva momento-giro en el plano": "Moment-rotation curve in plane",
    "Curva momento-giro fuera del plano": "Moment-rotation curve out of plane",
    "Curvas del nudo": "Joint curves",
    "Curvas del nudo con CalculiX": "Joint curves with CalculiX",
    "Fuerza de la diagonal [{unit}]": "Force of the branch [{unit}]",
    "Giro de la diagonal respecto al cordón [mrad]":
        "Rotation of the branch relative to the chord [mrad]",
    "Indentación [{unit}]": "Indentation [{unit}]",
    "La diagonal sola, empujada, tirada o girada hasta pasar la resistencia del nudo, con el "
    "cordón sujeto en sus dos extremos y sin factores: describe el comportamiento, no la "
    "resistencia de diseño. La indentación y el giro son los del pie de la diagonal respecto al "
    "cordón. En un nudo K se mueve la diagonal 1 con el extremo de la 2 sujeto: las dos fuerzas se "
    "equilibran en la cara del cordón y cuenta la mayor indentación. Las marcas de 1 % y 3 % "
    "del ancho del cordón son los límites de servicio y último "
    "del IIW y de CIDECT; AISC 360-22 no da ninguno en números. K_i es la secante a un tercio del "
    "último valor útil.":
        "The branch alone, pushed, pulled or turned past the strength of the joint, with the "
        "chord held at both ends and without factors: it describes the behaviour, not the design "
        "strength. In a K-joint branch 1 is moved with the end of branch 2 held: the two forces "
        "balance on the face of the chord and the largest indentation counts. "
        "The indentation and the rotation are those of the foot of the branch relative "
        "to the chord. The marks at 1 % and 3 % of the width of the chord are the service and "
        "ultimate limits of the IIW and CIDECT; AISC 360-22 gives none in numbers. K_i is the "
        "secant at a third of the last useful value.",
    "Resistencia de diseño analítica": "Analytic design strength",
    "Rígido desde": "Rigid from",
    "Simple hasta": "Simple up to",
    "deformación plástica de 5 %": "plastic strain of 5 %",
    "deformación plástica límite": "limit plastic strain",
    "indentación de 1 % (servicio)": "indentation of 1 % (service)",
    "indentación de 3 % (límite)": "indentation of 3 % (limit)",
    "indentación de 3 % del ancho del cordón": "indentation of 3 % of the width of the chord",
    "resistencia de diseño analítica (LRFD)": "analytic design strength (LRFD)",
    "Último valor útil": "Last useful value",
    "Deformación plástica máxima de la diagonal 1": "Largest plastic strain of branch 1",
    "Deformación plástica máxima de la diagonal 2": "Largest plastic strain of branch 2",
    "Deformación plástica máxima del cordón": "Largest plastic strain of the chord",
    "En una combinación ASD el modelo lleva las cargas por 1.5: la respuesta del nudo no es "
    "lineal y los límites de indentación y de deformación son de resistencia. Las fuerzas de las "
    "soldaduras se dividen otra vez por 1.5.":
        "In an ASD combination the model carries the loads times 1.5: the response of the joint "
        "is not linear and the limits of indentation and strain are strength limits. The forces "
        "of the welds are divided again by 1.5.",
    "Giro del pie de la diagonal {n}, en el plano y fuera de él":
        "Rotation of the foot of branch {n}, in and out of plane",
    "Indentación media bajo la diagonal {n}": "Mean indentation under branch {n}",
    "Indentación máxima bajo la diagonal {n}": "Largest indentation under branch {n}",
    "La indentación es el desplazamiento del pie de la diagonal, perpendicular al cordón, "
    "respecto al centro de sus paredes laterales. Su límite, 3 % del ancho del cordón, es el de "
    "resistencia última del IIW y de CIDECT: AISC 360-22 pide considerar la deformación, pero no "
    "da un valor.":
        "The indentation is the displacement of the foot of the branch, normal to the chord, "
        "relative to the middle of its side walls. Its limit, 3 % of the width of the chord, is "
        "the ultimate strength one of the IIW and CIDECT: AISC 360-22 asks to consider the "
        "deformation, but gives no value.",
    "Perfiles con los que cumplen las verificaciones analíticas; resuelva otra vez con CalculiX":
        "Sections with which the analytic checks pass; solve again with CalculiX",
    "Traza de las verificaciones FEM": "Trace of the FEM checks",
    "Aumente el espesor de la diagonal, o el del cordón para que la fuerza se reparta en todo su "
    "contorno.":
        "Increase the thickness of the branch, or that of the chord so that the force spreads "
        "over its whole perimeter.",
    "Aumente el espesor del cordón o use diagonales más anchas: la pared del cordón fluye "
    "demasiado junto a la diagonal.":
        "Increase the thickness of the chord or use wider branches: the wall of the chord yields "
        "too much next to the branch.",
    "Aumente el filete donde la fuerza se concentra (las esquinas y los lados transversales) o "
    "use un cordón de pared más gruesa, que la reparte mejor.":
        "Increase the fillet where the force concentrates (the corners and the transverse sides) "
        "or use a chord with a thicker wall, which spreads it better.",
    "El modelo CalculiX no incluye tensiones residuales, defectos ni la rotura del acero o de la "
    "soldadura; su límite de indentación es del IIW y de CIDECT, no de AISC.":
        "The CalculiX model does not include residual stresses, defects or the rupture of the "
        "steel or the weld; its indentation limit is from the IIW and CIDECT, not from AISC.",
    "El modelo no llegó a toda la carga: el nudo no la resiste o se deforma demasiado. Aumente el "
    "espesor del cordón o el ancho de las diagonales.":
        "The model did not reach the whole load: the joint does not resist it or deforms too "
        "much. Increase the thickness of the chord or the width of the branches.",
    "La cara del cordón se hunde o se levanta demasiado: aumente el espesor del cordón (es lo que "
    "más cuenta) o use diagonales más anchas.":
        "The face of the chord sinks or rises too much: increase the thickness of the chord (it "
        "counts the most) or use wider branches.",
    "El modelo une la diagonal de encima a la otra y al cordón en todo su contorno, y la de abajo "
    "al cordón en todo el suyo, también en la parte que queda tapada: esa soldadura debe hacerse "
    "antes de montar la segunda.":
        "The model joins the overlapping branch to the other one and to the chord all around, and "
        "the one below to the chord all around too, also where it is hidden: that weld must be "
        "made before the second branch is fitted.",
    "Una diagonal casi tan ancha como el cordón se une en el modelo por su pared, sin el cordón "
    "de soldadura de los lados.":
        "A branch almost as wide as the chord is joined in the model by its wall, without the "
        "weld bead of its sides.",
    "Deformación plástica equivalente: máx. {c} % en el cordón y {d} % en las diagonales":
        "Equivalent plastic strain: max. {c} % in the chord and {d} % in the branches",
    "FEM: deformación plástica de la diagonal": "FEM: plastic strain of the branch",
    "FEM: deformación plástica del cordón": "FEM: plastic strain of the chord",
    "FEM: fracción de la carga alcanzada": "FEM: fraction of the load reached",
    "FEM: indentación de la cara del cordón": "FEM: indentation of the chord face",
    "FEM: soldadura al cordón": "FEM: weld to the chord",
    "Fuerza-indentación y, si la norma da resistencia a momento, momento-giro en el plano y fuera "
    "de él. Un modelo más por cada curva":
        "Force-indentation and, if the code gives a moment strength, "
        "moment-rotation in and out of plane. One more model for each curve",
    "Calcula las verificaciones de AISC 360-22 (Capítulo K) y de la Guía de Diseño 24, y los "
    "límites de aplicación, para todas las combinaciones, y resuelve con CalculiX las "
    "combinaciones marcadas en Cargas y las curvas":
        "Runs the checks of AISC 360-22 (Chapter K) and of Design Guide 24, and the limits of "
        "applicability, for every combination, and solves with CalculiX the combinations ticked "
        "in Loads and the curves",
    "Curvas fuerza-indentación y momento-giro del nudo":
        "Force-indentation and moment-rotation curves of the joint",
    "T o Y: una diagonal": "T or Y: one branch",
    "X: diagonales en caras opuestas": "X: branches on opposite faces",
    "K o N con separación entre las diagonales": "K or N with a gap between the branches",
    "K o N con diagonales traslapadas": "K or N with overlapped branches",
    "Filete con el largo efectivo de §K5": "Fillet with the effective length of §K5",
    "Filete que desarrolla la pared de la diagonal": "Fillet that develops the wall of the branch",
    "M1 plano": "M1 in plane",
    "M1 fuera": "M1 out",
    "M2 plano": "M2 in plane",
    "M2 fuera": "M2 out",
    "N0 cordón": "N0 chord",
    "M0 cordón": "M0 chord",
    "V0 cordón": "V0 chord",
    "F0 opuesta": "F0 opposite",
    "Nudo de armadura HSS": "HSS truss joint",
    "el cordón": "the chord",
    "la diagonal 1": "branch 1",
    "la diagonal 2": "branch 2",
    "la separación entre las diagonales": "the gap between the branches",
    "un cordón redondo solo recibe diagonales redondas": "a round chord takes only round branches",
    "una diagonal es más ancha que el cordón": "a branch is wider than the chord",
    "§K5 no da un largo efectivo para nudos K de tubos redondos: elija el filete que desarrolla "
    "la pared o CJP":
        "§K5 gives no effective length for K joints of round tubes: choose the fillet that "
        "develops the wall or CJP",
    "§K5 no da un largo efectivo para diagonales redondas en un cordón rectangular: elija el "
    "filete que desarrolla la pared o CJP":
        "§K5 gives no effective length for round branches on a rectangular chord: choose the "
        "fillet that develops the wall or CJP",
    "las diagonales de un nudo K no pueden ser casi paralelas":
        "the branches of a K joint cannot be almost parallel",
    "la distancia al extremo libre del cordón": "the distance to the open end of the chord",
    "la excentricidad del nudo": "the eccentricity of the joint",
    "el traslape": "the overlap",
    "con esa excentricidad las diagonales no se traslapan: redúzcala o elija el nudo con "
    "separación":
        "with that eccentricity the branches do not overlap: reduce it or choose the gapped joint",
    "con esa excentricidad las diagonales se traslapan: auméntela o elija el nudo con traslape":
        "with that eccentricity the branches overlap: increase it or choose the overlapped joint",
    "el traslape debe estar entre 0 y 100 %": "the overlap must be between 0 and 100 %",
    "{branches} en T o Y sobre {chord}": "{branches} in T or Y on {chord}",
    "{branches} en X con {chord}": "{branches} in X with {chord}",
    "{branches} en K con separación sobre {chord}": "{branches} in gapped K on {chord}",
    "{branches} en K con traslape sobre {chord}": "{branches} in overlapped K on {chord}",
    "{label}, {grade}; espesor de diseño {t}": "{label}, {grade}; design thickness {t}",
    "; {d} en el plano de la armadura": "; {d} in the plane of the truss",
    "; extremo libre a {d} de las diagonales": "; open end at {d} from the branches",
    "; continuo": "; continuous",
    "; a {angle}° del cordón": "; at {angle}° from the chord",
    ", garganta {t}": ", throat {t}",
    ", tamaño {w}": ", size {w}",
    "Cordón": "Chord",
    "Diagonal {n}": "Branch {n}",
    "Diagonal 1": "Branch 1",
    "Diagonal 2": "Branch 2",
    "Geometría que resulta": "Resulting geometry",
    "Excentricidad e": "Eccentricity e",
    "Traslape": "Overlap",
    "Traslape O_v": "Overlap O_v",
    "Separación g": "Gap g",
    "β efectivo": "Effective β",
    "N sen θ": "Normal part",
    "Como K": "As K",
    "Como Y": "As Y",
    "Como X": "As X",
    "Izquierda": "Left",
    "Derecha": "Right",
    "Fuerzas en el nudo": "Forces at the joint",
    "la diagonal {n} se suelda sobre la otra": "branch {n} is welded on the other",
    "Diagonal {n} a {angle}° del cordón: por debajo de {limit}° confirme con el taller que el "
    "talón se puede soldar y dé la garganta efectiva.":
        "Branch {n} at {angle}° from the chord: below {limit}° confirm with the shop that the "
        "heel can be welded and give the effective throat.",
    "Las dos diagonales forman menos de 30° entre sí: confirme con el taller que se puede soldar "
    "entre ellas.":
        "The two branches form less than 30° with each other: confirm with the shop that the weld "
        "between them can be made.",
    "Las diagonales están demasiado separadas para equilibrarse en la cara del cordón: el nudo se "
    "calcula como dos nudos Y.":
        "The branches are too far apart to balance each other on the face of the chord: the joint "
        "is designed as two Y joints.",
    "N1 y N2 son las fuerzas de las diagonales y N0 la del cordón a la izquierda del nudo, "
    "positivas en tracción. M0 es el momento del cordón a la izquierda, positivo si comprime la "
    "cara de la diagonal 1. F0 es la fuerza de una correa o un colgante en la cara sin "
    "diagonales, positiva si tira de ella. El lado derecho del cordón sale del equilibrio.":
        "N1 and N2 are the forces of the branches and N0 the one of the chord on the left of the "
        "joint, positive in tension. M0 is the moment of the chord on the left, positive if it "
        "compresses the face of branch 1. F0 is the force of a purlin or a hanger on the face "
        "without branches, positive if it pulls on it. The right side of the chord comes from "
        "equilibrium.",
    "Sin V0 en los casos de carga, la fuerza perpendicular al cordón se reparte por mitades a "
    "cada lado del nudo.":
        "Without V0 in the load cases, half of the force normal to the chord goes to each side of "
        "the joint.",
    "Límites de aplicación": "Limits of applicability",
    "Las resistencias del Capítulo K y de la Guía de Diseño 24 solo valen dentro de estos "
    "límites: fuera de ellos el nudo no cumple. Algunos dependen de la combinación; se muestra el "
    "caso más desfavorable de cada uno.":
        "The strengths of Chapter K and of Design Guide 24 hold only within these limits: outside "
        "them the joint does not pass. Some depend on the combination; the worst case of each one "
        "is shown.",
    "Con el cordón {label} el nudo cumple en todas las combinaciones.":
        "With the chord {label} the joint passes in every combination.",
    "Con diagonales {label} el nudo cumple en todas las combinaciones.":
        "With branches {label} the joint passes in every combination.",
    "Perfiles que cumplen, sin otros cambios": "Sections that pass, without other changes",
    "AISC 360-22 (Capítulos H, J y K) y Guía de Diseño 24 de AISC, 2.ª ed.":
        "AISC 360-22 (Chapters H, J and K) and AISC Design Guide 24, 2nd ed.",
    "{name}: nudo de armadura HSS, {title}": "{name}: HSS truss joint, {title}",
    "Geometría del nudo": "Geometry of the joint",
    "Signos de las fuerzas": "Signs of the forces",
    "Reparto entre K, Y y X": "Split between K, Y and X",
    "Aumente el espesor del cordón (la resistencia crece casi con su cuadrado) o use diagonales "
    "más anchas: β cerca de 0.7 a 0.8 suele ser lo más económico.":
        "Increase the thickness of the chord (the strength grows almost with its square) or use "
        "wider branches: β around 0.7 to 0.8 is usually the most economical.",
    "Aumente el espesor del cordón o use diagonales más anchas.":
        "Increase the thickness of the chord or use wider branches.",
    "Aumente el espesor de la diagonal, use un cordón de pared más gruesa o, en un nudo "
    "traslapado, aumente el traslape.":
        "Increase the thickness of the branch, use a chord with a thicker wall or, in an "
        "overlapped joint, increase the overlap.",
    "Use un cordón de pared más gruesa: con diagonales casi tan anchas como él, la fuerza baja "
    "por sus paredes laterales.":
        "Use a chord with a thicker wall: with branches almost as wide as the chord, the force "
        "goes down its sidewalls.",
    "Use un cordón de pared más gruesa o de menor altura.":
        "Use a chord with a thicker wall or less depth.",
    "Use un cordón de más altura o de pared más gruesa: entre las dos diagonales toma toda la "
    "fuerza perpendicular.":
        "Use a deeper chord or one with a thicker wall: between the two branches it takes the "
        "whole normal force.",
    "Aumente el espesor del cordón o reduzca el momento fuera del plano con arriostramiento.":
        "Increase the thickness of the chord or reduce the out-of-plane moment with bracing.",
    "Use un cordón de más área: la fuerza axial y el momento junto al nudo agotan su sección. En "
    "un nudo K, reducir la excentricidad baja el momento.":
        "Use a chord with more area: the axial force and the moment next to the joint exhaust its "
        "section. In a K joint, a smaller eccentricity lowers the moment.",
    "Es la suma de la fuerza axial y los momentos de la diagonal: aumente el espesor del cordón, "
    "el ancho de la diagonal o reduzca los momentos.":
        "It is the sum of the axial force and the moments of the branch: increase the thickness "
        "of the chord or the width of the branch, or reduce the moments.",
    "Aumente el filete al mínimo de la tabla J2.4 para el espesor más delgado.":
        "Increase the fillet to the minimum of Table J2.4 for the thinner part.",
    "Aumente el filete, dé la garganta que resulta del bisel o use penetración completa.":
        "Increase the fillet, give the throat that results from the bevel or use complete "
        "penetration.",
    "Aleje las diagonales del extremo libre del cordón o ciérrelo con una placa de tapa.":
        "Move the branches away from the open end of the chord or close it with a cap plate.",
    "Fuera de los límites del Capítulo K: use un cordón de pared más gruesa.":
        "Outside the limits of Chapter K: use a chord with a thicker wall.",
    "Fuera de los límites del Capítulo K: use diagonales de pared más gruesa.":
        "Outside the limits of Chapter K: use branches with a thicker wall.",
    "Fuera de los límites del Capítulo K: use diagonales más anchas o un cordón más angosto. Una "
    "diagonal redonda en un cordón rectangular tampoco puede ser demasiado ancha.":
        "Outside the limits of Chapter K: use wider branches or a narrower chord. A round branch "
        "on a rectangular chord cannot be too wide either.",
    "Fuera de los límites del Capítulo K: use tubos cuyo lado mayor no pase del doble del menor.":
        "Outside the limits of Chapter K: use tubes whose larger side is no more than twice the "
        "smaller one.",
    "Fuera de los límites del Capítulo K: use un acero de F_y no mayor de 52 ksi y F_y/F_u no "
    "mayor de 0.8 (A500 Gr. C se acepta).":
        "Outside the limits of Chapter K: use a steel with F_y no greater than 52 ksi and F_y/F_u "
        "no greater than 0.8 (A500 Gr. C is accepted).",
    "Fuera de los límites del Capítulo K: acerque las diagonales para bajar la excentricidad, o "
    "sepárelas si es negativa.":
        "Outside the limits of Chapter K: bring the branches closer to lower the eccentricity, or "
        "move them apart if it is negative.",
    "Fuera de los límites del Capítulo K: ajuste la separación entre las diagonales. Debe dejar "
    "lugar a las soldaduras y no ser tan grande que cada una trabaje sola.":
        "Outside the limits of Chapter K: adjust the gap between the branches. It must leave room "
        "for the welds and not be so large that each one works alone.",
    "Fuera de los límites del Capítulo K: use un traslape entre 25 y 100 %.":
        "Outside the limits of Chapter K: use an overlap between 25 and 100 %.",
    "Fuera de los límites del Capítulo K: use diagonales de tamaño más parecido y, si se "
    "traslapan, suelde la más angosta y delgada sobre la otra.":
        "Outside the limits of Chapter K: use branches closer in size and, if they overlap, weld "
        "the narrower and thinner one on the other.",
    "Las resistencias con momento fuera del plano solo valen para una diagonal a 90° del cordón.":
        "The strengths with out-of-plane moment hold only for a branch at 90° to the chord.",
    "Cordón continuo y sin agujeros en el nudo; diagonales cortadas a la forma de la cara del "
    "cordón, con sus ejes en el plano de la armadura.":
        "Chord continuous and without holes at the joint; branches cut to the shape of the face "
        "of the chord, with their axes in the plane of the truss.",
    "Soldadura en todo el contorno de cada diagonal, sin empezar ni terminar en las esquinas, con "
    "procedimiento y soldadores calificados para uniones de tubos según AWS D1.1.":
        "Weld all around each branch, without starting or stopping at the corners, with a "
        "procedure and welders qualified for tubular joints per AWS D1.1.",
    "Los ángulos entre las caras cambian alrededor de la diagonal: la garganta de los datos debe "
    "lograrse también en el talón y en la punta.":
        "The angles between the faces change around the branch: the throat of the data must also "
        "be achieved at the heel and at the toe.",
    "La diagonal {n} se suelda sobre la otra. Suelde primero todo el contorno de la que va por "
    "debajo, también la parte que queda oculta.":
        "Branch {n} is welded on the other. First weld all around the one below, including the "
        "part that becomes hidden.",
    "Si la parte oculta no se suelda, las componentes de las diagonales perpendiculares al cordón "
    "no deben diferir en más de 20 %.":
        "If the hidden part is not welded, the components of the branches normal to the chord "
        "must not differ by more than 20 %.",
    "Separación entre las diagonales con la tolerancia de fabricación: medida entre las puntas, "
    "sobre la cara del cordón y sin contar las soldaduras.":
        "Gap between the branches within the fabrication tolerance: measured between the toes, on "
        "the face of the chord and without counting the welds.",
    "Distancia del extremo libre del cordón a la diagonal no menor que la de los datos.":
        "Distance from the open end of the chord to the branch not less than the one of the data.",
    "Nudos planos de tubos HSS soldados directamente, sin placas de refuerzo del cordón, según "
    "AISC 360-22 Capítulo K y la Guía de Diseño 24 de AISC (2.ª ed.).":
        "Planar joints of directly welded HSS tubes, without reinforcement plates on the chord, "
        "per AISC 360-22 Chapter K and AISC Design Guide 24 (2nd ed.).",
    "Se verifica el nudo y la sección del cordón a cada lado. El pandeo de las barras corresponde "
    "al diseño de la armadura.":
        "The joint and the section of the chord on each side are checked. Buckling of the members "
        "belongs to the design of the truss.",
    "Cada diagonal suma las utilizaciones de las partes de su fuerza que trabajan como K, como Y "
    "y como X en cada combinación.":
        "Each branch adds the utilizations of the parts of its force that work as K, as Y and as "
        "X in each combination.",
    "Sin fatiga ni requisitos sísmicos de AISC 341.":
        "Without fatigue or the seismic requirements of AISC 341.",
    "En los nudos K las diagonales solo llevan fuerza axial: el Capítulo K no da resistencias con "
    "momento.":
        "In K joints the branches carry only axial force: Chapter K gives no strengths with "
        "moment.",
    "Una diagonal redonda en un cordón rectangular se calcula como una cuadrada de lado igual a "
    "su diámetro, con π/4 de su resistencia.":
        "A round branch on a rectangular chord is designed as a square one with a side equal to "
        "its diameter, with π/4 of its strength.",
    "Nudo y cordón": "Joint and chord",
    "Separación o traslape": "Gap or overlap",
    "El cordón pasa continuo por el nudo. Un cordón redondo solo recibe diagonales redondas.":
        "The chord runs continuous through the joint. A round chord takes only round branches.",
    "En un nudo K es la de la izquierda; en un nudo X, la de arriba.":
        "In a K joint it is the left one; in an X joint, the upper one.",
    "En un nudo K es la de la derecha; en un nudo X, la de abajo.":
        "In a K joint it is the right one; in an X joint, the lower one.",
    "Solo para nudos K y N.": "Only for K and N joints.",
    "Tubo": "Tube",
    "Lado mayor fuera del plano": "Larger side out of plane",
    "Ángulo θ con el cordón": "Angle θ with the chord",
    "Garganta efectiva": "Effective throat",
    "Tipo de nudo": "Type of joint",
    "Acero del cordón": "Steel of the chord",
    "De las diagonales al extremo libre": "From the branches to the open end",
    "La diagonal 1 se inclina hacia": "Branch 1 leans to the",
    "La derecha": "Right",
    "La izquierda": "Left",
    "Posición de las diagonales": "Position of the branches",
    "Por la separación o el traslape": "By the gap or the overlap",
    "Por la excentricidad": "By the eccentricity",
    "Diagonal que va encima": "Overlapping branch",
    "El momento por e ya está en M0": "The moment from e is already in M0",
    "Igual a la diagonal 1, salvo el ángulo": "Same as branch 1, except the angle",
    "Solo rectangulares. Sin marcar, el lado mayor va en el plano de la armadura":
        "Rectangular ones only. If unchecked, the larger side lies in the plane of the truss",
    "HSS o PIPE del catálogo AISC": "HSS or PIPE of the AISC catalogue",
    "Entre los ejes, de 15° a 90°. Por debajo de 30° la soldadura del talón es difícil":
        "Between the axes, from 15° to 90°. Below 30° the weld at the heel is difficult",
    "La garganta se toma como 0.707 del tamaño: vale para caras a 90°":
        "The throat is taken as 0.707 of the size: it holds for faces at 90°",
    "Vacío: la del filete. Con las caras a otro ángulo o con bisel, dé la real":
        "Empty: the one of the fillet. With faces at another angle or with a bevel, give the real "
        "one",
    "Por ejemplo: NA-1, nudo 4": "For example: NA-1, joint 4",
    "Vacío: el cordón continúa a los dos lados": "Empty: the chord continues on both sides",
    "Solo T, Y y X: al alejarse del cordón": "Only T, Y and X: as it leaves the chord",
    "El programa calcula el dato que no se da": "The program works out the value that is not given",
    "Entre las puntas de las diagonales, sobre la cara del cordón":
        "Between the toes of the branches, on the face of the chord",
    "Parte de la huella de la diagonal de encima que cae sobre la otra":
        "Part of the footprint of the overlapping branch that lies on the other one",
    "La que se suelda sobre la otra: la más angosta y de pared más delgada":
        "The one welded on the other: the narrower one, with the thinner wall",
    "Del eje del cordón al cruce de los ejes de las diagonales; positiva si se cruzan más lejos "
    "de ellas":
        "From the axis of the chord to the crossing of the axes of the branches; positive if they "
        "cross farther from the branches",
    "Márquelo si el modelo de la armadura tiene la excentricidad":
        "Check it if the model of the truss has the eccentricity",
    "Casos de carga de servicio, del análisis de la armadura. N1 y N2: fuerza de cada diagonal "
    "(tracción positiva, compresión negativa). M en el plano, positivo en sentido antihorario "
    "sobre el nudo, y M fuera del plano, en la cara del cordón: solo en nudos T, Y y X. Del "
    "cordón, a la izquierda del nudo: N0 (tracción positiva), M0 (positivo si comprime la cara de "
    "la diagonal 1) y V0 (positivo hacia esa cara); el lado derecho sale del equilibrio. Sin V0, "
    "la fuerza perpendicular se reparte por mitades. F0: correa o colgante en la cara sin "
    "diagonales, positiva si tira de ella. Las combinaciones ASCE 7 (LRFD o ASD) se generan de "
    "los tipos. Un número sin unidad se toma en las unidades del proyecto.":
        "Service load cases, from the analysis of the truss. N1 and N2: force of each branch "
        "(tension positive, compression negative). M in plane, positive counterclockwise on the "
        "joint, and M out of plane, at the face of the chord: only in T, Y and X joints. Of the "
        "chord, on the left of the joint: N0 (tension positive), M0 (positive if it compresses "
        "the face of branch 1) and V0 (positive towards that face); the right side comes from "
        "equilibrium. Without V0, half of the normal force goes to each side. F0: purlin or "
        "hanger on the face without branches, positive if it pulls on it. The ASCE 7 combinations "
        "(LRFD or ASD) are generated from the types. A number without a unit is taken in the "
        "project units.",
    "el ángulo de {who} debe estar entre 15° y 90°":
        "the angle of {who} must be between 15° and 90°",
    "método de soldadura desconocido: {method}": "unknown weld method: {method}",
    "configuración desconocida: {config}": "unknown configuration: {config}",
    "Los casos de carga tienen valores que este nudo no toma y el cálculo no los cuenta: "
    "{names}.":
        "The load cases have values that this joint does not take and the design leaves them out: "
        "{names}.",
    "Nudos HSS": "HSS joints",
    "Configuraciones, geometría, reparto K, Y y X, estados límite y soldadura de los nudos HSS "
    "(F1 en un campo abre su sección)":
        "Configurations, geometry, K, Y and X split, limit states and weld of the HSS joints (F1 "
        "in a field opens its section)",
    "Calcula las verificaciones de AISC 360-22 (Capítulo K) y de la Guía de Diseño 24, y los "
    "límites de aplicación, para todas las combinaciones":
        "Computes the checks of AISC 360-22 (Chapter K) and of Design Guide 24, and the limits of "
        "applicability, for every combination",
    "Nudo de armadura HSS: {n} combinaciones calculadas.":
        "HSS truss joint: {n} combinations computed.",
    "El nudo está fuera de los límites de aplicación del Capítulo K: sus resistencias no valen y "
    "no cumple.":
        "The joint is outside the limits of applicability of Chapter K: its strengths do not hold "
        "and it does not pass.",
    "Nudos de armadura": "Truss joints",
    "Nudo T o Y": "T or Y joint",
    "Una diagonal o montante HSS soldado directamente a un cordón HSS continuo. Tubos "
    "rectangulares o redondos, fuerza axial y momentos. Cálculo analítico AISC 360-22 Capítulo K "
    "y Guía de Diseño 24.":
        "One HSS diagonal or vertical welded directly to a continuous HSS chord. Rectangular or "
        "round tubes, axial force and moments. Analytic design per AISC 360-22 Chapter K and "
        "Design Guide 24.",
    "Nudo X": "X joint",
    "Dos diagonales HSS soldadas en caras opuestas del cordón: la fuerza de una pasa a la otra a "
    "través de él. Cálculo analítico AISC 360-22 Capítulo K y Guía de Diseño 24.":
        "Two HSS branches welded on opposite faces of the chord: the force of one passes to the "
        "other through it. Analytic design per AISC 360-22 Chapter K and Design Guide 24.",
    "Nudo K o N con separación": "Gapped K or N joint",
    "Dos diagonales HSS en la misma cara del cordón, separadas entre sí. Separación o "
    "excentricidad, límites de aplicación y reparto entre K, Y y X en cada combinación. Cálculo "
    "analítico AISC 360-22 Capítulo K y Guía de Diseño 24.":
        "Two HSS branches on the same face of the chord, apart from each other. Gap or "
        "eccentricity, limits of applicability and split between K, Y and X in each combination. "
        "Analytic design per AISC 360-22 Chapter K and Design Guide 24.",
    "Nudo K o N con traslape": "Overlapped K or N joint",
    "Dos diagonales HSS en la misma cara del cordón, una soldada en parte sobre la otra. Traslape "
    "de 25 a 100 % o excentricidad. Cálculo analítico AISC 360-22 Capítulo K y Guía de Diseño 24.":
        "Two HSS branches on the same face of the chord, one partly welded on the other. Overlap "
        "from 25 to 100 % or eccentricity. Analytic design per AISC 360-22 Chapter K and Design "
        "Guide 24.",
    "diagonales 1 y 2": "branches 1 and 2",
    "diagonal {n}": "branch {n}",
    "a la izquierda": "on the left",
    "a la derecha": "on the right",
    " como {mode}": " as {mode}",
}

# Embedded plate in concrete: project data, checks, advice, fields and report.
_EMBEDDED_PLATE = {
    "Agregue pernos de cabeza, use un diámetro mayor o separe más las filas para bajar la"
    " tracción que deja el momento.":
        "Add headed studs, use a larger diameter or spread the rows more to lower the tension"
        " that the moment leaves.",
    "Agregue pernos de cabeza o use un diámetro mayor.":
        "Add headed studs or use a larger diameter.",
    "Use pernos de cabeza más largos, separe más las filas, acerque los pernos de la "
    "placa simple al concreto (a menor) o agregue refuerzo de anclaje a tracción.":
        "Use longer headed studs, spread the rows more, bring the bolts of the shear tab "
        "closer to the concrete (smaller a) or add anchor reinforcement in tension.",
    "Agregue pernos de cabeza o use un diámetro mayor: su cabeza apoya en más área de "
    "concreto.":
        "Add headed studs or use a larger diameter: their head bears on more concrete.",
    "Aleje los pernos de cabeza del borde o sepárelos más.":
        "Move the headed studs away from the edge or spread them more.",
    "Use pernos de cabeza más largos o sepárelos más.":
        "Use longer headed studs or spread them more.",
    "Los pernos trabajan a tracción y corte a la vez: mejore primero la verificación de "
    "tracción o de corte de mayor ratio.":
        "The studs work in tension and shear at the same time: first improve the tension or "
        "shear check with the larger ratio.",
    "Alargue las barras del refuerzo de anclaje más allá de la superficie de rotura, use "
    "barras más delgadas o acérquelas al perno.":
        "Extend the bars of the anchor reinforcement farther beyond the breakout surface, use"
        " thinner bars or bring them closer to the stud.",
    "Agregue ramas de refuerzo de anclaje o use barras de mayor diámetro.":
        "Add legs of anchor reinforcement or use bars of larger diameter.",
    "Alargue las horquillas más allá de la superficie de rotura o use barras más "
    "delgadas.":
        "Extend the hairpins farther beyond the breakout surface or use thinner bars.",
    "Agregue ramas de horquilla o use barras de mayor diámetro.":
        "Add hairpin legs or use bars of larger diameter.",
    "Agregue pernos de cabeza, use un diámetro mayor o pernos más largos.":
        "Add headed studs, use a larger diameter or longer studs.",
    "Aleje la placa del borde hacia el que empuja el corte, agregue refuerzo de borde "
    "(ψ_c,V de 1.2 o 1.4) o use horquillas de refuerzo de anclaje a corte.":
        "Move the plate away from the edge that the shear pushes, add edge reinforcement "
        "(ψ_c,V of 1.2 or 1.4) or use hairpins as anchor reinforcement in shear.",
    "Use una columna más ancha, centre la placa, acerque las columnas de pernos o agregue"
    " refuerzo de borde (ψ_c,V de 1.2 o 1.4).":
        "Use a wider column, centre the plate, bring the stud columns closer or add edge "
        "reinforcement (ψ_c,V of 1.2 or 1.4).",
    "Centre la placa simple en el grupo de pernos o separe más las filas: baja la "
    "torsión.":
        "Centre the shear tab on the stud group or spread the rows more: it lowers the "
        "torsion.",
    "Use una placa embebida más gruesa: reparte la compresión en más área de concreto.":
        "Use a thicker embedded plate: it spreads the compression over more concrete.",
    "Aumente el espesor de la placa embebida o acerque los pernos de cabeza a la placa "
    "simple.":
        "Increase the thickness of the embedded plate or bring the headed studs closer to the"
        " shear tab.",
    "Aumente el espesor de la placa embebida.":
        "Increase the thickness of the embedded plate.",
    "Agregue barras verticales, use un muro o una columna de mayor espesor o reduzca la "
    "distancia a.":
        "Add vertical bars, use a thicker wall or column or reduce the distance a.",
    "Separe los pernos de cabeza al menos 4 veces su diámetro.":
        "Space the headed studs at least 4 times their diameter.",
    "Use una placa embebida más gruesa o pernos de menor diámetro.":
        "Use a thicker embedded plate or studs of smaller diameter.",
    "Use pernos de cabeza más cortos o un elemento de concreto más grueso: falta "
    "recubrimiento detrás de la cabeza.":
        "Use shorter headed studs or a thicker concrete member: there is not enough cover "
        "behind the head.",
    "Aleje los pernos de cabeza del borde del concreto: falta recubrimiento aun con la "
    "tolerancia de colocación.":
        "Move the headed studs away from the edge of the concrete: there is not enough cover "
        "even with the placement tolerance.",
    "Use una placa embebida más alta o una placa simple más corta: la soldadura debe "
    "caber aun con la tolerancia de colocación.":
        "Use a taller embedded plate or a shorter shear tab: the weld must fit even with the "
        "placement tolerance.",
    "Acerque el refuerzo de anclaje a los pernos: a no más de 0.5 h_ef.":
        "Bring the anchor reinforcement closer to the studs: at no more than 0.5 h_ef.",
    "Use una placa embebida más gruesa.":
        "Use a thicker embedded plate.",
    "Reduzca la distancia a o aumente el espesor de la placa simple.":
        "Reduce the distance a or increase the thickness of the shear tab.",
    "La reacción de la viga actúa en estos pernos: una distancia a menor baja la tracción"
    " de los pernos de cabeza.":
        "The reaction of the beam acts at these bolts: a smaller distance a lowers the "
        "tension of the headed studs.",
    "Vista desde la viga. Las verificaciones usan la peor posición de la placa dentro de "
    "la tolerancia de colocación.":
        "Seen from the beam. The checks use the worst position of the plate within the "
        "placement tolerance.",
    "Pernos con cabeza de AWS D1.1, tipo B, soldados a la cara posterior de la placa.":
        "AWS D1.1 type B headed studs, welded to the back of the plate.",
    "Un borde que no se da se toma lejos: no limita la resistencia.":
        "An edge that is not given is taken as far away: it does not limit the strength.",
    "El momento de la conexión se reparte arriba y abajo de la placa; f'c y el espesor "
    "son los de la página Concreto.":
        "The moment of the connection is shared above and below the plate; f'c and the "
        "thickness are those of the Concrete page.",
    "Barras que cosen el cono de rotura y se anclan a los dos lados.":
        "Bars that sew the breakout cone and are anchored on both sides.",
    "Viga y configuración":
        "Beam and configuration",
    "Pernos de la viga":
        "Beam bolts",
    "Placa embebida":
        "Embedded plate",
    "Pernos de cabeza":
        "Headed studs",
    "Barras del muro o columna":
        "Bars of the wall or column",
    "Refuerzo de anclaje":
        "Anchor reinforcement",
    "la placa embebida necesita al menos dos pernos de cabeza":
        "the embedded plate needs at least two headed studs",
    "hay pernos de cabeza o parte de la placa simple fuera de la placa embebida":
        "there are headed studs or part of the shear tab outside the embedded plate",
    "no hay un perno de cabeza estándar de ese diámetro":
        "there is no standard headed stud of that diameter",
    "hay pernos de cabeza fuera del concreto: aleje la placa del borde (cuenta la "
    "tolerancia de colocación)":
        "there are headed studs outside the concrete: move the plate away from the edge (the "
        "placement tolerance counts)",
    "la tolerancia de colocación no puede ser negativa":
        "the placement tolerance cannot be negative",
    "los pernos de cabeza y el concreto no pueden equilibrar las fuerzas de la placa":
        "the headed studs and the concrete cannot balance the forces of the plate",
    "Por ejemplo: PE-1, muro eje 3":
        "For example: PE-1, wall at grid 3",
    "Convencional: una línea de pernos con a ≤ 3½ in. Extendida: una o dos líneas más "
    "lejos del concreto":
        "Conventional: one bolt line with a ≤ 3½ in. Extended: one or two lines farther from "
        "the concrete",
    "Separación de la viga al concreto":
        "Gap from the beam to the concrete",
    "Vacío: viga sin destaje":
        "Empty: uncoped beam",
    "a (cara del concreto a la primera línea de pernos)":
        "a (face of the concrete to the first bolt line)",
    "Es la palanca del momento V·a que llega a los pernos de cabeza":
        "It is the lever of the moment V·a that reaches the headed studs",
    "Placa extendida con dos líneas":
        "Extended tab with two lines",
    "Placa simple: a la derecha del centro":
        "Shear tab: to the right of the centre",
    "Posición de diseño, vista desde la viga; negativo: a la izquierda":
        "Design position, seen from the beam; negative: to the left",
    "Placa simple: arriba del centro":
        "Shear tab: above the centre",
    "Del centro de la placa embebida al centro de la placa simple":
        "From the centre of the embedded plate to the centre of the shear tab",
    "Tolerancia de colocación horizontal ±":
        "Horizontal placement tolerance ±",
    "Vacío: 1 in":
        "Empty: 1 in",
    "Tolerancia de colocación vertical ±":
        "Vertical placement tolerance ±",
    "Franja que apoya en el concreto":
        "Strip that bears on the concrete",
    "Alrededor de la placa simple. Vacío: dos veces el espesor de la placa embebida":
        "Around the shear tab. Empty: twice the thickness of the embedded plate",
    "Estándar: 3/8, 1/2, 5/8, 3/4, 7/8 o 1 in":
        "Standard: 3/8, 1/2, 5/8, 3/4, 7/8 or 1 in",
    "Largo nominal, antes de soldar":
        "Nominal length, before welding",
    "El programa descuenta lo que se funde al soldar":
        "The program takes off what melts when welding",
    "Columnas de pernos":
        "Stud columns",
    "Separación horizontal":
        "Horizontal spacing",
    "Al menos 4 diámetros":
        "At least 4 diameters",
    "Solo en el contorno":
        "Only on the outline",
    "Sin los pernos interiores":
        "Without the inner studs",
    "F_u de los pernos":
        "F_u of the studs",
    "F_y de los pernos":
        "F_y of the studs",
    "Columna rectangular":
        "Rectangular column",
    "Espesor en la dirección de los pernos":
        "Thickness in the direction of the studs",
    "De la cara con la placa":
        "Of the face with the plate",
    "Placa: a la derecha del eje de la columna":
        "Plate: to the right of the column axis",
    "Centro de la placa embebida, visto desde la viga; negativo: a la izquierda":
        "Centre of the embedded plate, seen from the beam; negative: to the left",
    "Borde izquierdo desde el centro de la placa":
        "Left edge from the centre of the plate",
    "Vacío: el muro sigue lejos":
        "Empty: the wall continues far away",
    "Borde derecho desde el centro de la placa":
        "Right edge from the centre of the plate",
    "Borde superior desde el centro de la placa":
        "Top edge from the centre of the plate",
    "Borde inferior desde el centro de la placa":
        "Bottom edge from the centre of the plate",
    "Vacío: el elemento continúa. El corte de la viga empuja hacia este borde":
        "Empty: the member continues. The shear of the beam pushes toward this edge",
    "Sin marcar solo si el análisis muestra que no se fisura en servicio":
        "Untick only if the analysis shows that it does not crack in service",
    "Tipo de concreto":
        "Type of concrete",
    "Liviano con arena (λ = 0.85)":
        "Sand-lightweight (λ = 0.85)",
    "Amarra el posible cono de rotura: φ = 0.75 en vez de 0.70":
        "It ties the possible breakout cone: φ = 0.75 instead of 0.70",
    "Refuerzo de borde":
        "Edge reinforcement",
    "Entre los pernos y el borde, en concreto fisurado":
        "Between the studs and the edge, in cracked concrete",
    "Sin refuerzo de borde":
        "No edge reinforcement",
    "Barra No. 4 o mayor en el borde (ψ_c,V = 1.2)":
        "No. 4 bar or larger at the edge (ψ_c,V = 1.2)",
    "Barra No. 4 o mayor con estribos a 4 in (ψ_c,V = 1.4)":
        "No. 4 bar or larger with stirrups at 4 in (ψ_c,V = 1.4)",
    "Refuerzo en las esquinas":
        "Reinforcement at the corners",
    "Deja usar el coeficiente de pernos soldados cerca de una esquina":
        "It allows the coefficient of welded studs near a corner",
    "Verificar la flexión del elemento":
        "Check the bending of the member",
    "Iguales en las dos caras":
        "The same on both faces",
    "De la cara al eje de las barras":
        "From the face to the axis of the bars",
    "Carga axial mayorada (compresión +)":
        "Factored axial force (compression +)",
    "En un muro, la de la franja que trabaja con la conexión":
        "In a wall, that of the strip that works with the connection",
    "α: parte del momento a un lado":
        "α: part of the moment on one side",
    "0.5 con igual rigidez arriba y abajo; 1.0 es lo más desfavorable":
        "0.5 with equal stiffness above and below; 1.0 is the least favourable",
    "Tracción: barras junto a los pernos":
        "Tension: bars next to the studs",
    "Reemplazan la rotura del concreto a tracción":
        "They replace the concrete breakout in tension",
    "Tracción: diámetro":
        "Tension: diameter",
    "Tracción: ramas por perno":
        "Tension: legs per stud",
    "Tracción: del perno a la rama":
        "Tension: from the stud to the leg",
    "No más de 0.5 h_ef":
        "No more than 0.5 h_ef",
    "Tracción: recubrimiento en la cara de la placa":
        "Tension: cover at the face of the plate",
    "Tracción: largo recto más allá de la rotura":
        "Tension: straight length beyond the breakout",
    "Tracción: separación entre barras":
        "Tension: spacing between bars",
    "Tracción: recubrimiento lateral":
        "Tension: side cover",
    "Tracción: gancho dentro de estribos":
        "Tension: hook inside stirrups",
    "Tracción: dentro del núcleo de la columna":
        "Tension: inside the core of the column",
    "Tracción: f_y":
        "Tension: f_y",
    "Corte: horquillas hacia el borde":
        "Shear: hairpins toward the edge",
    "Reemplazan la rotura del concreto hacia el borde superior o inferior":
        "They replace the concrete breakout toward the top or bottom edge",
    "Corte: diámetro":
        "Shear: diameter",
    "Corte: largo recto más allá de la rotura":
        "Shear: straight length beyond the breakout",
    "Corte: recubrimiento al eje o media separación":
        "Shear: cover to the axis or half the spacing",
    "El menor de los dos":
        "The smaller of the two",
    "Placa embebida en muro":
        "Embedded plate in a wall",
    "Viga con placa simple, convencional o extendida, soldada a una placa embebida con "
    "pernos de cabeza en un muro de concreto. Bordes, tolerancia de colocación y refuerzo"
    " de anclaje. Cálculo analítico ACI 318-19 Capítulo 17 y AISC 360-22.":
        "Beam with a shear tab, conventional or extended, welded to an embedded plate with "
        "headed studs in a concrete wall. Edges, placement tolerance and anchor "
        "reinforcement. Analytic design per ACI 318-19 Chapter 17 and AISC 360-22.",
    "Placa embebida en columna":
        "Embedded plate in a column",
    "Viga con placa simple, convencional o extendida, soldada a una placa embebida con "
    "pernos de cabeza en una columna rectangular de concreto. Cálculo analítico ACI "
    "318-19 Capítulo 17 y AISC 360-22.":
        "Beam with a shear tab, conventional or extended, welded to an embedded plate with "
        "headed studs in a rectangular concrete column. Analytic design per ACI 318-19 "
        "Chapter 17 and AISC 360-22.",
    "Apoyos de armadura":
        "Truss supports",
    "Placa embebida en concreto":
        "Embedded plate in concrete",
    "el número de columnas de pernos de cabeza":
        "the number of columns of headed studs",
    "el número de filas de pernos de cabeza":
        "the number of rows of headed studs",
    "el diámetro de los pernos de cabeza":
        "the diameter of the headed studs",
    "el espesor del concreto":
        "the thickness of the concrete",
    "del refuerzo de anclaje a tracción":
        "of the anchor reinforcement in tension",
    "de las horquillas":
        "of the hairpins",
    "{beam} a columna: placa {w} × {h} con {n} pernos de {d}":
        "{beam} to column: plate {w} × {h} with {n} studs of {d}",
    "{beam} a muro: placa {w} × {h} con {n} pernos de {d}":
        "{beam} to wall: plate {w} × {h} with {n} studs of {d}",
    "el largo de los pernos de cabeza":
        "the length of the headed studs",
    "los pernos de cabeza son demasiado cortos":
        "the headed studs are too short",
    "la distancia de la placa a un borde":
        "the distance from the plate to an edge",
    "el eje de las barras verticales debe quedar entre la cara y el centro del concreto":
        "the axis of the vertical bars must be between the face and the centre of the "
        "concrete",
    "la placa simple se sale de la placa embebida":
        "the shear tab goes outside the embedded plate",
    "la placa embebida se sale del concreto":
        "the embedded plate goes outside the concrete",
    "los pernos de cabeza atraviesan el concreto":
        "the headed studs go through the concrete",
    "columna de {b} × {h}":
        "{b} × {h} column",
    "muro de {h}":
        "{h} wall",
    "Bordes del concreto":
        "Edges of the concrete",
    "Fuerzas de la viga en los pernos de la placa simple: V reacción vertical (positiva "
    "hacia abajo) y P axial (positiva en compresión). ACI 318 se usa con combinaciones "
    "LRFD.":
        "Forces of the beam at the bolts of the shear tab: V vertical reaction (positive "
        "downward) and P axial force (positive in compression). ACI 318 is used with LRFD "
        "combinations.",
    "columna de concreto":
        "concrete column",
    "muro de concreto":
        "concrete wall",
    "Límites de la placa simple (Manual, tabla 10-9), separación y distancias a los "
    "bordes de sus pernos (§J3.4 y §J3.5), y separación, diámetro y recubrimiento de los "
    "pernos de cabeza (ACI 318-19 Tabla 17.9.2(a)). No dependen de las cargas: un valor "
    "fuera de estos límites es un error de la disposición.":
        "Limits of the shear tab (Manual, Table 10-9), spacing and edge distances of its "
        "bolts (§J3.4 and §J3.5), and spacing, diameter and cover of the headed studs (ACI "
        "318-19 Table 17.9.2(a)). They do not depend on the loads: a value outside these "
        "limits is a layout error.",
    "la separación horizontal de los pernos de cabeza":
        "the horizontal spacing of the headed studs",
    "la separación vertical de los pernos de cabeza":
        "the vertical spacing of the headed studs",
    "el ancho de la columna":
        "the width of the column",
    "el centro de la placa embebida queda fuera de la columna":
        "the centre of the embedded plate is outside the column",
    "Refuerzo de anclaje a tracción":
        "Anchor reinforcement in tension",
    "Horquillas a corte":
        "Hairpins in shear",
    "{t} × {w} × {h}, {grade}; placa simple a {x} a la derecha y {y} arriba de su centro;"
    " tolerancia de colocación ±{tx} y ±{ty}":
        "{t} × {w} × {h}, {grade}; shear tab {x} to the right and {y} above its centre; "
        "placement tolerance ±{tx} and ±{ty}",
    "{n} de {d} × {l} (AWS D1.1, tipo B), F_u = {Fu}, F_y = {Fy}; {cols} columnas a {g} y"
    " {rows} filas a {s}; h_ef = {hef}":
        "{n} of {d} × {l} (AWS D1.1, type B), F_u = {Fu}, F_y = {Fy}; {cols} columns at {g} "
        "and {rows} rows at {s}; h_ef = {hef}",
    "Momento en la cara del concreto: M = V·a = {M}, con a = {a}. Placa en su lugar; las "
    "verificaciones usan la peor posición dentro de la tolerancia. Compresión en el "
    "concreto: {C}.":
        "Moment at the face of the concrete: M = V·a = {M}, with a = {a}. Plate in its place;"
        " the checks use the worst position within the tolerance. Compression in the "
        "concrete: {C}.",
    "Perno de cabeza":
        "Headed stud",
    "Fuerzas en los pernos de cabeza":
        "Forces in the headed studs",
    "el alto":
        "the height",
    "la parte del momento α":
        "the part of the moment α",
    "el diámetro":
        "the diameter",
    "la distancia al perno":
        "the distance to the stud",
    "el recubrimiento":
        "the cover",
    "el largo recto":
        "the straight length",
    "la distancia al eje":
        "the distance to the axis",
    "la franja que apoya en el concreto":
        "the strip that bears on the concrete",
    "{n} ramas de {d} por perno, a {g} del perno, f_y = {fy}; largo recto de {l} más allá"
    " de la superficie de rotura":
        "{n} legs of {d} per stud, at {g} from the stud, f_y = {fy}; straight length of {l} "
        "beyond the breakout surface",
    "{n} ramas de {d}, f_y = {fy}; largo recto de {l} más allá de la superficie de rotura":
        "{n} legs of {d}, f_y = {fy}; straight length of {l} beyond the breakout surface",
    "{d} cada {s} en cada cara, eje a {a} de la cara, f_y = {fy}; P_u = {p}, α = {share}":
        "{d} at {s} on each face, axis at {a} from the face, f_y = {fy}; P_u = {p}, α = "
        "{share}",
    "ACI 318-19 (Capítulo 17), AISC 360-22, Manual AISC 16.ª ed. (Parte 10) y AWS D1.1 "
    "(pernos de cabeza).":
        "ACI 318-19 (Chapter 17), AISC 360-22, AISC Manual 16th ed. (Part 10) and AWS D1.1 "
        "(headed studs).",
    "{name}: viga de acero a {member} con placa embebida":
        "{name}: steel beam to {member} with an embedded plate",
    "Roturas del concreto a tracción":
        "Concrete failures in tension",
    "Roturas del concreto a corte":
        "Concrete failures in shear",
    "Geometría de pernos":
        "Bolt geometry",
    "desde el centro de la placa: {sides}":
        "from the centre of the plate: {sides}",
    "el diámetro de las barras verticales":
        "the diameter of the vertical bars",
    "la separación de las barras verticales":
        "the spacing of the vertical bars",
    "la distancia de la cara al eje de las barras":
        "the distance from the face to the axis of the bars",
    "f_y de las barras verticales":
        "f_y of the vertical bars",
    "Pernos de cabeza AWS D1.1 tipo B, soldados a la placa por arco con férula en todo su"
    " contorno, con las pruebas de doblado y la inspección visual de AWS D1.1.":
        "AWS D1.1 type B headed studs, arc welded to the plate with a ferrule around their "
        "whole perimeter, with the bend tests and the visual inspection of AWS D1.1.",
    "Placa embebida a ras de la cara del concreto, fija a la formaleta antes del colado y"
    " sin burbujas detrás: el concreto debe vibrarse alrededor de los pernos.":
        "Embedded plate flush with the face of the concrete, fixed to the formwork before the"
        " pour and without voids behind it: the concrete must be vibrated around the studs.",
    "Placa simple soldada en el sitio en la línea de la viga, no en el centro de la placa"
    " embebida, con filetes a ambos lados del tamaño de los datos y sin sobrecalentar el "
    "concreto.":
        "Shear tab welded on site on the line of the beam, not at the centre of the embedded "
        "plate, with fillets on both sides of the size in the data and without overheating "
        "the concrete.",
    "Refuerzo del muro o la columna colocado sin cortar barras para dar paso a los "
    "pernos.":
        "Reinforcement of the wall or column placed without cutting bars to make way for the "
        "studs.",
    "Viga de acero con placa simple, convencional o extendida, soldada a una placa "
    "embebida con pernos de cabeza en un muro o una columna rectangular. La reacción "
    "actúa en los pernos de la placa simple: los pernos de cabeza toman el corte V y el "
    "momento V·a.":
        "Steel beam with a shear tab, conventional or extended, welded to an embedded plate "
        "with headed studs in a wall or a rectangular column. The reaction acts at the bolts "
        "of the shear tab: the headed studs take the shear V and the moment V·a.",
    "Pernos de cabeza y concreto por ACI 318-19 Capítulo 17, con combinaciones LRFD.":
        "Headed studs and concrete per ACI 318-19 Chapter 17, with LRFD combinations.",
    "La tracción de los pernos sale de una placa rígida en la que el concreto solo "
    "trabaja a compresión, en el contorno de la placa simple más una franja a su "
    "alrededor (interpretación del programa). La palanca por flexión de la placa no se "
    "incluye.":
        "The tension of the studs comes from a rigid plate in which the concrete works only "
        "in compression, over the outline of the shear tab plus a strip around it "
        "(interpretation of the program). Prying from the bending of the plate is not "
        "included.",
    "Cada verificación usa la peor posición de la placa dentro de la tolerancia de "
    "colocación.":
        "Each check uses the worst position of the plate within the placement tolerance.",
    "No se cuenta la fricción entre la placa y el concreto.":
        "Friction between the plate and the concrete is not counted.",
    "Sin requisitos sísmicos de anclaje (ACI 318-19 §17.10): no use este resultado para "
    "categorías de diseño sísmico C a F.":
        "No seismic anchorage requirements (ACI 318-19 §17.10): do not use this result for "
        "seismic design categories C to F.",
    "Desviación máxima de la placa en el sitio: {x} a cada lado y {y} arriba o abajo. Si "
    "es mayor, repita el cálculo con la posición medida antes de soldar la viga.":
        "Largest deviation of the plate on site: {x} to each side and {y} up or down. If it "
        "is larger, repeat the calculation with the measured position before welding the "
        "beam.",
    "Refuerzo de anclaje a tracción a los lados de cada perno, a no más de la distancia "
    "de los datos y anclado a los dos lados de la superficie de rotura.":
        "Anchor reinforcement in tension beside each stud, at no more than the distance in "
        "the data and anchored on both sides of the breakout surface.",
    "Horquillas a corte en contacto con los pernos más alejados del borde y lo más cerca "
    "posible de la cara del concreto.":
        "Hairpins in shear in contact with the studs farthest from the edge and as close as "
        "possible to the face of the concrete.",
    "Barra de borde No. 4 o mayor entre los pernos y el borde, con los estribos que "
    "indiquen los datos.":
        "Edge bar No. 4 or larger between the studs and the edge, with the stirrups that the "
        "data give.",
    "La flexión del muro o la columna por el momento de la conexión no se verifica: "
    "faltan sus barras verticales. Revísela en el diseño del concreto.":
        "The bending of the wall or column from the moment of the connection is not checked: "
        "its vertical bars are missing. Review it in the design of the concrete.",
    "Las horquillas no reemplazan la rotura del concreto paralela a los bordes laterales "
    "de la columna, que se verifica siempre.":
        "The hairpins do not replace the concrete breakout parallel to the side edges of the "
        "column, which is always checked.",
    "Pernos de cabeza, roturas del concreto, tolerancia y refuerzo de la placa embebida "
    "(F1 en un campo abre su sección)":
        "Headed studs, concrete failures, tolerance and reinforcement of the embedded plate "
        "(F1 in a field opens its section)",
    "Calcula las verificaciones de ACI 318-19 (Capítulo 17) y de AISC 360-22 para todas "
    "las combinaciones, y la disposición de los pernos":
        "Calculates the checks of ACI 318-19 (Chapter 17) and AISC 360-22 for every "
        "combination, and the bolt layout",
    "Placa embebida: {n} combinaciones calculadas.":
        "Embedded plate: {n} combinations calculated.",
    "Tolerancia de colocación":
        "Placement tolerance",
    "Flexión del muro o la columna":
        "Bending of the wall or column",
    "Casos de carga de servicio de la viga en los pernos de la placa simple: V es la "
    "reacción vertical, positiva hacia abajo, y P la carga axial, positiva en compresión "
    "(negativa: la viga tira de la placa). El momento V·a lo agrega el programa. Las "
    "combinaciones ASCE 7 se generan de los tipos y son LRFD, porque ACI 318 es un código"
    " de resistencia. Un número sin unidad se toma en las unidades del proyecto.":
        "Service load cases of the beam at the bolts of the shear tab: V is the vertical "
        "reaction, positive downward, and P the axial force, positive in compression "
        "(negative: the beam pulls the plate). The program adds the moment V·a. The ASCE 7 "
        "combinations are generated from the types and are LRFD, because ACI 318 is a "
        "strength design code. A number without a unit is taken in the units of the project.",
    "Pernos de cabeza en el modelo CalculiX":
        "Headed studs in the CalculiX model",
    "Placa en la esquina más exigente de la tolerancia: placa simple a {x} a la derecha y"
    " {y} arriba de su centro. Compresión en el concreto: {C}. El modelo cuenta el "
    "espesor de la placa en el momento de los pernos.":
        "Plate at the most demanding corner of the tolerance: shear tab {x} to the right and "
        "{y} above its centre. Compression in the concrete: {C}. The model counts the "
        "thickness of the plate in the moment of the studs.",
    "Modelo CalculiX: concreto elástico que no se fisura, en contacto sin fricción con la"
    " espalda de la placa, y pernos de cabeza sin adherencia. Las roturas del concreto no"
    " salen del modelo: se verifican con ACI 318-19 y las fuerzas que el modelo da a cada"
    " perno.":
        "CalculiX model: elastic concrete that does not crack, in contact without friction "
        "with the back of the plate, and headed studs without bond. The concrete failures do "
        "not come from the model: they are checked with ACI 318-19 and the forces that the "
        "model gives to each stud.",
    "La curva momento-giro no incluye el giro por fisuras del concreto: es más rígida que"
    " un ensayo cerca de la rotura.":
        "The moment-rotation curve does not include the rotation from cracks of the concrete:"
        " it is stiffer than a test near failure.",
    "El modelo CalculiX no cubre las reacciones hacia arriba: esas combinaciones son solo"
    " analíticas.":
        "The CalculiX model does not cover upward reactions: those combinations are only "
        "analytic.",
    "Curva momento-giro de la conexión: giro disponible contra el requerido y rigidez "
    "(simple, PR o FR)":
        "Moment-rotation curve of the connection: available against required rotation, and "
        "stiffness (simple, PR or FR)",
    "Malla, hilos y solver de CalculiX, y corridas en paralelo":
        "Mesh, threads and solver of CalculiX, and parallel runs",
    "Calcula las verificaciones de ACI 318-19 (Capítulo 17) y de AISC 360-22 para todas "
    "las combinaciones y la disposición de los pernos, y resuelve con CalculiX las "
    "combinaciones marcadas en Cargas y la curva momento-giro":
        "Calculates the checks of ACI 318-19 (Chapter 17) and AISC 360-22 for every "
        "combination and the bolt layout, and solves with CalculiX the combinations ticked in"
        " Loads and the moment-rotation curve",
    "El modelo CalculiX no cubre reacciones hacia arriba: {names} solo tiene "
    "verificaciones analíticas.":
        "The CalculiX model does not cover upward reactions: {names} only has analytic "
        "checks.",
    "FEM: deformación plástica de la placa embebida":
        "FEM: plastic strain of the embedded plate",
    "FEM: aplastamiento del concreto bajo la placa embebida":
        "FEM: bearing of the concrete under the embedded plate",
    "Giro al llegar los pernos de cabeza o el concreto a su resistencia nominal":
        "Rotation when the headed studs or the concrete reach their nominal strength",
    "rotura de los pernos de cabeza o del concreto":
        "failure of the headed studs or of the concrete",
    "rotura del anclaje {t} rad":
        "failure of the anchorage {t} rad",
    "resistencia nominal de los pernos de cabeza":
        "nominal strength of the headed studs",
    "El concreto rompe antes de que fluyan los pernos: use pernos más largos o de menor "
    "diámetro, sepárelos más, agregue refuerzo de anclaje o elija otra opción sísmica.":
        "The concrete fails before the studs yield: use longer studs or a smaller diameter, "
        "spread them more, add anchor reinforcement or choose another seismic option.",
    "Use pernos de cabeza más largos: a tracción sísmica deben poder estirarse en 8 "
    "diámetros.":
        "Use longer headed studs: under seismic tension they must be able to stretch along 8 "
        "diameters.",
    "Las combinaciones con Ω0 se agregan en Cargas. El programa revisa en cada "
    "combinación si el sismo da más del 20 % de la tracción o del corte.":
        "The combinations with Ω0 are added in Loads. In each combination the program checks "
        "whether the earthquake gives more than 20 % of the tension or of the shear.",
    "Categoría de diseño sísmico C a F":
        "Seismic design category C to F",
    "Aplica ACI 318-19 §17.10. Necesita un caso de carga de tipo E":
        "Applies ACI 318-19 §17.10. It needs a load case of type E",
    "Cómo se protegen los anclajes":
        "How the anchors are protected",
    "Fuerzas con sobrerresistencia Ω0 (§17.10.5.3(d), §17.10.6.3(c))":
        "Forces with overstrength Ω0 (§17.10.5.3(d), §17.10.6.3(c))",
    "Pernos dúctiles a tracción y Ω0 a corte (§17.10.5.3(a))":
        "Ductile studs in tension and Ω0 in shear (§17.10.5.3(a))",
    "Fluencia de la placa simple (§17.10.5.3(b), §17.10.6.3(a))":
        "Yielding of the shear tab (§17.10.5.3(b), §17.10.6.3(a))",
    "Máximo que entrega la viga (§17.10.5.3(c), §17.10.6.3(b))":
        "Largest force that the beam delivers (§17.10.5.3(c), §17.10.6.3(b))",
    "R_y de la placa simple":
        "R_y of the shear tab",
    "AISC 341, Tabla A3.2. ASTM A572 Gr. 50: 1.1; ASTM A36: 1.3":
        "AISC 341, Table A3.2. ASTM A572 Gr. 50: 1.1; ASTM A36: 1.3",
    "Reacción máxima que entrega la viga":
        "Largest reaction that the beam delivers",
    "Mayorada, en los pernos de la placa simple":
        "Factored, at the bolts of the shear tab",
    "Axial máxima que entrega la viga":
        "Largest axial force that the beam delivers",
    "Vacío: la de cada combinación":
        "Empty: that of each combination",
    "el diseño sísmico necesita combinaciones con sismo: agregue un caso de tipo E y, con"
    " Ω0, las combinaciones con sobrerresistencia en Cargas":
        "the seismic design needs combinations with earthquake: add a case of type E and, "
        "with Ω0, the overstrength combinations in Loads",
    "la reacción máxima que entrega la viga":
        "the largest reaction that the beam delivers",
    "Los pernos y el concreto se diseñan para las combinaciones con Ω0.":
        "The studs and the concrete are designed for the combinations with Ω0.",
    "Los pernos deben fluir a tracción antes de que rompa el concreto: su tracción es la "
    "del sismo a nivel de resistencia, y su corte, el de las combinaciones con Ω0.":
        "The studs must yield in tension before the concrete fails: their tension is that of "
        "the earthquake at strength level, and their shear, that of the combinations with Ω0.",
    "Los pernos y el concreto se diseñan para las fuerzas con que fluye la placa simple, "
    "con 1.1 R_y F_y. La placa simple se verifica con el sismo a nivel de resistencia.":
        "The studs and the concrete are designed for the forces with which the shear tab "
        "yields, with 1.1 R_y F_y. The shear tab is checked with the earthquake at strength "
        "level.",
    "Los pernos y el concreto se diseñan para la reacción máxima que entrega la viga, "
    "dada por el ingeniero.":
        "The studs and the concrete are designed for the largest reaction that the beam "
        "delivers, given by the engineer.",
    "Diseño sísmico de los anclajes":
        "Seismic design of the anchors",
    "Donde el sismo da más del 20 % de la tracción, la resistencia del concreto a "
    "tracción se multiplica por 0.75 (§17.10.5.4). Donde no pasa del 20 %, valen las "
    "fuerzas con el sismo a nivel de resistencia y no hay reducción.":
        "Where the earthquake gives more than 20 % of the tension, the strength of the "
        "concrete in tension is multiplied by 0.75 (§17.10.5.4). Up to 20 %, the forces with "
        "the earthquake at strength level hold and there is no reduction.",
    "ACI 318-19 §17.10, categorías de diseño sísmico C a F. Opción: {option}.":
        "ACI 318-19 §17.10, seismic design categories C to F. Option: {option}.",
    "Sismo en la tracción":
        "Earthquake in the tension",
    "Más del 20 %":
        "More than 20 %",
    "Sismo en el corte":
        "Earthquake in the shear",
    "V para la tracción":
        "V for the tension",
    "V para el corte":
        "V for the shear",
    "El Capítulo 17 de ACI 318-19 no cubre anclajes en zonas de articulación plástica "
    "(§17.10.2): revise que la placa quede fuera de ellas.":
        "Chapter 17 of ACI 318-19 does not cover anchors in plastic hinge zones (§17.10.2): "
        "check that the plate is outside them.",
    "Sin requisitos sísmicos de anclaje (ACI 318-19 §17.10): no use este resultado para "
    "categorías de diseño sísmico C a F sin activar la página Sismo.":
        "Without the seismic requirements for anchors (ACI 318-19 §17.10): do not use this "
        "result for seismic design categories C to F without turning on the Seismic page.",
    "Pernos dúctiles: el vástago debe poder estirarse 8 diámetros sin adherencia. El "
    "programa revisa el largo, no la forma de lograrlo.":
        "Ductile studs: the shank must be able to stretch along 8 diameters without bond. The"
        " program checks the length, not how it is achieved.",
    "Fluencia de la placa simple: el modelo CalculiX no se carga hasta esa fuerza; las "
    "fuerzas de los pernos se amplían en proporción.":
        "Yielding of the shear tab: the CalculiX model is not loaded up to that force; the "
        "forces of the studs are amplified in proportion.",
    "Fluencia del anclaje antes de la rotura del concreto (sismo)":
        "Yielding of the anchor before the concrete fails (earthquake)",
    "Longitud de estirado de los pernos de cabeza":
        "Stretch length of the headed studs",
}

# -- truss joints with a gusset plate (openfemconex.gusset_joint_project) ----------------------
_GUSSET_JOINT: dict[str, str] = {
    "Plano parcial de corte: AISC 360-22 no trae esta verificación con ese nombre. Sale de los "
    "ensayos de cartelas de puentes del proyecto NCHRP 12-84: junto a una diagonal comprimida, la "
    "cartela compacta puede fluir por corte a lo largo del cordón o de la barra vecina antes de "
    "que su sección de Whitmore pandee. El programa usa 0.60 F_y L t / cos θ con los factores de "
    "compresión (φ = 0.90, Ω = 1.67), y su resultado cuenta en el veredicto.":
        "Partial shear plane: AISC 360-22 does not have this check under that name. It comes from "
        "the tests of bridge gussets of the NCHRP 12-84 project: beside a compressed diagonal a "
        "compact gusset can yield in shear along the chord or the neighbouring member before its "
        "Whitmore section buckles. The program uses 0.60 F_y L t / cos θ with the factors for "
        "compression (φ = 0.90, Ω = 1.67), and its result counts in the verdict.",
    "K: dos diagonales": "K: two diagonals",
    "N: un montante y una diagonal": "N: a post and a diagonal",
    "KT: dos diagonales y un montante": "KT: two diagonals and a post",
    "T: un montante": "T: a post",
    "Dos ángulos espalda con espalda (2L)": "Two angles back to back (2L)",
    "Perfil T (WT)": "Tee (WT)",
    "Tubo HSS cuadrado o rectangular": "Square or rectangular HSS tube",
    "Ángulo doble soldado": "Welded double angle",
    "Ángulo sencillo soldado": "Welded single angle",
    "P izquierda": "P left",
    "P montante": "P post",
    "P derecha": "P right",
    "F0 nudo ⊥": "F0 node ⊥",
    "H0 nudo ∥": "H0 node ∥",
    "Nudo con cartela": "Gusset joint",
    "la diagonal izquierda": "the left diagonal",
    "el montante": "the post",
    "la diagonal derecha": "the right diagonal",
    "el filete de la cartela al cordón": "the fillet of the gusset to the chord",
    "Diagonal izquierda": "Left diagonal",
    "Diagonal derecha": "Right diagonal",
    "AISC 360-22 (Capítulos D, E, F, G, H y J), Manual de AISC 16.ª ed. y Guía de Diseño 29 de "
    "AISC":
        "AISC 360-22 (Chapters D, E, F, G, H and J), AISC Manual 16th ed. and AISC Design Guide 29",
    "AISC 360-22 (Capítulos D, E, F, G, H, J y K), Manual de AISC 16.ª ed. y Guías de Diseño 24 "
    "(2.ª ed.) y 29 de AISC":
        "AISC 360-22 (Chapters D, E, F, G, H, J and K), AISC Manual 16th ed. and AISC Design "
        "Guides 24 (2nd ed.) and 29",
    "un ángulo (L)": "an angle (L)",
    "un perfil T (WT)": "a tee (WT)",
    "el borde de la cartela en el cordón no tiene largo":
        "the edge of the gusset at the chord has no length",
    "un solo perno no puede tomar el momento de la cartela: agregue pernos al cordón":
        "a single bolt cannot take the moment of the gusset: add bolts at the chord",
    "la geometría de la cartela no es válida": "the geometry of the gusset is not valid",
    "{members} en {config} con cartela sobre {chord}":
        "{members} in {config} with a gusset on {chord}",
    "; filetes de {w} en las puntas de las alas": "; {w} fillets at the toes of the legs",
    "{section}, {grade}, a {angle}° del cordón; punta a {tip} del nudo":
        "{section}, {grade}, at {angle}° to the chord; its end {tip} from the node",
    "la cantidad de pernos por línea de {who}": "the number of bolts per line of {who}",
    "la cantidad de líneas de pernos de {who}": "the number of bolt lines of {who}",
    "el filete de la barra": "the fillet of the member",
    "el largo de los filetes en la ranura": "the length of the fillets in the slot",
    "perfil no válido para el cordón: {section}. Debe ser {what}":
        "section not valid for the chord: {section}. It must be {what}",
    "perfil no válido para {who}: {section}": "section not valid for {who}: {section}",
    "la cartela": "the gusset",
    "el espesor de la cartela": "the thickness of the gusset",
    "la distancia del borde al nudo": "the distance from the edge to the node",
    "{member}: ángulo sencillo. La excentricidad fuera del plano de la cartela no entra en las "
    "verificaciones.":
        "{member}: single angle. The eccentricity out of the plane of the gusset is not in the "
        "checks.",
    "{member} a {angle}° del cordón: con menos de 30° la cartela resulta larga y su soldadura, "
    "difícil de alcanzar.":
        "{member} at {angle}° to the chord: below 30° the gusset comes out long and its weld hard "
        "to reach.",
    "cartela entre las alas menores": "gusset between the short legs",
    "cartela entre las alas mayores": "gusset between the long legs",
    " y de {l} de largo en los talones": " and {l} long at the heels",
    "; su eje cruza el del cordón a {d} del nudo":
        "; its axis crosses that of the chord {d} from the node",
    "; filetes de {w}, {a} en el talón y {b} en la punta del ala de cada ángulo":
        "; {w} fillets, {a} at the heel and {b} at the toe of each angle",
    "; conectores cada {s}": "; connectors every {s}",
    ", y transversal en su extremo": ", and transverse at its end",
    "P es la fuerza de cada barra y N0 la del cordón a la izquierda del nudo, positivas en "
    "tracción. M0 es el momento del cordón a la izquierda, positivo si comprime el lado de la "
    "cartela. F0 y H0 son la carga aplicada en el nudo: perpendicular al cordón, positiva hacia "
    "la cartela, y a lo largo de él, positiva a la derecha. El lado derecho del cordón sale del "
    "equilibrio.":
        "P is the force of each member and N0 that of the chord to the left of the joint, "
        "positive in tension. M0 is the moment of the chord to the left, positive if it "
        "compresses the side of the gusset. F0 and H0 are the load applied at the node: normal to "
        "the chord, positive towards the gusset, and along it, positive to the right. The right "
        "side of the chord comes from equilibrium.",
    "En la cartela, N es perpendicular al cordón (positiva si se aleja de él) y V va a lo largo "
    "de él; en el cordón, N es su fuerza axial y V su cortante.":
        "In the gusset, N is normal to the chord (positive away from it) and V runs along it; in "
        "the chord, N is its axial force and V its shear.",
    "Disposición y límites": "Layout and limits",
    "Separaciones y bordes de los pernos (§J3.4 y §J3.5), tamaños y largos de los filetes "
    "(§J2.2b), barras que chocan o que se salen de la cartela y límites del cordón. No dependen "
    "de la carga; si una no cumple, el nudo no cumple.":
        "Spacings and edges of the bolts (§J3.4 and §J3.5), sizes and lengths of the fillets "
        "(§J2.2b), members that clash or leave the gusset and limits of the chord. They do not "
        "depend on the load; if one does not pass, the joint does not pass.",
    "{who} lleva 1 o 2 líneas de pernos": "{who} takes 1 or 2 lines of bolts",
    "el diámetro de los pernos": "the diameter of the bolts",
    "el paso de los pernos": "the pitch of the bolts",
    "la separación entre las líneas de pernos": "the distance between the lines of bolts",
    "tipo de barra desconocido: {kind}": "unknown type of member: {kind}",
    "el ángulo de {who}": "the angle of {who}",
    "el largo del filete en el talón": "the length of the fillet at the heel",
    "el largo del filete en la punta del ala": "the length of the fillet at the toe of the leg",
    "el espesor de la placa del HSS": "the thickness of the plate of the HSS",
    "el ancho de la placa del HSS": "the width of the plate of the HSS",
    "la distancia del último perno al tubo": "the distance from the last bolt to the tube",
    "la distancia del primer perno al extremo": "the distance from the first bolt to the end",
    "la separación de los conectores de {who} necesita el largo de la barra":
        "the spacing of the connectors of {who} needs the length of the member",
    "tipo de cordón desconocido: {kind}": "unknown type of chord: {kind}",
    "el cordón con cartela debe ser un HSS cuadrado o rectangular":
        "the chord with a gusset must be a square or rectangular HSS",
    "la distancia al extremo abierto del cordón": "the distance to the open end of the chord",
    "la distancia del nudo a la punta de la barra":
        "the distance from the node to the end of the member",
    "Borde en el cordón, a la izquierda del nudo": "Edge at the chord, to the left of the node",
    "Borde en el cordón, a la derecha del nudo": "Edge at the chord, to the right of the node",
    "Altura de la cartela": "Height of the gusset",
    "cartela de {t}": "{t} gusset",
    "cordón {label}": "{label} chord",
    "borde de la cartela en el cordón de {l}": "edge of the gusset at the chord of {l}",
    "filete de la cartela al cordón de {w}": "{w} fillet of the gusset to the chord",
    "penetración completa (CJP) entre la cartela y el cordón":
        "complete joint penetration (CJP) between the gusset and the chord",
    "Con este cambio cumple en todas las combinaciones: {change}.":
        "With this change it passes in every combination: {change}.",
    "Con estos cambios juntos cumple en todas las combinaciones: {change}.":
        "With these changes together it passes in every combination: {change}.",
    "la cartela atraviesa el tubo y se suelda a sus dos caras con filetes de {w}":
        "the gusset passes through the tube and is welded to both of its faces with {w} fillets",
    "cartela soldada a la cara con dos filetes de {w}":
        "gusset welded to the face with two {w} fillets",
    "{t}, {grade}; {edge} más allá de cada unión y {side} a sus lados":
        "{t}, {grade}; {edge} beyond each joint and {side} at its sides",
    "Barra": "Member",
    "Momento de las barras respecto al eje del cordón en el nudo: {m}. La mitad se suma al "
    "momento del cordón a cada lado.":
        "Moment of the members about the axis of the chord at the node: {m}. Half of it is added "
        "to the moment of the chord on each side.",
    "la garganta de la soldadura al alma de la T": "the throat of the weld to the stem of the tee",
    "Excentricidad del nudo con el eje del cordón":
        "Eccentricity of the node to the axis of the chord",
    "{n} pernos por línea en el cordón": "{n} bolts per line at the chord",
    "{n} pernos por línea en: {member}": "{n} bolts per line in: {member}",
    "filetes de {a} en el talón y {b} en la punta del ala en: {member}":
        "fillets of {a} at the heel and {b} at the toe in: {member}",
    "filetes de {a} de largo en: {member}": "fillets {a} long in: {member}",
    "; extremo abierto a {d} de la cartela": "; open end {d} from the gusset",
    "cartela a tope con el alma, con penetración completa (CJP)":
        "gusset butted to the stem, with complete joint penetration (CJP)",
    "cartela a tope con el alma, con garganta de {t}":
        "gusset butted to the stem, with a throat of {t}",
    "Punta de la barra": "End of the member",
    "De la cartela al cordón, en su borde": "From the gusset to the chord, at its edge",
    "Cordón a la izquierda": "Chord to the left",
    "Cordón a la derecha": "Chord to the right",
    "{name}: nudo de armadura con cartela, {title}": "{name}: truss joint with a gusset, {title}",
    "Secciones de la cartela que se verifican": "Sections of the gusset that are checked",
    "Cambios con los que cumplen las verificaciones analíticas":
        "Changes with which the analytic checks pass",
    "Use una barra de más área o de un acero más resistente.":
        "Use a member with more area or of a stronger steel.",
    "Alargue la unión de la barra (baja el rezago de corte), use más pernos por línea o una barra "
    "de más área.":
        "Make the joint of the member longer (it lowers the shear lag), use more bolts per line "
        "or a member with more area.",
    "Alargue los filetes de la barra o aumente su tamaño sin pasar del máximo que admite el "
    "espesor del ala o de la pared.":
        "Make the fillets of the member longer or larger, without going over the maximum for the "
        "thickness of the leg or of the wall.",
    "Alargue los filetes de la barra o use ángulos más gruesos.":
        "Make the fillets of the member longer or use thicker angles.",
    "Alargue los filetes de la ranura o use un HSS de pared más gruesa.":
        "Make the fillets in the slot longer or use an HSS with a thicker wall.",
    "Alargue los filetes de la barra o aumente el espesor de la cartela.":
        "Make the fillets of the member longer or the gusset thicker.",
    "Aumente el filete de la barra al mínimo de la Tabla J2.4 para el espesor más delgado.":
        "Enlarge the fillet of the member to the minimum of Table J2.4 for the thinner part.",
    "Reduzca el filete de la barra: en un borde de 1/4 in o más, el máximo es su espesor menos "
    "1/16 in (§J2.2b).":
        "Reduce the fillet of the member: at an edge of 1/4 in or more the maximum is its "
        "thickness less 1/16 in (§J2.2b).",
    "Alargue los filetes de la barra: el mínimo es cuatro veces su tamaño.":
        "Make the fillets of the member longer: the minimum is four times their size.",
    "Agregue pernos por línea, aumente su diámetro o use ángulos más gruesos.":
        "Add bolts per line, enlarge their diameter or use thicker angles.",
    "Agregue pernos por línea, aumente su diámetro o el espesor de la cartela.":
        "Add bolts per line, or enlarge their diameter or the thickness of the gusset.",
    "Agregue pernos por línea, aumente su diámetro o el espesor de la placa del HSS.":
        "Add bolts per line, or enlarge their diameter or the thickness of the plate of the HSS.",
    "Agregue pernos por línea, aumente el paso o use ángulos más gruesos.":
        "Add bolts per line, enlarge the pitch or use thicker angles.",
    "Agregue pernos por línea, aumente el paso o el espesor de la cartela.":
        "Add bolts per line, or enlarge the pitch or the thickness of the gusset.",
    "Aumente el espesor de la placa del HSS o acorte el tramo entre el último perno y el tubo. El "
    "HSS soldado a la cartela no tiene esta excentricidad.":
        "Make the plate of the HSS thicker or shorten the stretch between the last bolt and the "
        "tube. An HSS welded to the gusset does not have this eccentricity.",
    "Aumente el espesor de la cartela. El HSS soldado a la cartela no tiene esta excentricidad.":
        "Make the gusset thicker. An HSS welded to the gusset does not have this eccentricity.",
    "Aumente el ancho de la placa del HSS para que quepan los filetes a los dos lados del tubo.":
        "Make the plate of the HSS wider so that the fillets fit on both sides of the tube.",
    "Aumente el espesor o el ancho de la placa del HSS, o el largo de sus filetes.":
        "Enlarge the thickness or the width of the plate of the HSS, or the length of its fillets.",
    "Aumente la distancia del último perno al tubo: el HSS toca la cartela.":
        "Enlarge the distance from the last bolt to the tube: the HSS touches the gusset.",
    "Separe más las dos líneas de pernos de la barra (mínimo 2⅔ d, §J3.4).":
        "Move the two bolt lines of the member further apart (minimum 2⅔ d, §J3.4).",
    "Aumente el paso de los pernos de la barra (mínimo 2⅔ d, §J3.4).":
        "Enlarge the pitch of the bolts of the member (minimum 2⅔ d, §J3.4).",
    "Acerque las dos líneas de pernos de la barra (máximo de §J3.6).":
        "Bring the two bolt lines of the member closer (maximum of §J3.6).",
    "Reduzca el paso de los pernos de la barra (máximo de §J3.6).":
        "Reduce the pitch of the bolts of the member (maximum of §J3.6).",
    "Aleje los pernos del borde de la barra (mínimo de la Tabla J3.4): aumente la distancia al "
    "extremo o use un ala más ancha.":
        "Move the bolts away from the edge of the member (minimum of Table J3.4): enlarge the "
        "distance to its end or use a wider leg.",
    "Acerque los pernos al borde de la barra (máximo de §J3.6).":
        "Bring the bolts closer to the edge of the member (maximum of §J3.6).",
    "Aumente lo que la cartela sobresale de la unión de la barra: sus pernos quedan muy cerca del "
    "borde (mínimo de la Tabla J3.4).":
        "Enlarge what the gusset goes beyond the joint of the member: its bolts are too near the "
        "edge (minimum of Table J3.4).",
    "Aumente el espesor de la cartela o acerque la punta de la barra al cordón: el largo sin "
    "apoyo es lo que más cuenta.":
        "Make the gusset thicker or bring the end of the member closer to the chord: the "
        "unsupported length counts the most.",
    "Aumente el espesor de la cartela o alargue la unión de la barra, para que la fuerza se "
    "reparta en más ancho.":
        "Make the gusset thicker or the joint of the member longer, so that the force spreads "
        "over more width.",
    "La unión de la barra se sale de la cartela: alargue el borde de la cartela en el cordón o lo "
    "que sobresale de la unión.":
        "The joint of the member leaves the gusset: make the edge of the gusset at the chord "
        "longer, or what it goes beyond the joint.",
    "Las dos barras chocan o quedan muy juntas: aleje del nudo la punta de una de ellas, o deje "
    "la punta vacía para que la coloque el programa.":
        "The two members clash or are too close: move the end of one of them away from the node, "
        "or leave it empty for the program to place it.",
    "La barra choca con el cordón o queda muy cerca: aleje su punta del nudo, o déjela vacía para "
    "que la coloque el programa.":
        "The member clashes with the chord or is too close: move its end away from the node, or "
        "leave it empty for the program to place it.",
    "Acerque los conectores entre los dos ángulos (§E6.2).":
        "Bring the connectors between the two angles closer (§E6.2).",
    "Aumente el espesor de la cartela o el largo de su borde en el cordón: el plano junto a la "
    "diagonal comprimida fluye por corte.":
        "Enlarge the thickness of the gusset or the length of its edge at the chord: the plane "
        "beside the compressed diagonal yields in shear.",
    "Aumente el espesor de la cartela, alárguela en el cordón o separe más los pernos.":
        "Make the gusset thicker, lengthen it at the chord or space the bolts further apart.",
    "Aumente el espesor de la cartela o su largo en el cordón.":
        "Enlarge the thickness of the gusset or its length at the chord.",
    "Aumente el espesor de la cartela o su altura entre las dos barras.":
        "Enlarge the thickness of the gusset or its height between the two members.",
    "Aumente el espesor de la cartela: su borde libre entre las dos barras puede pandear.":
        "Make the gusset thicker: its free edge between the two members can buckle.",
    "Aumente el filete de la cartela al cordón al mínimo de la Tabla J2.4.":
        "Enlarge the fillet of the gusset to the chord to the minimum of Table J2.4.",
    "Reduzca el filete de la cartela al cordón: el máximo es el espesor del ala menos 1/16 in "
    "(§J2.2b).":
        "Reduce the fillet of the gusset to the chord: the maximum is the thickness of the leg "
        "less 1/16 in (§J2.2b).",
    "Alargue los filetes de la cartela al cordón: el mínimo es cuatro veces su tamaño.":
        "Make the fillets of the gusset to the chord longer: the minimum is four times their size.",
    "La soldadura del cordón no cabe en la cartela: alargue la cartela o acorte la soldadura (en "
    "un cordón T, reduzca la garganta).":
        "The weld of the chord does not fit on the gusset: make the gusset longer or the weld "
        "shorter (in a tee chord, reduce the throat).",
    "Aumente el filete de la cartela al cordón o alargue la cartela: el momento de la cartela "
    "baja con el cuadrado de su largo.":
        "Enlarge the fillet of the gusset to the chord or make the gusset longer: the stress of "
        "its moment drops with the square of its length.",
    "Alargue la cartela en el cordón o use un cordón o una cartela más gruesos.":
        "Make the gusset longer at the chord, or use a thicker chord or gusset.",
    "Agregue pernos en el cordón (alargan también la cartela), aumente su diámetro o use un "
    "cordón o una cartela más gruesos.":
        "Add bolts at the chord (they also lengthen the gusset), enlarge their diameter or use a "
        "thicker chord or gusset.",
    "Corrija la distancia entre las dos líneas de pernos del cordón (§J3.4 y §J3.6).":
        "Correct the distance between the two bolt lines of the chord (§J3.4 and §J3.6).",
    "Aumente el paso de los pernos del cordón (mínimo 2⅔ d, §J3.4).":
        "Enlarge the pitch of the bolts of the chord (minimum 2⅔ d, §J3.4).",
    "Reduzca el paso de los pernos del cordón (máximo de §J3.6).":
        "Reduce the pitch of the bolts of the chord (maximum of §J3.6).",
    "Aleje los pernos del cordón del borde (mínimo de la Tabla J3.4): alargue la cartela, corrija "
    "el gramil o reduzca lo que la cartela queda hundida entre los ángulos.":
        "Move the bolts of the chord away from the edge (minimum of Table J3.4): make the gusset "
        "longer, correct the gage or reduce how far the gusset is recessed between the angles.",
    "Acerque los pernos del cordón a los bordes (máximo de §J3.6).":
        "Bring the bolts of the chord closer to the edges (maximum of §J3.6).",
    "Alargue la cartela en el cordón o use una T de alma más gruesa.":
        "Make the gusset longer at the chord or use a tee with a thicker stem.",
    "Alargue la cartela en el cordón o use un HSS de pared más gruesa.":
        "Make the gusset longer at the chord or use an HSS with a thicker wall.",
    "Alargue la cartela en el cordón: la cara del HSS toma el momento con muy poca rigidez. "
    "También sirve una pared más gruesa.":
        "Make the gusset longer at the chord: the face of the HSS takes the moment with very "
        "little stiffness. A thicker wall also helps.",
    "Use un HSS de pared más gruesa, alargue la cartela o hágala pasar a través del tubo.":
        "Use an HSS with a thicker wall, make the gusset longer or pass it through the tube.",
    "Alargue la cartela en el cordón (lo que más baja el momento sobre la cara), use un HSS de "
    "pared más gruesa o haga pasar la cartela a través del tubo.":
        "Make the gusset longer at the chord (what most lowers the effect of the moment on the "
        "face), use an HSS with a thicker wall or pass the gusset through the tube.",
    "Use un cordón de más área: la fuerza axial y el momento junto al nudo agotan su sección. "
    "Hacer coincidir los ejes de las barras en el eje del cordón quita parte del momento.":
        "Use a chord with more area: the axial force and the moment beside the joint exhaust its "
        "section. Making the axes of the members meet on the axis of the chord removes part of "
        "the moment.",
    "Use un cordón de más altura o de alma más gruesa, o alargue la cartela.":
        "Use a deeper chord or one with a thicker web, or make the gusset longer.",
    "Use un cordón de más área, una sola línea de pernos o más pernos por línea.":
        "Use a chord with more area, a single line of bolts or more bolts per line.",
    "Fuera de los límites de la Guía de Diseño 24: use un HSS con B/t de 40 o menos.":
        "Outside the limits of Design Guide 24: use an HSS with B/t of 40 or less.",
    "Fuera de los límites de la Guía de Diseño 24: use un acero de F_y no mayor de 52 ksi y "
    "F_y/F_u no mayor de 0.8 (A500 Gr. C se acepta).":
        "Outside the limits of Design Guide 24: use a steel with F_y up to 52 ksi and F_y/F_u up "
        "to 0.8 (A500 Gr. C is accepted).",
    "Aleje la cartela del extremo abierto del HSS o ciérrelo con una placa de tapa.":
        "Move the gusset away from the open end of the HSS or close it with a cap plate.",
    "Cordón continuo en el nudo, y ejes de las barras y del cordón en un mismo plano, con la "
    "posición de los datos: otra excentricidad agrega momento a la cartela y al cordón.":
        "Chord continuous through the joint, and axes of the members and of the chord in one "
        "plane, at the position of the data: another eccentricity adds moment to the gusset and "
        "to the chord.",
    "Soldaduras según AWS D1.1, con inspección visual de todos los filetes.":
        "Welds to AWS D1.1, with visual inspection of all the fillets.",
    "Nudos planos de una a tres barras (ángulos sencillos o dobles y HSS) con una sola cartela y "
    "cordón continuo. No cubre el empalme del cordón en el nudo ni el nudo de apoyo de la "
    "armadura.":
        "Plane joints of one to three members (single or double angles and HSS) with a single "
        "gusset and a continuous chord. It does not cover a splice of the chord at the joint or "
        "the support joint of the truss.",
    "Se verifica el nudo y la sección del cordón a cada lado. El pandeo de las barras y del "
    "cordón corresponde al diseño de la armadura.":
        "The joint and the section of the chord on each side are checked. Buckling of the members "
        "and of the chord belongs to the design of the truss.",
    "La cartela pasa al cordón la resultante de las barras con esfuerzos uniformes por fuerza y "
    "de dos bloques por momento. La mitad del momento de las excentricidades va a cada lado del "
    "cordón.":
        "The gusset hands the resultant of the members to the chord with uniform stresses for "
        "force and two blocks for moment. Half of the moment of the eccentricities goes to each "
        "side of the chord.",
    "El plano parcial de corte junto a la diagonal comprimida no está en AISC 360-22 con ese "
    "nombre: viene de ensayos de cartelas de puentes (proyecto NCHRP 12-84). Cuenta en el "
    "veredicto.":
        "The partial shear plane beside the compressed diagonal is not in AISC 360-22 under that "
        "name: it comes from tests of bridge gussets (NCHRP 12-84 project). It counts in the "
        "verdict.",
    "Los dos ángulos del cordón en contacto con la cartela en todo su largo, con separadores del "
    "espesor de la cartela entre los nudos.":
        "The two angles of the chord in contact with the gusset along its whole length, with "
        "spacers of the thickness of the gusset between joints.",
    "Filetes de las barras de ángulos en el talón y en la punta del ala de cada ángulo, del largo "
    "de los datos, y retornos en los extremos según §J2.2b.":
        "Fillets of the angle members at the heel and at the toe of each angle, of the length of "
        "the data, and end returns per §J2.2b.",
    "Ranura del HSS centrada, con la holgura de los datos y sin muescas en su extremo; los cuatro "
    "filetes del largo completo.":
        "Slot of the HSS centred, with the clearance of the data and without notches at its end; "
        "the four fillets of full length.",
    "Pernos al menos ajustados (snug-tight), con las superficies en contacto; pretensados si la "
    "fuerza se invierte con frecuencia o hay fatiga.":
        "Bolts at least snug-tight, with the surfaces in contact; pretensioned if the force "
        "reverses often or there is fatigue.",
    "Conectores entre los dos ángulos de cada barra a la separación de los datos o del diseño de "
    "la barra (§E6 y §J3.6).":
        "Connectors between the two angles of each member at the spacing of the data or of the "
        "design of the member (§E6 and §J3.6).",
    "Cara del cordón HSS con líneas de fluencia de la Guía de Diseño 24 y suma lineal de la "
    "fuerza y el momento. Con cartela pasante solo se duplica la resistencia a la fuerza "
    "perpendicular: para el momento no hay un valor publicado.":
        "Face of the HSS chord with the yield lines of Design Guide 24 and linear sum of the "
        "force and the moment. With a through gusset only the strength for the normal force is "
        "doubled: there is no published value for the moment.",
    "Ángulo sencillo: su excentricidad fuera del plano de la cartela no entra en las "
    "verificaciones.":
        "Single angle: its eccentricity out of the plane of the gusset is not in the checks.",
    "Filetes de la cartela al cordón en los dos ángulos y por sus dos lados, del tamaño y largo "
    "de los datos.":
        "Fillets of the gusset to the chord on both angles and on both sides, of the size and "
        "length of the data.",
    "Borde de la cartela alineado con el alma de la T; soldadura a tope con placas de respaldo o "
    "repelado, e inspección por ultrasonido si es de penetración completa.":
        "Edge of the gusset aligned with the stem of the tee; groove weld with backing bars or "
        "back gouging, and ultrasonic inspection if it has complete penetration.",
    "Ranuras del cordón centradas en sus dos caras, soldadas en las dos: la cartela pasante "
    "necesita las dos soldaduras.":
        "Slots of the chord centred on its two faces and welded at both: the through gusset needs "
        "both welds.",
    "Cartela centrada en la cara del HSS, con un filete en cada lado en todo su largo.":
        "Gusset centred on the face of the HSS, with a fillet on each side along its whole length.",
    "Unión de la cartela al cordón": "Joint of the gusset to the chord",
    "Barras": "Members",
    "Tamaño y posición de la cartela": "Size and position of the gusset",
    "Cartela al cordón": "Gusset to chord",
    "El cordón pasa continuo por el nudo. El nudo es el punto donde se cruzan los ejes.":
        "The chord runs through the joint. The node is the point where the axes cross.",
    "Los datos que no aplican al tipo de cordón quedan desactivados.":
        "The fields that do not apply to the type of chord are disabled.",
    "El contorno se cierra solo alrededor de las barras. Con los bordes vacíos el programa da el "
    "tamaño; escríbalos para fijarlo.":
        "The outline closes itself around the members. With the edges empty the program gives the "
        "size; type them to set it.",
    "Del perfil (A500 Gr. C en HSS, A572 Gr. 50 en ángulos, A992 en T)":
        "Of the section (A500 Gr. C in HSS, A572 Gr. 50 in angles, A992 in tees)",
    "La punta de la barra se mide desde el nudo, sobre su eje. Los ángulos llevan la punta del "
    "ala del lado del cordón.":
        "The end of the member is measured from the node, on its axis. The angles have the toe of "
        "the leg on the side of the chord.",
    "Del nudo a la punta de la barra": "From the node to the end of the member",
    "Excentricidad: del nudo al cruce de los ejes":
        "Eccentricity: from the node to the crossing of the axes",
    "Soldadura: filete": "Weld: fillet",
    "Ángulos: largo del filete en el talón": "Angles: length of the fillet at the heel",
    "Ángulos: largo del filete en la punta del ala": "Angles: length of the fillet at the toe",
    "Ángulos: filete transversal en el extremo": "Angles: transverse fillet at the end",
    "Pernos: del primero al extremo de la barra":
        "Bolts: from the first one to the end of the member",
    "Largo de la barra": "Length of the member",
    "Ángulo doble: separación de los conectores": "Double angle: spacing of the connectors",
    "La diagonal se inclina hacia": "The diagonal leans to",
    "Tipo de cordón": "Type of chord",
    "Perfil del cordón": "Section of the chord",
    "2L: alas menores contra la cartela": "2L: short legs against the gusset",
    "HSS: lado mayor fuera del plano": "HSS: larger side out of plane",
    "HSS: de la cartela al extremo abierto": "HSS: from the gusset to the open end",
    "2L: unión a la cartela": "2L: joint to the gusset",
    "Filete de la cartela al cordón": "Fillet of the gusset to the chord",
    "2L: largo del filete en las puntas": "2L: length of the fillet at the toes",
    "2L: largo del filete en los talones": "2L: length of the fillet at the heels",
    "2L: cartela hundida desde los talones": "2L: gusset recessed from the heels",
    "T: garganta de la soldadura al alma": "Tee: throat of the weld to the stem",
    "HSS: la cartela atraviesa el tubo": "HSS: the gusset passes through the tube",
    "Pernos: agujero": "Bolts: hole",
    "Más allá de la unión, a lo largo de la barra": "Beyond the joint, along the member",
    "Holgura de las barras que coloca el programa":
        "Clearance of the members that the program places",
    "Del borde de la cartela al nudo": "From the edge of the gusset to the node",
    "Vacío: las líneas centradas en el ala": "Empty: the lines centred on the leg",
    "Igual a la diagonal izquierda, salvo el ángulo":
        "Same as the left diagonal, but for the angle",
    "Ángulo con el cordón": "Angle with the chord",
    "HSS o PIPE, o un ángulo L del catálogo AISC (se conecta por su ala mayor)":
        "HSS or PIPE, or an L angle of the AISC catalogue (connected by its longer leg)",
    "Sobre el eje de la barra. Vacío: lo más cerca que deja la holgura con el cordón y las otras "
    "barras":
        "On the axis of the member. Empty: as near as the clearance to the chord and the other "
        "members allows",
    "A lo largo del cordón, positiva hacia el lado al que se inclina la barra":
        "Along the chord, positive to the side to which the member leans",
    "A la cartela o, en un HSS empernado, a su placa":
        "To the gusset or, in a bolted HSS, to its plate",
    "Entre nudos. Solo para revisar los conectores de un ángulo doble":
        "Between joints. Only to check the connectors of a double angle",
    "Vacío: no se verifica": "Empty: not checked",
    "Por ejemplo: NC-1, nudo 4": "For example: NC-1, joint 4",
    "Solo nudos N: al alejarse del cordón": "N joints only: going away from the chord",
    "Un ángulo L, un perfil WT o un HSS rectangular del catálogo AISC":
        "An L angle, a WT or a rectangular HSS of the AISC catalogue",
    "Sin marcar, el lado mayor va en el plano de la armadura":
        "Unchecked, the larger side is in the plane of the truss",
    "Por los dos lados de la cartela": "On both sides of the gusset",
    "Vacío: todo el borde de la cartela": "Empty: the whole edge of the gusset",
    "Vacío: sin soldadura en los talones": "Empty: no weld at the heels",
    "Negativa: la cartela sobresale": "Negative: the gusset sticks out",
    "Vacío: penetración completa (CJP)": "Empty: complete joint penetration (CJP)",
    "Vacío: hasta debajo de las uniones de las barras": "Empty: to below the joints of the members",
    "Al cordón y entre barras vecinas; al menos 10 mm":
        "To the chord and between neighbouring members; at least 10 mm",
    "Hacia dentro del cordón. Vacío: en su eje": "Into the chord. Empty: on its axis",
    "Entre los ejes, de 15° a 90°": "Between the axes, from 15° to 90°",
    "Casos de carga de servicio, del análisis de la armadura. P: fuerza de cada barra (tracción "
    "positiva, compresión negativa). Del cordón, a la izquierda del nudo: N0 (tracción positiva), "
    "M0 (positivo si comprime el lado de la cartela) y V0 (positivo hacia la cartela); el lado "
    "derecho sale del equilibrio. Sin V0, la fuerza perpendicular se reparte por mitades. Carga "
    "aplicada en el nudo: F0 perpendicular al cordón, positiva hacia la cartela, y H0 a lo largo "
    "de él, positiva a la derecha. Las combinaciones ASCE 7 (LRFD o ASD) se generan de los tipos. "
    "Un número sin unidad se toma en las unidades del proyecto.":
        "Service load cases, from the analysis of the truss. P: force of each member (tension "
        "positive, compression negative). Of the chord, to the left of the joint: N0 (tension "
        "positive), M0 (positive if it compresses the side of the gusset) and V0 (positive "
        "towards the gusset); the right side comes from equilibrium. Without V0, half of the "
        "normal force goes to each side. Load applied at the node: F0 normal to the chord, "
        "positive towards the gusset, and H0 along it, positive to the right. The ASCE 7 "
        "combinations (LRFD or ASD) are generated from the types. A number without a unit is "
        "taken in the units of the project.",
    "Nudos con cartela": "Gusset joints",
    "Configuraciones, tamaño de la cartela, camino de la fuerza y estados límite de los nudos con "
    "cartela (F1 en un campo abre su sección)":
        "Configurations, size of the gusset, path of the force and limit states of the gusset "
        "joints (F1 in a field opens its section)",
    "Nudo con cartela: {n} combinaciones calculadas.": "Gusset joint: {n} combinations computed.",
    "Hay errores en la disposición: separaciones, bordes, filetes o barras que chocan. El nudo no "
    "cumple.":
        "There are errors in the layout: spacings, edges, fillets or members that clash. The "
        "joint does not pass.",
    "Nudo con cartela y cordón 2L": "Gusset joint, 2L chord",
    "Nudo con cartela y cordón T": "Gusset joint, tee chord",
    "Nudo con cartela y cordón HSS": "Gusset joint, HSS chord",
    "Una a tres barras (L, 2L o HSS, soldadas o empernadas) unidas con una cartela soldada a la "
    "cara de un cordón HSS rectangular, o que lo atraviesa. Nudos K, N, KT y T. Cálculo analítico "
    "AISC 360-22 y Guías de Diseño 24 y 29, y modelo CalculiX.":
        "One to three members (L, 2L or HSS, welded or bolted) joined by a gusset welded to the "
        "face of a rectangular HSS chord, or passing through it. K, N, KT and T joints. Analytic "
        "design per AISC 360-22 and Design Guides 24 and 29, and CalculiX model.",
    "entre las dos diagonales": "between the two diagonals",
    "entre la diagonal izquierda y el montante": "between the left diagonal and the post",
    "entre el montante y la diagonal derecha": "between the post and the right diagonal",
    "Una a tres barras (L, 2L o HSS, soldadas o empernadas) unidas con una cartela a un cordón "
    "continuo de dos ángulos. Nudos K, N, KT y T. La cartela se dimensiona sola o a mano. Cálculo "
    "analítico AISC 360-22, Manual 16.ª ed. y Guía de Diseño 29, y modelo CalculiX.":
        "One to three members (L, 2L or HSS, welded or bolted) joined by a gusset to a continuous "
        "chord of two angles. K, N, KT and T joints. The gusset is sized by the program or by "
        "hand. Analytic design per AISC 360-22, Manual 16th ed. and Design Guide 29, and CalculiX "
        "model.",
    "Una a tres barras (L, 2L o HSS, soldadas o empernadas) unidas con una cartela soldada a tope "
    "con el alma de un cordón WT continuo. Nudos K, N, KT y T. Cálculo analítico AISC 360-22, "
    "Manual 16.ª ed. y Guía de Diseño 29, y modelo CalculiX.":
        "One to three members (L, 2L or HSS, welded or bolted) joined by a gusset butt-welded to "
        "the stem of a continuous WT chord. K, N, KT and T joints. Analytic design per AISC "
        "360-22, Manual 16th ed. and Design Guide 29, and CalculiX model.",
    "Calcula las verificaciones de AISC 360-22, del Manual y de las Guías de Diseño 24 y 29 para "
    "todas las combinaciones, y la disposición de pernos, soldaduras y barras. Con cordón 2L o T "
    "resuelve además con CalculiX las combinaciones marcadas en Cargas y las curvas":
        "Computes the checks of AISC 360-22, of the Manual and of Design Guides 24 and 29 for "
        "every combination, and the layout of bolts, welds and members. With a 2L or tee chord it "
        "also solves with CalculiX the combinations ticked in Loads and the curves",
    "Curvas fuerza-desplazamiento de las barras": "Force-displacement curves of the members",
    "Dos barras a la vez, una tirada y la otra empujada la misma distancia, hasta pasar la "
    "resistencia de la unión y sin factores (en un nudo KT las dos diagonales, con el montante "
    "libre; en uno T, el montante solo). Describe el comportamiento, no la resistencia de diseño. "
    "El desplazamiento es el de la unión: descuenta el alargamiento elástico del tramo de barra y "
    "el movimiento del eje del cordón. K_i (la secante a un tercio de P_u) da el resorte axial de "
    "la unión para el modelo de la armadura.":
        "Two members at a time, one pulled and the other pushed the same distance, past the "
        "strength of the joint and without factors (in a KT joint the two diagonals, with the "
        "post free; in a T joint, the post alone). It describes the behaviour, not the design "
        "strength. The displacement is that of the joint: it takes out the elastic stretch of the "
        "segment of the member and the motion of the axis of the chord. K_i (the secant at a "
        "third of P_u) gives the axial spring of the joint for the model of the truss.",
    "Curvas de las barras": "Curves of the members",
    "Las dos diagonales son iguales: la curva en tracción de una y la de compresión de la otra "
    "valen para las dos.":
        "The two diagonals are alike: the tension curve of one and the compression curve of the "
        "other hold for both.",
    "Desplazamiento de la unión en el eje de la barra [mm]":
        "Displacement of the joint along the axis of the member [mm]",
    "Fuerza de la barra, tracción + [{unit}]": "Force of the member, tension + [{unit}]",
    "fluencia de la barra F_y A_g": "yielding of the member F_y A_g",
    "N, perpendicular al cordón": "N, normal to the chord",
    "V, a lo largo del cordón": "V, along the chord",
    "M, respecto al centro del borde": "M, about the middle of the edge",
    "El nudo tiene una sola cartela: estas fuerzas salen del equilibrio y deben coincidir. "
    "Comprueban que el modelo lleva las cargas de la combinación.":
        "The joint has a single gusset: these forces come from equilibrium and must agree. They "
        "show that the model carries the loads of the combination.",
    "De la cartela al cordón": "From the gusset to the chord",
    "Equilibrio": "Equilibrium",
    "Modelo CalculiX de las combinaciones marcadas y cálculo analítico de todas.":
        "CalculiX model of the ticked combinations and analytic design of all of them.",
    "{member}: desplazamiento en su eje": "{member}: displacement along its axis",
    "{member}: desplazamiento fuera del plano": "{member}: displacement out of plane",
    "Deformación plástica equivalente: máx. {c} % en el cordón, {g} % en la cartela, {b} % en las "
    "barras":
        "Equivalent plastic strain: max. {c} % in the chord, {g} % in the gusset, {b} % in the "
        "members",
    "Agregue pernos a la barra, use un diámetro mayor o aumente el espesor de la cartela.":
        "Add bolts to the member, use a larger diameter or a thicker gusset.",
    "Alargue los filetes de la barra o aumente su tamaño.":
        "Lengthen the fillets of the member or make them larger.",
    "Agregue pernos en el cordón, aumente su diámetro o use un cordón o una cartela más gruesos.":
        "Add bolts at the chord, use a larger diameter or a thicker chord or gusset.",
    "Alargue la cartela en el cordón o aumente su soldadura.":
        "Lengthen the gusset along the chord or use a larger weld.",
    "Use una barra de más espesor o alargue su unión a la cartela.":
        "Use a thicker member or lengthen its joint to the gusset.",
    "Use un cordón de más área o de alma más gruesa, o alargue la cartela.":
        "Use a chord with more area or a thicker web, or lengthen the gusset.",
    "El modelo no llegó a toda la carga: revise la verificación del FEM con el ratio más alto. Si "
    "la barra comprimida se fue de lado, la cartela pandea: aumente su espesor o acerque la barra "
    "al cordón.":
        "The model did not reach the whole load: look at the FEM check with the highest ratio. If "
        "the compressed member went sideways, the gusset buckles: make it thicker or bring the "
        "member closer to the chord.",
    "El modelo CalculiX toma el tramo del cordón junto al nudo, sin arriostre lateral en el nudo, "
    "y las puntas de las barras libres de moverse fuera del plano pero no de girar. Los pernos no "
    "tienen holgura y la rotura de pernos y soldaduras no se modela: se verifica con la fuerza de "
    "cada uno.":
        "The CalculiX model takes the segment of the chord next to the joint, without a lateral "
        "brace at the node, and the ends of the members free to move out of plane but not to "
        "turn. The bolts have no clearance and the rupture of bolts and welds is not modelled: it "
        "is checked with the force of each one.",
    "Si gobierna el pandeo de la cartela en el modelo CalculiX, use la malla normal: con la malla "
    "rápida la carga de pandeo de una cartela delgada sale entre 10 y 16 % mayor.":
        "If the buckling of the gusset governs in the CalculiX model, use the normal mesh: with "
        "the fast mesh the buckling load of a thin gusset comes out 10 to 16 % higher.",
    "En el modelo CalculiX la cara del cordón HSS puede moverse hasta un 3 % del ancho del tubo "
    "(IIW y CIDECT, no AISC 360-22). La cartela no se apoya en el tubo: toda la fuerza pasa por "
    "los filetes.":
        "In the CalculiX model the face of the HSS chord may move up to 3 % of the width of the "
        "tube (IIW and CIDECT, not AISC 360-22). The gusset does not bear on the tube: all the "
        "force goes through the fillets.",
    "Indentación de la cara del cordón": "Indentation of the face of the chord",
    "La cara del cordón se hunde o se levanta demasiado: alargue la cartela, pásela a través del "
    "tubo o use un tubo de pared más gruesa.":
        "The face of the chord moves in or out too much: lengthen the gusset, pass it through the "
        "tube or use a tube with a thicker wall.",
    "FEM: perno más exigido de la barra": "FEM: most loaded bolt of the member",
    "FEM: filetes de la barra a la cartela o a su placa":
        "FEM: fillets of the member to the gusset or to its plate",
    "FEM: deformación plástica de la barra": "FEM: plastic strain of the member",
    "FEM: perno más exigido del cordón": "FEM: most loaded bolt of the chord",
    "FEM: soldadura de la cartela al cordón": "FEM: weld of the gusset to the chord",
    "Fuerza-desplazamiento de las barras, una tirada y la otra empujada: un modelo más, o dos si "
    "las barras son distintas. Solo con cordón 2L o T":
        "Force-displacement of the members, one pulled and the other pushed: one more model, or "
        "two if the members differ. Only with a 2L or tee chord",
    "Diagonal izquierda en tracción": "Left diagonal in tension",
    "Curva con la diagonal izquierda en tracción": "Curve with the left diagonal in tension",
    "Diagonal izquierda en compresión": "Left diagonal in compression",
    "Curva con la diagonal izquierda en compresión": "Curve with the left diagonal in compression",
    "Montante en tracción": "Post in tension",
    "Curva con el montante en tracción": "Curve with the post in tension",
    "Montante en compresión": "Post in compression",
    "Curva con el montante en compresión": "Curve with the post in compression",
    "Diagonal derecha en tracción": "Right diagonal in tension",
    "Curva con la diagonal derecha en tracción": "Curve with the right diagonal in tension",
    "Diagonal derecha en compresión": "Right diagonal in compression",
    "Curva con la diagonal derecha en compresión": "Curve with the right diagonal in compression",
}

# -- beam continuous over a column ----------------------------------------------------
_BEAM_ON_COLUMN: dict[str, str] = {
    "Viga sobre columna":
        "Beam over column",
    "Placa superior apernada al ala de la viga":
        "Cap plate bolted to the beam flange",
    "Placa apernada con atiezadores en la viga":
        "Bolted plate with stiffeners in the beam",
    "Viga soldada a la columna":
        "Beam welded to the column",
    "Columna cerca del extremo de la viga":
        "Column near the end of the beam",
    "{beam} sobre {col}, {short} {title}":
        "{beam} over {col}, {short} {title}",
    "próximo arriostre del ala inferior a {length}":
        "next brace of the bottom flange at {length}",
    "Sujeción lateral en el apoyo":
        "Lateral restraint at the support",
    "Fuerzas que la viga trae a la columna. Lado 1: −x; lado 2: +x (en VC-4, el del "
    "extremo). V1 y V2 son los cortes de cada lado, positivos si empujan la columna hacia "
    "abajo; M1 y M2, los momentos de la viga a cada lado, positivos si traccionan el ala "
    "inferior (sobre un apoyo interior son negativos). P es la carga sobre el ala superior "
    "justo en la columna; Hx, la fuerza a lo largo de la viga a media altura; Hy, la fuerza "
    "a lo ancho en el ala superior.":
        "Forces that the beam brings to the column. Side 1: −x; side 2: +x (in VC-4, the one "
        "of the end). V1 and V2 are the shears of each side, positive when they push the "
        "column down; M1 and M2, the beam moments on each side, positive when they put the "
        "bottom flange in tension (over an interior support they are negative). P is the "
        "load on the top flange right over the column; Hx, the force along the beam at "
        "mid-depth; Hy, the force across the beam at the top flange.",
    "Fuerzas en la cabeza de la columna, por equilibrio de la junta: P es la compresión, My "
    "el momento en el plano de la viga (positivo comprime el lado +x) y Mx el momento "
    "alrededor del eje de la viga, sin el de la sujeción lateral.":
        "Forces at the top of the column, by equilibrium of the joint: P is the compression, "
        "My the moment in the plane of the beam (positive compresses the +x side) and Mx the "
        "moment about the beam axis, without that of the lateral restraint.",
    "ala superior sujeta":
        "top flange held",
    "ala superior sin sujetar":
        "top flange not held",
    "riostra al ala inferior de {strength} y {stiffness}":
        "brace to the bottom flange of {strength} and {stiffness}",
    "atiezadores de altura completa":
        "full-depth stiffeners",
    "Separación y distancias a los bordes de los pernos en la placa y en el ala de la viga "
    "(§J3.4 a §J3.6), agujeros fuera del filete del alma, filete mínimo de la columna "
    "(§J2.2b) y proporciones de los atiezadores (§J10.8). No dependen de las cargas: un "
    "valor fuera de estos límites es un error de la disposición.":
        "Bolt spacing and edge distances on the plate and the beam flange (§J3.4 to §J3.6), "
        "holes clear of the web fillet, minimum fillet of the column (§J2.2b) and "
        "proportions of the stiffeners (§J10.8). They do not depend on the loads: a value "
        "outside these limits is a layout error.",
    "largo no arriostrado a lo ancho de la viga {length}":
        "unbraced length across the beam {length}",
    "filete de {size} a los dos bordes del ala":
        "{size} fillet to the two edges of the flange",
    "Placa superior":
        "Cap plate",
    "Atiezadores de la viga":
        "Beam stiffeners",
    "AISC 360-22 (Capítulo J y Apéndice 6), Manual AISC 16.ª ed. (Partes 7 a 9) y Guías de "
    "Diseño 13 y 24 de AISC.":
        "AISC 360-22 (Chapter J and Appendix 6), AISC Manual 16th ed. (Parts 7 to 9) and "
        "AISC Design Guides 13 and 24.",
    "4 {grade} de {d}: separación {spacing} a lo largo de la viga y gramil {gage}; "
    "{threads}, agujero {hole}":
        "4 {d} {grade}: spacing {spacing} along the beam and gage {gage}; {threads}, {hole} hole",
    "{name}: viga continua sobre columna, {short} {title}":
        "{name}: beam continuous over a column, {short} {title}",
    ", filete de {size} al ala inferior":
        ", {size} fillet to the bottom flange",
    "El apoyo no tiene sujeción lateral: sujete el ala superior en la columna y agregue una "
    "riostra al ala inferior o atiezadores de altura completa en la viga.":
        "The support has no lateral restraint: hold the top flange at the column and add a "
        "brace to the bottom flange or full-depth stiffeners in the beam.",
    "Use una riostra del ala inferior más resistente, o atiezadores de altura completa que "
    "hagan la sujeción.":
        "Use a stronger brace of the bottom flange, or full-depth stiffeners that provide "
        "the restraint.",
    "Use una riostra del ala inferior más rígida (más área, más corta o más horizontal), o "
    "atiezadores de altura completa.":
        "Use a stiffer brace of the bottom flange (more area, shorter or flatter), or "
        "full-depth stiffeners.",
    "Los atiezadores con la columna son poco rígidos: use atiezadores más anchos, dos pares "
    "o una columna mayor, acerque el próximo arriostre del ala inferior o ponga una riostra.":
        "The stiffeners with the column are too flexible: use wider stiffeners, two pairs or "
        "a larger column, bring the next brace of the bottom flange closer or add a brace.",
    "Use pernos de mayor diámetro o aumente la separación a lo largo de la viga (más brazo "
    "para el momento).":
        "Use larger bolts or increase the spacing along the beam (more lever arm for the "
        "moment).",
    "Use pernos de mayor diámetro o con la rosca excluida.":
        "Use larger bolts or bolts with threads excluded.",
    "Use pernos de mayor diámetro (tracción y corte juntos).":
        "Use larger bolts (tension and shear together).",
    "Use pernos de mayor diámetro.":
        "Use larger bolts.",
    "El ala de la viga es delgada para la tracción de los pernos: reduzca el gramil, agregue "
    "atiezadores o separe más las filas.":
        "The beam flange is thin for the bolt tension: reduce the gage, add stiffeners or "
        "move the rows farther apart.",
    "Aumente el espesor de la placa superior o acerque los pernos a la columna (menos efecto "
    "palanca).":
        "Increase the thickness of the cap plate or bring the bolts closer to the column "
        "(less prying).",
    "Aumente la distancia al borde de la placa.":
        "Increase the edge distance on the plate.",
    "Use pernos mayores (el ala de la viga aplasta).":
        "Use larger bolts (bearing on the beam flange governs).",
    "Aleje los pernos del borde del ala o del extremo de la viga.":
        "Move the bolts away from the flange edge or the beam end.",
    "Agregue atiezadores en la viga o separe más las filas de pernos (menos tracción).":
        "Add stiffeners in the beam or move the bolt rows farther apart (less tension).",
    "Agregue atiezadores en la viga o separe más las filas de pernos.":
        "Add stiffeners in the beam or move the bolt rows farther apart.",
    "Agregue atiezadores sobre las caras de la columna o aumente el espesor de la placa "
    "superior (reparte la carga en más largo).":
        "Add stiffeners over the faces of the column or increase the thickness of the cap "
        "plate (it spreads the load over a longer length).",
    "Agregue atiezadores sobre las caras de la columna o una viga de alma más gruesa.":
        "Add stiffeners over the faces of the column or use a beam with a thicker web.",
    "Agregue atiezadores de altura completa bajo la carga sobre la columna.":
        "Add full-depth stiffeners under the load over the column.",
    "El alma sola no lleva el momento fuera del plano: agregue atiezadores de altura "
    "completa soldados al ala inferior.":
        "The bare web cannot carry the out-of-plane moment: add full-depth stiffeners welded "
        "to the bottom flange.",
    "Aumente el espesor de la placa superior, use una columna de pared más gruesa o ponga "
    "los atiezadores sobre las caras de la columna (reparten la carga en más ancho).":
        "Increase the thickness of the cap plate, use a column with a thicker wall or place "
        "the stiffeners over the faces of the column (they spread the load over a larger "
        "width).",
    "Aumente el filete de la columna al mínimo de la Tabla J2.4.":
        "Increase the column fillet to the minimum of Table J2.4.",
    "Aumente el filete o el largo de la placa superior.":
        "Increase the fillet or the length of the cap plate.",
    "Aumente el espesor de la placa superior o use una columna de pared más gruesa.":
        "Increase the thickness of the cap plate or use a column with a thicker wall.",
    "La sección de la columna no lleva la compresión con los momentos de la junta: use una "
    "columna mayor.":
        "The column section cannot carry the compression with the moments of the joint: use "
        "a larger column.",
    "Use atiezadores más anchos o más gruesos, dos pares, o una riostra al ala inferior que "
    "tome la fuerza de la sujeción.":
        "Use wider or thicker stiffeners, two pairs, or a brace to the bottom flange that "
        "takes the bracing force.",
    "Suelde los atiezadores al ala inferior (o aumente ese filete): por ahí pasa el momento "
    "de la sujeción lateral.":
        "Weld the stiffeners to the bottom flange (or increase that fillet): the moment of "
        "the lateral restraint goes through it.",
    "Ensanche los atiezadores (§J10.8: al menos b/3 − t_w/2).":
        "Widen the stiffeners (§J10.8: at least b/3 − t_w/2).",
    "Los atiezadores salen del ala: reduzca su ancho.":
        "The stiffeners stick out of the flange: reduce their width.",
    "Los agujeros debilitan el ala inferior en tracción: use pernos de menor diámetro o una "
    "viga de ala más gruesa.":
        "The holes weaken the bottom flange in tension: use smaller bolts or a beam with a "
        "thicker flange.",
    "La sección de la viga sobre la columna no resiste: use una viga mayor o revise los "
    "momentos del análisis.":
        "The beam section over the column is not strong enough: use a larger beam or review "
        "the moments of the analysis.",
    "Reduzca la placa: el borde queda lejos de los pernos (§J3.6).":
        "Reduce the plate: the edge is far from the bolts (§J3.6).",
    "Reduzca el gramil o aleje los pernos del extremo de la viga: falta distancia al borde "
    "del ala.":
        "Reduce the gage or move the bolts away from the beam end: the edge distance on the "
        "flange is too small.",
    "Aumente el gramil: el borde del ala queda lejos de los pernos (§J3.6).":
        "Increase the gage: the flange edge is far from the bolts (§J3.6).",
    "Ala superior de la viga sujeta lateralmente en la columna (cubierta, correa o puntal) "
    "antes de cargar la viga.":
        "Top flange of the beam held laterally at the column (deck, purlin or strut) before "
        "the beam is loaded.",
    "Viga variable de {depth}": "Beam of variable depth, {depth}",
    "{beam} acartelada": "{beam} with a haunch",
    "Viga de altura variable (VC-7)": "Beam of variable depth (VC-7)",
    "{depth} de altura sobre la columna, alas de {bf} × {tf} y alma de {tw}, {grade}. El ala "
    "inferior sube {left}° hacia el lado 1 y {right}° hacia el lado 2":
        "{depth} deep over the column, flanges of {bf} × {tf} and web of {tw}, {grade}. The "
        "bottom flange rises {left}° toward side 1 and {right}° toward side 2",
    "; la superior baja {left}° y {right}°": "; the top one falls {left}° and {right}°",
    "Cartela de la viga (VC-8)": "Haunch of the beam (VC-8)",
    "{depth} de altura bajo la viga, ala de {bf} × {tf} y alma de {tw}, {grade}. Termina a "
    "{left} del eje de la columna en el lado 1 y a {right} en el lado 2":
        "{depth} deep under the beam, flange of {bf} × {tf} and web of {tw}, {grade}. It ends"
        " {left} from the column axis on side 1 and {right} on side 2",
    "; el ala sube {left}° y {right}°": "; the flange rises {left}° and {right}°",
    "Ala inferior plana en {flat}, centrada en la columna":
        "Bottom flange flat along {flat}, centered on the column",
    "; filete de {size} del alma a las alas en las dos caras":
        "; {size} fillet of the web to the flanges on both faces",
    "; un par de atiezadores de {width} × {t} en cada quiebre":
        "; a pair of {width} × {t} stiffeners at each break",
    "Aumente el filete de los atiezadores del quiebre al alma.":
        "Increase the fillet of the stiffeners at the break to the web.",
    "Aumente el espesor o el ancho de los atiezadores del quiebre, o reduzca el ángulo del "
    "ala.":
        "Increase the thickness or the width of the stiffeners at the break, or reduce the "
        "angle of the flange.",
    "El alma o el ala no toman la fuerza del quiebre del ala inferior: ponga atiezadores en "
    "los quiebres, alargue la cartela o reduzca el ángulo.":
        "The web or the flange cannot take the force at the break of the bottom flange: put "
        "stiffeners at the breaks, lengthen the haunch or reduce the angle.",
    "Reduzca el ángulo del ala superior, ponga atiezadores de altura completa en el eje de la"
    " columna o use un alma más gruesa.":
        "Reduce the angle of the top flange, put full-depth stiffeners on the column axis or "
        "use a thicker web.",
    "Alargue la cartela (menos ángulo y menos momento en su extremo) o use una viga de alma "
    "más gruesa.":
        "Lengthen the haunch (smaller angle and less moment at its end) or use a beam with a "
        "thicker web.",
    "Aumente el filete del alma a las alas de la viga armada (o de la cartela).":
        "Increase the fillet of the web to the flanges of the built-up beam (or of the "
        "haunch).",
    "Aumente el filete del alma al mínimo de la Tabla J2.4.":
        "Increase the web fillet to the minimum of Table J2.4.",
    "Alargue la parte plana del ala inferior: debe cubrir la placa superior.":
        "Lengthen the flat part of the bottom flange: it must cover the cap plate.",
    "Ala inferior de la viga plana y paralela a la placa superior en todo su largo; ala "
    "doblada o empalmada con penetración completa en cada quiebre, y alma cortada siguiendo "
    "el ala.":
        "Bottom flange of the beam flat and parallel to the cap plate along its whole length;"
        " flange bent or spliced with complete penetration at each break, and web cut to "
        "follow the flange.",
    "Viga de altura variable o acartelada: se verifica la sección sobre la columna por teoría"
    " elástica (§F4, §F5), los quiebres de las alas y la soldadura del alma. La fuerza de "
    "cada quiebre sale del momento en la columna, dividido entre la altura: es un límite "
    "superior. El pandeo lateral de la viga variable y sus secciones lejos de la columna van "
    "en el diseño del miembro (Guía de Diseño 25). El modelo CalculiX termina antes del "
    "extremo de la cartela.":
        "Beam of variable depth or with a haunch: the section over the column is checked by "
        "elastic theory (§F4, §F5), with the breaks of the flanges and the weld of the web. "
        "The force at each break comes from the moment at the column divided by the depth: it"
        " is an upper bound. Lateral-torsional buckling of the variable beam and its sections"
        " away from the column belong to the design of the member (Design Guide 25). The "
        "CalculiX model stops before the end of the haunch.",
    ", pendiente {angle}°": ", slope {angle}°",
    "Pendiente de la viga (VC-5)": "Slope of the beam (VC-5)",
    "{angle}° (sube hacia el lado {side}). La placa superior sigue a la viga y la columna "
    "vertical se corta en bisel: huella de {length} × {width} mm y ángulo agudo de la "
    "soldadura ψ = {psi}°.":
        "{angle}° (it rises toward side {side}). The cap plate follows the beam and the "
        "vertical column is cut on a bevel: footprint of {length} × {width} mm and acute "
        "angle of the weld ψ = {psi}°.",
    "La viga tiene pendiente: V1, V2 y P son verticales y Hx es horizontal; el programa los "
    "pasa a los ejes de la viga.":
        "The beam is sloped: V1, V2 and P are vertical and Hx is horizontal; the program turns "
        "them into the axes of the beam.",
    "La viga tiene pendiente: V1, V2 y P son perpendiculares a la viga y Hx va a lo largo de "
    "ella.":
        "The beam is sloped: V1, V2 and P are perpendicular to the beam and Hx goes along it.",
    "P y Vx van en los ejes de la columna. Pn es la compresión perpendicular a la placa y Vp, "
    "la fuerza a lo largo de ella, que toman los pernos y las soldaduras.":
        "P and Vx are in the axes of the column. Pn is the compression perpendicular to the "
        "plate and Vp, the force along it, which the bolts and the welds take.",
    "Columna cortada en bisel con la pendiente de la viga; los filetes de las caras de "
    "adelante y de atrás son de una unión en T oblicua: verifique la garganta en los dos "
    "lados (AWS D1.1).":
        "Column cut on a bevel with the slope of the beam; the fillets of the front and back "
        "faces are those of a skewed T-joint: check the throat on both sides (AWS D1.1).",
    "Extremo de la columna cortado en bisel con la pendiente de la viga y cepillado o "
    "fresado, en contacto pleno con la placa o la viga (§M2.6): la compresión pasa por "
    "contacto y la soldadura toma la tracción y el corte.":
        "Column end cut on a bevel with the slope of the beam and planed or milled, in full "
        "contact with the plate or the beam (§M2.6): the compression goes by contact and the "
        "weld takes the tension and the shear.",
    "Viga W recta, horizontal o con pendiente de hasta 15°, continua sobre una columna "
    "vertical W o HSS o que termina "
    "cerca de ella. La viga y la columna como miembros (pandeo lateral de la viga entre "
    "arriostres, pandeo de la columna) van en el análisis global.":
        "Straight W beam, level or with a slope of up to 15°, continuous over a vertical W or "
        "HSS column or ending near it. The beam and the column as members (lateral-torsional "
        "buckling of the beam between braces, column buckling) belong to the global "
        "analysis.",
    "Un apoyo sin sujeción lateral declarada no cumple. La fuerza y la rigidez de la "
    "sujeción son las del Apéndice 6 de AISC 360-22 para la columna más las del ala inferior "
    "comprimida de la viga, sumadas como en una viga-columna (§6.4(b)). La riostra y lo que "
    "sujeta el ala superior no se diseñan aquí.":
        "A support without a declared lateral restraint does not comply. The force and the "
        "stiffness of the restraint are those of AISC 360-22 Appendix 6 for the column plus "
        "those of the compressed bottom flange of the beam, added as for a "
        "beam-column (§6.4(b)). The brace and what holds the top flange are not designed here.",
    "Los pernos giran sobre la cara comprimida de la columna (Guía de Diseño 24, ejemplo "
    "6.1). En la pared de la columna solo trabaja la franja bajo el alma de la viga, o el "
    "ancho de los atiezadores que quedan sobre ella.":
        "The bolts pivot at the face of the column in compression (Design Guide 24, Example "
        "6.1). Only the strip of the column wall under the beam web works, or the width of "
        "the stiffeners that stand over it.",
    "Un par de atiezadores en el eje de una columna HSS sujeta la junta, pero no descarga el "
    "alma sobre las caras de la columna: para eso hacen falta dos pares.":
        "One pair of stiffeners on the axis of an HSS column restrains the joint, but does "
        "not relieve the web over the faces of the column: that takes two pairs.",
    "Cálculo analítico: el modelo CalculiX de esta conexión todavía no está en el programa.":
        "Analytic design: the CalculiX model of this connection is not in the program yet.",
    "Sin requisitos sísmicos (AISC 341): el nudo no se diseña como conexión a momento de un "
    "pórtico sísmico.":
        "Without seismic requirements (AISC 341): the joint is not designed as a moment "
        "connection of a seismic frame.",
    "Riostra del ala inferior en la columna con la resistencia y la rigidez de los datos, "
    "conectada a un punto fijo de la estructura; diséñela aparte.":
        "Brace of the bottom flange at the column with the strength and the stiffness of the "
        "data, connected to a fixed point of the structure; design it apart.",
    "Atiezadores de altura completa soldados al alma y al ala inferior con los filetes de "
    "los datos: por ellos pasa la fuerza que sujeta la cabeza de la columna.":
        "Full-depth stiffeners welded to the web and the bottom flange with the fillets of "
        "the data: the force that holds the top of the column goes through them.",
    "Extremo de la columna cortado a escuadra y cepillado o fresado, en contacto pleno con "
    "la placa o la viga (§M2.6): la compresión pasa por contacto y la soldadura toma la "
    "tracción y el corte.":
        "Column end cut square and planed or milled, in full contact with the plate or the "
        "beam (§M2.6): the compression goes by contact and the weld takes the tension and "
        "the shear.",
    "Placa superior plana después de soldar la columna; agujeros de la placa y del ala "
    "alineados, fuera del filete entre el ala y el alma.":
        "Cap plate flat after welding the column; holes of the plate and the flange aligned, "
        "clear of the fillet between the flange and the web.",
    "Atiezadores ajustados (o soldados) al ala inferior y soldados al alma.":
        "Stiffeners fitted (or welded) to the bottom flange and welded to the web.",
    "Sujeción lateral":
        "Lateral restraint",
    "Ejes: x a lo largo de la viga (lado 1 en −x, lado 2 en +x), y a lo ancho, z hacia "
    "arriba; origen en la cara inferior de la viga, bajo el alma.":
        "Axes: x along the beam (side 1 at −x, side 2 at +x), y across it, z up; origin on "
        "the bottom face of the beam, under the web.",
    "La cabeza de la columna y el ala inferior comprimida necesitan una sujeción a lo ancho "
    "de la viga: una riostra al ala inferior, o atiezadores de altura completa con el ala "
    "superior sujeta. Un apoyo sin ella no cumple.":
        "The top of the column and the compressed bottom flange need a restraint across the "
        "beam: a brace to the bottom flange, or full-depth stiffeners with the top flange "
        "held. A support without it does not comply.",
    "Placa soldada a la columna y unida al ala inferior con cuatro pernos, dos a cada lado "
    "de la columna, o soldada al ala (VC-3).":
        "Plate welded to the column and joined to the bottom flange with four bolts, two on "
        "each side of the column, or welded to the flange (VC-3).",
    "A los dos lados del alma. Dos pares sobre las caras de una columna HSS (o las alas de "
    "una W) descargan el alma y reparten la carga en la pared; un par en el eje solo sujeta "
    "la junta.":
        "On both sides of the web. Two pairs over the faces of an HSS column (or the flanges "
        "of a W) relieve the web and spread the load on the wall; one pair on the axis only "
        "restrains the joint.",
    "Dos pares, sobre las caras de la columna":
        "Two pairs, over the faces of the column",
    "Un par, sobre el eje de la columna":
        "One pair, over the column axis",
    "Ala superior sujeta en la columna":
        "Top flange held at the column",
    "Del apoyo al próximo arriostre del ala inferior":
        "From the support to the next brace of the bottom flange",
    "Largo no arriostrado de la columna, a lo ancho de la viga":
        "Unbraced length of the column, across the beam",
    "C_d (doble curvatura)":
        "C_d (double curvature)",
    "Con riostra al ala inferior en la columna":
        "With a brace to the bottom flange at the column",
    "Resistencia disponible de la riostra":
        "Available strength of the brace",
    "Rigidez de la riostra":
        "Stiffness of the brace",
    "Con placa superior (VC-3)":
        "With a cap plate (VC-3)",
    "Filete de la placa al ala de la viga (VC-3)":
        "Fillet of the plate to the beam flange (VC-3)",
    "Con atiezadores en la viga (VC-3, VC-4)":
        "With stiffeners in the beam (VC-3, VC-4)",
    "Filete al ala inferior (en las dos caras)":
        "Fillet to the bottom flange (on both faces)",
    "Separación a lo largo de la viga":
        "Spacing along the beam",
    "Por ejemplo: VSC-1, viga V-3 sobre columna eje B-2":
        "For example: VSC-1, beam V-3 over column B-2",
    "W, M, S o HP del catálogo AISC":
        "W, M, S or HP of the AISC catalogue",
    "Vacío: la viga sigue a los dos lados. En VC-4 es obligatoria; el extremo queda del lado "
    "2 (+x)":
        "Empty: the beam goes on at both sides. Required in VC-4; the end is on side 2 (+x)",
    "A lo ancho de la viga (y); 0 con la columna centrada bajo el alma":
        "Across the beam (y); 0 with the column centred under the web",
    "Por la cubierta, una correa o un puntal. Sin esta sujeción el apoyo no cumple":
        "By the deck, a purlin or a strut. Without it the support does not comply",
    "L_br de la viga (Apéndice 6, §6.3.1b): el mayor de los dos lados":
        "L_br of the beam (Appendix 6, §6.3.1b): the larger of the two sides",
    "L_br de la columna (Apéndice 6, §6.2.2)":
        "L_br of the column (Appendix 6, §6.2.2)",
    "1.0, o 2.0 en el arriostre más cercano al punto de inflexión (§6.3.1b)":
        "1.0, or 2.0 at the brace nearest to the inflection point (§6.3.1b)",
    "Un tornapunta o la cuerda inferior de una correa. Si no hay, la sujeción la hacen los "
    "atiezadores de altura completa":
        "A kicker or the bottom chord of a joist. Without it, the full-depth stiffeners "
        "provide the restraint",
    "A lo ancho de la viga y con el método de las combinaciones: φR_n en LRFD, R_n/Ω en ASD":
        "Across the beam and with the method of the combinations: φR_n in LRFD, R_n/Ω in ASD",
    "Fuerza por unidad de desplazamiento lateral, por ejemplo 5 kN/mm o 30 kip/in":
        "Force per unit of lateral displacement, for example 5 kN/mm or 30 kip/in",
    "Si no, la columna se suelda directamente al ala de la viga":
        "Otherwise the column is welded directly to the beam flange",
    "En los dos bordes del ala, en todo el largo de la placa":
        "Along the two edges of the flange, over the whole length of the plate",
    "Entre las dos filas, una a cada lado de la columna":
        "Between the two rows, one on each side of the column",
    "Los agujeros deben quedar fuera del filete del ala con el alma":
        "The holes must be clear of the fillet between the flange and the web",
    "Siempre en VC-2; nunca en VC-1":
        "Always in VC-2; never in VC-1",
    "Por él pasa el momento de la sujeción lateral a la placa y la columna. Sin él, la "
    "verificación no cumple cuando hay momento":
        "The moment of the lateral restraint goes through it to the plate and the column. "
        "Without it, the check does not comply when there is a moment",
    "Solo los de altura completa sujetan la cabeza de la columna":
        "Only full-depth stiffeners hold the top of the column",
    "Casos de carga de servicio: fuerzas que la viga trae a la columna. V1 y V2 son los "
    "cortes del lado 1 (−x) y del lado 2 (+x), positivos si empujan la columna hacia abajo; "
    "M1 y M2, los momentos de la viga a cada lado, positivos si traccionan el ala inferior "
    "(sobre un apoyo interior, negativos). P es la carga sobre el ala superior justo en la "
    "columna; Hx, la fuerza a lo largo de la viga; Hy, la fuerza a lo ancho en el ala "
    "superior. Las combinaciones ASCE 7 (LRFD o ASD) se generan de los tipos. Un número sin "
    "unidad se toma en las unidades del proyecto.":
        "Service load cases: forces that the beam brings to the column. V1 and V2 are the "
        "shears of side 1 (−x) and side 2 (+x), positive when they push the column down; M1 "
        "and M2, the beam moments on each side, positive when they put the bottom flange in "
        "tension (over an interior support, negative). P is the load on the top flange right "
        "over the column; Hx, the force along the beam; Hy, the force across the beam at the "
        "top flange. The ASCE 7 combinations (LRFD or ASD) are generated from the types. A "
        "number without a unit is taken in the project units.",
    "Configuraciones, sujeción lateral, camino de las fuerzas y estados límite de la viga "
    "continua sobre una columna (F1 en un campo abre su sección)":
        "Configurations, lateral restraint, load path and limit states of the beam "
        "continuous over a column (F1 in a field opens its section)",
    "Calcula las verificaciones de AISC 360-22 (Capítulo J y Apéndice 6), del Manual (Partes "
    "7 a 9) y de las Guías de Diseño 13 y 24 para todas las combinaciones y la disposición":
        "Calculates the checks of AISC 360-22 (Chapter J and Appendix 6), the Manual (Parts "
        "7 to 9) and Design Guides 13 and 24 for all the combinations and the layout",
    "Viga sobre columna: {n} combinaciones calculadas.":
        "Beam over column: {n} combinations calculated.",
    "Viga continua sobre columna":
        "Beam continuous over a column",
    "Viga W que pasa sobre una columna W o HSS, apernada a la placa superior, con riostra al "
    "ala inferior. AISC 360-22 Capítulo J y Apéndice 6, y Guía de Diseño 24.":
        "W beam that runs over a W or HSS column, bolted to the cap plate, with a brace to "
        "the bottom flange. AISC 360-22 Chapter J and Appendix 6, and Design Guide 24.",
    "Viga sobre columna con atiezadores":
        "Beam over column with stiffeners",
    "Placa superior apernada y atiezadores en el alma de la viga, que sujetan la cabeza de "
    "la columna y descargan el alma. AISC 360-22 §J10.8 y Guías de Diseño 13 y 24.":
        "Bolted cap plate and stiffeners on the beam web, which hold the top of the column "
        "and relieve the web. AISC 360-22 §J10.8 and Design Guides 13 and 24.",
    "Viga soldada sobre columna":
        "Beam welded over a column",
    "Viga W soldada a la placa superior de la columna o directamente a la columna, sin "
    "pernos. AISC 360-22 §J2 y §J10.":
        "W beam welded to the cap plate of the column or directly to the column, without "
        "bolts. AISC 360-22 §J2 and §J10.",
    "Viga sobre columna extrema":
        "Beam over an end column",
    "La viga termina cerca del eje de la columna: apoyo de borde o voladizo corto, con placa "
    "apernada y atiezadores opcionales. AISC 360-22 §J10.":
        "The beam ends near the column axis: edge support or short overhang, with a bolted "
        "plate and optional stiffeners. AISC 360-22 §J10.",
    "Viga sobre columna: {n} pernos":
        "Beam over column: {n} bolts",
    "FEM: soldadura de la placa al ala de la viga":
        "FEM: weld of the plate to the beam flange",
    "FEM: rigidez lateral de la sujeción":
        "FEM: lateral stiffness of the restraint",
    "Curva fuerza-desplazamiento lateral":
        "Lateral force-displacement curve",
    "rigidez exigida, combinación {name}":
        "required stiffness, combination {name}",
    "rigidez inicial de la junta":
        "initial stiffness of the joint",
    "Desplazamiento lateral del ala superior [{unit}]":
        "Lateral displacement of the top flange [{unit}]",
    "Fuerza lateral [{unit}]":
        "Lateral force [{unit}]",
    "Rigidez inicial de la junta, con el tramo de columna del modelo":
        "Initial stiffness of the joint, with the piece of column of the model",
    "Rigidez con la columna articulada en la base":
        "Stiffness with the column pinned at its base",
    "Fuerza máxima de la curva":
        "Largest force of the curve",
    "Desplazamiento con la rotura del primer perno (F_nt A_b)":
        "Displacement at the rupture of the first bolt (F_nt A_b)",
    "Fuerza a lo ancho de la viga en el ala superior contra su desplazamiento, con el "
    "extremo del tramo de columna fijo, sin otras cargas y sin factores. Da la rigidez con "
    "que la junta sujeta la cabeza de la columna; la rigidez con la columna articulada en la "
    "base se compara con la que pide el Apéndice 6 cuando la sujeción la hacen los "
    "atiezadores.":
        "Force across the beam at the top flange against its displacement, with the end of "
        "the piece of column fixed, no other loads and no factors. It gives the stiffness "
        "with which the joint holds the top of the column; the stiffness with the column "
        "pinned at its base is compared with the one that Appendix 6 asks for when the "
        "stiffeners provide the restraint.",
    "La curva se detuvo antes del desplazamiento previsto: el último punto es el último "
    "incremento resuelto.":
        "The curve stopped before the intended displacement: the last point is the last "
        "solved increment.",
    "Soldadura de la placa al ala de la viga: fuerza normal (tracción) y cortante por unidad "
    "de largo":
        "Weld of the plate to the beam flange: normal force (tension) and shear per unit length",
    "A lo ancho de la viga, el modelo tiene el ala superior sujeta sobre la columna: la "
    "riostra sujeta el ala inferior.":
        "Across the beam, the model has the top flange held over the column: the brace holds "
        "the bottom flange.",
    "A lo ancho de la viga, el ala superior del modelo queda libre y lleva la fuerza del "
    "arriostramiento, P_br = {force}: la sujetan los atiezadores.":
        "Across the beam, the top flange of the model is free and carries the bracing force, "
        "P_br = {force}: the stiffeners restrain it.",
    "El modelo CalculiX da más tracción en el perno que el diseño analítico (palanca "
    "elástica): aumente el espesor de la placa, use pernos de mayor diámetro o agregue "
    "atiezadores.":
        "The CalculiX model gives more bolt tension than the analytic design (elastic "
        "prying): increase the plate thickness, use larger bolts or add stiffeners.",
    "La viga fluye en la junta: agregue atiezadores sobre las caras de la columna o use una "
    "viga de alma más gruesa.":
        "The beam yields at the joint: add stiffeners over the faces of the column or use a "
        "beam with a thicker web.",
    "La columna fluye junto a la placa: use una columna de pared más gruesa o una placa "
    "superior más gruesa.":
        "The column yields next to the plate: use a column with a thicker wall or a thicker "
        "cap plate.",
    "Aumente el espesor de la placa superior.":
        "Increase the thickness of the cap plate.",
    "La junta del modelo es poco rígida a lo ancho de la viga: use una placa o un ala más "
    "gruesa, atiezadores más anchos, dos pares o una columna mayor, o ponga una riostra al "
    "ala inferior.":
        "The joint of the model is too flexible across the beam: use a thicker plate or "
        "flange, wider stiffeners, two pairs or a larger column, or add a brace to the "
        "bottom flange.",
    "Modelo CalculiX: un tramo corto de la viga y de la columna, con el extremo de la "
    "columna fijo. La soldadura de los atiezadores no se modela (comparten nodos con la "
    "viga) y se verifica con el cálculo analítico.":
        "CalculiX model: a short piece of the beam and of the column, with the end of the "
        "column fixed. The weld of the stiffeners is not modelled (they share nodes with the "
        "beam) and is checked with the analytic design.",
    "Curva momento-giro (un modelo CalculiX más)":
        "Moment-rotation curve (one more CalculiX model)",
    "Giro de la cabeza de la columna en el plano de la viga: el resorte del apoyo para el "
    "modelo de la estructura":
        "Rotation of the top of the column in the plane of the beam: the spring of the "
        "support for the model of the structure",
    "Curva fuerza-desplazamiento lateral (un modelo CalculiX más)":
        "Lateral force-displacement curve (one more CalculiX model)",
    "Rigidez de la junta a lo ancho de la viga; con ella se verifica la que pide el Apéndice "
    "6 cuando sujetan los atiezadores":
        "Stiffness of the joint across the beam; it is compared with the one that Appendix 6 "
        "asks for when the stiffeners restrain",
    "Curvas":
        "Curves",
    "Curvas momento-giro y fuerza-desplazamiento lateral del apoyo (si se marcan en "
    "Identificación)":
        "Moment-rotation and lateral force-displacement curves of the support (if ticked in "
        "Identification)",
    "Calcula las verificaciones de AISC 360-22 (Capítulo J y Apéndice 6), del Manual (Partes "
    "7 a 9) y de las Guías de Diseño 13 y 24 para todas las combinaciones y la disposición, "
    "y resuelve con CalculiX las combinaciones marcadas en Cargas (y las curvas si se piden)":
        "Calculates the checks of AISC 360-22 (Chapter J and Appendix 6), the Manual (Parts "
        "7 to 9) and Design Guides 13 and 24 for all the combinations and the layout, and "
        "solves with CalculiX the combinations ticked in Loads (and the curves if asked for)",
    "Además, {n} curvas (un modelo más por curva).":
        "Also, {n} curves (one more model per curve).",
    "Curva fuerza-desplazamiento lateral: {n} puntos; rigidez de la junta {k}, con la "
    "columna {total}.":
        "Lateral force-displacement curve: {n} points; stiffness of the joint {k}, with the "
        "column {total}.",
    "Las curvas se calculan con CalculiX al resolver, si se marcan en Identificación.":
        "The curves are calculated with CalculiX when solving, if ticked in Identification.",
}

for _texts in (FREE_JOINT, TRUSS_ENDS, _BEAM_ON_COLUMN, _GUSSET_JOINT,
               _HSS_JOINT, _EMBEDDED_PLATE, _BRACING_W, _CHEVRON, _BRACING,
               _BRACING_BOLTED,
               _BRACING_FEM, _BRACING_SEISMIC, _WELDED_MOMENT,
               _COMMON, _END_PLATE_CURVE, _COLUMN_ON_BEAM,
               _COLUMN_ON_HSS, _END_PLATE, _SHEAR_TAB,
               _SPLICE, _HSS_SPLICE, _ANGLE_SPLICE,
               _THROUGH_BOLT, _TRUSS, _EXPRESSIONS):
    for _es, _en in _texts.items():
        EN.setdefault(_es, _en)
