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
