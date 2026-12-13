# Stereo workspace visibility

Use this check alongside the harness frustum and sensor scans. A claw can occupy a large part of an image while leaving the pick point visible. Conversely, two cameras can each see half the samples with zero overlap.

Run `python -B scripts/stereo_workspace.py scene.json --json visibility.json` with the harness requirements installed. The optional VTK backend accelerates dense CAD meshes. Run `python -B scripts/test_stereo_workspace.py -v` for the synthetic regression cases.

## Example scene

The parameters below are synthetic. Replace all coordinates, angles and part names with the design under review.

```json
{
  "poses": {"closed": "meshes/closed", "open": "meshes/open"},
  "cameras": {
    "left":  {"origin": [-30,0,0], "axis": [0,0,1], "half_deg": 35, "ignore": ["glass_L"]},
    "right": {"origin": [ 30,0,0], "axis": [0,0,1], "half_deg": 35, "ignore": ["glass_R"]},
    "rgb":   {"origin": [  0,0,0], "axis": [0,0,1], "half_deg": 25, "ignore": ["glass_C"]}
  },
  "targets": [[-5,0,70], [0,0,70], [5,0,70]]
}
```

- Store each pose as a directory of full-resolution, assembly-registered STL parts relative to the spec. The CLI uses each filename stem as its unique part name. Include the claws, fasteners, cables and any fitted covers. Use one world basis in millimetres. Each fixed camera takes an optical origin and a forward vector normalized by the check. For moving cameras call the function per pose with updated extrinsics.
- `half_deg` bounds a circular cone about the optical axis. Choose a conservative inscribed angle below half of the smaller calibrated horizontal and vertical fields, allowing for cropping, distortion and misalignment. If only diagonal FOV is known, compare several explicit assumptions and report sensitivity. Diagonal FOV alone cannot define this cone.
- Rays terminate at their target. Surfaces intersecting the segment before the last 0.000001 mm block the view. Start at the modelled pupil with any transparent lens surfaces explicitly excluded. Only named `ignore` parts for that camera are skipped. Keep bezels and shrouds separate from lens geometry to detect vignetting. A mixed camera solid excluded wholesale can hide self-occlusion. Check that the ray starts in free space.
- Supply either a shared point list or a dictionary keyed by every pose name to move a sample grid with the grasp. Sample the intended working region at several distances. Samples inside opaque solids count as blocked when rays enter them. The program does not test whether a physical workpiece can occupy the region.

## Python API and output

With `harness/scripts` on the Python path, call `from stereo_workspace import evaluate` then `report = evaluate(poses, cameras, targets)`. In memory, `poses` maps each pose name to a dictionary of part names and world-space `trimesh.Trimesh` objects. Other arguments match the JSON above. The optional `engine` keyword accepts `auto`, `vtk` or `trimesh`. Use `details=False` or CLI `--compact` for summaries only.

Each row in `report["poses"]` contains the sample count `n`, visible `counts` and `percent` by camera, `stereo` for simultaneous left and right, and `triple` for simultaneous visibility from all three. Every percentage uses all samples in that pose. `outside_cone` and nearest opaque `blockers` are disjoint losses. Details include targets, visibility flags and first-hit labels in input order. A null first hit means visible or outside the cone. Read the corresponding visibility flag.

No release gate is implied. Supply `--min-triple 90` only if a 90% requirement applies to every sampled pose. CLI exit codes are 0 for successful evaluation, 1 for an unmet requested threshold, 2 for input errors. These geometric samples do not establish optical focus, calibration, disparity range, texture, depth quality, tolerance margins or coverage between samples.
