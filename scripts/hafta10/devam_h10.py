# Hafta 10 devam (defter 4. hücre, exec ile): ilk hattın eksiklerini tamamlar, sonra LoopMap erişimini bekler; erişim gelince hattı yeniden
# çalıştırır (biten aşamalar atlanır; yalnız LoopMap pozları, birleştirme, onların eğitimleri ve ölçümler yapılır), sonra kapatır.
# Erişim `devam_bekle_saat` (ayar_h10.json, varsayılan 8) içinde gelmezse birim harcamamak için çalışma zamanını kapatır.
import json, os, shutil, subprocess, sys, time
from pathlib import Path
_BT = Path(BT)
_DE = _BT.parent / 'deney'
_LOG = Path('/content/h10/logs/hat.log')
_ayar = {}
try:
    _ayar = json.loads((_BT / 'ayar_h10.json').read_text(encoding='utf-8')) if (_BT / 'ayar_h10.json').exists() else {}
except Exception:
    pass
_BEKLE = float(_ayar.get('devam_bekle_saat', 8))
_ARALIK = 15 * 60


def _say(m):
    s = f"[{time.strftime('%d.%m %H:%M:%S', time.gmtime())} UTC] DEVAM {m}"
    print(s, flush=True)
    _LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(_LOG, 'a', encoding='utf-8') as f:
        f.write(s + '\n')
    try:
        (_DE / 'logs').mkdir(parents=True, exist_ok=True)
        shutil.copy(_LOG, _DE / 'logs' / 'hat.log')
    except Exception as e:
        print('günlük kopyalanamadı', e)


def _kapat(neden):
    _say(f'çalışma zamanı kapatılıyor: {neden}')
    if not _ayar.get('kapat', True):
        _say('kapat=false: açık bırakıldı')
        return
    from google.colab import drive, runtime
    drive.flush_and_unmount()
    runtime.unassign()


def _erisim():
    try:
        from huggingface_hub import auth_check
        auth_check('facebook/loopmap', token=os.environ.get('HF_TOKEN') or None)
        return True
    except Exception as e:
        return f'{type(e).__name__}: {str(e)[:120]}'


# İlk hattın kapanmasını engellemek için deney/bitti.json bir KLASÖR olarak açılmıştı; temizle
_b = _DE / 'bitti.json'
if _b.is_dir():
    shutil.rmtree(_b, ignore_errors=True)
subprocess.run('pgrep -f "[h]10.py hepsi" > /dev/null && echo "UYARI: h10.py hâlâ çalışıyor"', shell=True)

# Belirteç: Colab Secrets'tan (ekranda gösterilmez)
try:
    from google.colab import userdata
    os.environ['HF_TOKEN'] = userdata.get('HF_TOKEN')
except Exception as e:
    _say(f'HF_TOKEN okunamadı ({type(e).__name__}); Secrets içinde HF_TOKEN ve deftere erişim açık olmalı')

def _hat(ad):
    with open(f'/content/h10_cikti_{ad}.log', 'w') as _f:
        _r = subprocess.run([sys.executable, '-u', str(_BT / 'h10.py'), 'hepsi'], stdout=_f, stderr=subprocess.STDOUT)
    subprocess.run(f"cp /content/h10_cikti_{ad}.log '{_DE / 'logs'}/'", shell=True)
    _say(f'{ad} hat bitti rc={_r.returncode}')
    return _r.returncode


# 1) İlk hattın yarıda kalan/başarısız aşamalarını tamamla (biten aşamalar atlanır; LoopMap erişimi varsa o da yapılır)
_say('ilk hat sonrası: eksik aşamalar tamamlanıyor')
_rc1 = _hat('tamamla')
if _erisim() is True and _rc1 == 0 and (_DE / 'ozet.json').exists() and 'B_analiz' in json.loads((_DE / 'ozet.json').read_text()):
    _kapat('her şey tamamlandı (LoopMap dahil)')
    raise SystemExit
_say(f'LoopMap erişimi en çok {_BEKLE:g} saat, 15 dakikada bir denetlenecek')
_son = time.time() + _BEKLE * 3600
_d = _erisim()
while _d is not True and time.time() < _son:
    _say(f'erişim yok ({_d}); bekleniyor')
    time.sleep(_ARALIK)
    _d = _erisim()

if _d is True:
    _say('LoopMap erişimi VAR: hat yeniden çalıştırılıyor (biten aşamalar atlanır)')
    _rc = _hat('loopmap')
    print(subprocess.run(f"tail -30 '{_LOG}'", shell=True, capture_output=True, text=True).stdout)
    _kapat('LoopMap kısmı tamamlandı' if _rc == 0 else f'LoopMap hattı hatalı (rc={_rc}); günlükler Drive deney/logs')
else:
    _say(f'{_BEKLE:g} saatte erişim gelmedi ({_d}). LoopMap kısmı için onay gelince defteri yeniden çalıştırın.')
    _kapat('erişim beklemesi doldu')
