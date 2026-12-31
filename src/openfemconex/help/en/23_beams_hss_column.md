# Beams to HSS column

Moment connections of a W beam to a **square or rectangular HSS column**. A tubular column has
no web behind its face: the force of the beam flanges has to reach the two side walls of the
tube. The five details of this topic are five ways to take it there.

The checks are those of the OpenConex engine (module
`openconex.connections.moment.hss_column`), which OpenFEMConex calls with the data of the
project (module `openfemconex.hss_moment_project`). Codes: AISC 360-22 (Chapters J and K), AISC
Manual 16th ed. (Parts 8, 9 and 10), AISC Design Guide 24, 2nd ed. (Chapter 6) and, if asked for,
AISC 341-22 §E1. The figures are the program's own drawings.

All five also have a **finite element model** and its **moment-rotation curve**, explained at the
end. Round columns and concrete-filled columns are not available.

## The five details

![The five details](img/en/mh_detalles.png)

| Detail | How the flange force passes | When it suits |
|---|---|---|
| External diaphragm | A plate goes around the tube at each flange. The force goes through its two side strips. | High moments without cutting the column. |
| Flanges welded to the face | The flange pushes or pulls the face of the tube, which bends. | Low moments, thick column wall, flange almost as wide as the tube. |
| Through plates | The tube is cut and the plate goes through it. | High moments with beams on both faces. |
| WT on each flange | The flange of the WT is welded to the two corners of the tube and its stem is bolted to the beam. | Beams on one face, bolted erection. |
| Internal diaphragm | The flanges are welded to the face and a plate inside the tube, at each of them, takes the force to the side walls. | High moments with nothing outside the column, if the shop can weld and inspect inside. |

In all five, a single plate on the web takes the shear. When the detail changes, the program
shows only the data pages that are needed.

**Flange force.** P<sub>f</sub> = M / d<sub>m</sub> + |P| / 2, with d<sub>m</sub> the distance
between the centres of the two parts that carry the force and P the axial force of the beam.
With beams on both faces, each side is checked with the larger of the two moments and of the
two shears.

## The HSS column

It is chosen from the AISC catalogue. The program uses the **design thickness** t (0.93 of the
nominal one in A500 tubes) and calls B the width of the face the beam reaches and H the depth of
the column along the beam. In a rectangular tube the beam reaches the narrow face, unless the
opposite option is ticked.

Checks of the column, common to the details that load its walls:

- **Local yielding of the side walls** (AISC 360-22 §J10.2) and **crippling** (§J10.3), with two
  walls. With beams on both faces, **buckling** of the walls is added (§J10.5).
- **Q<sub>f</sub>**, the reduction for the stresses of the column (Eq. K1-4 and K1-6). That is
  why P<sub>c</sub> and M<sub>c</sub> are asked for.
- **Panel zone**: §J10.6 with the shear area of §G4, A<sub>w</sub> = 2t(H − 3t), for the
  difference between the flange forces of the two beams less the shear of the column. Neither
  AISC 360-22 nor Design Guide 24 gives a rule for the tube: **it is a criterion of this
  program**.
- **End of the column.** If the top flange is close to the free end, the walls resist half
  (§K1.4). Type the distance; empty, the column continues.

The whole column, with its slenderness and its moments, is designed separately.

## Web plate

Single plate welded to the face of the tube with a fillet on each side and bolted to the beam
web in one vertical line. The bolts (shear, bearing and tearout), the plate (yielding, rupture
and block shear), its weld and the rupture of the wall at the weld are checked.

The face must not be slender, (B − 3t)/t ≤ 1.40 √(E/F<sub>y</sub>), and the plate with its
fillets must fit on the flat part.

**The wall takes the moment of the shear.** In these connections the flanges take the moment,
so the web plate works in direct shear. If you tick the option, the wall also takes V·a, with a
the distance from the face to the bolts, and its punching is checked with Eq. 10-10 of the
Manual: M<sub>n</sub> = F<sub>u</sub> t l<sub>p</sub>² / 5.

## Flanges welded to the face

![Flanges welded to the face of the tube](img/en/mh_welded_directly.png)

The flanges are welded to the face with complete penetration or with fillets on both of their
faces. The face is stiff next to the side walls and flexible at the middle. With β =
b<sub>f</sub>/B:

- **Uneven yielding of the flange** (Eq. K1-1): only the effective width B<sub>e</sub> works.
  The program uses φ = 0.90 of §J4.1; Design Guide 24 uses 0.95.
- **Plastification of the face** (Design Guide 24, §6.4), multiplied by Q<sub>f</sub>.
- **Punching of the face**, if the flange is narrower than B − 2t.
- **Fillets of the flange**, with the effective length of §K5 (2 B<sub>e</sub>, not
  2 b<sub>f</sub>).

**It is a partially restrained connection.** The rotation of the face must be included in the
analysis of the structure. If the flange is wider than the face, the connection does not
comply.

## External diaphragm

![External diaphragm and its strips](img/en/mh_external_diaphragm.png)

Two plates go around the column, one per flange, without cutting it. They are joined to the beam
with bolts, with fillets (lapped) or butt welded to the flange. There are two methods for the
strength of the diaphragm:

- **Side strips, AISC** (default). Each strip, of width w<sub>s</sub>, takes half of the force:
  yielding and rupture in tension (§J4.1) and compression (§J4.4), as in §6.2 of Design Guide
  24. The strip must meet w<sub>s</sub>/t<sub>p</sub> ≤ 0.45 √(E/F<sub>y</sub>).
- **CIDECT equation, which is not AISC**. Ultimate strength of Design Guide 9 (Table 8.3) for a
  **hollow** tube:
  P = 3.17 (t/b)<sup>2/3</sup> (t<sub>d</sub>/b)<sup>2/3</sup> ((t + h<sub>d</sub>)/b)<sup>1/3</sup>
  b² F<sub>u</sub>. CIDECT gives no resistance factor: **φ = 0.75 and Ω = 2.00 are chosen by this
  program**. In a rectangular tube the smaller of B and H is used. Its range is checked: 17 ≤ b/t
  ≤ 67, 0.07 ≤ h<sub>d</sub>/b ≤ 0.4, 0.75 ≤ t<sub>d</sub>/t ≤ 2, angle of the transition of 30°
  or less and (b/2 + h<sub>d</sub>)/t<sub>d</sub> ≤ 240/√F<sub>y</sub>. The coefficient 3.74,
  which appears in other examples, is for **concrete-filled** columns and is not valid here.

**Weld to the column.** The fillets of the two side walls take the difference between the flange
forces of the two beams. With only one beam, the whole force. It is a criterion of this program.
Weld the diaphragm all around even though the calculation only counts those fillets.

## Through plates

![Through plate](img/en/mh_through_plate.png)

The column is cut at each flange and the plate goes through the cut. The force of one beam
reaches the other through the plate, and only the difference enters the column. Checks:

- **The plate**: yielding and rupture in tension, block shear and compression up to the first
  bolt, with the Whitmore width.
- **The weld to the column**, which joins the two pieces of the tube: axial load plus shears,
  and the larger of the moment of the column and half of the moment that the beams leave, with
  the elastic method (Design Guide 24, Example 6.4). The program adds the difference between the
  flange forces, spread around the perimeter; **that part is its own criterion**.
- **The thickness of the wall** next to that weld (Manual Eq. 9-6), in proportion to how much
  the weld works.

The plate must stick out of the tube the size of the fillet on each side.

## WT on each flange

![WT welded to the corners of the tube](img/en/mh_wt.png)

The flange of the WT goes against the face of the tube and is welded to its two corners with
flare bevel groove welds. The length of the WT must reach both corners. Checks:

- **The stem of the WT**: yielding, rupture, block shear and compression.
- **Bending of the flange of the WT** between the two walls (§J10.1) and **yielding of its
  stem** next to them (§J10.2), both with half because they are at an end.
- **Rupture of the wall** of the tube next to the weld (§J4.1).
- **The weld of the corners** (§J2.4), with the throat of Table J2.2: 5/16 of the radius, or 5/8
  with GMAW and FCAW-G. The outside radius is taken as 2t. Choose the process the shop will use.

The gap between the beam and the column must be larger than the thickness of the flange of the
WT.

## Internal diaphragm

![Internal diaphragm](img/en/mh_internal_diaphragm.png)

The flanges are welded to the face of the tube and inside it there is a plate at the height of each
one, welded to the four walls. Design Guide 24 does not cover this detail. The program checks each
plate as the stiffener of AISC 360-22 §J10.8, with the **whole** flange force, without taking off
what the face resists. **It is a criterion of this program.**

- **The beam flange**: yielding at the face of the column (§J4.1) and, if it has fillets, their
  strength (§J2.4).
- **The plate**: yielding, rupture and compression on its flat width, B − 3t, and shear yielding and
  rupture next to the two side walls, on the length H − 3t.
- **Its weld to the loaded face**, with the whole flange force. With an empty size it has complete
  joint penetration and needs no check.
- **Its weld to the side walls** and the rupture of those walls, with the difference between the
  flange forces of the two beams. With only one beam, the whole force.
- **Minimum sizes** of §J10.8: the width of the plate, at least 2/3 of b<sub>f</sub>, and its
  thickness, at least t<sub>f</sub>/2 and 1/16 of the width of each half.

**How it is made.** The column has to be cut, or a window opened in it, and closed again with
complete joint penetration. The last weld of the diaphragm can hardly be inspected afterwards. In a
test of Universidad Autónoma Metropolitana, **the weld of the plate to the loaded face had a brittle
fracture**: require a qualified procedure and ultrasonic testing, or use another detail.

## Ordinary moment frames (OMF)

On the *Seismic design* page the connection can be asked to meet AISC 341-22 §E1.6, for an **ordinary
moment frame**. AISC 358-22 does not prequalify these connections for intermediate (IMF) or special
(SMF) moment frames, and the program does not accept them. There are two ways:

- **FR, fully restrained.** All the limit states of the connection are checked with M = 1.1
  R<sub>y</sub> M<sub>p</sub> of the beam (divided by 1.5 in ASD) and with the shear of Eq. E1-1: V =
  V<sub>g</sub> + 2 (1.1 R<sub>y</sub> M<sub>p</sub>) / L<sub>cf</sub>. The beam has its expected
  strengths, R<sub>y</sub>F<sub>y</sub> and R<sub>t</sub>F<sub>u</sub> (§A3.2). The panel zone stays
  with the forces of the analysis, as the note of §E1.6b allows, and the yielding of the beam flange is
  not checked: it is the beam that has to yield.
- **PR, partially restrained** (§E1.6c). The nominal strength of the connection must reach 0.5
  M<sub>p</sub>. The shear comes from the same equation with that strength instead of M<sub>p</sub>.
  The moments are those of the combinations, and the analysis of the structure must include the
  stiffness of the connection.

L<sub>cf</sub> is the clear span, the same as in the moment-rotation curve, and V<sub>g</sub> the
gravity shear of the seismic combination. With beams on both faces, the earthquake bends them in
opposite directions, and that is the condition checked.

The **moment-rotation curve** checks the chosen class: K<sub>s</sub> L / EI ≥ 20 for FR, and a moment
of at least 0.5 M<sub>p</sub> up to 0.02 rad for PR. The model does not count the friction of
pretensioned bolts: with bolts on the flanges the result is often PR (the through plate of example
MT-3 gives 13), and with welded flanges and an internal diaphragm, FR (34 for that of MT-7). The rest of the frame (the beam, the column,
their bracing and the combinations with overstrength) is designed separately.

## Flange bolts

Two lines of bolts on each flange, with standard holes and in bearing. The rows, the spacing,
the gage and the distances to the end of the plate and of the beam are given. The shear, bearing
and tearout of the bolts are checked, and also the block shear of the beam flange and the
**flexural rupture of the beam** at its holes (§F13.1).

The minimum and maximum spacing and edge distances (§J3.3 to §J3.6) appear as checks: if one is
not met, the connection does not comply, even if the strength is enough.

## Signs of the loads

![Positive directions](img/en/mh_signos.png)

The loads are service loads, given at the column face. M and M2 **with the same sign balance
each other** in the column, as with gravity load; with opposite signs they add up, as with wind
or earthquake. P<sub>c</sub> is positive in compression. A positive V<sub>c</sub> relieves the
panel zone. V2 and M2 only count if beams on both faces are ticked.

## Finite element model

*Solve* runs CalculiX for the combinations ticked in Loads. The five details have a model, provided
that their pieces meet: the welded flange no wider than the face, and the through plate and the WT at
least as wide as the tube. Otherwise the verdict is only analytic and the report says so.

**What the model has.** A piece of column above and below the beam, with two elements through its
wall, the beam or the two beams, the diaphragms, the through plates or the WTs, and
the web plate. The steels are elastoplastic
and the calculation follows large displacements: the local buckling of the strips, of the walls or
of the flange appears by itself.

- **Complete penetration**: the flange shares its nodes with the tube face. **Flange fillets**:
  wedges with their real legs.
- **Fillets of the diaphragms, of the through plates and of the web plate**: stiff springs along each
  welded edge; their force is compared with the strength of the fillet.
- **Through plates**: the tube is cut at each plate, and its pieces are joined to it only by the welds
  above and below.
- **WT**: its flange is joined to the tube only at the two welds of the corners. The bearing of the
  flange on the face is not counted.
- **Internal diaphragm**: springs between the plate and the four walls, on its flat part.
- **Bolts**: one spring per bolt between the steel around its two holes, under the head and the nut.
- **Column**: its ends do not move sideways and are free to turn. It carries P<sub>c</sub> and
  M<sub>c</sub>. The corners of the tube are modelled square.
- **ASD**: the loads are multiplied by 1.5, and the forces are then divided by 1.5.

**What is checked.** The larger ratio of the model and of the analytic calculation governs, and if
either fails, the connection fails.

| Check | Limit |
|---|---|
| Load reached | The model takes the full load |
| Displacement of the face (flanges welded to it, with or without internal diaphragm) | 3 % of B, the deformation limit of CIDECT and IIW |
| Plastic strain of column, beam, diaphragms, through plates, WTs and web plate | The limit in Analysis, 5 % by default |
| Bolts of the web and of the flanges | Shear and bearing, §J3 |
| Fillets of the web plate, of the diaphragms, of the through plates and of the flanges; welds of the WTs | §J2.4 |

The web bolts can come out more loaded than in the analytic calculation: that one gives the whole
moment to the flanges, and in the model the web takes its part, above all with a butt-welded
diaphragm.

The model does not represent fracture or the residual stresses of welding.

## Moment-rotation curve

*Solve* always calculates the curve, in a separate model. The end of the beam is turned up to 0.06
rad (0.025 rad with diaphragms or through plates, where the beam is already plastic) with no other load; with beams on both faces, both turn, as under gravity load. The rotation is
that of the beam next to the connection, less its own elastic bending, relative to the axis of the
column. The chart also has the rotation relative to the side walls, which leaves out the panel
zone.

**Classification** (Commentary to AISC 360-22 §B3.4), with the secant stiffness K<sub>s</sub> at
the service moment, the **clear span** L and the inertia of the beam:

- **FR**, fully restrained: K<sub>s</sub> L / EI ≥ 20.
- **PR**, partially restrained: between 2 and 20. The analysis of the structure must include the
  stiffness of the connection.
- **Simple**: ≤ 2. It cannot count as a moment connection.

If the beam becomes plastic before the connection, the curve ends at the plastic moment of the
beam.

![Plastic strain in the model of the test with an external diaphragm: the beam buckles past the diaphragm](img/en/mh_modelo.png)

**Comparison with tests.** The model was compared with published tests:

| Case | Result | Test | Model |
|---|---|---|---|
| Beam welded to the face, 200×150×6.4 tube, 203 mm beam | Moment with the face displaced 3 % of B | 23.9 and 24.7 kN·m | 24.3 kN·m |
| The same, 303 mm beam | Same | 33.5 kN·m | 32.7 kN·m |
| 250×150×6.4 tube, 303 mm beam | Same | 28.8 and 28.7 kN·m | 28.0 kN·m |
| Welded flanges, W16X36 and HSS12X12X1/2 | Moment at 0.04 rad | 112 kN·m | 98 to 120 kN·m |
| External diaphragm, W16X36 and HSS12X12X1/2 | Largest moment | 373 to 382 kN·m one way and 522 kN·m the other | 359 to 393 kN·m |

The first three are from *Experimental investigation of welded I-beam to RHS column connections*
(REM, SciELO), with the measured steel of the tube. The last two are cyclic tests of Universidad
Autónoma Metropolitana, which do not report the strength of their steels: the first value of the
model is with the specified minimum strengths and the second with the expected ones. In the one with
the diaphragm, the model ends by buckling of the flange and web of the beam past the diaphragm, at
its plastic moment. **It does not reach the 522 kN·m of the other direction**: the model is on the
safe side.

**Internal diaphragm.** The same university tested a W16X36 with a 1/2 in internal plate in an
HSS12X12X1/2: 431 kN·m one way and, the other way, brittle fracture of the internal weld at 288 kN·m.
That specimen also had 1/2 in cover plates on the beam flanges, which this detail does not have, so
**it is not a direct comparison**. Without them and with the minimum steels, the model reaches 303
kN·m at 0.018 rad: the flanges yield next to the face, and the tube and the diaphragm hardly do (0.6 % at most). The
model cannot foresee the fracture of the weld. The through plates and the WTs were not compared with
tests.

## Loads and report

The load cases and the ASCE 7 combinations (LRFD or ASD) work as in the other connections.
*Solve* calculates all the combinations. The results tree separates the strength checks from the
**limits of applicability and detailing**, which do not depend on the loads.

The report has the 3D views, the data, the loads, the limits, the governing combination with
each formula, the recommendations for what does not comply and the installation notes. It is also
exported to Word.

**Comparison with published examples.** The tests of the engine reproduce the examples of Design
Guide 24, 2nd ed., in LRFD and ASD:

| Example | Connection | Strength (LRFD) | Difference |
|---|---|---|---|
| 6.2 | External diaphragm, W18X35 and HSS10X10X1/2 | Strip in compression: 135 kip | under 1 % |
| 6.3 | Welded flanges, W16X57 and HSS10X10X1/2 | Plastification of the face: 90.8 kip-ft | under 1 % |
| 6.4 | Through plate, W18X71 and HSS20X12X1/2 | Flange bolts: 254 kip | under 1.2 % |
| 6.5 | WT8X28.5, W16X36 and HSS12X8X1/2 | Flange bolts: 97.2 kip | under 1 % |

Known differences with that guide: in Example 6.2 the demand uses M<sub>n</sub> without φ; in
Example 6.5 the crippling of the walls is printed with twice its value.
