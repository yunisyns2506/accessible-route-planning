# Hafta 10 LoopMap hattı. Colab hücresinden exec() ile çalışır; önce drive.mount ve HF_TOKEN (defter 1. hücre).
import json, os, subprocess, sys, time
from pathlib import Path
KAPAT = globals().get('KAPAT', True)
_BT = Path(BT)
_DE = _BT.parent / 'deney'
subprocess.run('pgrep -af "[h]10.py" && pkill -f "[h]10.py"', shell=True)
print(time.strftime('%H:%M:%S UTC'), 'GPU:', subprocess.run('nvidia-smi --query-gpu=name,memory.total --format=csv,noheader', shell=True,
      capture_output=True, text=True).stdout.strip() or 'yok (CPU)', '| HF_TOKEN:', 'var' if os.environ.get('HF_TOKEN') else 'YOK', flush=True)
subprocess.run('command -v rsync > /dev/null || (apt-get -qq update > /dev/null 2>&1; apt-get -qq install -y rsync > /dev/null 2>&1)', shell=True)
print('Hat çalışıyor; ilerleme Drive Hafta_10_Çalışmaları/deney/logs/hat.log dosyasında (2 dk gecikmeli).', flush=True)
with open('/content/h10_cikti.log', 'w') as _f:
    _r = subprocess.run([sys.executable, '-u', str(_BT / 'h10.py'), 'hepsi'], stdout=_f, stderr=subprocess.STDOUT)
(_DE / 'logs').mkdir(parents=True, exist_ok=True)
subprocess.run(f"cp /content/h10_cikti.log '{_DE / 'logs'}/'", shell=True)
print(time.strftime('%H:%M:%S UTC'), 'HAFTA 10 HAT', 'TAMAM' if _r.returncode == 0 else f'HATALI rc={_r.returncode}', flush=True)
print(subprocess.run(f"tail -25 '{_DE / 'logs' / 'hat.log'}'", shell=True, capture_output=True, text=True).stdout)
_tam = (_DE / 'bitti.json').exists() and (_DE / 'ozet.json').exists() and \
    any(k.startswith('olc_') for k in json.loads((_DE / 'ozet.json').read_text()))
if _r.returncode == 0 and _tam and KAPAT:
    from google.colab import drive, runtime
    drive.flush_and_unmount(); print('Drive boşaltıldı; çalışma zamanı kapatılıyor', flush=True)
    runtime.unassign()
else:
    print('Çalışma zamanı açık bırakıldı (eksik sonuç ya da hata; terminalden incelenebilir)', flush=True)
