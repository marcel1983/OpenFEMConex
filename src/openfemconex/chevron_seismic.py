# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Seismic design of the chevron braces (AISC 341-22 Chapters F1 and F2): the data block, the
capacity-design combinations and their part of the report.

The block ``seismic`` of an entry holds ``system`` (empty, ``OCBF`` or ``SCBF``),
``clearance`` of the gusset (``horizontal``, 6t, or ``linear``, 2t), ``limited_beam``
(Exception (d) of F2.3 for the beam of an SCBF) and the lateral bracing of each flange of the
beam at the joint, ``brace_strength`` and ``brace_stiffness`` (both empty: what it needs is
only reported). Each brace needs its ``length``, and the beam its span.

The checks are those of :mod:`openconex.connections.bracing.chevron_seismic`. Each
combination with the overstrength seismic load gives two:

* SCBF: ``SCBF-a``, the braces at their expected strengths, and ``SCBF-b``, the one in
  compression after buckling;
* OCBF: the combination itself, with the forces of the braces limited to the expected ones,
  and ``OCBF-b``, the beam with 0.3 P_n in the brace in compression (F1.4a).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from openconex.connections.bracing.chevron import ChevronForces, ChevronJoint
from openconex.connections.bracing.chevron_seismic import (
    BeamBracing,
    ChevronClearance,
    ChevronFrame,
    beam_seismic_forces,
    bracing_demand,
    check_seismic_chevron,
    seismic_chevron_detailing,
    seismic_forces,
)
from openconex.connections.bracing.seismic import BracedFrame, capacity, expected_steel
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.units import Kind, UnitSystem

from openfemconex.bracing_project import SEISMIC_COMBO, SYSTEMS
from openfemconex.end_plate_project import _Reader, _text
from openfemconex.i18n import tr

__all__ = ["CLEARANCES", "SEISMIC", "SEISMIC_COMBO", "SYSTEMS", "Capacity", "capacity_cases",
           "check", "expected_joint", "frame_of", "report_blocks", "requirements", "system"]

SEISMIC = {"system": "", "clearance": "horizontal", "limited_beam": False,
           "brace_strength": "", "brace_stiffness": ""}
"""Data of a new entry."""
CLEARANCES = {"horizontal": "Horizontal, 6t", "linear": "Lineal, 2t"}


def system(data: Mapping[str, Any]) -> str:
    """``OCBF``, ``SCBF`` or empty: no seismic design."""
    return str((data.get("seismic") or {}).get("system") or "")


def frame_of(data: Mapping[str, Any], units: UnitSystem) -> ChevronFrame | None:
    """Seismic data of the entry; None without seismic design."""
    name = system(data)
    if not name:
        return None
    s = data["seismic"]
    if name not in SYSTEMS:
        raise ValueError(f"sistema sísmico desconocido: {name}")
    clearance = str(s.get("clearance") or "horizontal")
    if clearance not in CLEARANCES:
        raise ValueError(f"holgura de la cartela desconocida: {clearance}")
    given = [bool(_text(s.get(k))) for k in ("brace_strength", "brace_stiffness")]
    bracing = None
    if any(given):
        if not all(given):
            raise ValueError("el arriostramiento lateral de la viga necesita su resistencia y su "
                             "rigidez, o ninguna de las dos")
        r = _Reader(units)
        bracing = BeamBracing(
            r.need(s, "brace_strength", "la resistencia del arriostramiento lateral",
                   Kind.FORCE),
            r.need(s, "brace_stiffness", "la rigidez del arriostramiento lateral",
                   Kind.FORCE_PER_LENGTH))
        if min(bracing.strength, bracing.stiffness) <= 0:
            raise ValueError("la resistencia y la rigidez del arriostramiento lateral deben ser "
                             "mayores que cero")
    return ChevronFrame(BracedFrame(name), ChevronClearance(clearance),
                        name == "SCBF" and bool(s.get("limited_beam")), bracing)


def validate(joint: ChevronJoint) -> None:
    """The data that the seismic design needs besides those of the connection."""
    if joint.span is None:
        raise ValueError("el diseño sísmico necesita la luz de la viga (página Viga como miembro)")
    if any(b.length <= 0 for _, g in joint.gussets() for b in (g.right, g.left)):
        raise ValueError("el diseño sísmico necesita el largo de cada arriostre: sin él, la "
                         "fuerza que queda después del pandeo no se conoce")


# -- combinations and checks -------------------------------------------------------------
@dataclass(frozen=True)
class Capacity:
    """Capacity design of a combination of the load cases."""

    base: str
    """Name of that combination."""
    origin: ChevronForces
    """Its forces."""
    signs: dict[str, float]
    """Sign of the earthquake force of the right brace, by gusset."""
    post: bool
    """Analysis (b) of F2.3 or, in an OCBF, the beam of F1.4a."""
    beam: ChevronForces
    """Forces for the beam as a member."""


def capacity_cases(joint: ChevronJoint, frame: ChevronFrame, name: str, f: ChevronForces,
                   quake: ChevronForces, method: Method
                   ) -> list[tuple[str, str, ChevronForces, Capacity]]:
    """(name, clause, forces, data) of the two combinations that replace ``name``. ``quake``
    is the part of the earthquake in its forces ``f``."""
    signs = {}
    for role, g in joint.gussets():
        right, left = quake.of(role)
        V = right * math.cos(math.radians(g.right.angle)) \
            - left * math.cos(math.radians(g.left.angle))
        if V:
            signs[role] = V
    special = frame.system == BracedFrame.SCBF
    out = []
    for post in (False, True):
        fb = beam_seismic_forces(joint, frame, f, post, method, signs)
        # in an OCBF the second one is only for the beam
        fc = fb if post and not special else seismic_forces(joint, frame, f, post, method, signs)
        suffix = ("SCBF-b" if post else "SCBF-a") if special else "OCBF-b" if post else ""
        clause = f"F2.3({'b' if post else 'a'})" if special else "F1.4a" if post else "F1.6a"
        out.append((f"{name} {suffix}".strip(), f"{SEISMIC_COMBO} {clause}", fc,
                    Capacity(name, f, signs, post, fb)))
    return out


def check(joint: ChevronJoint, frame: ChevronFrame, c: Capacity, method: Method,
          name: str) -> list[CheckResult]:
    return check_seismic_chevron(joint, frame, c.origin, method, name, c.post, c.signs)


def requirements(joint: ChevronJoint, frame: ChevronFrame | None,
                 methods: set[Method]) -> list[CheckResult]:
    """AISC 341-22 requirements that do not depend on the loads, with the method of the
    capacity-design combinations (LRFD when both are used)."""
    if frame is None:
        return []
    method = Method.ASD if methods == {Method.ASD} else Method.LRFD
    return [r.model_copy(update={"combo": SEISMIC_COMBO})
            for r in seismic_chevron_detailing(joint, frame, method)]


def expected_joint(joint: ChevronJoint) -> ChevronJoint:
    """The joint with its braces of expected strength, R_y F_y and R_t F_u, for the CalculiX
    model of the capacity-design combinations (A3.2)."""
    library = dict(joint.library or {})

    def brace(b):
        name = f"{b.grade} (R_y F_y)"  # the gusset may have the same grade
        library[name] = expected_steel(b, joint.library)
        return replace(b, grade=name)

    gussets = {role: replace(g, right=brace(g.right), left=brace(g.left))
               for role, g in joint.gussets()}
    return replace(joint, library=library, **gussets)


# -- report ------------------------------------------------------------------------------
def report_blocks(data: Mapping[str, Any], joint: ChevronJoint, checks: list[CheckResult],
                  names: list[str], methods: set[Method], units: UnitSystem,
                  titles: Mapping[str, str]) -> list:
    """The seismic design: system, expected strengths, lateral bracing and the requirements
    that do not depend on the loads. ``names``: the capacity-design combinations."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block, _traces_block

    frame = frame_of(data, units)
    if frame is None:
        return []
    special = frame.system == BracedFrame.SCBF
    text = tr("Diseño sísmico según AISC 341-22: {system}. Combinaciones con las fuerzas de "
              "capacidad de los arriostres, entre α_s (1.0 LRFD, 1.5 ASD): {names}. ",
              system=tr(SYSTEMS[frame.system.value]), names=", ".join(names))
    text += tr("En el análisis (a) los dos arriostres llegan a su resistencia esperada; en el (b), "
               "el que va a compresión queda en su resistencia después del pandeo y la fuerza "
               "vertical que no se equilibra dobla la viga. " if special else
               "La fuerza de cada arriostre se limita a su resistencia esperada. En las "
               "combinaciones OCBF-b la viga lleva la tracción con sobrerresistencia de un "
               "arriostre y solo 0.3 P_n del que va a compresión (§F1.4a). ")
    text += tr("En cada cartela un arriostre tira y el otro empuja, en el sentido del sismo. V y M "
               "de la viga deben ser los de sus cargas sin el apoyo de los arriostres.")
    out: list = [("h2", "Diseño sísmico (AISC 341-22)"), ("p", text, "")]
    if frame.limited_beam:
        out.append(("p", "Viga con la Excepción (d) de §F2.3: para su flexión y su fuerza axial, "
                         "la tracción no pasa de la compresión esperada. La viga puede fluir junto "
                         "a la cartela; la unión y el cortante conservan la tracción completa.",
                    "note"))
    F, rows = Kind.FORCE, []
    for role, g in sorted(joint.gussets()):
        for side, brace in (("right", g.right), ("left", g.left)):
            cap = capacity(brace, frame.system, joint.library)
            rows.append([titles[f"{role}_{side}"], f"{cap.Ry:g}", f"{cap.Rt:g}",
                         f"{cap.slenderness:.0f}", fmt(cap.tension, F, units),
                         fmt(cap.compression, F, units),
                         fmt(cap.post_buckling, F, units) if special else "—"])
    out.append(("table", ["Arriostre", "R_y", "R_t", "L_c/r", "Tracción esperada",
                          "Compresión esperada", "Después del pandeo"], rows,
                {1, 2, 3, 4, 5, 6}))
    P, beta = bracing_demand(joint, Method.ASD if methods == {Method.ASD} else Method.LRFD)
    out.append(("p", tr("Arriostramiento lateral de la viga en el punto de trabajo, en cada ala: "
                        "fuerza de {P} y rigidez de {beta} como mínimo (AISC 360-22 Apéndice 6).",
                        P=fmt(P, F, units), beta=fmt(beta, Kind.FORCE_PER_LENGTH, units)), ""))
    return [*out, _checks_block(checks, units), _traces_block(checks, units)]
