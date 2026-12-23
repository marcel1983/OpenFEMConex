# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Braces that reach the column base through a gusset plate (analytic checks).

Up to four diagonal braces, one on each face of the column (``+x`` and ``-x`` in
the plane of the column web, ``+y`` and ``-y`` in the plane of the flanges),
arrive at the base through a vertical gusset plate. The gusset is welded to the
base plate and, on the ``±x`` faces of an I-shaped column, also to the outer face
of the column flange. The help topic "Arriostres en la placa base" explains the
load path with figures.

The brace end, the gusset around the joint and the gusset geometry are those of the
engine shared with the braces at a beam-column joint
(:mod:`openconex.connections.bracing.brace`); this module adds what belongs to the base:
the edges of the gusset, the forces on the base plate and the anchors.

Gusset coordinates. Each gusset is drawn in its own plane: ``u`` runs along the
base plate away from the column, from the column-side edge of the gusset, and
``w`` runs up from the top of the base plate. The work point (WP) lies on the
column axis at ``eb`` below the top of the plate (``eb = 0``: WP on the top of the
plate), so it sits at ``(-ec, -eb)``, with ``ec`` the distance from the column axis
to the column-side edge of the gusset. The brace axis leaves the WP with the angle
``θ`` measured from the vertical, as in AISC Manual Part 13.

Forces. The brace axial force ``P`` (tension positive) is shared between the two
gusset edges with the Uniform Force Method (AISC Manual 16th ed., Part 13): ideal
centroids that minimise the eccentricities of the actual ones when the gusset is
welded on both edges (Eq. 13-26 to 13-29) and the couples that the actual
geometry leaves on each edge (Eq. 13-22 and 13-24). A gusset welded only to the
base plate takes the whole force on that edge, with the moment of the brace force
about the weld centroid (Special Case 3, Eq. 13-14, extended with ``ec``). The base
plate receives the brace force at the WP, added to the column forces of the same
load case.

Checks, AISC 360-22 and Manual 16th ed.:

* brace end (a W shape: :mod:`openconex.connections.bracing.wbrace`, its web in the plane
  of the gusset and joined by tees, angles or plates): tension yielding (D2), rupture of
  the net section with the shear lag factor of Table D3.1 (slotted HSS, Case 5; angles,
  Cases 2 and 8), the
  brace-to-gusset welds (J2) or bolts (J3.7, J3.11) and block shear of the angles
  (J4.3);
* gusset: Whitmore section in tension and compression (Part 9; J4.1, J4.4 with
  the average of Thornton's three lengths), block shear (J4.3), shear yielding and
  rupture along the welds of the brace (J4.2), the interfaces with the plate and
  the column under N, V and M (Manual Eq. 9-1);
* welds of the gusset to the plate and to the column, designed for the larger of
  the peak stress and 1.25 times the average stress (Manual Part 13);
* column web: local yielding and crippling under the normal force of the
  gusset-to-column interface (J10.2, J10.3; at the column end);
* detailing: fillet sizes (J2.2b), bolt spacing and edge distances (J3.3, J3.4),
  the joint inside the gusset, the brace clear of the plate and the column and, in a W
  shape, clear of the anchor rods under it.

Units: N, mm, MPa.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

from openconex.connections.bracing import brace as engine
from openconex.connections.bracing.brace import (
    BraceBolts,
    BraceKind,
    BraceSection,
    Reinforcement,
    ReinforcementLayout,
    fillet_line,
    frame_of,
    gusset_polygon,
    interface_yield,
    joint_of,
    net_area,
    reinforcement_checks,
    reinforcement_layout,
    section_of,
    welded_edges,
    whitmore,
)
from openconex.connections.bracing.wbrace import part_half_width, side_width
from openconex.core.checks import CheckResult
from openconex.core.loads import Forces, LoadCombination, Method
from openconex.core.materials import ELECTRODES, STEELS, SteelGrade
from openconex.core.model import IShape
from openconex.kernel import local as kl
from openconex.kernel import welds as kw
from openconex.kernel.design import Calc
from openconex.units import Kind

from openfemconex.model import GussetPlate

__all__ = [
    "ADVICE", "FACES", "Brace", "BraceBolts", "BraceKind", "BraceSection", "Gusset",
    "GussetForces", "Reinforcement", "ReinforcementLayout", "anchor_clearance", "brace_advice",
    "brace_anchor_clearance", "brace_axial", "brace_forces", "braces_of_model", "check_brace",
    "check_braces",
    "gusset_plate", "gusset_plate_of", "gusset_polygon", "interface_forces", "net_area",
    "plate_edges", "reinforcement_checks", "reinforcement_layout", "section_of", "welded_edges",
    "whitmore",
]

FACES = ("+x", "-x", "+y", "-y")
ROD_PROJECTION = 3.0
"""Height of an anchor rod with its plate washer and nut over the base plate, in rod
diameters (program criterion)."""


@dataclass(frozen=True)
class Gusset(engine.Gusset):
    """Gusset of a base plate: that of the engine with its welds to the plate and to the
    column. ``length`` runs along the base plate and ``height`` along the column."""

    to_column: bool = True
    """Welded to the column flange (``±x`` faces of an I-shaped column only)."""
    gap: float = 0.0
    """Gusset not welded to the column: gap between the column and the gusset."""
    weld_plate: float = 8.0
    weld_column: float = 8.0


@dataclass(frozen=True)
class Brace(engine.Brace):
    """Brace of a base plate: ``eb`` puts the work point below the top of the plate."""

    gusset: Gusset
    forces: Mapping[str, float] = field(default_factory=dict)
    """Axial force of each load case, tension positive [N]."""

    @property
    def prefix(self) -> str:
        return f"brace.{self.face}"


# --------------------------------------------------------------------------- geometry
def gusset_plate(brace: Brace, column, steel=None) -> GussetPlate:
    """Geometry of the gusset and of the end of the brace, for the 3D view and the FEM
    model (``steel``: :class:`openfemconex.model.Steel` of the gusset)."""
    ec, _, welded = column_edge(column, brace.face, brace.gusset)
    return gusset_plate_of(brace, ec, steel, welded)


def gusset_plate_of(brace: Brace, ec: float, steel=None, welded: bool = True) -> GussetPlate:
    f = frame_of(brace, ec)
    sec = brace.section
    j = joint_of(brace)
    kind = ("pipe" if sec.round else "hss") if sec.kind is BraceKind.HSS else sec.kind.value
    w = sec.kind is BraceKind.W
    depth = sec.height if sec.kind is BraceKind.HSS or w else sec.leg
    return GussetPlate(
        face=brace.face, outline=tuple(gusset_polygon(brace, ec)),
        thickness=brace.gusset.thickness, ec=ec, wp=f.wp, direction=f.e, start=brace.tip,
        length=(j.s_start - brace.tip) + 2.5 * max(depth, 100.0), kind=kind, depth=depth,
        width=sec.width, wall=sec.t, steel=steel, joint=(j.s_end, j.s_start, j.half_width),
        clip=brace.gusset.clip, welded_column=welded, weld_plate=brace.gusset.weld_plate,
        weld_column=brace.gusset.weld_column, electrode=brace.electrode,
        reinforcement=None if w else _drawn_reinforcement(brace), brace=brace if w else None)


def _drawn_reinforcement(brace: Brace) -> tuple[float, float, float, float] | None:
    """(s from, s to, width, thickness) of the reinforcing plates, for the 3D view."""
    lay = reinforcement_layout(brace)
    if lay is None:
        return None
    r = brace.reinforcement
    start = lay.s_reduced - r.before
    return (start, start + lay.length, r.width, r.thickness)


def column_edge(column, face: str, g: Gusset) -> tuple[float, float, bool]:
    """(ec, column face from the gusset origin, welded to the column).

    ``ec`` is the distance from the column axis to the column-side edge of the gusset.
    """
    along_x = face in ("+x", "-x")
    if isinstance(column, IShape):
        if along_x:
            half = column.d / 2
            if g.to_column:
                return half, 0.0, True
            return half + g.gap, -g.gap, False
        # beside the web, between the flanges: the flange tips reach bf/2
        ec = column.tw / 2 + g.gap
        return ec, column.bf / 2 - ec, False
    # HSS column: outside dimension in the plane of the gusset
    if getattr(column, "kind", None) is not None and str(column.kind) == "round":
        half = column.d / 2
    else:
        half = (column.d if along_x else (column.width or column.d)) / 2
    return half + g.gap, -g.gap, False


# --------------------------------------------------------------------------- forces
@dataclass(frozen=True)
class GussetForces:
    """Interface forces for a unit brace force (multiply by P), Manual Part 13.

    ``Hb``/``Vb``/``Mb``: shear, normal (tension positive) and moment on the
    gusset-to-plate edge; ``Vc``/``Hc``/``Mc`` on the gusset-to-column edge.
    """

    Hb: float
    Vb: float
    Mb: float
    Vc: float
    Hc: float
    Mc: float
    alpha: float
    beta: float
    alpha_bar: float
    beta_bar: float
    ec: float
    eb: float
    welded_column: bool

    def scaled(self, P: float) -> dict[str, float]:
        return {k: P * getattr(self, k) for k in ("Hb", "Vb", "Mb", "Vc", "Hc", "Mc")}


def interface_forces(brace: Brace, column) -> GussetForces:
    g = brace.gusset
    ec, _, welded = column_edge(column, brace.face, g)
    eb = brace.eb
    th = brace.theta
    tan = math.tan(th)
    lp, lc = welded_edges(gusset_polygon(brace, ec))
    a_bar = (g.clip + lp) / 2
    b_bar = (g.clip + lc) / 2
    if not welded:
        # Special Case 3 extended with ec: the whole force on the plate edge
        m = eb * math.sin(th) - (ec + a_bar) * math.cos(th)
        return GussetForces(math.sin(th), math.cos(th), m, 0.0, 0.0, 0.0, eb * tan - ec, 0.0,
                            a_bar, 0.0, ec, eb, False)
    K = eb * tan - ec
    ratio = a_bar / b_bar
    D = tan**2 + ratio**2
    Kp = a_bar * (tan + ratio)
    alpha = (Kp * tan + K * ratio**2) / D
    beta = (Kp - K * tan) / D
    r = math.hypot(alpha + ec, beta + eb)
    Vc, Hc, Vb, Hb = beta / r, ec / r, eb / r, alpha / r
    Mb = Vb * (alpha - a_bar)
    Mc = Hc * (beta - b_bar)
    return GussetForces(Hb, Vb, Mb, Vc, Hc, Mc, alpha, beta, a_bar, b_bar, ec, eb, True)


def _direction(face: str, theta: float) -> tuple[float, float, float]:
    h, v = math.sin(theta), math.cos(theta)
    return {"+x": (h, 0.0, v), "-x": (-h, 0.0, v), "+y": (0.0, h, v), "-y": (0.0, -h, v)}[face]


def brace_forces(brace: Brace, P: float, plate_thickness: float) -> Forces:
    """Forces on the base plate (at the plate-concrete interface, column axes) of a
    brace force ``P`` (tension positive) acting at the work point."""
    fx, fy, fz = (P * c for c in _direction(brace.face, brace.theta))
    z = plate_thickness - brace.eb
    # P compression positive; M = r × F about the centre of the interface
    return Forces(P=-fz, V2=fx, V3=fy, M3=z * fx, M2=-z * fy)


def brace_axial(brace: Brace, combo: LoadCombination, seismic=None) -> float:
    """Axial force of the brace in ``combo`` (tension positive); with ``seismic``
    (:class:`openfemconex.brace_seismic.BraceSeismic`) the capacity-design force of
    AISC 341-22 where it applies."""
    if seismic is not None:
        return seismic.axial(brace, combo)
    return sum(f * brace.forces.get(case, 0.0) for case, f in combo.factors.items())


def total_brace_forces(braces, combo: LoadCombination, plate_thickness: float,
                       seismic=None) -> Forces:
    total = Forces()
    for b in braces:
        total = total + brace_forces(b, brace_axial(b, combo, seismic), plate_thickness)
    return total


# --------------------------------------------------------------------------- checks
def _grade(name: str, library: Mapping[str, SteelGrade] | None) -> SteelGrade:
    if library and name in library:
        return library[name]
    if name in STEELS:
        return STEELS[name]
    raise ValueError(f"acero desconocido: {name}")


def _rename(result: CheckResult, check_id: str) -> CheckResult:
    return result.model_copy(update={"id": check_id})


def check_brace(brace: Brace, P: float, column, method: Method = Method.LRFD,
                combo: str = "", library: Mapping[str, SteelGrade] | None = None,
                plate_edge: float | None = None,
                brace_steel: SteelGrade | None = None,
                on_axis: bool = False) -> list[CheckResult]:
    """All the checks of one brace and its gusset for the brace force ``P``
    (``brace_steel``: the steel of the brace, e.g. with expected properties;
    ``on_axis``: buckling length of the gusset in an SCBF, see
    :func:`openconex.connections.bracing.brace.check_brace_end`)."""
    g = brace.gusset
    pre = f"{brace.prefix}."
    gs = _grade(g.grade, library)
    ec, col_face, welded = column_edge(column, brace.face, g)
    brace_steel = brace_steel or _grade(brace.grade, library)
    out = engine.check_brace_end(brace, P, ec, col_face, method, combo, library, brace_steel,
                                 on_axis)
    # interfaces
    uf = interface_forces(brace, column).scaled(P)
    FEXX = ELECTRODES[brace.electrode].FEXX
    edge_plate, edge_column = welded_edges(gusset_polygon(brace, ec))
    lp = edge_plate - g.clip
    out.append(fillet_line(uf["Vb"], uf["Hb"], uf["Mb"], lp, g.weld_plate, FEXX, method,
                           combo, pre + "weld_plate", elastic=True))
    out.append(interface_yield(uf["Vb"], uf["Hb"], uf["Mb"], lp, g.thickness, gs.Fy, method,
                               combo, pre + "gusset_plate_edge"))
    out.extend(_rename(r, pre + "weld_plate_" + r.id.split(".")[-1])
               for r in kw.fillet_size_checks(g.weld_plate, lp, g.thickness))
    if welded:
        lcw = edge_column - g.clip
        out.append(fillet_line(uf["Hc"], uf["Vc"], uf["Mc"], lcw, g.weld_column, FEXX,
                               method, combo, pre + "weld_column", elastic=True))
        out.append(interface_yield(uf["Hc"], uf["Vc"], uf["Mc"], lcw, g.thickness, gs.Fy,
                                   method, combo, pre + "gusset_column_edge"))
        out.extend(_rename(r, pre + "weld_column_" + r.id.split(".")[-1])
                   for r in kw.fillet_size_checks(g.weld_column, lcw,
                                                  min(g.thickness, column.tf)))
        Hc = uf["Hc"]
        out.append(_rename(kl.web_local_yielding(column, lcw, abs(Hc), method, True, combo),
                           pre + "column_web_yielding"))
        if Hc < 0:
            out.append(_rename(kl.web_local_crippling(column, lcw, -Hc, method, True, combo),
                               pre + "column_web_crippling"))
    if plate_edge is not None:
        out.append(_on_plate(brace, ec, plate_edge))
    return out


def _on_plate(brace: Brace, ec: float, plate_edge: float) -> CheckResult:
    """The gusset on the base plate: ``plate_edge`` is the distance from the column axis to
    the edge of the plate on the side of the brace."""
    clause = "Geometría"
    c = Calc(Method.LRFD)
    reach = c.step("e_c + L_p", r"\text{borde de la cartela desde el eje de la columna}",
                   ec + welded_edges(gusset_polygon(brace, ec))[0], Kind.LENGTH, clause)
    room = c.step("a_p", r"\text{borde de la placa menos el filete}",
                  plate_edge - brace.gusset.weld_plate, Kind.LENGTH, clause)
    return c.result(f"{brace.prefix}.on_plate", clause, reach, room, Kind.LENGTH)


def anchor_clearance(brace: Brace, ec: float, anchors, washer: float,
                     axis: tuple[float, float] = (0.0, 0.0)) -> CheckResult | None:
    """Plate washers of the anchor rods clear of the gusset and its fillet to the plate.

    ``anchors`` are (x, y) in plan and ``axis`` the column axis, in the same axes.
    Only the anchors whose washer reaches the length of the gusset on the plate count;
    None when there is none. The distance from the gusset plane to the rod axis must be
    at least half the washer plus half the gusset plus the fillet.
    """
    poly = gusset_polygon(brace, ec)
    length = welded_edges(poly)[0]
    g = brace.gusset
    sign = 1.0 if brace.face[0] == "+" else -1.0
    along_x = brace.face[1] == "x"
    near = []
    for x, y in anchors:
        a, b = (x - axis[0], y - axis[1]) if along_x else (y - axis[1], x - axis[0])
        u = sign * a - ec
        if -washer / 2 <= u <= length + washer / 2:
            near.append(abs(b))
    if not near:
        return None
    clause = "Geometría"
    c = Calc(Method.LRFD)
    need = c.step(r"d_{req}", r"\frac{d_{arandela}}{2} + \frac{t_g}{2} + w",
                  washer / 2 + g.thickness / 2 + g.weld_plate, Kind.LENGTH, clause)
    have = c.step(r"d_{anc}", r"\text{eje del anclaje más cercano al plano de la cartela}",
                  min(near), Kind.LENGTH, clause)
    return c.result(f"brace.{brace.face}.anchor_clearance", clause, need, have, Kind.LENGTH)


def brace_anchor_clearance(brace: Brace, anchors, washer: float, diameter: float,
                           axis: tuple[float, float] = (0.0, 0.0)) -> CheckResult | None:
    """A W-shape brace and its parts over the anchor rods, washers and nuts under them.

    ``anchors``, ``washer`` and ``axis`` as in :func:`anchor_clearance`; ``diameter`` of the
    rods, taken :data:`ROD_PROJECTION` diameters high. The brace and its parts are one block
    from the end of the parts on, as deep and wide as the larger of them. None when no rod is
    under it.
    """
    if brace.w_end is None:
        return None
    half = max(brace.section.height / 2, part_half_width(brace))
    wide = side_width(brace) / 2
    s, c0 = math.sin(brace.theta), math.cos(brace.theta)
    sign = 1.0 if brace.face[0] == "+" else -1.0
    # lower corner of the end of the block, from the column axis and the top of the plate
    x0, z0 = brace.tip * s + half * c0, brace.tip * c0 - half * s - brace.eb
    x1 = brace.tip * s - half * c0
    room = []
    for x, y in anchors:
        a, b = (x - axis[0], y - axis[1]) if brace.face[1] == "x" else (y - axis[1], x - axis[0])
        near, r = sign * a - washer / 2, sign * a + washer / 2
        if abs(b) - washer / 2 >= wide or r <= x1:
            continue
        if near >= x0:
            room.append(z0 + (near - x0) * c0 / s)  # under the lower side
        else:  # under the end of the block, or beside its lower corner
            room.append(z0 if r >= x0 else z0 + (x0 - r) * s / c0)
    if not room:
        return None
    clause = "Geometría"
    c = Calc(Method.LRFD)
    need = c.step("h_{req}", rf"{ROD_PROJECTION:g} d_a + 10\ \text{{mm}}",
                  ROD_PROJECTION * diameter + engine.CLEARANCE, Kind.LENGTH, clause,
                  d_a=(diameter, Kind.LENGTH))
    have = c.step("h", r"\text{del arriostre a la placa base, sobre el anclaje}", min(room),
                  Kind.LENGTH, clause)
    return c.result(f"{brace.prefix}.brace_anchor_clearance", clause, need, have, Kind.LENGTH)


def plate_edges(N: float, B: float, ex: float = 0.0, ey: float = 0.0) -> dict[str, float]:
    """Distance from the column axis to each edge of the base plate, by brace face
    (``ex``, ``ey``: the column axis from the plate centre)."""
    return {"+x": N / 2 - ex, "-x": N / 2 + ex, "+y": B / 2 - ey, "-y": B / 2 + ey}


def check_braces(braces, combo: LoadCombination, column,
                 library: Mapping[str, SteelGrade] | None = None,
                 edges: Mapping[str, float] | None = None, anchors=(), washer: float = 0.0,
                 axis: tuple[float, float] = (0.0, 0.0), seismic=None,
                 rod: float = 0.0) -> list[CheckResult]:
    """Checks of every brace for ``combo``; ``edges`` from :func:`plate_edges`,
    ``anchors``, ``washer``, ``axis`` and the diameter ``rod`` for :func:`anchor_clearance`
    and :func:`brace_anchor_clearance`, and ``seismic``
    (:class:`openfemconex.brace_seismic.BraceSeismic`) for AISC 341-22."""
    out: list[CheckResult] = []
    for b in braces:
        if seismic is not None and seismic.applies(combo):
            out.extend(seismic.checks(b, combo, column, library, (edges or {}).get(b.face)))
        else:
            out.extend(check_brace(b, brace_axial(b, combo), column, combo.method, combo.name,
                                   library, (edges or {}).get(b.face)))
        if anchors:
            ec = column_edge(column, b.face, b.gusset)[0]
            out += [r for r in (anchor_clearance(b, ec, anchors, washer, axis),
                                brace_anchor_clearance(b, anchors, washer, rod, axis))
                    if r is not None]
    return out


def braces_of_model(braces, combo: LoadCombination, column, model,
                    library: Mapping[str, SteelGrade] | None = None,
                    seismic=None) -> list[CheckResult]:
    """:func:`check_braces` with the plate, the anchors and the column axis of the FEM
    model (:class:`openfemconex.model.BasePlateModel`)."""
    return check_braces(braces, combo, column, library,
                        plate_edges(model.N, model.B, model.ex, model.ey),
                        [(a.x, a.y) for a in model.anchors], model.anchor.washer,
                        (model.ex, model.ey), seismic, model.anchor.diameter)


ADVICE: dict[str, str] = {
    "member_yield": "Use un perfil de arriostre de mayor área.",
    "member_rupture": "Use un perfil de mayor área o alargue la unión (filetes más largos o "
                      "más pernos por línea) para mejorar el factor U.",
    "brace_weld": "Alargue los filetes del HSS sobre la ranura o aumente su tamaño.",
    "hss_wall_shear": "Alargue los filetes del HSS sobre la ranura.",
    "gusset_shear_yield": "Alargue los filetes del HSS o aumente el espesor de la cartela.",
    "gusset_shear_rupture": "Alargue los filetes del HSS o aumente el espesor de la cartela.",
    "bolts_angle": "Agregue pernos o use un diámetro o grado mayor.",
    "bolts_gusset": "Agregue pernos, use un diámetro mayor o aumente el espesor de la "
                    "cartela.",
    "angle_block_shear": "Agregue pernos por línea o aumente la distancia al extremo del "
                         "ángulo.",
    "whitmore_yield": "Aumente el espesor de la cartela o alargue la unión.",
    "whitmore_rupture": "Aumente el espesor de la cartela o alargue la unión.",
    "whitmore_buckling": "Aumente el espesor de la cartela o acerque la unión a la esquina "
                         "(menor punta) para acortar las longitudes de Thornton.",
    "gusset_block_shear": "Aumente el espesor de la cartela o alargue la unión.",
    "weld_plate": "Aumente el filete de la cartela a la placa o alargue la cartela sobre la "
                  "placa.",
    "weld_column": "Aumente el filete de la cartela a la columna o aumente su altura.",
    "gusset_plate_edge": "Aumente el espesor de la cartela o alargue su borde sobre la placa.",
    "gusset_column_edge": "Aumente el espesor de la cartela o su altura junto a la columna.",
    "column_web_yielding": "Alargue el borde de la cartela sobre la columna o agregue una "
                           "placa de refuerzo del alma.",
    "column_web_crippling": "Alargue el borde de la cartela sobre la columna o agregue "
                            "rigidizadores del alma.",
    "joint_inside": "Agrande la cartela (largo, altura o bordes) para que contenga la unión.",
    "clearance": "Aumente la punta del arriostre para separarlo de la placa y de la columna.",
    "on_plate": "Agrande la placa base en la dirección del arriostre o acorte la cartela.",
    "anchor_clearance": "Mueva los anclajes fuera del plano de la cartela (más separación "
                        "entre anclajes) o reduzca la arandela.",
    "brace_anchor_clearance": "Aleje la punta del arriostre o mueva los anclajes: la tuerca "
                              "queda sin espacio bajo el arriostre o sus piezas.",
    "slenderness": "Use un arriostre de mayor radio de giro o reduzca su longitud no "
                   "arriostrada.",
    "net_area": "Refuerce la sección neta del arriostre con placas soldadas (AISC 341-22 "
                "F2.5b(c)): agregue o engrose las placas de refuerzo, o use una unión sin "
                "reducción de área.",
    "reinforcement_grade": "Use placas de refuerzo de un acero con F_y no menor que el del "
                           "arriostre (AISC 341-22 F2.5b(c)).",
    "reinforcement_weld_near": "Alargue las placas de refuerzo hacia la cartela o aumente "
                               "su filete.",
    "reinforcement_weld_far": "Alargue las placas de refuerzo más allá de la sección "
                              "reducida o aumente su filete.",
    "reinforcement_base_metal_near": "Alargue las placas de refuerzo hacia la cartela.",
    "reinforcement_base_metal_far": "Alargue las placas de refuerzo más allá de la sección "
                                    "reducida.",
    "reinforcement_fit": "Use placas de refuerzo más angostas o un filete menor: placa y "
                         "filetes deben caber en la parte plana de la pared o del ala. En un "
                         "HSS redondo, use barras más angostas y gruesas.",
    "reinforcement_weld_vs_width": "Cada filete de la placa de refuerzo debe ser al menos "
                                   "tan largo como el ancho de la placa (J2.2b).",
    "reinforcement_on_brace": "Acorte la placa de refuerzo del lado de la cartela: no puede "
                              "pasar del extremo del arriostre.",
    "hinge_clearance": "Aleje la punta del arriostre de la línea de restricción de la cartela "
                       "al menos 2 veces su espesor.",
    "weld_plate_ductility": "Aumente el filete de la cartela a la placa para desarrollar "
                            "0.6 RyFy tp (AISC 341-22 F2.6c.4).",
    "weld_column_ductility": "Aumente el filete de la cartela a la columna para desarrollar "
                             "0.6 RyFy tp (AISC 341-22 F2.6c.4).",
}
"""Recommendation for a brace check that does not pass, by the key of its id."""


def _shared_advice(key: str) -> str:
    """Recommendation for the checks of a W-shape brace and of the width-to-thickness
    ratios, the same as at a beam-column joint."""
    from openfemconex.bracing_advice import ADVICE as SHARED

    own = ("web_", "claw_", "gusset_claw_", "flange_", "brace_", "bolts_brace_", "bolts_web_",
           "bolts_claw", "bolts_gusset_", "ductility", "fem_")
    if not key.startswith(own):
        return ""
    return next((text for prefix, text in SHARED if key.startswith(prefix)), "")


def brace_advice(checks) -> dict[str, list[str]]:
    """Recommendations for the brace checks that do not pass, by check id."""
    out: dict[str, list[str]] = {}
    for r in checks:
        if r.status.value != "ng":
            continue
        key = r.id.split(".", 2)[-1]
        text = ADVICE.get(key) or _shared_advice(key)
        if not text and "bolt" in key:
            text = ("Revise la separación y las distancias a los bordes de los pernos "
                    "(AISC 360-22 J3.3 a J3.5).")
        elif not text and "weld" in key:
            text = "Aumente el tamaño o el largo del filete (J2.2b)."
        if text:
            out[r.id] = [text]
    return out
