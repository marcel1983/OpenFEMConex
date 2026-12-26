# Modelo de elementos finitos

El modelo sigue el enfoque por componentes: el acero con sólidos y material
elástico-plástico, y los anclajes y el apoyo en concreto como componentes.

| Parte | Modelo |
|---|---|
| Columna, placa y rigidizadores | Hexaedros C3D8I, acero bilineal o la ley elegida en Materiales |
| Soldaduras | Nodos compartidos (unión continua) |
| Concreto con mortero | Bloque elástico, Ec = 4700 √f'c, base empotrada |
| Apoyo | Contacto superficie a superficie, sin tracción, con fricción μ |
| Anclajes | Resorte axial solo a tracción (EA/L) repartido en el área de la arandela |
| Cortante en anclajes | Solo con arandelas soldadas; si no, va por fricción |
| Llave de cortante | Resorte de aplastamiento contra el concreto |
| Cargas | Cuerpo rígido en la cabeza de la columna; P, V y M se dan en la base |

La carga axial se aplica primero y los momentos y cortantes después.

## Datos que agrega OpenFEMConex

Además de los datos de OpenConex, el archivo `.ocnx` puede llevar:

- **Filas de anclajes frente al eje débil** (Geometría › Anclajes): sin marcar, las
  dos filas van en x = ±f, frente a los patines; marcada, en y = ±f, con los
  anclajes por lado repartidos a lo largo de N.
- **Anclajes por coordenadas** (Geometría › Anclajes): tabla x, y desde el
  centro de la placa. x va a lo largo del peralte de la columna.
- **Refuerzo del pedestal** (Geometría › Refuerzo del pedestal): barras, estribos y altura.
  Necesita las dimensiones del pedestal.
- **Rigidizadores** (Geometría › Rigidizadores): en perfiles W, en línea con el
  alma, solo en los bordes de los patines (bordes) o ambos (alma y bordes); en
  línea con las dos almas en cruciformes; en tubos cuadrados y rectangulares, al
  centro de cada cara (alma), dos por cara junto a las esquinas (bordes), ambos, o
  en diagonal en las esquinas (radial: 4, u 8 con uno más al centro de cada cara);
  radiales en tubos circulares.
- **Soldadura columna-placa** (Geometría › Soldadura): filete (tamaño dado o mínimo
  de la Tabla J2.4) o **penetración completa (CJP)**, que se verifica con el metal
  base de la pared de la columna: √(fn² + 3 fv²) ≤ φ Fy t, φ = 0.90 (Tabla J2.5, J4.1). La vista 3D dibuja el cordón
  de filete en amarillo (también el de los rigidizadores) y la soldadura CJP como
  una línea roja con la etiqueta CJP.

**Horquillas en U** (en la misma página): U invertidas sobre cada anclaje, con una
pata a cada lado. Cuentan como refuerzo de anclaje a tracción si las patas quedan
a menos de 0.5·hef; se verifica su desarrollo sobre el cono (el doblez hace de
gancho) y bajo el cono (largo de las patas). No requieren pedestal. Se dibujan en
verde.

Las barras del pedestal terminan arriba en gancho de 90°, de 180° o rectas
(Terminación arriba). Los ganchos de 90° y 180° tienen el mismo largo de
desarrollo l_dh (ACI 318-19 §25.4.3); una barra recta necesita l_d, más largo.

El refuerzo del pedestal se dibuja dentro del concreto (estribos que toman
cortante en naranja), pero no forma parte del modelo FEM: solo entra en las
verificaciones.

Un archivo con estos datos solo se abre en OpenFEMConex.

## Columnas, perfiles armados y materiales

**Columna cruciforme** (Geometría › Columna, Tipo: Cruciforme): un perfil W
principal y un segundo perfil I cortado por el alma en dos T, soldadas a las dos
caras del alma del principal. Los patines del perfil cruzado quedan a lo largo
del eje y y deben caber entre los patines del principal (bf2 < d − 2 tf). Ambos
perfiles usan el acero de la columna. En las cruciformes la flexión de la placa
por los anclajes en tracción se toma respecto de la pared más cercana, los
rigidizadores van en línea con las dos almas, y no se calcula el camino analítico
de DG1 (que supone un perfil simple).

**Perfiles armados** (Geometría › Biblioteca › Perfiles): perfiles I formados por
tres placas soldadas (d, bf, tf, tw), con vista de la sección y sus propiedades
(A, I, S, Z, r, J). Se guardan con el proyecto y aparecen en la lista de perfiles
de la columna y del perfil cruzado. "Copiar del catálogo" parte de un perfil AISC.

**Materiales** (Geometría › Biblioteca › Materiales): aceros de la biblioteca AISC
y del proyecto (Fy, Fu, E y ν) y grados de anclaje (Fu, Fy, Fnt, Fnv). Para cada
acero se elige la ley constitutiva del modelo de elementos finitos, con vista previa
de la curva esfuerzo-deformación:

| Ley | Curva |
|---|---|
| Bilineal | Fluencia en Fy y pendiente H (E/1000 si se deja vacío) hasta εp última |
| Elastoplástica | Plástica perfecta en Fy |
| Trilineal | Escalón en Fy hasta εp de endurecimiento, luego recta hasta Fu en εp última |
| Tabla | Puntos (esfuerzo, deformación plástica) que empiezan en (Fy, 0) |

Las resistencias de los materiales AISC son fijas; su ley FEM sí se puede cambiar.

## Secciones con medidas propias

Todas las conexiones aceptan perfiles que no están en el catálogo AISC. El botón del extremo derecho de cada lista de
perfiles, **Medidas propias**, abre un formulario con el tipo de sección, sus medidas, un dibujo a escala y sus
propiedades. Empieza con las medidas del perfil que estaba elegido.

![Medidas de las secciones propias](img/es/fl_propias.png)

También puede escribir el nombre en la lista. Las medidas van en milímetros o, si el nombre termina en `in`, en
pulgadas:

| Sección | Nombre | Orden de las medidas | Se usa donde va |
|---|---|---|---|
| I armada de alas iguales | `PL600X200X20X12`, `PL24X8X3/4X1/2in` | d, b_f, t_f, t_w | un perfil W, M, S o HP |
| Tubo rectangular y cuadrado | `RHS200X100X8`, `SHS150X8` | d, b, t; b, t | un HSS rectangular |
| Tubo redondo | `CHS168.3X8` | D, t | un HSS redondo o un Pipe |
| Ángulo y ángulo doble | `L100X75X8mm`, `2L100X75X8mm` (siempre con su unidad) | a, b, t | un L o un 2L |
| T | `T200X200X16X10` | d, b_f, t_f, t_w | un WT, MT o ST |

Cada lista ofrece solo los tipos que la conexión admite. La I de alas distintas y el cajón de placas solo se pueden
usar en un nudo libre.

**Qué cambia en el cálculo.** Las mismas fórmulas del catálogo se aplican con las propiedades de la sección, y estas
cambian en una I armada:

- El cortante del alma lleva φ = 0.90 (AISC 360-22 §G1), no el 1.00 de los perfiles laminados (§G2.1(a)).
- La esbeltez de las alas usa los límites de las secciones armadas (Tablas B4.1a y B4.1b), con k_c.
- La flexión de una viga de alma no compacta o esbelta se calcula con §F5. Sin atiezadores, h/t_w no puede pasar de
  0.40 E/F_y ni de 260 (§F13.2).
- k es el espesor del ala, porque no hay filete de laminación. La fluencia y el pandeo local del alma salen así algo
  menores que en un perfil laminado parecido.
- En sismo, R_y y R_t son los de placas (AISC 341-22, Tabla A3.2). ASTM A992 no tiene valores para placas: al elegir
  una I armada, el programa cambia A992 por ASTM A572 Gr. 50, de los mismos F_y y F_u. En un arriostre o una columna
  de placa base, cámbielo usted.

**Qué debe comprobar aparte.**

- Las soldaduras entre las alas y el alma de una I armada. El modelo las toma como continuas.
- La holgura de placas, ángulos y pernos hasta el cordón de esas soldaduras.
- La barra completa: pandeo lateral, alma esbelta y atiezadores fuera de la conexión.
- En una conexión precalificada, los requisitos de AISC 358-22 §2.3 para vigas armadas.

En un tubo, el espesor es el de diseño: 0.93 veces el nominal en los A500 y el nominal en los A1085. El reporte
nombra cada sección con medidas propias en los requisitos de instalación.

## Malla

El tamaño fino automático es el menor espesor entre la pared de la columna y
la placa. Se cambia en **Análisis › Ajustes**, junto con las capas en el
espesor de la placa y los hilos de CalculiX.

**Malla rápida** (casilla en Análisis › Ajustes, o `--rapida` en la línea de
comandos): sigue siendo automática, pero con elementos de unas dos veces el tamaño
normal, tres capas en la placa y menos capas en el concreto. Si salen elementos
distorsionados se refina sola. Sirve para tantear dimensiones; para la memoria
final conviene la malla normal. En los ejemplos del programa tardó entre un quinto
y la mitad del tiempo (la cruciforme, de 17.5 a 3.8 min por combinación); las
fuerzas en anclajes y el aplastamiento cambiaron menos de 3 %, la soldadura
columna-placa quedó hasta 10 % por debajo y la deformación plástica bastante por
debajo. El reporte lo indica en cada combinación.

Mientras CalculiX resuelve, la ventana de avance muestra cada incremento de carga
con sus iteraciones, los recortes de incremento y el residuo de fuerza, con
**Cancelar** para detenerlo.

## Avisos antes de resolver

- Junto a las paredes de la columna y a los rigidizadores el tamaño de elemento se
  limita a 1.5 veces su espesor, para que un tubo delgado no deje elementos
  deformados. Si aun así hay alguno, el programa lo avisa antes de llamar a
  CalculiX.
- Si el tramo de columna no resiste las cargas (cortante, o axial más flexión con
  el momento V·Lc en su extremo), se avisa. Con un uso mayor que 2 la combinación
  no se resuelve: el análisis no podría converger.
- Con levantamiento y cortante, sin llave ni arandelas soldadas, no hay fricción:
  el cortante lo toman los anclajes tras deslizar la placa en los agujeros.

## Resultados

- **von Mises** y **deformación plástica** en el acero, con la deformada.
- **Presión de contacto** bajo la placa.
- **Desplazamiento**.
- La tracción de cada anclaje aparece rotulada en la vista.
