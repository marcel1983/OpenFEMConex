# OpenFEMConex

**English** · [Español](README.md)

Open-source desktop application for steel connection design with finite
elements. It currently handles **column base plates with anchor rods**: it builds
the model, solves it with [CalculiX](http://www.calculix.de/) and checks every
component per **AISC 360**, **AISC Design Guide 1** and **ACI 318 Chapter 17**,
with the forces from the model.

Free software under [AGPL-3.0-or-later](LICENSE).

**OpenFEMConex and OpenConex.** [OpenConex](https://github.com/marcel1983/openconex)
designs connections with the calculation methods of the AISC manuals and design
guides; OpenFEMConex solves the same base plate with a finite element model,
uses the same `.ocnx` project file and takes the shape catalog and materials
from OpenConex.

[Download](#download) · [Get involved](#get-involved) ·
[Report a problem](https://github.com/marcel1983/openfemconex/issues/new/choose)

![Checking a base plate](docs/img/gui_en_oscuro.png)

## What it does

- **Component-based FEM model.** Column, plate and stiffeners as elastic-plastic
  steel solids; concrete with tension-free contact and friction; anchors as
  tension-only springs tied to the washer; shear lug as a bearing spring.
- **Geometry.** AISC W, M, S, HP, rectangular, square and round HSS and Pipe;
  anchors in rows or at coordinates; welded plate washers; stiffeners (W shapes
  and tubes); shear lug; pedestal with reinforcement, 90° or 180° hooks and U
  hairpins; column inclined up to 30° in each plane (x-z, y-z), with the loads in
  the column axes.
- **Braces at the base plate (in development).** Up to four braces (slotted HSS or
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

- **Through-bolts in concrete (in progress).** Beam end plate connected to a new
  wall or column with unbonded through-bolts and a continuous back plate:
  analytic checks of the plate (Design Guides 16 and 4), of the concrete
  (bearing §22.8, punching §22.6, bursting, strut-and-tie Ch. 23, flexure and
  axial force of the wall or column) and of the shear by friction or with grout;
  one beam or two opposite beams on the same bolts. For now in the
  interface with analytic checks, a CalculiX model of the end plate and report.
- **Single-plate shear connection (in progress).** Conventional or extended
  single plate to a column flange or web or to a girder web with the beam coped:
  bolt group by the instantaneous center, plate, weld, coped beam and axial load
  (OpenConex engine, AISC Manual Parts 9, 10 and 12), configuration limits,
  support geometry, bolt layout and the required rotation, with an optional drift
  check. Interface, analytic checks, CalculiX model (plate, beam and bolts with
  the Part 7 law), report and help (F1 in each field opens its section) and a
  moment-rotation curve that is always computed (available rotation and stiffness
  of a simple connection). Also the shear end plate (with a CalculiX model: contact
  with the support and bolts in shear and tension, and its moment-rotation curve), the
  bolted double angle (also with its CalculiX model and curve), the unstiffened and stiffened seats and the skewed bent plates
  (analytic checks, 3D view and help).
  Example `examples/corte_simple.ocnx`.
- **Moment end plate (in progress).** Beam to column flange with a flush or
  extended plate (4E, 4ES, 8ES and multiple row): yield lines and bolts with
  prying (Design Guides 16 and 4), column side (flange bending, web, panel zone,
  continuity and doubler plates) and AISC 358-22 prequalified seismic design.
  Interface, 3D view, analytic checks, CalculiX model (plate,
  stiffeners, bolts and the whole column with its continuity and doubler plates), moment-rotation curve with the
  FR, PR or simple classification (AISC 360 §B3.4), report and help.
- **Beam and column splices.** Bolted splices with splice plates:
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
- **Truss support on an HSS or W column.** Truss welded to a plate bolted to another
  plate welded to the HSS column, with triangular stiffeners between the bolt rows, or
  bolted directly to the flange of a W column (web local yielding and crippling, §J10). Everything is
  editable: catalogue sections for each member (chords, diagonal and vertical, each
  optional), plates, bolts, stiffeners and column; the loads give the six end forces
  of each member. OpenConex engine (AISC 360-22 Chapters J and K, Manual Parts 7, 9
  and 13), bolt layout, CalculiX model (column, plates in contact, stiffeners, bolts
  and members) with its checks, 3D view, report and help. Example
  `examples/apoyo_armadura.ocnx` (two supports on an HSS and one on a W).
- **Splice of single and double angles.** Two lengths of an L or of a 2L back to back
  (chords, diagonals, braces) joined with splice plates on one or both legs, a central
  plate in double shear with fillers or nested splice angles, all bolted (six
  configurations). Everything editable, with members of different thickness; the
  loads are N, V and M of the member at the joint, split between the legs with the
  elastic distribution of the section. OpenConex engine (AISC 360-22 Chapters D, H and
  J, Manual Parts 7 and 9), bolt layout, CalculiX model (angles, splice plates or
  angles, and bolts with the Part 7 law) with its checks, optional force-elongation
  curve (force reached and axial spring of the splice), 3D view, report and help.
  Example `examples/empalmes_angulares.ocnx`.
- **Splice of round, rectangular and square HSS** (beams and columns). Six
  configurations: round bolted flange, rectangular flanges with bolts on two or on four
  sides, direct CJP or PJP groove weld, butt plate between the tubes (with a change of
  section) and slotted through plate, single or in a cross. Everything editable; every
  configuration takes N in tension and compression, both shears, the torsion and both
  moments. OpenConex engine (AISC 360-22 Chapters D to K, Manual Parts 7 and 9 and AISC
  Design Guide 24), bolt and weld layout, CalculiX model of the flanges and of the butt
  plate (tubes, plates with contact, bolts and welds), moment-rotation curve (beams
  always, columns optional), AISC 341-22 §D2.5 and §E3.6g for columns, 3D view, report
  (FEM first) and help. Optional stiffeners (ribs) in R-1, C-1, C-2 and P-1 and in the W
  splice with 4ES/8ES plates and the W column butt plate (Design Guide 39). Examples `examples/empalmes_hss.ocnx`
  and `examples/empalmes_atiezadores.ocnx`.
- **Column supported on a beam** (W or HSS column on the top flange of a W beam). Four
  configurations: base plate bolted to the flange, with bearing stiffeners, column
  welded to the flange and column above and below the beam. Column in either
  orientation, offset, milled end, beam bracing and torsional restraints editable.
  OpenConex engine (AISC 360-22 §J10 and Chapter J, Manual Parts 7 and 9, Design Guides
  9 and 13): weld, bolts with prying on the plate and the flange, beam web (§J10.1 to
  §J10.5), stiffeners and beam torsion; bolt layout; CalculiX model for W and rectangular
  HSS columns (beam, stiffeners, plate with contact, bolts and weld) and optional
  moment-rotation curve; column inclined up to 30° per axis (skewed fillet); 3D view,
  report (FEM first) and help. Example
  `examples/columna_sobre_viga.ocnx`.
- **Several connections per project.** **Project › Add connection** opens a
  picker with an isometric view of each type; each connection has its own data,
  loads, checks and report, and the ribbon follows its type.
- **Editions.** Current codes (AISC 360-22, ACI 318-19) or those of DG1 2nd ed.
  (AISC 360-05, ACI 318-08) to reproduce its examples.
- **Report** in HTML or PDF with figures of geometry, stresses, plastic strain,
  displacements, contact pressure and forces per anchor.
- **Interface** with a ribbon by stage, 3D view, built-in help, Spanish and
  English, light and dark themes. It also runs from the command line.

## Validation

The examples of Design Guide 1 are reproduced by the automatic tests. Some FEM
results:

| Example | Guide | OpenFEMConex |
|---|---|---|
| DG1 2nd ed. 4.7, large moment: anchor tension | 76.0 kips | 76.7 kips |
| DG1 2nd ed. 4.5, uplift: force per anchor | 17.5 kips | 17.5 kips |
| DG1 2nd ed. 4.11, anchor with welded washer | 46.7 > 25.1 ksi | 46.7 > 25.1 ksi |

Details (in Spanish) in [docs/validacion.md](docs/validacion.md) and
[docs/verificaciones.md](docs/verificaciones.md).

## Download

Download the latest version from
[GitHub Releases](https://github.com/marcel1983/openfemconex/releases/latest),
under *Assets*. Python and CalculiX are included; nothing else to install.

- **Windows:** `openfemconex-vX.Y.Z-windows-x64.zip`. Unzip the whole folder and run
  `openfemconex.exe`.
- **Linux:** `openfemconex-vX.Y.Z-linux-x86_64.tar.gz`. Unpack it and run
  `openfemconex/openfemconex`.
- **macOS (Apple Silicon):** `openfemconex-vX.Y.Z-macos-arm64.zip`, which holds
  `OpenFEMConex.app`.

The executables are not code-signed. On Windows, if SmartScreen appears, choose
*More info › Run anyway*; on macOS, right-click the app › *Open* the first time.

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

Projects are OpenConex `.ocnx` files; the `examples` folder has the guide
examples and cases with stiffeners, a reinforced pedestal and a shear lug. The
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
