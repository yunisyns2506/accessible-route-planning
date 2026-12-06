"""Derslik 4 gelişim sayfaları: her sahne (kürsü, tahta, salon, kapı) için büyük karolu sayfalar.

Her karo bir modelin KENDİ test karesindeki görüntüsü: nerfstudio modelleri ve hafta 5 / 05.11 modelleri …0 karesinde (c2),
eski SfM ile eğitilen Spirula modelleri (SPB3, T3, T6, U8) 0,8 sn sonraki …1 karesinde (c2b). Her iki gerçek kare de sayfada.
Çıktı: ../render/sekiller/gelisim_<sahne>.jpg (kilometre taşları) ve tum_<sahne>_{h5,c2}.jpg (bütün modeller).
"""
import json
from pathlib import Path

import cv2
import numpy as np

R = Path('../render'); S = R / 'sekiller'; S.mkdir(exist_ok=True)
# Her sahne için her çekimin kendi test karesi (aynı nesne): hafta 5 (h5), 05.11 (k1), 2. çekim …0 (c2) ve …1 (c2b)
SAHNE = [('kursu', 'Kürsü', {'h5': '0250', 'k1': '0850', 'c2': '1150', 'c2b': '1151'}),
         ('tahta', 'Tahta ve beyaz duvar', {'h5': '0370', 'k1': '0310', 'c2': '0300', 'c2b': '0301'}),
         ('salon', 'Salon', {'h5': '0610', 'k1': '1440', 'c2': '0610', 'c2b': '0611'}),
         ('kapi', 'Kapı', {'h5': '0500', 'k1': '1480', 'c2': '0550', 'c2b': '0551'})]
M = {g: json.loads((R / g / 'olcutler.json').read_text()) for g in ('c2', 'c2b', 'h5', 'k1')}
W = 640; H = 360
GT = {'h5': 'Gercek kare, hafta 5 cekimi', 'k1': 'Gercek kare, 05.11 cekimi', 'c2': 'Gercek kare, 2. cekim', 'c2b': 'Gercek kare, 2. cekim'}
TAS = [('h5', 'GT', None), ('h5', 'D1', 'Hafta 5 - ilk Derslik 4 modeli'), ('h5', 'D4', 'Hafta 5 - 1440p big'), ('h5', 'D7', 'Hafta 5 - pozlama duzeltmesi (H2)'),
       ('k1', 'GT', None), ('k1', 'K1', 'Hafta 6 - 1x lens (05.11)'), ('c2', 'GT', None),
       ('c2', 'E0', 'Hafta 6 - 0,5x yeniden cekim'), ('c2', 'E0B', 'Hafta 6 - 1440p big + H2'), ('c2', 'SP0', 'Hafta 7 - Spirula 3 M'),
       ('c2b', 'GT', None), ('c2b', 'SPB3', 'Hafta 7 - eski kareler + eski SfM'), ('c2b', 'T3', 'Hafta 8 - 3 M Gaussian'), ('c2b', 'T6', 'Hafta 8 - 6 M Gaussian'),
       ('c2b', 'U8', 'Unity son model (B3K)')]
TUM_H5 = [('h5', 'GT', None)] + [('h5', f'D{i}', None) for i in range(1, 10)] + [('k1', 'GT', None), ('k1', 'K1', None)]
TUM_C2 = [('c2', 'GT', None)] + [('c2', k, None) for k in ('E0', 'E0H2', 'E0B', 'E1', 'SP0', 'SPY1', 'SPB1', 'SPB2', 'U1', 'U2')] +          [('c2b', 'GT', None)] + [('c2b', k, None) for k in ('SPB3', 'T3', 'T6', 'U8')]


def yazi(im, t, y, olcek=0.8):
    for c, k in (((0, 0, 0), 5), ((255, 255, 255), 2)):
        cv2.putText(im, t, (10, y), cv2.FONT_HERSHEY_DUPLEX, olcek, c, k, cv2.LINE_AA)


def asci(t):
    return t.translate(str.maketrans('çğıöşüÇĞİÖŞÜ·×', 'cgiosuCGIOSU-x'))


def karo(g, kod, ad, kareler):
    k = kareler[g]
    if kod == 'GT':
        im = cv2.resize(cv2.imread(str(R / g / k / 'gt.jpg')), (W, H), interpolation=cv2.INTER_AREA)
        yazi(im, f'{GT[g]} {k}', 30, 0.7); return im
    p = R / g / k / f'{kod}.jpg'
    if not p.exists(): return np.full((H, W, 3), 40, np.uint8)
    im = cv2.resize(cv2.imread(str(p)), (W, H), interpolation=cv2.INTER_AREA)
    m = M[g].get(kod, {}); yazi(im, asci(f"{ad or m.get('ad', kod)} ({kod})"), 30, 0.7)
    ps = m.get('kareler', {}).get(k, {}).get('psnr_rd')
    if ps: yazi(im, f'{ps:.1f} dB - test karesi {k}', H - 14, 0.75)
    return im


def sayfa(liste, kareler, cikti, sut=3):
    kar = [karo(g, kod, ad, kareler) for g, kod, ad in liste]
    kar += [np.full((H, W, 3), 255, np.uint8)] * (-len(kar) % sut)
    bos = np.full((H, 6, 3), 255, np.uint8)
    satir = [np.hstack(sum([[x, bos] for x in kar[i:i + sut]], [])[:-1]) for i in range(0, len(kar), sut)]
    ara = np.full((6, satir[0].shape[1], 3), 255, np.uint8)
    cv2.imwrite(str(cikti), np.vstack(sum([[r, ara] for r in satir], [])[:-1]), [cv2.IMWRITE_JPEG_QUALITY, 88]); print('yazıldı', cikti)


for ad, _, kareler in SAHNE:
    sayfa(TAS, kareler, S / f'gelisim_{ad}.jpg')
    sayfa(TUM_H5, kareler, S / f'tum_{ad}_h5.jpg')
    sayfa(TUM_C2, kareler, S / f'tum_{ad}_c2.jpg')

# Unity'ye giden birleşik modeller, Unity FPS ölçüm pozlarından (gerçek kare yok): satır = poz, sütun = model
UNI = [('U2', 'Hafta 6 - 1440 + koridor, 1,39 M'), ('U3', 'Hafta 7 - Spirula TAM, 4,46 M'), ('U8', 'Hafta 7 - B3K (son), 0,91 M')]
POZ = [('kursu_karsi', 'kursuye karsidan'), ('poz1', 'salondan tahtaya'), ('poz3', 'kursu onunden salona')]
kar = []
for pz, pad in POZ:
    for kod, ad in UNI:
        p = R / 'birlesik' / pz / f'{kod}.jpg'
        im = cv2.resize(cv2.imread(str(p)), (W, H), interpolation=cv2.INTER_AREA) if p.exists() else np.full((H, W, 3), 40, np.uint8)
        yazi(im, asci(ad), 30, 0.7); yazi(im, pad, H - 14, 0.75); kar.append(im)
bos = np.full((H, 6, 3), 255, np.uint8)
sat = [np.hstack([kar[i], bos, kar[i + 1], bos, kar[i + 2]]) for i in range(0, len(kar), 3)]
ara = np.full((6, sat[0].shape[1], 3), 255, np.uint8)
cv2.imwrite(str(S / 'gelisim_unity.jpg'), np.vstack([sat[0], ara, sat[1], ara, sat[2]]), [cv2.IMWRITE_JPEG_QUALITY, 88]); print('yazıldı gelisim_unity')
