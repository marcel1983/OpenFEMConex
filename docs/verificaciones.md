# Verificaciones normativas con demandas del FEM

`openfemconex run` resuelve cada combinación y, con los resultados, evalúa las
verificaciones de [`checks.py`](../src/openfemconex/checks.py). Cada una es una
función pura que devuelve demanda, capacidad, ratio, la traza del cálculo y la
cláusula, con el mismo `CheckResult` de OpenConex. El resultado se imprime y se
escribe en `reporte.html` (ejemplo: [ejemplo_reporte_dg1_4_7.html](ejemplo_reporte_dg1_4_7.html)).

```bash
.venv/bin/openfemconex run examples/dg1_2ed_ej_4_7.ocnx --combo LRFD-2 --edition dg1-2ed
```

Con `--reuse` no se vuelve a correr ccx si el `.inp` no cambió, por ejemplo para
comparar ediciones.

## Ediciones

| `--edition` | Acero | Concreto | Diferencias que aplican aquí |
|---|---|---|---|
| `current` (por defecto) | AISC 360-22 | ACI 318-19 Cap. 17 | Acero del anclaje con Ase·futa; φ = 0.65 a cortante; tope 9√f'c·ca1^1.5 en Vb; fricción según DG1 3.ª ed. |
| `dg1-2ed` | AISC 360-05 | ACI 318-08 Ap. D | Como los aplica la DG1 2.ª ed.: acero del anclaje 0.75·Fu·Ab y 0.4·Fu·Ab con φ = 0.75 (J3.6); sin tope en Vb; cláusulas D.x |

En las dos, el aplastamiento usa φ = 0.65, que es el que usa la guía (AISC 360-05
J8 dice 0.60). Las fórmulas de arrancamiento, extracción y palanca son iguales
en ambas ediciones del ACI para anclajes preinstalados; cambian la numeración y
los puntos de la tabla.

## Qué se verifica y de dónde sale la demanda

| Verificación | Demanda (FEM) | Capacidad |
|---|---|---|
| Aplastamiento del concreto | Compresión resultante repartida en el mayor bloque rectangular centrado en ella, (N − 2\|x\|)(B − 2\|y\|) | φ·0.85·f'c·√(A2/A1) ≤ φ·1.7·f'c (J8) |
| Deformación plástica de la placa | PEEQ medio por elemento | Límite de referencia, 5 % por defecto (`--strain-limit`) |
| Flexión de la placa por tracción | Tracción de la fila × brazo al centro del patín | φ·Fy·B·tp²/4 (DG1) |
| Anclaje, acero a tracción | Tracción máxima de un anclaje | según edición |
| Arrancamiento del concreto en tracción | Suma de tracciones del grupo traccionado, con su excentricidad y los bordes del pedestal | Ncbg (método CCD) |
| Extracción (pullout) | Tracción máxima | 8·Abrg·f'c |
| Desprendimiento lateral | Tracción máxima, si hef > 2.5·ca1 | Nsb |
| Cortante por fricción | Cortante que pasa por el contacto | φ·μ·C con sus topes; C es la compresión FEM |
| Anclaje a cortante, arrancamiento y palanca | Cortante de los anclajes, solo con arandelas soldadas | Vsa, Vcbg, Vcpg |
| Interacción tracción-cortante | Ratios anteriores | suma ≤ 1.2 |
| Anclaje con arandela soldada | Tracción y cortante de cada anclaje, flexión con brazo (tp + tw/2)/2 | F'nt reducido, AISC J3.7 (360-05) o J3.8 (360-22) |
| Refuerzo de anclaje (pedestal) | Tracción del grupo y cortante de los anclajes | φ·As·fy con φ = 0.75; reemplaza al arrancamiento si cumple |
| Pedestal | P y M de la combinación, más V·h | Flexocompresión biaxial por compatibilidad de deformaciones y cuantía mínima de 1 % |
| Llave de cortante | Todo el cortante en su dirección | Verificaciones de OpenConex (ACI 318-19 §17.11, con aplastamiento hasta dos espesores de profundidad; AISC J4 y J2.4) |
| Rigidizadores | Deformación plástica media por elemento y fuerzas en sus soldaduras | Límite de PEEQ, filete con aumento direccional y b/t ≤ 0.56√(E/Fy) |
| Soldadura columna-placa | Fuerza por unidad de longitud en la pared de la columna justo sobre la placa, en el punto más solicitado | Filete con aumento direccional (J2.4) |

Las verificaciones del concreto son de resistencia última y solo se evalúan en
combinaciones LRFD. Con la edición vigente se calcula además el camino analítico
de OpenConex (DG1 3.ª ed.) con las mismas cargas, y entra al veredicto (ver la
regla abajo); con rigidizadores, su espesor de placa y su soldadura columna-placa
quedan como *No rige* (`checks.analytic_scope`).

## Regla del veredicto (todas las conexiones)

[`verdict.py`](../src/openfemconex/verdict.py) es el único lugar donde se decide
si una conexión cumple. Las verificaciones analíticas (OpenConex) y las que usan
las demandas del FEM entran juntas:

- en cada verificación rige la mayor razón de los dos métodos (`worst`, con la
  razón dividida por su límite);
- la conexión cumple solo si ninguna verificación aplicable falla (`passes`): una
  sola, analítica o FEM, basta para que no cumpla;
- un modelo que no llega al 100 % de la carga agrega la verificación
  `*.fem_converged`, que no cumple (`unconverged`), también en placa base, pernos
  pasantes y placa de extremo;
- `applicable=False` (*No rige*) queda solo para lo que no aplica al diseño, con el
  motivo en la traza (`not_applicable`), nunca para dejar fuera un método.

`CheckSet` da `all_checks`, `ok`, `worst` y `governs` (método que gobierna) al
`ComboResult` de cada tipo; `ComboReport.decisive` de la placa base reúne FEM,
camino analítico y arriostres; `summary_row` arma la fila del resumen del reporte
(Rige (FEM), Rige (analítico), Gobierna, Estado) y la GUI muestra el método que
gobierna en el árbol, la barra de estado y la tabla de verificaciones.

## Validación contra la Guía de Diseño 1, 2.ª edición

`tests/test_checks_dg1.py` reproduce las capacidades de los ejemplos:

| Ejemplo | Valor de la guía | Calculado |
|---|---|---|
| 4.3, 4.5, 4.7: tracción de anclajes de ¾, ⅞ y 1½ in | 14.4, 19.6 y 57.7 kips | igual (0.5 %) |
| 4.10: cortante de un anclaje de ¾ in | 7.69 kips | igual |
| 4.5: arrancamiento, hef = 13 in | 77.5 kips | 77.5 kips |
| 4.5b: pedestal de 20 in, hef' = 5.33 in | 25.6 kips | 25.6 kips |
| 4.7: arrancamiento, hef = 18 in | 134 kips | 133.8 kips |
| Tabla 3.2: extracción con tuerca pesada, ⅞ y 1½ in | 27.3 y 70.1 kips | 26.6 y 69.8 kips |
| 4.10: arrancamiento en cortante, c1 = 14 in | 32.7 kips | 32.7 kips |
| 4.5: filete de 3/16 in transversal | 6.26 kips/in | 6.26 kips/in |
| 4.7: aplastamiento con A2/A1 = 1 | 2.21 ksi | 2.21 ksi |
| 4.7: espesor por tracción | 1.24 in | 1.24 in |

Y con el modelo FEM del ejemplo 4.7 (`tests/test_dg1_4_7.py`):

| Verificación | Guía | FEM + `dg1-2ed` |
|---|---|---|
| Anclaje a tracción | 38.0 / 57.7 = 0.66 | 0.67 |
| Arrancamiento del concreto | 76.0 / 134 = 0.57 | 0.57 |
| Extracción | 38.0 / 70.1 = 0.54 (tabla, fisurado) | 0.39 (no fisurado, ψ = 1.4) |
| Aplastamiento | 1.00 por construcción | 1.03 |
| Soldadura | no se calcula | 0.78 con el filete mínimo de 5/16 in |
| Deformación plástica de la placa | no aplica | 0.01 |

El aplastamiento da 1.03 y no 1.00 porque en el FEM los anclajes toman 7 % menos
tracción que en la fórmula de la guía con los anclajes en la misma posición,
así que la resultante de compresión queda 0.1 in más cerca del borde. El
concreto del modelo es elástico y no redistribuye; un concreto con plastificación
local llevaría ese 3 % a los anclajes. Se intentó con una ley de contacto con
meseta en ccx y no convergió; queda pendiente.

Otros ejemplos de la guía resueltos por FEM: 4.5 (levantamiento neto: 17.5 kips
por anclaje y ratios 0.89, 0.90 y 0.69, iguales a la guía, también en ASD) y
4.11 (tracción, cortante y flexión del anclaje; en el FEM aparece efecto
palanca que la guía no considera). La llave de cortante tiene su propio ejemplo
en `examples/llave_de_cortante.ocnx` (datos del ejemplo 4.9 de la 2.ª ed.; con las reglas
de la 3.ª ed. la excentricidad de la llave sube la tracción de los anclajes, así que el
ejemplo usa anclajes de 1 in F1554 Gr. 55 a 2¼ in del centro y una llave A572 Gr. 50).

## Guía de Diseño 1, 3.ª edición: ejemplo 4.7-11

`examples/dg1_3ed_ej_4_7_11.ocnx` (W12×96, Pu = 376 kips, Mu = 3600 kip·in,
placa de 24 × 22 × 2 in, anclajes de 1 in a f = 9.25 in), con las normas
vigentes:

| Resultado | Guía (bloque rectangular) | FEM |
|---|---|---|
| Tracción total en anclajes | 42.0 kips | 65.3 kips |
| Longitud de apoyo | 8.60 in | 9.8 in |
| Resultante de compresión, desde el eje | 7.70 in | 6.82 in |

Aquí el FEM da 55 % más tracción que la guía. La guía supone la placa rígida,
con el bloque de presión pegado al borde; en el modelo la placa de 2 in con
5.65 in de voladizo se flexiona y la compresión se concentra bajo el patín, a
6.82 in del eje en vez de 7.70 in, con lo que baja el brazo de palanca. Con
esa demanda el anclaje de 1 in no cumple a tracción (ratio 1.24), mientras
que con el método de la guía sí. El concreto del modelo es elástico, lo que
limita cuánto puede extenderse el apoyo; aun así es una diferencia que el
ingeniero debe conocer al usar placas flexibles.

## Columna inclinada en la placa base

La columna puede inclinarse respecto a la vertical con dos ángulos, uno visto en
la elevación x-z y otro en la y-z, hasta 30° cada uno. El detalle está en la
Ayuda (Verificaciones › Columna inclinada). En resumen:

- **Modelo.** La placa se malla con la huella real de la columna, que es la
  sección cortada por un plano horizontal (d / cos α<sub>x</sub>,
  b<sub>f</sub> / cos α<sub>y</sub>), y la columna sube por su eje inclinado. La
  carga entra en la cabeza inclinada con M_top = M − r × F.
- **Cargas.** Se ingresan en los ejes de la columna, en el punto donde el eje
  cruza la cara inferior de la placa. Se proyectan a los ejes de la placa
  (P, Vx, Vy, Mx, My y una torsión Mz alrededor de la vertical) para el modelo y
  las verificaciones. El reporte muestra ambas.
- **Soldadura.** La fuerza por unidad de largo se mide sobre el largo real de la
  huella. La garganta de un filete de catetos iguales en la unión en T oblicua es
  w·cos(ψ/2) en el lado agudo y w·sin(ψ/2) en el obtuso: el promedio con filetes
  a ambos lados, la menor con un solo filete. ψ ≥ 60° (AWS D1.1) limita la
  inclinación.
- **DG1.** Con las fuerzas proyectadas y un perfil equivalente del tamaño de la
  huella. Es una aproximación de la guía, que supone la columna vertical.
- **Validación.** Las pruebas comparan la proyección de cargas con un cálculo
  vectorial independiente, verifican el equilibrio del modelo de CalculiX
  inclinado y que a 0° el resultado no cambia. También revisan que la fuerza por
  unidad de largo de la soldadura con un esfuerzo uniforme dé σ·t/cos α en las
  paredes cortadas en bisel.

## Pernos pasantes en concreto

Módulo `openfemconex.through_bolt` (analítico, sin FEM todavía): viga con placa
frontal unida a un muro o columna nuevo con pernos pasantes sin adherencia y una
placa posterior corrida, o una segunda viga del otro lado con los mismos pernos.
Cada cara tiene una zona de apoyo arriba y otra abajo; los pernos de cada grupo
llevan la mayor tracción de los dos lados y la fuerza no equilibrada ΔF cruza el
espesor por un puntal diagonal. La ayuda integrada (tema *Pernos pasantes en concreto*)
explica el camino de las fuerzas con esquemas.

| Componente | Verificación |
|---|---|
| Placa frontal, pernos, soldaduras | Las de placa de extremo de las Guías de Diseño 16 y 4 (OpenConex) para cada viga; la placa de la otra cara hace de ala de la columna |
| Concreto | Aplastamiento bajo cada placa (§22.8) con el área limitada por la flexión de la placa; punzonamiento de la fuerza no equilibrada de cada grupo (§22.6), con b0 recortado por los bordes de una columna; hendimiento detrás de cada placa (§25.9 por analogía) |
| Muro o columna | Puntal y tensor del par T·z (Cap. 23): ángulo, puntal, nodos C-C-T, refuerzo vertical como tensor y su desarrollo; flexocompresión de la franja de muro o de la columna con ΔM = (M1 − M2) + (V1 − V2) h/2 (§22.4) |
| Cortante | Fricción bajo la compresión de cada cara (DG1) o, con grout, perno más cargado a tracción, cortante y flexión sobre la holgura (AISC J3.7) y apoyo del perno en el grout (§22.8) |

Las pruebas (`tests/test_through_bolt.py`) comparan cada verificación con un
cálculo a mano independiente, incluidos los casos de la conexión opuesta
(balanceada, desbalanceada, un solo lado y sismo). Pendiente: interfaz, proyecto
`.ocnx` y modelo CalculiX.

## Momento con placa de extremo

Módulo `openfemconex.end_plate_project`: viga unida al ala de una columna con
placa de extremo al ras o extendida. Las verificaciones son las del motor de
OpenConex (`openconex.connections.moment`), validado allí contra las Guías de
Diseño 16, 4 y 39 y AISC 358-22; este módulo lleva los datos del proyecto a ese
motor, corre todas las combinaciones (LRFD o ASD) y arma el reporte común. La
ayuda integrada (tema *Momento con placa de extremo*) explica las configuraciones
y el camino de las fuerzas con esquemas.

| Componente | Verificación |
|---|---|
| Placa de extremo | Fluencia por líneas de fluencia (DG16 tablas 3-2 a 4-6, DG4 tabla 3.3 para 8ES); cortante de la extensión (§J4.2) |
| Pernos | Ruptura con o sin acción de palanca (DG16); cortante, aplastamiento y desgarre de los pernos del lado comprimido (§J3.7, §J3.11) |
| Soldaduras | Alma a cortante y a tracción cerca de los pernos, alas con filete (§J2.4) |
| Columna | Flexión del ala (DG4), fluencia y aplastamiento del alma (§J10.2, §J10.3), pandeo con vigas a ambos lados (§J10.5), zona de panel (§J10.6), placas de continuidad (§J10.8, DG13) y placa doble; columna que termina en el nudo: reducciones de §J10 según la distancia al tope (d para la fluencia, d/2 para aplastamiento y pandeo) y flexión del ala con el borde libre del tope (patrón propio, `end_plate.column_flange_end`) |
| Sísmico | BUEEP (4E) y BSEEP (4ES, 8ES) de AISC 358-22 cap. 6 con AISC 341-22: límites de precalificación, esbeltez, cortante de la viga, relación columna-viga, zona de panel y placas de continuidad |

Las pruebas (`tests/test_end_plate.py`) comprueban que los datos del proyecto
llegan al motor sin cambios con el Ejemplo A de la Guía de Diseño 4 (4E) y el
Ejemplo 6.3-2 de la Guía de Diseño 39 (4ES sísmica).

El modelo CalculiX (`openfemconex.end_plate_fem`) lleva la placa sobre el modelo
de placa base: la viga es la "columna" (tramo elástico de dos peraltes), la placa
de extremo la "placa base" y el ala cercana de la columna el "bloque"; con
`model.ColumnFlange` la malla agrega el resto de la columna (alma, ala lejana,
placas de continuidad y placa doble), todo de acero elastoplástico con nodos
compartidos, empotrada en los extremos del tramo (altura de la placa más un
peralte de columna a cada lado); los pernos son resortes solo a tracción entre la
arandela y la tuerca en la cara interior del ala, ajustados sin pretensión para las verificaciones (la
pretensión de la Tabla J3.1 queda como opción del modelo, para la rigidez en
servicio). Con sus resultados:

| Verificación FEM | Criterio |
|---|---|
| Perno más cargado | Tracción con acción de palanca y cortante, F'nt de §J3.7 |
| Placa, alas y alma de la columna, rigidizadores, placas de continuidad, placa doble | Deformación plástica equivalente media por elemento ≤ 5 % |
| Soldaduras de filete | §J2.4; alas con la fuerza repartida en su ancho, alma en su punto más cargado |

`tests/test_end_plate_fem.py` comprueba el modelo, la malla y el archivo de
CalculiX y resuelve la 4E de la Guía de Diseño 4 con un momento de servicio.

La curva momento-rotación (`end_plate_fem.moment_rotation`) es un modelo más con
los pernos pretensados (par de fuerzas T_b en un primer paso, Tabla J3.1) y un
momento solo hasta 1.5 veces el mayor de las combinaciones, en pasos de 5 %; la
rotación es la del extremo de la viga menos su giro elástico M·L_c/EI, medida
respecto de la sección de la columna en el eje de la viga (con la zona de panel)
o, con la opción `curve_connection_only`, respecto del ala sobre el alma entre
las alas de la viga (solo la conexión); se calculan las dos y la otra queda como
comparación. La
conexión se clasifica con K_s·L/EI (comentario de AISC 360-22 §B3.4: FR ≥ 20,
simple ≤ 2), con K_s secante en el momento de servicio (mayor ASD, o mayor LRFD
/ 1.5). En la 4E del ejemplo (`examples/placa_extremo.ocnx`, malla rápida) la
curva con la zona de panel tiene 15 puntos hasta 1012 kN·m a 18 mrad, con
K_s·L/EI = 23 (FR); solo la conexión da K_s·L/EI = 72. La meseta viene de la
fluencia del alma en la zona de panel, por debajo de los 1326 kN·m de la placa
por líneas de fluencia.

## Corte simple con placa

Módulo `openfemconex.shear_tab_project`: placa simple convencional o extendida
soldada al ala o al alma de una columna o al alma de una viga principal, apernada
al alma de la viga. Las verificaciones de resistencia son las del motor de
OpenConex (`openconex.connections.shear`), validado allí contra los ejemplos de
diseño II.A del AISC; este módulo lleva los datos del proyecto a ese motor, corre
todas las combinaciones (V y P, LRFD o ASD) y arma el reporte común. La ayuda
integrada (tema *Corte simple con placa*) explica configuraciones, apoyos, cotas,
estados límite, carga axial, giro y deriva con esquemas.

| Componente | Verificación |
|---|---|
| Pernos | Grupo excéntrico por centro instantáneo (convencional: e de la tabla 10-9, a/2 o a con 6 a 12 pernos en agujero estándar, recalculado aquí sobre el resultado de OpenConex) con corte, aplastamiento y desgarre en placa y alma (§J3.7, §J3.11; Manual Parte 7 y tabla 10-9) |
| Placa | Fluencia y ruptura por cortante, bloque de corte (§J4); extendida: flexión, pandeo lateral, ruptura por flexión e interacción (F11) y t_max (Manual Ec. 10-6, 10-7) con las excepciones de la Parte 10 (una línea: placa o alma cumplen la tabla 10-9; dos líneas: ambas; l_eh ≥ 2d en placa y alma) |
| Soldadura y apoyo | w ≥ 5t_p/8 y espesor del apoyo que desarrolla la soldadura (Manual Ec. 9-6) |
| Viga | Destajada: flexión con pandeo local o lateral, cortante y bloque de corte (Manual Parte 9); sin destaje: fluencia del alma por cortante |
| Carga axial | Tracción con la resultante inclinada, tracción e interacción de la placa, bloque de corte (Manual Parte 12); compresión de la placa como ménsula (§J4.4, K = 1.2) |
| Configuración convencional (propio) | 2 a 12 pernos, a ≤ 3½ in, separación ≤ 3 in, distancia del alma de la viga ≥ 2d con ¼ in de tolerancia; espesor máximo de t_p o t_w de la tabla 10-9 según n y agujero (2-5 SSL sin límite, 2-5 STD y 6-12 SSL d/2 + 1/16 in, 6-12 STD d/2 − 1/16 in), que reemplaza al límite fijo d/2 + 1/16 in de OpenConex |
| Geometría (propio) | Placa en el alma recta de la viga; viga entre las alas de la columna (b_f ≤ d − 2k_des); destaje que libra el ala de la viga principal |
| Giro requerido | max(giro objetivo, R·L²/12EI), más la deriva Δ/h con la revisión de deriva |

Si OpenConex rechaza la disposición de los pernos, el reporte lo dice y el bloque
de disposición muestra la distancia que falta. Las pruebas
(`tests/test_shear_tab.py`) comprueban con los ejemplos II.A-17A, II.A-18, II.A-19A
y II.A-19B que los datos del proyecto llegan al motor sin cambios, el factor C/n
con la excentricidad de la tabla 10-9 contra la tabla 10-10b del Manual (1.5 %), y
las comprobaciones propias. Los esquemas de la ayuda se generan con
`tools/render_shear_tab_help.py`.

### Ángulo doble empernado

`configuration: double_angle` con el bloque `angles` (perfil L, acero, ala en el
apoyo, largo, l_ev, l_eh en cada ala). OpenConex (`double_angle.py`) da la
transferencia del corte en cada lado (por perno, el menor entre corte del perno y
aplastamiento o desgarramiento en ángulos, alma o apoyo, §J3.7 y §J3.11), la
fluencia y ruptura por cortante de los ángulos (§J4.2) y el bloque de cortante de
cada ala (§J4.3); con tracción axial, la Parte 12. OpenFEMConex agrega:

| Verificación | Criterio |
|---|---|
| `shear_tab.angle_length_min` | l ≥ T/2 = (d − 2 k_des)/2 de la viga (Manual Parte 10) |
| `shear_tab.angle_thickness_max` | t ≤ 5/8 in, para que los ángulos se doblen y den el giro (Manual Parte 10) |
| `shear_tab.support_gage_fit` | Gramil del apoyo g = 2 (ala − l_eh) + t_w ≤ b_f de la columna (condición del programa) |
| `detail.bolt_*` | Separación y distancias al borde en el ala de la viga y en el ala del apoyo (`detail.bolt_spacing_support` es el gramil del apoyo) |

`tests/test_shear_tab_gui.py` reproduce el ejemplo II.A-1A (φR_n de los pernos
282 kips).

Modelo CalculiX (`shear_face_fem.build_angles_model`): los dos ángulos en hexaedros con
el ala sobre el apoyo en contacto (como la placa de extremo) y el ala sobre el alma
unida por pernos a corte doble (cubo entre el agujero del alma y los de ambos ángulos,
R_ult = mín(2F_nv A_b, 2 × 2.4 d t F_u, 2.4 d t_w F_u), holgura horizontal como en la
placa simple).

| Verificación | Criterio |
|---|---|
| `shear_tab.fem_bolt` | Perno del alma más deformado ≤ Δ_max = 0.34 in |
| `shear_tab.fem_bolt_support` | Perno al apoyo más deformado ≤ Δ_max |
| `shear_tab.fem_bolt_tension` | Tracción y corte (J3.7) del perno al apoyo más traccionado, con el efecto palanca de las alas; entra al veredicto (la palanca del perno superior es local a las alas y casi no baja con el apoyo real) |
| `shear_tab.fem_plate_strain`, `shear_tab.fem_beam_strain`, `shear_tab.fem_support_strain` (apoyo real) | PEEQ ≤ límite de Análisis |

II.A-1A con malla rápida: LRFD (226 kips) en unos 5 min; pernos al apoyo a 0.37 de
Δ_max y del alma a 0.32; momento en la cara 92 kN·m (817 kip·in, el del equilibrio) y
tracción del perno superior ≈ 17 kips (entra al veredicto).

### Placa de extremo a corte

`configuration: end_plate`; el bloque `plate` lleva `thickness`, `length`, `width`,
`gage`, `grade`, `lev` y `weld` (`a` y `leh` no se usan: l_eh = (ancho − g)/2), y la
separación de la viga al apoyo es el espesor de la placa. OpenConex (`end_plate.py`)
da la transferencia del corte por fila de dos pernos (corte del perno, aplastamiento o
desgarramiento en la placa y en el apoyo, §J3.7 y §J3.11), la fluencia y ruptura por
cortante de la placa (§J4.2), el bloque de cortante (§J4.3), la soldadura al alma
2 r_w (l − 2w) (§J2.4) y el espesor mínimo del alma (Manual ec. 9-3); con destaje, la
sección destajada sin pernos en el alma. OpenFEMConex agrega:

| Verificación | Criterio |
|---|---|
| `shear_tab.plate_length_min` | l ≥ T/2 = (d − 2 k_des)/2 de la viga (Manual Parte 10) |
| `shear_tab.plate_thickness_min`, `shear_tab.plate_thickness_max` | 1/4 in ≤ t_p ≤ 3/8 in, para que la placa se doble y dé el giro (Manual Parte 10) |
| `shear_tab.gage_min`, `shear_tab.gage_max` | 3½ in ≤ g ≤ 5½ in (Manual Parte 10) |
| `shear_tab.plate_width_fit` | Ancho ≤ b_f de la columna (ala) o ≤ T de la columna (alma) (condición del programa) |
| `detail.bolt_*` | Separación y distancias al borde superior, inferior y laterales (con SSL se descuenta C_2 de l_eh) |

`tests/test_shear_tab_gui.py` reproduce el ejemplo II.A-11A (φR_n de los pernos 96.4
kips, fluencia 128, ruptura 86.3, bloque 93.8, soldadura 67.9 kips, con 0.5 % de
diferencia por el redondeo de los agujeros).

Modelo CalculiX (`shear_face_fem.py`, el resto en `shear_tab_fem.py`): la placa entre
la cara del apoyo (x = 0) y la viga, que comparte los nodos del alma con la placa
(soldadura rígida); cada nodo de la cara apoya con un GAPUNI que comprime y no
tracciona (suavizado `SMOOTH`); la placa tiene sus agujeros y cada perno sigue el
movimiento medio del acero bajo su cabeza (`holes.follow`), con un resorte axial E·A_b/agarre en su eje y un cubo de material de perno a corte (ley de la Parte 7
con R_ult = mín(F_nv A_b, 2.4 d t F_u de la placa y del apoyo)). Las referencias del
agujero, del cubo y del apoyo están en el plano de contacto (x = 0): una ecuación entre
nodos con distinto x pasaría el cortante sin su par, V·(t + 10 mm), como ocurría hasta la
versión 0.24.0 en la placa de extremo, el ángulo doble y los asientos apernados. Las pruebas comparan el
momento en la cara con el del equilibrio de la viga (su carga y la reacción del centro del
vano). La viga queda
elástica más allá de la placa también en las combinaciones (su flexión en el centro
del vano no es de la conexión). El apoyo es rígido.

| Verificación | Criterio |
|---|---|
| `shear_tab.fem_bolt` | Deformación del perno más exigido ≤ Δ_max = 0.34 in (Manual Parte 7) |
| `shear_tab.fem_bolt_tension` | Perno más traccionado con su corte: f_t ≤ φF'_nt, F'_nt = 1.3F_nt − F_nt f_v/(φF_nv) ≤ F_nt (§J3.8) |
| `shear_tab.fem_plate_strain`, `shear_tab.fem_beam_strain`, `shear_tab.fem_support_strain` (apoyo real) | PEEQ ≤ límite de Análisis (5 %) |

La curva momento-giro agrega el evento de rotura por tracción de un perno (T =
F_nt A_b). II.A-11A con malla rápida: LRFD-2 (60 kips) en unos 90 s, giro 0.028 rad,
e = M/V ≈ 1.1 in, tracción del perno superior ≈ 9 kips (con el apoyo rígido, 1.5 in y
12 kips).

### Asientos

`configuration: seated` con el bloque `seat` (ángulo, acero, `osl` = ala horizontal,
largo, gramil y `weld` si va soldado; `bolts.rows` son filas de dos pernos y
`bolts.top` se mide desde el tope del asiento) o `stiffened_seat` con el bloque
`stiffener` (W, l, espesor, acero, filete, `two_sided`, placa de asiento); los dos con
`top_angle` (perfil, largo, pernos por ala, filete). OpenConex (`seated.py`,
`stiffened_seat.py`) da el largo de apoyo (Manual ec. 10-1 a 10-3), la fluencia por
cortante y la flexión del ala horizontal, los pernos o la soldadura del ala vertical
(tabla 10-6), el ancho mínimo del rigidizador (tabla 9-4), su soldadura (tabla
10-8), su espesor, el espesor del apoyo (ec. 9-6, 9-7), el aplastamiento de la placa
de asiento (§J7.1) y los detalles estándar del ángulo superior y de la placa de
asiento. OpenFEMConex agrega:

| Verificación | Criterio |
|---|---|
| `shear_tab.seat_width_fit` | Largo del asiento (o ancho de la placa de asiento) ≤ b_f de la columna o ≤ T entre sus alas (condición del programa) |
| `shear_tab.fit_between_flanges` | Viga entre las alas de la columna, apoyo en el alma |
| `detail.bolt_*` | Asiento apernado: separación, borde inferior del ala vertical y extremos del ángulo |

`tests/test_shear_tab_gui.py` reproduce II.A-12A (fluencia por cortante 108 kips,
flexión 95.5 kips con el k_des exacto, pernos 4 × 22.5 kips) y II.A-14/15 (soldadura
139 kips, aplastamiento 295 kips). No hay modelo CalculiX todavía.

### Placa doblada esviada

`configuration: bent_plate` con el bloque `bent_plate` (esviaje, espesor, acero,
largo, l_ev, l_eh, `row_distance` g, `load_offset` e_B, ancho y ala en la viga de las
placas A y B, radio de doblado, filete, retornos y `weld_offset`). La placa A toma
R·e_B/g. OpenConex (`bent_plate.py`) revisa en cada placa los pernos (corte,
aplastamiento y desgarramiento en la placa, aplastamiento en el apoyo), la fluencia y
ruptura por cortante, el bloque de cortante y la soldadura en C por el centro
instantáneo (tabla 8-8), y el espesor del alma (ec. 9-3) y de la placa (§J2.2b).
OpenFEMConex agrega el ajuste de las placas al alma recta o bajo el destaje, el
destaje que libra la viga principal y la disposición de los pernos de las dos filas
(`detail.bolt_*`). `tests/test_shear_tab_gui.py` reproduce II.A-10 con las placas de
3/8 in (ruptura 53.9, bloque 56.1, soldadura 64.2 kips en la placa B).

### Placas y ángulos en columnas HSS

Columnas HSS cuadradas o rectangulares, con `support_kind: hss_column` y la cara en `hss_face` (B o H).
El motor es OpenConex (`hss_face.py`, `single_plate.py` y `double_angle.py`), validado con los ejemplos 5.1, 5.2 y 5.3 de la Guía de Diseño 24, 2.ª ed.

| Configuración | Verificación |
|---|---|
| Placa a la cara (`conventional`) | Las de la placa simple; pared no esbelta, punzonado de la pared (Manual Ec. 10-10) y ajuste en la cara plana B − 3t |
| `through_plate` | La placa cruza las dos paredes. La excentricidad se toma como un par entre las soldaduras de las dos caras: la del frente lleva R (H + a)/H, y con esa fuerza se revisan los filetes y el cortante de la pared |
| `double_angle`, soldado al tubo | Filetes a la cara o, con `angles.corner`, soldadura acampanada en las esquinas (Tabla J2.2). La garganta no se cuenta más allá de la resistencia de la pared |
| `single_angle` | Un ángulo soldado al tubo y apernado al alma, con la soldadura en L (tabla 10-12) y el espesor mínimo del Manual (`shear_tab.angle_thickness_min`) |

**Modelo CalculiX.** La placa y la placa pasante usan `shear_tab_fem` con el tubo real como apoyo
(`shear_support_fem`); la pasante tiene una ranura en cada pared, y solo las soldaduras la unen al tubo. Los
ángulos usan `shear_face_fem` con líneas de soldadura en lugar de los pernos del apoyo. En la placa
pasante y los ángulos, `shear_tab.fem_weld` reparte las resultantes del modelo sobre cada línea de forma
plástica (f = F/L ± 4 M/L²), porque el máximo elástico en el extremo de la línea no representa su
resistencia. Es un criterio de este programa. La placa a la cara conserva el máximo en L/10.

**Diferencia con la Guía 24.** En el ejemplo 5.2 (cuatro filas) la fórmula da 0.80 para la soldadura. El
modelo da cerca de 1.16 (1.05 con cinco filas), porque la soldadura de la esquina toma también el momento de la reacción
respecto de esa esquina, que la fórmula no incluye. Por eso la plantilla usa cinco filas y la ranura con GMAW o FCAW-G, de garganta mayor. Manda el mayor de
los dos resultados.

Pruebas: `tests/test_shear_tab.py` y `tests/test_shear_hss_fem.py`.

### Modelo CalculiX del corte simple

Módulo `openfemconex.shear_tab_fem`: placa y viga (hasta el centro del vano, con su
destaje) en hexaedros C3D8I elastoplásticos, la placa empotrada en la cara del
apoyo (rígido), el ala superior arriostrada lateralmente y cada perno como un cubo
C3D8 de un material elastoplástico a corte entre el acero que rodea
sus agujeros en la placa y en el alma (CalculiX sigue los resortes no lineales con
su rigidez secante y no converge cuando el perno empieza a apoyar tras la holgura;
la plasticidad da la tangente consistente). El cubo de lado b sigue la ley sobre el
deslizamiento resultante (x, z): G = k₁/b, τ = F/b², σ_vM = √3 τ y
ε_p = γ_p/√3. La holgura horizontal son dos elementos GAPUNI (+x y −x) entre la cara
del cubo y el agujero de la placa, con un resorte blando mientras está abierta. La
ley es la de la Parte 7 del Manual,
R = R_d (1 − e^(−10Δ))^0.55 hasta Δ_max = 0.34 in, con R_d = φR_ult o R_ult/Ω
(R_ult = mín(F_nv A_b, k d t F_u) en placa y alma) y, en horizontal, la holgura de
los agujeros con el perno centrado.

| Verificación | Criterio |
|---|---|
| `shear_tab.fem_bolt` | Deformación del perno más exigido, más allá de la holgura, ≤ Δ_max = 0.34 in (equivale al criterio del centro instantáneo con R_d) |
| `shear_tab.fem_weld` | Filetes con la mayor fuerza por unidad de largo de las reacciones de la línea de soldadura, en tramos de L/10 (§J2.4) |
| `shear_tab.fem_plate_strain`, `shear_tab.fem_beam_strain`, `shear_tab.fem_support_strain` (apoyo real) | Deformación plástica equivalente ≤ límite de Análisis (5 %) |
| `shear_tab.fem_converged` | Aparece solo si CalculiX no llegó a la carga completa |

El reporte da además el momento en la soldadura, la excentricidad e = M/V contra
la del diseño y el giro del extremo de la viga. `tests/test_shear_tab_fem.py`
comprueba la ley de los pernos, la malla, el archivo .inp y, con CalculiX, el
ejemplo II.A-17A: la reacción en la soldadura igual a V, la excentricidad entre
a/2 y un empotramiento, los pernos lejos de Δ_max y el giro de una viga
simplemente apoyada.

### Curva momento-giro del corte simple

Se calcula siempre, después de las combinaciones, en una sola corrida de CalculiX
(`shear_tab_fem.moment_rotation`): los pernos con su resistencia nominal R_ult, la
viga elástica más allá de la conexión, la mayor reacción V aplicada hasta el
20 % del paso (amplitud LOAD) y luego, con V sostenida, la sección del centro del
vano girada hasta máx(2 θ_req, 0.06 rad) (amplitud TURN). CalculiX no lleva los
elementos GAPUNI a un segundo paso, por eso todo va en un paso con amplitudes. Cada
incremento da un punto (θ, M en la soldadura).

| Verificación | Criterio |
|---|---|
| `shear_tab.rotation_capacity` | Giro requerido θ_req ≤ giro disponible: el menor entre la rotura del primer perno (deformación = Δ_max) y el contacto del ala inferior con el apoyo (el extremo del ala recorre la separación) |
| `shear_tab.simple_stiffness` | K_s·L/EI ≤ 2 (conexión simple), con K_s = M_s/θ_s a la reacción de servicio (mayor ASD, o mayor LRFD/1.5); ≥ 20 sería FR |

`tests/test_shear_tab_fem.py` comprueba los eventos y la rigidez sobre una curva
sintética, el archivo .inp y, con CalculiX, que la curva del ejemplo II.A-17A
converge hasta el final, que el ala inferior toca el apoyo antes de romper un perno
y que el giro disponible supera al requerido.

## Empalmes de vigas y columnas

`splice_project.py` lleva los datos del proyecto al motor de OpenConex
(`openconex.connections.splice`): empalmes pernados de viga (cubreplacas de ala
exteriores e interiores opcionales, cubreplacas de alma) y de columna (cubreplacas de
ala, rellenos con el factor de §J5.2, extremos fresados con aplastamiento §J7 y
cubreplacas de alma opcionales). Las alas toman M/d más su parte de la axial; el alma,
el cortante con el grupo excéntrico de la Parte 7; el cortante del eje débil de la
columna (Vw) y su momento (Mw) se reparten por mitades entre las alas: método elástico
en los pernos y tensión de pico en las cubreplacas. La prueba `tests/test_splice.py`
comprueba que los datos dan el mismo modelo y los mismos resultados que el cargador de
proyectos de OpenConex, y OpenConex valida sus estados límite contra un cálculo
independiente al 0.5 % (sin ejemplo publicado todavía).

Los empalmes soldados usan `openconex.connections.splice.welded`:

- viga CJP (`cjp`): metal base del ala a tracción y del alma a corte (Tabla J2.5) y
  dimensiones de los agujeros de acceso (§J1.6);
- viga con cubreplacas soldadas (`welded_plates`): filetes con la Ec. J2-6, límites de
  §J2.2b, metal base a lo largo del filete (§J4.2), cubreplaca a tracción con U de la
  Tabla D3.1 y en compresión con K = 0.65; el alma lleva las cubreplacas pernadas;
- columna PJP o CJP (`groove`): soldadura de ala con la fuerza de pico T + 3 Mw/b_f
  (φ = 0.80 en tracción normal), garganta mínima de la Tabla J2.3, alma soldada o con
  cubreplacas pernadas, aplastamiento con extremos fresados;
- columna soldada en taller y pernada en obra (`shop_welded`): pernos y cubreplaca del
  lado superior como el empalme pernado, filetes a la columna inferior.

Las verificaciones de tamaño, longitud y garganta de las soldaduras van con cada
combinación (no dependen de las cargas, pero no son de la disposición de pernos). No
incluye aún la placa de apoyo entre columnas.

### Empalme de viga con placas de extremo

`splice_end_plate.py` (configuración `end_plate`, bloque `end_plate` del proyecto con
los mismos campos que la conexión de placa de extremo): cada tramo lleva una placa
soldada a su extremo y las dos placas se pernan entre sí. La Guía de Diseño 16 diseña
estos empalmes como una placa de extremo viga-columna, así que las verificaciones son
las del motor de OpenConex (`openconex.connections.moment.end_plate.end_plate_checks`,
ids `moment.end_plate_*`, ver la conexión de placa de extremo) con la "columna"
reemplazada por la placa opuesta: una sección cuyo ala es la placa (su ancho, espesor y
acero), de modo que el aplastamiento de los pernos de compresión es el de la placa. Los
estados límite del lado de la columna (flexión del ala, fluencia y aplastamiento del
alma, zona de panel) no aplican. La disposición (`end_plate_detailing`) verifica §J3.4,
§J3.5 en las placas y la holgura de las filas a las alas de la viga. No hay curva
momento-giro para esta configuración.

El modelo CalculiX es medio empalme (`end_plate_fem.splice_half_model`): la viga y su
placa sobre un plano de simetría rígido en la cara de la placa (contacto con el bloque
de apoyo de la placa base con f'c = 10⁶ MPa) y los pernos con su resorte EA/t_p hasta
ese plano, de modo que la tracción y el efecto palanca salen como en la placa real.
`tests/test_splice_end_plate.py` comprueba que el analítico coincide con el de la
conexión de placa de extremo con la misma viga y placa, y que la tracción de los pernos
del FEM queda cerca de M/(d − t_f)/4 por perno.

### Modelo CalculiX de los empalmes

`splice_fem.py` arma el modelo de un empalme pernado (`BeamSplice` o `ColumnSplice`):
los dos miembros como mallas propias de hexaedros (C3D8I; C3D8 en la parte elástica
lejana), las cubreplacas de ala exteriores e interiores y las de alma, y cada perno como
un cubo de "material de perno" entre el movimiento medio del acero que rodea el agujero del
miembro y el del que rodea los de sus cubreplacas, cuyo corte sigue la ley de la Parte 7,
R = R_d(1 − e^(−10Δ))^0.55, con R_d = φR_ult o R_ult/Ω y
R_ult = mín(n_s F_nv A_b h_f, k d t F_u del miembro, k d Σt F_u de las cubreplacas)
(k = 2.4 con deformación considerada, h_f el factor de rellenos de §J5.2 en los pernos
del miembro con rellenos). Un resorte rígido a lo largo del perno sujeta las chapas; los
pernos apoyan sin holgura. En columnas con extremos fresados y sin separación, elementos
GAPUNI unen los nodos coincidentes de los dos extremos (solo compresión, sin fricción).
El extremo lejano del miembro inferior está empotrado; el del superior es un cuerpo
rígido con su nodo de referencia en el centro del empalme, donde se aplican V, M, P, Vw
y Mw de la combinación. Ejes: x a lo largo del miembro, z en el plano del alma; las
columnas se giran a la vertical en la vista y en el .vtu.

| Id | Verificación |
|---|---|
| `splice.fem_flange_bolt` | Corte del perno de ala más deformado ≤ φR_ult (o R_ult/Ω); pasado Δ_max = 0.34 in la demanda es φR_ult Δ/Δ_max |
| `splice.fem_web_bolt` | Igual para el perno de alma más deformado |
| `splice.fem_plate_strain` | Deformación plástica equivalente de las cubreplacas ≤ 5 % |
| `splice.fem_member_strain` | Deformación plástica equivalente de los miembros en la zona del empalme ≤ 5 % |
| `splice.fem_converged` | Fracción de la carga alcanzada (solo si no convergió) |
| `splice.fem_fillet_weld` | Filete más cargado de las cubreplacas soldadas: su fuerza (suma de los resortes de la línea) por unidad de longitud, con la resistencia direccional de §J2.4 (`openconex` `fillet_weld_line`); a lo largo del filete la fuerza x es corte, en el transversal la y |
| `splice.fem_groove_weld` | Tracción de la soldadura de ranura del ala más traccionada: PJP ≤ φ 0.6 F_EXX E b (φ = 0.80, Ω = 1.88); CJP ≤ φ F_y b_f t_f (φ = 0.90, Ω = 1.67), Tabla J2.5 |

El giro y el acortamiento del empalme se miden con los desplazamientos de las alas en
dos secciones a d/4 más allá de las cubreplacas. `tests/test_splice_fem.py` resuelve el
empalme de viga de la plantilla (cada perno de ala lleva cerca de T/n, con T = M/d, como
en el diseño analítico; un poco menos porque las cubreplacas de alma toman parte del
momento) y la columna con extremos fresados a compresión pura (la carga pasa por el
apoyo y los pernos casi no trabajan).

Soldaduras: cada par de nodos coincidentes que una soldadura une queda atado por tres
resortes `SPRING2` (x, y, z) de rigidez 20 E h (`TIE_STIFFNESS`, h el tamaño de la
malla); las fuerzas de cada línea (`WeldLine`) son k Σ(u_a − u_b) con los
desplazamientos del conjunto `WELDNODES`. CJP: se atan todos los pares de la cara del
empalme (las vigas CJP llevan sus agujeros de acceso); PJP: solo los de la garganta
efectiva de alas y alma, el resto apoya por contacto `GAPUNI` cuando los extremos están
fresados; cubreplacas soldadas: los nodos del borde de la cubreplaca a los del ala en la
longitud del filete y, si hay filete transversal, los del extremo de la cubreplaca.
Comparación con el diseño analítico en las plantillas (LRFD, combinación de mayor
momento, malla rápida): viga con cubreplacas soldadas, fuerza total de los filetes de
un lado 803 kN contra T = M/d = 839 kN, filete FEM 0.95 contra 0.87 analítico (el FEM
toma la línea más cargada, el analítico el grupo); viga CJP, tracción del ala 718 kN
contra 839 kN (el alma soldada toma parte del momento); columna PJP, 211 kN contra
232 kN; columna soldada en taller, filetes 0.22 contra 0.22.

Curva momento-giro (`moment_rotation`, `SpliceCurve`): el mismo modelo sin cargas, el
extremo cargado gira (`*BOUNDARY` del nodo de rotación) hasta 1.5 M_p 2L/EI + 0.03 rad
en incrementos de hasta 0.02 del total, con los pernos a R_ult nominal. El momento es la
reacción del empotramiento y el giro el de las secciones de medida. Se informan M_max,
M_u (al llegar el primer perno a Δ_max, o el máximo), M_u/M_p con M_p = F_y Z del
miembro más débil y K_i·L/EI con K_i secante a M_p/3. Siempre en vigas; en columnas con
la opción `curve` del proyecto. En la plantilla (W21X62, malla rápida), el empalme CJP
llega a M_max = 807 kN·m contra M_p = 804 kN·m con K_i·L/EI = 0.99 (resistencia y
rigidez del miembro); el pernado se detiene en 719 kN·m por la plastificación de las
alas en la sección neta de los agujeros (§F13.1 analítico: M_n = 706 kN·m), con los
pernos a 1.1 mm y K_i·L/EI = 0.74. Para que la corrida siga cuando todos los pernos
llegan a R_ult a la vez, su ley gana un 5 % más allá del final de la curva de la Parte 7
(`CURVE_HARDENING`); la corrida se detiene cuando el incremento baja de 2·10⁻⁴.

### Diseño sísmico de los empalmes (AISC 341-22)

Módulo `openfemconex.splice_seismic`, activado por el bloque `seismic` de la conexión
(`system`: `SFRS` miembro del sistema sismorresistente, `SMF` pórtico especial a
momento; `Ry` (0: Tabla A3.2), `splice_height`, `clear_height`, `story_height`,
`distance`, `protected`, `expected`). Agrega combinaciones de capacidad
(`Combination.capacity`) que pasan por el motor analítico completo, divididas por α_s
(1.0 LRFD, 1.5 ASD):

| Combinación | Cuándo | Fuerzas |
|---|---|---|
| `D2.5b` | Columnas | M = T·d de la columna superior con T = 0.5 R_y F_y A_f del ala menor (§D2.5b) |
| `D2.5c` | Columnas con `story_height` | V = M_pc/H, Vw = M_pc,y/H con M_pc = F_y Z de la columna menor (§D2.5c) |
| `E3.6g` | Columnas de SMF pernadas o soldadas en taller | M = R_y F_y Z_x de la columna menor, V = ΣM_pc/H (§E3.6g) |
| `RyFyZx` | Vigas de SMF con `expected` | M = R_y F_y Z_x, V el mayor de las combinaciones (§E3) |

Z se calcula con las placas de la sección (sin los filetes del alma: 2 a 5 % menos que
el catálogo). Requisitos que no son combinaciones (bloque `AISC 341-22`):

| Id | Verificación |
|---|---|
| `splice.seismic_location` | Empalme de columna a 4 ft (1.2 m) o más de la conexión viga-columna; con altura libre menor que 8 ft, a la mitad (§D2.5a) |
| `splice.seismic_pjp_tension` | Soldadura PJP del ala: 2.0 T de la combinación sísmica más exigida (las con Ω0 si las hay) ≤ φR_n (§D2.5b) |
| `splice.seismic_smf_cjp` | Columnas soldadas de SMF: garganta = espesor del ala, es decir CJP (§E3.6g) |
| `splice.seismic_protected_zone` | Vigas de SMF: zona protegida (dato, o 1.5 d) ≤ distancia de la cara de la columna al empalme (§E3.5c) |

`tests/test_splice_seismic.py` compara las combinaciones con cálculos a mano con las
propiedades del catálogo (W14X90 sobre W14X132 y W21X62, A992 con R_y = 1.1). Las
cláusulas se escribieron con AISC 341-22 a confirmar con la norma.

## Apoyo de armadura en columna HSS o W

`truss_project.py` arma el modelo de OpenConex (`openconex.connections.truss.support`)
con los datos del proyecto: B, H y t de diseño de la HSS del catálogo; área y peralte
de cada barra del catálogo (el módulo de las soldaduras para M_y es, si no se da, el
de dos líneas de la mitad de la longitud separadas por el peralte); brazo de la placa
de columna c = g/2 − B/2 y separación libre entre atiezadores = paso − t_s; lado del
atiezador sobre la placa, por defecto (ancho de la placa − B)/2; ranura acampanada de
toda la altura de la placa. Las fuerzas de las barras se combinan con los factores de
cada combinación y el motor las suma en el centro de los pernos (resultante en el
reporte). Las verificaciones, sus cláusulas y su validación son las de OpenConex
(catálogo `truss.*`, `hss.*` y `plate.yield_line` de su manual técnico); la
disposición de pernos (§J3.4 a §J3.6 en las dos placas) va en el bloque
"Disposición de pernos" (`TrussResults.detailing`).

`tests/test_truss_support.py` comprueba que el modelo del proyecto es el del detalle
de validación de OpenConex (HSS12×12×1/4, dos placas de 3/4 in, 18 pernos de 1-1/4 in,
atiezadores de 3/8 in) y que las verificaciones del proyecto son las del motor con las
mismas fuerzas: con las fuerzas simultáneas del modelo de la nave (cuerda superior en
tracción) gobierna la plastificación de la pared de la HSS bajo los atiezadores. Con el
lado del atiezador sobre la pared de 150 mm (la medida del plano) la razón es 1.21, como
en OpenConex, y no cumple; con 200 mm, el valor por omisión, baja a 0.85 y cumple.

Con una columna W (`truss_project._build_w`, perfiles W, HP, M y S del catálogo) no
hay placa de columna ni atiezadores: el ala de la W es la placa de los pernos
(`WColumnSide.face`, ancho b_f, espesor t_f) y su brazo es c = g/2 − t_w/2; el motor
cambia `truss.column_plate_*` por `truss.column_flange_*` y agrega
`truss.column_web_compression`, `truss.column_web_crippling` y
`truss.column_web_tension` (§J10.2 y §J10.3; `column_near_end` para un extremo a
menos de d). El gramil debe dejar los pernos sobre el ala (g/2 < b_f/2) y fuera del alma
(g/2 > t_w/2 + d_b/2); la distancia al borde del ala va en la disposición de pernos. `tests/test_truss_support.py` comprueba
el tipo W de la plantilla (W14X132, nueve filas de dos pernos a 140 mm): verificaciones
del ala y del alma, sin las de la pared, los atiezadores ni la placa de columna, y sus
requisitos de instalación y alcance.

### Modelo CalculiX (`truss_fem.py`)

Hexaedros C3D8I en mallas tensoriales con las mismas líneas para todos los cuerpos
(las caras en contacto y los bordes soldados coinciden), tamaño ≈ 1.5 d_b (25 a 50 mm;
la malla rápida lo multiplica por 1.6):

- columna HSS: las cuatro paredes, un elemento en el espesor, B por encima y por debajo
  de la placa de columna; elástica a más de B/4 de la placa (C3D8). Extremo inferior
  empotrado (cuerpo rígido), superior guiado (solo desplazamiento a lo largo de la
  columna, con P_c). M_c no se aplica;
- placa de columna sobre la pared (contacto nodo a superficie, presión lineal con
  E/20 por mm, sin fricción; ver σ∞ abajo) y soldada a las esquinas (resortes de
  20 E h en las tres direcciones); placa de armadura sobre la placa de columna (el
  mismo contacto);
- atiezadores triangulares horizontales (escalera de hexaedros) soldados con resortes
  a la placa y a la pared lateral; un atiezador de los extremos que caería fuera de la
  placa va en su borde (`tr_scene.stiffener_levels`);
- pernos: cada placa con su agujero real; el perno sigue el movimiento medio del acero bajo la
  cabeza y la tuerca (`holes.follow`) y, entre los dos, un resorte axial E A_b/(t_1 + t_2) y dos de cortante con la rigidez inicial de
  la ley de la Parte 7 (`shear_tab_fem.bolt_stiffness` con φR_ult); sin pretensión;
- tracción que aguanta el contacto antes de abrirse, σ∞: 0.02 MPa
  (`shear_tab_fem.CONTACT_TENSION`, la misma en empalmes HSS, columna sobre viga y viga
  sobre columna). Sumada en toda la placa descarga los pernos: con 0.5 MPa, el valor
  hasta la 0.25.0, el ejemplo AA-2 al 25 % de su carga daba 0 kN en los pernos, y ahora
  21.6 kN (22.0 con 0.01). Queda un efecto menor en cargas muy bajas: la columna W de
  la plantilla, al 10 % de su carga, da 10 % menos tracción de la proporcional. Con
  columna HSS, CalculiX necesita decenas de incrementos diminutos si
  empieza con 0.02: la carga entra con 0.5 MPa y dos pasos más, con la carga puesta, lo
  bajan a 0.1 y 0.02 (`CONTACT_STAGES`, `*CHANGE SURFACE BEHAVIOR`). Si uno de esos dos
  no converge vale la última solución y el reporte lo avisa. La curva momento-giro de la
  columna HSS se queda en 0.5 MPa;
- columna W (`_build_w_model`): alas y alma en un solo cuerpo, un hexaedro en cada
  espesor, la placa de armadura en contacto con el ala y los pernos a través de ella;
  sin placa de columna, atiezadores ni soldaduras de la columna (no hay
  `truss.fem_column_plate_strain` ni verificaciones de soldaduras);
- barras: cuerpo rígido sobre su huella en la cara de la placa de armadura (ancho del
  perfil × peralte/cos θ, como mucho la longitud de soldadura; cada nodo a la barra
  más cercana; fuera de los agujeros), cargado en su punto de trabajo con las fuerzas
  de `support.resultant` (`fem_loads`).

| Id | Verificación con demandas del FEM |
|---|---|
| `truss.fem_bolt_tension` | Perno más traccionado (la tracción del modelo ya incluye la palanca) con su cortante: φF'nt A_b (§J3.7) |
| `truss.fem_bolt_shear` | Cortante del perno más exigido ≤ φF_nv A_b (§J3.7) |
| `truss.fem_stiffener_wall_weld` | Soldadura del atiezador a la pared más cargada: fuerza de sus resortes repartida en el lado, dos filetes, resistencia direccional (§J2.4) |
| `truss.fem_stiffener_plate_weld` | Igual, soldadura del atiezador a la placa de columna |
| `truss.fem_column_strain` | Deformación plástica equivalente de la pared de la HSS (zona no elástica) ≤ 5 % |
| `truss.fem_column_plate_strain`, `truss.fem_truss_plate_strain`, `truss.fem_stiffener_strain` | Ídem en las placas y los atiezadores |
| `truss.fem_converged` | Fracción de la carga alcanzada (si no converge) |

`tests/test_truss_fem.py` comprueba la malla (cada perno con sus dos agujeros, cada
atiezador soldado en sus dos lados, ningún nodo en dos cuerpos rígidos), que las
fuerzas del modelo suman la resultante analítica, el archivo de CalculiX y las
verificaciones de un resultado inventado; con CalculiX resuelve la combinación de
gravedad del detalle (atiezadores de 200 mm). Resultado con la malla por omisión
(17 800 nodos, 3 min): la cuerda superior (252 kN) la toman las filas de pernos más
cercanas, con palanca en los bordes de las placas: 328 kN en el perno más traccionado
(razón 0.89) contra 44 kN del reparto elástico del diseño analítico (razón 0.12), que
supone placas rígidas; la pared de la HSS queda casi elástica (0.36 % de deformación
plástica, en la zona comprimida). Con 35 y 50 mm el perno cambia menos del 3 %.

Curva momento-giro (`truss_fem.moment_rotation`, opcional con el dato `curve`, y la
combinación `curve_combination` o, vacía, `governing_combination`: la de mayor |M| de
la resultante): el mismo modelo con las fuerzas de la combinación × λ, λ de 0 a
`curve_factor` = 1.5 / (razón analítica más alta), entre 3 y 10, en incrementos fijos
de 4 %. θ = giro de la placa de armadura (arandelas de las filas extremas) menos el de
la cara opuesta de la columna en las mismas alturas; M = λ M_R. `TrussCurve` da
θ(λ = 1), K_s = M/θ (resorte del apoyo para el modelo global), K_i (primer punto) y
λ_u: la rotura del primer perno (tracción del resorte = F_nt A_b, interpolada) o el
último incremento resuelto. `tests/test_truss_fem.py` comprueba sus propiedades con
una curva inventada y, con CalculiX, la curva de la plantilla W. Con el detalle de validación
(combinación de gravedad, M = 825 kN·m, malla de 80 mm, unos 6 min): θ = 0.12 mrad con
la combinación, K_s ≈ 6 900 MN·m/rad; la curva se ablanda desde λ ≈ 1.3 (fluencia de la
pared y de las placas) y el perno superior llega a F_nt A_b en λ = 1.54, coherente con
la razón FEM 0.89 del perno (φ = 0.75) con la combinación.

Columna W (plantilla, combinación LRFD-2, malla de 80 mm, unos 45 s): converge; la
fila superior toma la cuerda superior (136 kN) con algo de palanca, 64 kN por perno
con la malla por omisión, y la W queda elástica. Con la cuerda fuera del grupo de
pernos (por ejemplo siete filas con la cuerda 240 mm sobre la última) la palanca de la
placa en voladizo multiplica la tracción del perno: el modelo la muestra y el reparto
elástico del diseño analítico no.

## Empalme de angulares sencillos y dobles

`angle_splice_project.py` arma el modelo de OpenConex
(`openconex.connections.splice.angle`) con los datos del proyecto: alas, espesor, área
y k_des de cada tramo del catálogo (el tramo B puede tener otro espesor, no otras
alas), orientación del ala larga (`long_leg`), separación entre espaldas del 2L y
entre los extremos de los tramos, pernos y un bloque por ala (`v`, `h`) con filas,
líneas de gramil, distancias longitudinales y la cubreplaca. En L-1 solo se arma el
ala de `one_leg`; en 2L-2 la placa del ala vertical es la placa central y las
horizontales son opcionales (`h_plates`); en L-3 y 2L-3 el ángulo de empalme sale de
`splice_angle`. Las fuerzas N, V_y, V_z, M_y y M_z del miembro se combinan con los
factores de cada combinación (LRFD o ASD) y el motor las reparte entre las alas
(distribución elástica de la sección). Las verificaciones, sus cláusulas y su
validación son las del catálogo `angle_splice.*` de OpenConex; la disposición de
pernos (§J3.4 a §J3.6, gramil fuera del filete, ajuste en la separación y espesor de
rellenos) va en el bloque "Disposición de pernos" (`AngleResults.detailing`).

`tests/test_angle_splice.py` comprueba que la plantilla es el caso de validación de un
proyecto (cuerda inferior 2L6×6×3/8 A36 con 3 in entre espaldas, 2L-1, 28 pernos A325
de 5/8 in, N = 421 kN LRFD): el grupo del ala vertical da 0.635, frente a 0.631 del
modelo de elementos finitos independiente de la memoria del proyecto (34.9 frente a
34.8 kN por perno), que las seis configuraciones se arman y calculan, la interacción
de la placa de L-1, los rellenos del ángulo anidado con tramos de distinto espesor,
el deslizamiento crítico y que un paso menor que el mínimo es un error de la
disposición.

### Modelo CalculiX (`angle_fem.py`)

Hexaedros C3D8I en mallas tensoriales con las mismas líneas para todos los cuerpos
(tamaño d_b/2, mínimo 6 mm; la malla rápida lo multiplica por 1.6), un elemento en el
espesor:

- los dos tramos (un ángulo, o los dos del 2L, a cada lado de la junta), sin redondeo
  del talón, hasta dos alas más allá del empalme; elásticos (C3D8) a más de un cuarto
  de ala de las placas;
- cubreplacas en la cara exterior de las alas, placa central entre las espaldas (los
  rellenos no se mallan) o ángulo de empalme en la esquina interior, del espesor del
  tramo más grueso;
- pernos: un cubo de material con la ley de la Parte 7 y la resistencia disponible de
  un plano de corte (φ R_ult o R_ult/Ω; R_ult = min(F_nv A_b h_f, k d t F_u del ángulo y
  de la placa), con la mitad del aplastamiento de la placa central para cada plano de
  un perno a doble corte), entre el acero que rodea el agujero del ángulo y el que rodea
  el del elemento (`holes.follow`); un resorte rígido a lo largo del perno y otros contra el giro
  relativo de las chapas alrededor de los ejes normales al perno (sin ellos, un ala
  con una sola línea de pernos no converge);
- extremo del tramo A empotrado (cuerpo rígido); extremo del tramo B rígido, con N,
  V_y y V_z en el centroide del miembro y los momentos M_y + V_z L y −M_z − V_y L, que
  dan M_y y M_z en la junta.

Las verificaciones con las demandas del modelo son `angle_splice.fem_v_bolt` y
`angle_splice.fem_h_bolt` (el perno más deformado de cada ala, su fuerza de la ley de
la Parte 7 contra φ R_ult; pasado Δ_max = 0.34 in la demanda crece con Δ/Δ_max),
`angle_splice.fem_element_strain` y `angle_splice.fem_member_strain` (deformación
plástica, 5 %) y `angle_splice.fem_converged`. `tests/test_angle_fem.py` resuelve la
cuerda de la plantilla con la malla rápida: 33.8 kN en el perno más cargado (34.8 kN
en el modelo independiente de la memoria y 34.9 kN en el diseño analítico), la suma de
los cortantes de los pernos de un lado igual a N y ninguna deformación plástica. Con la
malla normal, los esfuerzos de von Mises promedio por elemento son unos 190 MPa en los
ángulos y 217 MPa en las placas (222 y 224 MPa en la memoria).

**Curva fuerza-alargamiento** (`angle_fem.force_elongation`, opcional con el dato
`curve`, un modelo más en la misma corrida): el extremo del tramo B se estira a lo
largo del miembro, sin otras fuerzas, hasta 1.5 P_y·2L/EA + 2.5 Δ_máx, con la cola de
endurecimiento de los pernos de `splice_fem`. La fuerza es la reacción del extremo
empotrado y el alargamiento, la diferencia entre los desplazamientos medios de dos
secciones a un cuarto de ala más allá de las placas. `AngleCurve` da N_u (con la
rotura del primer perno, cuando su deformación llega a Δ_máx = 0.34 in, o la mayor de
la curva), N_u/P_y con P_y = F_y A_g del tramo más débil, y la rigidez inicial K_i
(secante a P_y/3) y K_i·L/EA. El reporte la pone después de las combinaciones
(`curve_blocks`, figura `curva_fuerza_alargamiento.png`). Para el L4×4×3/8 de la
plantilla L-2 con la malla rápida: N_u ≈ 434 kN con la rotura del primer perno, frente
a P_y = 458 kN.

## Empalme de tubos HSS redondos y rectangulares

`hss_splice_project.py` arma el modelo de OpenConex
(`openconex.connections.splice.hss`) con los datos del proyecto: los tubos A y B del
catálogo (HSS o PIPE, con el espesor de diseño; el B puede cambiar de tamaño o de
espesor), su acero (vacío: ASTM A500 Gr. C del perfil), el acero de las placas,
`finished_ends` y el bloque de la configuración: `flange` (R-1, C-1, C-2: b, tamaño y
espesor de las bridas, pernos en el círculo o por línea y paso; C-1 usa las líneas de
`sides`), `groove` (W-1: CJP o PJP con su garganta y la transición), `butt` (P-1) o
`through` (K-1: placa, segunda placa en cruz, filetes, separación y holgura) o `side`
(S-1, solo rectangulares: caras `faces` `both`, `z` o `y`, `gap`, `bolt_type` `through`
o `blind` con los datos del fabricante `blind_*`, y por par `_z`/`_y` espesor, ancho,
filas, líneas, paso, gramil y distancias al extremo del tubo y de la placa). Los
filetes de los tubos a las placas van en `weld`. Las fuerzas N, V_y, V_z, T, M_y y M_z
de la junta se combinan con los factores de cada combinación (LRFD o ASD); todas las
configuraciones toman las seis, con N en tracción y en compresión. Las verificaciones,
sus cláusulas y su validación son las del catálogo `hss_splice.*` de OpenConex (Guía
de Diseño 24 de AISC, 2.ª ed., ejemplos 7.2, 7.3 y 7.4 dentro del 1 %); la disposición
(pernos, espacio para la llave, tamaños mínimos de soldadura, alineación, tamaños de
placa) va en el bloque "Disposición de pernos" (`HSSResults.detailing`).

En S-1 N, M_y y M_z se reparten elásticamente entre las cubreplacas como sección
propia, V_y va a las de ±z, V_z a las de ±y y T como flujo de corte (Bredt); un perno
pasante tiene un plano de corte por cara, un perno ciego la resistencia del fabricante;
los rellenos siguen §J5.2. En columnas sísmicas `hss_splice.seismic_side_bolts` no
cumple: §D2.2 pide pernos pretensados, imposibles con pernos pasantes ajustados o
ciegos.

`tests/test_hss_splice.py` comprueba que las siete plantillas se arman, calculan y
cumplen, que la brida redonda reproduce el número de pernos del ejemplo 7.3 de la guía
(n = 5.58 con P_u = 150 kips), que cada configuración toma las seis fuerzas en
tracción y en compresión, que una brida rectangular rechaza un tubo redondo y al revés,
las caras de C-1, la placa de tope con cambio de sección, la PJP y que un paso menor
que el mínimo es un error de la disposición con su recomendación.

### Modelo CalculiX (`hss_fem.py`)

Para las bridas (R-1, C-1, C-2), la placa de tope (P-1) y las cubreplacas laterales
(S-1); W-1 y K-1 son solo analíticos (`FEM_CONFIGURATIONS`). Una sola malla de hexaedros (polar en los tubos
redondos) con líneas en las paredes, los bordes de las placas y los agujeros, de modo
que el extremo de cada tubo y su placa comparten coordenadas; un C3D8I en el espesor de
la pared y de la placa; tamaño h = 0.08 del tubo mayor entre 6 y 25 mm (≥ d/2),
× 1.6 con la malla rápida. Los tubos son plásticos hasta 0.25 del tubo de la junta y
elásticos más lejos, con un largo de un tubo a cada lado. Soldaduras: resortes de
20·E·h entre los nudos del tubo y de la placa, en estaciones a lo largo del perímetro.
Pernos: SPRING2 entre el acero que rodea los dos agujeros (`holes.follow`), axial E A_b/agarre y al
corte con la rigidez de la Parte 7 (`bolt_stiffness`); ajustados sin pretensión
(`build_model(pretension=True)` agrega la pretensión de la Tabla J3.1 en un primer paso,
para la curva). Contacto nudo a superficie entre las bridas (E/20 por mm, σ∞ 0.02 MPa).
Extremo del tubo A empotrado y el del B rígido con N, V, T, M_y + V_z L y −M_z − V_y L.

Verificaciones: `hss_splice.fem_bolt_tension` (perno más traccionado con su cortante,
F'nt de §J3.7, con la palanca elástica del modelo; gobierna, `PRYING_GOVERNS`, por
decisión de diseño: es conservadora frente a Thornton e Igarashi de la guía, calibradas
con ensayos a rotura), `fem_bolt_shear`, `fem_weld_a` y `fem_weld_b` (§J2.4 con la recta de mejor
ajuste por cara de las fuerzas de las estaciones, `weld_forces`; el pico de una estación
va al reporte), `fem_tube_strain` y `fem_plate_strain` (5 %) y `fem_converged`.

S-1 (`_side_model`): los tubos a la separación `gap`, cada cubreplaca una malla propia
(un C3D8I en el espesor) con el relleno unido a ella; líneas de malla en los bordes de
los agujeros. Cada perno y cara es un conector SPRING2 entre el acero que
rodea el agujero de la cubreplaca y el que rodea el de la pared (`holes.follow`), a lo largo del perno (eje y o z, E A_b/agarre
con agarre = placa + relleno + pared) y dos al corte con la ley de la Parte 7 y
R_ult = min(un plano de corte o el del fabricante, 2.4 d t F_u de la placa o la pared);
un perno pasante son dos conectores. Contacto nudo a superficie entre cada cubreplaca
(cara interior) y las paredes; con `finished_ends` y `gap` 0 también entre los extremos
de los tubos. Verificaciones: `fem_bolt_shear` contra la resistencia de un plano de corte
(o la del fabricante, `_side_bolt_shear` de OpenConex), `fem_bolt_tension` (solo pernos
pasantes), deformaciones y convergencia. Con la plantilla (HSS8×8×1/2, 4 caras, malla
rápida, unos 55 s por combinación): a tracción pura de 500 kN cada conector toma 21.1 kN
de media (analítico N/24 = 20.8 kN); con M_y = 60 kN·m los pernos de ±z llevan 33 kN
(analítico 38 kN) y los de ±y 21.5 kN (analítico 13.4 kN): el modelo reparte más en las
cubreplacas de ±y; con la regla del mayor, gobierna el mayor por verificación.

`tests/test_hss_fem.py` arma las cuatro configuraciones (volúmenes positivos, caras y
perímetro de la soldadura), escribe el archivo con y sin pretensión, comprueba el
ajuste de la soldadura y resuelve el ejemplo 7.4 de la guía con brida de 1 in y la
malla rápida: unos 128 kN por perno (91 kN sin palanca), sin deformación plástica. Con
las plantillas (LRFD-2) el modelo converge en 6 a 22 s; la soldadura FEM queda entre
0.57 y 0.99 (analítico 0.47 a 0.78). La tracción FEM de los pernos con las bridas de
los ejemplos (5/8 a 3/4 in) daba 1.10 a 1.23 de φR_n (analítico, con la palanca de la
guía, 0.62 a 0.94); por eso las plantillas usan bridas de 1 in (C-1, C-2) y 1 1/4 in
(R-1): 0.68, 0.81 y 0.93.

### Curva momento-giro (`hss_fem.moment_rotation`)

Vigas siempre; columnas con el dato `curve`; solo R-1, C-1, C-2, P-1 y S-1. El mismo modelo
sin cargas: el nudo de giro del extremo B gira alrededor de y hasta 1.5 M_p L/EI + 0.03
rad (incrementos de 0.05 hasta 2e-4), con cada incremento impreso. El momento es la
reacción en el extremo fijo y el giro, el del extremo B (incluye la flexión elástica de
los tubos en el largo L del modelo). `HSSCurve` da M_u (rotura del primer perno, cuando
su tracción llega a F_nt A_b, marcada y no modelada; o el máximo), M_p = F_y Z_y del tubo
más débil (`kernel.hss_section.tube_section`), K_i secante a M_p/3 y K_i·L/EI. Plantillas
(malla normal): C-1 HSS8×4×3/8 M_u/M_p 0.55 (M_max 1.16 M_p), K_i·L/EI 0.73; C-2 0.84 y
0.84; R-1 0.99 y 0.81; P-1 sin pernos, M_max 1.22 M_p, 1.38. `tests/test_hss_fem.py`
resuelve la viga de la plantilla C-1 con la malla rápida. En S-1 los pernos trabajan a
corte (`HSSCurve.shear`): la rotura se marca cuando el cortante del perno más cargado
llega a F_nv A_b (o la resistencia nominal del fabricante); la plantilla (malla rápida,
unos 3 min) llega a M_u/M_p 0.88 con K_i·L/EI 0.51.

### AISC 341-22 (`hss_seismic.py`)

Solo columnas (`seismic.system` SFRS o SMF). Requisitos confirmados con el texto de
AISC 341-22 (2026-12-07); la norma no menciona tubos en §D2.5 ni §E3.6g. R_y de la
Tabla A3.2 (A500 Gr. B 1.4, Gr. C 1.3, A1085 1.25, A53 1.6; `brace_seismic.HSS`) si el
dato es 0. Combinaciones de capacidad (analíticas, sin CalculiX), divididas por α_s:
`D2.5b` en los empalmes soldados con tracción neta en las combinaciones sísmicas (las
amplificadas si existen; sin combinaciones sísmicas se agrega): N = 0.5 R_y F_y A del
tubo menor, cada pared tomada como un ala de §D2.5b(b)(2) (adaptación del programa,
indicada como tal en la ayuda y el reporte; aprobada por Marcel 2026-12-07); `D2.5c` con V_z = M_pc,y/H y
V_y = M_pc,z/H (M_pc = F_y Z del tubo menor en ese eje); en SMF con bridas, `E3.6g`
(g.5) con M_y = R_y F_y Z_y del tubo menor y V_z = ΣM_pc/H_c, H_c la altura libre (o H
si falta). Requisitos (bloque "AISC 341-22"): `hss_splice.seismic_location` (§D2.5a,
4 ft o media altura libre bajo 8 ft; con CJP basta el alto de la columna),
`hss_splice.seismic_pjp_tension` (§D2.5b(b)(1), PJP de W-1 con 200 % de la demanda de
las combinaciones sísmicas; no se aplica con la excepción de §E3.6g.2) y
`hss_splice.seismic_smf_cjp` (§E3.6g.1 CJP, o §E3.6g.2 PJP con F_y ≤ 60 ksi, pared
más gruesa ≥ 1.05 la delgada y garganta ≥ 0.85 t; la placa de tope y la placa pasante
no cumplen). `tests/test_hss_seismic.py`.

## Columna apoyada sobre una viga

`column_on_beam_project.py` arma el modelo de OpenConex
(`openconex.connections.column_on_beam.support`) con los datos del proyecto: la
columna del catálogo (W, HSS o PIPE; acero vacío: A992 en W y A500 Gr. C en HSS) y su
orientación (`along`: el peralte d a lo largo de la viga), la viga W con sus
restricciones (`beam_side`: distancia al extremo, alas arriostradas o largo no
arriostrado l y giro del ala cargada para §J10.4, distancia entre restricciones a
torsión y posición), la excentricidad, el extremo cepillado y los bloques `plate`,
`bolts` (filas a lo largo de la viga con su paso y pernos por fila con su gramil; con
deslizamiento crítico, la pretensión de la Tabla J3.1 y superficie clase A), `weld`
(filete o CJP) y `stiffeners` (siempre en A-2, opcionales en A-3 y A-4). Las fuerzas
N, V_x, V_y, M_x, M_y y T de la columna en la placa (ejes de la viga) y el momento de
la viga M_b (C_r de §J10.4) se combinan con los factores de cada combinación (LRFD o
ASD). En A-4 la columna inferior toma las mismas fuerzas o, con `lower_forces`, las
suyas (N_i a T_i). Las verificaciones, sus cláusulas y su validación son las del
catálogo `column_on_beam.*` de OpenConex (las de la columna inferior,
`column_on_beam.lower.*`, llevan el prefijo "Columna inferior" en el reporte); la
disposición (pernos en la placa y en el ala, agujeros fuera del filete del alma,
columna sobre el ala, proporciones de los atiezadores) va en el bloque "Disposición de
pernos" (`ColumnOnBeamResults.detailing`). El veredicto de cada combinación es el peor
de todas sus verificaciones, la torsión de la viga incluida, analíticas y del modelo
CalculiX juntas (`verdict.CheckSet`).

### Modelo CalculiX (`cb_fem.py`)

Columnas W y HSS rectangulares, cuadradas o redondas. Una sola grilla de líneas (x a lo largo de la viga, y a lo ancho, z
hacia arriba) para la viga, los atiezadores, las placas y las columnas, de modo que las
caras atadas y en contacto compartan coordenadas; los agujeros y los atiezadores se
ajustan a las caras de la columna, la placa y la viga cuando caen a menos de 0.1 h.
Viga C3D8I a 1.5 d de cada lado (elástica C3D8 más allá de medio alto de la placa),
extremos empotrados (cuerpo rígido); atiezadores con nudos compartidos; placa en
contacto nudo a superficie con el ala (penalti E/20 por mm, σ∞ 0.02 MPa, sin fricción);
pernos: el acero que rodea cada agujero (`holes.follow`) unido por un resorte axial
E A_b/agarre y dos al corte con `bolt_stiffness(design_strength(r_ult))`; columna de
1.5 veces su mayor dimensión (elástica pasado un ancho), soldadura con resortes
20 E h entre los nudos de su extremo y los de la placa, agrupados en estaciones del
contorno. Carga: la cabeza de la columna es un cuerpo rígido con F = (V_x, V_y, ±N) y
M_extremo = M − (0, 0, H) × F, para que en la placa queden M_x y M_y (en A-4 la columna
inferior se refleja en z: F_z = −N y M_x, M_y cambian de signo).

Una columna redonda (HSS o PIPE) tiene malla polar propia (`_ring`: un C3D8I en el
espesor, `ROUND_DIVISIONS` = 32 o más alrededor) que no coincide con la grilla. Cada nudo
de su extremo se ata con los mismos resortes a un nudo guía, que `*EQUATION` mantiene en
la cara de la placa, del ala o del tubo con las funciones de forma bilineales del
elemento donde cae (`CBFemModel.guides`). Inclinada, su huella es la elipse de
`model.footprint_matrix` (el diseño analítico conserva el círculo). La fuerza por unidad
de largo de la soldadura se ajusta por mínimos cuadrados con 1, cos θ, sen θ, cos 2θ y
sen 2θ (`_fit_ring`) y se verifica la estación más cargada; una huella que se sale de la
cara es un error. Con la plantilla A-1, HSS8.625X0.375, N = 210 kN y M_y = 42 kN·m, el
perno más cargado da 161.5 kN (116 kN analítico, con otra palanca) y la soldadura
2141 N/mm; con elementos de 10 mm, 161.8 kN y 2144 N/mm. Un HSS8X8X3/8 da 152.7 kN.
El ejemplo CV-8 (`examples/columna_sobre_viga.ocnx`) resuelve ese caso con pernos de
1 in y filete de 7/16 in: perno 0.87 y soldadura 0.87 en el FEM (0.84 y 0.87 con
elementos de 11 mm). Un perno más grueso es más rígido y toma más tracción (204 kN).

Verificaciones con las demandas del modelo (ids `column_on_beam.fem_*`, las de la
columna inferior `column_on_beam.lower.fem_*`): `fem_bolt_tension` (tracción del
perno más cargado con palanca y su cortante, F'_nt A_b de §J3.7), `fem_bolt_shear`,
`fem_column_weld` (resistencia direccional de §J2.4 con la fuerza normal y cortante
por unidad de largo: recta de mínimos cuadrados de las estaciones de cada elemento de
la sección, un ala con sus dos caras, el alma o una pared; compresión incluida salvo
con el extremo cepillado), `fem_beam_strain`, `fem_column_strain`, `fem_plate_strain`,
`fem_stiffener_strain` (PEEQ media del elemento, límite de los ajustes) y
`fem_converged`.

Curva momento-giro (`cb_fem.moment_rotation`, opcional con `curve` y `curve_axes`
"y", "x" o "xy"): la cabeza de la columna gira alrededor del eje (cuerpo rígido con el
nudo de referencia libre: momento puro) hasta 1.5 M_p H/EI + 0.03 rad. `CBCurve` da
M_u (rotura del primer perno a F_nt A_b, marcada), M_p = F_y Z de la columna (de sus
rectángulos), K_i secante a M_p/3 sin el giro elástico de la columna, y
K_i L/EI.

### Columna inclinada

`tilt_x` y `tilt_y` (grados, la convención de la placa base: ángulo con la vertical en
las elevaciones x-z e y-z; hasta 30° por eje, no en A-4). `build` devuelve
`TiltedColumnOnBeam`: la columna del motor es su huella en la placa (d y b_f
estirados por `model.footprint_matrix`), `true_column` la sección real, y el filete
del motor el equivalente de la garganta de la unión en T oblicua (ψ = ángulo diedro
agudo de `model.wall_dihedrals`; t_e = w [cos(ψ/2) + sin(ψ/2)]/2 en una W, w
min[cos(ψ/2), sin(ψ/2)] en un HSS; w_eq = √2 t_e, con los pasos en la traza de
`column_weld`). Las fuerzas de las cargas están en ejes de la columna
(`model.column_axes`) y `beam_axes` las proyecta a los de la viga en la placa. En
`cb_fem` la columna es el prisma de la huella cizallado por (tan tilt_x, tan tilt_y),
la carga va en la cabeza con el brazo inclinado y `fem_column_weld` usa el filete real
con ψ (`checks.fillet_weld_line`).

`tests/test_column_on_beam.py` comprueba que las cuatro plantillas se arman, calculan
y cumplen, que los datos llegan al motor (orientación, excentricidad, extremo
cepillado, deslizamiento crítico con su pretensión, restricciones de la viga), que M_b
mayor que M_y reduce C_r a la mitad en §J10.4, que la columna inferior usa sus fuerzas
solo con `lower_forces`, que la torsión sin restricciones declaradas no cumple y cuenta
en el veredicto, los mensajes de datos inválidos y que un gramil menor que el filete
del alma es un error de la disposición con su recomendación. `tests/test_cb_fem.py`
comprueba la malla de las cuatro plantillas (soldadura alrededor de todo el contorno,
agujeros con nudos, superficies de contacto), las cargas en el extremo de la columna,
y (con `ccx`) que la plantilla A-1 converge con la fuerza total de la soldadura igual a
la carga y el perno más cargado cerca del analítico, y la curva momento-giro. La columna
redonda: nudos guía sobre su cara con pesos que suman 1, contorno soldado, elipse de la
inclinada, huella fuera del ala, ajuste armónico, M_p y EI de las tablas y (con `ccx`)
equilibrio en A-1, A-3 y con viga HSS. La columna inclinada: `tests/test_cb_fem.py` (cizallado, carga proyectada y equilibrio
de la soldadura) y `tests/test_column_on_beam.py` (huella, filete oblicuo, límites).

## Arriostres en la placa base

Módulo `openfemconex.brace` (analítico): hasta cuatro arriostres, uno por
cara de la columna, llegan a la base por cartelas soldadas a la placa base y, en las
caras ±x de una columna I, al ala. Solo AISC 360-22 y Manual 16.ª ed. La ayuda
integrada (tema *Arriostres en la placa base*) explica la geometría, el reparto de
fuerzas y cada estado límite con esquemas (`tools/render_brace_help.py`). Se editan en
Geometría › Arriostres (`gui/brace_panel.py`, F1 por campo al tema 09); la vista 3D y
las figuras del reporte dibujan la cartela y el extremo del arriostre a partir de
`BasePlateModel.gussets` (`brace.gusset_plate`, `scenes._braces`). Sus verificaciones
van en `ComboReport.braces` y, con las del FEM, forman `ComboReport.decisive`, que
decide el estado de la conexión en la interfaz, el reporte y la línea de comandos.

| Componente | Verificación |
|---|---|
| Fuerzas en la cartela | Método de fuerzas uniformes (Manual Parte 13): centroides ideales que minimizan la excentricidad (Ec. 13-26 a 13-29) y pares por la geometría real (Ec. 13-22, 13-24); solo a la placa: caso especial 3 con e_c |
| Fuerzas en la placa base | La fuerza del arriostre en el punto de trabajo se suma a la columna en cada combinación (`openconex_bridge.column_forces`) para el camino de la DG1 y para las fuerzas totales del FEM (`Loads`, con `Loads.gusset_forces` por cartela) |
| Modelo CalculiX | Cada cartela es un sólido C3D8I de dos capas (`mesh._gussets`, malla de cuadriláteros de Gmsh del contorno) pegado con `*TIE` a la cara superior de la placa y a la cara del ala de la columna desde el recorte; la fuerza del arriostre se reparte por área tributaria en los nodos de la zona de la unión, a lo largo del eje, y la cabeza de la columna recibe el resto (`inp.column_loads`) |
| FEM de la cartela | Deformación plástica (mismo límite que la placa) y soldaduras a la placa y a la columna con las tensiones del borde integradas en el espesor, por tramos (`results.gusset_weld_forces`, `fillet_weld_line`) |
| Arriostre | Fluencia (D2), rotura con U de la tabla D3.1 (caso 5 HSS ranurado; casos 2 y 8 ángulos), filetes del HSS (J2.2b, J2.4), cortante de la pared del HSS y de la cartela (J4.2), grupo de pernos perno a perno (J3.7, J3.11), bloque de corte de los ángulos (J4.3) |
| Cartela | Whitmore a fluencia y rotura (J4.1), pandeo con K·(L1+L2+L3)/3, o K·L1 en SCBF si es mayor (J4.4), bloque de corte (J4.3), bordes soldados con la Ec. 9-1 del Manual |
| Soldaduras de la cartela | Pico o 1.25 × promedio (Manual Parte 13) con k_ds (J2.4); tamaño y largo mínimos (J2.2b) |
| Columna | Fluencia y aplastamiento local del alma bajo H_c, al extremo del miembro (J10.2, J10.3) |
| Detalles (propio) | Unión dentro de la cartela, holgura de 10 mm del arriostre a la placa y a la columna, separación y bordes de pernos (J3.4 a J3.6), borde soldado dentro de la placa base (e_c + L_p ≤ borde − filete) y holgura de las arandelas de los anclajes al plano de la cartela (d_arandela/2 + t_g/2 + filete). Con un perfil W, altura libre sobre cada anclaje bajo el arriostre o sus piezas ≥ 3 d_a + 10 mm (`brace_anchor_clearance`) |
| Arriostre W (`kind` `w_web` o `w_flanges`) | Mismo motor y datos `w_*` que en el nudo viga-columna (`bracing_w.py`, `openconex.connections.bracing.wbrace`): alma y alas del arriostre, T, ángulos y placas, y sus grupos en la cartela. El modelo CalculiX de la placa base no incluye esas piezas; tienen el suyo (fila siguiente) |
| Modelo CalculiX del arriostre W (`brace_w_fem.py`) | Aparte del de la placa base: cartela con sus bordes soldados fijos y extremo del W de `ar_w_mesh.build_w`, resuelto con `ar_fem` (`write_joint`, `read_joint`, `fem_checks`). Curvatura inicial de 1/200 del largo sin apoyo. Una solución por arriostre, método y fuerza, que comparten las combinaciones; en las de capacidad, arriostre con R_y F_y y R_t F_u. Verificaciones `brace.<cara>.fem_*` entre las del FEM; una falla de CalculiX da `fem_converged` y no cumple. Curvas fuerza-desplazamiento con `ar_curves.ARCurve` (clave `brace_curves`), fuera del veredicto. Pruebas en `tests/test_brace_w_fem.py` |
| Sísmico (AISC 341-22, `brace_seismic.py`) | Bloque `brace_system` (OCBF o SCBF) y `length`, `k` por arriostre. R_y, R_t de la tabla A3.2 (HSS propios; perfiles y placas de OpenConex); T_exp = R_y F_y A_g, F_ne del capítulo E con R_y F_y, C_exp = min(R_y F_y A_g, F_ne A_g/0.877) en SCBF y min(R_y F_y A_g, F_ne A_g) en OCBF, poscrítica 0.3 C_exp, todo entre α_s. SCBF: cada combinación sísmica (las Ω0 si existen) se reemplaza por los análisis F2.3(a) y (b) (`capacity_combinations`, sufijos ` SCBF-a`/` SCBF-b`), con el signo de la parte E de la fuerza del arriostre; OCBF: en las combinaciones Ω0 la fuerza se limita a T_exp/α_s y C_exp/α_s (exige Ω0). Relación ancho a espesor del arriostre con la tabla D1.1a (`ductility` y, en un W, `web_ductility`): moderada en OCBF (F1.5a), alta en SCBF (F2.5a). En esas combinaciones no se revisan la fluencia ni la rotura del arriostre (F2.6c.1), sus demás estados límite usan R_y F_y y R_t F_u (A3.2) y, en SCBF, se revisan KL/r ≤ 200, A_e ≥ A_g, la zona libre lineal 2t (línea perpendicular al eje por el extremo más lejano de los bordes soldados) y los filetes de la cartela para 0.6 R_y F_y t_g/α_s (F2.6c.4). La placa base y el FEM reciben las fuerzas de capacidad (D2.6) |
| Anclajes en sismo | En combinaciones sísmicas, con arriostres sísmicos o `base_plate.seismic`, el concreto en tracción (arrancamiento, extracción, desprendimiento lateral) por 0.75 (ACI 318-19 17.10.5.4, `checks._seismic_concrete`) |

Las pruebas (`tests/test_brace.py`) comprueban el equilibrio del método de fuerzas
uniformes (fuerzas y momentos respecto del punto de trabajo), que la geometría ideal
no deja pares, el caso de cartela solo a la placa, el ancho de Whitmore, los
factores U del caso 5 contra sus fórmulas, la suma de fuerzas en la placa base del
ejemplo `examples/placa_base_arriostres.ocnx`, los factores de combinación, la
cartela fuera de la placa, el anclaje bajo la cartela y la geometría 3D de la cartela.
`tests/test_brace_seismic.py` comprueba las resistencias esperadas contra cálculo a
mano, las combinaciones SCBF (a) y (b) y sus fuerzas, el límite OCBF, la zona libre
2t, la soldadura de F2.6c.4, el factor 0.75 de los anclajes y el ejemplo
`examples/placa_base_arriostres_scbf.ocnx`.
`tests/test_brace_gui.py` prueba la página de la interfaz (carga del ejemplo por cara,
agregar y quitar un arriostre, cambio de tipo, sistema sísmico y F1).

El extremo del arriostre y la cartela (`Brace`, `Gusset`, sección de Whitmore, pernos,
soldaduras, refuerzo) son los del motor de OpenConex
(`openconex.connections.bracing.brace`), compartidos con la unión viga-columna;
`openfemconex.brace` agrega lo propio de la placa base: el reparto a la placa y a la columna,
los bordes soldados y las holguras a los anclajes. Al pasar al motor cambiaron dos
resultados de los arriostres de ángulos, que antes eran conservadores: los ángulos de alas
desiguales usan x̄ e I del ala mayor, y el bloque de corte con dos líneas de pernos cuenta el
plano de tracción desde la primera línea (`tests/test_brace.py`).

## Arriostres en la unión viga-columna

Módulo `openfemconex.bracing_project` sobre `openconex.connections.bracing.corner`
(`check_bracing` y `detailing_checks`). El catálogo de estados límite, las fórmulas y la
validación están en la documentación técnica de OpenConex (*Verificaciones* y *Validación*);
la ayuda integrada (tema *Arriostres en la unión viga-columna*) los explica al usuario.

| Tema | Cómo se hace |
|---|---|
| Fuerzas en los bordes | Método de fuerzas uniformes con los centroides reales (`ufm.py`) y los casos especiales 1 (`work_x`, `work_y`, `eta`), 2 (`transfer`) y 3 (`to_column` en falso); el reporte da una tabla en cada combinación |
| Combinaciones | `check` toma los resultados con combinación; los que no dependen de la carga (filetes mínimos, separaciones, bordes, holguras) van una vez en el bloque «Disposición de pernos» (`layout`) y cuentan en el veredicto |
| Cartela empernada a la viga (`to_beam`: `angles`) | `GussetAngles`: ángulos dobles sobre el ala de la viga (`beam_angles`, con `beam_rows`, `beam_start` y `beam_gap` en cada cartela) y los pernos de `bolts`. H_b es el cortante; V_b y M_b dan una fuerza normal equivalente N ± n·|M|·y_máx/Σy². Efecto palanca en los ángulos y en el ala de la viga; resultados `bracing.<rol>.beam.double_angle.*`, `gusset_beam_*` y `beam_flange_*` |
| Arriostre de perfil W (`kind`: `w_web`, `w_flanges`) | `bracing_w.read_end` arma el `WEnd` de OpenConex (`wbrace.py`) con las claves `w_*` del arriostre: T o dos ángulos por lado del alma (`w_part`), o cuatro ángulos en las alas con placas opcionales en el alma (`w_plates`); `w_joint` los emperna o suelda al arriostre. Las verificaciones son `bracing.<upper, lower>.web_part_*` y `claw_*`. `w_weld_end` agrega el filete transversal (`PartWeld.end`), y las claves `plate_*` son las placas en las alas cuando `bracing_w.reinforced`. AISC 341-22: OCBF y SCBF, comprobado a mano en OpenConex. Modelo CalculiX en `ar_w_mesh.build_w`: extremo del W, placas de refuerzo y piezas (`web_part`, `claw`); los pernos de las alas son inclinados (`Bolt.frame`: su bloque trabaja en ejes propios y su resorte axial une dos nodos auxiliares proyectados) y el contacto con el ala usa la normal inclinada. Rellenos rígidos; sin agujeros ni filete transversal. Verificaciones `fem_web_part_gusset_bolt`, `fem_web_part_brace_bolt`, `fem_claw_gusset_bolt`, `fem_claw_brace_bolt`, `fem_web_part_weld`, `fem_claw_weld`, `fem_web_part_strain` y `fem_claw_strain` |
| HSS empernado (`kind`: `hss_bolted`) | `LapPlate`: placa soldada en la ranura (`lap_thickness`, `lap_width`, `lap_free`) y empernada a un lado de la cartela. A compresión, excentricidad (t_p + t_g)/2 repartida entre la placa y la cartela por b·t³, K = 1.2 y §H1.1 (`lap_eccentric`, `gusset_eccentric`), según la nota técnica TN003 del Australian Steel Institute |
| Placa simple | Convencional con `a` ≤ 3 1/2 in y una línea de pernos; si no, extendida (`_link`) |
| Alma de la columna | e_c = 0; líneas de fluencia del alma salvo con `web_backed`; con `cjp`, placas de conexión entre las alas |
| Columna HSS (`support`: `hss`) | `bracing_hss.py` sobre `openconex.connections.bracing.hss_corner` y `hss_wall`: cartela soldada a la cara o pasante (`through` en cada cartela), viga con placa simple, en la cara o pasante (`beam_link.through`), `column_turned`, `column_end_distance` (Ec. K1-7) y la carga `Mc`. Pared por la Guía de Diseño 24, Tabla 8-2 (`column_wall_*`); `bracing.column_wall_group`, un solo mecanismo con las placas que actúan juntas, y `bracing.column_web_shear`, las paredes laterales, son criterios del programa. Sin ángulos en la viga y sin SCBF |
| FEM de la columna HSS | `ar_mesh._build_hss_column`: tubo de esquinas rectas con dos capas en la pared y ranuras donde lo cruza una placa pasante (`_tongue`), unida solo por los filetes de las dos caras (`<rol>.column_back`, `beam.link_back`). `bracing.<rol>.fem_indentation`: desplazamiento de la pared junto a cada placa ≤ 3 % de B (IIW, CIDECT). Los filetes a lo largo del tubo llevan un reparto plástico (`ar_fem._plastic_line`). `Mc` va en los dos extremos de la columna. ASD: 1.5 veces las cargas contra las resistencias LRFD. Con `column_end_distance` corta, el tubo termina abierto (`ARModel.free_top`) y se fija abajo. En un HSS8X8X1/4 la fuerza a 3 % de B es 0.76 a 0.89 veces la del mecanismo de la Guía 24 con la malla normal (13 a 15 % más con la rápida) |
| Alcance del FEM | Todas las configuraciones al ala o al alma de una columna W, y las de la columna HSS: cartelas con placas, ángulos, filetes o sin unión a la columna; soldadas o empernadas a la viga; HSS soldado o empernado, ángulos o perfil W; viga con placa, ángulos o alas CJP; ala o alma de la columna |
| Viga CJP | Alas unidas con resortes rígidos (grupo `beam.cjp`, sin verificar); alma con agujeros de acceso y ½ in de separación (`wm_fem._hole`, `WEB_GAP`); en el alma de la columna, placas de conexión soldadas a las alas de la columna (`beam.plate`) |
| Alma de la columna | Dos capas de sólidos; con `web_backed`, u_x = 0 en su plano medio (`ARModel.web_fixed`). El giro y el desplazamiento de la columna en las curvas se miden en sus alas, sin la flexión del alma |
| Malla (`ar_mesh.build_model`) | Sólidos C3D8I por pieza (columna, viga, cartela, placa o ángulos, extremo del arriostre), 12 mm (20 mm en rápida). Los pernos y filetes no exigen nodos comunes: cada punto se amarra a nodos auxiliares por `*EQUATION` con pesos que reproducen un campo lineal |
| Pernos | Resorte de corte de 200 mm de cota numérica con la ley de la Parte 7 por φR_n (corte o aplastamiento) en cada plano; resorte axial solo a tracción en el ala de la columna y en la de la viga. Sin holgura ni fricción. Las piezas y las cartelas tienen sus agujeros reales (`ar_mesh.holed` arma el modelo dos veces: la primera, para saber dónde van) y el perno sigue el movimiento medio del acero bajo su cabeza |
| Filetes | Resortes rígidos por estación; recta de mínimos cuadrados a lo largo de cada filete de la viga y de la placa, media en la ranura del HSS; resistencia direccional (§J2.4) |
| Apoyos y cargas | Columna articulada en sus extremos; V y N de la viga con el momento equivalente para que pasen por la cara de la columna; arriostre cargado en su extremo, libre de moverse a un lado y sin giro fuera del plano; NLGEOM. Vc queda solo en el analítico |
| Imperfección | Curvatura inicial de la cartela: máx(L_Thornton/200, 2 mm), hacia el lado desfavorable (con un HSS empernado, el de su placa) (EN 1993-1-5, Anexo C) |
| Verificaciones FEM | `bracing.<upper, lower, beam_column>.fem_*`: `brace_bolt`, `link_bolt`, `support_bolt` (Δ/Δ_máx de 0.34 in), `support_bolt_tension` (tracción con corte, §J3.8), `beam_link_bolt`, `beam_support_bolt` y `beam_support_bolt_tension` (cartela y ala de la viga), `lap_strain`, `brace_weld`, `link_weld`, `beam_weld`, `column_weld`, `plate_weld`, `gusset_strain`, `link_strain`, `brace_strain` (5 %); `bracing.fem_beam_strain`, `fem_column_strain` y `fem_converged` (parte de la carga alcanzada) |
| Curvas (`ar_curves.py`) | Desplazamiento impuesto en el arriostre (±16 mm) y giro en la viga (0.04 rad), resistencias nominales; fin en el primer perno, filete o máximo. No cuentan en el veredicto, salvo el giro de un SCBF |
| Sísmico (AISC 341-22, `seismic_frame`) | `combinations` cambia las combinaciones con Ω0 (en SCBF, las sísmicas si no hay) por las de capacidad (`_capacity`): en SCBF, `SCBF-a` y `SCBF-b` (§F2.3); en OCBF, la fuerza limitada a la esperada (§F1.6a). `requirements` va en el bloque «AISC 341-22» (`SEISMIC_COMBO`): `ductility`, `slenderness`, `net_area`, `reinforcement_*`, `hinge_clearance`, `beam_weld_ductility`, `column_weld_ductility`, `rotation_gap` |
| Giro de 0.025 rad (§F2.6b(a)) | SCBF sin alas CJP: `ar_curves.ROTATION_KEYS` (momento-giro en los dos sentidos) se resuelven siempre y dan `bracing.beam_column.fem_rotation` y `fem_rotation_negative`, que cuentan en el veredicto. El giro disponible (`ARCurve.rotation`) acaba en el primer perno a 0.34 in, el primer filete de placa en su resistencia nominal, 5 % de deformación plástica en una pieza que no sea la viga o una caída de 20 % del momento; la viga lleva R_y F_y (`ar_fem.expected_beam`), porque con dos cartelas puede formar una rótula junto a ellas; los filetes de las cartelas no cuentan porque §F2.6c.4 (`*_weld_ductility`) los hace más resistentes que la cartela (criterio del programa). Sin las curvas, el reporte dice que falta esa comprobación |
| FEM con fuerzas de capacidad | El arriostre lleva R_y F_y y R_t F_u (`ar_fem.expected_joint`); con el acero nominal no podría tomar la fuerza. Las placas de refuerzo (barras en un HSS redondo, con el hueco bajo sus bordes relleno y la misma área) comparten los nodos del arriostre y sus filetes se verifican solo con fórmulas. El momento de §F2.6b(b) y (c) con alas CJP tampoco está en el modelo |
| Sin cubrir | Fuerza adicional por la deformación del pórtico (en SCBF la prueban las curvas de giro), viga y columna como miembros de AISC 341 y contraste con ejemplos publicados del giro de 0.025 rad (el resto de la parte sísmica se comparó en OpenConex con el Seismic Design Manual, 3.ª ed., 5.2.4, 5.3.7, 5.3.9 y 5.3.10, y la DG29, 6.1a); el reporte da el alcance |

Pruebas: `tests/test_bracing.py` (plantillas, reparto de fuerzas a mano, equilibrio, casos
especiales, datos no válidos, disposición, sismo, reporte y ejemplo), `tests/test_bracing_hss.py` y `tests/test_ar_hss_fem.py` (columna HSS y su modelo), `tests/test_ar_fem.py` (malla, amarres, imperfección, equilibrio
del modelo, pandeo de una cartela delgada y curvas; los casos con `ccx` llevan la marca `ccx`) y
`tests/test_bracing_gui.py`.

## Arriostres en chevrón

Módulo `openfemconex.chevron_project` sobre `openconex.connections.bracing.chevron`
(`check_chevron` y `chevron_detailing`). El catálogo de estados límite, las fórmulas y la
validación están en la documentación técnica de OpenConex; la ayuda integrada (tema *Arriostres
en chevrón*) los explica al usuario.

| Tema | Cómo se hace |
|---|---|
| Fuerzas en la cartela | `edge_forces` (borde en la viga: N, V, M) y `middle_forces` (sección vertical entre los arriostres); el reporte da una tabla en cada combinación |
| Reparto del momento (`method`) | `uniform`: N/2 ± 2M/L en cada mitad (Manual, Parte 13); `concentrated`: M/(L − z) en dos zonas de largo z (Sabelli y Saxey, 2021). `zone` vacío: el motor elige z; con atiezadores, z = 2 veces `inset` |
| Viga | `beam_forces` arma los diagramas de cortante y momento con las fuerzas repartidas de las cartelas; con `span`, §G2, §F2, §F3, §E3, §E4 y §H1 a cada lado de la unión. Sin N en los casos, la fuerza horizontal se reparte por mitades (interpretación del programa) |
| Combinaciones | `check` toma los resultados con combinación; los que no dependen de la carga van una vez en el bloque «Disposición de pernos» (`layout`) y cuentan en el veredicto |
| Cartela empernada a la viga | Los mismos `GussetAngles` de los arriostres en la unión viga-columna; el largo del efecto chevrón es el de los ángulos. Solo con esfuerzo uniforme |
| Identificadores | `bracing.<upper, lower>.<right, left>.*` (arriostre y su extremo), `bracing.<upper, lower>.*` (cartela y su unión) y `bracing.beam_*` (viga) |
| Modelo CalculiX | `ch_mesh.build_model` reutiliza los arriostres, filetes, pernos, contactos y curvatura de `ar_mesh`; `ch_fem` carga los arriostres en su extremo y pone en los cortes de la viga los momentos de la estática (`end_moments`). Verificaciones `bracing.*.fem_*` de `ar_fem.fem_checks`. El filete a la viga se verifica con el ajuste lineal de la fuerza en el borde. Los ángulos a la viga son los de la unión viga-columna (`_build_beam_angles`). Los atiezadores (`stiffener_pairs`, `_build_stiffeners`) van unidos con filetes al alma y al ala de su cartela, que toman toda la fuerza (conservador en compresión). Con arriostres de ángulo, M difiere del analítico por la excentricidad entre la línea de pernos y el centroide |
| Arriostres de perfil W | Los de la unión viga-columna: `bracing_w.read_end`, `ar_scene.w_parts` y `ar_w_mesh.build_w` valen igual aquí, con `p.role` = `<cartela>.<lado>`. En diseño sísmico el motor agrega `web_ductility` y rechaza las piezas en parte empernadas y en parte soldadas al arriostre (AISC 341-22 §D2.2(b)) |
| Curvas | `ch_curves`: por cartela, un arriostre tirado y el otro empujado con desplazamiento impuesto; dos corridas si los arriostres son distintos (`run_keys`). Resistencias nominales; no entran en el veredicto |
| Contraste del modelo | McManus y Puckett (2025), Ejemplo 1: V 400.2 kips y M 3582 kip-in en el borde (400 y 3580 publicados), alma sin fluir; el FEM publicado solo se da en figuras |
| Diseño sísmico | `openfemconex.chevron_seismic` sobre `openconex.connections.bracing.chevron_seismic`. `capacity_cases` cambia cada combinación con Ω0 por SCBF-a y SCBF-b, o por la misma con las fuerzas limitadas y OCBF-b; `requirements` da el bloque «AISC 341-22», que cuenta en el veredicto. `Combination.beam_forces` son las fuerzas de la viga como miembro (con la Excepción (d) de §F2.3, la tracción limitada) y `fem_forces` las del modelo CalculiX, que usa los arriostres con R_y F_y (`expected_joint`) |
| Sin cubrir | Arriostramiento lateral de la viga sin diseño sísmico, torsión de la viga por el pandeo fuera del plano y acción compuesta |

Pruebas: `tests/test_chevron.py` (plantillas, ejemplo, fuerzas a mano, combinaciones, datos no
válidos, disposición, reporte), `tests/test_ch_fem.py` (malla, estática, archivo de CalculiX,
curvas y soluciones con equilibrio) y `tests/test_chevron_gui.py`.

## Placa embebida en concreto

Módulo `openfemconex.embedded_plate_project` sobre
`openconex.connections.embedded_plate` (`check_embedded_plate` y `embedded_detailing`). El
catálogo de estados límite, las fórmulas y la validación están en la documentación técnica de
OpenConex; la ayuda integrada (tema *Placa embebida en concreto*) los explica al usuario.

| Tema | Cómo se hace |
|---|---|
| Fuerzas | V y P actúan en los pernos de la placa simple; M = V·a en la cara del concreto. `stud_forces` da la tracción y el corte de cada perno de cabeza con la placa en su lugar |
| Placa simple | Los mismos datos y verificaciones del corte simple (`shear_tab_project`), con la placa embebida como apoyo |
| Tolerancia (`tolerance_x`, `tolerance_y`) | Cada verificación se repite en las cuatro esquinas y queda la de mayor ratio; vacío: 1 in |
| Franja de apoyo (`projection`) | Vacío: dos espesores de la placa embebida alrededor de la placa simple (interpretación del programa) |
| Refuerzo de anclaje | `tension_bars` reemplaza el cono a tracción; `hairpins`, la rotura hacia el borde superior o inferior |
| Flexión del muro o la columna | Solo con `bars.use`; es una revisión local |
| Combinaciones | Solo LRFD. Las dimensiones que no dependen de la carga van una vez en el bloque «Disposición de pernos» (`layout`) y cuentan en el veredicto; `governing` nombra la resistencia que rige, salvo que una dimensión no cumpla |
| Identificadores | `single_plate.*` o `extended_plate.*`, `anchor.*` y `embedded_plate.*`; con las fuerzas del modelo, `embedded_plate.fem.*` y los `shear_tab.fem_*` de la placa simple |
| Sin cubrir | Reacción hacia arriba en el modelo, fricción y anclajes en zonas de articulación plástica |

### Diseño sísmico (`embedded_plate_seismic.py`, ACI 318-19 §17.10)

El bloque `seismic` activa los requisitos de las categorías C a F. Cada combinación con sismo
lleva un `SeismicDemand` de OpenConex con las fuerzas a nivel de resistencia y la parte del sismo
(E con ρ, más 0.2 S_DS D). El motor decide por separado, en tracción y en corte, si el sismo pasa
del 20 %.

| Opción (`option`) | Fuerzas de los pernos |
|---|---|
| `overstrength` | Las de las combinaciones con Ω0 |
| `ductile` | Tracción a nivel de resistencia, con `anchor.ductile_steel` y `embedded_plate.stretch_length`; corte con Ω0 |
| `yield` | Una combinación más por cada una con sismo, con el sufijo «fluencia»: la carga crece hasta que fluye la placa simple con 1.1 R_y F_y (`tab_mechanism`) |
| `maximum` | Una combinación más, con el sufijo «capacidad»: `Vmax` y `Pmax` |

Con `yield` y `maximum` las combinaciones con Ω0 no se usan. En el modelo CalculiX,
`anchor_demands` lleva la tracción y el corte de cada perno a las fuerzas de diseño en proporción
al cálculo elástico. Las combinaciones «fluencia» no se resuelven, porque el modelo tendría que
pasar de la fluencia de la placa simple: se aplican a los pernos de su combinación de origen.

### Modelo CalculiX (`embedded_plate_fem.py`)

Extiende el modelo del corte simple (`shear_tab_fem`): la placa embebida, los pernos y el
concreto toman el lugar del apoyo real (`shear_support_fem.build_support` entrega el caso a
`build_anchorage` cuando `ShearTab.anchorage` no está vacío).

| Tema | Cómo se hace |
|---|---|
| Posición | Un solo modelo por conexión, con la placa en la esquina de la tolerancia de mayor ratio analítico (`embedded_plate_project.fem_model`) |
| Concreto | Bloque elástico con E_c de ACI 318-19 §19.2.2.1 y la caja de la placa vacía. No se fisura. Se fijan las caras alejadas; un borde libre a menor distancia queda libre |
| Contacto | Resortes `GAP` sin fricción entre la espalda de la placa y el concreto, en serie con el área de cada nodo. El canto de la placa no transmite corte |
| Pernos de cabeza | Sin adherencia. Tracción entre la placa y el concreto sobre la cabeza, elástica hasta Fy y con endurecimiento hasta Fu (`stud_axial_law`); corte en la raíz con la curva de Ollgaard, Slutter y Fisher (`stud_shear_law`). Dos bloques de material por perno llevan esas leyes |
| Verificaciones | `anchor_checks` pasa la tracción y el corte de cada perno a `openconex…embedded_plate.check_stud_forces`: acero, conos, extracción, palanca trasera e interacción de ACI 318-19 con las fuerzas del modelo. Además, aplastamiento del concreto en el área de contacto y deformación plástica de la placa embebida |
| Curva momento-giro | Termina también cuando los pernos o el concreto llegan a su resistencia nominal (φ = 1, `nominal_ratio`), en `ShearTabCurve.theta_anchor`. No incluye el giro por fisuras del concreto |

El modelo da más tracción que el cálculo analítico porque cuenta el espesor de la placa embebida
en el brazo del corte y la flexibilidad de la placa. En la plantilla de muro, con la placa
en la misma esquina de la tolerancia, 29.2 kN en el perno más traccionado contra 20.9 kN, e
interacción 0.76 contra 0.61. La reacción es igual a la carga y
la compresión en el concreto, igual a la tracción de los pernos.

Comparación con ensayos: Smithaniuk (2022), placa de 250 × 250 × 16 mm con cuatro pernos de
16 mm cerca del borde inferior y la carga a 65 mm. La resistencia nominal con las fuerzas del
modelo es 138 kN; los ensayos que no fallaron por la soldadura dieron de 254 a 287 kN, de 1.8 a
2.1 veces. La verificación es conservadora, como la analítica (1.5 a 1.7).

Pruebas: `tests/test_embedded_plate.py`, `tests/test_embedded_plate_gui.py` y
`tests/test_embedded_plate_fem.py` (leyes de los pernos, malla, bordes libres, esquina de la
tolerancia, archivo de entrada, verificaciones y, con CalculiX, equilibrio de la plantilla).

## Nudos de armadura HSS

Módulo `openfemconex.hss_joint_project` sobre `openconex.connections.truss.hss_joint`
(`check_hss_joint` y `chord_side_forces`). El catálogo de estados límite, las fórmulas y la
validación con la Guía de Diseño 24 están en la documentación técnica de OpenConex; la ayuda
integrada (tema *Nudos de armadura HSS*) los explica al usuario.

| Tema | Cómo se hace |
|---|---|
| Posición de las diagonales (`noding`) | Con `by: size` se da `gap` u `overlap`; con `eccentricity`, e, y el programa calcula la otra. Una excentricidad que cambia una K con separación en una con traslape, o al revés, es un dato no válido |
| Fuerzas del cordón | N0, M0 y V0 a la izquierda; la derecha, por equilibrio. Sin V0 en ningún caso, la fuerza perpendicular se reparte por mitades (interpretación del programa). El momento de la excentricidad se suma por mitades, salvo con `included` |
| Reparto entre K, Y y X | `classify`, en cada combinación (§K3); el reporte da los porcentajes. Las utilizaciones de las partes se suman |
| Límites de aplicación | `JointResults.limits`: el caso más desfavorable de cada uno entre las combinaciones, en un bloque propio. Fuera de ellos el nudo no cumple, aunque su utilización sea menor de 1 |
| Perfiles que cumplirían | `alternatives`: si el nudo no cumple, el cordón más delgado del mismo tamaño y las diagonales más angostas del mismo espesor con que cumplen todas las combinaciones |
| Identificadores | `hss_joint.<estado>.<k, y, x><n>` (parte de la fuerza de la diagonal n), `hss_joint.<estado>.<n>`, `hss_joint.chord_section.<left, right>` y `hss_joint.limit_*` |
| Modelo CalculiX | `hj_mesh` y `hj_fem`: ver abajo |
| Sin cubrir | Nudos KT y fuera del plano, placas de refuerzo del cordón, fatiga y requisitos de AISC 341 |

### Modelo CalculiX de los nudos T, Y, X y K

| Tema | Cómo se hace |
|---|---|
| Malla (`hj_mesh`) | Todo tubo es un rectángulo redondeado (el redondo tiene un radio de esquina de medio diámetro). La superficie del cordón se desarrolla en un plano (x, s), donde cada línea de la pared de la diagonal da su huella; gmsh llena el resto con cuadriláteros y algunos triángulos, y la malla se dobla otra vez con 2 elementos en el espesor, que dan el momento plástico exacto de la pared. La diagonal comparte sus nodos con el cordón; el filete son cuñas (C3D6) y lo demás C3D8I. Radio exterior de esquina: 2 t. Una diagonal sin lugar para el filete a sus lados (β cerca de 1) se une solo por su pared |
| Tamaño | El mayor entre el espesor del cordón y 1/56 del perímetro de la diagonal, creciendo lejos de ella |
| Imperfección | Las paredes laterales de un cordón rectangular parten con una combadura hacia afuera de 1/200 de su parte plana (EN 1993-1-5, Anexo C): sin ella los nudos con β alto salen más resistentes que los ensayos |
| Acero | Elastoplástico, con grandes desplazamientos. El cordón a más de 1.25 veces su lado mayor de las diagonales, y las diagonales a más de 1.25 veces el suyo, son elásticos |
| Cargas | Fuerza y momentos de cada diagonal en su extremo; N0, V0 y el momento que da M0 en el nudo, en el extremo izquierdo del cordón; F0 repartida en la cara opuesta, en el largo de la huella. El extremo derecho está fijo y toma lo que da el equilibrio. Con extremo libre, el lado sin fuerza axial ni momento queda suelto a la distancia dada |
| K con separación | Los ejes se cruzan en x = 0, a la excentricidad del eje del cordón. Si `included` es falso, M0 se corrige con la mitad de e ΔN, para que cada lado del cordón tome la mitad del momento de la excentricidad. Los filetes se reducen para dejar una franja de t/2 en la separación |
| K con traslape | La diagonal de encima tiene su propia malla: cada línea de su pared, y la punta de su filete, termina en lo primero que encuentra (la otra diagonal, su filete o el cordón) y ese nodo queda atado con `*EQUATION` a los tres del triángulo que toca (`HJModel.ties`). No hay cuñas de filete donde la punta cae fuera de la otra diagonal (los lados de dos diagonales de igual ancho). La malla se afina bajo ella y a lo largo de la otra hasta donde la cubre. La soldadura tapada se supone hecha. La indentación usa los nodos del pie que están en el cordón, si son al menos un cuarto (`on_chord`) |
| ASD | Las cargas se multiplican por 1.5 (la respuesta no es lineal y los límites son de resistencia); la fuerza de las soldaduras se divide después por 1.5 |
| Indentación (`hss_joint.fem_indentation.<n>`) | Desplazamiento del pie de la diagonal perpendicular al cordón, respecto al plano ajustado al centro de las paredes laterales; cuenta el mayor del plano ajustado al pie, así que limita también el giro. Límite: 3 % de B (IIW, CIDECT; no es de AISC) |
| Deformación plástica (`fem_strain_chord`, `fem_strain_branch.<n>`) | Media de cada elemento, hasta 5 % (EN 1993-1-5 C.8) |
| Soldadura (`fem_weld.<n>`) | Fuerza por largo de pie, de los esfuerzos de la pared justo encima del filete sobre un corte paralelo al pie, promediada en el cuarto del pie más cargado (una esquina con la mitad de sus dos lados); §J2.4 con aumento direccional. Interpretación del programa: el pico elástico de las esquinas es más corto y el filete lo reparte antes de romperse, que es en lo que se apoyan los largos efectivos de §K5 |
| Curvas (`hj_curves`) | Fuerza-indentación con el signo de las combinaciones y, si §K4 da resistencias, momento-giro en el plano y fuera de él, con el cordón sujeto en los dos extremos. En un K la diagonal 1 se mueve y el extremo de la 2 queda sujeto; un extremo del cordón es libre y el otro solo toma fuerza axial y momento. Marcas de 1 %, 3 % y 5 % de deformación, y la resistencia de diseño analítica como referencia |

Comparación con 13 ensayos publicados de nudos T y X en compresión (carga máxima hasta 3 % de B):
modelo/ensayo 1.08 en promedio, de 0.76 a 1.35. Los tres más altos (1.22 a 1.35) son cordones con
paredes laterales esbeltas y β ≥ 0.84, donde gobierna la resistencia analítica. En 10 ensayos de nudos K con
separación, la carga del modelo con 3 % de B es 0.88 veces la máxima del ensayo en promedio (de
0.56 a 1.14) y su carga máxima, 0.99 veces. En 4 de nudos K redondos con traslape, 1.17 veces (de 1.09 a
1.27): ahí gobierna la resistencia analítica, menor que los cuatro ensayos. Las tablas están en la
ayuda, *Nudos de armadura HSS › Validación*.

Pruebas: `tests/test_hss_joint_fem.py` (malla, archivo de entrada, equilibrio, criterios y ensayos)
y `tests/test_hss_joint.py` (plantillas, ejemplo, geometría, fuerzas a mano, reparto, datos
no válidos, límites, reporte, vista 3D) y `tests/test_hss_joint_gui.py`.

## Nudos de armadura con cartela

Módulo `openfemconex.gusset_joint_project` sobre `openconex.connections.truss.gusset_joint`
(`check_gusset_joint`, `gusset_joint_detailing` y `chord_right`). El catálogo de estados límite, las
fórmulas y la validación con las Guías de Diseño 24 y 29 están en la documentación técnica de
OpenConex; la ayuda integrada (tema *Nudos de armadura con cartela*) los explica al usuario.

| Tema | Cómo se hace |
|---|---|
| Punta de las barras sin dato (`tip`) | La menor distancia al nudo que deja `clearance` (10 mm como mínimo) con el cordón y las barras vecinas. Si dos chocan, cede el montante; dos diagonales se alejan por igual. Se redondea hacia arriba a 1/4 in o 5 mm |
| Bordes de la cartela sin dato (`left_edge`, `right_edge`) | Hasta debajo de la sección de Whitmore de las barras y, en un 2L empernado, 1.75 d más allá de sus pernos extremos; en un 2L soldado, al menos el largo de sus filetes |
| Fuerzas del cordón | N0, M0 y V0 a la izquierda; la derecha, por equilibrio. Sin V0 en ningún caso, la fuerza perpendicular (con F0) se reparte por mitades (interpretación del programa) |
| Plano parcial de corte | Cuenta en el veredicto. No está en AISC 360-22 con ese nombre (NCHRP 12-84); el reporte lo dice en cada combinación donde aparece |
| Disposición y límites | `layout`: separaciones, bordes, filetes, holguras y límites del cordón, una sola vez y sin cargas. Si una no cumple, el nudo no cumple |
| Verificación que rige | `governing`: la de resistencia con mayor utilización; una de disposición solo aparece si no cumple |
| Cambios que cumplirían | `alternatives`: si el nudo no cumple, cada cambio suelto (cartela más gruesa, cordón de más espesor, cartela más larga, más soldadura o pernos en el cordón) con que cumplen todas las combinaciones; si ninguno alcanza, varios juntos, hasta un número fijo de pasos |
| Identificadores | `gusset_joint.<left, middle, right>.<estado>` (barra), `gusset_joint.<barra>_<barra>.<estado>` (entre dos barras), `gusset_joint.chord_<left, right>.<estado>` (cordón a cada lado) y `gusset_joint.<estado>` |
| Modelo CalculiX | `gj_mesh.build_model` reutiliza los pernos, filetes, contactos y curvatura de `ar_mesh` y agrega los ángulos soldados, el tubo del cordón HSS (esquinas redondeadas y dos elementos en el espesor, como `hj_mesh`) y la unión al cordón; `gj_fem` carga las barras en su extremo y pone en los cortes del cordón la fuerza axial y los momentos de la estática (`cut_forces`). La curvatura inicial es 1/200 de la longitud de Thornton, 2 mm como mínimo |
| Verificaciones del modelo | `gusset_joint.<barra>.fem_<brace_bolt, brace_weld, brace_strain, lap_strain>` y `gusset_joint.fem_<chord_bolt, chord_weld, chord_strain, gusset_strain>`: deformación de pernos frente a la última, fuerza en la línea de filetes y deformación plástica hasta 5 %. Con cordón HSS, `gusset_joint.fem_chord_indentation`: movimiento del centro de la cara respecto a los lados, hasta 3 % del ancho (IIW y CIDECT, no AISC). Si el modelo no toma toda la carga, `gusset_joint.fem_converged` no cumple |
| Soldadura al cordón en el modelo | `chord_weld_line`: la fuerza a lo largo de la línea es su promedio y la transversal, un ajuste lineal. El ajuste lineal de la longitudinal contaba el pico elástico de los extremos y daba más del doble que la estática (criterio del programa). En un HSS, la fuerza fuera del plano de los dos filetes se promedia, porque la pareja que se hacen entre sí no lleva carga del nudo. La CJP no se verifica |
| Extremo abierto del cordón HSS | `gj_fem.open_end`: con `end_distance` y sin fuerzas del cordón en ese lado, el tubo del modelo termina ahí y se apoya solo en el otro corte |
| Curvas | `gj_curves.runs`: dos barras opuestas a la vez, una en tracción y otra en compresión; el montante de una KT queda libre y el de una T trabaja solo. Resistencias nominales; no entran en el veredicto |
| Validación del modelo | Equilibrio, sensibilidad a la malla y cuatro cartelas delgadas frente a la resistencia nominal de Whitmore (CalculiX / fórmula de 0.75 a 1.06 con la malla normal; la rápida da entre 10 y 16 % más; tabla en la ayuda). Cara del HSS frente a la plastificación de la Guía de Diseño 24: de 0.96 a 1.08 con fuerza perpendicular y de 0.69 a 0.87 con el momento de un nudo K. Seis ensayos de pandeo de cartelas (OTREC-RR-12-03): modelo / ensayo de 0.85 a 1.14, promedio 1.02 (tabla y diferencias en la ayuda; dos quedan como prueba con `ccx`) |
| Sin cubrir | Cordón redondo, dos cartelas, excentricidad fuera del plano de un ángulo sencillo, fatiga y requisitos de AISC 341 |

Pruebas: `tests/test_gusset_joint.py` (plantillas, ejemplo, tamaño de la cartela, fuerzas a mano,
datos no válidos, cambios que cumplen, reporte, vista 3D), `tests/test_gj_fem.py` (malla, cargas,
criterios, curvas, equilibrio y pandeo) y `tests/test_gusset_joint_gui.py`.

### Cordón empalmado y apoyos de la armadura

Módulo `openfemconex.truss_end_project` sobre `openconex.connections.truss`: `chord_splice`, `seat` y
`column_gusset`. Los tres tienen modelo CalculiX.
El catálogo de estados límite está en la documentación técnica de OpenConex.

| Tema | Cómo se hace |
|---|---|
| Sección en el corte | La cartela y la placa como una sola sección elástica, con la fuerza y el momento de un lado del corte. Método de NCHRP 12-84 con las resistencias de AISC 360-22; no está en AISC, y el reporte lo dice |
| Placa de las alas (`plate`) | Opcional. Sin ella, la cartela sola pasa la fuerza y el programa avisa. Ancho vacío: el del cordón si va empernada; si va soldada, con un escalón de un filete a cada lado |
| Bordes de la cartela sin dato | Con el cordón empalmado, al menos lo que necesita la unión de cada tramo (200 mm en una T). En un asiento, hasta cubrirlo. Contra una columna, hasta cubrir las barras y la unión |
| Cortante del cordón sin dato | `shared_shear`: los dos tramos toman por mitades lo que dejan las barras, la carga y el quiebre del cordón |
| Modelo CalculiX del empalme | `gj_splice_mesh.build_model`: cada tramo se malla en sus propios ejes; la placa cruza el corte, doblada si hay quiebre, y el relleno es parte de ella; los extremos de los tramos no se tocan. `gj_splice_fem` pone en el corte exterior de cada tramo la fuerza, el cortante y el momento de la estática (`end_actions`). Barras, pernos, filetes, contacto y curvatura inicial son los de `gj_mesh` |
| Verificaciones del modelo | `chord_splice.<chord_left, chord_right>.fem_<web_weld, web_bolts, plate_weld, plate_bolts, plate_bolts_tension>`, `chord_splice.fem_<chord_strain, gusset_strain, plate_strain>` y `chord_splice.fem_converged`; las de las barras son `gusset_joint.<barra>.fem_*`. El relleno sin desarrollar reduce el corte de los pernos (§J5.2) |
| Fuerza de la placa en el modelo | `comparison`: junto a la del método NCHRP 12-84. Con pernos es menor, porque ceden más que la soldadura de la cartela |
| Curvas del empalme | `chord.tension` y `chord.compression`: un tramo se aleja o se acerca 10 mm respecto al otro, sin otra carga y con resistencias nominales. Se descuenta el alargamiento elástico de los tramos fuera de la cartela y de la placa |
| Modelo CalculiX del asiento | `gj_seat_mesh.build_model`: cordón cortado en su extremo, placa, rigidizadores, pernos y lo que hay debajo (`SeatColumn`, `SeatBeam`, `SeatConcrete`), con contacto sin fricción. La armadura colgada se modela al revés y `JointModel.turn` la endereza en las figuras. `gj_seat_fem.cut_actions` pone en el corte del cordón la fuerza, el cortante y el momento que dejan la reacción en el centro del asiento; la parte `share` va al corte de la diagonal. Con levantamiento el corte se sujeta en vertical, porque una fila de pernos es una articulación. Un asiento sin pernos no tiene modelo con levantamiento: ya no cumple en el analítico |
| Verificaciones del asiento con el modelo | `truss_seat.fem_<bolt, bolt_tension, plate_weld, stiffener_weld, column_weld>`, `truss_seat.fem_<anchor_tension, anchor_shear, anchor_interaction, concrete_bearing>` y `truss_seat.fem_<plate, stiffener, cap, support>_strain`; las del cordón, la cartela y las barras son `gusset_joint.*.fem_*`. Los anclajes usan las fórmulas del motor con todos como el más cargado (criterio del programa) |
| Rigidizadores más altos que la cartela | Es un error de datos (`_gusset_height`): el motor supone que toda su altura se suelda a ella |
| Modelo CalculiX de la unión a la columna | `gj_column_mesh.build_model`: tramo de la columna articulado en sus extremos, sin carga axial propia, unión y barras cargadas en su extremo. Si la columna termina en el nudo, se sujeta arriba por su ala de atrás; con otra armadura al otro lado, el centro del alma no se mueve |
| Verificaciones de la unión a la columna con el modelo | `truss_column.fem_<link_bolt, support_bolt, support_bolt_tension, column_weld, plate_weld, link_weld>`, `truss_column.fem_<gusset, link, column>_strain` y `truss_column.fem_converged`; las de las barras son `gusset_joint.<lower, chord, upper>.fem_*`. `gj_fem.edge_weld_line` deja fuera la fuerza transversal con que los filetes de las dos caras se empujan entre sí (criterio del programa, como en el cordón HSS) |
| Curvas de la unión a la columna | `<lower, tie, upper>.<tension, compression>`: `tie` es el cordón, para no confundirlo con el empalmado (`chord`) |
| Reacción del asiento | Por equilibrio. El momento R·e lo toma el cordón, salvo la parte `share` de la diagonal |
| Asiento deslizante | H solo pasa por fricción. Si H es menor que 1 % de la mayor fuerza se toma como redondeo y se anula (decisión del programa) |
| Anclajes con ASD | ACI 318-19 no da resistencias ASD. Si hay combinaciones LRFD, ellas los verifican; si no hay, los anclajes cargados no cumplen (`count_unchecked`) |
| Unión a la columna | Centrada en el borde de la cartela. Con el nudo en la cara, el momento va a la columna y el reporte lo da en cada combinación |
| Identificadores | `chord_splice.<estado>`, `chord_splice.<chord_left, chord_right>.<estado>`, `truss_seat.<estado>`, `truss_column.<estado>` y `truss_column.connection.<estado>`. Contra una columna las barras son `gusset_joint.<lower, chord, upper>.<estado>` |
| Validación del modelo del empalme | Equilibrio de cada tramo, malla normal frente a rápida (menos de 2 puntos en las soldaduras) y la cartela sola frente a su fuerza plástica a mano: 689 contra 637 kN (queda como prueba con `ccx`). Fuerza de la placa soldada: 0.99 de la de NCHRP 12-84; de la empernada, 0.36 |
| Validación del modelo del asiento | Reacción, H y borde de la cartela frente a la estática, y la fluencia del alma de una T frente a la Ec. J10-2: 564 contra 592 kN (queda como prueba con `ccx`). El motor usa la J10-3, 358 kN. Con alma de 0.23 in y cartela de 1/4 in el modelo pandea a 228 kN de reacción (malla normal) y la franja de la cartela da 386 |
| Validación del modelo de la unión a la columna | N, V y M del borde frente a la estática en 14 configuraciones. Fluencia, por el cruce de las dos rectas de la curva, frente a la fórmula nominal que rige (malla normal): alma soldada, 133 contra 114 kN; placa de extremo en el alma, 184 contra 198; en el ala, 257 contra 198. La primera queda como prueba con `ccx`, con la malla rápida |
| Validación | No se encontró un ejemplo publicado completo ni ensayos hasta la rotura. La sección en el corte se comprobó con la fórmula cerrada del informe NCHRP 12-84 y a mano; las reacciones, por estática; el alma, los anclajes, la columna y la viga usan funciones ya validadas |
| Sin cubrir | Cordón HSS empalmado en el nudo, columna HSS con cartela, columna, viga y pedestal como elementos, fatiga y AISC 341 |

Pruebas: `tests/test_truss_end.py` (plantillas, ejemplo, estática a mano, datos no válidos, reporte y
vista 3D), `tests/test_gj_splice_fem.py`, `tests/test_gj_seat_fem.py` y `tests/test_gj_column_fem.py` (malla, cargas, criterios, equilibrio y curvas) y
`tests/test_truss_end_gui.py`.

## Momento a columna HSS

Módulo `openfemconex.hss_moment_project` sobre `openconex.connections.moment.hss_column`
(`check_hss_moment` y `hss_moment_detailing`). La ayuda integrada (tema *Vigas a columna HSS*)
explica las fórmulas al usuario. Validación del motor: Guía de Diseño 24, 2.ª ed., ejemplos 6.2 a
6.5, en LRFD y ASD.

| Tema | Cómo se hace |
|---|---|
| Fuerza del ala | M/d_m + abs(P)/2; con vigas en las dos caras, el mayor M y el mayor V de los dos lados |
| Alas soldadas | Fluencia desigual (Ec. K1-1, con φ 0.90 de §J4.1), plastificación y punzonado de la cara, paredes laterales, filetes con el largo efectivo de §K5. Un ala más ancha que la cara no cumple |
| Diafragma externo | Franjas de §J4 (Guía 24 §6.2) o ecuación de CIDECT para tubo hueco (Guía 9, Tabla 8.3), que no es AISC: φ 0.75 y Ω 2.00 son de este programa |
| Placas pasantes | Placa, soldadura de los dos tramos de la columna (Guía 24, Ejemplo 6.4) y espesor de la pared (Manual Ec. 9-6) |
| WT | Alma, flexión del ala entre las paredes, soldadura de ranura acampanada en las esquinas |
| Diafragma interno | La Guía 24 no lo trata: rigidizador de §J10.8 con toda la fuerza del ala; fluencia, ruptura, compresión, cortante junto a las paredes laterales, soldaduras a la cara y a las paredes. Soldadura vacía: penetración completa |
| Sismo (`seismic`) | Solo OMF, AISC 341-22 §E1.6, un bloque aparte por método. FR: todos los estados límite con 1.1 R_y M_p y la Ec. E1-1, menos la zona de panel y la fluencia de la viga. PR: M_n ≥ 0.5 M_p. IMF y SMF dan error: AISC 358-22 no precalifica estas conexiones. Con la curva: `fem_omf_restraint` (K_s L/EI ≥ 20) o `fem_omf_pr` (0.5 M_p hasta 0.02 rad) |
| Criterios propios | Zona de panel del tubo (§J10.6 con A_w de §G4), soldadura del diafragma a la columna, y la diferencia entre fuerzas de alas en la soldadura de la placa pasante, y el diafragma interno |
| Límites y medidas mínimas (`is_limit`) | Una vez, sin combinación; cuentan en el veredicto |
| Identificadores | `hss_moment.*` y `detail.*` |
| Sin cubrir | Marcos intermedios y especiales, el resto de AISC 341 (viga, columna, arriostramiento), columnas redondas o rellenas de concreto |

### Modelo CalculiX (`hc_mesh.py`, `hc_fem.py`)

Los cinco detalles, con una viga o dos, si las piezas llegan a unirse (`has_fem`): ala soldada no más
ancha que la cara; placa pasante y WT al menos tan anchas como el tubo.

| Tema | Cómo se hace |
|---|---|
| Malla | Hexaedros C3D8I y cuñas; tubo de esquinas rectas con dos elementos en la pared; tamaño B/20 entre 8 y 14 mm, 1.6 veces mayor en la malla rápida |
| Material | Columna, viga, placas y filetes elastoplásticos con F_y y F_u nominales; la viga es elástica lejos de la junta. NLGEOM |
| Soldaduras | CJP: nudos compartidos. Filetes del ala: cuñas con sus catetos. Diafragmas, placas pasantes y placa del alma: resortes a lo largo de cada borde soldado, `fillet_weld_line` con su fuerza por unidad de largo. WT: resortes en las dos soldaduras de las esquinas, con la garganta de la Tabla J2.2 y φ 0.80. El tubo está cortado en cada placa pasante |
| Pernos | Resorte entre el acero que rodea los dos agujeros, bajo la cabeza y la tuerca (`holes.follow`), con la rigidez de `wm_fem` |
| Columna | Extremos sin desplazamiento lateral y con giro libre; P_c arriba menos el cortante de las vigas; M_c que exceda del que ya deja el nudo, uniforme. Extremo libre si `column_end_distance` cae dentro del tramo |
| ASD | Cargas × 1.5; las fuerzas se dividen entre 1.5 al verificar |
| Verificaciones | `fem_convergence`, `fem_indentation` (3 % de B, con las alas soldadas a la cara), `fem_strain_*`, `fem_web_bolts`, `fem_flange_bolts`, `fem_web_weld`, `fem_column_weld`, `fem_plate_weld`, `fem_flange_weld` |
| Curva | `moment_rotation`: giro impuesto en el extremo de la viga hasta 0.06 rad (0.025 con diafragmas o placas pasantes); giro respecto del eje de la columna y, para comparar, de las paredes laterales |

**Contraste con ensayos.** El modelo se comparó con ensayos publicados:

| Caso | Resultado | Ensayo | Modelo |
|---|---|---|---|
| Viga soldada a la cara, tubo 200×150×6.4, viga de 203 mm | Momento con la cara desplazada 3 % de B | 23.9 y 24.7 kN·m | 24.3 kN·m |
| Lo mismo, viga de 303 mm | Igual | 33.5 kN·m | 32.7 kN·m |
| Tubo 250×150×6.4, viga de 303 mm | Igual | 28.8 y 28.7 kN·m | 28.0 kN·m |
| Alas soldadas, W16X36 y HSS12X12X1/2 | Momento a 0.04 rad | 11.4 t·m | 10.0 a 12.2 t·m |
| Diafragma externo, W16X36 y HSS12X12X1/2 | Momento máximo | 38 a 39 t·m en un sentido y 53.2 t·m en el otro | 36.6 a 40.1 t·m |

Los tres primeros son de *Experimental investigation of welded I-beam to RHS column connections*
(REM, SciELO), con el acero del tubo medido. Los dos últimos son ensayos cíclicos de la Universidad
Autónoma Metropolitana que no informan la resistencia de sus aceros: el primer valor del modelo es
con los mínimos especificados y el segundo con los esperados. En el del diafragma, el modelo
termina por pandeo del ala y del alma de la viga después del diafragma, al llegar a su momento
plástico. **No llega a los 53.2 t·m del otro sentido**: el modelo queda del lado seguro.

**Diafragma interno.** La misma universidad ensayó una W16X36 con una placa interna de 1/2 in en un
HSS12X12X1/2: 43.9 t·m en un sentido y, en el otro, rotura frágil de la soldadura interna a 29.4 t·m.
Ese espécimen llevaba además cubreplacas de 1/2 in en las alas de la viga, que este detalle no tiene,
así que **no es una comparación directa**. Sin ellas y con los aceros mínimos, el modelo alcanza 30.9
t·m a 0.018 rad: las alas fluyen junto a la cara, y el tubo y el diafragma casi no (0.6 % como máximo). El
modelo no puede anticipar la rotura de la soldadura. Las placas pasantes y las WT no se compararon con
ensayos.

## Viga continua sobre columna

Módulo `openfemconex.beam_on_column_project` sobre
`openconex.connections.beam_on_column` (`check_beam_on_column` y `detailing_checks`). El catálogo de
estados límite, las fórmulas y la validación (ejemplo 6.1 de la Guía de Diseño 24) están en la
documentación técnica de OpenConex; la ayuda integrada (tema *Viga continua sobre columna*) los
explica al usuario.

| Tema | Cómo se hace |
|---|---|
| Fuerzas | V1, V2, M1, M2, P, Hx y Hy por caso; `combinations` da las combinaciones ASCE 7 y `column_forces` la compresión y los momentos en la cabeza de la columna, por equilibrio de la junta |
| Sujeción lateral (`support_restraint`) | Cuenta las sujeciones que faltan: ala superior, y riostra al ala inferior o atiezadores de altura completa. Con una que falte, la conexión no cumple |
| Riostra (`brace_strength`, `brace_stiffness`) o atiezadores (`joint_stiffness`, `stiffener_flexure`) | Fuerza y rigidez del Apéndice 6 para la columna más las del ala inferior comprimida de la viga, sumadas como en una viga-columna (§6.4(b)) |
| Pernos | Giran sobre la cara comprimida de la columna (Guía 24); efecto palanca en la placa y en el ala |
| Un par de atiezadores en el eje de un HSS | Sujeta la junta, pero no descarga el alma sobre las caras de la columna |
| Combinaciones | LRFD o ASD. Las dimensiones que no dependen de la carga van una vez en el bloque «Disposición de pernos» y cuentan en el veredicto |
| Viga con pendiente (VC-5, `slope`) | Hasta 15°. `Combination.forces` pasa las cargas verticales y horizontales a los ejes de la viga (`from_vertical`); la placa, los pernos, el alma y las soldaduras se verifican en esos ejes y la columna en los suyos. Filete con la garganta de la unión en T oblicua |
| Identificadores | `beam_on_column.*` |
| Viga de altura variable (VC-7) y acartelada (VC-8) (`profile`) | La sección sobre la columna, la más alta, va en todas las verificaciones del apoyo. Además: flexión elástica con pandeo local (§F4, §F5) y corte por panel; fuerza de los quiebres de las alas y del extremo de la cartela en el ala y el alma (§J10.1 a §J10.3) o en atiezadores; soldadura del alma a las alas; largo plano sobre la placa (`variable_depth.py` de OpenConex). Ángulos de hasta 30° |
| Sin cubrir | Pendiente mayor de 15°, pandeo lateral de la viga variable y sus secciones lejos de la columna, sismo (AISC 341), y la viga y la columna como miembros |

### Modelo CalculiX (`bc_fem.py`)

Usa la malla y la lectura de resultados de `cb_fem` con la junta girada media vuelta alrededor del
eje de la viga (x, −y, −z); el `.vtu` vuelve a la posición real.

| Tema | Cómo se hace |
|---|---|
| Apoyo y cargas | El extremo del tramo de columna está fijo. En los cortes de la viga van V y M, con el momento trasladado para que en el eje de la columna sea el de los datos; P, sobre el ala superior en el largo de la columna; Hx, a media altura. En VC-4 el extremo de la viga es un borde libre |
| Viga con pendiente | El modelo va en los ejes de la viga, con la columna inclinada (la malla de la columna inclinada de `cb_fem`) y las cargas en esos ejes; el `.vtu` se gira a la posición real |
| Viga variable o acartelada | La malla se arma con la altura de la columna y sus nodos se mueven: las alas conservan su espesor y el alma se acorta (`bc_varying.py`). Lleva los atiezadores de los quiebres; la cartela comparte nodos con la viga (su soldadura se verifica con el cálculo analítico) y el modelo termina antes de su extremo, con el acero más débil de los dos |
| Con atiezadores (`Lateral(held=False)`) | El ala superior queda libre y lleva \|Hy\| + P_br, la fuerza que usó el cálculo analítico (`lateral` la toma de su traza) |
| Con riostra (`held=True`) | Un primer paso con Hy, si la hay; después el ala superior queda fija donde está y entran las otras cargas. También es el caso de un apoyo sin sujeción, que ya no cumple en el analítico |
| VC-3 con placa | La placa se une a los dos bordes del ala con resortes; en el resto hay contacto |
| Verificaciones | `beam_on_column.fem_*`: pernos (con palanca), soldaduras y deformación plástica hasta 5 %, como en la columna sobre viga |
| Curva momento-giro (`curve`) | La de `cb_fem`, alrededor de y |
| Curva lateral (`lateral_curve`) | Desplaza el ala superior hasta 3 % del peralte. Con la flexión de la columna articulada en la base, 1/K = 1/K_FEM + d² L_c/(3 E I_c), da la capacidad de `fem_joint_stiffness` frente a β_br de la combinación que más pide. El tramo de columna del modelo se cuenta dos veces (del lado seguro) |

En las uniones del ejemplo las reacciones del modelo son las del equilibrio. En VSC-1 y VSC-2 la malla
normal y la rápida difieren hasta 6 % en la tracción del perno más cargado y 4 % en la rigidez
lateral. La rigidez lateral de VSC-2 es cerca de la mitad de la analítica, que no cuenta la flexión de la
placa, el ala y la pared de la columna. No hay un ensayo publicado con el que comparar el modelo.

Pruebas: `tests/test_beam_on_column.py`, `tests/test_beam_on_column_fem.py` y
`tests/test_beam_on_column_gui.py`.

## Disposición de pernos y anclajes

`openfemconex.detailing` revisa en todas las conexiones, sin cargas: separación
mínima 2⅔ d (AISC 360-22 §J3.4) y distancia al borde de la Tabla J3.4 (§J3.5) de
los pernos en cada placa que atraviesan, la holgura d_b + ½ in de las filas a las
alas de la viga (placa de extremo y pernos pasantes) y, en la placa base, 4 d_a
entre anclajes (ACI 318-19 Tabla 17.9.2(a), 318-08 §D.8.1) y el mayor de la Tabla
J3.4 y media arandela al borde de la placa. Demanda = mínimo exigido, capacidad =
distancia provista. Placa de extremo, corte simple y pernos pasantes: bloque "Disposición de
pernos" (`EndPlateResults.detailing`, `through_bolt_project.with_detailing`);
placa base: al final de `checks.check_fem`. Pruebas en `tests/test_detailing.py`.
Empalmes: los límites de OpenConex (mínimos de §J3.4 y §J3.5 y máximos de §J3.6 de los
pernos de ala y de alma, `splice_project.is_detailing`) salen de las combinaciones y
forman el bloque "Disposición de pernos" (`SpliceResults.detailing`).

## Pendiente

- Rotura del metal base en la soldadura (J4) y soldadura de penetración.
- Diseño sísmico y verificación ASD del concreto.
- Arriostres: cartelas con columna opuesta; zona libre elíptica 8t
  y excepciones de F2.6c.1(b) y F2.6c.4 en SCBF.
- Rigidizadores en HSS rectangular.
