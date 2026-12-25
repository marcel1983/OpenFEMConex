# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Seismic design of a free joint (AISC 341-22, AISC 358-22 and ACI 318-19 §17.10).

Each member of the joint has a role in the seismic system (key ``seismic`` of its row), and the
program adds the combinations with what that member can deliver when it yields:

* ``OCBF`` and ``SCBF``: brace of an ordinary or special concentrically braced frame. In the
  combinations with the amplified earthquake its axial force is limited to its expected strength
  (F1.6a), or replaced by it in the two analyses of F2.3: (a) every brace at its expected strength
  and (b) those in compression at their post-buckling strength.
* ``collector``: beam that balances the braces. What the joint passes to the member that holds it
  stays that of the combination, and this beam takes the change of the forces of the braces, as in
  the connections of the catalogue.
* ``IMF`` and ``SMF``: beam of a moment frame. Its plastic hinge brings the probable maximum moment
  M_pr = C_pr R_y F_y Z_e and the shear of the two hinges of the span with that of the gravity
  load (AISC 358-22 §2.4), swaying to each side.
* ``SFRS`` and ``SMF_column``: member of a column splice (D2.5, E3.6g).
* ``SMF_splice``: member of a beam splice of a special moment frame, for R_y F_y Z.

In those combinations the member that yields has its expected strength, R_y F_y and R_t F_u
(A3.2), and its own yielding is not a check: it is what the design looks for. Everything else has
the usual margins. :func:`requirements` has what does not depend on the loads, and :func:`notes`
what of AISC 341 no check of the program covers.

Units: N, mm, MPa."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np
from openconex.connections.bracing.chevron_seismic import HORIZONTAL
from openconex.connections.bracing.seismic import ELLIPTICAL, LINEAR
from openconex.connections.moment.seismic import PLATES
from openconex.core.checks import CheckResult
from openconex.core.loads import LoadCombination, Method
from openconex.core.materials import ELECTRODES
from openconex.kernel.design import WELD, Calc
from openconex.units import Kind

from openfemconex.brace_seismic import POST_BUCKLING, SLENDERNESS, alpha_s
from openfemconex.free_joint.model import (
    COMPONENTS,
    Bolts,
    Forces,
    FreeJoint,
    JointError,
    Member,
    Plate,
    Reduce,
    Slot,
    Weld,
)
from openfemconex.free_joint.pieces import Edge, Piece, Resolved, shape_of
from openfemconex.free_joint.shapes import Profile, aisc_shapes, own_sizes
from openfemconex.free_joint.steels import expected, grade_of, ratios
from openfemconex.model import E_STEEL
from openfemconex.splice_seismic import FLANGE_SHARE, LOCATION, PJP_FACTOR, SHORT_COLUMN

__all__ = ["BEAMS", "BRACES", "CLEARANCES", "COLUMNS", "ROLES", "Quake", "Role", "capacity",
           "combinations", "drift_checks", "expected_joint", "notes", "pjp_checks",
           "requirements", "roles"]

A341, A358, A360 = "AISC 341-22", "AISC 358-22", "AISC 360-22"
COMBO = "AISC 341"
"""Name of the block of the requirements in the table of checks."""
ROLES = {"": "Sin diseño sísmico", "OCBF": "Arriostre de un OCBF", "SCBF": "Arriostre de un SCBF",
         "collector": "Viga que equilibra los arriostres", "IMF": "Viga de un IMF",
         "SMF": "Viga de un SMF", "SFRS": "Columna empalmada del sistema sísmico",
         "SMF_column": "Columna empalmada de un SMF", "SMF_splice": "Viga empalmada de un SMF"}
BRACES, BEAMS = ("OCBF", "SCBF"), ("IMF", "SMF")
COLUMNS = ("SFRS", "SMF_column")
CLEARANCES = {"linear": "Recta, 2 t", "curved": "Curva, 8 t (6 t si hay un solo borde soldado)"}
"""Room of the gusset for the brace to buckle out of its plane (Commentary F2.6c.3)."""
SHARE = 0.20
"""ACI 318-19 §17.10.5.1: part of the earthquake over which the anchors have seismic design."""
DRIFTS = {"SMF": (0.04, "§E3.6b"), "IMF": (0.02, "§E2.6b")}
KEPT = 0.80
"""Part of M_p that a moment connection still has at the drift of :data:`DRIFTS`."""
D, L, F, M = Kind.DIMENSIONLESS, Kind.LENGTH, Kind.FORCE, Kind.MOMENT


def _named(r: CheckResult, key: str, *where: str) -> CheckResult:
    from openfemconex.free_joint_checks import _named as named

    return named(r, key, *where)


# ------------------------------------------------------------------------- the data
@dataclass(frozen=True)
class Role:
    """What a member is in the seismic system."""

    system: str
    length: float = 0.0
    """Brace: its length between hinges, for its buckling; 0: its compression is R_y F_y A_g."""
    k: float = 1.0
    gusset: str = ""
    clearance: str = "linear"
    hinge: float = 0.0
    """Beam: from the node to its plastic hinge."""
    span: float = 0.0
    """Beam: between its two plastic hinges."""
    gravity: float = 0.0
    """Beam: shear of the gravity load at the hinge, down; 0: that of the combinations."""
    cpr: float = 0.0
    """Beam: C_pr; 0: (F_y + F_u)/(2 F_y), up to 1.2."""
    axial: float = 0.0
    """Beam: compression of the column at the joint, for the sum of moments."""
    prequalified: bool = False
    """Beam: a prequalified connection of AISC 358, with its own resistance factors (§2.4.1)."""
    story: float = 0.0
    splice_height: float = 0.0
    clear_height: float = 0.0
    protected: float = 0.0
    distance: float = 0.0
    full: bool = True
    """Beam splice: designed for R_y F_y Z of the beam."""


def roles(data: Mapping[str, Any], units) -> dict[str, Role]:
    """By member, those that have one."""
    from openfemconex.free_joint_project import _Reader

    out = {}
    for row in data.get("members") or ():
        system = str(row.get("seismic") or "")
        if not system:
            continue
        name = str(row.get("name") or "")
        if system not in ROLES:
            raise JointError(f"barra «{name}»: papel sísmico desconocido: {system}")
        r = _Reader(row, units)

        def size(key: str, text: str, needed: bool = False, r=r, name=name) -> float:
            try:
                value = r.length(key, text, 0.0)
            except JointError as error:
                raise JointError(f"barra «{name}»: {error}") from error
            if needed and value <= 0:
                raise JointError(f"barra «{name}»: falta {text}")
            return value

        beam, brace = system in BEAMS, system in BRACES
        if system not in ("collector",) and ratios(str(row.get("grade") or "")) is None:
            raise JointError(f"barra «{name}»: AISC 341-22 Tabla A3.2 no da R_y para "
                             f"{row.get('grade')}")
        if row.get("supported") and system != "collector":
            raise JointError(f"barra «{name}»: sostiene el nudo; el papel sísmico va en las barras "
                             "que traen las fuerzas")
        clearance = str(row.get("clearance") or "linear")
        if clearance not in CLEARANCES:
            raise JointError(f"barra «{name}»: holgura de la cartela desconocida: {clearance}")
        out[name] = Role(
            system, size("brace_length", "la longitud del arriostre") if brace else 0.0,
            (r.number("brace_k", "K") or 1.0) if brace else 1.0,
            str(row.get("gusset") or "") if brace else "", clearance,
            size("hinge", "la distancia del nudo a la rótula", True) if beam else 0.0,
            size("hinge_span", "la distancia entre rótulas", True) if beam else 0.0,
            r.length("gravity_shear", "cortante de gravedad", 0.0, Kind.FORCE) if beam else 0.0,
            r.number("cpr", "C_pr") if beam else 0.0,
            r.length("column_axial", "compresión de la columna", 0.0, Kind.FORCE)
            if beam else 0.0,
            bool(row.get("prequalified")) if beam else False,
            size("story_height", "la altura de entrepiso") if system in COLUMNS else 0.0,
            size("splice_height", "la altura del empalme") if system in COLUMNS else 0.0,
            size("clear_height", "la altura libre") if system in COLUMNS else 0.0,
            size("protected", "la zona protegida") if system == "SMF_splice" else 0.0,
            size("splice_distance", "la distancia de la columna al empalme", True)
            if system == "SMF_splice" else 0.0, bool(row.get("splice_expected", True)))
    return out


@dataclass(frozen=True)
class Quake:
    """The earthquake in a combination."""

    share: float
    """The largest part of a force of a member that comes from it."""
    strong: bool = False
    """Amplified by Ω0, or by what the members can deliver."""


# ------------------------------------------------------------------------- expected strengths
def tabulated(section: str) -> Mapping[str, Any]:
    """Properties of the AISC table, which has the fillets and the round corners that the walls
    of the model leave out; empty for a section given by its sizes."""
    if own_sizes(section):
        return {}
    return aisc_shapes().get(section).properties


def area_of(m: Member) -> float:
    return float(tabulated(m.section).get("A") or shape_of(m).area)


def plastic_of(m: Member, about: str = "y") -> float:
    """Plastic modulus about the y axis, that of the bending in the plane of the web, or z."""
    s = shape_of(m)
    given = tabulated(m.section).get("Zx" if about == "y" else "Zy")
    return float(given or s.plastic(about))


def web_ratio(m: Member) -> float:
    """h/t_w of an I shape."""
    s = shape_of(m)
    return float(tabulated(m.section).get("h/tw") or (
        s.depth - s.wall("top").thickness - s.wall("bottom").thickness) / s.wall("web").thickness)


def least_radius(m: Member) -> float:
    """Smallest radius of gyration, about any axis."""
    s, given = shape_of(m), tabulated(m.section)
    if s.kind == "L" and given.get("rz"):
        return float(given["rz"])
    if s.kind != "2L" and given.get("rx") and given.get("ry"):
        return float(min(given["rx"], given["ry"]))
    if s.straight("y") and s.straight("z"):
        return math.sqrt(min(s.inertia("y"), s.inertia("z")) / s.area)
    middle = sum(np.array([w.y, w.z]) * w.width * w.thickness for w in s.walls) / s.area
    total = np.zeros((2, 2))
    for w in s.walls:
        a = w.width * w.thickness
        q = np.array([w.y, w.z]) - middle
        along = (w.width, w.thickness) if w.way == "y" else (w.thickness, w.width)
        total += a * np.outer(q, q) + a / 12 * np.diag(np.square(along))
    return math.sqrt(float(np.linalg.eigvalsh(total)[0]) / s.area)


@dataclass(frozen=True)
class Capacity:
    """Expected strengths of a brace, not divided by α_s."""

    Ry: float
    Fy: float
    area: float
    r: float
    length: float
    Fne: float
    tension: float
    compression: float

    @property
    def slenderness(self) -> float:
        return self.length / self.r


def capacity(m: Member, role: Role, Ry: float = 0.0) -> Capacity:
    """F2.3 of AISC 341-22, or F1.6a in an OCBF. ``Ry``: 1 for the nominal strength."""
    area, found = area_of(m), ratios(m.grade)
    assert found is not None
    Ry, Fy, r = Ry or found[0], grade_of(m.grade).Fy, least_radius(m)
    Fye, KL = Ry * Fy, role.k * role.length
    over = 0.877 if role.system == "SCBF" else 1.0
    T = Fye * area
    Fne = Fye / over
    if KL > 0:
        Fe = math.pi ** 2 * E_STEEL / (KL / r) ** 2
        Fne = 0.658 ** (Fye / Fe) * Fye if Fye / Fe <= 2.25 else 0.877 * Fe
    return Capacity(Ry, Fy, area, r, KL, Fne, T, min(T, Fne * area / over))


def hinge_moment(joint: FreeJoint, m: Member, role: Role) -> tuple[float, float, float]:
    """(C_pr, Z_e, M_pr) of the plastic hinge of a beam (AISC 358-22 Eq. 2.4-1): with the reduced
    section when the hinge is inside a cut of its flanges."""
    s, steel, found = shape_of(m), grade_of(m.grade), ratios(m.grade)
    assert found is not None
    Z = plastic_of(m)
    if s.kind in ("W", "I"):
        for op in joint.operations:
            if isinstance(op, Reduce) and op.member == m.name:
                t = [s.wall(k) for k in ("top", "bottom")]
                Z -= sum(2 * op.depth * w.thickness for w in t) * abs(t[0].z - t[1].z) / 2
                break
    cpr = role.cpr or min((steel.Fy + steel.Fu) / (2 * steel.Fy), 1.2)
    return cpr, Z, cpr * found[0] * steel.Fy * Z


# ------------------------------------------------------------------------- combinations
def combinations(joint: FreeJoint, who: Mapping[str, Role], combos: list[LoadCombination],
                 made: list, parts: Callable[[LoadCombination, str], dict[str, Forces]]) -> list:
    """The combinations of a joint with members that yield. ``made``: those of the load cases, in
    the order of ``combos``; ``parts(combo, which)``: its forces of the earthquake (``quake``) or
    without it (``gravity``)."""
    marked = []
    for c, own in zip(combos, made, strict=True):
        if c.seismic:
            own = replace(own, quake=Quake(_share(own.forces, parts(c, "quake")), c.overstrength))
        marked.append((c, own))
    if not who:
        return [own for _, own in marked]
    seismic = [c for c in combos if c.seismic]
    strong = [c for c in seismic if c.overstrength]
    if any(r.system == "OCBF" for r in who.values()) and not strong:
        raise JointError("el arriostre de un OCBF necesita combinaciones con sobrerresistencia: "
                         "agregue un caso de tipo E, S_DS y Ω0 en las combinaciones")
    if any(r.system == "SCBF" for r in who.values()) and not seismic:
        raise JointError("el diseño por capacidad necesita combinaciones con sismo: agregue un "
                         "caso de tipo E y S_DS en las combinaciones")
    braced = any(r.system in BRACES for r in who.values())
    base = [c.name for c in strong or seismic]
    out = []
    for c, own in marked:
        out += _braced(joint, who, own, parts(c, "quake")) if braced and c.name in base else [own]
    # AISC 358 is LRFD alone; without an earthquake among the loads, the gravity of any of them
    out += _hinged(joint, who, [c for c in seismic if c.method is Method.LRFD]
                   or [c for c in combos if c.method is Method.LRFD], parts)
    methods = sorted({c.method for c in combos}, key=lambda m: m.value)
    out += _spliced(joint, who, [own for _, own in marked], methods)
    for c in out:
        for name, f in c.forces.items() if c.expected else ():
            m = joint.member(name)
            left = [k for k in COMPONENTS if getattr(f, k) and k not in m.carries]
            if left and not m.supported:
                raise JointError(f"barra «{name}»: marque {', '.join(left)} en las fuerzas que "
                                 f"trae: la combinación {c.name} la usa")
    return out


def _share(total: Mapping[str, Forces], quake: Mapping[str, Forces]) -> float:
    """Of each force of each member that is not negligible, the largest part of the earthquake."""
    def values(f: Mapping[str, Forces], name: str) -> np.ndarray:
        return np.array([abs(getattr(f[name], k)) if name in f else 0.0 for k in COMPONENTS])

    best = 0.0
    tops = [max((values(total, n)[a:a + 3].max() for n in total), default=0.0) for a in (0, 3)]
    for name in quake:
        q, t = values(quake, name), values(total, name)
        for i in range(6):
            if max(q[i], t[i]) > 0.01 * max(tops[i // 3], 1.0):
                best = max(best, min(q[i] / max(t[i], 1e-9), 1.0))
    return best


def _kept(joint: FreeJoint, forces: Mapping[str, Forces]) -> dict[str, Forces]:
    """Without the reactions given for the members that hold the joint: they are no longer those
    of the new forces."""
    out = {}
    for name, f in forces.items():
        m = joint.member(name)
        if not m.supported:
            out[name] = f
        elif m.carried_through and f.N:
            out[name] = Forces(name, N=f.N, position=f.position)
    return out


def _braced(joint: FreeJoint, who: Mapping[str, Role], own, quake: Mapping[str, Forces]) -> list:
    """A combination with the braces at what they can deliver."""
    a = alpha_s(own.method)
    special = any(r.system == "SCBF" for r in who.values())
    braces = {n: r for n, r in who.items() if r.system in BRACES}
    out = []
    for key in ("a", "b") if special else ("", "b") if _chevron(joint, who) else ("",):
        forces, change = _kept(joint, own.forces), np.zeros(3)
        for name, r in braces.items():
            m, cap = joint.member(name), capacity(joint.member(name), r)
            old = forces.get(name) or Forces(name)
            if r.system == "OCBF":
                N = max(min(old.N, cap.tension / a), -cap.compression / a)
                if key and N < 0:  # the beam of a chevron, with what is left of it
                    N = max(N, -POST_BUCKLING * capacity(m, r, 1.0).compression / a)
            else:
                way = (quake[name].N if name in quake else 0.0) or old.N
                push = cap.compression * (POST_BUCKLING if key == "b" else 1.0)
                N = 0.0 if not way else cap.tension / a if way > 0 else -push / a
            change += (N - old.N) * m.axes()[0]
            forces[name] = replace(old, N=N)
        beams = [n for n, r in who.items() if r.system == "collector"]
        for name in beams:
            m = joint.member(name)
            # one that goes on past the node shares it with its other side
            part = max(len(beams), 2 if m.carried_through else 1)
            f = forces.get(name) or Forces(name)
            forces[name] = replace(f, N=f.N - float(change @ m.axes()[0]) / part)
        clause = f"{A341} F2.3({key})" if special else f"{A341} F1.4a" if key \
            else f"{A341} F1.6a"
        out.append(replace(own, name=f"{own.name} {'SCBF' if special else 'OCBF'}-{key}" if key
                           else own.name,
                           forces=forces, source=clause, quake=Quake(1.0, True),
                           expected=tuple(braces)))
    return out


def _hinged(joint: FreeJoint, who: Mapping[str, Role], seismic: list[LoadCombination],
            parts) -> list:
    """The plastic hinges of the beams of each plane, for the sway to each side."""
    from openfemconex.free_joint_project import Combination

    beams = {n: r for n, r in who.items() if r.system in BEAMS}
    if not beams:
        return []
    planes: list[tuple[np.ndarray, list[str]]] = []
    for name in beams:
        y = joint.member(name).axes()[1]
        for normal, names in planes:
            if abs(float(y @ normal)) > 0.7:
                names.append(name)
                break
        else:
            planes.append((y, [name]))
    rests = [parts(c, "gravity") for c in seismic]

    def down(rest: Mapping[str, Forces]) -> float:
        return sum(-rest[n].Vz for n in beams if n in rest)

    rest = max(rests, key=down, default={})
    out = []
    for k, (normal, names) in enumerate(planes, start=1):
        for sign, mark in ((1.0, "+"), (-1.0, "−")):
            forces = _kept(joint, rest)
            for name in names:
                m, r = joint.member(name), beams[name]
                Mpr = hinge_moment(joint, m, r)[2]
                # a positive My pulls the +z flange, as the gravity load does
                way = sign * math.copysign(1.0, float(m.axes()[1] @ normal))
                V = r.gravity or max((-q[name].Vz for q in rests if name in q), default=0.0)
                old = forces.get(name) or Forces(name)
                forces[name] = replace(old, My=way * Mpr, Vz=-way * 2 * Mpr / r.span - V,
                                       position=r.hinge)
            title = "AISC 358 " + (f"{k} " if len(planes) > 1 else "") + mark
            out.append(Combination(title, Method.LRFD, forces, source=f"{A358} §2.4",
                                   quake=Quake(1.0, True), expected=tuple(names),
                                   prequalified=all(beams[n].prequalified for n in names)))
    return out


def _other(joint: FreeJoint, m: Member) -> Member:
    """The member on the other side of a splice."""
    others = [o for o in joint.members if o.name != m.name]
    if not others:
        raise JointError(f"barra «{m.name}»: falta la otra barra del empalme")
    return min(others, key=lambda o: float(o.axes()[0] @ m.axes()[0]))


def _spliced(joint: FreeJoint, who: Mapping[str, Role], combos: list, methods: list[Method]
             ) -> list:
    """The combinations of the splices (D2.5b, D2.5c, E3.6g and R_y F_y Z)."""
    from openfemconex.free_joint_project import Combination

    out = []
    bolted = any(isinstance(o, Bolts) for o in joint.operations)
    for name, r in who.items():
        if r.system not in (*COLUMNS, "SMF_splice"):
            continue
        m = joint.member(name)
        both = (m, _other(joint, m))
        pair = [(shape_of(x), grade_of(x.grade).Fy) for x in both]
        found = ratios(m.grade)
        assert found is not None
        at = max((c.forces[name].position for c in combos if name in c.forces), default=0.0)
        small, Fy = min(pair, key=lambda p: p[0].plastic("y") * p[1])

        def add(key: str, method: Method, clause: str, **forces: float) -> None:
            tag = f" {method.value}" if len(methods) > 1 else ""
            some = sum(q.system in (*COLUMNS, "SMF_splice") for q in who.values()) > 1
            out.append(Combination(
                f"{key}{tag}" + (f" {name}" if some else ""), method,  # noqa: B023
                {name: Forces(name, position=at, **forces)}, source=clause,  # noqa: B023
                quake=Quake(1.0, True), expected=(name,)))  # noqa: B023

        for method in methods:
            a = alpha_s(method)
            expected_moment = found[0] * Fy * small.plastic("y") / a
            if r.system == "SMF_splice":
                if not r.full:
                    continue
                V = max((abs(c.forces[name].Vz) for c in combos
                         if c.method is method and name in c.forces), default=0.0)
                add("RyFyZx", method, f"{A341} §E3: R_y F_y Z", My=expected_moment, Vz=-V)
                continue
            tube = small.kind not in ("W", "I")
            share = FLANGE_SHARE * found[0] / a
            if not tube:
                Af = min(s.wall("top").width * s.wall("top").thickness for s, _ in pair)
                add("D2.5b", method, f"{A341} §D2.5b: 0.5 R_y F_y A_f",
                    My=share * Fy * Af * pair[0][0].depth)
            elif not bolted and _pulled(combos, name, method, small):
                add("D2.5b", method, f"{A341} §D2.5b: 0.5 R_y F_y A",
                    N=share * min(f for _, f in pair) * min(s.area for s, _ in pair))
            if r.story > 0:
                Vz, Vy = (min(plastic_of(x, k) * grade_of(x.grade).Fy for x in both) / r.story / a
                          for k in "yz")
                add("D2.5c", method, f"{A341} §D2.5c: M_pc/H", Vz=Vz, Vy=Vy)
            if r.system == "SMF_column" and bolted:
                H = (r.clear_height if tube else 0.0) or r.story
                V = sum(s.plastic("y") * f for s, f in pair) / H / a if H > 0 else 0.0
                add("E3.6g", method, f"{A341} §E3.6g: R_y F_y Z", My=expected_moment, Vz=V)
    return out


def _pulled(combos: list, name: str, method: Method, s: Profile) -> bool:
    """Whether an earthquake pulls part of a tube; also when there is none to tell."""
    quakes = [c for c in combos if c.quake is not None and c.method is method]
    strong = [c for c in quakes if c.quake.strong] or quakes
    if not strong:
        return True
    for c in strong:
        f = c.forces.get(name) or Forces(name)
        bent = sum(abs(getattr(f, k)) * h / 2 / s.inertia(axis)
                   for k, h, axis in (("My", s.depth, "y"), ("Mz", s.width, "z")))
        if f.N / s.area + bent > 0:
            return True
    return False


def expected_joint(joint: FreeJoint, names: Iterable[str]) -> FreeJoint:
    """The joint with those members of expected strength."""
    names = set(names)
    return replace(joint, members=[replace(m, grade=expected(m.grade)) if m.name in names else m
                                   for m in joint.members]) if names else joint


# ------------------------------------------------------------------------- width to thickness
def _limit(key: str, member: str, clause: str, symbol: str, ratio: float, k: float, root: float,
           Ry: float, expr: str = r"\sqrt{E/(R_y F_y)}") -> CheckResult:
    c = Calc(Method.LRFD, COMBO)
    lam = c.step(r"\lambda", symbol, ratio, D, clause)
    limit = c.step(r"\lambda_{max}", f"{k:g} {expr}", k * root, D, clause, R_y=(Ry, D))
    return _named(c.result("", clause, lam, limit, D), key, member)


def _brace_ductility(m: Member, role: Role) -> list[CheckResult]:
    """Table D1.1a: highly ductile in an SCBF, moderately in an OCBF."""
    high = role.system == "SCBF"
    clause = f"{A341} {'F2.5a' if high else 'F1.5a'}, Tabla D1.1a"
    s, found = shape_of(m), ratios(m.grade)
    assert found is not None
    x = E_STEEL / (found[0] * grade_of(m.grade).Fy)
    root, Ry = math.sqrt(x), found[0]
    if s.kind == "O":
        return [_limit("seismic_ductility", m.name, clause, "D/t", s.depth / s.walls[0].thickness,
                       0.053 if high else 0.062, x, Ry, r"\,E/(R_y F_y)")]
    if s.kind in ("HSS", "B"):
        t = min(w.thickness for w in s.walls)
        return [_limit("seismic_ductility", m.name, clause, "(H - 3t)/t",
                       (max(s.depth, s.width) - 3 * t) / t, 0.65 if high else 0.76, root, Ry)]
    k = 0.30 if high else 0.38
    if s.kind in ("W", "I"):
        return [_limit("seismic_ductility", m.name, clause, "b_f/(2 t_f)",
                       max(w.width / (2 * w.thickness) for w in (s.wall("top"), s.wall("bottom"))),
                       k, root, Ry),
                _limit("seismic_web_ductility", m.name, clause, "h/t_w",
                       web_ratio(m), 1.49, root, Ry)]
    # the free width of an angle counts from its heel, and that of a tee is half its flange
    wide = max((w.width + (w.thickness if s.kind in ("L", "2L") else 0.0)) / w.thickness
               / (2 if s.kind == "T" and w.way == "y" else 1) for w in s.walls)
    return [_limit("seismic_ductility", m.name, clause, "b/t", wide, k, root, Ry)]


def _frame_ductility(m: Member, system: str, N: float) -> list[CheckResult]:
    """Table D1.1b for a beam or a column of a moment frame. ``N``: its largest compression."""
    s, found = shape_of(m), ratios(m.grade)
    if s.kind not in ("W", "I") or found is None:
        return []
    high = system == "SMF"
    clause = f"{A341} §{'E3.5a' if high else 'E2.5a'}, Tabla D1.1b"
    Fy = grade_of(m.grade).Fy
    root = math.sqrt(E_STEEL / (found[0] * Fy))
    flange = s.wall("top")
    Ca = N / (found[0] * Fy * area_of(m))
    return [_limit("seismic_ductility", m.name, clause, "b_f/(2 t_f)",
                   flange.width / (2 * flange.thickness), 0.30 if high else 0.38, root, found[0]),
            _limit("seismic_web_ductility", m.name, clause, "h/t_w",
                   web_ratio(m),
                   (2.5 if high else 5.4) * max(1 - Ca, 0.0) ** 2.3, root, found[0])]


# ------------------------------------------------------------------------- braces
def _crossing(p: Piece, point: np.ndarray, normal: np.ndarray) -> list[tuple[float, float]]:
    """Where a plane cuts the outline of a piece, along the line that they share: pairs of
    positions, without its openings nor its holes."""
    d = normal @ p.axes[:2].T
    size = float(np.linalg.norm(d))
    if size < 1e-6:
        return []
    d = d / size
    across, level = np.array([-d[1], d[0]]), float((point - p.origin) @ normal) / size

    def cuts(ring) -> list[float]:
        found = []
        for a, b in zip(ring, [*ring[1:], ring[0]], strict=True):
            u, v = float(np.dot(a, d)) - level, float(np.dot(b, d)) - level
            if (u > 0) != (v > 0):
                q = np.array(a) + u / (u - v) * (np.array(b) - np.array(a))
                found.append(float(q @ across))
        return sorted(found)

    solid, empty = cuts(p.outline), [cuts(o) for o in p.openings]
    pairs = list(zip(solid[::2], solid[1::2], strict=False))
    gone = [g for o in empty for g in zip(o[::2], o[1::2], strict=False)]
    for lo, hi in gone:
        pairs = [q for a, b in pairs for q in ((a, min(b, lo)), (max(a, hi), b)) if q[1] > q[0]]
    return pairs


def _groups(source: Resolved, without: str) -> dict[str, set[str]]:
    """Pieces that go together when one of them is taken out: by piece, all those joined to it."""
    links: dict[str, set[str]] = {n: set() for n in source.pieces}
    ties = [(e.piece, e.to) for e in source.edges]
    ties += [(a, b) for q in source.bolts for a in q.pieces for b in q.pieces if a != b]
    bodies: dict[str, list[str]] = {}
    for n, p in source.pieces.items():
        if p.body:
            bodies.setdefault(p.body, []).append(n)
    ties += [(g[0], n) for g in bodies.values() for n in g[1:]]
    for a, b in ties:
        if without not in (a, b):
            links[a].add(b)
            links[b].add(a)
    out: dict[str, set[str]] = {}
    for start in links:
        if start in out:
            continue
        seen, todo = {start}, [start]
        while todo:
            for n in links[todo.pop()] - seen:
                seen.add(n)
                todo.append(n)
        out |= {n: seen for n in seen}
    return out


def gusset_of(source: Resolved, member: str, role: Role) -> str:
    """The plate that a brace comes to: the one of the data, or the only one joined to it that is
    also joined to something else."""
    if role.gusset:
        if role.gusset not in source.pieces:
            raise JointError(f"barra «{member}»: no hay ninguna pieza llamada «{role.gusset}»")
        return role.gusset
    walls = {n for n, p in source.pieces.items() if p.body == member}
    near = {n for e in source.edges for n in (e.piece, e.to) if walls & {e.piece, e.to}}
    near |= {n for b in source.bolts if walls & set(b.pieces) for n in b.pieces}
    found = []
    for n in sorted(near - walls):
        if source.pieces[n].body:
            continue
        joined = _groups(source, n)[next(iter(walls))]
        others = {q for e in source.edges for q in (e.piece, e.to) if n in (e.piece, e.to)}
        others |= {q for b in source.bolts if n in b.pieces for q in b.pieces}
        if others - joined - {n}:
            found.append(n)
    return found[0] if len(found) == 1 else ""


@dataclass
class _Held:
    """How a gusset is held, and what comes to it from the brace."""

    plate: Piece
    edges: list[Edge]
    """Its welds to the rest of the joint."""
    angles: list[list[np.ndarray]] = field(default_factory=list)
    """Corners of each piece bolted to it that also holds it."""
    held: list[np.ndarray] = field(default_factory=list)
    """Farthest points in which the rest of the joint holds it."""
    tips: list[np.ndarray] = field(default_factory=list)
    """Corners of the brace and of what joins it to the gusset."""


def _held(source: Resolved, member: str, gusset: str, braces: Iterable[str] = ()) -> _Held:
    """``braces``: those that may come to the same plate, and do not hold it."""
    plate = source.pieces[gusset]
    first = next(n for n, p in source.pieces.items() if p.body == member)
    groups = _groups(source, gusset)
    ours, braces = groups[first], set(braces)
    loose, members = set(ours), {m.name for m in source.joint.members}
    for n, group in groups.items():
        bodies = {source.pieces[q].body for q in group} & members
        if bodies and bodies <= braces:
            loose.add(n)
    out = _Held(plate, [e for e in source.edges if gusset in (e.piece, e.to)
                        and not {e.piece, e.to} & loose])
    out.held = [q for e in out.edges for q in (e.start, e.end)]
    for b in source.bolts:  # an angle holds it up to its far edge
        if gusset in b.pieces:
            for n in set(b.pieces) - loose - {gusset}:
                p = source.pieces[n]
                corners = [p.world(q) for q in p.outline]
                out.held += corners
                out.angles.append(corners)
    out.tips = [source.pieces[n].world(q) for n in ours for q in source.pieces[n].outline]
    return out


def _clearance(h: _Held, m: Member, role: Role) -> CheckResult | None:
    """Room for the end of the brace to turn out of the plane of its gusset (F2.6c.3(b))."""
    if not h.held or not h.tips:
        return None
    x, t = m.axes()[0], h.plate.thickness
    clause = f"{A341} F2.6c.3(b); Comentario F2.6c.3"
    c = Calc(Method.LRFD, COMBO)
    line = max(float(q @ x) for q in h.held)
    tip = min(float(q @ x) for q in h.tips)
    if role.clearance == "linear":
        c.step("s_r", r"\text{línea de restricción, desde el nudo}", line, L, clause)
        gap = c.step("L_{libre}", r"s_{punta} - s_r", tip - line, L, clause, s_punta=(tip, L))
        n = LINEAR
    else:
        n, gap = _curved(h, x)
        c.step("L_{libre}", r"\text{de la banda junto a los bordes sujetos}", gap, L, clause)
    need = c.step(f"{n:g} t", f"{n:g} t", n * t, L, clause, t=(t, Kind.THICKNESS))
    return _named(c.result("", clause, need, max(gap, 0.0), L), "seismic_clearance", m.name,
                  h.plate.name)


def _curved(h: _Held, x: np.ndarray) -> tuple[float, float]:
    """(thicknesses that it needs, room) of the band next to the quarter of ellipse between two
    held edges, or next to the only one."""
    p = h.plate
    sides: list[tuple[np.ndarray, list[np.ndarray]]] = []
    out = x @ p.axes[:2].T
    lines = [[p.local(q)[:2] for q in (e.start, e.end)] for e in h.edges]
    for corners in h.angles:  # its far edge, along its longest side
        flat = [p.local(q)[:2] for q in corners]
        way = max((b - a for a, b in zip(flat, [*flat[1:], flat[0]], strict=True)),
                  key=lambda d: float(np.linalg.norm(d)))
        up = np.array([-way[1], way[0]]) / float(np.linalg.norm(way))
        up = up * math.copysign(1.0, float(up @ out))
        top = max(float(q @ up) for q in flat)
        far = sorted((q for q in flat if float(q @ up) > top - 1.0), key=lambda q: float(q @ way))
        lines.append([far[0], far[-1]])
    for a, b in lines:
        way = (b - a) / max(float(np.linalg.norm(b - a)), 1e-9)
        for other, points in sides:
            if abs(float(way @ other)) > 0.97:
                points += [a, b]
                break
        else:
            sides.append((way, [a, b]))
    tips = [p.local(q)[:2] for q in h.tips]
    if len(sides) == 1:
        way, points = sides[0]
        up = np.array([-way[1], way[0]])
        up = up * math.copysign(1.0, float(up @ out))
        return HORIZONTAL, min(float(q @ up) for q in tips) - max(float(q @ up) for q in points)
    if len(sides) != 2 or abs(float(sides[0][0] @ sides[1][0])) > 0.1:
        return ELLIPTICAL, 0.0  # no rule for it: use the straight one
    axes, reach, corner = [], [], []
    for i, (way, _) in enumerate(sides):
        way = way * math.copysign(1.0, float(way @ out))
        corner.append(float(np.mean([q @ way for q in sides[1 - i][1]])))
        axes.append(way)
        reach.append(max(float(q @ way) for q in sides[i][1]) - corner[i])
    # from the opposite corner of the gusset, towards the joint
    from_far = [tuple(max(reach[i] + corner[i] - float(q @ axes[i]), 0.0) for i in (0, 1))
                for q in tips]

    def clear(gap: float) -> bool:
        a, b = reach[0] - gap, reach[1] - gap
        return min(a, b) > 0 and all((u / a) ** 2 + (v / b) ** 2 <= 1 for u, v in from_far)

    if min(reach) <= 0 or not clear(0.0):
        return ELLIPTICAL, 0.0
    low, high = 0.0, min(reach)
    for _ in range(50):
        middle = (low + high) / 2
        low, high = (middle, high) if clear(middle) else (low, middle)
    return ELLIPTICAL, low


def _gusset_welds(joint: FreeJoint, h: _Held, m: Member, method: Method) -> list[CheckResult]:
    """Fillets of the gusset for its expected yielding in shear (F2.6c.4)."""
    clause = f"{A341} F2.6c.4"
    out, groups = [], {e.group: e for e in h.edges if e.piece == h.plate.name and e.size > 0
                       and not e.groove}
    Ry = PLATES.get(h.plate.grade, (1.0, 1.0))[0]
    Fy, t = grade_of(h.plate.grade).Fy, h.plate.thickness
    for op in joint.operations:
        if not isinstance(op, Weld) or op.name not in groups:
            continue
        e, c = groups[op.name], Calc(method, COMBO)
        ru = c.step("r_u", r"0.6 R_y F_y t/\alpha_s", 0.6 * Ry * Fy * t / alpha_s(method),
                    Kind.FORCE_PER_LENGTH, clause, R_y=(Ry, D), F_y=(Fy, Kind.STRESS),
                    t=(t, Kind.THICKNESS))
        rn = c.step("r_n", r"n \times 0.60 F_{EXX} (0.707 w)",
                    len(e.faces) * 0.6 * ELECTRODES[op.electrode].FEXX * e.size / math.sqrt(2),
                    Kind.FORCE_PER_LENGTH, f"{A360} J2.4", n=(len(e.faces), D),
                    w=(e.size, Kind.THICKNESS))
        out.append(_named(c.result("", clause, ru, c.available(
            rn, WELD, Kind.FORCE_PER_LENGTH, clause, "r_n"), Kind.FORCE_PER_LENGTH),
            "seismic_gusset_weld", m.name, op.name))
    return out


def _net_section(source: Resolved, m: Member, role: Role, gusset: str) -> CheckResult | None:
    """Effective net area of a tube with a slot, with the plates that reinforce it, against its
    gross area (F2.5b(c)). For the others the model has it: :func:`notes` says so."""
    slot = next((o for o in source.joint.operations if isinstance(o, Slot)
                 and o.member == m.name), None)
    s = shape_of(m)
    if slot is None or s.kind not in ("O", "HSS", "B"):
        return None
    x = m.axes()[0]
    walls = [p for p in source.pieces.values() if p.body == m.name]
    names, plate = {p.name for p in walls}, source.pieces[slot.to]
    welds = [e for e in source.edges if {e.piece, e.to} & names and slot.to in (e.piece, e.to)
             and e.size > 0]
    if not welds:
        return None
    along = [float(q @ x) for e in welds for q in (e.start, e.end)]
    end, l_ = max(along), max(along) - min(along)
    ties: dict[str, set[str]] = {}
    for e in source.edges:
        ties.setdefault(e.piece, set()).add(e.to)
        ties.setdefault(e.to, set()).add(e.piece)
    drilled = {n for b in source.bolts for n in b.pieces}
    extra = [p for n, p in source.pieces.items() if not p.body and n not in drilled
             and ties.get(n) and ties[n] <= names]
    centre = np.asarray(source.ends[0].point) * 0.0 + sum(
        p.origin for p in walls) / len(walls)

    def section(at: float) -> tuple[float, float, float]:
        """(area of the tube, of the plates, its mean distance from the gusset)."""
        point = centre + (at - float(centre @ x)) * x
        area, far, more = 0.0, 0.0, 0.0
        for p in [*walls, *extra]:
            d = x @ p.axes[:2].T
            across = np.array([-d[1], d[0]]) / max(float(np.linalg.norm(d)), 1e-9)
            level = d / max(float(d @ d), 1e-9) * float((point - p.origin) @ x)
            for a, b in _crossing(p, point, x):
                size = (b - a) * p.thickness
                q = [abs(float((p.world(level + v * across) - plate.origin) @ plate.normal))
                     for v in np.linspace(a, b, 21)]
                area, far = area + size, far + size * float(np.mean(q))
                more += size if p in extra else 0.0
        return area - more, more, far / max(area, 1e-9)

    last = min(float(p.world(q) @ x) for p in walls for q in p.outline) + slot.length
    places = np.linspace(end + 0.1, max(last, end + 0.2) - 0.1, 12)
    An, Ar, bar = min((section(at) for at in places), key=lambda q: q[0] + q[1])
    gross = area_of(m)
    An -= max(s.area - gross, 0.0)  # the round corners
    U = 1.0 if s.kind == "O" and not Ar and l_ >= 1.3 * s.depth else max(1 - bar / l_, 0.0)
    clause, c = f"{A341} F2.5b(c)", Calc(Method.LRFD, COMBO)
    c.step("A_n", r"\text{tubo en la ranura}", An, Kind.AREA, f"{A360} B4.3b")
    if Ar:
        c.step("A_r", r"\text{placas de refuerzo}", Ar, Kind.AREA, clause)
    c.step("U", r"1 - \bar{x}/l", U, D, f"{A360} §D3", x=(bar, L), l=(l_, L))
    Ae = c.step("A_e", "U (A_n + A_r)" if Ar else "U A_n", U * (An + Ar), Kind.AREA, clause)
    return _named(c.result("", clause, gross, Ae, Kind.AREA), "seismic_net_area", m.name)


def _chevron(joint: FreeJoint, who: Mapping[str, Role]) -> bool:
    """Whether the braces come to a beam between its columns, in V or inverted V."""
    return sum(r.system in BRACES for r in who.values()) > 1 and any(
        joint.member(n).supported and joint.member(n).continuous
        for n, r in who.items() if r.system == "collector")


def _brace(source: Resolved, m: Member, role: Role, method: Method, who: Mapping[str, Role]
           ) -> list[CheckResult]:
    out = _brace_ductility(m, role)
    cap, special = capacity(m, role), role.system == "SCBF"
    if cap.length > 0 and (special or _chevron(source.joint, who)):
        clause = f"{A341} F2.5b(a)" if special else f"{A341} F1.5b, Ec. F1-1"
        c = Calc(Method.LRFD, COMBO)
        most = SLENDERNESS if special else c.step(
            r"(L_c/r)_{max}", r"4 \sqrt{E/F_y}", 4 * math.sqrt(E_STEEL / cap.Fy), D, clause,
            F_y=(cap.Fy, Kind.STRESS))
        ratio = c.step("L_c/r", "K L/r", cap.slenderness, D, clause, KL=(cap.length, L),
                       r=(cap.r, L))
        out.append(_named(c.result("", clause, ratio, most, D), "seismic_slenderness", m.name))
    if not special:
        return out
    gusset = gusset_of(source, m.name, role)
    net = _net_section(source, m, role, gusset)
    if net is not None:
        out.append(net)
    if gusset:
        h = _held(source, m.name, gusset, [n for n, r in who.items() if r.system in BRACES])
        room = _clearance(h, m, role)
        out += [room] if room is not None else []
        out += _gusset_welds(source.joint, h, m, method)
    return out


# ------------------------------------------------------------------------- moment frames
def _frame(source: Resolved, who: Mapping[str, Role], combos: list) -> list[CheckResult]:
    """Beams and column of a moment frame: slenderness, moments and panel zone."""
    joint, out = source.joint, []
    beams = {n: r for n, r in who.items() if r.system in BEAMS}
    if not beams:
        return out
    for n, r in beams.items():
        out += _frame_ductility(joint.member(n), r.system, 0.0)
    top = "SMF" if any(r.system == "SMF" for r in beams.values()) else "IMF"
    for col in (m for m in joint.members if m.supported and m.continuous):
        s = shape_of(col)
        if s.kind not in ("W", "I"):
            continue
        N = max((-c.forces[col.name].N for c in combos if c.quake is not None
                 and col.name in c.forces), default=0.0)
        N = max(N, *(r.axial for r in beams.values()))
        out += _frame_ductility(col, top, N)
        if top != "SMF":
            continue
        y = col.axes()[1]
        ours = {n: r for n, r in beams.items() if r.system == "SMF"
                and abs(float(joint.member(n).axes()[1] @ y)) > 0.7}
        if not ours:
            continue
        clause = f"{A341} §E3.4a, Ec. E3-1"
        c, Fy = Calc(Method.LRFD, COMBO), grade_of(col.grade).Fy
        column = c.step(r"\sum M^*_{pc}", r"2 Z_c (F_{yc} - P_r/A_g)",
                        2 * plastic_of(col) * max(Fy - N / area_of(col), 0.0), M, clause,
                        Z_c=(plastic_of(col), Kind.SECTION_MODULUS), P_r=(N, F))
        # each beam at the axis of the column, swaying to the same side
        sums = []
        for combo in combos:
            if combo.source.startswith(A358):
                sums.append(abs(sum(
                    float(joint.member(n).axes()[1] @ y) * (f.My - f.position * f.Vz)
                    for n, f in combo.forces.items() if n in ours)))
        need = c.step(r"\sum M^*_{be}", r"\sum (M_{pr} + V_h x_h)", max(sums, default=0.0), M,
                      clause)
        out.append(_named(c.result("", clause, need, column, M), "seismic_strong_column",
                          col.name))
        clause = f"{A341} §E3.6e, Ec. E3-6"
        deep = max(shape_of(joint.member(n)).wall("web").width for n in ours)
        wide = s.wall("web").width
        webs = [("seismic_panel_zone", col.name, s.wall("web").thickness)]
        webs += [("seismic_panel_zone", op.name, op.thickness) for op in joint.operations
                 if isinstance(op, Plate)
                 and abs(float(source.pieces[op.name].normal @ y)) > 0.99
                 and source.pieces[f"{col.name}.web"].holds(source.pieces[op.name].origin)
                 and abs(float((source.pieces[op.name].origin - source.pieces[f"{col.name}.web"]
                                .origin) @ y)) < s.wall("web").thickness + op.thickness
                 and any(source.pieces[e.to if e.piece == op.name else e.piece].body == col.name
                         for e in source.edges if op.name in (e.piece, e.to))]
        for key, name, t in webs:
            c = Calc(Method.LRFD, COMBO)
            least = c.step("t_{min}", "(d_z + w_z)/90", (deep + wide) / 90, Kind.THICKNESS, clause,
                           d_z=(deep, L), w_z=(wide, L))
            out.append(_named(c.result("", clause, least, t, Kind.THICKNESS), key, name))
    return out


# ------------------------------------------------------------------------- splices
def _smf_pjp(joint: FreeJoint, m: Member) -> bool:
    """§E3.6g.2: a tube whose splice may have partial penetration in an SMF."""
    pair = [m, _other(joint, m)]
    walls = [min(w.thickness for w in shape_of(x).walls) for x in pair]
    return shape_of(m).kind not in ("W", "I") and max(walls) >= 1.05 * min(walls) \
        and max(grade_of(x.grade).Fy for x in pair) <= 413.7


def _splice(source: Resolved, m: Member, r: Role) -> list[CheckResult]:
    out, joint = [], source.joint
    if r.system == "SMF_splice":
        clause, c = f"{A341} §E3.5c", Calc(Method.LRFD, COMBO)
        zone = c.step("L_{pz}", r"\text{zona protegida desde la cara de la columna}"
                      if r.protected else "1.5 d", r.protected or 1.5 * shape_of(m).depth, L,
                      clause)
        return [_named(c.result("", clause, zone, r.distance, L), "seismic_protected_zone",
                       m.name)]
    s = shape_of(m)
    ours = {p.name for p in source.pieces.values()
            if p.body == m.name and p.name.rpartition(".")[2] != "web"}
    welds = [o for o in joint.operations if isinstance(o, Weld) and any(
        e.group == o.name and {e.piece, e.to} & ours for e in source.edges)]
    bolted = any(isinstance(o, Bolts) for o in joint.operations)
    whole = bool(welds) and all(not o.size and not o.throat for o in welds)
    if r.splice_height > 0:
        clause, c = f"{A341} §D2.5a", Calc(Method.LRFD, COMBO)
        need = r.clear_height / 2 if 0 < r.clear_height < SHORT_COLUMN else LOCATION
        if whole and not bolted and s.kind not in ("W", "I"):  # not closer than its depth
            need = min(need, s.depth)
        need = c.step("h_{min}", r"\text{4 ft, o la mitad de la altura libre si es menor que 8 ft}",
                      need, L, clause)
        out.append(_named(c.result("", clause, need, r.splice_height, L), "seismic_location",
                          m.name))
    if r.system == "SMF_column" and not bolted:
        clause, c = f"{A341} §E3.6g", Calc(Method.LRFD, COMBO)
        t = min(source.pieces[n].thickness for n in ours)
        t = min(t, *(w.thickness for w in shape_of(_other(joint, m)).walls if w.part != "web"))
        part = 0.85 if _smf_pjp(joint, m) else 1.0
        need = c.step("E_{min}", f"{part:g} t", part * t, Kind.THICKNESS, clause,
                      t=(t, Kind.THICKNESS))
        have = min((t if not o.size and not o.throat else o.throat for o in welds), default=0.0)
        out.append(_named(c.result("", clause, need, have, Kind.THICKNESS), "seismic_groove",
                          m.name))
    return out


def pjp_checks(source: Resolved, who: Mapping[str, Role], quake: Quake | None,
               capacity_design: bool, checks: Iterable[CheckResult]) -> list[CheckResult]:
    """§D2.5b: the partial-penetration welds of a column splice, for twice their force in the
    combinations with the amplified earthquake."""
    columns = {n for n, r in who.items() if r.system in COLUMNS}
    if not columns or quake is None or capacity_design:
        return []
    joint, out = source.joint, []
    for n in columns:
        if who[n].system == "SMF_column" and _smf_pjp(joint, joint.member(n)):
            continue
        groups = {e.group for e in source.edges if e.groove and any(
            source.pieces[p].body == n for p in (e.piece, e.to))}
        for r in checks:
            _, key, *where = r.id.split(".", 2)
            if key == "weld" and where and where[0] in groups:
                clause, c = f"{A341} §D2.5b", Calc(Method.LRFD, r.combo)
                need = c.step("r_{req}", "2.0 r", PJP_FACTOR * r.demand, r.kind, clause,
                              r=(r.demand, r.kind))
                out.append(_named(c.result("", clause, need, r.capacity, r.kind), "seismic_pjp",
                                  where[0]))
    return out


# ------------------------------------------------------------------------- all together
def requirements(source: Resolved, who: Mapping[str, Role], combos: list) -> list[CheckResult]:
    """What AISC 341-22 asks for whatever the loads are, and the trace of the forces of the
    members that yield."""
    out: list[CheckResult] = []
    methods = {c.method for c in combos if c.expected}
    method = Method.ASD if methods == {Method.ASD} else Method.LRFD
    for name, r in who.items():
        m = source.joint.member(name)
        if r.system in BRACES:
            out += [_brace_trace(m, r, method), *_brace(source, m, r, method, who)]
        elif r.system in BEAMS:
            out.append(_beam_trace(source.joint, m, r))
        elif r.system != "collector":
            out += _splice(source, m, r)
    return out + _frame(source, who, combos)


def _brace_trace(m: Member, r: Role, method: Method) -> CheckResult:
    """Not a check: how the force of a brace is found."""
    cap, a = capacity(m, r), alpha_s(method)
    special = r.system == "SCBF"
    clause, c = f"{A341} {'F2.3' if special else 'F1.6a'}, A3.2", Calc(method, COMBO)
    T = c.step("T_{exp}", "R_y F_y A_g", cap.tension, F, clause, R_y=(cap.Ry, D),
               F_y=(cap.Fy, Kind.STRESS), A_g=(cap.area, Kind.AREA))
    if cap.length > 0:
        c.step("F_{ne}", r"\text{AISC 360-22 §E3 con } R_y F_y", cap.Fne, Kind.STRESS, clause,
               KL=(cap.length, L), r=(cap.r, L))
    c.step("C_{exp}", r"\min(R_y F_y A_g,\ F_{ne} A_g/0.877)" if special
           else r"\min(R_y F_y A_g,\ F_{ne} A_g)", cap.compression, F, clause)
    if special:
        c.step("C_{pb}", r"0.3 C_{exp}", POST_BUCKLING * cap.compression, F, clause)
    c.step(r"\alpha_s", r"1.0\ \text{LRFD},\ 1.5\ \text{ASD}", a, D, f"{A341} A3.2")
    return _named(c.result("", clause, cap.compression / a, T / a, F, applicable=False),
                  "seismic_force", m.name)


def _beam_trace(joint: FreeJoint, m: Member, r: Role) -> CheckResult:
    clause, c = f"{A358} §2.4.3, Ec. 2.4-1", Calc(Method.LRFD, COMBO)
    cpr, Z, Mpr = hinge_moment(joint, m, r)
    c.step("C_{pr}", r"\min((F_y + F_u)/(2 F_y),\ 1.2)" if not r.cpr else r"\text{dato}", cpr, D,
           clause)
    c.step("Z_e", r"\text{en la rótula}", Z, Kind.SECTION_MODULUS, clause)
    c.step("M_{pr}", "C_{pr} R_y F_y Z_e", Mpr, M, clause)
    c.step("V_{pr}", r"2 M_{pr}/L_h", 2 * Mpr / r.span, F, f"{A358} §2.4.4", L_h=(r.span, L))
    return _named(c.result("", clause, Mpr, Mpr, M, applicable=False), "seismic_force", m.name)


def drift_checks(joint: FreeJoint, who: Mapping[str, Role], curves: Iterable) -> list[CheckResult]:
    """§E3.6b and §E2.6b on the moment-rotation curve of each beam: at the drift angle that the
    test of the connection has to reach it still has 0.80 M_p. The elastic bending of the half
    span is added to the rotation of the curve; that of the column is not."""
    out = []
    for curve in curves:
        r = who.get(curve.member)
        if r is None or r.system not in BEAMS or curve.key.split("|")[1] != "My":
            continue
        m = joint.member(curve.member)
        s, (drift, article) = shape_of(m), DRIFTS[r.system]
        turn = r.span / 2 / (3 * E_STEEL * s.inertia("y"))
        points = [(x + F_ * turn, F_) for x, F_ in curve.points]
        clause = f"{A341} {article}; FEM"
        c = Calc(Method.LRFD, COMBO)
        Mp = grade_of(m.grade).Fy * plastic_of(m)
        top = max(x for x, _ in points)
        c.step(r"\theta", r"\text{deriva requerida}", drift, D, clause)
        if top < drift:
            got = c.step(r"\theta_{max}", r"\text{alcanzada en el modelo}", top, D, "FEM")
            out.append(_named(c.result("", clause, drift, max(got, 1e-9), D), "seismic_drift",
                              curve.member))
            continue
        xs, ys = zip(*points, strict=True)
        have = c.step(r"M_\theta", "FEM", float(np.interp(drift, xs, ys)), M, "FEM")
        need = c.step("0.80 M_p", "0.80 F_y Z", KEPT * Mp, M, clause)
        out.append(_named(c.result("", clause, need, have, M), "seismic_drift", curve.member))
    return out


def notes(source: Resolved, who: Mapping[str, Role]) -> list[str]:
    """What of the seismic design no check of the program covers, for this joint."""
    from openfemconex.i18n import tr

    out, systems = [], {r.system for r in who.values()}
    if not who:
        return out
    if systems & {*BRACES}:
        for n, r in who.items():
            if r.system != "SCBF":
                continue
            slot = any(isinstance(o, Slot) and o.member == n for o in source.joint.operations)
            if not slot:
                out.append(tr("{name}: el área neta efectiva de un arriostre de SCBF (AISC 341-22 "
                              "F2.5b(c)) solo tiene fórmula aquí en un tubo ranurado; en este la "
                              "revisa el modelo, con el arriostre en su resistencia esperada.",
                              name=n))
            if not gusset_of(source, n, r):
                out.append(tr("{name}: no se reconoce su cartela, así que ni su holgura ni sus "
                              "soldaduras tienen verificación sísmica: elíjala en la barra.",
                              name=n))
        if "SCBF" in systems:
            out.append(tr("La rotación de la unión viga-columna de un SCBF (AISC 341-22 F2.6b) y "
                          "el arriostramiento lateral de su viga (F2.4b) no se verifican aquí."))
    if systems & {*BEAMS}:
        out.append(tr("AISC 341-22 §E2.6c y §E3.6c piden que la conexión de un IMF o de un SMF "
                      "esté precalificada o ensayada: este modelo no lo reemplaza. Los límites de "
                      "medidas de AISC 358-22 se verifican en la conexión del catálogo."))
        out.append(tr("Las placas de continuidad (§E3.6f), el arriostramiento lateral de la viga y "
                      "la zona protegida se revisan aparte; el alma y las alas de la columna, con "
                      "la deformación plástica del modelo."))
    out.append(tr("Las uniones empernadas del sistema sísmico llevan pernos pretensados en "
                  "agujeros estándar y no reparten su fuerza con soldaduras (AISC 341-22 §D2.2). "
                  "La tenacidad y la inspección de las soldaduras críticas van según AISC 341-22 "
                  "§A3.4 y Capítulo J."))
    return out
