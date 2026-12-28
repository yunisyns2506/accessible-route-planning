# Görüntüde renk değişiminin en güçlü olduğu yeri kenar sayar; kenarı sekiz şeritte ayrı ayrı bulur, genişliğin ortancasını verir
from orto import *
from scipy.ndimage import gaussian_filter1d as G
def kenarlar(U,V,W,uy,vb,wd,on,px=.002,sig=.004,pen=.03,parca=8,enk=2.0):
    """uy: beklenen kenar yerleri (m). vb: kenar boyunca bant. Kenarı parca adet alt bantta ayrı ayrı bulur: (ortanca, yayılım, kullanılan)"""
    u0=min(uy)-.12;u1=max(uy)+.12;im=ciz(U,V,W,u0,u1,vb[0],vb[1],wd[0],wd[1],on,px=px).astype('f4');H=im.shape[0];s=[]
    for k in range(parca):
        b=im[k*H//parca:(k+1)*H//parca];pr=np.median(b,0);g=np.linalg.norm(np.stack([G(pr[:,c],sig/px,order=1) for c in range(3)],1),axis=1);r=[]
        for u in uy:
            i0=max(1,int((u-pen-u0)/px));i1=min(len(g)-2,int((u+pen-u0)/px));i=i0+int(np.argmax(g[i0:i1]));a,b_,c=g[i-1],g[i],g[i+1];d=(a-c)/(2*(a-2*b_+c)+1e-9) if i0<i<i1-1 else 0
            r.append(u0+(i+.5+np.clip(d,-1,1))*px if g[i]>enk*np.median(g)+.05 else np.nan)
        s.append(r)
    return np.array(s)
def genislik(ad,gercek,*a,**k):
    s=kenarlar(*a,**k);w=np.abs(s[:,1]-s[:,0])*100;w=w[~np.isnan(w)];m=np.median(w);print(f'{ad:52s} model {m:6.1f}  yayılım ±{1.4826*np.median(abs(w-m)):.1f} ({len(w)})  metre {gercek}  fark {m-gercek:+.1f}  kenar {np.nanmedian(s,0).round(3)}');return m
XN=(-1,0,0);ZN=(0,0,-1)
