# HSS truss joints

A tubular truss is almost always built by welding the **branches** (diagonals and verticals)
directly to a continuous **chord**, without plates. The force of each branch then enters through a
thin wall, and it is that wall, not the weld or the member, that usually limits the joint.

In the Add connection dialog the four types are in the *Truss joints* family. The support of a
truss on a column is another topic (*Truss support on a column*).

The design is **analytic**, with the OpenConex engine
(`openconex.connections.truss.hss_joint`), which OpenFEMConex calls with the data of the project
(module `openfemconex.hss_joint_project`). This connection has no CalculiX model yet. Codes: AISC
360-22 (Chapters H, J and K) and AISC Design Guide 24, 2nd ed. The sketches of this topic are the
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
applicability, the loads and, in each combination, the split between K, Y and X, the forces of the
chord on each side and the checks with their trace; at the end, the summary, the recommendations
and the fabrication requirements.

Buckling of the members, fatigue and the seismic requirements of AISC 341 are not checked. KT
joints, out-of-plane joints and chord reinforcement plates are not covered either.

## Validation

The engine was compared with Examples 9.1 to 9.5 and 10.1 to 10.4 of Design Guide 24 (Y, N, X and K
joints, round and rectangular, with gap, with overlap and with moment) and with its Examples 3.4
and 3.5 on welds. The difference is 1 % or less, from the rounding of the guide. The detail is in
the technical documentation of OpenConex (*Validation*).
