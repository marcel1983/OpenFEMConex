# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The pieces of a connection as solids in a STEP file, for other CAD programs: each member,
plate and bolt with its name, and the plates with their holes. Gmsh (OpenCASCADE) writes them
and reads them again to check that none is missing. Units: mm."""

from __future__ import annotations

import copy
import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from openfemconex.drawing import export as drawings
from openfemconex.drawing.detail import Detail, bolts_of, plates
from openfemconex.drawing.solids import Body, bodies, flat, round_of, shank, triangles_of
from openfemconex.i18n import tr
from openfemconex.mesh import _gmsh_locked

__all__ = ["Hole", "Model", "Solid", "Solids", "StepError", "export", "file_name", "read",
           "solids_of", "write"]

NEAR = 0.05
"""Two parts of a piece closer than this are joined [mm]."""
MATCH = 0.02
"""Faces of a piece closer than this are the same plane [mm]."""
FLAT = 1e-7
"""Largest distance from its plane of the corners of a face [mm]."""
SAME = 1e-4
"""Largest relative difference between the volume of a piece and the one read again."""


class StepError(ValueError):
    """A piece that cannot be written."""


@dataclass
class Hole:
    """A hole for a bolt: a cylinder, or a slot when it has a length."""

    start: np.ndarray
    end: np.ndarray
    width: float
    slot: float = 0.0
    along: np.ndarray | None = None
    """Direction of the slot."""


@dataclass
class Solid:
    """A piece, made of one or several parts of the 3D view."""

    name: str
    bodies: list[Body]
    holes: list[Hole] = field(default_factory=list)
    around: bool = False
    """Concrete or grout: what is inside is taken out of it."""


@dataclass
class Model:
    """The pieces of a connection."""

    name: str
    solids: list[Solid]
    pending: list[str] = field(default_factory=list)
    """Holes whose size the project does not have."""


@dataclass
class Solids:
    """The files written, with their number of pieces, and what could not be written."""

    files: dict[int, Path] = field(default_factory=dict)
    """By the index of the connection."""
    pieces: dict[int, int] = field(default_factory=dict)
    failed: dict[int, str] = field(default_factory=dict)
    pending: dict[int, list[str]] = field(default_factory=dict)


# ------------------------------------------------------------------ pieces of a connection
def _box(b: Body) -> tuple[np.ndarray, np.ndarray]:
    return b.points.min(axis=0) - NEAR, b.points.max(axis=0) + NEAR


def _joined(items: Iterable[Body]) -> list[list[Body]]:
    """Groups of parts that may touch each other."""
    groups: list[list[Body]] = []
    for b in items:
        low, high = _box(b)
        mine = [g for g in groups if any(
            (low <= t).all() and (high >= s).all() for s, t in map(_box, g))]
        groups = [g for g in groups if not any(g is m for m in mine)]
        groups.append([*(x for g in mine for x in g), b])
    return groups


def _described(detail: Detail) -> Model:
    """The pieces of a connection that has a drawing, with the marks of its drawing."""
    items = [b for b in bodies(detail.parts) if not b.name.startswith("soldadura")]
    out = Model(detail.name, [])
    holes: list[tuple[Any, Hole]] = []
    names = {b.name for b in detail.bolts}
    for b in items:
        if b.name not in names or (s := shank(b)) is None:
            continue
        spec = bolts_of(detail, s)
        if spec is None or spec.stud:
            continue
        if not spec.hole:
            out.pending.append(tr("agujeros para {b} Ø{d}: con el diámetro del perno",
                                  b=tr(spec.label).lower(), d=f"{s.diameter:.4g} mm"))
        slotted = spec.slot > spec.hole + 0.01 and spec.slot_axis is not None
        holes.append((spec, Hole(s.start, s.end, spec.hole or s.diameter,
                                 spec.slot if slotted else 0.0,
                                 np.array(spec.slot_axis) if slotted else None)))

    def through(name: str) -> list[Hole]:
        return [Hole(h.start, h.end, h.width) if spec.slotted and name not in spec.slotted
                else h for spec, h in holes]

    for name, item in detail.items.items():
        mine = [b for b in items if b.name == name]
        if item.note is not None:
            out.solids += [Solid(tr(item.label), g, around=True) for g in _joined(mine)]
        elif item.member or item.section or item.bent:
            mark = next((p.mark + " " for p in plates(detail, items) if p.name == name), "")
            what = f"{mark}{tr(item.label)}"
            if item.section and item.section.lower() != tr(item.label).lower():
                what += f" {item.section}"
            out.solids += [Solid(what, g, through(name)) for g in _joined(mine)]
    for p in plates(detail, items):
        if not p.item.section and not p.item.bent:
            out.solids += [Solid(f"{p.mark} {tr(p.item.label)}", [b], through(p.name))
                           for b in p.bodies]
    known = {id(b) for s in out.solids for b in s.bodies}
    for group in _joined(b for b in items if b.name in names):
        s = next((s for b in group if (s := shank(b)) is not None), None)
        spec = None if s is None else bolts_of(detail, s)
        what = tr(spec.label if spec else "Perno")
        out.solids.append(Solid(what + (f" Ø{s.diameter:.4g} {spec.grade}" if s and spec else ""),
                                group))
        known |= {id(b) for b in group}
    # what has no description keeps its name in the 3D view
    out.solids += [Solid(b.name or tr("Pieza"), [b]) for b in items if id(b) not in known]
    return out


def _free(data: dict[str, Any], units) -> Model:
    """The pieces of a free joint: the walls of a shape are one."""
    from openfemconex.free_joint.pieces import partial
    from openfemconex.free_joint_project import build
    from openfemconex.free_joint_scene import parts

    joint = build(data, units)
    found = partial(joint)
    scene = {}
    groups = {b.group: b for b in found.bolts}
    fasteners = []
    for b in bodies(p for p in parts(joint, found) if "/" not in p.name):
        if b.name in found.pieces and b.name not in scene:
            scene[b.name] = b
        elif b.name in groups:
            fasteners.append(b)
    sections = {m.name: m.section for m in joint.members}
    sections |= {o.name: o.section for o in joint.operations if hasattr(o, "section")}
    blocks = {b.name: b for b in found.blocks}
    drawn: dict[str, list[Body]] = {}
    for b in bodies(p for p in parts(joint, found) if p.name.split("/")[0] in blocks):
        drawn.setdefault(b.name, []).append(b)
    out = Model(joint.name, [])
    owners: dict[str, list[str]] = {}
    for name, p in found.pieces.items():
        owners.setdefault(p.body or name, []).append(name)
    for owner, walls in owners.items():
        holes = [Hole(p.world((x, y), -p.thickness), p.world((x, y), p.thickness), d)
                 for p in (found.pieces[w] for w in walls) for x, y, d in p.holes]
        name = f"{owner} {sections[owner]}" if owner in sections else owner
        out.solids += [Solid(name, g, holes) for g in _joined(scene[w] for w in walls)]
    for group in _joined(fasteners):
        b = groups[group[0].name]
        out.solids.append(Solid(f"{b.group} Ø{b.diameter:.4g} {b.grade}", group))
    for name, block in blocks.items():
        for key, mine in drawn.items():
            owner, _, what = key.partition("/")
            if owner != name:
                continue
            line = next((a for a in block.anchors if a.group == what), None)
            if line is not None:
                grade = "" if line.kind == "stud" else f" {line.grade}"
                out.solids += [Solid(f"{what} Ø{line.diameter:.4g}{grade}", g)
                               for g in _joined(mine)]
            else:
                out.solids.append(Solid(what or name, mine,
                                        around=not what or what == tr("mortero")))
    return out


def solids_of(data: dict[str, Any], index: int) -> Model:
    """The pieces of a connection of a project, by its index (-1: the first base plate)."""
    if drawings.can_draw(data, index):
        out = _described(drawings.detail_of(data, index))
    else:
        from openfemconex.units import display_units

        block = copy.deepcopy(data["openfemconex"]["connections"][index])
        out = _free(block, display_units((data.get("info") or {}).get("units") or "SI_kN_m"))
    out.pending = list(dict.fromkeys(out.pending))
    return out


# ------------------------------------------------------------------ OpenCASCADE
def _polygon(occ, points: np.ndarray) -> int:
    tags = [occ.addPoint(*map(float, p)) for p in points]
    return occ.addCurveLoop([occ.addLine(a, b) for a, b in zip(
        tags, [*tags[1:], tags[0]], strict=True)])


def _prism(occ, b: Body) -> int | None:
    """A part of constant thickness; its round outlines are circles."""
    f = flat(b)
    if f is None:
        return None
    way = f.thickness * f.axes[2]
    if f.round:
        c = f.world(f.outline.mean(axis=0))
        out = occ.addCylinder(*c, *way, f.round / 2)
    else:
        loop = _polygon(occ, np.array([f.world(q) for q in f.outline]))
        out = _volume(occ.extrude([(2, occ.addPlaneSurface([loop]))], *way))
    tools = []
    for q in f.inner:
        if d := round_of(q):
            c = f.world(q.mean(axis=0)) - way
            tools.append((3, occ.addCylinder(*c, *(3 * way), d / 2)))
        else:
            loop = _polygon(occ, np.array([f.world(p) - way for p in q]))
            tools.append((3, _volume(occ.extrude([(2, occ.addPlaneSurface([loop]))],
                                                 *(3 * way)))))
    return _volume(occ.cut([(3, out)], tools)[0]) if tools else out


def _volume(found) -> int:
    mine = [t for d, t in found if d == 3]
    if len(mine) != 1:
        raise StepError(tr("no es un solo sólido"))
    return mine[0]


def _sloped(occ, b: Body) -> int | None:
    """A bar with its ends cut by two planes that are not square to it."""
    sides = [(b.points[j] - b.points[i]) for i, j in b.edges]
    axis = max(sides, key=np.linalg.norm)
    axis = axis / np.linalg.norm(axis)
    level = b.points @ axis
    ends: dict[bool, list[int]] = {True: [], False: []}
    for k, n in enumerate(b.normals):
        if abs(n @ axis) > 0.02:
            ends[bool(n @ axis > 0)].append(k)
    if not ends[True] or not ends[False]:
        return None
    moved = b.points.copy()
    planes = []
    for way, faces in ends.items():
        at = np.unique(np.concatenate([b.faces[k] for k in faces]))
        center = b.points[at].mean(axis=0)
        normal = np.linalg.svd(b.points[at] - center)[2][2]
        if np.abs((b.points[at] - center) @ normal).max() > 5e-3:
            return None
        planes.append((center, normal * np.sign(normal @ axis) * (1 if way else -1)))
        to = level.max() + 1.0 if way else level.min() - 1.0
        moved[at] += np.outer(to - level[at], axis)
    if len(np.unique(np.concatenate([b.faces[k] for f in ends.values() for k in f]))) \
            != len(b.points):
        return None
    out = _prism(occ, Body(b.name, moved, b.faces))
    if out is None:
        return None
    size = 2 * float(np.linalg.norm(np.ptp(moved, axis=0)))
    tools = []
    for center, normal in planes:
        u = np.cross(normal, np.eye(3)[int(np.argmin(np.abs(normal)))])
        u = u / np.linalg.norm(u) * size
        v = np.cross(normal, u)
        loop = _polygon(occ, center + np.array([-u - v, u - v, u + v, v - u]))
        tools.append((3, _volume(occ.extrude([(2, occ.addPlaneSurface([loop]))],
                                             *(size * normal)))))
    return _volume(occ.cut([(3, out)], tools)[0])


def _faceted(occ, b: Body) -> int:
    """Any other part, from its faces."""
    points = [occ.addPoint(*map(float, p)) for p in b.points]
    lines: dict[tuple[int, int], int] = {}

    def line(i: int, j: int) -> int:
        key = (min(i, j), max(i, j))
        if key not in lines:
            lines[key] = occ.addLine(points[key[0]], points[key[1]])
        return lines[key] if i < j else -lines[key]

    faces = []
    for f, n in zip(b.faces, b.normals, strict=True):
        rings = [f] if len(f) == 3 or np.ptp(b.points[f] @ n) < FLAT else [
            f[[i, j, k]] for (i, j), k in triangles_of(b.points[f], n)]
        for r in rings:
            r = [int(i) for i in r]
            faces.append(occ.addPlaneSurface([occ.addCurveLoop(
                [line(i, j) for i, j in zip(r, [*r[1:], r[0]], strict=True)])]))
    return occ.addVolume([occ.addSurfaceLoop(faces, sewing=True)])


def _hole(occ, h: Hole) -> list[tuple[int, int]]:
    way = h.end - h.start
    if not h.slot or h.along is None:
        return [(3, occ.addCylinder(*h.start, *way, h.width / 2))]
    along = h.along / np.linalg.norm(h.along)
    half = (h.slot - h.width) / 2 * along
    across = np.cross(way / np.linalg.norm(way), along) * h.width / 2
    loop = _polygon(occ, h.start + np.array([-half - across, half - across, half + across,
                                             across - half]))
    middle = occ.extrude([(2, occ.addPlaneSurface([loop]))], *way)
    return [(3, _volume(middle)),
            *((3, occ.addCylinder(*(h.start + k * half), *way, h.width / 2)) for k in (-1, 1))]


def _near(h: Hole, low: np.ndarray, high: np.ndarray) -> bool:
    r = max(h.width, h.slot) / 2
    return bool((np.minimum(h.start, h.end) - r < high).all()
                and (np.maximum(h.start, h.end) + r > low).all())


def _frame(items: list[Body]) -> np.ndarray:
    """Axes of a piece, in rows: the direction of most of its sides, by their length, and
    its largest face along it."""
    b = max(items, key=lambda b: float(np.linalg.norm(np.ptp(b.points, axis=0))))
    sides = np.array([b.points[j] - b.points[i] for i, j in b.edges])
    size = np.linalg.norm(sides, axis=1)
    along = sides / size[:, None]
    x = along[int(np.argmax((np.abs(along @ along.T) > 0.9999) @ size + 1e-3 * size))]
    k = max((k for k, n in enumerate(b.normals) if abs(n @ x) < 0.01), key=b.area, default=None)
    if k is None:
        return np.eye(3)
    z = b.normals[k] - (b.normals[k] @ x) * x
    z = z / np.linalg.norm(z)
    return np.array([x, np.cross(z, x), z])


def _aligned(items: list[Body], axes: np.ndarray, center: np.ndarray) -> list[Body]:
    """The parts in the axes of the piece. The points of the 3D view are rounded, and in a
    sloped piece the faces that touch do not match: here they do."""
    points = np.vstack([b.points for b in items]) @ axes.T - axes @ center
    for k in range(3):
        order = np.argsort(points[:, k])
        level = points[order, k]
        for same in np.split(order, np.flatnonzero(np.diff(level) > MATCH) + 1):
            points[same, k] = round(float(points[same, k].mean()), 4)
    out, at = [], 0
    for b in items:
        out.append(Body(b.name, points[at:at + len(b.points)], b.faces))
        at += len(b.points)
    return out


def _crossed(b: Body, h: Hole) -> float:
    """Length of the axis of a hole inside a part."""
    p, normals = b.triangles
    way = h.end - h.start
    e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    q = np.cross(way, e2)
    d = np.einsum("ij,ij->i", e1, q)
    ok = np.abs(d) > 1e-9
    d = np.where(ok, d, 1.0)
    t = h.start - p[:, 0]
    u = np.einsum("ij,ij->i", t, q) / d
    r = np.cross(t, e1)
    v = r @ way / d
    at = np.einsum("ij,ij->i", e2, r) / d
    mine = np.flatnonzero(ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
                          & (at > 0) & (at < 1))
    if not len(mine):
        return 0.0
    mine = mine[np.argsort(at[mine])]
    enters = normals[mine] @ way < 0
    at = at[mine]
    size = float(np.linalg.norm(way))
    at = at[np.diff(at, prepend=-1.0) * size > 0.01]  # the diagonal of a face counts once
    if not enters[0]:  # one end is inside
        at = np.insert(at, 0, 0.0)
    if enters[-1]:
        at = np.append(at, 1.0)
    return 0.0 if len(at) % 2 else float((at[1::2] - at[::2]).sum()) * size


def _removed(items: list[Body], h: Hole) -> np.ndarray:
    """Least and most volume that a hole takes out: they differ at an edge."""
    way = h.end - h.start
    u = np.cross(way, np.eye(3)[int(np.argmin(np.abs(way)))])
    u = u / np.linalg.norm(u) * h.width / 2
    v = np.cross(way / np.linalg.norm(way), u)
    lengths = [sum(_crossed(b, Hole(h.start + p, h.end + p, h.width)) for b in items)
               for p in (0 * u, *(np.cos(a) * u + np.sin(a) * v
                                  for a in np.arange(8) * np.pi / 4 + 0.1))]
    area = np.pi / 4 * h.width**2 + max(h.slot - h.width, 0) * h.width
    return area * np.array([min(lengths), max(lengths)])


def _overlap(items: list[Body]) -> float:
    """Most volume that the parts of a piece can have in common."""
    boxes = [(b.points.min(axis=0), b.points.max(axis=0)) for b in items]
    return sum(float(np.prod(np.clip(np.minimum(h, k) - np.maximum(g, j), 0, None)))
               for i, (g, h) in enumerate(boxes) for j, k in boxes[i + 1:])


def _mass(occ, parts: list[tuple[int, int]]) -> float:
    return sum(occ.getMass(d, t) for d, t in parts if d == 3)


def _placed(occ, parts: list[tuple[int, int]], axes: np.ndarray, center: np.ndarray) -> None:
    """From the axes of the piece to those of the connection."""
    turn = axes.T
    angle = float(np.arccos(np.clip((np.trace(turn) - 1) / 2, -1, 1)))
    if angle > 1e-9:
        # the axis is the vector that the turn does not move
        v = np.linalg.svd(turn - np.eye(3))[2][2]
        w = np.cross(v, np.eye(3)[int(np.argmin(np.abs(v)))])
        if np.cross(w, turn @ w) @ v < 0:
            angle = -angle
        occ.rotate(parts, 0, 0, 0, *map(float, v), angle)
    occ.translate(parts, *map(float, center))


def _build(occ, s: Solid) -> list[int]:
    """The volumes of a piece: more than one when its parts do not touch."""
    axes = _frame(s.bodies)
    center = np.vstack([b.points for b in s.bodies]).mean(axis=0)
    items = _aligned(s.bodies, axes, center)
    parts = []
    for b in items:
        tag = _prism(occ, b) or _sloped(occ, b) or _faceted(occ, b)
        corners, _ = b.triangles
        volume = float(np.einsum("ij,ij->", corners[:, 0],
                                 np.cross(corners[:, 1], corners[:, 2]))) / 6
        # a circle has up to 5 % more area than the polygon of the 3D view
        if abs(occ.getMass(3, tag) - abs(volume)) > 0.06 * abs(volume):
            raise StepError(tr("no es un solo sólido"))
        parts.append((3, tag))
    if len(parts) > 1:
        whole = _mass(occ, parts)
        parts = occ.fuse(parts[:1], parts[1:])[0]
        # OpenCASCADE may lose a part without an error: only what overlaps can be missing
        if not whole - _overlap(items) - SAME * whole < _mass(occ, parts) < (1 + SAME) * whole:
            raise StepError(tr("sus partes no se unieron"))
    low = np.min([b.points.min(axis=0) for b in items], axis=0)
    high = np.max([b.points.max(axis=0) for b in items], axis=0)
    holes = [Hole(axes @ (h.start - center), axes @ (h.end - center), h.width, h.slot,
                  None if h.along is None else axes @ h.along) for h in s.holes]
    holes = [h for h in holes if _near(h, low, high)]
    if holes:
        whole = _mass(occ, parts)
        parts = occ.cut(parts, [t for h in holes for t in _hole(occ, h)])[0]
        # OpenCASCADE may leave a hole out without an error
        least, most = sum(_removed(items, h) for h in holes)
        if not 0.97 * least - 1 < whole - _mass(occ, parts) < 1.03 * most + 1:
            raise StepError(tr("no se cortaron todos sus agujeros"))
    _placed(occ, parts, axes, center)
    return [t for d, t in parts if d == 3]


def _text(value: str) -> str:
    """A string of a STEP file."""
    out = ""
    for part in re.findall(r"[ -~]+|[^ -~]+", value):
        out += (part.replace("\\", "\\\\").replace("'", "''") if part[0] <= "~" and part.isascii()
                else "\\X2\\" + part.encode("utf-16-be").hex().upper() + "\\X0\\")
    return f"'{out}'"


def _named(text: str, title: str, names: list[str]) -> str:
    """The file with the names of the pieces, which Gmsh does not write."""
    def product(m: re.Match) -> str:
        k = m[1]
        name = _text(title if k is None and len(names) > 1 else names[int(k or 1) - 1])
        return f"PRODUCT({name},{name},"

    text = re.sub(r"PRODUCT\('Open CASCADE STEP translator [\d.]+ \d+(?:\.(\d+))?',"
                  r"\s*'[^']*',", product, text)
    # the numbers go on from one file to the next
    first = min(map(int, re.findall(r"NEXT_ASSEMBLY_USAGE_OCCURRENCE\('(\d+)'", text)), default=1)
    text = re.sub(r"(NEXT_ASSEMBLY_USAGE_OCCURRENCE\()'(\d+)',\s*'[^']*',",
                  lambda m: f"{m[1]}'{m[2]}',{_text(names[int(m[2]) - first])},", text)
    return re.sub(r"FILE_NAME\('[^']*',('[^']*'),\(.*?\),\(.*?\),",
                  lambda m: f"FILE_NAME({_text(title)},{m[1]},(''),(''),", text, count=1,
                  flags=re.DOTALL)


def _numbered(names: list[str]) -> list[str]:
    """Equal pieces with a number: «P1 Cartela (2)»."""
    many, seen = Counter(names), Counter()
    out = []
    for n in names:
        seen[n] += 1
        out.append(f"{n} ({seen[n]})" if many[n] > 1 else n)
    return out


@_gmsh_locked
def write(model: Model, path: str | Path) -> dict[str, float]:
    """Write the pieces and return the volume of each one [mm³]; :class:`StepError` when the
    file, read again, does not have the same ones."""
    import gmsh

    path = Path(path)
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.option.setNumber("General.Verbosity", 1)
        gmsh.model.add("step")
        occ = gmsh.model.occ
        names, tags = [], []
        for s in sorted(model.solids, key=lambda s: s.around):
            try:
                mine = _build(occ, s)
                if s.around and tags:
                    mine = [t for d, t in occ.cut([(3, t) for t in mine], [(3, t) for t in tags],
                                                  removeTool=False)[0] if d == 3]
            except Exception as exc:
                raise StepError(tr("no se pudo formar «{p}»: {e}", p=s.name,
                                   e=str(exc).split("\n")[0])) from exc
            if not mine:
                raise StepError(tr("no se pudo formar «{p}»: {e}", p=s.name, e="0 mm³"))
            names += [s.name] * len(mine)
            tags += mine
        occ.remove([(2, t) for _, t in occ.getEntities(2)])  # only the solids stay
        occ.synchronize()
        order = np.argsort(tags)
        names = _numbered([names[i] for i in order])
        volumes = [occ.getMass(3, tags[i]) for i in order]
        temporary = path.with_name(path.name + ".tmp.step")
        try:
            gmsh.write(str(temporary))
            text = temporary.read_text(encoding="utf-8")
            temporary.write_text(_named(text, model.name, names), encoding="ascii")
            again = _read(gmsh, temporary)
            if len(again) != len(names) or any(
                    not m.endswith(n) or abs(v - w) > SAME * abs(v) for n, v, (m, w) in zip(
                        names, volumes, again, strict=True)):
                raise StepError(tr("el archivo leído de nuevo no tiene las mismas piezas"))
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
        return dict(zip(names, volumes, strict=True))
    finally:
        gmsh.finalize()


def _read(gmsh, path: Path) -> list[tuple[str, float]]:
    gmsh.model.add("read")
    occ = gmsh.model.occ
    found = [t for d, t in occ.importShapes(str(path)) if d == 3]
    occ.synchronize()
    # some pieces come with their name twice
    return [(re.sub(r"^(.*?/)?(.+)/\2$", r"\1\2",
                    gmsh.model.getEntityName(3, t).removeprefix("Shapes/")), occ.getMass(3, t))
            for t in found]


@_gmsh_locked
def read(path: str | Path) -> list[tuple[str, float]]:
    """Name («connection/piece») and volume [mm³] of the solids of a STEP file."""
    import gmsh

    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        return _read(gmsh, Path(path))
    finally:
        gmsh.finalize()


# ------------------------------------------------------------------ files
def file_name(name: str) -> str:
    """«PB-1.step», without the characters that a file cannot have."""
    return (re.sub(r"[^\w.-]+", "_", name).strip("_.") or "conexion") + ".step"


def export(data: dict[str, Any], chosen: Iterable[int], folder: str | Path,
           progress: Callable[[int, str], bool] | None = None) -> Solids:
    """Write a STEP file for each connection of ``chosen`` in ``folder``. ``progress``
    receives how many are done and the name of the next one, and stops the work when it
    returns False."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = Solids()
    used: set[str] = set()
    for done, index in enumerate(chosen):
        name = drawings.name_of(data, index)
        if progress is not None and not progress(done, name):
            break
        try:
            model = solids_of(data, index)
            model.name = model.name or name
            file = file_name(name or model.name)
            for k in range(2, 1000):  # two connections with the same name
                if file.lower() not in used:
                    break
                file = file_name(f"{name or model.name}_{k}")
            pieces = write(model, folder / file)
        except OSError:
            raise
        except Exception as exc:  # the others still go out
            out.failed[index] = str(exc).split("\n")[0] or type(exc).__name__
            continue
        used.add(file.lower())
        out.files[index] = folder / file
        out.pieces[index] = len(pieces)
        out.pending[index] = model.pending
    return out
