# OpenFEMConex

**English** · [Español](README.md)

Open-source desktop application for designing **steel connections with finite
elements**. Every connection is solved twice: with the analytic checks of **AISC
360-22**, the AISC Manual and Design Guides, **AISC 341**, **AISC 358** and **ACI
318** (engine of [OpenConex](https://github.com/marcel1983/openconex)), and with a
[CalculiX](http://www.calculix.de/) model that the program builds on its own. The
larger of the two governs: if either the FEM or the analytic check fails, the
connection fails.

Free software under [AGPL-3.0-or-later](LICENSE).

[Download](#download) · [Connection types](#connection-types) ·
[Gallery](#gallery) · [Get involved](#get-involved) ·
[Report a problem](https://github.com/marcel1983/openfemconex/issues/new/choose)

![Inclined column supported on a beam: von Mises stress from CalculiX](docs/img/en/columna_sobre_viga_fem.png)

## Connection types

A project holds several connections. **Project › Add connection** opens a picker
with the types grouped by family and an isometric view of each one.
Changes can be undone and redone (Ctrl+Z, Ctrl+Y), a connection can be duplicated with
its loads, and saved as your own template to use it in other projects.
**All connections** solves them one after another, with a table of results, its Excel
summary and the reports together.
**Import from Excel** adds base plates and simple shear connections from the tables of ETABS or
SAP2000, and connections of any type from an Excel template, with a preview.
**DXF drawings** writes detail sheets in DXF and PDF (views with dimensions, welds, detail of
each plate and bill of materials) of every type of connection.
**Pieces in STEP** writes the shapes, the plates with their holes and the bolts as solids with a
name, to open them in another CAD program.

![Connection picker by family](docs/img/en/selector_conexiones.png)

| Family | Configurations | Codes and guides | CalculiX | Curve |
|---|---|---|---|---|
| Base plate | W, HSS, Pipe, cruciform and built-up columns, also inclined; anchors, welded washers, stiffeners, shear lug, reinforced pedestal; up to four braces with gusset plates | AISC 360, Design Guide 1, ACI 318 Ch. 17, AISC 341 (SCBF/OCBF) | Yes | Force-displacement of the W-shape braces |
| Through-bolts in concrete | Beam end plate to a wall or column; one beam or two opposite beams | AISC 360, Design Guides 4 and 16, ACI 318 | Yes | — |
| Simple shear | Conventional or extended single plate, shear end plate, double angle, unstiffened, welded stiffened and bolted stiffened seats, skewed bent plates; to an HSS column: plate on the face or through, one or two angles | AISC 360-22, Manual Parts 9, 10 and 12, Design Guide 24 | Single plate, through plate, single angle, end plate, double angle and seats, with the real support (column flange or web, girder web) | M-θ |
| Moment end plate | 4E, 4ES, 8ES and multi-row; column at the joint; prequalified seismic | AISC 360-22, Design Guides 4, 16 and 39, AISC 358-22 | Yes | M-θ with FR/PR classification |
| Welded and flange-plated moment | CJP flanges, WUF-W, RBS, welded and bolted flange plates (BFP); beam to the column flange or web | AISC 360-22, Manual Parts 9 and 12, Design Guide 13, AISC 358-22 | Yes | M-θ with FR/PR classification; AISC 341 drift |
| Moment to HSS column | External or internal diaphragm, flanges welded to the face, through plates and WTs; square or rectangular column; beams on one or two faces | AISC 360-22 Ch. J and K, Manual Parts 8, 9 and 10, Design Guide 24; CIDECT optional for the external diaphragm; AISC 341-22 §E1.6 (OMF) optional | Yes | M-θ always |
| W-shape splices | Bolted with splice plates, welded (CJP, PJP, flange plates), end plates, butt plate with stiffeners | AISC 360-22, Manual Parts 7, 8, 11 and 14, AISC 341-22 | Yes | M-θ |
| L and 2L angle splices | Six configurations with splice plates, central plate or splice angles | AISC 360-22 Ch. D, H and J | Yes | N-δ |
| HSS splices | Round flange, flanges on two or four sides, CJP/PJP, butt plate, through plate, side plates (through or blind bolts); stiffeners | AISC 360-22, Design Guide 24, AISC 341-22 | Flanges, butt plate and side plates | M-θ |
| Truss support on a column | HSS column (bolted plate with stiffeners) or W column (to the flange) | AISC 360-22 Ch. J and K, Manual Parts 7, 9 and 13 | Yes | Optional M-θ |
| Column on a beam | Base plate bolted to the flange, with stiffeners, welded, column above and below; W or HSS column, vertical or inclined | AISC 360-22 §J10, Design Guides 9 and 13 | Yes | Optional M-θ |
| Beam continuous over a column | Cap plate bolted to the beam flange, with stiffeners, welded, or column near the end of the beam; HSS, round or W column; lateral restraint required (brace or stiffeners) | AISC 360-22 Ch. J and Appendix 6, Manual Parts 7 to 9, Design Guides 13 and 24 | Yes | M-θ and lateral force-displacement |
| Braces at a beam-column joint | One or two braces (welded or bolted HSS, L, 2L or W shape) with gussets welded or bolted to the beam; single plates, double angles or welded gusset with a CJP beam; at the column flange or web, or at an HSS column (gusset on the face or through, analytic only); seismic OCBF and SCBF | AISC 360-22, AISC 341-22, Manual Parts 9, 10 and 13, Design Guide 29 | Yes | Force-displacement of the brace and moment-rotation |
| Chevron braces (V, inverted V and two-storey X) | Two braces per gusset (welded or bolted HSS, L or 2L, W shape); gusset welded or bolted to the beam; uniform or concentrated stress, with optional stiffeners; beam as a member; OCBF and SCBF | AISC 360-22, AISC 341-22, Manual Parts 9, 10 and 13, Design Guide 29 | Yes | Force-displacement of both braces |
| Embedded plate in concrete | Shear tab (conventional or extended) welded to an embedded plate with headed studs, in a wall or a rectangular column; edges, placement tolerance and anchor reinforcement | ACI 318-19 Ch. 17 (seismic §17.10), AISC 360-22, Manual Part 10, AWS D1.1 | Yes, with headed studs and elastic concrete | M-θ |
| HSS truss joints (T, Y, X, K and N) | Tubes welded directly to a continuous chord: rectangular or round chord, gapped or overlapped branches; split between K, Y and X, moments in T, Y and X, limits of applicability and weld | AISC 360-22 Chapters H, J and K, Design Guide 24 | Yes | Force-indentation and moment-rotation (T, Y and X) |
| Truss joints with a gusset plate (K, N, KT and T) | One to three members (L, 2L or HSS, welded or bolted) with a gusset to a continuous chord of two angles, a tee or a rectangular HSS; the gusset is sized by the program or by hand | AISC 360-22 Chapters D to H, J and K, Manual Parts 7 to 9 and 13, Design Guides 24 and 29 | Yes | Force-displacement of each member |
| Spliced chord and truss supports with a gusset | 2L or tee chord cut at the joint, with an optional plate under the outstanding legs and kinks; support on a fixed or sliding seat (column, beam or concrete) and support against the flange or web of a W column | AISC 360-22 Chapters D to H, J and K, Manual Parts 7, 9, 13 and 14, Design Guide 29, ACI 318-19 Ch. 17, NCHRP 12-84 | Yes | Force-displacement of the chord or of the members |
| Free joint | W, tee, channel, angle, double angle, HSS and pipe members and built-up beams, of the catalogue or by their own sizes, in any direction, with variable depth, cuts, slots, plates, lengths of shapes, bolts, welds and concrete with anchors of your choice | With the forces of the model, with buckling of plates | Yes | Yes |

Every connection also takes shapes that are not in the AISC catalogue, by their sizes: built-up plate beams, rectangular,
square and round tubes, angles and tees (the **Own sizes** button in each list of shapes).

## Gallery

<table>
<tr>
<td width="50%"><img src="docs/img/en/placa_base_fem.png" alt="Base plate: von Mises and anchor tension"><br><b>Base plate</b> (DG1 Ex. 4.7): von Mises stress in the column and plate and the tension of each anchor.</td>
<td width="50%"><img src="docs/img/en/placa_base_arriostres.png" alt="Base plate with braces"><br><b>Braces at the base plate</b>: gusset plates, slotted HSS and double angles in the 3D view.</td>
</tr>
<tr>
<td><img src="docs/img/en/pernos_pasantes.png" alt="Through-bolts with two opposite beams"><br><b>Through-bolts</b>: two opposite beams on the same bolts across a concrete column.</td>
<td><img src="docs/img/en/corte_simple_fem.png" alt="Single plate to a column flange"><br><b>Simple shear</b>: single plate with the real column as support.</td>
</tr>
<tr>
<td><img src="docs/img/en/placa_extremo.png" alt="Moment end plate"><br><b>Moment end plate</b>: extended plate, bolts and the column with its continuity plates.</td>
<td><img src="docs/img/en/placa_extremo_curva.png" alt="Moment-rotation curve"><br><b>Moment-rotation curve</b> of the end plate, with the FR, PR or simple classification.</td>
</tr>
<tr>
<td><img src="docs/img/en/empalme_viga_fem.png" alt="Bolted W beam splice"><br><b>Bolted W beam splice</b>: flange and web splice plates with the Part 7 bolt law.</td>
<td><img src="docs/img/en/empalme_hss_atiezadores_fem.png" alt="HSS splice with stiffened flanges"><br><b>HSS splice</b> with flanges on four sides and stiffeners.</td>
</tr>
<tr>
<td><img src="docs/img/en/empalme_angulares_fem.png" alt="Double angle splice"><br><b>2L angle splice</b>: splice plates on both legs of each angle.</td>
<td><img src="docs/img/en/apoyo_armadura.png" alt="Truss support on an HSS column"><br><b>Truss support</b> on an HSS column with stiffeners between bolt rows.</td>
</tr>
<tr>
<td><img src="docs/img/en/corte_simple_curva.png" alt="Moment-rotation curve of a simple connection"><br><b>Moment-rotation curve</b> of the single plate: available rotation and support stiffness.</td>
<td><img src="docs/img/en/reporte.png" alt="Report pages"><br><b>Report</b> in HTML, PDF or Word: FEM first, then the analytic checks, the summary and the recommendations.</td>
</tr>
</table>

## What every connection does

- **Same stages for all.** A ribbon with one tab per stage (Project, Geometry, Loads,
  Analysis, Checks, Report, Help); each type adds its own panels. Project tree,
  properties and a dimensioned 3D view.
- **Loads.** Load cases and editable ASCE 7 LRFD and ASD combinations; tick the
  ones to solve with CalculiX.
- **Analysis.** Normal or fast automatic mesh, CalculiX threads, several
  combinations at once, SPOOLES or multithreaded PaStiX solver (optional), a
  progress window with every increment and a Stop button. One green **Solve**
  button runs the analytic checks and the FEM.
- **Verdict.** Every check shows demand, capacity, ratio, clause and its
  calculation trace; the larger of FEM and analytic governs. Bolts and anchors below
  the minimum spacing or edge distance (AISC J3.4/J3.5, ACI 17.9) are errors.
- **Curves.** Moment-rotation (force-elongation for angles) computed with CalculiX:
  initial stiffness, moment reached and classification.
- **Report** in HTML, PDF and editable Word: title block, isometric model and mesh,
  stresses, plastic strain, displacements and contact pressure; then the analytic
  checks, the summary, recommendations and installation notes.
- **Built-in help** with diagrams for each type; F1 on a field opens its section.
- **Interface** in Spanish or English, light or dark theme; reports and curves come out in
  the language of the interface. Also usable from the command line.
- **Editions.** Current codes (AISC 360-22, ACI 318-19) or those of DG1 2nd ed.
  (AISC 360-05, ACI 318-08) to reproduce its examples.

## Details by type

<details><summary><b>Base plate</b></summary>

- **Component-based FEM model.** Column, plate and stiffeners as elastic-plastic
  steel solids; concrete with tension-free contact and friction; anchors as
  tension-only springs tied to the washer; shear lug as a bearing spring.
- **Geometry.** AISC W, M, S, HP, rectangular, square and round HSS and Pipe;
  anchors in rows or at coordinates; welded plate washers; stiffeners (W shapes
  and tubes); shear lug; pedestal with reinforcement, 90° or 180° hooks and U
  hairpins; column inclined up to 30° in each plane (x-z, y-z), with the loads in
  the column axes.
- **Braces at the base plate.** Up to four braces (slotted HSS or
  bolted single or double angles) reaching the base through gusset plates: uniform
  force method, Whitmore, buckling, block shear, welds and column web (AISC 360-22,
  Manual Part 13); their force is added to the column at the base plate. They are
  edited in Geometry › Braces and drawn in the 3D view.
- **Columns and materials.** Cruciform columns (W-shape and cross shape split in
  two tees); I-shapes built up from plates with an editor and their properties;
  editor of steels and anchor rod grades with a bilinear, elastic-perfectly
  plastic, trilinear or tabulated constitutive law and a preview of the curve.
- **View.** Dimensions of the plate, the anchor layout, f and hef; anchor
  numbers; zoom, fit and views. Load combination editor; fillet or CJP
  column-to-plate weld.
- **Report.** HTML, PDF and editable Word, with a title block (project,
  connection, engineer, revision) and dimensioned plan and elevation with
  element, material and weld callouts.
- **Analysis.** Normal or fast automatic mesh (a fifth to half of the time); a
  progress window with every CalculiX increment and a Cancel button.
- **Loads.** P, V and M about both axes; ASCE 7 LRFD and ASD or custom
  combinations; net uplift.
- **Checks**, each with its formula, values and clause:

  | Component | Checks |
  |---|---|
  | Concrete | Bearing (AISC 360 J8), breakout in tension and shear, pryout, side-face blowout (ACI 318 §17.6 and §17.7) |
  | Anchors | Steel in tension and shear, pullout, interaction (§17.8), tension with shear and bending with welded washer (AISC J3) |
  | Plate | FEM plastic strain and bending from anchor tension (DG1) |
  | Welds | Column-to-plate and stiffeners with directional increase (AISC J2.4) |
  | Pedestal | Anchor reinforcement (§17.5.2.1), axial force with bending, minimum steel |
  | Shear | Friction or shear lug (§17.11) |


</details>

<details><summary><b>Through-bolts in concrete</b></summary>

Beam end plate connected to a new
wall or column with unbonded through-bolts and a continuous back plate:
analytic checks of the plate (Design Guides 16 and 4), of the concrete
(bearing §22.8, punching §22.6, bursting, strut-and-tie Ch. 23, flexure and
axial force of the wall or column) and of the shear by friction or with grout;
one beam or two opposite beams on the same bolts. Interface
with analytic checks, CalculiX model (flexible back plate, or both opposite
beams loaded at once in one model) and report.

</details>

<details><summary><b>Single-plate shear connection</b></summary>

Conventional or extended
single plate to a column flange or web or to a girder web with the beam coped:
bolt group by the instantaneous center, plate, weld, coped beam and axial load
(OpenConex engine, AISC Manual Parts 9, 10 and 12), configuration limits,
support geometry, bolt layout and the required rotation, with an optional drift
check. Interface, analytic checks, CalculiX model (plate, beam and bolts with
the Part 7 law), report and help (F1 in each field opens its section) and a
moment-rotation curve that is always computed (available rotation and stiffness
of a simple connection). Also the shear end plate (with a CalculiX model: contact
with the support and bolts in shear and tension, and its moment-rotation curve), the
bolted double angle (also with its CalculiX model and curve), the unstiffened, welded
stiffened and bolted stiffened seats (CalculiX model with the top angle, the bearing of
the flanges and the real support, and their curve) and the skewed bent plates
(analytic checks, 3D view and help).
To a square or rectangular HSS column: plate on the face, through plate, welded double
angle and single angle, with a CalculiX model of the tube and a moment-rotation curve.
Examples `examples/corte_simple.ocnx` and `examples/corte_columna_hss.ocnx`.

</details>

<details><summary><b>Moment end plate</b></summary>

Beam to column flange with a flush or
extended plate (4E, 4ES, 8ES and multiple row): yield lines and bolts with
prying (Design Guides 16 and 4), column side (flange bending, web, panel zone,
continuity and doubler plates) and AISC 358-22 prequalified seismic design.
Interface, 3D view, analytic checks, CalculiX model (plate,
stiffeners, bolts and the whole column with its continuity and doubler plates), moment-rotation curve with the
FR, PR or simple classification (AISC 360 §B3.4), report and help.

</details>

<details><summary><b>Welded and flange-plated moment</b></summary>

Beam flanges welded to the column with complete joint penetration and a single plate
on the web (Example II.B-3), prequalified WUF-W and RBS (AISC 358-22 Ch. 8 and 5),
welded flange plates (II.B-2) and bolted flange plates (II.B-1, BFP Ch. 7), with the
beam framing to the column flange or web (Design Guide 13). Flange force with half the
beam axial load, access hole (§J1.6), fillet sizes, column side and seismic design
with the OpenConex engine; interface, 3D view, report and help. With the beam on
the column flange every type has a CalculiX model (CJP welds as continuity, real access
holes and RBS cut, flange plates with their fillets or bolts) and the moment-rotation
curve, and the seismic ones the AISC 341 drift test (0.80 M_p at 0.04 rad); on the
column web, the non-seismic types too. Example
`examples/momento_soldado.ocnx`.

</details>

<details><summary><b>Moment to HSS column</b></summary>

W beam to a square or rectangular HSS column with five details: external diaphragm (bolted,
fillet welded or butt welded), flanges welded to the face, through plates, WTs welded to the
corners of the tube and internal diaphragm, with a single plate on the web and beams on one face or on two opposite
ones. It checks the beam, the plates, the bolts, the welds and the walls and panel zone of the
column to AISC 360-22, the Manual and Design Guide 24, with their limits of applicability. The
external diaphragm uses the strips of Design Guide 24 or, by choice, the CIDECT equation, which is not
AISC and takes a φ of 0.75 chosen by the program. Interface, 3D view, drawing, report, Word and
help. All five have a CalculiX model and a moment-rotation curve with its class (FR, PR or simple);
the welded flanges and the external diaphragm were compared with published tests. By choice, the
requirements of the connection in an ordinary moment frame (OMF) of AISC 341-22 §E1.6. Example
`examples/momento_columna_hss.ocnx`.

</details>

<details><summary><b>Beam and column splices</b></summary>

Bolted splices with splice plates:
beam (outer and inner flange plates and web plates) and column (fillers,
finished ends and optional web plates). Welded splices: CJP beam, beam with
welded flange plates, PJP or CJP column and shop-welded, field-bolted column.
Weak-axis moment in columns. With the OpenConex engine (AISC 360-22 and Manual
Parts 7, 8, 11 and 14), bolt layout, 3D view, report and help. Examples
`examples/empalmes.ocnx` and `examples/empalmes_soldados.ocnx`. All of them
are also solved with CalculiX (members, plates, bolts with the Part 7 law, welds
and bearing of finished ends), with the moment-rotation curve (always for beams,
optional for columns). AISC 341-22 seismic design (seismic force-resisting system
and special moment frames). Beam splice with bolted end plates (Design Guide 16,
with the OpenConex end-plate engine and a half model in CalculiX). Butt plate
between W columns of different depth, with optional stiffeners on the shallower
one (analytic and CalculiX; example in `examples/empalmes_atiezadores.ocnx`).

</details>

<details><summary><b>Truss support on an HSS or W column</b></summary>

Truss welded to a plate bolted to another
plate welded to the HSS column, with triangular stiffeners between the bolt rows, or
bolted directly to the flange of a W column (web local yielding and crippling, §J10). Everything is
editable: catalogue sections for each member (chords, diagonal and vertical, each
optional), plates, bolts, stiffeners and column; the loads give the six end forces
of each member. OpenConex engine (AISC 360-22 Chapters J and K, Manual Parts 7, 9
and 13), bolt layout, CalculiX model (column, plates in contact, stiffeners, bolts
and members) with its checks, 3D view, report and help. Example
`examples/apoyo_armadura.ocnx` (two supports on an HSS and one on a W).

</details>

<details><summary><b>Splice of single and double angles</b></summary>

Two lengths of an L or of a 2L back to back
(chords, diagonals, braces) joined with splice plates on one or both legs, a central
plate in double shear with fillers or nested splice angles, all bolted (six
configurations). Everything editable, with members of different thickness; the
loads are N, V and M of the member at the joint, split between the legs with the
elastic distribution of the section. OpenConex engine (AISC 360-22 Chapters D, H and
J, Manual Parts 7 and 9), bolt layout, CalculiX model (angles, splice plates or
angles, and bolts with the Part 7 law) with its checks, optional force-elongation
curve (force reached and axial spring of the splice), 3D view, report and help.
Example `examples/empalmes_angulares.ocnx`.

</details>

<details><summary><b>Splice of round, rectangular and square HSS</b></summary>

Beams and columns. Seven
configurations: round bolted flange, rectangular flanges with bolts on two or on four
sides, direct CJP or PJP groove weld, butt plate between the tubes (with a change of
section) and slotted through plate, single or in a cross, and side plates bolted on two or four
faces of rectangular tubes with through or blind bolts (manufacturer's data).
Everything editable; every
configuration takes N in tension and compression, both shears, the torsion and both
moments. OpenConex engine (AISC 360-22 Chapters D to K, Manual Parts 7 and 9 and AISC
Design Guide 24), bolt and weld layout, CalculiX model of the flanges, of the butt
plate and of the side plates (tubes, plates with contact, bolts and welds), moment-rotation curve (beams
always, columns optional), AISC 341-22 §D2.5 and §E3.6g for columns, 3D view, report
(FEM first) and help. Optional stiffeners (ribs) in R-1, C-1, C-2 and P-1 and in the W
splice with 4ES/8ES plates and the W column butt plate (Design Guide 39). Examples `examples/empalmes_hss.ocnx`
and `examples/empalmes_atiezadores.ocnx`.

</details>

<details><summary><b>Column supported on a beam</b></summary>

W or HSS column on the top flange of a W beam. Four
configurations: base plate bolted to the flange, with bearing stiffeners, column
welded to the flange and column above and below the beam. Column in either
orientation, offset, milled end, beam bracing and torsional restraints editable.
OpenConex engine (AISC 360-22 §J10 and Chapter J, Manual Parts 7 and 9, Design Guides
9 and 13): weld, bolts with prying on the plate and the flange, beam web (§J10.1 to
§J10.5), stiffeners and beam torsion; bolt layout; CalculiX model (beam, stiffeners, plate with contact, bolts and weld) and optional
moment-rotation curve; column inclined up to 30° per axis (skewed fillet); 3D view,
report (FEM first) and help. Example
`examples/columna_sobre_viga.ocnx`.

</details>

<details><summary><b>Braces at a beam-column joint</b></summary>

One or two braces (above and below the beam) with a gusset welded to the beam, or bolted to
it with double angles, and connected to the column flange or web with single plates, double angles or fillets; beam with a single
plate, double angles or CJP flanges. HSS or PIPE braces slotted and welded, or bolted to the
gusset with a plate in their slot, bolted single or double angles, and W shapes joined at their
web or flanges (these with the analytic calculation only). Uniform force method with Special Cases 1 to 3, Whitmore section, gusset
buckling, welds, beam and column webs. OpenConex engine (AISC 360-22, Manual Part 13 and
Design Guide 29), bolt and weld layout, 3D view, report and help. CalculiX model of
every configuration, with the real end of the brace, contact and gusset
buckling, and force-displacement curves of each brace and moment-rotation of the joint.
Seismic design of OCBF and SCBF to AISC 341-22: capacity forces, reinforcing plates of the
brace, linear (2t) or elliptical (8t) free zone of the gusset and 0.025 rad rotation of the joint
with CalculiX.
To a square or rectangular HSS column: gusset on the face or through, and beam with a single plate, with
the wall of the tube to Design Guide 24; analytic calculation, also for OCBF.
Examples `examples/arriostres_viga_columna.ocnx` and `examples/arriostres_columna_hss.ocnx`.

</details>

<details><summary><b>Chevron braces</b></summary>

Two braces that meet at the beam away from the columns, in V, in inverted V or in two-storey X,
with a single gusset per flange, welded or bolted with double angles. Chevron effect (the shear
and moment that the braces leave in the beam within the gusset) with the uniform stress method of
the Manual or the concentrated stress method, stiffeners at the ends of the gusset and the beam as
a member with the unbalanced vertical force. HSS or PIPE braces, welded or bolted with a plate,
single or double angles, and W shapes joined at the web or at the flanges. Analytic design with the OpenConex engine (AISC 360-22, Manual Part
13 and Design Guide 29), bolt and weld layout, 3D view, report and help. CalculiX
model and force-displacement curve with one brace pulled and the other pushed. OCBF and SCBF
seismic design (AISC 341-22 §F1 and §F2): capacity forces, beam with the force of the buckled
braces, clearance zone of the gusset and lateral bracing of the beam.
Example `examples/arriostres_chevron.ocnx`.

</details>

<details><summary><b>Embedded plate in concrete</b></summary>

Steel beam to a concrete wall or rectangular column, with a conventional or extended shear tab
welded on site to an embedded plate with headed studs. Shear, axial force and the moment from the
distance to the bolts of the tab; concrete failures in tension and in shear with their edges,
pryout, interaction, bending of the embedded plate and worst position within the placement
tolerance. Optional anchor reinforcement in tension and hairpins in shear, and local bending of
the wall or column. Analytic design with the OpenConex engine (ACI 318-19 Chapter 17 and AISC
360-22), 3D view, report and help. The CalculiX model gives the tension and shear of each headed
stud, the pressure on the concrete and the moment-rotation curve; the concrete failures are
checked with ACI 318-19 and those forces. For seismic design categories C to F it applies §17.10.
Example `examples/placa_embebida.ocnx`.

</details>

<details><summary><b>HSS truss joints</b></summary>

Joints of directly welded tubes, without plates: T, Y, X, and K or N with gapped or overlapped
branches. Rectangular chord with rectangular or round branches, and round chord with round
branches. The position of the branches is given by the gap, the overlap or the eccentricity, and
the program works out the others. In each combination it splits the force of each branch between K,
Y and X according to how it is balanced, and checks the face and the walls of the chord, the
branch, the weld (effective length of §K5 or development of the wall), the section of the chord on
each side and the limits of applicability: outside them the joint does not pass. If it does not
pass, it proposes the sections with which it would. Analytic design with the OpenConex engine
(AISC 360-22 and Design Guide 24), 3D view, report and help. All of them also have a CalculiX model, compared with published tests: indentation of the chord face (3 % of its width, IIW
and CIDECT), plastic strain, weld, and force-indentation and moment-rotation curves. Example `examples/nudos_armadura_hss.ocnx`.

</details>

<details><summary><b>Truss joints with a gusset plate</b></summary>

Diagonals and posts joined by a gusset to a chord that runs through the joint: K, N, KT and T
joints. Chord of two angles (welded or bolted), of a tee or of a rectangular HSS, with the gusset on
its face or passing through it. Each member is an angle, a double angle or an HSS, welded or bolted.
With the geometry left empty the program places the members and sizes the gusset. It checks the
members and their joints, the gusset (Whitmore, partial shear plane, section between the members,
free edge and edge at the chord), the joint to the chord, the face of the HSS and the section of the
chord on each side, and flags as errors the bolts that are too close together or to an edge and the
members that clash. If the joint does not pass, it proposes the changes with which it would. Analytic
design with the OpenConex engine and CalculiX model of the whole joint with force-displacement
curves; 3D view, report and help. The partial shear
plane comes from tests of bridge gussets (NCHRP 12-84), not from AISC 360-22. Example
`examples/nudos_armadura_cartela.ocnx`.

A 2L or tee chord may also be **spliced at the joint**, with an optional plate under its outstanding
legs; and the truss may **bear** with its gusset on a fixed or sliding seat, or against a W column.
All three have a CalculiX model with curves. Example `examples/apoyo_empalme_armadura.ocnx`.

</details>

<details><summary><b>Beam continuous over a column</b></summary>

W beam that runs over an HSS, round HSS or W column, or that ends near it: cap plate with four
bolts to the bottom flange, the same with stiffeners on the beam web, or welded beam, with or
without a plate. The loads are the shear and the moment of the beam on each side, the load on the
top flange and the horizontal forces. The support needs a lateral restraint: the top flange held and,
in addition, a brace to the bottom flange or full-depth stiffeners. Without it, it does not comply;
with it, its strength and its stiffness are checked. It also checks the bolts with prying, the
plate, the flange and the web of the beam, the stiffeners, the weld, and the wall and the section
of the column. Analytic design with the OpenConex engine (AISC 360-22 Chapter J and Appendix 6,
Design Guides 13 and 24), compared with Example 6.1 of Design Guide 24; 3D view, report and help.
CalculiX model of the ticked combinations, and moment-rotation and lateral force-displacement
curves. The beam can have a slope of up to 15° and be of
variable depth or haunched. Example `examples/viga_sobre_columna.ocnx`.

</details>

<details><summary><b>Free joint</b></summary>

For the connections that are not in the catalogue: members of W, tee, channel, angle, double angle,
rectangular or round HSS shape and built-up beams in any direction and an ordered list of cuts,
slots, stretches of variable depth, reduced sections, plates, end plates, lengths of shapes
(connection angles, seats), bolts (also through a tube and blind) and fillet and groove welds. Also a block of concrete with grout,
rods, headed studs or through-bolts and a shear lug, checked to ACI 318-19. Pieces that touch bear on each other
by themselves. The 3D view is up to date at every change. Loads per member with an equilibrium
check, and a CalculiX model with the forces of each bolt and fillet, the stresses and the plastic
strain. With those forces it checks bolts, fillets, block shear, net sections and layout to AISC
360-22, the plastic strain of plates and members and the dent of the walls of a tube, which it also
checks by formula, as the prying in pairs of angles. It finds the critical elastic buckling load and,
when it is low, solves the joint with an initial bow. Each member can carry its seismic role
(brace of an OCBF or SCBF, beam of an IMF or SMF, splice): the program adds the capacity loads of AISC 341-22 and
AISC 358-22 and checks their requirements, and those of ACI 318-19 for the anchors. It gives the moment-rotation or
force-displacement curve of each member and the report. It can start from 63 types of the catalogue,
and **Convert to free joint** copies any connection that can be described by pieces, with its
loads, to change it. Example `examples/nudo_libre.ocnx`.

</details>

## Validation

The examples of Design Guide 1 are reproduced by the automatic tests. Some FEM
results:

| Example | Guide | OpenFEMConex |
|---|---|---|
| DG1 2nd ed. 4.7, large moment: anchor tension | 76.0 kips | 76.7 kips |
| DG1 2nd ed. 4.5, uplift: force per anchor | 17.5 kips | 17.5 kips |
| DG1 2nd ed. 4.11, anchor with welded washer | 46.7 > 25.1 ksi | 46.7 > 25.1 ksi |

Details (in Spanish) in [docs/validacion.md](docs/validacion.md) and
[docs/verificaciones.md](docs/verificaciones.md). The core of the free-form joints, still without
an interface, is in [docs/nudos_libres.md](docs/nudos_libres.md).

## Download

Download the latest version from
[GitHub Releases](https://github.com/marcel1983/openfemconex/releases) (the first of the
list), under *Assets*. Python and CalculiX are included; nothing else to install.

- **Windows:** `openfemconex-vX.Y.Z-windows-x64.zip`. Unzip the whole folder and run
  `openfemconex.exe`.
- **Linux:** `openfemconex-vX.Y.Z-linux-x86_64.tar.gz`. Unpack it and run
  `openfemconex/openfemconex`.
- **macOS (Apple Silicon):** the last version with an installer is
  [0.25.0](https://github.com/marcel1983/openfemconex/releases/tag/v0.25.0)
  (`openfemconex-v0.25.0-macos-arm64.zip`, which holds `OpenFEMConex.app`). It is planned to
  return in 0.30.0.

The executables are not code-signed. On Windows, if SmartScreen appears, choose
*More info › Run anyway*; on macOS, right-click the app › *Open* the first time.

Once a day the program checks for a newer version, shows its notes and downloads it if you
agree (**Help › Check for updates**; the automatic check can be turned off).

## Installation from source

Requires Python 3.12 and CalculiX (`ccx`).

```bash
sudo apt install calculix-ccx
```
```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[gui]"
```

[OpenConex](https://github.com/marcel1983/openconex), which supplies the AISC
shape catalog, the materials and the project format, and Gmsh are installed as
dependencies. To use another CalculiX executable set `OPENFEMCONEX_CCX`.

On Linux, Qt needs `libxcb-cursor0`.

## Usage

```bash
.venv/bin/openfemconex-gui examples/dg1_2ed_ej_4_7.ocnx
```
```bash
.venv/bin/openfemconex run examples/dg1_2ed_ej_4_7.ocnx --combo LRFD-2
```

Projects are `.ocnx` files, the same format as OpenConex. The `examples` folder
has the Design Guide 1 examples, base plates with stiffeners, a reinforced
pedestal, a shear lug and braces, and one example of each connection type
(`pernos_pasantes`, `corte_simple`, `placa_extremo`, `empalmes`,
`empalmes_soldados`, `empalmes_angulares`, `empalmes_hss`, `empalmes_atiezadores`,
`apoyo_armadura` and `columna_sobre_viga`). The
in-app help (Help tab) explains the workflow, the model and the checks; switch
the interface to English in Project › Appearance.

## Packaging

`packaging/openfemconex.spec` builds a PyInstaller application that bundles Gmsh
and, when present on the system, CalculiX.

## Development

```bash
.venv/bin/pip install -e ".[gui,dev]" && .venv/bin/python -m pytest
```

Tests marked `ccx` run CalculiX and take a few minutes; skip them with
`-m "not ccx"`.

## Get involved

No programming needed to help. From
[Issues](https://github.com/marcel1983/openfemconex/issues/new/choose) you can:

- contribute a **validation case**: an example with a known answer (design
  guide, textbook, hand calculation or another program) that becomes an
  automated test;
- report a **calculation error** or a **bug**;
- **request a feature**, such as a new connection type.

The [step-by-step guide](https://marcel1983.github.io/en/#guide) shows how to download, install and report. Questions go to
[Discussions](https://github.com/marcel1983/openfemconex/discussions). To
contribute code, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Notice

A support tool. The design is the responsibility of the engineer who signs it,
who must verify the results.

## License

[AGPL-3.0-or-later](LICENSE). Uses CalculiX (GPL), Gmsh (GPL), OpenConex (GPL),
Qt for Python (LGPL), VTK and PyVista (BSD/MIT); GPL-3.0 works can be combined
with AGPL-3.0 (section 13). If you offer a modified version as a network service,
you must give its users the source code. The reports and models you create with
OpenFEMConex are yours.
