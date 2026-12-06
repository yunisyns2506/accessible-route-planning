"""Drive'daki bütün 3DGS modellerinin ve kamera/dönüşüm dosyalarının dökümü (model karşılaştırma raporu için).

Aranır: splat.ply, *_unity.ply, dataparser_transforms.json, transforms.json, scene_transform.json, birlestir*.json,
hizalama*.json, metrics.json, COLMAP sparse klasörleri (images.bin), kare klasörleri (frames_*).
Çıktı: Hafta 8 Çalışmaları/model_karsilastirma/envanter.txt (ve ekrana)
"""
import os
import re
from pathlib import Path

MD = Path('/content/drive/MyDrive')
KOK = [p for p in MD.iterdir() if p.is_dir() and re.match(r'(?i)(hafta|3dgs)', p.name)]
OUT = MD / 'Hafta 8 Çalışmaları' / 'model_karsilastirma'; OUT.mkdir(parents=True, exist_ok=True)
DESEN = re.compile(r'(splat\.ply|_unity\.ply|dataparser_transforms\.json|^transforms\.json|scene_transform\.json|'
                   r'^birlestir.*\.json|^hizalama.*\.json|^metrics\.json|^config\.yml|^images\.bin|\.ckpt)$')
ATLA = re.compile(r'(stereo|depth_maps|normal_maps|eval_images|renders?|__pycache__|\.git)$')
sat = []
for k in KOK:
    for kok, dirs, files in os.walk(k):
        dirs[:] = [d for d in dirs if not ATLA.search(d)]
        r = Path(kok)
        kare = [d for d in dirs if d.startswith(('frames', 'images'))]
        for d in kare:
            try: n = sum(1 for _ in os.scandir(r / d))
            except OSError: n = -1
            sat.append(f'{"KARE":6s} {n:>8d}      {(r / d).relative_to(MD)}')
        dirs[:] = [d for d in dirs if not d.startswith(('frames', 'images'))]
        for f in files:
            if DESEN.search(f):
                p = r / f
                try: mb = p.stat().st_size / 1e6
                except OSError: mb = -1
                if f.endswith('.ckpt') and 'step-' in f and not f.endswith(('step-000029999.ckpt',)):
                    continue  # ara kontrol noktalarını listeleme
                sat.append(f'{"DOSYA":6s} {mb:>10.1f} MB {p.relative_to(MD)}')
metin = '\n'.join(sorted(sat, key=lambda s: s[20:]))
(OUT / 'envanter.txt').write_text(metin)
print(metin)
print('\nSATIR', len(sat), '->', OUT / 'envanter.txt')
