#!/usr/bin/env python3
"""Final QA before ANY print plate (Lukas, 11 Dec 2026: "Wir machen immer final QA: clearance, tolerance chains,
everything properly defined in assembly"). One command, one verdict; FAIL = no plate.

final_qa.py spec.json [--pdm pdm.json] [--json out.json]

spec.json
{
 "states": {"zu": "meshes_zu/", "offen": "meshes_offen/"},      # world-placed STL per part per mechanism state (same names)
 "min_clearance": 0.3,                                           # mm between parts that are not a declared contact
 "contacts": [["pin_A2", "body", "pressed pin"], ["cap", "BUY_servo", "0.1 crush pads", 8.0], ...],
                                                                 # optional 4th value: allowed interference volume mm3 (declared press/crush)
                                                                 # fnmatch patterns; designed contacts/fits may be < min (overlap still FAILs > overlap_tol)
 "overlap_tol": 0.5,                                             # mm3, meshing/tessellation noise
 "fits": [{"name": "pin running", "hole": 6.25, "shaft": 6.0, "min": 0.1, "max": 0.45, "hole_orient": "vertical", "shaft_orient": "vertical"}],
                                                                 # AS-PRINTED diametral clearance: orientation per side is REQUIRED
                                                                 # (vertical | horizontal | teardrop | bought); offsets from "print_offsets" or the defaults below
 "print_offsets": {"hole_vertical": -0.2, "hole_horizontal": -0.25, "hole_teardrop": -0.1, "shaft_vertical": 0.1, "shaft_horizontal": 0.05, "bought": 0.0},
                                                                 # measure with a fit coupon and put the numbers here before the first real part
 "chains": "chains.json",                                        # tolerance_stack.py input (worst case / RSS / MC)
 "retention": {"state": "zu", "clash": "clash.json", "ground": "adapter*", "skip": "M3*,M4*,nut*"}   # retention_check.py
}

1. Clearance matrix: for every pair of parts whose boxes come closer than min_clearance + 1 mm, in every state:
   overlap volume (manifold) and minimum gap (surface samples -> closest point, both directions). A pair below
   min_clearance that is not a declared contact is a FAIL; a declared contact with overlap > overlap_tol is a FAIL.
2. Fits: nominal diametral clearance of every listed fit inside its band (printed holes come out ~0.1 small: say so).
3. Tolerance chains via tolerance_stack.py: worst case, RSS, Monte Carlo.
4. Retention ("fully defined") via retention_check.py on one state: every cluster held in 26 directions.
Look at the section views of every interface as well (section_views.py): numbers do not see a missing chamfer.
"""
import argparse, fnmatch, glob, json, os, subprocess, sys
from pathlib import Path
if __package__:
    from . import fastener_gate
else:
    import fastener_gate
import numpy as np, trimesh
try:
    import manifold3d as mf
except ImportError:
    mf = None
HERE = os.path.dirname(os.path.abspath(__file__))


def man(m):
    return mf.Manifold(mf.Mesh(m.vertices.astype(np.float32), m.faces.astype(np.uint32)))


def declared(a, b, contacts):
    for p, q, *why in contacts:
        if (fnmatch.fnmatch(a, p) and fnmatch.fnmatch(b, q)) or (fnmatch.fnmatch(a, q) and fnmatch.fnmatch(b, p)):
            return (why[0] if why else 'declared'), (float(why[1]) if len(why) > 1 else None)
    return None


def min_gap(A, B, n=4000):
    best = np.inf
    for X, Y in ((A, B), (B, A)):
        pts = X.sample(n, return_index=False) if len(X.faces) else X.vertices
        pts = np.vstack([pts, X.vertices[np.random.default_rng(0).choice(len(X.vertices), min(len(X.vertices), n), replace=False)]])
        lo, hi = Y.bounds[0] - 3, Y.bounds[1] + 3
        pts = pts[np.all((pts >= lo) & (pts <= hi), axis=1)]
        if not len(pts): continue
        _, d, _ = trimesh.proximity.closest_point(Y, pts)
        best = min(best, float(d.min()))
    return best


def clearance(spec):
    res = []; thr = spec.get('min_clearance', 0.3); otol = spec.get('overlap_tol', 0.5); C = spec.get('contacts', [])
    for st, d in spec['states'].items():
        M = {os.path.basename(f)[:-4]: trimesh.load(f) for f in sorted(glob.glob(os.path.join(d, '*.stl')))}
        MM = {k: man(v) for k, v in M.items()}
        names = list(M)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                la, ha = M[a].bounds; lb, hb = M[b].bounds
                if np.any(la > hb + thr + 1) or np.any(lb > ha + thr + 1): continue
                dec = declared(a, b, C); why, allow = dec if dec else (None, None)
                ov = (MM[a] ^ MM[b]).volume()
                gap = 0.0 if ov > otol else min_gap(M[a], M[b])
                lim = allow if allow is not None else otol      # declared interference (crush pads, press fits): max overlap mm3
                bad = (ov > lim) if why else (ov > otol or gap < thr)
                if bad or why is None and gap < thr + 0.2:
                    res.append(dict(state=st, a=a, b=b, overlap=round(ov, 2), gap=round(gap, 3), contact=why, verdict='FAIL' if bad else 'ok'))
    return res


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('spec'); ap.add_argument('--json'); ap.add_argument('--pdm'); A = ap.parse_args()
    spec = json.load(open(A.spec)); base = os.path.dirname(os.path.abspath(A.spec))
    spec['states'] = {k: os.path.join(base, v) for k, v in spec['states'].items()}
    if not spec['states']:
        sys.exit('FAIL final QA requires at least one mechanism state')
    for state, directory in spec['states'].items():
        if not glob.glob(os.path.join(directory, '*.stl')):
            sys.exit(f'FAIL no STL meshes for state {state} in {directory}')
    if mf is None:
        sys.exit('FAIL final QA requires manifold3d for overlap checks')
    out = {}; fail = 0
    print('== 0 fastener installation, seat and direct service')
    try:
        ref=Path(A.pdm) if A.pdm else Path(base)/spec.get('pdm','pdm.json')
        pdm=fastener_gate.load_json(ref) if A.pdm or 'pdm' in spec or ref.exists() else {}
        names={k:fastener_gate.mesh_names(d) for k,d in spec['states'].items()}
        if (fastener_gate.required(pdm,set().union(*names.values())) or
                fastener_gate.required(spec) or 'fastener_state' in spec):
            fastener_gate.need(pdm, 'provide the PDM for the assembly')
            key=spec.get('fastener_state',next(iter(names)))
            fastener_gate.need(key in names,'invalid fastener_state')
            fastener_gate.need(all(s==names[key] for s in names.values()),'fastener assembly changes between states')
            report=fastener_gate.enforce(pdm,spec['states'][key],plate=True,pdm_file=ref)
            fastener_gate.need(report is not None,'missing fastener evidence')
            out['fastener_review']={'sha256':fastener_gate.digest(report),'count':len(report['rows']),'status':'PASS'}
        else:
            out['fastener_review']={'status':'N/A'}
    except (ValueError,KeyError,TypeError,OSError) as exc:
        out['fastener_review']={'status':'FAIL','error':str(exc)}
        if A.json:
            Path(A.json).write_text(json.dumps(out,indent=2))
        sys.exit(f'FAIL final QA: {exc}')
    print('  '+out['fastener_review']['status'])
    print('== 1 clearance matrix (min %.2f mm)' % spec.get('min_clearance', 0.3))
    out['clearance'] = clearance(spec)
    for r in out['clearance']:
        print(f"  {r['verdict']:4} {r['state']:6} {r['a']} / {r['b']}: gap {r['gap']} mm, overlap {r['overlap']} mm3" + (f"  [{r['contact']}]" if r['contact'] else ''))
    fail += sum(r['verdict'] == 'FAIL' for r in out['clearance'])
    print('  (pairs not listed: gap >= min + 0.2 mm)')
    print('== 2 fits (AS-PRINTED diametral clearance, per print orientation)')
    out['fits'] = []
    OFF = {"hole_vertical": -0.2, "hole_horizontal": -0.25, "hole_teardrop": -0.1, "shaft_vertical": 0.1, "shaft_horizontal": 0.05, "bought": 0.0}
    OFF.update(spec.get('print_offsets', {}))
    for f in spec.get('fits', []):
        ho, so = f.get('hole_orient'), f.get('shaft_orient')
        if ho is None or so is None:
            fail += 1; print(f"  FAIL {f['name']}: print orientation of hole/shaft missing (as-printed fit cannot be judged)"); continue
        oh = OFF['bought'] if ho == 'bought' else OFF[f'hole_{ho}']; osf = OFF['bought'] if so == 'bought' else OFF[f'shaft_{so}']
        c = round(f['hole'] - f['shaft'], 3); cp = round((f['hole'] + oh) - (f['shaft'] + osf), 3)
        ok = f.get('min', -9) <= cp <= f.get('max', 9); fail += not ok
        out['fits'].append(dict(f, clearance=c, as_printed=cp, ok=ok))
        print(f"  {'ok  ' if ok else 'FAIL'} {f['name']}: {f['hole']} ({ho}) / {f['shaft']} ({so}) -> nominal {c}, as printed {cp} mm (band {f.get('min')}..{f.get('max')})")
    if spec.get('chains'):
        print('== 3 tolerance chains')
        r = subprocess.run([sys.executable, os.path.join(HERE, 'tolerance_stack.py'), os.path.join(base, spec['chains'])], capture_output=True, text=True)
        print('  ' + r.stdout.strip().replace('\n', '\n  ')); out['chains'] = r.stdout; fail += r.returncode != 0
    if spec.get('retention'):
        R = spec['retention']; cl = json.load(open(os.path.join(base, R['clash'])))
        print('== 4a bought parts fixed positively: screws into their own threads, or form lock proven by the hold path (never friction)')
        names = [os.path.basename(f)[:-4] for f in glob.glob(os.path.join(spec['states'][R['state']], '*.stl'))]
        for b in [n for n in names if fnmatch.fnmatch(n, R.get('bought', 'BUY_*'))]:
            bonds = [a for a in cl.get('allowed', []) if b in a[:2] and any(k in a[2].lower() for k in ('screw', 'bolt', 'schraub'))]
            if not bonds:
                print(f"  form {b}: no screw bond -> must be FORM-LOCKED: the retention hold path below (crush/press never count) decides")
            else: print(f"  ok   {b}: {len(bonds)} screw bond(s)")
        # declared interference (crush ribs, press pads) is NOT retention: say so if such a contact touches a bought part
        for c in spec.get('contacts', []):
            if len(c) > 3 and any(fnmatch.fnmatch(n, c[0]) or fnmatch.fnmatch(n, c[1]) for n in names if n.startswith('BUY_')):
                print(f"  note {c[0]}/{c[1]}: interference contact ({c[2]}) is not counted as holding")
        print('== 4 retention / fully defined (state %s)' % R['state'])
        cmd = [sys.executable, os.path.join(HERE, 'retention_check.py'), spec['states'][R['state']], '--clash', os.path.join(base, R['clash']), '--ground', R.get('ground', 'plate*')]
        if R.get('skip'): cmd += ['--skip', R['skip']]
        if R.get('declared'): cmd += ['--declared', os.path.join(base, R['declared'])]
        if R.get('dof'): cmd += ['--dof', json.dumps(R['dof'])]
        r = subprocess.run(cmd, capture_output=True, text=True)
        print('  ' + (r.stdout + r.stderr[-800:]).strip().replace('\n', '\n  ')); out['retention'] = r.stdout
        import re; mm = re.search(r'(\d+) loose', r.stdout); fail += (int(mm.group(1)) if mm else 1)   # no summary line = check did not run = FAIL
    print(f"final_qa: {'FAIL (%d) - no print plate' % fail if fail else 'PASS'}")
    if A.json: json.dump(out, open(A.json, 'w'), indent=1, default=str)
    sys.exit(1 if fail else 0)


if __name__ == '__main__':
    main()
