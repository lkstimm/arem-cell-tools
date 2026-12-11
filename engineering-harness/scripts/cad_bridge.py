#!/usr/bin/env python3
"""Bridge a text-to-cad model into the harness pipeline (harness 0.3.0).

Run with cad's own runner so the kernel and the server are there:

    cad run SCRIPTS/cad_bridge.py src/model.py model_fn OUT_DIR [--tolerance 0.05] [--pose NAME ...] [--sweep JOINT FROM TO]

It builds the @model function, then writes into OUT_DIR:
  render_meshes/<label>.stl   one world-frame STL per leaf part (mm, z up) - the input of clash_check,
                              access/sweep/fov/mass checks and make_glb.py (unchanged explorer path)
  model.step, model_cad.glb   the assembly as cad exports it (STEP for vendors/baselines)
  render_meshes__<state>/     with --states: the same per mechanism state (explorer entries vX.Y-<state>)
  cad_checks.json             cad's exact B-rep interference (as built + every mechanism state + sweeps),
                              joint ranges (stops found from geometry) and the inspect summary
Labels must follow the mesh convention: printed parts plain names, bought parts BUY_*, cables BUY_cable*/
BUY_ffc*/BUY_plug*, fastener heads fast_*. Exit code 1 if cad reports an unintended interference.
"""
import argparse, importlib.util, json, os, re, shutil, subprocess, sys


def run_cad(args):
    exe = shutil.which("cad") or os.path.expanduser("~/.local/bin/cad")
    env = dict(os.environ, CAD_UPDATE_CHECK="0", CAD_TELEMETRY="0", DO_NOT_TRACK="1")
    p = subprocess.run([exe, *args], capture_output=True, text=True, env=env)
    txt = p.stdout.strip()
    for cand in (txt, (txt.splitlines() or [""])[-1]):
        try:
            return p.returncode, json.loads(cand), p.stderr
        except json.JSONDecodeError:
            pass
    return p.returncode, {"raw": p.stdout}, p.stderr


def leaves(shape, loc=None, path=()):
    import build123d as bd
    loc = loc if loc is not None else bd.Location()
    kids = list(getattr(shape, "children", ()) or ())
    if not kids:
        yield path, shape, loc
        return
    here = loc * shape.location if path else loc
    for k in kids:
        yield from leaves(k, here, path + (k.label or "part",))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script"); ap.add_argument("fn"); ap.add_argument("out")
    ap.add_argument("--tolerance", type=float, default=0.05)
    ap.add_argument("--pose", action="append", default=[], help="extra pose for interference (state name or JSON)")
    ap.add_argument("--sweep", nargs=3, action="append", default=[], metavar=("JOINT", "FROM", "TO"))
    ap.add_argument("--states", action="store_true", help="also write render_meshes__<state>/ per mechanism state")
    ap.add_argument("--step", type=float, default=2.0, help="sweep step (deg or mm)")
    ap.add_argument("--fit", nargs=2, action="append", default=[], metavar=("A", "B"))
    a = ap.parse_args()

    import build123d as bd
    spec = importlib.util.spec_from_file_location("m", a.script); m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(os.path.abspath(a.script))); spec.loader.exec_module(m)
    h = getattr(m, a.fn)()
    mesh_dir = os.path.join(a.out, "render_meshes"); os.makedirs(mesh_dir, exist_ok=True)

    def dump(shape, folder):
        os.makedirs(folder, exist_ok=True); names = {}
        for path, part, loc in leaves(shape):
            leaf = path[-1] if path else ""
            if len(path) > 1 and (not leaf or leaf.isdigit() or leaf.lower().startswith(("solid", "part"))):
                leaf = f"{path[-2]}_{leaf or 'part'}"          # numbered children of a group keep the group's name (HWS_x_85)
            name = re.sub(r"[^A-Za-z0-9_.-]+", "_", leaf or "part")
            if name in names:
                names[name] += 1; name = f"{name}_{names[name]}"
            else:
                names[name] = 0
            bd.export_stl(part.moved(loc), os.path.join(folder, name + ".stl"), tolerance=a.tolerance)

    dump(h.shape, mesh_dir)
    h.export(os.path.join(a.out, "model.step"))
    h.export(os.path.join(a.out, "model_cad.glb"))

    _, insp, _ = run_cad(["model", "inspect", h.id, "--json"])
    states = []
    try:
        states = [st["name"] for st in (insp or {}).get("summary", {}).get("states", [])]
    except Exception:
        pass
    poses = [p for p in dict.fromkeys(states + a.pose) if p]
    icmd = ["model", "interference", h.id, "--json"]
    for p in poses: icmd += ["--pose", p]
    for j, f, t in a.sweep: icmd += ["--sweep", j, f, t]
    import fnmatch
    labels = [os.path.splitext(f)[0] for f in os.listdir(mesh_dir)]
    hit = lambda pat: pat == "*" or any(fnmatch.fnmatch(n, pat) for n in labels)
    for x, y in a.fit:                       # cad refuses a fit that matches no part: keep only pairs present in this model
        if hit(x) and hit(y):
            icmd += ["--fit", x, y]
        else:
            print("  fit skipped (no matching part in this model):", x, y)
    if a.sweep: icmd += ["--step", str(a.step)]
    _, interf, ierr = run_cad(icmd)
    if a.states:   # one world-frame mesh set per mechanism state, for explorer configuration entries
        from cad.build123d import posed
        for st in states:
            try:
                ps = posed(h, st); dump(getattr(ps, "shape", ps), os.path.join(a.out, f"render_meshes__{st}"))
            except Exception as e:
                print("  pose export failed:", st, e)
    _, ranges, _ = run_cad(["model", "ranges", h.id, "--json"])

    res = {"tool": "text-to-cad", "doc_id": h.id, "parts": sorted(os.listdir(mesh_dir)), "poses": poses, "ok": bool((interf or {}).get("ok")),
           "interference": interf, "interference_stderr": ierr[-2000:], "ranges": ranges, "inspect": insp}
    json.dump(res, open(os.path.join(a.out, "cad_checks.json"), "w"), indent=1, default=str)
    bad = not (interf or {}).get("ok", False)
    print(("FAIL" if bad else "PASS"), "cad interference |", (interf or {}).get("summary", ierr[-300:]))
    for f in (interf or {}).get("findings", []):
        print("  -", f.get("location"), f.get("message"))
    for f in (ranges or {}).get("findings", []):
        print("  ranges:", f.get("location"), f.get("message"))
    print("  meshes:", len(res["parts"]), "->", mesh_dir)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
