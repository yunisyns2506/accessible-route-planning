"""Spirula sınıf + koridor modellerini tek Unity çerçevesinde birleştirir; K3 kapısı koridor modelinden (açık) gelir.

Eğitim yok, yalnız CPU (Colab CPU çalışma zamanı yeter, ~12 GB RAM). Adımlar:
  1. Sim(3): sınıf-tek ve koridor-tek SfM -> ortak SfM (sparse_ortak; aynı kare adlarının kamera merkezleri, RANSAC + Umeyama).
     Splat'lar scene_transform.json (world_from_train) ile önce kendi SfM çerçevelerine döndürülür.
  2. Ortak -> eski birleşik Unity çerçevesi (metre, zemin y=0, 212,51 cm/birim; çarpışma kutuları ve kapı kutusu bu çerçevede):
     ilk kestirim unity_ply.hedef_cerceve (zemin + duvar yönü), sonra eski sınıf modeline ölçekli ICP (4 yönelim adayı).
     Böylece ölçek mezuradan gelen eski ölçeğe bağlanır; yeniden ölçüm gerekmez.
  3. Kapı: eski kapi.json kutusu (x 0,15 m ve üst 0,15 m paylı, sınıf içine 1,3 m derin) x F ile bu çerçevede.
     Sınıf: kutunun içi ve kapı duvarının arkası atılır (kapalı kanat gider). Koridor: sınıf içindeki kısmı atılır,
     kutunun içi tutulur -> açık kapı ve açıklık koridor modelinden.
  4. Kırpma (16.11): sınıf modelinden sınıf kutusu (+0,3 m), koridordan yalnız asansör->K3 yolu çevresi (R_KOR m) ve K3 kutusu.
  5. Temizlik (birlestir.py eşikleri, metre): opaklık < 0,05; eksen > 1 m; iğne; yalnız.
Çıktı: Hafta 7 Çalışmaları/spirula_birlesik/ (sinif_, koridor_, birlesik_spirula_unity.ply, birlestir.json, kontrol png).
Kullanım (defter): !python3 -u birlestir_spirula.py
"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from plyfile import PlyData, PlyElement
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

H6 = Path('/content/drive/MyDrive/Hafta 6 Çalışmaları')                    # girdiler: eski birleşik, kapı, hizalama, cekim2 SfM
H7 = Path('/content/drive/MyDrive/Hafta 7 Çalışmaları')                    # Spirula modelleri ve çıktılar
SS, SK = H7 / 'spirula_sinif', H7 / 'spirula_koridor'
O = H7 / 'spirula_birlesik'; O.mkdir(exist_ok=True)
ESKI = H6 / 'birlesik/birlesik_sinif1440_koridor_unity.ply'           # eski metrik çerçeve (kapı açık, temiz)
KAPI = H6 / 'derslik4_koridor/logs/kapi.json'
F = 212.51 / 210.0                                                      # kapi.json 210 cm/birim çerçevesinde
KIRPMA = 0.08 * F
sys.path.insert(0, str(H6 / 'betikler_koridor')); sys.dont_write_bytecode = True
import pycolmap  # noqa: E402
import unity_ply  # noqa: E402

T0 = time.time()


def say(m):
    s = f'[{time.strftime("%H:%M:%S")} +{(time.time() - T0) / 60:5.1f} dk] {m}'; print(s, flush=True)
    with open(O / 'birlestir.log', 'a') as f: f.write(s + '\n')


def model(D):
    """D altındaki en çok kayıtlı görüntülü COLMAP modeli."""
    adaylar = [p.parent for p in D.rglob('images.bin')] + [p.parent for p in D.rglob('images.txt')]
    en = max(adaylar, key=lambda p: pycolmap.Reconstruction(str(p)).num_reg_images())
    return en, pycolmap.Reconstruction(str(en))


def merkez(r):
    return {im.name: np.array(im.projection_center()) for im in r.images.values() if im.has_pose}


def umeyama(x, y):
    mx, my = x.mean(0), y.mean(0); X, Y = x - mx, y - my
    U, D, Vt = np.linalg.svd(Y.T @ X / len(x)); Fm = np.eye(3); Fm[2, 2] = np.sign(np.linalg.det(U @ Vt))
    R = U @ Fm @ Vt; s = np.trace(np.diag(D) @ Fm) / (X ** 2).sum(1).mean()
    return s, R, my - s * R @ mx


def ransac(kaynak, hedef):
    ad = sorted(set(kaynak) & set(hedef))
    if len(ad) < 20: raise SystemExit(f'HATA ortak kare az: {len(ad)} (örnek adlar {list(kaynak)[:3]} / {list(hedef)[:3]})')
    x = np.array([kaynak[n] for n in ad]); y = np.array([hedef[n] for n in ad])
    esik = 0.01 * np.median(np.linalg.norm(y - np.median(y, 0), axis=1)); rng = np.random.default_rng(0); en = None
    for _ in range(3000):
        i = rng.choice(len(x), 3, replace=False); s, R, t = umeyama(x[i], y[i])
        ic = np.linalg.norm(s * x @ R.T + t - y, axis=1) < esik
        if en is None or ic.sum() > en.sum(): en = ic
    s, R, t = umeyama(x[en], y[en]); e = np.linalg.norm(s * x[en] @ R.T + t - y[en], axis=1)
    return s, R, t, {'ortak_kare': len(ad), 'ic': int(en.sum()), 'rms_ortak_birim': float(np.sqrt((e ** 2).mean()))}


ETIKET = os.environ.get('ETIKET', '')          # boş: asıl ultra koşuları; 'y1': yöntem 1 (budama + ince ayar) koşuları
EK = f'_{ETIKET}' if ETIKET else ''
KOSU = {SS: f'sinif{EK}' if ETIKET else 'sinif_ultra', SK: f'koridor{EK}' if ETIKET else 'koridor_ultra'}
EK = os.environ.get('CIKIS_EK', EK)            # çıktı adı eki (ör. '_b1k': aynı koşu, yeni kırpma)
R_KOR = float(os.environ.get('R_KOR', 2.0))    # koridor: kamera yolundan yatay uzaklık sınırı (m)
PAY = 0.3                                       # sınıf kutusu dış payı (m)


def sahne(D):
    p = next((D / 'outputs' / KOSU[D]).rglob('scene_transform.json'), None)
    if p is None: return 1.0, np.eye(3), np.zeros(3)
    w = json.loads(p.read_text())['world_from_train']
    return float(w['scale']), np.array(w['rotation']['matrix_3x3']), np.array(w['translation'])


def oku(D):
    p = max((D / 'outputs' / KOSU[D]).rglob('splat.ply'), key=lambda q: q.stat().st_mtime)
    t = PlyData.read(str(p))['vertex'].data; say(f'{p.relative_to(H7)}: {len(t):,} Gaussian, alanlar {len(t.dtype.names)}')
    return t


def sh_matrisi_genel(Q, n):
    """f_rest kanal başına n katsayı (3, 8 veya 15) için bant bazında matris."""
    M = unity_ply.sh_matrisi(Q); return M[:n, :n]


def donustur(t, g, Q, d):
    """X' = g Q X + d (Q ortogonal, yansıma olabilir). Konum, ölçek, yönelim ve SH dönüşür."""
    t = t.copy(); X = np.c_[t['x'], t['y'], t['z']].astype(np.float64); Xn = g * X @ Q.T + d
    t['x'], t['y'], t['z'] = Xn.T.astype(np.float32)
    for i in range(3): t[f'scale_{i}'] = t[f'scale_{i}'] + np.float32(np.log(g))
    q = np.c_[t['rot_0'], t['rot_1'], t['rot_2'], t['rot_3']].astype(np.float64); q /= np.linalg.norm(q, axis=1, keepdims=True)
    Dm = np.diag([1, 1, -1.0]) if np.linalg.det(Q) < 0 else np.eye(3)
    qn = Rotation.from_matrix(Q @ Rotation.from_quat(q[:, [1, 2, 3, 0]]).as_matrix() @ Dm).as_quat()[:, [3, 0, 1, 2]]
    for i in range(4): t[f'rot_{i}'] = qn[:, i].astype(np.float32)
    fr = sorted([a for a in t.dtype.names if a.startswith('f_rest_')], key=lambda a: int(a[7:]))
    if fr:
        n = len(fr) // 3
        if n not in (3, 8, 15): raise SystemExit(f'HATA beklenmeyen SH sayısı {len(fr)}')
        S = np.stack([t[a] for a in fr], 1).astype(np.float64).reshape(-1, 3, n) @ sh_matrisi_genel(Q, n).T
        for j, a in enumerate(fr): t[a] = S.reshape(-1, 3 * n)[:, j].astype(np.float32)
    return t


def xyz(t): return np.c_[t['x'], t['y'], t['z']].astype(np.float64)
def opak(t): return 1 / (1 + np.exp(-t['opacity'].astype(np.float64)))


# --- 1. Sim(3) -> ortak
yo, ro = model(SK / 'sparse_ortak'); ys, rs = model(SS / 'sparse'); yk, rk = model(SK / 'sparse_koridor')
say(f'modeller: ortak {yo.relative_to(H7)} ({ro.num_reg_images()}), sınıf {ys.relative_to(H7)} ({rs.num_reg_images()}), koridor {yk.relative_to(H7)} ({rk.num_reg_images()})')
co = merkez(ro)
As, Ar, At, ai = ransac(merkez(rs), co); Bs, Br, Bt, bi = ransac(merkez(rk), co)
say('sınıf->ortak ' + json.dumps(ai) + ' | koridor->ortak ' + json.dumps(bi))
if ai['ic'] < 0.8 * ai['ortak_kare'] or bi['ic'] < 0.8 * bi['ortak_kare']: say('UYARI iç nokta oranı düşük')


def zincir(s1, R1, t1, s2, R2, t2):  # önce 1 sonra 2
    return s2 * s1, R2 @ R1, s2 * R2 @ t1 + t2


Ws, Wk = sahne(SS), sahne(SK)
Gs = zincir(*Ws, As, Ar, At); Gk = zincir(*Wk, Bs, Br, Bt)                # train -> ortak

# --- 2. Sınıf -> eski Unity çerçevesi
# İlk kestirim yalnız sınıf SfM'inden (eski çerçeve de sınıf modelinden kurulmuştu; ortak modelde koridor zemini eksenleri kaydırıyor)
M0, o0, kutu0, _ = unity_ply.hedef_cerceve(ys, 1.0)                        # p = M (x_w - o), x_w sınıf SfM çerçevesi
ts = oku(SS); Xs0 = xyz(ts); Xs_o = Ws[0] * Xs0 @ Ws[1].T + Ws[2]           # train -> sınıf SfM (dünya)
v = PlyData.read(str(ESKI))['vertex']; E = np.c_[v['x'], v['y'], v['z']].astype(np.float64); Eo = 1 / (1 + np.exp(-np.asarray(v['opacity'], dtype=np.float64)))
K = json.loads(KAPI.read_text()); Pl = K['Pl'] * F
rng = np.random.default_rng(0)
ref = E[(Eo > 0.5) & (E[:, 2] < Pl - 0.2) & (E[:, 1] > -0.3)]; ref = ref[rng.choice(len(ref), min(300_000, len(ref)), replace=False)]
src = Xs_o[opak(ts) > 0.5]; src = src[rng.choice(len(src), min(300_000, len(src)), replace=False)]
P0 = (src - o0) @ M0.T
agac = cKDTree(ref)


def icp(P, s, R, t, n=40, oran=70, taban=0.03):
    for it in range(n):
        Y = s * P @ R.T + t; dd, ii = agac.query(Y, workers=-1)
        m = dd < max(np.percentile(dd, oran), taban)
        s, R, t = umeyama(P[m], agac.data[ii[m]])
    dd = agac.query(s * P @ R.T + t, workers=-1)[0]
    return s, R, t, float(np.median(dd))


# Kaba hizalama kamera yollarıyla: iki model aynı videonun kareleri (zamanlar farklı), yol eğrileri örtüşür.
# Eski kameralar eski birleşik çerçeveye birlestir.py'deki zincirle taşınır (hedef_cerceve 2,10 m -> Rl, dl -> x F).
SPo = 'sfm/loma/sequential_loop/incremental'; Do = H6 / 'derslik4_cekim2'
yo_eski = Do / SPo / 'sparse' / json.load(open(Do / SPo / 'map.json'))['models'][0]['model']
Je = json.loads((H6 / 'derslik4_koridor/logs/hizalama.json').read_text()); Rl, dl = np.array(Je['yatay']['Rl']), np.array(Je['yatay']['dl'])
Me, oe, _, _ = unity_ply.hedef_cerceve(yo_eski, 2.10)
Ce = np.array([im.projection_center() for im in pycolmap.Reconstruction(str(yo_eski)).images.values() if im.has_pose])
Ce = ((2.10 * (Ce - oe) @ Me.T) @ Rl.T + dl) * F
Cn = (np.array(list(merkez(rs).values())) - o0) @ M0.T
def _ic(A): return A[np.linalg.norm(A - np.median(A, 0), axis=1) < 4 * np.median(np.linalg.norm(A - np.median(A, 0), axis=1))]
Ce, Cn = _ic(Ce), _ic(Cn)
np.savez_compressed(O / 'hizalama_tani.npz', Ce=Ce, Cn=Cn, ref=ref[::10], src=P0[::10])
agac_ref = agac; agac = cKDTree(Ce)
k0 = float(np.sqrt(((Ce - Ce.mean(0)) ** 2).sum(1).mean() / ((Cn - Cn.mean(0)) ** 2).sum(1).mean()))
en = None
for yaw in range(0, 360, 5):
    c, sn = np.cos(np.radians(yaw)), np.sin(np.radians(yaw)); Ry = np.array([[c, 0, sn], [0, 1, 0], [-sn, 0, c]])
    s, R, t, med = icp(Cn, k0, Ry, Ce.mean(0) - k0 * Ry @ Cn.mean(0), 30, 80, 0.05)
    if en is None or med < en[3]: en = (s, R, t, med, yaw)
say(f'kamera yolu hizalaması: ilk ölçek {k0:.3f}, en iyi yaw {en[4]}°, ölçek {en[0]:.4f} m/birim, yol medyanı {en[3] * 100:.1f} cm '
    f'(eski {len(Ce)}, yeni {len(Cn)} kamera)')
agac = agac_ref
s, R, t, med = icp(P0[::3], *en[:3], 25)
say(f'Gaussian ICP ara: ölçek {s:.4f}, medyan {med * 100:.1f} cm')
en = (s, R, t, med)
s, R, t, med = icp(P0, *en[:3], 30)
say(f'ICP son: ölçek {s:.4f} m/birim ({s * 100:.2f} cm/birim), medyan uzaklık {med * 100:.2f} cm')
if med > 0.05: say('UYARI ICP medyanı 5 cm üstü, kontrol görseline bak')
if med > 0.10: say('HATA ICP oturmadı (medyan > 10 cm), durduruldu'); raise SystemExit(1)
# sınıf dünyası -> Unity: X_u = s R M0 (x_w - o0) + t ; ortak -> sınıf dünyası: x_w = Ar^T (x_o - At) / As
Qo = (s / As) * R @ M0 @ Ar.T; do = t - s * R @ M0 @ o0 - Qo @ At


def son(G):  # train -> Unity
    Qf = Qo @ (G[0] * G[1]); g = float(np.cbrt(abs(np.linalg.det(Qf)))); return g, Qf / g, Qo @ G[2] + do


gs_, Qs_, ds_ = son(Gs); gk_, Qk_, dk_ = son(Gk)
# Koridor ince ayarı: koridor-ortak eşleşmesi zayıf olabildiğinden (SIFT ortak model / LoMa koridor) koridor, kapıya 10 m
# içindeki bölgede eski metrik koridora (mezurayla doğrulandı: D3, D4) ölçekli ICP ile oturtulur. Düzeltme küçük olmalı.
kx = np.mean(K['kutu']['x']) * F; duz = (1.0, np.eye(3), np.zeros(3))
tk = oku(SK); Xk0 = xyz(tk); opk0 = opak(tk)
Xk = gk_ * Xk0 @ Qk_.T + dk_
yak = lambda A: (A[:, 2] > Pl + 0.3) & (np.hypot(A[:, 0] - kx, A[:, 2] - Pl) < 10) & (A[:, 1] > -0.3)  # noqa: E731
refk = E[(Eo > 0.5) & yak(E)]; refk = refk[rng.choice(len(refk), min(300_000, len(refk)), replace=False)]
srck = Xk[(opk0 > 0.5) & yak(Xk)]; srck = srck[rng.choice(len(srck), min(300_000, len(srck)), replace=False)]
agac = cKDTree(refk); ref = refk
med0 = float(np.median(agac.query(srck, workers=-1)[0]))
s2, R2, t2, medk = icp(srck, 1.0, np.eye(3), np.zeros(3), 40)
aci = float(np.degrees(np.arccos(np.clip((np.trace(R2) - 1) / 2, -1, 1))))
say(f'koridor ICP (kapı çevresi): medyan {med0 * 100:.1f} -> {medk * 100:.1f} cm; düzeltme ölçek {s2:.4f}, açı {aci:.2f}°, öteleme {np.linalg.norm(t2) * 100:.1f} cm')
if medk < med0 and abs(s2 - 1) < 0.05 and aci < 5:
    gk_, Qk_, dk_ = s2 * gk_, R2 @ Qk_, s2 * R2 @ dk_ + t2; Xk = gk_ * Xk0 @ Qk_.T + dk_; duz = (s2, R2, t2)
else:
    say('UYARI koridor ICP düzeltmesi uygulanmadı (büyük ya da kötüleştiriyor)')
say(f'sınıf g={gs_:.4f} det={np.linalg.det(Qs_):+.0f} | koridor g={gk_:.4f} det={np.linalg.det(Qk_):+.0f}')

# --- 3. Kapı kutusu ve kırpma
XA, XB = [x * F for x in K['kutu']['x']]; ZA = K['kutu']['z'][0] * F; UST = K['kutu']['y'][1] * F


def kutuda(X): return (X[:, 0] > XA) & (X[:, 0] < XB) & (X[:, 2] > ZA) & (X[:, 2] < Pl + KIRPMA) & (X[:, 1] > -0.2) & (X[:, 1] < UST)


Xs = gs_ * Xs0 @ Qs_.T + ds_
# Sınıf kutusu: duvar yüzeylerinin sağlam sınırları (yüksek opaklık, 0,2-2,5 m), kuzey kenarı kapı duvarı (Pl)
duv = Xs[(opak(ts) > 0.5) & (Xs[:, 2] < Pl) & (Xs[:, 1] > 0.2) & (Xs[:, 1] < 2.5)]
def kenar(v, alt):
    """Duvar kenarı: 10 cm'lik dilimlerde yoğunluğu, o yarının en yoğun diliminin %20'sini geçen en dış dilim.
    Pencereden görünen dış kısım seyrek kaldığı için yüzdelik yerine bu kullanılır (yüzdelik güneyde 5 m dışarı taşıyordu)."""
    b = np.arange(np.floor(v.min() * 10) / 10, v.max() + 0.1, 0.1); n, _ = np.histogram(v, b); m = np.median(v)
    yari = (b[:-1] < m) if alt else (b[1:] > m); esik = 0.2 * n[yari].max(); i = np.where(yari & (n >= esik))[0]
    return b[i[0]] if alt else b[i[-1] + 1]
x0, x1 = np.percentile(duv[:, 0], [0.5, 99.5]); z0 = kenar(duv[:, 2], True)  # noqa: E305  (doğu duvarı seyrek: x için yüzdelik; güney için yoğunluk)
def sinifta(X, pay=PAY): return (X[:, 0] > x0 - pay) & (X[:, 0] < x1 + pay) & (X[:, 2] > z0 - pay) & (X[:, 2] < Pl + KIRPMA)  # noqa: E301,E302
say(f'kapı düzlemi z={Pl:.3f} m, kutu x {XA:.2f}..{XB:.2f}, z {ZA:.2f}..{Pl + KIRPMA:.2f}, üst {UST:.2f}; '
    f'sınıf kutusu x {x0:.2f}..{x1:.2f}, z {z0:.2f}..{Pl:.2f} (+{PAY} m pay)')
# Sınıf modelinden: sınıf kutusunun içi (duvarlar, diğer kapılar dahil), K3 kutusu hariç. Pencere/kapıdan görünen dış kısım atılır.
tut_s = sinifta(Xs) & ~kutuda(Xs)
sin = donustur(ts[tut_s], gs_, Qs_, ds_)
oz = {'sinif': {'giris': len(ts), 'kutudan_atilan': int(kutuda(Xs).sum()), 'kutu_disi_atilan': int((~sinifta(Xs)).sum()), 'kirpma_sonrasi': int(tut_s.sum())}}
del ts, Xs, Xs0, Xs_o
# Koridor modelinden yalnız asansör -> K3 koridoru ve K3 kutusu: kamera yolunun sınıf dışındaki kısmına yatay uzaklık <= R_KOR,
# sınıf kutusunun dışı (sınıfa ait her şey sınıf modelinden), y -0,3..4 m. Yolun uçları: asansör önü ve K3 kapısı.
YOL = np.array([c for _, c in sorted(merkez(rk).items())])                  # koridor kamera merkezleri (kare sırası), koridor SfM
YOL = (Bs * YOL @ Br.T + Bt) @ Qo.T + do                                    # -> ortak -> Unity
YOL = duz[0] * YOL @ duz[1].T + duz[2]                                      # koridor ICP düzeltmesi
YOLk = YOL[~sinifta(YOL, 0.0)]
uz = cKDTree(YOLk[:, [0, 2]]).query(Xk[:, [0, 2]], workers=-1)[0]
koridorda = (uz <= R_KOR) & (Xk[:, 1] > -0.3) & (Xk[:, 1] < 4.0) & ~sinifta(Xk)
tut_k = koridorda | kutuda(Xk)
kor = donustur(tk[tut_k], gk_, Qk_, dk_)
oz['koridor'] = {'giris': len(tk), 'kutuda_tutulan': int(kutuda(Xk).sum()), 'sinif_kutusunda_atilan': int((sinifta(Xk) & ~kutuda(Xk)).sum()),
                 'yoldan_uzak_atilan': int(((uz > R_KOR) & ~sinifta(Xk)).sum()), 'R_KOR_m': R_KOR, 'kirpma_sonrasi': int(tut_k.sum())}
say(f'koridor yolu: {len(YOL)} kamera, sınıf dışında {len(YOLk)}; uçlar {YOLk[0, [0, 2]].round(2)} .. {YOLk[-1, [0, 2]].round(2)}')
del tk, Xk, Xk0


# --- 4. Temizlik
def temizle(t, koridor, ad):
    X = xyz(t); sc = np.sort(np.exp(np.c_[t['scale_0'], t['scale_1'], t['scale_2']].astype(np.float64)), 1); op = opak(t)
    oran = sc[:, 2] / np.maximum(sc[:, 1], 1e-9); d8 = cKDTree(X).query(X, k=9, workers=-1)[0][:, 1:].mean(1)
    Mk = {'opaklik': op < .05, 'buyuk': sc[:, 2] > 1., 'igne': ((oran > 30) & (sc[:, 2] > .15)) | ((oran > 15) & (sc[:, 2] > .3)), 'yalniz': d8 > .8}
    at = np.logical_or.reduce(list(Mk.values()))
    oz[ad].update({'cikis': int((~at).sum()), **{k: int(v_.sum()) for k, v_ in Mk.items()}}); say(f'{ad} temizlik: {oz[ad]}')
    return t[~at]


sin = temizle(sin, False, 'sinif'); kor = temizle(kor, True, 'koridor')


def yaz(t, ad):
    p = O / ad; PlyData([PlyElement.describe(t, 'vertex')], byte_order='<').write(str(p)); return round(p.stat().st_size / 1e6, 1)


if sin.dtype != kor.dtype: raise SystemExit('HATA alanlar farklı')
oz['mb'] = {'sinif': yaz(sin, f'sinif_spirula{EK}_unity.ply'), 'koridor': yaz(kor, f'koridor_spirula{EK}_unity.ply')}
tum = np.concatenate([sin, kor]); oz['mb']['birlesik'] = yaz(tum, f'birlesik_spirula{EK}_unity.ply'); oz['toplam'] = len(tum)
say(f'yazıldı: {oz["mb"]}, toplam {len(tum):,} Gaussian')

# --- Kontrol görseli: üstten (eski/yeni) ve kapı önden
import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
A = xyz(tum); C = np.clip(np.c_[tum['f_dc_0'], tum['f_dc_1'], tum['f_dc_2']].astype(np.float64) * 0.28209479 + 0.5, 0, 1); op = opak(tum)
m = op > .5; A, C = A[m], C[m]; i = rng.choice(len(A), min(400_000, len(A)), replace=False)
f, a = plt.subplots(1, 3, figsize=(24, 8))
e = E[rng.choice(len(E), 200_000, replace=False)]
a[0].scatter(e[:, 0], e[:, 2], s=.1, c='tab:blue', alpha=.5, label='eski birleşik'); a[0].scatter(A[i, 0], A[i, 2], s=.1, c='tab:orange', alpha=.5, label='spirula')
a[0].plot(YOL[:, 0], YOL[:, 2], 'k-', lw=.5); a[0].set_aspect('equal'); a[0].legend(markerscale=30); a[0].set_title(f'üstten hizalama, ICP medyan {med * 100:.1f} cm')
y = (A[i, 1] > -.3) & (A[i, 1] < 2.6); a[1].scatter(A[i][y, 0], A[i][y, 2], s=.2, c=C[i][y]); a[1].plot(YOLk[:, 0], YOLk[:, 2], 'w-', lw=.6); a[1].plot([x0, x1, x1, x0, x0], [z0, z0, Pl, Pl, z0], 'c--', lw=.8)
a[1].plot(YOLk[0, 0], YOLk[0, 2], 'g^', ms=10); a[1].set_aspect('equal'); a[1].set_facecolor('k')
a[1].set_title(f'birleşik, üstten (beyaz: koridor yolu, yeşil: yol başı, mavi: sınıf kutusu, R={R_KOR} m)')
w = (A[:, 0] > XA - 2.5) & (A[:, 0] < XB + 2.5) & (A[:, 2] > Pl - 1.3 * F - 0.1) & (A[:, 2] < Pl) & (A[:, 1] > -.3) & (A[:, 1] < 3.6)
o_ = np.argsort(A[w, 2]); a[2].scatter(A[w, 0][o_], A[w, 1][o_], s=1.2, c=C[w][o_]); a[2].plot([XA, XB, XB, XA, XA], [0, 0, UST, UST, 0], 'r-', lw=1)
a[2].set_aspect('equal'); a[2].set_facecolor('k'); a[2].set_title('K3 kapısı, sınıf içinden (kırmızı: koridordan alınan kutu)')
f.tight_layout(); f.savefig(O / f'kontrol_birlestir{EK}.png', dpi=100)
(O / f'birlestir{EK}.json').write_text(json.dumps({'sinif_ortak': ai, 'koridor_ortak': bi, 'icp': {'olcek_m_birim_ortak': s, 'medyan_cm': med * 100},
                                              'sinif': {'g': gs_, 'Q': Qs_.tolist(), 'd': ds_.tolist()}, 'koridor': {'g': gk_, 'Q': Qk_.tolist(), 'd': dk_.tolist(), 'icp_med_cm': [med0 * 100, medk * 100]},
                                              'kapi': {'Pl': Pl, 'x': [XA, XB], 'z': [ZA, Pl + KIRPMA], 'ust': UST}, 'ozet': oz}, indent=1))
say('BİRLEŞTİRME BİTTİ')
