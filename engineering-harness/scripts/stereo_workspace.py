#!/usr/bin/env python3
"""Sample occlusion of a workspace seen from three fixed cameras. Units are mm.

See ../stereo_workspace.md for the input contract and interpretation.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
import trimesh

try:
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    from vtkmodules.vtkCommonCore import mutable, vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData, vtkStaticCellLocator
    HAVE_VTK = True
except ImportError:
    HAVE_VTK = False

HEADS = ("left", "right", "rgb")
EPS = 1e-6  # mm, solely to avoid counting the sampled target surface as its own blocker


def _index(mesh, engine):
    """Return a callable giving the distance to the first hit on each segment."""
    if engine == "trimesh":
        def cast(origin, points):
            result = np.full(len(points), np.inf)
            for i in range(0, len(points), 32):
                vector = points[i:i+32] - origin
                vector /= np.linalg.norm(vector, axis=1)[:, None]
                _, rays, xyz = mesh.ray.intersects_id(
                    np.tile(origin, (len(vector), 1)), vector,
                    multiple_hits=False, return_locations=True)
                if len(rays):
                    result[i+rays] = np.linalg.norm(xyz-origin, axis=1)
            return result
        return cast

    pts, cells, poly = vtkPoints(), vtkCellArray(), vtkPolyData()
    pts.SetData(numpy_to_vtk(np.asarray(mesh.vertices, dtype=np.float64), deep=True))
    cells.SetData(3, numpy_to_vtkIdTypeArray(np.asarray(mesh.faces, dtype=np.int64).ravel(), deep=True))
    poly.SetPoints(pts)
    poly.SetPolys(cells)
    locator = vtkStaticCellLocator()
    locator.SetDataSet(poly)
    locator.BuildLocator()

    def cast(origin, points):
        result = np.full(len(points), np.inf)
        t, sub, cell = mutable(0.), mutable(0), mutable(0)
        x, uvw = [0.]*3, [0.]*3
        for i, point in enumerate(points):
            if locator.IntersectWithLine(origin, point, 1e-9, t, x, uvw, sub, cell):
                result[i] = np.linalg.norm(x-origin)
        return result
    return cast


def _camera(c):
    p, axis = [np.asarray(c[name], dtype=float) for name in ("origin", "axis")]
    angle = float(c["half_deg"])
    ignore = c.get("ignore", [])
    if p.shape != (3,) or axis.shape != (3,) or not np.isfinite([p, axis]).all():
        raise ValueError("origin and axis must be finite xyz triples")
    if np.linalg.norm(axis) == 0 or not 0 < angle < 90:
        raise ValueError("use a nonzero optical axis and a circular half-angle in (0,90)")
    if not isinstance(ignore, (list, tuple, set)) or not all(isinstance(k, str) for k in ignore):
        raise ValueError("ignore must be a list of exact part names")
    return p, axis/np.linalg.norm(axis), angle, set(ignore)


def _head(meshes, index, camera, points, engine):
    origin, axis, half, ignore = camera
    unknown = ignore.difference(meshes)
    if unknown:
        raise ValueError(f"unmatched ignored part(s): {sorted(unknown)}")
    if len(ignore) == len(meshes):
        raise ValueError("all parts ignored")
    delta = points-origin
    distance = np.linalg.norm(delta, axis=1)
    if np.any(distance <= EPS):
        raise ValueError("target at camera origin")
    cosine = (delta @ axis)/distance
    inside = cosine >= np.cos(np.radians(half))-1e-12
    nearest = distance - EPS
    hits = np.full(len(points), None, dtype=object)
    # Reject only segment boxes completely outside a part box. Cast against
    # every full-resolution triangle for remaining candidates via the index.
    low, high = np.minimum(origin, points), np.maximum(origin, points)
    for name in sorted(meshes.keys()-ignore):
        mesh = meshes[name]
        lo, hi = mesh.bounds
        ids = np.flatnonzero(inside & np.all((low <= hi+EPS) & (high >= lo-EPS), axis=1))
        if not len(ids):
            continue
        if name not in index:
            index[name] = _index(mesh, engine)
        lengths = index[name](origin, points[ids])
        closer = lengths < nearest[ids]
        nearest[ids[closer]] = lengths[closer]
        hits[ids[closer]] = name
    return inside, hits


def evaluate(poses, cameras, targets, *, details=True, engine="auto"):
    """Return a JSON-compatible report. No coverage target is presumed."""
    if not poses or set(cameras) != set(HEADS):
        raise ValueError("provide at least one pose plus left, right and rgb cameras")
    if isinstance(targets, dict) and set(targets) != set(poses):
        raise ValueError("per-pose target keys must match pose keys")
    if engine == "auto":
        engine = "vtk" if HAVE_VTK else "trimesh"
    if engine not in ("vtk", "trimesh") or (engine == "vtk" and not HAVE_VTK):
        raise ValueError(f"unsupported or unavailable engine {engine}")
    cams = {head: _camera(cameras[head]) for head in HEADS}
    base = np.linalg.norm(cams["left"][0]-cams["right"][0])
    if base <= EPS:
        raise ValueError("the stereo origins coincide")
    result = {
        "units": "mm", "engine": engine, "baseline_mm": float(base),
        "scope": "Sampled geometric sight lines through opaque mesh surfaces. "
                 "Assumed inscribed circular cones. Diagonal FOV alone is insufficient. "
                 "Focus, calibration, distortion, depth validity and unsampled positions are untested.",
        "cameras": {h: dict(origin=p.tolist(), axis=a.tolist(), half_deg=f, ignore=sorted(skip))
                    for h, (p, a, f, skip) in cams.items()},
        "poses": {}
    }
    for pose, meshes in poses.items():
        if not meshes:
            raise ValueError(f"{pose}: no assembly parts")
        for k, mesh in meshes.items():
            if (not isinstance(mesh, trimesh.Trimesh) or not len(mesh.faces)
                    or not np.isfinite(mesh.vertices).all()):
                raise ValueError(f"{pose}: invalid or empty mesh {k}")
        points = np.asarray(targets[pose] if isinstance(targets, dict) else targets, dtype=float)
        if points.ndim != 2 or points.shape[1] != 3 or not len(points) or not np.isfinite(points).all():
            raise ValueError(f"{pose}: use a nonempty array of finite xyz points")
        index, visible, blockers, outside, first = {}, {}, {}, {}, {}
        for h, camera in cams.items():
            inside, hits = _head(meshes, index, camera, points, engine)
            visible[h] = inside & (hits == None)  # noqa: E711 (elementwise)
            outside[h] = int((~inside).sum())
            blockers[h] = dict(Counter(n for n in hits if n is not None))
            if details:
                first[h] = hits.tolist()
        visible["stereo"] = visible["left"] & visible["right"]
        visible["triple"] = visible["stereo"] & visible["rgb"]
        counts = {k: int(v.sum()) for k, v in visible.items()}
        row = dict(n=len(points), counts=counts, percent={k: 100*v/len(points) for k,v in counts.items()},
                   blockers=blockers, outside_cone=outside)
        if details:
            row.update(visible={k: v.tolist() for k,v in visible.items()}, first_hit=first,
                       targets=points.tolist())
        result["poses"][pose] = row
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path, help="JSON with poses, cameras and targets")
    parser.add_argument("--json", type=Path, help="save report, otherwise write it to stdout")
    parser.add_argument("--compact", action="store_true", help="omit per-point data")
    parser.add_argument("--engine", choices=["auto", "vtk", "trimesh"], default="auto")
    parser.add_argument("--min-triple", type=float, help="minimum triple percentage in EACH pose")
    args = parser.parse_args()
    if args.min_triple is not None and not 0 <= args.min_triple <= 100:
        parser.error("--min-triple must be between 0 and 100")
    try:
        spec = json.loads(args.spec.read_text())
        poses = {}
        for pose, path in spec["poses"].items():
            folder = args.spec.parent / path
            files = sorted(p for p in folder.iterdir() if p.suffix.lower() == ".stl")
            meshes = {p.stem: trimesh.load(str(p), force="mesh", process=False) for p in files}
            if len(meshes) != len(files):
                raise ValueError(f"{pose}: duplicate part names")
            poses[pose] = meshes
        r = evaluate(poses, spec["cameras"], spec["targets"], details=not args.compact,
                     engine=args.engine)
        failed = []
        if args.min_triple is not None:
            failed = [p for p, row in r["poses"].items() if row["percent"]["triple"] < args.min_triple]
            r["gate"] = dict(min_triple_percent=args.min_triple, failed_poses=failed)
        payload = json.dumps(r, indent=2, allow_nan=False)
        if args.json:
            args.json.write_text(payload+"\n")
        else:
            print(payload)
        return int(bool(failed))
    except (OSError, ValueError, TypeError, KeyError) as err:
        parser.error(str(err))


if __name__ == "__main__":
    raise SystemExit(main())
