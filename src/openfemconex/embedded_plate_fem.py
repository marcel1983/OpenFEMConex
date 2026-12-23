# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The embedded plate and its concrete in the CalculiX model of the shear tab.

The beam, its bolts and the shear tab are those of :mod:`.shear_tab_fem`; here the
support is the embedded plate on the concrete:

* the **embedded plate**, hexahedra (C3D8I) of elastic-plastic steel on x ∈ [−t, 0],
  with the grid lines of the edge of the tab, whose weld is a stiff spring at each node;
* the **concrete**, elastic hexahedra with a pocket for the plate, a coarser grid whose
  lines on the plate are some of the lines of the plate. The wall or column goes on past
  the block: the far faces are fixed, a face at an edge is free;
* **contact** without friction and without tension between the back of the plate and the
  concrete (one gap per node of the concrete under the plate). The edges of the plate do
  not press on the concrete: the shear goes to the studs, as in ACI 318;
* the **headed studs**: along the stud, a block of elastic-plastic material with the
  stiffness E A / L, the yielding and the strength of the shank, between the weld of the
  stud (a rigid patch of the plate) and its head (a rigid patch of the concrete the size
  of the head); the shank does not bond to the concrete. Across the stud, a block that
  follows the load-slip law of Ollgaard, Slutter and Fisher (1971),
  Q = Q_u (1 − e^(−18Δ))^0.4 with Δ in inches and Q_u = 0.5 A √(f'c E_c) ≤ A F_u,
  between the plate and the concrete around the root of the stud.

The concrete is elastic and does not crack: its breakout, pullout, blowout and pryout are
checked with the equations of ACI 318-19 Chapter 17 and the forces that the model gives
to each stud (``openconex…check_stud_forces``).

Axes and units of :mod:`.shear_tab_fem`: x along the beam from the face of the concrete,
y across (seen from the beam the right side is −y), z up. N, mm.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

import numpy as np
from openconex.connections.embedded_plate.check import EmbeddedConnection, check_stud_forces
from openconex.connections.embedded_plate.plate import concrete_modulus
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.kernel.anchors import Edges
from openconex.units import Kind

from openfemconex.checks import _calc
from openfemconex.embedded_plate_seismic import AnchorDemand
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_support_fem import SupportMesh, _axis

__all__ = ["CONCRETE", "AnchorMesh", "AnchorResult", "anchor_checks", "build_anchorage",
           "moved", "nominal_ratio", "stud_axial_law", "stud_shear_law"]

CONCRETE = 4
"""Part number of the concrete (cell data ``part`` of the .vtu)."""
EPS = 1e-3
INCH = 25.4
NU_CONCRETE = 0.2
BLOCK = 50.0
"""Side of the blocks of stud material [mm] (the model is geometrically linear: the size
only scales the material)."""
STUD_NODES = 22
"""Extra nodes of each stud: reference and rotation of the patch of the plate, of the head
and of the root in the concrete, and the corners of the axial and of the shear block."""
CONTACT = 2.0
"""Stiffness of the contact per unit area, times E_c / (size of the concrete cells)."""
SMOOTH = 5e-6
"""Smoothing of the contact gaps [mm]: an open gap still pulls with SMOOTH times its
stiffness. With the large contact area under the plate it must be smaller than in
:mod:`.shear_face_fem`, or that pull would add up to part of the tension of the studs."""
ELONGATION = 0.10
"""Strain of the shank when it reaches F_u."""
FIRST_SLIP = 0.005 * INCH
"""End of the straight start of the load-slip law [mm] (its slope at zero is infinite)."""
LAST_SLIP = 0.3 * INCH
_CORNERS = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
            (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]

Law = list[tuple[float, float]]
"""(force, deformation) from (0, 0)."""


# -- laws of the studs ------------------------------------------------------------------
def stud_axial_law(area: float, length: float, Fy: float, Fu: float) -> Law:
    """Shank of a stud: elastic to F_y, then straight to F_u at ELONGATION."""
    first = Fy * area * length / (E_STEEL * area)
    return [(0.0, 0.0), (Fy * area, first), (Fu * area, ELONGATION * length)]


def stud_shear_strength(area: float, Fu: float, fc: float) -> float:
    """Q_u = 0.5 A √(f'c E_c) ≤ A F_u."""
    return min(0.5 * area * math.sqrt(fc * concrete_modulus(fc)), area * Fu)


def stud_shear_law(area: float, Fu: float, fc: float, points: int = 16) -> Law:
    """Load-slip law of Ollgaard, Slutter and Fisher."""
    q = stud_shear_strength(area, Fu, fc)
    slips = [FIRST_SLIP + (LAST_SLIP - FIRST_SLIP) * (k / points) ** 2
             for k in range(points + 1)]
    return [(0.0, 0.0)] + [(q * (1 - math.exp(-18 * s / INCH)) ** 0.4, s) for s in slips]


def law_force(law: Law, deformation: float) -> float:
    """Force at a deformation (its size, without sign); flat past the last point."""
    d = abs(deformation)
    return float(np.interp(d, [p[1] for p in law], [p[0] for p in law]))


def block_material(law: Law, side: float = BLOCK) -> tuple[float, Law]:
    """(E, plastic curve) of a cube in simple shear that follows ``law`` (ν = 0)."""
    G = law[1][0] / law[1][1] / side
    curve = []
    for force, d in law[1:]:
        tau = force / side**2
        curve.append((math.sqrt(3) * tau, max(d / side - tau / G, 0.0) / math.sqrt(3)))
    curve[0] = (curve[0][0], 0.0)
    return 2 * G, curve


# -- the plate moved within its tolerance ------------------------------------------------
def moved(conn: EmbeddedConnection, dx: float, dy: float) -> EmbeddedConnection:
    """The connection with the plate placed (dx to the right, dy up) off its position; the
    beam stays on its line."""
    e = conn.member.edges
    edges = Edges(None if e.left is None else e.left + dx,
                  None if e.right is None else e.right - dx,
                  None if e.bottom is None else e.bottom + dy,
                  None if e.top is None else e.top - dy)
    return replace(conn, member=replace(conn.member, edges=edges), tab_x=conn.tab_x - dx,
                   tab_y=conn.tab_y - dy, tolerance_x=0.0, tolerance_y=0.0)


# -- mesh ---------------------------------------------------------------------------------
@dataclass
class AnchorMesh(SupportMesh):
    """The embedded plate (``cells``), the concrete and the studs."""

    conn: EmbeddedConnection | None = None
    concrete: np.ndarray = field(default_factory=lambda: np.zeros((0, 8), dtype=int))
    contacts: list[tuple[int, int, float]] = field(default_factory=list)
    """(node of the plate, node of the concrete, tributary area)."""
    contact_k: float = 0.0
    """Stiffness of the contact per unit area [N/mm³]."""
    plate_patches: list[np.ndarray] = field(default_factory=list)
    head_patches: list[np.ndarray] = field(default_factory=list)
    root_patches: list[np.ndarray] = field(default_factory=list)
    stud_yz: list[tuple[float, float]] = field(default_factory=list)
    x_head: float = 0.0
    center: tuple[float, float] = (0.0, 0.0)
    """(y, z) of the centre of the embedded plate."""
    front: dict[tuple[float, float], int] = field(default_factory=dict)
    """Nodes of the concrete on its face, at (y, z)."""
    demands: Mapping[str, AnchorDemand] = field(default_factory=dict)
    """Seismic design of the anchors (§17.10), by combination."""
    first: int = 0
    """Node before the first extra node of the studs (set when the deck is written)."""

    def nearest(self, yz: np.ndarray, tol: float) -> np.ndarray:
        both = replace(self, front={}, face={**self.front, **self.face})
        return SupportMesh.nearest(both, yz, tol)

    # the laws of the studs
    def laws(self) -> tuple[Law, Law]:
        assert self.conn is not None
        s = self.conn.plate.stud
        length = s.length - s.head_thickness
        return (stud_axial_law(s.area, length, s.Fy, s.Fu),
                stud_shear_law(s.area, s.Fu, self.conn.member.fc))

    # the deck
    def write_nodes(self, f, extra: int) -> int:
        """The extra nodes of the studs; returns the last id."""
        assert self.conn is not None
        self.first = extra
        xb, h = -self.conn.plate.thickness, BLOCK / 2
        for y, z in self.stud_yz:
            points = [(xb, y, z)] * 2 + [(self.x_head, y, z)] * 2 + [(xb, y, z)] * 2
            points += [(xb + a * h, y + b * h, z + c * h)
                       for _ in range(2) for a, b, c in _CORNERS]
            for p in points:
                extra += 1
                f.write(f"{extra}, " + ", ".join(f"{v:.5f}" for v in p) + "\n")
        return extra

    def refs(self) -> list[list[int]]:
        return [list(range(self.first + STUD_NODES * k + 1, self.first + STUD_NODES * (k + 1) + 1))
                for k in range(len(self.stud_yz))]

    def write_elements(self, f, eid: int) -> int:
        """Concrete, contact, blocks of the studs, their rigid patches and equations;
        returns the last element id."""
        f.write("*ELEMENT, TYPE=C3D8I, ELSET=CONCRETE\n")
        for c in self.concrete:
            eid += 1
            f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
        for k, pairs in enumerate(self.contact_groups().values(), start=1):
            f.write(f"*ELEMENT, TYPE=GAPUNI, ELSET=PRESS{k}\n")
            for a, b in pairs:
                eid += 1
                f.write(f"{eid}, {a}, {b}\n")
        for name, start in (("STUDAXIAL", 6), ("STUDSHEAR", 14)):
            f.write(f"*ELEMENT, TYPE=C3D8, ELSET={name}\n")
            for ids in self.refs():
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in ids[start:start + 8]) + "\n")
        for k, ids in enumerate(self.refs(), start=1):
            for name, nodes, at in (("P", self.plate_patches, 0), ("H", self.head_patches, 2),
                                    ("R", self.root_patches, 4)):
                f.write(f"*NSET, NSET=STUD{name}{k}\n"
                        + ",\n".join(str(v) for v in nodes[k - 1]) + "\n"
                        + f"*RIGID BODY, NSET=STUD{name}{k}, REF NODE={ids[at]}, "
                        f"ROT NODE={ids[at + 1]}\n")
            f.write("*EQUATION\n")
            for corner, (a, b, _) in enumerate(_CORNERS):
                # along the stud: the faces y = ± of the block slide in x
                f.write(f"2\n{ids[6 + corner]}, 1, 1.0, {ids[0] if b < 0 else ids[2]}, 1, -1.0\n")
                # across it: the faces x = ± slide in y and z
                other = ids[4] if a < 0 else ids[0]
                for dof in (2, 3):
                    f.write(f"2\n{ids[14 + corner]}, {dof}, 1.0, {other}, {dof}, -1.0\n")
        axial = [n for ids in self.refs() for n in ids[6:14]]
        shear = [n for ids in self.refs() for n in ids[14:22]]
        for name, nodes in (("AXBLOCK", axial), ("SHBLOCK", shear),
                            ("STUDREF", [n for ids in self.refs() for n in ids[:6:2]]),
                            ("PRESSED", sorted({n for a, b, _ in self.contacts
                                                for n in (a, b)}))):
            f.write(f"*NSET, NSET={name}\n" + ",\n".join(str(v) for v in nodes) + "\n")
        f.write("*BOUNDARY\nAXBLOCK, 2, 3\nSHBLOCK, 1, 1\n")
        return eid

    def contact_groups(self) -> dict[float, list[tuple[int, int]]]:
        """Pairs by stiffness (three figures are enough for it)."""
        out: dict[float, list[tuple[int, int]]] = {}
        for a, b, area in self.contacts:
            out.setdefault(float(f"{self.contact_k * area:.2e}"), []).append((a, b))
        return dict(sorted(out.items()))

    def write_sections(self, f) -> None:
        from openfemconex.inp import _material

        assert self.conn is not None
        _material(f, "CONCRETE", concrete_modulus(self.conn.member.fc)
                  * self.conn.member.lightweight, NU_CONCRETE)
        f.write("*SOLID SECTION, ELSET=CONCRETE, MATERIAL=CONCRETE\n\n")
        for name, law in zip(("STUDAXIAL", "STUDSHEAR"), self.laws(), strict=True):
            E, curve = block_material(law)
            _material(f, name, E, 0.0, curve)
            f.write(f"*SOLID SECTION, ELSET={name}, MATERIAL={name}\n\n")
        for k, stiffness in enumerate(self.contact_groups(), start=1):
            f.write(f"*GAP, ELSET=PRESS{k}\n0.0, -1, 0, 0, , {stiffness:.6e}, "
                    f"{stiffness * SMOOTH:.6e}\n")

    PRINTS = "*NODE PRINT, NSET=STUDREF\nU\n*NODE PRINT, NSET=PRESSED\nU\n"


@dataclass
class AnchorResult:
    tension: list[float]
    """Of each stud, in the order of the plate; compression negative [N]."""
    shear: list[tuple[float, float]]
    """Force of the plate on each stud, (to the right, up) seen from the beam [N]."""
    compression: float
    """Resultant of the plate on the concrete [N]."""
    bearing_area: float
    """C² / Σ(F²/A) of the contact: the area of a uniform pressure as uneven as that of the
    model [mm²]."""
    centre: tuple[float, float]
    """(right, up) from the centre of the plate to the resultant [mm]."""

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def _pick(lines: Sequence[float], keep: Sequence[float], size: float) -> list[float]:
    """Some of ``lines``: the nearest to each of ``keep``, the ends, and others so that the
    cells are about ``size`` wide."""
    chosen = {lines[0], lines[-1]} | {min(lines, key=lambda v: abs(v - k)) for k in keep}
    out = sorted(chosen)
    result = [out[0]]
    for a, b in zip(out, out[1:]):
        between = [v for v in lines if a < v < b]
        n = max(1, round((b - a) / size))
        for k in range(1, n):
            if between:
                v = min(between, key=lambda q: abs(q - (a + (b - a) * k / n)))
                if v > result[-1]:
                    result.append(v)
        result.append(b)
    return result


def _around(lines: list[float], lo: float, hi: float, size: float, largest: float) -> list[float]:
    """Lines from ``lo`` to ``hi`` with ``lines`` in the middle, growing away from them."""
    from openfemconex.shear_support_fem import _grow

    below = _grow(lines[0], lo, lines[0], size, largest) if lo < lines[0] - EPS else [lines[0]]
    above = _grow(lines[-1], hi, lines[-1], size, largest) if hi > lines[-1] + EPS \
        else [lines[-1]]
    return sorted({round(v, 4) for v in [*below, *lines, *above]})


def build_anchorage(st, nodes: list, face_ys, face_zs, h: float) -> AnchorMesh:
    """The embedded plate of ``st.anchorage`` (:class:`EmbeddedConnection`), its concrete and
    its studs, added to ``nodes``; the face of the plate has the lines of the tab."""
    from openfemconex.shear_tab_fem import _Grid

    conn: EmbeddedConnection = st.anchorage
    p, m, s = conn.plate, conn.member, conn.plate.stud
    t = p.thickness
    yc = st.beam.tw / 2 + st.plate.thickness / 2 + conn.tab_x
    zc = -(st.plate_top + st.plate_bottom) / 2 - conn.tab_y
    studs = [(yc - x, zc + y) for x, y in p.studs]
    half = s.head_diameter / 2
    near_y = [y + k * half for y, _ in studs for k in (-1, 0, 1)]
    near_z = [z + k * half for _, z in studs for k in (-1, 0, 1)]
    # the plate
    lo_y, hi_y = yc - p.width / 2, yc + p.width / 2
    lo_z, hi_z = zc - p.height / 2, zc + p.height / 2
    big = max(3 * h, 18.0)
    ys = _axis([*face_ys, lo_y, hi_y], near_y, lo_y, hi_y, h, (min(face_ys), max(face_ys)), big)
    zs = _axis([*face_zs, lo_z, hi_z], near_z, lo_z, hi_z, h, (min(face_zs), max(face_zs)), big)
    plate = _Grid(nodes, len(nodes) + 1)
    plate.fill([-t, -t / 2, 0.0], ys, zs, lambda cx, cy, cz: True)
    # the concrete
    cell = max(3 * h, 18.0)
    cy, cz = _pick(ys, near_y, cell), _pick(zs, near_z, cell)
    e = m.edges
    reach = max(3 * (t + s.length), p.width)
    reach_z = max(3 * (t + s.length), p.height)
    y0, y1 = (yc - (reach if e.right is None else min(e.right, reach)),
              yc + (reach if e.left is None else min(e.left, reach)))
    z0, z1 = (zc - (reach_z if e.bottom is None else min(e.bottom, reach_z)),
              zc + (reach_z if e.top is None else min(e.top, reach_z)))
    y0, y1, z0, z1 = min(y0, lo_y), max(y1, hi_y), min(z0, lo_z), max(z1, hi_z)
    large = max(4 * cell, 90.0)
    cy, cz = _around(cy, y0, y1, 1.5 * cell, large), _around(cz, z0, z1, 1.5 * cell, large)
    x_head = -(t + s.length - s.head_thickness)
    depth = _axis([-t, x_head, 0.0, -m.thickness], [-t - 1.5 * s.diameter], -m.thickness, 0.0,
                  1.5 * cell, (x_head, 0.0), large)
    concrete = _Grid(nodes, len(nodes) + 1)

    def solid(x: float, y: float, z: float) -> bool:
        return x < -t or not (lo_y < y < hi_y and lo_z < z < hi_z)

    concrete.fill(depth, cy, cz, solid)
    coords = np.array(nodes, dtype=float)
    at = {k: i for k, i in concrete.ids.items()}
    inside_y = [v for v in cy if lo_y - EPS <= v <= hi_y + EPS]
    inside_z = [v for v in cz if lo_z - EPS <= v <= hi_z + EPS]
    contacts = []
    for i, y in enumerate(inside_y):
        for j, z in enumerate(inside_z):
            area = (_share(inside_y, i) * _share(inside_z, j))
            a = plate.ids.get((round(-t, 4), round(y, 4), round(z, 4)))
            b = at.get((round(-t, 4), round(y, 4), round(z, 4)))
            if a and b:
                contacts.append((a, b, area))
    # the studs
    plate_ids = np.array(sorted(plate.ids.values()))
    concrete_ids = np.array(sorted(concrete.ids.values()))
    behind = [v for v in depth if v < -t - EPS]
    root = max(behind)

    def patch(ids: np.ndarray, y: float, z: float, ly, lz, x_lo: float, x_hi: float) -> np.ndarray:
        # a patch of three lines each way: the nearest to the centre and to ± half a head
        cols = {round(min(ly, key=lambda v: abs(v - y - k * half)), 4) for k in (-1, 0, 1)}
        rows = {round(min(lz, key=lambda v: abs(v - z - k * half)), 4) for k in (-1, 0, 1)}
        c = coords[ids - 1]
        hit = (np.isin(np.round(c[:, 1], 4), list(cols)) & np.isin(np.round(c[:, 2], 4), list(rows))
               & (c[:, 0] >= x_lo - EPS) & (c[:, 0] <= x_hi + EPS))
        return ids[hit]

    c = coords[concrete_ids - 1]
    far = np.zeros(len(concrete_ids), dtype=bool)
    for edge, axis, value in ((e.right, 1, y0), (e.left, 1, y1), (e.bottom, 2, z0),
                              (e.top, 2, z1)):
        if edge is None or edge > (reach if axis == 1 else reach_z):
            far |= np.abs(c[:, axis] - value) < EPS
    if not far.any():
        far = np.abs(c[:, 0] + m.thickness) < EPS
    on_face = concrete_ids[np.abs(c[:, 0]) < EPS]
    face_ids = plate_ids[np.abs(coords[plate_ids - 1, 0]) < EPS]

    def plan(ids: np.ndarray) -> dict[tuple[float, float], int]:
        return {(float(coords[i - 1, 1]), float(coords[i - 1, 2])): int(i) for i in ids}

    return AnchorMesh(
        np.array(plate.cells, dtype=int), concrete_ids[far], plan(face_ids), t,
        Steel(p.Fy, p.Fu), "embedded", z1 - z0, conn=conn,
        concrete=np.array(concrete.cells, dtype=int), contacts=contacts,
        contact_k=CONTACT * concrete_modulus(m.fc) / cell,
        plate_patches=[patch(plate_ids, y, z, ys, zs, -t, 0.0) for y, z in studs],
        head_patches=[patch(concrete_ids, y, z, cy, cz, x_head, x_head) for y, z in studs],
        root_patches=[patch(concrete_ids, y, z, cy, cz, root, -t) for y, z in studs],
        stud_yz=studs, x_head=x_head, center=(yc, zc), front=plan(on_face),
        demands=st.anchor_demands)


def _share(lines: Sequence[float], i: int) -> float:
    """Width of a node of ``lines``: half of each cell next to it."""
    lo, hi = lines[max(i - 1, 0)], lines[min(i + 1, len(lines) - 1)]
    return (hi - lo) / 2


# -- results ------------------------------------------------------------------------------
def anchor_result(mesh: AnchorMesh, coords: np.ndarray, refs: dict, pressed: dict
                  ) -> AnchorResult | None:
    """Forces of the studs and of the contact from the printed displacements."""
    if not refs:
        return None
    axial, across = mesh.laws()
    tension, shear = [], []
    for ids in mesh.refs():
        plate, head, root = (refs[ids[k]] for k in (0, 2, 4))
        pull = plate[0] - head[0]
        tension.append(math.copysign(law_force(axial, pull), pull))
        dy, dz = plate[1] - root[1], plate[2] - root[2]
        slip = math.hypot(dy, dz)
        q = law_force(across, slip) / slip if slip > 0 else 0.0
        shear.append((float(-q * dy), float(q * dz)))
    C = my = mz = squares = 0.0
    for a, b, area in mesh.contacts:
        if a not in pressed or b not in pressed:
            continue
        d = pressed[b][0] - pressed[a][0]
        # the smoothed law of the gap elements of CalculiX
        push = (float(f"{mesh.contact_k * area:.2e}") * d
                * (0.5 + math.atan(d / (math.pi * SMOOTH)) / math.pi))
        C += push
        my += push * coords[b - 1, 1]
        mz += push * coords[b - 1, 2]
        if push > 0:
            squares += push**2 / area
    yc, zc = mesh.center
    centre = (float(yc - my / C), float(mz / C - zc)) if C > 0 else (0.0, 0.0)
    return AnchorResult(tension, shear, C, C * C / squares if squares > 0 else 0.0, centre)


def anchor_checks(mesh: AnchorMesh, res: AnchorResult, combo: str,
                  method: Method = Method.LRFD) -> list[CheckResult]:
    """ACI 318-19 with the forces of the model in each stud, and the bearing under the
    embedded plate."""
    conn = mesh.conn
    assert conn is not None
    q = mesh.demands.get(combo.removesuffix(" · FEM"), AnchorDemand(1.0, 1.0, False, False))
    tension = [q.pull * t for t in res.tension]
    shear = [(q.push * x, q.push * y) for x, y in res.shear]
    out = [r.model_copy(update={"id": "embedded_plate.fem." + r.id.split(".", 1)[1]})
           for r in check_stud_forces(conn.plate, conn.member, tension, shear,
                                      seismic=q.reduced, ductile=q.ductile,
                                      tension_bars=conn.tension_bars, hairpins=conn.hairpins,
                                      method=method, combo=combo)
           if r.id != "embedded_plate.stretch_length"]
    if res.compression > 0:
        clause = "ACI 318-19 §22.8.3.2; FEM"
        c = _calc(method, combo)
        area = c.step("A_1", r"C^2 / \sum (F_i^2 / A_i)", res.bearing_area, Kind.AREA, "FEM")
        fc = min(conn.member.fc, 68.95)
        cap = c.step(r"\phi B_n", r"0.65 (0.85 f'_c A_1)", 0.65 * 0.85 * fc * area, Kind.FORCE,
                     clause)
        out.append(c.result("embedded_plate.fem.bearing", clause, res.compression, cap,
                            Kind.FORCE))
    return out


def _phi(r: CheckResult) -> float:
    """Strength reduction factor of a check, from its trace (``φ R_n = 0.70 R_n``)."""
    for step in reversed(r.steps):
        if step.symbol.startswith("\\phi "):
            return float(step.expression.split("\\,")[0])
    return 1.0


def nominal_ratio(mesh: AnchorMesh, res: AnchorResult) -> float:
    """Demand of the studs over their nominal strength (φ = 1) in ACI 318-19 Chapter 17, with
    the interaction of §17.8: 1 when the anchorage breaks. For the moment-rotation curve,
    which follows the behaviour and not the design strength."""
    conn = mesh.conn
    assert conn is not None
    tension = shear = 0.0
    for r in check_stud_forces(conn.plate, conn.member, res.tension, res.shear,
                               tension_bars=conn.tension_bars, hairpins=conn.hairpins):
        if not r.applicable or r.kind is not Kind.FORCE:
            continue
        q = r.ratio * _phi(r)
        if any(k in r.id for k in ("shear", "pryout")):
            shear = max(shear, q)
        else:
            tension = max(tension, q)
    if tension <= 0.2 or shear <= 0.2:
        return max(tension, shear)
    return max(tension, shear, (tension + shear) / 1.2)
