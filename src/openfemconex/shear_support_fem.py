# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The real support of a shear connection in its CalculiX model.

The first models of the shear connections took the support as rigid: the weld line of
the single plate fixed, the face of the end plate and of the angles pressing on fixed
ground nodes, the bolts to the support pulling on fixed nodes. A rigid support
overstates what the support takes back: the prying tension of the bolts of a double
angle or of an end plate, and the moment at the weld of a single plate. The tests
behind the Manual tables (Astaneh, Creech, Sherman and others) were run on real
columns and girders, so the program models the support as it is, a segment of the
supporting member meshed with hexahedra like the beam:

* **column flange**: the column (axis z) a column depth above and below the
  connection, flange on the support face (x ∈ [−t_f, 0]), web and far flange; both
  ends fixed;
* **column web**: the column the same length, with the web as the support face
  (x ∈ [−t_w, 0]) between the flanges, which stand out towards the beam; both ends
  fixed;
* **girder web**: the girder (axis y) a girder depth (at least a beam depth) each side
  of the connection, web on the support face between its flanges, at the level given
  by the top offset; both ends fixed.
* **HSS column**: the rectangular tube (axis z) a tube depth (at least
  half a beam depth) above and below the connection, the loaded wall on the support
  face (x ∈ [−t, 0]), the side walls and the back wall, square corners (the corner
  radius is left out: the flat of the face is the whole width, slightly stiffer than
  the real tube). The lower end is fixed; the upper end is fixed across and, when the
  combination gives the column an axial force N_c or a moment M_c, pushed down by
  u_z = −L/E · (N_c/A + M_c (x − x_c)/I), the plane-section shortening that puts the
  column stress at the connection (the moment compresses the loaded face). For a
  through plate the front and the back wall have a slot where the plate crosses them.

The face of the support carries the grid lines of the connection, so each node of the
plate (or angle) face finds a node of the support at the same place: the contact gaps
of the end plate and of the angles join the two, the weld of the single plate is a
stiff spring between them, and each bolt to the support pulls on a rigid patch of the
support around its hole. The support is elastic-plastic steel with its own grade, so
its local yielding is checked as a plastic strain like the plate and the beam.

Same axes and units as :mod:`openfemconex.shear_tab_fem`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from openfemconex.model import Steel

__all__ = ["SUPPORT", "SupportMesh", "build_support", "uses_real_support"]

SUPPORT = 3
"""Part number of the support (cell data ``part`` of the .vtu)."""
EPS = 1e-3
WELD_STIFFNESS = 50.0
"""Stiffness of the weld springs of the single plate per node, as a multiple of
E · (element size) [-]: much stiffer than the plate, still well conditioned."""


def uses_real_support(st) -> bool:
    """Whether the model of ``st`` includes the support (not when the user asked for a
    rigid support, data key ``rigid_support``). An HSS column is always modelled: its
    wall is what the model checks."""
    if getattr(st, "support_kind", "") == "hss_column" or getattr(st, "anchorage", None):
        return True
    return not getattr(st, "rigid_support", False)


@dataclass
class SupportMesh:
    """The hexahedra of the support segment and what the connection needs of it."""

    cells: np.ndarray
    """Connectivity (one-based node ids)."""
    ends: np.ndarray
    """Nodes of both ends of the segment (fixed)."""
    face: dict[tuple[float, float], int]
    """Node on the support face (x = 0) at (y, z)."""
    thickness: float
    """Thickness of the part on the support face (flange or web) [mm]."""
    steel: Steel
    kind: str
    length: float
    """Length of the segment along the member [mm]."""
    top: np.ndarray | None = None
    """HSS column: nodes of the upper end (pushed down by the column load)."""
    column: tuple[float, float, float] | None = None
    """HSS column: area A [mm²], moment of inertia I about the axis parallel to the
    loaded face [mm⁴] and x of the centroid x_c [mm] of the meshed tube."""
    places: dict[tuple[float, float, float], int] = field(default_factory=dict)
    """Node of the segment at each (x, y, z), rounded to 1e-4 mm."""

    def at(self, coords: np.ndarray) -> np.ndarray:
        """Node of the segment at each (x, y, z) of ``coords``; 0 where it has none."""
        return np.array([self.places.get(tuple(round(float(v), 4) for v in c), 0)
                         for c in coords], dtype=int)

    def column_push(self, coords: np.ndarray, Nc: float, Mc: float, E: float) -> dict:
        """Downward displacement of each node of the upper end for the column
        compression ``Nc`` and the moment ``Mc`` that compresses the loaded face [mm]."""
        if self.top is None or self.column is None or not (Nc or Mc):
            return {}
        A, inertia, xc = self.column
        return {int(n): -self.length / E * (Nc / A + Mc * (coords[n - 1, 0] - xc) / inertia)
                for n in self.top}

    def match(self, yz: np.ndarray) -> np.ndarray:
        """Node of the face at each (y, z) of ``yz``; 0 where the face has none."""
        ids = np.array(list(self.face.values()), dtype=int)
        pts = np.array(list(self.face.keys()), dtype=float)
        out = np.zeros(len(yz), dtype=int)
        for k, (y, z) in enumerate(np.asarray(yz, dtype=float)):
            hit = np.nonzero((np.abs(pts[:, 0] - y) < 2 * EPS)
                             & (np.abs(pts[:, 1] - z) < 2 * EPS))[0]
            if len(hit):
                out[k] = ids[hit[0]]
        return out

    def nearest(self, yz: np.ndarray, tol: float) -> np.ndarray:
        """Nodes of the face nearest to each (y, z) of ``yz`` (none farther than
        ``tol``): the part of the support an end of the beam would touch."""
        ids = np.array(list(self.face.values()), dtype=int)
        pts = np.array(list(self.face.keys()), dtype=float)
        out = []
        for y, z in np.asarray(yz, dtype=float):
            dist = np.hypot(pts[:, 0] - y, pts[:, 1] - z)
            k = int(np.argmin(dist))
            if dist[k] <= tol:
                out.append(ids[k])
        return np.unique(np.array(out, dtype=int))

    def patch(self, coords: np.ndarray, y: float, z: float, r: float) -> np.ndarray:
        """Nodes of the support part on the face around a hole at (y, z): within ``r``
        across the face, through the thickness."""
        ids = np.unique(self.cells)
        c = coords[ids - 1]
        keep = ((c[:, 0] <= EPS) & (c[:, 0] >= -self.thickness - EPS)
                & (np.abs(c[:, 1] - y) <= r + EPS) & (np.abs(c[:, 2] - z) <= r + EPS))
        return ids[keep]


def _axis(required, extra, lo: float, hi: float, h: float, region: tuple[float, float],
          largest: float) -> list[float]:
    """Grid lines from ``lo`` to ``hi``: every line of ``required`` (the lines of the
    connection face) kept exactly, the lines of ``extra`` (edges of flanges and webs)
    unless one of ``required`` is closer than 0.3 h, cells of size ``h`` inside
    ``region`` and growing to ``largest`` away from it."""
    req = sorted({round(v, 4) for v in required if lo - EPS <= v <= hi + EPS})
    keys = set(req)
    for v in [*extra, lo, hi, *region]:
        v = round(min(max(v, lo), hi), 4)
        if all(abs(v - r) > 0.3 * h for r in req):
            keys.add(v)
    keys = sorted(keys)
    merged = [keys[0]]
    for k in keys[1:]:
        if k - merged[-1] > 0.05 * h or k in req:
            if k - merged[-1] <= 0.05 * h and merged[-1] not in req:
                merged[-1] = k
            else:
                merged.append(k)
    out = [merged[0]]
    r0, r1 = region
    for a, b in zip(merged, merged[1:]):
        if a >= r0 - EPS and b <= r1 + EPS:
            n = max(1, math.ceil((b - a) / h - 1e-9))
            out += [a + (b - a) * i / n for i in range(1, n + 1)]
        elif b <= r0 + EPS:  # below the region: small next to it (at b)
            out += _grow(b, a, r0, h, largest)
        else:  # above the region: small next to it (at a)
            out += _grow(a, b, r1, h, largest)
    return sorted({round(v, 4) for v in out})


def _grow(start: float, stop: float, edge: float, h: float, largest: float) -> list[float]:
    """Lines from ``start`` to ``stop`` (both included), the cells growing with the
    distance to the region edge ``edge``."""
    sign = 1.0 if stop > start else -1.0
    out = [start]
    x = start
    while True:
        s = min(largest, h + 0.4 * abs(x - edge))
        if abs(stop - x) <= 1.3 * s:
            break
        x += sign * s
        out.append(x)
    out.append(stop)
    return out


LAYERS = 1
"""Hexahedra through the thickness of the flanges and webs of the support (C3D8I
follow plate bending with one)."""


def _mid(a: float, b: float) -> list[float]:
    """Inner grid lines of a plate between a and b (LAYERS cells)."""
    return [a + (b - a) * k / LAYERS for k in range(1, LAYERS)]


def _plates(*faces: list[float]) -> list[float]:
    """Grid lines of plates given as [a, b]: both faces and the inner lines."""
    return sorted({round(v, 4) for a, b in faces for v in [a, *_mid(a, b), b]})


def _web_x(tw: float, bf: float, h: float) -> list[float]:
    """Grid lines across a web on the face (x ∈ [−t_w, 0]) and its flanges, centred
    on the web, which stand out on both sides."""
    xc, out = -tw / 2, max((bf - tw) / 2, h)
    return sorted({round(v, 4) for v in _plates([-tw, 0.0])
                   + _span(xc - bf / 2, -tw, max(2 * h, out / 3))
                   + _span(0.0, xc + bf / 2, max(2 * h, out / 3))})


def _span(lo: float, hi: float, size: float) -> list[float]:
    n = max(1, math.ceil((hi - lo) / size - 1e-9))
    return [lo + (hi - lo) * i / n for i in range(n + 1)]


def build_support(st, nodes: list, face_ys, face_zs, h: float) -> SupportMesh:
    """Hexahedra of the support segment (see the module), added to ``nodes``. Its face
    has the grid lines ``face_ys`` and ``face_zs`` of the connection face."""
    from openfemconex.shear_tab_fem import _Grid

    if getattr(st, "anchorage", None) is not None:
        from openfemconex.embedded_plate_fem import build_anchorage

        return build_anchorage(st, nodes, face_ys, face_zs, h)
    s = st.support
    d, bf, tf, tw = s.d, s.bf, s.tf, s.tw
    y0, y1 = min(face_ys), max(face_ys)
    z0, z1 = min(face_zs), max(face_zs)
    big = max(4 * h, 25.0)
    grid = _Grid(nodes, len(nodes) + 1)
    kind = st.support_kind
    xc = -tw / 2
    if kind == "column_flange":
        t = tf
        xs = sorted({round(v, 4) for v in _plates([-d, -d + tf], [-tf, 0.0])
                     + _span(-d + tf, -tf, max(2 * h, (d - 2 * tf) / 6))})
        ys = _axis(face_ys, [-bf / 2, bf / 2, -tw / 2, tw / 2, 0.0], -bf / 2, bf / 2, h,
                   (y0, y1), big)
        zs = _axis(face_zs, [], z0 - max(d, st.beam.d / 2), z1 + max(d, st.beam.d / 2), h,
                   (z0, z1), big)

        def keep(cx: float, cy: float, cz: float) -> bool:
            return abs(cy) < bf / 2 and (cx > -tf or cx < -d + tf) or abs(cy) < tw / 2

        along = 2
    elif kind == "column_web":
        t = tw
        yi = d / 2 - tf
        xs = _web_x(tw, bf, h)
        ys = _axis(face_ys, _plates([-d / 2, -yi], [yi, d / 2]), -d / 2, d / 2, h, (y0, y1),
                   big)
        zs = _axis(face_zs, [], z0 - max(d, st.beam.d / 2), z1 + max(d, st.beam.d / 2), h,
                   (z0, z1), big)

        def keep(cx: float, cy: float, cz: float) -> bool:
            if abs(cy) < yi:
                return -tw < cx < 0.0
            return xc - bf / 2 < cx < xc + bf / 2

        along = 2
    elif kind == "hss_column":
        t = s.t
        W, D = (s.bf, s.d) if getattr(st, "hss_face", "B") == "B" else (s.d, s.bf)
        xs = sorted({round(v, 4) for v in _plates([-D, -D + t], [-t, 0.0])
                     + _span(-D + t, -t, max(2 * h, (D - 2 * t) / 6))})
        ys = _axis(face_ys, _plates([-W / 2, -W / 2 + t], [W / 2 - t, W / 2]) + [0.0],
                   -W / 2, W / 2, h, (y0, y1), big)
        zs = _axis(face_zs, [], z0 - max(D, st.beam.d / 2), z1 + max(D, st.beam.d / 2), h,
                   (z0, z1), big)

        slot = ((st.beam.tw / 2, st.beam.tw / 2 + st.plate.thickness)
                if getattr(st, "through", False) else None)

        def keep(cx: float, cy: float, cz: float) -> bool:
            if slot is not None and slot[0] < cy < slot[1] and z0 < cz < z1:
                return False
            return abs(cy) < W / 2 and (cx > -t or cx < -D + t or abs(cy) > W / 2 - t)

        along = 2
    else:  # girder web; the girder runs along y
        t = tw
        zt = st.top_offset
        zb = zt - d
        xs = _web_x(tw, bf, h)
        zs = _axis(face_zs, _plates([zb, zb + tf], [zt - tf, zt]), zb, zt, h, (z0, z1), big)
        ext = max(d, st.beam.d)
        ys = _axis(face_ys, [], y0 - ext, y1 + ext, h, (y0, y1), big)

        def keep(cx: float, cy: float, cz: float) -> bool:
            if zb + tf < cz < zt - tf:
                return -tw < cx < 0.0
            return xc - bf / 2 < cx < xc + bf / 2

        along = 1
    grid.fill(xs, ys, zs, keep)
    coords = np.array(nodes, dtype=float)
    ids = np.array(sorted(grid.ids.values()))
    c = coords[ids - 1]
    lines = ys if along == 1 else zs
    ends = ids[(np.abs(c[:, along] - lines[0]) < EPS) | (np.abs(c[:, along] - lines[-1]) < EPS)]
    on_face = ids[np.abs(c[:, 0]) < EPS]
    face = {(float(coords[i - 1, 1]), float(coords[i - 1, 2])): int(i) for i in on_face}
    out = SupportMesh(np.array(grid.cells, dtype=int), ends, face, t,
                      Steel(s.material.Fy, s.material.Fu), kind, lines[-1] - lines[0],
                      places=dict(grid.ids))
    if kind == "hss_column":
        out.top = ids[np.abs(c[:, along] - lines[-1]) < EPS]
        area = W * D - (W - 2 * t) * (D - 2 * t)
        inertia = (W * D**3 - (W - 2 * t) * (D - 2 * t) ** 3) / 12
        out.column = (area, inertia, -D / 2)
    return out
