# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Data that OpenFEMConex adds to an OpenConex project.

They live under the top-level key ``"openfemconex"`` of the ``.ocnx`` file:
anchor rods at free coordinates, the pedestal reinforcement and stiffeners.
OpenConex itself rejects unknown keys, so a file that uses these additions
opens only with OpenFEMConex.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openconex.io.project import FORMAT_VERSION, Project
from openconex.units import Kind

__all__ = ["KEY", "LAWS", "CrossShape", "Extras", "Hairpins", "MaterialLaw", "PedestalRebar",
           "StiffenerSpec", "law_from_dict", "load_extended", "parse_brace_system",
           "parse_braces", "parse_extras", "split_data"]

KEY = "openfemconex"
STIFFENER_LAYOUTS = ("alma", "alma y bordes", "bordes", "radial")
HOOKS = ("90", "180", "recta")
LAWS = ("bilineal", "elastoplastica", "trilineal", "tabla")
"""Constitutive laws of the steels in the FEM model."""


@dataclass(frozen=True)
class PedestalRebar:
    bars: int
    """Number of longitudinal bars, spread evenly along the perimeter."""
    bar_diameter: float
    cover: float
    """Clear cover to the ties [mm]."""
    fy: float
    tie_diameter: float
    tie_spacing: float
    tie_legs: int = 2
    """Tie legs crossing the shear breakout plane."""
    top_ties: int = 2
    """Ties within the top of the pedestal that act as anchor reinforcement in shear."""
    hook: str = "90"
    """End of the longitudinal bars at the top: ``90`` or ``180`` (standard hooks,
    ACI 318-19 Table 25.3.1) or ``recta`` (straight bar)."""
    height: float = 0.0
    """Pedestal height: shears add V·h to the moment at its base [mm]."""

    @property
    def hooked(self) -> bool:
        return self.hook in HOOKS[:2]

    @property
    def bar_area(self) -> float:
        return math.pi * self.bar_diameter**2 / 4

    @property
    def tie_area(self) -> float:
        return math.pi * self.tie_diameter**2 / 4

    def positions(self, N: float, B: float) -> list[tuple[float, float]]:
        """Bar centres on the rectangle inset by cover, tie and half a bar (N along x)."""
        inset = self.cover + self.tie_diameter + self.bar_diameter / 2
        a, b = N - 2 * inset, B - 2 * inset
        if a <= 0 or b <= 0 or self.bars < 4:
            return []
        perimeter = 2 * (a + b)
        out = []
        for i in range(self.bars):
            s = perimeter * i / self.bars
            if s < a:
                x, y = -a / 2 + s, -b / 2
            elif s < a + b:
                x, y = a / 2, -b / 2 + (s - a)
            elif s < 2 * a + b:
                x, y = a / 2 - (s - a - b), b / 2
            else:
                x, y = -a / 2, b / 2 - (s - 2 * a - b)
            out.append((x, y))
        return out


@dataclass(frozen=True)
class StiffenerSpec:
    layout: str
    """``alma`` (one per flange, in line with the web), ``bordes`` (two per flange, at its
    edges), ``alma y bordes`` (three per
    flange) or ``radial`` (round columns)."""
    length: float
    """Horizontal projection from the column face [mm]."""
    height: float
    """Height at the column face [mm]."""
    thickness: float
    end_height: float
    """Height at the free end (a small value gives a nearly triangular plate) [mm]."""
    grade: str = "ASTM A36"
    count: int = 8
    """Number of stiffeners of the radial layout."""
    weld: float | None = None
    """Fillet size of the stiffener welds; None = minimum of Table J2.4 [mm]."""


@dataclass(frozen=True)
class Hairpins:
    """Inverted U bars (hairpins) placed over each anchor as anchor reinforcement.

    Each hairpin straddles its anchor along x: two vertical legs at ``offset`` on each
    side, joined by the bend near the top of the concrete. Both legs cross the
    breakout cone of the anchor.
    """

    count: int
    """Hairpins per anchor."""
    diameter: float
    fy: float
    offset: float
    """Horizontal distance from the anchor axis to each leg [mm]."""
    leg_length: float
    """Length of each leg below the bend [mm]."""
    cover: float = 50.0
    """Clear cover from the top of the concrete to the bend [mm]."""

    @property
    def bar_area(self) -> float:
        return math.pi * self.diameter**2 / 4

    def legs(self, anchors: list[tuple[float, float]]) -> list[tuple[float, float]]:
        """Plan position of every leg; the hairpins of one anchor are spaced 3 db in y."""
        out = []
        for ax, ay in anchors:
            for k in range(self.count):
                dy = (k - (self.count - 1) / 2) * 3 * self.diameter
                out += [(ax - self.offset, ay + dy), (ax + self.offset, ay + dy)]
        return out


@dataclass(frozen=True)
class CrossShape:
    """Second W-shape of a cruciform column, split in two tees welded to the main web."""

    name: str
    d: float
    bf: float
    tf: float
    tw: float


@dataclass(frozen=True)
class MaterialLaw:
    """Stress-strain law of a steel in the FEM model (true stress, plastic strain).

    ``bilineal``: yield at Fy, then the slope ``hardening`` up to the plastic strain
    ``eps_u``. ``elastoplastica``: perfectly plastic at Fy. ``trilineal``: plateau at
    Fy up to the plastic strain ``eps_sh``, then linear up to Fu at ``eps_u``.
    ``tabla``: the (stress, plastic strain) points of ``table``.
    """

    law: str = "bilineal"
    nu: float = 0.3
    hardening: float | None = None
    """Slope of the bilinear law [MPa]; None = E/1000."""
    eps_sh: float = 0.015
    eps_u: float = 0.15
    table: tuple[tuple[float, float], ...] = ()

    def curve(self, Fy: float, Fu: float, E: float) -> tuple[tuple[float, float], ...]:
        if self.law == "elastoplastica":
            return ((Fy, 0.0),)
        if self.law == "trilineal":
            return ((Fy, 0.0), (Fy, self.eps_sh), (max(Fu, Fy), self.eps_u))
        if self.law == "tabla":
            return self.table
        H = E / 1000 if self.hardening is None else self.hardening
        return ((Fy, 0.0), (Fy + H * self.eps_u, self.eps_u))

    def check(self, Fy: float, Fu: float) -> None:
        if not 0.0 <= self.nu < 0.5:
            raise ValueError("el coeficiente de Poisson debe estar entre 0 y 0.5")
        if self.law == "trilineal" and not 0.0 <= self.eps_sh < self.eps_u:
            raise ValueError("la deformación de endurecimiento debe ser menor que la última")
        if self.law in ("bilineal", "trilineal") and self.eps_u <= 0:
            raise ValueError("la deformación plástica última debe ser positiva")
        if self.law == "tabla":
            pts = self.table
            if not pts or pts[0][1] != 0.0:
                raise ValueError("la tabla del material debe empezar con deformación plástica 0")
            if any(b[1] <= a[1] or b[0] < a[0] for a, b in zip(pts, pts[1:], strict=False)):
                raise ValueError("la tabla del material debe crecer en deformación y no bajar "
                                 "en esfuerzo")


@dataclass(frozen=True)
class Extras:
    anchors: tuple[tuple[float, float], ...] | None = None
    pedestal: PedestalRebar | None = None
    stiffeners: StiffenerSpec | None = None
    hairpins: Hairpins | None = None
    cross: CrossShape | None = None
    """Cross W-shape of a cruciform column; None = the column of the project alone."""
    laws: dict[str, MaterialLaw] | None = None
    """FEM constitutive law of each steel by name; missing = bilinear E/1000."""
    cjp: bool = False
    """Column-to-plate weld of complete joint penetration instead of fillets."""
    connection: str = ""
    """Name of the connection (identification card of the report)."""
    rows_weak: bool = False
    """The two anchor rows face the weak axis: at y = ±f, the rods of a row along x."""
    tilt: tuple[float, float] = (0.0, 0.0)
    """Inclination of the column from the vertical in the x-z and y-z elevations
    [degrees] (BasePlateModel.tilt_x, tilt_y). The forces of the project are then in the
    axes of the column."""
    braces: tuple = ()
    """Braces reaching the base through gusset plates (:class:`openfemconex.brace.Brace`)."""
    brace_seismic: Any = None
    """Seismic design of the braces, AISC 341-22
    (:class:`openfemconex.brace_seismic.BraceSeismic`); None = not seismic."""

    brace_curves: bool = True
    """Solve the force-displacement curves of the W-shape braces (:mod:`.brace_w_fem`)."""

    def law(self, grade: str) -> MaterialLaw:
        return (self.laws or {}).get(grade) or MaterialLaw()


def split_data(data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Project data without the OpenFEMConex block, and that block."""
    ext = data.get(KEY) or {}
    return {k: v for k, v in data.items() if k != KEY}, ext


def _hook(block: dict[str, Any]) -> str:
    """Hook of the pedestal bars; older files have ``hooked`` (true = 90°)."""
    hook = str(block.get("hook", "90" if block.get("hooked", True) else "recta"))
    if hook not in HOOKS:
        raise ValueError(f"gancho desconocido: {hook}")
    return hook


def parse_extras(project: Project, ext: dict[str, Any]) -> Extras:
    """Convert the texts of the block (values with units) to internal units."""
    def q(value: Any, kind: Kind = Kind.LENGTH) -> float:
        return project.quantity(value, kind)

    anchors = None
    if ext.get("anchors"):
        anchors = tuple((q(x), q(y)) for x, y in ext["anchors"])
        if len(anchors) < 2:
            raise ValueError("se necesitan al menos dos anclajes")
    pedestal = None
    p = ext.get("pedestal")
    if p:
        pedestal = PedestalRebar(
            bars=int(p.get("bars", 8)), bar_diameter=q(p["bar_diameter"]),
            cover=q(p.get("cover", "40 mm")), fy=q(p.get("fy", "420 MPa"), Kind.STRESS),
            tie_diameter=q(p.get("tie_diameter", "10 mm")),
            tie_spacing=q(p.get("tie_spacing", "150 mm")), tie_legs=int(p.get("tie_legs", 2)),
            top_ties=int(p.get("top_ties", 2)), hook=_hook(p),
            height=q(p.get("height", 0.0)))
        if pedestal.bars < 4:
            raise ValueError("el pedestal necesita al menos 4 barras longitudinales")
    stiffeners = None
    s = ext.get("stiffeners")
    if s:
        layout = s.get("layout", "alma")
        if layout not in STIFFENER_LAYOUTS:
            raise ValueError(f"disposición de rigidizadores desconocida: {layout}")
        stiffeners = StiffenerSpec(
            layout=layout, length=q(s["length"]), height=q(s["height"]),
            thickness=q(s["thickness"], Kind.THICKNESS),
            end_height=q(s.get("end_height", "25 mm")), grade=s.get("grade", "ASTM A36"),
            count=int(s.get("count", 8)),
            weld=q(s["weld"], Kind.THICKNESS) if s.get("weld") else None)
        if stiffeners.end_height > stiffeners.height:
            raise ValueError("la altura del extremo del rigidizador supera la altura total")
    hairpins = None
    h = ext.get("hairpins")
    if h:
        hairpins = Hairpins(
            count=int(h.get("count", 1)), diameter=q(h.get("diameter", "16 mm")),
            fy=q(h.get("fy", "420 MPa"), Kind.STRESS), offset=q(h.get("offset", "75 mm")),
            leg_length=q(h.get("leg_length", "600 mm")), cover=q(h.get("cover", "50 mm")))
        if hairpins.count < 1:
            raise ValueError("se necesita al menos una horquilla por anclaje")
    cross = None
    c = ext.get("column")
    if c and c.get("type") == "cruciform":
        cross = cross_shape(project, str(c["cross"]))
    laws = {}
    for name, m in (ext.get("materials") or {}).items():
        laws[name] = law_from_dict(m, lambda v: q(v, Kind.STRESS))
    library = project.material_library()
    for name, law in laws.items():
        if name in library:
            law.check(library[name].Fy, library[name].Fu)
    weld = str(ext.get("column_weld", "filete")).lower()
    if weld not in ("filete", "cjp"):
        raise ValueError(f"soldadura columna-placa desconocida: {weld}")
    tilt = (float(ext.get("column_tilt_x") or 0.0), float(ext.get("column_tilt_y") or 0.0))
    return Extras(anchors=anchors, pedestal=pedestal, stiffeners=stiffeners, hairpins=hairpins,
                  cross=cross, laws=laws or None, cjp=weld == "cjp",
                  connection=str(ext.get("connection", "")).strip(),
                  rows_weak=bool(ext.get("rows_weak_axis", False)), tilt=tilt,
                  braces=(braces := parse_braces(project, ext.get("braces") or ())),
                  brace_seismic=parse_brace_system(project, ext.get("brace_system"), braces),
                  brace_curves=bool(ext.get("brace_curves", True)))


def parse_brace_system(project: Project, system: Any, braces: tuple):
    """Seismic design of the braces (:class:`openfemconex.brace_seismic.BraceSeismic`),
    or None: ``brace_system`` is ``"OCBF"``, ``"SCBF"`` or empty."""
    system = str(system or "").strip().upper()
    if not system or not braces:
        return None
    from openfemconex.brace_seismic import SYSTEMS, BraceSeismic, capacity

    if system not in SYSTEMS:
        raise ValueError(f"sistema de arriostramiento desconocido: {system}")
    quakes = frozenset(c.name for c in project.cases if c.type.value == "E")
    combos = project.load_combinations()
    if system == "OCBF" and quakes and not any(c.overstrength for c in combos):
        raise ValueError("los arriostres OCBF necesitan las combinaciones con sobrerresistencia: "
                         "indique Ω0 en Cargas (AISC 341-22 F1.6a)")
    out = BraceSeismic(system, quakes, project.material_library())
    for b in braces:
        capacity(b, system, out.steel(b))  # R_y and R_t must exist
    return out


def parse_braces(project: Project, items) -> tuple:
    """Braces of the ``braces`` list (values with units, see ``docs/arriostres.md``)."""
    from openconex.core.model import BoltSpec, Threads

    from openfemconex import bracing_w
    from openfemconex.brace import (
        FACES,
        Brace,
        BraceBolts,
        BraceKind,
        Gusset,
        Reinforcement,
        section_of,
    )
    from openfemconex.end_plate_project import _Reader

    def q(value: Any, kind: Kind = Kind.LENGTH) -> float:
        return project.quantity(value, kind)

    out = []
    seen = set()
    for item in items:
        face = str(item.get("face", "+x"))
        if face not in FACES:
            raise ValueError(f"cara de arriostre desconocida: {face}")
        if face in seen:
            raise ValueError(f"hay dos arriostres en la cara {face}")
        seen.add(face)
        angle = float(item.get("angle", 45))
        if not 15.0 <= angle <= 75.0:
            raise ValueError("el ángulo del arriostre con la horizontal debe estar entre "
                             "15° y 75°")
        shape = str(item.get("kind", "hss"))
        w = shape in bracing_w.KINDS
        if w:
            item = {**bracing_w.DEFAULTS[shape], **item}
        kind = BraceKind.W if w else BraceKind(shape)
        try:
            section = section_of(str(item["section"]), kind)
        except (LookupError, ValueError) as exc:
            from openfemconex.own_sections import why

            raise ValueError(f"perfil no válido para el arriostre {face}: "
                             f"{item.get('section', '—')}{why(item.get('section'))}") from exc
        if kind is BraceKind.HSS:
            grade = item.get("grade") or ("ASTM A500 Gr. C (round)" if section.round
                                          else "ASTM A500 Gr. C (rectangular)")
        else:
            grade = item.get("grade") or (bracing_w.TEE_GRADE if w else "ASTM A36")
        g = item.get("gusset") or {}
        gusset = Gusset(
            thickness=q(g.get("thickness", "16 mm"), Kind.THICKNESS),
            length=q(g.get("length", "300 mm")), height=q(g.get("height", "300 mm")),
            grade=g.get("grade", "ASTM A572 Gr. 50"), edge=q(g.get("edge", "40 mm")),
            side=q(g.get("side", "40 mm")), clip=q(g.get("clip", "20 mm")),
            to_column=bool(g.get("to_column", True)), gap=q(g.get("gap", "0 mm")),
            weld_plate=q(g.get("weld_plate", "8 mm"), Kind.THICKNESS),
            weld_column=q(g.get("weld_column", "8 mm"), Kind.THICKNESS),
            k=float(g.get("k", 0.65)))
        bolts = w_end = None
        b = item.get("bolts") or {}
        if kind is not BraceKind.HSS:
            bolt = BoltSpec(diameter=q(b.get("diameter", "3/4 in")),
                            grade=b.get("grade", "ASTM F3125 Gr. A325"),
                            threads=Threads(b.get("threads", "N")), bolts=project.bolt_library())
        if w:
            w_end = bracing_w.read_end(item, bolt, gusset.grade, f"arriostre {face}",
                                       _Reader(project.info.unit_system()))
        elif kind is not BraceKind.HSS:
            bolts = BraceBolts(bolt=bolt, rows=int(b.get("rows", 3)), lines=int(b.get("lines", 1)),
                               pitch=q(b.get("pitch", "3 in")), gage=q(b.get("gage", "0 mm")),
                               gage_heel=q(b.get("gage_heel", "0 mm")),
                               end=q(b.get("end", "1.5 in")))
            if bolts.rows < 2 or bolts.lines not in (1, 2):
                raise ValueError("el arriostre de ángulos necesita al menos 2 pernos por línea "
                                 "y 1 o 2 líneas de gramil")
        reinforcement = None
        rb = item.get("reinforcement") or {}
        if w and not bracing_w.reinforced(item):
            rb = {}  # the plates go under angles bolted to the flanges
        if rb.get("thickness") not in (None, ""):
            reinforcement = Reinforcement(
                thickness=q(rb["thickness"], Kind.THICKNESS),
                width=q(rb.get("width") or "75 mm"),
                before=q(rb.get("before") or "200 mm"), beyond=q(rb.get("beyond") or "200 mm"),
                grade=rb.get("grade") or "ASTM A572 Gr. 50",
                weld=q(rb.get("weld") or "8 mm", Kind.THICKNESS))
            if min(reinforcement.thickness, reinforcement.width, reinforcement.before,
                   reinforcement.beyond, reinforcement.weld) <= 0:
                raise ValueError("las dimensiones de las placas de refuerzo deben ser "
                                 "positivas")
            if section.round and reinforcement.width >= section.height:
                raise ValueError("las barras de refuerzo deben ser más angostas que el tubo "
                                 "redondo")
        forces = {str(k): q(v, Kind.FORCE) for k, v in (item.get("forces") or {}).items()}
        out.append(Brace(
            face=face, angle=angle, section=section, gusset=gusset, tip=q(item["tip"]),
            grade=grade, weld=q(item.get("weld", "8 mm"), Kind.THICKNESS),
            weld_length=q(item.get("weld_length", "250 mm")),
            slot_gap=q(item.get("slot_gap", "3 mm")), bolts=bolts, eb=q(item.get("eb", "0 mm")),
            electrode=item.get("electrode", "E70XX"), forces=forces,
            name=str(item.get("name", "")).strip(), length=q(item.get("length") or 0.0),
            k=float(item.get("k", 1.0)), reinforcement=reinforcement, w_end=w_end))
    return tuple(out)


def law_from_dict(m: dict[str, Any], stress) -> MaterialLaw:
    """Constitutive law of one entry of the ``materials`` block; ``stress`` parses a value."""
    law = m.get("law", "bilineal")
    if law not in LAWS:
        raise ValueError(f"ley constitutiva desconocida: {law}")
    return MaterialLaw(
        law=law, nu=float(m.get("nu", 0.3)),
        hardening=stress(m["hardening"]) if m.get("hardening") not in (None, "") else None,
        eps_sh=float(m.get("eps_sh", 0.015)), eps_u=float(m.get("eps_u", 0.15)),
        table=tuple((stress(sv), float(ev)) for sv, ev in m.get("table", ())))


def cross_shape(project: Project, label: str) -> CrossShape:
    """W-shape by label: a custom section of the project or the AISC catalog."""
    from openconex.core.shapes import aisc_shapes
    from openconex.io.project import WSectionInput

    for section in project.sections:
        if isinstance(section, WSectionInput) and section.label() == label:
            return CrossShape(label, *(project.quantity(v, Kind.LENGTH) for v in
                                       (section.d, section.bf, section.tf, section.tw)))
    shape = aisc_shapes().get(label)
    if shape.type not in ("W", "M", "S", "HP"):
        raise ValueError("el perfil cruzado de una columna cruciforme debe ser un perfil I")
    p = shape.properties
    return CrossShape(label, p["d"], p["bf"], p["tf"], p["tw"])


def load_extended(path: str | Path, connection: str | None = None) -> tuple[Project, Extras]:
    """A base plate of the file: the one called ``connection``, or the first one."""
    from openfemconex import base_plates

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("format_version", FORMAT_VERSION) > FORMAT_VERSION:
        raise ValueError("el proyecto es de una versión más nueva de OpenConex")
    index = -1
    if connection:
        index = base_plates.find(data, connection)
    elif base_plates.TYPE not in data and (found := base_plates.indexes(data)):
        index = found[0]
    if index >= 0:
        data = base_plates.tree(data, index)
    base, ext = split_data(data)
    project = Project.model_validate(base)
    return project, parse_extras(project, ext)
