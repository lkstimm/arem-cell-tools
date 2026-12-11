#!/usr/bin/env python3
"""Cross sections through every place where parts meet, as pictures Claude must look at and review.

Usage: section_views.py MESH_DIR OUT_DIR [--gap 1.0] [--window 30] [--only 'cam_*,hub_*'] [--max 400]

Lukas, 4 Dec 2026: "loop review the design both in text AND visually at all times, pull cross sections where
parts fit and meet." A clash number does not show a pin standing in air, a screw ending in an empty hole or a rim
under a tray; a section does.

What it does
  1. finds every interface: pairs of solid parts closer than --gap mm (contact, fit, near miss), and every
     fastener (HWS_/HWP_/HWI_) with the parts around it
  2. cuts two orthogonal planes through each interface (for fasteners: both planes contain the screw/pin axis)
  3. draws all parts within --window mm, one colour per part, names on the parts, overlaps hatched red,
     and the smallest gap between the two parts in that plane printed in the title
  4. writes OUT_DIR/sections/<n>_<a>__<b>_<plane>.png, an index.json (gap, overlap, plane, point) and contact sheets
     OUT_DIR/sheet_<k>.png (12 sections each)
Review rule: open every contact sheet with Read, write one line per section in the design log (ok / finding),
and open the single section for anything that is not obviously right. Nothing is "reviewed" without this.
"""
import argparse, fnmatch, json, os
import numpy as np, trimesh
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MPoly
from shapely.geometry import Polygon
from meshlib import load_dir, is_cable, bbox_overlap

PAL = plt.cm.tab20.colors


def axis_of(m):
    c = m.vertices.mean(0); X = m.vertices - c
    return c, np.linalg.eigh(np.cov(X.T))[1][:, -1]


def section_polys(m, origin, normal, u, v):
    try:
        s = m.section(plane_origin=origin, plane_normal=normal)
    except Exception:
        return []
    if s is None: return []
    out = []
    for ent in s.discrete:
        p = np.asarray(ent) - origin
        q = np.c_[p @ u, p @ v]
        if len(q) >= 3: out.append(q)
    return out


def interfaces(M, gap, only):
    solids = {n: m for n, m in M.items() if not is_cable(n)}
    names = [n for n in solids if not only or any(fnmatch.fnmatch(n, p) for p in only)]
    found = []
    hw = [n for n in names if n.startswith(("HWS", "HWP", "HWI"))]
    for n in hw:
        c, ax = axis_of(solids[n]); found.append(("fastener", n, None, c, ax))
    body = [n for n in names if not n.startswith(("HWS", "HWP", "HWI"))]
    for i, a in enumerate(body):
        A = solids[a]
        pts = trimesh.sample.sample_surface(A, 600)[0] if len(A.faces) > 20 else A.vertices
        for b in body[i + 1:]:
            B = solids[b]
            if not bbox_overlap(A, B, pad=gap): continue
            sel = pts[(pts > B.bounds[0] - gap).all(1) & (pts < B.bounds[1] + gap).all(1)]
            if not len(sel): continue
            cp, d, _ = trimesh.proximity.closest_point(B, sel)
            k = int(np.argmin(d))
            if d[k] <= gap:
                found.append(("contact", a, b, (sel[k] + cp[k]) / 2, None))
    return found


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("out")
    ap.add_argument("--gap", type=float, default=1.0); ap.add_argument("--window", type=float, default=30)
    ap.add_argument("--only", default=""); ap.add_argument("--max", type=int, default=400)
    a = ap.parse_args(); only = [p for p in a.only.split(",") if p]
    M = load_dir(a.dir); solids = {n: m for n, m in M.items() if not is_cable(n)}
    col = {n: PAL[i % len(PAL)] for i, n in enumerate(sorted(solids))}
    os.makedirs(os.path.join(a.out, "sections"), exist_ok=True)
    found = interfaces(M, a.gap, only)[: a.max]
    index = []; W = a.window
    for k, (kind, pa, pb, p0, ax) in enumerate(found):
        if kind == "fastener":
            e1 = np.cross(ax, [1, 0, 0] if abs(ax[0]) < .9 else [0, 1, 0]); e1 /= np.linalg.norm(e1)
            planes = [("A", e1, ax), ("B", np.cross(ax, e1), ax)]   # normal, in-plane up = axis
        else:
            planes = [("XZ", np.array([0, 1., 0]), np.array([0, 0, 1.])), ("YZ", np.array([1., 0, 0]), np.array([0, 0, 1.]))]
        for tag, nrm, up in planes:
            nrm = nrm / np.linalg.norm(nrm); v = up - nrm * (up @ nrm); v /= np.linalg.norm(v); u = np.cross(v, nrm)
            fig, axp = plt.subplots(figsize=(4.2, 4.2)); polys = {}
            for n, m in solids.items():
                if not (np.all(m.bounds[0] - W < p0) and np.all(m.bounds[1] + W > p0)): continue
                for q in section_polys(m, p0, nrm, u, v):
                    if np.abs(q).min(1).max() > 3 * W: continue
                    axp.add_patch(MPoly(q, closed=True, fc=col[n], ec="k", lw=0.4, alpha=0.75 if n.startswith(("HW", "BUY")) else 0.55))
                    try:
                        pg = Polygon(q).buffer(0)
                        if not pg.is_empty: polys.setdefault(n, []).append(pg)
                    except Exception: pass
            for n, L in polys.items():
                cc = max(L, key=lambda g: g.area).representative_point()
                if abs(cc.x) < W and abs(cc.y) < W: axp.text(cc.x, cc.y, n.replace("HWS_", "S:").replace("HWP_", "P:").replace("HWI_", "I:")[:22], fontsize=5)
            gap, ov = None, 0.0
            names = [pa] if pb is None else [pa, pb]
            if pb is None:   # fastener: gap/overlap to every neighbour
                others = [n for n in polys if n != pa]
                A = polys.get(pa, [])
                for n in others:
                    for g in polys[n]:
                        for f in A:
                            ov += f.intersection(g).area; d = f.distance(g); gap = d if gap is None else min(gap, d)
            elif pa in polys and pb in polys:
                for f in polys[pa]:
                    for g in polys[pb]:
                        inter = f.intersection(g); ov += inter.area
                        if not inter.is_empty and inter.area > 0.01:
                            for geom in getattr(inter, "geoms", [inter]):
                                if hasattr(geom, "exterior"): axp.add_patch(MPoly(np.array(geom.exterior.coords), closed=True, fc="none", ec="red", hatch="////", lw=0.8))
                        d = f.distance(g); gap = d if gap is None else min(gap, d)
            axp.set_xlim(-W, W); axp.set_ylim(-W, W); axp.set_aspect("equal"); axp.tick_params(labelsize=5)
            axp.axhline(0, lw=0.2, c="grey"); axp.axvline(0, lw=0.2, c="grey")
            title = f"{k}{tag} {pa}" + (f" | {pb}" if pb else "") + f"\nmin gap {('-' if gap is None else f'{gap:.2f}')} mm, overlap {ov:.1f} mm2"
            axp.set_title(title, fontsize=6, color="red" if ov > 0.05 and not (pb is None and pa.startswith(('HWP', 'HWI'))) else "black")
            fn = os.path.join(a.out, "sections", f"{k:03d}{tag}_{pa}__{pb or 'fastener'}.png"[:120])
            fig.tight_layout(); fig.savefig(fn, dpi=110); plt.close(fig)
            index.append(dict(id=f"{k}{tag}", kind=kind, a=pa, b=pb, point=np.round(p0, 1).tolist(), normal=np.round(nrm, 3).tolist(),
                              min_gap_mm=None if gap is None else round(gap, 2), overlap_mm2=round(ov, 2), png=os.path.relpath(fn, a.out)))
    json.dump(index, open(os.path.join(a.out, "sections_index.json"), "w"), indent=1)
    # contact sheets
    for s in range(0, len(index), 12):
        fig, axs = plt.subplots(3, 4, figsize=(16, 12))
        for axp, e in zip(axs.ravel(), index[s:s + 12]):
            axp.imshow(plt.imread(os.path.join(a.out, e["png"]))); axp.axis("off")
        for axp in axs.ravel()[len(index[s:s + 12]):]: axp.axis("off")
        fig.tight_layout(); fig.savefig(os.path.join(a.out, f"sheet_{s // 12:03d}.png"), dpi=90); plt.close(fig)
    print(f"{len(index)} sections from {len(found)} interfaces -> {a.out}; contact sheets: {(len(index) + 11) // 12}. Review every sheet visually.")


if __name__ == "__main__":
    main()
