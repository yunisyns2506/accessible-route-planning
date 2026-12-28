"""Hafta 9 ölçüm geometrisi: COLMAP modeli (TXT) + Gaussian'lar, bozulmasız (undistorted) kareler,
ışın-düzlem kesişimi, çok-görüşlü üçgenleme, kenar iyileştirme (alt piksel çizgi uydurma)."""
import os, numpy as np, cv2
from colmap import oku

KOK = os.environ.get('H9_MODEL', 'model')        # COLMAP modeli (metin) ve kareler
CIKTI = os.environ.get('H9_CIKTI', 'cikti')      # bozulmasız kareler ve kontrol görselleri
UND = CIKTI + '/und'


class Geo:
    def __init__(self, sparse=KOK + '/sparse/0_txt', imgdir=KOK + '/images', gauss=None, und=None,
                 nokta_hata=1.5, sadece_mevcut=False):
        """gauss=None: düzlemler için Gaussian yerine seyrek (COLMAP) noktalar kullanılır.
        sadece_mevcut: yalnızca dosyası olan kareler (kısmi indirme)."""
        self.cams, imgs, self.pids, self.P, self.err = oku(sparse)
        C = np.array([imgs[k]['C'] for k in imgs]); med = np.median(C, 0)
        self.imgs = {k: v for k, v in imgs.items() if np.linalg.norm(v['C'] - med) < 10}   # yanlış kayıtlı kareler dışarıda
        self.atilan = sorted(set(imgs) - set(self.imgs))
        if sadece_mevcut:
            self.imgs = {k: v for k, v in self.imgs.items() if os.path.exists(os.path.join(imgdir, k))}
        self.imgdir = imgdir; self.und_dir = und or UND
        self.K = {}
        for cid, c in self.cams.items():
            fx, fy, cx, cy, k1, k2, p1, p2 = c['params'][:8]
            self.K[cid] = (np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.]]), np.array([k1, k2, p1, p2]))
        if gauss is None:
            self.G = self.P[self.err < nokta_hata].astype(np.float64); self.kaynak = 'seyrek'
        else:
            G = np.load(gauss + '/g_xyz.npy'); op = 1 / (1 + np.exp(-np.load(gauss + '/g_op.npy')))
            self.G = G[op > 0.5].astype(np.float64); self.kaynak = 'gaussian'
        self.zemin()

    # ---------- zemin ----------
    def zemin(self):
        """Zemin düzlemi: kameraların altındaki noktaların yükseklik histogramındaki en güçlü tepe + RANSAC.
        Ölçekten bağımsız: tolerans kamera-zemin uzaklığına göre."""
        up0 = np.mean([-v['R'][1] for v in self.imgs.values()], 0); up0 /= np.linalg.norm(up0)
        C = np.array([v['C'] for v in self.imgs.values()])
        h = self.G @ up0; hc = np.median(C @ up0)
        alt = h[h < hc]; lo = np.percentile(alt, 0.5)
        bins = np.linspace(lo, hc, 41); hist, e = np.histogram(alt, bins)
        hs = np.convolve(hist, np.ones(3) / 3, mode='same')
        tepe = [i for i in range(1, 39) if hs[i] >= hs[i - 1] and hs[i] >= hs[i + 1] and hs[i] >= 0.4 * hs.max()]
        i = tepe[0] if tepe else int(np.argmax(hs))     # en alttaki güçlü tepe = zemin (masa/tezgâh değil)
        hz = (e[i] + e[i + 1]) / 2; H = hc - hz; tol = 0.008 * H
        cand = self.G[np.abs(h - hz) < 0.10 * H]
        rng = np.random.default_rng(0); best = (0, None)
        for _ in range(3000):
            s_ = cand[rng.choice(len(cand), 3, replace=False)]
            n = np.cross(s_[1] - s_[0], s_[2] - s_[0]); nn = np.linalg.norm(n)
            if nn < 1e-12: continue
            n /= nn
            if abs(n @ up0) < 0.95: continue
            if n @ up0 < 0: n = -n
            d = -n @ s_[0]; k = (np.abs(cand @ n + d) < tol).sum()
            if k > best[0]: best = (k, (n, d))
        n, d = best[1]
        inl = cand[np.abs(cand @ n + d) < tol]
        c0 = inl.mean(0); u, s_, vt = np.linalg.svd(inl - c0); n2 = vt[2] * np.sign(vt[2] @ up0)
        self.n, self.dd = n2, -n2 @ c0
        self.ex = np.cross(self.n, [0, 0, 1.0]); self.ex /= np.linalg.norm(self.ex); self.ey = np.cross(self.n, self.ex)
        self.zemin_inlier = len(inl); self.kamera_yuk = float(np.median(C @ self.n + self.dd))

    def yuk(self, X): return np.asarray(X) @ self.n + self.dd
    def plan(self, X): X = np.atleast_2d(X); return np.c_[X @ self.ex, X @ self.ey]

    # ---------- kamera ----------
    def k(self, kisa):
        """'v1/0001' -> 'video/v1/0001_train.jpg' (ya da _eval)."""
        if kisa in self.imgs: return kisa
        for on in ('video/', ''):
            for s in ('_train.jpg', '_eval.jpg'):
                if on + kisa + s in self.imgs: return on + kisa + s
        raise KeyError(kisa)

    def Kof(self, key): return self.K[self.imgs[key]['cam']]

    def und(self, key):
        """Bozulmasız kare (aynı K ile), önbellekli."""
        key = self.k(key); f = os.path.join(self.und_dir, key.replace('/', '_'))
        if os.path.exists(f): return cv2.imread(f)
        os.makedirs(self.und_dir, exist_ok=True)
        K, D = self.Kof(key); im = cv2.imread(os.path.join(self.imgdir, key))
        u = cv2.undistort(im, K, D); cv2.imwrite(f, u, [cv2.IMWRITE_JPEG_QUALITY, 95]); return u

    def proj(self, key, X):
        """Dünya -> bozulmasız piksel (pinhole). Arkadakiler nan."""
        im = self.imgs[key]; K, _ = self.Kof(key); X = np.atleast_2d(X)
        Xc = X @ im['R'].T + im['t']; uv = (Xc @ K.T)
        uv = uv[:, :2] / uv[:, 2:3]; uv[Xc[:, 2] <= 0] = np.nan; return uv

    def derinlik(self, key, X):
        im = self.imgs[key]; return (np.atleast_2d(X) @ im['R'].T + im['t'])[:, 2]

    def ray(self, key, uv):
        im = self.imgs[key]; K, _ = self.Kof(key); uv = np.atleast_2d(uv).astype(float)
        p = np.c_[(uv[:, 0] - K[0, 2]) / K[0, 0], (uv[:, 1] - K[1, 2]) / K[1, 1], np.ones(len(uv))]
        d = p @ im['R']; return im['C'], d / np.linalg.norm(d, axis=1, keepdims=True)

    def kesis(self, key, uv, plane):
        n, d = plane; C, r = self.ray(key, uv); t = -(C @ n + d) / (r @ n); return C + r * t[:, None]

    # ---------- düzlem ----------
    @staticmethod
    def duzlem(X, tol=0.006, it=3000, dik=None, yatay=None, n_ref=None, seed=0):
        """RANSAC düzlem. dik: düzlem normali zemin normaline dik (duvar); yatay: normale paralel (tavan/zemin)."""
        rng = np.random.default_rng(seed); best = (0, None)
        for _ in range(it):
            s = X[rng.choice(len(X), 3, replace=False)]
            n = np.cross(s[1] - s[0], s[2] - s[0]); nn = np.linalg.norm(n)
            if nn < 1e-12: continue
            n /= nn
            if dik is not None and abs(n @ dik) > 0.08: continue
            if yatay is not None and abs(n @ yatay) < 0.97: continue
            if n_ref is not None and abs(n @ n_ref) < 0.9: continue
            d = -n @ s[0]; k = (np.abs(X @ n + d) < tol).sum()
            if k > best[0]: best = (k, (n, d))
        if best[1] is None: return None
        n, d = best[1]; inl = X[np.abs(X @ n + d) < tol]
        c0 = inl.mean(0); _, _, vt = np.linalg.svd(inl - c0); n2 = vt[2] * np.sign(vt[2] @ n)
        if dik is not None:                      # duvar: normali yatay düzleme izdüşür
            n2 = n2 - (n2 @ dik) * dik; n2 /= np.linalg.norm(n2)
        return n2, -n2 @ c0, len(inl)

    # ---------- üçgenleme ----------
    def ucgenle(self, obs):
        """obs: [(key, uv)] -> en küçük kareler 3B nokta (ışınlara dik uzaklık) ve ışın artıkları."""
        A = np.zeros((3, 3)); b = np.zeros(3); R = []
        for key, uv in obs:
            C, r = self.ray(key, uv); r = r[0]; Pm = np.eye(3) - np.outer(r, r); A += Pm; b += Pm @ C; R.append((C, r))
        X = np.linalg.solve(A, b)
        res = [np.linalg.norm((np.eye(3) - np.outer(r, r)) @ (X - C)) for C, r in R]
        return X, np.array(res)


# ---------- kenar iyileştirme ----------
def gradyan(img):
    g = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.2)
    return cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)


def kenar_cizgisi(gx, gy, a, b, ara=18, adim=4, kenar_pay=0.12, isaret=None, pencere=None, yerel=True):
    """a->b doğrusu boyunca örnekle, (içe bakan) normal yönde arama penceresinde en güçlü gradyanı bul, sağlam çizgi uydur.
    pencere=(lo, hi): normal boyunca piksel aralığı (varsayılan ±ara; eksi = dışarı).
    isaret: +1 içe doğru aydınlanan, -1 içe doğru kararan kenar; None: ikisi de.
    Döner: (nokta, yön, inlier oranı, medyan güç) ya da None."""
    a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a)
    if L < 20: return None
    t = (b - a) / L; nrm = np.array([-t[1], t[0]])
    lo, hi = pencere if pencere is not None else (-ara, ara)
    H, W = gx.shape; pts = []; w = []
    offs = np.arange(lo, hi + 0.25, 0.5)
    for s in np.arange(kenar_pay * L, (1 - kenar_pay) * L, adim):
        p0 = a + t * s; q = p0 + offs[:, None] * nrm
        ok = (q[:, 0] > 1) & (q[:, 0] < W - 2) & (q[:, 1] > 1) & (q[:, 1] < H - 2)
        if ok.sum() < len(q) * 0.8: continue
        qq = q[ok]; o = offs[ok]
        mx = qq[:, 0].astype(np.float32).reshape(-1, 1); my = qq[:, 1].astype(np.float32).reshape(-1, 1)
        gn = cv2.remap(gx, mx, my, cv2.INTER_LINEAR).ravel() * nrm[0] + cv2.remap(gy, mx, my, cv2.INTER_LINEAR).ravel() * nrm[1]
        val = gn * isaret if isaret else np.abs(gn)
        i = int(np.argmax(val))
        if val[i] <= 0 or (yerel and (i < 2 or i > len(val) - 3)): continue      # pencere sınırında: gerçek tepe değil
        if 0 < i < len(val) - 1:
            y0, y1, y2 = val[i - 1], val[i], val[i + 1]; den = y0 - 2 * y1 + y2
            di = 0.5 * (y0 - y2) / den if abs(den) > 1e-9 else 0
        else: di = 0
        pts.append(p0 + (o[i] + di * 0.5) * nrm); w.append(val[i])
    if len(pts) < 6: return None
    pts = np.array(pts); w = np.array(w)
    best = None; rng = np.random.default_rng(0)
    for _ in range(300):
        i, j = rng.choice(len(pts), 2, replace=False); d = pts[j] - pts[i]; nd = np.linalg.norm(d)
        if nd < 1e-6: continue
        d /= nd; nr = np.array([-d[1], d[0]]); inl = np.abs((pts - pts[i]) @ nr) < 1.2
        if best is None or inl.sum() > best.sum(): best = inl
    P = pts[best]
    if len(P) < 5 or best.mean() < 0.45: return None
    c = P.mean(0); _, _, vt = np.linalg.svd(P - c); d = vt[0]
    if d @ t < 0: d = -d
    return c, d, float(best.mean()), float(np.median(w[best]))


def kesisim(l1, l2):
    (c1, d1), (c2, d2) = l1[:2], l2[:2]
    A = np.array([d1, -d2]).T; s = np.linalg.solve(A, c2 - c1); return c1 + d1 * s[0]


def dortgen_iyilestir(img, quad, ara=18, isaretler=None, pencereler=None, gxy=None, zorunlu=True):
    """quad: 4 köşe (sol üst, sağ üst, sağ alt, sol alt; bozulmasız piksel). Kenar k: köşe k -> k+1
    (üst, sağ, alt, sol); normal içe bakar. Kenarları gradyana oturtur, köşeleri kesişimden bulur.
    zorunlu=False: bulunamayan kenar None döner (köşe hesabı yapılmaz)."""
    gx, gy = gradyan(img) if gxy is None else gxy; q = np.asarray(quad, float); L = []
    for k in range(4):
        r = kenar_cizgisi(gx, gy, q[k], q[(k + 1) % 4], ara=ara, isaret=None if isaretler is None else isaretler[k],
                          pencere=None if pencereler is None else pencereler[k])
        if r is None and zorunlu: return None, None
        L.append(r)
    if any(l is None for l in L): return None, L
    Q = np.array([kesisim(L[k - 1], L[k]) for k in range(4)])
    return Q, L


def cizgi_kaydir(l, kay, nrm_ic):
    """Çizgiyi içe bakan normalin tersine (dışarı) kay piksel kaydır."""
    c, d = l[:2]; n = np.array([-d[1], d[0]])
    if n @ nrm_ic < 0: n = -n
    return (c - n * kay, d)


def dis_dortgen(img, Q, L, pencere=(-16, -2.5), isaret=-1, gxy=None, min_kenar=2, kenar_isaret=None):
    """İç dörtgenden (Q, L) dışarı doğru ikinci kenarı (çerçevenin dış kenarı) ara. Bulunamayan kenarlar,
    bulunanların ortanca kaydırmasıyla tamamlanır. Döner: (Q_dis, kaymalar[px] (bulunmayan nan))."""
    gx, gy = gradyan(img) if gxy is None else gxy; Ld = []; kay = []
    for k in range(4):
        a, b = Q[k], Q[(k + 1) % 4]; t = (b - a) / np.linalg.norm(b - a); nrm = np.array([-t[1], t[0]])
        isr = isaret if kenar_isaret is None else kenar_isaret[k]
        r = None if isr == 0 else kenar_cizgisi(gx, gy, a, b, isaret=isr, pencere=pencere)
        if r is None: Ld.append(None); kay.append(np.nan); continue
        m = (a + b) / 2; c, d = r[:2]; nn = np.array([-d[1], d[0]])
        off = (m - c) @ nn * (1 if nn @ nrm > 0 else -1)      # dışarı pozitif
        Ld.append(r); kay.append(off)
    kay = np.array(kay)
    if np.isfinite(kay).sum() < min_kenar: return None, kay
    km = np.nanmedian(kay)
    for k in range(4):
        if Ld[k] is None:
            a, b = Q[k], Q[(k + 1) % 4]; t = (b - a) / np.linalg.norm(b - a); nrm = np.array([-t[1], t[0]])
            Ld[k] = cizgi_kaydir(L[k], km, nrm)
    return np.array([kesisim(Ld[k - 1], Ld[k]) for k in range(4)]), kay


def gradyan_lab(img, w=(1.0, 0.0, 2.0)):
    """Renk farkını da gören gradyan: Lab kanallarının ağırlıklı toplamı (sarı-mavi farkı için b kanalı)."""
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    g = cv2.GaussianBlur(lab[..., 0] * w[0] + (lab[..., 1] - 128) * w[1] + (lab[..., 2] - 128) * w[2], (0, 0), 1.2)
    return cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
