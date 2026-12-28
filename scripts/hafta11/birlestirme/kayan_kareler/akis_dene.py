import sys;sys.argv=['x','C:/spirula/is/tam/yerlesim2/son','x','x']
import demirle as M,numpy as np,cv2,time
S='C:/spirula/is/cikti/'
def gr(b): 
    a=cv2.GaussianBlur(M.cl(b).astype('f4'),(0,0),1.5);x=cv2.Sobel(a,5,1,0);y=cv2.Sobel(a,5,0,1);return np.hypot(x,y)
def ncc(a,b,m):
    a,b=np.sqrt(gr(a))[m],np.sqrt(gr(b))[m];return float(np.corrcoef(a,b)[0,1])
def cizim(T): o,z=M.B.ciz(M.P,(T[:3,:3].astype('f4'),T[:3,3].astype('f4'),M.f,M.W,M.H));return (np.clip(o[...,:3],0,1)*255).astype('u1')[...,::-1].copy(),z,o[...,3]
def akis(a,b):
    d=cv2.DISOpticalFlow_create(2);d.setFinestScale(1);d.setPatchSize(12);d.setPatchStride(4);d.setVariationalRefinementIterations(5);return d.calc(a,b,None)
def tur(T,b):
    im,z,al=cizim(T);a1,b1=M.cl(im),M.cl(b);F=akis(a1,b1);G=akis(b1,a1);y,x=np.mgrid[4:M.H-4:6,4:M.W-4:6];x,y=x.ravel(),y.ravel();u=F[y,x];e=np.c_[x,y]+u;ei=e.round().astype(int);ic=(ei[:,0]>=2)&(ei[:,0]<M.W-2)&(ei[:,1]>=2)&(ei[:,1]<M.H-2);x,y,u,e,ei=x[ic],y[ic],u[ic],e[ic],ei[ic]
    g=gr(im);fb=np.linalg.norm(u+G[ei[:,1],ei[:,0]],axis=1);zz=z[y,x];s=(fb<1.)&(al[y,x]>.9)&(zz>.3)&(zz<30)&(g[y,x]>np.percentile(g,55));x,y,e,zz=x[s],y[s],e[s],zz[s]
    X=np.c_[(x+.5-M.W/2)/M.f*zz,(y+.5-M.H/2)/M.f*zz,zz];e=e+.5
    if len(X)<60: return None
    ok,rv,tv,inl=cv2.solvePnPRansac(X,e,M.K,None,iterationsCount=2000,reprojectionError=3.)
    if not ok or inl is None: return None
    inl=inl.ravel();rv,tv=cv2.solvePnPRefineLM(X[inl],e[inl],M.K,None,rv,tv);D=np.eye(4);D[:3,:3]=cv2.Rodrigues(rv)[0];D[:3,3]=tv.ravel();return D@T,len(inl),len(X),np.linalg.norm(tv)*M.g*100
if __name__=='__main__':
    A=sorted(i.name for i in M.r.images.values() if i.name.startswith('h1_25/'));m=np.zeros((M.H,M.W),bool);m[20:-20,20:-20]=1
    for k in (264,1375,1407,1740,1939,2437,2866,3200):
        n=min(A,key=lambda a:abs(int(a.split('/')[-1][:6])-k));i,c,b,_=M.kare(n);T0=np.eye(4);T0[:3]=i.cam_from_world().matrix();T=T0;t=time.time();im,_,_=cizim(T);s=[round(ncc(im,b,m),3)];l=[]
        for q in range(5):
            h=tur(T,b)
            if h is None: l.append('yok');break
            T=h[0];l.append('%d/%d %.1f'%h[1:]);
        im2,_,_=cizim(T);s.append(round(ncc(im2,b,m),3));D=np.linalg.inv(T)@T0;c0=np.append(i.projection_center(),1);print(n,'ncc',s,l,'kayma',(M.g*M.Q@((D@c0)[:3]-c0[:3])*100).round(1),round(time.time()-t,1),flush=True)
        cv2.imwrite(S+'akis_%d.jpg'%k,np.hstack([im,b,im2])[::2,::2])
