# Column supported on a beam

The **column on a beam** supports a W or HSS column (rectangular, square or round) on the
top flange of a W beam, with a base plate bolted to the flange or welded directly. There
are five types in the Add connection dialog, in the *Column on beam* family, one per
configuration; the fifth (B-1) supports the column on a rectangular HSS beam (section *HSS
beam*).

Everything is editable: the column and its orientation, the beam and its bracing, the
plate, the bolts, the weld and the stiffeners. The analytic checks are those of the
OpenConex engine (module `openconex.connections.column_on_beam.support`), which
OpenFEMConex calls with the project data (module `openfemconex.column_on_beam_project`).
Standards: AISC 360-22 §J10 and Chapter J; AISC Manual 16th ed., Parts 7 and 9; AISC
Design Guides 9 (torsion) and 13 (stiffeners). The sketches of this topic are the
program's own drawings. The connection also has a CalculiX model and an
optional moment-rotation curve. The column may be inclined (section *Inclined column*).

## Configurations

![Configurations of the column on a beam](img/en/cv_configuraciones.png)

| Configuration | Description |
|---|---|
| A-1 Bolted plate | The column is welded to a base plate bolted to the beam top flange. The bolt rows run along the beam, outside the column; at least two bolts per row, one on each side of the web. |
| A-2 With stiffeners | A-1 with bearing stiffeners on both sides of the web under the column (one pair under the axis or two pairs under the column faces). The stiffeners take the full compression. |
| A-3 Welded to flange | The column is welded directly to the flange, with no plate or bolts; it must fit on the flange. Optional stiffeners. |
| B-1 On an HSS beam | The column is welded to the top face of a rectangular or square HSS beam, directly or through a bearing plate welded to the tube. No bolts (the inside of the tube cannot be reached). See *HSS beam*. |
| A-4 Above and below | The beam runs between an upper and a lower column, each with the same plate and bolts on its flange. Web compression buckling from both flanges (§J10.5) is added; full-depth stiffeners prevent it. |

## How the force travels

![Load path](img/en/cv_fuerzas.png)

Beam axes: x along the beam, y across it and z up, with the origin on the top face of
the flange, on the web. The loads are those of the column end at the top of the plate
(or of the flange in A-3): N (tension positive), V<sub>x</sub>, V<sub>y</sub>,
M<sub>x</sub> (about the beam axis), M<sub>y</sub> (in the plane of the beam) and T
(column torsion).

- **Column weld.** Elastic weld group on the column outline (flanges and web of a W, the
  perimeter of an HSS), with k<sub>ds</sub> = 1. With a milled end (§J1.4, §M2.6) the
  compression goes by contact (bearing §J7) and the weld takes only tension and shear. A
  CJP matches the base metal.
- **Bolts.** The tension of each row comes from the elastic neutral axis of Manual
  Part 7, with the contact zone equal to the overlap of plate and flange; M<sub>x</sub>
  is shared by the bolt columns. Part 9 prying on the plate (from the column face) and
  on the beam flange (from the web). Shear, interaction, slip, bearing and tearout on
  both plies.
- **Plate cantilever.** The part of the column outside the flange width loads the plate
  as a cantilever from the flange edge (§J4.5).
- **Beam.** Under the bolt tension, flange local bending and web local yielding
  (§J10.1, §J10.2). Under the contact compression, web local yielding, crippling and
  sidesway buckling (§J10.2 to §J10.4); with a column below, web compression buckling
  (§J10.5). The bearing length l<sub>b</sub> is the contact, not more than the column
  length plus two plate thicknesses.
- **Bearing stiffeners.** With stiffeners, they take the full compression as a column
  with 25 t<sub>w</sub> of web (12 t<sub>w</sub> at a beam end) and L<sub>c</sub> =
  0.75 h (§J10.8, §J4.4), bear on the flange (§J7) and are welded to the web; the web
  checks under compression do not apply. Proportions per §J10.8 and Design Guide 13.
- **Beam torsion.** The torque M<sub>x</sub> + e N − (d/2) V<sub>y</sub> and the lateral
  force V<sub>y</sub> bend the flanges between torsional restraints (Design Guide 9
  analogy). With torsion and no declared restraints, the check fails.

## Limit states

| Element | Checks |
|---|---|
| Weld | Column fillet (§J2.4, elastic method); bearing of the milled end (§J7) |
| Bolts | Tension with Part 7 (§J3.6), shear (§J3.6), interaction (§J3.7), slip when slip-critical (§J3.9), bearing and tearout on the plate and the flange (§J3.11) |
| Plate | Prying (Part 9), cantilever outside the flange (§J4.5) |
| Beam | Prying and flange local bending (§J10.1), web yielding in tension and compression (§J10.2), crippling (§J10.3), sidesway buckling (§J10.4), compression buckling (§J10.5, A-4), torsion (Design Guide 9) |
| Stiffeners | Compression as a column (§J10.8, §J4.4), bearing (§J7), weld to the web, minimum width and thickness (§J10.8) |
| Layout | Minimum and maximum bolt spacing and edge distances on the plate and the flange (§J3.4 to §J3.6), holes clear of the web fillet, column within the flange (A-3), stiffener proportions |

The layout goes in its own block, independent of the loads; a value outside the minimums
is flagged as an error in the table and the report. The verdict of each combination is
the worst of all its checks: if one fails, the connection fails (once the CalculiX model
arrives, the worse of FEM and analytic).

## Data

### Shapes

Configuration; column (W, HSS or PIPE of the AISC catalogue) and its orientation (*web
along the beam*, with the flanges crossing the beam, or *turned 90°*); column steel
(empty: A992 for W, A500 Gr. C for HSS); in A-4, the lower column (empty: the same) and
whether it has its own forces; beam and its steel; offset of the column axis from the web
(across, y) and whether the column end is milled.

### Beam

Distance from the column axis to the beam end (empty: in the span; near the end §J10.1
to §J10.3 and the web width of the stiffeners change). Flanges laterally braced at the
column (no web sidesway buckling) or unbraced length l and whether the loaded flange is
restrained against rotation (Eq. J10-6 or J10-7). Distance between the torsional
restraints on both sides of the column and the position of the column between them
(empty: at the centre).

### Plate and bolts

Length (along the beam), width and thickness of the base plate; steel of the plates and
stiffeners. Bolts: diameter, grade, threads, hole, rows along the beam and their pitch,
bolts per row and gage; slip-critical adds that check with the pretension of Table J3.1
and a class A surface. The plate must contain the column, the bolts must lie outside the
column along the beam and the flange holes clear of the web fillet.

### Weld

Fillet all around the column (size and electrode) or CJP.

### Stiffeners

Always in A-2, optional in A-3 and A-4. Pairs (one under the column axis or two under its
faces), width of each stiffener from the web, thickness, corner clip, fillet to the web
(both faces; empty: not checked) and whether they are full depth.

## Inclined column

In *Shapes*, the inclination of the column from the vertical seen in both elevations: x-z
(along the beam, positive towards +x) and y-z (across it, positive towards +y), the same
convention as the inclined column of the base plate. Up to 30° per axis; not combined with
A-4.

- **Loads in column axes**: N along its axis (tension positive), V<sub>x</sub> and
  V<sub>y</sub> across it, M<sub>x</sub> and M<sub>y</sub> about those axes and T about
  the axis, at the point where the axis meets the top of the plate. The program projects
  them on the beam axes: the compression of an inclined column gives a horizontal shear on
  the plate and the bolts.
- **Footprint**: the column keeps its section across the axis, so its cut by the plate is
  stretched (1/cos of the angle in each direction). The analytic checks use that
  footprint: weld, bearing on the web, plate and stiffeners.
- **Weld**: the T-joint is skewed. An equal-leg fillet has the throat w cos(ψ/2) on the
  acute side and w sin(ψ/2) on the obtuse one (ψ, the acute dihedral angle between the
  wall and the plate). On a W, with fillets on both faces, the mean is taken; on an HSS,
  welded from outside, the smaller. ψ must be at least 60° for a prequalified joint
  (AWS D1.1), which limits the inclination.
- **CalculiX model**: the column is the prism of the footprint sheared along the axis, so
  its section across the axis is the true one; the load acts on the top, on the inclined
  axis.

## HSS beam

![Column on an HSS beam](img/en/cv_viga_hss.png)

Configuration B-1: the beam is a rectangular or square HSS of the catalogue (in *Shapes*,
*Beam*), with a top face of width B, depth H and wall t. The column (W, rectangular or
round HSS, vertical or inclined) is centred on the tube and welded:

- **directly to the face of the tube**: its width may not exceed B; or
- **to a bearing plate** (page *Bearing plate*: length, width, thickness, steel and fillet
  of the plate to the tube). The plate is welded to the tube all around: fillets where its
  edges lie on the flat of the face (B − 4t) and flare-bevel welds on the corners of the
  tube when it reaches them (Table J2.2, R = 2t).

How the program computes it (engine `openconex.connections.column_on_beam.hss_beam`):

1. **Equivalent branch**. The face of the tube is treated as a T-connection of AISC 360-22
   with the column footprint as the branch: B<sub>b</sub> across
   and H<sub>b</sub> along the beam, β = B<sub>b</sub>/B and η = H<sub>b</sub>/B. With a
   plate, the footprint spreads 1:1 through the plate thickness (up to the plate and the
   tube width). A W column is a rectangular branch of the same footprint; a round one a
   square of side D with the face strengths multiplied by π/4 (CIDECT Design Guide 3).
   360-22 no longer lists this connection under axial force in Table K3.2 (it refers to
   Chapter J and Manual Part 9) and keeps only Eqs. K4-6 to K4-8 in Table K4.2. So face
   plastification, punching and uneven load on the column use the 360-16 equations,
   which are the models of 360-22 Commentary Table C-K1.1; the sidewalls under N use
   §J10.2 and §J10.3 with two webs, k = 1.5t and d = H − 3t.
2. **Column N** (normal to the face): face plastification when β ≤ 0.85; punching when
   0.85 < β ≤ 1 − 1/γ (γ = B/2t); sidewalls (yielding and, in compression, crippling) and
   local yielding of the column due to uneven load (only the effective part b<sub>eoi</sub>
   of the walls across the beam) when β > 0.85. Between β = 0.85 and 1 the plastification
   is interpolated up to the sidewall strength.
3. **Moments**: M<sub>y</sub> (in the plane of the beam) and M<sub>x</sub> (about its
   axis): sidewalls (Eqs. K4-8 and K4-6) and distortion of the tube under M<sub>x</sub>
   (Eq. K4-7, φ = 0.95) of 360-22, face plastification and column yielding of 360-16
   (Commentary C-K1.1), and the interaction (Eq. K4-9) P<sub>r</sub>/P<sub>c</sub> +
   M<sub>ip</sub>/M<sub>c,ip</sub> + M<sub>op</sub>/M<sub>c,op</sub> ≤ 1.
4. **Q<sub>f</sub>** (§K1.3) with the face in compression and U from the moment
   M<sub>b</sub> and axial force N<sub>b</sub> of the beam at the column (columns Mb and
   Nb in *Loads*).
5. **Column weld**: elastic group on its outline; welded directly, a rectangular HSS
   column counts only the effective length of §K5 (2H<sub>b</sub> + 2b<sub>eoi</sub>).
6. **Beam at the joint**: flexure M<sub>b</sub> + M<sub>y</sub>/2, shear and the full
   torque M<sub>x</sub> − (H/2) V<sub>y</sub> on the tube section (§H1.1, §H3.2).
7. **Layout**: limits of Tables K3.2A and K4.2A (B/t and H/t ≤ 35, 0.5 ≤ H/B ≤ 2, β ≥ 0.25, F<sub>y</sub> ≤ 52 ksi,
   F<sub>y</sub>/F<sub>u</sub> ≤ 0.8 except A500) and, with the distance to the end,
   Eq. K1-7.

The CalculiX model draws the tube with sharp corners (one hexahedron per wall); with a
plate, the plate bears on the face by contact and is tied to the tube along its weld line,
which is checked like the column weld. The moment-rotation curve is the same as in the
other configurations. Validation: the table formulas against hand calculations and the
CalculiX model (the welds agree within 10 %); no published example.

## Loads and report

Service load cases with the column N, V<sub>x</sub>, V<sub>y</sub>, M<sub>x</sub>,
M<sub>y</sub> and T and the beam moment at the column M<sub>b</sub> (C<sub>r</sub> of
§J10.4). In A-4 with own forces, N<sub>i</sub> to T<sub>i</sub> of the lower column
appear (at its top end, tension positive); otherwise the lower column takes the forces of
the upper one. The ASCE 7 combinations in LRFD or ASD are generated from their types and
can be edited. **Analysis › Solve** computes every combination and the layout, and solves
with CalculiX the combinations ticked in *Loads* (and the moment-rotation curves, when
asked for in *Identification*). The report has the header, the data, the 3D view, the
sketches, the layout, the loads and, for each combination, first the CalculiX model
(results, figures and the checks with its demands) and then the analytic checks with
their trace; at the end, the common closing: summary,
recommendations, installation requirements and scope. For seismic systems, review ASCE 7
§12.3.3.3 (elements supporting discontinuous columns); this version does not apply
AISC 341.

## CalculiX model

The model reproduces the joint with a piece of each member:

- **Beam**: flanges and web of the W in C3D8I hexahedra (one element through the
  thickness), one and a half depths on each side of the column; past half a depth beyond
  the plate, elastic. Both ends are fixed. The **stiffeners** share the nodes of the web
  and flanges (welded all along).
- **Base plate** (A-1, A-2, A-4): resting on the flange by node-to-surface **contact**,
  frictionless (linear law): compression goes by contact, as in the analytic design, and
  the plate lifts off the flange where tension opens it. In A-4, another plate under the
  bottom flange.
- **Bolts**: an axial spring E A<sub>b</sub>/grip between the steel of the plate and
  that of the flange under the head and the nut, around their holes, and two in shear with the Part 7 stiffness. Snug tight: the model
  tension includes prying.
- **Column**: one and a half times its largest dimension, plastic near the plate. Its
  **weld** to the plate (or to the flange in A-3) is stiff springs between the nodes of
  the column end and those of the plate, grouped in stations along the welded outline
  (all around a W; the outside of an HSS). For the check, the line force of the stations
  of each element of the section (a flange with both faces, the web, a wall) is replaced
  by its best-fit line: the linear distribution of the elastic method, without the local
  peak over the beam web, which a fillet weld redistributes. The report also gives that
  peak.
- **Round column** (HSS or PIPE): its mesh is polar, one element through the wall and at
  least 32 around, and does not match that of the plate. Each node of its end is tied to
  the point of the face of the plate (or flange, or tube) under it, whose displacement is
  interpolated between the four nodes of the element. When inclined it stands on the
  ellipse of its cut, while the analytic design keeps the circle of diameter D. In the
  weld, the line force is fitted around the tube with a constant, cos θ and sin θ (the
  linear distribution of the elastic method) and cos 2θ and sin 2θ (the parts of the tube
  over the web of the beam, stiffer, take more), and the most loaded point is checked. If
  the footprint runs off the plate or the flange, the model is not solved and the program
  says so.
- **Loads**: the column top is a rigid section loaded on its axis with the forces of the
  combination and the moments that give M<sub>x</sub> and M<sub>y</sub> at the plate
  face. In A-4, the top of the column below with its forces (or those of the upper
  column).

With the demands of the model the program checks the **tension of the most loaded bolt**
with its shear (F'<sub>nt</sub> of §J3.7), the shear of the most loaded bolt, the column
weld (directional strength of §J2.4; with a milled end the compression goes by bearing),
the plastic strain of the beam, column, plates and stiffeners (5 % limit) and that the
model reaches the full load. As in every connection, the larger of FEM and analytic
governs: if either fails, the connection fails.

## Moment-rotation curve

Optional (*Identification*): one more CalculiX model per axis, with the same mesh, in
which the column top turns about the y axis (M<sub>y</sub>, in the plane of the beam),
the x axis (M<sub>x</sub>) or both, with no other force or factor, up to one and a half
times the elastic rotation of the column at M<sub>p</sub> plus 0.03 rad. The curve gives:

- **M<sub>u</sub>**: the moment at the rupture of the first bolt (when its tension
  reaches F<sub>nt</sub> A<sub>b</sub>; marked, not modelled) or the largest of the curve,
  against **M<sub>p</sub> = F<sub>y</sub> Z** of the column.
- **K<sub>i</sub>**: the initial stiffness of the joint, secant to M<sub>p</sub>/3,
  without the elastic bending of the column length of the model, and K<sub>i</sub>·L/EI.
  It is the rotational spring of the support in the model of the structure.

**Analysis › M-θ curve** shows them; the report places them after the combinations.

## Validation

The engine checks were verified by hand in OpenConex
(`tests/column_on_beam/test_support.py`): weld on the outline of W, HSS and round tube,
bolt neutral axis, web yielding, crippling and sidesway buckling (Eq. J10-6 and J10-7),
stiffeners as a column and beam torsion. The CalculiX model was compared with the analytic
design on the templates (W10X49 on W18X50, 1 in plate, 4 bolts of 3/4 in): with
N = 150 kN tension and M<sub>y</sub> = 30 kN·m, the most loaded bolt gives 108 kN in the
FEM and 83 kN in the analytic design with prying (the FEM governs); with stiffeners (A-2)
91 kN against 87 kN; the column weld, 390 N/mm against 377 N/mm. Column inclined 20°
(A-1, 300 kN compression along its axis): 103 kN horizontal shear on the plate; shear of
the most loaded bolt 29 kN in the FEM and 26 kN in the analytic design, and the total
force of the model weld equal to the projected load. The comparison with the
AISC design examples (§J10) and with a real project is pending.
