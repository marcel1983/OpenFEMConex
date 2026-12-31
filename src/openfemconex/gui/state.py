# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The open project and what has been computed for it."""

from __future__ import annotations

import copy
import json
import re
import tempfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openconex.core.materials import BOLTS, STEELS
from openconex.io.project import FORMAT_VERSION, Project, WSectionInput
from openconex.units import UnitSystem
from PySide6.QtCore import QObject, Signal

from openfemconex import __version__, base_plates, templates
from openfemconex import through_bolt_project as tb_project
from openfemconex.extras import KEY, Extras, parse_extras, split_data
from openfemconex.i18n import tr
from openfemconex.mesh import Mesh
from openfemconex.model import BasePlateModel
from openfemconex.report import ComboReport
from openfemconex.study import Settings, Study
from openfemconex.units import convert_data, display_units

TEMPLATE: dict[str, Any] = {
    "format_version": FORMAT_VERSION,
    "info": {"name": "Placa base", "number": "", "client": "", "engineer": "", "revision": "0",
             "language": "es", "units": "SI_kN_m"},
    "base_plate": {
        "column": "W12X96", "N": "560 mm", "B": "560 mm", "tp": "50 mm",
        "plate_grade": "ASTM A36", "fc": "28 MPa", "A2_over_A1": 1.0, "grout": "40 mm",
        "rod_diameter": "1.5 in", "rod_grade": "ASTM F1554 Gr. 36", "rods_per_side": 2,
        "f": "220 mm", "rod_spacing": "300 mm", "hef": "450 mm", "cracked": True,
    },
    "cases": [
        {"name": "D", "type": "D", "P": "450 kN", "M": "110 kN*m"},
        {"name": "L", "type": "L", "P": "700 kN", "M": "170 kN*m"},
    ],
    "combinations": {"methods": ["LRFD"]},
}


SHEAR_CONFIGURATIONS = {"shear_double_angle": "double_angle",
                        "shear_end_plate": "end_plate", "shear_seat": "seated",
                        "shear_stiffened_seat": "stiffened_seat",
                        "shear_stiffened_seat_bolted": "bolted_stiffened_seat",
                        "shear_seat_hss": "seated_hss",
                        "shear_stiffened_seat_hss": "stiffened_seat_hss",
                        "shear_bent_plate": "bent_plate", "shear_tab_hss": "tab_hss",
                        "shear_through_plate": "through_plate",
                        "shear_double_angle_hss": "double_angle_hss",
                        "shear_single_angle_hss": "single_angle"}
"""Types of the Agregar conexión dialog that are a configuration of the simple shear
connection (``shear_tab``)."""

SPLICE_KINDS = ("splice_beam", "splice_beam_cjp", "splice_beam_welded",
                "splice_beam_end_plate", "splice_column",
                "splice_column_groove", "splice_column_shop", "splice_column_butt")
"""Types of the Agregar conexión dialog that are a splice (``splice``): the member and
the configuration are in ``splice_project.KINDS``."""

HISTORY = 100
"""Changes of the project that can be undone."""


@dataclass(frozen=True)
class Imported:
    """A connection that comes from a file (see :mod:`openfemconex.gui.import_plan`)."""

    name: str
    data: dict[str, Any]
    """Its entry, or the tree in the format of OpenConex of a base plate."""
    base: bool = False
    index: int | None = None
    """The connection of the project whose loads change; None for a new one."""


@dataclass(frozen=True)
class Restored:
    """What an undo or a redo changed."""

    index: int | None
    """Connection that changed (-1: the base plate); None when it was something of the
    whole project, or a connection that is no longer there."""
    structural: bool
    """The list of connections changed: their indexes are not the ones before."""


FREE = "free:"
"""What goes before the key of a type to start a free joint from it."""


class ProjectState(QObject):
    """Project data as an editable JSON tree, validated through OpenConex on every change."""

    changed = Signal()
    """The project data changed (and was validated again)."""
    results_changed = Signal()
    loaded = Signal()
    """Another project replaced the current one."""
    connections_changed = Signal()
    """A connection other than the base plate was added, removed or edited."""

    def __init__(self) -> None:
        super().__init__()
        self.settings = Settings()
        self.path: Path | None = None
        self.dirty = False
        self.data: dict[str, Any] = {}
        self.active = -1
        """Base plate being edited: its index in :meth:`connections`, or -1 for the one
        with the blocks of OpenConex (see openfemconex.base_plates)."""
        self.conflicts: list[str] = []
        """Library entries of the last template that the project defines in another way."""
        self.left_out: list[str] = []
        """What the last free joint made from a connection of the catalogue does not carry."""
        self.project: Project | None = None
        self.extras = Extras()
        self.model: BasePlateModel | None = None
        self.error = ""
        self.mesh: Mesh | None = None
        self.reports: dict[str, ComboReport] = {}
        self.brace_curves: dict[str, Any] = {}
        """Force-displacement curves of the W-shape braces by key (``+x.tension``...)."""
        self.stale = False
        """True when the results no longer match the project data."""
        self._undo: list[dict[str, Any]] = []
        self._redo: list[dict[str, Any]] = []
        self._last: dict[str, Any] = {}
        """The data after the last recorded change."""
        self._saved: dict[str, Any] = {}
        self._solved: tuple[Any, ...] | None = None
        """Data and settings of the base plate when its results were computed."""
        self._kept: list[tuple[Any, dict[str, ComboReport], dict[str, Any]]] = []
        """Results of the other base plates, each with its :attr:`_solved`."""
        self._tmp: tempfile.TemporaryDirectory | None = None
        self.new()

    # ---------------------------------------------------------------- files
    def new(self, kind: str = "base_plate") -> None:
        """A new project whose first connection is of type ``kind``."""
        if kind == "base_plate":
            self._replace(copy.deepcopy(TEMPLATE), None)
            return
        data = {k: copy.deepcopy(TEMPLATE[k]) for k in ("format_version", "info")}
        data["info"]["name"] = tr("Proyecto")
        self.left_out = []
        data[KEY] = {"connections": [self._start(kind, [], data["info"]["units"])]}
        self._replace(data, None)

    def new_from_template(self, template: templates.Template) -> None:
        """A new project whose first connection comes from a template, in its units."""
        data = {k: copy.deepcopy(TEMPLATE[k]) for k in ("format_version", "info")}
        data["info"]["name"] = tr("Proyecto")
        data["info"]["units"] = template.units or data["info"]["units"]
        self._merge_template(data, template)
        self._insert_template(data, template)
        self._replace(data, None)

    def open(self, path: str | Path) -> None:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if "base_plate" not in data and not (data.get(KEY) or {}).get("connections"):
            raise ValueError("el archivo no contiene ninguna conexión")
        from openfemconex import through_bolt_project as tbp

        for conn in (data.get(KEY) or {}).get("connections") or []:
            if conn.get("type") == tbp.TYPE:
                tbp.migrate(conn)  # combinations typed factored -> load cases
        self._replace(data, Path(path))

    def save(self, path: str | Path | None = None) -> Path:
        target = Path(path) if path else self.path
        if target is None:
            raise ValueError("falta el nombre del archivo")
        target.write_text(json.dumps(self.data, indent=2, ensure_ascii=False) + "\n",
                          encoding="utf-8")
        self.path, self.dirty = target, False
        self._saved = copy.deepcopy(self.data)
        self.changed.emit()
        return target

    def _replace(self, data: dict[str, Any], path: Path | None) -> None:
        self.data, self.path, self.dirty = data, path, False
        self.mesh, self.reports, self.stale = None, {}, False
        self.brace_curves = {}
        self._undo, self._redo, self._solved, self._kept = [], [], None, []
        self.active = self._first_base()
        self._last = copy.deepcopy(data)
        self._saved = copy.deepcopy(data)
        self._validate()
        self.loaded.emit()
        self.changed.emit()
        self.results_changed.emit()

    # ---------------------------------------------------------------- undo and redo
    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def _record(self) -> None:
        """Keep the data before the change that was just made."""
        if self.data != self._last:
            self._undo.append(self._last)
            del self._undo[:-HISTORY]
            self._redo.clear()
            self._last = copy.deepcopy(self.data)
        self.dirty = self.data != self._saved

    def undo(self, prepare: Callable[[Restored], None] | None = None) -> Restored | None:
        """Go back one change. ``prepare`` runs before the interface hears about it."""
        return self._restore(self._undo, self._redo, prepare)

    def redo(self, prepare: Callable[[Restored], None] | None = None) -> Restored | None:
        """Make again the last change undone."""
        return self._restore(self._redo, self._undo, prepare)

    def _restore(self, source: list[dict[str, Any]], target: list[dict[str, Any]],
                 prepare: Callable[[Restored], None] | None) -> Restored | None:
        if not source:
            return None
        before = self._last
        target.append(before)
        self._last = source.pop()
        self.data = copy.deepcopy(self._last)
        self.dirty = self.data != self._saved
        return self._jump(before, prepare)

    def _jump(self, before: dict[str, Any],
              prepare: Callable[[Restored], None] | None) -> Restored:
        """The data changed as a whole, from ``before``: any connection can be another."""
        change = _compare(before, self.data, self.active)
        old = base_plates.tree(before, self.active) if base_plates.exists(
            before, self.active) else None
        same = self._follow_base(old) if change.structural else True
        self._validate()
        if old != self._base_tree():
            self.mesh = None
            self._swap_results(same)
        self.stale = bool(self.reports) and self._solved != self._base_key()
        if prepare is not None:
            prepare(change)
        self.loaded.emit()
        self.connections_changed.emit()
        self.changed.emit()
        self.results_changed.emit()
        return change

    # ---------------------------------------------------------------- base plates
    def base_indexes(self) -> list[int]:
        """Index of every base plate (-1: the one with the blocks of OpenConex)."""
        return base_plates.indexes(self.data)

    def base_name(self, index: int) -> str:
        return base_plates.name_of(self.data, index)

    def _first_base(self) -> int:
        return next(iter(self.base_indexes()), -1)

    def _base_tree(self) -> dict[str, Any] | None:
        """Project with only the base plate being edited."""
        return base_plates.tree(self.data, self.active) if self.has_base_plate else None

    def _base_key(self) -> tuple[Any, ...]:
        return self._base_tree(), copy.copy(self.settings)

    def _follow_base(self, old: dict[str, Any] | None) -> bool:
        """Connections were added or removed: find again the base plate being edited.
        False when it is no longer there and another one takes its place."""
        found = self.base_indexes()
        if self.active < 0 and -1 in found:
            return True
        same = [i for i in found if base_plates.tree(self.data, i) == old]
        if self.active not in same:
            self.active = same[0] if same else self._first_base()
        return bool(same)

    def _swap_results(self, same: bool = False) -> None:
        """Keep the results at hand and take the ones computed with the current data. When
        there are none, those of an earlier version of the ``same`` base plate stay."""
        if self.reports and self._solved is not None:
            self._kept = [k for k in self._kept if k[0] != self._solved]
            self._kept.append((self._solved, self.reports, self.brace_curves))
        key = self._base_key()
        found = next((k for k in self._kept if k[0] == key), None)
        if found is not None:
            self._solved, self.reports, self.brace_curves = found
        elif not same:
            self._solved, self.reports, self.brace_curves = None, {}, {}

    def results_of(self, index: int) -> tuple[dict[str, ComboReport], bool]:
        """Results of base plate ``index``, edited now or not, and whether they are those
        of its current data and settings."""
        key = (base_plates.tree(self.data, index), self.settings)
        if index == self.active:
            return self.reports, bool(self.reports) and self._solved == key
        found = next((k for k in self._kept if k[0] == key), None)
        return (found[1], True) if found is not None else ({}, False)

    def select_base(self, index: int) -> None:
        """Edit another base plate of the project."""
        if index == self.active or not base_plates.exists(self.data, index):
            return
        self.active, self.mesh = index, None
        self._swap_results()
        self.stale = bool(self.reports) and self._solved != self._base_key()
        self._validate()
        self.loaded.emit()
        self.changed.emit()
        self.results_changed.emit()

    def block(self, name: str, default: Any = None) -> Any:
        """A block of the project; ``base_plate``, ``cases`` and ``combinations`` are those
        of the base plate being edited."""
        return self._holder(name).get(name, default)

    def _holder(self, name: str) -> dict[str, Any]:
        own = name in base_plates.BLOCKS and self.has_base_plate
        return base_plates.holder(self.data, self.active) if own else self.data

    def _additions(self) -> dict[str, Any]:
        """Dictionary with the additions of the base plate being edited, to change it."""
        if self.active < 0:
            return self.data.setdefault(KEY, {})
        return base_plates.holder(self.data, self.active).setdefault(base_plates.ADDITIONS, {})

    def _tidy_additions(self) -> None:
        holder, key = ((self.data, KEY) if self.active < 0 else
                       (base_plates.holder(self.data, self.active), base_plates.ADDITIONS))
        if holder.get(key) == {}:
            del holder[key]

    # ---------------------------------------------------------------- editing
    def get(self, section: str, key: str, default: Any = "") -> Any:
        if section == KEY:
            if key == "connection" and self.active >= 0:
                return self.base_name(self.active) or default
            return (self._own() or {}).get(key, default)
        return (self.block(section) or {}).get(key, default)

    def set(self, section: str, key: str, value: Any) -> None:
        """Set one field; an empty text removes it so the OpenConex default applies."""
        if section == KEY and key == "connection" and self.active >= 0:
            if not value:  # the ones of the list are told apart by their name
                self.loaded.emit()
                return
            block, key = base_plates.holder(self.data, self.active), "name"
        elif section == KEY:
            block = self._additions()
        else:
            block = self._holder(section).setdefault(section, {})
        if value == "" or value is None:
            if key not in block:
                self._tidy_additions()
                return
            del block[key]
        elif block.get(key) == value:
            return
        else:
            block[key] = value
        self._tidy_additions()
        self._touch()

    def _own(self) -> dict[str, Any]:
        return base_plates.additions(self.data, self.active) if self.has_base_plate else {}

    def ext(self, block: str) -> Any:
        """One block of the OpenFEMConex additions (``anchors``, ``pedestal``, ``stiffeners``)."""
        return self._own().get(block)

    def set_ext(self, block: str, value: Any) -> None:
        """Replace a block of the additions; None removes it."""
        ext = self._additions()
        if value is None:
            if block not in ext:
                self._tidy_additions()
                return
            del ext[block]
        elif ext.get(block) == value:
            return
        else:
            ext[block] = copy.deepcopy(value)
        self._tidy_additions()
        self._touch()

    # ---------------------------------------------------------------- connections
    @property
    def has_base_plate(self) -> bool:
        """Whether the base plate being edited exists (False: the project has none)."""
        return base_plates.exists(self.data, self.active)

    def connections(self) -> list[dict[str, Any]]:
        """The list of connections: all of them but the base plate with the blocks of
        OpenConex, whose index is -1."""
        return list((self.data.get(KEY) or {}).get("connections") or [])

    @staticmethod
    def new_connection(kind: str) -> dict[str, Any]:
        """A connection of a type with the values that it starts with, outside any project."""
        return ProjectState._new_connection(kind, [])

    def _new_free_joint(self, data: dict[str, Any], existing: list[dict[str, Any]],
                        units: str = "") -> dict[str, Any]:
        """The free joint of a connection of the catalogue; ``left_out`` tells what stays out."""
        from openfemconex import free_joint_catalog as catalogue

        units = units or self.data.get("info", {}).get("units", "SI_kN_m")
        name = self._new_connection("free_joint", existing)["name"]
        entry, self.left_out = catalogue.convert(data, display_units(units), name)
        return entry

    def convert_connection(self, index: int) -> int:
        """Add the free joint of a connection, which stays as it is; returns the index of the new
        one. Raises ``free_joint_catalog.NotYet`` when it cannot be done."""
        conns = self.connections()
        base = index < 0 or conns[index].get("type") == base_plates.TYPE
        # a base plate goes with the library of the project
        data = ({**base_plates.tree(self.data, index), "type": base_plates.TYPE} if base
                else conns[index])
        conns.append(self._new_free_joint(data, conns))
        self._set_connections(conns)
        return len(conns) - 1

    @staticmethod
    def _new_connection(kind: str, existing: list[dict[str, Any]]) -> dict[str, Any]:
        if kind == base_plates.TYPE:
            return base_plates.entry(TEMPLATE, "PB-1")
        from openfemconex import end_plate_project as ep_project
        from openfemconex import shear_tab_project as st_project
        from openfemconex import splice_project as sp_project

        projects = {tb_project.TYPE: (tb_project, "PP"), ep_project.TYPE: (ep_project, "PE"),
                    st_project.TYPE: (st_project, "CS")}
        from openfemconex import truss_project as tr_project

        if kind in (*tr_project.KINDS, tr_project.TYPE):
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == tr_project.TYPE) + 1
            while f"AA-{n}" in names:
                n += 1
            return tr_project.new_connection(f"AA-{n}", kind if kind in tr_project.KINDS
                                             else tr_project.KIND)
        from openfemconex import beam_on_column_project as bc_project

        if kind in (*bc_project.KINDS, bc_project.TYPE):
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == bc_project.TYPE) + 1
            while f"VSC-{n}" in names:
                n += 1
            return bc_project.new_connection(f"VSC-{n}", kind)
        from openfemconex import column_on_beam_project as cb_project

        if kind in (*cb_project.KINDS, cb_project.TYPE):
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == cb_project.TYPE) + 1
            while f"CV-{n}" in names:
                n += 1
            return cb_project.new_connection(f"CV-{n}", kind)
        from openfemconex import bracing_project as ar_project

        if kind in (*ar_project.KINDS, ar_project.TYPE):
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == ar_project.TYPE) + 1
            while f"AR-{n}" in names:
                n += 1
            return ar_project.new_connection(f"AR-{n}", kind)
        from openfemconex import chevron_project as ch_project

        if kind in (*ch_project.KINDS, ch_project.TYPE):
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == ch_project.TYPE) + 1
            while f"CH-{n}" in names:
                n += 1
            return ch_project.new_connection(f"CH-{n}", kind)
        from openfemconex import embedded_plate_project as pe_project

        if kind in (*pe_project.KINDS, pe_project.TYPE):
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == pe_project.TYPE) + 1
            while f"PE-{n}" in names:
                n += 1
            return pe_project.new_connection(f"PE-{n}", kind)
        from openfemconex import hss_joint_project as hj_project

        if kind in (*hj_project.KINDS, hj_project.TYPE):
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == hj_project.TYPE) + 1
            while f"NA-{n}" in names:
                n += 1
            return hj_project.new_connection(f"NA-{n}", kind)
        from openfemconex import gusset_joint_project as gj_project

        if kind in (*gj_project.ALL_KINDS, gj_project.TYPE):
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == gj_project.TYPE) + 1
            while f"NC-{n}" in names:
                n += 1
            return gj_project.new_connection(f"NC-{n}", kind)
        from openfemconex import hss_moment_project as mh_project

        if kind in (*mh_project.KINDS, mh_project.TYPE):
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == mh_project.TYPE) + 1
            while f"MT-{n}" in names:
                n += 1
            return mh_project.new_connection(f"MT-{n}", kind)
        from openfemconex import free_joint_project as fl_project

        if kind == fl_project.TYPE:
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == fl_project.TYPE) + 1
            while f"NL-{n}" in names:
                n += 1
            return fl_project.new_connection(f"NL-{n}")
        from openfemconex import hss_splice_project as hs_project

        if kind in (*hs_project.KINDS, hs_project.TYPE):
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == hs_project.TYPE) + 1
            while f"ET-{n}" in names:
                n += 1
            return hs_project.new_connection(f"ET-{n}", kind)
        from openfemconex import angle_splice_project as as_project

        if kind in (*as_project.KINDS, as_project.TYPE):
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == as_project.TYPE) + 1
            while f"EA-{n}" in names:
                n += 1
            return as_project.new_connection(f"EA-{n}", kind if kind in as_project.KINDS
                                             else as_project.KIND_2L)
        if kind in sp_project.KINDS:
            member, configuration = sp_project.KINDS[kind]
            prefix = "EV" if member == "beam" else "EC"
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == sp_project.TYPE
                    and (c.get("member") or "beam") == member) + 1
            while f"{prefix}-{n}" in names:
                n += 1
            return sp_project.new_connection(f"{prefix}-{n}", member, configuration)
        from openfemconex import welded_moment as wm

        if kind in wm.KINDS:
            names = {c.get("name") for c in existing}
            n = sum(1 for c in existing if c.get("type") == ep_project.TYPE
                    and not ep_project.is_end_plate(c)) + 1
            while f"{wm.PREFIX}-{n}" in names:
                n += 1
            return wm.new_connection(f"{wm.PREFIX}-{n}", kind)
        configuration = SHEAR_CONFIGURATIONS.get(kind, "")
        if configuration:
            kind = st_project.TYPE
        if kind not in projects:
            raise ValueError(f"tipo de conexión desconocido: {kind}")
        module, prefix = projects[kind]
        names = {c.get("name") for c in existing}
        n = sum(1 for c in existing if c.get("type") == kind) + 1
        while f"{prefix}-{n}" in names:
            n += 1
        if configuration:
            return module.new_connection(f"{prefix}-{n}", configuration)
        return module.new_connection(f"{prefix}-{n}")

    def _start(self, kind: str, existing: list[dict[str, Any]], units: str = ""
               ) -> dict[str, Any]:
        """A connection of a type, or the free joint of a type (``free:`` before its key)."""
        if kind.startswith(FREE):
            return self._new_free_joint(self.new_connection(kind.removeprefix(FREE)), existing,
                                        units)
        return self._new_connection(kind, existing)

    def add_connection(self, kind: str) -> int:
        """Add a connection; returns its index in :meth:`connections` (-1: the base plate)."""
        if kind == "base_plate":
            return self._add_base({k: TEMPLATE[k] for k in base_plates.BLOCKS})
        conns = self.connections()
        self.left_out = []
        conns.append(self._start(kind, conns))
        self._set_connections(conns)
        return len(conns) - 1

    def _add_base(self, project: dict[str, Any], name: str = "") -> int:
        """Add the base plate of a tree in the format of OpenConex; returns its index."""
        units = display_units(self.data.get("info", {}).get("units", "SI_kN_m"))
        if project.get("base_plate") is TEMPLATE["base_plate"] and units != display_units(
                "SI_kN_m"):
            project = convert_data(project, units)
        index = self._insert_base(self.data, project, name)
        self._base_added(index)
        return index

    def _base_added(self, index: int) -> None:
        if len(self.base_indexes()) == 1:
            self.active = index
            self._touch()
        else:  # the results of the one being edited still apply
            self._connections_edited()

    @staticmethod
    def _insert_base(data: dict[str, Any], project: dict[str, Any], name: str = "") -> int:
        if not base_plates.indexes(data):
            for key in base_plates.additions(data, -1):  # left by one removed before
                del data[KEY][key]
            data.update({k: copy.deepcopy(project[k]) for k in base_plates.BLOCKS
                         if k in project})
            own = {k: copy.deepcopy(v) for k, v in (project.get(KEY) or {}).items()
                   if k not in base_plates.NOT_OWN}
            if own:
                data.setdefault(KEY, {}).update(own)
            return -1
        conns = data.setdefault(KEY, {}).setdefault("connections", [])
        names = {str(c.get("name") or "") for c in conns}
        if base_plates.TYPE in data:
            names.add(base_plates.name_of(data, -1) or "PB-1")
        conns.append(base_plates.entry(project, templates.free_name(name or "PB-1", names)))
        return len(conns) - 1

    def duplicate_connection(self, index: int) -> int:
        """Copy a connection with its loads, at the end of the list; returns its index."""
        if base_plates.exists(self.data, index):
            return self._add_base(base_plates.tree(self.data, index), self.base_name(index))
        conns = self.connections()
        twin = copy.deepcopy(conns[index])
        twin["name"] = templates.free_name(str(twin.get("name") or ""),
                                           {str(c.get("name") or "") for c in conns})
        conns.append(twin)
        self._set_connections(conns)
        return len(conns) - 1

    def add_template(self, template: templates.Template) -> int:
        """Add the connection of a template; returns its index (-1: the base plate).

        ``conflicts`` lists the materials and sections that the project defines in
        another way: the ones of the project stay."""
        self.conflicts = self._merge_template(self.data, template)
        index = self._insert_template(self.data, template)
        if template.base_plate:
            self._base_added(index)
        else:
            self._connections_edited()
        return index

    def import_connections(self, items: Iterable[Imported],
                           prepare: Callable[[Restored], None] | None = None
                           ) -> Restored | None:
        """Add several connections, or change the loads of the ones in the project, as one
        change. ``conflicts`` as in :meth:`add_template`."""
        before, data = self._last, copy.deepcopy(self.data)
        conflicts: list[str] = []
        for item in items:
            if item.index is not None:
                target = base_plates.holder(data, item.index) if item.base else (
                    data[KEY]["connections"][item.index])
                for key in ("cases", "combinations"):
                    target[key] = copy.deepcopy(item.data[key])
            elif item.base:
                conflicts += base_plates.merge_library(data, item.data)
                self._insert_base(data, item.data, item.name)
            else:
                conns = data.setdefault(KEY, {}).setdefault("connections", [])
                conns.append({**copy.deepcopy(item.data), "name": templates.free_name(
                    item.name, {str(c.get("name") or "") for c in conns})})
        self.conflicts = list(dict.fromkeys(conflicts))
        if data == self.data:
            return None
        self.data = data
        self._record()
        return self._jump(before, prepare)

    @staticmethod
    def _template_blocks(data: dict[str, Any], template: templates.Template) -> dict[str, Any]:
        """Data of the template in the units of the project."""
        blocks = copy.deepcopy(template.data)
        units = data.get("info", {}).get("units", "SI_kN_m")
        return blocks if template.units == units else convert_data(blocks, display_units(units))

    @classmethod
    def _merge_template(cls, data: dict[str, Any], template: templates.Template) -> list[str]:
        if not template.base_plate:
            return []
        return base_plates.merge_library(data, cls._template_blocks(data, template))

    @classmethod
    def _insert_template(cls, data: dict[str, Any], template: templates.Template) -> int:
        """Put the connection of a template in a project tree."""
        blocks = cls._template_blocks(data, template)
        if not template.base_plate:
            conns = data.setdefault(KEY, {}).setdefault("connections", [])
            blocks["name"] = templates.free_name(
                str(blocks.get("name") or template.name),
                {str(c.get("name") or "") for c in conns})
            conns.append(blocks)
            return len(conns) - 1
        name = str((blocks.get(KEY) or {}).get("connection") or template.name)
        return cls._insert_base(data, blocks, name)

    def set_connection(self, index: int, data: dict[str, Any]) -> None:
        conns = self.connections()
        if conns[index] == data:
            return
        conns[index] = copy.deepcopy(data)
        self._set_connections(conns)

    def remove_connection(self, index: int) -> None:
        """Remove a connection (-1: the first base plate); the last one stays."""
        conns = self.connections()
        if len(conns) + int(base_plates.TYPE in self.data) <= 1:
            raise ValueError(tr("el proyecto necesita al menos una conexión"))
        if index < 0:
            for key in base_plates.BLOCKS:
                self.data.pop(key, None)
            for key in base_plates.additions(self.data, -1):
                del self.data[KEY][key]
            if self.data.get(KEY) == {}:
                del self.data[KEY]
            self._base_removed(index)
            return
        base = conns[index].get("type") == base_plates.TYPE
        del conns[index]
        if not base:
            if self.active > index:
                self.active -= 1
            self._set_connections(conns)
            return
        self.data[KEY]["connections"] = conns
        if not conns:
            del self.data[KEY]["connections"]
        if not self.data[KEY]:
            del self.data[KEY]
        self._base_removed(index)

    def _base_removed(self, index: int) -> None:
        if self.active == index:
            self.reports, self.brace_curves, self._solved = {}, {}, None
            self.active = self._first_base()
            self.mesh = None
            self._validate()
            self._swap_results()
            self.stale = False
            self._record()
            self.loaded.emit()
            self.connections_changed.emit()
            self.changed.emit()
            self.results_changed.emit()
            return
        if 0 <= index < self.active:
            self.active -= 1
        self._connections_edited()

    def _set_connections(self, conns: list[dict[str, Any]]) -> None:
        ext = self.data.setdefault(KEY, {})
        if conns:
            ext["connections"] = copy.deepcopy(conns)
        else:
            ext.pop("connections", None)
        if not ext:
            del self.data[KEY]
        self._connections_edited()

    def _connections_edited(self) -> None:
        self._record()
        self.connections_changed.emit()
        self.changed.emit()

    # ---------------------------------------------------------------- libraries
    def steel_names(self) -> list[str]:
        """Built-in steels and the ones defined in the project."""
        return list(STEELS) + [m["name"] for m in self.data.get("materials", [])
                               if m.get("name") not in STEELS]

    def rod_names(self) -> list[str]:
        own = [b["name"] for b in self.data.get("bolts", []) if b.get("name") not in BOLTS]
        return [n for n in BOLTS if "F1554" in n] + own

    def custom_sections(self) -> dict[str, dict[str, Any]]:
        """Custom W-shapes of the project by label."""
        out = {}
        for sec in self.data.get("sections", []):
            if sec.get("type") == "W":
                try:
                    out[WSectionInput.model_validate(sec).label()] = sec
                except Exception:  # an invalid entry is reported by the validation
                    continue
        return out

    def column_label(self) -> str:
        return self.section_label(self.get("base_plate", "column", ""))

    @staticmethod
    def section_label(col: Any) -> str:
        """Text of a column: a designation or a custom section."""
        if isinstance(col, dict):
            try:
                return WSectionInput.model_validate(col).label()
            except Exception:
                return str(col.get("name", ""))
        return str(col)

    def column_grade(self) -> str:
        col = self.get("base_plate", "column", "")
        if isinstance(col, dict):
            return str(col.get("grade", ""))
        return str(self.get("base_plate", "column_grade", "ASTM A992"))

    def set_column(self, label: str, grade: str | None = None) -> None:
        """Column by label: a custom section of the project or the AISC catalog."""
        grade = grade or self.column_grade()
        custom = self.custom_sections().get(label)
        bp = self._holder("base_plate").setdefault("base_plate", {})
        if custom is not None:
            bp["column"] = {**copy.deepcopy(custom), "grade": grade}
        else:
            bp["column"] = label
            bp["column_grade"] = grade
        self._touch()

    def set_library(self, materials: list[dict[str, Any]], laws: dict[str, Any],
                    bolts: list[dict[str, Any]], renames: dict[str, str]) -> None:
        """Replace the project steels, their FEM laws and the rod grades.

        ``renames`` maps old to new material names; references follow the new name.
        """
        self._rename_grades(renames)
        for key, value in (("materials", materials), ("bolts", bolts)):
            if value:
                self.data[key] = copy.deepcopy(value)
            else:
                self.data.pop(key, None)
        ext = self.data.setdefault(KEY, {})
        if laws:
            ext["materials"] = copy.deepcopy(laws)
        else:
            ext.pop("materials", None)
        if not ext:
            del self.data[KEY]
        self._touch()

    def used_grades(self) -> set[str]:
        """Steels and rod grades that the base plates of the project use."""
        return {g for i in self.base_indexes() for g in base_plates.grades(
            base_plates.holder(self.data, i), base_plates.additions(self.data, i))}

    def _rename_grades(self, renames: dict[str, str]) -> None:
        if not renames:
            return
        blocks = list(self.data.get("sections", []))
        for index in self.base_indexes():
            bp = base_plates.holder(self.data, index)["base_plate"]
            own = base_plates.additions(self.data, index)
            blocks += [bp, bp.get("shear_lug") or {}, own.get("stiffeners") or {}]
            if isinstance(bp.get("column"), dict):
                blocks.append(bp["column"])
        for block in blocks:
            for key in ("grade", "column_grade", "plate_grade", "rod_grade"):
                if block.get(key) in renames:
                    block[key] = renames[block[key]]

    def set_sections(self, sections: list[dict[str, Any]], renames: dict[str, str],
                     use: str | None = None) -> None:
        """Replace the custom sections; ``use`` makes one of them the column of the base
        plate being edited."""
        if sections:
            self.data["sections"] = copy.deepcopy(sections)
        else:
            self.data.pop("sections", None)
        labels = {WSectionInput.model_validate(s).label(): s for s in sections
                  if s.get("type") == "W"}
        for index in self.base_indexes():
            bp = base_plates.holder(self.data, index)["base_plate"]
            chosen = use if index == self.active else None
            current = self.section_label(bp.get("column", ""))
            target = chosen or renames.get(current, current)
            if target in labels and (chosen or isinstance(bp.get("column"), dict)):
                bp["column"] = copy.deepcopy(labels[target])
            cross = base_plates.additions(self.data, index).get("column")
            if cross and cross.get("cross") in renames:
                cross["cross"] = renames[cross["cross"]]
        self._touch()

    @property
    def units(self) -> UnitSystem:
        """Display units of the project: every length in mm or in."""
        name = self.data.get("info", {}).get("units", "SI_kN_m")
        return display_units(name if isinstance(name, str) else "SI_kN_m")

    def set_units(self, name: str) -> None:
        """Change the unit system and rewrite every value of the project in it."""
        if self.data.get("info", {}).get("units") == name:
            return
        self.data = convert_data(self.data, display_units(name))
        self.data.setdefault("info", {})["units"] = name
        self._touch()
        self.loaded.emit()  # the forms show the converted values

    def set_cases(self, cases: list[dict[str, Any]]) -> None:
        if cases != self.block("cases"):
            self._holder("cases")["cases"] = cases
            self._touch()

    def set_combinations(self, include_code: bool, custom: list[dict[str, Any]]) -> None:
        """Generated ASCE 7 combinations on or off, and the user's own combinations."""
        combos = self._holder("combinations").setdefault("combinations", {})
        before = copy.deepcopy(combos)
        combos["include_code"] = include_code
        if include_code:
            del combos["include_code"]  # the default
        if custom:
            combos["custom"] = copy.deepcopy(custom)
        else:
            combos.pop("custom", None)
        if combos != before:
            self._touch()

    def set_combination_option(self, key: str, value: Any) -> None:
        """``SDS``, ``rho``, ``omega0`` of the generated combinations; None removes it."""
        combos = self._holder("combinations").setdefault("combinations", {})
        if combos.get(key) == value:
            return
        if value is None:
            combos.pop(key, None)
        else:
            combos[key] = value
        self._touch()

    def set_methods(self, methods: list[str]) -> None:
        combos = self._holder("combinations").setdefault("combinations", {})
        if combos.get("methods") != methods:
            combos["methods"] = methods
            self._touch()

    def set_setting(self, name: str, value: Any) -> None:
        if getattr(self.settings, name) != value:
            setattr(self.settings, name, value)
            self.mark_stale(mesh=name in ("size", "layers", "fast"))
            self.changed.emit()

    def _touch(self) -> None:
        self._record()
        self._validate()
        self.mark_stale(mesh=True)
        self.changed.emit()

    def mark_stale(self, mesh: bool = False) -> None:
        if mesh:
            self.mesh = None
        if self.reports and not self.stale:
            self.stale = True
            self.results_changed.emit()

    def _validate(self) -> None:
        if not self.has_base_plate:
            self.project = self.model = None
            self.error = tr("el proyecto no tiene placa base")
            return
        try:
            base, ext = split_data(self._base_tree())
            self.project = Project.model_validate(base)
            self.extras = parse_extras(self.project, ext)
            self.model = self.study().model()
            self.project.load_combinations()
            self.error = ""
        except Exception as exc:
            self.project = self.model = None
            first = str(exc).strip().splitlines()
            self.error = " ".join(line.strip() for line in first[:3]) or type(exc).__name__

    # ---------------------------------------------------------------- analysis
    def study(self) -> Study:
        if self.project is None:
            raise ValueError(self.error or tr("proyecto no válido"))
        return Study(self.project, self.settings, self.extras)

    def study_of(self, index: int) -> Study:
        """The study of any base plate; raises when its data are not valid."""
        if index == self.active:
            return self.study()
        base, ext = split_data(base_plates.tree(self.data, index))
        project = Project.model_validate(base)
        return Study(project, self.settings, parse_extras(project, ext))

    @property
    def valid(self) -> bool:
        return self.project is not None and self.model is not None

    def output_dir(self) -> Path:
        if self.path is not None:
            # absolute: the reports point at their images with file URLs
            path = self.path.resolve()
            return path.with_name(path.stem + "_fem")
        if self._tmp is None:
            self._tmp = tempfile.TemporaryDirectory(prefix="openfemconex_")
        return Path(self._tmp.name)

    def base_dir(self) -> Path:
        """Folder of the files of the base plate being edited: the one of the project for
        the first, and one with its name for the others, as every connection of the list."""
        if self.active < 0:
            return self.output_dir()
        return self.output_dir() / re.sub(r"[^A-Za-z0-9_-]+", "_", self.base_name(self.active))

    def set_report(self, name: str, report: ComboReport) -> None:
        self.reports[name] = report
        self.stale = False
        self._solved = self._base_key()
        self.results_changed.emit()

    def set_brace_curve(self, curve: Any) -> None:
        self.brace_curves[curve.key] = curve
        self.results_changed.emit()

    def curve_list(self) -> list:
        return [self.brace_curves[k] for k in sorted(self.brace_curves)]

    def clear_results(self) -> None:
        self.brace_curves = {}
        self.reports, self.stale = {}, False
        self.results_changed.emit()

    def title(self) -> str:
        name = self.path.name if self.path else tr("sin título")
        return f"{name}{' *' if self.dirty else ''} — OpenFEMConex {__version__}"


def _compare(before: dict[str, Any], after: dict[str, Any], active: int) -> Restored:
    """Which connection differs between two project trees; ``active`` is the base plate
    being edited, where a change of the library is shown."""
    old = (before.get(KEY) or {}).get("connections") or []
    new = (after.get(KEY) or {}).get("connections") or []
    had, has = base_plates.TYPE in before, base_plates.TYPE in after
    structural = len(old) != len(new) or had != has
    if had != has:
        return Restored(-1 if has else None, structural)
    if old != new:
        first = next((i for i, (a, b) in enumerate(zip(old, new, strict=False)) if a != b),
                     min(len(old), len(new)))
        many = sum(a != b for a, b in zip(old, new, strict=False)) > 1 and not structural
        gone = len(new) < len(old)
        return Restored(None if gone or many else first, structural)
    if has and _first_part(before) != _first_part(after):
        return Restored(-1, structural)
    same = _library(before) == _library(after)
    return Restored(None if same or not base_plates.exists(after, active) else active,
                    structural)


def _first_part(data: dict[str, Any]) -> tuple[Any, ...]:
    return (*(data.get(k) for k in base_plates.BLOCKS), base_plates.additions(data, -1))


def _library(data: dict[str, Any]) -> tuple[Any, ...]:
    return (*(data.get(k) for k in base_plates.SHARED),
            (data.get(KEY) or {}).get(base_plates.LAWS))
