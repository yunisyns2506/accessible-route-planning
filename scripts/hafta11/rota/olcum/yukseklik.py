# Platform, basamak ve kürsü yükseklikleri; Derslik 4 kapı ve pencere duvarının yeri (derinlik haritasından)
from kenar import *
def derin(U,V,W,u0,u1,v0,v1,w0,w1,on,px=.01):
    U,V,W=(np.asarray(a,'f4') for a in(U,V,W));a=P@U;b=P@V;c=P@W;m=(a>u0-.3)&(a<u1+.3)&(b>v0-.3)&(b<v1+.3)&(c>w0)&(c<w1)&(D['a']>25);k=np.where(m)[0];k=k[np.argsort(-on*c[k])];d=D[k];K=kov(d)
    uu=np.einsum('i,nij,j->n',U,K,U)/px**2+.15;vv=np.einsum('i,nij,j->n',V,K,V)/px**2+.15;uv=-np.einsum('i,nij,j->n',U,K,V)/px**2;det=uu*vv-uv*uv;Gg,H=round((u1-u0)/px),round((v1-v0)/px);im=np.zeros((H,Gg,3),'f4');T=np.ones((H,Gg),'f4');f=lambda t:np.ascontiguousarray(t,'f4')
    col=np.repeat(c[k][:,None],3,1);L.ciz(len(k),f((a[k]-u0)/px),f((v1-b[k])/px),f(vv/det),f(-uv/det),f(uu/det),f(np.minimum(3*np.sqrt(uu),400)),f(np.minimum(3*np.sqrt(vv),400)),f(d['a']/255.),f(col),Gg,H,im,T)
    z=im[...,0]/(1-T+1e-6);z[T>.3]=np.nan;return z
def yuzey(*a,**k): z=derin(*a,**k);return float(np.nanmedian(z)),float(1.4826*np.nanmedian(abs(z-np.nanmedian(z)))),float(np.isfinite(z).mean())
print('--- D3 basamaklar (yukarıdan görünen yüzey)')
for ad,b in (('güney uç',(-35.4,-34.95)),('kuzey uç',(-22.35,-21.75))):
    z=derin(X,Z,Y,-10.6,-8.0,b[0],b[1],-.5,1.0,1);p=np.nanmedian(z,0);print(ad,' '.join(f'{-10.6+i*.01+.005:.2f}:{p[i]*100:.1f}' for i in range(0,len(p),6)))
print('--- D3 platform/zemin',yuzey(X,Z,Y,-11.2,-10.3,-34,-27,-.5,1,1),yuzey(X,Z,Y,-9.1,-8.0,-34,-27,-.5,1,1))
print('--- D4 platform/zemin',yuzey(X,Z,Y,-11.8,-10.7,-5.5,2.2,-.5,1,1),yuzey(X,Z,Y,-9.6,-8.4,-5.5,2.2,-.5,1,1))
print('--- D1 platform/zemin',yuzey(X,Z,Y,-42.5,-41.6,40.5,47,-.5,1.2,1),yuzey(X,Z,Y,-45.0,-43.8,40.5,47,-.5,1.2,1))
print('--- D3 kürsü üstü',yuzey(X,Z,Y,-10.45,-10.05,-25.55,-25.1,.5,2.2,1))
print('--- D4 duvarlar: kapı duvarı (içten görünen), pencere duvarı; aynı x aralıklarında')
r=[]
for x0,x1,ya in ((-5.3,-4.3,(2.2,2.9)),(-1.9,-.3,(2.2,2.9)),(1.8,2.6,(2.2,2.9)),(5.0,7.0,(2.2,2.9))):
    k=yuzey(X,Y,Z,x0,x1,ya[0],ya[1],5.5,8.2,-1);r.append((x0,x1)+k);print('kapı d.',x0,x1,[round(v,3) for v in k])
q=[]
for x0,x1 in ((5.0,6.0),(1.9,3.4),(-2.2,-.6),(-3.4,-2.0),(-5.7,-3.6),(-8.4,-7.2)):
    k=yuzey(XN,Y,Z,-x1,-x0,1.1,1.6,-8.5,-5.8,1);q.append((x0,x1)+k);print('pencere d.',x0,x1,[round(v,3) for v in k])
