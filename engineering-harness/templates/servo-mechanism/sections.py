import mg, glb as G, trimesh, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fixed={'body':trimesh.load(mg.WORK_DIR / 'out4/body.stl'),'cap':trimesh.load(mg.WORK_DIR / 'out4/cap.stl'),'servo':trimesh.load(mg.WORK_DIR / 'out4/servo.stl')}
parts={k:G.tm(v) for k,v in mg.assembly(0).items() if not k.startswith('jaw')}
parts['jaw1']=trimesh.load(mg.WORK_DIR / 'out4/jaw1.stl'); parts['jaw2']=trimesh.load(mg.WORK_DIR / 'out4/jaw2.stl'); parts.update(G.pins(0))
allm={**fixed,**parts}
col={'body':'#333','cap':'#555','servo':'#2f3f8f','jaw':'#9bd62a','crank':'#b0b0b5','idler':'#8a8a90','pin':'#f0641e'}
def c(n):
    for k,v in col.items():
        if n.startswith(k): return v
    return '#999'
cuts=[('z',22.0,'z = 22 (Zahnradeingriff + obere Lenker)',(-5,50),(-28,55)),('z',0.0,'z = 0 (Körper-Fachwerk, Servo, Backen)',(-55,80),(-40,52)),
      ('y',0.0,'y = 0 (Stift C1, Kurbel 1 an beiden Hörnern)',(-55,80),(-35,35)),('x',40.5,'x = 40,5 (Stifte C/D: Backen zwischen Lenkern)',(-30,55),(-30,32)),
      ('y',33.7,'y = 33,7 (M4-Einführweg durch das Schott)',(-55,20),(-30,30)),('x',-27.0,'x = −27 (Schott: Deckelschrauben + M4-Bohrungen)',(-30,52),(-28,28))]
fig,axs=plt.subplots(2,3,figsize=(18,11)); axs=axs.ravel()
for ax,(ax_n,val,title,xl,yl) in zip(axs,cuts):
    n={'x':[1,0,0],'y':[0,1,0],'z':[0,0,1]}[ax_n]; o=[0,0,0]; o['xyz'.index(ax_n)]=val
    idx={'x':(1,2),'y':(0,2),'z':(0,1)}[ax_n]
    for name,m in allm.items():
        s=m.section(plane_origin=o,plane_normal=n)
        if s is None: continue
        for poly in s.discrete:
            ax.fill(poly[:,idx[0]],poly[:,idx[1]],color=c(name),alpha=0.85,lw=0.4,ec='k')
    ax.set_xlim(*xl); ax.set_ylim(*yl); ax.set_aspect('equal'); ax.set_title(title,fontsize=10); ax.grid(alpha=0.2)
plt.tight_layout(); plt.savefig(mg.WORK_DIR / 'Minigreifer v0.4 Schnitte.png',dpi=85)
