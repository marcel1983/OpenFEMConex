# Checks

## Verdict rule: the larger of FEM and analytic governs

Every connection is checked in two ways: **analytic** (the formulas of AISC, ACI
and the design guides, with the OpenConex engine) and **FEM** (the same capacity
formulas with the demands of the CalculiX model). Both enter the verdict on equal
terms:

- in each check the **larger ratio** of the two methods governs;
- the connection **passes only when all checks pass**: if one check fails,
  analytic or FEM, the connection fails;
- if CalculiX does not reach 100 % of the load, the row *FEM: load reached* fails,
  and so does the connection.

No check is left out because of the method that produced it. A *Not governing*
row is only a check that does not apply to the design (for instance an
alternative that does not govern), and its trace says why. The global status in
the bottom bar, the project tree (each combination names the method that
governs), the checks table and the report summary (columns *Governs (FEM)*,
*Governs (analytic)* and *Governs*) use this same rule in every connection.

## Base plate

Each check takes its demand from the FEM and its capacity from the code
formula. The editions are chosen in **Project › Codes**:

- **AISC 360-22 / ACI 318-19** (current).
- **DG1 2nd ed.**: AISC 360-05 and ACI 318-08 as applied by Design Guide 1, to
  reproduce its examples.

| Component | Check |
|---|---|
| Concrete | Bearing with the block centred on the FEM resultant (J8); if the resultant falls in the outer row of elements, the DG1 block starts at the edge and must fit in the FEM contact |
| Plate | Plastic strain (configurable limit, 5 %) and bending from anchor tension |
| Anchors | Steel in tension and shear, pullout, side-face blowout |
| Anchors | Tension, shear and bending with welded washer (AISC J3.7/J3.8) |
| Concrete | Group breakout in tension and shear, group pryout, side-face blowout of the most loaded anchor and of the group along the edge, interaction |
| Pedestal | Anchor reinforcement in tension (bars and U hairpins) and shear, axial force and bending, minimum steel |
| Shear | Friction, or shear lug (bearing, steel and weld) |
| Weld | Column-to-plate and stiffeners, with directional increase (J2.4) |
| Stiffeners | Plastic strain and slenderness of the free edge |

Anchors are checked as ACI 318 Table 17.5.2 asks: one by one the steel, pullout
and side-face blowout of the most loaded anchor (with the corner factor when
ca2 < 3 ca1); as a group, with the sum of the FEM forces, the breakout in tension
(projected area ANc of the anchors in tension, hef' with three or more edges
nearby, ψec,N with the eccentricity of the resultant), the breakout in shear,
pryout (Vcpg = kcp Ncbg with all the anchors) and the side-face blowout of each
row along an edge (Nsbg = (1 + s/6ca1) Nsb, when s < 6 ca1). The interaction
uses the largest tension ratio and the largest shear ratio.

A row marked *Not governing* is an alternative that does not govern: for
instance concrete breakout when the anchor reinforcement of the pedestal works.

The concrete (ACI) checks are strength-level and are evaluated only for LRFD
combinations.

With the current edition the analytical path of OpenConex (rigid plate and
stress block) is also computed under the same loads, and it **enters the
verdict** with the FEM checks: the larger ratio governs. In the checks table the
first column names the method of each row ("LRFD-1 · FEM", "LRFD-1 · analytic").
With stiffeners the method of the guide does not include them: the analytic plate
thickness and column weld show as *Not governing* and the CalculiX model governs,
which checks the stiffened plate, its welds and the stiffeners. With anchors in
free positions, a cruciform column or rows on the weak axis, or with the DG1 2nd
ed. edition, there is no analytical path.

## Bolt and anchor layout

In every connection the program always checks the bolt layout, even without
loads or a CalculiX solution. A bolt too close to another bolt or to an edge
shows as **Does not comply**, with its recommendation:

| Connection | Minimum spacing | Minimum edge distance | Also |
|---|---|---|---|
| End plate | 2⅔ d (AISC 360-22 §J3.4) | Table J3.4 in the plate and in the column flange (its tips and, when the column ends at the joint, its top) | Rows d_b + ½ in from the faces of the beam flanges (wrench clearance, Design Guides 4 and 16) |
| Through-bolts | 2⅔ d | Table J3.4 in the end plate and in the back plate (or that of the opposite beam) | The same clearance to the flanges |
| Base plate | 4 d_a (ACI 318-19 §17.9.2, Table 17.9.2(a); ACI 318-08 §D.8.1) | In the plate, the larger of Table J3.4 and half the washer | — |

In the end plate and through-bolt connections they form the **Bolt layout**
block, at the start of the check list and of the report. In the base plate they
are listed with the checks of each combination.

## Recommendations

When a check does not pass, selecting it in the Checks tab shows a list of possible
changes to the adjustable data: anchor diameter or grade, embedment hef, plate
thickness and size, fillet size, anchor reinforcement, pedestal, shear lug. Where a
direct formula exists the minimum value is given (for instance the plate thickness
from tp·√ratio, rounded up to 1/16 in. or 1 mm). The report includes the same list
after the checks table.

They are estimates for one change at a time: the finite element model
redistributes the forces, so solve again after changing the data.

## Base plate data

Each page of the base plate **Geometry** and where each field goes. **F1** on a
field opens the section that explains it.

### Inclined column

In **Geometry › Column**, *Inclination in x-z* and *Inclination in y-z* rotate the
column axis from the vertical, for instance for an inclined column or a brace
that lands on the plate. Each angle is the one seen in that elevation:
α<sub>x</sub> in the x-z plane (along the depth d), positive towards +x;
α<sub>y</sub> in the y-z plane (along the flanges), positive towards +y. The
column axis is (tan α<sub>x</sub>, tan α<sub>y</sub>, 1) and crosses the top face
of the plate at the column centre. With 0° in both the column is vertical, as
before.

![Inclined column: elevations and footprint on the plate](img/en/columna_inclinada_geometria.png)

**Geometry.** The shape keeps its form in the section perpendicular to the axis.
The plate cuts it in a horizontal plane, so the footprint is stretched:
d / cos α<sub>x</sub> along x and b<sub>f</sub> / cos α<sub>y</sub> along y (with
both angles it is also slightly skewed). The CalculiX model meshes the plate with
that actual footprint and runs the column up along its inclined axis. The
column's own axes are z<sub>l</sub> along the axis, x<sub>l</sub> along the depth
(perpendicular to the axis, in the plane of z<sub>l</sub> and x) and
y<sub>l</sub> = z<sub>l</sub> × x<sub>l</sub>.

**Loads.** With an inclined column, the loads in **Loads** are entered in the
column axes, as they come from the analysis of the frame or the brace. P goes
along the axis (compression positive), V and weak-axis V along x<sub>l</sub> and
y<sub>l</sub>, and M and weak-axis M turn about y<sub>l</sub> and x<sub>l</sub>.
They all act where the axis crosses the bottom face of the plate. The program
projects them on the plate axes:

- force F = V<sub>x</sub>·x<sub>l</sub> + V<sub>y</sub>·y<sub>l</sub> − P·z<sub>l</sub>;
- moment M = M<sub>x</sub>·x<sub>l</sub> + M<sub>y</sub>·y<sub>l</sub>, moved to
  the point under the column centre. A torsion M<sub>z</sub> about the vertical
  appears when there is a moment and the column leans in the other plane.

In the x-z plane, P<sub>z</sub> = P cos α + V sin α and
H<sub>x</sub> = −P sin α + V cos α. The compression of an inclined column also
pushes the plate sideways, and that shear is taken by friction, the shear lug
or the anchors as in any base plate. The report shows the forces of each
combination in both sets of axes, and the **Loads** tab lists the combinations
already projected.

![Projection of the loads and skewed T-joint of the weld](img/en/columna_inclinada_cargas.png)

**Checks with the FEM.** They use the forces of the model, which already includes
the inclined geometry: bearing, anchors, friction, plastic strain of the plate
and weld. The weld force per unit length is measured on the actual length of the
footprint.

**Analytic path (DG1).** The guide assumes a vertical column. The program applies
it with the forces projected on the plate and an equivalent shape the size of
the footprint: d / cos α<sub>x</sub> and b<sub>f</sub> / cos α<sub>y</sub>, which
set the cantilevers m and n. A round tube keeps its diameter, the smaller side of
its elliptical footprint. It is an approximation, and as in every connection the
larger of the two paths governs: if the analytic one fails, the plate fails.

**Weld in a skewed T-joint.** Each wall makes a dihedral angle ψ = 90° −
inclination with the plate on the acute side and 180° − ψ on the obtuse side. An
equal-leg fillet w has a throat w·cos(ψ/2) on the acute side and w·sin(ψ/2) on
the obtuse side. With fillets on both sides (I-shapes) the mean of the two
throats is used; with a single outside fillet (tubes) the smaller one, since it
may fall on either side. Fillets in skewed T-joints are prequalified (AWS D1.1)
with ψ of 60° or more. The inclination is therefore limited to 30° per axis and
the program gives an error if any wall falls below 60°. A round column inclined
in both planes reaches that limit sooner. Detail the legs on the obtuse side to
achieve the required throat.

**Limits.** Stiffeners and gusset braces cannot be combined with the inclined column. It only
applies to the base plate (not to through-bolts or end plates). The column
torsion (T) is not considered, as with a vertical column.

### Plate

| Field | What it is and how it is used |
|---|---|
| Length N, width B | N along the column depth. They set the area A1 of bearing (J8) and the plate overhangs |
| Thickness tp | The plate of the model (hexahedra in layers): its plastic strain and its bending under the anchor tension. It adds to the anchor length and to the lever of the bending with welded washers |
| Steel | Fy and Fu of the plate and its law in the model (Geometry › Library › Materials) |

### Anchors

| Field | What it is and how it is used |
|---|---|
| Diameter, grade | Steel in tension and shear (ACI 17.6.1, 17.7.1), pullout and side-face blowout; stiffness E·A/L of the spring of each anchor |
| Anchors per side, distance f, spacing between the ends | Position of the anchors: lever of the tension, projected areas of breakout (ANc, AVc) and minimum spacing 4 d_a (§17.9.2) |
| Embedment hef | Breakout in tension and pryout, side-face blowout and the length L = hef + grout + tp of the spring |
| Welded washers, thickness | With washers the shear goes through the anchors in bending (AISC J3.7 and J3.8); without them it goes by friction (see **Anchors** in Solution) |

### Concrete

| Field | What it is and how it is used |
|---|---|
| f'c | Bearing (J8), all of ACI chapter 17 and the modulus Ec = 4700 √f'c of the block of the model |
| Ratio A2/A1 | Increases bearing by √(A2/A1) ≤ 2 (J8) |
| Pedestal length and width | Edge distances of the breakout in tension and in shear and the pedestal section. Empty: concrete without nearby edges |
| Grout thickness | Adds to the anchor length and to the lever of their bending with welded washers |
| Shear through the grout | The anchor steel in shear is multiplied by 0.80 (§17.7.1.2.1) |
| Cracked concrete | The ψc factors of breakout, pullout and shear |
| Friction μ | Friction of the contact in the model and the friction check of the shear |

### Weld

| Field | What it is and how it is used |
|---|---|
| Fillet size, electrode | Column-plate weld with the directional increase (J2.4). Empty: the minimum fillet of Table J2.4. Complete joint penetration (CJP) is checked with the base metal (see **Data added by OpenFEMConex**) |

### Stiffeners

| Field | What it is and how it is used |
|---|---|
| Layout, count | Where they go around the column (web, edges, radial) |
| Length, height at the column and at the end, thickness, steel | Plates of the model: their plastic strain and the slenderness of the free edge |
| Fillet size | Weld to the column and to the plate (J2.4). Empty: minimum of Table J2.4 |

### Shear lug

| Field | What it is and how it is used |
|---|---|
| Direction | Strong axis, weak axis or both (cross lug) |
| Width, embedment, thickness, steel | Bearing on the concrete below the grout, bending and shear of the lug. It bears only down to two thicknesses under the face of the concrete (ACI 318-19 §17.11.2.1.1): more depth gives no more bearing strength, more thickness or width does; in the model, a spring of stiffness Ec × width |
| Fillet to the plate | Weld of the lug to the plate, on both faces (J2.4) |

### Pedestal reinforcement

| Field | What it is and how it is used |
|---|---|
| Longitudinal bars, diameter, fy, top termination | Anchor reinforcement in tension when within 0.5·hef and developed above the cone (§17.5.2.1, l_dh or l_d per §25.4); axial-flexure and minimum ratio of the pedestal |
| Cover, ties (diameter, spacing, legs) | Locate the bars; the area of the top ties is the anchor reinforcement in shear |
| Top ties that take shear | Anchor reinforcement in shear near the top |
| Pedestal height | The shear adds V·h to the moment at its base |
| U hairpins: count, diameter, fy, distance to each leg, length, cover | Anchor reinforcement in tension without a pedestal: legs within 0.5·hef, development above the cone (the bend) and below the cone (the legs) |
