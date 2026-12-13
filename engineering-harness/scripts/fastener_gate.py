#!/usr/bin/env python3
"""Replay geometry before a design freeze, final QA, plate generation and export.

Use 'build pdm.json plan.json --meshes DIR --out review.json' and embed the
complete report as pdm.fastener_review. See references/fastener-review.md.
"""
import argparse
import fnmatch
import hashlib
import json
import math
from pathlib import Path
import re
import zipfile
import io

if __package__:
    from .structure_gate import gate_statuses
else:
    from structure_gate import gate_statuses

SCHEMA = "fastener-review/1"
BANDS = ("head", "shaft", "tool", "handle", "hand")
HARDWARE = re.compile(
    r"(^|[^a-z0-9])(?:hws|hwp|hwi|hwn|hww|hw|m\d+(?:[.,]\d+)?(?:x\d+)?|"
    r"screws?|bolts?|pins?|studs?|sleeves?|dowels?|nuts?|washers?|inserts?|standoffs?|"
    r"schraube[n]?|bolzen|mutter[n]?|achse[n]?|stift[e]?)(?:$|[^a-z0-9])", re.I)
PRIMARY = re.compile(r"(^|[^a-z0-9])(hws|hwp|screws?|bolts?|pins?|studs?|sleeves?|dowels?|schrauben?|bolzen|achsen?|stifte?)(?:$|[^a-z0-9])", re.I)


def need(ok, text):
    if not ok:
        raise ValueError("fastener review: " + text)


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, 'sha256').hexdigest() if hasattr(hashlib, 'file_digest') else hashlib.sha256(f.read()).hexdigest()


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, allow_nan=False, separators=(',', ':')).encode()).hexdigest()


def load_json(path):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            need(k not in result, f"duplicate JSON key {k}")
            result[k] = v
        return result
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def text(value):
    return isinstance(value, str) and value.strip().casefold() not in ("", "todo", "unknown", "tbd", "?", "n/a")


def finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def mesh_names(root):
    if root is None:
        return set()
    root=Path(root)
    if not root.is_dir():
        return set()
    stls=[f for f in root.iterdir() if f.suffix.lower()=='.stl']
    need(all(f.suffix=='.stl' and f.is_file() for f in stls), "use lowercase .stl for installed meshes")
    return {f.stem for f in stls}


def _bom(pdm):
    return {k:pdm.get(k, []) for k in ("printed", "bought", "fasteners", "cables")}


def required(pdm, names=()):
    if "fastener_review" in pdm or pdm.get("fasteners") or pdm.get("fastener_required"):
        return True
    if any(HARDWARE.search(n) for n in names):
        return True
    for row in pdm.get('bought', []):
        if isinstance(row, dict) and (row.get("fastener") or any(
                HARDWARE.search(str(row.get(k, ""))) for k in ("mesh","name","title","kind"))):
            return True
    return False


def inventory(pdm, names):
    """Expand grouped BOM lines and include conventional and OEM hardware."""
    result = {n for n in names if HARDWARE.search(n)}
    assigned = set()
    for group in ('fasteners','bought'):
        need(isinstance(pdm.get(group, []), list), f"invalid {group} register")
        for row in pdm.get(group, []):
            need(isinstance(row, dict), f"invalid {group} row")
            if group == 'bought' and not (row.get("fastener") or any(
                    HARDWARE.search(str(row.get(k, ""))) for k in ("mesh","name","title","kind"))):
                continue
            patterns = row.get("mesh")
            need(text(patterns), f"hardware without CAD ID: {row.get('id',row.get('name'))}")
            matched = set()
            for pat in patterns.split(','):
                found = {n for n in names if fnmatch.fnmatchcase(n, pat.strip())}
                need(found, "no installed mesh for " + pat)
                matched.update(found)
            need(not (assigned & matched), f"duplicate hardware {sorted(assigned & matched)}")
            if 'qty' in row:
                need(type(row['qty']) is int and row['qty'] == len(matched), f"hardware quantity mismatch {patterns}")
            assigned.update(matched)
            result.update(matched)
    need(not (result-assigned), f"omitted hardware in BOM {sorted(result-assigned)}")
    return result


def _validate(plan, names, expected):
    need(isinstance(plan, dict) and text(plan.get("revision")), "missing revision")
    items, aux = plan.get('items'), plan.get('supports', {})
    need(isinstance(items, dict) and items and isinstance(aux,dict), "missing items")
    tracked = set(items) | set(aux)
    need(not (items.keys() & aux.keys()) and expected <= tracked <= names,
         f"omitted hardware {sorted(expected-tracked)}, unknown IDs {sorted(tracked-names)}")
    stages = plan.get('stages')
    need(isinstance(stages, list) and stages, "missing assembly stages")
    seen, order, joined = {}, [], set()
    for stage in stages:
        need(isinstance(stage, dict) and text(stage.get('id')), "stage ID required")
        sid = stage['id']
        need(sid not in seen and text(stage.get('pose')), f"duplicate stage or missing pose {sid}")
        ids = stage.get('present')
        need(isinstance(ids, list) and ids and len(ids)==len(set(ids)) and set(ids)<=names,
             f"{sid}: missing, duplicate or unmodelled stage body")
        members = set(ids)
        parents = stage.get('after', order[-1:])
        need(isinstance(parents, list) and set(parents)<=seen.keys(), f"{sid}: invalid stage predecessors")
        for prev in parents:
            need(seen[prev] <= members, f"{sid}: installed obstacles removed from {prev}")
        if order and not parents:
            need(text(stage.get("bench")), f"{sid}: separate subassembly requires a named fixture or workbench")
        joined.update(parents)
        need(isinstance(stage.get('transforms',{}),dict) and set(stage.get('transforms',{}))<=members,
             f"{sid}: pose transform without installed part")
        seen[sid] = members
        order.append(sid)
    need(joined == set(order[:-1]), "assembly branches must be joined before completion")
    tail = names - seen[order[-1]]
    need(set(plan.get('after_last',{})) == tail and all(text(v) for v in plan.get('after_last',{}).values()),
         f"unaccounted parts after last stage {sorted(tail)}")
    service = plan.get("service", {})
    need(isinstance(service,dict) and ("service" not in plan or set(service.get("present",[]))==names)
         and set(service.get("transforms",{}))<=names, "service must include the complete assembly")
    for n, row in items.items():
        need(isinstance(row,dict) and row.get("kind") in ("pin","screw","sleeve"), f"{n}: invalid kind")
        sid = row.get('stage')
        need(sid in seen and n in seen[sid] and not any(n in seen[p] for p in order[:order.index(sid)]),
             f"{n}: incorrect first insertion stage")
        for k in ('mate','seat'):
            need(row.get(k) in seen[sid]-{n}, f"{n}: {k} absent at installation")
        for k in ("tool_d","tool_length","handle_d","handle_length","hand_d","reserve_mm"):
            need(finite(row.get(k)) and row[k]>0, f"{n}: invalid {k}")
        need(row["tool_d"]<=row["handle_d"]<=row["hand_d"], f"{n}: invalid tool or hand envelope")
        need(row.get("seat_type") in ("flat","cone","running"), f"{n}: invalid seat type")
        for k,kind in [('seat_travel_mm','cone'),('seat_gap_mm','running')]:
            need(finite(row.get(k)) and ((row[k]>=0 if kind=='cone' else row[k]>0) if row['seat_type']==kind else row[k]==0),
                 f"{n}: invalid {k}")
        need(row['seat_type']!='running' or row['kind']!='screw',f"{n}: screw needs bearing contact")
        for k in ("head","axis"):
            v=row.get(k)
            need(isinstance(v,list) and len(v)==3 and all(finite(x) for x in v),f"{n}: invalid {k}")
        need(abs(math.hypot(*row['axis'])-1)<1e-6,f"{n}: axis must be a unit vector")
        need(row.get('service_policy') in ('direct','reverse'), f"{n}: service policy required")
    for n, row in aux.items():
        need(not PRIMARY.search(n) and isinstance(row,dict) and row.get("owner") in items,
             f"{n}: cannot omit screw or pin check")
        owner = items[row['owner']]
        need(row.get('role') in ('nut','insert','washer','spacer','retainer')
             and n in seen[owner['stage']], f"{n}: support absent or invalid")


def _joint(n, item, issues):
    """Engineering limits are explicit per connection, never inferred from CAD alone."""
    q = item.get('joint', {})
    need(isinstance(q,dict), f"{n}: invalid joint evidence")
    if not text(item.get('drive')) or not text(q.get('source')):
        issues.append("drive or joint data unverified")
    for field in ("engagement_mm","tip_gap_mm","bearing_mm2"):
        limit = 'min_'+field
        if field not in q or limit not in q:
            issues.append("missing "+field+" or design limit")
            continue
        need(finite(q[field]) and finite(q[limit]) and q[limit]>=0, f"{n}: invalid {field}")
        if q[field]<q[limit] or (field!='tip_gap_mm' and q[limit]==0):
            issues.append("insufficient "+field)
    for k in ("pairing","fit","rotation_or_insertion","counterhold","seat_strength"):
        if not text(q.get(k)):
            issues.append(k+" not confirmed")
    if item.get('special_head') or 'stock_bearing_mm2' in q:
        old=q.get('stock_bearing_mm2')
        if not finite(old) or old<=0 or not text(q.get('bearing_review')):
            issues.append('special head needs stock bearing area and pressure review')
    if q.get("verified") is not True:
        issues.append("joint validation outstanding")


def _verify_reverse(plan, item):
    """Check that the removal list restores the measured installation stage."""
    ids=item.get("remove_before")
    if not text(item.get("removal_sequence")) or not isinstance(ids,list) or not all(text(k) for k in ids):
        return False
    stages=plan["stages"]
    active=next(set(s["present"]) for s in stages if s["id"]==item["stage"])
    rank={}
    for i,stage in enumerate(stages):
        for k in stage["present"]:
            rank.setdefault(k, i)
    rank.update({k:len(stages) for k in plan.get("after_last",{})})
    return (len(set(ids))==len(ids) and set(ids)==rank.keys()-active
            and all(rank[a]>=rank[b] for a,b in zip(ids,ids[1:])))


def _assess(plan, rows):
    items = plan['items']
    need(isinstance(rows,dict) and set(items)==set(rows), "geometry result coverage mismatch")
    findings = {}
    for n, item in items.items():
        r=rows[n]
        need(isinstance(r,dict) and isinstance(r.get('issues'),list), f"{n}: incomplete result")
        problems = list(r['issues'])
        if item['service_policy']=='reverse' and not _verify_reverse(plan,item):
            problems.append("document the reverse sequence and list later components in reverse order")
        for mode in ('assembly','service'):
            blocks=r.get(mode)
            need(isinstance(blocks,dict) and all(isinstance(blocks.get(b),list) for b in BANDS),
                 f"{n}: incomplete {mode} screen")
            blocked = {name for b in BANDS for name in blocks[b]}
            if not blocked:
                continue
            if mode=='assembly' or item['service_policy']=='direct':
                problems.append(mode+" blocked by "+", ".join(sorted(blocked)))
        service_issues=r['details']['service']['issues']
        if service_issues and item['service_policy']=='direct':
            problems.extend("service "+issue for issue in service_issues)
        seat=r.get('seat')
        need(isinstance(seat,dict) and type(seat.get('samples')) is int
             and type(seat.get('contact')) is bool, f"{n}: missing seat sample results")
        if seat["samples"]<=0 or not finite(seat.get("gap_mm")):
            problems.append("seat not established")
        elif item['seat_type']!='running' and not seat['contact']:
            problems.append("no contact at intended seat")
        elif item['seat_type']=='running' and (seat['contact'] or abs(seat['gap_mm']-item['seat_gap_mm'])>.01):
            problems.append("incorrect running clearance")
        _joint(n,item,problems)
        if problems:
            findings[n]=problems
    for n, aux in plan.get('supports',{}).items():
        if aux.get('verified') is not True or not all(text(aux.get(k)) for k in ('insertion','retention','access','source')):
            findings[n]=['mating hardware installation or retention not verified']
    return findings


def build(pdm, root, plan):
    if __package__:
        from . import fastener_paths
    else:
        import fastener_paths
    root=Path(root)
    names=mesh_names(root)
    need(names, "no installed meshes")
    _validate(plan,names,inventory(pdm,names))
    hashes={n:sha(root/(n+'.stl')) for n in sorted(names)}
    rows=fastener_paths.measure(root,plan)
    issues=_assess(plan,rows)
    need(names==mesh_names(root) and all(sha(root/(n+'.stl'))==s for n,s in hashes.items()),
         "CAD changed while measuring")
    here=Path(__file__).parent
    engine={p.name:sha(p) for p in [Path(__file__),*sorted(here.glob('fastener_paths*.py'))]}
    result=dict(schema=SCHEMA,plan=plan,plan_sha256=digest(plan),meshes=hashes,engine=engine,bom_sha256=digest(_bom(pdm)),
                rows=rows,findings=issues,status="HOLD" if issues else "PASS")
    # Normalize any tuples returned by geometry libraries to JSON data.
    return json.loads(json.dumps(result, allow_nan=False))


def _snapshot(pdm, review, root, pdm_file):
    """Match the actual immutable archive, even when passed a working copy."""
    v=review["plan"]["revision"]
    need(Path(v).name==v and v not in (".",".."), "invalid baseline ID")
    live=Path(pdm_file).resolve().parent if pdm_file else Path(root).resolve().parent
    folder=live if live.name==v and (live/'manifest.json').exists() else live/'baselines'/v
    need(folder.resolve()==folder, "linked frozen archive")
    try:
        frozen=load_json(folder/'pdm.json')
        manifest=load_json(folder/'manifest.json')
        hashes=manifest['files']
        need(hashes.get('pdm.json')==sha(folder/'pdm.json'), "damaged frozen PDM")
        need(frozen.get("baseline")==manifest.get("version")==v
             and frozen.get('baselines')==pdm['baselines']
             and manifest.get('fastener_review')==pdm['baselines'][-1].get("fastener_review")
             and frozen.get('fastener_review')==review and _bom(frozen)==_bom(pdm)
             and frozen.get("structural_review")==pdm.get("structural_review")
             and frozen.get('released',[])==pdm.get('released',[])
             and gate_statuses(frozen)==gate_statuses(pdm), "working copy differs from frozen review or approval")
        for n,h in review['meshes'].items():
            key='render_meshes/'+n+'.stl'
            need(hashes.get(key)==h==sha(folder/key), f"{n}: changed frozen geometry")
    except (OSError, KeyError) as exc:
        raise ValueError(f"fastener review: missing frozen archive data for {v}") from exc


def enforce(pdm, root, *, revision=None, release=False, plate=False, pdm_file=None):
    """Never infer approval from a stored status. Rerun and compare the actual measurement."""
    names=mesh_names(root)
    if not required(pdm,names):
        return None
    review=pdm.get("fastener_review")
    need(isinstance(review,dict) and review.get("schema")==SCHEMA, "missing fastener_review")
    plan=review.get("plan")
    expected=pdm.get('baseline') if revision is None else revision
    need(text(expected) and isinstance(plan,dict) and plan.get("revision")==expected, "revision mismatch")
    need(review.get('plan_sha256')==digest(plan), "stale or edited fastener plan")
    need(names and names==set(review.get("meshes",{})), "installed mesh set changed or unavailable")
    need(all(sha(Path(root)/(n+'.stl'))==review['meshes'][n] for n in names), "stale installed mesh")
    need(digest(_bom(pdm))==review.get('bom_sha256'), "stale BOM")
    checked=build(pdm,root,plan)
    need(digest(checked)==digest(review), "stale or edited evidence, regenerate fastener_review")
    if checked["findings"]:
        gates=gate_statuses(pdm)
        need(not release and not plate and gates.get('G1')=='rework' and gates.get('G2')=='hold'
             and not pdm.get('released'), "unresolved findings: "+", ".join(sorted(checked['findings'])))
    history=pdm.get("baselines", [])
    if release:
        record=dict(sha256=digest(checked),status="PASS",count=len(checked["rows"]))
        need(history and history[-1].get("version")==expected and history[-1].get("fastener_review")==record,
             "release needs matching frozen fastener review")
        gates=gate_statuses(pdm)
        need(gates.get("G1")=="pass" and gates.get("G2")=="pass", "G1/G2 approval required")
    if release or (revision is None and history and history[-1].get("version")==expected):
        _snapshot(pdm,checked,root,pdm_file)
    return checked


def plate_proof(pdm, review, job, plate):
    if review is None:
        return None
    files={}
    masters=pdm.get('structural_review',{}).get('fdm',{}).get('masters',{})
    for item in plate['parts']:
        n=item.get('mesh',item['name'])
        name=item['name']
        def matches(row):
            return any(fnmatch.fnmatchcase(n,p.strip()) for p in row.get('mesh','').split(',') if p.strip())
        identities=[row for row in pdm.get('printed',[]) if matches(row) and name in (n,row.get('name'),row.get('id'))]
        need(n not in review["plan"]["items"] and n not in review["plan"].get("supports",{})
             and not any(matches(row) for row in pdm.get('bought',[])), f"{n}: non-printable hardware or bought component")
        need(len(identities)==1 or (n==name and n in masters and n not in review["meshes"]),
             f"{n}: plate name and mesh must match one printed BOM row or reviewed print master")
        value=sha(item['stl'])
        need(review['meshes'].get(n)==value or masters.get(n,{}).get('sha256')==value,
             f"{n}: print source changed or not reviewed")
        files[n]=value
    need(files,"empty plate")
    return digest([pdm.get('baseline'),digest(review),plate,job.get('printer'),job.get('settings'),files])


PROOF='Metadata/fastener_review.sha256'


def seal(z, proof, draft):
    names=z.namelist()
    need(len(names)==len(set(names)), "duplicate 3MF member")
    return digest([proof,bool(draft),{n:hashlib.sha256(z.read(n)).hexdigest() for n in names if n!=PROOF}])


def verify_package(raw, proof, draft=False):
    if proof is None and not zipfile.is_zipfile(io.BytesIO(raw)):
        return
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if proof is None:
                need(PROOF not in z.namelist(), "3MF has fastener evidence missing from PDM")
                return
            need(z.namelist().count(PROOF)==1 and z.read(PROOF)==seal(z,proof,draft).encode("ascii"),
                 "stale 3MF proof")
    except (KeyError,zipfile.BadZipFile) as exc:
        raise ValueError("missing fastener proof") from exc


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("build","check"))
    parser.add_argument("pdm",type=Path)
    parser.add_argument("plan",nargs="?",type=Path)
    parser.add_argument("--meshes",type=Path,required=True)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--release",action="store_true")
    args=parser.parse_args()
    try:
        pdm=load_json(args.pdm)
        if args.action=="build":
            need(args.plan and args.out and not args.release, "build requires plan and --out, no --release")
            need(args.out.resolve() not in (args.plan.resolve(),args.pdm.resolve()), "use a separate review file")
            review=build(pdm,args.meshes,load_json(args.plan))
            args.out.write_text(json.dumps(review,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
        else:
            review=enforce(pdm,args.meshes,release=args.release,pdm_file=args.pdm)
    except (ValueError,TypeError,KeyError,OSError) as exc:
        parser.exit(1,f"FAIL {exc}\n")
    if review is None:
        print("N/A · no registered fasteners or matching geometry")
        return
    print(review["status"],len(review["rows"]),"measured,",len(review["findings"]),"with findings")
    for key, reasons in review["findings"].items():
        print(key, " / ".join(reasons))
    if review["findings"]:
        raise SystemExit(2)


if __name__=="__main__":
    main()
