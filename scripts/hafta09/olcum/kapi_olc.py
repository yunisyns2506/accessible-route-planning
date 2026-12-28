"""Kapı kasası ölçümü: 4 düşey kenar (dış-sol, iç-sol, iç-sağ, dış-sağ) duvar düzleminde, çok karede."""
import numpy as np
from kenar import olc_kenar
from olcum import nesne_duzlemi
from tek_kare import duvar_duzlemi

def kapi_olc(g, ad, key, xs, y0=420, y1=980, duzlem=None, ara=6, sadece=None, max_aci=70, egim=None):
    """xs: başlangıç karesinde y0 ve y1 satırlarında 4 kenarın x konumları [(x_y0, x_y1) * 4] (dış-sol, iç-sol, iç-sağ, dış-sağ)."""
    key = g.k(key)
    if duzlem is None:
        q = np.array([(xs[0][0] - 40, y0), (xs[3][0] + 40, y0), (xs[3][1] + 40, y1), (xs[0][1] - 40, y1)], float)
        pl, X = nesne_duzlemi(g, key, q); n, d = np.asarray(pl[0]), float(pl[1])
        Q3 = g.kesis(key, q, (n, d))
        r = duvar_duzlemi(g, Q3, n, d, yaricap=0.8)
        if r is not None: n, d = r[0], r[1]
        duzlem = (n, d)
    isaretler = [+1, -1, +1, -1]
    K = []
    for i, (xa, xb) in enumerate(xs):
        r = olc_kenar(g, f'{ad}_{i}', duzlem, key, (xa, y0), (xb, y1), isaret=isaretler[i], pencere0=(-8, 8), ara=ara,
                      sadece=sadece, max_aci=max_aci)
        K.append(r)
    ok = all('hata' not in r for r in K)
    out = dict(ad=ad, key=key, duzlem=[np.asarray(duzlem[0]).tolist(), float(duzlem[1])], kenarlar=K)
    if ok:
        k = [r['konum'] for r in K]
        out.update(dis=abs(k[3] - k[0]), ic=abs(k[2] - k[1]), sol_kasa=abs(k[1] - k[0]), sag_kasa=abs(k[3] - k[2]),
                   n=[r['n'] for r in K], mad=[round(r['mad'], 4) for r in K])
    return out
