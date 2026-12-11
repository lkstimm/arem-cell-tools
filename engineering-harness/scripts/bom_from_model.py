#!/usr/bin/env python3
"""Generate the parts list (pdm printed / bought / fasteners) FROM THE MODEL. Never hand-write or hand-edit it.

bom_from_model.py --meshes MESH_DIR --ids part_ids.json --pdm pdm.json [--fasteners fasteners.json] [--ignore 'BUY_plug_*'] --out pdm.json

- every mesh -> its part number (first matching pattern in part_ids, same rule as part_ids.lookup)
- one line per part number (+ size for generic hardware): qty = number of meshes, 'mesh' = the exact mesh names
- generic hardware entries (name without a size, or marked 'Länge s. Stückliste') are split by the size measured
  from the geometry (fastener_check.py JSON: d, L): HWS -> ISO 4762 M{d}x{L}, HWP d<4.5 -> ISO 8734 {d}x{L},
  HWP d>=4.5 -> standoff M3 x L; lengths snapped to the standard series; a fixed designation whose measured length
  is off by > 1.5 mm is reported
- metadata on old lines (source_url, dims, dims_status, stock, role, material, orientation, bed, support_mm2) is
  carried over by mesh overlap; anything new without a source gets source_url '' and is listed as TODO
"""
import argparse, json, glob, os, fnmatch, re
from collections import defaultdict, OrderedDict
LEN = [3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 22, 25, 30, 35, 40, 45, 50, 55, 60]
CARRY = ('source_url', 'dims', 'dims_status', 'stock', 'role', 'material', 'orientation', 'bed', 'support_mm2', 'size', 'where')
def snap(L): return min(LEN, key=lambda x: abs(x - L))
def head_k(name, d):  # fastener_check L is the TOTAL length incl. head; nominal length excludes the head (not for countersunk)
    if '7380' in name: return 0.55 * d
    if '7049' in name or 'ST2' in name: return 1.6
    if '4762' in name: return d
    return None
def main():
    a = argparse.ArgumentParser()
    for k in ('--meshes', '--ids', '--pdm', '--out'): a.add_argument(k, required=True)
    a.add_argument('--fasteners'); a.add_argument('--sources', help='sources.json: {"<part id> <designation>" or "<part id>": {source_url, stock, ...}}'); a.add_argument('--ignore', default=''); A = a.parse_args()
    ign = [x.strip() for x in A.ignore.split(',') if x.strip()]
    names = sorted(os.path.basename(f)[:-4] for f in glob.glob(os.path.join(A.meshes, '*.stl')))
    names = [n for n in names if not any(fnmatch.fnmatch(n, p) for p in ign)]
    ids = json.load(open(A.ids)); P = json.load(open(A.pdm))
    meas = {f['name']: f for f in json.load(open(A.fasteners))} if A.fasteners else {}
    old = {}
    for sec in ('printed', 'bought', 'fasteners'):
        for r in P.get(sec, []):
            for p in (r.get('mesh') or '').split(','):
                for n in names:
                    if p.strip() and fnmatch.fnmatch(n, p.strip()): old.setdefault(n, r)
    SRC = json.load(open(A.sources)) if A.sources else {}
    groups = OrderedDict(); notes = []
    for n in names:
        e = next((e for e in ids if fnmatch.fnmatch(n, e['pattern'])), None)
        if e is None: notes.append(f"no part number: {n}"); continue
        if e.get('ref'): continue  # clearance envelope, not a part
        key, name = e['id'] + '|' + e['name'], e['name']
        if e['kind'] == 'N':
            m = meas.get(n); generic = 'Stückliste' in name
            if m and generic and n.startswith(('HWS', 'HWP')):
                d = round(m['d'])
                if n.startswith('HWS') and 6.0 <= m['d'] <= 6.5:
                    name = f"Zylinderschraube 1/4\"-20 UNC × ≈{m['L'] - 6.35:.0f} (Kamerastandard, Länge am Teil prüfen)"
                elif n.startswith('HWS'): name = f"ISO 4762 M{d}×{snap(m['L'] - d)}"
                elif m['d'] >= 4.5: name = f"Abstandsbolzen M3 × {snap(m['L'])} (SW {m['d']:.1f})"
                else: name = f"ISO 8734 Zylinderstift {d}×{snap(m['L'])} m6"
                key = f"{e['id']}/{name}"
            elif m and not generic:
                mL = re.search(r'[×x]\s*(\d+(?:[.,]\d+)?)', name)
                k = head_k(name, m['d']) if n.startswith('HWS') else 0
                if mL and k is not None and abs(float(mL.group(1).replace(',', '.')) - (m['L'] - k)) > 1.0:
                    notes.append(f"length check: {n} is {name}, geometry says nominal L {m['L'] - k:.1f}")
        if e.get('included_in'):  # e.g. a hub's captive cable: shown in the model, bought with the hub
            groups.setdefault('_incl', dict(meshes=[]))['meshes'].append(n); continue
        g = groups.setdefault(key, dict(id=e['id'], rev=e.get('rev', '–'), alias=e.get('alias', ''), kind=e['kind'], name=name, meshes=[]))
        g['meshes'].append(n)
    out = dict(printed=[], bought=[], fasteners=[]); todo = []
    for k, g in groups.items():
        if k == '_incl': continue
        line = dict(id=g['id'], rev=g['rev'], name=f"{g['id']} {g['name']}", qty=len(g['meshes']), mesh=','.join(g['meshes']))
        if g['alias']: line['alias'] = g['alias']
        r = next((old[n] for n in g['meshes'] if n in old), None)
        if r is None:  # fall back to the designation (e.g. 'ISO 4762 M3×10') in an older hand-written line
            core = re.sub(r'\s*\((v8|Kamerastandard)[^)]*\)', '', g['name']).strip()
            r = next((o for sec in ('bought', 'fasteners') for o in P.get(sec, []) if core and core in o.get('name', '') and o.get('source_url')), None)
        for c in CARRY:
            if r and c in r: line[c] = r[c]
        S = SRC.get(line['name']) or SRC.get(g['id']) or {}
        for c, v in S.items(): line[c] = v
        sec = {'P': 'printed', 'N': 'fasteners'}.get(g['kind'], 'bought')
        if sec != 'printed' and not line.get('source_url'): todo.append(line['name'])
        out[sec].append(line)
    P.update(out); P['bom_generated'] = dict(by='bom_from_model.py', meshes=len(names), notes=notes, todo_source=todo)
    json.dump(P, open(A.out, 'w'), indent=1, ensure_ascii=False)
    print(f"parts list from model: {len(out['printed'])} printed, {len(out['bought'])} bought, {len(out['fasteners'])} hardware lines, {len(names)} meshes")
    for x in notes: print('NOTE', x)
    if todo: print('TODO source link:', todo)
if __name__ == '__main__': main()
