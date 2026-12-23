# Chevron braces

Two **braces** that meet at a beam, away from the columns, share a **gusset** welded or bolted to
the flange of the beam. It is the joint of the frames braced in V, in inverted V (chevron) and in
two-storey X. Since the braces do not reach the axis of the beam but its flange, they leave in it
a moment and a shear that the analysis of a frame model does not show: the **chevron effect**.

In the Add connection dialog the three types are in the *Braces* family. The braces that reach the
corner between the beam and the column are another topic (*Braces at a beam-column joint*); the end
of each brace is checked with the same engine.

The **analytic** design is that of the OpenConex engine (`openconex.connections.bracing.chevron`),
which OpenFEMConex calls with the data of the project (module `openfemconex.chevron_project`). A
**CalculiX model** (modules `ch_mesh` and `ch_fem`) solves the whole joint; the larger of the two governs the verdict. The *Seismic* page adds the
requirements of AISC 341-22 for braced frames. Codes: AISC 360-22 (Chapters D to H and J), AISC 341-22
(Chapter F), AISC Manual 16th ed. (Parts 7, 9, 10 and 13) and Design Guide 29.
The sketches of this topic are the program's own.

## Configurations

![Configurations](img/en/ch_configuraciones.png)

| Type | Gussets |
|---|---|
| Inverted V | One, on the bottom flange: the braces come from below |
| V | One, on the top flange: the braces come from above |
| Two-storey X | Two, one on each flange, with four braces |

You can change from one to another in *Shapes*. Each gusset has its own data: when there are two,
they can have a different thickness, length and joint to the beam.

## How the force travels

![Forces of the gusset](img/en/ch_fuerzas.png)

The axes of the two braces cross at the **work point**, on the axis of the beam unless another
distance is given. With P positive in tension, γ the angle of each brace from the horizontal and e
the distance from the work point to the flange, the gusset passes to the beam:

- normal force N = P<sub>R</sub> sin γ<sub>R</sub> + P<sub>L</sub> sin γ<sub>L</sub>
- shear V = P<sub>R</sub> cos γ<sub>R</sub> − P<sub>L</sub> cos γ<sub>L</sub>
- moment M = e V − x<sub>c</sub> N, with x<sub>c</sub> from the work point to the middle of the
  joint

The usual case is one brace in tension and the other in compression: the vertical components almost
cancel and the horizontal ones add up, so **V and M are large and N is small**.

The gusset is also cut by a **vertical section** between the two braces. An axial force N', a shear
V' and a moment M' pass there, from the equilibrium of the right half. With both braces in
compression it is the free edge of the gusset that can buckle.

## Chevron effect

![Chevron effect](img/en/ch_efecto.png)

The moment M goes into the web of the beam along the gusset as a couple of vertical forces: one
half of the gusset pulls the flange and the other pushes it. Between them the beam takes a
**shear** that does not appear in the frame model. Outside the gusset it disappears.

With the uniform distribution that shear is

- V<sub>chevron</sub> = 2 M / L

where L is the length of the gusset on the beam. **A longer gusset is the most direct way to reduce
it.** In a two-storey X the moments of the two gussets usually go in the same sense and their
shears add up.

The program builds the whole shear and moment diagrams of the beam with the distributed forces of
the gussets and takes their maxima. It adds the shear from the loads of the beam.

## Distribution methods

The field *Distribution of the moment in the beam*, in *Shapes*, chooses how M goes in:

- **Uniform stress** (Manual, Part 13): each half of the gusset takes N/2 ± 2 M/L. It is the usual
  method and the one selected at first.
- **Concentrated stress** (Sabelli and Saxey, *Engineering Journal*, 2021): M is concentrated in
  two zones of length z at the ends of the gusset, with a force R<sub>z</sub> = M / (L − z) in
  each, and N goes to the middle. The lever arm is longer and the shear of the beam drops, at most
  to one half; in exchange, the web, the gusset and the weld work harder at the ends.

The **length z** can be given for each gusset. When empty, the program tries two hundred lengths and
chooses the one that best balances the shear of the beam with the web, the gusset and the weld; if
none improves the uniform distribution, it keeps it. With stiffeners, z is twice their distance to
the end of the gusset, because the force is centered on them.

Both distributions are in equilibrium with the same forces and both are valid. The concentrated one
needs a gusset **welded** to the beam.

## Beam as a member

The beam is also checked with the forces of the braces: when they are not equal and opposite, an
**unbalanced vertical force** remains in the span. Data of the page *Beam as a member*:

- **Span**: the beam is taken as simply supported. Without a span, only the shear within the gusset
  is checked.
- **From the left support to the work point**: empty, at midspan.
- **L<sub>b</sub>**: unbraced length for lateral-torsional buckling, with its C<sub>b</sub>. Empty,
  the whole span.
- **L<sub>y</sub>** and **L<sub>z</sub>**: buckling lengths in compression about the weak axis and in
  torsion. Empty, L<sub>y</sub> = L<sub>b</sub> and L<sub>z</sub> = L<sub>y</sub>.

Shear (§G2), flexure (§F2 and §F3), compression (§E3 and §E4) and the interaction of axial force and
moment (§H1) are checked on each side of the joint. The beam does not count on composite action with
the slab. The lateral bracing at the work point is assumed to be sufficient: its strength and
stiffness are not checked.

## Braces

Each gusset has a **right** and a **left** brace, seen in elevation. The left one repeats the right
one while *Same as the right brace* is ticked; when the tick is removed its data are copied and can
be changed.

- **Slotted and welded HSS or PIPE**: the gusset goes into the slot and is welded with four fillets.
  The gap of the slot takes net area away, and the factor U of Table D3.1 drops when the fillets are
  short.
- **HSS or PIPE bolted with a plate in its slot** (see the next section).
- **Single or double angle**: bolted to the gusset through its longer leg, with one or two lines of
  bolts.
- **W shape joined at the web or at the flanges**: the brace ends before the gusset and other parts
  carry the force (see *W-shape brace*).

The **angle** is measured from the horizontal (15° to 75°) and the **tip**, on the axis of the brace
from the work point. When the tips are too close, the braces hit the beam or each other and the
program flags it as an error; when they are too far, the gusset grows and its strip in compression
is longer.

In bolted braces the spacing and the edge distances of the bolts are also checked (§J3.3 to §J3.5).

## HSS bolted with a plate

The plate goes into the slot of the tube, with four shop fillets, and is bolted in the field to
**one side** of the gusset. The force changes plane and the eccentricity bends the plate and the
gusset when the brace is in compression. Its own data: the **thickness** and the **width** of the
plate, and the distance **from the last bolt to the tube**; the bolts are given in the *Bolts*
fields and the *tip of the brace* is the end of the plate. The method is explained in the topic
*Braces at a beam-column joint*. It usually governs: a thick plate and a thick gusset, of similar
thickness, help.

## W-shape brace

![W-shape brace](img/en/ar_perfil_w.png)

The **web** of the brace is in the plane of the gusset and of the web of the beam. The parts that join
it to the gusset are given on the *W parts* page of each brace, which shows up when this type is
chosen:

- **Joined at the web**: a **tee** or **two angles** on each side. It is the simplest joint, for
  moderate forces.
- **Joined at the flanges**: four **angles** on the outer faces of the flanges and, when asked,
  **plates on the web**, with which the whole section works. It suits large forces.

The parts are bolted or welded to the brace, and always bolted to the gusset. The *tip of the brace* is
here the end of the parts, the one nearest the work point: the clearance zone, the buckling length of
the gusset and whether the parts of the two braces touch depend on it. Since the W and its parts are
wider than a tube of the same area, the gusset is usually longer. What is checked in each part is in
the topic *Braces at a beam-column joint*, section *W-shape brace*.

## Net section reinforcement

Where the slot or the bolts reduce the area of the brace, **reinforcing plates** can be welded. With
an empty thickness there are no plates. A rectangular HSS has one on each face parallel to the
gusset; a round one, a bar on each side, at 90° from the slot; angles, one on each outstanding leg;
a W joined at the flanges with bolted angles and plates on the web, one on the outer face of each flange.
The lengths are measured from the reduced section, towards the gusset and towards the brace. The
program checks their weld, their length, that they fit and that their steel is not weaker than that
of the brace.

## Gusset

The outline builds itself: it starts from the **length on the beam**, to the right and to the left
of the work point, and closes around the joint of each brace, with what is asked beyond it along the
brace and on each side. The two braces share the same plate.

- **Whitmore section**: the force of each brace spreads at 30° on each side of its joint. The width
  counts only the part inside the gusset.
- **Buckling**: with the brace in compression, that strip works as a column with the factor K of the
  data (0.65 unless changed) and the longer of the length on the axis and the average of three lines
  to the beam (Thornton).
- **Edge at the beam**: the section of the gusset next to the flange is checked with the interaction
  of shear, normal force and moment of the Manual (Part 9), or with the stresses of each zone in the
  concentrated method.
- **Fillets to the beam**: on both faces and over the whole length. The demand is the larger of the
  peak and 1.25 times the average.
- **Vertical section** between the braces: the same interaction with N', V' and M'.
- **Free edge** between the braces: when it is in compression, its buckling is checked (Design Guide
  29, Appendix C).

## Gusset bolted to the beam

Two angles, one on each side of the gusset, are bolted to it and to the flange of the beam. Choose it
in *Connection to the beam* of each gusset, with the **bolts per line**, the start **from the left end**
(empty: centered) and the **gap** between the gusset and the flange. The page *Gusset to the beam*
describes the angles and the bolts, equal on both gussets.

- The length L of the chevron effect is here that of the **angles**, not that of the gusset.
- The moment is added to the normal force as the uniform tension (or compression) that gives the
  same force in the farthest bolt.
- In tension, prying action in the angles and in the flange of the beam, and combined tension and
  shear of the bolts are checked.
- The gusset is checked at the line of bolts: shear, block shear and rupture.

The holes in the flange reduce the flexural strength of the beam (§F13.1): check it in its design.

## Stiffeners

![Stiffeners](img/en/ch_atiezadores.png)

With the concentrated stress method, a pair of stiffeners can be placed at each end of the gusset,
on both sides of the web. They take the force R<sub>z</sub> from the flange and pass it to the web
along their height, so the web is no longer checked for yielding and crippling at the ends, only in
the middle. They do not reduce the shear of the beam between them.

The column formed by the stiffeners and a strip of the web (§J10.8), the bearing on the flange, their
fillets, the shear of the web next to them and their proportions are checked. **Full-depth** ones
also prevent the buckling of the web when two gussets push at the same time.

The chevron effect pushes the flange at one end of the gusset and pulls it at the other, and when the
load reverses both ends pull. So the stiffeners are **welded to the flange** of the gusset (§J10.8),
with the same fillet as to the web, and their tension and that weld are checked.

## Limit states

| Part | Checks | Reference |
|---|---|---|
| Braces | Yielding and rupture of the effective net section; weld and shear of the HSS walls; bolts and block shear of the angles and of the W shape, with its tees, angles and plates | §D2, §D3, §J2.4, §J3, §J4 |
| Gusset | Whitmore: yielding, rupture and buckling; block shear; shear along the weld; edge at the beam; vertical section and free edge | §J4; Manual Parts 9 and 13; Guide 29 |
| Joint to the beam | Fillets with N, V and M; or angles and bolts with prying action | §J2, §J3, §J4; Manual Parts 9, 10 and 13 |
| Beam web | Yielding, crippling and, between two gussets that push, buckling | §J10.2, §J10.3, §J10.5 |
| Stiffeners | Compression, bearing on the flange, tension, welds to the flange and the web, shear of the web and proportions | §J10.8, §J4.1, §J4.4, §J7, §J2.4 |
| Beam | Shear with the chevron effect, flexure, compression and interaction | §G2, §F2, §F3, §E3, §E4, §H1 |
| Layout | Minimum fillets, spacing, edge distances and clearance between the parts | §J2.2b, §J3.3 to §J3.5 |

The layout checks do not depend on the loads and appear once, in the **Bolt layout** block. A value
outside the limits makes the connection fail.

The braces are not checked as compression members. The lateral bracing of the beam is checked only in the
*Seismic design*, with the data of the *Seismic* page.

The CalculiX model adds its own checks (see *CalculiX model*).

## Seismic design

The *Seismic* page sets the system of AISC 341-22: **ordinary** (OCBF, §F1) or **special** (SCBF, §F2)
frame. Without a system, the design is only that of AISC 360. The expected forces of each brace
(tension, compression and after buckling), the reinforcement plates and the protected zones are those
of the *Braces at a beam-column joint*, the topic that explains them.

What is particular to the chevron is the **beam**. When one brace buckles its force drops while that
of the other keeps growing: the vertical components no longer balance and the difference pulls the
beam at midspan. The beam must hold it without counting on the braces, so **V and M of the beam** in
the load cases must be those of its loads over the whole span, without the support of the braces.

The span of the beam, the **length** of every brace and a load case of type E are needed. The brace
forces are divided by α<sub>s</sub> (1.0 in LRFD and 1.5 in ASD).

**Combinations**. Every combination with overstrength (in SCBF, every seismic combination when there
are none of those) is replaced by two. In each gusset one brace pulls and the other pushes, by the
sign of the earthquake:

| System | Combination | Pulled brace | Pushed brace | For |
|---|---|---|---|---|
| SCBF | **SCBF-a** | Expected tension | Expected compression | Joint and beam |
| SCBF | **SCBF-b** | Expected tension | 0.3 times the expected compression | Joint and beam |
| OCBF | The same | That of the combination, up to the expected one | That of the combination, up to the expected one | Joint and beam |
| OCBF | **OCBF-b** | That of the combination, up to the expected one | 0.3 P<sub>n</sub> | Beam (§F1.4a) |

**Lighter beam** (SCBF, §F2.3, Exception (d)). With *tension limited to the expected compression*, the
flexure and the axial force of the beam are computed with a tension that does not exceed the expected
compression: the beam may yield next to the gusset and limits the force that reaches it. The shear of
the beam and the joint keep the full tension, and that part of the beam becomes a protected zone.

**Requirements** (**AISC 341-22** block of the results):

| Requirement | OCBF | SCBF |
|---|---|---|
| Width-to-thickness of the brace; in a W, of the flanges and the web (Table D1.1a) | λ<sub>md</sub> | λ<sub>hd</sub> |
| Slenderness L<sub>c</sub>/r | up to 4 √(E/F<sub>y</sub>) | up to 200 |
| Effective net area not smaller than the gross one, or reinforcement plates | | Yes |
| Clearance zone of the gusset | | Yes |
| Fillets of the gusset stronger than the gusset | | Yes |
| Width-to-thickness of the flanges and the web of the beam | | λ<sub>md</sub> |
| Spacing of the lateral bracing of the beam (§D1.2a) | | Yes |
| Strength and stiffness of that bracing, when given | Yes | Yes |

**Clearance zone of the gusset**. In an SCBF the brace buckles out of plane and the gusset must bend on
a line parallel to the beam. *Horizontal, 6t* asks for six gusset thicknesses between the beam (or the
angles) and the nearest corner of the brace; *Linear, 2t* asks for two thicknesses between the bend line
and the end of the brace. There is no elliptical zone: the gusset is held along a single edge.

**W-shape braces**. In an OCBF both joints work. In an SCBF the effective net area is reached only with
the flanges and the web connected: with parts **welded** to the brace and their transverse fillet, or
with **bolted** parts and a reinforcing plate on each flange. The parts of the web and of the flanges are
all bolted or all welded to the brace (§D2.2(b)). The brace buckles about its weak axis, out of plane,
and for the clearance zone it ends where its parts end.

**Lateral bracing of the beam**. The beam must be held sideways at the work point, at both flanges. The
report gives the force and the stiffness that are needed (AISC 360-22, Appendix 6); when the available
ones are given, they are checked and count in the verdict.

The CalculiX model solves these combinations with the steel of the braces at its expected strength,
R<sub>y</sub> F<sub>y</sub> and R<sub>t</sub> F<sub>u</sub>. With Exception (d), SCBF-b has the limited
tension, which is the one the beam can hold.

Not checked: the columns, the connections of the beam to them, the torsion that the out-of-plane
buckling brings to the beam and the distribution of the braces in the building. The exception of
§F2.6c.4 for smaller fillets is not used.

## CalculiX model

The model has a segment of the beam with its stiffeners, the gussets, the angles that join them to
the beam, when they are bolted, and the real end of each brace: the tube with its
slot and its fillets (and its plate with its bolts, when it is bolted), the angles with their
bolts, or the W shape with its tees, angles and plates, their bolts and their fillets. The steel is elastic-plastic; the beam and the braces stay elastic away from the
joint. The bolts, the fillets, the contact and the initial bow of the gusset are modelled as in the
*Braces at a beam-column joint*, the topic that explains them.

- **Supports**: the beam is supported at the two cuts of the segment and is free to lengthen. The
  flanges are held sideways at the work point, where the design assumes a lateral brace.
- **Loads**: the force of each brace goes on its end, along its axis. The cuts of the beam take the
  moments that the beam would have there by equilibrium: those of the braces in a simply supported
  beam (when the span is given) and those of the loads of the beam. The reactions are the shears.
  Without N in the cases, each side of the beam takes half of the horizontal force.
- **Bolted gusset**: the bolts of the flange work in tension and shear, with the prying that comes
  from the contact of the angles with the flange. Those of the gusset work in shear.
- **Stiffeners**: they are joined with their fillets to the web and to the flange of their gusset. In
  the model all the force goes through those fillets, also when the stiffener pushes and would bear on
  the flange on site; it is conservative. The other flange is left free. In the X, the full-depth
  stiffeners that coincide above and below are a single one.
- **Chevron effect**: the model does not assume how the moment of the gusset enters the beam; it
  finds it from the stiffness of the gusset, the flange and the web. The beam web can yield under the
  shear that this moment produces.

The report compares V, N and M on the edge of each gusset with those of the analytic design: they
come from equilibrium and **must agree**, within about 1 % in the bolted gusset, because of the curve of
the bolts. With angle braces M differs more: the bolt line is not on the axis of the angle and the
model has that eccentricity, which the analytic design leaves out (§J1.7). It also compares the normal force of each half of the edge,
which does depend on the distribution. The force normally concentrates towards the ends of the
gusset, between the uniform and the concentrated distributions.

The checks of the FEM are: the fillets (on the edge at the beam, with the straight line that best
follows the force, without the local peaks), the deformation of the bolts against the ultimate one
(0.34 in, Manual Part 7), the plastic strain of each part (up to 5 %) and the load that was reached.
When the gusset buckles or the web yields completely, the model takes no more load: the report gives
the part that was reached and the connection fails. The interaction of the beam as a member (§H1)
is only in the analytic design.

## Force-displacement curves

With *Curves of the joint with CalculiX* ticked in *Identification*, Solve adds one model per gusset
in which one brace is **pulled** and the other **pushed** at the same time, as the chevron works
under lateral load. It gives two curves: that of the pulled brace and that of the pushed one. When
the two braces differ, the opposite case is solved as well.

The displacement is that of the end of the brace along its axis, without the elastic stretch of its
segment. K<sub>i</sub>, the secant stiffness at a third of the maximum, serves as an axial spring in
the model of the structure. The curves use nominal strengths, without factors, and end where a bolt
reaches its ultimate deformation, a fillet its nominal strength or the force stops growing. They do
not enter the verdict. Each model may take several minutes; they can be left unticked while the
design is being refined.

## Loads and report

In the Loads tab, each case has the forces of the braces, with **tension positive**, and those of the
beam at the work point:

- **P low. right**, **P low. left**, **P up. right** and **P up. left**: only those of the gussets
  that exist are shown;
- **V beam** and **M beam**: shear and moment from the loads of the beam itself, **without** the
  braces. M is positive with tension at the bottom;
- **N beam**: axial force on the left of the joint, tension positive. Without N in any case, the beam
  takes half of the horizontal force of the braces to each side.

M and N are asked for only when the span is given. The ASCE 7 combinations are generated from the
load types, with wind and earthquake in both senses, and others can be added. Those solved with
CalculiX are ticked in Loads. The report (HTML, PDF and Word) gives the data, the layout, the loads
and, for each combination, the results of the CalculiX model, the forces on the edge of each gusset,
on its vertical section and in the beam, the checks with their trace, the curves, a summary,
recommendations for what fails and the installation requirements.

## Validation

The engine was compared with published examples: Example 5.9 of Design Guide 29, Examples 5.3.2, 5.3.4 and
5.3.7 of the *Seismic Design Manual* (3rd ed.), the
example of Sabelli and Saxey (2021) for the concentrated stress and that of McManus and Puckett
(2025). The forces and strengths differ by 0.2 to 2 % in almost all cases; the largest differences
are 4 % in web crippling and 8 % in the weld. The details are in the technical documentation of
OpenConex (*Validation*). In the seismic design, the forces of analyses (a) and (b) agree with those of the
*Seismic Design Manual* within 1 %, and the lateral bracing of the beam within 0.5 %. No published example
of an OCBF chevron or of Exception (d) was found: they were checked with hand calculations.

The end of the W brace of Example 5.5 of Design Guide 29, placed in a chevron, gives the same strengths as
the Guide within 0.7 %, with the holes of the 2010 standard. No published example of a chevron with W
braces was found.

In the CalculiX model, the forces on the edge of the gusset are checked to balance those of the
braces and the beam. Example 1 of McManus and Puckett (2025), a W18X40 with two HSS8X8 at 45°, ±283
kips and a gusset 50 in long, was also solved with this model: V = 400 kips and M = 3582 kip-in on the
edge, against 400 and 3580 published, and no yielding of the beam web. The paper describes the same
of its own finite element model, with minimal inelastic strain in the web; it gives it only in
figures, so the comparison is qualitative.
