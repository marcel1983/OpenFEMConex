# Nudos de armadura HSS

Una armadura de tubos se arma casi siempre soldando las **diagonales** y los montantes
directamente a un **cordón** continuo, sin placas. La fuerza de cada diagonal entra entonces por
una pared delgada, y es esa pared, no la soldadura ni la barra, la que suele limitar el nudo.

En el diálogo Agregar conexión los cuatro tipos están en la familia *Nudos de armadura*. El
apoyo de una armadura en una columna es otro tema (*Apoyo de armadura en columna*).

El cálculo es analítico, con el motor de OpenConex
(`openconex.connections.truss.hss_joint`), que OpenFEMConex llama con los datos del proyecto
(módulo `openfemconex.hss_joint_project`), y también con un **modelo de
CalculiX** (módulo `openfemconex.hj_fem`). Rige el mayor de los dos y el nudo cumple solo si
cumplen ambos.
Normas: AISC 360-22 (Capítulos H, J y K) y Guía de Diseño 24 de AISC, 2.ª ed. Los esquemas de
este tema son dibujos propios.

## Configuraciones

![Configuraciones](img/es/hj_configuraciones.png)

| Tipo | Diagonales |
|---|---|
| T o Y | Una sola. Es una T si llega a 90° y una Y si llega inclinada |
| X | Dos, en caras opuestas del cordón. La 1 es la de arriba |
| K con separación | Dos en la misma cara, sin tocarse. Es una N si una de ellas llega a 90° |
| K con traslape | Dos en la misma cara, una soldada en parte sobre la otra |

En un nudo K la diagonal 1 es la de la izquierda y la 2 la de la derecha. Si el nudo real tiene
las diagonales debajo del cordón, gírelo: lo que importa es cuál cara las recibe.

El **ángulo θ** es el que forman los ejes de la diagonal y del cordón, de 15° a 90°. Por debajo
de 30° el programa calcula el nudo y avisa: la soldadura del talón es difícil y hay que
confirmarla con el taller.

En los nudos T, Y y X, el dato *La diagonal 1 se inclina hacia* dice hacia qué lado se va al
alejarse del cordón. Cambia qué lado del cordón toma la componente horizontal.

## Tubos y materiales

- **Cordón rectangular**: recibe diagonales rectangulares o redondas.
- **Cordón redondo**: solo recibe diagonales redondas.
- Los tubos son HSS o PIPE del catálogo AISC, con su **espesor de diseño** (0.93 del nominal en
  A500). Sin acero elegido se toma A500 Gr. C.
- En un tubo rectangular el lado mayor va en el plano de la armadura, salvo que se marque *Lado
  mayor fuera del plano*.

La diagonal 2 repite el tubo, el acero y la soldadura de la 1 mientras esté marcada *Igual a la
diagonal 1*; el ángulo siempre es propio. Al quitar la marca se copian sus datos.

Una diagonal redonda en un cordón rectangular se calcula como una cuadrada de lado igual a su
diámetro, con π/4 de su resistencia.

Dos razones gobiernan casi todo y se ven en cada página de datos:

- **β**, ancho de la diagonal entre ancho del cordón. Con β pequeño la cara del cordón se dobla
  con facilidad; cerca de 1 la fuerza baja directo por las paredes laterales.
- **γ**, medio ancho del cordón entre su espesor. Un cordón de pared delgada (γ grande) es menos
  resistente.

## Separación, traslape y excentricidad

![Geometría del nudo](img/es/hj_geometria.png)

En los nudos K y N la posición de las diagonales se da de una de estas maneras y el programa
calcula la otra:

- **Por la separación g** entre las puntas de las diagonales, sobre la cara del cordón, o por el
  **traslape O<sub>v</sub>**, la parte de la huella de la diagonal de encima que cae sobre la
  otra.
- **Por la excentricidad e**, del eje del cordón al punto donde se cruzan los ejes de las
  diagonales. Es positiva si el cruce queda más lejos de ellas que el eje.

Con e = 0 los tres ejes se cruzan en un punto, pero la separación que resulta puede ser muy
chica para soldar o muy grande para que el nudo trabaje como K.

La excentricidad deja en el cordón un momento igual a e por la diferencia de fuerza axial entre
sus dos lados. El programa lo suma, mitad a cada lado, al verificar la sección del cordón. Si el
modelo de la armadura ya tiene la excentricidad, marque *El momento por e ya está en M0* para no
contarlo dos veces.

En el traslape, la diagonal **que va encima** es la que se suelda sobre la otra. Debe ser la más
angosta y de pared más delgada.

## Reparto entre K, Y y X

![Reparto entre K, Y y X](img/es/hj_reparto.png)

El tipo de un nudo no depende solo de su forma, sino de **cómo se equilibra** la componente de
cada fuerza perpendicular al cordón (§K3). El programa lo decide en cada combinación:

- La parte que se equilibra con la otra diagonal en la misma cara trabaja **como K**.
- La parte que pasa a una fuerza en la cara opuesta (otra diagonal, una correa o un colgante)
  trabaja **como X**.
- El resto lo toma el corte del cordón y trabaja **como Y**.

Si las dos componentes de un nudo K difieren en 20 % o menos, todo cuenta como K. Si no, cada
parte se compara con su propia resistencia y las utilizaciones **se suman**. Una K con las
diagonales tan separadas que la cara no las puede equilibrar se calcula como dos nudos Y.

El reporte da estos porcentajes en cada combinación.

## Estados límite

![Estados límite](img/es/hj_estados.png)

| Verificación | Cuándo rige | Referencia |
|---|---|---|
| Plastificación de la cara del cordón | Casi siempre, con β bajo o medio | Tablas K3.1 y K3.2; Guía 24 |
| Punzonado del cordón | Diagonales casi tan anchas como el cordón, o tubos redondos | Tablas K3.1 y K3.2; Guía 24 |
| Paredes laterales: fluencia, aplastamiento y pandeo | T, Y y X con β mayor de 0.85 | §J10; Guía 24 |
| Fluencia local de la diagonal | Diagonal de pared delgada; siempre en los traslapes | Tabla K3.2; Guía 24 |
| Corte del cordón | Entre las diagonales de una K con separación o de una X | §G4, §G5; Guía 24 |
| Momentos en la diagonal y distorsión del cordón | T, Y y X con momento | §K4; Guía 24 |
| Utilización total de la diagonal | Suma de K, Y, X y momentos | §K3 y §K4 |
| Sección del cordón a cada lado | Cordón muy cargado o nudo excéntrico | §H1, §H3 |

La fuerza axial y el momento que el cordón ya lleva reducen la resistencia de su cara con el
factor **Q<sub>f</sub>**: un nudo que cumple sin carga en el cordón puede no cumplir con ella.

AISC 360-22 deja la carga axial de los nudos T, Y y X de cordón rectangular al Capítulo J; el
programa usa las fórmulas de la Guía de Diseño 24. En los nudos K las diagonales solo llevan
fuerza axial.

**Qué cambiar si no cumple.** El espesor del cordón es lo más eficaz: la resistencia de su cara
crece casi con el cuadrado. Luego, unas diagonales más anchas y de pared más delgada. Cuando el
nudo no cumple, el reporte busca en el catálogo el cordón más delgado del mismo tamaño y las
diagonales más angostas del mismo espesor con que cumplen todas las combinaciones.

## Límites de aplicación

Las resistencias salen de ensayos y solo valen dentro de unos límites de proporción. **Fuera de
ellos el nudo no cumple**, aunque su utilización sea baja, y el programa lo marca como error.

| Límite | Valores |
|---|---|
| Esbeltez del cordón | B/t y H/t hasta 35 (B/t hasta 30 con traslape); D/t hasta 50 (40 como X) |
| Esbeltez de la diagonal | Hasta 35 si es rectangular y 50 si es redonda; menos en compresión |
| Ancho de la diagonal | Al menos 0.25 del cordón rectangular o 0.2 del redondo; más en nudos K con separación |
| Lados del tubo | El mayor, hasta el doble del menor |
| Acero | F<sub>y</sub> hasta 52 ksi y F<sub>y</sub>/F<sub>u</sub> hasta 0.8 (A500 Gr. C se acepta) |
| Excentricidad de una K | e/H entre −0.55 y 0.25 |
| Separación | Al menos la suma de los espesores de las diagonales y de 0.5 a 1.5 veces B(1 − β) |
| Traslape | De 25 a 100 % |

Algunos dependen de la combinación, porque cuentan qué diagonal está en compresión o si el nudo
trabaja como K. El reporte da el caso más desfavorable de cada uno.

Si el cordón **termina cerca del nudo**, dé la distancia de las diagonales a su extremo libre: por
debajo de un mínimo la cara no desarrolla su resistencia y hay que cerrar el tubo con una placa
de tapa.

## Soldadura

La fuerza no se reparte por igual en el contorno de la diagonal, porque la cara del cordón es
más rígida junto a sus esquinas. Hay tres métodos:

- **Largo efectivo de §K5**: el filete se dimensiona para la fuerza, pero solo cuenta la parte
  del contorno que trabaja. Es el que viene elegido.
- **Desarrollar la pared**: la garganta resiste lo que fluye la pared de la diagonal, sin mirar
  la fuerza. Es el único camino con filete para los nudos K de tubos redondos y para diagonales
  redondas en un cordón rectangular, donde §K5 no da un largo efectivo.
- **Penetración completa (CJP)**: sin verificación de la soldadura.

La **garganta** se toma como 0.707 del tamaño del filete, que vale para caras a 90°. En el talón y
la punta de una diagonal inclinada las caras forman otro ángulo: dé la garganta efectiva que
resulta. También se verifica el tamaño mínimo de la Tabla J2.4.

## Modelo de CalculiX

Al pulsar *Resolver*, todos los nudos se resuelven también con
elementos sólidos, en las combinaciones marcadas en *Cargas*. El modelo tiene un tramo del cordón, el extremo de cada
diagonal con su filete, las esquinas redondeadas de los tubos, acero que fluye y grandes
desplazamientos. Las paredes laterales de un cordón rectangular parten con una pequeña
combadura, como las de los tubos reales.

![Indentación de la cara del cordón](img/es/hj_indentacion.png)

El modelo se verifica con cuatro criterios:

- **Indentación**: cuánto se hunde o se levanta el pie de la diagonal respecto al centro de las
  paredes laterales del cordón. Debe ser menor que **3 % del ancho del cordón**. Este límite es del
  IIW y de CIDECT, y es el que define la resistencia de muchos ensayos. AISC 360-22 pide considerar
  la deformación del nudo, pero no da un valor.
- **Deformación plástica** del cordón y de cada diagonal: hasta 5 %, el límite que se elige en
  *Ajustes*.
- **Soldadura**: la fuerza que la pared de la diagonal pasa a cada parte del filete. Se promedia
  en el cuarto del contorno más cargado, una esquina con la mitad de sus dos lados, porque el
  filete reparte los picos más cortos antes de romperse.
- **Carga completa**: si el modelo no llega al 100 % de la carga, el nudo no cumple.

La cara de un cordón delgado se deforma mucho antes de romperse. Por eso el nudo puede no
cumplir por indentación aunque el acero esté lejos de su límite.

En un nudo **K o N con separación** las dos diagonales tiran y empujan de la misma cara. Los ejes
se cruzan en la excentricidad del nudo, así que su momento está en el modelo: si M0 no lo incluye,
cada lado del cordón toma la mitad. Cuando los dos filetes no caben en la separación, el modelo los
hace más chicos; la verificación de la soldadura usa la garganta real.

En un nudo **K o N con traslape** la diagonal que va encima termina en la otra y en el cordón, y queda
unida a los dos en todo su contorno. La de abajo está soldada al cordón también en la parte tapada:
esa soldadura debe hacerse antes de montar la segunda. Si las dos tienen el mismo ancho no hay lugar
para el filete a los lados del traslape, y ahí el modelo las une solo por la pared. La indentación se
mide en el pie que apoya en el cordón; si menos de la cuarta parte del pie de la diagonal de encima
llega a él, cuenta solo la otra. Muchas veces el límite no es la cara del cordón sino la
deformación plástica de las diagonales.

En una combinación ASD el modelo lleva las cargas por 1.5, porque su respuesta no es lineal y los
límites son de resistencia.

El modelo no cambia los límites de aplicación: un nudo fuera de ellos no cumple aunque el
modelo resista. No incluye tensiones residuales, defectos ni la rotura del acero o de la
soldadura.

## Curvas del nudo

Con *Curvas del nudo con CalculiX* marcado en Identificación, *Resolver* agrega estas curvas de
los mismos nudos, cada una con un modelo más:

- **Fuerza-indentación**, en compresión, en tracción o las dos, según el signo de N1 en las
  combinaciones.
- **Momento-giro**, en el plano y fuera de él, en los nudos en que la norma da resistencia a
  momento.

La diagonal trabaja sola, con el cordón sujeto en sus dos extremos. En un nudo K se empuja o se
tira de la diagonal 1 con el extremo de la 2 sujeto: las dos fuerzas se equilibran en la cara del
cordón, un extremo del cordón queda libre y cuenta la mayor indentación de las dos. Se marcan la indentación de
1 % (servicio), la de 3 % (límite) y la deformación plástica de 5 %, y se compara con la
resistencia de diseño analítica. Las curvas no llevan factores de resistencia: describen el
comportamiento, no la resistencia de diseño.

La **rigidez inicial** de la curva momento-giro sirve para poner un resorte en el modelo de la
armadura. El reporte da también desde qué largo de diagonal el nudo se comporta como rígido y
hasta cuál como simple.

## Cargas y reporte

![Signos de las fuerzas](img/es/hj_signos.png)

Cada caso de carga lleva, del análisis de la armadura:

- **N1** y **N2**: fuerza de cada diagonal, tracción positiva.
- **M1** y **M2**, en el plano y fuera de él, en la cara del cordón: solo en nudos T, Y y X, y no
  con diagonales redondas en un cordón rectangular. Con momento fuera del plano la diagonal debe
  llegar a 90°.
- **N0**, **M0** y **V0**: fuerza axial, momento y corte del cordón **a la izquierda** del nudo.
  M0 es positivo si comprime la cara de la diagonal 1. El lado derecho sale del equilibrio. Sin
  V0 en ningún caso, la fuerza perpendicular se reparte por mitades a cada lado.
- **F0**: fuerza de una correa o un colgante en la cara sin diagonales, positiva si tira de ella.

Las combinaciones de ASCE 7 se generan de los tipos de carga, en LRFD o ASD, y se pueden agregar
otras. El reporte (HTML, PDF y Word) da los datos con la geometría que resulta, los límites de
aplicación, las cargas y, en cada combinación, los resultados del modelo CalculiX, el reparto entre K, Y y X, las fuerzas del cordón a
cada lado y las verificaciones con su traza; al final, las curvas, el resumen, las recomendaciones y los
requisitos de fabricación.

No se verifican el pandeo de las barras, la fatiga ni los requisitos sísmicos de AISC 341.
Tampoco están los nudos KT, los nudos fuera del plano ni las placas de refuerzo del cordón.

## Validación

El motor se comparó con los ejemplos 9.1 a 9.5 y 10.1 a 10.4 de la Guía de Diseño 24 (nudos Y, N,
X y K, redondos y rectangulares, con separación, con traslape y con momento) y con sus ejemplos
3.4 y 3.5 de soldadura. La diferencia es de 1 % o menos, por el redondeo de la guía. El detalle
está en la documentación técnica de OpenConex (*Validación*).

El **modelo de CalculiX** se comparó con 13 ensayos publicados de nudos T y X en compresión, con las
medidas y los aceros medidos de cada uno. La carga es la mayor hasta una indentación de 3 % del
ancho del cordón. β es el ancho de la diagonal entre el del cordón, y la última columna es la
resistencia de diseño (LRFD) de la norma, también con los aceros medidos.

| Nudo (mm) | β | Ensayo (kN) | Modelo (kN) | Modelo / ensayo | Diseño AISC (kN) |
|---|---|---|---|---|---|
| T, cordón 200x200x8, diagonal 150x150x5 [1] | 0.75 | 446 | 479 | 1.07 | 384 |
| T, cordón 100x100x8, diagonal 60x60x6 [1] | 0.60 | 279 | 313 | 1.12 | 222 |
| T, cordón 200x200x6, diagonal 100x100x8 [2] | 0.50 | 171 | 130 | 0.76 | 115 |
| T, cordón 400x400x16, diagonal 200x200x12.5 [2] | 0.50 | 1075 | 910 | 0.85 | 845 |
| X, cordón 150x150x6, diagonales 125x125x4 [2] | 0.83 | 356 | 352 | 0.99 | 298 |
| X a 60°, cordón 250x250x6, diagonales 150x150x6 [2] | 0.60 | 181 | 181 | 1.00 | 185 |
| X a 44°, cordón 100x200x5, diagonales 100x150x5 [2] | 0.75 | 226 | 264 | 1.17 | 205 |
| X, cordón 350x350x8, diagonales 300x300x8 [2] | 0.86 | 848 | 860 | 1.01 | 617 |
| X, cordón 250x150x5, diagonales 125x125x5 [2] | 0.84 | 251 | 315 | 1.25 | 214 |
| X, cordón 250x150x5, diagonales 150x150x5 [2] | 1.00 | 413 | 557 | 1.35 | 214 |
| X, cordón 400x300x8, diagonales 300x300x8 [2] | 1.00 | 1291 | 1571 | 1.22 | 545 |
| T redondo, cordón 252x10, diagonal 152x6 [3] | 0.61 | 544 | 602 | 1.11 | 472 |
| T redondo, cordón 252x10, diagonal 201x6 [3] | 0.80 | 679 | 752 | 1.11 | 709 |

[1] Jehlička y Wald (2023), PMC10746440. [2] Becque y Wilkinson (2017), acero C450, *J. Constr. Steel
Research*, White Rose 113178. [3] Chung y otros, Universidad Politécnica de Hong Kong, PolyU 97404.

El modelo da en promedio 1.08 veces el ensayo, con valores entre 0.76 y 1.35:

- Con diagonales angostas (β = 0.50) la cara del cordón sale más flexible que la del ensayo: el
  modelo queda del lado seguro.
- Con diagonales casi tan anchas como el cordón y **paredes laterales esbeltas** (los tres nudos X
  de cordón más alto que ancho) el modelo resiste de 22 a 35 % más que el ensayo, probablemente porque
  no tiene las tensiones residuales del tubo formado en frío. La combadura también cuenta: con la que se
  midió en el nudo de 250x150x5 y β = 1, de 2 a 3 mm, el modelo baja de 557 a 502 kN. Ahí gobiernan las verificaciones de la norma, que
  quedan por debajo de los tres ensayos. Por eso el nudo debe cumplir las dos cosas: el modelo y la norma.

Los **nudos K con separación** se compararon con 10 ensayos más. Las fuentes dan la carga máxima de
cada uno, que puede llegar con más de 3 % de indentación, así que la tabla da del modelo la carga
con 3 %, que es la que usa el programa, y la mayor que alcanzó.

| Nudo K (mm) | Ángulo | Separación (mm) | Máximo del ensayo (kN) | Modelo con 3 % (kN) | Modelo / ensayo | Máximo del modelo (kN) | Diseño AISC (kN) |
|---|---|---|---|---|---|---|---|
| Cordón 100x3.8, diagonales 40x4.0 [4] | 45° | 43 | 102 | 57 | 0.56 | 78 | 68 |
| Cordón 100x4.1, diagonales 60x4.2 [4] | 45° | 15 | 215 | 222 | 1.03 | 246 | 203 |
| Cordón 99.8x4.3, diagonales 59.7x4.4 [4] | 45° | 15 | 172 | 182 | 1.06 | 197 | 157 |
| Cordón 102x3.9, diagonales 64x3.3 [4] | 45° | 10 | 198 | 174 | 0.88 | 193 | 156 |
| Cordón 102x4.2, diagonales 64x4.0 [4] | 45° | 10 | 193 | 182 | 0.94 | 199 | 154 |
| Cordón 80.7x3.1, diagonales 38.1x3.1 [5] | 30° | 58 | 156 | 113 | 0.72 | 157 | 117 |
| Cordón 80.4x3.1, diagonales 38.1x3.1 [5] | 45° | 22 | 157 | 90 | 0.57 | 113 | 93 |
| Cordón 80.3x3.1, diagonales 51x3.0 [5] | 45° | 15 | 187 | 153 | 0.82 | 167 | 124 |
| Redondo, cordón 101.5x2.8, diagonales 48x2.9 [6] | 30° | 87 | 110 | 121 | 1.10 | 122 | 74 |
| Redondo, cordón 101x2.8, diagonales 72.3x2.9 [6] | 30° | 24 | 172 | 196 | 1.14 | 197 | 105 |

[4] Ensayos de la Universidad de Delft para el CIDECT, publicados en *Applied Sciences* 9(8), 1553
(2019). [5] Young y Rasmussen, y [6] Hasham y Rasmussen, Universidad de Sídney: tubos de acero
inoxidable, con su curva de material; la columna de diseño usa la fluencia convencional de 0.2 %.

Con 3 % el modelo da en promedio 0.88 veces el máximo del ensayo, entre 0.56 y 1.14, y
su mayor carga, 0.99 veces. Los valores bajos son de diagonales angostas (menos de la mitad del
cordón), que en los ensayos siguen ganando carga cuando la cara ya se hundió más de 3 %. En algunas
de ellas el modelo da menos que la resistencia de la norma, y entonces gobierna el modelo.

Los **nudos K con traslape** se compararon con los 4 ensayos de la misma serie de tubos redondos de
acero inoxidable [6] que tienen todas sus medidas. La diagonal de encima trabaja en tracción. No se
encontraron ensayos con datos completos de nudos traslapados rectangulares ni de acero al carbono.

| Nudo K traslapado, redondo (mm) | Ángulo | Traslape | Máximo del ensayo (kN) | Modelo hasta 3 % (kN) | Modelo / ensayo | Diseño AISC (kN) |
|---|---|---|---|---|---|---|
| Cordón 100.8x2.8, diagonales 72.8x3.0 [6] | 45° | 19 % | 176 | 196 | 1.11 | 132 |
| Cordón 101.3x2.9, diagonales 72.5x3.1 [6] | 60° | 33 % | 175 | 222 | 1.27 | 103 |
| Cordón 102x2.9, diagonales 101.8x2.8 [6] | 45° | 29 % | 235 | 256 | 1.09 | 176 |
| Cordón 101.8x2.9, diagonales 101.8x2.8 [6] | 60° | 49 % | 237 | 288 | 1.22 | 143 |

El modelo da en promedio 1.17 veces el máximo del ensayo, entre 1.09 y 1.27, así que por sí solo **queda del
lado inseguro**. La resistencia de diseño de la norma es menor que la de los cuatro ensayos y es la que
gobierna en ellos. Todos están fuera de algún límite de aplicación (acero inoxidable, traslape de
menos de 25 % o diagonales esbeltas).

Quedan fuera de la tabla dos nudos de acero al carbono con carga **cíclica** [7], con diagonales
redondas a 45° y cerca de 30 % de traslape: 232 kN con cordón redondo de 159x6 y 235 kN con uno
cuadrado de 200x8. Son mucho menos que la resistencia de diseño de la norma (378 y 317 kN) y cerca de
la mitad de lo que da el modelo (466 y 488 kN). La fuente no da el sentido de la excentricidad ni dice a qué
fuerza corresponde esa carga, así que no se pudo saber la causa. [7] *Applied Sciences* 9(7), 1456 (2019).

No se comparó con ensayos el modelo en tracción ni con momento, ni la fuerza de las soldaduras.
