# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Which function describes the drawing of each type of connection."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

from openfemconex.drawing import gussets, supports, types
from openfemconex.drawing.detail import Detail

__all__ = ["DESCRIBERS", "describe"]

DESCRIBERS: dict[str, tuple[str, Callable[[dict[str, Any], Any], Detail]]] = {
    "shear_tab": ("shear_tab_project", types.shear),
    "moment_end_plate": ("end_plate_project", types.moment),
    "splice": ("splice_project", types.splice),
    "angle_splice": ("angle_splice_project", types.angle_splice),
    "hss_splice": ("hss_splice_project", types.hss_splice),
    "truss_support": ("truss_project", types.truss),
    "column_on_beam": ("column_on_beam_project", types.column_on_beam),
    "bracing": ("bracing_project", gussets.bracing),
    "chevron": ("chevron_project", gussets.chevron),
    "gusset_joint": ("gusset_joint_project", gussets.gusset_joint),
    "hss_joint": ("hss_joint_project", supports.hss_joint),
    "hss_moment": ("hss_moment_project", supports.hss_moment),
    "beam_on_column": ("beam_on_column_project", supports.beam_on_column),
    "through_bolt": ("through_bolt_project", supports.through_bolt),
    "embedded_plate": ("embedded_plate_project", supports.embedded_plate),
}
"""By the type of the block in the project file: the module that builds the model of the
connection and the function that describes it."""


def describe(data: dict[str, Any], units) -> Detail:
    """The drawing data of a block of ``connections``."""
    module, describer = DESCRIBERS[data["type"]]
    return describer(data, importlib.import_module(f"openfemconex.{module}").build(data, units))
