#!/usr/bin/env python3
"""Tool access check: is there a straight path for the hex key / driver to every screw at the step it is tightened?

Usage: access_check.py MESH_DIR fasteners.json [--json out.json]

fasteners.json:
[{"name": "plate->hub_pod screw 1", "head": [105, -75, 60.6], "axis": [0, 0, -1],
  "tool_d": 6.0, "tool_len": 90, "present": ["*"], "except": ["hub_pod", "plate"]}]
- head: point at the screw head (where the tool tip sits), axis: direction from the head toward the user (tool side).
- tool_d: tool envelope diameter (hex key 2.5 mm: use 6 to allow turning; driver: shaft + hand ~ 25 at the far end).
- present: which parts are already mounted at this step (fnmatch), except: parts the screw itself goes through.
Exit 1 if any tool path is blocked.
"""
import argparse, json, sys
import numpy as np, trimesh
from meshlib import load_dir, overlap_volume, penetration, sample, match, bbox_overlap


def tool_cyl(head, axis, d, L):
    axis = np.array(axis, float); axis /= np.linalg.norm(axis); h = np.array(head, float)
    return trimesh.creation.cylinder(radius=d / 2, segment=[h + axis * 0.5, h + axis * L], sections=24)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("fasteners"); ap.add_argument("--json")
    a = ap.parse_args()
    M = load_dir(a.dir); F = json.load(open(a.fasteners)); out = []; fail = False
    for f in F:
        cyl = tool_cyl(f["head"], f["axis"], f.get("tool_d", 6.0), f.get("tool_len", 90.0))
        hits = []
        for n, m in M.items():
            if not match(n, f.get("present", ["*"])) or match(n, f.get("except", [])): continue
            if not bbox_overlap(cyl, m): continue
            v = overlap_volume(cyl, m)
            if v is None:
                d = penetration(sample(cyl, 600), m) if m.is_watertight else np.zeros(0)
                v = float((d > 0.2).sum())
            if v > 0.5: hits.append([n, round(v, 1)])
        fail |= bool(hits); out.append(dict(name=f["name"], blocked_by=hits))
        print(f"{'BLOCKED' if hits else 'ok     '} {f['name']}" + (f"  <- {hits}" if hits else ""))
    if a.json: json.dump(out, open(a.json, "w"), indent=1)
    print("FAIL" if fail else "PASS"); sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
