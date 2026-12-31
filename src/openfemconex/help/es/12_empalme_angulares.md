# Empalme de angulares sencillos y dobles

El **empalme de angulares** une dos tramos de un ángulo sencillo (L) o de dos ángulos
espalda con espalda (2L), como las cuerdas, diagonales y montantes de una armadura o
los arriostres, con cubreplacas o ángulos de empalme pernados. Hay dos tipos en el
diálogo Agregar conexión, en la familia *Empalmes*: **Empalme de angular pernado** (L)
y **Empalme de angular doble pernado** (2L).

Todo es editable: el ángulo de cada tramo (pueden cambiar de espesor), el acero, la
separación entre espaldas, los pernos, la disposición en cada ala y las cubreplacas o
el ángulo de empalme. Las verificaciones analíticas son las del motor de OpenConex
(módulo `openconex.connections.splice.angle`), que OpenFEMConex llama con los datos
del proyecto (módulo `openfemconex.angle_splice_project`). Normas: AISC 360-22
capítulos D, H y J; Manual AISC 16.ª ed., Partes 7 (grupos de pernos) y 9. Las
combinaciones marcadas en Cargas se resuelven además con un modelo de elementos
finitos de CalculiX (módulo `openfemconex.angle_fem`, sección *Modelo CalculiX*). Los
esquemas de este tema son dibujos propios.

## Configuraciones

![Configuraciones del empalme de angulares](img/es/angulares_configuraciones.png)

| Configuración | Descripción |
|---|---|
| L-1 Cubreplaca en un ala | Una placa en la cara exterior de un ala (la horizontal por omisión). La placa toma toda la fuerza con la excentricidad entre el centroide del ángulo y su plano medio: tracción o compresión más flexión (§H1). El ángulo usa U de la Tabla D3.1 (el mayor de los casos 2 y 8). |
| L-2 Cubreplacas en ambas alas | Una placa en la cara exterior de cada ala; las dos alas conectadas dan U = 1 (caso 1). |
| L-3 Ángulo de empalme interior | Un ángulo anidado en la esquina interior, pernado a las dos alas. Si los tramos tienen espesores distintos, un relleno iguala el más delgado. |
| 2L-1 Cubreplacas por angular | En cada ángulo, una placa contra la espalda del ala vertical (dentro de la separación entre los ángulos) y otra bajo el ala horizontal; pernos a corte simple. Las dos placas verticales deben caber en la separación. |
| 2L-2 Placa central a doble corte | Una placa entre las alas verticales, con rellenos para completar la separación (§J5.2); los pernos atraviesan los dos ángulos a doble corte. Cubreplacas en las alas horizontales opcionales. |
| 2L-3 Ángulos de empalme interiores | Un ángulo anidado en la esquina interior de cada ángulo. |

## Cómo viaja la fuerza

![Fuerzas en el empalme de angulares](img/es/angulares_fuerzas.png)

Las cargas son las del miembro completo en la junta: N (tracción positiva), V<sub>y</sub>
a lo largo de las alas horizontales, V<sub>z</sub> a lo largo de las verticales,
M<sub>y</sub> en el plano de las alas verticales y M<sub>z</sub> en el de las
horizontales.

- **Reparto entre alas.** La tensión de la sección en la junta es elástica,
  σ = N/A + a·z + b·y, con el producto de inercia del ángulo; la fuerza de cada ala es
  la integral de σ sobre su área (áreas de línea media, el cuadrado del talón mitad a
  cada ala) con su momento en el plano. Con M = 0 la axial se reparte en proporción a
  las áreas de las alas. V<sub>z</sub> va a las alas verticales y V<sub>y</sub> a las
  horizontales. En un 2L cada ángulo toma la mitad.
- **Pernos.** El grupo de cada ala, a cada lado de la junta, toma la fuerza del ala,
  el cortante y el momento en el plano más el cortante por la distancia de la junta al
  grupo (método elástico, Parte 7). La demanda es n·f<sub>máx</sub> frente a la suma
  de las resistencias de los pernos: cortante, aplastamiento y desgarro en el ángulo y
  en la placa (§J3.6, §J3.7, §J3.11), con la reducción por rellenos de §J5.2.
- **Ángulo.** Fluencia y rotura en tracción en el empalme (§D2, U de la Tabla D3.1) y
  bloque de cortante de cada ala empalmada (§J4.3). Un bloque que abarca k de las n
  líneas de pernos toma k/n de la fuerza del ala.
- **Cubreplacas.** Tracción (§J4.1, A<sub>e</sub> ≤ 0.85 A<sub>g</sub>), bloque de
  cortante y compresión a través de la junta (§J4.4, K = 0.65 entre las filas más
  cercanas a la junta); con una sola ala empalmada, la interacción de §H1.

## Estados límite

| Elemento | Verificaciones |
|---|---|
| Pernos | Grupo por ala y lado: cortante, aplastamiento y desgarro (§J3.7, §J3.11), rellenos (§J5.2) y deslizamiento si es crítico (§J3.9) |
| Ángulos | Fluencia y rotura en tracción (§D2, Tabla D3.1), bloque de cortante de cada ala (§J4.3) |
| Cubreplacas | Fluencia y rotura en tracción (§J4.1), bloque de cortante (§J4.3), compresión (§J4.4), interacción con flexión en L-1 (§H1) |
| Ángulo de empalme | Fluencia y rotura en tracción, compresión (§J4.4) |
| Disposición | Separación mínima y máxima (§J3.4, §J3.6), distancias a los bordes de ángulos y placas (§J3.5, Tabla J3.4), gramil fuera del filete (k<sub>des</sub>), ajuste de las placas en la separación del 2L, espesor de los rellenos (§J5.2) |

La disposición de pernos va en un bloque propio que no depende de las cargas; un perno
fuera de los mínimos se marca como error en la tabla y en el reporte.

## Datos

### Angulares

Configuración, ángulo del tramo A y del tramo B (vacío: el mismo del A; deben tener
las mismas alas, solo puede cambiar el espesor), acero y, en ángulos desiguales, cuál
es el ala larga. En un 2L, la separación entre espaldas (la de la placa de nudo de la
armadura). La separación entre los extremos de los tramos fija la posición de los
pernos respecto de la junta.

### Pernos

Diámetro, grado, rosca (incluida o excluida del plano de corte) y tipo de agujero
(estándar, agrandado o ranura corta). Con deslizamiento crítico se agrega esa
verificación con la pretensión de la Tabla J3.1 y la clase de superficie. *Rellenos
desarrollados* quita la reducción de §J5.2 para rellenos de más de 1/4 in.

### Pernos de cada ala

Una página por ala (vertical y horizontal), con la disposición de cada tramo, igual a
los dos lados de la junta: filas por lado y paso, líneas de gramil (1 o 2) con el
gramil de la primera línea medido desde el talón y la separación entre líneas, la
distancia del perno extremo al extremo del tramo y la del último perno al extremo de
la placa. Las páginas de las alas que no se empalman en la configuración elegida
quedan desactivadas.

### Cubreplacas y ángulo de empalme

Ancho y espesor de la cubreplaca de cada ala y, si no va centrada en las líneas de
pernos, la distancia de su borde a la primera línea; acero de las cubreplacas. En L-1,
el ala empalmada; en 2L-2, si hay cubreplacas en las alas horizontales (en 2L-2 la
placa del ala vertical es la placa central). En L-3 y 2L-3, el ángulo de empalme y su
acero.

## Cargas y reporte

Casos de carga de servicio con N, V<sub>y</sub>, V<sub>z</sub>, M<sub>y</sub> y
M<sub>z</sub> del miembro en la junta; las combinaciones ASCE 7 en LRFD o ASD se
generan de sus tipos y se pueden editar. **Análisis › Resolver** calcula todas las
combinaciones y la disposición, y resuelve con CalculiX las combinaciones marcadas. El
reporte tiene la ficha, los datos, la vista 3D, los esquemas, el modelo de elementos
finitos, la disposición de pernos, las cargas y, en cada combinación, la fuerza de cada
ala, primero los resultados del modelo CalculiX (tabla, figuras y verificaciones con
sus demandas) y después las verificaciones analíticas con su traza; al final, el cierre común: resumen,
recomendaciones, requisitos de instalación y alcance.

## Modelo CalculiX

El modelo sigue el camino de la fuerza del diseño analítico, solo con el empalme:

- **Ángulos**: los dos tramos (un ángulo, o los dos del 2L, a cada lado de la junta)
  con un hexaedro C3D8I en el espesor, hasta dos alas más allá del empalme; a más de un
  cuarto de ala de las placas son elásticos. Los tramos solo se tocan a través de las
  placas; sin redondeo del talón.
- **Elementos de empalme**: las cubreplacas en la cara exterior de las alas, la placa
  central entre las espaldas del 2L o el ángulo de empalme en la esquina interior. Los
  rellenos no se mallan: reducen la resistencia del perno como en §J5.2.
- **Pernos**: un cubo pequeño de un material que sigue la ley carga-deformación de la
  Parte 7 del Manual con la resistencia disponible de un perno en ese plano (cortante,
  reducido por rellenos, y aplastamiento en el ángulo y en la placa), cortado entre el
  acero que rodea el agujero del ángulo y el que rodea el de la placa. Un perno de la placa central a
  doble corte es un cubo por ángulo. Resortes rígidos a lo largo del perno y contra el
  giro relativo de las chapas las mantienen juntas.
- **Apoyos y cargas**: el extremo del tramo A empotrado; el extremo del tramo B es una
  sección rígida con las fuerzas de la combinación en el centroide del miembro y los
  momentos que dan M<sub>y</sub> y M<sub>z</sub> en la junta.

Con las demandas del modelo se verifican el perno más cargado de cada ala (su cortante
de la ley de la Parte 7 contra la resistencia disponible; pasado Δ<sub>máx</sub> la
razón supera 1) y la deformación plástica de los ángulos y de los elementos de empalme
(límite del 5 %). El desgarro y el bloque de cortante siguen siendo analíticos. Con una
sola ala empalmada (L-1) la placa trabaja a flexión fuera de su plano: si no resiste,
el modelo no llega a toda la carga y lo marca.

**Curva fuerza-alargamiento** (opcional, *Identificación*): un modelo más en el que el
extremo del tramo B se estira a lo largo del miembro, sin otras fuerzas, hasta una vez y
media el alargamiento elástico de fluencia más 2.5 Δ<sub>máx</sub> de los pernos. El
alargamiento se mide entre dos secciones a un cuarto de ala más allá de las placas.
El reporte da la fuerza alcanzada N<sub>u</sub> (con la rotura del primer perno, cuando
su deformación llega a Δ<sub>máx</sub>, o la mayor de la curva) frente a la fluencia
del miembro P<sub>y</sub> = F<sub>y</sub> A<sub>g</sub>, y la rigidez inicial K<sub>i</sub>
(secante a P<sub>y</sub>/3) comparada con EA/L del miembro sin cortar. K<sub>i</sub> es
el resorte axial del empalme para el modelo de la estructura (por ejemplo, la flecha
de una armadura).

## Validación

El caso de un proyecto real (2L6×6×3/8 A36 con 3 in entre espaldas, configuración
2L-1, 28 pernos A325 de 5/8 in, N = 421 kN LRFD) da 34.9 kN por perno y una razón de
0.635 en el grupo más cargado, frente a 34.8 kN y 0.631 de un cálculo independiente
por elementos finitos; el aplastamiento (108.9 kN) y el desgarro (73.0 kN) por perno
coinciden. El modelo CalculiX de ese caso da 33.8 kN en el perno más cargado (34.8 kN
en la memoria), esfuerzos de von Mises promedio por elemento de unos 190 MPa en los
ángulos y 217 MPa en las placas (222 y 224 MPa en la memoria) y ninguna deformación
plástica. La tracción de un ángulo sencillo reproduce el Ejemplo de Diseño D.2 del
Manual (U = 0.869).
