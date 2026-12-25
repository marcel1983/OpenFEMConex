# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""What an Excel file would add to the project, before adding it.

Two kinds of files give the same list of :class:`Item`: the tables of ETABS or SAP2000
(:mod:`openfemconex.support_import` for the base plates and :mod:`openfemconex.beam_import`
for the simple shear connections) and the template of loads (:mod:`openfemconex.load_sheets`).
The columns of each connection type are the ones of its Loads tab, so a new
type is in the template as soon as it has its editor.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

from openconex.io.project import Project
from openconex.units import Kind, parse

from openfemconex import (
    base_plates,
    beam_import,
    load_sheets,
    shear_tab_project,
    support_import,
    templates,
)
from openfemconex.extras import KEY
from openfemconex.gui.connection_picker import TYPES, type_title
from openfemconex.gui.gusset_joint_panel import INTRO_END, INTROS
from openfemconex.gui.loads import LoadsEditor
from openfemconex.gui.state import TEMPLATE, Imported, ProjectState
from openfemconex.gui.theme import templates_dir
from openfemconex.i18n import tr
from openfemconex.load_cases import load_combinations, merge_places
from openfemconex.study import Study
from openfemconex.units import convert_data, display_units

__all__ = ["Item", "TypeLoads", "base_items", "base_patterns", "beam_items", "beam_patterns",
           "sheet_items", "type_loads", "type_sheets"]

BASE_INTRO = ("Casos de carga de servicio en la base de la columna, en sus ejes: P positiva en "
              "compresión, V y M en la dirección del peralte (eje fuerte), y V y M del eje "
              "débil. M positivo comprime el lado +x y V positivo va hacia +x.")


@dataclass
class Item:
    """A row of the preview."""

    name: str
    title: str
    """Type of the connection, or its column."""
    where: str = ""
    """Joints or places."""
    support: str = ""
    count: int = 0
    """Combinations."""
    total: int = 0
    """Combinations of the file, when some were left out."""
    extremes: dict[str, float] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    error: str = ""
    data: dict[str, Any] = field(default_factory=dict)
    base: bool = False
    index: int | None = None
    """The connection of the project that changes; None for a new one."""
    unchanged: bool = False
    """The file has the loads that the connection of the project already has."""

    def result(self) -> Imported:
        return Imported(self.name, self.data, self.base, self.index)


@dataclass(frozen=True)
class TypeLoads:
    """The Loads tab of a connection type."""

    editor: LoadsEditor

    @property
    def columns(self) -> tuple[load_sheets.Column, ...]:
        bar = (load_sheets.Column(load_sheets.MEMBER, "Barra", Kind.DIMENSIONLESS),)
        return (*(bar if self.by_bar else ()), *self.forces)

    @property
    def forces(self) -> tuple[load_sheets.Column, ...]:
        return tuple(load_sheets.Column(c.key, c.label, c.kind)
                     for c in self.editor.source.columns)

    @property
    def by_bar(self) -> bool:
        """Whether each case has the forces of several bars (the free joint)."""
        return hasattr(self.editor.source, "bar")

    @property
    def methods(self) -> tuple[str, ...]:
        return tuple(self.editor.source.methods)

    def hidden(self, data: dict[str, Any], bar: str = "") -> set[str]:
        """Forces that a connection, or one of its bars, does not use."""
        source = copy.copy(self.editor.source)
        if hasattr(source, "editor"):
            source.editor = SimpleNamespace(data=data, state=source.editor.state)
        if self.by_bar:
            source.bar = bar
        return source.hidden()


def type_loads(base: LoadsEditor, editors: Mapping[str, Any]) -> dict[str, TypeLoads]:
    """The Loads tab of each type of the Agregar conexión dialog, by its key."""
    out = {}
    for t in TYPES:
        if not t.available:
            continue
        if t.key == "base_plate":
            out[t.key] = TypeLoads(base)
            continue
        editor = editors.get(ProjectState._new_connection(t.key, [])["type"])
        if editor is not None:
            out[t.key] = TypeLoads(editor.combinations)
    return out


def _intro(kind: str, loads: TypeLoads) -> str:
    if kind == "base_plate":
        return tr(BASE_INTRO)
    data = ProjectState._new_connection(kind, [])
    if data["type"] == "gusset_joint":  # its text depends on the joint being edited
        from openfemconex import truss_end_project as te

        return tr(INTROS[te.role(data)]) + " " + tr(INTRO_END)
    return loads.editor.intro.text()


def _entries(state: ProjectState) -> list[tuple[int, str, str, dict[str, Any], bool]]:
    """Index, name, kind, blocks with the loads, and whether it is a base plate."""
    out = [(i, state.base_name(i) or "PB-1", "base_plate", base_plates.holder(state.data, i),
            True) for i in state.base_indexes()]
    for i, c in enumerate(state.connections()):
        if c.get("type") != base_plates.TYPE:
            out.append((i, str(c.get("name") or ""), templates.connection_kind(c), c, False))
    return out


def type_sheets(state: ProjectState, loads: Mapping[str, TypeLoads], kinds: Iterable[str],
                filled: bool = True) -> list[load_sheets.TypeSheet]:
    """Sheets of the template for some types, with the loads of the project if ``filled``."""
    out = []
    entries = _entries(state) if filled else []
    for kind in kinds:
        rows = [row for _, name, k, data, _ in entries if k == kind
                for row in load_sheets.case_rows(name, data.get("cases") or [])]
        out.append(load_sheets.TypeSheet(kind, type_title(kind), _intro(kind, loads[kind]),
                                         loads[kind].columns, tuple(rows)))
    return out


# ---------------------------------------------------------------- the template of loads
def sheet_items(state: ProjectState, loads: Mapping[str, TypeLoads],
                entries: Iterable[load_sheets.Entry], sds: float | None = None) -> list[Item]:
    """The connections of a filled template: new ones, or new loads of the project's."""
    mine = {name: (i, kind, base) for i, name, kind, _, base in _entries(state)}
    out = []
    for entry in entries:
        item = Item(entry.name, type_title(entry.kind), ", ".join(p for p in entry.places if p),
                    base=entry.kind == "base_plate", error=entry.error)
        out.append(item)
        if item.error:
            continue
        try:
            _fill(item, state, loads[entry.kind], entry, mine, sds)
        except ValueError as exc:
            item.error = str(exc)
    return out


def _fill(item: Item, state: ProjectState, loads: TypeLoads, entry: load_sheets.Entry,
          mine: Mapping[str, tuple[int, str, bool]], sds: float | None) -> None:
    found = mine.get(entry.name)
    before: list[dict[str, Any]] | None = None
    if found is not None:
        item.index, kind, _ = found
        if not _same_type(kind, entry.kind):
            raise ValueError(tr("el proyecto ya tiene {name}, que es de otro tipo: {title}",
                                name=entry.name, title=type_title(kind)))
        data = (base_plates.tree(state.data, item.index) if item.base
                else copy.deepcopy(state.connections()[item.index]))
        item.title = type_title(kind)
    else:
        data = _source(state, entry, mine)
    old = dict(data.get("combinations") or {})
    if found is not None and not entry.factored and (sds is None or sds == old.get("SDS")):
        before = data.get("cases") or []
    if sds is not None:
        old["SDS"] = sds
    custom = {p: list(c) for p, c in entry.custom.items()}
    if entry.factored:
        old["include_code"] = False
        old["methods"] = sorted({c["method"] for own in custom.values() for c in own},
                                reverse=True)
    elif found is not None and len(entry.places) == 1:
        # the combinations of the user stay while their cases are there
        place, cases = next(iter(entry.places.items()))
        names = {c["name"] for c in cases}
        custom[place] = [c for c in old.get("custom") or [] if set(c["factors"]) <= names]
        if len(custom[place]) < len(old.get("custom") or []):
            item.notes.append(tr("Se quitan las combinaciones propias de casos que ya no "
                                 "están."))
    old.pop("custom", None)
    if not entry.factored and not any(custom.values()):
        old.pop("include_code", None)
    cases, options = merge_places(entry.places, old, loads.methods, custom)
    item.count = len(load_combinations(cases, options, loads.methods))
    data["cases"], data["combinations"] = cases, options
    if not item.base:
        data["name"] = entry.name
    item.data = data
    if before is not None and len(entry.places) == 1:
        item.unchanged = _same_cases(before, cases, state, loads)
    if entry.empty:
        item.notes.append(tr("Casos sin fuerzas: {names}.", names=", ".join(entry.empty)))
    if loads.by_bar:
        mine_ = {str(m.get("name")) for m in data.get("members") or []}
        if wrong := sorted({b for c in cases for b in c["loads"]} - mine_):
            raise ValueError(tr("el nudo no tiene estas barras: {names}",
                                names=", ".join(wrong)))
    unused = [f"{tr(c.label)} ({bar})" if bar else tr(c.label)
              for bar, keys in entry.members.items() for c in loads.forces
              if c.key in keys and c.key in loads.hidden(data, bar)]
    if unused:
        item.notes.append(tr("Esta conexión no usa {names}.", names=", ".join(unused)))
    if old.get("SDS") is None and not entry.factored and any(c["type"] == "E" for c in cases):
        if item.base:
            raise ValueError(tr(support_import.NEEDS_SDS))
        item.notes.append(tr("Sin S_DS los casos E no entran en las combinaciones."))
    if item.base:
        _check_base(item)


def _same_cases(a: list[dict[str, Any]], b: list[dict[str, Any]], state: ProjectState,
                loads: TypeLoads) -> bool:
    """Whether two lists of cases have the same forces, in any unit."""
    bars = sorted({b for c in (*a, *b) for b in c.get("loads") or {}}) if loads.by_bar else []

    def values(cases: list[dict[str, Any]]) -> list[tuple]:
        return [(str(c.get("name")), str(c.get("type") or "D"), *(
            parse(str(forces.get(k.key) or 0), k.kind, state.units)
            for forces in ([(c.get("loads") or {}).get(b) or {} for b in bars]
                           if loads.by_bar else [c]) for k in loads.forces)) for c in cases]

    try:
        first, second = values(a), values(b)
    except ValueError:
        return False
    return len(first) == len(second) and all(
        x[:2] == y[:2] and all(math.isclose(p, q, rel_tol=1e-4, abs_tol=0.1)
                               for p, q in zip(x[2:], y[2:], strict=True))
        for x, y in zip(first, second, strict=True))


def _same_type(a: str, b: str) -> bool:
    if "base_plate" in (a, b):
        return a == b
    return a == b or (ProjectState._new_connection(a, [])["type"]
                      == ProjectState._new_connection(b, [])["type"])


def _source(state: ProjectState, entry: load_sheets.Entry,
            mine: Mapping[str, tuple[int, str, bool]]) -> dict[str, Any]:
    """Geometry of a new connection: the one it copies, or the first data of its type."""
    base = entry.kind == "base_plate"
    if entry.copy:
        found = mine.get(entry.copy)
        if found is not None:
            index, kind, _ = found
            if not _same_type(kind, entry.kind):
                raise ValueError(tr("no se puede copiar de {name}: es de otro tipo",
                                    name=entry.copy))
            data = (base_plates.tree(state.data, index) if base
                    else copy.deepcopy(state.connections()[index]))
        else:
            template = next((t for t in templates.load_all(templates_dir())
                             if t.name == entry.copy), None)
            if template is None:
                raise ValueError(tr("no hay una conexión ni una plantilla llamada {name}",
                                    name=entry.copy))
            if not _same_type(template.kind, entry.kind):
                raise ValueError(tr("no se puede copiar de {name}: es de otro tipo",
                                    name=entry.copy))
            data = state._template_blocks(state.data, template)
    elif base:
        data = _first_base(state)
    else:
        data = ProjectState._new_connection(entry.kind, [])
    if base:
        data.setdefault(KEY, {})["connection"] = entry.name
    return data


# ---------------------------------------------------------------- bases of a model
def _first_base(state: ProjectState) -> dict[str, Any]:
    blocks = {k: copy.deepcopy(TEMPLATE[k]) for k in base_plates.BLOCKS}
    return convert_data(blocks, display_units(state.data.get("info", {}).get(
        "units", "SI_kN_m")))


def base_patterns(state: ProjectState) -> list[tuple[str, Callable[[], dict[str, Any]]]]:
    """Base plates that can give the plate, the concrete and the anchors, by name."""
    out: list[tuple[str, Callable[[], dict[str, Any]]]] = [
        (state.base_name(i) or tr("Placa base"),
         lambda i=i: base_plates.tree(state.data, i)) for i in state.base_indexes()]
    out += [(f"{t.name} ({tr('plantilla')})", lambda t=t: state._template_blocks(state.data, t))
            for t in templates.load_all(templates_dir()) if t.base_plate]
    return [*out, (tr("Datos iniciales del programa"), lambda: _first_base(state))]


def _combination_options(pattern: Mapping[str, Any], source: str, method: str,
                         sds: float | None) -> dict[str, Any]:
    options = {k: v for k, v in (pattern.get("combinations") or {}).items()
               if k in ("methods", "SDS", "rho", "omega0", "live_factor")}
    if source == support_import.CASES:
        options["methods"] = [method]
    if sds is not None:
        options["SDS"] = sds
    return options


def base_items(state: ProjectState, model: support_import.Model, pattern: dict[str, Any], *,
               source: str, chosen: set[str], method: str, separate: bool, fit: bool,
               reduce: bool = True, sds: float | None = None) -> list[Item]:
    """The base plates that the tables of ETABS or SAP2000 give."""
    units = state.units
    options = _combination_options(pattern, source, method, sds)
    # the reduction takes the plate as symmetric
    reduce = reduce and not (pattern.get(KEY) or {}).get("anchors")
    out = []
    for base in support_import.bases(model, source=source, chosen=chosen, method=method,
                                     separate=separate, reduce=reduce,
                                     options=options, units=units):
        item = Item(base.name, f"{base.section or '—'} {base.grade}".strip(),
                    ", ".join(base.joints), tr("Empotrado") if base.fixed else tr("Articulado"),
                    base.count, base.total, base.extremes, list(base.notes), base.error,
                    base=True)
        if not item.error:
            item.data = support_import.project_of(base, pattern, units, fit=fit)
            _check_base(item)
        out.append(item)
    return out


def _check_base(item: Item) -> None:
    """Say in the preview that the geometry has to be revised."""
    from openfemconex.extras import parse_extras, split_data

    try:
        blocks, own = split_data({"format_version": TEMPLATE["format_version"],
                                  "info": TEMPLATE["info"], **item.data})
        project = Project.model_validate(blocks)
        study = Study(project, extras=parse_extras(project, own))
        study.model()
        study.preliminary_checks(*study.combinations()[0])
    except Exception as exc:
        item.notes.append(tr("Hay que revisar la geometría: {error}.",
                             error=" ".join(str(exc).split())))
        return
    if not support_import.fits(item.data["base_plate"]):
        item.notes.append(tr("La columna no cabe en la placa: hay que agrandarla."))


# ---------------------------------------------------------------- beams of a model
def beam_patterns(state: ProjectState) -> list[tuple[str, Callable[[], dict[str, Any]]]]:
    """Simple shear connections that can give the plate, angles, bolts and welds, by name."""
    shear = shear_tab_project.TYPE
    out: list[tuple[str, Callable[[], dict[str, Any]]]] = [
        (str(c.get("name") or ""), lambda c=c: copy.deepcopy(c))
        for c in state.connections() if c.get("type") == shear]
    out += [(f"{t.name} ({tr('plantilla')})", lambda t=t: state._template_blocks(state.data, t))
            for t in templates.load_all(templates_dir())
            if not t.base_plate and t.data.get("type") == shear]
    return out + [(tr("{name} (datos iniciales)", name=type_title(t.key)),
                   lambda k=t.key: ProjectState._new_connection(k, []))
                  for t in TYPES if t.available and t.key.startswith("shear_")
                  and not t.key.endswith("_hss")]


def beam_items(state: ProjectState, model: beam_import.BeamModel, pattern: dict[str, Any], *,
               source: str, chosen: set[str], method: str, separate: bool, fit: bool,
               reduce: bool = True, sds: float | None = None) -> list[Item]:
    """The simple shear connections that the tables of ETABS or SAP2000 give."""
    units = state.units
    out = []
    for group in beam_import.groups(
            model, source=source, chosen=chosen, method=method, separate=separate,
            reduce=reduce, options=_combination_options(pattern, source, method, sds),
            units=units):
        item = Item(group.name, group.title, ", ".join(group.ends),
                    tr(shear_tab_project.SUPPORTS[group.support_kind]), group.count, group.total,
                    group.extremes, list(group.notes), group.error)
        if not item.error:
            item.data = beam_import.connection_of(group, pattern, units, fit=fit)
            _check_beam(item, state)
        out.append(item)
    return out


def _check_beam(item: Item, state: ProjectState) -> None:
    """Say in the preview that the geometry has to be revised."""
    from openfemconex.report import check_title

    try:
        connection = shear_tab_project.build(item.data, state.units)
        failed = [c for c in shear_tab_project.geometry_checks(connection)
                  if c.applicable and c.ratio > c.ratio_limit]
    except Exception as exc:
        item.notes.append(tr("Hay que revisar la geometría: {error}.",
                             error=tr(" ".join(str(exc).split()))))
        return
    if failed:
        item.notes.append(tr("Hay que revisar la geometría: {error}.", error="; ".join(
            check_title(c) for c in failed)))
