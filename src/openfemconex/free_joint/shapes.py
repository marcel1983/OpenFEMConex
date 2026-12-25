# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The rolled shapes of a free joint as flat walls: W, channels, angles, double angles and
rectangular HSS. The fillets, the slope of the flanges of a channel and the rounded corners of a
tube are left out: its walls meet at sharp corners."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache, cached_property

import numpy as np
from openconex.core.shapes import aisc_shapes

from openfemconex.free_joint.model import JointError

__all__ = ["FAMILIES", "GRADES", "Profile", "Wall", "family_of", "labels", "profile_of"]

FAMILIES = {"W": ("W", "M", "S", "HP"), "HSS": ("HSS",), "C": ("C", "MC"), "L": ("L",),
            "2L": ("2L",)}
"""Kind of shape -> types of the AISC catalogue."""
GRADES = {"W": "ASTM A992", "HSS": "ASTM A500 Gr. C (rectangular)", "C": "ASTM A36",
          "L": "ASTM A36", "2L": "ASTM A36"}
"""Usual steel of each kind."""


@dataclass(frozen=True)
class Wall:
    """A flat wall of a shape, in the plane x-``way`` of the member."""

    part: str
    way: str
    """Axis along its width: ``y`` or ``z``."""
    y: float
    z: float
    """Its centre, from the centroid of the shape."""
    width: float
    thickness: float
    outward: int = 0
    """In a tube, side of its other axis (z or y) where its outside is."""


@dataclass(frozen=True)
class Profile:
    label: str
    kind: str
    """A key of :data:`FAMILIES`."""
    walls: tuple[Wall, ...]
    junctions: tuple[tuple[str, str], ...]
    """(wall, wall whose face its edges reach): one body."""
    depth: float
    width: float
    back: tuple[float, float]
    """From the centroid, in y and z: the heel of an angle, the middle of the back of a channel,
    the middle of the backs of a double angle at its heels. In the others, the centroid."""

    def wall(self, part: str) -> Wall:
        return next(w for w in self.walls if w.part == part)

    @cached_property
    def area(self) -> float:
        return sum(w.width * w.thickness for w in self.walls)

    def _sizes(self, axis: str) -> np.ndarray:
        """(centre, size) of each wall along an axis, and its size across."""
        return np.array([(getattr(w, axis), *((w.width, w.thickness) if w.way == axis
                                              else (w.thickness, w.width))) for w in self.walls])

    def inertia(self, about: str) -> float:
        """Moment of inertia about the y or the z axis [mm⁴]."""
        c, a, b = self._sizes("z" if about == "y" else "y").T
        return float((b * a ** 3 / 12 + a * b * c ** 2).sum())

    def plastic(self, about: str) -> float:
        """Plastic modulus about the y or the z axis [mm³]."""
        c, a, b = self._sizes("z" if about == "y" else "y").T
        marks = np.unique(np.concatenate([c - a / 2, c + a / 2]))

        def below(x: float) -> float:
            return float((b * np.clip(x - (c - a / 2), 0, a)).sum())

        areas = [below(x) for x in marks]
        neutral = float(np.interp(self.area / 2, areas, marks))
        low, high = c - a / 2 - neutral, c + a / 2 - neutral
        return float((b * (high * abs(high) - low * abs(low)) / 2).sum())

    def shear_area(self, axis: str) -> float:
        """Area of the walls along the y or the z axis, over the whole depth of the shape."""
        if axis == "z":
            return sum(self.depth * w.thickness for w in self.walls if w.way == "z")
        return sum(w.width * w.thickness for w in self.walls if w.way == "y")

    def straight(self, about: str) -> bool:
        """Whether a moment about the y or the z axis bends the shape in the plane square to it
        alone, as one body."""
        return self.kind in ("W", "HSS", "C") or (self.kind == "2L" and about == "y")

    @property
    def torsion(self) -> float:
        """Plastic modulus for torsion over the shear yield stress, times 0.6 [mm³]: of the
        closed section or, in an open one, that of its flanges bent about z."""
        if self.kind == "HSS":
            t = self.walls[0].thickness
            return 0.6 * 2 * t * (self.depth - t) * (self.width - t)
        return self.plastic("z")


def family_of(section: str) -> str:
    """Kind of a shape by its label; empty when the program does not model it."""
    try:
        kind = aisc_shapes().get(section).type
    except Exception:
        return ""
    return next((k for k, types in FAMILIES.items() if kind in types), "")


@cache
def labels(kind: str) -> list[str]:
    """Shapes of a kind in the AISC catalogue."""
    base = aisc_shapes()
    out = [label for t in FAMILIES[kind] for label in base.labels(t)]
    if kind == "HSS":
        out = [label for label in out if base.get(label).properties["Ht"]]
    return out


def _centred(walls: list[Wall]) -> tuple[tuple[Wall, ...], tuple[float, float]]:
    """The walls from their centroid, and the origin they had."""
    area = [w.width * w.thickness for w in walls]
    y, z = (sum(a * getattr(w, k) for a, w in zip(area, walls, strict=True)) / sum(area)
            for k in ("y", "z"))
    return tuple(Wall(w.part, w.way, w.y - y, w.z - z, w.width, w.thickness, w.outward)
                 for w in walls), (-y, -z)


def _angle(b: float, d: float, t: float, side: int = 1, back: float = 0.0, mark: str = ""
           ) -> list[Wall]:
    """Leg ``b`` along z and leg ``d`` towards ``side`` of y, with the heel at y = ``back``."""
    return [Wall("leg_z" + mark, "z", back + side * t / 2, b / 2, b, t),
            Wall("leg_y" + mark, "y", back + side * (d + t) / 2, t / 2, d - t, t)]


@cache
def profile_of(section: str, gap: float = 0.0) -> Profile:
    """``gap``: space between the backs of a double angle; 0: that of its label."""
    kind = family_of(section)
    if not kind:
        raise JointError(f"no se encontró el perfil «{section}»")
    s = aisc_shapes().get(section)
    p = s.properties
    origin = (0.0, 0.0)
    if kind == "W":
        i = s.to_ishape()
        depth, width, h = i.d, i.bf, i.d - 2 * i.tf
        walls = [Wall("web", "z", 0.0, 0.0, h, i.tw),
                 *(Wall(n, "y", 0.0, k * (i.d - i.tf) / 2, i.bf, i.tf)
                   for n, k in (("top", 1), ("bottom", -1)))]
        junctions = [("web", "top"), ("web", "bottom")]
    elif kind == "HSS":
        depth, width, t = p["Ht"], p["B"], p["tdes"]
        if not depth or not width:
            raise JointError(f"«{section}»: de los HSS, solo los rectangulares y cuadrados")
        walls = [*(Wall(n, "y", 0.0, k * (depth - t) / 2, width, t, k)
                   for n, k in (("face_zp", 1), ("face_zn", -1))),
                 *(Wall(n, "z", k * (width - t) / 2, 0.0, depth - 2 * t, t, k)
                   for n, k in (("face_yp", 1), ("face_yn", -1)))]
        junctions = [(a, b) for a in ("face_yp", "face_yn") for b in ("face_zp", "face_zn")]
    elif kind == "C":
        depth, width, tw, tf = p["d"], p["bf"], p["tw"], p["tf"]
        walls = [Wall("web", "z", tw / 2, 0.0, depth - 2 * tf, tw),
                 *(Wall(n, "y", width / 2, k * (depth - tf) / 2, width, tf)
                   for n, k in (("top", 1), ("bottom", -1)))]
        junctions = [("web", "top"), ("web", "bottom")]
        walls, origin = _centred(walls)
    elif kind == "L":
        depth, width, t = p["b"], p["d"], p["t"]
        walls, origin = _centred(_angle(depth, width, t))
        junctions = [("leg_y", "leg_z")]
    else:
        leg, across, t = p["d"], p["b"], p["t"]
        space = gap or _label_gap(section)
        depth, width = leg, 2 * across + space
        walls, origin = _centred(_angle(leg, across, t, 1, space / 2, "1")
                                 + _angle(leg, across, t, -1, -space / 2, "2"))
        junctions = [("leg_y1", "leg_z1"), ("leg_y2", "leg_z2")]
    return Profile(section, kind, tuple(walls), tuple(junctions), depth, width, origin)


def _label_gap(section: str) -> float:
    """Space between the angles in a label such as 2L4X3X3/8X3/8LLBB [mm]."""
    from fractions import Fraction

    parts = section.upper().removesuffix("LLBB").removesuffix("SLBB").split("X")
    if len(parts) < 4:
        return 0.0
    return 25.4 * float(sum(Fraction(v) for v in parts[3].split("-")))
