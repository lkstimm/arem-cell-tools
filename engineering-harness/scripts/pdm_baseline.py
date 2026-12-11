#!/usr/bin/env python3
"""Freeze a baseline: copy outputs, checks and pdm.json into baselines/<version>/ with a sha256 manifest.

Usage: pdm_baseline.py PROJECT_DIR VERSION --summary "..." [--parent v6] [--closes F3,F4]
       [--files out/*.stl out/*.step ...] [--meshes out/render_meshes] [--glb out/model.glb] [--checks checks/*.json]

Refuses to overwrite an existing baseline. Appends the baseline to pdm.json["baselines"] and sets
pdm.json["baseline"] = VERSION. Writes model_glb_b64.txt next to the glb for the explorer artifact.
"""
import argparse, base64, datetime, glob, hashlib, json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def gate_statuses(pdm):
    """Read the gate map or the named gate records used by the PDM explorer."""
    gates = pdm.get("gates", {})
    if isinstance(gates, dict):
        return dict(gates)
    statuses = {}
    for gate in gates:
        key = gate["id"]
        if key in statuses:
            raise ValueError(f"duplicate gate {key}")
        statuses[key] = gate.get("status", "open")
    return statuses


def print_gate_passed(status):
    return status in ("pass", "pass with waivers")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("project"); ap.add_argument("version"); ap.add_argument("--summary", required=True)
    ap.add_argument("--parent"); ap.add_argument("--closes", default=""); ap.add_argument("--files", nargs="*", default=[])
    ap.add_argument("--meshes"); ap.add_argument("--glb"); ap.add_argument("--checks", nargs="*", default=[])
    a = ap.parse_args()
    P = os.path.abspath(a.project); dst = os.path.join(P, "baselines", a.version)
    if os.path.exists(dst): sys.exit(f"baseline {a.version} exists - make a new version instead of overwriting")
    os.makedirs(dst)
    def cp(src, sub=""):
        d = os.path.join(dst, sub); os.makedirs(d, exist_ok=True); shutil.copy2(src, d)
    for pat in a.files:
        for f in glob.glob(os.path.join(P, pat)): cp(f, "files")
    if a.meshes:
        for f in glob.glob(os.path.join(P, a.meshes, "*.stl")): cp(f, "render_meshes")
    if a.glb:
        g = os.path.join(P, a.glb); cp(g)
        open(os.path.join(dst, "model_glb_b64.txt"), "w").write(base64.b64encode(open(g, "rb").read()).decode())
    for pat in a.checks:
        for f in glob.glob(os.path.join(P, pat)): cp(f, "checks")
    pdm_p = os.path.join(P, "pdm.json"); pdm = json.load(open(pdm_p))
    hv = json.load(open(os.path.join(HERE, "..", ".claude-plugin", "plugin.json"))).get("version")
    entry = dict(version=a.version, date=datetime.date.today().isoformat(), parent=a.parent, summary=a.summary,
                 closes=[c for c in a.closes.split(",") if c], harness_version=hv,
                 gates=gate_statuses(pdm))
    pdm.setdefault("baselines", []).append(entry); pdm["baseline"] = a.version; pdm["harness_version"] = hv
    for f in pdm.get("findings", []):
        if f.get("id") in entry["closes"]: f["status"] = f"fixed in {a.version}"
    json.dump(pdm, open(pdm_p, "w"), indent=1, ensure_ascii=False)
    shutil.copy2(pdm_p, dst)
    man = {os.path.relpath(os.path.join(r, f), dst): sha(os.path.join(r, f)) for r, _, fs in os.walk(dst) for f in fs}
    json.dump(dict(entry, files=man), open(os.path.join(dst, "manifest.json"), "w"), indent=1)
    print(f"baseline {a.version} frozen: {len(man)} files -> {dst}")


if __name__ == "__main__":
    main()
