"""Derslik 3 + Derslik 3 koridoru + Derslik 4 + Derslik 4 koridoru -> tek metrik Unity modeli (Colab L4, eğitim yok).

Krokiye göre: iki derslik paralel, aralarında ve Derslik 4'ün altında koridor, sağda asansörlerin olduğu dik koridor.
Hedef çerçeve: B3K VR modelinin çerçevesi (metre, zemin y=0, Unity sol el). Derslik 4 tarafı değişmez:
  spirula_birlesik/{sinif,koridor}_spirula_b3k_unity.ply (B3K = son VR modeli).
Derslik 3 tarafı (01.12 çekimi, B3K yöntemiyle eğitilen hafif modeller): sinif_b3 (0,8 M) ve koridor_b3 (0,4 M).

Hizalama tahminle değil, ortak görüntülerle (hizala_koridor.py yöntemi):
  1. D4 koridoru (hafta 6 kareleri, LoMa SfM; Unity'ye hizalama.json zinciri x F) ile D3 koridoru asansör
     bölgesini birlikte görür. SIFT kaba eşleştirme ile ortak görüşlü kareler bulunur, bunlarla küçük ortak SfM
     kurulur; aynı kameraların merkezlerinden RANSAC + Umeyama ile D3 koridor SfM -> Unity çıkar.
  2. D3 sınıfı ile D3 koridoru D3 kapısını birlikte görür: aynı yöntemle D3 sınıf SfM -> D3 koridor SfM.
  3. Splat'lar scene_transform.json (world_from_train) ile kendi SfM'lerine, oradan Unity'ye taşınır.
  4. Sınırlı ICP düzeltmesi (ortak bölgede, ölçek < %2, açı < 2°, öteleme < 15 cm; aksi hâlde uygulanmaz).
  5. Kırpma: D3 sınıfı kendi duvar kutusuna (+0,3 m); koridorlar kamera yolunun 2 m çevresine. İki koridorun
     örtüştüğü yerde (asansör önü) her Gaussian kamera yolu kendisine daha yakın olan modelden alınır;
     koridorların sınıf kutularının içindeki kısmı atılır. Temizlik eşikleri birlestir_b3.py ile aynı.
Bağımsız denetimler (hizalamada kullanılmaz): D3 zemin kotu, ICP öncesi ortak bölge uzaklıkları.
Çıktı: Hafta 8 Çalışmaları/birlesik_d3d4/ birlesik_d3d4_unity.ply, parçalar, birlestir_d3d4.json, kontrol_d3d4.png
Kullanım (defter, L4): !python3 -u "/content/drive/MyDrive/Hafta 8 Çalışmaları/betikler/derslik3/birlestir_d3d4.py"
"""
import csv
import json
import os
import shutil
import site
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

MD = Path('/content/drive/MyDrive')
H6, H7, H8 = MD / 'Hafta 6 Çalışmaları', MD / 'Hafta 7 Çalışmaları', MD / 'Hafta 8 Çalışmaları'
D3 = H8 / 'derslik3'; O = H8 / 'birlesik_d3d4'; O.mkdir(exist_ok=True)
K4 = H6 / 'derslik4_koridor'; SB = H7 / 'spirula_birlesik'
W = Path('/content/bd'); IM = W / 'images'; W.mkdir(exist_ok=True)
COLMAP = '/content/colmap/bin/colmap'; CUDA = '/usr/local/cuda-12.8'
TGZ = H6 / 'kurulum/colmap_4.2.1_u2404_cu128_l4.tgz'; SPo = 'sfm/loma/sequential_loop/incremental'
VIDEO_K3 = H8 / 'cekimler/A001_12011234_C002.mov'
F = 212.51 / 210.0; R_KOR = 2.0; PAY = 0.3
T0 = time.time()


def say(m):
    s = f'[{time.strftime("%H:%M:%S")} +{(time.time() - T0) / 60:5.1f} dk] {m}'; print(s, flush=True)
    with open(O / 'birlestir.log', 'a') as f: f.write(s + '\n')


def dur(m): say('HATA ' + m); raise SystemExit(1)


# ---------------------------------------------------------------- 0. Girdiler (kurulumdan önce: eksik varsa hemen dur)
def kosu_dizini(kok, ad):
    for d in [kok / 'outputs' / ad, kok / 'outputs_yedek' / ad]:
        if d.is_dir() and any(d.glob('step-*.ckpt/splat.ply')): return d
    c = [p for p in kok.glob('**/splat.ply') if f'/{ad}/' in str(p)]
    return max(c, key=lambda p: p.stat().st_mtime).parent.parent if c else None


GIR = {'tgz': TGZ, 'unity_ply': H6 / 'betikler_koridor/unity_ply.py', 'k4_kareler': K4 / 'frames_1080',
       'k4_hizalama': K4 / 'logs/hizalama.json', 'k4_map': K4 / SPo / 'map.json', 'b3k_json': SB / 'birlestir_b3k.json',
       'b3k_sinif': SB / 'sinif_spirula_b3k_unity.ply', 'b3k_koridor': SB / 'koridor_spirula_b3k_unity.ply',
       'k3_sfm': D3 / 'koridor/sfm/sparse_video'}
eksik = [f'{k}: {v}' for k, v in GIR.items() if not v.exists()]
RK3 = kosu_dizini(D3 / 'koridor', 'koridor_b3') or kosu_dizini(D3 / 'ek', 'koridor_b3')   # B3K kuyruğu (ek_h8.py) derslik3/ek altına yazdı
RS3 = kosu_dizini(D3 / 'sinif', 'sinif_b3') or kosu_dizini(D3 / 'ek', 'sinif_b3')
if RK3 is None: eksik.append('koridor_b3 çıktısı (derslik3/koridor/outputs*, derslik3/ek/outputs*)')
elif not any(RK3.rglob('scene_transform.json')): eksik.append(f'scene_transform.json yok: {RK3}')
if RS3 is None: eksik.append('sinif_b3 çıktısı (derslik3/sinif/outputs*)')
S3_SP = next((p for p in [D3 / 'aktarim/sinif_B/sparse', D3 / 'sinif/veri/sinif_B/sparse'] if p.exists()), None)
if S3_SP is None: eksik.append('D3 sınıf SfM (aktarim/sinif_B/sparse)')
s_ilk = sorted((D3 / 'sinif/kareler_yedek').glob('**/0001_train.jpg')) if (D3 / 'sinif/kareler_yedek').exists() else []
if not s_ilk: eksik.append('D3 sınıf kareleri (sinif/kareler_yedek/**/0001_train.jpg)')
if eksik: dur('eksik girdi:\n  ' + '\n  '.join(eksik))
S3_IMG = sorted(s_ilk, key=lambda p: ('sfm' not in str(p), str(p)))[0].parent
k_ilk = sorted((D3 / 'koridor').glob('**/0001_train.jpg'))
K3_IMG = k_ilk[0].parent if k_ilk else None
if K3_IMG is None and not ((D3 / 'koridor/logs/secilen_kareler.csv').exists() and VIDEO_K3.exists()):
    dur('D3 koridor kareleri yok ve videodan çıkarmak için secilen_kareler.csv / video bulunamadı')
say(f'girdiler tamam: koridor_b3 {RK3.relative_to(MD)}, sinif_b3 {RS3.relative_to(MD)}, D3 sınıf SfM {S3_SP.relative_to(MD)}, '
    f'D3 sınıf kareleri {S3_IMG.relative_to(MD)}, D3 koridor kareleri {K3_IMG.relative_to(MD) if K3_IMG else "videodan çıkarılacak"}')

# ---------------------------------------------------------------- 1. Kurulum (hizala_koridor.py ile aynı)
kur = f'''set -e
pip install -q nvidia-cublas-cu12 nvidia-cudnn-cu12 nvidia-cufft-cu12 nvidia-cuda-runtime-cu12 nvidia-curand-cu12 nvidia-cusparse-cu12 nvidia-cusolver-cu12 nvidia-nvjitlink-cu12 pycolmap-cuda12==4.2.1 plyfile scipy matplotlib
tar xzf "{TGZ}" -C /content
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq libboost-program-options-dev libgoogle-glog-dev libopenimageio-dev libmetis-dev libsqlite3-dev libceres-dev libcurl4-openssl-dev libcgal-dev libglew-dev libboost-graph1.83.0 libboost-regex1.83.0 > /dev/null
if [ ! -x {CUDA}/bin/nvcc ]; then
  wget -q https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/cuda-keyring_1.1-1_all.deb -O /tmp/ck.deb
  dpkg -i /tmp/ck.deb; apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq cuda-toolkit-12-8 > /dev/null
fi
'''


def kos(*a, log='colmap.log', env=None):
    t = time.time()
    with open(W / log, 'a') as f:
        rc = subprocess.call([str(x) for x in a], stdout=f, stderr=subprocess.STDOUT, env=env)
    if rc:
        shutil.copy(W / log, O / f'hata_{log}'); dur(f'rc={rc}: {[str(x) for x in a[:2]]} (günlük: hata_{log})')
    return (time.time() - t) / 60


(W / 'kur.sh').write_text(kur)
if not Path(COLMAP).exists():
    say(f'kurulum {kos("bash", W / "kur.sh", log="kurulum.log"):.1f} dk')
libs = [str(d / 'lib') for sp in site.getsitepackages() if (Path(sp) / 'nvidia').is_dir() for d in sorted((Path(sp) / 'nvidia').iterdir()) if (d / 'lib').is_dir()]
E = {**os.environ, 'LD_LIBRARY_PATH': ':'.join(libs + ['/content/colmap/lib', f'{CUDA}/lib64', os.environ.get('LD_LIBRARY_PATH', '')])}
os.environ['LD_LIBRARY_PATH'] = E['LD_LIBRARY_PATH']
sys.path.insert(0, str(H6 / 'betikler_koridor')); sys.dont_write_bytecode = True
import numpy as np  # noqa: E402
import pycolmap  # noqa: E402
from plyfile import PlyData, PlyElement  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402
from scipy.spatial.transform import Rotation  # noqa: E402
import unity_ply  # noqa: E402

OZ = {}


def model(D):
    ad = [p.parent for p in D.rglob('images.bin')] + [p.parent for p in D.rglob('images.txt')]
    if not ad: dur(f'COLMAP modeli yok: {D}')
    en = max(ad, key=lambda p: pycolmap.Reconstruction(str(p)).num_reg_images()); return en, pycolmap.Reconstruction(str(en))


def merkez(r, on='', taban=False):
    return {on + (Path(im.name).name if taban else im.name): np.array(im.projection_center()) for im in r.images.values() if im.has_pose}


def af(A, b): M = np.eye(4); M[:3, :3] = A; M[:3, 3] = b; return M        # x -> A x + b
def uy(M, X): return X @ M[:3, :3].T + M[:3, 3]
def sim(s, R, t): return af(s * R, t)


def umeyama(x, y):
    mx, my = x.mean(0), y.mean(0); X, Y = x - mx, y - my
    U, D, Vt = np.linalg.svd(Y.T @ X / len(x)); Fm = np.eye(3); Fm[2, 2] = np.sign(np.linalg.det(U @ Vt))
    R = U @ Fm @ Vt; s = np.trace(np.diag(D) @ Fm) / (X ** 2).sum(1).mean(); return s, R, my - s * R @ mx


def ransac(kay, hed, ad_):
    ad_ = [n for n in ad_ if n in kay and n in hed]
    if len(ad_) < 12: dur(f'ortak kamera az ({len(ad_)})')
    x = np.array([kay[n] for n in ad_]); y = np.array([hed[n] for n in ad_])
    esik = 0.02 * np.median(np.linalg.norm(y - np.median(y, 0), axis=1)); rng = np.random.default_rng(0); en = None
    for _ in range(3000):
        i = rng.choice(len(x), 3, replace=False); s, R, t = umeyama(x[i], y[i])
        ic = np.linalg.norm(s * x @ R.T + t - y, axis=1) < esik
        if en is None or ic.sum() > en.sum(): en = ic
    s, R, t = umeyama(x[en], y[en]); e = np.linalg.norm(s * x[en] @ R.T + t - y[en], axis=1)
    return sim(s, R, t), {'n': len(ad_), 'ic': int(en.sum()), 'rms_hedef_birim': round(float(np.sqrt((e ** 2).mean())), 4)}


# ---------------------------------------------------------------- 2. Kareler
for d in ('k4', 'k3', 's3'): (IM / d).mkdir(parents=True, exist_ok=True)
J = json.loads(GIR['k4_hizalama'].read_text())
MK = K4 / SPo / 'sparse' / json.load(open(GIR['k4_map']))['models'][0]['model']; rk4 = pycolmap.Reconstruction(str(MK))
k4_ad = sorted(n for n in merkez(rk4) if (GIR['k4_kareler'] / n).exists())
if len(k4_ad) < 150: dur(f'D4 koridor SfM adları karelerle eşleşmedi ({len(k4_ad)})')
for n in k4_ad:
    if not (IM / 'k4' / n).exists(): shutil.copy(GIR['k4_kareler'] / n, IM / 'k4' / n)

yk3, rk3 = model(GIR['k3_sfm']); ys3, rs3 = model(S3_SP)
k3_ad = sorted(Path(n).name for n in merkez(rk3))
s3_tum = sorted(Path(im.name).name for im in rs3.images.values() if im.has_pose and im.name.startswith('video/'))
s3_ad = s3_tum[::2]                                                                 # 750 kare: kaba ve mini SfM için yeter
if K3_IMG is None and not all((IM / 'k3' / n).exists() for n in k3_ad):
    say('D3 koridor kareleri videodan çıkarılıyor (seçilen kareler listesiyle, 1920x1080)')
    sat = list(csv.DictReader(open(D3 / 'koridor/logs/secilen_kareler.csv')))
    V = W / 'k3.mov'; shutil.copy(VIDEO_K3, V); tmp = W / 'k3_tmp'; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
    q = chr(39); sel = '+'.join('eq(n' + chr(92) + ',' + s['video_kare'] + ')' for s in sat)
    (W / 'sel.txt').write_text('[0:v]select=' + q + sel + q + ',scale=1920:1080:flags=lanczos[c]')
    kos('ffmpeg', '-v', 'error', '-y', '-i', V, '-filter_complex_script', W / 'sel.txt', '-map', '[c]', '-fps_mode', 'passthrough', '-q:v', '2', tmp / '%04d.jpg', log='ffmpeg.log')
    fl = sorted(tmp.glob('*.jpg'))
    if len(fl) != len(sat): dur(f'çıkarılan kare sayısı {len(fl)} != {len(sat)}')
    for f, s in zip(fl, sat): f.rename(IM / 'k3' / s['ad'])
    V.unlink()
elif K3_IMG is not None:
    for n in k3_ad:
        if not (IM / 'k3' / n).exists() and (K3_IMG / n).exists(): shutil.copy(K3_IMG / n, IM / 'k3' / n)
for n in s3_ad:
    if not (IM / 's3' / n).exists(): shutil.copy(S3_IMG / n, IM / 's3' / n)
k3_ad = [n for n in k3_ad if (IM / 'k3' / n).exists()]; s3_ad = [n for n in s3_ad if (IM / 's3' / n).exists()]
say(f'kareler: D4 koridor {len(k4_ad)}, D3 koridor {len(k3_ad)}, D3 sınıf {len(s3_ad)} (her 2. kare)')
if min(len(k3_ad), len(s3_ad)) < 150: dur('kare eksik')

# ---------------------------------------------------------------- 3. SIFT + kaba eşleştirme + mini SfM (iki çift)
DB = W / 'bd.db'
tum = [f'k4/{n}' for n in k4_ad] + [f'k3/{n}' for n in k3_ad] + [f's3/{n}' for n in s3_ad]
(W / 'tum.txt').write_text('\n'.join(tum) + '\n')
if not (W / 'cikarma.ok').exists():
    dk = kos(COLMAP, 'feature_extractor', '--database_path', DB, '--image_path', IM, '--image_list_path', W / 'tum.txt',
             '--ImageReader.single_camera_per_folder', 1, '--ImageReader.camera_model', 'OPENCV', '--FeatureExtraction.type', 'SIFT', env=E)
    (W / 'cikarma.ok').touch(); say(f'SIFT çıkarma {dk:.1f} dk ({len(tum)} kare)')


def esle(ad, cift):
    if (W / (ad + '.ok')).exists(): return
    (W / ad).write_text('\n'.join(f'{a} {b}' for a, b in cift) + '\n')
    dk = kos(COLMAP, 'matches_importer', '--database_path', DB, '--match_list_path', W / ad, '--match_type', 'pairs',
             '--FeatureMatching.type', 'SIFT_BRUTEFORCE', env=E)
    (W / (ad + '.ok')).touch(); say(f'{ad}: {len(cift)} çift, {dk:.1f} dk')


def puanlar(A, B, izin=None):
    """Veritabanındaki doğrulanmış eşleşmelerden (>= 30 iç nokta) A ve B karelerinin karşı tarafla ortak görüş puanı.
    izin: yalnız bu çiftler sayılır (kaba eşleştirme listesi; sonradan eklenen mini çiftler seçimi değiştirmesin)."""
    con = sqlite3.connect(DB); ad = dict(con.execute('select image_id, name from images')); pa, pb = {}, {}
    Aset, Bset = set(A), set(B)
    for pid, rows in con.execute('select pair_id, rows from two_view_geometries where rows >= 30'):
        i2 = pid % 2147483647; i1 = (pid - i2) // 2147483647; x, y = ad[i1], ad[i2]
        if izin is not None and frozenset((x, y)) not in izin: continue
        for u, v in ((x, y), (y, x)):
            if u in Aset and v in Bset: pa[u] = pa.get(u, 0) + rows; pb[v] = pb.get(v, 0) + rows
    con.close(); return pa, pb


def ortak_sfm(etk, A, B, sa, sb, zorunlu=True):
    """A, B: 'klasör/ad' listeleri (zaman sırasında). Ortak görüşlü kareler + komşuları ile mini SfM.
    Dönüş: iki çekimden de >= 12 kare içeren bütün mini modeller [(merkezler, (nA, nB))], en kalabalık önce."""
    kaba = [(a, b) for a in A[::sa] for b in B[::sb]]; esle(f'kaba_{etk}.txt', kaba)
    pa, pb = puanlar(A, B, {frozenset(c) for c in kaba})
    say(f'{etk}: ortak görüşlü kare A {len(pa)}, B {len(pb)}; en yüksek puanlar A {sorted(pa.values())[-3:]}, B {sorted(pb.values())[-3:]}')
    if min(len(pa), len(pb)) < 8:
        if zorunlu: dur(f'{etk}: iki çekim ortak bölge görmüyor (kaba eşleştirme)')
        return []

    def sec(L, p):
        ix = {n: i for i, n in enumerate(L)}; s = set()
        for n in sorted(p, key=p.get)[-40:]: s |= {L[j] for j in range(ix[n] - 2, ix[n] + 3) if 0 <= j < len(L)}
        return sorted(s, key=ix.get)[:130]
    ma, mb = sec(A, pa), sec(B, pb); mini = ma + mb
    esle(f'mini_{etk}.txt', [(mini[i], mini[j]) for i in range(len(mini)) for j in range(i + 1, len(mini))])
    Om = W / f'mini_{etk}'; liste = W / f'mini_{etk}_liste.txt'
    eski = Om.is_dir() and liste.exists() and liste.read_text() == '\n'.join(mini) + '\n' and any(p.is_dir() for p in Om.iterdir())
    if eski: dk = 0.0
    else:
        shutil.rmtree(Om, ignore_errors=True); Om.mkdir(); liste.write_text('\n'.join(mini) + '\n')
        dk = kos(COLMAP, 'mapper', '--database_path', DB, '--image_path', IM, '--Mapper.image_list_path', liste, '--output_path', Om, env=E)
    Aset, Bset = set(A), set(B); adaylar = []
    for d in sorted(p for p in Om.iterdir() if p.is_dir()):
        r = pycolmap.Reconstruction(str(d)); c = merkez(r); n = (sum(k in Aset for k in c), sum(k in Bset for k in c))
        say(f'{etk} mini model {d.name}: A {n[0]}, B {n[1]}, nokta {r.num_points3D()}')
        if min(n) >= 12: adaylar.append((c, n, f'{etk}/{d.name}'))
    say(f'{etk} mini SfM: {len(ma)} + {len(mb)} kare, mapper {dk:.1f} dk{" (önceki çalıştırmadan)" if eski else ""}')
    if zorunlu and not adaylar: dur(f'{etk}: mini model iki çekimi birleştiremedi')
    OZ[f'mini_{etk}'] = {'kare_A': len(ma), 'kare_B': len(mb), 'modeller': [a[1] for a in adaylar]}
    return sorted(adaylar, key=lambda a: -min(a[1]))


# ---------------------------------------------------------------- 4. Dönüşüm zinciri
# D4 koridor SfM dünyası -> B3K Unity: Xu = F (Rl (g Q (Kk Mk (x - ok)) + d) + dl)   (hizala_koridor.py + birlestir_b3.py)
Kk = float(J['kk_m']); Mk, ok, _, _ = unity_ply.hedef_cerceve(MK, Kk)
gU, QU, dU = J['unity']['g'], np.array(J['unity']['Q']), np.array(J['unity']['d']); Rl, dl = np.array(J['yatay']['Rl']), np.array(J['yatay']['dl'])
A_k4 = F * Rl @ (gU * QU @ (Kk * Mk)); T_k4u = af(A_k4, F * (Rl @ (gU * QU @ (-Kk * Mk @ ok) + dU) + dl))
c4 = merkez(rk4); U4 = dict(zip([f'k4/{n}' for n in k4_ad], uy(T_k4u, np.array([c4[n] for n in k4_ad]))))
say(f'D4 koridor kameraları Unity\'de: yükseklik medyanı {np.median([v[1] for v in U4.values()]):.2f} m (beklenen ~1,2-1,6)')
YANSIMA = np.linalg.det(A_k4) < 0; Dz = np.diag([1, 1, -1.0]) if YANSIMA else np.eye(3)
B3 = json.loads(GIR['b3k_json'].read_text()); x40, x41, z40, Pl4 = B3['sinif_kutusu']
def d4ta(X, p=0.0): return (X[:, 0] > x40 - p) & (X[:, 0] < x41 + p) & (X[:, 2] > z40 - p) & (X[:, 2] < Pl4 + p)  # noqa: E302
W3k = {f'k3/{Path(n).name}': v for n, v in merkez(rk3).items()}
W3s = {f's3/{Path(n).name}': v for n, v in merkez(rs3).items()}

A4 = [f'k4/{n}' for n in k4_ad]; A3 = [f'k3/{n}' for n in k3_ad]; S3 = [f's3/{n}' for n in s3_ad]

# 4a. D3 kapısı: D3 sınıf SfM -> D3 koridor SfM
c_sk = ortak_sfm('d3_kapi', S3, A3, 3, 3)[0][0]
T_ms, i_ms = ransac(c_sk, W3s, S3); T_mk2, i_mk2 = ransac(c_sk, W3k, A3)
T_3s3k = T_mk2 @ np.linalg.inv(T_ms)                                          # D3 sınıf SfM -> D3 koridor SfM

# 4b. Koridor köprüsü. İlk denemede iki derslik içi (aynı mobilya, aynı tahta) birbirine eşleşti ve D3, D4'ün üstüne
# oturdu. Bu yüzden köprüde sınıf içini ve kapı önünü gören kareler çıkarılır:
#   D4 koridoru: Unity'de D4 kutusunun 1,5 m çevresindeki kareler;  D3 koridoru: D3 sınıf kareleriyle ortak görüşlü
#   kareler (veritabanındaki eşleşmeler) ve zaman sırasında ±10 komşuları.
ix3 = {n: i for i, n in enumerate(A3)}; gor3, _ = puanlar(A3, S3)
yasak3 = {A3[j] for n in gor3 for j in range(ix3[n] - 10, ix3[n] + 11) if 0 <= j < len(A3)}
A3d = [n for n in A3 if n not in yasak3]
A4d = [n for n in A4 if not d4ta(U4[n][None], 1.5)[0]]
say(f'koridor köprüsü için sınıf dışı kareler: D4 koridor {len(A4d)}/{len(A4)}, D3 koridor {len(A3d)}/{len(A3)}')
adaylar = ortak_sfm('koridorlar_dis', A4d, A3d, 2, 2, zorunlu=False) + ortak_sfm('koridorlar', A4, A3, 3, 3, zorunlu=False)
if not adaylar: dur('koridor köprüsü kurulamadı')


def zincir(c_kk):
    T_mu, i_mu = ransac(c_kk, {k: Dz @ v for k, v in U4.items()}, A4); T_mu = af(Dz, np.zeros(3)) @ T_mu
    T_m3k, i_m3k = ransac(c_kk, W3k, A3); T_3ku = T_mu @ np.linalg.inv(T_m3k)
    e = [np.linalg.norm(uy(T_mu, c_kk[n][None])[0] - U4[n]) for n in A4 if n in c_kk]
    Ys = uy(T_3ku @ T_3s3k, np.array(list(W3s.values()))); Yk = uy(T_3ku, np.array(list(W3k.values())))
    return T_3ku, {'mini_unity': i_mu, 'mini_d3koridor': i_m3k, 'd4_kamera_cm': [round(float(np.median(e)) * 100, 1), round(float(np.percentile(e, 90)) * 100, 1)],
                   'd3_sinif_d4_icinde': round(float(d4ta(Ys).mean()), 3), 'd3_sinif_y_medyan': round(float(np.median(Ys[:, 1])), 2),
                   'd3_sinif_merkez_xz': [round(float(v), 1) for v in np.median(Ys[:, [0, 2]], 0)]}, Ys, Yk


sonuc = []
for c, n, ad_ in adaylar:
    try: T, b, Ys, Yk = zincir(c)
    except SystemExit: continue
    sonuc.append((ad_, T, b, Ys, Yk)); say(f'aday {ad_} (A {n[0]}, B {n[1]}): {json.dumps(b)}')
OZ['koridor_adaylari'] = {s[0]: s[2] for s in sonuc}

# Aday görseli (her durumda yazılır): D4 kutusu, D4 koridor yolu, her adayın D3 koridor yolu ve D3 sınıf kameraları
import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
U4p = np.array(list(U4.values()))
f, a = plt.subplots(1, max(1, len(sonuc)), figsize=(8 * max(1, len(sonuc)), 8), squeeze=False)
for g_, (ad_, T, b, Ys, Yk) in zip(a[0], sonuc):
    g_.plot([x40, x41, x41, x40, x40], [z40, z40, Pl4, Pl4, z40], 'b--', lw=1, label='D4 sınıf kutusu')
    g_.plot(U4p[:, 0], U4p[:, 2], 'c.', ms=2, label='D4 koridor kameraları')
    g_.plot(Yk[:, 0], Yk[:, 2], '.', c='orange', ms=2, label='D3 koridor kameraları')
    g_.plot(Ys[:, 0], Ys[:, 2], 'r.', ms=1, alpha=.3, label='D3 sınıf kameraları')
    g_.set_title(f'{ad_}: D3 sınıfının D4 içinde kalan payı {b["d3_sinif_d4_icinde"]}'); g_.set_aspect('equal'); g_.grid(alpha=.3); g_.legend(markerscale=6, fontsize=8)
f.tight_layout(); f.savefig(O / 'adaylar_d3d4.png', dpi=80); plt.close(f)

iyi = [s for s in sonuc if s[2]['d3_sinif_d4_icinde'] <= 0.2 and s[2]['d4_kamera_cm'][0] < 10]
if not iyi: dur('hiçbir koridor köprüsü adayı D3 sınıfını D4 dışına koymadı (adaylar_d3d4.png ve koridor_adaylari)')
ad_sec, T_3ku, b_sec, _, _ = iyi[0]
OZ['ransac'] = {'secilen_kopru': ad_sec, **{k: b_sec[k] for k in ('mini_unity', 'mini_d3koridor')}, 'mini2_d3sinif': i_ms, 'mini2_d3koridor': i_mk2, 'yansima': bool(YANSIMA)}
OZ['denetim_d4_kamera_cm'] = b_sec['d4_kamera_cm']
say(f'seçilen köprü {ad_sec}; RANSAC ' + json.dumps(OZ['ransac']))
say(f'denetim: ortak modeldeki D4 kameralarının Unity konum hatası medyan {OZ["denetim_d4_kamera_cm"][0]} cm, p90 {OZ["denetim_d4_kamera_cm"][1]} cm')


def sahne(D):
    p = next(D.rglob('scene_transform.json'), None)
    if p is None: dur(f'scene_transform.json yok: {D}')
    w = json.loads(p.read_text())['world_from_train']
    return sim(float(w['scale']), np.array(w['rotation']['matrix_3x3']), np.array(w['translation']))


def splat(D):
    p = max(D.glob('step-*.ckpt/splat.ply'), key=lambda q: q.stat().st_mtime); t = PlyData.read(str(p))['vertex'].data
    say(f'{p.relative_to(MD)}: {len(t):,} Gaussian'); return t


def gQd(M):
    A = M[:3, :3]; g = float(np.cbrt(abs(np.linalg.det(A)))); Q = A / g
    if np.abs(Q.T @ Q - np.eye(3)).max() > 1e-3: dur('zincir dik değil')
    return g, Q, M[:3, 3]


def xyz(t): return np.c_[t['x'], t['y'], t['z']].astype(np.float64)
def opak(t): return 1 / (1 + np.exp(-t['opacity'].astype(np.float64)))


def donustur(t, g, Q, d):
    t = t.copy(); X = xyz(t) * g @ Q.T + d; t['x'], t['y'], t['z'] = X.T.astype(np.float32)
    for i in range(3): t[f'scale_{i}'] = t[f'scale_{i}'] + np.float32(np.log(g))
    q = np.c_[t['rot_0'], t['rot_1'], t['rot_2'], t['rot_3']].astype(np.float64); q /= np.linalg.norm(q, axis=1, keepdims=True)
    Dm = np.diag([1, 1, -1.0]) if np.linalg.det(Q) < 0 else np.eye(3)
    qn = Rotation.from_matrix(Q @ Rotation.from_quat(q[:, [1, 2, 3, 0]]).as_matrix() @ Dm).as_quat()[:, [3, 0, 1, 2]]
    for i in range(4): t[f'rot_{i}'] = qn[:, i].astype(np.float32)
    fr = sorted([a for a in t.dtype.names if a.startswith('f_rest_')], key=lambda a: int(a[7:]))
    if fr:
        n = len(fr) // 3; S = np.stack([t[a] for a in fr], 1).astype(np.float64).reshape(-1, 3, n) @ unity_ply.sh_matrisi(Q)[:n, :n].T
        for j, a in enumerate(fr): t[a] = S.reshape(-1, 3 * n)[:, j].astype(np.float32)
    return t


M_k3 = T_3ku @ sahne(RK3); M_s3 = T_3ku @ T_3s3k @ sahne(RS3)                  # train -> Unity
tk3, ts3 = splat(RK3), splat(RS3)
Xk3, Xs3 = uy(M_k3, xyz(tk3)), uy(M_s3, xyz(ts3))
Yk3 = uy(T_3ku, np.array(list(W3k.values())))                                  # D3 koridor kamera yolu (Unity)
Ys3 = uy(T_3ku @ T_3s3k, np.array(list(W3s.values())))                         # D3 sınıf kameraları (Unity)
U4p = np.array(list(U4.values()))

# B3K Derslik 4 parçaları (değişmez)
v4s = PlyData.read(str(GIR['b3k_sinif']))['vertex'].data; v4k = PlyData.read(str(GIR['b3k_koridor']))['vertex'].data
say(f'D4 sınıf kutusu x {x40:.2f}..{x41:.2f}, z {z40:.2f}..{Pl4:.2f}; D3 sınıf kameraları x {np.percentile(Ys3[:, 0], 5):.1f}..{np.percentile(Ys3[:, 0], 95):.1f}, '
    f'z {np.percentile(Ys3[:, 2], 5):.1f}..{np.percentile(Ys3[:, 2], 95):.1f}, y medyan {np.median(Ys3[:, 1]):.2f} m')
if d4ta(Ys3).mean() > 0.2: dur('D3 sınıfı D4 sınıfının içine düştü: hizalama yanlış (kontrol için mini SfM günlüklerine bak)')


# ---------------------------------------------------------------- 5. Sınırlı ICP düzeltmeleri
def icp(src, ref, n=30):
    agac = cKDTree(ref); med0 = float(np.median(agac.query(src, workers=-1)[0])); s, R, t = 1.0, np.eye(3), np.zeros(3)
    for _ in range(n):
        dd, ii = agac.query(s * src @ R.T + t, workers=-1); m = dd < max(np.percentile(dd, 70), 0.03); s, R, t = umeyama(src[m], ref[ii[m]])
    med1 = float(np.median(agac.query(s * src @ R.T + t, workers=-1)[0])); aci = float(np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))))
    ok_ = med1 < med0 and abs(s - 1) < 0.02 and aci < 2 and np.linalg.norm(t) < 0.15
    return ok_, sim(s, R, t), {'medyan_once_cm': round(med0 * 100, 2), 'medyan_sonra_cm': round(med1 * 100, 2), 'olcek': round(s, 4),
                               'aci_der': round(aci, 2), 'oteleme_cm': round(float(np.linalg.norm(t)) * 100, 1), 'uygulandi': bool(ok_)}


rng = np.random.default_rng(0)
def orn(X, n=250_000): return X[rng.choice(len(X), min(n, len(X)), replace=False)] if len(X) else X  # noqa: E302
def yakin(X, P, r): return cKDTree(P[:, [0, 2]]).query(X[:, [0, 2]], workers=-1)[0] < r  # noqa: E302
X4k = xyz(v4k); o4k = opak(v4k) > .5
ref = X4k[o4k & yakin(X4k, Yk3, 3.0)]; src = Xk3[(opak(tk3) > .5) & yakin(Xk3, U4p, 3.0) & (Xk3[:, 1] > -0.3)]
if min(len(ref), len(src)) > 5000:
    ok_, Tc, OZ['icp_koridorlar'] = icp(orn(src), orn(ref))
    if ok_: M_k3, M_s3, T_3ku = Tc @ M_k3, Tc @ M_s3, Tc @ T_3ku; Xk3, Xs3, Yk3, Ys3 = uy(Tc, Xk3), uy(Tc, Xs3), uy(Tc, Yk3), uy(Tc, Ys3)
else: OZ['icp_koridorlar'] = {'atlandi': f'ortak bölgede az nokta ({len(ref)}, {len(src)})'}
say('ICP koridorlar (asansör önü): ' + json.dumps(OZ['icp_koridorlar']))
ref = Xk3[(opak(tk3) > .5) & yakin(Xk3, Ys3, 3.0)]; src = Xs3[(opak(ts3) > .5) & yakin(Xs3, Yk3, 2.0)]
if min(len(ref), len(src)) > 5000:
    ok_, Tc, OZ['icp_d3_kapi'] = icp(orn(src), orn(ref))
    if ok_: M_s3 = Tc @ M_s3; Xs3, Ys3 = uy(Tc, Xs3), uy(Tc, Ys3)
else: OZ['icp_d3_kapi'] = {'atlandi': f'ortak bölgede az nokta ({len(ref)}, {len(src)})'}
say('ICP D3 kapısı: ' + json.dumps(OZ['icp_d3_kapi']))


# ---------------------------------------------------------------- 5b. D3 tarafının zemin eğimi
# v3'te D3 sınıf zemini +0,41 m, D3 koridor zemini -0,05 m çıktı: köprü kısa olduğu için D3 tarafı hafif eğik.
# D3 koridoru + D3 sınıfının zemininden (1 m'lik hücrelerde alçak noktaların %10'luk değeri) tek düzlem uydurulur;
# D3 tarafı asansör önündeki köprü bölgesi çevresinde döndürülüp düzlem y = 0'a oturtulur (açı < 3°, kayma < 0,6 m).
def hucre_zemin(X, ust):
    X = X[(X[:, 1] > -0.6) & (X[:, 1] < ust)]
    if not len(X): return np.zeros((0, 3))
    k = np.floor(X[:, [0, 2]]).astype(np.int64); o = np.lexsort((k[:, 1], k[:, 0])); k, X = k[o], X[o]
    sinir = np.flatnonzero(np.any(np.diff(k, axis=0) != 0, axis=1)) + 1; out = []
    for P in np.split(X, sinir):
        if len(P) >= 50: out.append([P[:, 0].mean(), np.percentile(P[:, 1], 10), P[:, 2].mean()])
    return np.array(out).reshape(-1, 3)


sx0, sx1 = np.percentile(Ys3[:, 0], [2, 98]); sz0, sz1 = np.percentile(Ys3[:, 2], [2, 98])
Zs = hucre_zemin(Xs3[(opak(ts3) > .5) & (Xs3[:, 0] > sx0) & (Xs3[:, 0] < sx1) & (Xs3[:, 2] > sz0) & (Xs3[:, 2] < sz1)], 1.0)
Zk = hucre_zemin(Xk3[(opak(tk3) > .5) & yakin(Xk3, Yk3, 1.0)], 0.8)
Zh = np.r_[Zs, Zk]; en = None; rng_z = np.random.default_rng(1)
if len(Zh) >= 30:
    A_ = np.c_[Zh[:, 0], Zh[:, 2], np.ones(len(Zh))]
    for _ in range(500):
        i = rng_z.choice(len(Zh), 3, replace=False)
        try: c = np.linalg.solve(A_[i], Zh[i, 1])
        except np.linalg.LinAlgError: continue
        ic = np.abs(A_ @ c - Zh[:, 1]) < 0.05
        if en is None or ic.sum() > en.sum(): en = ic
    c = np.linalg.lstsq(A_[en], Zh[en, 1], rcond=None)[0]; art = Zh[en, 1] - A_[en] @ c
    n = np.array([-c[0], 1.0, -c[1]]); n /= np.linalg.norm(n); aci_z = float(np.degrees(np.arccos(n[1])))
    kop = Yk3[yakin(Yk3, U4p, 3.0)]; kop = kop if len(kop) else Yk3
    px, pz = np.median(kop[:, 0]), np.median(kop[:, 2]); p = np.array([px, c[0] * px + c[1] * pz + c[2], pz])
    R_z = Rotation.align_vectors([[0, 1, 0]], [n])[0].as_matrix(); T_z = af(R_z, p - R_z @ p - np.array([0, p[1], 0]))
    ok_z = aci_z < 3 and abs(p[1]) < 0.6
    OZ['zemin_duzeltme'] = {'hucre': [len(Zs), len(Zk)], 'ic': int(en.sum()), 'artik_cm': round(float(np.std(art)) * 100, 1),
                            'egim_der': round(aci_z, 2), 'kopru_zemin_m': round(float(p[1]), 3),
                            'sinif_merkezi_zemin_m': round(float(c[0] * Ys3[:, 0].mean() + c[1] * Ys3[:, 2].mean() + c[2]), 3), 'uygulandi': bool(ok_z)}
    if ok_z:
        M_k3, M_s3, T_3ku = T_z @ M_k3, T_z @ M_s3, T_z @ T_3ku
        Xk3, Xs3, Yk3, Ys3 = uy(T_z, Xk3), uy(T_z, Xs3), uy(T_z, Yk3), uy(T_z, Ys3)
        # %10'luk değer zemini ~10 cm alçak verir: köprü bölgesinde D3 koridor zeminini D4 koridor zeminine eşitle (histogram tepesi)
        def kip(y): h, e = np.histogram(y, bins=np.arange(-0.6, 0.6, 0.02)); h = np.convolve(h, np.ones(5) / 5, mode='same'); return float(e[np.argmax(h)] + .01)  # noqa: E306
        b4 = X4k[o4k & yakin(X4k, kop, 2.0) & (X4k[:, 1] < 0.5)][:, 1]; b3 = Xk3[(opak(tk3) > .5) & yakin(Xk3, kop, 2.0) & (Xk3[:, 1] < 0.5)][:, 1]
        if min(len(b4), len(b3)) > 500 and abs(kip(b4) - kip(b3)) < 0.3:
            dy = kip(b4) - kip(b3); T_y = af(np.eye(3), np.array([0, dy, 0])); OZ['zemin_duzeltme']['kopru_esitleme_m'] = round(dy, 3)
            M_k3, M_s3, T_3ku = T_y @ M_k3, T_y @ M_s3, T_y @ T_3ku
            Xk3, Xs3, Yk3, Ys3 = uy(T_y, Xk3), uy(T_y, Xs3), uy(T_y, Yk3), uy(T_y, Ys3)
else: OZ['zemin_duzeltme'] = {'atlandi': f'az zemin hücresi ({len(Zs)}, {len(Zk)})'}
say('D3 zemin düzeltmesi: ' + json.dumps(OZ['zemin_duzeltme']))

# ---------------------------------------------------------------- 6. D3 sınıf kutusu, kırpma, temizlik
os3 = opak(ts3) > .5; duv = Xs3[os3 & (Xs3[:, 1] > 0.2) & (Xs3[:, 1] < 2.5)]


def duvar(v, kenar, yon):
    """Kamera kenarından dışarı doğru 0-2,5 m içindeki en yoğun 2 cm'lik katman (duvar yüzü)."""
    a, b = (kenar, kenar + 2.5) if yon > 0 else (kenar - 2.5, kenar)
    h, e = np.histogram(v, bins=np.arange(a, b + 0.02, 0.02)); h = np.convolve(h, np.ones(3) / 3, mode='same'); return float(e[np.argmax(h)] + 0.01)


cx0, cx1 = np.percentile(Ys3[:, 0], [1, 99]); cz0, cz1 = np.percentile(Ys3[:, 2], [1, 99])
mz = (duv[:, 2] > cz0) & (duv[:, 2] < cz1); mx = (duv[:, 0] > cx0) & (duv[:, 0] < cx1)
x30, x31 = duvar(duv[mz, 0], cx0, -1), duvar(duv[mz, 0], cx1, +1); z30, z31 = duvar(duv[mx, 2], cz0, -1), duvar(duv[mx, 2], cz1, +1)
def d3te(X, p=PAY): return (X[:, 0] > x30 - p) & (X[:, 0] < x31 + p) & (X[:, 2] > z30 - p) & (X[:, 2] < z31 + p)  # noqa: E302
say(f'D3 sınıf kutusu (duvar yüzleri) x {x30:.2f}..{x31:.2f} ({x31 - x30:.2f} m), z {z30:.2f}..{z31:.2f} ({z31 - z30:.2f} m); '
    f'D4: {x41 - x40:.2f} x {Pl4 - z40:.2f} m')
if d4ta(np.array([[(x30 + x31) / 2, 0, (z30 + z31) / 2]]), -0.5)[0]: dur('D3 kutusu D4 kutusuyla çakışıyor')


def tepe(y):
    h, e = np.histogram(y, bins=np.arange(-0.6, 0.6, 0.02)); h = np.convolve(h, np.ones(5) / 5, mode='same'); return round(float(e[np.argmax(h)] + .01), 3)


OZ['zemin_kotu_m'] = {'d3_sinif': tepe(Xs3[os3 & d3te(Xs3, -0.5) & (Xs3[:, 1] < 0.5)][:, 1]),
                      'd3_sinif_alt25': tepe(Xs3[os3 & d3te(Xs3, -0.5) & (Xs3[:, 1] < 0.25)][:, 1]),   # sandalye oturağı katmanını dışarıda bırakır
                      'd3_sinif_p10': round(float(np.percentile(Xs3[os3 & d3te(Xs3, -0.5) & (Xs3[:, 1] > -0.6) & (Xs3[:, 1] < 1.0)][:, 1], 10)), 3),
                      'd4_sinif': tepe(xyz(v4s)[(opak(v4s) > .5) & (xyz(v4s)[:, 1] < 0.5)][:, 1]),
                      'd3_koridor': tepe(Xk3[(opak(tk3) > .5) & yakin(Xk3, Yk3, 1.0) & (Xk3[:, 1] < 0.5)][:, 1]),
                      'd4_koridor': tepe(X4k[o4k & (X4k[:, 1] < 0.5)][:, 1])}
say(f'denetim, zemin kotu: {OZ["zemin_kotu_m"]} (hepsi ~0 olmalı)')

# Koridor yolları: sınıf kutularının içindeki kameralar yol sayılmaz
Y3 = Yk3[~d3te(Yk3, 0.0) & ~d4ta(Yk3)]; Y4 = U4p[~d4ta(U4p) & ~d3te(U4p, 0.0)]
uz3k, uz4k = cKDTree(Y3[:, [0, 2]]).query(Xk3[:, [0, 2]], workers=-1)[0], cKDTree(Y4[:, [0, 2]]).query(Xk3[:, [0, 2]], workers=-1)[0]
tut_k3 = (uz3k <= R_KOR) & (uz3k < uz4k) & (Xk3[:, 1] > -0.3) & (Xk3[:, 1] < 4.0) & ~d3te(Xk3, 0.0) & ~d4ta(Xk3)
u3, u4 = cKDTree(Y3[:, [0, 2]]).query(X4k[:, [0, 2]], workers=-1)[0], cKDTree(Y4[:, [0, 2]]).query(X4k[:, [0, 2]], workers=-1)[0]
tut_4k = ~((u3 < u4) & ~d4ta(X4k, 1.5)) & ~d3te(X4k, 0.0)                     # D4 kapısı çevresi (1,5 m) hep D4'ten
tut_s3 = d3te(Xs3) & (Xs3[:, 1] > -0.3) & (Xs3[:, 1] < 4.0)
OZ['kirpma'] = {'d3_koridor': [len(tk3), int(tut_k3.sum())], 'd3_sinif': [len(ts3), int(tut_s3.sum())], 'd4_koridor_b3k': [len(v4k), int(tut_4k.sum())], 'd4_sinif_b3k': [len(v4s), len(v4s)]}
say('kırpma (giriş, kalan): ' + json.dumps(OZ['kirpma']))


def temizle(t, ad):
    X = xyz(t); sc = np.sort(np.exp(np.c_[t['scale_0'], t['scale_1'], t['scale_2']].astype(np.float64)), 1); op = opak(t)
    oran = sc[:, 2] / np.maximum(sc[:, 1], 1e-9); d8 = cKDTree(X).query(X, k=9, workers=-1)[0][:, 1:].mean(1)
    Mk_ = {'opaklik': op < .05, 'buyuk': sc[:, 2] > 1., 'igne': ((oran > 30) & (sc[:, 2] > .15)) | ((oran > 15) & (sc[:, 2] > .3)), 'yalniz': d8 > .8}
    at = np.logical_or.reduce(list(Mk_.values())); OZ[f'temizlik_{ad}'] = {'cikis': int((~at).sum()), **{k: int(v.sum()) for k, v in Mk_.items()}}
    say(f'{ad} temizlik: {OZ[f"temizlik_{ad}"]}'); return t[~at]


p_k3 = temizle(donustur(tk3[tut_k3], *gQd(M_k3)), 'd3_koridor')
p_s3 = temizle(donustur(ts3[tut_s3], *gQd(M_s3)), 'd3_sinif')
PAR = {'d4_sinif': v4s, 'd4_koridor': v4k[tut_4k], 'd3_koridor': p_k3, 'd3_sinif': p_s3}


def uyumla(par):
    """Alanları ortaklaştırır: f_rest sayısı farklıysa en küçüğüne kesilir."""
    nr = min(sum(a.startswith('f_rest_') for a in t.dtype.names) for t in par.values())
    ortak = set.intersection(*[set(t.dtype.names) for t in par.values()])
    ad_ = [a for a in next(iter(par.values())).dtype.names if a in ortak and (not a.startswith('f_rest_') or int(a[7:]) < nr)]
    for a in ('x', 'y', 'z', 'opacity', 'f_dc_0', 'rot_0', 'scale_0'):
        if a not in ad_: dur(f'ortak alan eksik: {a}')
    atilan = sorted(set().union(*[set(t.dtype.names) for t in par.values()]) - set(ad_))
    if atilan: say(f'parçalarda ortak olmayan alanlar atıldı: {atilan[:10]}')
    dt = np.dtype([(a, '<f4') for a in ad_]); out = {}
    for k, t in par.items():
        y = np.empty(len(t), dt)
        for a in ad_: y[a] = t[a]
        out[k] = y
    return out, nr // 3


PAR, nsh = uyumla(PAR)


def yaz(t, ad):
    p = O / ad; PlyData([PlyElement.describe(t, 'vertex')], byte_order='<').write(str(p)); return round(p.stat().st_size / 1e6, 1)


OZ['mb'] = {k: yaz(v, f'{k}_unity.ply') for k, v in PAR.items()}
tum_ = np.concatenate(list(PAR.values())); OZ['mb']['birlesik'] = yaz(tum_, 'birlesik_d3d4_unity.ply')
OZ['gaussian'] = {**{k: len(v) for k, v in PAR.items()}, 'toplam': len(tum_)}; OZ['sh_katsayi_kanal_basi'] = nsh
say(f'yazıldı: {OZ["gaussian"]}, MB {OZ["mb"]}')

# ---------------------------------------------------------------- 7. Kontrol görseli (üstten) ve özet
import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
f, a = plt.subplots(1, 2, figsize=(24, 11)); renk = {'d4_sinif': 'tab:blue', 'd4_koridor': 'tab:cyan', 'd3_sinif': 'tab:red', 'd3_koridor': 'tab:orange'}
for k, t in PAR.items():
    X = xyz(t); m = (opak(t) > .5) & (X[:, 1] > 0.1) & (X[:, 1] < 2.4); X = orn(X[m], 120_000)
    a[0].scatter(X[:, 0], X[:, 2], s=.15, c=renk[k], label=k)
    C = np.clip(np.c_[t['f_dc_0'], t['f_dc_1'], t['f_dc_2']][m].astype(np.float64) * 0.28209479 + 0.5, 0, 1)
    Xc = xyz(t)[m]; i = rng.choice(len(Xc), min(150_000, len(Xc)), replace=False); a[1].scatter(Xc[i, 0], Xc[i, 2], s=.15, c=C[i])
for g_ in a:
    g_.plot(Y3[:, 0], Y3[:, 2], 'k.', ms=1); g_.plot(Y4[:, 0], Y4[:, 2], '.', c='gray', ms=1)
    g_.plot([x30, x31, x31, x30, x30], [z30, z30, z31, z31, z30], 'r--', lw=.8); g_.plot([x40, x41, x41, x40, x40], [z40, z40, Pl4, Pl4, z40], 'b--', lw=.8)
    g_.set_aspect('equal'); g_.grid(alpha=.3); g_.set_xlabel('x (m)'); g_.set_ylabel('z (m)')
a[0].legend(markerscale=40, loc='upper right'); a[0].set_title('Parçalar, üstten (duvar yüksekliği 0,1-2,4 m)'); a[1].set_title('Renkli, üstten')
a[1].set_facecolor('k'); f.tight_layout(); f.savefig(O / 'kontrol_d3d4.png', dpi=90)
(O / 'birlestir_d3d4.json').write_text(json.dumps({
    'donusum_train_unity': {'d3_koridor': dict(zip('gQd', [x if isinstance(x, float) else x.tolist() for x in gQd(M_k3)])),
                            'd3_sinif': dict(zip('gQd', [x if isinstance(x, float) else x.tolist() for x in gQd(M_s3)]))},
    'd3_sinif_kutusu': [x30, x31, z30, z31], 'd4_sinif_kutusu': [x40, x41, z40, Pl4], 'girdiler': {'koridor_b3': str(RK3), 'sinif_b3': str(RS3)},
    'ozet': OZ}, indent=1, default=float))
say('BİRLEŞTİRME BİTTİ')
