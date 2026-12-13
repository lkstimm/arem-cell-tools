"""Check projected centre offsets and unobstructed, axis-aligned service volumes in mm.
Usage: datum_keepout.py mesh_dir spec.json --json result.json
Uses triangle/box separating axes. A closed mesh fully surrounding the test box
is also detected. An open surface only provides a crossing test.
"""
import argparse,json,sys
import numpy as np
from meshlib import load_dir,match

def touches(m,box):
 lo,hi=np.asarray(box,float)
 if np.any(hi<=lo):raise ValueError('empty service volume')
 if np.any(m.bounds[0]>hi) or np.any(m.bounds[1]<lo):return False
 c=(lo+hi)/2
 h=(hi-lo)/2
 t=m.triangles
 t=t[np.all((t.min(1)<=hi)&(t.max(1)>=lo),axis=1)]-c
 if len(t):
  e=np.roll(t,-1,axis=1)-t
  ok=np.ones(len(t),dtype=bool)
  for a in [np.cross(e[:,0],e[:,1])]+[np.cross(e[:,i],b) for i in range(3) for b in np.eye(3)]:
   p=np.einsum('ijk,ik->ij',t,a)
   b=np.abs(a)@h
   ok&=(p.min(1)<=b+1.e-10)&(p.max(1)>=-b-1.e-10)
  if ok.any():return True
 return bool(m.is_volume and m.contains(c[None,:])[0])
def evaluate(ms,spec):
 def bound(terms):
  bb=[m.bounds for n,m in ms.items() if match(n,terms)]
  if not bb:raise ValueError('no datum for '+repr(terms))
  return np.stack((np.min(bb,axis=0)[0],np.max(bb,axis=0)[1]))
 a=bound(spec['frame']);ref=a.mean(0)+np.array(spec.get('reference_shift_mm',[0.,0.,0.]),float)
 out=dict(bounds_mm=a.tolist(),reference_mm=ref.tolist(),scope=spec['scope'],datums={},volumes={},errors=[])
 for q in spec['datums']:
  b=bound(q['parts']);off=b.mean(0)-ref;xy=np.linalg.norm(off[:2])
  out['datums'][q['id']]=dict(center_mm=b.mean(0).tolist(),offset_mm=off.tolist(),radial_xy_mm=xy,limit_mm=q['limit'])
  if xy>q['limit']:out['errors'].append(q['id'])
  if 'recess_min_mm' in q:
   axis='XYZ'.index(q['normal'][1])
   inset=a[1,axis]-b[1,axis] if q['normal'][0]=='+' else b[0,axis]-a[0,axis]
   out['datums'][q['id']].update(recess_mm=inset,recess_min_mm=q['recess_min_mm'])
   if inset<q['recess_min_mm']:out['errors'].append(q['id']+' protrusion')
 for q in spec['keepouts']:
  name=q['id'];b=bound(q['from']);side=q['side'];axis='XYZ'.index(side[1])
  gap=q.get('gap',.01)
  if side[0]=='+':start=b[1,axis]+gap;end=start+q['length']
  elif side[0]=='-':end=b[0,axis]-gap;start=end-q['length']
  else:raise ValueError(side)
  r=np.asarray(q.get('half',((b[1]-b[0])/2+q.get('margin',0))),float)
  center=np.array(q.get("center",b.mean(0)),float)
  box=np.array([center-r,center+r]);box[:,axis]=[start,end]
  hits=sorted(n for n,m in ms.items() if not match(n,q['from']) and touches(m,box))
  out['volumes'][name]=dict(box_mm=box.tolist(),blocking=hits)
  if hits:out['errors'].append(name)
 out['pass']=not out['errors']
 return out
if __name__=='__main__':
 p=argparse.ArgumentParser()
 p.add_argument('mesh_dir');p.add_argument('spec');p.add_argument('--json',required=True)
 a=p.parse_args()
 with open(a.spec) as f:spec=json.load(f)
 if not spec.get('datums') or not spec.get('keepouts'):raise ValueError('spec requires datums and keepouts')
 out=evaluate(load_dir(a.mesh_dir),spec)
 with open(a.json,'w') as f:json.dump(out,f,indent=2)
 print('PASS' if out['pass'] else 'FAIL',out)
 sys.exit(int(not out['pass']))
