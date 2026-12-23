# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Earthquake on the plate embedded in concrete: ACI 318-19 §17.10, structures in seismic
design categories C to F.

The block ``seismic`` of the project entry has ``use``, ``option`` (:data:`OPTIONS`), ``Ry``
(expected strength of the shear tab, for ``yield``) and ``Vmax`` and ``Pmax`` (for
``maximum``). Each combination with the earthquake carries a
:class:`~openconex.connections.embedded_plate.check.SeismicDemand`:

* ``overstrength`` (§17.10.5.3(d), §17.10.6.3(c)): the combinations with Ω0 of the project;
* ``ductile`` (§17.10.5.3(a)): the same ones for the shear, with the tension at strength level;
* ``yield`` (§17.10.5.3(b), §17.10.6.3(a)): each combination grows until the shear tab yields;
* ``maximum`` (§17.10.5.3(c), §17.10.6.3(b)): the largest forces that the beam can deliver,
  given by the engineer.

OpenConex decides in each combination, for tension and for shear, whether the earthquake
exceeds 20 % (§17.10.5.1, §17.10.6.1).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from openconex.connections.embedded_plate.check import (
    EmbeddedConnection,
    SeismicDemand,
    seismic_scope,
    stud_tension,
    tab_mechanism,
)
from openconex.core.loads import Forces

__all__ = ["OPTIONS", "SUFFIXES", "AnchorDemand", "anchor_demand", "grown", "option",
           "strength_level"]

OPTIONS = {
    "overstrength": "Fuerzas con sobrerresistencia Ω0 (§17.10.5.3(d), §17.10.6.3(c))",
    "ductile": "Pernos dúctiles a tracción y Ω0 a corte (§17.10.5.3(a))",
    "yield": "Fluencia de la placa simple (§17.10.5.3(b), §17.10.6.3(a))",
    "maximum": "Máximo que entrega la viga (§17.10.5.3(c), §17.10.6.3(b))",
}
SUFFIXES = {"yield": "fluencia", "maximum": "capacidad"}
"""Name added to the combination with the forces of these options."""


def option(data: Mapping[str, Any]) -> str:
    """The option of the project entry; empty without seismic design."""
    block = data.get("seismic") or {}
    if not block.get("use"):
        return ""
    key = str(block.get("option") or "overstrength")
    if key not in OPTIONS:
        raise ValueError(f"opción sísmica desconocida: {key}")
    return key


def strength_level(factors: Mapping[str, float], quakes: set[str], rho: float) -> dict[str, float]:
    """The factors with the earthquake at strength level: E without Ω0."""
    return {name: math.copysign(min(abs(q), max(rho, 1.0)), q) if name in quakes else q
            for name, q in factors.items()}


def grown(conn: EmbeddedConnection, key: str, strength: Forces, Ry: float, Vmax: float,
          Pmax: float) -> Forces:
    """Forces of ``yield`` or ``maximum`` for one combination."""
    if key == "yield":
        k = tab_mechanism(conn, strength, Ry)
        return Forces(V2=k * strength.V2, P=k * strength.P)
    return Forces(V2=math.copysign(max(abs(strength.V2), Vmax), strength.V2),
                  P=math.copysign(max(abs(strength.P), Pmax), strength.P) if strength.P else 0.0)


@dataclass(frozen=True)
class AnchorDemand:
    """How the forces of the studs in a CalculiX model become those of §17.10."""

    pull: float
    """Factor for the tension."""
    push: float
    """Factor for the shear."""
    reduced: bool
    """Concrete in tension times 0.75."""
    ductile: bool


def _tension(conn: EmbeddedConnection, f: Forces) -> float:
    a = conn.attachment
    if not f.V2 and not f.P:
        return 0.0
    return stud_tension(conn.plate, a, conn.member.fc, -f.P, f.V2 * conn.lever - f.P * a.y,
                        -f.P * a.x, conn.projection).total


def anchor_demand(conn: EmbeddedConnection, demand: SeismicDemand, solved: Forces,
                  design: Forces) -> AnchorDemand:
    """For a model ``solved`` with some forces when the studs are designed for ``design``: the
    tension follows that of the group in the elastic analysis, and the shear, the reaction."""
    scope = seismic_scope(conn, demand)
    pull = design if scope.tension and not demand.ductile else demand.strength
    push = design if scope.shear else demand.strength
    here = _tension(conn, solved)
    return AnchorDemand(_tension(conn, pull) / here if here > 0 else 1.0,
                        push.V2 / solved.V2 if solved.V2 else 1.0, scope.tension,
                        demand.ductile and scope.tension)
