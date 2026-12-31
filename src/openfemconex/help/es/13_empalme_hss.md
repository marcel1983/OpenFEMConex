# Empalme de tubos HSS redondos y rectangulares

El **empalme de HSS** une dos tramos de una viga o de una columna de tubo redondo,
rectangular o cuadrado (HSS o PIPE). Hay siete tipos en el diálogo Agregar conexión, en
la familia *Empalmes*, uno por configuración.

Todo es editable: el tubo de cada lado (pueden cambiar de tamaño o de espesor), el
acero, los pernos, las bridas, las soldaduras y las placas. Las verificaciones
analíticas son las del motor de OpenConex (módulo `openconex.connections.splice.hss`),
que OpenFEMConex llama con los datos del proyecto (módulo
`openfemconex.hss_splice_project`). Normas: AISC 360-22 capítulos D a K; Manual AISC
16.ª ed., Partes 7 y 9; Guía de Diseño 24 de AISC, 2.ª ed. (bridas y placa pasante).
Todas las configuraciones toman la fuerza axial en tracción y en compresión, los dos
cortantes, la torsión y los dos momentos. Los esquemas de este tema son dibujos propios.

## Configuraciones

![Configuraciones del empalme de HSS](img/es/hss_configuraciones.png)

| Configuración | Descripción |
|---|---|
| R-1 Brida redonda | Tubos redondos con una brida circular soldada a cada uno y pernos en un círculo. La brida se verifica con la línea de fluencia de la Guía de Diseño 24 (con F<sub>u</sub>) y los pernos con su factor de palanca. |
| C-1 Brida en dos lados | Tubos rectangulares o cuadrados con bridas rectangulares y pernos en dos caras opuestas (las de ancho B o las de alto H). Palanca con b' medido desde la cara interior del tubo y F<sub>y</sub>. |
| C-2 Brida en cuatro lados | Pernos en las cuatro caras. Palanca de la Parte 9 del Manual con F<sub>u</sub> y la longitud tributaria por perno de la guía. |
| W-1 Soldadura directa | Tubos soldados a tope con CJP (desarrolla el tubo) o PJP (la garganta toma la fuerza de la pared). Si el espesor cambia más de 1/8 in, el tubo grueso lleva una transición biselada. |
| P-1 Placa de tope | Una placa entre los tubos, cada uno soldado a ella con filete; típica en columnas con cambio de sección. Si las paredes no coinciden, la placa trabaja en voladizo entre ellas. |
| K-1 Placa pasante | Una placa (o dos en cruz) ranurada en los dos tubos y soldada a sus paredes; la placa cruza la separación entre los extremos. El tubo se verifica a rotura con el rezago de cortante de la Tabla D3.1. |
| S-1 Cubreplacas laterales | Tubos rectangulares o cuadrados con una cubreplaca en cada cara de un par (±z, ±y) o de las cuatro, empernada a los dos tubos con pernos pasantes (cruzan el tubo) o ciegos (datos del fabricante). Admite cambio de sección con rellenos. |

## Cómo viaja la fuerza

![Fuerzas en el empalme de HSS](img/es/hss_fuerzas.png)

Ejes de la junta: x a lo largo del miembro, y a lo ancho (B) y z a lo alto (H). Las
cargas son N (tracción positiva), V<sub>y</sub>, V<sub>z</sub>, la torsión T, M<sub>y</sub>
(tracción del lado +z) y M<sub>z</sub> (tracción del lado +y).

- **Bridas (R-1, C-1, C-2).** La tracción de cada perno sale de un plano de
  deformaciones con los pernos a tracción y las bridas en contacto solo donde se
  comprimen (el método elástico de la Parte 7 del Manual en dos ejes). La compresión
  pasa por contacto. El efecto palanca de la guía se aplica al perno más cargado; la
  guía lo desarrolla para tracción axial, así que con momento el resultado está fuera
  de su rango validado y el programa lo dice en la traza. El cortante y la torsión van
  a los pernos por corte (método elástico polar).
- **Soldaduras del tubo a la placa.** Una línea de soldadura alrededor del tubo con el
  esfuerzo elástico N/L + M c/I más V/L y T r/J. Con extremos cepillados la compresión
  pasa por contacto y la soldadura solo toma la tracción.
- **Soldadura directa (W-1).** La CJP desarrolla el metal base: gobiernan las
  verificaciones del tubo. La PJP toma la fuerza por unidad de largo de la pared sobre la
  garganta efectiva.
- **Placa de tope (P-1).** Si las paredes de los tubos no coinciden, la placa lleva la
  fuerza de la pared del tubo menor en voladizo sobre el desfase (flexión y corte).
- **Placa pasante (K-1).** La placa toma N, los momentos (más V g/2 al final de la
  separación), V y T; sus soldaduras los toman como un grupo de líneas.
- **Cubreplacas laterales (S-1).** N, M<sub>y</sub> y M<sub>z</sub> se reparten
  elásticamente entre las cubreplacas, tomadas como una sección propia: cada una recibe
  una fuerza axial y un momento en su plano. V<sub>y</sub> va a las cubreplacas de ±z,
  V<sub>z</sub> a las de ±y y la torsión como flujo de corte (Bredt) o, con un solo par,
  como un par de fuerzas. Sin el par que le corresponde, el cortante de esa dirección no
  tiene camino y la verificación falla. Cada grupo de pernos (una cubreplaca en un tubo)
  toma su fuerza con el método elástico, con el cortante aplicado en la junta.
- **Sección del tubo.** Los dos tubos se verifican en la junta con las resistencias de
  la sección (§H1.1 y §H3.2, con pandeo local; sin pandeo del miembro).

## Estados límite

| Elemento | Verificaciones |
|---|---|
| Tubos | Interacción de N, M, V y T en la sección de cada tubo (§H1.1, §H3.2); rotura en la sección ranurada (K-1, Tabla D3.1) |
| Pernos | Cortante y torsión (§J3.7), tracción con palanca (Guía 24, Manual Parte 9), aplastamiento y desgarro en las bridas (§J3.11), deslizamiento si es crítico (§J3.9) |
| Bridas | Línea de fluencia de la brida redonda; palanca y límite de α' en las rectangulares; longitud tributaria por perno |
| Soldaduras | Filete del tubo a la placa (§J2.4), capacidad para desarrollar la pared, PJP (§J2.4), soldaduras de la placa pasante y metal base junto a ellas |
| Placas | Placa de tope a flexión y corte; placa pasante en la separación (§H1, §J4) |
| Cubreplacas (S-1) | Pernos (un plano de corte por cara, aplastamiento y desgarro en la cubreplaca y en la pared, §J3.7 y §J3.11; rellenos §J5.2); cubreplaca a tracción (§J4.1), compresión en la separación (§J4.4), corte (§J4.2) y bloque de corte (§J4.3); bloque de corte en la pared; rotura del tubo en los agujeros (§D3, U = 1 con las cuatro caras o Tabla D3.1 caso 2 con un par); camino del cortante |
| Atiezadores | Brida entre atiezadores con líneas de fluencia; espesor, esbeltez y largo del atiezador; cortante en la pared del tubo; soldaduras a la placa y al tubo; espacio para la llave (Guía de Diseño 39) |
| Disposición | Separación mínima y máxima de los pernos (§J3.4, §J3.6), distancia al borde (Tabla J3.4), espacio para la llave junto a la soldadura, pernos dentro de las esquinas del tubo, tamaños mínimos de soldadura (Tablas J2.3 y J2.4), largo mínimo de los filetes, alineación de las paredes y transición de espesores, tamaño de las placas; en S-1, pernos dentro de la parte plana de la cara (B − 3t), rellenos de hasta 3/4 in, cubreplacas que no chocan en las esquinas y pernos pasantes de ±z y ±y a distinta altura |

La disposición va en un bloque propio que no depende de las cargas; un valor fuera de
los mínimos se marca como error en la tabla y en el reporte.

## Datos

### Tubos

Configuración, miembro (columna o viga, solo para los textos), tubo A (el inferior de
una columna o el izquierdo de una viga) y tubo B (vacío: el mismo del A). Los dos deben
ser redondos o los dos rectangulares; R-1 es solo para redondos y C-1 y C-2 solo para
rectangulares. El acero vacío es el ASTM A500 Gr. C que corresponde al perfil. *Extremos
cepillados*: la compresión pasa por contacto; sin ellos, por las soldaduras.

### Pernos

Diámetro, grado, rosca (incluida o excluida del plano de corte) y tipo de agujero. Con
deslizamiento crítico se agrega esa verificación para el cortante y la torsión, con la
clase de superficie. Solo en las bridas.

### Bridas

Distancia b de la cara exterior del tubo A a la línea de pernos, ancho y alto de la
brida (en R-1, su diámetro), espesor de cada brida (la B vacía: la misma de la A). En
R-1, el número de pernos en el círculo. En C-1, las caras con pernos (las de ancho B o
las de alto H); en C-1 y C-2, los pernos por línea y el paso a lo ancho y a lo alto.
Las líneas quedan a H/2 + b y a B/2 + b del eje del tubo A.

### Soldaduras

Electrodo y filete de cada tubo a su placa (alrededor de todo el tubo; el B vacío: el
mismo del A). En W-1, el tipo de soldadura directa (CJP o PJP), la garganta efectiva de
la PJP y si el tubo más grueso lleva transición. El electrodo vale también para la PJP y
para la placa pasante.

### Placa de tope

Espesor, ancho y alto (en tubos redondos, el diámetro) de la placa entre los dos tubos.
Debe dar lugar a los dos tubos y a sus filetes.

### Placa pasante

Espesor y ancho de la placa (más ancha que el tubo, para soldar por fuera), ancho de la
segunda placa si va en cruz (vacío: una sola), filete y largo de cada una de las cuatro
líneas de soldadura por placa y tubo, separación entre los extremos de los tubos y
holgura de la ranura.

### Cubreplacas laterales

![Cubreplacas laterales](img/es/hss_cubreplacas.png)

Configuración S-1, solo para tubos rectangulares o cuadrados. *Caras con cubreplacas*:
las cuatro, solo las de ancho B (±z) o solo las de alto H (±y). *Separación* entre los
extremos de los tubos (0 con extremos cepillados: la compresión pasa por contacto y no
reduce la tracción de las cubreplacas). Para cada par: espesor y ancho de la cubreplaca
(a través de la cara), filas de pernos en cada tubo y su paso, líneas a través de la
cara y su gramil, distancia del extremo del tubo a la primera fila y de la última fila
al borde de la cubreplaca. El diámetro, el grado y la rosca del perno están en la
página *Pernos*.

*Tipo de perno*:

- **Pasantes**: cada perno cruza el tubo y une las cubreplacas de dos caras opuestas;
  cada cara tiene su propio plano de corte. Van con apriete ajustado (el pretensado
  aplastaría las paredes). Con cuatro caras, las filas de ±z y de ±y deben quedar a
  distinta altura (por ejemplo, otra distancia al extremo del tubo) para que los pernos
  no se crucen dentro del tubo; el programa lo verifica.
- **Ciegos** (Hollo-Bolt, Huck BOM, Ajax ONESIDE u otros): se instalan desde afuera.
  Escriba los datos del fabricante: resistencia nominal al corte por perno en un plano,
  φ y Ω, diámetro del agujero y, si los da, la separación y la distancia al borde
  mínimas. AISC 360 no trata estos pernos: su resistencia es la del fabricante y el
  reporte lo dice. El aplastamiento y el desgarro en la cubreplaca y en la pared siguen
  §J3.11 con el diámetro del perno.

Si los tubos tienen distinto tamaño exterior, la cubreplaca asienta en el mayor y un
relleno de la mitad de la diferencia va sobre el menor: los pernos de ese lado se
reducen por §J5.2 y un relleno de más de 3/4 in sin desarrollar se marca como error.

### Atiezadores

Cartelas opcionales (casilla *Lleva atiezadores*) en R-1, C-1, C-2 y P-1, soldadas al
tubo y a la placa en el plano del eje del tubo. En las bridas van en los dos tubos:
*entre pernos consecutivos* (uno cada n espacios) y, en C-1 y C-2, *en línea con las
paredes* del tubo, en los extremos de cada cara con pernos. En la placa de tope van en
el tubo menor, sobre el desfase de las paredes: el número por cara (en total si el tubo
es redondo), repartidos por igual.

![Atiezadores del empalme de HSS](img/es/hss_atiezadores.png)

- **Espesor t<sub>s</sub> y acero** (vacío: el de las placas). La Guía de Diseño 39 pide
  t<sub>s</sub> ≥ t F<sub>y</sub>/F<sub>ys</sub>, con t el espesor de diseño de la
  pared del tubo (Ec. 3-36).
- **Alto h<sub>st</sub>** desde la cara del tubo (vacío: hasta el borde de la placa) y
  **largo L<sub>st</sub>** a lo largo del tubo (vacío: h<sub>st</sub>/tan 30°, Ec. 4-4,
  con despuntes de 1 in en la esquina). La esbeltez h<sub>st</sub>/t<sub>s</sub> ≤
  0.56 √(E/F<sub>ys</sub>) (Ec. 3-37) la guía la pide solo en diseño sísmico; el programa
  la exige siempre en los empalmes.
- **Filetes a la placa y al tubo** (a cada lado; vacío: CJP). El de la placa desarrolla
  la fluencia en tracción del atiezador y el del tubo su fluencia en corte (§3.7.5).

**Cómo calcula la brida con atiezadores.** Ni la Guía de Diseño 24 ni CIDECT tienen un
método para bridas de tubos con atiezadores. El programa usa la palanca de la Parte 9 del
Manual con el parámetro de líneas de fluencia Y del panel de cada perno (entre dos
atiezadores, entre un atiezador y el borde, o sin atiezadores) en lugar de p/b':
t<sub>c</sub> = √(4 T<sub>c</sub>/(φ F<sub>u</sub> Y)) y la tracción disponible es
Q T<sub>c</sub> con Q = min(1, (t/t<sub>c</sub>)²). Se toma el menor Y entre la franja
en T, el panel con apoyo en los dos atiezadores, con apoyo en uno y el abanico alrededor
del perno. Es una interpretación del programa; reemplaza las verificaciones de la guía
para la brida, y la tracción de los pernos del modelo CalculiX la confirma (gobierna la
mayor de las dos). En la placa de tope, la franja entre atiezadores trabaja con apoyo en
los dos y nunca resiste menos que el voladizo sin ellos. También se verifica el cortante
que el atiezador transmite a la pared del tubo.

## Cargas y reporte

Casos de carga de servicio con N, V<sub>y</sub>, V<sub>z</sub>, T, M<sub>y</sub> y
M<sub>z</sub> en la junta; las combinaciones ASCE 7 en LRFD o ASD se generan de sus
tipos y se pueden editar. **Análisis › Resolver** calcula todas las combinaciones y la
disposición y luego resuelve con CalculiX las combinaciones marcadas en *Cargas* (solo
bridas R-1, C-1, C-2, placa de tope P-1 y cubreplacas S-1). En **Análisis › Resultados** se elige la
combinación y el resultado (von Mises, deformación plástica, desplazamiento o el
modelo). El reporte tiene la ficha, los datos, la vista 3D, los esquemas, el modelo de
elementos finitos, la disposición, las cargas y, en cada combinación, primero el modelo
CalculiX (resultados, figuras y verificaciones con sus demandas) y después las
verificaciones analíticas con su traza; al final, el cierre común: resumen,
recomendaciones, requisitos de instalación y alcance; con diseño sísmico, su bloque, y
con la curva momento-giro, su tabla y su gráfico.

## Modelo CalculiX

El modelo reproduce la junta con un tramo de tubo a cada lado:

- **Tubos y placas**: hexaedros C3D8I sobre una sola malla, de modo que la cara del
  tubo y la de su placa comparten nudos; un elemento en el espesor de la pared y de la
  placa. Los tubos redondos usan una malla polar. Hasta un cuarto del tubo de la junta
  el acero es plástico; más lejos, elástico, con un largo total de un ancho de tubo a
  cada lado.
- **Soldaduras**: resortes rígidos entre los nudos del extremo del tubo y los de la
  placa, agrupados en estaciones a lo largo del perímetro. Para la verificación, la
  fuerza por unidad de largo de las estaciones de cada cara se reemplaza por su recta de
  mejor ajuste (la distribución lineal del método elástico): el pico local de las
  esquinas rígidas del tubo, que un filete redistribuye, queda fuera. El reporte da
  también ese pico.
- **Pernos**: resortes entre el acero de las dos bridas bajo la cabeza y la tuerca, alrededor de
  sus agujeros, axial
  E A<sub>b</sub>/agarre y al corte con la rigidez de la Parte 7. Ajustados sin
  pretensión, como en las guías de diseño.
- **Contacto**: entre las dos bridas (nudo a superficie, ley lineal); las bridas se
  separan donde la tracción las abre y se apoyan donde hay compresión. La placa de tope
  es una sola placa entre los dos tubos.
- **Apoyos y cargas**: el extremo del tubo A empotrado; el del tubo B es una sección
  rígida con N, V, T y los momentos que dan M<sub>y</sub> y M<sub>z</sub> en la junta.

Con las demandas del modelo se verifican el cortante del perno más exigido, la
soldadura de cada tubo a su placa (resistencia direccional de §J2.4), la deformación
plástica de los tubos y de las placas (límite del 5 %) y que el modelo llegue a toda la
carga, y la **tracción FEM del perno más cargado** con su cortante (F'<sub>nt</sub> de
§J3.7). Esa tracción incluye la palanca elástica del modelo a carga mayorada, mayor que
la de los métodos de la Guía de Diseño 24 (Thornton e Igarashi, calibrados con ensayos
hasta la rotura), y se verifica además de ellos: es conservadora y suele gobernar, de
modo que pide bridas más gruesas que la guía. Por ejemplo, en el ejemplo 7.4 con brida
de 1 in (más gruesa que t<sub>c</sub>, sin palanca en la guía) el modelo da unos
128 kN por perno contra 91 kN sin palanca; las plantillas usan bridas más gruesas que
las de los ejemplos por eso.

**Atiezadores en el modelo.** Cada cartela es una placa de hexaedros (uno en su espesor)
sobre la misma malla, con el triángulo h<sub>st</sub> × L<sub>st</sub> en escalones del
tamaño de la malla (en tubos redondos, una cuña radial del espesor t<sub>s</sub> a media
altura). Se une a la cara del tubo y a la placa con resortes rígidos, como las
soldaduras, y su acero es plástico. Se verifican además su deformación plástica (5 %) y,
si va con filetes, la soldadura a la placa del atiezador más cargado: su fuerza por
unidad de largo, media en h<sub>st</sub>, con dos filetes (§J2.4). Con atiezadores la
palanca del modelo baja mucho: en el ejemplo 7.3 (P<sub>u</sub> = 150 kips) con seis
cartelas basta una brida de 3/4 in para la tracción FEM del perno, contra 1 1/2 in sin
ellas.

**Cubreplacas laterales (S-1) en el modelo.** Los dos tubos quedan uno frente al otro a
la separación de los datos y cada cubreplaca es una placa de hexaedros (uno en su
espesor) apoyada en su cara; el relleno, donde un tubo es más chico, se une a su
cubreplaca. Cada perno, en cada cara, une el acero que rodea el agujero de la cubreplaca con el
que rodea el de la pared con un resorte a lo largo del perno, E A<sub>b</sub>/agarre, y dos al
corte con la ley de la Parte 7 (su resistencia: un plano de corte, o la del fabricante
en pernos ciegos, o el aplastamiento en la placa o la pared); un perno pasante son dos
de esos conectores, uno por cara, como en el diseño analítico. Las cubreplacas se apoyan
en las paredes por contacto; con extremos terminados y sin separación, los extremos de
los tubos también. Se verifican el cortante del perno más cargado contra la resistencia
de un plano de corte (o la del fabricante), su tracción con el cortante (§J3.7; no en
pernos ciegos, sin dato del fabricante), y la deformación plástica de tubos y
cubreplacas. En la plantilla, a tracción pura cada conector toma N/24 como en el
diseño analítico (21.1 kN contra 20.8 kN con 500 kN); con M<sub>y</sub> el modelo carga
más las cubreplacas de ±y que el reparto elástico y menos las de ±z.

## Curva momento-giro

Un modelo CalculiX más, con la misma malla, en el que el extremo del tubo B gira
alrededor de y (el sentido de un M<sub>y</sub> positivo) sin otras fuerzas ni factores,
hasta una vez y media el giro elástico de los tubos con M<sub>p</sub> más 0.03 rad. Las
vigas siempre la tienen; en una columna se marca en *Identificación*. Solo para las
configuraciones con modelo CalculiX (R-1, C-1, C-2, P-1 y S-1). La curva da:

- **M<sub>u</sub>**: el momento con la rotura del primer perno (cuando su tracción llega
  a F<sub>nt</sub> A<sub>b</sub>; la rotura se marca, no se modela) o el mayor de la
  curva, frente a **M<sub>p</sub> = F<sub>y</sub> Z** del tubo más débil. En S-1 los
  pernos trabajan a corte: la rotura se marca cuando el cortante del perno más
  cargado llega a F<sub>nv</sub> A<sub>b</sub> (o a la resistencia nominal del
  fabricante en pernos ciegos).
- **K<sub>i</sub>**: la rigidez inicial, secante a M<sub>p</sub>/3, y K<sub>i</sub>·L/EI
  (L, el largo del modelo; 1 es el tubo sin cortar). El giro incluye la flexión elástica
  de los dos tramos de tubo del modelo. Sirve como resorte de giro del empalme en el
  modelo de la estructura.

**Análisis › Curva M-θ** la muestra; el reporte la pone después de las combinaciones.

## Diseño sísmico

Solo para columnas (*Diseño sísmico*): columna del sistema sismorresistente (§D2.5 de
AISC 341-22) o de un pórtico especial a momento (SMF, además §E3.6g). R<sub>y</sub> sale
de la Tabla A3.2 para el acero del tubo (A500 Gr. C: 1.3) si se deja en 0.

- **Ubicación (§D2.5a)**: el empalme a 4 ft (1.2 m) o más sobre la conexión viga-columna;
  si la altura libre es menor que 8 ft, a la mitad de ella. Con CJP (W-1) puede quedar
  más cerca, pero no menos que el alto de la columna.
- **Resistencia requerida (§D2.5b)**: las combinaciones del proyecto con la carga sísmica
  amplificada (Ω<sub>0</sub>); agréguelas en *Cargas*. En los empalmes soldados con
  tracción neta bajo ellas: una PJP con el 200 % de la demanda, y cada ala con
  0.5 R<sub>y</sub> F<sub>y</sub> b<sub>f</sub> t<sub>f</sub> de la columna menor.
  **Interpretación del programa, no texto de la norma**: AISC 341 escribe esto para
  columnas W y no menciona tubos; el programa adapta el criterio tomando cada pared del
  tubo como un ala, es decir, la combinación de capacidad *D2.5b* con tracción
  0.5 R<sub>y</sub> F<sub>y</sub> A del tubo menor. Sin combinaciones sísmicas en el
  proyecto la tracción neta no se conoce y la combinación se agrega.
- **Cortante requerido (§D2.5c)**: combinación de capacidad *D2.5c* con
  M<sub>pc</sub>/H en cada eje (M<sub>pc</sub> = F<sub>y</sub> Z del tubo menor en ese
  eje, H la altura del piso).
- **SMF (§E3.6g)**: los empalmes soldados van con CJP (g.1), o con PJP (g.2) si
  F<sub>y</sub> ≤ 60 ksi, la pared más gruesa lo es al menos un 5 % y la garganta es al
  menos el 85 % de la pared más delgada; los filetes de la placa de tope o de la placa
  pasante no cuentan. Los pernados (bridas, g.5), con la combinación *E3.6g*:
  R<sub>y</sub> F<sub>y</sub> Z<sub>x</sub> del tubo menor y ΣM<sub>pc</sub>/H<sub>c</sub>
  con H<sub>c</sub> la altura libre.

Las resistencias que vienen de resistencias esperadas se dividen por α<sub>s</sub> (1.0
LRFD, 1.5 ASD). Las combinaciones de capacidad se verifican con el diseño analítico,
sin modelo CalculiX. Los pernos del sistema sismorresistente van pretensados en
agujeros estándar, con superficies de clase A o mejor (§D2.2). Por eso las cubreplacas
laterales (S-1) no sirven en el sistema sismorresistente: los pernos pasantes de un tubo
van ajustados y los ciegos no son pernos de §J3; el programa lo marca como error.

## Validación

Los ejemplos de la Guía de Diseño 24 de AISC (2.ª ed.) se reproducen dentro del 1 %:
brida redonda del ejemplo 7.3 (espesor requerido, número de pernos y filete), brida en
cuatro lados del ejemplo 7.4 (longitud tributaria, t<sub>c</sub>, α' y filete) y placa
pasante del ejemplo 7.2 (fluencia y rotura del tubo con U, placa y soldaduras). Las
pruebas están en OpenConex (`tests/splice/test_hss.py`). Las plantillas de las
configuraciones R-1, C-2 y K-1 parten de esos ejemplos.

Las reglas de los atiezadores reproducen el ejemplo 5.3-2 de la Guía de Diseño 39
(espesor, esbeltez, largo y soldaduras, LRFD y ASD). La brida con atiezadores no tiene
ejemplo publicado: se comprueba que nunca resiste menos que sin ellos y se compara con
el modelo CalculiX.

Las cubreplacas laterales (S-1) no tienen ejemplo publicado del empalme completo: las
verificaciones aplican las ecuaciones de §J3, §J4, §J5.2 y §D3, comprobadas con cálculo
manual (corte del perno de la Tabla 7-1 del Manual, aplastamiento, desgarro, rellenos) y
con el equilibrio del reparto de N, M, V y T (`tests/splice/test_hss_side_plates.py` en
OpenConex). El modelo CalculiX reproduce el reparto a tracción pura (N/24 por conector en
la plantilla, dentro del 5 %).
