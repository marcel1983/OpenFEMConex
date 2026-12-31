# Free joint

A free joint does not start from a known configuration: you add **members** and **operations** (cuts,
plates, lengths of shapes, bolts, welds and concrete with its anchors) until it is built, and CalculiX solves the whole joint.

Bolts, welds and sections are checked with AISC 360-22 and the forces of the model, and the anchors in
concrete with ACI 318-19; plates and members,
with their plastic strain and their buckling. Some limit states depend on the model alone. If the connection
is in the catalogue, use its type, because it has all the formulas of the code; if you need to change something
that its type does not let you change, convert it to a free joint.

## How to build a joint

1. In *Geometry › Members*, give the shape and the direction of each member. At least one **holds the
   joint**: its ends are the supports of the model.
2. In *Geometry › Operations*, add what joins the members. The operations are done in the order of the
   list, and each one can use the pieces of those before it.
3. In *Loads*, give the forces of each member.
4. In *Analysis*, use *Solve*. *Checks* shows the result and *Report* writes the calculation report.

The picture follows every change and shows the selected member or operation in red. When an operation
cannot be done, it turns red in the list with the reason, and the picture stops at the one before.
*Ctrl+Z* undoes.

## Start from the catalogue

There are two ways not to start from nothing:

- **Project › Convert to free joint** copies the selected connection as a free joint, with its members, pieces, load
  cases and combinations. The original does not change.
- **Project › Add connection**, family *Free joint from the catalogue*, starts with the initial data of the chosen
  type.

The resulting joint is edited like any other. A notice tells what it does **not** carry from the original connection,
such as the limits of sizes of AISC 358 or the short slots of a plate. The forces go to the axes of each member and are applied at
the same section as in the original connection. Each part of the free joint keeps its own dimensions, so a change
in a member does not move the bolts or the plates.

All the types are converted, but some options are not: the reinforcement of the angle braces of a base plate, the
corner stiffeners of a rectangular tube column, the moment end plate against the web of the column, the sloping top flange of a
beam over a column, a column that leans sideways of the beam, the splice of a single angle of unequal legs, the
reinforcement of an angle brace, the pairs of angles on the web of a W brace, the sliding seat on steel and the welded filler
under a spliced chord. The program tells the reason in each case.

A converted **bent plate** may fail by the deformation of its fillet even when it passes in the catalogue. The model
counts the force that pulls the plate away from the beam next to the bend, and the formula of the Manual does not.

## Shapes and their pieces

![Pieces and axes of each shape](img/en/fl_perfiles.png)

Members and lengths of shapes can be W, tees (WT, MT and ST), channels (C and MC), angles (L), double angles
(2L), rectangular, square or round HSS, pipes and built-up beams. Each flat wall is a piece, named by its side in the axes of the member. An angle has its
long leg along z and the short one along y; in an SLBB double angle, the other way round.

All the walls have constant thickness and sharp corners. A tube has about 3.5 % more area this way, and a
channel takes the mean thickness of its flanges.

![Tee, round tube, groove weld and bolts in a tube](img/en/fl_piezas.png)

A **round tube** is modelled with flat faces and the same area. Each face is named by its angle: 0° faces the y axis
of the member and 90° the z axis. Its local stresses next to a corner are less exact than those of a flat wall.

**Sections by their own sizes.** The field *Section* lets you choose one of the AISC catalogue or one of these, with a
field for each size. It starts with the sizes of the shape that was chosen.

![Sizes of the sections of your own](img/en/fl_propias.png)

They can also be typed as a name in *Shape*, in millimetres or, when it ends in `in`, in inches:

| Section | Name | Order of the sizes |
|---|---|---|
| Built-up I, equal flanges | `PL600X200X20X12` or `PL24X8X3/4X1/2in` | d, b_f, t_f, t_w |
| Built-up I, different flanges | `PI600X200X16X300X25X12` | d, b_1, t_1, b_2, t_2, t_w |
| Box of plates | `BOX400X300X20X16` | d, b, t_1, t_2 |
| Rectangular, square and round tube | `RHS200X100X8`, `SHS150X8`, `CHS168.3X8` | d, b, t; b, t; D, t |
| Channel | `U200X75X11X8` | d, b_f, t_f, t_w |
| Angle and double angle | `L100X75X8mm`, `2L100X75X8mm` (always with their unit) | a, b, t |
| Tee | `T200X200X16X10` | d, b_f, t_f, t_w |

- In a tube, the thickness is the design one. AISC uses 0.93 times the nominal one in A500 tubes and the nominal one in A1085 tubes.
- When the kind of section changes, the program sets a usual steel. Check it.
- The model takes the welds between the plates of a built-up I, a box or a built-up tee as continuous. Check them apart.
- In an I with different flanges, the axis of the member goes through its centroid, which is not at mid-depth.

## Members

The axes of the joint are x and y horizontal and z up. Those of a member are x along it, away from the
node, z in the plane of its web and y square to the web (the figure above shows them in each shape). In a vertical member going up, its z axis is the x
axis of the joint.

| Data | Meaning |
|---|---|
| Direction in plan | Angle from the x axis of the joint towards the y axis |
| Slope | Angle above the horizontal: 90 is a column going up and −90 one going down |
| Turn about its axis | With 0 the web is in a vertical plane |
| Space between the angles | Of a double angle, between its backs. Empty: that of its label |
| Axis of the data | Point of the section that goes to the node: the centroid, or the heel of an angle or the back of a channel |
| Eccentricity along y and z | From the node to that point, in the axes of the member |
| Holds the joint | Its ends are the supports |
| It goes past the node | The member is continuous, like a column that goes through |
| Ends | Of a continuous member that holds the joint: pinned or fixed |
| Length | From the node to the end of the model. Empty: three times the largest size of the shape |

With *Heel or back*, the pieces measured in the axes of the member are measured from the heel, which is how gages
are given. The forces always act at the centroid.

A single angle or a channel loaded at its centroid twists and bends when the connection takes one leg only: the
model includes it. Leave free only the directions in which the member brings force.

The members stay elastic at more than their depth from what joins them.

## Operations

The *Add* button puts the new operation after the selected one. *Pair of stiffeners* adds two full-depth
plates to the member that holds the joint, with their fillets to the web and the flanges; afterwards they can
be moved or changed like any plate.

### Cut

It cuts a member with the face of a piece, with a gap if wanted, or with a plane. The side of the far end
always remains. *Additional gap of the web* cuts the web further back than the flanges: it is that of a beam with its flanges
welded to the column and its web bolted to a plate. Without it the web touches the face and pushes on it. A cut with a plane takes a point and the direction of what remains, in the axes of the
joint.

### End corner cut

It removes a corner of a member at its end next to the node, after the member is cut. *Flange and web* is the
cope of a beam that meets another one at the same level; its depth goes from the outer face of the flange.
*Web only* is the access hole to weld the flange; its depth goes from the inner face.

### Reduced section

![Variable depth and reduced section](img/en/fl_altura.png)

It cuts an arc in both edges of both flanges of a W beam near its end (RBS). The distance *a* is measured from the end
of the flanges, so the operation goes after the cut of the beam. *c* is the depth at the middle of the length *b*. At
least four tenths of the width of the flange must remain. The limits of AISC 358 for a, b and c are not checked here:
they are in the moment connection of the catalogue.

### Variable depth

It slopes a flange of a W or built-up member towards the other one, from a distance to the node on, and cuts the web
with it. The flange has three stretches: the straight one, which keeps its name, the sloping one and the one that is
parallel again. The new stretches are chosen by their number in the operations that follow. Before the break there
must be a straight stretch. In a continuous member, repeat the operation with *The one that goes on behind* for the
other side.

At each break the flange pushes or pulls the web. The model includes that force; when the strain or the buckling are not
adequate, add a pair of stiffeners there. The force of the member still acts on the axis of the original shape.

A **haunch** under a beam is built with plates: the web with its outline and the flange in stretches.

### Slot in a tube

It opens the walls at the end of an HSS that the plate goes through, with the thickness of the plate and no
clearance. The plate goes before it in the list, and then the edges of the slot are welded to its faces: in the
weld, choose the whole tube as the piece and the plate as the face.

In a continuous member the slot is an opening in each wall that the plate goes through, and its length is not used. This
is how a plate goes through the chord of a truss or through a column.

### Tube and plate crossing

It joins a tube that goes on past a plate square to it, such as the diaphragm of an HSS column. The plate goes before it in the list
and must be larger than the tube. Choose which of the two stays whole:

- **The tube**: the plate has an opening and goes around it. This is the *external diaphragm*.
- **The plate**: the tube is cut and the plate passes whole. This is the *through plate*. The faces of the tube become stretches: the
  one with the node keeps its name and the others are chosen by their number, *face +z, stretch 2*.

Then they are welded. With the tube whole, the piece is the plate and the face is the tube; with the plate whole, the piece is the
tube and the face is the plate. Make the crossing before any hole in the tube. The model has no clearance between plate and tube.

### Plate

A flat plate of constant thickness, rectangular or with the outline given by its corners. *Cut with the
face of* trims it with other pieces: the simplest way to make it reach the face of a column. When the
plate is measured in the axes of a member, the side of the far end of that member remains; otherwise, the side
of its centre.

### Length of a shape

A piece of a rolled shape used as a fitting: the angles of a shear connection, a seat, a stub. It is placed by
the middle of its **heel** (the back of a channel, the outer face of the flange of a tee or the centre of a W or a tube) and two directions: that of
its **length** and that of its **z axis**, where the long leg of an angle goes. The short leg is on the side of z × length:
reverse the length to move it to the other side.

Two angles back to back around a web are two lengths, one on each side.

A tee goes from its flange to the end of its stem in the sense of its z axis.

### Position and orientation

The plate and the groups of bolts are placed by their centre (or the origin of their corners), in the axes
of the joint or of a member. The **orientation** is the plane that contains them:

- **x-z**: in a member, parallel to the web.
- **x-y**: in a member, parallel to the flanges.
- **y-z**: in a member, across it, like a stiffener.
- **Another direction**: give the u and v axes.

The first axis that names the plane is u and the second one is v. The **turn** goes from u towards v.

### End plate

A plate against the face of a piece, at the end of a member that is cut to it. It still needs its bolts and
its welds, which are two more operations.

### Bolts

A group of bolts through two or more parallel pieces in contact. Tick the pieces in any order. The bolts are
given as a centred grid or by the position of each one. The program makes the holes in every piece.

In shear, each plane follows the load-deformation curve of the AISC Manual, Part 7. In tension, the bolt
stretches and yields at its strength, but **the model does not break it**.

A bolt can go **through a tube** from side to side: tick its two walls among the pieces that it joins. It takes shear
at each side and does not clamp the tube.

A **blind bolt** is tightened from one side only. AISC 360-22 does not give its strength, so the program asks for the
nominal shear and tension strengths of its manufacturer and the φ of its test report; Ω = 1.5/φ. Without the tension
strength that check is not made, and the report says so.

### Weld

It joins the edges of a piece that touch the face of another one. A fillet deforms as in the AISC Manual,
Part 8, so the peaks at the ends spread. Complete penetration is a rigid joint. When no edges are given,
all those that touch the other piece are welded, and of each one only the part that lies on it.

It also joins two pieces **edge to edge**, like the flanges of two beams in a butt joint, with complete or partial
penetration. For **partial penetration** give the effective throat E, the sum of both sides. It is checked with Table
J2.5, and its smallest throat with Table J2.3. It is a rigid joint in the model, without the deformation of a fillet.

Both pieces can be a **whole shape**: this welds a tube by its four walls, or both legs of a length of angle.
*Without weld at the start* and *Welded length* give a partial fillet on each edge, measured from its end closest
to the node.

The **flare-bevel groove at the corner of a tube** fills the space between the round corner of a rectangular HSS and a flat piece on
that face: an angle, a plate or the flange of a tee as wide as the tube. The *piece* is the face of the tube and the other one is the
flat piece. The throat comes from the welding process and the outside radius of the corner, 2t (AISC 360-22, Table J2.2). It is checked
like a partial penetration weld with that throat, and it is a rigid joint in the model too. The corners of the model are sharp, so the
weld is at the edge of the tube or, when the flat piece ends
before it, at the edge of the piece.

*Edge finished to bear* is for a milled column end (AISC 360-22 §M2.6): the compression goes to the other piece in
bearing and the fillet takes the tension, the shear and the rest. Otherwise all the compression goes through the
fillet.

### Concrete

![Concrete, anchors and lug](img/en/fl_concreto.png)

A block of concrete against the face of a plate: a footing, a wall or a column. Give its strength, its
**thickness** and the distance from the centre of the plate to each **edge**, in the axes u and v of the plate. An empty
edge means that the concrete goes on. The drawing shows the block transparent, with its anchors.

- **Face of the plate**: in a horizontal *x-y* plate, u × v points up, so the back face is the lower one.
- **Supported**: *from behind* for a footing, *by its sides* for a wall or a column that bends.
- **Grout**: a layer under the plate, with the modulus of the concrete. Rods that take shear lose 20 % there.
- **Friction**: with a coefficient μ, the compression takes the shear in the directions where neither the anchors nor the
  lug take it. The three ways are not added, as in Design Guide 1.
- **Embedded plate, flush**: the outer face of the plate is level with that of the concrete.
- **Plate of the other face**: the one that takes the bolts that go through the concrete.

The concrete of the model is elastic and only pushes: the plate lifts where there is no compression. It has no reinforcement.

### Anchors in the concrete

- **Rods** with a nut or a head below, for base plates. They take shear if you tick it, which assumes their washers welded to
  the plate.
- **Headed studs** welded to the plate, for embedded plates.
- **Bolts through** the concrete up to the plate of the other face.

The positions are given from the centre of the plate, as a grid or one by one. In the model, an anchor is a spring without bond
between the plate and its head, with the area of its diameter. When empty, the hole and the washer are those of Table 14-2 of the AISC Manual.

### Shear lug

A vertical plate, or two in a cross, welded under the base plate. It takes all the shear in the direction that you choose. According to
ACI 318-19 §17.11, it bears on the concrete only down to **two thicknesses**: a deeper lug takes the breakout of the concrete
farther, but does not raise its bearing.

### Pieces that touch

Two pieces whose faces touch bear on each other, without friction, even when they share no bolts: the model finds
them by itself. The edge of a piece that reaches the face of another one without a weld also bears on it, like a beam
on the leg of its seat. Contact only pushes: it does not hold a loose piece.

## Loads

Choose the member above the table. Its forces go in its own axes, as they act on the end of the member: N positive
in tension. *Section of the loads*, in the data of the member, tells how far from the node they are given: the
shear of a beam given at the bolts has no moment there, but it has one at the face of the column.

*Forces that it brings* leaves in the table only those that the member transfers. In the other directions its
end is held. A beam that is free to move sideways may keep the analysis from converging.
A member in compression does not sway in the plane where its combination has no shear and no moment: the rest of
the structure holds it there.

In a base plate with braces, tick Vy, Vz, My and Mz in the column and in the braces. An end that is held would keep part
of the shear, and the anchors or the lug would look less loaded. If more than 5 % of the shear does not reach the
concrete, the check *Shear that does not reach the concrete* fails.

The table *What reaches the node* adds the forces of the members in the axes of the joint. The member that holds
the joint takes that sum as its reaction. To **check the equilibrium** against your analysis, give also the
forces of that member: the program warns when they do not balance. The model does not use them, except in the
following case.

When the member that holds the joint **goes on** to the other side and its ends are *Pinned*, its N is the axial
force that goes through it without entering at the node, such as that of a column or of the chord of a truss. The
model applies it at its far end, where the member can shorten, and leaves it out of the equilibrium. Along that
member there is nothing to check: the other support takes what is missing.

In *All connections*, the free joint is solved in the combinations ticked in Loads. It stays as *Incomplete*
while one of them is still to be solved and no check fails.

## Seismic design

![What the members that yield deliver](img/en/fl_sismico.png)

In a seismic system some members yield and the joints must resist what those members deliver. Tell the program which ones they are
with *Role in the seismic system*, in the data of each member. The role adds combinations and requirements of AISC 341-22.
The other members have no role. The seismic connections of the catalogue are converted with theirs.

| Role | What it adds |
|---|---|
| Brace of an OCBF | With Ω0, its force is not over its expected strength (F1.6a). In a V, also the beam with 0.3 P<sub>n</sub> in the brace in compression (F1.4a) |
| Brace of an SCBF | Two analyses in each combination with an earthquake (F2.3): *a*, all at their expected strength; *b*, those in compression with 0.3 of theirs, already buckled |
| Beam that balances the braces | Its axial force takes the change of the forces of the braces |
| Beam of an IMF or of an SMF | The plastic hinge with M<sub>pr</sub> = C<sub>pr</sub> R<sub>y</sub> F<sub>y</sub> Z<sub>e</sub> and its shear, to both sides (AISC 358-22 §2.4) |
| Spliced column | 0.5 R<sub>y</sub> F<sub>y</sub> A<sub>f</sub> each flange (D2.5b), M<sub>pc</sub>/H (D2.5c) and, in an SMF with bolts, R<sub>y</sub> F<sub>y</sub> Z (E3.6g) |
| Spliced beam of an SMF | R<sub>y</sub> F<sub>y</sub> Z of the beam, and the splice outside the protected zone |

In those combinations the model gives the member that yields its **expected strength**, R<sub>y</sub> F<sub>y</sub>, with hardening, and does not check its
plastic strain: it is what the system looks for. The plates, the bolts and the welds keep their factors. The expected
strength comes from Table A3.2, and a steel that is not in it cannot have a role.

**What must be given:**

- **Combinations with an earthquake:** a case of type E, S<sub>DS</sub> and Ω0, in Loads. A moment frame does not need them.
- **Forces that it brings:** tick those that the role uses. A hinge has Vz and My; the program says so if one is missing.
- **Braces:** their length between hinges, for the buckling. Without it, their compression is R<sub>y</sub> F<sub>y</sub> A<sub>g</sub>, on the safe side for the joint.
- **Beams of a frame:** the distance from the node to the hinge, which is half the column plus S<sub>h</sub>, and the distance between the two hinges.
- **Column splices:** the story height, for M<sub>pc</sub>/H.

**Requirements that do not depend on the loads.** They go apart in the report, and if one fails the joint fails:

- Slenderness of the walls, flanges and webs of the members that yield and of the column (Table D1.1).
- In an SCBF: KL/r up to 200, net area of a slotted tube with its reinforcement, room at the end for the gusset to
  bend and welds of the gusset for its yielding. The *straight* room asks for 2t from the line that joins the held points; the *curved* one, 8t
  next to the ellipse, or 6t if the gusset is welded along one edge only.
- In an SMF: strong column and weak beam, and thickness of the panel zone.
- In a splice: its height, the throat of the groove welds and the protected zone.

**Drift of a frame.** With *Curves of the members* on, the moment-rotation curve of the beam must keep 0.80 M<sub>p</sub> at 0.04 rad in an
SMF and at 0.02 rad in an IMF. It is a load in one direction only: it does not replace the cyclic test or the prequalification.

**Prequalified connection of AISC 358.** With that box, the combinations with the hinge use the factors of AISC 358-22 §2.4.1. The limits
of sizes of each connection are checked in its type of the catalogue, not here.

**Anchors in the concrete.** In the concrete choose *Forces with Ω0* or *Anchors ductile in tension* (ACI 318-19 §17.10). Where the earthquake is over 20 % of the
force, the concrete in tension counts with 0.75 of its strength. With ductile anchors, the steel must fail before the concrete and
have eight diameters of free length.

The report says what is **not** checked: the rotation of the beam-to-column connection and the lateral bracing of the beam of an SCBF, the
continuity plates, the pretensioned bolts and the toughness of the demand critical welds.

## What the program does not see

The program does not detect pieces that go through each other: each one goes its own way in the model. It does
not check either that a bolt can be reached, like one with its nut inside a tube. Look at the 3D view before solving.

## Checks

![Where the checks come from](img/en/fl_verificaciones.png)

Each check compares what the model gives with the strength or the limit. **If one fails, the joint is not
adequate**, and neither is a model that does not reach the full load.

| Check | Demand | Strength or limit |
|---|---|---|
| Plastic strain of the piece | Average in a circle of 12.5 mm radius | 5 % (EN 1993-1-5 §C.8); it can be changed in *Analysis* |
| Dent of the wall of a tube | Displacement of the wall from the line between its corners | 3 % of its width (IIW and CIDECT) |
| Shear, tension and both on the bolt | Most loaded bolt | §J3.7 and §J3.8; with the reduction of §J5.2 if it goes through a loose filler thicker than 1/4 in |
| Bearing and tearout at the hole | Force of each bolt on each piece and its direction | §J3.11 |
| Deformation of the bolt and its hole | Slip of the bolt | 0.34 in, Manual, Part 7 |
| Strength of the fillet | Mean force in the worst tenth of its length | §J2.4, with its direction |
| Deformation of the fillet | That of the same tenth | That of fracture, Manual, Part 8 |
| Block shear and net sections | Force of the group on each piece | §J4.1 to §J4.3 |
| Rupture of the member at the net section of its web | Tension of the W member at the first row of bolts | §D3, with the whole section and its U |
| Rupture of the flange of the beam at its holes | Moment and tension of the beam at that section | §H4 and §F13.1 |
| Spacing and edge distance of the bolts | — | §J3.4 and §J3.5 |
| Leg and length of the fillets | — | §J2.2b |
| Partial penetration and its throat | Mean force in the worst tenth of its length | Tables J2.5 and J2.3 |
| Blind bolt in shear, in tension and both | Most loaded bolt | Data of the manufacturer |
| Bearing of the concrete | Compression under the plate, on the area centred on it | §J8 |
| Friction | Shear that the plate takes by friction | Design Guide 1 |
| Steel, pullout, breakout and side-face blowout of the anchors in tension | Anchors that pull, with their eccentricity | ACI 318-19 §17.6 |
| Steel, breakout and pryout of the anchors in shear | Shear of the anchors and its direction | ACI 318-19 §17.7 |
| Tension and shear together in the anchors | The largest ratio of each one | ACI 318-19 §17.8 |
| Lug: bearing, breakout, steel and weld | All the shear in its direction | ACI 318-19 §17.11 and AISC 360-22 |
| Spacing and edge of the anchors | — | ACI 318-19 §17.9 |

### Reduced yield stress

No formula of the code covers a joint of any shape, so the margin goes in the model. In **LRFD** the yield
stress and the stiffness of the steel are multiplied by 0.90 (AISC 360-22, Appendix 1, §1.3.3a). That appendix
admits LRFD only: in **ASD**, dividing the yield stress by 1.67 is a criterion of the program.

### Plastic strain

AISC gives no limit; the 5 % comes from European practice. The largest value of one element depends a lot on
the mesh, so the average in a circle is used. Even so, in the trial plates the average changed up to 20 %
between meshes of 12 and 20 mm. Close to the limit, repeat with a finer mesh.

### Dent of the wall of a tube

A slender wall can dent a lot before the model loses strength, because it starts to work as a membrane. AISC gives
no limit; the program uses 3 % of the width, as in the HSS truss joints. In a round tube it is 3 % of the diameter, and
the dent of a face is measured from those at 90° to it.

### Yielding of the wall of a tube, by formula

![Yield lines of a wall and prying of an angle](img/en/fl_paredes.png)

Besides the model, the wall is checked with the yield lines of Design Guide 24 and Chapter K of AISC 360-22,
because they can give less. The program takes as the footprint what each member or plate covers of the wall, and as
the load the force and the moments of its welds in the model. It adds the ratios of the force and of the moments,
and reduces the strength with the axial and bending stress of the tube (Q<sub>f</sub>). In two branches of a
K-connection with gap, the part of the force that one balances with the other uses Equation K3-7.

In a **round tube** the equations of Chapter K for round branches in T, Y, X and K are used, with the punching of the
wall and, for a plate, Table K2.1.

The formula applies when the footprint covers up to 0.85 of the width and its welds are fillets. In the other cases
(complete penetration, wider branches, overlap or bolts in the wall), the wall depends on the model and the report
says so.

### Prying in the angles

When a pair of angles joins a plate to its support, the tension of the bolts to the support is also checked with the
method of Part 9 of the AISC Manual. The force is the pull of the plate between the angles, shared equally by the
bolts. The model already includes the prying, but it shares the force in another way and can give less.

### Buckling

![Buckling of a plate](img/en/fl_pandeo.png)

After solving each combination, the program finds its **critical elastic load**: α times the applied load. It uses
the contacts that are closed and the bolts that are tight in that solution.

- When α is 15 or more, yielding decides well before buckling and the result does not change.
- When α is smaller, the joint is solved again with an **initial bow** in the shape in which it buckles, of 1/200 of
  the shorter side of the piece (at least 1 mm). All the checks come from that solution. AISC gives no such value
  for the plates of a connection; it is that of Table C.2 of EN 1993-1-5.

The check *Critical elastic buckling load* compares the load with 0.877 α, as Equation E3-3, with φ = 0.90 or Ω = 1.67. It is an upper
bound: a plate that can buckle almost always fails before, in the solution with the bow, because it does not reach
the whole load or goes over the limit plastic strain. In test plates in compression, the model gave from 0.86 to 0.93
of the column curve of AISC.

A member that yields by design in the seismic design has neither the bow nor this check: at its probable maximum
moment its walls already begin to buckle, and AISC 341 controls it with the limit of width to thickness. The
program uses the first buckling shape of another piece.

When the model stops between 98 and 100 % of the load and the largest plastic strain is in that member, the program
accepts the solution: the member reached its peak and the joint already took all its force. The report says so.

The buckling of a member outside the joint is not included: review it with its real length.

### Concrete and anchors

The checks of ACI 318-19 use the tension and the shear of each anchor in the model, with the prying of the plate included.
The breakout takes only the anchors that pull. In shear towards an edge, the row farthest from it takes all the force, because the
anchors are welded to the plate. Rods with grout or a thick washer are also checked in bending, as in Design Guide 1.

A plate that barely touches the concrete with its edge, like that of a column in tension, concentrates the compression there. In that
case the contact area of the model is used.

ACI 318 is a strength design code: in the **ASD** combinations only the steel of the anchors and the bearing of AISC are checked, and
the report says so.

### Block shear and net sections

![Block shear and net sections](img/en/fl_bloque.png)

The program looks for them in the groups that fill a grid, from the free edges of each piece and the direction
of the force. A welded edge or the end of the model is not a free edge. When the force is inclined, both
components are combined as the root of the sum of their squares. In tension, the width of the net section is
limited to that of Whitmore, at 30°.

In the flange of a W beam the web rules out the blocks that would have to cross it: the one in the middle, between the
two lines of bolts, and the one of the two tips of the flange remain. When the beam is bent, its flange is not checked as a loose plate, because the web takes part
of the force. The rupture of the flange with holes is used, with the moment and the tension of the beam at the last row
of bolts (§H4 and §F13.1). A beam that yields by design has to break after it yields: R_y F_y Z ≤ R_t F_u Z_net (AISC 358, Eq. 7.5-1).

### What has no formula

These limit states depend on the model alone, and the report names them:

- Yielding of plates, flanges and webs and their mechanisms.
- Prying action, except in pairs of angles.
- The wall of a tube in the cases without formula above.
- The base metal next to the welds.
- Complete penetration, taken as strong as the piece.
- The prying of the flange plates of a tube. In a round flange used as a test, the model gave 29 % less tension in the
  bolts than the connection of the catalogue and its formula: for a flange that is in the catalogue, use its type.
- The bending of the wall of a tube under a through or a blind bolt.
- Block shear and the net section of the groups that do not fill a grid.
- The bending of the plate on the concrete: it is its plastic strain in the model.

In the concrete, its bending, its shear, its punching and its reinforcement **are not checked**: they belong to the design of the
footing or the wall. Neither are the anchor reinforcement or post-installed anchors.

The model **does not check** fatigue or slip-critical bolts. The seismic requirements are only checked if some member has a role in the
seismic system.

## Curves

*Curves of the members with CalculiX* adds a model for each loaded member: its end turns or moves in the sense of
its largest load, without the other loads, until the strength is passed. It gives the moment-rotation or
force-displacement curve, the maximum strength, what limits it and the initial stiffness K<sub>i</sub>, which
is the secant at a third of the maximum.

The curves use the nominal yield stress and strengths, without factors: they describe the behaviour and do not
replace the checks. The elastic part of the member is taken off the rotation. They take longer than a
combination.

## Report

The report has the data, the loads, the model with its figures, the checks with their steps, the curves, the
limit states without a formula, the summary, the recommendations and the erection notes. It is saved as HTML,
Word or PDF.

## Validation

Several connections of the catalogue were compared with the same joint built by hand. The numbers and the
differences are in `docs/nudos_libres.md`. In a joint with several paths for the force, such as flange plates
next to a web plate, the share depends on the stiffness of the fillets, which yield little by little here.
