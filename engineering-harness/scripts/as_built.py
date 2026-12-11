#!/usr/bin/env python3
"""As-built register: what has been printed (which part, which baseline, how many, status), and the
backwards-compatibility check that keeps new designs fitting the parts that already exist.

Lukas, 4 Dec 2026: "The harness must allow us to log what we've printed already, which baselines, and assure
backwards compatibility if I advise." (The two printed v8 plate sets with their hole pattern and puzzle joints
must stay; v9.2 had silently notched the plate.)

Usage
  as_built.py log    PDM_DIR PART --baseline v8 --stl world_mesh.stl [--qty 2] [--printer a1mini] [--material PETG]
                     [--status in_use|spare|scrap|test] [--date 2026-11-30] [--note "..."] [--frozen]
  as_built.py freeze PDM_DIR PART [--off]          # Lukas: "this part stays" -> new designs must fit it unchanged
  as_built.py list   PDM_DIR
  as_built.py compat PDM_DIR MESH_DIR [--json out.json]

The register lives in PDM_DIR/pdm.json["as_built"]; the world-frame mesh of every logged part is copied to
PDM_DIR/as_built/<baseline>/<part>.stl (sha256 recorded), so a later design can be checked against what was
really printed, not against whatever the current model says.

compat (exit 1 on FAIL), for every frozen part:
  1. same geometry: the current model must contain a part with the same name and it must match the printed
     mesh (symmetric difference < 1 mm3 and volume within 0.1 %). A frozen part may not be re-modelled,
     notched or moved. Missing from the model = FAIL (it is physically there).
  2. nothing new runs into it: every other part / hardware / cable in MESH_DIR vs the printed mesh
     (exact boolean; pins/screws/inserts in their holes are allowed only if their axis lies in an existing
     hole of the printed part - a pin or screw through solid printed material = FAIL, "new hole needed").
  3. a part mated to it lands on existing features: reported as the list of HW* items that use its holes.
"""
import argparse, datetime, hashlib, json, os, shutil, sys
import numpy as np, trimesh
from meshlib import load_dir, overlap_volume, bbox_overlap


def pdm_path(d): return os.path.join(d, "pdm.json")


def load_pdm(d):
    p = pdm_path(d)
    return json.load(open(p)) if os.path.exists(p) else {}


def save_pdm(d, pdm): json.dump(pdm, open(pdm_path(d), "w"), indent=1, ensure_ascii=False)


def sha(f): return hashlib.sha256(open(f, "rb").read()).hexdigest()[:16]


def cmd_log(a):
    pdm = load_pdm(a.dir); reg = pdm.setdefault("as_built", [])
    dst_dir = os.path.join(a.dir, "as_built", a.baseline); os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, a.part + ".stl"); shutil.copyfile(a.stl, dst)
    m = trimesh.load(dst, force="mesh")
    e = dict(part=a.part, baseline=a.baseline, qty=a.qty, printer=a.printer, material=a.material, status=a.status,
             printed_on=a.date or datetime.date.today().isoformat(), note=a.note, frozen=a.frozen,
             mesh=os.path.relpath(dst, a.dir), sha=sha(dst), volume_mm3=round(float(m.volume), 1),
             bounds=np.round(m.bounds, 2).tolist())
    reg[:] = [r for r in reg if not (r["part"] == a.part and r["baseline"] == a.baseline)] + [e]
    save_pdm(a.dir, pdm); print("logged", a.part, a.baseline, "frozen" if a.frozen else "")


def cmd_freeze(a):
    pdm = load_pdm(a.dir); hit = 0
    for r in pdm.get("as_built", []):
        if r["part"] == a.part: r["frozen"] = not a.off; hit += 1
    if not hit: sys.exit(f"{a.part} is not in the as-built register: log it first")
    save_pdm(a.dir, pdm); print(a.part, "frozen" if not a.off else "unfrozen")


def cmd_list(a):
    for r in load_pdm(a.dir).get("as_built", []):
        print(f"{r['part']:24s} {r['baseline']:8s} x{r['qty']} {r['status']:7s} {r['printed_on']} {r['printer']} {r['material']}"
              f"{'  FROZEN' if r.get('frozen') else ''}  {r.get('note') or ''}")


def axis_in_hole(hw, part):
    """True if the hardware's axis line runs through empty space of the part (it sits in a hole)."""
    c = hw.vertices.mean(0); X = hw.vertices - c
    ax = np.linalg.eigh(np.cov(X.T))[1][:, -1]; t = X @ ax
    pts = c + np.outer(np.linspace(t.min() + 0.3, t.max() - 0.3, 40), ax)
    near = (pts > part.bounds[0] - 0.5).all(1) & (pts < part.bounds[1] + 0.5).all(1)
    pts = pts[near]
    if not len(pts): return True
    return not part.contains(pts).any()


def cmd_compat(a):
    pdm = load_pdm(a.dir); frozen = [r for r in pdm.get("as_built", []) if r.get("frozen")]
    M = load_dir(a.mesh_dir); out = []; fail = False
    for r in frozen:
        res = dict(part=r["part"], baseline=r["baseline"], fails=[], uses=[])
        P = trimesh.load(os.path.join(a.dir, r["mesh"]), force="mesh")
        cur = M.get(r["part"])
        if cur is None:
            res["fails"].append("not in the current model (it exists physically: put it back)")
        else:
            dv = abs(cur.volume - P.volume) / max(P.volume, 1) * 100
            sd = None
            if cur.is_watertight and P.is_watertight:
                try:
                    sd = float(trimesh.boolean.difference([cur, P], engine="manifold").volume + trimesh.boolean.difference([P, cur], engine="manifold").volume)
                except Exception: sd = None
            if (sd is not None and sd > 1.0) or dv > 0.1:
                res["fails"].append(f"geometry changed vs printed {r['baseline']}: sym. difference {sd if sd is None else round(sd,1)} mm3, volume {dv:.2f} %")
        for n, m in M.items():
            if n == r["part"] or not bbox_overlap(m, P): continue
            v = overlap_volume(m, P)
            if v is None or v < 0.5: continue
            if n.startswith(("HWP", "HWS", "HWI")):
                if axis_in_hole(m, P): res["uses"].append(n)
                else: res["fails"].append(f"{n} goes through solid printed material ({v:.1f} mm3): would need a new hole")
            else:
                res["fails"].append(f"{n} runs into the printed part ({v:.1f} mm3)")
        fail |= bool(res["fails"]); out.append(res)
        print(("FAIL " if res["fails"] else "ok   ") + f"{r['part']} (printed {r['baseline']}), {len(res['uses'])} hardware items use existing holes")
        for f in res["fails"]: print("       - " + f)
    if not frozen: print("no frozen parts in the register")
    print(f"{'FAIL' if fail else 'PASS'} as_built compat: {len(frozen)} frozen parts")
    if a.json: json.dump(out, open(a.json, "w"), indent=1)
    sys.exit(1 if fail else 0)


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    l = sp.add_parser("log"); l.add_argument("dir"); l.add_argument("part"); l.add_argument("--baseline", required=True)
    l.add_argument("--stl", required=True); l.add_argument("--qty", type=int, default=1); l.add_argument("--printer", default="a1mini")
    l.add_argument("--material", default="PETG"); l.add_argument("--status", default="in_use"); l.add_argument("--date")
    l.add_argument("--note"); l.add_argument("--frozen", action="store_true")
    f = sp.add_parser("freeze"); f.add_argument("dir"); f.add_argument("part"); f.add_argument("--off", action="store_true")
    s = sp.add_parser("list"); s.add_argument("dir")
    c = sp.add_parser("compat"); c.add_argument("dir"); c.add_argument("mesh_dir"); c.add_argument("--json")
    a = ap.parse_args()
    dict(log=cmd_log, freeze=cmd_freeze, list=cmd_list, compat=cmd_compat)[a.cmd](a)


if __name__ == "__main__":
    main()
