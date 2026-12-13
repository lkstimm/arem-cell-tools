---
name: printed-mechanism
description: Use when the project owner wants a small printed mechanism around a bought actuator designed and put on the print bed fast, often overnight. Covers grippers, servo joints, pan/tilt heads, linkages, cranks and geared couplings, e.g. "kleinster Greifer mit dem Feetech", "Servo als Struktur", "über Nacht drucken", "parallel gripper", "Mechanismus", "Kinematik". The run goes idea → kinematics → part model → stroke and assembly checks → form pass with branding → PDM baselines in the artifact → Bambu plate → asks for go. It runs inside the engineering-harness rules and never replaces them.
---

# Printed mechanism: idea to print bed in one night

**Every revision** · Follow the [mandatory fastener review](../engineering-harness/references/fastener-review.md). Run the review in the required mechanism pose and the complete service pose. Include pins, sleeves, the servo flange and any cable or cover fitted later. Missing evidence or findings block even a draft plate.

The reference run is the OBX-G-100 mini parallel gripper (10–11 Dec 2026). Lukas called the result "ultra gut". It took about 8 hours from "Was wäre der kleinste funktionale Greifer" to a checked v0.4 with PDM baselines. Its full source is in `${CLAUDE_PLUGIN_ROOT}/templates/servo-mechanism/`. Start every new mechanism from those files, not from an empty page.

All engineering-harness rules apply: form pass, every fastener has a pair, tool access, retention, documents follow the model, no G2 for Claude's own work, require the print operator’s authorization before printing. This skill adds the order of work and the tricks that made the mechanism loop fast.

## 0. Read the brief like an engineer (5 minutes)

- Name the **measurement goal** behind the wish. "Kontaktkraft aus Servostrom" means stiffness and low friction come before compactness. Then backlash, play and friction in the drive train are the enemy, and every bearing point is a design decision.
- **The actuator is structure.** Take the real STEP of the bought part, such as the STS3215 from the SO-ARM100 repo. Measure from it, never from memory: case, horn faces, horn screw circle and connector exit. Write the numbers into the parameter block with source `cad`.
- Ask one AskUserQuestion round, and only for what changes the architecture: kinematic type (parallel, angular or scissor), symmetric or single jaw, bearings printed or bought, and interfaces that must keep working (arm flange, LCD, ESP). Defaults if nobody answers: parallel, symmetric with a gear coupling, joints printed only, and the existing arm flange pattern (6 × M4 on PCD 49).
- Before you draw, give the project owner a sketch render and five lines explaining the direction so they can revise it before detailed CAD.

## 1. Kinematics first, as numbers

- Use one parameter module (`mg.py` pattern): pivots (A1 servo axis, A2 body pin), coupler points, link length L, layer stack (TOP, BOT, MID with 0.4 mm axial gaps), gear module/teeth/face, and pin, hole and clearance values. Every value carries a comment with its source.
- A parallelogram per jaw gives pure translation. Couple both jaws with a gear pair on the actuator axis: m1.25, z20, face 7, **backlash 0.25 for FDM**. Two driven horns (output plus idler) give a stiff double-shear joint at the servo.
- Write down the force law before modelling, so the current-to-force calibration has a model: F_jaw = τ / (L · cos θ). Give the stroke as angle → gap; the reference is 0° closed, −40° open, gap about 36 mm.
- Watch the torque budget. Printed gear teeth are the weakest link. Write a torque limit (about 30 % of stall for PETG m1.25) into the findings until a test proves more.

## 2. Part model (build123d + shapely + manifold)

- Draw outlines in 2D with shapely (`buffer(+r).buffer(-r)` = fillets) and extrude with build123d. Use OCC only for exact functional features.
- Keep one function per part and one `assembly(theta)` that places everything at any stroke angle. The checks, renders and GLB baselines all call it.
- Cut functional features exactly and late: bores, gear teeth, horn screw circles, flange plane, screw insertion paths, hex-key channels, cap pockets.
- **Pins:** a Ø6 head pin with a press cap. The running hole is 6.25 and the fixed hole is 6.1. Use one pin length for all joints. Where a cap would hang over a gear rim, sink a pocket into the hub (Ø9.8) so the cap sits fully on the plate. Lukas: "nicht 3/4 in der Luft".
- **Flange screws:** use every hole of the interface. Lukas: "Die Bohrungen sollen in Benutzung sein". Give each hole an insertion bore for the screw head (Ø8.5) and a straight Ø4 key channel through the body for the hex key (Inbus 3). Relieve the body around them. It does not need "unendlich viel Material".
- **Robot interface = quick change (Lukas 11 Dec: "nicht den Greifer voll demontieren, nur um ihn vom Roboter abzubauen"):** a separate flange adapter stays on the arm (arm screws countersunk, tightened before the gripper goes on). The gripper slides over its spigot (Ø38, 0.2 clearance, key rib = repeatable orientation, face contact) and is held by 4 radial M3 into nuts pressed into the spigot from inside (EG-70 pattern). Check the radial screws' insertion path and key line against the complete gripper at both stroke ends.
- **Body form:** members along the load path, with I-beam chords and webs, a bulkhead and a hollow neck that doubles as the cable channel. Add pockets in the flange between the screws. Show the mass (cm³) before and after.

## 3. Form pass and branding (harness rule, the fast way)

- Use `scripts/form_round.py`. Take the outer form only, slice it into a voxel grid (pitch 0.3, float32 EDT, so there is no OOM at 0.25), then close (r 3), open (r 1.5), blur and run marching cubes. Then **re-cut the exact functional features with manifold**, one tool solid at a time.
- **Never smooth the mesh afterwards (Taubin and the like).** It broke watertightness: volume went to 0 and nothing downstream worked. If voxel ridges show, use a finer pitch or smooth in the distance field.
- **Text through manifold, not OCC:** matplotlib `TextPath` → `CrossSection(fillrule=EvenOdd)` → extrude → place. OCC text compounds are not watertight. The wordmark is "The Tech / Storyteller" with the lime bar under "Tech", 0.6 deboss. The part id is also debossed (e.g. "OBX-G-101 E").
- Run `form_check.py` with `form_allow.json`, where every allowed zone has a reason. FAIL blocks the print bed.

## 4. Checks: the whole stroke, the hardware and the hands

Use the `check4.py` pattern, run on full-resolution meshes:
- collisions of every part pair, pins included, at 0…max stroke in 2° steps
- gear overlap = 0 at the worst servo position (pocket clearance ± `SV_CL_Y`)
- **hardware as solids**: screws with head and shank, and the **insertion path** (head Ø + 0.4 from outside to the seat) for every screw
- **tool lines**: a Ø3.2 test rod for the 3 mm hex key along every screw axis, from outside to the head. Test both against the bare body in assembly order (the body goes onto the arm first, then the servo, then the cap).
- watertight + volume per printed part
- cross sections through every bearing, gear mesh and flange (`sections.py`). Look at each one.

"Passt" or "frei" only with this output.

## 5. Show it, early and often

- After each round, make a 4-view render (`rend4.py`, light grey body, lime parts, captions in German that name the change) and share it promptly with the project owner.
- If his markup (red circles) is not clear, **ask in one line what he means before building**. 06:13 was misread, he answered "Ne…" and a round was lost.

## Final QA gate before EVERY print plate (Lukas 11 Dec: "Wir machen immer final QA: clearance, tolerance chains, everything properly defined in assembly")

`scripts/final_qa.py spec.json`, with one verdict. FAIL means no plate is built, not even a draft. The spec contains:
1. **Clearance matrix** over every mechanism state (zu / mitte / offen), all parts and hardware (screws, nuts, pins with caps). Any pair under 0.3 mm that is not a **declared contact** with a reason is a FAIL. A declared interference (crush pads, ribs, press fits) carries its allowed overlap in mm³. A collision check alone is not enough: a 0.0 mm gap passed it.
2. **Fits table** (diametral clearance per fit, nominal) inside its band. Name the print orientation of every bore: horizontal bores get a flat-top teardrop, or they come out 0.1–0.2 small at the top.
3. **Tolerance chains** (`tolerance_stack.py`) for every function that can bind or rattle: gear centre distance → backlash (no binding in the worst case), axial gaps, fits, screw engagement, jaw gap. **Measure the nominal on the model** (rotate the gear until contact) and never take it from a parameter name. "backlash 0.25" was per gear, 0.52 total.
4. **Retention / fully defined** (`retention_check.py`, ground = the part that stays on the robot): every cluster is held in 26 directions, and only the intended joint motion remains.
5. Then the **G-code check** of the sliced plate (`scripts/gcode_preview.py`): top view and side view with supports in red, plus slices. Look at every panel: supports in bores or threads, brims into neighbours, which faces stand on support. Bambu "gcode path conflict" between two objects usually means the supports of one run into the other, so restrict them (`support_on_build_plate_only`) or add space.

## Visual QA every couple of steps (Lukas 11 Dec: "much more visual QA, image based, every couple steps")

Every 2–3 tool steps that change geometry, layout or print settings must end in a picture that Claude **looks at with Read before going on**, and shares with the project owner when it changes something:
- after each geometry change: a render of the changed parts plus a section through every new interface (cross sections show seats, teardrops and wall thickness)
- after each QA run: a picture of every finding (crop or section at the spot)
- after each layout or slice: `gcode_preview.py`, the real nozzle paths, not the STL
- before asking for go: the plate picture with time and grams

Numbers do not see a support platform under the part, a horizontal bore or a cap floating in the air. Pictures do. If you have not looked at a picture of it, do not call it done.

## Lessons from the first real print (OBX-G-100 v0.5, 11 Dec 2026) - hard rules

Lukas's verdict: the flange/body fit was "unheimlich toll" and the finish was "toll". Five things failed in the hand:
1. **Fits are AS PRINTED, never nominal.** Vertical holes come out about 0.15–0.25 small, horizontal holes about 0.25 small at the top (teardrop about 0.1), vertical pins about 0.1 thick. `final_qa.py` refuses a fit without `hole_orient` / `shaft_orient`. Before the first part with new fits, print a **fit coupon** (pin + hole per orientation, about 15 min) and enter the measured offsets as `print_offsets`.
2. **Load-bearing pins are never printed standing.** The layers then lie in the shear plane, and the pins broke during assembly. Use bought steel dowels (ISO 8734 / ISO 2338) or print them lying down with a D-flat. Size against the **assembly loads** (pressing, caps, hammering) as well as the operating loads.
3. **Threads of bought interfaces come from the STEP or datasheet, with a source**, never from a code comment. The STS3215 horn has Ø2.5 core holes, so it is **M3** (v0.5 wrongly used M2).
4. **Bought actuators are fixed positively**, by screws into their own documented threads or by a **full form lock**, never by crush ribs, press pads or friction. In v0.5 the servo fell out. The STS3215 has no documented case-mounting threads (its rear holes are case-screw recesses), so v0.6 encloses it: bulkhead, closed front bridge (O, not C), walls, bottom rails and cap fingers following the case contour (±15.9 → ±14.4 step, ray-measured on the STEP). The retention hold path proves the lock.
5. **Never solve a slicer conflict by switching supports off.** `gcode_preview.py` reads G2/G3 arcs (Bambu arc fitting: without them every round wall is missing), takes z from the real extrusion move, and compares each layer with the FILLED outline of everything in the 0.65 mm below. That covers interleaved layer grids and the support top z-gap. Validated: on the printed v0.5 G-code it flags exactly the real spaghetti spot.
5b. (old wording) **Never solve a slicer conflict by switching supports off** (`support_on_build_plate_only` dropped every internal support, so the body printed spaghetti). Give the parts more space, or make the geometry self-supporting (45° transitions). `gcode_preview.py` draws the **unsupported overhang map**. More than 25 mm² unsupported means FAIL, and the hot spots (z, x/y) get fixed before go.

6a. **Mutually locking groups** (pin + ring + link plates) are proven as a group against the held set, then each member against held + group. Without that the hold path reports false 'loose' (`retention_check.py` group step).
6. **"Fully defined" means a HOLD PATH from the ground, tested against tilting as well as sliding.** `retention_check.py` (0.12) builds the held set iteratively from the ground. A cluster counts as held only if the bodies already proven held block it in all 26 translations AND in tilts about x/y/z through its bbox corners (2 mm at the farthest point). Crush, press-pad and friction contacts give no hold. Joints that rotate by design are declared with `--dof`. Against v0.5 it reports the servo loose (falls down) and side 1 tilting, exactly the failure in Lukas's photo. The old check had said "0 loose".
7. **No printed press fits on small blind bores** (the v0.5 caps were 1–2 mm too small: the 5.76 bore printed face-down closed up with first-layer squish). Retaining parts are rings with a through bore, slip-fit as printed, and glued. Every printed bore gets a 0.4 mm first-layer relief chamfer.

## 6. PDM artifact with baselines

- Use one artifact per mechanism (explorer template with downloads: `templates/servo-mechanism/explorer_index_downloads.html`). Each baseline gets **two states** (`vX.Y` closed and `vX.Y-offen` open), both as GLB built from `assembly(theta)`, with norm parts in magenta, bought parts in blue and lime for jaws, pins and bezel.
- The artifact does not serve binaries. Publish GLB and STL as **base64 .txt** and declare the `downloads` capability (`claude.use('downloads').save(...)`). Simplify viewer meshes to <10 MB base64 with `simplify_quadric_decimation`. Run the checks on the full meshes.
- pdm.json carries: baseline + parent + closed findings, part ids with Rev letters (body Rev E, crank Rev C …), fasteners with qty and tool, checks with numbers (`pass: null` = not run yet), findings MG-n, assembly steps, print_status. Publish after each round with a label.

## 7. Bambu plate (skill bambu-studio-a1mini)

- Draft 0.28, Cool Plate, **normal(auto) supports** only on the parts that need them. Tree supports gave "gcode path conflict". Use part spacing 6 and center the parts.
- Keep each STL under 25 MB for staging (`manifold.simplify(0.02)`).
- `bambu_plate.py` maps objects by `value="NN.stl"`, not by order (fixed 11 Dec 2026). After slicing, check per object: name, layer height, supports.
- Check-slice with the CLI (`--slice 0`), then read time and grams (`; total filament weight [g]`). Render the G-code with `gcode_preview.py` and look at it. All parts fit on one plate where possible (Lukas: "alles auf einer Platte"). The packer tries 4 placement rules on an edge grid; lower the gap to 4 mm before splitting the plate.
- File names start with `DRAFT_NOT_RELEASED_`. Then **ask for go** in one line, naming the plate, time and filament. Never send to the printer without it, and never take full screen control unasked.

## 8. Close the loop

Each correction from the project owner gets a finding in the PDM, a lessons line in `references/lessons.md` and, where it can be checked, a sharper check. If a rule comes up a second time, it goes into this skill.
