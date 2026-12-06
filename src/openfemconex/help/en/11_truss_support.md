# Truss support on an HSS column

The **truss support** joins the end of a roof truss to a rectangular HSS column with
two bolted plates: the truss members (chords, diagonal and vertical) are welded to the
**truss plate**, which is bolted to the **column plate**, welded to the face of the
HSS. Between the bolt rows, triangular **stiffeners** carry the tension of each bolt
to the sidewalls of the column. It is the truss support connection of Part 13 of the
AISC Manual.

Everything is editable: the section and steel of each member (double angles, HSS, T
or any other shape of the catalogue), its angle and work point, both plates, the
bolts, the stiffeners and the column. The analytic checks are those of the OpenConex
engine (module `openconex.connections.truss.support`), which OpenFEMConex calls with
the project data (module `openfemconex.truss_project`). Standards: AISC 360-22
Chapters J and K; AISC Manual 16th ed., Parts 7 (bolt groups), 9 (prying action) and
13. The CalculiX finite element model of this type comes in a later phase. The
sketches of this topic are the program's own drawings.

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
| Members | End weld, tensile yielding and rupture (§J4.1) |

The bolt layout (spacing and edges, §J3.3 to §J3.5) is a block of its own that does
not depend on the loads.

## Data

### HSS column

Rectangular HSS of the AISC catalogue and its steel. The plate goes on the face of
width B; the sidewalls have the design thickness t<sub>des</sub>. The column axial
force and moment at the joint (Pc and Mc in Loads) only correct Q<sub>f</sub>: the
column as a member is checked in the global analysis.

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
Solve** computes every combination. The report has the data sheet, the data, the
bolt layout, the loads, the resultant and the checks of each combination with their
trace, and the common closing: summary, recommendations, installation requirements and
scope.
