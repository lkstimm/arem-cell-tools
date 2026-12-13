#!/usr/bin/env python3
"""Bambu Studio export: one .3mf per plate, parts already in print orientation, named objects, per-object settings.

Usage: bambu_3mf.py plates.json OUT_DIR --pdm pdm.json [--draft]

Release gate (hardware is unforgiving): without --draft the export only runs when pdm.json says
gates.G2 == "pass" (or "pass with waivers") and every part on the plates is listed in pdm.json["released"].
The PDM and the fastener review are checked for drafts too. With --draft every file name starts with DRAFT_NOT_RELEASED_ so nobody prints it by accident.

plates.json (per part optional "settings": {...} overrides the plate defaults for that object only):
{"printer": "a1mini",                 # a1mini 180 | p1s 256 | x1 256 | big 400
 "settings": {"wall_loops": 4, "sparse_infill_density": "25%", "sparse_infill_pattern": "gyroid", "enable_support": 0},
 "plates": [{"name": "P2 cam pods", "parts": [{"stl": "full/cam_pod.stl", "name": "cam_pod", "qty": 5, "rx": 0, "ry": 0, "rz": 0}]}]}
STLs are the model-frame full-precision exports; rx/ry/rz (deg) turn them into the print orientation that fdm_check passed.
Material/profile (PETG, 0.2 mm) are chosen in Bambu Studio; the per-object settings travel in Metadata/model_settings.config.
"""
import json, os, sys, argparse
import trimesh, numpy as np, zipfile
from trimesh.transformations import rotation_matrix as R
if __package__:
    from . import structure_gate, fastener_gate
    from .pdm_baseline import gate_statuses, print_gate_passed
else:
    import structure_gate, fastener_gate
    from pdm_baseline import gate_statuses, print_gate_passed
def load(path, rx=0, ry=0, rz=0):
    m=trimesh.load(path, force='mesh')
    for a,ax in ((rx,[1,0,0]),(ry,[0,1,0]),(rz,[0,0,1])):
        if a: m.apply_transform(R(np.radians(a),ax))
    m.apply_translation(-m.bounds[0]); return m
BEDS={'a1mini':180,'p1s':256,'x1':256,'a1':256,'big':400}; BED=180; GAP=6
def pack(items):
    """Bottom-left fill, largest footprint first, 0/90 deg per part; every placement checked against the bed and every
    placed part (GAP apart). Replaces the shelf packer whose rotate fallback could stack parts on top of each other."""
    def rot(m):
        m=m.copy(); m.apply_transform(R(np.pi/2,[0,0,1])); m.apply_translation(-m.bounds[0]); return m
    if len(items)==1:                       # a single big part: centre it, only the bed itself limits it
        name,m=items[0]; m=m.copy()
        if m.extents[0]>BED and m.extents[1]<=BED: m=rot(m)
        if np.any(m.extents[:2]>BED): sys.exit(f'{name} does not fit')
        m.apply_translation([(BED-m.extents[0])/2-m.bounds[0][0],(BED-m.extents[1])/2-m.bounds[0][1],0]); return [(name,m)]
    its=sorted(items,key=lambda t:-t[1].extents[0]*t[1].extents[1]); placed=[]; out=[]
    for name,m in its:
        best=None
        for mm in (m,rot(m)):
            w,d=mm.extents[:2]
            cands={(GAP,GAP)}|{(x1+GAP,y0) for x0,y0,x1,y1 in placed}|{(x0,y1+GAP) for x0,y0,x1,y1 in placed}|{(GAP,y1+GAP) for x0,y0,x1,y1 in placed}
            for x,y in cands:
                if x+w>BED-GAP+1e-6 or y+d>BED-GAP+1e-6: continue
                if any(x<px1+GAP-1e-6 and px0<x+w+GAP-1e-6 and y<py1+GAP-1e-6 and py0<y+d+GAP-1e-6 for px0,py0,px1,py1 in placed): continue
                if best is None or (y,x)<(best[1],best[0]): best=(x,y,mm)
        if best is None: sys.exit(f'{name} does not fit')
        x,y,mm=best; w,d=mm.extents[:2]; placed.append((x,y,x+w,y+d)); mm=mm.copy(); mm.apply_translation([x,y,0]); out.append((name,mm))
    lo=np.min([m.bounds[0] for _,m in out],0); hi=np.max([m.bounds[1] for _,m in out],0)
    off=[(BED-(hi-lo)[0])/2-lo[0],(BED-(hi-lo)[1])/2-lo[1],0]
    for _,m in out: m.apply_translation(off)
    return out

SET={}; PER={}   # PER: object name -> per-object settings that override SET (e.g. support only under a print-in-place part)
def write3mf(path, objs, note, proof=None, hardware_proof=None, draft=False):
    verts=[];res=[];items=[];cfg=[]
    for i,(name,m) in enumerate(objs,1):
        c=m.bounds.mean(0); c[2]=0; m=m.copy(); m.apply_translation(-c)
        v='\n'.join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{z:.4f}"/>' for a,b,z in m.vertices)
        t='\n'.join(f'<triangle v1="{a}" v2="{b}" v3="{z}"/>' for a,b,z in m.faces)
        res.append(f'<object id="{i}" name="{name}" type="model"><mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh></object>')
        items.append(f'<item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 {c[0]:.4f} {c[1]:.4f} {c[2]:.4f}" printable="1"/>')
        cfg.append(f'''<object id="{i}"><metadata key="name" value="{name}"/><metadata key="extruder" value="1"/>
{''.join(f'<metadata key="{k}" value="{v}"/>' for k,v in {**SET, **PER.get(name, {})}.items())}
<part id="{i}" subtype="normal_part"><metadata key="name" value="{name}"/></part></object>''')
    model=f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
<metadata name="Title">{note}</metadata><metadata name="Application">Onebox v9.2 export</metadata>
<resources>{''.join(res)}</resources><build>{''.join(items)}</build></model>'''
    plate='<plate><metadata key="plater_id" value="1"/><metadata key="plater_name" value="'+note+'"/>'+''.join(f'<model_instance><metadata key="object_id" value="{i}"/><metadata key="instance_id" value="0"/></model_instance>' for i in range(1,len(objs)+1))+'</plate>'
    msc='<?xml version="1.0" encoding="UTF-8"?>\n<config>'+''.join(cfg)+plate+'</config>'
    ct='<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="config" ContentType="text/xml"/></Types>'
    rels='<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',ct); z.writestr('_rels/.rels',rels)
        z.writestr('3D/3dmodel.model',model); z.writestr('Metadata/model_settings.config',msc)

        if proof:
            z.writestr('Metadata/structural_review.sha256',proof)
        if hardware_proof:
            z.writestr(fastener_gate.PROOF,fastener_gate.seal(z,hardware_proof,draft))


def main():
    global BED, SET
    ap=argparse.ArgumentParser(); ap.add_argument('plates'); ap.add_argument('out'); ap.add_argument('--pdm'); ap.add_argument('--draft',action='store_true')
    ap.add_argument('--meshes', help='installed structural review STL directory')
    a=ap.parse_args(); P=json.load(open(a.plates)); BED=BEDS[P.get('printer','a1mini')]
    SET=P.get('settings',{"wall_loops":4,"sparse_infill_density":"25%","sparse_infill_pattern":"gyroid","enable_support":0})
    names=[q['name'] for pl in P['plates'] for q in pl['parts']]
    proofs=[None]*len(P['plates'])
    pre=''
    if not a.pdm:
        a.pdm=os.path.join(os.path.dirname(os.path.abspath(a.plates)), 'pdm.json')
    try:
        pdm=fastener_gate.load_json(a.pdm)
        root=structure_gate.mesh_directory(pdm,a.pdm,a.meshes)
        hardware=fastener_gate.enforce(pdm,root,release=not a.draft,plate=True,pdm_file=a.pdm)
        hardware_proofs=[fastener_gate.plate_proof(pdm,hardware,P,pl) for pl in P['plates']]
    except (ValueError,OSError,KeyError,TypeError) as exc:
        sys.exit(f'FAIL fastener gate (check --pdm and --meshes): {exc}')
    if not a.draft:
        g=gate_statuses(pdm).get('G2', 'open')
        try:
            root=structure_gate.mesh_directory(pdm,a.pdm,a.meshes)
            check=structure_gate.enforce(pdm,root,release=True)
            proofs=[structure_gate.plate_proof(pdm,check,P,pl) for pl in P['plates']]
        except (ValueError,OSError) as exc:
            sys.exit(f'FAIL release gate: {exc}')
        rel=set(pdm.get('released',[]))
        if not print_gate_passed(g): sys.exit(f'FAIL release gate: G2 is "{g}". Run /eng-review first, or export with --draft.')
        miss=[n for n in names if n not in rel]
        if miss: sys.exit(f'FAIL release gate: not released in pdm.json: {miss}')
    else: pre='DRAFT_NOT_RELEASED_'
    os.makedirs(a.out,exist_ok=True)
    for pl,proof,hardware_proof in zip(P['plates'],proofs,hardware_proofs):
        its=[]
        for q in pl['parts']:
            m=load(q['stl'],q.get('rx',0),q.get('ry',0),q.get('rz',0))
            for k in range(q.get('qty',1)):
                nm=q['name']+(f'_{k+1}' if q.get('qty',1)>1 else ''); its.append((nm,m))
                if q.get('settings'): PER[nm]=q['settings']
        objs=pack(its); fn=os.path.join(a.out,pre+pl['name'].replace(' ','_')+f"_{P.get('printer','a1mini')}.3mf")
        write3mf(fn,objs,pl['name'],proof,hardware_proof,draft=a.draft)
        print('ok',fn,len(objs),'objects, all watertight' if all(m.is_watertight for _,m in objs) else 'NOT WATERTIGHT')
if __name__=='__main__': main()
