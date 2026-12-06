"""Bütün 3DGS modellerini aynı gerçek karelerin kamera pozlarından çizer (gsplat, standart 3DGS çizimi).

Plan dosyası (JSON) grupları tanımlar. Her grupta:
  * kareler: karşılaştırılacak kare adları (ör. "0450") ve referans kamera kaynağı:
      {"tur": "colmap", "sparse": <images.bin/cameras.bin klasörü>, "kareler_klasoru": <gerçek kareler>}
      {"tur": "ns", "transforms": <transforms.json>, "dataparser": <dataparser_transforms.json>, "kareler_klasoru": ...}
      {"tur": "unity", "pozlar": {ad: [[x,y,z],[rx,ry,rz]]}, "W":1920, "H":1080, "dikey_fov":60}  (gerçek kare yok)
  * modeller: {"kod", "ad", "ply", "mod": "classic"|"antialiased",
               "kamera": <isteğe bağlı; modelin kendi ns pozları: {"tur":"ns","transforms","dataparser"}>,
               "donusum": [işlem, ...]}  (referans çerçeve -> modelin kendi çerçevesi, sırayla uygulanır)
    İşlemler: {"ns_dp": dataparser.json}              x -> s (R x + t)           (COLMAP -> nerfstudio dışa aktarımı)
              {"wft_ters": scene_transform.json}      x -> R^T (x - t) / s       (COLMAP dünyası -> Spirula eğitim çerçevesi)
              {"wft": scene_transform.json}           x -> s R x + t
              {"birlestir": json, "anahtar": "sinif"} x -> g Q x + d             (Spirula eğitim -> Unity)
              {"birlestir_ters": json, "anahtar": ...}
              {"sim": {"s":..,"Q":[[..]],"d":[..]}} / {"sim_ters": ...}
Kamera, benzerlik dönüşümüyle taşınır (merkez s Q C + d, eksenler Q R); Q'nun determinantı -1 olabilir (Unity sol el),
gsplat izdüşümü yansımalı görünüm matrisiyle de doğru çalışır (kovaryans R Σ R^T, SH yönü dünya çerçevesinde).

Çıktı: <cikti>/<grup>/<kare>/{gt.jpg, <kod>.jpg} ve <cikti>/<grup>/olcutler.json (kare başına PSNR/SSIM/LPIPS).
Kullanım: python render_karsilastir.py plan.json [--grup ad] [--model kod,kod]
"""
import argparse
import json
import struct
import time
from pathlib import Path

import cv2
import numpy as np
import torch
from plyfile import PlyData
from gsplat import rasterization

dev = 'cuda'
T0 = time.time()


def say(m):
    print(f'[{time.strftime("%H:%M:%S")} +{(time.time() - T0) / 60:5.1f} dk] {m}', flush=True)


# ---------------------------------------------------------------- COLMAP ikili okuyucu (yalnız gerekenler)
KAMERA_PARAM = {0: ('SIMPLE_PINHOLE', 3), 1: ('PINHOLE', 4), 2: ('SIMPLE_RADIAL', 4), 3: ('RADIAL', 5), 4: ('OPENCV', 8),
                5: ('OPENCV_FISHEYE', 8), 6: ('FULL_OPENCV', 12)}


def colmap_kameralar(p):
    K = {}
    with open(p, 'rb') as f:
        for _ in range(struct.unpack('<Q', f.read(8))[0]):
            cid, mid, w, h = struct.unpack('<iiQQ', f.read(24)); ad, n = KAMERA_PARAM[mid]
            K[cid] = (ad, w, h, np.array(struct.unpack('<' + 'd' * n, f.read(8 * n))))
    return K


def colmap_goruntuler(p):
    G = {}
    with open(p, 'rb') as f:
        for _ in range(struct.unpack('<Q', f.read(8))[0]):
            iid, qw, qx, qy, qz, tx, ty, tz, cid = struct.unpack('<idddddddi', f.read(64))
            ad = b''
            while (c := f.read(1)) != b'\x00': ad += c
            n2 = struct.unpack('<Q', f.read(8))[0]; f.seek(24 * n2, 1)
            G[Path(ad.decode()).stem] = (np.array([qw, qx, qy, qz]), np.array([tx, ty, tz]), cid, ad.decode())
    return G


def q2R(q):
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def colmap_ic(ad, w, h, p):
    """-> K (3x3), dist (k1,k2,p1,p2,k3)"""
    if ad == 'SIMPLE_PINHOLE': f, cx, cy = p; return np.array([[f, 0, cx], [0, f, cy], [0, 0, 1]]), np.zeros(5)
    if ad == 'PINHOLE': fx, fy, cx, cy = p; return np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]]), np.zeros(5)
    if ad == 'SIMPLE_RADIAL': f, cx, cy, k = p; return np.array([[f, 0, cx], [0, f, cy], [0, 0, 1]]), np.array([k, 0, 0, 0, 0])
    if ad == 'RADIAL': f, cx, cy, k1, k2 = p; return np.array([[f, 0, cx], [0, f, cy], [0, 0, 1]]), np.array([k1, k2, 0, 0, 0])
    if ad == 'OPENCV': fx, fy, cx, cy, k1, k2, p1, p2 = p; return np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]]), np.array([k1, k2, p1, p2, 0])
    raise ValueError(ad)


# ---------------------------------------------------------------- benzerlik dönüşümleri (x -> s Q x + d)
def sim(s=1.0, Q=None, d=None):
    return (float(s), np.eye(3) if Q is None else np.asarray(Q, float), np.zeros(3) if d is None else np.asarray(d, float))


def ters(S):
    s, Q, d = S; Qi = np.linalg.inv(Q); return (1 / s, Qi, -Qi @ d / s)


def bilesik(A, B):  # önce A sonra B
    sa, Qa, da = A; sb, Qb, db = B; return (sa * sb, Qb @ Qa, sb * Qb @ da + db)


_ES = {}


def eslestir(pa, pb):
    """Aynı Gaussian'ları taşıyan iki .ply (ör. eğitim çıktısı ve ondan türetilmiş Unity .ply'si) arasındaki benzerlik a -> b.
    Renk (f_dc) ve opaklık dönüşümde değişmediği için satırlar bu dört değerle eşleştirilir; yansıma serbest (Unity sol el)."""
    if (pa, pb) in _ES: return _ES[(pa, pb)]
    def anahtar(p):
        t = PlyData.read(str(p))['vertex'].data
        k = np.ascontiguousarray(np.c_[t['f_dc_0'], t['f_dc_1'], t['f_dc_2'], t['opacity']].astype(np.float32)).view('V16').ravel()
        return k, np.c_[t['x'], t['y'], t['z']].astype(np.float64)
    ka, xa = anahtar(pa); kb, xb = anahtar(pb)
    _, ia, ib = np.intersect1d(ka, kb, return_indices=True)
    if len(ia) < 1000: raise RuntimeError(f'eşleşme az: {len(ia)} ({pa} ~ {pb})')
    x, y = xa[ia], xb[ib]; m = np.ones(len(x), bool)
    for _ in range(3):
        mx, my = x[m].mean(0), y[m].mean(0); X, Y = x[m] - mx, y[m] - my
        U, D, Vt = np.linalg.svd(Y.T @ X / m.sum()); R = U @ Vt  # yansımaya izin ver
        s = D.sum() / X.var(0).sum(); d = my - s * R @ mx
        r = np.linalg.norm(x @ (s * R).T + d - y, axis=1); m = r < max(3 * np.median(r[m]), 1e-6)
    say(f'  eşleştirme {Path(pa).name} -> {Path(pb).name}: {len(ia):,} eşleşme, s={s:.4f}, det={np.linalg.det(R):+.0f}, medyan artık {np.median(r):.2e}')
    _ES[(pa, pb)] = (float(s), R, d); return _ES[(pa, pb)]


def opak_noktalar(p, n=150_000, esik=0.5):
    t = PlyData.read(str(p))['vertex'].data
    X = np.c_[t['x'], t['y'], t['z']].astype(np.float64)[1 / (1 + np.exp(-t['opacity'].astype(np.float64))) > esik]
    lo, hi = np.percentile(X, [1, 99], axis=0); X = X[np.all((X > lo) & (X < hi), axis=1)]
    return X[np.random.default_rng(0).choice(len(X), min(n, len(X)), replace=False)]


def _sim_fit(x, y, yansima):
    mx, my = x.mean(0), y.mean(0); X, Y = x - mx, y - my
    U, D, Vt = np.linalg.svd(Y.T @ X / len(x)); F = np.eye(3)
    if not yansima: F[2, 2] = np.sign(np.linalg.det(U @ Vt))
    R = U @ F @ Vt; s = np.trace(np.diag(D) @ F) / X.var(0).sum(); return s, R, my - s * R @ mx


def _icp(x, y, agac, S, it, oran=0.6):
    s, R, d = S
    for _ in range(it):
        z = x @ (s * R).T + d; r, j = agac.query(z); m = r <= np.quantile(r, oran)
        s, R, d = _sim_fit(x[m], y[j[m]], yansima=np.linalg.det(R) < 0)
    z = x @ (s * R).T + d; r, _ = agac.query(z)
    return (s, R, d), float(np.median(r))


def icp(pa, pb):
    """Farklı çekimlerin iki modeli arasında benzerlik a -> b (nokta bulutu ICP'si).
    İlk kestirim: iki bulutun ana eksenleri (PCA) eşlenir; 48 eksen eşlemesinin (yansıma dahil) her biri kısa ICP ile denenir,
    en küçük medyan artıklı olan uzun ICP ile iyileştirilir. Ölçek serbest."""
    anahtar = ('icp', pa, pb)
    if anahtar in _ES: return _ES[anahtar]
    from itertools import permutations, product
    from scipy.spatial import cKDTree
    x, y = opak_noktalar(pa), opak_noktalar(pb); agac = cKDTree(y)
    def eksen(P):
        m = P.mean(0); w, V = np.linalg.eigh(np.cov((P - m).T)); o = np.argsort(w)[::-1]; return m, V[:, o], np.sqrt(w[o])
    ma, Va, ea = eksen(x); mb, Vb, eb = eksen(y); s0 = float(np.median(eb / ea))
    xs = x[np.random.default_rng(1).choice(len(x), 20_000, replace=False)]
    sonuc = []
    for perm in permutations(range(3)):
        for isaret in product((1, -1), repeat=3):
            P = np.zeros((3, 3))
            for i, (j, sg) in enumerate(zip(perm, isaret)): P[j, i] = sg
            R0 = Vb @ P @ Va.T; S0 = (s0, R0, mb - s0 * R0 @ ma)
            S, med = _icp(xs, y, agac, S0, 12); sonuc.append((med, S))
    sonuc.sort(key=lambda r: r[0])
    S, med = _icp(x, y, agac, sonuc[0][1], 40)
    say(f'  ICP {Path(pa).name} -> {Path(pb).name}: s={S[0]:.4f}, det={np.linalg.det(S[1]):+.0f}, medyan artık {med:.3f} '
        f'(ikinci en iyi aday {sonuc[1][0]:.3f}, en iyi {sonuc[0][0]:.3f})')
    _ES[anahtar] = S; return S


def icp_unity(pa, pb):
    """İki Unity .ply'si (unity_ply.py ile üretilmiş: zemin y=0, X/Z duvarlara paralel, metre) arasında a -> b.
    Adaylar yalnız y ekseni çevresinde 90°'lik dönüşler (yansımalı/yansımasız); ölçek ~1, öteleme medyanlardan. Sonra ICP."""
    anahtar = ('icpu', pa, pb)
    if anahtar in _ES: return _ES[anahtar]
    from scipy.spatial import cKDTree
    x, y = opak_noktalar(pa), opak_noktalar(pb); agac = cKDTree(y)
    xs = x[np.random.default_rng(1).choice(len(x), 30_000, replace=False)]
    sonuc = []
    for k in range(4):
        c, s_ = np.cos(k * np.pi / 2), np.sin(k * np.pi / 2)
        for yz in (1, -1):
            R0 = np.array([[c, 0, s_], [0, 1, 0], [-s_, 0, c]]) @ np.diag([1, 1, yz])
            d0 = np.median(y, 0) - R0 @ np.median(x, 0); d0[1] = 0
            S, med = _icp(xs, y, agac, (1.0, R0, d0), 25); sonuc.append((med, S, k, yz))
    sonuc.sort(key=lambda r: r[0])
    S, med = _icp(x, y, agac, sonuc[0][1], 40)
    say(f'  ICP(Unity) {Path(pa).name} -> {Path(pb).name}: {sonuc[0][2] * 90}°, yansıma {sonuc[0][3]}, s={S[0]:.4f}, medyan artık {med:.3f} m '
        f'(ikinci aday {sonuc[1][0]:.3f})')
    _ES[anahtar] = S; return S


def kamera_esle(a, b):
    """Aynı karelerden iki ayrı SfM ile eğitilmiş iki nerfstudio modeli: ortak karelerin kamera merkezleri a -> b (Umeyama)."""
    anahtar = ('kam', json.dumps(a), json.dumps(b))
    if anahtar in _ES: return _ES[anahtar]
    ka = kameralar_ns(dict(a, kareler_klasoru=None), None, gt=False, hepsi=True); kb = kameralar_ns(dict(b, kareler_klasoru=None), None, gt=False, hepsi=True)
    ort = sorted(set(ka) & set(kb)); x = np.array([ka[k]['C'] for k in ort]); y = np.array([kb[k]['C'] for k in ort])
    S = _sim_fit(x, y, yansima=False); r = np.linalg.norm(x @ (S[0] * S[1]).T + S[2] - y, axis=1)
    say(f'  kamera eşleme: {len(ort)} ortak kare, medyan artık {np.median(r):.4f} (b birimi)')
    _ES[anahtar] = S; return S


def islem(op):
    if 'icp_unity' in op: return icp_unity(*op['icp_unity'])
    if 'icp_unity_ters' in op: return ters(icp_unity(*op['icp_unity_ters']))
    if 'eslestir_ters' in op: return ters(eslestir(*op['eslestir_ters']))
    if 'kamera_esle' in op: return kamera_esle(*op['kamera_esle'])
    if 'icp' in op: return icp(*op['icp'])
    if 'icp_ters' in op: return ters(icp(*op['icp_ters']))
    if 'eslestir' in op: return eslestir(*op['eslestir'])
    if 'ns_dp' in op or 'ns_dp_ters' in op:
        J = json.load(open(op.get('ns_dp') or op.get('ns_dp_ters'))); T = np.array(J['transform']); s = J['scale']
        S = sim(s, T[:3, :3], s * T[:3, 3]); return S if 'ns_dp' in op else ters(S)
    if 'wft' in op or 'wft_ters' in op:
        J = json.load(open(op.get('wft') or op.get('wft_ters'))); w = J.get('world_from_train', J)
        S = sim(w['scale'], w['rotation']['matrix_3x3'], w['translation']); return S if 'wft' in op else ters(S)
    if 'birlestir' in op or 'birlestir_ters' in op:
        J = json.load(open(op.get('birlestir') or op.get('birlestir_ters')))[op['anahtar']]
        S = sim(J['g'], J['Q'], J['d']); return S if 'birlestir' in op else ters(S)
    if 'sim' in op: return sim(**op['sim'])
    if 'sim_ters' in op: return ters(sim(**op['sim_ters']))
    raise ValueError(op)


def zincir(ops):
    S = sim()
    for op in ops: S = bilesik(S, islem(op))
    return S


# ---------------------------------------------------------------- kameralar: {kare: dict(C, R (sütunlar x sağ, y aşağı, z ileri), K, W, H, gt)}
def gt_oku(klasor, ad):
    for uz in ('.jpg', '.png', '.JPG', '.jpeg'):
        p = Path(klasor) / f'{ad}{uz}'
        if p.exists(): return cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2RGB)
    raise FileNotFoundError(Path(klasor) / ad)


def bozulmayi_gider(img, K, dist):
    h, w = img.shape[:2]
    if not np.any(dist): return img, K
    nK, (rx, ry, rw, rh) = cv2.getOptimalNewCameraMatrix(K, dist, (w, h), 0)
    u = cv2.undistort(img, K, dist, None, nK)[ry:ry + rh, rx:rx + rw]
    nK = nK.copy(); nK[0, 2] -= rx; nK[1, 2] -= ry; return u, nK


def kameralar_colmap(src, adlar, gt=True):
    Kc = colmap_kameralar(Path(src['sparse']) / 'cameras.bin'); G = colmap_goruntuler(Path(src['sparse']) / 'images.bin'); out = {}
    for a in adlar:
        if a not in G: say(f'  UYARI {a} COLMAP modelinde yok'); continue
        q, t, cid, _ = G[a]; Rw = q2R(q); K, dist = colmap_ic(*Kc[cid])
        img = gt_oku(src['kareler_klasoru'], a) if gt else None; W, H = Kc[cid][1], Kc[cid][2]
        if img is not None:
            if img.shape[1] != W: f = img.shape[1] / W; K = K.copy(); K[:2] *= f
            img, K = bozulmayi_gider(img, K, dist); H, W = img.shape[:2]
        out[a] = dict(C=-Rw.T @ t, R=Rw.T, K=K, W=W, H=H, gt=img)
    return out


def kameralar_ns(src, adlar, gt=True, hepsi=False):
    tf = json.load(open(src['transforms'])); dp = json.load(open(src['dataparser']))
    fr = {Path(f['file_path']).stem: f for f in tf['frames']}
    A = np.vstack([np.array(tf.get('applied_transform', [[0, 1, 0, 0], [1, 0, 0, 0], [0, 0, -1, 0]])), [0, 0, 0, 1]])
    T = np.vstack([np.array(dp['transform']), [0, 0, 0, 1]]) @ np.linalg.inv(A); out = {}
    if hepsi: adlar = list(fr)
    for a in adlar:
        if a not in fr: say(f'  UYARI {a} transforms.json içinde yok'); continue
        f = fr[a]; g = lambda k: f.get(k, tf.get(k))  # noqa: E731
        K = np.array([[g('fl_x'), 0, g('cx')], [0, g('fl_y'), g('cy')], [0, 0, 1]], float)
        dist = np.array([g('k1') or 0, g('k2') or 0, g('p1') or 0, g('p2') or 0, g('k3') or 0], float)
        c2w = T @ np.array(f['transform_matrix']); c2w[:3, 3] *= dp['scale']
        R = c2w[:3, :3] @ np.diag([1, -1, -1]); R = R / np.cbrt(np.linalg.det(R))  # OpenGL -> OpenCV, ölçeği temizle
        W, H = int(g('w')), int(g('h')); img = None
        if gt and src.get('kareler_klasoru'):
            img = gt_oku(src['kareler_klasoru'], a)
            if img.shape[1] != W: s = img.shape[1] / W; K = K.copy(); K[:2] *= s
            img, K = bozulmayi_gider(img, K, dist); H, W = img.shape[:2]
        elif np.any(dist):
            _, K = bozulmayi_gider(np.zeros((H, W, 3), np.uint8), K, dist)
        out[a] = dict(C=c2w[:3, 3], R=R, K=K, W=W, H=H, gt=img)
    return out


def kameralar_unity(src):
    """Unity pozu (konum, Euler x aşağı eğim / y sapma) -> Unity çerçevesinde kamera. Unity sol el: sağ = yukarı × ileri."""
    W, H = src.get('W', 1920), src.get('H', 1080); f = (H / 2) / np.tan(np.radians(src.get('dikey_fov', 60) / 2))
    K = np.array([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1]]); out = {}
    for a, (P, (rx, ry, _)) in src['pozlar'].items():
        b, c = np.radians(rx), np.radians(ry)
        z = np.array([np.sin(c) * np.cos(b), -np.sin(b), np.cos(c) * np.cos(b)])
        y = -(np.array([0, 1, 0]) - z[1] * z); y /= np.linalg.norm(y)
        x = np.cross(-y, z)  # Unity: sağ = Cross(yukarı, ileri) (sayısal); R = [x y z] yansımalı (det -1), Q ile doğal çerçeveye döner
        out[a] = dict(C=np.array(P, float), R=np.stack([x, y, z], 1), K=K, W=W, H=H, gt=None)
    return out


def tasi(cam, S):
    s, Q, d = S; c = dict(cam); c['C'] = s * Q @ cam['C'] + d; c['R'] = Q @ cam['R']; return c


# ---------------------------------------------------------------- model
def model_oku(p):
    t = PlyData.read(str(p))['vertex'].data; T = lambda a: torch.from_numpy(np.ascontiguousarray(a, dtype=np.float32)).to(dev)  # noqa: E731
    fr = sorted([a for a in t.dtype.names if a.startswith('f_rest_')], key=lambda a: int(a[7:])); n = len(fr) // 3
    dc = np.c_[t['f_dc_0'], t['f_dc_1'], t['f_dc_2']][:, None, :]
    sh = np.concatenate([dc, np.stack([t[a] for a in fr], 1).reshape(-1, 3, n).transpose(0, 2, 1)], 1) if n else dc
    q = np.c_[t['rot_0'], t['rot_1'], t['rot_2'], t['rot_3']].astype(np.float64); q /= np.linalg.norm(q, axis=1, keepdims=True) + 1e-12
    G = dict(means=T(np.c_[t['x'], t['y'], t['z']]), quats=T(q), scales=T(np.exp(np.c_[t['scale_0'], t['scale_1'], t['scale_2']])),
             opacities=T(1 / (1 + np.exp(-t['opacity'].astype(np.float64)))), colors=T(sh), sh_degree=int(round(np.sqrt(n + 1))) - 1,
             n=len(t))
    return G


def ciz(G, cam, mod='classic'):
    R, C = cam['R'], cam['C']; V = np.eye(4); V[:3, :3] = R.T; V[:3, 3] = -R.T @ C
    with torch.no_grad():
        img, _, _ = rasterization(G['means'], G['quats'], G['scales'], G['opacities'], G['colors'],
                                  torch.tensor(V[None], dtype=torch.float32, device=dev),
                                  torch.tensor(cam['K'][None], dtype=torch.float32, device=dev), int(cam['W']), int(cam['H']),
                                  sh_degree=G['sh_degree'], rasterize_mode=mod, near_plane=0.01)
    return (img[0].clamp(0, 1).cpu().numpy() * 255).astype(np.uint8)


# ---------------------------------------------------------------- ölçütler
_lp = None


def olc(a, b):
    global _lp
    from skimage.metrics import structural_similarity
    x, y = a.astype(np.float64) / 255, b.astype(np.float64) / 255
    psnr = -10 * np.log10(np.mean((x - y) ** 2) + 1e-12); ssim = structural_similarity(x, y, channel_axis=2, data_range=1.0)
    # renk düzeltmeli PSNR: render -> gerçek kare arasına 3x3 + sabit renk dönüşümü (pozlama farkını ayırır; hafta 5 renk_degerlendir.py ile aynı fikir)
    X = np.c_[x.reshape(-1, 3), np.ones(x.shape[0] * x.shape[1])]; i = np.random.default_rng(0).choice(len(X), min(200_000, len(X)), replace=False)
    A = np.linalg.lstsq(X[i], y.reshape(-1, 3)[i], rcond=None)[0]; xc = np.clip(X @ A, 0, 1).reshape(x.shape)
    psnr_rd = -10 * np.log10(np.mean((xc - y) ** 2) + 1e-12)
    try:
        if _lp is None:
            import lpips; _lp = lpips.LPIPS(net='alex', verbose=False).to(dev)
        tt = lambda z: torch.tensor(z, dtype=torch.float32, device=dev).permute(2, 0, 1)[None] * 2 - 1  # noqa: E731
        with torch.no_grad(): lp = float(_lp(tt(x), tt(y)))
    except Exception: lp = None
    return dict(psnr=round(float(psnr), 2), psnr_rd=round(float(psnr_rd), 2), ssim=round(float(ssim), 4), lpips=None if lp is None else round(lp, 4))


# ---------------------------------------------------------------- ana akış
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('plan'); ap.add_argument('--grup'); ap.add_argument('--model'); ap.add_argument('--cikti')
    a = ap.parse_args(); P = json.load(open(a.plan)); OUT = Path(a.cikti or P['cikti'])
    for gad, g in P['gruplar'].items():
        if a.grup and gad not in a.grup.split(','): continue
        src = g['kaynak']; adlar = g.get('kareler', [])
        ref = kameralar_colmap(src, adlar) if src['tur'] == 'colmap' else kameralar_ns(src, adlar) if src['tur'] == 'ns' else kameralar_unity(src)
        adlar = list(ref); say(f'== {gad}: {len(adlar)} kare, {len(g["modeller"])} model')
        D = OUT / gad; D.mkdir(parents=True, exist_ok=True); mj = D / 'olcutler.json'
        M = json.loads(mj.read_text()) if mj.exists() else {}
        for k in adlar:
            (D / k).mkdir(exist_ok=True)
            if ref[k]['gt'] is not None: cv2.imwrite(str(D / k / 'gt.jpg'), cv2.cvtColor(ref[k]['gt'], cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
        for m in g['modeller']:
            if a.model and m['kod'] not in a.model.split(','): continue
            if not Path(m['ply']).exists(): say(f'  ATLANDI {m["kod"]}: ply yok {m["ply"]}'); continue
            t1 = time.time(); G = model_oku(m['ply'])
            if 'kamera' in m:  # modelin kendi pozları (aynı kare adları), doğrudan modelin çerçevesinde
                es = m.get('ad_esle', {})  # referans kare adı -> modelin kendi kare adı (aynı piksel, farklı ad)
                kam = kameralar_ns(dict(m['kamera'], kareler_klasoru=None), [es.get(k, k) for k in adlar], gt=False)
                kam = {k: kam[es.get(k, k)] for k in adlar if es.get(k, k) in kam}
                for k in kam:  # görüntü boyutu ve iç parametre referans kareden (aynı çıktı boyutu)
                    if k in ref and ref[k]['gt'] is not None:
                        s = ref[k]['W'] / kam[k]['W']; kam[k]['K'] = kam[k]['K'] * np.array([[s], [s], [1]]); kam[k]['W'], kam[k]['H'] = ref[k]['W'], ref[k]['H']
            else:
                S = zincir(m.get('donusum', [])); kam = {k: tasi(c, S) for k, c in ref.items()}
            M[m['kod']] = {'ad': m['ad'], 'gaussian': G['n'], 'kareler': {}}
            for k in adlar:
                if k not in kam: continue
                im = ciz(G, kam[k], m.get('mod', 'classic'))
                if ref[k]['gt'] is not None and im.shape[:2] != ref[k]['gt'].shape[:2]:
                    im = cv2.resize(im, (ref[k]['gt'].shape[1], ref[k]['gt'].shape[0]), interpolation=cv2.INTER_AREA)
                cv2.imwrite(str(D / k / f'{m["kod"]}.jpg'), cv2.cvtColor(im, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
                if ref[k]['gt'] is not None: M[m['kod']]['kareler'][k] = olc(im, ref[k]['gt'])
            ps = [v['psnr_rd'] for v in M[m['kod']]['kareler'].values()]
            say(f'  {m["kod"]:6s} {G["n"]:>10,d} G  {time.time() - t1:5.1f} sn' + (f'  PSNR (renk düz.) ort {np.mean(ps):.2f}' if ps else ''))
            del G; torch.cuda.empty_cache(); mj.write_text(json.dumps(M, indent=1, ensure_ascii=False))
    say('RENDER BİTTİ')


if __name__ == '__main__':
    main()
