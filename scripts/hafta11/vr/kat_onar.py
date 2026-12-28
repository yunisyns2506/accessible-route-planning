"""Siyah boşluk onarımı: eksik kalan noktaları 'zorunlu' listesine alır (kat/ek_XX.npy), sonra ayrı bakışlarla sınar. kat_onar.py <sira,..|hepsi> <bakis> <sinama bakis> [tur: 2 ve sonrası önceki listeye ekler, yeni bakışlar kullanır]"""
from kat_delik import *
N8=800000
def fark(G,o):
    q=np.array([psnr(x[0],g[0]) for x,g in zip(o,G)]);dl=np.array([((np.clip(g[0][...,:3],0,1).mean(-1)-np.clip(x[0][...,:3],0,1).mean(-1))>.15).mean()*100 for x,g in zip(o,G)]);return q,dl
def liste(n,s=None):
    s=sira(n) if s is None else s;f=Y+f'ek_{n:02d}.npy'
    if not os.path.exists(f): return s
    e=np.load(f);return np.concatenate([e,s[~np.isin(s,e)]])
if __name__=='__main__':
    L=range(24) if sys.argv[1]=='hepsi' else [int(a) for a in sys.argv[1].split(',')];nb,ns=int(sys.argv[2]),int(sys.argv[3]);TUR=int(sys.argv[4]) if len(sys.argv)>4 else 1;M=np.load(Y+'tam23.npy',mmap_mode='r')
    for n in L:
        t0=time.time();A=aday(AD[n],M);P=np.ascontiguousarray(M[A],'f4');yer=np.full(len(M),-1,'i4');yer[A]=np.arange(len(A));s0=sira(n);f=Y+f'ek_{n:02d}.npy'
        eski=np.load(f) if TUR>1 and os.path.exists(f) else np.zeros(0,'i8')
        T=[t[3] for t in bakislar(n,nb,np.random.default_rng(21000+n+5000*(TUR-1)*7))];G=B.cizler(P,T);ek=eski;ilk=None
        for tur in range(2):
            s=np.concatenate([ek,s0[~np.isin(s0,ek)]])[:N8];ic=np.zeros(len(A),bool);ic[yer[s[yer[s]>=0]]]=True
            q,dl=fark(G,B.cizler(P[ic],T));ilk=(q.copy(),dl.copy()) if ilk is None else ilk;kotu=np.flatnonzero((dl>.4)|(q<28))
            if not len(kotu): break
            yeni=np.zeros(len(A),bool)
            for i in kotu:
                a=np.zeros(len(A),'f4');B.ciz(P,T[i],agir=a);a[ic]=0;g=np.flatnonzero(a>.05);g=g[np.argsort(-a[g])];c=np.cumsum(a[g]);yeni[g[:min(20000,int(np.searchsorted(c,.93*c[-1]))+1)] if len(g) else g]=True
            ek=np.concatenate([ek,A[yeni]])
        ek=ek[:250000];np.save(f,ek);print(f'{n:2d} {AD[n]:20} kotu bakis {((ilk[1]>.4)|(ilk[0]<28)).sum()}/{nb} ek {len(ek)}',end=' ',flush=True)
        TT=bakislar(n,ns,np.random.default_rng(11000+n+5000*(TUR-1)*7));T=[t[3] for t in TT];G=B.cizler(P,T)
        for ad,s in(('once',np.concatenate([eski,s0[~np.isin(s0,eski)]])),('sonra',liste(n,s0))): q,dl=fark(G,B.cizler(np.ascontiguousarray(M[np.sort(s[:N8])],'f4'),T));print(f'| {ad}: PSNR {q.mean():.1f} en kotu {q.min():.1f} siyah %{dl.max():.1f}, >%1 {(dl>1).sum()}/{ns}',end=' ')
        i=int(dl.argmax());from PIL import Image;x=B.cizler(np.ascontiguousarray(M[np.sort(liste(n,s0)[:N8])],'f4'),[T[i]])[0];Image.fromarray((np.clip(np.concatenate([G[i][0][...,:3],x[0][...,:3]],1),0,1)*255).astype('u1')).save(f'C:/spirula/is/cikti/onar{TUR}_{n:02d}.png')
        print(f'{time.time()-t0:.0f} s en kotu yer {TT[i][0].round(2)} aci {np.degrees(TT[i][1]):.0f}',flush=True)
