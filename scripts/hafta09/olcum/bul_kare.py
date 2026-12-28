"""Tüm pozlar arasından bir 3B bölgeyi iyi gören kareleri bul (indirilecek kare listesi için).
Örtme kontrolü: karenin kendi gözlediği seyrek noktalardan dörtgen içine düşenlerin çoğu nesne düzleminde olmalı."""
import numpy as np, cv2
from olcum import icinde

def gozlenen(g, key):
    im = g.imgs[key]; ok = im['pid'] >= 0
    pid = im['pid'][ok]; i = np.searchsorted(g.pids, pid); i = np.clip(i, 0, len(g.pids) - 1)
    m = g.pids[i] == pid
    return im['xy'][ok][m], g.P[i[m]]

def goren_kareler(g, Q3, n, max_aci=45, pay=20, min_alan=8000, tam=True, tol=None, min_oran=0.5, ref_C=None):
    n = np.asarray(n, float); d = -n @ Q3.mean(0)
    taraf = None if ref_C is None else np.sign(ref_C @ n + d)
    if tol is None: tol = 0.05 * max(np.linalg.norm(Q3[1] - Q3[0]), np.linalg.norm(Q3[3] - Q3[0]))
    out = []
    for key, im in g.imgs.items():
        if taraf is not None and np.sign(im['C'] @ n + d) != taraf: continue
        uv = g.proj(key, Q3)
        if np.isnan(uv).any(): continue
        K, _ = g.Kof(key); W, H = 2 * K[0, 2], 2 * K[1, 2]
        icerde = (uv[:, 0] > pay) & (uv[:, 0] < W - pay) & (uv[:, 1] > pay) & (uv[:, 1] < H - pay)
        if tam and not icerde.all(): continue
        if not tam and icerde.sum() < 2: continue
        v = Q3.mean(0) - im['C']; aci = np.degrees(np.arccos(abs(v @ n) / np.linalg.norm(v)))
        alan = cv2.contourArea(uv.astype(np.float32))
        if aci > max_aci or alan < min_alan: continue
        xy, X = gozlenen(g, key)
        if len(xy):
            m = icinde(uv, xy)
            if m.sum() >= 5:
                on = np.abs(X[m] @ n + d) < tol
                if on.mean() < min_oran: continue
        out.append((key, round(float(aci), 1), int(alan)))
    return sorted(out)


def kenar_goren_kareler(g, Q3, n, max_aci=40, min_uzun=100, min_oran=0.3, pay=20, yan_aci=15, ref_C=None):
    """Her kare için hangi kenarların (üst, sağ, alt, sol) ölçüme uygun göründüğünü döndürür."""
    from parca import _kirp
    n = np.asarray(n, float); d = -n @ Q3.mean(0); cq = Q3.mean(0)
    taraf = None if ref_C is None else np.sign(ref_C @ n + d)
    out = {}
    for key, im in g.imgs.items():
        if taraf is not None and np.sign(im['C'] @ n + d) != taraf: continue
        uv = g.proj(key, Q3)
        if np.isnan(uv).any(): continue
        v = cq - im['C']; aci = np.degrees(np.arccos(abs(v @ n) / np.linalg.norm(v)))
        if aci > max_aci: continue
        K, _ = g.Kof(key); W, H = 2 * K[0, 2], 2 * K[1, 2]
        ks = []
        for k in range(4):
            X1, X2 = Q3[k], Q3[(k + 1) % 4]; t3 = (X2 - X1) / np.linalg.norm(X2 - X1); Xm = (X1 + X2) / 2
            m3 = (Xm - cq) - ((Xm - cq) @ t3) * t3 - ((Xm - cq) @ n) * n; m3 /= np.linalg.norm(m3)
            vc = im['C'] - Xm
            if (vc @ m3) / (abs(vc @ n) + 1e-9) > np.tan(np.radians(yan_aci)): continue
            kk = _kirp(uv[k], uv[(k + 1) % 4], W, H, pay)
            if kk is None or kk[2] < min_oran or np.linalg.norm(kk[1] - kk[0]) < min_uzun: continue
            ks.append(k)
        if ks: out[key] = (round(float(aci), 1), ks)
    return out
