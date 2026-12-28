from duz import *
from scipy.ndimage import gaussian_filter as gf,median_filter as mf
O='C:/spirula/is/son2/';d=np.load(O+'d4.npz');K,S=d['K'],d['S'];C=np.load(O+'k4_ham.npy');G=np.load(O+'d4_ham.npy');T=np.load(O+'d4_duvar_renk.npz')
zw=lambda x:7.735+.0113*x;X0,X1=-12.6,10.2;L0,L1,YU=-11.4,9.66,4.15
KAPI=[(-7.12,-5.38,2.27),(-.11,1.9,2.27),(7.03,9.17,2.27)]                        # x0,x1,üst
ESYA=[(5.0,6.55,0,.74),(-2.65,-.62,0,.74),(-4.6,-2.88,0,.56),(-9.78,-7.93,0,.79),(-7.76,-7.6,1.1,1.28),(-9.41,-8.0,1.61,2.05)]  # petek, pano, düğme, yazı
def renk():
    X,Y,D=T['X'],T['Y'],np.nan_to_num(T['D']).astype(float);gx,gy=np.meshgrid(X,Y);w=(gx>L0-.05)&(gx<9.5)&(gy>.06)&(gy<3.6)
    for a,b,u in KAPI: w&=~((gx>a-.1)&(gx<b+.1)&(gy<u+.1))
    for a,b,v,u in ESYA: w&=~((gx>a-.1)&(gx<b+.1)&(gy>v-.1)&(gy<u+.1))
    D=mf(D,(3,9,1));s=(1.2,14,0);n=gf(D*w[...,None],s);m=gf(w.astype(float)[...,None],s);k=n/np.maximum(m,1e-9)
    s=(4,30,0);y=gf(D*w[...,None],s)/np.maximum(gf(w.astype(float)[...,None],s),1e-12);a=np.clip(m/.05,0,1);return X,Y,k*a+y*(1-a)
def levha(ad=.04):
    X,Y,k=renk();x,y=np.meshgrid(np.arange(L0,L1,ad),np.arange(.0,YU,ad));x,y=x.ravel(),y.ravel();m=np.ones(len(x),bool)
    for a,b,u in KAPI: m&=~((x>a+.1)&(x<b-.1)&(y<u-.07))
    x,y=x[m],y[m];from scipy.ndimage import map_coordinates as mc
    r=np.stack([mc(k[...,i],[(y-Y[0])/.05,(x-X[0])/.05],order=1,mode='nearest') for i in range(3)],1);P=np.zeros((len(x),K.shape[1]),'f4')
    P[:,0],P[:,1],P[:,2]=x,y,zw(x);P[:,3:6]=(r-.5)/B.C0;P[:,6]=5;P[:,7:9]=np.log(ad*.75);P[:,9]=np.log(.003);P[:,10]=1;return P
def yap():
    n=np.array([-.0113,1.]);n/=np.linalg.norm(n);c=(np.array([0,7.735]),np.array([-1.,-.0113]),-n)
    g=G[(G[:,0]>S[:,0].min()-.1)&(G[:,0]<S[:,0].max()+.1)];Y,i1=oda_al(g,c,-99,99,-.16,.17,.9,99);Y,i1=incelt(Y,uz(Y,c),.14,c[2],k=3.2);uy=uz(Y,c);Y,i5=bol(Y,(uy<.45)&(np.exp(Y[:,7:10]).max(1)>.12),.12);print('sinif duvari bolunen',i5)
    ic=(K[:,0]>X0)&(K[:,0]<X1)&(K[:,2]>6)&(K[:,2]<8.6);k=C[(C[:,0]>X0)&(C[:,0]<X1)&(C[:,2]>6.6)&(C[:,2]<8.6)].copy();x,y,u=k[:,0],k[:,1],k[:,2]-zw(k[:,0])
    kap=np.zeros(len(k),bool);esy=kap.copy()
    for a,b,h in KAPI: kap|=(x>a)&(x<b)&(y<h)
    for a,b,v,h in ESYA: esy|=(x>a)&(x<b)&(y>v)&(y<h)
    duv=(x>L0)&(x<L1)&(y<3.65)&~kap;sil=duv&(((y>.04)&~esy&(u<.30))|((y<=.04)&(u<-.1))|(esy&(u<-.12)));r=.5+B.C0*k[:,3:6];s=np.exp(k[:,7:10]).max(1);yz=esy&(y>1);sil|=yz&~(((r[:,0]>r[:,1]+.3)&(r[:,0]>.5)|((r.min(1)>.45)&((y<1.4)|((y>1.66)&(y<1.93)&(x<-8.2)&(x>-9.38)))))&(s<.15));sil|=esy&~yz&(((r.max(1)<.45)&(s>.04))|(s>.4))
    for a,b,h in KAPI: sil|=kap&(y>.04)&(((x>a-.01)&(x<a+.09))|((x>b-.09)&(x<b+.01))|((y>h-.06)&(x>a)&(x<b)))&(r.max(1)<.55)
    k,u,kap,esy=k[~sil],u[~sil],kap[~sil],esy[~sil];zem=k[:,1]<=.04;v=np.where(zem,u,np.interp(u,[-1.2,-.3,0,.4,2],[.005,.012,.05,.4,2]));k[:,2]+=(v-u).astype('f4');
    for a,b,h in KAPI:
        q=np.flatnonzero(kap&~zem&(k[:,0]>a)&(k[:,0]<b));k[q]=kutula(k[q],(a,b,None,h))
    for a,b,t0,h in ESYA:
        q=np.flatnonzero(esy&~kap&~zem&(k[:,0]>a)&(k[:,0]<b)&(k[:,1]>t0)&(k[:,1]<h));k[q]=kutula(k[q],(a,b,t0 if t0>0 else None,h),k=2.2 if t0>0 else 1.6)
    q=np.flatnonzero((k[:,0]>=L1)&~zem);k[q],_=incelt(k[q],k[q][:,0]-L1,0.,np.array([1.,0,0]),ince=.004,k=2.5)
    k2,i2=incelt(k[~zem],k[~zem][:,2]-zw(k[~zem][:,0]),.0,n,k=2.5);kz,_=incelt(k[zem],u[zem],-.04,n,k=2.5);L=levha()
    print('sinif',len(S),'->',len(Y),'ince',i1,'| duvar',ic.sum(),'-> silinen',sil.sum(),'kalan',len(k),'levha',len(L))
    R=K[~ic];b=(R[:,2]>-11)&(R[:,2]<7.2)&(R[:,0]<-11)&(R[:,0]>-14.5);q=R[b];print('bati',b.sum(),np.percentile(q[:,0],[1,50,99]).round(2));q,i3=incelt(q,-q[:,0]-12.5,0.,np.array([-1.,0]));R=R.copy();R[b]=q;R,i4=bol(R,(R[:,2]>-11.5)&(R[:,2]<7.4)&(R[:,0]<-12.3)&(R[:,0]>-13.6)&(np.exp(R[:,7:10]).max(1)>.2));print('bolunen',i4);print('bati ince',i3)
    return np.concatenate([R,kz,k2,L]).astype('f4'),Y
if __name__=='__main__':
    K2,Y=yap();np.savez(O+'d4_yeni.npz',K=K2,S=Y);M=[('ESKI',np.concatenate([K,S])),('YENI',np.concatenate([K2,Y]))]
    tablo(M,[('kor duvar',(3.5,1.5,10),(3.5,1.5,7)),('kor boyunca',(-6,1.5,9.8),(6,1.4,7.6)),('kor ters',(9,1.5,9.8),(-4,1.4,7.6)),('kor kapi1',(-9.5,1.5,9.8),(-6.8,1.2,7.2)),('kor kapi1 dogu',(-4.5,1.5,9.8),(-7,1.2,7.2)),('kor yazi',(-8.5,1.5,10),(-8.5,1.5,7))],'d4k.jpg',W=800,H=450)
    tablo(M,[('ic kapi1',(-6.5,1.4,4),(-6.5,1.3,7.4)),('ic kapi2',(1,1.4,4),(1,1.3,7.4)),('ic dogu',(5,1.4,3.5),(5,1.3,7.4)),('ic genel',(-1.3,1.4,0),(-6,1.3,7.6)),('kose',(-8,1.4,3),(-12,1.3,7)),('portre',(-6,1.5,2),(-12,1.6,2))],'d4i.jpg',W=640,H=360)
