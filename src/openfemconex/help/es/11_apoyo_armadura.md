# Apoyo de armadura en columna HSS o W

El **apoyo de armadura** une el extremo de una armadura de techo a una columna HSS
rectangular con dos placas pernadas: las barras de la armadura (cuerdas, diagonal y
montante) se sueldan a la **placa de armadura**, que se perna a la **placa de
columna**, soldada a la cara de la HSS. Entre las filas de pernos, unos
**atiezadores** triangulares llevan la tracción de cada perno a las paredes laterales
de la columna. Es la conexión de apoyo de armaduras de la Parte 13 del Manual AISC.

Con una **columna W** (también HP, M o S) no hay placa de columna ni atiezadores: la
placa de armadura se perna directamente al ala de la W, que trabaja como la placa de
columna (acción de palanca, aplastamiento y desgarro), y el alma toma la compresión y
la tracción de las filas de pernos (fluencia local y aplastamiento del alma, §J10.2 y
§J10.3, como en la placa de extremo). Es otro tipo en el diálogo Agregar conexión; un
apoyo HSS pasa a W, y al revés, con solo cambiar el perfil de la columna.

Todo es editable: el perfil y el acero de cada barra (ángulos dobles, HSS, T u otro
perfil del catálogo), su ángulo y su punto de trabajo, las dos placas, los pernos,
los atiezadores y la columna. Las verificaciones analíticas son las del motor de
OpenConex (módulo `openconex.connections.truss.support`), que OpenFEMConex llama con
los datos del proyecto (módulo `openfemconex.truss_project`). Normas: AISC 360-22
capítulos J y K; Manual AISC 16.ª ed., Partes 7 (grupos de pernos), 9 (acción de
palanca) y 13. Las combinaciones marcadas en Cargas se resuelven además con un modelo
de elementos finitos de CalculiX (módulo `openfemconex.truss_fem`, sección *Modelo
CalculiX*). Los esquemas de este tema son dibujos propios.

## Cómo viaja la fuerza

![Fuerzas en el apoyo de armadura](img/es/armadura_fuerzas.png)

Cada barra entrega en su punto de trabajo seis fuerzas en sus ejes: N axial (tracción
positiva), V<sub>z</sub> y M<sub>y</sub> en el plano de la armadura, V<sub>y</sub> y
M<sub>z</sub> fuera de él y M<sub>x</sub> torsión. El programa las suma en el centro
del grupo de pernos: N (tracción hacia la armadura), V vertical, H horizontal fuera
del plano, M en el plano (positivo con tracción arriba), M fuera del plano y torsión.

- **Pernos.** La tracción por fila sale del eje neutro elástico del grupo con la zona
  comprimida de la placa (Manual Parte 7): se busca la posición del eje para la que
  la compresión del contacto y las tracciones de los pernos equilibran N y M. El
  cortante V y H se reparte por igual, más la torsión.
- **Placas.** El panel de placa alrededor de cada perno, entre los atiezadores de
  arriba y de abajo, forma un mecanismo de líneas de fluencia; la acción de palanca
  se revisa con el T de la Parte 9 de la misma resistencia. Sin atiezadores, la
  placa es un T de ancho igual al paso.
- **Columna.** La compresión del contacto y la tracción de los pernos llegan a las
  dos paredes laterales de la HSS (§K2.3, que remite a §J10 con t<sub>w</sub> = t).
  Cada atiezador lleva la tracción de un perno a una pared lateral, que puede
  plastificarse bajo él.
- **Barras.** La soldadura del extremo de cada barra toma su N, M<sub>y</sub> y
  M<sub>z</sub> (método elástico); la barra se revisa a fluencia y rotura en
  tracción en el extremo.

## Estados límite

| Elemento | Verificaciones |
|---|---|
| Pernos | Tracción, cortante, interacción (§J3.7, §J3.8) y deslizamiento si es crítico (§J3.9) |
| Placas | Líneas de fluencia entre atiezadores, acción de palanca, aplastamiento y desgarro en el agujero (§J3.11) |
| Columna HSS | Fluencia y aplastamiento de las paredes laterales (§K2.3, §J10.2, §J10.3, Q<sub>f</sub> de §K1.3), plastificación de la pared bajo el atiezador (análisis racional, §J3.13) |
| Atiezadores | Soldadura a la placa y a la pared, fluencia local como placa transversal (Ec. K1-1) |
| Placa de columna | Ranura acampanada a las esquinas de la HSS (Tabla J2.2) con V y H |
| Columna W | Ala: palanca, aplastamiento y desgarro (como placa de columna); alma: fluencia local en compresión y en tracción (§J10.2) y aplastamiento (§J10.3), con la longitud de apoyo de la zona comprimida o de las filas en tracción |
| Barras | Soldadura del extremo, fluencia y rotura en tracción (§J4.1) |

La disposición de pernos (separación y bordes, §J3.4 a §J3.6) va en un bloque propio
que no depende de las cargas.

## Datos

### Columna

Perfil HSS rectangular o W (HP, M, S) del catálogo AISC y su acero. En una HSS, la
placa va sobre la cara de ancho B; las paredes laterales tienen el espesor de diseño
t<sub>des</sub>. El axial y el momento de la columna en el nudo (Pc y Mc en Cargas)
solo corrigen Q<sub>f</sub>: la columna como barra se verifica en el análisis global.

En una W, la placa de armadura va sobre el ala; los pernos deben quedar dentro del ala
y el gramil fuera del alma. *La columna W termina en el nudo* marca un extremo de la
columna a menos de su peralte d de los pernos (Ec. J10-3 y J10-5, resistencias
menores). La placa de columna, el proceso de la ranura y los atiezadores no se usan y
quedan desactivados.

### Placas

Ancho, espesor y distancias del centro de los pernos a los bordes superior e inferior
de cada placa. La placa de columna se suelda a las esquinas de la HSS con ranura
acampanada (garganta 5/16 R en SMAW, 5/8 R en GMAW o FCAW, con R = 2t; Tabla J2.2);
la longitud de la ranura es por defecto toda la altura de la placa. En la placa de
armadura, c es la distancia de los pernos a la soldadura de las barras.

### Pernos

Diámetro, grado y rosca; filas a paso constante y columnas separadas por el gramil,
fuera de la HSS. Con deslizamiento crítico se agrega esa verificación con la
pretensión de la Tabla J3.1.

### Atiezadores

Placas triangulares sobre y bajo cada fila de pernos, a los dos lados de la columna:
un lado soldado a la placa de columna (por defecto, del borde de la placa a la pared)
y el otro a la pared lateral de la HSS. El lado sobre la pared gobierna la
plastificación de la pared: dé la medida del plano.

### Barras de la armadura

Una página por barra (cuerda superior, cuerda inferior, diagonal y montante); cada
una se activa o no. Perfil y acero, ángulo sobre la horizontal (positivo hacia
arriba, desde la columna hacia la armadura), altura del punto de trabajo sobre el
centro de los pernos y su distancia a la placa, filete y longitud total de la
soldadura del extremo, módulo de las soldaduras para M<sub>y</sub> (vacío: dos líneas
de la mitad de la longitud separadas por el peralte del perfil) y el factor de rezago
U.

## Cargas y reporte

Casos de carga de servicio con las fuerzas de cada barra en sus ejes, como las da el
análisis de la armadura (columnas CS, CI, D y MO), y Pc y Mc de la columna; las
combinaciones ASCE 7 en LRFD o ASD se generan de sus tipos y se pueden editar.
**Análisis › Resolver** calcula todas las combinaciones y resuelve con CalculiX las
marcadas. El reporte tiene la ficha, los datos, el modelo de elementos finitos, la
disposición de pernos, las cargas y, en cada combinación, primero los resultados del
modelo CalculiX (tabla, figuras y verificaciones con sus demandas) y después las
verificaciones analíticas con su traza; al final, el cierre común: resumen,
recomendaciones, requisitos de instalación y alcance.

## Modelo CalculiX

El modelo sigue el camino de la fuerza del diseño analítico, solo con la unión:

- **Columna**: las cuatro paredes de la HSS (un hexaedro C3D8I en el espesor), una
  anchura B por encima y por debajo de la placa de columna; a más de B/4 de la placa
  la columna es elástica (la columna se verifica en el análisis global). Extremo
  inferior empotrado, superior guiado: solo se mueve a lo largo de la columna, donde se
  aplica P<sub>c</sub>. El momento M<sub>c</sub> no entra en el modelo.
- **Placa de columna**: apoyada en la pared de la HSS (contacto nodo a superficie sin
  fricción) y soldada a las dos esquinas (resortes rígidos).
- **Atiezadores**: triángulos horizontales soldados a la placa y a la pared lateral
  (resortes rígidos en los dos lados). Un atiezador de los extremos que caería fuera
  de la placa se pone en su borde.
- **Placa de armadura**: apoyada en la placa de columna (el mismo contacto).
  Las placas se separan donde la tracción las abre; el contacto se suelta en dos pasos
  finales, con toda la carga puesta.
- **Pernos**: un resorte a lo largo del perno (E·A<sub>b</sub>/L, ajustado sin
  pretensión, como los modelos de resistencia de la Parte 9: la tracción ya incluye la
  palanca) y dos de cortante (rigidez inicial de la ley de la Parte 7) entre el
  acero de las dos placas bajo la cabeza y la tuerca, alrededor de sus agujeros.
- **Barras**: cuerpos rígidos sobre su huella en la cara de la placa de armadura,
  cargados en su punto de trabajo con las mismas fuerzas que la resultante analítica.

Con una **columna W**, las alas y el alma forman un solo cuerpo (un hexaedro en cada
espesor), la placa de armadura se apoya en el ala con el mismo contacto y los pernos
la atraviesan; no hay placa de columna, atiezadores ni soldaduras de la columna.

Con las demandas del modelo se verifican el perno más traccionado (tracción con
palanca y cortante, §J3.7), el cortante de los pernos, las soldaduras de los
atiezadores a la pared y a la placa (resistencia direccional, §J2.4) y la deformación
plástica de la pared de la HSS, de las placas y de los atiezadores (límite del 5 %).
El modelo no supone placas rígidas: la fuerza de cada cuerda llega a las filas de
pernos más cercanas, de modo que el perno más traccionado puede ser bastante mayor que
el de la distribución elástica del diseño analítico.

**Curva momento-giro** (opcional, *Curva momento-giro del apoyo* en Identificación):
un modelo más, con las fuerzas de una combinación (la elegida, o la de mayor momento
en el centro de los pernos) creciendo en proporción hasta 1.5 veces la inversa de su
razón analítica más alta (entre 3 y 10 veces). El giro es el de la placa de armadura
respecto de la columna entre las filas extremas de pernos, medido contra la cara
opuesta de la columna (sin su flexión); el momento, el de la resultante en el centro
de los pernos. El reporte da el giro con la combinación, la rigidez secante
K<sub>s</sub> = M/θ, que es el resorte de giro del apoyo para el modelo de la
armadura, la rigidez inicial y el factor de carga que alcanza la unión: donde el
perno más traccionado llega a F<sub>nt</sub>A<sub>b</sub> (los pernos siguen su ley
lineal: la rotura se marca, no se modela) o donde el modelo deja de avanzar porque
la unión fluye. Duplica el tiempo de cálculo, por eso va apagada por omisión.
