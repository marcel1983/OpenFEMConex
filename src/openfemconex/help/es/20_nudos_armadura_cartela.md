# Nudos de armadura con cartela

En muchas armaduras las diagonales y los montantes no se sueldan directamente al cordón: llegan a
una **cartela**, una placa en el plano de la armadura, y la cartela se une a un **cordón** que pasa
continuo o se empalma en ella. La cartela recoge las fuerzas de las barras, las equilibra entre sí y entrega al cordón
solo lo que sobra.

En el diálogo Agregar conexión los tres tipos (cordón de dos ángulos, de perfil T y de tubo HSS) y
los dos apoyos de armadura con cartela (sobre un asiento y contra una columna) están en la familia
*Nudos de armadura*. Los tubos soldados sin cartela son otro tema (*Nudos de
armadura HSS*), igual que el apoyo con una placa empernada (*Apoyo de armadura en columna*).

El cálculo analítico es del motor de OpenConex
(`openconex.connections.truss`: `gusset_joint`, `chord_splice`, `seat` y `column_gusset`), que OpenFEMConex llama con los datos del proyecto
(módulos `gusset_joint_project` y `truss_end_project`). Un **modelo CalculiX** (módulos `gj_mesh` y `gj_fem`)
resuelve además el nudo completo, el cordón empalmado (`gj_splice_fem`) y los apoyos sobre un asiento
(`gj_seat_fem`) y contra una columna (`gj_column_fem`), y en el veredicto rige el mayor de los dos.
Normas: AISC 360-22, Manual de AISC 16.ª ed. y Guías de Diseño 24 (2.ª ed.) y 29 de AISC. Los
esquemas de este tema son dibujos propios.

## Configuraciones

![Configuraciones](img/es/gj_configuraciones.png)

| Tipo | Barras |
|---|---|
| K | Dos diagonales, una a cada lado |
| N | Un montante y una diagonal, que se inclina a la derecha o a la izquierda |
| KT | Dos diagonales y un montante entre ellas |
| T | Un montante |

El **ángulo** es el que forman los ejes de la diagonal y del cordón, de 15° a 90°. Con menos de 30°
el programa calcula el nudo y avisa: la cartela resulta larga y su soldadura es difícil de
alcanzar. El montante siempre va a 90°.

Si el nudo real tiene las barras debajo del cordón, gírelo: el lado de la cartela es siempre el de
arriba en el programa.

## Cordón

![Tipos de cordón](img/es/gj_cordon.png)

- **Dos ángulos (2L)** espalda con espalda, con la cartela entre las alas verticales. Con ángulos
  de alas desiguales van contra la cartela las mayores, salvo que se marque *alas menores contra
  la cartela*.
- **Perfil T (WT, MT o ST)**, con la cartela en el plano de su alma.
- **HSS cuadrado o rectangular**, con la cartela en el centro de una cara. El lado mayor va en el
  plano de la armadura, salvo que se marque lo contrario. El cordón redondo no está incluido.

Sin acero elegido se toma A572 Gr. 50 en ángulos, A992 en perfiles T y A500 Gr. C en HSS.

El programa revisa la **sección del cordón a cada lado del nudo** con su fuerza axial y su momento,
el cortante y, en un 2L empernado, la sección neta. El pandeo del cordón entre nudos es parte del
diseño de la armadura.

En un cordón HSS cuentan además los límites con que la Guía de Diseño 24 da la resistencia de su
cara: B/t hasta 40 y F<sub>y</sub> hasta 52 ksi. Fuera de ellos el nudo no cumple. Si el tubo
**termina cerca del nudo**, dé la distancia de la cartela a su extremo abierto.

## Unión de la cartela al cordón

- **2L soldado**: filetes en las puntas de las alas, por los dos lados de la cartela. Con el largo
  vacío corren por todo el borde. Un filete en los talones baja mucho el esfuerzo que deja el
  momento de la cartela. Para soldar las puntas, la cartela debe sobresalir de las alas; para
  soldar los talones, quedar algo hundida o a ras.
- **2L empernado**: pernos que atraviesan las dos alas y la cartela, en doble corte.
- **T**: la cartela va a tope con el borde del alma. Con la garganta vacía la soldadura es de
  penetración completa (CJP) y no se verifica; si no, dé la garganta efectiva.
- **HSS**: un filete a cada lado de la cartela, en todo su largo. El momento de la cartela dobla
  la cara del tubo, que es flexible, y es lo que más suele gobernar. Con *la cartela atraviesa el
  tubo* se duplica la resistencia a la fuerza perpendicular, pero **no** la del momento, porque no
  hay un valor publicado.

**Si la unión al cordón no cumple, alargue la cartela** antes de aumentar la soldadura: el esfuerzo
del momento baja con el cuadrado de su largo.

## Barras

![Uniones de las barras](img/es/gj_barras.png)

Cada barra se elige por separado:

| Barra | Unión |
|---|---|
| Ángulo doble o sencillo, soldado | Filetes en el talón y en la punta del ala, y uno transversal si se pide |
| Ángulo doble o sencillo, empernado | Una o dos líneas de pernos en el ala mayor |
| HSS o PIPE ranurado | La cartela entra en la ranura del tubo, con cuatro filetes |
| HSS o PIPE empernado | Una placa soldada en la ranura del tubo y empernada a un lado de la cartela |

La diagonal derecha repite todos los datos de la izquierda, salvo el ángulo, mientras esté marcada
*Igual a la diagonal izquierda*. Al quitar la marca se copian sus datos.

En los ángulos soldados conviene que el filete del **talón** sea más largo que el de la punta: el
centroide del ángulo está más cerca del talón y por ahí pasa la mayor parte de la fuerza. La
excentricidad que queda no se cuenta (§J1.7, carga estática). Con un ángulo **sencillo** hay
también una excentricidad fuera del plano de la cartela, que el programa avisa y no calcula.

El programa revisa, en cada barra, su fluencia y su rotura con el rezago de corte, los filetes o
los pernos, el bloque de corte y el metal base. **Los pernos más juntos que 2⅔ diámetros o más
cerca del borde que la Tabla J3.4 son un error**: el nudo no cumple aunque la resistencia alcance.

## Tamaño y posición de la cartela

![Geometría del nudo](img/es/gj_geometria.png)

Con los datos de geometría vacíos el programa da el tamaño:

1. Acerca cada barra al nudo hasta que deja la **holgura** pedida con el cordón y con sus vecinas.
   Si el montante choca con una diagonal, se aleja el montante; si chocan dos diagonales, se alejan
   las dos por igual.
2. Lleva los **bordes** de la cartela en el cordón hasta debajo de las uniones de las barras, y
   más allá de los pernos si el cordón es un 2L empernado.
3. Cierra el **contorno** alrededor de las uniones, con lo que se pide más allá de cada una y a sus
   lados.

Las medidas se redondean a 1/4 in o a 5 mm. Para fijar una, escríbala: *del nudo a la punta de la
barra* o el borde izquierdo o derecho. Cada página muestra la geometría que resulta, y la vista 3D
se actualiza con cada cambio.

Si una medida escrita hace que dos barras choquen, que una llegue al cordón o que una unión se
salga de la cartela, es un error y el nudo no cumple.

## Cómo viaja la fuerza

La cartela entrega al cordón la **resultante** de las barras: una fuerza a lo largo del cordón, otra
perpendicular a él y un momento. La fuerza que el cordón ya traía pasa por él y no por la cartela.

El momento aparece aunque los ejes se crucen en el nudo, porque el nudo está en el eje del cordón y
la soldadura o los pernos, en el borde de la cartela. Es la fuerza a lo largo del cordón por esa
distancia. En un nudo K con una diagonal en tracción y la otra en compresión las dos componentes a
lo largo del cordón se suman, y ese momento es grande.

Si los ejes **no** se cruzan en el eje del cordón, hay otro momento más:

- *Excentricidad: del nudo al cruce de los ejes* mueve el eje de una barra a lo largo del cordón.
- *Del borde de la cartela al nudo* mueve el nudo hacia dentro o hacia fuera del cordón. Es
  frecuente ponerlo en la línea de pernos o de gramil del cordón, en lugar de su eje.

El momento de esas excentricidades entra en la cartela y en su unión, y la mitad va al cordón a cada
lado del nudo. Cuanto más cerca queden los ejes de cruzarse en un punto, más ligero sale el nudo.

## Estados límite de la cartela

![Secciones de la cartela](img/es/gj_cartela.png)

| Verificación | Qué revisa | Referencia |
|---|---|---|
| Whitmore: fluencia y rotura | El ancho que toma la fuerza de cada barra, abriéndose 30° desde el inicio de su unión | §J4.1; Manual, Parte 9 |
| Whitmore: pandeo | La franja sin apoyo entre la barra comprimida y el cordón, con K = 0.65 | §J4.4; Guía 29 |
| Plano parcial de corte | El plano junto a una diagonal comprimida, a lo largo del cordón o de la barra vecina | NCHRP 12-84 |
| Entre las barras | La sección de la cartela entre dos barras, con fuerza axial, cortante y momento, y el pandeo de su borde libre | Manual, Ec. 9-1; Guía 29 |
| A lo largo del cordón | El borde de la cartela con fuerza axial, cortante y momento; en un cordón empernado, también la rotura por los agujeros | Manual, Ec. 9-1; §J4.2 |
| Unión al cordón | Filetes, pernos o garganta, y el metal base del cordón | §J2.4, §J3, §J4 |
| Cara del cordón HSS | Plastificación por la fuerza y por el momento, sumadas, y corte de la pared | Guía 24; §J4.2 |

**El plano parcial de corte no está en AISC 360-22 con ese nombre.** Viene de los ensayos de
cartelas de puentes del proyecto NCHRP 12-84: en una cartela compacta, la zona junto a una diagonal
comprimida puede fluir por corte antes de que pandee la sección de Whitmore. El programa usa
0.60 F<sub>y</sub> L t / cos θ con los factores de compresión de AISC (φ = 0.90, Ω = 1.67). Es una
decisión del programa: **cuenta en el veredicto**, y el reporte lo dice.

**Qué cambiar si no cumple.** Cada verificación que falla trae su recomendación. Además, el reporte
busca qué cambios hacen cumplir el nudo en todas las combinaciones: una cartela más gruesa, una
más larga, más soldadura o pernos en el cordón, o un cordón de más espesor. Si ninguno alcanza por
sí solo, busca una combinación de ellos. Si no aparece ninguna, hace falta otra barra u otro
cordón.

## Cordón empalmado en el nudo

![Cordón empalmado: sección en el corte](img/es/gj_empalme.png)

Con *Cordón empalmado en la cartela* marcado, en la página *Empalme del cordón*, el cordón se corta en
el nudo y la cartela lo une. Sirve para cordones 2L y T; un cordón HSS se empalma fuera del nudo, con
los empalmes de HSS. Los dos tramos pueden ser de perfiles distintos y tener **pendiente**, como en
una cumbrera o un cordón quebrado.

**La cartela sola trabaja mal en el corte.** Toma toda la fuerza que pasa de un lado al otro, pero esa
fuerza va por el eje del cordón, cerca de su borde. La cartela queda con tracción y flexión a la vez, y
el esfuerzo en el borde es varias veces el promedio. Una cartela más gruesa ayuda poco, porque la
excentricidad no cambia.

La **placa bajo las alas** es opcional. Une las alas salientes de los dos tramos, empernada o soldada,
y baja el centro de la sección hasta cerca de la fuerza. En la figura, el esfuerzo mayor de la cartela
pasa de 419 a 154 MPa. Si la quita, el programa lo avisa y verifica la cartela sola.

Cómo calcula el corte:

1. Corta el nudo y suma todo lo que hay a un lado: el cordón y las barras. Una barra que cruza el corte
   se cuenta en el lado más desfavorable.
2. Toma la cartela y la placa como **una sola sección elástica**, con esa fuerza N y su momento M:
   σ = N/A − M (w − w<sub>c</sub>)/I.
3. Compara el esfuerzo en los bordes con la fluencia o, a compresión, con el pandeo entre los primeros
   sujetadores; y la sección neta con la rotura.
4. La placa se lleva su parte de la fuerza por las alas. Lo demás, con el momento que queda, entra a la
   cartela por las alas verticales o el alma de cada tramo.

**Este método no está en AISC 360-22.** Es el del proyecto NCHRP 12-84 para cartelas de puentes, con las
resistencias de AISC, y el reporte lo dice. No se cuenta el contacto entre los dos tramos, aunque estén
a tope.

Si las caras de los dos tramos quedan a distinta altura (*Desfase entre los talones*), el programa pone
un **relleno**. Con más de 1/4 in reduce la resistencia de los pernos, salvo que el relleno siga más
allá de la placa (§J5.2). Con pendientes distintas la placa va doblada en el corte, y el quiebre tira
de sus pernos.

| Verificación | Qué revisa | Referencia |
|---|---|---|
| Corte del cordón | Esfuerzo y rotura de la cartela y de la placa, y corte de la cartela | NCHRP 12-84; §J4 |
| Cada tramo a la cartela | Filetes, soldadura del alma o pernos, bloque de corte y metal base | §J2.4, §J3, §J4 |
| Cada tramo a la placa | Pernos o filetes, bloque de corte y la fuerza que pueden dar las alas | §J2.4, §J3, §J4, §J5.2 |
| Cada tramo | Fuerza axial con momento, corte y rotura con rezago de corte | §H1.1, §G3, §D2 |

## Apoyo sobre un asiento

![Apoyo sobre un asiento: reacción y excentricidad](img/es/gj_asiento.png)

El tipo *Apoyo de armadura sobre un asiento* es el extremo de la armadura: una diagonal, o un montante y
una diagonal, con su cartela, y el cordón que apoya. El cordón **termina a la izquierda** del nudo.

- **Cordón inferior**: apoya por la cara opuesta a la cartela. El asiento puede ir bajo el nudo.
- **Cordón superior**, con la armadura colgada: apoya por la cara de la cartela, así que el asiento
  empieza donde la cartela termina, y siempre lleva una placa soldada al cordón.

La **reacción** R y la fuerza horizontal H no se dan: salen del equilibrio de las barras y del cordón.
La reacción va en el centro del asiento. **Si el asiento no queda bajo el nudo, la reacción dobla el
cordón** con el momento R·e, al que se suma el de H por su distancia al eje. Lo toma todo el cordón,
salvo que se dé una parte a la diagonal; entonces la diagonal se verifica con ella.

El asiento puede ser:

- **Fijo**: H pasa por los pernos o los anclajes.
- **Deslizante**: con ranuras largas, para que la armadura se dilate. Solo pasa fricción. Si H es mayor
  que μR no cumple; si μR es mayor que H, el programa usa μR. Una H de menos de 1 % de la mayor fuerza
  se toma como redondeo de los datos. Los pernos siguen tomando el levantamiento.

Sobre el asiento, las alas verticales, el alma o las paredes del cordón se verifican como el alma de una
viga en su apoyo. La franja de la cartela sobre el asiento se verifica al pandeo con K = 1.2, porque
nada la sujeta arriba. Si no alcanzan, agregue **rigidizadores**: un par, a los lados de la cartela.

| Apoya sobre | Qué se verifica debajo |
|---|---|
| Placa superior de una columna W o HSS | Pared de la columna, su filete, y la placa con levantamiento |
| Ala de una viga W | Alma bajo la reacción; alma y ala con levantamiento |
| Concreto | Presión (§J8), flexión de la placa o de las alas, y anclajes con cabeza (ACI 318-19 Capítulo 17) |

Los anclajes solo se verifican con combinaciones **LRFD**. Con ASD el nudo no cumple y el reporte lo
dice. La columna, la viga y el pedestal no se verifican como elementos. En una viga transversal a la
armadura use dos filas de pernos, una a cada lado de su alma.

Un cordón HSS necesita la placa de apoyo más ancha que el tubo, con los pernos fuera de él, y el
extremo abierto lejos de la cartela (límite de la Guía de Diseño 24).

## Apoyo contra una columna

![Apoyo contra una columna: fuerzas en el borde](img/es/gj_columna.png)

En el tipo *Apoyo de armadura contra una columna* el cordón y una o dos diagonales llegan a una cartela
unida al **ala** o al **alma** de una columna W, sin asiento. El cordón es una barra más; los ángulos de
las diagonales se miden desde él.

| Unión | Cómo es |
|---|---|
| Soldada con filetes | La cartela llega a la columna, con un filete por cada lado |
| Placa simple empernada | Una placa soldada a la columna y empernada a la cartela |
| Ángulos dobles empernados | Dos ángulos, empernados a la cartela y a la columna |
| Placa de extremo | Una placa soldada al borde de la cartela y empernada a la columna |

**Dónde está el nudo** decide quién toma el momento de la excentricidad:

- *En la cara de la columna*: la unión trabaja como articulación y el momento va a la **columna**. El
  reporte lo da en cada combinación; hay que sumarlo al diseño de la columna.
- *En el eje de la columna*: la unión toma la fuerza cortante por la distancia de la cara al eje.

El programa revisa la unión con N, V y M; el borde de la cartela; y el ala o el alma de la columna:
fluencia, aplastamiento, flexión del ala por la tracción y, en el alma, sus líneas de fluencia. Si hay
**otra armadura igual al otro lado del alma**, márquelo: la fuerza se equilibra y el alma no se dobla.

El tipo *Apoyo de armadura en columna*, de otra familia, es distinto: ahí las barras llegan a una placa
con atiezadores empernada a la columna, sin cartela.

## Modelo CalculiX

El modelo vale para todos los nudos de este tema. Tiene un tramo del cordón, la cartela y el extremo real de cada barra: los ángulos con sus
filetes o sus pernos, o el tubo con su ranura (y su placa, si va empernado). El acero es
elastoplástico, con su F<sub>y</sub> nominal. Lejos del nudo el cordón y las barras se mantienen
elásticos. Los pernos, los filetes y el contacto se modelan como en los *Arriostres en unión
viga-columna*, el tema que los explica.

- **Cargas**: la fuerza de cada barra va en su extremo, sobre su eje. La carga del nudo (F0 y H0)
  va en el eje del cordón. Los dos cortes del cordón toman la fuerza axial y los momentos que da el
  equilibrio; el momento de las barras respecto al eje va por mitades a cada lado, igual que en el
  cálculo analítico.
- **Apoyos**: el cordón se apoya en sus dos cortes y se puede alargar. En ellos no se mueve hacia los
  lados ni gira. El extremo de cada barra **sí se mueve** fuera del plano de la armadura, y es así
  como pandea la cartela.
- **Curvatura inicial**: la cartela tiene una de 1/200 de su longitud sin apoyo, de 2 mm como
  mínimo. Con ella el modelo encuentra el pandeo sin otra ayuda.
- **Unión al cordón**: los filetes o los pernos del 2L, la garganta de la T y los filetes del HSS son
  elementos propios. Una soldadura CJP une las dos piezas y no se verifica.
- **Cordón HSS**: la pared del tubo lleva dos elementos en su espesor, que siguen bien la flexión de
  la cara, y las esquinas son redondeadas. La cartela tira de la cara solo por los filetes: el
  contacto del borde de la cartela con el tubo no se cuenta. Si la cartela atraviesa el tubo, tiene
  filetes en las dos caras.
- **HSS que termina cerca del nudo**: con *distancia al extremo* y sin fuerzas del cordón en ese lado,
  el tubo del modelo termina ahí, abierto, y se apoya solo en el otro lado.

- **Cordón empalmado**: los dos tramos terminan en el corte, cada uno con su pendiente, y **no se
  tocan**: toda la fuerza pasa por la cartela y la placa de las alas. La placa se une a las alas con sus
  pernos o sus filetes y se apoya en ellas por contacto; si el cordón tiene quiebre, va doblada. El
  relleno es parte de la placa. Cada tramo lleva en su extremo la fuerza axial, el cortante y el momento
  de la estática.
- **Apoyo sobre un asiento**: el modelo incluye lo que hay debajo. De una **columna** lleva la placa
  superior, su filete y un tramo empotrado abajo, de 1.2 veces el lado de la sección. De una **viga**, un
  tramo empotrado en sus dos cortes, o en uno si termina junto al asiento. El **concreto** es un bloque
  elástico hasta los bordes dados, que no se agrieta. El cordón o su placa solo **se apoya**: hay contacto,
  sin fricción, y los pernos o los anclajes toman H y el levantamiento. En un asiento deslizante los pernos
  no toman corte; el cordón se sujeta a lo largo de su eje y el asiento recibe el empuje de la fricción.
  El corte del cordón lleva la fuerza, el cortante y el momento con los que la reacción cae en el centro
  del asiento, igual que en el cálculo. Con levantamiento, ese corte no se mueve en vertical.
- **Apoyo contra una columna**: el modelo lleva un tramo de la columna, que sigue más allá de la cartela
  y está **articulado** en sus dos extremos, sin la carga axial propia de la columna. Las barras se cargan
  en su extremo, también el cordón. La cartela llega a la columna con sus filetes, o con la placa, los
  ángulos o la placa de extremo del diseño, sus pernos y el contacto entre las piezas. Los pernos no tienen
  holgura ni apriete. Si la columna **termina** en el nudo, su tramo acaba 25 mm sobre la unión y se sujeta
  arriba solo en el ala de atrás (en las dos alas, si la unión va al alma). Con **otra armadura al otro
  lado** del alma, el centro del alma no se mueve.

El reporte compara la fuerza perpendicular, el cortante y el momento en el borde de la cartela con
los de la estática. Salen del equilibrio y **deben coincidir**, con una diferencia de 1 %
aproximadamente en el momento.

En un cordón empalmado compara la fuerza de cada tramo, que también debe coincidir, y la de la **placa en
el corte**, que puede ser distinta. El cálculo toma la cartela y la placa como una sola sección. En el
modelo, los pernos de la placa ceden un poco y la cartela toma lo que la placa deja. En el ejemplo, la
placa soldada recibe 267 kN, casi los 270 del cálculo; la empernada, 99 de 278. Por eso rige siempre el
mayor de los dos resultados.

En un apoyo sobre un asiento compara además la **reacción** y la fuerza **H** de los pernos, y da el punto
donde cae la presión. El momento en el borde de la cartela puede variar un poco porque el apoyo cede. Con
rigidizadores, N y M de ese borde son distintos, porque parte de la reacción entra a la cartela por ellos.

En un apoyo contra una columna compara N, V y M en el **borde de la cartela en la columna**. N es
perpendicular a ella y V va a lo largo.

Las verificaciones del FEM son:

- **Pernos**: su deformación frente a la última (0.34 in, Manual Parte 7).
- **Filetes y garganta**: la fuerza en la línea frente a su resistencia. En el cordón la fuerza a lo
  largo de la línea se toma como su promedio, y la perpendicular, como la recta que mejor la sigue.
  Así no cuentan los picos elásticos de los extremos, que un filete reparte al deformarse. En un HSS
  los dos filetes también se empujan entre sí a través de la cartela; esa pareja no transmite carga
  del nudo y no se cuenta.
- **Pernos de la placa de las alas y del asiento**: además, su tracción junto con el corte (§J3.8). En el
  modelo la tracción incluye el **apalancamiento** de la placa o de las alas del cordón.
- **Filetes del asiento**: los de la placa de apoyo, los rigidizadores y la columna a su placa superior.
- **Unión a la columna**: los pernos de la cartela, los de la columna (a corte, y a tracción junto con el
  corte, con el apalancamiento de la placa, los ángulos o el ala) y los filetes de la cartela o de la placa.
  La placa o el alma que se dobla hace que los dos filetes de la cartela se empujen entre sí, como en un
  HSS; esa pareja tampoco se cuenta.
- **Concreto y anclajes**: con las fuerzas del modelo y las mismas fórmulas del cálculo (§J8 y ACI 318-19
  Capítulo 17). Todos los anclajes se toman como el más cargado. Solo con combinaciones LRFD.
- **Cara del cordón HSS**: cuánto se hunde o se levanta el centro de la cara respecto a los lados del
  tubo, hasta 3 % del ancho del cordón. Es el límite del IIW y del CIDECT, no de AISC.
- **Deformación plástica** de la cartela, el cordón, las barras, las placas del tubo y de las alas, el
  asiento, la columna o viga de apoyo y la placa o los ángulos que unen la cartela a la columna: hasta 5 %.
- **Carga alcanzada**: si la cartela pandea o una sección fluye por completo, el modelo no toma más
  carga. El reporte da la parte que alcanzó y el nudo no cumple.

El pandeo de las barras y el del cordón entre nudos no están en el modelo, porque son del diseño de
la armadura.

## Curvas fuerza-desplazamiento

Con *Curvas de la unión con CalculiX* marcado en *Nudo y cordón*, Resolver agrega un modelo en el que
una diagonal **tira** mientras la otra **empuja**, como trabajan en la armadura. Da una curva por
barra. Si las dos diagonales son distintas se resuelve también el caso contrario. En un nudo KT el
montante queda libre; en un nudo T, el montante trabaja solo, en tracción y en compresión.

En un **cordón empalmado** las curvas son otras: el modelo tira de los dos tramos del cordón y, en otra
corrida, los empuja, sin fuerza en las barras. El desplazamiento es el alargamiento entre los extremos de
la cartela o de la placa. En el ejemplo con cordón 2L, la tracción llega a 1336 kN con la placa y a 951 kN
sin ella.

En un **apoyo sobre un asiento** las curvas son las de las barras, con la armadura sobre su apoyo y el
cordón sujeto en su corte. La barra empuja hacia el asiento y, en otra corrida, lo levanta. Sin pernos en
el asiento no hay curva de levantamiento.

En un **apoyo contra una columna** el cordón cuenta como una barra más: una corrida tira de la diagonal
mientras empuja el cordón, y otra hace lo contrario. Con dos diagonales trabajan ellas y el cordón queda
libre. El desplazamiento se mide desde el eje de la columna, así que incluye lo que se doblan su ala o su
alma.

En las curvas de las barras el desplazamiento es el del extremo de la barra respecto al eje del cordón, sin el alargamiento
elástico de su tramo. K<sub>i</sub>, la rigidez secante a un tercio del máximo, sirve como resorte
axial en el modelo de la armadura. Las curvas usan resistencias nominales, sin factores. La
resistencia P<sub>u</sub> se marca donde un perno llega a su deformación última, un filete a su
resistencia nominal, la cara de un cordón HSS a 3 % de su ancho o la fuerza deja de crecer; la curva
sigue un poco más allá. No entran en el veredicto. Cada modelo puede tardar varios minutos; se pueden
dejar sin marcar mientras se ajusta el diseño.

## Cargas y reporte

![Signos de las fuerzas](img/es/gj_signos.png)

Cada caso de carga lleva, del análisis de la armadura:

- **P izquierda**, **P montante** y **P derecha**: fuerza de cada barra, tracción positiva.
- **N0**, **M0** y **V0**: fuerza axial, momento y cortante del cordón **a la izquierda** del nudo.
  M0 es positivo si comprime el lado de la cartela, y V0, si va hacia ella. El lado derecho sale
  del equilibrio. Sin V0 en ningún caso, la fuerza perpendicular se reparte por mitades. En un cordón
  empalmado con quiebre, esa fuerza incluye la que deja el cambio de dirección del cordón.
- **F0** y **H0**: carga aplicada en el nudo (una correa, un colgante), perpendicular al cordón y a
  lo largo de él.

En un **apoyo sobre un asiento** solo van las barras, N0 y V0, que son los del cordón del lado del vano.
En un **apoyo contra una columna** solo van las barras, con el cordón entre ellas (P cordón).

Las combinaciones de ASCE 7 se generan de los tipos de carga, en LRFD o ASD, y se pueden agregar
otras. Las que se resuelven con CalculiX se marcan en la misma tabla. El reporte (HTML, PDF y Word)
da los datos con la geometría que resulta, las cargas, la disposición de pernos y soldaduras y, en
cada combinación, los resultados del modelo CalculiX, las fuerzas del nudo y las verificaciones con
su traza; al final, el resumen, las recomendaciones y los requisitos de
fabricación y montaje.

No se verifican el pandeo de las barras, la fatiga ni los requisitos sísmicos de AISC 341. Tampoco
están dos cartelas en paralelo.

## Validación

No se encontró un nudo de este tipo resuelto por completo con AISC 360-22, así que el motor se
comprobó **por partes**: con el ejemplo 5.9 de la Guía de Diseño 29 (fuerzas en el borde y entre las
barras, y borde libre), con los ejemplos 7.2 y 8.1 de la Guía de Diseño 24 (HSS ranurado y placa
longitudinal en la cara de un HSS) y con cálculos a mano para lo demás. La diferencia con los
ejemplos es de 1 % o menos (1.5 % en una fuerza). El detalle está en la documentación técnica de
OpenConex (*Validación*).

Del **cordón empalmado** y de los **apoyos** no se encontró un ejemplo publicado completo ni ensayos hasta
la rotura. La sección en el corte se comprobó con la fórmula del informe NCHRP 12-84 y a mano; las
reacciones, por estática; y el alma, los anclajes, la columna y la viga usan funciones ya validadas en las
otras conexiones.

No hay valor publicado con el que comparar el momento sobre la cara del cordón HSS, su suma con la
fuerza ni el plano parcial de corte con los factores de AISC.

En el modelo CalculiX se comprobó lo siguiente:

- **Equilibrio**: en los siete nudos del ejemplo, las fuerzas en el borde de la cartela coinciden con
  la estática. El cortante es igual y el momento difiere menos de 1 %, salvo en el nudo T con cordón
  HSS, donde es casi nulo (0.5 y 0.6 kN·m).
- **Malla**: con las cargas del ejemplo, al pasar de elementos de 20 mm a 12 mm, las utilizaciones de
  las soldaduras de dos nudos (2L y T) cambian menos de 2 %.
- **Cara del cordón HSS**: nudos con cartela de 1/2 in llevados hasta que la cara se mueve 3 % del ancho
  del tubo, comparados con la plastificación **nominal** de la cara (Guía de Diseño 24, Tabla 8-2):

| Cordón | Nudo | Cartela | Elementos (mm) | Modelo (kN) | Fórmula (kN) | Modelo / fórmula |
|---|---|---|---|---|---|---|
| HSS8X8X1/4 | T, 190 mm de largo | En la cara | 20 | 80 | 74 | 1.08 |
| HSS8X8X1/4 | T, 190 mm de largo | En la cara | 12 | 71 | 74 | 0.96 |
| HSS8X8X1/4 | T, 190 mm de largo | Pasante | 20 | 158 | 148 | 1.07 |
| HSS8X8X1/2 | K, 490 mm de largo | En la cara | 20 | 688 | 795 | 0.87 |
| HSS8X8X1/4 | K, 490 mm de largo | En la cara | 20 | 151 | 200 | 0.76 |
| HSS8X8X1/4 | K, 490 mm de largo | En la cara | 12 | 137 | 200 | 0.69 |

En el nudo T la fuerza es perpendicular a la cara y el modelo sigue la fórmula. En el nudo K la cartela
entrega un momento y el modelo llega al 3 % con un 13 a 31 % **menos** de carga que la fórmula, tanto
menos cuanto más delgada es la cara. La cara es más flexible en los extremos de la cartela. En esos casos gobierna el modelo.

- **Cordón empalmado**: en los dos ejemplos, la fuerza de cada tramo coincide con la estática (menos de
  1 kN de diferencia) y, de la malla rápida a la normal, las soldaduras cambian menos de 2 puntos. No hay
  ensayos con los que comparar, así que la **cartela sola** se comparó con su fuerza plástica a mano (una
  sección rectangular con la fuerza en el eje del cordón). Con 3/8 in y 4 in entre los tramos, el modelo
  llega a 689 kN y la fórmula da 637. Con 1/2 in entre los tramos el modelo da más, 1022 kN contra 850
  con cartela de 1/2 in, porque una franja tan corta no puede angostarse y el acero se endurece. El
  método del corte es elástico y más bajo: 521 kN en ese caso. Por eso, sin placa suele regir él.
- **Apoyo sobre un asiento**: en 21 configuraciones (columna, viga y concreto, asiento fijo y deslizante,
  con y sin placa, levantamiento y fuerza horizontal) la reacción y H coinciden con la estática. No hay
  ensayos con los que comparar, así que tres cordones T se llevaron a su carga máxima con una diagonal muy
  fuerte. La tabla da la **reacción** en kN y las resistencias nominales. El cálculo toma la fluencia del
  alma repartida hacia un solo lado (Ec. J10-3), porque el asiento está cerca del extremo del cordón:

| Cordón | Asiento | Cartela | Modelo | Fluencia, un lado | Fluencia, dos lados (J10-2) | Cómo falla el modelo |
|---|---|---|---|---|---|---|
| WT6X25 | 1.5 in | 5/8 in | 564 | 358 | 592 | Fluye el alma |
| WT6X13 | 2 in | 1/2 in | 291 | 189 | 276 | El alma se dobla hacia un lado |
| WT6X13 | 3 in | 1/4 in | 242 (228 con la malla normal) | 240 | 326 | Pandean el alma y la cartela |

En estos modelos el cordón sigue de 60 a 80 mm después del asiento, y ese acero también ayuda. En el último
caso la franja de la cartela da 386 kN con la fórmula, que no cuenta el alma delgada que está debajo. Con
cartela y alma delgadas el modelo puede dar menos que el cálculo, y entonces gobierna el modelo.

- **Apoyo contra una columna**: en 14 configuraciones (ala y alma, los cuatro tipos de unión, columna que
  termina, otra armadura detrás, una y dos diagonales) N, V y M en el borde de la cartela coinciden con la
  estática. Con placa simple el cortante difiere en 1 %. En los dos apoyos del ejemplo, los usos con la malla
  rápida y con la normal difieren en 0.01 como máximo. Tampoco hay ensayos con los que comparar. Tres uniones
  a una columna W10X49 se llevaron más allá de su fluencia, tirando solo del cordón (kN, malla normal, resistencias nominales):

| Unión | Modelo | Fórmula que rige | Modelo / fórmula |
|---|---|---|---|
| Soldada al alma | 133 | 114, líneas de fluencia del alma (Guía de Diseño 29) | 1.17 |
| Placa de extremo de 3/8 in en el alma | 184 | 198, flexión de la placa (Manual Parte 9) | 0.93 |
| Placa de extremo de 3/8 in en el ala | 257 | 198, flexión de la placa (Manual Parte 9) | 1.30 |

Es la carga donde se cruzan la recta inicial de la curva y la recta de después de la fluencia. Más allá, la
placa y el alma trabajan como membrana y la fuerza sigue subiendo. En el segundo caso ceden la placa y el alma
a la vez (el alma sola da 230 kN), y por eso el modelo queda un poco por debajo: cada fórmula mira una sola
pieza.

- **Pandeo de la cartela**: cuatro nudos K con cordón WT9X48.5, diagonales 2L5X3X1/2 y cartela A36,
  llevados hasta su carga máxima y comparados con la resistencia **nominal** de la franja de Whitmore
  (§J4.4 con K = 0.65):

| Cartela | Del nudo a la punta de la barra | Malla rápida (kN) | Malla normal (kN) | Fórmula (kN) | Malla normal / fórmula |
|---|---|---|---|---|---|
| 1/8 in | 20 in | 78 | 67 | 63 | 1.06 |
| 1/4 in | 20 in | 303 | 272 | 364 | 0.75 |
| 1/4 in | la del programa | 419 | 381 | 404 | 0.94 |
| 3/8 in | 20 in | 647 | 559 | 650 | 0.86 |

Con cartelas delgadas el modelo da **menos** que la fórmula, hasta un 25 %. El modelo deja que la
punta de la barra se mueva fuera del plano, y K = 0.65 supone que la franja está más sujeta. Rige el
mayor de los dos usos, así que en esos casos gobierna el modelo.

**Si gobierna el pandeo, use la malla normal** (quite *Malla rápida* en Análisis): la rápida da una
carga entre 10 y 16 % mayor. Con elementos de 9 mm, el segundo caso de la tabla da 282 kN, un 4 % más
que con la malla normal.

**Ensayos de cartelas.** La tabla anterior compara con una fórmula. El modelo se comparó también con los
seis ensayos de compresión de la Universidad Estatal de Oregón (informe OTREC-RR-12-03, 2012): nudos de
puente con dos cartelas A36 de 60 × 86.5 in que pandean junto a la diagonal comprimida. Se modeló una
cartela con la mitad de la carga, el acero medido, la curvatura inicial medida y elementos de 40 mm:

| Ensayo | Cartela | Diagonal | Curvatura inicial (in) | Ensayo (kips) | Modelo (kips) | Modelo / ensayo |
|---|---|---|---|---|---|---|
| 1 | 1/4 in | Rígida | 0.12 | 291 | 279 | 0.96 |
| 2 | 1/4 in | Rígida | 0.05 | 325 | 275 | 0.85 |
| 3 | 3/8 in | Rígida | 0.38 | 545 | 565 | 1.04 |
| 4 | 1/4 in | Flexible | 0.11 | 256 | 273 | 1.07 |
| 5 | 3/8 in | Flexible | 0.15 | 579 | 599 | 1.04 |
| 6 | 3/8 in | Flexible | 0.37 | 498 | 569 | 1.14 |

El promedio es 1.02. **El modelo sigue los ensayos**, con estas diferencias:

- En los ensayos 4, 5 y 6 la diagonal era unas catorce veces más flexible fuera del plano. El modelo no deja
  girar la punta de la barra, así que da hasta un 14 % más de carga.
- Las barras del ensayo eran tubos empernados entre las dos cartelas. En el modelo están ranuradas y
  soldadas, con el mismo ancho y largo de unión, y el cordón es un tubo con la cartela pasante.
- En los ensayos 1 y 3 las otras barras también tenían carga en parte de los ciclos; en el modelo solo
  están la diagonal comprimida y la que la equilibra.

La franja de Whitmore con K = 0.65 da en estas cartelas 76 y 258 kips, entre un cuarto y la mitad del
ensayo, porque mide la longitud sin apoyo hasta el cordón y no cuenta la ayuda de las barras vecinas. Como
rige el mayor de los dos usos, en cartelas así gobierna la fórmula.

No se encontraron ensayos con datos completos de una cartela sobre la cara de un cordón HSS. La malla del
tubo es la de los *Nudos de armadura HSS*, que sí se comparó con ensayos.
