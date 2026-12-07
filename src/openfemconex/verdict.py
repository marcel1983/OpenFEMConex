# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The one rule that decides every connection: FEM and analytic checks together.

Every connection is checked twice: with the analytic method of the code and the design
guides (OpenConex) and with the demands of the CalculiX model. Both sets enter the
verdict on equal terms:

* each verification is governed by the larger ratio of the two methods;
* the connection passes only when every applicable check passes: one check that fails,
  analytic or FEM, fails the connection.

A check stays out of the verdict only when it does not apply to the design (shown as
"No rige", with the reason in its trace), never because of the method that produced it.
Every connection type builds its global state, its report summary and its GUI status
from the functions of this module, so the rule lives in one place.
"""

from __future__ import annotations

from collections.abc import Iterable

from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.kernel.design import Calc
from openconex.units import Kind

__all__ = ["FEM", "ANALYTIC", "RULE", "CheckSet", "governs", "not_applicable", "passes",
           "source", "summary_row", "unconverged", "utilization", "worst"]

FEM = "FEM"
ANALYTIC = "analítico"

RULE = ("Regla del veredicto: las verificaciones analíticas y las del modelo CalculiX "
        "entran juntas. En cada verificación rige la mayor razón de los dos métodos, y la "
        "conexión cumple solo si cumplen todas: si una no cumple, analítica o FEM, la "
        "conexión no cumple.")


def utilization(check: CheckResult) -> float:
    """Ratio over its limit: 1.0 is the edge of every check."""
    return check.ratio / (check.ratio_limit or 1.0)


def passes(checks: Iterable[CheckResult]) -> bool:
    """True when no check fails (the checks that do not apply do not count)."""
    return all(c.status.value != "ng" for c in checks)


def worst(checks: Iterable[CheckResult]) -> CheckResult | None:
    """The governing check: the applicable one with the largest ratio over its limit."""
    return max((c for c in checks if c.applicable), key=utilization, default=None)


def source(check: CheckResult | None, fem: Iterable[CheckResult]) -> str:
    """``FEM`` when ``check`` is one of the ``fem`` checks, else ``analítico``."""
    if check is None:
        return ""
    return FEM if any(c is check for c in fem) else ANALYTIC


def governs(fem: list[CheckResult], analytic: list[CheckResult]) -> str:
    """Which method governs: the one whose worst check has the larger ratio."""
    return source(worst(fem + analytic), fem)


def summary_row(name: str, solved: bool, fem: list[CheckResult],
                analytic: list[CheckResult]) -> list:
    """Row of the report summary: [combination, FEM solved, governing FEM check,
    governing analytic check, method that governs, status]."""
    from openfemconex.i18n import tr
    from openfemconex.report import governing

    ok = passes(fem + analytic)
    method = governs(fem, analytic)
    return [name, tr("Sí") if solved else tr("No"), governing(fem) if fem else "—",
            governing(analytic) if analytic else "—", tr(method) if method else "—",
            ("ok", tr("Cumple")) if ok else ("ng", tr("No cumple"))]


def not_applicable(check: CheckResult, reason: str) -> CheckResult:
    """``check`` marked "No rige", with ``reason`` as the last line of its trace."""
    from openconex.core.checks import TraceStep

    note = TraceStep(symbol=r"\text{No rige}", expression=reason, value=0.0,
                     kind=Kind.DIMENSIONLESS, clause="")
    return check.model_copy(update={"applicable": False, "steps": (*check.steps, note)})


def unconverged(cid: str, fraction: float, combo: str,
                method: Method = Method.LRFD) -> CheckResult:
    """The CalculiX model did not carry the whole load: a check that fails, with the
    fraction reached, so an incomplete FEM never lets a connection pass."""
    c = Calc(method, combo)
    c.step(r"\lambda", "fracción de la carga alcanzada", fraction)
    return c.result(cid, "FEM", 1.0, fraction, Kind.DIMENSIONLESS)


class CheckSet:
    """Verdict of one combination: its analytic ``checks`` and the checks of its CalculiX
    sides (``fem``, objects with a ``checks`` list). Mixed into the ``ComboResult`` of
    every connection type."""

    checks: list[CheckResult]
    fem: list

    @property
    def fem_checks(self) -> list[CheckResult]:
        return [c for side in self.fem for c in side.checks]

    @property
    def all_checks(self) -> list[CheckResult]:
        """Analytic checks followed by those with the forces of the FEM."""
        return self.checks + self.fem_checks

    @property
    def ok(self) -> bool:
        return passes(self.all_checks)

    @property
    def worst(self) -> CheckResult | None:
        return worst(self.all_checks)

    @property
    def governs(self) -> str:
        """``FEM`` or ``analítico``: the method of the governing check."""
        return source(self.worst, self.fem_checks)
