"""Yeni kareleri eski modelin çizimine yoğun akışla bağlar. python bagla.py <colmap modeli> <çıktı.pkl> <video:adım:kayık,...>
Kare başına: D (dünya düzeltmesi), X (eski modeldeki noktalar), uv (özgün karede piksel), ncc önce/sonra, kayma cm"""
import sys;AR=sys.argv[:];sys.argv=['x',AR[1],'x','x']
import demirle as M,akis_dene as A,numpy as np,cv2,time,pickle
from concurrent.futures import ThreadPoolExecutor
m=np.zeros((M.H,M.W),bool);m[20:-20,20:-20]=1
def tur(T,b,kes):
    """akis_dene.tur ile aynı; ayrıca noktaları döndürür"""
    im,z,al=A.cizim(T);a1,b1=M.cl(im),M.cl(b);F=A.akis(a1,b1);G=A.akis(b1,a1);y,x=[q.ravel() for q in np.mgrid[4:M.H-4:6,4:M.W-4:6]];u=F[y,x];e=np.c_[x,y]+u;ei=e.round().astype(int);ic=(ei[:,0]>=2)&(ei[:,0]<M.W-2)&(ei[:,1]>=2)&(ei[:,1]<M.H-2);x,y,u,e,ei=x[ic],y[ic],u[ic],e[ic],ei[ic]
    n=A.ncc(im,b,m);g=A.gr(im);fb=np.linalg.norm(u+G[ei[:,1],ei[:,0]],axis=1);zz=z[y,x];s=(fb<1.)&(al[y,x]>.9)&(zz>.3)&(zz<30)&(g[y,x]>np.percentile(g,55));x,y,e,zz=x[s],y[s],e[s]+.5,zz[s];X=np.c_[(x+.5-M.W/2)/M.f*zz,(y+.5-M.H/2)/M.f*zz,zz]
    if len(X)<60: return n,None
    ok,rv,tv,inl=cv2.solvePnPRansac(X,e,M.K,None,iterationsCount=2000,reprojectionError=kes)
    if not ok or inl is None or len(inl)<40: return n,None
    inl=inl.ravel();rv,tv=cv2.solvePnPRefineLM(X[inl],e[inl],M.K,None,rv,tv);D=np.eye(4);D[:3,:3]=cv2.Rodrigues(rv)[0];D[:3,3]=tv.ravel()
    return n,dict(T=D@T,Xd=(np.linalg.inv(T)@np.c_[X[inl],np.ones(len(inl))].T).T[:,:3],uv=e[inl],n=len(inl),oran=len(inl)/len(X),adim=np.linalg.norm(tv)*M.g*100)
def oturt(q,D):
    i,c,b,_=q;T0=np.eye(4);T0[:3]=i.cam_from_world().matrix();n0=None;aday=[]
    for D0 in ([np.eye(4)] if np.allclose(D,np.eye(4)) else [D,np.eye(4)]):
        T=T0@np.linalg.inv(D0);en=None
        for k in range(6):
            n,h=tur(T,b,3. if k<2 else 2.)
            if D0 is not D and k==0 or np.allclose(D0,np.eye(4)) and k==0: n0=n
            if h is None: break
            en=(n,h);T=h['T']
            if k>=1 and h['adim']<1.: break
        if en: aday.append(en)
        if en and en[0]>.55 and en[1]['adim']<2: break
    if not aday: return dict(iyi=False,n0=n0,n1=None)
    n1,h=max(aday,key=lambda a:a[0]);h['D']=np.linalg.inv(h['T'])@T0;yay=len(np.unique((h['uv']//[M.W/4,M.H/3]).astype(int)@[3,1]));h.update(n0=n0,n1=n1,yay=yay,iyi=bool(h['adim']<3 and h['n']>=250 and h['oran']>.5 and yay>=7 and n1>.4))
    s=np.random.default_rng(0).permutation(h['n'])[:400];p=c.params;x=(h['uv'][s]-[M.W/2,M.H/2])/M.f;h['X']=h.pop('Xd')[s];h['uv']=np.array(cv2.projectPoints(np.c_[x,np.ones(len(x))],np.zeros(3),np.zeros(3),np.array([[p[0],0,p[2]],[0,p[1],p[3]],[0,0,1]]),np.array(p[4:8]))[0]).reshape(-1,2);return h
def yurut(L):
    D=np.eye(4);O={}
    for n in L:
        i,c=M.r.find_image_with_name(n),None;q=kare(n);h=oturt(q,D);c0=np.append(q[0].projection_center(),1);u=M.g*M.Q@c0[:3]+M.d;O[n]=h
        if 'D' in h: k=M.g*M.Q@((h['D']@c0)[:3]-c0[:3])*100;h['kay']=k
        if h['iyi']: D=h['D']
        print(f"[{time.time()-M.t0:4.0f}] {n} yer {u.round(1)} "+(f"{'IYI' if h['iyi'] else 'zayif'} n {h['n']} oran {h['oran']:.2f} yay {h['yay']} adim {h['adim']:.1f} ncc {h['n0'] or 0:.2f}->{h['n1']:.2f} kayma {k.round(1)} toplam {np.linalg.norm(k):.1f}" if 'D' in h else 'YOK'),flush=True)
    return O
M.ozn=lambda b:None;kare=M.kare
if __name__=='__main__':
    L=[]
    for x in AR[3].split(','):
        v,a,k,*ar=x.split(':');h=[n for n in sorted(i.name for i in M.r.images.values() if i.name.startswith(v+'/')) if not ar or int(ar[0].split('-')[0])<=int(n.split('/')[-1][:6])<=int(ar[0].split('-')[1])][int(k)::int(a)];y=(len(h)+1)//2;L+=[h[:y],h[y:]] if len(h)>30 else [h]
    O={}
    with ThreadPoolExecutor(3) as h:
        for k in h.map(yurut,L): O.update(k)
    pickle.dump(O,open(AR[2],'wb'));print('BITTI iyi',sum(v['iyi'] for v in O.values()),'/',len(O),round(time.time()-M.t0))
