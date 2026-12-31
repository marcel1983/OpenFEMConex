# Braces at a beam-column joint

A **vertical brace** reaches the corner between a beam and a column through a **gusset**
welded or bolted to the beam and also connected to the column. It is the usual joint of a braced
frame. The connection takes one or two braces, one above the beam and one below, on one side
of the column and in the same plane. The force of each brace is shared between the beam and
the column, and every part is checked with its share.

In the Add connection dialog it is in the *Braces* family. Braces that reach a base plate
are another topic (*Braces at the base plate*), although the end of the brace and the gusset
are checked with the same engine.

Every combination is calculated in two ways. The analytic checks are those of the OpenConex
engine (`openconex.connections.bracing`), called by OpenFEMConex with the project data (module
`openfemconex.bracing_project`). A **CalculiX model** (modules `ar_mesh` and `ar_fem`)
solves the same joint, bolted or welded, at the column flange or web. The larger ratio of both methods
governs, and when one fails the connection fails. Codes: AISC 360-22 (Chapters D, E and J), AISC Manual 16th ed. (Parts 7, 9, 10, 12 and 13)
and Design Guide 29. The sketches of this topic are the program's own drawings.

## Configurations

![Configurations](img/en/ar_configuraciones.png)

| Type | Gusset to column | Beam to column (template) |
|---|---|---|
| C-1 | Single plate welded to the column and bolted to the gusset | Single plate |
| C-2 | Double angles bolted to the gusset and to the column | Double angles |
| C-3 | Fillets on both faces of the gusset | CJP welded flanges and bolted web plate |

Another type of the dialog is the joint **to the column web**, which starts with double
angles, and two more reach an **HSS column**, with the gusset on the face or through (see *HSS column*). Everything can be changed later in *Shapes*: the beam connection is chosen apart
from that of the gussets, and both gussets use the same kind of connection to the column.

With single plates or double angles the gusset rotates a little with the beam and the
connection to the column behaves as a flexible edge. With fillets both edges are rigid, and
the beam should have welded flanges so that the gussets do not act as the haunch of a simple
connection.

## Forces on the edges of the gusset

![Forces on the edges](img/en/ar_fuerzas.png)

The program uses the **uniform force method** (Manual, Part 13). With θ the angle of the
brace from the vertical, e<sub>b</sub> half the beam depth and e<sub>c</sub> half the column
depth (0 when the joint is at its web), it looks for the points of the edges where the
forces can pass without moment, at a distance α from the column and β from the beam:

- α − β tan θ = e<sub>b</sub> tan θ − e<sub>c</sub>
- r = √[(α + e<sub>c</sub>)² + (β + e<sub>b</sub>)²]
- to the beam: shear H<sub>b</sub> = P α / r and normal force V<sub>b</sub> = P e<sub>b</sub> / r
- to the column: shear V<sub>c</sub> = P β / r and normal force H<sub>c</sub> = P e<sub>c</sub> / r

The actual centers of the connections, ᾱ and β̄, seldom satisfy the first equation. The
difference becomes a moment: M<sub>b</sub> = V<sub>b</sub> (α − ᾱ) on the beam edge and
M<sub>c</sub> = H<sub>c</sub> (β − β̄) on the column edge. When the gusset is bolted to the
column, the whole moment stays in the connection to the beam; when it is welded, both edges share
it with the smallest eccentricities. **To reduce M<sub>b</sub>**, change the length of the
gusset on the beam or its height on the column until ᾱ gets close to α: the report gives the
forces and the moment of every edge.

The beam-to-column connection takes its own reaction and what the gussets leave in it:

- shear V = R − V<sub>b,upper</sub> + V<sub>b,lower</sub>
- axial force T = N + H<sub>b,upper</sub> + H<sub>b,lower</sub>

R is the beam reaction, N its axial force beyond the gussets, and each component has the
sign of its brace.

**Special cases** (data of each gusset):

- **Work point away from the member axes** (case 1): x from the column face and y from the
  beam flange. With 0 and 0 the brace points at the corner. The moment P·e that appears is
  shared between the beam (η) and the column (1 − η); when empty, η comes from the plastic
  moduli. The report gives these moments: add them in the design of the beam and the column.
- **Fraction of V<sub>b</sub> moved to the column** (case 2): relieves the beam connection
  when V<sub>b</sub> adds to a large reaction. In exchange V<sub>c</sub> grows and a moment
  appears on the beam edge.
- **Gusset connected only to the beam** (case 3): clear *Connected to the column*. The beam
  takes the whole force; at the column flange it needs a beam with CJP flanges, because its
  connection also takes a moment.

## Shapes and materials

The beam is a W shape and the column a W or a square or rectangular HSS (see *HSS column*). *The column ends at the joint* reduces the strength of
the column web under concentrated forces (§J10.2 and §J10.3), because there is no column
above to help. The steel of the gussets, plates and angles is a single one, and the
electrode is used for every fillet.

## Brace

- **HSS or PIPE, slotted and welded**: the gusset goes into the slot and is welded with four
  fillets. The slot clearance (its width minus the gusset thickness) takes area away:
  A<sub>n</sub> = A<sub>g</sub> − 2 t (t<sub>g</sub> + clearance), and the factor U of Table
  D3.1 drops when the fillets are short.
- **HSS or PIPE bolted with a plate in its slot**: the tube is shop welded to a plate, and the
  plate is bolted to the gusset on site (see *HSS bolted with a plate*).
- **Single or double angle**: bolted to the gusset through its longer leg, with one or two
  lines of bolts. U is the larger of 1 − x̄/l and the table value for three or more bolts.
- **W shape joined at its web or at its flanges**: the brace ends before the gusset and other
  parts carry the force (see *W-shape brace*).

The **angle** is measured from the horizontal (15° to 75°) and the **end** is the distance,
along the axis of the brace, from the work point to the start of the brace. When the end is
too close, the brace hits the beam, the column or the plate of the gusset, and the program
flags it as an error; when it is too far, the gusset grows and its compression strip is
longer.

For bolted braces, the program also checks the spacing and edge distances of the bolts (§J3.4 to
§J3.6) in the brace and in the gusset.

## HSS bolted with a plate

![Bolted connections](img/en/ar_empernados.png)

The plate goes into the slot of the tube, with four fillets, and is bolted to **one side** of the
gusset with one or two lines of bolts in single shear. No site weld is needed. In exchange, the
force goes from the gusset to the plate with an **eccentricity** e = (t<sub>p</sub> +
t<sub>g</sub>)/2, which bends both parts out of plane. Its own data:

- **thickness** and **width** of the plate: the width must leave room for the fillets on each side
  of the tube;
- **from the last bolt to the tube**: the free length of the plate. A short one bends less, but the
  tube must not touch the gusset (at least 10 mm between them);
- the bolts, in the *Bolts* fields. The *end of the brace* is here the end of the plate.

The checks cover the plate (yielding, rupture, block shear and shear next to the fillets), the bolts
(shear, and bearing on the plate and on the gusset) and the tube as in the slotted one. With the
brace in **compression**, the plate and the gusset work together as a column that can sway sideways
(K = 1.2), with a length equal to the Thornton average plus the part up to the tube. The moment P·e
is shared by both according to their stiffness, b·t³, with at least 10 % in each; it is amplified by
buckling and combined with the axial force (§H1.1). The method follows Tech Note TN003 of the
Australian Steel Institute, with the strengths of AISC 360. **It often governs**: to improve it,
increase the thicknesses of the plate and the gusset, which should be similar, or move the end
closer to the corner. In tension, the bending from the eccentricity is only in the CalculiX model.

In an SCBF, where the brace must buckle, the HSS welded to the gusset is better: the eccentricity
concentrates the deformation in the plate. The program calculates it, but warns in the report.

## W-shape brace

![W-shape brace](img/en/ar_perfil_w.png)

The **web** of the brace is in the plane of the gusset. The shape ends before it and the force goes
through parts bolted to the gusset, which are given on the *W parts* page:

- **Joined at the web**: on each side, a **tee** (its flange against the web of the brace and the
  gusset) or **two angles** back to back. It is the simplest joint, for moderate forces. The flanges
  are not connected, so the factor U reduces the net section. Plates alone on the web are not
  offered: they have little stiffness in compression.
- **Joined at the flanges**: four **angles** on the outer faces of the flanges, two per flange, one
  on each side of the gusset. It suits large forces, because most of the area is in the flanges.
  With **plates on the web** both the flanges and the web are connected, U = 1, and the
  force is shared by areas: 2 b<sub>f</sub> t<sub>f</sub> / A<sub>g</sub> to the flanges and the rest
  to the web. Without plates, the whole force goes through the angles.

The parts are **bolted or welded** to the brace, and always bolted to the gusset. The bolts are those of the
page of the brace. The *end of the brace* is here the end of the parts, the one nearest the work
point, and *from the bolts of the gusset to the brace* sets where the W shape ends: it must not
touch the gusset (at least 10 mm between them).

What is checked:

- **Brace**: yielding; rupture with U of Table D3.1; block shear of the web and the flanges; bolts
  in its thickness.
- **Parts**: yielding, rupture, block shear, bolts or fillets, and compression in the length between
  the gusset and the brace (K = 1.2, with the least radius of gyration).
- **Gusset**: bolts and block shear of each group, the strip that takes the force of each flange, and
  the Whitmore section, which adds the strips of the groups without counting twice where they cross.
- **Fillers**: when the gusset and the web have different thicknesses there are fillers. Over 1/4 in
  in total, they lower the shear strength of the bolts (§J5.2); for welded parts, their thickness is
  taken off the fillet.
- **Eccentricity of the flange angles**: it is left out when the distance between the centers of
  their two bolt groups is at least 4 times the gage (Thornton). Otherwise the program flags an
  error.
- **Room**: the web parts fit between the fillets of the rolled shape, the angles fit on the flange
  and the nut fits next to the web.

With welded parts, the **transverse fillet** at the end of each part keeps longitudinal fillets alone
from lowering the factor U (Table D3.1); its strength is not counted.

For earthquakes, see *Seismic design*. The CalculiX model is described in *CalculiX model*.

## Gusset

The outline builds itself: it starts from the *length on the beam* and the *height on the
column* and closes around the brace joint, with what is asked for beyond it along the brace
and on each side. The *corner clip* leaves room for the weld of the beam; the fillets start
there.

- **Whitmore section**: the force spreads at 30° on each side of the joint. The width counts
  only the part that falls inside the gusset.
- **Buckling**: with the brace in compression, a strip of that width, with a length equal to
  the average of three lines to the welded or bolted edges (Thornton), works as a column with
  the factor K of the data (0.65 unless changed). In the SCBF capacity combinations the length
  is the one on the axis of the brace when it is longer than that average: the clearance for the
  rotation lengthens the gusset on the axis.
- **Connection to the beam**: welded with fillets or bolted with double angles (see *Gusset bolted
  to the beam*).
- **Fillets to the beam**: they take shear, normal force and moment together. The demand is
  the larger of the peak and 1.25 times the average, so that the fillet can redistribute.
- **Edges**: the section of the gusset next to each edge is checked with the interaction of
  shear, normal force and moment of the Manual (Part 9).

## Gusset bolted to the beam

Two angles, one on each side of the gusset, are bolted to it and to the beam flange. This is chosen
in *Connection to the beam* of each gusset, together with the *bolts per line*, the distance *from
the column face* to the angles and the *gap* between the gusset and the flange. The angles are
described in the page *Gusset to the beam* (they are the same above and below) and use the bolts of
*Gusset to the column*.

- The connection takes the shear H<sub>b</sub>, the normal force V<sub>b</sub> and the moment
  M<sub>b</sub>. The moment is added to the normal force as the uniform tension (or compression)
  that gives the same force in the farthest bolt.
- In **tension**, prying is checked in the angles and in the beam flange, and so is the combined
  tension and shear of the bolts. A large gage bends the angles more; a very small one leaves no
  room for the bolts next to the beam web.
- The gusset is checked at the bolt line: shear, block shear and rupture.
- The angles must not hit the plate or the angles of the column, or the brace. At the column web,
  with CJP flanges, they start after the end of the beam.

The holes of the flange reduce the flexural strength of the beam (§F13.1): check it in its design.

When the gusset and the beam are bolted to the column, the whole joint is assembled on site without
welding.

## Gusset to the column

Each plate or pair of angles takes V<sub>c</sub> as shear and H<sub>c</sub> as axial force.
The bolts (diameter, grade, hole, vertical spacing and edge distance) are the same in the
gussets and in the beam; the rows of each gusset are entered in its page.

- **Single plate**: with *a* up to 3 1/2 in and one line of bolts it is conventional; with a
  larger distance or more lines it is designed as **extended**.
- **Double angles**: with H<sub>c</sub> in tension, prying is checked in the angles and in
  the column flange, and so is the combined tension and shear of the bolts.
- **Welded**: fillets on both faces, with M<sub>c</sub> included.

*From the beam to the plate or angles* sets where they start above (or below) the beam
flange. When the gusset does not cover the bolts, the program flags it.

## Beam to the column

- **Single plate** or **double angles**: they take V and T, with the same checks as the
  connection of a gusset, plus the block shear of the beam web under the axial force and the
  fit in the flat part of the web.
- **CJP flanges and bolted web plate**: the flanges take the moment and the axial part, and
  the plate the shear. The column flange, the column web and the panel zone are checked too.
  Only this connection asks for the moment M in the loads.

## Joint at the column web

At the web, e<sub>c</sub> = 0: there is no normal force from the gusset to the column, and
the whole horizontal component of the brace goes to the beam. The beam connection then
pushes or pulls the column web, which bends:

- The web is checked with **yield lines** for the normal force of each connection. It often
  governs with a thin web.
- *Same joint on the other side* means that another equal connection balances the force: the
  web no longer bends and this check does not apply.
- With angles in tension, when the web is flexible prying is not counted on and the angles
  need more thickness.
- With CJP flanges, the beam flanges are welded to connection plates placed between the
  column flanges; their thickness and fillet are entered.

The program checks that the beam flange fits between the column flanges.

## HSS column

![Gusset at an HSS column](img/en/ar_hss.png)

With *The joint reaches: Face of an HSS column* the column is a square or rectangular tube, without
concrete. The gusset is always **welded** to the column and the beam is joined with a conventional
**single plate**. Each of them can go in two ways:

- **On the face**: one wall takes the normal force H<sub>c</sub> and bends like a slab.
- **Through** (*Gusset through the column*, *Through plate*): it crosses the tube in two slots and is
  welded to both faces, which share H<sub>c</sub>. It resists about twice as much; in exchange the
  tube has to be slotted.

The force of the brace is shared in the same way, with e<sub>c</sub> equal to half of the side of the
tube along the beam. In a rectangular tube the joint reaches the narrow face unless *HSS: the joint
reaches the wider face* is ticked. An empty steel is A500 Gr. C.

The wall is checked with AISC Design Guide 24 (2nd ed., Table 8-2), with B the width of the face, t the
design thickness, L the height of the gusset on the column, β = t<sub>p</sub>/B and φ = 1.00
(Ω = 1.50):

- **normal force**: R<sub>n</sub> = F<sub>y</sub> t² [2 (L/B)/(1 − β) + 4/√(1 − β)] Q<sub>f</sub>, and
  twice that when it goes through;
- **moment** M<sub>c</sub> of the edge: M<sub>n</sub> = F<sub>y</sub> t² L [B/(2L) + 2/√(1 − β) +
  (L/B)/(1 − β)] Q<sub>f</sub>;
- the **sum** of both ratios must not exceed 1;
- **shear of the wall** on the two sides of the gusset (§J4.2).

Q<sub>f</sub> = 1 − 0.3 U (1 + U) lowers the strength when the face is already compressed: U comes from
the axial force **Nc** (positive in compression) and from the moment **Mc** of the column that
compresses that face. Both are given in Loads. With the face in tension, Q<sub>f</sub> = 1.

Criteria of the program, on the safe side:

- The plates that push or pull the same face **at the same time** (the gusset and the plate of the
  beam, or two gussets) are also checked as **a single mechanism** of yield lines, from the first to
  the last one.
- With a through gusset, V<sub>c</sub> and M<sub>c</sub> stay whole on the face of the joint.
- The two **side walls** take the normal force of the joint and the shear of the column (§J10.6, with
  the area of §G4).

Limits that are checked once: B/t up to 40; F<sub>y</sub> up to 52 ksi and F<sub>y</sub>/F<sub>u</sub> up to
0.8 (A500 Gr. C is accepted); the gusset with its fillets within the flat width, B − 3t; and the distance
to the **end of the column**, given from the top flange of the beam (Eq. K1-7). The plate of the beam is
checked as in the *Simple shear* topic: its wall, its fillets and, on the face, punching.

Not offered here:

- **Angles** between the beam and the column: there is no published procedure for axial force, and a
  brace always leaves one.
- **SCBF**: only ordinary frames (OCBF). There is no published procedure for the joint at the tube to
  turn 0.025 rad.

**CalculiX model.** It has the real tube, with square corners and two layers of solids in its wall. A
through gusset is one piece that crosses the tube through two slots; only the fillets of its two faces
join it. Besides the usual checks:

- **Wall of the tube**: its displacement next to each plate, relative to the side walls, is no more than
  3 % of B. It is the ultimate limit of IIW and CIDECT, not of AISC: past it the wall works as a
  membrane and the force keeps growing.
- **Fillets along the tube**: they are checked with a plastic distribution in equilibrium with the force
  and the couple of each fillet: f = N/L ± 4M/L² across and V/L along it. As the wall bends, the stiff
  springs of the model would give a peak at the ends that a ductile fillet spreads.
- **Column**: Nc and Mc act with the other loads, and Mc compresses the face of the joint. If the column
  ends nearby, the tube of the model ends there too, open, and is fixed below.
- **ASD**: the model takes 1.5 times the loads and the LRFD design strengths, which is the same
  safety.

When the wall fails, what helps most is taking the gusset through, then a thicker tube and, last, a
longer gusset on the column. The example `examples/arriostres_columna_hss.ocnx` has four joints.

## Limit states

| Part | Checks | Reference |
|---|---|---|
| Brace | Yielding and rupture of the effective net section; weld and wall shear of the HSS; bolts and block shear of the angles | §D2, §D3, §J2.4, §J3, §J4 |
| W-shape brace | Web and flanges: bolts and block shear; tees, angles and plates: yielding, rupture, block shear, compression, weld | §D3, §J3 to §J5; Design Guide 29 |
| Gusset | Whitmore: yielding, rupture and buckling; block shear; shear next to the weld; beam and column edges | §J4; Manual Part 9 |
| Bolted HSS | Plate: yielding, rupture, block shear, shear next to the fillets; bolts; plate and gusset with the eccentricity in compression | §J3, §J4, §E3, §H1; ASI TN003 |
| Gusset bolted to the beam | Bolts, angles, prying in the angles and in the beam flange; shear and block shear of the gusset | §J3, §J4; Manual Parts 9 and 10 |
| Welds | Fillets to the beam and to the column with N, V and M; minimum size and length | §J2; Manual Part 13 |
| Beam | Yielding, crippling and, between two gussets that push, buckling of the web | §J10.2, §J10.3, §J10.5 |
| Connection to the column | Bolts, plate or angles, block shear of the gusset and of the beam web | §J3, §J4; Manual Parts 9 and 10 |
| Column | Web yielding and crippling, web shear, flange prying; yield lines in the web | §J10; Manual Part 9; Guide 29 |
| HSS column | Yield lines of the wall with force and moment, shear of the wall and of the side walls; limits of the tube | Guide 24, Table 8-2; §K1, §J4.2, §J10.6 |
| Layout | Spacing, edge distances, minimum fillets and room between the parts | §J2.2b, §J3.4 to §J3.6 |

The layout checks do not depend on the loads and appear only once, in the **Bolt layout**
block. A value outside the limits makes the connection fail.

The CalculiX model adds its own checks (see *CalculiX model*).

With a seismic system chosen, the requirements of AISC 341 are added (see *Seismic design*).

Not checked: the strength of the braces, the beam and the column as members; and the additional
force in the gussets when the frame deforms and opens or closes the angle between the beam and the
column, except in an SCBF, where the curves test that rotation.

## Seismic design

The *Seismic* page chooses the system of AISC 341-22: **ordinary** (OCBF, §F1) or **special**
(SCBF, §F2) concentrically braced frame. Without a system the design is only that of AISC 360. The
idea is that the brace yields in tension and buckles in compression without an earlier failure of
the joint, so the joint is designed for the **expected strength** of the brace and not for the
force of the analysis:

- tension: T = R<sub>y</sub> F<sub>y</sub> A<sub>g</sub>
- compression: C = the lesser of T and F<sub>ne</sub> A<sub>g</sub> (OCBF) or F<sub>ne</sub>
  A<sub>g</sub> / 0.877 (SCBF), with F<sub>ne</sub> from §E3 and R<sub>y</sub> F<sub>y</sub> instead of F<sub>y</sub>
- after buckling (SCBF): 0.3 C

R<sub>y</sub> and R<sub>t</sub> come from Table A3.2. The compression needs the **length** and the
**K** factor of the brace; without the length C = T is taken, on the safe side, and the
slenderness is not checked. The forces are divided by α<sub>s</sub> (1.0 in LRFD and 1.5 in ASD).

**Combinations**. In an SCBF, every combination with overstrength (or every seismic combination, if
there is none) is replaced by two: **SCBF-a**, with the braces at their expected strength, and
**SCBF-b**, with the one in compression at its strength after buckling. The direction of each force
is that of the seismic case. In an OCBF the combinations with overstrength stay and the force of
each brace is limited to the expected one. In both systems the beam balances the change: the
horizontal force that the joint passes to the column is that of the combination. This is an
interpretation of the program; if the analysis of the frame gives another force in the beam, put it
in the load case.

In these combinations the strengths that depend on the steel of the brace itself (shear of its
walls, bearing, block shear and, in an OCBF, rupture of the net section) use R<sub>y</sub>
F<sub>y</sub> and R<sub>t</sub> F<sub>u</sub>. The yielding of the brace is not checked, because it
is what the design looks for; in an SCBF the net section is covered by the requirement on its area.

**Requirements of the joint** (**AISC 341-22** block of the results):

| Requirement | OCBF | SCBF |
|---|---|---|
| Width-to-thickness ratio of the brace (Table D1.1a) | λ<sub>md</sub> | λ<sub>hd</sub> |
| Slenderness L<sub>c</sub>/r up to 200 | | Yes |
| Effective net area not less than the gross one, or reinforcing plates | | Yes |
| Free zone of the gusset | | Yes |
| Fillets of the gusset stronger than the gusset: 0.6 R<sub>y</sub> F<sub>y</sub> t / α<sub>s</sub> | | Yes |
| Rotation of 0.025 rad, or joint for the moment of the hinges | | Yes |

**Reinforcing plates**. The slot of the HSS and the holes of the angles remove area, and in an SCBF
the brace must yield along its whole length. The plates give that area back: one on each face
parallel to the gusset in rectangular HSS, one bar on each side and 90° from the slot in round HSS
and PIPE, one on each outstanding leg in angles. Their thickness,
width, fillet and length on each side of the **reduced section** (the end of the weld to the
gusset, or the last bolt) are given; the fillet on each side must develop the expected yielding of
the plate. In a slotted HSS the plate is longer than the sum of the two lengths: it also
crosses the stretch of slot between the end of the weld and the edge of the gusset.

**W-shape braces**. The width-to-thickness ratios of the flanges, b<sub>f</sub>/2t<sub>f</sub>, and of
the web are checked. Both joints work in an OCBF. In an SCBF the effective net area is reached only
with the flanges and the web connected, in one of these ways:

- parts **welded** to the brace, with the transverse fillet: there are no holes and U = 1;
- **bolted** parts, with a reinforcing plate on the outer face of each flange, under the angles. It
  starts at the end of the brace, so only its length towards the brace is given, from the last bolt.

For the free zone, the brace ends where its parts end.

![Reinforcing plates and bars of the net section](img/en/arriostres_refuerzo.png)

The effective net area is U (A<sub>n</sub> + A<sub>r</sub>), with U = 1 − x̄/l and the x̄ of the
brace and the plates together. In a **round HSS** the bar touches the tube only at its middle: the
gap under its edges must not be more than 3/16 in. A gap over 1/16 in is taken off the fillet, and
the wall that falls away also makes its throat thinner. With narrow square bars those losses are
small.

**Free zone of the gusset**. When the brace buckles out of plane its end rotates, and the gusset
must bend without breaking. A free strip is left for that between the end of the brace and the held
edges:

![Free zone of the gusset](img/en/ar_sismico.png)

- **Linear**: 2 times the thickness, from the line perpendicular to the brace through the held
  point that is farthest along it.
- **Elliptical**: 8 times the thickness, from an ellipse that joins the ends of the held edges,
  centered on the opposite corner. It gives smaller gussets. The whole end of the brace must stay
  out of the strip.

**Rotation of the joint** (§F2.6b). With plates or angles, the joint of the beam and the gussets
must rotate 0.025 rad. It is checked in two ways: the gaps to the column must not close with that
rotation, taken about the middle height of the joint, and in the moment-rotation curves of
CalculiX, in both directions, nothing may fail before it: a bolt at its ultimate deformation, a
fillet of the plates at its nominal strength, a part other than the beam with 5 % of plastic strain
or a moment that drops more than 20 % from its maximum. With two gussets the joint is usually
stronger than the beam, which turns with a hinge next to them: that is why the beam has here its
expected strength (R<sub>y</sub> F<sub>y</sub>), the one that the joint must take. The fillets of the gussets do not count here: the
requirement of the table makes them stronger than the gusset, which yields next to them. With an
SCBF those two curves are solved even when the box of the curves is not ticked, and they enter the
verdict.

With the **CJP flange** beam the other option is used: the joint resists a moment of 1.1 times the
expected strength of the beam or the sum of those of the columns, whichever is less, over
α<sub>s</sub>. At the column flange the CJP welds take the flanges and the web plate is checked with
the shear of the hinges, which uses the *clear span of the beam*. At the column web the moment is
added to that of the combination. The CalculiX model does not carry that moment.

In the capacity combinations the brace of the CalculiX model has its expected strength
(R<sub>y</sub> F<sub>y</sub> and R<sub>t</sub> F<sub>u</sub>), because the force applied to it is
just the one that makes it yield. The reinforcing plates share the nodes of the brace: their
fillets are checked only with the formulas.

Outside the scope: the capacity forces in the design of the beam and the column, their
width-to-thickness ratio, the column splice and the lateral bracing of the beam.

## CalculiX model

The model has a segment of the column and another of the beam, the gussets, their plates or
angles and the real end of each brace: the tube with its slot and its four fillets (and its plate with
its bolts, when it is bolted), or the angles with their bolts. All the steel is elastic-plastic; the beam, the column and the brace stay
elastic away from the joint.

- **Bolts**: each shear plane follows the load-deformation curve of Part 7 of the Manual with the
  design strength of the bolt (shear or bearing). The parts and the gussets have their holes, without
  clearance, and the bolt follows the mean motion of the steel under its head. On the
  column flange and on the beam flange they also work in tension, with the prying that comes from the contact.
- **W-shape brace**: the model has the end of the shape, its reinforcing plates and every part (tees,
  angles or plates) with its bolts and its longitudinal fillets. The force is shared between the web
  and the flanges by the stiffness of the parts, so each group may take somewhat more or less than
  with the sharing by areas of the formulas. The fillers are taken as rigid, and two angles back to
  back work as one tee. The transverse fillet, whose strength is not counted, is not in
  the model. The parts and the shape have their holes, but the model does not include rupture: the net
  section and block shear are checked with the formulas. The bolts of the
  parts are checked in shear, without the tension that the eccentricity of the angles gives them.
- **Fillets**: they join the edges with very stiff springs; their force is checked with the
  directional strength of §J2.4. Along the long edges the demand is the straight line that best
  follows the force along the fillet, without the local peaks; in the slot of the tube and in the
  parts of a W, the mean of each fillet.
- **Beam with CJP flanges**: the flanges are joined to the column (or, at its web, to the
  connection plates) and that weld, as strong as the flange, is not checked; the web has its
  access holes, with the least sizes of §J1.6, and is joined to the column only by the bolted
  plate.
- **Column web**: it is modelled with two layers of solids and bends under the forces of the
  gusset and the beam. The connection plates are welded to the column flanges and not to its web,
  as the design assumes. With *Same joint on the other side* the middle plane of the web does not
  move along the beam.
- **Contact** without friction between the plates or angles and the gusset, the beam web and flange
  and the column. The plate of a bolted HSS bears on one side of the gusset, so its eccentricity is
  already in the model; the initial bow goes in the same direction.
- **Loads**: all together. The reaction and the axial force of the beam are applied so that their
  resultant passes through the column face, as the uniform force method assumes.

**Gusset buckling**. The analysis uses large displacements and every gusset starts with a small
out-of-plane bow: 1/200 of its unsupported length (the equivalent imperfection of EN 1993-1-5,
Annex C), at least 2 mm. The end of the brace can move sideways but does not turn out of plane,
as in a long and stiff brace. When the gusset buckles, the model takes no more load: the report
gives the part that was reached and the connection fails.

The report compares the force on each edge with that of the uniform force method. They normally
differ: the method gives an admissible distribution, and the FEM the one that corresponds to the
stiffness of each edge. More vertical force usually goes through the weld to the beam, which is
stiffer than the bolts of the column. With two braces, part of the beam reaction also goes down through
the gussets: the three connections to the column work in parallel. With the
welded gusset and the CJP beam the corner is very stiff and the gusset takes part of the beam
moment, which the analytic method leaves entirely in the flanges. The
shortening of the column under its axial force (Nc) also loads the gussets a little in the FEM;
the analytic method leaves it out.

The checks of the FEM are: the deformation of the bolts against the ultimate one (0.34 in, Manual
Part 7), the tension with shear of the bolts of the column and of the beam flange, the fillets, the plastic strain of each part
(up to 5 %) and the load that was reached. The column shear (Vc) only enters the analytic
calculation.

## Curves of the joint

With *Curves of the joint with CalculiX* ticked in *Identification*, Solve adds these models:

- **Force-displacement of each brace**, in tension and in compression. Its end moves along the
  axis until it passes the strength of the joint. The displacement leaves out the elastic stretch
  of the brace segment and the motion of the column. K<sub>i</sub>, the secant stiffness at a
  third of the maximum, serves as an axial spring in the model of the structure.
- **Moment-rotation** of the beam connection with the gussets. Even when the beam has a simple
  connection, the gusset stiffens the corner: the curve gives the moment that the joint takes when
  the frame deforms. The report also gives the beam lengths with which the joint can be taken as
  rigid or as simple.

The curves use nominal strengths, without factors: they describe the behaviour, not the design
strength. They end where a bolt reaches its ultimate deformation, a fillet its nominal strength
or the force stops growing, whichever comes first; at an HSS column, also where its wall moves
3 % of its width. They do not enter the verdict, except for the
rotation that an SCBF asks for (see *Seismic design*): the moment-rotation curve is then solved in
both directions.
Each curve is a separate model and may take several minutes; they can be left unticked while the
design is being refined.

## Loads and report

Service cases with P1 and P2 (force of the upper and lower braces, tension positive), V
(beam reaction, upward on the beam), N (axial force of the beam beyond the gussets, tension
positive), M (only with CJP flanges, positive with the top flange in tension) and Vc and Nc (shear and axial force of the column at
the joint, with Nc positive in compression). An HSS column adds Mc, its moment that compresses the
face of the joint. The columns that do not apply are hidden. The ASCE 7 combinations are generated
from the case types, with wind and seismic in both directions, and can be edited.

The combinations solved with CalculiX are ticked in *Loads*. The report gives the data, the model
and its mesh, the layout, the loads, the results of the FEM (von Mises, plastic strain,
displacement, contact pressure and force on each edge), the checks of each combination with their
development, the curves, the recommendations for what does not pass and the installation notes.
It is exported to HTML, PDF and Word.

## Validation

The engine was checked in OpenConex against Examples 5.1 to 5.7 of AISC Design Guide 29
(`tests/bracing/`): the general case, the three special cases and the joint at the column
web. The forces and the common limit states agree within 0.5 to 2 %. The program is stricter
than the Guide in two points: it counts only the part of the Whitmore section inside the
gusset, and it uses K = 0.65 instead of 0.50 for buckling. The end of the slotted HSS and
the layout were checked by hand, and the equilibrium of each gusset and of the joint is
checked in every configuration. The eccentricity of the bolted HSS and the gusset with angles on
the beam were checked only by hand: no published example with the AISC rules was found.

The W brace joined at its web with two tees was compared with Example 5.5 of Design Guide 29: it
agrees within 0.7 % with the holes of the 2010 specification that the Guide uses, and with those of
360-22 it gives up to 4 % less. For block shear of the tees the Guide counts the tension area twice
and the program once. The joint at the flanges and the seismic requirements of W shapes were checked by
hand: no published example was found.

The AISC 341 part was compared with Examples 5.2.4 (OCBF), 5.3.9 and 5.3.10 (SCBF, 2t and 8t
clearance) of the Seismic Design Manual, 3rd edition, and 6.1a (SCBF) of Design Guide 29. The
expected strengths of the brace, the width-to-thickness ratio, the net area, block shear, the
welds, the webs of the beam and the column and the position of the clearance agree within 1.5 %.
Differences worth knowing:

- The forces follow the uniform force method and, with the gusset welded to both the beam and
  the column, the moment is shared by the two edges. Example 5.3.9 leaves it all on the column,
  6.1a on the beam, and 5.3.10 uses the parallel force method.
- Example 5.3.9 opens the Whitmore section 20° and the program 30°, without leaving the gusset:
  the width is up to 9 % larger.
- The fillet of the gusset is always asked for 0.6 R_y F_y t_g. Example 5.3.9 uses the exception
  of F2.6c.4 and places 7/16 in where the program asks for 9/16 in.
- The 0.025 rad rotation with a simple connection, the web plates with CJP flanges and the
  hinged splice of the beam were not compared.

The joint at an HSS column was compared with Example 8.1 of Design Guide 24 (HSS8X8X1/4 A1085, brace at
45°): the wall resists 25.8 kips in LRFD and 16.8 in ASD with the gusset on the face, and twice as much
with the gusset through. The program gives the same within 1 %. The single mechanism of several plates
and the side walls were checked by hand.

The CalculiX model of that joint was compared with the common mechanism of the gusset and the plate of
the beam in a thin tube, HSS8X8X1/4 A500 Gr. C with plates of 1/2 and 3/8 in and no load on the column.
Force of the brace, without factors:

| Joint | CalculiX, at 3 % of B | Yield mechanism | Ratio |
|---|---|---|---|
| On the face, tension | 183 kN | 206 kN | 0.89 |
| On the face, compression | 157 kN | 206 kN | 0.76 |
| Through, tension | 321 kN | 413 kN | 0.78 |

The model is more demanding than the mechanism: in a tube with a thin wall it may govern. The force keeps
growing past 3 % of B, and in compression the dented wall is less stiff than in tension. These values
are for the normal mesh: with the column a third finer the one in compression drops 3 %, and with the
fast mesh (20 mm) the three are 13 to 15 % higher, so a thin tube should be checked with the normal
one. It was not compared with tests.

The CalculiX model of the joint of Example 5.5, with a fast mesh, gives the same failure mode as the
formulas: the gusset governs. In compression it buckles at 390 kips and in tension it yields and
reaches 432 kips, with no bolt or fillet at its limit. The nominal strength of the gusset in the
Guide is 326 kips for buckling and 340 kips for yielding. No published test of this kind of joint was
found to compare the model with.

In the CalculiX model, the forces on the edges are checked to balance each brace and the beam
connection, and the result does not change with a finer mesh.
