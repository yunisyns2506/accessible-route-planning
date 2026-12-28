"""Dörtgen nesne ölçümü (tablo, pano, petek, kapı açıklığı...): başlangıç karesinde kaba köşeler ->
kenar iyileştirme -> nesne düzlemi (Gaussian'lar) -> 3B dörtgen -> tüm uygun karelere izdüşür, iyileştir ->
(a) her karede ışın-düzlem kesişimi, (b) tüm karelerden köşe üçgenlemesi. Birim: model birimi."""
import json, numpy as np, cv2
from geo import CIKTI, Geo, dortgen_iyilestir, dis_dortgen, gradyan
from goster import ciz


def icinde(poly, uv):
    P = np.asarray(poly, np.float32)
    return np.array([cv2.pointPolygonTest(P, (float(u), float(v)), False) >= 0 for u, v in uv])


def nesne_duzlemi(g, key, quad, genis=1.25, yatay=False, tol=0.006):
    """Dörtgene düşen Gaussian'lardan (en öndeki yüzey kümesi) düşey (ya da yatay) düzlem."""
    q = np.asarray(quad, float); c = q.mean(0); qq = c + (q - c) * genis
    uv = g.proj(key, g.G); ok = ~np.isnan(uv).any(1)
    x0, y0 = qq.min(0); x1, y1 = qq.max(0)
    ok &= (uv[:, 0] > x0) & (uv[:, 0] < x1) & (uv[:, 1] > y0) & (uv[:, 1] < y1)
    idx = np.where(ok)[0]; idx = idx[icinde(qq, uv[idx])]
    X = g.G[idx]; z = g.derinlik(key, X)
    if len(X) < 30: return None, X
    # en öndeki yoğun yüzey: derinlik histogramında ilk güçlü tepe
    h, e = np.histogram(z, bins=np.arange(z.min(), z.max() + 0.02, 0.02))
    thr = max(10, 0.15 * h.max()); i0 = int(np.argmax(h >= thr)); zc = (e[i0] + e[i0 + 1]) / 2
    X = X[np.abs(z - zc) < 0.25]
    if len(X) < 30: return None, X
    r = Geo.duzlem(X, tol=tol, dik=None if yatay else g.n, yatay=g.n if yatay else None)
    return r, X


def boyut(Q):
    Q = np.asarray(Q)
    w = (np.linalg.norm(Q[1] - Q[0]) + np.linalg.norm(Q[2] - Q[3])) / 2
    h = (np.linalg.norm(Q[3] - Q[0]) + np.linalg.norm(Q[2] - Q[1])) / 2
    return w, h


def uygun_kareler(g, Q3, n, pay=25, min_alan=6000, max_aci=65, max_derin=5.0):
    """3B dörtgenin tamamen ve yeterince büyük göründüğü kareler (ön yüzü görenler)."""
    out = []
    c3 = Q3.mean(0)
    for key, im in g.imgs.items():
        uv = g.proj(key, Q3)
        if np.isnan(uv).any(): continue
        K, _ = g.Kof(key); W, H = 2 * K[0, 2], 2 * K[1, 2]
        if (uv[:, 0] < pay).any() or (uv[:, 0] > W - pay).any() or (uv[:, 1] < pay).any() or (uv[:, 1] > H - pay).any(): continue
        alan = cv2.contourArea(uv.astype(np.float32))
        v = c3 - im['C']; dz = np.linalg.norm(v)
        aci = np.degrees(np.arccos(abs(v @ n) / dz))
        if alan < min_alan or aci > max_aci or dz > max_derin: continue
        out.append((key, uv, alan, aci, dz))
    return out


def ucgenle_saglam(g, obs, esik=3.0):
    """obs: [(key, uv)] -> 3B nokta; yeniden izdüşüm hatası büyük kareleri atarak."""
    keys = [k for k, _ in obs]; U = np.array([u for _, u in obs])
    use = np.ones(len(obs), bool); X = None
    for _ in range(4):
        if use.sum() < 2: return None, None, use
        X, _ = g.ucgenle([o for o, u_ in zip(obs, use) if u_])
        e = np.array([np.linalg.norm(g.proj(k, X)[0] - u) for k, u in obs])
        yeni = e < max(esik, 2.5 * np.median(e[use]))
        if (yeni == use).all(): break
        use = yeni
    return X, e, use


def _ucgen_dortgen(g, kayit, alan='uv'):
    """kayit[i][alan]: 4 köşe -> 3B köşeler (sağlam üçgenleme), kare başına kullanılabilirlik."""
    ks = [k for k in kayit if k.get(alan) is not None]
    if len(ks) < 2: return None, None, ks
    T = []; kullan = np.ones(len(ks), bool); E = []
    for i in range(4):
        X, e, use = ucgenle_saglam(g, [(k['key'], k[alan][i]) for k in ks])
        if X is None: return None, None, ks
        T.append(X); kullan &= use; E.append(e)
    return np.array(T), (kullan, np.array(E).T), ks


def _duzlemde_kose(g, ks, alan, pl, esik=0.006):
    """Düzlem kısıtlı köşeler: her karede ışın-düzlem kesişimi, köşe başına ortanca; sapan kareleri at."""
    X = np.array([g.kesis(k['key'], k[alan], pl) for k in ks])          # (kare, 4, 3)
    med = np.median(X, 0); sap = np.linalg.norm(X - med, axis=2).max(1)
    iyi = sap < max(esik, 3 * np.median(sap))
    med = np.median(X[iyi], 0) if iyi.sum() >= 1 else med
    return med, iyi, sap, X


def duzlem_bolge(g, Q3, n, d, ic=True, pay=0.10, kalin=0.04, tol=0.006, yatay=False):
    """3B dörtgenin içindeki (ic=True) ya da çevresindeki şeritteki (ic=False) Gaussian'lardan düzlem."""
    n = np.asarray(n, float); c = Q3.mean(0)
    e1 = Q3[1] - Q3[0]; e1 -= (e1 @ n) * n; e1 /= np.linalg.norm(e1); e2 = np.cross(n, e1)
    P = np.c_[(Q3 - c) @ e1, (Q3 - c) @ e2]
    G = g.G; dist = G @ n + d; m = np.abs(dist) < kalin
    Gm = G[m]; uv = np.c_[(Gm - c) @ e1, (Gm - c) @ e2]
    poly_ic = P + 0 if ic else None
    cc = P.mean(0)
    if ic:
        sh = cc + (P - cc) * (1 - pay)
        idx = icinde(sh, uv)
    else:
        b_dis = cc + (P - cc) * (1 + pay * 2.5); b_ic = cc + (P - cc) * (1 + pay * 0.5)
        idx = icinde(b_dis, uv) & ~icinde(b_ic, uv)
    X = Gm[idx]
    if len(X) < 30: return None, X
    r = Geo.duzlem(X, tol=tol, dik=None if yatay else g.n, yatay=g.n if yatay else None, n_ref=n)
    if r is not None and r[0] @ n < 0: r = (-r[0], -r[1], r[2])          # normal yönünü koru
    return r, X


def olc_dortgen(g, ad, key0, quad0, ara0=15, ara=10, yatay=False, max_kare=50, gorsel=4, duzlem=None,
                isaretler=None, pencereler0=None, pencereler=None, dis=None, sadece=None, tol=0.006, tur=2,
                max_derin=4.0, min_alan=6000, max_aci=65, duzlem_kaynak='ic'):
    """Kenarlar kare kare bulunur; 3B köşeler iki yolla: (g) düzlem kısıtlı (Gaussian düzlemi, ışın kesişimi ortancası),
    (t) serbest üçgenleme. dis: dict(pencere=(lo,hi), isaret=-1, kenar_isaret=[..]) -> çerçevenin dış kenarı da.
    duzlem_kaynak: 'ic' (nesnenin kendi yüzeyi) | 'cevre' (etrafındaki duvar) | verilen duzlem."""
    key0 = g.k(key0)

    def bul(img, uv, ilk):
        gxy = gradyan(img)
        Q, L = dortgen_iyilestir(img, uv, ara=ara0 if ilk else ara, isaretler=isaretler,
                                 pencereler=pencereler0 if ilk else pencereler, gxy=gxy)
        if Q is None or dis is None: return Q, None, None
        Qd, kay = dis_dortgen(img, Q, L, gxy=gxy, **dis)
        return Q, Qd, kay

    Q0, Qd0, _ = bul(g.und(key0), quad0, True)
    if Q0 is None: return dict(ad=ad, hata='başlangıç karesinde kenar bulunamadı')
    if duzlem is None:
        pl, Xp = nesne_duzlemi(g, key0, Q0 if Qd0 is None else Qd0, yatay=yatay, tol=tol)
        if pl is None: return dict(ad=ad, hata=f'düzlem için az Gaussian ({len(Xp)})')
        pl = (np.asarray(pl[0], float), float(pl[1]))
    else: pl = (np.asarray(duzlem[0], float), float(duzlem[1]))
    Q3 = g.kesis(key0, Q0, pl); Q3_ilk = Q3.copy(); pl_bilgi = 'ilk kare'
    for it in range(tur):
        if duzlem is None:                         # düzlemi 3B dörtgen bölgesindeki Gaussian'lardan yeniden uydur
            r_pl, Xr = duzlem_bolge(g, Q3 if Qd0 is None or it == 0 else Q3, pl[0], pl[1], ic=(duzlem_kaynak == 'ic'),
                                    tol=tol, yatay=yatay)
            if r_pl is not None:
                pl = (np.asarray(r_pl[0], float), float(r_pl[1])); pl_bilgi = f'bölge ({duzlem_kaynak}) n={r_pl[2]}/{len(Xr)}'
                Q3 = np.array([X - (X @ pl[0] + pl[1]) * pl[0] for X in Q3])
        adaylar = [a for a in uygun_kareler(g, Q3, pl[0], max_derin=max_derin, min_alan=min_alan, max_aci=max_aci)
                   if sadece is None or sadece(a[0])]
        adaylar.sort(key=lambda a: -a[2]); adaylar = adaylar[:max_kare]
        if key0 not in [a[0] for a in adaylar]: adaylar.append((key0, g.proj(key0, Q3), 0, 0, 0))
        kayit = []
        for key, uv, alan, aci, dz in adaylar:
            ilk = key == key0 and it == 0
            Q, Qd, kay = bul(g.und(key), quad0 if ilk else uv, ilk)
            if Q is None: continue
            kayit.append(dict(key=key, uv=Q, uvd=Qd, kay=kay, aci=float(aci), dz=float(dz),
                              kayma=float(np.abs(Q - uv).max())))
        if len(kayit) < 1: return dict(ad=ad, hata='kenar bulunan kare yok')
        Q3, iyi, sap, _ = _duzlemde_kose(g, kayit, 'uv', pl)
    for k, u, s_ in zip(kayit, iyi, sap): k['iyi'] = bool(u); k['sap'] = float(s_)
    r = dict(ad=ad, key0=key0, n_kare=len(kayit), n_iyi=int(iyi.sum()), duzlem=[pl[0].tolist(), pl[1]], duzlem_bilgi=pl_bilgi,
             Q3=Q3.tolist(), Q3_ilk=Q3_ilk.tolist(), sap_med=float(np.median(sap[iyi])))
    w3, h3 = boyut(Q3); r.update(w=float(w3), h=float(h3), kenarlar=[float(np.linalg.norm(Q3[(i + 1) % 4] - Q3[i])) for i in range(4)])
    W = np.array([boyut(g.kesis(k['key'], k['uv'], pl)) for k in kayit if k['iyi']])
    r.update(w_mad=float(np.median(np.abs(W[:, 0] - np.median(W[:, 0])))), h_mad=float(np.median(np.abs(W[:, 1] - np.median(W[:, 1])))))
    T, info, ks = _ucgen_dortgen(g, [k for k in kayit if k['iyi']], 'uv')
    if T is not None:
        wt, ht = boyut(T); nt = np.cross(T[1] - T[0], T[3] - T[0]); nt /= np.linalg.norm(nt)
        r.update(Q3t=T.tolist(), wt=float(wt), ht=float(ht), t_duzluk=float(abs((T[2] - T[0]) @ nt)),
                 t_reproj=float(np.median(info[1][info[0]])) if info[0].any() else None,
                 t_duzleme_uzak=float(np.abs(T @ pl[0] + pl[1]).max()))
    Q3d = None
    if dis is not None:
        ksd = [k for k in kayit if k['iyi'] and k['uvd'] is not None]
        if ksd:
            Q3d, iyid, sapd, _ = _duzlemde_kose(g, ksd, 'uvd', pl); wd, hd = boyut(Q3d)
            kay = np.array([k['kay'] for k in ksd])
            r.update(Q3d=Q3d.tolist(), wd=float(wd), hd=float(hd), nd=int(iyid.sum()),
                     kenarlar_d=[float(np.linalg.norm(Q3d[(i + 1) % 4] - Q3d[i])) for i in range(4)],
                     kay_bulunan=np.isfinite(kay).mean(0).tolist(),
                     kay_med=[float(np.nanmedian(c)) if np.isfinite(c).any() else None for c in kay.T])
            Td, infod, _ = _ucgen_dortgen(g, [k for k, u in zip(ksd, iyid) if u], 'uvd')
            if Td is not None: wtd, htd = boyut(Td); r.update(Q3td=Td.tolist(), wtd=float(wtd), htd=float(htd))
    r['kareler'] = [dict(key=k['key'], iyi=k['iyi'], sap=k['sap'], aci=k['aci'], kayma=k['kayma'],
                         uv=np.asarray(k['uv']).tolist(), uvd=None if k['uvd'] is None else np.asarray(k['uvd']).tolist())
                    for k in kayit]
    iyiler = sorted([k for k in kayit if k['iyi']], key=lambda k: -cv2.contourArea(np.asarray(k['uv'], np.float32)))
    sec = iyiler[:1] + iyiler[1:][::max(1, (len(iyiler) - 1) // max(1, gorsel - 1))][:gorsel - 1] if iyiler else []
    for j, k in enumerate(sec):
        im = ciz(g.und(k['key']), [g.proj(k['key'], Q3)], renk=(0, 255, 0), kalin=1)
        if Q3d is not None: im = ciz(im, [g.proj(k['key'], Q3d)], renk=(255, 0, 255), kalin=1)
        im = ciz(im, [k['uv']] + ([k['uvd']] if k['uvd'] is not None else []), renk=(0, 0, 255), kalin=1,
                 yazi=f"{ad}  {k['key'][6:-4]}")
        uv = np.asarray(k['uvd'] if k['uvd'] is not None else k['uv']); c = uv.mean(0); s_ = max(np.ptp(uv[:, 0]), np.ptp(uv[:, 1])) * 0.65 + 40
        x0, y0 = int(max(0, c[0] - s_)), int(max(0, c[1] - s_)); x1, y1 = int(min(im.shape[1], c[0] + s_)), int(min(im.shape[0], c[1] + s_))
        cr = im[y0:y1, x0:x1]; f = 900 / max(cr.shape[:2])
        cv2.imwrite(f"{CIKTI}/gor/{ad}_{j}.jpg", cv2.resize(cr, None, fx=f, fy=f, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return r


def kaydet(r, dosya):
    import os
    os.makedirs(os.path.dirname(dosya), exist_ok=True)
    json.dump(r, open(dosya, 'w'), ensure_ascii=False, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))
