"""Birleşik Spirula modeli için FPS optimizasyonu: (2) görünürlük budaması, (3) SH derecesi düşürme. Eğitim yok.

Girdi: spirula_birlesik/birlesik_spirula_unity.ply ve birlestir.json (birlestir_spirula.py çıktısı).
(2) Görünürlük: her Gaussian'ın bir görüntüye katkısı = o görüntüde karıştırma ağırlıklarının (T·alfa) piksel toplamı.
    gsplat ile her bakış için ayrı çizilip "renk çarpanı"nın gradyanından alınır (d(toplam görüntü)/d m_i = Σ_piksel w_i).
    Bakışlar: (a) sınıf + koridor SfM kameraları (gerçek yürüyüş yolu, yarı çözünürlük 960x540),
              (b) VR bakışları: kamera yolu üzerinde göz hizası 1,6 m, 8 yön x 2 eğim (0°, -25°), 100° görüş, 1000x1000.
    Skor = tüm bakışlardaki en büyük katkı (piksel). Skoru ESIK pikselin altındakiler atılır (hiç görünmeyen,
    hep başka yüzeylerin arkasında kalan ya da hep 1 pikselden küçük kalanlar).
(3) SH: 3. derece -> 1 ve 0 (SH tabanı ortonormal olduğundan yüksek bantları atmak en küçük kareler anlamında en iyi yaklaşım).
Kalite denetimi: 60 SfM bakışında budanmış / SH düşürülmüş çizim, tam modelin çizimine göre PSNR (görece; gerçek kareye değil).
Çizim sağ el çerçevesinde yapılır: Unity çerçevesi (sol el) z ekseninde yansıtılır, SH de yansıtılır.
Gerekir: GPU (T4 yeter), gsplat. Kullanım: python3 -u budama_sh.py
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from plyfile import PlyData, PlyElement

H6 = Path('/content/drive/MyDrive/Hafta 6 Çalışmaları')                    # betikler_koridor (unity_ply)
H7 = Path('/content/drive/MyDrive/Hafta 7 Çalışmaları')
SS, SK, O = H7 / 'spirula_sinif', H7 / 'spirula_koridor', H7 / 'spirula_birlesik'
GIRDI = O / 'birlesik_spirula_unity.ply'
GOZ = 1.6             # m
sys.path.insert(0, str(H6 / 'betikler_koridor')); sys.dont_write_bytecode = True
import pycolmap  # noqa: E402
import unity_ply  # noqa: E402
from gsplat import rasterization  # noqa: E402

T0 = time.time(); dev = 'cuda'


def say(m):
    s = f'[{time.strftime("%H:%M:%S")} +{(time.time() - T0) / 60:5.1f} dk] {m}'; print(s, flush=True)
    with open(O / 'budama.log', 'a') as f: f.write(s + '\n')


S = np.diag([1., 1., -1.])
t = PlyData.read(str(GIRDI))['vertex'].data; N = len(t); say(f'girdi {N:,} Gaussian, {GIRDI.stat().st_size / 1e6:.0f} MB')
X = np.c_[t['x'], t['y'], t['z']].astype(np.float32) * np.array([1, 1, -1], np.float32)
q = np.c_[t['rot_0'], -t['rot_1'], -t['rot_2'], t['rot_3']].astype(np.float32)            # S R S
sc = np.exp(np.c_[t['scale_0'], t['scale_1'], t['scale_2']].astype(np.float32))
op = 1 / (1 + np.exp(-t['opacity'].astype(np.float32)))
fr = sorted([a for a in t.dtype.names if a.startswith('f_rest_')], key=lambda a: int(a[7:]))
dc = np.c_[t['f_dc_0'], t['f_dc_1'], t['f_dc_2']].astype(np.float32)
rest = np.stack([t[a] for a in fr], 1).astype(np.float64).reshape(N, 3, 15) @ unity_ply.sh_matrisi(S).T  # yansıtılmış SH
shc = np.concatenate([dc[:, None, :], rest.transpose(0, 2, 1).astype(np.float32)], 1)          # N x 16 x 3
T = lambda a: torch.from_numpy(np.ascontiguousarray(a)).to(dev)  # noqa: E731
means, quats, scales, opac, sh = T(X), T(q), T(sc), T(op), T(shc)

# --- Bakışlar
J = json.loads((O / 'birlestir.json').read_text())


def sahne(D):
    p = next(D.rglob('outputs/*/scene_transform.json'), None)
    if p is None: return 1.0, np.eye(3), np.zeros(3)
    w = json.loads(p.read_text())['train_from_world']
    return float(w['scale']), np.array(w['rotation']['matrix_3x3']), np.array(w['translation'])


def model(D):
    ad = [p.parent for p in D.rglob('images.bin')]
    return pycolmap.Reconstruction(str(max(ad, key=lambda p: pycolmap.Reconstruction(str(p)).num_reg_images())))


vm, Ks, boy = [], [], []
merkezler = []
for D, k in ((SS / 'sparse', 'sinif'), (SK / 'sparse_koridor', 'koridor')):
    r = model(D); st, Rt, tt = sahne(D.parent); g, Q, d = J[k]['g'], np.array(J[k]['Q']), np.array(J[k]['d'])
    # x_u = g Q (st Rt x_w + tt) + d = a P x_w + b ; sağ el: x' = S x_u
    a = g * st; P = Q @ Rt; b = g * Q @ tt + d; SP = S @ P
    for im in r.images.values():
        if not im.has_pose: continue
        cfw = im.cam_from_world(); Rc = cfw.rotation.matrix(); tc = np.array(cfw.translation)
        R = Rc @ SP.T; tv = a * tc - R @ (S @ b)
        M = np.eye(4); M[:3, :3] = R; M[:3, 3] = tv; vm.append(M)
        c = r.cameras[im.camera_id]; fx, fy, cx, cy = c.params[0], c.params[1], c.params[2], c.params[3]
        Ks.append(np.array([[fx / 2, 0, cx / 2], [0, fy / 2, cy / 2], [0, 0, 1]])); boy.append((c.width // 2, c.height // 2))
        merkezler.append(-R.T @ tv)
nsfm = len(vm); C = np.array(merkezler)
# VR bakışları: kamera yolu 0,5 m'lik ızgarada seyreltilir, göz hizasına konur
yol = np.unique(np.round(C[:, [0, 2]] / 0.5), axis=0) * 0.5
f = 1000 / 2 / np.tan(np.radians(50)); Kv = np.array([[f, 0, 500], [0, f, 500], [0, 0, 1]])
for x, z in yol:
    for yaw in range(0, 360, 45):
        for pit in (0, -25):
            fw = np.array([np.cos(np.radians(pit)) * np.sin(np.radians(yaw)), np.sin(np.radians(pit)), np.cos(np.radians(pit)) * np.cos(np.radians(yaw))])
            dn = np.array([0, -1., 0]); rt = np.cross(dn, fw); rt /= np.linalg.norm(rt); dn = np.cross(fw, rt)
            R = np.stack([rt, dn, fw]); p = np.array([x, GOZ, z])
            M = np.eye(4); M[:3, :3] = R; M[:3, 3] = -R @ p; vm.append(M); Ks.append(Kv); boy.append((1000, 1000))
say(f'bakışlar: SfM {nsfm} (yarı çözünürlük), VR {len(vm) - nsfm} ({len(yol)} nokta x 16)')

# --- (2) Katkı skoru
m = torch.ones(N, 1, device=dev, requires_grad=True)
skor = torch.zeros(N, device=dev); say_ = torch.zeros(N, device=dev)
for i, (M, K, (w, h)) in enumerate(zip(vm, Ks, boy)):
    img, _, _ = rasterization(means, quats, scales, opac, m.expand(N, 3), T(M[None].astype(np.float32)), T(K[None].astype(np.float32)), w, h, sh_degree=None)
    img.sum().backward()
    with torch.no_grad():
        k = m.grad[:, 0] / 3; skor = torch.maximum(skor, k); say_ += (k > 1.0).float(); m.grad.zero_()
    if i % 500 == 0: say(f'  bakış {i}/{len(vm)}')
s = skor.cpu().numpy(); n_gor = say_.cpu().numpy()
dag = {e: int((s < e).sum()) for e in (0.01, 0.25, 0.5, 1, 2, 4)}
say('skor < e olan Gaussian sayısı: ' + json.dumps(dag) + f' (N={N:,})')
np.save('/content/budama_skor.npy', s)

# --- Kalite denetimi: 60 SfM bakışı, tam modele göre PSNR
def ciz(idx, deg, maske=None):
    ms = slice(None) if maske is None else T(maske)
    out = []
    for i in idx:
        img, _, _ = rasterization(means[ms], quats[ms], scales[ms], opac[ms], sh[ms][:, :(deg + 1) ** 2], T(vm[i][None].astype(np.float32)),
                                  T(Ks[i][None].astype(np.float32)), boy[i][0], boy[i][1], sh_degree=deg)
        out.append(img[0].clamp(0, 1))
    return out


idx = np.linspace(0, nsfm - 1, 60).astype(int)


def psnr(a, b): return float(np.mean([(-10 * torch.log10(((x - y) ** 2).mean())).item() for x, y in zip(a, b)]))


ADAY = (1.0, 2.0, 4.0); HEDEF_DB = 35.0   # tam modele göre 35 dB: gözle ayırt edilmez kabul edilir
with torch.no_grad():
    ref = ciz(idx, 3)
    kal = {}
    for e in ADAY:
        kal[f'budanmis_{e:g}px_sh3'] = psnr(ciz(idx, 3, s >= e), ref)
    uygun = [e for e in ADAY if kal[f'budanmis_{e:g}px_sh3'] >= HEDEF_DB]
    ESIK = max(uygun) if uygun else ADAY[0]; tut = s >= ESIK
    kal.update({'tam_sh1': psnr(ciz(idx, 1), ref), 'tam_sh0': psnr(ciz(idx, 0), ref),
                'secilen_sh1': psnr(ciz(idx, 1, tut), ref), 'secilen_sh0': psnr(ciz(idx, 0, tut), ref)})
    import torchvision.utils as vu
    i3 = idx[[10, 30, 50]]
    satir = [torch.cat(ciz(i3, 3), 1), torch.cat(ciz(i3, 3, tut), 1), torch.cat(ciz(i3, 1, tut), 1), torch.cat(ciz(i3, 0, tut), 1)]
    vu.save_image(torch.cat(satir, 0).permute(2, 0, 1), str(O / 'kontrol_budama.jpg'))   # satırlar: tam, budanmış SH3, SH1, SH0
say('tam modele göre PSNR (dB, 60 bakış; yüksek = fark az): ' + json.dumps({k: round(v, 2) for k, v in kal.items()}))
say(f'seçilen eşik {ESIK:g} px (>= {HEDEF_DB} dB koşulu): {N:,} -> {tut.sum():,} (%{100 * (1 - tut.mean()):.1f} atıldı)')

# --- Yazma
del means, quats, scales, opac, sh, m; torch.cuda.empty_cache()
tb = t[tut]; ozet = {'giris': N, 'cikis': int(tut.sum()), 'esik_px': ESIK, 'dagilim': dag, 'psnr_tam_modele_gore': kal, 'mb': {}}


def yaz(d, ad):
    p = O / ad; PlyData([PlyElement.describe(d, 'vertex')], byte_order='<').write(str(p)); ozet['mb'][ad] = round(p.stat().st_size / 1e6, 1)


yaz(tb, 'birlesik_spirula_budanmis_sh3_unity.ply')
for deg in (1, 0):
    kalan = [f'f_rest_{c * 15 + j}' for c in range(3) for j in range(deg * (deg + 2))]       # kanal başına ilk (deg+1)^2-1 katsayı
    alan = [a for a in tb.dtype.names if not a.startswith('f_rest_')]
    yeni = np.empty(len(tb), dtype=[(a, tb.dtype[a]) for a in alan] + [(f'f_rest_{i}', np.float32) for i in range(len(kalan))])
    for a in alan: yeni[a] = tb[a]
    for i, a in enumerate(kalan): yeni[f'f_rest_{i}'] = tb[a]
    yaz(yeni, f'birlesik_spirula_budanmis_sh{deg}_unity.ply')
(O / 'budama.json').write_text(json.dumps(ozet, indent=1))
say(f'dosyalar: {ozet["mb"]}')
say('BUDAMA BİTTİ')
