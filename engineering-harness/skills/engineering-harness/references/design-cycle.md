# Design cycle: V-model loop + flywheel

**R-FASTENER · Every configuration and revision.** Follow the [fastener review](fastener-review.md). Link each CAD ID to the BOM, assembly stage, joint limits, tool, service route and findings. Embed the complete report in the PDM baseline. An unresolved review blocks plates including drafts and G2 release. The evidence must match the installed meshes, BOM and checker version.

The same discipline as software engineering: a V-model per version, closed into a lying eight (∞), with the lessons flywheel feeding every next turn. Every step leaves a record in `pdm.json` so the artifact shows where the version stands.

```
   REQUIREMENTS ───────────────────────────────── VALIDATION (bench, use, flight)
        ARCHITECTURE (modules, interfaces) ──── INTEGRATION (assembly, cables, sweep/access)
              DETAIL CAD (parts, fits) ──── PART VERIFICATION (fdm, clash, tolerance, coupon)
                         BUILD (print, buy, assemble)
        ↺ second loop: OPERATE → FEEDBACK/FINDINGS → LESSONS → RULES & CHECKS → next REQUIREMENTS
```

## Left side: specify

1. **Requirements (R).** Use case, loads, interfaces that must stay usable, bought parts from inventory, printer, budget, the project owner’s sketch. Each requirement gets an id (`R1`, `R2`...) and a verification method (check script, coupon, bench test, review).
2. **Architecture (A).** Modules and interfaces: mounting pattern, load path, cable plan (every cable from/to, plug type, route), power budget, mass/CoM budget. Interfaces get ids (`I1`...).
3. **Detail CAD (D).** Parametric CadQuery, fits from `fits-and-fdm.md`, print orientation chosen per part.

## Bottom: build

Print sheet, BOM vs inventory, order list, coupon first. Nothing is released to print before gate G2.

## Right side: verify and validate

4. **Part verification (V-D)** against D: `fdm_check`, wall/thin-feature list, tolerance chains, coupon result once printed.
5. **Integration (V-A)** against A: `clash_check` incl. cables and plug envelopes, `sweep_check` per assembly step, `access_check` per screw, interface list checked, mass/CoM.
6. **Validation (V-R)** against R: bench measurement vs model prediction (fit, deflection, calibration repeatability, flight time). Predictions are written down before the test so they can fail.

## Gates (QA reviews)

| Gate | When | Passes when |
|---|---|---|
| G1 design review | after A, before detail work gets expensive | interfaces, cable plan, mass/CoM budget, inventory check agreed |
| G2 release to print | after V-D and V-A | all checks green or waived with reason; renders inspected; baseline frozen |
| G3 build review | after assembly | findings logged (photos, measurements) |
| G4 validation | after bench/use | predictions vs measured; R met or reworked |

Each gate is run as `/eng-review`. For G2 and G4 the review is done by a fresh reviewer that has not produced the design (a separate agent with only the baseline folder and `pdm.json`), so the design is not grading itself.

## Rework

A failed gate produces findings `F#` (what, where, severity, evidence). Each finding is either fixed in a new baseline (parent → child, changelog names the finding) or waived with a reason. Never edit a frozen baseline.

## Flywheel

Every correction from the project owner, a print operator or a failed check becomes:
1. an entry in `lessons.md` (what happened, rule, project, date),
2. where possible a new or sharper automated check in `scripts/` (a lesson that can be checked by code must be),
3. a line in the requirements template for the next project.

The harness version (`plugin.json`) goes up when rules or checks change, and the artifact shows which harness version verified each baseline.
