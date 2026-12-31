# Columna apoyada sobre una viga

La **columna sobre viga** apoya una columna W o HSS (rectangular, cuadrada o redonda) en
el ala superior de una viga W, con una placa base apernada al ala o soldada directamente.
Hay cinco tipos en el diálogo Agregar conexión, en la familia *Columna sobre viga*, uno
por configuración; el quinto (B-1) apoya la columna sobre una viga HSS rectangular
(sección *Viga HSS*).

Todo es editable: la columna y su orientación, la viga y sus arriostramientos, la placa,
los pernos, la soldadura y los atiezadores. Las verificaciones analíticas son las del
motor de OpenConex (módulo `openconex.connections.column_on_beam.support`), que
OpenFEMConex llama con los datos del proyecto (módulo
`openfemconex.column_on_beam_project`). Normas: AISC 360-22 §J10 y Capítulo J; Manual
AISC 16.ª ed., Partes 7 y 9; Guías de Diseño 9 (torsión) y 13 (atiezadores) de AISC.
Los esquemas de este tema son dibujos propios. La conexión
tiene además un modelo CalculiX y una curva momento-giro opcional. La columna puede llegar inclinada
(sección *Columna inclinada*).

## Configuraciones

![Configuraciones de la columna sobre viga](img/es/cv_configuraciones.png)

| Configuración | Descripción |
|---|---|
| A-1 Placa apernada | La columna se suelda a una placa base apernada al ala superior de la viga. Las filas de pernos quedan a lo largo de la viga, fuera de la columna; al menos dos pernos por fila, a cada lado del alma. |
| A-2 Con atiezadores | A-1 con atiezadores de apoyo a los dos lados del alma bajo la columna (un par bajo el eje o dos pares bajo las caras de la columna). Los atiezadores toman toda la compresión. |
| A-3 Soldada al ala | La columna se suelda directamente al ala, sin placa ni pernos; debe caber sobre el ala. Atiezadores opcionales. |
| B-1 Sobre viga HSS | La columna se suelda a la cara superior de una viga HSS rectangular o cuadrada, directamente o con una placa de apoyo soldada al tubo. Sin pernos (no hay acceso al interior del tubo). Vea *Viga HSS*. |
| A-4 Arriba y abajo | La viga pasa entre una columna superior y una inferior, cada una con la misma placa y pernos en su ala. Se agrega el pandeo del alma por compresión de las dos alas (§J10.5); los atiezadores de altura completa lo evitan. |

## Cómo viaja la fuerza

![Camino de las fuerzas](img/es/cv_fuerzas.png)

Ejes de la viga: x a lo largo de la viga, y a lo ancho y z hacia arriba, con el origen en
la cara superior del ala, sobre el alma. Las cargas son las del extremo de la columna en
la cara superior de la placa (o del ala en A-3): N (tracción positiva), V<sub>x</sub>,
V<sub>y</sub>, M<sub>x</sub> (alrededor del eje de la viga), M<sub>y</sub> (en el plano
de la viga) y T (torsión de la columna).

- **Soldadura de la columna.** Grupo de soldadura elástico sobre el contorno de la
  columna (alas y alma de una W, el perímetro de un HSS), con k<sub>ds</sub> = 1. Con el
  extremo cepillado (§J1.4, §M2.6) la compresión pasa por contacto (aplastamiento §J7) y
  la soldadura toma solo la tracción y el corte. Una CJP iguala al metal base.
- **Pernos.** La tracción de cada fila sale del eje neutro elástico de la Parte 7 del
  Manual, con la zona en contacto igual al traslape de la placa con el ala; M<sub>x</sub>
  se reparte entre las columnas de pernos. Efecto palanca de la Parte 9 en la placa
  (desde la cara de la columna) y en el ala de la viga (desde el alma). Corte, interacción,
  deslizamiento, aplastamiento y desgarro en las dos placas.
- **Placa en voladizo.** La parte de la columna fuera del ancho del ala carga la placa en
  voladizo desde el borde del ala (§J4.5).
- **Viga.** Bajo la tracción de los pernos, flexión local del ala y fluencia del alma
  (§J10.1, §J10.2). Bajo la compresión del contacto, fluencia local, aplastamiento y
  pandeo lateral del alma (§J10.2 a §J10.4); con columna abajo, pandeo del alma por
  compresión (§J10.5). El largo cargado l<sub>b</sub> es el contacto, sin pasar del largo
  de la columna más dos espesores de placa.
- **Atiezadores de apoyo.** Con atiezadores, toman toda la compresión como columna con
  25 t<sub>w</sub> de alma (12 t<sub>w</sub> en un extremo de la viga) y L<sub>c</sub> =
  0.75 h (§J10.8, §J4.4), aplastan contra el ala (§J7) y se sueldan al alma; las
  verificaciones del alma bajo compresión no aplican. Proporciones según §J10.8 y la
  Guía de Diseño 13.
- **Torsión de la viga.** El par M<sub>x</sub> + e N − (d/2) V<sub>y</sub> y la fuerza
  lateral V<sub>y</sub> flexionan las alas entre las restricciones a torsión (analogía
  de la Guía de Diseño 9). Con torsión y sin restricciones declaradas, la verificación
  no cumple.

## Estados límite

| Elemento | Verificaciones |
|---|---|
| Soldadura | Filete de la columna (§J2.4, método elástico); aplastamiento del extremo cepillado (§J7) |
| Pernos | Tracción con la Parte 7 (§J3.6), corte (§J3.6), interacción (§J3.7), deslizamiento si es crítico (§J3.9), aplastamiento y desgarro en la placa y en el ala (§J3.11) |
| Placa | Palanca (Parte 9), voladizo fuera del ala (§J4.5) |
| Viga | Palanca y flexión local del ala (§J10.1), fluencia del alma a tracción y a compresión (§J10.2), aplastamiento (§J10.3), pandeo lateral (§J10.4), pandeo por compresión (§J10.5, A-4), torsión (Guía de Diseño 9) |
| Atiezadores | Compresión como columna (§J10.8, §J4.4), aplastamiento (§J7), soldadura al alma, ancho y espesor mínimos (§J10.8) |
| Disposición | Separación mínima y máxima de los pernos y distancias al borde en la placa y en el ala (§J3.4 a §J3.6), agujeros fuera del filete del alma, columna dentro del ala (A-3), proporciones de los atiezadores |

La disposición va en un bloque propio que no depende de las cargas; un valor fuera de
los mínimos se marca como error en la tabla y en el reporte. El veredicto de cada
combinación es el peor de todas sus verificaciones: si una no cumple, la conexión no
cumple (cuando llegue el modelo CalculiX, el peor entre el FEM y el analítico).

## Datos

### Perfiles

Configuración; columna (W, HSS o PIPE del catálogo AISC) y su orientación (*alma a lo
largo de la viga*, con las alas cruzando la viga, o *girada 90°*); acero de la columna
(vacío: A992 en W, A500 Gr. C en HSS); en A-4, la columna inferior (vacía: la misma) y
si tiene fuerzas propias; viga y su acero; excentricidad del eje de la columna al alma
(a lo ancho, y) y si el extremo de la columna está cepillado.

### Viga

Distancia del eje de la columna al extremo de la viga (vacía: en el vano; cerca del
extremo cambian §J10.1 a §J10.3 y el ancho de alma de los atiezadores). Alas
arriostradas lateralmente en la columna (sin pandeo lateral del alma) o largo no
arriostrado l y si el ala cargada está restringida al giro (Ec. J10-6 o J10-7).
Distancia entre las restricciones a torsión a cada lado de la columna y la posición de
la columna entre ellas (vacía: al centro).

### Placa y pernos

Largo (a lo largo de la viga), ancho y espesor de la placa base; acero de las placas y
atiezadores. Pernos: diámetro, grado, rosca, agujero, filas a lo largo de la viga y su
paso, pernos por fila y gramil; con deslizamiento crítico se agrega esa verificación con
la pretensión de la Tabla J3.1 y superficie clase A. La placa debe contener la columna,
los pernos deben quedar fuera de la columna a lo largo de la viga y los agujeros del ala
fuera del filete con el alma.

### Soldadura

Filete alrededor de la columna (tamaño y electrodo) o CJP.

### Atiezadores

Siempre en A-2, opcionales en A-3 y A-4. Pares (uno bajo el eje de la columna o dos bajo
sus caras), ancho de cada atiezador desde el alma, espesor, recorte de la esquina,
filete al alma (en las dos caras; vacío: no se verifica) y si son de altura completa.

## Columna inclinada

En *Perfiles*, la inclinación de la columna con la vertical vista en las dos elevaciones:
x-z (a lo largo de la viga, positiva hacia +x) e y-z (a lo ancho, positiva hacia +y), la
misma convención de la columna inclinada de la placa base. Hasta 30° por eje; no se
combina con A-4.

- **Cargas en ejes de la columna**: N a lo largo de su eje (tracción positiva), V<sub>x</sub>
  y V<sub>y</sub> perpendiculares a él, M<sub>x</sub> y M<sub>y</sub> alrededor de esos
  ejes y T alrededor del eje, en el punto donde el eje corta la cara superior de la placa.
  El programa las proyecta a los ejes de la viga: una compresión de una columna inclinada
  da un cortante horizontal en la placa y los pernos.
- **Huella**: la columna conserva su sección perpendicular al eje, así que su corte con la
  placa se estira (1/cos del ángulo en cada dirección). Las verificaciones analíticas
  usan esa huella: soldadura, apoyo en el alma, placa y atiezadores.
- **Soldadura**: la unión en T es oblicua. Un filete de lados iguales tiene la garganta
  w cos(ψ/2) del lado agudo y w sin(ψ/2) del obtuso (ψ, el ángulo diedro agudo entre la
  pared y la placa). En una W, con filete en las dos caras, se toma la media; en un HSS,
  soldado por fuera, la menor. ψ debe ser al menos 60° para que la junta sea precalificada
  (AWS D1.1), lo que limita la inclinación.
- **Modelo CalculiX**: la columna es el prisma de la huella cizallado a lo largo del eje,
  de modo que su sección perpendicular es la real; la carga va en la cabeza, sobre el eje
  inclinado.

## Viga HSS

![Columna sobre viga HSS](img/es/cv_viga_hss.png)

Configuración B-1: la viga es un HSS rectangular o cuadrado del catálogo (en *Perfiles*,
*Viga*), con la cara superior de ancho B, alto H y pared t. La columna (W, HSS
rectangular o redondo, vertical o inclinada) va centrada sobre el tubo y se suelda:

- **directamente a la cara del tubo**: su ancho no puede pasar de B; o
- **a una placa de apoyo** (página *Placa de apoyo*: largo, ancho, espesor, acero y filete
  de la placa al tubo). La placa se suelda al tubo en todo su contorno: con filetes donde
  sus bordes quedan sobre la parte plana de la cara (B − 4t) y con biseles abocinados en
  las esquinas del tubo cuando llega a ellas (Tabla J2.2, R = 2t).

Cómo lo calcula el programa (motor `openconex.connections.column_on_beam.hss_beam`):

1. **Rama equivalente**. La cara del tubo se trata como una unión en T de AISC 360-22
   con la huella de la columna como rama: B<sub>b</sub> a lo ancho y
   H<sub>b</sub> a lo largo de la viga, β = B<sub>b</sub>/B y η = H<sub>b</sub>/B. Con
   placa, la huella se reparte 1:1 en el espesor de la placa (hasta la placa y el ancho
   del tubo). Una columna W es una rama rectangular de la misma huella; una redonda, una
   cuadrada de lado D con las resistencias de la cara multiplicadas por π/4 (Guía de
   Diseño 3 de CIDECT). La 360-22 ya no trae en la Tabla K3.2 esta unión con carga
   axial (remite al Capítulo J y a la Parte 9 del Manual) y en la Tabla K4.2 deja solo
   las Ec. K4-6 a K4-8. Por eso la plastificación de la cara, el punzonamiento y la
   fluencia de la columna por reparto desigual usan las ecuaciones de la 360-16, que son
   los modelos de la Tabla C-K1.1 del Comentario de la 360-22; las paredes laterales
   con N usan §J10.2 y §J10.3 con dos almas, k = 1.5t y d = H − 3t.
2. **N de la columna** (normal a la cara): plastificación de la cara si β ≤ 0.85;
   punzonamiento si 0.85 < β ≤ 1 − 1/γ (γ = B/2t); paredes laterales (fluencia y, en
   compresión, aplastamiento) y fluencia de la columna por reparto desigual (solo la
   parte eficaz b<sub>eoi</sub> de las paredes que cruzan la viga) si β > 0.85. Entre
   β = 0.85 y 1 la plastificación se interpola hasta la resistencia de las paredes
   laterales.
3. **Momentos**: M<sub>y</sub> (en el plano de la viga) y M<sub>x</sub> (alrededor de su
   eje): paredes laterales (Ec. K4-8 y K4-6) y distorsión del tubo bajo M<sub>x</sub>
   (Ec. K4-7, φ = 0.95) de la 360-22, plastificación de la cara y fluencia de la columna
   de la 360-16 (Comentario C-K1.1), e interacción (Ec. K4-9) P<sub>r</sub>/P<sub>c</sub> + M<sub>ip</sub>/M<sub>c,ip</sub>
   + M<sub>op</sub>/M<sub>c,op</sub> ≤ 1.
4. **Q<sub>f</sub>** (§K1.3) con la cara comprimida y U del momento M<sub>b</sub> y la
   fuerza axial N<sub>b</sub> de la viga en la columna (columnas Mb y Nb de *Cargas*).
5. **Soldadura de la columna**: grupo elástico sobre su contorno; soldada directamente,
   una columna HSS rectangular cuenta solo el largo eficaz de §K5 (2H<sub>b</sub> +
   2b<sub>eoi</sub>).
6. **Viga en la unión**: flexión M<sub>b</sub> + M<sub>y</sub>/2, cortante y torsión
   completa M<sub>x</sub> − (H/2) V<sub>y</sub> sobre la sección del tubo (§H1.1, §H3.2).
7. **Disposición**: límites de las Tablas K3.2A y K4.2A (B/t y H/t ≤ 35, 0.5 ≤ H/B ≤ 2, β ≥ 0.25, F<sub>y</sub> ≤
   52 ksi, F<sub>y</sub>/F<sub>u</sub> ≤ 0.8 salvo A500) y, con la distancia al extremo,
   la Ec. K1-7.

El modelo CalculiX representa el tubo con esquinas vivas (un hexaedro por pared); con placa,
la placa apoya en la cara por contacto y se ata al tubo en la línea de su soldadura, que se
verifica como la de la columna. La curva momento-giro es la misma de las otras
configuraciones. Validación: fórmulas de las tablas con cálculos manuales y comparación
con el modelo CalculiX (las soldaduras quedan dentro de un 10 %); sin ejemplo publicado.

## Cargas y reporte

Casos de carga de servicio con N, V<sub>x</sub>, V<sub>y</sub>, M<sub>x</sub>,
M<sub>y</sub> y T de la columna y el momento de la viga en la columna M<sub>b</sub>
(C<sub>r</sub> de §J10.4). En A-4 con fuerzas propias aparecen N<sub>i</sub> a
T<sub>i</sub> de la columna inferior (en su extremo superior, tracción positiva); si no,
la columna inferior toma las fuerzas de la superior. Las combinaciones ASCE 7 en LRFD o
ASD se generan de sus tipos y se pueden editar. **Análisis › Resolver** calcula todas las
combinaciones y la disposición, y resuelve con CalculiX las combinaciones marcadas en
*Cargas* (y las curvas momento-giro, si se piden en *Identificación*). El reporte tiene la
ficha, los datos, la vista 3D, los esquemas, la disposición, las cargas y, en cada
combinación, primero el modelo CalculiX (resultados, figuras y verificaciones con sus
demandas) y luego las verificaciones analíticas con su traza; al final, el cierre común: resumen, recomendaciones, requisitos de instalación y
alcance. Para sistemas sísmicos, revise ASCE 7 §12.3.3.3 (elementos que soportan
columnas discontinuas); esta versión no aplica AISC 341.

## Modelo CalculiX

El modelo reproduce la junta con un tramo de cada miembro:

- **Viga**: alas y alma de la W en hexaedros C3D8I (un elemento en el espesor), una vez y
  media su alto a cada lado de la columna; más allá de medio alto de la placa, elástica.
  Sus dos extremos están empotrados. Los **atiezadores** comparten los nudos del alma y
  de las alas (soldados en todo su largo).
- **Placa base** (A-1, A-2, A-4): apoyada en el ala por **contacto** nudo a superficie,
  sin fricción (ley lineal): la compresión pasa por contacto, como en el diseño
  analítico, y la placa se separa del ala donde la tracción la abre. En A-4, otra placa
  bajo el ala inferior.
- **Pernos**: un resorte axial E A<sub>b</sub>/agarre entre el acero de la placa y el
  del ala bajo la cabeza y la tuerca, alrededor de sus agujeros, y dos al corte con la rigidez de la Parte 7. Ajustados sin
  pretensión: la tracción del modelo incluye la palanca.
- **Columna**: una vez y media su mayor dimensión, plástica cerca de la placa. Su
  **soldadura** a la placa (o al ala en A-3) son resortes rígidos entre los nudos del
  extremo de la columna y los de la placa, agrupados en estaciones a lo largo del
  contorno soldado (todo alrededor de una W; el exterior de un HSS). Para la
  verificación, la fuerza por unidad de largo de las estaciones de cada elemento de la
  sección (un ala con sus dos caras, el alma, una pared) se reemplaza por su recta de
  mejor ajuste: la distribución lineal del método elástico, sin el pico local sobre el
  alma de la viga, que un filete redistribuye. El reporte da también ese pico.
- **Columna redonda** (HSS o PIPE): su malla es polar, con un elemento en el espesor y al
  menos 32 alrededor, y no coincide con la de la placa. Cada nudo de su extremo se ata al
  punto de la cara de la placa (o del ala, o del tubo) que tiene debajo, cuyo
  desplazamiento se interpola entre los cuatro nudos del elemento. Inclinada, se apoya en
  la elipse de su corte, mientras que el diseño analítico conserva el círculo de diámetro
  D. En la soldadura, la fuerza por unidad de largo se ajusta alrededor del tubo con una
  constante, cos θ y sen θ (la distribución lineal del método elástico) y cos 2θ y sen 2θ
  (las zonas del tubo sobre el alma de la viga, más rígidas, toman más), y se verifica el
  punto más cargado. Si la huella se sale de la placa o del ala, el modelo no se resuelve
  y el programa lo avisa.
- **Cargas**: la cabeza de la columna es una sección rígida cargada en su eje con las
  fuerzas de la combinación y los momentos que dan M<sub>x</sub> y M<sub>y</sub> en la
  cara de la placa. En A-4, la cabeza inferior de la columna de abajo con sus fuerzas
  (o las de la columna de arriba).

Con las demandas del modelo se verifican la **tracción del perno más cargado** con su
cortante (F'<sub>nt</sub> de §J3.7), el cortante del perno más exigido, la soldadura de
la columna (resistencia direccional de §J2.4; con el extremo cepillado la compresión va
por contacto), la deformación plástica de la viga, la columna, las placas y los
atiezadores (límite del 5 %) y que el modelo llegue a toda la carga. Como en todas las
conexiones, gobierna el mayor entre el FEM y el analítico: si uno no cumple, la conexión
no cumple.

## Curva momento-giro

Opcional (*Identificación*): un modelo CalculiX más por eje, con la misma malla, en el
que la cabeza de la columna gira alrededor del eje y (M<sub>y</sub>, en el plano de la
viga), del eje x (M<sub>x</sub>) o de los dos, sin otras fuerzas ni factores, hasta una
vez y media el giro elástico de la columna con M<sub>p</sub> más 0.03 rad. La curva da:

- **M<sub>u</sub>**: el momento con la rotura del primer perno (cuando su tracción llega
  a F<sub>nt</sub> A<sub>b</sub>; se marca, no se modela) o el mayor de la curva, frente
  a **M<sub>p</sub> = F<sub>y</sub> Z** de la columna.
- **K<sub>i</sub>**: la rigidez inicial de la junta, secante a M<sub>p</sub>/3, sin la
  flexión elástica del tramo de columna del modelo, y K<sub>i</sub>·L/EI. Sirve como
  resorte de giro del apoyo en el modelo de la estructura.

**Análisis › Curva M-θ** las muestra; el reporte las pone después de las combinaciones.

## Validación

Las verificaciones del motor se comprobaron a mano en OpenConex
(`tests/column_on_beam/test_support.py`): soldadura sobre el contorno de W, HSS y tubo
redondo, eje neutro de los pernos, fluencia, aplastamiento y pandeo lateral del alma
(Ec. J10-6 y J10-7), atiezadores como columna y torsión de la viga. El modelo CalculiX
se comparó con el diseño analítico en las plantillas (W10X49 sobre W18X50, placa de
1 in, 4 pernos de 3/4 in): con N = 150 kN de tracción y M<sub>y</sub> = 30 kN·m, el
perno más cargado da 108 kN en el FEM y 83 kN en el analítico con palanca (el FEM
gobierna); con atiezadores (A-2) 91 kN frente a 87 kN; la soldadura de la columna,
390 N/mm frente a 377 N/mm. Columna inclinada 20° (A-1, compresión de 300 kN en su
eje): cortante horizontal de 103 kN en la placa; cortante del perno más cargado 29 kN en
el FEM y 26 kN en el analítico, y la fuerza total de la soldadura del modelo igual a la
carga proyectada. La comparación con los ejemplos de diseño de AISC (§J10) y
con un proyecto real queda pendiente.
