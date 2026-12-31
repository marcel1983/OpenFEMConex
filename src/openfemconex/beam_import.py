# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Simple shear connections from the tables that ETABS and SAP2000 export to Excel.

Each end of a horizontal beam that is released in M3 is a shear connection. Its support is
the column or the girder where the end arrives, also when the end falls inside a frame that
the model does not divide there. The ends with the same beam, support and side of the
support make one group, and each group gives one connection: the plate, angles, bolts and
welds of a shear connection that serves as a model, with the imported sections and the
loads of all its ends, combined end by end.

Forces of the connection: ``V`` is the beam reaction, positive when the beam presses down on
its support, and ``P`` the axial force with compression positive (the programs give tension
positive). A released end has no moment.

No Qt here; the preview is :mod:`openfemconex.gui.import_dialog`.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from openconex.core.loads import LoadType
from openconex.core.shapes import aisc_shapes
from openconex.io import csi
from openconex.io.csi import CaseKind, ImportedCase, ImportedColumn, Table, read_tables
from openconex.io.csi_beams import _frame_sections, _support_element
from openconex.units import Kind, UnitSystem, parse

from openfemconex import shear_tab_project
from openfemconex import support_import as si
from openfemconex.i18n import tr
from openfemconex.load_cases import load_combinations, merge_places
from openfemconex.support_import import CASES, COMBINATIONS, case_names
from openfemconex.units import convert_text

__all__ = ["BeamData", "BeamEnd", "BeamModel", "CaseCheck", "Group", "connection_of", "groups",
           "has_beams", "read_beams"]

MAX_SLOPE = 1.0 / 12.0
"""A steeper beam is not a horizontal beam for its shear connection."""
MIN_ANGLE = math.radians(15.0)
"""A frame closer than this to the direction of the beam continues it: it is no support."""
SQUARE = math.radians(5.0)
"""Skew without a notice."""
TOUCH = 25.0
"""Distance [mm] from the end of a beam to the axis of a frame that supports it."""
NO_MOMENT = 0.01
"""Moment, as a part of V·L, that an end without the table of releases can have."""
BALANCE = 0.05
"""Difference allowed between the moments of a beam and the area of its shears, as a part
of V·L: stations far apart next to a point load."""

INCH = 25.4
FORCES = ("Element Forces - Frames", "Element Forces - Beams", "Element Forces - Frame",
          "Frame Element Forces", "Beam Forces")
ROWS = {"conventional": "plate", "extended": "plate", "end_plate": "plate",
        "through_plate": "plate", "double_angle": "angles", "single_angle": "angles",
        "bent_plate": "bent_plate"}
"""Block with the length of the piece that has the bolt rows, by configuration."""


@dataclass(frozen=True)
class EndForces:
    P: float
    """Axial force [N], compression positive."""
    V: float
    """Reaction on the support [N], positive downwards."""


@dataclass
class BeamEnd:
    """An end of a beam with a shear connection."""

    frame: str
    end: str
    """``I`` or ``J``."""
    label: str
    beam: ImportedColumn
    support: ImportedColumn
    kind: str
    """``column`` or ``girder``."""
    element: str
    """``flange`` or ``web`` of the support."""
    length: float
    """Length of the beam [mm]."""
    skew: float = 0.0
    """Angle between the beam and the normal to the face of the support [rad]."""
    forces: dict[str, EndForces] = field(default_factory=dict)


@dataclass(frozen=True)
class BeamData:
    ends: list[BeamEnd]
    cases: dict[str, ImportedCase]


@dataclass(frozen=True)
class CaseCheck:
    """The forces read for a case, to compare them with the program."""

    case: str
    ends: int
    V: float
    """Sum of the reactions of the ends [N]."""
    V_max: float
    V_at: str
    P_max: float
    P_at: str
    error: float | None
    """Largest difference between the change of moment of a beam and the area of its shears,
    as a part of V·L; None when the tables do not have what it takes."""
    error_at: str = ""

    @property
    def ok(self) -> bool:
        return self.error is not None and self.error <= BALANCE


@dataclass(frozen=True)
class BeamModel:
    """What was read from a file."""

    data: BeamData
    checks: tuple[CaseCheck, ...]
    notes: tuple[str, ...] = ()


@dataclass
class Group:
    """One connection to add: a group of equal ends, or a single one."""

    name: str
    ends: list[str]
    beam: str = ""
    support: str = ""
    beam_grade: str = ""
    support_grade: str = ""
    support_kind: str = "column_flange"
    """As in the project: ``column_flange``, ``column_web``, ``girder`` or ``hss_column``."""
    face: str = "B"
    span: float = 0.0
    title: str = ""
    """Beam and support as the file names them."""
    cases: list[dict[str, Any]] = field(default_factory=list)
    combinations: dict[str, Any] = field(default_factory=dict)
    count: int = 0
    total: int = 0
    extremes: dict[str, float] = field(default_factory=dict)
    """Largest compression ``P``, tension ``T`` and shear ``V``."""
    notes: list[str] = field(default_factory=list)
    error: str = ""


# ---------------------------------------------------------------- reading
@dataclass
class _Frame:
    name: str
    label: str
    i: str
    j: str
    a: np.ndarray
    b: np.ndarray
    section: ImportedColumn

    @property
    def length(self) -> float:
        return float(np.linalg.norm(self.b - self.a))

    @property
    def vertical(self) -> bool:
        return self.flat <= 1e-2 * self.length

    @property
    def flat(self) -> float:
        """Length in plan."""
        return float(math.hypot(*(self.b - self.a)[:2]))

    @property
    def horizontal(self) -> bool:
        return abs(self.b[2] - self.a[2]) <= MAX_SLOPE * self.flat

    @property
    def direction(self) -> np.ndarray:
        return (self.b - self.a)[:2] / self.flat


def has_beams(tables: Mapping[str, Table]) -> bool:
    """Whether the file has the forces along the beams."""
    return csi._first_table(dict(tables), *FORCES) is not None


def _is_etabs(tables: dict[str, Table]) -> bool:
    return csi._is_etabs(tables) or "Beam Object Connectivity" in tables


def _missing(names: Iterable[str]) -> ValueError:
    return ValueError(tr("faltan estas tablas en el archivo: {names}", names=", ".join(names)))


def _columns(table: Table, *names: str) -> list[str]:
    """The columns of a table by their usual names; an error names the missing ones."""
    found = [csi._column(table, *n.split("|")) for n in names]
    if None in found:
        lost = [n.split("|")[0] for n, c in zip(names, found, strict=True) if c is None]
        raise ValueError(tr("la tabla {table} no tiene las columnas {names}", table=table.name,
                            names=", ".join(lost)))
    return [c for c in found if c is not None]


def _points(table: Table, name: str, *axes: str) -> dict[str, np.ndarray]:
    key, *xyz = _columns(table, name, *axes)
    convert = [csi._converter(table, c, Kind.LENGTH) for c in xyz]
    return {str(r[key]): np.array([f(r[c]) for f, c in zip(convert, xyz, strict=True)])
            for r in table.rows}


def _sap_frames(tables: dict[str, Table]) -> dict[str, _Frame]:
    needed = ("Joint Coordinates", "Connectivity - Frame", "Frame Section Assignments")
    if missing := [t for t in needed if t not in tables]:
        raise _missing(missing)
    table = tables["Joint Coordinates"]
    axes = (("GlobalX", "GlobalY", "GlobalZ") if "GlobalX" in table.columns
            else ("XorR", "Y", "Z"))
    points = _points(table, "Joint", *axes)
    sections = _frame_sections(tables)
    name, i, j = _columns(tables["Connectivity - Frame"], "Frame", "JointI", "JointJ")
    out = {}
    for r in tables["Connectivity - Frame"].rows:
        f, a, b = str(r[name]), str(r[i]), str(r[j])
        if a in points and b in points:
            out[f] = _Frame(f, f, a, b, points[a], points[b],
                            sections.get(f, ImportedColumn(f, "", "")))
    return out


def _etabs_frames(tables: dict[str, Table]) -> dict[str, _Frame]:
    needed = ("Point Object Connectivity", "Beam Object Connectivity")
    if missing := [t for t in needed if t not in tables]:
        raise _missing(missing)
    points = _points(tables["Point Object Connectivity"], "UniqueName", "X|GlobalX",
                     "Y|GlobalY", "Z|GlobalZ")
    info = csi._etabs_column_info(tables)
    out = {}
    for kind in ("Beam", "Column", "Brace"):
        table = tables.get(f"{kind} Object Connectivity")
        if table is None:
            continue
        name, i, j = _columns(table, "UniqueName", "UniquePtI|Unique Pt I",
                              "UniquePtJ|Unique Pt J")
        story = csi._column(table, "Story")
        bay = csi._column(table, f"{kind}Bay", "Label", kind)
        for r in table.rows:
            f, a, b = str(r[name]), str(r[i]), str(r[j])
            if a not in points or b not in points:
                continue
            own = info.get(f, {})
            label = (f"{r[bay]} {r[story]}" if story and bay and r.get(bay) and r.get(story)
                     else f)
            out[f] = _Frame(f, label, a, b, points[a], points[b], ImportedColumn(
                f, own.get("section", ""), own.get("shape", ""), own.get("angle", 0.0),
                own.get("material", ""), own.get("dimensions", {})))
    return out


def _releases(tables: dict[str, Table], key: str) -> dict[str, tuple[bool, bool]] | None:
    """Ends released in M3 of each frame; None without the table."""
    for name, table in tables.items():
        if "release" not in name.lower():
            continue
        frame, i, j = (csi._column(table, n) for n in (key, "M3I", "M3J"))
        if frame and i and j:
            return {str(r[frame]): (si._plain(r.get(i)) == "yes", si._plain(r.get(j)) == "yes")
                    for r in table.rows}
    return None


@dataclass
class _Forces:
    """Forces along the beams, by frame and case: rows of station, P, V2 and M3."""

    rows: dict[str, dict[str, np.ndarray]]
    cases: dict[str, ImportedCase]
    moments: bool
    skipped: list[str]
    long: list[str]
    """Cases with many steps, of which only the last one is taken."""


def _read_forces(table: Table, key: str, wanted: set[str],
                 info: Mapping[str, tuple[str, LoadType | None]], seismic: set[str]) -> _Forces:
    frame, station, output, p, v = _columns(table, key, "Station", "OutputCase", "P", "V2")
    m = csi._column(table, "M3")
    kind, step = csi._column(table, "CaseType"), csi._column(table, "StepType")
    number = csi._column(table, "StepNumber", "StepNum")
    convert = [csi._converter(table, station, Kind.LENGTH), csi._converter(table, p, Kind.FORCE),
               csi._converter(table, v, Kind.FORCE)]
    if m is not None:
        convert.append(csi._converter(table, m, Kind.MOMENT))
    cols = [station, p, v, *([m] if m is not None else [])]
    steps = si._steps(table)
    rows: dict[str, dict[str, list[list[float]]]] = {}
    cases: dict[str, ImportedCase] = {}
    last: dict[tuple[str, str], float] = {}
    skipped: dict[str, None] = {}
    long: dict[str, None] = {}
    for n, r in enumerate(table.rows):
        f = str(r[frame])
        if f not in wanted:
            continue
        name = str(r[output] or "")
        at = str(r.get(step) or "") if step else ""
        if n in steps:
            label = f"{name} ({steps[n][1]})"
        elif si._plain(at) == "stepbystep":
            label = name
            now = float(r.get(number) or 0.0) if number else 0.0
            if now > last.get((f, name), -math.inf):
                last[(f, name)] = now
                rows.setdefault(f, {}).pop(label, None)
            elif now < last[(f, name)]:
                continue
            if now > 1:
                long[name] = None
        elif at in ("", "Max", "Min"):
            label = f"{name} ({at})" if at else name
        else:
            skipped[f"{name} ({at})"] = None
            continue
        if label not in cases:
            case_type = str(r.get(kind) or "") if kind else ""
            design, load_type = info.get(name, ("", None))
            cases[label] = ImportedCase(
                label, name, case_type,
                CaseKind.ENVELOPE if at in ("Max", "Min") else CaseKind.COMBINATION
                if si._plain(case_type) == "combination" else CaseKind.LOAD_CASE,
                load_type, design, name in seismic)
        rows.setdefault(f, {}).setdefault(label, []).append(
            [c(r[k]) for c, k in zip(convert, cols, strict=True)])
    out = {}
    for f, by_case in rows.items():
        out[f] = {}
        for label, values in by_case.items():
            a = np.array(values)
            a = a[np.argsort(a[:, 0], kind="stable")]
            out[f][label] = a if m is not None else np.column_stack([a, np.zeros(len(a))])
    return _Forces(out, cases, m is not None, list(skipped), list(long))


class _Supports:
    """The frames where a point of the model arrives."""

    def __init__(self, frames: dict[str, _Frame]) -> None:
        self.frames = [f for f in frames.values() if f.length > 0.0]
        self.a = np.array([f.a for f in self.frames])
        self.d = np.array([f.b for f in self.frames]) - self.a
        self.L2 = (self.d ** 2).sum(axis=1)

    def at(self, point: np.ndarray) -> list[tuple[_Frame, float]]:
        """Frames that touch ``point``, with its position along each one (0 to 1)."""
        t = np.clip(((point - self.a) * self.d).sum(axis=1) / self.L2, 0.0, 1.0)
        gap = np.linalg.norm(self.a + t[:, None] * self.d - point, axis=1)
        return [(self.frames[i], float(t[i])) for i in np.nonzero(gap <= TOUCH)[0]]


def _support(beam: _Frame, point: np.ndarray, supports: _Supports,
             ) -> tuple[_Frame, str, str, float] | None:
    """Support of an end: frame, column or girder, flange or web, and skew."""
    here = [(f, t) for f, t in supports.at(point) if f is not beam]
    direction = beam.direction
    columns = [(f, t) for f, t in here if f.vertical]
    if columns:
        # a column that goes on, or else the one below: that of the end of the lower storey
        def order(item: tuple[_Frame, float]) -> tuple[int, str]:
            f, t = item
            top = t >= 0.5 if f.b[2] > f.a[2] else t < 0.5
            return (0 if 0.01 < t < 0.99 else 1 if top else 2), f.name

        column = min(columns, key=order)[0]
        a = math.radians(column.section.angle)
        along = abs(direction[0] * math.cos(a) + direction[1] * math.sin(a))
        skew = math.acos(min(max(along, math.sqrt(max(1.0 - along ** 2, 0.0))), 1.0))
        return column, "column", _support_element(tuple(direction), column.section), skew
    crossing = []
    for f, t in here:
        if not f.horizontal:
            continue
        cos = min(abs(float(direction @ f.direction)), 1.0)
        if math.acos(cos) >= MIN_ANGLE:
            crossing.append((f, t, cos))
    if not crossing:
        return None

    def goes_on(item: tuple[_Frame, float, float]) -> bool:
        f, t, _ = item
        return 0.001 < t < 0.999 or any(
            g is not f and abs(float(f.direction @ g.direction)) > math.cos(MIN_ANGLE)
            for g, *_ in crossing)

    girder, _, cos = min(crossing, key=lambda c: (not goes_on(c), c[2], c[0].name))
    return girder, "girder", "web", math.asin(cos)


def read_beams(source: str | Path | dict[str, Table]) -> BeamModel:
    """Ends of beams with a shear connection of a file exported by ETABS or SAP2000."""
    tables = source if isinstance(source, dict) else read_tables(source)
    table = csi._first_table(tables, *FORCES)
    etabs = _is_etabs(tables)
    if table is None:
        raise _missing(["Element Forces - Beams" if etabs else "Element Forces - Frames"])
    try:
        frames = _etabs_frames(tables) if etabs else _sap_frames(tables)
        if etabs:
            info, _, seismic = csi._etabs_cases(tables)
        else:
            info, seismic = csi._cases(tables), csi._seismic_cases(tables)
    except KeyError as exc:
        raise ValueError(tr("falta la columna {name} en las tablas", name=exc)) from exc
    key = "UniqueName" if etabs else "Frame"
    beams = {n: f for n, f in frames.items() if f.length > 0.0 and f.horizontal}
    forces = _read_forces(table, key, set(beams), info, seismic)
    releases = _releases(tables, key)
    supports = _Supports(frames)
    lost: dict[str, list[str]] = {k: [] for k in ("moment", "support", "forces", "turned")}
    ends = []
    for name in sorted(beams, key=csi._natural):
        beam = beams[name]
        by_case = forces.rows.get(name)
        if not by_case:
            lost["forces"].append(beam.label)
            continue
        down = math.cos(math.radians(beam.section.angle))
        if abs(down) < 0.9998:  # its V2 is not vertical
            lost["turned"].append(beam.label)
            continue
        stations = next(iter(by_case.values()))[:, 0]
        for n, end in enumerate(("I", "J")):
            label = f"{beam.label}-{end}"
            pinned = (releases.get(name, (False, False))[n] if releases is not None
                      else _no_moment(by_case, beam.length, n) if forces.moments else True)
            if not pinned:
                lost["moment"].append(label)
                continue
            found = _support(beam, beam.b if n else beam.a, supports)
            if found is None:
                lost["support"].append(label)
                continue
            far = beam.length - stations[-1] if n else stations[0]
            if far > 0.25 * beam.length:
                lost["forces"].append(label)
                continue
            frame, kind, element, skew = found
            sign = math.copysign(1.0, down) * (1.0 if n else -1.0)
            ends.append(BeamEnd(name, end, label, beam.section, frame.section, kind, element,
                                beam.length, skew, {
                                    c: EndForces(-a[-n, 1], sign * a[-n, 2])
                                    for c, a in by_case.items()}))
    notes = _notes(lost, releases is not None, forces)
    if not ends:
        notes.insert(0, tr("No hay extremos de viga articulados que lleguen a una columna o a "
                           "otra viga."))
    data = BeamData(ends, forces.cases)
    return BeamModel(data, _checks(data, forces, beams), tuple(notes))


def _no_moment(by_case: dict[str, np.ndarray], length: float, n: int) -> bool:
    """Whether an end has no moment in any case."""
    return all(abs(a[-n, 3]) <= NO_MOMENT * max(np.abs(a[:, 2]).max() * length, 1e3)
               for a in by_case.values())


def _notes(lost: dict[str, list[str]], releases: bool, forces: _Forces) -> list[str]:
    out = []
    if not releases:
        out.append(tr("Falta la tabla de extremos liberados (Frame Releases): se toman los "
                      "extremos sin momento en todos los casos.") if forces.moments else
                   tr("Faltan la tabla de extremos liberados (Frame Releases) y la columna M3: "
                      "se toman todos los extremos de viga."))
    if lost["moment"]:
        out.append(tr("Extremos con momento, no son de corte simple y no se importan: {n}.",
                      n=len(lost["moment"])))
    for key, text in (
            ("support", "Extremos que no llegan a una columna ni a otra viga, no se importan: "
                        "{names}."),
            ("forces", "Vigas o extremos sin fuerzas en las tablas, no se importan: {names}."),
            ("turned", "Vigas con los ejes locales girados, no se importan: {names}.")):
        if lost[key]:
            out.append(tr(text, names=si._short(lost[key])))
    if forces.skipped:
        out.append(tr("Casos sin un juego único de fuerzas, no se importan: {names}.",
                      names=si._short(sorted(forces.skipped))))
    if forces.long:
        out.append(tr("Casos con muchos pasos, se usa solo el último: {names}.",
                      names=si._short(sorted(forces.long))))
    cases = forces.cases.values()
    if any(si._spectrum(c) and si._load_type(c) is not None for c in cases):
        out.append(tr("Los espectros de respuesta entran como dos casos E con sus valores "
                      "máximos: con la axial de compresión y con la de tracción."))
    bare = [c.name for c in cases if c.kind is CaseKind.LOAD_CASE and c.load_type is None]
    if bare:
        out.append(tr("Casos sin un tipo de carga que se pueda combinar, no entran como "
                      "casos: {names}.", names=si._short(bare)))
    return out


def _checks(data: BeamData, forces: _Forces, beams: dict[str, _Frame]) -> tuple[CaseCheck, ...]:
    out = []
    used = list(dict.fromkeys(e.frame for e in data.ends))
    for name, case in data.cases.items():
        ends = [e for e in data.ends if name in e.forces]
        if not ends:
            continue
        V = max(ends, key=lambda e: abs(e.forces[name].V))
        P = max(ends, key=lambda e: abs(e.forces[name].P))
        error, where = None, ""
        if forces.moments and case.kind is not CaseKind.ENVELOPE and not si._spectrum(case):
            for f in used:
                a = forces.rows[f].get(name)
                if a is None or len(a) < 3:
                    continue
                scale = np.abs(a[:, 2]).max() * beams[f].length
                area = float((np.diff(a[:, 0]) * (a[1:, 2] + a[:-1, 2])).sum() / 2.0)
                own = (abs(a[-1, 3] - a[0, 3] + area) / scale) if scale > 1e4 else 0.0
                if error is None or own > error:
                    error, where = own, beams[f].label
        out.append(CaseCheck(name, len(ends), sum(e.forces[name].V for e in ends),
                             V.forces[name].V, V.label, P.forces[name].P, P.label, error, where))
    return tuple(out)


# ---------------------------------------------------------------- loads
def _case(name: str, kind: str, P: float, V: float, units: UnitSystem) -> dict[str, Any]:
    out: dict[str, Any] = {"name": name, "type": kind, "V": convert_text(f"{V:.10g} N", units)}
    if abs(P) > 1.0:  # rounding of the analysis
        out["P"] = convert_text(f"{P:.10g} N", units)
    return out


def _loads(model: BeamModel, end: BeamEnd, source: str, chosen: set[str], method: str,
           units: UnitSystem) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Cases of an end and, when they come factored, a combination for each one."""
    info = model.data.cases
    names = [n for n in case_names(model, source) if n in chosen and n in end.forces]
    if source == CASES:
        cases = []
        for n in names:
            f, kind = end.forces[n], si._load_type(info[n]).value
            if si._spectrum(info[n]) and abs(f.P) > 1.0:  # sizes without sign
                cases += [_case(tr("{name} (compresión)", name=info[n].output_case), kind,
                                abs(f.P), abs(f.V), units),
                          _case(tr("{name} (tracción)", name=info[n].output_case), kind,
                                -abs(f.P), abs(f.V), units)]
            else:
                cases.append(_case(n, kind, f.P, f.V, units))
        return cases, []
    sets: list[tuple[str, float, float, bool]] = []
    for n in names:
        case, f = info[n], end.forces[n]
        if case.kind is CaseKind.COMBINATION:
            sets.append((n, f.P, f.V, case.seismic))
            continue
        # the extremes do not happen together: each axial force with each shear
        g = end.forces.get(f"{case.output_case} (Min)", f)
        for p_name, P in (("P máx", max(f.P, g.P)), ("P mín", min(f.P, g.P))):
            for v_name, V in (("V máx", max(f.V, g.V)), ("V mín", min(f.V, g.V))):
                sets.append((f"{case.output_case} ({tr(p_name)}, {tr(v_name)})", P, V,
                             case.seismic))
    cases = [_case(n, "D", P, V, units) for n, P, V, _ in sets]
    custom = [{"name": n, "method": method, "factors": {n: 1.0},
               **({"seismic": True} if seismic else {})} for n, _, _, seismic in sets]
    return cases, custom


# ---------------------------------------------------------------- groups
def groups(model: BeamModel, *, source: str = CASES, chosen: Iterable[str] | None = None,
           method: str = "LRFD", separate: bool = False, reduce: bool = True,
           options: Mapping[str, Any] | None = None, units: UnitSystem) -> list[Group]:
    """The connections that a file gives, one per group of equal ends or, with
    ``separate``, one per end. The options are those of
    :func:`openfemconex.support_import.bases`."""
    chosen = set(case_names(model, source) if chosen is None else chosen)
    found: dict[tuple, list[BeamEnd]] = {}
    for e in model.data.ends:
        key = (e.beam.section, e.beam.material, e.support.section, e.support.material, e.kind,
               e.element, round(math.degrees(e.skew)) if e.skew > SQUARE else 0)
        found.setdefault((*key, e.label) if separate else key, []).append(e)
    names: dict[str, int] = {}
    out = []
    for ends in found.values():
        first = ends[0]
        name = f"VC-{first.label}" if separate else "VC-{}-{}{}".format(
            first.beam.section, first.support.section,
            "" if first.kind == "girder" else " " + (
                tr("ala") if first.element == "flange" else tr("alma")))
        names[name] = names.get(name, 0) + 1
        if names[name] > 1:
            name = f"{name} ({names[name]})"
        out.append(_group(model, Group(name, [e.label for e in ends]), ends, source, chosen,
                          method, dict(options or {}), units, reduce))
    return out


def _sections(group: Group, end: BeamEnd) -> None:
    """Beam and support in the terms of the project; ``error`` when they cannot be used."""
    def steel(frame: ImportedColumn, types: tuple[str, ...], role: str) -> tuple[str, str]:
        label, grade, _ = si._column(frame)
        if not isinstance(label, str) or aisc_shapes().get(label).type not in types:
            raise ValueError(tr("{role} {name} ({shape}) no es un perfil del catálogo AISC que "
                                "esta conexión pueda usar", role=role,
                                name=frame.section or "—", shape=frame.shape or "—"))
        if not grade:
            grade = si._usual_steel(label)
            group.notes.append(tr("Material {name} desconocido: se usa {grade}.",
                                  name=frame.material or "—", grade=grade))
        return label, grade

    wide = ("W", "M", "S", "HP")
    group.beam, group.beam_grade = steel(end.beam, wide, tr("la viga"))
    group.support, group.support_grade = steel(
        end.support, wide if end.kind == "girder" else (*wide, "HSS"),
        tr("la viga principal") if end.kind == "girder" else tr("la columna"))
    if aisc_shapes().get(group.support).type == "HSS":
        if aisc_shapes().get(group.support).properties["OD"]:
            raise ValueError(tr("la columna {name} es redonda: esta conexión usa HSS "
                                "rectangulares", name=group.support))
        group.support_kind = "hss_column"
        group.face = "B" if end.element == "flange" else "H"
        group.notes.append(tr("Escriba la axial y el momento de la columna HSS (Nc y Mc): no se "
                              "importan."))
    else:
        group.support_kind = "girder" if end.kind == "girder" else f"column_{end.element}"


def _group(model: BeamModel, group: Group, ends: list[BeamEnd], source: str, chosen: set[str],
           method: str, options: dict[str, Any], units: UnitSystem, reduce: bool) -> Group:
    first = ends[0]
    group.title = f"{first.beam.section or '—'} / {first.support.section or '—'}"
    places, custom = {}, {}
    try:
        _sections(group, first)
        for e in ends:
            cases, own = _loads(model, e, source, chosen, method, units)
            if cases:
                places[e.label], custom[e.label] = cases, own
        if not places:
            raise ValueError(tr("ninguno de los casos elegidos tiene fuerzas en estos extremos"))
        options = {k: v for k, v in options.items() if k != "custom" and v is not None}
        options["include_code"] = source == CASES
        if source == COMBINATIONS:
            options["methods"] = [method]
        group.cases, group.combinations = merge_places(
            places, options, shear_tab_project.METHODS, custom)
        combos = load_combinations(group.cases, group.combinations, shear_tab_project.METHODS)
    except ValueError as exc:
        group.error = str(exc)
        return group
    group.total = len(combos)
    if reduce and len(places) > 1:
        kept = _covering(_totals(group.cases, combos), combos)
        names = {combos[i].name for i in kept}
        own = [c for c in group.combinations["custom"] if c["name"] in names]
        used = {n for c in own for n in c["factors"]}
        group.combinations["custom"] = own
        group.cases = [c for c in group.cases if c["name"] in used]
        combos = [combos[i] for i in kept]
    group.count = len(combos)
    totals = _totals(group.cases, combos)
    P, V = totals[:, 0], totals[:, 1]
    group.extremes = {"P": float(max(P.max(), 0.0)), "T": float(max(-P.min(), 0.0)),
                      "V": float(np.abs(V).max())}
    worst = max(ends, key=lambda e: max((abs(f.V) for n, f in e.forces.items()
                                         if n in chosen), default=0.0))
    group.span = worst.length
    spans = [e.length for e in ends]
    if max(spans) - min(spans) > 0.05 * max(spans):
        group.notes.append(tr("Luces de {a} a {b}: se usa la del extremo con más cortante.",
                              a=convert_text(f"{min(spans):.6g} mm", units),
                              b=convert_text(f"{max(spans):.6g} mm", units)))
    if first.skew > SQUARE:
        group.notes.append(tr("La viga llega esviada {angle}° y esta conexión es a escuadra.",
                              angle=round(math.degrees(first.skew))))
    if V.min() < -1000.0:
        group.notes.append(tr("Hay combinaciones que levantan la viga."))
    if source == CASES and options.get("SDS") is None and any(
            c["type"] == "E" for c in group.cases):
        group.notes.append(tr("Sin S_DS los casos E no entran en las combinaciones."))
    return group


def _totals(cases: list[dict[str, Any]], combos) -> np.ndarray:
    """Factored P and V of each combination, a row for each one."""
    values = {c["name"]: [parse(c.get(k) or "0 N", Kind.FORCE) for k in ("P", "V")]
              for c in cases}
    return np.array([[sum(f * values[n][k] for n, f in combo.factors.items()) for k in (0, 1)]
                     for combo in combos])


def _covering(totals: np.ndarray, combos) -> list[int]:
    """Combinations that can govern, whatever the connection is: one is left out when others
    have the same or more shear in its direction, one of them with the same axial force or
    more and another with the same or less. Methods and seismic ones are not mixed."""
    totals = np.round(totals, 0)
    kinds: dict[tuple, dict[tuple, int]] = {}
    for i, (c, (P, V)) in enumerate(zip(combos, totals, strict=True)):
        kind = (c.method, c.seismic, c.overstrength, c.allowable_increase, V < 0)
        kinds.setdefault(kind, {}).setdefault((P, abs(V)), i)
    kept = []
    for points in kinds.values():
        rows = np.array(list(points))
        for n, i in enumerate(points.values()):
            above = rows[:, 1] >= rows[n, 1]
            above[n] = False
            P = rows[above, 0]
            if not (P.size and P.max() >= rows[n, 0] >= P.min()):
                kept.append(i)
    return sorted(kept)


# ---------------------------------------------------------------- connection of a group
def connection_of(group: Group, pattern: Mapping[str, Any], units: UnitSystem, *,
                  fit: bool = True) -> dict[str, Any]:
    """Entry of the project: the ``pattern`` connection with the sections and loads of
    ``group``. With ``fit`` the rows of bolts follow the depth of the beam, and a beam on a
    girder is coped to clear its flange."""
    out = copy.deepcopy(dict(pattern))
    before = str(out.get("beam") or "")
    out.update(name=group.name, beam=group.beam, beam_grade=group.beam_grade,
               support=group.support, support_grade=group.support_grade,
               support_kind=group.support_kind, cases=copy.deepcopy(group.cases),
               combinations=copy.deepcopy(group.combinations))
    if group.support_kind == "hss_column":
        out["hss_face"] = group.face
        shear_tab_project.fill_angle_weld(out)
    else:
        out.pop("hss_face", None)
    out["rotation"] = {**(out.get("rotation") or {}),
                       "span": convert_text(f"{group.span:.6g} mm", units)}
    if fit:
        _fit(out, before, units)
    return out


def _fit(data: dict[str, Any], before: str, units: UnitSystem) -> None:
    """Cope and rows of bolts for the new sections."""
    step = INCH / 8.0 if units.length == "in" else 5.0

    def length(block: Mapping[str, Any], key: str, default: float = 0.0) -> float:
        text = str(block.get(key) or "").strip()
        return parse(text, Kind.LENGTH, units) if text else default

    def up(value: float) -> float:
        return math.ceil(value / step - 1e-6) * step

    def text(value: float) -> str:
        return convert_text(f"{value:.6g} mm", units)

    shape, sup = (aisc_shapes().get(data[k]).properties for k in ("beam", "support"))
    end = data["beam_end"] = dict(data.get("beam_end") or {})
    offset = length(end, "top_offset")
    end["cope"] = None
    top = bottom = 0.0
    if data["support_kind"] == "girder" and sup["kdes"] > offset:
        setback = (length(data.get("plate") or {}, "thickness")
                   if data.get("configuration") == "end_plate"
                   else length(end, "setback", 0.5 * INCH))
        top = up(sup["kdes"] - offset)
        low = shape["d"] + offset - (sup["d"] - sup["kdes"])
        bottom = up(low) if low > 0.0 else 0.0
        end["cope"] = {"length": text(up((sup["bf"] - sup["tw"]) / 2 - setback + 0.5 * INCH)),
                       "top": text(top), "bottom": text(bottom) if bottom else ""}
    block = ROWS.get(data.get("configuration") or "conventional")
    piece, bolts = data.get(block or "") or {}, dict(data.get("bolts") or {})
    if not piece or not bolts.get("rows"):
        return
    spacing, lev = length(bolts, "spacing", 3 * INCH), length(piece, "lev")
    first = top or shape["kdes"]
    room = shape["d"] - (bottom or shape["kdes"]) - first
    try:
        grow = shape["d"] - aisc_shapes().get(before).properties["d"]
    except Exception:
        grow = 0.0
    rows = int(bolts["rows"]) + round(grow / spacing)
    half = (shape["d"] - 2 * shape["kdes"]) / 2.0  # Manual: at least half the straight web
    rows = max(rows, math.ceil((half - 2 * lev) / spacing) + 1, 2)
    while rows > 2 and (rows - 1) * spacing + 2 * lev > room:
        rows -= 1
    rows = min(rows, 12)
    size = (rows - 1) * spacing + 2 * lev
    at = length(bolts, "top")
    if not first + lev <= at <= first + room - size + lev:
        at = min(up(first + lev), max(first + room - size, first) + lev)
    bolts.update(rows=rows, top=text(at))
    data["bolts"] = bolts
    data[block] = {**piece, "length": text(size)}
