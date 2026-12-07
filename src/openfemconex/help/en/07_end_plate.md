# Moment end plate

A steel beam welded to an **end plate** that is bolted to the **flange of a
steel column** (strong axis). The connection carries the moment, shear and axial
force of the beam. The analytic checks are those of the OpenConex engine
(`openconex.connections.moment`), which OpenFEMConex calls with the project data
(`openfemconex.end_plate_project`). On top of these results, a CalculiX model of
the plate, the bolts and the column flange gives the actual bolt forces, the
plastic strains and the moment-rotation curve with the FR, PR or simple
classification.

Standards: AISC 360-22; plate strength and bolt forces after AISC Design Guide
16 and Design Guide 4 (8ES); seismic design after AISC 358-22 Chapter 6 with
AISC 341-22. The sketches of this topic are the program's own drawings.

## Layouts

![End-plate layouts](img/en/placa_extremo_configuraciones.png)

| Layout | Bolt rows per flange | Stiffener | Seismic (AISC 358) |
|---|---|---|---|
| Flush, 1 row | 1 inside | No | No |
| Flush, 2 rows | 2 inside | Optional, between or inside the rows | No |
| Extended 4E | 1 outside and 1 inside | No | Yes (BUEEP) |
| Extended 4ES | 1 outside and 1 inside | On the extension | Yes (BSEEP) |
| Extended multiple row 1/2 and 1/3 | 1 outside and 2 or 3 inside | 1/3 optional | No |
| Extended 8ES | 2 outside and 2 inside | On the extension | Yes (BSEEP) |

All have two bolts per row at the gage g. The program asks for p<sub>f,i</sub>
(inner face of the flange to the first inner row), p<sub>f,o</sub> (outer face of
the flange to the outer row), p<sub>b</sub> (pitch between rows) and the plate
extension past the flange. With a **symmetric** plate the pattern repeats at both
flanges (moment reversal).

## Load path

![Load path](img/en/placa_extremo_fuerzas.png)

- The moment becomes a couple at the flanges, d − t<sub>f</sub> apart:
  **F<sub>fu</sub> = M / (d − t<sub>f</sub>)**. The beam axial force becomes an
  equivalent moment that is added.
- At the tension flange the plate bends between the bolt rows and pulls the
  bolts. The compression flange bears the plate against the column flange.
- The shear is carried by the bolts on the compression side, which are not in
  tension.
- Both flange forces reach the column web, and the panel zone between them works
  in shear.

## Thick or thin plate

![Prying action](img/en/placa_extremo_palanca.png)

A **thick** plate does not yield before the bolts, and each bolt carries its
share of the flange force. A **thin** plate bears at its edge against the column
and the prying force Q adds tension to the bolts. The program classifies the
plate as Design Guide 16 does and checks:

- plate yielding by yield lines, φM<sub>pl</sub>;
- bolt rupture without prying (thick plate) or with prying (thin plate);
- shear of the extension (yielding and rupture, §J4.2);
- shear, bearing and tearout of the compression-side bolts (§J3.7, §J3.11);
- the web welds (shear, and tension near the bolts) and the flange welds
  (§J2.4).

## Column side

![Column limit states](img/en/placa_extremo_columna.png)

1. **Flange bending** of the column around the tension bolts, with its own
   yield-line mechanism (Design Guide 4).
2. **Web local yielding** at the tension flange (§J10.2).
3. **Web crippling** and **buckling** at the compression flange (§J10.3;
   §J10.5 when beams frame into both flanges).
4. **Panel zone** shear (§J10.6), with the doubler plate if any. It needs the
   story shear and the column axial force of each load case.
5. **Continuity plates**: when the column falls short, the plates carry the
   difference and their size and welds are checked (§J10.8 and Design Guide 13).

With continuity plates, the web checks do not apply and the flange bending uses
the stiffened mechanism.

### Column at its end

In Geometry › Column, **Column at the joint** says whether the column runs above and below or **ends
at the joint**, with the distance from its top to the top edge of the plate (0
when it ends flush). With the column at its end:

- When the force of the top beam flange is within d (column depth) of the top,
  web local yielding takes half of the k term (§J10.2, C_t = 0.5 in Design
  Guide 4).
- Within d/2, web crippling (§J10.3) and web compression buckling (§J10.5) are
  reduced too.
- When the top bolt row is closer to the top than the distance s of the flange
  yield line (s = ½√(b_fc·g)), that line cannot form: the free edge at the top
  takes its place. The program adds the check **column flange bending at its
  end**, with Y_c without the term b_fc/2·h/s of that line and with the diagonal
  lines up to the top, 2/g·h·(e − s). This is the program's own extension: the
  Design Guide 4 tables assume a continuous column.
- The CalculiX model cuts the column at its top (free edge) and holds it only at
  the bottom.

## Seismic design

The 4E (BUEEP), 4ES and 8ES (BSEEP) plates are prequalified for special (SMF)
and intermediate (IMF) moment frames. With seismic design on, the program does
the capacity design: probable beam moment at the hinge, its shear with the
gravity load, moment at the column face, prequalification limits of shapes,
plate and bolts, high or moderate ductility slenderness, column-beam ratio,
panel zone and continuity plates. This block does not depend on the combinations
(it is LRFD) and is shown in the report as "AISC 358". It needs the clear span
of the beam between column faces and, for the column-beam ratio, the column
axial force.

## CalculiX model

Resolver also builds a finite element model of each combination ticked in Loads
(`openfemconex.end_plate_fem`):

- **Beam**: a stub two depths long, elastic, that brings the forces to the
  plate. The beam strength belongs to the frame design (and to AISC 358 when
  seismic): an end plate is often designed for more than the plastic moment of
  the beam.
- **End plate and stiffeners**: elastic-plastic steel solids, welded to the beam
  (shared nodes).
- **Column**: the whole section, of elastic-plastic steel, over the height of the
  plate plus one column depth above and below: near flange, web and far flange,
  with the **continuity plates** (at the beam flanges, on both sides of the web,
  of the given width or up to the flange edge, over the full depth) and the web
  **doubler plate** if any (between the continuity plates, or 6 in beyond the
  beam flanges without them). All the parts share nodes, as welded. The column is
  fixed at both ends; a column that ends at the joint is cut at its top, which is
  free, and held only at the bottom. The plate bears on the flange through frictionless contact
  without tension.
- **Bolts**: tension-only axial springs E·A/L over the grip (plate plus flange),
  between the washer and the nut on the inner face of the flange; they take the shear
  in bearing. For the checks they are snug tight, without pretension, as in the
  strength models of the Design Guides: their force already includes prying.

The model checks the most loaded bolt in tension and shear (§J3.6 and §J3.7),
the plastic strain of the plate, of the column flanges and web, of the
stiffeners, of the continuity plates and of the doubler plate (5 % limit) and
the fillet welds (those of the flanges with the force spread over the flange
width). A complete joint penetration weld is as strong as the beam and is not
checked with the model. The column web, panel zone and continuity plates are
also checked analytically: the column segment of the model is short and fixed,
so the panel zone shear of the model is not exactly that of the frame.

## Moment-rotation curve

Resolver always also computes the moment-rotation curve of the connection: one
more model, with a moment alone rising in 5 % steps up to 1.5 times the largest
of the combinations, and the bolts **pretensioned** (the AISC 360 Table J3.1
pretension, or the snug-tight fraction, as a pair of forces in a first step).
The rotation is that of the beam end, without its elastic deformation, relative
to the column. There are two ways to measure it, and the option **Beam › M-θ
curve of the connection only** picks the one that classifies:

- **With the panel zone** (default): relative to the column section at the beam
  axis. It includes the plate, the bolts, the local bending of the flange and the
  shear distortion of the panel zone.
- **Connection only**: relative to the column flange over the web, between the
  beam flanges. It leaves the panel zone out, for when the frame analysis already
  models it.

Both leave out the bending of the short column segment of the model. The report
draws both curves and gives K_s·L/EI of the other one for comparison.

The curve classifies the connection after the AISC 360-22 §B3.4 Commentary: the
secant stiffness K_s = M_s/θ_s at the service moment M_s (the largest of the ASD
combinations or, with LRFD only, the largest divided by 1.5) is compared with the
beam stiffness EI/L:

| K_s·L/EI | Connection |
|---|---|
| ≥ 20 | Fully restrained (FR) |
| between 2 and 20 | Partially restrained (PR) |
| ≤ 2 | Simple |

The report includes the curve, the initial and secant stiffness, the
classification, the largest moment reached and the moment at 0.02 rad. In the
interface, Analysis › M-θ curve shows it.

## Bolt layout

The **Bolt layout** block always checks the bolt spacing (2⅔ d, §J3.3), the
edge distances in the plate and in the column flange (Table J3.4, §J3.4) and the
clearance of the rows to the beam flanges (d_b + ½ in). It does not depend on the
loads; see Checks › Bolt and anchor layout.

## Loads and report

Load cases give, at the column face: V, M and P of the beam (P positive in
compression) and, when the panel zone is checked, Vc and Pc of the column.
Combinations are generated with ASCE 7 in LRFD or ASD, or typed by hand.

The report follows the common order: data and loads and, for each
combination, first the CalculiX model (result tables, the force in each bolt and
plots) and then the analytic checks with their trace (the moment-rotation curve
comes before the combinations); the seismic block, and at the end the summary,
recommendations, installation requirements and scope.

## Data

Each page of **Geometry** and what the program does with each field. **F1** on a
field opens the section that explains it.

### Beam

| Field | What it is and how it is used |
|---|---|
| Shape, steel | W, M, S or HP shape. Its depth d and flange thickness t<sub>f</sub> give the flange force F<sub>fu</sub> = M/(d − t<sub>f</sub>) (see **Load path**) |
| Clear span between column faces | Locates the plastic hinge of the seismic design and gives the stiffness EI/L that classifies the curve (see **Moment-rotation curve**) |
| M-θ curve of the connection only | Unchecked, the rotation includes the panel zone; checked, only the connection |

### Column

| Field | What it is and how it is used |
|---|---|
| Shape, steel | The beam frames into the flange (strong axis). Flange bending, web and panel zone (see **Column side**) |
| Column at the joint, top above the plate | Continuous or ending at the joint: it reduces the web strengths and changes the flange yield lines (see **Column at its end**) |

### End plate

| Field | What it is and how it is used |
|---|---|
| Layout | Flush or extended, with 1 to 3 rows per flange and stiffeners (see **Layouts**) |
| Width b<sub>p</sub>, thickness t<sub>p</sub>, steel | Plate yield lines and the thick or thin classification (see **Thick or thin plate**); shear of the extension (§J4.2) |
| Gage g, p<sub>f,i</sub>, p<sub>b</sub>, p<sub>f,o</sub>, extension | Position of the rows: they enter the yield-line mechanism of the plate and of the column flange, and the spacing and edge distances (§J3.3, §J3.4) |
| p<sub>s,o</sub>, p<sub>s</sub>, stiffener thickness | Flush plates with a stiffener: their stiffened mechanism. In 4ES, 1/3 and 8ES, the thickness t<sub>s</sub> of the extension stiffener (empty: that of the beam web) |
| Stiffener steel, length and fillets | 4ES, 1/3 and 8ES: t<sub>s</sub> ≥ t<sub>bw</sub> F<sub>yb</sub>/F<sub>ys</sub> (Design Guide 39, Eq. 3-36); length ≥ h<sub>st</sub>/tan 30° with h<sub>st</sub> = extension (Eq. 4-4; empty: that value); fillet to the plate that develops the tensile yield and to the flange that develops the shear yield of the stiffener (§3.7.5; empty: CJP). The slenderness (Eq. 3-37) is checked in seismic design and always in splices |
| Same pattern at both flanges | Reversible moment. Unchecked, the compression flange has only two bolts |

### Bolts

| Field | What it is and how it is used |
|---|---|
| Diameter, grade, threads | Bolt tension and shear (§J3.6, §J3.7); threads included in the shear plane (N) or excluded (X) change F<sub>nv</sub> |
| Snug-tight | The pretension of the prying action is a fraction of that of Table J3.1; in the M-θ curve the bolts carry that force |
| Pretension T<sub>b</sub> | Empty: that of Table J3.1. It enters the prying action and the M-θ curve |

### Welds

| Field | What it is and how it is used |
|---|---|
| Electrode | F<sub>EXX</sub> of the fillets (§J2.4) |
| Flange fillet | Empty: complete joint penetration (CJP). A fillet is checked with the flange force |
| Reinforcing fillet of the CJP | With CJP flanges, N = t<sub>f</sub> + 2w in the local yielding and crippling of the column web |
| Web fillet | In shear, and in tension near the tension bolts |

### Column stiffening

| Field | What it is and how it is used |
|---|---|
| Continuity plates: thickness, width, fillet | One pair at each beam flange. They take what the web cannot (§J10.8, Design Guide 13) and switch the flange bending to the stiffened mechanism |
| Doubler plate: thickness, fillet | Adds thickness to the web in the panel zone (§J10.6) |
| Beams on both sides | Adds web compression buckling (§J10.5) |
| Check the panel zone | With the story shear Vc and the axial force Pc of each load case |
| Panel-zone deformation considered | Uses equations J10-11 and J10-12 (§J10.6) |

### Seismic design data

| Field | What it is and how it is used |
|---|---|
| System | Special (SMF) or intermediate (IMF) moment frame: prequalification and slenderness limits (AISC 358 ch. 6, AISC 341) |
| Factored gravity load, additional gravity shear | Shear at the plastic hinge together with the probable moment |
| Column axial force, column continues above | Column-beam moment ratio |
| Thickness of the extension stiffener | 4ES and 8ES plates (BSEEP) |
| Story shear Vc, heights to the inflection point | SMF panel zone and projection of the column moments to the beam axis |
