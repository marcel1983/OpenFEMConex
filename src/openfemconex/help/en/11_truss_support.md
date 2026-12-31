# Truss support on an HSS or W column

The **truss support** joins the end of a roof truss to a rectangular HSS column with
two bolted plates: the truss members (chords, diagonal and vertical) are welded to the
**truss plate**, which is bolted to the **column plate**, welded to the face of the
HSS. Between the bolt rows, triangular **stiffeners** carry the tension of each bolt
to the sidewalls of the column. It is the truss support connection of Part 13 of the
AISC Manual.

With a **W column** (also HP, M or S) there is no column plate and no stiffeners: the
truss plate is bolted directly to the flange of the W, which works as the column plate
(prying, bearing and tearout), and the web takes the compression and the tension of
the bolt rows (web local yielding and crippling, §J10.2 and §J10.3, as for the end
plate). It is another type in the Add connection dialog; an HSS support becomes a W
one, and back, by changing the column shape alone.

Everything is editable: the section and steel of each member (double angles, HSS, T
or any other shape of the catalogue), its angle and work point, both plates, the
bolts, the stiffeners and the column. The analytic checks are those of the OpenConex
engine (module `openconex.connections.truss.support`), which OpenFEMConex calls with
the project data (module `openfemconex.truss_project`). Standards: AISC 360-22
Chapters J and K; AISC Manual 16th ed., Parts 7 (bolt groups), 9 (prying action) and
13. The combinations ticked in Loads are also solved with a CalculiX finite element
model (module `openfemconex.truss_fem`, section *CalculiX model*). The sketches of
this topic are the program's own drawings.

## How the force travels

![Forces in the truss support](img/en/armadura_fuerzas.png)

Each member delivers six forces at its work point, in its own axes: N axial (tension
positive), V<sub>z</sub> and M<sub>y</sub> in the plane of the truss, V<sub>y</sub>
and M<sub>z</sub> out of it, and M<sub>x</sub> torsion. The program adds them at the
centre of the bolt group: N (tension towards the truss), vertical V, out-of-plane H,
in-plane M (positive with tension at the top), out-of-plane M and torsion.

- **Bolts.** The tension of each row comes from the elastic neutral axis of the group
  with the compressed zone of the plate (Manual Part 7): the axis is placed where the
  contact compression and the bolt tensions balance N and M. The shears V and H are
  shared equally, plus the torsion.
- **Plates.** The plate panel around each bolt, between the stiffeners above and
  below, forms a yield-line mechanism; prying is checked with the Part 9 tee of the
  same strength. Without stiffeners the plate is a tee as wide as the pitch.
- **Column.** The contact compression and the bolt tension reach both sidewalls of
  the HSS (§K2.3, which refers to §J10 with t<sub>w</sub> = t). Each stiffener takes
  the tension of a bolt to a sidewall, which may plastify under it.
- **Members.** The end weld of each member takes its N, M<sub>y</sub> and
  M<sub>z</sub> (elastic method); the member is checked for tensile yielding and
  rupture at the end.

## Limit states

| Element | Checks |
|---|---|
| Bolts | Tension, shear, interaction (§J3.7, §J3.8) and slip when slip-critical (§J3.9) |
| Plates | Yield lines between stiffeners, prying, bearing and tearout at the holes (§J3.11) |
| HSS column | Sidewall yielding and crippling (§K2.3, §J10.2, §J10.3, Q<sub>f</sub> from §K1.3), wall plastification under the stiffener (rational analysis, §J3.13) |
| Stiffeners | Welds to the plate and to the wall, local yielding as a transverse plate (Eq. K1-1) |
| Column plate | Flare-bevel groove welds to the HSS corners (Table J2.2) with V and H |
| W column | Flange: prying, bearing and tearout (as the column plate); web: local yielding in compression and in tension (§J10.2) and crippling (§J10.3), with the bearing length of the compression zone or of the rows in tension |
| Members | End weld, tensile yielding and rupture (§J4.1) |

The bolt layout (spacing and edges, §J3.4 to §J3.6) is a block of its own that does
not depend on the loads.

## Data

### Column

Rectangular HSS or W (HP, M, S) of the AISC catalogue and its steel. On an HSS the
plate goes on the face of width B; the sidewalls have the design thickness
t<sub>des</sub>. The column axial force and moment at the joint (Pc and Mc in Loads)
only correct Q<sub>f</sub>: the column as a member is checked in the global analysis.

On a W the truss plate goes on the flange; the bolts must stay within the flange and
the gage clear of the web. *The W column ends at the joint* marks a column end within
its depth d of the bolts (Eq. J10-3 and J10-5, lower strengths). The column plate, the
groove process and the stiffeners are not used and are disabled.

### Plates

Width, thickness and distances from the bolt-group centre to the top and bottom edges
of each plate. The column plate is welded to the corners of the HSS with flare-bevel
groove welds (throat 5/16 R with SMAW, 5/8 R with GMAW or FCAW, R = 2t; Table J2.2);
the weld length is by default the full height of the plate. On the truss plate, c is
the distance from the bolts to the welds of the members.

### Bolts

Diameter, grade and threads; rows at a constant pitch and columns separated by the
gage, outside the HSS. When slip-critical, the slip check is added with the Table J3.1
pretension.

### Stiffeners

Triangular plates above and below each bolt row, on both sides of the column: one leg
welded to the column plate (by default from the plate edge to the wall) and the other
to the HSS sidewall. The leg on the wall governs the wall plastification: give the
dimension of the drawing.

### Truss members

One page per member (top chord, bottom chord, diagonal and vertical), each switched on
or off. Section and steel, angle above the horizontal (positive upwards, from the
column towards the truss), height of the work point above the bolt-group centre and
its distance to the plate, fillet size and total length of the end weld, modulus of
the welds for M<sub>y</sub> (empty: two lines of half the length separated by the
depth of the section) and the shear lag factor U.

## Loads and report

Service load cases with the forces of each member in its axes, as the truss analysis
gives them (columns CS, CI, D and MO), and the column Pc and Mc; the ASCE 7 LRFD or
ASD combinations are generated from their types and can be edited. **Analysis ›
Solve** computes every combination and solves the ticked ones with CalculiX. The
report has the data sheet, the data, the finite element model, the bolt layout, the
loads and, for each combination, first the results of the CalculiX model (table,
figures and checks with its demands) and then the analytic checks with their trace;
at the end, the common closing: summary, recommendations, installation requirements
and scope.

## CalculiX model

The model follows the load path of the analytic design, with only the joint:

- **Column**: the four walls of the HSS (one C3D8I hexahedron through the wall), one
  width B above and below the column plate; beyond B/4 from the plate the column is
  elastic (the column is checked in the global analysis). Bottom end fixed, top end
  guided: it only moves along the column, where P<sub>c</sub> is applied. The moment
  M<sub>c</sub> is not applied in the model.
- **Column plate**: bearing on the HSS wall (frictionless node-to-surface contact) and
  welded to both corners (stiff springs).
- **Stiffeners**: horizontal triangles welded to the plate and to the sidewall (stiff
  springs on both legs). An end stiffener that would fall off the plate goes at its
  edge.
- **Truss plate**: bearing on the column plate (the same contact).
  The plates separate where tension opens them; the contact is released in two final
  steps, with the whole load in place.
- **Bolts**: a spring along the bolt (E·A<sub>b</sub>/L, snug tight without
  pretension, as the strength models of Part 9: the tension already includes prying)
  and two shear springs (first stiffness of the Part 7 law) between the steel of
  the two plates under the head and the nut, around their holes.
- **Members**: rigid bodies over their footprint on the face of the truss plate,
  loaded at their work point with the same forces as the analytic resultant.

With a **W column** the flanges and the web are one body (one hexahedron through each
thickness), the truss plate bears on the flange with the same contact and the bolts go
through it; there is no column plate, no stiffeners and no column welds.

With the demands of the model the program checks the bolt with the largest tension
(tension with prying and shear, §J3.7), the bolt shear, the welds of the stiffeners to
the wall and to the plate (directional strength, §J2.4) and the plastic strain of the
HSS wall, the plates and the stiffeners (5 % limit). The model does not assume rigid
plates: the force of each chord reaches the nearest bolt rows, so the bolt with the
largest tension can be well above the one of the elastic distribution of the analytic
design.

**Moment-rotation curve** (optional, *Moment-rotation curve of the support* in
Identification): one more model, with the forces of a combination (the chosen one, or
the one with the largest moment at the bolt-group centre) growing in proportion up to
1.5 times the inverse of its largest analytic ratio (between 3 and 10 times). The
rotation is that of the truss plate relative to the column between the outer bolt
rows, measured against the opposite face of the column (without its bending); the
moment, that of the resultant at the bolt-group centre. The report gives the rotation
under the combination, the secant stiffness K<sub>s</sub> = M/θ, which is the
rotational spring of the support for the truss model, the initial stiffness and the
load factor the joint reaches: where the bolt with the largest tension reaches
F<sub>nt</sub>A<sub>b</sub> (the bolts keep their linear law: the rupture is marked,
not modelled) or where the model stops because the joint yields. It doubles the
solution time, so it is off by default.
