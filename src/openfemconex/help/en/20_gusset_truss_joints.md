# Truss joints with a gusset plate

In many trusses the diagonals and the posts are not welded straight to the chord: they meet at a
**gusset**, a plate in the plane of the truss, and the gusset is joined to a **chord** that runs
through the joint. The gusset gathers the forces of the members, balances them against each other
and hands to the chord only what is left.

In the Add connection dialog the three types (chord of two angles, of a tee and of an HSS tube)
are in the *Truss joints* family. Tubes welded without a gusset are another topic (*HSS truss
joints*), and so is the support of the truss (*Truss-to-column support*).

The calculation is analytic, with the OpenConex engine
(`openconex.connections.truss.gusset_joint`), which OpenFEMConex calls with the data of the project
(module `openfemconex.gusset_joint_project`). This type has no CalculiX model yet.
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

## Loads and report

![Signs of the forces](img/en/gj_signos.png)

Each load case carries, from the analysis of the truss:

- **P left**, **P post** and **P right**: force of each member, positive in tension.
- **N0**, **M0** and **V0**: axial force, moment and shear of the chord **to the left** of the
  joint. M0 is positive if it compresses the side of the gusset, and V0 if it points to it. The
  right side comes from equilibrium. Without V0 in any case, half of the normal force goes to each
  side.
- **F0** and **H0**: load applied at the node (a purlin, a hanger), normal to the chord and along
  it.

The ASCE 7 combinations are generated from the types of load, in LRFD or ASD, and others can be
added. The report (HTML, PDF and Word) gives the data with the geometry that comes out, the loads,
the layout of bolts and welds and, for each combination, the forces of the joint and the checks
with their trace; at the end, the summary, the recommendations and the requirements for
fabrication and erection.

Buckling of the members, fatigue and the seismic requirements of AISC 341 are not checked. A chord
spliced at the joint, ridge and support joints and two parallel gussets are not included either.

## Validation

No joint of this type fully solved with AISC 360-22 was found, so the engine was checked **in
parts**: with Example 5.9 of Design Guide 29 (forces at the edge and between the members, and free
edge), with Examples 7.2 and 8.1 of Design Guide 24 (slotted HSS and longitudinal plate on the face
of an HSS) and with hand calculations for the rest. The difference with the examples is 1 % or less
(1.5 % in one force). The details are in the technical documentation of OpenConex (*Validación*).

There is no published value to compare the moment on the face of the HSS chord, its sum with the
force or the partial shear plane with the AISC factors.
