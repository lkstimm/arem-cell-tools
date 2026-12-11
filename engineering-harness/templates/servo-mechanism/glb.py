import argparse, base64, json, math, shutil
import mg, trimesh, numpy as np
def tm(s):
    v,f=s.tessellate(0.05,0.3); return trimesh.Trimesh(np.array([[p.X,p.Y,p.Z] for p in v]),np.array(f))
COL={'body':(45,45,48),'cap':(60,60,64),'bezel':(155,226,45),'jaw':(155,226,45),'crank':(205,205,210),'idler':(165,165,170),'pin':(240,100,30),'BUY':(47,63,143)}
def colfor(n):
    for k,c in COL.items():
        if n.startswith(k): return c
    return (150,150,150)
Y=np.array([[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1]],float)  # z-up mm -> y-up
def pins(t1):
    dx,dy=mg.L*(math.cos(math.radians(t1))-1), mg.L*math.sin(math.radians(t1))
    pts={'pin_C1':(mg.C1[0]+dx,mg.C1[1]+dy),'pin_D1':(mg.D1[0]+dx,mg.D1[1]+dy),'pin_B1':mg.B1,'pin_A2':mg.A2,'pin_B2':mg.B2,
         'pin_C2':(mg.C1[0]+dx,2*mg.YC-mg.C1[1]-dy),'pin_D2':(mg.D1[0]+dx,2*mg.YC-mg.D1[1]-dy)}
    out={}
    for n,(x,y) in pts.items():
        top=mg.TOP[1]   # A2 cap now sits in a pocket in the gear hub
        p=trimesh.creation.cylinder(radius=3.0,segments=32,segment=[[x,y,mg.BOT[0]-1.6],[x,y,top+3.0]])
        h=trimesh.creation.cylinder(radius=4.5,segments=32,segment=[[x,y,mg.BOT[0]-1.6],[x,y,mg.BOT[0]]])
        c=trimesh.creation.cylinder(radius=4.5,segments=32,segment=[[x,y,top],[x,y,top+3.0]])
        out[n]=trimesh.util.concatenate([p,h,c])
    return out
def build(t1,path,legacy_v01=False):
    sc=trimesh.Scene()
    if legacy_v01:
        meshes={key:tm(getattr(mg,key)()) for key in ('body','cap','bezel')}
        meshes['BUY_servo_sts3215']=tm(mg.servo())
    else:
        directory=mg.WORK_DIR / 'out4'
        meshes={key:trimesh.load(directory / f'{key}.stl') for key in ('body','cap','bezel')}
        meshes['BUY_servo_sts3215']=trimesh.load(directory / 'servo.stl')
    for key,shape in mg.assembly(t1).items():
        if legacy_v01 or not key.startswith('jaw'):
            meshes[key]=tm(shape)
    if not legacy_v01:
        angle=math.radians(t1)
        dx,dy=mg.L*(math.cos(angle)-1),mg.L*math.sin(angle)
        for key,direction in (('jaw1',1),('jaw2',-1)):
            jaw=trimesh.load(directory / f'{key}.stl')
            jaw.apply_translation([dx,dy*direction,0])
            meshes[key]=jaw
    meshes.update(pins(t1))
    for n,m in meshes.items():
        m=m.copy(); m.apply_scale(0.001); m.apply_transform(Y)
        c=colfor(n); m.visual=trimesh.visual.ColorVisuals(m,face_colors=np.tile([*c,255],(len(m.faces),1)))
        sc.add_geometry(m,node_name=n,geom_name=n)
    binary=sc.export(file_type='glb')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(base64.b64encode(binary).decode('ascii'), encoding='ascii')
    print(path, len(binary)//1024, 'KB')


def main():
    parser=argparse.ArgumentParser(description="Build local closed and open GLB views.")
    parser.add_argument("--legacy-v01", action="store_true", help="Build the original v0.1 geometry.")
    args=parser.parse_args()
    version='v0.1' if args.legacy_v01 else 'v0.4'
    viewer=mg.WORK_DIR / ('mgsite-v0.1' if args.legacy_v01 else 'mgsite')
    poses=((version,0,'Closed pose'),(version+'-offen',-40,'Open pose'))
    for tag,angle,_ in poses:
        build(angle, viewer / 'baselines' / tag / 'model_glb_b64.txt', args.legacy_v01)
    shutil.copyfile(viewer / 'baselines' / version / 'model_glb_b64.txt', viewer / 'model_glb_b64.txt')
    shutil.copyfile(mg.TEMPLATE_DIR / 'explorer_index_downloads.html', viewer / 'index.html')
    record={
        'project':'OBX-G-100',
        'title':'Mini Parallel Gripper',
        'baseline':version,
        'harness_version':'0.12.1',
        'summary':f'Historical {version} CAD example, open and closed.',
        'baselines':[{'version':tag,'date':'2026-12-11','summary':label} for tag,_,label in poses],
        'gates':[{'id':'G2','name':'Print release','status':'open'}],
        'print_status':{'state':'Draft','note':'Design review example'},
    }
    (viewer/'pdm.json').write_text(json.dumps(record, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
