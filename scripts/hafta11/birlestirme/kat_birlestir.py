"""Kat birleştirme kitaplığı (Hafta 11). CPU'da çalışır, eğitim yok.
Kurallar eski modellerde ölçülerek seçildi:
 1. Bir parçanın Gaussian'ı yalnız BAŞKA parçanın odasına düşüyorsa (ya da ancak onun içinden görülüyorsa) atılır.
    Pencere manzarası, tavan ve zemin yansıması kalır: eski betikler bunları kesiyordu, siyah lekeler oradan geliyordu.
 2. Sınır, duvarın iki yüzünün arasına kendiliğinden oturur; duvarın içine ince opak levha konur, arka oda öne sızmaz.
 3. Açık koridor dikişinde iki modelin parlaklığı ortak bakışlardan ölçülüp dikişe doğru yumuşakça eşitlenir."""
import ctypes, json, os, subprocess, sys
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from matplotlib.path import Path as Pt
from PIL import Image
from scipy.ndimage import binary_closing, binary_erosion
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Ro
YER=os.path.dirname(os.path.abspath(__file__));SO=f'{YER}/rend.so'
if not os.path.exists(SO) or os.path.getmtime(SO)<os.path.getmtime(f'{YER}/rend.cpp'):
    subprocess.check_call([os.environ.get('CXX','c++'),'-O3','-ffast-math','-march=native','-shared','-fPIC','-std=c++17','-pthread',f'{YER}/rend.cpp','-o',SO])
L_so=ctypes.CDLL(SO)
AD=['x','y','z','f_dc_0','f_dc_1','f_dc_2','opacity','scale_0','scale_1','scale_2','rot_0','rot_1','rot_2','rot_3']+[f'f_rest_{i}' for i in range(45)]
def oku(p):
    with open(p,'rb') as f:
        ad=[];n=0
        while True:
            s=f.readline().decode().strip()
            if s.startswith('element vertex'): n=int(s.split()[-1])
            elif s.startswith('property'): ad.append((s.split()[-1],{'float':'<f4','uchar':'u1','double':'<f8'}[s.split()[1]]))
            elif s=='end_header': break
        t=np.memmap(p,np.dtype(ad),'r',f.tell(),(n,))
    m=sum(a.startswith('f_rest_') for a in t.dtype.names)//3   # kanal başına SH katsayısı; düşük SH'li model SH3 düzenine sıfırla tamamlanır
    if m not in(0,3,8,15): raise SystemExit(f'beklenmeyen SH sayısı ({m}): {p}')
    P=np.zeros((len(t),len(AD)),np.float32)
    for j,a in enumerate(AD[:14]): P[:,j]=t[a]
    for c in range(3):
        for j in range(m): P[:,14+c*15+j]=t[f'f_rest_{c*m+j}']
    return P[np.isfinite(P).all(1)]
def yaz(P,p):
    ad=AD[:3]+['nx','ny','nz']+AD[3:6]+AD[14:]+AD[6:14];K={a:i for i,a in enumerate(AD)}
    M=np.zeros((len(P),len(ad)),'<f4')
    for j,a in enumerate(ad):
        if a in K: M[:,j]=P[:,K[a]]
    with open(p,'wb') as f:
        f.write(('ply\nformat binary_little_endian 1.0\nelement vertex %d\n'%len(P)+''.join(f'property float {a}\n' for a in ad)+'end_header\n').encode());f.write(M.tobytes())
def bak(goz,hedef,yuk=(0,1,0),fov=80,W=960,H=540,ayna=False):
    goz=np.array(goz,float);f=np.array(hedef,float)-goz;f/=np.linalg.norm(f);r=np.cross(f,yuk);r/=np.linalg.norm(r);d=np.cross(f,r)
    R=np.stack([-r if ayna else r,d,f]);fx=W/2/np.tan(np.radians(fov/2));return R.astype('f4'),(-R@goz).astype('f4'),fx,W,H
def ciz(P,cam,mip=0.1,agir=None):
    R,t,fx,W,H=cam;P=np.ascontiguousarray(P,'f4');o=np.zeros((H,W,4),'f4');z=np.zeros((H,W),'f4');R=np.ascontiguousarray(R);t=np.ascontiguousarray(t)
    p=lambda a:a.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
    L_so.ciz(p(P),len(P),(P.shape[1]-14)//3,p(R),p(t),ctypes.c_float(fx),ctypes.c_float(fx),W,H,ctypes.c_float(mip),p(o),p(z),p(agir) if agir is not None else None);return o,z
def cizler(P,cams,agir=None,n=6):
    '''aynı modeli çok bakıştan paralel çizer'''
    P=np.ascontiguousarray(P,'f4')
    with ThreadPoolExecutor(n) as h: return list(h.map(lambda c:ciz(P,c,agir=agir),cams))
def kay(o,ad): Image.fromarray((np.clip(o[...,:3],0,1)*255).astype('u1')).save(ad)
def _sh(D):
    x,y,z=D.T
    return np.stack([-0.4886025*y,0.4886025*z,-0.4886025*x,1.0925484*x*y,-1.0925484*y*z,0.3153916*(3*z*z-1),-1.0925484*x*z,0.5462742*(x*x-y*y),
     -0.5900436*y*(3*x*x-y*y),2.8906114*x*y*z,-0.4570458*y*(5*z*z-1),0.3731763*z*(5*z*z-3),-0.4570458*x*(5*z*z-1),1.4453057*z*(x*x-y*y),-0.5900436*x*(x*x-3*y*y)],1)
def sh_mat(Q):
    """f'(d)=f(Q^T d): katsayı dönüşümü, en küçük kareler (SH uzayı dönmeye kapalı, hata ~1e-15)."""
    D=np.random.default_rng(0).normal(size=(200,3));D/=np.linalg.norm(D,axis=1,keepdims=True)
    M=np.linalg.lstsq(_sh(D),_sh(D@Q),rcond=None)[0]   # sütun: eski taban -> yeni taban
    assert np.abs(_sh(D)@M-_sh(D@Q)).max()<1e-4;return M
def donustur(P,s,Q,t):
    """x -> s Q x + t; Q dönme veya yansımalı dönme. P: N x (14+3n)"""
    P=P.copy();P[:,:3]=s*P[:,:3]@Q.T+t;P[:,7:10]+=np.log(s);q=P[:,10:14]/np.linalg.norm(P[:,10:14],axis=1,keepdims=True)
    F=np.diag([1,1,np.sign(np.linalg.det(Q))]);R=Q@Ro.from_quat(q[:,[1,2,3,0]]).as_matrix()@F
    P[:,10:14]=Ro.from_matrix(R).as_quat()[:,[3,0,1,2]]
    n=(P.shape[1]-14)//3
    if n: M=sh_mat(Q)[:n,:n];r=P[:,14:].reshape(-1,3,n);P[:,14:]=(r@M.T.astype(P.dtype)).reshape(len(P),-1)
    return P
def umeyama(x,y):
    mx,my=x.mean(0),y.mean(0);X,Y=x-mx,y-my;U,D,V=np.linalg.svd(Y.T@X/len(x));F=np.eye(3);F[2,2]=np.sign(np.linalg.det(U@V));R=U@F@V
    s=np.trace(np.diag(D)@F)/(X**2).sum(1).mean();return s,R,my-s*R@mx
C0=.28209479;C1=.48860251
def opk(P): return 1/(1+np.exp(-P[:,6]))
def bakislar(pts,n,rng,W=480,yuk=(1.0,1.75),zemin=0.):
    c=[]
    for i in range(n):
        e=pts[i*len(pts)//n];a=rng.uniform(0,2*np.pi);y=zemin+rng.uniform(*yuk)
        c.append(bak((e[0],y,e[1]),(e[0]+np.cos(a),y+rng.uniform(-.35,.35),e[1]+np.sin(a)),W=W,H=W*9//16,fov=95))
    return c
class Cizgi:
    """xz düzleminde kırık çizgi; n: A'dan B'ye normal"""
    def __init__(s,L,icA):
        s.L=np.asarray(L,float);s.a,s.b=s.L[:-1],s.L[1:];s.uz=np.linalg.norm(s.b-s.a,axis=1);s.bas=np.r_[0,np.cumsum(s.uz)];t=(s.b-s.a)/s.uz[:,None];n=np.c_[-t[:,1],t[:,0]]
        if ((np.asarray(icA)-s.a[0])@n[0])>0:n=-n
        s.t,s.n=t,n;s.du=np.arange(0,s.bas[-1]+.25,.25);s.dv=np.zeros(len(s.du))
    def uv(s,X):
        en=np.full(len(X),1e9);u=np.zeros(len(X));v=u.copy()
        for k in range(len(s.a)):
            w=(X-s.a[k])@s.t[k];wc=np.clip(w,0,s.uz[k]);d=np.linalg.norm(X-s.a[k]-wc[:,None]*s.t[k],axis=1);m=d<en;en[m]=d[m]
            u[m]=s.bas[k]+wc[m];v[m]=((X-s.a[k])@s.n[k])[m]
        return u,v-np.interp(u,s.du,s.dv),en
    def nokta(s,u):
        k=np.clip(np.searchsorted(s.bas,u,side='right')-1,0,len(s.a)-1);return s.a[k]+(u-s.bas[k])[:,None]*s.t[k]+np.interp(u,s.du,s.dv)[:,None]*s.n[k],s.n[k]
    def oturt(s,A,B,ust,r=.3,pen=.6):
        """her 25 cm'de yanlış tarafta kalan opak miktarı en aza indiren kayma; düzlükte ortası"""
        s.dv[:]=0;g=np.arange(-r,r+.005,.01);U=[]
        for P in(A,B):
            m=(P[:,1]>.15)&(P[:,1]<ust);X=P[m][:,[0,2]].astype(float);u,v,e=s.uv(X);k=e<r+.15;U.append((u[k],v[k],opk(P[m][k])))
        d=np.zeros(len(s.du))
        for i,c in enumerate(s.du):
            (ua,va,oa),(ub,vb,ob)=[(u[m],v[m],o[m]) for u,v,o in U for m in[np.abs(u-c)<pen]]
            if min(len(va),len(vb))<30:d[i]=np.nan;continue
            M=np.array([oa[va>x].sum()+ob[vb<x].sum() for x in g]);iy=g[M<=M.min()+.03*(oa.sum()+ob.sum())*.5];d[i]=iy.mean()
        ok=~np.isnan(d)
        if ok.any():
            d=np.interp(s.du,s.du[ok],d[ok]);w=np.pad(d,3,'edge');s.dv=np.array([np.median(w[i:i+7]) for i in range(len(d))])
        return s.dv
def karsida(X,pts,cz,n=40):
    """X'e giden bakış çizgilerinin çoğu dikişten geçiyorsa True: o şey ancak diğer parçanın içinden görülüyor"""
    L=np.c_[cz.L];say=np.zeros(len(X),int);E=pts[np.linspace(0,len(pts)-1,n).astype(int)];cr=lambda a,b:a[...,0]*b[...,1]-a[...,1]*b[...,0]
    for e in E:
        k=np.zeros(len(X),bool)
        for p,q in zip(L[:-1],L[1:]):
            r=q-p;d=X-e;pay=cr(d,r);pay=np.where(np.abs(pay)<1e-9,1e-9,pay);t=cr(p-e,r)/pay;u=cr(p-e,d)/pay;k|=(t>0)&(t<1)&(u>=0)&(u<=1)
        say+=k
    return say>n/2
def ayir(A,B,polA,polB,cz,pA,pB):
    def yanlis(P,oz,dg,yon,pts):
        X=P[:,[0,2]].astype(float);u,v,e=cz.uv(X);yak=e<.6;kar=Pt(dg).contains_points(X);dis=np.flatnonzero(~kar&~Pt(oz).contains_points(X));kar[dis]=karsida(X[dis],pts,cz)
        return np.where(yak&(u>.01)&(u<cz.bas[-1]-.01),yon*v>0,kar)
    return ~yanlis(A,polA,polB,1,pA),~yanlis(B,polB,polA,-1,pB)
def levha(A,B,cz,CA,CB,ust,ad=.05):
    """tam duvar olan karelere iki yüzün rengini taşıyan opak levha"""
    u,y=[a.ravel() for a in np.meshgrid(np.arange(ad/2,cz.bas[-1],ad),np.arange(ad/2-.05,ust,ad))];xz,n=cz.nokta(u);X=np.c_[xz[:,0],y,xz[:,1]];N=np.c_[n[:,0],0*y,n[:,1]]
    renk=[];dolu=[];gor=[]
    for P,C in((A,CA),(B,CB)):
        T=np.zeros((len(X),3));k=np.zeros(len(X));w=k.copy()
        for c,(o,z) in zip(C,cizler(P,C)):
            R,t,f,W,H=c;V=X@R.T+t;zz=V[:,2];ok=zz>.3;p=np.zeros((2,len(X)),int);p[0,ok]=(f*V[ok,0]/zz[ok]+W/2);p[1,ok]=(f*V[ok,1]/zz[ok]+H/2);ok&=(p[0]>=0)&(p[0]<W)&(p[1]>=0)&(p[1]<H)
            e=-R.T@t;d=X-e;d/=np.linalg.norm(d,axis=1,keepdims=True);cs=np.abs((d*N).sum(1));ok&=cs>.25
            i=np.flatnonzero(ok);D=z[p[1,i],p[0,i]];al=o[p[1,i],p[0,i],3];fark=(D-zz[i])*cs[i]/1.0
            kapali=(al>.8)&(D>0)&(np.abs(fark)<.35);acik=(al>.8)&(D>0)&(fark>=.35);k[i[kapali]]+=1;w[i[kapali|acik]]+=1;T[i[kapali]]+=o[p[1,i[kapali]],p[0,i[kapali]],:3]
        renk.append(T/np.maximum(k,1)[:,None]);dolu.append(np.where(w>0,k/np.maximum(w,1),np.nan));gor.append(k)
    a,b=dolu;duv=np.where(np.isnan(a),b,np.where(np.isnan(b),a,np.minimum(a,b)));m=duv>.6
    G=m.reshape(-1,len(np.unique(u)))
    G=binary_closing(np.pad(G,4),np.ones((5,5)))[4:-4,4:-4];G=binary_erosion(np.pad(G,1,mode='edge'),np.ones((3,3)))[1:-1,1:-1];m=G.ravel()   # kapı kenarına bir kare pay
    ca,cb=renk;va,vb=gor[0]>0,gor[1]>0;ca=np.where(va[:,None],ca,cb);cb=np.where(vb[:,None],cb,ca);m&=va|vb
    X,N,ca,cb=X[m],N[m],ca[m],cb[m];K=A.shape[1];L=np.zeros((len(X),K),'f4');L[:,:3]=X;or_,fr=(ca+cb)/2,(ca-cb)/2*1.2   # A bakışı d·n>0 -> ca
    L[:,3:6]=(or_-.5)/C0;L[:,6]=6.;L[:,7]=np.log(ad*.75);L[:,8]=np.log(ad*.75);L[:,9]=np.log(.002)
    tx=np.c_[N[:,2],0*N[:,1],-N[:,0]];L[:,10:14]=Ro.from_matrix(np.stack([tx,np.tile([0,1.,0],(len(N),1)),N],2)*np.linalg.det(np.stack([tx,np.tile([0,1.,0],(len(N),1)),N],2))[:,None,None]).as_quat()[:,[3,0,1,2]]
    ns=(K-14)//3
    if ns>=3:
        for c in range(3):L[:,14+c*ns+0]=-fr[:,c]*N[:,1]/C1;L[:,14+c*ns+1]=fr[:,c]*N[:,2]/C1;L[:,14+c*ns+2]=-fr[:,c]*N[:,0]/C1
    return L,duv.reshape(G.shape)
def kapi_ac(P,kapilar,pay=0.,der=.3):
    """Açık kapı: kapilar=[((x0,z0),(x1,z1),üst)] çerçevenin dış kenarları. Bu dikdörtgende duvar dolgusu kalmaz, kapıyı koridor çekimi gösterir."""
    k=np.ones(len(P),bool)
    for a,b,ust in kapilar:
        a,b=np.array(a,float),np.array(b,float);L=np.linalg.norm(b-a);t=(b-a)/L;X=P[:,[0,2]]-a;u=X@t;v=np.abs(X@[-t[1],t[0]]);k&=~((u>-pay)&(u<L+pay)&(v<der)&(P[:,1]<ust+pay))
    return P[k]
def birles(A,B,polA,polB,cz,CA,CB,ust=3.2,duvar=True):
    goz=lambda C:np.array([(-c[0].T@c[1])[[0,2]] for c in C],float)
    cz.oturt(A,B,min(ust,2.5)) if duvar else None
    kA,kB=ayir(A,B,polA,polB,cz,goz(CA),goz(CB));L=levha(A,B,cz,CA,CB,ust)[0] if duvar else np.zeros((0,A.shape[1]),'f4');return kA,kB,L
def olc(A,B,cams):
    x=[];y=[]
    for c in cams:
        a,b=ciz(A,c)[0],ciz(B,c)[0];m=(a[...,3]>.97)&(b[...,3]>.97)&(a[...,:3].min(-1)>.03)&(b[...,:3].min(-1)>.03)&(a[...,:3].max(-1)<.95)&(b[...,:3].max(-1)<.95);x.append(a[m][::7,:3]);y.append(b[m][::7,:3])
    x,y=np.concatenate(x),np.concatenate(y);r=[]
    if len(x)<2000: return np.ones(3),np.zeros(3),dict(piksel=len(x),uygulandi=False)
    for k in range(3):   # yalnız kazanç: kayma eklemek siyahları kahverengiye çeviriyordu
        u,v=x[:,k],y[:,k];m=np.ones(len(u),bool)
        for _ in range(8): g=np.clip((u[m]*v[m]).sum()/(u[m]**2).sum(),.6,1.7);e=np.abs(g*u-v);m=e<=np.percentile(e,75)
        r.append((g,0.))
    g,o=np.array(r).T;return g,o,dict(piksel=len(x),kazanc=g.round(3).tolist(),kayma=o.round(3).tolist(),once=round(float(np.abs(x-y).mean()),4),sonra=round(float(np.abs(x*g+o-y).mean()),4),uygulandi=True)
def uygula(P,d,hg,ho,L=4.):
    """d: dikişe uzaklık (m). c' = c + w*((hg-1)c+ho)"""
    w=np.clip(1-d/L,0,1);w=(w*w*(3-2*w))[:,None];P=P.copy();n=(P.shape[1]-14)//3;g=1+(hg-1)*w;P[:,3:6]=(g*(.5+C0*P[:,3:6])+ho*w-.5)/C0
    if n:P[:,14:]=(P[:,14:].reshape(-1,3,n)*g[:,:,None]).reshape(len(P),-1)
    return P.astype('f4')
def esitle(A,B,dA,dB,g,o,L=4.):
    """B = g*A+o. Orta nokta: A -> (A+B)/2, B -> (A+B)/2"""
    return uygula(A,dA,(1+g)/2,o/2,L),uygula(B,dB,(1+1/g)/2,-o/g/2,L)
def bakis_yol(C,n,rng,W=480):
    """gerçek kamera yolundan bakışlar (C: Nx3)"""
    c=[]
    for i in range(n):
        e=C[i*len(C)//n];a=rng.uniform(0,2*np.pi);c.append(bak(e,(e[0]+np.cos(a),e[1]+rng.uniform(-.35,.35),e[2]+np.sin(a)),W=W,H=W*9//16,fov=95))
    return c
def ince_ayar(A,B,bolge,sinir=(.03,3.,.5)):
    """A'yı B'ye oturtan küçük benzerlik: ortak bölgede konum + parlaklık en yakın komşu. Yalnız konumla yapılınca koridor boyunca kayıyordu."""
    def sec_(P):
        m=(opk(P)>.6)&(np.exp(P[:,7:10]).max(1)<.08)&bolge(P[:,:3]);X=P[m,:3].astype(float);l=(P[m,3:6]*C0+.5)@[.3,.6,.1]
        if len(X)<3000: return None
        f=np.percentile(l,[10,90]);return X,(l-f[0])/max(f[1]-f[0],1e-3)
    a,b=sec_(A),sec_(B)
    if a is None or b is None: return None,{'uygulandi':False,'neden':'ortak bölgede az nokta'}
    rng=np.random.default_rng(0);i=rng.permutation(len(b[0]))[:40000];X,l=b[0][i],b[1][i];s,Q,t=1.,np.eye(3),np.zeros(3);T=cKDTree(a[0]);d0=np.median(T.query(X,workers=-1)[0])
    for w,r,n in((.25,.4,12),(.15,.2,12),(.1,.1,15)):   # B noktaları A'da aranır: A kendi odasında daha dolu
        T=cKDTree(np.c_[a[0],a[1]*w])
        for _ in range(n):
            d,k=T.query(np.c_[(X-t)@Q/s,l*w],workers=-1);m=d*s<r
            if m.sum()<2000: return None,{'uygulandi':False,'neden':'eşleşme az'}
            s,Q,t=umeyama(a[0][k[m]],X[m])
    Y=(X-t)@Q/s;d1=np.median(cKDTree(a[0]).query(Y,workers=-1)[0]);aci=np.degrees(np.arccos(np.clip((np.trace(Q)-1)/2,-1,1)));kay=np.linalg.norm((X-Y).mean(0))
    ok=bool(abs(s-1)<sinir[0] and aci<sinir[1] and kay<sinir[2] and d1<=d0)
    return ((s,Q,t) if ok else None),{'uygulandi':ok,'olcek':round(float(s),4),'aci_der':round(float(aci),2),'kayma_cm':round(float(kay)*100,1),'once_cm':round(float(d0)*100,2),'sonra_cm':round(float(d1)*100,2),'ortusen':round(float(m.mean()),2)}
def denetle(tekler,M,cams,ad,klasor,n=24):
    """Her parçanın kendi bakışlarında birleşik model tek modelle karşılaştırılır; en kötü 6 bakış resim olarak yazılır (üst tek, alt birleşik)."""
    oz={};lum=lambda i:i[...,:3].clip(0,1)@[.299,.587,.114]
    for k,P in tekler.items():
        C=cams[k][::max(1,len(cams[k])//n)][:n];F,I=[[o for o,_ in cizler(X,C)] for X in(P,M)]
        d=[float(((lum(f)-lum(i))>.05).mean())*100 for f,i in zip(F,I)];ps=[float(-10*np.log10(((f[...,:3].clip(0,1)-i[...,:3].clip(0,1))**2).mean()+1e-9)) for f,i in zip(F,I)]
        oz[k]={'koyulasan_yuzde_medyan':round(float(np.median(d)),2),'koyulasan_en_kotu':round(max(d),1),'psnr_medyan':round(float(np.median(ps)),1),'psnr_en_kotu':round(min(ps),1),
               'yeni_delik_yuzde':round(100*float(np.mean([((i[...,3]<.9)&(f[...,3]>=.9)).mean() for f,i in zip(F,I)])),2)}
        s=np.argsort(ps)[:6]
        if len(s)==6: kay(np.vstack([np.hstack([X[j] for j in s[a:a+3]]) for a in(0,3) for X in(F,I)]),f'{klasor}/{ad}_{k}.png')
    return oz
def sizan(P,tut,lev,kom,cams,esik=.06,hepsi=()):
    """Levhalı duvarda, eğik bakışta sıralamada öne geçip KARŞI odadan görünen Gaussian'lar. Kendi odasında daha çok işe yarayan kalır."""
    ad=list(P);G=[P[k][tut[k]] for k in ad];M=np.concatenate(G+[lev]);bas=np.cumsum([0]+[len(g) for g in G]);w={}
    for k in ad:
        w[k]=np.zeros(len(M),'f4')
        cizler(M,cams[k],w[k])
    T=cKDTree(lev[:,:3]);n={};dolu=T.query_ball_point(lev[:,:3],.4,workers=-1,return_length=True)>170   # tam disk ~200 kare; kapı kenarı hariç
    for i,k in enumerate(ad):
        s=slice(bas[i],bas[i+1]);u_,j_=T.query(G[i][:,:3],workers=-1,distance_upper_bound=.3);yak=u_<.3;yak[yak]=dolu[j_[yak]]
        kar=np.max([w[b][s] for b in ad if (k,b) in kom] or [np.zeros(len(G[i]))],0);at=yak&(kar>esik)&(kar>.5*w[k][s]);uz=np.max([w[b][s] for b in ad if b!=k and (k,b) not in hepsi] or [np.zeros(len(G[i]))],0);at|=(uz>.03)&(uz>w[k][s]);x=np.flatnonzero(tut[k]);tut[k][x[at]]=False;n[k]=int(at.sum())
    return n
def birlestir(par,dikis,cams,ust=3.2,say=print):
    """par: {ad:(P,cokgen)}; dikis: [{'a','b','cizgi','duvar'}]; cams: {ad:[bakış]}. Dönüş: birleşik P, parçalar, özet"""
    oz={};P={k:v[0].astype('f4') for k,v in par.items()};pol={k:np.array(v[1],float) for k,v in par.items()};goz=lambda k:np.array([(-c[0].T@c[1])[[0,2]] for c in cams[k]],float)
    for d in dikis:   # açık dikişlerde parlaklık eşitleme
        if d['duvar']: continue
        a,b=d['a'],d['b'];o=np.mean(d['cizgi'],0);yak=[c for k in(a,b) for c in cams[k] if np.linalg.norm((-c[0].T@c[1])[[0,2]]-o)<4]
        g,h,i=olc(P[a],P[b],yak[:40]) if yak else (np.ones(3),np.zeros(3),{'uygulandi':False});oz[f'renk {a}|{b}']=i
        if i['uygulandi']:
            uz=lambda X:Cizgi(d['cizgi'],pol[a].mean(0)).uv(X[:,[0,2]].astype(float))[2];P[a],P[b]=esitle(P[a],P[b],uz(P[a]),uz(P[b]),g,h)
    tut={k:np.ones(len(v),bool) for k,v in P.items()};lev=[];kom=set()
    for d in dikis:
        a,b=d['a'],d['b'];kom|={(a,b),(b,a)};cz=Cizgi(d['cizgi'],pol[a].mean(0) if 'ic' not in d else d['ic'])
        if d['duvar']: cz.oturt(P[a],P[b],min(ust,2.5))
        ka,kb=ayir(P[a],P[b],pol[a],pol[b],cz,goz(a),goz(b));tut[a]&=ka;tut[b]&=kb;n=0
        if d['duvar']: l=levha(P[a],P[b],cz,cams[a],cams[b],ust)[0];l=kapi_ac(l,d.get('kapi',[]));lev.append(l);n=len(l)
        oz[f'dikis {a}|{b}']={'atilan_a':int((~ka).sum()),'atilan_b':int((~kb).sum()),'levha':n,'duvar_kaymasi_m':np.round(cz.dv[::8],2).tolist()};say(f'dikis {a}|{b}',oz[f'dikis {a}|{b}'])
    for a in P:       # komşu olmayan odalar: içine düşen atılır
        for b in P:
            if a!=b and (a,b) not in kom:
                q=P[a][:,10:14]/np.linalg.norm(P[a][:,10:14],axis=1,keepdims=True);i=P[a][:,7:10].argmax(1);u=Ro.from_quat(q[:,[1,2,3,0]]).as_matrix()[np.arange(len(q)),:,i]*2.5*np.exp(P[a][:,7:10].max(1))[:,None]   # uzun iğnelerin ucu da içeri girmesin
                for f in(-1,-.5,0,.5,1): tut[a]&=~Pt(pol[b]).contains_points((P[a][:,:3]+f*u)[:,[0,2]])
    for k in P: tut[k]&=opk(P[k])>.005
    if lev:
        duv={(d['a'],d['b']) for d in dikis if d['duvar']};duv|={(b,a) for a,b in duv}
        for _ in range(2): oz.setdefault('sizan',[]).append(sizan(P,tut,np.concatenate(lev),duv,cams,hepsi=kom))
    out={k:P[k][tut[k]] for k in P}
    if lev: out['duvar_ici']=np.concatenate(lev)
    oz['gaussian']={k:[len(P[k]) if k in P else 0,len(v)] for k,v in out.items()};return np.concatenate(list(out.values())),out,oz,P
