---
name: eng-review
description: Run an engineering gate review (G1 design, G2 release to print, G3 build, G4 validation) on a design project. Use when the project owner says "/eng-review", "review the design", "ist das druckreif?", "gate", "QA", "prüf das mal richtig", or before any print package or order goes out.
---

# Engineering gate review

**Every revision** · Follow the [mandatory fastener review](../engineering-harness/references/fastener-review.md). Independently replay the baseline against its full CAD. Check inventory, physical reach, the mating faces in section and the reverse sequence. Reject changed evidence or a waiver of an unresolved path. Missing evidence or findings block even a draft plate.

An engineering review identifies findings before the build or print operator receives the package.

1. **Pick the gate** (G1-G4, see `engineering-harness/references/design-cycle.md`). If unclear: G2 when print files exist, G1 otherwise.
2. **Independent reviewer for G2 and G4.** Spawn a fresh reviewer agent that gets only the baseline folder, `pdm.json`, the renders and the harness references, not the design conversation. It must not have produced the design. If agents are unavailable, do the review yourself as a separate pass starting from the files only, and say so.
3. **Run all checks** from `${CLAUDE_PLUGIN_ROOT}/scripts` on the baseline (fdm, stiffness, clash incl. cables, access, sweep, tolerance, mass/CoM, bom with inventory). Missing input files (fasteners.json, steps.json, chains.json, stiffness cases) are themselves findings.
4. **Walk the checklist** below against the renders and the model. Look at every interface and cable exit close up.
5. **Write findings** into `pdm.json["findings"]` (id, gate, severity: blocker / major / minor, text, evidence = file + numbers or image) and set the gate status (pass / fail / pass with waivers).
6. **Flywheel:** any finding that matches a known lesson means the harness failed: note it, and sharpen the check or rule. Any new class of finding becomes a new lessons entry.

## G2 is the release to print

G2 fails if any of these is missing; no print package (`bambu_3mf.py` without `--draft`) before G2 passes:
- `retention_check.py` 0 loose: every part and subassembly held in all 26 directions, play > 0.5 mm explained, bought latches declared
- `joint_check.py` 0 FAIL: every plate-mounted part has a screw/stud behind every tipping edge (pins locate, screws hold); new screws reachable in the assembly order
- Joining motion walked for every threaded joint: the part that turns is named and nothing (pin, boss, neighbour) blocks the turn; later fasteners reachable with the device on
- print export in the artifact (`print_export.py`) matches the released plates
- `sync_check.py` PASS: model = part numbers = generated parts list = assembly instructions (every part in a step) = STEP per printed part, all of the same baseline and newer than the model
- `dfa_pass.py` run (dfa-review skill): 0 FAIL lines, or each one accepted by the project owner in the design log; merge candidates answered
- `fastener_check.py` PASS: every screw/pin/insert/standoff has its pair, engagement per standards-tabellenbuch.md, edge/wall warnings confirmed or fixed in sections
- `section_views.py` run on full-precision meshes and every contact sheet looked at, verdict per interface in the design log
- `as_built.py compat` PASS (already printed, frozen parts unchanged and not run into)
- every fit has a designation (ISO 273 / DIN 974 / ISO 286 / ISO 2768 + FDM value)
- every bought-part interface from drawing/measurement, insertion sweep clean, pocket clearance >= 0.5 mm/side
- `cable_plan.py` PASS for every cable and every mechanism state, incl. lengths vs. stock and pull space
- `fdm_check.py` PASS per part in print orientation (no floating islands, no unproven bridges)
- each configuration checked as its own model
- fit coupons defined for every new bought-part pocket, and test-fitted by the project owner where the fit was wrong before
- the reviewer writes `gates.G2` and `released: [part names]` into `pdm.json`; held parts are listed with the reason

## Checklist

- Requirements: each one traced to a check or test, the project owner’s latest corrections all present
- Printability: support 0 mm² or justified, bridges/ledges, bed fit on the agreed printer, split parts have joints with pins + screw
- Strength/stiffness: every load path has a number with dynamic factor; nothing within 2× of a limit without FEA
- Assembly: order defined, every part insertable (sweep), every screw reachable (access), heads seated and not blocking mating parts
- Retention: every held part (phone, battery, boards, plugs) is secured in all directions under the dynamic factor, not just resting under gravity
- Cables: every cable modelled with plug envelope, straight exit, bend radius; no cable or plug through any part; angled plugs are BOM lines; length vs. the stock length to buy (FFC 152 mm stock) incl. service loop for pivoting parts; plug pull space; ports face open space; wires into a closed bay need a channel; connector edge of a board faces the parts it connects to
- Interfaces: handle, tripod, ports, buttons, screens, battery release, service access all usable with everything mounted
- Fields of view: every camera (incl. the phone's), lidar, Mojave and display unobstructed by rig parts, cables, props
- Heat: hot parts (OAK 4) have air and are away from PETG load paths
- Bought parts: real dimensions with source; assumed ones in HOLD with measure / research / email-draft options
- BOM: every bought item with source link, price date, inventory status; order list matches
- Artifact: current baseline published, older baselines intact, KAUFTEIL and GESCHÄTZT labels visible, x-ray click works
