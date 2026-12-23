# HSS truss joints

A tubular truss is almost always built by welding the **branches** (diagonals and verticals)
directly to a continuous **chord**, without plates. The force of each branch then enters through a
thin wall, and it is that wall, not the weld or the member, that usually limits the joint.

In the Add connection dialog the four types are in the *Truss joints* family. The support of a
truss on a column is another topic (*Truss support on a column*).

The design is analytic, with the OpenConex engine
(`openconex.connections.truss.hss_joint`), which OpenFEMConex calls with the data of the project
(module `openfemconex.hss_joint_project`), and there is also a **CalculiX model**
(module `openfemconex.hj_fem`). The larger of the two governs and the joint passes only if both
pass. Codes: AISC 360-22 (Chapters H, J and K) and AISC Design Guide 24, 2nd ed. The sketches of this topic are the
program's own.

## Configurations

![Configurations](img/en/hj_configuraciones.png)

| Type | Branches |
|---|---|
| T or Y | Only one. It is a T if it comes at 90° and a Y if it is inclined |
| X | Two, on opposite faces of the chord. Branch 1 is the upper one |
| Gapped K | Two on the same face, without touching. It is an N if one of them comes at 90° |
| Overlapped K | Two on the same face, one partly welded on the other |

In a K joint branch 1 is the left one and branch 2 the right one. If the real joint has its
branches below the chord, turn it over: what matters is which face receives them.

The **angle θ** is the one between the axes of the branch and of the chord, from 15° to 90°. Below
30° the program designs the joint and warns: the weld at the heel is difficult and must be
confirmed with the shop.

In T, Y and X joints, *Branch 1 leans to the* tells which side it goes to as it leaves the chord.
It changes which side of the chord takes the horizontal component.

## Tubes and materials

- **Rectangular chord**: takes rectangular or round branches.
- **Round chord**: takes only round branches.
- The tubes are HSS or PIPE of the AISC catalogue, with their **design thickness** (0.93 of the
  nominal one in A500). Without a chosen steel, A500 Gr. C is used.
- The larger side of a rectangular tube lies in the plane of the truss, unless *Larger side out of
  plane* is checked.

Branch 2 repeats the tube, the steel and the weld of branch 1 while *Same as branch 1* is checked;
the angle is always its own. When it is unchecked, the data are copied.

A round branch on a rectangular chord is designed as a square one with a side equal to its
diameter, with π/4 of its strength.

Two ratios govern almost everything and are shown on each data page:

- **β**, width of the branch over width of the chord. With a small β the face of the chord bends
  easily; near 1 the force goes straight down the sidewalls.
- **γ**, half the width of the chord over its thickness. A chord with a thin wall (large γ) is
  weaker.

## Gap, overlap and eccentricity

![Geometry of the joint](img/en/hj_geometria.png)

In K and N joints the position of the branches is given in one of these ways and the program works
out the other:

- **By the gap g** between the toes of the branches, on the face of the chord, or by the
  **overlap O<sub>v</sub>**, the part of the footprint of the overlapping branch that lies on the
  other one.
- **By the eccentricity e**, from the axis of the chord to the point where the axes of the
  branches cross. It is positive if they cross farther from the branches than that axis.

With e = 0 the three axes cross at one point, but the gap that results may be too small to weld or
too large for the joint to work as a K.

The eccentricity leaves in the chord a moment equal to e times the difference of axial force
between its two sides. The program adds it, half to each side, when it checks the section of the
chord. If the model of the truss already has the eccentricity, check *The moment from e is already
in M0* so that it is not counted twice.

In an overlap, the **overlapping branch** is the one welded on the other. It must be the narrower
one, with the thinner wall.

## Split between K, Y and X

![Split between K, Y and X](img/en/hj_reparto.png)

The type of a joint does not depend only on its shape, but on **how the component** of each force
normal to the chord **is balanced** (§K3). The program decides it in each combination:

- The part balanced by the other branch on the same face works **as K**.
- The part that goes to a force on the opposite face (another branch, a purlin or a hanger) works
  **as X**.
- The rest is taken by shear in the chord and works **as Y**.

If the two components of a K joint differ by 20 % or less, everything counts as K. Otherwise each
part is compared with its own strength and the utilizations **are added**. A K with branches so far
apart that the face cannot balance them is designed as two Y joints.

The report gives these percentages in each combination.

## Limit states

![Limit states](img/en/hj_estados.png)

| Check | When it governs | Reference |
|---|---|---|
| Plastification of the chord face | Almost always, with low or medium β | Tables K3.1 and K3.2; Guide 24 |
| Punching of the chord | Branches almost as wide as the chord, or round tubes | Tables K3.1 and K3.2; Guide 24 |
| Sidewalls: yielding, crippling and buckling | T, Y and X with β above 0.85 | §J10; Guide 24 |
| Local yielding of the branch | Branch with a thin wall; always in overlaps | Table K3.2; Guide 24 |
| Shear of the chord | Between the branches of a gapped K or of an X | §G4, §G5; Guide 24 |
| Moments in the branch and distortion of the chord | T, Y and X with moment | §K4; Guide 24 |
| Total utilization of the branch | Sum of K, Y, X and moments | §K3 and §K4 |
| Section of the chord on each side | Heavily loaded chord or eccentric joint | §H1, §H3 |

The axial force and the moment that the chord already carries reduce the strength of its face with
the factor **Q<sub>f</sub>**: a joint that passes without load in the chord may not pass with it.

AISC 360-22 leaves the axial load of T, Y and X joints with a rectangular chord to Chapter J; the
program uses the formulas of Design Guide 24. In K joints the branches carry only axial force.

**What to change if it does not pass.** The thickness of the chord is the most effective: the
strength of its face grows almost with the square. Then, wider branches with a thinner wall. When
the joint does not pass, the report looks in the catalogue for the thinnest chord of the same size
and the narrowest branches of the same thickness with which every combination passes.

## Limits of applicability

The strengths come from tests and hold only within some limits of proportion. **Outside them the
joint does not pass**, even if its utilization is low, and the program marks it as an error.

| Limit | Values |
|---|---|
| Chord slenderness | B/t and H/t up to 35 (B/t up to 30 with overlap); D/t up to 50 (40 as X) |
| Branch slenderness | Up to 35 if rectangular and 50 if round; less in compression |
| Branch width | At least 0.25 of a rectangular chord or 0.2 of a round one; more in gapped K joints |
| Sides of the tube | The larger one, up to twice the smaller one |
| Steel | F<sub>y</sub> up to 52 ksi and F<sub>y</sub>/F<sub>u</sub> up to 0.8 (A500 Gr. C is accepted) |
| Eccentricity of a K | e/H between −0.55 and 0.25 |
| Gap | At least the sum of the thicknesses of the branches and 0.5 to 1.5 times B(1 − β) |
| Overlap | From 25 to 100 % |

Some depend on the combination, because they consider which branch is in compression or whether the
joint works as a K. The report gives the worst case of each one.

If the chord **ends near the joint**, give the distance from the branches to its open end: below a
minimum the face does not develop its strength and the tube must be closed with a cap plate.

## Weld

The force is not shared evenly around the branch, because the face of the chord is stiffer next to
its corners. There are three methods:

- **Effective length of §K5**: the fillet is sized for the force, but only the part of the contour
  that works counts. It is the default.
- **Develop the wall**: the throat resists what the wall of the branch yields, whatever the force.
  It is the only way with a fillet for K joints of round tubes and for round branches on a
  rectangular chord, where §K5 gives no effective length.
- **Complete penetration (CJP)**: without a check of the weld.

The **throat** is taken as 0.707 of the size of the fillet, which holds for faces at 90°. At the
heel and at the toe of an inclined branch the faces form another angle: give the effective throat
that results. The minimum size of Table J2.4 is also checked.

## CalculiX model

*Solve* also runs every joint with solid elements, in the
combinations ticked in *Loads*. The model has a piece of the chord, the end of each branch with its fillet, the rounded
corners of the tubes, steel that yields and large displacements. The side walls of a rectangular
chord start with a small bow, as those of real tubes do.

![Indentation of the chord face](img/en/hj_indentacion.png)

The model is checked with four criteria:

- **Indentation**: how much the foot of the branch sinks or rises relative to the middle of the
  side walls of the chord. It must be less than **3 % of the width of the chord**. This limit is
  from the IIW and CIDECT, and it defines the strength of many tests. AISC 360-22 asks to consider
  the deformation of the joint, but gives no value.
- **Plastic strain** of the chord and of each branch: up to 5 %, the limit chosen in *Settings*.
- **Weld**: the force that the wall of the branch passes to each part of the fillet. It is
  averaged over the most loaded quarter of the perimeter, a corner with half of its two sides,
  because the fillet spreads shorter peaks before it breaks.
- **Whole load**: if the model does not reach 100 % of the load, the joint does not pass.

The face of a thin chord deforms a lot before it breaks. That is why a joint may fail by
indentation with its steel far from its limit.

In a **K- or N-joint with gap** the two branches push and pull the same face. Their axes cross at the
eccentricity of the joint, so its moment is in the model: if M0 does not include it, each side of the
chord takes half. When the two fillets do not fit in the gap, the model makes them smaller; the check
of the weld uses the real throat.

In an **overlapped K- or N-joint** the overlapping branch ends on the other one and on the chord, and
is joined to both all around. The one below is welded to the chord also where it is hidden: that weld
must be made before the second branch is fitted. If both have the same width there is no room for
the fillet on the sides of the overlap, and there the model joins them only by the wall. The
indentation is measured at the foot that bears on the chord; if less than a quarter of the foot of
the overlapping branch reaches it, only the other one counts. Often the limit is not the face of the
chord but the plastic strain of the branches.

In an ASD combination the model carries the loads times 1.5, because its response is not linear
and the limits are strength limits.

The model does not change the limits of applicability: a joint outside them does not pass even if
the model resists. It does not include residual stresses, defects or the rupture of the steel or
of the weld.

## Joint curves

With *Joint curves with CalculiX* ticked in Identification, *Solve* adds these curves of the
same joints, each one with one more model:

- **Force-indentation**, in compression, in tension or both, by the sign of N1 in the
  combinations.
- **Moment-rotation**, in and out of plane, in the joints for which the code gives a moment
  strength.

The branch works alone, with the chord held at both ends. In a K-joint branch 1 is pushed or pulled
with the end of branch 2 held: the two forces balance on the face of the chord, one end of the chord
is free and the larger indentation of the two counts. The indentation of 1 % (service), that
of 3 % (limit) and the plastic strain of 5 % are marked, and the curve is compared with the
analytic design strength. The curves have no resistance factors: they describe the behaviour, not
the design strength.

The **initial stiffness** of the moment-rotation curve gives a spring for the model of the truss.
The report also gives the length of branch from which the joint behaves as rigid and the one up to
which it behaves as simple.

## Loads and report

![Signs of the forces](img/en/hj_signos.png)

Each load case holds, from the analysis of the truss:

- **N1** and **N2**: force of each branch, tension positive.
- **M1** and **M2**, in and out of plane, at the face of the chord: only in T, Y and X joints, and
  not with round branches on a rectangular chord. With an out-of-plane moment the branch must come
  at 90°.
- **N0**, **M0** and **V0**: axial force, moment and shear of the chord **on the left** of the
  joint. M0 is positive if it compresses the face of branch 1. The right side comes from
  equilibrium. Without V0 in any case, half of the normal force goes to each side.
- **F0**: force of a purlin or a hanger on the face without branches, positive if it pulls on it.

The ASCE 7 combinations are generated from the load types, in LRFD or ASD, and others can be added.
The report (HTML, PDF and Word) gives the data with the resulting geometry, the limits of
applicability, the loads and, in each combination, the results of the CalculiX model, the split between K, Y and X, the forces of the
chord on each side and the checks with their trace; at the end, the curves, the summary, the recommendations
and the fabrication requirements.

Buckling of the members, fatigue and the seismic requirements of AISC 341 are not checked. KT
joints, out-of-plane joints and chord reinforcement plates are not covered either.

## Validation

The engine was compared with Examples 9.1 to 9.5 and 10.1 to 10.4 of Design Guide 24 (Y, N, X and K
joints, round and rectangular, with gap, with overlap and with moment) and with its Examples 3.4
and 3.5 on welds. The difference is 1 % or less, from the rounding of the guide. The detail is in
the technical documentation of OpenConex (*Validation*).

The **CalculiX model** was compared with 13 published tests of T and X joints in compression, with
the measured sizes and steels of each one. The load is the largest up to an indentation of 3 % of
the width of the chord. β is the width of the branch over that of the chord, and the last column is
the design strength (LRFD) of the code, also with the measured steels.

| Joint (mm) | β | Test (kN) | Model (kN) | Model / test | AISC design (kN) |
|---|---|---|---|---|---|
| T, chord 200x200x8, branch 150x150x5 [1] | 0.75 | 446 | 479 | 1.07 | 384 |
| T, chord 100x100x8, branch 60x60x6 [1] | 0.60 | 279 | 313 | 1.12 | 222 |
| T, chord 200x200x6, branch 100x100x8 [2] | 0.50 | 171 | 130 | 0.76 | 115 |
| T, chord 400x400x16, branch 200x200x12.5 [2] | 0.50 | 1075 | 910 | 0.85 | 845 |
| X, chord 150x150x6, branches 125x125x4 [2] | 0.83 | 356 | 352 | 0.99 | 298 |
| X at 60°, chord 250x250x6, branches 150x150x6 [2] | 0.60 | 181 | 181 | 1.00 | 185 |
| X at 44°, chord 100x200x5, branches 100x150x5 [2] | 0.75 | 226 | 264 | 1.17 | 205 |
| X, chord 350x350x8, branches 300x300x8 [2] | 0.86 | 848 | 860 | 1.01 | 617 |
| X, chord 250x150x5, branches 125x125x5 [2] | 0.84 | 251 | 315 | 1.25 | 214 |
| X, chord 250x150x5, branches 150x150x5 [2] | 1.00 | 413 | 557 | 1.35 | 214 |
| X, chord 400x300x8, branches 300x300x8 [2] | 1.00 | 1291 | 1571 | 1.22 | 545 |
| Round T, chord 252x10, branch 152x6 [3] | 0.61 | 544 | 602 | 1.11 | 472 |
| Round T, chord 252x10, branch 201x6 [3] | 0.80 | 679 | 752 | 1.11 | 709 |

[1] Jehlička and Wald (2023), PMC10746440. [2] Becque and Wilkinson (2017), C450 steel, *J. Constr. Steel
Research*, White Rose 113178. [3] Chung et al., The Hong Kong Polytechnic University, PolyU 97404.

The model gives 1.08 times the test on average, with values between 0.76 and 1.35:

- With narrow branches (β = 0.50) the face of the chord is more flexible than in the test: the model
  is on the safe side.
- With branches almost as wide as the chord and **slender side walls** (the three X joints whose chord
  is deeper than wide) the model carries 22 to 35 % more than the test, probably because it lacks
  the residual stresses of the cold-formed tube. The bow counts too: with the one measured in the
  250x150x5 joint with β = 1, 2 to 3 mm, the model goes down from 557 to 502 kN. There the checks of the code govern, and they are below the
  three tests. That is why the joint must satisfy both: the model and the code.

**Gapped K-joints** were compared with 10 more tests. The sources give the largest load of each one,
which may come with more than 3 % of indentation, so the table gives the load of the model at 3 %,
the one that the program uses, and the largest that it reached.

| K-joint (mm) | Angle | Gap (mm) | Largest load of the test (kN) | Model at 3 % (kN) | Model / test | Largest load of the model (kN) | AISC design (kN) |
|---|---|---|---|---|---|---|---|
| Chord 100x3.8, branches 40x4.0 [4] | 45° | 43 | 102 | 57 | 0.56 | 78 | 68 |
| Chord 100x4.1, branches 60x4.2 [4] | 45° | 15 | 215 | 222 | 1.03 | 246 | 203 |
| Chord 99.8x4.3, branches 59.7x4.4 [4] | 45° | 15 | 172 | 182 | 1.06 | 197 | 157 |
| Chord 102x3.9, branches 64x3.3 [4] | 45° | 10 | 198 | 174 | 0.88 | 193 | 156 |
| Chord 102x4.2, branches 64x4.0 [4] | 45° | 10 | 193 | 182 | 0.94 | 199 | 154 |
| Chord 80.7x3.1, branches 38.1x3.1 [5] | 30° | 58 | 156 | 113 | 0.72 | 157 | 117 |
| Chord 80.4x3.1, branches 38.1x3.1 [5] | 45° | 22 | 157 | 90 | 0.57 | 113 | 93 |
| Chord 80.3x3.1, branches 51x3.0 [5] | 45° | 15 | 187 | 153 | 0.82 | 167 | 124 |
| Round, chord 101.5x2.8, branches 48x2.9 [6] | 30° | 87 | 110 | 121 | 1.10 | 122 | 74 |
| Round, chord 101x2.8, branches 72.3x2.9 [6] | 30° | 24 | 172 | 196 | 1.14 | 197 | 105 |

[4] Tests of Delft University for CIDECT, published in *Applied Sciences* 9(8), 1553 (2019).
[5] Young and Rasmussen, and [6] Hasham and Rasmussen, University of Sydney: stainless steel tubes,
with their material curve; the design column uses the 0.2 % proof stress.

At 3 % the model gives 0.88 times the largest load of the test on average, between 0.56 and
1.14, and its largest load, 0.99 times. The low values are narrow branches (less than half of
the chord), which in the tests keep gaining load after the face has sunk more than 3 %. For some of
them the model gives less than the strength of the code, and then the model governs.

**Overlapped K-joints** were compared with the 4 tests of the same series of round stainless steel
tubes [6] that have all their sizes. The overlapping branch is in tension. No tests with complete data
were found of rectangular overlapped joints or of carbon steel ones.

| Overlapped K-joint, round (mm) | Angle | Overlap | Largest load of the test (kN) | Model up to 3 % (kN) | Model / test | AISC design (kN) |
|---|---|---|---|---|---|---|
| Chord 100.8x2.8, branches 72.8x3.0 [6] | 45° | 19 % | 176 | 196 | 1.11 | 132 |
| Chord 101.3x2.9, branches 72.5x3.1 [6] | 60° | 33 % | 175 | 222 | 1.27 | 103 |
| Chord 102x2.9, branches 101.8x2.8 [6] | 45° | 29 % | 235 | 256 | 1.09 | 176 |
| Chord 101.8x2.9, branches 101.8x2.8 [6] | 60° | 49 % | 237 | 288 | 1.22 | 143 |

The model gives 1.17 times the largest load of the test on average, between 1.09 and 1.27, so on its own
it is **on the unsafe side**. The design strength of the code is below the four tests and it is the
one that governs in them. All of them are outside some limit of applicability (stainless steel,
overlap of less than 25 % or slender branches).

Two carbon steel joints under **cyclic** load [7] are left out of the table. They have round branches
at 45° and an overlap of about 30 %: 232 kN with a round 159x6 chord and 235 kN with a square 200x8
one. That is much less than the design strength of the code (378 and 317 kN) and about half of what the
model gives (466 and 488 kN). The source does not give the direction of the eccentricity or say which
force that load is, so the cause could not be found. [7] *Applied Sciences* 9(7), 1456 (2019).

The model in tension or with moment, and the force of the welds, were not compared with tests.
