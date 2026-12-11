#!/usr/bin/env python3
"""DFA pass: count, classify and challenge every part and fastener of an assembly.

Usage: dfa_pass.py functions.json [--meshes MESH_DIR] [--json out.json] [--md out.md]

functions.json (written by the reviewer, one entry per part DESIGN or fastener group; mesh patterns fnmatch):
[{"group": "cam pod front", "pattern": "cam_pod_mono_L,cam_pod_color,cam_pod_mono_R", "kind": "printed",
  "function": "carry camera cradle at pitch", "moves": false, "other_material": false, "service": "rarely",
  "adjustable": false, "joins_to": "plate", "joint": "2 pins + 1 screw"},
 {"group": "pivot screws", "pattern": "HWS_cam_*_pivot*", "kind": "screw", "function": "pitch axis", "moves": true,
  "other_material": true, "service": "once", "adjustable": true, "need": "pitch chosen once (30 deg)",
  "thread": "insert", "back_side_reachable": true, "into_frozen": false, "screw_type": "ISO 7380"}]
keep: "reason" marks a part essential for a stated reason (bed size, frozen part, bought module).
kind: ref (clearance body, not counted) | standoff | printed | bought | screw | nut | washer | insert | pin | plunger | clip | cable
Rules (FAIL lines): sheet-metal screw (ISO 7049 / DIN 7981 / 'ST') into printed plastic; insert where the back side is
reachable (use a nut); insert or new hole in a frozen part; adjustable feature adjusted 'once' (make it fixed);
non-moving, same-material, no-service part (merge candidate).
Times (s, manual, Boothroyd-style rough): printed part 4, bought part 6, screw 8, nut 6, washer 3, insert 15 (heat),
pin 5, plunger 8, clip/snap 2, cable 10. DFA index = 3 s * Nmin / total time.
"""
import argparse, json, fnmatch, glob, os
T = dict(ref=0, standoff=6, printed=4, bought=6, screw=8, nut=6, washer=3, insert=15, pin=5, plunger=8, clip=2, cable=10)
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("functions"); ap.add_argument("--meshes"); ap.add_argument("--json"); ap.add_argument("--md")
    a = ap.parse_args(); F = json.load(open(a.functions))
    names = [os.path.basename(f)[:-4] for f in glob.glob((a.meshes or ".") + "/*.stl")] if a.meshes else []
    rows, fails, cands = [], [], []; total = 0; nmin = 0; covered = set()
    for g in F:
        pats = [p.strip() for p in g["pattern"].split(",")]
        n = sum(1 for x in names if any(fnmatch.fnmatch(x, p) for p in pats)) if names else g.get("qty", 1)
        covered |= {x for x in names if any(fnmatch.fnmatch(x, p) for p in pats)}
        t = n * T.get(g["kind"], 5); total += t
        if g["kind"] == "ref":  # connector bodies etc. shown for clearance only, not separate parts
            covered |= {x for x in names if any(fnmatch.fnmatch(x, p) for p in pats)}; continue
        essential = g.get("moves") or g.get("other_material") or g.get("service") in ("often", "field") or bool(g.get("keep"))
        if g["kind"] in ("screw", "nut", "washer", "insert", "plunger", "standoff"): essential = bool(g.get("keep")) or (g.get("adjustable", False) is False and g.get("service") in ("often", "field"))
        nmin += n if essential else 0
        st = g.get("screw_type", "")
        if g["kind"] == "screw" and any(k in st for k in ("7049", "7981", "ST2", "ST3", "ST ")) and g.get("into", "printed") == "printed":
            fails.append(f"{g['group']}: sheet-metal screw {st} into printed plastic -> nut / insert / thread-forming screw for plastics")
        if g.get("thread") == "insert" and g.get("back_side_reachable"):
            fails.append(f"{g['group']}: insert although the back side is reachable -> bolt + nut")
        if g.get("into_frozen"):
            fails.append(f"{g['group']}: insert/hole in a frozen (already printed) part -> use existing holes with a nut")
        if g.get("adjustable") and g.get("service") == "once":
            fails.append(f"{g['group']}: adjustable but set once ({g.get('need','')}) -> make it fixed, reprint variants")
        if not essential and g["kind"] in ("printed",):
            cands.append(f"{g['group']} (x{n}): no motion, same material, no service need -> merge with {g.get('joins_to','neighbour')}")
        if not essential and g["kind"] in ("screw", "nut", "washer", "insert", "plunger", "pin", "standoff"):
            cands.append(f"{g['group']} (x{n}): joins parts that could be one print or snap together -> {g.get('alternative','merge / snap fit')}")
        rows.append(dict(keep=g.get("keep", ""), group=g["group"], n=n, kind=g["kind"], function=g["function"], essential=bool(essential), time_s=t))
    unc = sorted(set(names) - covered) if names else []
    idx = 3 * nmin / total if total else 0
    out = dict(rows=rows, parts=sum(r["n"] for r in rows), nmin=nmin, time_s=total, dfa_index=round(idx, 3), fails=fails, candidates=cands, unclassified=unc)
    for r in rows: print(f"{'*' if r['essential'] else ' '} {r['n']:4d}  {r['kind']:8s} {r['group']:34s} {r['time_s']:5d} s  {r['function']}")
    print(f"\nparts+fasteners {out['parts']}, theoretical minimum {nmin}, assembly ~{total/60:.1f} min, DFA index {idx:.2f} (good designs 0.3-0.6)")
    for f in fails: print("FAIL", f)
    for c in cands: print("MERGE?", c)
    if unc: print("not classified (add to functions.json):", unc[:20], "..." if len(unc) > 20 else "")
    if a.json: json.dump(out, open(a.json, "w"), indent=1, ensure_ascii=False)
    if a.md:
        L = [f"# DFA pass\n", f"Parts + fasteners: **{out['parts']}** · theoretical minimum **{nmin}** · assembly ≈ **{total/60:.1f} min** · DFA index **{idx:.2f}**\n",
             "| essential | qty | kind | group | function |", "|---|---|---|---|---|"]
        L += [f"| {'yes' if r['essential'] else 'no'} | {r['n']} | {r['kind']} | {r['group']} | {r['function']} |" for r in rows]
        L += ["\n## Rule violations"] + [f"- {f}" for f in fails] + ["\n## Merge / print-in-place candidates"] + [f"- {c}" for c in cands]
        open(a.md, "w").write("\n".join(L))
if __name__ == "__main__":
    main()
