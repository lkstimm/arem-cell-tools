#!/usr/bin/env python3
"""Retention / 'fully defined' check (mandatory, G1 + G2): is every part held in every direction?

retention_check.py MESH_DIR --clash clash.json [--ground 'plate_q*'] [--skip 'BUY_cable*,BUY_ffc*,BUY_plug*']
                   [--only 'lcd_*,BUY_lcd'] [--json out.json]

Bodies: every mesh, except flexible parts (cables) and connector envelopes. Bodies joined by a holding fit (screw in
insert/thread/nut, insert melted in, self-tapping, solder, nyloc) are one rigid cluster; dowel pins, washers and
detent balls are NOT joints (a pin locates, it does not hold). The ground cluster is the base (default plate_q*).
For each other cluster and each of 26 directions (axes, edge and corner diagonals) the free travel is measured by
rays: from the cluster's vertices + face centres along d against every other body, and from the other bodies' points
along -d against the cluster; only hits that ENTER a surface count (dot(d, n) < 0). Touching faces block only when
moving into them.
  FAIL  loose      free travel >= the cluster's own size along d: it falls out / lifts off that way
  WARN  play       0.5 mm < free travel < size (rattles; fine only if it is a deliberate clearance, say so)
Edge-edge contacts between sparse meshes can be missed: confirm every FAIL/WARN in a section view.

v0.12 (Lukas 11 Dec 2026: servo tilted out of a body the old check called "fully defined"):
  HOLD PATH  a cluster only counts as held when it is blocked by the ground or by clusters ALREADY proven held
             (iterative from the ground). Floating parts that only hold each other in a ring are not defined.
  TILT       besides 26 translations every cluster is tilted about x/y/z through 9 pivots (bbox corners + centre)
             so far that its farthest point moves --tilt-mm (default 2 mm). If the tilted cluster does not
             overlap the held bodies more than before (manifold boolean), it can tip out: FAIL 'tilts'.
             Joints that rotate by design: --dof '{"idler*": "z", "jaw*": "z"}' (axis letters allowed per pattern).
  NO-HOLD    clash 'allowed' entries whose reason says crush / press pad / interference / friction / quetsch /
             klemm never join clusters (no bond). Their overlap is the tilt baseline, so they cannot block a tilt.
"""
import argparse, glob, os, json, fnmatch, itertools
import numpy as np, trimesh
try:   # embree is ~100x faster; pip install embreex
    from trimesh.ray.ray_pyembree import RayMeshIntersector
except Exception:
    from trimesh.ray.ray_triangle import RayMeshIntersector
NOHOLD = ('crush', 'press pad', 'interference', 'friction', 'quetsch', 'klemm', 'clamp pad')
BOND = ('glued', 'dowel pin press', 'threads into', 'insert melted', 'self-tapping', 'into the OS0', 'screw into', 'soldered', 'nyloc', 'pivot into')
def dirs26():
    D = [np.array(v, float) for v in itertools.product((-1, 0, 1), repeat=3) if any(v)]
    return [d / np.linalg.norm(d) for d in D]
def samples(m, n=2500):
    pts = np.vstack([m.vertices, m.triangles_center])
    if len(pts) > n: pts = pts[np.random.default_rng(0).choice(len(pts), n, replace=False)]
    return pts
def main():
    a = argparse.ArgumentParser(); a.add_argument('meshes'); a.add_argument('--clash', required=True)
    a.add_argument('--ground', default='plate_q*'); a.add_argument('--skip', default='BUY_cable*,BUY_ffc*,BUY_plug*')
    a.add_argument('--only', default=''); a.add_argument('--fasteners', help='fastener_check JSON: screws are joined to their thread provider (insert, nut, standoff, threaded bought part)'); a.add_argument('--declared', help='JSON {pattern: reason} for retention by a bought mechanism (V-mount latch, strap); reported, never silently passed'); a.add_argument('--json'); a.add_argument('--play', type=float, default=0.5); a.add_argument('--tilt-mm', type=float, default=2.0); a.add_argument('--dof', default='{}'); a.add_argument('--no-tilt', action='store_true'); A = a.parse_args()
    skip = [p for p in A.skip.split(',') if p]; ground = [p for p in A.ground.split(',') if p]; only = [p for p in A.only.split(',') if p]
    M = {}
    for f in glob.glob(os.path.join(A.meshes, '*.stl')):
        n = os.path.basename(f)[:-4]
        if not any(fnmatch.fnmatch(n, p) for p in skip): M[n] = trimesh.load(f)
    # clusters (union-find over holding fits)
    par = {n: n for n in M}
    def f(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    NOH = set()
    for p, q, *_r in json.load(open(A.clash))['allowed']:
        why = (_r[-1] if _r else '') if isinstance(_r[-1] if _r else '', str) else str(_r[0])
        if p in M and q in M and any(k in why.lower() for k in NOHOLD): NOH |= {(p, q), (q, p)}; continue
        if p in M and q in M and any(k in why for k in BOND): par[f(p)] = f(q)
    if A.fasteners:
        FD = {x['name']: x for x in json.load(open(A.fasteners))}
        for x in FD.values():
            if not x['name'].startswith('HWS') or x['name'] not in M: continue
            for h in x.get('holds', {}):
                thread = h.startswith(('HWI', 'HWN', 'BUY')) or (h.startswith('HWP') and FD.get(h, {}).get('d', 0) >= 4.5)
                if thread and h in M: par[f(x['name'])] = f(h)
    DECL = json.load(open(A.declared)) if A.declared else {}
    for n in M:
        if any(fnmatch.fnmatch(n, g) for g in ground): par[f(n)] = f(next(m for m in M if any(fnmatch.fnmatch(m, g) for g in ground)))
    C = {}
    for n in M: C.setdefault(f(n), []).append(n)
    gkey = f(next(m for m in M if any(fnmatch.fnmatch(m, g) for g in ground)))
    RI = {}; ri = lambda n: RI.setdefault(n, RayMeshIntersector(M[n]))
    def first_enter(names, origins, d):
        """smallest t >= 0 where rays origins + t d ENTER one of the bodies"""
        best = np.full(len(origins), np.inf)
        for n in names:
            m = M[n]
            # only rays whose line can meet this body's bbox (cheap prefilter), in small chunks (memory)
            lo, hi = m.bounds - 0.01, m.bounds[1] + 0.01 if False else (m.bounds[0] - 0.01, m.bounds[1] + 0.01)
            idx = np.arange(len(origins))
            for k in range(0, len(idx), 4000):
                sl = idx[k:k + 4000]
                loc, ir, it = ri(n).intersects_location(origins[sl], np.tile(d, (len(sl), 1)), multiple_hits=True)
                if not len(ir): continue
                enter = (m.face_normals[it] @ d) < -1e-6
                t = np.einsum('ij,j->i', loc - origins[sl][ir], d)
                ok = enter & (t >= -1e-4)
                np.minimum.at(best, sl[ir[ok]], np.maximum(t[ok], 0))
        return best.min() if len(best) else np.inf
    res = []; D = dirs26(); DOF = json.loads(A.dof)
    try:
        import manifold3d as mf
        MAN = lambda m: mf.Manifold(mf.Mesh(m.vertices.astype(np.float32), m.faces.astype(np.uint32)))
    except ImportError:
        mf = None
    def test(members, obstacles):
        """free translations (rays) and free tilts (booleans) of one cluster against the given obstacle bodies"""
        mesh = trimesh.util.concatenate([M[m] for m in members]); P = samples(mesh)
        lo, hi = mesh.bounds
        others = list(obstacles)   # crush/press contacts never bond; they start overlapped, so rays/tilts ignore them by construction
        out = dict(cluster=sorted(members), loose=[], play=[], tilts=[])
        for d in D:
            size = float(np.ptp(mesh.vertices @ d))
            slo = np.minimum(lo, lo + d * size) - 0.5; shi = np.maximum(hi, hi + d * size) + 0.5
            cand = [n for n in others if np.all(M[n].bounds[1] >= slo) and np.all(M[n].bounds[0] <= shi)]
            t1 = first_enter(cand, P, d) if cand else np.inf
            t2 = np.inf
            for n in cand:
                Q = samples(M[n], 800); Q = Q[np.all((Q >= slo) & (Q <= shi), axis=1)]
                if len(Q): t2 = min(t2, first_enter(members, Q, -d))
            t = min(t1, t2)
            lab = '%+d%+d%+d' % tuple(np.round(d * 1.8).astype(int).clip(-1, 1))
            if t >= size - 0.05: out['loose'].append(lab)
            elif t > A.play: out['play'].append((lab, round(float(t), 2)))
        if mf is not None and not A.no_tilt and not out['loose']:
            allowed = next((v for p_, v in DOF.items() for m in members if fnmatch.fnmatch(m, p_)), '')
            near = [n for n in others if np.all(M[n].bounds[1] >= lo - A.tilt_mm - 1) and np.all(M[n].bounds[0] <= hi + A.tilt_mm + 1)]
            if near:
                OB = MAN(trimesh.util.concatenate([M[n] for n in near])); CM = MAN(mesh); base = (CM ^ OB).volume()
                piv = [np.array(c) for c in itertools.product(*zip(lo, hi))] + [mesh.bounds.mean(0)]
                for ai, axn in enumerate('xyz'):
                    if axn in allowed: continue
                    ax = np.eye(3)[ai]
                    for pv in piv:
                        r = np.max(np.linalg.norm(np.cross(mesh.vertices - pv, ax), axis=1))
                        if r < 1e-6: continue
                        th = A.tilt_mm / r
                        for sg in (1, -1):
                            R = trimesh.transformations.rotation_matrix(sg * th, ax, pv)
                            v = (CM.transform(R[:3, :]) ^ OB).volume()
                            if v - base < 0.3:
                                out['tilts'].append(f"r{axn}{'+' if sg > 0 else '-'} um ({pv[0]:.0f},{pv[1]:.0f},{pv[2]:.0f})"); break
                        if out['tilts'] and out['tilts'][-1].startswith(f"r{axn}"): break
        return out
    # hold path: start from the ground, a cluster is held once blocked (no loose, no tilt) by held bodies only
    held = set(C[gkey]); todo = {k: v for k, v in C.items() if k != gkey and (not only or any(fnmatch.fnmatch(m, p) for m in v for p in only))}
    final = {}
    changed = True
    while changed and todo:
        changed = False
        for key in list(todo):
            o = test(todo[key], sorted(held))
            final[key] = o
            if not o['loose'] and not o['tilts']:
                held |= set(todo.pop(key)); changed = True
    # stalled: parts that only lock as a GROUP (pin + cap + link plates). Test each contact group as one rigid body
    # against the held set; if the group is held, test each member against held + the other group members.
    if todo:
        def touch(a, b):
            la, ha = M[a].bounds; lb, hb = M[b].bounds
            if np.any(la > hb + 0.6) or np.any(lb > ha + 0.6): return False
            if mf is not None and (MAN(M[a]) ^ MAN(M[b])).volume() > 0.01: return True
            pts = samples(M[a], 1500); _, d, _ = trimesh.proximity.closest_point(M[b], pts); return d.min() < 0.6
        keys = list(todo); adj = {k: set() for k in keys}
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                if any(touch(x, y) for x in todo[a] for y in todo[b]): adj[a].add(b); adj[b].add(a)
        seen = set()
        for k in keys:
            if k in seen: continue
            comp, st = [], [k]
            while st:
                x = st.pop()
                if x in seen: continue
                seen.add(x); comp.append(x); st += list(adj[x])
            if len(comp) < 2: continue
            allm = [m for c in comp for m in todo[c]]
            g = test(allm, sorted(held))
            gok = not g['loose'] and not g['tilts']
            print(f"group  {'held' if gok else 'NOT held'}: {', '.join(sorted(allm))[:110]}" + ('' if gok else f"  free {g['loose'][:4]} kippt {g['tilts'][:2]}"))
            if not gok: continue
            ok_all = True
            for c in comp:
                rest = [m for cc in comp if cc != c for m in todo[cc]]
                o = test(todo[c], sorted(held) + rest); o['group'] = True; final[c] = o
                ok_all &= not o['loose'] and not o['tilts']
            if ok_all:
                for c in comp: held |= set(todo.pop(c))
    for key, members in C.items():
        if key == gkey or key not in final: continue
        out = final[key]
        if key in todo and not out['loose'] and not out['tilts']: out['loose'] = ['(no hold path to ground)']
        res.append(out)
        dec = next((why for p, why in DECL.items() for m in members if fnmatch.fnmatch(m, p)), None)
        if dec and (out['loose'] or out['tilts']): out['declared'] = dec; out['loose_geom'] = out['loose'] + out['tilts']; out['loose'] = []; out['tilts'] = []
        tag = 'DECL      ' if dec and out.get('loose_geom') else 'FAIL loose' if out['loose'] else 'FAIL tilts' if out['tilts'] else ('WARN play ' if out['play'] else 'ok        ')
        print(f"{tag} {', '.join(out['cluster'])[:90]}  " + (f"free: {out['loose'][:6]}" if out['loose'] else '') + (f"kippt: {out['tilts'][:3]}" if out['tilts'] else '') + (f" play: {out['play'][:4]}" if out['play'] and not out['loose'] else '') + (f" held by: {out['declared']} (free geometrically: {out['loose_geom'][:4]})" if out.get('declared') else ''))
    nf = sum(1 for r in res if r['loose'] or r.get('tilts')); nw = sum(1 for r in res if r['play'] and not r['loose'])
    print(f"retention_check: {len(res)} clusters, {nf} loose (FAIL), {nw} with play > {A.play} mm (WARN)")
    if A.json: json.dump(res, open(A.json, 'w'), indent=1)
if __name__ == '__main__': main()
