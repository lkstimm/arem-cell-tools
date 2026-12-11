#!/usr/bin/env python3
"""Sensor field-of-view / self-occlusion check: how much of a sensor's view does the rig itself block?

sensor_fov_check.py MESH_DIR --origin x y z --elev -45 45 [--hfov 360] [--azimuth0 0] [--start-r 44] [--exclude 'BUY_ouster_os0']
                    [--range 2000] [--json out.json]
Rays from the optical centre over the FOV (0.7 deg azimuth x 128 elevation rows for a 90 deg lidar; for a camera give
--hfov and --azimuth0 = view direction), starting just outside the window (--start-r). Reports the blocked fraction,
blocked % per elevation band, the free elevation per azimuth octant and the parts that block most.
Use for every lidar/camera on a rig (Ouster OS0: origin = base + 36.18 mm, elev +-45). Anything above ~2 % that is not
a deliberate mask is a finding: move the part below/behind the FOV cone or justify it."""
import argparse, glob, os, json, collections
import numpy as np, trimesh
try:
    from trimesh.ray.ray_pyembree import RayMeshIntersector
except Exception:
    from trimesh.ray.ray_triangle import RayMeshIntersector
a = argparse.ArgumentParser(); a.add_argument('meshes'); a.add_argument('--origin', nargs=3, type=float, required=True)
a.add_argument('--elev', nargs=2, type=float, default=[-45, 45]); a.add_argument('--hfov', type=float, default=360); a.add_argument('--azimuth0', type=float, default=0)
a.add_argument('--start-r', type=float, default=0.0); a.add_argument('--exclude', default=''); a.add_argument('--range', type=float, default=2000); a.add_argument('--json'); A = a.parse_args()
ex = [p for p in A.exclude.split(',') if p]
import fnmatch
names = [os.path.basename(f)[:-4] for f in glob.glob(os.path.join(A.meshes, '*.stl'))]
names = [n for n in names if not any(fnmatch.fnmatch(n, p) for p in ex)]
ms = [trimesh.load(os.path.join(A.meshes, n + '.stl')) for n in names]
S = trimesh.util.concatenate(ms); owner = np.concatenate([[i] * len(m.faces) for i, m in enumerate(ms)])
oc = np.array(A.origin); el = np.radians(np.linspace(*A.elev, 128))
az = np.radians(np.arange(A.azimuth0 - A.hfov / 2, A.azimuth0 + A.hfov / 2, 0.7))
E, Az = np.meshgrid(el, az); D = np.c_[(np.cos(E) * np.cos(Az)).ravel(), (np.cos(E) * np.sin(Az)).ravel(), np.sin(E).ravel()]
O = oc + D * A.start_r
idx, ray, loc = RayMeshIntersector(S).intersects_id(O, D, multiple_hits=False, return_locations=True)
ok = np.linalg.norm(loc - O[ray], axis=1) < A.range
blocked = np.zeros(len(D), bool); blocked[ray[ok]] = True; B = blocked.reshape(E.shape)
out = dict(blocked_pct=round(100 * blocked.mean(), 1), bands={}, octants={}, occluders={})
print(f"blocked: {out['blocked_pct']} % of the field of view")
edges = np.linspace(*A.elev, 7)
for lo, hi in zip(edges[:-1], edges[1:]):
    sel = (np.degrees(el) >= lo) & (np.degrees(el) < hi + 1e-6); v = round(100 * B[:, sel].mean()); out['bands'][f'{lo:+.0f}..{hi:+.0f}'] = v; print(f'  elevation {lo:+.0f}..{hi:+.0f}: {v} % blocked')
c = collections.Counter(names[owner[i]] for i in idx[ok])
for k, v in c.most_common(12): out['occluders'][k] = round(100 * v / len(D), 2); print(f'  {100 * v / len(D):5.1f} %  {k}')
if A.json: json.dump(out, open(A.json, 'w'), indent=1)
