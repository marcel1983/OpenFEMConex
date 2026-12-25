# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Checks of the concrete of a free joint and of its anchors, with the forces of the CalculiX model.

* bearing under each plate (AISC 360-22 §J8), on the area centred on the resultant, and friction;
* anchor rods and headed studs, ACI 318-19 Chapter 17: steel, breakout, pullout, side-face
  blowout and pryout, in any direction of the shear and with any of the four edges;
* with an earthquake (ACI 318-19 §17.10), 0.75 of the strengths of the concrete in tension and,
  if the steel of the anchors is what yields, that it does before the concrete fails;
* bolts through the concrete: AISC 360-22 §J3;
* shear lug: ACI 318-19 §17.11, and AISC 360-22 for its steel and its welds.

ACI 318 is a strength design code: with ASD the anchors have only the checks of AISC, and
:func:`notes` says so. The concrete itself (bending and punching of a wall or a footing, its
reinforcement) belongs to its own design."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from itertools import pairwise

import numpy as np
from openconex.connections.base_plate.transfer import lug_steel_checks, lug_weld
from openconex.connections.embedded_plate.check import _breakout_area
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import ELECTRODES
from openconex.core.model import BoltSpec, Threads
from openconex.kernel import anchors as aci
from openconex.kernel import bolts as kernel_bolts
from openconex.kernel.anchors import Edges
from openconex.kernel.design import Calc
from openconex.units import Kind

from openfemconex import detailing
from openfemconex.checks import concrete_bearing, friction, rod_combined
from openfemconex.free_joint.concrete import AnchorLine, Block, LugLine
from openfemconex.free_joint.fem import AnchorForce, ConcreteForces
from openfemconex.free_joint.model import Forces
from openfemconex.free_joint.pieces import Resolved
from openfemconex.free_joint.steels import grade_of
from openfemconex.free_joint_seismic import SHARE, Quake
from openfemconex.verdict import worst

__all__ = ["area_ratio", "concrete_checks", "concrete_layout", "notes"]

ACI = "ACI 318-19"
AISC = "AISC 360-22"
BALANCE = "Equilibrio"
SMALL = 0.01
"""Part of the forces of a group under which an anchor does not work."""
SIDES = ("left", "right", "bottom", "top")
"""Edges of a block, in its order: towards −u, +u, −v and +v."""
Point = tuple[float, float]


def _named(r: CheckResult, key: str, *where: str) -> CheckResult:
    from openfemconex.free_joint_checks import _named as named

    return named(r, key, *where)


def _worst(checks: Iterable[CheckResult]) -> CheckResult:
    found = worst(checks)
    assert found is not None
    return found


# ------------------------------------------------------------------------- geometry
def _edges(b: Block, points: Sequence[Point]) -> Edges:
    """From the extreme anchors of a group to the edges of the concrete."""
    out = []
    for k, edge in enumerate(b.edges):
        far = max((p[k // 2] if k % 2 else -p[k // 2]) for p in points)
        out.append(edge - far if edge else None)
    return Edges(*out)


def _spans(points: Sequence[Point]) -> Point:
    u, v = zip(*points, strict=True)
    return max(u) - min(u), max(v) - min(v)


def _row(anchors: list[AnchorForce], side: int, far: bool) -> list[AnchorForce]:
    """Those of the line nearest to an edge, or farthest from it."""
    i, way = side // 2, 1.0 if side % 2 else -1.0
    pick = (min if far else max)(way * a.line.at[i] for a in anchors)
    return [a for a in anchors if abs(way * a.line.at[i] - pick) < 1.0]


def _hef(b: Block, a: AnchorLine) -> float:
    """Embedment. The thickness of an embedded plate counts while the plate stays inside the
    surface of the breakout (ACI 349.2R-07, Example B1(b))."""
    if not b.embedded:
        return a.hef
    u, v = zip(*(q.at for q in b.anchors), strict=True)
    over = max(b.size[0] / 2 - max(u), b.size[0] / 2 + min(u), b.size[1] / 2 - max(v),
               b.size[1] / 2 + min(v))
    return a.hef if over <= 1.5 * a.hef else a.hef - b.front


def area_ratio(b: Block, centre: Point, half: Point) -> float:
    """A2/A1 of an area with its sides at ``half`` from its ``centre``: that of the data, or the
    one of the largest area similar to it and with the same centre inside the concrete."""
    if b.area_ratio:
        return b.area_ratio
    reach = 2.0 * b.thickness
    for k, edge in enumerate(b.edges):
        if edge:
            at = centre[k // 2] if k % 2 else -centre[k // 2]
            reach = min(reach, max(edge - at - half[k // 2], 0.0))
    if min(half) <= 0:
        return 1.0
    return min((half[0] + reach) * (half[1] + reach) / (half[0] * half[1]), 4.0)


# ------------------------------------------------------------------------- the plate
def _plates(m, f: ConcreteForces, method: Method, combo: str) -> list[CheckResult]:
    b, out = f.block, []
    small = SMALL * (sum(C for C, *_ in f.pressed.values()) + sum(a.tension for a in f.anchors))
    for name, (C, at, area, _) in f.pressed.items():
        piece = m.source.pieces[name]
        q = np.array([b.local(piece.world(p))[:2] for p in piece.outline])
        low, high = q.min(axis=0), q.max(axis=0)
        N, B = (float(v) for v in high - low)
        where = tuple(float(v) for v in at[:2] - (low + high) / 2)
        half = (max(N / 2 - abs(where[0]), 0.0), max(B / 2 - abs(where[1]), 0.0))
        tipped = min(half) < m.size  # onto an edge: the area of the model must hold it
        if not tipped:
            area = 4 * half[0] * half[1]
        # in the directions where neither the anchors nor a lug take the shear
        slid = float(np.linalg.norm(f.slid.get(name, np.zeros(2))))
        if slid > max(small, 1.0):
            out.append(_named(friction(C, area, b.fc, slid, b.friction, combo=combo),
                              "concrete_friction", b.name, name))
        if C <= small:
            continue
        ratio, edge = max(b.area_ratio, 1.0), {}
        if not tipped:
            ratio = area_ratio(b, (float(at[0]), float(at[1])), half)
        else:
            if half[1] < half[0]:
                N, B, where, half = B, N, where[::-1], half[::-1]
            edge = {"edge_row": m.size, "contact_length": area / max(2 * half[1], 1.0)}
        out.append(_named(concrete_bearing(C, where, N, B, b.fc, ratio, method=method,
                                           combo=combo, **edge), "concrete_bearing", b.name, name))
    return out


# ------------------------------------------------------------------------- cast-in anchors
def _breakout(b: Block, group: list[AnchorForce], demand: float, ecc: Point, combo: str,
              low: bool = False) -> CheckResult:
    points = [a.line.at for a in group]
    hef = min(_hef(b, a.line) for a in group)
    edges, (su, sv) = _edges(b, points), _spans(points)
    near = Edges(*(e or None for e in b.edges))
    area = _breakout_area(points, aci._effective_hef(hef, edges, su, sv), near)
    return aci.breakout_tension(hef, b.fc, demand, Method.LRFD, su, sv, edges, ecc[0], b.cracked,
                                b.lightweight, b.supplementary, low, combo, len(group), ecc[1],
                                area)


def _eccentricity(points: Sequence[Point], forces: Sequence[float]) -> Point:
    """Of a resultant from the centre of its group."""
    p, w = np.array(points), np.array(forces)
    if w.sum() <= 0:
        return 0.0, 0.0
    e = np.abs(w @ p / w.sum() - p.mean(axis=0))
    return float(e[0]), float(e[1])


def _tension(b: Block, group: list[AnchorForce], combo: str, low: bool = False
             ) -> list[CheckResult]:
    """``low``: with the 0.75 of §17.10.5.4."""
    LRFD = Method.LRFD
    out = [_worst(aci.steel_tension(a.line.diameter, a.line.Fu, a.line.Fy, a.tension, LRFD, combo,
                                    a.line.kind == "stud") for a in group),
           _worst(aci.pullout(a.line.head, b.fc, a.tension, LRFD, b.cracked, low, combo)
                  for a in group),
           _breakout(b, group, sum(a.tension for a in group),
                     _eccentricity([a.line.at for a in group], [a.tension for a in group]),
                     combo, low)]
    blowouts = []
    for side, edge in enumerate(b.edges):
        if not edge:
            continue
        row = _row(group, side, far=False)
        near = [getattr(_edges(b, [a.line.at for a in row]), s) for s in SIDES]
        ca1, i = near[side], 1 - side // 2
        beside = [v for v in near[2 * i:2 * i + 2] if v is not None]
        hef = min(_hef(b, a.line) for a in row)
        head = min(a.line.head for a in row)
        blowouts.append(aci.side_face_blowout(
            ca1, head, b.fc, max(a.tension for a in row), LRFD, hef, min(beside, default=None),
            lightweight=b.lightweight, seismic=low, combo=combo))
        line = sorted(a.line.at[i] for a in row)
        if len(line) > 1 and max(q - p for p, q in pairwise(line)) < 6 * ca1:
            blowouts.append(aci.side_face_blowout(
                ca1, head, b.fc, sum(a.tension for a in row), LRFD, hef,
                spacing=line[-1] - line[0], lightweight=b.lightweight, seismic=low,
                combo=combo))
    if blowouts:
        out.append(max(blowouts, key=lambda r: (r.applicable, r.ratio)))
    return out


def _to_edge(b: Block, row: list[AnchorForce], side: int, demand: float, ecc: float,
             parallel: bool, combo: str) -> CheckResult:
    """Breakout of a line of anchors towards an edge, or along it."""
    points = [a.line.at for a in row]
    near = [getattr(_edges(b, points), s) for s in SIDES]
    i = 1 - side // 2
    one = row[0].line
    hef = min(_hef(b, a.line) for a in row)
    return aci.breakout_shear(
        one.diameter, hef, near[side], b.fc, demand, Method.LRFD, _spans(points)[i],
        (near[2 * i], near[2 * i + 1]), b.thickness, ecc, b.cracked, b.supplementary,
        b.lightweight, combo, len(row), False, parallel, narrow=True)


def _shear(b: Block, anchors: list[AnchorForce], combo: str) -> list[CheckResult]:
    """The anchors are welded to the plate, or their washers are: the line farthest from an edge
    takes all the shear towards it (§R17.7.2.1)."""
    LRFD = Method.LRFD
    points = [a.line.at for a in anchors]
    total = sum((np.asarray(a.shear[:2], dtype=float) for a in anchors), np.zeros(2))
    size = float(np.linalg.norm(total))
    each = [float(np.linalg.norm(a.shear[:2])) for a in anchors]
    p = np.array(points)
    middle = p.mean(axis=0)
    twist = float(sum((q[0] - middle[0]) * a.shear[1] - (q[1] - middle[1]) * a.shear[0]
                      for q, a in zip(p, anchors, strict=True)))
    offset = min(abs(twist) / size, float(np.ptp(p, axis=0).max())) if size > 0 else 0.0
    out, towards, along = [], [], []
    front: set[int] = set()
    for side, edge in enumerate(b.edges):
        if not edge:
            continue
        i, way = side // 2, 1.0 if side % 2 else -1.0
        rear = _row(anchors, side, far=True)
        push = way * float(total[i])
        if push > SMALL * max(size, sum(each)):
            ahead = _row(anchors, side, far=False)
            towards.append(_to_edge(b, rear, side, push, offset, False, combo))
            part = sum(max(way * float(a.shear[i]), 0.0) for a in ahead)
            if len(ahead) < len(anchors) and \
                    _to_edge(b, ahead, side, part, 0.0, False, combo).ratio > 1:
                front.update(id(a) for a in ahead)  # they break first, and the others take it all
        else:  # the couple of a twist pushes some of them to the edge
            pushed = [a for a in anchors if way * float(a.shear[i]) > SMALL * max(each)]
            if pushed:
                towards.append(_to_edge(b, _row(pushed, side, far=True), side,
                                        sum(way * float(a.shear[i]) for a in pushed), 0.0, False,
                                        combo))
        beside = abs(float(total[1 - i]))
        if beside > SMALL * size:
            along.append(_to_edge(b, rear, side, beside, 0.0, True, combo))
    working = [(v, a) for v, a in zip(each, anchors, strict=True) if id(a) not in front]
    scale = sum(each) / max(sum(v for v, _ in working), 1e-9) if working else 1.0
    out.append(_worst(aci.steel_shear(a.line.diameter, a.line.Fu, a.line.Fy, v * scale, LRFD,
                                      b.grout > 0, combo, a.line.kind == "stud")
                      for v, a in working or list(zip(each, anchors, strict=True))))
    out += [_worst(found) for found in (towards + along,) if found]
    full = _breakout(b, anchors, 0.0, (offset, 0.0), combo)
    nominal = [s.value for s in full.steps if s.symbol == "N_{cbg}"][-1]
    out.append(aci.pryout(nominal, min(_hef(b, a.line) for a in anchors), size, LRFD, combo))
    return out


KEYS = {"anchor.steel_tension": "anchor_steel_tension", "anchor.pullout": "anchor_pullout",
        "anchor.concrete_breakout_tension": "anchor_breakout_tension",
        "anchor.side_face_blowout": "anchor_blowout",
        "anchor.side_face_blowout_group": "anchor_blowout",
        "anchor.steel_shear": "anchor_steel_shear",
        "anchor.concrete_breakout_shear": "anchor_breakout_shear",
        "anchor.pryout": "anchor_pryout", "anchor.interaction": "anchor_interaction",
        "anchor.shear_lug_bearing": "lug_bearing", "anchor.shear_lug_breakout": "lug_breakout"}


def _ductile(b: Block, group: list[AnchorForce], combo: str) -> list[CheckResult]:
    """Anchors whose steel yields before the concrete fails (§17.10.5.3(a)), by their nominal
    strengths, and their stretch length."""
    clause, c = f"{ACI} §17.10.5.3(a)", Calc(Method.LRFD, combo)
    concrete = 0.0
    for r in _tension(b, group, combo)[1:]:
        factor = aci.PULLOUT if r.id == "anchor.pullout" else (
            aci.CONCRETE_A if b.supplementary and "breakout" in r.id else aci.CONCRETE_B)
        if r.applicable:
            concrete = max(concrete, c.step(r"N_{ua}/N_n", r"\text{" + r.clause + "}",
                                            r.ratio * factor.phi, Kind.DIMENSIONLESS, clause))
    steel = max(a.tension / (1.2 * a.line.area * aci.futa(a.line.Fu, a.line.Fy)) for a in group)
    c.step(r"N_{ua,i}/(1.2 N_{sa})", "", steel, Kind.DIMENSIONLESS, clause)
    out = [_named(c.result("", clause, concrete, steel, Kind.DIMENSIONLESS), "anchor_ductile",
                  b.name)]
    clause, c = f"{ACI} §17.10.5.3(a)(iii)", Calc(Method.LRFD, combo)
    d = max(a.line.diameter for a in group)
    need = c.step("l_{min}", "8 d_a", 8 * d, Kind.LENGTH, clause, d_a=(d, Kind.LENGTH))
    out.append(_named(c.result("", clause, need, min(a.line.hef for a in group) + b.grout,
                               Kind.LENGTH), "anchor_stretch", b.name))
    return out


def _cast_in(m, f: ConcreteForces, method: Method, combo: str, quake: Quake | None = None
             ) -> list[CheckResult]:
    b = f.block
    cast = [a for a in f.anchors if a.line.kind != "through"]
    if not cast:
        return []
    out: list[CheckResult] = []
    top = max(a.tension for a in cast)
    pulled = [a for a in cast if a.tension > SMALL * top]
    thick = m.source.pieces[b.plate].thickness
    if method is not Method.LRFD:
        rods = [a for a in cast if a.line.kind == "rod"]
        for a in rods:
            spec = _spec(a.line)
            V = float(np.linalg.norm(a.shear[:2])) if a.line.shear else 0.0
            out.append(kernel_bolts.bolt_tension_shear(spec, max(a.tension, 0.0), V, method,
                                                       combo=combo))
        return [_named(_worst(out), "anchor_steel_tension", b.name)] if out else []
    low = bool(b.seismic) and quake is not None and quake.share > SHARE
    tension = _tension(b, pulled, combo, low) if top > 1.0 else []
    active = [a for a in cast if a.line.shear]
    V = sum(float(np.linalg.norm(a.shear[:2])) for a in active)
    shear = _shear(b, active, combo) if V > 1.0 else []
    out = tension + shear
    if tension and shear:
        def ratio(rs: list[CheckResult]) -> float:
            return max((r.ratio for r in rs if r.applicable), default=0.0)

        out.append(aci.tension_shear_interaction(ratio(tension), 1.0, ratio(shear), 1.0,
                                                 combo=combo))
    if low and b.seismic == "ductile" and quake is not None and quake.strong:
        # §17.10.5.3(a): the tension of the amplified earthquake is not asked for
        out = [r for r in out if r not in tension]
    named = [_named(r, KEYS[r.id], b.name) for r in out]
    if low and tension and b.seismic == "ductile" and quake is not None and not quake.strong:
        named += _ductile(b, pulled, combo)
    rods = [a for a in active if a.line.kind == "rod"]
    if shear and rods:  # they bend between the washer and the grout (DG1 Example 4.11)
        named.append(_named(_worst(rod_combined(
            a.tension, float(np.linalg.norm(a.shear[:2])), a.line.diameter, _spec(a.line).material
            .Fnt, _spec(a.line).material.Fnv_N, (thick + washer_thickness(a.line.diameter) / 2) / 2,
            combo=combo) for a in rods), "anchor_bending", b.name))
    return named


def washer_thickness(d: float) -> float:
    """Of the plate washer of a rod [mm]: that of AISC Manual Table 14-2, or d/3."""
    from openconex.core.bolting import base_plate_hole
    from openconex.units import from_internal

    try:
        return float(base_plate_hole(from_internal(d, Kind.LENGTH, "in"))[2])
    except ValueError:
        return d / 3


def _spec(a: AnchorLine) -> BoltSpec:
    return BoltSpec(diameter=a.diameter, grade=a.grade, threads=Threads.INCLUDED)


# ------------------------------------------------------------------------- bolts through
def _through(m, f: ConcreteForces, method: Method, combo: str) -> list[CheckResult]:
    from openfemconex.free_joint_checks import Edges as Borders

    b = f.block
    bolts = [a for a in f.anchors if a.line.kind == "through"]
    if not bolts:
        return []
    spec = _spec(bolts[0].line)

    def shear(a: AnchorForce) -> float:
        return max(float(np.linalg.norm(a.shear[:2])), float(np.linalg.norm(a.far[:2]))) \
            if a.line.shear else 0.0

    T, V = max(a.tension for a in bolts), max(shear(a) for a in bolts)
    out = [_named(kernel_bolts.bolt_tension(spec, T, method, combo), "bolt_tension", b.name)]
    if V <= 1.0:
        return out
    out += [_named(kernel_bolts.bolt_shear(spec, V, method, combo=combo), "bolt_shear", b.name),
            _named(_worst(kernel_bolts.bolt_tension_shear(spec, a.tension, shear(a), method,
                                                          combo=combo) for a in bolts),
                   "bolt_combined", b.name)]
    borders = Borders(m.source)
    for name, side in zip(b.plates, ("shear", "far"), strict=False):
        piece = m.source.pieces[name]
        Fu, t = grade_of(piece.grade).Fu, piece.thickness
        found = []
        for a in bolts:
            F = -np.asarray(getattr(a, side)[:2], dtype=float) @ b.axes[:2]
            R = float(np.linalg.norm(F))
            if R < 1.0:
                continue
            found.append(kernel_bolts.bolt_bearing(spec, t, Fu, R, method, combo=combo))
            at, way = piece.local(b.world(*a.line.at))[:2], piece.axes[:2] @ F / R
            distance, free = borders.run(piece, at, way)
            if free:
                found.append(kernel_bolts.bolt_tearout(
                    spec, t, Fu, max(distance - a.line.hole / 2, 0.0), R, method, combo=combo))
        if found:
            out.append(_named(_worst(found), "bearing", b.name, name))
    return out


# ------------------------------------------------------------------------- shear lug
def _lug(m, f: ConcreteForces, method: Method, combo: str) -> list[CheckResult]:
    """The lug takes the whole shear in its direction, as in Design Guide 1: friction does not
    help it."""
    b, lug = f.block, f.block.lug
    if lug is None:
        return []
    total = f.lug[:2] + sum((v[:2] for v in f.slid.values()), np.zeros(2)) \
        + sum((np.asarray(a.shear[:2]) for a in f.anchors), np.zeros(2))
    P = sum(C for C, *_ in f.pressed.values()) - sum(a.tension for a in f.anchors)
    out: list[CheckResult] = []
    for i, key in enumerate("uv"):
        V = abs(float(total[i]))
        if lug.direction not in (key, "both") or V <= 1.0:
            continue
        side = 2 * i + (1 if total[i] > 0 else 0)
        out += _one_way(b, lug, V, side, P, method, combo)
    best: dict[str, CheckResult] = {}
    for r in out:
        if r.id not in best or r.ratio > best[r.id].ratio:
            best[r.id] = r
    return list(best.values())


def _lug_depth(lug: LugLine) -> float:
    """Depth of the area that bears: up to 2 t under the face of the concrete and, in a cross, at
    each side of the other plate, which stiffens it (ACI 318-19 §17.11.2.1.1)."""
    depth = min(lug.embedment, 2 * lug.thickness)
    if lug.direction == "both":
        depth += (lug.embedment - depth) * min(5 * lug.thickness / lug.width, 1.0)
    return depth


def _one_way(b: Block, lug: LugLine, V: float, side: int, P: float, method: Method, combo: str
             ) -> list[CheckResult]:
    out: list[CheckResult] = []
    if method is Method.LRFD:
        depth = _lug_depth(lug)
        # §17.11.2.2: compression helps the bearing and tension harms it
        n = sum(1 for a in b.anchors)
        factor = 1.0
        if P > 0:
            factor = min(1 + 4 * P / (b.size[0] * b.size[1] * b.fc), 2.0)
        elif P < 0 and n:
            steel = sum(a.area * aci.futa(a.Fu, a.Fy) for a in b.anchors)
            factor = max(1 + P / steel, 0.0)
        out.append(_named(aci.shear_lug_bearing(lug.width, depth, b.fc, V, method, factor, combo),
                          "lug_bearing", b.name))
        edge = b.edges[side]
        if edge:
            i, way = side // 2, 1.0 if side % 2 else -1.0
            ca1 = edge - way * lug.at[i] - lug.thickness / 2
            near = [b.edges[k] for k in (2 * (1 - i), 2 * (1 - i) + 1)]
            c = lug.at[1 - i]
            ca2 = tuple(e + s * c - lug.width / 2 if e else None
                        for e, s in zip(near, (1.0, -1.0), strict=True))
            out.append(_named(aci.shear_lug_breakout(lug.width, lug.embedment, ca1, b.fc, V, method,
                                                     (ca2[0], ca2[1]), b.lightweight, combo),
                              "lug_breakout", b.name))
    M, steel = V * (b.grout + lug.embedment / 2), grade_of(lug.grade)
    out += [_named(_worst(lug_steel_checks(lug.width, lug.thickness, steel.Fy, steel.Fu, V, M,
                                           method, combo)), "lug_steel", b.name)]
    if lug.weld > 0:
        out.append(_named(lug_weld(lug.width, lug.thickness, lug.weld,
                                   ELECTRODES[lug.electrode].FEXX, V, M, method, combo),
                          "lug_weld", b.name))
    return out


# ------------------------------------------------------------------------- all together
LOST = 0.05
"""Part of the shear of the members that may not reach the concrete that holds them alone."""


def _balance(m, f: ConcreteForces, forces: Iterable[Forces], method: Method, combo: str
             ) -> list[CheckResult]:
    """The shear of the members against that of the anchors, the friction and the lug. The end of
    a member that does not carry some force is held, and what it takes there does not reach the
    concrete: more than :data:`LOST` of the shear is an error of the data."""
    joint, b = m.source.joint, f.block
    pushes = [np.array([q.N, q.Vy, q.Vz]) @ joint.member(q.member).axes() @ b.axes[:2].T
              for q in forces]
    size = sum(float(np.linalg.norm(F)) for F in pushes)
    if len(m.source.blocks) > 1 or any(q.supported for q in joint.members) or size < 1.0:
        return []
    taken = sum((a.shear + a.far for a in f.anchors), np.zeros(2)) + f.lug + sum(
        f.slid.values(), np.zeros(2))
    c = Calc(method, combo)
    lost = c.step(r"|\Sigma V - V_c|", "FEM", float(np.linalg.norm(sum(pushes) - taken)),
                  Kind.FORCE, BALANCE)
    limit = c.step(r"0.05\,\Sigma|V|", "FEM", LOST * size, Kind.FORCE, BALANCE)
    r = _named(c.result("", BALANCE, lost, limit, Kind.FORCE), "base_shear", b.name)
    return [r] if r.ratio > 1 else []


def concrete_checks(m, res, method: Method, combo: str, forces: Iterable[Forces] = (),
                    quake: Quake | None = None) -> list[CheckResult]:
    out: list[CheckResult] = []
    forces = list(forces)
    for f in res.concrete:
        out += _balance(m, f, forces, method, combo)
        out += (_plates(m, f, method, combo) + _cast_in(m, f, method, combo, quake)
                + _through(m, f, method, combo) + _lug(m, f, method, combo))
    return out


def concrete_layout(source: Resolved, label: Callable[[str], str] = str) -> list[CheckResult]:
    """Spacing and edge distances of the anchors (ACI 318-19 §17.9.2) and of their holes in the
    plate (AISC 360-22 §J3.5)."""
    from openfemconex.free_joint_checks import Edges as Borders

    out: list[CheckResult] = []
    borders = Borders(source)
    combo = detailing.DETAIL_COMBO

    def limit(key: str, clause: str, symbol: str, text: str, need: float, have: float,
              *where: str) -> None:
        c = Calc(Method.LRFD, combo)
        c.step(symbol, text, need, Kind.LENGTH, clause)
        out.append(_named(c.result("", clause, need, max(round(have, 4), 0.0), Kind.LENGTH), key,
                          *where))

    for b in source.blocks:
        cast = [a for a in b.anchors if a.kind != "through"]
        bolts = [a for a in b.anchors if a.kind == "through"]
        pairs = [(math.dist(p.at, q.at), max(p.diameter, q.diameter))
                 for i, p in enumerate(cast) for q in cast[i + 1:]]
        if pairs:
            s, d = min(pairs, key=lambda q: q[0] / q[1])
            limit("anchor_spacing", f"{ACI} Tabla 17.9.2(a)", "s_{min}", "4 d_a", 4 * d, s, b.name)
        if len(bolts) > 1:
            close = min(((p.at, q.at) for i, p in enumerate(bolts) for q in bolts[i + 1:]),
                        key=lambda pq: math.dist(*pq))
            out += [_named(r, "bolt_spacing", b.name)
                    for r in [_worst(detailing.bolt_layout(close, bolts[0].diameter, ()))]]
        cover = [(getattr(_edges(b, [a.at]), s), a) for a in cast for s in SIDES]
        found = [(v, a) for v, a in cover if v is not None]
        if found:
            v, a = min(found, key=lambda q: q[0])
            head = math.sqrt(4 / math.pi * a.head + a.diameter ** 2)
            limit("anchor_concrete_edge", f"{ACI} Tabla 17.9.2(a), §20.5.1.3", "c_{min}",
                  r"c_c + d_h/2", COVER + head / 2, v, b.name)
        if b.lug is not None and cast:
            limit("lug_anchor", f"{ACI} §17.11.1", "h_{ef}", "2.5 h_{sl}", 2.5 * b.lug.embedment,
                  min(a.hef for a in cast), b.name)
        for name in b.plates:
            piece = source.pieces[name]
            for group in ([a for a in cast if a.hole and name == b.plate], bolts):
                near = [(borders.nearest(piece, piece.local(b.world(*a.at))[:2]), a)
                        for a in group]
                near = [q for q in near if math.isfinite(q[0])]
                if near:
                    v, a = min(near, key=lambda q: q[0])
                    r = detailing.bolt_layout((), a.diameter, [("", label(name), v)])[0]
                    out.append(_named(r, "bolt_edge", b.name, name))
        studs = [a for a in cast if a.kind == "stud"]
        if studs:
            d = max(a.diameter for a in studs)
            limit("stud_diameter", f"{AISC} §I8.1", "d", r"\le 2.5 t", d,
                  2.5 * source.pieces[b.plate].thickness, b.name)
    return out


COVER = 38.0
"""Cover of the concrete over the head of an anchor [mm]: 1½ in, for bars in concrete exposed to
weather or in contact with the ground up to No. 5 (ACI 318-19 Table 20.5.1.3.1)."""


def notes(source: Resolved) -> list[str]:
    """What of the concrete no check of the program covers."""
    from openfemconex.i18n import tr

    out = []
    for b in source.blocks:
        out.append(tr("{name}: el concreto del modelo es elástico y no se fisura. Su flexión, su "
                      "cortante, su punzonamiento y su refuerzo no se verifican aquí: van en el "
                      "diseño de la cimentación, el muro o la columna.", name=b.name))
        if any(a.kind != "through" for a in b.anchors):
            out.append(tr("{name}: ACI 318 es de resistencia (LRFD). En las combinaciones ASD solo "
                          "se verifican el acero de las varillas y el aplastamiento bajo la "
                          "placa.", name=b.name))
            out.append(tr("{name}: el refuerzo de anclaje y las anclas posinstaladas no se "
                          "verifican.", name=b.name))
            out.append(tr("{name}: diseño sísmico de las anclas (ACI 318-19 §17.10) sin activar; "
                          "actívelo en el concreto si la estructura es de categoría C o mayor.",
                          name=b.name) if not b.seismic else
                       tr("{name}: el refuerzo que asegura el cono de concreto en un sismo (ACI "
                          "318-19 §17.10.5.4) y las piezas que la placa sujeta se revisan aparte.",
                          name=b.name))
        if any(a.shear for a in b.anchors if a.kind == "rod"):
            out.append(tr("{name}: las varillas toman el cortante solo si sus arandelas van "
                          "soldadas a la placa; esa soldadura no se verifica.", name=b.name))
        if any(a.shear for a in b.anchors if a.kind == "through"):
            out.append(tr("{name}: el aplastamiento del mortero alrededor de los pernos y su "
                          "flexión en la holgura no se verifican.", name=b.name))
        if b.embedded and b.by_anchors:
            out.append(tr("{name}: la soldadura de los pernos de cabeza a la placa va según AWS "
                          "D1.1 y no se verifica.", name=b.name))
    return out
