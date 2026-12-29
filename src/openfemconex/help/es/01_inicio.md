# Inicio rápido

OpenFEMConex diseña y verifica placas base de columna con un modelo de
elementos finitos resuelto en CalculiX y las verificaciones de AISC 360 y
ACI 318 con las fuerzas que salen de ese modelo.

## Primer cálculo

1. **Proyecto › Abrir** y elija un ejemplo de la carpeta `examples`, por
   ejemplo `dg1_2ed_ej_4_7.ocnx` (ejemplo 4.7 de la Guía de Diseño 1).
2. En **Geometría** revise la columna, la placa, los anclajes, el concreto y la
   soldadura. El modelo 3D se actualiza al confirmar cada dato y muestra las
   cotas de la placa, del arreglo de anclajes, de la distancia f y de hef (y el número de cada anclaje
   cuando están por coordenadas). Sobre la vista: **＋** y **－** para acercar y
   alejar, **Centrar** para volver a ver todo el modelo, y las vistas isométrica,
   planta, frente y lateral; las casillas **Cotas** y **Números de anclaje** las
   muestran u ocultan. El reporte incluye una vista en planta con las cotas.
3. En **Cargas** revise los casos y marque las combinaciones que quiere resolver.
   **Editar combinaciones** permite definir combinaciones propias con sus factores
   (uno por caso; negativo invierte el caso) o copiar las de ASCE 7 para
   cambiarlas y desmarcar las generadas.
4. En **Análisis** pulse el botón verde **Resolver** (en el ribbon o en el panel
   de ajustes, que también tiene los hilos de CalculiX y la malla). Resolver
   calcula las verificaciones analíticas y el modelo FEM. CalculiX corre en segundo plano y una
   ventana flotante muestra la combinación, la etapa, cada incremento de carga
   (con sus iteraciones y el residuo), el tiempo y la barra de avance; **Cancelar**
   detiene CalculiX. **Ocultar** la cierra sin detener el análisis (el avance
   sigue en la barra de estado y **Avance** la vuelve a abrir).
5. En **Verificación** vea la tabla de resultados. Al seleccionar una fila se
   muestra su traza de cálculo con la fórmula y la cláusula.
6. En **Reporte** genere la memoria en HTML (con gráficos) o expórtela a PDF o a
   Word (.docx editable). **Reporte › Ficha** guarda el proyecto, número, cliente,
   nombre de la conexión, ingeniero, revisión y fecha, que encabezan el reporte.
   Después de los isométricos van la planta y la elevación acotadas, con llamadas
   que indican cada elemento y su material, y flechas a las soldaduras (filete o
   CJP). Cada combinación muestra primero los resultados y gráficos del FEM y sus
   verificaciones, y luego el camino analítico; el reporte cierra con el resumen
   por combinación, las recomendaciones para lo que no cumple, los requisitos de
   instalación que hacen válidas las hipótesis del análisis (mortero, tuercas,
   anclajes, soldaduras) y el alcance. Todas las conexiones siguen ese orden.

## Varias conexiones

Un proyecto puede tener varias conexiones: **Proyecto › Agregar conexión** abre
un selector con los tipos agrupados por familia. A la izquierda está la lista de
familias (placa base, pernos pasantes, corte simple, momento, empalmes...), con
el número de tipos de cada una; a la derecha, la vista isométrica de cada tipo de
la familia elegida. Al pasar el ratón por una tarjeta se ve su descripción, un
clic la elige y un doble clic la agrega. Si la pantalla es pequeña, el selector
se ajusta a ella y aparece una barra de desplazamiento.
Cada conexión aparece en el árbol con su icono; al seleccionarla, el ribbon
y los paneles cambian a ese tipo. **Proyecto › Nuevo** pregunta el tipo de la
primera conexión.

## Deshacer, duplicar y plantillas

**Proyecto › Deshacer** (Ctrl+Z) y **Rehacer** (Ctrl+Y) recorren los cambios de
todo el proyecto: datos, cargas, unidades, materiales y conexiones agregadas o
quitadas. Si el cambio fue en otra conexión, la ventana pasa a ella. Dentro de un
campo, Ctrl+Z deshace primero lo que está escribiendo. Se guardan los últimos 100
cambios, hasta abrir otro proyecto. Al volver a los datos con que se calculó, los
resultados vuelven a ser válidos. Los ajustes de malla y de CalculiX no se
deshacen, y mientras se resuelve un modelo hay que esperar o detenerlo.

**Proyecto › Duplicar conexión** copia la conexión seleccionada con sus datos y
sus cargas, y le da el número siguiente.

**Proyecto › Convertir en nudo libre** copia una conexión de acero como nudo libre, para
cambiar lo que su tipo no permite. Vea el tema *Nudo libre*.

Un proyecto puede tener **varias placas base**, cada una con su columna, cargas,
combinaciones, anclajes, arriostres y reporte. Los materiales y secciones propios son
de todo el proyecto. Al pasar de una a otra se conservan los resultados que siguen
siendo válidos. El nombre se cambia en la **Ficha**. OpenConex lee solo la primera
placa base del archivo, y las versiones anteriores de OpenFEMConex no reconocen las
demás.

**Proyecto › Guardar como plantilla** guarda la conexión seleccionada, con sus
cargas, para usarla en cualquier proyecto. Las plantillas aparecen en **Mis
plantillas**, al final de la lista de familias de **Agregar conexión** y de
**Nuevo**. Al agregar una, sus valores pasan a las unidades del proyecto. La
conexión agregada es una copia: cambiarla no cambia la plantilla. La de una placa
base lleva también sus materiales, secciones y barras propias; si el proyecto ya define
uno con el mismo nombre y otros valores, se usa el del proyecto y el programa avisa. En esa misma página
está la carpeta donde se guardan (archivos `.ocnt`, que se pueden copiar a otra
computadora) y el botón **Eliminar plantilla**.

## Resolver todas las conexiones

**Proyecto › Todas las conexiones** (también **Todas**, junto a **Resolver** en
Análisis) abre una tabla con una fila por conexión: tipo, estado, ratio, verificación
que gobierna, combinación, método y cuántas combinaciones tienen modelo CalculiX. Un
doble clic abre la conexión.

**Resolver todas** las calcula una tras otra, igual que **Resolver** en cada una. Lo que
cambia es qué va a CalculiX:

- Las verificaciones analíticas se calculan en **todas** las combinaciones.
- A CalculiX van solo las que **gobiernan**: las que dan la mayor razón de alguna
  verificación analítica, empezando por la mayor, hasta el número indicado arriba de la
  tabla (3 al abrirla). Las marcas de **Cargas** no cuentan en este cálculo.
- Una combinación que no gobierna en lo analítico podría gobernar en el modelo FEM.
  Suba ese número, o marque las combinaciones y use **Resolver**, si quiere más
  seguridad en una conexión.
- Una placa base con anclajes libres, columna cruciforme o filas a lo largo del eje
  débil no tiene camino analítico para comparar: se resuelven las marcadas en **Cargas**.
- Las curvas de cada tipo se calculan igual que con **Resolver** y pueden ser lo que más
  tarda.

**Detener** cancela la conexión en curso; las ya resueltas quedan. Al pulsar otra vez
**Resolver todas** continúa con las que faltan. Si una conexión tiene un error, queda
anotado en su fila y el cálculo sigue con las demás. Una conexión ya resuelta no se
repite mientras no cambien sus datos; si cambió la malla, marque **Volver a resolver las
que ya tienen resultados**. Mientras corre, la ventana no permite editar.

Estados: **Cumple** y **No cumple** siguen la regla del veredicto; **Incompleta** quiere
decir que lo calculado cumple pero falta algún modelo de CalculiX; **Error**, que no se
pudo calcular; **Desactualizada**, que los datos cambiaron después.

**Exportar a Excel** guarda esa tabla y otra hoja con todas las combinaciones. **Generar
reportes** escribe el reporte de cada conexión resuelta y una página, `reportes.html`,
con la tabla y un enlace a cada uno, en la carpeta de resultados del proyecto. Dos
conexiones con el mismo nombre comparten carpeta: el programa pide cambiar uno. Los
resultados no se guardan en el archivo del proyecto; duran mientras está abierto.

## Importar cargas de Excel

**Proyecto › Excel › Importar** lee dos clases de archivo y muestra una vista previa. Nada
entra al proyecto hasta pulsar **Agregar**, y **Deshacer** quita todo de una vez.

### Placas base desde ETABS o SAP2000

Exporte las tablas a Excel desde el programa, con sus títulos y unidades, en un solo
archivo. Hacen falta:

- **SAP2000**: Joint Coordinates, Joint Restraint Assignments, Joint Reactions, Load Case
  Definitions, Connectivity - Frame, Frame Section Assignments, Frame Local Axes
  Assignments y Frame Section Properties 01 - General.
- **ETABS**: Point Object Connectivity, Joint Assignments - Restraints, Joint Reactions,
  Column Object Connectivity, Frame Assignments (Section Properties, Local Axes y
  Summary), Frame Section Property Definitions, Load Pattern Definitions y Load Case
  Definitions.
- En los dos: **Base Reactions**, para comparar la suma de reacciones, y las definiciones
  de combinaciones si va a importar combinaciones.

Las bases con la misma columna y el mismo apoyo (empotrado o articulado) forman **una sola
conexión**, con las cargas de todas. Las combinaciones se forman nodo por nodo: nunca se
suman las cargas de dos nodos. **Separar los grupos** da una conexión por base.

- **Cargas**: los casos de carga, con los que el programa forma las combinaciones de
  ASCE 7, o las combinaciones del modelo, ya factorizadas. Con casos sísmicos hay que
  escribir S<sub>DS</sub>. Un espectro de respuesta entra como un caso E. Un caso con pocos
  pasos (direcciones y excentricidades) entra con un caso por paso. De una envolvente se
  toman la axial máxima y la mínima, cada una con los mayores cortantes y momentos, porque
  sus valores no ocurren a la vez: queda del lado seguro.
- **Signos**: la carga sobre la placa es la opuesta a la reacción. P positiva es
  compresión; V y M van en la dirección del peralte de la columna y los del eje débil en la
  otra, según el giro de sus ejes locales. La torsión no se importa y se avisa.
- **Base modelo**: la placa, el concreto, los anclajes y las soldaduras se copian de una
  placa base del proyecto, de una plantilla o de los datos iniciales. **Ajustar la placa y
  los anclajes** conserva las distancias a las caras de la columna. Es un punto de partida:
  hay que revisar cada conexión.
- **Dejar solo las combinaciones que pueden gobernar** quita de un grupo cada combinación
  para la que hay otras con cortantes y momentos iguales o mayores, una con más axial y otra
  con menos. Se comparan los valores sin signo, porque la placa es simétrica; con anclajes
  de posición libre no se quita ninguna.

La tabla de abajo compara, caso por caso, la **suma de las reacciones** de los apoyos con la
reacción total del modelo. Si no coinciden, faltan apoyos en las tablas, por ejemplo resortes.

### Vigas a corte simple desde ETABS o SAP2000

Cada extremo de viga con el momento M3 liberado es una conexión de corte simple. Hacen falta:

- **SAP2000**: Joint Coordinates, Connectivity - Frame, Frame Section Assignments, Frame
  Section Properties 01 - General, Frame Local Axes Assignments, Frame Release Assignments,
  Load Case Definitions y **Element Forces - Frames**.
- **ETABS**: Point, Beam y Column Object Connectivity, Frame Assignments (Section Properties,
  Local Axes y Releases), Frame Section Property Definitions, Load Pattern Definitions, Load
  Case Definitions y **Element Forces - Beams**.

Si el archivo también tiene las reacciones, **Qué importar** elige entre las placas base y las
vigas.

- **Extremos**: sin la tabla de liberaciones se toman los que no tienen momento en ningún caso.
  Los que tienen momento, los volados y las vigas con más de 1:12 de pendiente no entran.
- **Apoyo**: la columna a la que llega la viga, en su ala o en su alma según el giro de sus ejes
  locales, o la viga que cruza, aunque el modelo no la divida en ese punto. La vista previa
  avisa si la viga llega esviada.
- **Fuerzas**: V es la reacción, positiva cuando la viga baja sobre su apoyo; P positiva es
  compresión. Un espectro entra como dos casos E, con la axial de compresión y con la de
  tracción. De una envolvente se cruzan la axial máxima y la mínima con los dos cortantes
  extremos.
- **Grupos**: los extremos con la misma viga, el mismo apoyo y el mismo lado son una sola
  conexión, con las combinaciones formadas extremo por extremo. La luz es la del extremo con
  más cortante.
- **Conexión modelo**: da el tipo, la placa o los ángulos, los pernos y las soldaduras.
  **Ajustar los pernos y el destaje** cambia las filas de pernos con el peralte de la viga y
  destaja la que llega a otra viga, con los topes a nivel. Es un punto de partida: hay que
  revisar cada conexión.

La tabla de abajo muestra las fuerzas leídas en cada caso, para compararlas con el programa. En
cada viga, el cambio de momento de un extremo al otro es el área de sus cortantes: si no
coinciden, faltan estaciones o los valores de la tabla cambiaron.

### Plantilla de Excel para cualquier tipo

**Proyecto › Excel › Plantilla** escribe un archivo con una hoja por tipo de conexión y las
columnas de sus cargas, con las que ya tiene el proyecto si se desea. Cada fila es un caso:

- **Conexión**: si el nombre ya existe en el proyecto, cambian sus cargas; si no, se agrega.
- **Ubicación** (opcional): para una conexión que se repite en varios nodos o ejes. Las
  combinaciones se forman en cada ubicación.
- **Copiar de** (opcional): conexión del proyecto o plantilla de la que una nueva toma la
  geometría. Vacío: los datos iniciales del tipo.
- **Tipo**: D, L, Lr, S, R, W, WT o E para un caso de servicio; LRFD o ASD para fuerzas que ya
  son de una combinación.

En la hoja de los nudos libres, la columna **Barra** dice de qué barra son las fuerzas; cada
caso se repite en una fila por barra.

La fila amarilla tiene las unidades y se puede cambiar. Los signos de cada fuerza están
escritos en cada hoja. Guarde el archivo y léalo con **Importar**.

## Planos DXF

**Proyecto › Planos › DXF** escribe los planos de detalle de una conexión o de todas,
para que el dibujante prepare con ellos el plano de taller. No lo reemplazan: no llevan
marcas de montaje ni el largo de los pernos, y los revisa el ingeniero responsable.

![Plano de una placa base](img/es/planos_dxf.png)

Cada conexión sale en un archivo `.dxf` (AutoCAD 2013 o posterior, o cualquier programa que
lea DXF) y, si se desea, todas las láminas van también en `planos.pdf`, a tamaño real:

- **Primera lámina**: elevación, vista lateral, planta e isométrica, con las cotas
  principales, los perfiles, los pernos y los símbolos de soldadura.
- **Láminas siguientes**: cada placa por separado, con sus agujeros acotados y su cantidad; la
  lista de materiales con pesos, y las notas.

El dibujo sale de las mismas piezas de la vista 3D, así que cambia con los datos. El modelo
está en milímetros y a escala real, y cada vista tiene su ventana a escala en la lámina.

- **Cotas y láminas**: milímetros en A3, o pulgadas en ANSI B. Al principio, según las
  unidades del proyecto. En pulgadas, lo que no es una fracción de 1/16 se escribe con
  decimales.
- **Primera lámina**: las demás siguen en orden (S-501, S-502…).
- El cajetín toma el proyecto, número, cliente, ingeniero, revisión y fecha de la ficha; lo
  que falta queda con «-».

**POR DEFINIR** marca lo que el proyecto no tiene: por ejemplo, la proyección de las anclas,
el pedestal, o una soldadura que el cálculo tomó con el tamaño mínimo porque no se escribió.
Al terminar, la ventana lista esos datos por conexión.

En las conexiones con cartela, la elevación da el ángulo de cada arriostre o barra y su punto de
trabajo; las notas dicen a qué distancia de ese punto empieza la pieza, y el detalle de la cartela
acota los agujeros a lo largo de cada arriostre. En las conexiones al concreto, el refuerzo que se
ve es el que supone el diseño: el armado completo va en los planos de concreto.

En los perfiles W no se dibujan los radios entre alma y ala; las barras del apoyo de armadura van
como cajas, y la sección reducida (RBS) y los dobleces se dibujan con esquinas. La riostra del ala
inferior de una viga sobre columna no está en el dibujo. Las notas de la lámina lo dicen.

## Piezas en STEP

**Proyecto › Planos › STEP** escribe las piezas de una conexión o de todas como sólidos, para
abrirlas en otro programa de CAD (AutoCAD, SolidWorks, Inventor, FreeCAD…). Cada conexión sale en
un archivo `.step`, en milímetros, con estas piezas:

- Los **perfiles**, con el nombre del miembro y su sección, y las **placas** y ángulos con la misma
  marca que en los planos: `P1 Placa base`, `L1 Ángulo…`. Las piezas iguales llevan número.
- Los **pernos y anclas**, con su diámetro y grado, como se ven en la vista 3D.
- Los **agujeros** de los pernos en todo el acero que cruzan, con su diámetro y sus ranuras. Si el
  proyecto no tiene el tamaño del agujero, se corta con el del perno y la ventana lo dice al
  terminar.
- El **concreto y el mortero**, con el hueco de lo que está embebido.

También salen los nudos libres. Después de escribir cada archivo, el programa lo lee de nuevo y
comprueba que tenga las mismas piezas con el mismo volumen; si no, lo dice y no lo deja.

Las soldaduras y el refuerzo del concreto no se incluyen. Los perfiles van como en la vista 3D: los
W, sin los radios entre alma y ala, y las barras del apoyo de armadura, como cajas. El largo de los
pernos es el de la vista, no el del pedido.

## Unidades

Las unidades se eligen en **Proyecto › Unidades de presentación** y rigen en todo
el programa: formularios, tablas, cotas, reportes y Word. Todas las longitudes
van en mm (sistemas SI y MKS) o en pulgadas (US), incluso las dimensiones de la
placa y del pedestal. Al cambiar de sistema, los valores del proyecto se
reescriben en las nuevas unidades. Un número escrito sin unidad se toma en las
unidades del proyecto; también puede escribirse con su unidad (`22 in`, `560 mm`,
`3/4 in`).

## La ventana

- **Ribbon** arriba: una pestaña por etapa, en el orden de trabajo.
- **Proyecto** a la izquierda: árbol que también sirve para navegar.
- **Visor 3D** al centro: modelo, malla o resultados.
- **Propiedades** a la derecha: los datos de lo seleccionado.
- **Resultados** abajo: registro del solver y tabla de verificaciones.

La barra de estado dice si los datos son válidos, si los resultados quedaron
desactualizados por un cambio y qué verificación gobierna.

## Ayuda con F1

Con el cursor en un dato de Propiedades, **F1** abre esta ayuda en la sección que
explica ese dato y cómo lo calcula el programa: por ejemplo, en el tipo de agujero
del corte simple abre la regla de la tabla 10-9. Fuera de un dato, F1 abre el tema
del tipo de conexión que se está editando. Funciona en todos los datos de todas las
conexiones: si el dato tiene una sección que explica su cálculo, abre esa; si no,
la subsección de su página en la sección de datos del tema, con una tabla de qué es
cada dato y dónde lo usa el programa.

## Datos y unidades

Escriba cada valor con su unidad: `22 in`, `560 mm`, `376 kip`, `4 ksi`. Un
número solo se interpreta en las unidades del proyecto. Las unidades con que se
muestran los resultados se eligen en **Proyecto › Unidades de presentación**.

Los resultados se guardan junto al proyecto, en la carpeta `<nombre>_fem`. Si
una combinación no cambió, no se vuelve a correr CalculiX.

## Idioma y tema

En **Proyecto › Apariencia** se elige el idioma (español o inglés) y el tema
claro u oscuro. El idioma se aplica al reiniciar la ventana.

## Actualizaciones

Una vez al día, al abrirse, el programa pregunta a GitHub qué versiones hay publicadas. Si
hay una más nueva para su sistema, una ventana muestra las notas de todas las versiones
posteriores a la suya. Sin internet no avisa de nada y abre igual.

**Ayuda › Buscar actualizaciones** hace la misma consulta cuando usted quiera y siempre
responde. En esa ventana:

- **Descargar** pide dónde guardar el archivo y lo baja mientras usted sigue trabajando.
  Al terminar comprueba que el tamaño y la huella SHA-256 son los publicados; si no
  coinciden, lo borra. Nada se descarga sin pulsar este botón.
- **Omitir esta versión** evita que se vuelva a avisar de ella al abrir.
- **Buscar una vez al día al abrir el programa** apaga o enciende la consulta automática.

El programa no se reemplaza solo: cierre el que tiene abierto, descomprima el archivo y
ejecute el de la carpeta nueva. Los proyectos, las plantillas y las preferencias se
conservan, porque no están en la carpeta del programa.

Una versión puede aparecer publicada unas horas antes que sus archivos; mientras tanto la
ventana lo dice. La consulta lleva solo el número de la versión instalada, sin datos del
proyecto ni del usuario; como en cualquier página, GitHub ve la dirección IP.
