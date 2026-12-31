# Welded moment

The **welded and flange-plated moment connections** join a W beam to a W column without
an end plate. The Add connection dialog has five types in the *Moment* family, next to
the end plate:

- **Welded flanges (CJP)**: beam flanges welded to the column with complete joint
  penetration and a single plate bolted to the web (AISC Design Example II.B-3).
- **WUF-W**: the same connection, prequalified for special and intermediate moment
  frames (AISC 358-22, chapter 8).
- **RBS**: welded flanges with a reduced beam section (AISC 358-22, chapter 5).
- **Welded flange plates**: plates fillet-welded to the column and to the beam flanges
  (Example II.B-2).
- **Bolted flange plates (BFP)**: plates welded to the column and bolted to the beam
  flanges (Example II.B-1), prequalified as BFP (AISC 358-22, chapter 7).

They share the window, loads, column side, stiffening and report of the end plate
(topic *Moment end plate*); this topic explains what changes. The analytic checks are
those of the OpenConex engine (modules `openconex.connections.moment.fr_moment` and
`seismic`), which OpenFEMConex calls with the project data (module
`openfemconex.welded_moment`). Standards: AISC 360-22 (§J1.6, Chapters J and K of the
16th ed. Manual, Parts 9 and 12), AISC 341-22 and 358-22, AISC Design Guide 13 for the
beam framing to the column web. The sketches of this topic are the program's own.

With the beam on the column flange, every type (CJP flanges, WUF-W, RBS and welded or
bolted flange plates) also has a CalculiX model and moment-rotation curve (see "CalculiX
model"); the seismic connections also get the AISC 341 drift test. With the beam on the
column web, CJP flanges with connection plates and welded or bolted flange plates also
have a model and curve when they are not seismic.

## Welded moment configurations

![Welded moment configurations](img/en/ms_configuraciones.png)

| Configuration | How it is built | Flange force |
|---|---|---|
| Welded flanges (CJP) | CJP of the flanges to the column, single plate bolted to the web. | Through the CJP: matches the flange base metal. |
| WUF-W | Same, with the web plate welded to the beam and the AWS D1.8 access hole. | Same, with the probable moment at the face (358). |
| RBS | CJP flanges; the beam flange is cut at a distance a from the face. | The hinge forms in the cut, at a + b/2 from the face. |
| Welded flange plates | Top plate narrower than the flange (fillets along its edges), bottom plate wider (fillets along the flange). | Plate yielding and compression, fillets to the beam and to the column. |
| Bolted flange plates (BFP) | Plates welded to the column with CJP (required in the seismic BFP) or fillets and bolted to the flange with two bolt lines. | Flange bolts, plate and flange rupture, block shear. |

**Column face.** By default the beam frames to the column flange (strong axis). With
*Web (weak axis)* it frames to the web: the beam flanges are welded to connection plates
that run between the column flanges and stick out past their tips (Design Guide 13,
Appendix D). Those plates take the flange force and are checked in tension and for their
welds to the web and to the flanges; there is no panel zone and no continuity plates.
The *plate extension* is how far they stick out past the column flange tips (3/4 in
minimum).

## How the forces travel in the welded connection

![Flange and web forces](img/en/ms_fuerzas.png)

- **Flange force.** P<sub>f</sub> = M / d<sub>m</sub> + |P| / 2, with d<sub>m</sub> the
  distance between the centers of the flanges (CJP) or of the flange plates and P the
  beam axial force of the combination. Each flange or plate takes P<sub>f</sub> in
  tension or compression.
- **Shear.** The web plate takes all the shear V: bolts (shear, bearing and tearout),
  plate (shear yielding and rupture, block shear), weld to the column and support
  rupture.
- **Column.** P<sub>f</sub> loads the column flange and web: flange local bending, web
  local yielding, crippling and buckling (§J10.1 to §J10.5). If they fall short,
  continuity plates (Design Guide 13). Only the moment part, without the axial force,
  enters the panel zone (§J10.6).

## Web plate

Single plate fillet-welded to the column on both sides and bolted to the beam web in one
vertical line. Enter the thickness, length (height), steel, number of bolts, spacing,
edge distances and fillet to the column. The program also checks the minimum fillet of
Table J2.4 and the minimum bolt spacing and edge distance (§J3.4, §J3.5), as errors.

In WUF-W the web plate is also welded to the beam: it must be at least as thick as the
beam web, and its weld to the column is checked with the web strength.

## Flange plates

Only for welded or bolted flange plates. Each plate (top and bottom) has a width,
thickness, fillet to the column and, if welded, fillet to the beam and length of each
longitudinal fillet; the top plate may also have a weld across its end. The *unbraced
length in compression* runs from the column face to the first bolt or to the start of
the weld (compression with K = 0.65, §J4.4). Empty on the bottom plate = same as the
top one.

On plates bolted to the beam with the column flange as support, an empty *fillet to the
column* is a complete-joint-penetration (CJP) weld: it develops the plate and is not
checked for strength. With a size, it is a fillet on each side, checked with
k<sub>ds</sub> = 1.5. The seismic BFP needs the CJP weld. Welded flange plates and
connections to the column web always need the fillet.

Bolted plates ask for the flange bolts: diameter, grade, threads, bolts per line (two
lines), spacing, gage and end distances on the plate and on the beam. The checks are
bolt shear, bearing on plate and flange, tension rupture of plate and flange, flexural
rupture of the beam at the holes (§F13.1) and block shear. On welded plates the fillet
along an edge is at most t − 1/16 in and each longitudinal fillet is at least as long
as the width between them (§J2.2b); the minimum fillet is that of Table J2.4.

## Access hole

The beam web access hole lets the backing and the flange CJP through. Enter the length
from the toe of the weld preparation, the height and the minimum radius of the arcs.
The program checks the minimums of §J1.6: length at least 1.5 t<sub>w</sub> and
1 1/2 in, height at least t<sub>w</sub> and 3/4 in (it need not exceed 2 in) and radius
at least 3/8 in. WUF-W also needs the special AWS D1.8 geometry, which the program does
not check: verify it on the drawings.

![Reduced beam section and access hole](img/en/ms_rbs_agujero.png)

## Seismic design of the welded connections

With seismic design on, *Prequalified connection* picks WUF-W or RBS (welded flanges)
or BFP (bolted plates). Welded flange plates are not prequalified. The program does the
capacity design of AISC 358-22: probable moment at the hinge, shear with the gravity
load, moment at the column face, member limits, slenderness, column-beam ratio, panel
zone and continuity plates.

- **RBS.** a is the distance from the column face to the start of the cut (0.5 to 0.75
  b<sub>f</sub>), b its length (0.65 to 0.85 d) and c its depth (0.1 to 0.25
  b<sub>f</sub>). The hinge sits at the center of the cut and the moment at the face is
  compared with the expected plastic moment of the beam.
- **WUF-W.** Web plate at least as thick as the beam web and its weld to the column
  with the web strength.
- **BFP.** The flange plates are welded to the column with complete joint penetration,
  demand critical (§7.4.2): with a fillet the connection fails, even if the fillet is
  strong enough, because it is outside the prequalification. Leave the *fillet to the
  column* empty. The web plate may have fillets on both sides (§7.4.3). S<sub>1</sub> runs from the column face to the first bolt; the hinge sits at
  the last bolt and S<sub>1</sub> is also the unbraced length of the plate in
  compression. Without a concrete structural slab the column may not exceed W14
  (§7.3.2). The checks are the maximum bolt diameter, the plates in tension and
  compression, flange rupture and block shear with the probable moment.

This block does not depend on the combinations (it is LRFD) and appears in the report as
"AISC 358".

## CalculiX model

With the beam on the column flange, Solve also runs a solid model in CalculiX for each
ticked combination:

- **Column.** A segment extending max(d<sub>c</sub>, d) above and below the beam, fixed
  at both ends, with flanges, web, continuity plates and the doubler plate if any.
- **Beam.** Plastic solids near the column and elastic ones farther away; the access
  holes are cut from the web and, in the RBS, the circular cut from the flanges. V, M and
  P act at the free end (the moment at the face is the combination moment).
- **CJP welds.** The flanges (and in the WUF-W also the web) share nodes with the column
  face: the complete-joint-penetration weld is modelled as material continuity.
- **Web plate.** Its own mesh welded to the column with fillets (stiff springs); in II.B-3
  and RBS it is bolted to the beam web with bolts following the Part 7 stiffness; in the
  WUF-W it is welded to the web.
- **Flange plates.** The beam stops 1/2 in. from the face, without access holes, and each
  plate is its own mesh on the outer face of its flange, fillet-welded to the column
  (stiff springs) or, with CJP, sharing the nodes of the face. Welded plates (II.B-2) are tied to the flange by springs along the
  longitudinal fillets and the transverse one, if any; bolted plates (BFP) by bolts
  following the Part 7 stiffness in the plane of the flange and a stiff clamp along
  their axis. The beam and the plates have the holes of their bolts.

Model checks: shear of the most loaded bolt (web and flange plates) against its strength,
force per unit length of the fillets of the web plate and of the flange plates, and
plastic strain of the beam, the plates, column flange and web, continuity plates and
doubler against the limit set in Analysis. For the flange plates the force of each weld
is the model resultant spread over its whole length: fillets yield and redistribute, as
AISC design assumes, and the elastic peaks next to the column web or at the ends of a
longitudinal fillet are not taken as the demand (the program's interpretation). If the model does not converge the connection fails. As in every connection,
each check is governed by the larger of FEM and analytic.

The moment-rotation curve is always computed at the end, without pretension: rotation is
measured with the panel zone (relative to the column section on the beam axis) and for
the connection only (relative to the face), and the initial stiffness K<sub>s</sub>·L/EI
classifies the connection as FR, PR or simple. With flange plates the connection alone
may come out stiffer than the beam it replaces (the plate adds inertia): that comparison
shows as ∞.

## Beam on the column web in CalculiX

With CJP flanges to the column web (Design Guide 13, Appendix D) the column is modelled
with its web facing the beam. Each connection plate fills the space between the column
flanges, is fillet-welded to their inner faces up to the tips (not to the web, as the
design assumes) and sticks out by the plate extension; the beam flanges are CJP-welded to
the plate ends (shared nodes) and the web plate is welded to the column web. The plate
welds take the flange force mostly as shear along the column flanges; as for flange
plates, the force is the model resultant spread over the whole length of the fillets.

With flange plates (welded or bolted) to the web, each plate lies on the outer face of its
beam flange, fills the space between the column flanges up to their tips (as the design
assumes; past them, its own width) and is welded to their inner faces; the beam stops
1/2 in. from the web and is tied to the plates by fillets or bolts, as on the strong axis.
Since the plates are not tied to the web, the rotation of the connection alone is
measured relative to the tips of the column flanges at the beam flanges, and the rotation
with the column relative to its section (the weak axis has no panel zone).

## AISC 341 drift test

For the seismic connections (WUF-W, RBS and BFP on the column flange) Solve runs one more
model: the beam as a cantilever from the column face to the inflection point (half the
span), its tip pushed down monotonically with geometric nonlinearity up to 1.1 times the
required drift: 0.04 rad for SMF (§E3.6b) and 0.02 rad for IMF (§E2.6b). The drift is the
tip deflection over the cantilever; the beam past the model is a rigid lever and its
elastic deflection is added by hand. AISC 341 asks for a moment at the face of at least
0.80 M<sub>p</sub> of the beam at that drift (M<sub>p</sub> = F<sub>y</sub>Z<sub>x</sub>
with the nominal F<sub>y</sub>). The check "FEM: moment at the face at the AISC 341 drift"
goes with the AISC 358 block and counts in the result; if the model does not reach the
drift, the ratio is the required drift over the one reached. The test is monotonic,
without cycles or fracture: it shows the strength loss from local buckling but does not
replace the tests behind the prequalification.

