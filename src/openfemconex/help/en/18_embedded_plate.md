# Embedded plate in concrete

A **steel beam** reaches a concrete **wall** or **rectangular column** and is joined with a
**shear tab** welded on site to an **embedded plate**: a plate cast flush with the face of the
concrete and anchored with **headed studs** welded to its back. It is the usual joint between
floor beams and a concrete core.

In the Add connection dialog the two types are in the family *Embedded plate in concrete*. A beam
joined with bolts that go through the wall is another topic (*Through-bolts in concrete*).

The calculation has two parts: the **analytic** checks of the OpenConex engine
(`openconex.connections.embedded_plate`), which OpenFEMConex calls with the data of the project
(module `openfemconex.embedded_plate_project`), and a **CalculiX model** (module
`openfemconex.embedded_plate_fem`). The larger ratio governs each check. The
seismic requirements of ACI 318-19 §17.10 are turned on in the *Seismic* page.
Codes: ACI 318-19 Chapter 17, AISC 360-22, AISC Manual 16th ed. (Part 10) and
AWS D1.1 for the headed studs. The sketches of this topic are the program's own drawings.

## Configurations

| Data | Options |
|---|---|
| Member | Wall, or rectangular column with its two side edges |
| Shear tab | Conventional (one bolt line, a ≤ 3½ in) or extended (one or two lines farther out) |

The **conventional** tab is the best choice for this connection: the moment that reaches the
headed studs is proportional to the distance a, and the concrete usually governs. The extended one
helps when the beam cannot come close, but it needs longer studs or anchor reinforcement.

## How the force travels

![How the force travels](img/en/pe_fuerzas.png)

The beam hands over its reaction **V** at the bolts of the shear tab, at a distance **a** from the
face of the concrete, and its axial force **P**. The embedded plate then takes the shear V, the
moment **M = V·a** and the axial force. In an extended tab with two lines, a is measured to the
centre of the group.

- **Shear**: shared equally among the headed studs. If the shear tab is not at their centre, the
  torsion V·x is added.
- **Tension**: the plate turns as a rigid body. The studs work only in tension and the concrete
  only in compression. The compressed concrete is counted over the outline of the shear tab plus a
  strip around it (*Strip that bears on the concrete*; empty: two thicknesses of the embedded
  plate), because a thin plate bends and does not bear over its whole height.

Friction between the plate and the concrete is not counted. The bearing strip is an interpretation
of the program: a wider strip lowers the calculated tension of the studs.

## Shear tab

Its data and checks are those of the simple shear connection (topic *Single-plate shear connection*): bolt group,
bearing and tearout, shear and block shear of the plate, weld of at least 5t<sub>p</sub>/8, the
rule of Manual Table 10-9 and, in the extended one, flexure and buckling. The thickness of the
support that takes the weld is that of the embedded plate.

The **distance a** is the value with most influence on the headed studs: make it as small as the
erection allows.

## Embedded plate

Its width, height, thickness and steel are given, and the position of the shear tab from its
centre, seen from the beam. The program checks:

- **Bending from the studs in tension**: each stud pulls the plate with a lever to the shear tab;
  the width that works grows at 45° and is limited by the next studs and the edge
  (AISC 360-22 §F11).
- **Bending from the compression of the concrete**, as a cantilever of the bearing strip.
- **Bearing of the concrete** (ACI 318-19 §22.8.3).
- **That the weld of the shear tab fits**, even with the placement tolerance.

A thick plate spreads the force better and avoids the prying of the studs, which this calculation
does not include.

## Headed studs

They are those of AWS D1.1, type B: F<sub>u</sub> = 65 ksi and F<sub>y</sub> = 51 ksi unless another
value is given. Standard diameters: 3/8, 1/2, 5/8, 3/4, 7/8 and 1 in. The **nominal length** is that
of the catalogue, before welding; the program takes off what melts when welding (1/8 to 1/4 in).

The **effective embedment** h<sub>ef</sub> goes from the face of the concrete to the bearing face of
the head and includes the thickness of the plate, while the plate stays inside the breakout cone.

Unlike a threaded anchor, a stud welded to the plate does not lose strength at the thread and its
shear does not take the 0.6 factor (§17.7.1.2). The least spacing is 4 diameters (Table 17.9.2(a))
and the diameter should not be more than 2.5 times the thickness of the plate.

## Wall or column

The **thickness** is that of the concrete in the direction of the studs. The **edges** are measured
from the centre of the embedded plate; an empty edge is far away and does not limit the strength.
In a column, the side edges come from its width and the position of the plate.

Other data: f'c, cover, type of concrete (λ), cracked concrete, supplementary reinforcement and
edge reinforcement. The program also checks the cover behind the head and toward the edges.

## Concrete failures in tension

![Concrete failures in tension](img/en/pe_traccion.png)

| Limit state | Reference |
|---|---|
| Steel of the stud in tension | §17.6.1 |
| Concrete breakout of the group in tension, with its eccentricity in both directions | §17.6.2 |
| Pullout of a stud | §17.6.3 |
| Side-face blowout, when h<sub>ef</sub> is more than 2.5 times the edge distance | §17.6.4 |

The **concrete breakout** is the one that usually governs. It grows with h<sub>ef</sub><sup>1.5</sup>
and with the spacing of the studs. The concrete is taken as **cracked** unless the analysis shows
that it does not crack in service. **Supplementary reinforcement** ties the cone and raises φ from
0.70 to 0.75.

## Concrete failures in shear

![Concrete failures in shear](img/en/pe_corte.png)

| Limit state | When |
|---|---|
| Steel of the studs in shear | Always; if the rows near the edge break first with their part of the shear, only the farthest row counts |
| Breakout **toward the edge** that the shear pushes | With a bottom edge (or a top one if V is upward) |
| Breakout **parallel to the side edges** | Always in columns; in walls with a side edge |
| Breakout **from the torsion** of the group | Shear tab off the centre, near a side edge |
| **Pryout** | Always |

In studs welded to the same plate, the breakout toward the edge is measured from the **farthest
row** (§17.7.2). **Edge reinforcement** multiplies the strength by 1.2 with a No. 4 bar or larger,
or by 1.4 if it also has stirrups at no more than 4 in.

The **interaction** of tension and shear (§17.8) adds the two larger ratios, with a limit of 1.2 when
both are over 0.2.

## Placement tolerance

![Placement tolerance](img/en/pe_tolerancia.png)

The plate is fixed to the formwork and may move during the pour; the beam stays on its line. The
program repeats every check with the plate at the **four corners** of the tolerance and keeps the
worst result of each one. The usual value is ±1 in both ways. With a tolerance of 0 only the design
position is calculated.

If the plate ended farther than the tolerance, enter the measured position (*Shear tab: to the right
of / above the centre*) with a tolerance of 0 and solve again.

## Anchor reinforcement

When the concrete is not enough, bars that sew the breakout can be given (§17.5.2.1):

- **Tension**: bars next to the studs, at no more than 0.5 h<sub>ef</sub>, anchored on both sides of
  the breakout surface. They replace the concrete breakout.
- **Shear**: hairpins around the farthest studs, parallel to the shear. They replace the breakout
  **toward the edge**, not the one parallel to the side edges.

In both cases φ = 0.75 and the development of the bars is checked. The straight length is measured
beyond the breakout surface.

## Bending of the wall or column

The moment of the connection, V (a + h/2), goes into the wall or column and is shared above and
below the plate. Tick *Check the bending of the member* and give its vertical bars to check it with
the strain compatibility of ACI 318-19 §22. **α** is the part taken by the more loaded side: 0.5
with equal stiffness, 1.0 in the least favourable case. In a wall, a strip as wide as the plate plus
one thickness on each side works.

It is a **local** review: the moment of the connection is only added to the given axial force, not
to the moments of the global analysis.

## CalculiX model

![CalculiX model](img/en/pe_modelo.png)

*Solve* runs a model for each combination ticked in Loads and one more for the moment-rotation
curve. The beam, its bolts and the shear tab are those of the simple shear connection (topic
*Single-plate shear connection*). The support is the embedded plate on its concrete:

- **Embedded plate**: elastic-plastic steel; it takes its bending and the prying of the studs.
- **Concrete**: elastic, without cracks. The wall or column goes on past the block that is
  modelled; a face at an edge is free.
- **Contact** without friction between the back of the plate and the concrete. The sides of the
  plate do not push the concrete.
- **Headed studs**: along them, the stiffness E·A/L of the shank with its yielding and strength;
  across them, the load-slip law of Ollgaard, Slutter and Fisher (1971).

An elastic model cannot break the concrete. The failures are therefore checked with **ACI 318-19
and the forces that the model gives to each stud**; they are the checks "with FEM demands" of the
report. The plastic strains of the steel, the bearing under the plate, the weld and the bolts of
the shear tab are checked too.

The plate is modelled at the corner of the tolerance that demands the most from the headed studs.
The FEM usually gives more tension than the analytic design for two reasons: the shear passes to the
studs at the **back** of the plate, which adds V·t to the moment, and a thin plate concentrates the
force in the studs near the shear tab.

The combinations with an **upward** reaction only have analytic checks.

## Rotation and moment-rotation curve

The connection must let the end of the beam rotate. The **required rotation** is the larger of the
target (0.03 rad if no other is given) and the elastic rotation of the simply supported beam with
the largest reaction, plus the story drift if ticked.

For the **curve**, the beam is loaded up to its largest reaction and then its end is turned with that
load. The available rotation is the first of these: the rupture of a bolt of the shear tab, the
moment when the headed studs or the concrete reach their **nominal strength** in ACI 318 (φ = 1), and
the contact of the bottom flange with the concrete.

The elastic concrete does not rotate from cracks. Near failure the curve is stiffer than a test, so
the available rotation is on the safe side.

## Seismic design

In a structure of seismic design category **C to F**, turn on the *Seismic* page. It needs a
load case of type **E**. The program applies ACI 318-19 §17.10:

- **20 % threshold** (§17.10.5.1 and §17.10.6.1). In each combination it checks which part of the
  tension and of the shear of the studs comes from the earthquake. Up to 20 %, the normal rules
  hold, with the earthquake not amplified. The part of the tension is the larger of what the
  earthquake adds and what it gives alone (interpretation of the program).
- **Concrete in tension times 0.75** (§17.10.5.4) when the earthquake exceeds the threshold:
  breakout, pullout and side-face blowout. Steel, shear and anchor reinforcement are not reduced.

What remains is how the anchors are protected from a brittle failure:

| Option | Tension | Shear | What it needs |
|---|---|---|---|
| Ω0 | Combinations with Ω0 | Combinations with Ω0 | Ω0 in Loads |
| Ductile studs | Earthquake not amplified | Combinations with Ω0 | Ω0 in Loads |
| Yielding of the shear tab | Forces with which the tab yields | The same | R_y |
| Largest force of the beam | Given reaction | The same | Largest reaction |

**Ductile studs.** The most loaded stud must reach 1.2 times the nominal strength of its steel
before the concrete reaches its own. It also needs 8 diameters to stretch between the plate and the
head. The shank must be without bond along that length; the program does not check it. This option
does not exist for shear.

**Yielding of the shear tab.** The program takes the smallest load with which the tab yields in
bending, shear or tension, with 1.1 R_y F_y, and designs the studs and the concrete for it. It
appears as one more combination, named *fluencia* (yielding). The shear tab is checked with the
earthquake not amplified.

The **CalculiX model** uses the same rules with the forces of each stud. The *fluencia* combination
is not solved: the forces of the studs are amplified in proportion.

Chapter 17 does not cover anchors in **plastic hinge** zones (§17.10.2).

## Loads and report

In the Loads tab, **V** is the vertical reaction of the beam, positive downward, and **P** its axial
force, **positive in compression**: a negative value pulls the plate. The program adds the moment
V·a. The combinations are **LRFD**, because ACI 318 is a strength design code.

The report (HTML, PDF and Word) gives the data, the layout, the loads and, in each combination, the
tension and shear of each headed stud with the plate in its place, the checks with their trace, a
summary, recommendations for what does not pass and the installation requirements.

## Validation

The engine was compared with four examples of ACI 349.2R-07, with Examples 10 and 12 of ACI 355.3R-11
(a plate with eight studs and eccentric shear: interaction of 1.16 against 1.12; a plate with six
studs under earthquake: the same strengths, and the steel governs) and with six tests of
the University of Alberta (Smithaniuk, 2022) on embedded plates with a shear tab or angles near an
edge: they carried between 1.5 and 1.7 times the calculated nominal strength, with the expected
failure.

The CalculiX model of the test with a shear tab gives a nominal strength of 138 kN; the tests reached
between 254 and 287 kN (1.8 to 2.1 times). Its plate rotation at 150 kN is 0.0014 rad, on the stiff
side of the measured ones, which include cracks and the rotation of the block. The details are in the technical documentation of OpenConex (*Validation*).
