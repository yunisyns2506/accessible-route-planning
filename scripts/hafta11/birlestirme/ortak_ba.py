"""Videoların kendi 3B noktalarını koruyup, videolar arası eşleşmelerin gösterdiği aynı noktaları birleştirir ve hepsini birlikte düzeltir.
python3 ortak_ba.py   (girdi: ortak/s0 pozları, ortak.db eşleşmeleri; çıktı: ortak/b1, b2, b3 ve ortak/son)"""
import sys;sys.argv=['ortak_ba.py']
exec(open('/content/ortak_sfm.py').read().split("{'hazir':hazir")[0])
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components
MAXI=2147483647
def capraz():
    con=sqlite3.connect(DB);ad={n:i for i,n in con.execute('select image_id,name from images')};L=[]
    for l in open(W/'cift.txt'):
        a,b=l.split();a,b=sorted((ad[a],ad[b]));q=con.execute('select rows,cols,data from two_view_geometries where pair_id=?',(a*MAXI+b,)).fetchone()
        if q and q[0]>=20: L.append((a,b,np.frombuffer(q[2],np.uint32).reshape(q[0],q[1])))
    con.close();return L
def kur0():
    r=pycolmap.Reconstruction(str(W/'s0'));ad={im.name:i for i,im in r.images.items()};mer=K.merkezler(r);n=0
    for a in V:
        q=enb(a);m=K.merkezler(q);k=sorted(m);T=K.umeyama_t(np.array([m[x] for x in k]),np.array([mer[a+'/'+x] for x in k]));yid={i:ad[a+'/'+im.name] for i,im in q.images.items() if im.has_pose}
        for p in q.points3D.values():
            t=pycolmap.Track()
            for e in p.track.elements: t.add_element(yid[e.image_id],e.point2D_idx)
            r.add_point3D(K.uy(T,p.xyz),t,p.color);n+=1
        say(a,'nokta eklendi, toplam',n)
    return r
def birlestir(r,L,esik,oy=2):
    P={i:np.array([p.point3D_id if p.has_point3D() else 0 for p in im.points2D],np.int64) for i,im in r.images.items() if im.has_pose};vi={i:V.index(im.name.split('/')[0]) for i,im in r.images.items()}
    ids=np.array(sorted(r.points3D));X=np.array([r.points3D[i].xyz for i in ids]);vm=np.zeros(len(ids),int)   # noktanın videoları (bit)
    for i,q in P.items(): u=np.unique(q[q>0]);vm[np.searchsorted(ids,u)]|=1<<vi[i]
    A=[]
    for a,b,M in L:
        x,y=P[a][M[:,0]],P[b][M[:,1]];k=(x>0)&(y>0)&(x!=y);A.append(np.c_[x[k],y[k]])
    A=np.searchsorted(ids,np.concatenate(A));A.sort(1);u,c=np.unique(A,axis=0,return_counts=True);d=np.linalg.norm(X[u[:,0]]-X[u[:,1]],axis=1);k=(c>=oy)&(d<esik)&((vm[u[:,0]]&vm[u[:,1]])==0);say('ortak nokta adayı',len(u),'uygun',int(k.sum()),'ortanca uzaklık cm',round(float(np.median(d[c>=oy]))*100,1));u,c=u[k],c[k]
    n=len(ids);en=np.zeros(n,int);np.maximum.at(en,u[:,0],c);np.maximum.at(en,u[:,1],c);k=(c==en[u[:,0]])|(c==en[u[:,1]]);u,c=u[k],c[k];o=np.argsort(-c,kind='stable')
    kok=np.arange(n);m=vm.copy()
    def bul(i):
        while kok[i]!=i: kok[i]=kok[kok[i]];i=kok[i]
        return i
    for i,j in u[o]:   # en çok oy alandan başla; aynı videodan iki ayrı nokta birleştirilmez
        i,j=bul(i),bul(j)
        if i!=j and not m[i]&m[j]: kok[j]=i;m[i]|=m[j]
    s=0;yeni={}
    for i in np.flatnonzero(kok!=np.arange(n)): 
        k=bul(i);yeni[k]=r.merge_points3D(yeni.get(k,int(ids[k])),int(ids[i]));s+=1
    say('birleştirilen',s)
def duzelt(r,kayip,ol,it,ad):
    t=time.time();o=pycolmap.BundleAdjustmentOptions();c=o.ceres;c.loss_function_type=getattr(pycolmap.LossFunctionType,kayip);c.loss_function_scale=ol;c.max_num_images_direct_sparse_cpu_solver=5000;c.solver_options.max_num_iterations=it;o.print_summary=True
    pycolmap.bundle_adjustment(r,o);(W/ad).mkdir(exist_ok=True);r.update_point_3d_errors();r.write(str(W/ad));say(ad,kayip,f'{(time.time()-t)/60:.1f} dk');bak(ad)
def suz(r,px): m=pycolmap.ObservationManager(r);say('elenen gözlem',m.filter_all_points3D(px,1.0),'eşik',px)
L=capraz();say('çapraz çift',len(L));r=kur0();birlestir(r,L,.5);duzelt(r,'SOFT_L1',2.,15,'b1');suz(r,12);birlestir(r,L,.12);duzelt(r,'SOFT_L1',1.,15,'b2');suz(r,4);birlestir(r,L,.06);duzelt(r,'CAUCHY',1.,25,'b3')
(W/'son').unlink(missing_ok=True);(W/'son').symlink_to(W/'b3');say('BİTTİ ortak düzeltme')
