# Nudo libre

Un nudo libre no parte de una configuración conocida: usted agrega **barras** y **operaciones**
(cortes, placas, trozos de perfil, pernos, soldaduras y concreto con sus anclas) hasta armarlo, y CalculiX lo resuelve completo.

Los pernos, las soldaduras y las secciones se verifican con AISC 360-22 y las fuerzas del modelo, y las anclas en concreto con ACI 318-19; las
placas y las barras, con su deformación plástica y su pandeo. Algunos estados límite dependen solo del
modelo. Si la conexión está en el catálogo, use su tipo, porque ahí están todas las fórmulas de la norma;
si necesita cambiarle algo que su tipo no permite, conviértala en nudo libre.

## Cómo se arma un nudo

1. En *Geometría › Barras*, dé el perfil y la dirección de cada barra. Al menos una **sostiene el
   nudo**: sus extremos son los apoyos del modelo.
2. En *Geometría › Operaciones*, agregue lo que une las barras. Las operaciones se hacen en el orden
   de la lista, y cada una puede usar las piezas de las anteriores.
3. En *Cargas*, dé las fuerzas de cada barra.
4. En *Análisis*, use *Resolver*. *Verificación* muestra el resultado y *Reporte* genera la memoria.

El dibujo se actualiza con cada cambio y muestra en rojo la barra o la operación elegida. Si una
operación no se puede hacer, aparece en rojo en la lista con el motivo, y el dibujo llega hasta la
anterior. *Ctrl+Z* deshace.

## Empezar desde el catálogo

Hay dos formas de no empezar de cero:

- **Proyecto › Convertir en nudo libre** copia la conexión seleccionada como nudo libre, con sus barras,
  piezas, casos de carga y combinaciones. La original no cambia.
- **Proyecto › Agregar conexión**, familia *Nudo libre desde el catálogo*, empieza con los datos iniciales
  del tipo elegido.

El nudo que resulta se edita como cualquier otro. Un aviso dice lo que **no** lleva de la conexión original,
por ejemplo los límites de medidas de AISC 358 o las ranuras cortas de una placa. Las fuerzas pasan a los ejes de
cada barra y se aplican en la misma sección que en la conexión original. Cada parte del nudo libre queda
con sus medidas, así que un cambio en una barra no mueve los pernos ni las placas.

Todos los tipos se convierten, pero algunas opciones no: el refuerzo de los arriostres de ángulos en una placa base, los rigidizadores en las
esquinas de una columna de tubo rectangular, la placa de extremo de momento contra el alma de la columna, el ala
superior inclinada de una viga sobre columna, una columna que se inclina hacia el lado de la viga, el empalme de un
solo ángulo de alas desiguales, los refuerzos de un arriostre de ángulos, los pares de ángulos en el alma de un
arriostre W, el asiento deslizante sobre acero y el relleno soldado bajo un cordón empalmado. El programa dice el motivo en cada
caso.

Una **placa doblada** convertida puede no cumplir por la deformación de su filete aunque cumpla en el catálogo. El
modelo cuenta la fuerza que separa la placa de la viga junto al doblez, y la fórmula del Manual no.

## Perfiles y sus piezas

![Piezas y ejes de cada perfil](img/es/fl_perfiles.png)

Las barras y los trozos de perfil pueden ser W, T (WT, MT y ST), canales (C y MC), ángulos (L), ángulos
dobles (2L), HSS rectangulares, cuadrados o redondos, tubos (Pipe) y vigas armadas. Cada pared plana es una pieza, con el nombre de su lado en los ejes de la barra.
Un ángulo tiene el ala larga en z y la corta en y; en un ángulo doble SLBB, al revés.

Todas las paredes tienen espesor constante y esquinas vivas. Un tubo queda así con cerca de 3.5 % más de
área, y un canal lleva el espesor medio de sus alas.

![Perfil T, tubo redondo, soldadura de ranura y pernos en un tubo](img/es/fl_piezas.png)

Un **tubo redondo** se modela con caras planas y la misma área. Cada cara se nombra con su ángulo: 0° mira al eje y
de la barra y 90° al eje z. Sus esfuerzos locales junto a una arista son menos exactos que los de una pared plana.

**Secciones con sus propias medidas.** El dato *Sección* deja elegir una del catálogo de AISC o una de estas, con un
campo para cada medida. Empieza con las medidas del perfil que estaba elegido.

![Medidas de las secciones propias](img/es/fl_propias.png)

También se pueden escribir como un nombre en *Perfil*, en milímetros o, si termina en `in`, en pulgadas:

| Sección | Nombre | Orden de las medidas |
|---|---|---|
| I armada de alas iguales | `PL600X200X20X12` o `PL24X8X3/4X1/2in` | d, b_f, t_f, t_w |
| I armada de alas distintas | `PI600X200X16X300X25X12` | d, b_1, t_1, b_2, t_2, t_w |
| Cajón de placas | `BOX400X300X20X16` | d, b, t_1, t_2 |
| Tubo rectangular, cuadrado y redondo | `RHS200X100X8`, `SHS150X8`, `CHS168.3X8` | d, b, t; b, t; D, t |
| Canal | `U200X75X11X8` | d, b_f, t_f, t_w |
| Ángulo y ángulo doble | `L100X75X8mm`, `2L100X75X8mm` (siempre con su unidad) | a, b, t |
| T | `T200X200X16X10` | d, b_f, t_f, t_w |

- En un tubo, el espesor es el de diseño. AISC usa 0.93 veces el nominal en los tubos A500 y el nominal en los A1085.
- Al cambiar de tipo de sección, el programa pone un acero usual. Revíselo.
- El modelo toma las soldaduras entre las placas de una I armada, un cajón o una T armada como continuas. Verifíquelas aparte.
- En una I de alas distintas, el eje de la barra pasa por su centroide, que no está a media altura.

## Barras

Los ejes del nudo son x e y horizontales y z hacia arriba. Los de una barra son x a lo largo,
alejándose del nudo, z en el plano de su alma y y perpendicular al alma (la figura de arriba los muestra en
cada perfil). En una barra vertical hacia
arriba, su eje z coincide con el eje x del nudo.

| Dato | Qué es |
|---|---|
| Dirección en planta | Ángulo desde el eje x del nudo hacia el eje y |
| Pendiente | Ángulo sobre la horizontal: 90 es una columna hacia arriba y −90 una hacia abajo |
| Giro sobre su eje | Con 0 el alma queda en un plano vertical |
| Separación entre los ángulos | De un ángulo doble, entre sus espaldas. Vacío: la de su designación |
| Eje de los datos | Punto de la sección que va al nudo: el centroide, o el talón de un ángulo o la espalda de un canal |
| Excentricidad en y y en z | Del nudo a ese punto, en los ejes de la barra |
| Sostiene el nudo | Sus extremos son los apoyos |
| Sigue al otro lado del nudo | La barra es continua, como una columna que pasa |
| Extremos | De una barra continua que sostiene el nudo: articulados o empotrados |
| Largo | Del nudo al extremo del modelo. Vacío: tres veces la mayor dimensión del perfil |

Con *Talón o espalda*, las piezas medidas en los ejes de la barra se miden desde el talón, que es como se dan
los gramiles. Las fuerzas actúan siempre en el centroide.

Un ángulo simple o un canal cargado en su centroide se tuerce y se dobla si la unión toma solo un ala: el modelo
lo incluye. Deje libres solo las direcciones en que la barra trae fuerza.

Las barras quedan elásticas a más de un peralte de las uniones.

## Operaciones

El botón *Agregar* pone la operación nueva después de la elegida. *Par de rigidizadores* agrega dos
placas de altura completa a la barra que sostiene el nudo, con sus filetes al alma y a las alas; luego
se pueden mover o cambiar como cualquier placa.

### Corte

Corta una barra con la cara de una pieza, con una holgura si se quiere, o con un plano. Siempre queda el
lado del extremo lejano. *Holgura adicional del alma* corta el alma más atrás que las alas: es la de una viga con las alas soldadas a
la columna y el alma apernada a una placa. Sin ella, el alma toca la cara y la empuja. En el corte con un plano se dan un punto y la dirección de lo que queda, en ejes
del nudo.

### Recorte en el extremo

Quita una esquina de una barra en su extremo del nudo, después de cortarla. *Ala y alma* es el despatinado de
una viga que llega a otra de la misma altura; su profundidad se mide desde la cara exterior del ala. *Solo
alma* es el agujero de acceso para soldar el ala; su profundidad se mide desde la cara interior.

### Sección reducida

![Altura variable y sección reducida](img/es/fl_altura.png)

Recorta en arco los dos bordes de las dos alas de una viga W cerca de su extremo (RBS). La distancia *a* se mide
desde el extremo de las alas, así que la operación va después del corte de la viga. *c* es la profundidad a la
mitad del largo *b*. Deben quedar al menos cuatro décimos del ancho del ala. Los límites de AISC 358 para a, b y c no
se revisan aquí: están en la conexión a momento del catálogo.

### Altura variable

Inclina un ala de una barra W o armada hacia la otra, a partir de una distancia del nudo, y corta el alma con
ella. El ala queda en tres tramos: el recto, que conserva su nombre, el inclinado y el que vuelve a ser
paralelo. Los tramos nuevos se eligen por su número en las operaciones que siguen. Antes del quiebre tiene que haber
un tramo recto. En una barra continua, repita la operación con *El que sigue detrás* para el otro lado.

En cada quiebre el ala empuja o tira del alma. El modelo incluye esa fuerza; si la deformación o el pandeo no
cumplen, agregue un par de rigidizadores ahí. La fuerza de la barra se sigue aplicando en el eje del perfil original.

Una **acartela** debajo de una viga se arma con placas: el alma con su contorno y el ala en tramos.

### Ranura en un tubo

Abre las paredes del extremo de un HSS que la placa atraviesa, con el espesor de la placa y sin holgura. La
placa va antes en la lista, y después se sueldan los bordes de la ranura a sus caras: en la soldadura, elija
el tubo entero como pieza y la placa como cara.

En una barra continua la ranura es una abertura en cada pared que la placa atraviesa, y su largo no se usa. Así pasa
una placa por el cordón de una armadura o por la columna.

### Cruce de tubo y placa

Une un tubo que sigue de largo con una placa perpendicular a él, como el diafragma de una columna HSS. La placa va antes en
la lista y debe ser más grande que el tubo. Elija cuál de los dos queda entero:

- **El tubo**: la placa se abre y lo rodea. Es el *diafragma exterior*.
- **La placa**: el tubo se corta y la placa pasa entera. Es la *placa pasante*. Las caras del tubo quedan en tramos: el que
  tiene el nudo conserva su nombre y los otros se eligen por su número, *cara +z, tramo 2*.

Después se sueldan. Con el tubo entero, la pieza es la placa y la cara es el tubo; con la placa entera, la pieza es el tubo y la
cara es la placa. Haga el cruce antes de poner agujeros en el tubo. El modelo no lleva holgura entre la placa y el tubo.

### Placa

Una placa plana de espesor constante, rectangular o con el contorno dado por sus vértices. *Recortar
con* la corta con la cara de otras piezas: es la forma más simple de que llegue justo a la cara de una
columna. Si la placa se mide en los ejes de una barra, queda el lado del extremo lejano de esa barra;
si no, el lado donde está su centro.

### Trozo de perfil

Un pedazo de perfil que se usa como accesorio: los ángulos de una unión a corte, un asiento, una tee
hecha con otra pieza. Se coloca por el punto medio de su **talón** (la espalda de un canal, la cara
exterior del ala de una T o el centro de un W o un tubo) y dos direcciones: la de su **largo** y la de su **eje z**, que es hacia donde va el ala larga
de un ángulo. El ala corta queda del lado de z × largo: invierta el sentido del largo para pasarla al otro lado.

Si dos ángulos espalda con espalda abrazan un alma, son dos trozos, cada uno a un lado.

Una T va de su ala al extremo de su alma en el sentido de su eje z.

### Posición y orientación

La placa y los grupos de pernos se colocan con su centro (o el origen de sus vértices), en los ejes del
nudo o de una barra. La **orientación** es el plano que los contiene:

- **x-z**: en una barra, paralelo al alma.
- **x-y**: en una barra, paralelo a las alas.
- **y-z**: en una barra, transversal, como un rigidizador.
- **Otra dirección**: dé los ejes u y v.

El primer eje que nombra el plano es u y el segundo es v. El **giro** va de u hacia v.

### Placa de extremo

Una placa contra la cara de una pieza, en el extremo de una barra que se corta a ella. Le faltan sus
pernos y sus soldaduras, que son otras dos operaciones.

### Pernos

Un grupo de pernos a través de dos o más piezas paralelas y en contacto. Marque las piezas en cualquier
orden. Los pernos se dan como una retícula centrada o por la posición de cada uno. El programa hace los
agujeros en todas las piezas.

A corte, cada plano sigue la curva carga-deformación del Manual de AISC, Parte 7. A tracción, el perno se
estira y cede al llegar a su resistencia, pero **el modelo no lo rompe**.

Un perno puede **atravesar un tubo** de lado a lado: marque las dos paredes entre las piezas que une. Toma cortante
en cada lado y no aprieta el tubo.

Un **perno ciego** se aprieta desde un solo lado. AISC 360-22 no da su resistencia, así que el programa pide la
nominal a corte y a tracción de su fabricante y el φ de su informe de ensayo; Ω = 1.5/φ. Sin la de tracción, esa
verificación no se hace y el reporte lo dice.

### Soldadura

Une los bordes de una pieza que tocan la cara de otra. Un filete se deforma según el Manual de AISC,
Parte 8, así que los picos de los extremos se reparten. La penetración completa es una unión rígida. Sin
dar los bordes, se sueldan todos los que tocan la otra pieza, y de cada uno solo el tramo que está sobre
ella.

También une dos piezas **de borde a borde**, como las alas de dos vigas a tope, con penetración completa o parcial. En
la **penetración parcial** dé la garganta efectiva E, la suma de los dos lados. Se verifica con la Tabla J2.5 y su
garganta mínima con la Tabla J2.3. Es una unión rígida en el modelo, sin la deformación de un filete.

Las dos piezas pueden ser un **perfil entero**: así se suelda un tubo por sus cuatro paredes, o las dos alas de
un trozo de ángulo. *Sin soldar al principio* y *Largo soldado* dan un filete parcial en cada borde, medido desde
su extremo más cercano al nudo.

La **ranura acampanada en la esquina de un tubo** llena el hueco entre el redondo de la esquina de un HSS rectangular y una
pieza plana apoyada en esa cara: un ángulo, una placa o el ala de una T tan anchos como el tubo. La *pieza* es la cara del tubo y la
otra es la pieza plana. La garganta sale del proceso de soldadura y del radio exterior de la esquina, 2t (AISC 360-22, Tabla J2.2).
Se verifica como una penetración parcial con esa garganta, y en el modelo también es una unión rígida. Las esquinas del modelo
son vivas, así que la soldadura va en el borde del tubo o, si la pieza
plana termina antes, en el borde de la pieza.

*Borde cepillado: apoya por contacto* es para el extremo de una columna cepillado o fresado (AISC 360-22 §M2.6): la
compresión pasa a la otra pieza por contacto y el filete toma la tracción, el cortante y lo que reste. Sin
marcarlo, toda la compresión pasa por el filete.

### Concreto

![Concreto, anclas y llave](img/es/fl_concreto.png)

Un bloque de concreto contra la cara de una placa: una cimentación, un muro o una columna. Dé su resistencia,
su **espesor** y la distancia del centro de la placa a cada **borde**, en los ejes u y v de la placa. Un borde vacío
quiere decir que el concreto sigue. El dibujo muestra el bloque transparente, con sus anclas.

- **Cara de la placa**: en una placa horizontal *x-y*, u × v apunta hacia arriba, así que la cara de atrás es la de abajo.
- **Se apoya**: *por detrás* para una cimentación, *por sus lados* para un muro o una columna que se flexiona.
- **Mortero**: una capa bajo la placa, con el módulo del concreto. Las varillas que toman cortante pierden ahí un 20 %.
- **Fricción**: con un coeficiente μ, la compresión toma el cortante en las direcciones donde no lo toman las anclas ni la
  llave. Las tres formas no se suman, como en la Guía de Diseño 1.
- **Placa embebida a ras**: la cara exterior de la placa coincide con la del concreto.
- **Placa de la otra cara**: la que reciben los pernos que atraviesan el concreto.

El concreto del modelo es elástico y solo empuja: la placa se levanta donde no hay compresión. No lleva refuerzo.

### Anclas en el concreto

- **Varillas** con tuerca o cabeza abajo, para placas base. Toman cortante si lo marca, lo que supone sus arandelas soldadas a la
  placa.
- **Pernos de cabeza** soldados a la placa, para placas embebidas.
- **Pernos que atraviesan** el concreto hasta la placa de la otra cara.

Las posiciones se dan desde el centro de la placa, como una retícula o una por una. En el modelo, un ancla es un resorte sin adherencia
entre la placa y su cabeza, con el área de su diámetro. Vacíos, el agujero y la arandela son los de la Tabla 14-2 del Manual de AISC.

### Llave de cortante

Una placa vertical, o dos en cruz, soldada debajo de la placa base. Toma todo el cortante en la dirección que elija. Según ACI 318-19
§17.11, se apoya en el concreto solo hasta **dos espesores** de profundidad: una llave más profunda aleja el arrancamiento del
concreto, pero no sube el aplastamiento.

### Piezas que se tocan

Dos piezas cuyas caras se tocan se apoyan una en otra, sin fricción, aunque no compartan pernos: el modelo lo
detecta solo. También se apoya el borde de una pieza que llega a la cara de otra sin soldadura, como una viga
sobre el ala de su asiento. El contacto solo empuja: no sujeta una pieza suelta.

## Cargas

Elija la barra arriba de la tabla. Sus fuerzas van en sus propios ejes, tal como actúan sobre el extremo
de la barra: N positiva en tracción. *Sección de las cargas*, en los datos de la barra, dice a qué
distancia del nudo se dan: el cortante de una viga dado en los pernos no lleva momento ahí, pero sí en la
cara de la columna.

*Fuerzas que trae* deja en la tabla solo las que la barra transmite. En las otras direcciones su extremo
queda sujeto. Una viga suelta de lado, sin nada que la sujete, puede impedir que el cálculo converja.
Una barra comprimida no se desplaza de lado en el plano en el que su combinación no tiene cortante ni momento: ahí
la sostiene el resto de la estructura.

En una placa base con arriostres, marque Vy, Vz, My y Mz en la columna y en los arriostres. Un extremo sujeto se
quedaría con parte del cortante y las anclas o la llave parecerían menos cargadas. Si al concreto le falta más del 5 % del
cortante, la verificación *Cortante que no llega al concreto* no cumple.

La tabla *Lo que llega al nudo* suma las fuerzas de las barras en los ejes del nudo. La barra que lo
sostiene toma esa suma como reacción. Si quiere **comprobar el equilibrio** con su análisis, dé también las
fuerzas de esa barra: el programa avisa si no cierran. El modelo no las usa, salvo en el caso siguiente.

Si la barra que sostiene el nudo **sigue** al otro lado y sus extremos son *Articulados*, su N es la fuerza
axial que pasa por ella sin entrar por el nudo, como la de una columna o la del cordón de una armadura. El
modelo la aplica en su extremo lejano, donde la barra puede acortarse, y no la cuenta en el equilibrio. A lo
largo de esa barra no hay nada que comprobar: el otro apoyo toma lo que falte.

En *Todas las conexiones*, el nudo libre se resuelve en las combinaciones marcadas en Cargas. Queda como
*Incompleta* mientras falte alguna por resolver y ninguna verificación falle.

## Diseño sísmico

![Lo que entregan las barras que fluyen](img/es/fl_sismico.png)

En un sistema sísmico unas barras fluyen y las uniones tienen que resistir lo que esas barras entregan. Dígale al programa cuáles son
con *Papel en el sistema sísmico*, en los datos de cada barra. El papel agrega combinaciones y requisitos de AISC 341-22.
Las demás barras no llevan papel. Las conexiones sísmicas del catálogo se convierten con el suyo.

| Papel | Lo que agrega |
|---|---|
| Arriostre de un OCBF | Con Ω0, su fuerza no pasa de su resistencia esperada (F1.6a). En una V, también la viga con 0.3 P<sub>n</sub> en el arriostre comprimido (F1.4a) |
| Arriostre de un SCBF | Dos análisis en cada combinación con sismo (F2.3): *a*, todos en su resistencia esperada; *b*, los comprimidos con 0.3 de la suya, ya pandeados |
| Viga que equilibra los arriostres | Su axial toma el cambio de fuerza de los arriostres |
| Viga de un IMF o de un SMF | La rótula plástica con M<sub>pr</sub> = C<sub>pr</sub> R<sub>y</sub> F<sub>y</sub> Z<sub>e</sub> y su cortante, hacia los dos lados (AISC 358-22 §2.4) |
| Columna empalmada | 0.5 R<sub>y</sub> F<sub>y</sub> A<sub>f</sub> por ala (D2.5b), M<sub>pc</sub>/H (D2.5c) y, en un SMF con pernos, R<sub>y</sub> F<sub>y</sub> Z (E3.6g) |
| Viga empalmada de un SMF | R<sub>y</sub> F<sub>y</sub> Z de la viga, y el empalme fuera de la zona protegida |

En esas combinaciones el modelo da a la barra que fluye su **resistencia esperada**, R<sub>y</sub> F<sub>y</sub>, con endurecimiento, y no verifica su
deformación plástica: es la que el sistema busca. Las placas, los pernos y las soldaduras conservan sus factores. La resistencia
esperada sale de la Tabla A3.2, y un acero que no está en ella no puede tener papel.

**Lo que hay que dar:**

- **Combinaciones con sismo:** un caso de tipo E, S<sub>DS</sub> y Ω0, en Cargas. Un marco a momento no los necesita.
- **Fuerzas que trae:** marque las que use el papel. Una rótula lleva Vz y My; el programa avisa si falta una.
- **Arriostres:** su longitud entre rótulas, para el pandeo. Sin ella, su compresión es R<sub>y</sub> F<sub>y</sub> A<sub>g</sub>, del lado seguro para la unión.
- **Vigas de un marco:** la distancia del nudo a la rótula, que es media columna más S<sub>h</sub>, y la distancia entre las dos rótulas.
- **Empalmes de columna:** la altura de entrepiso, para M<sub>pc</sub>/H.

**Requisitos que no dependen de las cargas.** Van en el reporte aparte, y si uno falla el nudo falla:

- Esbeltez de paredes, alas y almas de las barras que fluyen y de la columna (Tabla D1.1).
- En un SCBF: KL/r hasta 200, área neta de un tubo ranurado con sus refuerzos, holgura del extremo para que la cartela se
  doble y soldaduras de la cartela para su fluencia. La holgura *recta* pide 2t desde la línea que une los puntos sujetos; la *curva*, 8t
  junto a la elipse, o 6t si la cartela va soldada por un solo borde.
- En un SMF: columna fuerte y viga débil, y espesor de la zona de panel.
- En un empalme: su altura, la garganta de las soldaduras de ranura y la zona protegida.

**Deriva de un marco.** Con *Curvas de las barras* activo, la curva momento-giro de la viga debe conservar 0.80 M<sub>p</sub> a 0.04 rad en un
SMF y a 0.02 rad en un IMF. Es una carga en un solo sentido: no reemplaza el ensayo cíclico ni la precalificación.

**Conexión precalificada de AISC 358.** Con esa casilla, las combinaciones con la rótula usan los factores de AISC 358-22 §2.4.1. Los límites
de medidas de cada conexión se verifican en su tipo del catálogo, no aquí.

**Anclas en el concreto.** En el concreto elija *Fuerzas con Ω0* o *Anclas dúctiles a tracción* (ACI 318-19 §17.10). Donde el sismo pasa del 20 % de la
fuerza, el concreto en tracción cuenta con 0.75 de su resistencia. Con anclas dúctiles, el acero debe fallar antes que el concreto y
tener ocho diámetros de longitud libre.

El reporte dice lo que **no** se verifica: la rotación de la unión viga-columna y el arriostramiento lateral de la viga de un SCBF, las placas
de continuidad, los pernos pretensados y la tenacidad de las soldaduras críticas.

## Lo que el programa no ve

El programa no detecta piezas que se atraviesan: en el modelo, cada una va por su lado. Tampoco comprueba que
se pueda llegar a un perno, como el que lleva la tuerca dentro de un tubo. Revise la vista 3D antes de resolver.

## Verificaciones

![De dónde salen las verificaciones](img/es/fl_verificaciones.png)

Cada verificación compara lo que da el modelo con la resistencia o el límite. **Si una falla, el nudo no
cumple**, y un modelo que no alcanza toda la carga tampoco cumple.

| Verificación | Demanda | Resistencia o límite |
|---|---|---|
| Deformación plástica de la pieza | Promedio en un círculo de 12.5 mm de radio | 5 % (EN 1993-1-5 §C.8); se cambia en *Análisis* |
| Hundimiento de la pared de un tubo | Desplazamiento de la pared respecto a la recta entre sus esquinas | 3 % de su ancho (IIW y CIDECT) |
| Cortante, tracción y las dos en el perno | Perno más cargado | §J3.7 y §J3.8; con la reducción de §J5.2 si atraviesa un relleno suelto de más de 1/4 in |
| Aplastamiento y desgarre en el agujero | Fuerza de cada perno en cada pieza y su dirección | §J3.11 |
| Deformación del perno y su agujero | Deslizamiento del perno | 0.34 in, Manual, Parte 7 |
| Resistencia del filete | Fuerza media en el peor décimo de su largo | §J2.4, con su dirección |
| Deformación del filete | La del mismo décimo | La de rotura, Manual, Parte 8 |
| Bloque de cortante y secciones netas | Fuerza del grupo en cada pieza | §J4.1 a §J4.3 |
| Rotura de la barra en la sección neta de su alma | Tracción de la barra W en la primera fila de pernos | §D3, con la sección completa y su U |
| Rotura del ala de la viga en sus agujeros | Momento y tracción de la viga en esa sección | §H4 y §F13.1 |
| Separación y borde de los pernos | — | §J3.4 y §J3.5 |
| Cateto y largo de los filetes | — | §J2.2b |
| Penetración parcial y su garganta | Fuerza media en el peor décimo de su largo | Tablas J2.5 y J2.3 |
| Perno ciego a corte, a tracción y las dos | Perno más cargado | Dato del fabricante |
| Aplastamiento del concreto | Compresión bajo la placa, en el área centrada en ella | §J8 |
| Fricción | Cortante que toma la placa por fricción | Guía de Diseño 1 |
| Acero, extracción, arrancamiento y desprendimiento lateral de las anclas en tracción | Anclas que tiran, con su excentricidad | ACI 318-19 §17.6 |
| Acero, arrancamiento y desprendimiento por palanca de las anclas en cortante | Cortante de las anclas y su dirección | ACI 318-19 §17.7 |
| Tracción y cortante juntos en las anclas | La mayor relación de cada una | ACI 318-19 §17.8 |
| Llave: aplastamiento, arrancamiento, acero y soldadura | Todo el cortante en su dirección | ACI 318-19 §17.11 y AISC 360-22 |
| Separación y borde de las anclas | — | ACI 318-19 §17.9 |

### Fluencia reducida

Ninguna fórmula de la norma cubre un nudo cualquiera, así que el margen va en el modelo. En **LRFD** la
fluencia y la rigidez del acero se multiplican por 0.90 (AISC 360-22, Apéndice 1, §1.3.3a). Ese apéndice
solo admite LRFD: en **ASD**, dividir la fluencia entre 1.67 es un criterio del programa.

### Deformación plástica

AISC no da un límite; el 5 % viene de la práctica europea. El valor máximo de un elemento depende mucho de
la malla, por eso se usa el promedio en un círculo. Aun así, en las placas de prueba el promedio cambió hasta
un 20 % entre mallas de 12 y 20 mm. Cerca del límite, repita con una malla más fina.

### Hundimiento de la pared de un tubo

Una pared esbelta puede hundirse mucho antes de que el modelo pierda resistencia, porque pasa a trabajar como
membrana. AISC no da un límite; el programa usa el de 3 % del ancho, igual que en los nudos de armadura HSS. En un
tubo redondo es el 3 % del diámetro, y el hundimiento de una cara se mide respecto a las que están a 90° de ella.

### Fluencia de la pared de un tubo, por fórmula

![Líneas de fluencia de una pared y palanca de un ángulo](img/es/fl_paredes.png)

Además del modelo, la pared se verifica con las líneas de fluencia de la Guía de Diseño 24 y el Capítulo K de
AISC 360-22, porque pueden dar menos. El programa toma como huella lo que cada barra o placa cubre de la pared
y como carga la fuerza y los momentos de sus soldaduras en el modelo. Suma los cocientes de la fuerza y de los
momentos, y reduce la resistencia con el esfuerzo axial y de flexión del tubo (Q<sub>f</sub>). En dos ramas
de un nudo en K con separación, la parte de la fuerza que una equilibra con la otra usa la Ecuación K3-7.

En un **tubo redondo** se usan las ecuaciones del Capítulo K para ramas redondas en T, Y, X y K, el punzonamiento
de la pared y, para una placa, la Tabla K2.1.

La fórmula se aplica cuando la huella cubre hasta 0.85 del ancho y sus soldaduras son filetes. En los demás
casos (penetración completa, ramas más anchas, traslape o pernos en la pared), la pared depende del modelo y
el reporte lo dice.

### Palanca en los ángulos

Cuando un par de ángulos une una placa con su apoyo, la tracción de los pernos del apoyo se verifica también
con el método de la Parte 9 del Manual de AISC. La fuerza es la que tira de la placa que va entre los ángulos,
repartida por igual entre los pernos. El modelo ya incluye la palanca, pero reparte la fuerza de otra manera y
puede dar menos.

### Pandeo

![Pandeo de una placa](img/es/fl_pandeo.png)

Después de resolver cada combinación, el programa busca su **carga crítica elástica**: α veces la carga
aplicada. La calcula con los contactos cerrados y los pernos tensos de esa solución.

- Si α es 15 o más, la fluencia decide mucho antes que el pandeo y el resultado no cambia.
- Si α es menor, el nudo se resuelve otra vez con una **curvatura inicial** en la forma en que se pandea, de
  1/200 del lado menor de la pieza (al menos 1 mm). Todas las verificaciones salen de esa solución. AISC no
  da ese valor para las placas de una conexión; es el de la Tabla C.2 de EN 1993-1-5.

La verificación *Carga crítica elástica de pandeo* compara la carga con 0.877 α, como la Ecuación E3-3, con φ = 0.90 u Ω = 1.67. Es un
límite superior: una placa que puede pandearse casi siempre falla antes, en la solución con curvatura, porque
no llega a toda la carga o pasa de la deformación plástica límite. En placas comprimidas de prueba, el modelo
dio entre 0.86 y 0.93 de la curva de columnas de AISC.

Una barra que fluye a propósito en el diseño sísmico no recibe curvatura ni esta verificación: al llegar a su momento
máximo probable sus paredes ya empiezan a pandearse, y AISC 341 lo controla con el límite de ancho entre espesor. El
programa usa la primera forma de pandeo de otra pieza.

Si el modelo se detiene entre el 98 y el 100 % de la carga y la mayor deformación plástica está en esa barra, el programa
acepta la solución: la barra llegó a su máximo y la unión ya recibió toda su fuerza. El reporte lo indica.

El pandeo de una barra fuera del nudo no se incluye: revísela con su longitud real.

### Concreto y anclas

Las verificaciones de ACI 318-19 usan la tracción y el cortante de cada ancla en el modelo, con la palanca de la placa incluida.
El arrancamiento toma solo las anclas que tiran. En cortante hacia un borde, la fila más lejana a él toma toda la fuerza, porque las
anclas están soldadas a la placa. Las varillas con mortero o arandela gruesa se verifican también a flexión, como en la Guía de Diseño 1.

Una placa que apenas toca el concreto con su borde, como la de una columna en tracción, concentra ahí la compresión. En ese caso se
usa el área de contacto del modelo.

ACI 318 es de resistencia: en las combinaciones **ASD** solo se verifican el acero de las anclas y el aplastamiento de AISC, y el reporte
lo dice.

### Bloque de cortante y secciones netas

![Bloque de cortante y secciones netas](img/es/fl_bloque.png)

El programa los busca en los grupos que llenan una retícula, a partir de los bordes libres de cada pieza y de
la dirección de la fuerza. Un borde soldado o el extremo del modelo no es un borde libre. Si la fuerza va
inclinada, las dos componentes se combinan con la raíz de la suma de sus cuadrados. En tracción, el ancho de
la sección neta se limita al de Whitmore, a 30°.

En el ala de una viga W el alma impide los bloques que tendrían que cruzarla: quedan el del centro, entre las dos
líneas de pernos, y el de las dos puntas del ala. Si la viga trabaja a flexión, el ala no se comprueba como una placa suelta, porque el alma toma parte
de la fuerza. Se usa la rotura del ala con agujeros, con el momento y la tracción de la viga en la última fila de pernos
(§H4 y §F13.1). En una viga que fluye a propósito se comprueba que rompa después de fluir: R_y F_y Z ≤ R_t F_u Z_neto (AISC 358, Ec. 7.5-1).

### Lo que no tiene fórmula

Estos estados límite dependen solo del modelo, y el reporte los nombra:

- La fluencia de placas, alas y almas y sus mecanismos.
- El efecto de palanca, salvo en los pares de ángulos.
- La pared de un tubo en los casos sin fórmula de arriba.
- El metal base junto a las soldaduras.
- La penetración completa, que se toma tan resistente como la pieza.
- El efecto de palanca de las bridas de un tubo. En una brida redonda de prueba, el modelo dio 29 % menos tracción en
  los pernos que la conexión del catálogo y su fórmula: para una brida que esté en el catálogo, use su tipo.
- El doblado de la pared de un tubo bajo un perno pasante o ciego.
- El bloque de cortante y la sección neta de los grupos que no llenan una retícula.

- La flexión de la placa sobre el concreto: es su deformación plástica en el modelo.

En el concreto **no se verifican** su flexión, su cortante, su punzonamiento ni su refuerzo, que van en el diseño de la cimentación o del
muro. Tampoco el refuerzo de anclaje ni las anclas posinstaladas.

El modelo **no verifica** la fatiga ni el deslizamiento crítico. Los requisitos sísmicos solo se verifican si alguna barra tiene un papel en el
sistema sísmico.

## Curvas

*Curvas de las barras con CalculiX* agrega un modelo por cada barra con carga: su extremo gira o se mueve en
el sentido de su carga mayor, sin las otras cargas, hasta pasar la resistencia. Da la curva momento-giro o
fuerza-desplazamiento, la resistencia máxima, lo que la limita y la rigidez inicial K<sub>i</sub>, que es la
secante a un tercio del máximo.

Las curvas usan la fluencia y las resistencias nominales, sin factores: describen el comportamiento y no
sustituyen a las verificaciones. Del giro se descuenta lo elástico de la barra. Tardan más que una
combinación.

## Reporte

El reporte trae los datos, las cargas, el modelo con sus figuras, las verificaciones con su desarrollo, las
curvas, los estados límite sin fórmula, el resumen, las recomendaciones y las notas de montaje. Se guarda en
HTML, Word o PDF.

## Validación

Se compararon varias uniones del catálogo con el mismo nudo armado a mano. Los números y las diferencias están
en `docs/nudos_libres.md`. En una unión con varios caminos para la fuerza, como unas placas de ala junto a una
placa de alma, el reparto depende de la rigidez de los filetes, que aquí ceden poco a poco.
