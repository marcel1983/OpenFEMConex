# Single-plate shear connection

A steel beam connected to its support with a **single plate** (shear tab): a plate
shop-welded to the support and field-bolted to the beam web. The connection
carries the beam end reaction and, when there is one, its axial force, and lets
the beam end rotate so that the beam works as simply supported.

The analytic checks are those of the OpenConex engine
(`openconex.connections.shear`), called by OpenFEMConex with the project data
(`openfemconex.shear_tab_project`). OpenFEMConex adds the configuration limits that
OpenConex does not check, the geometric conditions of the support, the bolt layout
and the rotation the connection must accommodate, and solves the connection with
a CalculiX model (section **CalculiX model**), which also gives the
moment-rotation curve (section **Moment-rotation curve**).

To add one: **Project › Add connection › Single-plate shear connection**. The
example `examples/corte_simple.ocnx` has three: to a column flange, to a girder
with a coped beam and extended to a column web; `examples/corte_columna_hss.ocnx` has the
four connections to an HSS column. With the cursor in a field, **F1**
opens the section of this help that explains it.

Standards: AISC 360-22 and the AISC Manual, 16th ed. (Part 7 for the bolt group,
Part 9 for the coped beam, Part 10 for the connection and Part 12 for axial load).
The sketches of this topic are the program's own drawings.

## Configurations

![Single-plate configurations](img/en/corte_simple_configuraciones.png)

| Configuration | Bolt lines | Distance a | When |
|---|---|---|---|
| Conventional | 1 | a ≤ 3½ in. | To a column flange or a girder web. The most common. |
| Extended | 1 or 2 | No limit | To a column web, with the beam between the flanges: the bolts sit beyond the flange tips so they can be installed. |

The **conventional** configuration has a design table in the Manual: within its
limits (number of bolts, distance a, edge distances and maximum thickness) the
plate is ductile and the eccentricity of the bolt group is that of Table 10-9 (a/2
or a, see below). The **extended** plate
has no such limits; instead its flexure and buckling are checked, and its
thickness must not exceed t<sub>max</sub> so that it yields before the bolts shear.

The **through plate** and the **single angle**, only on HSS columns, the **double angle**,
the **shear end plate**, the **seats** and the **skewed bent
plate** (next sections) are chosen in the same field.

## Double angle

![Bolted double angle](img/en/corte_simple_angulo_doble.png)

Two equal angles, one on each side of the beam web: one leg of each angle is bolted
to the beam web (the bolts work in **double shear**) and the other to the support,
with two bolt lines in **single shear**. The heel of the angles bears on the face of
the support. It is added with **Project › Add connection › Simple shear with double
angle**, which starts from Manual example II.A-1A (W36X231 to a W14X90,
2L5X3-1/2X5/16, 23½ in long, with eight 3/4 in bolts).

Data (page **Angles**): the L shape of the AISC catalogue, its steel, which leg goes
on the support (short or long), the length l and the edge distances l<sub>ev</sub>
(top and bottom), l<sub>eh</sub> on the beam leg and l<sub>eh</sub> on the support
leg. From them:

- the beam bolt line a = leg on the beam − l<sub>eh</sub>, measured from the support
  face, and the distance to the beam end a − setback;
- the gage between the two support lines, g = 2 (leg on the support −
  l<sub>eh</sub>) + t<sub>w</sub>.

Checks (OpenConex, Manual Part 10, AISC 360-22):

- shear transfer on each side: for each bolt, the least of its shear, the bearing or
  tearout on the angles and on the beam web or the support (§J3.7 and §J3.11);
- shear yielding and rupture of the angles (§J4.2) and block shear on each leg
  (§J4.3);
- with axial tension, the Part 12 checks of the double angle.

OpenFEMConex adds: the length l ≥ T/2 of the beam (stability during erection), the
thickness t ≤ 5/8 in (the angles must bend to give the end rotation), that the two
support lines fit on the column flange, that the angles stay on the flat web of the
beam, and the bolt layout on both legs (§J3.4, §J3.5). The required rotation is
computed as for the single plate. **Solve** adds the CalculiX model of the double
angle and its moment-rotation curve (see **CalculiX model › Double angle**).

## Shear end plate

![Shear end plate](img/en/corte_simple_placa_extremo.png)

A plate welded to the end of the beam web (fillet on both sides of the web, over the
whole plate length) and bolted to the support with two vertical bolt lines in
**single shear**, one on each side of the web. The beam end sits on the plate, so the
setback is the plate thickness. It is added with **Project › Add connection › Simple
shear with end plate**, which starts from Manual example II.A-11A (W18X50 to the web
of a W21X62, PL 1/4 × 8 1/2 with six 3/4 in bolts on a 5½ in gage and a top cope to
clear the girder flange).

Data (page **Plate**): thickness t<sub>p</sub>, length, width b<sub>p</sub>, steel,
gage g between the two lines, l<sub>ev</sub> (top and bottom) and the fillet. The
distance to each side edge is l<sub>eh</sub> = (b<sub>p</sub> − g)/2. The vertical
position is given by the first bolt from the top of the beam (page **Bolts**).

Checks (OpenConex, Manual Part 10, AISC 360-22):

- shear transfer: for each row of two bolts, the least of the bolt shear and the
  bearing or tearout on the plate and on the support (§J3.7 and §J3.11);
- shear yielding and rupture of the plate on its two vertical sections through the
  bolts (§J4.2) and block shear (§J4.3);
- the weld of the plate to the web, 2 r<sub>w</sub> (l − 2w) (§J2.4), and the
  minimum web thickness for that weld to develop its strength (Manual, Eq. 9-3);
- with a cope, flexure and shear of the coped section of the beam.

OpenFEMConex adds: the length l ≥ T/2 of the beam, the thickness between 1/4 and 3/8
in (the plate must bend to give the end rotation), the gage between 3½ and 5½ in,
that the plate fits on the column flange or between the column flanges, that it
stays on the flat web of the beam, and the bolt layout (§J3.4, §J3.5). With
horizontal short slots the slot points to the side edges, and C<sub>2</sub> is taken
off l<sub>eh</sub>. **Solve** adds the CalculiX model of the end plate and its
moment-rotation curve (see **CalculiX model › End plate**).

## Unstiffened seat

![Unstiffened seat](img/en/corte_simple_asiento.png)

The bottom flange of the beam bears on the horizontal leg of a seat angle whose
vertical leg is bolted (two bolts per row, one or two rows) or welded (fillet along
each end of the vertical leg) to a column flange or web. A **top stability angle** on
the top flange holds the beam laterally; it takes no part of the reaction and must
let the beam rotate. It is added with **Project › Add connection › Simple shear with
seat**, which starts from Manual example II.A-12A (W16X50 on an 8 in L6X4X5/8, 4 in
leg horizontal, bolted with four 3/4 in bolts to the web of a W14X90).

Data (page **Seat**): the angle, its steel, which leg is horizontal, its length, the
gage of the bolts and, if welded, the fillet to the support. In **Bolts**, the number
of rows of two bolts and the first row measured from the top of the seat. In **Top
angle**: the shape, its length and the bolts per leg (or the fillet if the seat is
welded).

Checks (OpenConex, Manual Part 10, AISC 360-22):

- bearing length required by web local yielding and web local crippling of the beam
  (Manual Eq. 10-1 to 10-3, from §J10.2 and §J10.3), not less than k<sub>des</sub>,
  against the available one: horizontal leg − setback − length underrun (1/4 in);
- shear yielding of the horizontal leg, 0.60 F<sub>y</sub> L t (§J4.2);
- flexure of the horizontal leg at the critical section t + 3/8 in from the heel,
  with the arm e = setback + l<sub>b</sub>/2 − t − 3/8 in;
- bolts in the vertical leg: n times the least of the bolt shear and the bearing on
  the angle and on the support (§J3.7, §J3.11); or, if welded, the fillet by the
  elastic method of Table 10-6;
- top angle: that it meets the standard detail (4 in L4X4X1/4 with two bolts per leg
  or a 3/16 in fillet).

OpenFEMConex adds that the seat fits on the column flange or between the column
flanges, that the beam fits between the flanges when it frames to the web, and the
layout of the bolts in the vertical leg (§J3.4, §J3.5: spacing, bottom edge of the
leg and ends of the angle). The seat takes no axial load. **Solve** adds the CalculiX
model of the seat with its top angle and its moment-rotation curve (see **CalculiX
model › Seats**).

## Stiffened seat

![Stiffened seat](img/en/corte_simple_asiento_rigidizado.png)

The beam bears on a seat plate welded on a vertical stiffener of width W and length
l, both welded to a column flange or web; it also has the top stability angle. It is
added with **Project › Add connection › Simple shear with stiffened seat**, which
starts from Manual examples II.A-14 and II.A-15 (W21X68 on a PL 5/8 × 7 × 15
stiffener with 5/16 in fillets, to the web of a W14X90).

Data (page **Stiffened seat**): width W, length l, thickness and steel of the
stiffener, its fillet to the support, whether there are seats on both sides of the
support web, and the seat plate (thickness, width and fillet; empty takes the
standard detail).

Checks (OpenConex, Manual Parts 9 and 10, AISC 360-22):

- minimum stiffener width for web local yielding and web local crippling of the
  beam, with the constants of Table 9-4 (Eq. J10-3 and J10-5), plus the setback and
  the length underrun;
- weld of the stiffener to the support, two lines of length l with e = 0.8 W
  (elastic method of Table 10-8);
- stiffener thickness, at least 1.5 w and F<sub>y,beam</sub> t<sub>w</sub> /
  F<sub>y,stiffener</sub>;
- support thickness that develops the weld, 3.09 D/F<sub>u</sub> (6.19
  D/F<sub>u</sub> with seats on both sides of the web; Manual Eq. 9-6 and 9-7);
- bearing of the seat plate on the stiffener, 1.8 F<sub>y</sub> A (§J7.1), and the
  standard detail of the seat plate and of the top angle.

OpenFEMConex adds that the seat plate fits on the column flange or between the
column flanges and that the beam fits between the flanges. With the seat on the
column web it also checks the simplified punching criterion of the web (see the
bolted stiffened seat). **Solve** adds its CalculiX model and its moment-rotation
curve (see **CalculiX model › Seats**).

## Bolted stiffened seat

![Bolted stiffened seat](img/en/corte_simple_asiento_rigidizado_apernado.png)

The stiffener is a pair of angles back to back: their outstanding legs, of width W,
carry the seat plate, and their vertical legs are bolted to the column flange or web
with one row of bolts each (Manual Figure 10-11a and Table 10-7). The beam is bolted
to the seat plate and has the bolted top stability angle. It is added with
**Project › Add connection › Simple shear with bolted stiffened seat**; the template
(two L4X3-1/2X3/8, 9 in long, with three 3/4 in bolts each, to the flange of a W14X90,
with the beam and loads of II.A-12A) is the program's own, because the Manual has no
solved example of this connection.

Data (page **Bolted stiffened seat**): the angle shape, which leg stands out from the
support (W), its length and steel, the gage from the heel to the bolt row, the seat
plate (thickness and width) and, on the column web, the distance B from the web face
to the beam bolts. In **Bolts**: diameter, grade, bolts in each angle, spacing and the
first bolt from the top of the angles.

Checks (OpenConex, Manual Parts 7, 9 and 10, AISC 360-22):

- minimum width W for web local yielding and web local crippling of the beam, as in
  the welded stiffened seat;
- bearing of the two outstanding legs, 1.8 F<sub>y</sub> · 2 t (W − 3/4 in) (§J7;
  the 3/4 in is the setback plus the underrun, as in Table 10-7);
- shear transfer at the holes: at each bolt the least of its shear, bearing or
  tearout on the angle and bearing on the support. The angle is pushed down against
  the bolts, so the top bolt tears out toward the top end of the angle and the others
  toward the bolt above;
- on the column web, where the Manual does consider the eccentricity, the reaction at
  0.8 W puts the bolts above the centre of the group in tension (Part 7, Case II):
  they are checked with the shear (F′<sub>nt</sub>, §J3.8) and with prying of the
  angle leg (Part 9). On the column flange the eccentricity is not considered;
- seat plate of at least 3/8 in that extends past the outstanding legs, and the
  standard top angle;
- on the column web, with the seat on one side only, the Manual's simplified
  criterion under which punching of the web does not govern (Sputo and Ellifritt,
  1991): the column in the Manual's list (W14×43 to 873, W12×40 to 336, W10×33 to 112,
  W8×24 to 67, W6×20 and 25, W5×16 and 19), B ≤ max(W/2, 2 1/2 in), outside the cases
  the Manual refers to the paper (W = 8 or 9 in with B between 3 1/2 in and W/2) and a
  1/4 in top angle. Outside that range the check fails and asks for a detailed
  analysis.

OpenFEMConex adds the spacing and edge distances of the angle bolts (§J3.4, §J3.5,
always as errors), that the seat fits on the support and that the beam fits between
the flanges. **Solve** adds its CalculiX model and its moment-rotation curve (see
**CalculiX model › Seats**).

## Plates and angles on HSS columns

![The four connections to an HSS column](img/en/corte_simple_hss.png)

Four connections take the reaction of the beam to the face of a rectangular or square HSS
column, all of them shop welded to the tube and bolted to the beam web (AISC Manual 16th
ed., pp. 10-95 to 10-99, and Design Guide 24, 2nd ed., Chapter 5). Add them with **Project ›
Add connection** (types “… on an HSS column”), or choose **Face of an HSS column** as the
support of a conventional plate or of a double angle.

| Connection | When it is used |
|---|---|
| Single plate on the face | The cheapest one. The wall cannot be slender. |
| Through plate | Slender wall, or axial load that one face cannot resist. Both faces are slotted and welded. |
| Double angle | More strength (bolts in double shear). Fillets if they fit on the flat face, flare-bevel grooves if the legs reach the corners of a narrow tube. |
| Single angle | Erection from one side, with smaller reactions and a wide tube. |

![Plan of each weld to the tube](img/en/corte_simple_hss_esquema.png)

Data: in **Configuration and shapes**, the HSS column and the **face** that takes the
connection. In **Angles**, the **weld to the HSS column** and its fillet. **Loads** shows the
compression of the column (**Column N**) and the moment that compresses the face (**Column
M**); they only count with an axial load P in the beam, through the parameter Q<sub>f</sub>.

### Checks in the tube

On top of those of the plate or the angles, the bolts and the beam web:

- **plate on the face**:
  - the wall cannot be slender: (B − 3t)/t ≤ 1.40 √(E/F<sub>y</sub>) (AISC 360-22 Table
    B4.1a);
  - the plate must yield before it punches the wall: F<sub>yp</sub> t<sub>p</sub> ≤
    F<sub>u</sub> t (Manual Eq. 10-10);
  - the plate with its fillets must fit on the flat face, B − 3t;
- **through plate**: the eccentricity *a* is balanced by a vertical couple between both
  faces, a distance H apart. The face of the beam takes V (H + a)/H and the other one V a/H,
  in the opposite direction. The first one is used to check the fillets and the shear
  yielding and rupture of the wall at the edges of the slot. A slender wall is allowed;
- **double angle with fillets**: the toes with their fillets must fit on the flat face, and
  the weld takes the reaction with the eccentricity of the leg on the support, as in Table
  10-2;
- **double angle with flare-bevel grooves**: the legs must reach the corners
  (2b + t<sub>w</sub> ≥ B). The throat is that of AISC 360-22 Table J2.2 with a radius of
  2t: 5/16 R with SMAW or FCAW-S and 5/8 R with GMAW or FCAW-G, up to the shear rupture of
  the wall. The eccentricity is the distance to the bolts (Design Guide 24, Example 5.2);
- **single angle**: L-shaped weld, along the toe and the bottom edge, with the load in the
  plane of the beam web (Manual Tables 10-12 and 8-10). The bolts are designed without
  eccentricity up to 3 in. from the heel;
- **axial load** in the plate and in the through plate: plastification of the wall with yield
  lines and Q<sub>f</sub>. The through plate shares it between both faces. Welded angles have
  no published procedure for axial load, so with P the connection fails.

The templates are Examples 5.1, 5.2 and 5.3 of Design Guide 24 with small changes (*a* of
2½ in. so that the beam web keeps 2d, one more row and a GMAW groove in the angles, ¼ in. fillets in the
through plate) and, for the single angle, Table 10-12.

### CalculiX model of the plates and the angles

The tube is always the real support, with the load of the column, as explained in *CalculiX
model with the HSS column*:

- **plate on the face**: the same model of the single plate, welded to the wall;
- **through plate**: both faces of the tube have the slot, and very stiff springs tie both
  surfaces of the plate to the edges of each slot, where the fillets are;
- **angles**: there are no bolts to the support. The springs are on the line of each weld
  (the toe, the corner of the tube or the bottom edge) and the rest of the leg bears on the
  wall through frictionless contact.

In the through plate and in the angles, the force and the couple that each weld line takes
are checked with a plastic distribution along it, f = F/L ± 4M/L², because the stiff springs
give an elastic peak at the ends that a real fillet levels before it breaks.

In the angles with flare-bevel grooves the weld of the model takes, besides the eccentricity
of the guide, the couple of the reaction between the beam web and the corner of the tube. So
the model can govern even if the formula passes: with the four rows of Example 5.2 the
formula gives 0.80 and the model fails. With five rows it still fails by
a little. Longer angles help, and so does a GMAW or FCAW-G groove, with its deeper throat; the
template uses both.

## Seats on HSS columns

![Stiffened seat on an HSS column](img/en/corte_simple_asiento_hss.png)

The unstiffened and the stiffened seat can also be welded to the face of a rectangular
or square HSS column (AISC Manual 16th ed., p. 10-97). Add them with **Project › Add
connection › Simple shear with seat on an HSS column** or **… with stiffened seat on an
HSS column**, or choose **Face of an HSS column** as the support of a seat. The
templates are the program's own (there is no published worked example): an HSS10X10X1/2
of A500 Gr. C with a W16X50 beam.

![Flat, welds and wall of the HSS](img/en/corte_simple_asiento_hss_esquema.png)

What changes from a W column is the tube wall: it is thin and supported only by the two
sidewalls, and the flat of the face limits the width of the seat and its welds. Only
**welded** seats are accepted (the Manual does not cover seats bolted to an HSS), on one
face, and the stiffener must be a welded plate.

Data: in **Configuration and shapes**, the HSS column of the catalogue and the **face**
that carries the seat (the one of width B or of width H of the shape). **Loads** shows
two more columns in each case: **Column N**, the column compression at the seat, and
**Column M**, its moment that compresses the seat face. Leave them at zero if unknown or
if the column is in tension.

Checks of the wall (OpenConex), on top of those of the seat:

- **workable flat**: the angle with its two welds (L + 2w) or the seat plate weld, 0.2 l
  on each side of the stiffener (t<sub>s</sub> + 0.4 l), must fit on B − 3t, the flat
  width of AISC 360-22 §B4.1b when the corner radius is not known. If they do not fit,
  the check fails, like a minimum bolt distance;
- **unstiffened seat**: shear rupture of the wall at the two welds of the angle, two
  planes per weld (toe and heel):
  t<sub>min</sub> = R / (4 · φ 0.60 F<sub>u</sub> l) ≤ t<sub>des</sub> (Manual Eq. 10-5);
- **stiffened seat**: strength of the wall by the yield-line mechanism of Table 10-15:
  φR<sub>n</sub> or R<sub>n</sub>/Ω = k · t<sub>des</sub>² / W, with k the value of the
  table for the width B and the length l. The program **does not interpolate**, as the
  Manual warns: it rounds l down and, between two tabulated widths B, takes the smaller
  value. Outside the table, or in a cell without a value, the check fails;
- with a wall thinner than 3.09 D/F<sub>u</sub> (the minimum thicknesses of Table 10-15)
  the strength of the stiffener weld is reduced in proportion instead of failing.

Program interpretations, stated in the trace and in the report: the table is for
F<sub>y</sub> = 50 ksi, so a lower steel multiplies the value by F<sub>y</sub>/50 ksi
(never upwards); and the column compression and moment of each combination reduce the
wall with the parameter Q<sub>f</sub> of AISC 360-22 §K1.3 (Eq. K1-4), with
β = (t<sub>s</sub> + 0.4 l)/B.

### CalculiX model with the HSS column

**Solve** also builds the CalculiX model with the tube as a real support (always: the
rigid support box does not apply, because the wall is what is checked). The tube is
meshed with hexahedra one HSS width (at least half a beam depth) above and below the
seat: the loaded wall on the support face, the two side walls and the back wall, with
the design thickness t<sub>des</sub> and square corners (the corner radius is left out,
slightly stiffer than the real tube). The welds of the seat join its nodes to those of
the wall, as with the other supports.

The column load of each combination (N<sub>c</sub> and M<sub>c</sub>) enters the
model: the lower end of the segment is fixed and the upper end, fixed sideways, moves
down u<sub>z</sub> = −L/E · (N<sub>c</sub>/A + M<sub>c</sub>·(x − x<sub>c</sub>)/I),
the plane-section shortening that gives the column compression at the connection (the
moment compresses the loaded face). The plastic strain of the wall is the check
*FEM: plastic strain of the support* and enters the verdict together with Table 10-15: the
larger of FEM and analytic governs. The moment-rotation curve uses the combination with
the largest reaction, with its column load.

## Skewed bent plate

![Skewed bent plates](img/en/corte_simple_placa_doblada.png)

When the beam frames at a skew to the support, two bent plates, one on each face of
the beam web, take the angle: each has a leg welded to the beam web (C-shaped fillet
with returns at the top and the bottom) and another bolted to the support. The two
bolt rows, A and B, are a distance g apart on the support face, and the load line
(the web centreline) is at e<sub>B</sub> from row B. By statics plate A takes
R·e<sub>B</sub>/g and plate B the rest. It is added with **Project › Add connection ›
Simple shear with skewed bent plates**, which starts from Manual example II.A-10
(W16X77 to the web of a W27X94 with a 6:12 skew, 3/8 in A36 plates 8½ in long,
three 7/8 in bolts per row). The elevation of the beam and the cope of the template
are the program's own.

Data (page **Bent plates**): the skew (6:12, 26.6deg or in radians), the thickness,
steel and length of the plates, l<sub>ev</sub> and l<sub>eh</sub>, g and
e<sub>B</sub>, the width and the beam leg of each plate, the bend radius, the fillet,
the length of the returns and the distance from the vertical weld to the load line.

Checks (OpenConex, Manual Parts 8 and 10, AISC 360-22), on each plate with its share
of the reaction:

- bolts: the bolt shear and the bearing or tearout on the plate and the bearing on
  the support (§J3.7, §J3.11);
- shear yielding and rupture and block shear (§J4.2, §J4.3);
- the C-shaped weld by the instantaneous centre (Table 8-8);
- the minimum beam web thickness for the weld (Manual Eq. 9-3) and the plate
  thickness for the fillet size (§J2.2b).

OpenFEMConex adds that the plates stay on the flat web of the beam (or below the
cope), the cope that clears the girder, and the layout of the bolts of both rows
(§J3.4, §J3.5). Each plate is checked as an equivalent straight plate and the split
is a statics hypothesis. The 3D view turns the beam by the skew. The CalculiX model
comes in a later phase.

## Supports

![Supports of the single plate](img/en/corte_simple_apoyos.png)

- **Column flange.** The simplest case: the flange is thick and the plate fits. The
  flange must develop the weld.
- **Column web.** The beam enters between the column flanges. The program checks
  that the beam flange width fits in the column T = d − 2k<sub>des</sub>. If the
  bolts must sit beyond the flange tips, use the extended configuration.
- **Girder web.** With the top flanges level the supported beam must be coped. The
  program checks that the cope clears the girder flange and fillet
  (d<sub>c</sub> ≥ girder k<sub>des</sub> minus the drop, and
  c ≥ (b<sub>f</sub> − t<sub>w</sub>)/2 − setback + ½ in.) and checks the coped
  beam.
- **Face of an HSS column.** For connections welded to the tube: single plate, through
  plate and angles (see **Plates and angles on HSS columns**) and seats (see **Seats on HSS
  columns**). The connection must fit on the face and the wall is checked.

These three support checks are geometric conditions of the program, not AISC
clauses. Local bending of the support flange or web under the connection is not an
analytic check: the CalculiX model includes the real support and checks its plastic
strain (see *Real support in the model*).

## How the force flows

![Force path](img/en/corte_simple_fuerzas.png)

- The reaction V reaches the bolts through the beam web. The bolt group is solved
  by the **instantaneous center of rotation** with the eccentricity of the Manual:
  for the conventional plate e = a/2, or e = a with 6 to 12 bolts in standard holes
  (Table 10-9); for the extended plate, the distance from the support to the center
  of the group. Each bolt takes a different force, larger at
  the ends.
- The plate carries V and a moment V·e to the weld and the support.
- The beam end rotates. The connection is simple because the thin plate and the
  holes deform and let it rotate without building up a large moment. A thick plate
  lets the bolts shear before the plate yields: that is why its thickness is
  limited.
- The setback must leave room for the rotation: if the bottom flange touches the
  support, a moment appears that the calculation does not consider.

## Data and dimensions

![Dimensions the program asks for](img/en/corte_simple_cotas.png)

### Configuration and shapes

- **Configuration:** conventional or extended.
- **Beam** and **support:** I shapes of the AISC catalog (W, M, S, HP) with their
  steel.
- **Support type:** column flange, column web or girder web. Sets which support
  thickness receives the weld (t<sub>f</sub> or t<sub>w</sub>).
- **Rigid support in the CalculiX model:** unticked (recommended) the model includes
  a real segment of the support; ticked, the support is undeformable as in earlier
  versions. See *Real support in the model*.

### Plate

- Plate **thickness** t<sub>p</sub>, **length** and **steel**.
- **a:** from the support face (weld line) to the first bolt line.
- **l<sub>ev</sub>:** from the top and bottom bolts to the plate edges.
- **l<sub>eh</sub>:** from the last bolt line to the end of the plate.
- **Weld:** fillet on both sides of the plate, and electrode.
- **Lines and gage** (extended only): one or two vertical lines and their spacing.

### Bolts

- **Diameter, grade and threads** (included N or excluded X from the shear plane).
- **Hole:** standard (STD) or horizontal short slot (SSL). The horizontal slot gives
  erection tolerance and rotation; its end distance loses C<sub>2</sub> of Table J3.5.
- **Number of bolts** per line and **spacing** s.
- **First bolt:** from the top of the beam to the top bolt. It places the plate in
  the beam depth.

### Beam end

- **Setback** between the beam end and the support face. The distance from the end
  of the web to the bolts is l<sub>eh,beam</sub> = a − setback, less ¼ in. of beam
  length underrun.
- **Drop** (girder only): how far the top of the beam is below the top of the
  girder.
- **Cope:** length c and depth d<sub>c</sub> at the top, and optionally at the
  bottom.

### Rotation

- **Beam span** L: for the rotation of its end.
- **Target rotation:** 0.03 rad by default. Type a number in rad or a percentage
  (3 %).
- **Check drift** and **design drift** Δ/h: see below.

## Limit states and how they are calculated

| Element | Limit state | Reference |
|---|---|---|
| Bolts | Shear of the eccentric group by the instantaneous center, with the least bolt strength of shear, bearing and tearout in the plate and the web | J3.7, J3.11; Manual Part 7 |
| Plate | Shear yielding 0.60 F<sub>y</sub> A<sub>gv</sub>, shear rupture 0.60 F<sub>u</sub> A<sub>nv</sub>, block shear | J4.2, J4.3 |
| Extended plate | Flexural yielding, lateral-torsional buckling (L<sub>b</sub> = a), flexural rupture and interaction with shear | F11; Manual Part 10 |
| Ductility | Conventional: t<sub>p</sub> or t<sub>w</sub> within the thickness of Table 10-9 (see below). Extended: t<sub>p</sub> ≤ t<sub>max</sub> = 6M<sub>max</sub>/(F<sub>y</sub>L²), except for the exceptions of Part 10 | Manual Part 10, Table 10-9 |
| Weld | Fillet w ≥ 5t<sub>p</sub>/8 on both sides, and the support thickness that develops it t<sub>min</sub> = 3.09D/F<sub>u</sub> | J2.4; Manual Part 9 |
| Coped beam | Flexure of the remaining section with local buckling (top cope) or lateral buckling (double cope), shear and block shear of the web | Manual Part 9; F11; J4 |
| Uncoped beam | Web shear yielding | J4.2 |
| Axial load | Tension: bolts with the inclined resultant, plate yielding and rupture, block shear in both directions and interaction. Compression: buckling of the plate as a cantilever with K = 1.2 and L = a | Manual Part 12; J4.4 |

### Limits of the conventional configuration

Besides those OpenConex already checks (plate l<sub>eh</sub> ≥ 2d, l<sub>ev</sub>
of Table J3.4 and weld), the program checks:

- 2 to 12 bolts in one vertical line;
- a ≤ 3½ in.;
- a bolt spacing of 3 in., the one the table assumes (a smaller spacing is accepted
  down to the 2⅔d minimum and the instantaneous center uses the actual one);
- distance from the end of the beam web to the bolts ≥ 2d, with the ¼ in. length
  underrun;
- the maximum thickness and the eccentricity of Table 10-9.

### Rule of Table 10-9

Table 10-9 of the Manual (16th ed.) sets, by the number of bolts n and the hole type,
the eccentricity used for the bolt group and the maximum thickness that **the plate or
the beam web** (one of them is enough) must meet for the connection to be ductile:

| Bolts n | Hole | Eccentricity e | Maximum t<sub>p</sub> or t<sub>w</sub> |
|---|---|---|---|
| 2 to 5 | Horizontal short slot (SSL) | a/2 | No limit |
| 2 to 5 | Standard (STD) | a/2 | d/2 + 1/16 in. |
| 6 to 12 | Horizontal short slot (SSL) | a/2 | d/2 + 1/16 in. |
| 6 to 12 | Standard (STD) | a | d/2 − 1/16 in. |

How the program applies it:

- The maximum thickness is a check of the geometry block
  (*Conventional plate: maximum thickness of the plate or the web*), with the lesser
  of t<sub>p</sub> and t<sub>w</sub>. With 2 to 5 bolts in short slots there is no limit
  and the check shows as "does not apply".
- With 6 to 12 bolts in standard holes the bolt group is computed with e = a: the
  strength of each bolt (shear, bearing and tearout) is the same and only the
  coefficient C of the instantaneous center changes. The trace shows e = a.
- With axial tension or compression the bolt group is already computed with e = a
  (Part 12), as the Manual asks in that case.
- Extended plate: t<sub>max</sub> is not needed if, with one bolt line, the plate or
  the web meets the thickness of this table, and with two lines, if both do; in both
  cases l<sub>eh</sub> of the plate and of the beam web must be ≥ 2d. When they hold,
  the t<sub>max</sub> check is replaced by that condition and the trace says so.

The bolt group capacities with this rule match the C/n factor of Manual Table 10-10b
within 1.5 %.

### Geometry and bolt layout

Two blocks that do not depend on the loads, as in the other connections:

- **Geometry:** the limits above, the plate within the flat part of the beam web
  (between the k<sub>des</sub> fillets or below the cope) and the support
  conditions.
- **Bolt layout:** minimum spacing 2⅔d (§J3.4) and minimum distance to the edges of
  the plate, the end of the web and the cope (§J3.5, Table J3.4).

A bolt closer than the minimum is always an error. If the layout cannot be built,
the program does not compute the strengths and says so in the report.

## Axial load

![Axial load on the bolts and the plate](img/en/corte_simple_axial.png)

The axial force P (positive in compression) appears in collector or drag beams of
the diaphragm, in beams that brace columns, and from the structural integrity
requirements.

- In **tension**, each bolt takes the resultant of V and N at an angle
  θ = atan(N/V). Bearing and tearout are measured in that direction, so the
  horizontal edge distance governs. The plate is checked in tension and for the
  interaction of axial force, flexure and shear.
- In **compression**, the plate works as a cantilever from the weld and may buckle.

## Required rotation

![End rotation of a beam](img/en/corte_simple_giro.png)

A simple connection must let the beam end rotate as much as the beam needs (AISC
360-22 §B3.4a). The end of a uniformly loaded simple span rotates

θ = R·L² / (12·E·I) = (2/3)·(f/E)·(L/d)

with R the reaction, L the span, I the moment of inertia, f the maximum stress in
the beam and d its depth. A 50 ksi beam at yield with L/d ≈ 24 rotates about 0.028
rad: that is where the 0.03 rad of the Manual comes from.

The program takes as **required rotation** the larger of the target (0.03 rad by
default) and the rotation from the span and the largest reaction of the
combinations. The **moment-rotation curve** of the CalculiX model gives the
available rotation and tells whether the connection is simple
(K<sub>s</sub>L/EI ≤ 2).

## Drift check

![Story drift and rotation of gravity connections](img/en/corte_simple_deriva.png)

In a building with seismic frames or braces, the gravity beams do not resist the
earthquake but move with the building. When the story drifts Δ, the columns lean
and each simple connection rotates about the drift ratio Δ/h on top of the gravity
rotation. ASCE 7 requires these members to keep carrying gravity at the design
drift (deformation compatibility).

With **Check drift** on, the required rotation becomes the gravity rotation plus
Δ/h. The check is monotonic: it shows whether the connection reaches the rotation,
not its cyclic degradation. It is not an AISC 358 prequalified connection; AISC 358
has no shear connections.

## CalculiX model

![CalculiX model of the shear tab and bolt law](img/en/corte_simple_modelo.png)

**Analysis › Solve** solves with CalculiX the combinations ticked in **Loads**,
after the analytic checks. The model is:

- **Plate and beam** in elastic-plastic hexahedra (bilinear steel with its
  F<sub>y</sub> and F<sub>u</sub>). The plate is welded to the support face, which
  is a real segment of the column or girder (see *Real support in the model*); each
  node of the weld line is joined to the support node facing it by very stiff
  springs, which give the forces of the weld.
- **Beam** from its end, with its cope if any, to midspan (the span of the
  Rotation page; without a span, 24 depths). At midspan the section stays plane
  and does not rotate (symmetry). The load is distributed on the top flange and
  adds up to the reaction V; the axial load P is applied at midspan. The floor
  braces the top flange laterally.
- **Bolts**: each bolt is a small cube of an elastic-plastic material that joins
  the steel around the web hole to the steel around the plate hole and works in shear in the
  plane of the plate: its force follows, on the resultant slip (horizontal and
  vertical), the load-deformation law of
  the AISC Manual Part 7, R = R<sub>d</sub>(1 − e<sup>−10Δ</sup>)<sup>0.55</sup>
  with Δ in inches, up to Δ<sub>max</sub> = 0.34 in. R<sub>ult</sub> is the least of
  bolt shear (F<sub>nv</sub>A<sub>b</sub>) and bearing on the plate and on the web
  (2.4 d t F<sub>u</sub>, or 3.0 when deformation is not a consideration), and
  R<sub>d</sub> is the available strength φR<sub>ult</sub> (φ = 0.75, LRFD) or
  R<sub>ult</sub>/Ω (Ω = 2.00, ASD). The group thus reaches its available strength
  when the most loaded bolt reaches Δ<sub>max</sub>, the same criterion as the
  instantaneous center of rotation method.
- **Hole clearance**: horizontally the bolt slides freely half the clearance of the
  plate hole (horizontal short slot or standard) plus half that of the web
  (standard) before it bears. Vertically there is no clearance: the beam hangs on
  the bolts from erection. The clearance lets the connection rotate with little
  moment; that is why the Manual asks for short slots with thicker parts
  (Table 10-9).

With the forces of the model the program checks:

- **Most loaded bolt**: its deformation past the clearance against
  Δ<sub>max</sub> = 0.34 in. Edge tearout stays analytic.
- **Weld**: the force per unit length where it is largest, with the reactions of
  the weld line summed over stretches of a tenth of the plate length (one node
  alone would show the peak at the fixed corner), with the directional strength
  increase of §J2.4.
- **Plastic strain** of the plate and of the beam web against the limit set in
  Analysis (5 % by default).

The model also gives the **moment** the connection takes at the weld and its
**eccentricity** e = M/V, which the report compares with the design one (a/2 or a
of Table 10-9), and the **rotation** of the beam end. With the fast mesh one
combination takes about 5 minutes.

### End plate

The end plate changes the model where the connection meets the support:

- **Plate** between the support face and the beam end, in elastic-plastic
  hexahedra. The web shares its nodes with the plate over its whole length: the
  welds are taken as rigid and are checked analytically.
- **Contact**: each node of the plate face rests on the support through a gap
  element that presses and does not pull (no friction). As the beam end rotates,
  the lower part of the plate presses on the support and the upper part lifts off;
  that contact is what pries on the top bolts.
- **Bolts to the support**: the plate has its holes and each bolt follows the mean motion of the
  steel under its head. Outwards it is held by a spring with the axial stiffness of the bolt, E·A<sub>b</sub>/grip
  (plate plus support); in the plane of the face, by a cube of bolt material with
  the Part 7 law and R<sub>ult</sub> = the least of F<sub>nv</sub>A<sub>b</sub> and
  bearing on the plate and on the support (2.4 d t F<sub>u</sub>). The shear crosses
  at the support face (x = 0), where the bolt is cut, so the moment V·e of the beam end
  reaches the tension of the bolts and the contact whole.
- The **support is the real one** (see *Real support in the model*): the contact and
  the bolts bear on the flange or web of the support, which bends and lets the plate
  rotate more, and the bolt tension drops against a rigid support.

With the forces of the model the program checks the deformation of the most loaded
bolt (Δ<sub>max</sub> = 0.34 in), the **bolt with the largest tension** with its
shear (combined tension and shear, §J3.8: F'<sub>nt</sub> = 1.3F<sub>nt</sub> −
F<sub>nt</sub>/(φF<sub>nv</sub>) f<sub>v</sub> ≤ F<sub>nt</sub>) and the plastic
strain of the plate and of the beam. The moment-rotation curve gets one more event:
the **rotation at the tensile rupture of a bolt**, when its tension reaches
F<sub>nt</sub>A<sub>b</sub>.

### Double angle

The double angle joins both ideas: the leg of each angle on the beam web is joined
to it as the single plate, and the leg on the support as the end plate.

- **Angles** in elastic-plastic hexahedra, each with its two legs (the heel against
  the support face). The legs on the support rest on it by contact without friction.
- **Web bolts**: a cube of bolt material between the web hole and the holes of both
  angles, in **double shear**: R<sub>ult</sub> = the least of
  2F<sub>nv</sub>A<sub>b</sub>, bearing on both angles (2 × 2.4 d t F<sub>u</sub>)
  and on the web (2.4 d t<sub>w</sub> F<sub>u</sub>), with the horizontal clearance
  of the standard holes.
- **Bolts to the support**: as in the end plate, in single shear (R<sub>ult</sub> =
  the least of F<sub>nv</sub>A<sub>b</sub> and bearing on the angle and on the
  support) and in tension with their axial stiffness.

The program checks the deformation of the most loaded web bolt and of the most
loaded bolt to the support (Δ<sub>max</sub> = 0.34 in) and the plastic strain of the
angles and of the beam. The **tension of the bolts to the support** (tension and
shear, J3.7, with the prying of the legs) **enters the verdict** like any other
check: the Manual designs those bolts for shear only, but if the model gives a
tension that fails, the connection fails (the larger of FEM and analytic
governs). The prying of the top bolt is local to the thin legs and hardly drops
with the real support (see *Real support in the model*). The tension rupture of the first bolt (T = F<sub>nt</sub>A<sub>b</sub>)
also ends the moment-rotation curve.

### Seats

The beam does not hang from its web: its bottom flange bears on the seat angle and a
top angle on the top flange keeps it upright. The model has:

- **Seat angle** in elastoplastic hexahedra: the vertical leg against the support
  face (bearing by frictionless contact and held by its bolts to the support, like
  the end plate) and the outstanding leg under the beam. A welded seat is joined to
  the support along both ends of its vertical leg (the fillet welds of the Manual
  detail, checked analytically).
- **Welded stiffened seat**: the seat plate on the stiffener plate, centred under
  the beam web, both joined to the support over their whole face (the welds are
  checked analytically); the top angle is welded. With seats on both sides of the
  column web only this side is modelled.
- **Bolted stiffened seat**: the seat plate on the two angles back to back; their
  outstanding legs make the stiffener and their other legs bear on the support by
  contact and are bolted to it like the end plate.
- **Top angle** the same way on the top flange: its vertical leg bolted to the
  support and its horizontal leg bolted to the beam flange (welded: joined along the
  toe of each leg). It is taken as A36 steel, with the bolts at the usual gage of
  the leg.
- **Bearing of the flanges**: each node of the bottom flange over the seat bears on
  the seat node at the same place through a frictionless contact (compression
  only); the top flange touches the top angle the same way.
- **Bolts through the flanges** (two in the seat, at the workable gage of the beam
  flange, and those of the top angle): the steel of the flange and of the
  angle under the head, around their holes, joined by linear springs (shear: the initial stiffness of
  the Manual Part 7 law; axial: E·A<sub>b</sub>/grip).

As the beam end turns, the bottom flange moves towards the support over the seat and
the top flange pulls the top angle, whose bolts to the support take tension. The
program checks, with the rule of the larger of FEM and analytic:

- the deformation of the most loaded bolt of the seat (or of the stiffener angles)
  to the support and that of the top angle (Δ<sub>max</sub> = 0.34 in);
- the tension with shear of those bolts (§J3.8), separately for the seat and for the
  top angle;
- the shear of the most loaded bolt through a flange, against the lesser of
  F<sub>nv</sub>A<sub>b</sub> and bearing 2.4 d t F<sub>u</sub>;
- the plastic strain of the seat, the top angle, the beam and the real support
  (5 %).

The top angle is flexible on purpose: in long spans it yields as the beam turns. If
its plastic strain exceeds the limit, use a thicker angle or review the span. Web
crippling and web local yielding of the beam are checked analytically only (J10).

### Real support in the model

![Rigid and real support in the CalculiX model](img/en/corte_simple_apoyo_real.png)

The tests behind the Manual tables were run on real columns and girders, not on an
undeformable support. So the model includes, by default, a **segment of the
support** in elastic-plastic hexahedra with the support steel:

- **Column flange:** the whole column (flange on the face, web and far flange) one
  column depth above and below the connection.
- **Column web:** the same length of column, with the web on the face between its
  flanges, which stand out towards the beam.
- **Girder web:** the girder one depth each side of the connection (at least one beam
  depth), with the web on the face between its flanges, at the level given by the
  offset below its top.

The ends of the segment are fixed. The support face carries the same mesh lines as
the plate or the angles, so each node of the connection has a support node facing
it:

- **Single plate:** the weld joins each node of the plate edge to the support node by
  very stiff springs in the three directions; their forces give the weld, the shear
  V, the axial load and the moment M at the face.
- **End plate and double angle:** the frictionless contact goes from the plate or the
  leg to the support, each bolt to the support pulls on the steel of the flange
  or web under its head, around its hole (its axial stiffness E·A<sub>b</sub>/grip), and its shear
  cube bears on that same steel. V, N and M come from the reactions of the ends of
  the segment, with their arm.

With the real support the flange or web bends under the connection and the
connection takes less moment. Results of the examples with the fast mesh (largest
LRFD combination):

| Connection | Support | M at the face, rigid → real | Most tensioned bolt | Sum of tensions |
|---|---|---|---|---|
| Single plate II.A-17A | W14X90 flange (0.71 in.) | 156 → 156 kip·in | — | — |
| End plate II.A-11A | W21X62 web (0.40 in.) | 77 → 56 kip·in | 13.5 → 7.8 kips | 56 → 30 kips |
| Double angle II.A-1A | W14X90 flange (0.71 in.) | 801 → 789 kip·in | 19.4 → 19.4 kips | 166 → 164 kips |
| Double angle II.A-1A | W14X90 web (0.44 in.) | 801 → 468 kip·in | 19.7 → 17.3 kips | 172 → 123 kips |

A thick flange behaves almost as a rigid support; a thin web cuts the moment and the
total bolt tension a lot. The tension of the top bolt of the double angle changes
little: it comes from the local prying of the thin angle legs, not from the
support. The program also checks the **plastic strain of the support** with the same Analysis
limit as the plate and the beam. The segment does not include the loads of the
support itself (column axial load, girder bending) nor other connections at the same
joint.

Tick **Rigid support in the CalculiX model** (Configuration and shapes page) to go
back to the undeformable support of earlier versions, for example to compare. The
model with the real support takes about three times longer.

## Moment-rotation curve

After the combinations, **Solve** always computes the moment-rotation curve with
one more model:

1. The beam is loaded up to the largest reaction of the combinations (like one more
   combination).
2. With that load held, the midspan section turns up to twice the required
   rotation (at least 0.06 rad), and the beam end turns on the connection. The beam
   away from the connection stays elastic: its plastic hinge is not part of the
   connection.

Here the bolts carry their nominal strength R<sub>ult</sub> (how the connection
behaves, not its design strength). It is all one run: the load goes up in the first
20 % and then the midspan turns with the load held.

![Moment-rotation curve (schematic)](img/en/corte_simple_curva.png)

The typical curve has three stretches: first the plate and the bolts deform
elastically; then the curve flattens while the bolts travel across the horizontal
clearance of the holes (the moment hardly grows); and once the bolts bear, the
moment rises again and bends over as the bolts approach their strength. From the
curve:

- **Rotation at the first bolt rupture**: when its deformation past the clearance
  reaches Δ<sub>max</sub> = 0.34 in.
- **Rotation at flange contact**: when the end of the bottom flange closes the gap
  between the beam and the support (the model has no contact: from there on the
  connection is no longer simple).
- **Available rotation** θ<sub>u</sub>: the first of the two (for the end plate,
  also the tensile rupture of a bolt), or the end of the curve. The check asks
  θ<sub>u</sub> ≥ required rotation (AISC 360-22 §B3.4a).
- **Stiffness** K<sub>s</sub> = M<sub>s</sub>/θ<sub>s</sub> at the service reaction
  (the largest ASD one, or the largest LRFD / 1.5): K<sub>s</sub>L/EI ≤ 2 is a simple
  connection, ≥ 20 fully restrained and in between partially restrained
  (Commentary B3.4). The check asks K<sub>s</sub>L/EI ≤ 2.

**Analysis › M-θ curve** shows it with the required rotation, the first bolt
rupture, the flange contact and the K·L/EI = 2 and 20 lines. It also goes in the
report, after the required rotation.

## In the interface

- **Geometry**: pages Configuration and shapes, Plate, Bolts, Beam end, Cope (with
  the check box that turns it on) and Rotation. Fields that do not apply are
  greyed out: lines and gage only for the extended plate, drop only with a girder,
  drift only with the check on. The 3D view shows the support, the beam with its
  cope, the plate and the bolts.
- **Loads**: service cases with V and P and their LRFD or ASD combinations, as in
  the other connections.
- **Analysis › Solve**: computes every combination, the geometry, the bolt layout
  and the required rotation, shown in the log and in **Required rotation**, and
  solves with CalculiX the combinations ticked in Loads. **Combination** and
  **Result** show the von Mises stress, the plastic strain, the displacement or the
  model in the 3D view. If the bolt layout cannot be built, the status bar says so,
  the layout block shows which distance is short and CalculiX does not run. **M-θ
  curve** shows the moment-rotation curve.
- **Checks**: the table with the Geometry and Bolt layout blocks first and then
  each combination; selecting a row shows its trace.
- **Report**: HTML, PDF and Word.

## Report

The report follows the common order: data, the finite element model and its mesh,
required rotation and moment-rotation curve, geometry, bolt layout, loads and, for each combination, first
the CalculiX model (results, plots and the checks with its forces) and then the
analytic checks with their calculation trace; at the end the summary,
recommendations, installation requirements and scope.

The recommendations protect ductility: to gain strength they suggest more bolts,
larger bolts or a longer plate before a thicker plate, because a thick plate stops
rotating.
