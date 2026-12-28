# C# Dijkstra'sını bağımsız bir uygulamayla (SciPy) karşılaştırır: aynı ağırlıklar, aynı komşuluk; sonra rotaların
# duvara ya da eşyaya girip girmediğine 5 cm arayla bakar. Kullanım: python dogrula.py <kat_rota klasörü> <rotalar.json>
import json,os,struct,sys,numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
b=open(os.path.join(sys.argv[1],'kat_rota.bytes'),'rb').read();NX,NZ=struct.unpack('<ii',b[4:12]);x0,z0,h=struct.unpack('<fff',b[12:24]);n=NX*NZ;A=np.frombuffer(b[24:],'u1').reshape(3,NZ,NX);tur=A[0];ay=A[1]*.02;as_=A[2]*.02
J=json.load(open(os.path.join(sys.argv[1],'kat_rota_bilgi.json'),encoding='utf-8'))
P=dict(Yuruyen=(.25,.5,.4,1,0,50),Sandalye=(.35,.75,1.2,1,1,70),SandalyeKati=(.45,.75,1.2,1,1,90),Yontem1=(.2,.2,0,1,0,0))
X=x0+(np.arange(NX)+.5)*h;Z=z0+(np.arange(NZ)+.5)*h;XX,ZZ=np.meshgrid(X,Z)
def agirlik(p):
    e,r,d,s,by,kc=P[p];a=as_ if by else ay;w=np.ones((NZ,NX))
    w=np.where(a<r,w+d*(r-a)/max(.01,r-e),w);w=np.where((tur!=2)&(s>1),w*s,w);w=np.where(tur==4,w*1.5,w);w[a<e]=np.inf
    k=(tur==5)|(tur==6);w[k]=(1+(.45-np.minimum(.45,a))*2)[k];w[k&(a<=.05)]=np.inf
    enu=np.full((NZ,NX),2.);eks=np.zeros((NZ,NX));boy=np.zeros((NZ,NX))   # kapı ekseninden sapma: içeride 15, yanında 25 cm
    for q in J['kapilar']:
        dd=np.hypot(XX-q['x'],ZZ-q['z']);m=dd<enu;enu[m]=dd[m];eks[m]=np.abs((XX-q['x'])*q['iz']-(ZZ-q['z'])*q['ix'])[m];boy[m]=np.abs((XX-q['x'])*q['ix']+(ZZ-q['z'])*q['iz'])[m]
    w[((tur==6)&(eks>.151))|((tur==5)&(eks>.2+1.2*np.maximum(0,boy-.55)))]=np.inf
    for q in J['kapilar']:
        if q['genislik_cm']<kc: w[(tur==6)&(np.hypot(XX-q['x'],ZZ-q['z'])<1.2)]=np.inf
    w[tur==0]=np.inf
    if by: w[(tur==3)|(tur==4)]=np.inf
    return w
def graf(w):
    f=np.isfinite(w);r=[];c=[];v=[];ix=np.arange(n).reshape(NZ,NX);W=np.where(f,w,0)
    for di,dj in((0,1),(1,0),(1,1),(1,-1)):
        s=(slice(0,NZ-di),slice(max(0,-dj),NX-max(0,dj)));t=(slice(di,NZ),slice(max(0,dj),NX+min(0,dj)))
        ok=f[s]&f[t]
        if di and dj: ok&=f[s[0],t[1]]&f[t[0],s[1]]
        r.append(ix[s][ok]);c.append(ix[t][ok]);v.append((h*np.hypot(di,dj)*.5*(W[s]+W[t]))[ok])
    r,c,v=map(np.concatenate,(r,c,v));return csr_matrix((v,(r,c)),shape=(n,n)),f
d=json.load(open(sys.argv[2],encoding='utf-8'));enb=0;say=0
for p in P:
    w=agirlik(p);G,f=graf(w)
    for bas in('ASANSOR','D1','D3','D4'):
        R=[r for r in d if r['yontem']==p and r['bas']==bas and r['bulundu'] and r['uz']>1]
        if not R: continue
        cz=lambda q:int((q[1]-z0)/h)*NX+int((q[0]-x0)/h)
        dist=dijkstra(G,directed=False,indices=cz(R[0]['cizgi'][:2]))
        for r in R: 
            m=dist[cz(r['cizgi'][-2:])];say+=1;q=abs(m-r['mal'])/max(m,.1);enb=max(enb,q);q>1e-3 and print('FARK',p,bas,r['hedef'],m,r['mal'],r['cizgi'][:2],r['cizgi'][-2:])
print('karsilastirilan rota',say,'en buyuk goreli maliyet farki',enb)
# rota çizgisi yalnız yürünebilir hücrelerden geçmeli (en kısa yol karşılaştırması hariç)
nok=kotu=rot=0
for r in d:
    c=np.array(r['cizgi']).reshape(-1,2)
    if r['yontem']=='Yontem1' or len(c)<2: continue
    rot+=1
    for p,q in zip(c,c[1:]):
        t=np.linspace(0,1,max(2,int(np.hypot(*(q-p))/.05)+1))[:,None];u=p+(q-p)*t
        k=tur[((u[:,1]-z0)/h).astype(int),((u[:,0]-x0)/h).astype(int)];nok+=len(k);kotu+=int(((k==0)|(k==7)).sum())
print('rota',rot,'örnek nokta',nok,'duvara ya da eşyaya giren',kotu)
