import mg, glb as G, trimesh, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
b=trimesh.load(mg.WORK_DIR / 'out4/body.stl')
b=b.simplify_quadric_decimation(face_count=90000)
c2=G.tm(mg.crank2_top()); pin=G.pins(0)['pin_A2']
def draw(ax,ms,el,az,lim,title):
    ls=np.array([0.35,0.55,0.75]); ls/=np.linalg.norm(ls)
    for m,col in ms:
        d=m.face_normals@ls; sh=0.3+0.7*np.clip(d,0,1)+0.25*np.clip(d,0,1)**14
        ax.add_collection3d(Poly3DCollection(m.vertices[m.faces],facecolors=np.clip(np.array(col)[None]*sh[:,None]+0.05,0,1),edgecolor='none'))
    ax.set_xlim(*lim[0]); ax.set_ylim(*lim[1]); ax.set_zlim(*lim[2]); ax.set_box_aspect([l[1]-l[0] for l in lim]); ax.view_init(el,az); ax.set_axis_off(); ax.set_title(title,fontsize=11)
fig=plt.figure(figsize=(16,11),facecolor='#f2f2ef')
L=((-55,20),(-40,50),(-33,33)); dark=(0.5,0.5,0.53)
draw(fig.add_subplot(2,2,1,projection='3d'),[(b,dark)],20,50,L,'+y Seite: Fachwerk als I-Traeger, Inbus-Kanaele durchgehend')
draw(fig.add_subplot(2,2,2,projection='3d'),[(b,dark)],15,160,L,'Flanschseite: 6 Taschen, hohler Hals (Kabelkanal)')
draw(fig.add_subplot(2,2,3,projection='3d'),[(b,dark)],70,-30,L,'von oben: Schott mit 6 Einfuehrwegen')
draw(fig.add_subplot(2,2,4,projection='3d'),[(c2,(0.3,0.3,0.33)),(pin,(0.65,0.88,0.18))],35,-60,((0,30),(10,40),(14,30)),'Kurbel 2: Kappe sitzt in Tasche im Zahnkranz')
plt.tight_layout(); plt.savefig(mg.WORK_DIR / 'Minigreifer v0.4 Koerper.png',dpi=90,facecolor=fig.get_facecolor())
print('ok')
