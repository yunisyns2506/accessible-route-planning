"""Yerleşimi denetler ve kuşbakışı çizer: python denetle.py <model> <ortak model> <çıktı.png>
Bakılanlar: hız (sıçrama = yanlış yere oturma), telefon yüksekliği, komşu kare dönüşü, kare başına nokta, eskiyle bağ."""
import json,sys
import numpy as np,pycolmap,matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
r=pycolmap.Reconstruction(sys.argv[1]);o=pycolmap.Reconstruction(sys.argv[2]);O=[i for i in o.images.values() if i.has_pose];A=np.array([i.projection_center() for i in O]);Y=-np.mean([i.cam_from_world().rotation.matrix()[1] for i in O],0);Y/=np.linalg.norm(Y);k=np.argmax(np.abs(Y));e=[a for a in range(3) if a!=k]
G={};esk={i.image_id for i in r.images.values() if i.name.startswith('eski/')};P=r.points3D
for i in r.images.values():
    if not i.has_pose or i.image_id in esk: continue
    n=[p.point3D_id for p in i.points2D if p.has_point3D()];G.setdefault(i.name.split('/')[0],[]).append((int(i.name.split('/')[-1][:6]),i.projection_center(),i.cam_from_world().rotation.matrix()[2],len(n),sum(any(t.image_id in esk for t in P[q].track.elements) for q in n)))
fig,ax=plt.subplots(1,max(1,len(G)),figsize=(11*max(1,len(G)),11),squeeze=False);R={}
for x,(a,L) in zip(ax[0],sorted(G.items())):
    L.sort(key=lambda q:q[0]);t=np.array([q[0] for q in L])/30;X=np.array([q[1] for q in L]);D=np.array([q[2] for q in L]);n=np.array([q[3] for q in L]);b=np.array([q[4] for q in L]);h=X@Y;dt=np.diff(t);v=np.linalg.norm(np.diff(X,axis=0),axis=1)/dt;w=np.degrees(np.arccos(np.clip((D[1:]*D[:-1]).sum(1),-1,1)))/dt
    kot=np.flatnonzero(v>2.5);KOTU=globals().setdefault('KOTU',[]);KOTU+=[a]*len(kot);R[a]={'kare':len(L),'hız m/sn ortanca/en çok':[round(float(np.median(v)),2),round(float(v.max()),2)],'sıçrama':[(round(float(t[q]),1),round(float(v[q]),1)) for q in kot[:10]],'yükseklik m %1/%50/%99':np.percentile(h,[1,50,99]).round(2).tolist(),'dönüş °/sn en çok':round(float(w.max())),'nokta/kare en az/ortanca':[int(n.min()),int(np.median(n))],'eskiyle bağı 15 noktadan az kare %':round(100*float((b<15).mean())),'bağsız en uzun süre sn':round(max([0]+[float(t[j[-1]]-t[j[0]]) for j in np.split(np.arange(len(b)),np.flatnonzero(np.diff((b<15).astype(int)))+1) if b[j[0]]<15]),1)}
    x.plot(A[:,e[0]],A[:,e[1]],'.',c='#bbbbbb',ms=3,label='eski kareler');s=x.scatter(X[:,e[0]],X[:,e[1]],c=t,s=14,cmap='viridis');x.quiver(X[::8,e[0]],X[::8,e[1]],D[::8,e[0]],D[::8,e[1]],width=.002,color='#c0392b');plt.colorbar(s,ax=x,label='saniye',shrink=.7);x.set_aspect('equal');x.set_title(a+' yeni kareler');x.legend()
fig.tight_layout();fig.savefig(sys.argv[3],dpi=75);print('eski yükseklik',np.percentile(A@Y,[1,50,99]).round(2),'yukarı ekseni',Y.round(2));print(json.dumps(R,ensure_ascii=False,indent=1))

if KOTU: sys.exit(f'HATA: yolda sıçrama var ({len(KOTU)}), kareler yanlış yere oturmuş; bu yerleşimi kullanma')
