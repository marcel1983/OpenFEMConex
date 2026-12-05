# Beam and column splices

A **splice** joins two pieces of one member so that they work as one: two
pieces of a beam along its span, or the column of one storey on the column
below. This version has the **bolted splices with splice plates**; the welded
ones (complete or partial joint penetration, fillet-welded plates), the
end-plate splice, the butt plate between columns, the CalculiX model and the
seismic requirements of AISC 341 come in the next versions.

The analytic checks are those of the OpenConex engine (module
`openconex.connections.splice`), which OpenFEMConex calls with the project data
(module `openfemconex.splice_project`). Standards: AISC 360-22 Chapter J and
§F13.1; AISC Manual 16th ed., Parts 7 (bolt groups), 11 (moment splices) and 14
(column splices). The sketches of this topic are the program's own drawings.

## Configurations

| Type | Flange | Web | Details |
|---|---|---|---|
| Bolted beam splice | Outer plate and, optionally, two inner plates (bolts in double shear) | Two plates, one on each side of the web | Gap between the beam ends |
| Bolted column splice | Outer plate on each flange | Optional, for the strong-axis shear | Fillers if the depths differ; finished ends or not |

Pick it in **Project › Add connection** from the isometric icons. Each splice
has its own data, loads, checks and report, like the other connections of the
project.

## How the force travels

![Forces in a beam splice](img/en/empalme_viga_fuerzas.png)

In a beam the moment becomes a couple of forces in the flanges,
T, C = M/d ∓ P·A<sub>f</sub>/A: the axial force P (positive in compression) is
shared by the flanges and the web in proportion to their areas. Each flange
passes its force to the splice plate through the bolts, and the plate carries
it to the other piece. The web takes the shear V and its share of the axial
force; the bolt group on one side is eccentric to the splice centreline
(distance e) and is solved by the instantaneous centre of rotation (Manual,
Part 7). The program does not share moment to the web.

![Forces in a column splice](img/en/empalme_columna_fuerzas.png)

In a column the compression passes directly from one piece to the other when the
ends are finished; the plates take only the net tension the moment produces in a
flange, T = M/d − P·A<sub>f</sub>/A (or M/d + |P|/2 with net tension in the
column). The weak-axis shear Vw is taken by the flange bolts; the strong-axis
shear by the web plates, if any.

### Finished ends

With the ends finished or cut square for bearing (§J1.4 and §M2.6), the bearing
of the flanges and web of one column on the other is checked (§J7,
R<sub>n</sub> = 1.8 F<sub>y</sub> A<sub>pb</sub>) over the area where they
overlap. If the flanges do not overlap (very different depths) the bearing
strength is zero: use a butt plate (next version) or untick the option. Without
finished ends the plates also carry the compression and are checked as short
columns over the gap with K = 0.65.

### Fillers

If the upper column is shallower, the fillers make up half the difference at
each flange. With fillers over 1/4 in the shear strength of the bolts through
them is reduced by 1 − 0.4(t − 0.25) ≥ 0.85 (t in in.) and the filler is limited
to 3/4 in (§J5.2), unless it is extended beyond the plate and developed with
additional bolts (box *Fillers extended and developed*).

## Limit states

| Element | Check | Reference |
|---|---|---|
| Flange bolts | Shear (with the filler factor), bearing and tearout | §J3.6, §J3.11, §J5.2 |
| Flange plates | Tensile yielding and rupture (A<sub>e</sub> ≤ 0.85 A<sub>g</sub>), block shear, compression | §J4.1, §J4.3, §J4.4 |
| Member flanges | Block shear; for beams, flexural rupture at the holes | §J4.3, §F13.1 |
| Web bolts | Eccentric group (instantaneous centre) | Manual, Part 7 |
| Web plates | Shear, block shear, flexure at the bolt line, tension, fit between the fillets | §J4.2, §J4.3, §J4.5 |
| Column ends | Bearing of flanges and web | §J7, §J1.4 |
| Fillers | Largest thickness when not developed | §J5.2 |

## Bolt layout

Before the combinations, the block **Disposición de pernos** checks the minimum
(§J3.3, 2⅔ d) and maximum (§J3.5) spacing of the flange and web bolts, and their
minimum (§J3.4, Table J3.4) and maximum distances to the edges of the plates and
to the member end. A bolt outside these limits is a layout **error**: it shows
in red in the table, in the project tree and in the report, even if the
strengths pass.

![Dimensions of the flange plates](img/en/empalme_cotas.png)

## Loads and report

In **Loads** write the service load cases at the splice section (strong-axis V
and M, P positive in compression and, for columns, the weak-axis shear Vw); the
ASCE 7 combinations in LRFD or ASD are generated from their types and can be
edited or added. **Analysis › Solve** computes every combination and the bolt
layout. The report (HTML, PDF or Word) has the data, the 3D view, the force
sketch, the bolt layout, the loads, the checks with their calculation trace, the
summary, the recommendations, the installation requirements and the scope.

## Data

### Members

Beam: W, M, S or HP shape of the AISC catalogue and its steel; both pieces have
the same shape. Column: upper and lower shapes and their steel. The **gap**
between the ends is 1/2 in for beams when left empty, and 0 for columns.

### Flange plates

Steel of the plates, width and thickness of the outer plate and, for beams,
width and thickness of each inner plate (empty: none). Bolt rows on each side of
the splice (two bolts per row at the gage g), pitch s between rows, distance
lev,m from the member end to the first row and lev,p from the last row to the
plate end.

### Web plates

Height and thickness of each plate (one on each side of the web), bolts per line
and vertical pitch, lines on each side of the splice and their spacing,
distances from the member end to the first line and from the last line to the
plate end. The bolts are centred on the plate height. For columns they are
optional (box *Has web plates*).

### Bolts

Diameter, ASTM F3125 grade and whether the threads are included (N) or excluded
(X) from the shear plane, separately for the flanges and the web. Standard
holes.
