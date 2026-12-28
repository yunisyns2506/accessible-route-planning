"""Yeni karelerin yerlerini küçük dosyada taşır; eski kareler zaten ortak_veri.tar içindedir.
python yama.py paketle <eski sparse/0> <yerlesim klasörü> <yama.npz>   (yerelde)
python yama.py ac      <eski sparse/0> <yerlesim klasörü> <yama.npz>   (Colab'da: yerlesim/son'u kurar)"""
import sys,hashlib
from pathlib import Path
import numpy as np,pycolmap
kip=sys.argv[1];OR,Y,F=map(Path,sys.argv[2:5])
def ozet(r):   # iki tarafta da aynı çıkmalı: yeni karelerin yerleri + noktalar
    h=hashlib.sha256();n=0
    for i in sorted(r.images.values(),key=lambda i:i.name):
        if '_25/' in i.name: h.update((i.name+str(np.round(i.projection_center(),5)+0.)+str(np.round(i.cam_from_world().rotation.quat,6)+0.)).encode());n+=1
    return f'{len(r.images)}-{n}-{len(r.points3D)}-{sum(p.track.length() for p in r.points3D.values())}-{h.hexdigest()[:16]}'
if kip=='paketle':
    r=pycolmap.Reconstruction(str(Y/'son'));o=pycolmap.Reconstruction(str(OR));I=sorted(set(r.images)-set(o.images));P=sorted(set(r.points3D)-set(o.points3D));C=sorted(set(r.cameras)-set(o.cameras))
    sr={i:k for k,i in enumerate(I)};xy=[];bas=[0];yer={}
    for i in I:
        m=[k for k,p in enumerate(r.images[i].points2D) if p.has_point3D()];yer[i]={k:n for n,k in enumerate(m)};xy+=[r.images[i].points2D[k].xy for k in m];bas.append(len(xy))
    iz=[(sr[t.image_id],yer[t.image_id][t.point2D_idx]) for p in P for t in r.points3D[p].track.elements]
    np.savez_compressed(F,ad=[r.images[i].name for i in I],kam=[C.index(r.images[i].camera_id) for i in I],q=[r.images[i].cam_from_world().rotation.quat for i in I],t=[r.images[i].cam_from_world().translation for i in I],xy=np.array(xy,np.float32),bas=bas,
        kp=[r.cameras[c].params for c in C],kb=[(r.cameras[c].width,r.cameras[c].height) for c in C],km=[r.cameras[c].model.name for c in C],X=np.array([r.points3D[p].xyz for p in P],np.float32),renk=np.array([r.points3D[p].color for p in P],np.uint8),hata=np.array([r.points3D[p].error for p in P],np.float32),
        izb=np.cumsum([0]+[r.points3D[p].track.length() for p in P]),izi=np.array([a for a,_ in iz],np.uint16),izk=np.array([b for _,b in iz],np.uint16),ozet=ozet(r),eski=np.array([len(o.images),len(o.points3D)]))
    print('YAMA',len(I),'kare',len(P),'nokta',round(F.stat().st_size/1e6,1),'MB',ozet(r))
else:
    z=np.load(F);z={k:z[k] for k in z.files};r=pycolmap.Reconstruction(str(OR))
    if [len(r.images),len(r.points3D)]!=z['eski'].tolist(): sys.exit(f"HATA eski model beklenenden farklı: {len(r.images)}, {len(r.points3D)} / {z['eski']}")
    K=[]
    for p,(w,h),m in zip(z['kp'],z['kb'],z['km']):
        c=pycolmap.Camera(model=str(m),width=int(w),height=int(h),params=p.tolist(),camera_id=max(r.cameras)+1);r.add_camera(c);g=pycolmap.Rig();g.rig_id=max(r.rigs)+1;g.add_ref_sensor(c.sensor_id);r.add_rig(g);K.append((c.camera_id,g.rig_id))
    ib=max(r.images)+1;fb=max(r.frames)+1;b=z['bas']
    for k,a in enumerate(z['ad']):
        c,g=K[int(z['kam'][k])];q=pycolmap.Image(name=str(a),camera_id=c,image_id=ib+k,points2D=pycolmap.Point2DList([pycolmap.Point2D(x) for x in z['xy'][b[k]:b[k+1]].astype(float)]))
        f=pycolmap.Frame();f.frame_id=fb+k;f.rig_id=g;f.add_data_id(q.data_id);f.rig_from_world=pycolmap.Rigid3d(pycolmap.Rotation3d(z['q'][k]),z['t'][k]);q.frame_id=f.frame_id;r.add_frame(f);r.add_image(q);r.register_frame(f.frame_id)
    s=z['izb']
    for k in range(len(z['X'])):
        n=r.add_point3D(z['X'][k].astype(float),pycolmap.Track([pycolmap.TrackElement(ib+int(a),int(e)) for a,e in zip(z['izi'][s[k]:s[k+1]],z['izk'][s[k]:s[k+1]])]),z['renk'][k]);r.points3D[n].error=float(z['hata'][k])
    if ozet(r)!=str(z['ozet']): sys.exit(f"HATA yama özeti tutmuyor: {ozet(r)} / {z['ozet']}")
    (Y/'son').mkdir(parents=True,exist_ok=True);r.write(str(Y/'son'));print('YERLESIM KURULDU',ozet(r))
