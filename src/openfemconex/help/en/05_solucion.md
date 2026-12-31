# Solution with CalculiX

This section describes what the program does between **Solve** and the results,
and which parameters it sets on its own.

## Solution flow

For every ticked combination:

1. **Pre-check.** The plastic usage of the modelled column is estimated (axial,
   bending and shear with their plastic capacities). Above 1.5 a warning says it
   may not converge; above 2.0 the combination is not solved. A warning is also
   given for shear without compression (no friction).
2. **Mesh.** Built once for all the combinations (see *Automatic mesh*).
3. **Input file.** `NAME.inp` is written in the `*_fem` folder next to the
   project.
4. **Reuse.** If a solution exists and the `.inp` did not change (same data,
   mesh and loads), the saved results are read without solving again.
5. **CalculiX.** `ccx` runs with half of the machine cores (changed in Analysis ›
   Settings). The progress window reads the `.sta` file (increments) and the
   `.cvg` file (iterations and residual). If CalculiX finds distorted elements
   (*nonpositive jacobian*) it is stopped at once.
6. **Retry.** If it did not converge, it is solved again with the softened anchor
   law (see below) and the attempt that got further is kept.
7. **Reading.** Anchor and concrete reactions come from the `.dat`; displacements,
   stresses, PEEQ and contact pressure from the `.frd`. The forces per anchor,
   the weld forces per unit length, the compression resultant and the
   equilibrium error are computed. The `.json` and the `.vtu` for the viewer are
   written.
8. **AISC and ACI checks** with those demands, and recommendations for the ones
   that do not pass.

## Nonlinear analysis

| Parameter | Value |
|---|---|
| Type | Static (`*STATIC`), nonlinear in material and contact; small displacements (no NLGEOM) |
| Method | CalculiX full Newton-Raphson with automatic incrementation |
| Steps | 1: axial compression alone; 2: moments and shears. Without compression, a single step with everything |
| Step 1 | A single increment (1.0) |
| Step 2 (or single) | Initial increment 0.05, largest 0.2, smallest 1·10⁻⁶ (0.02 when the column is at its limit), up to 200 increments |
| Convergence criteria | CalculiX defaults (`*CONTROLS` unchanged) |
| Partial result | If a step does not finish, the last converged increment and the share of load reached are reported |

Applying the compression first makes the whole plate bear and lets the contact
zone shrink gradually with the moment, instead of having to find it in the
first increment.

## Materials

| Part | Law |
|---|---|
| Column, plate, stiffeners | Elastic-plastic with isotropic hardening (`*PLASTIC`). Default bilinear: yield at Fy and slope E/1000 up to εp = 0.15. Changed per steel in Materials |
| Concrete with grout | Linear elastic, Ec = 4700 √f'c, ν = 0.2 |
| Elements | C3D8I hexahedra (incompatible modes, good in bending with few layers) |

## Plate-concrete contact

- Surface to surface (`*CONTACT PAIR`), plate on concrete.
- Linear pressure-overclosure: stiffness K = 10·Ec / 25 mm and residual tension
  σ∞ = 0.05 MPa (the plate can lift off).
- Friction μ (the project one) only with shear and without welded washers;
  stick stiffness K/10. Without shear the contact is frictionless (symmetric
  system, faster convergence).

## Anchors

- Each anchor is a reference node that follows the area-weighted mean of the
  plate nodes under the washer (`*EQUATION`), tied to the ground by springs
  (`SPRING2`).
- **Axial:** tabulated tension-only law, stiffness E·A/L with L = hef + grout +
  tp. In compression 1/1000 of it (with leveling nuts, the same).
- **Softened law (retry):** the stiffness changes in steps of 10 within ±0.005 mm
  around zero, so that Newton does not chatter when an anchor starts to work.
- **Lateral:** only with welded washers (otherwise shear goes by friction): rod
  bending fixed at both ends over grout + tp/2, 12·E·I/L³, between the plate
  bottom and the concrete next to the rod.

## Bolt holes

In every bolted connection the plates, angles, gussets and shapes have the holes of their bolts, with
the diameter of the standard hole (Table J3.3). In the grid meshes each hole is a polygon with eight
sides or more, with the real width at the net section.

- The bolt **does not stiffen the plate**: it follows the mean motion of the steel under its head,
  within 0.8 diameters of its axis, through the whole thickness (`*EQUATION`). That zone takes the
  force of the bolt and deforms.
- Next to the hole the stress is higher than away from it, because the force goes around the opening
  and enters through the zone of the head. A little plastic strain there is normal.
- The model does not include the contact of the shank with the edge or the rupture of the steel.
  Bearing, tearout, net section and block shear are checked with the formulas (§J3.11, §D2, §J4).

## Shear lug and loads

- The lug is a bearing spring between plate and concrete, stiffness Ec × width,
  in the direction of the shear it resists. Both ends sit at the depth of the
  centre of bearing, e = grout + h/2 (DG1), and each is the reference node of a
  rigid body (`*RIGID BODY`): one with the plate nodes over the lug and one with the
  concrete nodes in front of its embedded part. The plate thus takes the shear with
  its couple V·e, as in the DG1 local plate bending, and the concrete takes it at
  depth. With uplift, that couple tilts the plate onto one edge and friction there
  takes a small share of the shear.
- The loads act on a reference node tied to the column top as a rigid body
  (`*RIGID BODY`). The moments are corrected for the shear lever arm: M top =
  M base ∓ V·Lc, so that the given values act at the base.

## Automatic settings

| Item | Automatic value |
|---|---|
| Modelled column length Lc | 2.5 × the largest section dimension |
| Concrete block | The pedestal when given; otherwise the plate scaled to the project A2/A1 (at most 4). Depth = its largest dimension. Fixed base |
| Fine mesh size | The thinner of the column wall and tp, at least 8 mm |
| Next to walls and stiffeners | At most 1.5 × their thickness (avoids distorted elements) |
| Coarse size | 3 × the fine one; along the column, 2 × the fine one growing upwards |
| Layers | 4 through the plate; 10 in the concrete |
| Fast mesh | Fine × 2 (at least 15 mm), 3 plate layers, 8 in the concrete; the first column level is kept. It refines itself if distorted elements come out |
| CalculiX threads | Half of the cores (at most, per analysis) |
| Simultaneous analyses | Automatic: half of the processors, limited by the free memory |
| ccx executable | The given one, `$OPENFEMCONEX_CCX`, the system `ccx` or the copy bundled with the installer |
| Weld | The project fillet or the minimum of Table J2.4; CJP when ticked |
| Friction | Project μ (0.55 on grout, 0.7 on concrete per DG1) |

## Simultaneous analyses

Each combination (and the moment-rotation curve of the connections that have
one) is an independent model, so OpenFEMConex runs several CalculiX processes
at once. This pays off more than giving many threads to one analysis: the
SPOOLES solver of CalculiX hardly speeds up with more threads.

| DG1 example 4.7 (94,545 equations, 4 processors) | Time |
|---|---|
| One combination, 1 thread | 192 s |
| One combination, 2 threads | 162 s |
| One combination, 4 threads | 164 s |
| Two combinations one after the other, 4 threads | 311 s |
| Two combinations at once, 2 threads each | 162 s |

- **Simultaneous analyses**: CalculiX processes at once. *Automatic* uses half
  of the logical processors (two threads per analysis), no more than the
  combinations and no more than one per 1 GB of free memory. With **1** they
  are solved one after the other, as before.
- Each analysis gets **at least 2 threads**: never more analyses run than half
  the logical processors, even when a larger number is asked for.
- **CalculiX threads**: the most threads of each analysis (at least 2); the
  processors are shared among the analyses running at once.
- The progress window shows every analysis going on, each line with the name
  of its combination. **Cancel** stops them all.
- Each analysis uses its own memory (about 0.5 GB with the normal mesh of
  example 4.7). If the computer runs out of memory, lower the number.

## Equation solver

In every iteration CalculiX builds and solves a system of linear equations; in
large models that is nearly all the time. **Analysis → Settings → Equation
solver** chooses what solves it:

- **SPOOLES** (default): the usual CalculiX solver. It uses **a single thread**
  even when given more, which is why running combinations in parallel pays off.
- **PaStiX (multithreaded)**: uses the threads of each analysis. It comes with
  the installers that include it; otherwise the option is disabled.

Both give **the same results** (same iterations and the same values in the
.dat). Times measured on 2026-12-03 (the same development version of CalculiX for both, 4 threads):

| Model | Equations | SPOOLES | PaStiX |
|---|---|---|---|
| Base plate DG1 4.7 (LRFD-2) | 94,545 | 104 s | 101 s |
| End plate (LRFD-1) | 393,039 | 540 s | 419 s |
| Simple shear (LRFD-1) | 183,846 | 36 s | 42 s |

PaStiX wins on large models and on computers with several performance cores;
on small models or laptops with 2 performance cores it is even. It uses more
memory (about 0.85 GB against 0.4 GB in example 4.7).

If PaStiX fails (it crashes, runs out of memory or its refinement does not
converge), the analysis is repeated with SPOOLES on its own and the progress
window says so; the PaStiX log stays in the *.pastix.log* file.

Details of the included build: PaStiX 6.4 with Scotch and an OpenBLAS **without
threads of its own** (with a threaded one the threads of PaStiX and of OpenBLAS
get in each other's way, up to 80 times slower), and a fix to the CalculiX
bridge to PaStiX, which made a new PaStiX instance on every iteration without
freeing the previous one (about 300 MB per iteration, until memory ran out).
Everything is free software compatible with the CalculiX license.

## Files left behind

In the `*_fem` folder, per combination: `.inp` (input), `.sta` and `.cvg`
(progress), `.dat` (reactions), `.frd` (full results, opens in CalculiX
GraphiX), `.json` (summary) and `.vtu` (for ParaView), plus the report and its
figures.
