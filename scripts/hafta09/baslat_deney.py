# Hafta 9 ek deney başlatıcı. Defter hücresinde: exec(open(BT + '/baslat_deney.py', encoding='utf-8').read())
# Akış: rsync -> [kurulum (Spirula + pyiqa) || girdi (girdi kalitesi + bozma kalibrasyonu)]
#       -> [bozma (iphone18 karelerini indirip yeniden eğitim, ~1,5 sa) || analiz (referanssız kalite, ilişki, görseller)]
#       -> rapor (Drive kamera/deney/rapor_deney_h9.html) -> Drive boşaltılır, çalışma zamanı kapanır.
# Hücre her şey bitene kadar açık kalır. Yarıda kalırsa yeniden çalıştırmak yeterli (bozma Drive'da bittiyse atlanır).
import re, subprocess, sys, time, unicodedata  # noqa: E401
from pathlib import Path

_H9 = [p for p in Path('/content/drive/MyDrive').iterdir()
       if p.is_dir() and re.match(r'hafta[ _]*9[ _]', unicodedata.normalize('NFC', p.name).lower())][0]
_BT = _H9 / 'betikler'
_t0 = time.time()
KAPAT = globals().get('KAPAT', True)


def _yaz(*m):
    print(time.strftime('%H:%M:%S UTC'), *m, flush=True)


def _kos(is_):
    return subprocess.Popen([sys.executable, '-u', str(_BT / 'deney_h9.py'), is_], stdout=open(f'/content/deney_{is_}.out', 'a'),
                            stderr=subprocess.STDOUT, start_new_session=True)


def _son(is_, n=2):
    f = Path(f'/content/h9d/logs/{is_}.log')
    return '\n    '.join(f.read_text(encoding='utf-8').strip().splitlines()[-n:]) if f.exists() else '(günlük yok)'


def _bekle(p):
    son = time.time()
    while any(x.poll() is None for x in p.values()):
        time.sleep(20)
        if time.time() - son > 900:
            son = time.time()
            for k, x in p.items():
                _yaz(f'{k}:', 'sürüyor' if x.poll() is None else f'bitti rc={x.returncode}', '\n    ' + _son(k))
    for k, x in p.items():
        if x.returncode != 0:
            _yaz(f'HATA {k} rc={x.returncode}:\n' + subprocess.run(f'tail -n 25 /content/deney_{k}.out', shell=True,
                                                                     capture_output=True, text=True).stdout)
    return {k: x.returncode for k, x in p.items()}


_eski = subprocess.run("pgrep -af '[d]eney_h9.py|[/]content/h9/bin/spirula'", shell=True, capture_output=True, text=True).stdout.strip()
if _eski:
    _yaz('önceki süreçler durduruluyor:\n' + _eski)
    subprocess.run("pkill -f '[d]eney_h9.py|[/]content/h9/bin/spirula'", shell=True); time.sleep(8)
    subprocess.run("pkill -9 -f '[d]eney_h9.py|[/]content/h9/bin/spirula'", shell=True)

_yaz('GPU:', subprocess.run('nvidia-smi --query-gpu=name,memory.total --format=csv,noheader', shell=True, capture_output=True, text=True).stdout.strip())
subprocess.run('command -v rsync > /dev/null || (apt-get -qq update > /dev/null 2>&1; apt-get -qq install -y rsync > /dev/null 2>&1)', shell=True)

_yaz('1/3 kurulum + girdi kalitesi ölçümü')
_rc = _bekle({'kurulum': _kos('kurulum'), 'girdi': _kos('girdi')})
_yaz('   ' + _son('girdi', 3))
assert _rc['girdi'] == 0, 'girdi hatası: Drive kamera/deney/logs/girdi.log'

_yaz('2/3 bozma deneyi (yeniden eğitim) + analiz')
_is = {'analiz': _kos('analiz')}
if _rc['kurulum'] == 0:
    _is['bozma'] = _kos('bozma')
else:
    _yaz('UYARI kurulum hatalı: bozma deneyi atlanıyor (Drive kamera/deney/logs/kurulum.log)')
_rc2 = _bekle(_is)
_yaz('   analiz: ' + _son('analiz', 2) + '\n    bozma: ' + _son('bozma', 3))

_yaz('3/3 rapor')
_r = subprocess.run([sys.executable, '-u', str(_BT / 'deney_h9.py'), 'rapor'])
_tamam = _r.returncode == 0 and all(v == 0 for v in _rc2.values())
_yaz(f'HEPSİ BİTTİ: {"TAMAM" if _tamam else "HATALI"} ({(time.time() - _t0) / 3600:.2f} sa) -> Drive kamera/deney/rapor_deney_h9.html')
if _tamam and KAPAT:
    from google.colab import drive, runtime
    drive.flush_and_unmount()
    print('Drive boşaltıldı; çalışma zamanı kapatılıyor', flush=True)
    runtime.unassign()
