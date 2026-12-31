# Splice of round and rectangular HSS

The **HSS splice** joins two lengths of a beam or a column of round, rectangular or
square tube (HSS or PIPE). There are seven types in the Add connection dialog, in the
*Splices* family, one per configuration.

Everything is editable: the tube of each side (they may change size or thickness), the
steel, the bolts, the flanges, the welds and the plates. The analytic checks are those
of the OpenConex engine (module `openconex.connections.splice.hss`), which OpenFEMConex
calls with the project data (module `openfemconex.hss_splice_project`). Standards: AISC
360-22 Chapters D to K; AISC Manual 16th ed., Parts 7 and 9; AISC Design Guide 24, 2nd
ed. (flanges and through plate). Every configuration takes the axial force in tension
and in compression, both shears, the torsion and both moments. The sketches of this
topic are the program's own drawings.

## Configurations

![Configurations of the HSS splice](img/en/hss_configuraciones.png)

| Configuration | Description |
|---|---|
| R-1 Round flange | Round tubes with a circular flange welded to each and bolts on a circle. The flange is checked with the yield line of Design Guide 24 (with F<sub>u</sub>) and the bolts with their prying factor. |
| C-1 Flange on two sides | Rectangular or square tubes with rectangular flanges and bolts on two opposite faces (the B faces or the H faces). Prying with b' measured from the inner face of the tube and F<sub>y</sub>. |
| C-2 Flange on four sides | Bolts on the four faces. Prying of Manual Part 9 with F<sub>u</sub> and the tributary length per bolt of the guide. |
| W-1 Direct groove weld | Tubes butt-welded with CJP (develops the tube) or PJP (the throat takes the wall force). If the thickness changes by more than 1/8 in., the thicker tube is tapered. |
| P-1 Butt plate | One plate between the tubes, each fillet-welded to it; typical in columns with a change of section. If the walls do not line up, the plate works as a cantilever between them. |
| K-1 Through plate | One plate (or two in a cross) slotted into both tubes and welded to their walls; the plate crosses the gap between the ends. The tube is checked in rupture with the shear lag of Table D3.1. |
| S-1 Side plates | Rectangular or square tubes with one side plate on each face of a pair (±z, ±y) or of all four, bolted to both tubes with through bolts (across the tube) or blind bolts (manufacturer's data). A change of section takes fillers. |

## How the force travels

![Forces in the HSS splice](img/en/hss_fuerzas.png)

Axes of the joint: x along the member, y along the width (B) and z along the depth (H).
The loads are N (tension positive), V<sub>y</sub>, V<sub>z</sub>, the torsion T,
M<sub>y</sub> (tension on the +z side) and M<sub>z</sub> (tension on the +y side).

- **Flanges (R-1, C-1, C-2).** The tension of each bolt comes from a plane of strains
  with the bolts in tension and the flanges in contact only where they are pressed
  together (the elastic method of Manual Part 7 in two axes). Compression goes by
  contact. The prying of the guide is applied to the most loaded bolt; the guide
  develops it for axial tension, so with moment the result is beyond its validated range
  and the program says so in the trace. Shear and torsion go to the bolts in shear
  (polar elastic method).
- **Tube-to-plate welds.** A weld line around the tube with the elastic stress
  N/L + M c/I plus V/L and T r/J. With finished ends compression goes by bearing and the
  weld takes only the tension.
- **Direct groove weld (W-1).** CJP develops the base metal: the tube checks govern. PJP
  takes the wall force per unit length on the effective throat.
- **Butt plate (P-1).** If the tube walls do not line up, the plate carries the wall
  force of the smaller tube as a cantilever over the offset (flexure and shear).
- **Through plate (K-1).** The plate takes N, the moments (plus V g/2 at the end of the
  gap), V and T; its welds take them as a group of weld lines.
- **Side plates (S-1).** N, M<sub>y</sub> and M<sub>z</sub> are shared elastically
  by the side plates, taken as a section of their own: each one gets an axial force and
  an in-plane moment. V<sub>y</sub> goes to the side plates on ±z, V<sub>z</sub> to
  those on ±y and the torsion as a shear flow (Bredt) or, with one pair only, as a
  couple. Without the pair it needs, the shear in that direction has no load path and
  the check fails. Each bolt group (one side plate on one tube) takes its force by the
  elastic method, with the shear applied at the joint.
- **Tube section.** Both tubes are checked at the joint with cross-section strengths
  (§H1.1 and §H3.2, with local buckling; no member buckling).

## Limit states

| Element | Checks |
|---|---|
| Tubes | Interaction of N, M, V and T on the section of each tube (§H1.1, §H3.2); rupture at the slotted section (K-1, Table D3.1) |
| Bolts | Shear and torsion (§J3.7), tension with prying (Guide 24, Manual Part 9), bearing and tearout in the flanges (§J3.11), slip if slip-critical (§J3.9) |
| Flanges | Yield line of the round flange; prying and α' limit of the rectangular ones; tributary length per bolt |
| Welds | Tube-to-plate fillet (§J2.4), capacity to develop the wall, PJP (§J2.4), welds of the through plate and the base metal next to them |
| Plates | Butt plate in flexure and shear; through plate in the gap (§H1, §J4) |
| Side plates (S-1) | Bolts (one shear plane per face, bearing and tearout in the side plate and in the wall, §J3.7 and §J3.11; fillers §J5.2); side plate in tension (§J4.1), compression across the gap (§J4.4), shear (§J4.2) and block shear (§J4.3); block shear of the wall; tube rupture at the holes (§D3, U = 1 with four faces or Table D3.1 case 2 with one pair); shear load path |
| Stiffeners | Flange between stiffeners by yield lines; stiffener thickness, slenderness and length; shear in the tube wall; welds to the plate and to the tube; wrench clearance (Design Guide 39) |
| Layout | Minimum and maximum bolt spacing (§J3.4, §J3.6), edge distance (Table J3.4), wrench clearance next to the weld, bolts within the tube corners, minimum weld sizes (Tables J2.3 and J2.4), minimum fillet length, wall alignment and thickness transition, plate sizes; in S-1, bolts on the flat of the face (B − 3t), fillers up to 3/4 in, side plates that do not clash at the corners and through bolts of ±z and ±y at different levels |

The layout is a block of its own that does not depend on the loads; a value outside the
minimums is flagged as an error in the table and in the report.

## Data

### Tubes

Configuration, member (column or beam, for the texts only), tube A (the lower one of a
column or the left one of a beam) and tube B (empty: the same as A). Both must be round
or both rectangular; R-1 is only for round tubes and C-1 and C-2 only for rectangular
ones. An empty steel is the ASTM A500 Gr. C that matches the shape. *Finished ends*:
compression goes by bearing; without them, through the welds.

### Bolts

Diameter, grade, threads (included in or excluded from the shear plane) and hole type.
With slip-critical bolts, that check is added for the shear and the torsion, with the
surface class. Flanges only.

### Flanges

Distance b from the outer face of tube A to the bolt line, width and depth of the
flange (for R-1, its diameter), thickness of each flange (B empty: the same as A). For
R-1, the number of bolts on the circle. For C-1, the faces with bolts (the B faces or the
H faces); for C-1 and C-2, the bolts per line and the pitch along the width and the
depth. The lines lie at H/2 + b and B/2 + b from the axis of tube A.

### Welds

Electrode and fillet of each tube to its plate (all around the tube; B empty: the same
as A). For W-1, the type of direct weld (CJP or PJP), the effective throat of the PJP
and whether the thicker tube is tapered. The electrode also applies to the PJP and to
the through plate.

### Butt plate

Thickness, width and depth (for round tubes, the diameter) of the plate between the two
tubes. It must leave room for both tubes and their fillets.

### Through plate

Thickness and width of the plate (wider than the tube, to weld outside), width of the
second plate if it is a cross (empty: only one), fillet and length of each of the four
weld lines per plate and tube, gap between the tube ends and slot clearance.

### Side plates

![Side plates](img/en/hss_cubreplacas.png)

Configuration S-1, for rectangular or square tubes only. *Faces with side plates*: all
four, only those of width B (±z) or only those of depth H (±y). *Gap* between the tube
ends (0 with finished ends: compression goes by bearing and does not reduce the tension
of the side plates). For each pair: thickness and width of the side plate (across the
face), bolt rows on each tube and their pitch, lines across the face and their gage,
distance from the tube end to the first row and from the last row to the side plate
end. The bolt diameter, grade and threads are on the *Bolts* page.

*Bolt type*:

- **Through bolts**: each bolt crosses the tube and joins the side plates of two
  opposite faces; each face has its own shear plane. They are snug-tight (pretension
  would crush the walls). With four faces, the rows of ±z and of ±y must be at
  different levels (for example, another distance to the tube end) so that the bolts
  do not cross inside the tube; the program checks it.
- **Blind bolts** (Hollo-Bolt, Huck BOM, Ajax ONESIDE or others): installed from
  outside. Write the manufacturer's data: nominal shear strength per bolt in one plane,
  φ and Ω, hole diameter and, if given, the minimum spacing and edge distance. AISC 360
  does not cover these bolts: their strength is the manufacturer's and the report says
  so. Bearing and tearout in the side plate and in the wall follow §J3.11 with the bolt
  diameter.

If the tubes have different outside sizes, the side plate sits on the larger one and a
filler of half the difference goes on the smaller one: the bolts on that side are
reduced per §J5.2 and an undeveloped filler thicker than 3/4 in is flagged as an error.

### Stiffeners

Optional ribs (check box *Has stiffeners*) in R-1, C-1, C-2 and P-1, welded to the tube
and to the plate in the plane of the tube axis. On flanges they go on both tubes:
*between consecutive bolts* (one every n gaps) and, in C-1 and C-2, *in line with the
walls* of the tube, at the ends of each bolted face. On the butt plate they go on the
smaller tube, over the wall offset: the number per face (in all for a round tube),
equally spaced.

![Stiffeners of the HSS splice](img/en/hss_atiezadores.png)

- **Thickness t<sub>s</sub> and steel** (empty: that of the plates). Design Guide 39
  asks t<sub>s</sub> ≥ t F<sub>y</sub>/F<sub>ys</sub>, with t the design wall thickness
  of the tube (Eq. 3-36).
- **Height h<sub>st</sub>** from the tube face (empty: up to the plate edge) and
  **length L<sub>st</sub>** along the tube (empty: h<sub>st</sub>/tan 30°, Eq. 4-4, with
  1 in clips at the corner). The slenderness h<sub>st</sub>/t<sub>s</sub> ≤
  0.56 √(E/F<sub>ys</sub>) (Eq. 3-37) is required by the guide only in seismic design;
  the program always requires it in splices.
- **Fillets to the plate and to the tube** (each side; empty: CJP). The one to the plate
  develops the tensile yield of the stiffener and the one to the tube its shear yield
  (§3.7.5).

**How the stiffened flange is computed.** Neither Design Guide 24 nor CIDECT has a
method for stiffened HSS flanges. The program uses the prying of Manual Part 9 with the
yield-line parameter Y of the panel of each bolt (between two stiffeners, between a
stiffener and the edge, or unstiffened) instead of p/b': t<sub>c</sub> =
√(4 T<sub>c</sub>/(φ F<sub>u</sub> Y)) and the available tension is Q T<sub>c</sub> with
Q = min(1, (t/t<sub>c</sub>)²). The smallest Y of the tee strip, the panel supported by
both stiffeners, by one, and the fan around the bolt governs. It is an interpretation of
the program; it replaces the flange checks of the guide, and the bolt tension of the
CalculiX model confirms it (the larger of the two governs). On the butt plate, the strip
between stiffeners is supported by both and never resists less than the cantilever
without them. The shear that the stiffener puts into the tube wall is also checked.

## Loads and report

Service load cases with N, V<sub>y</sub>, V<sub>z</sub>, T, M<sub>y</sub> and
M<sub>z</sub> at the joint; the ASCE 7 combinations in LRFD or ASD are generated from
their types and can be edited. **Analysis › Solve** computes every combination and the
layout and then solves with CalculiX the combinations ticked in *Loads* (flanges R-1,
C-1, C-2, butt plate P-1 and side plates S-1 only). **Analysis › Results** picks the combination and the
result (von Mises, plastic strain, displacement or the model). The report has the data
sheet, the data, the 3D view, the sketches, the finite element model, the layout, the
loads and, for each combination, first the CalculiX model (results, figures and checks
with its demands) and then the analytic checks with their trace; at the end, the common
closing: summary, recommendations, installation requirements and scope; with seismic
design, its block, and with the moment-rotation curve, its table and its plot.

## CalculiX model

The model reproduces the joint with a length of tube on each side:

- **Tubes and plates**: C3D8I hexahedra on a single mesh, so that the face of the tube
  and that of its plate share nodes; one element through the wall and the plate. Round
  tubes use a polar mesh. Up to a quarter of the tube from the joint the steel is
  plastic; farther, elastic, with a total length of one tube width on each side.
- **Welds**: stiff springs between the nodes of the tube end and those of the plate,
  grouped in stations along the perimeter. For the check, the force per unit length of
  the stations of each face is replaced by its best-fit line (the linear distribution of
  the elastic method): the local peak at the stiff corners of the tube, which a fillet
  redistributes, is left out. The report also gives that peak.
- **Bolts**: springs between the steel of the two flanges under the head and the nut, around
  their holes, axial
  E A<sub>b</sub>/grip and in shear with the Part 7 stiffness. Snug tight, without
  pretension, as in the design guides.
- **Contact**: between the two flanges (node to surface, linear law); the flanges
  separate where tension opens them and bear where there is compression. The butt plate
  is a single plate between the two tubes.
- **Supports and loads**: the end of tube A fixed; that of tube B is a rigid section
  with N, V, T and the moments that give M<sub>y</sub> and M<sub>z</sub> at the joint.

The demands of the model check the shear of the most loaded bolt, the weld of each tube
to its plate (directional strength of §J2.4), the plastic strain of the tubes and the
plates (5 % limit), that the model reaches the whole load, and the **FEM tension of the
most loaded bolt** with its shear (F'<sub>nt</sub> of §J3.7). That tension includes the
elastic prying of the model at the factored load, larger than that of the methods of
Design Guide 24 (Thornton and Igarashi, calibrated with tests to failure), and is checked
on top of them: it is conservative and usually governs, so it asks for thicker flanges
than the guide. For instance, in Example 7.4 with a 1 in flange (thicker than
t<sub>c</sub>, no prying in the guide) the model gives about 128 kN per bolt against
91 kN without prying; the templates use thicker flanges than the examples for that
reason.

**Stiffeners in the model.** Each rib is a plate of hexahedra (one through its
thickness) on the same mesh, with the h<sub>st</sub> × L<sub>st</sub> triangle in steps
of the mesh size (on round tubes, a radial wedge of thickness t<sub>s</sub> at
mid-height). It is tied to the tube face and to the plate with stiff springs, like the
welds, and its steel is plastic. Also checked are its plastic strain (5 %) and, with
fillets, the weld to the plate of the most loaded stiffener: its force per unit length,
averaged over h<sub>st</sub>, on two fillets (§J2.4). With stiffeners the prying of the
model drops a lot: in Example 7.3 (P<sub>u</sub> = 150 kips) with six ribs a 3/4 in
flange is enough for the FEM bolt tension, against 1 1/2 in without them.

**Side plates (S-1) in the model.** The two tubes face each other at the gap of the data
and each side plate is a plate of hexahedra (one through its thickness) bearing on its
face; the filler, where one tube is smaller, is joined to its plate. Each bolt, at each
face, joins the steel around the hole of the plate to that around the hole of the wall with a spring along
the bolt, E A<sub>b</sub>/grip, and two in shear with the Part 7 law (its strength: one
shear plane, or the manufacturer's for blind bolts, or bearing on the plate or the
wall); a through bolt is two such connectors, one per face, as in the analytic design.
The plates bear on the walls by contact; with finished ends and no gap, so do the tube
ends. Checked are the shear of the most loaded bolt against one shear plane (or the
manufacturer's strength), its tension with the shear (§J3.7; not for blind bolts, with
no manufacturer's value), and the plastic strain of tubes and plates. In the template,
under pure tension each connector takes N/24 as in the analytic design (21.1 kN against
20.8 kN for 500 kN); under M<sub>y</sub> the model loads the ±y plates more than the
elastic share and the ±z plates less.

## Moment-rotation curve

One more CalculiX model, on the same mesh, in which the end of tube B turns about y (the
sense of a positive M<sub>y</sub>) with no other force and no factors, up to one and a
half times the elastic rotation of the tubes at M<sub>p</sub> plus 0.03 rad. Beams always
have it; for a column it is ticked in *Identification*. Only for the configurations with
a CalculiX model (R-1, C-1, C-2, P-1 and S-1). The curve gives:

- **M<sub>u</sub>**: the moment at the rupture of the first bolt (when its tension reaches
  F<sub>nt</sub> A<sub>b</sub>; the rupture is marked, not modelled) or the largest of
  the curve, against **M<sub>p</sub> = F<sub>y</sub> Z** of the weaker tube. In S-1
  the bolts work in shear: the rupture is marked when the shear of the most loaded
  bolt reaches F<sub>nv</sub> A<sub>b</sub> (or the manufacturer's nominal strength
  for blind bolts).
- **K<sub>i</sub>**: the initial stiffness, secant to M<sub>p</sub>/3, and
  K<sub>i</sub>·L/EI (L, the length of the model; 1 is the uncut tube). The rotation
  includes the elastic bending of the two tube lengths of the model. It serves as the
  rotational spring of the splice in the model of the structure.

**Analysis › M-θ curve** shows it; the report puts it after the combinations.

## Seismic design

Columns only (*Seismic design*): column of the seismic force-resisting system (§D2.5 of
AISC 341-22) or of a special moment frame (SMF, also §E3.6g). R<sub>y</sub> comes from
Table A3.2 for the tube steel (A500 Gr. C: 1.3) when left at 0.

- **Location (§D2.5a)**: the splice 4 ft (1.2 m) or more above the beam-to-column
  connection; with a clear height under 8 ft, at half of it. With CJP (W-1) it may be
  closer, but not less than the column depth.
- **Required strength (§D2.5b)**: the combinations of the project with the amplified
  seismic load (Ω<sub>0</sub>); add them in *Loads*. In welded splices with net tension
  under them: a PJP with 200 % of the demand, and each flange with
  0.5 R<sub>y</sub> F<sub>y</sub> b<sub>f</sub> t<sub>f</sub> of the smaller column.
  **Interpretation of the program, not text of the standard**: AISC 341 writes this for
  W columns and does not mention tubes; the program adapts the criterion taking each wall
  of the tube as a flange, that is, capacity combination *D2.5b* with a tension
  0.5 R<sub>y</sub> F<sub>y</sub> A of the smaller tube. Without seismic combinations in
  the project the net tension is not known and the combination is added.
- **Required shear (§D2.5c)**: capacity combination *D2.5c* with M<sub>pc</sub>/H about
  each axis (M<sub>pc</sub> = F<sub>y</sub> Z of the smaller tube about that axis, H the
  storey height).
- **SMF (§E3.6g)**: welded splices with CJP (g.1), or with PJP (g.2) when
  F<sub>y</sub> ≤ 60 ksi, the thicker wall is at least 5 % thicker and the throat is at
  least 85 % of the thinner wall; the fillets of the butt plate or of the through plate
  do not count. Bolted ones (flanges, g.5), with combination *E3.6g*:
  R<sub>y</sub> F<sub>y</sub> Z<sub>x</sub> of the smaller tube and
  ΣM<sub>pc</sub>/H<sub>c</sub> with H<sub>c</sub> the clear height.

The strengths that come from expected strengths are divided by α<sub>s</sub> (1.0 LRFD,
1.5 ASD). The capacity combinations are checked with the analytic design, without a
CalculiX model. The bolts of the seismic force-resisting system are pretensioned in
standard holes, with class A faying surfaces or better (§D2.2). That is why side plates
(S-1) do not serve in the seismic force-resisting system: the through bolts of a tube are
snug-tight and blind bolts are not bolts of §J3; the program flags it as an error.

## Validation

The examples of AISC Design Guide 24 (2nd ed.) are reproduced within 1 %: round flange
of Example 7.3 (required thickness, number of bolts and fillet), four-sided flange of
Example 7.4 (tributary length, t<sub>c</sub>, α' and fillet) and through plate of
Example 7.2 (tube yielding and rupture with U, plate and welds). The tests are in
OpenConex (`tests/splice/test_hss.py`). The templates of configurations R-1, C-2 and K-1
start from those examples.

The stiffener rules reproduce Example 5.3-2 of Design Guide 39 (thickness,
slenderness, length and welds, LRFD and ASD). The stiffened flange has no published
example: the tests check that it never resists less than without stiffeners and compare
it with the CalculiX model.

Side plates (S-1) have no published example of the whole splice: the checks apply the
equations of §J3, §J4, §J5.2 and §D3, verified by hand calculation (bolt shear from
Manual Table 7-1, bearing, tearout, fillers) and by the equilibrium of the share of N,
M, V and T (`tests/splice/test_hss_side_plates.py` in OpenConex). The CalculiX model reproduces the share under pure
tension (N/24 per connector in the template, within 5 %).
