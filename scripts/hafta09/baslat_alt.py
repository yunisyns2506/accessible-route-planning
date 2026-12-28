# Hafta 9 alternatif eğiticiler (LichtFeld + Faster-GS). Colab hücresinden exec() ile çalışır; önce drive.mount.
import json, subprocess, sys, time
from pathlib import Path
KAPAT = globals().get('KAPAT', True)
_BT = Path(BT)
subprocess.run('pgrep -af "[a]lt_h9.py" && pkill -f "[a]lt_h9.py"', shell=True)
print(time.strftime('%H:%M:%S UTC'), 'GPU:', subprocess.run('nvidia-smi --query-gpu=name,driver_version --format=csv,noheader', shell=True,
      capture_output=True, text=True).stdout.strip() or 'yok (CPU)', flush=True)
subprocess.run('command -v rsync > /dev/null || (apt-get -qq update > /dev/null 2>&1; apt-get -qq install -y rsync > /dev/null 2>&1)', shell=True)
with open('/content/alt_h9_cikti.log', 'w') as _f:
    _r = subprocess.run([sys.executable, '-u', str(_BT / 'alt_h9.py'), 'hepsi'], stdout=_f, stderr=subprocess.STDOUT)
subprocess.run(f"cp /content/alt_h9_cikti.log '{_BT.parent / 'kamera' / 'alt' / 'logs'}/'", shell=True)
print(time.strftime('%H:%M:%S UTC'), 'ALT HAT', 'TAMAM' if _r.returncode == 0 else f'HATALI rc={_r.returncode}', flush=True)
_s = _BT.parent / 'kamera' / 'alt' / 'sonuc_alt.json'
_tam = _s.exists() and all(sum('psnr' in v for v in d.values()) >= 3 for d in json.loads(_s.read_text()).values())
if _r.returncode == 0 and _tam and KAPAT:
    from google.colab import drive, runtime
    drive.flush_and_unmount(); print('Drive boşaltıldı; çalışma zamanı kapatılıyor', flush=True)
    runtime.unassign()
else:
    print('Çalışma zamanı açık bırakıldı (eksik sonuç ya da hata; terminalden incelenebilir)', flush=True)
