# Quick start

OpenFEMConex designs and checks column base plates with a finite element model
solved in CalculiX, and runs the AISC 360 and ACI 318 checks with the forces
that model gives.

## First calculation

1. **Project › Open** and choose an example from the `examples` folder, for
   instance `dg1_2ed_ej_4_7.ocnx` (Example 4.7 of Design Guide 1).
2. In **Geometry** review the column, plate, anchors, concrete and weld. The 3D
   model updates when each value is confirmed and shows the dimensions of the
   plate, the anchor layout, the distance f and hef (and the number of each anchor when they are
   at coordinates). Above the view: **＋** and **－** zoom in and out, **Fit**
   brings the whole model back, and the isometric, plan, front and side views;
   the **Dimensions** and **Anchor numbers** boxes show or hide them. The report
   includes a plan view with the dimensions.
3. In **Loads** review the cases and tick the combinations to solve.
   **Edit combinations** defines your own combinations with their factors (one
   per case; negative reverses the case) or copies the ASCE 7 ones so that you
   can change them and untick the generated ones.
4. In **Analysis** press the green **Solve** button (in the ribbon or in the
   settings panel, which also holds the CalculiX threads and the mesh). Solve
   runs the analytic checks and the FEM model. CalculiX runs in the background and a
   floating window shows the combination, the stage, every load increment (with
   its iterations and residual), the time and a progress bar; **Cancel** stops
   CalculiX. **Hide** closes it without stopping the analysis (progress stays in
   the status bar and **Progress** opens it again).
5. In **Checks** see the table of results. Selecting a row shows its
   calculation trace with the formula and the clause.
6. In **Report** generate the HTML report (with figures) or export it to PDF or
   Word (editable .docx). **Report › Title block** keeps the project, number,
   client, connection name, engineer, revision and date that head the report.
   After the isometric views come the dimensioned plan and elevation, with
   callouts for every element and its material and arrows to the welds (fillet
   or CJP). Each combination shows first the FEM results, figures and checks,
   then the analytic path; the report ends with the summary by combination, the
   recommendations for what fails, the installation requirements that make the
   assumptions of the analysis valid (grout, nuts, anchor rods, welds) and the
   scope. Every connection type follows that order.

## Several connections

A project can hold several connections: **Project › Add connection** opens a
picker with an isometric view of each type (base plate, through-bolts in
concrete, moment end plate and single-plate shear connection; the splice will
follow). Each connection appears in the tree with its
icon; selecting it switches the ribbon and the panels to its type. **Project ›
New** asks for the type of the first connection.

## Undo, duplicate and templates

**Project › Undo** (Ctrl+Z) and **Redo** (Ctrl+Y) go through the changes of the
whole project: data, loads, units, materials, and connections added or removed. If
the change was in another connection, the window moves to it. Inside a field,
Ctrl+Z first undoes what you are typing. The last 100 changes are kept, until
another project is opened. When you return to the data used in a calculation, its
results are valid again. The mesh and CalculiX settings are not undone, and while a
model is being solved you have to wait or stop it.

**Project › Duplicate connection** copies the selected connection with its data and
loads, and gives it the next number.

**Project › Convert to free joint** copies a steel connection as a free joint, to change
what its type does not let you change. See the topic *Free joint*.

A project can hold **several base plates**, each with its own column, loads,
combinations, anchors, braces and report. Custom materials and sections belong to the
whole project. When you go from one to another, the results that are still valid are
kept. The name is changed in the **Title block**. OpenConex reads only the first base
plate of the file, and earlier versions of OpenFEMConex do not recognise the others.

**Project › Save as template** saves the selected connection, with its loads, to use
it in any project. The templates appear in **My templates**, at the end of the list
of families of **Add connection** and **New**. When you add one, its values take the
units of the project. The added connection is a copy: changing it does not change
the template. The template of a base plate also carries its own materials, sections
and rods; if the project already defines one with the same name and other values, the
one of the project is used and the program says so. The same page shows the folder where they are kept (`.ocnt` files, which
can be copied to another computer) and the **Delete template** button.

## Solve every connection

**Project › All connections** (also **All**, next to **Solve** in Analysis) opens a table
with a row for each connection: type, status, ratio, governing check, combination, method
and how many combinations have a CalculiX model. A double click opens the connection.

**Solve all** calculates them one after another, as **Solve** does in each one. What
changes is what goes to CalculiX:

- The analytic checks are calculated for **every** combination.
- Only the combinations that **govern** go to CalculiX: those that give the largest ratio
  of some analytic check, from the largest, up to the number set above the table (3 when
  it opens). The ticks of **Loads** do not count here.
- A combination that does not govern the analytic checks could govern in the FEM model.
  Raise that number, or tick the combinations and use **Solve**, for more certainty in a
  connection.
- A base plate with free anchors, a cruciform column or rows along the weak axis has no
  analytic path to compare: the ones ticked in **Loads** are solved.
- The curves of each type are calculated as with **Solve**, and can take most of the time.

**Stop** cancels the connection being solved; the ones already solved stay. **Solve all**
goes on later with the ones left. When a connection has an error, its row says so and the
calculation goes on with the others. A solved connection is not repeated until its data
change; if the mesh changed, tick **Solve again the ones that have results**. The window
cannot be edited meanwhile.

Status: **OK** and **Not OK** follow the rule of the verdict; **Incomplete** means that
what was calculated passes but some CalculiX model is missing; **Error**, that it could
not be calculated; **Out of date**, that the data changed afterwards.

**Export to Excel** saves that table and another sheet with every combination. **Generate
reports** writes the report of each solved connection and a page, `reportes.html`, with the
table and a link to each one, in the results folder of the project. Two connections with
the same name share their folder: the program asks to change one. The results are not
saved in the project file; they last while it is open.

## Import loads from Excel

**Project › Excel › Import** reads two kinds of file and shows a preview. Nothing goes
into the project until you press **Add**, and **Undo** removes everything at once.

### Base plates from ETABS or SAP2000

Export the tables to Excel from the program, with their titles and units, in a single
file. These are needed:

- **SAP2000**: Joint Coordinates, Joint Restraint Assignments, Joint Reactions, Load Case
  Definitions, Connectivity - Frame, Frame Section Assignments, Frame Local Axes
  Assignments and Frame Section Properties 01 - General.
- **ETABS**: Point Object Connectivity, Joint Assignments - Restraints, Joint Reactions,
  Column Object Connectivity, Frame Assignments (Section Properties, Local Axes and
  Summary), Frame Section Property Definitions, Load Pattern Definitions and Load Case
  Definitions.
- In both: **Base Reactions**, to compare the sum of reactions, and the definitions of the
  combinations if you are going to import combinations.

The bases with the same column and the same support (fixed or pinned) make **a single
connection**, with the loads of all of them. The combinations are formed joint by joint:
the loads of two joints are never added. **Split the groups** gives a connection for each
base.

- **Loads**: the load cases, from which the program forms the ASCE 7 combinations, or the
  combinations of the model, already factored. With seismic cases, write S<sub>DS</sub>. A
  response spectrum goes in as an E case. A case with a few steps (directions and
  eccentricities) goes in with a case for each step. An envelope gives its largest and its
  smallest axial force, each with the largest shears and moments, because its values do not
  happen together: it is on the safe side.
- **Signs**: the load on the plate is the opposite of the reaction. A positive P is
  compression; V and M go along the depth of the column and those of the weak axis across
  it, following the rotation of its local axes. The torsion is not imported and a note says
  so.
- **Model base**: the plate, the concrete, the anchors and the welds are copied from a base
  plate of the project, a template or the initial data. **Fit the plate and the anchors**
  keeps the distances to the faces of the column. It is a starting point: check each
  connection.
- **Keep only the combinations that can govern** leaves out of a group each combination for
  which there are others with equal or larger shears and moments, one with more axial force
  and another with less. The values are compared without sign, because the plate is
  symmetric; with free anchor positions none is left out.

The table below compares, case by case, the **sum of the reactions** of the supports with
the total reaction of the model. When they differ, some supports are missing in the
tables, such as springs.

### Simple shear connections from ETABS or SAP2000

Each beam end with its moment M3 released is a simple shear connection. It needs:

- **SAP2000**: Joint Coordinates, Connectivity - Frame, Frame Section Assignments, Frame
  Section Properties 01 - General, Frame Local Axes Assignments, Frame Release Assignments,
  Load Case Definitions and **Element Forces - Frames**.
- **ETABS**: Point, Beam and Column Object Connectivity, Frame Assignments (Section Properties,
  Local Axes and Releases), Frame Section Property Definitions, Load Pattern Definitions, Load
  Case Definitions and **Element Forces - Beams**.

If the file also has the reactions, **What to import** chooses between the base plates and the
beams.

- **Ends**: without the table of releases, those without moment in every case are taken. The ends
  with moment, the cantilevers and the beams steeper than 1:12 are left out.
- **Support**: the column where the beam arrives, on its flange or its web according to the
  rotation of its local axes, or the beam that crosses, even if the model does not divide it at
  that point. The preview says when the beam arrives skewed.
- **Forces**: V is the reaction, positive when the beam presses down on its support; a positive P
  is compression. A spectrum comes in as two E cases, with the axial force in compression and in
  tension. For an envelope, the largest and the smallest axial forces go with both extreme
  shears.
- **Groups**: the ends with the same beam, the same support and the same side are a single
  connection, with the combinations formed end by end. The span is that of the end with the
  largest shear.
- **Model connection**: gives the type, the plate or the angles, the bolts and the welds. **Fit
  the bolts and the cope** changes the rows of bolts with the depth of the beam and copes the
  one that arrives at another beam, with flush tops. It is a starting point: each connection has
  to be reviewed.

The table below shows the forces read for each case, to compare them with the program. In each
beam, the change of moment from one end to the other is the area of its shears: if they do not
match, stations are missing or the values of the table were changed.

### Excel template for any type

**Project › Excel › Template** writes a file with a sheet for each connection type and the
columns of its loads, with those the project already has if you want. Each row is a case:

- **Connection**: if the project already has the name, its loads change; if not, it is added.
- **Location** (optional): for a connection that repeats in several joints or axes. The
  combinations are formed in each location.
- **Copy from** (optional): connection of the project or template that gives a new one its
  geometry. Empty: the initial data of the type.
- **Type**: D, L, Lr, S, R, W, WT or E for a service case; LRFD or ASD for forces that
  already are those of a combination.

In the sheet of the free joints, the column **Member** says which member the forces belong
to; each case is repeated in a row for each member.

The yellow row has the units and can be changed. The signs of each force are written in
each sheet. Save the file and read it with **Import**.

## DXF drawings

**Project › Drawings › DXF** writes the detail drawings of one connection or of all of
them, for the drafter to prepare the shop drawing. They do not replace it: they have no
erection marks or bolt lengths, and the engineer in charge reviews them.

![Drawing of a base plate](img/en/planos_dxf.png)

Each connection goes to a `.dxf` file (AutoCAD 2013 or later, or any program that reads DXF)
and, if wanted, all the sheets also go to `planos.pdf`, at full size:

- **First sheet**: elevation, side view, plan and isometric, with the main dimensions, the
  shapes, the bolts and the weld symbols.
- **Next sheets**: each plate on its own, with its holes dimensioned and its quantity; the bill
  of materials with weights, and the notes.

The drawing comes from the same pieces as the 3D view, so it changes with the data. The model
is in millimetres at full size, and each view has its viewport to scale on the sheet.

- **Dimensions and sheets**: millimetres on A3, or inches on ANSI B. At first, as the units of
  the project. In inches, what is not a fraction of 1/16 is written with decimals.
- **First sheet**: the others follow in order (S-501, S-502…).
- The title block takes the project, number, client, engineer, revision and date from the
  identification; what is missing shows "-".

**TBD** marks what the project does not have: for example, the projection of the anchor rods,
the pedestal, or a weld that the calculation took with the minimum size because none was
given. At the end, the window lists those data for each connection.

In the connections with a gusset, the elevation gives the angle of each brace or member and its
work point; the notes say how far from that point the piece starts, and the detail of the gusset
dimensions the holes along each brace. In the connections to concrete, the reinforcement shown is
the one that the design assumes: the whole reinforcement is on the concrete drawings.

W shapes are drawn without the fillets between web and flange; the members at a truss support, as
boxes, and the reduced beam section (RBS) and the bends, with sharp corners. The brace of the
bottom flange of a beam over a column is not in the drawing. The notes on the sheet say so.

## Pieces in STEP

**Project › Drawings › STEP** writes the pieces of one connection or of all of them as solids, to
open them in another CAD program (AutoCAD, SolidWorks, Inventor, FreeCAD…). Each connection goes to
a `.step` file, in millimetres, with these pieces:

- The **shapes**, with the name of the member and its section, and the **plates** and angles with
  the same mark as in the drawings: `P1 Base plate`, `L1 Angle…`. Equal pieces have a number.
- The **bolts and anchor rods**, with their diameter and grade, as in the 3D view.
- The **holes** of the bolts in all the steel that they cross, with their diameter and slots. When
  the project does not have the size of the hole, it has that of the bolt, and the window says so
  at the end.
- The **concrete and grout**, with the void of what is embedded.

Free joints are written too. After writing each file, the program reads it again and checks that it
has the same pieces with the same volume; if not, it says so and does not keep the file.

The welds and the reinforcement of the concrete are not included. The shapes are those of the 3D
view: W shapes without the fillets between web and flange, and the members at a truss support, as
boxes. The length of the bolts is that of the view, not the one to order.

## Units

The units are chosen in **Project › Display units** and apply everywhere:
forms, tables, dimensions, reports and Word. Every length is in mm (SI and MKS
systems) or in inches (US), the plate and pedestal sizes too. Changing the system
rewrites the values of the project in the new units. A number typed without a
unit is taken in the project units; it can also be typed with its unit
(`22 in`, `560 mm`, `3/4 in`).

## The window

- **Ribbon** on top: one tab per stage, in working order.
- **Project** on the left: a tree that also works for navigation.
- **3D view** in the centre: model, mesh or results.
- **Properties** on the right: the data of the selected item.
- **Results** at the bottom: solver log and table of checks.

The status bar says whether the data are valid, whether the results are out of
date after a change, and which check governs.

## Help with F1

With the cursor in a field of Properties, **F1** opens this help at the section
that explains that field and how the program calculates it: for example, in the
hole type of the shear connection it opens the rule of Table 10-9. Outside a field,
F1 opens the topic of the connection type being edited. It works in every field of
every connection: if the field has a section that explains its calculation, it
opens that one; otherwise the subsection of its page in the data section of the
topic, with a table of what each field is and where the program uses it.

## Data and units

Type every value with its unit: `22 in`, `560 mm`, `376 kip`, `4 ksi`. A bare
number is read in the project units. The units used to show results are chosen
in **Project › Display units**.

Results are saved next to the project, in the `<name>_fem` folder. A
combination that did not change is not solved again.

## Language and theme

**Project › Appearance** sets the language (Spanish or English) and the light
or dark theme. The language applies when the window restarts.

## Updates

Once a day, when it opens, the program asks GitHub which versions are published. If there
is a newer one for your system, a window shows the notes of every version after yours.
Without internet it says nothing and opens as usual.

**Help › Check for updates** does the same query whenever you want and always answers. In
that window:

- **Download** asks where to save the file and downloads it while you keep working. At the
  end it checks that the size and the SHA-256 digest are the published ones; if they do not
  match, it deletes the file. Nothing is downloaded without pressing this button.
- **Skip this version** stops announcing it when the program opens.
- **Check once a day when the program opens** turns the automatic query off or on.

The program does not replace itself: close the one that is open, unpack the file and run
the one in the new folder. Projects, templates and preferences are kept, because they are
not in the folder of the program.

A version may be published a few hours before its files; meanwhile the window says so. The
query carries only the number of the installed version, with no data of the project or the
user; as with any page, GitHub sees the IP address.
