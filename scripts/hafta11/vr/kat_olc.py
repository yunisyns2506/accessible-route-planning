"""Ayrı bakışlarda (seçimde kullanılmayan) tam modele göre kayıp: kat_olc.py <sira> <bakis> bütçe..."""
from kat_aday import *
import glob
def sira(n):
    d={};
    for f in glob.glob(Y+f'kat_{n:02d}_*.npz'): d[f]=np.load(f)
    if not d: raise SystemExit(f'{AD[n]}: veri yok')
    N=10372317;top=np.zeros(N);enc=np.zeros(N)
    for q in d.values(): top[q['i']]+=q['top'];enc[q['i']]=np.maximum(enc[q['i']],q['enc'])
    p=top/top.sum()+.5*enc/enc.sum();g=np.flatnonzero(p);return g[np.argsort(-p[g])]
if __name__=='__main__':
    n=int(sys.argv[1]);nb=int(sys.argv[2]);BU=[int(a) for a in sys.argv[3:]];M=np.load(Y+'tam23.npy',mmap_mode='r');s=sira(n);r=np.random.default_rng(977+n);T=[kam_b(AD[n],r,640,560) for _ in range(nb)]
    G=B.cizler(M,T)                                                    # karşılaştırma tam modelle: aday dışı bırakılanların kaybı da görünür
    for k in BU:
        o=B.cizler(np.ascontiguousarray(M[np.sort(s[:k])],'f4'),T);q=np.array([psnr(x[0],g[0]) for x,g in zip(o,G)]);print(f'{n:2d} {AD[n]:20} gorunen {len(s):8d} butce {k:8d} ort {q.mean():.1f} en kotu',np.round(np.sort(q)[:3],1),flush=True)
