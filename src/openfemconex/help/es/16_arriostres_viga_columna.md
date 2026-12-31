# Arriostres en la unión viga-columna

Un **arriostre vertical** llega a la esquina entre una viga y una columna por medio de una
**cartela** soldada o empernada a la viga y unida también a la columna. Es el nudo típico de un pórtico
arriostrado. La conexión admite uno o dos arriostres, uno sobre la viga y otro debajo, a un
lado de la columna y en el mismo plano. La fuerza de cada arriostre se reparte entre la viga
y la columna, y cada pieza se verifica con la parte que le toca.

En el diálogo Agregar conexión está en la familia *Arriostres*. Los arriostres que llegan a
una placa base son otro tema (*Arriostres en la placa base*), aunque el extremo del
arriostre y la cartela se verifican con el mismo motor.

Cada combinación se calcula de dos maneras. Las verificaciones analíticas son las del motor de
OpenConex (`openconex.connections.bracing`), que OpenFEMConex llama con los datos del proyecto
(módulo `openfemconex.bracing_project`), y un **modelo CalculiX** (módulos `ar_mesh` y `ar_fem`)
resuelve la misma unión, empernada o soldada, al ala o al alma de la columna. Rige la mayor
razón de los dos métodos, y si uno no cumple, la conexión no cumple. Normas: AISC 360-22 (Capítulos D, E y J), Manual AISC 16.ª ed. (Partes 7, 9, 10,
12 y 13) y Guía de Diseño 29. Los esquemas de este tema son dibujos propios.

## Configuraciones

![Configuraciones](img/es/ar_configuraciones.png)

| Tipo | Cartela a la columna | Viga a la columna (plantilla) |
|---|---|---|
| C-1 | Placa simple soldada a la columna y empernada a la cartela | Placa simple |
| C-2 | Ángulos dobles empernados a la cartela y a la columna | Ángulos dobles |
| C-3 | Filetes en las dos caras de la cartela | Alas soldadas CJP y placa de alma empernada |

Otro tipo del diálogo es la unión **al alma de la columna**, que empieza con ángulos
dobles, y dos más llegan a una **columna HSS**, con la cartela en la cara o pasante (ver *Columna HSS*). Todo se puede cambiar después en *Perfiles*: la unión de la viga se elige aparte de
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
empernada a la columna, todo el momento queda en la unión a la viga; si va soldada, se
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

La viga es un perfil W y la columna, un W o un HSS cuadrado o rectangular (ver *Columna HSS*). *La columna termina en la unión* reduce la resistencia
del alma de la columna a fuerzas concentradas (§J10.2 y §J10.3), porque no hay columna que
ayude por encima. El acero de las cartelas, las placas y los ángulos es uno solo, y el
electrodo sirve para todos los filetes.

## Arriostre

- **HSS o PIPE ranurado y soldado**: la cartela entra en la ranura y se suelda con cuatro
  filetes. La holgura de la ranura (su ancho menos el espesor de la cartela) quita área:
  A<sub>n</sub> = A<sub>g</sub> − 2 t (t<sub>g</sub> + holgura), y el factor U de la Tabla
  D3.1 baja si los filetes son cortos.
- **HSS o PIPE empernado con una placa en su ranura**: el tubo se suelda a una placa en taller y
  la placa se emperna a la cartela en obra (ver *HSS empernado con una placa*).
- **Ángulo sencillo o doble**: empernado a la cartela por su ala mayor, con una o dos líneas
  de pernos. U es el mayor entre 1 − x̄/l y el valor de la tabla para tres o más pernos.
- **Perfil W unido por el alma o por las alas**: el arriostre termina antes de la cartela y
  otras piezas pasan la fuerza (ver *Arriostre de perfil W*).

El **ángulo** se mide desde la horizontal (de 15° a 75°) y la **punta** es la distancia,
sobre el eje del arriostre, desde el punto de trabajo hasta donde empieza el arriostre. Si
la punta está muy cerca, el arriostre choca con la viga, la columna o la placa de la
cartela, y el programa lo marca como error; si está muy lejos, la cartela crece y su franja
a compresión es más larga.

En los arriostres empernados, el programa revisa además la separación y las distancias al borde de los
pernos (§J3.4 a §J3.6) en el arriostre y en la cartela.

## HSS empernado con una placa

![Uniones empernadas](img/es/ar_empernados.png)

La placa entra en la ranura del tubo, con cuatro filetes, y se emperna a **un lado** de la
cartela con una o dos líneas de pernos en corte simple. En obra no hace falta soldar. A cambio, la
fuerza pasa de la cartela a la placa con una **excentricidad** e = (t<sub>p</sub> + t<sub>g</sub>)/2,
que dobla las dos piezas fuera del plano. Datos propios:

- **espesor** y **ancho** de la placa: el ancho debe dejar sitio a los filetes a cada lado del
  tubo;
- **del último perno al tubo**: es el tramo libre de la placa. Uno corto dobla menos, pero el
  tubo no debe tocar la cartela (al menos 10 mm entre los dos);
- los pernos, en los campos *Pernos*. La *punta del arriostre* es aquí el extremo de la placa.

Se verifican la placa (fluencia, rotura, bloque de corte y corte junto a los filetes), los pernos
(corte y aplastamiento en la placa y en la cartela) y el tubo como en el ranurado. Con el arriostre a
**compresión**, la placa y la cartela trabajan juntas como una columna que puede moverse a un
lado (K = 1.2), de largo igual al promedio de Thornton más el tramo hasta el tubo. El momento
P·e se reparte entre las dos según su rigidez, b·t³, con al menos 10 % en cada una; se amplifica
por el pandeo y se combina con la fuerza axial (§H1.1). El método sigue la nota técnica TN003 del
Australian Steel Institute, con las resistencias de AISC 360. **Suele gobernar**: para mejorarla
aumente los espesores de la placa y de la cartela, que deberían ser parecidos, o acerque la punta a
la esquina. A tracción, la flexión por la excentricidad solo está en el modelo CalculiX.

En un pórtico SCBF, donde el arriostre debe pandear, es mejor el HSS soldado a la cartela: la
excentricidad concentra la deformación en la placa. El programa lo calcula, pero lo advierte en
el reporte.

## Arriostre de perfil W

![Arriostre de perfil W](img/es/ar_perfil_w.png)

El **alma** del arriostre va en el plano de la cartela. El perfil termina antes de ella y la fuerza
pasa por piezas empernadas a la cartela, que se dan en la página *Piezas del W*:

- **Unido por el alma**: a cada lado, una **T** (con su ala contra el alma del arriostre y la
  cartela) o **dos ángulos** espalda con espalda. Es la unión más simple, para fuerzas moderadas. Como las
  alas quedan sin unir, el factor U reduce la sección neta. No se ofrecen placas solas en el
  alma: a compresión son poco rígidas.
- **Unido por las alas**: cuatro **ángulos** por la cara exterior de las alas, dos por ala, uno a cada
  lado de la cartela. Conviene con fuerzas grandes, porque la mayor parte del área está en las
  alas. Con **placas en el alma** se unen las alas y el alma, U = 1, y la fuerza se
  reparte según las áreas: 2 b<sub>f</sub> t<sub>f</sub> / A<sub>g</sub> a las alas y el resto al
  alma. Sin placas, toda la fuerza pasa por los ángulos.

Las piezas van **empernadas o soldadas** al arriostre; a la cartela, siempre empernadas. Los pernos son los de la
página del arriostre. La *punta del arriostre* es aquí el extremo de las piezas, el más cercano
al punto de trabajo, y *de los pernos de la cartela al arriostre* fija dónde termina el perfil W:
no debe tocar la cartela (al menos 10 mm entre los dos).

Qué se verifica:

- **Arriostre**: fluencia; rotura con U de la Tabla D3.1; bloque de corte del alma y de las
  alas; pernos en su espesor.
- **Piezas**: fluencia, rotura, bloque de corte, pernos o filetes, y compresión en el tramo
  entre la cartela y el arriostre (K = 1.2, con el menor radio de giro).
- **Cartela**: pernos y bloque de corte de cada grupo, la franja que recibe la fuerza de cada ala, y la
  sección de Whitmore, que suma las franjas de los grupos sin contar dos veces donde se cruzan.
- **Rellenos**: si la cartela y el alma tienen distinto espesor hay rellenos. Con más de 1/4 in en
  total bajan la resistencia a corte de los pernos (§J5.2) y, en piezas soldadas, su espesor se
  descuenta del filete.
- **Excentricidad de los ángulos de las alas**: no se cuenta si la distancia entre los centros de
  sus dos grupos de pernos es al menos 4 veces el gramil (Thornton). Si no, el programa lo marca
  como error.
- **Espacio**: las piezas del alma caben entre los filetes de laminación, los ángulos caben en el
  ala y la tuerca cabe junto al alma.

Con piezas soldadas, el **filete transversal** en el extremo de cada pieza evita que los filetes solo
a lo largo bajen el factor U (Tabla D3.1); su resistencia no se cuenta.

Para el sismo, ver *Diseño sísmico*. El modelo CalculiX se describe en *Modelo CalculiX*.

## Cartela

El contorno se arma solo: parte del *largo en la viga* y del *alto en la columna* y se cierra
alrededor de la unión del arriostre, con lo que se pida más allá de ella a lo largo y a cada
lado. El *recorte de la esquina* deja espacio a la soldadura de la viga; los filetes
empiezan allí.

- **Sección de Whitmore**: la fuerza se abre a 30° a cada lado de la unión. El ancho cuenta
  solo la parte que cae dentro de la cartela.
- **Pandeo**: con el arriostre a compresión, una franja de ese ancho y de longitud igual al
  promedio de tres líneas hasta los bordes soldados o empernados (Thornton) trabaja como una
  columna con el factor K de los datos (0.65 si no se cambia). En las combinaciones de
  capacidad de SCBF la longitud es la del eje del arriostre, si es mayor que ese promedio:
  la zona libre para el giro alarga la cartela en el eje.
- **Unión a la viga**: soldada con filetes o empernada con ángulos dobles (ver *Cartela
  empernada a la viga*).
- **Filetes a la viga**: toman cortante, fuerza normal y momento a la vez. La demanda es la
  mayor entre el pico y 1.25 veces el promedio, para que el filete pueda redistribuir.
- **Bordes**: la sección de la cartela junto a cada borde se verifica con la interacción de
  cortante, fuerza normal y momento del Manual (Parte 9).

## Cartela empernada a la viga

Dos ángulos, uno a cada lado de la cartela, se empernan a ella y al ala de la viga. Se elige en
*Unión a la viga* de cada cartela, junto con los *pernos por línea*, la distancia *desde la cara de
la columna* a los ángulos y la *holgura* entre la cartela y el ala. Los ángulos se describen en la
página *Cartela a la viga* (son iguales arriba y abajo) y usan los pernos de *Cartela a la columna*.

- La unión toma el cortante H<sub>b</sub>, la fuerza normal V<sub>b</sub> y el momento
  M<sub>b</sub>. El momento se suma a la fuerza normal como la tracción (o compresión) uniforme que
  da la misma fuerza en el perno más alejado.
- Con **tracción** se verifican el efecto palanca en los ángulos y en el ala de la viga, y la
  tracción combinada con cortante de los pernos. Un gramil grande dobla más los ángulos; uno muy
  pequeño no deja sitio a los pernos junto al alma de la viga.
- La cartela se verifica en la línea de pernos: corte, bloque de corte y rotura.
- Los ángulos no deben chocar con la placa o los ángulos de la columna ni con el arriostre. En el
  alma de la columna, con alas CJP, empiezan después del extremo de la viga.

Los agujeros del ala reducen la resistencia a flexión de la viga (§F13.1): revíselo en su diseño.

Con la cartela y la viga empernadas a la columna, todo el nudo se arma en obra sin soldar.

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

## Columna HSS

![Cartela en una columna HSS](img/es/ar_hss.png)

Con *La unión llega a: Cara de una columna HSS* la columna es un tubo cuadrado o rectangular, sin
concreto. La cartela va siempre **soldada** a la columna y la viga se une con una **placa simple**
convencional. Cada una puede ir de dos maneras:

- **En la cara**: una sola pared toma la fuerza normal H<sub>c</sub> y se dobla como una losa.
- **Pasante** (*Cartela pasante*, *Placa pasante*): cruza el tubo por dos ranuras y se suelda a las
  dos caras, que comparten H<sub>c</sub>. Resiste cerca del doble; a cambio hay que ranurar el
  tubo.

El reparto de la fuerza del arriostre es el mismo, con e<sub>c</sub> igual a la mitad del lado del
tubo en la dirección de la viga. En un tubo rectangular, la unión llega a la cara angosta salvo que
se marque *HSS: la unión llega a la cara más ancha*. El acero vacío es A500 Gr. C.

La pared se verifica con la Guía de Diseño 24 de AISC (2.ª ed., Tabla 8-2), con B el ancho de la
cara, t el espesor de diseño, L el alto de la cartela en la columna, β = t<sub>p</sub>/B y φ = 1.00
(Ω = 1.50):

- **fuerza normal**: R<sub>n</sub> = F<sub>y</sub> t² [2 (L/B)/(1 − β) + 4/√(1 − β)] Q<sub>f</sub>,
  y el doble si es pasante;
- **momento** M<sub>c</sub> del borde: M<sub>n</sub> = F<sub>y</sub> t² L [B/(2L) + 2/√(1 − β) +
  (L/B)/(1 − β)] Q<sub>f</sub>;
- la **suma** de las dos razones no debe pasar de 1;
- **corte de la pared** a los dos lados de la cartela (§J4.2).

Q<sub>f</sub> = 1 − 0.3 U (1 + U) baja la resistencia cuando la cara ya está comprimida: U sale de la
carga axial **Nc** (positiva en compresión) y del momento **Mc** de la columna que comprime esa cara.
Los dos se dan en Cargas. Con la cara en tracción, Q<sub>f</sub> = 1.

Criterios del programa, del lado seguro:

- Las placas que empujan o tiran **a la vez** de la misma cara (la cartela y la placa de la viga, o dos
  cartelas) se revisan también como **un solo mecanismo** de líneas de fluencia, desde la primera
  hasta la última.
- Con cartela pasante, V<sub>c</sub> y M<sub>c</sub> se dejan completos en la cara de la unión.
- Las dos **paredes laterales** toman la fuerza normal de la unión y el cortante de la columna
  (§J10.6, con el área de §G4).

Límites que se revisan una vez: B/t hasta 40; F<sub>y</sub> hasta 52 ksi y F<sub>y</sub>/F<sub>u</sub> hasta
0.8 (se acepta A500 Gr. C); la cartela con sus filetes dentro del ancho plano, B − 3t; y la distancia al
**extremo de la columna**, que se da desde el ala superior de la viga (Ec. K1-7). La placa de la viga se
verifica como en el tema *Corte simple*: su pared, sus filetes y, en la cara, el punzonamiento.

No se ofrece aquí:

- **Ángulos** entre la viga y la columna: no hay un procedimiento publicado para la fuerza axial, y un
  arriostre siempre deja una.
- **SCBF**: solo pórticos ordinarios (OCBF). No hay un procedimiento publicado para que la unión al
  tubo gire 0.025 rad.

**Modelo CalculiX.** Lleva el tubo real, de esquinas rectas y con dos capas de sólidos en la pared. Una
cartela pasante es una sola pieza que cruza el tubo por dos ranuras; solo la unen los filetes de sus dos
caras. Además de las verificaciones de siempre:

- **Pared del tubo**: su desplazamiento junto a cada placa, respecto a las paredes laterales, no pasa de
  3 % de B. Es el límite último de IIW y CIDECT, no de AISC: más allá la pared trabaja como una
  membrana y la fuerza sigue creciendo.
- **Filetes a lo largo del tubo**: se verifican con un reparto plástico en equilibrio con la fuerza y el
  par de cada filete: f = N/L ± 4M/L² a través y V/L a lo largo. Como la pared se dobla, los resortes
  rígidos del modelo darían un pico en los extremos que un filete dúctil reparte.
- **Columna**: Nc y Mc actúan con las demás cargas, y Mc comprime la cara de la unión. Si la columna
  termina cerca, el tubo del modelo también termina ahí, abierto, y se fija abajo.
- **ASD**: el modelo lleva 1.5 veces las cargas y las resistencias de diseño LRFD, que es la misma
  seguridad.

Si no cumple la pared, lo que más ayuda es hacer pasante la cartela, después aumentar el espesor del
tubo y, por último, alargar la cartela en la columna. El ejemplo `examples/arriostres_columna_hss.ocnx`
tiene cuatro uniones.

## Estados límite

| Pieza | Verificaciones | Referencia |
|---|---|---|
| Arriostre | Fluencia y rotura en la sección neta efectiva; soldadura y corte de las paredes del HSS; pernos y bloque de corte de los ángulos | §D2, §D3, §J2.4, §J3, §J4 |
| Arriostre de perfil W | Alma y alas: pernos y bloque de corte; T, ángulos y placas: fluencia, rotura, bloque de corte, compresión, soldadura | §D3, §J3 a §J5; Guía 29 |
| Cartela | Whitmore: fluencia, rotura y pandeo; bloque de corte; corte junto a la soldadura; bordes de la viga y de la columna | §J4; Manual Parte 9 |
| HSS empernado | Placa: fluencia, rotura, bloque de corte, corte junto a los filetes; pernos; placa y cartela con la excentricidad a compresión | §J3, §J4, §E3, §H1; ASI TN003 |
| Cartela empernada a la viga | Pernos, ángulos, efecto palanca en los ángulos y en el ala de la viga; corte y bloque de corte de la cartela | §J3, §J4; Manual Partes 9 y 10 |
| Soldaduras | Filetes a la viga y a la columna con N, V y M; tamaño y longitud mínimos | §J2; Manual Parte 13 |
| Viga | Fluencia, aplastamiento y, entre dos cartelas que empujan, pandeo del alma | §J10.2, §J10.3, §J10.5 |
| Unión a la columna | Pernos, placa o ángulos, bloque de corte de la cartela y del alma de la viga | §J3, §J4; Manual Partes 9 y 10 |
| Columna | Fluencia y aplastamiento del alma, corte del alma, efecto palanca en el ala; líneas de fluencia en el alma | §J10; Manual Parte 9; Guía 29 |
| Columna HSS | Líneas de fluencia de la pared con fuerza y momento, corte de la pared y de las paredes laterales; límites del tubo | Guía 24, Tabla 8-2; §K1, §J4.2, §J10.6 |
| Disposición | Separaciones, distancias al borde, filetes mínimos y espacio entre las piezas | §J2.2b, §J3.4 a §J3.6 |

Las verificaciones de disposición no dependen de las cargas y aparecen una sola vez, en el
bloque **Disposición de pernos**. Un valor fuera de los límites hace que la conexión no
cumpla.

El modelo CalculiX agrega sus propias verificaciones (ver *Modelo CalculiX*).

Con un sistema sísmico elegido se agregan los requisitos de AISC 341 (ver *Diseño sísmico*).

No se verifican: la resistencia de los arriostres, la viga y la columna como miembros; ni la
fuerza adicional en las cartelas cuando el pórtico se deforma y abre o cierra el ángulo entre la
viga y la columna, salvo en SCBF, donde las curvas prueban ese giro.

## Diseño sísmico

En la página *Sismo* se elige el sistema de AISC 341-22: pórtico **ordinario** (OCBF, §F1) o
**especial** (SCBF, §F2). Sin sistema, el cálculo es solo el de AISC 360. La idea es que el
arriostre fluya en tracción y pandee en compresión sin que la unión se rompa antes, así que la
unión se diseña para la **resistencia esperada** del arriostre y no para la fuerza del análisis:

- tracción: T = R<sub>y</sub> F<sub>y</sub> A<sub>g</sub>
- compresión: C = lo menor entre T y F<sub>ne</sub> A<sub>g</sub> (OCBF) o F<sub>ne</sub>
  A<sub>g</sub> / 0.877 (SCBF), con F<sub>ne</sub> de §E3 y R<sub>y</sub> F<sub>y</sub> en lugar
  de F<sub>y</sub>
- después del pandeo (SCBF): 0.3 C

R<sub>y</sub> y R<sub>t</sub> salen de la Tabla A3.2. La compresión necesita el **largo** y el
factor **K** del arriostre; sin el largo se toma C = T, del lado seguro, y la esbeltez no se
verifica. Las fuerzas se dividen entre α<sub>s</sub> (1.0 en LRFD y 1.5 en ASD).

**Combinaciones**. En SCBF, cada combinación con sobrerresistencia (o cada combinación sísmica, si
no hay) se cambia por dos: **SCBF-a**, con los arriostres en su resistencia esperada, y
**SCBF-b**, con el que va a compresión en su resistencia después del pandeo. El sentido de cada
fuerza es el del caso de sismo. En OCBF se quedan las combinaciones con sobrerresistencia y la
fuerza de cada arriostre se limita a la esperada. En los dos sistemas la viga equilibra el cambio:
la fuerza horizontal que el nudo pasa a la columna es la de la combinación. Es una interpretación
del programa; si el análisis del pórtico da otra fuerza en la viga, póngala en el caso de carga.

En estas combinaciones, las resistencias que dependen del acero del propio arriostre (corte de sus
paredes, aplastamiento, bloque de corte y, en OCBF, rotura de la sección neta) usan
R<sub>y</sub> F<sub>y</sub> y R<sub>t</sub> F<sub>u</sub>. La fluencia del arriostre no se
verifica, porque es lo que se busca; en SCBF la sección neta se verifica con el requisito de área.

**Requisitos de la unión** (bloque **AISC 341-22** de los resultados):

| Requisito | OCBF | SCBF |
|---|---|---|
| Relación ancho a espesor del arriostre (Tabla D1.1a) | λ<sub>md</sub> | λ<sub>hd</sub> |
| Esbeltez L<sub>c</sub>/r hasta 200 | | Sí |
| Área neta efectiva no menor que la bruta, o placas de refuerzo | | Sí |
| Zona libre de la cartela | | Sí |
| Filetes de la cartela más resistentes que ella: 0.6 R<sub>y</sub> F<sub>y</sub> t / α<sub>s</sub> | | Sí |
| Giro de 0.025 rad, o unión para el momento de las rótulas | | Sí |

**Placas de refuerzo**. La ranura del HSS y los agujeros de los ángulos quitan área, y en SCBF el
arriostre debe fluir en toda su longitud. Las placas devuelven esa área: una en cada cara paralela
a la cartela en los HSS rectangulares, una barra a cada lado y a 90° de la ranura en los HSS
redondos y PIPE, una sobre cada ala saliente en los ángulos. Se dan su
espesor, su ancho, su filete y su largo a cada lado de la **sección reducida** (el fin de la
soldadura a la cartela, o el último perno); el filete de cada lado debe desarrollar la fluencia
esperada de la placa. En un HSS ranurado la placa es más larga que la suma
de los dos largos: cruza también el tramo de ranura entre el fin de la soldadura y el borde de la
cartela.

**Arriostres de perfil W**. Se verifica el ancho a espesor de las alas, b<sub>f</sub>/2t<sub>f</sub>, y
del alma. En OCBF sirven las dos uniones. En SCBF el área neta efectiva se alcanza solo con las alas
y el alma unidas, de una de estas formas:

- piezas **soldadas** al arriostre, con el filete transversal: no hay agujeros y U = 1;
- piezas **empernadas**, con una placa de refuerzo en la cara exterior de cada ala, bajo los
  ángulos. Empieza en el extremo del arriostre, así que solo se da su largo hacia el arriostre,
  desde el último perno.

El arriostre termina, para la zona libre, donde terminan sus piezas.

![Placas y barras de refuerzo de la sección neta](img/es/arriostres_refuerzo.png)

El área neta efectiva es U (A<sub>n</sub> + A<sub>r</sub>), con U = 1 − x̄/l y el x̄ del arriostre y
las placas juntos. En un **HSS redondo** la barra solo toca el tubo en el medio: la separación bajo
sus bordes no debe pasar de 3/16 in. La que pasa de 1/16 in se resta del filete, y la pared que se
aleja reduce además su garganta. Con barras cuadradas angostas esas pérdidas son pequeñas.

**Zona libre de la cartela**. Cuando el arriostre pandea fuera del plano, su extremo gira y la
cartela debe doblarse sin romperse. Para eso se deja una franja libre entre la punta del arriostre
y los bordes sujetos:

![Zona libre de la cartela](img/es/ar_sismico.png)

- **Lineal**: 2 veces el espesor, desde la recta perpendicular al arriostre que pasa por el punto
  sujeto más avanzado.
- **Elíptica**: 8 veces el espesor, desde una elipse que une los extremos de los bordes sujetos,
  con centro en la esquina opuesta. Da cartelas más pequeñas. El extremo completo del arriostre
  debe quedar fuera de la franja.

**Giro de la unión** (§F2.6b). Con placas o ángulos la unión de la viga y las cartelas debe girar
0.025 rad. Se comprueba de dos maneras: que las separaciones con la columna no se cierren con ese
giro, tomado alrededor de la mitad del alto de la unión, y que en las curvas momento-giro de
CalculiX, en los dos sentidos, nada se rompa antes: un perno en su deformación última, un filete de
las placas en su resistencia nominal, una pieza que no sea la viga con 5 % de deformación plástica
o un momento que baja más de 20 % desde su máximo. Con dos cartelas la unión suele ser más fuerte
que la viga, que gira con una rótula junto a ellas: por eso la viga tiene aquí su resistencia
esperada (R<sub>y</sub> F<sub>y</sub>), que es la que la unión debe soportar. Los filetes de las cartelas no cuentan aquí: el requisito de la
tabla los hace más resistentes que la cartela, que fluye junto a ellos. Con un sistema SCBF esas
dos curvas se resuelven aunque la casilla de las curvas esté sin marcar, y entran en el veredicto.

Con la viga de **alas CJP** se usa la otra opción: la unión resiste un momento de 1.1 veces la
resistencia esperada de la viga o la suma de las columnas, lo que sea menor, entre
α<sub>s</sub>. Al ala de la columna las soldaduras CJP toman las alas y la placa del alma se
verifica con el cortante de las rótulas, que usa la *luz libre de la viga*. Al alma de la columna
el momento se suma al de la combinación. El modelo CalculiX no lleva ese momento.

En las combinaciones de capacidad, el arriostre del modelo CalculiX tiene su resistencia esperada
(R<sub>y</sub> F<sub>y</sub> y R<sub>t</sub> F<sub>u</sub>), porque la fuerza que se le aplica es
justo la que lo hace fluir. Las placas de refuerzo comparten los nodos del arriostre: sus filetes
se verifican solo con las fórmulas.

Fuera del alcance: las fuerzas de capacidad en el diseño de la viga y la columna, su relación
ancho a espesor, el empalme de la columna y el arriostramiento lateral de la viga.

## Modelo CalculiX

El modelo incluye un tramo de la columna y otro de la viga, las cartelas, sus placas o ángulos y
el extremo real de cada arriostre: el tubo con su ranura y sus cuatro filetes (y su placa con sus
pernos, si es empernado), o los ángulos con sus pernos. Todo es acero elastoplástico; la viga, la columna y el arriostre quedan elásticos
lejos de la unión.

- **Pernos**: cada plano de corte sigue la curva fuerza-deformación de la Parte 7 del Manual con
  la resistencia de diseño del perno (corte o aplastamiento). Las piezas y las cartelas
  tienen sus agujeros, sin holgura, y el perno sigue el movimiento medio del acero bajo su cabeza. En
  el ala de la columna y en el de la viga trabajan también a tracción, con el efecto palanca que sale del contacto.
- **Arriostre de perfil W**: el modelo tiene el extremo del perfil, sus placas de refuerzo y cada
  pieza (T, ángulos o placas) con sus pernos y sus filetes a lo largo. La fuerza se reparte entre el
  alma y las alas según la rigidez de las piezas, así que cada grupo puede tomar algo más o menos que
  con el reparto por áreas de las fórmulas. Los rellenos se toman rígidos, y dos ángulos espalda con
  espalda trabajan como una T. No está el filete transversal, cuya resistencia no se
  cuenta. Las piezas y el perfil tienen sus agujeros, pero el modelo no incluye la rotura: la sección
  neta y el bloque de corte se verifican con las fórmulas. La fuerza de los
  pernos de las piezas se verifica a corte, sin la tracción que les da la excentricidad de los
  ángulos.
- **Filetes**: unen los bordes con resortes muy rígidos; su fuerza se verifica con la
  resistencia direccional de §J2.4. En los bordes largos la demanda es la recta que mejor sigue
  la fuerza a lo largo del filete, sin los picos locales; en la ranura del tubo y en las piezas
  de un W, la media de cada filete.
- **Viga con alas CJP**: las alas se unen a la columna (o, en su alma, a las placas de conexión) y
  no se verifica esa soldadura, tan resistente como el ala; el alma lleva sus agujeros de acceso,
  con las medidas mínimas de §J1.6, y solo se une a la columna por la placa empernada.
- **Alma de la columna**: se modela con dos capas de sólidos y se dobla con las fuerzas de la
  cartela y de la viga. Las placas de conexión van soldadas a las alas de la columna y no a su
  alma, como supone el diseño. Con *Unión igual del otro lado* el plano medio del alma no se mueve
  en la dirección de la viga.
- **Contacto** sin fricción entre las placas o ángulos y la cartela, el alma y el ala de la viga
  y la columna. La placa de un HSS empernado apoya en un lado de la cartela, así que su
  excentricidad ya está en el modelo; la curvatura inicial va en el mismo sentido.
- **Cargas**: todas a la vez. La reacción y la fuerza axial de la viga se aplican de modo que su
  resultante pase por la cara de la columna, como supone el método de fuerzas uniformes.

**Pandeo de la cartela**. El cálculo usa grandes desplazamientos y cada cartela parte con una
pequeña curvatura fuera del plano: 1/200 de su longitud libre (la imperfección equivalente de EN
1993-1-5, Anexo C), al menos 2 mm. El extremo del arriostre puede moverse a un lado, pero no
girar fuera del plano, como en un arriostre largo y rígido. Si la cartela pandea, el modelo deja
de tomar carga: el reporte da la parte alcanzada y la conexión no cumple.

El reporte compara la fuerza en cada borde con la del método de fuerzas uniformes. Es normal que
no coincidan: el método da un reparto admisible y el FEM el que corresponde a la rigidez de cada
borde. Suele pasar más fuerza vertical por la soldadura a la viga, que es más rígida que los
pernos de la columna. Con dos arriostres, la reacción de la viga baja también en parte por las cartelas:
las tres uniones a la columna trabajan en paralelo. Con
la cartela soldada y la viga CJP, la esquina es muy rígida y la cartela toma parte del momento de
la viga, que el método analítico deja entero en las alas. El
acortamiento de la columna bajo su fuerza axial (Nc) también carga un poco las cartelas en el FEM;
el método analítico no lo incluye.

Las verificaciones del FEM son: la deformación de los pernos contra la última (0.34 in, Manual
Parte 7), la tracción con cortante de los pernos de la columna y del ala de la viga, los filetes, la deformación
plástica de cada pieza (hasta 5 %) y la carga alcanzada. El cortante de la columna (Vc) solo entra
en el cálculo analítico.

## Curvas de la unión

Con *Curvas de la unión con CalculiX* marcado en *Identificación*, Resolver agrega estos modelos:

- **Fuerza-desplazamiento de cada arriostre**, en tracción y en compresión. Su extremo se mueve
  a lo largo del eje hasta pasar la resistencia de la unión. El desplazamiento descuenta el
  alargamiento elástico del tramo de arriostre y el movimiento de la columna. K<sub>i</sub>, la
  rigidez secante a un tercio del máximo, sirve como resorte axial en el modelo de la estructura.
- **Momento-giro** de la unión de la viga con las cartelas. Aunque la viga tenga una unión
  simple, la cartela rigidiza la esquina: la curva da el momento que toma el nudo cuando el
  pórtico se deforma. El reporte da también los largos de viga con los que la unión se puede
  tomar como rígida o como simple.

Las curvas usan resistencias nominales, sin factores: describen el comportamiento, no la
resistencia de diseño. Terminan donde un perno llega a su deformación última, un filete a su
resistencia nominal o la fuerza deja de crecer, lo primero que ocurra; en una columna HSS, también
donde su pared se desplaza 3 % de su ancho. No entran en el veredicto, salvo el giro que exige un SCBF (ver
*Diseño sísmico*): entonces se resuelve la curva momento-giro en los dos sentidos.
Cada curva es un modelo aparte y puede tardar varios minutos; se pueden desmarcar mientras se
afina el diseño.

## Cargas y reporte

Casos de servicio con P1 y P2 (fuerza de los arriostres superior e inferior, tracción
positiva), V (reacción de la viga, hacia arriba sobre ella), N (fuerza axial de la viga más
allá de las cartelas, tracción positiva), M (solo con alas CJP, positivo con el ala superior en tracción) y Vc y Nc (cortante y fuerza
axial de la columna en la unión, con Nc positiva en compresión). Con una columna HSS se agrega
Mc, el momento de la columna que comprime la cara de la unión. Las columnas que no aplican se ocultan. Las combinaciones
ASCE 7 se generan de los tipos de los casos, con el viento y el sismo en los dos sentidos, y
se pueden editar.

En *Cargas* se marcan las combinaciones que se resuelven con CalculiX. El reporte da los datos,
el modelo y su malla, la disposición, las cargas, los resultados del FEM (von Mises, deformación
plástica, desplazamiento, presión de contacto y fuerza en cada borde), las verificaciones de cada
combinación con su desarrollo, las curvas, las recomendaciones para lo que no cumple y las notas
de instalación. Se exporta a HTML, PDF y Word.

## Validación

El motor se comprobó en OpenConex contra los ejemplos 5.1 a 5.7 de la Guía de Diseño 29 de
AISC (`tests/bracing/`): caso general, los tres casos especiales y la unión al alma de la
columna. El reparto de fuerzas y los estados límite comunes coinciden con diferencias de 0.5
a 2 %. El programa es más exigente que la Guía en dos puntos: cuenta solo la parte de la
sección de Whitmore que queda dentro de la cartela, y usa K = 0.65 en vez de 0.50 en el
pandeo. El extremo del HSS ranurado y la disposición se comprobaron con cálculos a mano, y
el equilibrio de cada cartela y del nudo se comprueba en todas las configuraciones. La
excentricidad del HSS empernado y la cartela con ángulos sobre la viga se comprobaron solo a
mano: no se halló un ejemplo publicado con las reglas de AISC.

El arriostre W unido por el alma con dos T se comparó con el ejemplo 5.5 de la Guía 29: coincide
dentro de 0.7 % con los agujeros de la norma de 2010 que usa la Guía, y con los de la 360-22 da
hasta 4 % menos. En el bloque de corte de las T la Guía cuenta dos veces el área a tracción y el
programa una. La unión por las alas y los requisitos sísmicos de los perfiles W se comprobaron con
cálculos a mano: no se halló un ejemplo publicado.

La parte de AISC 341 se comparó con los ejemplos 5.2.4 (OCBF), 5.3.9 y 5.3.10 (SCBF, zona libre
2t y 8t) del Seismic Design Manual, 3.ª edición, y 6.1a (SCBF) de la Guía 29. Coinciden dentro
de 1.5 % las resistencias esperadas del arriostre, el ancho-espesor, el área neta, el bloque de
cortante, las soldaduras, el alma de la viga y de la columna y la posición de la zona libre.
Diferencias que conviene conocer:

- El reparto de fuerzas usa el método de fuerzas uniformes y, con la cartela soldada a la viga
  y a la columna, reparte el momento entre los dos bordes. El ejemplo 5.3.9 lo deja todo en la
  columna, el 6.1a en la viga y el 5.3.10 usa el método de fuerzas paralelas.
- El ejemplo 5.3.9 abre la sección de Whitmore a 20° y el programa a 30°, sin salir de la
  cartela: el ancho sale hasta 9 % mayor.
- El filete de la cartela se pide siempre para 0.6 R_y F_y t_g. El ejemplo 5.3.9 usa la
  excepción de F2.6c.4 y pone 7/16 in donde el programa pide 9/16 in.
- El giro de 0.025 rad con unión simple, las placas de alma con alas CJP y el empalme articulado
  de la viga no se compararon.

La unión a una columna HSS se comparó con el ejemplo 8.1 de la Guía 24 (HSS8X8X1/4 A1085, arriostre a
45°): la pared resiste 25.8 kips en LRFD y 16.8 en ASD con la cartela en la cara, y el doble con la
cartela pasante. El programa da lo mismo dentro de 1 %. El mecanismo común de varias placas y las
paredes laterales se comprobaron a mano.

El modelo CalculiX de esa unión se comparó con el mecanismo común de la cartela y la placa de la viga en
un tubo delgado, HSS8X8X1/4 A500 Gr. C con placas de 1/2 y 3/8 in y la columna sin carga. Fuerza del
arriostre, sin factores:

| Unión | CalculiX, a 3 % de B | Mecanismo de fluencia | Relación |
|---|---|---|---|
| En la cara, tracción | 183 kN | 206 kN | 0.89 |
| En la cara, compresión | 157 kN | 206 kN | 0.76 |
| Pasante, tracción | 321 kN | 413 kN | 0.78 |

El modelo es más exigente que el mecanismo: en un tubo de pared delgada puede regir. La fuerza sigue
creciendo después de 3 % de B, y a compresión la pared hundida es menos rígida que a tracción. Son
valores con la malla normal: con la columna un tercio más fina el de compresión baja 3 %, y con la
malla rápida (20 mm) los tres salen de 13 a 15 % más altos, así que un tubo delgado se debe comprobar con la
normal. No se comparó con ensayos.

El modelo CalculiX de la unión del ejemplo 5.5, con una malla rápida, da el mismo modo de falla que
las fórmulas: manda la cartela. En compresión pandea con 390 kips y en tracción fluye y llega a
432 kips, sin perno ni filete en su límite. La resistencia nominal de la cartela en la Guía es de
326 kips a pandeo y 340 kips a fluencia. No se halló un ensayo publicado de este tipo de unión para
contrastar el modelo.

En el modelo CalculiX se comprueba que las fuerzas de los bordes equilibren cada arriostre y la
unión de la viga, y que el resultado no cambie con una malla más fina.
