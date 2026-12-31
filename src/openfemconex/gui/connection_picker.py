# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Dialog to pick the type of a new connection, from isometric pictures."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from html import escape
from importlib import resources

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFontMetrics, QGuiApplication, QIcon, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from openfemconex import templates
from openfemconex.gui.state import FREE, ProjectState
from openfemconex.gui.theme import templates_dir
from openfemconex.i18n import tr
from openfemconex.units import display_units


@dataclass(frozen=True)
class ConnectionType:
    key: str
    title: str
    description: str
    available: bool = True


TYPES = (
    ConnectionType("base_plate", "Placa base",
                   "Columna sobre placa base con anclajes en pedestal o fundación. Modelo "
                   "de elementos finitos con CalculiX y verificaciones AISC 360, DG1 y "
                   "ACI 318."),
    ConnectionType("through_bolt", "Pernos pasantes en concreto",
                   "Viga con placa de extremo y pernos pasantes en un muro o columna nuevo de "
                   "concreto, con placa posterior corrida o viga opuesta. Cálculo analítico "
                   "y modelo CalculiX de la placa de extremo."),
    ConnectionType("shear_tab", "Corte simple con placa",
                   "Viga con placa simple (shear tab) soldada al ala o al alma de una columna "
                   "o al alma de una viga principal, configuración convencional o extendida, "
                   "con destaje y carga axial. Cálculo analítico AISC 360-22 y Manual 16.ª "
                   "ed.; giro requerido y revisión de deriva."),
    ConnectionType("shear_double_angle", "Corte simple con ángulo doble",
                   "Viga con dos ángulos empernados al alma y al ala o al alma de una columna "
                   "o al alma de una viga principal, con destaje y carga axial. Cálculo "
                   "analítico AISC 360-22 y Manual 16.ª ed., Parte 10; giro requerido."),
    ConnectionType("shear_end_plate", "Corte simple con placa de extremo",
                   "Viga con placa de extremo soldada a su alma y empernada al ala o al alma "
                   "de una columna o al alma de una viga principal, con destaje. Cálculo "
                   "analítico AISC 360-22 y Manual 16.ª ed., Parte 10; giro requerido."),
    ConnectionType("shear_bent_plate", "Corte simple con placas dobladas esviadas",
                   "Viga esviada con dos placas dobladas soldadas a su alma y empernadas al "
                   "alma de una viga principal o a una columna, con destaje. Cálculo analítico "
                   "AISC 360-22 y Manual 16.ª ed., Partes 8 y 10; giro requerido."),
    ConnectionType("shear_seat", "Corte simple con asiento",
                   "Viga apoyada en un ángulo de asiento apernado o soldado al ala o al alma de "
                   "una columna, con ángulo superior de estabilidad. Cálculo analítico AISC "
                   "360-22 y Manual 16.ª ed., Parte 10; giro requerido."),
    ConnectionType("shear_stiffened_seat", "Corte simple con asiento rigidizado",
                   "Viga apoyada en una placa de asiento sobre un rigidizador soldado al ala o "
                   "al alma de una columna, con ángulo superior de estabilidad. Cálculo "
                   "analítico AISC 360-22 y Manual 16.ª ed., Partes 9 y 10; giro requerido."),
    ConnectionType("shear_stiffened_seat_bolted", "Corte simple con asiento rigidizado "
                   "apernado",
                   "Viga apoyada en una placa de asiento sobre dos ángulos rigidizadores "
                   "apernados al ala o al alma de una columna, con ángulo superior de "
                   "estabilidad. Cálculo analítico AISC 360-22 y Manual 16.ª ed., Partes 7, "
                   "9 y 10 (tabla 10-7); giro requerido."),
    ConnectionType("shear_tab_hss", "Corte simple con placa en columna HSS",
                   "Viga con placa simple soldada a la cara de una columna HSS rectangular o "
                   "cuadrada. AISC 360-22, Manual 16.ª ed. y Guía de Diseño 24: esbeltez y "
                   "punzonado de la pared; carga axial con la carga de la columna; modelo "
                   "CalculiX del tubo y giro requerido."),
    ConnectionType("shear_through_plate", "Corte simple con placa pasante en columna HSS",
                   "Viga con placa que atraviesa una columna HSS y se suelda a sus dos caras, "
                   "para paredes esbeltas o más carga axial. AISC 360-22 y Guía de Diseño 24: "
                   "filetes y pared en las dos caras; modelo CalculiX con el tubo ranurado."),
    ConnectionType("shear_double_angle_hss", "Corte simple con ángulo doble en columna HSS",
                   "Viga con dos ángulos empernados a su alma y soldados a una columna HSS, con "
                   "filetes en la cara plana o ranura acampanada en las esquinas. AISC 360-22, "
                   "Manual 16.ª ed. y Guía de Diseño 24; modelo CalculiX del tubo."),
    ConnectionType("shear_single_angle_hss", "Corte simple con un ángulo en columna HSS",
                   "Viga con un ángulo empernado a su alma y soldado a la cara de una columna "
                   "HSS. AISC 360-22 y Manual 16.ª ed., tabla 10-12; modelo CalculiX del "
                   "tubo."),
    ConnectionType("shear_seat_hss", "Corte simple con asiento en columna HSS",
                   "Viga apoyada en un ángulo de asiento soldado a la cara de una columna HSS "
                   "rectangular o cuadrada, con ángulo superior soldado. Cálculo analítico "
                   "AISC 360-22 y Manual 16.ª ed., Parte 10: rotura de la pared en las "
                   "soldaduras y cara plana útil; giro requerido."),
    ConnectionType("shear_stiffened_seat_hss", "Corte simple con asiento rigidizado en "
                   "columna HSS",
                   "Viga apoyada en una placa de asiento sobre un rigidizador soldado a la cara "
                   "de una columna HSS rectangular o cuadrada. Cálculo analítico AISC 360-22 y "
                   "Manual 16.ª ed., tablas 10-8 y 10-15 (pared del tubo, con la carga de la "
                   "columna); giro requerido."),
    ConnectionType("moment_end_plate", "Momento con placa de extremo",
                   "Viga de acero al ala de una columna con placa de extremo al ras o "
                   "extendida (4E, 4ES, 8ES, multifila), con diseño sísmico AISC 358. "
                   "Cálculo analítico AISC 360-22 y Guías de Diseño 16 y 4."),
    ConnectionType("moment_welded_flange", "Momento con alas soldadas (CJP)",
                   "Alas de la viga soldadas a la columna con penetración completa y placa de "
                   "corte empernada en el alma, al ala o al alma de la columna. AISC 360-22 y "
                   "Manual 16.ª ed. Parte 12 (ejemplo II.B-3)."),
    ConnectionType("moment_wuf_w", "Momento WUF-W (sísmica)",
                   "Ala sin refuerzo soldada y alma soldada: alas y alma con penetración "
                   "completa y placa soldada. Conexión precalificada AISC 358-22 cap. 8 para "
                   "pórticos especiales e intermedios."),
    ConnectionType("moment_rbs", "Momento con sección reducida (RBS)",
                   "Alas soldadas con penetración completa y alas de la viga recortadas en "
                   "arco. Conexión precalificada AISC 358-22 cap. 5 para pórticos especiales "
                   "e intermedios."),
    ConnectionType("moment_welded_flange_plate", "Momento con placas de ala soldadas",
                   "Placas de ala soldadas con filetes a la viga y a la columna, y placa de "
                   "corte en el alma. AISC 360-22 y Manual 16.ª ed. Partes 9 y 12 (ejemplo "
                   "II.B-2)."),
    ConnectionType("moment_bfp", "Momento con placas de ala apernadas (BFP)",
                   "Placas de ala soldadas a la columna y apernadas a la viga. Manual 16.ª "
                   "ed. Parte 12 (ejemplo II.B-1) y, sísmica, AISC 358-22 cap. 7."),
    ConnectionType("moment_hss_diaphragm", "Viga a columna HSS con diafragma externo",
                   "Una placa rodea la columna HSS a la altura de cada ala y pasa la fuerza por "
                   "sus costados. Pernos, filetes o soldadura a tope con la viga. AISC 360-22 y "
                   "Guía de Diseño 24; CIDECT opcional."),
    ConnectionType("moment_hss_direct", "Viga soldada a columna HSS",
                   "Alas soldadas a la cara de la columna HSS y placa simple en el alma. La cara "
                   "es flexible: conexión parcialmente restringida. AISC 360-22 Capítulo K y Guía "
                   "de Diseño 24."),
    ConnectionType("moment_hss_through", "Viga a columna HSS con placas pasantes",
                   "Una placa atraviesa la columna HSS a la altura de cada ala, unida a la viga "
                   "con pernos o filetes. AISC 360-22 y Guía de Diseño 24."),
    ConnectionType("moment_hss_wt", "Viga a columna HSS con WT",
                   "Una WT en cada ala, soldada a las esquinas de la columna HSS y apernada a la "
                   "viga. AISC 360-22 y Guía de Diseño 24."),
    ConnectionType("moment_hss_internal", "Viga a columna HSS con diafragma interno",
                   "Alas soldadas a la cara de la columna HSS y una placa dentro del tubo a la "
                   "altura de cada una. Hay que cortar la columna para soldarla. AISC 360-22 "
                   "§J10.8 y Guía de Diseño 24."),
    ConnectionType("splice_beam", "Empalme de viga pernado",
                   "Dos tramos de viga unidos con cubreplacas de ala (exteriores y, si se "
                   "quiere, interiores) y de alma, todas pernadas. Cálculo analítico AISC "
                   "360-22 y Manual 16.ª ed., Partes 7 y 11."),
    ConnectionType("splice_column", "Empalme de columna pernado",
                   "Columna superior sobre la inferior con cubreplacas de ala pernadas, "
                   "rellenos para distinto peralte, extremos fresados y cubreplacas de alma "
                   "opcionales. Cálculo analítico AISC 360-22 y Manual 16.ª ed., Parte 14."),
    ConnectionType("splice_beam_cjp", "Empalme de viga soldado CJP",
                   "Dos tramos de viga a tope, alas y alma con soldadura de penetración "
                   "completa y agujeros de acceso. Cálculo analítico AISC 360-22 (§J1.6, "
                   "Tabla J2.5)."),
    ConnectionType("splice_beam_welded", "Empalme de viga con cubreplacas soldadas",
                   "Cubreplacas de ala soldadas con filete a los dos tramos y cubreplacas de "
                   "alma pernadas. Cálculo analítico AISC 360-22 (§J2, Tabla D3.1) y Manual "
                   "16.ª ed., Partes 7 y 8."),
    ConnectionType("splice_beam_end_plate", "Empalme de viga con placas de extremo",
                   "Una placa soldada al extremo de cada tramo y las dos pernadas entre sí, "
                   "al ras o extendidas (4E, 4ES, 8ES, multifila). Cálculo analítico AISC "
                   "360-22 y Guía de Diseño 16."),
    ConnectionType("splice_column_groove", "Empalme de columna soldado PJP o CJP",
                   "Columna superior soldada directamente a la inferior con soldaduras de "
                   "ranura de penetración parcial o completa, extremos fresados. Cálculo "
                   "analítico AISC 360-22 (§J1.4, Tablas J2.3 y J2.5)."),
    ConnectionType("splice_column_shop", "Empalme de columna soldado en taller y pernado",
                   "Cubreplacas de ala soldadas en taller a la columna inferior y pernadas en "
                   "obra a la superior, con rellenos. Cálculo analítico AISC 360-22 y Manual "
                   "16.ª ed., Parte 14."),
    ConnectionType("splice_column_butt", "Empalme de columna con placa de tope",
                   "Columnas de distinto peralte soldadas con filete a una placa de tope "
                   "entre ellas, con atiezadores opcionales sobre la menor. Cálculo "
                   "analítico AISC 360-22 (§J2, §J4, §J7) y Guía de Diseño 39, y CalculiX."),
    ConnectionType("splice_angle", "Empalme de angular pernado",
                   "Dos tramos de un ángulo sencillo unidos con cubreplacas en una o las dos "
                   "alas o con un ángulo de empalme interior, todo pernado. Cálculo "
                   "analítico AISC 360-22 (Capítulos D, H y J) y Manual 16.ª ed., Partes 7 "
                   "y 9."),
    ConnectionType("splice_double_angle", "Empalme de angular doble pernado",
                   "Cuerda o diagonal de dos ángulos espalda con espalda: cubreplacas por "
                   "angular, placa central a doble corte o ángulos de empalme interiores, "
                   "con rellenos. Cálculo analítico AISC 360-22 (Capítulos D, H y J) y "
                   "Manual 16.ª ed., Partes 7 y 9."),
    ConnectionType("splice_hss_round_flange", "Empalme de HSS redondo con bridas",
                   "Viga o columna de tubo redondo: una brida circular soldada a cada tubo "
                   "y pernada a la otra. Axial, cortes, torsión y momentos. AISC 360-22 y "
                   "Guía de Diseño 24 de AISC."),
    ConnectionType("splice_hss_flange_two_sides", "Empalme de HSS rectangular con bridas "
                   "en dos lados",
                   "Viga o columna de tubo rectangular o cuadrado: bridas soldadas a los "
                   "tubos con pernos en dos caras. AISC 360-22, Manual Parte 9 y Guía de "
                   "Diseño 24."),
    ConnectionType("splice_hss_flange_four_sides", "Empalme de HSS rectangular con bridas "
                   "en cuatro lados",
                   "Viga o columna de tubo rectangular o cuadrado: bridas soldadas a los "
                   "tubos con pernos en las cuatro caras. AISC 360-22, Manual Parte 9 y Guía "
                   "de Diseño 24."),
    ConnectionType("splice_hss_groove", "Empalme de HSS soldado directo",
                   "Tubos redondos o rectangulares soldados a tope con CJP o PJP, con "
                   "transición si cambia el espesor. AISC 360-22 Capítulo J."),
    ConnectionType("splice_hss_butt_plate", "Empalme de HSS con placa de tope",
                   "Columna de tubo con una placa entre los dos tramos, cada uno soldado a "
                   "ella; admite cambio de sección. AISC 360-22 y Guía de Diseño 24."),
    ConnectionType("splice_hss_through_plate", "Empalme de HSS con placa pasante",
                   "Placa ranurada en los dos tubos y soldada a sus paredes, simple o en "
                   "cruz. AISC 360-22 (Tabla D3.1) y Guía de Diseño 24."),
    ConnectionType("splice_hss_side_plates", "Empalme de HSS con cubreplacas laterales",
                   "Tubo rectangular o cuadrado con cubreplacas en dos o cuatro caras, "
                   "pernos pasantes o ciegos. AISC 360-22 Capítulo J."),
    ConnectionType("column_on_beam_bolted", "Columna sobre viga con placa apernada",
                   "Columna W o HSS soldada a una placa base apernada al ala superior de "
                   "una viga W. AISC 360-22 §J10, Manual Partes 7 y 9."),
    ConnectionType("column_on_beam_stiffened", "Columna sobre viga con atiezadores",
                   "Placa base apernada al ala con atiezadores de apoyo a los dos lados del "
                   "alma bajo la columna. AISC 360-22 §J10.8 y Guía de Diseño 13."),
    ConnectionType("column_on_beam_welded", "Columna soldada sobre viga",
                   "Columna W o HSS soldada directamente al ala superior de la viga, con "
                   "atiezadores opcionales. AISC 360-22 §J2 y §J10."),
    ConnectionType("column_on_beam_through", "Columna arriba y abajo de la viga",
                   "La viga pasa entre una columna superior y una inferior con placas "
                   "apernadas a las dos alas; pandeo del alma por compresión (§J10.5)."),
    ConnectionType("column_on_beam_hss", "Columna sobre viga HSS",
                   "Columna W o HSS soldada a la cara superior de una viga HSS rectangular, "
                   "directamente o con una placa soldada al tubo. AISC 360-22 Capítulo K."),
    ConnectionType("beam_on_column_bolted", "Viga continua sobre columna",
                   "Viga W que pasa sobre una columna W o HSS, apernada a la placa superior, "
                   "con riostra al ala inferior. AISC 360-22 Capítulo J y Apéndice 6, y Guía "
                   "de Diseño 24."),
    ConnectionType("beam_on_column_stiffened", "Viga sobre columna con atiezadores",
                   "Placa superior apernada y atiezadores en el alma de la viga, que sujetan "
                   "la cabeza de la columna y descargan el alma. AISC 360-22 §J10.8 y Guías "
                   "de Diseño 13 y 24."),
    ConnectionType("beam_on_column_welded", "Viga soldada sobre columna",
                   "Viga W soldada a la placa superior de la columna o directamente a la "
                   "columna, sin pernos. AISC 360-22 §J2 y §J10."),
    ConnectionType("beam_on_column_end", "Viga sobre columna extrema",
                   "La viga termina cerca del eje de la columna: apoyo de borde o voladizo "
                   "corto, con placa apernada y atiezadores opcionales. AISC 360-22 §J10."),
    ConnectionType("truss_support_hss", "Apoyo de armadura en columna HSS",
                   "Armadura soldada a una placa pernada a otra placa soldada a una columna "
                   "HSS, con atiezadores entre las filas de pernos; barras y perfiles "
                   "editables. AISC 360-22 (Capítulos J y K) y Manual 16.ª ed., Partes 7, "
                   "9 y 13, y modelo CalculiX."),
    ConnectionType("truss_support_w", "Apoyo de armadura en columna W",
                   "Armadura soldada a una placa pernada directamente al ala de una columna "
                   "W; barras y perfiles editables. AISC 360-22 (Capítulos J y K, §J10) y "
                   "Manual 16.ª ed., Partes 7, 9 y 13, y modelo CalculiX."),
    ConnectionType("bracing_plates", "Arriostres con placas simples",
                   "Uno o dos arriostres (HSS, L o 2L) con cartela en la unión viga-columna; "
                   "cartelas y viga con placas simples empernadas al ala de la columna. "
                   "Reparto de fuerzas uniformes. Cálculo analítico AISC 360-22, Manual 16.ª "
                   "ed. Parte 13 y Guía de Diseño 29, y modelo CalculiX."),
    ConnectionType("bracing_angles", "Arriostres con ángulos dobles",
                   "Uno o dos arriostres con cartela en la unión viga-columna; cartelas y viga "
                   "con ángulos dobles empernados al ala de la columna. Cálculo analítico AISC "
                   "360-22, Manual 16.ª ed. Parte 13 y Guía de Diseño 29, y modelo CalculiX."),
    ConnectionType("bracing_welded", "Arriostres con cartela soldada",
                   "Cartelas soldadas a la columna y a la viga, y viga con alas soldadas con "
                   "penetración completa (CJP), en una unión de momento. Cálculo analítico "
                   "AISC 360-22, Manual 16.ª ed. Partes 12 y 13 y Guía de Diseño 29, y modelo "
                   "CalculiX."),
    ConnectionType("bracing_web", "Arriostres al alma de la columna",
                   "Uno o dos arriostres con cartela y viga unidas al alma de la columna, con "
                   "placas simples, ángulos dobles o soldadura. Cálculo analítico AISC 360-22, "
                   "Manual 16.ª ed. Parte 13 y Guía de Diseño 29, y modelo CalculiX."),
    ConnectionType("bracing_hss", "Arriostres en columna HSS",
                   "Uno o dos arriostres con cartela soldada a la cara de una columna HSS "
                   "cuadrada o rectangular, y viga con placa simple. Pared del tubo por líneas de "
                   "fluencia. Cálculo analítico AISC 360-22, Manual 16.ª ed. Parte 13 y Guías de "
                   "Diseño 24 y 29, y modelo CalculiX."),
    ConnectionType("bracing_hss_through", "Arriostres con cartela pasante en columna HSS",
                   "La cartela y la placa de la viga atraviesan la columna HSS y se sueldan a "
                   "sus dos caras, que comparten la fuerza normal: para arriostres con más carga "
                   "o paredes más delgadas. Cálculo analítico AISC 360-22 y Guías de Diseño 24 y "
                   "29, y modelo CalculiX."),
    ConnectionType("chevron_inverted", "Arriostres en V invertida",
                   "Dos arriostres (HSS, L o 2L) que llegan desde abajo a una cartela en el ala "
                   "inferior de la viga, soldada o empernada con ángulos dobles. Efecto chevrón y "
                   "viga con la fuerza desequilibrada. Cálculo analítico AISC 360-22, Manual 16.ª "
                   "ed. Parte 13 y Guía de Diseño 29."),
    ConnectionType("chevron_v", "Arriostres en V",
                   "Dos arriostres que llegan desde arriba a una cartela en el ala superior de la "
                   "viga, soldada o empernada con ángulos dobles. Cálculo analítico AISC 360-22, "
                   "Manual 16.ª ed. Parte 13 y Guía de Diseño 29."),
    ConnectionType("chevron_x", "Arriostres en X de dos pisos",
                   "Cuatro arriostres en la misma viga, dos por encima y dos por debajo, con una "
                   "cartela en cada ala. Cálculo analítico AISC 360-22, Manual 16.ª ed. Parte 13 "
                   "y Guía de Diseño 29."),
    ConnectionType("embedded_wall", "Placa embebida en muro",
                   "Viga con placa simple, convencional o extendida, soldada a una placa embebida "
                   "con pernos de cabeza en un muro de concreto. Bordes, tolerancia de colocación "
                   "y refuerzo de anclaje. Cálculo analítico ACI 318-19 Capítulo 17 y AISC "
                   "360-22."),
    ConnectionType("embedded_column", "Placa embebida en columna",
                   "Viga con placa simple, convencional o extendida, soldada a una placa embebida "
                   "con pernos de cabeza en una columna rectangular de concreto. Cálculo analítico "
                   "ACI 318-19 Capítulo 17 y AISC 360-22."),
    ConnectionType("tube_joint_ty", "Nudo T o Y",
                   "Una diagonal o montante HSS soldado directamente a un cordón HSS continuo. "
                   "Tubos rectangulares o redondos, fuerza axial y momentos. Cálculo analítico "
                   "AISC 360-22 Capítulo K y Guía de Diseño 24."),
    ConnectionType("tube_joint_x", "Nudo X",
                   "Dos diagonales HSS soldadas en caras opuestas del cordón: la fuerza de una "
                   "pasa a la otra a través de él. Cálculo analítico AISC 360-22 Capítulo K y "
                   "Guía de Diseño 24."),
    ConnectionType("tube_joint_k_gap", "Nudo K o N con separación",
                   "Dos diagonales HSS en la misma cara del cordón, separadas entre sí. "
                   "Separación o excentricidad, límites de aplicación y reparto entre K, Y y X en "
                   "cada combinación. Cálculo analítico AISC 360-22 Capítulo K y Guía de Diseño "
                   "24."),
    ConnectionType("tube_joint_k_overlap", "Nudo K o N con traslape",
                   "Dos diagonales HSS en la misma cara del cordón, una soldada en parte sobre la "
                   "otra. Traslape de 25 a 100 % o excentricidad. Cálculo analítico AISC 360-22 "
                   "Capítulo K y Guía de Diseño 24."),
    ConnectionType("plate_joint_angles", "Nudo con cartela y cordón 2L",
                   "Una a tres barras (L, 2L o HSS, soldadas o empernadas) unidas con una cartela "
                   "a un cordón continuo de dos ángulos. Nudos K, N, KT y T. La cartela se "
                   "dimensiona sola o a mano. Cálculo analítico AISC 360-22, Manual 16.ª ed. y "
                   "Guía de Diseño 29, y modelo CalculiX."),
    ConnectionType("plate_joint_tee", "Nudo con cartela y cordón T",
                   "Una a tres barras (L, 2L o HSS, soldadas o empernadas) unidas con una cartela "
                   "soldada a tope con el alma de un cordón WT continuo. Nudos K, N, KT y T. "
                   "Cálculo analítico AISC 360-22, Manual 16.ª ed. y Guía de Diseño 29, y "
                   "modelo CalculiX."),
    ConnectionType("plate_joint_hss", "Nudo con cartela y cordón HSS",
                   "Una a tres barras (L, 2L o HSS, soldadas o empernadas) unidas con una cartela "
                   "soldada a la cara de un cordón HSS rectangular, o que lo atraviesa. Nudos K, "
                   "N, KT y T. Cálculo analítico AISC 360-22 y Guías de Diseño 24 y 29, y "
                   "modelo CalculiX."),
    ConnectionType("plate_joint_seat", "Apoyo de armadura sobre un asiento",
                   "Extremo de una armadura con cartela que se apoya sobre una columna, una viga "
                   "o concreto, por el cordón inferior o por el superior. Asiento fijo o "
                   "deslizante, con placa de apoyo y rigidizadores opcionales. Cálculo analítico "
                   "AISC 360-22, Manual 16.ª ed. y ACI 318-19."),
    ConnectionType("plate_joint_column", "Apoyo de armadura contra una columna",
                   "Extremo de una armadura cuya cartela se une al ala o al alma de una columna "
                   "W: soldada, con placa simple, con ángulos o con placa de extremo. Cálculo "
                   "analítico AISC 360-22 y Manual 16.ª ed."),
    ConnectionType("free_joint", "Nudo libre",
                   "Nudo armado por piezas: barras en cualquier dirección, y cortes, placas, "
                   "pernos y soldaduras en el orden que se elija. Modelo CalculiX del nudo "
                   "completo, con el pandeo de sus placas, y verificaciones de AISC 360-22 con "
                   "sus fuerzas. Puede empezar desde un tipo de esta lista."),
)
"""Connection types, in the order of the dialog."""


def type_title(key: str) -> str:
    return tr(next((t.title for t in TYPES if t.key == key), key))


def type_icon(key: str) -> QIcon:
    return QIcon(type_pixmap(key))


def type_pixmap(key: str) -> QPixmap:
    path = resources.files("openfemconex.gui") / "img" / "connections" / f"{key}.png"
    pixmap = QPixmap()
    pixmap.loadFromData(path.read_bytes())
    return pixmap


FAMILIES = (
    ("base_plate", "Placa base"),
    ("through_bolt", "Pernos pasantes"),
    ("shear_", "Corte simple"),
    ("moment_", "Momento"),
    ("splice_", "Empalmes"),
    ("truss_", "Apoyos de armadura"),
    ("column_on_beam_", "Columna sobre viga"),
    ("beam_on_column_", "Viga sobre columna"),
    ("bracing_", "Arriostres"),
    ("chevron_", "Arriostres"),
    ("embedded_", "Placa embebida en concreto"),
    ("tube_joint_", "Nudos de armadura"),
    ("plate_joint_", "Nudos de armadura"),
    ("free_joint", "Nudo libre"),
)
"""Families of the dialog, in order: key prefix and Spanish name. A new type goes to
the first family whose prefix starts its key, or to "Otras"."""

OTHER_FAMILY = "Otras"
FROM_CATALOGUE = "Nudo libre desde el catálogo"
MY_TEMPLATES = "Mis plantillas"
"""Last page of the dialog: the connections that the user saved, when there are any."""
COLUMNS = 3
"""Cards per row in a family page."""
CARD = QSize(250, 232)
"""Size of a card: picture and a name of up to two lines."""


def _wrap(text: str, metrics: QFontMetrics, width: int) -> str:
    """Breaks a name into lines no wider than ``width`` (a tool button does not wrap)."""
    lines: list[str] = []
    for word in text.split():
        if lines and metrics.horizontalAdvance(f"{lines[-1]} {word}") <= width:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return "\n".join(lines)


@cache
def rebuildable(key: str) -> bool:
    """Whether a new connection of this type can be written as a free joint."""
    from openfemconex import free_joint_catalog as catalogue

    if key == "free_joint":
        return False
    try:
        catalogue.rebuild(ProjectState.new_connection(key), display_units("SI_kN_m"))
    except catalogue.NotYet:
        return False
    return True


def type_family(key: str) -> str:
    """Spanish name of the family of a connection type."""
    return next((name for prefix, name in FAMILIES if key.startswith(prefix)), OTHER_FAMILY)


def families() -> list[tuple[str, list[ConnectionType]]]:
    """Families with at least one type, in dialog order, with their types."""
    names = [*dict.fromkeys(name for _, name in FAMILIES), OTHER_FAMILY]
    groups = {name: [t for t in TYPES if type_family(t.key) == name] for name in names}
    return [(name, types) for name, types in groups.items() if types]


class ConnectionPicker(QDialog):
    """Connection types grouped by family: a family list on the left and, on the
    right, the cards of the chosen family (picture and name) in a scroll area, so the
    dialog fits any screen however many types there are."""

    def __init__(self, parent=None, title: str = "Agregar conexión",
                 disabled: dict[str, str] | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr(title))
        self.selected = ""
        self.template: templates.Template | None = None
        """The chosen template; None when a type was chosen."""
        self._disabled = disabled = disabled or {}
        layout = QVBoxLayout(self)
        intro = QLabel(tr("Elija la familia a la izquierda y el tipo de conexión a la "
                          "derecha. Un proyecto puede tener varias conexiones; cada una "
                          "tiene sus datos, cargas y reporte."))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        body = QHBoxLayout()
        layout.addLayout(body, 1)
        self.family_list = QListWidget()
        self.family_list.setObjectName("families")
        self.family_list.setIconSize(QSize(48, 36))
        self.family_list.setSpacing(2)
        body.addWidget(self.family_list)
        self.pages = QStackedWidget()
        body.addWidget(self.pages, 1)
        self.group = QButtonGroup(self)
        self.buttons: dict[str, QToolButton] = {}
        self.family_of: dict[str, int] = {}
        for row, (name, types) in enumerate(families()):
            item = QListWidgetItem(type_icon(types[0].key),
                                   f"{tr(name, 'family')} ({len(types)})")
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.family_list.addItem(item)
            page = QWidget()
            grid = QGridLayout(page)
            grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            for i, t in enumerate(types):
                b = self._card(t, disabled.get(t.key, ""))
                grid.addWidget(b, i // COLUMNS, i % COLUMNS)
                self.family_of[t.key] = row
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QScrollArea.Shape.NoFrame)
            scroll.setWidget(page)
            self.pages.addWidget(scroll)
        self.sources: dict[str, ConnectionType] = {}
        self._add_sources()
        self.templates: dict[str, templates.Template] = {}
        self._add_templates()
        self.family_list.setFixedWidth(self.family_list.sizeHintForColumn(0) + 24)
        self.family_list.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.description = QLabel()
        self.description.setWordWrap(True)
        self.description.setMinimumHeight(48)
        layout.addWidget(self.description)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                               | QDialogButtonBox.StandardButton.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        self.ok = box.button(QDialogButtonBox.StandardButton.Ok)
        self.ok.setEnabled(False)
        layout.addWidget(box)
        first = next((k for k, b in self.buttons.items() if b.isEnabled()), "")
        self.family_list.setCurrentRow(self.family_of.get(first, 0))
        if first:
            self.buttons[first].setChecked(True)
            self._pick(first)
        self._fit_to_screen()

    def _add_sources(self) -> None:
        """The page of the types from which a free joint can start."""
        page = QWidget()
        grid = QGridLayout(page)
        grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        row = self.family_list.count()
        found = [t for t in TYPES if t.available and rebuildable(t.key)]
        for i, t in enumerate(found):
            key = FREE + t.key
            self.sources[key] = t
            card = self._card(ConnectionType(key, t.title, t.description),
                              self._disabled.get("free_joint", ""), kind=t)
            grid.addWidget(card, i // COLUMNS, i % COLUMNS)
            self.family_of[key] = row
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(page)
        self.pages.addWidget(scroll)
        item = QListWidgetItem(type_icon("free_joint"),
                               f"{tr(FROM_CATALOGUE, 'family')} ({len(found)})")
        item.setData(Qt.ItemDataRole.UserRole, FROM_CATALOGUE)
        self.family_list.addItem(item)

    def _add_templates(self) -> None:
        """The page of the templates of the user, after the types of the program."""
        found = templates.load_all(templates_dir())
        types = {t.key: t for t in TYPES}
        found = [t for t in found if t.kind in types]
        if not found:
            return
        page = QWidget()
        column = QVBoxLayout(page)
        grid = QGridLayout()
        grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        column.addLayout(grid, 1)
        row = self.family_list.count()
        for i, template in enumerate(found):
            kind = types[template.kind]
            key = f"template:{template.path.name}"
            self.templates[key] = template
            card = self._card(ConnectionType(key, "", ""), self._disabled.get(kind.key, ""),
                              template, kind)
            grid.addWidget(card, i // COLUMNS, i % COLUMNS)
            self.family_of[key] = row
        self.delete_button = QPushButton(tr("Eliminar plantilla"))
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self._delete_template)
        folder = QLabel(tr("Carpeta de las plantillas: {path}", path=templates_dir()))
        folder.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        folder.setWordWrap(True)
        foot = QHBoxLayout()
        foot.addWidget(folder, 1)
        foot.addWidget(self.delete_button)
        column.addLayout(foot)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(page)
        self.pages.addWidget(scroll)
        item = QListWidgetItem(type_icon(found[0].kind), f"{tr(MY_TEMPLATES)} ({len(found)})")
        item.setData(Qt.ItemDataRole.UserRole, MY_TEMPLATES)
        self.family_list.addItem(item)

    def _delete_template(self) -> None:
        template = self.template
        if template is None or template.path is None:
            return
        answer = QMessageBox.question(self, tr("Eliminar plantilla"), tr(
            "¿Eliminar la plantilla {name}? Los proyectos que la usaron no cambian.",
            name=template.name))
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            template.path.unlink(missing_ok=True)
        except OSError as exc:
            QMessageBox.warning(self, tr("Eliminar plantilla"), str(exc))
            return
        self.buttons.pop(self.selected).hide()
        del self.templates[self.selected]
        self.selected, self.template = "", None
        self.ok.setEnabled(False)
        self.delete_button.setEnabled(False)
        self.description.clear()
        last = self.family_list.count() - 1
        self.family_list.item(last).setText(f"{tr(MY_TEMPLATES)} ({len(self.templates)})")

    def _card(self, t: ConnectionType, why: str, template: templates.Template | None = None,
              kind: ConnectionType | None = None) -> QToolButton:
        """Card of a type, or of a template with the picture of its type."""
        kind = kind or t
        title = template.name if template else tr(t.title)
        b = QToolButton()
        b.setObjectName(f"type_{t.key}")
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        b.setIcon(type_icon(kind.key))
        b.setIconSize(QSize(216, 162))
        b.setText(_wrap(title, QFontMetrics(b.font()), CARD.width() - 24)
                  + ("" if t.available else "\n" + tr("(próximamente)")))
        b.setCheckable(True)
        b.setFixedSize(CARD)
        b.setEnabled(t.available and not why)
        b.setToolTip(tr(why) if why else tr(kind.description))
        b.setStyleSheet("QToolButton { border: 1px solid palette(mid); border-radius: 6px;"
                        " padding: 6px; } QToolButton:checked { border: 2px solid "
                        "palette(highlight); background: palette(alternate-base); }")
        b.clicked.connect(lambda _=False, k=t.key: self._pick(k))
        b.mouseDoubleClickEvent = lambda _e, k=t.key: (self._pick(k), self.accept())
        b.setProperty("key", t.key)
        self.group.addButton(b)
        self.buttons[t.key] = b
        return b

    def _fit_to_screen(self) -> None:
        """Room for two rows of three cards, but never larger than the screen."""
        want = QSize(self.family_list.width() + COLUMNS * (CARD.width() + 12) + 60,
                     2 * (CARD.height() + 12) + 220)
        screen = (self.parent().screen() if self.parent() is not None
                  else QGuiApplication.primaryScreen())
        if screen is not None:
            room = screen.availableGeometry().size() * 0.9
            want = want.boundedTo(room)
        self.resize(want)

    def show_family(self, name: str) -> None:
        """Show the page of a family by its Spanish name."""
        for row in range(self.family_list.count()):
            if self.family_list.item(row).data(Qt.ItemDataRole.UserRole) == name:
                self.family_list.setCurrentRow(row)

    def _pick(self, key: str) -> None:
        self.selected = key
        self.template = self.templates.get(key)
        self.ok.setEnabled(bool(key))
        if self.templates:
            self.delete_button.setEnabled(self.template is not None)
        if self.template is not None:
            self.description.setText(
                f"<b>{escape(self.template.name)}</b>. "
                + tr("Plantilla suya: {kind}, con los datos y las cargas que guardó.",
                     kind=type_title(self.template.kind)))
            return
        if key in self.sources:
            self.description.setText(f"<b>{tr(self.sources[key].title)}</b>. " + tr(
                "Empieza un nudo libre con las barras, placas, pernos, soldaduras y cargas de "
                "este tipo, para cambiar después lo que haga falta."))
            return
        t = next(t for t in TYPES if t.key == key)
        self.description.setText(f"<b>{tr(t.title)}</b>. {tr(t.description)}")
