# Solución con CalculiX

Esta sección describe qué hace el programa entre **Resolver** y los resultados,
y qué parámetros toma solo.

## Flujo de solución

Para cada combinación marcada:

1. **Revisión previa.** Se estima el uso plástico de la columna modelada (axial,
   flexión y cortante con sus capacidades plásticas). Con uso mayor que 1.5 se
   avisa que puede no converger; con uso mayor que 2.0 la combinación no se
   resuelve. También se avisa si hay cortante sin compresión (no hay fricción).
2. **Malla.** Se genera una sola vez para todas las combinaciones (ver *Malla
   automática*).
3. **Archivo de entrada.** Se escribe `NOMBRE.inp` en la carpeta `*_fem` junto al
   proyecto.
4. **Reutilización.** Si ya hay una solución y el `.inp` no cambió (mismos datos,
   malla y cargas), se leen los resultados guardados sin volver a resolver.
5. **CalculiX.** Se ejecuta `ccx` con la mitad de los núcleos del equipo (se
   cambia en Análisis › Ajustes). La ventana de avance lee el archivo `.sta`
   (incrementos) y el `.cvg` (iteraciones y residuo). Si CalculiX encuentra
   elementos distorsionados (*nonpositive jacobian*) se detiene de inmediato.
6. **Reintento.** Si no convergió, se vuelve a resolver con la ley de anclaje
   suavizada (ver abajo) y se conserva el intento que llegó más lejos.
7. **Lectura.** Del `.dat` se leen reacciones de anclajes y del concreto; del
   `.frd`, desplazamientos, esfuerzos, PEEQ y presión de contacto. Se calculan
   las fuerzas por anclaje, las fuerzas por unidad de largo en las soldaduras, la
   resultante de compresión y el error de equilibrio. Se escriben el `.json` y el
   `.vtu` para el visor.
8. **Verificaciones** de AISC y ACI con esas demandas, y recomendaciones para
   las que no cumplen.

## Análisis no lineal

| Parámetro | Valor |
|---|---|
| Tipo | Estático (`*STATIC`), no lineal por material y contacto; pequeños desplazamientos (sin NLGEOM) |
| Método | Newton-Raphson completo de CalculiX con incrementación automática |
| Pasos | 1: carga axial de compresión sola; 2: momentos y cortantes. Si no hay compresión, un solo paso con todo |
| Paso 1 | Incremento único (1.0) |
| Paso 2 (o único) | Incremento inicial 0.05, máximo 0.2, mínimo 1·10⁻⁶ (0.02 si la columna está al límite), hasta 200 incrementos |
| Criterios de convergencia | Los de CalculiX por defecto (`*CONTROLS` sin cambios) |
| Resultado parcial | Si un paso no termina, se informa el último incremento convergido y el porcentaje de carga alcanzado |

Aplicar primero la compresión hace que toda la placa apoye y que la zona de
contacto se reduzca poco a poco con el momento, en vez de tener que encontrarla
en el primer incremento.

## Materiales

| Parte | Ley |
|---|---|
| Columna, placa, rigidizadores | Elastoplástica con endurecimiento isótropo (`*PLASTIC`). Por defecto bilineal: fluencia en Fy y pendiente E/1000 hasta εp = 0.15. Se cambia por acero en Materiales |
| Concreto con mortero | Elástico lineal, Ec = 4700 √f'c, ν = 0.2 |
| Elementos | Hexaedros C3D8I (modos incompatibles, buenos a flexión con pocas capas) |

## Contacto placa-concreto

- Superficie a superficie (`*CONTACT PAIR`), placa sobre concreto.
- Presión-penetración lineal: rigidez K = 10·Ec / 25 mm y tracción residual
  σ∞ = 0.05 MPa (la placa puede separarse).
- Fricción μ (la del proyecto) solo si hay cortante y no hay arandelas soldadas;
  rigidez de adherencia K/10. Sin cortante el contacto es sin fricción (sistema
  simétrico, converge más rápido).

## Anclajes

- Cada anclaje es un nodo de referencia que sigue el promedio, ponderado por
  área, de los nodos de la placa bajo la arandela (`*EQUATION`), unido a tierra
  por resortes (`SPRING2`).
- **Axial:** ley tabulada solo a tracción, rigidez E·A/L con L = hef + mortero +
  tp. A compresión 1/1000 de esa rigidez (con tuercas de nivelación, la misma).
- **Ley suavizada (reintento):** la rigidez cambia en escalones de 10 en ±0.005 mm
  alrededor de cero, para que Newton no oscile cuando un anclaje empieza a
  trabajar.
- **Lateral:** solo con arandelas soldadas (si no, el cortante va por fricción):
  flexión de la barra empotrada en ambos extremos sobre mortero + tp/2,
  12·E·I/L³, entre la cara inferior de la placa y el concreto junto a la barra.

## Agujeros de los pernos

En todas las conexiones apernadas las placas, los ángulos, las cartelas y los perfiles tienen los
agujeros de sus pernos, con el diámetro del agujero estándar (Tabla J3.3). En las mallas en
cuadrícula cada agujero es un polígono de ocho lados o más, con el ancho real en la sección neta.

- El perno **no rigidiza la placa**: sigue el movimiento medio del acero que está bajo su cabeza, a
  menos de 0.8 diámetros de su eje, en todo el espesor (`*EQUATION`). Esa zona recibe la fuerza del
  perno y se deforma.
- Junto al agujero el esfuerzo es mayor que lejos de él, porque la fuerza rodea el hueco y entra por
  la zona de la cabeza. Un poco de deformación plástica ahí es normal.
- El modelo no incluye el contacto del vástago con el borde ni la rotura del acero. El aplastamiento,
  el desgarro, la sección neta y el bloque de cortante se verifican con las fórmulas (§J3.11, §D2,
  §J4).

## Llave de cortante y cargas

- La llave es un resorte de aplastamiento entre la placa y el concreto, de
  rigidez Ec × ancho, en la dirección del cortante que resiste. Sus dos extremos
  están a la profundidad del centro de aplastamiento, e = grout + h/2 (DG1), y cada
  uno es el nodo de referencia de un cuerpo rígido (`*RIGID BODY`): uno con los
  nodos de la placa sobre la llave y otro con los del concreto frente a la parte
  embebida. Así la placa recibe el cortante con su par V·e, como en la flexión
  local de la placa de la DG1, y el concreto lo recibe en profundidad. Con
  levantamiento, ese par inclina la placa sobre un borde y la fricción en ese
  borde toma una pequeña parte del cortante.
- Las cargas se aplican en un nodo de referencia unido a la cabeza de la columna
  como cuerpo rígido (`*RIGID BODY`). Los momentos se corrigen por el brazo del
  cortante: M arriba = M base ∓ V·Lc, para que en la base actúen los valores
  dados.

## Configuraciones automáticas

| Dato | Valor automático |
|---|---|
| Largo de columna modelado Lc | 2.5 × la mayor dimensión de la sección |
| Bloque de concreto | El pedestal si se dio; si no, la placa escalada para que A2/A1 sea la del proyecto (máximo 4). Profundidad = su mayor dimensión. Base empotrada |
| Tamaño fino de malla | El menor entre la pared de la columna y tp, al menos 8 mm |
| Junto a paredes y rigidizadores | Como máximo 1.5 × su espesor (evita elementos distorsionados) |
| Tamaño grueso | 3 × el fino; a lo largo de la columna, 2 × el fino creciendo hacia arriba |
| Capas | 4 en el espesor de la placa; 10 en el concreto |
| Malla rápida | Fino ×2 (al menos 15 mm), 3 capas en la placa, 8 en el concreto; la primera altura de la columna se mantiene. Si salen elementos distorsionados se refina sola |
| Hilos de CalculiX | La mitad de los núcleos (como máximo, por análisis) |
| Análisis simultáneos | Automático: la mitad de los procesadores, limitado por la memoria libre |
| Ejecutable ccx | El indicado, `$OPENFEMCONEX_CCX`, `ccx` del sistema o la copia incluida en el instalador |
| Soldadura | Filete del proyecto o el mínimo de la Tabla J2.4; CJP si se marca |
| Fricción | μ del proyecto (0.55 sobre mortero, 0.7 sobre concreto según DG1) |

## Análisis simultáneos

Cada combinación (y la curva momento-rotación de las conexiones que la tienen)
es un modelo independiente, así que OpenFEMConex corre varios procesos de
CalculiX a la vez. Rinde más que dar muchos hilos a un solo análisis: el solver
SPOOLES de CalculiX casi no se acelera con más hilos.

| Ejemplo DG1 4.7 (94 545 ecuaciones, 4 procesadores) | Tiempo |
|---|---|
| Una combinación, 1 hilo | 192 s |
| Una combinación, 2 hilos | 162 s |
| Una combinación, 4 hilos | 164 s |
| Dos combinaciones una tras otra, 4 hilos | 311 s |
| Dos combinaciones a la vez, 2 hilos cada una | 162 s |

- **Análisis simultáneos**: procesos de CalculiX a la vez. *Automático* usa la
  mitad de los procesadores lógicos (dos hilos por análisis), no más que las
  combinaciones y no más de uno por cada 1 GB de memoria libre. Con **1** se
  resuelven una tras otra, como antes.
- Cada análisis recibe **al menos 2 hilos**: nunca corren más análisis que la
  mitad de los procesadores lógicos, aunque se pida un número mayor.
- **Hilos de CalculiX**: el máximo de hilos de cada análisis (mínimo 2); los
  procesadores se reparten entre los análisis que corren a la vez.
- La ventana de avance muestra todos los análisis en curso, cada línea con el
  nombre de su combinación. **Cancelar** detiene todos.
- Cada análisis usa su propia memoria (unos 0.5 GB con la malla normal del
  ejemplo 4.7). Si el equipo se queda sin memoria, baje el número.

## Solver de ecuaciones

En cada iteración CalculiX arma y resuelve un sistema de ecuaciones lineales; en
modelos grandes eso es casi todo el tiempo. En **Análisis → Ajustes → Solver de
ecuaciones** se elige quién lo resuelve:

- **SPOOLES** (por defecto): el solver de siempre de CalculiX. Usa **un solo
  hilo** aunque se le den más; por eso conviene correr combinaciones en paralelo.
- **PaStiX (multihilo)**: usa los hilos de cada análisis. Viene en los
  instaladores que lo traen; si no, la opción aparece deshabilitada.

Los dos dan **los mismos resultados** (mismas iteraciones y los mismos valores
en el .dat). Tiempos medidos el 2026-12-03 (la misma versión de desarrollo de CalculiX para los dos, 4 hilos):

| Modelo | Ecuaciones | SPOOLES | PaStiX |
|---|---|---|---|
| Placa base DG1 4.7 (LRFD-2) | 94 545 | 104 s | 101 s |
| Placa extremo (LRFD-1) | 393 039 | 540 s | 419 s |
| Corte simple (LRFD-1) | 183 846 | 36 s | 42 s |

PaStiX gana en los modelos grandes y en equipos con varios núcleos de alto
rendimiento; en modelos chicos o en portátiles con 2 núcleos de rendimiento
queda parejo. Usa más memoria (unos 0.85 GB contra 0.4 GB en el ejemplo 4.7).

Si PaStiX falla (se cierra, se queda sin memoria o su refinamiento no converge),
el análisis se repite solo con SPOOLES y la ventana de avance lo indica; el
registro de PaStiX queda en el archivo *.pastix.log*.

Detalles de la versión incluida: PaStiX 6.4 con Scotch y un OpenBLAS **sin
hilos propios** (con uno multihilo los hilos de PaStiX y los de OpenBLAS se
estorban y fue hasta 80 veces más lento), y una corrección al puente de
CalculiX con PaStiX, que creaba una instancia nueva de PaStiX en cada iteración
sin liberar la anterior (unos 300 MB por iteración, hasta agotar la memoria).
Todo es software libre compatible con la licencia de CalculiX.

## Archivos que quedan

En la carpeta `*_fem`, por combinación: `.inp` (entrada), `.sta` y `.cvg`
(avance), `.dat` (reacciones), `.frd` (resultados completos, se abre con
CalculiX GraphiX), `.json` (resumen) y `.vtu` (para ParaView), además del
reporte y sus figuras.
