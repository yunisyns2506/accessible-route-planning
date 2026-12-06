"""birlesik_d3d4 çıktılarını Unity sol el çerçevesinden normal (sağ el) hâline çevirir: z ekseni geri ters çevrilir.

birlestir_d3d4.py çıktıları B3K VR çerçevesinde (Unity için z ters) olduğundan normal görüntüleyicide aynalı görünür.
Bu betik aynı Gaussian'ları aynalamadan arındırır: konum z -> -z, dönüş R -> D R D (D = diag(1, 1, -1)),
ölçek aynı, küresel harmonikler aynı yansımayla döndürülür. Zemin (y = 0) ve metre ölçeği değişmez.
Girdi : Hafta 8 Çalışmaları/birlesik_d3d4/{d4_sinif,d4_koridor,d3_koridor,d3_sinif,birlesik_d3d4}_unity.ply
Çıktı : aynı klasörde _unity eki olmadan {..}.ply ve kontrol_d3d4_normal.png (üstten)
Kullanım (Colab, GPU gerekmez): !python3 -u "/content/drive/MyDrive/Hafta 8 Çalışmaları/betikler/derslik3/aynala_d3d4.py"
"""
import sys
from pathlib import Path

import numpy as np
from plyfile import PlyData, PlyElement
from scipy.spatial.transform import Rotation

MD = Path('/content/drive/MyDrive')
O = MD / 'Hafta 8 Çalışmaları/birlesik_d3d4'
sys.path.insert(0, str(MD / 'Hafta 6 Çalışmaları/betikler_koridor')); sys.dont_write_bytecode = True
import unity_ply  # noqa: E402

D = np.diag([1.0, 1.0, -1.0])


def ayna(t):
    t = t.copy(); t['z'] = -t['z']
    q = np.c_[t['rot_0'], t['rot_1'], t['rot_2'], t['rot_3']].astype(np.float64); q /= np.linalg.norm(q, axis=1, keepdims=True)
    qn = Rotation.from_matrix(D @ Rotation.from_quat(q[:, [1, 2, 3, 0]]).as_matrix() @ D).as_quat()[:, [3, 0, 1, 2]]
    for i in range(4): t[f'rot_{i}'] = qn[:, i].astype(np.float32)
    fr = sorted([a for a in t.dtype.names if a.startswith('f_rest_')], key=lambda a: int(a[7:]))
    if fr:
        n = len(fr) // 3; S = np.stack([t[a] for a in fr], 1).astype(np.float64).reshape(-1, 3, n) @ unity_ply.sh_matrisi(D)[:n, :n].T
        for j, a in enumerate(fr): t[a] = S.reshape(-1, 3 * n)[:, j].astype(np.float32)
    return t


PAR = {}
for ad in ('d4_sinif', 'd4_koridor', 'd3_koridor', 'd3_sinif', 'birlesik_d3d4'):
    g = O / f'{ad}_unity.ply'
    if not g.exists(): sys.exit(f'HATA yok: {g}')
    t = ayna(PlyData.read(str(g))['vertex'].data); PAR[ad] = t
    c = O / f'{ad}.ply'; PlyData([PlyElement.describe(t, 'vertex')], byte_order='<').write(str(c))
    print(f'{c.name}: {len(t):,} Gaussian, {c.stat().st_size / 1e6:.1f} MB', flush=True)

import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
rng = np.random.default_rng(0); renk = {'d4_sinif': 'tab:blue', 'd4_koridor': 'tab:cyan', 'd3_sinif': 'tab:red', 'd3_koridor': 'tab:orange'}
f, a = plt.subplots(figsize=(11, 14))
for k in renk:
    t = PAR[k]; X = np.c_[t['x'], t['y'], t['z']]; op = 1 / (1 + np.exp(-t['opacity']))
    X = X[(op > .5) & (X[:, 1] > .1) & (X[:, 1] < 2.4)]; X = X[rng.choice(len(X), min(120_000, len(X)), replace=False)]
    a.scatter(X[:, 0], X[:, 2], s=.15, c=renk[k], label=k)
a.invert_yaxis()   # sağ el, y yukarı: üstten bakışta x sağa, z aşağı (aynasız görünüm)
a.set_aspect('equal'); a.grid(alpha=.3); a.set_xlabel('x (m)'); a.set_ylabel('z (m)'); a.legend(markerscale=40)
a.set_title('Normal (aynalı olmayan) hâl, üstten')
f.tight_layout(); f.savefig(O / 'kontrol_d3d4_normal.png', dpi=80)
print('AYNALAMA BİTTİ', flush=True)
