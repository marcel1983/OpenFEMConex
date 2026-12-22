# Arriostres en la unión viga-columna

Un **arriostre vertical** llega a la esquina entre una viga y una columna por medio de una
**cartela** soldada a la viga y unida también a la columna. Es el nudo típico de un pórtico
arriostrado. La conexión admite uno o dos arriostres, uno sobre la viga y otro debajo, a un
lado de la columna y en el mismo plano. La fuerza de cada arriostre se reparte entre la viga
y la columna, y cada pieza se verifica con la parte que le toca.

En el diálogo Agregar conexión está en la familia *Arriostres*. Los arriostres que llegan a
una placa base son otro tema (*Arriostres en la placa base*), aunque el extremo del
arriostre y la cartela se verifican con el mismo motor.

El cálculo es analítico: las verificaciones son las del motor de OpenConex
(`openconex.connections.bracing`), que OpenFEMConex llama con los datos del proyecto (módulo
`openfemconex.bracing_project`). El modelo CalculiX de esta conexión todavía no está
disponible. Normas: AISC 360-22 (Capítulos D, E y J), Manual AISC 16.ª ed. (Partes 7, 9, 10,
12 y 13) y Guía de Diseño 29. Los esquemas de este tema son dibujos propios.

## Configuraciones

![Configuraciones](img/es/ar_configuraciones.png)

| Tipo | Cartela a la columna | Viga a la columna (plantilla) |
|---|---|---|
| C-1 | Placa simple soldada a la columna y empernada a la cartela | Placa simple |
| C-2 | Ángulos dobles empernados a la cartela y a la columna | Ángulos dobles |
| C-3 | Filetes en las dos caras de la cartela | Alas soldadas CJP y placa de alma empernada |

El cuarto tipo del diálogo es la unión **al alma de la columna**, que empieza con ángulos
dobles. Todo se puede cambiar después en *Perfiles*: la unión de la viga se elige aparte de
la de las cartelas, y las dos cartelas usan el mismo tipo de unión a la columna.

Con placas simples o ángulos dobles la cartela gira un poco con la viga y la unión a la
columna se comporta como un borde flexible. Con filetes, los dos bordes son rígidos y la
viga debería tener las alas soldadas para que las cartelas no trabajen como refuerzo de una
unión simple.

## Reparto de fuerzas en la cartela

![Reparto de fuerzas](img/es/ar_fuerzas.png)

El programa usa el **método de fuerzas uniformes** (Manual, Parte 13). Con θ el ángulo del
arriostre medido desde la vertical, e<sub>b</sub> la mitad del peralte de la viga y
e<sub>c</sub> la mitad del de la columna (0 si la unión llega a su alma), busca los puntos
de los bordes por los que pueden pasar las fuerzas sin momento, a una distancia α de la
columna y β de la viga:

- α − β tan θ = e<sub>b</sub> tan θ − e<sub>c</sub>
- r = √[(α + e<sub>c</sub>)² + (β + e<sub>b</sub>)²]
- a la viga: cortante H<sub>b</sub> = P α / r y fuerza normal V<sub>b</sub> = P e<sub>b</sub> / r
- a la columna: cortante V<sub>c</sub> = P β / r y fuerza normal H<sub>c</sub> = P e<sub>c</sub> / r

Los centros reales de las uniones, ᾱ y β̄, casi nunca cumplen la primera ecuación. La
diferencia se convierte en un momento: M<sub>b</sub> = V<sub>b</sub> (α − ᾱ) en el borde de
la viga y M<sub>c</sub> = H<sub>c</sub> (β − β̄) en el de la columna. Si la cartela va
empernada a la columna, todo el momento queda en la soldadura a la viga; si va soldada, se
reparte entre los dos bordes con las menores excentricidades. **Para reducir M<sub>b</sub>**
cambie el largo de la cartela sobre la viga o su alto en la columna hasta acercar ᾱ a α: el
reporte da las fuerzas y el momento de cada borde.

La unión de la viga a la columna recibe su propia reacción y lo que le dejan las cartelas:

- cortante V = R − V<sub>b,sup</sub> + V<sub>b,inf</sub>
- fuerza axial T = N + H<sub>b,sup</sub> + H<sub>b,inf</sub>

R es la reacción de la viga, N su fuerza axial más allá de las cartelas, y cada componente
lleva el signo de su arriostre.

**Casos especiales** (datos de cada cartela):

- **Punto de trabajo fuera de los ejes** (caso 1): x desde la cara de la columna e y desde
  el ala de la viga. Con 0 y 0 el arriostre apunta a la esquina. El momento P·e que aparece
  se reparte entre la viga (η) y la columna (1 − η); vacío, η sale de los módulos plásticos.
  El reporte da esos momentos: hay que sumarlos en el diseño de la viga y de la columna.
- **Fracción de V<sub>b</sub> que pasa a la columna** (caso 2): descarga la unión de la viga
  cuando V<sub>b</sub> se suma a una reacción grande. A cambio crece V<sub>c</sub> y aparece
  un momento en el borde de la viga.
- **Cartela unida solo a la viga** (caso 3): quite la marca *Unida a la columna*. La viga
  toma toda la fuerza; al ala de la columna exige una viga con alas CJP, porque su unión
  recibe además un momento.

## Perfiles y materiales

La columna y la viga son perfiles W. *La columna termina en la unión* reduce la resistencia
del alma de la columna a fuerzas concentradas (§J10.2 y §J10.3), porque no hay columna que
ayude por encima. El acero de las cartelas, las placas y los ángulos es uno solo, y el
electrodo sirve para todos los filetes.

## Arriostre

- **HSS o PIPE ranurado y soldado**: la cartela entra en la ranura y se suelda con cuatro
  filetes. La holgura de la ranura (su ancho menos el espesor de la cartela) quita área:
  A<sub>n</sub> = A<sub>g</sub> − 2 t (t<sub>g</sub> + holgura), y el factor U de la Tabla
  D3.1 baja si los filetes son cortos.
- **Ángulo sencillo o doble**: empernado a la cartela por su ala mayor, con una o dos líneas
  de pernos. U es el mayor entre 1 − x̄/l y el valor de la tabla para tres o más pernos.

El **ángulo** se mide desde la horizontal (de 15° a 75°) y la **punta** es la distancia,
sobre el eje del arriostre, desde el punto de trabajo hasta donde empieza el arriostre. Si
la punta está muy cerca, el arriostre choca con la viga, la columna o la placa de la
cartela, y el programa lo marca como error; si está muy lejos, la cartela crece y su franja
a compresión es más larga.

En los ángulos, el programa revisa además la separación y las distancias al borde de los
pernos (§J3.3 a §J3.5) en el arriostre y en la cartela.

## Cartela

El contorno se arma solo: parte del *largo en la viga* y del *alto en la columna* y se cierra
alrededor de la unión del arriostre, con lo que se pida más allá de ella a lo largo y a cada
lado. El *recorte de la esquina* deja espacio a la soldadura de la viga; los filetes
empiezan allí.

- **Sección de Whitmore**: la fuerza se abre a 30° a cada lado de la unión. El ancho cuenta
  solo la parte que cae dentro de la cartela.
- **Pandeo**: con el arriostre a compresión, una franja de ese ancho y de longitud igual al
  promedio de tres líneas hasta los bordes soldados o empernados (Thornton) trabaja como una
  columna con el factor K de los datos (0.65 si no se cambia).
- **Filetes a la viga**: toman cortante, fuerza normal y momento a la vez. La demanda es la
  mayor entre el pico y 1.25 veces el promedio, para que el filete pueda redistribuir.
- **Bordes**: la sección de la cartela junto a cada borde se verifica con la interacción de
  cortante, fuerza normal y momento del Manual (Parte 9).

## Unión de la cartela a la columna

Cada placa o par de ángulos toma V<sub>c</sub> como cortante y H<sub>c</sub> como fuerza
axial. Los pernos (diámetro, grado, agujero, separación vertical y distancia al borde) son
los mismos en las cartelas y en la viga; las filas de cada cartela se piden en su página.

- **Placa simple**: con *a* hasta 3 1/2 in y una línea de pernos es convencional; con más
  distancia o más líneas se calcula como **extendida**.
- **Ángulos dobles**: con H<sub>c</sub> en tracción se verifican el efecto palanca en los
  ángulos y en el ala de la columna, y la tracción combinada con cortante de los pernos.
- **Soldada**: filetes en las dos caras, con M<sub>c</sub> incluido.

*De la viga a la placa o ángulos* fija dónde empiezan sobre (o bajo) el ala de la viga. Si
la cartela no alcanza a cubrir los pernos, el programa lo marca.

## Unión de la viga a la columna

- **Placa simple** o **ángulos dobles**: toman V y T, con las mismas verificaciones que la
  unión de una cartela, más el bloque de corte del alma de la viga por la fuerza axial y el
  espacio en la parte recta del alma.
- **Alas CJP y placa de alma empernada**: las alas toman el momento y la parte axial, y la
  placa el cortante. Se verifican también el ala y el alma de la columna y la zona de panel.
  Solo con esta unión se pide el momento M en las cargas.

## Unión al alma de la columna

En el alma, e<sub>c</sub> = 0: no hay fuerza normal de la cartela a la columna y toda la
componente horizontal del arriostre pasa a la viga. La unión de la viga empuja o tira
entonces del alma de la columna, que se dobla:

- El alma se verifica con **líneas de fluencia** para la fuerza normal de cada unión. Es
  fácil que gobierne con un alma delgada.
- *Unión igual del otro lado* indica que otra conexión igual equilibra la fuerza: el alma ya
  no se dobla y esa verificación no aplica.
- Con ángulos en tracción, si el alma es flexible no se cuenta con el efecto palanca y los
  ángulos necesitan más espesor.
- Con alas CJP, las alas de la viga se sueldan a placas de conexión puestas entre las alas de
  la columna; se pide su espesor y su filete.

El programa revisa que el ala de la viga quepa entre las alas de la columna.

## Estados límite

| Pieza | Verificaciones | Referencia |
|---|---|---|
| Arriostre | Fluencia y rotura en la sección neta efectiva; soldadura y corte de las paredes del HSS; pernos y bloque de corte de los ángulos | §D2, §D3, §J2.4, §J3, §J4 |
| Cartela | Whitmore: fluencia, rotura y pandeo; bloque de corte; corte junto a la soldadura; bordes de la viga y de la columna | §J4; Manual Parte 9 |
| Soldaduras | Filetes a la viga y a la columna con N, V y M; tamaño y longitud mínimos | §J2; Manual Parte 13 |
| Viga | Fluencia, aplastamiento y, entre dos cartelas que empujan, pandeo del alma | §J10.2, §J10.3, §J10.5 |
| Unión a la columna | Pernos, placa o ángulos, bloque de corte de la cartela y del alma de la viga | §J3, §J4; Manual Partes 9 y 10 |
| Columna | Fluencia y aplastamiento del alma, corte del alma, efecto palanca en el ala; líneas de fluencia en el alma | §J10; Manual Parte 9; Guía 29 |
| Disposición | Separaciones, distancias al borde, filetes mínimos y espacio entre las piezas | §J2.2b, §J3.3 a §J3.5 |

Las verificaciones de disposición no dependen de las cargas y aparecen una sola vez, en el
bloque **Disposición de pernos**. Un valor fuera de los límites hace que la conexión no
cumpla.

No se verifican: la resistencia de los arriostres, la viga y la columna como miembros; las
reglas sísmicas de AISC 341 (OCBF y SCBF); ni la fuerza adicional en las cartelas cuando el
pórtico se deforma y abre o cierra el ángulo entre la viga y la columna.

## Cargas y reporte

Casos de servicio con P1 y P2 (fuerza de los arriostres superior e inferior, tracción
positiva), V (reacción de la viga, hacia arriba sobre ella), N (fuerza axial de la viga más
allá de las cartelas, tracción positiva), M (solo con alas CJP) y Vc y Nc (cortante y fuerza
axial de la columna en la unión). Las columnas que no aplican se ocultan. Las combinaciones
ASCE 7 se generan de los tipos de los casos, con el viento y el sismo en los dos sentidos, y
se pueden editar.

El reporte da los datos, la disposición, las cargas, las fuerzas y momentos de cada
borde y las verificaciones de cada combinación con su desarrollo, las recomendaciones para lo que no cumple y las notas de instalación. Se exporta
a HTML, PDF y Word.

## Validación

El motor se comprobó en OpenConex contra los ejemplos 5.1 a 5.7 de la Guía de Diseño 29 de
AISC (`tests/bracing/`): caso general, los tres casos especiales y la unión al alma de la
columna. El reparto de fuerzas y los estados límite comunes coinciden con diferencias de 0.5
a 2 %. El programa es más exigente que la Guía en dos puntos: cuenta solo la parte de la
sección de Whitmore que queda dentro de la cartela, y usa K = 0.65 en vez de 0.50 en el
pandeo. El extremo del HSS ranurado y la disposición se comprobaron con cálculos a mano, y
el equilibrio de cada cartela y del nudo se comprueba en todas las configuraciones.
