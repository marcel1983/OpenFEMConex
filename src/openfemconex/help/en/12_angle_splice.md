# Splice of single and double angles

The **angle splice** joins two lengths of a single angle (L) or of two angles back to
back (2L), such as the chords, diagonals and verticals of a truss or braces, with
bolted splice plates or splice angles. There are two types in the Add connection
dialog, in the *Splices* family: **Bolted angle splice** (L) and **Bolted double-angle
splice** (2L).

Everything is editable: the angle of each member (their thickness may differ), the
steel, the gap between the backs, the bolts, the layout on each leg and the splice
plates or splice angle. The analytic checks are those of the OpenConex engine (module
`openconex.connections.splice.angle`), which OpenFEMConex calls with the project data
(module `openfemconex.angle_splice_project`). Standards: AISC 360-22 chapters D, H and
J; AISC Manual 16th ed., Parts 7 (bolt groups) and 9. The combinations ticked in Loads
are also solved with a CalculiX finite element model (module `openfemconex.angle_fem`,
section *CalculiX model*). The sketches of this topic are
the program's own drawings.

## Configurations

![Configurations of the angle splice](img/en/angulares_configuraciones.png)

| Configuration | Description |
|---|---|
| L-1 Plate on one leg | One plate on the outer face of one leg (the horizontal one by default). The plate takes the whole force with the eccentricity between the angle centroid and its mid-plane: tension or compression plus flexure (§H1). The angle uses U from Table D3.1 (the larger of cases 2 and 8). |
| L-2 Plates on both legs | A plate on the outer face of each leg; both legs connected give U = 1 (case 1). |
| L-3 Nested splice angle | An angle nested in the inner corner, bolted through both legs. If the members differ in thickness, a filler makes up the thinner one. |
| 2L-1 Plates per angle | For each angle, a plate against the back of the vertical leg (inside the gap between the angles) and one under the horizontal leg; bolts in single shear. The two vertical plates must fit in the gap. |
| 2L-2 Central plate in double shear | One plate between the vertical legs, with fillers to make up the gap (§J5.2); the bolts go through both angles in double shear. Plates on the horizontal legs are optional. |
| 2L-3 Nested splice angles | An angle nested in the inner corner of each angle. |

## How the force travels

![Forces in the angle splice](img/en/angulares_fuerzas.png)

The loads are those of the whole member at the joint: N (tension positive), V<sub>y</sub>
along the horizontal legs, V<sub>z</sub> along the vertical legs, M<sub>y</sub> in the
plane of the vertical legs and M<sub>z</sub> in that of the horizontal legs.

- **Split between legs.** The stress of the section at the joint is elastic,
  σ = N/A + a·z + b·y, with the product of inertia of the angle; the force of each leg
  is the integral of σ over its area (centerline areas, the heel square half to each
  leg) with its in-plane moment. With M = 0 the axial force is shared in proportion to
  the leg areas. V<sub>z</sub> goes to the vertical legs and V<sub>y</sub> to the
  horizontal legs. In a 2L each angle takes half.
- **Bolts.** The group of each leg, on each side of the joint, takes the leg force,
  the shear and the in-plane moment plus the shear times the distance from the joint
  to the group (elastic method, Part 7). The demand is n·f<sub>max</sub> against the
  sum of the bolt strengths: shear, bearing and tearout on the angle and on the plate
  (§J3.6, §J3.7, §J3.11), with the filler reduction of §J5.2.
- **Angle.** Tension yielding and rupture at the splice (§D2, U from Table D3.1) and
  block shear of each spliced leg (§J4.3). A block that holds k of the n bolt lines
  takes k/n of the leg force.
- **Splice plates.** Tension (§J4.1, A<sub>e</sub> ≤ 0.85 A<sub>g</sub>), block shear
  and compression across the joint (§J4.4, K = 0.65 between the rows nearest the
  joint); with only one leg spliced, the §H1 interaction.

## Limit states

| Element | Checks |
|---|---|
| Bolts | Group per leg and side: shear, bearing and tearout (§J3.7, §J3.11), fillers (§J5.2) and slip when slip-critical (§J3.9) |
| Angles | Tension yielding and rupture (§D2, Table D3.1), block shear of each leg (§J4.3) |
| Splice plates | Tension yielding and rupture (§J4.1), block shear (§J4.3), compression (§J4.4), interaction with flexure in L-1 (§H1) |
| Splice angle | Tension yielding and rupture, compression (§J4.4) |
| Layout | Minimum and maximum spacing (§J3.4, §J3.6), edge distances on angles and plates (§J3.5, Table J3.4), gage clear of the fillet (k<sub>des</sub>), fit of the plates in the 2L gap, filler thickness (§J5.2) |

The bolt layout is a block of its own that does not depend on the loads; a bolt below
the minimums is flagged as an error in the table and in the report.

## Data

### Angles

Configuration, angle of member A and of member B (empty: the same as A; they must have
the same legs, only the thickness may change), steel and, for unequal legs, which leg
is the long one. In a 2L, the gap between the backs (that of the truss gusset). The
gap between the member ends sets the position of the bolts with respect to the joint.

### Bolts

Diameter, grade, threads (included in or excluded from the shear plane) and hole type
(standard, oversized or short slot). Slip-critical adds that check with the pretension
of Table J3.1 and the surface class. *Developed fillers* removes the §J5.2 reduction
for fillers thicker than 1/4 in.

### Bolts of each leg

One page per leg (vertical and horizontal), with the layout of each member, the same
on both sides of the joint: rows per side and pitch, gage lines (1 or 2) with the gage
of the first line from the heel and the spacing between lines, the distance from the
end bolt to the member end and from the last bolt to the plate end. The pages of legs
not spliced in the chosen configuration are disabled.

### Splice plates and splice angle

Width and thickness of the plate of each leg and, if it is not centred on the bolt
lines, the distance from its edge to the first line; steel of the plates. In L-1, the
spliced leg; in 2L-2, whether the horizontal legs carry plates (in 2L-2 the plate of
the vertical leg is the central plate). In L-3 and 2L-3, the splice angle and its
steel.

## Loads and report

Service load cases with N, V<sub>y</sub>, V<sub>z</sub>, M<sub>y</sub> and M<sub>z</sub>
of the member at the joint; the ASCE 7 combinations in LRFD or ASD are generated from
their types and can be edited. **Analysis › Solve** computes every combination and the
layout, and solves with CalculiX the ticked combinations. The report has the header,
the data, the 3D view, the sketches, the finite element model, the bolt layout, the
loads and, for each combination, the force of each leg, first the results of the
CalculiX model (table, figures and checks with its demands) and then the analytic
checks with their trace; at the end, the common closing: summary, recommendations, installation
requirements and scope.

## CalculiX model

The model follows the load path of the analytic design, with only the splice:

- **Angles**: the two members (one angle, or both angles of the 2L, on each side of the
  joint) with one C3D8I hexahedron through the thickness, up to two legs past the
  splice; beyond a quarter of a leg from the plates they are elastic. The members only
  touch through the plates; no heel fillet.
- **Splice elements**: the plates on the outer face of the legs, the central plate
  between the backs of the 2L or the splice angle in the inner corner. Fillers are not
  meshed: they reduce the bolt strength as in §J5.2.
- **Bolts**: a small cube of a material that follows the load-deformation law of Manual
  Part 7 with the available strength of one bolt in that plane (shear, reduced for
  fillers, and bearing on the angle and on the plate), sheared between the steel
  around the hole of the angle and that around the hole of the plate. A central-plate bolt in double shear is
  one cube per angle. Stiff springs along the bolt and against the relative tilt of the
  plies keep them together.
- **Supports and loads**: the end of member A fixed; the end of member B is a rigid
  section with the forces of the combination at the member centroid and the moments
  that give M<sub>y</sub> and M<sub>z</sub> at the joint.

With the demands of the model the program checks the most loaded bolt of each leg (its
shear from the Part 7 law against the available strength; past Δ<sub>max</sub> the
ratio exceeds 1) and the plastic strain of the angles and of the splice elements (5 %
limit). Tearout and block shear stay analytic. With one leg spliced (L-1) the plate
bends out of its plane: if it cannot carry the load, the model does not reach the
whole load and flags it.

**Force-elongation curve** (optional, *Identificación*): one more model in which the end
of segment B is pulled along the member, with no other force, up to one and a half times
the elastic yield elongation plus 2.5 Δ<sub>max</sub> of the bolts. The elongation is
measured between two sections a quarter of a leg beyond the plates. The report gives the
force reached N<sub>u</sub> (at the rupture of the first bolt, when its deformation
reaches Δ<sub>max</sub>, or the largest of the curve) against the yield force of the
member P<sub>y</sub> = F<sub>y</sub> A<sub>g</sub>, and the initial stiffness
K<sub>i</sub> (secant to P<sub>y</sub>/3) compared with EA/L of the uncut member.
K<sub>i</sub> is the axial spring of the splice for the model of the structure (for
example, the deflection of a truss).

## Validation

The case of a real project (2L6×6×3/8 A36 with 3 in between the backs, configuration
2L-1, 28 A325 bolts of 5/8 in, N = 421 kN LRFD) gives 34.9 kN per bolt and a ratio of
0.635 on the most loaded group, against 34.8 kN and 0.631 from an independent
finite-element calculation; bearing (108.9 kN) and tearout (73.0 kN) per bolt match.
The CalculiX model of that case gives 33.8 kN on the most loaded bolt (34.8 kN in the
project report), element-average von Mises stresses of about 190 MPa in the angles and 217 MPa
in the plates (222 and 224 MPa in the report) and no plastic strain. Tension of a
single angle reproduces Manual Design Example D.2 (U = 0.869).
