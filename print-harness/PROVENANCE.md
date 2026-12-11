# Print harness provenance

These files package the AREM Labs engineering and print workflows from the local 11 December 2026 snapshots under the repository's MIT licence for original AREM code.

| Staged source | Provenance |
|---|---|
| `plate.py` | Adaptation of `engineering-harness/scripts/bambu_3mf.py`. Keeps largest-footprint-first bottom-left packing with 0°/90° rotation, spacing and group centring, G2 release and per-object 3MF settings. |
| `fdm_check.py` | Existing engineering-harness mesh and overhang checks, with direct oriented-mesh support and a stricter closure check. |
| `gcode_preview.py` | Existing engineering-harness feature and unsupported-path visual QA. Updated extrusion parsing for positioning/extrusion modes and explicit custom sections. |
| `harness.py` | Portable adaptation of the SHA-256 plate interface in `print_export.py` and the workstation bridge's documented local Orca slice flow. |
| `octoprint.py` | New API-key implementation of the original bridge's upload/status capabilities using the documented OctoPrint API. The workstation bridge itself is not distributed. |
| `demo.py` and `tests/` | Original synthetic, geometric fixture, subprocess stand-in, and HTTP stub for reproducibility. |

Dependencies are installed independently and retain their upstream licences and notices. No slicer distribution, vendor profile, private job data, vendor reference CAD, or printer configuration files are bundled. The website playback is a separate visualization of sliced motion geometry extracted locally from AREM's existing OBX-G-100 v0.6 draft Plate B slice. The private source file and its metadata remain outside the repository.

- [NumPy licence and bundled notices](https://github.com/numpy/numpy/blob/main/LICENSE.txt)
- [Trimesh MIT licence](https://github.com/mikedh/trimesh/blob/main/LICENSE.md)
- [Matplotlib licence](https://matplotlib.org/stable/project/license.html)
- [SciPy licence](https://github.com/scipy/scipy/blob/main/LICENSE.txt)
- [OrcaSlicer AGPL upstream](https://github.com/OrcaSlicer/OrcaSlicer)
- [Bambu Studio AGPL upstream](https://github.com/bambulab/BambuStudio)
