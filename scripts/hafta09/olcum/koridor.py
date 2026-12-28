"""Koridor genişliği: koridor ekseni (kamera yolu), seyrek noktaların eksene dik uzaklık histogramından duvarlar."""
import numpy as np
def koridor_profil(g, kamera_sec, yuk_ar=(0.05, 0.35), dilim=0.1, ust=None):
    C = np.array([v['C'] for k, v in g.imgs.items() if kamera_sec(k, v)]); P2 = g.plan(C)
    c0 = P2.mean(0); _, _, vt = np.linalg.svd(P2 - c0); ax = vt[0]; lat = np.array([-ax[1], ax[0]])
    H = g.kamera_yuk
    X = g.P; h = g.yuk(X)
    m = (h > yuk_ar[0] * H) & (h < yuk_ar[1] * H) if ust is None else (h > yuk_ar[0] * H) & (h < ust * H)
    Q = g.plan(X[m]) - c0; s = Q @ ax; l = Q @ lat
    sc = (P2 - c0) @ ax
    return dict(ax=ax, lat=lat, c0=c0, s=s, l=l, s_kam=(sc.min(), sc.max()))

def duvarlar(pr, s0, s1, bin_=0.005, en_az=8):
    m = (pr['s'] > s0) & (pr['s'] < s1); l = pr['l'][m]
    if len(l) < 20: return None
    hist, e = np.histogram(l, bins=np.arange(-1.0, 1.0 + bin_, bin_))
    # sol: en soldaki güçlü tepe (negatif taraf), sağ: en sağdaki
    th = max(en_az, 0.25 * hist.max()); c = (e[:-1] + e[1:]) / 2
    neg = [i for i in range(len(hist)) if c[i] < 0 and hist[i] >= th]
    pos = [i for i in range(len(hist)) if c[i] > 0 and hist[i] >= th]
    if not neg or not pos: return None
    iL = neg[0]; iR = pos[-1]
    def ince(i):
        mm = np.abs(l - c[i]) < 3 * bin_; return float(np.median(l[mm]))
    return ince(iL), ince(iR), int(m.sum())
