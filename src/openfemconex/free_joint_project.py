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
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import numpy as np
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import STEELS
from openconex.units import Kind, UnitSystem, parse

from openfemconex import free_joint_seismic as seismic
from openfemconex.free_joint import (
    Anchors,
    Bolts,
    Concrete,
    Cope,
    Cross,
    Cut,
    EndPlate,
    Forces,
    FreeJoint,
    FreeResult,
    JointError,
    Lug,
    Member,
    Plate,
    Reduce,
    Shape,
    Slot,
    Taper,
    Weld,
    resolve,
)
from openfemconex.free_joint.mesh import SIZE, FreeMesh
from openfemconex.free_joint.model import COMPONENTS
from openfemconex.free_joint.pieces import Partial, centroid, partial, shape_of
from openfemconex.free_joint.shapes import GRADES, family_of, profile_of
from openfemconex.free_joint_seismic import Quake
from openfemconex.load_cases import factored, load_combinations
from openfemconex.verdict import CheckSet, passes

__all__ = ["CASE_KEYS", "KINDS", "METHODS", "OPERATION_NAMES", "PLANES", "TYPE", "WAYS",
           "Balance", "Combination", "ComboResult", "FemSide", "OperationError", "balance",
           "body_names", "build", "combinations", "concrete_names", "draft", "kind_of",
           "new_connection", "new_member", "new_operation", "piece_label", "piece_names",
           "rename", "solve_combination", "stiffeners", "summary", "walls"]

TYPE = "free_joint"
KINDS = {TYPE: "Nudo libre"}
METHODS = ("LRFD", "ASD")
CASE_KEYS = COMPONENTS
OPERATION_NAMES = {"Cut": "Corte", "Cope": "Recorte en el extremo",
                   "Reduce": "Sección reducida (RBS)", "Taper": "Altura variable",
                   "Slot": "Ranura en un tubo", "Cross": "Cruce de tubo y placa",
                   "Plate": "Placa",
                   "EndPlate": "Placa de extremo", "Shape": "Trozo de perfil",
                   "Bolts": "Pernos", "Weld": "Soldadura", "Concrete": "Concreto",
                   "Anchors": "Anclas en el concreto", "Lug": "Llave de cortante"}
NAMELESS = ("Cut", "Cope", "Reduce", "Taper", "Slot", "Cross")
"""Operations known by the member that they change."""
PLANES = {"xz": "Plano x-z", "xy": "Plano x-y", "yz": "Plano y-z", "free": "Otra dirección"}
"""Orientation of a plate or of a group of bolts, in the axes of the joint or of a member:
directions of its ``u`` and ``v`` axes."""
PARTS = {"top": "ala +z", "web": "alma", "bottom": "ala −z", "flange": "ala", "stem": "alma",
         "face_zp": "cara +z", "face_zn": "cara −z", "face_yp": "cara +y", "face_yn": "cara −y",
         "leg_z": "ala en z", "leg_y": "ala en y",
         "leg_z1": "ala en z, lado +y", "leg_y1": "ala en y, lado +y",
         "leg_z2": "ala en z, lado −y", "leg_y2": "ala en y, lado −y"}
"""Walls of the shapes: W and channels, tees, HSS, angles and double angles. Those of a round
tube are ``face_`` and their angle, and the stretches of a flange that turns ``top_2``…"""
NUMBERED = {"face": "cara a {n}°", "top": "ala +z, tramo {n}", "bottom": "ala −z, tramo {n}"}
WAYS = {"+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0), "+y": (0.0, 1.0, 0.0),
        "-y": (0.0, -1.0, 0.0), "+z": (0.0, 0.0, 1.0), "-z": (0.0, 0.0, -1.0)}
"""Directions of the length and of the z axis of a fitting."""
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
           "roll": 0.0, "reference": "centroid", "gap": "", "offset_y": "", "offset_z": "",
           "length": "", "back_length": "",
           "supported": False, "continuous": False, "ends": "pinned",
           "carries": ["N", "Vy", "Vz"], "load_at": "", "seismic": ""}
    return {**out, **values}


PLACED = {"member": "", "plane": "xz", "angle": 0.0, "u": "1, 0, 0", "v": "0, 0, 1",
          "x": "0 mm", "y": "0 mm", "z": "0 mm"}
OPERATION_DATA: dict[str, dict[str, Any]] = {
    "Cut": {"member": "", "mode": "piece", "to": "", "gap": "0 mm", "web": "", "x": "0 mm",
            "y": "0 mm", "z": "0 mm", "normal": "1, 0, 0"},
    "Cope": {"member": "", "side": 1, "removes": "corner", "length": "75 mm", "depth": "40 mm"},
    "Reduce": {"member": "", "start": "150 mm", "length": "350 mm", "depth": "35 mm"},
    "Taper": {"member": "", "flange": "bottom", "side": "front", "start": "200 mm",
              "angle": 10.0, "length": ""},
    "Slot": {"member": "", "to": "", "length": "150 mm"},
    "Cross": {"member": "", "to": "", "whole": "member"},
    "Shape": {"name": "", "section": "L4X3X3/8", "grade": GRADES["L"], "gap": "",
              "length": "220 mm", "member": "", "along": "+z", "up": "+x", "angle": 0.0,
              "u": "0, 0, 1", "v": "1, 0, 0", "x": "0 mm", "y": "0 mm", "z": "0 mm",
              "cut_to": []},
    "Plate": {"name": "", "thickness": "10 mm", "grade": "ASTM A572 Gr. 50",
              "shape": "rectangle", "width": "200 mm", "height": "200 mm",
              "points": [["0 mm", "0 mm"], ["200 mm", "0 mm"], ["0 mm", "200 mm"]],
              **PLACED, "cut_to": []},
    "EndPlate": {"name": "", "member": "", "to": "", "thickness": "16 mm",
                 "grade": "ASTM A572 Gr. 50", "width": "200 mm", "top": "200 mm",
                 "bottom": "200 mm"},
    "Bolts": {"name": "", "pieces": [], "type": "through", "diameter": "20 mm",
              "grade": "ASTM F3125 Gr. A325", "threads": "N", "shear": "", "tension": "",
              "phi": 0.75, "hole": "", "layout": "grid", "columns": 1, "rows": 3,
              "gage": "75 mm", "pitch": "75 mm", "points": [["0 mm", "0 mm"]], **PLACED},
    "Weld": {"name": "", "piece": "", "to": "", "kind": "fillet", "size": "6 mm", "sides": 2,
             "edges": "", "electrode": "E70XX", "start": "", "length": "",
             "bearing": False, "throat": "", "process": "SMAW"},
    "Concrete": {"name": "", "plate": "", "side": -1, "far": "", "fc": "28 MPa",
                 "thickness": "500 mm", "edge_u0": "", "edge_u1": "", "edge_v0": "",
                 "edge_v1": "", "held": "back", "grout": "", "friction": 0.0, "embedded": False,
                 "cracked": True, "supplementary": False, "lightweight": 1.0, "area_ratio": "",
                 "seismic": ""},
    "Anchors": {"name": "", "concrete": "", "kind": "rod", "diameter": "24 mm",
                "grade": "ASTM F1554 Gr. 36", "Fy": "351.6 MPa", "Fu": "448.2 MPa",
                "hef": "400 mm", "shear": False, "layout": "grid", "columns": 2, "rows": 2,
                "gage": "200 mm", "pitch": "200 mm", "u": "0 mm", "v": "0 mm",
                "points": [["0 mm", "0 mm"]], "hole": "", "washer": "", "head": ""},
    "Lug": {"name": "", "concrete": "", "width": "200 mm", "embedment": "75 mm",
            "thickness": "32 mm", "direction": "u", "u": "0 mm", "v": "0 mm", "weld": "8 mm",
            "grade": "ASTM A572 Gr. 50", "electrode": "E70XX"},
}
EDGES = ("edge_u0", "edge_u1", "edge_v0", "edge_v1")
"""From the centre of the plate to the edges of the concrete, towards −u, +u, −v and +v."""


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

    def length(self, key: str, label: str, default: float | None = None,
               kind: Kind = Kind.LENGTH) -> float:
        text = str(self.row.get(key) if self.row.get(key) is not None else "").strip()
        if not text:
            if default is None:
                raise JointError(f"falta {label}")
            return default
        return self.quantity(text, label, kind)

    def quantity(self, text: Any, label: str, kind: Kind = Kind.LENGTH) -> float:
        try:
            return float(parse(str(text), kind, self.units))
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
        if "along" in self.row and self.row["along"] != "free":
            u, v = (WAYS.get(str(self.row.get(k)), WAYS["+x"]) for k in ("along", "up"))
            if abs(np.dot(u, v)) > 0.5:
                raise JointError("el eje z del trozo no puede ir a lo largo de él")
        elif plane == "free" or "along" in self.row:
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
        gap = r.length("gap", "separación entre los ángulos", 0.0)
        profile_of(str(row.get("section") or ""), gap)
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
            str(row.get("ends") or "pinned"), carries, grade,
            str(row.get("reference") or "centroid"), gap)
    except JointError as error:
        raise JointError(f"barra «{name}»: {error}") from error


def _cut(row, r: _Reader) -> Cut:
    if row.get("mode") == "plane":
        point = tuple(r.length(k, f"posición {k}", 0.0) for k in "xyz")
        return Cut(str(row.get("member") or ""), point=point,  # type: ignore[arg-type]
                   normal=r.vector("normal", "dirección de lo que queda"))
    if not row.get("to"):
        raise JointError("elija la pieza que corta la barra")
    return Cut(str(row.get("member") or ""), str(row["to"]), r.length("gap", "la holgura", 0.0),
               web=r.length("web", "la holgura adicional del alma", 0.0))


def _cope(row, r: _Reader) -> Cope:
    return Cope(str(row.get("member") or ""), int(row.get("side") or 0),
                r.length("length", "el largo"), r.length("depth", "la profundidad"),
                row.get("removes") != "web")


def _reduce(row, r: _Reader) -> Reduce:
    return Reduce(str(row.get("member") or ""), r.length("start", "la distancia a"),
                  r.length("length", "el largo b"), r.length("depth", "la profundidad c"))


def _taper(row, r: _Reader) -> Taper:
    return Taper(str(row.get("member") or ""), str(row.get("flange") or "bottom"),
                 r.length("start", "dónde empieza"), r.number("angle", "ángulo"),
                 r.length("length", "el largo", 0.0), row.get("side") == "back")


def _slot(row, r: _Reader) -> Slot:
    if not row.get("to"):
        raise JointError("elija la placa que entra en el tubo")
    return Slot(str(row.get("member") or ""), str(row["to"]), r.length("length", "el largo"))


def _cross(row, r: _Reader) -> Cross:
    if not row.get("to"):
        raise JointError("elija la placa que cruza el tubo")
    return Cross(str(row.get("member") or ""), str(row["to"]), str(row.get("whole") or "member"))


def _shape(row, r: _Reader) -> Shape:
    place = r.place()
    angle = math.radians(r.number("angle", "giro"))
    if angle:  # about its length: place() turns the axes in their own plane
        base = _Reader({**r.row, "angle": 0.0}, r.units).place()
        u, v = (np.array(base[k]) / np.linalg.norm(base[k]) for k in "uv")
        v = math.cos(angle) * v + math.sin(angle) * np.cross(u, v)
        place = {**base, "v": tuple(map(float, v))}
    return Shape(str(row["name"]), str(row.get("section") or ""), r.length("length", "el largo"),
                 cut_to=tuple(row.get("cut_to") or ()),
                 gap=r.length("gap", "separación entre los ángulos", 0.0),
                 grade=str(row.get("grade")), **place)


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


def _positions(row, r: _Reader) -> tuple[tuple[float, float], ...]:
    """The points of a group, given one by one or by a grid."""
    if row.get("layout") == "points":
        return r.points("posiciones")
    nu, nv = r.count("columns", "columnas"), r.count("rows", "filas")
    gage = r.length("gage", "la separación entre columnas") if nu > 1 else 0.0
    pitch = r.length("pitch", "la separación entre filas") if nv > 1 else 0.0
    return tuple(((i - (nu - 1) / 2) * gage, (j - (nv - 1) / 2) * pitch)
                 for j in range(nv) for i in range(nu))


def _bolts(row, r: _Reader) -> Bolts:
    points = _positions(row, r)
    if not points:
        raise JointError("el grupo no tiene pernos")
    diameter = r.length("diameter", "el diámetro")
    hole = r.length("hole", "el agujero", 0.0)
    if diameter <= 0 or 0 < hole < diameter:
        raise JointError("el agujero no puede ser menor que el perno")
    maker: dict[str, float] = {}
    if row.get("type") == "blind":
        maker = {"shear": r.length("shear", "la resistencia a corte del perno ciego",
                                   kind=Kind.FORCE),
                 "tension": r.length("tension", "resistencia a tracción", 0.0, Kind.FORCE),
                 "phi": r.number("phi", "φ") or 0.75}
        if maker["shear"] <= 0 or maker["tension"] < 0 or not 0 < maker["phi"] <= 1:
            raise JointError("la resistencia de un perno ciego debe ser positiva y su φ, de 0 a 1")
        if hole <= 0:
            raise JointError("falta el agujero del perno ciego, que da su fabricante")
    return Bolts(str(row["name"]), tuple(row.get("pieces") or ()), points, diameter, hole=hole,
                 grade=str(row.get("grade")), threads=str(row.get("threads") or "N"), **maker,
                 **r.place())


GROOVES = ("cjp", "pjp", "flare")
"""Kinds of weld without a leg."""
PROCESSES = ("SMAW", "FCAW-G", "FCAW-S", "GMAW", "SAW")
"""Of a flare-bevel groove weld (AISC 360-22 Table J2.2)."""


def _weld(row, r: _Reader) -> Weld:
    if not row.get("piece") or not row.get("to"):
        raise JointError("elija las dos piezas que une")
    kind = row.get("kind")
    size = r.length("size", "el cateto") if kind not in GROOVES else 0.0
    if size <= 0 and kind not in GROOVES:
        raise JointError("el cateto debe ser positivo")
    throat = r.length("throat", "la garganta efectiva") if kind == "pjp" else 0.0
    if throat <= 0 and kind == "pjp":
        raise JointError("la garganta efectiva debe ser positiva")
    text = str(row.get("edges") or "").replace(";", ",")
    try:
        edges = tuple(int(e) - 1 for e in text.split(",") if e.strip())
    except ValueError as error:
        raise JointError("bordes: escriba sus números separados por comas") from error
    return Weld(str(row["name"]), str(row["piece"]), str(row["to"]), size,
                int(row.get("sides") or 2), edges, str(row.get("electrode") or "E70XX"),
                r.length("start", "sin soldar al principio", 0.0),
                r.length("length", "largo soldado", 0.0), bool(row.get("bearing")),
                throat, str(row.get("process") or "SMAW") if kind == "flare" else "")


def _concrete(row, r: _Reader) -> Concrete:
    if not row.get("plate"):
        raise JointError("elija la placa que apoya en el concreto")
    ratio = r.number("area_ratio", "A2/A1")
    if ratio and ratio < 1:
        raise JointError("A2/A1 no es menor que 1")
    light = r.number("lightweight", "λ") or 1.0
    if not 0.75 <= light <= 1:
        raise JointError("λ va de 0.75 a 1")
    e = [r.length(k, "distancia al borde", 0.0) for k in EDGES]
    return Concrete(
        str(row["name"]), str(row["plate"]), side=1 if int(row.get("side") or -1) > 0 else -1,
        fc=r.length("fc", "f'c", kind=Kind.STRESS),
        thickness=r.length("thickness", "el espesor del concreto"),
        edges=(e[0], e[1], e[2], e[3]), held=str(row.get("held") or "back"),
        grout=r.length("grout", "mortero", 0.0), friction=r.number("friction", "μ"),
        embedded=bool(row.get("embedded")), far=str(row.get("far") or ""),
        cracked=bool(row.get("cracked", True)), supplementary=bool(row.get("supplementary")),
        lightweight=light, area_ratio=ratio, seismic=str(row.get("seismic") or ""))


def _anchors(row, r: _Reader) -> Anchors:
    if not row.get("concrete"):
        raise JointError("elija el concreto donde van las anclas")
    du, dv = (r.length(k, "centro del grupo", 0.0) for k in "uv")
    points = _positions(row, r)
    if row.get("layout") != "points":
        points = tuple((u + du, v + dv) for u, v in points)
    kind = str(row.get("kind") or "rod")
    stud = kind == "stud"
    return Anchors(
        str(row["name"]), str(row["concrete"]), points, r.length("diameter", "el diámetro"),
        kind=kind, hef=0.0 if kind == "through" else r.length("hef", "la profundidad"),
        grade=str(row.get("grade") or "ASTM F1554 Gr. 36"),
        Fy=r.length("Fy", "F_y", kind=Kind.STRESS) if stud else 0.0,
        Fu=r.length("Fu", "F_u", kind=Kind.STRESS) if stud else 0.0,
        shear=bool(row.get("shear")), hole=0.0 if stud else r.length("hole", "agujero", 0.0),
        washer=0.0 if stud else r.length("washer", "arandela", 0.0),
        head=r.length("head", "área de la cabeza", 0.0, Kind.AREA))


def _lug(row, r: _Reader) -> Lug:
    if not row.get("concrete"):
        raise JointError("elija el concreto donde va la llave")
    return Lug(str(row["name"]), str(row["concrete"]), r.length("width", "el ancho"),
               r.length("embedment", "la profundidad"), r.length("thickness", "el espesor"),
               str(row.get("direction") or "u"),
               (r.length("u", "posición u", 0.0), r.length("v", "posición v", 0.0)),
               r.length("weld", "filetes", 0.0), str(row.get("grade") or "ASTM A572 Gr. 50"),
               str(row.get("electrode") or "E70XX"))


_BUILDERS = {"Cut": _cut, "Cope": _cope, "Reduce": _reduce, "Taper": _taper, "Slot": _slot,
             "Cross": _cross, "Plate": _plate, "EndPlate": _end_plate, "Shape": _shape,
             "Bolts": _bolts, "Weld": _weld, "Concrete": _concrete, "Anchors": _anchors,
             "Lug": _lug}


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
    """A piece as the user reads it: ``viga.web`` is "viga: alma". The walls are told apart by
    the axes of the member."""
    from openfemconex.i18n import tr

    member, dot, part = name.rpartition(".")
    whole, _, stretch = part.rpartition("_")
    if dot and stretch.isdigit() and whole.startswith("face_"):  # a tube that a plate cuts
        return tr("{piece}, tramo {n}", piece=piece_label(f"{member}.{whole}"), n=stretch)
    kind, _, number = part.partition("_")
    if dot and kind in NUMBERED and number.isdigit():
        return f"{member}: {tr(NUMBERED[kind], n=number)}"
    return f"{member}: {tr(PARTS[part])}" if dot and part in PARTS else name


def _readable(text: str) -> str:
    """An error of the core with its pieces as the user reads them."""
    return re.sub(rf"[^«»\s,][^«»,]*?\.(?:{'|'.join(PARTS)}"
                  r"|(?:face|top|bottom)_\d+)(?:_\d+)?(?!\w)", lambda m: piece_label(m[0]), text)


def piece_names(data: Mapping[str, Any], upto: int | None = None) -> list[str]:
    """Pieces that an operation can name: those of the members and of the plates before it."""
    out = [n for m in data.get("members") or () for n in walls(m)]
    for o in (data.get("operations") or [])[:upto]:
        if o.get("op") == "Shape" and o.get("name"):
            out += walls(o)
        elif o.get("op") in ("Plate", "EndPlate") and o.get("name"):
            out.append(str(o["name"]))
        elif o.get("op") == "Taper" and o.get("member"):  # two stretches more
            stem = f"{o['member']}.{o.get('flange') or 'bottom'}_"
            n = sum(p.startswith(stem) for p in out)
            out += [f"{stem}{n + 2}", f"{stem}{n + 3}"]
        elif o.get("op") == "Cross" and o.get("whole") == "plate":  # one stretch more of the tube
            own = [n for m in data.get("members") or () if m.get("name") == o.get("member")
                   for n in walls(m)]
            count = sum(q.startswith(f"{own[0]}_") for q in out) if own else 0
            out += [f"{n}_{count + 2}" for n in own]
    return out


def concrete_names(data: Mapping[str, Any], upto: int | None = None) -> list[str]:
    """The blocks of concrete before an operation."""
    return [str(o["name"]) for o in (data.get("operations") or [])[:upto]
            if o.get("op") == "Concrete" and o.get("name")]


def body_names(data: Mapping[str, Any], upto: int | None = None) -> list[str]:
    """Members and fittings before an operation: a weld can take all their walls at once."""
    rows = [*(data.get("members") or ()),
            *(o for o in (data.get("operations") or [])[:upto] if o.get("op") == "Shape")]
    return [str(r["name"]) for r in rows if r.get("name")]


def goes_on(row: Mapping[str, Any]) -> bool:
    """Whether the axial force given to a member goes past the node (``Member.carried_through``)."""
    return bool(row.get("supported") and row.get("continuous")
                and (row.get("ends") or "pinned") == "pinned")


def walls(row: Mapping[str, Any]) -> list[str]:
    """Pieces of a member or of a fitting."""
    section = str(row.get("section") or "")
    parts = ("web", "top", "bottom")
    if family_of(section):
        parts = tuple(w.part for w in profile_of(section).walls)
    order = {p: i for i, p in enumerate(PARTS)}
    return [f"{row.get('name')}.{p}" for p in sorted(parts, key=lambda p: order.get(p, 0))]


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
        for key in ("member", "to", "piece", "plate", "far", "concrete"):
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
    s = shape_of(m)
    if s.kind not in ("W", "I"):
        raise JointError("los rigidizadores son para perfiles W")
    web, height = s.wall("web").thickness, s.wall("web").width
    width = (min(s.wall(k).width for k in ("top", "bottom")) - web) / 2
    taken, out = dict(data), []
    taken["operations"] = list(data.get("operations") or ())
    for sign in (1, -1):
        name = free(taken, "rigidizador")
        rows = [new_operation(
            "Plate", name, member=member, plane="yz", width=f"{width:.4f} mm",
            height=f"{height:.4f} mm", x="0 mm", y=f"{sign * (web + width) / 2:.4f} mm",
            z=f"{s.wall('web').z + 0.0:.4f} mm")]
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
    source: str = ""
    """Article of the code that a capacity-design combination comes from."""
    quake: Quake | None = None
    """The earthquake in it."""
    expected: tuple[str, ...] = ()
    """Members that yield by design, with their expected strength (AISC 341-22 A3.2)."""
    prequalified: bool = False
    """With the resistance factors of AISC 358-22 §2.4.1."""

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
    quakes = {str(c["name"]).strip() for c in cases if c.get("type") == "E"}

    def forces(c, which: str = "") -> dict[str, Forces]:
        """Of the whole combination, or of its ``quake`` or its ``gravity`` part."""
        some = {k: f for k, f in c.factors.items()
                if not which or (k in quakes) == (which == "quake")}
        total, found = factored(c.model_copy(update={"factors": some}), values), {}
        for n, m in rows.items():
            used = COMPONENTS if m.get("supported") else m.get("carries") or ()
            own = {k: total.get(f"{n}\n{k}", 0.0) for k in COMPONENTS if k in used}
            if any(own.values()):
                found[n] = Forces(n, position=at[n], **own)
        return found

    out = [Combination(c.name, c.method, forces(c)) for c in combos]
    if not any(c.seismic for c in combos) and not any(m.get("seismic") for m in rows.values()):
        return out
    joint = FreeJoint("", [_member(m, units) for m in data.get("members") or ()],
                      _operations(data, units))
    who = seismic.roles(data, units)
    if any(isinstance(o, Concrete) and o.seismic for o in joint.operations) and not any(
            c.seismic and c.overstrength for c in combos) and not any(
            r.system in ("SCBF", *seismic.BEAMS) for r in who.values()):
        raise JointError("el diseño sísmico de las anclas (ACI 318-19 §17.10) necesita "
                         "combinaciones con sobrerresistencia: agregue un caso de tipo E, S_DS y "
                         "Ω0")
    return seismic.combinations(joint, who, combos, out, forces)


def _operations(data: Mapping[str, Any], units: UnitSystem) -> list:
    """The operations that can be read: what fails in the others is said by :func:`draft`."""
    out = []
    for k, row in enumerate(data.get("operations") or ()):
        try:
            out.append(_operation(k, row, units))
        except OperationError:
            continue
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
    that hold the joint close it. The axial force that goes along one of these past the node
    (``Member.carried_through``) loads the model and is not a reaction."""
    parts: dict[bool, list[np.ndarray]] = {True: [np.zeros(6)], False: [np.zeros(6)]}
    size, through = np.zeros(2), []
    for name, f in combo.forces.items():
        m = joint.member(name)
        if m.carried_through:
            through.append(m.axes()[0])
            f = replace(f, N=0.0)
            if not any(getattr(f, k) for k in COMPONENTS):
                continue
        axes = m.axes()
        arm = np.array([f.position, *centroid(m)]) @ axes
        F = np.array([f.N, f.Vy, f.Vz]) @ axes
        M = np.array([f.Mx, f.My, f.Mz]) @ axes + np.cross(arm, F)
        parts[m.supported].append(np.concatenate([F, M]))
        size += np.linalg.norm(F), np.linalg.norm(M)
    loads, support = sum(parts[False]), sum(parts[True])
    given = len(parts[True]) > 1
    rest = loads + support
    for x in through:  # what it takes along its axis is not known from here
        rest[:3] -= (rest[:3] @ x) * x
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
    seismic: list[CheckResult] = field(default_factory=list)
    """Requirements of AISC 341-22 (:mod:`openfemconex.free_joint_seismic`)."""
    curves: list = field(default_factory=list)
    """Of :mod:`openfemconex.free_joint_curves`."""

    def all_checks(self) -> list[CheckResult]:
        return self.detailing + self.seismic + [c for r in self.combos for c in r.all_checks]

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
                      strain_limit: float = 0.05, started=None,
                      roles: Mapping[str, seismic.Role] | None = None) -> list[FemSide]:
    """Solve one combination with CalculiX and check it. ``ed`` is not used: the checks are
    those of AISC 360-22. ``roles``: those of the members in the seismic system."""
    from openfemconex import free_joint_checks
    from openfemconex.ar_fem import solve_deck
    from openfemconex.free_joint.buckling import stiffness_factor, with_bow
    from openfemconex.free_joint.fem import read_result, write_inp, write_vtu
    from openfemconex.free_joint.mesh import build as mesh
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    joint = seismic.expected_joint(joint, combo.expected)
    # AISC 358-22 §2.4.1: φ_d = 1.00 for what yields, so the model has the nominal strengths
    law = None if combo.prequalified else combo.method
    loads = [f for f in combo.forces.values() if not joint.member(f.member).supported]
    if not any(getattr(f, k) for f in loads for k in COMPONENTS):
        return []
    loads += [Forces(f.member, N=f.N) for f in combo.forces.values()
              if f.N and joint.member(f.member).carried_through]
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = mesh(resolve(joint), mesh_size(settings, fast))
    inp = workdir / f"{file_stem(combo.name)}.inp"

    def solve(path: Path, write):
        run = solve_deck(path, write, ccx=ccx, threads=threads, reuse=reuse, cancel=cancel,
                         stage=stage)
        path.with_suffix(".json").write_text("{}")  # marks the deck as solved
        return run

    def solve_loads(path: Path, model: FreeMesh, **options):
        if started is not None:
            started(combo.name, path.with_suffix(".sta"))
        run = solve(path, lambda p: write_inp(p, model, loads, method=law, **options))
        if run.step == 0:
            path.with_suffix(".json").unlink()
            raise RuntimeError(f"CalculiX no convergió en el primer incremento; vea {run.log}")
        return run

    run = solve_loads(inp, m)
    stage("Buscando la carga crítica de pandeo")
    buckling, m = with_bow(m, loads, run.base, law, solve)
    if buckling.bow:
        stage("Resolviendo con la curvatura inicial de pandeo")
        run = solve_loads(inp.with_name(f"{inp.stem}_curva.inp"), m,
                          stiffness=stiffness_factor(law))
    stage("Leyendo los resultados")
    res = read_result(run.base, m, run, law)
    res.buckling = buckling
    vtu = write_vtu(inp.with_suffix(".vtu"), m, run.base.with_suffix(".frd"))
    checks = free_joint_checks.fem_checks(
        m, res, combo.method, combo.name, strain_limit, combo.forces.values(), combo.quake,
        combo.prequalified)
    checks += seismic.pjp_checks(m.source, roles or {}, combo.quake, bool(combo.expected), checks)
    return [FemSide("nudo", combo.name, res, m, checks, vtu)]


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
    for c in r.concrete:
        for a in c.anchors:
            name = f"{a.line.group} {a.line.number}"
            if a.line.shear:
                V = max(float(np.linalg.norm(a.shear[:2])), float(np.linalg.norm(a.far[:2])))
                out.append((name, "Corte en el ancla", V, Kind.FORCE))
            out.append((name, "Tracción en el ancla", max(a.tension, 0.0), Kind.FORCE))
        for plate, (C, *_, top) in c.pressed.items():
            out.append((plate, "Compresión en el concreto", C, Kind.FORCE))
            out.append((plate, "Presión máxima en el concreto", top, Kind.STRESS))
            slid = float(np.linalg.norm(c.slid.get(plate, np.zeros(2))))
            if slid > 1.0:
                out.append((plate, "Fricción en el concreto", slid, Kind.FORCE))
        if c.block.lug is not None:
            out.append((c.block.lug.name, "Fuerza de la llave en el concreto",
                        float(np.linalg.norm(c.lug)), Kind.FORCE))
    from openfemconex.free_joint_checks import whole_welds

    welds: dict[str, float] = {}
    for w in whole_welds(side.model, r.welds):
        welds[w.group] = max(welds.get(w.group, 0.0), weld_peak(w))
    out += [(g, "Fuerza máxima en un filete", q, Kind.FORCE_PER_LENGTH) for g, q in welds.items()]
    out += [(piece_label(name), "Deformación plástica", e, None) for name, e in r.strain.items()]
    return out
