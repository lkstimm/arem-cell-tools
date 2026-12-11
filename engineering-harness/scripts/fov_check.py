#!/usr/bin/env python3
"""Field-of-view check: is anything of the rig inside a camera/sensor/display view cone?

Usage: fov_check.py MESH_DIR sensors.json [--json out.json] [--export-frusta DIR]

sensors.json:
[{"name": "iPhone main camera", "pos": [80, -74, 210], "dir": [0, 1, 0], "up": [0, 0, 1],
  "hfov": 70, "vfov": 55, "near": 5, "far": 400, "ignore": ["BUY_phone", "phone_*"]}]
Builds each view frustum as a solid and measures how much of every other part lies inside it
(boolean volume, plus the share of the image area it covers, estimated from the part's projected samples).
Exit 1 if any part blocks a view.
"""
import argparse, json, os, sys
import numpy as np, trimesh
from meshlib import load_dir, overlap_volume, match, bbox_overlap, sample


def frustum(s):
    p = np.array(s["pos"], float); d = np.array(s["dir"], float); d /= np.linalg.norm(d)
    up = np.array(s.get("up", [0, 0, 1]), float); r = np.cross(d, up); r /= np.linalg.norm(r); u = np.cross(r, d)
    th, tv = np.tan(np.radians(s["hfov"] / 2)), np.tan(np.radians(s["vfov"] / 2))
    pts = []
    for dist in (s.get("near", 5.0), s.get("far", 400.0)):
        for sx in (-1, 1):
            for sy in (-1, 1): pts.append(p + d * dist + r * sx * th * dist + u * sy * tv * dist)
    return trimesh.convex.convex_hull(np.array(pts)), p, d, r, u, th, tv


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("sensors"); ap.add_argument("--json"); ap.add_argument("--export-frusta")
    a = ap.parse_args(); M = load_dir(a.dir); S = json.load(open(a.sensors)); out = []; fail = False
    for s in S:
        fr, p, d, r, u, th, tv = frustum(s); hits = []
        if a.export_frusta: os.makedirs(a.export_frusta, exist_ok=True); fr.export(os.path.join(a.export_frusta, f"fov_{s['name'].replace(' ', '_')}.stl"))
        for n, m in M.items():
            if match(n, s.get("ignore", [])) or not bbox_overlap(fr, m): continue
            v = overlap_volume(fr, m)
            if v is None or v < 1.0: continue
            q = sample(m, 1500) - p; z = q @ d; ok = z > s.get("near", 5.0)
            x, y = (q @ r)[ok] / z[ok] / th, (q @ u)[ok] / z[ok] / tv; inside = (np.abs(x) <= 1) & (np.abs(y) <= 1)
            cover = 0.0
            if inside.any():
                xs, ys = x[inside], y[inside]; cover = float((xs.max() - xs.min()) * (ys.max() - ys.min()) / 4 * 100)
            hits.append([n, round(v, 0), round(min(cover, 100), 1)])
        hits.sort(key=lambda h: -h[2]); fail |= bool(hits); out.append(dict(sensor=s["name"], blocked_by=hits))
        print(f"{'BLOCKED' if hits else 'free   '} {s['name']}" + "".join(f"\n      {h[0]}: {h[1]:.0f} mm3 in view, ~{h[2]} % of the image" for h in hits[:8]))
    if a.json: json.dump(out, open(a.json, "w"), indent=1)
    print("FAIL" if fail else "PASS"); sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
