# Splice of round and rectangular HSS

The **HSS splice** joins two lengths of a beam or a column of round, rectangular or
square tube (HSS or PIPE). There are six types in the Add connection dialog, in the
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
| Layout | Minimum and maximum bolt spacing (§J3.3, §J3.5), edge distance (Table J3.4), wrench clearance next to the weld, bolts within the tube corners, minimum weld sizes (Tables J2.3 and J2.4), minimum fillet length, wall alignment and thickness transition, plate sizes |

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

## Loads and report

Service load cases with N, V<sub>y</sub>, V<sub>z</sub>, T, M<sub>y</sub> and
M<sub>z</sub> at the joint; the ASCE 7 combinations in LRFD or ASD are generated from
their types and can be edited. **Analysis › Solve** computes every combination and the
layout. The report has the data sheet, the data, the 3D view, the sketches, the layout,
the loads and, for each combination, the analytic checks with their trace; at the end,
the common closing: summary, recommendations, installation requirements and scope. The
CalculiX finite element model and the moment-rotation curve come in a later phase.

## Validation

The examples of AISC Design Guide 24 (2nd ed.) are reproduced within 1 %: round flange
of Example 7.3 (required thickness, number of bolts and fillet), four-sided flange of
Example 7.4 (tributary length, t<sub>c</sub>, α' and fillet) and through plate of
Example 7.2 (tube yielding and rupture with U, plate and welds). The tests are in
OpenConex (`tests/splice/test_hss.py`). The templates of configurations R-1, C-2 and K-1
start from those examples.
