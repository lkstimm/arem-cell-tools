# Verify every fastener path

Use this review at G1, for each CAD revision and configuration, and before any plate or G2 release. Add requirement `R-FASTENER` to the project. Carry open findings forward by ID. A new stage, tool, wire route, part, tolerance, alternative supplier or revised joint changes the evidence.

## Start with the actual assembly

1. Read the installed harness version, lessons and as-built register. Reconcile every physical screw, pin, sleeve, nut, insert, washer and retainer with the CAD, BOM and assembly steps. Include supplied hardware at the interfaces. A delivered unit can stay closed only with documented boundaries and a source for its interface. Model installation aids and obstacles, including adjacent parts, connectors, wiring, fixtures and the mounting surface.
2. Export a flat directory of full-resolution, closed, installed `.stl` files in mm with unique stems. Keep each physical item separate. Use the same named parts and reference frame for the PDM, mating datums, sections, motion studies and service state. Use `fasteners[].mesh` for hardware with a name or comma-separated shell patterns. A grouped line with `qty` must resolve to that many unique meshes. Mark bought hardware with `fastener: true`. Conventional hardware names also trigger checks. Use `fastener_required: true` for any atypical naming. Missing CAD or an empty register for a real connection is a blocker.
3. Build one plan per variant from the assembly order. The [example](../../../examples/fastener-plan.json) describes a synthetic coupon. Inspect every seat in section. Record the dimension source, tolerance stack, actual drive, stock length, insert installation space and counter-tool. Trial the real tool and hand posture at the narrowest approach. Document a failed case as well as a nominal case for new joint types.

## Plan fields

- `revision` identifies the exact intended baseline. Each entry in `stages` has a unique `id`, a physical `pose` description and a complete list of mesh IDs in `present`, including the fastener being installed. Use separate stages for successive operations. Members accumulate. `after` defaults to the preceding stage. For an independent bench assembly use `after: []` with a `bench` description. Join every branch via `after` before completion. List later fitted parts in `after_last` with a reason per ID.
- Optional per-stage `transforms` map each affected ID to a right-handed rigid 4×4 matrix from its installed coordinates, translation in mm. Preserve the actual joint pose and fixture constraints. The optional `service` entry contains **all** IDs in `present` and optional transforms. Omit the entry to use the whole installed assembly. Verify the transition to each pose with a separate motion and cable sweep.
- `items` maps each primary mesh ID to `kind` (screw, pin or sleeve), first installation `stage`, `seat` and `mate` mesh IDs. In installed coordinates, `head` is the centre of the outer end face and `axis` the outward unit vector. Insertion proceeds opposite that vector. Use `seat_type` flat, cone or running. Set `seat_gap_mm` to zero except for positive running clearance on a pin or sleeve. Set `seat_travel_mm` to zero except for a measured recess over a conical head. Inspect the working face of a countersink. A top edge alone cannot support it.
- Identify the actual `drive`. Measure `tool_d` across the rotating envelope, `tool_length` to the handle, `handle_d`, `handle_length` and `hand_d`. For a pin use the insertion aid. Set positive `reserve_mm` from process tolerances and approach uncertainty. Record any extensions, fixtures or retention aids in the assembly steps and BOM.
- Use `service_policy` direct if the part must come out in the assembled state. For reverse disassembly write `removal_sequence` with the operations and pose, plus `remove_before` as a list of the exact later part IDs in removal order back to the tested stage. Verify each removal operation and the return to that stage. Keep the fully assembled obstructions visible in the service instructions.
- Each `joint` needs evidence for `source`, `pairing`, `fit`, `rotation_or_insertion`, `counterhold` and `seat_strength`. Give the worst-case `engagement_mm`, `tip_gap_mm`, `bearing_mm2` and a design minimum for each with prefix `min_`. Specify load, creep and bearing pressure for the chosen material and print orientation. For special heads set `special_head` on the item, calculate `stock_bearing_mm2` and document `bearing_review` in the joint. Set `joint.verified` true only after checking the referenced evidence. These engineering judgments require independent review.
- Use `supports` for associated hardware. Specify the primary `owner` ID, `role` (washer, spacer, nut, insert or retainer), `insertion`, `retention`, `access`, `source` and `verified`. Show the insertion path, iron, press or counter-wrench and withdrawal in sections. Treat unresolved support access as a finding.

## Run and archive

Run from the plugin root. The first command creates a new disposable example. For a real project use that project's reviewed inputs.

```sh
python scripts/test_fastener_gate.py --fixture demo
python scripts/fastener_gate.py build demo/pdm.json demo/plan.json --meshes demo/meshes --out demo/review.json
```

The example intentionally returns code 2 with HOLD for unverified joint data. Continue with the archive step after reading this result. The demo has a simplified bought base and no helical thread. A malformed plan or obsolete evidence returns 1. Read every finding. Have the project generator embed the complete review object in `pdm.json` as `fastener_review`. A held study may be frozen with G1 rework, G2 hold and `released: []`. Set the plan revision to the incoming version when freezing. Keep findings and the tool and service instructions visible in PDM. Use a new baseline for fixes.

```sh
python - <<'PYTHON'
import json
from pathlib import Path
p = Path("demo/pdm.json")
data = json.loads(p.read_text())
data["fastener_review"] = json.loads(Path("demo/review.json").read_text())
p.write_text(json.dumps(data, indent=2))
PYTHON
python scripts/pdm_baseline.py demo coupon-v1 --summary "Synthetic seat review" --meshes meshes
python scripts/fastener_gate.py check demo/pdm.json --meshes demo/meshes
python scripts/verify_history.py demo
```

Use the regular QA specification with `pdm` and `fastener_state` pointing to the matching installed state. QA, plate generation and export replay the review. Unresolved paths or missing evidence block even a draft. For an approved baseline run the check with `--release`. It requires G1 and G2 pass and a matching latest frozen record. Retain the actual baseline directory including its manifest, PDM and installed meshes. On each plate use the exact printed BOM name or part ID together with its matching mesh stem. For combined print masters use the reviewed master stem for both. Exclude all bought hardware from the plate. The print tools also check the part list and the 3MF contents. Integrity hashes identify changes. They do not authenticate the reviewer.

## What the result means

Read each row's `details.assembly` and `details.service`. Review the limiting IDs, axial stations, gap, tip, seat samples, cone diagnostics, unresolved surfaces and seated overlaps. The geometry check sweeps the rotation envelope including the tip and tests the straight driver, handle and a cylindrical hand proxy. Seat sampling uses 0.01 mm numerical tolerance. Determine manufacturing allowances independently. Open surfaces can leave an apparent collision unresolved. Obtain closed supplier geometry or inspect the actual hardware before clearing it.

Keep the existing pairing, retention, strength, fit, tolerance, cable, motion and print checks. Confirm tightening torque, thread condition, preloads, access with a real hand, angled motions, hot insert tools, service order and actual fit separately. Record the bench result and as-built revision. A path calculation alone cannot establish those facts.


## Regression lessons

A blade can fit where a moving head catches. A nominally clear head can float above its seat. Changing the blade length changes hand access. A later cover can prevent direct removal. Reproduce each failure independently, retain the first blocked revision and link the corrected case to it.
