# AREM Labs print harness

Prepare one reviewed FDM plate from revisioned geometry. Keep the 3MF, profile checksums, sliced toolpath and release state together. The optional OctoPrint adapter can upload a reviewed job and follow its status when an operator explicitly invokes it.

## Run the offline walkthrough

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -B demo.py build/demo --verify-adapter
```

The walkthrough creates a 16 × 16 × 3 mm coupon, packs it into a draft 3MF for the A1 mini envelope, parses a 12-segment fixture and writes `plate.json`, `dry-run.json` and `toolpath-preview.png`. The test flag runs six offline tests, including a test slicer executable and a fake OctoPrint server bound to `127.0.0.1`. The fixture cannot pass the submission gate. Skip `--verify-adapter` if your sandbox disallows opening a local listening port.

## Prepare a real plate

Provide STL geometry in millimetres and a JSON file such as the following. STL paths are local to the specification. `rotation` lists X, Y and Z degrees for the reviewed print orientation.

```json
{
  "printer": "a1mini",
  "plate": "fit-coupons",
  "settings": {"wall_loops": 4, "sparse_infill_density": "25%", "enable_support": 0},
  "parts": [{"name": "COUPON-A", "stl": "coupon.stl", "qty": 2, "rotation": [0, 0, 0]}]
}
```

```sh
python harness.py prepare plate-spec.json build/plate --draft
```

Preparation validates closed, positive-volume, single-body meshes, records contact and overhang heuristics, and checks X/Y/Z envelope and clearances. The bottom-left packer tries 0° and 90° bed rotations and centres the final group. The resulting 3MF holds millimetre geometry, build transforms and supported per-object settings. `plate.json` records bounding boxes, source and output SHA-256, printer and release status. Exact bed exclusions, purge areas and collision geometry are handled in the slicer/operator review. A maximum of 40 objects per plate and 32 MiB per STL are implemented limits.

To prepare a release, replace `--draft` with `--pdm pdm.json`. The reviewed PDM record must supply a named `baseline`, `gates.G2` of `pass` or `pass with waivers`, and the matching part IDs in `released`. An absent or failed gate produces no release. Use one job directory per plate/revision.

## Slice and review

Open the 3MF in an installed slicer with the selected machine, process and filament. For the Orca CLI workflow, pass the owner's installed executable and the three exported JSON settings files. The harness executes only **file output** under `slice`.

```sh
python harness.py slice build/plate/plate.json \
  --executable /path/to/OrcaSlicer \
  --machine machine.json --process process.json --filament filament.json
python harness.py inspect build/plate/plate.json build/plate/slice.gcode
python gcode_preview.py build/plate/slice.gcode build/plate/toolpath-preview.png --bed 180
```

The `slice` command records hashes of the three exact profiles and the single G-code output in `slice.json`. For manual slicing, save the G-code alongside `plate.json`. Check the actual printer, nozzle, material, support, first layer, travel and plate in the slicer's own preview. The secondary plot interprets supported Bambu/Orca millimetre extrusion moves, including I/J arcs. It skips marked custom/start/end sections. Its support analysis and envelope check are geometric heuristics. Neither verifies heater commands, tool changes or firmware behaviour.

Only approving a released, non-fixture artifact after inspecting the slicer preview produces `review.json`.

```sh
python harness.py review build/plate/plate.json build/plate/slice.gcode \
  --reviewer 'Workshop operator' --profile 'Verified machine and material profile' \
  --checked-slicer-preview
```

## Submit through the documented OctoPrint API

For an OctoPrint-controlled printer you own, supply `OCTOPRINT_URL` and `OCTOPRINT_API_KEY` from the environment, using an app-specific key with the required file/job permissions. The origin uses HTTPS or HTTP on loopback. `submit --live` rechecks the prepared 3MF and reviewed G-code hashes, checks `GET /api/job`, and uploads to local storage under a checksum-derived name. Its default upload does not select or start the job. A human with a clear bed can explicitly add `--start --bed-clear` and a bounded `--monitor-seconds`. The client preserves OctoPrint authorisation, uses its documented response flags, and records the local attempt in `submission.json`. Check the dashboard if a request is interrupted and after a job leaves its active state. A status transition is not evidence that the printed part passed inspection.

The Bambu Studio interaction lives in the separate `bambu-computer-use/` project. This adapter does not impersonate a Bambu printer, install vendor software or move a printer outside the authorised OctoPrint job workflow.

- [3MF Core Specification](https://3mf.io/spec/core-v1-3-0/)
- [OrcaSlicer source and CLI project](https://github.com/OrcaSlicer/OrcaSlicer)
- [OctoPrint file upload and selection](https://docs.octoprint.org/en/main/api/files.html#upload-file-or-create-folder)
- [OctoPrint job status](https://docs.octoprint.org/en/main/api/job.html#retrieve-information-about-the-current-job)
