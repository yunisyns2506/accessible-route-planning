"""Bölge başına görünürlük katkısı. kat_aday.py hazirla | kat_aday.py olc <sira> <bakis> [tohum]"""
from vr_ortak import *
from kat_bolge import K
from scipy import ndimage as nd
import json,time
Y=O+'kat/';os.makedirs(Y,exist_ok=True);AD=list(K);SX,SZ,S=-75.,-55.,.2
SINIF={'Derslik 4':(-11.9,9.4,-7.6,7.0),'Derslik 3':(-11.9,9.4,-36,-21.4),'Derslik 1':(-62.6,-41,35.9,50.2)}
def hazirla():
    M=np.load(V+'tam.npy',mmap_mode='r')[:,:23];M=np.ascontiguousarray(M,'f4');np.save(Y+'tam23.npy',M)
    o=B.opk(M);k=(o>.3)&(M[:,1]>.5)&(M[:,1]<1.9);h,_,_=np.histogram2d(M[k,2],M[k,0],bins=(int(115/S),int(105/S)),range=((SZ,60),(SX,30)),weights=o[k])
    dolu=nd.binary_dilation(h>6,iterations=1);R='C:/spirula/is/bir/content/drive/MyDrive/Hafta 11 Test/cekim/';C=np.concatenate([np.array(json.load(open(R+a+'/yerlesim.json',encoding='utf8'))['kameralar']) for a in('ortak','kat25')]);C=np.concatenate([C,[[x,1.5,9.5] for x in np.arange(-11,15,.5)]])
    out={}
    for a,(x0,x1,z0,z1) in K.items():
        i0,i1,j0,j1=[int(round(v)) for v in((z0-SZ)/S,(z1-SZ)/S,(x0-SX)/S,(x1-SX)/S)];m=np.zeros_like(dolu)
        if a.startswith('Derslik'): m[i0+2:i1-2,j0+2:j1-2]=True
        else:
            m[i0:i1,j0:j1]=~dolu[i0:i1,j0:j1];l,n=nd.label(m);ci=((C[:,2]-SZ)/S).astype(int);cj=((C[:,0]-SX)/S).astype(int);u=np.unique(l[ci,cj]);m=np.isin(l,u[u>0])
        out[a]=np.argwhere(m);print(f'{a:20} serbest {m.sum()*S*S:6.1f} m2 / kutu {(x1-x0)*(z1-z0):6.1f}')
    np.savez(Y+'serbest.npz',**out)
def kam_b(b,r,W,H,tas=.8):
    F=np.load(Y+'serbest.npz')[b];i,j=F[r.integers(len(F))];x0,x1,z0,z1=K[b];x,z=SX+(j+r.random())*S,SZ+(i+r.random())*S
    if not b.startswith('Derslik'):                                                      # sınırda taşma: geçişte sıçrama olmasın
        if x1-x0>z1-z0: x+=r.uniform(-tas,tas)*(min(x-x0,x1-x)<1.5)
        else: z+=r.uniform(-tas,tas)*(min(z-z0,z1-z)<1.5)
    kur=.41 if (b=='Derslik 4' and x<-10) or (b=='Derslik 3' and x<-9.9) or (b=='Derslik 1 dogu' and x>-43.4) else 0
    g=np.array([x,r.uniform(1.2,1.85)+kur,z]);a=r.uniform(0,2*np.pi);e=np.clip(r.normal(-.1,.28),-1,.6)
    return B.bak(g,g+np.array([np.cos(a),np.tan(e),np.sin(a)]),W=W,H=H,fov=95,ayna=True)
def aday(b,M):
    x,z=M[:,0],M[:,2];k=np.ones(len(M),bool);x0,x1,z0,z1=K[b]
    for a,(p,q,s,t) in SINIF.items():
        if b.startswith(a): continue
        kom=not b.startswith('Derslik') and x1>p-2 and x0<q+2 and z1>s-3 and z0<t+3
        if not kom: k&=~((x>p)&(x<q)&(z>s)&(z<t))
    if b.startswith('Derslik'): k&=(x>x0-30)&(x<x1+30)&(z>z0-22)&(z<z1+22)
    return np.flatnonzero(k)
if __name__=='__main__':
    if sys.argv[1]=='hazirla': hazirla()
    else:
        b=AD[int(sys.argv[2])];N=int(sys.argv[3]);th=int(sys.argv[4]) if len(sys.argv)>4 else 1;t0=time.time();M=np.load(Y+'tam23.npy',mmap_mode='r');i=aday(b,M);P=np.ascontiguousarray(M[i],'f4');r=np.random.default_rng(1000*th+int(sys.argv[2]))
        top=np.zeros(len(i));enc=np.zeros(len(i),'f4')
        for _ in range(N): a=np.zeros(len(i),'f4');B.ciz(P,kam_b(b,r,520,460),agir=a);top+=a;np.maximum(enc,a,out=enc)
        g=np.flatnonzero(enc>1e-3);np.savez(Y+f'kat_{int(sys.argv[2]):02d}_{th}.npz',i=i[g].astype('i4'),top=top[g].astype('f4'),enc=enc[g],n=N);print(f'{b:20} aday {len(i)} gorunen {len(g)} {time.time()-t0:.0f} s',flush=True)
