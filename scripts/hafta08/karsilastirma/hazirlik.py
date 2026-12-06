"""Kare seçimi için hazırlık: her grubun test karelerinden küçük resim sayfası; hafta 5 test karelerini videodan çıkarır.

Çıktı: Hafta 8 Çalışmaları/model_karsilastirma/hazirlik/{sayfa_c2.jpg, sayfa_koridor.jpg, sayfa_h5.jpg}, kareler_h5/NNNN.jpg
"""
import csv
import json
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np

MD = Path('/content/drive/MyDrive'); H6 = MD / 'Hafta 6 Çalışmaları'; H5 = MD / 'hafta5_derslik4'
O = MD / 'Hafta 8 Çalışmaları/model_karsilastirma'; HZ = O / 'hazirlik'; HZ.mkdir(parents=True, exist_ok=True)


def sayfa(adlar, klasor, cikti, sut=10, w=240):
    h = w * 9 // 16; satirlar = []
    for i in range(0, len(adlar), sut):
        sat = []
        for a in adlar[i:i + sut]:
            im = cv2.imread(str(Path(klasor) / f'{a}.jpg'))
            im = np.zeros((h, w, 3), np.uint8) if im is None else cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
            cv2.putText(im, a, (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4); cv2.putText(im, a, (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            sat.append(im)
        sat += [np.zeros((h, w, 3), np.uint8)] * (sut - len(sat)); satirlar.append(np.hstack(sat))
    cv2.imwrite(str(cikti), np.vstack(satirlar), [cv2.IMWRITE_JPEG_QUALITY, 80]); print('yazıldı', cikti, len(adlar))


def testler(tf):
    return [Path(p).stem for p in json.load(open(tf))['test_filenames']]


# derslik 4 çekim 2 (E0 test kareleri; B3/c3m/c6m ve E1 ile aynı)
c2 = testler(H6 / 'derslik4_cekim2/ns/loma_sequential_loop_incremental/transforms.json')
sayfa(c2, H6 / 'derslik4_cekim2/frames_1080', HZ / 'sayfa_c2.jpg')
kor = testler(H6 / 'derslik4_koridor/ns/loma_sequential_loop_incremental_1440_big/transforms.json')
sayfa(kor, H6 / 'derslik4_koridor/frames_1080', HZ / 'sayfa_koridor.jpg')

# hafta 5: test kareleri (her 10.) videodan, 1920x1080
h5t = testler(H5 / 'ns/loma_sequential_loop_incremental/transforms.json')
K5 = O / 'kareler_h5'; K5.mkdir(exist_ok=True)
rows = list(csv.DictReader(open(O / 'betikler/secilen_kareler_1000.csv')))
ad2fr = {f'{int(r["sira"]) + 1:04d}': int(r['frame']) for r in rows}
eksik = [a for a in h5t if not (K5 / f'{a}.jpg').exists()]
if eksik:
    video = next((MD / '3dgs videoları').rglob('IMG_0299.MOV'))
    secim = '+'.join(f'eq(n\\,{ad2fr[a]})' for a in eksik)  # csv kare numarası 0 tabanlı (video_analiz.py)
    tmp = Path('/content/h5tmp'); tmp.mkdir(exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vf', f"select='{secim}',scale=1920:1080:flags=area",
                    '-vsync', '0', '-q:v', '2', str(tmp / '%04d.jpg')], check=True)
    cik = sorted(tmp.glob('*.jpg')); print('çıkarılan', len(cik), 'beklenen', len(eksik))
    for p, a in zip(cik, sorted(eksik, key=lambda x: ad2fr[x])): shutil.move(str(p), str(K5 / f'{a}.jpg'))  # Drive ayrı dosya sistemi
sayfa(h5t, K5, HZ / 'sayfa_h5.jpg')
json.dump({'c2': c2, 'koridor': kor, 'h5': h5t, 'h5_video_kare': {a: ad2fr[a] for a in h5t}}, open(HZ / 'test_kareleri.json', 'w'), indent=1)
print('HAZIRLIK BİTTİ')
