# Free joint

A free joint does not start from a known configuration: you add **members** and **operations** (cuts,
plates, bolts and welds) until it is built, and CalculiX solves the whole joint.

**There are no checks of the code, report or buckling yet.** The results are the forces on the bolts
and welds and the plastic strain of the pieces: they do not tell whether the joint is adequate. If the
connection is in the catalogue, use its type, because it has all the formulas of the code.

## How to build a joint

1. In *Geometry › Members*, give the shape and the direction of each member. At least one **holds the
   joint**: its ends are the supports of the model.
2. In *Geometry › Operations*, add what joins the members. The operations are done in the order of the
   list, and each one can use the pieces of those before it.
3. In *Loads*, give the forces of each member.
4. In *Analysis*, use *Solve*.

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
all those that touch the other piece are welded.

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

In *All connections*, the free joint is solved in the combinations ticked in Loads and stays as
*Incomplete*: there are no checks to tell whether it is adequate.

## What the program does not see

The program does not detect pieces that go through each other, or pieces that touch without a weld or a bolt:
each one goes its own way in the model. Look at the 3D view before solving.

## Results

The steel yields at 0.9 F<sub>y</sub> in LRFD and at F<sub>y</sub>/1.67 in ASD, because no formula of the
code covers a joint of any shape and the margin has to go in the model.

*Analysis › Table* gives, for each combination, the shear and tension of each bolt, the largest force of
each weld (averaged over a tenth of its length) and the plastic strain of each piece. The last value depends
on the mesh size: compare joints with the same mesh.
