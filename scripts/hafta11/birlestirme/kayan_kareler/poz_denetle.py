import sys,os,json,time,cv2,numpy as np
sys.path.insert(0,'C:/spirula/is/bir/content');os.chdir('C:/spirula/is/bir/content')
import kat_birlestir as B,pycolmap
b0=time.time()
J=json.load(open('C:/spirula/is/yer_ortak.json'))['sfm_unity'];g,Q,d=J['g'],np.array(J['Q']),np.array(J['d'])
T=json.load(open('C:/spirula/ortak/outputs/ortak/scene_transform.json'));print({k:str(v)[:160] for k,v in T.items()})
r=pycolmap.Reconstruction('C:/spirula/is/tam/yerlesim2/son');P=B.oku('C:/spirula/yedek/step-000172000.ckpt/splat.ply')
S=T.get('scale',1.);tr=np.array(T.get('translation',T.get('center',[0,0,0])),float).ravel()
c0=np.array([i.projection_center() for i in r.images.values() if i.name.startswith('halka1')]);print('splat',P[:,:3].min(0),np.median(P[:,:3],0),'kamera',np.median(c0,0),round(time.time()-b0))
if len(sys.argv)>1 and sys.argv[1]=='bak': sys.exit()
W,H=960,540;f=438.
K=np.array([[f,0,W/2],[0,f,H/2],[0,0,1]])
I={i.name:i for i in r.images.values()}
def sec(on,sn): 
    L=[n for n in I if n.startswith(on)];x=np.array([int(n.split('/')[-1].split('_')[0]) for n in L]);return [L[int(abs(x-s).argmin())] for s in sn]
A=sec('halka1/',[100,400,700,900])+sec('h1_25/',[int(s*30) for s in (5,15,23,33,42,47,50,53,58,64,70,79,90,104,116,130,145,166,195,210,222,234,250,285,304)])+sec('d4_25/',[300,900,1600,2400,3200,4000])
def yer(n): return ('C:/spirula/is/tam/im/%s/%s.jpg'%(n.split('/')[0],n.split('/')[-1][:6])) if '_25/' in n else 'C:/spirula/ortak/veri/ortak/images/'+n
cl=cv2.createCLAHE(3,(8,8));sf=cv2.SIFT_create(4000,contrastThreshold=.01);cams=[];G=[]
for n in A:
    i=I[n];c=r.cameras[i.camera_id];b=cv2.imread(yer(n));s=b.shape[1]/c.width;p=c.params
    G.append(cv2.undistort(b,np.array([[p[0]*s,0,p[2]*s],[0,p[1]*s,p[3]*s],[0,0,1]]),np.array(p[4:8]),None,K) if False else cv2.remap(b,*cv2.initUndistortRectifyMap(np.array([[p[0]*s,0,p[2]*s],[0,p[1]*s,p[3]*s],[0,0,1]]),np.array(p[4:8]),None,K,(W,H),cv2.CV_32FC1),cv2.INTER_AREA))
    q=i.cam_from_world().matrix();cams.append((q[:,:3].astype('f4'),q[:,3].astype('f4'),f,W,H))
print('kareler',round(time.time()-b0),flush=True);say=[]
for n,cam,b in zip(A,cams,G):
    o,z=B.ciz(P,cam);im=(np.clip(o[...,:3],0,1)*255).astype('u1')[...,::-1].copy()
    k1,d1=sf.detectAndCompute(cl.apply(cv2.cvtColor(im,6)),None);k2,d2=sf.detectAndCompute(cl.apply(cv2.cvtColor(b,6)),None)
    m=[x for x,y in cv2.BFMatcher().knnMatch(d1,d2,2) if x.distance<.8*y.distance];a=np.array([k1[x.queryIdx].pt for x in m]);e=np.array([k2[x.trainIdx].pt for x in m])
    s=np.linalg.norm(a-e,axis=1)<80;a,e=a[s],e[s];al=o[...,3];iz=(a-.5).round().astype(int).clip(0,[W-1,H-1]);zz=z[iz[:,1],iz[:,0]];s=(al[iz[:,1],iz[:,0]]>.9)&(zz>.3)&(zz<25);a,e,zz=a[s],e[s],zz[s]
    if len(a)<12: print(n,'az eslesme',len(a));continue
    X=np.c_[(a-[W/2,H/2])/f*zz[:,None],zz];ok,rv,tv,inl=cv2.solvePnPRansac(X.astype('f8'),e.astype('f8'),K,None,iterationsCount=3000,reprojectionError=2.5)
    if not ok or inl is None or len(inl)<10: print(n,'PnP yok',len(a));continue
    inl=inl.ravel();rv,tv=cv2.solvePnPRefineLM(X[inl],e[inl],K,None,rv,tv);R=cv2.Rodrigues(rv)[0];dc=-R.T@tv.ravel();dw=cam[0].T@dc;du=g*Q@dw
    cw=g*Q@I[n].projection_center()+d;print(n,'yer',cw.round(1),'icte',len(inl),'/',len(a),'kayma cm (x,y,z)',(du*100).round(1),'toplam',round(np.linalg.norm(du)*100,1),'aci',round(np.degrees(np.linalg.norm(rv)),2),'piksel',round(float(np.median(np.linalg.norm(a[inl]-e[inl],axis=1))),1),flush=True)
    say.append((n,np.hstack([im,b])))
    if '001407' in n or '006662' in n: cv2.imwrite(f"{sys.argv[1]}_{n.split('/')[-1][:6]}.jpg",np.hstack([im,b]))
print('sure',round(time.time()-b0))
