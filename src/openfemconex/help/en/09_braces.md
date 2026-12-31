# Braces at the base plate

Diagonal braces that reach the column base through a **gusset plate** welded to the
base plate and, on the web faces, also to the column flange. It is the typical base
of a concentrically braced frame. The force of each brace is added to the column
forces at the base plate, and the gusset, its welds, the brace joint and the column
web are checked separately.

The braces are defined in **Geometry › Braces** (one button per face; F1 in any
field opens its section of this help) or in the project file (section **Project
format**). The 3D view and the report figures draw each gusset and the end of its
brace. The checks (module `openfemconex.brace`) are analytic; they appear in the
checks table and in their own part of the report, and they decide whether the
connection passes just like the FEM checks. The CalculiX model includes each gusset,
joined to the plate and the column along its welded edges, with the brace force
applied at the joint (section **CalculiX model**); W shapes also have a model of their own
parts. With a seismic system (SCBF or OCBF
of AISC 341-22) the connections are designed for the capacity forces of the braces
(section **Seismic design**).

Codes: AISC 360-22 and AISC Manual 16th ed. (Part 9 for the Whitmore section and the
connecting elements, Part 13 for the uniform force method). The figures of this topic
are the program's own drawings.

## Configurations

![Brace configurations](img/en/arriostres_configuraciones.png)

There is at most one brace per face, up to four:

| Face | Plane of the gusset | Gusset welded to |
|---|---|---|
| +x, −x | Web plane (strong axis) | Base plate and outer face of the I-column flange, or the base plate only |
| +y, −y | Flange plane (weak axis), beside the web | Base plate only (with a gap to the web) |

With an HSS or pipe column, the gusset is welded to the base plate only, at the given
gap from the wall. Welding the gusset to the web (faces ±y) or to an HSS wall bends
those walls out of their plane; that case is left to the CalculiX model.

Brace sections:

- **Rectangular, square or round HSS** (also PIPE), slotted and with four
  longitudinal fillets on the gusset.
- **Single angle** bolted by its long leg to one side of the gusset, or **double
  angle** back to back with the gusset between them (bolts in double shear). The bolt
  gage line follows the brace axis.
- **W shape** joined at the web or at the flanges with parts bolted to the gusset (see **W-shape
  brace**).

## How the force travels

### Uniform force method

![Uniform forces on the gusset](img/en/arriostres_fuerzas.png)

The brace force P (tension positive) is shared between the two welded edges of the
gusset with the uniform force method of the Manual (Part 13). The base plate plays the
role of the beam of the general case:

- **e_c**: distance from the column axis to the column-side edge of the gusset (half
  the column depth on faces ±x).
- **e_b**: depth of the work point (WP) below the top face of the base plate. With the
  WP on the plate, e_b = 0.
- **θ**: angle of the brace from the vertical (the project data is the angle from the
  horizontal, φ = 90° − θ).
- **ᾱ** and **β̄**: actual centroids of the welds to the plate and to the column,
  measured from the corner of the gusset (each weld starts after the corner clip).

The program computes the ideal centroids α and β that satisfy α − β tan θ =
e_b tan θ − e_c (Equation 13-1) and lie closest to the actual ones (Equations 13-26 to
13-29, for two equally stiff edges). With them, the forces on each edge are:

- plate edge: shear **H_b = α P / r** and normal force **V_b = e_b P / r**;
- column edge: shear **V_c = β P / r** and normal force **H_c = e_c P / r**;

with r = √((α + e_c)² + (β + e_b)²). Since the actual centroids are not the ideal
ones, couples remain on the edges: **M_b = V_b (α − ᾱ)** and **M_c = H_c (β − β̄)**
(Equations 13-22 and 13-24). With the WP on the plate (e_b = 0) the plate edge carries
shear only and the vertical component of the brace goes down the column.

If the gusset is welded to the base plate only, that edge takes the whole force,
**H_b = P sin θ** and **V_b = P cos θ**, with the moment of P about the weld centroid,
**M_b = P [(e_c + ᾱ) cos θ − e_b sin θ]** (Special Case 3 of the Manual, with e_c).

### Forces on the base plate

![Brace forces on the base plate](img/en/arriostres_placa.png)

For the base plate, the anchors, the shear lug and the concrete, the brace force acts
at the WP and is added, combination by combination, to the column forces. On face +x,
with φ the angle from the horizontal:

- **ΔP = −P sin φ** (column P, positive in compression: a brace in tension lifts the
  base);
- **ΔV_x = P cos φ**;
- **ΔM_y = ΔV_x (t_p − e_b)**, the moment of the shear about the plate-concrete
  interface, where the base plate loads are given.

On faces ±y the shear is V_y and the moment M_x. Two braces on opposite faces of the
same frame, one in tension and the other in compression, add their shears. The brace
force of each load case is combined with the same factors as the column forces.

## Data

In **Geometry › Braces**, the buttons +x, −x, +y and −y pick the face (a dot marks the
faces with a brace) and the box **Brace on face** adds or removes it. A removed brace
keeps its data while the project stays open. The bolt fields show with angles and W
shapes, the slot fields only with HSS and the fields of the parts only with W shapes.

### Brace

- **Face**: +x, −x, +y or −y.
- **Angle**: of the brace axis from the horizontal, between 15° and 75°.
- **Type and section**: HSS (or pipe) by its AISC catalog designation; single or
  double angle by the designation of **one** angle (for example L4X4X1/2); W shape by its
  designation (for example W8X35).
- **Steel**: A500 Gr. C for HSS, A36 for angles and A992 for W shapes unless another is
  given.
- **Tip**: distance from the WP to the end of the brace, along its axis. It sets
  where the joint sits in the gusset. In a W shape it is the end of its parts.
- **e_b**: depth of the WP below the top face of the base plate.

HSS: fillet size, length of each fillet along the slot (l) and slot clearance (slot
width minus the gusset thickness).

### Gusset

- **Thickness and steel**.
- **Length** along the base plate and **height** along the column: minimum lengths of
  the welded edges. The outline is the hull of the corner, those two edges and the
  tongue that receives the brace, cut at the plate and at the column.
- **Edge beyond the joint** (along the brace) and **side edge** (on each side of the
  joint).
- **Corner clip**: the welds start at that distance from the corner.
- **Welded to the column** or with a **gap** to the column.
- **Fillets** to the base plate and to the column.
- **K**: effective length factor of the Whitmore strip in compression (0.65 by
  default).

### Brace bolts

Diameter, grade, threads included or excluded, bolts per line (at least 2), gage
lines (1 or 2), pitch, distance between lines, gage from the heel of the angle (half
the leg if left at 0) and distance from the bolt nearest the WP to the end of the
angle. A W shape takes only the diameter, the grade and the threads here; the rest is in
**W-shape brace**.

### Brace loads

The axial force of the brace in each load case (tension positive). The combinations
are those of the project.

## W-shape brace

![W-shape brace](img/en/ar_perfil_w.png)

The **web** of the brace is in the plane of the gusset, on any of the four faces. The shape ends
before the gusset and the force goes through parts bolted to it. They are the same joints, with
the same calculation, as at the beam-column joint:

- **Joined at the web**: on each side, a **tee** (its flange against the web of the brace and the
  gusset) or **two angles** back to back. It is the simplest joint, for moderate forces. The
  flanges are not connected, so the factor U reduces the net section.
- **Joined at the flanges**: four **angles** on the outer faces of the flanges, one on each side of
  the gusset at each flange. With **plates on the web** both the flanges and the web are
  connected, U = 1, and the force is shared by areas. Without plates, the whole force goes
  through the angles.

The parts are **bolted or welded** to the brace, and always bolted to the gusset, with the bolts
of **Brace bolts**. The **tip** is here the end of the parts, the one nearest the work point. The
distance from the bolts of the gusset to the brace sets where the W shape ends: it must not touch
the gusset (at least 10 mm between them). The fields that do not apply to the chosen joint are
hidden.

What is checked, besides the gusset, its welds and the column:

- **Brace**: yielding; rupture with U of Table D3.1; block shear of the web and the flanges; bolts
  in its thickness.
- **Parts**: yielding, rupture, block shear, bolts or fillets, and compression in the length
  between the gusset and the brace (K = 1.2, with the least radius of gyration).
- **Gusset**: bolts and block shear of each group, the strip that takes the force of each flange,
  and the Whitmore section, which adds the strips of the groups without counting twice where they
  cross.
- **Fillers**: over 1/4 in in total, they lower the shear strength of the bolts (J5.2); for welded
  parts, their thickness is taken off the fillet. A gusset much thicker than the web can use up
  almost the whole fillet of the web plates.
- **Eccentricity of the flange angles**: it is left out when the distance between the centers of
  their two joints is at least 4 times the gage (Thornton). Otherwise the program flags an error.
- **Room**: the parts fit on the web and the flanges, the brace clears the base plate and the
  column, and there is room for the nut of the anchors (see **Details**).

With welded parts, the **transverse fillet** at the end of each part keeps longitudinal fillets
alone from lowering the factor U; its strength is not counted.

With a seismic system, an OCBF takes both joints. An SCBF needs the joint at the flanges **with
plates on the web**, because the effective net area cannot be less than the gross area. When the
bolts leave holes in the flanges of the brace, it is reinforced with a plate on each flange (see
**Net section reinforcement**); welded parts do not need it.

When solving, each W-shape brace also has its own CalculiX model, with the gusset, the bolts, the
parts and the end of the shape (see **End of the W-shape braces**). The larger of the formulas and
that model governs the verdict.

## Limit states and how they are calculated

### Brace end

- **Tensile yielding** of the gross area (D2).
- **Tensile rupture** of the effective net area A_e = U A_n (D2, D3):
  - Slotted HSS: A_n = A_g − 2 t (t_g + clearance); U from Case 5 of Table D3.1
    (round: x̄ = R sin θ/θ − t_p/2 and U = [1 + (x̄/l)^3.2]^−10; rectangular:
    x̄ = b − (2b² + tH − 2t²)/(2H + 4b − 4t) and U = 1 − x̄/l, with H in the plane of
    the gusset and b half of B).
  - Angles: A_n deducts one hole (d_h + 1/16 in) per line in each angle; U is the
    larger of Case 2 (1 − x̄/l) and Case 8 (0.80 with 4 or more bolts per line, 0.60
    with 3).
- **HSS welds**: four longitudinal fillets, R_n = 4 × 0.60 F_EXX × 0.707 w × l_e,
  with the effective length of J2.2b if l > 100 w; **shear rupture of the HSS wall**
  along the four fillets and **shear yielding and rupture of the gusset** on its two
  faces (J4.2).
- **Bolts**: the strength of the group is the sum, bolt by bolt, of the least of
  shear (J3.7), bearing 2.4 d t F_u and tearout 1.2 l_c t F_u (J3.11), on the angles
  and on the gusset. Tearout is not checked in compression.
- **Block shear of the angles** (J4.3): shear along the bolt line from the end of the
  angle and tension to the toe of the leg.

### Whitmore section and buckling

![Whitmore section and Thornton lengths](img/en/arriostres_whitmore.png)

The force spreads 30° to each side from the start of the joint to its end: the
Whitmore width is **l_w = H + 2 l tan 30°** for the HSS (at the tip of the HSS) and
**l_w = g + 2 (n − 1) s tan 30°** with bolts (at the bolt nearest the WP). Only the
part of l_w inside the gusset is counted.

- **Tensile yielding**: φ F_y l_w t_g (J4.1a).
- **Tensile rupture** with bolts: φ F_u (l_w − n_l (d_h + 1/16)) t_g (J4.1b).
- **Compression buckling** (J4.4): strip of width l_w with L_c = K (L1 + L2 + L3)/3,
  where L1, L2 and L3 are the distances from the centre and the ends of the Whitmore
  section to the edge of the gusset, towards the WP, parallel to the brace
  (Thornton). r = t_g/√12; if L_c/r ≤ 25, P_n = F_y A_g, otherwise Chapter E. The SCBF
  capacity combinations use another length (see **Seismic checks**).
- **Block shear of the gusset** (J4.3): with the HSS, two shear planes along the
  fillets and one tension plane of width H; with two bolt lines, shear along the lines
  to the edge and tension between them.

### Welded edges of the gusset

On each welded edge (to the base plate and to the column) with the forces of the
uniform force method:

- **Weld**: double fillet per unit length with f_v = V/L, f_n = N/L + 6 M/L² at the
  end, and the demand the larger of the peak and 1.25 times the average
  (recommendation of the Manual, Part 13), against 2 × 0.60 F_EXX (1 + 0.5 sin^1.5 θ)
  × 0.707 w (J2.4). Compression is also taken by the weld (no bearing by contact).
- **Gusset at the edge**: M_r/M_c + (P_r/P_c)² + (V_r/V_c)⁴ ≤ 1 (Equation 9-1 of the
  Manual), with P_c = φ F_y t L, V_c = φ 0.60 F_y t L and M_c = φ F_y t L²/4.
- **Minimum size and minimum length** of the fillets (J2.2b).

### Column web

With the gusset welded to the flange (faces ±x), the normal force H_c of the column
edge enters through the flange over the web: **web local yielding** (J10.2) and, in
compression, **web local crippling** (J10.3), both with l_b = weld length and with
the member-end formula, because the gusset is at the foot of the column. Flange local
bending does not apply because the load is over the web.

### Details

- **Joint inside the gusset**: the corners of the weld or bolt zone lie inside the
  outline (the plate or the column do not cut it).
- **Brace clearance** to the base plate and to the column: at least 10 mm (value
  adopted by the program).
- **Bolts**: minimum and maximum spacing, minimum distance to the end of the angle and
  to the gusset edges (J3.4, J3.5, J3.6).
- **Gusset on the base plate**: the end of the welded edge, e_c + L_p from the column
  axis, does not pass the plate edge minus the fillet size.
- **Clearance to the anchor plate washers**: for the anchors whose washer falls along
  the gusset, the distance from the anchor axis to the gusset plane is at least half
  the washer plus half the gusset thickness plus the fillet. Otherwise the washer hits
  the gusset or its weld.
- **Room for the nut under a W-shape brace**: a W shape and its parts are wide and may be over
  the anchors. From the brace to the base plate, over the washer of each anchor below it, there
  must be at least 3 anchor diameters (washer, nut and projecting thread) plus 10 mm. The brace
  and its parts are taken as one block from the tip on. It is a criterion of the program and
  leaves out the room for the wrench.

## Seismic design

With a seismic system, the brace connections and the base plate are designed for the
forces the braces can deliver (AISC 341-22), not for those of the analysis. It is
chosen in **Geometry › Braces**, in the **Seismic design** box, for every brace of the
project: **None**, **OCBF** (ordinary concentrically braced frame, Chapter F1) or
**SCBF** (special, Chapter F2). Each brace also takes its **length** between work
points and its factor **K**, for its expected compressive strength and slenderness.

![2t clearance and capacity forces](img/en/arriostres_sismico.png)

### Expected strengths

- R_y and R_t of AISC 341-22 Table A3.2: HSS and pipe (A500 Gr. B 1.4 and 1.3;
  Gr. C 1.3 and 1.2; A53 1.6 and 1.2; A1085 1.25 and 1.15), hot-rolled shapes such
  as angles (A36 1.5 and 1.2; A572 Gr. 50 1.1 and 1.1) and plates for the gusset
  (A36 1.3; A572 Gr. 50 1.1). A steel missing from the table gives an error.
- Tension: T_exp = R_y F_y A_g.
- Compression: F_ne of AISC 360-22 Chapter E with R_y F_y in place of F_y and the
  slenderness K L/r. In SCBF, C_exp = min(R_y F_y A_g, F_ne A_g/0.877) (F2.3); in
  OCBF, min(R_y F_y A_g, F_ne A_g) (F1.6a). Without a length, C_exp = R_y F_y A_g.
- Post-buckling (SCBF): 0.3 C_exp.
- r is the least radius of gyration: of the HSS, r_z of a single angle and, for a
  double angle, the least of the two angles spaced by the gusset (without the
  modified slenderness of E6).
- Every required strength is divided by α_s: 1.0 in LRFD and 1.5 in ASD.

### Capacity forces

- **SCBF** (F2.3, F2.6c): each seismic combination is replaced by two analyses.
  When the project has the combinations with Ω0, those are replaced and the other
  seismic combinations keep the forces of the analysis.
  - **(a)**: every brace at its expected strength: T_exp/α_s if the seismic part
    of its force in the combination pulls it, C_exp/α_s if it pushes it.
  - **(b)**: the compression braces at their post-buckling strength 0.3 C_exp/α_s
    and the tension braces at T_exp/α_s.

  The new combinations take the name of the original plus ` SCBF-a` or ` SCBF-b`.
  The column forces are those of the original combination. The base plate, the
  anchors and the CalculiX model receive the capacity forces of the braces, added to
  those of the column (D2.6).
- **OCBF** (F1.6a): in the overstrength combinations (Ω0) the brace force is that of
  the combination, capped at T_exp/α_s in tension and C_exp/α_s in compression. The
  project needs those combinations: give Ω0 in **Loads**.

The first row of each brace in these combinations, **Capacity-design force**, shows
R_y, R_t, T_exp, F_ne, C_exp and the force used. It is a trace, not a check.

### Seismic checks

In the capacity combinations:

- The brace as a member (yielding and net section rupture) is not checked, because
  it is designed with the other combinations (F2.6c.1 exception to J4.1). Its other
  limit states at the connection (HSS welds, HSS wall, bolts and block shear of the
  angle) use R_y F_y and R_t F_u (A3.2).
- The gusset, its welds and the column web are checked as always, with the capacity
  force.
- In SCBF, the buckling of the gusset uses L_c = K L1, with L1 measured on the axis of
  the brace, when it is longer than the average of the three lengths. The clearance for
  the rotation lengthens the gusset on the axis, and the ends of a wide Whitmore section,
  next to the edges, would lower the average. It is the length of Examples 5.3.9 and
  5.3.10 of the Seismic Design Manual and 6.1a of Design Guide 29.

Both systems also check the **width-to-thickness ratio** of the brace against the limits of
Table D1.1a: moderately ductile in OCBF (F1.5a) and highly ductile in SCBF (F2.5a). It covers the
walls of the HSS (or D/t if round), the legs of the angles and the flanges and the web of the W
shape (the web according to its axial force). A section that fails buckles locally after a few
cycles; choose a more compact one.

And also, in SCBF:

- **Slenderness**: K L/r ≤ 200 (F2.5b(a)), when the length is given.
- **Effective net area**: A_e ≥ A_g (F2.5b(c)). A slotted HSS hardly ever complies
  without reinforcement: the net section must be reinforced with welded plates (see
  **Net section reinforcement**).
- **2t linear clearance** (F2.6c.3(b)): the restraint line is perpendicular to the
  brace axis and passes through the end of the welded edges of the gusset that lies
  farthest from the work point. From the end of the brace to that line, measured
  along the axis, there must be at least 2 t_g (in a W shape, from the end of its parts), so that the gusset can rotate when
  the brace buckles out of plane. The 8t elliptical alternative is not checked.
- **Gusset welds** to the plate and to the column (F2.6c.4): available strength of
  the two fillets, per unit length, at least 0.6 R_y F_y t_g/α_s, with R_y of the
  gusset plate. This rule does not replace the check with the uniform force method
  forces, which stays in the table.

### Net section reinforcement

![Net section reinforcing plates](img/en/arriostres_refuerzo.png)

When A_e < A_g, the net section of the brace is reinforced with welded plates that
cross the **reduced section**: the end of the slot in an HSS, or the bolt farthest
from the work point in angles (the whole brace force passes there).

- **Rectangular or square HSS**: one plate on each wall parallel to the gusset (the
  walls without a slot), centred on the wall.
- **Single or double angle**: one plate on the outer face of the outstanding leg of
  each angle, centred on the leg. It does not touch the bolts, which are in the
  connected leg.
- Each plate has a fillet along each long edge, on the gusset side (`l_before`,
  towards the end of the brace) and past the reduced section (`l_beyond`).
- **Round HSS or PIPE**: one flat or square bar on each side, on the outside of the tube
  and 90° from the slot. It touches the tube only at its middle: between its edges and the
  wall there is a gap g = D/2 − √((D/2)² − (b_r/2)²), which must not be more than 3/16 in
  (AWS D1.1). Narrow and thick bars, square ones for instance, work best.
- **W shape joined at the flanges with plates on the web**: one plate on each flange, under the
  angles, when these are bolted to the brace. It starts at the end of the brace, so `l_before` is
  not asked for.
- The slot runs past the fillets of the HSS until it clears the gusset. The plate crosses
  that stretch too: its whole length is `l_before` + the edge of the gusset beyond the
  joint + `l_beyond`.

Data (Geometry › Braces › Net section reinforcement): thickness and width of each
plate, the two lengths, the steel (A572 Gr. 50 when empty) and the fillet. With no
thickness there is no reinforcement.

**Reinforced effective net area.** AISC gives no U factor for the reinforced section.
The program uses the general form of Table D3.1 (1 − x̄/l) with the centroid of the
brace and the plates together. It is an interpretation of the program:

- A_r = n_r t_r b_r (n_r = 2 for HSS and double angle, 1 for a single angle).
- d_r: from the plane of the connection to the centroid of one plate. In the HSS,
  B/2 + t_r/2 (D/2 + t_r/2 if round) from the gusset axis. In angles, half the outstanding leg from the back
  of the connected leg.
- x̄_r = (A_n x̄ + A_r d_r)/(A_n + A_r), with x̄ of the brace alone (the same as in the
  net section rupture; in a round HSS, also measured from the gusset axis: R sin θ/θ).
- U_r = 1 − x̄_r/l, with l the length of the HSS fillets or the distance between the
  first and the last bolt.
- A_e = U_r (A_n + A_r). This A_e is used in the seismic check A_e ≥ A_g and in the
  net section rupture of the other combinations, with the lesser F_u of the brace and
  the plates.

**Checks of the plates:**

- **Steel** (SCBF): F_y of the plates not less than F_y of the brace.
- **Fillets and base metal on each side of the reduced section.** In the SCBF
  capacity combinations, each plate must develop its expected strength
  R_y F_y t_r b_r/α_s on each side (R_y of plates, Table A3.2). In the other
  combinations, each plate takes its share of the force by area at the reduced
  section. Strength of the two fillets: 2 × 0.60 F_EXX (0.707 w) l_e (J2.4, with the
  effective length of J2.2b). Base metal: shear rupture 0.60 F_u A_nv on the two
  fillet lines, with the wall or leg, or the plate, whichever gives less (J4.2).
- **Details**: minimum and maximum fillet size and minimum length 4w (J2.2b). Each
  fillet at least as long as the plate width (J2.2b, flat bars with longitudinal
  fillets). The plate and its two fillets fit on the flat: b_r + 2w ≤ H − 3t in the
  HSS, or the width of the outstanding leg in angles. `l_before` does not pass the end
  of the brace.

The CalculiX model does not include the plates, because it does not represent the
brace either: the brace force is applied on the gusset. The plates are drawn in the 3D
view and checked only with the formulas above.

### Anchors in seismic design

With a seismic system, in the seismic combinations, the concrete strengths of the
anchors in tension (breakout, pullout and side-face blowout) are multiplied by 0.75
(ACI 318-19 17.10.5.4). The same applies to any base plate marked as seismic in the
project (`"seismic": true` in `base_plate`). The ductility requirements of 17.10.5.3
(ductile anchor, force limited by the mechanism or with Ω0) are not checked: the
designer must choose one.

## CalculiX model

Each gusset is a solid of hexahedra (two layers through the thickness) with its real
outline, including the tongue that receives the brace. It shares no nodes with the
plate or the column: its welded edges, from the corner clip, are **tied** (`*TIE`) to
the top face of the plate and to the outer face of the column flange. If the gusset is
not welded to the column, it is tied to the plate only.

The brace force of each combination is spread over the nodes of the joint region (the
length of the HSS fillets or of the bolts, with its width), along the brace axis,
which passes through the work point. The rest of the loads (those of the column) is
applied at the column head. The total forces at the base are thus the same as in the
analytic path, but the plate receives the brace force where it really enters: under
the gusset.

Besides what the base plate already checks, the model gives:

- **Plastic strain of the gusset**: the largest element mean of the equivalent plastic
  strain, with the same limit as the plate.
- **Gusset welds to the plate and to the column**: the stresses of the welded edge of
  the gusset, integrated through its thickness in bins of about 1.5 elements, give the
  normal and the shear force per unit length. The most loaded bin is compared with the
  two fillets (J2.4, with the directional increase). As in the column-to-plate weld,
  compression is assumed to go in bearing.
- **Local bending of the plate under the gusset**: covered by the plastic strain of
  the plate and the bending from the anchor tension, since the brace force now enters
  through the gusset.

The analytic checks of the gusset (uniform force method, Whitmore, buckling, block
shear) remain: the model does not represent the holes or the fillets of the brace.

### End of the W-shape braces

The base plate model receives the force on the gusset and does not see the W shape. Each
W-shape brace is therefore also solved apart, in every combination where it carries force:

- **What it includes**: the gusset, the end of the W shape, the tees, angles or plates, their
  bolts, their fillets and the reinforcing plates of the flanges, with contact between the parts.
- **Support**: the welded edges of the gusset are fixed, because the base plate and the column
  are much stiffer than the gusset out of its plane. Their welds are checked in the base plate
  model.
- **Load**: the force of the combination enters at the end of the brace segment, along its axis.
  That end moves freely sideways, but does not turn out of plane.
- **Imperfection**: the gusset has an initial bow of 1/200 of its unsupported length (at least
  2 mm), so that buckling shows in compression.
- **Seismic**: in the capacity combinations of AISC 341-22 the brace has its expected strength
  (R_y F_y and R_t F_u).

The bolts (by their deformation, with the curve of the Manual, Part 7), the fillets (J2.4) and
the plastic strain of the gusset, the parts and the brace are checked. The fillers are taken as
rigid. The parts have their holes, but the model does not include rupture: the net section and block
shear are checked with the formulas. Combinations with the same force share the solution. If the model does not reach the
whole load, the connection does not pass.

**Force-displacement curve**: the **Solve** button adds two curves per W-shape brace, in tension
and in compression, until past the strength of the joint. They use nominal strengths, without
factors, and do not enter the verdict. They give the initial stiffness K_i, the largest force and
what limits it (a bolt, a fillet or buckling of the gusset). The **Force-displacement curves** box
of **Geometry › Braces** turns them off.

To see these results in 3D, choose the brace in **Part**, in the results group of the
**Analysis** tab. The files are in the `arriostres` folder, inside that of the results.

## Project format

The braces go in the `braces` list of the `openfemconex` block of the `.ocnx` file.
Values carry units. The example `examples/placa_base_arriostres.ocnx` has an HSS on +x
and a double angle on −x, on a plate lengthened along x so that the gussets fit, with
the anchors off the gusset planes.

```json
"openfemconex": {
  "braces": [
    {"name": "A1", "face": "+x", "angle": 45, "kind": "hss",
     "section": "HSS6X6X3/8", "tip": "420 mm", "eb": "0 mm",
     "weld": "8 mm", "weld_length": "250 mm", "slot_gap": "3 mm",
     "gusset": {"thickness": "19 mm", "length": "320 mm", "height": "350 mm",
                "edge": "25 mm", "side": "25 mm", "clip": "20 mm",
                "to_column": true, "weld_plate": "10 mm", "weld_column": "10 mm",
                "k": 0.65},
     "forces": {"D": "-20 kN", "E": "400 kN"}},
    {"face": "-x", "angle": 45, "kind": "double_angle", "section": "L4X4X1/2",
     "grade": "ASTM A36", "tip": "420 mm",
     "bolts": {"diameter": "7/8 in", "grade": "ASTM F3125 Gr. A325",
               "threads": "N", "rows": 4, "lines": 1, "pitch": "3 in",
               "end": "1.5 in"},
     "gusset": {"thickness": "16 mm", "length": "320 mm", "height": "350 mm",
                "edge": "40 mm", "side": "40 mm"},
     "forces": {"D": "-20 kN", "E": "-300 kN"}}
  ]
}
```

`kind` is `hss`, `angle`, `double_angle`, `w_web` (W shape joined at the web) or `w_flanges` (at
the flanges). With `"to_column": false` the gusset is
welded to the base plate only, at `gap` from the column.

The data of the parts of a W shape start with `w_` and are those of the beam-column joint:

```json
{"face": "+x", "angle": 45, "kind": "w_web", "section": "W8X35", "tip": "480 mm",
 "w_part": "tee", "w_section": "WT5X15", "w_gage": "3 1/2 in",
 "w_rows": 4, "w_pitch": "3 in", "w_end": "1 1/2 in", "w_free": "2 1/2 in",
 "w_joint": "bolts", "w_brace_rows": 4, "w_brace_pitch": "3 in", "w_edge": "1 1/2 in",
 "bolts": {"diameter": "7/8 in", "grade": "ASTM F3125 Gr. A325", "threads": "X"},
 "gusset": {"thickness": "16 mm", "length": "320 mm", "height": "350 mm"},
 "forces": {"D": "-20 kN", "E": "300 kN"}}
```

- `w_part`: `tee` or `angles` (`w_web`). `w_section`, `w_grade`: shape and steel of the parts;
  `w_long`: the long leg of the angle against the gusset or the web. `w_gage`: gage.
- `w_rows`, `w_pitch`, `w_end`: bolts to the gusset. `w_free`: from the last of them to the brace.
- `w_joint`: `bolts` (`w_brace_rows`, `w_brace_pitch`, `w_edge`) or `weld` (`w_weld`,
  `w_weld_length`, `w_weld_end` for the transverse fillet).
- `w_flanges`: `w_gusset_gage` and `w_flange_gage` (gages on the gusset and on the flanges) and,
  with `"w_plates": true`, the plates on the web: `w_plate_thickness`, `w_plate_width`,
  `w_plate_rows`, `w_plate_lines`, `w_plate_gage` and `w_plate_weld_length`.

Examples: `examples/placa_base_arriostres_w.ocnx` (OCBF, two W8X35 joined at the web with bolted
tees) and `examples/placa_base_arriostre_w_scbf.ocnx` (SCBF, a W6X25 with angles on the flanges
and plates on the web, welded to the brace).

Net section reinforcement: in each brace, a `reinforcement` block with `thickness`,
`width`, `before` (gusset side), `beyond` (past the reduced section), `grade` and
`weld`:

```json
"reinforcement": {"thickness": "12 mm", "width": "75 mm", "before": "200 mm",
                  "beyond": "200 mm", "grade": "ASTM A572 Gr. 50", "weld": "8 mm"}
```

Seismic design: `"brace_system": "SCBF"` (or `"OCBF"`) in the `openfemconex` block, and
in each brace `"length"` (between work points, with units) and `"k"` (1.0 when
omitted). The example `examples/placa_base_arriostres_scbf.ocnx` is a similar frame as
an SCBF, with compact shapes and more dead load, the ASCE 7-22 combinations and Ω0 = 2, and net section reinforcing
plates on its two braces. The capacity forces raise the shear to 1200 kN, so the plate
(70 mm), the lug (500 × 75 mm, 22 mm fillets), the anchor rods (1¾ in, h_ef = 635 mm)
and the column weld (14 mm) are larger than in `placa_base_arriostres.ocnx`.

`"brace_curves": false` in the `openfemconex` block turns off the force-displacement curves of
the W-shape braces.

## Limitations

- AISC 360-22 only, LRFD or ASD as the combination says.
- Seismic design: the 8t elliptical clearance, the F2.6c.1(b) exception (the
  largest force the system can deliver) and the F2.6c.4 exception (welds for the forces and weak-axis bending of the gusset) are
  not checked. Neither are the protected zones nor the demand critical welds.
- The brace is not checked as a member (overall buckling, eccentric single angle), nor
  the out-of-plane eccentricity of a single angle.
- The free edge of the gusset is not checked for buckling.
- The analytic path of Design Guide 1 uses the total forces; the local bending of the
  plate under the gusset is checked by the CalculiX model.
- The model of the end of a W-shape brace is apart from that of the base plate: the welded
  edges of the gusset are fixed and it does not share the force between the plate and the
  column. It has no transverse fillets.
- The CalculiX model leaves the gussets out when there is an opposite column
  (through-bolts).
- The U of the net section reinforcement is an
  interpretation of the program (see **Net section reinforcement**).
