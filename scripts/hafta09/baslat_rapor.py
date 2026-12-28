# Hafta 9 ek deney: yalnız RAPOR aşaması (çalışma zamanı koptuysa). Colab hücresinden exec() ile çalışır; önce drive.mount.
import subprocess, sys, time
from pathlib import Path
KAPAT = globals().get('KAPAT', True)
_BT = Path(BT)
subprocess.run('pgrep -af "[d]eney_h9.py" && pkill -f "[d]eney_h9.py"', shell=True)
print(time.strftime('%H:%M:%S UTC'), 'GPU:', subprocess.run('nvidia-smi --query-gpu=name --format=csv,noheader', shell=True, capture_output=True, text=True).stdout.strip() or 'yok (CPU)', flush=True)
subprocess.run('command -v rsync > /dev/null || (apt-get -qq update > /dev/null 2>&1; apt-get -qq install -y rsync > /dev/null 2>&1)', shell=True)
if subprocess.run([sys.executable, '-c', 'import pyiqa'], capture_output=True).returncode:
    print('pyiqa kuruluyor...', flush=True)
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'pyiqa'])
print(time.strftime('%H:%M:%S UTC'), 'rapor başlıyor', flush=True)
_r = subprocess.run([sys.executable, '-u', str(_BT / 'deney_h9.py'), 'rapor'])
print(time.strftime('%H:%M:%S UTC'), 'RAPOR', 'TAMAM' if _r.returncode == 0 else f'HATALI rc={_r.returncode}', flush=True)
if _r.returncode == 0 and KAPAT:
    from google.colab import drive, runtime
    drive.flush_and_unmount(); print('Drive boşaltıldı; çalışma zamanı kapatılıyor', flush=True)
    runtime.unassign()
