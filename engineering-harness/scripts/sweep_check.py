#!/usr/bin/env python3
"""Assembly path check: move each part back out along its insertion direction and look for collisions
with the parts that are already mounted at that step.

Usage: sweep_check.py MESH_DIR steps.json [--json out.json]

steps.json:
[{"step": 1, "what": "OAK pod onto plate", "parts": ["oak_pod", "BUY_oak_*"], "direction": [0, 0, -1],
  "distance": 40, "against": ["plate", "BUY_hub", "hub_pod"], "skip": 0.5}]
- direction: insertion direction (the part moves this way into its seat). The check moves it backwards.
- skip: ignore the last mm before the seat (contact faces).
Exit 1 if any step collides more than 0.5 mm3.
"""
import argparse, json, sys
import numpy as np, trimesh
from meshlib import load_dir, overlap_volume, match, bbox_overlap


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("steps"); ap.add_argument("--json")
    a = ap.parse_args()
    M = load_dir(a.dir); S = json.load(open(a.steps)); out = []; fail = False
    for s in S:
        mov = trimesh.util.concatenate([m for n, m in M.items() if match(n, s["parts"])])
        fixed = {n: m for n, m in M.items() if match(n, s["against"]) and not match(n, s["parts"])}
        d = -np.array(s["direction"], float); d /= np.linalg.norm(d)
        worst, at = 0.0, None
        for t in np.linspace(s.get("skip", 0.5), s["distance"], 20):
            mm = mov.copy(); mm.apply_translation(d * t)
            for n, f in fixed.items():
                if not bbox_overlap(mm, f): continue
                v = overlap_volume(mm, f)
                if v is not None and v > worst: worst, at = v, [n, round(float(t), 1)]
        ok = worst < 0.5; fail |= not ok
        out.append(dict(step=s["step"], what=s["what"], worst_mm3=round(worst, 2), at=at, ok=ok))
        print(f"{'ok  ' if ok else 'JAM '} step {s['step']}: {s['what']}" + ("" if ok else f"  <- {worst:.1f} mm3 with {at[0]} at {at[1]} mm"))
    if a.json: json.dump(out, open(a.json, "w"), indent=1)
    print("FAIL" if fail else "PASS"); sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
