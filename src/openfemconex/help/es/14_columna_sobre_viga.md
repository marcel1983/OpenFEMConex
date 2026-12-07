# Columna apoyada sobre una viga

La **columna sobre viga** apoya una columna W o HSS (rectangular, cuadrada o redonda) en
el ala superior de una viga W, con una placa base apernada al ala o soldada directamente.
Hay cuatro tipos en el diálogo Agregar conexión, en la familia *Columna sobre viga*, uno
por configuración.

Todo es editable: la columna y su orientación, la viga y sus arriostramientos, la placa,
los pernos, la soldadura y los atiezadores. Las verificaciones analíticas son las del
motor de OpenConex (módulo `openconex.connections.column_on_beam.support`), que
OpenFEMConex llama con los datos del proyecto (módulo
`openfemconex.column_on_beam_project`). Normas: AISC 360-22 §J10 y Capítulo J; Manual
AISC 16.ª ed., Partes 7 y 9; Guías de Diseño 9 (torsión) y 13 (atiezadores) de AISC.
Los esquemas de este tema son dibujos propios. Esta versión es solo analítica: el modelo
CalculiX y la columna inclinada llegan en las fases siguientes.

## Configuraciones

![Configuraciones de la columna sobre viga](img/es/cv_configuraciones.png)

| Configuración | Descripción |
|---|---|
| A-1 Placa apernada | La columna se suelda a una placa base apernada al ala superior de la viga. Las filas de pernos quedan a lo largo de la viga, fuera de la columna; al menos dos pernos por fila, a cada lado del alma. |
| A-2 Con atiezadores | A-1 con atiezadores de apoyo a los dos lados del alma bajo la columna (un par bajo el eje o dos pares bajo las caras de la columna). Los atiezadores toman toda la compresión. |
| A-3 Soldada al ala | La columna se suelda directamente al ala, sin placa ni pernos; debe caber sobre el ala. Atiezadores opcionales. |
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
| Disposición | Separación mínima y máxima de los pernos y distancias al borde en la placa y en el ala (§J3.3 a §J3.5), agujeros fuera del filete del alma, columna dentro del ala (A-3), proporciones de los atiezadores |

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

## Cargas y reporte

Casos de carga de servicio con N, V<sub>x</sub>, V<sub>y</sub>, M<sub>x</sub>,
M<sub>y</sub> y T de la columna y el momento de la viga en la columna M<sub>b</sub>
(C<sub>r</sub> de §J10.4). En A-4 con fuerzas propias aparecen N<sub>i</sub> a
T<sub>i</sub> de la columna inferior (en su extremo superior, tracción positiva); si no,
la columna inferior toma las fuerzas de la superior. Las combinaciones ASCE 7 en LRFD o
ASD se generan de sus tipos y se pueden editar. **Análisis › Resolver** calcula todas las
combinaciones y la disposición. El reporte tiene la ficha, los datos, la vista 3D, los
esquemas, la disposición, las cargas y, en cada combinación, las verificaciones con su
traza; al final, el cierre común: resumen, recomendaciones, requisitos de instalación y
alcance. Para sistemas sísmicos, revise ASCE 7 §12.3.3.3 (elementos que soportan
columnas discontinuas); esta versión no aplica AISC 341.

## Validación

Las verificaciones del motor se comprobaron a mano en OpenConex
(`tests/column_on_beam/test_support.py`): soldadura sobre el contorno de W, HSS y tubo
redondo, eje neutro de los pernos, fluencia, aplastamiento y pandeo lateral del alma
(Ec. J10-6 y J10-7), atiezadores como columna y torsión de la viga. La comparación con
los ejemplos de diseño de AISC (§J10) y con un proyecto real queda pendiente.
