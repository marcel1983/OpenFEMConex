# Nudos libres: el núcleo

El paquete `openfemconex.free_joint` calcula con CalculiX un nudo de forma cualquiera, descrito
por piezas. Se usa desde la ventana (tipo *Nudo libre*, abajo) o desde Python. **Todavía no hay
comprobaciones de la norma, reporte ni pandeo**: el programa da fuerzas, esfuerzos y deformaciones,
y nunca dice que el nudo cumple.

## Descripción

Un nudo (`FreeJoint`) son barras (`Member`, perfiles W con su dirección, giro y excentricidad) y
una lista ordenada de operaciones:

| Operación | Qué hace |
|---|---|
| `Cut` | Corta una barra con la cara de una pieza o con un plano |
| `Plate` | Placa plana de contorno cualquiera, en los ejes del nudo o de una barra |
| `EndPlate` | Placa contra la cara de una pieza, en el extremo de una barra que se corta a ella |
| `Bolts` | Pernos a través de dos o más piezas paralelas en contacto |
| `Weld` | Filetes, o penetración completa (`size=0`), en los bordes de una pieza que tocan a otra |

Las piezas de una barra se llaman `barra.web`, `barra.top` y `barra.bottom`. `resolve(nudo)` da la
lista de piezas con contorno, agujeros, espesor, ejes y material, y rechaza un perno que cae fuera
de una pieza, una soldadura que no toca nada y las piezas sueltas. `to_dict` y `from_dict` guardan
y leen el nudo.

```python
from openfemconex.free_joint import Forces, solve

malla, resultado = solve(nudo, [Forces("viga", Vz=-200e3, position=250.0)], "carpeta")
```

Cada barra dice qué fuerzas transmite (`carries`); en las demás direcciones su extremo queda
sujeto. Una barra con `supported=True` sostiene el nudo. Las cargas se dan en la sección
`position` y pasan al extremo con el momento que les corresponde. Unidades: N, mm, MPa.

## Modelo

| Tema | Criterio |
|---|---|
| Piezas | Sólidos C3D8I con sus agujeros, sin los filetes de laminación de los perfiles |
| Acero | Elastoplástico, con 0.9 F_y (LRFD) o F_y/1.67 (ASD); `method=None` usa los valores nominales. Las barras quedan elásticas a más de su peralte del nudo |
| Pernos a corte | Un bloque por plano de corte con la ley del Manual Parte 7, la misma de la placa simple |
| Pernos a tracción | Cuatro resortes a 0.4 d del eje, con E·A sobre el agarre, que solo tiran y ceden al llegar a F_nt·A_b (con φ u Ω). Sin pretensión |
| Filetes | Dos filas de bloques sobre el pie del filete (a 0.25 y 0.75 del cateto) con la curva carga-deformación del Manual Parte 8 para θ = 0. Cada tramo se compara con §J2.4 según el ángulo de su fuerza |
| Penetración completa | Unión rígida |
| Contacto | Sin fricción entre las piezas apernadas |
| Geometría | Grandes desplazamientos, sin imperfecciones iniciales |

El apoyo de la cabeza y el pie del filete no son detalles menores: con el filete en la cara del
alma y el perno en su eje, el modelo del ensayo WT1 da 97 kN con 1.5 mm de separación en vez de 109 kN.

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

Las diferencias mayores tienen causa conocida y se comprobaron quitándola:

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
| WT1a | S355, 5 mm, 4 M12 | 6.2 mm | 158 kN | 133 kN | 0.84 |
| WT1d | igual | 4.5 mm | 150 kN | 127 kN | 0.85 |
| WT1e | igual | 5.0 mm | 168 kN | 129 kN | 0.77 |
| WT4Aa | S355, 5 mm, 4 M12, más largo | 5.4 mm | 216 kN | 192 kN | 0.89 |
| WT4Ab | igual | 4.3 mm | 207 kN | 186 kN | 0.90 |
| WT7_M12 | S355, 5 mm, 2 M12 | 4.9 mm | 101 kN | 95 kN | 0.94 |
| WT51a | S690, 5 mm, 4 M12 | 4.1 mm | 194 kN | 208 kN | 1.08 |
| WT51b | igual | 3.8 mm | 195 kN | 206 kN | 1.06 |
| WT57_M12 | S690, 5 mm, 2 M12 | 4.4 mm | 122 kN | 125 kN | 1.03 |
| WT57_M16 | S690, 5 mm, 2 M16 | 6.4 mm (modelo: 6 mm) | 174 kN | 187 kN | 1.08 |

- Media 0.94, de 0.77 a 1.08. La rigidez inicial va de 0.8 a 1.3 veces la del ensayo.
- Donde manda la placa (S355) el modelo queda por debajo, del lado seguro. Donde mandan los pernos
  (S690) queda hasta 8 % por encima: en el modelo los pernos ceden, pero **no se rompen**. Las
  comprobaciones deben limitar su fuerza y su deformación.
- Con las filas del filete a 0.5 y 1.0 del cateto las cargas suben de 1 a 6 % (en los once casos
  calculados): no basta para llegar a los ensayos S355 y empeora los de S690. Se dejan a 0.25 y 0.75.
- Ensayos iguales también difieren: WT1d y WT1e, 12 % entre sí con casi la misma deformación.

**De dónde sale la diferencia con S355.** La misma T se resolvió aparte con el filete, el vástago y
la cabeza del perno como sólidos, con los mismos datos de la placa y sin nada del núcleo:

| Ensayo | Carga a 4 mm, sólidos | Núcleo | Carga a 6 mm, sólidos | Núcleo |
|---|---|---|---|---|
| WT1 (garganta 5 mm) | 127 kN | 125 kN | 134 kN | 133 kN |
| WT2A (3 mm) | 114 kN | 121 kN | 120 kN | 129 kN |
| WT2B (7 mm) | 140 kN | 132 kN | 148 kN | 140 kN |
| WT4A | 200 kN | 184 kN | 207 kN | 195 kN |
| WT51 (S690) | 216 kN | 207 kN | 219 kN | 220 kN |

A 4 y 6 mm el núcleo queda entre 8 % por debajo y 7 % por encima de los sólidos. Con menos
deformación (0.5 a 2 mm) queda hasta 12 % por debajo, en WT2B y WT4A: ahí es más flexible que los
sólidos. Los sólidos tienen elementos de 3 mm (con otros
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

Las fuerzas cambian menos de 3 % con la malla; la deformación plástica local sí depende de ella y
habrá que fijar el tamaño de malla antes de compararla con el límite de 5 %. Un nudo de dos
arriostres tarda unos cuatro minutos con dos hilos.

Pruebas: `tests/test_free_joint.py` (piezas, malla y leyes) y `tests/test_free_joint_fem.py`
(CalculiX).

## En la ventana

| Archivo | Qué hace |
|---|---|
| `free_joint_project.py` | Datos de la conexión `free_joint` en el proyecto, lectura con unidades, borrador hasta la primera operación con error, combinaciones, equilibrio, cálculo de una combinación y filas de resultados |
| `free_joint_scene.py` | Dibujo de las piezas, con la fila elegida en rojo, y de los resultados |
| `gui/free_joint_panel.py` | Paneles de barras, operaciones y cargas; el editor |
| `gui/free_joint_window.py` | Pestañas, árbol y análisis |

En el archivo, una conexión tiene `members` (perfil, `azimuth`, `slope`, `roll`, `offset_y`,
`offset_z`, `supported`, `continuous`, `ends`, `carries`, `load_at`), `operations` (cada una con
`op`: `Cut`, `Plate`, `EndPlate`, `Bolts` o `Weld`) y `cases`, donde `loads` guarda las fuerzas de
cada barra (`N`, `Vy`, `Vz`, `Mx`, `My`, `Mz`, en los ejes de la barra).

- Las fuerzas de las barras que no sostienen el nudo cargan el modelo. Las que se escriben en la
  barra que lo sostiene no se aplican: sirven para comprobar el equilibrio, con aviso si falta más
  del 2 %. Por eso **la carga axial que baja por la columna no entra en el modelo**.
- La fuerza de un filete se da como el promedio en el décimo más cargado de su largo.
- No se detectan piezas que se atraviesan ni piezas que se tocan sin unión.

Ejemplo: `examples/nudo_libre.ocnx`, una columna con una viga de placa simple, una viga soldada al
alma y una diagonal soldada al ala. Pruebas: `tests/test_free_joint_project.py` y
`tests/test_free_joint_gui.py`.
