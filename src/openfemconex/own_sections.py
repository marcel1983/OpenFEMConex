# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Sections by their own sizes in the connections of the catalogue.

A label such as ``PL600X200X20X12`` takes the place of a shape of AISC in the data of any
connection; :mod:`openconex.core.own_shapes` reads it and computes its properties. Here are its
names in the interface, the messages when it does not fit and what the report says about it.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from openconex.core.materials import E_STEEL
from openconex.core.model import IShape
from openconex.core.own_shapes import OWN, own_label, own_sizes
from openconex.core.shapes import Section, aisc_shapes

from openfemconex.i18n import tr

__all__ = ["I_TYPES", "NAMES", "SIZES", "TIPS", "check_web", "is_i", "kind_of", "kinds_for",
           "normal", "notes", "own_like", "plate_steel", "rolled_steel", "used", "why"]

I_TYPES = ("W", "M", "S", "HP")
"""Types of the AISC catalogue that are I shapes; a built-up one counts as W."""
NAMES = {"I": "I armada, alas iguales", "I2": "I armada, alas distintas", "BOX": "Cajón de placas",
         "RHS": "Tubo rectangular", "SHS": "Tubo cuadrado", "CHS": "Tubo redondo",
         "U": "Canal", "L": "Ángulo", "2L": "Ángulo doble", "T": "T"}
SIZES = {
    "d": "Altura d", "b": "Ancho b", "f": "Ancho de las alas b_f", "tf": "Espesor de las alas t_f",
    "tw": "Espesor del alma t_w", "bt": "Ancho del ala +z, b_1", "tt": "Espesor del ala +z, t_1",
    "bb": "Ancho del ala −z, b_2", "tb": "Espesor del ala −z, t_2",
    "tz": "Espesor de las placas ±z, t_1", "ty": "Espesor de las placas ±y, t_2",
    "D": "Diámetro exterior D", "a": "Lado b", "lz": "Ala en z, a", "ly": "Ala en y, b",
    "t": "Espesor t"}
TIPS = {"d": "Total, por fuera", "b": "Total, por fuera", "a": "Por fuera",
        "t": "El de diseño: en un tubo A500 es 0.93 veces el nominal",
        "lz": "Desde el talón, en el eje z de la barra",
        "ly": "Desde el talón, en el eje y de la barra"}
SLENDER = 137.0
"""h/t_w of a web that is slender in flexure with F_y = 345 MPa (Table B4.1b, case 15)."""
STEEL_OF = {"section": ("grade",), "shape": ("grade",),
            "upper": ("column_grade",), "lower": ("column_grade",)}
"""Key of the steel of a shape, where it is not its own key and ``_grade``."""
ORDER = ("I", "RHS", "SHS", "CHS", "L", "2L", "U", "T")
"""Kinds that the connections of the catalogue take, in the order of the dialog."""


def is_i(row: Section) -> bool:
    return row.type in I_TYPES


def kind_of(label: Any) -> str:
    """``w``, ``hss``, ``pipe`` (any round tube), ``angle``, ``tee``, ``channel`` or
    ``double_angle``; empty for a label that is no section."""
    try:
        row = aisc_shapes().get(str(label or ""))
    except LookupError:
        return ""
    if row.type == "PIPE" or row.type == "HSS" and row.properties.get("OD"):
        return "pipe"
    return {"HSS": "hss", "L": "angle", "2L": "double_angle", "C": "channel", "MC": "channel",
            "WT": "tee", "MT": "tee", "ST": "tee"}.get(row.type, "w" if is_i(row) else "")


def why(label: Any) -> str:
    """What is wrong with a label with sizes that a connection does not take, after a colon;
    empty for any other label."""
    text = str(label or "")
    try:
        found = own_sizes(text)
    except ValueError:
        return ": " + tr("esas medidas no forman una sección. Revise los espesores y el orden de "
                         "los números")
    if found and not OWN[found[0]].type:
        return ": " + tr("una I de alas distintas o un cajón de placas solo se puede usar en un "
                         "nudo libre")
    return ""


def kinds_for(labels: list[str]) -> list[str]:
    """Kinds of own section of a field that offers these ``labels`` of the catalogue."""
    seen = {kind_of(label) for label in _ends(labels)}
    out = {"w": ("I",), "hss": ("RHS", "SHS"), "pipe": ("CHS",), "angle": ("L",),
           "double_angle": ("2L",), "channel": ("U",), "tee": ("T",)}
    kinds = {k for s in seen for k in out.get(s, ())}
    return [k for k in ORDER if k in kinds]


def _ends(labels: list[str]) -> Iterator[str]:
    """One label of each family and of each count of sizes: enough to tell their kinds."""
    seen = set()
    for label in labels:
        name = "2L" if label.startswith("2L") else label.strip("0123456789./-X")
        key = name, label.count("X")
        if key not in seen:
            seen.add(key)
            yield label


def own_like(key: str, label: Any) -> tuple[float, ...]:
    """Sizes [mm] to start a section of its own from another one: those of a shape alike or,
    when it is not alike, the example."""
    own = OWN[key]
    try:
        row = aisc_shapes().get(str(label or ""))
    except LookupError:
        return own.example
    p = row.properties
    alike = {"I": is_i(row), "RHS": bool(p.get("Ht")), "SHS": bool(p.get("Ht")),
             "CHS": bool(p.get("OD"))}.get(key, row.type == own.type)
    if not alike:
        return own.example
    v = {"d": p.get("Ht") or p.get("d"), "b": p.get("B"), "f": p.get("bf"), "tf": p.get("tf"),
         "tw": p.get("tw"), "D": p.get("OD"), "a": max(p.get("Ht") or 0.0, p.get("B") or 0.0),
         "t": p.get("tdes") or p.get("t")}
    if key == "L":
        v.update(lz=max(p["d"] or 0.0, p["b"] or 0.0), ly=min(p["d"] or 0.0, p["b"] or 0.0))
    elif key == "2L":
        v.update(lz=p["d"], ly=p["b"])
    return tuple(float(v[k] or 0.0) for k in own.sizes)


def _labels(data: Any) -> Iterator[tuple[str, str]]:
    """(text, kind of own section) of every label with sizes in the data of a connection."""
    if isinstance(data, Mapping):
        for value in data.values():
            yield from _labels(value)
    elif isinstance(data, (list, tuple)):
        for value in data:
            yield from _labels(value)
    elif isinstance(data, str) and (found := own_sizes(data, check=False)):
        yield data, found[0]


def used(data: Mapping[str, Any]) -> dict[str, str]:
    """Labels with sizes in the data of a connection -> their kind."""
    return dict(_labels(data))


def normal(data: Any) -> Any:
    """The data with every angle of its own sizes written with its long leg first, as in the
    catalogue."""
    if isinstance(data, Mapping):
        return {k: normal(v) for k, v in data.items()}
    if isinstance(data, (list, tuple)):
        return type(data)(normal(v) for v in data)
    if isinstance(data, str) and (found := own_sizes(data, check=False)) and found[0] == "L":
        a, b, t = found[1]
        return own_label("L", (max(a, b), min(a, b), t), data.strip().lower().endswith("in"))
    return data


def plate_steel(data: dict[str, Any], path: tuple[str, ...]) -> None:
    """The steel of the shape at ``path``, just changed: ASTM A992 is only for rolled shapes, so
    one made of plates takes ASTM A572 Gr. 50, of the same F_y and F_u."""
    node: Any = data
    for key in path[:-1]:
        node = node.get(key) or {}
    found = own_sizes(str(node.get(path[-1]) or ""), check=False)
    if found and found[0] in ("I", "T"):
        for key in (f"{path[-1]}_grade", *STEEL_OF.get(path[-1], ())):
            if node.get(key) == "ASTM A992":
                node[key] = "ASTM A572 Gr. 50"


def check_web(beam: IShape) -> None:
    """A beam whose flexure is checked needs a web within AISC 360-22 §F13.2."""
    h, most = (beam.d - 2 * beam.k_des) / beam.tw, min(260.0, 0.40 * E_STEEL / beam.material.Fy)
    if beam.built_up and h > most:
        raise ValueError(tr("el alma de la viga {name} es demasiado esbelta: h/t_w = {h} pasa de "
                            "{most}, el límite de AISC 360-22 §F13.2 para un alma sin atiezadores",
                            name=beam.name, h=f"{h:.0f}", most=f"{most:.0f}"))


def rolled_steel(grade: str) -> str:
    """Message of a built-up I shape of a steel that is only for rolled shapes."""
    return tr("{grade} es un acero de perfiles laminados y AISC 341 no da su R_y ni su R_t para "
              "placas: elija para la I armada un acero de placas, como ASTM A572 Gr. 50, o "
              "escriba los valores en los datos sísmicos", grade=grade)


def notes(data: Mapping[str, Any]) -> list[str]:
    """What the fabrication and the engineer must check of the sections of a connection."""
    found = used(data)
    if not found:
        return []
    out = [tr("Secciones con medidas propias ({labels}): compruebe el material y las dimensiones "
              "en obra. Sus propiedades se calculan sin los filetes de laminación.",
              labels=", ".join(sorted(found)))]
    webs = {k: (s[0] - 2 * s[2]) / s[3] for k, kind in found.items()
            if kind == "I" and (s := (own_sizes(k, check=False) or ("", ()))[1])}
    slender = [f"{k} (h/t_w = {v:.0f})" for k, v in sorted(webs.items()) if v > SLENDER]
    if slender:
        out.append(tr("Alma esbelta en {names}: su resistencia a flexión y a cortante baja por "
                      "pandeo. Calcule la barra completa aparte (AISC 360-22 §F5 y §G2). Sin "
                      "atiezadores, h/t_w no puede pasar de 260 ni de 0.40 E/F_y (§F13.2).",
                      names=", ".join(slender)))
    if webs:
        out.append(tr(
            "I armada: las soldaduras entre las alas y el alma se diseñan aparte, para el flujo "
            "de cortante y para las fuerzas concentradas de la conexión. En el modelo las placas "
            "están unidas en todo su largo, y k es el espesor del ala: deje además libre el "
            "cordón de esas soldaduras al colocar placas, ángulos y pernos."))
        if data.get("type") == "moment_end_plate" and data.get("seismic"):
            out.append(tr(
                "I armada en una conexión precalificada: AISC 358-22 §2.3 pide además requisitos "
                "de las placas y de la soldadura entre el alma y las alas cerca de la columna, "
                "que el programa no comprueba. R_y y R_t son los de placas (AISC 341-22, Tabla "
                "A3.2)."))
    return out
