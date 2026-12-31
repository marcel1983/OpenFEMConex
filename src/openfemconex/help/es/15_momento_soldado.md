# Momento soldado

Las **conexiones de momento soldadas o con placas de ala** unen una viga W a una columna W
sin placa de extremo. Hay cinco tipos en el diálogo Agregar conexión, en la familia
*Momento*, junto a la placa de extremo:

- **Alas soldadas (CJP)**: alas de la viga soldadas a la columna con penetración completa
  y una placa simple apernada al alma (Ejemplo de diseño AISC II.B-3).
- **WUF-W**: la misma conexión, precalificada para pórticos especiales e intermedios
  (AISC 358-22, capítulo 8).
- **RBS**: alas soldadas con sección reducida de la viga (AISC 358-22, capítulo 5).
- **Placas de ala soldadas**: placas soldadas a la columna y a las alas de la viga con
  filetes (Ejemplo II.B-2).
- **Placas de ala apernadas (BFP)**: placas soldadas a la columna y apernadas a las alas
  de la viga (Ejemplo II.B-1), precalificadas como BFP (AISC 358-22, capítulo 7).

Comparten la ventana, las cargas, el lado de la columna, la rigidización y el reporte de
la placa de extremo (tema *Momento con placa de extremo*); este tema explica lo que
cambia. Las verificaciones analíticas son las del motor de OpenConex (módulos
`openconex.connections.moment.fr_moment` y `seismic`), que OpenFEMConex llama con los
datos del proyecto (módulo `openfemconex.welded_moment`). Normas: AISC 360-22 (§J1.6,
Capítulos J y K del Manual 16.ª ed., Partes 9 y 12), AISC 341-22 y 358-22, Guía de
Diseño 13 de AISC para la viga al alma de la columna. Los esquemas de este tema son
dibujos propios.

Con la viga al ala de la columna, todos los tipos (alas CJP, WUF-W, RBS y placas de ala
soldadas o apernadas) tienen además modelo CalculiX y curva momento-giro (ver «Modelo
CalculiX»); las conexiones sísmicas, además, el ensayo de deriva de AISC 341. Con la viga
al alma de la columna también tienen modelo y curva las alas CJP con placas de conexión y
las placas de ala soldadas o apernadas, si no son sísmicas.

## Configuraciones de momento soldado

![Configuraciones de momento soldado](img/es/ms_configuraciones.png)

| Configuración | Cómo se arma | Fuerza de ala |
|---|---|---|
| Alas soldadas (CJP) | CJP de las alas a la columna, placa simple al alma con pernos. | Por la CJP: iguala al metal base del ala. |
| WUF-W | Igual, con la placa del alma soldada a la viga y agujero de acceso de AWS D1.8. | Igual, con el momento probable en la cara (358). |
| RBS | CJP de las alas; se corta el ala de la viga a una distancia a de la cara. | La rótula se forma en el corte, a a + b/2 de la cara. |
| Placas de ala soldadas | Placa superior más angosta que el ala (filetes a lo largo de sus bordes) e inferior más ancha (filetes a lo largo del ala). | Fluencia y compresión de la placa, filetes a la viga y a la columna. |
| Placas de ala apernadas (BFP) | Placas soldadas a la columna con CJP (obligatoria en la BFP sísmica) o filetes y apernadas al ala con dos líneas de pernos. | Pernos de ala, ruptura de placa y ala, bloque de corte. |

**Cara de la columna.** Por defecto la viga llega al ala de la columna (eje fuerte). Con
*Alma (eje débil)* llega al alma: las alas de la viga se sueldan a placas de conexión que
atraviesan entre las alas de la columna y sobresalen de sus puntas (Guía de Diseño 13,
Apéndice D). Esas placas toman la fuerza de ala y se verifican a tracción y por su
soldadura al alma y a las alas; no hay zona de panel ni placas de continuidad. La
*extensión de las placas* es lo que sobresalen de las puntas del ala de la columna
(mínimo 3/4 in).

## Cómo viajan las fuerzas en la conexión soldada

![Fuerzas de ala y de alma](img/es/ms_fuerzas.png)

- **Fuerza de ala.** P<sub>f</sub> = M / d<sub>m</sub> + |P| / 2, con d<sub>m</sub> la
  distancia entre centros de las alas (CJP) o de las placas de ala y P la axial de la viga
  de la combinación. Cada ala o placa toma P<sub>f</sub> en tracción o compresión.
- **Cortante.** La placa del alma toma todo el cortante V: pernos (corte, aplastamiento
  y desgarro), placa (fluencia y ruptura por corte, bloque de corte), soldadura a la
  columna y ruptura del apoyo.
- **Columna.** P<sub>f</sub> carga el ala y el alma de la columna: flexión local del ala,
  fluencia local, aplastamiento y pandeo del alma (§J10.1 a §J10.5). Si no alcanzan,
  placas de continuidad (Guía de Diseño 13). En la zona de panel (§J10.6) entra solo la
  parte del momento, sin la axial.

## Placa del alma

Placa simple soldada a la columna con filetes a ambos lados y apernada al alma de la
viga en una línea vertical. Se pide el espesor, el largo (alto), el acero, el número de
pernos, su separación, las distancias al borde y el filete a la columna. El programa
verifica además el filete mínimo de la Tabla J2.4 y la separación y distancia al borde
mínimas de los pernos (§J3.4, §J3.5), como errores.

En WUF-W la placa del alma también se suelda a la viga: su espesor debe ser al menos el
del alma de la viga, y su soldadura a la columna se revisa con la resistencia del alma.

## Placas de ala

Solo para placas de ala soldadas o apernadas. Cada placa (superior e inferior) tiene
ancho, espesor, filete a la columna y, si es soldada, filete a la viga y largo de cada
filete longitudinal; la superior puede llevar además soldadura en su extremo. El *largo
libre a compresión* va de la cara de la columna al primer perno o al inicio de la
soldadura (compresión con K = 0,65, §J4.4). Vacío en la placa inferior = igual a la
superior.

En las placas apernadas al ala de la columna, el *filete a la columna* vacío es una
soldadura de penetración completa (CJP): desarrolla la placa y no se verifica por
resistencia. Con un tamaño, es un filete a cada lado, que se verifica con k<sub>ds</sub> =
1,5. La BFP sísmica necesita la CJP. Las placas de ala soldadas y las conexiones al alma
de la columna piden siempre el filete.

Las placas apernadas piden los pernos de ala: diámetro, grado, rosca, número de pernos
por línea (dos líneas), separación, gramil y distancias al extremo de la placa y de la
viga. Se verifican el corte de los pernos, el aplastamiento en placa y ala, la ruptura
por tracción de placa y ala, la ruptura por flexión de la viga en los agujeros (§F13.1)
y el bloque de corte. En placas soldadas, el filete a lo largo del borde no pasa de
t − 1/16 in y el largo de cada filete longitudinal es al menos el ancho entre ellos
(§J2.2b); el filete mínimo es el de la Tabla J2.4.

## Agujero de acceso

El agujero de acceso del alma de la viga deja pasar el respaldo y la soldadura CJP del
ala. Se pide el largo desde el pie de la preparación, el alto y el radio mínimo de los
arcos. El programa verifica los mínimos de §J1.6: largo al menos 1,5 t<sub>w</sub> y
1 1/2 in, alto al menos t<sub>w</sub> y 3/4 in (no hace falta más de 2 in) y radio al
menos 3/8 in. En WUF-W rige además la geometría especial de AWS D1.8, que el programa no
revisa: compruébela en los planos.

![Sección reducida y agujero de acceso](img/es/ms_rbs_agujero.png)

## Diseño sísmico de las conexiones soldadas

Al activar el diseño sísmico, *Conexión precalificada* elige WUF-W o RBS (alas soldadas)
o BFP (placas apernadas). Las placas de ala soldadas no están precalificadas. El
programa hace el diseño por capacidad de AISC 358-22: momento probable en la rótula,
cortante con la carga de gravedad, momento en la cara de la columna, límites de los
perfiles, esbeltez, relación columna-viga, zona de panel y placas de continuidad.

- **RBS.** a es la distancia de la cara de la columna al inicio del corte (0,5 a 0,75
  b<sub>f</sub>), b su largo (0,65 a 0,85 d) y c su profundidad (0,1 a 0,25 b<sub>f</sub>).
  La rótula queda en el centro del corte y el momento en la cara se compara con el
  momento plástico esperado de la viga.
- **WUF-W.** Placa del alma con espesor al menos el del alma de la viga y su soldadura a
  la columna con la resistencia del alma.
- **BFP.** Las placas de ala van a la columna con soldadura de penetración completa, de
  demanda crítica (§7.4.2): con un filete la conexión no cumple, aunque el filete resista,
  porque queda fuera de la precalificación. Deje vacío el *filete a la columna*. La placa
  del alma sí puede llevar filetes a ambos lados (§7.4.3). S<sub>1</sub> va de la cara de la columna al primer perno; la rótula queda en
  el último perno y S<sub>1</sub> es también el largo libre de la placa a compresión. Sin
  losa de concreto estructural la columna no puede pasar de W14 (§7.3.2). Se verifican el diámetro máximo de los pernos, las placas a tracción y
  compresión, la ruptura del ala y el bloque de corte con el momento probable.

Este bloque no depende de las combinaciones (es LRFD) y aparece en el reporte como
«AISC 358».

## Modelo CalculiX

Con la viga al ala de la columna, Resolver corre además un modelo de sólidos en CalculiX
para cada combinación marcada:

- **Columna.** Un tramo que sigue max(d<sub>c</sub>, d) por encima y por debajo de la
  viga, empotrado en los dos extremos, con las alas, el alma, las placas de continuidad y
  la placa de refuerzo del alma si las hay.
- **Viga.** Sólidos con plasticidad cerca de la columna y elásticos más lejos; los
  agujeros de acceso están recortados del alma y, en la RBS, el corte circular de las
  alas. V, M y P se aplican en el extremo libre (el momento en la cara es el de la
  combinación).
- **Soldaduras CJP.** Las alas (y en la WUF-W también el alma) comparten los nodos con
  la cara de la columna: la soldadura de penetración completa se modela como continuidad
  del material.
- **Placa del alma.** Malla propia soldada a la columna con filetes (resortes rígidos);
  en II.B-3 y RBS se une al alma de la viga con pernos que siguen la rigidez de la
  Parte 7; en la WUF-W va soldada al alma.
- **Placas de ala.** La viga queda a 1/2 in de la cara, sin agujeros de acceso, y cada
  placa es una malla propia sobre la cara exterior de su ala, soldada a la columna con
  filetes (resortes rígidos) o, si es CJP, compartiendo los nodos de la cara. Las placas soldadas (II.B-2) se unen al ala con resortes a
  lo largo de los filetes longitudinales y, si lo hay, del transversal; las apernadas
  (BFP) con pernos que siguen la rigidez de la Parte 7 en el plano del ala y una unión
  rígida en su eje. La viga y las placas tienen los agujeros de sus pernos.

Verificaciones del modelo: corte del perno más exigido (del alma y de las placas de ala)
contra su resistencia, fuerza por unidad de largo de los filetes de la placa del alma y
de las placas de ala, y deformación plástica de la viga, las placas, el ala y el alma de
la columna, las placas de continuidad y la placa de refuerzo contra el límite de
Análisis. En las placas de ala la fuerza de cada soldadura es la resultante del modelo
repartida en todo su largo: los filetes fluyen y redistribuyen, como supone el diseño de
AISC, y los picos elásticos junto al alma de la columna o en los extremos de un filete
longitudinal no se toman como demanda (interpretación del programa). Si el modelo no converge
la conexión no cumple. Como en todas las conexiones, en cada verificación gobierna el
mayor entre el FEM y el analítico.

La curva momento-giro se calcula siempre al final, sin pretensión: el giro se mide con
la zona de panel (respecto de la sección de la columna en el eje de la viga) y solo de
la conexión (respecto de la cara), y la rigidez inicial K<sub>s</sub>·L/EI clasifica la
conexión como FR, PR o simple. Con placas de ala, la conexión sola puede resultar más
rígida que la viga a la que reemplaza (la placa suma inercia): esa comparación se
muestra como ∞.

## Viga al alma de la columna en CalculiX

Con alas CJP al alma de la columna (Guía de Diseño 13, Apéndice D) la columna se modela
con su alma frente a la viga. Cada placa de conexión llena el espacio entre las alas de la
columna, va soldada con filetes a sus caras interiores hasta las puntas (no al alma, como
supone el diseño) y sobresale la extensión de la placa; las alas de la viga se sueldan con
CJP a los extremos de las placas (nodos compartidos) y la placa del alma va soldada al
alma de la columna. Las soldaduras de las placas toman la fuerza de ala sobre todo como
cortante a lo largo de las alas de la columna; como en las placas de ala, la fuerza es la
resultante del modelo repartida en todo el largo de los filetes.

Con placas de ala (soldadas o apernadas) al alma, cada placa va sobre la cara exterior de
su ala de viga, llena el espacio entre las alas de la columna hasta sus puntas (como
supone el diseño; más allá, su propio ancho) y va soldada a sus caras interiores; la viga
queda a 1/2 in del alma y se une a las placas con filetes o con pernos, como en el eje
fuerte. Como las placas no se atan al alma, el giro «solo de la conexión» se mide respecto
de las puntas de las alas de la columna a la altura de las alas de la viga, y el giro con
la columna respecto de su sección (en el eje débil no hay zona de panel).

## Ensayo de deriva de AISC 341

En las conexiones sísmicas (WUF-W, RBS y BFP al ala de la columna) Resolver corre un modelo
más: la viga como voladizo desde la cara de la columna hasta el punto de inflexión (media
luz), con su extremo empujado hacia abajo de forma monótona y con no linealidad
geométrica hasta 1,1 veces la deriva requerida: 0,04 rad en SMF (§E3.6b) y 0,02 rad en
IMF (§E2.6b). La deriva es la flecha del extremo sobre el voladizo; el tramo de viga más
allá del modelo es una palanca rígida y su flecha elástica se suma a mano. AISC 341 pide
que el momento en la cara a esa deriva sea al menos 0,80 M<sub>p</sub> de la viga
(M<sub>p</sub> = F<sub>y</sub>Z<sub>x</sub> con el F<sub>y</sub> nominal). La
verificación «FEM: momento en la cara a la deriva de AISC 341» va con el bloque AISC 358 y
cuenta en el resultado; si el modelo no llega a la deriva, la razón es la deriva requerida
sobre la alcanzada. El ensayo es monótono, sin ciclos ni fractura: muestra la pérdida de
resistencia por pandeo local, pero no reemplaza los ensayos que respaldan la
precalificación.

