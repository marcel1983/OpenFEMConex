# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""English texts of the sections by their own sizes in the connections of the catalogue."""

from __future__ import annotations

__all__ = ["EN"]

EN: dict[str, str] = {
    "Medidas propias…": "Own sizes…",
    "Sección con medidas propias": "Section by its own sizes",
    "Sección con medidas propias, que no está en el catálogo AISC":
        "Section by its own sizes, not in the AISC catalogue",
    "Ala a": "Leg a",
    "Ala b": "Leg b",
    "Escriba todas las medidas, con su unidad.": "Type every size, with its unit.",
    "Esas medidas no forman una sección: revise los espesores.":
        "These sizes do not make a section: check the thicknesses.",
    "Revise también el acero: A992 es de perfiles laminados. Para placas, por ejemplo, ASTM A572 "
    "Gr. 50.":
        "Check the steel too: A992 is for rolled shapes. For plates, for example, ASTM A572 "
        "Gr. 50.",
    "Desde el talón, por fuera. En un ángulo simple el orden no importa: el ala larga va primero. "
    "En uno doble, las alas a van espalda con espalda":
        "From the heel, outside. In a single angle the order does not matter: the long leg goes "
        "first. In a double one, the legs a go back to back",
    "esas medidas no forman una sección. Revise los espesores y el orden de los números":
        "these sizes do not make a section. Check the thicknesses and the order of the numbers",
    "una I de alas distintas o un cajón de placas solo se puede usar en un nudo libre":
        "an I with different flanges or a box of plates can only be used in a free joint",
    "el alma de la viga {name} es demasiado esbelta: h/t_w = {h} pasa de {most}, el límite de "
    "AISC 360-22 §F13.2 para un alma sin atiezadores":
        "the web of the beam {name} is too slender: h/t_w = {h} is over {most}, the limit of "
        "AISC 360-22 §F13.2 for a web without stiffeners",
    "{grade} es un acero de perfiles laminados y AISC 341 no da su R_y ni su R_t para placas: "
    "elija para la I armada un acero de placas, como ASTM A572 Gr. 50, o escriba los valores en "
    "los datos sísmicos":
        "{grade} is a steel of rolled shapes and AISC 341 does not give its R_y or R_t for "
        "plates: choose a steel of plates for the built-up I, such as ASTM A572 Gr. 50, or type "
        "the values in the seismic data",
    "Secciones con medidas propias ({labels}): compruebe el material y las dimensiones en obra. "
    "Sus propiedades se calculan sin los filetes de laminación.":
        "Sections by their own sizes ({labels}): check the material and the dimensions on site. "
        "Their properties are computed without the fillets of rolled shapes.",
    "Alma esbelta en {names}: su resistencia a flexión y a cortante baja por pandeo. Calcule la "
    "barra completa aparte (AISC 360-22 §F5 y §G2). Sin atiezadores, h/t_w no puede pasar de 260 "
    "ni de 0.40 E/F_y (§F13.2).":
        "Slender web in {names}: buckling lowers its flexural and shear strength. Check the whole "
        "member separately (AISC 360-22 §F5 and §G2). Without stiffeners, h/t_w cannot be over "
        "260 or 0.40 E/F_y (§F13.2).",
    "I armada: las soldaduras entre las alas y el alma se diseñan aparte, para el flujo de "
    "cortante y para las fuerzas concentradas de la conexión. En el modelo las placas están "
    "unidas en todo su largo, y k es el espesor del ala: deje además libre el cordón de esas "
    "soldaduras al colocar placas, ángulos y pernos.":
        "Built-up I: the welds between the flanges and the web are designed separately, for the "
        "shear flow and for the concentrated forces of the connection. In the model the plates "
        "are joined along their whole length, and k is the thickness of the flange: also keep "
        "plates, angles and bolts clear of those welds.",
    "I armada en una conexión precalificada: AISC 358-22 §2.3 pide además requisitos de las "
    "placas y de la soldadura entre el alma y las alas cerca de la columna, que el programa no "
    "comprueba. R_y y R_t son los de placas (AISC 341-22, Tabla A3.2).":
        "Built-up I in a prequalified connection: AISC 358-22 §2.3 also has requirements for the "
        "plates and for the weld between web and flanges near the column, which the program does "
        "not check. R_y and R_t are those of plates (AISC 341-22, Table A3.2).",
}
