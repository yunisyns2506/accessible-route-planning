"""Sınıf modellerini (B1, B2, B3, ...) Unity'deki aynı bakışlardan çizip yan yana koyar (gsplat, standart 3DGS çizimi).

Bakışlar Unity raporundaki pozlar (RAPOR_GS_FPS_TOPLU.md): poz1, poz3 ve kürsüye 1,5 m'den sol/karşı/sağ; dikey görüş 60°, 1920x1080.
Her model kendi train çerçevesinde çizilir; Unity -> train dönüşümü o modelin birlestir_*.json 'sinif' kaydından (X_u = g Q x + d).
Kullanım: python3 kursu_karsilastir.py b1:birlestir_b1k.json b2:birlestir_b2k.json b3:birlestir_b3k.json
Çıktı: Hafta 7 Çalışmaları/spirula_birlesik/kursu_karsilastirma_<adlar>.png
"""
import json
import sys
from pathlib import Path

import numpy as np
import torch
from plyfile import PlyData
from gsplat import rasterization

H7 = Path('/content/drive/MyDrive/Hafta 7 Çalışmaları'); SS = H7 / 'spirula_sinif'; B = H7 / 'spirula_birlesik'
POZ = {'kursu_sol': ((-9.439, 1.6, 2.239), (18.43, -45, 0)), 'kursu_karsi': ((-9.0, 1.6, 3.3), (18.43, -90, 0)),
       'kursu_sag': ((-9.439, 1.6, 4.361), (18.43, -135, 0)), 'poz1': ((-1, 1.6, 0.5), (5, -82, 0)), 'poz3': ((-9, 1.6, 2), (10, 90, 0))}
W, H = 1920, 1080; fN = (H / 2) / np.tan(np.radians(30)); K = np.array([[fN, 0, W / 2], [0, fN, H / 2], [0, 0, 1]])
dev = 'cuda'


def ileri(rx, ry):  # Unity Euler (x: aşağı eğim, y: sapma) -> bakış yönü
    a, b = np.radians(ry), np.radians(rx); return np.array([np.sin(a) * np.cos(b), -np.sin(b), np.cos(a) * np.cos(b)])


def model(etiket, jad):
    t = PlyData.read(str(max((SS / 'outputs' / f'sinif_{etiket}').rglob('splat.ply'), key=lambda q: q.stat().st_mtime)))['vertex'].data
    J = json.loads((B / jad).read_text())['sinif']; g, Q, d = J['g'], np.array(J['Q']), np.array(J['d'])
    T = lambda a: torch.from_numpy(np.ascontiguousarray(a, dtype=np.float32)).to(dev)  # noqa: E731
    fr = sorted([a for a in t.dtype.names if a.startswith('f_rest_')], key=lambda a: int(a[7:])); n = len(fr) // 3
    sh = np.concatenate([np.c_[t['f_dc_0'], t['f_dc_1'], t['f_dc_2']][:, None, :], np.stack([t[a] for a in fr], 1).reshape(-1, 3, n).transpose(0, 2, 1)], 1)
    q = np.c_[t['rot_0'], t['rot_1'], t['rot_2'], t['rot_3']]; q = q / np.linalg.norm(q, axis=1, keepdims=True)
    G = dict(means=T(np.c_[t['x'], t['y'], t['z']]), quats=T(q), scales=T(np.exp(np.c_[t['scale_0'], t['scale_1'], t['scale_2']])),
             opacities=T(1 / (1 + np.exp(-t['opacity'].astype(np.float64)))), colors=T(sh), sh_degree=int(np.sqrt(n + 1)) - 1)
    return G, (g, Q, d)


def ciz(G, tf, P_u, f_u):
    g, Q, d = tf; tr = lambda U: (np.asarray(U, float) - d) @ Q / g  # noqa: E731
    P = tr(P_u); T_ = tr(np.asarray(P_u) + f_u); up = np.array([0, 1, 0]) @ Q
    z = (T_ - P) / np.linalg.norm(T_ - P); y = -(up - (up @ z) * z); y /= np.linalg.norm(y); x = np.cross(y, z)
    R = np.stack([x, y, z]); V = np.eye(4); V[:3, :3] = R; V[:3, 3] = -R @ P
    with torch.no_grad():
        img, _, _ = rasterization(G['means'], G['quats'], G['scales'], G['opacities'], G['colors'], torch.tensor(V[None], dtype=torch.float32, device=dev),
                                  torch.tensor(K[None], dtype=torch.float32, device=dev), W, H, sh_degree=G['sh_degree'])
    return img[0].clamp(0, 1).cpu().numpy()


import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
ler = [a.split(':') for a in sys.argv[1:]]
f, a = plt.subplots(len(POZ), len(ler), figsize=(8 * len(ler), 4.6 * len(POZ)))
for ci, (et, jad) in enumerate(ler):
    G, tf = model(et, jad)
    for ri, (pad, (P, (rx, ry, _))) in enumerate(POZ.items()):
        a[ri, ci].imshow(ciz(G, tf, P, ileri(rx, ry))); a[ri, ci].set_title(f'{et.upper()} | {pad}', fontsize=16); a[ri, ci].axis('off')
    del G; torch.cuda.empty_cache()
f.tight_layout(); cikti = B / f'kursu_karsilastirma_{"_".join(e for e, _ in ler)}.png'; f.savefig(cikti, dpi=55); print('yazıldı', cikti)
