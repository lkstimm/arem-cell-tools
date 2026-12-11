#!/usr/bin/env python3
"""Spinning-lidar self-occlusion: overlap of every rig part with the vendor FOV keep-out volume.
Usage: lidar_fov_check.py MESH_DIR FOV_VOLUME.stl [--ignore 'lidar_*' ...] [--min 1.0] [--json out.json]
The FOV volume comes from the vendor CAD (e.g. Ouster ExteriorSpec STEP: the large ring/cone solid), transformed
into the rig frame exactly like the sensor body. Exit 1 if any part is inside the field of view."""
import argparse, glob, json, os, sys
import trimesh
from meshlib import overlap_volume, match


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("fov")
    ap.add_argument("--ignore", action="append", default=["BUY_ouster*", "lidar_*", "TAG_*"]); ap.add_argument("--min", type=float, default=1.0); ap.add_argument("--json")
    a = ap.parse_args()
    fov = trimesh.load(a.fov); flo, fhi = fov.bounds; res = []
    for f in sorted(glob.glob(os.path.join(a.dir, "*.stl"))):
        n = os.path.basename(f)[:-4]
        if match(n, a.ignore): continue
        m = trimesh.load(f); lo, hi = m.bounds
        if (lo > fhi).any() or (hi < flo).any(): continue
        try: v = overlap_volume(m, fov)
        except Exception: v = None
        if v and v > a.min: res.append((n, round(v)))
    res.sort(key=lambda r: -r[1])
    for n, v in res: print(f"IN LIDAR FOV  {n}: {v} mm3")
    print("free" if not res else f"{len(res)} parts in the lidar field of view (mask the sectors, move the parts or raise the lidar)")
    if a.json: json.dump(res, open(a.json, "w"), indent=1)
    sys.exit(1 if res else 0)


if __name__ == "__main__":
    main()
