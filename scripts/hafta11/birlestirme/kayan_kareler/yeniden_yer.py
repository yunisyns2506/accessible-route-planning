"""Yeni kareleri bagla.py ölçümlerine göre yerine oturtur; eski kareler sabit kalır.
python yeniden_yer.py <son_ham> <db.db> <bağ.pkl[,bağ2.pkl]> <çıktı klasörü> [tutulan: her kaçıncı bağ denetime ayrılsın]
1) düzeltme bağlı kareler arasında zamanla ara değerlenir, 2) noktalar yeni yerlerden baştan kurulur, 3) kısa ince ayar (bağ noktaları sabit)."""
import sys,time,pickle,json
from pathlib import Path
import numpy as np,pycolmap
from scipy.spatial.transform import Rotation as Ro
OR,DB,BG,C=Path(sys.argv[1]),sys.argv[2],[Path(p) for p in sys.argv[3].split(',')],Path(sys.argv[4]);TUT=int(sys.argv[5]) if len(sys.argv)>5 else 0
C.mkdir(parents=True,exist_ok=True);t0=time.time();say=lambda *a:print(f'[{time.time()-t0:4.0f}]',*a,flush=True);G=.8346222
r=pycolmap.Reconstruction(str(OR));bag={}
for p in BG:
    for n,h in pickle.load(open(p,'rb')).items():
        orta=h.get('n1') and 'D' in h and h['n']>=250 and h['oran']>=.4 and h['adim']<2.5 and h['yay']>=5 and h['n1']>.34 and h['n1']>(h['n0'] or 0)-.005   # taşıyınca görüntü uyumu düşüyorsa eski model orada bozuktur
        if h.get('iyi') or orta: v,f=n.split('/')[0],int(n.split('/')[-1][:6]);bag[v,f]=h
ad={(i.name.split('/')[0],int(i.name.split('/')[1][:6])):i for i in r.images.values() if not i.name.startswith('eski/')}
bag={k:h for k,h in bag.items() if k in ad}
# Derslik 4 koridorunun içinde eski model yok denecek kadar az: x>-9 olan bağlar güvenilmez, orada düzeltme girişteki değerde kalır
J=json.load(open('C:/spirula/is/yer_ortak.json'))['sfm_unity'];bag={k:h for k,h in bag.items() if not(k[0]=='d4_25' and (J['g']*np.array(J['Q'])@ad[k].projection_center()+np.array(J['d']))[0]>-9)}
# düzeltme kamera merkezinde ifade edilir: merkez kayması + dünya dönmesi
def ayir(k,h):   # bağın ölçtüğü doğru yer (T) ile karenin ŞİMDİKİ yeri arasındaki fark; önceki turun bağları da böyle kullanılabilir
    T0=np.eye(4);T0[:3]=ad[k].cam_from_world().matrix();D=np.linalg.inv(h['T'])@T0;c=ad[k].projection_center();return (D@np.append(c,1))[:3]-c,Ro.from_matrix(D[:3,:3]).as_rotvec()
S={k:ayir(k,h) for k,h in bag.items()};at=[]
for v in ('h1_25','d4_25'):   # komşularının ortancasından ayrılan bağ atılır
    F=np.array(sorted(f for a,f in S if a==v))
    for f in F:
        y=sorted((q for q in F if q!=f and abs(q-f)<=90),key=lambda q:abs(q-f))[:4]
        if len(y)<2: continue
        m=np.median([S[v,q][0] for q in y],0);w=np.median([S[v,q][1] for q in y],0);e=np.linalg.norm(S[v,f][0]-m)*G*100;yay=np.median([np.linalg.norm(S[v,q][0]-m) for q in y])*G*100
        if e>max(5,4*yay) or np.degrees(np.linalg.norm(S[v,f][1]-w))>.6: at.append((v,f,round(e,1)))
for v,f,_ in at: S.pop((v,f))
say('bağlı kare',len(S),'komşusuna uymadığı için atılan',len(at),at[:15])
den=set()
if TUT:
    for v in ('h1_25','d4_25'): den|=set(sorted(k for k in S if k[0]==v)[TUT//2::TUT])
    say('denetim için ayrılan',len(den))
kul={k:q for k,q in S.items() if k not in den};bos=0
for v in ('h1_25',):
    F=np.array(sorted(f for a,f in kul if a==v));M=np.array([np.r_[kul[v,f][0],kul[v,f][1]] for f in F]);bos=max(bos,np.diff(F).max());say(v,'bağlar arası en uzun boşluk sn',round(np.diff(F).max()/30,1),'nerede',F[np.diff(F).argmax()]//30)
    for (a,f),i in ad.items():
        if a!=v or v=='d4_25': continue   # Derslik 4'ün girişi zaten 1-3 cm içinde; onu yalnız ince ayar oynatır
        q=np.array([np.interp(f,F,M[:,j]) for j in range(6)]);W=i.cam_from_world().inverse();R=Ro.from_rotvec(q[3:]).as_matrix();r.frames[i.frame_id].set_cam_from_world(i.camera_id,pycolmap.Rigid3d(pycolmap.Rotation3d(R@W.rotation.matrix()),W.translation+q[:3]).inverse())
on={k:i.projection_center().copy() for k,i in ad.items()};E0={i.name:i.projection_center().copy() for i in r.images.values() if i.name.startswith('eski/')}
# bağ noktaları özellik listesinin SONUNA ikişer kez yazılır (kitaplık sonradan eklemeye ve tek gözlemli noktaya izin vermiyor)
import shutil,sqlite3;DB2=str(C/'db.db');shutil.copyfile(DB,DB2);q=sqlite3.connect(DB2);NO={n:i for i,n in q.execute('select image_id,name from images')};BAS={}
for k in kul:
    i=NO[ad[k].name];n,m,b=q.execute('select rows,cols,data from keypoints where image_id=?',(i,)).fetchone();K=np.frombuffer(b,np.float32).reshape(n,m);E=np.zeros((2*min(200,len(bag[k]['uv'])),m),np.float32);E[:,:2]=np.repeat(bag[k]['uv'][:200],2,0)
    if m>2: E[:,2:]=K[0,2:]
    BAS[k]=n;q.execute('update keypoints set rows=?,data=? where image_id=?',(n+len(E),np.r_[K,E].astype(np.float32).tobytes(),i))
q.commit();q.close();DB=DB2;kay=r
with pycolmap.Database.open(DB) as d: ch=pycolmap.DatabaseCache.create(d,pycolmap.DatabaseCacheOptions())
r=pycolmap.Reconstruction();r.load(ch);yer_={i.name:i for i in kay.images.values() if i.has_pose}
for c in r.cameras.values(): c.params=kay.cameras[c.camera_id].params
for i in r.images.values():
    if i.name in yer_: r.frames[i.frame_id].set_cam_from_world(i.camera_id,yer_[i.name].cam_from_world());r.register_frame(i.frame_id)
say('veritabanından kuruldu',r.num_reg_images(),'/',kay.num_reg_images());r=pycolmap.Reconstruction(r)
(C/'s0').mkdir(exist_ok=True);r.write(str(C/'s0'))
def kur(q,ad_):
    p=pycolmap.IncrementalPipelineOptions();p.ba_refine_principal_point=False;p.fix_existing_frames=True;p.num_threads=4;p.extract_colors=False;p.ba_global_max_num_iterations=1;p.ba_global_max_refinements=1
    (C/ad_).mkdir(exist_ok=True);q=pycolmap.triangulate_points(q,DB,'.',str(C/ad_),clear_points=True,options=p,refine_intrinsics=False);say(ad_,'nokta',q.num_points3D(),'hata px',round(q.compute_mean_reprojection_error(),2));return q
def olc(q,on_):
    I={(i.name.split('/')[0],int(i.name.split('/')[1][:6])):i for i in q.images.values() if not i.name.startswith('eski/')};e=[]
    for k in on_:
        h=bag[k];i=I[k];c=q.cameras[i.camera_id];T=i.cam_from_world().matrix();X=h['X']@T[:,:3].T+T[:,3];ek=k in den;e.append((k,np.median(np.linalg.norm(c.img_from_cam(X)-h['uv'],axis=1))))
    a=np.array([x for _,x in e]);return f'bağ noktası sapması px (2560) ortanca {np.median(a):.2f} %90 {np.percentile(a,90):.2f} en çok {a.max():.2f} {e[int(a.argmax())][0]}'
say('ara değerle:',olc(r,kul));den and say('AYRILAN:',olc(r,sorted(den)))
for tur in range(2):
    r=kur(r,f'uc{tur}');r=pycolmap.Reconstruction(r) if False else r;ob=pycolmap.ObservationManager(r);say('atılan gözlem',ob.filter_all_points3D(6. if tur==0 else 4.,1.5),'hata px',round(r.compute_mean_reprojection_error(),2));c=pycolmap.BundleAdjustmentConfig();yb=[]
    for i in r.images.values():
        c.add_image(i.image_id)
        if i.name.startswith('eski/'): c.set_constant_rig_from_world_pose(i.frame_id)
    for q in r.cameras: c.set_constant_cam_intrinsics(q)
    I={(i.name.split('/')[0],int(i.name.split('/')[1][:6])):i for i in r.images.values() if not i.name.startswith('eski/')}
    for k in kul:   # sabit bağ noktaları: aynı gözlem iki kez yazılır (tek gözlemli nokta kabul edilmiyor)
        i=I[k];h=bag[k];n0=BAS[k]
        for j,X in enumerate(h['X'][:200]): t=pycolmap.Track([pycolmap.TrackElement(i.image_id,n0+2*j),pycolmap.TrackElement(i.image_id,n0+2*j+1)]);p=r.add_point3D(X,t,np.zeros(3,np.uint8));c.add_constant_point(p);yb.append(p)
    bo=pycolmap.BundleAdjustmentOptions();bo.refine_focal_length=bo.refine_principal_point=bo.refine_extra_params=False;bo.print_summary=False;bo.ceres.loss_function_type=pycolmap.LossFunctionType.CAUCHY;bo.ceres.loss_function_scale=1.5;s=bo.ceres.solver_options;s.max_num_iterations=12;s.num_threads=4;s.function_tolerance=1e-4;s.linear_solver_type=type(s.linear_solver_type).ITERATIVE_SCHUR;s.preconditioner_type=type(s.preconditioner_type).SCHUR_JACOBI;bo.ceres.auto_select_solver_type=False;s.max_linear_solver_iterations=60
    x=pycolmap.create_default_bundle_adjuster(bo,c,r).solve();say('ince ayar',tur+1,getattr(x,'termination_type','?'));say('sonra:',olc(r,kul));den and say('AYRILAN:',olc(r,sorted(den)))
    for p in yb:
        if r.exists_point3D(p): r.delete_point3D(p)
n=pycolmap.ObservationManager(r).filter_all_points3D(3.,1.5);say('son: atılan',n,'nokta',r.num_points3D(),'hata px',round(r.compute_mean_reprojection_error(),2))
say('eski kare kayması cm',round(max(np.linalg.norm(i.projection_center()-E0[i.name]) for i in r.images.values() if i.name.startswith('eski/'))*G*100,4))
I={(i.name.split('/')[0],int(i.name.split('/')[1][:6])):i for i in r.images.values() if not i.name.startswith('eski/')};u=np.array([np.linalg.norm(I[k].projection_center()-on[k])*G*100 for k in I]);say('ince ayarın eklediği hareket cm ortanca',u.round(1).__class__(0) if not len(u) else round(float(np.median(u)),2),'en çok',round(float(u.max()),1))
(C/'son_ham').mkdir(exist_ok=True);r.write(str(C/'son_ham'));say('YAZILDI')
