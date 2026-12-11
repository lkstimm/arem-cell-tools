import argparse
import mg, trimesh, numpy as np, math, build123d as bd
def tm(s):
    v,f=s.tessellate(0.02,0.15); m=trimesh.Trimesh(np.array([[p.X,p.Y,p.Z] for p in v]),np.array(f)); return m
parser=argparse.ArgumentParser(description="Export locally oriented draft STL meshes.")
parser.add_argument("--legacy-v01", action="store_true", help="Export the original v0.1 body and jaws.")
args=parser.parse_args()
R=trimesh.transformations.rotation_matrix
build_dir=mg.WORK_DIR / 'out4'
output=mg.WORK_DIR / ('print-v0.1' if args.legacy_v01 else 'print')
output.mkdir(parents=True, exist_ok=True)
out={}
b=tm(mg.body()) if args.legacy_v01 else trimesh.load(build_dir / 'body.stl'); b.apply_transform(R(math.radians(-90),[0,1,0])); out['OBX-G-101_body']=b
c=tm(mg.cap()); c.apply_transform(R(math.pi,[1,0,0])); out['OBX-G-102_cap']=c
z=tm(mg.bezel()); z.apply_transform(R(math.radians(-90),[1,0,0])); out['OBX-G-103_lcd_bezel']=z
out['OBX-G-110_crank1_top_gear']=tm(mg.crank1_top())
out['OBX-G-111_crank1_bot']=tm(mg.crank1_bot())
out['OBX-G-112_crank2_top_gear']=tm(mg.crank2_top())
out['OBX-G-113_link_plate']=tm(mg.link_plate(mg.B1, mg.TOP))
j=tm(mg.jaw1()) if args.legacy_v01 else trimesh.load(build_dir / 'jaw1.stl'); out['OBX-G-120_jaw_L']=j
out['OBX-G-121_jaw_R']=tm(mg.mirror_y(mg.jaw1())) if args.legacy_v01 else trimesh.load(build_dir / 'jaw2.stl')
out['OBX-G-130_pin_44']=tm(mg.pin(mg.PIN_LEN))
out['OBX-G-131_pin_A2_47']=tm(mg.pin(mg.PIN_LEN_A2))
out['OBX-G-132_pin_cap']=tm(mg.pin_cap())
for k,m in out.items():
    m.apply_translation(-m.bounds[0]); m.export(output / f'{k}.stl')
    print(k, m.is_watertight, m.extents.round(1).tolist(), round(m.volume/1000,1),'cm3')
print('pin len',round(mg.PIN_LEN,1), round(mg.PIN_LEN_A2,1))
