"""Ortak eğitilen modeli Unity çerçevesine yazar: python3 ortak_yer.py [eğitim çıktısı klasörü]
Hizalama zaten Unity metresinde (z ters) kuruldu; ortak düzeltmenin yaptığı küçük kayma, kareler eski yerlerine oturtularak giderilir."""
import json,os,site,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,'/content')
import pycolmap,kat_birlestir as B,kat_kayit as K
Y=next(Path('/content/drive/MyDrive').glob('Hafta 11*'));D=Y/'cekim/ortak';D.mkdir(exist_ok=True);DZ=np.diag([1,1,-1.])
bil=lambda T,S:(T[0]*S[0],T[1]@S[1],T[0]*T[1]@S[2]+T[2]);ters=lambda T:(1/T[0],T[1].T,-T[1].T@T[2]/T[0])
r=pycolmap.Reconstruction('/content/cekim/ortak/veri/ortak/sparse/0');s0=pycolmap.Reconstruction('/content/ortak/s0');m,h=K.merkezler(r),K.merkezler(s0);n=sorted(set(m)&set(h));X=np.array([m[k] for k in n]);Z=np.array([h[k] for k in n])
T=K.umeyama_t(X,Z)
for _ in range(20): e=np.linalg.norm(K.uy(T,X)-Z,axis=1);q=e<max(.02,2.5*np.median(e));T=K.umeyama_t(X[q],Z[q])
e=np.linalg.norm(K.uy(T,X)-Z,axis=1);v=np.array([k.split('/')[0] for k in n]);print('ilk yere göre kayma cm:',{a:np.percentile(e[v==a]*100,[50,95]).round(1).tolist() for a in np.unique(v)},'ölçek',round(T[0],5),flush=True)
U=(T[0],DZ@T[1],DZ@T[2]);kam=K.uy(U,X);oz={'sfm_unity':{'g':float(U[0]),'Q':U[1].tolist(),'d':U[2].tolist()},'kameralar':kam.round(3).tolist(),'ply':'ortak_unity.ply'};(D/'yerlesim.json').write_text(json.dumps(oz))
O=Path(sys.argv[1] if len(sys.argv)>1 else '/content/cekim/ortak/outputs/ortak');p=sorted(O.glob('step-*.ckpt/splat.ply'),key=lambda p:p.stat().st_mtime)
if p:
    w=json.loads(next(O.rglob('scene_transform.json')).read_text())['world_from_train'];S=(float(w['scale']),np.array(w['rotation']['matrix_3x3']),np.array(w['translation']));B.yaz(B.donustur(B.oku(p[-1]),*bil(U,ters(S))).astype('f4'),D/'ortak_unity.ply');print('YERLESTI',p[-1])
