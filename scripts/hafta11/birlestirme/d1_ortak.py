"""Ortak eğitimde Derslik 1 koridoru ne kadar kaydı? Sınıf içi aynı kadar taşınsın diye ölçer (yalnız dikey eksende dönme + öteleme): python3 d1_ortak.py"""
import json,site,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,'/content')
import pycolmap,kat_kayit as K
from scipy.spatial import cKDTree
C=next(Path('/content/drive/MyDrive').glob('Hafta 11*'))/'cekim';DZ=np.diag([1,1,-1.]);s=json.loads((C/'ortak/yerlesim.json').read_text())['sfm_unity'];U=(s['g'],np.array(s['Q']),np.array(s['d']))
y=json.loads((C/'d1_koridor/yerlesim.json').read_text());t=y['sfm_unity'];E=(t['g'],np.array(t['Q']),np.array(t['d']))   # sınıf, koridorun BU yerleşimine oturtuldu
r=K.merkezler(pycolmap.Reconstruction('/content/cekim/ortak/veri/ortak/sparse/0'));e=np.array(y['kameralar']);en=None
for f in sorted((C/'d1_koridor').rglob('images.bin')):
    q=pycolmap.Reconstruction(str(f.parent));k=K.merkezler(q);n=sorted(x for x in k if 'd1_koridor/'+x in r);u=np.median(cKDTree(e).query(K.uy(E,np.array([k[x] for x in n])))[0])*100 if n else 9e9;print(f.parent.relative_to(C),len(k),'ortak',len(n),'yerleşimle fark cm',round(float(u),2),flush=True)
    if en is None or u<en[0]: en=(u,k,n)
assert en[0]<1,'yerleşimi tutan SfM yok'
k,n=en[1:];A=K.uy(E,np.array([k[x] for x in n]));B=K.uy(U,np.array([r['d1_koridor/'+x] for x in n]))
m=(A[:,0]>-66)&(A[:,0]<-38);a,b=A[m],B[m];ok=np.ones(len(a),bool)
for _ in range(10):
    p,q=a[ok].mean(0),b[ok].mean(0);x,y=(a[ok]-p)[:,[0,2]],(b[ok]-q)[:,[0,2]];t=np.arctan2((x[:,0]*y[:,1]-x[:,1]*y[:,0]).sum(),(x*y).sum());c,v=np.cos(t),np.sin(t);Q=np.array([[c,0,-v],[0,1,0],[v,0,c]]);d=q-Q@p
    h=np.linalg.norm(a@Q.T+d-b,axis=1);ok=h<max(.03,2.5*np.median(h))
print('kare',len(a),'önce cm',np.percentile(np.linalg.norm(a-b,axis=1)*100,[50,95]).round(1),'sonra cm',np.percentile(h*100,[50,95]).round(1),'dönme°',round(np.degrees(t),3),'kapıda öteleme cm',((Q@np.array([-46.9,1.4,33.4])+d-np.array([-46.9,1.4,33.4]))*100).round(1))
(C/'ortak/d1_kayma.json').write_text(json.dumps({'Q':Q.tolist(),'d':d.tolist()}));print('D1 KAYMA YAZILDI')
