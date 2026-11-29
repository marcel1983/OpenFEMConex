# Verificaciones

Cada verificación toma la demanda del FEM y la capacidad de la fórmula de la
norma. Las ediciones se eligen en **Proyecto › Normas**:

- **AISC 360-22 / ACI 318-19** (vigentes).
- **DG1 2.ª ed.**: AISC 360-05 y ACI 318-08 como los aplica la Guía de Diseño 1,
  para reproducir sus ejemplos.

| Componente | Verificación |
|---|---|
| Concreto | Aplastamiento con el bloque centrado en la resultante FEM (J8) |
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

Con la edición vigente, el reporte añade el camino analítico de OpenConex
(placa rígida y bloque de esfuerzos) con las mismas cargas, para comparar.

## Disposición de pernos y anclajes

En todas las conexiones el programa revisa siempre la disposición de los pernos,
aunque no haya cargas ni se resuelva con CalculiX. Un perno demasiado cerca de
otro o de un borde aparece como **No cumple**, con su recomendación:

| Conexión | Separación mínima | Distancia mínima al borde | Además |
|---|---|---|---|
| Placa de extremo | 2⅔ d (AISC 360-22 §J3.3) | Tabla J3.4 en la placa y en el ala de la columna (sus puntas y, si la columna termina en el nudo, su tope) | Filas a d_b + ½ in de las caras de las alas de la viga (apriete, Guías de Diseño 4 y 16) |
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
| Ancho, empotramiento, espesor, acero | Aplastamiento contra el concreto bajo el mortero, flexión y cortante de la llave; en el modelo, un resorte de rigidez Ec × ancho |
| Filete a la placa | Soldadura de la llave a la placa, en ambas caras (J2.4) |

### Refuerzo del pedestal

| Dato | Qué es y cómo se usa |
|---|---|
| Barras longitudinales, diámetro, fy, terminación arriba | Refuerzo de anclaje a tracción si quedan a menos de 0.5·hef y se desarrollan sobre el cono (§17.5.2.1, l_dh o l_d por §25.4); flexocompresión y cuantía mínima del pedestal |
| Recubrimiento, estribos (diámetro, separación, ramas) | Ubican las barras; el área de los estribos superiores es el refuerzo de anclaje a cortante |
| Estribos superiores que toman cortante | Refuerzo de anclaje a cortante cerca del tope |
| Altura del pedestal | El cortante suma V·h al momento en su base |
| Horquillas en U: cantidad, diámetro, fy, distancia a cada pata, largo, recubrimiento | Refuerzo de anclaje a tracción sin pedestal: patas a menos de 0.5·hef, desarrollo sobre el cono (el doblez) y bajo el cono (las patas) |
