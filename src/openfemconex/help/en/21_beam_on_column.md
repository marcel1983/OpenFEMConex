# Beam continuous over a column

The **beam continuous over a column** takes a W beam over the top of a W or HSS column
(rectangular, square or round) and supports it on the cap plate of the column, bolted or
welded to the bottom flange of the beam. It is common in roofs with cantilevered and
suspended beams. The Add connection dialog has four types in the *Beam over column* family,
one per configuration.

The checks are those of the OpenConex engine (module
`openconex.connections.beam_on_column.support`), which OpenFEMConex calls with the project
data (module `openfemconex.beam_on_column_project`). Codes: AISC 360-22 (Chapter J and
Appendix 6); AISC Manual 16th ed., Parts 7 to 9; AISC Design Guides 13 (stiffeners) and 24
(HSS connections, §6.1). The diagrams of this topic are our own drawings.

## Configurations

![Configurations of the beam over a column](img/en/vc_configuraciones.png)

| Configuration | Description |
|---|---|
| VC-1 Bolted plate | Plate welded to the column and joined to the bottom flange with four bolts, two on each side of the column. The beam has no stiffeners: the bottom flange needs its own brace. |
| VC-2 With stiffeners | VC-1 with stiffeners on both sides of the web. Full-depth ones hold the top of the column from the top flange. |
| VC-3 Welded | No bolts: the flange is welded to the cap plate along its two edges, or the column is welded directly to the flange. Optional stiffeners. |
| VC-4 Near the beam end | The beam ends near the column axis. The strength of the web and the flange drops (§J10) and the distance from the bolts to the end counts. Optional stiffeners. |

## Lateral restraint

![Lateral restraint at the support](img/en/vc_sujecion.png)

The top of the column is not in a rigid floor: only the beam over it ties it to the structure.
Besides, over an interior support the moment compresses the bottom flange, which tends to
buckle sideways. The support needs two things:

- The **top flange held** at the column, by the deck, a purlin or a strut.
- A restraint at the level of the bottom flange: a **brace to the bottom flange** (a kicker or
  the bottom chord of a joist) or **full-depth stiffeners**, which tie the bottom flange and the
  column to the held top flange.

If either is missing, the support **does not comply**.

The force that the restraint must resist and its stiffness come from Appendix 6 of
AISC 360-22:

- P<sub>br</sub> = 0.01 P<sub>r</sub> (column, §6.2.2) + 0.02 M<sub>r</sub> C<sub>d</sub> /
  h<sub>o</sub> (beam, §6.3.1b).
- β<sub>br</sub> = (1/φ) [8 P<sub>r</sub> / L<sub>br,c</sub> + 10 M<sub>r</sub>
  C<sub>d</sub> / (L<sub>br,b</sub> h<sub>o</sub>)], with φ = 0.75 (Ω = 2.00 in ASD).

M<sub>r</sub> is the moment that compresses the bottom flange. The column part and the beam
part are added because both push the same point, as §6.4(b) does for a beam-column.
L<sub>br,c</sub> and L<sub>br,b</sub> are the actual unbraced lengths. C<sub>d</sub> is 1.0;
use 2.0 if the beam is in double curvature and this restraint is the closest one to the
inflection point (§6.3.1a).

With a **brace**, P<sub>br</sub> and β<sub>br</sub> are compared with its available strength and
its stiffness, which are data. The strength follows the method of the combinations:
φR<sub>n</sub> in LRFD or R<sub>n</sub>/Ω in ASD. The brace is designed apart.

With **full-depth stiffeners** and no brace that complies, P<sub>br</sub> times the beam depth is
a moment across the beam that goes through the stiffeners, their weld to the bottom flange, the
bolts, the plate and the column. The stiffness is that of the stiffeners as a cantilever from
the bottom flange, in series with the bending of the column pinned at its base. When there is a
brace that complies, the joint does not take that moment.

Data of the *Lateral restraint* page: whether the top flange is held, the distance from the
support to the next brace of the bottom flange (L<sub>br</sub> of the beam, the larger of the two
sides), the unbraced length of the column across the beam (L<sub>br</sub> of the column),
C<sub>d</sub> (1.0, or 2.0 at the brace nearest to the inflection point) and the brace with its
strength and stiffness.

## How the force travels

![Load path](img/en/vc_fuerzas.png)

Axes: x along the beam, y across it and z up, with the origin on the bottom face of the beam,
under the web. Side 1 is −x and side 2, +x.

- **Top of the column.** By equilibrium, the column takes the compression V1 + V2 + P, the moment
  M<sub>y</sub> = M1 − M2 + H<sub>x</sub> d/2 in the plane of the beam and M<sub>x</sub> =
  |H<sub>y</sub>| d + |P e| across it. The report shows them in a table.
- **Bolts.** They pivot at the face of the column in compression, as in Example 6.1 of Design
  Guide 24. The elastic neutral axis is not used: it would give less than half of the tension of
  that example. The bolts are checked with prying action on the beam flange and on the plate
  (Manual, Part 9).
- **Beam web.** Over each face of the column, yielding and crippling with a loaded length equal
  to the wall thickness plus five plate thicknesses (§J10.2, §J10.3). Two pairs of stiffeners
  over the faces of an HSS, or over the flanges of a W, take that load.
- **Column.** Only the strip of the face under the beam web works, with a width w =
  2 k<sub>1</sub> + 5 t<sub>f</sub> + 5 t<sub>p</sub>, or the width of the stiffeners that stand
  over it. In a round column the same strip is measured on the circumference. In a W turned 90°
  the strip crosses the web of the column.
- **Moment across the beam.** H<sub>y</sub>, the offset and the lateral restraint bend the
  stiffeners (or the bare web, if there are none) and add tension to two of the bolts.

## Sloped beam

![Sloped beam](img/en/vc_pendiente.png)

The beam can rise or fall along its axis up to 15° (27 %), in any of the four configurations;
the documents call it VC-5. The cap plate follows the beam and the vertical column is cut on a
bevel. The slope is positive when the beam rises toward side 2.

- **Loads.** With *Vertical and horizontal loads*, V1, V2 and P are vertical, H<sub>x</sub> is
  horizontal and the program turns them into the axes of the beam. Without that box, V1, V2 and P are
  perpendicular to the beam and H<sub>x</sub> goes along it, like the member end forces of an
  analysis program. M1 and M2 do not change. The forces are those at the point where the axes of
  the beam and of the column cross.
- **Force along the plate.** A vertical reaction R compresses the plate with R cos θ and leaves
  R sin θ along it. The bolts in shear and the welds take that part even without a horizontal
  load: at 10° it is 17 % of R.
- **Column.** It takes R along its axis, without shear or moment when the load is vertical. Its
  footprint on the plate grows by 1/cos θ; the bolts must lie outside it.
- **Column weld.** On the front and back faces the plate and the wall form angles of 90° − θ and
  90° + θ. The throat of the fillet is that of this skewed T-joint: the one on the open side for an
  HSS and the mean of both sides for a W.
- **Stiffeners.** They are taken as perpendicular to the flanges.

The 3D view, the CalculiX model and its results show the beam with its slope.

## Variable-depth or haunched beam

![Beam of variable depth and beam with a haunch](img/en/vc_variable.png)

The beam may be deeper over the column, in any of the four configurations. Choose it on the *Beam depth*
page:

- **Variable depth (VC-7).** Built-up beam of three plates. The data are the depth over the column, the
  width and thickness of the flanges, the thickness of the web and the angle of each flange on each side.
  The bottom flange rises away from the column; the top one may fall, or go on straight with a slope
  (opposite angles on both sides). The beam of the catalogue is not used.
- **Haunched (VC-8).** The W beam of *Shapes* with a haunch under it, made of a flange plate and a web
  plate. The data are its depth under the beam, its plates and the distance from the column axis to its
  end on each side.

In both, the bottom flange is flat and parallel to the cap plate along a length centered on the column,
which must cover the plate. The angles are limited to 30°.

The section over the column, the deepest one, replaces that of the beam in every check of the support.
It is also checked for:

- **Built-up section.** Bending by elastic theory, with local buckling of slender flanges and webs (§F4,
  §F5), and shear of each web panel (§G2.1).
- **Shear with inclined flanges.** An inclined flange carries part of the shear. The web takes
  V<sub>w</sub> = V + M (tan α<sub>b</sub> + tan α<sub>t</sub>) / h<sub>o</sub>: less under the negative
  moment of an interior support, more when the moment reverses.
- **Breaks of the flange.** Where the flange changes direction, its force |M| / h<sub>o</sub> leaves a part
  along the depth of the web, |M| sin α / h<sub>o</sub>. A compressed flange pulls away from the web; a flange
  in tension pushes on it. The flange and the web take it (§J10.1 to §J10.3), or a pair of stiffeners at
  each break. The same is checked at the end of the haunch and where the top flange breaks over the
  column.
- **Weld of the web to the flanges.** Shear flow with the concentrated forces, and minimum size (Table
  J2.4).

The force at the breaks uses the moment at the column and does not subtract what the web carries, so it is
an upper bound. Lateral-torsional buckling of the variable beam and its sections away from the column are
designed with the member (AISC Design Guide 25); this program does not do it.

The CalculiX model follows the inclined flanges and has the stiffeners at the breaks. It stops before the
end of the haunch and uses the weaker steel of the beam and its plates.

## Limit states

| Element | Checks |
|---|---|
| Lateral restraint | Restraint declared; strength and stiffness of the brace, or stiffness of the stiffeners with the column (Appendix 6) |
| Bolts | Tension, shear, interaction and slip if slip-critical (§J3); bearing and tearout on the plate and the flange (§J3.11) |
| Plate and flange | Prying action on both (Manual, Part 9); flange local bending (§J10.1) |
| Beam web | Yielding in tension and in compression (§J10.2), crippling (§J10.3), compression buckling with a load over the column (§J10.5) and bending across the beam without stiffeners |
| Column | Yielding and crippling of the wall under the plate, bearing of the milled end (§J7) and section under P, M<sub>x</sub> and M<sub>y</sub> |
| Welds | Column to the plate or the beam; plate to the flange (VC-3); minimum size (Table J2.4) |
| Stiffeners | Compression as a column, compression with bending across the beam, bearing, weld to the web and to the bottom flange, minimum width and thickness (§J10.8) |
| Beam | Flexure and shear of the section over the column; rupture of the bottom flange at the holes (§F13.1) |
| Variable-depth or haunched beam | Breaks of the flanges and end of the haunch (§J10.1 to §J10.3), stiffeners at the breaks, weld of the web to the flanges |
| Layout | Bolt spacing and edge distances on the plate and the flange, holes clear of the web fillet, stiffeners inside the flange |

The layout has its own block, which does not depend on the loads. The verdict of each combination
is the worst of all its checks: if one does not comply, the connection does not comply.

## Data

### Shapes

Configuration; W beam and its steel; distance from the column axis to the end of the beam (empty
if the beam goes on at both sides; required in VC-4, with the end on side 2). Column (W, HSS or
PIPE of the AISC catalogue), its orientation (*web along the beam* or *turned 90°*) and its steel
(empty: A992 for W, A500 Gr. C for HSS). Slope of the beam and whether its loads are vertical
(see *Sloped beam*). Offset of the column axis from the beam web and whether
the column end is milled: with a milled end the compression goes by contact; otherwise it goes
through the weld.

### Beam depth

Constant, variable or haunched, with its plates, their steel, the flat length of the bottom flange, the
angles or the length of the haunch, the fillet of the web to the flanges and the stiffeners at the breaks
(see *Variable-depth or haunched beam*).

### Plate and bolts

Length (along the beam), width and thickness of the cap plate, and the steel of the plates and
stiffeners. In VC-3 the plate is optional and is welded to the two edges of the flange. There are
always four bolts: diameter, grade, threads, hole, spacing along the beam and gage across it. The
bolts must lie outside the column along the beam, and the holes clear of the fillet between the
flange and the web. Slip-critical bolts add that check with the pretension of Table J3.1 and a
class A surface.

### Weld

Fillet all around the column (size and electrode) or CJP.

### Stiffeners

Always in VC-2, optional in VC-3 and VC-4. Pairs: two over the faces of the column or one over its
axis. On an HSS, one pair on the axis only restrains the joint; the web and the wall are checked as
if it were not there. On a turned W it is the other way round: the pair on the axis stands over the
web of the column. Width from the web, thickness, corner clip, fillets to the web and to the bottom
flange and whether they are full depth. Without the fillet to the bottom flange, the check of that
weld does not comply when there is a moment across the beam.

## Loads and report

Service load cases, taken from the analysis of the beam at the column:

- **V1, V2:** shear of each side, positive when it pushes the column down.
- **M1, M2:** beam moment on each side, positive when it puts the bottom flange in tension. Over an
  interior support they are negative. If M1 and M2 are equal, the column takes no moment.
- **P:** load on the top flange right over the column.
- **Hx:** force along the beam, at mid-depth.
- **Hy:** force across the beam, at the top flange.

The ASCE 7 combinations in LRFD or ASD are generated from the types and can be edited.
**Analysis › Solve** calculates all the combinations and the layout, and solves with CalculiX
the ticked combinations and the curves asked for. The report (HTML, PDF or Word)
has the identification card, the data, the 3D view, the diagrams, the layout, the loads with the
forces at the top of the column, the checks of each combination with their trace, the summary, the
recommendations, the installation requirements and the scope.

## CalculiX model

The model has the joint and a short piece of each member, with hexahedra: the beam, the plate in
contact with the flange, the bolts and the weld of the column as springs, the stiffeners and the
column. The end of the column piece is fixed and the forces come in through the beam: V and M at the
two cuts, P on the top flange and H<sub>x</sub> at mid-depth, so that at the column axis they are those of
the data.

Across the beam there are two cases, the same as in the analytic design:

- **The stiffeners restrain.** The top flange is free and carries H<sub>y</sub> plus the bracing force
  P<sub>br</sub> of Appendix 6: the web with its stiffeners, the bolts or the weld and the column take that
  force and its moment.
- **The brace restrains.** The top flange carries only H<sub>y</sub> and is then held where it is, before
  the other loads are applied.

Each combination ticked in Loads gives the bolt tension with prying, the bolt shear, the force of the
welds and the plastic strain of each part (limit of 5 %). The worse of the model and the analytic
design governs.

## Curves of the support

They are asked for in Identification, and each one is one more CalculiX model.

- **Moment-rotation.** It turns the top of the column in the plane of the beam, with the beam fixed at
  its cuts. It gives the stiffness K<sub>i</sub> of the support for the model of the structure and the
  moment at which the first bolt breaks.
- **Lateral force-displacement.** It pushes the top flange across the beam, with the column fixed. The
  initial stiffness, combined with the bending of the column pinned at its base, is compared with the
  one that Appendix 6 asks for when the stiffeners restrain. It is usually much lower than that of the
  analytic design, which only counts the stiffeners and the column: the model adds the bending of the
  plate, the flange and the column wall. If it is not enough, the connection does not comply.

## Validation

The engine reproduces Example 6.1 of AISC Design Guide 24, 2nd ed. (W18X40 on HSS8X8X1/4, in LRFD
and ASD), with differences of up to 1 %: bolt tension 7.58 kip (7.60 in the guide), compression at
the face 60.2 kip (60.2), web yielding and crippling 116 and 112 kip (116 and 113) and column wall
78.6 and 79.7 kip (78.6 and 79.5). It is joint VSC-1 of `examples/viga_sobre_columna.ocnx`. The lateral restraint, the stiffeners and
the other configurations were checked by hand in OpenConex
(`tests/beam_on_column/test_support.py`), without a published example. So was the sloped beam: the
vertical reaction goes down the axis of the column and a slope close to zero gives the level beam. The
variable and haunched beams were also checked by hand (`tests/beam_on_column/test_variable_depth.py`),
without a published example either.
