"""Bütün yeni videoları tek çerçevede hizalar. python3 ortak_sfm.py hazir|esle|kur|ba|denet
hazir: veritabanlarını birleştirir, ortak 3B hücre gören ve yakın yöne bakan kare çiftlerini seçer (işlemci)
esle : seçilen çiftleri LoMa ile eşler (ekran kartı)
kur  : videolar arası 3B-3B çiftlerle her videonun yerini ince ayarlar, bilinen pozlardan üçgenler
ba   : genel düzeltme -> sıkı eşikle yeniden üçgenleme -> genel düzeltme
Çerçeve: Unity metre, z ters (sağ el). Benzer koridorlar karışmaz: çiftler yalnız zaten yerleşmiş konumlardan seçilir."""
import json,os,shutil,site,sqlite3,subprocess,sys,time
from pathlib import Path
if os.environ.get('KAT_LD')!='1':
    l=[str(d/'lib') for s in site.getsitepackages() if (Path(s)/'nvidia').is_dir() for d in sorted((Path(s)/'nvidia').iterdir()) if (d/'lib').is_dir()];os.environ.update(KAT_LD='1',LD_LIBRARY_PATH=':'.join(l+['/content/colmap/lib','/usr/local/cuda-12.8/lib64',os.environ.get('LD_LIBRARY_PATH','')]));os.execv(sys.executable,[sys.executable,'-u',*sys.argv])
import numpy as np,pycolmap
Y=Path('/content/drive/MyDrive/Hafta 11 Çalışmaları');sys.path.insert(0,str(Y/'betikler'))
import kat_kayit as K
C=Path('/content/cekim');W=Path('/content/ortak');W.mkdir(exist_ok=True);DB=W/'ortak.db';DZ=np.diag([1,1,-1.])
V=['halka1','halka2','d1_koridor','d2_koridor','d3_uc2']
say=lambda *a:print(time.strftime('%H:%M:%S'),*a,flush=True)
def kos(*a):
    t=time.time();lg=W/f'{a[0]}.log'
    with open(lg,'w') as f: rc=subprocess.call(['/content/colmap/bin/colmap',*map(str,a)],stdout=f,stderr=subprocess.STDOUT)
    if rc: say(lg.read_text(errors='replace')[-1500:]);raise SystemExit(f'HATA {a[0]}')
    say(a[0],f'{(time.time()-t)/60:.1f} dk')
enb=lambda a:max((pycolmap.Reconstruction(str(p.parent)) for p in (C/a/'sfm/sparse_video').rglob('images.bin')),key=lambda r:r.num_reg_images())
def yer(a):
    j=json.loads((Y/'cekim'/a/'yerlesim.json').read_text())['sfm_unity'];T=(j['g'],DZ@np.array(j['Q']),DZ@np.array(j['d']))
    assert np.linalg.det(T[1])>0,a;return T
def hazir():
    if not (W/'db.ok').exists():
        for p in W.glob('*.db*'): p.unlink()
        for a in V:
            shutil.copy(C/a/'sfm/video.db',W/f'{a}.db');c=sqlite3.connect(W/f'{a}.db');c.execute("update images set name=?||name",(a+'/',));c.commit();c.execute('pragma wal_checkpoint(truncate)');c.close()
        o=W/f'{V[0]}.db'
        for a in V[1:]:
            h=W/f'bir_{a}.db';kos('database_merger','--database_path1',o,'--database_path2',W/f'{a}.db','--merged_database_path',h);o=h
        o.rename(DB);(W/'db.ok').touch()
        for a in V: (W/f'{a}.db').unlink(missing_ok=True)
        for p in W.glob('bir_*.db'): p.unlink()
    import scipy.sparse as sp
    ad=[];vid=[];F=[];G=[];S=[]
    for k,a in enumerate(V):
        r=enb(a);T=yer(a);P={i:K.uy(T,p.xyz) for i,p in r.points3D.items() if p.error<2 and p.track.length()>=3}
        for im in sorted((i for i in r.images.values() if i.has_pose),key=lambda i:i.name):
            q=[P[p.point3D_id] for p in im.points2D if p.has_point3D() and p.point3D_id in P]
            if len(q)<50: continue
            i=len(ad);ad.append(a+'/'+im.name);vid.append(k);F.append(T[1]@im.cam_from_world().rotation.matrix()[2]);u=np.unique(np.floor(np.array(q)/.5).astype(int),axis=0);S+=[i]*len(u);G.append(u)
        say(a,r.num_reg_images(),'kare',len(P),'nokta')
    _,g=np.unique(np.concatenate(G),axis=0,return_inverse=True);M=sp.csr_matrix((np.ones(len(S),np.float32),(S,g.ravel())),(len(ad),g.max()+1));n=np.asarray(M.sum(1)).ravel();vid=np.array(vid);F=np.array(F);O=(M@M.T).toarray();say('hücre',M.shape)
    O=O/np.minimum(n[:,None],n[None])*((F@F.T)>np.cos(np.radians(65)));c=set();say_={}
    for i in range(len(ad)):
        for k in range(len(V)):
            if k==vid[i]: continue
            j=np.flatnonzero(vid==k);o=O[i,j];s=j[np.argsort(-o)]
            sec=[]   # komşu kareler neredeyse aynı: seçilenler birbirinden en az 3 kare uzak
            for q in s[:40]:
                if O[i,q]<.12 or len(sec)>=5: break
                if all(abs(q-z)>=3 for z in sec): sec.append(q)
            for q in sec: c.add((min(i,q),max(i,q)))
    for i,j in c: say_[(V[vid[i]],V[vid[j]])]=say_.get((V[vid[i]],V[vid[j]]),0)+1
    (W/'cift.txt').write_text('\n'.join(f'{ad[i]} {ad[j]}' for i,j in sorted(c))+'\n');say('çift',len(c),say_)
def esle(): kos('matches_importer','--database_path',DB,'--match_list_path',W/'cift.txt','--match_type','pairs','--FeatureMatching.type','LOMA_B')
def kur():
    R={a:enb(a) for a in V};T={a:yer(a) for a in V}
    for a in V:
        for im in R[a].images.values(): im.name=a+'/'+im.name
    B=[]
    for i,a in enumerate(V):
        for b in V[i+1:]:
            c=K.ciftleri_oku(DB,R[a],R[b],T[b]);ok=[]
            for x,y,p,q in c:
                p=K.uy(T[a],p);e=np.linalg.norm(p-q,axis=1);m=e<.5
                if m.sum()>=12: ok.append((p[m],q[m]))
            if ok: P=np.concatenate([o[0] for o in ok]);Q=np.concatenate([o[1] for o in ok]);B.append((a,b,P,Q));say(a,b,'çift',len(ok),'/',len(c),'nokta',len(P),'ortanca fark cm',round(float(np.median(np.linalg.norm(P-Q,axis=1)))*100,1))
    D={a:(1.,np.eye(3),np.zeros(3)) for a in V};rng=np.random.default_rng(0)
    for t in range(60):   # sırayla: her videoyu ötekilerin o anki yerine oturt; halka1 sabit
        for a in V[1:]:
            X=[];Z=[]
            for x,y,P,Q in B:
                if a not in(x,y): continue
                s=rng.choice(len(P),min(len(P),20000),replace=False);P,Q=P[s],Q[s]
                if a==x: X.append(P);Z.append(K.uy(D[y],Q))
                else: X.append(Q);Z.append(K.uy(D[x],P))
            if not X: continue
            X=np.concatenate(X);Z=np.concatenate(Z);e=np.linalg.norm(K.uy(D[a],X)-Z,axis=1);m=e<max(.03,3*np.median(e));D[a]=K.umeyama_t(X[m],Z[m])
    for x,y,P,Q in B: say('ince ayar sonrası',x,y,'ortanca cm',round(float(np.median(np.linalg.norm(K.uy(D[x],P)-K.uy(D[y],Q),axis=1)))*100,1))
    H={}
    for a in V:
        s,Ro,t=D[a];g,Q,d=T[a];N=(s*g,Ro@Q,s*Ro@d+t);R[a].transform(pycolmap.Sim3d(N[0],pycolmap.Rotation3d(N[1]),N[2]))
        for im in R[a].images.values():
            if im.has_pose: H[im.name]=(im.cam_from_world(),R[a].cameras[im.camera_id].params)
    with pycolmap.Database.open(str(DB)) as d: ch=pycolmap.DatabaseCache.create(d,pycolmap.DatabaseCacheOptions())
    r=pycolmap.Reconstruction();r.load(ch);n=0
    for im in list(r.images.values()):
        if im.name not in H: continue
        p,k=H[im.name];r.cameras[im.camera_id].params=k;f=r.frames[im.frame_id];f.set_cam_from_world(im.camera_id,p);r.register_frame(im.frame_id);n+=1
    (W/'s0').mkdir(exist_ok=True);r.write(str(W/'s0'));say('kayıtlı',n,'/',len(H))
def ucgen(a,b,px):
    (W/b).mkdir(exist_ok=True);kos('point_triangulator','--database_path',DB,'--image_path',C,'--input_path',W/a,'--output_path',W/b,'--clear_points','1','--Mapper.tri_complete_max_transitivity',1,'--Mapper.tri_re_max_trials',0,'--Mapper.ba_global_max_refinements',1,'--Mapper.ba_global_max_num_iterations',10,'--Mapper.tri_merge_max_reproj_error',px,'--Mapper.tri_complete_max_reproj_error',px,'--Mapper.filter_max_reproj_error',px,'--Mapper.tri_continue_max_angle_error',2 if px<=4 else 4,'--Mapper.tri_create_max_angle_error',2 if px<=4 else 4);bak(b)
def bak(b):
    r=pycolmap.Reconstruction(str(W/b));v={i:im.name.split('/')[0] for i,im in r.images.items()};n=0;e=[];f=[];s={}
    for p in r.points3D.values():
        q={v[t.image_id] for t in p.track.elements}
        if len(q)>1:
            n+=1;e.append(p.error)
            for a in q: s[a]=s.get(a,0)+1
        else: f.append(p.error)
    say(b,'kare',r.num_reg_images(),'nokta',len(r.points3D),'ortak nokta',n,'hata px ortak/tek',round(float(np.median(e)),2) if e else None,round(float(np.median(f)),2),s);return r
def ba():
    # videolar başta birbirine göre 5-20 cm kayık: eşik her turda sıkılaşır, dayanıklı kayıp yanlış eşleşmenin çekmesini önler
    ucgen('s0','s1',40)
    for k,(px,kayip,ol,it) in enumerate([(10,'SOFT_L1',2,25),(4,'SOFT_L1',1,25),(0,'CAUCHY',1,40)]):
        t=time.time();b=f'b{k+1}';r=pycolmap.Reconstruction(str(W/f's{k+1}'));o=pycolmap.BundleAdjustmentOptions();c=o.ceres;c.loss_function_type=getattr(pycolmap.LossFunctionType,kayip);c.loss_function_scale=ol;c.max_num_images_direct_sparse_cpu_solver=5000;c.solver_options.max_num_iterations=it
        o.print_summary=True;pycolmap.bundle_adjustment(r,o);(W/b).mkdir(exist_ok=True);r.write(str(W/b));say(b,kayip,f'{(time.time()-t)/60:.1f} dk');bak(b)
        if px: ucgen(b,f's{k+2}',px)
    (W/'son').unlink(missing_ok=True);(W/'son').symlink_to(W/b)
{'hazir':hazir,'esle':esle,'kur':kur,'ba':ba}[sys.argv[1]]();say('BİTTİ',sys.argv[1])
