# PDM artifact standard

Every design is delivered as one artifact per project (not one per version). The artifact is the PDM front end: current baseline in 3D, every older baseline still reachable, BOM with bought parts clearly marked and linked, check results, gate status, findings and open items.

## Project folder on the Mac

```
<project>/
  cad/                 parametric scripts (CadQuery)
  pdm.json             single source of truth (schema: templates/pdm.example.json)
  out/                 current working output (print STLs, render meshes)
  baselines/<v>/       frozen by pdm_baseline.py: STL/STEP, render meshes, model.glb, checks.json, pdm.json, renders, manifest.json (sha256 per file, parent, harness version)
  site/                artifact files built from templates/explorer
```

Never edit a frozen baseline. A change is a new baseline with `parent` and a changelog that names the findings it closes.

## pdm.json essentials

- `project`, `baseline` (current), `harness_version`
- `requirements[]` (id, text, verification), `interfaces[]`
- `printed[]` (name, qty, material, orientation, settings, file, size, support_mm2, bed)
- `bought[]` - every item that is not printed: name, qty, role, mesh name (`BUY_*`), key dims + `dims_status`, `source_url` (required), `datasheet_url`, `price_eur` + `price_date`, `search_term` (Amazon), `inventory_id`
- `fasteners[]` - size, standard, qty, where (same fields as bought)
- `cables[]` - cable plan (see `cables-connectors.md`)
- `checks` - latest script results, with harness version
- `gates[]` - G1-G4 status, date, reviewer, findings
- `findings[]` - id, gate, severity, text, evidence, status (open / fixed in <v> / waived: reason)
- `hold[]` - assumptions waiting for a measurement
- `baselines[]` - version, date, parent, summary, changelog, gate status

## Explorer layout (templates/explorer)

1. Header: project, current baseline, gate status chips, harness version.
2. 3D viewer: orbit; view presets (front, operator, top, under); explode slider; toggles cables / bought parts / variants; **click a part: it turns transparent (x-ray) and its card opens** (name, printed or KAUFTEIL, qty, material or source link, status). Double-click or "isolate" shows only that part; "reset" brings everything back.
3. Baselines: list with date, parent, summary; selecting one loads its model and its BOM (older baselines stay viewable).
4. BOM: printed parts table; bought parts table with a visible KAUFTEIL badge, source link, price + date, dims status, inventory status (have / ordered / to order).
5. Cable plan table.
6. Checks: FDM per part, clashes (solids, cables), access, sweep, tolerance chains, mass/CoM, each with numbers and pass/fail.
7. Findings and HOLD items.

The page reads `pdm.json` and `baselines/<v>/model_glb_b64.txt`; publish with the artifact tool (publish_files), updating the same artifact slug each version.


## Incremental publishing (Lukas, 2 Dec 2026)
- Publish a raw state right after the first build of a version (label "vX.n Rohstand, Checks laufen"), then a new version after every fix round / check run. Never hold back a working model while checks run.
- Explorer template: `baselines/<v>/model_glb_b64.txt` + `pdm.json` (generator example: `templates/make_pdm.example.py`); older baselines stay selectable; tag map and cable list per baseline.
- Link the design log doc (references/design-log.md) from the summary.

## Configurations (2 Dec 2026)
- Alternatives (gripper OR Mojave, handle OR arm flange) are rendered as separate GLBs and listed as separate entries `vX.Y-<config>` in the baseline switcher. The default entry shows the standard configuration only. Never put both alternatives in one view.

## Poses from text-to-cad (0.3.0)
- Each named `mechanism_state` of a jointed assembly gets its own explorer entry `vX.Y-<state>` (meshes from `cad_bridge.py --states`, GLB via `make_glb.py`), exactly like configurations. The default entry is the as-built/standard pose.
- Clashes found by a sweep are listed with their angle range (e.g. "elbow −60° to −25°") in Findings, and the offending pose is shown as its own entry so the reviewer can inspect the geometry.
- The local cad viewer link is for live work only; it is never the delivery.


## Colours in the explorer (Lukas, 4 Dec 2026)
Standard parts (Normteile: screws, inserts, nuts, washers, pins, standoffs; HWS_/HWI_/HWN_/HWW_/HWP_) are always magenta #e6007e, so missing or doubtful hardware is visible at a glance. Printed parts orange, bought parts grey, cables dark, FFC cream (make_glb.py defaults).


## Part numbers, revisions, version alias (Lukas, 4 Dec 2026)
- Every design gets one part number for life: `<PRJ>-P-nnn` printed, `-B-nnn` bought, `-N-nnn` standard part (Normteil, per norm designation incl. size), `-A-nnn` documents (assembly instructions, drawings). All instances of one design share the number.
- Revision letter per design change (A, B, ...), alias = the baseline the revision was released in ("OBX-P-010 Rev B · v9.4"). A change that breaks fit/function with already printed parts = new number, not a new revision.
- Registry in `part_ids.py` (template: templates/part_ids.example.py): pattern on mesh name -> number, name, rev, alias, kind. Every mesh must map (the script lists unmapped names: fix before publishing).
- The explorer shows the number + rev + alias in the info card and a "Teilenummern" table (`pdm.json["part_ids"]`); drawings and the assembly PDF use the same numbers; the as-built register logs number + rev.

## Assembly instructions (IKEA style)
`scripts/assembly_pdf.py` + a steps script per project (templates/assembly_steps.example.py): parts list, 1:1 hardware sheet, one page per step with callouts (qty x number), exploded insertion paths, tools. Document number `<PRJ>-A-001 Rev X · baseline`. Publish it with the artifact. Look at every page before handing it out.
