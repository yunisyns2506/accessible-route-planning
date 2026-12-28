"""Yeni eğitilen modeli (kat25) Unity yerine taşır: python3 kat25_yer.py <eğitim çıktısı> <yerleştirilmiş model>
Eski kareler eğitimde yerinden oynamadığı için ortak eğitimin yerleşimi aynen geçerlidir."""
import json,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,'/content')
import pycolmap,kat_birlestir as B
O,S=map(Path,sys.argv[1:3]);C=next(Path('/content/drive/MyDrive').glob('Hafta 11*'))/'cekim';D=C/'kat25';D.mkdir(exist_ok=True)
bil=lambda T,S:(T[0]*S[0],T[1]@S[1],T[0]*T[1]@S[2]+T[2])
j=json.loads((C/'ortak/yerlesim.json').read_text())['sfm_unity'];U=(j['g'],np.array(j['Q']),np.array(j['d']));r=pycolmap.Reconstruction(str(S))
eo=np.array(json.loads((C/'ortak/yerlesim.json').read_text())['kameralar']);X=np.array([i.projection_center() for i in r.images.values() if i.has_pose]);K=U[0]*X@U[1].T+U[2]
from scipy.spatial import cKDTree
u=cKDTree(K).query(eo)[0].max()*100;print('ortak kameralarla fark cm (en çok)',round(float(u),2));assert u<1,'HATA: model ortak eğitimle aynı yerde değil'
p=sorted(O.glob('step-*.ckpt/splat.ply'))[-1];w=json.loads((O/'scene_transform.json').read_text())['world_from_train'];T=(float(w['scale']),np.array(w['rotation']['matrix_3x3']),np.array(w['translation']))
B.yaz(B.donustur(B.oku(p),*bil(U,T)).astype('f4'),D/'kat25_unity.ply');(D/'yerlesim.json').write_text(json.dumps({'sfm_unity':j,'kameralar':K.round(3).tolist(),'ply':'kat25_unity.ply'}));print('YERLESTI',p)
