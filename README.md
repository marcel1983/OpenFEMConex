# OpenFEMConex

[English](README.en.md) · **Español**

Aplicación de escritorio de código abierto para diseñar **conexiones de acero con
elementos finitos**. Cada conexión se resuelve dos veces: con el cálculo analítico
de **AISC 360-22**, los Manuales y Guías de Diseño del AISC, **AISC 341**, **AISC
358** y **ACI 318** (motor de [OpenConex](https://github.com/marcel1983/openconex)),
y con un modelo de [CalculiX](http://www.calculix.de/) que el programa arma solo.
Gobierna el mayor de los dos: si el FEM o el analítico no cumplen, la conexión no
cumple.

Software libre bajo [AGPL-3.0-or-later](LICENSE).

[Descargar](#descargas) · [Tipos de conexión](#tipos-de-conexión) ·
[Galería](#galería) · [Participar](#participar) ·
[Reportar un problema](https://github.com/marcel1983/openfemconex/issues/new/choose)

![Columna inclinada apoyada sobre una viga: esfuerzos de von Mises con CalculiX](docs/img/columna_sobre_viga_fem.png)

## Tipos de conexión

Un proyecto tiene varias conexiones. **Proyecto › Agregar conexión** abre un selector
con los tipos agrupados por familia y la vista isométrica de cada uno.
Los cambios se deshacen y rehacen (Ctrl+Z, Ctrl+Y), una conexión se duplica con sus
cargas y se puede guardar como plantilla propia para usarla en otros proyectos.
**Todas las conexiones** las resuelve una tras otra, con una tabla de resultados, su
resumen en Excel y los reportes juntos.
**Importar de Excel** agrega placas base y vigas a corte simple desde las tablas de ETABS o
SAP2000 y conexiones de cualquier tipo desde una plantilla de Excel, con una vista previa.
**Planos DXF** escribe láminas de detalle en DXF y PDF (vistas acotadas, soldaduras, detalle de
cada placa y lista de materiales) de todos los tipos de conexión.
**Piezas en STEP** escribe los perfiles, placas con sus agujeros y pernos como sólidos con nombre,
para abrirlos en otro programa de CAD.

![Selector de conexiones por familia](docs/img/selector_conexiones.png)

| Familia | Configuraciones | Normas y guías | CalculiX | Curva |
|---|---|---|---|---|
| Placa base | Columnas W, HSS, Pipe, cruciformes y armadas, también inclinadas; anclajes, arandelas soldadas, rigidizadores, llave de cortante, pedestal reforzado; hasta cuatro arriostres con cartelas | AISC 360, Guía de Diseño 1, ACI 318 cap. 17, AISC 341 (SCBF/OCBF) | Sí | Fuerza-desplazamiento de los arriostres W |
| Pernos pasantes en concreto | Viga con placa de extremo a muro o columna; una viga o dos opuestas | AISC 360, Guías de Diseño 4 y 16, ACI 318 | Sí | — |
| Corte simple | Placa simple convencional o extendida, placa de extremo a corte, ángulo doble, asientos no rigidizado, rigidizado soldado y rigidizado apernado, placas dobladas esviadas; a columna HSS: placa a la cara o pasante, uno o dos ángulos | AISC 360-22, Manual Partes 9, 10 y 12, Guía de Diseño 24 | Placa simple, placa pasante, un ángulo, placa de extremo, ángulo doble y asientos, con el apoyo real (ala o alma de columna, alma de viga) | M-θ |
| Momento con placa de extremo | 4E, 4ES, 8ES y multifila; columna en el nudo; sísmica precalificada | AISC 360-22, Guías de Diseño 4, 16 y 39, AISC 358-22 | Sí | M-θ con clasificación FR/PR |
| Momento soldado y con placas de ala | Alas CJP, WUF-W, RBS, placas de ala soldadas y apernadas (BFP); viga al ala o al alma de la columna | AISC 360-22, Manual Partes 9 y 12, Guía de Diseño 13, AISC 358-22 | Sí | M-θ con clasificación FR/PR; deriva de AISC 341 |
| Momento a columna HSS | Diafragma externo o interno, alas soldadas a la cara, placas pasantes y WT; columna cuadrada o rectangular; vigas en una o en dos caras | AISC 360-22 Cap. J y K, Manual Partes 8, 9 y 10, Guía de Diseño 24; CIDECT opcional en el diafragma externo; AISC 341-22 §E1.6 (OMF) opcional | Sí | M-θ siempre |
| Empalmes de perfiles W | Pernados con cubreplacas, soldados (CJP, PJP, cubreplacas), placas de extremo, placa de tope con atiezadores | AISC 360-22, Manual Partes 7, 8, 11 y 14, AISC 341-22 | Sí | M-θ |
| Empalmes de angulares L y 2L | Seis configuraciones con cubreplacas, placa central o ángulos de empalme | AISC 360-22 Cap. D, H y J | Sí | N-δ |
| Empalmes de tubos HSS | Brida redonda, bridas en dos o cuatro lados, CJP/PJP, placa de tope, placa pasante, cubreplacas laterales (pernos pasantes o ciegos); atiezadores (cartelas) | AISC 360-22, Guía de Diseño 24, AISC 341-22 | Bridas, placa de tope y cubreplacas | M-θ |
| Apoyo de armadura en columna | Columna HSS (placa pernada con atiezadores) o W (al ala) | AISC 360-22 Cap. J y K, Manual Partes 7, 9 y 13 | Sí | M-θ opcional |
| Columna sobre viga | Placa base apernada al ala, con atiezadores, soldada, columna arriba y abajo; columna W o HSS, vertical o inclinada | AISC 360-22 §J10, Guías de Diseño 9 y 13 | Sí | M-θ opcional |
| Viga continua sobre columna | Placa superior apernada al ala de la viga, con atiezadores, soldada, o columna cerca del extremo de la viga; columna HSS, redonda o W; sujeción lateral obligatoria (riostra o atiezadores) | AISC 360-22 Cap. J y Apéndice 6, Manual Partes 7 a 9, Guías de Diseño 13 y 24 | Sí | M-θ y fuerza-desplazamiento lateral |
| Arriostres en la unión viga-columna | Uno o dos arriostres (HSS soldado o empernado, L, 2L o perfil W) con cartela soldada o empernada a la viga; placas simples, ángulos dobles o cartela soldada con viga CJP; al ala o al alma de la columna, o a una columna HSS (cartela en la cara o pasante, solo analítico); sismo OCBF y SCBF | AISC 360-22, AISC 341-22, Manual Partes 9, 10 y 13, Guía de Diseño 29 | Sí | Fuerza-desplazamiento del arriostre y momento-giro |
| Arriostres en chevrón (V, V invertida y X de dos pisos) | Dos arriostres por cartela (HSS soldado o empernado, L o 2L, perfil W); cartela soldada o empernada a la viga; esfuerzo uniforme o concentrado, con atiezadores opcionales; viga como miembro; OCBF y SCBF | AISC 360-22, AISC 341-22, Manual Partes 9, 10 y 13, Guía de Diseño 29 | Sí | Fuerza-desplazamiento de los dos arriostres |
| Placa embebida en concreto | Placa simple (convencional o extendida) soldada a una placa embebida con pernos de cabeza, en muro o columna rectangular; bordes, tolerancia de colocación y refuerzo de anclaje | ACI 318-19 Cap. 17 (sísmico §17.10), AISC 360-22, Manual Parte 10, AWS D1.1 | Sí, con pernos de cabeza y concreto elástico | M-θ |
| Nudos de armadura HSS (T, Y, X, K y N) | Tubos soldados directamente a un cordón continuo: cordón rectangular o redondo, diagonales separadas o traslapadas; reparto entre K, Y y X, momentos en T, Y y X, límites de aplicación y soldadura | AISC 360-22 Capítulos H, J y K, Guía de Diseño 24 | Sí | Fuerza-indentación y momento-giro (T, Y y X) |
| Nudos de armadura con cartela (K, N, KT y T) | De una a tres barras (L, 2L o HSS, soldadas o empernadas) con una cartela a un cordón continuo de dos ángulos, perfil T o HSS rectangular; la cartela se dimensiona sola o a mano | AISC 360-22 Capítulos D a H, J y K, Manual Partes 7 a 9 y 13, Guías de Diseño 24 y 29 | Sí | Fuerza-desplazamiento de cada barra |
| Cordón empalmado y apoyos de armadura con cartela | Cordón 2L o T cortado en el nudo, con placa opcional bajo las alas y quiebres; apoyo sobre un asiento fijo o deslizante (columna, viga o concreto) y apoyo contra el ala o el alma de una columna W | AISC 360-22 Capítulos D a H, J y K, Manual Partes 7, 9, 13 y 14, Guía de Diseño 29, ACI 318-19 Cap. 17, NCHRP 12-84 | Sí | Fuerza-desplazamiento del cordón o de las barras |
| Nudo libre | Barras W, T, canales, ángulos, ángulos dobles, HSS, tubos y vigas armadas, del catálogo o con sus propias medidas, en cualquier dirección, con altura variable, cortes, ranuras, placas, trozos de perfil, pernos, soldaduras y concreto con anclas a elección | Con las fuerzas del modelo, con pandeo de placas | Sí | Sí |

Todas las conexiones aceptan también perfiles que no están en el catálogo AISC, por sus medidas: vigas armadas de
placas, tubos rectangulares, cuadrados y redondos, ángulos y T (botón **Medidas propias** en cada lista de perfiles).

## Galería

<table>
<tr>
<td width="50%"><img src="docs/img/placa_base_fem.png" alt="Placa base: von Mises y tracción por anclaje"><br><b>Placa base</b> (DG1 Ej. 4.7): von Mises en la columna y la placa y tracción de cada anclaje.</td>
<td width="50%"><img src="docs/img/placa_base_arriostres.png" alt="Placa base con arriostres"><br><b>Arriostres en la placa base</b>: cartelas, HSS ranurado y ángulos dobles en la vista 3D.</td>
</tr>
<tr>
<td><img src="docs/img/pernos_pasantes_fem.png" alt="Pernos pasantes con dos vigas opuestas"><br><b>Pernos pasantes</b>: dos vigas opuestas cargadas a la vez en un mismo modelo CalculiX.</td>
<td><img src="docs/img/corte_simple_fem.png" alt="Corte simple al ala de la columna"><br><b>Corte simple</b>: placa simple con la columna real como apoyo.</td>
</tr>
<tr>
<td><img src="docs/img/placa_extremo_fem.png" alt="Placa de extremo a momento"><br><b>Placa de extremo a momento</b>: placa, pernos y la columna con sus placas de continuidad.</td>
<td><img src="docs/img/placa_extremo_curva.png" alt="Curva momento-rotación"><br><b>Curva momento-rotación</b> de la placa de extremo, con la clasificación FR, PR o simple.</td>
</tr>
<tr>
<td><img src="docs/img/empalme_viga_fem.png" alt="Empalme pernado de viga W"><br><b>Empalme pernado de viga W</b>: cubreplacas de ala y de alma con los pernos de la Parte 7.</td>
<td><img src="docs/img/empalme_hss_atiezadores_fem.png" alt="Empalme HSS con bridas atiesadas"><br><b>Empalme HSS</b> con bridas en cuatro lados y atiezadores (cartelas).</td>
</tr>
<tr>
<td><img src="docs/img/empalme_angulares_fem.png" alt="Empalme de angulares dobles"><br><b>Empalme de angulares 2L</b>: cubreplacas en las dos alas de cada ángulo.</td>
<td><img src="docs/img/apoyo_armadura.png" alt="Apoyo de armadura en columna HSS"><br><b>Apoyo de armadura</b> en columna HSS con atiezadores entre filas de pernos.</td>
</tr>
<tr>
<td><img src="docs/img/corte_simple_curva.png" alt="Curva momento-giro de una conexión simple"><br><b>Curva momento-giro</b> de la placa simple: giro disponible y rigidez del apoyo.</td>
<td><img src="docs/img/reporte.png" alt="Páginas del reporte"><br><b>Reporte</b> en HTML, PDF o Word: primero el FEM, después el analítico, el resumen y las recomendaciones.</td>
</tr>
</table>

## Qué hace en todas las conexiones

- **Mismas etapas para todo.** Ribbon con una pestaña por etapa (Proyecto,
  Geometría, Cargas, Análisis, Verificación, Reporte, Ayuda); cada tipo agrega sus
  paneles. Árbol del proyecto, propiedades y vista 3D con cotas.
- **Cargas.** Casos de carga y combinaciones ASCE 7 LRFD y ASD editables; se marcan
  las que se resuelven con CalculiX.
- **Análisis.** Malla automática normal o rápida, hilos de CalculiX, varias
  combinaciones a la vez, solver SPOOLES o PaStiX multihilo (opcional), avance con
  el registro de cada incremento y botón Detener. Un solo botón verde **Resolver**
  corre el analítico y el FEM.
- **Veredicto.** Cada verificación muestra demanda, capacidad, ratio, cláusula y su
  traza de cálculo; gobierna el mayor entre FEM y analítico. Los pernos y anclajes
  bajo la separación o la distancia al borde mínimas (AISC J3.4/J3.5, ACI 17.9) son
  errores.
- **Curvas.** Momento-giro (o fuerza-alargamiento en angulares) calculada con
  CalculiX: rigidez inicial, momento alcanzado y clasificación.
- **Reporte** en HTML, PDF y Word editable: ficha de identificación, modelo y malla
  isométricos, esfuerzos, deformación plástica, desplazamientos y presión de
  contacto; después las verificaciones analíticas, el resumen, recomendaciones y
  notas de instalación.
- **Ayuda** integrada con esquemas por tipo; F1 en un dato abre su sección.
- **Interfaz** en español o inglés, tema claro u oscuro; los reportes y las curvas salen
  en el idioma de la interfaz. También se usa desde la línea de comandos.
- **Ediciones.** Normas vigentes (AISC 360-22, ACI 318-19) o las de la DG1 2.ª ed.
  (AISC 360-05, ACI 318-08) para reproducir sus ejemplos.

## Detalle por tipo

<details><summary><b>Placa base</b></summary>

- **Modelo FEM por componentes.** Columna, placa y rigidizadores como sólidos de
  acero elástico-plástico; concreto con contacto sin tracción y fricción; anclajes
  como resortes solo a tracción unidos a la arandela; llave de cortante como
  resorte de aplastamiento.
- **Geometría.** Perfiles W, M, S, HP, HSS rectangular, cuadrado y circular y Pipe
  del catálogo AISC; anclajes en filas o por coordenadas; arandelas soldadas;
  rigidizadores (perfiles W y tubos); llave de cortante; pedestal con refuerzo,
  ganchos de 90° o 180° y horquillas en U; columna inclinada hasta 30° en cada
  plano (x-z, y-z), con las cargas en los ejes de la columna.
- **Arriostres en la placa base.** Hasta cuatro arriostres (HSS
  ranurado o ángulos simples o dobles apernados) que llegan a la base por cartelas:
  método de fuerzas uniformes, Whitmore, pandeo, bloque de corte, soldaduras y alma
  de la columna (AISC 360-22, Manual Parte 13); su fuerza se suma a la columna en
  la placa base. Se editan en Geometría › Arriostres y se dibujan en la vista 3D.
- **Columnas y materiales.** Columnas cruciformes (perfil W y perfil cruzado en
  dos T); perfiles I armados de placas con editor y propiedades; editor de aceros
  y grados de anclaje con ley constitutiva bilineal, elastoplástica, trilineal o
  por tabla y vista previa de la curva.
- **Vista.** Cotas de la placa, del arreglo de anclajes, de f y de hef; número de
  cada anclaje; zoom, centrar y vistas. Editor de combinaciones de carga;
  soldadura columna-placa de filete o CJP.
- **Reporte.** HTML, PDF y Word editable, con ficha de identificación (proyecto,
  conexión, ingeniero, revisión) y planta y elevación acotadas con llamadas de
  elemento, material y soldadura.
- **Análisis.** Malla automática normal o rápida (entre un quinto y la mitad del
  tiempo); ventana de avance con cada incremento de CalculiX y botón Cancelar.
- **Cargas.** P, V y M en los dos ejes; combinaciones ASCE 7 LRFD y ASD o propias;
  levantamiento neto.
- **Verificaciones**, cada una con su fórmula, valores y cláusula:

  | Componente | Verificaciones |
  |---|---|
  | Concreto | Aplastamiento (AISC 360 J8), arrancamiento en tracción y cortante, palanca, desprendimiento lateral (ACI 318 §17.6 y §17.7) |
  | Anclajes | Acero a tracción y cortante, extracción, interacción (§17.8), tracción con cortante y flexión con arandela soldada (AISC J3) |
  | Placa | Deformación plástica del FEM y flexión por tracción de anclajes (DG1) |
  | Soldaduras | Columna-placa y rigidizadores con aumento direccional (AISC J2.4) |
  | Pedestal | Refuerzo de anclaje (§17.5.2.1), flexocompresión y cuantía mínima |
  | Cortante | Fricción o llave de cortante (§17.11) |


</details>

<details><summary><b>Pernos pasantes en concreto</b></summary>

Viga con placa frontal unida a
un muro o columna nuevo con pernos pasantes sin adherencia y placa posterior
corrida: verificaciones analíticas de la placa (Guías de Diseño 16 y 4), del
concreto (aplastamiento §22.8, punzonamiento §22.6, hendimiento, puntal y tensor
Cap. 23, flexocompresión del muro o columna) y del cortante por fricción o con
grout; una viga o dos vigas opuestas con los mismos pernos. Interfaz
con cálculo analítico, modelo CalculiX (placa posterior flexible, o las
dos vigas opuestas cargadas a la vez en un mismo modelo) y reporte.

</details>

<details><summary><b>Corte simple con placa</b></summary>

Placa simple convencional o extendida
al ala o al alma de una columna o al alma de una viga principal con la viga
destajada: grupo de pernos por centro instantáneo, placa, soldadura, viga
destajada y carga axial (motor de OpenConex, Manual AISC Partes 9, 10 y 12),
límites de la configuración, geometría del apoyo, disposición de pernos y giro
requerido, con revisión opcional de la deriva. Interfaz, cálculo analítico,
modelo CalculiX (placa, viga y pernos con la ley de la Parte 7), reporte y
ayuda (F1 en cada dato abre su sección) y curva momento-giro siempre calculada
(giro disponible y rigidez de una conexión simple).
También placa de extremo a corte y ángulo doble empernado (con modelo CalculiX:
contacto con el apoyo y pernos a corte y tracción, y su curva momento-giro),
asientos no rigidizado, rigidizado soldado y rigidizado apernado (con modelo CalculiX:
ángulo superior, apoyo de las alas y apoyo real, y su curva) y placas dobladas
esviadas (cálculo analítico, vista 3D y ayuda).
A una columna HSS cuadrada o rectangular: placa a la cara, placa pasante, ángulo
doble soldado y un solo ángulo, con modelo CalculiX del tubo y curva momento-giro.
Ejemplos `examples/corte_simple.ocnx` y `examples/corte_columna_hss.ocnx`.

</details>

<details><summary><b>Momento con placa de extremo</b></summary>

Viga a ala de columna con placa
al ras o extendida (4E, 4ES, 8ES y multifila): líneas de fluencia y pernos con
acción de palanca (Guías de Diseño 16 y 4), lado de la columna (flexión del ala,
alma, zona de panel, placas de continuidad y doble) y diseño sísmico precalificado
AISC 358-22. Interfaz, vista 3D, cálculo analítico, modelo CalculiX (placa,
rigidizadores, pernos y la columna completa con sus placas de continuidad y placa
doble),
curva momento-rotación con la clasificación FR, PR o simple (AISC 360 §B3.4),
reporte y ayuda.

</details>

<details><summary><b>Momento soldado y con placas de ala</b></summary>

Alas de la viga soldadas a la columna con penetración completa y placa simple en el
alma (ejemplo II.B-3), WUF-W y RBS precalificadas (AISC 358-22 cap. 8 y 5), placas
de ala soldadas (II.B-2) y placas de ala apernadas (II.B-1, BFP cap. 7), con la viga
al ala o al alma de la columna (Guía de Diseño 13). Fuerza de ala con la mitad de la
axial de la viga, agujero de acceso (§J1.6), tamaños de filete, lado de la columna y
diseño sísmico con el motor de OpenConex; interfaz, vista 3D, reporte y ayuda. Con la
viga al ala de la columna, todos los tipos tienen modelo CalculiX (soldaduras CJP como
continuidad, agujeros de acceso y corte RBS reales, placas de ala con sus filetes o
pernos) y curva momento-giro, y las sísmicas el ensayo de deriva de AISC 341 (0,80 M_p a
0,04 rad); al alma de la columna, también los tipos no sísmicos. Ejemplo
`examples/momento_soldado.ocnx`.

</details>

<details><summary><b>Momento a columna HSS</b></summary>

Viga W a una columna HSS cuadrada o rectangular con cinco detalles: diafragma externo
(apernado, con filetes o a tope), alas soldadas a la cara, placas pasantes, WT soldadas a las
esquinas del tubo y diafragma interno, con placa simple en el alma y vigas en una cara o en dos opuestas. Verifica
la viga, las placas, los pernos, las soldaduras y las paredes y la zona de panel de la columna
según AISC 360-22, el Manual y la Guía de Diseño 24, con sus límites de aplicación. El
diafragma externo usa las franjas de la Guía 24 o, a elección, la ecuación de CIDECT, que no es AISC y
lleva un φ de 0.75 elegido por el programa. Interfaz, vista 3D, plano, reporte, Word y ayuda.
Los cinco tienen modelo CalculiX y curva momento-giro con su clasificación (FR, PR o simple); las
alas soldadas y el diafragma externo se contrastaron con ensayos publicados. A elección, los
requisitos de la conexión en un marco ordinario a momento (OMF) de AISC 341-22 §E1.6. Ejemplo
`examples/momento_columna_hss.ocnx`.

</details>

<details><summary><b>Empalmes de vigas y columnas</b></summary>

Empalmes pernados con
cubreplacas: de viga (cubreplacas de ala exteriores e interiores y de alma) y de
columna (rellenos, extremos fresados y cubreplacas de alma opcionales). Empalmes
soldados: viga CJP, viga con cubreplacas soldadas, columna PJP o CJP y columna
soldada en taller y pernada en obra. Momento del eje débil en columnas. Con el motor
de OpenConex (AISC 360-22 y Manual Partes 7, 8, 11 y 14), disposición de pernos,
vista 3D, reporte y ayuda. Ejemplos `examples/empalmes.ocnx` y
`examples/empalmes_soldados.ocnx`. Todos se resuelven además con CalculiX
(miembros, cubreplacas, pernos con la ley de la Parte 7, soldaduras y apoyo de los
extremos fresados), con la curva momento-giro (siempre en vigas, opcional en
columnas). Diseño sísmico AISC 341-22 (sistema sismorresistente y pórticos
especiales). Empalme de viga con placas de extremo pernadas (Guía de Diseño 16,
con el motor de placa de extremo de OpenConex y medio modelo en CalculiX). Placa de
tope entre columnas W de distinto peralte, con atiezadores opcionales sobre la menor
(analítico y CalculiX; ejemplo en `examples/empalmes_atiezadores.ocnx`).

</details>

<details><summary><b>Apoyo de armadura en columna HSS o W</b></summary>

Armadura soldada a una placa pernada a otra
placa soldada a la columna HSS, con atiezadores triangulares entre las filas de
pernos, o pernada directamente al ala de una columna W (fluencia local y
aplastamiento del alma, §J10).
Todo editable: perfiles del catálogo para cada barra (cuerdas, diagonal y montante,
cada una opcional), placas, pernos, atiezadores y columna; las cargas dan las seis
fuerzas del extremo de cada barra. Motor de OpenConex (AISC 360-22 Capítulos J y K,
Manual Partes 7, 9 y 13), disposición de pernos, modelo CalculiX (columna, placas
en contacto, atiezadores, pernos y barras) con sus verificaciones, vista 3D, reporte
y ayuda. Ejemplo `examples/apoyo_armadura.ocnx` (dos apoyos en HSS y uno en W).

</details>

<details><summary><b>Empalme de angulares sencillos y dobles</b></summary>

Dos tramos de un L o de un 2L espalda
con espalda (cuerdas, diagonales, arriostres) unidos con cubreplacas en una o las dos
alas, placa central a doble corte con rellenos o ángulos de empalme interiores, todo
pernado (seis configuraciones). Todo editable, con tramos de distinto espesor; las
cargas son N, V y M del miembro en la junta, repartidas entre las alas con la
distribución elástica de la sección. Motor de OpenConex (AISC 360-22 Capítulos D, H
y J, Manual Partes 7 y 9), disposición de pernos, modelo CalculiX (ángulos, placas o
ángulos de empalme y pernos con la ley de la Parte 7) con sus verificaciones, curva
fuerza-alargamiento opcional (fuerza alcanzada y resorte axial del empalme), vista
3D, reporte y ayuda. Ejemplo `examples/empalmes_angulares.ocnx`.

</details>

<details><summary><b>Empalme de tubos HSS redondos, rectangulares y cuadrados</b></summary>

Vigas y columnas. Siete configuraciones: brida redonda pernada, bridas rectangulares con pernos en dos
o en cuatro lados, soldadura directa CJP o PJP, placa de tope entre tubos (con
cambio de sección) y placa pasante ranurada, simple o en cruz, y cubreplacas laterales empernadas en dos o
cuatro caras de tubos rectangulares, con pernos pasantes o ciegos (datos del
fabricante). Todo editable; cada
configuración toma N en tracción y compresión, los dos cortantes, la torsión y los
dos momentos. Motor de OpenConex (AISC 360-22 Capítulos D a K, Manual Partes 7 y 9 y
Guía de Diseño 24 de AISC), disposición de pernos y soldaduras, modelo CalculiX de
las bridas, de la placa de tope y de las cubreplacas laterales (tubos, placas con contacto, pernos y soldaduras),
curva momento-giro (vigas siempre, columnas opcional), AISC 341-22 §D2.5 y §E3.6g
para columnas, vista 3D, reporte (FEM primero) y ayuda. Atiezadores (cartelas) opcionales en R-1, C-1,
C-2 y P-1, en el empalme W con placas 4ES/8ES y en la placa de tope entre columnas W
(Guía de Diseño 39). Ejemplos
`examples/empalmes_hss.ocnx` y `examples/empalmes_atiezadores.ocnx`.

</details>

<details><summary><b>Columna apoyada sobre una viga</b></summary>

Columna W o HSS sobre el ala superior de una viga
W. Cuatro configuraciones: placa base apernada al ala, con atiezadores de apoyo,
columna soldada al ala y columna arriba y abajo de la viga. Columna en cualquier
orientación, excentricidad, extremo cepillado, arriostramiento y restricciones a
torsión de la viga editables. Motor de OpenConex (AISC 360-22 §J10 y Capítulo J,
Manual Partes 7 y 9, Guías de Diseño 9 y 13): soldadura, pernos con palanca en la
placa y en el ala, alma de la viga (§J10.1 a §J10.5), atiezadores y torsión de la
viga; disposición de pernos; modelo CalculiX (viga,
atiezadores, placa con contacto, pernos y soldadura) y curva momento-giro
opcional; columna inclinada hasta 30° por eje (filete oblicuo); vista 3D, reporte (FEM
primero) y ayuda.
Ejemplo
`examples/columna_sobre_viga.ocnx`.

</details>

<details><summary><b>Arriostres en la unión viga-columna</b></summary>

Uno o dos arriostres (sobre y bajo la viga) con cartela soldada a la viga, o empernada
a ella con ángulos dobles, y unida al ala o al alma de la columna con placas simples, ángulos dobles o filetes; viga con placa simple,
ángulos dobles o alas CJP. Arriostres HSS o PIPE ranurados y soldados, o empernados a
la cartela con una placa en su ranura, ángulos sencillos o dobles empernados, y perfiles W unidos
por el alma o por las alas (estos solo con cálculo analítico). Reparto de fuerzas uniformes con los casos especiales 1 a 3, sección
de Whitmore, pandeo de la cartela, soldaduras, alma de la viga y de la columna. Motor de
OpenConex (AISC 360-22, Manual Parte 13 y Guía de Diseño 29), disposición de pernos y
soldaduras, vista 3D, reporte y ayuda. Modelo CalculiX de todas las
configuraciones, con el extremo real del arriostre, contacto y pandeo de la cartela, y curvas
fuerza-desplazamiento de cada arriostre y momento-giro del nudo.
Diseño sísmico OCBF y SCBF de AISC 341-22: fuerzas de capacidad, placas de refuerzo del
arriostre, zona libre de la cartela lineal (2t) o elíptica (8t) y giro de 0.025 rad de la unión
con CalculiX.
A una columna HSS cuadrada o rectangular: cartela en la cara o pasante y viga con placa simple, con la
pared del tubo por la Guía de Diseño 24; cálculo analítico, también para OCBF.
Ejemplos `examples/arriostres_viga_columna.ocnx` y `examples/arriostres_columna_hss.ocnx`.

</details>

<details><summary><b>Arriostres en chevrón</b></summary>

Dos arriostres que llegan a la viga lejos de las columnas, en V, en V invertida o en X de dos
pisos, con una sola cartela por ala, soldada o empernada con ángulos dobles. Efecto chevrón (el
cortante y el momento que los arriostres dejan en la viga dentro de la cartela) con el método de
esfuerzo uniforme del Manual o el de esfuerzo concentrado, atiezadores en los extremos de la
cartela y viga como miembro con la fuerza vertical desequilibrada. Arriostres HSS o PIPE
soldados o empernados con una placa, ángulos sencillos o dobles y perfiles W unidos por el alma o
por las alas. Cálculo analítico con el motor de OpenConex (AISC 360-22, Manual Parte 13 y Guía de Diseño 29), disposición de pernos y
soldaduras, vista 3D, reporte y ayuda. Modelo CalculiX y curva fuerza-desplazamiento con un
arriostre tirado y el otro empujado. Diseño sísmico OCBF y SCBF (AISC 341-22 §F1 y §F2): fuerzas
por capacidad, viga con la fuerza de los arriostres pandeados, zona libre de la cartela y
arriostramiento lateral de la viga.
Ejemplo `examples/arriostres_chevron.ocnx`.

</details>

<details><summary><b>Placa embebida en concreto</b></summary>

Viga de acero a un muro o a una columna rectangular de concreto, con una placa simple
convencional o extendida soldada en el sitio a una placa embebida con pernos de cabeza. Corte,
carga axial y el momento que deja la distancia a los pernos de la placa simple; roturas del
concreto a tracción y a corte con sus bordes, palanca trasera, interacción, flexión de la placa
embebida y peor posición dentro de la tolerancia de colocación. Refuerzo de anclaje a tracción y
horquillas a corte opcionales, y flexión local del muro o la columna. Cálculo analítico con el
motor de OpenConex (ACI 318-19 Capítulo 17 y AISC 360-22), vista 3D, reporte y ayuda. El modelo
CalculiX da la tracción y el corte de cada perno de cabeza, la presión en el concreto y la curva
momento-giro; las roturas del concreto se verifican con ACI 318-19 y esas fuerzas. Para las
categorías de diseño sísmico C a F aplica §17.10. Ejemplo `examples/placa_embebida.ocnx`.

</details>

<details><summary><b>Nudos de armadura HSS</b></summary>

Nudos de tubos soldados directamente, sin placas: T, Y, X, y K o N con las diagonales separadas o
traslapadas. Cordón rectangular con diagonales rectangulares o redondas, y cordón redondo con
diagonales redondas. La posición de las diagonales se da por la separación, el traslape o la
excentricidad, y el programa calcula las otras. En cada combinación reparte la fuerza de cada
diagonal entre K, Y y X según cómo se equilibra, y verifica la cara y las paredes del cordón, la
diagonal, la soldadura (largo efectivo de §K5 o desarrollo de la pared), la sección del cordón a
cada lado y los límites de aplicación: fuera de ellos el nudo no cumple. Si no cumple, propone los
perfiles con que cumpliría. Cálculo analítico con el motor de OpenConex (AISC 360-22 y Guía de
Diseño 24), vista 3D, reporte y ayuda. Todos tienen además modelo CalculiX, comparado
con ensayos publicados: indentación de la cara del cordón (3 % de su ancho, IIW y CIDECT),
deformación plástica, soldadura y curvas fuerza-indentación y momento-giro. Ejemplo `examples/nudos_armadura_hss.ocnx`.

</details>

<details><summary><b>Nudos de armadura con cartela</b></summary>

Diagonales y montantes unidos con una cartela a un cordón que pasa continuo: nudos K, N, KT y T.
Cordón de dos ángulos (soldado o empernado), de perfil T o de HSS rectangular, con la cartela en su
cara o pasante. Cada barra es un ángulo, un ángulo doble o un HSS, soldado o empernado. Con la
geometría vacía el programa coloca las barras y dimensiona la cartela. Verifica las barras y sus
uniones, la cartela (Whitmore, plano parcial de corte, sección entre las barras, borde libre y borde
en el cordón), la unión al cordón, la cara del HSS y la sección del cordón a cada lado, y marca como
error los pernos demasiado juntos o cerca del borde y las barras que chocan. Si el nudo no cumple,
propone los cambios con que cumpliría. Cálculo analítico con el motor de OpenConex y modelo CalculiX
del nudo completo con curvas fuerza-desplazamiento; vista 3D, reporte y ayuda. El plano parcial de corte viene de ensayos de cartelas de
puentes (NCHRP 12-84), no de AISC 360-22. Ejemplo `examples/nudos_armadura_cartela.ocnx`.

El cordón 2L o T también puede ir **empalmado en el nudo**, con una placa opcional bajo sus alas; y la
armadura puede **apoyarse** con su cartela sobre un asiento, fijo o deslizante, o contra una columna W.
Los tres tienen modelo CalculiX con curvas. Ejemplo
`examples/apoyo_empalme_armadura.ocnx`.

</details>

<details><summary><b>Viga continua sobre columna</b></summary>

Viga W que pasa sobre una columna HSS, de tubo redondo o W, o que termina cerca de ella: placa
superior con cuatro pernos al ala inferior, la misma con atiezadores en el alma de la viga, o viga
soldada, con o sin placa. Las cargas son el corte y el momento de la viga a cada lado, la carga
sobre el ala superior y las fuerzas horizontales. El apoyo necesita una sujeción lateral: el ala
superior sujeta y, además, una riostra al ala inferior o atiezadores de altura completa. Sin ella no
cumple; con ella se verifican su resistencia y su rigidez. Verifica también los pernos con
efecto palanca, la placa, el ala y el alma de la viga, los atiezadores, la soldadura, la pared y la
sección de la columna. Cálculo analítico con el motor de OpenConex (AISC 360-22 Capítulo J y
Apéndice 6, Guías de Diseño 13 y 24), comparado con el ejemplo 6.1 de la Guía 24; vista 3D, reporte y
ayuda. Modelo CalculiX de las combinaciones marcadas y curvas momento-giro y fuerza-desplazamiento
lateral. La viga puede tener una pendiente de hasta 15° y ser de
altura variable o acartelada. Ejemplo
`examples/viga_sobre_columna.ocnx`.

</details>

<details><summary><b>Nudo libre</b></summary>

Para las uniones que no están en el catálogo: barras W, T, canales, ángulos, ángulos dobles, HSS
rectangulares y redondos y vigas armadas en cualquier dirección, y una lista ordenada de cortes,
ranuras, tramos de altura variable, secciones reducidas, placas, placas de extremo, trozos de perfil
(ángulos de unión, asientos), pernos (también pasantes en un tubo y ciegos) y soldaduras de filete y
de ranura. También un bloque de concreto con mortero, varillas, pernos de cabeza o pernos pasantes y llave
de cortante, que verifica con ACI 318-19. Las piezas que se tocan
se apoyan solas una en otra. La vista 3D está al día en cada cambio. Cargas por barra con
comprobación del equilibrio, y modelo CalculiX con las fuerzas de cada perno y filete, los esfuerzos
y la deformación plástica. Con esas fuerzas verifica pernos, filetes, bloque de cortante, secciones
netas y disposición según AISC 360-22, la deformación plástica de placas y barras y el hundimiento
de las paredes de un tubo, que también verifica por fórmula, como la palanca en los pares de ángulos.
Busca la carga crítica elástica de pandeo y, si es baja, resuelve el nudo con una curvatura inicial.
Cada barra puede llevar su papel sísmico (arriostre de un OCBF o SCBF, viga de un IMF o SMF, empalme): el programa
añade las cargas de capacidad de AISC 341-22 y AISC 358-22 y verifica sus requisitos, y los de ACI 318-19 en las anclas.
Da la curva momento-giro o fuerza-desplazamiento de cada barra y el reporte. Puede empezar desde 63
tipos del catálogo, y **Convertir en nudo libre** copia cualquier conexión que se pueda
describir por piezas, con sus cargas, para cambiarla. Ejemplo `examples/nudo_libre.ocnx`.

</details>

## Validación

Los ejemplos de la Guía de Diseño 1 se reproducen en las pruebas automáticas.
Algunos resultados del FEM:

| Ejemplo | Guía | OpenFEMConex |
|---|---|---|
| DG1 2.ª ed. 4.7, momento grande: tracción en anclajes | 76.0 kips | 76.7 kips |
| DG1 2.ª ed. 4.5, levantamiento: fuerza por anclaje | 17.5 kips | 17.5 kips |
| DG1 2.ª ed. 4.11, anclaje con arandela soldada | 46.7 > 25.1 ksi | 46.7 > 25.1 ksi |

Detalle en [docs/validacion.md](docs/validacion.md) y
[docs/verificaciones.md](docs/verificaciones.md). La comparación de los
nudos libres con ensayos está en [docs/nudos_libres.md](docs/nudos_libres.md).

## Descargas

Descarga la última versión desde
[GitHub Releases](https://github.com/marcel1983/openfemconex/releases) (la primera de la
lista), en la sección *Assets*. No hace falta instalar Python ni CalculiX: van dentro.

- **Windows:** `openfemconex-vX.Y.Z-windows-x64.zip`. Descomprime la carpeta completa
  y ejecuta `openfemconex.exe`.
- **Linux:** `openfemconex-vX.Y.Z-linux-x86_64.tar.gz`. Descomprime y ejecuta
  `openfemconex/openfemconex`.
- **macOS (Apple Silicon):** la última con instalador es la
  [0.25.0](https://github.com/marcel1983/openfemconex/releases/tag/v0.25.0)
  (`openfemconex-v0.25.0-macos-arm64.zip`, que contiene `OpenFEMConex.app`). Está previsto que
  vuelva en la 0.30.0.

Los ejecutables no están firmados. En Windows, si aparece SmartScreen, elige
*Más información › Ejecutar de todas formas*; en macOS, clic derecho en la
aplicación › *Abrir* la primera vez.

El programa busca una vez al día si hay una versión más nueva, muestra sus notas y la
descarga si aceptas (**Ayuda › Buscar actualizaciones**; la consulta automática se puede
apagar).

## Instalación desde el código

Requiere Python 3.12 y CalculiX (`ccx`).

```bash
sudo apt install calculix-ccx
```
```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[gui]"
```

[OpenConex](https://github.com/marcel1983/openconex), que aporta el catálogo de
perfiles AISC, los materiales y el formato de proyecto, y Gmsh se instalan como
dependencias. Para usar otro ejecutable de CalculiX defina `OPENFEMCONEX_CCX`.

En Linux, Qt necesita `libxcb-cursor0`.

## Uso

```bash
.venv/bin/openfemconex-gui examples/dg1_2ed_ej_4_7.ocnx
```
```bash
.venv/bin/openfemconex run examples/dg1_2ed_ej_4_7.ocnx --combo LRFD-2
```

Los proyectos son archivos `.ocnx`, el mismo formato de OpenConex. La carpeta
`examples` tiene los ejemplos de la Guía de Diseño 1, casos de placa base con
rigidizadores, pedestal reforzado, llave de cortante y arriostres, y un ejemplo de
cada tipo de conexión (`pernos_pasantes`, `corte_simple`, `placa_extremo`,
`empalmes`, `empalmes_soldados`, `empalmes_angulares`, `empalmes_hss`,
`empalmes_atiezadores`, `apoyo_armadura` y `columna_sobre_viga`). La ayuda del programa (pestaña Ayuda) explica el flujo de trabajo, el
modelo y las verificaciones. Ver también [docs/interfaz.md](docs/interfaz.md).

## Empaquetado

`packaging/openfemconex.spec` arma con PyInstaller una aplicación que incluye
Gmsh y, si está en el sistema, CalculiX.

## Desarrollo

```bash
.venv/bin/pip install -e ".[gui,dev]" && .venv/bin/python -m pytest
```

Las pruebas marcadas `ccx` corren CalculiX y tardan unos minutos; se omiten con
`-m "not ccx"`.

## Participar

No hace falta programar para ayudar. Desde
[Issues](https://github.com/marcel1983/openfemconex/issues/new/choose) puedes:

- aportar un **caso de validación**: un ejemplo con resultado conocido (guía de
  diseño, libro, cálculo a mano u otro programa) que se convierte en prueba
  automática;
- reportar un **error de cálculo** o un **fallo** del programa;
- **solicitar una característica**, por ejemplo un nuevo tipo de conexión.

La [guía paso a paso](https://marcel1983.github.io/#guia) explica cómo descargar, instalar y
reportar. Las preguntas de uso van a
[Discussions](https://github.com/marcel1983/openfemconex/discussions). Para
aportar código, ver [CONTRIBUTING.md](CONTRIBUTING.md).

## Aviso

Herramienta de apoyo. La responsabilidad del diseño corresponde al profesional
que lo firma, que debe verificar los resultados.

## Licencia

[AGPL-3.0-or-later](LICENSE). Usa CalculiX (GPL), Gmsh (GPL), OpenConex (GPL),
Qt for Python (LGPL), VTK y PyVista (BSD/MIT); las licencias GPL-3.0 son
compatibles con la AGPL-3.0 (sección 13). Si ofrece el programa modificado como
servicio en red, debe dar acceso a su código fuente. Las memorias y modelos que
genere con OpenFEMConex son suyos.
