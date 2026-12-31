# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The data of a free joint: members that meet at a node and an ordered list of operations.

Axes of the joint: x and y horizontal, z up, with the node at the origin. Axes of a member: x
along the member away from the node, z in the plane of its web (the depth of an HSS, the long leg
of an angle) and y = z × x. A member with
slope 90° has its z axis along the x axis of the joint. Units: N, mm; angles in degrees.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field, fields

import numpy as np

__all__ = ["OPERATIONS", "Anchors", "Bolts", "Concrete", "Cope", "Cross", "Cut", "EndPlate",
           "Forces", "FreeJoint", "JointError", "Lug", "Member", "Plate", "Reduce", "Shape", "Slot",
           "Taper", "Weld"]

Vector = tuple[float, float, float]
Point2 = tuple[float, float]
COMPONENTS = ("N", "Vy", "Vz", "Mx", "My", "Mz")
"""Forces at the end of a member: the first three along its x, y and z axes, the others about
them. N positive in tension."""


class JointError(ValueError):
    """The description of the joint cannot be built; the message says which part and why."""


@dataclass
class Member:
    """A rolled shape of the AISC catalogue: W, channel, angle, double angle or rectangular HSS."""

    name: str
    section: str
    azimuth: float = 0.0
    """Angle in plan from the x axis of the joint."""
    slope: float = 0.0
    """Angle above the horizontal plane."""
    roll: float = 0.0
    """Turn about its own axis."""
    offset: Point2 = (0.0, 0.0)
    """Eccentricity of its ``reference`` at the node, along its y and z axes."""
    length: float = 0.0
    """From the node to the end of the model; 0: chosen by the program."""
    continuous: bool = False
    """It goes past the node the same length on the other side."""
    back_length: float = 0.0
    """Length on the other side of the node of a continuous member; 0: as ``length``."""
    supported: bool = False
    """Its ends hold the joint; the other members bring the forces."""
    ends: str = "pinned"
    """Ends of a continuous member that holds the joint: ``pinned`` or ``fixed``."""
    carries: tuple[str, ...] = COMPONENTS
    """Forces that the member brings. The end of the model does not move or turn in the
    directions of the others: there the rest of the member holds it."""
    grade: str = "ASTM A992"
    reference: str = "centroid"
    """Point of the section at the origin of its axes: ``centroid`` or ``back`` (heel of an angle,
    back of a channel). The forces always act at the centroid."""
    gap: float = 0.0
    """Space between the backs of a double angle; 0: that of its label."""

    @property
    def carried_through(self) -> bool:
        """Its own axial force goes past the node: it holds the joint with pinned ends and can
        shorten at its far end, so the force given to it enters there."""
        return self.supported and self.continuous and self.ends == "pinned"

    def axes(self) -> np.ndarray:
        """Rows: unit vectors x, y, z of the member in the axes of the joint."""
        a, s, r = (math.radians(v) for v in (self.azimuth, self.slope, self.roll))
        x = np.array([math.cos(s) * math.cos(a), math.cos(s) * math.sin(a), math.sin(s)])
        # derivative of x with the slope, that is, the web in a vertical plane
        z = np.array([-math.sin(s) * math.cos(a), -math.sin(s) * math.sin(a), math.cos(s)])
        if abs(self.slope) == 90.0:
            z = -math.copysign(1.0, self.slope) * z
        y = np.cross(z, x)
        return np.array([x, math.cos(r) * y + math.sin(r) * z, math.cos(r) * z - math.sin(r) * y])


@dataclass
class Cut:
    """Cut a member with the face of a piece, or with a plane; the far end remains."""

    member: str
    to: str = ""
    """Piece whose face cuts the member, such as ``column.top``."""
    gap: float = 0.0
    point: Vector = (0.0, 0.0, 0.0)
    """Without ``to``: a point of the plane and its normal towards what remains."""
    normal: Vector = (1.0, 0.0, 0.0)
    web: float = 0.0
    """How much further than the flanges the web is cut: a web that is not welded to the face where
    the flanges are."""


@dataclass
class Cope:
    """Remove a corner of a member at the end next to the node: a cope with its flange, or a weld
    access hole in the web alone. Any cut of the member goes before."""

    member: str
    side: int = 0
    """1: the corner of the flange at +z; -1: that at -z; 0: both."""
    length: float = 0.0
    """From the end of the web, along the member."""
    depth: float = 0.0
    """From the outer face of the flange, or from its inner face when it stays."""
    flange: bool = True
    """Whether the flange is removed too."""


@dataclass
class Reduce:
    """Round cuts at both sides of both flanges of a beam next to the node: a reduced beam
    section. Any cut of the member goes before."""

    member: str
    start: float = 0.0
    """From the end of the flanges to where the cut starts, along the member."""
    length: float = 0.0
    depth: float = 0.0
    """Deepest part of the cut, at its middle, on each side of the flange."""


@dataclass
class Taper:
    """Variable depth: from a section on, a flange of a member goes towards the other one at a
    constant angle, and the web follows it. It ends parallel to the member again."""

    member: str
    flange: str = "bottom"
    """``top`` or ``bottom``."""
    start: float = 0.0
    """From the node, along the member."""
    angle: float = 0.0
    """With the axis of the member [degrees]."""
    length: float = 0.0
    """Along the member; 0: almost up to its end."""
    back: bool = False
    """In a continuous member, the part that goes on behind the node."""


@dataclass
class Slot:
    """Slot at the end of a tube next to the node, for a plate that goes into it; in a continuous
    tube, the opening of each wall that the plate goes through. The walls that the plate crosses
    lose its thickness, with no clearance: their edges touch its faces and can be welded to
    them."""

    member: str
    to: str
    """The plate."""
    length: float = 0.0
    """From the end of the wall, along the member. It does not count in a continuous one."""


@dataclass
class Cross:
    """Where a plate square to a continuous tube meets it. Either the plate goes around the tube,
    with an opening of its outline, as an external diaphragm; or the tube is cut and the plate
    goes through it whole, as a through plate. They fit without clearance and have to be
    welded."""

    member: str
    to: str
    """The plate."""
    whole: str = "member"
    """What is not cut: the ``member``, or the ``plate``. In this case the walls of the tube are
    left in stretches: the one closest to the node keeps their names, and the others take
    ``_2``, ``_3``…"""


@dataclass
class Shape:
    """A length of a rolled shape as a fitting: the angles of a shear connection, a seat..."""

    name: str
    section: str
    length: float
    origin: Vector = (0.0, 0.0, 0.0)
    """Middle of its length, at its back: heel of an angle, back of a channel; the centre of the
    others. In the axes of the joint."""
    u: Vector = (1.0, 0.0, 0.0)
    """Direction of its length, its x axis."""
    v: Vector = (0.0, 0.0, 1.0)
    """Direction of its z axis: the long leg of an angle goes this way from the heel, and the
    other one along v × u."""
    member: str = ""
    """When given, ``origin``, ``u`` and ``v`` are in the axes of that member."""
    cut_to: tuple[str, ...] = ()
    """Pieces whose faces cut it; what remains is the side of its origin."""
    gap: float = 0.0
    """Space between the backs of a double angle; 0: that of its label."""
    grade: str = "ASTM A36"


@dataclass
class Plate:
    """A flat plate given by its outline."""

    name: str
    thickness: float
    outline: tuple[Point2, ...]
    """Corners in the axes ``u`` and ``v``, counterclockwise."""
    origin: Vector = (0.0, 0.0, 0.0)
    """Point of the middle plane of the plate, in the axes of the joint."""
    u: Vector = (1.0, 0.0, 0.0)
    v: Vector = (0.0, 0.0, 1.0)
    member: str = ""
    """When given, ``origin``, ``u`` and ``v`` are in the axes of that member."""
    cut_to: tuple[str, ...] = ()
    """Pieces whose faces cut the plate. What remains is the side of the far end of ``member``
    or, without it, that of the middle of the outline."""
    grade: str = "ASTM A572 Gr. 50"


@dataclass
class EndPlate:
    """A plate against the face of a piece at the end of a member, which is cut to it. It
    still needs its bolts and its welds."""

    name: str
    member: str
    to: str
    thickness: float
    width: float
    top: float
    """Edges of the plate from the axis of the member, along the plate."""
    bottom: float
    grade: str = "ASTM A572 Gr. 50"


@dataclass
class Bolts:
    """A group of bolts through two or more parallel pieces in contact. A bolt may also cross a
    tube from side to side: then each wall works with what is on it, and its tension joins the
    first piece to the last one."""

    name: str
    pieces: tuple[str, ...]
    """In any order: the bolt goes through them as they are placed."""
    points: tuple[Point2, ...]
    """In the axes ``u`` and ``v`` from ``origin``."""
    diameter: float
    origin: Vector = (0.0, 0.0, 0.0)
    u: Vector = (1.0, 0.0, 0.0)
    v: Vector = (0.0, 0.0, 1.0)
    member: str = ""
    """When given, ``origin``, ``u`` and ``v`` are in the axes of that member."""
    hole: float = 0.0
    """Diameter of the hole; 0: standard (AISC 360-22 Table J3.3)."""
    grade: str = "ASTM F3125 Gr. A325"
    threads: str = "N"
    shear: float = 0.0
    """Nominal shear strength of a blind bolt, from its manufacturer [N]; with it the bolt is a
    blind one, and ``grade`` and ``threads`` are not used."""
    tension: float = 0.0
    """Nominal tension strength of a blind bolt [N]; 0: not given, and it is not checked."""
    phi: float = 0.75
    """Resistance factor of a blind bolt; its safety factor is 1.5/phi."""


@dataclass
class Weld:
    """Welds along the edges of a piece that touch another one. Either can be a whole member or
    fitting: then all its walls that touch."""

    name: str
    piece: str
    to: str
    size: float = 0.0
    """Leg of the fillets; 0: complete penetration, as strong as the piece."""
    sides: int = 2
    """Fillets of an edge that meets the other piece at an angle: on both faces, or on the
    first (1) or the second (-1) one. An edge that lies flat on the piece takes one."""
    edges: tuple[int, ...] = ()
    """Edges of the outline to weld; empty: all those that touch the other piece."""
    electrode: str = "E70XX"
    start: float = 0.0
    """Length of each edge without weld, from its end closest to the node."""
    length: float = 0.0
    """Length of the weld in each edge from there; 0: up to its other end."""
    bearing: bool = False
    """The edge is finished to bear: it presses on the other piece and its fillets take the rest."""
    throat: float = 0.0
    """Effective throat of a groove weld of partial penetration, both sides together; instead of
    ``size``."""
    flare: str = ""
    """Welding process of a flare-bevel groove weld between the rounded corner of a rectangular
    tube, whose wall is ``piece``, and a flat piece that lies on that wall: it gives the throat
    (AISC 360-22 Table J2.2). Instead of ``size`` and ``throat``."""


@dataclass
class Concrete:
    """A foundation, wall or column of concrete with a plate on one of its faces. It holds the
    joint, and it is elastic: its strength is checked with the formulas of ACI 318-19."""

    name: str
    plate: str
    """The plate that bears on it."""
    side: int = -1
    """Face of the plate on the concrete, by the sign of its normal."""
    fc: float = 28.0
    thickness: float = 0.0
    """Depth of the concrete behind the plate."""
    edges: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    """From the centre of the plate to each edge of the concrete, towards −u, +u, −v and +v of
    the plate; 0: the concrete goes on, as in a wall."""
    held: str = "back"
    """Where the rest of the structure holds it: at its ``back``, as a footing or a pedestal, or
    at its ``sides``, those without an edge or, when it has all of them, those of its longest
    direction."""
    grout: float = 0.0
    """Thickness of the grout between the plate and the concrete."""
    friction: float = 0.0
    """Coefficient of friction of the plate; it takes the shear when neither anchors nor a lug
    do."""
    embedded: bool = False
    """The plate is inside the concrete, flush with its face."""
    far: str = ""
    """Plate on the opposite face, where bolts through the concrete end."""
    cracked: bool = True
    supplementary: bool = False
    """Reinforcement that ties the breakout: its factor is 0.75 instead of 0.70."""
    lightweight: float = 1.0
    area_ratio: float = 0.0
    """A2/A1 for its bearing strength; 0: that of the ``edges``."""
    seismic: str = ""
    """Design of its anchors for the earthquake (ACI 318-19 §17.10): ``overstrength``, for that
    of the combinations with Ω0 or of the capacity design; ``ductile``, with the steel of the
    anchors as what yields in tension; empty: none."""


ANCHOR_KINDS = ("rod", "stud", "through")


@dataclass
class Anchors:
    """Anchor rods with a head or a nut inside the concrete, headed studs welded to the plate, or
    bolts through the concrete up to its far plate."""

    name: str
    concrete: str
    points: tuple[Point2, ...]
    """From the centre of the plate, along its u and v axes."""
    diameter: float
    kind: str = "rod"
    hef: float = 0.0
    """From the face of the concrete to the head; not used by the bolts through it. That of a stud
    includes the plate when it is flush with the concrete."""
    grade: str = "ASTM F1554 Gr. 36"
    """Of a rod or a bolt."""
    Fy: float = 351.6
    Fu: float = 448.2
    """Of a stud [MPa]."""
    shear: bool = False
    """The anchors take the shear: studs, rods with their washers welded to the plate, or bolts
    with their holes full of grout."""
    hole: float = 0.0
    """In the plate; 0: that of AISC Manual Table 14-2 for a rod, a standard one for a bolt."""
    washer: float = 0.0
    """Side of the plate washer; 0: that of the same table, or 2 d for a bolt."""
    head: float = 0.0
    """Bearing area of the head [mm²]; 0: that of a heavy hex nut, or of a standard stud."""


@dataclass
class Lug:
    """A shear lug: a plate under the base plate, inside the concrete, that takes the shear. Not
    drawn as a piece: it is stiff next to the concrete."""

    name: str
    concrete: str
    width: float = 0.0
    """Across the shear."""
    embedment: float = 0.0
    """In the concrete, without the grout."""
    thickness: float = 0.0
    direction: str = "u"
    """Direction of the shear that it takes, along the ``u`` or the ``v`` axis of the plate, or
    ``both`` when it is a cross."""
    at: Point2 = (0.0, 0.0)
    weld: float = 0.0
    """Leg of the fillets on both of its faces; 0: complete penetration."""
    grade: str = "ASTM A572 Gr. 50"
    electrode: str = "E70XX"


OPERATIONS = {c.__name__: c for c in (Cut, Cope, Reduce, Taper, Slot, Cross, Plate, EndPlate, Shape,
                                       Bolts, Weld, Concrete, Anchors, Lug)}
Operation = (Cut | Cope | Reduce | Taper | Slot | Cross | Plate | EndPlate | Shape | Bolts | Weld
             | Concrete | Anchors | Lug)


@dataclass
class Forces:
    """Forces of a combination on the end of a member."""

    member: str
    N: float = 0.0
    Vy: float = 0.0
    Vz: float = 0.0
    Mx: float = 0.0
    My: float = 0.0
    Mz: float = 0.0
    position: float = 0.0
    """Section of the member where they are given, from the node."""


@dataclass
class FreeJoint:
    name: str
    members: list[Member] = field(default_factory=list)
    operations: list[Operation] = field(default_factory=list)

    def member(self, name: str) -> Member:
        for m in self.members:
            if m.name == name:
                return m
        raise JointError(f"no hay ninguna barra llamada «{name}»")

    def to_dict(self) -> dict:
        return {"type": "free_joint", "name": self.name,
                "members": [asdict(m) for m in self.members],
                "operations": [{"op": type(o).__name__, **asdict(o)} for o in self.operations]}

    @classmethod
    def from_dict(cls, data: dict) -> FreeJoint:
        operations = []
        for row in data.get("operations", ()):
            kind = OPERATIONS.get(row.get("op", ""))
            if kind is None:
                raise JointError(f"operación desconocida: «{row.get('op', '')}»")
            operations.append(_load(kind, {k: v for k, v in row.items() if k != "op"}))
        return cls(data["name"], [_load(Member, m) for m in data.get("members", ())], operations)


def _tuples(value):
    return tuple(_tuples(v) for v in value) if isinstance(value, Iterable) and \
        not isinstance(value, str) else value


def _load(kind, row: dict):
    known = {f.name for f in fields(kind)}
    unknown = set(row) - known
    if unknown:
        raise JointError(f"{kind.__name__}: datos desconocidos {', '.join(sorted(unknown))}")
    return kind(**{k: _tuples(v) for k, v in row.items()})
