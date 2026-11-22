"""E4 hattı: E0'ın birebir aynı kareleri ve SfM'i (derslik4_cekim2), 1080p splatfacto + H2 (bilateral grid), 30k adım;
farklar: MCMC yoğunlaştırma (Gaussian sayısı üst sınırlı) + kenar yumuşatmalı (antialiased) rasterleştirme.
Amaç netlik ve VR'da titremenin azalması. Çıktılar Drive 'Hafta 7 Çalışmaları/derslik4_e4/'.

Sürdürme: hat yeniden başlatılınca biten aşamalar atlanır, eğitim egit_surdur.py ile son kontrol noktasından sürer.
İlerleme: derslik4_e4/logs/hat.log      Kullanım: python3 hat_e4.py   (betikler /content/work'te)
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

H6 = Path('/content/drive/MyDrive/Hafta 6 Çalışmaları'); H7 = Path('/content/drive/MyDrive/Hafta 7 Çalışmaları'); C2 = H6 / 'derslik4_cekim2'; D = H7 / 'derslik4_e4'
W = Path('/content/work'); L = D / 'logs'
SP = 'sfm/loma/sequential_loop/incremental'; RUN = 'loma_sequential_loop_incremental_E4'
MAKS_GS = 800_000
PY = '/content/ns/bin/python'; CUDA = '/usr/local/cuda-12.8'
E = {**os.environ, 'CUDA_HOME': CUDA, 'PATH': f'/content/ns/bin:{CUDA}/bin:' + os.environ['PATH'],
     'TORCH_CUDA_ARCH_LIST': '8.9', 'MALLOC_ARENA_MAX': '2', 'PYTORCH_CUDA_ALLOC_CONF': 'expandable_segments:True'}
for k in ('runs/unity', 'ns', 'ckpt', 'logs', 'karsilastirma'):
    (D / k).mkdir(parents=True, exist_ok=True)


def say(m):
    s = time.strftime('%F %T') + ' ' + m; print(s, flush=True)
    with open(L / 'hat.log', 'a') as f: f.write(s + chr(10))


def kos(cmd, log, env=None, kritik=True):
    t = time.time()
    with open(log, 'a') as f:
        rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=W, env=env)
    if rc and kritik:
        say(f'HATA rc={rc}: {log}'); sys.exit(1)
    return (time.time() - t) / 60, rc


say('E4 hattı başladı')
for b in ('colab_sfm.py', 'colab_gs.py', 'kurulum.sh'):
    s = (W / b).read_text(); (W / b).write_text(s.replace('/meetingroom', '/derslik4_e4'))
if not (Path('/content/colmap/bin/colmap').exists() and Path(PY).exists()):
    dk, _ = kos(['bash', 'kurulum.sh'], L / 'kurulum_cikti.log')
    if 'KURULUM BİTTİ' not in (L / 'kurulum.log').read_text().splitlines()[-1]:
        say('HATA kurulum (kurulum_colmap.log / kurulum_ns.log)'); sys.exit(1)
    say(f'kurulum tamam {dk:.1f} dk')
subprocess.call('pip install -q psutil opencv-python-headless plyfile scipy', shell=True)
subprocess.call([PY, '-m', 'pip', 'install', '-q', 'opencv-python-headless'], env=E)
# nerfstudio 1.1.5'te MCMC yok; güncel ana dal aynı gsplat 1.4.0 ile MCMC'yi içerir (torch 2.4.1 korunur)
SFP = Path('/content/ns/lib/python3.11/site-packages/nerfstudio/models/splatfacto.py')
if not re.search(r'^\s*strategy\s*:', SFP.read_text(), re.M):
    say('nerfstudio ana dala yükseltiliyor (MCMC için)')
    dk, _ = kos(['bash', '-c', 'uv pip install -q --python /content/ns/bin/python "nerfstudio @ git+https://github.com/nerfstudio-project/nerfstudio.git" '
                 'gsplat==1.4.0 torch==2.4.1 torchvision==0.19.1 --extra-index-url https://download.pytorch.org/whl/cu124'], L / 'ns_yukselt.log', E)
    r = subprocess.run([PY, '-c', 'import nerfstudio.models.splatfacto as s, gsplat, torch; print(gsplat.__version__, torch.__version__)'],
                       capture_output=True, text=True, env=E)
    say(f'yükseltme {dk:.1f} dk: {r.stdout.strip()} {r.stderr.strip()[-300:]}')
# ana dal pil_to_numpy'si yeni Pillow'da bozuk (setimage imzası): nerfstudio'nun desteklediği sürüme sabitle
r = subprocess.run(['bash', '-c', 'uv pip install -q --python /content/ns/bin/python pillow==10.4.0 && /content/ns/bin/python -c "import PIL; print(PIL.__version__)"'],
                   capture_output=True, text=True, env=E)
say(f'Pillow: {r.stdout.strip()} {r.stderr.strip()[-200:]}')
TR = Path('/content/ns/lib/python3.11/site-packages/nerfstudio/engine/trainer.py'); s = TR.read_text()
if 'surdurme yamasi' not in s:
    s, n = re.subn(r'^(\s*)self\.optimizers\.load_optimizers\(loaded_state\["optimizers"\]\)',
                   r'\1self.optimizers = self.setup_optimizers()  # surdurme yamasi' + '\n' + r'\1self.optimizers.load_optimizers(loaded_state["optimizers"])',
                   s, flags=re.M)
    if n == 0: say('HATA trainer.py yaması uygulanamadı'); sys.exit(1)
    say(f'trainer.py yaması: {n} yer')
    TR.write_text(s)

# splatfacto'nun bu sürümünde MCMC ve antialiased seçenekleri var mı (yoksa erken dur)
SF = Path('/content/ns/lib/python3.11/site-packages/nerfstudio/models/splatfacto.py').read_text()
alan = {a: bool(re.search(rf'^\s*{a}\s*:', SF, re.M)) for a in ('strategy', 'max_gs_num', 'rasterize_mode')}
if not all(alan.values()):
    say(f'HATA splatfacto seçenekleri eksik: {alan}'); sys.exit(1)
EXTRA = ('--pipeline.model.use-bilateral-grid True --pipeline.model.strategy mcmc '
         f'--pipeline.model.max-gs-num {MAKS_GS} --pipeline.model.mcmc-scale-reg 0.05 --pipeline.model.rasterize-mode antialiased')
# ayar değiştiyse eski kontrol noktasından sürdürme (14.11: 1M + ölçek düzenlemesi 0.01 → 3800. adımda bellek taştı)
import shutil  # noqa: E402
AY = D / 'ckpt' / 'ayar.txt'
if not AY.exists() or AY.read_text() != EXTRA:
    for q in (D / 'ckpt' / RUN, D / 'runs' / RUN, W / 'runs' / RUN): shutil.rmtree(q, ignore_errors=True)
    AY.write_text(EXTRA); say('yeni ayar: eski kontrol noktası silindi, eğitim sıfırdan')
say(f'ortam hazır; ayar: {EXTRA}')

# --- Veri: E0'ın kareleri ve SfM'i (eşleşme veritabanı gerekmez)
for src, dst, ex in [(C2 / 'frames_1080', W / 'frames_1080', []), (C2 / 'sfm', W / 'sfm', ['--exclude', '*.db', '--exclude', '*.db-*'])]:
    dst.mkdir(parents=True, exist_ok=True)
    subprocess.check_call(['rsync', '-a', *ex, f'{src}/', f'{dst}/'])
n = len(list((W / 'frames_1080').glob('*.jpg')))
mp = json.loads((W / SP / 'map.json').read_text())
say(f'E0 verisi alındı: {n} kare, SfM ' + json.dumps(mp.get('models')))
if n != 1500: say('HATA kare sayısı'); sys.exit(1)
r = subprocess.run([PY, '-c', 'from nerfstudio.data.utils.data_utils import pil_to_numpy; from PIL import Image; import glob; '
                    'print(pil_to_numpy(Image.open(sorted(glob.glob("/content/work/frames_1080/*.jpg"))[0])).shape)'], capture_output=True, text=True, env=E)
if r.returncode: say('HATA kare okuma denemesi: ' + r.stderr.strip()[-300:]); sys.exit(1)
say('kare okuma denemesi tamam ' + r.stdout.strip())

# --- 3DGS
say('E4 eğitimi (1080p, H2, MCMC ≤%d, ölçek düz. 0.05, antialiased, 30k)' % MAKS_GS)
dk, rc = kos([PY, '-u', 'egit_surdur.py', '1080', 'splatfacto', 'E4', str(D), '--extra', EXTRA], L / 'egitim.log', E)
R = W / 'runs' / RUN
if not (R / 'summary.json').exists(): say('HATA eğitim bitmedi; yeniden çalıştırınca sürer'); sys.exit(1)
say(f'eğitim bitti {dk:.1f} dk: ' + (R / 'summary.json').read_text().replace(chr(10), ' '))
dk, rc = kos([PY, '-u', 'renk_degerlendir.py', RUN], L / 'renk.log', E, kritik=False)
if rc == 0:
    say('renk düzeltmeli: ' + json.dumps({k: json.load(open(R / 'renk_duzeltmeli.json'))[k] for k in ('psnr', 'ssim', 'lpips')})
        + '  (E0: psnr 25.8423, ssim 0.8824, lpips 0.2933)')
subprocess.call(['rsync', '-a', f'{W}/runs/', f'{D}/runs/'])

# --- E0 ile netlik karşılaştırması (aynı 150 test karesi) + pano
dk, rc = kos([PY, '-u', 'e4_karsilastir.py', str(C2 / 'runs/loma_sequential_loop_incremental_H2'), str(R), str(W / 'ns' / RUN / 'transforms.json'),
              str(W / 'frames_1080'), str(D / 'karsilastirma')], L / 'karsilastir.log', E, kritik=False)
if rc == 0:
    say('karşılaştırma: ' + json.dumps(json.load(open(D / 'karsilastirma/e0_e4.json'))['ozet'], ensure_ascii=False))

# --- Unity (E0 ile aynı SfM, aynı ölçek)
M = W / SP / 'sparse' / mp['models'][0]['model']
_, rc = kos(['python3', 'unity_ply.py', str(R / 'export/splat.ply'), str(next(R.rglob('dataparser_transforms.json'))), str(M), '212.51',
             str(D / 'runs/unity/e4_sinif_unity.ply')], L / 'unity.log', kritik=False)
say('Unity ply ' + ('hazır: runs/unity/e4_sinif_unity.ply' if rc == 0 else f'HATA rc={rc} (logs/unity.log)'))
subprocess.call(['rsync', '-a', f'{W}/runs/', f'{D}/runs/'])
say('E4 HAT BİTTİ')
