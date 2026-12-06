"""Render çıktılarından rapor şekilleri: satır = model (zaman sırası), sütun = kare; ilk satır gerçek fotoğraf.

Kullanım: python montaj.py <render_klasoru> <grup> <cikti.jpg> [--modeller E0,E0H2,...] [--genislik 480] [--kirp x0,y0,x1,y1]
Her karonun köşesinde model kodu ve o karedeki PSNR (dB) yazar. --kirp oranlarla (0-1) her kareden aynı bölgeyi alır (yakın görünüm).
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

ap = argparse.ArgumentParser(); ap.add_argument('kok'); ap.add_argument('grup'); ap.add_argument('cikti')
ap.add_argument('--modeller'); ap.add_argument('--kareler'); ap.add_argument('--genislik', type=int, default=480); ap.add_argument('--kirp')
ap.add_argument('--etiket', default='kod'); ap.add_argument('--transpoz', action='store_true')
a = ap.parse_args()
D = Path(a.kok) / a.grup; M = json.loads((D / 'olcutler.json').read_text())
kareler = a.kareler.split(',') if a.kareler else sorted(p.name for p in D.iterdir() if p.is_dir())
modeller = a.modeller.split(',') if a.modeller else list(M)
gt_var = (D / kareler[0] / 'gt.jpg').exists()


def oku(p):
    im = cv2.imread(str(p))
    if im is None: return None
    if a.kirp:
        x0, y0, x1, y1 = map(float, a.kirp.split(',')); h, w = im.shape[:2]; im = im[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
    return im


def karo(im, metin, alt=''):
    h = round(im.shape[0] * a.genislik / im.shape[1]); im = cv2.resize(im, (a.genislik, h), interpolation=cv2.INTER_AREA)
    for t, y in ((metin, 26), (alt, h - 10)):
        if t:
            cv2.putText(im, t, (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 5, cv2.LINE_AA)
            cv2.putText(im, t, (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
    return im


satirlar = []
if gt_var: satirlar.append([karo(oku(D / k / 'gt.jpg'), f'Gercek {k[-4:]}') for k in kareler])
for m in modeller:
    if m not in M: continue
    kar = []
    for k in kareler:
        im = oku(D / k / f'{m}.jpg')
        if im is None: im = np.zeros_like(oku(D / kareler[0] / f'{modeller[0]}.jpg'))
        ps = M[m]['kareler'].get(k, {}).get('psnr_rd')
        kar.append(karo(im, m if a.etiket == 'kod' else M[m]['ad'], f'{ps:.1f} dB' if ps else ''))
    satirlar.append(kar)
if a.transpoz: satirlar = [list(r) for r in zip(*satirlar)]
cv2.imwrite(a.cikti, np.vstack([np.hstack(r) for r in satirlar]), [cv2.IMWRITE_JPEG_QUALITY, 88]); print('yazıldı', a.cikti, len(satirlar), 'satır')
