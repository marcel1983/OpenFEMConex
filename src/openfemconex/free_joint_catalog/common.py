# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""What the converters of the catalogue share: the result, and the small operations that they
repeat. Units: N, mm."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np
from openconex.core.model import BoltSpec
from openconex.core.own_shapes import own_label, own_sizes

from openfemconex.free_joint import Bolts, FreeJoint, Plate, Shape, Weld

__all__ = ["INCH", "Conversion", "NotYet", "bolts", "continuity", "disc", "double", "edge",
           "fitting", "pieces_of", "rect", "rib", "ring", "square", "threads"]

INCH = 25.4


class NotYet(ValueError):
    """The free joint cannot hold this connection yet; the message says what is missing."""


@dataclass
class Conversion:
    """A connection of the catalogue rebuilt as a free joint."""

    joint: FreeJoint
    loads: Mapping[str, tuple[tuple[str, str, float], ...]]
    """What each force of the catalogue is here: (member, component, factor)."""
    load_at: Mapping[str, float] = field(default_factory=dict)
    """Section of each member where its forces are given, from the node."""
    notes: list[str] = field(default_factory=list)
    """What of the connection stays out."""
    seismic: dict[str, dict[str, Any]] = field(default_factory=dict)
    """Role of each member in the seismic system: the fields of its row (lengths in mm, forces
    in N)."""


def rect(x0: float, x1: float, y0: float, y1: float) -> tuple[tuple[float, float], ...]:
    (x0, x1), (y0, y1) = sorted((x0, x1)), sorted((y0, y1))
    return (x0, y0), (x1, y0), (x1, y1), (x0, y1)


def disc(diameter: float, sides: int = 24) -> tuple[tuple[float, float], ...]:
    """A regular polygon with the area of a circle."""
    r = diameter / 2 * math.sqrt(2 * math.pi / sides / math.sin(2 * math.pi / sides))
    return tuple((r * math.cos(2 * math.pi * (k + 0.5) / sides),
                  r * math.sin(2 * math.pi * (k + 0.5) / sides)) for k in range(sides))


def ring(spacing: float, count: int, middle: float = 0.0) -> list[float]:
    """``count`` positions at ``spacing``, centred at ``middle``."""
    return [middle + (i - (count - 1) / 2) * spacing for i in range(count)]


def double(angle: str, back: float, other: float) -> str:
    """The section of two equal angles with their legs of length ``back`` against each other."""
    if found := own_sizes(angle):
        return own_label("2L", (back, other, found[1][2]), angle.strip().lower().endswith("in"))
    return f"2{angle}" + ("" if back == other else "LLBB" if back > other else "SLBB")


def threads(bolt: BoltSpec) -> str:
    return str(getattr(bolt.threads, "value", bolt.threads))


def bolts(name: str, pieces: Iterable[str], points: Iterable[tuple[float, float]],
          bolt: BoltSpec, **place: Any) -> Bolts:
    return Bolts(name, tuple(pieces), tuple((float(u), float(v)) for u, v in points),
                 bolt.diameter, grade=bolt.grade, threads=threads(bolt), **place)


def edge(joint: FreeJoint, piece: str, toward) -> int:
    """The edge of a piece that looks most ``toward`` a direction of the joint; of several, the
    farthest one."""
    trial = replace(joint, operations=[o for o in joint.operations if not isinstance(o, Weld)])
    p = pieces_of(trial)[piece]
    d = np.asarray(toward, dtype=float)
    d = d / np.linalg.norm(d)
    return max(range(len(p.outline)),
               key=lambda i: (round(float(-p.inward(i) @ d), 3), float(p.world(p.edge(i)[0]) @ d)))


def pieces_of(joint: FreeJoint):
    """The pieces of a joint that may still have loose ones, or nothing that holds it."""
    from openfemconex.free_joint.pieces import _Resolver

    if not any(m.supported for m in joint.members):
        first, *others = joint.members
        joint = replace(joint, members=[replace(first, supported=True), *others])
    r = _Resolver(joint)
    for op in joint.operations:
        getattr(r, type(op).__name__)(op)
    return r.pieces


def continuity(member: str, shape, levels: Mapping[str, float], thickness: float, *,
               width: float = 0.0, length: float = 0.0, clip: float = 0.0, weld: float = 0.0,
               web_weld: float = 0.0, grade: str = "ASTM A572 Gr. 50", way: float = 1.0,
               doubler: float = 0.0, electrode: str = "E70XX", sides=(1, -1),
               name: str = "rigidizador") -> list[Plate | Weld]:
    """Plates across the web of a W at the ``levels`` along its axis, on both sides of the web.
    ``way`` is the flange (sign of z) that a plate of partial ``length`` touches; ``doubler``:
    thickness of a web plate at +y."""
    out: list[Plate | Weld] = []
    inner = shape.d / 2 - shape.tf
    for level, x in levels.items():
        for side in sides:
            y0 = shape.tw / 2 + (doubler if side > 0 else 0.0)
            y1 = shape.tw / 2 + width if width else shape.bf / 2
            c = min(clip, (y1 - y0) / 2)
            far = -inner if not length else inner - length
            half = [(y1, inner), (y0 + c, inner), (y0, inner - c)]
            half += [(y0, far + c), (y0 + c, far), (y1, far)] if not length else \
                [(y0, far), (y1, far)]
            points = [(side * y, way * z) for y, z in half]
            points = [p for i, p in enumerate(points) if p != points[i - 1]]
            key = f"{name} {level}{'+' if side > 0 else '−'}"
            out.append(Plate(key, thickness, tuple(points), (x, 0.0, 0.0), (0.0, 1.0, 0.0),
                             (0.0, 0.0, 1.0), member=member, grade=grade))
            flanges = ("top", "bottom") if not length else (("top",) if way > 0 else ("bottom",))
            for part in flanges:
                out.append(Weld(f"{key} {'ala' if part == 'top' else 'ala 2'}", key,
                                f"{member}.{part}", weld, electrode=electrode))
            web = f"{member}.web" if not (doubler and side > 0) else f"{member} refuerzo"
            out.append(Weld(f"{key} alma", key, web, web_weld, electrode=electrode))
    return out


def fitting(name: str, section: str, length: float, origin, u, v, grade: str,
            gap: float = 0.0) -> Shape:
    return Shape(name, section, length, tuple(float(q) for q in origin),
                 tuple(float(q) for q in u), tuple(float(q) for q in v), gap=gap, grade=grade)


def rib(name: str, thickness: float, corner, out, along, height: float, length: float,
        grade: str) -> Plate:
    """A triangular stiffener with its square ``corner`` where a plate meets a member: ``height``
    in the direction ``out`` and ``length`` in the direction ``along``. Its two tips are cut
    square, as they are fabricated."""
    land = min(12.0, height / 4, length / 4)
    points = ((0.0, 0.0), (length, 0.0), (length, land), (land, height), (0.0, height))
    a, b = np.asarray(along, dtype=float), np.asarray(out, dtype=float)
    return Plate(name, thickness, points, tuple(map(float, corner)), tuple(map(float, a)),
                 tuple(map(float, b)), grade=grade)


def square(tube) -> bool:
    """Whether a tube has flat walls."""
    return str(getattr(tube.kind, "value", tube.kind)) not in ("round", "O")
