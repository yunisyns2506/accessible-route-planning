"""Yeni çekimi eski modelin çerçevesine yerleştirir.
Ortak SfM kurmaz: iki tarafın SfM'i ayrı durur, aralarındaki her eşleşen fotoğraf çifti kendi 3B-3B dönüşümünü önerir, öneriler kümelenir.
Birbirine benzeyen koridorlar (D3/D4) AYRI küme olarak ortaya çıkar; yanlış küme, kameraları bilinen bir sınıfın içine düşürdüğü için elenir."""
import sqlite3
import numpy as np
from matplotlib.path import Path as Pt
MAXID=2147483647
def umeyama_t(x,y):
    mx,my=x.mean(0),y.mean(0);X,Y=x-mx,y-my;U,D,V=np.linalg.svd(Y.T@X/len(x));F=np.eye(3);F[2,2]=np.sign(np.linalg.det(U@V));R=U@F@V
    v=(X**2).sum(1).mean()
    if v<1e-12: return None
    s=np.trace(np.diag(D)@F)/v;return s,R,my-s*R@mx
def uy(T,X): return T[0]*X@T[1].T+T[2]
def cift_oner(x,y,esik,rng,n=300,enaz=12):
    if len(x)<enaz: return None
    en=None
    for _ in range(n):
        i=rng.choice(len(x),3,replace=False);T=umeyama_t(x[i],y[i])
        if T is None or not .02<T[0]<50: continue
        m=np.linalg.norm(uy(T,x)-y,axis=1)<esik
        if en is None or m.sum()>en.sum(): en=m
    if en is None or en.sum()<enaz: return None
    T=umeyama_t(x[en],y[en]);return T,en
def kumele(ciftler,esik=.25,enaz_cift=4,en_cok=5,say=print):
    """ciftler: [(yeni_ad, eski_ad, x, y)] (y metre). Dönüş: adaylar, destek sırasıyla."""
    rng=np.random.default_rng(0);on=[]
    if len(ciftler)>1200: ciftler=[ciftler[i] for i in sorted(rng.choice(len(ciftler),1200,replace=False))]   # rastgele: kümelerin oranı korunur
    ciftler=[(a,b,x[:300],y[:300]) for a,b,x,y in ciftler]
    for k,(a,b,x,y) in enumerate(ciftler):
        r=cift_oner(x,y,esik/2,rng)
        if r: on.append((k,r[0],int(r[1].sum())))
    say(f'{len(ciftler)} çiftten {len(on)} öneri');kalan={k for k,_,_ in on};aday=[]
    def destek(T,K): return [k for k in K if (np.linalg.norm(uy(T,ciftler[k][2])-ciftler[k][3],axis=1)<esik).mean()>.5]
    while kalan and len(aday)<en_cok:
        en=(None,[])
        for k,T,_ in sorted([o for o in on if o[0] in kalan],key=lambda o:-o[2])[:150]:
            d=destek(T,kalan)
            if len(d)>len(en[1]): en=(T,d)
        T,d=en
        if len(d)<enaz_cift: break
        for _ in range(6):
            X=np.concatenate([ciftler[k][2] for k in d]);Y=np.concatenate([ciftler[k][3] for k in d]);e=np.linalg.norm(uy(T,X)-Y,axis=1);m=e<max(.05,min(esik,3*np.median(e)))
            T=umeyama_t(X[m],Y[m]);d=destek(T,kalan)
            if not d: break
        if len(d)<enaz_cift: break
        X=np.concatenate([ciftler[k][2] for k in d]);Y=np.concatenate([ciftler[k][3] for k in d]);e=np.linalg.norm(uy(T,X)-Y,axis=1);m=e<esik
        aday.append(dict(T=T,cift=len(d),yeni=len({ciftler[k][0] for k in d}),eski=len({ciftler[k][1] for k in d}),nokta=int(m.sum()),hata_cm=round(float(np.median(e[m]))*100,2),
                         yayilim_m=round(float(np.linalg.norm(np.percentile(Y[m],95,0)-np.percentile(Y[m],5,0))),1),ciftler=d));kalan-=set(d)
    return aday
def sec(aday,C,zemin_yuk=(.6,2.2),yasak=(),say=print):
    """C: yeni kamera merkezleri (kendi çerçevesi). yasak: eski sınıf çokgenleri (metre, xz). Yanlış kümeyi eler."""
    for a in aday:
        Y=uy(a['T'],C);a['yasakta']=round(float(np.any([Pt(p).contains_points(Y[:,[0,2]]) for p in yasak],0).mean()),3) if len(yasak) else 0.
        a['yukseklik_m']=round(float(np.median(Y[:,1])),2);rakip=max([b['cift'] for b in aday if b is not a] or [0]);a['uygun']=bool(a['yasakta']<.2 and (a['hata_cm']<4 or a['hata_cm']<5 and a['cift']>=100 and a['cift']>=10*rakip) and a['yayilim_m']>=3 and zemin_yuk[0]<a['yukseklik_m']<zemin_yuk[1])
        say({k:v for k,v in a.items() if k not in('T','ciftler')})
    # hata 4-5: 24.12 halka1 397 çifte karşı 20 çift, 4,14 cm; kroki çizgisine ortanca 0,28 m, yani doğru. Artığı uzak noktalar şişiriyor (0-2 m: 3,2 cm, >8 m: 15 cm). Yanlış koridor en az 5,8 cm
    # yasakta<.2: kapıdan sınıfa giren kareler doğru yerde de olur (%7). hata<4: gerçek örtüşme 1,2-1,5 cm, benzer başka koridor 5,8-7,8 cm. yayılım<3 m: denemede 2,4 m saptı
    e0=min([a['hata_cm'] for a in aday if a['uygun']] or [9.])   # benzer ama BAŞKA koridor tam örtüşmez: provada 6,1 cm'ye karşı 1,4 cm
    for a in aday:
        if a['hata_cm']>2.5*e0: a['uygun']=False
    iyi=sorted([a for a in aday if a['uygun']],key=lambda a:-a['cift'])
    if not iyi: raise SystemExit('HATA: yeni çekim eski modele güvenle yerleşmedi (uygun aday yok). Ortak bölge çok kısa olabilir; çekim eski koridora değmiyorsa komşu yeni çekimin adını ver')
    if len(iyi)>1 and iyi[1]['cift']>.5*iyi[0]['cift']: say('UYARI: ikinci aday da güçlü, sonucu üstten görünüşte kontrol et')
    return iyi[0]
# --- COLMAP tarafı
def ciftleri_oku(db,rA,rB,Tb,enaz=15):
    """DB'deki doğrulanmış A-B eşleşmelerinden iki tarafta da 3B noktası olanlar. Tb: eski SfM -> metre"""
    def al(r): return {im.name:(np.array([p.point3D_id if p.has_point3D() else -1 for p in im.points2D],np.int64)) for im in r.images.values() if im.has_pose}
    A,B=al(rA),al(rB);pA={i:p.xyz for i,p in rA.points3D.items() if p.error<2};pB={i:p.xyz for i,p in rB.points3D.items() if p.error<2}
    con=sqlite3.connect(db);ad=dict(con.execute('select image_id,name from images'));out=[]
    for pid,n,c,d in con.execute('select pair_id,rows,cols,data from two_view_geometries where rows>=?',(enaz,)):
        i2=pid%MAXID;i1=(pid-i2)//MAXID;x,y=ad[i1],ad[i2];M=np.frombuffer(d,np.uint32).reshape(n,c)
        if x in B and y in A: x,y,M=y,x,M[:,::-1]
        if x not in A or y not in B: continue
        a,b=A[x][M[:,0]],B[y][M[:,1]];k=[(pA[i],pB[j]) for i,j in zip(a,b) if i in pA and j in pB]
        if len(k)>=12: out.append((x,y,np.array([q[0] for q in k]),uy(Tb,np.array([q[1] for q in k]))))
    con.close();return out
def merkezler(r): return {im.name:np.array(im.projection_center()) for im in r.images.values() if im.has_pose}
def kameradan(kay,hed,oran=.02):
    """aynı kameraların iki çerçevedeki merkezlerinden benzerlik (RANSAC)"""
    n=sorted(set(kay)&set(hed));x=np.array([kay[k] for k in n]);y=np.array([hed[k] for k in n]);e=oran*np.median(np.linalg.norm(y-np.median(y,0),axis=1))
    T,m=cift_oner(x,y,e,np.random.default_rng(0),2000);r=np.linalg.norm(uy(T,x)-y,axis=1);return T,dict(ortak=len(n),ic=int(m.sum()),medyan_cm=round(float(np.median(r))*100,2),p90_cm=round(float(np.percentile(r,90))*100,2))
def zemin_duzelt(X,C,pivot):
    """X: opak noktalar (m), C: kameralar. Kamera yolunun zemini y=0 düzlemine, pivot çevresinde döndürülerek oturtulur."""
    from scipy.spatial import cKDTree
    from scipy.spatial.transform import Rotation as Ro
    X=X[cKDTree(C[:,[0,2]]).query(X[:,[0,2]],workers=-1)[0]<1.2];zk=np.median(C[:,1]);X=X[(X[:,1]<zk-.6)&(X[:,1]>zk-2.6)];k=np.floor(X[:,[0,2]]/.5).astype(int);u,i=np.unique(k,axis=0,return_inverse=True);i=i.ravel();h=[]
    for j in range(len(u)):
        y=X[i==j]
        if len(y)>=30:
            b=np.arange(y[:,1].min(),y[:,1].max()+.04,.02);n,e=np.histogram(y[:,1],b);n=np.convolve(n,np.ones(3),'same');q=np.flatnonzero(n>.4*n.max())[0];h.append([*u[j]*.5+.25,e[q]+.01])
    h=np.array(h)
    if len(h)<15: return None,{'uygulandi':False,'hucre':len(h)}
    rng=np.random.default_rng(0);A=np.c_[h[:,:2],np.ones(len(h))];en=None
    for _ in range(500):
        s=rng.choice(len(h),3,replace=False)
        try:c=np.linalg.solve(A[s],h[s,2])
        except np.linalg.LinAlgError:continue
        m=np.abs(A@c-h[:,2])<.04
        if en is None or m.sum()>en.sum(): en=m
    c=np.linalg.lstsq(A[en],h[en,2],rcond=None)[0];n=np.array([-c[0],1,-c[1]]);n/=np.linalg.norm(n);aci=np.degrees(np.arccos(n[1]));p=np.array([pivot[0],c@[pivot[0],pivot[1],1],pivot[1]])
    R=Ro.align_vectors([[0,1,0]],[n])[0].as_matrix();t=p-R@p-[0,p[1],0];ok=bool(aci<4 and abs(p[1])<.4);return ((1.,R,t) if ok else None),dict(uygulandi=ok,hucre=len(h),ic=int(en.sum()),egim_der=round(float(aci),2),pivot_zemin_cm=round(float(p[1])*100,1))
if __name__=='__main__':   # deneme: gerçek küme + benzer koridordan gelen daha kalabalık yanlış küme
    from scipy.spatial.transform import Rotation as Ro
    rng=np.random.default_rng(1);Tg=(1.8,Ro.from_euler('y',40,degrees=True).as_matrix(),np.array([3.,.1,-9]));Ty=(1.8,Ro.from_euler('y',220,degrees=True).as_matrix(),np.array([0.,.1,2]));C=np.c_[rng.uniform(-3,3,300),np.full(300,.75),rng.uniform(-1,1,300)];L=[]
    for T,n in((Tg,25),(Ty,40),(None,30)):
        for k in range(n):
            x=rng.uniform(-2,2,(40,3));y=(uy(T,x)+rng.normal(0,.02,x.shape)) if T else rng.uniform(-5,5,x.shape);b=rng.random(40)<.2;y[b]+=rng.normal(0,2,(b.sum(),3));L.append((f'y{rng.integers(300)}',f'e{k}',x,y))
    a=kumele(L);assert len(a)==2,len(a);Y=uy(Ty,C);p=[[Y[:,0].min(),Y[:,2].min()],[Y[:,0].max(),Y[:,2].min()],[Y[:,0].max(),Y[:,2].max()],[Y[:,0].min(),Y[:,2].max()]]
    sus=lambda *_:0;b=[dict(a[0],hata_cm=9.),a[1]];assert sec(b,C,say=sus) is b[1]
    G=uy(Tg,C);u=np.quantile(G[:,2],.1);kap=[[-99,-99],[99,-99],[99,u],[-99,u]];assert sec([dict(b[0]),dict(a[1])],C,yasak=[kap],say=sus)['yasakta']>.05   # kapı kareleri doğru adayı elemesin
    assert sec([dict(a[1],hata_cm=4.5,cift=200)],C,say=sus)
    for kotu in(dict(a[1],hata_cm=4.5,cift=30),dict(a[1],hata_cm=5.1,cift=900),dict(a[1],hata_cm=6.),dict(a[1],yayilim_m=2.)):
        try: sec([kotu],C,say=sus)
        except SystemExit: continue
        raise AssertionError('güvensiz aday kabul edildi')
    s=sec(a,C,yasak=[p]);assert np.linalg.norm(uy(s['T'],C)-uy(Tg,C),axis=1).max()<.05
    q=Ro.from_euler('x',2,degrees=True).as_matrix();G=np.c_[rng.uniform(-3,3,40000),rng.normal(0,.01,40000),rng.uniform(-8,8,40000)]@q.T+[0,.1,0];K=np.c_[np.zeros(200),np.full(200,1.4),np.linspace(-7,7,200)]@q.T+[0,.1,0];T,i=zemin_duzelt(G,K,(0,0));print(i);assert np.abs(uy(T,G)[:,1]).mean()<.03;print('TAMAM')
