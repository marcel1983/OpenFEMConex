# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""English texts of the free joint."""

from __future__ import annotations

__all__ = ["FREE_JOINT"]

FREE_JOINT: dict[str, str] = {
    " en {s} s. Deformación plástica máxima {e} %.": " in {s} s. Largest plastic strain {e} %.",
    "<b>Barra</b>": "<b>Member</b>",
    "<b>Lo que llega al nudo</b> (ejes del nudo)":
        "<b>What reaches the node</b> (axes of the joint)",
    "A la cara de": "To the face of",
    "Alto (en v)": "Height (along v)",
    "Ancho (en u)": "Width (along u)",
    "Apoya en": "Bears on",
    "Articulados": "Pinned",
    "Aviso: las cargas dadas para la barra que sostiene el nudo no cierran el equilibrio en "
    "{names}. El modelo usa las de las demás barras.":
        "Warning: the loads given for the member that holds the joint do not balance the others in "
        "{names}. The model uses those of the other members.",
    "Barra que se corta": "Member to cut",
    "Barras que llegan al nudo. Al menos una lo sostiene.":
        "Members that meet at the node. At least one holds the joint.",
    "Bordes": "Edges",
    "CalculiX no alcanzó toda la carga en alguna combinación.":
        "CalculiX did not reach the full load in some combination.",
    "Cateto": "Leg",
    "Centro: x": "Centre: x",
    "Centro: y": "Centre: y",
    "Centro: z": "Centre: z",
    "Cierra": "Balanced",
    "Columnas (en u)": "Columns (along u)",
    "Con 0 el alma queda en un plano vertical": "With 0 the web is in a vertical plane",
    "Contorno por vértices": "Outline by its corners",
    "Cortar con": "Cut with",
    "Corte": "Cut",
    "Corte en el perno": "Bolt shear",
    "Cortes, placas, pernos y soldaduras, en orden": "Cuts, plates, bolts and welds, in order",
    "Cómo se describe un nudo con barras y operaciones (F1 en un campo abre su sección)":
        "How to describe a joint with members and operations (F1 in a field opens its section)",
    "De u hacia v": "From u towards v",
    "Del eje de la barra al borde inferior": "From the axis of the member to the bottom edge",
    "Del eje de la barra al borde superior": "From the axis of the member to the top edge",
    "Del eje de la barra al nudo": "From the axis of the member to the node",
    "Desde el eje x del nudo hacia el eje y": "From the x axis of the joint towards the y axis",
    "Dirección de lo que queda": "Direction of what remains",
    "Dirección en planta (°)": "Direction in plan (°)",
    "Distancia, a lo largo de la barra, de la sección donde se dan sus fuerzas. Vacío: en el "
    "nudo":
        "Distance along the member to the section where its forces are given. Empty: at the "
        "node",
    "Dos o más, paralelas y en contacto": "Two or more, parallel and in contact",
    "Resuelto con CalculiX, todavía sin verificaciones de la norma: el resultado no dice "
    "si cumple.":
        "Solved with CalculiX, without checks of the code yet: the result does not tell whether it "
        "is adequate.",
    "Eje u": "Axis u",
    "Eje v": "Axis v",
    "El modelo CalculiX no se resolvió: {error}": "The CalculiX model was not solved: {error}",
    "El nombre no puede estar vacío, repetirse ni llevar puntos.":
        "The name cannot be empty, repeated or have full stops.",
    "El nudo: x e y horizontales, z hacia arriba. Una barra: x a lo largo, alejándose del nudo; z "
    "en el plano de su alma":
        "The joint: x and y horizontal, z up. A member: x along it, away from the node; z in the "
        "plane of its web",
    "El otro": "The other one",
    "Empotrados": "Fixed",
    "En las otras direcciones el extremo de la barra queda sujeto, como lo sujeta el resto de la "
    "estructura":
        "In the other directions the end of the member is held, as the rest of the structure holds "
        "it",
    "En orden, alrededor de la placa": "In order, around the plate",
    "Excentricidad en y": "Eccentricity along y",
    "Excentricidad en z": "Eccentricity along z",
    "Filas (en v)": "Rows (along v)",
    "Forma": "Shape",
    "Fuerza en cada perno y soldadura, y deformación plástica de cada pieza":
        "Force on each bolt and weld, and plastic strain of each piece",
    "Fuerza máxima en un filete": "Largest force on a fillet",
    "Fuerzas de servicio de cada barra, en sus propios ejes y en la sección que se da en sus "
    "datos: N positiva en tracción, Vy y Vz a lo largo de sus ejes y y z, Mx, My y Mz alrededor de "
    "ellos, tal como actúan sobre el extremo de la barra. Un número sin unidad se toma en las "
    "unidades del proyecto.":
        "Service forces of each member, in its own axes and at the section given in its data: N "
        "positive in tension, Vy and Vz along its y and z axes, Mx, My and Mz about its axes, as "
        "they act on the end of the member. A number without a unit takes those of the project.",
    "Fuerzas que trae": "Forces that it brings",
    "Giro en su plano (°)": "Turn in its plane (°)",
    "Giro sobre su eje (°)": "Turn about its axis (°)",
    "Holgura": "Gap",
    "La barra se corta contra la placa": "The member is cut to the plate",
    "La cara de cada pieza marcada recorta la placa":
        "The face of each ticked piece cuts the plate",
    "La cara de una pieza": "The face of a piece",
    "Lados": "Sides",
    "Largo al otro lado": "Length on the other side",
    "Largo desde el nudo": "Length from the node",
    "Las cargas no están en equilibrio en {names}: revise Cargas.":
        "The loads are not in equilibrium in {names}: review Loads.",
    "Los rigidizadores van en la barra que sostiene el nudo: revise sus datos.":
        "The stiffeners go in the member that holds the joint: review its data.",
    "Medida en los ejes de": "Measured in the axes of",
    "Ninguna combinación marcada tiene cargas.": "No ticked combination has loads.",
    "No cierra": "Not balanced",
    "Nudo": "Joint",
    "Nudo armado por piezas: barras W en cualquier dirección, y cortes, placas, pernos y "
    "soldaduras en el orden que se elija. Modelo CalculiX del nudo completo. Todavía sin "
    "verificaciones de la norma ni reporte: para una conexión que esté en esta lista conviene "
    "usar su tipo.":
        "Joint built from pieces: W members in any direction, and cuts, plates, bolts and welds in "
        "the order you choose. CalculiX model of the whole joint. No checks of the code or report "
        "yet: for a connection that is in this list, better use its type.",
    "Nudo libre": "Free joint",
    "Nudo libre: {n} piezas": "Free joint: {n} pieces",
    "Operaciones": "Operations",
    "Orientación": "Orientation",
    "Otra dirección": "Another direction",
    "Par de rigidizadores": "Pair of stiffeners",
    "Pendiente (°)": "Slope (°)",
    "Penetración completa": "Complete penetration",
    "Perfil W": "W shape",
    "Perfil, dirección, giro y excentricidad de cada barra":
        "Shape, direction, turn and eccentricity of each member",
    "Perpendicular al plano: tres números separados por comas, en ejes del nudo":
        "Square to the plane: three numbers separated by commas, in the axes of the joint",
    "Pieza que se suelda por su borde": "Piece welded by its edge",
    "Piezas que une": "Pieces that they join",
    "Plano que contiene la placa o la retícula de pernos: sus ejes u y v son, en ese orden, los "
    "dos que lo nombran":
        "Plane of the plate or of the grid of bolts: its u and v axes are, in that order, the two "
        "that name it",
    "Plano x-y": "x-y plane",
    "Plano x-z": "x-z plane",
    "Plano y-z": "y-z plane",
    "Por ejemplo: NL-1, nudo eje C-4": "For example: NL-1, joint at axis C-4",
    "Posiciones": "Positions",
    "Posición de cada perno": "Position of each bolt",
    "Punto del plano: x": "Point of the plane: x",
    "Punto del plano: y": "Point of the plane: y",
    "Punto del plano: z": "Point of the plane: z",
    "Queda el lado del extremo lejano de la barra": "The side of the far end of the member remains",
    "Recortar con": "Cut with the face of",
    "Rectángulo": "Rectangle",
    "Resuelto con CalculiX. Todavía sin verificaciones de la norma: estos resultados no dicen si "
    "el nudo cumple.":
        "Solved with CalculiX. No checks of the code yet: these results do not tell whether the "
        "joint is adequate.",
    "Resuelve con CalculiX las combinaciones marcadas en Cargas. Todavía no hace verificaciones "
    "de la norma":
        "Solves with CalculiX the combinations ticked in Loads. It makes no checks of the code yet",
    "Retícula": "Grid",
    "Se hacen en este orden: cada una puede usar las piezas de las anteriores.":
        "They are done in this order: each one can use the pieces of those before it.",
    "Sección de las cargas, desde el nudo": "Section of the loads, from the node",
    "Separación entre columnas": "Spacing of the columns",
    "Separación entre filas": "Spacing of the rows",
    "Sigue al otro lado del nudo": "It goes past the node",
    "Sobre la horizontal; 90 es una columna hacia arriba":
        "Above the horizontal; 90 is a column going up",
    "Sostiene el nudo": "Holds the joint",
    "Sus extremos son los apoyos del modelo; las demás barras traen las fuerzas":
        "Its ends are the supports of the model; the other members bring the forces",
    "Tabla": "Table",
    "Tracción en el perno": "Bolt tension",
    "Tres números separados por comas": "Three numbers separated by commas",
    "Un plano": "A plane",
    "Uno": "One",
    "Vacío: el mismo": "Empty: the same",
    "Vacío: estándar (AISC 360-22, Tabla J3.3)": "Empty: standard (AISC 360-22 Table J3.3)",
    "Vacío: todos los que tocan la otra pieza. O sus números separados por comas, contados desde "
    "el primer vértice":
        "Empty: all those that touch the other piece. Or their numbers separated by commas, "
        "counted from the first corner",
    "Vacío: tres veces la mayor dimensión del perfil":
        "Empty: three times the largest size of the shape",
    "Vértices": "Corners",
    "ala +z": "+z flange",
    "ala −z": "−z flange",
    "resuelta, sin verificar": "solved, not checked",
    "sostiene el nudo": "holds the joint",
    "sostiene el nudo: solo para comprobar el equilibrio":
        "holds the joint: only to check the equilibrium",
}
