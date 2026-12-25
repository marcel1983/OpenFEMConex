# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The shapes of a free joint as flat walls: W, tees, channels, angles, double angles, tubes and
built-up I shapes. The fillets, the slope of the flanges of a channel and the rounded corners of a
rectangular tube are left out: its walls meet at sharp corners. A round tube is a regular polygon
with its area; its walls are joined edge to edge."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import cache, cached_property

import numpy as np
from openconex.core.shapes import aisc_shapes

from openfemconex.free_joint.model import JointError

__all__ = ["FAMILIES", "GRADES", "Profile", "Wall", "family_of", "labels", "profile_of"]

FAMILIES = {"W": ("W", "M", "S", "HP"), "HSS": ("HSS",), "O": ("HSS", "PIPE"),
            "T": ("WT", "MT", "ST"), "C": ("C", "MC"), "L": ("L",), "2L": ("2L",), "I": ()}
"""Kind of shape -> types of the AISC catalogue. ``O``: round tubes; ``I``: built-up, by their
dimensions (:func:`built_up`)."""
GRADES = {"W": "ASTM A992", "O": "ASTM A500 Gr. C (round)", "T": "ASTM A992",
          "I": "ASTM A572 Gr. 50", "HSS": "ASTM A500 Gr. C (rectangular)", "C": "ASTM A36",
          "L": "ASTM A36", "2L": "ASTM A36"}
"""Usual steel of each kind."""


@dataclass(frozen=True)
class Wall:
    """A flat wall of a shape, in the plane x-``way`` of the member."""

    part: str
    way: str
    """Axis along its width: ``y``, ``z`` or, in a round tube, ``o``: square to its radius."""
    y: float
    z: float
    """Its centre, from the centroid of the shape."""
    width: float
    thickness: float
    outward: int = 0
    """In a tube, side of its other axis (z or y) where its outside is."""

    @property
    def along(self) -> tuple[float, float]:
        """Direction of its width, in y and z."""
        if self.way == "o":
            r = math.hypot(self.y, self.z)
            return -self.z / r, self.y / r
        return (1.0, 0.0) if self.way == "y" else (0.0, 1.0)


@dataclass(frozen=True)
class Profile:
    label: str
    kind: str
    """A key of :data:`FAMILIES`."""
    walls: tuple[Wall, ...]
    junctions: tuple[tuple[str, str], ...]
    """(wall, wall whose face or, in a round tube, whose edge its edges reach): one body."""
    depth: float
    width: float
    back: tuple[float, float]
    """From the centroid, in y and z: the heel of an angle, the middle of the back of a channel,
    the middle of the face of the flange of a tee, that of the backs of a double angle at its
    heels. In the others, the centroid."""

    def wall(self, part: str) -> Wall:
        return next(w for w in self.walls if w.part == part)

    @cached_property
    def area(self) -> float:
        return sum(w.width * w.thickness for w in self.walls)

    @property
    def _ring(self) -> tuple[float, float]:
        """Mean radius and thickness of a round tube."""
        t = self.walls[0].thickness
        return (self.depth - t) / 2, t

    def _sizes(self, axis: str) -> np.ndarray:
        """(centre, size) of each wall along an axis, and its size across."""
        return np.array([(getattr(w, axis), *((w.width, w.thickness) if w.way == axis
                                              else (w.thickness, w.width))) for w in self.walls])

    def inertia(self, about: str) -> float:
        """Moment of inertia about the y or the z axis [mm⁴]."""
        if self.kind == "O":
            r, t = self._ring
            return math.pi * r * t * (r ** 2 + t ** 2 / 4)
        c, a, b = self._sizes("z" if about == "y" else "y").T
        return float((b * a ** 3 / 12 + a * b * c ** 2).sum())

    def plastic(self, about: str) -> float:
        """Plastic modulus about the y or the z axis [mm³]."""
        if self.kind == "O":
            r, t = self._ring
            return 4 * r ** 2 * t + t ** 3 / 3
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
        if self.kind == "O":  # the plastic one of a ring, 2/pi of its area
            r, t = self._ring
            return 4 * r * t
        if axis == "z":
            return sum(self.depth * w.thickness for w in self.walls if w.way == "z")
        return sum(w.width * w.thickness for w in self.walls if w.way == "y")

    def straight(self, about: str) -> bool:
        """Whether a moment about the y or the z axis bends the shape in the plane square to it
        alone, as one body."""
        return self.kind in ("W", "I", "HSS", "O", "C") or (self.kind in ("2L", "T")
                                                             and about == "y")

    @property
    def torsion(self) -> float:
        """Plastic modulus for torsion over the shear yield stress, times 0.6 [mm³]: of the
        closed section or, in an open one, that of its flanges bent about z."""
        if self.kind == "O":
            r, t = self._ring
            return 0.6 * 2 * math.pi * r ** 2 * t
        if self.kind == "HSS":
            t = self.walls[0].thickness
            return 0.6 * 2 * t * (self.depth - t) * (self.width - t)
        return self.plastic("z")


_NUMBER = r"\d+(?:\.\d+)?(?:-\d+/\d+)?|\d+/\d+"
BUILT_UP_EXAMPLE = "PL600X200X20X12"
_BUILT_UP = re.compile(rf"PL\s*({_NUMBER})X({_NUMBER})X({_NUMBER})X({_NUMBER})\s*(MM|IN|)$")


def _value(text: str) -> float:
    whole, _, rest = text.rpartition("-")
    top, _, under = rest.partition("/")
    return float(whole or 0) + float(top) / float(under or 1)


def built_up(section: str) -> tuple[float, float, float, float] | None:
    """(depth, width, flange, web) [mm] of an I shape of plates named by them, such as
    ``PL600X200X20X12`` in mm or ``PL24X8X3/4X1/2in``; None when it is not one."""
    found = _BUILT_UP.match(section.strip().upper().replace("×", "X").replace(" X ", "X"))
    if not found:
        return None
    k = 25.4 if found[5] == "IN" else 1.0
    d, b, tf, tw = (k * _value(v) for v in found.groups()[:4])
    if min(d, b, tf, tw) <= 0 or 2 * tf >= d or tw >= b:
        raise JointError(f"«{section}»: esas medidas no forman un perfil I (peralte, ancho, ala y "
                         "alma)")
    return d, b, tf, tw


def family_of(section: str) -> str:
    """Kind of a shape by its label; empty when the program does not model it."""
    try:
        if built_up(section):
            return "I"
        s = aisc_shapes().get(section)
        kind = s.type
    except Exception:
        return ""
    if kind in FAMILIES["O"] and not s.properties.get("Ht"):
        return "O"
    return next((k for k, types in FAMILIES.items() if kind in types), "")


@cache
def labels(kind: str) -> list[str]:
    """Shapes of a kind in the AISC catalogue."""
    if kind == "I":
        return [BUILT_UP_EXAMPLE]
    base = aisc_shapes()
    out = [label for t in FAMILIES[kind] for label in base.labels(t)]
    if kind in ("HSS", "O"):
        out = [label for label in out
               if bool(base.get(label).properties.get("Ht")) == (kind == "HSS")]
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


FACET = 45.0
"""Widest wall of the polygon of a round tube [mm]."""


def _round(diameter: float, t: float) -> tuple[list[Wall], list[tuple[str, str]]]:
    """Walls of a round tube, named by the angle of their middle from y to z. There is one square
    to each axis, so that a plate through the tube crosses the middle of a wall."""
    r = (diameter - t) / 2
    n = 4 * max(2, math.ceil(math.pi * r / FACET / 2))
    half = math.pi / n
    apothem = r * math.sqrt(half / math.tan(half))  # same area
    width = 2 * apothem * math.tan(half)
    names = [f"face_{round(360 * k / n)}" for k in range(n)]
    walls = [Wall(name, "o", apothem * math.cos(2 * half * k), apothem * math.sin(2 * half * k),
                  width, t, 1) for k, name in enumerate(names)]
    return walls, [(a, b) for a, b in zip(names, names[1:] + names[:1], strict=True)]


@cache
def profile_of(section: str, gap: float = 0.0) -> Profile:
    """``gap``: space between the backs of a double angle; 0: that of its label."""
    sizes, kind = built_up(section), family_of(section)
    if not kind:
        raise JointError(f"no se encontró el perfil «{section}»")
    s = None if sizes else aisc_shapes().get(section)
    p = s.properties if s else {}
    origin = (0.0, 0.0)
    if kind in ("W", "I"):
        if s:
            i = s.to_ishape()
            sizes = i.d, i.bf, i.tf, i.tw
        assert sizes is not None
        depth, width, tf, tw = sizes
        walls = [Wall("web", "z", 0.0, 0.0, depth - 2 * tf, tw),
                 *(Wall(n, "y", 0.0, k * (depth - tf) / 2, width, tf)
                   for n, k in (("top", 1), ("bottom", -1)))]
        junctions = [("web", "top"), ("web", "bottom")]
    elif kind == "O":
        depth = width = p["OD"]
        walls, junctions = _round(depth, p["tdes"])
    elif kind == "T":
        depth, width, tf, tw = p["d"], p["bf"], p["tf"], p["tw"]
        walls, origin = _centred([Wall("flange", "y", 0.0, tf / 2, width, tf),
                                  Wall("stem", "z", 0.0, (depth + tf) / 2, depth - tf, tw)])
        junctions = [("stem", "flange")]
    elif kind == "HSS":
        depth, width, t = p["Ht"], p["B"], p["tdes"]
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
