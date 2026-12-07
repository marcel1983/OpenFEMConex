# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Beam splice with end plates (AISC Design Guide 16).

Each piece of the beam carries an end plate welded to its end, and the two plates are
bolted to each other. Design Guide 16 designs these splices like a beam-to-column end
plate: the plate yielding by yield lines and the bolt rupture with or without prying
are the same, and the plate across the joint is a second plate identical to the first
one instead of a column flange. So the checks are those of the moment end-plate engine
of OpenConex (``openconex.connections.moment.end_plate.end_plate_checks``) with the
"column" replaced by the opposite plate: a section whose flange is the plate (its width
and thickness, its steel), so the bearing of the compression bolts on it is that of
the plate. The column-side limit states (flange bending, web yielding and crippling,
panel zone) do not apply.

Units: N, mm, MPa.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from openconex.connections.moment.end_plate import EndPlate, end_plate_checks
from openconex.connections.moment.fr_moment import FlangeDetail, MomentConnection
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.model import IShape

__all__ = ["EndPlateSplice", "check_end_plate_splice", "end_plate_detailing"]


@dataclass(frozen=True)
class EndPlateSplice:
    """Two pieces of one beam joined by bolted end plates."""

    beam: IShape
    beam_Sx: float
    end_plate: EndPlate
    FEXX: float
    plate_grade: str

    gap: float = 0.0
    """The plates bear on each other: no gap between them."""
    web = None
    """No web plates: the plates take the shear through the compression bolts."""

    @cached_property
    def opposite(self) -> IShape:
        """The plate across the joint as the "column" of the end-plate engine: its
        flange is the plate."""
        ep = self.end_plate
        return IShape(name="placa de extremo opuesta", d=self.beam.d, bf=ep.width,
                      tf=ep.thickness, tw=min(self.beam.tw, ep.width / 2),
                      grade=self.plate_grade)

    @cached_property
    def mc(self) -> MomentConnection:
        """The end-plate connection of one side (the other is its mirror)."""
        ep = self.end_plate
        return MomentConnection(detail=FlangeDetail.END_PLATE, beam=self.beam,
                                beam_Sx=self.beam_Sx, column=self.opposite, end_plate=ep,
                                plate_Fy=ep.Fy, plate_Fu=ep.Fu, FEXX=self.FEXX)


def check_end_plate_splice(splice: EndPlateSplice, V: float, M: float, P: float,
                           method: Method, combo: str = "") -> list[CheckResult]:
    """Limit states of one combination: those of the end-plate engine of one side
    (``P`` positive in compression)."""
    checks, _, _ = end_plate_checks(splice.mc, V, M, P, method, combo)
    return checks


def end_plate_detailing(splice: EndPlateSplice) -> list[CheckResult]:
    """Bolt spacing (§J3.3), edge distances in the plates (§J3.4) and the clearance of
    the rows to the beam flanges."""
    from openfemconex.detailing import bolt_layout, flange_clearance
    from openfemconex.ep_scene import bolt_rows, plate_height

    beam, ep = splice.beam, splice.end_plate
    rows = bolt_rows(beam, ep)
    g = ep.gage
    points = [(z, y) for z in rows for y in (-g / 2, g / 2)]
    top, bottom = plate_height(beam, ep)
    edge = min(top - max(rows), min(rows) - bottom, (ep.width - g) / 2)
    out = bolt_layout(points, ep.bolt.diameter, [("plate", "las placas de extremo", edge)])
    inner, outer = beam.d / 2 - beam.tf, beam.d / 2
    gaps = [abs(z) - outer if abs(z) > outer else inner - abs(z) for z in rows]
    out.append(flange_clearance(min(gaps), ep.bolt.diameter))
    return out
