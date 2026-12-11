# Engineering Harness for Claude

This is AREM Labs’ Claude plugin for mechanical engineering, developed by Lukas Timm. Version 0.12.1 includes five skills, 33 Python scripts, a PDM explorer and a worked servo-mechanism template. Given a brief for a fixture or gripper, Claude can use the plugin to record assumptions, check model geometry, produce the assembly documents and prepare a reviewable build plate.

## Install

In Claude Code:

```sh
claude plugin marketplace add lkstimm/arem-cell-tools
claude plugin install engineering-harness@arem-cell-tools
```

Open a fresh session in your design project. Start with `/engineering-harness:engineering-harness` and describe the part, loads, interfaces and intended printer. To try the source directly from the repository root, run `claude --plugin-dir ./engineering-harness`.

For a Claude client that supports custom plugin uploads, download [engineering-harness.plugin](https://github.com/lkstimm/arem-cell-tools/releases/download/engineering-harness-v0.12.1/engineering-harness.plugin) and upload it using the client's plugin settings. [Claude plugin guide](https://support.claude.com/en/articles/13837440-use-plugins-in-claude)

## Five entry points

| Claude command | What it does |
| --- | --- |
| `/engineering-harness:engineering-harness` | Runs the design cycle. Records requirements, resolves measured and assumed dimensions, plans fit coupons and maintains the design record. |
| `/engineering-harness:eng-review` | Reviews the frozen files at gates G1–G4 and records findings against the baseline. G2 is the release-to-print review. |
| `/engineering-harness:dfa-review` | Challenges the number of parts, fasteners, adjustments and assembly operations. |
| `/engineering-harness:inventory` | Reconciles the BOM with your inventory and identifies the parts to order. |
| `/engineering-harness:printed-mechanism` | Takes a small servo mechanism through kinematics, clearance, fits, tool access, form review and print preparation. |

## Run the engineering checks

The skills are Markdown and the tools run locally. Use a project-owned working copy for generated models and results. To run the mesh and tolerance checks from a cloned repository:

```sh
cd engineering-harness
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/tolerance_stack.py examples/bracket-clearance.json
```

The example checks clearance for a 10.4 ± 0.1 mm slot around a 10.0 ± 0.1 mm tab. The nominal clearance is 0.4 mm and the worst-case range is 0.2–0.6 mm. Change the slot dimension and rerun to see how the verdict changes.

The [script reference](skills/engineering-harness/references/checks.md) covers mesh checks, cables, fasteners and tool access. `final_qa.py` evaluates the states and checks supplied in a project’s specification. Reviewers supply the complete set of parts, states, contacts and allowances, inspect the section views, and record a release decision. `bambu_3mf.py` writes local 3MF files. A separate operator decision starts a physical print.

The AprilTag geometry utility also uses CadQuery and OpenCV with the ArUco module. For CAD construction, install the runtime used by the particular example. The [servo template](templates/servo-mechanism/) uses build123d and a separately supplied servo model. The [toolchain notes](skills/engineering-harness/references/toolchain.md) cover the optional text-to-cad integration. The original viewer templates load Three.js and fonts from external hosts. The [standalone PDM template](https://github.com/lkstimm/arem-cell-tools/tree/main/pdm-template) demonstrates how to serve the viewer dependencies locally.

## Source and license

This public package preserves the original 0.12.1 workflows, scripts and templates. Machine-specific paths and private workspace references have been adapted for other installations. The public exporter reads both gate formats used by the PDM templates and verifies each part’s release status. Final clearance QA requires an actual mesh for each state and the manifold overlap engine. The included gripper example is the historical OBX-G-100 v0.4 design. AREM’s plugin and original examples are distributed under the [MIT License](LICENSE). External dependencies and vendor CAD retain their own licenses.

## Development history

## 0.3.0 (4 Dec 2026)
text-to-cad (`cad`, build123d) is the CAD runtime. `scripts/cad_bridge.py` brings its exact interference (poses + joint sweeps), joint stops and per-state meshes into the harness checks and the PDM explorer. Telemetry off. See references/toolchain.md and checks.md.

## 0.4.0 (4 Dec 2026)
Release to print: "HW is unforgiving". New `scripts/cable_plan.py` (cables.json: plug bodies, pull space, routes, lengths vs stock, per mechanism state) and `scripts/bambu_3mf.py` (one Bambu Studio .3mf per plate in print orientation; refuses without G2 pass, drafts are prefixed DRAFT_NOT_RELEASED_). Fit coupons for every bought-part pocket, G2 as the release gate, bought-parts updated with the measured Luxonis V2 modules, VEMONT hub, round display, FFC stock cable; lessons from the v9.2 cable review.

## 0.5.0 (4 Dec 2026)
"Act like a trained engineer": review loop in text and pictures with `section_views.py` (cross sections at every interface and fastener), `fastener_check.py` (every screw/pin/insert/standoff has its pair, engagement, FDM edge distance and wall), `as_built.py` (register of printed parts per baseline, freeze, backwards-compatibility check), references/standards-tabellenbuch.md (ISO 273, DIN 974, ISO 286, ISO 2768, ISO 4762, edge distance/bearing per material and process). Checks only on full-precision meshes.

## 0.6.0 (4 Dec 2026)
Part numbers with revision + version alias (registry template, shown in the explorer and on drawings), IKEA-style assembly instruction PDFs (`scripts/assembly_pdf.py`), standard parts magenta.

- `dfa-review` skill + `scripts/dfa_pass.py` (0.7.0): holistic DFA/print-in-place challenge with part count, assembly time, DFA index and FAIL rules (sheet-metal screws in plastic, inserts where a nut fits, inserts in frozen parts, adjustments set once). Mandatory before G1 and G2.
- 0.7.1: `bom_from_model.py` (parts list generated from the model), `sync_check.py` (G2 gate: model = part numbers = parts list = assembly instructions = STEP), `assembly_pdf.py` reads the generated list, writes a manifest, `focus` crop; template `sources.example.json`.
- 0.8.0: `retention_check.py` (every part held, mandatory G1/G2), `print_export.py` + templates/HOW_TO_PRINT.template.md (print handoff in the artifact), bambu_3mf.py per-object settings (support only under print-in-place parts).
- 0.8.1: `sensor_fov_check.py` (lidar/camera self-occlusion by the rig), lessons on vendor CAD, seated screws and thread depth.
- 0.8.2: `joint_check.py` + rule "pins locate, screws hold" (screw behind every tipping edge, screw between the pins), mandatory at G1/G2.
- 0.8.3: rule "every thread needs a part that may turn" (walk the joining motion); sync_check knows `kit` (print-only parts: STEP + print plate), per-plate printer in print_export.
- 0.8.4: bambu_3mf.py bottom-left fill with overlap check (old rotate fallback could stack parts), single big part centred; HOW_TO_PRINT: two print sets (A1 mini / 256 bed).

## printed-mechanism (0.10.0)
Idea → kinematics → part model → stroke/hardware/tool checks → form pass + branding → two-state PDM baselines → Bambu plate → go-gate, for small mechanisms around a bought actuator. Template: `templates/servo-mechanism/` (OBX-G-100 mini parallel gripper on the Feetech STS3215).
