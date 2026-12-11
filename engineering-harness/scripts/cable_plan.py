#!/usr/bin/env python3
"""Cable plan check: every cable, plug and ribbon as geometry, from a cables.json, against the world-frame meshes.

Usage: cable_plan.py MESH_DIR cables.json [--json out.json] [--export DIR]

Why: "there is an opening" is not a cable check. Onebox v9.2 had a 9 mm USB-C slot for a 12 mm overmold,
Dupont wires that could not reach a closed ESP bay, FFC ribbons longer than the 152 mm stock cable and hub
ports facing a wall - all with openings in the CAD. This script builds the real envelopes and fails on them.

cables.json (mm, world frame, z up):
{
  "cables": [
    {"id": "C3", "type": "usb-c", "from": "ESP32 USB-C", "to": "hub port 2",
     "plug": {"at": [-90,-76.6,119.6], "axis": [0,0,-1], "W": 12.0, "T": 6.5, "L": 25, "insert": 6.5,
              "width_dir": [1,0,0], "service": true},
     "route": [[-90,-76.6,88], [-90,-60,80], ...],      # starts at the overmold end, ends at the far plug
     "section": [4.5, 4.5], "width_dir": [0,0,1],       # flat ribbon: [20, 1.0] and the width direction
     "stock_mm": 300, "loop_mm": 25,                    # loop for pivoting ends / service
     "end_plug": {...same as plug...},                  # optional far end
     "skip": ["BUY_esp32c3"],                           # the part the plug mates with
     "states": {"pitch_45": {"route": [...], "plug": {...}}}   # moving ends: one entry per mechanism state
    }
  ]
}
Envelope defaults per type are in references/cables-connectors.md; "W/T/L" are the overmold outside the receptacle.

Checks per cable (and per state):
  1. plug envelope (overmold + metal part) and every route segment vs every solid -> intersection mm3
     (exact boolean for watertight meshes, else points within 0.5 mm of the surface)
  2. pull space: plug length + 10 mm free along the insertion axis (service plugs)
  3. length: route length + plug bodies + loop_mm <= stock_mm (reports margin)
Exit 1 on any FAIL. Planted fault: the 9 mm ESP USB-C slot of Onebox v9.2 fails with ~384 mm3 in lcd_head.
"""
import argparse, json, os, sys
import numpy as np, trimesh
from meshlib import load_dir, is_cable, bbox_overlap, overlap_volume, match


def seg(p0, p1, w, t, wdir):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    a = p1 - p0; L = float(np.linalg.norm(a))
    if L < 1e-6: return None
    a /= L
    u = np.asarray(wdir, float) - a * (np.asarray(wdir, float) @ a)
    if np.linalg.norm(u) < 1e-6:  # width direction parallel to the segment: pick any normal
        u = np.cross(a, [1, 0, 0] if abs(a[0]) < .9 else [0, 1, 0])
    u /= np.linalg.norm(u); v = np.cross(a, u)
    b = trimesh.creation.box([w, t, L]); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = u, v, a, (p0 + p1) / 2
    b.apply_transform(M); return b


def plug_env(p):
    at, ax = np.asarray(p["at"], float), np.asarray(p["axis"], float); ax /= np.linalg.norm(ax)
    wd = p.get("width_dir", [1, 0, 0]); ins = p.get("insert", 0.0)
    body = seg(at, at + ax * p["L"], p["W"], p["T"], wd)
    return body, at, ax


def route_len(r): return float(sum(np.linalg.norm(np.subtract(r[i + 1], r[i])) for i in range(len(r) - 1)))


def hits(envs, solids, skip):
    out = {}
    for n, m in solids.items():
        if match(n, skip): continue
        for e in envs:
            if e is None or not bbox_overlap(e, m): continue
            v = overlap_volume(e, m)
            if v is None:  # open mesh: count envelope points within 0.5 mm of its surface
                lo, hi = e.bounds
                g = np.mgrid[lo[0]:hi[0]:0.7, lo[1]:hi[1]:0.7, lo[2]:hi[2]:0.7].reshape(3, -1).T
                g = g[e.contains(g)] if len(g) else g
                g = g[(g > m.bounds[0] - 1).all(1) & (g < m.bounds[1] + 1).all(1)]
                k = int((trimesh.proximity.ProximityQuery(m).on_surface(g)[1] < 0.5).sum()) if len(g) else 0
                if k: out[n] = f"{k} pts on surface (open mesh)"
            elif v > 0.05:
                out[n] = round(out.get(n, 0) + v, 1) if not isinstance(out.get(n), str) else out[n]
    return out


def check_one(c, solids, export=None, tag=""):
    res = dict(id=c["id"] + tag, fails=[], info={})
    w, t = c.get("section", [4.5, 4.5]); wdir = c.get("width_dir", [0, 0, 1])
    envs, plug_len = [], 0.0
    for key in ("plug", "end_plug"):
        if key not in c: continue
        body, at, ax = plug_env(c[key]); envs.append(body); plug_len += c[key]["L"]
        if c[key].get("service", True):
            pull = seg(at + ax * c[key]["L"], at + ax * (2 * c[key]["L"] + 10), c[key]["W"], c[key]["T"], c[key].get("width_dir", [1, 0, 0]))
            ph = hits([pull], solids, c.get("skip", []))
            if ph: res["fails"].append(f"{key}: no pull space (plug length + 10 mm) along the insertion axis: {ph}")
    r = c.get("route", [])
    envs += [seg(r[i], r[i + 1], w, t, wdir) for i in range(len(r) - 1)]
    h = hits(envs, solids, c.get("skip", []))
    if h: res["fails"].append(f"envelope through parts: {h}")
    need = route_len(r) + plug_len + c.get("loop_mm", 0)
    res["info"]["needed_mm"] = round(need)
    if "stock_mm" in c:
        res["info"]["stock_mm"] = c["stock_mm"]; res["info"]["margin_mm"] = round(c["stock_mm"] - need)
        if need > c["stock_mm"]: res["fails"].append(f"too short: needs {need:.0f} mm incl. plugs and {c.get('loop_mm',0)} mm loop, stock {c['stock_mm']} mm")
    else:
        res["fails"].append("no stock_mm: every cable needs a length to buy (measure captive cables)")
    if export:
        os.makedirs(export, exist_ok=True)
        pre = "BUY_ffc_" if c.get("type", "").startswith("ffc") else "BUY_cable_"
        trimesh.util.concatenate([e for e in envs if e is not None]).export(os.path.join(export, f"{pre}{c['id']}{tag}.stl"))
    return res


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("cables")
    ap.add_argument("--json"); ap.add_argument("--export", help="write the envelopes as BUY_cable_*/BUY_ffc_* STLs for clash_check and the explorer")
    a = ap.parse_args()
    solids = {n: m for n, m in load_dir(a.dir).items() if not is_cable(n)}
    plan = json.load(open(a.cables))["cables"]
    out = []
    for c in plan:
        out.append(check_one(c, solids, a.export))
        for s, over in c.get("states", {}).items():
            out.append(check_one({**c, **over}, solids, a.export, "@" + s))
    bad = [r for r in out if r["fails"]]
    for r in out:
        print(("FAIL " if r["fails"] else "ok   ") + f"{r['id']:24s} {r['info']}")
        for f in r["fails"]: print("       - " + f)
    print(f"{'FAIL' if bad else 'PASS'} cable_plan: {len(out) - len(bad)}/{len(out)} cables/states clear")
    if a.json: json.dump(dict(cables=out, status="fail" if bad else "pass"), open(a.json, "w"), indent=1)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
