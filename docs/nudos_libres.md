# Nudos libres: el núcleo

El paquete `openfemconex.free_joint` calcula con CalculiX un nudo de forma cualquiera, descrito
por piezas. Se usa desde la ventana (tipo *Nudo libre*, abajo) o desde Python. Las verificaciones de
AISC 360-22 usan las fuerzas del modelo.

## Descripción

Un nudo (`FreeJoint`) son barras (`Member`: perfiles W, T, canales, ángulos, ángulos dobles, HSS
rectangulares y redondos, tubos y vigas armadas, con su dirección, giro y excentricidad) y una lista ordenada de operaciones:

| Operación | Qué hace |
|---|---|
| `Cut` | Corta una barra con la cara de una pieza o con un plano. `web` corta el alma más atrás que las alas |
| `Cope` | Quita una esquina de una barra: despatinado (ala y alma) o agujero de acceso (solo alma) |
| `Reduce` | Sección reducida (RBS): un arco en los dos bordes de las dos alas, de largo b y profundidad c, a una distancia a del extremo |
| `Taper` | Altura variable: un ala de un W o de una viga armada se inclina hacia la otra desde una sección, y el alma la sigue. El ala queda en tramos (`bottom`, `bottom_2`, `bottom_3`) |
| `Slot` | Ranura en el extremo de un HSS para la placa que entra en él, con su espesor y sin holgura. En un tubo continuo, la abertura de cada pared que la placa atraviesa |
| `Cross` | Cruce de un tubo con una placa perpendicular a él. `whole="member"`: la placa lleva una abertura y rodea el tubo (diafragma exterior). `whole="plate"`: la placa pasa entera y el tubo queda en tramos (`face_zp`, `face_zp_2`…); el que tiene el nudo conserva su nombre |
| `Shape` | Trozo de perfil como accesorio: ángulos de una unión, asientos. Se coloca por su talón a media longitud, con la dirección de su largo (`u`) y la de su eje z (`v`) |
| `Plate` | Placa plana de contorno cualquiera, en los ejes del nudo o de una barra |
| `EndPlate` | Placa contra la cara de una pieza, en el extremo de una barra que se corta a ella |
| `Bolts` | Pernos a través de dos o más piezas paralelas en contacto. Pueden atravesar un tubo de lado a lado; con `shear`, `tension` y `phi` son ciegos, con la resistencia de su fabricante |
| `Concrete` | Bloque de concreto contra una cara de una placa: f'c, espesor, bordes desde el centro de la placa (0: el concreto sigue), mortero, fricción, placa embebida a ras y placa de la otra cara (`far`). `held` dice si se apoya por detrás o por los lados |
| `Anchors` | Anclas de un bloque: varillas (`rod`), pernos de cabeza (`stud`) o pernos que lo atraviesan (`through`), en puntos medidos desde el centro de la placa. Con `shear` toman cortante |
| `Lug` | Llave de cortante bajo la placa, en u, en v o en cruz |
| `Weld` | Filetes, penetración completa (`size=0`) o parcial (`throat`), en los bordes de una pieza que tocan a otra, solo en el tramo que está sobre ella. También de borde con borde, sin filete. Las piezas pueden ser un perfil entero. `start` y `length` dan un filete parcial en cada borde. Con `flare` (SMAW, FCAW-G…) es la ranura acampanada de las esquinas de un HSS rectangular: la pieza es la cara del tubo y la garganta sale de la Tabla J2.2 con R = 2t |

Cada pared de un perfil es una pieza (`shapes.py`), con su nombre en los ejes de la barra:

| Perfil | Piezas |
|---|---|
| W, C, MC, I armada | `web`, `top`, `bottom` |
| WT, MT, ST | `flange`, `stem` |
| HSS redondo, Pipe | `face_0`, `face_45`… por su ángulo desde el eje y: un polígono de la misma área, con caras de 45 mm o menos y una hacia cada eje |
| HSS rectangular, cajón | `face_zp`, `face_zn`, `face_yp`, `face_yn` |
| L | `leg_z` (el ala larga), `leg_y` |
| 2L | `leg_z1`, `leg_y1` (lado +y), `leg_z2`, `leg_y2` (lado −y) |

Una sección con sus propias medidas se escribe como un nombre (`shapes.OWN`), en milímetros o, si termina en `in`, en
pulgadas. El proyecto guarda solo ese nombre; el formulario lo lee y lo escribe a partir de un campo por medida.

| Sección | Nombre |
|---|---|
| I armada: d, b_f, t_f, t_w | `PL600X200X20X12`, `PL24X8X3/4X1/2in` |
| I armada de alas distintas: d, b_1, t_1, b_2, t_2, t_w (1: ala +z) | `PI600X200X16X300X25X12` |
| Cajón de placas: d, b, t_1 (±z), t_2 (±y) | `BOX400X300X20X16` |
| Tubo rectangular, cuadrado y redondo | `RHS200X100X8`, `SHS150X8`, `CHS168.3X8` |
| Canal: d, b_f, t_f, t_w | `U200X75X11X8` |
| Ángulo y ángulo doble: ala en z, ala en y, t; siempre con su unidad | `L100X75X8mm`, `2L100X75X8mm` |
| T: d, b_f, t_f, t_w | `T200X200X16X10` |

Una sección propia con las medidas de una del catálogo da las mismas paredes, y por eso el mismo modelo
(`tests/test_free_joint_shapes.py`). El espesor de un tubo es el de diseño. Las soldaduras entre las placas de una sección armada no
se modelan ni se verifican.

Con `reference="back"` la barra se coloca por el talón del ángulo o la espalda del canal, y las piezas medidas en
sus ejes, también; las fuerzas actúan siempre en el centroide. `resolve(nudo)` da la
lista de piezas con contorno, agujeros, espesor, ejes y material, y rechaza un perno que cae fuera
de una pieza, una soldadura que no toca nada y las piezas sueltas. `to_dict` y `from_dict` guardan
y leen el nudo.

```python
from openfemconex.free_joint import Forces, solve

malla, resultado = solve(nudo, [Forces("viga", Vz=-200e3, position=250.0)], "carpeta")
```

Cada barra dice qué fuerzas transmite (`carries`); en las demás direcciones su extremo queda
sujeto. Una barra comprimida tampoco se desplaza de lado en el plano en el que su combinación no trae cortante ni
momento: ahí la sostiene el resto de la estructura. La excepción es un nudo que solo sostiene el concreto: si las demás barras
empujan en ese plano, su extremo queda libre para que el cortante llegue a las anclas. Una barra con `supported=True` sostiene el nudo. Las cargas se dan en la sección
`position` y pasan al extremo con el momento que les corresponde. Unidades: N, mm, MPa.

## Modelo

| Tema | Criterio |
|---|---|
| Piezas | Sólidos C3D8I con sus agujeros, sin los filetes de laminación de los perfiles y con las esquinas vivas: un HSS queda con cerca de 3.5 % más de área |
| Acero | Elastoplástico, con 0.9 F_y (LRFD) o F_y/1.67 (ASD) y 0.9 E; `method=None` usa los valores nominales y `yield_scale` fija otra fluencia sin reducir la rigidez. Las barras quedan elásticas a más de su peralte del nudo |
| Pernos a corte | Un bloque por plano de corte con la ley del Manual Parte 7, la misma de la placa simple |
| Rellenos | Una placa suelta, sin soldar y siempre entre las mismas dos piezas (`Resolved.fillers`), no recibe aplastamiento: el perno se apoya en las otras dos. Sus planos de corte se reparten la deformación de uno, y con más de 1/4 in la resistencia del perno baja como en §J5.2. Un relleno soldado es una placa más |
| Pernos a tracción | Cuatro resortes a 0.4 d del eje, con E·A sobre el agarre, que solo tiran y ceden al llegar a F_nt·A_b (con φ u Ω). Sin pretensión |
| Filetes | Dos filas de bloques sobre el pie del filete (a 0.25 y 0.75 del cateto) con la curva carga-deformación del Manual Parte 8 para θ = 0. En la pieza, el pie sigue el giro de todo su espesor. Cada tramo se compara con §J2.4 según el ángulo de su fuerza |
| Penetración completa | Unión rígida |
| Penetración parcial | Bloques en la garganta. Se compara con la Tabla J2.5, 0.60 F_EXX·E en cualquier dirección. De borde con borde, la compresión pasa también por contacto |
| Pernos pasantes de un tubo | Un plano de corte en cada pared; la tracción une la primera pieza con la última y no aprieta el tubo |
| Contacto | Sin fricción, entre todas las caras que se tocan (`Resolved.touching`) y en los bordes sin soldar que llegan a una cara (`Resolved.bearing`) |
| Geometría | Grandes desplazamientos, sin imperfecciones iniciales |

El apoyo de la cabeza y el pie del filete no son detalles menores: con el filete en la cara del
alma y el perno en su eje, el modelo del ensayo WT1 da 97 kN con 1.5 mm de separación en vez de 109 kN.

### Concreto

`free_joint/concrete.py` coloca el bloque, las anclas y la llave desde los ejes de la placa, y `concrete_mesh.py` lo malla:

| Tema | Criterio |
|---|---|
| Bloque | Sólidos C3D8I elásticos con E_c = 4700 √f'c, sin fisuras ni refuerzo. Hasta los bordes dados o, si no hay, hasta donde deja de influir |
| Apoyo de la placa | Contacto que solo empuja. El mortero es una capa del mismo material |
| Anclas | Cuatro resortes que solo tiran, de la arandela a un disco de concreto en la cabeza, con E·A y su largo, sin adherencia. Elásticos en el diseño, porque ACI 318-19 no los deja llegar a la fluencia; en las curvas ceden en F_y y llegan a F_u con 10 % |
| Cortante | Un camino por dirección: las anclas que lo toman, la llave o la fricción. Nunca se suman. Un perno de cabeza sigue la ley de Ollgaard, Slutter y Fisher (1971); una varilla o un perno pasante es una barra empotrada en los dos extremos a través del mortero y media placa |
| Pernos pasantes | Resortes entre las dos placas; el concreto se apoya por sus lados |

### Pandeo

`free_joint/buckling.py` agrega un análisis lineal de estabilidad (`*BUCKLE`) después de la solución de cada
combinación: material elástico, los contactos cerrados y los pernos tensos de esa solución, y nada en los
abiertos. Toma el menor factor α positivo de los cuatro primeros modos; uno negativo corresponde a las cargas en
el sentido contrario. La pieza que se pandea es la que más se separa de su plano en ese modo.

- Con α ≥ 15 no se hace nada más. A esa carga la curvatura crecería un 7 %, y una placa que fluye con α = 15 tiene
  L_c/r = 20, menos que el 25 hasta el que AISC 360-22 §J4.4 usa la fluencia.
- Con α < 15 el nudo se vuelve a resolver con una curvatura inicial en la forma del modo, de 1/200 del lado menor de
  la pieza y al menos 1 mm, hacia el lado al que ya se mueve. Es la de EN 1993-1-5 Tabla C.2 para un panel; AISC
  no da una para las placas de una conexión. Todas las verificaciones salen de esa solución. Con ASD la
  rigidez de esa solución se divide entre 1.6, porque sus efectos de segundo orden se dan a la carga de servicio.
- Las curvas usan la curvatura de su propia carga.
- Una barra que fluye a propósito (AISC 341-22) no recibe curvatura: se piden doce modos y se usa el primero de otra pieza en el que
  las paredes de esa barra se mueven menos de la mitad. En PE-2, la viga con M_pr y una curvatura en su alma se quedaba en el 91 % de la carga;
  de eso responde el límite de ancho entre espesor de la viga y no la unión.

La verificación `free_joint.buckling.<pieza>` compara la carga con 0.877 α (Ec. E3-3), con φ = 0.90 u Ω = 1.67. Es
un límite superior.

### Paredes de tubos y ángulos, por fórmula

`free_joint_walls.py` verifica dos cosas que el modelo ya incluye, porque la norma puede dar menos:

- `free_joint.wall_yield.<pared>|<barra o placa>`: líneas de fluencia de la pared (Guía de Diseño 24, Tablas 9-2 y
  10-2), con la huella de lo soldado, la fuerza y los momentos de sus filetes en el modelo y Q_f con el esfuerzo del
  tubo por estática. En dos ramas de un nudo en K con separación, la parte equilibrada usa la Ec. K3-7 de AISC
  360-22 con φ = 0.90. Se aplica con β ≤ 0.85 y filetes. El reporte nombra las paredes que quedan fuera.
- En un tubo redondo, `free_joint.wall_yield` usa las Ec. K3-2 a K3-4, K4-1, K4-3 y K4-5 para ramas redondas y la Tabla
  K2.1 para placas, y `free_joint.wall_punching`, la Ec. K3-1. Las fuerzas de las caras de una rama se suman.
- `free_joint.prying.<grupos>`: tracción con palanca de los pernos de un par de ángulos a su apoyo (Manual, Parte
  9), con la fuerza que tira de la placa que va entre ellos repartida entre los pernos.

### Diseño sísmico

`free_joint_seismic.py` parte del papel de cada barra (`seismic` en su fila) y no de un sistema para todo el nudo:

| Papel | Combinaciones | Requisitos |
|---|---|---|
| `OCBF`, `SCBF` | Con Ω0, limitada a la resistencia esperada (F1.6a) y, en una V, la viga con 0.3 P_n (F1.4a); los dos análisis de F2.3 | Tabla D1.1a; F1.5b en una V; en un SCBF, KL/r, área neta de un tubo ranurado, holgura y filetes de la cartela |
| `collector` | Su N toma el cambio de fuerza de los arriostres, para que la barra que sostiene el nudo conserve su reacción | — |
| `IMF`, `SMF` | M_pr = C_pr R_y F_y Z_e en la rótula, con 2 M_pr/L_h más la gravedad, hacia los dos lados (AISC 358-22 §2.4) | Tabla D1.1b de viga y columna; en un SMF, columna fuerte (E3.4a) y zona de panel (E3.6e); deriva, con la curva |
| `SFRS`, `SMF_column` | D2.5b, D2.5c y, con pernos en un SMF, E3.6g | Altura del empalme (D2.5a), garganta de las ranuras, doble tracción en las de penetración parcial |
| `SMF_splice` | R_y F_y Z de la viga | Zona protegida |

- **Acero esperado.** `free_joint/steels.py` da un acero con R_y F_y y R_t F_u (Tabla A3.2) a la barra que fluye, sin φ y con
  endurecimiento hasta F_u con 5 % de deformación, y su deformación plástica no es una verificación. Sin endurecimiento
  no habría equilibrio, porque la carga es igual a la fluencia.
- **Máximo de la barra.** Con M_pr las alas ya se pandean y la viga llega a su máximo cerca de esa carga; una solución con fuerzas
  impuestas no pasa de ahí. Si el modelo se detiene con al menos el 98 % y la mayor deformación plástica está en la barra que fluye,
  se acepta (`free_joint_checks.delivered`) y el reporte lo dice. Las fuerzas quedan hasta un 2 % por debajo de las pedidas.
- **Propiedades de la barra.** A, Z, r y h/t_w salen de la tabla de AISC, que incluye los filetes de laminación y las esquinas de un
  tubo. En una sección con medidas propias salen de sus paredes.
- **Conexión precalificada** (`prequalified`). Las combinaciones con la rótula usan φ_d = 1.00 en lo que fluye y φ_n = 0.90 en lo que se rompe
  (AISC 358-22 §2.4.1). Sin esa casilla quedan los factores de AISC 360-22.
- **Anclas** (`Concrete.seismic`). Donde el sismo pasa del 20 % de una fuerza, 0.75 en las resistencias del concreto en tracción (ACI 318-19
  §17.10.5.4). `overstrength`: fuerzas con Ω0. `ductile`: el acero antes que el concreto y ocho diámetros de longitud libre.
- **Deriva.** La curva es de una carga en un solo sentido, y a su giro se suma el elástico de media luz de la viga, no el de la columna.

### Desde el catálogo

El paquete `free_joint_catalog` escribe una conexión del catálogo como nudo libre: `rebuild` da las piezas y
`convert`, las filas que el usuario edita, los casos y las combinaciones. Cada módulo trae una familia. La
excepción `NotYet` dice por qué una conexión no se puede convertir y `Conversion.notes`, qué se queda fuera.
`Conversion.seismic` lleva el papel sísmico de cada barra. Quedan fuera los límites de medidas de AISC 358, la rotación de F2.6b y el
diseño de los anclajes por lo que entrega la viga o la fluencia de la placa.

| Familia | Se convierte | Todavía no |
|---|---|---|
| Corte simple | Placa, placa pasante, uno o dos ángulos, placa de extremo, asientos y placas dobladas, sobre W o HSS; ángulos soldados a las esquinas del tubo | — |
| Momento | Placa de extremo, CJP, WUF-W, RBS y placas de ala, contra el ala o el alma de la columna. A una columna HSS: diafragma exterior o interior, alas soldadas a la cara, placa pasante y WT, de uno o dos lados y con el tubo que termina arriba | Placa de extremo contra el alma |
| Empalmes W, L y HSS | Con cubreplacas, a tope, placa de extremo, bridas y ángulos; tubos redondos; pernos pasantes y ciegos; una o dos placas pasantes | Un solo ángulo de alas desiguales |
| Columna sobre viga y viga sobre columna | Con placa, W o HSS; viga inclinada, de altura variable y acartelada | Ala superior inclinada, columna inclinada hacia el lado de la viga |
| Nudos y apoyos de armadura | Tubo con tubo, cartela sobre 2L, T o HSS, apoyo en una columna W o HSS o en concreto; placa que atraviesa el tubo; apoyo y empalme con cartela | Asiento deslizante sobre acero, relleno soldado |
| Arriostres y chevrón | HSS rectangulares y redondos, L, 2L y W, soldados o empernados; momento en el alma de la columna; cartela en la cara o pasante en una columna HSS | Refuerzos de un arriostre de ángulos, pares de ángulos en el alma de un W |
| Placa base | Columna W, armada, HSS o cruciforme, vertical o inclinada; varillas, llave, pedestal, rigidizadores y arriostres | Rigidizadores en las esquinas de un tubo rectangular, refuerzos de un arriostre de ángulos |
| Pernos pasantes y placa embebida | Una viga con placa posterior o dos vigas opuestas; placa simple sobre pernos de cabeza | — |

## Validación

Los tres primeros casos arman por piezas una conexión que el programa ya resuelve y usan sus mismas
cargas y resistencias. "Actual" es el modelo de la conexión del catálogo.

| Caso | Resultado | Actual | Nudo libre | Diferencia |
|---|---|---|---|---|
| Placa simple CS-1 (W16X50 a W14X90, 4 pernos de 3/4 in), V = 220.6 kN | Fuerza por perno | 54.6 a 55.9 kN | 55.1 a 55.3 kN | 1 % |
| | Momento en la soldadura con 0.06 rad, agujeros sin holgura | 42.1 kN·m | 41.7 kN·m | −1 % |
| | Tracción de la soldadura, media en un décimo de su largo | 1711 N/mm | 1334 a 1392 N/mm | −20 % |
| Placa de extremo 4E (W21X55 a W14X109), M = 681 kN·m, viga elástica | Pernos de la fila interior | 382 kN | 357 kN | −7 % |
| | Pernos de la fila exterior | 361 kN | 318 kN | −12 % |
| V invertida con dos W10X88 unidas por el alma con tees, ±667 kN | Fuerza por perno (dos planos) | 82.4 a 87.6 kN | 80.8 a 88.0 kN | 1 % |
| | Fuerza y momento en el borde de la cartela | 943.6 kN; 254.1 kN·m | 943.3 kN; 254.9 kN·m | 0.3 % |
| | Tracción de la soldadura, media en un décimo de su largo | 569 N/mm | 637 y 491 N/mm en sus dos extremos | +12 y −14 % |

Las diferencias mayores vienen de hipótesis distintas. Se comprobaron quitando la hipótesis o por equilibrio,
salvo la tracción de los pernos del asiento, que se indica al final:

- **Soldadura de la placa simple.** El modelo actual une el borde con resortes rígidos y el pico de
  la esquina no baja. Con filetes rígidos el nudo libre da 1693 N/mm (−1 %).
- **Pernos de la placa de extremo.** El modelo actual tira de la placa en el eje del perno. Aquí la
  fuerza se corre hacia el lado que se abre, lo que baja el efecto palanca. Con los resortes en el
  eje, la fila interior da 385 kN y la exterior 357 kN de media, y la suma difiere 0.2 %.
- **Soldadura de la cartela.** El caso es simétrico, así que los dos extremos deberían dar lo mismo.
  Su media, 564 N/mm, coincide con el modelo actual (−1 %): la dispersión es numérica, de las
  mallas que no coinciden en el extremo del borde. Las comprobaciones de soldadura no pueden usar el
  valor de un solo nodo.

En estos casos ningún perno llega a ceder a tracción.

**Ensayos.** T soldadas y apernadas de Girão Coelho, Bijlaard, Gresnigt y Simões da Silva,
"Experimental assessment of the behaviour of bolted T-stub connections made up of welded plates",
J. Constr. Steel Res. 60 (2004): dos T de placas de 10 mm con pernos 8.8. El modelo usa el acero de
las probetas (S355: curva medida simplificada; S690: valores medios publicados) y la resistencia
medida de los pernos. Se compara la carga máxima publicada con la del modelo en la misma
deformación, en los ensayos que llegaron a ella con unos 6 mm o menos:

| Ensayo | Acero, filete (garganta), pernos | Deformación | Ensayo | Modelo | Modelo/ensayo |
|---|---|---|---|---|---|
| WT1a | S355, 5 mm, 4 M12 | 6.2 mm | 158 kN | 143 kN | 0.90 |
| WT1d | igual | 4.5 mm | 150 kN | 136 kN | 0.91 |
| WT1e | igual | 5.0 mm | 168 kN | 139 kN | 0.83 |
| WT4Aa | S355, 5 mm, 4 M12, más largo | 5.4 mm | 216 kN | 204 kN | 0.95 |
| WT4Ab | igual | 4.3 mm | 207 kN | 197 kN | 0.95 |
| WT7_M12 | S355, 5 mm, 2 M12 | 4.9 mm | 101 kN | 100 kN | 0.99 |
| WT51a | S690, 5 mm, 4 M12 | 4.1 mm | 194 kN | 218 kN | 1.12 |
| WT51b | igual | 3.8 mm | 195 kN | 215 kN | 1.10 |
| WT57_M12 | S690, 5 mm, 2 M12 | 4.4 mm | 122 kN | 128 kN | 1.05 |
| WT57_M16 | S690, 5 mm, 2 M16 | 6.4 mm (modelo: 6 mm) | 174 kN | 196 kN | 1.13 |

- Media 0.99, de 0.83 a 1.13. Son los valores con el pie del filete que gira con todo el espesor de la pieza (fase 8). Antes giraba solo con su
  mitad exterior y la media era 0.94, de 0.77 a 1.08. Los demás números de esta sección, salvo la tabla de sólidos, son de antes de ese cambio.
- La rigidez inicial iba de 0.8 a 1.3 veces la del ensayo. Con el cambio, la de WT1 sube a 155 kN/mm: 5 % más que el más rígido de los ocho ensayos
  iguales (96 a 147) y casi la del modelo de sólidos de abajo, 154 kN/mm. Con 0.3 y 0.6 mm el núcleo da 41 y 78 kN, y los sólidos 40 y 75 kN.
- Donde manda la placa (S355) el modelo queda por debajo, del lado seguro. Donde mandan los pernos
  (S690) queda hasta 13 % por encima: en el modelo los pernos ceden, pero **no se rompen**. Las
  comprobaciones deben limitar su fuerza y su deformación.
- Con las filas del filete a 0.5 y 1.0 del cateto las cargas suben de 1 a 6 % (en los once casos
  calculados): no basta para llegar a los ensayos S355 y empeora los de S690. Se dejan a 0.25 y 0.75.
- Ensayos iguales también difieren: WT1d y WT1e, 12 % entre sí con casi la misma deformación.

**De dónde sale la diferencia con S355.** La misma T se resolvió aparte con el filete, el vástago y
la cabeza del perno como sólidos, con los mismos datos de la placa y sin nada del núcleo:

| Ensayo | Carga a 4 mm, sólidos | Núcleo | Carga a 6 mm, sólidos | Núcleo |
|---|---|---|---|---|
| WT1 (garganta 5 mm) | 127 kN | 134 kN | 134 kN | 143 kN |
| WT2A (3 mm) | 114 kN | 122 kN | 120 kN | 130 kN |
| WT2B (7 mm) | 140 kN | 152 kN | 148 kN | 162 kN |
| WT4A | 200 kN | 195 kN | 207 kN | 208 kN |
| WT51 (S690) | 216 kN | 217 kN | 219 kN | 227 kN |

A 4 y 6 mm el núcleo queda entre 2 % por debajo y 10 % por encima de los sólidos. Los sólidos tienen elementos de 3 mm (con otros
tamaños los sólidos de WT1 dan de 134 a 142 kN a 6 mm). Los sólidos también quedan bajo los ensayos
WT1, de 0.78 a 0.86, así que casi toda la diferencia viene de los datos y no de cómo el núcleo une
las piezas. Dos datos que la publicación no permite fijar la cubren:

| Modelo sólido de WT1, carga a 6 mm | |
|---|---|
| Cabeza de 19 mm, límites elásticos estáticos (los publicados) | 134 kN |
| Límites elásticos 25 MPa más altos, por la velocidad del ensayo | 141 kN |
| Apoyo de 24 mm, como el de una arandela | 152 kN |
| Las dos cosas | 159 kN |

Con las dos, los sólidos dan de 0.92 a 1.02 de los tres ensayos WT1 y de 1.03 a 1.08 de los WT4A.
Son hipótesis, no datos del ensayo; el núcleo no las usa y por eso queda del lado seguro con S355.

**Malla.**

| Caso | Resultado | Tamaño del elemento |
|---|---|---|
| Placa simple | Fuerza por perno | 55.1 a 55.3 kN con 25, 15 y 12 mm |
| | Deformación plástica de la placa | 0.18 % con 25 mm, 0.45 % con 12 mm |
| Placa de extremo | Pernos interior y exterior | 357 y 318 kN con 25 mm; 355 y 324 kN con 16 mm |
| T ensayada WT1 (pernos elásticos) | Carga con 1.5 mm | 109 kN con 10 mm, 106 kN con 6 mm |

Las fuerzas cambian menos de 3 % con la malla. La deformación plástica de un elemento sí depende de
ella, y por eso el límite de 5 % se compara con el promedio en un círculo de 12.5 mm de radio: con
mallas de 12 a 25 mm ese promedio cambia ±20 % en la placa de extremo y ±10 % en el alma de una viga
soldada. Un nudo de dos
arriostres tarda unos cuatro minutos con dos hilos.

**Uniones del catálogo rehechas como nudos libres.** Las mismas cargas en los dos modelos, con F_y
completo y la malla de 20 a 28 mm en el nudo libre.

| Unión | Resultado | Modelo actual | Nudo libre | Diferencia |
|---|---|---|---|---|
| Arriostre W10X88 en la unión viga-columna (AR-11), 400 kN | Pernos de los ángulos de la viga | 46.6 a 51.0 kN | 46.1 a 50.5 kN | −1 % |
| | Pernos de los ángulos de la cartela | 53.4, 58.1 y 63.0 kN | 52.9, 58.3 y 63.4 kN | 1 % |
| | Pernos de las tees | 47.4 a 54.7 kN | 47.4 a 56.0 kN | 4 % |
| | Fuerzas cartela-viga y cartela-columna | 115.4 y 82.4 kN | 115.3 y 84.2 kN | 2 % |
| Viga continua sobre columna (VSC-5) | Tracción de los cuatro pernos | 77.6 kN | 74.3 kN | −4 % |
| | Cortante por perno | 11.4 a 18.2 kN | 12.1 a 19.9 kN | −5 a +9 % |
| Empalme con placas soldadas (EV-3) | Fuerza de la placa de ala | 803 kN | 782 kN | −3 % |
| | Pernos del alma, lado menos cargado | 50.5 a 52.7 kN | 50.8 a 53.0 kN | 1 % |
| | Pernos del alma, lado más cargado | 55.2 a 65.9 kN | 61.4 a 83.6 kN | +11 a +27 % |
| Empalme con placas empernadas (EV-1) | Pernos de las alas | 98.4 a 103.4 kN | 100.6 a 110.2 kN | +2 a +7 % |
| | Pernos del alma, lado menos cargado | 45.9 a 51.1 kN | 40.2 a 52.8 kN | −12 a +3 % |
| | Pernos del alma, lado más cargado | 55.8 a 85.8 kN | 50.4 a 85.8 kN | −10 a 0 % |
| Momento con placas de ala empernadas (MS-5) | Fuerza de la placa de ala | 950 kN | 943 kN | −1 % |
| | Pernos del ala | 62.7 a 79.7 kN | 65.0 a 73.1 kN | −9 a +5 % |
| | Pernos del alma | 11.8 a 27.2 kN | 14.4 a 35.2 kN | +22 a +51 % |
| Momento con placas de ala soldadas (MS-4) | Fuerza de la placa de ala | 690 y 684 kN | 681 y 679 kN | −1 % |
| | Pernos del alma | 21.4 a 25.3 kN | 31.6 a 40.0 kN | +48 a +73 % |
| Momento con alas soldadas a penetración completa (MS-1) | Pernos del alma | 36.5 a 37.0 kN | 29.1 a 29.4 kN | −20 % |

MS-5 llevaba entonces filetes de 1/2 in de las placas de ala a la columna; el ejemplo tiene ahora
penetración completa, que es lo que pide AISC 358-22 §7.4.2, y estos números son los de los filetes.

Las fuerzas principales coinciden dentro de 10 %. Difiere el cortante que toma el alma cuando las
alas también llevan parte de él, porque depende de la rigidez de cada camino:

- **Los filetes ceden.** En el catálogo son resortes rígidos; aquí siguen su curva
  carga-deformación. Si ceden los de las placas de ala, el alma toma más (MS-4, MS-5 y EV-3); si
  cede el de la placa del alma, toma menos (MS-1).
- **La malla.** La flexión local del ala junto a la columna pide elementos más finos. Con 10 mm y
  los filetes rígidos, como en el catálogo, los pernos de MS-4 suman 61.6 kN en vez de 69.6 kN
  (−11 %; −19 % con 20 mm) y los de MS-1, con un cuarto de la carga, 20.9 kN en vez de 23.2 kN
  (−10 %; −13 % con 20 mm). Los 12 mm que propone el programa quedan cerca de los 10 mm.
- **La curva de los pernos.** El catálogo usa solo su primera rigidez; aquí la curva completa. En
  EV-1 eso descarga el perno del centro del alma, el menos exigido.
- **Dos efectos que se restan.** En MS-1 el cortante solo carga los pernos y el momento solo los
  descarga, así que una diferencia pequeña en cada uno crece en la suma.

La fuerza de estos pernos es de 10 a 40 % de su resistencia en los dos modelos.

**Tubos y ángulos.** Las mismas cargas en los dos modelos, con F_y completo y la malla de 12 a 22 mm en el nudo
libre. En los nudos con cordón, sin la fuerza axial del cordón. Cada filete se compara con la misma media
que usa el modelo del catálogo.

| Unión | Resultado | Modelo actual | Nudo libre | Diferencia |
|---|---|---|---|---|
| Empalme de ángulos dobles con cuatro placas (EA-1), 421 kN | Pernos de las alas verticales | 33.3 a 33.8 kN | 32.3 a 32.7 kN | −3 % |
| | Pernos de las alas horizontales | 27.7 a 28.2 kN | 28.2 a 28.6 kN | 2 % |
| | Alargamiento | 2.39 mm | 2.57 mm | 8 % |
| Empalme de HSS6X6X3/8 con bridas (ET-3), N = 496 kN y M = 10 kN·m | Tracción de los pernos más cargados | 108.0 kN | 94.5 y 96.2 kN | −12 % |
| | Los demás | 66.0 a 100.2 kN | 55.2 a 88.9 kN | −11 a −16 % |
| Nudo en T de HSS (NA-3), N = 152 kN y M = 6.8 kN·m | Filete, media del peor cuarto del pie | 589 N/mm | 576 N/mm | −2 % |
| | Hundimiento del pie | 0.32 mm | 0.48 mm | +51 % |
| | Con el doble de carga: filete | 1202 N/mm | 1187 N/mm | −1 % |
| | Carga máxima | 2.28 veces | 2.20 veces | −4 % |
| Nudo en K de HSS (NA-1), ±320 kN | Filete, media del peor cuarto del pie | 846 y 857 N/mm | 701 y 683 N/mm | −17 y −20 % |
| | Hundimiento del pie | 0.61 y 0.59 mm | 0.81 y 0.76 mm | +33 y +28 % |
| Nudo de armadura soldado (NC-1), ±152 kN | Filetes de las diagonales | 319 y 310 N/mm | 341 y 339 N/mm | 7 y 9 % |
| | Filetes del cordón | 283 N/mm | 285 N/mm | 1 % |
| Nudo de armadura empernado (NC-2), ±152 kN | Pernos de las diagonales | 36.5 a 41.0 kN | 37.4 a 43.8 kN | 2 a 7 % |
| | Pernos del cordón | 32.2 a 43.0 kN | 32.2 a 44.8 kN | 4 % |
| Doble ángulo empernado (corte), 1004 kN | Pernos a la columna, cortante | 64.8 a 66.6 kN | 64.1 a 65.7 kN | −1 a −3 % |
| | Pernos del alma de la viga, dos planos | 123.9 a 127.1 kN | 123.8 a 127.6 kN | 0 % |
| | Tracción de los 16 pernos a la columna, suma | 690 kN | 529 kN | −23 % |
| | Perno más traccionado | 77.1 kN | 73.3 kN | −5 % |
| Asiento sin rigidizar (corte), 243.8 kN | Pernos del asiento a la columna, cortante | 55.8 y 56.9 kN | 55.1 a 56.6 kN | −1 a 0 % |
| | Pernos del ángulo superior a la columna, tracción | 32.8 kN | 28.3 y 34.2 kN | −14 y +4 % (media −5 %) |
| | Pernos del ángulo superior a la columna, cortante | 9.6 kN | 10.1 y 10.4 kN | +7 % |
| | Pernos del asiento a la columna, tracción | 40.6 y 11.2 kN | 20.8 a 25.1 y 6.2 a 7.5 kN | ver abajo |
| Arriostres de ángulos dobles en la unión viga-columna (AR-5), ±300 kN | Pernos de los arriostres | 76.2 a 81.3 kN | 74.8 a 80.8 kN | −2 a −1 % |
| | Pernos del alma de la viga | 32.4 a 41.4 kN | 32.0 a 41.4 kN | −1 a +1 % |
| | Pernos de los ángulos a la cartela | 37.4, 51.7 y 73.8 kN | 37.8, 52.2 y 74.4 kN | 1 % |
| | Fuerza cartela superior-viga | 153.2 kN | 152.8 kN | 0 % |
| | Tracción de los pernos a la columna | 45.6, 34.8 y 27.8 kN | 33.5, 27.1 y 21.1 kN | −22 a −27 % |
| Arriostre HSS5X5 ranurado en la unión viga-columna (AR-1), 300 kN | Pernos de la viga | 33.9 a 36.6 kN | 32.1 a 36.2 kN | −5 a −1 % |
| | Pernos de la cartela | 37.8, 42.4 y 47.2 kN | 37.3, 42.8 y 48.4 kN | −1 a +3 % |
| | Fuerzas cartela-viga y cartela-columna | 188.9 y 127.0 kN | 186.1 y 128.0 kN | −1 y +1 % |

Las diferencias mayores vienen de hipótesis distintas. Se comprobaron quitando la hipótesis o por equilibrio,
salvo la tracción de los pernos del asiento, que se indica al final:

- **Filetes de los nudos HSS.** En el catálogo la diagonal comparte sus nudos con el cordón y el filete es una
  cuña maciza. Aquí la diagonal solo se une por su filete, que está fuera de la pared y cede: el pie se mueve
  más y la fuerza de las esquinas se reparte. Con el pie unido al cordón, el nudo libre da 0.32 mm en NA-3
  (+1 %) y 0.60 y 0.57 mm en NA-1 (−1 y −5 %). Con filetes rígidos, NA-1 da 834 y 914 N/mm (−1 y +7 %).
- **Pernos de las bridas.** El catálogo pone un bloque rígido del ancho del agujero en cada perno, que aumenta el
  efecto de palanca; aquí está el agujero. Si el bloque se reduce a una línea, el modelo del catálogo da 100
  a 105 kN en los pernos más cargados. Con los resortes en su eje, el nudo libre da 97 y 99 kN.
- **Cortante de los pernos del doble ángulo.** El catálogo calcula la fuerza de cada perno con la fórmula de la
  norma y no con la rigidez por tramos que usa su modelo. Por eso los pernos a la columna suman 1048 kN,
  con 1004 kN aplicados.
- **Momento en la cara de la columna.** Los dos modelos se resolvieron con el del equilibrio, que el catálogo toma
  desde la corrección de sus modelos de corte con pernos a la columna: 14.2 kN·m en el asiento y
  92.3 kN·m en el doble ángulo.
- **Tracción de los pernos en el ala de un ángulo.** Aquí el perno tira en cuatro puntos bajo su cabeza; en
  el catálogo, en su eje. Con los resortes en el eje, la tracción sube 25 % en un modelo pequeño de un
  ángulo de AR-5 y 35 % en el ángulo superior del asiento, y la suma del doble ángulo pasa a 702 kN (+2 %).
- **Tracción de los pernos del asiento, sin causa aislada.** El catálogo da 104 kN en los cuatro y el nudo libre, unos
  60 kN. Con los resortes en el eje, el más cargado sube de 25 a 32 kN: explica una parte. En los
  dos modelos la relación queda por debajo de 0.33.
- **La verificación de los filetes es más exigente en los tubos.** El nudo libre comprueba el peor décimo de cada
  borde, y el catálogo la media de un cuarto del pie. En una esquina de un tubo el
  décimo llega a dar más del doble.

**Frente a las fórmulas.** Mayor relación demanda/resistencia de cada unión: las fórmulas del catálogo y todas las
verificaciones del nudo libre, con la misma carga.

| Unión | Fórmulas | Nudo libre | Qué gobierna en el nudo libre |
|---|---|---|---|
| DA | 0.80 | 1.14 | Tracción con cortante de los pernos a la columna |
| NA-3 | 0.62 | 0.85 | Filete |
| NA-1 | 0.45 | 0.75 | Filete |
| ET-3 | 0.78 | 0.86 | Filete |
| AR-5 | 0.32 | 0.59 | Desgarro en la cartela |
| NC-1 | 0.31 | 0.35 | Filete |
| NC-2 | 0.27 | 0.34 | Desgarro en la cartela |
| EA-1 | 0.64 | 0.62 | Bloque de cortante |
| SE | 0.61 | 0.57 | Cortante de los pernos del asiento |
| AR-1 | 0.53 | 0.36 | Filete |

El nudo libre no siempre es el más exigente en cada estado límite:

- **Pared de un tubo.** El hundimiento queda en 0.21 (NA-1) y 0.11 (NA-3) de su límite, y las fórmulas de la
  pared dan 0.45 y 0.62. Por eso el nudo libre también verifica esas fórmulas (arriba). En NA-3 el modelo aguanta 2.20 veces la carga y la fórmula, 1.62.
- **Tracción de pernos en ángulos con palanca.** En AR-5 la relación es 0.19 y la fórmula da 0.29, porque reduce la
  resistencia por la flexión del ángulo. También se verifica.
- **Placa simple.** En AR-1 la fórmula carga los pernos con una excentricidad de cálculo, 0.53; el modelo da 0.36.

**Conexiones convertidas desde el catálogo.** Los ejemplos se convirtieron con `free_joint_catalog`, sin tocar nada más, y
se resolvieron con la malla rápida en los dos modelos. Aquí el nudo libre va completo: acero reducido, curvatura
inicial si α < 15 y todas las verificaciones. Las dos últimas columnas son la mayor relación
demanda/resistencia: las fórmulas del catálogo y el nudo libre, con lo que lo gobierna.

| Unión | Resultado | Modelo actual | Nudo libre | Fórmulas | Nudo libre |
|---|---|---|---|---|---|
| Placa simple CS-1 | Fuerza por perno | 54.7 a 55.8 kN | 55.1 a 55.2 kN | 0.85 | 1.00 (desgarro) |
| Asiento, 243.8 kN | Pernos del asiento, cortante | 55.8 y 56.9 kN | 53.6 a 57.5 kN | 0.61 | 0.99 (ala de la viga) |
| Arriostres HSS en la unión viga-columna, AR-1 | Pernos de la viga | 65.6 a 67.9 kN | 65.2 a 68.0 kN | 0.75 | 0.67 (filete) |
| | Pernos de la cartela | 67.7, 72.4 y 76.8 kN | 66.6, 72.3 y 78.0 kN | | |
| | Fuerza cartela-viga | 85.4 y 145.1 kN | 86.7 y 143.7 kN | | |
| Chevrón CH-1 | Fuerzas del borde de la cartela | 933.4 y 110.3 kN | 933.4 y 110.3 kN | 0.60 | 0.68 (filete) |
| Empalme de ángulos EA-1 | Pernos de las alas verticales | 33.3 a 33.8 kN | 32.4 a 32.8 kN | 0.64 | 0.62 (bloque de cortante) |
| | Pernos de las alas horizontales | 28.0 a 28.2 kN | 28.1 a 28.5 kN | | |
| Empalme de HSS con bridas ET-3 | Tracción de los pernos más cargados | 104.5 kN | 93.2 y 96.3 kN | 0.78 | 0.83 (filete) |
| Momento soldado MS-1 | Pernos del alma | 35.2 a 35.6 kN | 30.1 a 31.1 kN | 0.64 | 0.40 (filete) |
| Momento con placa de extremo PE-1, con 1.4D | Pernos del lado de tracción | 138.4 a 145.3 kN | 125.4 a 136.1 kN | — | 0.29 (pernos) |
| Nudo en K de HSS NA-1 | Filete, media del peor cuarto | 878 y 835 N/mm | ver tabla anterior | 0.45 | 0.81 (filete) |
| | Fluencia de la pared, por fórmula | 0.45 | 0.44 | | |
| Nudo en T de HSS NA-3 | Fluencia de la pared, por fórmula | 0.62 | 0.62 | 0.62 | 0.62 (pared) |
| Nudo en X de HSS NA-4 | Filete, media del costado más cargado | 518 N/mm | 573 N/mm | 0.45 | 0.56 (filete) |
| | Fluencia de la pared, por fórmula | 0.45 | 0.42 | | |
| Nudo con cartela sobre HSS NC-5 | Fuerza de la cartela en el cordón | 214.9 kN | 215.0 kN | 0.39 | 0.44 (filete) |
| | Hundimiento de la cara | 1.25 mm | 1.0 mm | | |
| Nudo con cartela sobre 2L NC-1 | Filetes de las diagonales | 326 y 316 N/mm | 341 y 339 N/mm | 0.40 | 0.38 (filete) |
| Columna sobre viga CV-1 | Filete, recta de cada pared | 1060 N/mm | 1125 N/mm | 0.73 | 0.85 (filete) |
| | Pernos, cortante medio | 14.2 kN | 14.1 kN | | |
| Viga sobre columna VSC-1 | Filete, tracción | 571 N/mm (pico) | 579 N/mm (peor décimo) | 0.86 | 0.79 (filete) |
| | Tracción de los pernos | 65.6 kN | 40.6 kN | | |
| Apoyo de armadura AA-3, antes de la curvatura | Tracción del perno más cargado | 90.4 kN | 83.4 kN | 0.23 | 0.49 (filete) |
| | Cortante de los pernos de arriba | 22.5 y 13.5 kN | 38.3 y 21.2 kN | | |

Lo que pasa de 10 %:

- **Pernos de VSC-1.** El catálogo une cada perno a todos los nodos de su agujero, un bloque rígido que casi duplica
  la palanca de una placa de 12.7 mm: la fórmula sin palanca da 33.7 kN. Con el bloque reducido a una línea, el
  modelo del catálogo da 50.8 kN, y el nudo libre, con los resortes en el eje del perno, 49.4 kN.
- **Pernos de ET-3, PE-1 y MS-1, hundimiento de NA-4 y de NC-5.** Las causas de las tablas anteriores: el mismo
  bloque en las bridas y la posición de la fuerza bajo la cabeza en la placa de extremo;
  los filetes que ceden y la malla en MS-1; y en los tubos el filete, que ensancha la huella de una cartela
  y deja que se mueva el pie de una rama. En NA-4 el pie se hunde 0.92 mm y en el catálogo 0.46 mm; con penetración
  completa, 0.56 mm, y el nudo libre usa además 0.9 E.
- **Cortante de los pernos de AA-3.** El catálogo empotra el tramo de columna y el nudo libre lo articula, así que la
  columna se flexiona entre los dos cordones y los pernos la siguen. Con los extremos empotrados, el nudo libre da
  20.3 y 11.5 kN. En los dos modelos el cortante no pasa de 0.18 de la resistencia.
- **Desgarro en CS-1.** El nudo libre comprueba cada perno por separado. La fórmula suma la resistencia de los
  pernos del grupo (§J3.7, nota), y el perno del borde puede pasar algo de carga a los demás.
- **Ala de la viga en el asiento.** El catálogo usa F_y completo y el nudo libre, 0.9 F_y. La deformación plástica
  llega a 4.95 % junto al apoyo. Es la zona que la norma cubre con la fluencia y el
  pandeo local del alma.
- **Filetes.** El nudo libre comprueba el peor décimo de cada borde; el catálogo, la recta o la media de un tramo mayor.

La comparación encontró y corrigió cuatro cosas del nudo libre: las alas de un W solo llevaban filete por fuera,
el extremo de una columna no podía apoyar por contacto además de su filete (`Weld.bearing`), las barras
comprimidas se desplazaban de lado sin carga en ese plano, y una placa simple convertida llevaba el cortante a
media distancia entre la soldadura y los pernos.

**Fase 6: tubos redondos, T, altura variable, ranuras a tope y pernos pasantes.** Con el mismo procedimiento y la
combinación más exigente de cada ejemplo. La última columna son las relaciones demanda/resistencia: las fórmulas del
catálogo y el nudo libre, con lo que lo gobierna.

| Unión | Resultado | Modelo actual | Nudo libre | Fórmulas → nudo libre |
|---|---|---|---|---|
| Momento con RBS, MS-3 | Perno del alma más cargado | 30.8 kN | 31.0 kN | 1.00 (radio del agujero de acceso) → 0.29 (pernos) |
| | Filete de la placa del alma | 365 N/mm | 384 N/mm | |
| Viga de altura variable, VSC-7 | Cortante de los pernos | 16.6 a 21.3 kN | 18.7 a 21.0 kN | 0.86 → 1.00 (filete del rigidizador) |
| | Tracción del perno más cargado | 24.2 kN; 2.6 kN sin la fuerza de arriostramiento | 4.2 kN | |
| Viga acartelada, VSC-8 | Filete de los rigidizadores al ala | 0.90 por fórmula | 1.01 | 0.92 → 1.01 (filete del rigidizador) |
| Nudo en K de HSS redondo, NA-5 | Filete, por cuartos | 834 y 754 N/mm | 977 y 862 N/mm (peor décimo) | 0.94 (filete) → 0.63 (pared) |
| | Punzonamiento de la pared, por fórmula | 0.249 | 0.249 | |
| | Fluencia de la pared, por fórmula | 0.59 | 0.61 a 0.63 | |
| Cartela sobre cordón WT, NC-3 | Filete de la diagonal | 322 N/mm | 337 N/mm | 0.35 → 0.34 (filete) |
| Columna W a tope con penetración parcial, EC-2 | Fuerza del ala en tracción | 211.4 kN | 212.6 kN | 1.00 (garganta mínima) → 1.00 (la misma) |
| HSS a tope, ET-4 | Deformación plástica | Ninguna | Ninguna | 0.53 (sección del tubo) → 0.04 (pandeo) |
| HSS con cubreplacas y pernos pasantes, ET-7 | Cortante del perno más cargado | 60.2 kN | 54.3 kN | 0.88 (cubreplaca) → 0.68 (pernos) |
| HSS redondo con bridas, ET-1 | Tracción del perno más cargado | 165 kN | 117 kN | 0.94 (pernos) → 0.65 (pernos) |

- **Bridas redondas de ET-1: −29 %, sin explicar del todo.** El catálogo quita el centro de la brida y une el tubo a
  ella en la mitad de su pared. Con esas dos hipótesis el nudo libre da 133 kN, y el bloque rígido de cada agujero
  añade cerca de 4 %. No lo explican la malla, el acero, las capas de la placa ni el contacto. Sin contacto, los dos
  modelos dan la misma suma, 552 kN. Queda entre 15 y 20 % sin causa identificada. El nudo libre no tiene fórmula de palanca para bridas, así
  que aquí **da menos que la norma**. Una brida del catálogo se debe calcular con su tipo.
- **Cortante de ET-7: −10 %.** El catálogo usa resortes lineales, y aquí cada perno sigue su curva: los de las placas
  más cargadas ceden y pasan fuerza a las otras dos.
- **Tracción de los pernos de VSC-7.** El catálogo empuja el ala superior con la fuerza de arriostramiento del
  Apéndice 6, que un nudo convertido no trae. El aviso de la conversión lo dice. Sin esa fuerza el catálogo da 2.6 kN.
- **Filetes de NA-5.** El catálogo da la media del peor cuarto y el nudo libre, la del peor décimo.
- **Lo que gobierna por fórmula en MS-3, EC-2 y ET-4** son límites de detalle o de la barra. De ellos, el nudo libre solo
  comprueba la garganta mínima.

**Las uniones de acero que faltaban.** El mismo procedimiento, con la combinación más exigente de cada ejemplo. "Filetes
rígidos" repite el nudo libre sin que sus filetes cedan, que es la hipótesis del catálogo.

| Unión | Resultado | Modelo actual | Nudo libre | Con filetes rígidos |
|---|---|---|---|---|
| Viga a momento con placas de ala contra el alma de la columna, MS-6 | Pernos del alma, los dos extremos | 56.5 kN | 41.2 y 44.3 kN | 40.2 y 42.0 kN |
| | Filete de la placa del alma (relación) | 0.86 | 0.70 | |
| Arriostre con la viga soldada contra el alma de la columna, −378 kN | Pernos de la viga | 30.1 a 44.5 kN | 28.2 a 45.9 kN | 26.9 a 44.2 kN |
| | Filete de las placas de conexión (relación) | 1.04 | 0.54 | 1.05 |
| | Filete de la cartela a la viga (relación) | 0.80 | 0.66 | 0.77 |
| Cartela que atraviesa el cordón, NC-6 | Pernos de las diagonales | 37.5 a 39.0 kN | 37.3 a 38.7 kN | |
| | Filete de las diagonales (relación) | 0.42 | 0.47 | |
| | Fuerza de los filetes del cordón | 215 kN | 215 kN | |
| Cordón empalmado con placa, NC-1 | Pernos de la placa | 14.0 a 19.7 kN | 17.7 a 23.8 kN | 13.7 a 20.9 kN |
| | Filete del cordón (relación) | 0.59 | 0.60 | 0.98 |
| Apoyo de armadura sobre columna, NC-3 | Filete de la diagonal | 413 N/mm | 419 N/mm | 538 N/mm |
| | Filete del cordón | 292 N/mm | 257 N/mm | 279 N/mm |
| | Filete de la columna a su placa | 402 N/mm | 281 N/mm | 345 N/mm |
| Apoyo del cordón superior sobre una viga, NC-5 | Filete del cordón | 499 N/mm | 476 N/mm | |
| Apoyo contra el alma de la columna, NC-7 | Pernos a la columna | 14.2 a 15.4 kN | 14.1 a 15.2 kN | |
| | Filete de la cartela a la placa | 212 N/mm | 210 N/mm | |
| Viga inclinada sobre columna, VSC-6 | Cortante del perno más cargado | 28.2 kN | 25.6 kN | |
| Armadura sobre columna HSS con placas de 19 mm, AA-2 | Tracción del perno más cargado | 169 kN | 80 kN | |
| | Tracción de las dos filas de arriba, suma | 417 kN | 208 kN | |
| HSS con cubreplacas y pernos ciegos, ET-7 con una resistencia de fabricante supuesta | Cortante del perno más cargado | 62.2 kN | 59.1 kN | |

- **Los filetes que ceden explican casi todas las diferencias mayores.** El catálogo los modela como resortes rígidos. En el arriostre
  contra el alma y en la placa del cordón de NC-1, el nudo libre con filetes rígidos queda a 6 % o menos del catálogo en
  las piezas más cargadas. Con su curva, el extremo del filete se descarga y la otra vía toma más.
- **Pernos del alma de MS-6: −22 %, por su curva.** El catálogo los modela con su primera rigidez, lineal, y aquí ceden
  poco a poco. Con esa rigidez y los filetes rígidos, el nudo libre da 53.8 y 54.2 kN (−4 a −5 %). No influyen el contacto
  con el alma ni los filetes solos. En los dos modelos los pernos quedan por debajo de 0.55.
- **Filete de la columna en NC-3.** La mitad de la diferencia es por lo mismo. El resto es de cómo se lee: el catálogo toma el
  extremo de una recta ajustada y el nudo libre, la media del peor décimo. La fuerza total es la misma.
- **Tracción de los pernos de VSC-6.** 16.0 kN en el catálogo y 3.4 kN aquí: la fuerza de arriostramiento del
  Apéndice 6, como en VSC-7.
- **Tracción de los pernos de AA-2: −53 %, sin explicar del todo.** El cordón tira con 121 kN y lo demás es palanca. El bloque
  rígido que el catálogo pone en cada agujero explica una parte: reducido a una línea, su modelo baja de 169 a 129 kN. No influyen
  la barra rígida (134 kN sin ella), la fuerza de cierre del contacto (171 kN) ni la malla (igual con elementos de 30 mm a media
  carga). Una franja elástica de la placa, empotrada en la esquina del tubo y apoyada en su borde, da 1.6 veces la fuerza del
  cordón, 194 kN en las dos filas: el nudo libre queda 7 % por encima de esa cuenta y el catálogo, en más del doble. La fórmula da 22 kN por
  perno. En los dos modelos el perno queda por debajo de la mitad de su resistencia. **El catálogo es aquí el más exigente.**
- **El contacto del catálogo pegaba las placas con poca carga (corregido).** Resistía hasta 0.5 MPa de tracción, y AA-2 con un
  cuarto de la carga daba tracción nula en los pernos. Ahora resiste 0.02 MPa. Los valores del catálogo de esta página son
  anteriores a ese cambio.
- **Dos placas pasantes en cruz (K-1).** El catálogo no tiene modelo de esa unión. Cada placa toma la mitad de la fuerza,
  como en su fórmula: 136 kN de 272 kN.
- **Placa doblada: sin modelo en el catálogo, y el nudo libre es más exigente que la fórmula.** Con 355.7 kN, los pernos más cargados
  llevan 76.5 kN frente a 74 kN de promedio y las dos placas se reparten la carga 48 y 52 %, no 37.5 y 62.5 %. La fórmula del filete da
  0.78 en la placa más cargada. Con la fuerza y el momento en el plano que da el modelo, la misma fórmula da entre 0.77 y 0.79. Pero la
  carga también **separa la placa de la viga** (41 kN y un momento de 4.2 kN·m sobre el largo del filete), y la fórmula no lo
  cuenta. Con eso la resistencia llega a 0.89 y la deformación en la punta de los retornos junto al doblez pasa del
  límite (4.3). La ley del filete es la de θ = 0; con una resistencia 40 % mayor, propia de una carga transversal, la
  deformación baja a 1.9, todavía por encima. Por eso una placa doblada convertida puede no cumplir aunque su tipo
  del catálogo cumpla: hace falta un filete mayor. No hay ensayos ni otro modelo con qué contrastarlo.

**Fase 7: concreto.** Un ejemplo de cada tipo, con la combinación indicada. La última columna, como en la fase 6.

| Unión | Resultado | Modelo actual | Nudo libre | Fórmulas → nudo libre |
|---|---|---|---|---|
| Placa base de la Guía de Diseño 1, 3.ª ed., Ej. 4.7-11, LRFD-2 | Tracción de las dos anclas | 290.5 kN | 311.6 kN | 0.96 (espesor de la placa) → 1.33 (acero del ancla); 1.24 en el modelo actual |
| | Centro de la compresión | 173.2 mm | 170.4 mm | |
| Placa base con llave de cortante, LRFD-U | Tracción de las anclas | 121.3, 122.9, 41.5 y 39.9 kN | 122.2, 122.7, 39.8 y 39.1 kN | 0.93 (filete de la llave) → 0.96 (arrancamiento) |
| | Fuerza de la llave | 157.2 kN, y 6 kN por fricción | 163.7 kN | |
| | Filete de la columna, el mayor | 1607 N/mm (pico) | 652 N/mm (peor décimo) | |
| Placa base con dos arriostres, PB-A1, LRFD-1 | Compresión y su centro | 636.6 kN a 84.8 mm | 640.9 kN a 150.7 mm | 0.89 (flexión de la llave) → 0.89 (la misma) |
| | Fuerza de la llave | 240.0 kN, y 254.5 kN por fricción | 495.0 kN | |
| | Filetes de las cartelas a la columna, el mayor | 1995 N/mm (pico) | 756 N/mm (peor décimo) | |
| Viga a muro con pernos pasantes, PP-1, LRFD-2 | Tracción de los pernos de arriba | 94.0 y 105.6 kN | 96.1 y 106.2 kN | 0.77 (filete del alma) → 0.69 (fricción) |
| | Compresión contra el muro | 399 kN | 405 kN | |
| Dos vigas opuestas con pernos pasantes, PP-2, LRFD-2 | Tracción de los pernos de arriba | 69.6 y 72.1 kN | 71.2 y 70.9 kN | 0.77 (filete del alma) → 0.34 (cortante de los pernos) |
| | Compresión contra el muro | 283 kN | 284 kN | |
| | Cortante del perno más cargado | 32.5 kN | 47.6 kN | |
| Placa embebida con pernos de cabeza, PE-1, LRFD-2 | Pernos de la placa simple | 32.0 a 32.5 kN | 32.0 a 32.1 kN | 0.61 (interacción de los pernos de cabeza) → 0.70 (la misma) |
| | Tracción de los pernos de cabeza, por fila | 6.8, 20.4 kN | 6.8, 21.0 kN | |
| | Cortante del más cargado | 17.3 kN | 17.2 kN | |
| | Compresión contra el muro | 52.5 kN | 55.6 kN | |
| Apoyo de armadura sobre concreto, NC-4, LRFD-2 | Aplastamiento (relación) | 0.136 | 0.138 | 0.31 (cartela) → 0.32 (filete de la diagonal) |
| | Filete de la diagonal (relación) | 0.301 | 0.324 | |
| | Filete del cordón (relación) | 0.208 | 0.202 | |
| | Filete de la cartela a la placa | 125 N/mm (pico) | 48 N/mm (peor décimo) | |

PP-1 y PP-2 no llevan aquí el modelo de bielas y tirantes del muro ni la comprobación del filete del alma con la fluencia
de la viga: quedan en el catálogo. En PE-1 las posiciones son las de los planos; el catálogo pone además la placa en la
esquina de su tolerancia, y entonces su perno más cargado llega a 29.2 kN y la interacción, a 0.76. En NC-4, 0.74 es la flexión de las alas
de los ángulos, una fórmula que el nudo libre tampoco lleva.

Lo que pasa de 10 %:

- **Cortante de los pernos de PP-2: +46 %, por dónde se apoyan.** Los dos modelos usan el mismo resorte. El catálogo lo une a un
  solo nodo del concreto, que cede; el nudo libre lo reparte en un disco alrededor del perno, más rígido, y los pernos de arriba, que están
  en la zona sin comprimir, toman más. Unido a un solo nodo, el nudo libre da 31.5 kN (−3 %). Queda del lado seguro.
- **La llave de PB-A1.** El catálogo deja que la fricción tome la mitad del cortante. El nudo libre no la suma a la llave, que
  se queda con todo: es lo que pide la fórmula, y las relaciones de la llave (0.89) y de su filete (0.79) son las del catálogo. Como esa
  fuerza actúa más abajo que la fricción, el centro de la compresión se corre 66 mm.
- **Filetes de las placas base y del apoyo.** El catálogo da el pico de un filete rígido, que cae en una esquina. Aquí el filete cede y se lee el
  peor décimo de su largo.
- **Ancla de la Guía de Diseño 1.** La tracción pasa en 7 % la del modelo actual. En los dos el ancla no cumple con la palanca de la placa
  y con la fórmula de placa rígida sí (0.79).

La comparación encontró y corrigió dos cosas del nudo libre: el extremo de una columna comprimida quedaba sujeto de lado aunque los
arriostres empujaran en ese plano, y se llevaba una cuarta parte del cortante que va a la base; y el área que toma la fricción era la de contacto del
modelo y no el rectángulo de la fórmula.

Una curva con concreto tarda más que una de acero: cuando las anclas fluyen, CalculiX repite entre 10 y 20 veces cada paso.
No se convierten los arriostres de ángulo con refuerzo ni un tubo rectangular con rigidizadores de esquina. El aviso lo dice.

**Fase 8: diseño sísmico.** Un ejemplo de cada familia que tiene diseño sísmico en el catálogo, con una combinación de capacidad. ×0.75, ×0.6,
×0.5 y ×0.18 indican qué parte de la combinación llevan los dos modelos: los empalmes de ejemplo no están dimensionados para ella, y las
uniones a momento se comparan antes del máximo de la viga. Los filetes marcados con (r) se leen en los dos modelos como en el catálogo, con la recta que
mejor sigue la fuerza de todo su largo. El arriostre W empernado se compara en AR-11, con el sistema y las cargas de AR-7: el chevron CH-8, con cuatro arriostres y 121 000 nodos,
no cupo en la memoria del equipo de cálculo.

| Unión y combinación | Resultado | Modelo actual | Nudo libre |
|---|---|---|---|
| Arriostres HSS en la unión viga-columna, AR-7, SCBF (a) | Pernos de la viga a la columna, corte | 28.9, 30.5, 35.0 y 44.8 kN | 26.9, 30.5, 35.5 y 45.3 kN |
| | Pernos de la cartela superior, corte | 51.2 a 54.5 kN | 51.8 a 58.5 kN |
| | Pernos de la cartela superior, tracción | 89.5, 63.1 y 43.7 kN | 62.9, 43.5 y 28.8 kN; 80 a 83, 50 a 55 y 38 a 39 kN con su fuerza en el eje |
| | Filete del arriostre | 1027 N/mm | 1008 N/mm |
| | Filetes de las cartelas a la viga (r) | 1161 y 983 N/mm | 1104 y 901 N/mm |
| Arriostres W con garras de ángulo soldadas en chevron, CH-9, SCBF (a) | Pernos del alma del arriostre en tracción | 158 a 162 kN | 145 a 146 kN |
| | Pernos de sus garras | 150 a 172 kN (uno, 39 kN) | 149 a 156 kN |
| | Filete de las placas del alma (r) | 740 N/mm | 731 N/mm |
| | Filete de la cartela a la viga (r) | 1750 N/mm | 1624 N/mm |
| Arriostre W con el alma empernada, AR-11 como OCBF, carga con Ω0 | Pernos de la viga a la placa simple | 83.5, 85.8, 89.3 y 94.2 kN | 82.5, 85.1, 88.7 y 93.7 kN |
| | Pernos de la cartela a su placa | 106.6, 111.6 y 116.1 kN | 106.4, 111.8 y 116.7 kN |
| | Pernos del arriostre, en la cartela y en su alma | 99.7 a 107.1 kN; 100.9 a 103.0 kN | 98.6 a 107.6 kN; 101.8 a 106.0 kN |
| | Filete de la cartela a la viga (r) | 1151 N/mm | 1097 N/mm |
| | Filetes de las placas simples a la columna (r) | 1675 y 1324 N/mm | 1492 y 1110 N/mm |
| | Rotura del arriostre en su sección neta (relación) | 0.445 | 0.445 |
| Placa base con arriostre W, PB-W-SCBF, SCBF (a) | Compresión | 878 kN | 901 kN |
| | Tracción de las dos anclas | 38.7 y 39.0 kN | 51.2 y 48.7 kN |
| | Fuerza de la llave | 917 kN, y 351 kN por fricción | 1270 kN |
| WUF-W, MS-2, M_pr ×0.75 | Filete de la placa del alma a la viga | 1202 N/mm | 1098 N/mm |
| | Deformación plástica de la viga | 1.27 % | 1.27 % |
| Viga de sección reducida (RBS), MS-3, M_pr ×0.75 | Perno del alma más cargado | 61.6 kN | 48.8 kN; 58.9 kN con pernos y filetes lineales |
| | Filete de la placa del alma | 728 N/mm | 631 N/mm; 734 N/mm |
| Placas de ala con pernos (BFP), MS-5, M_pr ×0.75 | Pernos de las alas | 124.5 a 153.1 kN | 129.9 a 143.5 kN |
| | Perno del alma más cargado | 55.9 kN | 70.2 kN; 59.2 kN con pernos y filetes lineales |
| | Filete del alma a la columna | 654 N/mm | 824 N/mm; 655 N/mm |
| | Filete de la placa de ala a la columna, media | 3381 N/mm | 3370 N/mm |
| Placa de extremo 4ES, PE-2, M_pr ×0.75 | Pernos de la fila interior | 430 kN | 373 a 389 kN; 398 a 425 kN con su fuerza en el eje |
| | Pernos de la fila exterior | 467 kN | 423 a 426 kN; 461 kN |
| | Filete del alma de la viga | 1234 N/mm | 1316 N/mm |
| Placa embebida, PE-7, fuerzas con Ω0 | Pernos de la placa simple | 40.4, 47.4 y 56.0 kN | 42.9, 44.6 y 46.4 kN |
| | Compresión contra el muro | 108.4 kN | 103 kN |
| Empalme de viga con cubreplacas, R_y F_y Z ×0.6 | Pernos de las alas | 115.5 a 119.6 kN | 120.4 a 128.6 kN |
| | Perno del alma más cargado | 87.8 kN | 93.6 kN |
| Empalme de columna con cubreplacas y rellenos, E3.6g ×0.18 | Pernos del ala traccionada | 59.7 a 61.4 kN | 58.5 a 60.3 kN |
| | Pernos del alma, arriba | 37.9, 77.8 y 104.8 kN | 36.6, 83.0 y 97.8 kN |
| | Pernos del alma, abajo | 64.6, 71.0 y 80.2 kN | 61.2, 71.2 y 81.6 kN |
| HSS con placa a tope, D2.5b ×0.5 | Filete del tubo menor, media | 1397 N/mm | 1357 a 1396 N/mm |
| | Su pico en la esquina | 3150 N/mm | 3031 N/mm |

Las filas de MS-5 son con filetes de 1/2 in de las placas de ala a la columna, como estaba el
ejemplo; ahora tiene penetración completa (AISC 358-22 §7.4.2).

Lo que pasa de 10 %:

- **Tracción de los pernos de AR-7: −28 %, por la posición de la fuerza.** El catálogo tira del ángulo en el eje del perno, y aquí tiran cuatro resortes bajo la
  cabeza. Con los resortes en el eje, los de arriba quedan a −9 %; los demás, que toman menos, a −11 a −20 %.
- **Placa base PB-W-SCBF.** Lo mismo que en PB-A1: el catálogo deja que la fricción tome parte del cortante, y aquí la llave lo toma todo, como en la fórmula. Su fuerza
  actúa más abajo y las anclas suben 11 kN. Queda del lado seguro.
- **Filetes de las placas simples de AR-11: −11 y −16 %.** El filete del catálogo es rígido y el de aquí cede en su extremo más cargado, como en RBS y BFP. En este
  caso no se repitió el cálculo sin esa hipótesis.
- **Pernos y filete del alma de RBS y BFP: −21 y +26 %, por sus curvas.** Lo mismo que en MS-6: el catálogo usa pernos y filetes con su primera
  rigidez. Con esa hipótesis el nudo libre queda a −4 y +6 % en el perno y a +1 y 0 % en el filete.
- **Pernos de PE-7: −17 %, por el giro de la viga.** El catálogo modela la viga hasta el centro del vano. Al girar, y con los pernos ya apoyados
  por la fuerza axial, les lleva un momento de 1.3 kN·m que el nudo libre no recibe. Con ese momento en la barra da 39.5, 45.9 y 52.8 kN (−6 a −2 %).
  Quien necesite ese efecto debe poner el momento en las cargas. En PE-1, sin fuerza axial, los pernos se mueven en sus ranuras y no hay diferencia.
- **Pernos de PE-2: −9 a −13 %, por la posición de la fuerza.** Con los cuatro resortes de cada perno en su eje, como en el catálogo, queda a −7 a −1 %.
- **Lectura de los filetes.** El catálogo comprueba la media o la recta de cada filete, y el nudo libre el peor décimo, que cae en una esquina o en un
  extremo: 2236 N/mm en la cartela de CH-9, y 0.97 en la placa a tope donde el catálogo da 0.65.

En CH-9 el nudo libre no cumple (1.13) y el catálogo sí (0.86), con la misma resistencia de la sección neta de las placas del alma. En los dos modelos
CalculiX lleva al alma 580 a 640 kN; la fórmula del catálogo reparte la fuerza por áreas y le da 442 kN.

**El acero de la viga en las uniones a momento soldadas.** El modelo del catálogo usa F_y nominal. Con M_pr pasa del momento plástico de la viga, y con
el 75 % ya da 15 % de deformación en MS-2 y el triple de fuerza en los pernos de MS-3. El catálogo no resuelve esa combinación con CalculiX: comprueba
la deriva. Para compararla aquí se le dio a su viga el mismo acero que en el nudo libre, R_y F_y con endurecimiento.

La comparación encontró y corrigió nueve cosas del nudo libre:

1. La barra que fluye a propósito recibía la curvatura de pandeo.
2. El pie de un filete seguía la cara de la pieza y no todo su espesor: en tubos delgados se torcía.
3. Un relleno no se apoyaba en el extremo de un alma más gruesa.
4. WUF-W se convertía sin la soldadura del alma a la columna.
5. La malla rápida de una placa embebida no encontraba nodos en sus pernos.
6. El filete del talón de las garras de un arriostre W se perdía al convertir.
7. El ala de una viga a flexión se comprobaba como una placa suelta.
8. Un relleno suelto limitaba la fuerza de los pernos con su propio aplastamiento, que no existe. En el empalme de columna la junta se abría 17 mm
   con el 20 % de la carga, y 3.5 mm en el catálogo.
9. El alma de una barra W traccionada se comprobaba también como una placa suelta (1.72 en AR-11).

Las tablas de las fases 4 a 7 son anteriores a la segunda. En los nudos en K NA-1 y NA-3 el filete más cargado sube 2 %.

Un empalme grande tarda: EV-1, con 52 000 nodos y 8000 contactos, pasa de una hora con un hilo.

**Uniones a momento a columna HSS.** Los cinco detalles y los ángulos soldados a las esquinas del tubo, con la combinación indicada y el mismo acero
en los dos modelos (F_y y E enteros). *Lineal*: el nudo libre con las hipótesis del catálogo, pernos y filetes con su primera rigidez. La flecha es la de
la punta de la viga, a 1.5 peraltes de la unión, y el esfuerzo es la media de von Mises de la columna a la altura de la viga, en los mismos puntos.

| Unión y combinación | Resultado | Modelo actual | Nudo libre |
|---|---|---|---|
| Diafragma exterior apernado, vigas en dos caras, MT-1, LRFD-2 | Perno de las alas más cargado | 55.0 kN | 51.1 kN |
| | Flecha | 5.96 mm | 10.04 mm |
| | Esfuerzo de la columna | 82 MPa | 81 MPa |
| Alas soldadas a la cara, MT-2, LRFD-2 | Perno del alma más cargado | 7.2 kN | 7.0 kN |
| | Flecha | 3.29 mm | 2.97 mm; 3.27 mm con malla de 8 mm |
| | Esfuerzo de la columna | 99 MPa | 90 MPa; −4 % con malla de 8 mm |
| Placas pasantes, vigas en dos caras, MT-3, LRFD-2 | Pernos de las alas | 114.6 a 115.4 kN | 107.8 a 108.7 kN |
| | Flecha | 7.15 mm | 14.93 mm; 7.30 mm lineal |
| | Esfuerzo de la columna | 77 MPa | 89 MPa; 81 MPa lineal |
| WT en cada ala, MT-4, LRFD-2 | Pernos de las alas | 81.6 a 81.9 kN | 77.6 a 79.2 kN |
| | Ranura acampanada, media | 895 N/mm | 870 N/mm |
| | Flecha | 5.13 mm | 10.62 mm; 5.19 mm lineal |
| | Esfuerzo de la columna | 75 MPa | 81 MPa; 73 MPa lineal |
| Diafragma exterior con filetes, MT-5, LRFD-2 | Filetes de la placa inferior al ala | 536 N/mm | 546 N/mm |
| | Flecha | 3.23 mm | 3.30 mm |
| | Esfuerzo de la columna | 82 MPa | 75 MPa |
| Diafragma exterior a tope, separado 8 in, MT-6, ASD-2 ×1.5 | Flecha | 7.62 mm | 9.30 mm; 7.30 mm lineal |
| | Esfuerzo de la columna | 121 MPa | 123 MPa; 117 MPa lineal |
| Diafragma interior, MT-7, LRFD-2 | Perno del alma más cargado | 8.5 kN | 8.7 kN |
| | Flecha | 3.40 mm | 3.54 mm |
| | Esfuerzo de la columna | 78 MPa | 77 MPa |
| Ángulos en las esquinas del tubo, CH-3, LRFD-2 | Pernos del alma de la viga, dos planos | 106.5 a 107.7 kN | 105.8 a 107.8 kN |
| | Ranura acampanada, extremo más cargado | 1234 N/mm | 1219 y 1277 N/mm |

Lo que pasa de 10 %:

- **Flecha de MT-1, MT-3, MT-4 y MT-6, por las curvas de los pernos y los filetes.** El catálogo los deja con su primera rigidez, y aquí se deforman según el
  Manual, Parte 7 y Parte 8. Con las hipótesis del catálogo la flecha de MT-3, MT-4 y MT-6 queda a +2, +1 y −4 %; en MT-1 no se repitió el cálculo. Las fuerzas de los pernos casi no cambian.
- **MT-2, por la malla.** La pared se dobla en pocos elementos. Con 8 mm la flecha queda a −1 %. En una viga soldada a la cara de un tubo use la malla fina.
- **Lectura de las soldaduras.** El catálogo divide la fuerza entre todo el largo del borde. Aquí se comprueba el peor décimo, que cae junto al ala o en una
  esquina del tubo. Por eso el nudo libre puede no cumplir donde el catálogo sí: la ranura de la WT de MT-4 da 1.14 (0.56 en el catálogo), y es una unión rígida
  que no reparte el pico. En MT-6 los filetes del diafragma y de la placa del alma a la columna dan 1.30 y 1.14, con las cargas de diseño.
- **Bloque de cortante de la placa pasante de MT-3: 1.08, y 0.81 en el catálogo.** El nudo libre comprueba además el bloque en L, con una sola línea de cortante
  y U_bs = 0.5.

La comparación corrigió tres cosas de la conversión antes de publicarla: el alma de la viga tocaba la columna y la empujaba (`Cut.web`); el diafragma que se
angosta sobre la viga solo quedaba soldado en su tramo recto; y toda la compresión de un diafragma pasaba por sus filetes, cuando el catálogo la cuenta por contacto.

Pruebas: `tests/test_free_joint.py` y `tests/test_free_joint_shapes.py` (piezas, malla y leyes), `tests/test_free_joint_fem.py`
(CalculiX), `tests/test_free_joint_buckling.py` (pandeo), `tests/test_free_joint_steel.py` (tubos redondos, altura variable, ranuras y
pernos de tubos), `tests/test_free_joint_ends.py` (aberturas, placas dobladas, alma de la columna, apoyos y empalmes de armadura) y
`tests/test_free_joint_catalog.py` (conversión, paredes y palanca), `tests/test_free_joint_concrete.py` (concreto, anclas y llave) y
`tests/test_free_joint_seismic.py` (fuerzas de capacidad y requisitos, contra los del catálogo) y
`tests/test_free_joint_hss_moment.py` (cruces de tubo y placa, ranura acampanada y momento a columna HSS).

**Agujeros en los modelos del catálogo.** Los valores del catálogo de las tablas anteriores son de la versión 0.26.0 y de las previas, que
unían cada perno a un bloque rígido del ancho de su agujero. Desde la versión siguiente las placas del catálogo tienen el agujero real y
cada perno sigue el movimiento medio del acero bajo su cabeza, como en el nudo libre. Los casos que ese bloque alejaba más quedan así:

| Unión | Resultado | Catálogo con bloque rígido | Catálogo con agujeros | Nudo libre |
|---|---|---|---|---|
| Empalme de HSS con bridas ET-3 | Tracción del perno más cargado | 104.5 kN | 95.6 kN | 96.3 kN |
| HSS redondo con bridas, ET-1 | Tracción del perno más cargado | 165 kN | 154 kN | 117 kN |
| Viga sobre columna VSC-1 | Tracción del perno más cargado | 65.7 kN | 56.4 kN | 49.4 kN |
| Armadura sobre columna HSS, AA-2 | Tracción del perno más cargado | 171 kN | 164 kN | 80 kN |
| Doble ángulo empernado (corte) | Tracción del perno más cargado a la columna | 77.1 kN | 86.3 kN | 73.3 kN |
| Momento a columna HSS con placa pasante, MT-3 | Von Mises de membrana a menos de 1 d de los pernos | 106 MPa | 167 MPa | 162 MPa |
| Momento a columna HSS con WT, MT-4 | Von Mises de membrana a menos de 1 d de los pernos | 82 MPa | 123 MPa | 105 MPa |

El bloque explica toda la diferencia de ET-3 y la mayor parte de la de VSC-1. En ET-1 y AA-2 explica una parte pequeña; el resto sigue como se dice arriba.
En el doble ángulo la tracción sube: la placa gira más alrededor del agujero, y en el catálogo el perno tira en su eje y no
lo frena con la cabeza. Con los cuatro resortes del nudo libre bajo la cabeza, el catálogo bajaba a 53 kN con la malla rápida, por debajo
del nudo libre; por eso se dejó en el eje, que queda del lado seguro.

## Verificaciones

`free_joint_checks.py` toma las fuerzas del modelo de cada combinación y aplica la fórmula de
AISC 360-22 donde la hay. El identificador es `free_joint.<verificación>.<grupo>`, con
`|<pieza>` al final cuando hay una por pieza.

| Verificación | De dónde salen las fuerzas |
|---|---|
| Deformación plástica ≤ 5 % | Promedio de 12.5 mm de radio. AISC no da un límite; el 5 % es el de EN 1993-1-5 §C.8 |
| Perno a corte, a tracción y combinados | Fuerza de cada perno en el modelo, por plano de corte, con el efecto palanca |
| Hundimiento de la pared de un tubo ≤ 3 % de su ancho | Mayor desplazamiento de la pared respecto a la recta entre sus esquinas. El límite es el del IIW y de CIDECT |
| Deformación de los pernos y de los filetes | Deslizamiento de cada plano de corte y de cada tramo, contra el de rotura de su ley |
| Aplastamiento y desgarro | Fuerza de cada perno sobre cada pieza y distancia libre en su dirección |
| Bloque de cortante, corte y tracción en la sección neta | Resultante del grupo sobre la pieza, si los pernos forman una cuadrícula completa |
| Rotura de una barra W traccionada, unida por el alma | Tracción de la barra en la primera fila de pernos, con la sección neta completa y U de la Tabla D3.1 (§D3), en vez de la tracción en la sección neta del alma sola |
| Rotura del ala de una viga W a flexión | Momento y tracción de la viga en la última fila de pernos (§H4, §F13.1), en vez de la tracción en la sección neta del ala; si la viga fluye a propósito, AISC 358-22 Ec. 7.5-1. No se usa en barras continuas ni con altura variable |
| Filetes | Décimo más cargado del largo, con el ángulo de su fuerza |
| Carga crítica elástica de pandeo | Análisis lineal de estabilidad de la combinación (arriba) |
| Fluencia de la pared de un tubo y palanca en ángulos, por fórmula | Fuerzas de los filetes y de la placa entre los ángulos (arriba) |
| Aplastamiento del concreto | Compresión de cada placa, en el rectángulo centrado en ella; si cae en el borde, el área de contacto del modelo |
| Anclas: acero, extracción, arrancamiento, desprendimiento lateral, palanca, interacción | Tracción y cortante de cada ancla; ACI 318-19 Capítulo 17 (`free_joint_anchors.py`) |
| Llave de cortante | Todo el cortante en su dirección; ACI 318-19 §17.11 con una profundidad de apoyo de hasta dos espesores |
| Cortante que no llega al concreto ≤ 5 % | Equilibrio entre las barras y lo que toman las anclas, la fricción y la llave, si el concreto sostiene solo el nudo. Si falta más, el extremo de una barra se lo queda y es un error de los datos |
| Separaciones, distancias al borde y catetos | Geometría; por debajo del mínimo es un error |

- Una combinación sin resolver no está verificada: sin su modelo no hay fuerzas, y la conexión queda
  incompleta (`gui/batch_window.py`, `MODEL_ONLY`).
- El reporte lista los estados límite que no tienen fórmula para una geometría libre.
- La fluencia reducida es la del Apéndice 1 de AISC 360-22, que solo admite LRFD. Con ASD se usa
  F_y/1.67, que es un criterio del programa y no de la norma; el reporte lo dice.

`free_joint_curves.py` da la curva momento-rotación o fuerza-desplazamiento de una barra y
`free_joint_report.py` el reporte: modelo, verificaciones con fórmula, resumen, recomendaciones y
notas de montaje.

## En la ventana

| Archivo | Qué hace |
|---|---|
| `free_joint_project.py` | Datos de la conexión `free_joint` en el proyecto, lectura con unidades, borrador hasta la primera operación con error, combinaciones, equilibrio, cálculo de una combinación y filas de resultados |
| `free_joint_scene.py` | Dibujo de las piezas, con la fila elegida en rojo, y de los resultados |
| `gui/free_joint_panel.py` | Paneles de barras, operaciones y cargas; el editor |
| `gui/free_joint_window.py` | Pestañas, árbol y análisis |

En el archivo, una conexión tiene `members` (perfil, `azimuth`, `slope`, `roll`, `offset_y`,
`offset_z`, `reference`, `gap`, `supported`, `continuous`, `ends`, `carries`, `load_at`, `seismic` y los datos de su papel), `operations` (cada una con
`op`: `Cut`, `Cope`, `Reduce`, `Taper`, `Slot`, `Cross`, `Plate`, `EndPlate`, `Shape`, `Bolts`, `Weld`, `Concrete`, `Anchors` o `Lug`) y `cases`, donde `loads` guarda las fuerzas de
cada barra (`N`, `Vy`, `Vz`, `Mx`, `My`, `Mz`, en los ejes de la barra).

- Las fuerzas de las barras que no sostienen el nudo cargan el modelo. Las que se escriben en la
  barra que lo sostiene no se aplican: sirven para comprobar el equilibrio, con aviso si falta más
  del 2 %. La excepción es la N de una barra que lo sostiene, sigue al otro lado y tiene extremos articulados
  (`Member.carried_through`): actúa en su extremo lejano, porque es la que pasa por la barra sin entrar por el nudo.
- La fuerza de un filete se da como el promedio en el décimo más cargado de su largo.
- No se detectan piezas que se atraviesan, ni se comprueba el acceso a los pernos de un tubo.

Ejemplo: `examples/nudo_libre.ocnx`, una columna con una viga de placa simple, una viga soldada al
alma y una diagonal soldada al ala. Pruebas: `tests/test_free_joint_project.py`,
`tests/test_free_joint_checks.py` y `tests/test_free_joint_gui.py`.
