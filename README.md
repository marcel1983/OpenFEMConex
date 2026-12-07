# OpenFEMConex

[English](README.en.md) · **Español**

Aplicación de escritorio de código abierto para diseñar conexiones de acero con
elementos finitos. Hoy resuelve **placas base de columna con anclajes**: arma el
modelo, lo resuelve con [CalculiX](http://www.calculix.de/) y verifica cada
componente según **AISC 360**, la **Guía de Diseño 1 del AISC** y el **ACI 318,
capítulo 17**, con las fuerzas que da el modelo.

Software libre bajo [AGPL-3.0-or-later](LICENSE).

**OpenFEMConex y OpenConex.** [OpenConex](https://github.com/marcel1983/openconex)
diseña conexiones con los métodos de cálculo de los manuales y guías del AISC;
OpenFEMConex resuelve la misma placa base con un modelo de elementos finitos,
usa el mismo archivo de proyecto `.ocnx` y toma de OpenConex el catálogo de
perfiles y los materiales.

[Descargar](#descargas) · [Participar](#participar) ·
[Reportar un problema](https://github.com/marcel1983/openfemconex/issues/new/choose)

![Verificación de una placa base](docs/img/gui_verificacion.png)

## Qué hace

- **Modelo FEM por componentes.** Columna, placa y rigidizadores como sólidos de
  acero elástico-plástico; concreto con contacto sin tracción y fricción; anclajes
  como resortes solo a tracción unidos a la arandela; llave de cortante como
  resorte de aplastamiento.
- **Geometría.** Perfiles W, M, S, HP, HSS rectangular, cuadrado y circular y Pipe
  del catálogo AISC; anclajes en filas o por coordenadas; arandelas soldadas;
  rigidizadores (perfiles W y tubos); llave de cortante; pedestal con refuerzo,
  ganchos de 90° o 180° y horquillas en U; columna inclinada hasta 30° en cada
  plano (x-z, y-z), con las cargas en los ejes de la columna.
- **Arriostres en la placa base (en desarrollo).** Hasta cuatro arriostres (HSS
  ranurado o ángulos simples o dobles apernados) que llegan a la base por cartelas:
  método de fuerzas uniformes, Whitmore, pandeo, bloque de corte, soldaduras y alma
  de la columna (AISC 360-22, Manual Parte 13); su fuerza se suma a la columna en
  la placa base. Se editan en Geometría › Arriostres y se dibujan en la vista 3D.
- **Columnas y materiales.** Columnas cruciformes (perfil W y perfil cruzado en
  dos T); perfiles I armados de placas con editor y propiedades; editor de aceros
  y grados de anclaje con ley constitutiva bilineal, elastoplástica, trilineal o
  por tabla y vista previa de la curva.
- **Vista.** Cotas de la placa, del arreglo de anclajes, de f y de hef; número de
  cada anclaje; zoom, centrar y vistas. Editor de combinaciones de carga;
  soldadura columna-placa de filete o CJP.
- **Reporte.** HTML, PDF y Word editable, con ficha de identificación (proyecto,
  conexión, ingeniero, revisión) y planta y elevación acotadas con llamadas de
  elemento, material y soldadura.
- **Análisis.** Malla automática normal o rápida (entre un quinto y la mitad del
  tiempo); ventana de avance con cada incremento de CalculiX y botón Cancelar.
- **Cargas.** P, V y M en los dos ejes; combinaciones ASCE 7 LRFD y ASD o propias;
  levantamiento neto.
- **Verificaciones**, cada una con su fórmula, valores y cláusula:

  | Componente | Verificaciones |
  |---|---|
  | Concreto | Aplastamiento (AISC 360 J8), arrancamiento en tracción y cortante, palanca, desprendimiento lateral (ACI 318 §17.6 y §17.7) |
  | Anclajes | Acero a tracción y cortante, extracción, interacción (§17.8), tracción con cortante y flexión con arandela soldada (AISC J3) |
  | Placa | Deformación plástica del FEM y flexión por tracción de anclajes (DG1) |
  | Soldaduras | Columna-placa y rigidizadores con aumento direccional (AISC J2.4) |
  | Pedestal | Refuerzo de anclaje (§17.5.2.1), flexocompresión y cuantía mínima |
  | Cortante | Fricción o llave de cortante (§17.11) |

- **Pernos pasantes en concreto (en desarrollo).** Viga con placa frontal unida a
  un muro o columna nuevo con pernos pasantes sin adherencia y placa posterior
  corrida: verificaciones analíticas de la placa (Guías de Diseño 16 y 4), del
  concreto (aplastamiento §22.8, punzonamiento §22.6, hendimiento, puntal y tensor
  Cap. 23, flexocompresión del muro o columna) y del cortante por fricción o con
  grout; una viga o dos vigas opuestas con los mismos pernos. Por ahora en el
  interfaz con cálculo analítico, modelo CalculiX (placa posterior flexible, o las
  dos vigas opuestas cargadas a la vez en un mismo modelo) y reporte.
- **Corte simple con placa (en desarrollo).** Placa simple convencional o extendida
  al ala o al alma de una columna o al alma de una viga principal con la viga
  destajada: grupo de pernos por centro instantáneo, placa, soldadura, viga
  destajada y carga axial (motor de OpenConex, Manual AISC Partes 9, 10 y 12),
  límites de la configuración, geometría del apoyo, disposición de pernos y giro
  requerido, con revisión opcional de la deriva. Interfaz, cálculo analítico,
  modelo CalculiX (placa, viga y pernos con la ley de la Parte 7), reporte y
  ayuda (F1 en cada dato abre su sección) y curva momento-giro siempre calculada
  (giro disponible y rigidez de una conexión simple).
  También placa de extremo a corte y ángulo doble empernado (con modelo CalculiX:
  contacto con el apoyo y pernos a corte y tracción, y su curva momento-giro),
  asientos no rigidizado y rigidizado y placas dobladas esviadas (cálculo
  analítico, vista 3D y ayuda).
  Ejemplo `examples/corte_simple.ocnx`.
- **Momento con placa de extremo (en desarrollo).** Viga a ala de columna con placa
  al ras o extendida (4E, 4ES, 8ES y multifila): líneas de fluencia y pernos con
  acción de palanca (Guías de Diseño 16 y 4), lado de la columna (flexión del ala,
  alma, zona de panel, placas de continuidad y doble) y diseño sísmico precalificado
  AISC 358-22. Interfaz, vista 3D, cálculo analítico, modelo CalculiX (placa,
  rigidizadores, pernos y la columna completa con sus placas de continuidad y placa
  doble),
  curva momento-rotación con la clasificación FR, PR o simple (AISC 360 §B3.4),
  reporte y ayuda.
- **Empalmes de vigas y columnas.** Empalmes pernados con
  cubreplacas: de viga (cubreplacas de ala exteriores e interiores y de alma) y de
  columna (rellenos, extremos fresados y cubreplacas de alma opcionales). Empalmes
  soldados: viga CJP, viga con cubreplacas soldadas, columna PJP o CJP y columna
  soldada en taller y pernada en obra. Momento del eje débil en columnas. Con el motor
  de OpenConex (AISC 360-22 y Manual Partes 7, 8, 11 y 14), disposición de pernos,
  vista 3D, reporte y ayuda. Ejemplos `examples/empalmes.ocnx` y
  `examples/empalmes_soldados.ocnx`. Todos se resuelven además con CalculiX
  (miembros, cubreplacas, pernos con la ley de la Parte 7, soldaduras y apoyo de los
  extremos fresados), con la curva momento-giro (siempre en vigas, opcional en
  columnas). Diseño sísmico AISC 341-22 (sistema sismorresistente y pórticos
  especiales). Empalme de viga con placas de extremo pernadas (Guía de Diseño 16,
  con el motor de placa de extremo de OpenConex y medio modelo en CalculiX). Placa de
  tope entre columnas W de distinto peralte, con atiezadores opcionales sobre la menor
  (analítico y CalculiX; ejemplo en `examples/empalmes_atiezadores.ocnx`).
- **Apoyo de armadura en columna HSS o W.** Armadura soldada a una placa pernada a otra
  placa soldada a la columna HSS, con atiezadores triangulares entre las filas de
  pernos, o pernada directamente al ala de una columna W (fluencia local y
  aplastamiento del alma, §J10).
  Todo editable: perfiles del catálogo para cada barra (cuerdas, diagonal y montante,
  cada una opcional), placas, pernos, atiezadores y columna; las cargas dan las seis
  fuerzas del extremo de cada barra. Motor de OpenConex (AISC 360-22 Capítulos J y K,
  Manual Partes 7, 9 y 13), disposición de pernos, modelo CalculiX (columna, placas
  en contacto, atiezadores, pernos y barras) con sus verificaciones, vista 3D, reporte
  y ayuda. Ejemplo `examples/apoyo_armadura.ocnx` (dos apoyos en HSS y uno en W).
- **Empalme de angulares sencillos y dobles.** Dos tramos de un L o de un 2L espalda
  con espalda (cuerdas, diagonales, arriostres) unidos con cubreplacas en una o las dos
  alas, placa central a doble corte con rellenos o ángulos de empalme interiores, todo
  pernado (seis configuraciones). Todo editable, con tramos de distinto espesor; las
  cargas son N, V y M del miembro en la junta, repartidas entre las alas con la
  distribución elástica de la sección. Motor de OpenConex (AISC 360-22 Capítulos D, H
  y J, Manual Partes 7 y 9), disposición de pernos, modelo CalculiX (ángulos, placas o
  ángulos de empalme y pernos con la ley de la Parte 7) con sus verificaciones, curva
  fuerza-alargamiento opcional (fuerza alcanzada y resorte axial del empalme), vista
  3D, reporte y ayuda. Ejemplo `examples/empalmes_angulares.ocnx`.
- **Empalme de tubos HSS redondos, rectangulares y cuadrados** (vigas y columnas).
  Seis configuraciones: brida redonda pernada, bridas rectangulares con pernos en dos
  o en cuatro lados, soldadura directa CJP o PJP, placa de tope entre tubos (con
  cambio de sección) y placa pasante ranurada, simple o en cruz. Todo editable; cada
  configuración toma N en tracción y compresión, los dos cortantes, la torsión y los
  dos momentos. Motor de OpenConex (AISC 360-22 Capítulos D a K, Manual Partes 7 y 9 y
  Guía de Diseño 24 de AISC), disposición de pernos y soldaduras, modelo CalculiX de
  las bridas y de la placa de tope (tubos, placas con contacto, pernos y soldaduras),
  curva momento-giro (vigas siempre, columnas opcional), AISC 341-22 §D2.5 y §E3.6g
  para columnas, vista 3D, reporte (FEM primero) y ayuda. Atiezadores (cartelas) opcionales en R-1, C-1,
  C-2 y P-1, en el empalme W con placas 4ES/8ES y en la placa de tope entre columnas W
  (Guía de Diseño 39). Ejemplos
  `examples/empalmes_hss.ocnx` y `examples/empalmes_atiezadores.ocnx`.
- **Columna apoyada sobre una viga** (columna W o HSS sobre el ala superior de una viga
  W). Cuatro configuraciones: placa base apernada al ala, con atiezadores de apoyo,
  columna soldada al ala y columna arriba y abajo de la viga. Columna en cualquier
  orientación, excentricidad, extremo cepillado, arriostramiento y restricciones a
  torsión de la viga editables. Motor de OpenConex (AISC 360-22 §J10 y Capítulo J,
  Manual Partes 7 y 9, Guías de Diseño 9 y 13): soldadura, pernos con palanca en la
  placa y en el ala, alma de la viga (§J10.1 a §J10.5), atiezadores y torsión de la
  viga; disposición de pernos; modelo CalculiX para columnas W y HSS rectangulares
  (viga, atiezadores, placa con contacto, pernos y soldadura) y curva momento-giro
  opcional; columna inclinada hasta 30° por eje (filete oblicuo); vista 3D, reporte (FEM
  primero) y ayuda.
  Ejemplo
  `examples/columna_sobre_viga.ocnx`.
- **Varias conexiones por proyecto.** **Proyecto › Agregar conexión** abre un
  selector con los tipos agrupados por familia y la vista isométrica de cada uno; cada conexión tiene sus datos,
  cargas, verificaciones y reporte, y el ribbon cambia según el tipo.
- **Ediciones.** Normas vigentes (AISC 360-22, ACI 318-19) o las de la DG1 2.ª ed.
  (AISC 360-05, ACI 318-08) para reproducir sus ejemplos.
- **Reporte** en HTML o PDF con gráficos de geometría, esfuerzos, deformación
  plástica, desplazamientos, presión de contacto y fuerzas por anclaje.
- **Interfaz** con ribbon por etapas, visor 3D, ayuda integrada, español e inglés
  y tema claro u oscuro. También se usa desde la línea de comandos.

## Validación

Los ejemplos de la Guía de Diseño 1 se reproducen en las pruebas automáticas.
Algunos resultados del FEM:

| Ejemplo | Guía | OpenFEMConex |
|---|---|---|
| DG1 2.ª ed. 4.7, momento grande: tracción en anclajes | 76.0 kips | 76.7 kips |
| DG1 2.ª ed. 4.5, levantamiento: fuerza por anclaje | 17.5 kips | 17.5 kips |
| DG1 2.ª ed. 4.11, anclaje con arandela soldada | 46.7 > 25.1 ksi | 46.7 > 25.1 ksi |

Detalle en [docs/validacion.md](docs/validacion.md) y
[docs/verificaciones.md](docs/verificaciones.md).

## Descargas

Descarga la última versión desde
[GitHub Releases](https://github.com/marcel1983/openfemconex/releases/latest),
en la sección *Assets*. No hace falta instalar Python ni CalculiX: van dentro.

- **Windows:** `openfemconex-vX.Y.Z-windows-x64.zip`. Descomprime la carpeta completa
  y ejecuta `openfemconex.exe`.
- **Linux:** `openfemconex-vX.Y.Z-linux-x86_64.tar.gz`. Descomprime y ejecuta
  `openfemconex/openfemconex`.
- **macOS (Apple Silicon):** `openfemconex-vX.Y.Z-macos-arm64.zip`, que contiene
  `OpenFEMConex.app`.

Los ejecutables no están firmados. En Windows, si aparece SmartScreen, elige
*Más información › Ejecutar de todas formas*; en macOS, clic derecho en la
aplicación › *Abrir* la primera vez.

## Instalación desde el código

Requiere Python 3.12 y CalculiX (`ccx`).

```bash
sudo apt install calculix-ccx
```
```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[gui]"
```

[OpenConex](https://github.com/marcel1983/openconex), que aporta el catálogo de
perfiles AISC, los materiales y el formato de proyecto, y Gmsh se instalan como
dependencias. Para usar otro ejecutable de CalculiX defina `OPENFEMCONEX_CCX`.

En Linux, Qt necesita `libxcb-cursor0`.

## Uso

```bash
.venv/bin/openfemconex-gui examples/dg1_2ed_ej_4_7.ocnx
```
```bash
.venv/bin/openfemconex run examples/dg1_2ed_ej_4_7.ocnx --combo LRFD-2
```

Los proyectos son archivos `.ocnx` de OpenConex; la carpeta `examples` tiene los
ejemplos de la guía y casos con rigidizadores, pedestal reforzado y llave de
cortante. La ayuda del programa (pestaña Ayuda) explica el flujo de trabajo, el
modelo y las verificaciones. Ver también [docs/interfaz.md](docs/interfaz.md).

## Empaquetado

`packaging/openfemconex.spec` arma con PyInstaller una aplicación que incluye
Gmsh y, si está en el sistema, CalculiX.

## Desarrollo

```bash
.venv/bin/pip install -e ".[gui,dev]" && .venv/bin/python -m pytest
```

Las pruebas marcadas `ccx` corren CalculiX y tardan unos minutos; se omiten con
`-m "not ccx"`.

## Participar

No hace falta programar para ayudar. Desde
[Issues](https://github.com/marcel1983/openfemconex/issues/new/choose) puedes:

- aportar un **caso de validación**: un ejemplo con resultado conocido (guía de
  diseño, libro, cálculo a mano u otro programa) que se convierte en prueba
  automática;
- reportar un **error de cálculo** o un **fallo** del programa;
- **solicitar una característica**, por ejemplo un nuevo tipo de conexión.

La [guía paso a paso](https://marcel1983.github.io/#guia) explica cómo descargar, instalar y
reportar. Las preguntas de uso van a
[Discussions](https://github.com/marcel1983/openfemconex/discussions). Para
aportar código, ver [CONTRIBUTING.md](CONTRIBUTING.md).

## Aviso

Herramienta de apoyo. La responsabilidad del diseño corresponde al profesional
que lo firma, que debe verificar los resultados.

## Licencia

[AGPL-3.0-or-later](LICENSE). Usa CalculiX (GPL), Gmsh (GPL), OpenConex (GPL),
Qt for Python (LGPL), VTK y PyVista (BSD/MIT); las licencias GPL-3.0 son
compatibles con la AGPL-3.0 (sección 13). Si ofrece el programa modificado como
servicio en red, debe dar acceso a su código fuente. Las memorias y modelos que
genere con OpenFEMConex son suyos.
