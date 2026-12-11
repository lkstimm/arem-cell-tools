#!/usr/bin/env python3
"""Build the explorer GLB from a folder of world-frame STLs (mm, z up) -> glTF (m, y up).

Usage: make_glb.py MESH_DIR OUT.glb [--colors colors.json] [--faces 16000]

Node names = file names. Colour by prefix (colors.json {"prefix": "#hex"}); defaults: printed = Tech Storyteller
orange, structure = dark grey, BUY_* = neutral greys, standard parts HW* (screws, inserts, nuts, washers, pins) magenta, cables dark, FFC cream. Large meshes are decimated except
names given in "keep_full" in colors.json. Own parts (printed, HW*) are never decimated.
"""
import argparse, base64, glob, json, os
import numpy as np, trimesh

DEFAULT = {"HWS": "#e6007e", "HWI": "#e6007e", "HWN": "#e6007e", "HWW": "#e6007e", "HWP": "#e6007e", "BUY_ffc": "#ebe4d0", "BUY_cable": "#202226", "BUY_plug": "#3a3d44", "BUY_oak_board": "#15803d", "BUY_cam": "#1f6b3a",
           "BUY_oak_heat": "#a3a9b1", "BUY_battery": "#2b2c30", "BUY_": "#6b7079", "plate": "#1d1e22", "": "#f0641e"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("out"); ap.add_argument("--colors"); ap.add_argument("--faces", type=int, default=40000)
    a = ap.parse_args()
    C = dict(DEFAULT); keep = []
    if a.colors:
        cc = json.load(open(a.colors)); keep = cc.pop("keep_full", []); C = {**cc, **{k: v for k, v in DEFAULT.items() if k not in cc}}
    keys = sorted(C, key=len, reverse=True)
    sc = trimesh.Scene(); R = trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0])
    for f in sorted(glob.glob(os.path.join(a.dir, "*.stl"))):
        n = os.path.basename(f)[:-4]; m = trimesh.load(f, force="mesh")
        # own parts and hardware are NEVER decimated (decimation twists faces and closes holes: v9.3 'spider',
        # v9.4 manual). Only heavy vendor meshes (BUY_*) above --faces are reduced, for the viewer only.
        if n.startswith('BUY_') and len(m.faces) > a.faces and not any(n.startswith(k) for k in keep):
            try: m = m.simplify_quadric_decimation(face_count=a.faces)
            except Exception: pass
        m.apply_scale(0.001); m.apply_transform(R)
        col = C[next(k for k in keys if n.startswith(k))]; rgb = [int(col[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        m.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(baseColorFactor=rgb + [1.0], metallicFactor=0.0, roughnessFactor=0.55, name=n))
        sc.add_geometry(m, node_name=n, geom_name=n)
    sc.export(a.out)
    open(os.path.splitext(a.out)[0] + "_b64.txt", "w").write(base64.b64encode(open(a.out, "rb").read()).decode())
    print("glb", a.out, os.path.getsize(a.out), "bytes")


if __name__ == "__main__":
    main()
