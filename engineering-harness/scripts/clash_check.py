#!/usr/bin/env python3
"""Assembly clash check on world-frame meshes (one STL per part, as exported for rendering).

Usage: clash_check.py MESH_DIR [--allow allow.json] [--ignore 'BUY_oak_*'] [--min-vol 1.0] [--min-depth 0.3] [--json out.json]

Solids vs solids: intersection volume (manifold boolean). If a boolean is not possible (mesh not watertight),
falls back to surface samples of A that lie deeper than --min-depth inside B.
Cables (BUY_cable*, BUY_ffc*, BUY_plug*): every cable is sampled along its surface and tested against every
watertight solid; any point deeper than --min-depth inside a solid is a cable clash ("cable runs through part").
Cable vs cable crossings are reported separately as info.

allow.json: [["handle_pod", "arm_flange", "alternative configs"], ["BUY_plug_*", "hub_pod", "plug seated in port"]]
(fnmatch patterns, third item = reason). Allowed pairs are listed but do not fail.
Exit 1 on any unallowed clash.
"""
import argparse, json, sys
import numpy as np
from meshlib import load_dir, is_cable, bbox_overlap, overlap_volume, penetration, sample, match


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir"); ap.add_argument("--allow"); ap.add_argument("--ignore", action="append", default=[])
    ap.add_argument("--min-vol", type=float, default=1.0); ap.add_argument("--min-depth", type=float, default=0.3)
    ap.add_argument("--json")
    a = ap.parse_args()
    allow = json.load(open(a.allow)) if a.allow else []
    def allowed(x, y):
        for r in allow:
            if (match(x, [r[0]]) and match(y, [r[1]])) or (match(y, [r[0]]) and match(x, [r[1]])): return r[2] if len(r) > 2 else "allowed"
        return None
    M = load_dir(a.dir, a.ignore)
    solids = {n: m for n, m in M.items() if not is_cable(n)}
    cables = {n: m for n, m in M.items() if is_cable(n)}
    res = dict(solid_clashes=[], cable_clashes=[], allowed=[], unreliable=[], cable_crossings=[])
    names = list(solids)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            x, y = names[i], names[j]; A, B = solids[x], solids[y]
            if not bbox_overlap(A, B): continue
            v = overlap_volume(A, B); how = "boolean"
            if v is None:
                tgt, src = (B, A) if B.is_watertight else (A, B)
                if not tgt.is_watertight:
                    res["unreliable"].append([x, y, "neither mesh watertight"]); continue
                d = penetration(sample(src, 1500), tgt); deep = d[d > a.min_depth]
                v = float(len(deep)); how = f"samples>{a.min_depth}mm (max {d.max():.1f} mm)" if len(d) else "samples"
                if not len(deep): continue
            elif v < a.min_vol: continue
            rec = [x, y, round(v, 1), how]
            r = allowed(x, y)
            (res["allowed"] if r else res["solid_clashes"]).append(rec + ([r] if r else []))
    for cn, cm in cables.items():
        pts = sample(cm, 2500)
        for sn, sm in solids.items():
            if not bbox_overlap(cm, sm) or not sm.is_watertight: continue
            d = penetration(pts, sm); inside = d > a.min_depth
            if not inside.any(): continue
            rec = [cn, sn, int(inside.sum()), round(float(d.max()), 1)]
            r = allowed(cn, sn)
            (res["allowed"] if r else res["cable_clashes"]).append(rec + ([r] if r else []))
    cn = list(cables)
    for i in range(len(cn)):
        for j in range(i + 1, len(cn)):
            if bbox_overlap(cables[cn[i]], cables[cn[j]]) and cables[cn[j]].is_watertight:
                d = penetration(sample(cables[cn[i]], 800), cables[cn[j]])
                if (d > a.min_depth).any(): res["cable_crossings"].append([cn[i], cn[j]])
    print(f"solids {len(solids)}, cables/plugs {len(cables)}")
    for x, y, v, how, *r in res["solid_clashes"]: print(f"  CLASH  {x} x {y}: {v} ({how})")
    for c, s, n, d, *r in res["cable_clashes"]: print(f"  CABLE  {c} runs through {s}: {n} samples inside, up to {d} mm deep")
    for r in res["allowed"]: print(f"  allowed {r}")
    for r in res["unreliable"]: print(f"  unchecked {r}")
    for r in res["cable_crossings"]: print(f"  info: cables cross {r}")
    fail = bool(res["solid_clashes"] or res["cable_clashes"])
    print("FAIL" if fail else "PASS", f"- {len(res['solid_clashes'])} solid clashes, {len(res['cable_clashes'])} cable clashes, {len(res['unreliable'])} pairs unchecked")
    if a.json: json.dump(res, open(a.json, "w"), indent=1)
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
