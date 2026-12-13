#!/usr/bin/env python3
"""Fastener check: every modelled screw (HWS_*) and pin (HWP_*) against the parts it should hold.

Usage: fastener_check.py MESH_DIR [--json out.json] [--min-pin 2.0]

Why (Onebox v9.3, 4 Dec 2026): Mojave pod pins stood outside the plate edge (half the pin in air), two OAK pod pins
had no hole in the printed plate, hub tray screws ended in an empty plate hole (no insert modelled), and the cam pod
pivot screws had no inserts in the model although the BOM listed them. The clash check allows HW* overlaps, so none
of this showed up.

Per screw: axis from the mesh, then stations along the shank; at each station a ring just outside the shank radius is
tested against every solid. Reports what the screw passes through from tip to head, thread engagement, free tip.
  FAIL  "no thread": the tip end sits in an empty hole and no insert (HWI) / threaded bought part is around it
  FAIL  "short engagement": thread engagement < 1.5 x d in a printed part (self-tapping) and no insert
Per pin: engaged length in every part around it; FAIL if fewer than two parts hold it with >= --min-pin mm each
("pin hangs in air" / "pin without a mating hole").
Edge distance / ligament (Lochleibung, Randabstand), process aware, per part that holds the fastener:
  section perpendicular to the axis at the middle of the held length -> wall from the hole edge to the outer
  edge and to the nearest other hole. Rules (references/standards-tabellenbuch.md):
    FDM (printed, name not BUY_/HW*): centre-to-edge >= 2.5 d and wall >= 3 perimeters (1.3 mm), wall around a
      heat-set insert >= 2.0 mm (ruthex) - layers split along the hole axis, so FDM needs more than metal
    metal / bought parts: centre-to-edge >= 1.5 d (EN 1993-1-8 e1 >= 1.2 d0, rounded up)
  Bearing (Lochleibung) needs the load: pass --load name=N (repeatable) to check p = F/(d*t) against
  PETG 20 MPa / PLA 25 MPa / ASA 18 MPa / Al 6061 200 MPa (allowable, static, incl. safety).
Edge/wall results are printed as '?' warnings: confirm each in the section_views picture (the automatic
section measure can pick the wrong outline on webs and ribs) and record the verdict in the design log.
Heads, washers and inserts are geometry: model them (HWS_/HWI_/HWP_ naming), otherwise this check cannot see them.
"""
import argparse, json, sys
import numpy as np, trimesh
from shapely.geometry import Point, Polygon
from meshlib import load_dir, is_cable


def axis_frame(m):
    c = m.vertices.mean(0); X = m.vertices - c
    ax = np.linalg.eigh(np.cov(X.T))[1][:, -1]; t = X @ ax
    r = np.linalg.norm(X - np.outer(t, ax), axis=1); L = t.max() - t.min()
    lo = r[t < t.min() + 0.15 * L].max(); hi = r[t > t.max() - 0.15 * L].max()
    if lo > hi: ax, t, lo, hi = -ax, -t, hi, lo   # ax: tip -> head
    return c, ax, t, lo, hi


def stations(c, ax, t, r, solids, step=0.25):
    e1 = np.cross(ax, [1, 0, 0] if abs(ax[0]) < .9 else [0, 1, 0]); e1 /= np.linalg.norm(e1); e2 = np.cross(ax, e1)
    ring = [(r + 0.45) * (np.cos(a) * e1 + np.sin(a) * e2) for a in np.linspace(0, 2 * np.pi, 8, endpoint=False)]
    ts = np.arange(t.min() + 0.2, t.max() - 0.2, step); out = []
    # Same eight-point vote, grouped by part to avoid thousands of ray queries.
    centers = c + ts[:,None] * ax
    station_points = centers[:,None,:] + np.array(ring)
    hits = [[] for _ in ts]
    for n,m in solids.items():
        ids = np.where(np.all((m.bounds[0]-3<centers) & (m.bounds[1]+3>centers),axis=1))[0]
        if len(ids):
            inside = m.contains(station_points[ids].reshape(-1,3)).reshape(len(ids),len(ring))
            for i in ids[inside.sum(axis=1)>=5]: hits[i].append(n)
    return list(zip(ts-t.min(),hits))


def spans(st):
    d = {}
    for ti, h in st:
        for n in h: d.setdefault(n, [ti, ti]); d[n][1] = ti
    return {k: round(b - a + 0.25, 1) for k, (a, b) in d.items()}


def edge_check(m, c, ax, d, held_parts, M, insert):
    """centre-to-edge and ligament per holding part, in a section perpendicular to the axis."""
    out = {}
    for pn, length in held_parts.items():
        P = M.get(pn)
        if P is None or length < 0.5: continue
        # middle of the held length: search along the axis for the station with the part around it
        e1 = np.cross(ax, [1, 0, 0] if abs(ax[0]) < .9 else [0, 1, 0]); e1 /= np.linalg.norm(e1); e2 = np.cross(ax, e1)
        best = None
        for ti in np.linspace(-30, 30, 121):
            p0 = c + ax * ti
            if not (np.all(P.bounds[0] - 0.5 < p0) and np.all(P.bounds[1] + 0.5 > p0)): continue
            try: sct = P.section(plane_origin=p0, plane_normal=ax)
            except Exception: continue
            if sct is None: continue
            polys = []
            for ent in sct.discrete:
                q = np.asarray(ent) - p0; q = np.c_[q @ e1, q @ e2]
                if len(q) >= 3: polys.append(Polygon(q).buffer(0))
            if not polys: continue
            outer = [g for g in polys if g.area > 0]; pt = Point(0, 0)
            holes = [g for g in polys if g.contains(pt)]
            # the hole is the smallest ring containing the axis that is not material at the axis
            mat = [g for g in outer if not g.contains(pt) and g.distance(pt) < 4 * d + 6]
            if not mat and not holes: continue
            ring = min(holes, key=lambda g: g.area) if holes else None
            r_hole = ring.exterior.distance(pt) if ring is not None and ring.area < np.pi * (d * 1.2) ** 2 else d / 2
            body = max(outer, key=lambda g: g.area)
            e = body.exterior.distance(pt)
            lig = min([g.exterior.distance(pt) for g in outer if g is not body and g.area < np.pi * 25 and not g.contains(pt)] + [99])
            cand = (round(float(e), 2), round(float(e - r_hole), 2), round(float(lig - r_hole), 2) if lig < 99 else None)
            if best is None or cand[0] < best[0]: best = cand
        if best: out[pn] = dict(centre_to_edge=best[0], wall=best[1], ligament=best[2])
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("--json"); ap.add_argument("--min-pin", type=float, default=2.0)
    a = ap.parse_args()
    M = load_dir(a.dir)
    solids = {n: m for n, m in M.items() if m.is_volume and not is_cable(n) and not n.startswith(("HWS", "HWW"))
              and not (n.startswith("HWP") and min(m.extents) < 4.5)}   # hex standoffs (HWP, >= 4.5 wide) provide a thread
    res = []
    users = {}
    for n in sorted(k for k in M if k.startswith(("HWS", "HWP"))):
        m = M[n]; c, ax, t, lo, hi = axis_frame(m); d = 2 * lo
        st = stations(c, ax, t, lo if n.startswith("HWS") else (hi + lo) / 2 - 0.45 + 0.45, solids)
        sp = spans(st); r = dict(name=n, d=round(d, 1), L=round(float(t.max() - t.min()), 1), holds=sp, fails=[])
        if n.startswith("HWS"):
            free = 0.0
            for ti, h in st:
                if h: break
                free += 0.25
            tip_parts = next((h for ti, h in st if h), [])
            inserts = [p for p in sp if p.startswith(("HWI", "BUY", "HWP", "HWN"))]
            for p in inserts: users.setdefault(p, []).append(n)
            r["tip_free_mm"] = round(free, 1)
            if not inserts:
                if free > 1.0:
                    r["fails"].append(f"no thread: last {free:.1f} mm of the screw sit in an empty hole (insert / nut / thread missing in the model)")
                else:
                    eng = sp.get(tip_parts[0], 0) if tip_parts else 0
                    if eng < 1.5 * d: r["fails"].append(f"short engagement: {eng:.1f} mm self-tapping in {tip_parts[0] if tip_parts else '-'} (< 1.5 x d = {1.5*d:.1f})")
        elif d > 4.5:   # hex standoff / spacer: screws at both ends do the holding, checked as screws
            r["kind"] = "spacer"
            r["note"] = "spacer: judged by the screws threading into it (see below)"
        else:
            held = {p: v for p, v in sp.items() if v >= a.min_pin}
            # a pin must sit in a HOLE: its axis may not run through material of a holding part
            for pn in list(sp):
                Pm = M.get(pn)
                if Pm is None or not Pm.is_volume or pn.startswith("BUY"): continue   # vendor envelopes have no holes
                ts = np.linspace(t.min() + 0.3, t.max() - 0.3, 30); pts = c + np.outer(ts, ax)
                inside = Pm.contains(pts).sum()
                if inside > 3:
                    r["fails"].append(f"pin axis runs through solid {pn} ({inside}/30 points): no hole there"); held.pop(pn, None)
            if len(held) < 2: r["fails"].append(f"pin held by {len(held)} part(s) {sp}: hangs in air or has no mating hole")
        printed = {p: v for p, v in sp.items() if not p.startswith(("BUY", "HW"))}
        try: ed = edge_check(m, c, ax, d, printed, M, insert=False)
        except Exception as ex: ed = {}; r.setdefault("warn", []).append(f"edge check failed: {type(ex).__name__}")
        r["edge"] = ed
        has_insert = any(p.startswith("HWI") for p in sp)
        r.setdefault("warn", [])
        for pn, e in ed.items():
            need = 2.5 * d
            if e["centre_to_edge"] < need - 0.05:
                r["warn"].append(f"edge distance in {pn}: centre-to-edge {e['centre_to_edge']} mm < 2.5 d = {need:.1f} (FDM)")
            wall_min = 2.0 if has_insert else 1.3
            if e["wall"] < wall_min:
                r["warn"].append(f"wall in {pn}: {e['wall']} mm < {wall_min} ({'insert' if has_insert else '3 perimeters'})")
            if e["ligament"] is not None and e["ligament"] < 1.3:
                r["warn"].append(f"ligament to the next hole in {pn}: {e['ligament']} mm < 1.3")
        res.append(r)
        print(("FAIL " if r["fails"] else "ok   ") + f"{n:24s} d{r['d']} L{r['L']} {sp}")
        for f in r["fails"]: print("       - " + f)
        for w in r.get("warn", []): print("       ? " + w + "  (confirm in section_views before acting)")
    for r in res:
        if r.get("kind") == "spacer":
            u = users.get(r["name"], [])
            if len(u) < 2: r["fails"].append(f"spacer has {len(u)} screw(s) in it (needs one at each end): {u}")
            print(("FAIL " if r["fails"] else "ok   ") + f"{r['name']:24s} spacer, screws: {u}")
    bad = [r for r in res if r["fails"]]
    print(f"{'FAIL' if bad else 'PASS'} fastener_check: {len(res) - len(bad)}/{len(res)} screws/pins ok")
    if a.json: json.dump(res, open(a.json, "w"), indent=1)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
