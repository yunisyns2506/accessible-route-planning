# Kat modelinden duvara tam karşıdan bakan, perspektifsiz görüntü üretir (önce orto.c derlenmeli)
import ctypes,os,cv2,numpy as np
from oku import yukle
L=ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)),'liborto.so'));fp=np.ctypeslib.ndpointer(np.float32,flags='C')
L.ciz.argtypes=[ctypes.c_int]+[fp]*9+[ctypes.c_int]*2+[fp]*2
D=yukle();P=D['p'].astype('f4')/1e4
def kov(d,isaret=(1,1,1)):
    q=d['q'].astype('f4');q/=np.linalg.norm(q,axis=1,keepdims=True)+1e-9;w,x,y,z=q.T;s=np.exp(d['s'].astype('f4')/23-10+.02)
    R=np.stack([1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y),2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x),2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)],1).reshape(-1,3,3)
    M=R*s[:,None,:];return M@M.transpose(0,2,1)
def ciz(U,V,W,u0,u1,v0,v1,w0,w1,on,px=.005,aen=.1,pay=.3,fon=(89,0,89)):
    """U,V: resim eksenleri (vektör), W: derinlik ekseni. w0..w1 dilimi. on=+1: w büyük olan önde"""
    U,V,W=(np.asarray(a,'f4') for a in(U,V,W));a=P@U;b=P@V;c=P@W
    m=(a>u0-pay)&(a<u1+pay)&(b>v0-pay)&(b<v1+pay)&(c>w0)&(c<w1)&(D['a']>aen*255);k=np.where(m)[0]
    k=k[np.argsort(-on*c[k])];d=D[k];K=kov(d);uu=np.einsum('i,nij,j->n',U,K,U)/px**2+.15;vv=np.einsum('i,nij,j->n',V,K,V)/px**2+.15;uv=np.einsum('i,nij,j->n',U,K,V)/px**2
    uv=-uv;det=uu*vv-uv*uv;G,H=round((u1-u0)/px),round((v1-v0)/px);im=np.zeros((H,G,3),'f4');T=np.ones((H,G),'f4');f=lambda t:np.ascontiguousarray(t,'f4')
    L.ciz(len(k),f((a[k]-u0)/px),f((v1-b[k])/px),f(vv/det),f(-uv/det),f(uu/det),f(np.minimum(3*np.sqrt(uu),400)),f(np.minimum(3*np.sqrt(vv),400)),f(d['a']/255.),f(d['c']/255.),G,H,im,T)
    return np.clip(im[...,::-1]*255+T[...,None]*np.array(fon,"f4"),0,255).astype('u1')
def cetvel(im,u0,v1,px,adim=.1,ana=.5):
    o=im.copy();h,w=o.shape[:2]
    for i in range(int(np.ceil(u0/adim)),int((u0+w*px)/adim)+1):
        x=int((i*adim-u0)/px);A=abs(round(i*adim/ana)*ana-i*adim)<1e-6;cv2.line(o,(x,0),(x,h if A else 10),(0,0,255) if A else (0,160,255),1)
        if A: cv2.putText(o,f'{i*adim:.1f}',(x+2,h-6),0,.45,(255,0,0),1,cv2.LINE_AA)
    for i in range(int(np.ceil((v1-h*px)/adim)),int(v1/adim)+1):
        y=int((v1-i*adim)/px);A=abs(round(i*adim/ana)*ana-i*adim)<1e-6;cv2.line(o,(0,y),(w if A else 10,y),(0,0,255) if A else (0,160,255),1)
        if A: cv2.putText(o,f'{i*adim:.1f}',(12,y-3),0,.45,(255,0,0),1,cv2.LINE_AA)
    return o
X,Y,Z=(1,0,0),(0,1,0),(0,0,1)
