# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Free joint as a connection of the project: data, combinations and equilibrium.

The entry of the project keeps the members and the ordered operations as the user types them
(lengths with their unit, plates by an orientation and a rectangle or an outline, bolts by a grid
or by points); :func:`build` turns them into the :class:`~openfemconex.free_joint.FreeJoint` of
the core. Each load case has the six forces of every member in ``loads[member]``::

    {"type": "free_joint", "name": "NL-1",
     "members": [{"name": "columna", "section": "W12X65", "slope": 90, "supported": true, ...}],
     "operations": [{"op": "Plate", "name": "placa", ...}, {"op": "Weld", ...}],
     "cases": [{"name": "D", "type": "D", "loads": {"viga": {"Vz": "-50 kN"}}}],
     "combinations": {"methods": ["LRFD"]}}

The checks (:mod:`openfemconex.free_joint_checks`) use the forces of the CalculiX model, so a
combination without a solved model has none, and the joint has no verdict until all the
combinations with loads are solved.
"""

from __future__ import annotations

import copy
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import STEELS
from openconex.units import Kind, UnitSystem, parse

from openfemconex.free_joint import (
    Bolts,
    Cope,
    Cut,
    EndPlate,
    Forces,
    FreeJoint,
    FreeResult,
    JointError,
    Member,
    Plate,
    Weld,
    resolve,
)
from openfemconex.free_joint.mesh import SIZE, FreeMesh
from openfemconex.free_joint.model import COMPONENTS
from openfemconex.free_joint.pieces import Partial, partial, shape_of
from openfemconex.load_cases import factored, load_combinations
from openfemconex.verdict import CheckSet, passes

__all__ = ["CASE_KEYS", "KINDS", "METHODS", "OPERATION_NAMES", "PLANES", "TYPE", "Balance",
           "Combination", "ComboResult", "FemSide", "OperationError", "balance", "build",
           "combinations", "draft", "kind_of", "new_connection", "new_member", "new_operation",
           "piece_label", "piece_names", "rename", "solve_combination", "stiffeners", "summary"]

TYPE = "free_joint"
KINDS = {TYPE: "Nudo libre"}
METHODS = ("LRFD", "ASD")
CASE_KEYS = COMPONENTS
OPERATION_NAMES = {"Cut": "Corte", "Cope": "Recorte en el extremo", "Plate": "Placa",
                   "EndPlate": "Placa de extremo", "Bolts": "Pernos", "Weld": "Soldadura"}
NAMELESS = ("Cut", "Cope")
"""Operations known by the member that they change."""
PLANES = {"xz": "Plano x-z", "xy": "Plano x-y", "yz": "Plano y-z", "free": "Otra dirección"}
"""Orientation of a plate or of a group of bolts, in the axes of the joint or of a member:
directions of its ``u`` and ``v`` axes."""
PARTS = {"top": "ala +z", "web": "alma", "bottom": "ala −z"}
"""Pieces of a W shape."""
AXES = {"xz": ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), "xy": ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
        "yz": ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0))}
UNBALANCED = 0.02
"""Largest difference between what the members bring and what the supporting one takes, over the
sum of the forces, without a warning."""


class OperationError(ValueError):
    """An operation of the list whose data cannot be read."""

    def __init__(self, index: int, text: str) -> None:
        super().__init__(text)
        self.index = index


# ------------------------------------------------------------------------- new data
def new_member(name: str, **values: Any) -> dict[str, Any]:
    out = {"name": name, "section": "W12X26", "grade": "ASTM A992", "azimuth": 0.0, "slope": 0.0,
           "roll": 0.0, "offset_y": "", "offset_z": "", "length": "", "back_length": "",
           "supported": False, "continuous": False, "ends": "pinned",
           "carries": ["N", "Vy", "Vz"], "load_at": ""}
    return {**out, **values}


PLACED = {"member": "", "plane": "xz", "angle": 0.0, "u": "1, 0, 0", "v": "0, 0, 1",
          "x": "0 mm", "y": "0 mm", "z": "0 mm"}
OPERATION_DATA: dict[str, dict[str, Any]] = {
    "Cut": {"member": "", "mode": "piece", "to": "", "gap": "0 mm", "x": "0 mm", "y": "0 mm",
            "z": "0 mm", "normal": "1, 0, 0"},
    "Cope": {"member": "", "side": 1, "removes": "corner", "length": "75 mm", "depth": "40 mm"},
    "Plate": {"name": "", "thickness": "10 mm", "grade": "ASTM A572 Gr. 50",
              "shape": "rectangle", "width": "200 mm", "height": "200 mm",
              "points": [["0 mm", "0 mm"], ["200 mm", "0 mm"], ["0 mm", "200 mm"]],
              **PLACED, "cut_to": []},
    "EndPlate": {"name": "", "member": "", "to": "", "thickness": "16 mm",
                 "grade": "ASTM A572 Gr. 50", "width": "200 mm", "top": "200 mm",
                 "bottom": "200 mm"},
    "Bolts": {"name": "", "pieces": [], "diameter": "20 mm", "grade": "ASTM F3125 Gr. A325",
              "threads": "N", "hole": "", "layout": "grid", "columns": 1, "rows": 3,
              "gage": "75 mm", "pitch": "75 mm", "points": [["0 mm", "0 mm"]], **PLACED},
    "Weld": {"name": "", "piece": "", "to": "", "kind": "fillet", "size": "6 mm", "sides": 2,
             "edges": "", "electrode": "E70XX"},
}


def new_operation(op: str, name: str = "", **values: Any) -> dict[str, Any]:
    data = {"op": op, **copy.deepcopy(OPERATION_DATA[op]), **values}
    if "name" in OPERATION_DATA[op]:
        data["name"] = name
    return data


def new_connection(name: str = "NL-1", kind: str = TYPE) -> dict[str, Any]:
    """A W12X26 on the flange of a W12X65 with a plate and three bolts, to start from."""
    return {
        "type": TYPE, "name": name,
        "members": [
            new_member("columna", section="W12X65", slope=90.0, supported=True, continuous=True),
            new_member("viga", section="W12X26", carries=["N", "Vz"], load_at="230 mm")],
        "operations": [
            new_operation("Cut", member="viga", to="columna.top", gap="12 mm"),
            new_operation("Plate", "placa", member="viga", plane="xz", width="115 mm",
                          height="220 mm", x="211.4 mm", y="-7.9 mm", cut_to=["columna.top"]),
            new_operation("Bolts", "pernos", pieces=["placa", "viga.web"], member="viga",
                          x="230 mm", rows=3, pitch="75 mm"),
            new_operation("Weld", "filetes", piece="placa", to="columna.top", size="6 mm")],
        "cases": [
            {"name": "D", "type": "D", "loads": {"viga": {"Vz": "-25 kN"}}},
            {"name": "L", "type": "L", "loads": {"viga": {"Vz": "-40 kN"}}}],
        "combinations": {"methods": ["LRFD"]},
    }


def kind_of(data: Mapping[str, Any]) -> str:
    return TYPE


def summary(data: Mapping[str, Any]) -> str:
    return ", ".join(str(m.get("section") or "?") for m in data.get("members") or ())


# ------------------------------------------------------------------------- reading
class _Reader:
    """Values of one row of data; errors name the field."""

    def __init__(self, row: Mapping[str, Any], units: UnitSystem) -> None:
        self.row, self.units = row, units

    def length(self, key: str, label: str, default: float | None = None) -> float:
        text = str(self.row.get(key) if self.row.get(key) is not None else "").strip()
        if not text:
            if default is None:
                raise JointError(f"falta {label}")
            return default
        return self.quantity(text, label)

    def quantity(self, text: Any, label: str) -> float:
        try:
            return float(parse(str(text), Kind.LENGTH, self.units))
        except Exception as error:
            raise JointError(f"{label}: valor no válido «{text}»") from error

    def number(self, key: str, label: str) -> float:
        value = self.row.get(key)
        if value in (None, ""):
            return 0.0
        try:
            out = float(str(value).replace(",", "."))
        except ValueError as error:
            raise JointError(f"{label}: valor no válido «{value}»") from error
        if not math.isfinite(out):
            raise JointError(f"{label}: valor no válido «{value}»")
        return out

    def count(self, key: str, label: str) -> int:
        value = self.number(key, label)
        if value != int(value) or not 1 <= value <= 50:
            raise JointError(f"{label}: debe ser un número entero de 1 a 50")
        return int(value)

    def vector(self, key: str, label: str) -> tuple[float, float, float]:
        parts = str(self.row.get(key) or "").replace(";", ",").split(",")
        try:
            x, y, z = (float(p) for p in parts)
        except ValueError as error:
            raise JointError(f"{label}: escriba tres números separados por comas, "
                             "por ejemplo 1, 0, 0") from error
        return x, y, z

    def points(self, label: str) -> tuple[tuple[float, float], ...]:
        return tuple((self.quantity(u, label), self.quantity(v, label))
                     for u, v in self.row.get("points") or ())

    def place(self) -> dict[str, Any]:
        """Position of a plate or of a group of bolts."""
        plane = str(self.row.get("plane") or "xz")
        if plane == "free":
            u, v = self.vector("u", "eje u"), self.vector("v", "eje v")
        else:
            u, v = AXES.get(plane, AXES["xz"])
        angle = math.radians(self.number("angle", "giro"))
        if angle:
            a, b = np.array(u, dtype=float), np.array(v, dtype=float)
            size = np.linalg.norm(a)
            if size > 0:
                a = a / size
                b = b - (b @ a) * a
                b = b / max(float(np.linalg.norm(b)), 1e-12)
                a, b = (math.cos(angle) * a + math.sin(angle) * b,
                        math.cos(angle) * b - math.sin(angle) * a)
                u, v = tuple(map(float, a)), tuple(map(float, b))
        origin = tuple(self.length(k, f"posición {k}", 0.0) for k in "xyz")
        return {"origin": origin, "u": u, "v": v, "member": str(self.row.get("member") or "")}


def _member(row: Mapping[str, Any], units: UnitSystem) -> Member:
    r, name = _Reader(row, units), str(row.get("name") or "").strip()
    if not name:
        raise JointError("cada barra necesita un nombre")
    try:
        shape_of(str(row.get("section") or ""))
        grade = str(row.get("grade") or "ASTM A992")
        if grade not in STEELS:
            raise JointError(f"acero desconocido «{grade}»")
        carries = tuple(c for c in COMPONENTS if c in (row.get("carries") or ()))
        return Member(
            name, str(row["section"]), r.number("azimuth", "dirección en planta"),
            r.number("slope", "pendiente"), r.number("roll", "giro sobre su eje"),
            (r.length("offset_y", "excentricidad en y", 0.0),
             r.length("offset_z", "excentricidad en z", 0.0)),
            r.length("length", "largo", 0.0), bool(row.get("continuous")),
            r.length("back_length", "largo al otro lado", 0.0), bool(row.get("supported")),
            str(row.get("ends") or "pinned"), carries, grade)
    except JointError as error:
        raise JointError(f"barra «{name}»: {error}") from error


def _cut(row, r: _Reader) -> Cut:
    if row.get("mode") == "plane":
        point = tuple(r.length(k, f"posición {k}", 0.0) for k in "xyz")
        return Cut(str(row.get("member") or ""), point=point,  # type: ignore[arg-type]
                   normal=r.vector("normal", "dirección de lo que queda"))
    if not row.get("to"):
        raise JointError("elija la pieza que corta la barra")
    return Cut(str(row.get("member") or ""), str(row["to"]), r.length("gap", "la holgura", 0.0))


def _cope(row, r: _Reader) -> Cope:
    return Cope(str(row.get("member") or ""), int(row.get("side") or 0),
                r.length("length", "el largo"), r.length("depth", "la profundidad"),
                row.get("removes") != "web")


def _plate(row, r: _Reader) -> Plate:
    if row.get("shape") == "outline":
        outline = r.points("vértices")
        if len(outline) < 3:
            raise JointError("el contorno necesita tres vértices o más")
    else:
        w, h = r.length("width", "el ancho") / 2, r.length("height", "el alto") / 2
        outline = ((-w, -h), (w, -h), (w, h), (-w, h))
    return Plate(str(row["name"]), r.length("thickness", "el espesor"), outline,
                 cut_to=tuple(row.get("cut_to") or ()), grade=str(row.get("grade")), **r.place())


def _end_plate(row, r: _Reader) -> EndPlate:
    if not row.get("to"):
        raise JointError("elija la pieza donde apoya la placa")
    return EndPlate(str(row["name"]), str(row.get("member") or ""), str(row["to"]),
                    r.length("thickness", "el espesor"), r.length("width", "el ancho"),
                    r.length("top", "el borde superior"), -r.length("bottom", "el borde inferior"),
                    str(row.get("grade")))


def _bolts(row, r: _Reader) -> Bolts:
    if row.get("layout") == "points":
        points = r.points("posiciones")
    else:
        nu, nv = r.count("columns", "columnas"), r.count("rows", "filas")
        gage = r.length("gage", "la separación entre columnas") if nu > 1 else 0.0
        pitch = r.length("pitch", "la separación entre filas") if nv > 1 else 0.0
        points = tuple(((i - (nu - 1) / 2) * gage, (j - (nv - 1) / 2) * pitch)
                       for j in range(nv) for i in range(nu))
    if not points:
        raise JointError("el grupo no tiene pernos")
    diameter = r.length("diameter", "el diámetro")
    hole = r.length("hole", "el agujero", 0.0)
    if diameter <= 0 or 0 < hole < diameter:
        raise JointError("el agujero no puede ser menor que el perno")
    return Bolts(str(row["name"]), tuple(row.get("pieces") or ()), points, diameter, hole=hole,
                 grade=str(row.get("grade")), threads=str(row.get("threads") or "N"), **r.place())


def _weld(row, r: _Reader) -> Weld:
    if not row.get("piece") or not row.get("to"):
        raise JointError("elija las dos piezas que une")
    size = r.length("size", "el cateto") if row.get("kind") != "cjp" else 0.0
    if size <= 0 and row.get("kind") != "cjp":
        raise JointError("el cateto debe ser positivo")
    text = str(row.get("edges") or "").replace(";", ",")
    try:
        edges = tuple(int(e) - 1 for e in text.split(",") if e.strip())
    except ValueError as error:
        raise JointError("bordes: escriba sus números separados por comas") from error
    return Weld(str(row["name"]), str(row["piece"]), str(row["to"]), size,
                int(row.get("sides") or 2), edges, str(row.get("electrode") or "E70XX"))


_BUILDERS = {"Cut": _cut, "Cope": _cope, "Plate": _plate, "EndPlate": _end_plate, "Bolts": _bolts,
             "Weld": _weld}


def label(row: Mapping[str, Any]) -> str:
    """Name of an operation for a message: "Placa «p1»"."""
    kind = OPERATION_NAMES.get(str(row.get("op")), str(row.get("op")))
    name = row.get("name") or (row.get("member") if row.get("op") in NAMELESS else "")
    return f"{kind} «{name}»" if name else kind


def _operation(index: int, row: Mapping[str, Any], units: UnitSystem):
    maker = _BUILDERS.get(str(row.get("op")))
    if maker is None:
        raise OperationError(index, f"operación desconocida: «{row.get('op')}»")
    try:
        if row["op"] not in NAMELESS and not str(row.get("name") or "").strip():
            raise JointError("falta el nombre")
        if row["op"] in (*NAMELESS, "EndPlate") and not row.get("member"):
            raise JointError("elija la barra")
        return maker(row, _Reader(row, units))
    except JointError as error:
        raise OperationError(index, str(error)) from error


def _message(data: Mapping[str, Any], index: int, text: str) -> str:
    row = data["operations"][index]
    text = text.removeprefix(f"{row.get('name')}: ")  # label() already names it
    return f"operación {index + 1}, {label(row)}: {_readable(text)}"


def draft(data: Mapping[str, Any], units: UnitSystem) -> tuple[FreeJoint | None, Partial]:
    """The joint as far as its data go, to draw it while it is being described: the operations
    after the first one that cannot be done are left out."""
    try:
        joint = FreeJoint(str(data.get("name") or ""),
                          [_member(m, units) for m in data.get("members") or ()])
    except JointError as error:
        return None, Partial(error=str(error))
    failed, text = None, ""
    for k, row in enumerate(data.get("operations") or ()):
        try:
            joint.operations.append(_operation(k, row, units))
        except OperationError as error:
            failed, text = k, str(error)
            break
    out = partial(joint)
    if out.failed is None and not out.error:
        out.failed, out.error = failed, text
    if out.failed is not None:
        out.error = _message(data, out.failed, out.error)
    return joint, out


def build(data: Mapping[str, Any], units: UnitSystem) -> FreeJoint:
    """The joint, complete; an error names the operation that cannot be done."""
    joint, found = draft(data, units)
    if joint is None or found.error:
        raise JointError(found.error)
    try:
        resolve(joint)  # loose pieces
    except JointError as error:
        raise JointError(_readable(str(error))) from error
    return joint


def piece_label(name: str) -> str:
    """A piece as the user reads it: ``viga.web`` is "viga: alma". The flanges are told apart by
    the side of the z axis of the member where they are."""
    from openfemconex.i18n import tr

    member, dot, part = name.rpartition(".")
    return f"{member}: {tr(PARTS[part])}" if dot and part in PARTS else name


def _readable(text: str) -> str:
    """An error of the core with its pieces as the user reads them."""
    return re.sub(r"[^«»\s,][^«»,]*?\.(?:web|top|bottom)\b", lambda m: piece_label(m[0]), text)


def piece_names(data: Mapping[str, Any], upto: int | None = None) -> list[str]:
    """Pieces that an operation can name: those of the members and of the plates before it."""
    out = [f"{m.get('name')}.{part}" for m in data.get("members") or ()
           for part in ("top", "web", "bottom")]
    rows = (data.get("operations") or [])[:upto]
    return out + [str(o["name"]) for o in rows if o.get("op") in ("Plate", "EndPlate")
                  and o.get("name")]


def names(data: Mapping[str, Any]) -> set[str]:
    return {str(r.get("name")) for r in (*(data.get("members") or ()),
                                         *(data.get("operations") or ())) if r.get("name")}


def free(data: Mapping[str, Any], base: str) -> str:
    """A name that nothing uses yet: placa, placa 2, placa 3..."""
    taken, n, name = names(data), 1, base
    while name in taken:
        n += 1
        name = f"{base} {n}"
    return name


def rename(data: dict[str, Any], old: str, new: str) -> None:
    """Change the name of a member or of a plate in everything that refers to it."""
    def follow(text: Any) -> Any:
        if text == old:
            return new
        if isinstance(text, str) and text.startswith(old + "."):
            return new + text[len(old):]
        return text

    for row in data.get("operations") or ():
        for key in ("member", "to", "piece"):
            if key in row:
                row[key] = follow(row[key])
        for key in ("pieces", "cut_to"):
            if key in row:
                row[key] = [follow(v) for v in row[key]]
    for case in data.get("cases") or ():
        loads = case.get("loads")
        if isinstance(loads, dict) and old in loads:
            case["loads"] = {follow(k): v for k, v in loads.items()}


def stiffeners(data: Mapping[str, Any], member: str, units: UnitSystem) -> list[dict[str, Any]]:
    """Operations that add a pair of full-depth stiffeners to a member at the node: two plates
    across its web, welded to the web and to both flanges."""
    m = next(_member(r, units) for r in data["members"] if r.get("name") == member)
    s = shape_of(m.section)
    width, height = (s.bf - s.tw) / 2, s.d - 2 * s.tf
    taken, out = dict(data), []
    taken["operations"] = list(data.get("operations") or ())
    for sign in (1, -1):
        name = free(taken, "rigidizador")
        rows = [new_operation(
            "Plate", name, member=member, plane="yz", width=f"{width:.4f} mm",
            height=f"{height:.4f} mm", x="0 mm", y=f"{sign * (s.tw + width) / 2:.4f} mm")]
        rows += [new_operation("Weld", free(taken, f"filetes {name} {part}"), piece=name,
                               to=f"{member}.{part}") for part in ("web", "top", "bottom")]
        out += rows
        taken["operations"] = taken["operations"] + rows
    return out


# ------------------------------------------------------------------------- loads
@dataclass
class Combination:
    name: str
    method: Method
    forces: dict[str, Forces] = field(default_factory=dict)
    """By member; only the forces that it carries."""

    def any_load(self) -> bool:
        return any(getattr(f, k) for f in self.forces.values() for k in COMPONENTS)


def _case_forces(case: Mapping[str, Any], units: UnitSystem) -> dict[str, float]:
    out = {}
    for bar, row in (case.get("loads") or {}).items():
        for key in COMPONENTS:
            text = str(row.get(key) or "").strip()
            if text:
                kind = Kind.MOMENT if key.startswith("M") else Kind.FORCE
                try:
                    out[f"{bar}\n{key}"] = float(parse(text, kind, units))
                except Exception as error:
                    raise ValueError(f"caso {case.get('name')}, {bar}, {key}: "
                                     f"valor no válido «{text}»") from error
    return out


def combinations(data: Mapping[str, Any], units: UnitSystem) -> list[Combination]:
    cases = data.get("cases") or []
    combos = load_combinations(cases, data.get("combinations"), METHODS)
    values = {str(c["name"]).strip(): _case_forces(c, units) for c in cases}
    rows = {str(m.get("name")): m for m in data.get("members") or ()}
    at = {n: _Reader(m, units).length("load_at", "sección de las cargas", 0.0)
          for n, m in rows.items()}
    out = []
    for c in combos:
        total, forces = factored(c, values), {}
        for n, m in rows.items():
            used = COMPONENTS if m.get("supported") else m.get("carries") or ()
            own = {k: total.get(f"{n}\n{k}", 0.0) for k in COMPONENTS if k in used}
            if any(own.values()):
                forces[n] = Forces(n, position=at[n], **own)
        out.append(Combination(c.name, c.method, forces))
    return out


@dataclass
class Balance:
    """What the members bring to the node, in the axes of the joint."""

    force: np.ndarray
    moment: np.ndarray
    given: bool = False
    """The loads of the members that hold the joint were given too."""
    unbalanced: bool = False
    """What the holding members take does not match what the others bring."""


def balance(joint: FreeJoint, combo: Combination) -> Balance:
    """Resultant at the node of the forces of the members, and whether those given for the ones
    that hold the joint close it."""
    parts: dict[bool, list[np.ndarray]] = {True: [np.zeros(6)], False: [np.zeros(6)]}
    size = np.zeros(2)
    for name, f in combo.forces.items():
        m = joint.member(name)
        axes = m.axes()
        arm = np.array([f.position, *m.offset]) @ axes
        F = np.array([f.N, f.Vy, f.Vz]) @ axes
        M = np.array([f.Mx, f.My, f.Mz]) @ axes + np.cross(arm, F)
        parts[m.supported].append(np.concatenate([F, M]))
        size += np.linalg.norm(F), np.linalg.norm(M)
    loads, support = sum(parts[False]), sum(parts[True])
    given = len(parts[True]) > 1
    rest = loads + support
    # a moment smaller than the forces a millimetre away is only rounding
    off = (np.linalg.norm(rest[:3]) > UNBALANCED * size[0]
           or np.linalg.norm(rest[3:]) > UNBALANCED * size[1] + size[0])
    loads = np.round(loads, 3) + 0.0  # no 1e-15 kN from the turned axes
    return Balance(loads[:3], loads[3:], given, given and bool(off))


# ------------------------------------------------------------------------- CalculiX
@dataclass
class FemSide:
    """FEM of one combination (the name keeps the shape of the other connections)."""

    side: str
    combo: str
    results: FreeResult
    model: FreeMesh
    checks: list[CheckResult] = field(default_factory=list)
    vtu: Path | None = None


@dataclass
class ComboResult(CheckSet):
    combo: Combination
    fem: list[FemSide] = field(default_factory=list)
    checks: list[CheckResult] = field(default_factory=list)
    """Empty: every check takes its forces from the model."""


@dataclass
class JointResults:
    """Everything that decides a joint and its curves."""

    combos: list[ComboResult]
    detailing: list[CheckResult] = field(default_factory=list)
    """Layout of bolts and welds; it does not depend on the loads."""
    curves: list = field(default_factory=list)
    """Of :mod:`openfemconex.free_joint_curves`."""

    def all_checks(self) -> list[CheckResult]:
        return self.detailing + [c for r in self.combos for c in r.all_checks]

    @property
    def missing(self) -> list[str]:
        """Combinations with loads that CalculiX has not solved: nothing checks them."""
        return [r.combo.name for r in self.combos if r.combo.any_load() and not r.fem]

    @property
    def ok(self) -> bool:
        """No check fails and no combination is left without checks."""
        return passes(self.all_checks()) and not self.missing \
            and any(r.fem for r in self.combos)


FAST = 1.6
"""Element size of the fast mesh over the normal one."""


def mesh_size(settings, fast: bool) -> float:
    """Element size: that of the analysis options or the one of the program [mm]."""
    return getattr(settings, "size_fine", None) or (FAST * SIZE if fast else SIZE)


def solve_combination(joint: FreeJoint, combo: Combination, workdir: str | Path, *, ed=None,
                      ccx: str | None = None, threads: int | None = None, reuse: bool = True,
                      cancel=None, fast: bool = False, settings=None, progress=None,
                      strain_limit: float = 0.05, started=None) -> list[FemSide]:
    """Solve one combination with CalculiX and check it. ``ed`` is not used: the checks are
    those of AISC 360-22."""
    from openfemconex import free_joint_checks
    from openfemconex.ar_fem import solve_deck
    from openfemconex.free_joint.fem import read_result, write_inp, write_vtu
    from openfemconex.free_joint.mesh import build as mesh
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    loads = [f for f in combo.forces.values() if not joint.member(f.member).supported]
    if not any(getattr(f, k) for f in loads for k in COMPONENTS):
        return []
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = mesh(resolve(joint), mesh_size(settings, fast))
    inp = workdir / f"{file_stem(combo.name)}.inp"
    if started is not None:
        started(combo.name, inp.with_suffix(".sta"))
    run = solve_deck(inp, lambda path: write_inp(path, m, loads, method=combo.method), ccx=ccx,
                     threads=threads, reuse=reuse, cancel=cancel, stage=stage)
    if run.step == 0:
        raise RuntimeError(f"CalculiX no convergió en el primer incremento; vea {run.log}")
    stage("Leyendo los resultados")
    res = read_result(run.base, m, run, combo.method)
    inp.with_suffix(".json").write_text("{}")  # marks the deck as solved
    vtu = write_vtu(inp.with_suffix(".vtu"), m, inp.with_suffix(".frd"))
    return [FemSide("nudo", combo.name, res, m, free_joint_checks.fem_checks(
        m, res, combo.method, combo.name, strain_limit), vtu)]


def weld_peak(w) -> float:
    """Largest force per length [N/mm] of a weld, averaged over a tenth of it."""
    from openfemconex.free_joint_checks import weld_windows

    return max((float(np.linalg.norm(q)) for q, _, _ in weld_windows(w)), default=0.0)


def result_rows(side: FemSide) -> list[tuple[str, str, float, Kind | None]]:
    """(piece, result, value, kind of quantity) of a solved combination."""
    r = side.results
    out: list[tuple[str, str, float, Kind | None]] = []
    for group, bolts in r.bolts.items():
        for k, (V, T) in enumerate(bolts, start=1):
            out.append((f"{group} {k}", "Corte en el perno", V, Kind.FORCE))
            out.append((f"{group} {k}", "Tracción en el perno", T, Kind.FORCE))
    welds: dict[str, float] = {}
    for w in r.welds:
        welds[w.group] = max(welds.get(w.group, 0.0), weld_peak(w))
    out += [(g, "Fuerza máxima en un filete", q, Kind.FORCE_PER_LENGTH) for g, q in welds.items()]
    out += [(piece_label(name), "Deformación plástica", e, None) for name, e in r.strain.items()]
    return out
