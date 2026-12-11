#!/usr/bin/env python3
"""Joint / tipping check for parts mounted on a plate with pins and screws (Lukas 8 Dec 2026: "push on the camera
top and the pins pull out": 2 pins in front + 1 screw 25 mm behind gives no hold against a push backwards).

joint_check.py MESH_DIR --fasteners fasteners.json --plate 'plate_q*' [--z-top 83.6] [--z-bottom 65.6] [--force 20] [--json out.json]
For every part that sits on the plate top (or hangs under it): footprint = convex hull of its contact face; screws =
HWS* that hold this part AND the plate (or a plate insert); pins = HWP* that touch both. For 8 horizontal load
directions at the part's highest point (F = --force N): tipping edge = the hull edge farthest along the load;
lever = distance of each screw behind that edge. FAIL if no screw lies behind the edge (only slip-fit pins would
resist -> they pull out). Reports the worst screw tension F*h/lever per part. Pins are locators, never holders."""
import argparse, glob, os, json, fnmatch
import numpy as np, trimesh
from scipy.spatial import ConvexHull
a = argparse.ArgumentParser(); a.add_argument('meshes'); a.add_argument('--fasteners', required=True); a.add_argument('--plate', default='plate_q*')
a.add_argument('--z-top', type=float, default=83.6); a.add_argument('--z-bottom', type=float, default=65.6); a.add_argument('--force', type=float, default=20.0)
a.add_argument('--studs', default='BUY_rod_*', help='threaded rods/studs that also hold parts to the plate'); a.add_argument('--json'); A = a.parse_args()
FD = {x['name']: x for x in json.load(open(A.fasteners))}
isplate = lambda n: fnmatch.fnmatch(n, A.plate) or (n.startswith('HWI') and False)
names = [os.path.basename(f)[:-4] for f in glob.glob(os.path.join(A.meshes, '*.stl'))]
# fasteners that go into the plate: hold a plate part, or a plate insert (HWI touching the plate)
res = []; fails = 0
for n in sorted(names):
    if n.startswith(('HW', 'BUY', 'REF')) or fnmatch.fnmatch(n, A.plate): continue
    m = trimesh.load(os.path.join(A.meshes, n + '.stl')); lo, hi = m.bounds
    if abs(lo[2] - A.z_top) < 0.3: side, zc, up = 'top', lo[2], 1
    elif abs(hi[2] - A.z_bottom) < 0.3: side, zc, up = 'bottom', hi[2], -1
    else: continue
    scr, pins = [], []
    for f in FD.values():
        h = f.get('holds', {})
        if n not in h: continue
        into_plate = any(fnmatch.fnmatch(k, A.plate) for k in h) or any(k.startswith('HWI') and abs(trimesh.load(os.path.join(A.meshes, k + '.stl')).bounds.mean(0)[2] - (A.z_top + A.z_bottom) / 2) < 9 for k in h if os.path.exists(os.path.join(A.meshes, k + '.stl')))
        if not into_plate: continue
        p = trimesh.load(os.path.join(A.meshes, f['name'] + '.stl')).bounds.mean(0)[:2]
        (scr if f['name'].startswith('HWS') else pins).append(p)
    for k in names:                                    # threaded rods into plate inserts that pass through this part
        if fnmatch.fnmatch(k, A.studs):
            rb = trimesh.load(os.path.join(A.meshes, k + '.stl')).bounds; c = rb.mean(0)[:2]
            if rb[0][2] < A.z_top - 1 and rb[1][2] > hi[2] - 1 and np.all(c >= lo[:2]) and np.all(c <= hi[:2]): scr.append(c)
    if not scr and not pins: continue
    v = m.vertices[np.abs(m.vertices[:, 2] - zc) < 0.25][:, :2]
    if len(v) < 3: continue
    H = ConvexHull(v); hull = v[H.vertices]; height = (hi[2] - lo[2])
    worst, bad = 0.0, []
    for ang in np.radians(np.arange(0, 360, 45)):
        d = np.array([np.cos(ang), np.sin(ang)])
        edge = hull[np.argmax(hull @ d)] @ d                   # tipping edge (support line) along the load
        levers = [edge - s @ d for s in scr]                     # screw distance behind the edge
        good = [l for l in levers if l > 2.0]
        if not good: bad.append(int(np.degrees(ang)))
        else: worst = max(worst, A.force * height / max(good))
    ok = not bad
    fails += (not ok)
    r = dict(part=n, side=side, screws=len(scr), pins=len(pins), height=round(height, 1), worst_screw_N=round(worst, 1), unsupported_load_dirs=bad, ok=ok)
    res.append(r)
    print(f"{'ok  ' if ok else 'FAIL'} {n:28s} {side:6s} screws {len(scr)} pins {len(pins)} h {height:5.1f}  worst screw {worst:6.1f} N" + (f"  NO SCREW behind the tipping edge for loads towards {bad} deg" if bad else ''))
print(f"joint_check: {len(res)} mounted parts, {fails} FAIL")
if A.json: json.dump(res, open(A.json, 'w'), indent=1)
