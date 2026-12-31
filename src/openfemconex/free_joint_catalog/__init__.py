# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Connections of the catalogue rebuilt as free joints, to change what the catalogue does not let
change and to start a free joint from a known detail.

Each module of the package turns the connections of one family into a
:class:`~openfemconex.free_joint.FreeJoint`; :func:`convert` picks it, writes the joint as the
rows that the user edits, and carries over the load cases and the combinations."""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping
from importlib import import_module
from typing import Any

import numpy as np
from openconex.units import Kind, UnitSystem, from_internal

from openfemconex.free_joint import (
    Anchors,
    Bolts,
    Concrete,
    Cope,
    Cross,
    Cut,
    EndPlate,
    FreeJoint,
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
from openfemconex.free_joint.model import COMPONENTS
from openfemconex.free_joint_catalog.common import INCH, Conversion, NotYet
from openfemconex.i18n import tr
from openfemconex.own_sections import normal

__all__ = ["FAMILIES", "Conversion", "NotYet", "convert", "convertible", "rebuild", "rows"]

FAMILIES: dict[str, tuple[str, str]] = {
    "shear_tab": ("shear", "shear_tab_project"),
    "moment_end_plate": ("moment", "end_plate_project"),
    "hss_moment": ("hss_moment", "hss_moment_project"),
    "splice": ("splices", "splice_project"),
    "angle_splice": ("splices", "angle_splice_project"),
    "hss_splice": ("splices", "hss_splice_project"),
    "column_on_beam": ("seats", "column_on_beam_project"),
    "beam_on_column": ("seats", "beam_on_column_project"),
    "truss_support": ("trusses", "truss_project"),
    "hss_joint": ("trusses", "hss_joint_project"),
    "gusset_joint": ("trusses", "gusset_joint_project"),
    "bracing": ("bracing", "bracing_project"),
    "chevron": ("bracing", "chevron_project"),
    "base_plate": ("concrete", ""),
    "through_bolt": ("concrete", "through_bolt_project"),
    "embedded_plate": ("concrete", "embedded_plate_project"),
}
"""Type of the project -> (module of this package, module of the type)."""


def convertible(kind: str) -> bool:
    return kind in FAMILIES


def rebuild(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    """The free joint of a connection of the catalogue."""
    data, kind = normal(data), str(data.get("type") or "")
    if kind not in FAMILIES:
        raise NotYet(tr("esta conexión no se puede convertir en nudo libre"))
    module = import_module(f"{__name__}.{FAMILIES[kind][0]}")
    maker: Callable[..., Conversion] = getattr(module, f"convert_{kind}", None) or module.convert
    out = maker(data, units)
    try:
        resolve(out.joint)
    except JointError as error:
        raise NotYet(tr("la geometría de esta conexión no se pudo rehacer: {error}",
                        error=error)) from error
    return out


def convert(data: Mapping[str, Any], units: UnitSystem, name: str = "NL-1"
            ) -> tuple[dict[str, Any], list[str]]:
    """(entry of the project for the free joint, notes on what stays out)."""
    done = rebuild(data, units)
    if data["type"] == "base_plate":
        from openfemconex.free_joint_catalog.concrete import base_plate_cases as case_values
    else:
        case_values = import_module(f"openfemconex.{FAMILIES[data['type']][1]}").case_values
    values = case_values(dict(data), units)
    cases = []
    for case in data.get("cases") or ():
        forces = values.get(str(case.get("name") or "").strip()) or {}
        sums: dict[str, dict[str, float]] = {}
        for key, parts in done.loads.items():
            for member, component, factor in parts:
                row = sums.setdefault(member, {})
                row[component] = row.get(component, 0.0) + factor * (forces.get(key) or 0.0)
        cases.append({"name": case.get("name"), "type": case.get("type") or "D",
                      "loads": {m: {c: _force(v, c, units) for c, v in row.items() if v}
                                for m, row in sums.items() if any(row.values())}})
    lost = sorted(k for k in {k for v in values.values() for k, x in v.items()
                              if isinstance(x, (int, float)) and x} if k not in done.loads)
    notes = list(done.notes)
    if lost:
        notes.append(tr("las fuerzas {names} de los casos de carga", names=", ".join(lost)))
    entry = {"type": "free_joint", "name": name, **rows(done.joint, units)}
    used = {(m, c) for case in cases for m, row in case["loads"].items() for c in row}
    # over a concrete, the shear and the moments of the other members go down to the base
    based = {"Vy", "Vz", "My", "Mz"} if any(
        isinstance(op, Concrete) for op in done.joint.operations) else set()
    for row in entry["members"]:
        row["carries"] = _carried(row["carries"],
                                  {c for m, c in used if m == row["name"]} | based)
        role = done.seismic.get(row["name"]) or {}
        if role:
            row["carries"] = [c for c in COMPONENTS if c in {*row["carries"], *CARRIED.get(
                role["seismic"], ())}]
        for key, value in role.items():
            row[key] = value if not isinstance(value, float) else _number(value) \
                if key in PLAIN else _force(value, "N", units) if key in FORCES \
                else _length(value, units)
        if row["name"] in done.load_at:
            row["load_at"] = _length(done.load_at[row["name"]], units)
    entry["cases"] = cases
    entry["combinations"] = copy.deepcopy(data.get("combinations") or {"methods": ["LRFD"]})
    return entry, notes


CARRIED = {"SFRS": ("N", "Vy", "Vz", "My", "Mz"), "SMF_column": ("N", "Vy", "Vz", "My", "Mz")}
"""What the capacity design brings to a member besides its load cases."""
PLAIN, FORCES = ("brace_k", "cpr"), ("gravity_shear", "column_axial")
"""Fields of a seismic role that are not lengths."""
PLANES = (("Vy", "Mz"), ("Vz", "My"), ("Mx",))


def _carried(carries: list[str], used: set[str]) -> list[str]:
    """What a member that could bring every force really brings: a plane, or the torsion, that no
    case loads is held at its end, as the rest of the member and its other joint do. Left free, a
    column in compression would sway in it."""
    if not {c for plane in PLANES for c in plane} <= set(carries):
        return carries
    out = {c for plane in PLANES if used & set(plane) for c in plane}
    return [c for c in carries if c in out or c == "N"]


# ------------------------------------------------------------------------- as the user types it
def _imperial(units: UnitSystem) -> bool:
    return units.thickness in ("in", "inch", "ft")


def _length(value: float, units: UnitSystem) -> str:
    if _imperial(units):
        return f"{_number(value / INCH)} in"
    return f"{_number(value)} mm"


def _number(value: float) -> str:
    text = f"{round(value, 4):.4f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def _force(value: float, component: str, units: UnitSystem) -> str:
    kind = Kind.MOMENT if component.startswith("M") else Kind.FORCE
    unit = units.unit(kind)
    return f"{from_internal(value, kind, unit):.6g} {unit}"


def _vector(v) -> str:
    return ", ".join(f"{float(x):.10g}" for x in v)


def _place(op: Plate | Bolts, units: UnitSystem, shift=(0.0, 0.0)) -> dict[str, Any]:
    from openfemconex.free_joint_project import AXES

    u, v = np.asarray(op.u, dtype=float), np.asarray(op.v, dtype=float)
    origin = np.asarray(op.origin, dtype=float) + shift[0] * u + shift[1] * v
    plane = next((k for k, (a, b) in AXES.items() if np.allclose(u, a) and np.allclose(v, b)),
                 "free")
    out = {"member": op.member, "plane": plane, "angle": 0.0}
    if plane == "free":
        out |= {"u": _vector(u), "v": _vector(v)}
    return out | {k: _length(float(x), units) for k, x in zip("xyz", origin, strict=True)}


def _member(m: Member, units: UnitSystem) -> dict[str, Any]:
    from openfemconex.free_joint_project import new_member

    def text(value: float) -> str:
        return _length(value, units) if value else ""

    return new_member(m.name, section=m.section, grade=m.grade, azimuth=m.azimuth, slope=m.slope,
                      roll=m.roll, reference=m.reference, gap=text(m.gap),
                      offset_y=text(m.offset[0]), offset_z=text(m.offset[1]),
                      length=text(m.length), back_length=text(m.back_length),
                      supported=m.supported, continuous=m.continuous, ends=m.ends,
                      carries=list(m.carries))


def _operation(op: Any, units: UnitSystem) -> dict[str, Any]:
    from openfemconex.free_joint_project import EDGES, WAYS, new_operation

    def text(value: float) -> str:
        return _length(value, units)

    kind, name = type(op).__name__, getattr(op, "name", "")
    if isinstance(op, Cut):
        if op.to:
            return new_operation(kind, member=op.member, mode="piece", to=op.to, gap=text(op.gap),
                                 web=text(op.web) if op.web else "")
        return new_operation(kind, member=op.member, mode="plane", normal=_vector(op.normal),
                             **{k: text(v) for k, v in zip("xyz", op.point, strict=True)})
    if isinstance(op, Cope):
        return new_operation(kind, member=op.member, side=op.side, depth=text(op.depth),
                             removes="corner" if op.flange else "web", length=text(op.length))
    if isinstance(op, Reduce):
        return new_operation(kind, member=op.member, start=text(op.start), length=text(op.length),
                             depth=text(op.depth))
    if isinstance(op, Taper):
        return new_operation(kind, member=op.member, flange=op.flange, start=text(op.start),
                             angle=round(op.angle, 6), length=text(op.length) if op.length else "",
                             side="back" if op.back else "front")
    if isinstance(op, Slot):
        return new_operation(kind, member=op.member, to=op.to, length=text(op.length))
    if isinstance(op, Cross):
        return new_operation(kind, member=op.member, to=op.to, whole=op.whole)
    if isinstance(op, EndPlate):
        return new_operation(kind, name, member=op.member, to=op.to, grade=op.grade,
                             thickness=text(op.thickness), width=text(op.width),
                             top=text(op.top), bottom=text(-op.bottom))
    if isinstance(op, Shape):
        ways = [next((k for k, w in WAYS.items() if np.allclose(w, v)), "") for v in (op.u, op.v)]
        place = {"along": ways[0], "up": ways[1]} if all(ways) else \
            {"along": "free", "u": _vector(op.u), "v": _vector(op.v)}
        return new_operation(kind, name, section=op.section, grade=op.grade, member=op.member,
                             gap=text(op.gap) if op.gap else "", length=text(op.length),
                             cut_to=list(op.cut_to), **place,
                             **{k: text(v) for k, v in zip("xyz", op.origin, strict=True)})
    if isinstance(op, Plate):
        data = {"thickness": text(op.thickness), "grade": op.grade, "cut_to": list(op.cut_to)}
        xs, ys = ({round(p[i], 6) for p in op.outline} for i in (0, 1))
        if len(op.outline) == 4 and len(xs) == len(ys) == 2:
            data |= {"shape": "rectangle", "width": text(max(xs) - min(xs)),
                     "height": text(max(ys) - min(ys))}
            data |= _place(op, units, (sum(xs) / 2, sum(ys) / 2))
        else:
            data |= {"shape": "outline", "points": [[text(a), text(b)] for a, b in op.outline]}
            data |= _place(op, units)
        return new_operation(kind, name, **data)
    if isinstance(op, Concrete):
        edges = {k: text(e) if e else "" for k, e in zip(EDGES, op.edges, strict=True)}
        return new_operation(kind, name, plate=op.plate, side=op.side, far=op.far,
                             fc=_quantity(op.fc, Kind.STRESS, units), held=op.held,
                             thickness=text(op.thickness), grout=text(op.grout) if op.grout else "",
                             friction=op.friction, embedded=op.embedded, cracked=op.cracked,
                             supplementary=op.supplementary, lightweight=op.lightweight,
                             seismic=op.seismic,
                             area_ratio=op.area_ratio or "", **edges)
    if isinstance(op, Anchors):
        data = {"diameter": text(op.diameter), "grade": op.grade,
                "head": _quantity(op.head, Kind.AREA, units) if op.head else "",
                "hef": text(op.hef) if op.hef else "", "shear": op.shear}
        if op.kind == "stud":
            data |= {"Fy": _quantity(op.Fy, Kind.STRESS, units),
                     "Fu": _quantity(op.Fu, Kind.STRESS, units)}
        for key, value in (("hole", op.hole), ("washer", op.washer)):
            data[key] = text(value) if value else ""
        return new_operation(kind, name, concrete=op.concrete, kind=op.kind, **data,
                             **_anchor_grid(op.points, units))
    if isinstance(op, Lug):
        return new_operation(kind, name, concrete=op.concrete, width=text(op.width),
                             embedment=text(op.embedment), thickness=text(op.thickness),
                             direction=op.direction, u=text(op.at[0]), v=text(op.at[1]),
                             weld=text(op.weld) if op.weld else "", grade=op.grade,
                             electrode=op.electrode)
    if isinstance(op, Bolts):
        blind = {"type": "blind", "phi": op.phi, "shear": _force(op.shear, "V", units),
                 "tension": _force(op.tension, "N", units) if op.tension else ""} \
            if op.shear else {}
        return new_operation(kind, name, pieces=list(op.pieces), diameter=text(op.diameter),
                             grade=op.grade, threads=op.threads,
                             hole=text(op.hole) if op.hole else "", **blind,
                             **_grid(op, units))
    assert isinstance(op, Weld)
    return new_operation(kind, name, piece=op.piece, to=op.to, size=text(op.size),
                         kind="fillet" if op.size else "pjp" if op.throat else
                         "flare" if op.flare else "cjp", process=op.flare or "SMAW",
                         throat=text(op.throat) if op.throat else "", sides=op.sides,
                         edges=", ".join(str(e + 1) for e in op.edges), electrode=op.electrode,
                         start=text(op.start) if op.start else "",
                         length=text(op.length) if op.length else "", bearing=op.bearing)


def _quantity(value: float, kind: Kind, units: UnitSystem) -> str:
    unit = units.unit(kind)
    return f"{from_internal(value, kind, unit):.6g} {unit}"


def _anchor_grid(points, units: UnitSystem) -> dict[str, Any]:
    out, middle = _regular(points, units)
    if not out:
        return {"layout": "points", "points": [[_length(a, units), _length(b, units)]
                                               for a, b in points]}
    return out | {k: _length(x, units) for k, x in zip("uv", middle, strict=True)}


def _grid(op: Bolts, units: UnitSystem) -> dict[str, Any]:
    out, middle = _regular(op.points, units)
    if out:
        return out | _place(op, units, middle)
    return {"layout": "points", **_place(op, units),
            "points": [[_length(a, units), _length(b, units)] for a, b in op.points]}


def _regular(points, units: UnitSystem) -> tuple[dict[str, Any], tuple[float, float]]:
    """The points of a group as rows and columns, when they are, and the middle of them."""
    us, vs = (sorted({round(p[i], 4) for p in points}) for i in (0, 1))
    steps = [np.diff(w) for w in (us, vs)]
    if len(us) * len(vs) == len(points) and all(len(s) == 0 or np.ptp(s) < 1e-3
                                                   for s in steps):
        gage, pitch = (float(s[0]) if len(s) else 0.0 for s in steps)
        out = {"layout": "grid", "columns": len(us), "rows": len(vs)}
        if gage:
            out["gage"] = _length(gage, units)
        if pitch:
            out["pitch"] = _length(pitch, units)
        return out, ((us[0] + us[-1]) / 2, (vs[0] + vs[-1]) / 2)
    return {}, (0.0, 0.0)


def rows(joint: FreeJoint, units: UnitSystem) -> dict[str, list[dict[str, Any]]]:
    """Members and operations of a joint as the entry of a project keeps them."""
    return {"members": [_member(m, units) for m in joint.members],
            "operations": [_operation(o, units) for o in joint.operations]}
