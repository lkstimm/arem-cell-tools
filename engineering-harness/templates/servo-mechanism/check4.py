import math, time
import mg, mg3, glb as G, trimesh, numpy as np, manifold3d as mf
servo=mg3.tm(mg.servo())
bezel=mg3.tm(mg.bezel())
out=mg.WORK_DIR / 'out4'
out.mkdir(parents=True, exist_ok=True)
t0=time.time()
body,_=mg3.body_mesh(); body.export(out / 'body.stl')
jaw=mg3.jaw_mesh(); jaw.export(out / 'jaw1.stl')
jm=jaw.copy(); jm.apply_transform(trimesh.transformations.reflection_matrix([0,mg.YC,0],[0,1,0])); jm.invert() if jm.volume<0 else None; jm.export(out / 'jaw2.stl')
cap=mg3.tm(mg.cap()); cap.export(out / 'cap.stl')
servo.export(out / 'servo.stl'); bezel.export(out / 'bezel.stl')
print('built', round(time.time()-t0), 's; body watertight', body.is_watertight, 'volume cm3', round(body.volume/1000,1))
M=lambda t: mf.Manifold(mf.Mesh(t.vertices.astype(np.float32),t.faces.astype(np.uint32)))
cyl=lambda p,q,r: trimesh.creation.cylinder(radius=r, segment=[p,q], sections=32)
# hardware
hw={}
for k in range(6):
    a=math.radians(30+60*k); y=mg.YC+24.5*math.cos(a); z=24.5*math.sin(a)
    hw[f'M4_{k}']=trimesh.util.concatenate([cyl([-43,y,z],[-39,y,z],3.5), cyl([-59,y,z],[-43,y,z],2.0)])
    hw[f'M4path_{k}']=cyl([-43,y,z],[-23,y,z],3.6)          # screw + head before insertion (M4x16)
for i,y in enumerate(mg.CAP_SCREWS_Y):
    hw[f'M3cap_{i}']=trimesh.util.concatenate([cyl([-27,y,19.3],[-27,y,22.3],2.75), cyl([-27,y,11.3],[-27,y,19.3],1.5)])
fixed={'body':body,'cap':cap,'servo':servo,'bezel':bezel}
FM={k:M(v) for k,v in fixed.items()}
issues=[]
# hardware vs fixed (paths and screws must be free of everything except their own seat)
for k in range(6):
    a=math.radians(30+60*k); y=mg.YC+24.5*math.cos(a); z=24.5*math.sin(a)
    hw[f'KEY_{k}']=cyl([-39,y,z],[40,y,z],1.6)
for n,h in hw.items():
    for f,Mf in FM.items():
        if n.startswith('M3cap') and f=='cap': continue
        if (n.startswith('KEY') or 'path' in n) and f in ('servo','cap'): continue   # body goes onto the arm first, servo + cap afterwards
        v=(M(h)^Mf).volume()
        if v>0.3: issues.append(('hardware',n,f,round(v,1)))
for ang in [0,-10,-20,-30,-40,-42]:
    parts={k:G.tm(v) for k,v in mg.assembly(ang).items() if not k.startswith('jaw')}
    dx,dy=mg.L*(math.cos(math.radians(ang))-1), mg.L*math.sin(math.radians(ang))
    a=jaw.copy(); a.apply_translation([dx,dy,0]); b=jm.copy(); b.apply_translation([dx,-dy,0]); parts['jaw1']=a; parts['jaw2']=b
    parts.update(G.pins(ang))
    allm={**fixed,**parts,**{k:v for k,v in hw.items() if not ('path' in k or 'KEY' in k)}}
    names=list(allm); MM={k:M(allm[k]) for k in names}
    for i,p in enumerate(names):
        for q in names[i+1:]:
            if {p,q}<=set(fixed): continue
            if p.startswith('pin') or q.startswith('pin'):
                pin=p if p.startswith('pin') else q; other=q if pin==p else p
                # pins pass through their own bores: count only real overlap (> bore clearance artefacts)
            v=(MM[p]^MM[q]).volume()
            if v>0.5: issues.append((ang,p,q,round(v,1)))
print('ISSUES'); [print(' ',i) for i in issues]
# gear centre-distance tolerance: shift servo-side gear by +-0.15 (pocket) and check mesh at 5 angles
g1=mg.crank1_top(); g2=mg.crank2_top()
for dy in (-0.15,0.0,0.15):
    worst=0
    for ang in [0,-10,-20,-30,-40]:
        A=G.tm(mg.rotz(g1,ang,mg.A1)); A.apply_translation([0,dy,0])
        B=G.tm(mg.mirror_y(mg.rotz(mg.mirror_y(g2),ang,mg.A1)))
        worst=max(worst,(M(A)^M(B)).volume())
    print(f'gear overlap with servo offset {dy:+.2f} mm: max {worst:.2f} mm3')
