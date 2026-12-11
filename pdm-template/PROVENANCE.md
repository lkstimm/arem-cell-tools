# Provenance

The AREM code and original example in this directory use the MIT license. The extraction is based on the `engineering-harness` export, version 0.12.1, credited to Lukas Timm.

- `explorer/index.html` derives from upstream `templates/explorer/index.html`. SHA-256 before adaptation `556dd03204f785a1c1aeb2bc8fec1aa09bc643d8224ac2d2e2b9be3963e8db60`. The adaptation resolves local Three.js, binds each older model to its own record, restricts links to web URLs, handles load failures and displays optional print-manifest status.
- `scripts/pdm_baseline.py` derives from upstream `scripts/pdm_baseline.py`. SHA-256 before adaptation `5e9930245e0d1a5ac8da923a3325294bbde701bca991b582dcbe0c03162f9ea8`. The standalone version takes the matching local binary GLB and stages the frozen record before publishing it on disk.
- `examples/fixture.input.json` and `scripts/make_example.py` contain a newly authored illustrative bench fixture. It has no real order, customer, supplier, production revision, inventory record, price, machine or printing data.

[Three.js 0.162.0](https://github.com/mrdoob/three.js/tree/r162) is an external pinned dependency under its upstream MIT license. It is installed from npm and is outside the AREM copyright notice. Preserve its own license when self-hosting any of its modules.
