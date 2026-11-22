"""E1 ve E0 sınıf modellerini aynı kuralla Unity'ye hazırlar (karşılaştırma için).

E1'in SfM'i kendi çerçevesinde ve kendi ölçeğinde çıkar. Ölçek, iki çekimde ortak olan karelerin
(aynı video karesi) kamera merkezlerinden Umeyama ile bulunur: cm/birim(E1) = 212,51 × s(E1→E0).
İki model de unity_ply.py ile (zemin y = 0, duvarlara hizalı, metre) dışa aktarılır.

Kullanım: python3 e1_unity.py   (Colab, /content/work; E1 eğitimi bitmiş olmalı)
Çıktı: derslik4_e1/runs/unity/{e1,e0}_sinif_unity.ply, derslik4_e1/logs/e1_olcek.json
"""
import csv
import json
import subprocess
from pathlib import Path

import numpy as np
import pycolmap

H6 = Path('/content/drive/MyDrive/Hafta 6 Çalışmaları'); H7 = Path('/content/drive/MyDrive/Hafta 7 Çalışmaları'); C2 = H6 / 'derslik4_cekim2'; D = H7 / 'derslik4_e1'
W = Path('/content/work'); SP = 'sfm/loma/sequential_loop/incremental'; RUN = 'loma_sequential_loop_incremental_H2'
OLCEK_E0 = 212.51


def model(kok):
    return kok / SP / 'sparse' / json.loads((kok / SP / 'map.json').read_text())['models'][0]['model']


def merkezler(rec, ad2v):
    return {ad2v[i.name]: i.projection_center() for i in rec.images.values() if i.has_pose and i.name in ad2v}


def umeyama(A, B):
    """B ≈ s R A + t"""
    ma, mb = A.mean(0), B.mean(0); a, b = A - ma, B - mb
    U, S, Vt = np.linalg.svd(b.T @ a / len(A)); d = np.sign(np.linalg.det(U @ Vt))
    Dm = np.diag([1, 1, d]); R = U @ Dm @ Vt; s = (S * np.diag(Dm)).sum() / a.var(0).sum()
    return s, R, mb - s * R @ ma


e0 = {f'{int(r["sira"]) + 1:04d}.jpg': int(r['frame']) for r in csv.DictReader(open(C2 / 'logs/video_analiz/secilen_kareler_1500.csv'))}
sec = json.loads((D / 'logs/e1_secim.json').read_text())
e1 = {k['ad']: k['video_kare'] for k in sec['egitim'] + sec['test']}
M0, M1 = model(C2), model(W)
c0, c1 = merkezler(pycolmap.Reconstruction(str(M0)), e0), merkezler(pycolmap.Reconstruction(str(M1)), e1)
ort = sorted(set(c0) & set(c1)); A = np.array([c1[v] for v in ort]); B = np.array([c0[v] for v in ort])
s, R, t = umeyama(A, B)
for _ in range(3):  # kaba aykırıları at
    e = np.linalg.norm((s * A @ R.T + t) - B, axis=1); k = e < 3 * np.median(e)
    s, R, t = umeyama(A[k], B[k])
e = np.linalg.norm((s * A @ R.T + t) - B, axis=1)
oz = {'ortak_kare': len(ort), 'kullanilan': int(k.sum()), 's_e1_e0': float(s), 'olcek_cm_birim_e1': float(OLCEK_E0 * s),
      'artik_medyan_cm': float(np.median(e) * OLCEK_E0), 'artik_p90_cm': float(np.percentile(e, 90) * OLCEK_E0)}
(D / 'logs/e1_olcek.json').write_text(json.dumps(oz, indent=1)); print(oz, flush=True)
(D / 'runs/unity').mkdir(parents=True, exist_ok=True)
for ad, run_dir, mdl, olc in (('e1', W / 'runs' / RUN, M1, OLCEK_E0 * s), ('e0', C2 / 'runs' / RUN, M0, OLCEK_E0)):
    dj = next(run_dir.rglob('dataparser_transforms.json'))
    subprocess.check_call(['python3', 'unity_ply.py', str(run_dir / 'export/splat.ply'), str(dj), str(mdl), str(olc),
                           str(D / f'runs/unity/{ad}_sinif_unity.ply')], cwd=W)
print('UNITY HAZIR', flush=True)
