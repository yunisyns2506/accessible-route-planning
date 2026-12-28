"""Yeni karelerin rengini eskilere eşitler: python renk_coz.py <yerleştirilmiş model> <eski kare kökü> <yeni kare kökü> <çıktı kazanc.json>
Aynı 3B noktanın eski ve yeni karelerdeki rengi doğrusal ışıkta karşılaştırılır. Eski kareler sabittir (kazanç 1).
Her yeni kareye b,g,r kazancı bulunur; ardışık karelerin kazancı yumuşak değişir, eskiyle bağı olmayan yerde komşularından taşınır."""
import json,sys
from pathlib import Path
import cv2,numpy as np,pycolmap,scipy.sparse as sp
from scipy.sparse.linalg import spsolve
cv2.setNumThreads(2);M,EK,YK,CIK=sys.argv[1:5];r=pycolmap.Reconstruction(M);lin=lambda c:np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
I=sorted([i for i in r.images.values() if i.has_pose],key=lambda i:i.name);yeni=[i for i in I if not i.name.startswith('eski/')];no={i.image_id:k for k,i in enumerate(yeni)};ob=[]
for z,i in enumerate(I):
    q=[(p.xy,p.point3D_id) for p in i.points2D if p.has_point3D()]
    if not q: continue
    e=i.name.startswith('eski/');f=Path(EK)/i.name[5:].replace('~','/') if e else Path(YK)/i.name;im=cv2.imread(str(f),cv2.IMREAD_REDUCED_COLOR_4);assert im is not None,f
    W=r.cameras[i.camera_id].width;im=cv2.GaussianBlur(im,(0,0),3)/255.;xy=(np.array([a for a,_ in q])*im.shape[1]/W).astype(int);c=im[np.clip(xy[:,1],0,im.shape[0]-1),np.clip(xy[:,0],0,im.shape[1]-1)];w=((c>.05)&(c<.9)).all(1)
    n=int(w.sum());ob.append(np.c_[np.full(n,-1 if e else no[i.image_id]),np.array([b for _,b in q])[w].astype(float),np.log(lin(c[w]))])
    if z%400==0: print(z,'/',len(I),flush=True)
B=np.concatenate(ob);u,p=np.unique(B[:,1].astype(np.int64),return_inverse=True);k=B[:,0].astype(int);x=B[:,2:];nY=len(yeni);nP=len(u);es=k<0
vid=np.array([i.name.split('/')[0] for i in yeni]);kar=np.array([int(i.name.split('/')[1][:6]) for i in yeni]);g=np.zeros((nY,3));w=np.ones(len(B));ES=12.  # eski gözlemin ağırlığı
kom=[(a,a+1) for a in range(nY-1) if vid[a]==vid[a+1]];Dk=sp.csr_matrix((np.r_[np.ones(len(kom)),-np.ones(len(kom))],(np.r_[range(len(kom)),range(len(kom))],np.r_[[a for a,_ in kom],[b for _,b in kom]])),(len(kom),nY));yum=80/np.maximum(1,np.array([kar[b]-kar[a] for a,b in kom])/8.)
for tur in range(12):   # nokta renkleri yok edilerek yalnız kare kazançları çözülür; aykırı gözlemler her turda zayıflatılır
    W=w*np.where(es,ES,1.);T=np.bincount(p,W,nP);m=~es;A=sp.csr_matrix((W[m],(k[m],p[m])),(nY,nP));d=np.bincount(k[m],W[m],nY);N=sp.diags(d)-A@sp.diags(1/np.maximum(T,1e-9))@A.T+Dk.T@sp.diags(yum)@Dk+sp.eye(nY)*2.
    L=np.stack([np.bincount(p,W*x[:,c],nP)/np.maximum(T,1e-9) for c in range(3)],1);b=np.stack([-np.bincount(k[m],W[m]*(x[m,c]-L[p[m],c]),nY) for c in range(3)],1);g=np.stack([spsolve(N.tocsc(),b[:,c]) for c in range(3)],1)
    y=x+np.where(es[:,None],0,g[np.maximum(k,0)]);L=np.stack([np.bincount(p,W*y[:,c],nP)/np.maximum(T,1e-9) for c in range(3)],1);h=np.abs(y-L[p]).max(1);w=1/np.maximum(h/.1,1)**2
G=np.exp(g)
srgb=lambda c:np.where(c<=.0031308,c*12.92,1.055*np.clip(c,1e-9,None)**(1/2.4)-.055);rap={}
eo=np.stack([np.bincount(p[es],x[es,c],nP)/np.maximum(np.bincount(p[es],minlength=nP),1) for c in range(3)],1);var=np.bincount(p[es],minlength=nP)>0
for a in np.unique(vid):
    s=~es;s[~es]=vid[k[~es]]==a;s&=var[p];f=lambda q:np.abs(srgb(np.exp(q))-srgb(np.exp(eo[p[s]]))).max(1)*255;q=vid==a
    rap[a]={'kare':int(q.sum()),'eskiyle ortak gozlem':int(s.sum()),'fark/255 once':round(float(np.median(f(x[s]))),1) if s.any() else None,'fark/255 sonra':round(float(np.median(f(x[s]+g[k[s]]))),1) if s.any() else None,'kazanc bgr %5':np.percentile(G[q],5,0).round(2).tolist(),'kazanc bgr %50':np.percentile(G[q],50,0).round(2).tolist(),'kazanc bgr %95':np.percentile(G[q],95,0).round(2).tolist()}
print(json.dumps(rap,ensure_ascii=False,indent=1));json.dump({v:{f'{n:06d}':[round(float(c),4) for c in G[z]] for z,n in enumerate(kar) if vid[z]==v} for v in np.unique(vid)},open(CIK,'w'));json.dump(rap,open(str(CIK).replace('.json','_rapor.json'),'w'),ensure_ascii=False,indent=1);print('RENK COZULDU',CIK)
