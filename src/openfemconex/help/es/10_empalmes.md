# Empalmes de vigas y columnas

Un **empalme** une dos tramos de un mismo miembro para que trabajen como uno solo:
dos tramos de viga en la luz, o la columna de un nivel sobre la del nivel
inferior. Esta versión trae los empalmes **pernados con cubreplacas**; los
soldados (penetración completa o parcial, cubreplacas con filete), el empalme
con placa de extremo, la placa de apoyo entre columnas, el modelo CalculiX y los
requisitos sísmicos de AISC 341 llegan en las versiones siguientes.

Las verificaciones analíticas son las del motor de OpenConex (módulo
`openconex.connections.splice`), que OpenFEMConex llama con los datos del
proyecto (módulo `openfemconex.splice_project`). Normas: AISC 360-22 capítulo J
y §F13.1; Manual AISC 16.ª ed., Partes 7 (grupos de pernos), 11 (empalmes de
momento) y 14 (empalmes de columna). Los esquemas de este tema son dibujos
propios.

## Configuraciones

| Tipo | Ala | Alma | Detalles |
|---|---|---|---|
| Empalme de viga pernado | Cubreplaca exterior y, opcionalmente, dos interiores (pernos a doble corte) | Dos cubreplacas, una a cada lado del alma | Separación entre los extremos de las vigas |
| Empalme de columna pernado | Cubreplaca exterior en cada ala | Opcional, para el cortante del eje fuerte | Rellenos si los peraltes difieren; extremos fresados o no |

Se elige en **Proyecto › Agregar conexión** con los íconos isométricos. Cada
empalme tiene sus datos, cargas, verificaciones y reporte, como las demás
conexiones del proyecto.

## Cómo viaja la fuerza

![Fuerzas en un empalme de viga](img/es/empalme_viga_fuerzas.png)

En una viga el momento se convierte en un par de fuerzas en las alas,
T, C = M/d ∓ P·A<sub>f</sub>/A: la carga axial P (positiva en compresión) se
reparte entre las alas y el alma en proporción a sus áreas. Cada ala pasa su
fuerza a la cubreplaca por los pernos, y la cubreplaca la lleva al otro tramo.
El alma toma el cortante V y su parte de la axial; el grupo de pernos de un lado
está excéntrico respecto del eje del empalme (distancia e), y se resuelve por el
centro instantáneo de rotación (Manual, Parte 7). El programa no reparte momento
al alma.

![Fuerzas en un empalme de columna](img/es/empalme_columna_fuerzas.png)

En una columna la compresión pasa directamente de un tramo al otro cuando los
extremos están fresados; las cubreplacas solo toman la tracción neta que el
momento produce en un ala, T = M/d − P·A<sub>f</sub>/A (o M/d + |P|/2 con
tracción neta en la columna). El cortante del eje débil Vw lo toman los pernos
de ala; el del eje fuerte, las cubreplacas de alma si las hay.

### Extremos fresados

Con los extremos fresados o cortados a escuadra para apoyo por contacto (§J1.4 y
§M2.6), se verifica el aplastamiento de las alas y del alma de la columna sobre
la otra (§J7, R<sub>n</sub> = 1.8 F<sub>y</sub> A<sub>pb</sub>) en el área en
que se superponen. Si las alas no se superponen (peraltes muy distintos), el
aplastamiento da capacidad nula: use una placa de apoyo (próxima versión) o
desmarque la opción. Sin fresar, las cubreplacas llevan también la compresión y
se revisan como columnas cortas sobre la separación con K = 0.65.

### Rellenos

Si la columna superior tiene menor peralte, los rellenos completan en cada ala la
mitad de la diferencia. Con rellenos de más de 1/4 in, la resistencia al corte de
los pernos que los atraviesan se reduce por 1 − 0.4(t − 0.25) ≥ 0.85 (t en in) y
el relleno se limita a 3/4 in (§J5.2), salvo que se extienda más allá de la
cubreplaca y se desarrolle con pernos adicionales (casilla *Rellenos extendidos y
desarrollados*).

## Estados límite

| Elemento | Verificación | Referencia |
|---|---|---|
| Pernos de ala | Corte (con el factor de rellenos), aplastamiento y desgarro | §J3.6, §J3.11, §J5.2 |
| Cubreplacas de ala | Fluencia y rotura en tracción (A<sub>e</sub> ≤ 0.85 A<sub>g</sub>), bloque de corte, compresión | §J4.1, §J4.3, §J4.4 |
| Alas del miembro | Bloque de corte; en vigas, rotura por flexión en los agujeros | §J4.3, §F13.1 |
| Pernos de alma | Grupo excéntrico (centro instantáneo) | Manual, Parte 7 |
| Cubreplacas de alma | Corte, bloque de corte, flexión en la línea de pernos, tracción, que quepan entre los filetes | §J4.2, §J4.3, §J4.5 |
| Extremos de columna | Aplastamiento de alas y alma | §J7, §J1.4 |
| Rellenos | Espesor máximo sin desarrollar | §J5.2 |

## Disposición de pernos

Antes de las combinaciones, el bloque **Disposición de pernos** revisa la
separación mínima (§J3.3, 2⅔ d) y máxima (§J3.5) de los pernos de ala y de alma,
y sus distancias mínimas (§J3.4, Tabla J3.4) y máximas a los bordes de las
cubreplacas y al extremo del miembro. Un perno fuera de estos límites es un
**error** de la disposición: aparece en rojo en la tabla, en el árbol del
proyecto y en el reporte, aunque las resistencias cumplan.

![Cotas de las cubreplacas de ala](img/es/empalme_cotas.png)

## Cargas y reporte

En **Cargas** se escriben los casos de servicio en la sección del empalme (V y M
del eje fuerte, P positiva en compresión y, en columnas, Vw del eje débil); las
combinaciones ASCE 7 en LRFD o ASD se generan de sus tipos y se pueden editar o
agregar propias. **Análisis › Resolver** calcula todas las combinaciones y la
disposición de pernos. El reporte (HTML, PDF o Word) tiene los datos, la vista
3D, el esquema de fuerzas, la disposición de pernos, las cargas, las
verificaciones con su traza de cálculo, el resumen, las recomendaciones, los
requisitos de instalación y el alcance.

## Datos

### Miembros

Viga: perfil W, M, S o HP del catálogo AISC y su acero; los dos tramos son del
mismo perfil. Columna: perfiles superior e inferior y su acero. La
**separación** entre extremos vale 1/2 in en vigas si se deja vacía, y 0 en
columnas.

### Cubreplacas de ala

Acero de las cubreplacas, ancho y espesor de la exterior y, en vigas, ancho y
espesor de cada interior (vacío: sin interiores). Filas de pernos a cada lado del
empalme (dos pernos por fila, separados por el gramil g), paso s entre filas,
distancia lev,m del extremo del miembro a la primera fila y lev,p de la última
fila al extremo de la cubreplaca.

### Cubreplacas de alma

Altura y espesor de cada placa (una a cada lado del alma), pernos por línea y
paso vertical, líneas a cada lado del empalme y su separación, distancias del
extremo del miembro a la primera línea y de la última línea al extremo de la
placa. Los pernos se centran en la altura de la placa. En columnas son
opcionales (casilla *Lleva cubreplacas de alma*).

### Pernos

Diámetro, grado ASTM F3125 y si la rosca queda incluida (N) o excluida (X) del
plano de corte, por separado para las alas y para el alma. Agujeros estándar.
