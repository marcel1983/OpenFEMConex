# Arriostres en chevrón

Dos **arriostres** que se encuentran en una viga, lejos de las columnas, comparten una
**cartela** soldada o empernada al ala de la viga. Es el nudo de los pórticos arriostrados en
V, en V invertida (chevrón) y en X de dos pisos. Como los arriostres no llegan al eje de la viga
sino a su ala, dejan en ella un momento y un cortante que el análisis de un modelo de barras no
muestra: el **efecto chevrón**.

En el diálogo Agregar conexión los tres tipos están en la familia *Arriostres*. Los arriostres
que llegan a la esquina entre la viga y la columna son otro tema (*Arriostres en la unión
viga-columna*); el extremo de cada arriostre se verifica con el mismo motor.

El cálculo **analítico** es el del motor de OpenConex
(`openconex.connections.bracing.chevron`), que OpenFEMConex llama con los datos del proyecto
(módulo `openfemconex.chevron_project`). Un **modelo CalculiX** (módulos `ch_mesh` y `ch_fem`)
resuelve la unión completa; en el veredicto gobierna el mayor de
los dos. Con la página *Sismo* agrega los requisitos de AISC 341-22 para pórticos arriostrados.
Normas: AISC 360-22 (Capítulos D a H y J), AISC 341-22 (Capítulo F), Manual AISC 16.ª ed. (Partes
7, 9, 10 y 13) y Guía de Diseño 29. Los esquemas de este tema son dibujos propios.

## Configuraciones

![Configuraciones](img/es/ch_configuraciones.png)

| Tipo | Cartelas |
|---|---|
| V invertida | Una, en el ala inferior: los arriostres llegan desde abajo |
| V | Una, en el ala superior: los arriostres llegan desde arriba |
| X de dos pisos | Dos, una en cada ala, con cuatro arriostres |

Se puede pasar de una a otra en *Perfiles*. Cada cartela tiene sus propios datos: con dos,
pueden tener distinto espesor, largo y unión a la viga.

## Cómo viaja la fuerza

![Fuerzas de la cartela](img/es/ch_fuerzas.png)

Los ejes de los dos arriostres se cruzan en el **punto de trabajo**, que está en el eje de la
viga si no se da otra distancia. Con P positiva en tracción, γ el ángulo de cada arriostre con
la horizontal y e la distancia del punto de trabajo al ala, la cartela pasa a la viga:

- fuerza normal N = P<sub>der</sub> sen γ<sub>der</sub> + P<sub>izq</sub> sen γ<sub>izq</sub>
- cortante V = P<sub>der</sub> cos γ<sub>der</sub> − P<sub>izq</sub> cos γ<sub>izq</sub>
- momento M = e V − x<sub>c</sub> N, con x<sub>c</sub> del punto de trabajo al centro de la unión

El caso típico es un arriostre en tracción y el otro en compresión: las componentes verticales
casi se anulan y las horizontales se suman, así que **V y M son grandes y N es pequeña**.

La cartela también se corta por una **sección vertical** entre los dos arriostres. Allí pasan
una fuerza axial N', un cortante V' y un momento M', que salen del equilibrio de la mitad
derecha. Con los dos arriostres en compresión es el borde libre de la cartela el que puede
pandear.

## Efecto chevrón

![Efecto chevrón](img/es/ch_efecto.png)

El momento M entra en el alma de la viga a lo largo de la cartela y sale de ella como un par de
fuerzas verticales: una mitad de la cartela tira del ala y la otra la empuja. Entre las dos, la
viga toma un **cortante** que no aparece en el modelo de barras. Fuera de la cartela desaparece.

Con el reparto uniforme ese cortante vale

- V<sub>chevrón</sub> = 2 M / L

donde L es el largo de la cartela sobre la viga. **Alargar la cartela es la manera más directa
de reducirlo.** En una X de dos pisos los momentos de las dos cartelas suelen ir en el mismo
sentido y sus cortantes se suman.

El programa arma el diagrama completo de cortante y de momento de la viga con las fuerzas
repartidas de las cartelas y toma sus máximos. Al cortante le suma el de las cargas de la viga.

## Métodos de reparto

El dato *Reparto del momento en la viga*, en *Perfiles*, elige cómo entra M:

- **Esfuerzo uniforme** (Manual, Parte 13): cada mitad de la cartela toma N/2 ± 2 M/L. Es el
  método habitual y el que viene elegido.
- **Esfuerzo concentrado** (Sabelli y Saxey, *Engineering Journal*, 2021): M se concentra en
  dos zonas de largo z en los extremos de la cartela, con una fuerza R<sub>z</sub> = M / (L − z)
  en cada una, y N va al centro. El brazo es mayor y el cortante de la viga baja, como máximo hasta
  la mitad; a cambio, el alma, la cartela y la soldadura trabajan más en los extremos.

El **largo z** se puede dar en cada cartela. Vacío, el programa prueba doscientos largos y elige
el que mejor equilibra el cortante de la viga con el alma, la cartela y la soldadura; si ninguno
mejora el reparto uniforme, lo conserva. Con atiezadores, z es el doble de su distancia al
extremo de la cartela, porque la fuerza queda centrada en ellos.

Los dos repartos están en equilibrio con las mismas fuerzas y los dos son válidos. El
concentrado necesita la cartela **soldada** a la viga.

## Viga como miembro

La viga se verifica también con las fuerzas de los arriostres: si no son iguales y opuestas,
queda una **fuerza vertical desequilibrada** en la luz. Datos de la página *Viga como miembro*:

- **Luz**: la viga se toma simplemente apoyada. Sin luz, solo se verifica el cortante dentro
  de la cartela.
- **Del apoyo izquierdo al punto de trabajo**: vacío, en el centro.
- **L<sub>b</sub>**: longitud sin arriostrar para el pandeo lateral torsional, con su
  C<sub>b</sub>. Vacío, la luz completa.
- **L<sub>y</sub>** y **L<sub>z</sub>**: longitudes de pandeo a compresión en el eje débil y en
  torsión. Vacío, L<sub>y</sub> = L<sub>b</sub> y L<sub>z</sub> = L<sub>y</sub>.

Se verifican el cortante (§G2), la flexión (§F2 y §F3), la compresión (§E3 y §E4) y la
interacción de fuerza axial y momento (§H1) a cada lado de la unión. La viga no cuenta con
acción compuesta con la losa. El arriostramiento lateral en el punto de trabajo se supone
suficiente: su resistencia y su rigidez no se verifican.

## Arriostres

Cada cartela tiene un arriostre **derecho** y uno **izquierdo**, visto en elevación. El
izquierdo repite al derecho mientras esté marcado *Igual al arriostre derecho*; al quitar la
marca se copian sus datos y ya se pueden cambiar.

- **HSS o PIPE ranurado y soldado**: la cartela entra en la ranura y se suelda con cuatro
  filetes. La holgura de la ranura quita área neta, y el factor U de la Tabla D3.1 baja si los
  filetes son cortos.
- **HSS o PIPE empernado con una placa en su ranura** (ver la sección siguiente).
- **Ángulo sencillo o doble**: empernado a la cartela por su ala mayor, con una o dos líneas
  de pernos.
- **Perfil W unido por el alma o por las alas**: el arriostre termina antes de la cartela y otras
  piezas pasan la fuerza (ver *Arriostre de perfil W*).

El **ángulo** se mide desde la horizontal (de 15° a 75°) y la **punta**, sobre el eje del
arriostre desde el punto de trabajo. Si las puntas están muy cerca, los arriostres chocan con la
viga o entre sí y el programa lo marca como error; si están muy lejos, la cartela crece y su
franja a compresión es más larga.

En los arriostres empernados se revisan también la separación y las distancias al borde de los
pernos (§J3.4 a §J3.6).

## HSS empernado con una placa

La placa entra en la ranura del tubo, con cuatro filetes hechos en taller, y se emperna en obra a
**un lado** de la cartela. La fuerza cambia de plano y la excentricidad dobla la placa y la
cartela cuando el arriostre está en compresión. Datos propios: el **espesor** y el **ancho** de
la placa, y la distancia **del último perno al tubo**; los pernos se dan en los campos *Pernos*
y la *punta del arriostre* es el extremo de la placa. El método se explica en el tema
*Arriostres en la unión viga-columna*. Suele gobernar: ayudan una placa y una cartela gruesas,
de espesor parecido.

## Arriostre de perfil W

![Arriostre de perfil W](img/es/ar_perfil_w.png)

El **alma** del arriostre va en el plano de la cartela y del alma de la viga. Las piezas que lo unen a
la cartela se dan en la página *Piezas del W* de cada arriostre, que aparece al elegir este tipo:

- **Unido por el alma**: una **T** o **dos ángulos** a cada lado. Es la unión más simple, para
  fuerzas moderadas.
- **Unido por las alas**: cuatro **ángulos** por la cara exterior de las alas y, si se pide, **placas
  en el alma**, con las que trabaja toda la sección. Conviene con fuerzas grandes.

Las piezas van empernadas o soldadas al arriostre y siempre empernadas a la cartela. La *punta del
arriostre* es aquí el extremo de las piezas, el más cercano al punto de trabajo: de ella dependen la
zona libre, la longitud de pandeo de la cartela y que las piezas de los dos arriostres no se toquen.
Como el W y sus piezas son más anchos que un tubo de la misma área, la cartela suele ser más larga.
Lo que se verifica en cada pieza está en el tema *Arriostres en la unión viga-columna*, sección
*Arriostre de perfil W*.

## Refuerzo de la sección neta

Donde la ranura o los pernos reducen el área del arriostre se pueden soldar **placas de
refuerzo**. Con el espesor vacío no hay placas. En un HSS rectangular va una en cada cara
paralela a la cartela; en uno redondo, una barra a cada lado, a 90° de la ranura; en los ángulos,
una sobre cada ala saliente; en un W unido por las alas con ángulos empernados y placas en el alma,
una en la cara exterior de cada ala. Los largos se miden desde la sección reducida, hacia la cartela y
hacia el arriostre. El programa verifica su soldadura, su largo, que quepan y que su acero no sea
menos resistente que el del arriostre.

## Cartela

El contorno se arma solo: parte del **largo en la viga**, a la derecha y a la izquierda del punto
de trabajo, y se cierra alrededor de la unión de cada arriostre, con lo que se pida más allá de
ella a lo largo y a cada lado. Los dos arriostres comparten la misma placa.

- **Sección de Whitmore**: la fuerza de cada arriostre se abre a 30° a cada lado de su unión.
  El ancho cuenta solo la parte que cae dentro de la cartela.
- **Pandeo**: con el arriostre a compresión, esa franja trabaja como una columna con el factor K
  de los datos (0.65 si no se cambia) y la mayor entre la longitud del eje y el promedio de tres
  líneas hasta la viga (Thornton).
- **Borde en la viga**: la sección de la cartela junto al ala se verifica con la interacción de
  cortante, fuerza normal y momento del Manual (Parte 9), o con los esfuerzos de cada zona en el
  método concentrado.
- **Filetes a la viga**: en las dos caras y en todo el largo. La demanda es la mayor entre el
  pico y 1.25 veces el promedio.
- **Sección vertical** entre los arriostres: la misma interacción con N', V' y M'.
- **Borde libre** entre los arriostres: si hay compresión en él, se verifica su pandeo (Guía de
  Diseño 29, Apéndice C).

## Cartela empernada a la viga

Dos ángulos, uno a cada lado de la cartela, se empernan a ella y al ala de la viga. Se elige en
*Unión a la viga* de cada cartela, con los **pernos por línea**, el inicio **desde el extremo
izquierdo** (vacío: centrados) y la **holgura** entre la cartela y el ala. La página *Cartela a la
viga* describe los ángulos y los pernos, iguales en las dos cartelas.

- El largo L del efecto chevrón es aquí el de los **ángulos**, no el de la cartela.
- El momento se suma a la fuerza normal como la tracción (o compresión) uniforme que da la misma
  fuerza en el perno más alejado.
- Con tracción se verifican el efecto palanca en los ángulos y en el ala de la viga, y la
  tracción combinada con cortante de los pernos.
- La cartela se verifica en la línea de pernos: corte, bloque de corte y rotura.

Los agujeros del ala reducen la resistencia a flexión de la viga (§F13.1): revíselo en su diseño.

## Atiezadores

![Atiezadores](img/es/ch_atiezadores.png)

Con el método de esfuerzo concentrado se puede poner un par de atiezadores en cada extremo de la
cartela, a los dos lados del alma. Toman la fuerza R<sub>z</sub> del ala y la pasan al alma a lo
largo de su altura, así que el alma ya no se verifica a fluencia ni a aplastamiento en los
extremos, sino solo en el centro. No reducen el cortante de la viga entre ellos.

Se verifican la columna formada por los atiezadores y una franja del alma (§J10.8), el apoyo en
el ala, sus filetes, el cortante del alma junto a ellos y sus proporciones. Los de **todo el
peralte** también evitan el pandeo del alma cuando dos cartelas empujan a la vez.

El efecto chevrón empuja el ala en un extremo de la cartela y tira de ella en el otro, y al
invertirse la carga los dos extremos tiran. Por eso los atiezadores van **soldados al ala** de la
cartela (§J10.8), con el mismo filete que al alma, y se verifican su tracción y esa soldadura.

## Estados límite

| Pieza | Verificaciones | Referencia |
|---|---|---|
| Arriostres | Fluencia y rotura en la sección neta efectiva; soldadura y corte de las paredes del HSS; pernos y bloque de corte de los ángulos y del perfil W, con sus T, ángulos y placas | §D2, §D3, §J2.4, §J3, §J4 |
| Cartela | Whitmore: fluencia, rotura y pandeo; bloque de corte; corte junto a la soldadura; borde en la viga; sección vertical y borde libre | §J4; Manual Partes 9 y 13; Guía 29 |
| Unión a la viga | Filetes con N, V y M; o ángulos y pernos con efecto palanca | §J2, §J3, §J4; Manual Partes 9, 10 y 13 |
| Alma de la viga | Fluencia, aplastamiento y, entre dos cartelas que empujan, pandeo | §J10.2, §J10.3, §J10.5 |
| Atiezadores | Compresión, apoyo en el ala, tracción, soldaduras al ala y al alma, corte del alma y proporciones | §J10.8, §J4.1, §J4.4, §J7, §J2.4 |
| Viga | Cortante con el efecto chevrón, flexión, compresión e interacción | §G2, §F2, §F3, §E3, §E4, §H1 |
| Disposición | Filetes mínimos, separaciones, distancias al borde y espacio entre las piezas | §J2.2b, §J3.4 a §J3.6 |

Las verificaciones de disposición no dependen de las cargas y aparecen una sola vez, en el
bloque **Disposición de pernos**. Un valor fuera de los límites hace que la conexión no
cumpla.

No se verifican los arriostres como miembros a compresión. El arriostramiento lateral de la viga solo
se verifica en el *Diseño sísmico*, con los datos de la página *Sismo*.

El modelo CalculiX agrega sus propias verificaciones (ver *Modelo CalculiX*).

## Diseño sísmico

En la página *Sismo* se elige el sistema de AISC 341-22: pórtico **ordinario** (OCBF, §F1) o
**especial** (SCBF, §F2). Sin sistema, el cálculo es solo el de AISC 360. Las fuerzas esperadas de
cada arriostre (tracción, compresión y después del pandeo), las placas de refuerzo y las zonas
protegidas son las de los *Arriostres en la unión viga-columna*, tema que las explica.

Lo propio del chevrón es la **viga**. Cuando un arriostre pandea, su fuerza baja y la del otro sigue
subiendo: las componentes verticales dejan de equilibrarse y la diferencia tira de la viga en el
centro de la luz. La viga debe sostenerla sin contar con los arriostres, así que **V y M de la viga**
en los casos de carga deben ser los de sus cargas en toda la luz, sin el apoyo de los arriostres.

Hacen falta la luz de la viga, el **largo** de cada arriostre y un caso de carga de tipo E. Las
fuerzas de los arriostres se dividen entre α<sub>s</sub> (1.0 en LRFD y 1.5 en ASD).

**Combinaciones**. Cada combinación con sobrerresistencia (en SCBF, cada combinación sísmica si no
hay de esas) se cambia por dos. En cada cartela un arriostre tira y el otro empuja, según el signo
del sismo:

| Sistema | Combinación | Arriostre tirado | Arriostre empujado | Para |
|---|---|---|---|---|
| SCBF | **SCBF-a** | Tracción esperada | Compresión esperada | Unión y viga |
| SCBF | **SCBF-b** | Tracción esperada | 0.3 veces la compresión esperada | Unión y viga |
| OCBF | La misma | La de la combinación, hasta la esperada | La de la combinación, hasta la esperada | Unión y viga |
| OCBF | **OCBF-b** | La de la combinación, hasta la esperada | 0.3 P<sub>n</sub> | Viga (§F1.4a) |

**Viga más ligera** (SCBF, §F2.3, Excepción (d)). Con *tracción limitada a la compresión esperada*, la
flexión y la fuerza axial de la viga se calculan con una tracción que no pasa de la compresión
esperada: la viga puede fluir junto a la cartela y limita la fuerza que le llega. El cortante de la
viga y la unión conservan la tracción completa, y ese tramo de la viga pasa a ser zona protegida.

**Requisitos** (bloque **AISC 341-22** de los resultados):

| Requisito | OCBF | SCBF |
|---|---|---|
| Ancho a espesor del arriostre; en un W, de las alas y del alma (Tabla D1.1a) | λ<sub>md</sub> | λ<sub>hd</sub> |
| Esbeltez L<sub>c</sub>/r | hasta 4 √(E/F<sub>y</sub>) | hasta 200 |
| Área neta efectiva no menor que la bruta, o placas de refuerzo | | Sí |
| Zona libre de la cartela | | Sí |
| Filetes de la cartela más resistentes que ella | | Sí |
| Ancho a espesor de las alas y el alma de la viga | | λ<sub>md</sub> |
| Separación del arriostramiento lateral de la viga (§D1.2a) | | Sí |
| Resistencia y rigidez de ese arriostramiento, si se dan | Sí | Sí |

**Zona libre de la cartela**. En SCBF el arriostre pandea fuera del plano y la cartela debe doblarse
en una línea paralela a la viga. *Horizontal, 6t* pide seis espesores de cartela entre la viga (o
los ángulos) y la esquina más cercana del arriostre; *Lineal, 2t* pide dos espesores entre la línea de
doblez y el extremo del arriostre. No hay zona elíptica: la cartela tiene un solo borde sujeto.

**Arriostres de perfil W**. En OCBF sirven las dos uniones. En SCBF el área neta efectiva se alcanza
solo con las alas y el alma unidas: con piezas **soldadas** al arriostre y su filete transversal, o con
piezas **empernadas** y una placa de refuerzo en cada ala. Las del alma y las de las alas van todas
empernadas o todas soldadas al arriostre (§D2.2(b)). El arriostre pandea sobre su eje débil, fuera
del plano, y para la zona libre termina donde terminan sus piezas.

**Arriostramiento lateral de la viga**. La viga debe quedar sujeta a los lados en el punto de
trabajo, en las dos alas. El reporte da la fuerza y la rigidez que hacen falta (AISC 360-22,
Apéndice 6); si se dan las disponibles, se verifican y cuentan en el veredicto.

El modelo CalculiX resuelve estas combinaciones con el acero de los arriostres en su resistencia
esperada, R<sub>y</sub> F<sub>y</sub> y R<sub>t</sub> F<sub>u</sub>. Con la Excepción (d), en
SCBF-b lleva la tracción limitada, que es la que la viga puede sostener.

No se verifican las columnas, las uniones de la viga a ellas, la torsión que el pandeo fuera del plano
lleva a la viga ni la distribución de los arriostres en el edificio. La excepción de §F2.6c.4 para
filetes más pequeños no se usa.

## Modelo CalculiX

El modelo incluye un tramo de la viga con sus atiezadores, las cartelas, los ángulos que las unen a
la viga, si son empernadas, y el extremo real de cada arriostre: el tubo
con su ranura y sus filetes (y su placa con sus pernos, si es empernado), los ángulos con sus
pernos, o el perfil W con sus T, ángulos y placas, sus pernos y sus filetes. El acero es elastoplástico; la viga y los arriostres quedan elásticos lejos de
la unión. Los pernos, los filetes, el contacto y la curvatura inicial de la cartela se modelan
como en los *Arriostres en la unión viga-columna*, tema que los explica.

- **Apoyos**: la viga se apoya en los dos cortes del tramo y queda libre de alargarse. Las alas
  se sostienen a un lado en el punto de trabajo, donde el diseño supone un arriostre lateral.
- **Cargas**: la fuerza de cada arriostre va en su extremo, sobre su eje. En los cortes de la viga
  se aplican los momentos que tendría allí por equilibrio: los de los arriostres en una viga
  simplemente apoyada (si se da la luz) y los de las cargas de la viga. Las reacciones son los
  cortantes. Sin N en los casos, cada lado de la viga toma la mitad de la fuerza horizontal.
- **Cartela empernada**: los pernos del ala trabajan a tracción y cortante, con el efecto palanca
  que sale del contacto de los ángulos con el ala. Los de la cartela trabajan a cortante.
- **Atiezadores**: van unidos con sus filetes al alma y al ala de su cartela. En el modelo toda la
  fuerza pasa por esos filetes, también cuando el atiezador empuja y en la obra apoyaría en el ala;
  es conservador. La otra ala queda libre. En la X, los atiezadores de todo el peralte que coinciden
  arriba y abajo son uno solo.
- **Efecto chevrón**: el modelo no supone cómo entra el momento de la cartela en la viga; lo
  encuentra con la rigidez de la cartela, del ala y del alma. El alma de la viga puede fluir con
  el cortante que ese momento produce.

El reporte compara, en el borde de cada cartela, V, N y M con los del cálculo analítico: salen del
equilibrio y **deben coincidir**, con una diferencia de cerca de 1 % en la cartela empernada, por la
curva de los pernos. Con arriostres de ángulo, M difiere más: la línea de pernos no está en el eje
del ángulo y el modelo cuenta esa excentricidad, que el cálculo analítico no incluye (§J1.7). Compara también la fuerza normal de cada mitad del borde, que sí
depende del reparto. Es normal que la fuerza se concentre hacia los extremos de la cartela, entre
el reparto uniforme y el concentrado.

Las verificaciones del FEM son: los filetes (en el borde de la viga, con la recta que mejor sigue
la fuerza, sin los picos locales), la deformación de los pernos contra la última (0.34 in, Manual
Parte 7), la deformación plástica de cada pieza (hasta 5 %) y la carga alcanzada. Si la cartela
pandea o el alma fluye del todo, el modelo deja de tomar carga: el reporte da la parte alcanzada y
la conexión no cumple. La interacción de la viga como miembro (§H1) solo está en el cálculo
analítico.

## Curvas fuerza-desplazamiento

Con *Curvas de la unión con CalculiX* marcado en *Identificación*, Resolver agrega un modelo por
cartela en el que un arriostre se **tira** y el otro se **empuja** a la vez, como trabaja el
chevrón con la carga lateral. Da dos curvas: la del arriostre tirado y la del empujado. Si los dos
arriostres son distintos, se resuelve también el caso contrario.

El desplazamiento es el del extremo del arriostre sobre su eje, sin el alargamiento elástico de su
tramo. K<sub>i</sub>, la rigidez secante a un tercio del máximo, sirve como resorte axial en el
modelo de la estructura. Las curvas usan resistencias nominales, sin factores, y terminan donde un
perno llega a su deformación última, un filete a su resistencia nominal o la fuerza deja de
crecer. No entran en el veredicto. Cada modelo puede tardar varios minutos; se pueden desmarcar
mientras se afina el diseño.

## Cargas y reporte

En la pestaña Cargas, cada caso lleva las fuerzas de los arriostres, con **tracción positiva**, y
las de la viga en el punto de trabajo:

- **P inf. der.**, **P inf. izq.**, **P sup. der.** y **P sup. izq.**: solo se ven las de las
  cartelas que existen;
- **V viga** y **M viga**: cortante y momento de las cargas propias de la viga, **sin** los
  arriostres. M es positivo con tracción abajo;
- **N viga**: fuerza axial a la izquierda de la unión, tracción positiva. Sin N en ningún caso,
  la viga reparte por mitades, a cada lado, la fuerza horizontal de los arriostres.

M y N se piden solo si se da la luz. Las combinaciones de ASCE 7 se generan de los tipos de
carga, con el viento y el sismo en los dos sentidos, y se pueden agregar otras. Las que se
resuelven con CalculiX se marcan en Cargas. El reporte (HTML, PDF y Word) da los datos, la
disposición, las cargas y, en cada combinación, los resultados del modelo CalculiX, las fuerzas
en el borde de cada cartela, en su sección vertical y en la viga, las verificaciones con su
traza, las curvas, un resumen, recomendaciones para lo que no cumple y los requisitos de instalación.

## Validación

El motor se comparó con ejemplos publicados: el Ejemplo 5.9 de la Guía de Diseño 29, los Ejemplos
5.3.2, 5.3.4 y 5.3.7 del *Seismic Design Manual* (3.ª ed.), el
ejemplo de Sabelli y Saxey (2021) para el esfuerzo concentrado y el de McManus y Puckett (2025).
Las fuerzas y las resistencias difieren entre 0.2 y 2 % en casi todos los casos; las mayores
diferencias son de 4 % en el aplastamiento del alma y 8 % en la soldadura. El detalle está en la
documentación técnica de OpenConex (*Validación*). En el diseño sísmico, las fuerzas de los análisis
(a) y (b) coinciden con las del *Seismic Design Manual* dentro de 1 %, y el arriostramiento lateral de
la viga dentro de 0.5 %. No se encontró un ejemplo publicado de chevrón OCBF ni de la Excepción (d):
se comprobaron con cálculos a mano.

El extremo del arriostre W del ejemplo 5.5 de la Guía 29, puesto en un chevrón, da las mismas
resistencias que en la Guía dentro de 0.7 %, con los agujeros de la norma de 2010. No se halló un
ejemplo publicado de un chevrón con arriostres W.

En el modelo CalculiX se comprueba que las fuerzas en el borde de la cartela equilibren las de los
arriostres y la viga. El Ejemplo 1 de McManus y Puckett (2025), una W18X40 con dos HSS8X8 a 45°,
±283 kips y una cartela de 50 in de largo, se resolvió también con este modelo: V = 400 kips y
M = 3582 kip-in en el borde, contra 400 y 3580 publicados, y el alma de la viga sin fluir. El
artículo describe lo mismo de su propio modelo de elementos finitos, con una deformación
inelástica mínima en el alma; solo lo da en figuras, así que la comparación es cualitativa.
