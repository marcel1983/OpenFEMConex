# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Free joints: any joint built from members and operations, solved whole with CalculiX.

A connection of the catalogue knows its parts beforehand. Here the user describes them:

* :mod:`.model` - the joint as data: members that meet at a node and an ordered list of
  operations (cuts, plates, bolts, welds, concrete);
* :mod:`.pieces` - the plates that result, with their outline, holes and local axes, and what
  joins them;
* :mod:`.mesh` - the solids of each piece, with their real holes, and the points that join
  meshes that do not match;
* :mod:`.fem` - the CalculiX deck, its run and its results.

It takes from the rest of the program the runner, the readers of results, the law of the bolts and
the points that follow a meshed part; nothing of the program depends on it.
"""

from openfemconex.free_joint.fem import FreeResult, solve
from openfemconex.free_joint.model import (
    Anchors,
    Bolts,
    Concrete,
    Cope,
    Cross,
    Cut,
    EndPlate,
    Forces,
    FreeJoint,
    JointError,
    Lug,
    Member,
    Plate,
    Reduce,
    Shape,
    Slot,
    Taper,
    Weld,
)
from openfemconex.free_joint.pieces import Piece, Resolved, resolve

__all__ = ["Anchors", "Bolts", "Concrete", "Cope", "Cross", "Cut", "EndPlate", "Forces",
           "FreeJoint", "FreeResult", "JointError", "Lug", "Member", "Piece", "Plate", "Reduce",
           "Resolved", "Shape", "Slot", "Taper", "Weld", "resolve", "solve"]
