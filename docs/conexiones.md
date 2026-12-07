# Tipos de conexión: lo que todos comparten

Todas las conexiones del programa siguen las mismas reglas de interfaz y de
reporte, para que el usuario trabaje igual con cualquiera.

## Estado de los tipos

| Tipo | Clave | Cálculo analítico | Modelo CalculiX | Estado |
|---|---|---|---|---|
| Placa base | `base_plate` | DG1 (camino de la guía); arriostres con cartelas por AISC 360-22 y Manual Parte 13 (`brace.py`, bloque `braces`) y diseño sísmico SCBF/OCBF por AISC 341-22 (`brace_seismic.py`) | Sí (cartelas pegadas a placa y columna con la fuerza del arriostre en la unión) | Completo; arriostres con interfaz, vista 3D, reporte, cartela en el FEM y diseño sísmico |
| Pernos pasantes en concreto | `through_bolt` | AISC 360, ACI 318 | Sí (placa de extremo, placa posterior o viga opuesta) | Completo |
| Corte simple con placa (convencional y extendida) con ángulo doble empernado (`configuration: double_angle`, bloque `angles`; en el diálogo, tipo `shear_double_angle`) con placa de extremo a corte (`configuration: end_plate`; tipo `shear_end_plate`) y con asientos no rigidizado y rigidizado (`configuration: seated` con bloque `seat`, `stiffened_seat` con bloque `stiffener`, ambos con `top_angle`; tipos `shear_seat` y `shear_stiffened_seat`) y con placas dobladas esviadas (`configuration: bent_plate`, bloque `bent_plate`; tipo `shear_bent_plate`) | `shear_tab` | AISC 360-22 y Manual 16.ª ed. Partes 7, 9, 10 y 12 (motor de OpenConex) | Sí para la placa simple (`shear_tab_fem`: placa y viga hasta el centro del vano, pernos con la ley de la Parte 7 y la holgura de los agujeros; apoyo rígido) y la placa de extremo y el ángulo doble (`shear_face_fem`: contacto con el apoyo y pernos a tracción y corte; en el ángulo doble, pernos del alma a corte doble); los demás tipos, analíticos | Interfaz (`gui/shear_tab_panel.py`, `gui/shear_tab_window.py`, `st_scene.py`), analítico, geometría, giro requerido, CalculiX con verificaciones de pernos, soldadura y deformación plástica, curva momento-giro siempre calculada (giro disponible y rigidez K_s·L/EI), reporte y ayuda con F1 por dato (`shear_tab_project.py`) |
| Momento con placa de extremo | `moment_end_plate` | AISC 360-22, DG16/DG4 y AISC 358-22 (motor de OpenConex) | Sí (`end_plate_fem`: placa, columna completa con placas de continuidad y placa doble, pernos, rigidizadores) | Interfaz, analítico, CalculiX, curva momento-rotación con clasificación FR/PR, reporte y ayuda |
| Empalmes de viga y de columna (`member: beam` o `column`). Configuraciones: `bolted` (cubreplacas pernadas), `cjp`, `welded_plates` y `end_plate` (vigas), `groove` (PJP o CJP), `shop_welded` y `butt_plate` (columnas); en el diálogo, tipos `splice_beam`, `splice_beam_cjp`, `splice_beam_welded`, `splice_beam_end_plate`, `splice_column`, `splice_column_groove`, `splice_column_shop` y `splice_column_butt`. Las soldaduras van en el bloque `weld` y la placa de extremo en el bloque `end_plate` | `splice` | AISC 360-22 y Manual 16.ª ed. Partes 7, 8, 11 y 14 (motor de OpenConex, `openconex.connections.splice.splice` y `.welded`) | Sí, todas las configuraciones (`splice_fem.py`), con la curva momento-giro | Interfaz (`gui/splice_panel.py`, `gui/splice_window.py`, `sp_scene.py`), analítico de todas las combinaciones, disposición de pernos como bloque propio, reporte y ayuda con F1 por dato (`splice_project.py`, `splice_advice.py`, tema 10). Modelo CalculiX de pernados y soldados con los resultados en la vista 3D y en el reporte; curva momento-giro (siempre en vigas, opción `curve` en columnas). AISC 341-22 (`splice_seismic.py`: combinaciones de capacidad de §D2.5 y §E3, ubicación, PJP al 200 %, zona protegida). Empalme con placas de extremo (`splice_end_plate.py`: motor de placa de extremo de OpenConex con la placa opuesta como "columna"; medio modelo CalculiX con el plano de simetría; en 4ES, 1/3 y 8ES, rigidizador de la extensión con `stiffener_thickness`, `stiffener_grade`, `stiffener_length`, `stiffener_plate_weld` y `stiffener_flange_weld` del bloque `end_plate`, Guía de Diseño 39, esbeltez siempre). Placa de tope entre columnas W de distinto peralte (`butt_plate`: bloque `butt` con `thickness`, `width`, `depth`, `grade`, `weld_upper`, `weld_lower`; `stiffeners` opcional con `count`, `thickness`, `grade`, `height`, `length`, `plate_weld`, `member_weld`): franja en voladizo o entre atiezadores por líneas de fluencia (interpretación del programa), filetes de cada columna, aplastamiento y reglas de la Guía de Diseño 39; en CalculiX la placa es una malla entre los dos extremos y los atiezadores triángulos escalonados atados |
| Apoyo de armadura en columna HSS o W (en el diálogo, tipos `truss_support_hss` y `truss_support_w`; el tipo sale del perfil de la columna, `truss_project.kind_of`): placa de armadura pernada a una placa de columna soldada a la HSS o directamente al ala de la W (dato `column_near_end`: la W termina en el nudo), atiezadores triangulares entre filas (bloque `stiffener`, opcional) y barras `top_chord`, `bottom_chord`, `diagonal` y `vertical` (bloque `members`, cada una opcional, con cualquier perfil del catálogo). Las cargas dan las seis fuerzas del extremo de cada barra (`CS_N` … `MO_Mz`) y la columna (`Pc`, `Mc`) | `truss_support` | AISC 360-22 Capítulos J y K y Manual 16.ª ed. Partes 7, 9 y 13 (motor de OpenConex, `openconex.connections.truss.support`) | Sí (`truss_fem.py`): columna, placas con contacto, atiezadores, pernos y barras como cuerpos rígidos | Interfaz (`gui/truss_panel.py`, `gui/truss_window.py`, `tr_scene.py`), analítico de todas las combinaciones, CalculiX de las combinaciones marcadas, disposición de pernos como bloque propio, reporte (FEM primero) y ayuda con F1 por dato (`truss_project.py`, `truss_advice.py`, tema 11). Columna HSS rectangular o W (HP, M, S); en la W, las verificaciones del alma de §J10 y un modelo CalculiX con las alas y el alma. Curva momento-giro opcional (dato `curve`, combinación `curve_combination`): rigidez K_s del apoyo para el modelo de la armadura |
| Empalme de angulares sencillos (L) y dobles (2L) (en el diálogo, tipos `splice_angle` y `splice_double_angle`; el tipo sale de la configuración, `angle_splice_project.kind_of`). Configuraciones (`configuration`): `one_leg` (L-1, ala de `one_leg`), `both_legs` (L-2), `nested` (L-3), `double_plates` (2L-1), `double_central` (2L-2, `h_plates` opcional) y `double_nested` (2L-3, ángulo `splice_angle`). Tramos `angle_a` y `angle_b` (vacío: el mismo), `long_leg`, `back_gap`, `joint_gap`, bloque `bolts` y un bloque por ala (`v`, `h`) con la disposición y la cubreplaca. Cargas N, Vy, Vz, My, Mz del miembro en la junta | `angle_splice` | AISC 360-22 Capítulos D, H y J y Manual 16.ª ed. Partes 7 y 9 (motor de OpenConex, `openconex.connections.splice.angle`) | Sí (`angle_fem.py`): ángulos, placas o ángulos de empalme y pernos con la ley de la Parte 7 | Interfaz (`gui/angle_splice_panel.py`, `gui/angle_splice_window.py`, `angle_scene.py`), analítico de todas las combinaciones, CalculiX de las combinaciones marcadas, disposición de pernos como bloque propio, reporte y ayuda con F1 por dato (`angle_splice_project.py`, `angle_splice_advice.py`, tema 12). Curva fuerza-alargamiento opcional (dato `curve`): fuerza alcanzada N_u frente a P_y y rigidez axial K_i del empalme. Ejemplo `examples/empalmes_angulares.ocnx` |
| Empalme de tubos HSS redondos, rectangulares o cuadrados, de vigas o columnas (en el diálogo, tipos `splice_hss_round_flange`, `splice_hss_flange_two_sides`, `splice_hss_flange_four_sides`, `splice_hss_groove`, `splice_hss_butt_plate` y `splice_hss_through_plate`; el tipo sale de la configuración, `hss_splice_project.kind_of`). Configuraciones (`configuration`): `round_flange` (R-1), `flange_two_sides` (C-1, caras de `sides`), `flange_four_sides` (C-2), `groove` (W-1), `butt_plate` (P-1) y `through_plate` (K-1). Tubos `tube_a` y `tube_b` (vacío: el mismo), `member`, `grade`, `plate_grade`, `finished_ends` y los bloques `bolts`, `flange`, `weld`, `groove`, `butt` y `through`; `stiffeners` opcional en R-1, C-1, C-2 y P-1 (atiezadores: `thickness`, `grade`, `height`, `length`, `plate_weld`, `member_weld`, `between`, `every`, `walls`, `count`; Guía de Diseño 39 y panel con líneas de fluencia, interpretación del programa); `curve` (curva momento-giro de una columna; las vigas siempre) y `seismic` (columnas: `system` SFRS o SMF, `Ry`, `splice_height`, `clear_height`, `story_height`). Cargas N, Vy, Vz, T, My, Mz en la junta | `hss_splice` | AISC 360-22 Capítulos D a K, Manual 16.ª ed. Partes 7 y 9 y AISC Design Guide 24, 2.ª ed. (motor de OpenConex, `openconex.connections.splice.hss`) | Sí para R-1, C-1, C-2 y P-1 (`hss_fem.py`): tubos y placas con contacto entre bridas, pernos como resortes entre agujeros y soldaduras como resortes rígidos; W-1 y K-1 solo analíticos | Interfaz (`gui/hss_splice_panel.py`, `gui/hss_splice_window.py`, `hss_scene.py`), analítico de todas las combinaciones, CalculiX de las combinaciones marcadas, disposición de pernos y soldaduras como bloque propio, reporte y ayuda con F1 por dato (`hss_splice_project.py`, `hss_splice_advice.py`, tema 13). Curva momento-giro (`hss_fem.moment_rotation`) y AISC 341-22 para columnas (`hss_seismic.py`). Ejemplos `examples/empalmes_hss.ocnx` y `examples/empalmes_atiezadores.ocnx` |
| Columna W o HSS apoyada sobre el ala superior de una viga W (en el diálogo, tipos `column_on_beam_bolted`, `column_on_beam_stiffened`, `column_on_beam_welded` y `column_on_beam_through`; el tipo sale de la configuración, `column_on_beam_project.kind_of`). Configuraciones (`configuration`): `bolted` (A-1), `stiffened` (A-2), `welded` (A-3) y `through` (A-4). `column`, `column_grade`, `orientation` (`along` o `across`), `lower_column` y `lower_forces` (A-4), `beam`, `beam_grade`, `eccentricity`, `milled`, `plate_grade` y los bloques `beam_side` (`end_distance`, `flanges_braced`, `unbraced_length`, `loaded_flange_restrained`, `torsion_span`, `torsion_position`), `plate`, `bolts`, `weld` y `stiffeners` (`use` en A-3 y A-4); `curve` y `curve_axes` (curva momento-giro); `tilt_x` y `tilt_y` (columna inclinada, grados; cargas en ejes de la columna). Cargas N, Vx, Vy, Mx, My, T de la columna en la placa (ejes de la viga), Mb de la viga y, en A-4 con `lower_forces`, Ni a Ti de la columna inferior | `column_on_beam` | AISC 360-22 §J10 y Capítulo J, Manual 16.ª ed. Partes 7 y 9, AISC Design Guides 9 y 13 (motor de OpenConex, `openconex.connections.column_on_beam.support`) | Sí, columnas W y HSS rectangulares (`cb_fem.py`): viga, atiezadores, placa en contacto, pernos y soldadura; curva momento-giro opcional (`curve`, `curve_axes`) | Interfaz (`gui/column_on_beam_panel.py`, `gui/column_on_beam_window.py`, `cb_scene.py`), analítico de todas las combinaciones, disposición como bloque propio, reporte y ayuda con F1 por dato (`column_on_beam_project.py`, `column_on_beam_advice.py`, tema 14). Ejemplo `examples/columna_sobre_viga.ocnx` |

El apoyo de armadura sigue el esquema del empalme (editor `TrussEditor`, ventana `TrussWindow`, modo `truss_support`); cada barra es una página con su casilla y las columnas de sus fuerzas se ocultan en Cargas cuando la barra no está. El empalme sigue el mismo esquema que la placa de extremo (editor `SpliceEditor`, ventana `SpliceWindow`, modo `splice`); el miembro y la configuración salen de `splice_project.KINDS`. El corte simple sigue el mismo esquema que la placa de extremo (editor `ShearTabEditor`, ventana `ShearTabWindow`); su botón Resolver corre por ahora solo el cálculo analítico. La placa de extremo (`end_plate_project.py`, `gui/end_plate_panel.py`, `gui/end_plate_window.py`, `ep_scene.py`) reutiliza los formularios, el editor de cargas y la tabla de verificaciones de los pernos pasantes (`ThroughBoltEditor` con sus propias `PAGES`, `FORM` y `LOADS`). Antes de su modelo
CalculiX hace falta definir su alcance (qué estados límite, qué se modela con
elementos sólidos y qué como resortes, cómo se apoya y se carga) igual que se
hizo con los pernos pasantes.

## Pestañas compartidas (`gui/stages.py`)

Un tipo nuevo llena un `StageActions` con lo que hace cada comando y llama a
`add_loads_tab`, `add_analysis_tab` y `add_report_tab`. Así queda:

- **Cargas**: casos de carga y combinaciones editables generadas a partir de
  ellos. El tipo implementa un `gui.loads.LoadsSource` (dónde guarda sus casos y
  combinaciones) y usa el `LoadsEditor` y el `CombinationsDialog` comunes.
- **Análisis**: el `AnalysisPanel` común (tamaño de malla, malla rápida, capas,
  hilos de CalculiX, análisis simultáneos, límite de deformación plástica) con el botón verde
  **Resolver**, **Detener** y **Ver avance de CalculiX**; en el ribbon, el mismo
  botón verde. Resolver corre las verificaciones analíticas y el modelo FEM. El
  avance de CalculiX se muestra en `gui.progress.SolveProgress` (incrementos,
  iteraciones, residuo y tiempo) y en el registro.
- **Reporte**: Generar, Abrir, Exportar PDF, Exportar Word y la Ficha.

## Orden del reporte

1. Ficha, veredicto global, datos, isométricos del modelo y de la malla.
2. Por combinación: resultados FEM con gráficos (von Mises, deformación
   plástica, desplazamiento, presión de contacto en cada placa apoyada), las
   verificaciones con demandas del FEM, luego las verificaciones analíticas y su
   traza.
3. Cierre común, `report.closing_blocks`: resumen por combinación (qué rige en
   el FEM y en el analítico), recomendaciones para lo que no cumple, requisitos
   de instalación que hacen válidas las hipótesis del análisis, y alcance y
   limitaciones.

El reporte se arma como bloques (`report.Block`) y de ahí sale el HTML
(`blocks_to_html`), el PDF (desde el HTML) y el Word (`report_docx.write_docx`),
así que los tres tienen el mismo contenido.

Los requisitos de instalación se escriben con palabras propias, ligadas a cada
hipótesis del modelo (por ejemplo, "el modelo supone contacto continuo bajo la
placa": mortero sin vacíos). No se copia texto de AISC ni de ACI.

## Ayuda con F1 (`MainWindow.context_help`)

Todas las conexiones abren la ayuda en la sección del dato que tiene el cursor.
Cada página de datos lleva las propiedades Qt `help_topic` (prefijo del archivo
del tema, por ejemplo `"08"`) y `help_section` (el título de la sección en el texto
en español); un campo puede tener su propia `help_section`. F1 sube por los padres
del widget con el foco hasta encontrarlas y `gui.help.find_section` traduce el
título al idioma activo por su posición: los temas de cada idioma tienen las mismas
secciones en el mismo orden (lo comprueba `tests/test_shear_tab_gui.py`). En los
formularios de `TBForm` esto se declara con `HELP_TOPIC`, `SECTIONS` (por página) y
el atributo `help` del campo (todos los campos lo tienen); en la placa base, con
`FIELD_HELP` de `gui/panels.py` (por página o bloque, o `página/clave` para un campo
con su propia sección, que puede estar en otro tema). Cada tema de conexión tiene
una sección de datos con una subsección por página que explica cada dato y dónde lo
usa el programa. `tests/test_shear_tab_gui.py` comprueba que la sección de cada
campo existe en su tema. Un tipo nuevo debe declarar los suyos.
