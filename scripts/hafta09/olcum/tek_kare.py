"""Tek kare tahmini: anahtar karede kenarlar iyileştirilir, nesne düzlemiyle kesiştirilir (çok-görüş yoksa yedek yöntem)."""
import numpy as np
from geo import dortgen_iyilestir
from olcum import nesne_duzlemi, duzlem_bolge, boyut
def tek_kare(g, key, quad, isaretler=None, ara=12, pencereler=None):
    key = g.k(key); Q0, L = dortgen_iyilestir(g.und(key), quad, ara=ara, isaretler=isaretler, pencereler=pencereler)
    if Q0 is None: return None
    pl, X = nesne_duzlemi(g, key, Q0)
    n, d = np.asarray(pl[0]), float(pl[1])
    Q3 = g.kesis(key, Q0, (n, d))
    r2, Xr = duzlem_bolge(g, Q3, n, d, ic=True)
    if r2 is not None: n, d = np.asarray(r2[0]), float(r2[1]); Q3 = g.kesis(key, Q0, (n, d))
    v = Q3.mean(0) - g.imgs[key]['C']; aci = float(np.degrees(np.arccos(abs(v @ n) / np.linalg.norm(v))))
    w, h = boyut(Q3)
    return dict(key=key, Q0=Q0.tolist(), Q3=Q3.tolist(), w=float(w), h=float(h), aci=aci)


def duvar_duzlemi(g, Q3, n, d, yaricap=0.8, kalin=0.06, tol=0.006):
    """Nesnenin çevresindeki geniş duvar bölgesinden düşey düzlem yönü; ofset nesnenin kendi noktalarından."""
    n = np.asarray(n, float); c = Q3.mean(0)
    G = g.G; dist = G @ n + d
    yatay = np.linalg.norm((G - c) - np.outer((G - c) @ n, n), axis=1)
    m = (np.abs(dist) < kalin) & (yatay < yaricap)
    X = G[m]
    r = g.duzlem(X, tol=tol, dik=g.n, n_ref=n)
    if r is None: return None
    n2, d2, k = r
    if n2 @ n < 0: n2, d2 = -n2, -d2
    # ofset: nesne bölgesindeki noktaların bu yöndeki ortanca konumu
    from olcum import icinde
    e1 = Q3[1] - Q3[0]; e1 -= (e1 @ n2) * n2; e1 /= np.linalg.norm(e1); e2 = np.cross(n2, e1)
    P = np.c_[(Q3 - c) @ e1, (Q3 - c) @ e2]; cc = P.mean(0); sh = cc + (P - cc) * 0.9
    uv = np.c_[(X - c) @ e1, (X - c) @ e2]; ic = icinde(sh, uv)
    d_nesne = -np.median(X[ic] @ n2) if ic.sum() >= 10 else d2
    return n2, float(d_nesne), dict(duvar_inlier=k, nokta=len(X), nesne_nokta=int(ic.sum()), ofset=float(d_nesne - d2))


def tek_kare_duvar(g, key, quad, isaretler=None, ara=12, yaricap=0.8):
    key = g.k(key); Q0, L = dortgen_iyilestir(g.und(key), quad, ara=ara, isaretler=isaretler)
    if Q0 is None: return None
    pl, X = nesne_duzlemi(g, key, Q0); n, d = np.asarray(pl[0]), float(pl[1])
    Q3 = g.kesis(key, Q0, (n, d))
    r = duvar_duzlemi(g, Q3, n, d, yaricap=yaricap)
    if r is None: return None
    n2, d2, bilgi = r; Q3b = g.kesis(key, Q0, (n2, d2))
    v = Q3b.mean(0) - g.imgs[key]['C']; aci = float(np.degrees(np.arccos(abs(v @ n2) / np.linalg.norm(v))))
    w, h = boyut(Q3b); w0, h0 = boyut(Q3)
    return dict(key=key, w=float(w), h=float(h), w_nesne=float(w0), h_nesne=float(h0), aci=aci,
                donme=float(np.degrees(np.arccos(min(1, abs(n @ n2))))), **bilgi, n=n2.tolist(), d=d2, Q0=Q0.tolist(), Q3=Q3b.tolist())
