# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The connections on concrete as free joints: a base plate with its braces, beams with bolts
through a wall, and a plate embedded in a wall or in a column. The concrete holds the joint."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

import numpy as np
from openconex.core.materials import BOLTS, ELECTRODES, STEELS
from openconex.core.model import HSSKind, HSSShape
from openconex.units import Kind, UnitSystem, from_internal

from openfemconex.free_joint import (
    Anchors,
    Concrete,
    Cut,
    FreeJoint,
    Lug,
    Member,
    Plate,
    Weld,
)
from openfemconex.free_joint_catalog.common import Conversion, NotYet, pieces_of, rect
from openfemconex.i18n import tr

__all__ = ["base_plate_cases", "convert_base_plate", "convert_embedded_plate",
           "convert_through_bolt"]

FLAT = {"u": (1.0, 0.0, 0.0), "v": (0.0, 1.0, 0.0)}
ACROSS = {"u": (0.0, 1.0, 0.0), "v": (0.0, 0.0, 1.0)}
ALL = ("N", "Vy", "Vz", "Mx", "My", "Mz")
UP = np.array([0.0, 0.0, 1.0])
WAYS = {"+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0), "+y": (0.0, 1.0, 0.0),
        "-y": (0.0, -1.0, 0.0)}


# ------------------------------------------------------------------------- base plate
def _project(data: Mapping[str, Any], units: UnitSystem):
    """(project of OpenConex, additions) of an entry, with the library of its project."""
    from openconex.io.project import Project

    from openfemconex.base_plates import ADDITIONS
    from openfemconex.extras import KEY, parse_extras

    own = {**(data.get(KEY) or {}), **(data.get(ADDITIONS) or {})}
    own.pop("connections", None)
    blocks = {k: v for k, v in data.items() if k not in (KEY, ADDITIONS, "type", "name")}
    blocks.setdefault("info", {"units": units.name})
    project = Project.model_validate(blocks)
    return project, parse_extras(project, own)


def base_plate_cases(data: Mapping[str, Any], units: UnitSystem) -> dict[str, dict[str, float]]:
    """Forces of each load case: those of the column and that of each brace."""
    project, extras = _project(data, units)
    out = {}
    for name, f in project.case_forces().items():
        row = {k: float(getattr(f, k)) for k in ("P", "V2", "M3", "V3", "M2", "T")}
        row |= {f"F{b.face}": float(b.forces.get(name, 0.0)) for b in extras.braces}
        out[name.strip()] = row
    return out


class _Steels:
    """The grades of a project as those of the free joint, which has only the catalogue."""

    def __init__(self, notes: list[str]) -> None:
        self.notes = notes

    def _like(self, name: str, mine, library) -> str:
        if name in library:
            return name
        near = min(library, key=lambda g: abs(library[g].Fy - mine.Fy)
                   + abs(library[g].Fu - mine.Fu))
        self.notes.append(tr("el acero «{name}» del proyecto: queda «{other}», el más parecido del "
                             "catálogo", name=name, other=near))
        return near

    def steel(self, name: str, library) -> str:
        return self._like(name, library.get(name), STEELS)

    def rod(self, bolt) -> str:
        return self._like(bolt.grade, bolt.material, {k: b for k, b in BOLTS.items() if b.Fy})


def _section(shape) -> str:
    """The name of a section of the catalogue, or a label with its own sizes."""
    from openfemconex.free_joint.shapes import own_label, profile_of

    try:
        p = profile_of(shape.name)
        if abs(p.depth - max(shape.d, getattr(shape, "bf", 0.0))) < 0.02 * shape.d or \
                abs(p.depth - shape.d) < 0.02 * shape.d:
            return shape.name
    except ValueError:
        pass
    if isinstance(shape, HSSShape):
        if shape.kind is HSSKind.ROUND:
            return own_label("CHS", (shape.d, shape.t))
        sides = shape.d, shape.width or shape.d
        return own_label("RHS", (max(sides), min(sides), shape.t))
    return "PL" + "X".join(f"{v:g}" for v in (shape.d, shape.bf, shape.tf, shape.tw))


def _column(shape, tilt: tuple[float, float], height: float, tp: float, grade: str) -> Member:
    """The column over a plate whose top is at z = tp, with its axis through the origin at the
    underside of the plate, where its forces are given."""
    from openfemconex.model import column_axes

    x_l, _, d = (np.array(v) for v in column_axes(*tilt))
    flat = math.hypot(d[0], d[1])
    m = Member("columna", _section(shape), carries=ALL, grade=grade, length=tp + height,
               slope=90.0 - math.degrees(math.asin(min(flat, 1.0))),
               azimuth=math.degrees(math.atan2(d[1], d[0])) if flat > 1e-9 else 0.0)
    strong = x_l
    if isinstance(shape, HSSShape) and shape.kind is not HSSKind.ROUND and shape.d < shape.bf:
        strong = np.cross(d, x_l)  # the free joint puts the long side along its z axis
    _, y, z = m.axes()
    m.roll = math.degrees(math.atan2(-float(strong @ y), float(strong @ z)))
    if abs(m.roll) < 1e-6:
        m.roll = 0.0
    return m


def _loads(m: Member, tilt: tuple[float, float]) -> dict[str, tuple[tuple[str, str, float], ...]]:
    from openfemconex.model import column_axes

    x_l, y_l, d = (np.array(v) for v in column_axes(*tilt))
    out: dict[str, tuple[tuple[str, str, float], ...]] = {}
    for key, kind, way, factor in (("P", "V", d, -1.0), ("V2", "V", x_l, 1.0),
                                   ("V3", "V", y_l, 1.0), ("M3", "M", y_l, 1.0),
                                   ("M2", "M", x_l, 1.0), ("T", "M", d, 1.0)):
        parts = [(a, round(float(way @ u))) for a, u in zip("xyz", m.axes(), strict=True)]
        out[key] = tuple((m.name, "N" if kind == "V" and a == "x" else kind + a, factor * f)
                         for a, f in parts if f)
    return out


def _facing(joint: FreeJoint, member: str, way, at=None) -> str:
    """The wall of a member that looks to a side and, of several, the closest to a point."""
    walls = pieces_of(FreeJoint("", [joint.member(member)]))
    way = np.asarray(way, dtype=float)
    return max(walls, key=lambda n: (
        round(abs(float(walls[n].normal @ way)), 3),
        float(walls[n].origin @ way) if at is None else -float(np.linalg.norm(
            (walls[n].origin - at)[:2]))))


def _stiffeners(done: Conversion, section, spec, tp: float, grade: str, electrode: str) -> None:
    from openfemconex.checks import _min_fillet
    from openfemconex.openconex_bridge import stiffeners_of

    size = spec.weld or _min_fillet(spec.thickness)
    for k, s in enumerate(stiffeners_of(section, spec), start=1):
        way = np.array([*s.direction, 0.0])
        o = np.array([*s.origin, 0.0])
        if section.kind.value.endswith("round"):
            wall = _facing(done.joint, "columna", way)
            o = _on_wall(done.joint, wall, way)
        elif max(abs(way[0]), abs(way[1])) < 0.99:
            raise NotYet(tr("un rigidizador en la esquina de un tubo rectangular todavía no se "
                            "convierte"))
        else:
            wall = _facing(done.joint, "columna", way)
        key = f"rigidizador {k}"
        points = ((0.0, 0.0), (s.length, 0.0), (s.length, s.end_height), (0.0, s.height))
        done.joint.operations += [
            Plate(key, s.thickness, points, (float(o[0]), float(o[1]), tp),
                  tuple(float(v) for v in way), (0.0, 0.0, 1.0), grade=grade),
            Weld(f"filetes {key} placa", key, "placa", size, electrode=electrode),
            Weld(f"filetes {key} columna", key, wall, size, electrode=electrode)]


def _on_wall(joint: FreeJoint, wall: str, way: np.ndarray) -> np.ndarray:
    p = pieces_of(FreeJoint("", [joint.member(wall.split(".")[0])]))[wall]
    return way * (float(p.origin @ way) + p.thickness / 2)


def _cross(done: Conversion, cross, column, top: float, tp: float, grade: str) -> None:
    """The second W of a cruciform column: its web in two halves on the web of the first one."""
    ops = done.joint.operations
    for sign, text in ((1.0, "+"), (-1.0, "−")):
        web, flange = f"alma transversal {text}", f"ala transversal {text}"
        a, b = column.tw / 2, cross.d / 2 - cross.tf
        ops += [
            Plate(web, cross.tw, rect(sign * a, sign * b, tp, top), grade=grade, **ACROSS),
            Plate(flange, cross.tf, rect(-cross.bf / 2, cross.bf / 2, tp, top),
                  origin=(0.0, sign * (cross.d - cross.tf) / 2, 0.0), u=(1.0, 0.0, 0.0),
                  v=(0.0, 0.0, 1.0), grade=grade),
            Weld(f"{web} con la columna", web, "columna.web"),
            Weld(f"{web} con su ala", web, flange)]


def _under(bp, extras, grout: float, steels: _Steels) -> tuple[list[Any], float]:
    """The concrete, the rods and the lug."""
    from openfemconex.openconex_bridge import _rod_positions

    hef = bp.hef or 12 * bp.rod.diameter
    pedestal = bool(bp.pedestal_N and bp.pedestal_B)
    edges = (0.0,) * 4
    deep = max(bp.N, bp.B, 1.5 * hef)
    if pedestal:
        cN, cB = max(bp.pedestal_N, bp.N), max(bp.pedestal_B, bp.B)
        edges, deep = (cN / 2, cN / 2, cB / 2, cB / 2), max(cN, cB, 1.5 * hef)
    welded = bp.washer_thickness is not None
    lug = bp.shear_lug
    points = extras.anchors if extras.anchors else _rod_positions(bp, extras.rows_weak)
    ops: list[Any] = [
        Concrete("concreto", "placa", fc=bp.fc, thickness=deep, edges=edges, grout=grout,
                 friction=bp.friction_mu, cracked=bp.cracked,
                 area_ratio=0.0 if pedestal else bp.A2_over_A1),
        Anchors("anclas", "concreto", tuple((float(x), float(y)) for x, y in points),
                bp.rod.diameter, hef=hef, grade=steels.rod(bp.rod), shear=welded and lug is None,
                head=bp.bearing_area or 0.0)]
    if lug is not None:
        electrode = next((k for k, e in ELECTRODES.items() if abs(e.FEXX - lug.FEXX) < 1.0),
                         "E70XX")
        ops.append(Lug("llave", "concreto", lug.width, lug.embedment, lug.thickness,
                       {"strong": "u", "weak": "v"}.get(lug.direction, "both"), weld=lug.weld,
                       grade=steels.steel(lug.grade, bp.materials), electrode=electrode))
    return ops, deep


def convert_base_plate(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex.checks import _min_fillet
    from openfemconex.openconex_bridge import section_of

    project, extras = _project(data, units)
    bp = project.base_plate_model()
    grout = project.quantity(project.base_plate.grout, Kind.LENGTH)
    notes: list[str] = []
    steels = _Steels(notes)
    col, tilt, tp = bp.column, extras.tilt, bp.tp
    section = section_of(col, extras.cross)
    grade = steels.steel(col.grade, bp.materials)
    if bp.embedded_base is not None or bp.weak_base is not None:
        raise NotYet(tr("una base embebida o de eje débil en un nudo empotrado todavía no se "
                        "convierte"))
    size = max(section.d, section.bf, section.d2 if extras.cross else 0.0)
    tall = max([extras.stiffeners.height if extras.stiffeners else 0.0]
               + [b.gusset.height for b in extras.braces])
    column = _column(col, tilt, tall + 1.5 * size, tp, grade)
    electrode = bp.electrode if bp.electrode in ELECTRODES else "E70XX"
    weld = 0.0 if extras.cjp else bp.flange_weld or _min_fillet(min(section.min_wall, tp))
    joint = FreeJoint(str(data.get("name") or extras.connection or ""), [column], [
        Plate("placa", tp, rect(-bp.N / 2, bp.N / 2, -bp.B / 2, bp.B / 2), (0.0, 0.0, tp / 2),
              grade=steels.steel(bp.plate_grade, bp.materials), **FLAT)])
    done = Conversion(joint, _loads(column, tilt), {}, notes)
    joint.operations.append(Cut("columna", "placa"))
    if extras.cross is not None:
        _cross(done, extras.cross, col, column.length, tp, grade)
    joint.operations.append(Weld("soldadura columna", "columna", "placa", weld,
                                 electrode=electrode, bearing=weld > 0))
    if extras.cross is not None:
        joint.operations += [Weld(f"soldadura {p}", p, "placa", weld, electrode=electrode,
                                  bearing=weld > 0)
                             for t in "+−" for p in (f"alma transversal {t}",
                                                     f"ala transversal {t}")]
    if extras.stiffeners is not None:
        _stiffeners(done, section, extras.stiffeners, tp,
                    steels.steel(extras.stiffeners.grade, bp.materials), electrode)
    for b in extras.braces:
        _brace(done, b, bp, steels)
    under, deep = _under(bp, extras, grout, steels)
    joint.operations += under
    text = f"{from_internal(deep, Kind.LENGTH, units.length):.4g} {units.length}"
    notes.append(tr("el espesor del concreto, que la placa base no da: queda en {what} y puede "
                    "cambiarlo", what=text))
    for on, what in ((extras.pedestal, "el refuerzo del pedestal"),
                     (extras.hairpins, "las horquillas de las anclas")):
        if on:
            notes.append(tr(what))
    if extras.brace_seismic is not None:
        from openfemconex.free_joint_catalog.bracing import brace_role

        for b in extras.braces:
            done.seismic[f"arriostre {b.face}"] = brace_role(extras.brace_seismic.system, b,
                                                            f"cartela {b.face}")
    if _amplified(data):  # as the base plate, which lowers the concrete in every earthquake
        i = next(i for i, o in enumerate(joint.operations) if isinstance(o, Concrete))
        joint.operations[i] = replace(joint.operations[i], seismic="overstrength")
    return done


def _amplified(data: Mapping[str, Any]) -> bool:
    """Whether the loads have combinations with Ω0."""
    from openfemconex.load_cases import load_combinations

    source = data.get("project") or data
    cases = source.get("load_cases") or source.get("cases") or []
    try:
        return any(c.seismic and c.overstrength
                   for c in load_combinations(cases, source.get("combinations")))
    except Exception:  # the conversion of the loads says what is wrong with them
        return False


def _brace(done: Conversion, b, bp, steels: _Steels) -> None:
    from openfemconex.brace import column_edge, gusset_polygon
    from openfemconex.free_joint_catalog.gussets import brace_end

    ec, _, welded = column_edge(bp.column, b.face, b.gusset)
    way, g, tp = np.array(WAYS[b.face]), b.gusset, bp.tp
    key = f"cartela {b.face}"

    def at(u: float, w: float) -> tuple[float, float]:
        return ec + u, tp + w

    points: list[tuple[float, float]] = []
    for q in _clipped(gusset_polygon(b, ec), g.clip):
        if not points or math.dist(q, points[-1]) > 1e-6:
            points.append((float(q[0]), float(q[1])))
    ops = done.joint.operations
    o = tuple(float(v) for v in ec * way + tp * UP)
    ops.append(Plate(key, g.thickness, tuple(points), o, tuple(float(v) for v in way),
                     (0.0, 0.0, 1.0), grade=steels.steel(g.grade, bp.materials)))
    ops.append(Weld(f"filetes {key} placa", key, "placa", g.weld_plate, electrode=b.electrode))
    if welded:
        ops.append(Weld(f"filetes {key} columna", key, _facing(done.joint, "columna", way),
                        g.weld_column, electrode=b.electrode))
    name = f"arriostre {b.face}"
    brace_end(done, name, b, ec, at, key, way)
    done.joint.member(name).grade = steels.steel(b.grade, bp.materials)
    done.loads[f"F{b.face}"] = ((name, "N", 1.0),)  # type: ignore[index]


def _clipped(points, clip: float):
    from openfemconex.ar_mesh import _clipped as cut

    return cut(points, clip)


# ------------------------------------------------------------------------- bolts through a wall
def convert_through_bolt(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import through_bolt_project as project
    from openfemconex.through_bolt import ShearTransfer, bolt_rows

    c = project.build(dict(data), units)
    b, ep, w = c.beam, c.end_plate, c.member
    h = w.thickness
    joint = FreeJoint(str(data.get("name") or ""))
    done = Conversion(joint, {}, {})
    grade = str((data.get("end_plate") or {}).get("grade") or "ASTM A36")
    electrode = min(ELECTRODES, key=lambda k: abs(ELECTRODES[k].FEXX - c.FEXX))
    electrode = "E70XX" if abs(ELECTRODES["E70XX"].FEXX - c.FEXX) < 1.0 else electrode
    _beam_on_wall(done, "", b, ep, 0.0, 1.0, grade, electrode)
    if c.opposite is not None:
        o = c.opposite
        other = str(((data.get("opposite") or {}).get("end_plate") or {}).get("grade") or grade)
        _beam_on_wall(done, " 2", o.beam, o.end_plate, -h, -1.0, other, electrode)
        far = "placa 2"
    else:
        p, far = c.back_plate, "placa posterior"
        joint.operations.append(Plate(
            far, p.thickness, rect(-p.width / 2, p.width / 2, -p.height / 2, p.height / 2),
            (-h - p.thickness / 2, 0.0, 0.0), grade=p.grade, **ACROSS))

    def reach(v: float) -> float:
        return v if math.isfinite(v) else 0.0

    friction = c.shear is ShearTransfer.FRICTION
    rows = bolt_rows(b, ep)
    joint.operations += [
        Concrete("concreto", "placa", fc=w.fc, thickness=h, held="sides", far=far,
                 edges=(reach(w.width / 2), reach(w.width / 2), reach(w.bottom), reach(w.top)),
                 friction=c.mu if friction else 0.0, lightweight=w.lambda_),
        Anchors("pernos", "concreto",
                tuple((y, z) for z in [*rows, *(-z for z in rows)]
                      for y in (-ep.gage / 2, ep.gage / 2)),
                ep.bolt.diameter, kind="through", grade=ep.bolt.grade, shear=not friction,
                washer=(c.back_plate.washer if c.back_plate else 0.0) or 0.0)]
    done.notes.append(tr("las verificaciones del muro o de la columna de concreto: su flexión, su "
                         "cortante y su refuerzo"))
    if not friction:
        done.notes.append(tr("la flexión de los pernos en la luz entre la placa y el mortero"))
    return done


def _beam_on_wall(done: Conversion, mark: str, b, ep, x: float, way: float, grade: str,
                  electrode: str) -> None:
    from openfemconex.ep_scene import plate_height
    from openfemconex.free_joint_catalog.moment import end_plate_ribs

    joint, beam, plate, t = done.joint, f"viga{mark}", f"placa{mark}", ep.thickness
    top, bottom = plate_height(b, ep)
    m = Member(beam, b.name, azimuth=0.0 if way > 0 else 180.0, grade=b.grade,
               carries=("N", "Vz", "My"), length=abs(x) + t + max(1.5 * b.d, 500.0))
    joint.members.append(m)
    joint.operations += [
        Plate(plate, t, rect(-ep.width / 2, ep.width / 2, bottom, top),
              (x + way * t / 2, 0.0, 0.0), grade=grade, **ACROSS),
        Cut(beam, plate),
        Weld(f"ala superior{mark}", f"{beam}.top", plate, ep.flange_weld, electrode=electrode),
        Weld(f"ala inferior{mark}", f"{beam}.bottom", plate, ep.flange_weld, electrode=electrode),
        Weld(f"alma{mark}", f"{beam}.web", plate, ep.web_weld, electrode=electrode)]
    joint.operations += end_plate_ribs(b, ep, {"grade": grade}, x + way * t, way, beam, plate,
                                       electrode, side=mark)
    keys = ("V2", "M2", "P2") if mark else ("V", "M", "P")
    done.loads |= {keys[0]: ((beam, "Vz", -1.0),), keys[1]: ((beam, "My", 1.0),),  # type: ignore
                   keys[2]: ((beam, "N", -1.0),)}
    done.load_at[beam] = abs(x)  # type: ignore[index]


# ------------------------------------------------------------------------- embedded plate
def convert_embedded_plate(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import embedded_plate_project as project
    from openfemconex.free_joint_catalog.shear import _tab

    built = project.build(dict(data), units)
    c, st = built.conn, built.tab
    p, w, b = c.plate, c.member, st.beam
    reach = st.a + (st.lines - 1) * st.gage + getattr(st.plate, "leh", 0.0)
    joint = FreeJoint(str(data.get("name") or ""), [
        Member("viga", b.name, length=reach + max(1.5 * b.d, 300.0), carries=("N", "Vz", "My"),
               grade=b.grade)])
    # the drawing of the tab starts at the beam; the plate goes where the tab is on it
    y = (b.tw + st.plate.thickness) / 2 - c.tab_x
    z = b.d / 2 - (st.plate_top + st.plate_bottom) / 2 - c.tab_y
    grade = str((data.get("embedded") or {}).get("grade") or "ASTM A572 Gr. 50")
    joint.operations.append(Plate(
        "placa embebida", p.thickness, rect(-p.width / 2, p.width / 2, -p.height / 2,
                                            p.height / 2),
        (-p.thickness / 2, y, z), grade=grade, **ACROSS))
    at = _tab(st, data, joint, "placa embebida", 0.0)
    if st.cope is not None:
        from openfemconex.free_joint import Cope

        cut = next(i for i, o in enumerate(joint.operations) if isinstance(o, Cut))
        joint.operations[cut + 1:cut + 1] = [
            Cope("viga", side, st.cope.length, depth)
            for side, depth in ((1, st.cope.top), (-1, st.cope.bottom)) if depth > 0]
    e, s = w.edges, p.stud
    deep = s.length - s.head_thickness + p.thickness
    joint.operations += [
        Concrete("concreto", "placa embebida", fc=w.fc, thickness=w.thickness, held="sides",
                 edges=tuple(v or 0.0 for v in (e.left, e.right, e.bottom, e.top)),
                 embedded=True, cracked=w.cracked, supplementary=w.supplementary,
                 lightweight=w.lightweight, seismic=_embedded(data)),
        Anchors("pernos de cabeza", "concreto", p.studs, s.diameter, kind="stud", hef=deep,
                Fy=s.Fy, Fu=s.Fu, shear=True, head=s.bearing_area)]
    notes = [tr("la tolerancia de colocación de la placa embebida: aquí está en su sitio"),
             tr("el giro del extremo de la viga, que en la conexión del catálogo se impone")]
    for block, what in (("bars", "la flexión del muro o de la columna de concreto"),
                        ("tension_bars", "el refuerzo de anclaje a tracción"),
                        ("hairpins", "las horquillas del borde")):
        if project.used(data, block):
            notes.append(tr(what))
    if project.used(data, "seismic") and not _embedded(data):
        notes.append(tr("el diseño sísmico de los anclajes por la fluencia de la placa simple o "
                        "por lo que entrega la viga: aquí va con Ω0 o con anclas dúctiles"))
    return Conversion(joint, {"V": (("viga", "Vz", -1.0),), "P": (("viga", "N", -1.0),)},
                      {"viga": at}, notes)


def _embedded(data: Mapping[str, Any]) -> str:
    """The option of ACI 318-19 §17.10 that the free joint has too."""
    from openfemconex.embedded_plate_seismic import option

    key = option(data)
    return key if key in ("overstrength", "ductile") else ""
