#!/usr/bin/env python3
"""form_round.py - 3D rounding pass for printed parts (Lukas, 10 Dec 2026).
OUTER FORM (union of primitives, NO functional cuts) -> signed-distance closing r_in (every internal corner becomes a fillet,
i.e. a load-path transition) -> opening r_out (every outer edge rounded) -> marching cubes -> exact functional cuts with manifold
(bores, pockets, interface planes, text). Interfaces stay exact; the rest is soft. Then run form_check.py + clash/sweep checks.

usage: form_round.py form.stl tools.stl out.stl [--r-in 3] [--r-out 1.5] [--pitch 0.3]
  form.stl  : outer form only (watertight)       tools.stl : union of all exact cuts (watertight)
Memory: pitch 0.3 mm on a 90 mm part ~ 15 M voxels (~1.5 GB peak). Use 0.35-0.4 for bigger parts. Reference implementation
with build123d form/tools for OBX-G-101 Rev C: form_round_example.py."""
import sys, argparse, numpy as np, trimesh, manifold3d as mf
from scipy import ndimage
from skimage import measure
from matplotlib.path import Path

def occupancy(mesh, lo, shape, pitch):
    occ = np.zeros(shape, bool)
    xs = lo[0] + np.arange(shape[0]) * pitch; ys = lo[1] + np.arange(shape[1]) * pitch
    XX, YY = np.meshgrid(xs, ys, indexing="ij"); P = np.c_[XX.ravel(), YY.ravel()]
    for k in range(shape[2]):
        z = lo[2] + k * pitch
        if z <= mesh.bounds[0][2] or z >= mesh.bounds[1][2]: continue
        sec = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        if sec is None: continue
        inside = np.zeros(len(P), np.int8)
        for poly in sec.discrete:
            inside ^= Path(poly[:, :2]).contains_points(P).astype(np.int8)
        occ[:, :, k] = inside.reshape(shape[0], shape[1]).astype(bool)
    return occ

def edt(m, p): return (ndimage.distance_transform_edt(m) * p).astype(np.float32)

def sdf_round(mesh, r_in, r_out, pitch, pad=6.0):
    lo = mesh.bounds[0] - pad; hi = mesh.bounds[1] + pad
    shape = tuple(np.ceil((hi - lo) / pitch).astype(int))
    occ = occupancy(mesh, lo, shape, pitch)
    dil = edt(~occ, pitch) <= r_in
    closed = (edt(dil, pitch) > r_in) | occ; del dil
    ero = edt(closed, pitch) > r_out; del closed
    opened = edt(~ero, pitch) <= r_out; del ero
    sdf = edt(~opened, pitch) - edt(opened, pitch); del opened
    sdf = ndimage.gaussian_filter(sdf, 0.6)
    v, f, _, _ = measure.marching_cubes(sdf, 0.0, spacing=(pitch,) * 3)
    out = trimesh.Trimesh(v + lo, f[:, ::-1], process=True)
    if out.volume < 0: out.invert()
    return out

M = lambda t: mf.Manifold(mf.Mesh(t.vertices.astype(np.float32), t.faces.astype(np.uint32)))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("form"); ap.add_argument("tools"); ap.add_argument("out")
    ap.add_argument("--r-in", type=float, default=3.0); ap.add_argument("--r-out", type=float, default=1.5); ap.add_argument("--pitch", type=float, default=0.3)
    a = ap.parse_args()
    soft = sdf_round(trimesh.load(a.form, force="mesh"), a.r_in, a.r_out, a.pitch)
    res = (M(soft) - M(trimesh.load(a.tools, force="mesh"))).simplify(0.02).to_mesh()
    t = trimesh.Trimesh(np.array(res.vert_properties)[:, :3], np.array(res.tri_verts))
    t.export(a.out); print("wrote", a.out, "watertight", t.is_watertight, "faces", len(t.faces))

if __name__ == "__main__":
    main()
