"""Yeni kareleri, eski karelerin bilinen yerleri SABİT kalarak modele ekler:
python ekle.py <özellik klasörü> <eşleme.bin[,eşleme2.bin]> <ortak model> <çıktı klasörü>
Görüntü adları: eski/<ortaktaki ad, / yerine ~> ve <h1_25|d4_25>/NNNNNN  (uzantısız)."""
import json,struct,sys,time
from pathlib import Path
import numpy as np,pycolmap
OZ,OR,C=Path(sys.argv[1]),Path(sys.argv[3]),Path(sys.argv[4]);ES=[Path(q) for q in sys.argv[2].split(',')];C.mkdir(parents=True,exist_ok=True);DB=C/'db.db';t0=time.time();say=lambda *a:print(f'[{time.time()-t0:5.0f}]',*a,flush=True)
def esleme(p):
    b=p.read_bytes();assert b[:4]==b'VKMT';o=8;n,=struct.unpack_from('<I',b,o);o+=4;I=[]
    for _ in range(n): L,=struct.unpack_from('<I',b,o);I.append(b[o+4:o+4+L].decode());o+=8+L
    m,=struct.unpack_from('<I',b,o);o+=4;E=[]
    for _ in range(m): i,j,c,k=struct.unpack_from('<IIiI',b,o);o+=16;E.append((i,j,np.frombuffer(b,'<u4',2*k,o).reshape(-1,2)));o+=8*k
    return I,E
def nokta(p):
    b=p.read_bytes()[:]; _,w,h,n,d,ty=struct.unpack_from('<IiiIII',b,4);return w,h,np.frombuffer(b,'<f4',4*n,28).reshape(-1,4)[:,:2]
o=pycolmap.Reconstruction(str(OR));G={i.name.replace('/','~'):i for i in o.images.values() if i.has_pose};ad=[];E={}
for q in ES:   # birden çok eşleme dosyası adla birleştirilir; aynı çift varsa çok eşleşmeli olan kalır
    I,L=esleme(q);ad+=[a for a in I if a not in set(ad)];yr={a:k for k,a in enumerate(ad)}
    for i,j,m in L:
        i,j=yr[I[i]],yr[I[j]]
        if i>j: i,j,m=j,i,m[:,::-1]
        if (i,j) not in E or len(E[i,j])<len(m): E[i,j]=m
E=[(i,j,m) for (i,j),m in sorted(E.items())];say('görüntü',len(ad),'çift',len(E))
FILT=None
if len(sys.argv)>5:   # ikinci tur: katlanan parçalar düzeltilir, yanlış yer eşleşmeleri atılır (gelistirme/parcalar.py)
    sys.path.insert(0,str(Path(__file__).parent/'gelistirme'));import parcalar as Q
    r0,_,par=Q.yukle();yer={};once={}
    for i in r0.images.values():
        a=i.name[:-4]
        if not i.has_pose: continue
        k=None if a.startswith('eski/') else Q.bul(par,a);R,t=(np.eye(3),np.zeros(3)) if a.startswith('eski/') else par[k][3] or (None,None);kip=1 if a.startswith('eski/') else par[k][4]
        if R is None: yer[a]=(None,0,k);continue
        X=np.full((len(i.points2D),3),np.nan)
        for q,u in enumerate(i.points2D):
            if u.has_point3D(): X[q]=R@r0.points3D[u.point3D_id].xyz+t
        yer[a]=(X,kip,k);W=i.cam_from_world().inverse();once[a]=(R@W.rotation.matrix(),R@W.translation+t)
    KE=set();DK=[0]*6
    if len(sys.argv)>6: I,L=esleme(Path(sys.argv[6]));KE={tuple(sorted((I[i],I[j]))) for i,j,_ in L}
    def FILT(a,b,m):
        va,vb=a.split('/')[0],b.split('/')[0]
        if va==vb!='eski' and abs(int(a.split('/')[1])-int(b.split('/')[1]))<=60: DK[0]+=1;return True   # 2 sn içindeki kareler gerçekten komşu
        A,B=yer.get(a),yer.get(b)
        if A is None or B is None or A[0] is None or B[0] is None: DK[1]+=1;return False
        u=np.linalg.norm(A[0][m[:,0]]-B[0][m[:,1]],axis=1);u=u[np.isfinite(u)]
        if va==vb!='eski' and A[2]==B[2] and (len(u)<8 or np.median(u)<2): DK[2]+=1;return True    # aynı parça kendi içinde tutarlı
        if len(u)>=8: g=np.median(u)<2.;DK[3 if g else 4]+=1;return bool(g)
        if tuple(sorted((a,b))) in KE and np.linalg.norm(once[a][1]-once[b][1])<14: DK[5]+=1;return True   # yalnız kendi kolundaki karelerle yapılan eşleme
        DK[4]+=1;return False
if DB.exists(): DB.rename(C/f'db.eski.{int(time.time())}.db')
def eski(a):
    for s in ('.jpg',''):
        if a.startswith('eski/') and a[5:]+s in G: return G[a[5:]+s]
gr={a:('eski' if a.startswith('eski/') else a.split('/')[0]) for a in ad};KP={};no={};H={}
with pycolmap.Database.open(str(DB)) as d:
    cam={}
    for k in sorted(set(gr.values())):
        w,h,_=nokta(OZ/(next(a for a in ad if gr[a]==k)+'.bin'));kay=o.cameras[next(iter({eski(a).camera_id for a in ad if gr[a]=='eski'}))];q=pycolmap.Camera(kay.todict());q.rescale(w,h);c=pycolmap.Camera(model='OPENCV',width=w,height=h,params=q.params);c.has_prior_focal_length=True;c.camera_id=d.write_camera(c);cam[k]=c
        d.write_rig(pycolmap.Rig(rig_id=c.camera_id,ref_sensor_id=c.sensor_id),use_rig_id=True) if False else None
    rig={}
    for k,c in cam.items():
        r=pycolmap.Rig();r.add_ref_sensor(c.sensor_id);r.rig_id=d.write_rig(r);rig[k]=r
    for a in ad:
        k=gr[a];im=pycolmap.Image(name=a+'.jpg',camera_id=cam[k].camera_id);im.image_id=d.write_image(im);no[a]=im.image_id
        f=pycolmap.Frame();f.rig_id=rig[k].rig_id;f.add_data_id(pycolmap.data_t(cam[k].sensor_id,im.image_id));d.write_frame(f);KP[a]=nokta(OZ/(a+'.bin'))[2].astype(np.float32);d.write_keypoints(im.image_id,KP[a])
        if k=='eski': H[a]=eski(a).cam_from_world()
    # eski-eski çiftler bilinen yerlerle denetlenir: benzeyen ama başka yerdeki koridorların eşleşmesi atılır
    at=[0,0];nm=lambda a:np.c_[cam[gr[a]].cam_from_img(KP[a].astype(float)),np.ones(len(KP[a]))];N={a:nm(a) for a in ad};fo=cam['eski'].params[0];cik=0
    for i,j,m in E:
        a,b=ad[i],ad[j]
        if FILT and not (a in H and b in H) and not FILT(a,b,m): continue
        if a in H and b in H:
            T=H[b]*H[a].inverse();t=T.translation;R=T.rotation.matrix();Es=np.array([[0,-t[2],t[1]],[t[2],0,-t[0]],[-t[1],t[0],0]])@R;x,y=N[a][m[:,0]],N[b][m[:,1]];l=x@Es.T;l2=y@Es;h=np.abs((y*l).sum(1))/np.sqrt(l[:,0]**2+l[:,1]**2+l2[:,0]**2+l2[:,1]**2)*fo;iyi=h<4
            if iyi.mean()<.5 or iyi.sum()<15: at[0]+=1;continue
            m=m[iyi]
        g=pycolmap.TwoViewGeometry();g.config=pycolmap.TwoViewGeometryConfiguration.CALIBRATED;g.inlier_matches=m.astype(np.uint32);d.write_two_view_geometry(no[a],no[b],g);d.write_matches(no[a],no[b],m.astype(np.uint32));cik+=1
if FILT: say('eleme: komşu kare',DK[0],'yeri bilinmeyen atılan',DK[1],'aynı parça',DK[2],'yeri tutan',DK[3],'yeri tutmayan atılan',DK[4],'kol eşlemesi',DK[5])
say('yazılan çift',cik,'yeri tutmadığı için atılan eski-eski çift',at[0])
with pycolmap.Database.open(str(DB)) as d: ch=pycolmap.DatabaseCache.create(d,pycolmap.DatabaseCacheOptions())
r=pycolmap.Reconstruction();r.load(ch)
yok=[a for a in H if no[a] not in r.images];H={a:p for a,p in H.items() if a not in set(yok)};say('hiç eşleşmediği için dışarıda kalan eski kare',len(yok),yok[:5])
for a,p in H.items(): im=r.images[no[a]];r.frames[im.frame_id].set_cam_from_world(im.camera_id,p);r.register_frame(im.frame_id)
if FILT:
    n=0
    for a,(w,X) in once.items():
        if a in H or yer[a][1]!=1 or no[a] not in r.images: continue
        im=r.images[no[a]];r.frames[im.frame_id].set_cam_from_world(im.camera_id,pycolmap.Rigid3d(pycolmap.Rotation3d(w),X).inverse());r.register_frame(im.frame_id);n+=1
    say('doğru yerde olduğu için hazır verilen yeni kare',n)
(C/'s0').mkdir(exist_ok=True);r.write(str(C/'s0'));say('sabit eski kare',r.num_reg_images())
p=pycolmap.IncrementalPipelineOptions();p.ba_refine_principal_point=False;p.fix_existing_frames=True;p.multiple_models=False;p.num_threads=4;p.extract_colors=False;p.ba_global_max_num_iterations=20;p.ba_global_max_refinements=2;p.ba_global_frames_ratio=1.15;p.ba_global_points_ratio=1.15
if FILT: p.ba_global_frames_ratio=p.ba_global_points_ratio=1.3
r=pycolmap.triangulate_points(r,str(DB),'.',str(C/'s0'),clear_points=True,options=p,refine_intrinsics=False);say('eskilerle nokta',r.num_points3D(),'hata px',round(r.compute_mean_reprojection_error(),2))
(C/'s1').mkdir(exist_ok=True);r.write(str(C/'s1'));(C/'harita').mkdir(exist_ok=True);R=pycolmap.incremental_mapping(str(DB),'.',str(C/'harita'),options=p,input_path=str(C/'s1'));r=max(R.values(),key=lambda q:q.num_reg_images());say('eklendi: kayıtlı kare',r.num_reg_images(),'/',len(ad),'nokta',r.num_points3D(),'hata px',round(r.compute_mean_reprojection_error(),2))
if FILT:   # son ince ayar: eski kareler sabit, bütün yeni kareler serbest
    for tur in range(2):
        c=pycolmap.BundleAdjustmentConfig()
        for i in r.images.values():
            if i.has_pose:
                c.add_image(i.image_id)
                if i.name[:-4] in H: c.set_constant_rig_from_world_pose(i.frame_id)
        for q in r.cameras: c.set_constant_cam_intrinsics(q)
        bo=pycolmap.BundleAdjustmentOptions();bo.refine_focal_length=False;bo.refine_principal_point=False;bo.refine_extra_params=False;x=pycolmap.create_default_bundle_adjuster(bo,c,r).solve()
        n=pycolmap.ObservationManager(r).filter_all_points3D(3.,1.5);say('ince ayar',tur+1,'atılan gözlem',n,'hata px',round(r.compute_mean_reprojection_error(),2))
e=[np.linalg.norm(i.projection_center()-H[i.name[:-4]].inverse().translation) for i in r.images.values() if i.has_pose and i.name[:-4] in H];say('eski kare kayması en çok cm',round(max(e)*100,3))
(C/'son_ham').mkdir(exist_ok=True);r.write(str(C/'son_ham'))
for k in sorted(set(gr.values())): n=sorted(i.name[:-4] for i in r.images.values() if i.has_pose and gr[i.name[:-4]]==k);say(k,'kayıtlı',len(n),'/',sum(v==k for v in gr.values()),'kayıtsız örnek',[a for a in ad if gr[a]==k and a not in set(n)][:12])
