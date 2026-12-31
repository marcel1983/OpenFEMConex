# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Simple shear connections with a single plate (shear tab) saved in a project file.

An entry of ``openfemconex.connections`` with ``type`` ``shear_tab`` holds the beam,
the support (column flange, column web or girder web), the plate, the bolts, the
beam end (setback and cope), the rotation data and the load cases, as texts with
units like the rest of the file.

Three configurations of AISC Manual (16th ed.) Part 10 are covered: the conventional
single plate (one bolt line close to the support), the extended single plate (one or
two bolt lines far from the support, typically to a column web with the beam between
the flanges) and the all-bolted double angle (``configuration`` ``double_angle``,
with the ``angles`` block instead of ``plate``) and the shear end plate
(``configuration`` ``end_plate``: the plate welded to the beam end and bolted to the
support with two vertical bolt lines; ``plate`` holds its width and gage). The double
angle and the end plate have analytic checks only for now.
The analytic limit states are those of OpenConex
(:mod:`openconex.connections.shear`): bolt group by the instantaneous centre,
bearing and tearout, plate shear, block shear, flexure and buckling of the extended
plate, weld, support thickness, coped beam end, and the axial tension and
compression of Manual Part 12. OpenFEMConex adds:

* the dimensional limits of the conventional configuration that OpenConex does not
  check (number of bolts, distance ``a``, bolt spacing, beam web edge distance, hole
  type);
* the rule of Manual Table 10-9 by number of bolts and hole type: the eccentricity of
  the bolt group (``a/2`` or ``a``) and the maximum thickness of the plate or the beam
  web (none, ``d/2 + 1/16 in.`` or ``d/2 - 1/16 in.``), and the exceptions of Part 10
  that waive ``t_max`` on the extended plate;
* geometric checks of the support: the beam fits between the column flanges, the
  cope clears the girder flange, the plate fits in the beam web;
* the bolt layout (§J3.4, §J3.5) like every other connection;
* the rotation that the connection must accommodate, from the beam span and its
  reaction (and the design story drift when asked); the rotation it can deliver
  comes from the CalculiX model.
"""

from __future__ import annotations

import copy
import datetime as dt
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from openconex.connections.shear.bent_plate import BentPlate, SkewedBentPlate, parse_skew
from openconex.connections.shear.check import ShearConnection, ShearType, check_shear_connection
from openconex.connections.shear.coped_beam import CopedBeam
from openconex.connections.shear.double_angle import DoubleAngle, _hole_net
from openconex.connections.shear.double_angle_axial import AxialBeam
from openconex.connections.shear.end_plate import EndPlate
from openconex.connections.shear.extended_single_plate import ExtendedSinglePlate
from openconex.connections.shear.hss_seat import HSSWall
from openconex.connections.shear.seated import (
    TOP_ANGLE_BOLTS,
    TOP_ANGLE_LEG,
    TOP_ANGLE_LENGTH,
    TOP_ANGLE_THICKNESS,
    TOP_ANGLE_WELD,
    SeatedAngle,
)
from openconex.connections.shear.single_plate import SinglePlate
from openconex.connections.shear.stiffened_seat import (
    SEAT_PLATE_THICKNESS,
    SEAT_PLATE_WELD,
    StiffenedSeat,
    seat_plate_width,
)
from openconex.core.bolting import HoleType
from openconex.core.checks import CheckResult
from openconex.core.loads import Forces, Method
from openconex.core.materials import BOLTS, E_STEEL, ELECTRODES, STEELS
from openconex.core.model import BoltSpec, HSSKind, HSSShape, IShape, Threads
from openconex.core.shapes import aisc_shapes
from openconex.kernel.bolt_group import icr_coefficient
from openconex.kernel.design import Calc
from openconex.units import Kind, UnitSystem, parse, to_internal

from openfemconex import own_sections
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.i18n import tr
from openfemconex.own_sections import is_i, kind_of, why
from openfemconex.verdict import CheckSet, summary_row

__all__ = ["CASE_KEYS", "CONFIGURATIONS", "DEFAULT_ROTATION", "GEOMETRY_COMBO", "METHODS",
           "SUPPORTS", "TEMPLATE", "TYPE", "Combination", "ComboResult", "Rotation",
           "ShearTab", "ShearTabResults", "build", "case_values", "combinations",
           "new_connection", "report_blocks", "report_docx", "report_html", "rotation_demand",
           "run", "summary"]

TYPE = "shear_tab"

CONFIGURATIONS = {
    "conventional": "Placa simple convencional",
    "extended": "Placa simple extendida",
    "through_plate": "Placa pasante en columna HSS",
    "double_angle": "Ángulo doble",
    "single_angle": "Un ángulo en columna HSS",
    "end_plate": "Placa de extremo a corte",
    "seated": "Asiento no rigidizado",
    "stiffened_seat": "Asiento rigidizado",
    "bolted_stiffened_seat": "Asiento rigidizado apernado",
    "bent_plate": "Placa doblada esviada",
}
"""Configurations of AISC Manual Part 10 covered by this connection."""

SEATS = ("seated", "stiffened_seat", "bolted_stiffened_seat")
"""Configurations where the beam bears on a seat instead of being bolted by its web."""

NO_FEM = ("bent_plate",)
"""Configurations without a CalculiX model yet (analytic checks only)."""

NO_FEM_SUPPORTS: tuple[str, ...] = ()
"""Supports without a CalculiX model (none: the seats on HSS columns have the model of
the tube, :mod:`openfemconex.shear_support_fem`)."""


def fem_available(configuration: str | None, support_kind: str | None) -> bool:
    """Whether a connection of this configuration and support has a CalculiX model."""
    return (configuration or "conventional") not in NO_FEM and \
        (support_kind or "column_flange") not in NO_FEM_SUPPORTS

SUPPORTS = {
    "column_flange": "Ala de la columna",
    "column_web": "Alma de la columna",
    "girder": "Alma de una viga principal",
    "hss_column": "Cara de una columna HSS",
}
"""What the plate is welded to."""

HSS_SEATS = ("seated", "stiffened_seat")
"""Configurations that may sit on the face of a rectangular HSS column (welded seats of
Manual p. 10-97; the seat angle must be welded, the stiffener a welded plate)."""

HSS_WELDED = ("conventional", "through_plate", "double_angle", "single_angle")
"""Plates and angles welded to a rectangular HSS column (Manual pp. 10-95 to 10-99)."""

HSS_ONLY = ("through_plate", "single_angle")
"""Configurations that exist only on an HSS column."""

CORNER_WELDS = {
    "": "Filete en la cara plana",
    "SMAW": "Ranura acampanada en las esquinas, SMAW o FCAW-S",
    "GMAW": "Ranura acampanada en las esquinas, GMAW o FCAW-G",
}
"""Weld of a double angle to an HSS column (data key ``angles.corner``): fillets on the
flat, or flare-bevel-groove welds of the toes to the corners of the tube, whose throat
depends on the process (AISC 360-22 Table J2.2)."""

HSS_FACES = {"B": "Cara de ancho B", "H": "Cara de ancho H"}
"""Face of the HSS column that carries the seat: the catalogue width B or depth H."""

CASE_KEYS = ("V", "P", "Nc", "Mc")
"""Forces of a load case at the beam end: vertical reaction V and axial force P,
positive in compression (the convention of the other connections). Seats on an HSS
column also take the column axial compression ``Nc`` and the column moment ``Mc`` that
compresses the loaded face, for the chord-stress parameter Q_f (AISC 360-22 §K1.3)."""

METHODS = ("LRFD", "ASD")

DEFAULT_ROTATION = 0.03
"""Beam end rotation [rad] assumed by the Manual for simple shear connections."""

GEOMETRY_COMBO = "Geometría"
"""Name under which the load-independent geometric checks are listed."""

INCH = to_internal(1.0, "in", Kind.LENGTH)
UNDERRUN = 0.25 * INCH
"""Beam length underrun subtracted from the beam web edge distances (Manual Part 10)."""
MANUAL = "AISC Manual 16.ª ed., Parte 10"

TEMPLATE: dict[str, Any] = {
    "type": TYPE,
    "name": "Corte simple",
    "configuration": "conventional",
    "beam": "W16X50",
    "beam_grade": "ASTM A992",
    "support": "W14X90",
    "support_grade": "ASTM A992",
    "support_kind": "column_flange",
    "electrode": "E70XX",
    "deformation_considered": True,
    "plate": {"thickness": "1/4 in", "length": "11 1/2 in", "grade": "ASTM A572 Gr. 50",
              "a": "3 in", "lev": "1 1/4 in", "leh": "1 1/2 in", "weld": "3/16 in",
              "lines": 1, "gage": ""},
    "bolts": {"diameter": "3/4 in", "grade": "ASTM F3125 Gr. A325", "threads": "N",
              "hole": "SSL", "rows": 4, "spacing": "3 in", "top": "3 in"},
    "beam_end": {"setback": "1/2 in", "top_offset": "", "cope": None},
    "rotation": {"span": "30 ft", "target": "0.03", "drift_check": False, "drift": ""},
    "cases": [{"name": "D", "type": "D", "V": "8 kip"},
              {"name": "L", "type": "L", "V": "25 kip"}],
    "combinations": {"methods": ["LRFD", "ASD"], "include_code": True},
}
"""A new connection: AISC Design Example II.A-17A (W16X50 beam to a W14X90 column
flange, PL 1/4 × 11 1/2, four 3/4 in. bolts in short-slotted holes)."""

ANGLES: dict[str, Any] = {
    "size": "L5X3-1/2X5/16", "grade": "ASTM A572 Gr. 50", "osl": "short",
    "length": "23 1/2 in", "lev": "1 1/4 in", "leh_beam": "1 3/8 in",
    "leh_support": "1 1/4 in"}
"""Angles of a double-angle connection: AISC Design Example II.A-1A (2L5x3-1/2x5/16,
l = 23 1/2 in.). ``osl`` is the leg on the support: ``short`` or ``long``."""

DOUBLE_ANGLE: dict[str, Any] = {
    "configuration": "double_angle", "beam": "W36X231", "support": "W14X90",
    "support_kind": "column_flange", "angles": ANGLES,
    "bolts": {"diameter": "3/4 in", "grade": "ASTM F3125 Gr. A325", "threads": "N",
              "hole": "STD", "rows": 8, "spacing": "3 in", "top": "6 1/4 in"},
    "beam_end": {"setback": "1/2 in", "top_offset": "", "cope": None},
    "rotation": {"span": "30 ft", "target": "0.03", "drift_check": False, "drift": ""},
    "cases": [{"name": "D", "type": "D", "V": "37.5 kip"},
              {"name": "L", "type": "L", "V": "113 kip"}],
}
"""What a double angle changes in TEMPLATE: Design Example II.A-1A (W36X231 beam to a
W14X90 column flange, R = 37.5 kip dead + 113 kip live)."""

END_PLATE: dict[str, Any] = {
    "configuration": "end_plate", "beam": "W18X50", "support": "W21X62",
    "support_kind": "girder",
    "plate": {"thickness": "1/4 in", "length": "8 1/2 in", "width": "8 in",
              "gage": "5 1/2 in", "grade": "ASTM A572 Gr. 50", "lev": "1 1/4 in",
              "weld": "3/16 in", "a": "", "leh": "", "lines": 1},
    "bolts": {"diameter": "3/4 in", "grade": "ASTM F3125 Gr. A325", "threads": "N",
              "hole": "STD", "rows": 3, "spacing": "3 in", "top": "3 1/2 in"},
    "beam_end": {"setback": "", "top_offset": "",
                 "cope": {"length": "4 1/2 in", "top": "2 in", "bottom": ""}},
    "rotation": {"span": "30 ft", "target": "0.03", "drift_check": False, "drift": ""},
    "cases": [{"name": "D", "type": "D", "V": "10 kip"},
              {"name": "L", "type": "L", "V": "30 kip"}],
}
"""What a shear end plate changes in TEMPLATE: Design Example II.A-11A (W18X50 beam to
a W21X62 girder web, PL 1/4 × 8 1/2, three rows of 3/4 in. bolts on a 5 1/2 in. gage,
R = 10 kip dead + 30 kip live). The top flange is coped so the beam clears the girder
flange."""

TOP_ANGLE: dict[str, Any] = {"size": "L4X4X1/4", "length": "4 in", "bolts": 2, "weld": ""}
"""Stability angle on the top flange of a seated beam (standard detail of Manual Part
10: L4×4×1/4, two bolts in each leg or a 3/16 in. weld)."""

SEATED: dict[str, Any] = {
    "configuration": "seated", "beam": "W16X50", "support": "W14X90",
    "support_kind": "column_web",
    "seat": {"size": "L6X4X5/8", "grade": "ASTM A36", "osl": "short", "length": "8 in",
             "gage": "5 1/2 in", "weld": ""},
    "top_angle": TOP_ANGLE,
    "bolts": {"diameter": "3/4 in", "grade": "ASTM F3125 Gr. A490", "threads": "N",
              "hole": "STD", "rows": 2, "spacing": "2 1/2 in", "top": "2 in"},
    "beam_end": {"setback": "1/2 in", "top_offset": "", "cope": None},
    "rotation": {"span": "20 ft", "target": "0.03", "drift_check": False, "drift": ""},
    "cases": [{"name": "D", "type": "D", "V": "9 kip"},
              {"name": "L", "type": "L", "V": "27.5 kip"}],
}
"""What an unstiffened seat changes in TEMPLATE: Design Example II.A-12A (W16X50 on an
L6X4X5/8 seat 8 in. long, 4 in. outstanding leg, A36, bolted to a W14X90 column web with
four 3/4 in. Group 120 bolts; R = 9 kip dead + 27.5 kip live). ``seat.osl`` is the
outstanding (horizontal) leg; ``bolts.rows`` counts rows of two bolts and ``bolts.top``
is measured from the top of the seat. A ``seat.weld`` welds the vertical leg to the
support instead of bolting it. The span is 20 ft (the example gives none): over 30 ft
the factored reaction would bend the W16X50 past φM_p at midspan."""

STIFFENED_SEAT: dict[str, Any] = {
    "configuration": "stiffened_seat", "beam": "W21X68", "support": "W14X90",
    "support_kind": "column_web",
    "stiffener": {"width": "7 in", "length": "15 in", "thickness": "5/8 in",
                  "grade": "ASTM A572 Gr. 50", "weld": "5/16 in", "two_sided": False,
                  "seat_plate_width": "", "seat_plate_thickness": "3/8 in",
                  "seat_plate_weld": "5/16 in"},
    "top_angle": TOP_ANGLE,
    "beam_end": {"setback": "1/2 in", "top_offset": "", "cope": None},
    "rotation": {"span": "16 ft", "target": "0.03", "drift_check": False, "drift": ""},
    "cases": [{"name": "D", "type": "D", "V": "21.5 kip"},
              {"name": "L", "type": "L", "V": "62 kip"}],
}
"""What a stiffened seat changes in TEMPLATE: Design Examples II.A-14 and II.A-15
(W21X68 on a PL 5/8 × 7 × 15 stiffener with 5/16 in. welds, A572 Gr. 50, to a W14X90
column web; R = 21.5 kip dead + 62 kip live). An empty ``seat_plate_width`` takes the
stiffener width plus 1 in. The span is 16 ft (the examples give none), short enough for
the W21X68 to carry the factored reaction at midspan."""

BOLTED_STIFFENED_SEAT: dict[str, Any] = {
    "configuration": "bolted_stiffened_seat", "beam": "W16X50", "support": "W14X90",
    "support_kind": "column_flange",
    "stiffener_angles": {"size": "L4X3-1/2X3/8", "osl": "long", "length": "9 in",
                         "grade": "ASTM A572 Gr. 50", "gage": "2 in",
                         "seat_plate_thickness": "3/8 in", "seat_plate_width": "7 in"},
    "top_angle": TOP_ANGLE,
    "bolts": {"diameter": "3/4 in", "grade": "ASTM F3125 Gr. A325", "threads": "N",
              "hole": "STD", "rows": 3, "spacing": "3 in", "top": "1 3/4 in"},
    "beam_end": {"setback": "1/2 in", "top_offset": "", "cope": None},
    "rotation": {"span": "20 ft", "target": "0.03", "drift_check": False, "drift": ""},
    "cases": [{"name": "D", "type": "D", "V": "9 kip"},
              {"name": "L", "type": "L", "V": "27.5 kip"}],
}
"""What a stiffened seat with a bolted double-angle stiffener changes in TEMPLATE
(Manual Figure 10-11(a), Table 10-7): two L4×3½×3/8 back to back, 4 in. outstanding
legs, bolted to a W14X90 column flange with three 3/4 in. bolts in each angle at 3 in.,
the first 1 3/4 in. below the top of the angles; the beam and the reactions of II.A-12A.
``stiffener_angles.osl`` is the outstanding leg (W), ``gage`` the heel to the bolt row,
``bolts.rows`` the bolts in each angle and ``bolts.top`` is measured from the top of
the angles. No published example: the values are the program's own. Span 20 ft, as the
unstiffened seat."""

BENT_PLATE: dict[str, Any] = {
    "configuration": "bent_plate", "beam": "W16X77", "support": "W27X94",
    "support_kind": "girder",
    "bent_plate": {"skew": "6:12", "thickness": "3/8 in", "grade": "ASTM A36",
                   "length": "8 1/2 in", "lev": "1 1/4 in", "leh": "1 1/4 in",
                   "weld": "1/4 in", "weld_return": "2 1/2 in", "weld_offset": "3 5/8 in",
                   "row_distance": "6 in", "load_offset": "2 1/4 in",
                   "plate_a_width": "7 1/4 in", "plate_b_width": "6 3/4 in",
                   "plate_a_leg": "4 7/16 in", "plate_b_leg": "3 9/16 in",
                   "bend_radius": "9/16 in"},
    "bolts": {"diameter": "7/8 in", "grade": "ASTM F3125 Gr. A325", "threads": "N",
              "hole": "STD", "rows": 3, "spacing": "3 in", "top": "3 in"},
    "beam_end": {"setback": "1/2 in", "top_offset": "",
                 "cope": {"length": "5 in", "top": "1 1/2 in", "bottom": ""}},
    "rotation": {"span": "30 ft", "target": "0.03", "drift_check": False, "drift": ""},
    "cases": [{"name": "D", "type": "D", "V": "13.3 kip"},
              {"name": "L", "type": "L", "V": "40 kip"}],
}
"""What a skewed double bent plate changes in TEMPLATE: the plates, bolts and loads of
Design Example II.A-10 (W16X77 beam to a W27X94 girder web, skew 6:12, PL 3/8 A36
bent plates 8 1/2 in. long, three 7/8 in. bolts in each row, rows 6 in. apart with
the load line 2 1/4 in. from row B; R = 13.3 kip dead + 40 kip live). The elevation
of the beam (flush tops) and the cope that clears the girder flange are the
program's own choice."""

HSS_SEATED: dict[str, Any] = {
    **SEATED, "support": "HSS10X10X1/2", "support_grade": "ASTM A500 Gr. C (rectangular)",
    "support_kind": "hss_column", "hss_face": "B",
    "seat": {"size": "L8X4X5/8", "grade": "ASTM A36", "osl": "short", "length": "6 in",
             "gage": "", "weld": "5/16 in"},
    "top_angle": {**TOP_ANGLE, "weld": "3/16 in"},
}
"""Unstiffened seat welded to the face of an HSS10X10X1/2 column (Manual p. 10-97): the
beam and reactions of II.A-12A on an L8X4X5/8 seat (4 in. outstanding leg) 6 in. long,
so the angle and its end welds fit on the flat (B - 3t), welded with 5/16 in. fillets
down both ends of the 8 in. vertical leg (as II.A-13). No published example: the values
are the program's own."""

HSS_STIFFENED_SEAT: dict[str, Any] = {
    **STIFFENED_SEAT, "beam": "W16X50", "support": "HSS10X10X1/2",
    "support_grade": "ASTM A500 Gr. C (rectangular)", "support_kind": "hss_column",
    "hss_face": "B",
    "stiffener": {"width": "6 in", "length": "12 in", "thickness": "1/2 in",
                  "grade": "ASTM A572 Gr. 50", "weld": "5/16 in", "two_sided": False,
                  "seat_plate_width": "", "seat_plate_thickness": "3/8 in",
                  "seat_plate_weld": "5/16 in"},
    "rotation": {"span": "20 ft", "target": "0.03", "drift_check": False, "drift": ""},
    "cases": [{"name": "D", "type": "D", "V": "10 kip", "Nc": "60 kip"},
              {"name": "L", "type": "L", "V": "25 kip", "Nc": "90 kip"}],
}
"""Stiffened seat welded to the face of an HSS10X10X1/2 column (Manual p. 10-97 and
Table 10-15): PL 1/2 × 6 × 12 stiffener with 5/16 in. welds, W16X50 beam, the column
compressed by 60 kip dead + 90 kip live (Q_f). No published example: the values are the
program's own; the wall (Table 10-15) governs."""

_ON_HSS: dict[str, Any] = {"support_grade": "ASTM A500 Gr. C (rectangular)",
                           "support_kind": "hss_column", "hss_face": "B"}

HSS_TAB: dict[str, Any] = {
    **_ON_HSS, "configuration": "conventional", "beam": "W21X44", "support": "HSS8X8X1/2",
    "plate": {"thickness": "3/8 in", "length": "14 1/2 in", "grade": "ASTM A572 Gr. 50",
              "a": "2 1/2 in", "lev": "1 1/4 in", "leh": "1 1/2 in", "weld": "1/4 in",
              "lines": 1, "gage": ""},
    "bolts": {"diameter": "3/4 in", "grade": "ASTM F3125 Gr. A325", "threads": "N",
              "hole": "SSL", "rows": 5, "spacing": "3 in", "top": "4 1/4 in"},
    "beam_end": {"setback": "1/2 in", "top_offset": "", "cope": None},
    "rotation": {"span": "16 ft", "target": "0.03", "drift_check": False, "drift": ""},
    "cases": [{"name": "D", "type": "D", "V": "12.5 kip"},
              {"name": "L", "type": "L", "V": "37.5 kip"}],
}
"""Single plate on the face of an HSS column: AISC Design Guide 24 (2nd ed.), Example 5.1
(W21X44, PL 3/8 × 14 1/2, five 3/4 in. bolts, 75 kip LRFD and 50 kip ASD). ``a`` is
2 1/2 in. instead of 2 in., so the web of the beam keeps 2d with its underrun; the span
is the program's own."""

HSS_THROUGH: dict[str, Any] = {
    **HSS_TAB, "configuration": "through_plate", "support": "HSS10X4X1/4", "hss_face": "H",
}
"""Through plate: Design Guide 24, Example 5.3. The 10 in. face of the HSS10X4X1/4 is
slender, so a plate on it is not allowed. The fillet is 1/4 in. instead of 3/16 in.
because ``a`` is longer than in the example."""

HSS_DOUBLE_ANGLE: dict[str, Any] = {
    **_ON_HSS, "configuration": "double_angle", "beam": "W24X55", "support": "HSS6X6X3/8",
    "angles": {"size": "L4X3-1/2X3/8", "grade": "ASTM A572 Gr. 50", "osl": "long",
               "length": "14 1/2 in", "lev": "1 1/4 in", "leh_beam": "1 1/4 in",
               "leh_support": "", "weld": "1/4 in", "corner": "GMAW"},
    "bolts": {"diameter": "7/8 in", "grade": "ASTM F3125 Gr. A325", "threads": "N",
              "hole": "STD", "rows": 5, "spacing": "3 in", "top": "5 3/4 in"},
    "beam_end": {"setback": "1/2 in", "top_offset": "", "cope": None},
    "rotation": {"span": "16 ft", "target": "0.03", "drift_check": False, "drift": ""},
    "cases": [{"name": "D", "type": "D", "V": "20 kip"},
              {"name": "L", "type": "L", "V": "60 kip"}],
}
"""Double angle welded to the corners of a narrow HSS: Design Guide 24, Example 5.2
(W24X55, 2L4X3-1/2X3/8, 120 kip LRFD and 80 kip ASD), with five rows of bolts instead of
four and the deeper throat of GMAW or FCAW-G: with four rows and SMAW the weld meets the
formula (0.80) but not the model, where it also takes the couple of the reaction about the
corner of the tube."""

HSS_SINGLE_ANGLE: dict[str, Any] = {
    **_ON_HSS, "configuration": "single_angle", "beam": "W16X50", "support": "HSS10X10X3/8",
    "angles": {"size": "L4X3X3/8", "grade": "ASTM A572 Gr. 50", "osl": "short",
               "length": "11 1/2 in", "lev": "1 1/4 in", "leh_beam": "1 1/4 in",
               "leh_support": "", "weld": "1/4 in", "corner": ""},
    "bolts": {"diameter": "3/4 in", "grade": "ASTM F3125 Gr. A325", "threads": "N",
              "hole": "SSL", "rows": 4, "spacing": "3 in", "top": "3 1/2 in"},
    "beam_end": {"setback": "1/2 in", "top_offset": "", "cope": None},
    "rotation": {"span": "20 ft", "target": "0.03", "drift_check": False, "drift": ""},
    "cases": [{"name": "D", "type": "D", "V": "10 kip"},
              {"name": "L", "type": "L", "V": "20 kip"}],
}
"""One angle welded to the face of an HSS column: the angle, bolts and weld of Manual
Table 10-12 (L4×3×3/8, four 3/4 in. bolts, 3 in. welded leg). The beam and the loads are
the program's own."""

HSS_TEMPLATES = {"seated_hss": HSS_SEATED, "stiffened_seat_hss": HSS_STIFFENED_SEAT,
                 "tab_hss": HSS_TAB, "through_plate": HSS_THROUGH,
                 "double_angle_hss": HSS_DOUBLE_ANGLE, "single_angle": HSS_SINGLE_ANGLE}
"""Templates of the connections to an HSS column (types of the Agregar conexión dialog)."""

CONFIGURATION_TEMPLATES: dict[str, dict[str, Any]] = {
    "double_angle": DOUBLE_ANGLE, "end_plate": END_PLATE, "seated": SEATED,
    "stiffened_seat": STIFFENED_SEAT, "bolted_stiffened_seat": BOLTED_STIFFENED_SEAT,
    "bent_plate": BENT_PLATE}
NAMES = {"double_angle": "Corte con ángulo doble", "end_plate": "Corte con placa de extremo",
         "seated": "Corte con asiento", "stiffened_seat": "Corte con asiento rigidizado",
         "bolted_stiffened_seat": "Corte con asiento rigidizado apernado",
         "bent_plate": "Corte con placa doblada",
         "seated_hss": "Corte con asiento en columna HSS",
         "stiffened_seat_hss": "Corte con asiento rigidizado en columna HSS",
         "tab_hss": "Corte con placa en columna HSS",
         "through_plate": "Corte con placa pasante en columna HSS",
         "double_angle_hss": "Corte con ángulo doble en columna HSS",
         "single_angle": "Corte con un ángulo en columna HSS"}

COPE: dict[str, Any] = {"length": "4 in", "top": "2 in", "bottom": ""}
"""Cope block when the user switches it on."""


def new_connection(name: str = "", configuration: str = "") -> dict[str, Any]:
    data = copy.deepcopy(TEMPLATE)
    if configuration in HSS_TEMPLATES:
        data.update(copy.deepcopy(HSS_TEMPLATES[configuration]))
        data["name"] = NAMES[configuration]
    elif configuration in CONFIGURATION_TEMPLATES:
        data.update(copy.deepcopy(CONFIGURATION_TEMPLATES[configuration]))
        data["name"] = NAMES[configuration]
    if name:
        data["name"] = name
    return data


def fill_configuration(data: dict[str, Any], configuration: str) -> None:
    """Add the blocks and fields that ``configuration`` needs and ``data`` lacks, from
    its template (when the user switches the configuration of a connection). A seat
    also takes the bolt rows of its template: they are rows of two bolts measured from
    the top of the seat."""
    template = CONFIGURATION_TEMPLATES.get(configuration) or HSS_TEMPLATES.get(
        configuration, {})
    for key in ("angles", "seat", "stiffener", "stiffener_angles", "top_angle", "bent_plate"):
        if key in template and not data.get(key):
            data[key] = copy.deepcopy(template[key])
    if configuration in ("seated", "bolted_stiffened_seat"):  # bolts from the seat top
        bolts = data.setdefault("bolts", {})
        for key in ("rows", "spacing", "top"):
            bolts[key] = template["bolts"][key]
    if configuration == "end_plate":
        plate = data.setdefault("plate", {})
        for key in ("width", "gage"):
            if not str(plate.get(key) or "").strip():
                plate[key] = template["plate"][key]
    if configuration in HSS_ONLY:
        fill_support(data, "hss_column")
        data["support_kind"] = "hss_column"
    fill_angle_weld(data)


def fill_angle_weld(data: dict[str, Any]) -> None:
    """The weld to the tube of angles on an HSS column that do not have it."""
    angles = data.get("angles")
    if (data.get("support_kind") == "hss_column" and angles
            and data.get("configuration") in ("double_angle", *HSS_ONLY)):
        if not str(angles.get("weld") or "").strip():
            angles["weld"] = HSS_SINGLE_ANGLE["angles"]["weld"]
        angles.setdefault("corner", "")


def fill_support(data: dict[str, Any], kind: str) -> None:
    """Switch the support shape when the user switches the support kind: an HSS column
    takes the HSS of the template (and A500 Gr. C), the other kinds a W column (A992)
    when the current shape does not fit."""
    hss = kind_of(data.get("support")) == "hss"
    if kind == "hss_column" and not hss:
        data["support"] = HSS_SEATED["support"]
        data["support_grade"] = HSS_SEATED["support_grade"]
        data.setdefault("hss_face", "B")
    elif kind != "hss_column" and hss:
        data["support"] = TEMPLATE["support"]
        data["support_grade"] = TEMPLATE["support_grade"]
    if kind == "hss_column":
        fill_angle_weld({**data, "support_kind": kind})


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


class _Reader:
    def __init__(self, units: UnitSystem) -> None:
        self.units = units

    def q(self, value: Any, kind: Kind = Kind.LENGTH, default: float | None = None) -> float:
        text = _text(value)
        if not text:
            if default is None:
                raise ValueError("falta un valor")
            return default
        return parse(text, kind, self.units)

    def need(self, block: dict[str, Any], key: str, label: str,
             kind: Kind = Kind.LENGTH) -> float:
        if not _text(block.get(key)):
            raise ValueError(f"falta {label}")
        return self.q(block.get(key), kind)


def _shape(name: str, grade: str, role: str):
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    try:
        row = aisc_shapes().get(name)
    except Exception as exc:
        raise ValueError(f"perfil no válido para {role}: {name}{why(name)}") from exc
    if not is_i(row):
        raise ValueError(f"{role} debe ser un perfil I: {name}")
    return row, row.to_ishape(grade)


def _hss_shape(name: str, grade: str):
    """A rectangular or square HSS column of the catalogue; an empty grade (or the W
    default A992) takes ASTM A500 Gr. C."""
    if not grade or grade == "ASTM A992":
        grade = "ASTM A500 Gr. C (rectangular)"
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    try:
        row = aisc_shapes().get(name)
    except Exception as exc:
        raise ValueError(f"perfil no válido para la columna HSS: {name}{why(name)}") from exc
    shape = row.to_column(grade) if row.type == "HSS" else None
    if not isinstance(shape, HSSShape) or shape.kind is HSSKind.ROUND:
        raise ValueError(f"la columna debe ser una HSS rectangular o cuadrada: {name}")
    return row, shape


def hss_wall(st: ShearTab, Nc: float = 0.0, Mc: float = 0.0) -> HSSWall | None:
    """The loaded face of the HSS column of ``st`` with the column forces of a
    combination (compression positive), or None on an I-shape support."""
    if st.support_kind != "hss_column":
        return None
    s = st.support
    B, H = (s.bf, s.d) if st.hss_face == "B" else (s.d, s.bf)
    m = s.material
    return HSSWall(label=s.name, B=B, H=H, t=s.t, Fy=m.Fy, Fu=m.Fu, N=-Nc, M=abs(Mc))


def _with_column_forces(st: ShearTab, combo: Combination) -> ShearConnection:
    """The OpenConex connection with the column forces of ``combo`` on the HSS wall."""
    import dataclasses

    wall = hss_wall(st, combo.Nc, combo.Mc)
    if wall is None:
        return st.conn
    return dataclasses.replace(st.conn, element=dataclasses.replace(st.conn.element,
                                                                    hss=wall))


def _ratio(value: Any, label: str) -> float:
    """A rotation or a drift: a bare number in rad, or a percentage ("2 %")."""
    text = _text(value).replace(",", ".")
    if not text:
        return 0.0
    try:
        if text.endswith("%"):
            return float(text[:-1]) / 100
        return float(text.removesuffix("rad").strip())
    except ValueError as exc:
        raise ValueError(f"{label} no válido: {value!r} (escriba 0.03 o 3 %)") from exc


@dataclass(frozen=True)
class Cope:
    length: float
    top: float
    bottom: float = 0.0


@dataclass(frozen=True)
class ShearTab:
    """OpenConex model plus what OpenFEMConex needs around it."""

    conn: ShearConnection
    configuration: str
    support_kind: str
    beam: IShape
    beam_Ix: float
    beam_A: float
    support: IShape | HSSShape
    setback: float
    top_bolt: float
    """Top of the beam to the top bolt."""
    top_offset: float
    """Top of the girder to the top of the beam (girder support)."""
    cope: Cope | None
    span: float
    target: float
    drift: float | None
    """Design story drift ratio, when the drift check is on."""
    electrode: str = "E70XX"
    top_angle: str = ""
    """Seats: AISC label of the stability angle on the top flange."""
    angle: str = ""
    """Double angle: AISC label of each angle."""
    legs: tuple[float, float] = (0.0, 0.0)
    """Double angle: (leg on the beam web, leg on the support). Seat angle: (outstanding
    leg, vertical leg). Stiffened seat: (stiffener width W, stiffener length l)."""
    width: float = 0.0
    """End plate: width of the plate. Bolted seat: gage of its two bolt lines."""
    bolt_spacing: float = 0.0
    """Bolted seat: vertical spacing of its two rows."""
    skew: float = 0.0
    """Skewed bent plate: angle between the beam and the normal to the support [rad]."""
    rigid_support: bool = False
    """CalculiX model with a rigid support instead of the real one (data key
    ``rigid_support``, :mod:`openfemconex.shear_support_fem`)."""
    hss_face: str = "B"
    """Seat on an HSS column: the face that carries it (``B`` or ``H``, data key
    ``hss_face``)."""
    anchorage: Any = None
    """Embedded plate in concrete that takes the place of the support
    (:mod:`openfemconex.embedded_plate_fem`)."""
    anchor_demands: Mapping[str, Any] = field(default_factory=dict)
    """Seismic design of its anchors, by combination
    (:class:`openfemconex.embedded_plate_seismic.AnchorDemand`)."""

    @property
    def hss(self) -> bool:
        """The support is a rectangular HSS column."""
        return self.support_kind == "hss_column"

    @property
    def fem_available(self) -> bool:
        """The configuration has a CalculiX model."""
        return fem_available(self.configuration, self.support_kind)

    @property
    def plate(self) -> SinglePlate | ExtendedSinglePlate | DoubleAngle | EndPlate:
        """The connection element: the plate, or the pair of angles."""
        return self.conn.element  # type: ignore[return-value]

    @property
    def extended(self) -> bool:
        return self.configuration == "extended"

    @property
    def double_angle(self) -> bool:
        """Angles on the beam web (one or two)."""
        return self.configuration in ("double_angle", "single_angle")

    @property
    def single_angle(self) -> bool:
        return self.configuration == "single_angle"

    @property
    def welded_angles(self) -> bool:
        """Angles welded to the support instead of bolted."""
        return self.double_angle and self.plate.support_weld > 0  # type: ignore[union-attr]

    @property
    def corner_weld(self) -> bool:
        """Angles welded to the corners of the tube (flare-bevel-groove welds)."""
        return self.welded_angles and bool(self.plate.flare_process)  # type: ignore

    @property
    def through(self) -> bool:
        """The plate crosses the HSS column."""
        return self.configuration == "through_plate"

    @property
    def tube(self) -> tuple[float, float]:
        """HSS column: width of the loaded face and depth of the tube along the beam."""
        s = self.support
        return (s.bf, s.d) if self.hss_face == "B" else (s.d, s.bf)

    @property
    def end_plate(self) -> bool:
        return self.configuration == "end_plate"

    @property
    def bent_plate(self) -> bool:
        return self.configuration == "bent_plate"

    @property
    def bolt(self) -> BoltSpec:
        """The bolts of the connection (of plate B for the bent plates)."""
        if self.bent_plate:
            return self.plate.plate_b.bolt  # type: ignore[union-attr]
        return self.plate.bolt  # type: ignore[union-attr]

    def bent_rows(self) -> tuple[float, float]:
        """Skewed bent plate: y of bolt rows A and B on the support face, the load line
        (beam web centreline) at y = 0, row B at -e_B and row A at g - e_B."""
        sbp = self.plate
        return (sbp.row_distance - sbp.load_offset, -sbp.load_offset)  # type: ignore

    @property
    def seat(self) -> bool:
        """The beam bears on a seat (unstiffened or stiffened)."""
        return self.configuration in SEATS

    @property
    def bolted_seat(self) -> bool:
        return self.configuration == "seated" and self.plate.support_weld <= 0  # type: ignore

    @property
    def angle_stiffener(self) -> bool:
        """Stiffened seat with a pair of bolted angles as the stiffener."""
        return self.configuration == "bolted_stiffened_seat"

    @property
    def seat_rows(self) -> int:
        """Bolted seat: rows of two bolts in the vertical leg."""
        return self.plate.bolts // 2 if self.bolted_seat else 0  # type: ignore[union-attr]

    @property
    def a(self) -> float:
        """Support face to the bolt line in the beam web (the angle heel is on the
        support face); 0 for the end plate and the seats, which have no bolts in the
        beam web."""
        if self.end_plate or self.seat or self.bent_plate:
            return 0.0
        if self.double_angle:
            return self.legs[0] - self.plate.leh_beam  # type: ignore[union-attr]
        return self.plate.a  # type: ignore[union-attr]

    @property
    def support_gage(self) -> float:
        """Double angle and end plate: gage between the two bolt lines in the
        support."""
        if self.end_plate:
            return self.width - 2 * self.plate.leh  # type: ignore[union-attr]
        if self.bolted_seat:
            return self.width
        if not self.double_angle or self.welded_angles:
            return 0.0
        return 2 * (self.legs[1] - self.plate.leh_support) + self.beam.tw  # type: ignore

    def support_bolt_points(self) -> list[tuple[float, float]]:
        """Double angle and end plate: bolt centres in the support (y across the beam
        web, z down from the top of the beam)."""
        if self.bent_plate:
            p = self.plate.plate_b  # type: ignore[union-attr]
            return [(y, self.top_bolt + j * p.spacing) for y in self.bent_rows()
                    for j in range(p.rows)]
        if self.bolted_seat:
            g, s = self.width / 2, self.bolt_spacing
            return [(y, self.beam.d + self.top_bolt + j * s) for y in (-g, g)
                    for j in range(self.seat_rows)]
        if self.angle_stiffener:
            ss = self.plate
            top = self.beam.d + ss.seat_plate_thickness  # type: ignore[union-attr]
            return [(y, top + ss.bolt_top + j * ss.bolt_spacing)  # type: ignore
                    for y in (-ss.angle_gage, ss.angle_gage)  # type: ignore[union-attr]
                    for j in range(ss.bolts_per_row)]  # type: ignore[union-attr]
        if not (self.double_angle or self.end_plate) or self.welded_angles:
            return []
        g = self.support_gage / 2
        p = self.plate
        return [(y, self.top_bolt + j * p.spacing) for y in (-g, g) for j in range(p.rows)]

    @property
    def lines(self) -> int:
        return getattr(self.plate, "lines", 1)

    @property
    def gage(self) -> float:
        return getattr(self.plate, "gage", 0.0)

    @property
    def beam_leh(self) -> float:
        """End of the beam to the bolt line nearest to it."""
        return self.a - self.setback

    @property
    def plate_top(self) -> float:
        """Top of the beam to the top edge of the plate (seats: the top of the seat, at
        the bottom of the beam)."""
        if self.seat:
            return self.beam.d
        if self.bent_plate:
            return self.top_bolt - self.plate.plate_b.lev  # type: ignore[union-attr]
        return self.top_bolt - self.plate.lev

    @property
    def plate_bottom(self) -> float:
        if self.angle_stiffener:  # seat plate on top of the stiffener angles
            return self.plate_top + self.plate.seat_plate_thickness + self.legs[1]  # type: ignore
        if self.seat:  # the vertical leg of the angle or the stiffener length
            return self.plate_top + self.legs[1]
        if self.bent_plate:
            return self.plate_top + self.plate.plate_b.length  # type: ignore[union-attr]
        return self.plate_top + self.plate.length

    def bolt_points(self) -> list[tuple[float, float]]:
        """Bolt centres in the beam web (x from the support face, z down from the top
        of the beam); none for the end plate, the seats and the bent plates."""
        if self.end_plate or self.seat or self.bent_plate:
            return []
        p = self.plate
        xs = [self.a + i * self.gage for i in range(self.lines)]
        return [(x, self.top_bolt + j * p.spacing) for x in xs for j in range(p.rows)]


def build(data: dict[str, Any], units: UnitSystem) -> ShearTab:
    """OpenConex model of one ``shear_tab`` entry; ``units`` gives the unit of bare
    numbers."""
    import dataclasses

    st = _build(data, units)
    return dataclasses.replace(st, rigid_support=bool(data.get("rigid_support")))


def _build(data: dict[str, Any], units: UnitSystem) -> ShearTab:
    r = _Reader(units)
    T = Kind.THICKNESS
    configuration = data.get("configuration") or "conventional"
    if configuration not in CONFIGURATIONS:
        raise ValueError(f"configuración desconocida: {configuration}")
    kind = data.get("support_kind") or "column_flange"
    if kind not in SUPPORTS:
        raise ValueError(f"apoyo desconocido: {kind}")
    beam_row, beam = _shape(data.get("beam", ""), data.get("beam_grade") or "ASTM A992",
                            "la viga")
    if kind == "hss_column":
        if configuration not in (*HSS_SEATS, *HSS_WELDED):
            raise ValueError("sobre una columna HSS se calculan la placa simple "
                             "convencional, la placa pasante, uno o dos ángulos soldados y "
                             "los asientos soldados")
        _, support = _hss_shape(data.get("support", ""),
                                          data.get("support_grade") or "")
    else:
        if configuration in HSS_ONLY:
            raise ValueError("la placa pasante y el ángulo soldado van en una columna HSS")
        _, support = _shape(data.get("support", ""),
                                      data.get("support_grade") or "ASTM A992",
                                      "el apoyo")
    p = data.get("plate") or {}
    b = data.get("bolts") or {}
    grade = p.get("grade") or "ASTM A572 Gr. 50"
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    bolt_grade = b.get("grade") or "ASTM F3125 Gr. A325"
    if bolt_grade not in BOLTS:
        raise ValueError(f"grado de perno desconocido: {bolt_grade}")
    electrode = data.get("electrode") or "E70XX"
    if electrode not in ELECTRODES:
        raise ValueError(f"electrodo desconocido: {electrode}")
    hole = HoleType(b.get("hole") or "STD")
    if hole not in (HoleType.STANDARD, HoleType.SHORT_SLOT):
        raise ValueError("la conexión usa agujeros estándar (STD) o de ranura corta "
                         "horizontal (SSL)")
    bolt = BoltSpec(diameter=r.need(b, "diameter", "el diámetro de los pernos"),
                    grade=bolt_grade, threads=Threads(b.get("threads") or "N"), hole=hole)
    rows = int(b.get("rows") or 0)
    if rows < 1:
        raise ValueError("falta el número de pernos por línea")
    lines = int(p.get("lines") or 1) if configuration == "extended" else 1
    if lines not in (1, 2):
        raise ValueError("la placa extendida lleva 1 o 2 líneas de pernos")
    beam_end = data.get("beam_end") or {}
    setback = r.q(beam_end.get("setback"), Kind.LENGTH, 0.5 * INCH)
    if configuration in SEATS:
        return _seat_connection(data, r, configuration, kind, beam_row, beam, support, bolt,
                                rows, setback, electrode)
    if configuration == "bent_plate":
        return _bent_plate_connection(data, r, kind, beam_row, beam, support, bolt, rows,
                                      setback, electrode)
    plate_steel = STEELS[grade]
    angled = configuration in ("double_angle", "single_angle")
    if angled:
        p = data.get("angles") or {}
    face = (data.get("hss_face") or "B") if kind == "hss_column" else "B"
    wall = _face_wall(support, face) if kind == "hss_column" else None
    ep = configuration == "end_plate"
    if ep:  # the beam is welded to the plate: its end sits on the plate
        setback = r.need(p, "thickness", "el espesor de la placa", T)
    common = dict(
        bolt=bolt, rows=rows, spacing=r.need(b, "spacing", "la separación entre pernos")
        if rows > 1 else r.q(b.get("spacing"), Kind.LENGTH, 0.0),
        length=r.need(p, "length", "el largo de la placa"),
        thickness=r.need(p, "thickness", "el espesor de la placa", T)
        if not angled else 0.0,
        lev=r.need(p, "lev", "la distancia vertical al borde l_ev"),
        leh=r.need(p, "leh", "la distancia horizontal al borde l_eh")
        if not angled and configuration != "end_plate" else 0.0,
        a=r.need(p, "a", "la distancia a del apoyo a la línea de pernos")
        if not angled and configuration != "end_plate" else 0.0,
        plate_Fy=plate_steel.Fy, plate_Fu=plate_steel.Fu,
        beam_tw=beam.tw, beam_Fu=beam.material.Fu,
        weld=r.need(p, "weld", "el tamaño de la soldadura", T)
        if not angled else 0.0,
        support_t=support.tf if kind == "column_flange" else support.tw,
        support_Fu=support.material.Fu,
        deformation_considered=bool(data.get("deformation_considered", True)))
    if angled:
        common["a"] = _angle_legs(p)[0] - r.need(p, "leh_beam", "l_eh del ala en la viga")
    common["beam_leh"] = common["a"] - setback
    if common["beam_leh"] <= 0 and not ep:
        raise ValueError("la línea de pernos queda fuera de la viga: a debe ser mayor que la "
                         "separación de la viga al apoyo")
    angle, legs, width = "", (0.0, 0.0), 0.0
    if ep:
        element, width = _end_plate(p, r, common)
        stype = ShearType.END_PLATE
    elif angled:
        element, angle, legs = _double_angle(data, r, bolt, rows, common, beam, support, kind,
                                             wall)
        stype = ShearType.DOUBLE_ANGLE
    elif configuration == "extended":
        gage = r.need(p, "gage", "el gramil entre líneas") if lines == 2 else 0.0
        element: SinglePlate | ExtendedSinglePlate = ExtendedSinglePlate(
            lines=lines, gage=gage, **common)
        stype = ShearType.EXTENDED_SINGLE_PLATE
    else:
        element = SinglePlate(**common, hss=wall, through=configuration == "through_plate",
                              FEXX=ELECTRODES[electrode].FEXX)
        stype = ShearType.SINGLE_PLATE
    top_bolt = r.need(b, "top", "la distancia del borde superior de la viga al primer perno")
    cope = _cope(beam_end, r)
    coped = None
    if cope is not None:
        coped = CopedBeam(
            d=beam.d, tw=beam.tw, bf=beam.bf, tf=beam.tf, Fy=beam.material.Fy,
            Fu=beam.material.Fu, c=cope.length, dc=cope.top, dc_bottom=cope.bottom,
            setback=setback, rows=0 if ep else rows, lines=lines, spacing=common["spacing"],
            lev=top_bolt - cope.top, leh=common["beam_leh"], gage=getattr(element, "gage", 0.0),
            hole=_hole_net(bolt), underrun=UNDERRUN)
    da = angled and element.support_weld <= 0
    conn = ShearConnection(
        type=stype, element=element, beam=beam, support=support,
        support_element="flange" if kind == "column_flange" else "web", cope=coped,
        axial_beam=AxialBeam(d=beam.d, tf=beam.tf, Ag=beam_row["A"], Fy=beam.material.Fy),
        beam_leh=None if ep else common["beam_leh"],
        gage=2 * (legs[1] - element.leh_support) + beam.tw if da else 0.0,
        outstanding_leg=legs[1] if da else 0.0)
    return ShearTab(
        conn=conn, configuration=configuration, support_kind=kind, beam=beam,
        beam_Ix=beam_row["Ix"], beam_A=beam_row["A"], support=support, setback=setback,
        top_bolt=top_bolt, top_offset=r.q(beam_end.get("top_offset"), Kind.LENGTH, 0.0),
        cope=cope, electrode=electrode, angle=angle, legs=legs, width=width, hss_face=face,
        **_rotation(data, r))


def _face_wall(support: HSSShape, face: str) -> HSSWall:
    """The loaded wall of an HSS column, without the forces of the column."""
    if face not in HSS_FACES:
        raise ValueError(f"cara de la columna HSS desconocida: {face}")
    B, H = (support.bf, support.d) if face == "B" else (support.d, support.bf)
    m = support.material
    return HSSWall(label=support.name, B=B, H=H, t=support.t, Fy=m.Fy, Fu=m.Fu)


def _cope(beam_end: dict[str, Any], r: _Reader) -> Cope | None:
    c = beam_end.get("cope")
    if not c:
        return None
    cope = Cope(r.need(c, "length", "el largo del destaje"),
                r.q(c.get("top"), Kind.LENGTH, 0.0), r.q(c.get("bottom"), Kind.LENGTH, 0.0))
    if cope.top <= 0 and cope.bottom <= 0:
        raise ValueError("el destaje necesita una profundidad arriba o abajo")
    if cope.top <= 0:
        raise ValueError("solo se calcula el destaje superior, o superior e inferior "
                         "(OpenConex no tiene el destaje solo inferior)")
    return cope


def _rotation(data: dict[str, Any], r: _Reader) -> dict[str, Any]:
    """span, target and drift of the rotation block."""
    rot = data.get("rotation") or {}
    target = _ratio(rot.get("target"), "el giro objetivo") or DEFAULT_ROTATION
    drift = None
    if rot.get("drift_check"):
        drift = _ratio(rot.get("drift"), "la deriva de diseño")
        if drift <= 0:
            raise ValueError("falta la deriva de piso de diseño (por ejemplo 0.02 o 2 %)")
    return {"span": r.q(rot.get("span"), Kind.LENGTH, 0.0), "target": target, "drift": drift}


def _bent_plate_connection(data: dict[str, Any], r: _Reader, kind: str, beam_row,
                           beam: IShape, support: IShape, bolt: BoltSpec, rows: int,
                           setback: float, electrode: str) -> ShearTab:
    """Skewed double bent plate (Manual Part 10, Design Example II.A-10): two bent
    plates welded to the faces of the beam web and bolted to the support, the skew
    taken by the bends. The reaction splits between the two bolt rows by statics: plate
    A takes R e_B/g, e_B the load line to row B and g the distance between the rows."""
    T, L = Kind.THICKNESS, Kind.LENGTH
    p = data.get("bent_plate") or {}
    grade = p.get("grade") or "ASTM A36"
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    skew = _text(p.get("skew"))
    try:
        angle = parse_skew(skew)
    except ValueError as exc:
        raise ValueError(f"esviaje no válido: {skew!r} (escriba 6:12 o 26.6deg)") from exc
    if not 0 < angle < math.radians(60):
        raise ValueError("el esviaje debe estar entre 0 y 60°")
    g = r.need(p, "row_distance", "la distancia g entre las dos filas de pernos")
    e_b = r.need(p, "load_offset", "la distancia e_B de la línea de carga a la fila B")
    if not 0 < e_b < g:
        raise ValueError("la línea de carga debe quedar entre las dos filas de pernos "
                         "(0 < e_B < g)")
    steel = STEELS[grade]
    support_t = support.tf if kind == "column_flange" else support.tw
    b = data.get("bolts") or {}
    common = dict(
        thickness=r.need(p, "thickness", "el espesor de las placas", T),
        plate_Fy=steel.Fy, plate_Fu=steel.Fu,
        length=r.need(p, "length", "el largo de las placas"), rows=rows,
        spacing=r.need(b, "spacing", "la separación entre pernos") if rows > 1 else 0.0,
        lev=r.need(p, "lev", "la distancia vertical al borde l_ev"),
        leh=r.need(p, "leh", "la distancia horizontal al borde l_eh"), bolt=bolt,
        weld=r.need(p, "weld", "el tamaño de la soldadura", T),
        weld_return=r.q(p.get("weld_return"), L, 0.0),
        weld_offset=r.need(p, "weld_offset", "la distancia de la soldadura a la línea de "
                                             "carga"),
        FEXX=ELECTRODES[electrode].FEXX, beam_tw=beam.tw, beam_Fu=beam.material.Fu,
        support_t=support_t, support_Fu=support.material.Fu,
        bend_radius=r.q(p.get("bend_radius"), L, 0.0),
        deformation_considered=bool(data.get("deformation_considered", True)))
    plates = {}
    for side in ("a", "b"):
        plates[side] = BentPlate(
            width=r.need(p, f"plate_{side}_width", f"el ancho de la placa {side.upper()}"),
            leg_beam=r.need(p, f"plate_{side}_leg", f"el ala en la viga de la placa "
                                                    f"{side.upper()}"), **common)
    element = SkewedBentPlate(plate_a=plates["a"], plate_b=plates["b"], share_a=e_b / g,
                              skew=skew, row_distance=g, load_offset=e_b)
    beam_end = data.get("beam_end") or {}
    cope = _cope(beam_end, r)
    coped = None
    if cope is not None:
        coped = CopedBeam(
            d=beam.d, tw=beam.tw, bf=beam.bf, tf=beam.tf, Fy=beam.material.Fy,
            Fu=beam.material.Fu, c=cope.length, dc=cope.top, dc_bottom=cope.bottom,
            setback=setback, rows=0, hole=_hole_net(bolt), underrun=UNDERRUN)
    conn = ShearConnection(type=ShearType.SKEWED_BENT_PLATE, element=element, beam=beam,
                           support=support,
                           support_element="flange" if kind == "column_flange" else "web",
                           cope=coped)
    return ShearTab(
        conn=conn, configuration="bent_plate", support_kind=kind, beam=beam,
        beam_Ix=beam_row["Ix"], beam_A=beam_row["A"], support=support, setback=setback,
        top_bolt=r.need(b, "top", "la distancia del borde superior de la viga al primer "
                                  "perno"),
        top_offset=r.q(beam_end.get("top_offset"), L, 0.0), cope=cope, electrode=electrode,
        skew=angle, **_rotation(data, r))


def _seat_connection(data: dict[str, Any], r: _Reader, configuration: str, kind: str,
                     beam_row, beam: IShape, support: IShape, bolt: BoltSpec, rows: int,
                     setback: float, electrode: str) -> ShearTab:
    """Seated connections: the beam bottom flange bears on a seat angle bolted or welded
    to the column (``seated``) or on a seat plate over a welded stiffener
    (``stiffened_seat``); a stability angle on the top flange keeps the beam upright."""
    if kind == "girder":
        raise ValueError("los asientos se calculan sobre el ala o el alma de una columna")
    T, L = Kind.THICKNESS, Kind.LENGTH
    support_t = support.tf if kind == "column_flange" else support.tw
    face = (data.get("hss_face") or "B") if kind == "hss_column" else "B"
    wall = _face_wall(support, face) if kind == "hss_column" else None
    top = data.get("top_angle") or {}
    top_row = _angle(top) if top.get("size") else None
    top_leg = min(float(top_row["d"]), float(top_row["b"])) if top_row else TOP_ANGLE_LEG
    top_args = dict(
        top_angle_leg=top_leg,
        top_angle_thickness=float(top_row["t"]) if top_row else TOP_ANGLE_THICKNESS,
        top_angle_length=r.q(top.get("length"), L, TOP_ANGLE_LENGTH),
        top_angle_bolts=int(top.get("bolts") or TOP_ANGLE_BOLTS),
        top_angle_weld=r.q(top.get("weld"), T, TOP_ANGLE_WELD))
    beam_args = dict(beam_d=beam.d, beam_tw=beam.tw, beam_tf=beam.tf, beam_kdes=beam.k_des,
                     beam_Fy=beam.material.Fy, support_t=support_t,
                     support_Fu=support.material.Fu, FEXX=ELECTRODES[electrode].FEXX)
    angle, legs, width = "", (0.0, 0.0), 0.0
    if configuration == "seated":
        p = data.get("seat") or {}
        grade = p.get("grade") or "ASTM A36"
        if grade not in STEELS:
            raise ValueError(f"acero desconocido: {grade}")
        row = _angle(p)
        short, long_ = sorted((float(row["d"]), float(row["b"])))
        legs = (short, long_) if (p.get("osl") or "short") == "short" else (long_, short)
        weld = r.q(p.get("weld"), T, 0.0)
        if weld <= 0 and wall is not None:
            raise ValueError("sobre una columna HSS el ángulo de asiento va soldado: "
                             "indique el filete al apoyo")
        if weld <= 0 and rows not in (1, 2):
            raise ValueError("el asiento apernado lleva 1 o 2 filas de dos pernos")
        element: SeatedAngle | StiffenedSeat = SeatedAngle(
            length=r.need(p, "length", "el largo del ángulo de asiento"),
            thickness=float(row["t"]), leg=legs[0], Fy=STEELS[grade].Fy, bolt=bolt,
            bolts=2 * rows, angle_Fu=STEELS[grade].Fu, setback=setback + UNDERRUN,
            support_weld=weld, vertical_leg=legs[1], hss=wall, **beam_args, **top_args)
        stype, angle = ShearType.SEATED, row.label
        width = r.need(p, "gage", "el gramil de los pernos del asiento") if weld <= 0 else 0.0
    elif configuration == "bolted_stiffened_seat":
        p = data.get("stiffener_angles") or {}
        grade = p.get("grade") or "ASTM A572 Gr. 50"
        if grade not in STEELS:
            raise ValueError(f"acero desconocido: {grade}")
        row = _angle(p)
        short, long_ = sorted((float(row["d"]), float(row["b"])))
        osl, vertical = (long_, short) if (p.get("osl") or "long") == "long" else (short, long_)
        gage = r.need(p, "gage", "el gramil del talón a los pernos de los ángulos")
        if not 0 < gage < vertical:
            raise ValueError("el gramil de los ángulos rigidizadores debe caber en su ala "
                             "vertical")
        if rows < 1:
            raise ValueError("falta el número de pernos de cada ángulo")
        top_args["top_angle_weld"] = 0.0
        element = StiffenedSeat(
            width=osl, length=r.need(p, "length", "el largo de los ángulos rigidizadores"),
            thickness=float(row["t"]), stiffener_Fy=STEELS[grade].Fy, weld=0.0,
            setback=setback, underrun=UNDERRUN, stiffener="angles", bolt=bolt,
            bolts_per_row=rows, bolt_spacing=r.q((data.get("bolts") or {}).get("spacing"),
                                                 L, 0.0),
            bolt_top=r.need(data.get("bolts") or {}, "top",
                            "el primer perno desde el tope de los ángulos"),
            angle_leg=vertical, angle_gage=gage, stiffener_Fu=STEELS[grade].Fu,
            on_web=kind == "column_web",
            web_support=support.name if kind == "column_web" else "",
            beam_bolts=r.q(p.get("beam_bolts"), L, 0.0),
            seat_plate_width=r.q(p.get("seat_plate_width"), L, 2 * vertical),
            seat_plate_thickness=r.q(p.get("seat_plate_thickness"), T, SEAT_PLATE_THICKNESS),
            **beam_args, **top_args)
        stype, angle = ShearType.STIFFENED_SEAT, row.label
        legs = (element.width, element.length)
    else:
        p = data.get("stiffener") or {}
        grade = p.get("grade") or "ASTM A572 Gr. 50"
        if grade not in STEELS:
            raise ValueError(f"acero desconocido: {grade}")
        top_args.pop("top_angle_bolts")
        if wall is not None and p.get("two_sided"):
            raise ValueError("sobre una columna HSS el asiento rigidizado va en una sola "
                             "cara")
        element = StiffenedSeat(
            width=r.need(p, "width", "el ancho W del rigidizador"),
            length=r.need(p, "length", "el largo l del rigidizador"),
            thickness=r.need(p, "thickness", "el espesor del rigidizador", T),
            stiffener_Fy=STEELS[grade].Fy, weld=r.need(p, "weld", "la soldadura del "
                                                       "rigidizador", T),
            two_sided=bool(p.get("two_sided")), setback=setback, underrun=UNDERRUN,
            seat_plate_width=r.q(p.get("seat_plate_width"), L, 0.0),
            seat_plate_thickness=r.q(p.get("seat_plate_thickness"), T, SEAT_PLATE_THICKNESS),
            seat_plate_weld=r.q(p.get("seat_plate_weld"), T, SEAT_PLATE_WELD),
            web_support=support.name if kind == "column_web" else "",
            beam_bolts=r.q(p.get("beam_bolts"), L, 0.0), bolt=bolt,
            top_angle_bolts=0, hss=wall, **beam_args, **top_args)
        stype = ShearType.STIFFENED_SEAT
        legs = (element.width, element.length)
    beam_end = data.get("beam_end") or {}
    cope = _cope(beam_end, r)
    coped = None
    if cope is not None:
        coped = CopedBeam(
            d=beam.d, tw=beam.tw, bf=beam.bf, tf=beam.tf, Fy=beam.material.Fy,
            Fu=beam.material.Fu, c=cope.length, dc=cope.top, dc_bottom=cope.bottom,
            setback=setback, rows=0, hole=_hole_net(bolt), underrun=UNDERRUN)
    conn = ShearConnection(type=stype, element=element, beam=beam, support=support,
                           support_element="flange" if kind == "column_flange" else "web",
                           cope=coped)
    b = data.get("bolts") or {}
    return ShearTab(
        conn=conn, configuration=configuration, support_kind=kind, beam=beam,
        beam_Ix=beam_row["Ix"], beam_A=beam_row["A"], support=support, setback=setback,
        top_bolt=r.q(b.get("top"), L, 0.0)
        if configuration in ("seated", "bolted_stiffened_seat") else 0.0,
        top_offset=0.0, cope=cope, electrode=electrode, angle=angle, legs=legs, width=width,
        top_angle=top_row.label if top_row else "",
        bolt_spacing=r.q(b.get("spacing"), L, 0.0) if rows > 1 else 0.0, hss_face=face,
        **_rotation(data, r))


def _end_plate(p: dict[str, Any], r: _Reader, common: dict[str, Any]) -> tuple[EndPlate, float]:
    """The shear end plate: two vertical bolt lines at gage ``g`` centred on the beam
    web, l_eh = (width - g)/2 to the side edges; fillet welds on both sides of the beam
    web over the plate length."""
    width = r.need(p, "width", "el ancho de la placa")
    gage = r.need(p, "gage", "el gramil entre las dos líneas de pernos")
    if gage >= width:
        raise ValueError("el gramil debe ser menor que el ancho de la placa")
    keys = ("bolt", "rows", "spacing", "length", "thickness", "lev", "plate_Fy",
            "plate_Fu", "weld", "beam_tw", "beam_Fu", "support_t", "support_Fu",
            "deformation_considered")
    element = EndPlate(leh=(width - gage) / 2, **{k: common[k] for k in keys})
    return element, width


def _angle_legs(block: dict[str, Any]) -> tuple[float, float]:
    """(leg on the beam web, leg on the support) of the angles of ``block``."""
    row = _angle(block)
    short, long_ = sorted((float(row["d"]), float(row["b"])))
    return (long_, short) if (block.get("osl") or "short") == "short" else (short, long_)


def _angle(block: dict[str, Any]):
    name = block.get("size") or ""
    try:
        row = aisc_shapes().get(name)
    except Exception as exc:
        raise ValueError(f"ángulo no válido: {name}{why(name)}") from exc
    if row.type != "L":
        raise ValueError(f"los ángulos deben ser perfiles L: {name}")
    return row


def _double_angle(data: dict[str, Any], r: _Reader, bolt: BoltSpec, rows: int,
                  common: dict[str, Any], beam: IShape, support: IShape,
                  kind: str, wall: HSSWall | None = None
                  ) -> tuple[DoubleAngle, str, tuple[float, float]]:
    """The angles of the connection, bolted to the beam web (double shear with two) and to
    the support (single shear); on an HSS column (``wall``) welded to it."""
    p = data.get("angles") or {}
    grade = p.get("grade") or "ASTM A572 Gr. 50"
    if grade not in STEELS:
        raise ValueError(f"acero desconocido: {grade}")
    row = _angle(p)
    legs = _angle_legs(p)
    steel = STEELS[grade]
    welded: dict[str, Any] = {}
    if wall is not None:
        single = data.get("configuration") == "single_angle"
        corner = "" if single else _text(p.get("corner"))
        if corner not in CORNER_WELDS:
            raise ValueError(f"soldadura del ángulo desconocida: {corner}")
        weld = (0.25 * INCH if corner else
                r.need(p, "weld", "el filete de los ángulos a la columna HSS", Kind.THICKNESS))
        welded = dict(support_weld=weld, support_leg=legs[1], hss=wall, flare_process=corner,
                      weld_e=common["a"] if corner else legs[1], single=single,
                      bolt_e=common["a"], FEXX=ELECTRODES[data.get("electrode")
                                                          or "E70XX"].FEXX)
    element = DoubleAngle(
        bolt=bolt, rows=rows, spacing=common["spacing"], length=common["length"],
        thickness=float(row["t"]), lev=common["lev"],
        leh_beam=r.need(p, "leh_beam", "l_eh del ala en la viga"),
        leh_support=0.0 if welded else r.need(p, "leh_support", "l_eh del ala en el apoyo"),
        angle_Fy=steel.Fy, angle_Fu=steel.Fu, beam_tw=beam.tw, beam_Fu=beam.material.Fu,
        support_t=support.tf if kind == "column_flange" else support.tw,
        support_Fu=support.material.Fu,
        deformation_considered=common["deformation_considered"], **welded)
    return element, row.label, legs


# -- geometry -----------------------------------------------------------------------------
def _limit(key: str, clause: str, symbol: str, expression: str, demand: float,
           capacity: float, kind: Kind = Kind.LENGTH, label: str = "",
           **values) -> CheckResult:
    """A geometric limit as a check: the ratio is required/provided (or value/limit)."""
    c = Calc(Method.LRFD, GEOMETRY_COMBO)
    c.step(symbol, expression, capacity, kind, clause, **values)
    if label:
        c.step(label, "", demand, kind, clause)
    return c.result(key, clause, demand, capacity, kind)


def geometry_checks(st: ShearTab) -> list[CheckResult]:
    """Load-independent limits of the configuration and of the support.

    * Conventional configuration (Manual Part 10, Table 10-9): 2 to 12 bolts in one
      vertical line, a ≤ 3½ in., beam web edge distance ≥ 2d (the plate edge
      distance and the thickness limit are checked by OpenConex).
    * The plate between the fillets of the beam (or below the cope).
    * Column web: the beam flange between the column flanges (T distance).
    * Girder: the cope clears the girder flange and its fillet when the tops are flush.
    The support checks are geometric conditions of the program, not AISC clauses.
    """
    if st.seat:
        return _seat_limits(st)
    p, beam = st.plate, st.beam
    d = st.bolt.diameter
    out: list[CheckResult] = []
    L = Kind.LENGTH
    if st.bent_plate:
        pass  # its limits are those of OpenConex (weld, plate thickness) and the fit below
    elif st.double_angle:
        out += _double_angle_limits(st)
    elif st.end_plate:
        out += _end_plate_limits(st)
    elif not st.extended:
        clause = f"{MANUAL}, tabla 10-9 (configuración convencional)"
        out.append(_limit("shear_tab.rows_max", clause, "n_{max}", "12", p.rows, 12,
                          Kind.DIMENSIONLESS))
        out.append(_limit("shear_tab.rows_min", clause, "n", "", 2, p.rows,
                          Kind.DIMENSIONLESS, label="n_{min}"))
        out.append(_limit("shear_tab.a_max", clause, "a_{max}", "3 1/2 in", st.a, 3.5 * INCH,
                          L))
        out.append(_limit("shear_tab.spacing", clause, "s_{max}", "3 in", p.spacing,
                          3 * INCH, L, label="s"))
        out.append(table_10_9_thickness(st))
        out.append(_limit("shear_tab.beam_leh", clause, "l_{eh,viga}",
                          "a - setback - 1/4 in", 2 * d, st.beam_leh - UNDERRUN, L,
                          label="2d"))
    # the plate between the beam fillets (k_des) or within the coped web
    top_edge = st.cope.top if st.cope and st.cope.top > 0 else beam.k_des
    bottom_edge = beam.d - (st.cope.bottom if st.cope and st.cope.bottom > 0 else beam.k_des)
    clause = "Geometría: la placa dentro del alma recta de la viga (condición del programa)"
    out.append(_limit("shear_tab.plate_fit_top", clause, "z_{placa}",
                      "borde superior de la placa desde el tope de la viga", top_edge,
                      st.plate_top, L, label="k_{des}\\ o\\ d_c"))
    out.append(_limit("shear_tab.plate_fit_bottom", clause, "d - k_{des}",
                      "límite inferior del alma recta", st.plate_bottom, bottom_edge, L,
                      label="z_{inf,placa}"))
    sup = st.support
    if st.support_kind == "column_web":
        T = sup.d - 2 * sup.k_des
        out.append(_limit("shear_tab.fit_between_flanges",
                          "Geometría: la viga entra entre las alas de la columna "
                          "(condición del programa)", "T", "d_c - 2 k_{des,c}", beam.bf, T, L,
                          label="b_{f,viga}"))
    if st.support_kind == "girder":
        clause = ("Geometría: el destaje libra el ala de la viga principal con los topes "
                  "a nivel más 1/2 in de holgura (condición del programa)")
        need_dc = sup.k_des - st.top_offset
        if need_dc > 0:
            have_dc = st.cope.top if st.cope else 0.0
            have_c = st.cope.length if st.cope else 0.0
            out.append(_limit("shear_tab.cope_depth", clause, "d_c", "", need_dc, have_dc, L,
                              label="k_{des,principal} - desnivel"))
            need_c = (sup.bf - sup.tw) / 2 - st.setback + 0.5 * INCH
            out.append(_limit("shear_tab.cope_length", clause, "c", "", need_c, have_c, L,
                              label="(b_f - t_w)/2 - setback + 1/2 in"))
    return out


def _double_angle_limits(st: ShearTab) -> list[CheckResult]:
    """Double angle (Manual Part 10, all-bolted double angles): the angles at least half
    the T dimension of the beam for stability during erection, at most 5/8 in. thick
    so they bend and give the end rotation, and the two support bolt lines on the
    support flange or web."""
    p, beam, sup = st.plate, st.beam, st.support
    L = Kind.LENGTH
    clause = f"{MANUAL} (ángulo doble)"
    T = beam.d - 2 * beam.k_des
    out = [_limit("shear_tab.angle_length_min", clause, "T/2", "(d - 2 k_{des})/2",
                  T / 2, p.length, L, label="l"),
           _limit("shear_tab.angle_thickness_max", clause, "t_{max}", "5/8 in", p.thickness,
                  5 / 8 * INCH, Kind.THICKNESS, label="t")]
    if st.single_angle:  # Manual p. 10-59: 3/8 in. up to 7/8 in. bolts, 1/2 in. for 1 in.
        need = (3 / 8 if p.bolt.diameter <= 0.9 * INCH else 0.5) * INCH
        out.append(_limit("shear_tab.angle_thickness_min", MANUAL, "t", "",
                          need, p.thickness, Kind.THICKNESS, label="t_{min}"))
    if st.support_kind == "column_flange":
        out.append(_limit("shear_tab.support_gage_fit",
                          "Geometría: las dos líneas de pernos del apoyo dentro del ala de la "
                          "columna (condición del programa)", "b_f", "", st.support_gage,
                          sup.bf, L, label="g_{apoyo}"))
    return out


def _end_plate_limits(st: ShearTab) -> list[CheckResult]:
    """Shear end plate (Manual Part 10): the plate at least half the T dimension of the
    beam, 1/4 to 3/8 in. thick so it bends and gives the end rotation, the gage between
    3 1/2 and 5 1/2 in., and the plate on the support flange or between the flanges of a
    column web."""
    p, beam, sup = st.plate, st.beam, st.support
    L, Th = Kind.LENGTH, Kind.THICKNESS
    clause = f"{MANUAL} (placa de extremo a corte)"
    T = beam.d - 2 * beam.k_des
    g = st.support_gage
    out = [_limit("shear_tab.plate_length_min", clause, "T/2", "(d - 2 k_{des})/2",
                  T / 2, p.length, L, label="l"),
           _limit("shear_tab.plate_thickness_max", clause, "t_{max}", "3/8 in",
                  p.thickness, 3 / 8 * INCH, Th, label="t_p"),
           _limit("shear_tab.plate_thickness_min", clause, "t_p", "", 0.25 * INCH,
                  p.thickness, Th, label="t_{min} = 1/4 in"),
           _limit("shear_tab.gage_max", clause, "g_{max}", "5 1/2 in", g, 5.5 * INCH, L,
                  label="g"),
           _limit("shear_tab.gage_min", clause, "g", "", 3.5 * INCH, g, L,
                  label="g_{min} = 3 1/2 in")]
    fit = "Geometría: la placa de extremo sobre el apoyo (condición del programa)"
    if st.support_kind == "column_flange":
        out.append(_limit("shear_tab.plate_width_fit", fit, "b_f", "", st.width, sup.bf, L,
                          label="b_p"))
    elif st.support_kind == "column_web":
        out.append(_limit("shear_tab.plate_width_fit", fit, "T_c", "d_c - 2 k_{des,c}",
                          st.width, sup.d - 2 * sup.k_des, L, label="b_p"))
    return out


def _seat_limits(st: ShearTab) -> list[CheckResult]:
    """Seats: the seat on the column flange or between the column flanges, and the beam
    between the flanges when it frames to the web (conditions of the program; the
    limit states of the seat are those of OpenConex)."""
    beam, sup = st.beam, st.support
    L = Kind.LENGTH
    out = []
    if st.configuration == "seated":
        across, label = st.plate.length, "L_{asiento}"  # type: ignore[union-attr]
    elif st.angle_stiffener:
        across = max(seat_plate_width(st.plate), 2 * st.plate.angle_leg)  # type: ignore
        label = r"b_{asiento}"
    else:
        across, label = seat_plate_width(st.plate), r"b_{placa\ de\ asiento}"  # type: ignore
    fit = "Geometría: el asiento sobre el apoyo (condición del programa)"
    if st.hss:
        wall = hss_wall(st)
        out.append(_limit("shear_tab.seat_width_fit", fit, "B", "cara de la HSS", across,
                          wall.B, L, label=label))  # type: ignore[union-attr]
    elif st.support_kind == "column_flange":
        out.append(_limit("shear_tab.seat_width_fit", fit, "b_f", "", across, sup.bf, L,
                          label=label))
    else:
        T = sup.d - 2 * sup.k_des
        out.append(_limit("shear_tab.seat_width_fit", fit, "T_c", "d_c - 2 k_{des,c}",
                          across, T, L, label=label))
        out.append(_limit("shear_tab.fit_between_flanges",
                          "Geometría: la viga entra entre las alas de la columna "
                          "(condición del programa)", "T", "d_c - 2 k_{des,c}", beam.bf, T, L,
                          label="b_{f,viga}"))
    return out


# -- Manual Table 10-9 -------------------------------------------------------------------
TABLE_10_9 = f"{MANUAL}, tabla 10-9"


def table_10_9(rows: int, hole: HoleType, diameter: float) -> tuple[str, float | None]:
    """Eccentricity rule and maximum thickness of the plate or beam web for ``rows``
    bolts in one vertical line (Manual Table 10-9): ``("a/2" | "a", t_max or None)``.

    * 2 to 5 bolts: e = a/2; short slots need no limit, standard holes d/2 + 1/16 in.
    * 6 to 12 bolts: short slots e = a/2 and d/2 + 1/16 in.; standard holes e = a and
      d/2 - 1/16 in.
    """
    z = INCH / 16
    if rows <= 5:
        return "a/2", (None if hole is HoleType.SHORT_SLOT else diameter / 2 + z)
    if hole is HoleType.SHORT_SLOT:
        return "a/2", diameter / 2 + z
    return "a", diameter / 2 - z


def _table_text(rows: int, hole: HoleType) -> str:
    kind = "ranura corta horizontal" if hole is HoleType.SHORT_SLOT else "agujero estándar"
    return f"{'2 a 5' if rows <= 5 else '6 a 12'} pernos, {kind}"


def table_10_9_thickness(st: ShearTab) -> CheckResult:
    """Conventional plate: the plate or the beam web meets the thickness of Table 10-9."""
    p = st.plate
    _, t_max = table_10_9(p.rows, p.bolt.hole, p.bolt.diameter)
    c = Calc(Method.LRFD, GEOMETRY_COMBO)
    t = c.step(r"\min(t_p, t_w)", "", min(p.thickness, p.beam_tw), Kind.THICKNESS,
               TABLE_10_9)
    clause = f"{TABLE_10_9} ({_table_text(p.rows, p.bolt.hole)})"
    if t_max is None:
        c.step(r"t_{max}", "sin límite", 0.0, Kind.THICKNESS, clause)
        return c.result("shear_tab.max_thickness", clause, t, t, Kind.THICKNESS,
                        applicable=False)
    expr = "d/2 + 1/16 in" if t_max > p.bolt.diameter / 2 else "d/2 - 1/16 in"
    c.step(r"t_{max}", expr, t_max, Kind.THICKNESS, clause)
    return c.result("shear_tab.max_thickness", clause, t, t_max, Kind.THICKNESS)


def _bolts_e_a(sp: SinglePlate, check: CheckResult, method: Method) -> CheckResult:
    """The bolt group of OpenConex (e = a/2) redone with e = a (6 to 12 bolts in
    standard holes, Table 10-9): the bolt strengths are the same, only C changes."""
    steps = {s.symbol: s for s in check.steps}
    total = steps[r"\sum r_{n,i}"].value
    group = [(0.0, sp.spacing * i) for i in range(sp.rows)]
    yc = sp.spacing * (sp.rows - 1) / 2
    clause = f"{TABLE_10_9}; AISC 360-22 §J3.7, §J3.11"
    c = Calc(method, check.combo)
    c.step(r"\sum r_{n,i}", "", total, Kind.FORCE, "AISC 360-22 §J3.7, §J3.11")
    e = c.step("e", "a", sp.a, Kind.LENGTH,
               f"{TABLE_10_9} ({_table_text(sp.rows, sp.bolt.hole)})")
    C = c.step("C", "IC", icr_coefficient(group, (e, yc)).C,
               clause="AISC Manual 16.ª ed., Parte 7 (centro instantáneo)")
    rn = c.step(r"\frac{C}{n}\sum r_{n,i}", "", C / sp.rows * total, Kind.FORCE, clause,
                n=(sp.rows, Kind.DIMENSIONLESS))
    return c.result("single_plate.bolts", clause, check.demand, rn, Kind.FORCE)


def _extended_exception(st: ShearTab, check: CheckResult, method: Method) -> CheckResult:
    """Extended plate: t_max is not needed when the exceptions of Part 10 hold (one
    line: the plate or the beam web meets Table 10-9; two lines: both do; and the plate
    and beam web edge distances are at least 2d)."""
    p = st.plate
    d = p.bolt.diameter
    _, t_lim = table_10_9(p.rows, p.bolt.hole, d)
    beam_leh = st.beam_leh - UNDERRUN
    if p.rows > 12 or min(p.leh, beam_leh) < 2 * d:
        return check
    t = min(p.thickness, p.beam_tw) if st.lines == 1 else max(p.thickness, p.beam_tw)
    if t_lim is not None and t > t_lim + 1e-9:
        return check
    clause = f"{MANUAL}, excepción a t_max de la placa extendida; {TABLE_10_9}"
    c = Calc(method, check.combo)
    c.step(r"l_{eh}", r"\ge 2d", min(p.leh, beam_leh), Kind.LENGTH, clause,
           d=(d, Kind.LENGTH))
    sym = r"\min(t_p, t_w)" if st.lines == 1 else r"\max(t_p, t_w)"
    c.step(sym, "", t, Kind.THICKNESS, clause)
    if t_lim is None:
        c.step(r"t_{max}", "sin límite", 0.0, Kind.THICKNESS, TABLE_10_9)
        return c.result(check.id, clause, t, t, Kind.THICKNESS, applicable=False)
    c.step(r"t_{max}", "tabla 10-9", t_lim, Kind.THICKNESS, TABLE_10_9)
    return c.result(check.id, clause, t, t_lim, Kind.THICKNESS)


def apply_table_10_9(st: ShearTab, checks: list[CheckResult],
                     method: Method) -> list[CheckResult]:
    """Replace the simplifications of OpenConex by the rule of Table 10-9: the thickness
    limit goes to the geometry block, the bolt group takes e = a when the table asks
    it, and the extended plate drops t_max when the exceptions hold."""
    if st.configuration not in ("conventional", "extended", "through_plate"):
        return checks
    p = st.plate
    rule, _ = table_10_9(p.rows, p.bolt.hole, p.bolt.diameter)
    out = []
    for r in checks:
        if r.id == "single_plate.max_thickness":
            continue  # shear_tab.max_thickness, in the geometry block
        if (r.id == "single_plate.bolts" and rule == "a"
                and st.configuration != "extended"
                and any(s.symbol == "e" and s.expression == "a/2" for s in r.steps)):
            r = _bolts_e_a(p, r, method)
        if r.id == "extended_plate.max_thickness":
            r = _extended_exception(st, r, method)
        out.append(r)
    return out


def slot_increment(bolt: BoltSpec) -> float:
    """C2 of AISC 360-22 Table J3.5 for a short slot perpendicular to the edge."""
    d = bolt.diameter / INCH
    return (1 / 8 if d <= 1.0 + 1e-6 else 3 / 16) * INCH


def bolt_detailing(st: ShearTab) -> list[CheckResult]:
    """Spacing (§J3.4) and edge distances (§J3.5) in the plate and the beam web."""
    from openfemconex.detailing import bolt_layout

    p = st.plate
    points = st.bolt_points()
    if st.double_angle:
        return _double_angle_detailing(st, points)
    if st.end_plate:
        return _end_plate_detailing(st)
    if st.seat:
        return _seat_detailing(st)
    if st.bent_plate:
        return _bent_plate_detailing(st)
    # a horizontal short slot points at the plate end and the beam end: Table J3.5 adds
    # C2 to the edge distance in that direction (taken off the distance provided)
    c2 = slot_increment(p.bolt) if p.bolt.hole is HoleType.SHORT_SLOT else 0.0
    slot = " (menos C_2 de la ranura, Tabla J3.5)" if c2 else ""
    edges = [("plate_vertical", "los bordes superior e inferior de la placa", p.lev),
             ("plate_end", "el extremo de la placa" + slot, p.leh - c2),
             ("beam_web", "el extremo del alma de la viga, con 1/4 in de tolerancia de "
                          "largo" + slot, st.beam_leh - UNDERRUN - c2)]
    if st.cope is not None and st.cope.top > 0:
        edges.append(("cope", "el borde del destaje superior", st.top_bolt - st.cope.top))
    if st.cope is not None and st.cope.bottom > 0:
        last = max(z for _, z in points)
        edges.append(("cope_bottom", "el borde del destaje inferior",
                      st.beam.d - st.cope.bottom - last))
    return bolt_layout(points, p.bolt.diameter, edges)


def _double_angle_detailing(st: ShearTab, points) -> list[CheckResult]:
    """Spacing and edge distances in the beam web legs and in the support legs."""
    from openfemconex.detailing import bolt_layout

    p = st.plate
    d = p.bolt.diameter
    edges = [("plate_vertical", "los bordes superior e inferior de los ángulos", p.lev),
             ("plate_end", "el borde del ala de los ángulos en la viga", p.leh_beam),
             ("beam_web", "el extremo del alma de la viga, con 1/4 in de tolerancia de "
                          "largo", st.beam_leh - UNDERRUN)]
    if st.cope is not None and st.cope.top > 0:
        edges.append(("cope", "el borde del destaje superior", st.top_bolt - st.cope.top))
    out = bolt_layout(points, d, edges)
    if st.welded_angles:
        return out
    support = bolt_layout(st.support_bolt_points(), d,
                          [("support_end", "el borde del ala de los ángulos en el apoyo",
                            p.leh_support)])
    for r in support:
        if r.id == "detail.bolt_spacing":  # across the beam web, the gage of the support
            r = r.model_copy(update={"id": "detail.bolt_spacing_support"})
        out.append(r)
    return out


def _end_plate_detailing(st: ShearTab) -> list[CheckResult]:
    """Spacing and edge distances of the two bolt lines of the end plate."""
    from openfemconex.detailing import bolt_layout

    p = st.plate
    c2 = slot_increment(p.bolt) if p.bolt.hole is HoleType.SHORT_SLOT else 0.0
    slot = " (menos C_2 de la ranura, Tabla J3.5)" if c2 else ""
    edges = [("plate_vertical", "los bordes superior e inferior de la placa", p.lev),
             ("plate_end", "los bordes laterales de la placa" + slot, p.leh - c2)]
    return bolt_layout(st.support_bolt_points(), p.bolt.diameter, edges)


def _bent_plate_detailing(st: ShearTab) -> list[CheckResult]:
    """Spacing and edge distances of the two bolt rows in the support legs."""
    from openfemconex.detailing import bolt_layout

    p = st.plate.plate_b  # type: ignore[union-attr]
    c2 = slot_increment(p.bolt) if p.bolt.hole is HoleType.SHORT_SLOT else 0.0
    slot = " (menos C_2 de la ranura, Tabla J3.5)" if c2 else ""
    edges = [("plate_vertical", "los bordes superior e inferior de las placas", p.lev),
             ("plate_end", "el borde de las placas en el apoyo" + slot, p.leh - c2)]
    return bolt_layout(st.support_bolt_points(), p.bolt.diameter, edges)


def _seat_detailing(st: ShearTab) -> list[CheckResult]:
    """Bolted seat: spacing and edge distances in the vertical leg of the angle (a
    welded seat has no bolts)."""
    from openfemconex.detailing import bolt_layout

    if st.angle_stiffener:
        ss = st.plate
        points = st.support_bolt_points()
        top = st.beam.d + ss.seat_plate_thickness  # type: ignore[union-attr]
        last = max(z for _, z in points) - top
        edges = [("stiffener_top", "el extremo superior de los ángulos rigidizadores",
                  ss.bolt_top),  # type: ignore[union-attr]
                 ("stiffener_bottom", "el extremo inferior de los ángulos rigidizadores",
                  ss.length - last),  # type: ignore[union-attr]
                 ("stiffener_edge", "el borde del ala vertical de los ángulos",
                  ss.angle_leg - ss.angle_gage)]  # type: ignore[union-attr]
        return bolt_layout(points, ss.bolt.diameter, edges)  # type: ignore[union-attr]
    if not st.bolted_seat:
        return []
    p = st.plate
    points = st.support_bolt_points()
    last = max(z for _, z in points) - st.beam.d
    edges = [("seat_bottom", "el borde inferior del ala vertical del asiento",
              st.legs[1] - last),
             ("seat_end", "los extremos del ángulo de asiento", (p.length - st.width) / 2)]
    return bolt_layout(points, p.bolt.diameter, edges)


# -- rotation -----------------------------------------------------------------------------
@dataclass
class Rotation:
    """Rotation the connection must accommodate (the available one comes from CalculiX)."""

    span: float
    V: float
    """Largest beam reaction of the combinations."""
    beam: float
    """End rotation of the beam under V, uniform load, simply supported [rad]."""
    target: float
    """Target set in the project (default 0.03 rad)."""
    drift: float | None
    required: float
    """max(target, beam) plus the drift when checked."""


def rotation_demand(st: ShearTab, V: float) -> Rotation:
    """Beam end rotation θ = R·L² / (12 E I) of a uniformly loaded simple span with end
    reaction R = wL/2; the larger of it and the target, plus the story drift ratio
    when the drift check is on."""
    beam = V * st.span ** 2 / (12 * E_STEEL * st.beam_Ix) if st.span > 0 else 0.0
    required = max(st.target, beam) + (st.drift or 0.0)
    return Rotation(st.span, V, beam, st.target, st.drift, required)


# -- loads and checks ---------------------------------------------------------------------
@dataclass
class Combination:
    name: str
    method: Method = Method.LRFD
    V: float = 0.0
    P: float = 0.0
    Nc: float = 0.0
    """Seat on an HSS column: column axial compression (positive)."""
    Mc: float = 0.0
    """Seat on an HSS column: column moment that compresses the loaded face."""
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""


@dataclass
class ComboResult(CheckSet):
    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results, when solved (later phases)."""


@dataclass
class ShearTabResults:
    combos: list[ComboResult]
    geometry: list[CheckResult] = field(default_factory=list)
    detailing: list[CheckResult] = field(default_factory=list)
    rotation: Rotation | None = None
    blocked: str = ""
    """OpenConex refused the bolt layout (the strength checks did not run): its message.
    The detailing block says which distance is short."""
    curve: Any = None
    """The moment-rotation curve, once solved with CalculiX (later phase)."""

    @property
    def ok(self) -> bool:
        return (not self.blocked and all(r.ok for r in self.combos)
                and all(c.status.value != "ng" for c in self.geometry + self.detailing
                        + self.curve_checks()))

    def curve_checks(self) -> list[CheckResult]:
        """Rotation capacity and stiffness from the moment-rotation curve."""
        if self.curve is None:
            return []
        from openfemconex.shear_tab_fem import curve_checks

        return curve_checks(self.curve)

    def all_checks(self) -> list[CheckResult]:
        return ([c for r in self.combos for c in r.all_checks] + self.geometry
                + self.detailing + self.curve_checks())


def _kind(key: str) -> Kind:
    return Kind.MOMENT if key == "Mc" else Kind.FORCE


def case_values(data: dict[str, Any], units: UnitSystem) -> dict[str, dict[str, float]]:
    """Forces of each load case, in N."""
    r = _Reader(units)
    return {_text(c.get("name")): {k: r.q(c.get(k), _kind(k), 0.0) for k in CASE_KEYS}
            for c in data.get("cases") or []}


def combinations(data: dict[str, Any], units: UnitSystem) -> list[Combination]:
    from openfemconex.load_cases import factored, load_combinations

    values = case_values(data, units)
    out = []
    for combo in load_combinations(data.get("cases") or [], data.get("combinations"),
                                   METHODS):
        f = factored(combo, values)
        out.append(Combination(combo.name, combo.method,
                               **{k: f.get(k, 0.0) for k in CASE_KEYS},
                               factors=dict(combo.factors), source=combo.source))
    return out


def run(data: dict[str, Any], units: UnitSystem) -> ShearTabResults:
    """Analytic checks of every combination, the geometry, the bolt layout and the
    required rotation."""
    st = build(data, units)
    out = []
    blocked = ""
    for combo in combinations(data, units):
        forces = Forces(V2=combo.V, P=combo.P)
        checks: list[CheckResult] = []
        if not blocked:
            try:
                checks = apply_table_10_9(st, check_shear_connection(
                    _with_column_forces(st, combo), forces, combo.method, combo.name),
                    combo.method)
            except ValueError as exc:
                # a bolt closer than the minimum to another bolt or to an edge: report it
                # in the layout block instead of stopping (rule of every connection)
                if not str(exc).startswith("Geometría de pernos"):
                    raise
                blocked = str(exc)
        out.append(ComboResult(combo, checks))
    V = max((abs(r.combo.V) for r in out), default=0.0)
    return ShearTabResults(out, geometry_checks(st), bolt_detailing(st),
                           rotation_demand(st, V), blocked)


def _in_text(name: str) -> str:
    """A name inside a sentence: its first letter in lower case, the acronyms as they are."""
    return name[:1].lower() + name[1:]



def summary(data: dict[str, Any]) -> str:
    """One line for the project tree."""
    conf = tr(CONFIGURATIONS.get(data.get("configuration") or "conventional", "?"))
    sup = _in_text(tr(SUPPORTS.get(data.get("support_kind") or "column_flange", "?")))
    return tr("{beam} a {support} ({kind}), {configuration}", beam=data.get("beam", "?"),
              support=data.get("support", "?"), kind=sup, configuration=_in_text(conf))


# -- report -------------------------------------------------------------------------------
def _threads(b: dict[str, Any]) -> str:
    return tr("incluidas" if (b.get("threads") or "N") == "N" else "excluidas")


def _support_row(data: dict[str, Any], st: ShearTab) -> list[str]:
    return ["Apoyo", f"{data.get('support')}, {data.get('support_grade')}; "
                     + _in_text(tr(SUPPORTS[st.support_kind]))]


def _beam_end_row(be: dict[str, Any], text: str = "") -> list[str]:
    return ["Extremo de la viga",
            (text or tr("separación al apoyo {setback}", setback=be.get("setback") or "1/2 in"))
            + "; " + _cope_text(be.get("cope"))]


def _drift_row(st: ShearTab) -> list[list[str]]:
    if st.drift is None:
        return []
    return [["Revisión de deriva", tr("deriva de piso de diseño {drift} (se suma al giro "
                                      "requerido)", drift=f"{st.drift:.3f}")]]


def _data_rows(data: dict[str, Any], st: ShearTab) -> list[list[str]]:
    if st.seat:
        return _seat_rows(data, st)
    if st.bent_plate:
        return _bent_plate_rows(data, st)
    p, b = data.get("plate") or {}, data.get("bolts") or {}
    be = data.get("beam_end") or {}
    hole = tr({"STD": "estándar", "SSL": "de ranura corta horizontal"}[
        st.plate.bolt.hole.value])
    if st.welded_angles:
        layout = tr("{rows} en el alma de la viga (corte simple)" if st.single_angle else
                    "{rows} en el alma de la viga (corte doble)", rows=b.get("rows"))
    elif st.double_angle:
        layout = tr("{rows} en el alma de la viga (corte doble) y 2 × {rows} en el apoyo "
                    "(corte simple)", rows=b.get("rows"))
    elif st.end_plate:
        layout = tr("{rows} × 2 líneas en el apoyo (corte simple)", rows=b.get("rows"))
    elif st.lines == 2:
        layout = tr("{rows} × {lines} líneas con gramil {gage}", rows=b.get("rows"),
                    lines=st.lines, gage=p.get("gage"))
    else:
        layout = tr("{rows} × 1 línea", rows=b.get("rows"))
    rows = [
        ["Configuración", tr(CONFIGURATIONS[st.configuration])],
        ["Viga", f"{data.get('beam')}, {data.get('beam_grade')}"],
        _support_row(data, st),
        ["Placa", f"{p.get('thickness')} × {p.get('length')}, {p.get('grade')}; "
                  f"a = {p.get('a')}, l_ev = {p.get('lev')}, l_eh = {p.get('leh')}"],
        ["Pernos", tr("{layout}, {grade} de {d} (roscas {threads}), separación {s}, agujeros "
                      "{hole}; primer perno a {top} del tope de la viga", layout=layout,
                      grade=b.get("grade"), d=b.get("diameter"), threads=_threads(b),
                      s=b.get("spacing"), hole=hole, top=b.get("top"))],
        ["Soldadura", tr("{electrode}, filete de {size} a ambos lados de la placa",
                         electrode=data.get("electrode") or "E70XX", size=p.get("weld"))],
        _beam_end_row(be),
    ]
    if st.double_angle:
        g = data.get("angles") or {}
        osl = tr("corta" if (g.get("osl") or "short") == "short" else "larga")
        rows[3] = ["Ángulos", tr("2{angle} × {length}, {grade}, ala {osl} en el apoyo; "
                                 "l_ev = {lev}, l_eh = {leh_beam} en la viga y {leh_support} "
                                 "en el apoyo", angle=st.angle, length=g.get("length"),
                                 grade=g.get("grade"), osl=osl, lev=g.get("lev"),
                                 leh_beam=g.get("leh_beam"), leh_support=g.get("leh_support"))]
        if st.welded_angles:
            rows[3] = ["Ángulos", tr("{n}{angle} × {length}, {grade}, ala {osl} soldada a la "
                                     "columna; l_ev = {lev}, l_eh = {leh_beam} en la viga",
                                     n="" if st.single_angle else "2", angle=st.angle,
                                     length=g.get("length"), grade=g.get("grade"), osl=osl,
                                     lev=g.get("lev"), leh_beam=g.get("leh_beam"))]
            electrode = data.get("electrode") or "E70XX"
            rows[5][1] = (
                tr("{electrode}, ranura acampanada de cada ángulo a la esquina del tubo "
                   "({process})", electrode=electrode,
                   process={"SMAW": "SMAW o FCAW-S", "GMAW": "GMAW o FCAW-G"}[g["corner"]])
                if st.corner_weld else
                tr("{electrode}, filete de {size} en la punta y el borde inferior del ángulo"
                   if st.single_angle else
                   "{electrode}, filete de {size} en la punta de cada ángulo",
                   electrode=electrode, size=g.get("weld")))
        else:
            del rows[5]
    if st.through:
        rows[3][0] = "Placa pasante"
        rows[5][1] = tr("{electrode}, filete de {size} a ambos lados de la placa, en las dos "
                        "caras del tubo", electrode=data.get("electrode") or "E70XX",
                        size=p.get("weld"))
    if st.end_plate:
        rows[3] = ["Placa de extremo",
                   tr("{t} × {width} × {length}, {grade}; gramil {gage}, l_ev = {lev}",
                      t=p.get("thickness"), width=p.get("width"), length=p.get("length"),
                      grade=p.get("grade"), gage=p.get("gage"), lev=p.get("lev"))]
        rows[5][1] = tr("{electrode}, filete de {size} a ambos lados del alma de la viga",
                        electrode=data.get("electrode") or "E70XX", size=p.get("weld"))
        rows[6] = _beam_end_row(be, tr("extremo soldado a la placa"))
    return rows + _drift_row(st)


def _bent_plate_rows(data: dict[str, Any], st: ShearTab) -> list[list[str]]:
    b, be = data.get("bolts") or {}, data.get("beam_end") or {}
    g = data.get("bent_plate") or {}
    sbp = st.plate
    hole = tr({"STD": "estándar", "SSL": "de ranura corta horizontal"}[st.bolt.hole.value])
    rows = [
        ["Configuración", tr(CONFIGURATIONS[st.configuration])],
        ["Viga", tr("{beam}, {grade}; esviaje {skew} ({angle}°)", beam=data.get("beam"),
                    grade=data.get("beam_grade"), skew=g.get("skew"),
                    angle=f"{math.degrees(st.skew):.1f}")],
        _support_row(data, st),
        ["Placas dobladas", tr("PL {t} × {length}, {grade}; A: ancho {a_width}, ala en la "
                               "viga {a_leg}; B: ancho {b_width}, ala en la viga {b_leg}; "
                               "l_ev = {lev}, l_eh = {leh}", t=g.get("thickness"),
                               length=g.get("length"), grade=g.get("grade"),
                               a_width=g.get("plate_a_width"), a_leg=g.get("plate_a_leg"),
                               b_width=g.get("plate_b_width"), b_leg=g.get("plate_b_leg"),
                               lev=g.get("lev"), leh=g.get("leh"))],
        ["Pernos", tr("{rows} por fila en las filas A y B, {grade} de {d} (roscas {threads}), "
                      "separación {s}, agujeros {hole}; primer perno a {top} del tope de la "
                      "viga", rows=b.get("rows"), grade=b.get("grade"), d=b.get("diameter"),
                      threads=_threads(b), s=b.get("spacing"), hole=hole, top=b.get("top"))],
        ["Reparto de la reacción", tr("filas a g = {g}, línea de carga a e_B = {e} de la fila "
                                      "B: la placa A toma {a} % y la B {b} %",
                                      g=g.get("row_distance"), e=g.get("load_offset"),
                                      a=f"{100 * sbp.share_a:.1f}",
                                      b=f"{100 * sbp.share_b:.1f}")],
        ["Soldadura", tr("{electrode}, filete de {size} en C (retornos de {ret}) al alma de "
                         "la viga, a {offset} de la línea de carga",
                         electrode=data.get("electrode") or "E70XX", size=g.get("weld"),
                         ret=g.get("weld_return") or "0", offset=g.get("weld_offset"))],
        _beam_end_row(be),
    ]
    return rows + _drift_row(st)


def _seat_rows(data: dict[str, Any], st: ShearTab) -> list[list[str]]:
    b, be = data.get("bolts") or {}, data.get("beam_end") or {}
    t = data.get("top_angle") or {}
    electrode = data.get("electrode") or "E70XX"
    rows = [
        ["Configuración", tr(CONFIGURATIONS[st.configuration])],
        ["Viga", f"{data.get('beam')}, {data.get('beam_grade')}"],
        _support_row(data, st),
    ]
    if st.configuration == "seated":
        g = data.get("seat") or {}
        osl = tr("corta" if (g.get("osl") or "short") == "short" else "larga")
        rows.append(["Ángulo de asiento", tr("{angle} × {length}, {grade}, ala {osl} "
                                             "horizontal", angle=st.angle,
                                             length=g.get("length"), grade=g.get("grade"),
                                             osl=osl)])
        if st.bolted_seat:
            rows.append(["Pernos", tr("{rows} × 2 en el ala vertical, {grade} de {d} (roscas "
                                      "{threads}), gramil {gage}, separación {s}; primera "
                                      "fila a {top} del tope del asiento", rows=st.seat_rows,
                                      grade=b.get("grade"), d=b.get("diameter"),
                                      threads=_threads(b), gage=g.get("gage"),
                                      s=b.get("spacing"), top=b.get("top"))])
        else:
            rows.append(["Soldadura", tr("{electrode}, filete de {size} en cada extremo del "
                                         "ala vertical", electrode=electrode,
                                         size=g.get("weld"))])
    else:
        g = data.get("stiffener") or {}
        two = tr("; asientos a ambos lados del alma") if g.get("two_sided") else ""
        rows += [["Rigidizador", f"PL {g.get('thickness')} × {g.get('width')} × "
                                 f"{g.get('length')}, {g.get('grade')}{two}"],
                 ["Placa de asiento", f"{g.get('seat_plate_thickness') or '3/8 in'} × "
                                      f"{g.get('seat_plate_width') or 'W + 1 in'}"],
                 ["Soldadura", tr("{electrode}, filete de {size} a ambos lados del "
                                  "rigidizador", electrode=electrode, size=g.get("weld"))]]
    rows += [["Ángulo superior", tr("{angle} × {length}, de estabilidad (no toma la "
                                    "reacción)", angle=st.top_angle or "L4X4X1/4",
                                    length=t.get("length") or "4 in")],
             _beam_end_row(be)]
    return rows + _drift_row(st)


def _cope_text(cope: dict[str, Any] | None) -> str:
    if not cope:
        return tr("sin destaje")
    if _text(cope.get("bottom")):
        return tr("destaje de {length} de largo, {top} arriba y {bottom} abajo",
                  length=cope.get("length"), top=cope.get("top") or "0",
                  bottom=cope.get("bottom"))
    return tr("destaje de {length} de largo, {top} arriba", length=cope.get("length"),
              top=cope.get("top") or "0")


def _rotation_blocks(rot: Rotation | None, curve, units: UnitSystem,
                     figure: str = "") -> list:
    """Required rotation and, once solved, the moment-rotation curve (``figure``: its
    picture)."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block, _traces_block

    if rot is None:
        return []
    rows = [
        ["Luz de la viga L", fmt(rot.span, Kind.LENGTH, units) if rot.span else "—"],
        ["Reacción máxima de las combinaciones R", fmt(rot.V, Kind.FORCE, units)],
        ["Giro del extremo de la viga θ_v = R·L²/(12 E I)",
         f"{rot.beam:.4f} rad" if rot.span else tr("— (falta la luz)")],
        ["Giro objetivo del proyecto", f"{rot.target:.4f} rad"],
    ]
    if rot.drift is not None:
        rows.append(["Deriva de piso de diseño Δ/h", f"{rot.drift:.4f} rad"])
    rows.append(["Giro requerido", f"{rot.required:.4f} rad"])
    text = (tr("La conexión debe dejar girar el extremo de la viga sin romper pernos ni "
               "tomar un momento importante. El giro requerido es el mayor del objetivo y "
               "del giro elástico de una viga simplemente apoyada con carga repartida")
            + (tr(", más la deriva de piso de diseño") if rot.drift is not None else "")
            + tr(". El giro disponible y la curva momento-giro salen del modelo CalculiX."))
    blocks: list = [("h2", "Giro requerido"), ("p", text, ""),
                    ("table", ["Dato", "Valor"], rows, {1})]
    if curve is None:
        blocks.append(("p", "Curva momento-giro: se agrega cuando la conexión se resuelve "
                            "con CalculiX.", "note"))
        return blocks
    from openfemconex.shear_tab_fem import CURVE, curve_checks

    name = {"FR": "totalmente restringida (FR)", "PR": "parcialmente restringida (PR)",
            "simple": "simple"}[curve.classification]
    never = tr("no llega hasta {theta} rad", theta=f"{curve.theta_max:.4f}")
    rows = [
        ["Reacción mantenida mientras gira", fmt(curve.V, Kind.FORCE, units)],
        ["Giro al romper el primer perno (Δ = 0.34 in)",
         f"{curve.theta_bolt:.4f} rad" if curve.theta_bolt is not None else never],
        ["Giro al tocar el ala inferior el apoyo",
         f"{curve.theta_contact:.4f} rad" if curve.theta_contact is not None else never],
    ]
    if curve.anchor_ratios is not None:
        rows.append(["Giro al llegar los pernos de cabeza o el concreto a su resistencia nominal",
                     f"{curve.theta_anchor:.4f} rad" if curve.theta_anchor is not None
                     else never])
    if curve.bolt_tensions is not None:
        rows.append(["Giro al romper un perno por tracción (T = F_nt A_b)",
                     f"{curve.theta_tension:.4f} rad" if curve.theta_tension is not None
                     else never])
    rows += [
        ["Giro disponible", f"{curve.theta_available:.4f} rad ({tr(curve.limit)})"],
        ["Giro requerido", f"{curve.required:.4f} rad"],
        ["Momento máximo en la soldadura", fmt(curve.M_max, Kind.MOMENT, units)],
        ["Rigidez de servicio K_s·L/EI", f"{curve.stiffness_ratio:.2f}: {tr(name)}"],
    ]
    text = ("Curva momento-giro del modelo CalculiX: la viga se carga hasta la mayor "
            "reacción de las combinaciones y luego, con esa carga, se hace girar su "
            "extremo sobre la conexión. Los pernos llevan su resistencia nominal R_ult (el "
            "comportamiento real, no la resistencia de diseño). El giro disponible es el "
            "primero entre la rotura del primer perno y el contacto del ala con el apoyo "
            "(en la placa de extremo, también la rotura por tracción de un perno). "
            "La rigidez K_s es la secante con la reacción de servicio; K_s·L/EI ≤ 2 es una "
            "conexión simple (AISC 360-22, Comentario B3.4).")
    checks = curve_checks(curve)
    blocks += [("h2", CURVE), ("p", text, ""), ("table", ["Dato", "Valor"], rows, {1})]
    if figure:
        blocks.append(("figs", "Curva", [("Momento en la soldadura contra el giro", figure)],
                       False))
    blocks += [_checks_block(checks, units), _traces_block(checks, units)]
    return blocks


def _loads_blocks(data: dict[str, Any], results: ShearTabResults, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    values = case_values(data, units)
    rows = [[name, str(c.get("type", "")), *[fmt(values[name][k], _kind(k), units)
                                              for k in CASE_KEYS]]
            for c in data.get("cases") or [] for name in [_text(c.get("name"))]]
    combos = [[r.combo.name, r.combo.method.value,
               combination_text(r.combo.factors) if r.combo.factors else "—",
               *[fmt(getattr(r.combo, k), _kind(k), units) for k in CASE_KEYS]]
              for r in results.combos]
    return [
        ("h2", "Cargas"),
        ("p", "Fuerzas en el extremo de la viga: V reacción vertical, P axial positiva en "
              "compresión.", ""),
        ("table", ["Caso", "Tipo", *CASE_KEYS], rows, set()),
        ("table", ["Combinación", "Método", "Factores", *CASE_KEYS], combos, set()),
    ]


def _fem_blocks(side, units: UnitSystem, figures: dict | None, figure_base: str,
                eccentricity: float | None) -> list:
    """Results, figures and checks of the CalculiX model of one combination.
    ``eccentricity`` is the one of the analytic design (Manual Part 10), for comparison."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block
    from openfemconex.shear_tab_fem import DELTA_MAX

    r, m = side.results, side.model
    F, L = Kind.FORCE, Kind.LENGTH
    e = abs(r.M) / r.V if r.V else 0.0
    worst = max(range(len(r.bolt_deformations)), key=lambda i: r.bolt_deformations[i],
                default=None)
    face = getattr(r, "bolt_tensions", None) is not None  # the end plate on the support
    at = tr("en el apoyo" if face else "en la soldadura")
    rows = [[tr("Cortante {at} V", at=at), fmt(r.V, F, units), "—"],
            [tr("Fuerza axial {at} N (tracción +)", at=at),
             fmt(r.N if abs(r.N) > 1e-4 * r.V else 0.0, F, units), "—"],
            [tr("Momento {at} M", at=at), fmt(r.M, Kind.MOMENT, units), "—"],
            ["Excentricidad e = M/V", fmt(e, L, units),
             fmt(eccentricity, L, units) if eccentricity is not None else "—"],
            ["Giro del extremo de la viga", f"{r.rotation:.4f} rad", "—"]]
    if not face or m.bolt_xz:
        rows.append([tr("Holgura horizontal de cada perno") + (tr(" en el alma") if face
                                                                else ""),
                     fmt(m.gap, L, units), "—"])
    if worst is not None:
        rows += [["Perno más deformado: fuerza", fmt(r.bolt_forces[worst], F, units), "—"],
                 [tr("Perno más deformado: deformación") + ("" if face else
                                                            tr(" (más allá de la holgura)")),
                  fmt(r.bolt_deformations[worst], L, units),
                  tr("máx. {value}", value=fmt(DELTA_MAX, L, units))]]
    if face:
        rows.append(["Tracción máxima de un perno al apoyo (con el efecto palanca)",
                     fmt(max(r.bolt_tensions, default=0.0), F, units), "—"])
    else:
        rows += [["Soldadura: fuerza normal por unidad de largo",
                  fmt(r.weld_normal, Kind.FORCE_PER_LENGTH, units), "—"],
                 ["Soldadura: fuerza cortante por unidad de largo",
                  fmt(r.weld_shear, Kind.FORCE_PER_LENGTH, units), "—"]]
    extra = getattr(r, "extra", None) or {}
    seat = "top_peeq" in extra
    rows.append([tr("Deformación plástica máxima del asiento") if seat else
                 "Deformación plástica máxima de la placa", f"{100 * r.plate_peeq:.2f} %", "—"])
    if seat:
        rows.append(["Deformación plástica máxima del ángulo superior",
                     f"{100 * extra['top_peeq']:.2f} %", "—"])
        if extra.get("beam_bolts"):
            rows.append(["Perno más exigido en un ala de la viga: corte",
                         fmt(max(v for v, _ in extra["beam_bolts"]), F, units), "—"])
    rows += [["Deformación plástica máxima de la viga", f"{100 * r.beam_peeq:.2f} %", "—"],
             ["Incrementos y tiempo de CalculiX", f"{r.increments}, {r.seconds:.0f} s", "—"]]
    state = ([] if r.converged else
             [("p", tr("El análisis no convergió: llegó al {percent} % de la carga. Los "
                       "resultados son los del último incremento resuelto.",
                       percent=f"{100 * r.fraction:.0f}"), "ng")])
    vtu = getattr(side, "vtu", None)
    figs = [(c, f"{figure_base}{f}") for c, f in (figures or {}).get(
        vtu.name if vtu is not None else "", []) if f]
    out = [("h3", "Modelo CalculiX"), *state,
           ("table", ["Resultado", "FEM", "Diseño analítico"], rows, {1, 2})]
    if figs:
        out.append(("figs", "Resultados del modelo", figs, False))
    out += [("h3", "Verificaciones con demandas del FEM"), _checks_block(side.checks, units)]
    return out


def report_blocks(data: dict[str, Any], results: ShearTabResults, units: UnitSystem,
                  info: dict[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: dict | None = None) -> list:
    """Calculation report of one connection: data, the CalculiX model and the
    moment-rotation curve (when solved), the geometry and bolt layout, the loads, the
    checks of each combination and the common closing."""
    from openconex.report.builder import fmt

    from openfemconex.report import (
        _checks_block,
        _traces_block,
        check_title,
        closing_blocks,
    )
    from openfemconex.shear_tab_advice import installation_notes, limitations, recommendations

    st = build(data, units)
    name = data.get("name") or tr("Corte simple")
    solved = any(r.fem for r in results.combos)
    method = ("Modelo de elementos finitos con CalculiX y verificaciones analíticas."
              if solved else
              "Cálculo analítico (sin modelo de elementos finitos: resuelva con CalculiX "
              "para agregarlo).")
    live = [x for x in results.all_checks() if x.applicable]
    worst = max(live, key=lambda x: x.ratio, default=None)
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", tr("{name}: corte simple con {configuration}", name=name,
                                   configuration=_in_text(tr(
                                       CONFIGURATIONS[st.configuration])))),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", "AISC 360-22 y AISC Manual 16.ª ed. (Partes 7, 9, 10 y 12)"),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", method, "note"),
        ("verdict", results.ok, tr(". Rige: {check} ({combo}), ratio {ratio}.",
                                   check=check_title(worst), combo=tr(worst.combo),
                                   ratio=f"{worst.ratio:.2f}") if worst else "."),
        ("h2", "Datos"),
        ("table", ["Elemento", "Datos"], _data_rows(data, st), set()),
    ]
    fem_figures = fem_figures or {}
    if picture:
        blocks.append(("figs", "Conexión", [("Vista 3D", f"{figure_base}conexion.png")],
                       False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    if figures:
        plate = st.configuration in ("conventional", "extended", "through_plate")
        blocks.append(("figs", "Esquemas", [
            ("Cómo viaja la fuerza", f"{figures}/corte_simple_fuerzas.png")] * plate + [
            ("Giro del extremo de la viga", f"{figures}/corte_simple_giro.png")]
            + ([("Modelo CalculiX y ley de los pernos", f"{figures}/corte_simple_modelo.png")]
               if solved else []), False))
    blocks += _rotation_blocks(results.rotation, results.curve, units,
                               f"{figure_base}{fem_figures['curva']}"
                               if fem_figures.get("curva") else "")
    if results.geometry:
        blocks += [("h2", GEOMETRY_COMBO),
                   ("p", "Límites de la configuración y condiciones geométricas del apoyo. "
                         "No dependen de las cargas.", ""),
                   _checks_block(results.geometry, units),
                   _traces_block(results.geometry, units)]
    if results.detailing:
        blocks += [("h2", DETAIL_COMBO),
                   ("p", "Separación mínima entre pernos (§J3.4) y distancia mínima a los "
                         "bordes de la placa, del alma de la viga y del destaje (§J3.5, "
                         "Tabla J3.4). No dependen de las cargas.", ""),
                   _checks_block(results.detailing, units),
                   _traces_block(results.detailing, units)]
    if results.blocked:
        blocks.append(("p", tr("Las resistencias no se calcularon porque la disposición de "
                               "los pernos no es construible: {reason}",
                               reason=tr(results.blocked)), "ng"))
    blocks += _loads_blocks(data, results, units)
    for r in results.combos:
        c = r.combo
        blocks += [("h2", tr("Combinación {name} ({method})", name=c.name,
                             method=c.method.value)),
                   ("p", f"V = {fmt(c.V, Kind.FORCE, units)}, "
                         f"P = {fmt(c.P, Kind.FORCE, units)}.", "")]
        if r.worst:
            blocks.append(("verdict", r.ok, tr(" · rige: {check} (ratio {ratio})",
                                               check=check_title(r.worst),
                                               ratio=f"{r.worst.ratio:.2f}")))
        for side in r.fem:
            blocks += _fem_blocks(side, units, fem_figures, figure_base,
                                  _design_eccentricity(st, r.checks))
        if not r.fem:
            blocks.append(("p", "Esta combinación no se resolvió con CalculiX: solo tiene "
                                "las verificaciones analíticas.", "note"))
        blocks += [("h3", "Verificaciones analíticas"),
                   _checks_block(r.checks, units),
                   ("h3", "Traza de cálculo"),
                   _traces_block(r.all_checks, units)]
    rows = [summary_row(r.combo.name, bool(r.fem), r.fem_checks, r.checks)
            for r in results.combos]
    curve_list = results.curve_checks()
    if curve_list:
        from openfemconex.shear_tab_fem import CURVE

        rows.insert(0, summary_row(CURVE, True, curve_list, []))
    for title, checks in ((DETAIL_COMBO, results.detailing),
                          (GEOMETRY_COMBO, results.geometry)):
        if checks:
            rows.insert(0, summary_row(title, False, [], checks))
    blocks += closing_blocks(results.ok, rows, recommendations(results.all_checks()),
                             [*installation_notes(data, st), *own_sections.notes(data)],
                             "Requisitos de instalación",
                             limitations(data, st))
    return blocks


def _design_eccentricity(st: ShearTab, checks: list[CheckResult]) -> float | None:
    """The eccentricity e of the bolt group in the analytic design (Table 10-9)."""
    for c in checks:
        if c.id.endswith(".bolts"):
            for step in c.steps:
                if step.symbol == "e":
                    return step.value
    return None


def report_html(data: dict[str, Any], results: ShearTabResults, units: UnitSystem,
                info: dict[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: dict | None = None) -> str:
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: dict[str, Any], results: ShearTabResults,
                units: UnitSystem, info: dict[str, Any], figures: str = "",
                picture: bool = False, fem_figures: dict | None = None):
    from openfemconex.report_docx import write_docx

    blocks = report_blocks(data, results, units, info, figures, "", picture, fem_figures)
    return write_docx(blocks, path, figure_dir)
