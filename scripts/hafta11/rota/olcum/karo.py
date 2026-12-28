# Sarı karoların aralığını 12 bölgede ölçer (tekrar eden desenin frekansından) -> karo.json
from kenar import *
import json
K=[('Halka doğu, asansör – D3',2,-17.6,-21.0,-10.2),('Halka doğu, orta',2,-17.9,-4.5,8),('Halka doğu, kuzey',2,-18.0,11.5,32),('Derslik 3 koridoru',0,-19.15,-16.5,14),('Derslik 4 koridoru',0,9.7,-16.5,14),('Orta köprü',0,4.7,-34,-19),('Halka batı, güney',2,-34.95,-13,3.5),('Halka batı, orta',2,-35.1,6,20),('Halka batı, kuzey',2,-35.2,21.0,32.8),('Kuzey köprüsü',0,33.6,-34,-19),('Derslik 1 koridoru',0,33.45,-64,-37),('Derslik 2 koridoru',0,4.5,-64,-37)]
px=.005;f=np.linspace(1/.33,1/.27,1501);o=[];rng=np.random.default_rng(1);PEN=int(2.4/px)
t=np.arange(PEN)*px;F=np.exp(-2j*np.pi*np.outer(f,t))*np.hanning(PEN);f2=np.concatenate([np.linspace(1.6,2.3,60),np.linspace(4.4,5.4,60)]);F2=np.exp(-2j*np.pi*np.outer(f2,t))*np.hanning(PEN)
for ad,e,s0,a,b in K:
    if e==0: im=ciz(X,Z,Y,a,b,s0-.6,s0+.6,-.35,.35,1,px=px)
    else: im=ciz(X,Z,Y,s0-.6,s0+.6,a,b,-.35,.35,1,px=px).transpose(1,0,2)[:,::-1]
    q=im.astype('f4');y=(q[...,1]+q[...,2])/2-q[...,0];A=[]
    for i in range(0,y.shape[1]-PEN+1,PEN//2):
        w=y[:,i:i+PEN];sat=G(w.mean(1),.03/px);c=int(np.argmax(sat));k=w[max(0,c-26):c+27];s=k.mean(0);s=s-G(s,.35/px);p=np.abs(F@s)**2;ip=int(np.argmax(p));kon=p[ip]/(np.median(np.abs(F2@s)**2)+1e-9)
        if 0<ip<len(f)-1 and kon>8: A.append(p/p.sum())
    A=np.array(A);
    if len(A)<2: print(ad,'yetersiz',len(A),sat.max());o.append((ad,None,None,len(A)));continue
    p=1/f[np.argmax(A.sum(0))];B=[1/f[np.argmax(A[rng.integers(0,len(A),len(A))].sum(0))] for _ in range(300)];tek=1/f[np.argmax(A,1)]
    o.append((ad,p*100,float(np.std(B)*100),len(A)));print(f'{ad:28s} {p*100:6.2f} ± {np.std(B)*100:.2f} cm  pencere {len(A)}  tek tek ortanca {np.median(tek)*100:.2f}  çeyrek {np.percentile(tek,[25,75])*100}',flush=True)
json.dump(o,open('karo.json','w'),ensure_ascii=False);v=np.array([x[1] for x in o if x[1]]);print('ortalama',v.mean().round(2),'sapma',v.std(ddof=1).round(2),'aralık',v.min().round(2),v.max().round(2))
