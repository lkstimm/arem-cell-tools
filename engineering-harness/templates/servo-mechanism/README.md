# OBX-G-100 servo mechanism template

This is the historical v0.4 mini parallel gripper example from Engineering Harness 0.12.1. It retains the earlier v0.1 kinematics and v0.2 truss and wordmark helpers. The v0.4 body uses an I-beam truss, six M4 insertion and hex-key channels, flange pockets, SDF rounding and an engraved part ID.

## Run the example

Use Python 3.12. Install the example dependencies in a virtual environment.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install build123d manifold3d==3.5.5 numpy trimesh scipy scikit-image matplotlib shapely fast-simplification pillow
```

Obtain [STS3215_03a.step from TheRobotStudio's SO-ARM100 repository](https://github.com/TheRobotStudio/SO-ARM100/blob/main/STEP/SO100/STS3215_03a.step). Place it in `inputs/STS3215_03a.step` next to these scripts, or set `AREM_SERVO_STEP` to your own local copy. Keep the upstream model in its original coordinate frame. The gripper fits are defined against that frame. The STEP is a separately sourced dependency.

By default the scripts use `output/` next to this README. Set `AREM_SERVO_OUTPUT` to put generated files elsewhere. The text tools use Matplotlib’s DejaVu Sans Bold if no font file is specified. To reproduce the original engraving outlines, set `AREM_SERVO_FONT` to a local Inter ExtraBold font file.

```sh
python check4.py
python rend4.py
python sections.py
python glb.py
python export_print.py
```

- `check4.py` builds the v0.4 body, jaws, cap, bezel and servo mesh in `output/out4/`. It reports stroke and hardware collisions, installation clearances and gear-overlap checks for review.
- `rend4.py` and `sections.py` write a four-view image and interface sections in `output/`.
- `glb.py` writes two browser views at closed and open positions under `output/mgsite/`. To view them, run `python -m http.server 8789 --bind 127.0.0.1 --directory output/mgsite` and open [the local explorer](http://127.0.0.1:8789/). The original explorer imports Three.js 0.160.0 from jsDelivr. Its optional print-download section uses Claude's artifact interface when selected.
- `export_print.py` writes draft STLs in `output/print/`. The exit of a geometry export does not release a print. Review the check report, fit, orientation and G2 state for your own configuration.

Pass `--legacy-v01` to `glb.py` or `export_print.py` to use the retained v0.1 geometry and separate output directories.
