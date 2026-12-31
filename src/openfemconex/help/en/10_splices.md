# Beam and column splices

A **splice** joins two pieces of one member so that they work as one: two
pieces of a beam along its span, or the column of one storey on the column
below. This version has the **bolted splices with splice plates** and the
**welded** ones (complete or partial joint penetration, fillet-welded plates)
and those **with end plates**, with the CalculiX finite element model of all of them and the moment-rotation
curve, and the seismic design of AISC 341-22, and the **butt plate between columns** of
different depth, with optional stiffeners.

The analytic checks are those of the OpenConex engine (module
`openconex.connections.splice`), which OpenFEMConex calls with the project data
(module `openfemconex.splice_project`). Standards: AISC 360-22 Chapter J and
§F13.1; AISC Manual 16th ed., Parts 7 (bolt groups), 8 (welds), 11 (moment
splices) and 14 (column splices). The sketches of this topic are the program's own drawings.

## Configurations

| Type | Flange | Web | Details |
|---|---|---|---|
| Bolted beam splice | Outer plate and, optionally, two inner plates (bolts in double shear) | Two plates, one on each side of the web | Gap between the beam ends |
| Bolted column splice | Outer plate on each flange | Optional, for the strong-axis shear | Fillers if the depths differ; finished ends or not |
| CJP welded beam splice | Complete-joint-penetration weld | Complete-joint-penetration weld | Beams butted, weld access holes |
| Beam splice with welded plates | A plate on each flange, fillet-welded to both pieces | Two bolted plates | Gap between the ends |
| Beam splice with end plates | An end plate welded to each piece, the two bolted to each other | Welded to the plate | Flush or extended (4E, 4ES, 8ES, multiple rows) |
| PJP or CJP welded column splice | Groove weld | Groove weld or bolted plates | Finished ends or not |
| Shop-welded, field-bolted column splice | Plate welded to the lower column and bolted to the upper one | Optional | Fillers on the upper column |
| Column splice with butt plate | Each column fillet-welded to a plate between them | Fillet to the plate; optional bolted plates | Columns of different depth; optional stiffeners on the shallower one |

Pick it in **Project › Add connection** from the isometric icons. Each splice
has its own data, loads, checks and report, like the other connections of the
project.

## How the force travels

![Forces in a beam splice](img/en/empalme_viga_fuerzas.png)

In a beam the moment becomes a couple of forces in the flanges,
T, C = M/d ∓ P·A<sub>f</sub>/A: the axial force P (positive in compression) is
shared by the flanges and the web in proportion to their areas. Each flange
passes its force to the splice plate through the bolts, and the plate carries
it to the other piece. The web takes the shear V and its share of the axial
force; the bolt group on one side is eccentric to the splice centreline
(distance e) and is solved by the instantaneous centre of rotation (Manual,
Part 7). The program does not share moment to the web.

![Forces in a column splice](img/en/empalme_columna_fuerzas.png)

In a column the compression passes directly from one piece to the other when the
ends are finished; the plates take only the net tension the moment produces in a
flange, T = M/d − P·A<sub>f</sub>/A (or M/d + |P|/2 with net tension in the
column). The weak-axis shear Vw is taken by the flange bolts; the strong-axis
shear by the web plates, if any.

### Finished ends

With the ends finished or cut square for bearing (§J1.4 and §M2.6), the bearing
of the flanges and web of one column on the other is checked (§J7,
R<sub>n</sub> = 1.8 F<sub>y</sub> A<sub>pb</sub>) over the area where they
overlap. If the flanges do not overlap (very different depths) the bearing
strength is zero: use a butt plate (configuration **Column splice with butt plate**)
or untick the option. Without
finished ends the plates also carry the compression and are checked as short
columns over the gap with K = 0.65.

### Fillers

If the upper column is shallower, the fillers make up half the difference at
each flange. With fillers over 1/4 in the shear strength of the bolts through
them is reduced by 1 − 0.4(t − 0.25) ≥ 0.85 (t in in.) and the filler is limited
to 3/4 in (§J5.2), unless it is extended beyond the plate and developed with
additional bolts (box *Fillers extended and developed*).

## Welded splices

![Welds of the splices](img/en/empalme_soldaduras.png)

The flange forces are those of the bolted splice. What changes is what carries
them:

- **CJP beam.** A complete-joint-penetration weld has the strength of the base
  metal (Table J2.5), so the thinner flange is checked in tension for the larger
  flange force and the web in shear over the length left between the access
  holes. The access holes need at least the length and height of §J1.6.
- **Beam with welded plates.** Each plate has two longitudinal fillet welds and,
  if wanted, a transverse one at its end, on each side of the splice. The weld
  group uses Eq. J2-6 (longitudinal and transverse together). The minimum and
  maximum sizes and the minimum length (§J2.2b) and the shear rupture of the base
  metal along the weld are checked too. The plate in tension uses U from Table
  D3.1, case 4 (1.0 with a transverse weld). In compression K = 0.65 over the gap
  plus the unwelded lengths. The web has bolted plates, as in the bolted splice.
- **PJP or CJP column.** The upper column is welded straight to the lower one.
  With finished ends (§J1.4) the compression goes by bearing, and the flange
  welds take the tension plus the weak-axis moment as a peak force,
  T + 3 Mw/b<sub>f</sub>. A PJP in tension normal to its axis uses φ = 0.80
  (Table J2.5) and its effective throat may not be less than that of Table J2.3.
  The web is welded or has bolted plates for the shear.
- **Shop-welded, field-bolted column.** The plates are welded in the shop to the
  lower column, which must be the deeper one, and bolted in the field to the
  upper one. The fillers go on the upper column. The bolted side is checked as
  the bolted splice and the welded side as the welded beam plates, with the
  flange force plus Mw/(2 b<sub>p</sub>) and the weak-axis shear.

In columns, the weak-axis shear and moment (Vw and Mw) are shared half and half
by the two flanges. The bolts use the elastic method (Manual Part 7, the force
of the most loaded bolt times the number of bolts) and the plates the peak
stress T + 6 (Mw/2)/b<sub>p</sub>.

## End-plate splice

Each piece of the beam carries an **end plate** welded in the shop, and the two plates
are bolted to each other in the field. AISC Design Guide 16 designs this splice like a
beam-to-column end plate: the plate of the other piece takes the place of the column
flange. So the program uses the same engine as the **Moment end plate** connection
(flush, extended 4E, 4ES, 8ES and multiple-row layouts):

- plate yielding by yield lines and bolt rupture with and without prying;
- shear of the extended part of the plate (yielding and rupture);
- bolts at the compression flange in shear, with bearing on both plates;
- welds of the web (and of the flanges, when they are fillets) to the plate;
- in 4ES, 1/3 and 8ES, the extension stiffener per Design Guide 39: thickness,
  slenderness (always in the splice, not only in seismic design), length with
  h/tan 30° and welds to the plate and to the flange that develop the stiffener. The
  CalculiX model already includes those stiffeners.

The axial force becomes an equivalent moment, as in Design Guide 16. There are no column
checks. The data are on the **End plates** page: layout, width and thickness of each
plate, gage, distances p<sub>f</sub> and p<sub>b</sub>, extension, bolts and welds; the
electrode is on **Welds**.

**CalculiX model.** Under moment and axial force, the contact plane between the two
plates is a plane of symmetry. The model is half of the joint: one piece of beam with
its plate bearing, without friction, on a rigid plane, and each bolt is a spring of half
its grip. It is the beam-to-column end-plate model with that plane in place of the
column.

**Moment-rotation curve.** As in the other beam splices, **Solve** adds the curve with
the same half model: the bolts pretensioned (Table J3.1, or the snug-tight share of the
data) and elastic, and a moment alone that grows in steps of 5 % up to 1.2 M<sub>p</sub>
of the beam. The rotation of the splice is twice that of the half model at the end of
the beam stub, L<sub>c</sub> from the plate (it includes the elastic bending of the beam
over 2 L<sub>c</sub>). The first bolt breaks when its tension, pretension plus the force
of its spring once the plate lifts, reaches F<sub>nt</sub>A<sub>b</sub>. The beam of the
model is elastic: M<sub>u</sub> above M<sub>p</sub> means that the joint is stronger
than the beam.

## Butt plate between columns

![Butt plate with stiffeners](img/en/empalme_placa_tope.png)

When the columns have very different depths, the flanges do not overlap and cannot bear
on each other. The **butt plate** goes between them: each column is fillet-welded to it
all around (flanges outside and inside, tips and both sides of the web), and the flange
of the shallower column bears on the plate at a distance e from the centre line of the
deeper flange, e = [(d<sub>l</sub> − t<sub>f,l</sub>) − (d<sub>s</sub> − t<sub>f,s</sub>)]/2.

What is checked (OpenConex engine, `WeldedColumnSplice` with `joint="butt_plate"`):

- **Plate flexure.** The flange force F = max(T, C) plus the weak-axis peak
  3 Mw/b<sub>f</sub>, spread over the flange width of the shallower column
  (q = F/b<sub>f</sub>), loads a plate strip cantilevered over e:
  q·e ≤ φ F<sub>y</sub> t<sub>p</sub>²/4 (§J4.5, φ = 0.90). This is a program
  interpretation: there is no published example of this plate.
- **Plate shear**: q ≤ φ 0.6 F<sub>y</sub> t<sub>p</sub> (§J4.2).
- **Fillets of each column** (§J2.4 with the directional strength): on each flange, the
  flange force (the tension; the compression too without finished ends) plus the
  weak-axis peak, normal to the fillet, and the weak-axis shear along it, over
  2b<sub>f</sub> − t<sub>w</sub>; on the web, the strong-axis shear and the web share of
  the tension, over 2(d − 2t<sub>f</sub>). Also the minimum size of Table J2.4.
- **Bearing** of the shallower flange on the plate with finished ends,
  1.8 F<sub>y</sub> A<sub>pb</sub> (§J7).
- **Plate size**: width at least the wider flange plus two fillets; length at least the
  depth of the deeper column plus two fillets, and what the stiffeners need. It goes in
  the layout block (it does not depend on the loads).

**Stiffeners (ribs).** Optional (box *Has stiffeners* on the **Stiffeners** page):
triangular plates on the outer face of each flange of the shallower column, in planes
parallel to the web, welded to the flange and to the plate; *n* per flange (at least 2:
the outer ones at the flange tips). Their height defaults to half the depth difference
(they reach the outer face of the deeper flange) and their length to
h<sub>st</sub>/tan 30° (Design Guide 39, Eq. 4-4). With them the plate works as a strip
supported on the deeper flange line and on the stiffeners: the program finds the
yield-line mechanism with the least load between two stiffeners at the clear spacing
s = (b<sub>f</sub> − n t<sub>s</sub>)/(n − 1) and never takes less than the plain
cantilever (program interpretation). Each stiffener is checked with the rules of Design
Guide 39 taking the column flange as the member: thickness (Eq. 3-36), slenderness
(Eq. 3-37), length (Eq. 4-4), shear of the flange along the stiffener, fillet to the
plate that develops its tensile yielding and fillet to the flange that develops its
shear yielding (§3.7.5; blank = CJP), and that it reaches the deeper flange.

**CalculiX model.** The plate is a mesh of hexahedra between the two ends; each column
is tied to it over its whole end section (fillet plus bearing), and the stiffeners are
staircase triangles on the same mesh, tied to the flange and to the plate. The FEM adds
**FEM: most loaded fillet of a column to the butt plate** (normal tension and shear of
each flange and of the web over its fillet length), the **plastic strain of the plate**
and **of the stiffeners**. With e of the order of t<sub>p</sub> the plate works more in
shear than in bending and the FEM usually gives less than the analytic cantilever; the
larger of the two governs.

## Limit states

| Element | Check | Reference |
|---|---|---|
| Flange bolts | Shear (with the filler factor), bearing and tearout | §J3.6, §J3.11, §J5.2 |
| Flange plates | Tensile yielding and rupture (A<sub>e</sub> ≤ 0.85 A<sub>g</sub>), block shear, compression | §J4.1, §J4.3, §J4.4 |
| Member flanges | Block shear; for beams, flexural rupture at the holes | §J4.3, §F13.1 |
| Web bolts | Eccentric group (instantaneous centre) | Manual, Part 7 |
| Web plates | Shear, block shear, flexure at the bolt line, tension, fit between the fillets | §J4.2, §J4.3, §J4.5 |
| Column ends | Bearing of flanges and web | §J7, §J1.4 |
| Fillers | Largest thickness when not developed | §J5.2 |
| Plate fillet welds | Longitudinal and transverse group, minimum and maximum sizes, length, base metal | §J2.2b, §J2.4, §J4.2 |
| CJP welds | Base metal of flanges and web; access holes | Table J2.5, §J1.6 |
| PJP welds | Weld metal and base metal, minimum throat | Tables J2.3 and J2.5 |

## CalculiX model

**Analysis › Solve** also solves with CalculiX the combinations ticked in
**Loads**, in every configuration. The model follows the load path of the analytic
design, with nothing but the splice in it:

- **The two members**, of hexahedra, from the splice to one and a half depths past
  the plates. Each member is its own mesh: they touch only through the plates and,
  in columns with **finished ends**, through the bearing of their ends (contact
  elements that take compression only, no friction). From a quarter of a depth past
  the plates the steel stays elastic: the model is about the splice, not about the
  member away from it.
- **The splice plates** on the flanges (outer and inner) and on the web. The fillers
  are not meshed: they reduce the bolt strength as in §J5.2.
- **The bolts**: each one is a small cube of a "bolt material" between the steel
  around the hole in the member and that around the holes in its plates, whose shear follows
  the load-deformation law of Manual Part 7,
  R = R<sub>d</sub>(1 − e<sup>−10Δ</sup>)<sup>0.55</sup>, with R<sub>d</sub> the
  available strength of one bolt (φR<sub>ult</sub> or R<sub>ult</sub>/Ω: shear of its
  planes with the filler factor, or bearing on the member or on the plates). A stiff
  spring along the bolt holds the plies together. The bolts bear from the start (no
  clearance), as in the analytic design.
- **The welds**: each pair of nodes the weld joins, one of each part, is tied by
  three very stiff springs (x, y, z). CJP welds tie the whole face of the two
  members at the splice line; PJP welds only the effective throat of the flanges and
  web, and the rest of the face bears by contact (no tension); the plate fillets tie
  the nodes of the plate edge to those of the flange along the fillet length, and
  the transverse fillet those of the plate end. The force of each weld line is the
  sum of its springs. CJP beams have the weld access holes in the web.
- **Supports and loads**: the far end of the lower (or left) member is fixed; that of
  the upper one is a rigid section that takes the forces applied at the centre of the
  splice, so V, M and P (and Vw, Mw in columns) are exactly the forces at the splice
  line.

From the results each combination adds the checks **FEM: most loaded flange bolt**
and **most loaded web bolt** (its shear against the available strength of one bolt;
past the rupture deformation, Δ<sub>max</sub> = 0.34 in, the demand grows with
Δ/Δ<sub>max</sub>), the **plastic strain** of the plates and of the members (5 %
limit) and, when it did not converge, the **load reached**. Welded splices add
**FEM: most loaded splice plate fillet** (the force of the most loaded line over its
length, with the directional strength of §J2.4) and **FEM: flange groove weld with
the largest tension** (against 0.6 F<sub>EXX</sub> on the throat for PJP, or the
F<sub>y</sub> of the flange for CJP, Table J2.5). The report compares the
force of the most loaded bolt with that of the group in the analytic design and gives
the rotation and the shortening of the splice, measured between two sections a
quarter of a depth past the plates. **Analysis › Results** shows the von Mises
stress, the plastic strain, the displacement and the mesh of each combination.

![CalculiX model of a bolted splice](img/en/empalme_modelo.png)

## Moment-rotation curve

For **beams**, **Solve** always adds one more model: the moment-rotation curve of
the splice; for **columns** ask for it with the box **Moment-rotation curve with
CalculiX** in **Members**. It is the same model with no other load, the loaded end
turned step by step (pure moment) and the bolts at their nominal strength
R<sub>ult</sub>: it describes the behaviour of the splice, not its design strength.
The rotation is measured between the two sections a quarter of a depth past the
plates (it includes the elastic bending of the members over that length) and the
total turn reaches 1.5 times the elastic rotation of the members at M<sub>p</sub>
plus 0.03 rad. The end-plate splice uses its half model (see its section).

The report gives the largest moment, the moment reached M<sub>u</sub> (when the
first bolt reaches Δ<sub>max</sub>, or the top of the curve), its ratio to the
plastic moment of the weaker member, M<sub>p</sub> = F<sub>y</sub>Z, and the initial
stiffness K<sub>i</sub> (secant to M<sub>p</sub>/3) relative to that of the uncut
member over the same length, K<sub>i</sub>·L/EI. The button **Analysis › M-θ curve**
shows it.

## Seismic design

On the **Seismic design** page choose whether the member belongs to the **seismic
force-resisting system** (AISC 341-22 §D2.5) or to a **special moment frame** (SMF,
§D2.5 and §E3). Then the splice is designed for more than the forces of the
analysis: **Solve** adds **capacity combinations** to those of the project, and they
go through every check like any other combination.

- **D2.5b** (columns): each flange splice resists at least
  0.5 R<sub>y</sub>F<sub>y</sub>A<sub>f</sub> of the smaller flange; the combination is
  the moment that gives that tension in the flange.
- **D2.5c** (columns, with the storey height H): shear M<sub>pc</sub>/H about each axis,
  with M<sub>pc</sub> = F<sub>y</sub>Z of the smaller column.
- **E3.6g** (bolted or shop-welded SMF columns): moment
  R<sub>y</sub>F<sub>y</sub>Z<sub>x</sub> of the smaller column and shear
  ΣM<sub>pc</sub>/H.
- **R<sub>y</sub>F<sub>y</sub>Z<sub>x</sub>** (SMF beams, optional): the splice is
  designed for the expected strength of the beam.

Forces that come from expected strengths are divided by α<sub>s</sub> (1.0 LRFD, 1.5
ASD). R<sub>y</sub> comes from Table A3.2 for the member steel, or is typed in. The
**AISC 341-22** block of the report also checks:

- the **location** of a column splice (§D2.5a): 4 ft (1.2 m) or more above the
  beam-to-column connection, or half of the clear height when this is under 8 ft;
- **PJP welds** in tension (§D2.5b): their available strength covers 200 % of the
  tension of the project combinations with the amplified seismic load (Ω0);
- welded **SMF** columns (§E3.6g): CJP welds, a throat equal to the flange thickness;
- **SMF** beam splices (§E3.5c): out of the **protected zone**, whose length from the
  column face depends on the prequalified connection (empty: 1.5 d).

The required strength of §D2.5b with the amplified seismic load comes from the
project combinations with Ω0: add them in **Loads**. The installation notes recall the
pretensioned bolts in standard holes (§D2.2) and the demand-critical welds. Confirm the
clauses with your copy of AISC 341-22.

## Bolt layout

Before the combinations, the block **Disposición de pernos** checks the minimum
(§J3.4, 2⅔ d) and maximum (§J3.6) spacing of the flange and web bolts, and their
minimum (§J3.5, Table J3.4) and maximum distances to the edges of the plates and
to the member end. A bolt outside these limits is a layout **error**: it shows
in red in the table, in the project tree and in the report, even if the
strengths pass.

![Dimensions of the flange plates](img/en/empalme_cotas.png)

## Loads and report

In **Loads** write the service load cases at the splice section (strong-axis V
and M, P positive in compression and, for columns, the weak-axis shear Vw and moment Mw); the
ASCE 7 combinations in LRFD or ASD are generated from their types and can be
edited or added. **Analysis › Solve** computes every combination and the bolt
layout and solves with CalculiX the ticked combinations and the moment-rotation
curve.
The report (HTML, PDF or Word) has the data, the 3D view, the force sketch, the
bolt layout, the loads, the CalculiX model of each solved combination (results,
figures and checks), the moment-rotation curve, the analytic checks with their calculation trace, the
summary, the recommendations, the installation requirements and the scope.

## Data

### Members

Beam: W, M, S or HP shape of the AISC catalogue and its steel; both pieces have
the same shape. Column: upper and lower shapes and their steel. The **gap**
between the ends is 1/2 in for beams when left empty, and 0 for columns. For
columns, **Moment-rotation curve with CalculiX** adds the curve when solving (beams
always have it).

### Flange plates

Steel of the plates, width and thickness of the outer plate and, for beams,
width and thickness of each inner plate (empty: none). Bolt rows on each side of
the splice (two bolts per row at the gage g), pitch s between rows, distance
lev,m from the member end to the first row and lev,p from the last row to the
plate end.

### Web plates

Height and thickness of each plate (one on each side of the web), bolts per line
and vertical pitch, lines on each side of the splice and their spacing,
distances from the member end to the first line and from the last line to the
plate end. The bolts are centred on the plate height. For columns they are
optional (box *Has web plates*).

### Welds

| Data | What for |
|---|---|
| Electrode | Weld metal strength, F<sub>EXX</sub> |
| Fillet size and length | Longitudinal welds along each edge of the plate, on one side of the splice |
| Transverse fillet | Closes the end of the plate: adds strength and makes U = 1.0 |
| Member end to the start of the weld | Unwelded length of the plate; it enters its buckling length |
| Groove weld | PJP with an effective throat or CJP (columns) |
| Effective throats | Of the flanges and the web, from Table J2.1; blank for the web if not welded |
| Access hole | Length and height in the CJP beam (§J1.6) |

Only the data of the chosen configuration are enabled.

### Butt plate and stiffeners

**Butt plate**: thickness, width (along the flanges), length (along the web), steel and
the all-around fillet of each column; the electrode is on the **Welds** page.
**Stiffeners**: number per flange, thickness, steel (blank: the plate one), height and
length (blank: up to the deeper flange and h/tan 30°) and fillets to the plate and to
the flange (blank: CJP).

### Bolts

Diameter, ASTM F3125 grade and whether the threads are included (N) or excluded
(X) from the shear plane, separately for the flanges and the web. Standard
holes.
