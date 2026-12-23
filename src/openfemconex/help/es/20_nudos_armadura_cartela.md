# Nudos de armadura con cartela

En muchas armaduras las diagonales y los montantes no se sueldan directamente al cordón: llegan a
una **cartela**, una placa en el plano de la armadura, y la cartela se une a un **cordón** que pasa
continuo. La cartela recoge las fuerzas de las barras, las equilibra entre sí y entrega al cordón
solo lo que sobra.

En el diálogo Agregar conexión los tres tipos (cordón de dos ángulos, de perfil T y de tubo HSS)
están en la familia *Nudos de armadura*. Los tubos soldados sin cartela son otro tema (*Nudos de
armadura HSS*), igual que el apoyo de la armadura (*Apoyo de armadura en columna*).

El cálculo es analítico, con el motor de OpenConex
(`openconex.connections.truss.gusset_joint`), que OpenFEMConex llama con los datos del proyecto
(módulo `openfemconex.gusset_joint_project`). Este tipo todavía no tiene modelo de CalculiX.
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

## Cargas y reporte

![Signos de las fuerzas](img/es/gj_signos.png)

Cada caso de carga lleva, del análisis de la armadura:

- **P izquierda**, **P montante** y **P derecha**: fuerza de cada barra, tracción positiva.
- **N0**, **M0** y **V0**: fuerza axial, momento y cortante del cordón **a la izquierda** del nudo.
  M0 es positivo si comprime el lado de la cartela, y V0, si va hacia ella. El lado derecho sale
  del equilibrio. Sin V0 en ningún caso, la fuerza perpendicular se reparte por mitades.
- **F0** y **H0**: carga aplicada en el nudo (una correa, un colgante), perpendicular al cordón y a
  lo largo de él.

Las combinaciones de ASCE 7 se generan de los tipos de carga, en LRFD o ASD, y se pueden agregar
otras. El reporte (HTML, PDF y Word) da los datos con la geometría que resulta, las cargas, la
disposición de pernos y soldaduras y, en cada combinación, las fuerzas del nudo y las
verificaciones con su traza; al final, el resumen, las recomendaciones y los requisitos de
fabricación y montaje.

No se verifican el pandeo de las barras, la fatiga ni los requisitos sísmicos de AISC 341. Tampoco
están el cordón empalmado en el nudo, los nudos de cumbrera y de apoyo ni dos cartelas en paralelo.

## Validación

No se encontró un nudo de este tipo resuelto por completo con AISC 360-22, así que el motor se
comprobó **por partes**: con el ejemplo 5.9 de la Guía de Diseño 29 (fuerzas en el borde y entre las
barras, y borde libre), con los ejemplos 7.2 y 8.1 de la Guía de Diseño 24 (HSS ranurado y placa
longitudinal en la cara de un HSS) y con cálculos a mano para lo demás. La diferencia con los
ejemplos es de 1 % o menos (1.5 % en una fuerza). El detalle está en la documentación técnica de
OpenConex (*Validación*).

No hay valor publicado con el que comparar el momento sobre la cara del cordón HSS, su suma con la
fuerza ni el plano parcial de corte con los factores de AISC.
