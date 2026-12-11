# Print handoff for Bambu Studio

Use the approved PDM artifact for this project and follow the steps for the selected plate.

## 1. Read the manifest

Read `print/manifest.json`, either from the local artifact directory or with the connected artifact reader. It names the baseline, printer, release status and entries for each build plate.

## 2. Check release

- With `release.status` set to `RELEASED`, proceed to prepare the plate for review.
- A draft needs explicit test-print authorization from the project owner. Confirm the named plate and its baseline. The draft keeps its `DRAFT_NOT_RELEASED_` prefix.
- G2 covers fit, clearance, fasteners and print orientation. Report any mismatch between the approved package and the supplied artifact.

## 3. Retrieve the plate

Read the base64 text named by `plates[i].file` and decode it to `plates[i].decoded_name`. Compare its SHA-256 with `plates[i].sha256`. Stop and report a mismatch.

## 4. Review in Bambu Studio

- Open the 3MF and compare the printer, nozzle, filament and process settings with the manifest and plate instructions.
- Preserve the checked orientation, layout and per-object settings. For example, a print-in-place cradle may need tree support while the other parts on the plate use no support.
- Slice and inspect Preview layer by layer. Verify support locations, brims and per-object settings, and review warnings. Ask the print operator to confirm before starting the print.

## 5. Record the result

- Follow the plate notes for support removal and any test motion, such as exercising a print-in-place hinge after clearing supports.
- Report part numbers, revisions, quantities, date, printer, material and any issues to the project owner. Log printed parts in the as-built register and freeze the accepted geometry.
- Check the manifest’s `assembly` entry for the instructions and the `fasteners` list in the PDM file for hardware.
- Ask the project owner before changing geometry, orientation or settings.

## Multiple printer profiles

The manifest may contain equivalent layouts for different printer profiles, for example `A1mini_*` (180 mm) and `Grossbett256_*` (256 mm). Choose one compatible layout per part set and check that Bambu Studio keeps the imported objects on the intended plate.
