# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Bolt and anchor layout limits, checked for every connection.

They do not depend on the loads, so each connection reports them once, as a block of
their own ("Disposición de pernos"), and a bolt closer than the minimum to another bolt
or to an edge makes the connection fail like any other check:

* bolts (AISC 360-22): minimum spacing 2⅔ d (§J3.4) and minimum edge distance of
  Table J3.4 (§J3.5) to every edge of every plate the bolt goes through;
* anchor rods (ACI 318-19 §17.9.2, Table 17.9.2(a), cast-in): minimum spacing 4 d_a,
  and to the edge of the base plate the larger of Table J3.4 and half the plate washer;
* moment end plates: the bolts at least d_b + ½ in from the faces of the beam flanges,
  the wrench clearance that the Design Guides 4 and 16 recommend for p_f.

The demand of each check is the required minimum and the capacity the distance
provided, so the ratio is above 1 when the layout is too tight.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence

from openconex.core.bolting import min_edge_distance, min_spacing
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.kernel.design import Calc
from openconex.units import Kind, from_internal, to_internal

__all__ = ["DETAIL_COMBO", "anchor_layout", "bolt_layout", "edge_distance_min",
           "flange_clearance", "min_pair_distance"]

DETAIL_COMBO = "Disposición de pernos"
"""Name under which the layout checks are listed (they have no load combination)."""

INCH = to_internal(1.0, "in", Kind.LENGTH)
AISC = "AISC 360-22"


def edge_distance_min(d: float) -> float:
    """Minimum edge distance [mm] of a standard hole, Table J3.4 (1¼ d beyond it)."""
    try:
        return min_edge_distance(from_internal(d, Kind.LENGTH, "in"))
    except ValueError:
        return 1.25 * d


def min_pair_distance(points: Sequence[tuple[float, float]]) -> float | None:
    """Smallest centre-to-centre distance between two of ``points`` (None for one)."""
    pairs = [math.dist(a, b) for a, b in itertools.combinations(points, 2)]
    return min(pairs) if pairs else None


def _calc() -> Calc:
    return Calc(Method.LRFD, DETAIL_COMBO)


def _snap(provided: float, need: float) -> float:
    """A distance equal to the minimum but for the rounding of the units passes."""
    return need if abs(provided - need) < 1e-3 else provided


def _spacing(cid: str, label: str, need: float, expr: str, points, clause: str,
             d: float) -> CheckResult | None:
    s = min_pair_distance(points)
    if s is None:
        return None
    s = _snap(s, need)
    c = _calc()
    need = c.step("s_{min}", expr, need, Kind.LENGTH, clause, d=(d, Kind.LENGTH))
    c.step("s", f"menor distancia entre ejes de {label}", s, Kind.LENGTH, clause)
    return c.result(cid, clause, need, s, Kind.LENGTH)


def _edge(cid: str, need: float, provided: float, clause: str, where: str, d: float,
          extra: tuple[str, float] | None = None, code: str = AISC) -> CheckResult:
    c = _calc()
    table = c.step("l_{e,min}", "Tabla J3.4", edge_distance_min(d), Kind.LENGTH,
                   f"{code} Tabla J3.4", d=(d, Kind.LENGTH))
    if extra is not None:
        c.step(extra[0], "", extra[1], Kind.LENGTH, clause)
        need = c.step("l_{e,req}", f"max(l_e,min, {extra[0]})", need, Kind.LENGTH,
                      clause)
    else:
        need = table
    provided = _snap(provided, need)
    c.step("l_e", f"menor distancia del eje al borde de {where}", provided, Kind.LENGTH,
           clause)
    return c.result(cid, clause, need, provided, Kind.LENGTH)


def bolt_layout(points: Sequence[tuple[float, float]], d: float,
                edges: Sequence[tuple[str, str, float]]) -> list[CheckResult]:
    """Spacing (§J3.4) and edge distances (§J3.5) of bolts of diameter ``d``.

    ``points``: bolt centres in one plane [mm]; ``edges``: (check id suffix, what the
    edge is, smallest centre-to-edge distance) for every plate they go through.
    """
    out = []
    r = _spacing("detail.bolt_spacing", "pernos", min_spacing(d), "8 d/3",
                 points, f"{AISC} §J3.4", d)
    if r is not None:
        out.append(r)
    for key, where, provided in edges:
        out.append(_edge(f"detail.bolt_edge_{key}", edge_distance_min(d), provided,
                         f"{AISC} §J3.5, Tabla J3.4", where, d))
    return out


def anchor_layout(points: Sequence[tuple[float, float]], d: float, N: float, B: float,
                  washer: float, spacing_clause: str = "ACI 318-19 §17.9.2, Tabla 17.9.2(a)",
                  edge_clause: str = f"{AISC} §J3.5") -> list[CheckResult]:
    """Anchor rods of diameter ``d`` in a base plate N × B centred at the origin:
    spacing 4 d_a (ACI 318-19 Table 17.9.2(a), 318-08 §D.8.1) and the plate edge
    distance (AISC 360-22 §J3.5, 360-05 §J3.4)."""
    out = []
    r = _spacing("detail.anchor_spacing", "anclajes", 4 * d, "4 d_a", points,
                 spacing_clause, d)
    if r is not None:
        out.append(r)
    if points:
        provided = min(min(N / 2 - abs(x), B / 2 - abs(y)) for x, y in points)
        need = max(edge_distance_min(d), washer / 2)
        out.append(_edge("detail.anchor_plate_edge", need, provided,
                         f"{edge_clause}; AISC Design Guide 1", "la placa base", d,
                         extra=("a_{ws}/2", washer / 2), code=edge_clause.split(" §")[0]))
    return out


def flange_clearance(clearance: float, d: float) -> CheckResult:
    """Bolt rows of a moment end plate at least d_b + ½ in from the beam flange faces
    (wrench clearance; Design Guides 4 and 16 take it as the minimum p_f)."""
    clause = "AISC Design Guide 4 y Design Guide 16 (p_f mínimo para el apriete)"
    c = _calc()
    need = c.step("p_{f,min}", "d_b + 1/2 in", d + INCH / 2, Kind.LENGTH, clause,
                  d_b=(d, Kind.LENGTH))
    clearance = _snap(clearance, need)
    c.step("p_f", "menor distancia de una fila de pernos a la cara de un ala de la viga",
           clearance, Kind.LENGTH, clause)
    return c.result("detail.bolt_flange_clearance", clause, need, clearance, Kind.LENGTH)
