"""E1 hattı: kapsam tabanlı seçilmiş 1500 kare (1350 eğitim + E0'ın 150 test karesi) ile E0'ın birebir aynısı:
LoMa + sequential/döngü + incremental SfM, 1080p splatfacto + H2 (bilateral grid), 30k adım.
Tek fark kare seçimi (e1_secim.py). Çıktılar Drive 'Hafta 7 Çalışmaları/derslik4_e1/'.

Sürdürme: her aşama Drive'a yazılır; hat yeniden başlatılınca biten aşamalar atlanır, eğitim egit_surdur.py
ile son kontrol noktasından sürer. İlerleme: derslik4_e1/logs/hat.log
Kullanım: python3 hat_e1.py   (betikler /content/work'te)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

H6 = Path('/content/drive/MyDrive/Hafta 6 Çalışmaları'); H7 = Path('/content/drive/MyDrive/Hafta 7 Çalışmaları'); C2 = H6 / 'derslik4_cekim2'; D = H7 / 'derslik4_e1'
W = Path('/content/work'); L = D / 'logs'
SP = 'sfm/loma/sequential_loop/incremental'; RUN = 'loma_sequential_loop_incremental_H2'
PY = '/content/ns/bin/python'; CUDA = '/usr/local/cuda-12.8'
E = {**os.environ, 'CUDA_HOME': CUDA, 'PATH': f'/content/ns/bin:{CUDA}/bin:' + os.environ['PATH'],
     'TORCH_CUDA_ARCH_LIST': '8.9', 'MALLOC_ARENA_MAX': '2'}
for k in ('frames_1080', 'sfm', 'runs', 'ns', 'ckpt', 'logs'):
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


def jpg(d): return len(list(Path(d).glob('*.jpg')))


say('E1 hattı başladı')
# --- Kurulum (E0 ile aynı): COLMAP hazır derlemesi + 3DGS ortamı; Drive yolları bu klasöre
for b in ('colab_sfm.py', 'colab_gs.py', 'kurulum.sh'):
    s = (W / b).read_text(); (W / b).write_text(s.replace('/meetingroom', '/derslik4_e1'))
if not (Path('/content/colmap/bin/colmap').exists() and Path(PY).exists()):
    dk, _ = kos(['bash', 'kurulum.sh'], L / 'kurulum_cikti.log')
    if 'KURULUM BİTTİ' not in (L / 'kurulum.log').read_text().splitlines()[-1]:
        say('HATA kurulum (kurulum_colmap.log / kurulum_ns.log)'); sys.exit(1)
    say(f'kurulum tamam {dk:.1f} dk')
subprocess.call('pip install -q psutil opencv-python-headless plyfile scipy', shell=True)
TR = Path('/content/ns/lib/python3.11/site-packages/nerfstudio/engine/trainer.py'); s = TR.read_text()
if 'surdurme yamasi' not in s:
    s, n = re.subn(r'^(\s*)self\.optimizers\.load_optimizers\(loaded_state\["optimizers"\]\)',
                   r'\1self.optimizers = self.setup_optimizers()  # surdurme yamasi' + '\n' + r'\1self.optimizers.load_optimizers(loaded_state["optimizers"])',
                   s, flags=re.M)
    if n == 0: say('HATA trainer.py yaması uygulanamadı'); sys.exit(1)
    TR.write_text(s)
say('ortam hazır')

# --- Seçim
SEC = D / 'logs/e1_secim.json'
if not SEC.exists():
    dk, _ = kos(['python3', '-u', 'e1_secim.py', str(C2), str(D / 'logs')], L / 'secim.log')
    say(f'seçim bitti {dk:.1f} dk: ' + json.dumps(json.loads(SEC.read_text())['ozet'], ensure_ascii=False))
sec = json.loads(SEC.read_text())
kareler = sorted([(k['video_kare'], k['ad']) for k in sec['egitim'] + sec['test']])
N = len(kareler)

# --- Kareler: Drive'da varsa oradan; yoksa E0 videosu aynı kırpmayla birleştirilip aynı komutla çıkarılır
if jpg(D / 'frames_1080') == N:
    subprocess.check_call(['rsync', '-a', f'{D / "frames_1080"}/', f'{W / "frames_1080"}/'])
    say(f'kareler Drive\'dan alındı: {N}')
else:
    ayar = json.loads((C2 / 'logs/kare_ayari.json').read_text()); kirp = ayar['kirpma_sn']; sure = ayar['parca_sn']
    parca = sorted(p for p in H6.iterdir() if p.suffix.lower() in ('.mov', '.mp4') and 'part' in p.name and p.name.lower().startswith('derslik4_'))
    say('parçalar kopyalanıyor: ' + ', '.join(p.name for p in parca))
    sat = []
    for i, p in enumerate(parca):
        q = W / f'part{i + 1}{p.suffix.lower()}'
        if not q.exists() or q.stat().st_size != p.stat().st_size: shutil.copy(p, q)
        sat.append(f"file '{q}'")
        if i > 0: sat.append(f'inpoint {kirp[i - 1][1]:.3f}')
        if i < len(parca) - 1: sat.append(f'outpoint {sure[i] - kirp[i][0]:.3f}')
    (W / 'liste.txt').write_text(chr(10).join(sat) + chr(10))
    V = W / 'derslik4.mov'
    kos(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', 'liste.txt', '-map', '0:v:0', '-c', 'copy', '-an', str(V)], L / 'birlestirme.log')
    q = chr(39); sel = '+'.join('eq(n' + chr(92) + ',' + str(v) + ')' for v, _ in kareler)
    (W / 'select.txt').write_text('[0:v]select=' + q + sel + q + ',scale=1920:1080:flags=lanczos[c]')
    tmp = W / 'frames_tmp'; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
    dk, _ = kos(['ffmpeg', '-v', 'error', '-y', '-threads', '0', '-i', str(V), '-filter_complex_script', 'select.txt', '-map', '[c]', '-fps_mode', 'passthrough', '-q:v', '2', 'frames_tmp/%05d.jpg'], L / 'cikarma.log')
    cik = sorted(tmp.glob('*.jpg'))
    if len(cik) != N: say(f'HATA kare sayısı {len(cik)} != {N}'); sys.exit(1)
    (W / 'frames_1080').mkdir(exist_ok=True)
    for p, (_, ad) in zip(cik, kareler): p.rename(W / 'frames_1080' / ad)
    subprocess.check_call(['rsync', '-a', f'{W / "frames_1080"}/', f'{D / "frames_1080"}/'])
    say(f'kareler çıkarıldı: {N} ({dk:.1f} dk)')
# denetim: E1'in test kareleri E0'ın test kareleriyle aynı piksel mi
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
fark = [float(np.abs(np.asarray(Image.open(W / 'frames_1080' / t['ad']), np.int16) - np.asarray(Image.open(C2 / 'frames_1080' / t['e0_ad']), np.int16)).mean()) for t in sec['test'][::30]]
say(f'test karesi denetimi (E0 ile ortalama piksel farkı): {[round(x, 2) for x in fark]}')

# --- SfM (E0 ile aynı: colab_sfm.py M)
MP = W / SP / 'map.json'
if not (MP.exists() and json.loads(MP.read_text()).get('models')):
    # Drive'da biten SfM ya da yedeklenmiş eşleşme veritabanı varsa geri alınır: colab_sfm biten aşamaları
    # (*.json) atlar, eşleşmeli veritabanından mapper'a geçer (oturum mapper sırasında düşerse kayıp yalnız mapper).
    if (D / SP / 'map.json').exists() or (D / 'sfm/loma/sequential_loop/database.db').exists():
        ex = [] if (D / SP / 'map.json').exists() else ['--exclude', 'sparse']
        subprocess.call(['rsync', '-a', *ex, f'{D / "sfm"}/', f'{W / "sfm"}/'])
        say('SfM ara çıktıları Drive\'dan alındı')
if not (MP.exists() and json.loads(MP.read_text()).get('models')):
    say('SfM başladı')
    dk, _ = kos(['python3', '-u', 'colab_sfm.py', 'M'], L / 'sfm.log')
    say(f'SfM bitti {dk:.1f} dk: ' + json.dumps(json.loads(MP.read_text()).get('models')))
else:
    say('SfM Drive\'dan alındı: ' + json.dumps(json.loads(MP.read_text()).get('models')))

# --- 3DGS: 1080p splatfacto + H2, kontrol noktalı ve sürdürmeli
say('E1 eğitimi (1080p, H2, 30k)')
dk, rc = kos([PY, '-u', 'egit_surdur.py', '1080', 'splatfacto', 'H2', str(D), '--extra', '--pipeline.model.use-bilateral-grid True'], L / 'egitim.log', E)
R = W / 'runs' / RUN
if not (R / 'summary.json').exists(): say('HATA eğitim bitmedi; yeniden çalıştırınca sürer'); sys.exit(1)
say(f'eğitim bitti {dk:.1f} dk: ' + (R / 'summary.json').read_text().replace(chr(10), ' '))
dk, rc = kos([PY, '-u', 'renk_degerlendir.py', RUN], L / 'renk.log', E, kritik=False)
if rc == 0:
    say('renk düzeltmeli: ' + json.dumps({k: json.load(open(R / 'renk_duzeltmeli.json'))[k] for k in ('psnr', 'ssim', 'lpips')}))
subprocess.call(['rsync', '-a', f'{W}/runs/', f'{D}/runs/'])
say('E1 HAT BİTTİ')
