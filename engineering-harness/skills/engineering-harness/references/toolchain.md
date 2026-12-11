# Toolchain

- **Mesh checks:** use a project Python environment with NumPy and trimesh. Add manifold3d for booleans, SciPy for spatial checks and Matplotlib for plots, sections and PDFs. Form rounding also needs scikit-image and Shapely. Tag generation requires an OpenCV build with `cv2.aruco`. Run each script with `--help` for its inputs.
- **CAD:** install build123d for the printed-mechanism examples or CadQuery for legacy models that import it. Keep the existing project environment for a legacy baseline and port it only when the design is revised. Record the version and interpreter in the baseline.
- **Data:** keep CAD and check outputs in their project directory. Put private inventory, vendor STEP, and project credentials in separate, user-supplied locations. Examples use paths relative to their project directory.
- **Renders:** use quick Matplotlib views for first review and the built explorer for exploded views, close-ups and final inspection. Playwright is optional for browser screenshots. The explorer template pulls its pinned Three.js dependency and fonts over the network. A project can use its own licensed local copies where offline access is needed.
- **Large booleans:** use manifold3d with trimesh for mesh checks on complex shells.
- **Vendor models:** get the required revision from the applicable vendor or source repository and check its terms before publishing derived files. For an ECO65 project, the RealMan model repository ships an ECO65 directory.

## Running and sharing

- Run scripts directly in the project environment. On a remote shell with a short timeout, use a background job with a log and a completion marker, then poll for both the exit status and the expected artifacts.
- Keep script filenames distinct from standard library module names, for example avoid `inspect.py`.
- Open the PDM explorer through a local HTTP server. For a connected artifact destination, stage only the intended export folder, review the exported files, and publish to the project’s authorized slug with its current baseline or base version. Give an external viewer the approved artifact link.

## text-to-cad (default CAD runtime since harness 0.3.0)

- Install the separate text-to-cad CLI and make `cad` available on `PATH`. Its kernel environment is separate from the Python environment that runs the harness checks. In Claude Code, the text-to-cad plugin supplies the CAD, vendor STEP and drawing tools.
- Harness calls set `CAD_TELEMETRY=0 DO_NOT_TRACK=1 CAD_UPDATE_CHECK=0`. Use `cad telemetry status` to check the local setting. Pin and record the CLI release when freezing a baseline. `cad model inspect` reports the engine under `closure.engine`.
- Run `cad server start`, then `cad run src/<model>.py`. Open the returned local viewer URL for live review. Treat the URL as local workspace data and use the PDM explorer for the deliverable.
- Allow extra time for the first build of a fresh CAD kernel. Check its output before running downstream mesh checks.
- For new projects, define models in `src/*.py` as `@model` functions (build123d, millimetres, Z up). Keep labels identical to mesh names: printed parts plain names, bought parts `BUY_*`, cables `BUY_cable*`/`BUY_ffc*`/`BUY_plug*`, fastener heads `fast_*`. Use build123d joints and named `mechanism_state` poses. Read vendor STEP via `step.read`; if the runtime requires conversion, use `cad step export vendor.step vendor.xbf`.
