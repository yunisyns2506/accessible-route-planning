"""B3 birleştirmesi: sınıf B3 (eski COLMAP çerçevesinde eğitildi) + koridor B2 -> eski metrik Unity çerçevesi.

Sınıf: train -> eski SfM dünyası (scene_transform) -> Unity, eski hattın zinciriyle (X_u = F (Rl (2,10 Me (x - oe)) + dl));
       ICP gerekmez, yalnız eski birleşik modele uzaklık ölçülür (küçük bir ICP düzeltmesi sınırlı olarak uygulanır).
Koridor: koridor_b2 ve onun birlestir_b2k.json'daki dönüşümü (değişmedi).
Kırpma ve temizlik birlestir_spirula.py (v4) ile aynı: sınıf kutusu (+0,3 m), koridordan asansör->K3 yolu ±2 m + K3 kutusu.
Çıktı: spirula_birlesik/{sinif,koridor,birlesik}_spirula_b3k_unity.ply, birlestir_b3k.json, kontrol_birlestir_b3k.png
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from plyfile import PlyData, PlyElement
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

H6 = Path('/content/drive/MyDrive/Hafta 6 Çalışmaları'); H7 = Path('/content/drive/MyDrive/Hafta 7 Çalışmaları')
SS, SK, O = H7 / 'spirula_sinif', H7 / 'spirula_koridor', H7 / 'spirula_birlesik'
C2 = H6 / 'derslik4_cekim2'; SPo = 'sfm/loma/sequential_loop/incremental'
ESKI = H6 / 'birlesik/birlesik_sinif1440_koridor_unity.ply'
F = 212.51 / 210.0; EK = '_b3k'; R_KOR = 2.0; PAY = 0.3
sys.path.insert(0, str(H6 / 'betikler_koridor')); sys.dont_write_bytecode = True
import pycolmap  # noqa: E402
import unity_ply  # noqa: E402

T0 = time.time()


def say(m):
    s = f'[{time.strftime("%H:%M:%S")} +{(time.time() - T0) / 60:5.1f} dk] {m}'; print(s, flush=True)
    with open(O / 'birlestir.log', 'a') as f: f.write(s + '\n')


def oku(D):
    p = max(D.rglob('splat.ply'), key=lambda q: q.stat().st_mtime); t = PlyData.read(str(p))['vertex'].data
    w = json.loads(next(D.rglob('scene_transform.json')).read_text())['world_from_train']
    say(f'{p.relative_to(H7)}: {len(t):,} Gaussian'); return t, (float(w['scale']), np.array(w['rotation']['matrix_3x3']), np.array(w['translation']))


def donustur(t, g, Q, d):
    t = t.copy(); X = np.c_[t['x'], t['y'], t['z']].astype(np.float64); Xn = g * X @ Q.T + d
    t['x'], t['y'], t['z'] = Xn.T.astype(np.float32)
    for i in range(3): t[f'scale_{i}'] = t[f'scale_{i}'] + np.float32(np.log(g))
    q = np.c_[t['rot_0'], t['rot_1'], t['rot_2'], t['rot_3']].astype(np.float64); q /= np.linalg.norm(q, axis=1, keepdims=True)
    Dm = np.diag([1, 1, -1.0]) if np.linalg.det(Q) < 0 else np.eye(3)
    qn = Rotation.from_matrix(Q @ Rotation.from_quat(q[:, [1, 2, 3, 0]]).as_matrix() @ Dm).as_quat()[:, [3, 0, 1, 2]]
    for i in range(4): t[f'rot_{i}'] = qn[:, i].astype(np.float32)
    fr = sorted([a for a in t.dtype.names if a.startswith('f_rest_')], key=lambda a: int(a[7:])); n = len(fr) // 3
    S = np.stack([t[a] for a in fr], 1).astype(np.float64).reshape(-1, 3, n) @ unity_ply.sh_matrisi(Q)[:n, :n].T
    for j, a in enumerate(fr): t[a] = S.reshape(-1, 3 * n)[:, j].astype(np.float32)
    return t


def xyz(t): return np.c_[t['x'], t['y'], t['z']].astype(np.float64)
def opak(t): return 1 / (1 + np.exp(-t['opacity'].astype(np.float64)))


def umeyama(x, y):
    mx, my = x.mean(0), y.mean(0); X, Y = x - mx, y - my
    U, D, Vt = np.linalg.svd(Y.T @ X / len(x)); Fm = np.eye(3); Fm[2, 2] = np.sign(np.linalg.det(U @ Vt))
    R = U @ Fm @ Vt; s = np.trace(np.diag(D) @ Fm) / X.var(0).sum(); return s, R, my - s * R @ mx


# --- Sınıf: doğrudan eski zincir
eski_model = C2 / SPo / 'sparse' / json.load(open(C2 / SPo / 'map.json'))['models'][0]['model']
Me, oe, _, _ = unity_ply.hedef_cerceve(eski_model, 2.10)
J = json.loads((H6 / 'derslik4_koridor/logs/hizalama.json').read_text()); Rl, dl = np.array(J['yatay']['Rl']), np.array(J['yatay']['dl'])
ts, (s, R, t) = oku(SS / 'outputs/sinif_b3')
A = F * 2.10 * s * Rl @ Me @ R; b = F * (Rl @ (2.10 * Me @ (t - oe)) + dl)
gs = float(np.cbrt(abs(np.linalg.det(A)))); Qs = A / gs; ort = float(np.abs(Qs.T @ Qs - np.eye(3)).max())
say(f'sınıf zinciri: g={gs:.4f}, det={np.linalg.det(Qs):+.3f}, diklik hatası {ort:.2e}')
if ort > 1e-3: say('HATA zincir dik değil'); raise SystemExit(1)
v = PlyData.read(str(ESKI))['vertex']; E = np.c_[v['x'], v['y'], v['z']].astype(np.float64); Eo = 1 / (1 + np.exp(-np.asarray(v['opacity'], dtype=np.float64)))
B2 = json.loads((O / 'birlestir_b2k.json').read_text()); KP = B2['kapi']; Pl = KP['Pl']; XA, XB = KP['x']; ZA, ZU = KP['z']; UST = KP['ust']
rng = np.random.default_rng(0)
ref = E[(Eo > 0.5) & (E[:, 2] < Pl - 0.2) & (E[:, 1] > -0.3)]; agac = cKDTree(ref[rng.choice(len(ref), min(300_000, len(ref)), replace=False)])
Xs = gs * xyz(ts) @ Qs.T + b
src = Xs[(opak(ts) > 0.5) & (Xs[:, 2] < Pl - 0.2)]; src = src[rng.choice(len(src), min(300_000, len(src)), replace=False)]
med0 = float(np.median(agac.query(src, workers=-1)[0]))
s2, R2, t2 = 1.0, np.eye(3), np.zeros(3)
for _ in range(30):
    Y = s2 * src @ R2.T + t2; dd, ii = agac.query(Y, workers=-1); m = dd < max(np.percentile(dd, 70), 0.03)
    s2, R2, t2 = umeyama(src[m], agac.data[ii[m]])
med1 = float(np.median(agac.query(s2 * src @ R2.T + t2, workers=-1)[0])); aci = float(np.degrees(np.arccos(np.clip((np.trace(R2) - 1) / 2, -1, 1))))
say(f'sınıf eski modele medyan uzaklık: zincir {med0 * 100:.2f} cm, ICP sonrası {med1 * 100:.2f} cm (ölçek {s2:.4f}, açı {aci:.2f}°, öteleme {np.linalg.norm(t2) * 100:.1f} cm)')
if med1 < med0 and abs(s2 - 1) < 0.02 and aci < 2 and np.linalg.norm(t2) < 0.15:
    gs, Qs, b = s2 * gs, R2 @ Qs, s2 * R2 @ b + t2; Xs = gs * xyz(ts) @ Qs.T + b; med = med1
else:
    med = med0; say('ICP düzeltmesi uygulanmadı')
if med > 0.10: say('HATA sınıf oturmadı (> 10 cm)'); raise SystemExit(1)

# --- Koridor B2 (değişmedi) ve yol
tk, (sk_, Rk_, tk_) = oku(SK / 'outputs/koridor_b2'); JK = B2['koridor']; gk, Qk, dk = JK['g'], np.array(JK['Q']), np.array(JK['d'])
Xk = gk * xyz(tk) @ Qk.T + dk
yk = max([p.parent for p in (SK / 'sparse_koridor').rglob('images.bin')], key=lambda p: pycolmap.Reconstruction(str(p)).num_reg_images())
rk = pycolmap.Reconstruction(str(yk)); Cw = np.array([im.projection_center() for _, im in sorted((im.name, im) for im in rk.images.values() if im.has_pose)])
YOL = gk * (((Cw - tk_) @ Rk_) / sk_) @ Qk.T + dk


def kutuda(X): return (X[:, 0] > XA) & (X[:, 0] < XB) & (X[:, 2] > ZA) & (X[:, 2] < ZU) & (X[:, 1] > -0.2) & (X[:, 1] < UST)


def kenar(v, alt):
    bb = np.arange(np.floor(v.min() * 10) / 10, v.max() + 0.1, 0.1); n, _ = np.histogram(v, bb); m = np.median(v)
    yari = (bb[:-1] < m) if alt else (bb[1:] > m); i = np.where(yari & (n >= 0.2 * n[yari].max()))[0]
    return bb[i[0]] if alt else bb[i[-1] + 1]


duv = Xs[(opak(ts) > 0.5) & (Xs[:, 2] < Pl) & (Xs[:, 1] > 0.2) & (Xs[:, 1] < 2.5)]
x0, x1 = np.percentile(duv[:, 0], [0.5, 99.5]); z0 = kenar(duv[:, 2], True)
def sinifta(X, pay=PAY): return (X[:, 0] > x0 - pay) & (X[:, 0] < x1 + pay) & (X[:, 2] > z0 - pay) & (X[:, 2] < ZU)  # noqa: E302
say(f'sınıf kutusu x {x0:.2f}..{x1:.2f}, z {z0:.2f}..{Pl:.2f}; kapı kutusu x {XA:.2f}..{XB:.2f}')
tut_s = sinifta(Xs) & ~kutuda(Xs); sin = donustur(ts[tut_s], gs, Qs, b)
oz = {'sinif': {'giris': len(ts), 'kutudan_atilan': int(kutuda(Xs).sum()), 'kutu_disi_atilan': int((~sinifta(Xs)).sum()), 'kirpma_sonrasi': int(tut_s.sum())}}
YOLk = YOL[~sinifta(YOL, 0.0)]; uz = cKDTree(YOLk[:, [0, 2]]).query(Xk[:, [0, 2]], workers=-1)[0]
tut_k = ((uz <= R_KOR) & (Xk[:, 1] > -0.3) & (Xk[:, 1] < 4.0) & ~sinifta(Xk)) | kutuda(Xk); kor = donustur(tk[tut_k], gk, Qk, dk)
oz['koridor'] = {'giris': len(tk), 'kutuda_tutulan': int(kutuda(Xk).sum()), 'kirpma_sonrasi': int(tut_k.sum())}


def temizle(t, ad):
    X = xyz(t); sc = np.sort(np.exp(np.c_[t['scale_0'], t['scale_1'], t['scale_2']].astype(np.float64)), 1); op = opak(t)
    oran = sc[:, 2] / np.maximum(sc[:, 1], 1e-9); d8 = cKDTree(X).query(X, k=9, workers=-1)[0][:, 1:].mean(1)
    Mk = {'opaklik': op < .05, 'buyuk': sc[:, 2] > 1., 'igne': ((oran > 30) & (sc[:, 2] > .15)) | ((oran > 15) & (sc[:, 2] > .3)), 'yalniz': d8 > .8}
    at = np.logical_or.reduce(list(Mk.values())); oz[ad].update({'cikis': int((~at).sum()), **{k: int(v_.sum()) for k, v_ in Mk.items()}})
    say(f'{ad} temizlik: {oz[ad]}'); return t[~at]


sin = temizle(sin, 'sinif'); kor = temizle(kor, 'koridor')
if sin.dtype != kor.dtype: raise SystemExit('HATA alanlar farklı')


def yaz(t, ad):
    p = O / ad; PlyData([PlyElement.describe(t, 'vertex')], byte_order='<').write(str(p)); return round(p.stat().st_size / 1e6, 1)


oz['mb'] = {'sinif': yaz(sin, f'sinif_spirula{EK}_unity.ply'), 'koridor': yaz(kor, f'koridor_spirula{EK}_unity.ply')}
tum = np.concatenate([sin, kor]); oz['mb']['birlesik'] = yaz(tum, f'birlesik_spirula{EK}_unity.ply'); oz['toplam'] = len(tum)
say(f'yazıldı: {oz["mb"]}, toplam {len(tum):,} Gaussian')

import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
Aa = xyz(tum); Cc = np.clip(np.c_[tum['f_dc_0'], tum['f_dc_1'], tum['f_dc_2']].astype(np.float64) * 0.28209479 + 0.5, 0, 1); m = opak(tum) > .5; Aa, Cc = Aa[m], Cc[m]
i = rng.choice(len(Aa), min(400_000, len(Aa)), replace=False)
f, a = plt.subplots(1, 2, figsize=(20, 8))
y = (Aa[i, 1] > -.3) & (Aa[i, 1] < 2.6); a[0].scatter(Aa[i][y, 0], Aa[i][y, 2], s=.2, c=Cc[i][y]); a[0].plot(YOLk[:, 0], YOLk[:, 2], 'w-', lw=.6)
a[0].plot([x0, x1, x1, x0, x0], [z0, z0, Pl, Pl, z0], 'c--', lw=.8); a[0].set_aspect('equal'); a[0].set_facecolor('k'); a[0].set_title(f'B3 birleşik, üstten (sınıf eski modele {med * 100:.1f} cm)')
w = (Aa[:, 0] > XA - 2.5) & (Aa[:, 0] < XB + 2.5) & (Aa[:, 2] > Pl - 1.4) & (Aa[:, 2] < Pl) & (Aa[:, 1] > -.3) & (Aa[:, 1] < 3.6)
o_ = np.argsort(Aa[w, 2]); a[1].scatter(Aa[w, 0][o_], Aa[w, 1][o_], s=1.2, c=Cc[w][o_]); a[1].plot([XA, XB, XB, XA, XA], [0, 0, UST, UST, 0], 'r-', lw=1)
a[1].set_aspect('equal'); a[1].set_facecolor('k'); a[1].set_title('K3 kapısı, sınıf içinden')
f.tight_layout(); f.savefig(O / f'kontrol_birlestir{EK}.png', dpi=100)
(O / f'birlestir{EK}.json').write_text(json.dumps({'sinif': {'g': gs, 'Q': Qs.tolist(), 'd': b.tolist(), 'eski_modele_medyan_cm': med * 100},
                                                  'koridor': JK, 'kapi': KP, 'sinif_kutusu': [x0, x1, z0, Pl], 'ozet': oz}, indent=1))
say('BİRLEŞTİRME BİTTİ')
