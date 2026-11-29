# Checks

Each check takes its demand from the FEM and its capacity from the code
formula. The editions are chosen in **Project › Codes**:

- **AISC 360-22 / ACI 318-19** (current).
- **DG1 2nd ed.**: AISC 360-05 and ACI 318-08 as applied by Design Guide 1, to
  reproduce its examples.

| Component | Check |
|---|---|
| Concrete | Bearing with the block centred on the FEM resultant (J8) |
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

With the current edition the report adds the analytical path of OpenConex
(rigid plate and stress block) under the same loads, for comparison.

## Bolt and anchor layout

In every connection the program always checks the bolt layout, even without
loads or a CalculiX solution. A bolt too close to another bolt or to an edge
shows as **Does not comply**, with its recommendation:

| Connection | Minimum spacing | Minimum edge distance | Also |
|---|---|---|---|
| End plate | 2⅔ d (AISC 360-22 §J3.3) | Table J3.4 in the plate and in the column flange (its tips and, when the column ends at the joint, its top) | Rows d_b + ½ in from the faces of the beam flanges (wrench clearance, Design Guides 4 and 16) |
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
| Width, embedment, thickness, steel | Bearing on the concrete below the grout, bending and shear of the lug; in the model, a spring of stiffness Ec × width |
| Fillet to the plate | Weld of the lug to the plate, on both faces (J2.4) |

### Pedestal reinforcement

| Field | What it is and how it is used |
|---|---|
| Longitudinal bars, diameter, fy, top termination | Anchor reinforcement in tension when within 0.5·hef and developed above the cone (§17.5.2.1, l_dh or l_d per §25.4); axial-flexure and minimum ratio of the pedestal |
| Cover, ties (diameter, spacing, legs) | Locate the bars; the area of the top ties is the anchor reinforcement in shear |
| Top ties that take shear | Anchor reinforcement in shear near the top |
| Pedestal height | The shear adds V·h to the moment at its base |
| U hairpins: count, diameter, fy, distance to each leg, length, cover | Anchor reinforcement in tension without a pedestal: legs within 0.5·hef, development above the cone (the bend) and below the cone (the legs) |
