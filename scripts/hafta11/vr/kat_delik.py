"""Bölgenin gerçekten çizildiği bütün yerlerde (kutu + 0,3 m geçiş payı) yeni bakışlarla siyah boşluk arar.
kat_delik.py <sira|hepsi> <bakis> [tohum] [ekle]: 'ekle' verilirse bulunan bakışların katkısı kat_XX_<tohum>.npz olarak yazılır."""
from kat_olc import *
import struct
b=open('C:/spirula/is/son2/vr/kat_paketi/kat_serbest.bin','rb').read();gen,yuk,sx,sz,hu=struct.unpack('<iifff',b[:20]);SE=np.frombuffer(b[20:],'u1').reshape(yuk,gen).astype(bool)
I,J=np.nonzero(SE);XC,ZC=sx+(J+.5)*hu,sz+(I+.5)*hu
def uz(k): x0,x1,z0,z1=k;return np.hypot(np.maximum(0,np.maximum(x0-XC,XC-x1)),np.maximum(0,np.maximum(z0-ZC,ZC-z1)))
UZ=np.stack([uz(K[a]) for a in AD])
def bakislar(n,nb,r,W=520,H=460):
    d=UZ[n]<=np.minimum(.32,UZ.min(0)+.32);x0,x1,z0,z1=K[AD[n]];ken=np.minimum(np.minimum(abs(XC-x0),abs(XC-x1)),np.minimum(abs(ZC-z0),abs(ZC-z1)))
    c=np.flatnonzero(d);p=np.where(ken[c]<.8,3.,1.);p/=p.sum();T=[]
    for q in r.choice(c,nb,p=p):
        x,z=XC[q]+r.uniform(-.1,.1),ZC[q]+r.uniform(-.1,.1);kur=.41 if (n==0 and x<-10) or (n==1 and x<-9.9) or (n==3 and x>-43.4) else 0
        g=np.array([x,r.uniform(1.2,1.85)+kur,z]);a=r.uniform(0,2*np.pi);e=np.clip(r.normal(-.1,.28),-1,.6);T.append((g,a,e,B.bak(g,g+np.array([np.cos(a),np.tan(e),np.sin(a)]),W=W,H=H,fov=95,ayna=True)))
    return T
if __name__=='__main__':
    L=range(24) if sys.argv[1]=='hepsi' else [int(a) for a in sys.argv[1].split(',')];nb=int(sys.argv[2]);th=int(sys.argv[3]);M=np.load(Y+'tam23.npy',mmap_mode='r')
    for n in L:
        t0=time.time();r=np.random.default_rng(1000*th+n);T=bakislar(n,nb,r);s=sira(n);A=aday(AD[n],M);P=np.ascontiguousarray(M[A],'f4');k=T and [t[3] for t in T];G=B.cizler(P,k);o=B.cizler(np.ascontiguousarray(M[np.sort(s[:800000])],'f4'),k)
        q=np.array([psnr(x[0],g[0]) for x,g in zip(o,G)]);dl=np.array([((np.clip(g[0][...,:3],0,1).mean(-1)-np.clip(x[0][...,:3],0,1).mean(-1))>.15).mean()*100 for x,g in zip(o,G)])
        i=int(dl.argmax());g=T[i][0];print(f'{n:2d} {AD[n]:20} PSNR ort {q.mean():.1f} en kotu {q.min():.1f} | siyahlasan alan en cok %{dl.max():.1f} ({(dl>1).sum()} bakis >%1) yer {g.round(1)} {time.time()-t0:.0f} s',flush=True)
        from PIL import Image;Image.fromarray((np.clip(np.concatenate([G[i][0][...,:3],o[i][0][...,:3]],1),0,1)*255).astype('u1')).save(f'C:/spirula/is/cikti/delik{n:02d}.png')
