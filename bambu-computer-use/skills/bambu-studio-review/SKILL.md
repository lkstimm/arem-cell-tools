---
name: bambu-studio-review
description: Review a local unsliced 3MF through the visible Bambu Studio Prepare and Preview controls, ending before any printer send or start.
---

# Review a Bambu Studio plate

Use this recipe to open one local, unsliced plate, check the scene and settings, run the local slicer, and summarize the resulting layer preview. The toolchain stops at review. Keep the printer disconnected for the example.

## Start from a known file

From `bambu-computer-use/`, stage and inspect the supplied sample.

```sh
python3 harness.py stage examples/plate.json --out ./out --draft
python3 harness.py inspect ./out/DRAFT_NOT_RELEASED_review-plate.3mf
```

Expect two objects named `Layout sample #1` and `Layout sample #2`, `unit: millimeter`, `status: draft`, and `gcode: false`. If they differ, resolve the packaging error before opening the app.

## Review the visible app

Use a normal app launch or the visible Bambu Studio window. If this skill is run by a GUI agent, consult the current visible window or accessibility tree before each action. Never assume a target's coordinates or that a prior selection persisted. Record only the short facts required for the review.

| Step | Visible action | What to verify |
| --- | --- | --- |
| Open | In Bambu Studio use **File > Open Project**, or run `python3 harness.py studio ./out/DRAFT_NOT_RELEASED_review-plate.3mf` on macOS. | The intended plate opens in a new project or an intentionally cleared window. If Studio offers geometry-only import, read the message and use that normal import where appropriate. |
| Inspect | Open **Prepare**. Check **Objects** and the build plate in the viewport. | Two named objects, separated, fully inside the plate. The chosen local printer profile, nozzle, plate type and filament match the intended setup. Reapply settings in Studio if the import dropped them. Do not select or connect a device for this example. |
| Slice | Click **Slice plate** while still in the local project. | Slicing completes and **Preview** appears. If it blocks or warns, record the visible message and review settings before trying again. |
| Read preview | Use the layer slider and visible preview color/line type dropdown. | Check first-layer outlines, parts, supports if planned, disconnected islands or unexpected paths. Read estimates and warnings as slicer output, not measured print results. |
| Return | Leave the project in **Preview** and report. | Note profile, plate/nozzle/filament selection, object count, layer inspection and warning text. A loaded or sliced file does not establish a successful print. |

Stop before **Print plate**, **Send**, any device pairing, account prompt or printer operation. Review other screens only when necessary to resolve the current visible warning. The sample is solely for local review. A human with a released job can choose whether to proceed in the official app outside this recipe.
