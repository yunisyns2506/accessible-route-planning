"""Yürünebilir alanı ve ölçüm bakışlarını Unity'ye yazar: vr/kat_serbest.bin (20 cm hücre), vr/kat_poz.csv (bölge,x,y,z,yaw,pitch)"""
from kat_aday import *
import struct
from scipy import ndimage as nd
P='C:/spirula/is/son2/vr/kat_paketi/';F=np.load(Y+'serbest.npz');G=np.zeros((int(115/S),int(105/S)),bool)
for a in AD: f=F[a];G[f[:,0],f[:,1]]=True
# kapılar ve bölge kutuları arasındaki geçitler
for x0,x1,z0,z1 in[(-7.3,-5.2,6.4,8.4),(-.3,2.1,6.4,8.4),(6.9,9,6.4,8.4),(-7.4,-5,-22.2,-20.2),(-.4,2.2,-22.2,-20.2),(6.6,9,-22.2,-20.2),(-52.8,-51.2,36.6,49.4),(-62,-59,34.4,36.8),(-54,-50,34.4,36.8),(-49.5,-41.6,34.4,36.8)]:
    G[int((z0-SZ)/S):int((z1-SZ)/S),int((x0-SX)/S):int((x1-SX)/S)]=True
# bölgeler arasındaki dar boşluklar (halka kutularının komşu olmadığı yerler)
D=np.load(Y+'tam23.npy',mmap_mode='r');o=B.opk(D);k=(o>.3)&(D[:,1]>.5)&(D[:,1]<1.9);h,_,_=np.histogram2d(D[k,2],D[k,0],bins=G.shape,range=((SZ,60),(SX,30)),weights=o[k]);dolu=h>6
G|=nd.binary_closing(G,iterations=5)&~dolu
l,n=nd.label(G);b=np.bincount(l.ravel());b[0]=0;print('parca',n,'en buyuk pay',b.max()/G.sum());ana=l==b.argmax()
for a in AD: f=F[a];print(f'{a:20} ana parcada {ana[f[:,0],f[:,1]].mean():.2f}')
G=ana
for ad,x,z in[("D4",-8.5,0),("D4k",9,9.6),("Hd",-17.7,12),("kk",-20,34.4),("D1k",-42,33.7),("D1",-58,42),("Hb",-35.3,20),("ok",-33,9.5),("WC",-42,4.8),("D3k",10,-19.2),("D3",-8.5,-28.5)]: print(ad,G[int((z-SZ)/S),int((x-SX)/S)],end=' ')
open(P+'kat_serbest.bin','wb').write(struct.pack('<iifff',G.shape[1],G.shape[0],SX,SZ,S)+G.astype('u1').tobytes())
r=np.random.default_rng(5);ic=nd.binary_erosion(G,iterations=1);s=[]
for n,a in enumerate(AD):
    f=F[a];f=f[ic[f[:,0],f[:,1]]];x0,x1,z0,z1=K[a];q=f[r.choice(len(f),8,replace=False)];kur=lambda x:.41 if (a=='Derslik 4' and x<-10) or (a=='Derslik 3' and x<-9.9) or (a=='Derslik 1 dogu' and x>-43.4) else 0
    for t,(i,j) in enumerate(q): x,z=SX+(j+.5)*S,SZ+(i+.5)*S;s.append(f'{n},{x:.2f},{1.6+kur(x):.2f},{z:.2f},{(t*45+r.uniform(-20,20))%360:.0f},{r.choice([0,5,12])}')
open(P+'kat_poz.csv','w').write('\n'.join(s)+'\n')
from PIL import Image;Image.fromarray((~G*255).astype('u1')[::-1]).resize((G.shape[1]*2,G.shape[0]*2),0).save('C:/spirula/is/cikti/serbest.png')
