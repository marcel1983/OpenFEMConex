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
applied at the joint (section **CalculiX model**). The seismic design (SCBF and OCBF
frames of AISC 341-22) comes in the next phase.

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
keeps its data while the project stays open. The bolt fields show only with angles,
and the slot fields only with HSS.

### Brace

- **Face**: +x, −x, +y or −y.
- **Angle**: of the brace axis from the horizontal, between 15° and 75°.
- **Type and section**: HSS (or pipe) by its AISC catalog designation; single or
  double angle by the designation of **one** angle (for example L4X4X1/2).
- **Steel**: A500 Gr. C for HSS and A36 for angles unless another is given.
- **Tip**: distance from the WP to the end of the brace, along its axis. It sets
  where the joint sits in the gusset.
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
angle.

### Brace loads

The axial force of the brace in each load case (tension positive). The combinations
are those of the project.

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
  (Thornton). r = t_g/√12; if L_c/r ≤ 25, P_n = F_y A_g, otherwise Chapter E.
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
  to the gusset edges (J3.3, J3.4, J3.5).
- **Gusset on the base plate**: the end of the welded edge, e_c + L_p from the column
  axis, does not pass the plate edge minus the fillet size.
- **Clearance to the anchor plate washers**: for the anchors whose washer falls along
  the gusset, the distance from the anchor axis to the gusset plane is at least half
  the washer plus half the gusset thickness plus the fillet. Otherwise the washer hits
  the gusset or its weld.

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

`kind` is `hss`, `angle` or `double_angle`. With `"to_column": false` the gusset is
welded to the base plate only, at `gap` from the column.

## Limitations

- AISC 360-22 only, LRFD or ASD as the combination says.
- No seismic requirements yet: the brace force is that of the analysis. The capacity
  forces and the 2t free zone of AISC 341 come in the seismic phase.
- The brace is not checked as a member (overall buckling, eccentric single angle), nor
  the out-of-plane eccentricity of a single angle.
- The free edge of the gusset is not checked for buckling.
- The analytic path of Design Guide 1 uses the total forces; the local bending of the
  plate under the gusset is checked by the CalculiX model.
- The CalculiX model leaves the gussets out when there is an opposite column
  (through-bolts).
