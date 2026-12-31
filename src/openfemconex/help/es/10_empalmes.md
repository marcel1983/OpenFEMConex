# Empalmes de vigas y columnas

Un **empalme** une dos tramos de un mismo miembro para que trabajen como uno solo:
dos tramos de viga en la luz, o la columna de un nivel sobre la del nivel
inferior. Esta versión trae los empalmes **pernados con cubreplacas** y los
**soldados** (penetración completa o parcial, cubreplacas con filete) y los
**con placas de extremo**, con el modelo de elementos finitos de CalculiX de todos
ellos y la curva momento-giro, y el diseño sísmico de AISC 341-22, y la **placa de tope
entre columnas** de distinto peralte, con atiezadores opcionales.

Las verificaciones analíticas son las del motor de OpenConex (módulo
`openconex.connections.splice`), que OpenFEMConex llama con los datos del
proyecto (módulo `openfemconex.splice_project`). Normas: AISC 360-22 capítulo J
y §F13.1; Manual AISC 16.ª ed., Partes 7 (grupos de pernos), 8 (soldaduras), 11
(empalmes de momento) y 14 (empalmes de columna). Los esquemas de este tema son dibujos
propios.

## Configuraciones

| Tipo | Ala | Alma | Detalles |
|---|---|---|---|
| Empalme de viga pernado | Cubreplaca exterior y, opcionalmente, dos interiores (pernos a doble corte) | Dos cubreplacas, una a cada lado del alma | Separación entre los extremos de las vigas |
| Empalme de columna pernado | Cubreplaca exterior en cada ala | Opcional, para el cortante del eje fuerte | Rellenos si los peraltes difieren; extremos fresados o no |
| Empalme de viga soldado CJP | Soldadura de penetración completa | Soldadura de penetración completa | Vigas a tope, agujeros de acceso |
| Empalme de viga con cubreplacas soldadas | Cubreplaca sobre cada ala con filetes a los dos tramos | Dos cubreplacas pernadas | Separación entre los extremos |
| Empalme de viga con placas de extremo | Placa de extremo soldada a cada tramo, las dos pernadas entre sí | Soldado a la placa | Al ras o extendida (4E, 4ES, 8ES, multifila) |
| Empalme de columna soldado PJP o CJP | Soldadura de ranura | Soldadura de ranura o cubreplacas pernadas | Extremos fresados o no |
| Empalme de columna soldado en taller y pernado | Cubreplaca soldada a la columna inferior y pernada a la superior | Opcional | Rellenos del lado de la columna superior |
| Empalme de columna con placa de tope | Cada columna soldada con filete a una placa entre ellas | Filete a la placa; cubreplacas pernadas opcionales | Columnas de distinto peralte; atiezadores opcionales sobre la menor |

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
aplastamiento da capacidad nula: use una placa de tope (configuración **Empalme de
columna con placa de tope**) o desmarque la opción. Sin fresar, las cubreplacas llevan también la compresión y
se revisan como columnas cortas sobre la separación con K = 0.65.

### Rellenos

Si la columna superior tiene menor peralte, los rellenos completan en cada ala la
mitad de la diferencia. Con rellenos de más de 1/4 in, la resistencia al corte de
los pernos que los atraviesan se reduce por 1 − 0.4(t − 0.25) ≥ 0.85 (t en in) y
el relleno se limita a 3/4 in (§J5.2), salvo que se extienda más allá de la
cubreplaca y se desarrolle con pernos adicionales (casilla *Rellenos extendidos y
desarrollados*).

## Empalmes soldados

![Soldaduras de los empalmes](img/es/empalme_soldaduras.png)

Las fuerzas de ala son las mismas que en el empalme pernado. Lo que cambia es
quién las lleva:

- **Viga CJP.** La soldadura de penetración completa tiene la resistencia del
  metal base (Tabla J2.5), así que se verifica el ala más delgada a tracción con
  la mayor fuerza de ala y el alma a corte en la longitud que queda entre los
  agujeros de acceso. Los agujeros de acceso deben tener al menos el largo y el
  alto de §J1.6.
- **Viga con cubreplacas soldadas.** Cada cubreplaca lleva dos filetes
  longitudinales y, si se quiere, uno transversal en su extremo, a cada lado del
  empalme. El grupo de filetes usa la Ec. J2-6 (longitudinales y transversales
  juntos). Además se verifican los tamaños mínimo y máximo y la longitud mínima
  del filete (§J2.2b) y la rotura por corte del metal base a lo largo del filete.
  La cubreplaca a tracción usa U de la Tabla D3.1, caso 4 (1.0 con filete
  transversal). En compresión se toma K = 0.65 sobre la separación más los
  tramos sin soldar. El alma lleva cubreplacas pernadas, como el empalme pernado.
- **Columna PJP o CJP.** La columna superior se suelda directamente a la
  inferior. Con extremos fresados (§J1.4) la compresión pasa por contacto, y las
  soldaduras de ala toman la tracción más el momento del eje débil como fuerza
  de pico, T + 3 Mw/b<sub>f</sub>. La PJP en tracción normal a su eje usa
  φ = 0.80 (Tabla J2.5) y la garganta efectiva no puede ser menor que la de la
  Tabla J2.3. El alma se suelda o lleva cubreplacas pernadas para el cortante.
- **Columna soldada en taller y pernada en obra.** Las cubreplacas se sueldan en
  taller a la columna inferior, que debe ser la de mayor peralte, y se pernan en
  obra a la superior. Los rellenos van del lado de la columna superior. Del lado
  pernado se verifica como el empalme pernado y del lado soldado como las
  cubreplacas soldadas de viga, con la fuerza de ala más Mw/(2 b<sub>p</sub>) y
  el cortante del eje débil.

En las columnas, el cortante y el momento del eje débil (Vw y Mw) se reparten
por mitades entre las dos alas. En los pernos se usa el método elástico (Manual
Parte 7, fuerza del perno más cargado por el número de pernos) y en las
cubreplacas la tensión de pico T + 6 (Mw/2)/b<sub>p</sub>.

## Empalme con placas de extremo

Cada tramo de la viga lleva una **placa de extremo** soldada en taller y las dos placas
se pernan entre sí en obra. La Guía de Diseño 16 de AISC diseña este empalme como una
placa de extremo viga-columna: la placa del otro tramo ocupa el lugar del ala de la
columna. Por eso el programa usa el mismo motor que la conexión **Momento con placa de
extremo** (disposiciones al ras, extendidas 4E, 4ES, 8ES y multifila):

- fluencia de la placa por líneas de fluencia y rotura de los pernos con y sin acción
  de palanca;
- corte de la parte extendida de la placa (fluencia y rotura);
- pernos del ala comprimida a corte, con aplastamiento en las dos placas;
- soldaduras del alma (y de las alas, si son de filete) a la placa;
- en 4ES, 1/3 y 8ES, el rigidizador de la extensión según la Guía de Diseño 39: espesor,
  esbeltez (en el empalme siempre, no solo en diseño sísmico), largo con h/tan 30° y
  soldaduras a la placa y al ala que desarrollan el rigidizador. El modelo CalculiX ya
  incluye esos rigidizadores.

La carga axial se convierte en un momento equivalente, como en la Guía de Diseño 16. No
hay verificaciones de la columna. Los datos están en la página **Placas de extremo**:
disposición, ancho y espesor de cada placa, gramil, distancias p<sub>f</sub> y p<sub>b</sub>,
extensión, pernos y soldaduras; el electrodo está en **Soldaduras**.

**Modelo CalculiX.** Con momento y carga axial, el plano de contacto entre las dos placas
es un plano de simetría. El modelo es media unión: un tramo de viga con su placa que
apoya, sin fricción, sobre un plano rígido, y cada perno es un resorte de la mitad de
su longitud de agarre. Es el modelo de la placa de extremo viga-columna con ese plano en
lugar de la columna.

**Curva momento-giro.** Como en los demás empalmes de vigas, **Resolver** agrega la
curva con el mismo modelo de media unión: los pernos pretensados (Tabla J3.1, o la
fracción de apriete ajustado de los datos) y elásticos, y un momento solo que crece en
pasos de 5 % hasta 1.2 M<sub>p</sub> de la viga. El giro del empalme es el doble del de
la media unión en el extremo del tramo de viga, a L<sub>c</sub> de la placa (incluye la
flexión elástica de la viga en 2 L<sub>c</sub>). El primer perno se rompe cuando su
tracción, pretensión más la fuerza de su resorte cuando la placa se separa, llega a
F<sub>nt</sub>A<sub>b</sub>. La viga del modelo es elástica: un M<sub>u</sub> mayor que
M<sub>p</sub> indica que la unión es más resistente que la viga.

## Placa de tope entre columnas

![Placa de tope con atiezadores](img/es/empalme_placa_tope.png)

Cuando las columnas tienen peraltes muy distintos, las alas no se superponen y no
pueden apoyar una sobre otra. La **placa de tope** se coloca entre las dos: cada
columna se suelda a ella con filete todo alrededor (alas por fuera y por dentro,
puntas y alma a ambos lados), y el ala de la columna menor apoya sobre la placa a
una distancia e de la línea de centro del ala de la mayor,
e = [(d<sub>l</sub> − t<sub>f,l</sub>) − (d<sub>s</sub> − t<sub>f,s</sub>)]/2.

Lo que se verifica (motor de OpenConex, `WeldedColumnSplice` con `joint="butt_plate"`):

- **Flexión de la placa.** La fuerza de ala F = máx(T, C) más el pico del eje débil
  3 Mw/b<sub>f</sub>, repartida en el ancho del ala de la columna menor (q = F/b<sub>f</sub>),
  carga una franja de placa en voladizo sobre e: q·e ≤ φ F<sub>y</sub> t<sub>p</sub>²/4
  (§J4.5, φ = 0.90). Es una interpretación del programa: no hay un ejemplo publicado de
  esta placa.
- **Corte de la placa**: q ≤ φ 0.6 F<sub>y</sub> t<sub>p</sub> (§J4.2).
- **Filetes de cada columna** (§J2.4 con la resistencia direccional): en cada ala, la
  fuerza de ala (la tracción; también la compresión si los extremos no están fresados)
  más el pico del eje débil, normal al filete, y el cortante del eje débil a lo largo,
  sobre 2b<sub>f</sub> − t<sub>w</sub>; en el alma, el cortante del eje fuerte y la parte
  del alma de la tracción, sobre 2(d − 2t<sub>f</sub>). Además, el tamaño mínimo de la
  Tabla J2.4.
- **Aplastamiento** del ala de la columna menor sobre la placa con extremos fresados,
  1.8 F<sub>y</sub> A<sub>pb</sub> (§J7).
- **Tamaño de la placa**: ancho al menos el ala más ancha más dos filetes; largo al menos
  el peralte de la columna mayor más dos filetes, y lo que piden los atiezadores. Va en el
  bloque de disposición (no depende de las cargas).

**Atiezadores (cartelas).** Opcionales (casilla *Lleva atiezadores* de la página
**Atiezadores**): placas triangulares sobre la cara exterior de cada ala de la columna
menor, en planos paralelos al alma, soldadas al ala y a la placa. Se colocan *n* por ala
(al menos 2: los exteriores en las puntas del ala). Su alto vale por defecto la mitad de
la diferencia de peraltes (llegan a la cara exterior del ala de la columna mayor) y su
largo h<sub>st</sub>/tan 30° (Guía de Diseño 39, Ec. 4-4). Con ellos la placa trabaja
como una franja apoyada en la línea del ala mayor y en los atiezadores: el programa busca
el mecanismo de líneas de fluencia de menor carga entre dos atiezadores a la distancia
libre s = (b<sub>f</sub> − n t<sub>s</sub>)/(n − 1) y nunca toma menos que el voladizo
sin atiezadores (interpretación del programa). Cada atiezador se revisa con las reglas
de la Guía de Diseño 39 tomando el ala de la columna como el miembro: espesor
(Ec. 3-36), esbeltez (Ec. 3-37), largo (Ec. 4-4), corte del ala a lo largo del
atiezador, filete a la placa que desarrolla su fluencia en tracción y filete al ala que
desarrolla su fluencia en corte (§3.7.5; vacío = CJP), y que llegue al ala de la
columna mayor.

**Modelo CalculiX.** La placa es una malla de hexaedros entre los dos extremos; cada
columna se ata a ella en toda su sección extrema (filete más apoyo) y los atiezadores son
triángulos escalonados sobre la misma malla, atados al ala y a la placa. El FEM agrega
**FEM: filete más exigido de una columna a la placa de tope** (fuerza normal de tracción
y cortante de cada ala y del alma, en su longitud de filete), la **deformación plástica de
la placa** y la **de los atiezadores**. Con e del orden de t<sub>p</sub> la placa trabaja
más a corte que a flexión y el FEM suele dar menos que el voladizo analítico; rige el
mayor de los dos.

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
| Filetes de cubreplacas | Grupo longitudinal y transversal, tamaños mínimo y máximo, longitud, metal base | §J2.2b, §J2.4, §J4.2 |
| Soldaduras CJP | Metal base de alas y alma; agujeros de acceso | Tabla J2.5, §J1.6 |
| Soldaduras PJP | Metal de aporte y metal base, garganta mínima | Tablas J2.3 y J2.5 |

## Modelo CalculiX

**Análisis › Resolver** resuelve además con CalculiX las combinaciones marcadas
en **Cargas**, en todas las configuraciones. El modelo reproduce el camino
de las fuerzas del cálculo analítico, sin nada más que el empalme:

- **Los dos miembros**, de hexaedros, desde el empalme hasta una profundidad y
  media más allá de las cubreplacas. Cada miembro es su propia malla: se tocan solo
  por las cubreplacas y, en columnas con **extremos fresados**, por el apoyo de sus
  extremos (elementos de contacto que solo toman compresión, sin fricción). A partir
  de un cuarto de la profundidad después de las cubreplacas el acero queda elástico:
  el modelo trata del empalme, no del miembro lejos de él.
- **Las cubreplacas** de ala (exteriores e interiores) y de alma. Los rellenos no se
  modelan: reducen la resistencia de los pernos como en §J5.2.
- **Los pernos**: cada uno es un pequeño cubo de un "material de perno" entre el
  acero que rodea el agujero del miembro y el que rodea los agujeros de sus cubreplacas, cuyo corte
  sigue la ley de carga y deformación del Manual, Parte 7,
  R = R<sub>d</sub>(1 − e<sup>−10Δ</sup>)<sup>0.55</sup>, con R<sub>d</sub> la
  resistencia de diseño de un perno (φR<sub>ult</sub> o R<sub>ult</sub>/Ω: corte de
  sus planos con el factor de rellenos, o aplastamiento en el miembro o en las
  cubreplacas). Un resorte rígido a lo largo del perno mantiene las chapas juntas.
  Los pernos apoyan desde el inicio (sin holgura), como en el cálculo analítico.
- **Las soldaduras**: cada par de nodos que la soldadura une, uno de cada pieza,
  queda atado por tres resortes muy rígidos (x, y, z). Las CJP atan toda la cara de
  los dos miembros en la línea del empalme; las PJP solo la garganta efectiva de alas
  y alma, y el resto de la cara apoya por contacto (sin tracción); los filetes de las
  cubreplacas atan los nodos del borde de la cubreplaca a los del ala a lo largo de
  la longitud del filete, y el filete transversal los del extremo de la cubreplaca.
  La fuerza de cada línea de soldadura es la suma de sus resortes. Las vigas CJP
  llevan los agujeros de acceso en el alma.
- **Apoyos y cargas**: el extremo lejano del miembro inferior (o izquierdo) está
  empotrado; el del superior es una sección rígida que recibe las fuerzas aplicadas
  en el centro del empalme, de modo que V, M y P (y Vw, Mw en columnas) son
  exactamente las fuerzas en la línea del empalme.

Con los resultados, cada combinación agrega las verificaciones **FEM: perno de ala
más exigido** y **perno de alma más exigido** (su corte contra la resistencia de
diseño de un perno; pasada la deformación de rotura, Δ<sub>max</sub> = 0.34 in, la
demanda crece con Δ/Δ<sub>max</sub>), la **deformación plástica** de las
cubreplacas y de los miembros (límite 5 %) y, si no convergió, la **carga
alcanzada**. En los soldados se agregan **FEM: filete de las cubreplacas más
exigido** (la fuerza de la línea más cargada repartida en su longitud, con la
resistencia direccional de §J2.4) y **FEM: soldadura de ranura del ala más
traccionada** (contra 0.6 F<sub>EXX</sub> por la garganta en las PJP, o F<sub>y</sub>
del ala en las CJP, Tabla J2.5). El reporte compara la fuerza del perno más exigido con la del grupo en
el diseño analítico y da el giro y el acortamiento del empalme, medidos entre dos
secciones a un cuarto de la profundidad más allá de las cubreplacas. En
**Análisis › Resultados** se ven el esfuerzo de von Mises, la deformación plástica,
el desplazamiento y la malla de cada combinación.

![Modelo CalculiX de un empalme pernado](img/es/empalme_modelo.png)

## Curva momento-giro

En las **vigas**, **Resolver** agrega siempre un modelo más: la curva momento-giro
del empalme; en **columnas** se pide con la casilla **Curva momento-giro con
CalculiX** de **Miembros**. Es el mismo modelo sin otras cargas, con el extremo
cargado girando poco a poco (momento puro) y los pernos con su resistencia nominal
R<sub>ult</sub>: describe el comportamiento del empalme, no su resistencia de diseño.
El giro se mide entre las dos secciones a un cuarto de la profundidad más allá de las
cubreplacas (incluye la flexión elástica de los miembros en ese tramo) y el giro
total llega a 1.5 veces el giro elástico de los miembros con M<sub>p</sub> más
0.03 rad. El empalme con placas de extremo usa su modelo de media unión (vea su
sección).

El reporte da el momento máximo, el momento alcanzado M<sub>u</sub> (cuando el
primer perno llega a Δ<sub>max</sub>, o el máximo de la curva), su relación con el
momento plástico del miembro más débil, M<sub>p</sub> = F<sub>y</sub>Z, y la rigidez
inicial K<sub>i</sub> (secante a M<sub>p</sub>/3) relativa a la del miembro sin
cortar en el mismo tramo, K<sub>i</sub>·L/EI. El botón **Análisis › Curva M-θ**
la muestra.

## Diseño sísmico

En la página **Diseño sísmico** se elige si el miembro pertenece al **sistema
sismorresistente** (AISC 341-22 §D2.5) o a un **pórtico especial a momento** (SMF,
§D2.5 y §E3). Entonces el empalme se diseña para más que las fuerzas del análisis:
**Resolver** agrega a las del proyecto unas **combinaciones de capacidad**, que pasan
por todas las verificaciones como cualquier otra combinación.

- **D2.5b** (columnas): cada ala del empalme resiste al menos
  0.5 R<sub>y</sub>F<sub>y</sub>A<sub>f</sub> del ala menor; la combinación es el momento
  que da esa tracción en el ala.
- **D2.5c** (columnas, con la altura del piso H): cortante M<sub>pc</sub>/H en cada eje,
  con M<sub>pc</sub> = F<sub>y</sub>Z de la columna menor.
- **E3.6g** (columnas de SMF pernadas o soldadas en taller): momento
  R<sub>y</sub>F<sub>y</sub>Z<sub>x</sub> de la columna menor y cortante
  ΣM<sub>pc</sub>/H.
- **R<sub>y</sub>F<sub>y</sub>Z<sub>x</sub>** (vigas de SMF, opcional): el empalme se
  diseña para la resistencia esperada de la viga.

Las fuerzas que vienen de resistencias esperadas se dividen por α<sub>s</sub> (1.0 en
LRFD, 1.5 en ASD). R<sub>y</sub> sale de la Tabla A3.2 para el acero del miembro, o se
escribe. Además, el bloque **AISC 341-22** del reporte revisa:

- la **ubicación** del empalme de columna (§D2.5a): 4 ft (1.2 m) o más sobre la conexión
  viga-columna, o la mitad de la altura libre si esta es menor que 8 ft;
- las **soldaduras PJP** en tracción (§D2.5b): su resistencia de diseño cubre el 200 %
  de la tracción de las combinaciones con la carga sísmica amplificada (Ω0) del
  proyecto;
- las columnas soldadas de **SMF** (§E3.6g): soldadura CJP, es decir, garganta igual al
  espesor del ala;
- los empalmes de viga de **SMF** (§E3.5c): fuera de la **zona protegida**, cuyo largo
  desde la cara de la columna depende de la conexión precalificada (vacío: 1.5 d).

La resistencia requerida de §D2.5b con la carga sísmica amplificada son las
combinaciones con Ω0 del proyecto: agréguelas en **Cargas**. Las notas de instalación
recuerdan los pernos pretensados en agujeros estándar (§D2.2) y las soldaduras de
demanda crítica. Confirme las cláusulas con su copia de AISC 341-22.

## Disposición de pernos

Antes de las combinaciones, el bloque **Disposición de pernos** revisa la
separación mínima (§J3.4, 2⅔ d) y máxima (§J3.6) de los pernos de ala y de alma,
y sus distancias mínimas (§J3.5, Tabla J3.4) y máximas a los bordes de las
cubreplacas y al extremo del miembro. Un perno fuera de estos límites es un
**error** de la disposición: aparece en rojo en la tabla, en el árbol del
proyecto y en el reporte, aunque las resistencias cumplan.

![Cotas de las cubreplacas de ala](img/es/empalme_cotas.png)

## Cargas y reporte

En **Cargas** se escriben los casos de servicio en la sección del empalme (V y M
del eje fuerte, P positiva en compresión y, en columnas, Vw y Mw del eje débil); las
combinaciones ASCE 7 en LRFD o ASD se generan de sus tipos y se pueden editar o
agregar propias. **Análisis › Resolver** calcula todas las combinaciones y la
disposición de pernos y resuelve con CalculiX las combinaciones marcadas y la curva
momento-giro. El reporte (HTML, PDF o Word) tiene los datos, la vista
3D, el esquema de fuerzas, la disposición de pernos, las cargas, el modelo
CalculiX de cada combinación resuelta (resultados, figuras y verificaciones), la
curva momento-giro, las
verificaciones analíticas con su traza de cálculo, el resumen, las
recomendaciones, los requisitos de instalación y el alcance.

## Datos

### Miembros

Viga: perfil W, M, S o HP del catálogo AISC y su acero; los dos tramos son del
mismo perfil. Columna: perfiles superior e inferior y su acero. La
**separación** entre extremos vale 1/2 in en vigas si se deja vacía, y 0 en
columnas. En columnas, **Curva momento-giro con CalculiX** agrega la curva al
resolver (las vigas la tienen siempre).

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

### Soldaduras

| Dato | Para qué |
|---|---|
| Electrodo | Resistencia del metal de aporte, F<sub>EXX</sub> |
| Tamaño y longitud del filete | Filetes longitudinales de cada borde de la cubreplaca, a un lado del empalme |
| Filete transversal | Cierra el extremo de la cubreplaca: suma resistencia y hace U = 1.0 |
| Extremo del miembro al inicio del filete | Tramo sin soldar de la cubreplaca; entra en su longitud de pandeo |
| Soldadura de ranura | PJP con garganta efectiva o CJP (columnas) |
| Gargantas efectivas | De alas y alma, según la Tabla J2.1; vacío en el alma si no se suelda |
| Agujero de acceso | Largo y alto en la viga CJP (§J1.6) |

Solo se habilitan los datos de la configuración elegida.

### Placa de tope y atiezadores

**Placa de tope**: espesor, ancho (a lo largo de las alas), largo (a lo largo del alma),
acero y filete de cada columna todo alrededor; el electrodo está en **Soldaduras**.
**Atiezadores**: número por ala, espesor, acero (vacío: el de la placa), alto y largo
(vacíos: hasta el ala de la columna mayor y h/tan 30°) y filetes a la placa y al ala
(vacíos: CJP).

### Pernos

Diámetro, grado ASTM F3125 y si la rosca queda incluida (N) o excluida (X) del
plano de corte, por separado para las alas y para el alma. Agujeros estándar.
