# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Chevron braces with a gusset at a beam, saved in a project file.

An entry of ``openfemconex.connections`` with ``type`` ``chevron`` holds a beam and the
gussets on its flanges, each with a brace to the right and another to the left:

* ``configuration``: ``inverted_v`` (gusset under the beam), ``v`` (over it) or ``x``
  (both: a two-storey X);
* ``beam`` (a W shape), ``beam_grade``, ``plate_grade`` (gussets, angles, stiffeners) and
  ``electrode``;
* ``method``: how the moment of the braces goes into the beam, ``uniform`` or
  ``concentrated`` stress;
* ``member``: the beam as a member, simply supported: ``span`` (empty: it is not checked),
  ``position`` of the work point from the left support (empty: midspan), ``Lb``, ``Cb``,
  ``Ly`` and ``Lz`` (empty: ``Lb`` is the span, ``Ly`` is ``Lb`` and ``Lz`` is ``Ly``);
* ``lower_right``, ``lower_left``, ``upper_right`` and ``upper_left``: the braces, with the
  keys of those of :mod:`openfemconex.bracing_project`; a left one with ``same`` set is a
  mirror of the right one;
* ``lower_gusset`` and ``upper_gusset``: ``thickness``, ``right_edge`` and ``left_edge``
  (from the work point to each end of the edge at the beam; the left one empty: the same),
  ``edge`` and ``side`` beyond the joint of each brace, ``k`` of the Whitmore strip,
  ``to_beam`` (``weld``, with ``beam_weld``, or ``angles``, with ``beam_rows`` bolts,
  ``beam_start`` from the left end of the gusset, empty: centred, and ``beam_gap``),
  ``zone`` (length z of the concentrated stress method, empty: chosen by the program) and
  ``work_point`` (from the flange into the beam, empty: the axis of the beam);
* ``bolts`` and ``beam_angles``: bolts and angles of the gussets on the beam flange;
* ``stiffeners``: pairs on the beam web at the ends of the gussets, with the concentrated
  stress method: ``use``, ``thickness``, ``width``, ``inset`` (end of the gusset to the
  stiffener), ``weld``, ``clip`` and ``full_depth``;
* ``seismic``: AISC 341-22 (:mod:`openfemconex.chevron_seismic`).

The load cases give the forces of the braces, tension positive (``Plr`` lower right,
``Pll`` lower left, ``Pur`` upper right, ``Pul`` upper left), and those of the beam at the
work point from its own loads: shear ``V``, moment ``M`` (tension at the bottom positive)
and axial force ``N`` on the left of the joint (tension positive; empty in every case: the
beam takes half of the horizontal force of the braces to each side). The checks are those of
OpenConex (:mod:`openconex.connections.bracing.chevron`).
"""

from __future__ import annotations

import copy
import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from openconex.connections.bracing.brace import Brace, Gusset
from openconex.connections.bracing.chevron import (
    ChevronForces,
    ChevronGusset,
    ChevronJoint,
    EndStiffeners,
    beam_forces,
    check_chevron,
    chevron_detailing,
    edge_forces,
    middle_forces,
)
from openconex.connections.bracing.chevron_seismic import ChevronFrame
from openconex.connections.bracing.corner import GussetAngles
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.units import Kind, UnitSystem

from openfemconex import chevron_seismic as cs
from openfemconex.bracing_project import (
    _BRACE,
    METHODS,
    TO_BEAM,
    _fexx,
    _int,
    _link,
    _link_text,
    _number,
    _positive,
    brace_text,
    plate_grade,
    read_brace,
)
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.end_plate_project import _Reader, _shape, _text
from openfemconex.i18n import tr
from openfemconex.verdict import CheckSet, passes, summary_row

__all__ = ["BRACE", "BRACES", "CASE_KEYS", "CONFIGURATIONS", "KINDS", "METHODS", "TYPE",
           "ChevronResults", "Combination", "ComboResult", "build", "case_values",
           "combinations", "kind_of", "new_connection", "report_blocks", "report_docx",
           "report_html", "run", "summary"]

TYPE = "chevron"
ROLES = ("lower", "upper")
SIDES = ("right", "left")
BRACES = tuple(f"{role}_{side}" for role in ROLES for side in SIDES)
"""Blocks of the braces."""
CONFIGURATIONS = {"inverted_v": "V invertida: arriostres bajo la viga",
                  "v": "V: arriostres sobre la viga",
                  "x": "X de dos pisos: arriostres sobre y bajo la viga"}
KINDS = {"chevron_inverted": "inverted_v", "chevron_v": "v", "chevron_x": "x"}
"""Keys of the Agregar conexión dialog (and of their icons) and configuration."""
STRESS_METHODS = {"uniform": "Esfuerzo uniforme (Manual, Parte 13)",
                  "concentrated": "Esfuerzo concentrado (Sabelli y Saxey, 2021)"}
FORCE_KEYS = dict(zip(("Plr", "Pll", "Pur", "Pul"), BRACES, strict=True))
"""Load column of each brace."""
CASE_KEYS = (*FORCE_KEYS, "V", "M", "N")

BRACE = {**{k: v for k, v in _BRACE.items() if k != "use"}, "angle": 45.0, "tip": "20 in"}
"""Data of a new brace."""
_GUSSET = {"thickness": "5/8 in", "right_edge": "20 in", "left_edge": "", "edge": "1 1/4 in",
           "side": "1 1/4 in", "k": 0.65, "to_beam": "weld", "beam_weld": "5/16 in",
           "beam_rows": 8, "beam_start": "", "beam_gap": "1/2 in", "zone": "",
           "work_point": ""}
_LEFT = {**BRACE, "same": True}

BASE: dict[str, Any] = {
    "type": TYPE, "name": "Arriostres en chevrón", "configuration": "inverted_v",
    "beam": "W21X73", "beam_grade": "ASTM A992", "plate_grade": "ASTM A572 Gr. 50",
    "electrode": "E70XX", "method": "uniform",
    "member": {"span": "7.5 m", "position": "", "Lb": "3.75 m", "Cb": 1.0, "Ly": "", "Lz": ""},
    "lower_right": dict(BRACE), "lower_left": dict(_LEFT), "lower_gusset": dict(_GUSSET),
    "upper_right": dict(BRACE), "upper_left": dict(_LEFT), "upper_gusset": dict(_GUSSET),
    "bolts": {"bolt_diameter": "7/8 in", "bolt_grade": "ASTM F3125 Gr. A325",
              "bolt_threads": "X", "hole": "STD", "spacing": "3 in", "lev": "1 1/2 in"},
    "beam_angles": {"thickness": "5/8 in", "a": "2 1/2 in", "leh": "1 1/2 in", "gage": "5 in",
                    "outstanding_leg": "4 in"},
    "stiffeners": {"use": False, "thickness": "1/2 in", "width": "3 1/2 in", "inset": "3 in",
                   "weld": "5/16 in", "clip": "3/4 in", "full_depth": True},
    "cases": [],
    "combinations": {"methods": ["LRFD"]},
    "curves": True, "seismic": dict(cs.SEISMIC),
}
_LOWER = {"D": ("-40 kN", "-40 kN"), "L": ("-30 kN", "-30 kN"), "W": ("300 kN", "-300 kN")}
_UPPER = {"D": ("30 kN", "30 kN"), "L": ("20 kN", "20 kN"), "W": ("-250 kN", "250 kN")}
_BEAM = {"D": {"V": "15 kN", "M": "60 kN·m"}, "L": {"V": "10 kN", "M": "50 kN·m"}, "W": {}}


def _cases(*roles: str) -> list[dict[str, str]]:
    out = []
    for name in ("D", "L", "W"):
        case = {"name": name, "type": name}
        if "lower" in roles:
            case.update(zip(("Plr", "Pll"), _LOWER[name], strict=True))
        if "upper" in roles:
            case.update(zip(("Pur", "Pul"), _UPPER[name], strict=True))
        out.append({**case, **_BEAM[name]})
    return out


def roles(data: Mapping[str, Any]) -> tuple[str, ...]:
    """Gussets of the entry."""
    return {"v": ("upper",), "x": ROLES}.get(str(data.get("configuration") or ""), ("lower",))


def new_connection(name: str = "", kind: str = "chevron_inverted") -> dict[str, Any]:
    data = copy.deepcopy(BASE)
    data["configuration"] = KINDS.get(kind, "inverted_v")
    data["cases"] = _cases(*roles(data))
    if name:
        data["name"] = name
    return data


def kind_of(data: Mapping[str, Any]) -> str:
    """Key of the Agregar conexión dialog (and of its icon) of an entry."""
    return next((k for k, c in KINDS.items() if c == data.get("configuration")),
                "chevron_inverted")


def brace_block(data: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    """The block with the data of a brace: a left one may repeat the right one."""
    block = data.get(key) or {}
    if key.endswith("_left") and block.get("same"):
        return data.get(key.replace("_left", "_right")) or {}
    return block


def concentrated(data: Mapping[str, Any]) -> bool:
    return data.get("method") == "concentrated"


def stiffened(data: Mapping[str, Any]) -> bool:
    return concentrated(data) and bool((data.get("stiffeners") or {}).get("use"))


def bolted(data: Mapping[str, Any]) -> bool:
    """Whether a gusset is bolted to the beam."""
    return any((data.get(f"{role}_gusset") or {}).get("to_beam") == "angles"
               for role in roles(data))


def has_span(data: Mapping[str, Any]) -> bool:
    return bool(_text((data.get("member") or {}).get("span")))


def curve_runs(data: Mapping[str, Any], joint: ChevronJoint) -> list[str]:
    """Runs of the curves that "Resolver" adds (:func:`openfemconex.ch_curves.run_keys`)."""
    from openfemconex.ch_curves import run_keys

    return run_keys(joint) if data.get("curves", True) else []


def used_keys(data: Mapping[str, Any]) -> tuple[str, ...]:
    """The load columns that apply to the entry."""
    out = [k for k, brace in FORCE_KEYS.items() if brace.split("_")[0] in roles(data)]
    return (*out, "V", *(("M", "N") if has_span(data) else ()))


# -- model ------------------------------------------------------------------------------
BRACE_NAMES = {"lower_right": "arriostre inferior derecho",
               "lower_left": "arriostre inferior izquierdo",
               "upper_right": "arriostre superior derecho",
               "upper_left": "arriostre superior izquierdo"}
GUSSET_NAMES = {"lower": "la cartela inferior", "upper": "la cartela superior"}


def _angles(data: Mapping[str, Any], g: Mapping[str, Any], length: float, who: str,
            r: _Reader) -> GussetAngles:
    rows = _int(g, "beam_rows", f"los pernos de {who} a la viga", 2)
    link = _link(data, "beam_angles", "angles", rows, r, "los ángulos de la cartela a la viga")
    start = (length - link.element.length) / 2  # type: ignore[union-attr]
    return GussetAngles(link, r.q(g.get("beam_start"), Kind.LENGTH, start),
                        _positive(r.need(g, "beam_gap", "la holgura de la cartela a la viga"),
                                  "la holgura de la cartela a la viga"))


def _stiffeners(data: Mapping[str, Any], r: _Reader) -> EndStiffeners | None:
    if not stiffened(data):
        return None
    s = data["stiffeners"]
    T, L = Kind.THICKNESS, Kind.LENGTH
    t, b, inset, weld = (
        _positive(r.need(s, key, f"{label} de los atiezadores", kind),
                  f"{label} de los atiezadores")
        for key, label, kind in (("thickness", "el espesor", T), ("width", "el ancho", L),
                                 ("inset", "la distancia al extremo de la cartela", L),
                                 ("weld", "el filete", T)))
    clip = r.q(s.get("clip"), L, 20.0)
    if clip >= b:
        raise ValueError("el recorte de los atiezadores debe ser menor que su ancho")
    return EndStiffeners(t, b, inset, weld, plate_grade(data), clip,
                         bool(s.get("full_depth", True)), data.get("electrode") or "E70XX")


def _gusset(data: Mapping[str, Any], role: str, r: _Reader) -> ChevronGusset:
    g, who = data.get(f"{role}_gusset") or {}, GUSSET_NAMES[role]
    L = Kind.LENGTH
    right = _positive(r.need(g, "right_edge", f"el largo a la derecha de {who}"),
                      f"el largo a la derecha de {who}")
    left = _positive(r.q(g.get("left_edge"), L, right), f"el largo a la izquierda de {who}")
    t = f"el espesor de {who}"
    plate = Gusset(_positive(r.need(g, "thickness", t, Kind.THICKNESS), t), right, right,
                   plate_grade(data), edge=r.q(g.get("edge"), L, 32.0),
                   side=r.q(g.get("side"), L, 32.0),
                   k=_positive(_number(g, "k", 0.65, "el factor K de la cartela"),
                               "el factor K de la cartela"))
    braces: list[Brace] = [read_brace(data, brace_block(data, key), plate, key.replace("_", "."),
                                      BRACE_NAMES[key], r)
                           for key in (f"{role}_right", f"{role}_left")]
    to_beam = str(g.get("to_beam") or "weld")
    if to_beam not in TO_BEAM:
        raise ValueError(f"unión de la cartela a la viga desconocida: {to_beam}")
    weld, angles = 0.0, None
    if to_beam == "angles":
        angles = _angles(data, g, left + right, who, r)
    else:
        weld = _positive(r.need(g, "beam_weld", f"el filete de {who} a la viga", Kind.THICKNESS),
                         f"el filete de {who} a la viga")
    stiffeners = _stiffeners(data, r)
    zone = _text(g.get("zone")) if concentrated(data) and stiffeners is None else ""
    work = _text(g.get("work_point"))
    return ChevronGusset(
        *braces, right, left, weld, angles, stiffeners,
        zone=r.need(g, "zone", "el largo z de las zonas de los extremos") if zone else None,
        work_point=r.need(g, "work_point", "la distancia del punto de trabajo") if work else None)


def build(data: Mapping[str, Any], units: UnitSystem) -> ChevronJoint:
    """The OpenConex model of a project entry."""
    r = _Reader(units)
    config = str(data.get("configuration") or "inverted_v")
    if config not in CONFIGURATIONS:
        raise ValueError(f"configuración desconocida: {config}")
    method = str(data.get("method") or "uniform")
    if method not in STRESS_METHODS:
        raise ValueError(f"método de reparto desconocido: {method}")
    _fexx(data)
    beam = _shape(_text(data.get("beam")).upper(), data.get("beam_grade") or "ASTM A992",
                  "viga")[1]
    m = data.get("member") or {}
    lengths: dict[str, float | None] = dict.fromkeys(("span", "position", "Lb", "Ly", "Lz"))
    if has_span(data):
        for key, label in (("span", "la luz de la viga"),
                           ("position", "la distancia del apoyo al punto de trabajo"),
                           ("Lb", "L_b"), ("Ly", "L_y"), ("Lz", "L_z")):
            if _text(m.get(key)):
                lengths[key] = _positive(r.need(m, key, label), label)
    Cb = _number(m, "Cb", 1.0, "C_b")
    if Cb < 1.0:
        raise ValueError("C_b debe ser al menos 1.0")
    gussets = {role: _gusset(data, role, r) for role in roles(data)}
    try:
        joint = ChevronJoint(beam, gussets.get("upper"), gussets.get("lower"), method, Cb=Cb,
                             **lengths)
        # the outline and the forces need a valid geometry
        joint_check = ChevronForces(1.0, -1.0, 1.0, -1.0)
        for role, e in edge_forces(joint, joint_check).items():
            middle_forces(joint, role, joint_check.of(role), e)
    except ZeroDivisionError as exc:
        raise ValueError("la geometría de la cartela no permite repartir la fuerza de los "
                         "arriostres") from exc
    except ValueError as exc:
        raise ValueError(_spanish(str(exc))) from exc
    return joint


_SPANISH = (
    ("outside its span", "el punto de trabajo queda fuera de la luz de la viga"),
    ("concentrated stress method needs", "el método de esfuerzo concentrado necesita la cartela "
                                         "soldada a la viga"),
    ("within the end quarters", "los atiezadores deben quedar en el cuarto de cada extremo de la "
                                "cartela: reduzca su distancia al extremo o alargue la cartela"),
    ("less than half", "z debe ser menor que la mitad del largo de la cartela"),
    ("has no R_y", "AISC 341-22 (Tabla A3.2) no da R_y ni R_t para uno de los aceros: use otro "
                   "acero en los arriostres, la viga o las cartelas"),
    ("noncompact web", "el alma de la viga no es compacta: use otro perfil (el cálculo de la viga "
                       "a flexión es el de §F2 y §F3)"),
)


def _spanish(message: str) -> str:
    return next((text for key, text in _SPANISH if key in message), message)


# -- combinations and checks -------------------------------------------------------------
def _kind(key: str) -> Kind:
    return Kind.MOMENT if key == "M" else Kind.FORCE


@dataclass
class Combination:
    name: str
    method: Method = Method.LRFD
    values: dict[str, float] = field(default_factory=dict)
    """Factored forces by ``CASE_KEYS``."""
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""
    axial: bool = False
    """The load cases give the axial force of the beam."""
    seismic: cs.Capacity | None = None
    """Capacity design (AISC 341-22): what it comes from."""

    @property
    def capacity(self) -> bool:
        """The brace forces are those of capacity design."""
        return self.seismic is not None

    def beam_forces(self) -> ChevronForces:
        """Forces for the beam as a member."""
        return self.seismic.beam if self.seismic is not None else self.forces()

    def fem_forces(self) -> ChevronForces:
        """Forces of the CalculiX model. With the brace in compression buckled, the tension
        does not pass what the beam of Exception (d) of F2.3 can hold."""
        if self.seismic is not None and self.seismic.post:
            return self.seismic.beam
        return self.forces()

    def forces(self) -> ChevronForces:
        v = {k: self.values.get(k, 0.0) for k in CASE_KEYS}
        return ChevronForces(**{brace: v[k] for k, brace in FORCE_KEYS.items()},
                             beam_shear=v["V"], beam_moment=v["M"],
                             beam_axial=v["N"] if self.axial else None)

    def any_load(self) -> bool:
        return any(self.values.values())


@dataclass
class ComboResult(CheckSet):
    """One combination: the verdict rule of :mod:`openfemconex.verdict`."""

    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results of this combination (``ar_fem.ARFemSide``), when solved."""


@dataclass
class ChevronResults:
    combos: list[ComboResult]
    detailing: list[CheckResult] = field(default_factory=list)
    """Bolt spacing and edges, fillet sizes, stiffeners and clearances."""
    curves: list = field(default_factory=list)
    """Curves of the braces (``ar_curves.ARCurve``), once solved."""
    seismic: list[CheckResult] = field(default_factory=list)
    """AISC 341-22 requirements that do not depend on the loads."""

    @property
    def ok(self) -> bool:
        return all(r.ok for r in self.combos) and passes(self.detailing) \
            and passes(self.seismic)

    def all_checks(self) -> list[CheckResult]:
        return [c for r in self.combos for c in r.all_checks] + self.detailing + self.seismic


def case_values(data: Mapping[str, Any], units: UnitSystem) -> dict[str, dict[str, float]]:
    """Forces of each load case, in N and N·mm (0 in the columns that do not apply)."""
    r = _Reader(units)
    keys = used_keys(data)
    return {_text(c.get("name")): {k: r.q(c.get(k), _kind(k), 0.0) if k in keys else 0.0
                                   for k in CASE_KEYS}
            for c in data.get("cases") or []}


def axial_given(data: Mapping[str, Any]) -> bool:
    return "N" in used_keys(data) and any(_text(c.get("N")) for c in data.get("cases") or [])


def combinations(data: Mapping[str, Any], units: UnitSystem,
                 joint: ChevronJoint | None = None) -> list[Combination]:
    """Factored forces of every combination of the load cases. With seismic design, the ones
    with the overstrength seismic load are replaced by those of capacity design."""
    from openfemconex.load_cases import factored, load_combinations

    values, axial = case_values(data, units), axial_given(data)
    frame = cs.frame_of(data, units)
    combos = load_combinations(data.get("cases") or [], data.get("combinations"), METHODS)
    strong: list[str] = []
    if frame is not None:
        joint = joint or build(data, units)
        cs.validate(joint)
        seismic = [c for c in combos if c.seismic]
        strong = [c.name for c in seismic if c.overstrength]
        if not strong and frame.system == "SCBF":
            strong = [c.name for c in seismic]
        if not strong:
            raise ValueError("el diseño sísmico necesita combinaciones con sismo: agregue un "
                             "caso de tipo E y, en OCBF, las combinaciones con "
                             "sobrerresistencia (Ω0)")
    quakes = {_text(c.get("name")) for c in data.get("cases") or [] if c.get("type") == "E"}
    out = []
    for combo in combos:
        f = factored(combo, values)
        c = Combination(combo.name, combo.method, {k: f.get(k, 0.0) for k in CASE_KEYS},
                        dict(combo.factors), combo.source, axial)
        if combo.name in strong and frame is not None and joint is not None:
            quake = ChevronForces(**{b: sum(q * values[n][k] for n, q in combo.factors.items()
                                            if n in quakes) for k, b in FORCE_KEYS.items()})
            out += _capacity(joint, frame, c, quake)
        else:
            out.append(c)
    return out


def _capacity(joint: ChevronJoint, frame: ChevronFrame, c: Combination,
              quake: ChevronForces) -> list[Combination]:
    """The capacity-design combinations that replace ``c``."""
    out = []
    for name, clause, f, seismic in cs.capacity_cases(joint, frame, c.name, c.forces(), quake,
                                                      c.method):
        values = {**c.values, **{k: getattr(f, b) for k, b in FORCE_KEYS.items()}}
        if c.axial:
            values["N"] = f.beam_axial or 0.0
        out.append(replace(c, name=name, values=values, seismic=seismic,
                           source=f"{c.source}; {clause}" if c.source else clause))
    return out


def check(joint: ChevronJoint, c: Combination,
          frame: ChevronFrame | None = None) -> list[CheckResult]:
    """Limit states of one combination, without the checks of :func:`layout`."""
    try:
        if c.seismic is not None and frame is not None:
            found = cs.check(joint, frame, c.seismic, c.method, c.name)
        else:
            found = check_chevron(joint, c.forces(), c.method, c.name)
    except ValueError as exc:
        raise ValueError(_spanish(str(exc))) from exc
    return [r for r in found if r.combo]


def layout(joint: ChevronJoint) -> list[CheckResult]:
    """Checks that do not depend on the loads: those of the engine and the ones of each
    brace end, which come without a combination."""
    fixed = [r for r in check_chevron(joint, ChevronForces(), combo=DETAIL_COMBO) if not r.combo]
    return [x.model_copy(update={"combo": DETAIL_COMBO})
            for x in fixed + chevron_detailing(joint)]


def run(data: Mapping[str, Any], units: UnitSystem) -> ChevronResults:
    """Analytic checks of every combination and the layout once."""
    joint, frame = build(data, units), cs.frame_of(data, units)
    combos = combinations(data, units, joint)
    return ChevronResults([ComboResult(c, check(joint, c, frame)) for c in combos],
                          layout(joint), seismic=requirements(joint, frame, combos))


def requirements(joint: ChevronJoint, frame: ChevronFrame | None,
                 combos: list[Combination]) -> list[CheckResult]:
    """AISC 341-22 requirements that do not depend on the loads."""
    try:
        return cs.requirements(joint, frame, {c.method for c in combos if c.capacity})
    except ValueError as exc:
        raise ValueError(_spanish(str(exc))) from exc


def _section(b: Mapping[str, Any]) -> str:
    return ("2" if b.get("kind") == "double_angle" else "") + (_text(b.get("section")) or "?")


def summary(data: Mapping[str, Any]) -> str:
    """One line for the project tree."""
    sections = list(dict.fromkeys(_section(brace_block(data, f"{role}_{side}"))
                                  for role in roles(data) for side in SIDES))
    text = {"v": "{braces} en V sobre {beam}", "x": "{braces} en X de dos pisos en {beam}"}.get(
        str(data.get("configuration")), "{braces} en V invertida bajo {beam}")
    return tr(text, braces=" + ".join(sections), beam=_text(data.get("beam")) or "?")


# -- report ----------------------------------------------------------------------------
BRACE_TITLES = {"lower_right": "Arriostre inferior derecho",
                "lower_left": "Arriostre inferior izquierdo",
                "upper_right": "Arriostre superior derecho",
                "upper_left": "Arriostre superior izquierdo"}
GUSSET_TITLES = {"lower": "Cartela inferior", "upper": "Cartela superior"}


def _data_rows(data: Mapping[str, Any], joint: ChevronJoint, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    L = Kind.LENGTH
    rows = [["Configuración", tr(CONFIGURATIONS[str(data.get("configuration") or "inverted_v")])],
            ["Viga", f"{joint.beam.name}, {joint.beam.grade}"]]
    if joint.span is None:
        rows.append(["Viga como miembro", "sin la luz de la viga: solo se verifica su cortante "
                                          "dentro de la cartela"])
    else:
        Lb = joint.span if joint.Lb is None else joint.Lb
        Ly = Lb if joint.Ly is None else joint.Ly
        rows.append(["Viga como miembro", tr(
            "luz {span}, arriostres a {at} del apoyo izquierdo; L_b = {Lb}, C_b = {Cb}, "
            "L_y = {Ly}, L_z = {Lz}", span=fmt(joint.span, L, units), at=fmt(joint.at, L, units),
            Lb=fmt(Lb, L, units), Cb=f"{joint.Cb:g}", Ly=fmt(Ly, L, units),
            Lz=fmt(Ly if joint.Lz is None else joint.Lz, L, units))])
    rows.append(["Reparto del momento en la viga", tr(STRESS_METHODS[joint.method])])
    for role, g in sorted(joint.gussets()):
        block = data[f"{role}_gusset"]
        for side, brace in zip(SIDES, (g.right, g.left), strict=True):
            key = f"{role}_{side}"
            same = side == "left" and (data.get(key) or {}).get("same")
            rows.append([BRACE_TITLES[key], "igual al derecho" if same else
                         brace_text(brace_block(data, key), brace, block)])
        text = tr("{t}, {grade}; {right} a la derecha y {left} a la izquierda del punto de "
                  "trabajo", t=block.get("thickness"), grade=g.right.gusset.grade,
                  right=block.get("right_edge"), left=block.get("left_edge")
                  or block.get("right_edge"))
        if g.angles is None:
            text += tr("; filetes de {w} a la viga", w=block.get("beam_weld"))
        else:
            text += tr("; {n} pernos a los ángulos de la viga, que empiezan a {start} de su "
                       "extremo izquierdo; holgura de {gap} al ala",
                       n=g.angles.connection.element.rows,  # type: ignore[union-attr]
                       start=fmt(g.angles.start, L, units), gap=block.get("beam_gap"))
        if g.work_point is not None:
            text += tr("; punto de trabajo a {e} del ala de la viga", e=block.get("work_point"))
        rows.append([GUSSET_TITLES[role], text])
    if bolted(data):
        rows.append(["Cartelas a la viga", _link_text(data, "beam_angles", "angles", False)])
    if stiffened(data):
        s = data["stiffeners"]
        rows.append(["Atiezadores de la viga", tr(
            "de todo el peralte, a los dos lados del alma: {t} × {b}, a {inset} de cada extremo "
            "de la cartela, con filetes de {w} al alma" if s.get("full_depth", True) else
            "de medio peralte, a los dos lados del alma: {t} × {b}, a {inset} de cada extremo de "
            "la cartela, con filetes de {w} al alma", t=s.get("thickness"), b=s.get("width"),
            inset=s.get("inset"), w=s.get("weld"))])
    return rows


CASE_LABELS = {"Plr": "P inf. der.", "Pll": "P inf. izq.", "Pur": "P sup. der.",
               "Pul": "P sup. izq.", "V": "V viga", "M": "M viga", "N": "N viga"}
"""Heads of the load columns."""


def _loads_blocks(data: Mapping[str, Any], results: ChevronResults, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    keys = [k for k in used_keys(data) if k != "N" or axial_given(data)]
    heads = [CASE_LABELS[k] for k in keys]
    values = case_values(data, units)
    rows = [[name, str(c.get("type", "")), *[fmt(values[name][k], _kind(k), units)
                                             for k in keys]]
            for c in data.get("cases") or [] for name in [_text(c.get("name"))]]
    combos = [[r.combo.name, r.combo.method.value,
               combination_text(r.combo.factors) if r.combo.factors else "—",
               *[fmt(r.combo.values.get(k, 0.0), _kind(k), units) for k in keys]]
              for r in results.combos]
    out: list = [
        ("h2", "Cargas"),
        ("p", "P es la fuerza de cada arriostre (tracción positiva). V, M y N son las fuerzas de "
              "la viga en el punto de trabajo por sus propias cargas, sin los arriostres: el "
              "programa suma las que dejan los arriostres. M es positivo con tracción abajo y N "
              "es la fuerza axial a la izquierda de la unión (tracción positiva).", "")]
    if has_span(data) and not axial_given(data):
        out.append(("p", "Sin N en los casos de carga, la viga reparte por mitades, a cada lado, "
                         "la fuerza horizontal de los arriostres.", "note"))
    return [*out, ("table", ["Caso", "Tipo", *heads], rows, set()),
            ("table", ["Combinación", "Método", "Factores", *heads], combos, set())]


def force_tables(joint: ChevronJoint, c: Combination, units: UnitSystem) -> list:
    """The forces of the braces on the gussets and on the beam, as report blocks."""
    from openconex.report.builder import fmt as number

    f = c.forces()
    edges = edge_forces(joint, f, c.method)
    F, M, L = Kind.FORCE, Kind.MOMENT, Kind.LENGTH

    def fmt(value: float, kind: Kind, units: UnitSystem) -> str:
        return number(0.0 if abs(value) < 1e-3 else value, kind, units)  # rounding residue

    edge_rows, middle_rows = [], []
    for role, e in sorted(edges.items()):
        m = middle_forces(joint, role, f.of(role), e)
        right, left = e.halves() if e.z is None else (e.pull, -e.pull)
        edge_rows.append([GUSSET_TITLES[role], fmt(e.V, F, units), fmt(e.N, F, units),
                          fmt(e.M, M, units), fmt(e.L, L, units),
                          "—" if e.z is None else fmt(e.z, L, units), fmt(left, F, units),
                          fmt(right, F, units)])
        middle_rows.append([GUSSET_TITLES[role], fmt(m.V, F, units), fmt(m.N, F, units),
                            fmt(m.M, M, units), fmt(m.h, L, units)])
    b = beam_forces(joint, f, edges)
    if c.beam_forces() != f:  # as a member the beam has other forces than its shear
        fb = c.beam_forces()
        member = beam_forces(joint, fb, edge_forces(joint, fb, c.method))
        b = replace(member, V=b.V)
    beam_rows = [["Cortante de los arriostres", fmt(b.V, F, units)],
                 ["Cortante total", fmt(b.V + abs(f.beam_shear), F, units)]]
    if joint.span is not None:
        beam_rows += [
            ["Momento de los arriostres: tracción abajo", fmt(b.M_max, M, units)],
            ["Momento de los arriostres: tracción arriba", fmt(b.M_min, M, units)],
            ["Momento total", fmt(max(abs(f.beam_moment + b.M_max),
                                      abs(f.beam_moment + b.M_min)), M, units)],
            ["Fuerza axial a la izquierda", fmt(b.N_left, F, units)],
            ["Fuerza axial a la derecha", fmt(b.N_right, F, units)]]
    numbers = set(range(1, 8))
    return [
        ("p", "Borde de la cartela en la viga. V: horizontal, positiva a la derecha; N: "
              "perpendicular a la viga, positiva si la cartela tira del ala; M: el momento que "
              "produce el efecto chevrón, positivo con tracción en la mitad derecha.", "note"),
        ("table", ["Borde en la viga", "V", "N", "M", "Largo", "z", "Mitad o zona izquierda",
                   "Mitad o zona derecha"], edge_rows, numbers),
        ("table", ["Sección vertical de la cartela", "V'", "N'", "M'", "Alto"], middle_rows,
         numbers),
        ("table", ["Fuerzas en la viga", "Máximo"], beam_rows, {1})]


EDGE_TITLES = {("lower", "V"): "Cartela inferior: V", ("lower", "N"): "Cartela inferior: N",
               ("lower", "M"): "Cartela inferior: M",
               ("lower", "left"): "Cartela inferior: fuerza normal en la mitad izquierda",
               ("lower", "right"): "Cartela inferior: fuerza normal en la mitad derecha",
               ("upper", "V"): "Cartela superior: V", ("upper", "N"): "Cartela superior: N",
               ("upper", "M"): "Cartela superior: M",
               ("upper", "left"): "Cartela superior: fuerza normal en la mitad izquierda",
               ("upper", "right"): "Cartela superior: fuerza normal en la mitad derecha"}


def _fem_blocks(joint: ChevronJoint, combo: Combination, side, units: UnitSystem,
                figures: Mapping[str, Any], figure_base: str) -> list:
    """Results, figures and checks of the CalculiX model of one combination."""
    from openconex.report.builder import fmt

    from openfemconex.ch_fem import interface_comparison
    from openfemconex.report import _checks_block

    r = side.results
    out: list = [("h3", "Modelo CalculiX")]
    if not r.converged:
        out.append(("p", tr("El análisis no convergió: llegó al {pct} % de la carga. Los "
                            "resultados son los del último incremento resuelto.",
                            pct=f"{100 * r.fraction:.0f}"), "ng"))
    if combo.fem_forces() != combo.forces():
        out.append(("p", "En el análisis (b), el modelo lleva la tracción limitada a la compresión "
                         "esperada (Excepción (d) de §F2.3): la viga no puede sostener más.",
                    "note"))
    rows = [[EDGE_TITLES[role, key], *(fmt(v, _kind(key), units) for v in values)]
            for role, key, *values in interface_comparison(joint, combo.fem_forces(), r,
                                                           combo.method)]
    out += [("table", ["Borde en la viga", "Analítico", "FEM"], rows, {1, 2}),
            ("p", "V, N y M salen del equilibrio y deben coincidir. La fuerza normal de cada mitad "
                  "depende del reparto: el analítico la supone según el método elegido y el FEM "
                  "la encuentra con la rigidez de la cartela y del alma de la viga. Su diferencia "
                  "entre las dos mitades es la que produce el efecto chevrón.", "note")]
    if any("angle" in b.section.kind.value for _, g in joint.gussets()
           for b in (g.right, g.left)):
        out.append(("p", "En los arriostres de ángulo, M incluye en el FEM la distancia entre la "
                         "línea de pernos y el eje del ángulo, que el cálculo analítico no "
                         "cuenta (§J1.7).", "note"))
    rows = []
    for who in r.sideways:
        title = tr(BRACE_TITLES[who.replace(".", "_")])
        rows += [[tr("{brace}: desplazamiento en su eje", brace=title),
                  fmt(r.axial[who], Kind.LENGTH, units)],
                 [tr("{brace}: desplazamiento fuera del plano", brace=title),
                  fmt(abs(r.sideways[who]), Kind.LENGTH, units)]]
    rows += [["Deformación plástica máxima", f"{100 * max(r.peeq.values(), default=0.0):.2f} %"],
             ["Incrementos y tiempo de CalculiX", f"{r.increments}, {r.seconds:.0f} s"]]
    if side.model.contacts:
        rows.insert(-1, ["Presión de contacto máxima", fmt(r.pressure, Kind.STRESS, units)])
    out.append(("table", ["Resultado", "FEM"], rows, {1}))
    vtu = side.vtu
    figs = [(c, f"{figure_base}{f}") for c, f in figures.get(
        vtu.name if vtu is not None else "", []) if f]
    if figs:
        out.append(("figs", "Resultados del modelo", figs, False))
    return [*out, ("h3", "Verificaciones con demandas del FEM"), _checks_block(side.checks, units)]


def report_blocks(data: Mapping[str, Any], results: ChevronResults, units: UnitSystem,
                  info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> list:
    """Calculation report of one chevron connection, as the blocks of
    ``openfemconex.report``: data, layout, loads, then for each combination the CalculiX
    results, the forces on the gussets and the beam and the checks with their traces, the
    curves of the braces and the common closing. ``fem_figures``: those of
    ``chevron_scene.render_figures`` and, under ``curves``, those of
    ``ar_curves.curve_figures``."""
    from openfemconex.chevron_advice import installation_notes, limitations, recommendations
    from openfemconex.report import _checks_block, _traces_block, check_title, closing_blocks

    joint = build(data, units)
    name = data.get("name") or "Arriostres en chevrón"
    fem_figures = fem_figures or {}
    solved = any(r.fem for r in results.combos) or bool(results.curves)
    live = [x for x in results.all_checks() if x.applicable]
    worst = max(live, key=lambda x: x.ratio, default=None)
    title = tr(CONFIGURATIONS[str(data.get("configuration") or "inverted_v")])
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", tr("{name}: arriostres en chevrón, {title}", name=name,
                                   title=title)),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", "AISC 360-22 (Capítulos D a H y J), Manual AISC 16.ª ed. (Partes "
                              "7, 9, 10 y 13) y Guía de Diseño 29 de AISC."
                    if not cs.system(data) else
                    "AISC 360-22 (Capítulos D a H y J), AISC 341-22 (Capítulo F), Manual AISC "
                    "16.ª ed. (Partes 7, 9, 10 y 13) y Guía de Diseño 29 de AISC."),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", "Modelo de elementos finitos con CalculiX y verificaciones analíticas."
         if solved else "Cálculo analítico.", "note"),
        ("verdict", results.ok, tr(". Rige: {check} ({combo}), ratio {ratio}.",
                                   check=check_title(worst), combo=tr(worst.combo),
                                   ratio=f"{worst.ratio:.2f}") if worst else "."),
        ("h2", "Datos"),
        ("table", ["Elemento", "Datos"], _data_rows(data, joint, units), set()),
    ]
    if picture:
        blocks.append(("figs", "Conexión", [("Vista 3D", f"{figure_base}conexion.png")],
                       False))
    if figures:
        blocks.append(("figs", "Esquemas",
                       [("Configuraciones", f"{figures}/ch_configuraciones.png"),
                        ("Fuerzas de la cartela", f"{figures}/ch_fuerzas.png"),
                        ("Efecto chevrón", f"{figures}/ch_efecto.png")], False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    blocks += [("h2", DETAIL_COMBO),
               ("p", "Tamaño y largo de los filetes (§J2.2b), separación y distancias a los "
                     "bordes de los pernos (§J3.3 a §J3.5), proporciones de los atiezadores y "
                     "espacio entre los arriostres, la viga y los ángulos. No dependen de las "
                     "cargas: un valor fuera de estos límites es un error de la disposición.", ""),
               _checks_block(results.detailing, units), _traces_block(results.detailing, units)]
    capacity = [r.combo for r in results.combos if r.combo.capacity]
    blocks += cs.report_blocks(data, joint, results.seismic, [c.name for c in capacity],
                               {c.method for c in capacity}, units, BRACE_TITLES)
    blocks += _loads_blocks(data, results, units)
    for r in results.combos:
        c = r.combo
        blocks.append(("h2", tr("Combinación {name} ({method})", name=c.name,
                                method=c.method.value)))
        if r.worst:
            blocks.append(("verdict", r.ok, tr(" · rige: {check} (ratio {ratio})",
                                               check=check_title(r.worst),
                                               ratio=f"{r.worst.ratio:.2f}")))
        for side in r.fem:
            blocks += _fem_blocks(joint, c, side, units, fem_figures, figure_base)
        if solved and not r.fem:
            blocks.append(("p", "Esta combinación no se resolvió con CalculiX: solo tiene "
                                "las verificaciones analíticas.", "note"))
        blocks += [("h3", "Fuerzas en la cartela y en la viga"), *force_tables(joint, c, units),
                   ("h3", "Verificaciones analíticas"), _checks_block(r.checks, units),
                   ("h3", "Traza de cálculo"), _traces_block(r.all_checks, units)]
    rows = [summary_row(DETAIL_COMBO, False, [], results.detailing),
            *(summary_row(r.combo.name, bool(r.fem), r.fem_checks, r.checks)
              for r in results.combos)]
    if results.seismic:
        rows.insert(1, summary_row(cs.SEISMIC_COMBO, False, [], results.seismic))
    if results.curves:
        from openfemconex.ch_curves import curve_blocks

        pngs = {k: f"{figure_base}{f}" for k, f in (fem_figures.get("curves") or {}).items()}
        blocks += curve_blocks(results.curves, units, pngs)
    return blocks + closing_blocks(
        results.ok, rows, recommendations(results.all_checks()),
        installation_notes(data, joint), "Requisitos de instalación", limitations(data, joint))


def report_html(data: Mapping[str, Any], results: ChevronResults, units: UnitSystem,
                info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: Mapping[str, Any], results: ChevronResults,
                units: UnitSystem, info: Mapping[str, Any], figures: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    return write_docx(report_blocks(data, results, units, info, figures, "", picture, fem_figures),
                      path, figure_dir)
