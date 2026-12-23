# Nudos de armadura HSS

Una armadura de tubos se arma casi siempre soldando las **diagonales** y los montantes
directamente a un **cordón** continuo, sin placas. La fuerza de cada diagonal entra entonces por
una pared delgada, y es esa pared, no la soldadura ni la barra, la que suele limitar el nudo.

En el diálogo Agregar conexión los cuatro tipos están en la familia *Nudos de armadura*. El
apoyo de una armadura en una columna es otro tema (*Apoyo de armadura en columna*).

El cálculo es **analítico**, con el motor de OpenConex
(`openconex.connections.truss.hss_joint`), que OpenFEMConex llama con los datos del proyecto
(módulo `openfemconex.hss_joint_project`). Esta conexión todavía no tiene modelo CalculiX.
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
aplicación, las cargas y, en cada combinación, el reparto entre K, Y y X, las fuerzas del cordón a
cada lado y las verificaciones con su traza; al final, el resumen, las recomendaciones y los
requisitos de fabricación.

No se verifican el pandeo de las barras, la fatiga ni los requisitos sísmicos de AISC 341.
Tampoco están los nudos KT, los nudos fuera del plano ni las placas de refuerzo del cordón.

## Validación

El motor se comparó con los ejemplos 9.1 a 9.5 y 10.1 a 10.4 de la Guía de Diseño 24 (nudos Y, N,
X y K, redondos y rectangulares, con separación, con traslape y con momento) y con sus ejemplos
3.4 y 3.5 de soldadura. La diferencia es de 1 % o menos, por el redondeo de la guía. El detalle
está en la documentación técnica de OpenConex (*Validación*).
