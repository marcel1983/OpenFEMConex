# Free joint

A free joint does not start from a known configuration: you add **members** and **operations** (cuts,
plates, bolts and welds) until it is built, and CalculiX solves the whole joint.

Bolts, welds and sections are checked with AISC 360-22 and the forces of the model; plates and members,
with their plastic strain. **Buckling is not checked yet**, and some limit states depend on the model
alone. If the connection is in the catalogue, use its type, because it has all the formulas of the code.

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

Each W member has three pieces: the **web**, the **+z flange** and the **−z flange**, by the side of the z
axis of the member where each flange is.

## Members

The axes of the joint are x and y horizontal and z up. Those of a member are x along it, away from the
node, z in the plane of its web and y square to the web. In a vertical member going up, its z axis is the x
axis of the joint.

| Data | Meaning |
|---|---|
| Direction in plan | Angle from the x axis of the joint towards the y axis |
| Slope | Angle above the horizontal: 90 is a column going up and −90 one going down |
| Turn about its axis | With 0 the web is in a vertical plane |
| Eccentricity along y and z | From the node to the axis of the member, in the axes of the member |
| Holds the joint | Its ends are the supports |
| It goes past the node | The member is continuous, like a column that goes through |
| Ends | Of a continuous member that holds the joint: pinned or fixed |
| Length | From the node to the end of the model. Empty: three times the largest size of the shape |

The members stay elastic at more than their depth from what joins them.

## Operations

The *Add* button puts the new operation after the selected one. *Pair of stiffeners* adds two full-depth
plates to the member that holds the joint, with their fillets to the web and the flanges; afterwards they can
be moved or changed like any plate.

### Cut

It cuts a member with the face of a piece, with a gap if wanted, or with a plane. The side of the far end
always remains. A cut with a plane takes a point and the direction of what remains, in the axes of the
joint.

### End corner cut

It removes a corner of a member at its end next to the node, after the member is cut. *Flange and web* is the
cope of a beam that meets another one at the same level; its depth goes from the outer face of the flange.
*Web only* is the access hole to weld the flange; its depth goes from the inner face.

### Plate

A flat plate of constant thickness, rectangular or with the outline given by its corners. *Cut with the
face of* trims it with other pieces: the simplest way to make it reach the face of a column. When the
plate is measured in the axes of a member, the side of the far end of that member remains; otherwise, the side
of its centre.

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

### Weld

It joins the edges of a piece that touch the face of another one. A fillet deforms as in the AISC Manual,
Part 8, so the peaks at the ends spread. Complete penetration is a rigid joint. When no edges are given,
all those that touch the other piece are welded, and of each one only the part that lies on it.

## Loads

Choose the member above the table. Its forces go in its own axes, as they act on the end of the member: N positive
in tension. *Section of the loads*, in the data of the member, tells how far from the node they are given: the
shear of a beam given at the bolts has no moment there, but it has one at the face of the column.

*Forces that it brings* leaves in the table only those that the member transfers. In the other directions its
end is held. A beam that is free to move sideways may keep the analysis from converging.

The table *What reaches the node* adds the forces of the members in the axes of the joint. The member that holds
the joint takes that sum as its reaction. To **check the equilibrium** against your analysis, give also the
forces of that member (the sum of its two sides when it is continuous): the program warns when they do not
balance. The model does not use them. It does not include either the axial load that goes through a continuous
column without entering at the node.

In *All connections*, the free joint is solved in the combinations ticked in Loads. It stays as *Incomplete*
while one of them is still to be solved and no check fails.

## What the program does not see

The program does not detect pieces that go through each other, or pieces that touch without a weld or a bolt:
each one goes its own way in the model. Look at the 3D view before solving.

## Checks

![Where the checks come from](img/en/fl_verificaciones.png)

Each check compares what the model gives with the strength or the limit. **If one fails, the joint is not
adequate**, and neither is a model that does not reach the full load.

| Check | Demand | Strength or limit |
|---|---|---|
| Plastic strain of the piece | Average in a circle of 12.5 mm radius | 5 % (EN 1993-1-5 §C.8); it can be changed in *Analysis* |
| Shear, tension and both on the bolt | Most loaded bolt | §J3.7 and §J3.8 |
| Bearing and tearout at the hole | Force of each bolt on each piece and its direction | §J3.11 |
| Deformation of the bolt and its hole | Slip of the bolt | 0.34 in, Manual, Part 7 |
| Strength of the fillet | Mean force in the worst tenth of its length | §J2.4, with its direction |
| Deformation of the fillet | That of the same tenth | That of fracture, Manual, Part 8 |
| Block shear and net sections | Force of the group on each piece | §J4.1 to §J4.3 |
| Spacing and edge distance of the bolts | — | §J3.4 and §J3.5 |
| Leg and length of the fillets | — | §J2.2b |

### Reduced yield stress

No formula of the code covers a joint of any shape, so the margin goes in the model. In **LRFD** the yield
stress and the stiffness of the steel are multiplied by 0.90 (AISC 360-22, Appendix 1, §1.3.3a). That appendix
admits LRFD only: in **ASD**, dividing the yield stress by 1.67 is a criterion of the program.

### Plastic strain

AISC gives no limit; the 5 % comes from European practice. The largest value of one element depends a lot on
the mesh, so the average in a circle is used. Even so, in the trial plates the average changed up to 20 %
between meshes of 12 and 20 mm. Close to the limit, repeat with a finer mesh.

### Block shear and net sections

![Block shear and net sections](img/en/fl_bloque.png)

The program looks for them in the groups that fill a grid, from the free edges of each piece and the direction
of the force. A welded edge or the end of the model is not a free edge. When the force is inclined, both
components are combined as the root of the sum of their squares. In tension, the width of the net section is
limited to that of Whitmore, at 30°.

### What has no formula

These limit states depend on the model alone, and the report names them:

- Yielding of plates, flanges and webs and their mechanisms.
- Prying action.
- The base metal next to the welds.
- Complete penetration, taken as strong as the piece.
- Block shear and the net section of the groups that do not fill a grid.

The model **does not check** buckling, fatigue, slip-critical bolts or the seismic requirements of AISC 341.
Review apart the thin pieces in compression or shear.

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
