# Verificaciones

## Regla del veredicto: rige el mayor entre FEM y analítico

Todas las conexiones se revisan por dos caminos: el **analítico** (las fórmulas
de AISC, ACI y las guías de diseño, con el motor de OpenConex) y el **FEM** (las
mismas fórmulas de capacidad con las demandas del modelo CalculiX). Los dos
entran al veredicto en igualdad:

- en cada verificación rige la **mayor razón** de los dos métodos;
- la conexión **cumple solo si cumplen todas**: si una verificación no cumple,
  sea analítica o del FEM, la conexión no cumple;
- si CalculiX no llega al 100 % de la carga, la fila *FEM: carga alcanzada* no
  cumple, y la conexión tampoco.

Ninguna verificación queda fuera por venir de uno de los métodos. Una fila
*No rige* es solo una verificación que no aplica al diseño (por ejemplo una
alternativa que no gobierna), y su traza dice por qué. El estado global de la
barra inferior, el árbol del proyecto (cada combinación indica qué método
gobierna), la tabla de verificaciones y el resumen del reporte (columnas *Rige
(FEM)*, *Rige (analítico)* y *Gobierna*) usan esta misma regla en todas las
conexiones.

## Placa base

Cada verificación toma la demanda del FEM y la capacidad de la fórmula de la
norma. Las ediciones se eligen en **Proyecto › Normas**:

- **AISC 360-22 / ACI 318-19** (vigentes).
- **DG1 2.ª ed.**: AISC 360-05 y ACI 318-08 como los aplica la Guía de Diseño 1,
  para reproducir sus ejemplos.

| Componente | Verificación |
|---|---|
| Concreto | Aplastamiento con el bloque centrado en la resultante FEM (J8); si la resultante cae en la última fila de elementos del borde, el bloque de la DG1 parte del borde y debe caber en el contacto del FEM |
| Placa | Deformación plástica (límite configurable, 5 %) y flexión por tracción de anclajes |
| Anclajes | Acero a tracción y cortante, extracción, desprendimiento lateral |
| Anclajes | Tracción, cortante y flexión con arandela soldada (AISC J3.7/J3.8) |
| Concreto | Arrancamiento del grupo en tracción y en cortante, palanca del grupo (pryout), desprendimiento lateral del anclaje más cargado y del grupo junto al borde, interacción |
| Pedestal | Refuerzo de anclaje a tracción (barras y horquillas en U) y cortante, flexocompresión, cuantía mínima |
| Cortante | Fricción, o llave de cortante (aplastamiento, acero y soldadura) |
| Soldadura | Columna-placa y rigidizadores, con aumento direccional (J2.4) |
| Rigidizadores | Deformación plástica y esbeltez del borde libre |

Los anclajes se revisan como pide la Tabla 17.5.2 de ACI 318: de a uno el acero,
la extracción y el desprendimiento lateral del más cargado (con el factor de
esquina si ca2 < 3 ca1); como grupo, con la suma de las fuerzas del FEM, el
arrancamiento en tracción (área proyectada ANc de los anclajes en tracción, hef'
si hay tres o más bordes cerca, ψec,N con la excentricidad de la resultante), el
arrancamiento en cortante, la palanca (Vcpg = kcp Ncbg con todos los anclajes) y
el desprendimiento lateral de cada fila junto a un borde
(Nsbg = (1 + s/6ca1) Nsb, si s < 6 ca1). La interacción usa la mayor relación de
tracción y la mayor de cortante.

Una fila *No rige* es una alternativa que no gobierna: por ejemplo, el
arrancamiento del concreto cuando el refuerzo de anclaje del pedestal cumple.

Las verificaciones del concreto (ACI) son de resistencia última y solo se
evalúan en combinaciones LRFD.

Con la edición vigente se calcula además el camino analítico de OpenConex
(placa rígida y bloque de esfuerzos) con las mismas cargas, y **entra al
veredicto** junto con las verificaciones del FEM: rige la mayor razón. En la
tabla de verificaciones la primera columna dice el método de cada fila
(«LRFD-1 · FEM», «LRFD-1 · analítico»). Con rigidizadores, el método de la guía
no los considera: el espesor de la placa y la soldadura columna-placa analíticos
quedan como *No rige* y gobierna el modelo CalculiX, que revisa la placa
rigidizada, sus soldaduras y los rigidizadores. Con anclajes en posiciones libres,
columna cruciforme o filas en el eje débil, o con la edición DG1 2.ª ed., no hay
camino analítico.

## Disposición de pernos y anclajes

En todas las conexiones el programa revisa siempre la disposición de los pernos,
aunque no haya cargas ni se resuelva con CalculiX. Un perno demasiado cerca de
otro o de un borde aparece como **No cumple**, con su recomendación:

| Conexión | Separación mínima | Distancia mínima al borde | Además |
|---|---|---|---|
| Placa de extremo | 2⅔ d (AISC 360-22 §J3.4) | Tabla J3.4 en la placa y en el ala de la columna (sus puntas y, si la columna termina en el nudo, su tope) | Filas a d_b + ½ in de las caras de las alas de la viga (apriete, Guías de Diseño 4 y 16) |
| Pernos pasantes | 2⅔ d | Tabla J3.4 en la placa de extremo y en la placa posterior (o la de la viga opuesta) | La misma holgura a las alas |
| Placa base | 4 d_a (ACI 318-19 §17.9.2, Tabla 17.9.2(a); ACI 318-08 §D.8.1) | En la placa, el mayor de la Tabla J3.4 y media arandela | — |

En la placa de extremo y los pernos pasantes forman el bloque **Disposición de
pernos**, al inicio de la lista de verificaciones y del reporte. En la placa
base se listan con las verificaciones de cada combinación.

## Recomendaciones

Cuando una verificación no cumple, al seleccionarla en la pestaña Verificación
aparece una lista de cambios posibles en los datos que se pueden ajustar: diámetro
o grado de los anclajes, empotramiento hef, espesor y tamaño de la placa, tamaño
del filete, refuerzo de anclaje, pedestal, llave de cortante. Donde hay una fórmula
directa se da el valor mínimo (por ejemplo, el espesor de placa a partir de
tp·√relación, redondeado a 1/16 in o 1 mm). El reporte incluye la misma lista
después de la tabla de verificaciones.

Son estimaciones para un cambio a la vez: el modelo de elementos finitos
redistribuye las fuerzas, así que vuelva a resolver después de cambiar los datos.

## Datos de la placa base

Cada página de **Geometría** de la placa base y dónde entra cada dato. **F1** en
un dato abre la sección que lo explica.

### Columna inclinada

En **Geometría › Columna**, *Inclinación en x-z* e *Inclinación en y-z* giran el
eje de la columna respecto a la vertical, por ejemplo para una columna inclinada
o un arriostramiento que llega a la placa. Cada ángulo es el que se ve en esa
elevación: α<sub>x</sub> en el plano x-z (dirección del peralte d), positivo
hacia +x; α<sub>y</sub> en el plano y-z (dirección de los patines), positivo
hacia +y. El eje de la columna es (tan α<sub>x</sub>, tan α<sub>y</sub>, 1) y
cruza la cara superior de la placa en el centro de la columna. Con 0° en ambos la
columna es vertical, como antes.

![Columna inclinada: elevaciones y huella sobre la placa](img/es/columna_inclinada_geometria.png)

**Geometría.** El perfil conserva su forma en la sección perpendicular al eje.
La placa lo corta en un plano horizontal, así que la huella se alarga:
d / cos α<sub>x</sub> a lo largo de x y b<sub>f</sub> / cos α<sub>y</sub> a lo
largo de y (con los dos ángulos además se tuerce un poco). El modelo de CalculiX
malla la placa con esa huella real y sube la columna siguiendo su eje
inclinado. Los ejes propios de la columna son z<sub>l</sub> a lo largo del eje,
x<sub>l</sub> en la dirección del peralte (perpendicular al eje, en el plano de
z<sub>l</sub> y x) e y<sub>l</sub> = z<sub>l</sub> × x<sub>l</sub>.

**Cargas.** Con la columna inclinada, las cargas de **Cargas** se ingresan en los
ejes de la columna, tal como salen del análisis del pórtico o del arriostramiento.
P va a lo largo del eje (compresión positiva), V y V eje débil van según
x<sub>l</sub> e y<sub>l</sub>, y M y M eje débil giran alrededor de
y<sub>l</sub> y x<sub>l</sub>. Todas actúan en el punto donde el eje cruza la cara
inferior de la placa. El programa las proyecta a los ejes de la placa:

- fuerza F = V<sub>x</sub>·x<sub>l</sub> + V<sub>y</sub>·y<sub>l</sub> − P·z<sub>l</sub>;
- momento M = M<sub>x</sub>·x<sub>l</sub> + M<sub>y</sub>·y<sub>l</sub>, trasladado
  al punto bajo el centro de la columna. Aparece una torsión M<sub>z</sub>
  alrededor de la vertical cuando hay momento y la columna se inclina en el otro
  plano.

En el plano x-z, P<sub>z</sub> = P cos α + V sin α y
H<sub>x</sub> = −P sin α + V cos α. La compresión de una columna inclinada
empuja la placa también hacia un lado, y ese corte lo toman la fricción, la
llave de cortante o los anclajes como en cualquier placa base. El reporte
muestra, en cada combinación, las fuerzas en los dos sistemas de ejes, y la
pestaña **Cargas** lista las combinaciones ya proyectadas.

![Proyección de las cargas y unión en T oblicua de la soldadura](img/es/columna_inclinada_cargas.png)

**Verificaciones con el FEM.** Usan las fuerzas que da el modelo, que ya incluye
la geometría inclinada: aplastamiento, anclajes, fricción, deformación plástica
de la placa y soldadura. La fuerza por unidad de largo de la soldadura se mide en
el largo real de la huella.

**Camino analítico (DG1).** La guía supone la columna vertical. El programa lo
aplica con las fuerzas proyectadas a la placa y con un perfil equivalente del
tamaño de la huella: d / cos α<sub>x</sub> y b<sub>f</sub> / cos α<sub>y</sub>,
que fijan los voladizos m y n. El tubo redondo conserva su diámetro, que es el
lado menor de su huella elíptica. Es una aproximación, y como en toda conexión
rige el mayor de los dos caminos: si el analítico no cumple, la placa no cumple.

**Soldadura en una unión en T oblicua.** Cada pared forma con la placa un ángulo
diedro ψ = 90° − inclinación en el lado agudo y 180° − ψ en el obtuso. Un filete
de catetos iguales w tiene garganta w·cos(ψ/2) en el lado agudo y w·sin(ψ/2) en el
obtuso. Con filetes a ambos lados (perfiles I) se usa el promedio de las dos
gargantas; con un solo filete exterior (tubos) se usa la menor, porque puede caer
en cualquiera de los dos lados. Los filetes de uniones en T oblicuas son
precalificados (AWS D1.1) con ψ de 60° o más. Por eso la inclinación se limita a
30° por eje y el programa da error si alguna pared queda por debajo de 60°. Una
columna redonda inclinada en los dos planos llega antes a ese límite. Detalle los
catetos del lado obtuso para lograr la garganta requerida.

**Límites.** No se pueden combinar rigidizadores ni arriostres con cartela con la columna inclinada. Solo
se aplica a la placa base (no a los pernos pasantes ni a las placas de extremo).
La torsión de la columna (T) no se considera, como en la columna vertical.

### Placa

| Dato | Qué es y cómo se usa |
|---|---|
| Largo N, ancho B | N a lo largo del peralte de la columna. Fijan el área A1 del aplastamiento (J8) y los voladizos de la placa |
| Espesor tp | Placa del modelo (hexaedros por capas): su deformación plástica y su flexión por la tracción de los anclajes. Suma al largo de los anclajes y al brazo de la flexión con arandelas soldadas |
| Acero | Fy y Fu de la placa y su ley en el modelo (Geometría › Biblioteca › Materiales) |

### Anclajes

| Dato | Qué es y cómo se usa |
|---|---|
| Diámetro, grado | Acero a tracción y cortante (ACI 17.6.1, 17.7.1), extracción y desprendimiento lateral; rigidez E·A/L del resorte de cada anclaje |
| Anclajes por lado, distancia f, separación entre extremos | Posición de los anclajes: brazo de la tracción, áreas proyectadas del arrancamiento (ANc, AVc) y separación mínima 4 d_a (§17.9.2) |
| Empotramiento hef | Arrancamiento en tracción y la palanca (pryout), desprendimiento lateral y el largo L = hef + mortero + tp del resorte |
| Arandelas soldadas, espesor | Con arandelas el cortante va por los anclajes a flexión (AISC J3.7 y J3.8); sin ellas va por fricción (ver **Anclajes** en Solución) |

### Concreto

| Dato | Qué es y cómo se usa |
|---|---|
| f'c | Aplastamiento (J8), todo el capítulo 17 de ACI y el módulo Ec = 4700 √f'c del bloque del modelo |
| Relación A2/A1 | Aumenta el aplastamiento con √(A2/A1) ≤ 2 (J8) |
| Pedestal, largo y ancho | Distancias a los bordes del arrancamiento en tracción y en cortante y la sección del pedestal. Vacío: concreto sin bordes cercanos |
| Espesor de mortero | Suma al largo de los anclajes y al brazo de su flexión con arandelas soldadas |
| Cortante a través del mortero | El acero de los anclajes a cortante se multiplica por 0.80 (§17.7.1.2.1) |
| Concreto fisurado | Factores ψc del arrancamiento, la extracción y el cortante |
| Fricción μ | Fricción del contacto en el modelo y la verificación de fricción del cortante |

### Soldadura

| Dato | Qué es y cómo se usa |
|---|---|
| Tamaño del filete, electrodo | Soldadura columna-placa con el aumento direccional (J2.4). Vacío: el filete mínimo de la Tabla J2.4. La penetración completa (CJP) se revisa con el metal base (ver **Datos que agrega OpenFEMConex**) |

### Rigidizadores

| Dato | Qué es y cómo se usa |
|---|---|
| Disposición, cantidad | Dónde van alrededor de la columna (alma, bordes, radial) |
| Largo, alto junto a la columna y en el extremo, espesor, acero | Placas del modelo: su deformación plástica y la esbeltez del borde libre |
| Tamaño del filete | Soldadura a la columna y a la placa (J2.4). Vacío: mínimo de la Tabla J2.4 |

### Llave de cortante

| Dato | Qué es y cómo se usa |
|---|---|
| Dirección | Eje fuerte, débil o ambos (llave en cruz) |
| Ancho, empotramiento, espesor, acero | Aplastamiento contra el concreto bajo el mortero, flexión y cortante de la llave. Apoya solo hasta dos espesores bajo la cara del concreto (ACI 318-19 §17.11.2.1.1): más profundidad no da más resistencia al aplastamiento, más espesor o más ancho sí; en el modelo, un resorte de rigidez Ec × ancho |
| Filete a la placa | Soldadura de la llave a la placa, en ambas caras (J2.4) |

### Refuerzo del pedestal

| Dato | Qué es y cómo se usa |
|---|---|
| Barras longitudinales, diámetro, fy, terminación arriba | Refuerzo de anclaje a tracción si quedan a menos de 0.5·hef y se desarrollan sobre el cono (§17.5.2.1, l_dh o l_d por §25.4); flexocompresión y cuantía mínima del pedestal |
| Recubrimiento, estribos (diámetro, separación, ramas) | Ubican las barras; el área de los estribos superiores es el refuerzo de anclaje a cortante |
| Estribos superiores que toman cortante | Refuerzo de anclaje a cortante cerca del tope |
| Altura del pedestal | El cortante suma V·h al momento en su base |
| Horquillas en U: cantidad, diámetro, fy, distancia a cada pata, largo, recubrimiento | Refuerzo de anclaje a tracción sin pedestal: patas a menos de 0.5·hef, desarrollo sobre el cono (el doblez) y bajo el cono (las patas) |
