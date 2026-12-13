"""Paired, like-for-like XYZ bounding boxes, equally sampled open/closed stroke.
Inputs are binary assembly STLs in mm. Never renormalize purchased parts to meet a target.
"""
from pathlib import Path
import numpy as np,json,argparse
def cloud(p):
 with p.open('rb') as f:n=int.from_bytes(f.read(84)[80:],'little')
 if n<1 or 84+50*n!=p.stat().st_size:raise ValueError(str(p))
 return np.memmap(p,mode='r',dtype=[('n','<f4',(3,)),('points','<f4',(3,3)),('tag','<i2')],offset=84)['points'].reshape(-1,3)
def box(bounds):
 names=list(bounds);a=np.array(list(bounds.values()))
 if a.shape!=(len(names),2,3) or not np.isfinite(a).all() or np.any(a[:,1]<a[:,0]):raise ValueError('invalid bounds')
 lo=a[:,0].min(axis=0);hi=a[:,1].max(axis=0)
 return dict(size_mm=(hi-lo).tolist(),liters=float(np.prod(hi-lo)/1e6),xyz_extrema=[[names[i] for i in v] for v in (a[:,0].argmin(axis=0),a[:,1].argmax(axis=0))],bounds_mm=[lo.tolist(),hi.tolist()])
def study(directory,transforms):
 a={p.stem:cloud(p) for p in Path(directory).glob('*.stl')}
 fixed={n:[x.min(0),x.max(0)] for n,x in a.items()}
 out={}
 for cmd,mats in transforms.items():
  b=fixed.copy()
  for name,T in mats.items():
   t=np.array(T)
   if t.shape!=(3,4) or not np.allclose(t[:,:3].T@t[:,:3],np.eye(3)) or abs(np.linalg.det(t[:,:3])-1)>1.e-6:raise ValueError('nonrigid matrix')
   x=a[name]@t[:,:3].T+t[:,3];b[name]=[x.min(0),x.max(0)]
  out[cmd]=box(b)
 return dict(instances=len(a),poses=out)
def compare(a,b,threshold):
 if a['poses'].keys()!=b['poses'].keys() or not a['poses']:raise ValueError('unpaired poses')
 ratio={k:v['liters']/a['poses'][k]['liters'] for k,v in b['poses'].items()}
 return {'metric':'Axis-aligned outer XYZ product in litres, same gripper frame and jaw command, including installed hardware and modelled ribbons. Excludes free space for plugs, cables to arm, arm, payload and service. Not material volume.','parent':a,'candidate':b,'ratio_by_pose':ratio,'max_ratio':max(ratio.values()),'threshold':threshold,'pass':max(ratio.values())<=threshold}
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for arg in ('parent','candidate','poses','output'):p.add_argument(arg)
 p.add_argument('--max-ratio',type=float,default=.5)
 a=p.parse_args();t=json.loads(Path(a.poses).read_text());q=compare(study(a.parent,t),study(a.candidate,t),a.max_ratio)
 Path(a.output).write_text(json.dumps(q,indent=2))
 print(q['max_ratio'],q['pass'])
 raise SystemExit(int(not q['pass']))
