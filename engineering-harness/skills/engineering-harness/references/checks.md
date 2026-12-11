# Checks: scripts and inputs

Run the scripts with the Python interpreter in your project environment. Most mesh checks use NumPy and trimesh, and boolean checks use manifold3d. See `toolchain.md` for dependencies by task. Each script prints a PASS/FAIL line and exits 1 on FAIL, writes JSON with `--json`, and that JSON goes into `pdm.json["checks"]` and the baseline.

| Script | Input | Answers |
|---|---|---|
| `fdm_check.py out/print/ --printer a1mini` | STLs in print orientation, named `part__x<qty>_<MAT>.stl` | support mm², steep overhang mm², bridges/ledges, bed fit per printer, bodies, watertight |
| `stiffness.py cases.json` | load cases (see script doc) | deflection, stress vs limit, stiffness, first natural frequency |
| `clash_check.py out/render_meshes --allow allow.json` | world-frame meshes, cables as `BUY_cable*`/`BUY_ffc*`/`BUY_plug*` | solid-solid overlaps, cable-through-part, unchecked pairs |
| `fov_check.py out/render_meshes sensors.json` | camera/sensor pose, direction, FOV | which parts sit in which view and how much of the image |
| `access_check.py out/render_meshes fasteners.json` | screw head points, tool axis, tool envelope, parts present | blocked tool paths |
| `sweep_check.py out/render_meshes steps.json` | assembly order with insertion directions | jams per step |
| `tolerance_stack.py chains.json` | functional chains | worst case, RSS, Monte Carlo |
| `mass_com.py out/render_meshes pdm.json --grip x,y` | meshes + bought masses | mass, CoM, grip offset/moment |
| `bom_check.py pdm.json --meshes out/render_meshes --inventory inventory.csv` | BOM + inventory export | missing links/statuses, BUY meshes without BOM line, order list |
| `make_glb.py out/render_meshes out/model.glb` | meshes | explorer model + base64 |
| `pdm_baseline.py . v8 --summary ... --parent v7` | project | frozen baseline + manifest |

## Mesh conventions

- World frame, mm, z up. One STL per part. Bought parts start with `BUY_`. Cables, FFCs and plugs start with `BUY_cable`, `BUY_ffc`, `BUY_plug` so the clash check treats them as cables.
- Fastener heads and washers are exported as their own meshes (`fast_*`) so they are clash-checked.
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
