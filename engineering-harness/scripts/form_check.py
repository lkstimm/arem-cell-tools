#!/usr/bin/env python3
"""form_check.py - industrial-design / load-path form gate (Lukas, 10 Dec 2026: "kann nicht sein, dass so dämliche Form-an-Form
geklatschte Designs kommen, mit nur rechten Winkeln, ohne Phasen, Rundungen").

Finds SHARP EDGES on full-precision meshes of printed parts:
  - concave sharp edges (internal corners, notch = stress raiser, broken load path)  -> FAIL above the limit
  - convex sharp edges (unbroken outer edges: chips, hurts hands, looks like box-on-box) -> WARN above the limit
A filleted / chamfered edge is tessellated into facets whose dihedral angles are small (< ANG deg each), so it does not count.
Functional sharp edges (pin bores, horn screw holes, contact faces, grip grooves, text deboss) are allowed via --allow boxes
(JSON list of {name, min:[x,y,z], max:[x,y,z]}) - every allowed zone needs a reason in the design log.

usage: form_check.py part.stl [part2.stl ...] [--allow allow.json] [--ang 60] [--concave-max 1.5] [--convex-max 0.6] [--json out.json]
calibration (10 Dec 2026): box-on-box OBX-G-101 Rev A = 2.06 / 1.87 (FAIL), SDF-rounded Rev C = 1.05 / 0.44 (PASS); tighten as more designs pass.
limits are sharp-edge length per sqrt(surface area) (dimensionless), so they scale with part size.
Prints per part: sharp concave/convex length, normalised score, PASS/WARN/FAIL and the 8 worst clusters with centre coordinates."""
import sys, json, argparse
import numpy as np
import trimesh


def analyse(path, allow, ang):
    m = trimesh.load(path, force='mesh')
    adj_ang = np.degrees(m.face_adjacency_angles)
    conv = m.face_adjacency_convex
    edges = m.face_adjacency_edges
    p0, p1 = m.vertices[edges[:, 0]], m.vertices[edges[:, 1]]
    L = np.linalg.norm(p1 - p0, axis=1)
    mid = (p0 + p1) / 2
    sharp = adj_ang >= ang
    keep = np.ones(len(L), bool)
    for a in allow:
        lo, hi = np.array(a['min']), np.array(a['max'])
        keep &= ~np.all((mid >= lo) & (mid <= hi), axis=1)
    s_cc = sharp & ~conv & keep
    s_cv = sharp & conv & keep
    norm = np.sqrt(m.area)
    res = dict(part=path, area_mm2=round(float(m.area)), concave_mm=round(float(L[s_cc].sum()), 1), convex_mm=round(float(L[s_cv].sum()), 1),
               concave_score=round(float(L[s_cc].sum() / norm), 3), convex_score=round(float(L[s_cv].sum() / norm), 3))
    # clusters: grid 5 mm
    cl = {}
    for i in np.where(s_cc)[0]:
        k = tuple((mid[i] // 5).astype(int)); cl.setdefault(k, [0.0, np.zeros(3), 0]); cl[k][0] += L[i]; cl[k][1] += mid[i]; cl[k][2] += 1
    worst = sorted(cl.values(), key=lambda v: -v[0])[:8]
    res['worst_concave'] = [dict(len_mm=round(v[0], 1), at=[round(x, 1) for x in (v[1] / v[2])]) for v in worst]
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('parts', nargs='+')
    ap.add_argument('--allow')
    ap.add_argument('--ang', type=float, default=60.0)
    ap.add_argument('--concave-max', type=float, default=1.5)
    ap.add_argument('--convex-max', type=float, default=0.6)
    ap.add_argument('--json')
    a = ap.parse_args()
    allow = json.load(open(a.allow)) if a.allow else []
    out, worst_status = [], 'PASS'
    for p in a.parts:
        r = analyse(p, allow, a.ang)
        st = 'PASS'
        if r['convex_score'] > a.convex_max: st = 'WARN'
        if r['concave_score'] > a.concave_max: st = 'FAIL'
        r['status'] = st; out.append(r)
        if st == 'FAIL' or (st == 'WARN' and worst_status == 'PASS'): worst_status = st
        print(f"{st:4}  {p}: concave {r['concave_mm']} mm (score {r['concave_score']}, max {a.concave_max}) | convex {r['convex_mm']} mm (score {r['convex_score']}, max {a.convex_max})")
        for w in r['worst_concave'][:5]:
            print(f"        notch {w['len_mm']} mm at {w['at']}")
    if a.json:
        json.dump(out, open(a.json, 'w'), indent=1)
    print('RESULT', worst_status)
    sys.exit(1 if worst_status == 'FAIL' else 0)


if __name__ == '__main__':
    main()
