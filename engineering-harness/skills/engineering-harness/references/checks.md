# Checks: scripts and inputs

**R-FASTENER · Every configuration and revision.** Follow the [fastener review](fastener-review.md). Link each CAD ID to the BOM, assembly stage, joint limits, tool, service route and findings. Embed the complete report in the PDM baseline. An unresolved review blocks plates including drafts and G2 release. The evidence must match the installed meshes, BOM and checker version.

Run the scripts with the Python interpreter in your project environment. Most mesh checks use NumPy and trimesh, and boolean checks use manifold3d. See `toolchain.md` for dependencies by task. Use each script’s help for exit codes and report flags. Most support `--json` for evidence in `pdm.json["checks"]`. The fastener gate uses `--out` on build and exit 2 for a measured HOLD. Embed its full report at the top level under `fastener_review`.

| Script | Input | Answers |
|---|---|---|
| `fdm_check.py out/print/ --printer a1mini` | STLs in print orientation, named `part__x<qty>_<MAT>.stl` | support mm², steep overhang mm², bridges/ledges, bed fit per printer, bodies, watertight |
| `stiffness.py cases.json` | load cases (see script doc) | deflection, stress vs limit, stiffness, first natural frequency |
| `clash_check.py out/render_meshes --allow allow.json` | world-frame meshes, cables as `BUY_cable*`/`BUY_ffc*`/`BUY_plug*` | solid-solid overlaps, cable-through-part, unchecked pairs |
| `fov_check.py out/render_meshes sensors.json` | camera/sensor pose, direction, FOV | which parts sit in which view and how much of the image |
| `fastener_gate.py build pdm.json plan.json --meshes MESH_DIR --out review.json` | full hardware, BOM and poses | head, shaft, tip, seat, tool, handle, hand and service access |
| `access_check.py out/render_meshes fasteners.json` | screw head points, tool axis, tool envelope, parts present | blocked tool paths |
| `sweep_check.py out/render_meshes steps.json` | assembly order with insertion directions | jams per step |
| `tolerance_stack.py chains.json` | functional chains | worst case, RSS, Monte Carlo |
| `mass_com.py out/render_meshes pdm.json --grip x,y` | meshes + bought masses | mass, CoM, grip offset/moment |
| `bom_check.py pdm.json --meshes out/render_meshes --inventory inventory.csv` | BOM + inventory export | missing links/statuses, BUY meshes without BOM line, order list |
| `make_glb.py out/render_meshes out/model.glb` | meshes | explorer model + base64 |
| `pdm_baseline.py . v8 --summary ... --parent v7` | project | frozen baseline + manifest |

## Mesh conventions

- World frame, mm, z up. One STL per part. Bought parts start with `BUY_`. Cables, FFCs and plugs start with `BUY_cable`, `BUY_ffc`, `BUY_plug` so the clash check treats them as cables.
- Export a single continuous mesh per screw including its head, shank and tip (`HWS_*`). Use separate washer (`HWW_*`), nut (`HWN_*`), pin (`HWP_*`) and insert (`HWI_*`) meshes.
- Alternative configurations (e.g. handle vs arm flange) are declared in `allow.json` with a reason, never silently ignored.
- Bought meshes that are not watertight (vendor CAD) are reported as "unchecked"; give them a watertight envelope mesh (`BUY_x_env`) for the checks.

## What "done" means for a version

All scripts PASS or every FAIL item is a finding with a decision (fixed in the next baseline, or waived with a reason that Lukas can see in the artifact), renders inspected, baseline frozen, artifact published.


## New in 0.2.0
- `lidar_fov_check.py MESH_DIR FOV.stl --json out.json` – overlap with the vendor FOV keep-out volume (export it from the vendor STEP with the same transform as the sensor body).
- `tags.py` (module): `tag_all(P, pfn)` puts an AprilTag 36h11 (cells 1.6/1.4/1.2/1.0 mm, 0.6 mm deep, +0.1 mm overlap so pockets stay manifold) on the largest free face of every printed part that is not facing down in its print orientation (`pfn(name, centre, normal)` returns the print-frame normal). Returns tagged shapes, a tag map (id, centre, axes in world) and inlay bodies for a second filament.
- Stiffness cases to always include: every split-plate seam (with/without splice pod), towers carrying spinning sensors (f1 > 2 x rotor), phone/sensor clamps as U-profiles.

## New in 0.3.0: text-to-cad checks and the bridge
`cad_bridge.py` runs inside cad's runner and turns a text-to-cad model into the usual harness inputs:

    cad run ${CLAUDE_PLUGIN_ROOT}/scripts/cad_bridge.py src/model.py model_fn out --states --sweep elbow -60 110 --step 2 [--fit A B]

| Output | Use |
|---|---|
| `out/render_meshes/*.stl` (world frame, mm, one per labelled leaf) | input for every mesh script above + `make_glb.py` |
| `out/render_meshes__<state>/` (`--states`) | one mesh set per mechanism state → `make_glb.py` → explorer entry `vX.Y-<state>` |
| `out/model.step`, `out/model_cad.glb` | baseline STEP; cad's own GLB (meters, labels as node names) for a quick look |
| `out/cad_checks.json` → `pdm.json["checks"]` | exact interference as built, at every mechanism state and along each `--sweep`; joint stops from geometry (`ranges`); inspect summary (bounds, volume, mass, joints, cad release) |

What text-to-cad adds, and what stays ours:

| Question | Tool | Note |
|---|---|---|
| Solid parts overlap (as built, in poses, through a joint's travel) | `cad model interference` via the bridge | exact on B-rep, sweeps report the angle range of each clash. **Primary solid-clash gate for jointed assemblies.** Intended overlaps (press fit, pin in bore) only via `--fit A B`, listed in the artifact. |
| Where does a joint really stop | `cad model ranges` | must cover the declared/required range; a stop inside it is a finding |
| Cable/plug/FFC through a part, plug envelopes | `clash_check.py` | cad knows no cable semantics: stays mandatory |
| Printability per part | `fdm_check.py` (gate) + `cad stl dfm <part>.stl --process printing --technology fdm --build-volume 180,180,180` (second opinion) | never run cad dfm on the whole assembly: it treats it as print-in-place and checks bought parts too |
| CNC / sheet / molding | `cad model dfm --process cnc|sheet|molding` | new capability for the modular factory / molding cell |
| Strength | `stiffness.py` hand calcs first, then `cad model solve --study study.json` (linear static FEA, CalculiX) for parts on the critical load path | quote both; FEA without a hand check is not accepted |
| Drawings | `engineering-drawing` skill → PDF; `dxf` for laser/sheet | drawing per printed or machined part in the baseline |
| Robot/sim | `cad model export ... robot.urdf` / `.xml` (MJCF) + `cad mujoco check` | twin viewer, MuJoCo sims |

Planted-fault rule (from the cad skill, adopted): a new or changed check counts only after it has failed once on a deliberately planted fault of the kind it guards (pilot: arm pose −45° through plate and screw head, caught 1,091 mm³ and 284 mm³).


## New in 0.4.0 (release gate)
| Script | Input | Answers |
|---|---|---|
| `cable_plan.py MESH_DIR cables.json --json out.json --export out/render_meshes` | world meshes + cable plan (plug at/axis/W/T/L, route polyline, section, stock_mm, loop_mm, states) | plug through part, no pull space, route through part, too short vs. stock; exit 1 on FAIL. Planted fault: v9.2 ESP USB-C slot → 384 mm³ in lcd_head |
| `bambu_3mf.py plates.json OUT --pdm pdm.json [--draft]` | full-precision STLs + rotation into print orientation per part | one Bambu Studio .3mf per plate (named objects, per-object walls/infill/support settings, packed on the printer's bed); refuses without G2 pass + released parts; drafts are prefixed `DRAFT_NOT_RELEASED_` |

| `fastener_check.py MESH_DIR --json out.json` | world meshes with HWS_/HWP_/HWI_ hardware | screw: thread pair present (insert/nut/thread/self-tap ≥ 1.5 d), free tip, engagement; pin: held by ≥ 2 parts ≥ 2 mm; spacer: touching; edge distance/wall/ligament per process as warnings |
| `section_views.py MESH_DIR OUT --only 'pattern,...'` | world meshes | two orthogonal sections through every contact (gap ≤ 1 mm) and every fastener axis, part names, overlaps hatched red, min gap in the title, contact sheets of 12 → Claude reads every sheet |
| `as_built.py log/freeze/list/compat` | pdm dir + world meshes | register of printed parts (baseline, qty, date, printer, material, status, mesh hash); compat: frozen parts unchanged, nothing runs into them, hardware uses existing holes. Planted fault: v9.2 notched one-piece plate vs the printed v8 quarters → FAIL |

All checks run on **full-precision** meshes (cad export), never on the decimated viewer GLB.

Naming for hardware geometry: HWS_ screw/bolt/plunger, HWI_ insert, HWN_ nut, HWW_ washer, HWP_ pin or hex standoff (standoff ≥ 4.5 wide = thread provider).


## form_check.py / form_round.py (10 Dec 2026)
`form_round.py form.stl tools.stl out.stl --r-in 3 --r-out 1.5 --pitch 0.3` rounds the outer form in 3D (SDF closing = fillets in every internal corner, opening = rounded outer edges) and re-applies the exact functional cuts. `form_check.py part.stl --allow allow.json` scores sharp edges (dihedral >= 60 deg) per sqrt(area) outside the allowed functional zones: concave (notches) FAIL > 1.5, convex (unbroken edges) WARN > 0.6. Calibration: OBX-G-101 Rev A (box-on-box) 2.06 / 1.87 FAIL; Rev C (rounded) 1.05 / 0.44 PASS. Tighten the limits as more parts pass. Look at the render too: the score does not replace judging the form.

## 0.14.0 · Einbaulage und Service
Mit `python -B scripts/datum_keepout.py MESHES SPEC --json out.json` die Baugruppe in Millimetern prüfen. Das Beispiel in `examples/centering-spec.json` beschreibt die Referenzkontur frame und begrenzte Abstände der Hüllmitten datums in XY. Positive oder negative X-, Y- oder Z-Richtung für die Prüfvolumina keepouts wählen, Maße und Annahmen im Projekt festhalten. `half` bezeichnet halbe Kantenlängen eines quaderförmigen Abzugsraums in XYZ, die Achse des Abzugs wird durch length ersetzt. Alternativ erweitert margin den Hüllquerschnitt in den beiden anderen Richtungen. Der Spalt gap vom Bauteil beträgt standardmäßig 0,01 mm. Der Test umfasst Dreiecksflächen und vollständig eingeschlossene Boxen in geschlossenen Volumenkörpern. Offene Flächen erlauben nur die Schnittprüfung. Kontakt, thermischer Betrieb, Steckkräfte, Toleranzen und der gesamte Montageablauf sind gesondert nachzuweisen.

## 0.15.0 · Einlasstiefe
In datum_keepout.py stützt sich recess_min_mm auf die Außenfläche der unter frame spezifizierten Hülle entlang normal, z. B. +Z. Positive Werte liegen unter der Rahmenoberkante. center kann den Mittelpunkt des Steckerquerschnitts in Weltkoordinaten ersetzen. Die axiale Grenze folgt weiter dem Bauteil. Siehe examples/centering-spec.json.

## 0.16.0 · Einbauraum
package_volume.py PARENT MESHES POSES RESULT --max-ratio 0.5 vergleicht binäre STL-Sätze in Millimetern im gleichen Weltbezug. POSES ordnet jeder Stellung die bewegten Mesh-Namen und starren 3×4-Transformationen zu. Für eine geschlossene Pose genügt ein einzelner leerer Transformationssatz. Beschränkende Teile und größtes Volumenverhältnis protokollieren. In datum_keepout.py verschiebt reference_shift_mm den XY-Zielbezug zur tatsächlichen Fensteröffnung. Den Wert mit dem CAD-Maß belegen.

## Load-bearing changes in 0.17.0

A watertight single solid can still contain a dead-end rib. For structural work, set `load_bearing: true` in the project PDM and record the load paths before detailing. Run `scripts/structure_gate.py pdm.json --meshes MESH_DIR` before freezing a review baseline. Use `--release` for the release check. Verify the review evidence against the exact mesh set being archived and again against the set being exported. For a frame with redundant load paths, set `structural_profile` to `redundant` and enumerate critical paths and load cases under `structural_review.requirements`. An engineering hold is an archive state. It has no printing authority.

1. Mark a rear and front witness *inside* each intended member. Clip the rest of the assembly away so alternate branches cannot hide a local gap. Check connected components, overlap through consecutive sections and terminal faces. Inspect each junction on both sides. A one-piece shell, screenshot or a smooth fillet alone is insufficient.
2. Define loads, reactions, process assumptions, clearance budgets and bending limits. Use `stiffness.py` for isolated members, then resolve marginal cases with assembly analysis. Review solver residuals, mesh sensitivity and fixture assumptions for each load case. Resolve material behaviour, screw compliance, support scars and measured stiffness on specimens.
3. Run `fdm_check.py` across the orientations of every distinct printed instance and cassette. Inspect contact area, ledges, bridge spans, support access, removal direction, minimum joint gap and the actual slicing result. Flag any inaccessible support or captive part without a breakout test. A bounding-box fit alone never qualifies a print.
4. Save the resulting reports under `structural_review` in the PDM. Link the frame key through `mesh`, the installed folder through `mesh_dir`, and the evidence through `structure`, `stiffness` and `fdm`. Re-run on any changed mesh or print recipe. Keep G1 in rework and G2 on hold with no release list when structural questions remain. Confirm closure through a dated review and the checks on the physical part. See `test_structure_gate.py` for regression cases. All existing form, assembly, tooling, electrical, optical and final print checks still apply.
