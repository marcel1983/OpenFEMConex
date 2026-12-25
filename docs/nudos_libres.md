# Nudos libres: el núcleo

El paquete `openfemconex.free_joint` calcula con CalculiX un nudo de forma cualquiera, descrito
por piezas. Es la primera fase del módulo: **todavía no hay interfaz, comprobaciones de la norma,
reporte ni pandeo**; se usa desde Python.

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
| Pernos a tracción | Cuatro resortes a 0.4 d del eje, con E·A sobre el agarre, que solo tiran. No ceden ni se pretensan |
| Filetes | Dos filas de bloques sobre el pie del filete (a 0.25 y 0.75 del cateto) con la curva carga-deformación del Manual Parte 8 para θ = 0. Cada tramo se compara con §J2.4 según el ángulo de su fuerza |
| Penetración completa | Unión rígida |
| Contacto | Sin fricción entre las piezas apernadas |
| Geometría | Grandes desplazamientos, sin imperfecciones iniciales |

El apoyo de la cabeza y el pie del filete no son detalles menores: con el filete en la cara del
alma y el perno en su eje, el ensayo de abajo da 97 kN con 1.5 mm de separación en vez de 109 kN.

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

**Ensayo.** T soldadas y apernadas WT1 de Girão Coelho, Bijlaard, Gresnigt y Simões da Silva,
"Experimental assessment of the behaviour of bolted T-stub connections made up of welded plates",
J. Constr. Steel Res. 60 (2004): dos T de placas de 10 mm con cuatro pernos M12 8.8, con la curva
del acero de las probetas del ensayo.

| | Ensayos | Nudo libre |
|---|---|---|
| Rigidez inicial | 96 a 147 kN/mm | 144 kN/mm |
| Carga con 6 mm de separación | 148 a 162 kN (media 154, cinco ensayos) | 137 kN (−11 %) |

La carga de los ensayos se calculó con su carga máxima y su rigidez plástica publicadas. La
diferencia queda del lado seguro, pero **solo está explicada en parte**: con las filas del filete a
0.5 y 1.0 del cateto el modelo da 144 kN (−7 %), y con los resortes del perno a 0.7 d sube 1 %. Con
elementos de 6 mm la carga baja otro 3 %. No se ajustó el modelo a este ensayo; antes de usarlo para
comprobar placas a flexión hay que compararlo con más ensayos.
Los pernos del modelo no se rompen: la rotura hay que verla en sus fuerzas.

**Malla.**

| Caso | Resultado | Tamaño del elemento |
|---|---|---|
| Placa simple | Fuerza por perno | 55.1 a 55.3 kN con 25, 15 y 12 mm |
| | Deformación plástica de la placa | 0.18 % con 25 mm, 0.45 % con 12 mm |
| Placa de extremo | Pernos interior y exterior | 357 y 318 kN con 25 mm; 355 y 324 kN con 16 mm |
| T ensayada | Carga con 1.5 mm | 109 kN con 10 mm, 106 kN con 6 mm |

Las fuerzas cambian menos de 3 % con la malla; la deformación plástica local sí depende de ella y
habrá que fijar el tamaño de malla antes de compararla con el límite de 5 %. Un nudo de dos
arriostres tarda unos cuatro minutos con dos hilos.

Pruebas: `tests/test_free_joint.py` (piezas, malla y leyes) y `tests/test_free_joint_fem.py`
(CalculiX).
