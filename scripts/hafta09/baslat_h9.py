# Hafta 9 başlatıcı. Defter hücresinde: exec(open(BT + '/baslat_h9.py').read())
# Kurulum -> hazirla (iki telefonun kareleri) -> tel iphone11 + tel iphone18 (paralel; GPU işleri sırayla) -> egri iphone11, egri iphone18
# -> ozet. Hücre her şey bitene kadar açık kalır (oturum boşta sayılmasın). Her şey TAMAM ise Drive boşaltılır ve
# çalışma zamanı kapatılır (ayar_h9.json "kapat": false ile kapatılmaz). Hata olursa çalışma zamanı açık kalır.
# Yarıda kalırsa: defteri yeniden çalıştırmak yeterli; bitmiş aşamalar atlanır, eğitim son kontrol noktasından sürer.
import json, re, subprocess, sys, time, unicodedata  # noqa: E401
from pathlib import Path

# Drive FUSE adları NFD olabilir ('Ç' = 'C' + birleşik çengel): NFC'ye çevirip karşılaştır
_H9 = [p for p in Path('/content/drive/MyDrive').iterdir()
       if p.is_dir() and re.match(r'hafta[ _]*9[ _]', unicodedata.normalize('NFC', p.name).lower())][0]
_BT = _H9 / 'betikler'
_KL = _H9 / 'kamera' / 'kurulum_logs'; _KL.mkdir(parents=True, exist_ok=True)
_t0 = time.time()


def _yaz(*m):
    print(time.strftime('%H:%M:%S UTC'), *m, flush=True)


def _son(is_, n=3):
    f = Path(f'/content/h9w/{is_}/logs/hat.log')
    return '\n    '.join(f.read_text(encoding='utf-8').strip().splitlines()[-n:]) if f.exists() else '(günlük yok)'


def _kos(*a):
    ad = '_'.join(a)
    return subprocess.Popen([sys.executable, '-u', str(_BT / 'hat_h9.py'), *a], stdout=open(f'/content/h9_{ad}.out', 'a'),
                            stderr=subprocess.STDOUT, start_new_session=True)


def _bekle(p, etiket):
    son = time.time()
    while any(x.poll() is None for x in p.values()):
        time.sleep(30)
        if time.time() - son > 1800:
            son = time.time()
            for k, x in p.items():
                _yaz(f'[{etiket}] {k}:', 'sürüyor' if x.poll() is None else f'bitti rc={x.returncode}', '\n    ' + _son(k.split()[-1]))
    rc = {k: x.returncode for k, x in p.items()}
    for k, v in rc.items():
        if v != 0:
            _yaz(f'HATA {k} rc={v}; son satırlar:\n' + subprocess.run(f"tail -n 25 /content/h9_{k.replace(' ', '_')}.out", shell=True,
                                                                         capture_output=True, text=True).stdout)
    return rc


# Hücre durdurulup yeniden çalıştırılırsa önceki arka plan süreçleri (ayrı oturumda oldukları için) hâlâ koşuyor olabilir
_eski = subprocess.run("pgrep -af 'hat_h9.py|/content/colmap/bin/colmap|/content/h9/bin/spirula|/content/h9w/videolar'",
                       shell=True, capture_output=True, text=True).stdout.strip()
if _eski:
    _yaz('önceki süreçler durduruluyor:\n' + _eski)
    subprocess.run("pkill -f 'hat_h9.py|/content/colmap/bin/colmap|/content/h9/bin/spirula|/content/h9w/videolar'", shell=True)
    time.sleep(10)
    subprocess.run("pkill -9 -f 'hat_h9.py|/content/colmap/bin/colmap|/content/h9/bin/spirula|/content/h9w/videolar'", shell=True)

for _b in Path('/content/h9w').glob('islemci_*.bitti'):   # önceki koşunun CPU sırası işaretleri
    _b.unlink()

_yaz('kurulum başlıyor')
subprocess.run(['bash', str(_BT / 'kurulum_h9.sh'), str(_KL)])
_k = (_KL / 'kurulum.log').read_text(encoding='utf-8').strip().splitlines()
print('\n'.join(_k[-5:]), flush=True)
assert 'KURULUM BİTTİ' in _k[-1], 'kurulum hatası (Drive kamera/kurulum_logs)'

_yaz('hazırlık başlıyor (video analizi, insan tespiti, kare seçimi, kare çıkarma)')
_rc = _bekle({'hazirla': _kos('hazirla')}, 'hazırlık')
assert _rc['hazirla'] == 0, 'hazırlık hatası: Drive kamera/hazirla/logs/hat.log'
_yaz('hazırlık bitti\n    ' + _son('hazirla', 6))

_yaz('telefon hatları başlıyor: iphone11 + iphone18 (GPU işleri sırayla; mapper önce iphone11, sonra iphone18 — iphone11 eğitilirken iphone18 mapper)')
_rc = _bekle({'tel iphone11': _kos('tel', 'iphone11'), 'tel iphone18': _kos('tel', 'iphone18')}, 'eğitim')
_yaz('telefon hatları bitti', _rc, f'{(time.time() - _t0) / 3600:.2f} sa')
_tamam = all(v == 0 for v in _rc.values())

_ay = {}
try:
    _ay = json.loads((_BT / 'ayar_h9.json').read_text(encoding='utf-8'))
except Exception:  # noqa: BLE001
    pass
if _tamam and _ay.get('egri', True):
    _yaz('ara kontrol noktası eğrisi başlıyor (10k ... 100k)')
    for _t in ('iphone11', 'iphone18'):
        _r = _bekle({f'egri {_t}': _kos('egri', _t)}, 'eğri')
        _yaz(f'eğri {_t}: rc={_r}')   # eğri hatası ana sonucu bozmaz; çalışma zamanını açık tutmaz

subprocess.run([sys.executable, '-u', str(_BT / 'hat_h9.py'), 'ozet'])
_yaz(f'HEPSİ BİTTİ: {"TAMAM" if _tamam else "HATALI"} ({(time.time() - _t0) / 3600:.2f} sa)')
if _tamam and _ay.get('kapat', True):
    from google.colab import drive, runtime
    drive.flush_and_unmount()
    print('Drive boşaltıldı; çalışma zamanı kapatılıyor', flush=True)
    runtime.unassign()
