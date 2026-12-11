# Bambu Studio computer-use harness

Stages local STL meshes into a reviewable, **unsliced** `.3mf`, then gives a human or GUI agent the exact checkpoints to inspect and slice it in Bambu Studio. Python 3.10+ and its standard library are enough for the offline example. Bambu Studio is installed separately for the GUI review. [Bambu Studio releases](https://github.com/bambulab/BambuStudio/releases)

## Try the offline sample

```sh
python3 harness.py stage examples/plate.json --out ./out --draft
python3 harness.py inspect ./out/DRAFT_NOT_RELEASED_review-plate.3mf
```

The first command arranges two 24 × 12 × 5 mm sample blocks on a modeled 180 × 180 mm plate, centered with a 7 mm gap, and writes the local project. It also reports each object's placement. The second reports `millimeter`, the two object names, `draft`, and `gcode: false`. A repeated run should use a new output directory or an intentionally cleared prior output.

```sh
python3 harness.py studio ./out/DRAFT_NOT_RELEASED_review-plate.3mf
```

The third command is an optional macOS handoff. On other platforms, open the file from Bambu Studio. Continue with the [visible Studio review recipe](skills/bambu-studio-review/SKILL.md). The recipe inspects **Prepare**, runs **Slice plate** locally, then checks **Preview** and its warnings. Printer profiles, filament, plate settings, and support choices are confirmed in the app. A standard 3MF import may retain geometry but drop slicer options.

## Use your own meshes

Use `examples/plate.json` as a template. STL paths are relative to the spec unless absolute. STL inputs must already be in the intended print orientation. The layout may turn each part by 90° in the build plane. It checks footprint bounds and spacing and can stop if its placement heuristic cannot find a fit. The width and depth describe a simplified rectangular footprint. Check any actual keep-out regions, brim space, Z clearance, support and printability in the slicer.

The source engineering workflow distinguishes drafts from work cleared at a G2 engineering review. If you have a release record, pass `--pdm` instead of `--draft`; the tool checks `gates.G2` and the `released` list for the corresponding names. The project still opens unsliced for review either way. The harness writes 3MF files locally. The slicer runs only when the reviewer selects the normal UI action. The provided sample workflow ends in Preview, with device operations outside its scope.

## Provenance

This portable release adapts the AREM engineering-harness exporter (`bambu_3mf.py`) and the native Studio handoff in the lab’s plate preparation tool (`bambu_plate.py`). It supplies a new public sample, an inspection command and a reusable GUI recipe. It uses standard 3MF geometry and local package metadata. It does not bundle Bambu Studio, printer profiles or private lab configurations. AREM-authored source in this release is MIT licensed. [License](../LICENSE)
