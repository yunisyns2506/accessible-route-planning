"""Eğitimsiz iki kontrol (Colab GPU, gsplat): (A) mip filtresi PLY'ye işlenmiş mi, (B) kürsü çevresindeki havada asılı Gaussian'lar.

A. Spirula'nın kaydettiği test görüntüleri (eval-render-*.png, kendi çizimi) ile PLY'nin standart 3DGS çizimini (gsplat,
   Unity eklentisiyle aynı model) karşılaştırır. B1 (3dgs) kontrol, B2 (mip) deney. B2'nin uyumu B1'den belirgin kötüyse
   mip filtresi dosyaya işlenmemiştir ve Unity'deki görüntü eğitimdekinden farklıdır.
B. B2 sınıf modelinde kürsünün (Unity (-10,5; 1,1; 3,3)) 2,5 m çevresinde, açıya göre rengi çok değişen (SH/DC oranı yüksek),
   düşük opaklıklı ve yüzeyden kopuk Gaussian'ları üç düzeyde seçer. Her düzey için kürsüyü gören test karelerinde PSNR
   (önce/sonra) ve rapordaki üç kürsü bakışından (sol/karşı/sağ, 1,5 m) görüntü üretir.
Çıktılar Drive Hafta 7 Çalışmaları/spirula_birlesik/mip_floater/: sonuc.json, mip_karsilastirma.png, kursu_duzeyler.png, maske_L*.npy.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from plyfile import PlyData
from PIL import Image
from scipy.spatial import cKDTree

H7 = Path('/content/drive/MyDrive/Hafta 7 Çalışmaları'); SS = H7 / 'spirula_sinif'; B = H7 / 'spirula_birlesik'
O = B / 'mip_floater'; O.mkdir(exist_ok=True)
import pycolmap  # noqa: E402
from gsplat import rasterization  # noqa: E402

T0 = time.time(); dev = 'cuda'


def say(m):
    s = f'[{time.strftime("%H:%M:%S")} +{(time.time() - T0) / 60:5.1f} dk] {m}'; print(s, flush=True)
    with open(O / 'log.txt', 'a') as f: f.write(s + '\n')


def oku(run):
    D = SS / 'outputs' / run
    t = PlyData.read(str(max(D.rglob('splat.ply'), key=lambda q: q.stat().st_mtime)))['vertex'].data
    w = json.loads(next(D.rglob('scene_transform.json')).read_text())['world_from_train']
    return D, t, (float(w['scale']), np.array(w['rotation']['matrix_3x3']), np.array(w['translation']))


def tensorler(t, maske=None):
    if maske is not None: t = t[maske]
    T = lambda a: torch.from_numpy(np.ascontiguousarray(a, dtype=np.float32)).to(dev)  # noqa: E731
    fr = sorted([a for a in t.dtype.names if a.startswith('f_rest_')], key=lambda a: int(a[7:])); n = len(fr) // 3
    sh = np.concatenate([np.c_[t['f_dc_0'], t['f_dc_1'], t['f_dc_2']][:, None, :],
                         np.stack([t[a] for a in fr], 1).reshape(-1, 3, n).transpose(0, 2, 1)], 1)
    q = np.c_[t['rot_0'], t['rot_1'], t['rot_2'], t['rot_3']]; q /= np.linalg.norm(q, axis=1, keepdims=True)
    return dict(means=T(np.c_[t['x'], t['y'], t['z']]), quats=T(q), scales=T(np.exp(np.c_[t['scale_0'], t['scale_1'], t['scale_2']])),
                opacities=T(1 / (1 + np.exp(-t['opacity'].astype(np.float64)))), colors=T(sh), sh_degree=int(np.sqrt(n + 1)) - 1)


def ciz(G, V, K, W, H):
    with torch.no_grad():
        img, _, _ = rasterization(G['means'], G['quats'], G['scales'], G['opacities'], G['colors'],
                                  torch.tensor(V[None], dtype=torch.float32, device=dev), torch.tensor(K[None], dtype=torch.float32, device=dev),
                                  W, H, sh_degree=G['sh_degree'])
    return img[0].clamp(0, 1).cpu().numpy()


def psnr(a, b, m=None):
    e = (a - b) ** 2
    e = e[m] if m is not None else e
    return float(10 * np.log10(1 / max(e.mean(), 1e-12)))


def png(D, tur, i): return np.asarray(Image.open(D / f'eval-{tur}-{i:05d}.png').convert('RGB'), np.float32) / 255


# --- Kameralar (train çerçevesi): x_w = s R x_tr + t  ->  viewmat = [Rc R | (Rc t + tc) / s]
yolu = max([p.parent for p in (SS / 'sparse').rglob('images.bin')], key=lambda p: pycolmap.Reconstruction(str(p)).num_reg_images())
r = pycolmap.Reconstruction(str(yolu)); cam = next(iter(r.cameras.values())); fx, fy, cx, cy = cam.params[:4]
ims = {im.name: im for im in r.images.values() if im.has_pose}
say(f'seyrek model {yolu.name}: {len(ims)} kare, kamera {cam.model} {cam.width}x{cam.height} f={fx:.1f}')


def viewmat(im, tf):
    s, R, t = tf; P = im.cam_from_world(); Rc = P.rotation.matrix(); tc = np.asarray(P.translation)
    V = np.eye(4); V[:3, :3] = Rc @ R; V[:3, 3] = (Rc @ t + tc) / s; return V


D1, t1, tf1 = oku('sinif_b1'); D2, t2, tf2 = oku('sinif_b2')
say(f'B1 {len(t1):,}, B2 {len(t2):,} Gaussian; dönüşümler aynı mı: {np.allclose(tf1[1], tf2[1]) and np.allclose(tf1[2], tf2[2])}')
G1 = tensorler(t1)
neval = len(list(D2.glob('eval-gt-*.png'))); g0 = png(D2, 'gt', 0); Hh, Ww = g0.shape[:2]
k = Ww / cam.width; K = np.array([[fx * k, 0, cx * k], [0, fy * k, cy * k], [0, 0, 1]]); say(f'{neval} test görüntüsü, {Ww}x{Hh} (ölçek {k:.3f})')

# --- Test sırası eşleştirme: eval i -> hangi kare? (ad ya da id sırası, her 10'da bir, kaydırma k)
kucuk = lambda a: np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((Ww // 4, Hh // 4)), np.float32) / 255  # noqa: E731
Kk = K.copy(); Kk[:2] /= 4
siralar = {'ad': sorted(ims), 'id': [im.name for im in sorted(ims.values(), key=lambda m: m.image_id)]}
en = None
for sad, sira in siralar.items():
    for kay in range(10):
        p = [psnr(ciz(G1, viewmat(ims[sira[10 * i + kay]], tf1), Kk, Ww // 4, Hh // 4), kucuk(png(D1, 'gt', i)))
             for i in (0, 37, 71, 120) if 10 * i + kay < len(sira)]
        if en is None or np.mean(p) > en[0]: en = (float(np.mean(p)), sad, kay)
say(f'eşleştirme: sıra {en[1]}, kaydırma {en[2]}, PSNR {en[0]:.2f}')
if en[0] < 18: say('HATA test kareleri kameralarla eşleşmedi'); sys.exit(1)
sira = siralar[en[1]]; TEST = [sira[10 * i + en[2]] for i in range(neval)]

# --- A. Mip: PLY'nin standart çizimi Spirula'nın kendi çizimiyle ne kadar aynı?
sonuc = {'eslestirme': {'sira': en[1], 'kaydirma': en[2], 'psnr': en[0]}}
G2 = tensorler(t2); A = {}
ornek = []
for ad, G, D, tf in (('B1_3dgs', G1, D1, tf1), ('B2_mip', G2, D2, tf2)):
    vs_r, vs_gt, sp_gt = [], [], []
    for i in range(0, neval, 3):
        im = ciz(G, viewmat(ims[TEST[i]], tf), K, Ww, Hh); rr = png(D, 'render', i); gt = png(D, 'gt', i)
        vs_r.append(psnr(im, rr)); vs_gt.append(psnr(im, gt)); sp_gt.append(psnr(rr, gt))
        if i == 30: ornek.append((ad, im, rr, gt))
    A[ad] = {'gsplat_vs_spirula_cizimi_psnr': float(np.mean(vs_r)), 'gsplat_vs_gt_psnr': float(np.mean(vs_gt)),
             'spirula_vs_gt_psnr': float(np.mean(sp_gt)), 'kare': len(vs_r)}
    say(f'A {ad}: {A[ad]}')
sonuc['mip'] = A
import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
f, a = plt.subplots(2, 3, figsize=(24, 9))
for j, (ad, im, rr, gt) in enumerate(ornek):
    for c, (x, b) in enumerate(((im, 'gsplat (Unity ile aynı model)'), (rr, 'Spirula kendi çizimi'), (gt, 'gerçek kare'))):
        a[j, c].imshow(x); a[j, c].set_title(f'{ad}: {b}'); a[j, c].axis('off')
f.tight_layout(); f.savefig(O / 'mip_karsilastirma.png', dpi=80); plt.close(f)
del G1; torch.cuda.empty_cache()

# --- B. Kürsü çevresi (B2): train -> Unity: X_u = g Q X_tr + d (birlestir_b2k.json)
J = json.loads((B / 'birlestir_b2k.json').read_text())['sinif']; g, Q, d = J['g'], np.array(J['Q']), np.array(J['d'])
tr = lambda U: (np.asarray(U, float) - d) @ Q / g  # noqa: E731  (Q ortogonal: Q^-1 = Q^T)
KURSU = np.array([-10.5, 1.1, 3.3]); X = np.c_[t2['x'], t2['y'], t2['z']].astype(np.float64); Xu = g * X @ Q.T + d
op = 1 / (1 + np.exp(-t2['opacity'].astype(np.float64)))
fr = [a for a in t2.dtype.names if a.startswith('f_rest_')]
shn = np.linalg.norm(np.stack([t2[a] for a in fr], 1), axis=1); dcn = np.linalg.norm(np.c_[t2['f_dc_0'], t2['f_dc_1'], t2['f_dc_2']], axis=1)
oran = shn / (dcn + 0.3)
bolge = (np.linalg.norm(Xu - KURSU, axis=1) < 2.5) & (Xu[:, 1] > -0.1)
yuzey = cKDTree(Xu[op > 0.7]); kopuk = yuzey.query(Xu, workers=-1)[0]
p80, p90 = np.percentile(oran[op > 0.05], [80, 90])
DUZ = {'L1': bolge & (op < 0.2) & (oran > p90),
       'L2': bolge & (op < 0.4) & (oran > p80),
       'L3': bolge & (((op < 0.4) & (oran > p80)) | ((op < 0.6) & (kopuk > 0.12)))}
say(f'B bölge {int(bolge.sum()):,} Gaussian; SH/DC oranı p80 {p80:.2f}, p90 {p90:.2f}; atılacak ' +
    ', '.join(f'{k} {int(m.sum()):,}' for k, m in DUZ.items()))
for k_, m in DUZ.items(): np.save(O / f'maske_{k_}.npy', np.where(m)[0])

# Kürsüyü gören test kareleri (kürsü görüntüde ve 1-6 m uzakta)
gorenler = []
for i, n in enumerate(TEST):
    V = viewmat(ims[n], tf2); pc = V[:3, :3] @ tr(KURSU) + V[:3, 3]
    if pc[2] <= 0: continue
    uv = K @ (pc / pc[2]); mes = pc[2] * g
    if 0.15 * Ww < uv[0] < 0.85 * Ww and 0.15 * Hh < uv[1] < 0.85 * Hh and 1 < mes < 6: gorenler.append((i, uv[:2]))
say(f'kürsüyü gören test karesi: {len(gorenler)}')


def bak(P_u, T_u):  # Unity'de konum ve hedef -> train çerçevesinde OpenCV görüş matrisi
    P, T_ = tr(P_u), tr(T_u); up = np.array([0, 1, 0]) @ Q; z = (T_ - P) / np.linalg.norm(T_ - P)
    y = -(up - (up @ z) * z); y /= np.linalg.norm(y); x = np.cross(y, z)
    R = np.stack([x, y, z]); V = np.eye(4); V[:3, :3] = R; V[:3, 3] = -R @ P; return V


YENI = {'kursu_sol': (-9.439, 1.6, 2.239), 'kursu_karsi': (-9.0, 1.6, 3.3), 'kursu_sag': (-9.439, 1.6, 4.361)}
fN = (Hh / 2) / np.tan(np.radians(30)); Kn = np.array([[fN, 0, Ww / 2], [0, fN, Hh / 2], [0, 0, 1]])  # dikey görüş 60° (Unity kamerası)
sutun = ['önce'] + list(DUZ)
satir = list(YENI) + [f'test {i}' for i, _ in gorenler[:2]]
f, a = plt.subplots(len(satir), len(sutun) + 1, figsize=(5 * (len(sutun) + 1), 3 * len(satir)))
B_ = {k_: {'atilan': int(m.sum()), 'psnr_tam': [], 'psnr_kursu': []} for k_, m in DUZ.items()}; B_['önce'] = {'psnr_tam': [], 'psnr_kursu': []}
modeller = {'önce': G2, **{k_: tensorler(t2, ~m) for k_, m in DUZ.items()}}
for ri, ad in enumerate(satir):
    if ad in YENI: V = bak(YENI[ad], KURSU); KK = Kn; gt = None
    else:
        i = int(ad.split()[1]); V = viewmat(ims[TEST[i]], tf2); KK = K; gt = png(D2, 'gt', i)
    for ci, k_ in enumerate(sutun):
        im = ciz(modeller[k_], V, KK, Ww, Hh); a[ri, ci].imshow(im); a[ri, ci].set_title(f'{ad} | {k_}'); a[ri, ci].axis('off')
    if gt is not None: a[ri, -1].imshow(gt); a[ri, -1].set_title('gerçek kare')
    a[ri, -1].axis('off')
f.tight_layout(); f.savefig(O / 'kursu_duzeyler.png', dpi=70); plt.close(f)
for i, uv in gorenler:
    V = viewmat(ims[TEST[i]], tf2); gt = png(D2, 'gt', i)
    m = np.zeros(gt.shape[:2], bool); u, v = int(uv[0]), int(uv[1]); m[max(v - 250, 0):v + 250, max(u - 350, 0):u + 350] = True
    for k_ in sutun:
        im = ciz(modeller[k_], V, K, Ww, Hh); B_[k_]['psnr_tam'].append(psnr(im, gt)); B_[k_]['psnr_kursu'].append(psnr(im, gt, m))
for k_ in B_:
    for a_ in ('psnr_tam', 'psnr_kursu'): B_[k_][a_] = float(np.mean(B_[k_][a_])) if B_[k_][a_] else None
sonuc['kursu'] = {'bolge_gaussian': int(bolge.sum()), 'goren_test_karesi': len(gorenler), 'duzeyler': B_}
say(f'B: {json.dumps(B_)}')
(O / 'sonuc.json').write_text(json.dumps(sonuc, indent=1, ensure_ascii=False))
say('BİTTİ')
