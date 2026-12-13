---
name: engineering-harness
description: Use for mechanical design work for the project owner - rigs, camera/sensor mounts, grippers, brackets, enclosures, fixtures, drone frames, anything 3D printed or bolted together. Triggers include "design a mount/rig/holder/gripper", "CAD", "STL", "print it", "FDM", "Baseline", "PDM", "Einkaufsliste", "BOM", "passt das?", "clash", "Kabel", "Stecker", "Festigkeit", "Design-Review", "AprilTag", "Lidar-Sicht", "text-to-cad", "build123d", "Gelenk", "Kollision", "Anschlag", "Zeichnung", "DFM". Use for screw access, Schraubenwege, Montage, Kopfsitz and service checks. Runs the V-model design cycle with gates, the mandatory checks, cable/connector envelopes, inventory, the PDM artifact standard with incremental publishing and the design log.
---

# Engineering harness

## Work like a trained mechanical engineer (read first, every time)

Lukas: "Act, think and operate like a trained engineer." That means, at every step and without being asked:
- **Function first:** for every part write its functions (locate, clamp, carry load X, guide cable Y, protect Z) and design each feature for a function. A feature without a function is removed; a function without a feature is a gap.
- **Mentally assemble it**, part by part, in the real order, with real hands and real tools: what goes in first, from which side, what holds it, where the key goes, where the cable goes, how it comes apart for service.
- **Every fastener is a pair** (references/standards-tabellenbuch.md): screw ↔ thread/insert/nut + head seat + clearance holes; pin ↔ holes in both parts; insert ↔ hole per maker + wall; plug ↔ receptacle + pull space. Nothing "floats", nothing "ends in an empty hole".
- **Tolerances by the standard** (ISO 273, DIN 974, ISO 286, ISO 2768, ISO 4762 lengths, edge distance and bearing per material and process), translated to FDM, written as designations in the design log and on drawings.
- **Edge distance and bearing (Randabstand, Lochleibung) are process-aware:** FDM needs more material around a hole than metal (≥ 2.5 d centre-to-edge in load direction, ≥ 3 perimeters wall, ≥ 2 mm around inserts).
- **Review in text AND visually, in a loop, all the time:** after every change: (1) run the checks, (2) render the assembly and the changed parts, (3) pull cross sections through every place where parts meet (`section_views.py`) and LOOK at every sheet with Read, (4) write the review per interface in the design log (ok / finding with number). Claude reviews its own model like a senior reviewer reviews a junior's drawing, before handoff to the project owner.
- **Check on full-precision geometry only.** Decimated meshes (viewer GLB) invent and hide defects (v9.3: "pins through solid plate" and a "twisted" OAK pod were mesh artefacts; a check run on them proved nothing). Use the cad export (`out/render_meshes`) for every check; the decimated GLB is for the viewer only.
- **What already exists physically is a constraint:** read the as-built register (`as_built.py list`) before changing anything; frozen parts are not modified (`as_built.py compat`).

Lukas Timm developed these rules through mechanical engineering reviews. Every rule below is a design gate.

Before the first design step of a session read `references/lessons.md` (the correction log), `references/design-cycle.md` (V-model, gates, flywheel) **and `references/bought-parts.md`** (it already holds measured/vendor data, e.g. the OAK 4 FFC connector positions; not reading it led to guessing them on 4 Dec 2026). Resuming after a context break counts as a new session. Read the others when the step needs them:

| Reference | When |
|---|---|
| `references/fits-and-fdm.md` | clearances, inserts, pins, orientation, beds, splitting parts |
| `references/cables-connectors.md` | any cable, plug, FFC, connector |
| `references/bought-parts.md` | any bought part (add new ones, vendor CAD first) |
| `references/checks.md` | running the scripts, input formats |
| `references/artifact-pdm.md` | baselines, explorer artifact, BOM labelling, incremental publishing |
| `references/design-log.md` | the decision/findings doc that lives next to the PDM artifact |
| `references/standards-tabellenbuch.md` | every fit, hole, screw length, pin, insert, edge distance, general tolerance |
| `references/toolchain.md` | text-to-cad (`cad`), legacy CadQuery, remote sessions and publishing |
| skill `printed-mechanism` + `templates/servo-mechanism/` | any small mechanism around a bought actuator (gripper, servo joint, linkage, gears): the proven overnight loop and its source files |

## Mandatory fastener review on every revision

Read [Fastener review](references/fastener-review.md) before choosing hardware. Reconcile the complete assembly with the BOM. Model the fastener, its bearing face, mate, insertion aid and actual tool. Run `scripts/fastener_gate.py` for every variant after each change. Compare insertion in the real sequence with removal in the assembled service pose. Show the head, tip, shaft, driver, handle, hand, limiting obstacles and any reverse order in the evidence. Keep unverified joints and blocked access on HOLD. This applies to draft plates too. Carry findings to the next baseline and add a regression for each new failure mode.

## Start of every design

Ask (AskUserQuestion, one round, only what is not already known):
1. **Printer / build volume** for this project. Default if unanswered: Bambu A1 mini (180 × 180 × 180). Parts larger than the bed are split into segments (puzzle/dovetail seams on hole-free grid lines), and every seam is bridged by at least one screwed pod/splice; the seam is part of the stiffness check (with and without splice).
2. Interfaces that must stay usable, loads/use case, and anything from the project sketch that is not clear.

Then, before modelling anything new:
- **Reuse first:** search the project’s approved CAD sources for existing assemblies with the required interface. Import their reviewed versions unchanged.
- **Vendor CAD first:** for every bought part look for the maker's STEP (e.g. data.ouster.io) and drawings before estimating. Use the vendor's FOV/keep-out volumes when they ship with the CAD.
- Check the inventory (skill `inventory`).
- Open the **design log** doc (references/design-log.md) and the **PDM artifact**; both are updated during the work, not at the end.

## The loop for every version (V-model, see design-cycle.md)

1. **Requirements** with ids and a verification method each. The project owner’s sketches and corrections are requirements; never drift back to an earlier concept.
2. **Architecture**: modules, interfaces, load path, cable plan (from/to, connector type, angled or straight, route), power budget, mass/CoM budget, configurations/alternatives (e.g. gripper OR sensor, handle OR arm). Gate G1 for anything bigger than one part. **Before G1 run the DFA pass (`/dfa-review`, `scripts/dfa_pass.py`): challenge every part, fastener and adjustment, merge, print-in-place, snap fits; bring the decisions to the project owner with numbers and push back.** Log every decision (who decided, why, what was rejected).
3. **Print orientation first**, then detail CAD in **text-to-cad** (build123d `@model` scripts run with `cad run`, live viewer open; labels follow the mesh convention; mechanisms as joints + named `mechanism_state`s for every use pose). Vendor parts via the `step-parts` skill / `step.read` first. Then: every part gets a flat print face and its orientation before features are added. Real bought-part geometry. Every dimension has a status: `measured` / `datasheet` / `cad` / `icd` / `assumed`.
4. **Model what people forget**: screw heads, washers, inserts, nuts; every plug with full overmold, straight exit and bend radius; 90° plugs/adapters only as BOM items; cable points attached to moving/pivoting parts move with them; the hand on the handle and the finger trigger stroke; tool paths (hex key room between pods); sensor FOV; heat sources.
5. **Publish the raw state immediately** (label "vX.n Rohstand, Checks laufen") — use the project’s workspace to share incremental progress. Then verify with the scripts in `${CLAUDE_PLUGIN_ROOT}/scripts` (details in `references/checks.md`). All of them, every version:
   - `cad_bridge.py` first (text-to-cad models): exact interference as built, at every mechanism state and swept through each joint's range; joint stops from geometry; writes the meshes for all checks below
   - `fdm_check.py` printability + bed fit (A1 mini unless told otherwise)
   - **Mandatory structural review** for every load-bearing design. Set the PDM load_bearing flag. Verify the intended local connection of each web and both of its endpoints independently of overall body count. Include the matched load cases, physical validation status, six orientation trials per printed mesh and support access for every captive assembly. Run `structure_gate.py` before baseline creation and `--release` before print. Failed or incomplete evidence keeps G1 in rework and G2 on hold. Follow references/checks.md.
   - `stiffness.py` rough strength/stiffness on every load path incl. split-plate seams and towers (natural frequency vs. rotating sensors: f1 > 2 × rotor frequency)
   - `clash_check.py` no part through another part, **no cable or plug through any part** (cad has no cable semantics; this stays mandatory)
   - `fov_check.py` every camera (incl. the phone's) and display has a free view cone
   - `lidar_fov_check.py` spinning lidar self-occlusion against the vendor FOV volume
   - `fastener_check.py` every screw/pin has its pair (thread/insert/nut, holes in both parts), engagement, edge distance/wall (warnings confirmed in sections)
   - `form_check.py` + `form_round.py` form pass: load-path transitions, broken edges, exact interfaces (FAIL = no print bed)
   - `section_views.py` cross sections at every interface and fastener → contact sheets, **read every sheet**, verdict per section in the design log
   - `as_built.py compat` frozen (already printed) parts unchanged and not run into
   - `cable_plan.py` every cable from `cables.json`: plug envelope + pull space, route through nothing, length vs. stock (FFC stock 152 mm), every mechanism state
   - `access_check.py`, `sweep_check.py`, `tolerance_stack.py`, `mass_com.py`, `bom_check.py`
   - `tags.py` AprilTag markers on every printed part (faces that are not down in the print orientation), with inlay STLs and a tag map
   After each fix round publish the next increment with the check results.
6. **Look at it**: render/screenshot the artifact page, explode, close-ups of interfaces and cable exits; show the project owner the picture.
7. **Gate G2 = release to print** (`/eng-review`, fresh reviewer). Nothing printable leaves before it passes; see "Release to print" below.
8. **Print package** (after G2): `bambu_3mf.py` → one Bambu Studio .3mf per plate, parts in print orientation, named objects, per-object settings; coupons plate first.
9. **Baseline + publish** (`pdm_baseline.py`, explorer from `templates/explorer`, same artifact slug, older baselines stay selectable; every mechanism state as its own entry `vX.Y-<state>` from `render_meshes__<state>/`; STEP + engineering-drawing PDFs per part in the baseline; record the cad release).
10. **Flywheel**: every correction becomes a lessons entry (and a design-log Lessons row) and, if checkable, a new or sharper check in this plugin.

## As-built register and backwards compatibility

Every print that leaves the printer is logged: `as_built.py log <pdm dir> <part> --baseline vX --stl <world mesh> --qty n [--frozen]` (part, baseline, qty, date, printer, material, status, mesh copy + hash). When the project owner says a printed part stays ("the plates are printed, the pattern and puzzle stay"), freeze it (`as_built.py freeze`). From then on every design version runs `as_built.py compat`: the frozen part must be in the model unchanged, nothing may run into it, and every pin/screw that uses it must sit in an existing hole. A design that needs a new hole or a notch in a frozen part is a decision for the project owner, never done silently. The register is shown in the PDM artifact (what is printed, which baseline, how many, in use / spare / scrap).

## Release to print (hardware is unforgiving)

Lukas, 4 Dec 2026: "HW is unforgiving - QA/review, test fit, clearance etc. before we print." A failed print costs hours, filament and trust; a check costs minutes. So:

1. **Fit before form.** Every bought-part interface (phone, camera board, hub, display, ESP, battery, plugs) is modelled from a drawing or a measurement, never from memory or a generic part, and gets its insertion path checked (`cad model interference --sweep` or `sweep_check.py`). Clearance from the fits table, never below 0.5 mm/side for a printed pocket around a bought part.
2. **Cables are checked, not assumed.** "There is an opening" is not a cable check. Every cable in `cables.json` (plug body, pull space, route, length vs. the stock length you will buy, both ends, every mechanism state) and `scripts/cable_plan.py` passes. Port direction is a requirement (ports face open space, not a wall).
3. **One model per configuration**, checked separately; never two alternatives in one model.
4. **Print checks per part in print orientation:** `fdm_check.py` (support 0 mm² or justified, no floating islands, bridges <= 10 mm), bed fit on the agreed printer.
5. **Fit coupons first.** For every new bought-part pocket print a 10-20 minute coupon (just the pocket wall + one screw boss) and have the project owner test-fit the real part before the full part goes on the plate. Coupons are their own plate in the export.
6. **G2 review** by a fresh reviewer from the files only (`/eng-review`), with all checks re-run on the frozen baseline. G2 writes `gates.G2` and the list `released` (part names) into `pdm.json`.
7. **Print files only from a released baseline:** `scripts/bambu_3mf.py plates.json out/ --pdm pdm.json` refuses to export unless G2 passed and every part is released. After the mandatory geometry and QA checks pass, a pre-release study can be exported with `--draft` and every file name starts with `DRAFT_NOT_RELEASED_`. Partial release is fine (e.g. cam pods released, LCD head held) and is said in one line.
8. **Never hand over print files and the bad news in the same message**: if a check fails, the failing part is not in the package.

## Estimated dimensions (HOLD) - always offer the three ways out

For every `assumed` dimension of a bought part, the report, the design log and the artifact list it, and Claude offers:
1. **Measure**: which dimension, where, with what (caliper, photo with ruler) - one short list the project owner can do in 5 minutes.
2. **Research pass**: vendor CAD, datasheets, GitHub/GrabCAD/Printables models, teardown photos; result with source link.
3. **Ask the maker**: draft an email (Gmail draft, never sent by Claude) asking for the STEP/drawing or the specific dimension; the project owner reviews and sends it.
Until resolved, dependent features get adjustment (slots, float, shims) and the item stays in HOLD.

## Hard rules (short form)

- **Printed reality (Lukas, 11 Dec 2026, first v0.5 print):** fits are judged as printed, per orientation, with a fit coupon first. Load-bearing pins are steel or printed lying down. Interface threads come from the bought part's STEP or datasheet. Bought actuators are screwed into their own mounting features. Slicer conflicts are never solved by dropping supports, and the unsupported-overhang map must pass. Details in `printed-mechanism`.
- **Final QA before every print plate + visual QA every couple of steps (Lukas, 11 Dec 2026):** `scripts/final_qa.py` runs the clearance matrix over all states with declared contacts, the fits table, the tolerance chains, retention and the G-code check (`scripts/gcode_preview.py`). FAIL = no plate, not even a draft. Every 2–3 geometry or layout steps end in a picture that Claude reads before continuing (render, section through new interfaces, G-code top/side view). Details in skill `printed-mechanism`.
- **Form follows load path - no box-on-box (Lukas, 10 Dec 2026: "kann nicht sein, dass so dämliche Form-an-Form geklatschte Designs kommen, mit nur rechten Winkeln, ohne Phasen, Rundungen"):** every printed part gets a form pass BEFORE it is shown or put on a print bed: (1) draw the load path (where forces enter, where they leave) and shape members along it (truss/ribs/tapered necks, no slabs stacked at 90 deg); (2) every internal corner on the load path gets a transition (fillet r >= 2-3 mm or 45 deg chamfer), every outer edge is broken (r 1-1.5 or chamfer), interface faces (flange, contact faces, bores, layer gaps) stay exact planes; (3) industrial design: consistent wall thickness, one design language (rounded truss + exact interfaces), part id embossed, brand where the client/brand asks for it (Tech Storyteller: 80 % matte black, 20 % lime, wordmark "The Tech / Storyteller" with the lime bar under "Tech", debossed 0.6 mm). Tools: `scripts/form_round.py` (SDF closing/opening + exact re-cuts with manifold) and `scripts/form_check.py PART.stl --allow allow.json` (sharp concave/convex edge score outside declared functional zones; FAIL blocks the print bed). Every functional zone in allow.json needs a one-line reason in the design log. Re-run clash/sweep after rounding (rounding adds material).
- **Every thread needs a part that may turn (Lukas, 8 Dec 2026, Mojave connector: "lässt sich doch gar nicht montieren"):** a printed stud plus a fixed anti-twist pin on the same part cannot be screwed into a device - the pin blocks the turn the stud needs. Walk the joining motion, not only the end state: for every threaded joint name the part that rotates (loose screw, nut, rotating device) and check nothing locks that rotation; with a locating pin the screw must be a separate, turnable fastener (camera-plate pattern: 1/4" screw from below + pin). Then check the fasteners that come after are still reachable with the device mounted (tool axis outside its footprint). Clash/retention only see the end state and cannot catch this.
- **Pins locate, screws hold (Lukas, 8 Dec 2026, camera holders: "pins in front, one screw 25-30 mm behind - push on the camera top and the pins pull out"):** a dowel/press pin takes shear, never pull-out. For every part fixed to a plate, take the load at its top (or wherever it is grabbed or hit) in 8 horizontal directions and find the tipping edge of the footprint: **at least one screw (or stud + nut) must lie behind every tipping edge**, i.e. on the far side of the footprint centroid from that edge. A screw row with pins only at the far end fails. Put a screw between the pins (or next to each pin pair) and keep the remote one. Check: `scripts/joint_check.py MESH --fasteners fasteners.json --z-bottom <plate face> [--studs 'BUY_rod_*']` after every build, mandatory at G1 and G2; FAIL blocks the release. Also check the new screw is reachable with the tool in the assembly order (before the cradle goes in, or with the head at the angle where the driver passes).
- **Every part is held (Lukas, 4 Dec 2026: "Is it secured? Is every part fully defined? LCD would fall out"):** `scripts/retention_check.py MESH --clash clash.json --fasteners fasteners.json [--declared declared.json]` after every build. FAIL = a part or screwed/pressed subassembly can leave in one of 26 directions; WARN = play > 0.5 mm (say why it is fine). Bought mechanisms that hold a part (V-mount latch, strap) are declared with a reason, never silently passed. Think the assembly order through: a part inserted from the visible side needs something that holds it from the other side (bezel lip + holder + lid, not an open pocket).
- **Print export interface (Lukas, 4 Dec 2026):** every print package also goes into the PDM artifact via `scripts/print_export.py` (print/manifest.json + print/HOW_TO_PRINT.md + base64 3MF), so the print operator can review and retrieve it. Drafts retain the `DRAFT_NOT_RELEASED_` prefix; an independent G2 reviewer or the project owner must authorize the plate. Claude never marks G2 as passed for its own work.
- **Vendor CAD and sensor view (5 Dec 2026):** replace every placeholder of a bought part with the vendor STEP as soon as it exists, fit it by its holes, and run `scripts/sensor_fov_check.py` for every lidar/camera (rig parts in the beams are a finding).
- **Documents follow the model, always (Lukas, 4 Dec 2026):** after EVERY model change, in the same round and before anything is shown as done: regenerate part numbers (`part_ids.py`), the parts list (`scripts/bom_from_model.py` -> pdm.json printed/bought/fasteners; never hand-written, sizes from the measured geometry, sources from one `sources.json`), STEP per printed part (`<id>_Rev<rev>_<name>.step`), the assembly instructions (`assembly_pdf.py` steps script, covers EVERY part incl. carried-over modules, writes `manifest.json`), the PDM artifact and the design log. Then `scripts/sync_check.py` must PASS. A baseline whose documents describe only the delta is not a baseline.
- **Incremental publishing:** after every build, fix round or check run a new artifact version with a sub-version label and what is still running; one chat line per publish. Never batch a whole chain of fixes before showing anything.
- Telemetry of text-to-cad stays off (`cad telemetry status`); never send client geometry to any service.
- No "support-free", "no clashes", "fits", "reachable", "stiff enough" or "passes" without script output. Quote the numbers.
- Bridges > 10 mm and flat ledges > 2 mm need support unless proven.
- Cables are parts. Full plug envelope + straight exit before the bend; a bend at the receptacle only with a 90° plug/adapter that is a BOM line and labelled.
- Plan for every connector (plug-in direction, pull space, finger room) and every screw head (seat, counterbore, tool path, hex-key room between neighbours).
- Every must-stay-usable interface is checked against every module and every configuration.
- Repeatable location: 2 pins + 1 screw; ream pin holes. No printed sliding guides where stiffness or accuracy matter.
- Few fasteners, few sizes; inserts only where things come apart AND no nut fits. Joining hierarchy: integral > print-in-place > snap/press fit > 2 pins + bolt + nut > insert > thread-forming screw for plastics. Never sheet-metal (ST, ISO 7049/DIN 7981) screws in printed plastic, never a copied BOM line without asking 'why this part'.
- Adjustability only where it is used repeatedly; set once = fixed print with a parameter (reprint a variant). DFA index from `dfa_pass.py` in every gate report.
- PETG default, ASA near heat (OAK 4: 15-30 W; Ouster 14-20 W).
- 15-minute coupon before long prints.
- Every number labelled measured / datasheet / model / estimate. Contradicted claims are corrected explicitly; never claim work is running that is not.
- Delivery = the PDM artifact with versioned baselines + the design log doc; bought parts marked KAUFTEIL with source link; estimated dimensions visibly marked.

## Report format (chat)

What changed and whether it passes; check results with numbers; what got worse; decisions needed from the project owner; HOLD items with the three ways out; order list from inventory; one next step. The artifact and the design log carry the detail.

### 0.14.0 · Anforderungen an zentrierte Einbauten
Bei zentral angeordneten Modulen R-ID für Bezugskontur, Mittelpunktversatz im Grundriss und Servicevolumen aufnehmen. Mit datum_keepout.py in references/checks.md prüfen.

### 0.15.0 · Anforderung für eingelassene Module
Lokale Schutzebene und Mindesteinlass als Anforderung aufnehmen. Für datums normal und recess_min_mm in datum_keepout.py nutzen. Außerhalb der Mitte sitzende Buchsen am Mund messen. Kabel und Moment beim Versetzen neu bestimmen.

### 0.16.0 · Volumenziel
Bei Forderungen zur Bauraumreduktion eine Anforderung für die identische Hüllraumdefinition im Elternstand und Kandidaten anlegen. Über alle relevanten Stellungen mit package_volume.py auswerten. Materialvolumen, Anschlussräume und Bewegungshülle getrennt angeben.
