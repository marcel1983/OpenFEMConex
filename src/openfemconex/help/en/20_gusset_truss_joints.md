# Truss joints with a gusset plate

In many trusses the diagonals and the posts are not welded straight to the chord: they meet at a
**gusset**, a plate in the plane of the truss, and the gusset is joined to a **chord** that runs
through the joint or is spliced at it. The gusset gathers the forces of the members, balances them against each other
and hands to the chord only what is left.

In the Add connection dialog the three types (chord of two angles, of a tee and of an HSS tube) and
the two truss supports with a gusset (on a seat and against a column) are in the *Truss joints* family. Tubes welded without a gusset are another topic (*HSS truss
joints*), and so is the support with a bolted plate (*Truss-to-column support*).

The analytic design is that of the OpenConex engine
(`openconex.connections.truss`: `gusset_joint`, `chord_splice`, `seat` and `column_gusset`), which OpenFEMConex calls with the data of the project
(modules `gusset_joint_project` and `truss_end_project`). A **CalculiX model** (modules `gj_mesh` and `gj_fem`)
also solves the whole joint, the spliced chord (`gj_splice_fem`) and the supports on a seat
(`gj_seat_fem`) and against a column (`gj_column_fem`), and the larger of the two governs the verdict.
Codes: AISC 360-22, AISC Manual 16th ed. and AISC Design Guides 24 (2nd ed.) and 29. The sketches
in this topic are the program's own.

## Configurations

![Configurations](img/en/gj_configuraciones.png)

| Type | Members |
|---|---|
| K | Two diagonals, one on each side |
| N | A post and a diagonal, which leans to the right or to the left |
| KT | Two diagonals and a post between them |
| T | A post |

The **angle** is the one between the axes of the diagonal and of the chord, from 15° to 90°. Below
30° the program calculates the joint and warns: the gusset comes out long and its weld is hard to
reach. The post is always at 90°.

If the members of the real joint are below the chord, turn it over: in the program the side of the
gusset is always the upper one.

## Chord

![Types of chord](img/en/gj_cordon.png)

- **Two angles (2L)** back to back, with the gusset between their vertical legs. With unequal legs
  the longer ones hold the gusset, unless *short legs against the gusset* is checked.
- **Tee (WT, MT or ST)**, with the gusset in the plane of its stem.
- **Square or rectangular HSS**, with the gusset at the middle of a face. The larger side is in the
  plane of the truss unless the opposite is checked. Round chords are not included.

Without a chosen steel the program takes A572 Gr. 50 for angles, A992 for tees and A500 Gr. C for
HSS.

The program checks the **section of the chord on each side of the joint** with its axial force and
its moment, the shear and, in a bolted 2L, the net section. Buckling of the chord between joints
belongs to the design of the truss.

In an HSS chord the limits within which Design Guide 24 gives the strength of its face also count:
B/t up to 40 and F<sub>y</sub> up to 52 ksi. Outside them the joint does not pass. If the tube
**ends near the joint**, give the distance from the gusset to its open end.

## Joint of the gusset to the chord

- **Welded 2L**: fillets at the toes of the legs, on both sides of the gusset. With an empty length
  they run along the whole edge. A fillet at the heels greatly lowers the stress that the moment of
  the gusset leaves. To weld the toes the gusset must stick out of the legs; to weld the heels, it
  must be flush or slightly recessed.
- **Bolted 2L**: bolts through both legs and the gusset, in double shear.
- **Tee**: the gusset is butted to the edge of the stem. With an empty throat the weld has complete
  joint penetration (CJP) and is not checked; otherwise give its effective throat.
- **HSS**: a fillet on each side of the gusset, along all of its length. The moment of the gusset
  bends the face of the tube, which is flexible, and is what most often governs. With *the gusset
  passes through the tube* the strength for the normal force is doubled, but **not** the one for
  the moment, because there is no published value.

**If the joint to the chord does not pass, make the gusset longer** before enlarging the weld: the
stress of the moment drops with the square of its length.

## Members

![Joints of the members](img/en/gj_barras.png)

Each member is chosen on its own:

| Member | Joint |
|---|---|
| Double or single angle, welded | Fillets at the heel and at the toe of the leg, and a transverse one if asked for |
| Double or single angle, bolted | One or two lines of bolts in the longer leg |
| Slotted HSS or PIPE | The gusset enters the slot of the tube, with four fillets |
| Bolted HSS or PIPE | A plate welded in the slot of the tube and bolted to one side of the gusset |

The right diagonal repeats all the data of the left one, but for the angle, while *Same as the left
diagonal* is checked. Clearing it copies the data.

In welded angles the fillet at the **heel** should be longer than the one at the toe: the centroid
of the angle is nearer the heel and most of the force passes there. The eccentricity that is left
is not counted (§J1.7, static load). A **single** angle also has an eccentricity out of the plane
of the gusset, which the program warns about and does not calculate.

In each member the program checks yielding and rupture with shear lag, the fillets or the bolts,
block shear and the base metal. **Bolts closer than 2⅔ diameters, or nearer to an edge than Table
J3.4 allows, are an error**: the joint does not pass even if its strength is enough.

## Size and position of the gusset

![Geometry of the joint](img/en/gj_geometria.png)

With the geometry fields empty the program gives the size:

1. It brings each member as near to the node as the requested **clearance** to the chord and to its
   neighbours allows. If the post clashes with a diagonal, the post moves away; if two diagonals
   clash, both move alike.
2. It takes the **edges** of the gusset at the chord to below the joints of the members, and past
   the bolts in a bolted 2L chord.
3. It closes the **outline** around the joints, with what is asked for beyond each of them and at
   their sides.

The dimensions are rounded to 1/4 in or 5 mm. To set one, type it: *from the node to the end of the
member*, or the left or right edge. Each page shows the geometry that comes out, and the 3D view
follows every change.

If a typed dimension makes two members clash, takes one into the chord or leaves a joint outside
the gusset, it is an error and the joint does not pass.

## How the force travels

The gusset hands to the chord the **resultant** of the members: a force along the chord, another
one normal to it and a moment. The force that the chord already carried goes through the chord and
not through the gusset.

The moment is there even when the axes cross at the node, because the node is on the axis of the
chord and the weld or the bolts are at the edge of the gusset. It is the force along the chord times
that distance. In a K joint with one diagonal in tension and the other in compression the two
components along the chord add up, and that moment is large.

If the axes do **not** cross on the axis of the chord there is one more moment:

- *Eccentricity: from the node to the crossing of the axes* moves the axis of a member along the
  chord.
- *From the edge of the gusset to the node* moves the node into or out of the chord. It is often
  placed on the bolt line or the gage line of the chord instead of its axis.

The moment of those eccentricities goes into the gusset and its joint, and half of it goes to the
chord on each side of the node. The nearer the axes are to crossing at one point, the lighter the
joint.

## Limit states of the gusset

![Sections of the gusset](img/en/gj_cartela.png)

| Check | What it looks at | Reference |
|---|---|---|
| Whitmore: yielding and rupture | The width that takes the force of each member, spreading 30° from the start of its joint | §J4.1; Manual, Part 9 |
| Whitmore: buckling | The unsupported strip between the compressed member and the chord, with K = 0.65 | §J4.4; Guide 29 |
| Partial shear plane | The plane beside a compressed diagonal, along the chord or the neighbouring member | NCHRP 12-84 |
| Between the members | The section of the gusset between two members, with axial force, shear and moment, and buckling of its free edge | Manual, Eq. 9-1; Guide 29 |
| Along the chord | The edge of the gusset with axial force, shear and moment; in a bolted chord, also rupture through the holes | Manual, Eq. 9-1; §J4.2 |
| Joint to the chord | Fillets, bolts or throat, and the base metal of the chord | §J2.4, §J3, §J4 |
| Face of the HSS chord | Plastification by the force and by the moment, added, and shear of the wall | Guide 24; §J4.2 |

**The partial shear plane is not in AISC 360-22 under that name.** It comes from the tests of bridge
gussets of the NCHRP 12-84 project: in a compact gusset the zone beside a compressed diagonal can
yield in shear before the Whitmore section buckles. The program uses 0.60 F<sub>y</sub> L t / cos θ
with the AISC factors for compression (φ = 0.90, Ω = 1.67). It is a decision of the program: it
**counts in the verdict**, and the report says so.

**What to change if it does not pass.** Each failing check brings its recommendation. The report
also searches for the changes that make the joint pass in every combination: a thicker gusset, a
longer one, more weld or bolts at the chord, or a chord of more thickness. If none is enough on its
own, it searches for several together. If nothing turns up, another member or another chord is
needed.

## Chord spliced at the joint

![Spliced chord: section at the cut](img/en/gj_empalme.png)

With *Chord spliced at the gusset* ticked, on the *Chord splice* page, the chord is cut at the joint
and the gusset joins it. It is for 2L and tee chords; an HSS chord is spliced away from the joint, with
the HSS splices. The two pieces may have different sections and a **slope**, as at a ridge or in a
kinked chord.

**The gusset alone works badly at the cut.** It takes the whole force that goes from one side to the
other, but that force runs along the axis of the chord, near its edge. The gusset is in tension and
bending at once, and the stress at the edge is several times the average. A thicker gusset helps little,
because the eccentricity stays the same.

The **plate under the outstanding legs** is optional. It joins the outstanding legs of both pieces,
bolted or welded, and brings the centre of the section close to the force. In the figure, the largest
stress of the gusset goes from 419 to 154 MPa. If you remove it, the program says so and checks the
gusset alone.

How the cut is designed:

1. It cuts the joint and adds up everything on one side: the chord and the members. A member that
   crosses the cut is counted on the worse side.
2. It takes the gusset and the plate as **one elastic section**, with that force N and its moment M:
   σ = N/A − M (w − w<sub>c</sub>)/I.
3. It compares the stress at the edges with yielding or, in compression, with buckling between the
   first fasteners; and the net section with rupture.
4. The plate takes its share of the force through the outstanding legs. The rest, with the moment that
   is left, enters the gusset through the vertical legs or the stem of each piece.

**This method is not in AISC 360-22.** It is that of project NCHRP 12-84 for bridge gussets, with the
AISC strengths, and the report says so. Contact between the two pieces is not counted, even if they are
milled to bear.

If the faces of the two pieces are at different heights (*Shift between the heels*), the program adds a
**filler**. Above 1/4 in it reduces the strength of the bolts, unless the filler goes on beyond the
plate (§J5.2). With different slopes the plate is bent at the cut, and the kink pulls on its bolts.

| Check | What it covers | Reference |
|---|---|---|
| Cut of the chord | Stress and rupture of the gusset and of the plate, and shear of the gusset | NCHRP 12-84; §J4 |
| Each piece to the gusset | Fillets, weld of the stem or bolts, block shear and base metal | §J2.4, §J3, §J4 |
| Each piece to the plate | Bolts or fillets, block shear and the force that the legs can give | §J2.4, §J3, §J4, §J5.2 |
| Each piece | Axial force with moment, shear and rupture with shear lag | §H1.1, §G3, §D2 |

## Support on a seat

![Support on a seat: reaction and eccentricity](img/en/gj_asiento.png)

The type *Truss support on a seat* is the end of the truss: a diagonal, or a post and a diagonal, with
its gusset, and the chord that bears. The chord **ends to the left** of the node.

- **Bottom chord**: it bears on the face away from the gusset. The seat may go under the node.
- **Top chord**, with the truss hanging: it bears on the face of the gusset, so the seat starts where
  the gusset ends, and it always has a plate welded to the chord.

The **reaction** R and the horizontal force H are not given: they come from the equilibrium of the
members and the chord. The reaction acts at the middle of the seat. **If the seat is not under the
node, the reaction bends the chord** with the moment R·e, plus that of H times its distance to the
axis. The chord takes all of it, unless a share is given to the diagonal; the diagonal is then checked
with it.

The seat may be:

- **Fixed**: H goes through the bolts or the anchors.
- **Sliding**: with long slots, so that the truss can expand. Only friction goes through. If H is larger
  than μR it fails; if μR is larger than H, the program uses μR. An H below 1 % of the largest force is
  taken as rounding of the data. The bolts still take uplift.

Over the seat, the vertical legs, the stem or the walls of the chord are checked as the web of a beam at
its support. The strip of the gusset over the seat is checked for buckling with K = 1.2, because nothing
holds it at the top. If they are not enough, add **stiffeners**: a pair, on both sides of the gusset.

| It bears on | What is checked below |
|---|---|
| Cap plate of a W or HSS column | Wall of the column, its fillet, and the plate under uplift |
| Flange of a W beam | Web under the reaction; web and flange under uplift |
| Concrete | Bearing (§J8), bending of the plate or of the legs, and headed anchors (ACI 318-19 Chapter 17) |

The anchors are only checked with **LRFD** combinations. With ASD the joint fails and the report says
so. The column, the beam and the pedestal are not checked as members. On a beam that runs across the
truss use two rows of bolts, one on each side of its web.

An HSS chord needs a bearing plate wider than the tube, with the bolts outside it, and its open end far
from the gusset (limit of Design Guide 24).

## Support against a column

![Support against a column: forces at the edge](img/en/gj_columna.png)

In the type *Truss support against a column* the chord and one or two diagonals meet at a gusset joined
to the **flange** or to the **web** of a W column, without a seat. The chord is one more member; the
angles of the diagonals are measured from it.

| Joint | How it is |
|---|---|
| Fillet welded | The gusset reaches the column, with a fillet on each side |
| Bolted single plate | A plate welded to the column and bolted to the gusset |
| Bolted double angles | Two angles, bolted to the gusset and to the column |
| End plate | A plate welded to the edge of the gusset and bolted to the column |

**Where the node is** decides what takes the moment of the eccentricity:

- *At the face of the column*: the joint works as a hinge and the moment goes to the **column**. The
  report gives it in each combination; add it to the design of the column.
- *On the axis of the column*: the joint takes the shear times the distance from the face to the axis.

The program checks the joint with N, V and M; the edge of the gusset; and the flange or the web of the
column: yielding, crippling, bending of the flange in tension and, in the web, its yield lines. If there
is **another equal truss on the other side of the web**, tick it: the force is balanced and the web does
not bend.

The type *Truss-to-column support*, of another family, is different: there the members meet at a plate
with stiffeners bolted to the column, without a gusset.

## CalculiX model

The model covers every joint of this topic. It has a segment of the chord, the gusset and the real end of each member: the angles with
their fillets or their bolts, or the tube with its slot (and its plate, when it is bolted). The steel
is elastic-plastic, with its nominal F<sub>y</sub>. Away from the joint the chord and the members
stay elastic. The bolts, the fillets and the contact are modelled as in the *Braces at a beam-column
joint*, the topic that explains them.

- **Loads**: the force of each member goes on its end, along its axis. The load at the node (F0 and
  H0) goes on the axis of the chord. The two cuts of the chord take the axial force and the moments
  that equilibrium gives; the moment of the members about the axis goes by halves to each side, as in
  the analytic design.
- **Supports**: the chord is supported at its two cuts and is free to lengthen. There it does not
  move sideways or twist. The end of each member **does move** out of the plane of the truss, and
  that is how the gusset buckles.
- **Initial bow**: the gusset has one of 1/200 of its unsupported length, at least 2 mm. With it the
  model finds the buckling without other help.
- **Joint to the chord**: the fillets or the bolts of the 2L, the throat of the tee and the fillets of
  the HSS are elements of their own. A CJP weld joins the two parts and is not checked.
- **HSS chord**: the wall of the tube has two elements through its thickness, which follow the bending
  of the face well, and rounded corners. The gusset pulls on the face through the fillets alone: the
  bearing of its edge on the tube is not counted. A gusset that passes through the tube has fillets on
  both faces.
- **HSS that ends near the joint**: with a *distance to the end* and no forces of the chord on that
  side, the tube of the model ends there, open, and is supported on the other side alone.

- **Spliced chord**: both pieces end at the cut, each with its slope, and **do not touch**: the whole force
  goes through the gusset and the flange plate. The plate is joined to the flanges by its bolts or its
  fillets and bears on them by contact; when the chord has a kink, it is bent. The filler is part of the
  plate. Each piece carries at its end the axial force, the shear and the moment of statics.
- **Support on a seat**: the model includes what is below. Of a **column**, its cap plate, its fillet and a
  stub fixed at its lower end, 1.2 times the side of the section long. Of a **beam**, a segment fixed at
  both cuts, or at one if it ends next to the seat. The **concrete** is an elastic block up to the given
  edges, which does not crack. The chord or its plate only **bears**: there is contact, without friction,
  and the bolts or anchors take H and the uplift. In a sliding seat the bolts take no shear; the chord is
  held along its axis and the seat is pushed by the friction. The cut of the chord carries the force, the
  shear and the moment that put the reaction at the middle of the seat, as in the calculation. In uplift
  that cut does not move vertically.
- **Support against a column**: the model has a segment of the column, which goes on past the gusset and is
  **pinned** at both ends, without the axial load of the column itself. The members are loaded at their
  ends, the chord too. The gusset reaches the column with its fillets, or with the plate, the angles or the
  end plate of the design, their bolts and the contact between the parts. The bolts have no slack or
  pretension. When the column **ends** at the joint, its segment stops 25 mm above it and is held there at
  the back flange alone (at both flanges, in a joint to the web). With **another truss on the other side**
  of the web, the middle of the web does not move.

The report compares the normal force, the shear and the moment on the edge of the gusset with those
of statics. They come from equilibrium and **must agree**, within about 1 % in the moment.

In a spliced chord it compares the force of each piece, which must also agree, and that of the **plate at the
cut**, which may differ. The calculation takes the gusset and the plate as one section. In the model the
bolts of the plate give a little and the gusset takes what the plate leaves. In the example, the welded plate
gets 267 kN, almost the 270 of the calculation; the bolted one, 99 of 278. That is why the larger of the two
results always governs.

In a support on a seat it also compares the **reaction** and the force **H** of the bolts, and gives the
point where the pressure acts. The moment on the edge of the gusset may vary a little because the support
gives. With stiffeners, N and M on that edge are different, because a part of the reaction enters the gusset
through them.

In a support against a column it compares N, V and M on the **edge of the gusset at the column**. N is normal
to it and V goes along it.

The checks of the FEM are:

- **Bolts**: their deformation against the ultimate one (0.34 in, Manual Part 7).
- **Fillets and throat**: the force on the line against its strength. At the chord the force along
  the line is taken as its mean, and the one across it as the straight line that best follows it.
  This leaves out the elastic peaks at the ends, which a fillet spreads as it deforms. On an HSS the
  two fillets also push against each other across the gusset; that pair carries no load of the joint
  and is not counted.
- **Bolts of the flange plate and of the seat**: also their tension together with the shear (§J3.8). In the
  model the tension includes the **prying** of the plate or of the flanges of the chord.
- **Fillets of the seat**: those of the bearing plate, the stiffeners and the column to its cap plate.
- **Joint to the column**: the bolts of the gusset, those of the column (in shear, and in tension together
  with the shear, with the prying of the plate, the angles or the flange) and the fillets of the gusset or
  of the plate. A plate or a web that bends makes the two fillets of the gusset push against each other, as
  on an HSS; that pair is not counted either.
- **Concrete and anchors**: with the forces of the model and the same formulas of the calculation (§J8 and
  ACI 318-19 Chapter 17). All the anchors are taken as the most loaded one. Only with LRFD combinations.
- **Face of the HSS chord**: how far the middle of the face moves in or out with respect to the sides
  of the tube, up to 3 % of the width of the chord. It is the limit of the IIW and CIDECT, not of AISC.
- **Plastic strain** of the gusset, the chord, the members, the plates of the tube and of the flanges, the
  seat, the supporting column or beam and the plate or angles that join the gusset to the column: up to 5 %.
- **Load reached**: when the gusset buckles or a section yields completely, the model takes no more
  load. The report gives the part that was reached and the joint fails.

Buckling of the members and of the chord between joints is not in the model, because it belongs to
the design of the truss.

## Force-displacement curves

With *Curves of the joint with CalculiX* ticked in *Joint and chord*, Solve adds a model in which one
diagonal **pulls** while the other **pushes**, as they work in the truss. It gives one curve per
member. When the two diagonals differ, the opposite case is solved as well. In a KT joint the post is
free; in a T joint the post works alone, in tension and in compression.

In a **spliced chord** the curves are others: the model pulls both pieces of the chord and, in another run,
pushes them, without force in the members. The displacement is the elongation between the ends of the gusset
or of the plate. In the example with a 2L chord, the tension reaches 1336 kN with the plate and 951 kN
without it.

In a **support on a seat** the curves are those of the members, with the truss on its support and the chord
held at its cut. The member pushes on the seat and, in another run, lifts it. Without bolts in the seat there
is no uplift curve.

In a **support against a column** the chord counts as one more member: one run pulls the diagonal while it
pushes the chord, and another does the opposite. With two diagonals they do the work and the chord is free.
The displacement is measured from the axis of the column, so it includes the bending of its flange or web.

In the curves of the members the displacement is that of the end of the member relative to the axis of the chord, without the
elastic stretch of its segment. K<sub>i</sub>, the secant stiffness at a third of the maximum, serves
as an axial spring in the model of the truss. The curves use nominal strengths, without factors. The
strength P<sub>u</sub> is marked where a bolt reaches its ultimate deformation, a fillet its nominal
strength, the face of an HSS chord 3 % of its width or the force stops growing; the curve goes on a
little further. They do not enter the verdict. Each model may take several minutes; they can be left
unticked while the design is being refined.

## Loads and report

![Signs of the forces](img/en/gj_signos.png)

Each load case carries, from the analysis of the truss:

- **P left**, **P post** and **P right**: force of each member, positive in tension.
- **N0**, **M0** and **V0**: axial force, moment and shear of the chord **to the left** of the
  joint. M0 is positive if it compresses the side of the gusset, and V0 if it points to it. The
  right side comes from equilibrium. Without V0 in any case, half of the normal force goes to each
  side. In a
  spliced chord with a kink, that force includes the one left by the change of direction of the chord.
- **F0** and **H0**: load applied at the node (a purlin, a hanger), normal to the chord and along
  it.

In a **support on a seat** there are only the members, N0 and V0, which are those of the chord on the side
of the span. In a **support against a column** there are only the members, with the chord among them (P
chord).

The ASCE 7 combinations are generated from the types of load, in LRFD or ASD, and others can be
added. Those solved with CalculiX are ticked in the same table. The report (HTML, PDF and Word) gives
the data with the geometry that comes out, the loads, the layout of bolts and welds and, for each
combination, the results of the CalculiX model, the forces of the joint and the checks with their
trace; at the end, the summary, the recommendations and the requirements for
fabrication and erection.

Buckling of the members, fatigue and the seismic requirements of AISC 341 are not checked. Two
parallel gussets are not included either.

## Validation

No joint of this type fully solved with AISC 360-22 was found, so the engine was checked **in
parts**: with Example 5.9 of Design Guide 29 (forces at the edge and between the members, and free
edge), with Examples 7.2 and 8.1 of Design Guide 24 (slotted HSS and longitudinal plate on the face
of an HSS) and with hand calculations for the rest. The difference with the examples is 1 % or less
(1.5 % in one force). The details are in the technical documentation of OpenConex (*Validación*).

For the **spliced chord** and the **supports** no complete published example and no tests to failure were
found. The section at the cut was checked with the formula of the NCHRP 12-84 report and by hand; the
reactions, by statics; and the web, the anchors, the column and the beam use functions already validated in
the other connections.

There is no published value to compare the moment on the face of the HSS chord, its sum with the
force or the partial shear plane with the AISC factors.

The CalculiX model was checked as follows:

- **Equilibrium**: in the seven joints of the example, the forces on the edge of the gusset agree with
  statics. The shear is the same and the moment differs by less than 1 %, except in the T joint with an
  HSS chord, where it is almost zero (0.5 and 0.6 kN·m).
- **Mesh**: with the loads of the example, going from elements of 20 mm to 12 mm, the utilisation of
  the welds of two joints (2L and tee) changes by less than 2 %.
- **Face of the HSS chord**: joints with a 1/2 in gusset taken until the face moves 3 % of the width of
  the tube, compared with the **nominal** plastification of the face (Design Guide 24, Table 8-2):

| Chord | Joint | Gusset | Elements (mm) | Model (kN) | Formula (kN) | Model / formula |
|---|---|---|---|---|---|---|
| HSS8X8X1/4 | T, 190 mm long | On the face | 20 | 80 | 74 | 1.08 |
| HSS8X8X1/4 | T, 190 mm long | On the face | 12 | 71 | 74 | 0.96 |
| HSS8X8X1/4 | T, 190 mm long | Through | 20 | 158 | 148 | 1.07 |
| HSS8X8X1/2 | K, 490 mm long | On the face | 20 | 688 | 795 | 0.87 |
| HSS8X8X1/4 | K, 490 mm long | On the face | 20 | 151 | 200 | 0.76 |
| HSS8X8X1/4 | K, 490 mm long | On the face | 12 | 137 | 200 | 0.69 |

In the T joint the force is normal to the face and the model follows the formula. In the K joint the
gusset hands over a moment and the model reaches 3 % at a load 13 to 31 % **lower** than the formula,
the lower the thinner the face. The face is more flexible at the ends of the gusset. In those cases the model governs.

- **Spliced chord**: in both examples the force of each piece agrees with statics (within 1 kN) and, from
  the fast mesh to the normal one, the welds change by less than 2 points. There are no tests to compare
  with, so the **gusset alone** was compared with its plastic force by hand (a rectangular section with the
  force on the axis of the chord). With 3/8 in and 4 in between the pieces, the model reaches 689 kN and the
  formula gives 637. With 1/2 in between the pieces the model gives more, 1022 kN against 850 with a 1/2 in
  gusset, because such a short strip cannot narrow and the steel hardens. The method of the cut is elastic
  and lower: 521 kN in that case. That is why it usually governs without the plate.
- **Support on a seat**: in 21 configurations (column, beam and concrete, fixed and sliding seat, with and
  without a plate, uplift and horizontal force) the reaction and H agree with statics. There are no tests to
  compare with, so three tee chords were taken to their maximum load with a very strong diagonal. The table
  gives the **reaction** in kN and the nominal strengths. The calculation takes the yielding of the web
  spread to one side only (Eq. J10-3), because the seat is near the end of the chord:

| Chord | Seat | Gusset | Model | Yielding, one side | Yielding, both sides (J10-2) | How the model fails |
|---|---|---|---|---|---|---|
| WT6X25 | 1.5 in | 5/8 in | 564 | 358 | 592 | The stem yields |
| WT6X13 | 2 in | 1/2 in | 291 | 189 | 276 | The stem bends to one side |
| WT6X13 | 3 in | 1/4 in | 242 (228 with the normal mesh) | 240 | 326 | The stem and the gusset buckle |

In these models the chord goes on 60 to 80 mm past the seat, and that steel helps too. In the last case the
strip of the gusset gives 386 kN with the formula, which does not count the thin stem below it. With a thin
gusset and a thin stem the model may give less than the calculation, and then the model governs.

- **Support against a column**: in 14 configurations (flange and web, the four types of joint, a column that
  ends, another truss behind, one and two diagonals) N, V and M on the edge of the gusset agree with statics.
  With a single plate the shear differs by 1 %. In the two supports of the example the utilisations of
  the fast mesh and the normal one differ by 0.01 at most. There are no tests to compare with here either. Three
  joints to a W10X49 column were taken past their yielding, pulling the chord alone (kN, normal mesh, nominal strengths):

| Joint | Model | Governing formula | Model / formula |
|---|---|---|---|
| Welded to the web | 133 | 114, yield lines of the web (Design Guide 29) | 1.17 |
| 3/8 in end plate at the web | 184 | 198, bending of the plate (Manual Part 9) | 0.93 |
| 3/8 in end plate at the flange | 257 | 198, bending of the plate (Manual Part 9) | 1.30 |

It is the load where the first straight line of the curve meets the one after yielding. Past it the plate and
the web work as a membrane and the force goes on rising. In the second case the plate and the web give at the
same time (the web alone gives 230 kN), so the model falls a little below: each formula looks at one part.

- **Buckling of the gusset**: four K joints with a WT9X48.5 chord, 2L5X3X1/2 diagonals and an A36
  gusset, taken to their maximum load and compared with the **nominal** strength of the Whitmore
  strip (§J4.4 with K = 0.65):

| Gusset | From the node to the tip of the member | Fast mesh (kN) | Normal mesh (kN) | Formula (kN) | Normal mesh / formula |
|---|---|---|---|---|---|
| 1/8 in | 20 in | 78 | 67 | 63 | 1.06 |
| 1/4 in | 20 in | 303 | 272 | 364 | 0.75 |
| 1/4 in | that of the program | 419 | 381 | 404 | 0.94 |
| 3/8 in | 20 in | 647 | 559 | 650 | 0.86 |

With thin gussets the model gives **less** than the formula, by up to 25 %. The model lets the tip of
the member move out of plane, and K = 0.65 assumes that the strip is held better. The larger of the
two utilisations governs, so in those cases the model does.

**If buckling governs, use the normal mesh** (untick *Fast mesh* in Analysis): the fast one gives a
load 10 to 16 % higher. With elements of 9 mm, the second case of the table gives 282 kN, 4 % more
than with the normal mesh.

**Gusset tests.** The table above compares with a formula. The model was also compared with the six
compression tests of Oregon State University (report OTREC-RR-12-03, 2012): bridge joints with two A36
gussets of 60 × 86.5 in that buckle next to the compression diagonal. One gusset was modelled with half
of the load, the measured steel, the measured initial bow and elements of 40 mm:

| Test | Gusset | Diagonal | Initial bow (in) | Test (kips) | Model (kips) | Model / test |
|---|---|---|---|---|---|---|
| 1 | 1/4 in | Stiff | 0.12 | 291 | 279 | 0.96 |
| 2 | 1/4 in | Stiff | 0.05 | 325 | 275 | 0.85 |
| 3 | 3/8 in | Stiff | 0.38 | 545 | 565 | 1.04 |
| 4 | 1/4 in | Flexible | 0.11 | 256 | 273 | 1.07 |
| 5 | 3/8 in | Flexible | 0.15 | 579 | 599 | 1.04 |
| 6 | 3/8 in | Flexible | 0.37 | 498 | 569 | 1.14 |

The mean is 1.02. **The model follows the tests**, with these differences:

- In tests 4, 5 and 6 the diagonal was about fourteen times more flexible out of plane. The model does not
  let the tip of the member turn, so it gives up to 14 % more load.
- The members of the tests were tubes bolted between the two gussets. In the model they are slotted and
  welded, with the same width and length of the joint, and the chord is a tube with a through gusset.
- In tests 1 and 3 the other members were also loaded in part of the cycles; the model has only the
  compression diagonal and the one that balances it.

The Whitmore strip with K = 0.65 gives 76 and 258 kips in these gussets, between a quarter and a half
of the test, because it measures the unsupported length up to the chord and does not count the help of the adjacent
members. As the larger of the two utilisations governs, the formula does in gussets like these.

No tests with complete data of a gusset on the face of an HSS chord were found. The mesh of the tube is
that of the *HSS truss joints*, which was compared with tests.
