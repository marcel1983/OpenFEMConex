# Interfaz gráfica

```bash
./run-gui.sh examples/dg1_2ed_ej_4_7.ocnx
```

`run-gui.sh` lanza la interfaz desde este directorio. Qt necesita la librería
`libxcb-cursor0`; si no está instalada (`sudo apt install libxcb-cursor0`) el
script usa la copia local de OpenConex cuando existe.

![Geometría](img/gui_geometria.png)

## Flujo por etapas

El ribbon tiene una pestaña por etapa, en el orden de trabajo.

| Pestaña | Qué se hace |
|---|---|
| Proyecto | Nuevo, abrir y guardar (`.ocnx`, el mismo formato de OpenConex); unidades de presentación; normas (vigentes o las de la DG1 2.ª ed.) |
| Geometría | Columna (catálogo AISC con búsqueda, inclinación en x-z e y-z hasta 30°), placa, anclajes, concreto y soldadura. El modelo 3D se actualiza al confirmar cada dato. Vista de modelo o de malla |
| Cargas | Tabla de casos (P, V, M en los dos ejes) y combinaciones ASCE 7 generadas, LRFD y ASD. Se marcan las que se van a resolver |
| Análisis | Ajustes de malla, hilos, análisis simultáneos (varias combinaciones con CalculiX a la vez, al menos 2 hilos cada una) y solver de ecuaciones (SPOOLES o PaStiX multihilo, si el instalador lo trae), botón verde **Resolver** (analítico + FEM, también en el panel de ajustes), resolver con CalculiX en segundo plano (con avance y botón de detener) y resultados en 3D: von Mises, deformación plástica, presión de contacto y desplazamiento, con la deformada amplificada y la tracción de cada anclaje |
| Verificación | Tabla de verificaciones con demanda, capacidad, ratio y referencia; al seleccionar una fila se ve su traza de cálculo |
| Reporte | Genera el reporte HTML con gráficos de geometría, malla, esfuerzos, deformación plástica, desplazamiento y presión de contacto; lo abre en el navegador o lo exporta a PDF o Word. Orden: datos, por combinación FEM y luego analítico, y al final resumen, recomendaciones, requisitos de instalación y alcance |
| Ayuda | Manual en el idioma de la interfaz y datos del programa |

A la izquierda está el árbol del proyecto, que también sirve para navegar; a la
derecha, las propiedades de lo seleccionado; abajo, el registro del solver y
las verificaciones. La barra de estado dice si los datos son válidos, si los
resultados quedaron desactualizados por un cambio y qué verificación gobierna.

![Verificación](img/gui_verificacion.png)

![Presión de contacto](img/gui_contacto.png)

Los valores se escriben con su unidad (`22 in`, `560 mm`, `376 kip`); un número
solo se interpreta en las unidades del proyecto. Un dato inválido, por ejemplo
un anclaje cuya arandela se sale de la placa, se informa en la barra de estado
y desactiva Resolver.

Los resultados se guardan junto al proyecto, en `<nombre>_fem/`. Si el `.inp`
de una combinación no cambió, no se vuelve a correr CalculiX.

## Llave de cortante y fuerzas en anclajes

**Geometría › Llave de cortante** define la placa bajo la base (dirección,
ancho, empotramiento, espesor, filete y acero) y la dibuja en el modelo.

![Llave de cortante](img/gui_llave.png)

Después de resolver, cada anclaje lleva rotulada su fuerza axial N (tracción
positiva) y su cortante V. La pestaña **Fuerzas en anclajes** del panel
inferior y la tabla del reporte dan N, Vx, Vy, el cortante total y el
levantamiento de cada uno.

![Fuerzas en anclajes](img/gui_fuerzas_anclajes.png)

## Idioma, tema y ayuda

- **Proyecto › Apariencia › Idioma**: español o inglés. La ventana se vuelve a
  abrir con el mismo proyecto en el idioma elegido; el reporte sale en ese
  idioma. Desde la línea de comandos el idioma del reporte es el del proyecto
  (`info.language`).
- **Proyecto › Apariencia › Tema**: claro u oscuro, también para el visor 3D.
  Las dos preferencias se recuerdan entre sesiones.
- **Ayuda › Manual**: inicio rápido, modelo FEM, verificaciones y validación,
  en el idioma de la interfaz. **Ayuda › Acerca de**: versión y licencias.
- **Ayuda › Buscar actualizaciones**: consulta en GitHub si hay una versión más nueva,
  muestra sus notas y, si se acepta, descarga y comprueba el archivo de este sistema. La
  instalación la hace el usuario. Al abrir, la consulta se hace sola una vez al día; se apaga
  en esa misma ventana.

![Interfaz en inglés con el tema oscuro](img/gui_en_oscuro.png)

## Varias conexiones en un proyecto

Un proyecto puede tener varias conexiones. **Proyecto › Agregar conexión** (y
**Proyecto › Nuevo**) abre un selector con los tipos agrupados por familia: una
lista de familias a la izquierda y, a la derecha, la vista isométrica de cada tipo
de la familia elegida, en un área con barra de desplazamiento; el diálogo se ajusta
al tamaño de la pantalla. Las familias son placa base, pernos pasantes en concreto, corte simple (siete tipos), momento con
placa de extremo, soldada o con placas de ala, empalmes, apoyos de armadura, columna sobre viga y arriostres. El árbol del proyecto lista
las conexiones con su icono; al seleccionar una, el ribbon, las propiedades,
la vista 3D y la tabla de verificaciones pasan a ese tipo, con las mismas
etapas (Geometría, Cargas, Análisis, Verificación, Reporte). **Quitar
conexión** quita la seleccionada; el proyecto conserva al menos una.

**Deshacer** y **Rehacer** (Ctrl+Z, Ctrl+Y) abarcan todo el proyecto:
`ProjectState` guarda una copia de los datos por cada cambio, así que un tipo nuevo
no tiene que hacer nada mientras edite con `set_connection`. **Duplicar conexión**
copia la seleccionada con sus cargas. **Guardar como plantilla** escribe la entrada
de la conexión en un archivo `.ocnt` de la carpeta del usuario
(`openfemconex/templates.py`), que después aparece en **Mis plantillas** del
selector.

**Todas las conexiones** (`gui/batch_window.py`) resuelve el proyecto entero con el
comando Resolver de cada tipo y lo resume en una tabla, un Excel y una página con todos
los reportes. `openfemconex/batch.py` elige las combinaciones que van a CalculiX: las que
dan la mayor razón de alguna verificación analítica, hasta el número elegido. Un tipo
nuevo entra al agregar su prefijo en `PREFIX`; su editor conserva los resultados de cada
conexión si guarda los que añade en `RESULT_FIELDS`, y dice qué gobierna en `verdict()`.

**Importar de Excel** y **Plantilla de Excel** (`gui/import_dialog.py`) agregan conexiones con
sus cargas. `support_import.py` lee las tablas de ETABS y SAP2000 con el lector de OpenConex y
agrupa las bases iguales; `beam_import.py` lee las fuerzas de las vigas, busca el apoyo de cada
extremo articulado y agrupa los iguales; `load_sheets.py` escribe y lee la plantilla. Todas dan la
misma lista (`gui/import_plan.py`), que entra con `ProjectState.import_connections` como un solo
cambio. Las columnas de la plantilla son las de la pestaña Cargas de cada tipo, así que un tipo
nuevo aparece en ella sin más.

**Planos DXF** (`gui/drawing_dialog.py`) escribe las láminas de detalle con el paquete
`openfemconex/drawing`, que parte de las piezas de la vista 3D (`tb_scene.Part`):

- `solids.py` reconoce placas (contorno, espesor y agujeros) y pernos en las mallas;
- `views.py` proyecta las piezas y deja solo las líneas visibles;
- `types.py`, `gussets.py` (arriostres y nudos con cartela), `supports.py` (nudos HSS, viga sobre
  columna y concreto) y `base.py` dicen qué es cada pieza de un tipo: nombre, material, pernos,
  soldaduras, cotas y notas (`Detail`); `common.py` tiene lo que comparten, con `Draft` para
  reunir esos datos;
- `detail.py` arma las láminas, el detalle de cada placa y la lista de materiales;
- `sheet.py` tiene capas, estilos, formatos y cajetín; `plot.py`, el PDF con Qt;
- `export.py` recorre las conexiones del proyecto.

Un tipo nuevo necesita una función en `DESCRIBERS` (`describe.py`) con los nombres de su `*_scene.parts()`.
Lo que el proyecto no tiene se declara en `Detail.pending` y sale como POR DEFINIR.

**Piezas en STEP** (`step.py`, ventana `StepDialog`) usa los mismos `Detail`: une las partes de cada
perfil y de cada perno, les pone el nombre y la marca de los planos, y corta los agujeros. Gmsh
(OpenCASCADE) escribe el archivo, `step.py` le agrega los nombres, que Gmsh no escribe, y lo lee de
nuevo para comprobar el número de piezas y su volumen. Los nudos libres entran por sus piezas
(`free_joint/pieces.py`), sin `Detail`.

Las pestañas Cargas, Análisis y Reporte son las mismas para todos los tipos
(`gui/stages.py`); cómo se agrega un tipo nuevo está en
[conexiones.md](conexiones.md).

![Selector de tipo de conexión](img/selector_conexiones.png)

![Conexión de pernos pasantes con viga opuesta y grout](img/pernos_pasantes_interfaz.png)

La conexión de momento con placa de extremo tiene en Geometría las páginas Viga,
Columna, Placa de extremo (las diez disposiciones), Pernos, Soldaduras,
Rigidización de la columna y Diseño sísmico (se activa solo con 4E, 4ES y 8ES).
Sus cargas son V, M y P de la viga y, con la zona de panel, Vc y Pc de la
columna; Resolver corre el cálculo analítico de todas las combinaciones y el
bloque AISC 358 y después CalculiX en las combinaciones marcadas en Cargas, con
su avance en el registro; en Análisis › Resultados se elige la combinación y el
resultado (von Mises, deformación plástica, desplazamientos, presión de contacto).
Resolver calcula siempre al final la curva momento-rotación, que se ve en
Análisis › Curva M-θ y va en el reporte; la casilla Viga › Curva M-θ solo de la
conexión la mide sin la zona de panel. El ejemplo `examples/placa_extremo.ocnx` tiene una 4E y una
4ES sísmica.

Las conexiones de momento soldadas y con placas de ala (alas CJP, WUF-W, RBS, placas
de ala soldadas y apernadas) usan la misma ventana: el dato `detail` cambia las páginas
Placa de extremo, Pernos y Soldaduras por Placa del alma, Alas y placas de ala y
Agujero de acceso, la página Columna agrega la cara de la columna (ala o alma) y Diseño
sísmico elige WUF-W, RBS o BFP. Con la viga al ala de la columna Resolver corre además
CalculiX en las combinaciones marcadas y la curva momento-rotación, con los resultados en
la vista 3D, y en las sísmicas el ensayo de deriva de AISC 341 (un modelo más, cuya
verificación va con el bloque AISC 358); con la viga al alma de la columna tienen modelo
todos los tipos no sísmicos (alas CJP con placas de conexión y placas de ala). El ejemplo `examples/momento_soldado.ocnx` tiene los cinco tipos y una
viga al alma de la columna.

El momento a columna HSS (`gui/hss_moment_panel.py`, `gui/hss_moment_window.py`) tiene en Geometría
las páginas que pide su detalle: siempre Conexión, Columna HSS y Placa del alma; además Soldadura
de las alas, Diafragmas o placas pasantes (también la del diafragma interno), WT o Pernos del ala, y
Diseño sísmico (nada u OMF, clase FR o PR). Las columnas V2 y M2 de Cargas
aparecen con vigas en las dos caras. Los límites de aplicación van en su propio grupo del árbol. Con
OMF, el árbol añade el bloque de AISC 341-22 §E1.6. Si las piezas llegan a unirse, Resolver corre también CalculiX para las combinaciones marcadas y
la curva momento-giro (Análisis tiene la combinación, el resultado en 3D y el botón *Curva M-θ*). El
ejemplo `examples/momento_columna_hss.ocnx` tiene ocho conexiones, con todos los detalles; MT-8 es de un marco ordinario.

El corte a columna HSS usa el panel del corte simple (`gui/shear_tab_panel.py`), con cuatro tipos en el
diálogo: placa a la cara, placa pasante, ángulo doble y un ángulo. El ángulo doble pide además dónde va su
soldadura (cara o esquinas del tubo, con proceso SMAW o GMAW) y su cateto. El ejemplo
`examples/corte_columna_hss.ocnx` tiene los cuatro.

Los arriostres en la unión viga-columna tienen en Geometría las páginas Perfiles,
Arriostre superior, Piezas del W superior, Cartela superior, Arriostre inferior, Piezas del W
inferior, Cartela inferior, Cartela a la
columna, Cartela a la viga, Viga a la columna y Sismo; los campos que no aplican a la configuración quedan
desactivados, y las columnas de cargas que no aplican se ocultan. Resolver corre el cálculo
analítico de todas las combinaciones y la disposición y el modelo CalculiX de las combinaciones marcadas y las curvas (casilla *Curvas de la
unión* en Identificación); la pestaña de resultados muestra el campo elegido en 3D. El
ejemplo `examples/arriostres_viga_columna.ocnx` tiene trece uniones: los cuatro tipos, una con
ángulos dobles como arriostres, una con el punto de trabajo en la esquina, una SCBF, una con la
cartela empernada a la viga, una con el HSS empernado a la cartela, otra SCBF con HSS redondos y
barras de refuerzo, y tres con arriostres de perfil W (por el alma con T, por las alas con placas
en el alma y una SCBF con las piezas soldadas). Con un
sistema en la página Sismo, los resultados tienen el bloque «AISC 341-22» con los requisitos que
no dependen de la carga, y Resolver agrega en SCBF las curvas momento-giro en los dos sentidos.

Los arriostres en una columna HSS usan las mismas páginas, con dos tipos en el diálogo: cartela en la
cara y cartela pasante. Al cambiar *La unión llega a* entre una columna W y una HSS, el programa pone un
perfil usual y las uniones que esa columna admite. En Cargas aparece la columna Mc. Resolver corre solo
el cálculo analítico. El ejemplo `examples/arriostres_columna_hss.ocnx` tiene cuatro uniones: cartela en
la cara, pasante, dos arriostres cerca del extremo de la columna y un pórtico ordinario (OCBF).

Los arriostres en chevrón (V, V invertida y X de dos pisos) siguen el mismo esquema (editor
`ChevronEditor`, ventana `ChevronWindow`, modo `chevron`), con las páginas Perfiles, Viga como
miembro, un arriostre derecho, uno izquierdo (cada uno con su página Piezas del W si es de ese
perfil) y una cartela por cada ala, Cartela a la viga,
Atiezadores y Sismo. El arriostre izquierdo repite el derecho mientras está marcada *Igual al arriostre
derecho*; al desmarcarla se copian sus datos. En Cargas solo se ven las columnas de los arriostres
que existen, y M y N cuando se da la luz de la viga. Resolver corre el cálculo analítico y la
disposición de pernos, y después CalculiX en las combinaciones marcadas y las curvas
fuerza-desplazamiento (*Curvas de la unión con CalculiX*, en Identificación). El ejemplo
`examples/arriostres_chevron.ocnx` tiene nueve uniones: V invertida, V con
ángulos dobles y cartela empernada, X de dos pisos, esfuerzo concentrado con atiezadores, HSS
empernados con una placa, arriostres desiguales, un pórtico especial (SCBF), una X de dos pisos con
arriostres W en un pórtico ordinario (OCBF) y una V invertida con arriostres W en uno especial. Con un sistema en la
página Sismo, los resultados tienen el bloque «AISC 341-22» y las combinaciones con las fuerzas por
capacidad.

La placa embebida en concreto sigue el mismo esquema (editor `EmbeddedPlateEditor`, ventana
`EmbeddedPlateWindow`, modo `embedded_plate`), con las páginas Viga y configuración, Placa
simple, Pernos de la viga, Placa embebida, Pernos de cabeza, Concreto, Barras del muro o columna,
Refuerzo de anclaje, Giro y Sismo. En Cargas solo hay V y P, con combinaciones LRFD. Resolver corre el
cálculo analítico y la disposición de pernos y después, con el trabajador del corte simple
(`ShearTabFemWorker`), CalculiX en las combinaciones marcadas y la curva momento-giro. Las
combinaciones con la reacción hacia arriba quedan solo analíticas y el registro las nombra. En la
vista 3D del modelo el concreto se dibuja cortado por la mitad para ver los pernos. La barra de estado nombra la verificación de resistencia que
gobierna; una dimensión solo aparece ahí cuando no cumple. El ejemplo
`examples/placa_embebida.ocnx` tiene siete uniones: muro, columna, placa extendida, borde inferior
con horquillas, refuerzo de anclaje a tracción, viga con tracción y sismo con Ω0.

Los nudos de armadura HSS (T o Y, X, K con separación y K con traslape) siguen el mismo esquema
(editor `HSSJointEditor`, ventana `HSSJointWindow`, modo `hss_joint`), con las páginas Nudo y
cordón, Diagonal 1, Diagonal 2 y Separación o traslape. La diagonal 2 repite la 1, salvo el
ángulo, mientras está marcada *Igual a la diagonal 1*. Las páginas de datos muestran la geometría
que resulta (separación o traslape, excentricidad, β y γ) y los avisos del nudo mientras se
escribe. En Cargas solo se ven las columnas que aplican: los momentos, en nudos T, Y y X; F0, si
hay una cara sin diagonales. Resolver corre el cálculo analítico y los límites de aplicación y el
modelo CalculiX (`HJFemWorker`) de las combinaciones marcadas y las curvas del nudo, si están
marcadas en Identificación; Análisis muestra los resultados en la vista 3D y las curvas en una
ventana. El ejemplo
`examples/nudos_armadura_hss.ocnx` tiene seis nudos: K con separación, N con traslape, T con
momentos, X, K de tubos redondos y K con una correa en la cara opuesta.

Los nudos de armadura con cartela (cordón 2L, T o HSS) siguen el mismo esquema (editor
`GussetJointEditor`, ventana `GussetJointWindow`, modo `gusset_joint`), con las páginas Nudo y
cordón, Cartela al cordón, Diagonal izquierda, Montante, Diagonal derecha y Cartela; solo se ven las
de las barras que tiene la configuración. Cambiar el tipo de cordón o de barra pone el perfil usual
del tipo nuevo, y la lista de perfiles lo sigue. Los campos que no aplican quedan desactivados. Las
páginas muestran la geometría que resulta (punta de cada barra, bordes y altura de la cartela) y los
avisos o el error de los datos. Resolver corre el cálculo analítico, la disposición y el modelo
CalculiX (`GJFemWorker`) de las combinaciones marcadas y las curvas del nudo, si están
marcadas en Nudo y cordón; Análisis muestra los resultados en la vista 3D y las curvas en una
ventana. El ejemplo
`examples/nudos_armadura_cartela.ocnx` tiene siete nudos: K con cordón 2L soldado y empernado, N y KT
con cordón WT, K con cordón HSS, K con cartela pasante y PIPE empernado, y T con carga en el nudo (ASD).

El cordón empalmado y los apoyos usan la misma ventana y el mismo editor; sus campos están en
`gui/truss_end_panel.py`. Con cordón 2L o T aparece la página Empalme del cordón, con la casilla que lo
corta en el nudo y la de la placa bajo las alas (opcional, marcada al activar el empalme). El diálogo
tiene dos tipos más en *Nudos de armadura*: Apoyo de armadura sobre un asiento (páginas Apoyo y cordón,
Asiento y Estructura de apoyo) y Apoyo de armadura contra una columna (Columna, Unión a la columna,
Diagonal inferior, Cordón, Diagonal superior y Cartela contra la columna). La cinta y el árbol solo
muestran las páginas del nudo actual, y las columnas de cargas cambian de nombre con él. Cambiar lo que
hay bajo el asiento pone los datos usuales de ese apoyo. El cordón empalmado se resuelve también con
CalculiX, con sus dos curvas (tracción y compresión del cordón), y los dos apoyos, con las de sus barras;
contra una columna, el cordón es una barra más. El ejemplo
`examples/apoyo_empalme_armadura.ocnx` tiene ocho: dos cordones empalmados (el primero, con la placa
empernada), cuatro asientos y dos uniones a una columna.

La viga continua sobre columna sigue el mismo esquema (editor `BeamOnColumnEditor`, ventana
`BeamOnColumnWindow`, modo `beam_on_column`); las páginas de placa, pernos y atiezadores solo
aparecen en las configuraciones que los tienen. Resolver corre el cálculo analítico y la
disposición de pernos y después (`BCFemWorker`) CalculiX en las combinaciones marcadas y las curvas
marcadas en Identificación. La rigidez de la curva lateral entra en la tabla de verificaciones. El
ejemplo `examples/viga_sobre_columna.ocnx` tiene ocho uniones: placa apernada sobre HSS con
riostra (los datos del ejemplo 6.1 de la Guía de Diseño 24, con sujeción agregada), atiezadores
sobre un tubo redondo, viga soldada sobre una W, columna extrema, columna W
girada, viga con pendiente de 8°, viga armada de altura variable y viga acartelada. La página
*Altura de la viga* (bloque `profile`) habilita los datos del tipo elegido: constante, variable o
acartelada.

El nudo libre (editor `FreeJointEditor`, ventana `FreeJointWindow`, modo `free_joint`) no tiene una
página por pieza: la página Barras y la página Operaciones son listas ordenadas y abajo se editan
los datos de la fila elegida, que la vista 3D marca en rojo. Cada cambio vuelve a dibujar el nudo
hasta la primera operación que no se puede hacer, y el error dice cuál es. En Cargas se elige la
barra y una tabla compara la suma de las cargas con las de la barra que sostiene el nudo. Resolver
revisa la disposición, corre CalculiX en las combinaciones marcadas (`FLFemWorker`), verifica cada una
con las fuerzas del modelo y calcula las curvas si están marcadas en Identificación. Mientras falte
una combinación por resolver, la barra de estado y *Todas las conexiones* dicen *Incompleta*. *Proyecto › Convertir en nudo libre* agrega el nudo
libre de la conexión elegida (de una placa base, el de la primera del proyecto), y la familia *Nudo libre desde el catálogo* de *Agregar conexión* empieza uno con
los datos iniciales de un tipo; un aviso dice lo que no se lleva. Ejemplo `examples/nudo_libre.ocnx`;
datos en [nudos_libres.md](nudos_libres.md).

![Conexión de momento con placa de extremo](img/placa_extremo_interfaz.png)

Los empalmes de viga y de columna tienen en Geometría las páginas Miembros,
Cubreplacas de ala, Pernos de ala, Cubreplacas de alma, Pernos de alma y Soldaduras.
Sus cargas son V, M y P en la sección del empalme y, en columnas, Vw y Mw del eje
débil. Resolver corre el cálculo analítico y la disposición de pernos y CalculiX en
las combinaciones marcadas en Cargas (todas las configuraciones) y la curva
momento-giro (siempre en vigas; en columnas con la casilla de Miembros); en Análisis ›
Resultados se elige la combinación y el resultado (von Mises, deformación plástica,
desplazamiento o la malla) y Curva M-θ muestra la curva. La página Diseño sísmico
activa AISC 341-22: sus combinaciones de capacidad se suman a las del proyecto en la
tabla y en el árbol, con el bloque AISC 341-22 de requisitos. Las columnas se ven
verticales.

La primera placa base sigue en los bloques `base_plate`, `cases` y `combinations` de
OpenConex, así que los archivos anteriores no cambian. Las siguientes son una entrada
más de la lista, con `"type": "base_plate"`, esos mismos bloques y lo que agrega
OpenFEMConex en `additions` (`openfemconex/base_plates.py`). Materiales, pernos,
secciones y leyes son de todo el proyecto. En la línea de comandos,
`openfemconex run archivo.ocnx --connection PB-2` elige una placa base por su nombre.
Las demás conexiones van en `"openfemconex": {"connections":
[...]}`, cada una con su `type`, su `name`, sus datos con unidades y sus
combinaciones mayoradas. Los iconos se generan con
`tools/render_connection_icons.py`.

## Datos que agrega OpenFEMConex

Además de los datos de OpenConex, el `.ocnx` puede llevar un bloque
`"openfemconex"` con anclajes por coordenadas (Geometría › Anclajes), refuerzo
del pedestal (Geometría › Refuerzo del pedestal) y rigidizadores (Geometría ›
Rigidizadores). Un archivo con ese bloque solo se abre en OpenFEMConex. La
llave de cortante usa el campo `shear_lug` de OpenConex.

## Empaquetado

```bash
.venv/bin/pip install pyinstaller
```
```bash
.venv/bin/pyinstaller --noconfirm packaging/openfemconex.spec
```

Deja la aplicación en `dist/openfemconex/` (unos 1 GB por VTK y Qt), con Gmsh y,
si hay un `ccx` en el sistema al construir, también CalculiX. El mismo
ejecutable abre la interfaz o, con `run`, hace de línea de comandos. Al correr
prefiere el `ccx` del sistema y usa el incluido si no hay otro.

Estado por sistema:

| Sistema | Estado |
|---|---|
| Linux | Construido y probado en Ubuntu 24.04: interfaz y análisis con el `ccx` incluido. No se probó en una máquina sin CalculiX instalado, y el `ccx` de Ubuntu depende de OpenMPI, así que conviene verificarlo antes de distribuir |
| Windows y macOS | El flujo `.github/workflows/package.yml` los construye (CalculiX desde conda-forge y Homebrew), pero no se ha ejecutado: el repositorio aún no tiene remoto |

Pendiente para una distribución formal: AppImage en Linux, instalador en
Windows, firma y notarización en macOS.
