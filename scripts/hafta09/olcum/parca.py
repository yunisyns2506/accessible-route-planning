"""Parçalı dörtgen ölçümü: nesne hiçbir karede tam görünmese de olur. Her kenar (üst, sağ, alt, sol) kendisini
gören karelerde ayrı ayrı bulunur, nesne düzlemine geri izdüşürülür; düzlem içinde her kenar için sağlam
(ortanca) bir doğru elde edilir; köşeler komşu doğruların kesişimi. İsteğe bağlı: çerçevenin dış kenarı."""
import numpy as np, cv2
from geo import CIKTI, Geo, kenar_cizgisi, gradyan, dortgen_iyilestir
from olcum import nesne_duzlemi, duzlem_bolge, icinde
from bul_kare import gozlenen as _gozlenen
from goster import ciz


def _kirp(p, q, W, H, pay):
    """p->q doğru parçasını [pay, W-pay]x[pay, H-pay] dikdörtgenine kırp (Liang-Barsky)."""
    d = q - p; t0, t1 = 0.0, 1.0
    for pp, qq in ((-d[0], p[0] - pay), (d[0], W - pay - p[0]), (-d[1], p[1] - pay), (d[1], H - pay - p[1])):
        if abs(pp) < 1e-12:
            if qq < 0: return None
            continue
        r = qq / pp
        if pp < 0: t0 = max(t0, r)
        else: t1 = min(t1, r)
        if t0 > t1: return None
    return p + d * t0, p + d * t1, t1 - t0


class Duzlem2B:
    def __init__(self, g, n, d, Q3=None):
        self.n = np.asarray(n, float); self.d = float(d)
        up = g.n - (g.n @ self.n) * self.n; self.v = up / np.linalg.norm(up)        # düzlem içi yukarı
        self.u = np.cross(self.v, self.n); self.u /= np.linalg.norm(self.u)        # düzlem içi yatay
        self.o = (Q3.mean(0) if Q3 is not None else -self.d * self.n)
        self.o = self.o - (self.o @ self.n + self.d) * self.n
    def p2(self, X): X = np.atleast_2d(X) - self.o; return np.c_[X @ self.u, X @ self.v]
    def p3(self, P): P = np.atleast_2d(P); return self.o + P[:, :1] * self.u + P[:, 1:2] * self.v


def _dogru2(P):
    """2B noktalardan doğru: (merkez, yön)."""
    c = P.mean(0); _, _, vt = np.linalg.svd(P - c); return c, vt[0]


def _kes2(l1, l2):
    (c1, d1), (c2, d2) = l1, l2; A = np.array([d1, -d2]).T; s = np.linalg.solve(A, c2 - c1); return c1 + d1 * s[0]


def olc_parca(g, ad, key0, quad0, isaretler=None, ara0=15, ara=10, duzlem=None, duzlem_kaynak='ic', yatay=False,
              dis=None, sadece=None, max_aci=72, min_uzun=100, min_oran=0.3, pay=12, tur=2, tol=0.006, gorsel=3,
              duzlem_uv=None, kenar_pay=0.1, ilk_iyilestir=True, yan_aci=15, ara_ilk=None, max_aci_ilk=None, max_uzak=None, ortme=True):
    """quad0: başlangıç karesinde köşeler (TL, TR, BR, BL). Başlangıçta 4 kenar bulunmalı (ilk_iyilestir) ya da
    quad0 kaba kabul edilir. dis: dict(pencere=(lo,hi), isaret=-1|+1|list) -> dış kenar (çerçeve)."""
    key0 = g.k(key0); img0 = g.und(key0)
    if ilk_iyilestir:
        Q0, _ = dortgen_iyilestir(img0, quad0, ara=ara0, isaretler=isaretler)
        if Q0 is None: return dict(ad=ad, hata='başlangıçta kenar yok')
    else: Q0 = np.asarray(quad0, float)
    if duzlem is not None: n, d = np.asarray(duzlem[0], float), float(duzlem[1])
    else:
        pl, Xp = nesne_duzlemi(g, key0, Q0 if duzlem_uv is None else duzlem_uv, yatay=yatay, tol=tol)
        if pl is None: return dict(ad=ad, hata='düzlem yok')
        n, d = np.asarray(pl[0], float), float(pl[1])
    Q3 = g.kesis(key0, Q0, (n, d)); pl_bilgi = 'ilk kare'
    on0 = np.sign(g.imgs[key0]['C'] @ n + d)
    for it in range(tur):
        if duzlem is None:
            r_pl, Xr = duzlem_bolge(g, Q3, n, d, ic=(duzlem_kaynak == 'ic'), tol=tol, yatay=yatay)
            if r_pl is not None:
                n, d = np.asarray(r_pl[0], float), float(r_pl[1]); pl_bilgi = f'bölge ({duzlem_kaynak}) {r_pl[2]}/{len(Xr)}'
                Q3 = Q3 - (Q3 @ n + d)[:, None] * n
        D = Duzlem2B(g, n, d, Q3); Q2 = D.p2(Q3)
        ara_it = ara_ilk if (ara_ilk is not None and it == 0) else ara
        aci_it = max_aci_ilk if (max_aci_ilk is not None and it == 0) else max_aci
        gozlem = [[] for _ in range(4)]; gozlem_d = [[] for _ in range(4)]; kareler = {}
        for key, im in g.imgs.items():
            if sadece is not None and not sadece(key): continue
            if np.sign(im['C'] @ n + d) != on0: continue
            uv = g.proj(key, Q3)
            if np.isnan(uv).any(): continue
            v = Q3.mean(0) - im['C']; aci = np.degrees(np.arccos(abs(v @ n) / np.linalg.norm(v)))
            if aci > aci_it: continue
            if max_uzak is not None and np.linalg.norm(v) > max_uzak: continue
            if ortme and 'pid' in im:                       # örtme: karenin gözlediği noktalar nesne düzleminde mi?
                xy_, X_ = _gozlenen(g, key)
                if len(xy_):
                    m_ = icinde(uv, xy_)
                    if m_.sum() >= 5:
                        tol_ = 0.05 * max(np.linalg.norm(Q3[1] - Q3[0]), np.linalg.norm(Q3[3] - Q3[0]))
                        if (np.abs(X_[m_] @ n + d) < tol_).mean() < 0.5: continue
            K, _ = g.Kof(key); W, H = 2 * K[0, 2], 2 * K[1, 2]
            gxy = None
            cq = Q3.mean(0)
            for k in range(4):
                a, b = uv[k], uv[(k + 1) % 4]; L = np.linalg.norm(b - a)
                # kenarın dış tarafından (yan yüzü görerek) bakan kareleri at
                X1, X2 = Q3[k], Q3[(k + 1) % 4]; t3 = (X2 - X1) / np.linalg.norm(X2 - X1); Xm = (X1 + X2) / 2
                m3 = (Xm - cq) - ((Xm - cq) @ t3) * t3 - ((Xm - cq) @ n) * n; m3 /= np.linalg.norm(m3)
                vc = im['C'] - Xm
                if key != key0 and (vc @ m3) / (abs(vc @ n) + 1e-9) > np.tan(np.radians(yan_aci)): continue
                kk = _kirp(a, b, W, H, pay + ara_it)
                if kk is None: continue
                a2, b2, oran = kk
                if oran < min_oran or np.linalg.norm(b2 - a2) < min_uzun: continue
                if gxy is None: gxy = gradyan(g.und(key))
                isr = None if isaretler is None else isaretler[k]
                r = kenar_cizgisi(gxy[0], gxy[1], a2, b2, isaret=isr, pencere=(-ara_it, ara_it), kenar_pay=kenar_pay)
                if r is None: continue
                c, dd = r[:2]; s1 = (a2 - c) @ dd; s2 = (b2 - c) @ dd
                P = D.p2(g.kesis(key, np.array([c + dd * s1, c + dd * s2]), (n, d)))
                gozlem[k].append(dict(key=key, P=P, aci=aci, guc=r[3], oran=r[2], uv=np.array([c + dd * s1, c + dd * s2])))
                kareler.setdefault(key, {})[k] = gozlem[k][-1]['uv']
                if dis is not None:
                    t = (b2 - a2) / np.linalg.norm(b2 - a2); nrm = np.array([-t[1], t[0]])
                    # iç çizgiye göre dışarı arama: iç çizgi üzerinde örnekle
                    p1, p2 = c + dd * s1, c + dd * s2
                    isd = dis.get('isaret', -1); isd = isd[k] if isinstance(isd, (list, tuple)) else isd
                    if isd == 0: continue
                    rd = kenar_cizgisi(gxy[0], gxy[1], p1, p2, isaret=isd, pencere=dis.get('pencere', (-16, -3.5)), kenar_pay=kenar_pay)
                    if rd is None: continue
                    c2, d2 = rd[:2]; t1 = (p1 - c2) @ d2; t2 = (p2 - c2) @ d2
                    Pd = D.p2(g.kesis(key, np.array([c2 + d2 * t1, c2 + d2 * t2]), (n, d)))
                    gozlem_d[k].append(dict(key=key, P=Pd, aci=aci, uv=np.array([c2 + d2 * t1, c2 + d2 * t2])))
                    kareler[key][k + 4] = gozlem_d[k][-1]['uv']
        # her kenar için sağlam doğru: dik uzaklık ortancası
        def kenar_dogru(gz, Q2, k):
            if len(gz) == 0: return None
            a, b = Q2[k], Q2[(k + 1) % 4]; t = (b - a) / np.linalg.norm(b - a); nr = np.array([-t[1], t[0]])
            m = (a + b) / 2
            off = np.array([((o['P'][0] + o['P'][1]) / 2 - m) @ nr for o in gz])
            ang = np.array([np.arctan2(*(o['P'][1] - o['P'][0])[::-1]) for o in gz])
            med = np.median(off); mad = np.median(np.abs(off - med)) + 1e-9
            iyi = np.abs(off - med) < max(3 * 1.4826 * mad, 0.004)
            P = np.vstack([o['P'] for o, u in zip(gz, iyi) if u])
            om = float(np.median(off[iyi]))
            # yön: iyi gözlemlerin yön ortancası (uzunlukla), konum: dik uzaklık ortancası
            dirs = np.array([(o['P'][1] - o['P'][0]) / np.linalg.norm(o['P'][1] - o['P'][0]) for o, u in zip(gz, iyi) if u])
            dirs = dirs * np.sign(dirs @ t)[:, None]; dv = np.median(dirs, 0); dv /= np.linalg.norm(dv)
            return dict(c=m + nr * om, d=dv, n=int(iyi.sum()), n_tum=len(gz), mad=float(np.median(np.abs(off[iyi] - om))),
                        keys=[o['key'] for o, u in zip(gz, iyi) if u],
                        tani=[(o['key'][6:-4], round(float(f - om), 4), round(float(o['aci']), 1), bool(u)) for o, f, u in zip(gz, off, iyi)])
        Lk = [kenar_dogru(gozlem[k], Q2, k) for k in range(4)]
        if any(l is None for l in Lk):
            return dict(ad=ad, hata='bazı kenarlar hiç bulunamadı', bulunan=[l is not None for l in Lk], Q3=Q3.tolist())
        C2 = np.array([_kes2((Lk[k - 1]['c'], Lk[k - 1]['d']), (Lk[k]['c'], Lk[k]['d'])) for k in range(4)])
        Q3 = D.p3(C2)
    w = (np.linalg.norm(C2[1] - C2[0]) + np.linalg.norm(C2[2] - C2[3])) / 2
    h = (np.linalg.norm(C2[3] - C2[0]) + np.linalg.norm(C2[2] - C2[1])) / 2
    # karşı kenarlar arası uzaklık (orta noktada): genişlik/yükseklik için daha doğrudan
    def ara_uzak(i, j):
        li, lj = Lk[i], Lk[j]; nr = np.array([-li['d'][1], li['d'][0]]); return abs((lj['c'] - li['c']) @ nr)
    r = dict(ad=ad, key0=key0, duzlem=[n.tolist(), d], duzlem_bilgi=pl_bilgi, Q3=Q3.tolist(), w=float(w), h=float(h),
             w_orta=float(ara_uzak(1, 3)), h_orta=float(ara_uzak(0, 2)),
             kenar=[dict(n=l['n'], n_tum=l['n_tum'], mad=l['mad'], keys=l['keys'][:40], tani=l['tani']) for l in Lk])
    if dis is not None:
        Ld = [kenar_dogru(gozlem_d[k], Q2, k) for k in range(4)]
        # bulunamayan dış kenar: iç kenar + diğer kenarların ortanca çerçeve genişliği
        cw = []
        for k in range(4):
            if Ld[k] is None: continue
            nr = np.array([-Lk[k]['d'][1], Lk[k]['d'][0]]); cw.append(abs((Ld[k]['c'] - Lk[k]['c']) @ nr))
        if cw:
            cwm = float(np.median(cw)); dolgu = []
            for k in range(4):
                if Ld[k] is None:
                    a, b = Q2[k], Q2[(k + 1) % 4]; t = (b - a) / np.linalg.norm(b - a); nr = np.array([-t[1], t[0]])
                    if ((a + b) / 2 - Q2.mean(0)) @ nr < 0: nr = -nr          # dışarı bakan normal
                    Ld[k] = dict(c=Lk[k]['c'] + nr * cwm, d=Lk[k]['d'], n=0, n_tum=0, mad=None, keys=[]); dolgu.append(k)
            C2d = np.array([_kes2((Ld[k - 1]['c'], Ld[k - 1]['d']), (Ld[k]['c'], Ld[k]['d'])) for k in range(4)])
            wd = (np.linalg.norm(C2d[1] - C2d[0]) + np.linalg.norm(C2d[2] - C2d[3])) / 2
            hd = (np.linalg.norm(C2d[3] - C2d[0]) + np.linalg.norm(C2d[2] - C2d[1])) / 2
            r.update(Q3d=D.p3(C2d).tolist(), wd=float(wd), hd=float(hd), cerceve=[float(x) for x in cw], dolgu=dolgu,
                     kenar_d=[dict(n=l['n'], n_tum=l['n_tum'], mad=l['mad']) for l in Ld])
    # görsel: en çok kenarın bulunduğu kareler
    sira = sorted(kareler.items(), key=lambda kv: -len(kv[1]))[:gorsel]
    for j, (key, ks) in enumerate(sira):
        im = g.und(key).copy()
        u = g.proj(key, Q3); im = ciz(im, [u], renk=(0, 255, 0), kalin=1)
        if 'Q3d' in r: im = ciz(im, [g.proj(key, np.array(r['Q3d']))], renk=(255, 0, 255), kalin=1)
        for k, uvk in ks.items():
            cv2.line(im, tuple(np.round(uvk[0]).astype(int)), tuple(np.round(uvk[1]).astype(int)), (0, 0, 255) if k < 4 else (255, 255, 0), 1, cv2.LINE_AA)
        cv2.putText(im, f'{ad} {key[6:-4]}', (20, 50), 0, 1.4, (0, 0, 255), 3)
        cv2.imwrite(f'{CIKTI}/gor/{ad}_p{j}.jpg', cv2.resize(im, (960, 540), interpolation=cv2.INTER_AREA))
    r['kareler'] = {k: {str(i): v.tolist() for i, v in ks.items()} for k, ks in kareler.items()}
    return r
