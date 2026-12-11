#!/usr/bin/env python3
"""Documentation sync gate: model, parts list, part numbers, assembly instructions and STEP exports must describe
the SAME baseline. Runs after every build/fix round and is part of G2. Exit 1 on any FAIL.

sync_check.py --meshes MESH_DIR --ids part_ids.json --pdm pdm.json --manifest ikea/manifest.json
              [--doc ikea/X.pdf] [--step-dir step] [--src src] [--ignore 'BUY_plug_*'] [--json out.json]

Use JSON for imported part registries. A Python registry is executed as code and
must be supplied by a trusted local project.

FAIL rules
 ids      every mesh has a part number (part_ids pattern), every part number matches at least one mesh
 bom      every mesh is covered by exactly one parts-list line (pdm printed/bought/fasteners 'mesh' pattern);
          line qty == number of meshes (or qty_per x meshes); fastener lines without a mesh pattern fail
 doc      every mesh appears as NEW in at least one assembly step (manifest from assembly_pdf.py); manifest baseline ==
          pdm baseline; manifest sha256 == the PDF on disk; pdm.assembly_doc names that baseline
 fresh    parts list, manifest and PDF are newer than every mesh and every source file
 step     every printed part (kind P) that is not frozen has a STEP file <id>_Rev<rev>*.step
"""
import argparse, json, glob, os, fnmatch, hashlib, sys
def load_ids(p):
    if p.endswith('.json'): return json.load(open(p))
    ns = {}; exec(open(p).read(), ns); return ns.get('PARTS') or ns.get('IDS')
def pats(s): return [x.strip() for x in (s or '').split(',') if x.strip()]
def match(n, ps): return any(fnmatch.fnmatch(n, p) for p in ps)
def main():
    a = argparse.ArgumentParser()
    for k in ('--meshes', '--ids', '--pdm', '--manifest'): a.add_argument(k, required=True)
    a.add_argument('--doc'); a.add_argument('--step-dir'); a.add_argument('--src'); a.add_argument('--json')
    a.add_argument('--ignore', default=''); A = a.parse_args()
    ign = pats(A.ignore)
    files = glob.glob(os.path.join(A.meshes, '*.stl'))
    names = sorted(os.path.basename(f)[:-4] for f in files if not match(os.path.basename(f)[:-4], ign))
    ids = load_ids(A.ids); P = json.load(open(A.pdm)); fails, warns = [], []
    first = lambda n: next((e for e in ids if fnmatch.fnmatch(n, e['pattern'])), None)
    # 'ref' entries (connector envelopes etc.) are clearance bodies, not parts; 'included_in' parts come with another part
    names = [n for n in names if not (first(n) or {}).get('ref')]
    incl = {n for n in names if (first(n) or {}).get('included_in')}
    # ids
    noid = [n for n in names if not any(fnmatch.fnmatch(n, e['pattern']) for e in ids)]
    if noid: fails.append(f"ids: {len(noid)} meshes without part number: {noid[:12]}")
    kit_ids = {x['id'] for k in ('printed', 'hardware') for x in (P.get('kit') or {}).get(k, [])}
    dead = [e['id'] for e in ids if not e.get('ref') and e['id'] not in kit_ids and not any(fnmatch.fnmatch(n, e['pattern']) for n in names)]
    if dead: warns.append(f"ids: part numbers with no mesh in this baseline: {dead}")
    # bom
    cover = {n: [] for n in names}
    for sec in ('printed', 'bought', 'fasteners'):
        for r in P.get(sec, []):
            ps = pats(r.get('mesh'))
            if not ps: fails.append(f"bom: {sec} line without mesh pattern (cannot be counted from the model): {r['name'][:70]}"); continue
            m = [n for n in names if match(n, ps)]
            for n in m: cover[n].append(r['name'][:40])
            q = r.get('qty'); want = len(m) * r.get('qty_per', 1)
            if q != want: fails.append(f"bom: '{r['name'][:50]}' qty {q} but model has {want}")
    miss = [n for n, c in cover.items() if not c and n not in incl]; dup = [n for n, c in cover.items() if len(c) > 1]
    if miss: fails.append(f"bom: {len(miss)} meshes on no parts-list line: {miss[:15]}{' ...' if len(miss) > 15 else ''}")
    if dup: fails.append(f"bom: {len(dup)} meshes on several lines: {dup[:8]}")
    # doc
    if not os.path.exists(A.manifest): fails.append(f"doc: no manifest {A.manifest} - rebuild the assembly instructions with assembly_pdf.py")
    else:
        M = json.load(open(A.manifest)); shown = {n for s in M['steps'] for n in s['new']}
        nodoc = [n for n in names if n not in shown]
        if nodoc: fails.append(f"doc: {len(nodoc)} meshes never shown in an assembly step: {nodoc[:15]}{' ...' if len(nodoc) > 15 else ''}")
        if M.get('baseline') != P.get('baseline'): fails.append(f"doc: instructions are baseline {M.get('baseline')}, model is {P.get('baseline')}")
        if A.doc and os.path.exists(A.doc) and M.get('sha256') != hashlib.sha256(open(A.doc, 'rb').read()).hexdigest():
            fails.append("doc: PDF on disk differs from the manifest (rebuilt without manifest or edited)")
        ad = P.get('assembly_doc') or {}
        if ad.get('baseline') != P.get('baseline'): fails.append(f"doc: pdm.assembly_doc points to {ad.get('baseline')}")
    # fresh
    srcs = files + (glob.glob(os.path.join(A.src, '**/*.py'), recursive=True) if A.src else [])
    newest = max(os.path.getmtime(f) for f in srcs)
    for f in [A.pdm, A.manifest] + ([A.doc] if A.doc else []):
        if os.path.exists(f) and os.path.getmtime(f) < newest - 1: fails.append(f"fresh: {os.path.basename(f)} is older than the newest model/source file - regenerate it")
    # kit: print-only parts (no place in the assembly): STEP present and on a print plate
    kit = P.get('kit') or {}
    if kit and A.step_dir:
        steps_k = [os.path.basename(s) for s in glob.glob(os.path.join(A.step_dir, '*.step'))]
        man_parts = set()
        mp = os.path.join(os.path.dirname(A.pdm) or '.', 'print', 'manifest.json')
        if os.path.exists(mp): man_parts = {q['name'].split('_')[0].rsplit('-Rev', 1)[0] for pl in json.load(open(mp))['plates'] for q in pl['parts']}
        for e in kit.get('printed', []):
            if not any(s.startswith(f"{e['id']}_Rev{e['rev']}") for s in steps_k): fails.append(f"kit: no STEP for {e['id']} Rev {e['rev']}")
            if man_parts and e['id'] not in man_parts: warns.append(f"kit: {e['id']} on no print plate")
    # step
    if A.step_dir:
        frozen = {x.get('part') for x in P.get('as_built', []) if x.get('frozen')}
        steps = [os.path.basename(s) for s in glob.glob(os.path.join(A.step_dir, '*.step'))]
        for e in ids:
            if e.get('kind') != 'P' or 'eingefroren' in e.get('alias', '') or 'frozen' in e.get('alias', ''): continue
            if any(fnmatch.fnmatch(f, e['pattern']) for f in frozen): continue
            if not any(s.startswith(f"{e['id']}_Rev{e['rev']}") for s in steps):
                fails.append(f"step: no STEP export for {e['id']} Rev {e['rev']} ({e['name']})")
    for f in fails: print('FAIL', f)
    for w in warns: print('WARN', w)
    print(f"sync_check: {len(names)} meshes, {len(fails)} FAIL, {len(warns)} WARN -> {'PASS' if not fails else 'FAIL'}")
    if A.json: json.dump(dict(fails=fails, warns=warns, meshes=len(names)), open(A.json, 'w'), indent=1, ensure_ascii=False)
    sys.exit(1 if fails else 0)
if __name__ == '__main__': main()
