# Corte simple con placa

Viga de acero unida a su apoyo con una **placa simple** (*shear tab*): una placa
soldada en taller al apoyo y atornillada en obra al alma de la viga. La conexión
transmite la reacción vertical de la viga y, si la hay, su carga axial, y deja
girar el extremo de la viga para que trabaje como simplemente apoyada.

Las verificaciones analíticas son las del motor de OpenConex (módulo
`openconex.connections.shear`), que OpenFEMConex llama con los datos del proyecto
(módulo `openfemconex.shear_tab_project`). OpenFEMConex agrega los límites de la
configuración que OpenConex no revisa, las condiciones geométricas del apoyo, la
disposición de pernos y el giro que la conexión debe permitir, y resuelve la
conexión con un modelo CalculiX (sección **Modelo CalculiX**), que también da la
curva momento-giro (sección **Curva momento-giro**).

Para agregarla: **Proyecto › Agregar conexión › Corte simple con placa**. El
ejemplo `examples/corte_simple.ocnx` tiene tres: al ala de una columna, a una viga
principal con destaje y extendida al alma de una columna; `examples/corte_columna_hss.ocnx`
tiene las cuatro conexiones a columna HSS. Con el cursor en un dato,
**F1** abre la sección de esta ayuda que lo explica.

Normas: AISC 360-22 y AISC Manual 16.ª ed. (Parte 7 para el grupo de pernos,
Parte 9 para la viga destajada, Parte 10 para la conexión y Parte 12 para la carga
axial). Los esquemas de este tema son dibujos propios.

## Configuraciones

![Configuraciones de placa simple](img/es/corte_simple_configuraciones.png)

| Configuración | Líneas de pernos | Distancia a | Cuándo se usa |
|---|---|---|---|
| Convencional | 1 | a ≤ 3½ in | Al ala de una columna o al alma de una viga principal. Es la más común. |
| Extendida | 1 o 2 | Sin límite | Al alma de una columna, con la viga entre las alas: los pernos quedan fuera de las alas para poder montarlos. |

La configuración **convencional** tiene una tabla de diseño en el Manual: si se
respetan sus límites (número de pernos, distancia a, separación, distancias al borde
y espesor máximo), la placa es dúctil y la excentricidad del grupo de pernos es la de
la tabla 10-9 (a/2 o a, ver más abajo). La
**extendida** no tiene esos límites, y a cambio se revisa la flexión y el pandeo de
la placa, y que su espesor no pase de t<sub>max</sub> para que fluya antes de que
se corten los pernos.

La **placa pasante** y **un ángulo**, solo en columnas HSS, el **ángulo doble**, la **placa de extremo a corte**, los **asientos** y la **placa
doblada esviada** (secciones siguientes) se eligen en el mismo dato.

## Ángulo doble

![Ángulo doble empernado](img/es/corte_simple_angulo_doble.png)

Dos ángulos iguales, uno a cada lado del alma de la viga: un ala de cada ángulo va
empernada al alma de la viga (los pernos trabajan a **corte doble**) y la otra al
apoyo, con dos líneas de pernos a **corte simple**. El talón de los ángulos queda
contra la cara del apoyo. Se agrega con **Proyecto › Agregar conexión › Corte simple
con ángulo doble**, que parte del ejemplo II.A-1A del Manual (W36X231 a una W14X90,
2L5X3-1/2X5/16 de 23½ in con ocho pernos de 3/4 in).

Datos (página **Ángulos**): el perfil L del catálogo AISC, su acero, qué ala va al
apoyo (corta o larga), el largo l y las distancias al borde l<sub>ev</sub> (arriba y
abajo), l<sub>eh</sub> en el ala de la viga y l<sub>eh</sub> en el ala del apoyo.
De ahí salen:

- la línea de pernos de la viga a = ala en la viga − l<sub>eh</sub>, medida desde
  la cara del apoyo, y la distancia al extremo de la viga a − separación;
- el gramil entre las dos líneas del apoyo, g = 2 (ala en el apoyo −
  l<sub>eh</sub>) + t<sub>w</sub>.

Verificaciones (OpenConex, Manual Parte 10, AISC 360-22):

- transferencia del corte en cada lado: para cada perno, el menor entre su corte,
  el aplastamiento o desgarramiento en los ángulos y en el alma de la viga o en el
  apoyo (§J3.7 y §J3.11);
- fluencia y ruptura por cortante de los ángulos (§J4.2) y bloque de cortante en
  cada ala (§J4.3);
- con carga axial de tracción, las revisiones de la Parte 12 para el ángulo doble.

OpenFEMConex agrega: el largo l ≥ T/2 de la viga (estabilidad en el montaje), el
espesor t ≤ 5/8 in (los ángulos deben doblarse para dar el giro del extremo), que
las dos líneas del apoyo quepan en el ala de la columna, que los ángulos queden en
el alma recta de la viga, y la disposición de pernos en las dos alas (§J3.4, §J3.5).
El giro requerido se calcula como en la placa simple. **Resolver** agrega el modelo
CalculiX del ángulo doble y su curva momento-giro (ver **Modelo CalculiX › Ángulo
doble**).

## Placa de extremo a corte

![Placa de extremo a corte](img/es/corte_simple_placa_extremo.png)

Una placa soldada al extremo del alma de la viga (filete a ambos lados del alma, en
todo el largo de la placa) y empernada al apoyo con dos líneas verticales de pernos
a **corte simple**, una a cada lado del alma. El extremo de la viga queda sobre la
placa, así que la separación al apoyo es el espesor de la placa. Se agrega con
**Proyecto › Agregar conexión › Corte simple con placa de extremo**, que parte del
ejemplo II.A-11A del Manual (W18X50 al alma de una W21X62, PL 1/4 × 8 1/2 con seis
pernos de 3/4 in en gramil de 5½ in y destaje superior para librar el ala de la
principal).

Datos (página **Placa**): espesor t<sub>p</sub>, largo, ancho b<sub>p</sub>, acero,
gramil g entre las dos líneas, l<sub>ev</sub> (arriba y abajo) y el filete. La
distancia a cada borde lateral es l<sub>eh</sub> = (b<sub>p</sub> − g)/2. La
posición vertical la da el primer perno desde el tope de la viga (página
**Pernos**).

Verificaciones (OpenConex, Manual Parte 10, AISC 360-22):

- transferencia del corte: por cada fila de dos pernos, el menor entre el corte de
  los pernos y el aplastamiento o desgarramiento en la placa y en el apoyo (§J3.7 y
  §J3.11);
- fluencia y ruptura por cortante de la placa en sus dos secciones verticales por
  los pernos (§J4.2) y bloque de cortante (§J4.3);
- la soldadura de la placa al alma, 2 r<sub>w</sub> (l − 2w) (§J2.4), y el espesor
  mínimo del alma para que esa soldadura desarrolle su resistencia (Manual, ec.
  9-3);
- con destaje, la flexión y el cortante de la sección destajada de la viga.

OpenFEMConex agrega: el largo l ≥ T/2 de la viga, el espesor entre 1/4 y 3/8 in
(la placa debe doblarse para dar el giro del extremo), el gramil entre 3½ y 5½ in,
que la placa quepa en el ala o entre las alas de la columna, que quede en el alma
recta de la viga y la disposición de pernos (§J3.4, §J3.5). Con ranura corta
horizontal la ranura apunta a los bordes laterales, y C<sub>2</sub> se descuenta de
l<sub>eh</sub>. **Resolver** agrega el modelo CalculiX de la placa de extremo y su
curva momento-giro (ver **Modelo CalculiX › Placa de extremo**).

## Asiento no rigidizado

![Asiento no rigidizado](img/es/corte_simple_asiento.png)

La viga apoya su ala inferior en el ala horizontal de un ángulo de asiento, cuya ala
vertical va apernada (dos pernos por fila, una o dos filas) o soldada (filete en cada
extremo del ala vertical) al ala o al alma de una columna. Un **ángulo superior de
estabilidad** en el ala superior sostiene la viga lateralmente; no toma la reacción y
debe dejarla girar. Se agrega con **Proyecto › Agregar conexión › Corte simple con
asiento**, que parte del ejemplo II.A-12A del Manual (W16X50 sobre un L6X4X5/8 de 8 in,
ala de 4 in horizontal, apernado con cuatro pernos de 3/4 in al alma de una W14X90).

Datos (página **Asiento**): el ángulo, su acero, qué ala es horizontal, su largo, el
gramil de los pernos y, si va soldado, el filete al apoyo. En **Pernos**, el número de
filas de dos pernos y la primera fila medida desde el tope del asiento. En **Ángulo
superior**: el perfil, su largo y los pernos por ala (o el filete si el asiento va
soldado).

Verificaciones (OpenConex, Manual Parte 10, AISC 360-22):

- largo de apoyo requerido por fluencia local y aplastamiento del alma de la viga
  (Manual ec. 10-1 a 10-3, de §J10.2 y §J10.3), no menor que k<sub>des</sub>, contra
  el disponible: ala horizontal − separación − tolerancia de largo (1/4 in);
- fluencia por cortante del ala horizontal, 0.60 F<sub>y</sub> L t (§J4.2);
- flexión del ala horizontal en la sección crítica a t + 3/8 in del talón, con el
  brazo e = separación + l<sub>b</sub>/2 − t − 3/8 in;
- pernos del ala vertical: n veces el menor entre el corte del perno y el
  aplastamiento en el ángulo y en el apoyo (§J3.7, §J3.11); o, si va soldado, el
  filete por el método elástico de la tabla 10-6;
- ángulo superior: que cumpla el detalle estándar (L4X4X1/4 de 4 in con dos pernos
  por ala o filete de 3/16 in).

OpenFEMConex agrega que el asiento quepa en el ala o entre las alas de la columna,
que la viga quepa entre las alas cuando llega al alma, y la disposición de los
pernos del ala vertical (§J3.4, §J3.5: separación, borde inferior del ala y extremos
del ángulo). El asiento no toma carga axial. **Resolver** agrega el modelo CalculiX
del asiento con su ángulo superior y su curva momento-giro (ver **Modelo CalculiX ›
Asientos**).

## Asiento rigidizado

![Asiento rigidizado](img/es/corte_simple_asiento_rigidizado.png)

La viga apoya en una placa de asiento soldada sobre un rigidizador vertical de ancho
W y largo l, los dos soldados al ala o al alma de una columna; también lleva el
ángulo superior de estabilidad. Se agrega con **Proyecto › Agregar conexión › Corte
simple con asiento rigidizado**, que parte de los ejemplos II.A-14 y II.A-15 del
Manual (W21X68 sobre un rigidizador PL 5/8 × 7 × 15 con filetes de 5/16 in, al alma
de una W14X90).

Datos (página **Asiento rigidizado**): ancho W, largo l, espesor y acero del
rigidizador, su filete al apoyo, si hay asientos a ambos lados del alma del apoyo,
y la placa de asiento (espesor, ancho y filete; vacío toma el detalle estándar).

Verificaciones (OpenConex, Manual Partes 9 y 10, AISC 360-22):

- ancho mínimo del rigidizador por fluencia local y aplastamiento del alma de la
  viga, con las constantes de la tabla 9-4 (ec. J10-3 y J10-5), más la separación y
  la tolerancia de largo;
- soldadura del rigidizador al apoyo, dos líneas de largo l con e = 0.8 W (método
  elástico de la tabla 10-8);
- espesor del rigidizador, al menos 1.5 w y F<sub>y,viga</sub> t<sub>w</sub> /
  F<sub>y,rigidizador</sub>;
- espesor del apoyo que desarrolla la soldadura, 3.09 D/F<sub>u</sub> (6.19
  D/F<sub>u</sub> con asientos a ambos lados del alma; Manual ec. 9-6 y 9-7);
- aplastamiento de la placa de asiento sobre el rigidizador, 1.8 F<sub>y</sub> A
  (§J7.1), y el detalle estándar de la placa de asiento y del ángulo superior.

OpenFEMConex agrega que la placa de asiento quepa en el ala o entre las alas de la
columna y que la viga quepa entre las alas. Con el asiento al alma de la columna
también revisa el criterio simplificado de punzonado del alma (ver el asiento
rigidizado apernado). **Resolver** agrega su modelo CalculiX y su curva momento-giro
(ver **Modelo CalculiX › Asientos**).

## Asiento rigidizado apernado

![Asiento rigidizado apernado](img/es/corte_simple_asiento_rigidizado_apernado.png)

El rigidizador es un par de ángulos espalda con espalda: sus alas salientes, de ancho
W, sostienen la placa de asiento, y sus alas verticales se apernan al ala o al alma de
la columna con una fila de pernos cada una (Manual, figura 10-11a y tabla 10-7). La
viga se aperna a la placa de asiento y lleva el ángulo superior de estabilidad
apernado. Se agrega con **Proyecto › Agregar conexión › Corte simple con asiento
rigidizado apernado**; la plantilla (dos L4X3-1/2X3/8 de 9 in con tres pernos de 3/4 in
cada uno, al ala de una W14X90, con la viga y las cargas de II.A-12A) es del programa,
porque el Manual no publica un ejemplo resuelto de esta conexión.

Datos (página **Asiento rigidizado apernado**): el perfil de los ángulos, cuál ala
sale del apoyo (W), su largo y acero, el gramil del talón a la fila de pernos, la
placa de asiento (espesor y ancho) y, al alma de la columna, la distancia B de la cara
del alma a los pernos de la viga. En **Pernos**: diámetro, grado, pernos de cada
ángulo, separación y el primer perno desde el tope de los ángulos.

Verificaciones (OpenConex, Manual Partes 7, 9 y 10, AISC 360-22):

- ancho mínimo W por fluencia local y aplastamiento del alma de la viga, como el
  asiento rigidizado soldado;
- aplastamiento de las dos alas salientes, 1.8 F<sub>y</sub> · 2 t (W − 3/4 in)
  (§J7; los 3/4 in son la separación más la tolerancia, como la tabla 10-7);
- transferencia de corte en los agujeros: en cada perno el menor entre su corte, el
  aplastamiento o desgarre en el ángulo y el aplastamiento en el apoyo. El ángulo baja
  contra los pernos, así que el perno superior desgarra hacia el extremo superior del
  ángulo y los demás hacia el perno de arriba;
- al alma de la columna, donde el Manual sí considera la excentricidad, la reacción a
  0.8 W tracciona los pernos de arriba del centro del grupo (Caso II de la Parte 7):
  se revisan con el corte (F′<sub>nt</sub>, §J3.8) y con la palanca del ala del ángulo
  (Parte 9). En el ala de la columna la excentricidad no se considera;
- placa de asiento de al menos 3/8 in que sobresale de las alas salientes, y el
  ángulo superior estándar;
- al alma de la columna, con el asiento a un solo lado, el criterio simplificado del
  Manual para que el punzonado del alma no rija (Sputo y Ellifritt, 1991): la columna
  en la lista del Manual (W14×43 a 873, W12×40 a 336, W10×33 a 112, W8×24 a 67, W6×20 y
  25, W5×16 y 19), B ≤ máx(W/2, 2 1/2 in), fuera de los casos que el Manual remite al
  artículo (W = 8 o 9 in con B entre 3 1/2 in y W/2) y el ángulo superior de 1/4 in.
  Fuera de ese rango la verificación no cumple y pide un análisis detallado.

OpenFEMConex agrega la separación y las distancias al borde de los pernos de los
ángulos (§J3.4, §J3.5, siempre como error), que el asiento quepa en el apoyo y que la
viga quepa entre las alas. **Resolver** agrega su modelo CalculiX y su curva
momento-giro (ver **Modelo CalculiX › Asientos**).

## Placas y ángulos en columnas HSS

![Las cuatro conexiones a una columna HSS](img/es/corte_simple_hss.png)

Cuatro conexiones llevan la reacción de la viga a la cara de una columna HSS rectangular o
cuadrada, todas soldadas al tubo en taller y apernadas al alma de la viga (Manual AISC
16.ª ed., pág. 10-95 a 10-99, y Guía de Diseño 24, 2.ª ed., capítulo 5). Se agregan con
**Proyecto › Agregar conexión** (tipos «… en columna HSS»), o eligiendo **Cara de una
columna HSS** en el tipo de apoyo de una placa convencional o de un ángulo doble.

| Conexión | Cuándo se usa |
|---|---|
| Placa simple en la cara | La más económica. La pared no puede ser esbelta. |
| Placa pasante | Pared esbelta, o carga axial que la cara sola no resiste. Pide ranurar las dos caras y soldar en ambas. |
| Dos ángulos | Más capacidad (pernos a corte doble). Filetes si caben en la cara plana, ranura acampanada si las alas llegan a las esquinas de un tubo angosto. |
| Un ángulo | Montaje desde un solo lado, con reacciones menores y un tubo ancho. |

![Planta de cada soldadura al tubo](img/es/corte_simple_hss_esquema.png)

Datos: en **Configuración y perfiles**, la columna HSS y la **cara** que recibe la conexión.
En **Ángulos**, la **soldadura a la columna HSS** y su filete. En **Cargas** aparecen la
compresión de la columna (**N columna**) y el momento que comprime la cara (**M columna**);
solo cuentan con carga axial P en la viga, por el parámetro Q<sub>f</sub>.

### Verificaciones en el tubo

Además de las de la placa o los ángulos, los pernos y el alma de la viga:

- **placa en la cara**:
  - la pared no puede ser esbelta: (B − 3t)/t ≤ 1.40 √(E/F<sub>y</sub>) (AISC 360-22 Tabla
    B4.1a);
  - la placa debe fluir antes de punzonar la pared: F<sub>yp</sub> t<sub>p</sub> ≤
    F<sub>u</sub> t (Manual ec. 10-10);
  - la placa con sus filetes debe caber en la cara plana, B − 3t;
- **placa pasante**: la excentricidad *a* se equilibra con un par vertical entre las dos
  caras, separadas H. La cara de la viga toma V (H + a)/H y la otra V a/H, en sentido
  contrario. Con la primera se revisan los filetes y la fluencia y la rotura por cortante de
  la pared en los bordes de la ranura. Se permite con pared esbelta;
- **dos ángulos con filetes**: las puntas con sus filetes deben caber en la cara plana, y la
  soldadura toma la reacción con la excentricidad del ala del apoyo, como en la tabla 10-2;
- **dos ángulos con ranura acampanada**: las alas deben llegar a las esquinas
  (2b + t<sub>w</sub> ≥ B). La garganta es la de la tabla J2.2 de AISC 360-22 con radio
  2t: 5/16 R con SMAW o FCAW-S y 5/8 R con GMAW o FCAW-G, hasta la rotura por cortante de la
  pared. La excentricidad es la distancia a los pernos (ejemplo 5.2 de la Guía 24);
- **un ángulo**: soldadura en L, en la punta y en el borde inferior, con la carga en el
  plano del alma de la viga (tablas 10-12 y 8-10 del Manual). Los pernos se calculan sin
  excentricidad hasta 3 in del talón;
- **carga axial** en la placa y en la placa pasante: plastificación de la pared con líneas de
  fluencia y Q<sub>f</sub>. La placa pasante la reparte en las dos caras. Los ángulos
  soldados no tienen un procedimiento publicado para carga axial, así que con P la
  conexión no cumple.

Las plantillas son los ejemplos 5.1, 5.2 y 5.3 de la Guía 24 con pequeños cambios (*a* de
2½ in para que el alma de la viga guarde 2d, una fila más y ranura con GMAW en los ángulos, filete de ¼ in en la
placa pasante) y, para un ángulo, la tabla 10-12.

### Modelo CalculiX de las placas y los ángulos

El tubo es siempre el apoyo real, con la carga de la columna, como se explica en *Modelo
CalculiX con la columna HSS*:

- **placa en la cara**: el mismo modelo de la placa simple, soldada a la pared;
- **placa pasante**: las dos caras del tubo tienen la ranura, y resortes muy rígidos unen las
  dos superficies de la placa con los bordes de cada ranura, donde van los filetes;
- **ángulos**: no hay pernos al apoyo. Los resortes van en la línea de cada soldadura (la
  punta, la esquina del tubo o el borde inferior) y el resto del ala se apoya en la pared
  por contacto sin fricción.

En la placa pasante y en los ángulos, la fuerza y el par que recibe cada línea de soldadura
se revisan con una distribución plástica en su largo, f = F/L ± 4M/L², porque los resortes
rígidos dan un pico elástico en las puntas que un filete real reparte antes de romperse.

En los ángulos con ranura acampanada la soldadura del modelo toma, además de la
excentricidad de la guía, el par de la reacción entre el alma de la viga y la esquina del
tubo. Por eso puede gobernar el modelo aunque la fórmula cumpla: con las cuatro filas del
ejemplo 5.2 la fórmula da 0.80 y el modelo no cumple. Con cinco filas sigue sin
cumplir por poco. Ayudan los ángulos más largos y la ranura con GMAW o FCAW-G, de garganta
mayor; la plantilla usa las dos cosas.

## Asientos sobre columnas HSS

![Asiento rigidizado sobre una columna HSS](img/es/corte_simple_asiento_hss.png)

El asiento no rigidizado y el asiento rigidizado también se pueden soldar a la cara de
una columna HSS rectangular o cuadrada (Manual AISC 16.ª ed., pág. 10-97). Se agregan
con **Proyecto › Agregar conexión › Corte simple con asiento en columna HSS** o **…
con asiento rigidizado en columna HSS**, o eligiendo **Cara de una columna HSS** en el
tipo de apoyo de un asiento. Las plantillas son del programa (no hay un ejemplo
resuelto publicado): una HSS10X10X1/2 de A500 Gr. C con la viga W16X50.

![Cara plana, soldaduras y pared de la HSS](img/es/corte_simple_asiento_hss_esquema.png)

Lo que cambia respecto a una columna W es la pared del tubo: es delgada y se apoya solo
en las dos paredes laterales, y la cara plana limita el ancho del asiento y de sus
soldaduras. Solo se admiten asientos **soldados** (el Manual no trata asientos
apernados a una HSS), en una sola cara, y el rigidizador debe ser una placa soldada.

Datos: en **Configuración y perfiles**, la columna HSS del catálogo y la **cara** que
recibe el asiento (la de ancho B o la de ancho H del perfil). En **Cargas** aparecen
dos columnas más en cada caso: **N columna**, la compresión de la columna a la altura
del asiento, y **M columna**, su momento que comprime la cara del asiento. Déjelas en
cero si no las conoce o si la columna está en tracción.

Verificaciones de la pared (OpenConex), además de las del asiento:

- **cara plana útil**: el ángulo con sus dos soldaduras (L + 2w) o la soldadura de la
  placa de asiento, 0.2 l a cada lado del rigidizador (t<sub>s</sub> + 0.4 l), deben
  caber en B − 3t, el ancho plano de AISC 360-22 §B4.1b cuando no se conoce el radio de
  la esquina. Si no caben, no cumple, igual que una distancia mínima de pernos;
- **asiento no rigidizado**: rotura por cortante de la pared en las dos soldaduras del
  ángulo, con dos planos por cordón (talón y pie):
  t<sub>min</sub> = R / (4 · φ 0.60 F<sub>u</sub> l) ≤ t<sub>des</sub> (Manual ec. 10-5);
- **asiento rigidizado**: resistencia de la pared por el mecanismo de líneas de fluencia
  de la tabla 10-15: φR<sub>n</sub> o R<sub>n</sub>/Ω = k · t<sub>des</sub>² / W, con k
  el valor de la tabla para el ancho B y el largo l. El programa **no interpola**, como
  advierte el Manual: redondea l hacia abajo y, entre dos anchos B de la tabla, toma el
  menor de los dos valores. Fuera de la tabla, o en una celda sin valor, la verificación
  no cumple;
- con una pared más delgada que 3.09 D/F<sub>u</sub> (los espesores mínimos de la tabla
  10-15) la resistencia de la soldadura del rigidizador se reduce en proporción, en lugar
  de no cumplir.

Interpretaciones del programa, indicadas en la traza y en el reporte: la tabla es para
F<sub>y</sub> = 50 ksi, así que con un acero menor el valor se multiplica por
F<sub>y</sub>/50 ksi (nunca hacia arriba); y la compresión y el momento de la columna de
cada combinación reducen la pared con el parámetro Q<sub>f</sub> de AISC 360-22 §K1.3
(ec. K1-4), con β = (t<sub>s</sub> + 0.4 l)/B.

### Modelo CalculiX con la columna HSS

**Resolver** también arma el modelo CalculiX con el tubo como apoyo real (siempre: la
casilla de apoyo rígido no aplica, porque la pared es lo que se revisa). El tubo se
malla con hexaedros un ancho de la HSS (al menos media viga) arriba y abajo del
asiento: la pared cargada en la cara del apoyo, las dos paredes laterales y la del
fondo, con el espesor de diseño t<sub>des</sub> y esquinas rectas (se omite el radio de
la esquina, un poco más rígido que el tubo real). Las soldaduras del asiento unen sus
nodos a los de la pared, como en los otros apoyos.

La carga de la columna de cada combinación (N<sub>c</sub> y M<sub>c</sub>) entra al
modelo: el extremo inferior del tramo está fijo y el superior, fijo de lado, baja
u<sub>z</sub> = −L/E · (N<sub>c</sub>/A + M<sub>c</sub>·(x − x<sub>c</sub>)/I), el
acortamiento de sección plana que da en la conexión la compresión de la columna (el
momento comprime la cara cargada). La deformación plástica de la pared es la
verificación *FEM: deformación plástica del apoyo* y entra al veredicto junto con la tabla
10-15: gobierna el mayor de FEM y analítico. La curva momento-giro usa la combinación
de mayor reacción, con su carga de columna.

## Placa doblada esviada

![Placas dobladas esviadas](img/es/corte_simple_placa_doblada.png)

Cuando la viga llega esviada al apoyo, dos placas dobladas, una a cada cara del alma
de la viga, toman el ángulo: cada una tiene un ala soldada al alma de la viga
(filete en C, con retornos arriba y abajo) y otra empernada al apoyo. Las dos filas
de pernos, A y B, quedan separadas una distancia g en la cara del apoyo, y la línea
de carga (el eje del alma) a e<sub>B</sub> de la fila B. Por estática la placa A
toma R·e<sub>B</sub>/g y la B el resto. Se agrega con **Proyecto › Agregar conexión ›
Corte simple con placas dobladas esviadas**, que parte del ejemplo II.A-10 del
Manual (W16X77 al alma de una W27X94 con esviaje 6:12, placas de 3/8 in A36 de 8½
in, tres pernos de 7/8 in por fila). La cota de la viga y el destaje de la
plantilla son del programa.

Datos (página **Placas dobladas**): el esviaje (6:12, 26.6deg o en radianes), el
espesor, el acero y el largo de las placas, l<sub>ev</sub> y l<sub>eh</sub>, g y
e<sub>B</sub>, el ancho y el ala en la viga de cada placa, el radio de doblado, el
filete, el largo de los retornos y la distancia de la soldadura vertical a la línea
de carga.

Verificaciones (OpenConex, Manual Partes 8 y 10, AISC 360-22), en cada placa con su
parte de la reacción:

- pernos: el corte del perno y el aplastamiento o desgarramiento en la placa y el
  aplastamiento en el apoyo (§J3.7, §J3.11);
- fluencia y ruptura por cortante y bloque de cortante (§J4.2, §J4.3);
- la soldadura en C por el centro instantáneo (tabla 8-8);
- el espesor mínimo del alma de la viga para la soldadura (Manual ec. 9-3) y el
  espesor de la placa para el tamaño del filete (§J2.2b).

OpenFEMConex agrega que las placas queden en el alma recta de la viga (o bajo el
destaje), el destaje que libra la viga principal, y la disposición de los pernos de
las dos filas (§J3.4, §J3.5). Cada placa se revisa como una placa recta equivalente
y el reparto es una hipótesis estática. La vista 3D gira la viga con el esviaje. El
modelo CalculiX llegará en una fase posterior.

## Apoyos

![Apoyos de la placa simple](img/es/corte_simple_apoyos.png)

- **Ala de la columna.** El caso más simple: el ala es gruesa y la placa cabe sin
  más. Se revisa que el ala desarrolle la soldadura.
- **Alma de la columna.** La viga entra entre las alas de la columna. El programa
  revisa que el ancho del ala de la viga quepa en la distancia T = d − 2k<sub>des</sub>
  de la columna. Si los pernos deben quedar fuera de las alas, use la configuración
  extendida.
- **Alma de una viga principal.** Con las alas superiores al mismo nivel hay que
  destajar la viga apoyada. El programa revisa que el destaje libre el ala y el
  radio de la viga principal (d<sub>c</sub> ≥ k<sub>des</sub> de la principal menos
  el desnivel, y c ≥ (b<sub>f</sub> − t<sub>w</sub>)/2 − separación + ½ in) y
  verifica la viga destajada.
- **Cara de una columna HSS.** Para conexiones soldadas al tubo: placa simple, placa
  pasante y ángulos (ver **Placas y ángulos en columnas HSS**) y asientos (ver **Asientos
  sobre columnas HSS**). La conexión debe caber en la cara y la pared se revisa.

Estas tres comprobaciones del apoyo son condiciones geométricas del programa, no
cláusulas de AISC. La flexión local del ala o del alma del apoyo bajo la conexión no
es una verificación analítica: el modelo CalculiX incluye el apoyo real y revisa su
deformación plástica (ver *Apoyo real en el modelo*).

## Cómo viaja la fuerza

![Camino de las fuerzas](img/es/corte_simple_fuerzas.png)

- La reacción V llega por el alma de la viga a los pernos. El grupo de pernos se
  resuelve por **centro instantáneo de rotación** con la excentricidad del Manual:
  en la convencional, e = a/2, o e = a con 6 a 12 pernos en agujeros estándar
  (tabla 10-9); en la extendida, la distancia del apoyo al centro del grupo. Cada perno toma una fuerza distinta, más grande en los extremos.
- La placa lleva V y un momento V·e hasta la soldadura y el apoyo.
- El extremo de la viga gira. La conexión es simple porque la placa delgada y los
  agujeros se deforman y dejan girar sin acumular un momento grande. Si la placa
  es gruesa, los pernos se cortan antes de que la placa fluya: por eso se limita su
  espesor.
- La separación entre el extremo de la viga y el apoyo debe alcanzar para el giro:
  si el ala inferior toca el apoyo, aparece un momento que el cálculo no considera.

## Datos y cotas

![Cotas que pide el programa](img/es/corte_simple_cotas.png)

### Configuración y perfiles

- **Configuración:** convencional o extendida.
- **Viga** y **apoyo:** perfiles I del catálogo AISC (W, M, S, HP) con su acero.
- **Tipo de apoyo:** ala de columna, alma de columna o alma de viga principal. Define
  qué espesor del apoyo recibe la soldadura (t<sub>f</sub> o t<sub>w</sub>).
- **Apoyo rígido en el modelo CalculiX:** sin marcar (recomendado) el modelo incluye
  un tramo real del apoyo; marcado, el apoyo es indeformable como en las versiones
  anteriores. Ver *Apoyo real en el modelo*.

### Placa

- **Espesor** t<sub>p</sub> y **largo** de la placa, y su **acero**.
- **a:** distancia de la cara del apoyo (línea de soldadura) a la primera línea de
  pernos.
- **l<sub>ev</sub>:** distancia del perno superior e inferior a los bordes de la placa.
- **l<sub>eh</sub>:** distancia de la última línea de pernos al extremo de la placa.
- **Soldadura:** filete a ambos lados de la placa y electrodo.
- **Líneas y gramil** (solo extendida): una o dos líneas verticales y su separación.

### Pernos

- **Diámetro, grado y roscas** (incluidas N o excluidas X en el plano de corte).
- **Agujero:** estándar (STD) o de ranura corta horizontal (SSL). La ranura
  horizontal da tolerancia de montaje y giro; su distancia al extremo pierde C<sub>2</sub>
  de la Tabla J3.5.
- **Número de pernos** por línea y **separación** s.
- **Primer perno:** distancia del tope de la viga al perno superior. Ubica la placa
  en el alto de la viga.

### Extremo de la viga

- **Separación** (*setback*) entre el extremo de la viga y la cara del apoyo. La
  distancia del extremo del alma a los pernos es l<sub>eh,viga</sub> = a − separación,
  y el cálculo le quita ¼ in de tolerancia de largo de la viga.
- **Desnivel** (solo viga principal): cuánto baja el tope de la viga respecto del
  tope de la principal.
- **Destaje:** largo c y profundidad d<sub>c</sub> arriba, y opcionalmente abajo.

### Giro

- **Luz de la viga** L: para calcular el giro de su extremo.
- **Giro objetivo:** 0.03 rad por defecto. Escriba un número en rad o un
  porcentaje (3 %).
- **Revisar deriva** y **deriva de diseño** Δ/h: ver más abajo.

## Estados límite y cómo se calculan

| Elemento | Estado límite | Referencia |
|---|---|---|
| Pernos | Cortante del grupo excéntrico por centro instantáneo, con la menor resistencia por perno entre corte, aplastamiento y desgarre en la placa y en el alma | J3.7, J3.11; Manual Parte 7 |
| Placa | Fluencia por cortante 0.60 F<sub>y</sub> A<sub>gv</sub>, ruptura por cortante 0.60 F<sub>u</sub> A<sub>nv</sub>, bloque de corte | J4.2, J4.3 |
| Placa extendida | Fluencia por flexión, pandeo lateral (L<sub>b</sub> = a), ruptura por flexión e interacción con el cortante | F11; Manual Parte 10 |
| Ductilidad | Convencional: t<sub>p</sub> o t<sub>w</sub> no pasa del espesor de la tabla 10-9 (ver abajo). Extendida: t<sub>p</sub> ≤ t<sub>max</sub> = 6M<sub>max</sub>/(F<sub>y</sub>L²), salvo las excepciones de la Parte 10 | Manual Parte 10, tabla 10-9 |
| Soldadura | Filete w ≥ 5t<sub>p</sub>/8 a ambos lados, y espesor del apoyo que la desarrolla t<sub>min</sub> = 3.09D/F<sub>u</sub> | J2.4; Manual Parte 9 |
| Viga destajada | Flexión de la sección que queda con pandeo local (destaje superior) o lateral (doble destaje), cortante y bloque de corte del alma | Manual Parte 9; F11; J4 |
| Viga sin destaje | Fluencia del alma por cortante | J4.2 |
| Carga axial | Tracción: pernos con la resultante inclinada, fluencia y ruptura de la placa, bloque de corte en las dos direcciones e interacción. Compresión: pandeo de la placa como ménsula con K = 1.2 y L = a | Manual Parte 12; J4.4 |

### Límites de la configuración convencional

Además de los que ya revisa OpenConex (l<sub>eh</sub> de la placa ≥ 2d, l<sub>ev</sub>
de la Tabla J3.4 y soldadura), el programa revisa:

- entre 2 y 12 pernos en una línea vertical;
- a ≤ 3½ in;
- separación de los pernos de 3 in, la que supone la tabla (una separación menor se
  acepta hasta el mínimo de 2⅔d y el centro instantáneo se calcula con la real);
- distancia del extremo del alma de la viga a los pernos ≥ 2d, con la tolerancia de
  largo de ¼ in;
- el espesor máximo y la excentricidad de la tabla 10-9.

### Regla de la tabla 10-9

La tabla 10-9 del Manual (16.ª ed.) fija, según el número de pernos n y el tipo de
agujero, la excentricidad con que se calcula el grupo de pernos y el espesor máximo
que deben cumplir **la placa o el alma de la viga** (basta uno de los dos) para que la
conexión sea dúctil:

| Pernos n | Agujero | Excentricidad e | Espesor máximo de t<sub>p</sub> o t<sub>w</sub> |
|---|---|---|---|
| 2 a 5 | Ranura corta horizontal (SSL) | a/2 | Sin límite |
| 2 a 5 | Estándar (STD) | a/2 | d/2 + 1/16 in |
| 6 a 12 | Ranura corta horizontal (SSL) | a/2 | d/2 + 1/16 in |
| 6 a 12 | Estándar (STD) | a | d/2 − 1/16 in |

Cómo lo aplica el programa:

- El espesor máximo es una comprobación del bloque de geometría
  (*Placa convencional: espesor máximo de la placa o del alma*), con el menor de
  t<sub>p</sub> y t<sub>w</sub>. Con 2 a 5 pernos en ranura corta no hay límite y
  la comprobación aparece como "no rige".
- Con 6 a 12 pernos en agujeros estándar el grupo de pernos se calcula con e = a: la
  resistencia de cada perno (corte, aplastamiento y desgarre) es la misma y solo
  cambia el coeficiente C del centro instantáneo. La traza muestra e = a.
- Con carga axial de tracción o compresión el grupo de pernos ya se calcula con e = a
  (Parte 12), como pide el Manual en ese caso.
- Placa extendida: t<sub>max</sub> no hace falta si, con una línea de pernos, la placa
  o el alma cumplen el espesor de esta tabla, y con dos líneas, si lo cumplen las dos;
  en ambos casos l<sub>eh</sub> de la placa y del alma de la viga debe ser ≥ 2d. Si se
  cumplen, la comprobación de t<sub>max</sub> se reemplaza por esa condición y la traza
  lo indica.

Las capacidades del grupo de pernos con esta regla coinciden con el factor C/n de la
tabla 10-10b del Manual dentro de 1.5 %.

### Geometría y disposición de pernos

Dos bloques que no dependen de las cargas, como en las otras conexiones:

- **Geometría:** los límites anteriores, la placa dentro del alma recta de la viga
  (entre los radios k<sub>des</sub> de las alas o bajo el destaje) y las condiciones
  del apoyo.
- **Disposición de pernos:** separación mínima 2⅔d (§J3.4) y distancia mínima a los
  bordes de la placa, del extremo del alma y del destaje (§J3.5, Tabla J3.4).

Un perno más cerca que el mínimo siempre es un error. Si la disposición no es
construible, el programa no calcula las resistencias y lo dice en el reporte.

## Carga axial

![Carga axial en los pernos y la placa](img/es/corte_simple_axial.png)

La carga axial P (positiva en compresión) aparece en vigas colectoras o puntales
del diafragma, en vigas que arriostran columnas y por los requisitos de integridad
estructural.

- Con **tracción**, cada perno recibe la resultante de V y N inclinada un ángulo
  θ = atan(N/V). El aplastamiento y el desgarre se miden en esa dirección, por eso
  la distancia horizontal al borde pasa a gobernar. La placa se revisa a tracción
  y con la interacción de axial, flexión y cortante.
- Con **compresión**, la placa trabaja como una ménsula desde la soldadura y puede
  pandear.

## Giro requerido

![Giro del extremo de una viga](img/es/corte_simple_giro.png)

Una conexión simple tiene que dejar girar el extremo de la viga lo que la viga
pide (AISC 360-22 §B3.4a). El extremo de una viga simplemente apoyada con carga
repartida gira

θ = R·L² / (12·E·I) = (2/3)·(f/E)·(L/d)

donde R es la reacción, L la luz, I la inercia, f la tensión máxima en la viga y d
su peralte. Una viga de 50 ksi en fluencia con L/d ≈ 24 gira unos 0.028 rad: de
ahí sale el giro de 0.03 rad con el que el Manual trabaja.

El programa toma como **giro requerido** el mayor entre el giro objetivo (0.03 rad
por defecto) y el giro calculado con la luz y la reacción máxima de las
combinaciones. La **curva momento-giro** del modelo CalculiX da el giro disponible y
dice si la conexión es simple (K<sub>s</sub>L/EI ≤ 2).

## Revisión de deriva

![Deriva de piso y giro de las conexiones de gravedad](img/es/corte_simple_deriva.png)

En un edificio con pórticos sísmicos o arriostramientos, las vigas de gravedad no
resisten el sismo pero se mueven con el edificio. Cuando el piso se desplaza Δ,
las columnas se inclinan y cada conexión simple gira aproximadamente la deriva
Δ/h, además del giro por gravedad. ASCE 7 pide que estos elementos sigan
soportando la gravedad con la deriva de diseño (compatibilidad de deformaciones).

Con la opción **Revisar deriva**, el giro requerido pasa a ser el de gravedad más
Δ/h. Es una revisión monotónica: muestra si la conexión alcanza el giro, no la
degradación por ciclos. No es una conexión precalificada de AISC 358, que no tiene
conexiones de corte.

## Modelo CalculiX

![Modelo CalculiX del corte simple y ley de los pernos](img/es/corte_simple_modelo.png)

**Análisis › Resolver** resuelve con CalculiX las combinaciones marcadas en
**Cargas**, después de las verificaciones analíticas. El modelo es:

- **Placa y viga** en hexaedros elastoplásticos (acero bilineal con su F<sub>y</sub>
  y F<sub>u</sub>). La placa está soldada a la cara del apoyo, que es un tramo real
  de la columna o de la viga principal (ver *Apoyo real en el modelo*); cada nodo de
  la línea de soldadura se une al nodo del apoyo que tiene enfrente con resortes muy
  rígidos, de los que salen las fuerzas de la soldadura.
- **Viga** desde su extremo, con el destaje si lo tiene, hasta el centro del vano
  (la luz de la página Giro; sin luz, 24 peraltes). En el centro del vano la
  sección se mantiene plana y sin giro (simetría). La carga es repartida sobre el
  ala superior y suma la reacción V; la carga axial P se aplica en el centro del
  vano. El piso arriostra lateralmente el ala superior.
- **Pernos**: cada perno es un pequeño cubo de un material elastoplástico que une
  el acero alrededor del agujero del alma con el de alrededor del agujero de la placa y trabaja a corte
  en el plano de la placa: su fuerza sigue, sobre el deslizamiento resultante
  (horizontal y vertical), la ley carga-deformación del
  Manual AISC Parte 7, R = R<sub>d</sub>(1 − e<sup>−10Δ</sup>)<sup>0.55</sup> con Δ
  en pulgadas, hasta Δ<sub>max</sub> = 0.34 in. R<sub>ult</sub> es la menor entre el
  corte del perno (F<sub>nv</sub>A<sub>b</sub>) y el aplastamiento en la placa y en el
  alma (2.4 d t F<sub>u</sub>, o 3.0 sin considerar la deformación), y R<sub>d</sub>
  es la resistencia disponible φR<sub>ult</sub> (φ = 0.75, LRFD) o
  R<sub>ult</sub>/Ω (Ω = 2.00, ASD). Así el grupo llega a su resistencia disponible
  cuando el perno más exigido llega a Δ<sub>max</sub>, el mismo criterio del método
  del centro instantáneo de rotación.
- **Holgura de los agujeros**: en horizontal el perno se desliza libre la mitad de
  la holgura del agujero de la placa (ranura corta horizontal o estándar) más la
  mitad de la del alma (estándar) antes de apoyar. En vertical no hay holgura: la
  viga cuelga de los pernos desde el montaje. La holgura es la que deja girar la
  conexión con poco momento; por eso el Manual pide ranura corta con espesores
  mayores (tabla 10-9).

Con las fuerzas del modelo el programa revisa:

- **Perno más exigido**: su deformación más allá de la holgura contra
  Δ<sub>max</sub> = 0.34 in. El desgarre del borde sigue siendo analítico.
- **Soldadura**: la fuerza por unidad de largo donde es mayor, con las reacciones
  de la línea de soldadura sumadas en tramos de un décimo del largo de la placa (un
  nodo solo mostraría el pico de la esquina empotrada), con el aumento direccional
  de §J2.4.
- **Deformación plástica** de la placa y del alma de la viga contra el límite de
  Análisis (5 % por defecto).

El modelo muestra también el **momento** que la conexión toma en la soldadura y su
**excentricidad** e = M/V, que el reporte compara con la del diseño (a/2 o a de la
tabla 10-9), y el **giro** del extremo de la viga. Con malla rápida una combinación
tarda unos 5 minutos.

### Placa de extremo

La placa de extremo cambia el modelo donde la conexión toca el apoyo:

- **Placa** entre la cara del apoyo y el extremo de la viga, en hexaedros
  elastoplásticos. El alma comparte los nodos con la placa en todo su largo: las
  soldaduras se toman rígidas y se revisan analíticamente.
- **Contacto**: cada nodo de la cara de la placa apoya en el apoyo con un elemento
  de separación que comprime y no tracciona (sin fricción). Cuando el extremo de la
  viga gira, la parte baja de la placa aprieta el apoyo y la parte alta se separa;
  ese contacto es el que hace palanca sobre los pernos superiores.
- **Pernos al apoyo**: la placa tiene sus agujeros y cada perno sigue el movimiento medio del
  acero bajo su cabeza. Hacia afuera lo sujeta un resorte con la rigidez axial del perno, E·A<sub>b</sub>/agarre (placa
  más apoyo); en el plano de la cara, un cubo de material de perno con la ley de la
  Parte 7 y R<sub>ult</sub> = el menor entre F<sub>nv</sub>A<sub>b</sub> y el
  aplastamiento en la placa y en el apoyo (2.4 d t F<sub>u</sub>). El corte cruza en
  la cara del apoyo (x = 0), donde se corta el perno: así el momento V·e del extremo de
  la viga llega completo a la tracción de los pernos y al contacto.
- El **apoyo es el real** (ver *Apoyo real en el modelo*): el contacto y los pernos
  se apoyan en el ala o el alma del apoyo, que se dobla y deja girar más a la placa,
  y la tracción de los pernos baja respecto de un apoyo rígido.

Con las fuerzas del modelo el programa revisa la deformación del perno más exigido
(Δ<sub>max</sub> = 0.34 in), el **perno más traccionado** con su corte (tracción y
corte combinados, §J3.8: F'<sub>nt</sub> = 1.3F<sub>nt</sub> −
F<sub>nt</sub>/(φF<sub>nv</sub>) f<sub>v</sub> ≤ F<sub>nt</sub>) y la deformación
plástica de la placa y de la viga. En la curva momento-giro se agrega un evento: el
**giro al romper un perno por tracción**, cuando su tracción llega a
F<sub>nt</sub>A<sub>b</sub>.

### Ángulo doble

El ángulo doble junta las dos ideas: el ala de cada ángulo sobre el alma de la viga
se une a ella como la placa simple, y el ala sobre el apoyo como la placa de
extremo.

- **Ángulos** en hexaedros elastoplásticos, cada uno con sus dos alas (el talón
  contra la cara del apoyo). Las alas sobre el apoyo apoyan por contacto sin
  fricción.
- **Pernos del alma**: un cubo de material de perno entre el agujero del alma y los
  agujeros de los dos ángulos, a **corte doble**: R<sub>ult</sub> = el menor entre
  2F<sub>nv</sub>A<sub>b</sub>, el aplastamiento en los dos ángulos
  (2 × 2.4 d t F<sub>u</sub>) y en el alma (2.4 d t<sub>w</sub> F<sub>u</sub>),
  con la holgura horizontal de los agujeros estándar.
- **Pernos al apoyo**: como en la placa de extremo, a corte simple (R<sub>ult</sub>
  = el menor entre F<sub>nv</sub>A<sub>b</sub> y el aplastamiento en el ángulo y en
  el apoyo) y a tracción con su rigidez axial.

El programa revisa la deformación del perno más exigido del alma y la del perno más
exigido al apoyo (Δ<sub>max</sub> = 0.34 in) y la deformación plástica de los
ángulos y de la viga. La **tracción de los pernos al apoyo** (tracción y corte,
J3.7, con el efecto palanca de las alas) **entra al veredicto** como cualquier
verificación: el Manual diseña esos pernos solo a corte, pero si el modelo da una
tracción que no cumple, la conexión no cumple (rige el mayor entre FEM y
analítico). La palanca del perno superior es local a las alas delgadas y casi no
baja con el apoyo real (ver *Apoyo real en el modelo*). La rotura del primer perno
por tracción (T = F<sub>nt</sub>A<sub>b</sub>) también corta la curva momento-giro.

### Asientos

La viga no cuelga de su alma: su ala inferior se apoya en el ángulo de asiento y un
ángulo superior en el ala de arriba la mantiene derecha. El modelo tiene:

- **Ángulo de asiento** en hexaedros elastoplásticos: el ala vertical contra la cara
  del apoyo (apoyada por contacto sin fricción y tomada por sus pernos al apoyo,
  como la placa de extremo) y el ala saliente bajo la viga. Un asiento soldado se une
  al apoyo a lo largo de los dos extremos de su ala vertical (los filetes del
  detalle del Manual, que se revisan analíticamente).
- **Asiento rigidizado soldado**: la placa de asiento sobre la placa rigidizadora,
  centrada bajo el alma de la viga, ambas unidas al apoyo en toda su cara (las
  soldaduras se revisan analíticamente); el ángulo superior va soldado. Con asientos
  a ambos lados del alma de la columna se modela solo este lado.
- **Asiento rigidizado apernado**: la placa de asiento sobre los dos ángulos espalda
  con espalda; sus alas salientes forman el rigidizador y sus otras alas se apoyan en
  el apoyo por contacto y se apernan a él como la placa de extremo.
- **Ángulo superior** igual, sobre el ala superior: su ala vertical apernada al apoyo
  y su ala horizontal apernada al ala de la viga (soldado: unido a lo largo del
  talón de cada ala). Se toma de acero A36, con los pernos en el gramil usual del
  ala.
- **Apoyo de las alas**: cada nodo del ala inferior sobre el asiento se apoya en el
  nodo del asiento en el mismo lugar por un contacto sin fricción (comprime, no
  tracciona); el ala superior toca el ángulo superior igual.
- **Pernos que atraviesan las alas** (dos en el asiento, en el gramil del ala de la
  viga, y los del ángulo superior): el acero del ala y el del ángulo
  bajo la cabeza, alrededor de sus agujeros, unidos por resortes lineales (a corte, la rigidez inicial de
  la ley del Manual Parte 7; axial, E·A<sub>b</sub>/agarre).

Al girar el extremo de la viga, el ala inferior se acerca al apoyo sobre el asiento y
el ala superior tira del ángulo superior, cuyos pernos al apoyo toman tracción. El
programa revisa, con la regla del mayor entre FEM y analítico:

- la deformación del perno más exigido del asiento (o de los ángulos rigidizadores)
  al apoyo y la del ángulo superior
  (Δ<sub>max</sub> = 0.34 in);
- la tracción con corte de esos pernos (§J3.8), por separado para el asiento y para
  el ángulo superior;
- el corte del perno más exigido que atraviesa un ala, contra el menor entre
  F<sub>nv</sub>A<sub>b</sub> y el aplastamiento 2.4 d t F<sub>u</sub>;
- la deformación plástica del asiento, del ángulo superior, de la viga y del apoyo
  real (5 %).

El ángulo superior es flexible a propósito: en vanos largos fluye al girar la viga.
Si su deformación plástica pasa el límite, use un ángulo más grueso o revise el vano.
La abolladura y la fluencia local del alma de la viga se revisan solo
analíticamente (J10).

### Apoyo real en el modelo

![Apoyo rígido y apoyo real en el modelo CalculiX](img/es/corte_simple_apoyo_real.png)

Los ensayos en que se apoyan las tablas del Manual se hicieron con columnas y vigas
reales, no con un apoyo indeformable. Por eso el modelo incluye, por defecto, un
**tramo del apoyo** en hexaedros elastoplásticos con el acero del apoyo:

- **Ala de la columna:** la columna completa (ala en la cara, alma y ala opuesta) un
  peralte de columna por encima y por debajo de la conexión.
- **Alma de la columna:** la misma longitud de columna, con el alma en la cara entre
  sus alas, que sobresalen hacia la viga.
- **Alma de la viga principal:** la viga principal un peralte a cada lado de la
  conexión (al menos un peralte de la viga), con el alma en la cara entre sus alas,
  al nivel que da el desnivel bajo su tope.

Los extremos del tramo están empotrados. La cara del apoyo tiene las mismas líneas
de malla que la placa o los ángulos, así que cada nodo de la conexión tiene un nodo
del apoyo enfrente:

- **Placa simple:** la soldadura une cada nodo del borde de la placa con el nodo del
  apoyo por resortes muy rígidos en las tres direcciones; sus fuerzas dan la
  soldadura, el corte V, la carga axial y el momento M en la cara.
- **Placa de extremo y ángulo doble:** el contacto sin fricción va de la placa o del
  ala al apoyo, cada perno al apoyo tira del acero del ala o del alma
  bajo su cabeza, alrededor de su agujero (su rigidez axial E·A<sub>b</sub>/agarre), y su cubo a corte
  se apoya en ese mismo acero. V, N y M se obtienen de las reacciones de los
  extremos del tramo, con su brazo.

Con el apoyo real el ala o el alma se dobla bajo la conexión y la conexión toma
menos momento. Resultados de los ejemplos con malla rápida (combinación LRFD mayor):

| Conexión | Apoyo | M en la cara, rígido → real | Perno más traccionado | Suma de tracciones |
|---|---|---|---|---|
| Placa simple II.A-17A | ala W14X90 (0.71 in) | 156 → 156 kip·in | — | — |
| Placa de extremo II.A-11A | alma W21X62 (0.40 in) | 90 → 63 kip·in | 11.8 → 8.8 kips | 55 → 29 kips |
| Ángulo doble II.A-1A | ala W14X90 (0.71 in) | 822 → 817 kip·in | 16.6 → 17.3 kips | 158 → 155 kips |
| Ángulo doble II.A-1A | alma W14X90 (0.44 in) | 822 → 499 kip·in | 17.3 → 17.8 kips | 165 → 90 kips |

Un ala gruesa se comporta casi como un apoyo rígido; un alma delgada reduce mucho
el momento y la tracción total de los pernos. La tracción del perno superior del
ángulo doble casi no cambia: viene de la palanca local de las alas delgadas de los
ángulos, no del apoyo. El programa revisa además la **deformación plástica del apoyo** con el mismo límite
de Análisis que la placa y la viga. El tramo no incluye las cargas propias del apoyo
(carga axial de la columna, flexión de la viga principal) ni otras conexiones en el
mismo nudo.

Marque **Apoyo rígido en el modelo CalculiX** (página Configuración y perfiles) para
volver al apoyo indeformable de las versiones anteriores, por ejemplo para comparar.
El modelo con el apoyo real tarda unas tres veces más.

## Curva momento-giro

Después de las combinaciones, **Resolver** calcula siempre la curva momento-giro
con un modelo más:

1. La viga se carga hasta la mayor reacción de las combinaciones (como una
   combinación más).
2. Con esa carga, la sección del centro del vano gira hasta dos veces el giro
   requerido (al menos 0.06 rad), y el extremo de la viga gira sobre la conexión.
   La viga lejos de la conexión queda elástica: su rótula plástica no es parte de
   la conexión.

Los pernos llevan aquí su resistencia nominal R<sub>ult</sub> (cómo se comporta la
conexión, no su resistencia de diseño). Todo va en una sola corrida: la carga sube
en el primer 20 % y después gira el centro del vano con la carga fija.

![Curva momento-giro (esquema)](img/es/corte_simple_curva.png)

La curva típica tiene tres tramos: primero la placa y los pernos se deforman
elásticamente; después la curva se aplana mientras los pernos recorren la holgura
horizontal de los agujeros (casi sin aumentar el momento); y al apoyar los pernos
el momento vuelve a subir y se curva a medida que los pernos se acercan a su
resistencia. De la curva salen:

- **Giro al romper el primer perno**: cuando su deformación más allá de la holgura
  llega a Δ<sub>max</sub> = 0.34 in.
- **Giro al tocar el ala**: cuando el extremo del ala inferior recorre la
  separación entre la viga y el apoyo (el modelo no tiene contacto: desde ahí la
  conexión ya no es simple).
- **Giro disponible** θ<sub>u</sub>: el primero de los dos (en la placa de extremo,
  también la rotura por tracción de un perno), o el final de la curva.
  La verificación pide θ<sub>u</sub> ≥ giro requerido (AISC 360-22 §B3.4a).
- **Rigidez** K<sub>s</sub> = M<sub>s</sub>/θ<sub>s</sub> con la reacción de servicio
  (la mayor ASD, o la mayor LRFD / 1.5): K<sub>s</sub>L/EI ≤ 2 es una conexión
  simple, ≥ 20 totalmente restringida y entre ambas parcialmente restringida
  (Comentario B3.4). La verificación pide K<sub>s</sub>L/EI ≤ 2.

**Análisis › Curva M-θ** la muestra con el giro requerido, la rotura del primer
perno, el contacto del ala y las rectas K·L/EI = 2 y 20. Va también en el reporte,
después del giro requerido.

## En la interfaz

- **Geometría**: páginas Configuración y perfiles, Placa, Pernos, Extremo de la
  viga, Destaje (con la casilla que lo activa) y Giro. Los datos que no aplican se
  apagan: líneas y gramil solo en la extendida, desnivel solo con viga principal,
  deriva solo con la revisión marcada. La vista 3D muestra el apoyo, la viga con
  su destaje, la placa y los pernos.
- **Cargas**: casos de servicio con V y P y sus combinaciones LRFD o ASD, como en
  las otras conexiones.
- **Análisis › Resolver**: calcula todas las combinaciones, la geometría, la
  disposición de pernos y el giro requerido, que se ve en el registro y en
  **Giro requerido**, y resuelve con CalculiX las combinaciones marcadas en Cargas.
  **Combinación** y **Resultado** muestran en la vista 3D el esfuerzo de von Mises,
  la deformación plástica, el desplazamiento o el modelo. Si la disposición de
  pernos no es construible, la barra de estado lo dice, el bloque de disposición
  muestra qué distancia falta y CalculiX no corre. **Curva M-θ** muestra la curva
  momento-giro.
- **Verificación**: la tabla con los bloques Geometría y Disposición de pernos
  primero y luego cada combinación; al elegir una fila se ve su traza.
- **Reporte**: HTML, PDF y Word.

## Reporte

El reporte sigue el orden común: datos, el modelo de elementos finitos y su malla,
giro requerido y curva momento-giro, geometría, disposición de pernos, cargas y, en cada combinación,
primero el modelo CalculiX (resultados, gráficos y verificaciones con sus fuerzas)
y después las verificaciones analíticas con su traza de cálculo; al final el
resumen, recomendaciones, requisitos de instalación y alcance.

Las recomendaciones cuidan la ductilidad: para ganar resistencia proponen más
pernos, pernos más grandes o una placa más larga antes que una placa más gruesa,
porque una placa gruesa deja de girar.
