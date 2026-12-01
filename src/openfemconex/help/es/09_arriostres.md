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
**Modelo CalculiX**). El diseño sísmico (pórticos SCBF y OCBF de AISC 341-22) viene
en la fase siguiente.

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
campos de pernos aparecen solo con ángulos, y los de la ranura solo con HSS.

### Arriostre

- **Cara**: +x, −x, +y o −y.
- **Ángulo**: del eje del arriostre con la horizontal, entre 15° y 75°.
- **Tipo y perfil**: HSS (o tubo) por su designación del catálogo AISC; ángulo simple
  o doble por la designación de **un** ángulo (por ejemplo L4X4X1/2).
- **Acero**: A500 Gr. C para HSS y A36 para ángulos si no se indica otro.
- **Punta**: distancia del WP al extremo del arriostre, medida sobre su eje. Fija la
  posición de la unión dentro de la cartela.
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
extremo del ángulo.

### Cargas del arriostre

La fuerza axial del arriostre en cada caso de carga (tracción positiva). Las
combinaciones son las del proyecto.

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
  r = t_g/√12; si L_c/r ≤ 25, P_n = F_y A_g, y si no, el capítulo E.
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
  los bordes de la cartela (J3.3, J3.4, J3.5).
- **Cartela dentro de la placa base**: el extremo del borde soldado, e_c + L_p desde
  el eje de la columna, no pasa del borde de la placa menos el tamaño del filete.
- **Holgura a las arandelas de los anclajes**: para los anclajes cuya arandela cae a
  lo largo de la cartela, la distancia del eje del anclaje al plano de la cartela es
  al menos la mitad de la arandela más la mitad del espesor de la cartela más el
  filete. Si no, la arandela choca con la cartela o con su soldadura.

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

`kind` es `hss`, `angle` o `double_angle`. Con `"to_column": false` la cartela va
soldada solo a la placa base, separada de la columna por `gap`.

## Limitaciones

- Solo AISC 360-22, LRFD o ASD según la combinación.
- Sin requisitos sísmicos todavía: la fuerza del arriostre es la del análisis. Las
  fuerzas de capacidad y la zona libre 2t de AISC 341 vienen en la fase sísmica.
- No revisa el arriostre como miembro (pandeo global del arriostre, ángulo simple
  excéntrico), ni la excentricidad fuera del plano del ángulo simple.
- No revisa el pandeo del borde libre de la cartela.
- El camino analítico de la Guía de Diseño 1 usa las fuerzas totales; la flexión
  local de la placa bajo la cartela la revisa el modelo CalculiX.
- El modelo CalculiX no incluye las cartelas cuando hay una columna opuesta (pernos
  pasantes).
