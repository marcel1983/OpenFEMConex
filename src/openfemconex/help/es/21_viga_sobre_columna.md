# Viga continua sobre columna

La **viga continua sobre columna** pasa una viga W por encima de una columna W o HSS
(rectangular, cuadrada o redonda) y la apoya en la placa superior de la columna, apernada
o soldada al ala inferior de la viga. Es común en techos con vigas en voladizo y vigas
suspendidas. Hay cuatro tipos en el diálogo Agregar conexión, en la familia *Viga sobre
columna*, uno por configuración.

Las verificaciones son las del motor de OpenConex (módulo
`openconex.connections.beam_on_column.support`), que OpenFEMConex llama con los datos del
proyecto (módulo `openfemconex.beam_on_column_project`). Normas: AISC 360-22 (Capítulo J y
Apéndice 6); Manual AISC 16.ª ed., Partes 7 a 9; Guías de Diseño 13 (atiezadores) y 24
(uniones de HSS, §6.1) de AISC. Los esquemas de este tema son dibujos propios.

## Configuraciones

![Configuraciones de la viga sobre columna](img/es/vc_configuraciones.png)

| Configuración | Descripción |
|---|---|
| VC-1 Placa apernada | Placa soldada a la columna y unida al ala inferior con cuatro pernos, dos a cada lado de la columna. La viga no tiene atiezadores: el ala inferior necesita una riostra propia. |
| VC-2 Con atiezadores | VC-1 con atiezadores a los dos lados del alma. Los de altura completa sujetan la cabeza de la columna desde el ala superior. |
| VC-3 Soldada | Sin pernos: el ala se suelda a la placa superior en sus dos bordes, o la columna se suelda directamente al ala. Atiezadores opcionales. |
| VC-4 Cerca del extremo | La viga termina cerca del eje de la columna. Baja la resistencia del alma y del ala (§J10) y cuenta la distancia de los pernos al extremo. Atiezadores opcionales. |

## Sujeción lateral

![Sujeción lateral en el apoyo](img/es/vc_sujecion.png)

La cabeza de la columna no está en un piso rígido: solo la une a la estructura la viga que
pasa por encima. Además, sobre un apoyo interior el momento comprime el ala inferior, que
tiende a pandear de lado. El apoyo necesita dos cosas:

- El **ala superior sujeta** en la columna, por la cubierta, una correa o un puntal.
- Una sujeción a la altura del ala inferior: una **riostra al ala inferior** (un tornapunta o
  la cuerda inferior de una correa) o **atiezadores de altura completa**, que unen el ala
  inferior y la columna con el ala superior sujeta.

Si falta una de las dos, el apoyo **no cumple**.

La fuerza que debe resistir la sujeción y su rigidez salen del Apéndice 6 de AISC 360-22:

- P<sub>br</sub> = 0.01 P<sub>r</sub> (columna, §6.2.2) + 0.02 M<sub>r</sub> C<sub>d</sub> /
  h<sub>o</sub> (viga, §6.3.1b).
- β<sub>br</sub> = (1/φ) [8 P<sub>r</sub> / L<sub>br,c</sub> + 10 M<sub>r</sub>
  C<sub>d</sub> / (L<sub>br,b</sub> h<sub>o</sub>)], con φ = 0.75 (Ω = 2.00 en ASD).

M<sub>r</sub> es el momento que comprime el ala inferior. La parte de la columna y la de la
viga se suman porque las dos empujan el mismo punto, como hace el §6.4(b) con una
viga-columna. L<sub>br,c</sub> y L<sub>br,b</sub> son las longitudes reales sin arriostrar.
C<sub>d</sub> es 1.0; use 2.0 si la viga trabaja en doble curvatura y esta sujeción es la más
cercana al punto de inflexión (§6.3.1a).

Con **riostra**, se comparan P<sub>br</sub> y β<sub>br</sub> con su resistencia disponible y
su rigidez, que son datos. La resistencia va con el método de las combinaciones: φR<sub>n</sub>
en LRFD o R<sub>n</sub>/Ω en ASD. La riostra se diseña aparte.

Con **atiezadores de altura completa** y sin una riostra que cumpla, P<sub>br</sub> por el
peralte de la viga es un momento a lo ancho de la viga que pasa por los atiezadores, su
soldadura al ala inferior, los pernos, la placa y la columna. La rigidez es la de los
atiezadores en voladizo desde el ala inferior, en serie con la flexión de la columna
articulada en la base. Si hay una riostra que cumple, la junta no recibe ese momento.

Datos de la página *Sujeción lateral*: si el ala superior está sujeta, la distancia del apoyo
al próximo arriostre del ala inferior (L<sub>br</sub> de la viga, el mayor de los dos lados),
el largo no arriostrado de la columna a lo ancho de la viga (L<sub>br</sub> de la columna),
C<sub>d</sub> (1.0, o 2.0 en el arriostre más cercano al punto de inflexión) y la riostra con
su resistencia y su rigidez.

## Cómo viaja la fuerza

![Camino de las fuerzas](img/es/vc_fuerzas.png)

Ejes: x a lo largo de la viga, y a lo ancho y z hacia arriba, con el origen en la cara
inferior de la viga, bajo el alma. El lado 1 es −x y el lado 2, +x.

- **Cabeza de la columna.** Por equilibrio, la columna recibe la compresión V1 + V2 + P, el momento
  M<sub>y</sub> = M1 − M2 + H<sub>x</sub> d/2 en el plano de la viga y M<sub>x</sub> =
  |H<sub>y</sub>| d + |P e| a lo ancho. El reporte lo muestra en una tabla.
- **Pernos.** Giran sobre la cara comprimida de la columna, como en el ejemplo 6.1 de la Guía
  de Diseño 24. No se usa el eje neutro elástico, que daría menos de la mitad de la tracción
  de ese ejemplo. Los pernos se revisan con efecto palanca en el ala de la viga y en la
  placa (Manual, Parte 9).
- **Alma de la viga.** Sobre cada cara de la columna, fluencia y aplastamiento con un largo
  cargado igual al espesor de la pared más cinco espesores de placa (§J10.2, §J10.3). Dos
  pares de atiezadores sobre las caras de una HSS, o sobre las alas de una W, toman esa
  carga.
- **Columna.** Solo trabaja la franja de la cara que queda bajo el alma de la viga, de ancho
  w = 2 k<sub>1</sub> + 5 t<sub>f</sub> + 5 t<sub>p</sub>, o el ancho de los atiezadores que
  quedan sobre ella. En una redonda, la misma franja se mide sobre la circunferencia. En una
  W girada 90° la franja cruza el alma de la columna.
- **Momento a lo ancho.** H<sub>y</sub>, la excentricidad y la sujeción lateral flexionan los
  atiezadores (o el alma sola, si no los hay) y suman tracción en dos de los pernos.

## Viga con pendiente

![Viga con pendiente](img/es/vc_pendiente.png)

La viga puede subir o bajar a lo largo de su eje hasta 15° (27 %), en cualquiera de las cuatro
configuraciones; los documentos la llaman VC-5. La placa superior sigue a la viga y la columna,
vertical, se corta en bisel. Es positiva si la viga sube hacia el lado 2.

- **Cargas.** Con *Cargas verticales y horizontales*, V1, V2 y P son verticales, H<sub>x</sub> es
  horizontal y el programa las pasa a los ejes de la viga. Sin esa casilla, V1, V2 y P son
  perpendiculares a la viga y H<sub>x</sub> va a lo largo de ella, como las fuerzas en los extremos de
  barra de un programa de análisis. M1 y M2 no cambian. Las fuerzas son las del punto donde se
  cruzan los ejes de la viga y de la columna.
- **Fuerza a lo largo de la placa.** Una reacción vertical R comprime la placa con R cos θ y deja
  R sen θ a lo largo de ella. Esa parte la toman los pernos en corte y las soldaduras, aunque no
  haya carga horizontal: con 10° es el 17 % de R.
- **Columna.** Recibe R por su eje, sin corte ni momento si la carga es vertical. Su huella en la
  placa crece 1/cos θ; los pernos deben quedar fuera de ella.
- **Soldadura de la columna.** En las caras de adelante y de atrás la placa y la pared forman
  ángulos de 90° − θ y 90° + θ. La garganta del filete es la de esa unión en T oblicua: la del lado
  abierto en una HSS y el promedio de los dos lados en una W.
- **Atiezadores.** Se suponen perpendiculares a las alas.

La vista 3D, el modelo CalculiX y sus resultados muestran la viga con su pendiente.

## Viga variable o acartelada

![Viga variable y viga acartelada](img/es/vc_variable.png)

La viga puede ser más alta sobre la columna, en cualquiera de las cuatro configuraciones. Se elige en la
página *Altura de la viga*:

- **De altura variable (VC-7).** Viga armada de tres placas. Los datos son la altura sobre la columna, el
  ancho y espesor de las alas, el espesor del alma y el ángulo de cada ala a cada lado. El ala inferior
  sube al alejarse de la columna; la superior puede bajar, o seguir recta con pendiente (ángulos opuestos
  en los dos lados). La viga del catálogo no se usa.
- **Acartelada (VC-8).** La viga W de *Perfiles* con una cartela debajo, de ala y alma de placa. Los datos
  son su altura bajo la viga, sus placas y la distancia del eje de la columna a su extremo en cada lado.

En las dos, el ala inferior es plana y paralela a la placa superior en un largo centrado en la columna,
que debe cubrir la placa. Los ángulos se limitan a 30°.

La sección sobre la columna, la más alta, reemplaza a la de la viga en todas las verificaciones del
apoyo. Además se verifica:

- **Sección armada.** Flexión por teoría elástica, con pandeo local del ala y del alma esbeltas (§F4,
  §F5), y corte de cada panel del alma (§G2.1).
- **Corte con alas inclinadas.** El ala inclinada lleva parte del corte. El alma recibe
  V<sub>w</sub> = V + M (tan α<sub>b</sub> + tan α<sub>t</sub>) / h<sub>o</sub>: menos con el momento negativo
  de un apoyo interior, más si el momento se invierte.
- **Quiebres del ala.** Donde el ala cambia de dirección, su fuerza |M| / h<sub>o</sub> deja una parte a lo
  alto del alma, |M| sen α / h<sub>o</sub>. Con el ala comprimida tira de ella hacia afuera; con el ala en
  tracción empuja el alma. La toman el ala y el alma (§J10.1 a §J10.3) o un par de atiezadores en cada
  quiebre. Lo mismo se verifica en el extremo de la cartela y donde el ala superior quiebra sobre la
  columna.
- **Soldadura del alma a las alas.** Flujo de corte con las fuerzas concentradas, y tamaño mínimo (Tabla
  J2.4).

La fuerza de los quiebres usa el momento en la columna y no descuenta lo que lleva el alma, así que es un
límite superior. El pandeo lateral de la viga variable y sus secciones lejos de la columna se diseñan
con el miembro (Guía de Diseño 25 de AISC); este programa no lo hace.

El modelo CalculiX sigue las alas con su inclinación y los atiezadores de los quiebres. Termina antes del
extremo de la cartela y usa el acero más débil entre la viga y sus placas.

## Estados límite

| Elemento | Verificaciones |
|---|---|
| Sujeción lateral | Sujeción declarada; resistencia y rigidez de la riostra, o rigidez de los atiezadores con la columna (Apéndice 6) |
| Pernos | Tracción, corte, interacción y deslizamiento si es crítico (§J3); aplastamiento y desgarro en la placa y en el ala (§J3.11) |
| Placa y ala | Efecto palanca en las dos (Manual, Parte 9); flexión local del ala (§J10.1) |
| Alma de la viga | Fluencia a tracción y a compresión (§J10.2), aplastamiento (§J10.3), pandeo por compresión con carga sobre la columna (§J10.5) y flexión a lo ancho sin atiezadores |
| Columna | Fluencia y aplastamiento de la pared bajo la placa, contacto del extremo cepillado (§J7) y sección bajo P, M<sub>x</sub> y M<sub>y</sub> |
| Soldaduras | Columna a la placa o a la viga; placa al ala (VC-3); tamaño mínimo (Tabla J2.4) |
| Atiezadores | Compresión como columna, compresión con flexión a lo ancho, contacto, soldadura al alma y al ala inferior, ancho y espesor mínimos (§J10.8) |
| Viga | Flexión y corte de la sección sobre la columna; rotura del ala inferior en los agujeros (§F13.1) |
| Viga variable o acartelada | Quiebres de las alas y extremo de la cartela (§J10.1 a §J10.3), atiezadores de los quiebres, soldadura del alma a las alas |
| Disposición | Separación y distancias al borde de los pernos en la placa y en el ala, agujeros fuera del filete del alma, atiezadores dentro del ala |

La disposición va en un bloque propio que no depende de las cargas. El veredicto de cada
combinación es el peor de todas sus verificaciones: si una no cumple, la conexión no cumple.

## Datos

### Perfiles

Configuración; viga W y su acero; distancia del eje de la columna al extremo de la viga
(vacía si la viga sigue a los dos lados; obligatoria en VC-4, con el extremo en el lado 2).
Columna (W, HSS o PIPE del catálogo AISC), su orientación (*alma a lo largo de la viga* o
*girada 90°*) y su acero (vacío: A992 en W, A500 Gr. C en HSS). Pendiente de la viga y si sus
cargas son verticales (ver *Viga con pendiente*). Excentricidad del eje de la
columna al alma de la viga y si el extremo de la columna está cepillado: con el extremo
cepillado la compresión pasa por contacto; si no, pasa por la soldadura.

### Altura de la viga

Constante, variable o acartelada, con sus placas, su acero, el largo plano del ala inferior, los ángulos
o el largo de la cartela, el filete del alma a las alas y los atiezadores de los quiebres (ver *Viga
variable o acartelada*).

### Placa y pernos

Largo (a lo largo de la viga), ancho y espesor de la placa superior, y el acero de las placas y
atiezadores. En VC-3 la placa es opcional y se suelda a los dos bordes del ala. Son siempre
cuatro pernos: diámetro, grado, rosca, agujero, separación a lo largo de la viga y gramil a lo
ancho. Los pernos deben quedar fuera de la columna a lo largo de la viga y los agujeros, fuera
del filete del ala con el alma. Con deslizamiento crítico se agrega esa verificación con la
pretensión de la Tabla J3.1 y superficie clase A.

### Soldadura

Filete alrededor de la columna (tamaño y electrodo) o CJP.

### Atiezadores

Siempre en VC-2, opcionales en VC-3 y VC-4. Pares: dos sobre las caras de la columna o uno sobre
su eje. En una HSS, un par en el eje solo sujeta la junta; el alma y la pared se verifican como
si no estuviera. En una W girada es al revés: el par en el eje queda sobre el alma de la
columna. Ancho desde el alma, espesor, recorte de la esquina, filetes al alma y al ala inferior
y si son de altura completa. Sin el filete al ala inferior, la verificación de esa soldadura no
cumple cuando hay momento a lo ancho.

## Cargas y reporte

Casos de carga de servicio, tomados del análisis de la viga en la columna:

- **V1, V2:** corte de cada lado, positivo si empuja la columna hacia abajo.
- **M1, M2:** momento de la viga a cada lado, positivo si tracciona el ala inferior. Sobre un
  apoyo interior son negativos. Si M1 y M2 son iguales, la columna no recibe momento.
- **P:** carga sobre el ala superior justo en la columna.
- **Hx:** fuerza a lo largo de la viga, a media altura.
- **Hy:** fuerza a lo ancho, en el ala superior.

Las combinaciones ASCE 7 en LRFD o ASD se generan de los tipos y se pueden editar.
**Análisis › Resolver** calcula todas las combinaciones y la disposición, y resuelve con
CalculiX las combinaciones marcadas y las curvas pedidas. El reporte (HTML, PDF
o Word) tiene la ficha, los datos, la vista 3D, los esquemas, la disposición, las cargas con las
fuerzas en la cabeza de la columna, las verificaciones de cada combinación con su traza, el
resumen, las recomendaciones, los requisitos de instalación y el alcance.

## Modelo CalculiX

El modelo tiene la junta y un tramo corto de cada miembro, con hexaedros: la viga, la placa en
contacto con el ala, los pernos y la soldadura de la columna como resortes, los atiezadores y la
columna. El extremo del tramo de columna está fijo y las fuerzas entran por la viga: V y M en los
dos cortes, P sobre el ala superior y H<sub>x</sub> a media altura, de modo que en el eje de la columna
son las de los datos.

A lo ancho de la viga hay dos casos, los mismos del cálculo analítico:

- **Sujetan los atiezadores.** El ala superior queda libre y lleva H<sub>y</sub> más la fuerza del
  arriostramiento P<sub>br</sub> del Apéndice 6: el alma con sus atiezadores, los pernos o la soldadura
  y la columna toman esa fuerza y su momento.
- **Sujeta la riostra.** El ala superior lleva solo H<sub>y</sub> y después queda sujeta donde está,
  antes de aplicar las otras cargas.

De cada combinación marcada en Cargas salen la tracción de los pernos con palanca, su corte, la
fuerza de las soldaduras y la deformación plástica de cada parte (límite de 5 %). Gobierna el peor
entre el modelo y el cálculo analítico.

## Curvas del apoyo

Se piden en Identificación y cada una es un modelo CalculiX más.

- **Momento-giro.** Gira la cabeza de la columna en el plano de la viga, con la viga fija en sus
  cortes. Da la rigidez K<sub>i</sub> del apoyo para el modelo de la estructura y el momento con que se
  rompe el primer perno.
- **Fuerza-desplazamiento lateral.** Empuja el ala superior a lo ancho, con la columna fija. La
  rigidez inicial, combinada con la flexión de la columna articulada en la base, se compara con la
  que pide el Apéndice 6 cuando sujetan los atiezadores. Suele ser bastante menor que la del cálculo
  analítico, que solo cuenta los atiezadores y la columna: el modelo agrega la flexión de la placa,
  del ala y de la pared de la columna. Si no alcanza, la conexión no cumple.

## Validación

El motor reproduce el ejemplo 6.1 de la Guía de Diseño 24 de AISC, 2.ª ed. (W18X40 sobre
HSS8X8X1/4, en LRFD y ASD), con diferencias de hasta 1 %: tracción del perno 7.58 kip (7.60 en
la guía), compresión en la cara 60.2 kip (60.2), fluencia y aplastamiento del alma 116 y 112 kip
(116 y 113) y de la pared de la columna 78.6 y 79.7 kip (78.6 y 79.5). Es la unión VSC-1 de
`examples/viga_sobre_columna.ocnx`. La sujeción lateral, los atiezadores y las otras configuraciones se comprobaron a mano
en OpenConex (`tests/beam_on_column/test_support.py`), sin un ejemplo publicado. La viga con pendiente, también: la
reacción vertical baja por el eje de la columna y la pendiente casi cero da la viga horizontal. La viga variable y la acartelada se comprobaron a
mano (`tests/beam_on_column/test_variable_depth.py`), también sin un ejemplo publicado.
