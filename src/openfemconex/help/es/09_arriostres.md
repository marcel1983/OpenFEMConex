# Arriostres en la placa base

Arriostres diagonales que llegan a la base de la columna por una **cartela**
(placa de nudo) soldada a la placa base y, en las caras del alma, también al ala
de la columna. Es el pie típico de un pórtico arriostrado concéntricamente. La
fuerza de cada arriostre se suma a las fuerzas de la columna en la placa base, y
la cartela, sus soldaduras, la unión del arriostre y el alma de la columna se
revisan aparte.

Los arriostres se definen en **Geometría › Arriostres** (un botón por cara; F1 en
cualquier campo abre su sección de esta ayuda) o en el archivo del proyecto (sección
**Formato del proyecto**). La vista 3D y las figuras del reporte dibujan cada
cartela y el extremo de su arriostre. Las verificaciones (módulo
`openfemconex.brace`) son analíticas y salen en la tabla de verificaciones y en el
reporte, en su propio apartado, y deciden si la conexión cumple igual que las del
modelo FEM. El modelo CalculiX incluye cada cartela, unida a la placa y a la columna
por sus bordes soldados, con la fuerza del arriostre aplicada en la unión (sección
**Modelo CalculiX**); los perfiles W tienen además un modelo propio de sus piezas. Con un sistema sísmico (SCBF u OCBF de AISC 341-22) las
uniones se diseñan con las fuerzas de capacidad de los arriostres (sección **Diseño
sísmico**).

Normas: AISC 360-22 y AISC Manual 16.ª ed. (Parte 9 para la sección de Whitmore y
los elementos de conexión, Parte 13 para el método de fuerzas uniformes). Los
esquemas de este tema son dibujos propios.

## Configuraciones

![Configuraciones de arriostres](img/es/arriostres_configuraciones.png)

Hay un arriostre por cara como máximo, hasta cuatro:

| Cara | Plano de la cartela | Unión de la cartela |
|---|---|---|
| +x, −x | Plano del alma (eje fuerte) | Placa base y cara exterior del ala de la columna I, o solo la placa base |
| +y, −y | Plano de las alas (eje débil), junto al alma | Solo la placa base (se deja una holgura al alma) |

Con columna HSS o tubo, la cartela se suelda solo a la placa base, separada de la
pared por la holgura indicada. Soldar la cartela al alma (caras ±y) o a la pared de
un HSS flexiona esas paredes fuera de su plano; ese caso queda para el modelo
CalculiX.

Perfiles del arriostre:

- **HSS rectangular, cuadrado o redondo** (también tubo PIPE), ranurado y con
  cuatro filetes longitudinales sobre la cartela.
- **Ángulo simple** apernado por su ala larga a un lado de la cartela, o **ángulo
  doble** espalda con espalda con la cartela entre los dos (pernos a cortante
  doble). La línea de gramil de los pernos sigue el eje del arriostre.
- **Perfil W** unido por el alma o por las alas con piezas empernadas a la cartela (ver
  **Arriostre de perfil W**).

## Cómo viaja la fuerza

### Método de fuerzas uniformes

![Fuerzas uniformes en la cartela](img/es/arriostres_fuerzas.png)

La fuerza P del arriostre (positiva en tracción) se reparte entre los dos bordes
soldados de la cartela con el método de fuerzas uniformes del Manual (Parte 13). La
placa base hace el papel de la viga del caso general:

- **e_c**: distancia del eje de la columna al borde de la cartela del lado de la
  columna (la mitad del peralte de la columna en las caras ±x).
- **e_b**: profundidad del punto de trabajo (WP) bajo la cara superior de la placa
  base. Con el WP sobre la placa, e_b = 0.
- **θ**: ángulo del arriostre con la vertical (el dato del proyecto es el ángulo con
  la horizontal, φ = 90° − θ).
- **ᾱ** y **β̄**: centroides reales de las soldaduras a la placa y a la columna,
  medidos desde la esquina de la cartela (cada soldadura empieza después del
  recorte de esquina).

El programa calcula los centroides ideales α y β que cumplen α − β tan θ =
e_b tan θ − e_c (ecuación 13-1) y que quedan más cerca de los reales (ecuaciones
13-26 a 13-29, para dos bordes igual de rígidos). Con ellos, las fuerzas de cada
borde son:

- borde de la placa: cortante **H_b = α P / r** y fuerza normal **V_b = e_b P / r**;
- borde de la columna: cortante **V_c = β P / r** y fuerza normal **H_c = e_c P / r**;

con r = √((α + e_c)² + (β + e_b)²). Como los centroides reales no son los
ideales, quedan pares en los bordes: **M_b = V_b (α − ᾱ)** y **M_c = H_c (β − β̄)**
(ecuaciones 13-22 y 13-24). Con el WP sobre la placa (e_b = 0) el borde de la placa
solo lleva cortante y la componente vertical del arriostre baja por la columna.

Si la cartela va soldada solo a la placa base, ese borde toma toda la fuerza,
**H_b = P sen θ** y **V_b = P cos θ**, con el momento de P respecto del centroide de
la soldadura, **M_b = P [(e_c + ᾱ) cos θ − e_b sen θ]** (caso especial 3 del Manual,
con e_c).

### Fuerzas en la placa base

![Fuerzas del arriostre en la placa base](img/es/arriostres_placa.png)

Para la placa base, los anclajes, la llave de cortante y el concreto, la fuerza del
arriostre actúa en el WP y se suma, combinación por combinación, a las fuerzas de la
columna. En la cara +x, con φ el ángulo con la horizontal:

- **ΔP = −P sen φ** (P de la columna, positiva en compresión: el arriostre en
  tracción levanta la base);
- **ΔV_x = P cos φ**;
- **ΔM_y = ΔV_x (t_p − e_b)**, el momento del cortante respecto de la interfaz placa-
  concreto, donde se dan las cargas de la placa base.

En las caras ±y el cortante es V_y y el momento M_x. Dos arriostres de caras opuestas
de un mismo pórtico, uno en tracción y otro en compresión, suman sus cortantes. La
fuerza del arriostre en cada caso de carga se combina con los mismos factores que
las fuerzas de la columna.

## Datos

En **Geometría › Arriostres**, los botones +x, −x, +y y −y eligen la cara (un punto
marca las caras con arriostre) y la casilla **Arriostre en la cara** lo agrega o lo
quita. Al quitarlo, sus datos se conservan mientras el proyecto siga abierto. Los
campos de pernos aparecen con ángulos y perfiles W, los de la ranura solo con HSS y los de
las piezas solo con perfiles W.

### Arriostre

- **Cara**: +x, −x, +y o −y.
- **Ángulo**: del eje del arriostre con la horizontal, entre 15° y 75°.
- **Tipo y perfil**: HSS (o tubo) por su designación del catálogo AISC; ángulo simple
  o doble por la designación de **un** ángulo (por ejemplo L4X4X1/2); perfil W por su
  designación (por ejemplo W8X35).
- **Acero**: A500 Gr. C para HSS, A36 para ángulos y A992 para perfiles W si no se indica
  otro.
- **Punta**: distancia del WP al extremo del arriostre, medida sobre su eje. Fija la
  posición de la unión dentro de la cartela. En un perfil W es el extremo de sus piezas.
- **e_b**: profundidad del WP bajo la cara superior de la placa base.

HSS: tamaño de los filetes, largo de cada filete sobre la ranura (l) y holgura de la
ranura (ancho de la ranura menos el espesor de la cartela).

### Cartela

- **Espesor y acero**.
- **Largo** sobre la placa base y **altura** sobre la columna: mínimos de los
  bordes soldados. El contorno es la envolvente de la esquina, esos dos bordes y la
  lengüeta que recibe al arriostre, cortada en la placa y en la columna.
- **Borde más allá de la unión** (a lo largo del arriostre) y **borde lateral** (a
  cada lado de la unión).
- **Recorte de esquina**: las soldaduras empiezan a esa distancia de la esquina.
- **Soldada a la columna** o con **holgura** a la columna.
- **Filetes** a la placa base y a la columna.
- **K**: factor de longitud efectiva de la franja de Whitmore en compresión (0.65 por
  defecto).

### Pernos del arriostre

Diámetro, grado, roscas incluidas o excluidas, pernos por línea (al menos 2),
líneas de gramil (1 o 2), paso, separación entre líneas, gramil desde el talón del
ángulo (la mitad del ala si se deja en 0) y distancia del perno más cercano al WP al
extremo del ángulo. Con un perfil W solo se piden aquí el diámetro, el grado y las roscas; el
resto está en **Arriostre de perfil W**.

### Cargas del arriostre

La fuerza axial del arriostre en cada caso de carga (tracción positiva). Las
combinaciones son las del proyecto.

## Arriostre de perfil W

![Arriostre de perfil W](img/es/ar_perfil_w.png)

El **alma** del arriostre va en el plano de la cartela, en cualquiera de las cuatro caras. El
perfil termina antes de la cartela y la fuerza pasa por piezas empernadas a ella. Son las
mismas uniones, con el mismo cálculo, que en el nudo viga-columna:

- **Unido por el alma**: a cada lado, una **T** (con su ala contra el alma del arriostre y la
  cartela) o **dos ángulos** espalda con espalda. Es la unión más simple, para fuerzas
  moderadas. Como las alas quedan sin unir, el factor U reduce la sección neta.
- **Unido por las alas**: cuatro **ángulos** por la cara exterior de las alas, uno a cada lado de
  la cartela en cada ala. Con **placas en el alma** se unen las alas y el alma, U = 1, y la
  fuerza se reparte según las áreas. Sin placas, toda la fuerza pasa por los ángulos.

Las piezas van **empernadas o soldadas** al arriostre; a la cartela, siempre empernadas, con los
pernos de **Pernos del arriostre**. La **punta** es aquí el extremo de las piezas, el más
cercano al punto de trabajo. La distancia de los pernos de la cartela al arriostre fija dónde
termina el perfil W, que no debe tocar la cartela (al menos 10 mm entre los dos). Los campos que
no aplican a la unión elegida se ocultan.

Qué se verifica, además de la cartela, sus soldaduras y la columna:

- **Arriostre**: fluencia; rotura con U de la tabla D3.1; bloque de cortante del alma y de las
  alas; pernos en su espesor.
- **Piezas**: fluencia, rotura, bloque de cortante, pernos o filetes, y compresión en el tramo
  entre la cartela y el arriostre (K = 1.2, con el menor radio de giro).
- **Cartela**: pernos y bloque de cortante de cada grupo, la franja que recibe la fuerza de cada
  ala, y la sección de Whitmore, que suma las franjas de los grupos sin contar dos veces donde
  se cruzan.
- **Rellenos**: con más de 1/4 in en total bajan la resistencia a cortante de los pernos (J5.2) y,
  en piezas soldadas, su espesor se descuenta del filete. Una cartela mucho más gruesa que el
  alma puede gastar casi todo el filete de las placas del alma.
- **Excentricidad de los ángulos de las alas**: no se cuenta si la distancia entre los centros de
  sus dos uniones es al menos 4 veces el gramil (Thornton). Si no, el programa lo marca como
  error.
- **Espacio**: las piezas caben en el alma y en las alas, el arriostre libra la placa base y la
  columna, y queda sitio para la tuerca de los anclajes (ver **Detalles**).

Con piezas soldadas, el **filete transversal** en el extremo de cada pieza evita que los filetes
solo a lo largo bajen el factor U; su resistencia no se cuenta.

Con un sistema sísmico, un OCBF admite las dos uniones. Un SCBF pide la unión por las alas **con
placas en el alma**, porque el área neta efectiva no puede ser menor que la bruta. Si los pernos
agujerean las alas del arriostre, se refuerza con una placa en cada ala (ver **Refuerzo de la
sección neta**); con las piezas soldadas no hace falta.

Al resolver, cada arriostre W tiene además un modelo CalculiX propio, con la cartela, los pernos,
las piezas y el extremo del perfil (ver **Extremo de los arriostres W**). En el veredicto rige lo
mayor entre las fórmulas y ese modelo.

## Estados límite y cómo se calculan

### Extremo del arriostre

- **Fluencia en tracción** del área bruta (D2).
- **Rotura en tracción** del área neta efectiva A_e = U A_n (D2, D3):
  - HSS ranurado: A_n = A_g − 2 t (t_g + holgura); U del caso 5 de la tabla D3.1
    (redondo: x̄ = R sen θ/θ − t_p/2 y U = [1 + (x̄/l)^3.2]^−10; rectangular:
    x̄ = b − (2b² + tH − 2t²)/(2H + 4b − 4t) y U = 1 − x̄/l, con H en el plano de la
    cartela y b la mitad de B).
  - Ángulos: A_n descuenta un agujero (d_h + 1/16 in) por línea en cada ángulo; U es
    el mayor del caso 2 (1 − x̄/l) y del caso 8 (0.80 con 4 o más pernos por línea,
    0.60 con 3).
- **Soldaduras del HSS**: cuatro filetes longitudinales, R_n = 4 × 0.60 F_EXX ×
  0.707 w × l_e, con el largo efectivo de J2.2b si l > 100 w; **rotura por cortante
  de la pared del HSS** a lo largo de los cuatro filetes y **fluencia y rotura por
  cortante de la cartela** en sus dos caras (J4.2).
- **Pernos**: la resistencia del grupo es la suma, perno por perno, del menor entre
  cortante (J3.7), aplastamiento 2.4 d t F_u y desgarramiento 1.2 l_c t F_u (J3.11),
  en los ángulos y en la cartela. En compresión no se revisa el desgarramiento.
- **Bloque de cortante de los ángulos** (J4.3): cortante a lo largo de la línea de
  pernos desde el extremo del ángulo y tracción hasta la punta del ala.

### Sección de Whitmore y pandeo

![Sección de Whitmore y longitudes de Thornton](img/es/arriostres_whitmore.png)

La fuerza se abre 30° a cada lado desde el inicio de la unión hasta su final: el
ancho de Whitmore es **l_w = H + 2 l tan 30°** en el HSS (en la punta del HSS) y
**l_w = g + 2 (n − 1) s tan 30°** con pernos (en el perno más cercano al WP). Solo se
cuenta la parte de l_w que queda dentro de la cartela.

- **Fluencia en tracción**: φ F_y l_w t_g (J4.1a).
- **Rotura en tracción** con pernos: φ F_u (l_w − n_l (d_h + 1/16)) t_g (J4.1b).
- **Pandeo en compresión** (J4.4): franja de ancho l_w con L_c = K (L1 + L2 + L3)/3,
  donde L1, L2 y L3 son las distancias del centro y de los extremos de la sección de
  Whitmore al borde de la cartela, hacia el WP, paralelas al arriostre (Thornton).
  r = t_g/√12; si L_c/r ≤ 25, P_n = F_y A_g, y si no, el capítulo E. En las
  combinaciones de capacidad de SCBF la longitud es distinta (ver **Verificaciones
  sísmicas**).
- **Bloque de cortante de la cartela** (J4.3): con el HSS, dos planos de cortante a lo
  largo de los filetes y uno de tracción de ancho H; con dos líneas de pernos,
  cortante a lo largo de las líneas hasta el borde y tracción entre ellas.

### Bordes soldados de la cartela

En cada borde soldado (a la placa base y a la columna) con las fuerzas del método de
fuerzas uniformes:

- **Soldadura**: doble filete por unidad de largo con f_v = V/L, f_n = N/L +
  6 M/L² en el extremo, y la demanda mayor entre el pico y 1.25 veces el promedio
  (recomendación del Manual, Parte 13), contra 2 × 0.60 F_EXX (1 + 0.5 sen^1.5 θ)
  × 0.707 w (J2.4). La compresión también se toma en la soldadura (sin contar
  apoyo por contacto).
- **Cartela en el borde**: M_r/M_c + (P_r/P_c)² + (V_r/V_c)⁴ ≤ 1 (ecuación 9-1 del
  Manual), con P_c = φ F_y t L, V_c = φ 0.60 F_y t L y M_c = φ F_y t L²/4.
- **Tamaño mínimo y largo mínimo** de los filetes (J2.2b).

### Alma de la columna

Con la cartela soldada al ala (caras ±x), la fuerza normal H_c del borde de la
columna entra por el ala sobre el alma: **fluencia local del alma** (J10.2) y, si
comprime, **aplastamiento local del alma** (J10.3), ambas con l_b = largo de la
soldadura y con la fórmula de extremo de miembro, porque la cartela está al pie de
la columna. La flexión local del ala no aplica porque la carga va sobre el alma.

### Detalles

- **Unión dentro de la cartela**: las esquinas de la zona de soldaduras o de
  pernos quedan dentro del contorno (no lo cortan la placa ni la columna).
- **Holgura del arriostre** a la placa base y a la columna: al menos 10 mm (valor
  adoptado por el programa).
- **Pernos**: separación mínima y máxima, distancia mínima al extremo del ángulo y a
  los bordes de la cartela (J3.4, J3.5, J3.6).
- **Cartela dentro de la placa base**: el extremo del borde soldado, e_c + L_p desde
  el eje de la columna, no pasa del borde de la placa menos el tamaño del filete.
- **Holgura a las arandelas de los anclajes**: para los anclajes cuya arandela cae a
  lo largo de la cartela, la distancia del eje del anclaje al plano de la cartela es
  al menos la mitad de la arandela más la mitad del espesor de la cartela más el
  filete. Si no, la arandela choca con la cartela o con su soldadura.
- **Espacio para la tuerca bajo un arriostre W**: un perfil W y sus piezas son anchos y pueden
  quedar encima de los anclajes. Del arriostre a la placa base, sobre la arandela de cada
  anclaje que queda debajo, debe haber al menos 3 diámetros del anclaje (arandela, tuerca y
  rosca que sobresale) más 10 mm. El arriostre y sus piezas se toman como un bloque desde la
  punta. Es un criterio del programa y no incluye el espacio de la llave.

## Diseño sísmico

Con un sistema sísmico, las uniones de los arriostres y la placa base se diseñan con
las fuerzas que los arriostres pueden entregar (AISC 341-22), no con las del
análisis. Se elige en **Geometría › Arriostres**, en el recuadro **Diseño sísmico**,
para todos los arriostres del proyecto: **Ninguno**, **OCBF** (pórtico
concéntricamente arriostrado ordinario, capítulo F1) o **SCBF** (especial, capítulo
F2). Cada arriostre lleva además su **longitud** entre puntos de trabajo y su factor
**K**, para la resistencia esperada en compresión y la esbeltez.

![Zona libre 2t y fuerzas de capacidad](img/es/arriostres_sismico.png)

### Resistencias esperadas

- R_y y R_t de la tabla A3.2 de AISC 341-22: perfiles HSS y tubos (A500 Gr. B 1.4 y
  1.3; Gr. C 1.3 y 1.2; A53 1.6 y 1.2; A1085 1.25 y 1.15), perfiles laminados como
  los ángulos (A36 1.5 y 1.2; A572 Gr. 50 1.1 y 1.1) y placas para la cartela (A36
  1.3; A572 Gr. 50 1.1). Un acero que no está en la tabla da un error.
- Tracción: T_exp = R_y F_y A_g.
- Compresión: F_ne del capítulo E de AISC 360-22 con R_y F_y en lugar de F_y y la
  esbeltez K L/r. En SCBF, C_exp = min(R_y F_y A_g, F_ne A_g/0.877) (F2.3); en OCBF,
  min(R_y F_y A_g, F_ne A_g) (F1.6a). Sin longitud, C_exp = R_y F_y A_g.
- Poscrítica (SCBF): 0.3 C_exp.
- r es el menor radio de giro: del HSS, r_z del ángulo simple y, para el ángulo
  doble, el menor de la sección de los dos ángulos separados por la cartela (sin
  la esbeltez modificada de E6).
- Todas las fuerzas requeridas se dividen por α_s: 1.0 en LRFD y 1.5 en ASD.

### Fuerzas de capacidad

- **SCBF** (F2.3, F2.6c): cada combinación sísmica se reemplaza por dos análisis.
  Si el proyecto tiene las combinaciones con Ω0, se reemplazan esas y las demás
  combinaciones sísmicas quedan con las fuerzas del análisis.
  - **(a)**: cada arriostre a su resistencia esperada: T_exp/α_s si la parte
    sísmica de su fuerza en la combinación lo tracciona, C_exp/α_s si lo comprime.
  - **(b)**: los arriostres comprimidos a su resistencia poscrítica 0.3 C_exp/α_s
    y los traccionados a T_exp/α_s.

  Las combinaciones nuevas se llaman como la original más ` SCBF-a` o ` SCBF-b`.
  Las fuerzas de la columna son las de la combinación original. La placa base, los
  anclajes y el modelo CalculiX reciben las fuerzas de capacidad de los arriostres,
  sumadas a las de la columna (D2.6).
- **OCBF** (F1.6a): en las combinaciones con sobrerresistencia (Ω0) la fuerza del
  arriostre es la de la combinación, limitada a T_exp/α_s en tracción y a
  C_exp/α_s en compresión. El proyecto necesita esas combinaciones: indique Ω0 en
  **Cargas**.

La primera fila de cada arriostre en estas combinaciones, **Fuerza de diseño por
capacidad**, muestra R_y, R_t, T_exp, F_ne, C_exp y la fuerza usada. Es una traza,
no una verificación.

### Verificaciones sísmicas

En las combinaciones de capacidad:

- El arriostre como miembro (fluencia y rotura de la sección neta) no se revisa,
  porque se diseña con las otras combinaciones (excepción de F2.6c.1 a J4.1). Sus
  demás estados límite en la unión (soldaduras del HSS, pared del HSS, pernos y
  bloque de cortante del ángulo) usan R_y F_y y R_t F_u (A3.2).
- La cartela, sus soldaduras y el alma de la columna se revisan como siempre, con
  la fuerza de capacidad.
- En SCBF, el pandeo de la cartela usa L_c = K L1, con L1 medida sobre el eje del
  arriostre, si es mayor que el promedio de las tres longitudes. La zona libre para la
  rotación alarga la cartela en el eje, y los extremos de una sección de Whitmore ancha,
  que quedan junto a los bordes, bajarían el promedio. Es la longitud de los ejemplos
  5.3.9 y 5.3.10 del Seismic Design Manual y 6.1a de la Guía de Diseño 29.

En los dos sistemas se revisa además la **relación ancho a espesor** del arriostre con los
límites de la tabla D1.1a: ductilidad moderada en OCBF (F1.5a) y alta en SCBF (F2.5a). Vale
para las paredes del HSS (o D/t si es redondo), las alas de los ángulos y las alas y el alma del
perfil W (el alma según su fuerza axial). Un perfil que no cumple se pandea localmente después de
pocos ciclos; hay que elegir uno más compacto.

Y además, en SCBF:

- **Esbeltez**: K L/r ≤ 200 (F2.5b(a)), si se dio la longitud.
- **Área neta efectiva**: A_e ≥ A_g (F2.5b(c)). Un HSS ranurado casi nunca cumple
  sin refuerzo: hay que reforzar la sección neta con placas soldadas (ver
  **Refuerzo de la sección neta**).
- **Zona libre lineal 2t** (F2.6c.3(b)): la línea de restricción es perpendicular al
  eje del arriostre y pasa por el extremo de los bordes soldados de la cartela que
  queda más lejos del punto de trabajo. Del extremo del arriostre a esa línea,
  medido sobre el eje, debe haber al menos 2 t_g (en un perfil W, desde el extremo de sus
  piezas). Así la cartela puede rotar cuando
  el arriostre pandea fuera del plano. La alternativa de la zona elíptica 8t no
  se revisa.
- **Soldaduras de la cartela** a la placa y a la columna (F2.6c.4): resistencia
  disponible de los dos filetes, por unidad de largo, al menos 0.6 R_y F_y t_g/α_s,
  con R_y de la placa de la cartela. Esta regla no reemplaza la revisión con las
  fuerzas del método de fuerzas uniformes, que sigue en la tabla.

### Refuerzo de la sección neta

![Placas de refuerzo de la sección neta](img/es/arriostres_refuerzo.png)

Cuando A_e < A_g, la sección neta del arriostre se refuerza con placas soldadas que
cruzan la **sección reducida**: el fin de la ranura en un HSS, o el perno más alejado
del punto de trabajo en los ángulos (por ahí pasa toda la fuerza del arriostre).

- **HSS rectangular o cuadrado**: una placa en cada pared paralela a la cartela (las
  que no tienen ranura), centrada en la pared.
- **Ángulo simple o doble**: una placa en la cara exterior del ala saliente de cada
  ángulo, centrada en el ala. No toca los pernos, que están en el ala conectada.
- Cada placa lleva un filete a lo largo de cada borde largo, del lado de la cartela
  (`l_antes`, hacia el extremo del arriostre) y más allá de la sección reducida
  (`l_después`).
- **HSS redondo o PIPE**: una barra plana o cuadrada a cada lado, por fuera del tubo y a
  90° de la ranura. Solo toca el tubo en el medio: entre sus bordes y la pared queda una
  separación g = D/2 − √((D/2)² − (b_r/2)²), que no debe pasar de 3/16 in (AWS D1.1). Por
  eso convienen barras angostas y gruesas, por ejemplo cuadradas.
- **Perfil W unido por las alas con placas en el alma**: una placa en cada ala, bajo los ángulos,
  cuando estos van empernados al arriostre. Empieza en el extremo del arriostre, así que no se
  pide `l_antes`.
- La ranura sigue más allá de los filetes del HSS, hasta librar la cartela. La placa cruza
  también ese tramo: su largo total es `l_antes` + el borde de la cartela más allá de la
  unión + `l_después`.

Datos (Geometría › Arriostres › Refuerzo de la sección neta): espesor y ancho de cada
placa, los dos largos, el acero (A572 Gr. 50 si se deja vacío) y el filete. Sin
espesor no hay refuerzo.

**Área neta efectiva reforzada.** AISC no da un factor U para la sección reforzada.
El programa usa la forma general de la Tabla D3.1 (1 − x̄/l) con el centroide del
arriostre y las placas juntos. Es una interpretación del programa:

- A_r = n_r t_r b_r (n_r = 2 en HSS y ángulo doble, 1 en ángulo simple).
- d_r: del plano de la unión al centroide de una placa. En el HSS, B/2 + t_r/2
  (D/2 + t_r/2 si es redondo) desde el eje de la cartela. En los ángulos, la mitad del ala saliente desde el
  dorso del ala conectada.
- x̄_r = (A_n x̄ + A_r d_r)/(A_n + A_r), con x̄ del arriostre solo (el mismo de la
  rotura de la sección neta; en un HSS redondo, medido también desde el eje de la
  cartela: R sen θ/θ).
- U_r = 1 − x̄_r/l, con l el largo de los filetes del HSS o la distancia entre el
  primer y el último perno.
- A_e = U_r (A_n + A_r). Esta A_e se usa en la verificación sísmica A_e ≥ A_g y en
  la rotura de la sección neta de las demás combinaciones, con el menor F_u del
  arriostre y de las placas.

**Verificaciones de las placas:**

- **Acero** (SCBF): F_y de las placas no menor que F_y del arriostre.
- **Filetes y metal base a cada lado de la sección reducida.** En las combinaciones
  de capacidad SCBF, cada placa debe poder desarrollar su resistencia esperada
  R_y F_y t_r b_r/α_s a cada lado (R_y de placas, Tabla A3.2). En las demás
  combinaciones, cada placa toma la parte de la fuerza que le toca por área en la
  sección reducida. Resistencia de los dos filetes: 2 × 0.60 F_EXX (0.707 w) l_e
  (J2.4, con el largo efectivo de J2.2b). Metal base: rotura por cortante
  0.60 F_u A_nv en las dos líneas de filete, con la pared o el ala, o la placa, la que
  dé menos (J4.2).
- **Detalles**: tamaños mínimo y máximo del filete y largo mínimo 4w (J2.2b). Cada
  filete al menos tan largo como el ancho de la placa (J2.2b, platinas con filetes
  longitudinales). La placa y sus dos filetes caben en la parte plana: b_r + 2w ≤
  H − 3t en el HSS, o el ancho del ala saliente en los ángulos. `l_antes` no pasa del
  extremo del arriostre.

El modelo CalculiX no incluye las placas, porque tampoco representa el arriostre:
la fuerza del arriostre se aplica en la cartela. Las placas se dibujan en la vista 3D
y se revisan solo con las fórmulas de arriba.

### Anclajes en sismo

Con un sistema sísmico, en las combinaciones sísmicas, las resistencias del
concreto en tracción de los anclajes (arrancamiento, extracción y desprendimiento
lateral) se multiplican por 0.75 (ACI 318-19 17.10.5.4). Lo mismo ocurre con
cualquier placa base marcada como sísmica en el proyecto (`"seismic": true` en
`base_plate`). Los requisitos de ductilidad de 17.10.5.3 (anclaje dúctil, fuerza
limitada por el mecanismo o con Ω0) no se revisan: el diseñador debe elegir uno.

## Modelo CalculiX

Cada cartela es un sólido de hexaedros (dos capas en el espesor) con su contorno
real, incluida la lengüeta que recibe al arriostre. No comparte nodos con la placa ni
con la columna: sus bordes soldados, desde el recorte de esquina, quedan **pegados**
(`*TIE`) a la cara superior de la placa y a la cara exterior del ala de la columna. Si
la cartela no está soldada a la columna, solo se pega a la placa.

La fuerza del arriostre de cada combinación se reparte sobre los nodos de la zona de
la unión (el tramo de los filetes del HSS o de los pernos, con su ancho), en la
dirección del eje del arriostre, que pasa por el punto de trabajo. El resto de las
cargas (las de la columna) se aplica en la cabeza de la columna. Así las fuerzas
totales en la base son las mismas que en el camino analítico, pero la placa recibe la
fuerza del arriostre donde realmente entra: bajo la cartela.

Con el modelo se revisa, además de lo que ya revisa la placa base:

- **Deformación plástica de la cartela**: el mayor promedio por elemento de la
  deformación plástica equivalente, con el mismo límite que la placa.
- **Soldaduras de la cartela a la placa y a la columna**: las tensiones del borde
  soldado de la cartela, integradas en su espesor en tramos de unos 1.5 elementos,
  dan la fuerza normal y la cortante por unidad de largo. El tramo más cargado se
  compara con los dos filetes (J2.4, con el aumento por dirección). Como en la
  soldadura columna-placa, la compresión se supone transmitida por contacto.
- **Flexión local de la placa bajo la cartela**: la cubre la deformación plástica de
  la placa y la flexión por la tracción de los anclajes, porque la fuerza del
  arriostre ya entra por la cartela.

Las revisiones analíticas de la cartela (método de fuerzas uniformes, Whitmore,
pandeo, bloque de cortante) se mantienen: el modelo no representa los agujeros ni
los filetes del arriostre.

### Extremo de los arriostres W

El modelo de la placa base recibe la fuerza en la cartela y no ve el perfil W. Por eso
cada arriostre W se resuelve también aparte, en cada combinación en que tiene fuerza:

- **Qué incluye**: la cartela, el extremo del perfil W, las T, ángulos o placas, sus
  pernos, sus filetes y las placas de refuerzo de las alas, con contacto entre las piezas.
- **Apoyo**: los bordes soldados de la cartela están fijos, porque la placa base y la
  columna son mucho más rígidas que la cartela fuera de su plano. Sus soldaduras se revisan en
  el modelo de la placa base.
- **Carga**: la fuerza de la combinación entra por el extremo del tramo de arriostre, en su
  eje. Ese extremo se mueve libremente hacia los lados, pero no gira fuera del plano.
- **Imperfección**: la cartela tiene una curvatura inicial de 1/200 de su largo sin apoyo
  (al menos 2 mm), para que el pandeo aparezca en compresión.
- **Sismo**: en las combinaciones de capacidad de AISC 341-22 el arriostre tiene su
  resistencia esperada (R_y F_y y R_t F_u).

Se revisan los pernos (por su deformación, con la curva del Manual, Parte 7), los filetes
(J2.4) y la deformación plástica de la cartela, de las piezas y del arriostre. Los rellenos se
suponen rígidos. Las piezas tienen sus agujeros, pero el modelo no incluye la rotura: la sección neta y
el bloque de cortante se revisan con las fórmulas. Las combinaciones con la misma fuerza comparten el cálculo. Si el
modelo no llega a toda la carga, la conexión no cumple.

**Curva fuerza-desplazamiento**: el botón **Resolver** agrega dos curvas por arriostre W, en
tracción y en compresión, hasta pasar la resistencia de la unión. Usan las resistencias
nominales, sin factores, y no entran al veredicto. Dan la rigidez inicial K_i, la fuerza máxima
y lo que la limita (un perno, un filete o el pandeo de la cartela). Se apagan con la casilla
**Curvas fuerza-desplazamiento** de **Geometría › Arriostres**.

Para ver estos resultados en 3D, elija el arriostre en **Pieza**, en el grupo de resultados de
la pestaña **Análisis**. Los archivos quedan en la carpeta `arriostres`, dentro de la de
resultados.

## Formato del proyecto

Los arriostres van en la lista `braces` del bloque `openfemconex` del archivo
`.ocnx`. Los valores llevan unidades. El ejemplo `examples/placa_base_arriostres.ocnx`
tiene un HSS en +x y un ángulo doble en −x, sobre una placa alargada en x para que
quepan las cartelas, con los anclajes fuera del plano de las cartelas.

```json
"openfemconex": {
  "braces": [
    {"name": "A1", "face": "+x", "angle": 45, "kind": "hss",
     "section": "HSS6X6X3/8", "tip": "420 mm", "eb": "0 mm",
     "weld": "8 mm", "weld_length": "250 mm", "slot_gap": "3 mm",
     "gusset": {"thickness": "19 mm", "length": "320 mm", "height": "350 mm",
                "edge": "25 mm", "side": "25 mm", "clip": "20 mm",
                "to_column": true, "weld_plate": "10 mm", "weld_column": "10 mm",
                "k": 0.65},
     "forces": {"D": "-20 kN", "E": "400 kN"}},
    {"face": "-x", "angle": 45, "kind": "double_angle", "section": "L4X4X1/2",
     "grade": "ASTM A36", "tip": "420 mm",
     "bolts": {"diameter": "7/8 in", "grade": "ASTM F3125 Gr. A325",
               "threads": "N", "rows": 4, "lines": 1, "pitch": "3 in",
               "end": "1.5 in"},
     "gusset": {"thickness": "16 mm", "length": "320 mm", "height": "350 mm",
                "edge": "40 mm", "side": "40 mm"},
     "forces": {"D": "-20 kN", "E": "-300 kN"}}
  ]
}
```

`kind` es `hss`, `angle`, `double_angle`, `w_web` (perfil W unido por el alma) o
`w_flanges` (por las alas). Con `"to_column": false` la cartela va
soldada solo a la placa base, separada de la columna por `gap`.

Los datos de las piezas de un perfil W empiezan por `w_` y son los mismos del nudo viga-columna:

```json
{"face": "+x", "angle": 45, "kind": "w_web", "section": "W8X35", "tip": "480 mm",
 "w_part": "tee", "w_section": "WT5X15", "w_gage": "3 1/2 in",
 "w_rows": 4, "w_pitch": "3 in", "w_end": "1 1/2 in", "w_free": "2 1/2 in",
 "w_joint": "bolts", "w_brace_rows": 4, "w_brace_pitch": "3 in", "w_edge": "1 1/2 in",
 "bolts": {"diameter": "7/8 in", "grade": "ASTM F3125 Gr. A325", "threads": "X"},
 "gusset": {"thickness": "16 mm", "length": "320 mm", "height": "350 mm"},
 "forces": {"D": "-20 kN", "E": "300 kN"}}
```

- `w_part`: `tee` o `angles` (`w_web`). `w_section`, `w_grade`: perfil y acero de las piezas;
  `w_long`: el ala larga del ángulo contra la cartela o el alma. `w_gage`: gramil.
- `w_rows`, `w_pitch`, `w_end`: pernos a la cartela. `w_free`: del último de ellos al arriostre.
- `w_joint`: `bolts` (`w_brace_rows`, `w_brace_pitch`, `w_edge`) o `weld` (`w_weld`,
  `w_weld_length`, `w_weld_end` para el filete transversal).
- `w_flanges`: `w_gusset_gage` y `w_flange_gage` (gramiles en la cartela y en las alas) y, con
  `"w_plates": true`, las placas del alma: `w_plate_thickness`, `w_plate_width`,
  `w_plate_rows`, `w_plate_lines`, `w_plate_gage` y `w_plate_weld_length`.

Ejemplos: `examples/placa_base_arriostres_w.ocnx` (OCBF, dos W8X35 unidos por el alma con T
empernadas) y `examples/placa_base_arriostre_w_scbf.ocnx` (SCBF, un W6X25 con ángulos en las
alas y placas en el alma, soldados al arriostre).

Refuerzo de la sección neta: en cada arriostre, un bloque `reinforcement` con
`thickness`, `width`, `before` (del lado de la cartela), `beyond` (más allá de la
sección reducida), `grade` y `weld`:

```json
"reinforcement": {"thickness": "12 mm", "width": "75 mm", "before": "200 mm",
                  "beyond": "200 mm", "grade": "ASTM A572 Gr. 50", "weld": "8 mm"}
```

Diseño sísmico: `"brace_system": "SCBF"` (u `"OCBF"`) en el bloque `openfemconex`, y en
cada arriostre `"length"` (entre puntos de trabajo, con unidades) y `"k"` (1.0 si se
omite). El ejemplo `examples/placa_base_arriostres_scbf.ocnx` es un pórtico parecido como
SCBF, con perfiles compactos y más carga muerta, las combinaciones de ASCE 7-22 y Ω0 = 2, y placas de refuerzo de la sección
neta en sus dos arriostres. Las fuerzas de capacidad llevan el cortante a 1200 kN, así
que la placa (70 mm), la llave (500 × 75 mm, filetes de 22 mm), los anclajes (1¾ in,
h_ef = 635 mm) y la soldadura de la columna (14 mm) son mayores que en
`placa_base_arriostres.ocnx`.

`"brace_curves": false` en el bloque `openfemconex` apaga las curvas fuerza-desplazamiento de
los arriostres W.

## Limitaciones

- Solo AISC 360-22, LRFD o ASD según la combinación.
- Diseño sísmico: no se revisan la zona libre elíptica 8t, la excepción de
  F2.6c.1(b) (la mayor fuerza que el sistema puede entregar) ni la excepción de F2.6c.4 (soldaduras para las fuerzas y la flexión
  débil de la cartela). Tampoco las zonas protegidas ni las soldaduras de demanda
  crítica.
- No revisa el arriostre como miembro (pandeo global del arriostre, ángulo simple
  excéntrico), ni la excentricidad fuera del plano del ángulo simple.
- No revisa el pandeo del borde libre de la cartela.
- El camino analítico de la Guía de Diseño 1 usa las fuerzas totales; la flexión
  local de la placa bajo la cartela la revisa el modelo CalculiX.
- El modelo del extremo de un arriostre W es aparte del de la placa base: tiene fijos los
  bordes soldados de la cartela y no reparte la fuerza entre la placa y la columna. No
  incluye filetes transversales.
- El modelo CalculiX no incluye las cartelas cuando hay una columna opuesta (pernos
  pasantes).
- El U del refuerzo de la sección neta es una
  interpretación del programa (ver **Refuerzo de la sección neta**).
