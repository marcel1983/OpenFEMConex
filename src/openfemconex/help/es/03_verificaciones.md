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
