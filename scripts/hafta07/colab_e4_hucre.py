# E4 EĞİTİMİ: başlat + BEKÇİ (Colab'da tek hücre; L4 GPU). Hat bitince Drive'ı eşitler ve oturumu kapatır.
from google.colab import drive, runtime; drive.mount('/content/drive')
import subprocess, time, os, psutil
from pathlib import Path
H6 = Path('/content/drive/MyDrive/Hafta 6 Çalışmaları'); H7 = Path('/content/drive/MyDrive/Hafta 7 Çalışmaları'); B = H7 / 'betikler'; W = Path('/content/work'); D = H7 / 'derslik4_e4'
for _ in range(60):  # Drive'da yeni betikler görünene kadar bekle
    if (B / 'hat_e4b.py').exists() and (B / 'e4_karsilastir.py').exists(): break
    time.sleep(10)
W.mkdir(exist_ok=True); subprocess.run(f'cp "{B}"/*.py "{B}"/*.sh {W}/ && cp "{B}/hat_e4b.py" {W}/hat_e4.py', shell=True)
(D / 'logs').mkdir(parents=True, exist_ok=True); LOG = D / 'logs/hat.log'
def bekci(m):
    s = time.strftime('%F %T') + ' BEKÇİ ' + m; print(s, flush=True)
    with open(LOG, 'a') as f: f.write(s + '\n')
calisiyor = lambda: any(p.info['cmdline'][:3] == ['python3', '-u', 'hat_e4.py'] for p in psutil.process_iter(['cmdline']) if p.info['cmdline'])
bas = LOG.stat().st_size if LOG.exists() else 0
if not calisiyor():
    subprocess.Popen(['python3', '-u', 'hat_e4.py'], cwd=W, stdout=open(W / 'hat_e4_cikti.log', 'a'), stderr=subprocess.STDOUT, start_new_session=True)
    bekci('hat başlatıldı; bekçi izliyor')
time.sleep(30)
while calisiyor():
    time.sleep(120)
yeni = LOG.read_bytes()[bas:].decode('utf-8', 'ignore')
if 'E4 HAT BİTTİ' in yeni: bekci('hat bitti')
else:
    bekci('hat HATA ile durdu; 1 saat bekleniyor (müdahale için)'); time.sleep(3600)
subprocess.call(['rsync', '-a', f'{W}/runs/', f'{D}/runs/'])
bekci('Drive eşitlendi; oturum kapatılıyor')
drive.flush_and_unmount(); runtime.unassign()
