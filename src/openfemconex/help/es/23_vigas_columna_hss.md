# Vigas a columna HSS

Conexiones a momento de una viga W a una **columna HSS cuadrada o rectangular**. La columna
tubular no tiene un alma detrás de la cara: la fuerza de las alas de la viga tiene que llegar
a las dos paredes laterales del tubo. Los cuatro detalles de este tema son cuatro maneras de
llevarla hasta allí.

Las verificaciones son las del motor de OpenConex (módulo
`openconex.connections.moment.hss_column`), que OpenFEMConex llama con los datos del proyecto
(módulo `openfemconex.hss_moment_project`). Normas: AISC 360-22 (Capítulos J y K), Manual de
AISC 16.ª ed. (Partes 8, 9 y 10) y Guía de Diseño 24 de AISC, 2.ª ed. (Capítulo 6). Los
esquemas son dibujos propios.

Las alas soldadas a la cara y el diafragma externo tienen además un **modelo de elementos
finitos** y su **curva momento-giro**, que se explican al final. **Las placas pasantes y las WT
todavía no los tienen**: su veredicto es solo analítico, y el reporte lo dice. Tampoco están el
diafragma interno, los requisitos sísmicos de AISC 341, las columnas redondas ni las rellenas de
concreto.

## Los cuatro detalles

![Los cuatro detalles](img/es/mh_detalles.png)

| Detalle | Cómo pasa la fuerza del ala | Cuándo conviene |
|---|---|---|
| Diafragma externo | Una placa rodea el tubo a la altura de cada ala. La fuerza va por sus dos franjas laterales. | Momentos altos sin cortar la columna. |
| Alas soldadas a la cara | El ala empuja o tira de la cara del tubo, que se dobla. | Momentos bajos, columna de pared gruesa, ala casi tan ancha como el tubo. |
| Placas pasantes | El tubo se corta y la placa lo atraviesa. | Momentos altos con vigas en las dos caras. |
| WT en cada ala | El ala de la WT se suelda a las dos esquinas del tubo y su alma se aperna a la viga. | Vigas en una cara, montaje apernado. |

En los cuatro, una placa simple en el alma toma el cortante. Al cambiar el detalle, el
programa muestra solo las páginas de datos que hacen falta.

**Fuerza del ala.** P<sub>f</sub> = M / d<sub>m</sub> + |P| / 2, con d<sub>m</sub> la
distancia entre los centros de las dos piezas que llevan la fuerza y P la axial de la viga.
Con vigas en las dos caras, cada lado se revisa con el mayor de los dos momentos y de los dos
cortantes.

## La columna HSS

Se elige del catálogo de AISC. El programa usa el **espesor de diseño** t (0.93 del nominal en
tubos A500) y llama B al ancho de la cara a la que llega la viga y H al fondo de la columna en
la dirección de la viga. En un tubo rectangular la viga llega a la cara angosta, salvo que se
marque la opción contraria.

Verificaciones de la columna, comunes a los detalles que cargan sus paredes:

- **Fluencia local de las paredes laterales** (AISC 360-22 §J10.2) y **aplastamiento**
  (§J10.3), con dos paredes. Con vigas en las dos caras se agrega el **pandeo** de las paredes
  (§J10.5).
- **Q<sub>f</sub>**, la reducción por los esfuerzos de la columna (Ec. K1-4 y K1-6). Por eso
  se piden P<sub>c</sub> y M<sub>c</sub>.
- **Zona de panel**: §J10.6 con el área de corte de §G4, A<sub>w</sub> = 2t(H − 3t), para la
  diferencia entre las fuerzas de las alas de las dos vigas menos el cortante de la columna.
  Ni AISC 360-22 ni la Guía de Diseño 24 dan una regla para el tubo: **es un criterio de este
  programa**.
- **Extremo de la columna.** Si el ala superior queda cerca del extremo libre, las paredes
  resisten la mitad (§K1.4). Escriba la distancia; vacía, la columna continúa.

La columna completa, con su esbeltez y sus momentos, se diseña aparte.

## Placa del alma

Placa simple soldada a la cara del tubo con un filete a cada lado y apernada al alma de la
viga en una línea vertical. Se revisan los pernos (corte, aplastamiento y desgarro), la placa
(fluencia, ruptura y bloque de corte), su soldadura y la ruptura de la pared en la soldadura.

La cara tiene que ser no esbelta, (B − 3t)/t ≤ 1.40 √(E/F<sub>y</sub>), y la placa con sus
filetes debe caber en la parte plana.

**La pared toma el momento del cortante.** En estas conexiones las alas toman el momento, así
que la placa del alma trabaja a cortante directo. Si marca la opción, la pared toma además
V·a, con a la distancia de la cara a los pernos, y se revisa su punzonado con la Ec. 10-10 del
Manual: M<sub>n</sub> = F<sub>u</sub> t l<sub>p</sub>² / 5.

## Alas soldadas a la cara

![Alas soldadas a la cara del tubo](img/es/mh_welded_directly.png)

Las alas se sueldan a la cara con penetración completa o con filetes en sus dos caras. La
cara es rígida junto a las paredes laterales y flexible en el centro. Con β = b<sub>f</sub>/B:

- **Fluencia desigual del ala** (Ec. K1-1): solo trabaja el ancho efectivo B<sub>e</sub>. El
  programa usa φ = 0.90 de §J4.1; la Guía de Diseño 24 usa 0.95.
- **Plastificación de la cara** (Guía de Diseño 24, §6.4), multiplicada por Q<sub>f</sub>.
- **Punzonado de la cara**, si el ala es más angosta que B − 2t.
- **Filetes del ala**, con el largo efectivo de §K5 (2 B<sub>e</sub>, no 2 b<sub>f</sub>).

**Es una conexión parcialmente restringida.** La rotación de la cara debe incluirse en el
análisis de la estructura: tome su rigidez de la curva momento-giro. Si el ala es más ancha que la cara, la conexión no cumple.

## Diafragma externo

![Diafragma externo y sus franjas](img/es/mh_external_diaphragm.png)

Dos placas rodean la columna, una por ala, sin cortarla. Se unen a la viga con pernos, con
filetes (traslapadas) o a tope con el ala. Hay dos métodos para la resistencia del diafragma:

- **Franjas laterales, AISC** (por defecto). Cada franja, de ancho w<sub>s</sub>, toma la mitad
  de la fuerza: fluencia y ruptura en tracción (§J4.1) y compresión (§J4.4), como en el §6.2 de
  la Guía de Diseño 24. La franja debe cumplir w<sub>s</sub>/t<sub>p</sub> ≤ 0.45
  √(E/F<sub>y</sub>).
- **Ecuación de CIDECT, que no es AISC**. Resistencia última de la Guía de Diseño 9 (Tabla 8.3)
  para un tubo **hueco**:
  P = 3.17 (t/b)<sup>2/3</sup> (t<sub>d</sub>/b)<sup>2/3</sup> ((t + h<sub>d</sub>)/b)<sup>1/3</sup>
  b² F<sub>u</sub>. CIDECT no da factor de resistencia: **φ = 0.75 y Ω = 2.00 los elige este
  programa**. En un tubo rectangular se usa el menor de B y H. Se revisa su rango: 17 ≤ b/t ≤
  67, 0.07 ≤ h<sub>d</sub>/b ≤ 0.4, 0.75 ≤ t<sub>d</sub>/t ≤ 2, ángulo de la transición de 30° o
  menos y (b/2 + h<sub>d</sub>)/t<sub>d</sub> ≤ 240/√F<sub>y</sub>. El coeficiente 3.74, que
  aparece en otros ejemplos, es para columnas **rellenas de concreto** y aquí no vale.

**Soldadura a la columna.** Los filetes de las dos paredes laterales toman la diferencia entre
las fuerzas de las alas de las dos vigas. Con una sola viga, toda la fuerza. Es un criterio de
este programa. Suelde el diafragma en todo el contorno aunque el cálculo cuente solo esos
filetes.

## Placas pasantes

![Placa pasante](img/es/mh_through_plate.png)

La columna se corta en cada ala y la placa pasa por el corte. La fuerza de una viga llega a la
otra por la placa, y solo la diferencia entra en la columna. Se revisa:

- **La placa**: fluencia y ruptura en tracción, bloque de corte y compresión hasta el primer
  perno, con el ancho de Whitmore.
- **La soldadura a la columna**, que une los dos tramos del tubo: carga axial más cortantes, y
  el mayor entre el momento de la columna y la mitad del momento que dejan las vigas, con el
  método elástico (Guía de Diseño 24, Ejemplo 6.4). El programa agrega la diferencia entre las
  fuerzas de las alas, repartida en el perímetro; **esa parte es un criterio propio**.
- **El espesor de la pared** junto a esa soldadura (Manual Ec. 9-6), en proporción a lo que la
  soldadura trabaja.

La placa debe sobresalir del tubo lo que mide el filete a cada lado.

## WT en cada ala

![WT soldada a las esquinas del tubo](img/es/mh_wt.png)

El ala de la WT va contra la cara del tubo y se suelda a sus dos esquinas con soldadura de
ranura acampanada. El largo de la WT debe llegar a las dos esquinas. Se revisa:

- **El alma de la WT**: fluencia, ruptura, bloque de corte y compresión.
- **Flexión del ala de la WT** entre las dos paredes (§J10.1) y **fluencia de su alma** junto a
  ellas (§J10.2), las dos con la mitad por estar en un extremo.
- **Ruptura de la pared** del tubo junto a la soldadura (§J4.1).
- **La soldadura de las esquinas** (§J2.4), con la garganta de la Tabla J2.2: 5/16 del radio,
  o 5/8 con GMAW y FCAW-G. El radio exterior se toma como 2t. Elija el proceso que usará el
  taller.

La holgura entre la viga y la columna debe ser mayor que el espesor del ala de la WT.

## Pernos del ala

Dos líneas de pernos en cada ala, con agujeros estándar y en aplastamiento. Se dan las filas,
la separación, el gramil y las distancias al extremo de la placa y al de la viga. Se revisan el
corte, el aplastamiento y el desgarro de los pernos; el bloque de corte del ala de la viga, y la
**ruptura por flexión de la viga** en sus agujeros (§F13.1).

La separación y las distancias al borde mínimas y máximas (§J3.3 a §J3.6) aparecen como
verificaciones: si una no se cumple, la conexión no cumple, aunque la resistencia alcance.

## Signos de las cargas

![Sentidos positivos](img/es/mh_signos.png)

Las cargas son de servicio y se dan en la cara de la columna. M y M2 **del mismo signo se
equilibran** en la columna, como con carga de gravedad; con signo contrario se suman, como con
viento o sismo. P<sub>c</sub> es positiva en compresión. V<sub>c</sub> positivo alivia la zona
de panel. V2 y M2 solo cuentan si se marca que hay vigas en las dos caras.

## Modelo de elementos finitos

*Resolver* calcula con CalculiX las combinaciones marcadas en Cargas, si el detalle es de alas
soldadas (con el ala no más ancha que la cara) o de diafragma externo.

**Qué tiene el modelo.** Un tramo de columna por encima y por debajo de la viga, con dos
elementos en el espesor de la pared, la viga o las dos vigas, los diafragmas y la placa del
alma. Los aceros son elastoplásticos y el cálculo sigue los grandes desplazamientos: el pandeo
local de las franjas, de las paredes o del ala aparece solo.

- **Penetración completa**: el ala comparte sus nudos con la cara del tubo. **Filetes del ala**:
  son cuñas con sus catetos reales.
- **Filetes del diafragma y de la placa del alma**: resortes rígidos a lo largo de cada borde
  soldado; su fuerza se compara con la resistencia del filete.
- **Pernos**: un resorte por perno entre los dos agujeros, que son rígidos.
- **Columna**: sus extremos no se mueven de lado y pueden girar. Lleva P<sub>c</sub> y
  M<sub>c</sub>. Las esquinas del tubo se modelan rectas.
- **ASD**: las cargas van multiplicadas por 1.5, y las fuerzas se dividen luego entre 1.5.

**Qué se verifica.** Rige la mayor razón entre el modelo y el cálculo analítico, y si uno de los
dos falla, la conexión falla.

| Verificación | Límite |
|---|---|
| Carga alcanzada | El modelo llega a toda la carga |
| Desplazamiento de la cara (solo alas soldadas) | 3 % de B, el límite de deformación de CIDECT y del IIW |
| Deformación plástica de columna, viga, diafragmas y placa del alma | El límite de Análisis, 5 % por defecto |
| Pernos del alma y de las alas | Corte y aplastamiento, §J3 |
| Filetes de la placa del alma, de los diafragmas y de las alas | §J2.4 |

Los pernos del alma pueden salir más exigidos que en el cálculo analítico: este da todo el momento a
las alas, y en el modelo el alma toma su parte, sobre todo con el diafragma a tope.

El modelo no representa la fractura ni los esfuerzos residuales de la soldadura.

## Curva momento-giro

*Resolver* calcula siempre la curva, en un modelo aparte. El extremo de la viga gira hasta 0.06
rad (0.025 rad con diafragma, donde la viga ya se plastificó) sin otra carga; con vigas en las dos caras giran las dos, como con carga de gravedad. El giro
es el de la viga junto a la conexión, sin su deformación elástica, respecto del eje de la columna.
La gráfica trae también el giro respecto de las paredes laterales, que deja fuera la zona de
panel.

**Clasificación** (comentario de AISC 360-22 §B3.4), con la rigidez secante K<sub>s</sub> en el
momento de servicio, la **luz libre** L y la inercia de la viga:

- **FR**, totalmente restringida: K<sub>s</sub> L / EI ≥ 20.
- **PR**, parcialmente restringida: entre 2 y 20. El análisis de la estructura debe incluir la
  rigidez de la conexión.
- **Simple**: ≤ 2. No se puede contar como conexión a momento.

Si la viga se plastifica antes que la conexión, la curva termina en el momento plástico de la
viga.

![Deformación plástica del modelo del ensayo con diafragma externo: la viga se pandea después del diafragma](img/es/mh_modelo.png)

**Contraste con ensayos.** El modelo se comparó con ensayos publicados:

| Caso | Resultado | Ensayo | Modelo |
|---|---|---|---|
| Viga soldada a la cara, tubo 200×150×6.4, viga de 203 mm | Momento con la cara desplazada 3 % de B | 23.9 y 24.7 kN·m | 24.3 kN·m |
| Lo mismo, viga de 303 mm | Igual | 33.5 kN·m | 32.7 kN·m |
| Tubo 250×150×6.4, viga de 303 mm | Igual | 28.8 y 28.7 kN·m | 28.0 kN·m |
| Alas soldadas, W16X36 y HSS12X12X1/2 | Momento a 0.04 rad | 11.4 t·m | 10.0 a 12.2 t·m |
| Diafragma externo, W16X36 y HSS12X12X1/2 | Momento máximo | 38 a 39 t·m en un sentido y 53.2 t·m en el otro | 36.6 a 40.1 t·m |

Los tres primeros son de *Experimental investigation of welded I-beam to RHS column connections*
(REM, SciELO), con el acero del tubo medido. Los dos últimos son ensayos cíclicos de la Universidad
Autónoma Metropolitana que no informan la resistencia de sus aceros: el primer valor del modelo es
con los mínimos especificados y el segundo con los esperados. En el del diafragma, el modelo
termina por pandeo del ala y del alma de la viga después del diafragma, al llegar a su momento
plástico. **No llega a los 53.2 t·m del otro sentido**: el modelo queda del lado seguro.

## Cargas y reporte

Los casos de carga y las combinaciones de ASCE 7 (LRFD o ASD) funcionan como en las demás
conexiones. *Resolver* calcula todas las combinaciones. El árbol de resultados separa las
verificaciones de resistencia de los **límites de aplicación y detalle**, que no dependen de
las cargas.

El reporte lleva las vistas 3D, los datos, las cargas, los límites, la combinación que gobierna
con cada fórmula, las recomendaciones para lo que no cumple y las notas de instalación. También
se exporta a Word.

**Contraste con ejemplos publicados.** Las pruebas del motor reproducen los ejemplos de la Guía
de Diseño 24, 2.ª ed., en LRFD y ASD:

| Ejemplo | Conexión | Resistencia (LRFD) | Diferencia |
|---|---|---|---|
| 6.2 | Diafragma externo, W18X35 y HSS10X10X1/2 | Franja en compresión: 135 kip | menos de 1 % |
| 6.3 | Alas soldadas, W16X57 y HSS10X10X1/2 | Plastificación de la cara: 90.8 kip-ft | menos de 1 % |
| 6.4 | Placa pasante, W18X71 y HSS20X12X1/2 | Pernos del ala: 254 kip | menos de 1.2 % |
| 6.5 | WT8X28.5, W16X36 y HSS12X8X1/2 | Pernos del ala: 97.2 kip | menos de 1 % |

Diferencias conocidas con esa guía: en el ejemplo 6.2 la demanda usa M<sub>n</sub> sin φ; en el
6.5 el aplastamiento de las paredes sale impreso con el doble del valor.
