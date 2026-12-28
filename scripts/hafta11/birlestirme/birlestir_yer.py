"""Eski modelle yeni kareleri tek eğitim modelinde toplar, denetim örneklerini ve tohum noktalarını yazar:
python birlestir_yer.py <ortak veri sparse/0 (2560)> <eklenmiş model son_ham> <kazanc.json> <yeni kare kökü> <çıktı yerlesim klasörü> <video boyutları json>"""
import json,sys,struct
from pathlib import Path
import numpy as np,pycolmap,cv2
OR,EK,KZ,YK,C,VJ=map(Path,sys.argv[1:7]);(C/'son').mkdir(parents=True,exist_ok=True);(C/'ornek').mkdir(exist_ok=True)
r=pycolmap.Reconstruction(str(OR));e=pycolmap.Reconstruction(str(EK));yeni=sorted([i for i in e.images.values() if i.has_pose and not i.name.startswith('eski/')],key=lambda i:i.name);ib=max(r.images)+1;ic=max(r.cameras)+1;cm={};ri={};im2={};say={}
ATLA={'h1_25/001350.jpg'}
for i in yeni:
    a,f=i.name.split('/');say[a]=say.get(a,0)+1
    if i.name in ATLA: continue   # yeri ölçülemeyen kare; sayaç yine artar ki test kareleri ilk turla aynı kalsın
    if i.camera_id not in cm:
        c=pycolmap.Camera(e.cameras[i.camera_id].todict());c.camera_id=ic+len(cm);r.add_camera(c);g=pycolmap.Rig();g.rig_id=max(r.rigs)+1;g.add_ref_sensor(c.sensor_id);r.add_rig(g);cm[i.camera_id]=c.camera_id;ri[i.camera_id]=g.rig_id
    n=ib;ib+=1;im2[i.image_id]=n;q=pycolmap.Image(name=f"{a}/video/{f[:6]}_{'eval' if say[a]%25==12 else 'train'}.jpg",camera_id=cm[i.camera_id],image_id=n,points2D=pycolmap.Point2DList([pycolmap.Point2D(p.xy) for p in i.points2D]))
    F=pycolmap.Frame();F.frame_id=max(r.frames)+1;F.rig_id=ri[i.camera_id];F.add_data_id(q.data_id);F.rig_from_world=i.cam_from_world();q.frame_id=F.frame_id;r.add_frame(F);r.add_image(q);r.register_frame(F.frame_id)
yeni=[i for i in yeni if i.image_id in im2]
m=0;T=[];kz=json.loads(KZ.read_text()) if KZ.exists() else None;R={}
import kare_cikar as KC
for p in e.points3D.values():
    s=[(im2[t.image_id],t.point2D_idx) for t in p.track.elements if t.image_id in im2]
    if len(s)<2 or p.error>3: continue
    t=pycolmap.Track([pycolmap.TrackElement(a,b) for a,b in s]);k=r.add_point3D(p.xyz,t,np.array([128,128,128],np.uint8));m+=1;esk=any(e.images[t.image_id].name.startswith('eski/') for t in p.track.elements);R[k]=[esk,[]]
for i in yeni:   # nokta renkleri düzeltilmiş karelerden
    b=cv2.imread(str(YK/i.name));b=KC.uygula(b,kz[i.name.split('/')[0]][i.name.split('/')[1][:6]]) if kz else b;h,w=b.shape[:2]
    for p in r.images[im2[i.image_id]].points2D:
        if p.has_point3D() and p.point3D_id in R: R[p.point3D_id][1].append(b[min(h-1,int(p.xy[1])),min(w-1,int(p.xy[0]))][::-1].copy())
O=np.array([q.xyz for q in r.points3D.values() if q.color.tolist()!=[128,128,128]]);from scipy.spatial import cKDTree;ag=cKDTree(O)
for k,(esk,c) in R.items():
    c=np.median(np.array(c),0).astype(np.uint8);r.points3D[k].color=c
    if not esk: T.append((r.points3D[k].xyz,c))
X=np.array([t[0] for t in T]);d=ag.query(X)[0];s=d>.15;X=X[s];K=np.array([t[1] for t in T])[s]   # tohum: yalnız eski modelde nokta olmayan yerler
with open(C/'tohum.ply','wb') as f:
    f.write(f'ply\nformat binary_little_endian 1.0\nelement vertex {len(X)}\nproperty float x\nproperty float y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n'.encode());A=np.zeros(len(X),[('p','<f4',3),('c','u1',3)]);A['p']=X;A['c']=K;f.write(A.tobytes())
r.write(str(C/'son'));(C/'videolar.json').write_text(VJ.read_text());
if kz: (C/'kazanc.json').write_text(json.dumps(kz))
for a in say:
    L=[i for i in yeni if i.name.startswith(a+'/')]
    for i in L[5::max(1,len(L)//3)][:3]: b=KC.uygula(cv2.imread(str(YK/i.name)),kz[a][i.name.split('/')[1][:6]]);cv2.imwrite(str(C/'ornek'/f"{a}_{int(i.name.split('/')[1][:6])}.png"),cv2.resize(b,(320,180),interpolation=cv2.INTER_AREA))
q=pycolmap.Reconstruction(str(C/'son'));print('YERLESIM kare',q.num_reg_images(),say,'yeni nokta',m,'tohum',len(X),'toplam nokta',q.num_points3D(),'hata px',round(q.compute_mean_reprojection_error(),2))
