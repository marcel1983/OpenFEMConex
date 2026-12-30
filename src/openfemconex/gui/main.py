# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Main window: ribbon by stage, project tree, 3D view, properties and solver log."""

from __future__ import annotations

import re
import shutil
import sys
from html import escape
from pathlib import Path

from openconex.report.builder import fmt
from openconex.units import Kind
from PySide6.QtCore import QEvent, QObject, QProcess, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QKeySequence,
    QPageLayout,
    QPageSize,
    QShortcut,
    QTextDocument,
)
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QComboBox,
    QDockWidget,
    QDoubleSpinBox,
    QFileDialog,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from openfemconex import __version__, base_plates, templates, verdict
from openfemconex.checks import EDITIONS
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.angle_splice_panel import AngleSpliceEditor
from openfemconex.gui.angle_splice_window import MODE as ANG_MODE
from openfemconex.gui.angle_splice_window import AngleSpliceWindow
from openfemconex.gui.batch_window import BatchWindow
from openfemconex.gui.beam_on_column_panel import BeamOnColumnEditor
from openfemconex.gui.beam_on_column_window import MODE as BC_MODE
from openfemconex.gui.beam_on_column_window import BeamOnColumnWindow
from openfemconex.gui.brace_panel import BraceEditor
from openfemconex.gui.bracing_panel import BracingEditor
from openfemconex.gui.bracing_window import MODE as AR_MODE
from openfemconex.gui.bracing_window import BracingWindow
from openfemconex.gui.chevron_panel import ChevronEditor
from openfemconex.gui.chevron_window import MODE as CH_MODE
from openfemconex.gui.chevron_window import ChevronWindow
from openfemconex.gui.column_on_beam_panel import ColumnOnBeamEditor
from openfemconex.gui.column_on_beam_window import MODE as CB_MODE
from openfemconex.gui.column_on_beam_window import ColumnOnBeamWindow
from openfemconex.gui.connection_picker import ConnectionPicker, type_icon, type_title
from openfemconex.gui.drawing_dialog import DrawingWindow
from openfemconex.gui.embedded_plate_panel import EmbeddedPlateEditor
from openfemconex.gui.embedded_plate_window import MODE as PE_MODE
from openfemconex.gui.embedded_plate_window import EmbeddedPlateWindow
from openfemconex.gui.end_plate_panel import EndPlateEditor
from openfemconex.gui.end_plate_window import MODE as EP_MODE
from openfemconex.gui.end_plate_window import EndPlateWindow
from openfemconex.gui.free_joint_panel import FreeJointEditor
from openfemconex.gui.free_joint_window import MODE as FL_MODE
from openfemconex.gui.free_joint_window import FreeJointWindow
from openfemconex.gui.gusset_joint_panel import GussetJointEditor
from openfemconex.gui.gusset_joint_window import MODE as GJ_MODE
from openfemconex.gui.gusset_joint_window import GussetJointWindow
from openfemconex.gui.help import HelpDialog, about, topics
from openfemconex.gui.hss_joint_panel import HSSJointEditor
from openfemconex.gui.hss_joint_window import MODE as HJ_MODE
from openfemconex.gui.hss_joint_window import HSSJointWindow
from openfemconex.gui.hss_moment_panel import HSSMomentEditor
from openfemconex.gui.hss_moment_window import MODE as MH_MODE
from openfemconex.gui.hss_moment_window import HSSMomentWindow
from openfemconex.gui.hss_splice_panel import HSSSpliceEditor
from openfemconex.gui.hss_splice_window import MODE as HSS_MODE
from openfemconex.gui.hss_splice_window import HSSSpliceWindow
from openfemconex.gui.icons import app_icon, icon
from openfemconex.gui.import_dialog import ImportWindow
from openfemconex.gui.library import ColumnPanel, MaterialsDialog, SectionsDialog
from openfemconex.gui.panels import (
    FIELD_HELP,
    HAIRPIN_FIELDS,
    LUG_FIELDS,
    PEDESTAL_FIELDS,
    SECTIONS,
    STIFFENER_FIELDS,
    AnalysisPanel,
    AnchorTable,
    BlockForm,
    FormPanel,
    LoadsPanel,
    unit_presets,
)
from openfemconex.gui.progress import SolveProgress
from openfemconex.gui.ribbon import STYLE as RIBBON_STYLE
from openfemconex.gui.ribbon import Ribbon
from openfemconex.gui.shear_tab_panel import ShearTabEditor
from openfemconex.gui.shear_tab_window import MODE as ST_MODE
from openfemconex.gui.shear_tab_window import ShearTabWindow
from openfemconex.gui.splice_panel import SpliceEditor
from openfemconex.gui.splice_window import MODE as SP_MODE
from openfemconex.gui.splice_window import SpliceWindow
from openfemconex.gui.stages import (
    BATCH_TIP,
    StageActions,
    add_analysis_tab,
    add_loads_tab,
    add_report_tab,
)
from openfemconex.gui.state import ProjectState
from openfemconex.gui.theme import apply_theme, settings, templates_dir
from openfemconex.gui.through_bolt_panel import ThroughBoltEditor
from openfemconex.gui.truss_panel import TrussEditor
from openfemconex.gui.truss_window import MODE as TR_MODE
from openfemconex.gui.truss_window import TrussWindow
from openfemconex.gui.updates import UpdateWindow
from openfemconex.gui.viewer import FIELDS, Viewer
from openfemconex.gui.worker import SolveWorker
from openfemconex.i18n import LANGUAGES, language, set_language, tr
from openfemconex.report import check_title, clause_text, expression_text
from openfemconex.runner import CcxError, find_ccx
from openfemconex.through_bolt_project import combinations as tb_combinations
from openfemconex.through_bolt_project import summary as tb_summary
from openfemconex.units import display_units

EDITION_LABELS = {"current": "AISC 360-22 / ACI 318-19", "dg1-2ed": "DG1 2nd ed. (360-05 / 318-08)"}
_LATEX = [(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)"), (r"\\sqrt\{([^{}]*)\}", r"√(\1)"),
          (r"\\left|\\right|\\,|\\ ", " "), (r"\\phi", "φ"), (r"\\psi", "ψ"), (r"\\mu", "μ"),
          (r"\\pi", "π"), (r"\\theta", "θ"), (r"\\Omega", "Ω"), (r"\\varepsilon", "ε"),
          (r"\\lambda", "λ"), (r"\\beta", "β"),
          (r"\\gamma", "γ"), (r"\\eta", "η"), (r"\\le", "≤"), (r"\\ge", "≥"), (r"\\min", "min"),
          (r"\\max", "max"), (r"\\sin", "sin"), (r"[{}]", ""), (r"\\", "")]


def plain_math(latex: str) -> str:
    """Readable text for a LaTeX fragment (the full report uses MathML)."""
    text = re.sub(r"\\text\{([^{}]*)\}", r"\1", latex)
    text = re.sub(r"([_^])\{([^{}]*)\}", r"\1\2", text)
    for _ in range(3):  # a root inside a fraction, and the other way round
        for pattern, repl in _LATEX[:2]:
            text = re.sub(pattern, repl, text)
    for pattern, repl in _LATEX[2:]:
        text = re.sub(pattern, repl, text)
    return re.sub(r"\s+", " ", text).strip()


BASE_PLATE_HELP = {k: v for k, v in FIELD_HELP.items() if "/" not in k}
"""Help topic (file prefix) and section of each page of the base plate (F1)."""


class FieldUndo(QObject):
    """Ctrl+Z inside a text field: first what is typed there, then the project.

    A text field keeps the keys of undo and redo for itself even when it has nothing to
    undo. This lets them through to the window in that case. A value already accepted
    is a change of the project, so the field forgets it.
    """

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        QApplication.instance().focusChanged.connect(self._focus_changed)

    def _focus_changed(self, old: QWidget | None, new: QWidget | None) -> None:
        if old is not None:
            old.removeEventFilter(self)
            self._forget(old)
        if new is not None:
            new.installEventFilter(self)

    @staticmethod
    def _line_edit(widget: QObject) -> QLineEdit | None:
        """The text field of a widget (a spin box and a combo box have one inside)."""
        if isinstance(widget, QLineEdit):
            return widget
        if isinstance(widget, (QAbstractSpinBox, QComboBox)):
            return widget.findChild(QLineEdit)
        return None

    def _forget(self, widget: QObject) -> None:
        if not isValid(widget):  # the field of a table cell goes away when accepted
            return
        edit = self._line_edit(widget)
        if edit is not None and edit.isUndoAvailable():
            edit.setText(edit.text())

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 (Qt API)
        if event.type() == QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Return,
                                                                    Qt.Key.Key_Enter):
            QTimer.singleShot(0, lambda: self._forget(watched))  # once it is accepted
            return False
        if event.type() != QEvent.Type.ShortcutOverride:
            return False
        edit = self._line_edit(watched)
        if edit is None:
            return False
        undo = event.matches(QKeySequence.StandardKey.Undo)
        redo = event.matches(QKeySequence.StandardKey.Redo)
        if (undo and not edit.isUndoAvailable()) or (redo and not edit.isRedoAvailable()):
            event.ignore()
            return True
        return False


class MainWindow(EndPlateWindow, ShearTabWindow, SpliceWindow, TrussWindow,
                 AngleSpliceWindow, HSSSpliceWindow, ColumnOnBeamWindow, BracingWindow,
                 ChevronWindow, EmbeddedPlateWindow, HSSJointWindow, GussetJointWindow,
                 BeamOnColumnWindow, HSSMomentWindow, FreeJointWindow, BatchWindow,
                 ImportWindow, DrawingWindow, UpdateWindow, QMainWindow):
    WORKERS = ("tb_worker", "ep_worker", "st_worker", "sp_worker", "tr_worker",
               "ang_worker", "hss_worker", "cb_worker", "ar_worker", "ch_worker",
               "pe_worker", "hj_worker", "gj_worker", "bc_worker", "fl_worker", "mh_worker")
    """CalculiX runs of each connection type (None when idle); ``worker`` is the base
    plate's."""

    def __init__(self) -> None:
        super().__init__()
        self.dark = settings().value("dark", False, type=bool)
        self.state = ProjectState()
        self.tb = ThroughBoltEditor(self.state)
        self.ep = EndPlateEditor(self.state)
        self.st = ShearTabEditor(self.state)
        self.sp = SpliceEditor(self.state)
        self.tr = TrussEditor(self.state)
        self.ang = AngleSpliceEditor(self.state)
        self.hss = HSSSpliceEditor(self.state)
        self.cb = ColumnOnBeamEditor(self.state)
        self.ar = BracingEditor(self.state)
        self.ch = ChevronEditor(self.state)
        self.pe = EmbeddedPlateEditor(self.state)
        self.hj = HSSJointEditor(self.state)
        self.gj = GussetJointEditor(self.state)
        self.bc = BeamOnColumnEditor(self.state)
        self.mh = HSSMomentEditor(self.state)
        self.fl = FreeJointEditor(self.state)
        self.mode = "base_plate"
        """Type of the connection being edited: ``base_plate``, ``through_bolt``,
        ``moment_end_plate``, ``shear_tab``, ``splice``, ``truss_support``,
        ``angle_splice``, ``hss_splice``, ``column_on_beam``, ``bracing``,
        ``chevron``, ``embedded_plate``, ``hss_joint``, ``gusset_joint``,
        ``beam_on_column``, ``hss_moment`` or ``free_joint``."""
        self.worker: SolveWorker | None = None
        self._restoring = False
        """An undo or a redo is putting the data back."""
        self.undo_buttons: list[QToolButton] = []
        self.redo_buttons: list[QToolButton] = []
        """The same button in the ribbon of each connection type."""
        self._view = "model"
        self._edges = False
        self._current_combo: str | None = None
        self.setWindowIcon(app_icon())
        self.resize(1500, 920)

        self.viewer = Viewer()
        self.viewer.options_changed.connect(lambda: self._refresh_view())
        self.loads = LoadsPanel(self.state)
        self.central = QStackedWidget()
        self.central.addWidget(self.viewer)
        self.central.addWidget(self.loads)
        self.central.addWidget(self.tb.combinations)
        self.central.addWidget(self.ep.combinations)
        self.central.addWidget(self.st.combinations)
        self.central.addWidget(self.sp.combinations)
        self.central.addWidget(self.tr.combinations)
        self.central.addWidget(self.ang.combinations)
        self.central.addWidget(self.hss.combinations)
        self.central.addWidget(self.cb.combinations)
        self.central.addWidget(self.ar.combinations)
        self.central.addWidget(self.ch.combinations)
        self.central.addWidget(self.pe.combinations)
        self.central.addWidget(self.hj.combinations)
        self.central.addWidget(self.gj.combinations)
        self.central.addWidget(self.bc.combinations)
        self.central.addWidget(self.mh.combinations)
        self.central.addWidget(self.fl.combinations)
        self.setCentralWidget(self.central)

        self._build_status()  # first: the other parts may report through it
        self._build_docks()
        self._build_ribbon()
        self._build_tb_ribbon()
        self._build_ep_ribbon()
        self._build_st_ribbon()
        self._build_sp_ribbon()
        self._build_tr_ribbon()
        self._build_ang_ribbon()
        self._build_hss_ribbon()
        self._build_cb_ribbon()
        self._build_ar_ribbon()
        self._build_ch_ribbon()
        self._build_pe_ribbon()
        self._build_hj_ribbon()
        self._build_gj_ribbon()
        self._build_bc_ribbon()
        self._build_mh_ribbon()
        self._build_fl_ribbon()

        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(250)
        self._refresh_timer.timeout.connect(self._refresh_view)
        self.solve_progress = SolveProgress(self)
        self.solve_progress.cancel_requested.connect(self.stop)
        self._progress_timer = QTimer(self)
        self._progress_timer.setInterval(500)
        self._progress_timer.timeout.connect(self._poll_progress)

        self.state.changed.connect(self._on_changed)
        self.state.results_changed.connect(self._on_results)
        self.state.loaded.connect(self._on_loaded)
        self.state.connections_changed.connect(self._fill_tree)
        self.tb.changed.connect(self._show_tb_view)
        self.tb.results_changed.connect(self._on_tb_results)
        self.ep.changed.connect(self._show_ep_view)
        self.ep.results_changed.connect(self._on_ep_results)
        self.st.changed.connect(self._show_st_view)
        self.st.results_changed.connect(self._on_st_results)
        self.sp.changed.connect(self._show_sp_view)
        self.sp.results_changed.connect(self._on_sp_results)
        self.tr.changed.connect(self._show_tr_view)
        self.tr.results_changed.connect(self._on_tr_results)
        self.ang.changed.connect(self._show_ang_view)
        self.ang.results_changed.connect(self._on_ang_results)
        self.hss.changed.connect(self._show_hss_view)
        self.hss.results_changed.connect(self._on_hss_results)
        self.cb.changed.connect(self._show_cb_view)
        self.cb.results_changed.connect(self._on_cb_results)
        self.ar.changed.connect(self._show_ar_view)
        self.ar.results_changed.connect(self._on_ar_results)
        self.ch.changed.connect(self._show_ch_view)
        self.ch.results_changed.connect(self._on_ch_results)
        self.pe.changed.connect(self._show_pe_view)
        self.pe.results_changed.connect(self._on_pe_results)
        self.hj.changed.connect(self._show_hj_view)
        self.hj.results_changed.connect(self._on_hj_results)
        self.gj.changed.connect(self._show_gj_view)
        self.gj.results_changed.connect(self._on_gj_results)
        self.bc.changed.connect(self._show_bc_view)
        self.bc.results_changed.connect(self._on_bc_results)
        self.mh.changed.connect(self._show_mh_view)
        self.mh.results_changed.connect(self._on_mh_results)
        self.fl.changed.connect(self._show_fl_view)
        self.fl.selected.connect(self._show_fl_view)
        self.fl.results_changed.connect(self._on_fl_results)
        self._on_loaded()
        self._on_changed()
        self._on_results()
        apply_theme(self.dark)
        self.viewer.set_dark(self.dark)
        self.ribbon.setStyleSheet(RIBBON_STYLE)
        self.tb_ribbon.setStyleSheet(RIBBON_STYLE)
        self.ep_ribbon.setStyleSheet(RIBBON_STYLE)
        self.st_ribbon.setStyleSheet(RIBBON_STYLE)
        self.sp_ribbon.setStyleSheet(RIBBON_STYLE)
        self.tr_ribbon.setStyleSheet(RIBBON_STYLE)
        self.ang_ribbon.setStyleSheet(RIBBON_STYLE)
        self.hss_ribbon.setStyleSheet(RIBBON_STYLE)
        self.cb_ribbon.setStyleSheet(RIBBON_STYLE)
        self.ar_ribbon.setStyleSheet(RIBBON_STYLE)
        self.ch_ribbon.setStyleSheet(RIBBON_STYLE)
        self.pe_ribbon.setStyleSheet(RIBBON_STYLE)
        self.hj_ribbon.setStyleSheet(RIBBON_STYLE)
        self.gj_ribbon.setStyleSheet(RIBBON_STYLE)
        self.bc_ribbon.setStyleSheet(RIBBON_STYLE)
        self.mh_ribbon.setStyleSheet(RIBBON_STYLE)
        self.fl_ribbon.setStyleSheet(RIBBON_STYLE)
        f1 = QShortcut(QKeySequence(Qt.Key.Key_F1), self)
        f1.setContext(Qt.ShortcutContext.ApplicationShortcut)
        f1.activated.connect(self.context_help)
        for keys, slot in (("Ctrl+Z", self.undo), ("Ctrl+Y", self.redo),
                           ("Ctrl+Shift+Z", self.redo)):
            QShortcut(QKeySequence(keys), self).activated.connect(slot)
        self._field_undo = FieldUndo(self)
        self._init_batch()

    # ------------------------------------------------------------------ construction
    def _build_docks(self) -> None:
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemClicked.connect(self._tree_clicked)
        left = QDockWidget(tr("Proyecto"), self)
        left.setObjectName("dockProject")
        left.setWidget(self.tree)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, left)

        self.properties = QStackedWidget()
        self.forms: dict[str, FormPanel] = {}
        self.pages: dict[str, QWidget] = {}
        self.anchor_table = AnchorTable(self.state)
        self.pedestal_form = BlockForm(self.state, "pedestal", "Refuerzo del pedestal",
                                       PEDESTAL_FIELDS)
        self.stiffener_form = BlockForm(self.state, "stiffeners", "Rigidizadores",
                                        STIFFENER_FIELDS)
        self.cjp = QCheckBox(tr("Penetración completa (CJP)"))
        self.cjp.setToolTip(tr("Soldadura columna-placa de penetración completa: la resistencia "
                               "es la del metal base de la pared de la columna (AISC Tabla J2.5) "
                               "y no se usa el tamaño del filete"))
        self.cjp.toggled.connect(
            lambda on: self.state.set_ext("column_weld", "cjp" if on else None))
        self.state.loaded.connect(self._sync_cjp)
        additions = {"Anclajes": self.anchor_table}
        self.column_panel = ColumnPanel(self.state)
        for name, fields in SECTIONS.items():
            page = QWidget()
            box = QVBoxLayout(page)
            box.setContentsMargins(0, 0, 0, 0)
            if name == "Columna":
                box.addWidget(self.column_panel)
            else:
                self.forms[name] = FormPanel(self.state, name, fields)
                box.addWidget(self.forms[name])
                if name == "Soldadura":
                    self.forms[name].form.addRow("", self.cjp)
            if name in additions:
                box.addWidget(additions[name], 1)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            self.pages[name] = scroll
            self.properties.addWidget(scroll)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        holder = QWidget()
        box = QVBoxLayout(holder)
        box.addWidget(self.stiffener_form)
        box.addStretch(1)
        scroll.setWidget(holder)
        self.pages["Rigidizadores"] = scroll
        self.properties.addWidget(scroll)
        self.lug_form = BlockForm(self.state, "shear_lug", "Llave de cortante", LUG_FIELDS,
                                  section="base_plate")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        holder = QWidget()
        box = QVBoxLayout(holder)
        box.addWidget(self.lug_form)
        box.addStretch(1)
        scroll.setWidget(holder)
        self.pages["Llave de cortante"] = scroll
        self.properties.addWidget(scroll)
        self.brace_editor = BraceEditor(self.state)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.brace_editor)
        self.pages["Arriostres"] = scroll
        self.properties.addWidget(scroll)
        note = QLabel(tr(
            "Las barras longitudinales a menos de 0.5·hef de los anclajes en tracción y "
            "desarrolladas sobre el cono trabajan como refuerzo de anclaje a tracción; los "
            "estribos superiores, como refuerzo de anclaje a cortante (ACI 318-19 §17.5.2.1). "
            "Si cumplen, reemplazan al arrancamiento del concreto. Requiere las dimensiones del "
            "pedestal (Geometría › Concreto)."))
        note.setWordWrap(True)
        self.hairpin_form = BlockForm(self.state, "hairpins", "Horquillas en U", HAIRPIN_FIELDS)
        hairpin_note = QLabel(tr(
            "Horquillas en U invertida sobre cada anclaje, con sus dos patas a cada lado del "
            "anclaje. Cuentan como refuerzo de anclaje a tracción si las patas quedan a menos "
            "de 0.5·hef y se desarrollan sobre y bajo el cono (ACI 318-19 §17.5.2.1). No "
            "requieren pedestal."))
        hairpin_note.setWordWrap(True)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        holder = QWidget()
        box = QVBoxLayout(holder)
        box.addWidget(self.pedestal_form)
        box.addWidget(note)
        box.addSpacing(12)
        box.addWidget(self.hairpin_form)
        box.addWidget(hairpin_note)
        box.addStretch(1)
        scroll.setWidget(holder)
        self.pages["Refuerzo del pedestal"] = scroll
        self.properties.addWidget(scroll)
        self.analysis_panel = AnalysisPanel(self.state)
        self.analysis_panel.solve_requested.connect(
            lambda: {"through_bolt": self.solve_tb, EP_MODE: self.solve_ep,
                     ST_MODE: self.solve_st, SP_MODE: self.solve_sp,
                     TR_MODE: self.solve_tr, ANG_MODE: self.solve_ang,
                     HSS_MODE: self.solve_hss, CB_MODE: self.solve_cb,
                     AR_MODE: self.solve_ar, CH_MODE: self.solve_ch,
                     PE_MODE: self.solve_pe, HJ_MODE: self.solve_hj,
                     GJ_MODE: self.solve_gj, BC_MODE: self.solve_bc,
                     MH_MODE: self.solve_mh, FL_MODE: self.solve_fl}.get(
                self.mode, self.solve)())
        self.analysis_panel.stop_requested.connect(
            lambda: {"through_bolt": self.stop_tb, EP_MODE: lambda: None,
                     ST_MODE: lambda: None, SP_MODE: lambda: None,
                     TR_MODE: lambda: None, ANG_MODE: self.stop_ang,
                     HSS_MODE: self.stop_hss, CB_MODE: self.stop_cb,
                     AR_MODE: self.stop_ar, CH_MODE: self.stop_ch,
                     PE_MODE: self.stop_pe, HJ_MODE: self.stop_hj,
                     GJ_MODE: self.stop_gj, BC_MODE: self.stop_bc,
                     MH_MODE: lambda: None, FL_MODE: self.stop_fl}.get(
                self.mode, self.stop)())
        self.analysis_panel.progress_requested.connect(lambda: self.show_progress())
        self.properties.addWidget(self.analysis_panel)
        self.detail = QTextBrowser()
        self.detail.setOpenExternalLinks(True)
        self.properties.addWidget(self.detail)
        for page in self.tb.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.tb.trace)
        for name, (topic, section) in BASE_PLATE_HELP.items():
            if name in self.pages:
                self.pages[name].setProperty("help_topic", topic)
                self.pages[name].setProperty("help_section", section)
        self.analysis_panel.setProperty("help_topic", "02")
        self.analysis_panel.setProperty("help_section", "Malla")
        right = QDockWidget(tr("Propiedades"), self)
        right.setObjectName("dockProperties")
        right.setWidget(self.properties)
        right.setMinimumWidth(360)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, right)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(5000)
        self.checks = QTableWidget(0, 7)
        self.checks.setHorizontalHeaderLabels([tr(h, "column") for h in (
            "Combinación", "Verificación", "Demanda", "Capacidad", "Ratio", "Estado",
            "Referencia")])
        header = self.checks.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.checks.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.checks.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.checks.itemSelectionChanged.connect(self._check_selected)
        self.bottom = QTabWidget()
        self.bottom.addTab(self.log, tr("Registro del solver"))
        self.bottom.addTab(self.checks, tr("Verificaciones"))
        self.anchor_forces = QTableWidget(0, 9)
        self.anchor_forces.setHorizontalHeaderLabels([tr(h) for h in (
            "Combinación", "Anclaje", "x", "y", "Axial", "Cortante Vx", "Cortante Vy",
            "Cortante total", "Levantamiento")])
        self.anchor_forces.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.anchor_forces.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.bottom.addTab(self.anchor_forces, tr("Fuerzas en anclajes"))
        self.bottom.addTab(self.tb.checks, tr("Verificaciones"))
        self._add_ep_widgets()
        self._add_st_widgets()
        self._add_sp_widgets()
        self._add_tr_widgets()
        self._add_ang_widgets()
        self._add_hss_widgets()
        self._add_cb_widgets()
        self._add_ar_widgets()
        self._add_ch_widgets()
        self._add_pe_widgets()
        self._add_hj_widgets()
        self._add_gj_widgets()
        self._add_bc_widgets()
        self._add_mh_widgets()
        self._add_fl_widgets()
        bottom = QDockWidget(tr("Resultados"), self)
        bottom.setObjectName("dockBottom")
        bottom.setWidget(self.bottom)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, bottom)
        self.resizeDocks([left, right], [270, 400], Qt.Orientation.Horizontal)
        self.resizeDocks([bottom], [250], Qt.Orientation.Vertical)

    def _build_ribbon(self) -> None:
        self.ribbon = Ribbon()
        self.ribbons = QStackedWidget()
        self.ribbons.addWidget(self.ribbon)
        self.ribbons.setSizePolicy(self.ribbon.sizePolicy())
        self.setMenuWidget(self.ribbons)

        tab = self.ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        self.units_box = QComboBox()
        self.units_box.addItems(unit_presets())
        self.units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.units_box)
        self.edition_box = QComboBox()
        for key in EDITIONS:
            self.edition_box.addItem(EDITION_LABELS[key], key)
        self.edition_box.activated.connect(
            lambda i: self.state.set_setting("edition", self.edition_box.itemData(i)))
        g.add_widget("Normas", self.edition_box)

        g = tab("Apariencia")
        self.language_box = QComboBox()
        for code, name in LANGUAGES.items():
            self.language_box.addItem(name, code)
        self.language_box.setCurrentIndex(self.language_box.findData(language()))
        self.language_box.activated.connect(
            lambda i: self.change_language(self.language_box.itemData(i)))
        g.add_widget("Idioma", self.language_box)
        self.theme_box = QComboBox()
        self.theme_box.addItem(tr("Claro"), False)
        self.theme_box.addItem(tr("Oscuro"), True)
        self.theme_box.setCurrentIndex(1 if self.dark else 0)
        self.theme_box.activated.connect(lambda i: self.set_dark(self.theme_box.itemData(i)))
        g.add_widget("Tema", self.theme_box)

        tab = self.ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in (("Columna", "column"), ("Placa", "plate"), ("Anclajes", "anchor"),
                          ("Concreto", "concrete"), ("Soldadura", "weld"),
                          ("Refuerzo del pedestal", "rebar"), ("Rigidizadores", "stiffener"),
                          ("Llave de cortante", "lug"), ("Arriostres", "brace")):
            g.add_button(name, icon(pic), lambda n=name: self.show_section(n))
        g = tab("Biblioteca")
        g.add_button("Perfiles", icon("sections"), self.edit_sections,
                     "Perfiles W armados de placas, guardados con el proyecto")
        g.add_button("Materiales", icon("materials"), self.edit_materials,
                     "Aceros y grados de anclaje, con la ley constitutiva del modelo FEM")
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self.show_model(False))
        g.add_button("Malla", icon("mesh"), lambda: self.show_model(True))

        actions = StageActions(
            cases=lambda: self.loads.cases.setFocus(),
            combinations=lambda: self.loads.combos.setFocus(),
            edit_combinations=self.loads.open_editor,
            settings=self.show_analysis_settings, mesh=lambda: self.show_model(True),
            solve=self.solve, stop=self.stop, progress=self.show_progress,
            solve_all=self.show_batch,
            generate=self.generate_report, open_report=self.open_report,
            pdf=self.export_pdf, docx=self.export_docx,
            ficha=lambda: self.show_section("Ficha"),
            solve_tip="Resuelve con CalculiX las combinaciones marcadas en Cargas y calcula "
                      "las verificaciones con sus demandas y el camino analítico de la guía")
        add_loads_tab(self.ribbon, actions)
        buttons = add_analysis_tab(self.ribbon, actions)
        self.solve_button, self.stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.combo_box = QComboBox()
        self.combo_box.setMinimumWidth(130)
        self.combo_box.textActivated.connect(self.show_results)
        g.add_widget("Combinación", self.combo_box)
        self.field_box = QComboBox()
        for name in FIELDS:
            self.field_box.addItem(tr(name), name)
        self.field_box.activated.connect(lambda _: self.show_results())
        g.add_widget("Resultado", self.field_box)
        self.part_box = QComboBox()
        self.part_box.setToolTip(tr("El modelo de la placa base o el del extremo de un "
                                    "arriostre W"))
        self.part_box.addItem(tr("Placa base"), "")
        self.part_box.activated.connect(lambda _: self.show_results())
        g.add_widget("Pieza", self.part_box)
        self.scale_box = QDoubleSpinBox()
        self.scale_box.setRange(0.0, 500.0)
        self.scale_box.setValue(20.0)
        self.scale_box.setPrefix("× ")
        self.scale_box.editingFinished.connect(lambda: self.show_results())
        g.add_widget("Deformada", self.scale_box)

        tab = self.ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_checks)
        g.add_button("Ver en 3D", icon("results"), lambda: self.show_results())

        add_report_tab(self.ribbon, actions)
        tab = self.ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Manual", icon("help"), self.show_help,
                     "Manual de uso, verificaciones y validación")
        g.add_button("Buscar actualizaciones", icon("update"), self.check_updates)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.ribbon.tab_changed.connect(self._ribbon_tab)
        self.ribbon.select("Geometría")

    def _connections_group(self, tab) -> None:
        g = tab("Conexiones")
        g.add_button("Agregar conexión", icon("new"), self.add_connection,
                     "Agrega al proyecto una conexión de otro tipo, elegido con su imagen")
        g.add_button("Quitar conexión", icon("stop"), self.remove_connection,
                     "Quita del proyecto la conexión seleccionada")
        g.add_button("Duplicar conexión", icon("duplicate"), self.duplicate_connection,
                     "Copia la conexión seleccionada con sus datos y cargas")
        g.add_button("Convertir en nudo libre", icon("free"), self.convert_connection,
                     "Copia la conexión seleccionada como nudo libre, con sus piezas y cargas, "
                     "para cambiar lo que su tipo no permite")
        g.add_button("Guardar como plantilla", icon("template"), self.save_template,
                     "Guarda la conexión seleccionada, con sus cargas, para agregarla en este "
                     "u otros proyectos desde Mis plantillas")
        g.add_button("Todas las conexiones", icon("table"), self.show_batch, BATCH_TIP)
        g = tab("Excel")
        g.add_button("Importar", icon("import"), self.import_excel,
                     "Agrega placas base desde las tablas de ETABS o SAP2000, o conexiones de "
                     "cualquier tipo desde la plantilla, con una vista previa")
        g.add_button("Plantilla", icon("export"), self.make_loads_template,
                     "Escribe un Excel con las columnas de cargas de cada tipo de conexión, "
                     "para llenarlo y después importarlo")
        g = tab("Planos")
        g.add_button("DXF", icon("drawing"), self.export_drawings,
                     "Escribe los planos de detalle de una o de todas las conexiones en DXF y "
                     "PDF: vistas acotadas, soldaduras, detalle de placas y lista de materiales")
        g.add_button("STEP", icon("solid"), self.export_step,
                     "Escribe las piezas de una o de todas las conexiones como sólidos con "
                     "nombre en un archivo STEP, para abrirlas en otro programa de CAD")
        g = tab("Edición")
        undo = g.add_button("Deshacer", icon("undo"), self.undo,
                            "Deshace el último cambio del proyecto (Ctrl+Z)")
        redo = g.add_button("Rehacer", icon("redo"), self.redo,
                            "Rehace el último cambio deshecho (Ctrl+Y)")
        self.undo_buttons.append(undo)
        self.redo_buttons.append(redo)

    def _build_tb_ribbon(self) -> None:
        """Ribbon of a through-bolt connection: the same stages, its own panels."""
        self.tb_ribbon = Ribbon()
        self.ribbons.addWidget(self.tb_ribbon)
        tab = self.tb_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        self.tb_units_box = QComboBox()
        self.tb_units_box.addItems(unit_presets())
        self.tb_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.tb_units_box)
        self.tb_edition_box = QComboBox()
        for key in EDITIONS:
            self.tb_edition_box.addItem(EDITION_LABELS[key], key)
        self.tb_edition_box.activated.connect(
            lambda i: self.state.set_setting("edition", self.tb_edition_box.itemData(i)))
        g.add_widget("Normas", self.tb_edition_box)

        tab = self.tb_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in (("Viga", "column"), ("Placa de extremo", "plate"),
                          ("Placa posterior", "plate"), ("Muro o columna", "concrete"),
                          ("Viga opuesta", "column"), ("Cortante", "lug")):
            g.add_button(name, icon(pic), lambda n=name: self.show_tb_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), self._show_tb_view)

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.tb.combinations),
                           self.tb.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.tb.combinations),
                                  self.tb.combinations.combos.setFocus()),
            edit_combinations=lambda: self.tb.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_tb, stop=self.stop_tb, progress=self.show_progress,
            solve_all=self.show_batch,
            generate=self.generate_tb_report, open_report=self.open_tb_report,
            pdf=self.export_tb_pdf, docx=self.export_tb_docx,
            ficha=lambda: self.show_tb_page("Identificación"),
            settings_tip="Tamaño de malla, malla rápida, capas, hilos de CalculiX y límite de "
                         "deformación plástica (los mismos de la placa base)",
            solve_tip="Calcula las verificaciones analíticas y resuelve con CalculiX las "
                      "combinaciones marcadas en Cargas: placas sobre el concreto, pernos sin "
                      "adherencia y soldaduras",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.tb_ribbon, actions)
        buttons = add_analysis_tab(self.tb_ribbon, actions)
        self.tb_solve_button, self.tb_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.tb_fem_box = QComboBox()
        self.tb_fem_box.setMinimumWidth(170)
        self.tb_fem_box.textActivated.connect(self.show_tb_fem)
        g.add_widget("Combinación", self.tb_fem_box)
        self.tb_field_box = QComboBox()
        for name in FIELDS:
            self.tb_field_box.addItem(tr(name), name)
        # the plate on the far face: back plate or end plate of the opposite beam
        self.tb_field_box.addItem(tr("Presión de contacto en la cara opuesta"),
                                  "Presión de contacto|far")
        self.tb_field_box.activated.connect(lambda _: self.show_tb_fem())
        g.add_widget("Resultado", self.tb_field_box)

        tab = self.tb_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_tb_checks)

        add_report_tab(self.tb_ribbon, actions)
        tab = self.tb_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Pernos pasantes", icon("help"), lambda: self.show_help(self._tb_topic()),
                     "Camino de cargas, esquemas de cortante y verificaciones de esta "
                     "conexión")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Buscar actualizaciones", icon("update"), self.check_updates)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.tb_ribbon.tab_changed.connect(self._tb_ribbon_tab)

    def _sync_panel(self) -> None:
        """The green button of the Análisis panel follows the ribbon of the current type."""
        prefix = {"through_bolt": "tb_", EP_MODE: "ep_", ST_MODE: "st_", SP_MODE: "sp_",
                  TR_MODE: "tr_", ANG_MODE: "ang_", HSS_MODE: "hss_", CB_MODE: "cb_",
                  AR_MODE: "ar_", CH_MODE: "ch_", PE_MODE: "pe_", HJ_MODE: "hj_",
                  GJ_MODE: "gj_", BC_MODE: "bc_", MH_MODE: "mh_", FL_MODE: "fl_"}.get(
            getattr(self, "mode", ""), "")
        solve = getattr(self, f"{prefix}solve_button", None)
        stop = getattr(self, f"{prefix}stop_button", None)
        if solve is not None and stop is not None:
            self.analysis_panel.set_running(stop.isEnabled(), solve.isEnabled())

    # ------------------------------------------------------------------ connections
    def set_mode(self, mode: str, index: int | None = None) -> None:
        """Edit connection ``index`` of the list (-1: the first base plate). A base plate
        without an index is the one edited last."""
        if mode == "base_plate":
            if index is not None and index != self.state.active:
                if self.worker is not None:  # its results are of the current one
                    self.statusBar().showMessage(tr(
                        "Espere a que termine el cálculo o deténgalo para pasar a otra placa "
                        "base"), 6000)
                    return
                self._current_combo = None
                self._restoring = True  # the log and the page stay
                try:
                    self.state.select_base(index)
                finally:
                    self._restoring = False
        elif index is None:
            index = -1
        self.mode = mode
        through = mode == "through_bolt"
        end_plate = mode == EP_MODE
        shear = mode == ST_MODE
        splice = mode == SP_MODE
        truss = mode == TR_MODE
        angle = mode == ANG_MODE
        tube = mode == HSS_MODE
        on_beam = mode == CB_MODE
        bracing = mode == AR_MODE
        chevron = mode == CH_MODE
        embedded = mode == PE_MODE
        tubes = mode == HJ_MODE
        gusseted = mode == GJ_MODE
        on_column = mode == BC_MODE
        hss_column = mode == MH_MODE
        free = mode == FL_MODE
        base = not (through or end_plate or shear or splice or truss or angle or tube
                    or on_beam or bracing or chevron or embedded or tubes
                    or gusseted or on_column or hss_column or free)
        self.ribbons.setCurrentWidget(self.tb_ribbon if through else
                                      self.ep_ribbon if end_plate else
                                      self.st_ribbon if shear else
                                      self.sp_ribbon if splice else
                                      self.tr_ribbon if truss else
                                      self.ang_ribbon if angle else
                                      self.hss_ribbon if tube else
                                      self.cb_ribbon if on_beam else
                                      self.ar_ribbon if bracing else
                                      self.ch_ribbon if chevron else
                                      self.pe_ribbon if embedded else
                                      self.hj_ribbon if tubes else
                                      self.gj_ribbon if gusseted else
                                      self.bc_ribbon if on_column else
                                      self.mh_ribbon if hss_column else
                                      self.fl_ribbon if free else self.ribbon)
        self.viewer.dims.setVisible(base)
        self.viewer.numbers.setVisible(base)
        self.analysis_panel.set_base_plate(base)
        for w, on in ((self.log, True), (self.checks, base),
                      (self.anchor_forces, base), (self.tb.checks, through),
                      (self.ep.checks, end_plate), (self.st.checks, shear),
                      (self.sp.checks, splice), (self.tr.checks, truss),
                      (self.ang.checks, angle), (self.hss.checks, tube),
                      (self.cb.checks, on_beam), (self.ar.checks, bracing),
                      (self.ch.checks, chevron), (self.pe.checks, embedded),
                      (self.hj.checks, tubes), (self.gj.checks, gusseted),
                      (self.bc.checks, on_column), (self.mh.checks, hss_column),
                      (self.fl.checks, free),
                      (self.fl.values, free)):
            self.bottom.setTabVisible(self.bottom.indexOf(w), on)
        if embedded:
            self.pe.set_index(index)
            self._view = "pe"
            self.central.setCurrentWidget(self.viewer)
            self._pe_ribbon_tab(self.pe_ribbon.current())
            self._show_pe_view(reset=True)
        elif gusseted:
            self.gj.set_index(index)
            self._view = "gj"
            self.central.setCurrentWidget(self.viewer)
            self._gj_ribbon_tab(self.gj_ribbon.current())
            self._show_gj_view(reset=True)
        elif on_column:
            self.bc.set_index(index)
            self._view = "bc"
            self.central.setCurrentWidget(self.viewer)
            self._bc_ribbon_tab(self.bc_ribbon.current())
            self._show_bc_view(reset=True)
        elif hss_column:
            self.mh.set_index(index)
            self._view = "mh"
            self.central.setCurrentWidget(self.viewer)
            self._mh_ribbon_tab(self.mh_ribbon.current())
            self._show_mh_view(reset=True)
        elif free:
            self.fl.set_index(index)
            self._view = "fl"
            self.central.setCurrentWidget(self.viewer)
            self._fl_ribbon_tab(self.fl_ribbon.current())
            self._show_fl_view(reset=True)
        elif tubes:
            self.hj.set_index(index)
            self._view = "hj"
            self.central.setCurrentWidget(self.viewer)
            self._hj_ribbon_tab(self.hj_ribbon.current())
            self._show_hj_view(reset=True)
        elif chevron:
            self.ch.set_index(index)
            self._view = "ch"
            self.central.setCurrentWidget(self.viewer)
            self._ch_ribbon_tab(self.ch_ribbon.current())
            self._show_ch_view(reset=True)
        elif bracing:
            self.ar.set_index(index)
            self._view = "ar"
            self.central.setCurrentWidget(self.viewer)
            self._ar_ribbon_tab(self.ar_ribbon.current())
            self._show_ar_view(reset=True)
        elif on_beam:
            self.cb.set_index(index)
            self._view = "cb"
            self.central.setCurrentWidget(self.viewer)
            self._cb_ribbon_tab(self.cb_ribbon.current())
            self._show_cb_view(reset=True)
        elif tube:
            self.hss.set_index(index)
            self._view = "hss"
            self.central.setCurrentWidget(self.viewer)
            self._hss_ribbon_tab(self.hss_ribbon.current())
            self._show_hss_view(reset=True)
        elif angle:
            self.ang.set_index(index)
            self._view = "ang"
            self.central.setCurrentWidget(self.viewer)
            self._ang_ribbon_tab(self.ang_ribbon.current())
            self._show_ang_view(reset=True)
        elif truss:
            self.tr.set_index(index)
            self._view = "tr"
            self.central.setCurrentWidget(self.viewer)
            self._tr_ribbon_tab(self.tr_ribbon.current())
            self._show_tr_view(reset=True)
        elif splice:
            self.sp.set_index(index)
            self._view = "sp"
            self.central.setCurrentWidget(self.viewer)
            self._sp_ribbon_tab(self.sp_ribbon.current())
            self._show_sp_view(reset=True)
        elif shear:
            self.st.set_index(index)
            self._view = "st"
            self.central.setCurrentWidget(self.viewer)
            self._st_ribbon_tab(self.st_ribbon.current())
            self._show_st_view(reset=True)
        elif end_plate:
            self.ep.set_index(index)
            self._view = "ep"
            self.central.setCurrentWidget(self.viewer)
            self._ep_ribbon_tab(self.ep_ribbon.current())
            self._show_ep_view(reset=True)
        elif through:
            self.tb.set_index(index)
            self._view = "tb"
            self.central.setCurrentWidget(self.viewer)
            current = self.tb_ribbon.current()
            self._tb_ribbon_tab(current)
            self._show_tb_view(reset=True)
        else:
            self._view = "model"
            self._ribbon_tab(self.ribbon.current())
            self._refresh_timer.start()
        self._update_status()
        self._update_history()
        self._sync_panel()
        QTimer.singleShot(0, self._fill_tree)  # not inside the click on the tree

    def add_connection(self) -> None:
        picker = ConnectionPicker(self)
        if not picker.exec() or not picker.selected:
            return
        if picker.template is not None:
            index = self.state.add_template(picker.template)
            if self.state.conflicts:
                QMessageBox.information(self, tr("Agregar conexión"), tr(
                    "El proyecto define de otra forma estos materiales o secciones de la "
                    "plantilla, y se usan los del proyecto: {names}. Revise la conexión antes "
                    "de calcularla.", names=", ".join(self.state.conflicts)))
        else:
            index = self.state.add_connection(picker.selected)
        self._edit_connection(index)
        self._tell_left_out()

    def _edit_connection(self, index: int) -> None:
        """Show the geometry of a connection just added."""
        self.set_mode(self._mode_of(index), index)
        self._current_ribbon().select("Geometría")

    def editors(self) -> dict[str, ThroughBoltEditor]:
        """Editor of each connection type; the base plate is edited in the state."""
        return {"through_bolt": self.tb, EP_MODE: self.ep, ST_MODE: self.st,
                SP_MODE: self.sp, TR_MODE: self.tr, ANG_MODE: self.ang,
                HSS_MODE: self.hss, CB_MODE: self.cb, AR_MODE: self.ar,
                CH_MODE: self.ch, PE_MODE: self.pe, HJ_MODE: self.hj,
                GJ_MODE: self.gj, BC_MODE: self.bc, MH_MODE: self.mh, FL_MODE: self.fl}

    def _current_ribbon(self) -> Ribbon:
        return {"through_bolt": self.tb_ribbon, EP_MODE: self.ep_ribbon,
                ST_MODE: self.st_ribbon, SP_MODE: self.sp_ribbon, TR_MODE: self.tr_ribbon,
                ANG_MODE: self.ang_ribbon, HSS_MODE: self.hss_ribbon,
                CB_MODE: self.cb_ribbon, AR_MODE: self.ar_ribbon, CH_MODE: self.ch_ribbon,
                PE_MODE: self.pe_ribbon, HJ_MODE: self.hj_ribbon, GJ_MODE: self.gj_ribbon,
                BC_MODE: self.bc_ribbon, MH_MODE: self.mh_ribbon,
                FL_MODE: self.fl_ribbon}.get(self.mode, self.ribbon)

    def _current_index(self) -> int:
        """Index of the connection being edited (-1: the first base plate)."""
        editor = self.editors().get(self.mode)
        return editor.index if editor is not None else self.state.active

    def _warn(self, title: str, text: str) -> None:
        """A problem of the calculation or the report: a dialog, or a note in the table when
        several connections go one after another."""
        if self.batch_running:
            self._batch_note(text)
        else:
            QMessageBox.warning(self, title, text)

    def _log_failure(self, text: str, combo: str = "") -> None:
        """A CalculiX model (of a combination, or a curve) that could not be solved."""
        self.log.appendPlainText(text)
        if self.batch_running:
            self._batch_note(text, combo)

    def _inform(self, title: str, text: str) -> None:
        if self.batch_running:
            self._batch_note(text)
        else:
            QMessageBox.information(self, title, text)

    # ------------------------------------------------------------------ undo and redo
    def _solving(self) -> bool:
        return self.batch_running or self.worker is not None or any(
            getattr(self, name, None) is not None for name in self.WORKERS)

    def undo(self) -> None:
        """Undo the last change of the project, in whichever connection it was made."""
        self._commit_field()
        self._travel(self.state.undo)

    def redo(self) -> None:
        self._commit_field()
        self._travel(self.state.redo)

    @staticmethod
    def _commit_field() -> None:
        """A value typed and not yet accepted is a change too."""
        w = QApplication.focusWidget()
        edit = FieldUndo._line_edit(w) if w is not None else None
        if edit is not None and edit.isModified():
            w.clearFocus()

    def _travel(self, step) -> None:
        if self._solving():  # the results on their way belong to the current data
            self.statusBar().showMessage(
                tr("Espere a que termine el cálculo o deténgalo para deshacer o rehacer"), 6000)
            return
        self._restoring = True
        try:
            change = step(lambda c: self._sync_editors(c.structural))
        finally:
            self._restoring = False
        if change is None or change.index is None or change.index == self._current_index():
            return
        # show what changed when it is in another connection
        self.set_mode(self._mode_of(change.index), change.index)

    def _sync_editors(self, structural: bool) -> None:
        for editor in self.editors().values():
            editor.project_replaced(structural)

    def _update_history(self) -> None:
        for button in self.undo_buttons:
            button.setEnabled(self.state.can_undo)
        for button in self.redo_buttons:
            button.setEnabled(self.state.can_redo)

    # ------------------------------------------------------------------ copies
    def duplicate_connection(self) -> None:
        self._edit_connection(self.state.duplicate_connection(self._current_index()))

    def convert_connection(self) -> None:
        """Add the free joint of the current connection, which stays in the project."""
        from openfemconex.free_joint_catalog import NotYet

        title, index = tr("Convertir en nudo libre"), self._current_index()
        why = tr("esta conexión ya es un nudo libre") if self.mode == FL_MODE else ""
        new = -1
        if not why:
            try:
                new = self.state.convert_connection(index)
            except NotYet as exc:
                why = str(exc)
            except ValueError as exc:
                why = tr("revise primero sus datos: {error}", error=exc)
        if why:
            QMessageBox.information(self, title, tr("No se puede convertir {name}: {why}.",
                                                    name=self._connection_name(index), why=why))
            return
        self._edit_connection(new)
        self._tell_left_out()

    def _tell_left_out(self) -> None:
        """What a free joint made from the catalogue does not carry from its connection."""
        notes, self.state.left_out = self.state.left_out, []
        if notes:
            QMessageBox.information(self, tr("Convertir en nudo libre"), tr(
                "El nudo libre no incluye lo siguiente. Revíselo antes de calcular:")
                + "\n\n" + "\n".join(f"• {n}" for n in notes))

    def _connection_name(self, index: int) -> str:
        if self.mode == "base_plate":
            return self.state.base_name(index) or tr("Placa base")
        return str(self.state.connections()[index].get("name") or "")

    def save_template(self) -> None:
        """Save the current connection, with its loads, as a template of the user."""
        index = self._current_index()
        name = self._connection_name(index)
        title = tr("Guardar como plantilla")
        name, ok = QInputDialog.getText(
            self, title, tr("Nombre de la plantilla (guarda los datos y las cargas de la "
                            "conexión):"), text=name)
        name = name.strip()
        if not ok or not name:
            return
        template = templates.from_project(self.state.data, index, name)
        folder = templates_dir()
        try:
            try:
                path = templates.save(template, folder)
            except FileExistsError:
                answer = QMessageBox.question(self, title, tr(
                    "Ya existe la plantilla {name}. ¿Reemplazarla?", name=name))
                if answer != QMessageBox.StandardButton.Yes:
                    return
                path = templates.save(template, folder, overwrite=True)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, title, tr("No se pudo guardar la plantilla: {error}",
                                                error=exc))
            return
        self.statusBar().showMessage(tr("Plantilla guardada en {path}", path=path), 8000)

    def remove_connection(self) -> None:
        editor = self.editors().get(self.mode)
        index = self._current_index()
        if self._solving():  # its results would go to another connection
            QMessageBox.information(self, tr("Quitar conexión"), tr(
                "Espere a que termine el cálculo o deténgalo para quitar una conexión"))
            return
        name = self._connection_name(index)
        answer = QMessageBox.question(self, tr("Quitar conexión"),
                                      tr("¿Quitar la conexión {name} del proyecto?", name=name))
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.state.remove_connection(index)
        except ValueError as exc:
            QMessageBox.information(self, tr("Quitar conexión"), str(exc))
            return
        if editor is not None:
            editor.leave()
        self._sync_editors(structural=True)
        self._select_first()

    def _select_first(self) -> None:
        if -1 in self.state.base_indexes():
            self.set_mode("base_plate", -1)
        elif self.state.connections():
            self.set_mode(self._mode_of(0), 0)

    def _mode_of(self, index: int) -> str:
        """Editing mode of connection ``index`` of the list (-1: the first base plate)."""
        if index in self.state.base_indexes():
            return "base_plate"
        conns = self.state.connections()
        kind = conns[index].get("type") if 0 <= index < len(conns) else ""
        return kind if kind in (EP_MODE, ST_MODE, SP_MODE, TR_MODE, ANG_MODE,
                                    HSS_MODE, CB_MODE, AR_MODE, CH_MODE, PE_MODE,
                                    HJ_MODE, GJ_MODE, BC_MODE, MH_MODE, FL_MODE) \
            else "through_bolt"

    def show_tb_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.tb.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _tb_ribbon_tab(self, name: str) -> None:
        if self.mode != "through_bolt":
            return
        if name == "Cargas":
            self.central.setCurrentWidget(self.tb.combinations)
        else:
            self.central.setCurrentWidget(self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.tb.pages.values():
                self.properties.setCurrentWidget(self.tb.pages["Viga"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_tb_checks()

    def _show_tb_view(self, reset: bool = False) -> None:
        if self.mode != "through_bolt" or self.tb.index < 0:
            return
        self._view = "tb"
        self._update_status()
        try:
            conn = self.tb.connection()
        except Exception:
            return
        self.viewer.show_through_bolt(conn, reset=reset)

    def calculate_tb(self) -> None:
        if self.tb.calculate():
            self.tb_ribbon.select("Verificación")
            self.show_tb_checks()
        else:
            QMessageBox.warning(self, tr("Calcular"), tr("No se pudo calcular: {error}",
                                                          error=self.tb.error))

    def show_tb_checks(self) -> None:
        self.bottom.setCurrentWidget(self.tb.checks)
        self.properties.setCurrentWidget(self.tb.trace)
        if self.tb.checks.rowCount() and not self.tb.checks.selectedItems():
            self.tb.checks.selectRow(0)

    def _on_tb_results(self) -> None:
        current = self.tb_fem_box.currentText()
        labels = [label for label, _ in self.tb.fem_sides()]
        self.tb_fem_box.clear()
        self.tb_fem_box.addItems(labels)
        if current in labels:
            self.tb_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def solve_tb(self) -> None:
        """Analytic checks of every combination, then CalculiX for the checked ones."""
        from openfemconex.checks import EDITIONS as EDS
        from openfemconex.gui.through_bolt_panel import FemWorker
        from openfemconex.model import MeshSettings
        from openfemconex.through_bolt_project import combinations

        if getattr(self, "tb_worker", None) is not None:
            return
        if not self.tb.calculate():
            self._warn(tr("Resolver"), tr("No se pudo calcular: {error}",
                                           error=self.tb.error))
            return
        self.show_tb_checks()
        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            self._warn("CalculiX", tr(
                "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: "
                "{error}", error=exc))
            return
        chosen = set(self.tb.combinations.selected())
        combos = [c for c in combinations(self.tb.data, self.state.units) if c.name in chosen]
        if not combos:
            self._inform(tr("Resolver"), tr(
                "Verificaciones analíticas listas. Marque en Cargas las combinaciones que "
                "se resuelven con CalculiX."))
            return
        st = self.state.settings
        mesh = MeshSettings(size_fine=st.size, plate_layers=st.layers, fast=st.fast)
        worker = FemWorker(self.tb.connection(), combos, self.tb.fem_dir(),
                           EDS.get(st.edition, EDS["current"]), st.ccx, st.fast, st.threads,
                           settings=mesh, strain_limit=st.strain_limit, parallel=st.parallel)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._tb_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._tb_solve_finished)
        self.tb_worker = worker
        self._cancelled_run = False
        self.tb_solve_button.setEnabled(False)
        self.tb_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.tb.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        axial = any(c.P > 0 or c.P2 > 0 for c in combos)  # then two load steps
        self.solve_progress.start(len(combos), 0, 0, worker.plan.threads,
                                  steps=2 if axial else 1, runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _tb_stage(self, text: str) -> None:
        self.status_label.setText(text)
        self.status_label.setStyleSheet("")
        self.solve_progress.stage(text)

    def _tb_combo_started(self, name: str, sta: str) -> None:
        self.log.appendPlainText(tr("{name}: resolviendo con CalculiX…", name=name))
        self.solve_progress.combo_started(name, Path(sta))

    def _tb_combo_done(self, name: str, sides: list, editor=None) -> None:
        units = self.state.units
        (editor or self.tb).attach_fem(name, sides)
        res = sides[0].results if sides else None
        checks = [c for s in sides for c in s.checks if c.applicable]
        worst = max(checks, key=lambda r: r.ratio, default=None)
        if res is None:
            summary = f"{name}: " + tr("sin carga")
        else:
            summary = (
                f"{name}: " + (tr("convergió") if res.converged else
                               tr("NO convergió ({pct} % de la carga)",
                                  pct=f"{100 * res.load_fraction:.0f}"))
                + tr(" en {s} s. Tracción total en pernos {t}, compresión {c}.",
                     s=f"{sum(s.results.solver.get('seconds', 0) for s in sides):.0f}",
                     t=fmt(res.anchor_tension_total, Kind.FORCE, units),
                     c=fmt(res.bearing_force, Kind.FORCE, units))
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)

    def _tb_combo_failed(self, name: str, msg: str) -> None:
        text = tr("{name}: no se pudo resolver: {error}", name=name, error=msg)
        self._log_failure(text, name)
        self.solve_progress.combo_finished(text, name)

    def stop_tb(self) -> None:
        if getattr(self, "tb_worker", None) is not None:
            self.tb_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _tb_solve_finished(self) -> None:
        self.tb_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.tb_solve_button.setEnabled(True)
        self.tb_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.tb.fem_sides():
            self.tb_ribbon.select("Análisis")
            self.show_tb_fem(self.tb.fem_sides()[0][0])
            self.show_tb_checks()

    def show_tb_fem(self, label: str | None = None) -> None:
        sides = dict(self.tb.fem_sides())
        label = label or self.tb_fem_box.currentText()
        side = sides.get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        self.tb_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "tb_fem"
        units = self.state.units
        sample = fmt(1000.0, Kind.FORCE, units, 6).split()
        field, _sep, face = str(self.tb_field_box.currentData()).partition("|")
        if face == "far" and side.model.far is None and side.model.opposite is None:
            face = ""  # rigid far face: nothing to show there
        self.viewer.show_results(side.vtu, side.model, side.results, field, 20.0,
                                 unit_force=float(sample[0]) / 1000.0, force_label=sample[-1],
                                 reset=True, face=face or "front")

    def _tb_topic(self) -> int:
        for i, (_, text) in enumerate(topics()):
            if "openfemconex.through_bolt" in text:
                return i
        return 0

    def _tb_report_ready(self) -> bool:
        if not self.tb.results or self.tb.stale:
            if not self.tb.calculate():
                self._warn(tr("Reporte"), tr("No se pudo calcular: {error}",
                                              error=self.tb.error))
                return False
        return True

    def _tb_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.tb.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _tb_picture(self, folder: Path) -> str:
        """3D picture of the connection for the report; its base URL, or "" without one."""
        if self.viewer.plotter is None:
            return ""
        self._show_tb_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return ""
        return QUrl.fromLocalFile(str(folder)).toString() + "/"

    def _tb_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models (model, mesh, stresses, strains, displacements
        and contact pressure on both plates) rendered into ``folder``."""
        from openfemconex.scenes import render_through_bolt_figures

        sides = [s for _, s in self.tb.fem_sides()]
        if not sides:
            return {}
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return {}
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        sample = fmt(1000.0, Kind.FORCE, self.state.units, 6).split()
        conn = self.tb.connection()
        far = (tr("placa de extremo de la viga 2") if conn.opposite is not None
               else tr("placa posterior"))
        errors: list[str] = []
        figures = render_through_bolt_figures(
            folder, sides, far_caption=far, unit_force=float(sample[0]) / 1000.0,
            force_label=sample[-1], errors=errors)
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def _tb_figures(self, folder: Path) -> tuple[bool, dict]:
        """Render the 3D picture and the FEM figures into ``folder``: (picture made,
        FEM figures)."""
        picture = bool(self._tb_picture(folder))
        return picture, self._tb_fem_figures(folder)

    def _tb_report(self, folder: Path) -> str:
        """HTML for the PDF: images by absolute file URL (QTextDocument)."""
        picture, figures = self._tb_figures(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        return self.tb.report_html(figure_base=base, fem_figures=figures, picture=picture)

    def generate_tb_report(self) -> Path | None:
        if not self._tb_report_ready():
            return None
        folder = self._tb_report_dir()
        picture, figures = self._tb_figures(folder)
        # the HTML names its images relative to its own folder, so that a browser finds
        # them and the folder can be moved or sent; the help diagrams are copied there
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.tb.help_dir()).glob("*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.tb.report_html(figure_base="", help_figures="esquemas",
                                   fem_figures=figures, picture=picture)
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_tb_report(self) -> None:
        path = self.generate_tb_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_tb_docx(self, path: str | None = None) -> Path | None:
        if not self._tb_report_ready():
            return None
        folder = self._tb_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture, figures = self._tb_figures(folder)
        out = self.tb.report_docx(Path(path), folder, fem_figures=figures, picture=picture)
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_tb_pdf(self, path: str | None = None) -> Path | None:
        if not self._tb_report_ready():
            return None
        folder = self._tb_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        html = self._tb_report(folder)
        html = html.replace("<details>", "<details open>")
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(path)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        printer.setPageOrientation(QPageLayout.Orientation.Portrait)
        document = QTextDocument()
        document.setHtml(html.replace('width="470"', 'width="330"')
                         .replace('width="940"', 'width="660"'))
        document.print_(printer)
        self.status_label.setText(tr("PDF escrito en {path}", path=path))
        return Path(path)

    # ------------------------------------------------------------------ appearance and help
    def set_dark(self, dark: bool) -> None:
        self.dark = bool(dark)
        apply_theme(self.dark)
        self.viewer.set_dark(self.dark)
        self.ribbon.setStyleSheet(RIBBON_STYLE)  # re-resolve the palette() colours
        settings().setValue("dark", self.dark)
        self._update_status()
        self._fill_tree()
        if self.mode == "through_bolt":
            self._show_tb_view()
        elif self.mode == EP_MODE:
            self._show_ep_view()
        elif self.mode == ST_MODE:
            self._show_st_view()
        elif self.mode == SP_MODE:
            self._show_sp_view()
        elif self.mode == TR_MODE:
            self._show_tr_view()
        elif self.mode == ANG_MODE:
            self._show_ang_view()
        elif self.mode == HSS_MODE:
            self._show_hss_view()
        elif self.mode == CB_MODE:
            self._show_cb_view()
        elif self.mode == AR_MODE:
            self._show_ar_view()
        elif self.mode == CH_MODE:
            self._show_ch_view()
        elif self.mode == PE_MODE:
            self._show_pe_view()
        elif self.mode == HJ_MODE:
            self._show_hj_view()
        elif self.mode == GJ_MODE:
            self._show_gj_view()
        elif self.mode == BC_MODE:
            self._show_bc_view()
        elif self.mode == MH_MODE:
            self._show_mh_view()
        elif self.mode == FL_MODE:
            self._show_fl_view()
        elif self._view == "results":
            self.show_results()
        else:
            self._refresh_view()

    def change_language(self, code: str) -> None:
        if code == language():
            return
        if not self._confirm_stop_update():
            self.language_box.setCurrentIndex(self.language_box.findData(language()))
            return
        settings().setValue("language", code)
        if not self._confirm_discard():
            self.language_box.setCurrentIndex(self.language_box.findData(language()))
            return
        # the window is built again in the new language, on the same project
        args = [sys.executable, "-m", "openfemconex.gui.main"]
        if getattr(sys, "frozen", False):
            args = [sys.executable]
        if self.state.path is not None:
            args.append(str(self.state.path))
        self.state.dirty = False
        QProcess.startDetached(args[0], args[1:])
        self.close()

    def show_help(self, topic: int = 0, section: str = "") -> None:
        HelpDialog(self, topic, section).exec()

    HELP_TOPICS = {"base_plate": "02", "through_bolt": "06", EP_MODE: "07", ST_MODE: "08",
                   SP_MODE: "10", TR_MODE: "11", ANG_MODE: "12",
                   HSS_MODE: "13", CB_MODE: "14", AR_MODE: "16",
                   CH_MODE: "17", PE_MODE: "18", HJ_MODE: "19",
                   GJ_MODE: "20", BC_MODE: "21", FL_MODE: "22", MH_MODE: "23"}
    """Help topic (file prefix) of each connection type, for F1 outside a field."""

    def context_help(self) -> None:
        """F1: the help section of the field with the cursor (its ``help_section``
        property, or that of a parent), in the topic of its form or of the type."""
        from PySide6.QtWidgets import QApplication

        from openfemconex.gui.help import find_section

        topic, section = "", ""
        w = QApplication.focusWidget()
        while w is not None:
            if not section and w.property("help_section"):
                section = str(w.property("help_section"))
            if w.property("help_topic"):
                topic = str(w.property("help_topic"))
                break
            w = w.parentWidget()
        index, heading = find_section(topic or self.HELP_TOPICS.get(self.mode, "01"), section)
        self.show_help(index, heading)

    def _build_status(self) -> None:
        self.status_label = QLabel()
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(220)
        self.progress.setRange(0, 100)
        self.progress.hide()
        self.statusBar().addWidget(self.status_label, 1)
        self.statusBar().addPermanentWidget(self.progress)

    # ------------------------------------------------------------------ state updates
    def _on_loaded(self) -> None:
        units = str(self.state.get("info", "units", "SI_kN_m"))
        edition = self.state.settings.edition
        for units_box, edition_box in ((self.units_box, self.edition_box),
                                       (self.tb_units_box, self.tb_edition_box)):
            units_box.setCurrentText(units)
            edition_box.setCurrentIndex(max(0, edition_box.findData(edition)))
        self.ep_units_box.setCurrentText(units)
        self.st_units_box.setCurrentText(units)
        self.sp_units_box.setCurrentText(units)
        self.tr_units_box.setCurrentText(units)
        self.ang_units_box.setCurrentText(units)
        self.hss_units_box.setCurrentText(units)
        self.cb_units_box.setCurrentText(units)
        self.ar_units_box.setCurrentText(units)
        self.ch_units_box.setCurrentText(units)
        self.pe_units_box.setCurrentText(units)
        self.hj_units_box.setCurrentText(units)
        self.gj_units_box.setCurrentText(units)
        self.bc_units_box.setCurrentText(units)
        self.mh_units_box.setCurrentText(units)
        self.fl_units_box.setCurrentText(units)
        if not self._restoring:
            self.log.clear()
            self._current_combo = None
        self._view = "model"
        editor = self.editors().get(self.mode)
        conns = self.state.connections()
        if editor is not None and 0 <= editor.index < len(conns) \
                and self._mode_of(editor.index) == self.mode:
            if self._restoring:  # the same page and the same view of the model
                editor.changed.emit()
                editor.results_changed.emit()
            else:
                self.set_mode(self.mode, editor.index)  # same project, new units
        elif editor is not None or not self.state.has_base_plate:
            self._select_first()

    def _on_changed(self) -> None:
        self.setWindowTitle(self.state.title())
        self._update_history()
        self._update_status()
        self._fill_tree()
        if self._view == "model":
            self._refresh_timer.start()

    def _on_results(self) -> None:
        names = list(self.state.reports)
        current = self.combo_box.currentText()
        self.combo_box.clear()
        self.combo_box.addItems(names)
        if current in names:
            self.combo_box.setCurrentText(current)
        self._fill_parts()
        self._fill_checks()
        self._fill_anchor_forces()
        self._fill_tree()
        self._update_status()

    def _update_status(self) -> None:
        st = self.state
        if self.mode in ("through_bolt", EP_MODE, ST_MODE, SP_MODE, TR_MODE, ANG_MODE,
                         HSS_MODE, CB_MODE, AR_MODE, CH_MODE, PE_MODE,
                         HJ_MODE, GJ_MODE, BC_MODE, MH_MODE, FL_MODE):
            text, color = {"through_bolt": self.tb, EP_MODE: self.ep,
                           ST_MODE: self.st, SP_MODE: self.sp,
                           TR_MODE: self.tr, ANG_MODE: self.ang,
                           HSS_MODE: self.hss, CB_MODE: self.cb,
                           AR_MODE: self.ar, CH_MODE: self.ch, PE_MODE: self.pe,
                           HJ_MODE: self.hj, GJ_MODE: self.gj, BC_MODE: self.bc,
                           MH_MODE: self.mh, FL_MODE: self.fl}[self.mode].status()
            self.status_label.setText(text)
            self.status_label.setStyleSheet(f"color: {color};" if color else "")
            self.solve_button.setEnabled(False)
            self._sync_panel()
            return
        if not st.valid:
            text, color = tr("Datos no válidos: {error}", error=st.error), "#d03040"
        elif st.stale:
            text, color = tr("Los resultados están desactualizados: cambió la geometría, las "
                             "cargas o los ajustes. Vuelva a resolver."), "#d08020"
        elif st.reports:
            reps = list(st.reports.values())
            every = [r for rep in reps for r in rep.decisive]
            worst = verdict.worst(every)
            ok = verdict.passes(every)
            method = verdict.source(worst, [r for rep in reps for r in rep.fem_checks])
            text = tr("Cumple" if ok else "No cumple") + (
                ". " + tr("Gobierna: {check}, ratio {ratio} ({combo})", check=check_title(worst),
                          ratio=f"{worst.ratio:.2f}", combo=f"{worst.combo} · {tr(method)}")
                if worst else "")
            color = "#2e9e4f" if ok else "#d03040"
        else:
            text, color = tr("Listo. Sin resultados: use Análisis › Resolver."), ""
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"color: {color};" if color else "")
        self.solve_button.setEnabled(st.valid and self.worker is None)
        self._sync_panel()

    def _fill_tree(self) -> None:
        if self.batch_running:  # filled again when it ends
            return
        st = self.state
        self.tree.clear()
        top = QTreeWidgetItem([f"{tr('Proyecto')}: {st.get('info', 'name', '')}"])
        top.setData(0, Qt.ItemDataRole.UserRole, ("info", ""))
        self.tree.addTopLevelItem(top)
        if -1 in st.base_indexes():
            self._fill_base_plate(top, -1)
        for i, conn in enumerate(st.connections()):
            if conn.get("type") == base_plates.TYPE:
                self._fill_base_plate(top, i)
            elif conn.get("type") == EP_MODE:
                self._fill_ep(top, i, conn)
            elif conn.get("type") == ST_MODE:
                self._fill_st(top, i, conn)
            elif conn.get("type") == SP_MODE:
                self._fill_sp(top, i, conn)
            elif conn.get("type") == TR_MODE:
                self._fill_tr(top, i, conn)
            elif conn.get("type") == ANG_MODE:
                self._fill_ang(top, i, conn)
            elif conn.get("type") == HSS_MODE:
                self._fill_hss(top, i, conn)
            elif conn.get("type") == CB_MODE:
                self._fill_cb(top, i, conn)
            elif conn.get("type") == AR_MODE:
                self._fill_ar(top, i, conn)
            elif conn.get("type") == CH_MODE:
                self._fill_ch(top, i, conn)
            elif conn.get("type") == PE_MODE:
                self._fill_pe(top, i, conn)
            elif conn.get("type") == HJ_MODE:
                self._fill_hj(top, i, conn)
            elif conn.get("type") == GJ_MODE:
                self._fill_gj(top, i, conn)
            elif conn.get("type") == BC_MODE:
                self._fill_bc(top, i, conn)
            elif conn.get("type") == MH_MODE:
                self._fill_mh(top, i, conn)
            elif conn.get("type") == FL_MODE:
                self._fill_fl(top, i, conn)
            else:
                self._fill_tb(top, i, conn)
        top.setExpanded(True)

    @staticmethod
    def _bold(item: QTreeWidgetItem) -> None:
        font = item.font(0)
        font.setBold(True)
        item.setFont(0, font)

    def _fill_tb(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == "through_bolt" and self.tb.index == index
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(conn['type'])}"])
        item.setIcon(0, type_icon(conn["type"]))
        item.setToolTip(0, tb_summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + tb_summary(conn)])
        pages = ["Viga", "Placa de extremo",
                 "Viga opuesta" if conn.get("opposite") else "Placa posterior",
                 "Muro o columna", "Cortante"]
        for name in pages:
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("tb_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("tb_loads", index))
        results = self.tb.results if current else []
        try:
            names = [c.name for c in tb_combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = []
        names.insert(0, DETAIL_COMBO)
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    f" · {tr(res.governs)}") + (
                    tr(" (desactualizado)") if self.tb.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("tb_checks", index))
        item.setExpanded(current)

    def _fill_base_plate(self, top: QTreeWidgetItem, index: int) -> None:
        st = self.state
        blocks = base_plates.holder(st.data, index)
        ext = base_plates.additions(st.data, index)
        name = st.base_name(index)
        root = QTreeWidgetItem(top, [f"{name} · {tr('Placa base')}" if name
                                     else tr("Placa base")])
        root.setIcon(0, type_icon("base_plate"))
        root.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        current = self.mode == "base_plate" and index == st.active
        geometry = QTreeWidgetItem(root, [tr("Geometría")])
        bp = blocks.get("base_plate", {})
        column = st.section_label(bp.get("column", ""))
        summary = {
            "Columna": (tr("cruciforme {main} + {cross}", main=column,
                           cross=ext.get("column").get("cross", "?"))
                        if (ext.get("column") or {}).get("type") == "cruciform"
                        else column),
            "Placa": " × ".join(str(bp.get(k, "?")) for k in ("N", "B", "tp")),
            "Anclajes": (f"{len(ext.get('anchors'))} {tr('por coordenadas')}" if ext.get("anchors")
                         else tr("{n} de {d}", n=2 * int(bp.get("rods_per_side", 2)),
                                 d=bp.get("rod_diameter", "?"))),
            "Concreto": f"f'c = {bp.get('fc', '?')}",
            "Soldadura": ("CJP" if ext.get("column_weld") == "cjp"
                          else str(bp.get("flange_weld", tr("filete mínimo")))),
            "Refuerzo del pedestal": ", ".join(filter(None, [
                tr("{n} barras de {d}", n=ext.get("pedestal").get("bars", "?"),
                   d=ext.get("pedestal").get("bar_diameter", "?"))
                if ext.get("pedestal") else "",
                tr("horquillas en U") if ext.get("hairpins") else ""])) or tr("ninguno"),
            "Rigidizadores": (tr(str(ext.get("stiffeners").get("layout")))
                              if ext.get("stiffeners") else tr("ninguno")),
            "Llave de cortante": (tr(str(bp["shear_lug"].get("direction", "strong")))
                                  if bp.get("shear_lug") else tr("ninguno")),
            "Arriostres": (", ".join(f"{b.get('face')} {b.get('section', '')}"
                                     for b in ext.get("braces"))
                           + (f" ({ext.get('brace_system')})" if ext.get("brace_system") else "")
                           if ext.get("braces") else tr("ninguno")),
        }
        for name, text in summary.items():
            item = QTreeWidgetItem(geometry, [f"{tr(name)}: {text}"])
            item.setData(0, Qt.ItemDataRole.UserRole, ("section", name))
        loads = QTreeWidgetItem(root, [tr("Cargas")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("loads", ""))
        for case in blocks.get("cases", []):
            item = QTreeWidgetItem(loads, [f"{case.get('name')} ({case.get('type')})"])
            item.setData(0, Qt.ItemDataRole.UserRole, ("loads", ""))
        analysis = QTreeWidgetItem(root, [tr("Combinaciones")])
        if index != st.active:  # they are listed when it is opened
            analysis.setHidden(True)
        if st.valid and index == st.active:
            for combo, _ in st.study().combinations():
                rep = st.reports.get(combo.name)
                if rep is None:
                    text, color = tr("sin resolver"), "#888888"
                elif not rep.results.converged:
                    text, color = tr("no convergió"), "#d03040"
                else:
                    worst = rep.worst
                    text = (tr("ratio máx. {ratio}", ratio=f"{worst.ratio:.2f}" if worst
                               else "0.00")
                            + (f" · {tr(rep.governs)}" if worst else "")
                            + (tr(" (desactualizado)") if st.stale else ""))
                    color = "#2e9e4f" if rep.ok else "#d03040"
                item = QTreeWidgetItem(analysis, [f"{combo.name}: {text}"])
                item.setForeground(0, QColor(color))
                item.setData(0, Qt.ItemDataRole.UserRole, ("combo", combo.name))
        for i in range(root.childCount()):
            root.child(i).setExpanded(True)
        root.setExpanded(current)
        if current:
            self._bold(root)

    def _fill_checks(self) -> None:
        self.checks.setRowCount(0)
        if not self.state.valid:
            return
        units = display_units(self.state.project.info)
        self._check_rows = []
        for name, rep in self.state.reports.items():
            for r in rep.decisive:
                row = self.checks.rowCount()
                self.checks.insertRow(row)
                ok = r.status.value != "ng"
                state = tr({"ok": "Cumple", "ng": "No cumple"}.get(r.status.value, "No rige"))
                # the method in the first column: FEM and analytic decide together
                cells = [f"{name} · {tr(verdict.source(r, rep.fem_checks))}", check_title(r),
                         fmt(r.demand, r.kind, units), fmt(r.capacity, r.kind, units),
                         f"{r.ratio:.2f}" if r.applicable else "—", state, clause_text(r.clause)]
                for c, text in enumerate(cells):
                    item = QTableWidgetItem(text)
                    if c in (2, 3, 4):
                        item.setTextAlignment(Qt.AlignmentFlag.AlignRight
                                              | Qt.AlignmentFlag.AlignVCenter)
                    if c in (4, 5):
                        item.setForeground(QColor("#888888" if not r.applicable else
                                                  "#2e9e4f" if ok else "#d03040"))
                    self.checks.setItem(row, c, item)
                self._check_rows.append((name, r))

    def _fill_anchor_forces(self) -> None:
        """Axial force (tension +) and shear of every anchor, per combination."""
        table = self.anchor_forces
        table.setRowCount(0)
        if not self.state.valid:
            return
        units = display_units(self.state.project.info)
        F, L = Kind.FORCE, Kind.LENGTH
        for name, rep in self.state.reports.items():
            for i, a in enumerate(rep.results.anchors, start=1):
                row = table.rowCount()
                table.insertRow(row)
                cells = [name, str(i), fmt(a.x, L, units), fmt(a.y, L, units),
                         fmt(a.tension, F, units), fmt(a.Vx, F, units), fmt(a.Vy, F, units),
                         fmt((a.Vx**2 + a.Vy**2) ** 0.5, F, units),
                         fmt(a.uplift, Kind.THICKNESS, units, 3)]
                for c, text in enumerate(cells):
                    item = QTableWidgetItem(text)
                    if c >= 2:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignRight
                                              | Qt.AlignmentFlag.AlignVCenter)
                    table.setItem(row, c, item)

    # ------------------------------------------------------------------ navigation
    def _ribbon_tab(self, name: str) -> None:
        self.central.setCurrentWidget(self.loads if name == "Cargas" else self.viewer)
        if name == "Geometría":
            if self.properties.currentWidget() not in self.pages.values():
                self.properties.setCurrentWidget(self.pages["Columna"])
            self.show_model(self._edges)
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_checks()

    def _tree_clicked(self, item: QTreeWidgetItem) -> None:
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if not data:
            return
        kind, name = data
        if kind == "connection":
            mode = self._mode_of(name)
            if mode == "base_plate":
                if self.mode != mode or name != self.state.active:
                    self.set_mode(mode, name)
            else:
                editor = {EP_MODE: self.ep, ST_MODE: self.st,
                          SP_MODE: self.sp, TR_MODE: self.tr,
                          ANG_MODE: self.ang, HSS_MODE: self.hss,
                          CB_MODE: self.cb, AR_MODE: self.ar, CH_MODE: self.ch,
                          PE_MODE: self.pe, HJ_MODE: self.hj, GJ_MODE: self.gj,
                          BC_MODE: self.bc, MH_MODE: self.mh, FL_MODE: self.fl}.get(mode, self.tb)
                if self.mode != mode or editor.index != name:
                    self.set_mode(mode, name)
            return
        if kind.startswith("ep_"):
            self._ep_tree_clicked(kind, name)
            return
        if kind.startswith("st_"):
            self._st_tree_clicked(kind, name)
            return
        if kind.startswith("sp_"):
            self._sp_tree_clicked(kind, name)
            return
        if kind.startswith("tr_"):
            self._tr_tree_clicked(kind, name)
            return
        if kind.startswith("ang_"):
            self._ang_tree_clicked(kind, name)
            return
        if kind.startswith("hss_"):
            self._hss_tree_clicked(kind, name)
            return
        if kind.startswith("cb_"):
            self._cb_tree_clicked(kind, name)
            return
        if kind.startswith("ar_"):
            self._ar_tree_clicked(kind, name)
            return
        if kind.startswith("ch_"):
            self._ch_tree_clicked(kind, name)
            return
        if kind.startswith("pe_"):
            self._pe_tree_clicked(kind, name)
            return
        if kind.startswith("hj_"):
            self._hj_tree_clicked(kind, name)
            return
        if kind.startswith("gj_"):
            self._gj_tree_clicked(kind, name)
            return
        if kind.startswith("bc_"):
            self._bc_tree_clicked(kind, name)
            return
        if kind.startswith("mh_"):
            self._mh_tree_clicked(kind, name)
            return
        if kind.startswith("fl_"):
            self._fl_tree_clicked(kind, name)
            return
        if kind.startswith("tb_"):
            index = name[0] if kind == "tb_page" else name
            if self.mode != "through_bolt" or self.tb.index != index:
                self.set_mode("through_bolt", index)
            if kind == "tb_page":
                self.tb_ribbon.select("Geometría")
                self.show_tb_page(name[1])
            elif kind == "tb_loads":
                self.tb_ribbon.select("Cargas")
            else:
                self.tb_ribbon.select("Verificación")
            return
        if kind == "info":
            if self.mode == EP_MODE:
                self.show_ep_page("Identificación")
            elif self.mode == ST_MODE:
                self.show_st_page("Identificación")
            elif self.mode == SP_MODE:
                self.show_sp_page("Identificación")
            elif self.mode == TR_MODE:
                self.show_tr_page("Identificación")
            elif self.mode == ANG_MODE:
                self.show_ang_page("Identificación")
            elif self.mode == HSS_MODE:
                self.show_hss_page("Identificación")
            elif self.mode == CB_MODE:
                self.show_cb_page("Identificación")
            elif self.mode == AR_MODE:
                self.show_ar_page("Identificación")
            elif self.mode == CH_MODE:
                self.show_ch_page("Identificación")
            elif self.mode == PE_MODE:
                self.show_pe_page("Identificación")
            elif self.mode == HJ_MODE:
                self.show_hj_page("Identificación")
            elif self.mode == GJ_MODE:
                self.show_gj_page("Identificación")
            elif self.mode == BC_MODE:
                self.show_bc_page("Identificación")
            elif self.mode == MH_MODE:
                self.show_mh_page("Identificación")
            elif self.mode == FL_MODE:
                self.show_fl_page("Identificación")
            elif self.mode == "through_bolt":
                self.show_tb_page("Identificación")
            else:
                self.show_section("Ficha")
            return
        owner = item
        while (owner.data(0, Qt.ItemDataRole.UserRole) or ("",))[0] != "connection":
            owner = owner.parent()
        index = owner.data(0, Qt.ItemDataRole.UserRole)[1]
        if self.mode != "base_plate" or index != self.state.active:
            self.set_mode("base_plate", index)
        if index != self.state.active:  # a base plate is being solved
            return
        if kind == "section":
            self.ribbon.select("Geometría")
            self.show_section(name)
        elif kind == "loads":
            self.ribbon.select("Cargas")
        elif kind == "combo" and name in self.state.reports:
            self.ribbon.select("Análisis")
            self.show_results(name)

    def show_section(self, name: str) -> None:
        self.properties.setCurrentWidget(self.pages[name])

    def _sync_cjp(self) -> None:
        self.cjp.blockSignals(True)
        self.cjp.setChecked(self.state.ext("column_weld") == "cjp")
        self.cjp.blockSignals(False)

    def edit_sections(self) -> None:
        SectionsDialog(self.state, self).exec()

    def edit_materials(self) -> None:
        MaterialsDialog(self.state, self).exec()

    def show_analysis_settings(self) -> None:
        self.properties.setCurrentWidget(self.analysis_panel)

    def show_checks(self) -> None:
        self.bottom.setCurrentWidget(self.checks)
        self.properties.setCurrentWidget(self.detail)
        if self.checks.rowCount() and not self.checks.selectedItems():
            self.checks.selectRow(0)
        elif not self.checks.rowCount():
            self.detail.setHtml(tr("<p>No hay verificaciones todavía. Resuelva el modelo en la "
                                   "pestaña Análisis.</p>"))

    # ------------------------------------------------------------------ 3D
    def _ensure_mesh(self) -> bool:
        st = self.state
        if not st.valid:
            return False
        if st.mesh is None:
            try:
                st.mesh = st.study().mesh(st.model)
            except Exception as exc:
                self.log.appendPlainText(tr("No se pudo mallar: {error}", error=exc))
                self.status_label.setText(tr("No se pudo mallar: {error}", error=exc))
                return False
            m = st.mesh
            self.analysis_panel.info.setText(
                tr("Malla actual: {nodes} nodos y {elements} hexaedros (tamaño fino {size}).",
                   nodes=len(m.nodes), elements=m.element_count,
                   size=fmt(m.settings.size_fine, Kind.THICKNESS, st.units, 3)))
            if m.settings.fast:
                self.analysis_panel.info.setText(self.analysis_panel.info.text() + " "
                                                 + tr("Malla rápida."))
        return True

    def show_model(self, edges: bool = False) -> None:
        self._view, self._edges = "model", edges
        self._refresh_view(reset=True)

    def _refresh_view(self, reset: bool = False) -> None:
        if self._view != "model" or not self._ensure_mesh():
            return
        st = self.state
        self.viewer.show_model(st.model, st.mesh, self._edges, reset=reset,
                               length=st.study().length_text,
                               numbers=bool(st.extras.anchors))

    def _fill_parts(self) -> None:
        """The models of the results: the base plate and each W-shape brace."""
        faces = list(dict.fromkeys(run.face for rep in self.state.reports.values()
                                   for run in rep.brace_runs))
        current = self.part_box.currentData()
        self.part_box.clear()
        self.part_box.addItem(tr("Placa base"), "")
        for face in faces:
            self.part_box.addItem(f"{tr('Arriostre')} {face}", face)
        self.part_box.setCurrentIndex(max(0, self.part_box.findData(current)))
        self.part_box.setEnabled(bool(faces))

    def show_results(self, combo: str | None = None) -> None:
        st = self.state
        name = combo or self.combo_box.currentText() or self._current_combo
        if not name or name not in st.reports:
            return
        vtu = st.base_dir() / f"{re.sub(r'[^A-Za-z0-9_-]+', '_', name)}.vtu"
        if not vtu.exists() or st.model is None:
            return
        first = self._view != "results"
        self._view, self._current_combo = "results", name
        self.combo_box.setCurrentText(name)
        self.central.setCurrentWidget(self.viewer)
        run = next((r for r in st.reports[name].brace_runs
                    if r.face == self.part_box.currentData()), None)
        if run is not None and run.vtu is not None and run.vtu.exists():
            self.viewer.show_brace_results(run.vtu, str(self.field_box.currentData()),
                                           f"{name}, {tr('Arriostre')} {run.face}",
                                           self.scale_box.value())
            return
        units = display_units(st.project.info)
        sample = fmt(1000.0, Kind.FORCE, units, 6).split()
        self.viewer.show_results(vtu, st.model, st.reports[name].results,
                                 self.field_box.currentData(), self.scale_box.value(),
                                 unit_force=float(sample[0]) / 1000.0, force_label=sample[-1],
                                 reset=first)

    # ------------------------------------------------------------------ analysis
    def solve(self) -> None:
        st = self.state
        if self.worker is not None or not self._ensure_mesh():
            return
        try:
            find_ccx(st.settings.ccx)
        except CcxError as exc:
            self._warn("CalculiX", str(exc))
            return
        selected = set(self.loads.selected())
        combos = [(c, ld) for c, ld in st.study().combinations() if c.name in selected]
        if not combos:
            self._inform(tr("Resolver"),
                   tr("Marque al menos una combinación en la pestaña Cargas."))
            return
        out = st.base_dir()
        out.mkdir(parents=True, exist_ok=True)
        st.clear_results()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(
            tr("Malla: {nodes} nodos, {elements} hexaedros. Salida: {out}",
               nodes=len(st.mesh.nodes), elements=st.mesh.element_count, out=out))
        self.worker = SolveWorker(st.study(), combos, out, st.model, st.mesh)
        self.worker.started_combo.connect(self._combo_started)
        self.worker.combo_done.connect(self._combo_done)
        self.worker.curve_done.connect(self._brace_curve_done)
        self.worker.combo_failed.connect(
            lambda n, msg: self._log_failure(tr("{name}: falló. {msg}", name=n, msg=msg), n))
        self.worker.combo_warning.connect(
            lambda n, msg: self.log.appendPlainText(tr("Aviso: {msg}", msg=msg)))
        self.worker.cancelled.connect(self._cancelled)
        self.worker.stage.connect(lambda n, text: self.solve_progress.stage(f"{n}: {text}"))
        self.worker.combo_failed.connect(
            lambda n, msg: self.solve_progress.combo_finished(
                tr("{name}: falló. {msg}", name=n, msg=msg), n))
        self.worker.finished.connect(self._solve_finished)
        self._cancelled_run = False
        self._done, self._total = 0, len(combos) + len(self.worker.curves)
        self.solve_progress.start(self._total, st.mesh.element_count, len(st.mesh.nodes),
                                  self.worker.plan.threads, runs=self.worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self.stop_button.setEnabled(True)
        self.solve_button.setEnabled(False)
        self._sync_panel()
        self._progress_timer.start()
        self.worker.start()

    def stop(self) -> None:
        """Stop the calculation going on, whatever the connection."""
        running = [w for w in (getattr(self, n, None) for n in ("worker", *self.WORKERS))
                   if w is not None]
        for worker in running:
            worker.cancel.set()
        if running:
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _cancelled(self) -> None:
        self._cancelled_run = True
        self.log.appendPlainText(tr("Análisis detenido."))

    def show_progress(self) -> None:
        self.solve_progress.show()
        self.solve_progress.raise_()

    def _combo_started(self, name: str) -> None:
        self._running = name
        self.log.appendPlainText(tr("{name}: resolviendo con CalculiX…", name=name))
        sta = self.state.base_dir() / f"{re.sub(r'[^A-Za-z0-9_-]+', '_', name)}.sta"
        self.solve_progress.combo_started(name, sta)

    def _poll_progress(self) -> None:
        if self.worker is None and all(getattr(self, name, None) is None for name in
                                       ("tb_worker", "ep_worker", "st_worker", "sp_worker",
                                        "tr_worker", "ang_worker", "hss_worker", "cb_worker",
                                        "ar_worker", "ch_worker",
                                        "pe_worker", "hj_worker", "gj_worker", "bc_worker",
                                        "fl_worker")):
            return
        if not self.solve_progress.isVisible():
            self.solve_progress.poll()
        self.progress.setValue(int(100 * self.solve_progress.overall()))

    def _combo_done(self, name: str, report: object) -> None:
        self._done += 1
        res = report.results
        units = display_units(self.state.project.info)
        worst = report.worst
        summary = (
            f"{name}: " + (tr("convergió") if res.converged else
                           tr("NO convergió ({pct} % de la carga)",
                              pct=f"{100 * res.load_fraction:.0f}"))
            + tr(" en {s} s. Tracción total en anclajes {t}, compresión {c}, equilibrio {e} %.",
                 s=f"{res.solver.get('seconds', 0):.0f}",
                 t=fmt(res.anchor_tension_total, Kind.FORCE, units),
                 c=fmt(res.bearing_force, Kind.FORCE, units),
                 e=f"{100 * res.equilibrium_error:.2f}")
            + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                  ratio=f"{worst.ratio:.2f} ({tr(report.governs)})") if worst else ""))
        if self.state.mesh is not None and self.state.mesh.settings.fast:
            summary += " " + tr("(malla rápida)")
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)
        self.state.set_report(name, report)
        self.show_results(name)

    def _brace_curve_done(self, title: str, curve) -> None:
        self._done += 1
        text = tr("{curve}: P_u = {P} ({limit}).", curve=title,
                  P=fmt(curve.y_u, Kind.FORCE, display_units(self.state.project.info)),
                  limit=tr(curve.limit))
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, title)
        self.state.set_brace_curve(curve)

    def _solve_finished(self) -> None:
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.progress.hide()
        self.worker = None
        self._running = None
        self.stop_button.setEnabled(False)
        self._sync_panel()
        self._update_status()

    # ------------------------------------------------------------------ checks and report
    def _check_selected(self) -> None:
        rows = {i.row() for i in self.checks.selectedItems()}
        if not rows or not self.state.valid:
            return
        name, r = self._check_rows[min(rows)]
        units = display_units(self.state.project.info)
        lines = "".join(
            f"<tr><td>{escape(plain_math(s.symbol))}</td>"
            f"<td>{escape(plain_math(expression_text(s.expression)))}</td>"
            f"<td align='right'>{escape(fmt(s.value, s.kind, units))}</td></tr>" for s in r.steps)
        ok = r.status.value != "ng"
        word = (tr("cumple") if ok else tr("no cumple")) if r.applicable else tr("no rige")
        color = ("#2e9e4f" if ok else "#d03040") if r.applicable else "#888888"
        why = ""
        if not r.applicable and r.id.startswith("anchor.reinforcement"):
            why = ("<p>" + escape(tr(
                "No rige: ninguna barra del pedestal está a menos de 0.5·hef de un anclaje en "
                "tracción; rige el arrancamiento del concreto.")) + "</p>")
        tips = ""
        rep = self.state.reports.get(name)
        if rep is not None and r.id in rep.advice and r.applicable:
            tips = ("<h4>" + tr("Recomendaciones") + "</h4><ul>"
                    + "".join(f"<li>{escape(a)}</li>" for a in rep.advice[r.id]) + "</ul>"
                    + "<p><small>" + escape(tr(
                        "Cambios posibles para que cumpla, uno a la vez; los valores son "
                        "estimaciones: vuelva a resolver después de cambiar los datos."))
                    + "</small></p>")
        self.detail.setHtml(
            f"<h3>{escape(check_title(r))}</h3><p>"
            + escape(tr("Combinación {name}. Referencia: {clause}.", name=name,
                        clause=clause_text(r.clause)))
            + "</p><p>" + tr("Demanda {d}, capacidad {c}, ratio <b>{r}</b>:",
                             d=escape(fmt(r.demand, r.kind, units)),
                             c=escape(fmt(r.capacity, r.kind, units)), r=f"{r.ratio:.2f}")
            + f" <span style='color:{color}'>{word}</span>.</p>" + why + tips
            +
            f"<table cellspacing='0' cellpadding='4' border='1'><tr><th>{tr('Símbolo')}</th>"
            f"<th>{tr('Expresión')}</th><th>{tr('Valor')}</th></tr>{lines}</table>"
            "<p><small>" + tr("El reporte completo muestra las fórmulas con notación matemática.")
            + "</small></p>")

    def _report_html(self, traces: bool = True, figure_base: str = "") -> str | None:
        st = self.state
        if not st.reports or not st.valid:
            self._inform(tr("Reporte"), tr("Primero resuelva el modelo."))
            return None
        st.base_dir().mkdir(parents=True, exist_ok=True)
        reports = list(st.reports.values())
        figures = self._report_figures(reports)
        return st.study().report_html(reports, st.model, st.mesh, traces=traces,
                                      figures=figures, figure_base=figure_base,
                                      curves=st.curve_list())

    def _report_figures(self, reports: list) -> dict:
        """Figures of the report; why they are missing goes to the solver log."""
        st = self.state
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return {}
        if not self._ensure_mesh():
            return {}
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        study = st.study()
        figures = study.figures(st.base_dir(), reports, st.model, st.mesh, st.curve_list())
        for error in study.figure_errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_report(self) -> Path | None:
        html = self._report_html()
        if html is None:
            return None
        path = self.state.base_dir() / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.log.appendPlainText(tr("Reporte escrito en {path}", path=path))
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_report(self) -> None:
        path = self.generate_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def export_docx(self, path: str | None = None) -> Path | None:
        st = self.state
        if not st.reports or not st.valid:
            self._inform(tr("Reporte"), tr("Primero resuelva el modelo."))
            return None
        if not path:
            default = str(st.base_dir() / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        reports = list(st.reports.values())
        figures = self._report_figures(reports)
        out = st.study().report_docx(Path(path), reports, st.model, st.mesh, figures,
                                     st.base_dir(), curves=st.curve_list())
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_pdf(self, path: str | None = None) -> Path | None:
        # a file URL: a Windows path (C:\\...) is not a valid image source for QTextDocument
        base = QUrl.fromLocalFile(str(self.state.base_dir())).toString() + "/"
        html = self._report_html(traces=False, figure_base=base)
        if html is None:
            return None
        if not path:
            default = str(self.state.base_dir() / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(path)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        printer.setPageOrientation(QPageLayout.Orientation.Portrait)
        document = QTextDocument()
        document.setHtml(html.replace('width="470"', 'width="330"')
                         .replace('width="940"', 'width="660"'))
        document.print_(printer)
        self.log.appendPlainText(tr("PDF escrito en {path}", path=path))
        return Path(path)

    # ------------------------------------------------------------------ files
    def _confirm_discard(self) -> bool:
        if not self.state.dirty:
            return True
        answer = QMessageBox.question(
            self, tr("Cambios sin guardar"),
            tr("El proyecto tiene cambios sin guardar. ¿Descartarlos?"),
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel)
        return answer == QMessageBox.StandardButton.Discard

    def new_project(self) -> None:
        if self.batch_running:
            return
        if not self._confirm_discard():
            return
        picker = ConnectionPicker(self, title="Nuevo proyecto")
        if not picker.exec() or not picker.selected:
            return
        for editor in self.editors().values():
            editor.forget()
        self._outcomes.clear()
        if picker.template is not None:
            self.state.new_from_template(picker.template)
        else:
            self.state.new(picker.selected)
        self._select_first()
        if picker.template is None:
            self._tell_left_out()

    def open_project(self, path: str | None = None) -> None:
        if self.batch_running:
            return
        if not path:
            if not self._confirm_discard():
                return
            path, _ = QFileDialog.getOpenFileName(self, tr("Abrir proyecto"), "",
                                                  tr("Proyecto OpenConex (*.ocnx *.json)"))
        if not path:
            return
        try:
            self.state.open(path)
        except Exception as exc:
            QMessageBox.critical(self, tr("Abrir proyecto"),
                                 tr("No se pudo abrir {path}:\n{error}", path=path, error=exc))
            return
        for editor in self.editors().values():
            editor.forget()
        self._outcomes.clear()
        self._select_first()
        self._current_ribbon().select("Geometría")

    def save_project(self) -> None:
        if self.state.path is None:
            self.save_project_as()
        else:
            self.state.save()

    def save_project_as(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, tr("Guardar proyecto"), "",
                                              tr("Proyecto OpenConex (*.ocnx)"))
        if path:
            self.state.save(path if path.endswith(".ocnx") else path + ".ocnx")

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if not self._confirm_stop_update():
            event.ignore()
            return
        self.stop_batch()
        if self.worker is not None:
            self.worker.cancel.set()
            self.worker.wait(5000)
        for name in self.WORKERS:
            if getattr(self, name, None) is not None:
                getattr(self, name).cancel.set()
                getattr(self, name).wait(5000)
        if not self._confirm_discard():
            event.ignore()
            return
        self.viewer.close_plotter()
        event.accept()


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    app = QApplication.instance() or QApplication(argv)
    set_language(str(settings().value("language", "es")))
    app.setApplicationName("OpenFEMConex")
    app.setApplicationVersion(__version__)
    window = MainWindow()
    if len(argv) > 1 and Path(argv[1]).exists():
        window.open_project(argv[1])
    window.show()
    QTimer.singleShot(3000, window, window.check_updates_on_start)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
