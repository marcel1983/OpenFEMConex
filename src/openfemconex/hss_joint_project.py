# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Welded HSS-to-HSS truss joints (T, Y, cross and K), saved in a project file.

An entry of ``openfemconex.connections`` with ``type`` ``hss_joint`` holds a continuous chord
and the branches welded directly to it, all of them in one plane:

* ``configuration``: ``ty`` (one branch), ``x`` (two, on opposite faces), ``k_gap`` (two on the
  same face, apart) or ``k_overlap`` (two on the same face, one welded on the other);
* ``chord``: ``section`` (HSS or PIPE label of the AISC catalogue), ``grade`` (empty: A500
  Gr. C of its shape), ``turned`` (the larger side across the truss) and ``end_distance``
  (from the branches to an open end; empty: continuous);
* ``branch_1`` and ``branch_2``: ``section``, ``grade``, ``turned``, ``angle`` with the chord
  (degrees), ``weld`` (``effective``: effective length of §K5; ``develop``: the throat
  develops the wall; ``cjp``), ``size`` of the fillet and ``throat`` (empty: 0.707 of the
  size). ``same`` in ``branch_2`` repeats everything but the angle. Branch 1 is the left one
  of a K and the upper one of a cross;
* ``lean`` (T, Y and cross): side towards which branch 1 leans;
* ``noding`` (K): ``by`` (``size`` or ``eccentricity``), ``gap`` between the toes, ``overlap``
  in percent, ``eccentricity`` (positive away from the branches), ``overlapping`` (``1`` or
  ``2``: the branch welded on the other) and ``included`` (the moments of the chord already
  hold the one of the eccentricity);
* ``electrode``;
* ``curves``: whether "Resolver" adds the force-indentation and moment-rotation curves.

The load cases give the axial force of each branch (``N1``, ``N2``), its moments (``Mi1``,
``Mo1``, ``Mi2``, ``Mo2``; T, Y and cross), the axial force, moment and shear of the chord to
the left of the joint (``N0``, ``M0``, ``V0``) and the force of a purlin or hanger on the
face without branches (``F0``). The right side of the chord comes from equilibrium. The
checks are those of OpenConex (:mod:`openconex.connections.truss.hss_joint`), and those of
the CalculiX model of T-, Y- and cross-connections (:mod:`.hj_fem`).
"""

from __future__ import annotations

import copy
import datetime as dt
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cache
from typing import Any

from openconex.connections.truss.hss_joint import (
    BranchForces,
    BranchWeld,
    ChordForces,
    HSSBranch,
    HSSJoint,
    JointForces,
    check_hss_joint,
    chord_side_forces,
    classify,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.model import HSSKind, HSSShape
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind, UnitSystem

from openfemconex.bracing_project import METHODS, _fexx, _number, _positive
from openfemconex.end_plate_project import _Reader, _text
from openfemconex.hss_splice_project import _tube
from openfemconex.i18n import tr
from openfemconex.verdict import CheckSet, passes, summary_row

__all__ = ["BRANCHES", "CASE_KEYS", "CONFIGURATIONS", "KINDS", "METHODS", "TYPE", "Combination",
           "ComboResult", "JointResults", "alternatives", "branch_block", "build", "case_values",
           "combinations", "geometry", "governing", "is_limit", "kind_of", "new_connection",
           "report_blocks", "report_docx", "report_html", "run", "summary", "used_keys",
           "warnings"]

TYPE = "hss_joint"
CONFIGURATIONS = {"ty": "T o Y: una diagonal", "x": "X: diagonales en caras opuestas",
                  "k_gap": "K o N con separación entre las diagonales",
                  "k_overlap": "K o N con diagonales traslapadas"}
KINDS = {"tube_joint_ty": "ty", "tube_joint_x": "x", "tube_joint_k_gap": "k_gap",
         "tube_joint_k_overlap": "k_overlap"}
"""Keys of the Agregar conexión dialog (and of their icons) and configuration."""
BRANCHES = ("branch_1", "branch_2")
WELDS = {"effective": "Filete con el largo efectivo de §K5",
         "develop": "Filete que desarrolla la pared de la diagonal",
         "cjp": "Penetración completa (CJP)"}
BRANCH_KEYS = ("N1", "Mi1", "Mo1", "N2", "Mi2", "Mo2")
CASE_KEYS = (*BRANCH_KEYS, "N0", "M0", "V0", "F0")
CASE_LABELS = {"N1": "N1", "Mi1": "M1 plano", "Mo1": "M1 fuera", "N2": "N2", "Mi2": "M2 plano",
               "Mo2": "M2 fuera", "N0": "N0 cordón", "M0": "M0 cordón", "V0": "V0 cordón",
               "F0": "F0 opuesta"}
"""Heads of the load columns."""
STEEP = 30.0
"""Smallest angle, in degrees, that a shop welds without a special procedure."""

_BRANCH = {"section": "HSS5X5X1/4", "grade": "", "turned": False, "angle": 45.0,
           "weld": "effective", "size": "5/16 in", "throat": ""}
BASE: dict[str, Any] = {
    "type": TYPE, "name": "Nudo de armadura HSS", "configuration": "k_gap",
    "chord": {"section": "HSS8X8X3/8", "grade": "", "turned": False, "end_distance": ""},
    "branch_1": dict(_BRANCH), "branch_2": {**_BRANCH, "same": True}, "lean": "right",
    "noding": {"by": "size", "gap": "2 in", "overlap": 50.0, "eccentricity": "0 in",
               "overlapping": "2", "included": False},
    "electrode": "E70XX", "curves": True,
    "cases": [], "combinations": {"methods": ["LRFD"]},
}
_CASES: dict[str, dict[str, dict[str, str]]] = {
    "ty": {"D": {"N1": "-60 kN", "N0": "-120 kN"}, "L": {"N1": "-50 kN", "N0": "-100 kN"}},
    "x": {"D": {"N1": "-60 kN", "N2": "-60 kN", "N0": "-100 kN"},
          "L": {"N1": "-50 kN", "N2": "-50 kN", "N0": "-80 kN"}},
    "k_gap": {"D": {"N1": "-90 kN", "N2": "90 kN", "N0": "-100 kN"},
              "L": {"N1": "-80 kN", "N2": "80 kN", "N0": "-90 kN"}},
}
_CASES["k_overlap"] = _CASES["k_gap"]


def new_connection(name: str = "", kind: str = "tube_joint_k_gap") -> dict[str, Any]:
    data = copy.deepcopy(BASE)
    data["configuration"] = config = KINDS.get(kind, "k_gap")
    if config == "ty":
        data["branch_1"]["angle"] = 60.0
    data["cases"] = [{"name": n, "type": n, **v} for n, v in _CASES[config].items()]
    if name:
        data["name"] = name
    return data


def configuration(data: Mapping[str, Any]) -> str:
    return str(data.get("configuration") or "k_gap")


def kind_of(data: Mapping[str, Any]) -> str:
    """Key of the Agregar conexión dialog (and of its icon) of an entry."""
    return next((k for k, c in KINDS.items() if c == configuration(data)), "tube_joint_k_gap")


def is_k(data: Mapping[str, Any]) -> bool:
    return configuration(data).startswith("k_")


def branches(data: Mapping[str, Any]) -> tuple[str, ...]:
    """Blocks of the branches of the entry."""
    return BRANCHES[:1] if configuration(data) == "ty" else BRANCHES


def branch_block(data: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    """The data of a branch: the second one may repeat the first one but for its angle."""
    block = data.get(key) or {}
    if key == "branch_2" and block.get("same"):
        return {**(data.get("branch_1") or {}), "angle": block.get("angle")}
    return block


@cache
def _round_label(label: str) -> bool:
    try:
        return aisc_shapes().get(label).properties.get("OD") is not None
    except Exception:  # being typed
        return False


def is_round(block: Mapping[str, Any]) -> bool:
    """Whether the section of ``block`` is a round tube of the catalogue."""
    return _round_label(_text(block.get("section")).upper().replace(" ", ""))


def moments_allowed(data: Mapping[str, Any]) -> bool:
    """§K4 has moments only in T-, Y- and cross-connections, and not for round branches on a
    rectangular chord."""
    return not is_k(data) and (is_round(data.get("chord") or {}) or not any(
        is_round(branch_block(data, key)) for key in branches(data)))


def has_fem(data: Mapping[str, Any]) -> bool:
    """Whether the entry has a CalculiX model: the K joints with overlap do not yet."""
    return configuration(data) != "k_overlap"


def curve_runs(data: Mapping[str, Any], units: UnitSystem) -> list[str]:
    """Curves that "Resolver" adds (:func:`openfemconex.hj_curves.run_keys`)."""
    from openfemconex.hj_curves import run_keys

    if not data.get("curves", True) or not has_fem(data):
        return []
    forces = [c.values.get("N1", 0.0) for c in combinations(data, units)]
    return run_keys(build(data, units), moments_allowed(data), forces)


def used_keys(data: Mapping[str, Any]) -> tuple[str, ...]:
    """The load columns that apply to the entry."""
    n = str(len(branches(data)))
    keys = [k for k in BRANCH_KEYS if k[-1] <= n and (k[0] == "N" or moments_allowed(data))]
    return (*keys, "N0", "M0", "V0", *(() if configuration(data) == "x" else ("F0",)))


# -- model ------------------------------------------------------------------------------
NAMES = {"chord": "el cordón", "branch_1": "la diagonal 1", "branch_2": "la diagonal 2"}


def _section(block: Mapping[str, Any], who: str) -> HSSShape:
    shape = _tube(block.get("section") or "", _text(block.get("grade")), tr(who))
    if block.get("turned") and shape.kind is not HSSKind.ROUND:
        # the catalogue gives the larger side first: d is the side in the plane of the truss
        shape = shape.model_copy(update={"d": shape.bf, "width": shape.d})
    return shape


def _branch(data: Mapping[str, Any], key: str, r: _Reader) -> HSSBranch:
    b, who = branch_block(data, key), NAMES[key]
    angle = _number(b, "angle", 45.0, f"el ángulo de {who}")
    if not 15.0 <= angle <= 90.0:
        raise ValueError(tr("el ángulo de {who} debe estar entre 15° y 90°", who=tr(who)))
    method = str(b.get("weld") or "effective")
    if method not in WELDS:
        raise ValueError(tr("método de soldadura desconocido: {method}", method=method))
    size, throat = 0.0, None
    if method != "cjp":
        if _text(b.get("throat")):
            label = f"la garganta de la soldadura de {who}"
            throat = _positive(r.need(b, "throat", label, Kind.THICKNESS), label)
        else:
            label = f"el filete de {who}"
            size = _positive(r.need(b, "size", label, Kind.THICKNESS), label)
    return HSSBranch(_section(b, who), angle,
                     BranchWeld(size, throat, method, _fexx(data)))  # type: ignore[arg-type]


def _gap(data: Mapping[str, Any], chord: HSSShape, pair: tuple[HSSBranch, ...],
         r: _Reader) -> float:
    """Distance between the toes of a K (negative: overlap)."""
    n = data.get("noding") or {}
    lap = configuration(data) == "k_overlap"
    if n.get("by") == "eccentricity":
        gap = HSSJoint.gap_for_eccentricity(
            chord, *pair, r.need(n, "eccentricity", "la excentricidad del nudo"))
        if lap and gap >= 0:
            raise ValueError("con esa excentricidad las diagonales no se traslapan: redúzcala o "
                             "elija el nudo con separación")
        if not lap and gap <= 0:
            raise ValueError("con esa excentricidad las diagonales se traslapan: auméntela o "
                             "elija el nudo con traslape")
        return gap
    if lap:
        over = _number(n, "overlap", 50.0, "el traslape")
        if not 0 < over <= 100:
            raise ValueError("el traslape debe estar entre 0 y 100 %")
        return -over / 100 * pair[_overlapping(n)].footprint
    label = "la separación entre las diagonales"
    return _positive(r.need(n, "gap", label), label)


def _overlapping(noding: Mapping[str, Any]) -> int:
    return 0 if str(noding.get("overlapping")) == "1" else 1


_SPANISH = (
    ("round chord takes only", "un cordón redondo solo recibe diagonales redondas"),
    ("wider than the chord", "una diagonal es más ancha que el cordón"),
    ("effective length for round K", "§K5 no da un largo efectivo para nudos K de tubos redondos: "
                                     "elija el filete que desarrolla la pared o CJP"),
    ("effective length for round branches", "§K5 no da un largo efectivo para diagonales redondas "
                                            "en un cordón rectangular: elija el filete que "
                                            "desarrolla la pared o CJP"),
    ("K joint are parallel", "las diagonales de un nudo K no pueden ser casi paralelas"),
)


def _spanish(exc: ValueError) -> ValueError:
    message = str(exc)
    return ValueError(next((text for key, text in _SPANISH if key in message), message))


def build(data: Mapping[str, Any], units: UnitSystem) -> HSSJoint:
    """The OpenConex model of a project entry."""
    r = _Reader(units)
    config = configuration(data)
    if config not in CONFIGURATIONS:
        raise ValueError(tr("configuración desconocida: {config}", config=config))
    c = data.get("chord") or {}
    chord = _section(c, NAMES["chord"])
    found = tuple(_branch(data, key, r) for key in branches(data))
    end = None
    if _text(c.get("end_distance")):
        label = "la distancia al extremo libre del cordón"
        end = _positive(r.need(c, "end_distance", label), label)
    try:
        return HSSJoint(chord, "K" if is_k(data) else config.upper(),  # type: ignore[arg-type]
                        found, _gap(data, chord, found, r) if is_k(data) else 0.0,
                        _overlapping(data.get("noding") or {}), end, data.get("lean") != "left")
    except ValueError as exc:
        raise _spanish(exc) from exc


# -- combinations and checks -------------------------------------------------------------
def key_kind(key: str) -> Kind:
    return Kind.MOMENT if key.startswith("M") else Kind.FORCE


@dataclass
class Combination:
    name: str
    method: Method = Method.LRFD
    values: dict[str, float] = field(default_factory=dict)
    """Factored forces by ``CASE_KEYS``."""
    factors: dict[str, float] = field(default_factory=dict)
    source: str = ""
    shear: bool = False
    """The load cases give the shear of the chord."""

    def any_load(self) -> bool:
        return any(abs(v) > 1e-6 for v in self.values.values())

    def forces(self, joint: HSSJoint, included: bool = False) -> JointForces:
        """Forces of the engine, with the right side of the chord by equilibrium. Without the
        shear of the chord, half of the force normal to it goes to each side."""
        v = {k: self.values.get(k, 0.0) for k in CASE_KEYS}
        pair = tuple(BranchForces(v[f"N{i}"], v[f"Mi{i}"], v[f"Mo{i}"])
                     for i in range(1, len(joint.branches) + 1))
        left = ChordForces(v["N0"], v["M0"], v["V0"])
        right = chord_side_forces(joint, pair, left, included, v["F0"])
        if not self.shear:
            half = (right.V - left.V) / 2
            left = ChordForces(v["N0"], v["M0"], -half)
            right = ChordForces(right.N, right.M, half)
        return JointForces(pair, left, right, v["F0"], included)


def is_limit(check: CheckResult) -> bool:
    """A limit of applicability or of the geometry, not a strength."""
    return check.id.startswith(("hss_joint.limit_", "hss_joint.end_distance",
                                "hss_joint.weld_min_size"))


def governing(checks: list[CheckResult]) -> CheckResult | None:
    """The check that governs: a strength, unless a limit does not pass (the limits sit near
    their value in any joint: F_y = 50 ksi against 52)."""
    live = [c for c in checks if c.applicable]
    limits = [c for c in live if is_limit(c) and c.status.value == "ng"]
    strength = [c for c in live if not is_limit(c)]
    return max(limits or strength or live, key=lambda c: c.ratio, default=None)


@dataclass
class ComboResult(CheckSet):
    """One combination: the verdict rule of :mod:`openfemconex.verdict`."""

    combo: Combination
    checks: list[CheckResult] = field(default_factory=list)
    fem: list = field(default_factory=list)
    """CalculiX results (``hj_fem.HJFemSide``), once solved."""

    @property
    def worst(self) -> CheckResult | None:
        return governing(self.all_checks)


@dataclass
class JointResults:
    combos: list[ComboResult]
    curves: list = field(default_factory=list)
    """Curves of the joint (``hj_curves.HJCurve``), once solved."""

    @property
    def ok(self) -> bool:
        return all(r.ok for r in self.combos)

    def all_checks(self) -> list[CheckResult]:
        return [c for r in self.combos for c in r.all_checks]

    @property
    def limits(self) -> list[CheckResult]:
        """The worst of each limit over the combinations (some depend on which branch is in
        compression and on how the force divides between K, Y and X)."""
        best: dict[str, CheckResult] = {}
        for c in self.all_checks():
            if is_limit(c) and (c.id not in best or c.ratio > best[c.id].ratio):
                best[c.id] = c
        return list(best.values())


def case_values(data: Mapping[str, Any], units: UnitSystem) -> dict[str, dict[str, float]]:
    """Forces of each load case, in N and N·mm (0 in the columns that do not apply)."""
    r = _Reader(units)
    keys = used_keys(data)
    return {_text(c.get("name")): {k: r.q(c.get(k), key_kind(k), 0.0) if k in keys else 0.0
                                   for k in CASE_KEYS}
            for c in data.get("cases") or []}


def ignored_loads(data: Mapping[str, Any]) -> list[str]:
    """Labels of the load columns with a value that the joint does not take: they stay in the
    project when its type or its tubes change, but the design leaves them out."""
    def written(value: Any) -> bool:
        number = re.match(r"\s*[-+]?[\d.]+(?:[eE][-+]?\d+)?", str(value or ""))
        try:
            return bool(_text(value)) and (number is None or float(number.group()) != 0)
        except ValueError:
            return True

    keys = used_keys(data)
    return [CASE_LABELS[k] for k in CASE_KEYS if k not in keys
            and any(written(c.get(k)) for c in data.get("cases") or [])]


def shear_given(data: Mapping[str, Any]) -> bool:
    return any(_text(c.get("V0")) for c in data.get("cases") or [])


def combinations(data: Mapping[str, Any], units: UnitSystem) -> list[Combination]:
    """Factored forces of every combination of the load cases."""
    from openfemconex.load_cases import factored, load_combinations

    values, shear = case_values(data, units), shear_given(data)
    out = []
    for combo in load_combinations(data.get("cases") or [], data.get("combinations"), METHODS):
        f = factored(combo, values)
        out.append(Combination(combo.name, combo.method, {k: f.get(k, 0.0) for k in CASE_KEYS},
                               dict(combo.factors), combo.source, shear))
    return out


def moment_included(data: Mapping[str, Any]) -> bool:
    return is_k(data) and bool((data.get("noding") or {}).get("included"))


def check(joint: HSSJoint, c: Combination, included: bool = False) -> list[CheckResult]:
    """Limit states and limits of applicability of one combination."""
    try:
        return check_hss_joint(joint, c.forces(joint, included), c.method, c.name)
    except ValueError as exc:
        raise _spanish(exc) from exc


def run(data: Mapping[str, Any], units: UnitSystem) -> JointResults:
    """Analytic checks of every combination."""
    joint, included = build(data, units), moment_included(data)
    return JointResults([ComboResult(c, check(joint, c, included))
                         for c in combinations(data, units)])


# -- geometry and advice with numbers ------------------------------------------------------
def geometry(joint: HSSJoint, units: UnitSystem) -> list[tuple[str, str]]:
    """(quantity, value) of the geometry that comes out of the data."""
    from openconex.report.builder import fmt

    L = Kind.LENGTH
    out = []
    if joint.kind == "K":
        if joint.overlapped:
            out.append(("Traslape O_v", f"{joint.overlap:.0f} %"))
        else:
            out.append(("Separación g", fmt(joint.gap, L, units)))
        out += [("Excentricidad e", f"{fmt(joint.eccentricity, L, units)} "
                                    f"(e/H = {joint.eccentricity / joint.H:.2f})")]
    out += [(f"β{i + 1}" if len(joint.branches) > 1 else "β", f"{joint.beta(i):.2f}")
            for i in range(len(joint.branches))]
    if joint.kind == "K" and not joint.is_round:
        out.append(("β efectivo", f"{joint.beta_eff:.2f}"))
    return [*out, ("γ", f"{joint.gamma:.1f}")]


def warnings(joint: HSSJoint, data: Mapping[str, Any] | None = None) -> list[str]:
    """What the checks cannot decide and the user must confirm."""
    out = []
    if ignored := ignored_loads(data or {}):
        out.append(tr("Los casos de carga tienen valores que este nudo no toma y el cálculo no los "
                      "cuenta: {names}.", names=", ".join(tr(name) for name in ignored)))
    out += [tr("Diagonal {n} a {angle}° del cordón: por debajo de {limit}° confirme con el taller "
              "que el talón se puede soldar y dé la garganta efectiva.", n=i,
              angle=f"{b.angle:g}", limit=f"{STEEP:g}")
           for i, b in enumerate(joint.branches, 1) if b.angle < STEEP]
    if joint.kind == "K" and sum(b.angle for b in joint.branches) > 150:
        out.append(tr("Las dos diagonales forman menos de 30° entre sí: confirme con el taller que "
                      "se puede soldar entre ellas."))
    if joint.acts_as_two_y:
        out.append(tr("Las diagonales están demasiado separadas para equilibrarse en la cara del "
                      "cordón: el nudo se calcula como dos nudos Y."))
    return out


def _thicker(shape: HSSShape) -> list[str]:
    """Labels of the catalogue with the outside of ``shape`` and a thicker wall."""
    return [name for name, _ in _family() if (s := _size(name)) is not None
            and s[:2] == (round(shape.d, 1), round(shape.bf, 1)) and s[2] > shape.t + 1e-6]


@cache
def _family() -> tuple[tuple[str, float], ...]:
    """HSS of the catalogue, by wall thickness."""
    found = [(name, s[2]) for name in aisc_shapes().labels("HSS") if (s := _size(name))]
    return tuple(sorted(found, key=lambda x: x[1]))


@cache
def _size(label: str) -> tuple[float, float, float] | None:
    try:
        s = _tube(label, "", "")
    except ValueError:
        return None
    return round(s.d, 1), round(s.bf, 1), s.t


def _wider(shape: HSSShape, most: float) -> list[str]:
    """Square (or round) labels a little wider than ``shape`` with about its thickness, up to
    the width ``most``."""
    if abs(shape.d - shape.bf) > 0.1:
        return []
    rnd = shape.kind is HSSKind.ROUND
    found = [(s[1], name) for name, t in _family() if abs(t - shape.t) < 0.05 * shape.t
             and (s := _size(name)) and s[0] == s[1] and _round_label(name) == rnd
             and shape.bf + 0.1 < s[1] <= most + 0.1]
    return [name for _, name in sorted(found)][:6]


def alternatives(data: Mapping[str, Any], units: UnitSystem) -> list[str]:
    """For a joint that fails: the thinnest chord of the same size, and the narrowest pair of
    branches of the same thickness, with which every combination passes."""
    joint = build(data, units)
    out = []

    def first(labels: list[str], change) -> str:
        for label in labels:
            new = copy.deepcopy(dict(data))
            change(new, label)
            try:
                if run(new, units).ok:
                    return label
            except ValueError:
                continue
        return ""

    def chord(new: dict[str, Any], label: str) -> None:
        new["chord"]["section"] = label

    def both(new: dict[str, Any], label: str) -> None:
        for key in branches(new):
            if not new[key].get("same"):
                new[key]["section"] = label

    turned = bool((data.get("chord") or {}).get("turned"))
    plain = joint.chord.model_copy(update={"d": joint.chord.bf, "width": joint.chord.d}) \
        if turned and not joint.is_round else joint.chord
    label = first(_thicker(plain), chord)
    if label:
        out.append(tr("Con el cordón {label} el nudo cumple en todas las combinaciones.",
                      label=label))
    shapes = [b.shape for b in joint.branches]
    if all((s.d, s.bf, s.t) == (shapes[0].d, shapes[0].bf, shapes[0].t) for s in shapes):
        label = first(_wider(shapes[0], joint.B), both)
        if label:
            out.append(tr("Con diagonales {label} el nudo cumple en todas las combinaciones.",
                          label=label))
    return out


def summary(data: Mapping[str, Any]) -> str:
    """One line for the project tree."""
    names = list(dict.fromkeys(_text(branch_block(data, k).get("section")) or "?"
                               for k in branches(data)))
    text = {"ty": "{branches} en T o Y sobre {chord}", "x": "{branches} en X con {chord}",
            "k_gap": "{branches} en K con separación sobre {chord}"}.get(
        configuration(data), "{branches} en K con traslape sobre {chord}")
    return tr(text, branches=" + ".join(names),
              chord=_text((data.get("chord") or {}).get("section")) or "?")


# -- report ----------------------------------------------------------------------------
def _tube_text(block: Mapping[str, Any], shape: HSSShape, units: UnitSystem) -> str:
    from openconex.report.builder import fmt

    text = tr("{label}, {grade}; espesor de diseño {t}", label=_text(block.get("section")),
              grade=shape.grade, t=fmt(shape.t, Kind.THICKNESS, units))
    if shape.kind is not HSSKind.ROUND and abs(shape.d - shape.bf) > 0.1:
        text += tr("; {d} en el plano de la armadura", d=fmt(shape.d, Kind.LENGTH, units))
    return text


def _data_rows(data: Mapping[str, Any], joint: HSSJoint, units: UnitSystem) -> list:
    rows = [["Configuración", tr(CONFIGURATIONS[configuration(data)])]]
    c = data["chord"]
    text = _tube_text(c, joint.chord, units)
    text += tr("; extremo libre a {d} de las diagonales", d=c.get("end_distance")) \
        if joint.end_distance is not None else tr("; continuo")
    rows.append(["Cordón", text])
    for i, key in enumerate(branches(data)):
        b, model = branch_block(data, key), joint.branches[i]
        weld = tr(WELDS[model.weld.method])
        if model.weld.method != "cjp":
            weld += tr(", garganta {t}", t=b.get("throat")) if model.weld.throat is not None \
                else tr(", tamaño {w}", w=b.get("size"))
        rows.append([tr("Diagonal {n}", n=i + 1),
                     _tube_text(b, model.shape, units)
                     + tr("; a {angle}° del cordón", angle=f"{model.angle:g}") + f"; {weld}"])
    if joint.overlapped:
        rows.append(["Traslape", tr("la diagonal {n} se suelda sobre la otra",
                                    n=joint.overlapping + 1)])
    rows.append(["Geometría que resulta", "; ".join(
        f"{tr(name)} = {value}" for name, value in geometry(joint, units))])
    return rows


def _loads_blocks(data: Mapping[str, Any], results: JointResults, units: UnitSystem) -> list:
    from openconex.report.builder import fmt

    from openfemconex.load_cases import combination_text

    keys = [k for k in used_keys(data) if k != "V0" or shear_given(data)]
    heads = [CASE_LABELS[k] for k in keys]
    values = case_values(data, units)
    rows = [[name, str(c.get("type", "")), *[fmt(values[name][k], key_kind(k), units)
                                             for k in keys]]
            for c in data.get("cases") or [] for name in [_text(c.get("name"))]]
    combos = [[r.combo.name, r.combo.method.value,
               combination_text(r.combo.factors) if r.combo.factors else "—",
               *[fmt(r.combo.values.get(k, 0.0), key_kind(k), units) for k in keys]]
              for r in results.combos]
    out: list = [
        ("h2", "Cargas"),
        ("p", "N1 y N2 son las fuerzas de las diagonales y N0 la del cordón a la izquierda del "
              "nudo, positivas en tracción. M0 es el momento del cordón a la izquierda, positivo "
              "si comprime la cara de la diagonal 1. F0 es la fuerza de una correa o un colgante "
              "en la cara sin diagonales, positiva si tira de ella. El lado derecho del cordón "
              "sale del equilibrio.", "")]
    if not shear_given(data):
        out.append(("p", "Sin V0 en los casos de carga, la fuerza perpendicular al cordón se "
                         "reparte por mitades a cada lado del nudo.", "note"))
    return [*out, ("table", ["Caso", "Tipo", *heads], rows, set()),
            ("table", ["Combinación", "Método", "Factores", *heads], combos, set())]


def shares(joint: HSSJoint, forces: JointForces) -> list[dict[str, float]]:
    """Fraction of the force of each branch that acts as K, Y and X."""
    return [{m: sum(p.share for p in parts if p.mode == m) for m in ("k", "y", "x")}
            for parts in classify(joint, forces)]


def force_blocks(joint: HSSJoint, f: JointForces, units: UnitSystem) -> list:
    """How the force of the branches divides and the forces of the chord on each side."""
    from openconex.report.builder import fmt as number

    F, M = Kind.FORCE, Kind.MOMENT

    def fmt(value: float, kind: Kind) -> str:
        return number(0.0 if abs(value) < 1e-3 else value, kind, units)  # rounding residue

    rows = [[tr("Diagonal {n}", n=i + 1), fmt(b.N, F), fmt(b.N * joint.branches[i].sin, F),
             *(f"{100 * s[m]:.0f} %" for m in ("k", "y", "x"))]
            for i, (b, s) in enumerate(zip(f.branches, shares(joint, f), strict=True))]
    sides = [["Izquierda", f.left], ["Derecha", f.right]]
    return [("table", ["Diagonal", "N", "N sen θ", "Como K", "Como Y", "Como X"], rows,
             {1, 2, 3, 4, 5}),
            ("table", ["Cordón", "N", "M", "V"],
             [[name, fmt(s.N, F), fmt(s.M, M), fmt(s.V, F)] for name, s in sides], {1, 2, 3})]


PEEQ_TITLES = {"chord": "Deformación plástica máxima del cordón",
               "branch_1": "Deformación plástica máxima de la diagonal 1",
               "branch_2": "Deformación plástica máxima de la diagonal 2"}


def _fem_blocks(joint: HSSJoint, combo: Combination, side, units: UnitSystem,
                figures: Mapping[str, Any], figure_base: str) -> list:
    """Results, figures and checks of the CalculiX model of one combination."""
    from openconex.report.builder import fmt

    from openfemconex.report import _checks_block, _traces_block

    r, L = side.results, Kind.LENGTH
    out: list = [("h3", "Modelo CalculiX")]
    if not r.converged:
        out.append(("p", tr("El análisis no convergió: llegó al {pct} % de la carga. Los "
                            "resultados son los del último incremento resuelto.",
                            pct=f"{100 * r.fraction:.0f}"), "ng"))
    if combo.method is Method.ASD:
        out.append(("p", "En una combinación ASD el modelo lleva las cargas por 1.5: la respuesta "
                         "del nudo no es lineal y los límites de indentación y de deformación son "
                         "de resistencia. Las fuerzas de las soldaduras se dividen otra vez "
                         "por 1.5.", "note"))
    rows = []
    for i, ((mean, ip, op), deepest) in enumerate(zip(r.indentation, r.deepest, strict=True)):
        n = i + 1
        rows += [[tr("Indentación media bajo la diagonal {n}", n=n),
                  f"{fmt(abs(mean), L, units)} ({100 * abs(mean) / joint.B:.2f} % B)"],
                 [tr("Indentación máxima bajo la diagonal {n}", n=n),
                  f"{fmt(deepest, L, units)} ({100 * deepest / joint.B:.2f} % B)"],
                 [tr("Giro del pie de la diagonal {n}, en el plano y fuera de él", n=n),
                  f"{1000 * abs(ip):.2f}; {1000 * abs(op):.2f} mrad"]]
    rows += [[PEEQ_TITLES[key], f"{100 * v:.2f} %"] for key, v in r.peeq.items()]
    rows.append(["Incrementos y tiempo de CalculiX", f"{r.increments}, {r.seconds:.0f} s"])
    out += [("table", ["Resultado", "FEM"], rows, {1}),
            ("p", "La indentación es el desplazamiento del pie de la diagonal, perpendicular al "
                  "cordón, respecto al centro de sus paredes laterales. Su límite, 3 % del ancho "
                  "del cordón, es el de resistencia última del IIW y de CIDECT: AISC 360-22 pide "
                  "considerar la deformación, pero no da un valor.", "note")]
    vtu = side.vtu
    figs = [(c, f"{figure_base}{f}") for c, f in figures.get(
        vtu.name if vtu is not None else "", []) if f]
    if figs:
        out.append(("figs", "Resultados del modelo", figs, False))
    return [*out, ("h3", "Verificaciones con demandas del FEM"), _checks_block(side.checks, units),
            ("h3", "Traza de las verificaciones FEM"), _traces_block(side.checks, units)]


def report_blocks(data: Mapping[str, Any], results: JointResults, units: UnitSystem,
                  info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                  picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> list:
    """Calculation report of one joint, as the blocks of ``openfemconex.report``: data, limits
    of applicability, loads, then for each combination the CalculiX results, the division of
    the forces and the checks with their traces, the curves and the common closing.
    ``fem_figures``: those of ``hss_joint_scene.render_figures`` and, under ``curves``, those
    of ``hj_curves.curve_figures``."""
    from openfemconex.hss_joint_advice import installation_notes, limitations, recommendations
    from openfemconex.report import _checks_block, _traces_block, check_title, closing_blocks

    joint = build(data, units)
    name = data.get("name") or tr("Nudo de armadura HSS")
    fem_figures = fem_figures or {}
    solved = any(r.fem for r in results.combos) or bool(results.curves)
    worst = governing(results.all_checks())
    title = tr(CONFIGURATIONS[configuration(data)])
    blocks: list = [
        ("h1", tr("Reporte de verificación · {name}", name=name)),
        ("ficha", [("Proyecto", str(info.get("name", ""))),
                   ("Número", str(info.get("number", ""))),
                   ("Cliente", str(info.get("client", ""))),
                   ("Conexión", tr("{name}: nudo de armadura HSS, {title}", name=name,
                                   title=title)),
                   ("Ingeniero", str(info.get("engineer", ""))),
                   ("Revisión", str(info.get("revision", ""))),
                   ("Normas", "AISC 360-22 (Capítulos H, J y K) y Guía de Diseño 24 de AISC, 2.ª "
                              "ed."),
                   ("Fecha", str(info.get("date") or dt.date.today().isoformat()))]),
        ("p", "Modelo de elementos finitos con CalculiX y verificaciones analíticas."
         if solved else "Cálculo analítico.", "note"),
        ("verdict", results.ok, tr(". Rige: {check} ({combo}), ratio {ratio}.",
                                   check=check_title(worst), combo=tr(worst.combo),
                                   ratio=f"{worst.ratio:.2f}") if worst else "."),
        ("h2", "Datos"),
        ("table", ["Elemento", "Datos"], _data_rows(data, joint, units), set()),
    ]
    blocks += [("p", text, "ng") for text in warnings(joint, data)]
    if picture:
        blocks.append(("figs", "Conexión", [("Vista 3D", f"{figure_base}conexion.png")],
                       False))
    if figures:
        blocks.append(("figs", "Esquemas",
                       [("Geometría del nudo", f"{figures}/hj_geometria.png"),
                        ("Signos de las fuerzas", f"{figures}/hj_signos.png"),
                        ("Reparto entre K, Y y X", f"{figures}/hj_reparto.png")], False))
    if fem_figures.get(""):
        blocks.append(("figs", "Modelo de elementos finitos",
                       [(c, f"{figure_base}{f}") for c, f in fem_figures[""] if f], False))
    limits = results.limits
    blocks += [("h2", "Límites de aplicación"),
               ("p", "Las resistencias del Capítulo K y de la Guía de Diseño 24 solo valen dentro "
                     "de estos límites: fuera de ellos el nudo no cumple. Algunos dependen de la "
                     "combinación; se muestra el caso más desfavorable de cada uno.", ""),
               _checks_block(limits, units), _traces_block(limits, units)]
    blocks += _loads_blocks(data, results, units)
    for r in results.combos:
        c = r.combo
        strength = [x for x in r.checks if not is_limit(x)]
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
        blocks += [("h3", "Fuerzas en el nudo"),
                   *force_blocks(joint, c.forces(joint, moment_included(data)), units),
                   ("h3", "Verificaciones analíticas"), _checks_block(strength, units),
                   ("h3", "Traza de cálculo"), _traces_block(strength, units)]
    rows = []
    for r in results.combos:  # the limits near their value do not govern: see governing()
        analytic = governing(r.checks)
        rows.append(summary_row(r.combo.name, bool(r.fem), r.fem_checks,
                                [analytic] if analytic else []))
    if results.curves:
        from openfemconex.hj_curves import curve_blocks

        pngs = {k: f"{figure_base}{f}" for k, f in (fem_figures.get("curves") or {}).items()}
        blocks += curve_blocks(results.curves, units, pngs)
    advice = recommendations(results.all_checks())
    if not all(passes(r.checks) for r in results.combos):
        found = alternatives(data, units)
        if found:
            advice.append((tr("Perfiles con los que cumplen las verificaciones analíticas; "
                              "resuelva otra vez con CalculiX" if solved else
                              "Perfiles que cumplen, sin otros cambios"), found))
    return blocks + closing_blocks(
        results.ok, rows, advice, installation_notes(data, joint),
        "Requisitos de instalación", limitations(joint))


def report_html(data: Mapping[str, Any], results: JointResults, units: UnitSystem,
                info: Mapping[str, Any], figures: str = "", figure_base: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None) -> str:
    """Calculation report as HTML (see ``report_blocks``)."""
    from openfemconex.report import blocks_to_html

    return blocks_to_html(report_blocks(data, results, units, info, figures, figure_base,
                                        picture, fem_figures))


def report_docx(path, figure_dir, data: Mapping[str, Any], results: JointResults,
                units: UnitSystem, info: Mapping[str, Any], figures: str = "",
                picture: bool = False, fem_figures: Mapping[str, Any] | None = None):
    """Editable Word report with the same content."""
    from openfemconex.report_docx import write_docx

    return write_docx(report_blocks(data, results, units, info, figures, "", picture, fem_figures),
                      path, figure_dir)
