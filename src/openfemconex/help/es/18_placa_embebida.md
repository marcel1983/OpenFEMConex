# Placa embebida en concreto

Una **viga de acero** llega a un **muro** o a una **columna rectangular** de concreto y se une
con una **placa simple** soldada en el sitio a una **placa embebida**: una placa colada a ras de
la cara del concreto y anclada con **pernos de cabeza** soldados a su espalda. Es la unión típica
de las vigas de piso con un núcleo de concreto.

En el diálogo Agregar conexión los dos tipos están en la familia *Placa embebida en concreto*. La
viga unida con pernos que atraviesan el muro es otro tema (*Pernos pasantes en concreto*).

El cálculo tiene dos partes: las verificaciones **analíticas** del motor de OpenConex
(`openconex.connections.embedded_plate`), que OpenFEMConex llama con los datos del proyecto
(módulo `openfemconex.embedded_plate_project`), y un **modelo CalculiX** (módulo
`openfemconex.embedded_plate_fem`). En cada verificación gobierna el ratio mayor. Los
requisitos sísmicos de ACI 318-19 §17.10 se activan en la página *Sismo*.
Normas: ACI 318-19 Capítulo 17, AISC 360-22, Manual AISC 16.ª ed. (Parte 10) y
AWS D1.1 para los pernos de cabeza. Los esquemas de este tema son dibujos propios.

## Configuraciones

| Dato | Opciones |
|---|---|
| Elemento | Muro, o columna rectangular con sus dos bordes laterales |
| Placa simple | Convencional (una línea de pernos, a ≤ 3½ in) o extendida (una o dos líneas más lejos) |

La placa **convencional** es la mejor opción para esta conexión: el momento que llega a los pernos
de cabeza es proporcional a la distancia a, y el concreto suele gobernar. La extendida sirve
cuando la viga no puede acercarse, pero necesita pernos más largos o refuerzo de anclaje.

## Cómo viaja la fuerza

![Cómo viaja la fuerza](img/es/pe_fuerzas.png)

La viga entrega su reacción **V** en los pernos de la placa simple, a una distancia **a** de la
cara del concreto, y su carga axial **P**. A la placa embebida llegan entonces el corte V, el
momento **M = V·a** y la axial. En la placa extendida con dos líneas, a se mide al centro del
grupo.

- **Corte**: se reparte por igual entre los pernos de cabeza. Si la placa simple no está en su
  centro, se suma la torsión V·x.
- **Tracción**: la placa gira como un cuerpo rígido. Los pernos solo trabajan a tracción y el
  concreto solo a compresión. El concreto comprimido se cuenta en el contorno de la placa simple
  más una franja a su alrededor (*Franja que apoya en el concreto*; vacío: dos espesores de la
  placa embebida), porque una placa delgada se dobla y no apoya en todo su alto.

No se cuenta la fricción entre la placa y el concreto. La franja de apoyo es una interpretación
del programa: una franja más ancha baja la tracción calculada de los pernos.

## Placa simple

Sus datos y verificaciones son los del corte simple (tema *Corte simple con placa*): grupo de pernos,
aplastamiento y desgarramiento, corte y bloque de cortante de la placa, soldadura de al menos
5t<sub>p</sub>/8, regla de la tabla 10-9 del Manual y, en la extendida, flexión y pandeo. El
espesor del apoyo que recibe la soldadura es el de la placa embebida.

La **distancia a** es el dato que más influye en los pernos de cabeza: redúzcala todo lo que
permita el montaje.

## Placa embebida

Se dan su ancho, alto, espesor y acero, y la posición de la placa simple respecto a su centro,
vista desde la viga. El programa verifica:

- **Flexión por los pernos en tracción**: cada perno tira de la placa con una palanca hasta la
  placa simple; el ancho que trabaja crece a 45° y se limita con los pernos vecinos y el borde
  (AISC 360-22 §F11).
- **Flexión por la compresión del concreto**, como un voladizo de la franja que apoya.
- **Aplastamiento del concreto** (ACI 318-19 §22.8.3).
- **Que la soldadura de la placa simple quepa**, aun con la tolerancia de colocación.

Una placa gruesa reparte mejor la fuerza y evita la palanca de los pernos, que este cálculo no
incluye.

## Pernos de cabeza

Son los de AWS D1.1, tipo B: F<sub>u</sub> = 65 ksi y F<sub>y</sub> = 51 ksi si no se da otro
valor. Diámetros estándar: 3/8, 1/2, 5/8, 3/4, 7/8 y 1 in. El **largo nominal** es el del
catálogo, antes de soldar; el programa descuenta lo que se funde al soldar (1/8 a 1/4 in).

La **profundidad efectiva** h<sub>ef</sub> va de la cara del concreto a la cara de apoyo de la
cabeza e incluye el espesor de la placa, mientras la placa quede dentro del cono de rotura.

A diferencia de un anclaje roscado, el perno soldado a la placa no pierde resistencia por la
rosca y su corte no lleva el factor 0.6 (§17.7.1.2). La separación mínima es de 4 diámetros
(Tabla 17.9.2(a)) y el diámetro no debe pasar de 2.5 veces el espesor de la placa.

## Muro o columna

El **espesor** es el del concreto en la dirección de los pernos. Los **bordes** se miden desde el
centro de la placa embebida; un borde vacío está lejos y no limita la resistencia. En una columna,
los bordes laterales salen de su ancho y de la posición de la placa.

Otros datos: f'c, recubrimiento, tipo de concreto (λ), concreto fisurado, refuerzo suplementario
y refuerzo de borde. El programa verifica también el recubrimiento detrás de la cabeza y hacia
los bordes.

## Roturas del concreto a tracción

![Roturas del concreto a tracción](img/es/pe_traccion.png)

| Estado límite | Referencia |
|---|---|
| Acero del perno a tracción | §17.6.1 |
| Cono de concreto del grupo en tracción, con su excentricidad en las dos direcciones | §17.6.2 |
| Extracción de un perno | §17.6.3 |
| Descascaramiento lateral, cuando h<sub>ef</sub> es más de 2.5 veces la distancia al borde | §17.6.4 |

El **cono de concreto** es el que suele gobernar. Crece con h<sub>ef</sub><sup>1.5</sup> y con la
separación de los pernos. El concreto se toma **fisurado** salvo que el análisis muestre que no
se fisura en servicio. El **refuerzo suplementario** amarra el cono y sube φ de 0.70 a 0.75.

## Roturas del concreto a corte

![Roturas del concreto a corte](img/es/pe_corte.png)

| Estado límite | Cuándo |
|---|---|
| Acero de los pernos a corte | Siempre; si las filas cercanas al borde se rompen antes con su parte del corte, solo cuenta la fila más lejana |
| Rotura **hacia el borde** al que empuja el corte | Con borde inferior (o superior si V es hacia arriba) |
| Rotura **paralela a los bordes laterales** | Siempre en columnas; en muros con borde lateral |
| Rotura **por la torsión** del grupo | Placa simple fuera del centro, cerca de un borde lateral |
| **Palanca trasera** (*pryout*) | Siempre |

En pernos soldados a una misma placa, la rotura hacia el borde se mide desde la **fila más
lejana** (§17.7.2). El **refuerzo de borde** multiplica la resistencia por 1.2 con una barra No. 4
o mayor, o por 1.4 si además lleva estribos a no más de 4 in.

La **interacción** de tracción y corte (§17.8) suma los dos ratios mayores, con límite 1.2 cuando
los dos pasan de 0.2.

## Tolerancia de colocación

![Tolerancia de colocación](img/es/pe_tolerancia.png)

La placa se fija a la formaleta y puede moverse al colar; la viga queda en su línea. El programa
repite todas las verificaciones con la placa en las **cuatro esquinas** de la tolerancia y se
queda con el peor resultado de cada una. El valor habitual es ±1 in en las dos direcciones. Con
tolerancia 0 se calcula solo la posición de diseño.

Si la placa quedó más lejos que la tolerancia, ponga la posición medida (*Placa simple: a la
derecha / arriba del centro*) con tolerancia 0 y vuelva a resolver.

## Refuerzo de anclaje

Cuando el concreto no alcanza, se pueden dar barras que cosen la rotura (§17.5.2.1):

- **Tracción**: barras junto a los pernos, a no más de 0.5 h<sub>ef</sub>, ancladas a los dos
  lados de la superficie de rotura. Reemplazan el cono de concreto.
- **Corte**: horquillas alrededor de los pernos más lejanos, paralelas al corte. Reemplazan la
  rotura **hacia el borde**, no la paralela a los bordes laterales.

En los dos casos φ = 0.75 y se verifica el desarrollo de las barras. El largo recto se mide más
allá de la superficie de rotura.

## Flexión del muro o la columna

El momento de la conexión, V (a + h/2), entra en el muro o la columna y se reparte arriba y abajo
de la placa. Marque *Verificar la flexión del elemento* y dé sus barras verticales para
comprobarlo con la compatibilidad de deformaciones de ACI 318-19 §22. **α** es la parte que toma
el lado más cargado: 0.5 con igual rigidez, 1.0 en el caso más desfavorable. En un muro trabaja
una franja del ancho de la placa más un espesor a cada lado.

Es una revisión **local**: el momento de la conexión solo se suma a la carga axial dada, no a los
momentos del análisis global.

## Modelo CalculiX

![Modelo CalculiX](img/es/pe_modelo.png)

*Resolver* corre un modelo por cada combinación marcada en Cargas y uno más para la curva
momento-giro. La viga, sus pernos y la placa simple son los del corte simple (tema *Corte simple
con placa*). El apoyo es la placa embebida sobre su concreto:

- **Placa embebida**: acero elastoplástico; toma su flexión y la palanca de los pernos.
- **Concreto**: elástico, sin fisuras. El muro o la columna sigue más allá del bloque modelado;
  una cara en un borde queda libre.
- **Contacto** sin fricción entre la espalda de la placa y el concreto. Los cantos de la placa no
  empujan el concreto.
- **Pernos de cabeza**: a lo largo, la rigidez E·A/L del fuste con su fluencia y su resistencia; a
  través, la ley carga-deslizamiento de Ollgaard, Slutter y Fisher (1971).

Un modelo elástico no puede romper el concreto. Por eso las roturas se verifican con **ACI
318-19 y las fuerzas que el modelo da a cada perno**; son las verificaciones «con demandas del
FEM» del reporte. También se verifican las deformaciones plásticas del acero, el aplastamiento
bajo la placa, la soldadura y los pernos de la placa simple.

La placa se modela en la esquina de la tolerancia que más exige a los pernos de cabeza. El FEM
suele dar más tracción que el cálculo analítico por dos razones: el corte pasa a los pernos en la
**espalda** de la placa, lo que agrega V·t al momento, y una placa delgada concentra la fuerza en
los pernos cercanos a la placa simple.

Las combinaciones con reacción **hacia arriba** solo tienen verificación analítica.

## Giro y curva momento-giro

La conexión debe dejar girar el extremo de la viga. El **giro requerido** es el mayor entre el
objetivo (0.03 rad si no se da otro) y el giro elástico de la viga simplemente apoyada con la
reacción mayor, más la deriva de piso si se marca.

Para la **curva**, la viga se carga hasta su reacción mayor y luego se hace girar su extremo con
esa carga. El giro disponible es el primero de estos: la rotura de un perno de la placa simple, el
momento en que los pernos de cabeza o el concreto llegan a su **resistencia nominal** de ACI 318
(φ = 1), y el contacto del ala inferior con el concreto.

El concreto elástico no gira por fisuras. Cerca de la rotura la curva es más rígida que un ensayo,
así que el giro disponible queda del lado seguro.

## Diseño sísmico

En una estructura de categoría de diseño sísmico **C a F**, active la página *Sismo*. Hace falta
un caso de carga de tipo **E**. El programa aplica ACI 318-19 §17.10:

- **Umbral del 20 %** (§17.10.5.1 y §17.10.6.1). En cada combinación revisa qué parte de la
  tracción y del corte de los pernos viene del sismo. Si no pasa del 20 %, valen las reglas
  normales y el sismo sin amplificar. La parte de la tracción es la mayor entre la que el sismo
  agrega y la que da solo (interpretación del programa).
- **Concreto a tracción por 0.75** (§17.10.5.4) cuando el sismo pasa del umbral: cono, extracción y
  desprendimiento lateral. El acero, el corte y el refuerzo de anclaje no se reducen.

Falta decidir cómo se protegen los anclajes de una rotura frágil:

| Opción | Tracción | Corte | Qué necesita |
|---|---|---|---|
| Ω0 | Combinaciones con Ω0 | Combinaciones con Ω0 | Ω0 en Cargas |
| Pernos dúctiles | Sismo sin amplificar | Combinaciones con Ω0 | Ω0 en Cargas |
| Fluencia de la placa simple | Fuerzas con que fluye la placa | Las mismas | R_y |
| Máximo que entrega la viga | Reacción dada | La misma | Reacción máxima |

**Pernos dúctiles.** El perno más cargado debe llegar a 1.2 veces la resistencia nominal de su
acero antes de que el concreto llegue a la suya. Además, necesita 8 diámetros para estirarse entre
la placa y la cabeza. El vástago debe quedar sin adherencia en ese largo; el programa no lo revisa.
Esta opción no existe para el corte.

**Fluencia de la placa simple.** El programa toma la menor carga con que la placa fluye en flexión,
corte o tracción, con 1.1 R_y F_y, y diseña los pernos y el concreto para ella. Aparece como una
combinación más, con el nombre *fluencia*. La placa simple se verifica con el sismo sin amplificar.

En el **modelo CalculiX** se usan las mismas reglas con las fuerzas de cada perno. La combinación de
*fluencia* no se resuelve: las fuerzas de los pernos se amplían en proporción.

El Capítulo 17 no cubre anclajes en zonas de **articulación plástica** (§17.10.2).

## Cargas y reporte

En la pestaña Cargas, **V** es la reacción vertical de la viga, positiva hacia abajo, y **P** su
carga axial, **positiva en compresión**: un valor negativo tira de la placa. El momento V·a lo
agrega el programa. Las combinaciones son **LRFD**, porque ACI 318 es un código de resistencia.

El reporte (HTML, PDF y Word) da los datos, la disposición, las cargas y, en cada combinación, la
tracción y el corte de cada perno de cabeza con la placa en su lugar, las verificaciones con su
traza, un resumen, recomendaciones para lo que no cumple y los requisitos de instalación.

## Validación

El motor se comparó con cuatro ejemplos de ACI 349.2R-07, con los ejemplos 10 y 12 de
ACI 355.3R-11 (placa con ocho pernos y corte excéntrico: interacción de 1.16 contra 1.12; placa con
seis pernos bajo sismo: las mismas resistencias, y el acero gobierna) y con seis ensayos de
la Universidad de Alberta (Smithaniuk, 2022) de placas embebidas con placa simple o ángulos cerca
de un borde: resistieron entre 1.5 y 1.7 veces la resistencia nominal calculada, con la rotura
prevista.

El modelo CalculiX del ensayo con placa simple da una resistencia nominal de 138 kN; los ensayos
llegaron a entre 254 y 287 kN (1.8 a 2.1 veces). Su giro de placa a 150 kN es de 0.0014 rad,
en el lado rígido de los medidos, que incluyen fisuras y el giro del bloque. El detalle está en la documentación técnica de OpenConex (*Validación*).
