# PDM baseline explorer

Keep a mechanical assembly’s model, parts list and review state together. The browser explorer opens an assembled or exploded GLB, resolves mesh names to part records and switches between frozen revisions of the geometry, BOM, checks and findings.

## Run the inspection fixture

Requires Python 3, Node.js/npm and a WebGL-capable browser. No accounts or API keys are required.

```sh
npm install --ignore-scripts
python3 scripts/make_example.py
python3 -m http.server 8788 --bind 127.0.0.1
```

Open [the local demo](http://127.0.0.1:8788/demo/). The example opens at v0.2. Move **Explosion** to separate the parts, click the orange **reference stop** for the part record and click twice to isolate it. **Alles zeigen** restores visibility. Switch the **Baseline** picker to v0.1 to compare the earlier stop and finding F1. The bottom of v0.2 shows a draft print handoff with zero plates.

The generator refuses to overwrite an existing demo. For another run, use `python3 scripts/make_example.py --output demo-r2` and open `/demo-r2/`.

## Use the template with your own assembly

1. Serve `explorer/index.html` over HTTP with a current `pdm.json` beside it. Use the generated `demo/pdm.json` as a reference. Export a binary GLB from your CAD workflow with stable node names that match the `mesh` entries for printed, purchased or fastening parts. A `*` in a mesh entry matches a group of similar nodes.
2. Enter each review result, finding and gate in `pdm.json`. To freeze a revision, run the command below against the viewer’s folder. The source GLB and separate checks file can be anywhere on your local filesystem.
3. The script writes `baselines/<version>/` with `pdm.json`, `model.glb`, a Base64 transport copy `model_glb_b64.txt`, optional `checks.json` and a SHA-256 `manifest.json`. It also updates the current document and preserves older snapshots. Commit the entire folder in one change, then deploy it together.

```sh
python3 scripts/pdm_baseline.py demo v0.3 \
    --model ./my-assembly.glb \
    --checks ./assembly-checks.json \
    --parent v0.2 \
    --summary "Describe the geometry or review change"
```

For static hosting, generate or copy the example to the hosted directory and set the library prefix. For instance `python3 scripts/make_example.py --output public/explorer --three-prefix /vendor/three/` points the import map at an existing same-origin Three.js 0.162.0 tree. Preserve the upstream license along with the Three.js build and imported modules. The explorer uses no remote API or CDN at runtime.

The print tab appears when `print/manifest.json` declares the selected baseline. The example contains a draft status and [the handoff instructions](examples/HOW_TO_PRINT.md). See [provenance](PROVENANCE.md) and [the MIT license](LICENSE).
