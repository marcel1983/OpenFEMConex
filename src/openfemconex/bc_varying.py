# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Geometry of a beam of variable depth over a column (tapered or haunched), shared by the
CalculiX model (:mod:`openfemconex.bc_fem`) and the 3D picture
(:mod:`openfemconex.bc_scene`). Units: mm, degrees."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from openconex.connections.beam_on_column.support import BeamOnColumn
from openconex.connections.beam_on_column.variable_depth import VariableDepth
from openconex.core.model import IShape

__all__ = ["Varying", "varying_of"]


@dataclass(frozen=True)
class Varying:
    """Beam of variable depth in the axes of the model (z = 0 on the bottom flange, z = −d
    on the top one over the column). The mesh is built with the constant depth of the
    column and then its nodes are moved: the flanges keep their thickness and the web
    between them shrinks."""

    shape: IShape
    profile: VariableDepth
    bottom: tuple[float, float]
    """Angles of the bottom flange on the −x and +x sides [degrees]."""

    @property
    def upper(self) -> tuple[float, float, float]:
        """Width, flange and web thickness above the haunch (of the whole beam if none)."""
        b = self.profile.haunch.beam if self.profile.haunch else self.shape
        return b.bf, b.tf, b.tw

    @property
    def base(self) -> float:
        """Height of the haunch, 0 without it."""
        h = self.profile.haunch
        return self.shape.d - h.beam.d if h else 0.0

    def keys(self) -> tuple[list[float], list[float], list[float]]:
        half = self.profile.flat / 2
        xs = [-half, half]
        st = self.profile.stiffeners
        bf, tf, tw = self.upper
        ys = [-bf / 2, bf / 2, -tw / 2, tw / 2]
        zs = [-self.shape.d + tf]
        if self.base:
            zs += [-self.base, -self.base - tf]
        if st is not None:
            xs += [s * half + e * st.thickness / 2 for s in (-1, 1) for e in (-1, 1)]
            ys += [s * (self.shape.tw / 2 + st.width) for s in (-1, 1)]
            if not st.full_depth:
                zs.append(-self.shape.d / 2)
        return xs, ys, zs

    def inside(self, y: float, z: float) -> bool:
        s, u = self.shape, -z
        bf, tf, tw = self.upper
        if u < s.tf:
            return abs(y) < s.bf / 2
        if self.base and u < self.base:
            return abs(y) < s.tw / 2
        if u > s.d - tf or (self.base and u < self.base + tf):
            return abs(y) < bf / 2
        return abs(y) < tw / 2

    def stiffener(self, x: float, y: float, z: float) -> bool:
        st = self.profile.stiffeners
        if st is None:
            return False
        top = self.shape.d - self.upper[1] if st.full_depth else self.shape.d / 2
        return any(a and abs(x - side * self.profile.flat / 2) < st.thickness / 2
                   for a, side in zip(self.bottom, (-1, 1))) and (
            self.shape.tw / 2 < abs(y) < self.shape.tw / 2 + st.width
            and self.shape.tf < -z < top)

    def rises(self, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Rise of the bottom flange and fall of the top one at ``x`` [mm]."""
        x = np.asarray(x, dtype=float)
        tan = np.tan(np.radians([*self.bottom, self.profile.top_left, self.profile.top_right]))
        out = np.maximum(np.abs(x) - self.profile.flat / 2, 0.0)
        return (out * np.where(x < 0, tan[0], tan[1]),
                np.abs(x) * np.where(x < 0, tan[2], tan[3]))

    def shift(self, x: np.ndarray, z: np.ndarray) -> np.ndarray:
        """Change of z of the nodes."""
        s, u = self.shape, -np.asarray(z, dtype=float)
        tf = self.upper[1]
        rise, fall = self.rises(x)
        low = self.base or s.d - tf
        high = self.base + tf if self.base else s.tf
        up = rise * np.interp(u, [s.tf, low], [1.0, 0.0])
        down = fall * np.interp(u, [high, s.d - tf], [0.0, 1.0])
        return down - up

    def reach(self, side: int, wanted: float) -> float:
        """Length of the model on a side (0: −x, 1: +x): the web must keep a fifth of its
        depth, and a haunch must not reach its end."""
        s, half = self.shape, self.profile.flat / 2
        tan_b = math.tan(math.radians(self.bottom[side]))
        tan_t = math.tan(math.radians((self.profile.top_left, self.profile.top_right)[side]))
        room = 0.8 * ((self.base or s.d - self.upper[1]) - s.tf)
        if self.base:
            tan_t = 0.0
        if tan_b + tan_t <= 0:
            return wanted
        return min(wanted, (room + half * tan_b) / (tan_b + tan_t))


def varying_of(conn: BeamOnColumn) -> Varying | None:
    p, s = conn.beam.profile, conn.beam.shape
    return None if p is None else Varying(s, p, p.bottom(s))
