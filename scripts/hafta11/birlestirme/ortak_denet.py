"""Ortak hizalamanın bağımsız denetimi: videolar arası bütün eşleşmelerin epipolar hatası (piksel, 1920 genişlik), önce (s0) ve sonra. python3 ortak_denet.py b3"""
import sys;H=sys.argv[1:] or ['b3'];sys.argv=['ortak_denet.py']+H
exec(open('/content/ortak_sfm.py').read().split("{'hazir':hazir")[0])
rng=np.random.default_rng(0);C_=[l.split() for l in open(W/'cift.txt')];con=sqlite3.connect(DB);ad={n:i for i,n in con.execute('select image_id,name from images')};G={}
for a,b in C_: G.setdefault((a.split('/')[0],b.split('/')[0]),[]).append((a,b))
S={k:[v[i] for i in rng.choice(len(v),min(len(v),150),False)] for k,v in G.items()};KP={}
def kp(i):
    if i not in KP: r,c,d=con.execute('select rows,cols,data from keypoints where image_id=?',(i,)).fetchone();KP[i]=np.frombuffer(d,np.float32).reshape(r,c)[:,:2].astype(float)
    return KP[i]
for h in ['s0']+sys.argv[1:]:
    r=pycolmap.Reconstruction(str(W/h));I={im.name:im for im in r.images.values()};print('==',h,flush=True)
    for k,v in S.items():
        E=[];kotu=0
        for a,b in v:
            i,j=sorted((ad[a],ad[b]));q=con.execute('select rows,cols,data from two_view_geometries where pair_id=?',(i*2147483647+j,)).fetchone()
            if not q or q[0]<20: continue
            M=np.frombuffer(q[2],np.uint32).reshape(q[0],q[1]);A,B_=r.images[i],r.images[j];x=np.c_[r.cameras[A.camera_id].cam_from_img(kp(i)[M[:,0]]),np.ones(len(M))];y=np.c_[r.cameras[B_.camera_id].cam_from_img(kp(j)[M[:,1]]),np.ones(len(M))]
            T=(B_.cam_from_world()*A.cam_from_world().inverse()).matrix();R,t=T[:,:3],T[:,3];t=t/np.linalg.norm(t);Es=np.array([[0,-t[2],t[1]],[t[2],0,-t[0]],[-t[1],t[0],0]])@R;l=x@Es.T;m=y@Es;e=np.abs((y*l).sum(1))/np.sqrt((l[:,:2]**2).sum(1)+(m[:,:2]**2).sum(1))*r.cameras[A.camera_id].focal_length_x
            E.append(np.median(e))
        E=np.array(E);print(k,'çift',len(E),'ortanca px',E.round(1).tolist() and np.percentile(E,[50,90]).round(2).tolist(),'5 px üstü çift %',round(float((E>5).mean()*100),1),flush=True)
