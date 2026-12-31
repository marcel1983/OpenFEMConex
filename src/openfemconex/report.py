# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Verification report in HTML: FEM results, FEM-based checks and the DG1 analytical path."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from html import escape
from pathlib import Path

from openconex.core.checks import CheckResult
from openconex.i18n import tr
from openconex.report.builder import fmt
from openconex.report.html import latex_to_mathml
from openconex.units import Kind, UnitSystem

from openfemconex.checks import Edition
from openfemconex.i18n import language
from openfemconex.i18n import tr as _
from openfemconex.results import Results
from openfemconex.verdict import RULE, passes, source, summary_row, worst

__all__ = ["ComboReport", "TITLES", "blocks_to_html", "check_title", "closing_blocks",
           "render_report", "report_blocks", "write_report"]

TITLES = {
    "free_joint.fem_converged": "FEM: carga alcanzada por el modelo",
    "free_joint.fem_delivered": "FEM: la barra entregó toda su resistencia",
    "free_joint.strain": "Deformación plástica de la pieza",
    "free_joint.dent": "Hundimiento de la pared del tubo",
    "free_joint.wall_yield": "Fluencia de la pared del tubo, por fórmula",
    "free_joint.wall_punching": "Punzonamiento de la pared del tubo, por fórmula",
    "free_joint.prying": "Tracción de pernos con palanca en los ángulos",
    "free_joint.buckling": "Carga crítica elástica de pandeo",
    "free_joint.bolt_shear": "Cortante en el perno",
    "free_joint.bolt_tension": "Tracción en el perno",
    "free_joint.bolt_combined": "Tracción y cortante en el perno",
    "free_joint.bolt_slip": "Deformación del perno y su agujero",
    "free_joint.bearing": "Aplastamiento en el agujero",
    "free_joint.tearout": "Desgarre en el agujero",
    "free_joint.weld": "Resistencia de la soldadura",
    "free_joint.weld_stretch": "Deformación del filete",
    "free_joint.block_shear": "Bloque de cortante",
    "free_joint.net_tension": "Rotura de la sección neta en tracción",
    "free_joint.member_rupture": "Rotura de la barra en la sección neta de su alma",
    "free_joint.flange_rupture": "Rotura del ala de la viga en sus agujeros",
    "free_joint.net_shear": "Rotura de la sección neta en cortante",
    "free_joint.bolt_spacing": "Separación mínima entre pernos",
    "free_joint.bolt_edge": "Distancia mínima del perno al borde",
    "free_joint.weld_min_size": "Cateto mínimo del filete",
    "free_joint.weld_max_size": "Cateto máximo del filete",
    "free_joint.weld_throat": "Garganta mínima de la penetración parcial",
    "free_joint.weld_min_length": "Largo mínimo del filete",
    "free_joint.concrete_bearing": "Aplastamiento del concreto",
    "free_joint.base_shear": "Cortante que no llega al concreto",
    "free_joint.concrete_friction": "Cortante por fricción bajo la placa",
    "free_joint.anchor_steel_tension": "Acero del ancla en tracción",
    "free_joint.anchor_pullout": "Extracción del ancla",
    "free_joint.anchor_breakout_tension": "Arrancamiento del concreto en tracción",
    "free_joint.anchor_blowout": "Desprendimiento lateral del concreto",
    "free_joint.anchor_steel_shear": "Acero del ancla en cortante",
    "free_joint.anchor_breakout_shear": "Arrancamiento del concreto en cortante",
    "free_joint.anchor_pryout": "Desprendimiento por palanca (pryout)",
    "free_joint.anchor_interaction": "Interacción de tracción y cortante en las anclas",
    "free_joint.anchor_ductile": "El acero del ancla antes que el concreto",
    "free_joint.anchor_stretch": "Longitud del ancla que se estira",
    "free_joint.seismic_force": "Fuerza que entrega la barra al fluir",
    "free_joint.seismic_ductility": "Ductilidad de las paredes o alas",
    "free_joint.seismic_web_ductility": "Ductilidad del alma",
    "free_joint.seismic_slenderness": "Esbeltez del arriostre",
    "free_joint.seismic_net_area": "Área neta efectiva del arriostre",
    "free_joint.seismic_clearance": "Holgura para la rótula en la cartela",
    "free_joint.seismic_gusset_weld": "Soldadura de la cartela para su fluencia",
    "free_joint.seismic_strong_column": "Columna fuerte y viga débil",
    "free_joint.seismic_panel_zone": "Espesor de la zona de panel",
    "free_joint.seismic_location": "Posición del empalme",
    "free_joint.seismic_groove": "Garganta de las soldaduras de ranura",
    "free_joint.seismic_pjp": "Penetración parcial con el doble de la tracción",
    "free_joint.seismic_protected_zone": "Empalme fuera de la zona protegida",
    "free_joint.seismic_drift": "Momento en la deriva requerida",
    "free_joint.anchor_bending": "Tracción, cortante y flexión de la varilla",
    "free_joint.lug_bearing": "Aplastamiento del concreto contra la llave",
    "free_joint.lug_breakout": "Arrancamiento del concreto por la llave",
    "free_joint.lug_steel": "Acero de la llave de cortante",
    "free_joint.lug_weld": "Soldadura de la llave de cortante",
    "free_joint.lug_anchor": "Profundidad de las anclas junto a la llave",
    "free_joint.anchor_spacing": "Separación mínima entre anclas",
    "free_joint.anchor_concrete_edge": "Distancia mínima del ancla al borde del concreto",
    "free_joint.stud_diameter": "Diámetro máximo del perno de cabeza",
    "brace.member_yield":
        "Arriostre: fluencia en tracción del área bruta",
    "brace.member_rupture":
        "Arriostre: rotura en tracción del área neta efectiva",
    "brace.brace_weld":
        "Arriostre: soldaduras del HSS a la cartela",
    "brace.hss_wall_shear":
        "Arriostre: rotura por cortante de la pared del HSS junto a las soldaduras",
    "brace.gusset_shear_yield":
        "Cartela: fluencia por cortante junto a las soldaduras del arriostre",
    "brace.gusset_shear_rupture":
        "Cartela: rotura por cortante junto a las soldaduras del arriostre",
    "brace.weld_min_size":
        "Soldadura arriostre-cartela: tamaño mínimo",
    "brace.weld_max_size":
        "Soldadura arriostre-cartela: tamaño máximo",
    "brace.weld_min_length":
        "Soldadura arriostre-cartela: largo mínimo",
    "brace.bolts_angle":
        "Pernos del arriostre: cortante, aplastamiento y desgarramiento en los ángulos",
    "brace.bolts_gusset":
        "Pernos del arriostre: cortante, aplastamiento y desgarramiento en la cartela",
    "brace.angle_block_shear":
        "Arriostre: bloque de cortante de los ángulos",
    "brace.bolt_min_spacing":
        "Pernos del arriostre: separación mínima",
    "brace.bolt_max_spacing":
        "Pernos del arriostre: separación máxima",
    "brace.bolt_min_edge":
        "Pernos del arriostre: distancia mínima al extremo de la pieza",
    "brace.bolt_max_edge":
        "Pernos del arriostre: distancia máxima al borde",
    "brace.gusset_bolt_min_edge":
        "Pernos del arriostre: distancia mínima a los bordes de la cartela",
    "brace.whitmore_yield":
        "Cartela: fluencia en tracción de la sección de Whitmore",
    "brace.whitmore_rupture":
        "Cartela: rotura en tracción de la sección de Whitmore",
    "brace.whitmore_buckling":
        "Cartela: pandeo en compresión (Whitmore y longitud de Thornton)",
    "brace.gusset_block_shear":
        "Cartela: bloque de cortante",
    "brace.weld_plate":
        "Soldadura cartela-placa base (pico y 1.25 × promedio)",
    "brace.gusset_plate_edge":
        "Cartela: borde soldado a la placa base (N, V y M)",
    "brace.weld_plate_min_size":
        "Soldadura cartela-placa base: tamaño mínimo",
    "brace.weld_plate_min_length":
        "Soldadura cartela-placa base: largo mínimo",
    "brace.weld_column":
        "Soldadura cartela-columna (pico y 1.25 × promedio)",
    "brace.gusset_column_edge":
        "Cartela: borde soldado a la columna (N, V y M)",
    "brace.weld_column_min_size":
        "Soldadura cartela-columna: tamaño mínimo",
    "brace.weld_column_min_length":
        "Soldadura cartela-columna: largo mínimo",
    "brace.column_web_yielding":
        "Columna: fluencia local del alma bajo la cartela",
    "brace.column_web_crippling":
        "Columna: aplastamiento local del alma bajo la cartela",
    "brace.joint_inside":
        "Cartela: la unión del arriostre queda dentro de la cartela",
    "brace.clearance":
        "Holgura del arriostre a la placa base y a la columna",
    "brace.fem_plastic_strain": "Cartela: deformación plástica equivalente (FEM)",
    "brace.fem_weld_plate": "Soldadura cartela-placa base (FEM, punto más solicitado)",
    "brace.fem_weld_column": "Soldadura cartela-columna (FEM, punto más solicitado)",
    "brace.on_plate":
        "Cartela: el borde soldado queda dentro de la placa base",
    "brace.anchor_clearance":
        "Cartela: holgura a las arandelas de los anclajes",
    "brace.seismic_force":
        "Arriostre: fuerza de diseño por capacidad (AISC 341-22)",
    "brace.brace_anchor_clearance":
        "Espacio entre el arriostre y la tuerca de los anclajes",
    "brace.ductility":
        "Arriostre sísmico: relación ancho a espesor (tabla D1.1a)",
    "brace.web_ductility":
        "Arriostre W sísmico: relación altura a espesor del alma (tabla D1.1a)",
    "brace.slenderness":
        "Arriostre SCBF: esbeltez KL/r ≤ 200",
    "brace.net_area":
        "Arriostre SCBF: área neta efectiva no menor que el área bruta",
    "brace.reinforcement_grade":
        "Placas de refuerzo SCBF: F_y no menor que la del arriostre",
    "brace.reinforcement_weld_near":
        "Placas de refuerzo: filetes del lado de la cartela",
    "brace.reinforcement_weld_far":
        "Placas de refuerzo: filetes más allá de la sección reducida",
    "brace.reinforcement_base_metal_near":
        "Placas de refuerzo: metal base del lado de la cartela",
    "brace.reinforcement_base_metal_far":
        "Placas de refuerzo: metal base más allá de la sección reducida",
    "brace.reinforcement_weld_min_size":
        "Placas de refuerzo: tamaño mínimo del filete",
    "brace.reinforcement_weld_max_size":
        "Placas de refuerzo: tamaño máximo del filete",
    "brace.reinforcement_weld_min_length":
        "Placas de refuerzo: largo mínimo del filete",
    "brace.reinforcement_weld_vs_width":
        "Placas de refuerzo: filetes no más cortos que el ancho de la placa",
    "brace.reinforcement_fit":
        "Placas de refuerzo: asiento sobre la pared o el ala",
    "brace.reinforcement_on_brace":
        "Placas de refuerzo: la placa no pasa del extremo del arriostre",
    "brace.hinge_clearance":
        "Cartela SCBF: zona libre lineal 2t para la rotación",
    "brace.weld_plate_ductility":
        "Soldadura cartela-placa base SCBF: 0.6 RyFy tp/αs",
    "brace.weld_column_ductility":
        "Soldadura cartela-columna SCBF: 0.6 RyFy tp/αs",
    "fem.concrete_bearing": "Aplastamiento del concreto (bloque centrado en la resultante FEM)",
    "fem.plate_plastic_strain": "Deformación plástica equivalente de la placa",
    "fem.plate_bending_tension": "Flexión de la placa por tracción de anclajes",
    "fem.weld": "Soldadura columna-placa (punto más solicitado)",
    "fem.weld_cjp": "Soldadura CJP columna-placa: metal base de la pared (punto más solicitado)",
    "anchor.steel_tension": "Anclaje: resistencia del acero a tracción",
    "anchor.steel_shear": "Anclaje: resistencia del acero a cortante",
    "anchor.concrete_breakout_tension": "Concreto: arrancamiento del grupo en tracción",
    "anchor.pullout": "Anclaje: extracción (pullout)",
    "anchor.side_face_blowout": "Concreto: desprendimiento lateral del anclaje más cargado",
    "anchor.side_face_blowout_group": "Concreto: desprendimiento lateral del grupo junto al borde",
    "anchor.concrete_breakout_shear": "Concreto: arrancamiento del grupo en cortante",
    "anchor.pryout": "Concreto: desprendimiento por palanca del grupo (pryout)",
    "anchor.interaction": "Anclaje: interacción tracción y cortante",
    "base_plate.friction": "Cortante por fricción",
    "anchor.reinforcement": "Refuerzo de anclaje a tracción (barras y horquillas)",
    "anchor.reinforcement_development": "Refuerzo de anclaje: desarrollo sobre el cono",
    "anchor.hairpin_development_top": "Horquillas: desarrollo sobre el cono (doblez)",
    "anchor.hairpin_development_bottom": "Horquillas: desarrollo bajo el cono (patas)",
    "anchor.reinforcement_shear": "Refuerzo de anclaje a cortante (estribos superiores)",
    "pedestal.flexure_axial": "Pedestal: flexocompresión de la sección",
    "pedestal.min_reinforcement": "Pedestal: cuantía mínima longitudinal",
    "anchor.combined_bending": "Anclaje: tracción, cortante y flexión (arandela soldada)",
    "base_plate.lug_bearing": "Llave de cortante: aplastamiento del concreto",
    "fem.stiffener_plastic_strain": "Rigidizadores: deformación plástica equivalente",
    "fem.stiffener_weld": "Rigidizadores: soldadura (punto más solicitado)",
    "fem.stiffener_slenderness": "Rigidizadores: esbeltez del borde libre",
    "through_bolt.bearing_front_top":
        "Pernos pasantes: aplastamiento bajo la placa frontal, arriba",
    "through_bolt.bursting_front_top":
        "Pernos pasantes: hendimiento detrás de la placa frontal, arriba",
    "through_bolt.bearing_front_bottom":
        "Pernos pasantes: aplastamiento bajo la placa frontal, abajo",
    "through_bolt.bursting_front_bottom":
        "Pernos pasantes: hendimiento detrás de la placa frontal, abajo",
    "through_bolt.friction_front": "Pernos pasantes: cortante por fricción en la placa frontal",
    "through_bolt.grout_bearing_front":
        "Pernos pasantes: apoyo del perno en el grout, placa frontal",
    "through_bolt.bearing_back_top":
        "Pernos pasantes: aplastamiento bajo la placa del otro lado, arriba",
    "through_bolt.bursting_back_top":
        "Pernos pasantes: hendimiento detrás de la placa del otro lado, arriba",
    "through_bolt.bearing_back_bottom":
        "Pernos pasantes: aplastamiento bajo la placa del otro lado, abajo",
    "through_bolt.bursting_back_bottom":
        "Pernos pasantes: hendimiento detrás de la placa del otro lado, abajo",
    "through_bolt.friction_back":
        "Pernos pasantes: cortante por fricción en la placa del otro lado",
    "through_bolt.grout_bearing_back":
        "Pernos pasantes: apoyo del perno en el grout, placa del otro lado",
    "through_bolt.punching_top": "Pernos pasantes: punzonamiento de la zona de arriba",
    "through_bolt.stm_node_top": "Puntal y tensor: nodo de arriba",
    "through_bolt.punching_bottom": "Pernos pasantes: punzonamiento de la zona de abajo",
    "through_bolt.stm_node_bottom": "Puntal y tensor: nodo de abajo",
    "through_bolt.bolt_combined":
        "Pernos pasantes: tracción, cortante y flexión del perno con grout",
    "through_bolt.stm_angle": "Puntal y tensor: ángulo entre puntal y tensor",
    "through_bolt.stm_strut": "Puntal y tensor: puntal diagonal del concreto",
    "through_bolt.stm_tie": "Puntal y tensor: refuerzo vertical como tensor",
    "through_bolt.stm_tie_anchorage": "Puntal y tensor: desarrollo del tensor más allá del nodo",
    "through_bolt.member_flexure": "Muro o columna: flexocompresión junto a la conexión",
    "through_bolt.fem_bolt_tension": "FEM: tracción del perno más cargado (con efecto palanca)",
    "through_bolt.fem_plate_strain": "FEM: deformación plástica de la placa de extremo",
    "through_bolt.fem_bearing": "FEM: aplastamiento del concreto bajo la placa de extremo",
    "through_bolt.fem_friction": "FEM: cortante por fricción con la compresión del modelo",
    "through_bolt.fem_weld_flange": "FEM: soldadura de los patines a la placa de extremo",
    "through_bolt.fem_weld_web": "FEM: soldadura del alma a la placa de extremo",
    "through_bolt.fem_back_plate_strain": "FEM: deformación plástica de la placa posterior",
    "through_bolt.fem_back_bearing": "FEM: aplastamiento del concreto bajo la placa posterior",
    "end_plate.fem_bolt_tension":
        "FEM: perno más cargado, tracción con palanca y cortante (J3.7)",
    "end_plate.fem_plate_strain": "FEM: deformación plástica de la placa de extremo",
    "end_plate.fem_flange_strain": "FEM: deformación plástica del ala de la columna",
    "end_plate.fem_stiffener_strain": "FEM: deformación plástica de los rigidizadores",
    "detail.bolt_spacing": "Separación mínima entre pernos",
    "detail.bolt_edge_plate": "Distancia mínima de los pernos al borde de la placa",
    "detail.bolt_edge_column_flange":
        "Distancia mínima de los pernos al borde del ala de la columna",
    "detail.bolt_edge_back_plate": "Distancia mínima de los pernos al borde de la placa posterior",
    "detail.bolt_flange_clearance": "Holgura de los pernos a las alas de la viga",
    "detail.bolt_edge_plate_vertical":
        "Distancia mínima de los pernos al borde superior e inferior de la placa",
    "detail.bolt_edge_web_plate":
        "Distancia mínima de los pernos al borde de la placa del alma",
    "detail.bolt_edge_plate_end": "Distancia mínima de los pernos al extremo de la placa",
    "detail.bolt_edge_beam_web": "Distancia mínima de los pernos al extremo del alma de la viga",
    "detail.bolt_edge_cope": "Distancia mínima de los pernos al destaje superior",
    "detail.bolt_edge_cope_bottom": "Distancia mínima de los pernos al destaje inferior",
    "shear_tab.rows_max": "Placa convencional: 12 pernos como máximo (tabla 10-9)",
    "shear_tab.rows_min": "Placa convencional: 2 pernos como mínimo (tabla 10-9)",
    "shear_tab.a_max": "Placa convencional: distancia a ≤ 3½ in (tabla 10-9)",
    "shear_tab.spacing": "Placa convencional: separación de pernos de 3 in (tabla 10-9)",
    "shear_tab.fem_bolt": "FEM: deformación del perno más exigido",
    "shear_tab.fem_weld": "FEM: soldadura de la placa al apoyo",
    "shear_tab.fem_bolt_tension": "FEM: perno más traccionado (tracción y corte)",
    "shear_tab.fem_bolt_support": "FEM: deformación del perno al apoyo más exigido",
    "shear_tab.fem_plate_strain": "FEM: deformación plástica de la placa",
    "shear_tab.fem_beam_strain": "FEM: deformación plástica del alma de la viga",
    "shear_tab.fem_support_strain": "FEM: deformación plástica del apoyo",
    "embedded_plate.fem_plate_strain": "FEM: deformación plástica de la placa embebida",
    "embedded_plate.fem.bearing": "FEM: aplastamiento del concreto bajo la placa embebida",
    "shear_tab.fem_seat_strain": "FEM: deformación plástica del asiento",
    "shear_tab.fem_top_angle_strain": "FEM: deformación plástica del ángulo superior",
    "shear_tab.fem_top_angle_bolt": "FEM: deformación del perno del ángulo superior más exigido",
    "shear_tab.fem_top_angle_bolt_tension":
        "FEM: perno del ángulo superior más traccionado (tracción y corte)",
    "shear_tab.fem_beam_bolts": "FEM: perno más exigido que atraviesa un ala de la viga",
    "shear_tab.fem_converged": "FEM: carga alcanzada",
    "splice.fem_flange_bolt": "FEM: deformación del perno de ala más exigido",
    "splice.fem_web_bolt": "FEM: deformación del perno de alma más exigido",
    "splice.fem_plate_strain": "FEM: deformación plástica de las cubreplacas",
    "splice.fem_member_strain": "FEM: deformación plástica de los miembros",
    "splice.fem_converged": "FEM: carga alcanzada",
    "splice.fem_fillet_weld": "FEM: filete de las cubreplacas más exigido",
    "splice.fem_butt_weld": "FEM: filete más exigido de una columna a la placa de tope",
    "splice.fem_stiffener_strain": "FEM: deformación plástica de los atiezadores",
    "splice.fem_groove_weld": "FEM: soldadura de ranura del ala más traccionada",
    "truss.fem_bolt_tension": "FEM: perno más traccionado, con palanca y cortante (J3.7)",
    "truss.fem_bolt_shear": "FEM: cortante del perno más exigido",
    "truss.fem_stiffener_wall_weld": "FEM: soldadura del atiezador a la pared de la HSS",
    "truss.fem_stiffener_plate_weld": "FEM: soldadura del atiezador a la placa de columna",
    "truss.fem_column_strain": "FEM: deformación plástica de la pared de la HSS",
    "truss.fem_column_plate_strain": "FEM: deformación plástica de la placa de columna",
    "truss.fem_truss_plate_strain": "FEM: deformación plástica de la placa de armadura",
    "truss.fem_stiffener_strain": "FEM: deformación plástica de los atiezadores",
    "truss.fem_converged": "FEM: carga alcanzada",
    "angle_splice.fem_v_bolt": "FEM: perno más exigido del ala vertical",
    "angle_splice.fem_h_bolt": "FEM: perno más exigido del ala horizontal",
    "angle_splice.fem_element_strain": "FEM: deformación plástica de las placas o ángulos "
                                       "de empalme",
    "angle_splice.fem_member_strain": "FEM: deformación plástica de los ángulos",
    "angle_splice.fem_converged": "FEM: carga alcanzada",
    "base_plate.fem_converged": "FEM: carga alcanzada",
    "through_bolt.fem_converged": "FEM: carga alcanzada",
    "end_plate.fem_converged": "FEM: carga alcanzada",
    "hss_splice.fem_bolt_tension": "FEM: tracción del perno más exigido (con palanca)",
    "hss_splice.fem_bolt_shear": "FEM: cortante del perno más exigido",
    "hss_splice.fem_weld_a": "FEM: soldadura del tubo A a su placa",
    "hss_splice.fem_weld_b": "FEM: soldadura del tubo B a su placa",
    "hss_splice.fem_tube_strain": "FEM: deformación plástica de los tubos",
    "hss_splice.fem_plate_strain": "FEM: deformación plástica de las placas",
    "hss_splice.fem_stiffener_strain": "FEM: deformación plástica de los atiezadores",
    "hss_splice.fem_stiffener_weld_a": "FEM: soldadura de los atiezadores del tubo A a la placa",
    "hss_splice.fem_stiffener_weld_b": "FEM: soldadura de los atiezadores del tubo B a la placa",
    "hss_splice.fem_converged": "FEM: carga alcanzada",
    "column_on_beam.fem_bolt_tension": "FEM: tracción del perno más exigido (con palanca)",
    "column_on_beam.fem_bolt_shear": "FEM: cortante del perno más exigido",
    "column_on_beam.fem_column_weld": "FEM: soldadura de la columna",
    "column_on_beam.fem_plate_weld": "FEM: soldadura de la placa al tubo",
    "column_on_beam.fem_beam_strain": "FEM: deformación plástica de la viga",
    "column_on_beam.fem_column_strain": "FEM: deformación plástica de la columna",
    "column_on_beam.fem_plate_strain": "FEM: deformación plástica de las placas",
    "column_on_beam.fem_stiffener_strain": "FEM: deformación plástica de los atiezadores",
    "column_on_beam.fem_converged": "FEM: carga alcanzada",
    "beam_on_column.fem_bolt_tension": "FEM: tracción del perno más exigido (con palanca)",
    "beam_on_column.fem_bolt_shear": "FEM: cortante del perno más exigido",
    "beam_on_column.fem_column_weld": "FEM: soldadura de la columna",
    "beam_on_column.fem_plate_weld": "FEM: soldadura de la placa al ala de la viga",
    "beam_on_column.fem_beam_strain": "FEM: deformación plástica de la viga",
    "beam_on_column.fem_column_strain": "FEM: deformación plástica de la columna",
    "beam_on_column.fem_plate_strain": "FEM: deformación plástica de las placas",
    "beam_on_column.fem_stiffener_strain": "FEM: deformación plástica de los atiezadores",
    "beam_on_column.fem_joint_stiffness": "FEM: rigidez lateral de la sujeción",
    "beam_on_column.fem_converged": "FEM: carga alcanzada",
    "hss_joint.fem_convergence": "FEM: fracción de la carga alcanzada",
    "hss_joint.fem_indentation": "FEM: indentación de la cara del cordón",
    "hss_joint.fem_strain_chord": "FEM: deformación plástica del cordón",
    "hss_joint.fem_strain_branch": "FEM: deformación plástica de la diagonal",
    "hss_joint.fem_weld": "FEM: soldadura al cordón",
    "bracing.fem_brace_bolt": "FEM: perno más exigido del arriostre",
    "bracing.fem_brace_weld": "FEM: filetes del arriostre a la cartela o a su placa",
    "bracing.fem_web_part_gusset_bolt": "FEM: perno más exigido de la cartela a las piezas del "
                                        "alma",
    "bracing.fem_web_part_brace_bolt": "FEM: perno más exigido del alma del arriostre",
    "bracing.fem_claw_gusset_bolt": "FEM: perno más exigido de la cartela a los ángulos de las "
                                    "alas",
    "bracing.fem_claw_brace_bolt": "FEM: perno más exigido de las alas del arriostre",
    "bracing.fem_web_part_weld": "FEM: filetes de las piezas del alma al arriostre",
    "bracing.fem_claw_weld": "FEM: filetes de los ángulos a las alas del arriostre",
    "bracing.fem_web_part_strain": "FEM: deformación plástica de las piezas del alma",
    "bracing.fem_claw_strain": "FEM: deformación plástica de los ángulos de las alas",
    "bracing.fem_link_bolt": "FEM: perno más exigido de la placa o los ángulos",
    "bracing.fem_link_weld": "FEM: filetes de la placa a la columna",
    "bracing.fem_column_weld": "FEM: filetes de la cartela a la columna",
    "bracing.fem_column_back_weld": "FEM: filetes de la cartela pasante a la cara posterior",
    "bracing.fem_link_back_weld": "FEM: filetes de la placa pasante a la cara posterior",
    "bracing.fem_indentation": "FEM: desplazamiento de la pared del tubo (3 % de B)",
    "bracing.fem_plate_weld": "FEM: filetes de las placas de conexión a la columna",
    "bracing.fem_support_bolt": "FEM: cortante del perno más exigido de la columna",
    "bracing.fem_support_bolt_tension": "FEM: tracción (con palanca) y cortante del perno más "
                                        "exigido de la columna",
    "bracing.fem_beam_weld": "FEM: filetes de la cartela a la viga",
    "bracing.fem_beam_link_bolt": "FEM: perno más exigido de la cartela a los ángulos de la viga",
    "bracing.fem_beam_support_bolt": "FEM: cortante del perno más exigido del ala de la viga",
    "bracing.fem_beam_support_bolt_tension": "FEM: tracción (con palanca) y cortante del perno "
                                             "más exigido del ala de la viga",
    "bracing.fem_lap_strain": "FEM: deformación plástica de la placa del HSS",
    "bracing.fem_gusset_strain": "FEM: deformación plástica de la cartela",
    "bracing.fem_link_strain": "FEM: deformación plástica de la placa o los ángulos",
    "bracing.fem_stiffener_weld": "FEM: filetes del atiezador al alma de la viga",
    "bracing.fem_stiffener_flange_weld": "FEM: filetes del atiezador al ala de la viga",
    "bracing.fem_stiffener_strain": "FEM: deformación plástica de los atiezadores",
    "bracing.fem_brace_strain": "FEM: deformación plástica del arriostre",
    "bracing.fem_beam_strain": "FEM: deformación plástica de la viga",
    "bracing.fem_column_strain": "FEM: deformación plástica de la columna",
    "bracing.fem_rotation": "FEM: giro de la unión antes de una rotura",
    "bracing.fem_rotation_negative": "FEM: giro de la unión antes de una rotura, en el otro "
                                     "sentido",
    "bracing.fem_converged": "FEM: carga alcanzada (pandeo de la cartela o agotamiento)",
    "chord_splice.fem_web_bolts": "FEM: perno más exigido del tramo a la cartela",
    "chord_splice.fem_web_weld": "FEM: soldadura del tramo a la cartela",
    "chord_splice.fem_plate_bolts": "FEM: perno más exigido de la placa de las alas",
    "chord_splice.fem_plate_bolts_tension": "FEM: tracción y corte de los pernos de la placa",
    "chord_splice.fem_plate_weld": "FEM: filetes de la placa de las alas",
    "chord_splice.fem_chord_strain": "FEM: deformación plástica del cordón",
    "chord_splice.fem_gusset_strain": "FEM: deformación plástica de la cartela",
    "chord_splice.fem_plate_strain": "FEM: deformación plástica de la placa de las alas",
    "chord_splice.fem_converged": "FEM: carga alcanzada (pandeo de la cartela o agotamiento)",
    "truss_seat.fem_bolt": "FEM: perno más exigido del asiento a corte",
    "truss_seat.fem_bolt_tension": "FEM: tracción y corte de los pernos del asiento",
    "truss_seat.fem_anchor_tension": "FEM: anclajes a tracción",
    "truss_seat.fem_anchor_shear": "FEM: anclajes a corte",
    "truss_seat.fem_anchor_interaction": "FEM: anclajes a tracción y corte",
    "truss_seat.fem_concrete_bearing": "FEM: aplastamiento del concreto",
    "truss_seat.fem_plate_weld": "FEM: filetes de la placa de apoyo",
    "truss_seat.fem_stiffener_weld": "FEM: filetes de los rigidizadores del asiento",
    "truss_seat.fem_column_weld": "FEM: filete de la columna a su placa superior",
    "truss_seat.fem_plate_strain": "FEM: deformación plástica de la placa de apoyo",
    "truss_seat.fem_stiffener_strain": "FEM: deformación plástica de los rigidizadores",
    "truss_seat.fem_cap_strain": "FEM: deformación plástica de la placa superior de la columna",
    "truss_seat.fem_support_strain": "FEM: deformación plástica de la columna o viga de apoyo",
    "truss_column.fem_link_bolt": "FEM: perno más exigido de la cartela a la columna",
    "truss_column.fem_support_bolt": "FEM: perno más exigido en la columna a corte",
    "truss_column.fem_support_bolt_tension": "FEM: tracción y corte de los pernos en la columna",
    "truss_column.fem_column_weld": "FEM: filetes de la cartela a la columna",
    "truss_column.fem_plate_weld": "FEM: filetes de la cartela a la placa de extremo",
    "truss_column.fem_link_weld": "FEM: filetes de la placa a la columna",
    "truss_column.fem_link_strain":
        "FEM: deformación plástica de la placa o los ángulos de la columna",
    "truss_column.fem_column_strain": "FEM: deformación plástica de la columna",
    "truss_column.fem_gusset_strain": "FEM: deformación plástica de la cartela",
    "truss_column.fem_converged": "FEM: carga alcanzada (pandeo de la cartela o agotamiento)",
    "gusset_joint.fem_brace_bolt": "FEM: perno más exigido de la barra",
    "gusset_joint.fem_brace_weld": "FEM: filetes de la barra a la cartela o a su placa",
    "gusset_joint.fem_brace_strain": "FEM: deformación plástica de la barra",
    "gusset_joint.fem_lap_strain": "FEM: deformación plástica de la placa del HSS",
    "gusset_joint.fem_chord_bolt": "FEM: perno más exigido del cordón",
    "gusset_joint.fem_chord_weld": "FEM: soldadura de la cartela al cordón",
    "gusset_joint.fem_chord_indentation": "FEM: indentación de la cara del cordón",
    "gusset_joint.fem_chord_strain": "FEM: deformación plástica del cordón",
    "gusset_joint.fem_gusset_strain": "FEM: deformación plástica de la cartela",
    "gusset_joint.fem_converged": "FEM: carga alcanzada (pandeo de la cartela o agotamiento)",
    "hss_moment.fem_convergence": "FEM: carga alcanzada",
    "hss_moment.fem_indentation": "FEM: desplazamiento de la cara de la columna (3 % de B)",
    "hss_moment.fem_strain_column": "FEM: deformación plástica de la columna",
    "hss_moment.fem_strain_beam": "FEM: deformación plástica de la viga",
    "hss_moment.fem_strain_diaphragm": "FEM: deformación plástica de los diafragmas",
    "hss_moment.fem_strain_through_plate": "FEM: deformación plástica de las placas pasantes",
    "hss_moment.fem_strain_tee": "FEM: deformación plástica de las WT",
    "hss_moment.fem_strain_internal": "FEM: deformación plástica de los diafragmas internos",
    "hss_moment.fem_omf_restraint": "FEM: la conexión es totalmente restringida, K_s·L/EI ≥ 20",
    "hss_moment.fem_omf_pr": "FEM: resistencia de la conexión PR hasta 0.02 rad, al menos 0.5 M_p",
    "hss_moment.fem_strain_web_plate": "FEM: deformación plástica de la placa del alma",
    "hss_moment.fem_web_bolts": "FEM: perno más exigido del alma",
    "hss_moment.fem_flange_bolts": "FEM: perno más exigido de las alas",
    "hss_moment.fem_web_weld": "FEM: filetes de la placa del alma a la columna",
    "hss_moment.fem_column_weld": "FEM: soldadura de las placas o de las WT a la columna",
    "hss_moment.fem_plate_weld": "FEM: filetes de las placas a la viga",
    "hss_moment.fem_flange_weld": "FEM: filetes de las alas a la columna",
    "hss_splice.seismic_location": "AISC 341: ubicación del empalme de columna",
    "hss_splice.seismic_pjp_tension": "AISC 341: soldadura PJP en tracción al 200 %",
    "hss_splice.seismic_smf_cjp": "AISC 341: soldadura CJP en columnas de SMF",
    "hss_splice.seismic_side_bolts": "AISC 341: pernos pretensados en el sistema "
                                     "sismorresistente (cubreplacas laterales)",
    "splice.seismic_location": "AISC 341: ubicación del empalme de columna",
    "splice.seismic_pjp_tension": "AISC 341: soldadura PJP en tracción al 200 %",
    "splice.seismic_smf_cjp": "AISC 341: soldadura CJP en columnas de SMF",
    "splice.seismic_protected_zone": "AISC 341: empalme fuera de la zona protegida",
    "shear_tab.rotation_capacity": "Curva momento-giro: giro disponible contra el requerido",
    "shear_tab.simple_stiffness": "Curva momento-giro: rigidez de conexión simple "
                                  "(K_s·L/EI ≤ 2)",
    "shear_tab.max_thickness": "Placa convencional: espesor máximo de la placa o del alma "
                               "(tabla 10-9)",
    "shear_tab.beam_leh": "Placa convencional: alma de la viga al perno ≥ 2d (tabla 10-9)",
    "shear_tab.plate_fit_top": "La placa queda bajo el radio o el destaje superior de la viga",
    "shear_tab.plate_fit_bottom": "La placa queda sobre el radio o el destaje inferior de la viga",
    "shear_tab.fit_between_flanges": "La viga cabe entre las alas de la columna",
    "shear_tab.cope_depth": "Profundidad del destaje para librar el ala de la viga principal",
    "shear_tab.cope_length": "Largo del destaje para librar el ala de la viga principal",
    "shear_tab.angle_length_min": "Largo de los ángulos ≥ T/2 de la viga",
    "shear_tab.angle_thickness_max": "Espesor de los ángulos ≤ 5/8 in",
    "shear_tab.angle_thickness_min": "Espesor mínimo del ángulo para sus pernos",
    "shear_tab.support_gage_fit": "Ángulo doble: pernos del apoyo dentro del ala de la columna",
    "detail.bolt_spacing_support": "Separación mínima entre los pernos del apoyo",
    "detail.bolt_edge_support_end": "Distancia mínima de los pernos al borde del ala en el apoyo",
    "shear_tab.plate_length_min": "Placa de extremo: largo de la placa ≥ T/2 de la viga",
    "shear_tab.plate_thickness_max": "Placa de extremo: espesor ≤ 3/8 in",
    "shear_tab.plate_thickness_min": "Placa de extremo: espesor ≥ 1/4 in",
    "shear_tab.gage_max": "Placa de extremo: gramil ≤ 5½ in",
    "shear_tab.gage_min": "Placa de extremo: gramil ≥ 3½ in",
    "shear_tab.plate_width_fit": "Placa de extremo: la placa cabe en el apoyo",
    "shear_tab.seat_width_fit": "El asiento cabe en el apoyo",
    "detail.bolt_edge_seat_bottom":
        "Distancia mínima de los pernos al borde inferior del ala vertical del asiento",
    "detail.bolt_edge_seat_end": "Distancia mínima de los pernos a los extremos del ángulo de "
                                 "asiento",
    "detail.bolt_edge_stiffener_top":
        "Distancia mínima de los pernos al extremo superior de los ángulos rigidizadores",
    "detail.bolt_edge_stiffener_bottom":
        "Distancia mínima de los pernos al extremo inferior de los ángulos rigidizadores",
    "detail.bolt_edge_stiffener_edge":
        "Distancia mínima de los pernos al borde del ala vertical de los ángulos rigidizadores",
    "detail.anchor_spacing": "Separación mínima entre anclajes",
    "detail.anchor_plate_edge": "Distancia mínima de los anclajes al borde de la placa",
    "end_plate.column_flange_end": "Flexión del ala de la columna en su extremo (borde libre)",
    "moment.fem_web_bolt": "FEM: perno más exigido de la placa del alma",
    "moment.fem_web_plate_weld": "FEM: soldadura de la placa del alma a la columna",
    "moment.fem_beam_strain": "FEM: deformación plástica de la viga",
    "moment.fem_web_plate_strain": "FEM: deformación plástica de la placa del alma",
    "moment.fem_flange_bolt": "FEM: perno de ala más exigido",
    "moment.fem_seismic_drift": "FEM: momento en la cara a la deriva de AISC 341 (0.80 M_p)",
    "moment.fem_flange_plate_column_weld": "FEM: soldadura de las placas de ala a la columna",
    "moment.fem_flange_plate_beam_weld": "FEM: soldadura de las placas de ala a la viga",
    "moment.fem_flange_plate_strain": "FEM: deformación plástica de las placas de ala",
    "end_plate.fem_column_web_strain": "FEM: deformación plástica del alma de la columna",
    "end_plate.fem_continuity_strain": "FEM: deformación plástica de las placas de continuidad",
    "end_plate.fem_doubler_strain": "FEM: deformación plástica de la placa doble",
    "end_plate.fem_weld_flange": "FEM: soldadura de las alas de la viga a la placa",
    "end_plate.fem_weld_web": "FEM: soldadura del alma de la viga a la placa",
}


_BRACING_PARTS = {"bracing.upper": "Arriostre superior", "bracing.lower": "Arriostre inferior",
                  "bracing.upper.column": "Cartela superior a la columna",
                  "bracing.lower.column": "Cartela inferior a la columna",
                  "bracing.upper.beam": "Cartela superior a la viga",
                  "bracing.lower.beam": "Cartela inferior a la viga",
                  "bracing.beam_column": "Viga a la columna",
                  "bracing.upper.right": "Arriostre superior derecho",
                  "bracing.upper.left": "Arriostre superior izquierdo",
                  "bracing.lower.right": "Arriostre inferior derecho",
                  "bracing.lower.left": "Arriostre inferior izquierdo"}
_GUSSETS = {"upper": "Cartela superior", "lower": "Cartela inferior"}
_ON_GUSSET = ("beam_", "gusset_beam_", "gusset_middle", "gusset_free_edge", "stiffener_",
              "angles_on_gusset", "clearance_braces", "fem_beam_", "fem_gusset_",
              "fem_stiffener_")
"""Checks of ``bracing.<upper, lower>`` on the gusset and its joint to the beam, not on a brace."""


_GUSSET_JOINT_PARTS = {
    "left": "diagonal izquierda", "middle": "montante", "right": "diagonal derecha",
    "left_right": "entre las dos diagonales",
    "left_middle": "entre la diagonal izquierda y el montante",
    "middle_right": "entre el montante y la diagonal derecha",
    "lower": "diagonal inferior", "chord": "cordón", "upper": "diagonal superior",
    "lower_chord": "entre la diagonal inferior y el cordón",
    "chord_upper": "entre el cordón y la diagonal superior",
    "lower_upper": "entre la diagonal inferior y la superior",
    "chord_left": "a la izquierda", "chord_right": "a la derecha"}
"""Member, pair of members or side of the chord in the id of a check of ``gusset_joint``."""


def _hss_joint_part(key: str) -> str:
    """Part of an HSS truss joint named at the end of a check id: a side of the chord, a
    branch (``1``), one that acts as K, Y or X (``k1``) or both (``y12``)."""
    if key in ("left", "right"):
        return _("a la izquierda") if key == "left" else _("a la derecha")
    mode = key[0].upper() if key[0] in "kxy" else ""
    digits = key[1:] if mode else key
    text = _("diagonales 1 y 2") if digits == "12" else _("diagonal {n}", n=digits)
    return text + (_(" como {mode}", mode=mode) if mode else "")


def check_title(result: CheckResult) -> str:
    if result.id in TITLES:
        return _(TITLES[result.id])
    lower = result.id.replace("column_on_beam.lower.", "column_on_beam.", 1)
    if result.id.startswith("column_on_beam.lower.") and lower in TITLES:
        return _("Columna inferior") + " — " + _(TITLES[lower])
    parts = result.id.split(".", 2)
    if parts[0] == "free_joint" and len(parts) == 3:
        from openfemconex.free_joint_project import piece_label

        # "free_joint.bearing.pernos|viga.web": the check, then the group and the piece
        return _(TITLES[f"free_joint.{parts[1]}"]) + " · " + " · ".join(
            piece_label(w) for w in parts[2].split("|"))
    if parts[0] == "brace" and len(parts) == 3 and f"brace.{parts[2]}" in TITLES:
        # one brace per face: "brace.+x.whitmore_yield"
        title = _(TITLES[f"brace.{parts[2]}"])
        for prefix in ("Arriostre: ", "Brace: "):
            if title.startswith(prefix):
                title = title[len(prefix)].upper() + title[len(prefix) + 1:]
        return _("Arriostre {face}", face=parts[1]) + " — " + title
    if parts[0] == "brace" and len(parts) == 3:
        # the rest are those of the engine, as at a beam-column joint
        text_id = f"check.bracing.{parts[2]}"
        own = TITLES.get(f"bracing.{parts[2]}")
        title = _(own) if own else tr(text_id, language())
        if title != text_id:
            return _("Arriostre {face}", face=parts[1]) + " — " + title
    own = TITLES.get(result.text_id.removeprefix("check."))
    title = _(own) if own else tr(result.text_id, language())
    if title == result.text_id:
        title = tr(result.text_id, "es")
    if title == result.text_id:
        return result.id
    if result.id.startswith("embedded_plate.fem."):
        return "FEM: " + title[0].lower() + title[1:]
    names = result.id.split(".")
    part = _BRACING_PARTS.get(".".join(names[:3])) or _BRACING_PARTS.get(".".join(names[:2]))
    if part and len(names) == 3 and names[1] in _GUSSETS and names[2].startswith(_ON_GUSSET):
        part = _GUSSETS[names[1]]
    if part:
        # braces: each check names its brace, its gusset or the end of the beam
        return _(part) + " — " + title
    if names[0] == "hss_joint" and len(names) == 3:
        return title + " · " + _hss_joint_part(names[2])
    if names[0] in ("gusset_joint", "chord_splice") and len(names) == 3:
        return title + " · " + _(_GUSSET_JOINT_PARTS.get(names[1], names[1]))
    if result.id.startswith("column_on_beam.lower."):
        # A-4: the same check on the column below the beam
        return _("Columna inferior") + " — " + title
    return title


@dataclass
class ComboReport:
    results: Results
    method: str
    fem_checks: list[CheckResult]
    analytical: list[CheckResult] = field(default_factory=list)
    reference: dict[str, float] = field(default_factory=dict)
    """DG1 stress-block reference: T, Y, fp (internal units)."""
    advice: dict[str, list[str]] = field(default_factory=dict)
    """Recommendations for the checks that do not pass, by check id."""
    braces: list[CheckResult] = field(default_factory=list)
    """Checks of the braces and their gussets (:mod:`openfemconex.brace`)."""
    brace_runs: list = field(default_factory=list)
    """CalculiX models of the W-shape braces (:class:`openfemconex.brace_w_fem.BraceRun`);
    their checks are in ``fem_checks``."""

    @property
    def decisive(self) -> list[CheckResult]:
        """The checks that decide whether the connection passes: FEM, the analytic DG1
        path and the braces, together (:mod:`openfemconex.verdict`)."""
        return self.fem_checks + self.analytical + self.braces

    @property
    def analytic(self) -> list[CheckResult]:
        """The checks that do not use the FEM demands: DG1 path and braces."""
        return self.analytical + self.braces

    @property
    def ok(self) -> bool:
        return passes(self.decisive)

    @property
    def worst(self) -> CheckResult | None:
        return worst(self.decisive)

    @property
    def governs(self) -> str:
        """``FEM`` or ``analítico``: the method of the governing check."""
        return source(self.worst, self.fem_checks)


_CSS = """
body{font-family:system-ui,sans-serif;max-width:1000px;margin:2em auto;padding:0 1em;color:#222}
h1{font-size:1.5em}h2{font-size:1.2em;margin-top:2em;border-bottom:2px solid #ccc}
h3{font-size:1.05em;margin-top:1.5em}
table{border-collapse:collapse;width:100%;margin:.6em 0;font-size:.92em}
th,td{border:1px solid #ccc;padding:.3em .5em;text-align:left;vertical-align:top}
th{background:#f0f0f0}td.n{text-align:right;font-variant-numeric:tabular-nums}
.ok{color:#17692b;font-weight:600}.ng{color:#b00020;font-weight:600}.na{color:#777}
table.figs td{border:none;text-align:center;padding:.4em}
table.ficha{width:auto;min-width:60%}table.ficha th{width:12em}
table.figs img{max-width:100%;height:auto;border:1px solid #ddd}
details{margin:.3em 0 .8em}summary{cursor:pointer}small,.note{color:#555;font-size:.88em}
"""


# ---------------------------------------------------------------------------- blocks
# The report is built once as a list of format-neutral blocks, then written as HTML
# (browser, PDF) or as an editable Word document.
#   ("h1" | "h2" | "h3", text)
#   ("p", text, style)                  style: "", "note", "ok", "ng"
#   ("verdict", ok, text)
#   ("ficha", [(label, value)])         identification card at the top
#   ("table", headers, rows, numeric)   a cell is a text or (status, text)
#   ("figs", heading, [(caption, file)], wide)   wide: one figure per row
#   ("advice", intro, [(title, [items])])
#   ("traces", [(title, ratio, [(symbol, expression, value, clause)])])
#   ("notes", heading, [items])
#   ("image", path)
Block = tuple


def _status_cell(result: CheckResult) -> tuple[str, str]:
    kind = {"ok": "ok", "ng": "ng"}.get(result.status.value, "na")
    text = {"ok": _("Cumple"), "ng": _("No cumple")}.get(result.status.value, _("No rige"))
    return kind, text


def _checks_block(checks: list[CheckResult], units: UnitSystem) -> Block:
    rows = [[check_title(r), fmt(r.demand, r.kind, units), fmt(r.capacity, r.kind, units),
             "—" if not r.applicable else
             f"{r.ratio:.2f}" + (_(" (límite {limit})", limit=f"{r.ratio_limit:g}")
                                 if r.ratio_limit != 1 else ""),
             _status_cell(r), clause_text(r.clause)] for r in checks]
    return ("table", [_(h, "column") for h in ("Verificación", "Demanda", "Capacidad", "Ratio",
                                                "Estado", "Referencia")], rows, {1, 2, 3})


def closing_blocks(ok: bool, rows: list[list], advice: list[tuple[str, list[str]]],
                   installation: list[str], installation_title: str, limits: list[str],
                   advice_intro: str = "") -> list[Block]:
    """The end of every connection report, in the same order for all types: summary of
    results by combination, recommendations, installation requirements that make the
    assumptions of the analysis valid, and scope and limitations.

    ``rows`` are [combination, FEM solved (Sí/No), governing FEM check, governing
    analytical check, method that governs, status] (:func:`openfemconex.verdict.
    summary_row`); a row of five cells has no method column and gets a dash there.
    ``advice`` is (failing check, [changes]).
    """
    rows = [[*r[:4], "—", r[4]] if len(r) == 5 else r for r in rows]
    out: list[Block] = [
        ("h2", _("Resumen de resultados")),
        ("verdict", ok, ""),
        ("p", _(RULE), "note"),
        ("table", [_(h, "column") for h in ("Combinación", "FEM", "Rige (FEM)",
                                             "Rige (analítico)", "Gobierna", "Estado")],
         rows, set()),
    ]
    if advice:
        out += [("h3", _("Recomendaciones")),
                ("advice", advice_intro or _("Cambios sugeridos para las verificaciones que "
                                             "no cumplen (un cambio a la vez; los valores son "
                                             "estimaciones: vuelva a resolver después):"),
                 advice)]
    else:
        out.append(("p", _("Todas las verificaciones cumplen: no hay recomendaciones de "
                           "cambio."), ""))
    if installation:
        out.append(("notes", installation_title, installation))
    out.append(("notes", _("Alcance y limitaciones"), limits))
    return out


def governing(checks: list[CheckResult]) -> str:
    """'title (ratio)' of the governing applicable check, or a dash."""
    top = worst(checks)
    return f"{check_title(top)} ({top.ratio:.2f})" if top else "—"


def _base_plate_advice(combos: list[ComboReport]) -> list[tuple[str, list[str]]]:
    """Recommendations of every combination, the worst first, one entry per check."""
    items = []
    from openfemconex.brace import brace_advice

    for c in combos:
        for r in c.fem_checks + c.analytical:
            if r.id in c.advice and r.status.value == "ng":
                items.append((r.ratio / (r.ratio_limit or 1.0), r, c.advice[r.id]))
        for rid, adv in brace_advice(c.braces).items():
            r = next(x for x in c.braces if x.id == rid)
            items.append((r.ratio / (r.ratio_limit or 1.0), r, [_(a) for a in adv]))
    out, seen = [], set()
    for _ratio, r, adv in sorted(items, key=lambda t: t[0], reverse=True):
        if r.id in seen:
            continue
        seen.add(r.id)
        out.append((f"{check_title(r)} ({r.combo}, ratio {r.ratio:.2f})", adv))
    return out


def _traces_block(checks: list[CheckResult], units: UnitSystem) -> Block:
    return ("traces", [(check_title(r), r.ratio,
                        [(s.symbol, s.expression, fmt(s.value, s.kind, units), s.clause)
                         for s in r.steps]) for r in checks])


def _fem_summary_blocks(c: ComboReport, units: UnitSystem) -> list[Block]:
    r = c.results
    F, S, L = Kind.FORCE, Kind.STRESS, Kind.LENGTH
    rows = [
        [_("Tracción total en anclajes"), fmt(r.anchor_tension_total, F, units),
         fmt(c.reference["T"], F, units) if "T" in c.reference else "—"],
        [_("Compresión sobre el concreto"), fmt(r.bearing_force, F, units),
         fmt(c.reference["T"] + r.applied["P"], F, units) if "T" in c.reference else "—"],
        [_("Longitud de apoyo"), fmt(r.bearing_length_x, L, units),
         fmt(c.reference["Y"], L, units) if "Y" in c.reference else "—"],
        [_("Presión de contacto media"), fmt(r.bearing_pressure_mean, S, units),
         fmt(c.reference["fp"], S, units) if "fp" in c.reference else "—"],
        [_("Presión de contacto máxima (concreto elástico)"),
         fmt(r.bearing_pressure_max, S, units), "—"],
        [_("von Mises máximo en la placa"), fmt(r.plate_von_mises_max, S, units), "—"],
        [_("Deformación plástica en la placa (media por elemento / pico nodal)"),
         f"{100 * r.plate_peeq_element:.2f} % / {100 * r.plate_peeq_max:.2f} %", "—"],
        [_("Cortante transferido por fricción"),
         fmt((r.friction[0] ** 2 + r.friction[1] ** 2) ** 0.5, F, units), "—"],
        [_("Error de equilibrio vertical / de momento"),
         f"{100 * r.equilibrium_error:.2f} % / {100 * r.moment_error:.2f} %", "—"],
    ]
    anchors = [[str(i), fmt(a.x, L, units), fmt(a.y, L, units), fmt(a.tension, F, units),
                fmt(a.Vx, F, units), fmt(a.Vy, F, units),
                fmt((a.Vx**2 + a.Vy**2) ** 0.5, F, units), fmt(a.uplift, Kind.THICKNESS, units, 3)]
               for i, a in enumerate(r.anchors, start=1)]
    return [("table", [_("Resultado"), "FEM", _("DG1 (bloque rectangular)")], rows, {1, 2}),
            ("h3", _("Fuerzas en anclajes (FEM)")),
            ("table", [_("N.º"), "x", "y", _("Axial"), _("Cortante Vx"), _("Cortante Vy"),
                       _("Cortante total"), _("Levantamiento")], anchors, set(range(1, 8)))]


NOTES = [
    "Las demandas de anclajes, apoyo, placa y soldadura salen del modelo FEM; las "
    "capacidades, de las fórmulas de la norma indicada en cada fila.",
    "El aplastamiento reparte la compresión del FEM en el mayor bloque rectangular centrado en "
    "su resultante, como el bloque de esfuerzos de la guía. La presión media y el pico del "
    "modelo se informan aparte: el concreto del modelo es elástico y no redistribuye. Si la "
    "resultante cae en la última fila de elementos (placa inclinada sobre su borde, como con "
    "levantamiento y el par de una llave), el bloque parte del borde y debe caber en la "
    "longitud de contacto del FEM.",
    "La deformación plástica de la placa usa la media por elemento y un límite de referencia "
    "configurable (5 %); AISC no fija ese límite.",
    "La soldadura se revisa a tracción y cortante en el punto más solicitado; la compresión se "
    "supone transmitida por contacto. Si el proyecto no da el tamaño del filete se usa el "
    "mínimo de la Tabla J2.4.",
    "Las verificaciones del concreto (ACI) son de resistencia última y solo se evalúan en "
    "combinaciones LRFD.",
    "Herramienta de apoyo: la responsabilidad del diseño es del profesional que lo firma.",
]


def report_blocks(title: str, edition: Edition, units: UnitSystem, combos: list[ComboReport],
                  inputs: list[tuple[str, str]], today: dt.date | None = None,
                  image: str | None = None, traces: bool = True,
                  figures: dict[str, list[tuple[str, str]]] | None = None,
                  ficha: list[tuple[str, str]] | None = None,
                  installation: list[str] | None = None, curves: list | None = None,
                  unsolved: list[tuple[str, list[CheckResult]]] | None = None) -> list[Block]:
    """The whole report as blocks: data, FEM results and checks of each combination,
    the analytical path, then :func:`closing_blocks` (summary, recommendations,
    installation requirements, limitations). ``unsolved``: the combinations without a
    CalculiX model and their analytic checks."""
    today = today or dt.date.today()
    unsolved = unsolved or []
    every = [r for c in combos for r in c.decisive] + [r for _n, own in unsolved for r in own]
    ok = passes(every)
    top = worst(every)
    codes = f"{edition.aisc}, {edition.aci}, {edition.guide}"
    figures = figures or {}
    out: list[Block] = [("h1", title)]
    if ficha:
        out.append(("ficha", ficha))
    out += [
        ("p", _("Verificación de placa base por elementos finitos (CalculiX). Normas: "
                "{codes}. Fecha: {date}.", codes=codes, date=today.isoformat()), ""),
        ("verdict", ok, (". " + _("Gobierna: {check} ({combo}), ratio {ratio}.",
                                 check=check_title(top), combo=top.combo,
                                 ratio=f"{top.ratio:.2f}")) if top else "."),
        ("h2", _("Datos")),
        ("table", [_("Dato"), _("Valor")], [[k, v] for k, v in inputs], set()),
        ("figs", _("Geometría y malla"), [(c, f) for c, f in figures.get("", []) if f]),
    ]
    if unsolved:
        out.insert(-1, ("p", _(
            "CalculiX resolvió {n} de {total} combinaciones: {names}. Las demás están en el "
            "resumen con sus verificaciones analíticas, cuando la edición de la guía las "
            "tiene.", n=len(combos), total=len(combos) + len(unsolved),
            names=", ".join(c.results.load for c in combos)), "note"))
    drawings = [(c, f) for c, f in figures.get("planos", []) if f]
    if drawings:
        out.append(("figs", _("Planta y elevación acotadas"), drawings, True))
    if image:
        out.append(("image", image))
    for c in combos:
        r = c.results
        a = r.applied
        loads = (f"P = {fmt(a['P'], Kind.FORCE, units)}, My = {fmt(a['My'], Kind.MOMENT, units)}, "
                 f"Mx = {fmt(a['Mx'], Kind.MOMENT, units)}, "
                 f"Vx = {fmt(a['Vx'], Kind.FORCE, units)}, "
                 f"Vy = {fmt(a['Vy'], Kind.FORCE, units)}.")
        if r.applied_column:
            # an inclined column: the forces as given and their projection on the plate
            k = r.applied_column
            loads = (_("En los ejes de la columna inclinada: P = {P}, My = {My}, Mx = {Mx}, "
                       "Vx = {Vx}, Vy = {Vy}.", P=fmt(k["P"], Kind.FORCE, units),
                       My=fmt(k["My"], Kind.MOMENT, units), Mx=fmt(k["Mx"], Kind.MOMENT, units),
                       Vx=fmt(k["Vx"], Kind.FORCE, units), Vy=fmt(k["Vy"], Kind.FORCE, units))
                     + " " + _("Proyectadas a los ejes de la placa: ") + loads[:-1]
                     + f", Mz = {fmt(a.get('Mz', 0.0), Kind.MOMENT, units)}.")
        out += [("h2", _("Combinación {name} ({method})", name=r.load, method=c.method)),
                ("p", loads, "")]
        if not r.converged:
            out.append(("p", _("El análisis no convergió: llegó al {pct} % de momentos y "
                               "cortantes.", pct=f"{100 * r.load_fraction:.0f}"), "ng"))
        out += [("p", _("Aviso: {msg}", msg=w), "ng") for w in r.warnings]
        out += [("h3", _("Resultados del modelo FEM")), *_fem_summary_blocks(c, units),
                ("figs", _("Gráficos de resultados"),
                 [(cap, f) for cap, f in figures.get(r.load, []) if f])]
        if c.brace_runs:
            from openfemconex.brace_w_fem import run_blocks

            out += run_blocks(c.brace_runs, units, figures)
        out += [
                ("h3", _("Verificaciones con demandas del FEM")),
                _checks_block(c.fem_checks, units)]
        if traces:
            out.append(_traces_block(c.fem_checks, units))
        if c.analytical:
            out += [("h3", _("Camino analítico (OpenConex: DG1 3.ª ed., AISC 360-22, "
                             "ACI 318-19)")),
                    ("p", _("Mismas cargas con el método de la guía (placa rígida y bloque de "
                            "esfuerzos). Entra al veredicto igual que las verificaciones con "
                            "demandas del FEM: en cada verificación rige la mayor razón."),
                     "note"),
                    _checks_block(c.analytical, units)]
            if traces:
                out.append(_traces_block(c.analytical, units))
        if c.braces:
            out += [("h3", _("Arriostres y cartelas (AISC 360-22, Manual 16.ª ed. Parte 13)")),
                    ("p", _("Fuerzas de las cartelas por el método de fuerzas uniformes; la "
                            "fuerza de cada arriostre también está sumada a las cargas de la "
                            "placa base de esta combinación."), "note"),
                    _checks_block(c.braces, units)]
            if traces:
                out.append(_traces_block(c.braces, units))
    rows = [summary_row(c.results.load, True, c.fem_checks, c.analytic) for c in combos]
    for row, c in zip(rows, combos, strict=True):
        if not c.results.converged:
            row[1] = _("Incompleto")
    for name, own in unsolved:
        row = summary_row(name, False, [], own)
        rows.append(row if own else [*row[:5], ("na", "—")])
    if curves:
        from openfemconex.brace_w_fem import curve_blocks

        out += curve_blocks(curves, units, figures.get("curvas"))
    out += closing_blocks(ok, rows, _base_plate_advice(combos), installation or [],
                          _("Requisitos de instalación de la placa base"),
                          [_(n) for n in NOTES],
                          _("Cambios posibles para que cumpla, uno a la vez; los valores son "
                            "estimaciones: vuelva a resolver después de cambiar los datos."))
    return out


# ---------------------------------------------------------------------------- HTML
_REFERENCE = re.compile(r"^(FEM; |AISC|ACI|AWS|ASCE|RCSC|CIDECT|EN |Tabla|Manual|Guía)")
_REFERENCE_WORDS = ((re.compile(r"\bManual Partes\b"), "Manual Parts"),
                    (re.compile(r"\bManual Parte\b"), "Manual Part"),
                    (re.compile(r"\bTablas\b"), "Tables"),
                    (re.compile(r"\bTabla\b"), "Table"),
                    (re.compile(r"\bGuías de Diseño\b"), "Design Guides"),
                    (re.compile(r"\bGuía de Diseño\b"), "Design Guide"),
                    (re.compile(r"\bSección\b"), "Section"),
                    (re.compile(r"\bApéndice\b"), "Appendix"),
                    (re.compile(r" y "), " and "))
"""Words of the code references ("AISC Manual Parte 7", "Tabla J3.4") built with values."""


def clause_text(value: str) -> str:
    """A code reference (or any fixed text) in the active language: the whole text when it
    is known, else the words of a reference such as "AISC 360-22 J3.7; AISC Manual
    Parte 7"."""
    if not isinstance(value, str) or not value:
        return value
    whole = _(value)
    if whole != value or language() == "es" or not _REFERENCE.match(value):
        return whole
    for pattern, word in _REFERENCE_WORDS:
        value = pattern.sub(word, value)
    return value


def _text(value):
    """``value`` with every Spanish text in the active language, kept as it is otherwise."""
    if isinstance(value, str):
        return clause_text(value)
    if isinstance(value, tuple):
        return tuple(_text(v) for v in value)
    if isinstance(value, list):
        return [_text(v) for v in value]
    return value


_EXPRESSION_PREFIXES = ("menor distancia del eje al borde de ", "menor distancia entre ejes de ")
"""Expressions of the layout checks (``openfemconex.detailing``) built as prefix + place."""
_WORDS = re.compile(r"\\text\{([^{}]*)\}")


def _expression(expr: str) -> str:
    """A trace expression with its words in the active language: the whole expression
    when it is plain text, else the ``\\text{...}`` parts of the formula."""
    if not isinstance(expr, str) or not expr:
        return expr
    whole = _(expr)
    if whole != expr:
        return whole
    for prefix in _EXPRESSION_PREFIXES:
        if expr.startswith(prefix) and _(prefix) != prefix:
            return _(prefix) + _(expr[len(prefix):])
    return _WORDS.sub(lambda m: "\\text{" + _(m.group(1)) + "}" if m.group(1) else m.group(0),
                      expr)


def combo_text(name: str) -> str:
    """The name of a combination as the checks carry it ("LRFD-1 · FEM", "Disposición de
    pernos") in the active language; the user's own names stay as they are."""
    return " · ".join(_(part) for part in str(name).split(" · "))


expression_text = _expression
"""A trace expression with its words in the active language (for the interface)."""


def translate_blocks(blocks: list[Block]) -> list[Block]:
    """The blocks with their fixed texts (headings, paragraphs, table headers and cells,
    captions, notes and recommendations) in the active language. The reports of the
    connection types write their texts in Spanish and leave the translation to this
    function; texts with values use :func:`openfemconex.i18n.tr` with named fields where
    they are built. In the traces the symbols stay and only the words of the expressions
    are translated."""
    if language() == "es":
        # the engine writes the words of some formulas in English
        return [("traces", [(t, ratio, [(sym, _expression(expr), value, clause_text(clause))
                                        for sym, expr, value, clause in steps])
                            for t, ratio, steps in b[1]]) if b[0] == "traces" else b
                for b in blocks] if any(b[0] == "traces" for b in blocks) else blocks
    out: list[Block] = []
    for b in blocks:
        if b[0] == "traces":
            out.append(("traces", [(_text(t), ratio, [(sym, _expression(expr), value,
                                                       _text(clause))
                                                      for sym, expr, value, clause in steps])
                                   for t, ratio, steps in b[1]]))
        elif b[0] == "figs":
            out.append((b[0], _text(b[1]), [(_text(c), f) for c, f in b[2]], *b[3:]))
        elif b[0] == "image":
            out.append(b)
        elif b[0] == "verdict":
            out.append((b[0], b[1], _text(b[2]), *b[3:]))
        else:
            out.append(_text(b))
    return out


def _cell(value) -> str:
    if isinstance(value, tuple):
        return f'<span class="{value[0]}">{escape(value[1])}</span>'
    return escape(str(value))


def blocks_to_html(blocks: list[Block], figure_base: str = "") -> str:
    blocks = translate_blocks(blocks)
    title = next((b[1] for b in blocks if b[0] == "h1"), "")
    parts = [f"<!doctype html><html lang='{language()}'><head><meta charset='utf-8'>"
             f"<title>{escape(title)}</title><style>{_CSS}</style></head><body>"]
    for b in blocks:
        kind = b[0]
        if kind in ("h1", "h2", "h3"):
            parts.append(f"<{kind}>{escape(b[1])}</{kind}>")
        elif kind == "p":
            cls = f' class="{b[2]}"' if b[2] else ""
            parts.append(f"<p{cls}>{escape(b[1])}</p>")
        elif kind == "verdict":
            word = (f'<span class="ok">{_("Cumple")}</span>' if b[1]
                    else f'<span class="ng">{_("No cumple")}</span>')
            parts.append(f"<p>{_('Resultado global:')} {word}{escape(b[2])}</p>")
        elif kind == "ficha":
            cells = "".join(f"<tr><th>{escape(k)}</th><td>{escape(v)}</td></tr>"
                            for k, v in b[1])
            parts.append(f'<table class="ficha">{cells}</table>')
        elif kind == "table":
            _k, headers, rows, numeric = b
            head = "".join(f"<th>{escape(h)}</th>" for h in headers)
            body = "".join(
                "<tr>" + "".join(f'<td class="n">{_cell(c)}</td>' if i in numeric
                                 else f"<td>{_cell(c)}</td>" for i, c in enumerate(row))
                + "</tr>" for row in rows)
            parts.append(f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>")
        elif kind == "figs":
            items = b[2]
            if not items:
                continue
            per_row, width = (1, 940) if len(b) > 3 and b[3] else (2, 470)
            rows = ""
            for i in range(0, len(items), per_row):
                rows += "<tr>" + "".join(
                    f'<td class="fig"><img src="{escape(figure_base + name)}" width="{width}" '
                    f'alt="{escape(caption)}"><br><small>{escape(caption)}</small></td>'
                    for caption, name in items[i:i + per_row]) + "</tr>"
            parts.append(f"<h3>{escape(b[1])}</h3><table class='figs'>{rows}</table>")
        elif kind == "advice":
            items = "".join(
                f"<li><b>{escape(t)}</b><ul>" + "".join(f"<li>{escape(a)}</li>" for a in adv)
                + "</ul></li>" for t, adv in b[2])
            parts.append(f"<p class='note'>{escape(b[1])}</p><ul>{items}</ul>")
        elif kind == "traces":
            heads = "".join(f"<th>{_(h)}</th>" for h in ("Símbolo", "Expresión", "Valor",
                                                         "Referencia"))
            for t, ratio, steps in b[1]:
                lines = "".join(
                    f"<tr><td>{latex_to_mathml(sym)}</td><td>{latex_to_mathml(expr)}</td>"
                    f'<td class="n">{value}</td><td>{escape(clause)}</td></tr>'
                    for sym, expr, value, clause in steps)
                parts.append(f"<details><summary>{escape(t)}: ratio {ratio:.2f}</summary>"
                             f"<table><thead><tr>{heads}</tr></thead><tbody>{lines}</tbody>"
                             "</table></details>")
        elif kind == "notes":
            parts.append(f"<h2>{escape(b[1])}</h2><ul class=\"note\">"
                         + "".join(f"<li>{escape(n)}</li>" for n in b[2]) + "</ul>")
        elif kind == "image":
            parts.append(f'<p><img src="{escape(b[1])}" alt="FEM" style="max-width:100%"></p>')
    parts.append("</body></html>")
    return "".join(parts)


def render_report(title: str, edition: Edition, units: UnitSystem, combos: list[ComboReport],
                  inputs: list[tuple[str, str]], today: dt.date | None = None,
                  image: str | None = None, traces: bool = True,
                  figures: dict[str, list[tuple[str, str]]] | None = None,
                  figure_base: str = "", ficha: list[tuple[str, str]] | None = None,
                  installation: list[str] | None = None, curves: list | None = None,
                  unsolved: list[tuple[str, list[CheckResult]]] | None = None) -> str:
    return blocks_to_html(report_blocks(title, edition, units, combos, inputs, today, image,
                                        traces, figures, ficha, installation, curves, unsolved),
                          figure_base)


def write_report(path: str | Path, *args, **kwargs) -> Path:
    path = Path(path)
    path.write_text(render_report(*args, **kwargs), encoding="utf-8")
    return path
