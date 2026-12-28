"""Tek kenar ölçümü: düzlem üzerindeki bir doğru parçası (ör. kapı kasasının düşey kenarı) birçok karede bulunur,
düzleme geri izdüşürülür; düzlem içi yatay eksende konum ortancası alınır. İki kenar arası = genişlik."""
import numpy as np, cv2
from geo import kenar_cizgisi, gradyan, kesisim
from goster import ciz


def duzlem_eksen(g, n):
    """Düzlem içi eksenler: u yatay (zemine paralel), v düşey (yukarı)."""
    n = np.asarray(n, float); up = g.n                     # g.n zemin normali, yukarı bakar
    v = up - (up @ n) * n; v /= np.linalg.norm(v); u = np.cross(v, n); u /= np.linalg.norm(u)
    return u, v


def olc_kenar(g, ad, pl, key0, a, b, isaret=None, pencere0=None, ara=8, pencere=None, sadece=None,
              min_uzun=80, pay=15, max_aci=75, max_kare=80, gorsel=0, yon='dusey', kenar_pay=0.08):
    """pl=(n,d). a,b: başlangıç karesinde kenarın iki ucu (bozulmasız piksel). isaret: +1/-1/None (a->b yönüne göre
    soldaki normal 'iç' kabul edilir; normal = (-t_y, t_x)). Döner: dict(konum: düzlem içi eksen üzerinde ortanca, ...)."""
    n, d = np.asarray(pl[0], float), float(pl[1]); key0 = g.k(key0)
    U, V = duzlem_eksen(g, n); eks = U if yon == 'dusey' else V      # düşey kenarın konumu yatay eksende ölçülür
    gx, gy = gradyan(g.und(key0))
    r0 = kenar_cizgisi(gx, gy, a, b, isaret=isaret, pencere=pencere0 if pencere0 is not None else (-15, 15), kenar_pay=kenar_pay)
    if r0 is None: return dict(ad=ad, hata='başlangıç karesinde kenar yok')
    c, dd = r0[:2]; t = np.asarray(b, float) - np.asarray(a, float)
    # çizgiyi a ve b'nin izdüşümüne kısalt
    sa = (np.asarray(a, float) - c) @ dd; sb = (np.asarray(b, float) - c) @ dd
    A, B = g.kesis(key0, np.array([c + dd * sa, c + dd * sb]), (n, d))
    s0 = 1 if (np.array([-dd[1], dd[0]]) @ np.array([-t[1], t[0]])) > 0 else -1
    on0 = np.sign(g.imgs[key0]['C'] @ n + d)
    kay = []
    for key, im in g.imgs.items():
        if sadece is not None and not sadece(key): continue
        if np.sign(im['C'] @ n + d) != on0: continue
        uv = g.proj(key, np.array([A, B]))
        if np.isnan(uv).any(): continue
        K, _ = g.Kof(key); W, H = 2 * K[0, 2], 2 * K[1, 2]
        if (uv[:, 0] < pay).any() or (uv[:, 0] > W - pay).any() or (uv[:, 1] < pay).any() or (uv[:, 1] > H - pay).any(): continue
        if np.linalg.norm(uv[1] - uv[0]) < min_uzun: continue
        m = (A + B) / 2; v = m - im['C']; aci = np.degrees(np.arccos(abs(v @ n) / np.linalg.norm(v)))
        if aci > max_aci: continue
        kay.append((key, uv, aci, np.linalg.norm(uv[1] - uv[0])))
    kay.sort(key=lambda x: -x[3]); kay = kay[:max_kare]
    if key0 not in [k[0] for k in kay]: kay.append((key0, np.array([c + dd * sa, c + dd * sb]), 0, 0))
    sonuc = []
    for key, uv, aci, L in kay:
        gx, gy = gradyan(g.und(key))
        r = kenar_cizgisi(gx, gy, uv[0], uv[1], isaret=isaret, pencere=pencere if pencere is not None else (-ara, ara), kenar_pay=kenar_pay)
        if r is None: continue
        c2, d2 = r[:2]; s1 = (uv[0] - c2) @ d2; s2 = (uv[1] - c2) @ d2
        P = g.kesis(key, np.array([c2 + d2 * s1, c2 + d2 * s2]), (n, d))
        sonuc.append(dict(key=key, P=P, konum=float(((P[0] + P[1]) / 2) @ eks), aci=float(aci), oran=r[2], guc=r[3],
                          uv=np.array([c2 + d2 * s1, c2 + d2 * s2])))
    if not sonuc: return dict(ad=ad, hata='hiç karede bulunamadı')
    k_ = np.array([s['konum'] for s in sonuc]); med = np.median(k_); mad = np.median(np.abs(k_ - med)) + 1e-9
    iyi = np.abs(k_ - med) < max(3 * 1.4826 * mad, 0.004)
    med = float(np.median(k_[iyi]))
    P = np.array([s['P'] for s, u in zip(sonuc, iyi) if u]).mean(0)
    r = dict(ad=ad, konum=med, mad=float(np.median(np.abs(k_[iyi] - med))), n=int(iyi.sum()), n_tum=len(sonuc),
             P=P.tolist(), eksen=eks.tolist(), duzlem=[n.tolist(), d],
             kareler=[dict(key=s['key'], konum=s['konum'], iyi=bool(u), aci=s['aci'], uv=s['uv'].tolist()) for s, u in zip(sonuc, iyi)])
    return r


def kenar_goster(g, kenarlar, key, cikti, kirp=None, olcek=1.0):
    key = g.k(key); im = g.und(key).copy()
    renk = [(0, 0, 255), (0, 255, 0), (255, 0, 0), (0, 255, 255), (255, 0, 255), (255, 255, 0)]
    for i, r in enumerate(kenarlar):
        if 'hata' in r: continue
        for k in r['kareler']:
            if k['key'] == key:
                u = np.array(k['uv']); cv2.line(im, tuple(np.round(u[0]).astype(int)), tuple(np.round(u[1]).astype(int)), renk[i % 6], 1, cv2.LINE_AA)
        P = np.array(r['P']); u = g.proj(key, P)
        if not np.isnan(u).any(): cv2.line(im, tuple(np.round(u[0]).astype(int)), tuple(np.round(u[1]).astype(int)), (255, 255, 255), 1, cv2.LINE_AA)
    if kirp: x0, y0, x1, y1 = kirp; im = im[y0:y1, x0:x1]
    if olcek != 1: im = cv2.resize(im, None, fx=olcek, fy=olcek, interpolation=cv2.INTER_CUBIC)
    cv2.imwrite(cikti, im)
