"""E0 ile yeni bir koşunun netlik karşılaştırması (aynı SfM, aynı 150 test karesi), gsplat ile doğrudan render.

Her test karesi için: görüntü başına afin renk eşlemeden sonra PSNR ve keskinlik oranı
(render'ın Sobel kenar enerjisi / gerçek karenin; 1'e yakın = gerçek kadar net, düşük = bulanık).
Gerçek kare nerfstudio gibi bozulmadan arındırılır. Pano: seçili karelerde gerçek | E0 | yeni, ayrıca gerçek
karenin en çok ayrıntı içeren bölgesinin yakın planı.

Kullanım: /content/ns/bin/python e4_karsilastir.py <e0_kosu> <yeni_kosu> <transforms.json> <kareler> <cikti> [etiket]
Çıktı: <cikti>/e0_<etiket>.json, <cikti>/e0_<etiket>_pano.jpg
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
from gsplat import rasterization
from plyfile import PlyData

E0D, YD, TF, KR, OUT = (Path(a) for a in sys.argv[1:6]); ET = sys.argv[6] if len(sys.argv) > 6 else 'e4'
OUT.mkdir(parents=True, exist_ok=True)
T = json.load(open(TF))
AP = np.vstack([np.array(T['applied_transform']), [0, 0, 0, 1]])
K = np.array([[T['fl_x'], 0, T['cx']], [0, T['fl_y'], T['cy']], [0, 0, 1]]); DIST = np.array([T['k1'], T['k2'], T['p1'], T['p2']])
POZ = {Path(f['file_path']).name: np.array(f['transform_matrix']) for f in T['frames']}
TEST = sorted(Path(f).name for f in T['test_filenames'])


def yukle(run, mod):
    v = PlyData.read(run / 'export/splat.ply')['vertex']; g = lambda n: np.asarray(v[n], np.float32)  # noqa: E731
    rest = sorted((p.name for p in v.properties if p.name.startswith('f_rest_')), key=lambda s: int(s[7:]))
    dc = np.stack([g(f'f_dc_{i}') for i in range(3)], 1); fr = np.stack([g(n) for n in rest], 1).reshape(len(dc), 3, -1).transpose(0, 2, 1)
    cu = lambda a: torch.tensor(a, device='cuda')  # noqa: E731
    P = json.load(open(next(run.rglob('dataparser_transforms.json'))))
    return dict(means=cu(np.stack([g('x'), g('y'), g('z')], 1)), quats=cu(np.stack([g(f'rot_{i}') for i in range(4)], 1)),
                scales=torch.exp(cu(np.stack([g(f'scale_{i}') for i in range(3)], 1))), opac=torch.sigmoid(cu(g('opacity'))),
                sh=cu(np.concatenate([dc[:, None], fr], 1)), A=np.vstack([np.array(P['transform']), [0, 0, 0, 1]]) @ np.linalg.inv(AP),
                s=P['scale'], mod=mod, n=len(dc))


def ciz(m, ad):
    c = m['A'] @ POZ[ad]; c[:3, 3] *= m['s']; c[:3, 1:3] *= -1
    vm = torch.tensor(np.linalg.inv(c), dtype=torch.float32, device='cuda')[None]
    k = torch.tensor(K, dtype=torch.float32, device='cuda')[None]
    im, _, _ = rasterization(m['means'], m['quats'], m['scales'], m['opac'], m['sh'], vm, k, int(T['w']), int(T['h']),
                             sh_degree=3, rasterize_mode=m['mod'])
    return im[0].clamp(0, 1).cpu().numpy()


def gercek(ad):
    im = cv2.cvtColor(cv2.imread(str(KR / ad)), cv2.COLOR_BGR2RGB)
    return cv2.undistort(im, K, DIST, None, K).astype(np.float32) / 255


def renk(r, gt):
    X = np.c_[r.reshape(-1, 3), np.ones(r.size // 3)]
    Wm = np.linalg.lstsq(X[::7], gt.reshape(-1, 3)[::7], rcond=None)[0]
    return np.clip(X @ Wm, 0, 1).reshape(r.shape)


def kenar(a):
    g = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)[20:-20, 20:-20]
    return float(np.sqrt(cv2.Sobel(g, cv2.CV_32F, 1, 0) ** 2 + cv2.Sobel(g, cv2.CV_32F, 0, 1) ** 2).mean())


def etiket(im, t):
    im = im.copy(); cv2.rectangle(im, (0, 0), (14 + 13 * len(t), 34), (20, 33, 61), -1)
    cv2.putText(im, t, (7, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2, cv2.LINE_AA); return im


M = {'E0': yukle(E0D, 'classic'), ET.upper(): yukle(YD, 'antialiased')}
SECIM = ['0150.jpg', '0420.jpg', '0560.jpg', '0710.jpg', '1260.jpg', '1470.jpg']
satir, sat = [], []
for ad in TEST:
    gt = gercek(ad); kg = kenar(gt); r = {}
    for k, m in M.items():
        x = renk(ciz(m, ad), gt); r[k] = x
        sat.append(dict(kare=ad, model=k, psnr=float(-10 * np.log10(((x - gt) ** 2).mean())), keskinlik=kenar(x) / kg))
    if ad in SECIM:
        d = cv2.blur(cv2.Laplacian(cv2.cvtColor(gt, cv2.COLOR_RGB2GRAY), cv2.CV_32F) ** 2, (301, 301))
        d[:150] = d[-150:] = 0; d[:, :150] = d[:, -150:] = 0
        y, x0 = np.unravel_index(d.argmax(), d.shape); y0, x0 = y - 150, x0 - 150
        tam, kir = [], []
        for k, a in (('Gercek', gt), *r.items()):
            ps = [s for s in sat if s['kare'] == ad and s['model'] == k]
            t = k if not ps else f"{k}  {ps[0]['psnr']:.1f} dB  net {ps[0]['keskinlik']:.2f}"
            b = (a * 255).astype(np.uint8)
            kir.append(etiket(cv2.resize(b[y0:y0 + 300, x0:x0 + 300], (330, 330), interpolation=cv2.INTER_CUBIC), k + ' (yakin)'))
            b = b.copy(); cv2.rectangle(b, (x0, y0), (x0 + 300, y0 + 300), (255, 200, 0), 5)
            tam.append(etiket(cv2.resize(b, (587, 330), interpolation=cv2.INTER_AREA), t))
        sp = np.full((330, 8, 3), 255, np.uint8)
        satir.append(np.hstack(sum([[p, sp] for p in tam + kir], [])[:-1]))
ozet = {k: {'psnr_db': round(float(np.mean([s['psnr'] for s in sat if s['model'] == k])), 2),
            'keskinlik_orani': round(float(np.mean([s['keskinlik'] for s in sat if s['model'] == k])), 3),
            'gaussian': M[k]['n']} for k in M}
y = ET.upper(); p0 = {s['kare']: s for s in sat if s['model'] == 'E0'}
ozet[f'{y}_daha_net_kare'] = sum(s['keskinlik'] > p0[s['kare']]['keskinlik'] for s in sat if s['model'] == y)
ozet[f'{y}_psnr_daha_iyi_kare'] = sum(s['psnr'] > p0[s['kare']]['psnr'] for s in sat if s['model'] == y)
json.dump({'ozet': ozet, 'kareler': sat}, open(OUT / f'e0_{ET}.json', 'w'), indent=1, ensure_ascii=False)
bos = np.full((14, satir[0].shape[1], 3), 255, np.uint8)
pano = np.vstack(sum([[s, bos] for s in satir], [])[:-1])
cv2.imwrite(str(OUT / f'e0_{ET}_pano.jpg'), cv2.cvtColor(pano, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])
print(json.dumps(ozet, ensure_ascii=False))
