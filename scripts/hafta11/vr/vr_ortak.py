"""VR bölgeleri: ortak tanımlar"""
import sys,os;sys.path.insert(0,os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'birlestirme/onarim'))
from ortak import *
O='C:/spirula/is/son2/';V=O+'vr/';os.makedirs(V,exist_ok=True)
# göz kutuları: kullanıcının durabileceği yerler (x0,x1,z0,z1); yükseklik 1,1-1,9 m (kürsüde +0,4)
BOLGE={'d4_sinif':[(-11.4,9.0,-6.7,6.9)],'d4_koridor':[(-12.0,11.3,8.1,10.6)]}
def goz(b,r):
    k=BOLGE[b];a=np.array([(x1-x0)*(z1-z0) for x0,x1,z0,z1 in k]);x0,x1,z0,z1=k[r.choice(len(k),p=a/a.sum())];x=r.uniform(x0,x1);return np.array([x,r.uniform(1.1,1.9)+(.41 if b=='d4_sinif' and x<-10 else 0),r.uniform(z0,z1)])
def kam(b,r,W,H):
    g=goz(b,r);a=r.uniform(0,2*np.pi);e=np.clip(r.normal(-.12,.3),-1.1,.7);return B.bak(g,g+np.array([np.cos(a),np.tan(e),np.sin(a)]),W=W,H=H,fov=95,ayna=True)
def psnr(a,b): return float(-10*np.log10(np.mean((np.clip(a[...,:3],0,1)-np.clip(b[...,:3],0,1))**2)+1e-12))
