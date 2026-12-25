# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The shapes of a free joint as flat walls: W, tees, channels, angles, double angles, tubes, and
I shapes and boxes of plates, of the AISC catalogue or by their own sizes. The fillets, the slope
of the flanges of a channel and the rounded corners of a rectangular tube are left out: its walls
meet at sharp corners. A round tube is a regular polygon with its area; its walls are joined edge
to edge."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache, cached_property

import numpy as np
from openconex.core.shapes import aisc_shapes

from openfemconex.free_joint.model import JointError

__all__ = ["FAMILIES", "GRADES", "OWN", "SIZES", "Own", "Profile", "Wall", "family_of", "labels",
           "own_label", "own_like", "own_sizes", "profile_of"]

FAMILIES = {"W": ("W", "M", "S", "HP"), "HSS": ("HSS",), "O": ("HSS", "PIPE"),
            "T": ("WT", "MT", "ST"), "C": ("C", "MC"), "L": ("L",), "2L": ("2L",), "I": (),
            "B": ()}
"""Kind of shape -> types of the AISC catalogue. ``O``: round tubes; ``I`` and ``B``: I shapes and
boxes of plates, only by their own sizes (:data:`OWN`)."""
GRADES = {"W": "ASTM A992", "O": "ASTM A500 Gr. C (round)", "T": "ASTM A992",
          "I": "ASTM A572 Gr. 50", "HSS": "ASTM A500 Gr. C (rectangular)", "C": "ASTM A36",
          "L": "ASTM A36", "2L": "ASTM A36",
          "B": "ASTM A572 Gr. 50"}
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
        return self.kind in ("W", "I", "HSS", "B", "O", "C") or (self.kind in ("2L", "T")
                                                             and about == "y")

    @property
    def torsion(self) -> float:
        """Plastic modulus for torsion over the shear yield stress, times 0.6 [mm³]: of the
        closed section or, in an open one, that of its flanges bent about z."""
        if self.kind == "O":
            r, t = self._ring
            return 0.6 * 2 * math.pi * r ** 2 * t
        if self.kind in ("HSS", "B"):
            tz, ty = (self.wall(k).thickness for k in ("face_zp", "face_yp"))
            return 0.6 * 2 * min(tz, ty) * (self.depth - tz) * (self.width - ty)
        return self.plastic("z")


@dataclass(frozen=True)
class Own:
    """A kind of section given by its own sizes, in a label such as ``RHS200X100X8``."""

    prefix: str
    kind: str
    """A key of :data:`FAMILIES`."""
    sizes: tuple[str, ...]
    """What each number of the label is, in its order: keys of :data:`SIZES`."""
    example: tuple[float, ...]
    unit: bool = False
    """The label always ends in its unit: without it, it would be one of the catalogue."""


SIZES = {
    "d": "Altura d", "b": "Ancho b", "f": "Ancho de las alas b_f", "tf": "Espesor de las alas t_f",
    "tw": "Espesor del alma t_w", "bt": "Ancho del ala +z, b_1", "tt": "Espesor del ala +z, t_1",
    "bb": "Ancho del ala −z, b_2", "tb": "Espesor del ala −z, t_2",
    "tz": "Espesor de las placas ±z, t_1", "ty": "Espesor de las placas ±y, t_2",
    "D": "Diámetro exterior D", "a": "Lado b", "lz": "Ala en z, a", "ly": "Ala en y, b",
    "t": "Espesor t"}
OWN = {
    "I": Own("PL", "I", ("d", "f", "tf", "tw"), (600, 200, 20, 12)),
    "I2": Own("PI", "I", ("d", "bt", "tt", "bb", "tb", "tw"), (600, 200, 16, 300, 25, 12)),
    "BOX": Own("BOX", "B", ("d", "b", "tz", "ty"), (400, 300, 20, 16)),
    "CHS": Own("CHS", "O", ("D", "t"), (168.3, 8)),
    "RHS": Own("RHS", "HSS", ("d", "b", "t"), (200, 100, 8)),
    "SHS": Own("SHS", "HSS", ("a", "t"), (150, 8)),
    "U": Own("U", "C", ("d", "f", "tf", "tw"), (200, 75, 11, 8)),
    "L": Own("L", "L", ("lz", "ly", "t"), (100, 75, 8), unit=True),
    "2L": Own("2L", "2L", ("lz", "ly", "t"), (100, 75, 8), unit=True),
    "T": Own("T", "T", ("d", "f", "tf", "tw"), (200, 200, 16, 10)),
}
"""Sections by their own sizes. The angle is a pair of legs: along z and along y."""

_NUMBER = r"\d+(?:\.\d+)?(?:-\d+/\d+)?|\d+/\d+"
_OWN = re.compile(rf"([A-Z0-9]*?[A-Z])\s*((?:{_NUMBER})(?:X(?:{_NUMBER}))+)\s*(MM|IN|)$")


def _value(text: str) -> float:
    whole, _, rest = text.rpartition("-")
    top, _, under = rest.partition("/")
    return float(whole or 0) + float(top) / float(under or 1)


@cache
def own_sizes(section: str, check: bool = True) -> tuple[str, tuple[float, ...]] | None:
    """(key of :data:`OWN`, sizes [mm]) of a label with its own sizes, in mm or, when it ends in
    ``in``, in inches: ``PL600X200X20X12``, ``PL24X8X3/4X1/2in``. None when it is not one.
    ``check``: refuse the sizes that do not make a section."""
    text = re.sub(r"\s*X\s*", "X", section.strip().upper().replace("×", "X"))
    found = _OWN.match(text)
    key = next((k for k, o in OWN.items() if found and o.prefix == found[1]), "")
    if not found or not key or OWN[key].unit and not found[3]:
        return None
    k = 25.4 if found[3] == "IN" else 1.0
    sizes = tuple(k * _value(v) for v in found[2].split("X"))
    if len(sizes) != len(OWN[key].sizes):
        return None
    if not check:
        return key, sizes
    v = dict(zip(OWN[key].sizes, sizes, strict=True))
    thick = {n: x for n, x in v.items() if n.startswith("t")}
    across = v.get("tz", v.get("tt", v.get("tf", v.get("t", 0.0)))) + \
        v.get("tz", v.get("tb", 0.0 if key == "T" else v.get("tf", v.get("t", 0.0))))
    side = {"BOX": 2 * v.get("ty", 0.0), "CHS": 2 * v.get("t", 0.0), "RHS": 2 * v.get("t", 0.0),
            "SHS": 2 * v.get("t", 0.0)}.get(key, v.get("tw", v.get("t", 0.0)))
    wide = min(x for n, x in v.items() if n not in thick and n not in ("d", "lz"))
    high = v.get("d", v.get("lz", wide))
    if key in ("L", "2L"):
        across = v["t"]
    if min(sizes) <= 0 or across >= high or side >= wide:
        raise JointError(f"«{section}»: esas medidas no forman una sección: revise los espesores "
                         "y el orden de los números")
    return key, sizes


def own_label(key: str, sizes: Sequence[float], inches: bool = False) -> str:
    """The label of a section by its own sizes [mm]."""
    own = OWN[key]
    unit = "in" if inches else "mm" if own.unit else ""
    return own.prefix + "X".join(f"{v / 25.4:.4f}".rstrip("0").rstrip(".") if inches else
                                 f"{v:.2f}".rstrip("0").rstrip(".") for v in sizes) + unit


def own_like(key: str, section: str) -> tuple[float, ...]:
    """Sizes [mm] to start a section of its own from another one: those of a shape alike or, when
    it is not alike, the example."""
    own = OWN[key]
    try:
        s = profile_of(section)
    except JointError:
        return own.example
    if s.kind != own.kind and {s.kind, own.kind} not in ({"W", "I"}, {"HSS", "B"}):
        return own.example
    parts = {w.part: w for w in s.walls}
    v: dict[str, float] = {"d": s.depth, "b": s.width, "a": max(s.depth, s.width), "D": s.depth}
    if s.kind in ("W", "I", "C"):
        top, bottom = parts["top"], parts["bottom"]
        v.update(f=top.width, tf=top.thickness, tw=parts["web"].thickness, bt=top.width,
                 tt=top.thickness, bb=bottom.width, tb=bottom.thickness)
    elif s.kind == "T":
        v.update(f=s.width, tf=parts["flange"].thickness, tw=parts["stem"].thickness)
    elif s.kind in ("HSS", "B"):
        v.update(t=parts["face_zp"].thickness, tz=parts["face_zp"].thickness,
                 ty=parts["face_yp"].thickness)
    else:
        t = s.walls[0].thickness
        v.update(t=t, lz=s.depth)
        if s.kind != "O":
            v["ly"] = next(w for n, w in parts.items() if n.startswith("leg_y")).width + t
    return tuple(v[k] for k in own.sizes)


def family_of(section: str) -> str:
    """Kind of a shape by its label; empty when the program does not model it."""
    try:
        if own := own_sizes(section):
            return OWN[own[0]].kind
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
    base = aisc_shapes()
    out = [label for t in FAMILIES[kind] for label in base.labels(t)]
    if kind in ("HSS", "O"):
        out = [label for label in out
               if bool(base.get(label).properties.get("Ht")) == (kind == "HSS")]
    return out + [own_label(k, o.example) for k, o in OWN.items() if o.kind == kind]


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
    own, kind = own_sizes(section), family_of(section)
    if not kind:
        raise JointError(f"no se encontró el perfil «{section}»")
    if own:
        s, p = None, dict(zip(OWN[own[0]].sizes, own[1], strict=True))
        p = {"Ht": p.get("d", p.get("a")), "B": p.get("b", p.get("a")), "OD": p.get("D"),
             "tdes": p.get("t"), "bf": p.get("f"), **p}
        if kind == "L":
            p.update(b=p["lz"], d=p["ly"])
        elif kind == "2L":
            p.update(d=p["lz"], b=p["ly"])
    else:
        s = aisc_shapes().get(section)
        p = s.properties
    origin = (0.0, 0.0)
    if kind in ("W", "I"):
        if s:
            i = s.to_ishape()
            p = {"d": i.d, "bf": i.bf, "tf": i.tf, "tw": i.tw}
        depth, tw = p["d"], p["tw"]
        upper, lower = ((p[b], p[t]) if b in p else (p["bf"], p["tf"])
                        for b, t in (("bt", "tt"), ("bb", "tb")))
        width = max(upper[0], lower[0])
        walls, _ = _centred([
            Wall("web", "z", 0.0, (lower[1] - upper[1]) / 2, depth - upper[1] - lower[1], tw),
            Wall("top", "y", 0.0, (depth - upper[1]) / 2, *upper),
            Wall("bottom", "y", 0.0, -(depth - lower[1]) / 2, *lower)])
        junctions = [("web", "top"), ("web", "bottom")]
    elif kind == "O":
        depth = width = p["OD"]
        walls, junctions = _round(depth, p["tdes"])
    elif kind == "T":
        depth, width, tf, tw = p["d"], p["bf"], p["tf"], p["tw"]
        walls, origin = _centred([Wall("flange", "y", 0.0, tf / 2, width, tf),
                                  Wall("stem", "z", 0.0, (depth + tf) / 2, depth - tf, tw)])
        junctions = [("stem", "flange")]
    elif kind in ("HSS", "B"):
        depth, width = p["Ht"], p["B"]
        tz, ty = (p["tz"], p["ty"]) if kind == "B" else (p["tdes"], p["tdes"])
        walls = [*(Wall(n, "y", 0.0, k * (depth - tz) / 2, width, tz, k)
                   for n, k in (("face_zp", 1), ("face_zn", -1))),
                 *(Wall(n, "z", k * (width - ty) / 2, 0.0, depth - 2 * tz, ty, k)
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
