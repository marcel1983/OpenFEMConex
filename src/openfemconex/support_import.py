# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Base plates from the tables that ETABS and SAP2000 export to Excel.

OpenConex reads the tables (:mod:`openconex.io.csi`): the joints with a support, their
reactions and the column that stands on each one. Here the bases with the same column and
the same kind of support make one group, and each group gives one base plate: the plate,
concrete and anchors of a base plate that serves as a model, with the imported column and
the loads of all its joints, combined joint by joint.

The reaction is what the foundation does to the column; the load on the plate is the
opposite. So P is the vertical reaction (compression positive) and the shears and moments
change sign. The forces go in the local axes of the column: V and M along axis 2 (the
depth of a W shape), V_weak and M_weak along axis 3.

No Qt here; the preview is :mod:`openfemconex.gui.import_dialog`.
"""

from __future__ import annotations

import copy
import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np
from openconex.core.loads import Forces, LoadType
from openconex.core.shapes import ShapeDatabaseError, aisc_shapes
from openconex.io.csi import (
    CaseKind,
    CsiImport,
    ImportedCase,
    ImportedColumn,
    Support,
    Table,
    import_supports,
    read_tables,
)
from openconex.io.csi_projects import column_input
from openconex.units import Kind, UnitSystem, parse

from openfemconex.extras import KEY
from openfemconex.i18n import tr
from openfemconex.load_cases import load_combinations, merge_places
from openfemconex.units import convert_text

__all__ = ["CASES", "COMBINATIONS", "Base", "CaseSum", "Model", "bases", "case_names", "fits",
           "project_of", "read_model", "reaction_sums"]

CASES = "cases"
"""Load cases without factors: the program forms the ASCE 7 combinations."""
COMBINATIONS = "combinations"
"""Combinations of the analysis program, already factored."""

MAX_STEPS = 24
"""A case with more steps than these (a time history) keeps only the last one."""
TOLERANCE = 0.005
"""Difference allowed between the sum of the joints and the reaction of the model."""

NEEDS_SDS = ("hay casos E: escriba S_DS para formar las combinaciones sísmicas (con 0 se omite el "
             "efecto vertical)")
"""A base plate with seismic cases is not valid without S_DS."""

NOT_IMPORTED = ("braces", "brace_system", "brace_curves", "column", "column_tilt_x",
                "column_tilt_y")
"""Additions of the model base that depend on its own column or loads."""

_UNITS = {"n": "N", "kn": "kN", "kgf": "kgf", "tonf": "tf", "lb": "lbf", "kip": "kip"}


@dataclass(frozen=True)
class CaseSum:
    """Sum of the reactions of a case [N], in the global axes X, Y, Z."""

    case: str
    joints: tuple[float, float, float]
    """Every joint with a support."""
    model: tuple[float, float, float] | None
    """Table Base Reactions of the model; None when the file does not have it."""

    @property
    def ok(self) -> bool:
        if self.model is None:
            return False
        scale = max(*(abs(v) for v in self.model), *(abs(v) for v in self.joints), 1.0)
        return all(abs(a - b) <= max(TOLERANCE * scale, 100.0)
                   for a, b in zip(self.joints, self.model, strict=True))


@dataclass(frozen=True)
class Model:
    """What was read from a file."""

    data: CsiImport
    sums: tuple[CaseSum, ...]
    notes: tuple[str, ...] = ()

    @property
    def seismic(self) -> bool:
        return any(c.load_type is LoadType.SEISMIC for c in self.data.cases.values())


@dataclass
class Base:
    """One base plate to add: a group of equal bases, or a single one."""

    name: str
    joints: list[str]
    section: str
    fixed: bool
    column: Any = None
    """Designation or custom section, as in the project; None when it cannot be used."""
    grade: str = ""
    dims: tuple[float, float] = (0.0, 0.0)
    """Depth and width of the column [mm]."""
    cases: list[dict[str, Any]] = field(default_factory=list)
    combinations: dict[str, Any] = field(default_factory=dict)
    count: int = 0
    """Combinations."""
    total: int = 0
    """Combinations before leaving out those that cannot govern."""
    extremes: dict[str, float] = field(default_factory=dict)
    """Largest compression ``P``, largest tension ``T``, shear ``V`` and moment ``M``."""
    notes: list[str] = field(default_factory=list)
    error: str = ""


# ---------------------------------------------------------------- reading
def _plain(text: Any) -> str:
    return "".join(str(text or "").lower().split())


def _key(table: Table, *names: str) -> str | None:
    found = {_plain(c): c for c in table.columns}
    return next((found[_plain(n)] for n in names if _plain(n) in found), None)


def _steps(table: Table) -> dict[int, tuple[str, int]]:
    """Case and step (from 1) of each row of a case with several steps, by row index."""
    output, kind = _key(table, "OutputCase"), _key(table, "StepType")
    number = _key(table, "StepNumber", "StepNum")
    if output is None or kind is None or number is None:
        return {}
    values: dict[str, set[float]] = {}
    rows: dict[int, tuple[str, float]] = {}
    for i, row in enumerate(table.rows):
        if _plain(row.get(kind)) != "stepbystep":
            continue
        try:
            step = float(row.get(number) or 0.0)
        except (TypeError, ValueError):
            continue
        name = str(row.get(output) or "")
        values.setdefault(name, set()).add(step)
        rows[i] = (name, step)
    order = {name: {s: n for n, s in enumerate(sorted(steps), start=1)}
             for name, steps in values.items() if 1 < len(steps) <= MAX_STEPS}
    return {i: (name, order[name][step]) for i, (name, step) in rows.items() if name in order}


def _read(tables: dict[str, Table]) -> CsiImport:
    """The supports, with every step of the cases with a few of them (the directions and
    eccentricities of a seismic case of ETABS) as a case of its own."""
    reactions = tables.get("Joint Reactions")
    steps = _steps(reactions) if reactions is not None else {}
    if reactions is None or not steps:
        return import_supports(tables)

    def only(rows: list[dict[str, Any]]) -> dict[str, Table]:
        return {**tables, "Joint Reactions": Table(reactions.name, reactions.columns,
                                                   reactions.units, rows)}

    base = import_supports(only([r for i, r in enumerate(reactions.rows) if i not in steps]))
    cases = dict(base.cases)
    forces = {s.joint: dict(s.forces) for s in base.supports}
    for step in range(1, max(n for _, n in steps.values()) + 1):
        part = import_supports(only([reactions.rows[i] for i, (_, n) in steps.items()
                                     if n == step]))
        for name, case in part.cases.items():
            cases[f"{name} ({step})"] = replace(case, name=f"{name} ({step})")
        for s in part.supports:
            forces[s.joint].update({f"{k} ({step})": v for k, v in s.forces.items()})
    return CsiImport([replace(s, forces=forces[s.joint]) for s in base.supports], cases,
                     base.warnings)


def _spectrum(case: ImportedCase) -> bool:
    """A response spectrum: its Max has the size of each force, without sign."""
    return "respspec" in _plain(case.case_type) or "responsespectrum" in _plain(case.case_type)


def _load_type(case: ImportedCase) -> LoadType | None:
    """Type of a load case that can be combined; None for anything else."""
    if case.kind is CaseKind.LOAD_CASE:
        return case.load_type
    if case.kind is CaseKind.ENVELOPE and _spectrum(case) and case.name.endswith("(Max)"):
        return LoadType.SEISMIC
    return None


def _global(support: Support, forces: Forces) -> tuple[float, float, float]:
    angle = math.radians(support.column.angle if support.column is not None else 0.0)
    c, s = math.cos(angle), math.sin(angle)
    return forces.V2 * c - forces.V3 * s, forces.V2 * s + forces.V3 * c, forces.P


def _force_factor(table: Table, column: str) -> float:
    unit = _UNITS.get(_plain(table.unit(column)))
    if unit is None:
        raise ValueError(tr("la tabla {table} usa una unidad desconocida: {unit}",
                            table=table.name, unit=table.unit(column) or "—"))
    return parse(f"1 {unit}", Kind.FORCE)


def reaction_sums(tables: Mapping[str, Table], data: CsiImport) -> tuple[CaseSum, ...]:
    """Sum of the reactions of each case, with that of the table Base Reactions."""
    model: dict[str, tuple[float, float, float]] = {}
    table = next((t for n, t in tables.items() if _plain(n) == "basereactions"), None)
    if table is not None:
        output, step = _key(table, "OutputCase"), _key(table, "StepType")
        columns = [_key(table, f"GlobalF{a}", f"F{a}") for a in "XYZ"]
        if output is not None and None not in columns:
            factors = [_force_factor(table, c) for c in columns]
            steps = _steps(table)
            for i, row in enumerate(table.rows):
                name = str(row.get(output) or "")
                if i in steps:
                    name = f"{name} ({steps[i][1]})"
                elif step is not None and row.get(step):
                    continue
                values = [float(row.get(c) or 0.0) * f
                          for c, f in zip(columns, factors, strict=True)]
                model[name] = (values[0], values[1], values[2])
    out = []
    for name, case in data.cases.items():
        if case.kind is CaseKind.ENVELOPE:  # the extremes of the joints do not add up
            continue
        total = [0.0, 0.0, 0.0]
        for s in data.supports:
            if name in s.forces:
                total = [a + b for a, b in zip(total, _global(s, s.forces[name]), strict=True)]
        out.append(CaseSum(name, (total[0], total[1], total[2]), model.get(name)))
    return tuple(out)


def _note(text: str) -> str:
    """A warning of the reader of OpenConex in the language of the interface."""
    if text.startswith("joint ") and "several columns, using frame " in text:
        joint = text.removeprefix("joint ").split(":", 1)[0]
        return tr("Nodo {joint}: llegan varias columnas; se usa la barra {frame}.",
                  joint=joint, frame=text.rsplit(" ", 1)[-1])
    if text.startswith("no '"):
        return tr("Falta la tabla {table}: no se sabe qué columna llega a cada apoyo.",
                  table=text.split("'")[1])
    if text.startswith("output cases skipped"):
        return tr("Casos sin un juego único de fuerzas, no se importan: {names}.",
                  names=text.split(": ", 1)[1])
    if text.startswith("Step By Step"):
        return tr("Casos con muchos pasos, se usa solo el último: {names}.",
                  names=text.split(": ", 1)[1])
    return text


def read_model(source: str | Path | dict[str, Table]) -> Model:
    """Supports, columns and reactions of a file exported by ETABS or SAP2000."""
    tables = source if isinstance(source, dict) else read_tables(source)
    if not tables:
        raise ValueError(tr("el archivo no tiene tablas de ETABS ni de SAP2000: expórtelas "
                            "desde el programa a Excel, con sus títulos y unidades"))
    try:
        data = _read(tables)
    except KeyError as exc:
        raise ValueError(tr("falta la columna {name} en las tablas", name=exc)) from exc
    except ValueError as exc:
        text = str(exc)
        if text.startswith("missing tables: "):
            raise ValueError(tr("faltan estas tablas en el archivo: {names}",
                                names=text.removeprefix("missing tables: "))) from exc
        raise
    notes = [_note(w) for w in data.warnings]
    if any(_spectrum(c) and _load_type(c) is not None for c in data.cases.values()):
        notes.append(tr("Los espectros de respuesta entran como un caso E con sus valores "
                        "máximos, en los dos sentidos."))
    bare_cases = [c.name for c in data.cases.values()
                  if c.kind is CaseKind.LOAD_CASE and c.load_type is None]
    if bare_cases:
        notes.append(tr("Casos sin un tipo de carga que se pueda combinar, no entran como "
                        "casos: {names}.", names=_short(bare_cases)))
    bare = [s.joint for s in data.supports if s.column is None]
    if bare:
        notes.append(tr("Apoyos sin columna, no se importan: {names}.", names=_short(bare)))
    return Model(data, reaction_sums(tables, data), tuple(notes))


def _short(names: list[str], limit: int = 12) -> str:
    more = len(names) - limit
    return ", ".join(names[:limit]) + (f" (+{more})" if more > 0 else "")


# ---------------------------------------------------------------- loads
def case_names(model: Model, source: str) -> list[str]:
    """Cases or combinations of the file that can be imported; an envelope, by its Max."""
    cases = model.data.cases.values()
    if source == CASES:
        return [c.name for c in cases if _load_type(c) is not None]
    return [c.name for c in cases if c.kind is CaseKind.COMBINATION
            or (c.kind is CaseKind.ENVELOPE and _plain(c.case_type) == "combination"
                and c.name.endswith("(Max)"))]  # its Min goes with it


def _case(name: str, kind: str, f: Forces, units: UnitSystem) -> dict[str, Any]:
    """The load on the plate: P as it is and the others with the opposite sign."""
    out: dict[str, Any] = {"name": name, "type": kind}
    for key, value, unit in (("P", f.P, "N"), ("V", -f.V2, "N"), ("M", -f.M3, "N*mm"),
                             ("V_weak", -f.V3, "N"), ("M_weak", -f.M2, "N*mm")):
        if abs(value) > (1.0 if unit == "N" else 1000.0):  # rounding of the analysis
            out[key] = convert_text(f"{value:.10g} {unit}", units)
    if len(out) == 2:
        out["P"] = convert_text("0 N", units)
    return out


def _larger(a: Forces, b: Forces, P: float) -> Forces:
    """The largest size of each force of an envelope, with one of its axial forces."""
    def pick(key: str) -> float:
        return max(getattr(a, key), getattr(b, key), key=abs)

    return Forces(P=P, V2=pick("V2"), V3=pick("V3"), M2=pick("M2"), M3=pick("M3"),
                  T=pick("T"))


def _loads(model: Model, support: Support, source: str, chosen: set[str], method: str,
           units: UnitSystem) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Cases of a joint and, when they come factored, a combination for each one."""
    info = model.data.cases
    names = [n for n in case_names(model, source) if n in chosen and n in support.forces]
    if source == CASES:
        return [_case(n, _load_type(info[n]).value, support.forces[n], units)
                for n in names], []
    sets: list[tuple[str, Forces, bool]] = []
    for n in names:
        case = info[n]
        if case.kind is CaseKind.COMBINATION:
            sets.append((n, support.forces[n], case.seismic))
        else:
            # the extremes do not happen together: each axial force with the largest of
            # the other forces is on the safe side
            top = support.forces[n]
            bottom = support.forces.get(f"{case.output_case} (Min)", top)
            sets += [(tr("{name} (P máx)", name=case.output_case),
                      _larger(top, bottom, top.P), case.seismic),
                     (tr("{name} (P mín)", name=case.output_case),
                      _larger(top, bottom, bottom.P), case.seismic)]
    cases = [_case(n, "D", f, units) for n, f, _ in sets]
    custom = [{"name": n, "method": method, "factors": {n: 1.0},
               **({"seismic": True} if seismic else {})} for n, _, seismic in sets]
    return cases, custom


def _column(column: ImportedColumn) -> tuple[Any, str, tuple[float, float]]:
    """Column of the project (None when it is not a steel column this program can use), its
    steel ("" when it is not known) and its depth and width."""
    if "concrete" in column.shape.lower():
        return None, "", (0.0, 0.0)
    label = _catalog(column.section)
    try:
        section, grade, unknown = column_input(column, "ASTM A992")
        grade = "" if unknown else grade
    except (KeyError, ValueError):  # dimensions missing in the table
        section, grade = None, ""
    if label is not None:
        return label, grade or "", _size(label)
    if section is None or isinstance(section, str):
        return None, "", (0.0, 0.0)
    d = column.dimensions
    return (section.model_dump(mode="json", exclude_none=True), grade or "",
            (d["t3"], d.get("t2") or d["t3"]))


def _catalog(name: str) -> str | None:
    """Designation of the AISC catalogue, with the ways the programs write a tube."""
    names = [name.strip()]
    head, _, last = names[0].upper().rpartition("X")
    if head and re.fullmatch(r"\.\d+", last):
        names += [f"{head}X0{last}", f"{head}X{Fraction(last).limit_denominator(16)}"]
    for n in names:
        try:
            section = aisc_shapes().get(n)
        except ShapeDatabaseError:
            continue
        if section.type in ("W", "M", "S", "HP", "HSS", "PIPE"):
            return section.label
    return None


def _size(label: str) -> tuple[float, float]:
    """Depth and width of a section of the catalogue [mm]."""
    p = aisc_shapes().get(label).properties
    d = p["d"] or p["Ht"] or p["OD"] or 0.0
    return d, p["bf"] or p["B"] or d


def _usual_steel(column: Any) -> str:
    """Steel of a section whose material is not in the library, by its shape."""
    row = None if isinstance(column, dict) else aisc_shapes().get(column)
    name = row.type if row else column["type"]
    if name.startswith("PIPE"):
        return "ASTM A53 Gr. B"
    if not name.startswith("HSS"):
        return "ASTM A572 Gr. 50" if row and row.own else "ASTM A992"
    tube = (column.get("shape") == "round" if isinstance(column, dict)
            else row.properties["OD"])
    return f"ASTM A500 Gr. C ({'round' if tube else 'rectangular'})"


# ---------------------------------------------------------------- groups
def bases(model: Model, *, source: str = CASES, chosen: Iterable[str] | None = None,
          method: str = "LRFD", separate: bool = False, reduce: bool = True,
          options: Mapping[str, Any] | None = None,
          units: UnitSystem) -> list[Base]:
    """The base plates that a file gives, one per group of equal bases or, with
    ``separate``, one per joint. ``options`` are those of the combinations (method,
    S_DS...). ``reduce`` leaves in a group only the combinations that can govern."""
    chosen = set(case_names(model, source) if chosen is None else chosen)
    groups: dict[tuple, list[Support]] = {}
    for s in model.data.supports:
        if s.column is None:
            continue
        fixed = any(s.restraints[3:5])
        key = (s.column.section, s.column.material, fixed)
        groups.setdefault((*key, s.joint) if separate else key, []).append(s)
    both = {k[:2] for k in groups if (*k[:2], True) in groups and (*k[:2], False) in groups}
    out = []
    for key, supports in groups.items():
        section, _, fixed = key[:3]
        name = f"PB-{supports[0].joint}" if separate else f"PB-{section}"
        if not separate and key[:2] in both:
            name += " " + (tr("empotrada") if fixed else tr("articulada"))
        out.append(_base(model, Base(name, [s.joint for s in supports], section, fixed),
                         supports, source, chosen, method, dict(options or {}), units, reduce))
    return out


def _base(model: Model, base: Base, supports: list[Support], source: str, chosen: set[str],
          method: str, options: dict[str, Any], units: UnitSystem, reduce: bool) -> Base:
    column = supports[0].column
    base.column, base.grade, base.dims = _column(column)
    if base.column is None:
        base.error = tr("la sección {name} ({shape}) no es una columna de acero W, HSS o "
                        "tubo", name=column.section or "—", shape=column.shape or "—")
        return base
    if not base.grade:
        base.grade = _usual_steel(base.column)
        base.notes.append(tr("Material {name} desconocido: se usa {grade}.",
                             name=column.material or "—", grade=base.grade))
    if isinstance(base.column, dict):
        base.column["grade"] = base.grade
    places, custom = {}, {}
    for s in supports:
        cases, own = _loads(model, s, source, chosen, method, units)
        if cases:
            places[s.joint] = cases
            custom[s.joint] = own
    if not places:
        base.error = tr("ninguno de los casos elegidos tiene reacciones en estos nodos")
        return base
    options = {k: v for k, v in options.items() if k != "custom" and v is not None}
    options["include_code"] = source == CASES
    if source == COMBINATIONS:
        options["methods"] = [method]
    try:
        base.cases, base.combinations = merge_places(places, options, None, custom)
        combos = load_combinations(base.cases, base.combinations)
    except ValueError as exc:
        base.error = str(exc)
        return base
    base.total = len(combos)
    if reduce and len(places) > 1:
        kept = _covering(base.cases, combos)
        if len(kept) < len(combos):
            names = {combos[i].name for i in kept}
            own = [c for c in base.combinations["custom"] if c["name"] in names]
            used = {n for c in own for n in c["factors"]}
            base.combinations["custom"] = own
            base.cases = [c for c in base.cases if c["name"] in used]
            combos = [combos[i] for i in kept]
    base.count = len(combos)
    base.extremes = _extremes(base.cases, combos)
    if source == CASES and options.get("SDS") is None and any(
            c["type"] == "E" for c in base.cases):
        base.error = tr(NEEDS_SDS)
    twist = max((abs(f.T) for s in supports for n, f in s.forces.items() if n in chosen),
                default=0.0)
    if twist > 1e6:  # 1 kN·m
        base.notes.append(tr("La torsión de la base (hasta {value}) no se importa.",
                             value=convert_text(f"{twist:.6g} N*mm", units)))
    return base


def _totals(cases: list[dict[str, Any]], combos) -> np.ndarray:
    """Factored P, V, M, V_weak and M_weak of each combination, a row for each one."""
    values = {c["name"]: {k: parse(c[k], Kind.MOMENT if k[0] == "M" else Kind.FORCE)
                          for k in ("P", "V", "M", "V_weak", "M_weak") if k in c}
              for c in cases}
    return np.array([[sum(f * values[n].get(k, 0.0) for n, f in combo.factors.items())
                      for k in ("P", "V", "M", "V_weak", "M_weak")] for combo in combos])


def _covering(cases: list[dict[str, Any]], combos) -> list[int]:
    """Combinations that can govern, whatever the plate and the anchors are.

    One is left out when others have shears and moments at least as large, one of them with
    the same axial force or more and another with the same or less: the checks grow with the
    shear and the moment, and their worst axial force is at one of the two ends. The plate
    is symmetric, so the sign of the shears and moments does not count. Seismic, overstrength
    and ASD increase combinations are only compared with their equals.
    """
    totals = np.round(_totals(cases, combos), 0)
    totals[:, 1:] = np.abs(totals[:, 1:])
    groups: dict[tuple, dict[tuple, int]] = {}
    for i, (c, row) in enumerate(zip(combos, totals, strict=True)):
        kind = (c.method, c.seismic, c.overstrength, c.allowable_increase)
        groups.setdefault(kind, {}).setdefault(tuple(row), i)  # equal ones: the first
    kept = []
    for points in groups.values():
        rows = np.array(list(points))
        for n, i in enumerate(points.values()):
            above = (rows[:, 1:] >= rows[n, 1:]).all(axis=1)
            above[n] = False
            P = rows[above, 0]
            if not (P.size and P.max() >= rows[n, 0] >= P.min()):
                kept.append(i)
    return sorted(kept)


def _extremes(cases: list[dict[str, Any]], combos) -> dict[str, float]:
    totals = _totals(cases, combos)
    P, V, M = (totals[:, 0], np.hypot(totals[:, 1], totals[:, 3]),
               np.hypot(totals[:, 2], totals[:, 4]))
    return {k: float(v) for k, v in (("P", max(P.max(), 0.0)), ("T", max(-P.min(), 0.0)),
                                     ("V", V.max()), ("M", M.max()))}


# ---------------------------------------------------------------- project of a base
def project_of(base: Base, pattern: Mapping[str, Any], units: UnitSystem, *,
               fit: bool = True) -> dict[str, Any]:
    """Tree in the format of OpenConex: the ``pattern`` base plate with the column and
    the loads of ``base``. With ``fit`` the plate and the anchors keep their distances to
    the faces of the column when its size changes."""
    out = copy.deepcopy(dict(pattern))
    bp = out["base_plate"]
    before = _pattern_size(bp)
    bp["column"], bp["column_grade"] = copy.deepcopy(base.column), base.grade
    if isinstance(base.column, dict):
        library = out.setdefault("sections", [])
        if base.column.get("type") == "W" and all(
                s.get("name") != base.column["name"] for s in library):
            library.append(copy.deepcopy(base.column))
    out["cases"] = copy.deepcopy(base.cases)
    out["combinations"] = copy.deepcopy(base.combinations)
    own = out.get(KEY) or {}
    for key in NOT_IMPORTED:
        own.pop(key, None)
    own["connection"] = base.name
    out[KEY] = own
    if fit and before is not None and not own.get("anchors"):
        _fit(bp, before, base.dims, units)
    return out


def _pattern_size(bp: Mapping[str, Any]) -> tuple[float, float] | None:
    column = bp.get("column")
    try:
        if isinstance(column, dict):
            d = parse(column["d"], Kind.LENGTH)
            return d, parse(column.get("bf") or column["d"], Kind.LENGTH)
        return _size(str(column))
    except Exception:
        return None


def fits(bp: Mapping[str, Any]) -> bool:
    """Whether the column is inside the plate."""
    size = _pattern_size(bp)
    if size is None or not bp.get("N"):
        return True
    N = parse(bp["N"], Kind.LENGTH)
    return size[0] <= N and size[1] <= parse(bp.get("B") or bp["N"], Kind.LENGTH)


def _fit(bp: dict[str, Any], before: tuple[float, float], after: tuple[float, float],
         units: UnitSystem) -> None:
    """Move the edges of the plate and the anchors with the faces of the column."""
    step = 12.7 if units.length == "in" else 10.0
    grow = (after[0] - before[0], after[1] - before[1])
    wide = parse(bp["B"], Kind.LENGTH) if bp.get("B") else 0.0
    changes = {"N": grow[0], "B": grow[1], "f": grow[0] / 2.0}
    if wide and bp.get("rod_spacing"):
        spacing = parse(bp["rod_spacing"], Kind.LENGTH)
        changes["rod_spacing"] = spacing * grow[1] / wide
    for key, change in changes.items():
        if not bp.get(key) or abs(change) < 1.0:
            continue
        # half of the plate and the anchors round the same way, so the edge distance stays
        unit = step / 2.0 if key == "f" else step
        value = math.ceil((parse(bp[key], Kind.LENGTH) + change) / unit - 1e-6) * unit
        bp[key] = convert_text(f"{value:.6g} mm", units)
