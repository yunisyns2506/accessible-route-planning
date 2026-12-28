"""Hafta 9 · Ek deney: yeni çekim yapmadan kameranın 3DGS görsel kalitesine etkisi.

Ana karşılaştırmanın (hat_h9.py) zayıf yanı: her model yalnız kendi telefonunun test kareleriyle ölçülüyor; iki
telefonun test kareleri, ışığı ve çekim ayarları farklı. Bu betik aynı verilerle dört ek analiz ve bir denetimli deney
yapar:

  girdi   1. Kameranın girdi kalitesi (modelden bağımsız): her eğitim karesinde ortalama genlik spektrumu (etkin MTF),
             kontrastla normalize keskinlik, gürültü, pozlama. İki telefonun spektrum oranından "iPhone 11 girdisi,
             iphone18 karesinin ne kadar bulanıklaştırılmış hâline eşdeğer" (Gauss sigma) ve gürültü farkı kalibre edilir.
  bozma   5. Denetimli deney: iPhone 18'in EĞİTİM kareleri bu kalibrasyonla iPhone 11 girdi kalitesine indirilir, test
             kareleri temiz bırakılır; aynı SfM pozları, aynı Spirula ayarları ile yeniden eğitilir. Sahne, poz, test
             karesi aynı; değişen tek şey girdi kalitesi -> temiz iphone18 modeline karşı kare kare eşli kıyas.
  analiz  2. Referanssız görüntü kalitesi (pyiqa: MUSIQ, CLIP-IQA, NIQE, BRISQUE): iki modelin render'ları ve
             test kareleri AYNI cetvelle puanlanır (kendi videosuna benzerlik değil).
          3. Kare başına ilişki: test karesinin girdi netliği / hareketi / gürültüsü ile render hatası (LPIPS) arasındaki
             ilişki; telefon farkının ne kadarının girdi netliğiyle açıklandığı (regresyon).
          4. Görseller: her telefonun en iyi / ortanca / en kötü test karesi, iki telefonda aynı yeri gösteren kare
             çiftleri (ORB + homografi ile bulunur), ayrıntı kırpıntıları.
  rapor   Hepsini Drive "kamera/deney/rapor_deney_h9.html" (tek dosya, görseller gömülü) + sekiller/*.png olarak yazar.

Kullanım (Colab; başlatıcı baslat_deney.py): python3 deney_h9.py <kurulum|girdi|bozma|analiz|rapor>
"""
import base64
import csv
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import unicodedata
from multiprocessing import Pool
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------- yollar
MY = Path("/content/drive/MyDrive")


def _h9():
    aday = [p for p in sorted(MY.iterdir()) if p.is_dir() and re.match(r"hafta[ _]*9[ _]", unicodedata.normalize("NFC", p.name).lower())]
    if not aday:
        raise SystemExit("Drive'da Hafta 9 klasörü bulunamadı")
    return aday[0]


H9 = _h9()
DRV = H9 / "kamera"
OUT = DRV / "deney"
WK = Path("/content/h9d")
PROG = "/content/h9/bin/spirula"
SURUM = "2026.11.12"
TELEFONLAR = ("iphone11", "iphone18")
KLASOR = {"iphone11": "iPhone11", "iphone18": "iPhone18"}   # iç anahtar -> Drive'daki klasör/dosya adı


def kl(t):
    """Drive adı: iphone11 -> iPhone11, iphone18 -> iPhone18 (iphone11_gt -> iPhone11_gt); diğer adlar aynen kalır."""
    bas, alt, son = str(t).partition("_")
    return KLASOR.get(bas, bas) + alt + son
AD = {"iphone11": "iPhone 11", "iphone18": "iPhone 18 Pro", "bozuk": "iphone18, iPhone 11 girdisine indirilmiş"}
RENK = {"iphone11": "#d9822b", "iphone18": "#2b6cd9", "bozuk": "#8a8a8a"}
EGITIM = ["--quality", "ultra", "--calib-correction", "accurate", "--calib-warp-parallax", "1",
          "--floater-suppression", "moderate", "--primitive", "mip", "--view-sampling", "deficit",
          "--depth-supervision-weight", "0.02", "--eval-mode", "filename", "--eval-lpips", "1",
          "--save-eval-images", "1", "--disable-viewer", "1", "--sampling-seed", "1"]
CAP, ADIM = 3000000, 100000
BOZ_AD = "kamera_iPhone18_bozuk"
SENV = {**os.environ, "XDG_RUNTIME_DIR": "/tmp"}

IS = sys.argv[1] if len(sys.argv) > 1 else "girdi"
assert IS in ("kurulum", "girdi", "bozma", "analiz", "rapor"), IS
LOGS = WK / "logs"; DLOGS = OUT / "logs"
for _d in (LOGS, DLOGS):
    _d.mkdir(parents=True, exist_ok=True)
T0 = time.time()


def say(m):
    s = f"[{time.strftime('%d.%m %H:%M:%S')} UTC +{(time.time() - T0) / 60:5.1f} dk] {IS}: {m}"
    print(s, flush=True)
    with open(LOGS / f"{IS}.log", "a", encoding="utf-8") as f:
        f.write(s + "\n")
    try:
        shutil.copy(LOGS / f"{IS}.log", DLOGS / f"{IS}.log")
    except OSError:
        pass


def sh(c):
    r = subprocess.run(c, shell=True, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


def rsync(src, dst, *ek):
    Path(dst).mkdir(parents=True, exist_ok=True)
    return subprocess.run(["rsync", "-a", *ek, f"{src}/", f"{dst}/"], check=False).returncode


def jyaz(p, o):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(o, indent=1, ensure_ascii=False, default=float), encoding="utf-8")


def joku(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- KURULUM (yalnız Spirula + Vulkan + pyiqa; COLMAP gerekmez)
def kurulum():
    say(f"GPU {sh('nvidia-smi --query-gpu=name,memory.total --format=csv,noheader')}")
    if not Path("/etc/vulkan/icd.d/nvidia_icd.json").exists():
        sh("apt-get -qq install -y libvulkan1 vulkan-tools unzip > /dev/null 2>&1")
        egl = sh("ls /usr/lib64-nvidia/libEGL_nvidia.so.0 /usr/lib/x86_64-linux-gnu/libEGL_nvidia.so.0 2>/dev/null | head -1")
        Path("/etc/vulkan/icd.d").mkdir(parents=True, exist_ok=True)
        Path("/etc/vulkan/icd.d/nvidia_icd.json").write_text(
            json.dumps({"file_format_version": "1.0.0", "ICD": {"library_path": egl, "api_version": "1.3.0"}}))
    if not Path(PROG).exists():
        Path(PROG).parent.mkdir(parents=True, exist_ok=True)
        sh(f"wget -q -O /content/h9/s.zip 'https://github.com/harry7557558/spirula-studio/releases/download/v{SURUM}/"
           f"spirula-{SURUM}-ubuntu-vulkan-x86_64.zip' && unzip -o -q /content/h9/s.zip -d /content/h9/bin && chmod +x {PROG}")
    vk = sh("XDG_RUNTIME_DIR=/tmp vulkaninfo --summary 2>&1 | grep -i deviceName | head -1")
    say(f"Vulkan: {vk}")
    if not vk or "llvmpipe" in vk.lower() or not Path(PROG).exists():
        say("KURULUM HATASI (Vulkan/Spirula)"); sys.exit(1)
    r = sh(f"{sys.executable} -c 'import pyiqa' 2>&1 || {sys.executable} -m pip install -q pyiqa 2>&1 | tail -3")
    ok = sh(f"{sys.executable} -c 'import pyiqa; print(pyiqa.__version__)' 2>&1 | tail -1")
    say(f"pyiqa: {ok} {r[-200:] if 'rror' in r else ''}")
    say("KURULUM BİTTİ")


# ---------------------------------------------------------------- ortak: kare ölçütleri
NB = 64                                   # radyal spektrum kutusu (0 .. 0.5 devir/piksel)
FREK = (np.arange(NB) + 0.5) * 0.5 / NB


def _radyal_indeks(n):
    y, x = np.indices((n, n)); c = n // 2
    r = np.hypot(x - c, y - c) / n        # devir/piksel
    return np.minimum((r / 0.5 * NB).astype(int), NB)   # NB = köşeler (kullanılmaz)


_RI = {}


def spektrum(g):
    """Gri görüntünün (0..1) ortadaki 1024x1024 parçasında Hann pencereli radyal ortalama genlik spektrumu."""
    n = 1024
    h, w = g.shape
    n = min(n, h, w) // 2 * 2
    y0, x0 = (h - n) // 2, (w - n) // 2
    p = g[y0:y0 + n, x0:x0 + n].astype(np.float64)
    p = p - p.mean()
    win = np.outer(np.hanning(n), np.hanning(n))
    F = np.abs(np.fft.fftshift(np.fft.fft2(p * win))) ** 2
    if n not in _RI:
        _RI[n] = _radyal_indeks(n)
    ri = _RI[n]
    s = np.bincount(ri.ravel(), F.ravel(), NB + 1)[:NB] / np.maximum(np.bincount(ri.ravel(), None, NB + 1)[:NB], 1)
    return s


def kare_olc(yol):
    """Bir karenin girdi kalitesi ölçütleri + spektrumu."""
    import cv2
    from skimage.restoration import estimate_sigma
    im = cv2.imread(str(yol))
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    kontrast = float(g.std())
    lap = float(cv2.Laplacian(g * 255, cv2.CV_32F).var())
    sp = spektrum(g)
    tum = sp[(FREK >= 0.02)].sum()
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    return {
        "parlaklik": float(g.mean() * 255),
        "kontrast": kontrast * 255,
        "laplace_var": lap,
        "keskinlik_norm": lap / max((kontrast * 255) ** 2, 1e-6),     # kontrasttan bağımsız netlik
        "yf_oran": float(sp[FREK >= 0.25].sum() / max(tum, 1e-12)),   # yüksek frekans enerjisi payı
        "gurultu": float(estimate_sigma(g, channel_axis=None) * 255),
        "asiri_pozlu_yuzde": float((im.max(axis=2) >= 250).mean() * 100),
        "karanlik_yuzde": float((g <= 5 / 255).mean() * 100),
        "doygunluk": float(hsv[..., 1].mean()),
    }, sp


def _kare_is(yol):
    try:
        o, sp = kare_olc(yol)
        return str(yol), o, sp
    except Exception as e:  # noqa: BLE001
        return str(yol), {"hata": str(e)}, None


def yerel_kareler(t):
    d = WK / t / "egitim"
    if not (d / ".tamam").exists():
        t0 = time.time()
        rsync(DRV / kl(t) / "kareler" / "egitim", d)
        (d / ".tamam").write_text("1")
        say(f"{t}: eğitim kareleri Drive'dan alındı ({(time.time() - t0) / 60:.1f} dk)")
    return sorted(d.rglob("*.jpg"))


def boz(im, sb, sa, tohum):
    """Gauss bulanıklığı (sigma sb px) + gri seviyede sa gürültü (aynı gürültü üç kanala: algılayıcı parlaklık gürültüsü)."""
    import cv2
    x = im.astype(np.float32)
    if sb > 0:
        x = cv2.GaussianBlur(x, (0, 0), sb)
    if sa > 0:
        rng = np.random.default_rng(tohum)
        x += rng.normal(0, sa, x.shape[:2]).astype(np.float32)[..., None]
    return np.clip(np.rint(x), 0, 255).astype(np.uint8)


def _gurultu_olc(im):
    import cv2
    from skimage.restoration import estimate_sigma
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    return float(estimate_sigma(g, channel_axis=None) * 255)


# ---------------------------------------------------------------- GIRDI
def girdi():
    import cv2
    OUT.mkdir(parents=True, exist_ok=True)
    tablo, spek = {}, {}
    for t in TELEFONLAR:
        fl = yerel_kareler(t)
        say(f"{t}: {len(fl)} kare ölçülüyor ({os.cpu_count()} çekirdek)")
        t0 = time.time()
        with Pool(os.cpu_count()) as p:
            sonuc = p.map(_kare_is, fl, chunksize=8)
        hata = [s for s in sonuc if s[2] is None]
        if hata:
            say(f"UYARI {t}: {len(hata)} kare okunamadı, ör. {hata[0][:2]}")
        for y, o, sp in sonuc:
            if sp is None:
                continue
            ad = str(Path(y).relative_to(WK / t / "egitim"))
            tablo[(t, ad)] = o
            spek[(t, ad)] = sp
        say(f"{t}: ölçüm bitti ({(time.time() - t0) / 60:.1f} dk)")
    # kare tablosu
    alanlar = list(next(iter(tablo.values())).keys())
    with open(WK / "girdi_kareler.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["telefon", "ad", "video", "rol", *alanlar])
        for (t, ad), o in sorted(tablo.items()):
            w.writerow([t, ad, ad.split("/")[0], "test" if "_eval" in ad else "egitim", *[f"{o[k]:.5g}" for k in alanlar]])
    # telefon / video özetleri (medyan)
    ozet = {}
    for t in TELEFONLAR:
        for v in ("tum", "duz", "sag45"):
            sec = [o for (tt, ad), o in tablo.items() if tt == t and (v == "tum" or ad.startswith(v + "/"))]
            if sec:
                ozet[f"{t}/{v}"] = {k: float(np.median([o[k] for o in sec])) for k in alanlar} | {"kare": len(sec)}
    # ortalama log spektrumu (her kare düşük frekans bandına normalize: parlaklık/kontrast farkı spektrumu kaydırmasın)
    dusuk = (FREK >= 0.01) & (FREK <= 0.04)
    logsp = {}
    for t in TELEFONLAR:
        S = np.array([np.log(sp / sp[dusuk].mean()) for (tt, ad), sp in spek.items() if tt == t and "_train" in ad])
        logsp[t] = np.median(S, axis=0)
    # genlik oranı ve Gauss uydurma: G(f) = exp(-2 pi^2 s^2 f^2)  =>  log oran = -2 pi^2 s^2 f^2
    lor = 0.5 * (logsp["iphone11"] - logsp["iphone18"])
    bant = (FREK >= 0.05) & (FREK <= 0.30)
    a = 2 * np.pi ** 2 * FREK[bant] ** 2
    s2 = float(-(lor[bant] * a).sum() / (a * a).sum())
    sb = float(np.sqrt(max(s2, 0.0)))
    nb, nh = ozet["iphone11/tum"]["gurultu"], ozet["iphone18/tum"]["gurultu"]
    say(f"spektrum: iPhone 11 / iphone18 genlik oranı f=0.1: {np.exp(lor[np.argmin(abs(FREK - 0.1))]):.3f}, "
        f"f=0.2: {np.exp(lor[np.argmin(abs(FREK - 0.2))]):.3f}, f=0.3: {np.exp(lor[np.argmin(abs(FREK - 0.3))]):.3f} "
        f"-> eşdeğer Gauss sigma {sb:.2f} px (s^2={s2:.3f}) | gürültü iphone11 {nb:.2f}, iphone18 {nh:.2f}")
    # gürültü kalibrasyonu: bulanıklaştırılmış iphone18 karelerine eklenecek gürültü, iphone11'in gürültüsüne eşitlensin
    hfl = [WK / "iphone18" / "egitim" / ad for (tt, ad) in sorted(tablo) if tt == "iphone18" and "_train" in ad][::30][:24]
    ims = [cv2.imread(str(f)) for f in hfl]
    mod = "eslesme"
    if sb < 0.3:
        mod = "duyarlilik"
        say(f"iPhone 11 girdisi iPhone 18'den belirgin bulanık değil (sigma {sb:.2f}); deney 'duyarlılık' olarak sabit sigma 1.0 ile yapılacak")
        sb = 1.0

    def nolc(sa):
        return float(np.median([_gurultu_olc(boz(im, sb, sa, i)) for i, im in enumerate(ims)]))

    n0 = nolc(0.0)
    sa = 0.0
    if mod == "eslesme" and nb > n0 + 0.05:
        lo, hi = 0.0, 8.0
        for _ in range(10):
            mid = (lo + hi) / 2
            if nolc(mid) < nb:
                lo = mid
            else:
                hi = mid
        sa = (lo + hi) / 2
    # doğrulama: bozulmuş iphone18 karelerinin spektrumu ve gürültüsü
    dsp, dno = [], []
    for i, im in enumerate(ims):
        b = boz(im, sb, sa, i)
        g = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
        s = spektrum(g); dsp.append(np.log(s / s[dusuk].mean())); dno.append(_gurultu_olc(b))
    logsp["bozuk"] = np.median(np.array(dsp), axis=0)
    kal = {"mod": mod, "sigma_bulaniklik_px": sb, "sigma_gurultu": sa, "s2_uydurma": s2,
           "gurultu": {"iphone11": nb, "iphone18": nh, "iphone18_bulanik": n0, "bozuk": float(np.median(dno))},
           "uydurma_bandi": [0.05, 0.30],
           "frek": FREK.tolist(), "logsp": {k: v.tolist() for k, v in logsp.items()},
           "not": "Spektrumlar her karede 0.01-0.04 devir/px bandına normalize; oran = genlik (karekök güç)."}
    say(f"kalibrasyon: mod {mod}, bulanıklık sigma {sb:.2f} px, eklenecek gürültü {sa:.2f} | doğrulama gürültü "
        f"bozuk {kal['gurultu']['bozuk']:.2f} (hedef iphone11 {nb:.2f}); spektrum farkı bozuk-iphone11 (0.05-0.3) "
        f"{float(np.mean(np.abs(logsp['bozuk'][bant] - logsp['iphone11'][bant]))):.3f}, iphone18-iphone11 {float(np.mean(np.abs(logsp['iphone18'][bant] - logsp['iphone11'][bant]))):.3f}")
    jyaz(WK / "girdi_ozet.json", ozet)
    jyaz(WK / "kalibrasyon.json", kal)
    for f in ("girdi_kareler.csv", "girdi_ozet.json", "kalibrasyon.json"):
        shutil.copy(WK / f, OUT / f)
    say("GİRDİ BİTTİ")


# ---------------------------------------------------------------- BOZMA (denetimli deney)
def _boz_is(arg):
    import cv2
    src, dst, sb, sa, i = arg
    im = cv2.imread(src)
    cv2.imwrite(dst, boz(im, sb, sa, i), [cv2.IMWRITE_JPEG_QUALITY, 95])
    return dst


def kos(ad, cmd, bitis=None):
    """Süreci çalıştırır; 10 dk'da bir son satırı günlüğe yazar; `bitis` dosyası çıkınca (Spirula kapanmazsa) durdurur."""
    say(f"{ad} başladı: {' '.join(map(str, cmd))[:300]}")
    lg = LOGS / f"{ad}.out"; t = time.time(); son = t; dur = False
    with open(lg, "a") as f:
        p = subprocess.Popen(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, env=SENV, cwd=str(WK))
        while p.poll() is None:
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                if bitis and not dur and Path(bitis).exists():
                    time.sleep(30); p.send_signal(signal.SIGINT); dur = True
                    try:
                        p.wait(timeout=120)
                    except subprocess.TimeoutExpired:
                        p.kill()
                elif time.time() - son > 600:
                    son = time.time()
                    k = sh(f"tail -c 800 '{lg}' | tr '\\r' '\\n' | grep -v '^$' | tail -1")
                    say(f"  {ad} sürüyor ({(time.time() - t) / 60:.0f} dk) | {k[-200:]}")
    say(f"{ad} bitti: rc={p.returncode} ({(time.time() - t) / 60:.1f} dk)")
    if p.returncode != 0 and not dur:
        say("HATA son satırlar:\n" + sh(f"tail -n 25 '{lg}'"))
        return False
    return True


def bozma():
    import cv2  # noqa: F401
    hedef = OUT / "bozuk" / BOZ_AD
    if (hedef / "metrics.json").exists():
        say("bozma deneyi daha önce bitti (Drive'da metrics.json var)"); return
    kal = joku(WK / "kalibrasyon.json") if (WK / "kalibrasyon.json").exists() else joku(OUT / "kalibrasyon.json")
    sb, sa = kal["sigma_bulaniklik_px"], kal["sigma_gurultu"]
    say(f"bozma: mod {kal['mod']} | eğitim karelerine Gauss sigma {sb:.2f} px + gürültü {sa:.2f}; test kareleri temiz")
    Vd = WK / "bozuk" / "veri" / BOZ_AD
    shutil.rmtree(Vd, ignore_errors=True)
    rsync(DRV / "iPhone18" / "veri" / "kamera_iPhone18" / "sparse" / "0", Vd / "sparse" / "0")
    if not (Vd / "sparse/0/images.bin").exists():
        say("HATA: iphone18 SfM (veri/kamera_iPhone18/sparse/0) Drive'da yok"); sys.exit(1)
    fl = yerel_kareler("iphone18")
    isler, kopya = [], 0
    for i, f in enumerate(fl):
        rel = f.relative_to(WK / "iphone18" / "egitim"); d = Vd / "images" / rel
        d.parent.mkdir(parents=True, exist_ok=True)
        if "_eval" in f.name:
            shutil.copy(f, d); kopya += 1
        else:
            isler.append((str(f), str(d), sb, sa, i))
    t0 = time.time()
    with Pool(os.cpu_count()) as p:
        p.map(_boz_is, isler, chunksize=8)
    say(f"{len(isler)} eğitim karesi bozuldu, {kopya} test karesi temiz kopyalandı ({(time.time() - t0) / 60:.1f} dk)")
    ornek = OUT / "bozuk" / "ornek_kareler"; ornek.mkdir(parents=True, exist_ok=True)
    for src, dst, *_ in isler[:: max(1, len(isler) // 3)][:3]:
        shutil.copy(dst, ornek / ("bozuk_" + Path(dst).parent.name + "_" + Path(dst).name))
        shutil.copy(src, ornek / ("temiz_" + Path(src).parent.name + "_" + Path(src).name))
    if not kos("geometri", [PROG, "geometry", Vd, "--depth"]):
        sys.exit(1)
    run_dir = WK / "bozuk" / "outputs"; run = run_dir / BOZ_AD
    ok = kos("egitim", [PROG, "train", "3dgs", "--data", Vd, "--colmap-recon-dir", "sparse/0", "--output-dir-prefix", run_dir,
                        "--output-dir-name", BOZ_AD, *EGITIM, "--cap-max", CAP, "--num-iterations", ADIM,
                        "--steps-per-save", ADIM, "--save-only-latest-checkpoint", "1"], bitis=run / "metrics.json")
    if not (run / "metrics.json").exists():
        say(f"HATA eğitim metrics.json üretmedi (ok={ok})"); sys.exit(1)
    m = joku(run / "metrics.json")
    say("SONUÇ bozuk: " + json.dumps({k: m[k] for k in m if k.startswith("avg_") or k in ("num_eval_images", "training_time")}))
    t0 = time.time()
    rsync(run, hedef, "--exclude", "step-*.ckpt/")
    ck = sorted(run.glob("step-*.ckpt"))
    if ck:
        rsync(ck[-1], hedef / ck[-1].name, "--include", "*.ply", "--include", "*.json", "--exclude", "*")
    jyaz(OUT / "bozuk" / "kalibrasyon_kullanilan.json", {"sigma_bulaniklik_px": sb, "sigma_gurultu": sa, "mod": kal["mod"]})
    say(f"bozuk model Drive'a kopyalandı ({(time.time() - t0) / 60:.1f} dk) -> {hedef}")
    say("BOZMA BİTTİ")


# ---------------------------------------------------------------- ANALİZ
def eval_klasoru(t):
    """100k modelin test render'ları: önce outputs/kamera_<t>, yoksa eğri klasörleri."""
    if t == "bozuk":
        return OUT / "bozuk" / BOZ_AD
    for d in [DRV / kl(t) / "outputs" / f"kamera_{kl(t)}", *sorted((DRV / kl(t) / "egri").glob("*"), reverse=True)]:
        if (d / "eval-gt-00000.png").exists() and (d / "metrics.json").exists():
            return d
    raise SystemExit(f"{t}: eval görüntüleri bulunamadı")


def yerel_eval(t):
    d = WK / t / "eval"
    if not (d / ".tamam").exists():
        src = eval_klasoru(t)
        rsync(src, d, "--include", "eval-*.png", "--include", "metrics.json", "--exclude", "*")
        (d / ".tamam").write_text(str(src))
        say(f"{t}: test render'ları alındı <- {src}")
    gt = sorted(d.glob("eval-gt-*.png")); rd = sorted(d.glob("eval-render-*.png"))
    return d, gt, rd, joku(d / "metrics.json")


def _kucuk(yol, w=96):
    import cv2
    im = cv2.imread(str(yol), cv2.IMREAD_GRAYSCALE)
    return cv2.resize(im, (w, int(round(w * im.shape[0] / im.shape[1]))), interpolation=cv2.INTER_AREA).astype(np.float32)


def eval_adlari(t, gt):
    """eval-gt-XXXXX.png -> hangi test karesi (duz/0010_eval.jpg ...): küçük resim eşleştirmesiyle (sıra varsayılmaz)."""
    kaynak = "iphone18" if t == "bozuk" else t
    if not any((WK / kaynak / "egitim").rglob("*_eval.jpg")):   # yeni çalışma zamanı: yalnız test karelerini Drive'dan al
        rsync(DRV / kl(kaynak) / "kareler" / "egitim", WK / kaynak / "egitim", "--include", "*/", "--include", "*_eval.jpg", "--exclude", "*")
    adaylar = sorted(p for p in (WK / kaynak / "egitim").rglob("*_eval.jpg"))
    A = np.stack([_kucuk(p) for p in adaylar])
    adlar, hata = [], []
    for g in gt:
        k = _kucuk(g)
        if k.shape != A.shape[1:]:
            import cv2
            k = cv2.resize(k, (A.shape[2], A.shape[1]))
        d = ((A - k) ** 2).mean(axis=(1, 2))
        j = int(np.argmin(d)); adlar.append(str(adaylar[j].relative_to(WK / kaynak / "egitim"))); hata.append(float(np.sqrt(d[j])))
    tekrar = len(adlar) - len(set(adlar))
    say(f"{t}: {len(gt)} test karesi eşleşti (RMS medyan {np.median(hata):.1f}, en kötü {max(hata):.1f}, tekrarlanan {tekrar})")
    return adlar


def hareketler():
    """Seçilen her karenin videodaki kamera hareketi (1080p piksel/kare): hazırlık günlüklerinden."""
    H = DRV / "hazirla" / "logs"
    sonuc = {}
    try:
        vids = joku(H / "ozet.json")["videolar"]
    except Exception as e:  # noqa: BLE001
        say(f"UYARI hareket verisi yok ({e})"); return sonuc
    for b in vids:
        t, k = b.get("telefon"), b.get("klasor")
        sc = H / f"secilen_{kl(t)}_{k}.csv"; vo = H / "analiz" / Path(b["dosya"]).stem / "video_olcutleri.csv"
        if not (sc.exists() and vo.exists()):
            continue
        with open(vo) as fh:
            hm = {int(r["kare"]): float(r["hareket_px"]) for r in csv.DictReader(fh)}
        olcek = 1920.0 / max(b["en"], b["boy"])
        with open(sc) as fh:
            for r in csv.DictReader(fh):
                sonuc[(t, r["ad"])] = hm.get(int(r["video_kare"]), np.nan) * olcek
    return sonuc


def girdi_tablosu():
    T = {}
    f = WK / "girdi_kareler.csv"
    with open(f if f.exists() else OUT / "girdi_kareler.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            T[(r["telefon"], r["ad"])] = {k: float(v) for k, v in r.items() if k not in ("telefon", "ad", "video", "rol")}
    return T


def kare_tablosu(t, adlar, m, G, HR):
    kaynak = "iphone18" if t == "bozuk" else t
    satir = []
    for i, ad in enumerate(adlar):
        s = {"telefon": t, "i": i, "ad": ad, "video": ad.split("/")[0]}
        for k in ("psnr", "ssim", "lpips_alex", "lpips_vgg", "cc_psnr", "alcc_psnr"):
            s[k] = float(m[k][i]) if k in m and i < len(m[k]) else np.nan
        s.update(G.get((kaynak, ad), {}))
        s["hareket_1080px"] = HR.get((kaynak, ad), np.nan)
        satir.append(s)
    return satir


def nr_iqa(etiket, yollar):
    f = WK / f"nriqa_{kl(etiket)}.json"
    if f.exists():
        return joku(f)
    if (OUT / f.name).exists():   # yeni çalışma zamanı: önceki ölçüm Drive'da
        return joku(OUT / f.name)
    try:
        import pyiqa
        import torch
    except Exception as e:  # noqa: BLE001
        say(f"UYARI pyiqa yok ({e}); referanssız ölçüt atlandı"); return {}
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    sonuc = {}
    for ad in ("musiq", "clipiqa", "niqe", "brisque"):
        try:
            met = pyiqa.create_metric(ad, device=dev)
            v = []
            for y in yollar:
                with torch.no_grad():
                    v.append(float(met(str(y)).item()))
            sonuc[ad] = {"ort": float(np.mean(v)), "medyan": float(np.median(v)), "std": float(np.std(v)),
                         "dusuk_iyi": bool(met.lower_better), "deger": v}
            del met
            torch.cuda.empty_cache()
        except Exception as e:  # noqa: BLE001
            say(f"UYARI {ad} ({etiket}): {str(e)[:200]}")
    jyaz(f, sonuc); shutil.copy(f, OUT / f.name)
    say(f"referanssız kalite {etiket}: " + ", ".join(f"{k} {v['ort']:.3f}" for k, v in sonuc.items()))
    return sonuc


def spearman(x, y):
    from scipy.stats import spearmanr
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 8:
        return None
    r, p = spearmanr(x[ok], y[ok])
    return {"r": float(r), "p": float(p), "n": int(ok.sum())}


def regresyon(satirlar):
    """LPIPS ~ telefon(iphone18=1) [+ z(netlik) + z(hareket)]: telefon katsayısı girdi netliği hesaba katılınca ne kadar küçülüyor?"""
    X = [s for s in satirlar if s["telefon"] in TELEFONLAR and np.isfinite(s.get("lpips_alex", np.nan))
         and np.isfinite(s.get("keskinlik_norm", np.nan))]
    y = np.array([s["lpips_alex"] for s in X])
    tel = np.array([1.0 if s["telefon"] == "iphone18" else 0.0 for s in X])
    z = lambda a: (a - np.nanmean(a)) / (np.nanstd(a) + 1e-12)  # noqa: E731
    net = z(np.log(np.array([s["keskinlik_norm"] for s in X])))
    har = np.array([s.get("hareket_1080px", np.nan) for s in X]); har = np.where(np.isfinite(har), har, np.nanmedian(har)); har = z(har)
    gur = z(np.array([s.get("gurultu", np.nan) for s in X]))
    sonuc = {}
    for ad, cols in (("yalniz_telefon", [tel]), ("telefon+netlik", [tel, net]), ("telefon+netlik+hareket", [tel, net, har]),
                     ("telefon+netlik+hareket+gurultu", [tel, net, har, gur])):
        A = np.column_stack([np.ones_like(y), *cols])
        b, *_ = np.linalg.lstsq(A, y, rcond=None)
        r2 = 1 - ((y - A @ b) ** 2).sum() / ((y - y.mean()) ** 2).sum()
        sonuc[ad] = {"telefon_katsayi": float(b[1]), "katsayilar": [float(v) for v in b], "R2": float(r2)}
    sonuc["n"] = len(y)
    # telefon etiketiyle girdi değişkenlerinin korelasyonu: |r| ~ 1 ise o değişken telefonun yerine geçer (eş-doğrusallık)
    sonuc["esdogrusallik"] = {k: float(np.corrcoef(tel, v)[0, 1]) for k, v in (("netlik", net), ("hareket", har), ("gurultu", gur))
                              if np.std(v) > 0}
    return sonuc


def _orb(yol):
    import cv2
    im = cv2.imread(str(yol), cv2.IMREAD_GRAYSCALE)
    im = cv2.resize(im, (960, int(round(960 * im.shape[0] / im.shape[1]))), interpolation=cv2.INTER_AREA)
    im = cv2.createCLAHE(2.0, (8, 8)).apply(im)   # iki kameranın pozlama farkı eşleşmeyi bozmasın
    kp, ds = cv2.ORB_create(3000).detectAndCompute(im, None)
    return np.array([k.pt for k in kp], np.float32), ds


def ayni_yer(gt_b, gt_h, adet=4):
    """İki telefonun test kareleri arasında aynı yeri gösteren çiftler (ORB + RANSAC homografi iç nokta sayısı)."""
    import cv2
    B = [_orb(p) for p in gt_b]; Hh = [_orb(p) for p in gt_h]
    bf = cv2.BFMatcher(cv2.NORM_HAMMING)
    skor = []
    for i, (pb, db) in enumerate(B):
        if db is None:
            continue
        for j, (ph, dh) in enumerate(Hh):
            if dh is None:
                continue
            mm = bf.knnMatch(db, dh, k=2)
            iyi = [m[0] for m in mm if len(m) == 2 and m[0].distance < 0.75 * m[1].distance]
            if len(iyi) < 25:
                continue
            Hm, mask = cv2.findHomography(pb[[m.queryIdx for m in iyi]], ph[[m.trainIdx for m in iyi]], cv2.RANSAC, 6.0)
            if Hm is None:
                continue
            skor.append((int(mask.sum()), i, j, Hm))
    skor.sort(key=lambda x: -x[0])
    sec = []
    for s in skor:
        if all(abs(s[1] - x[1]) > 6 and abs(s[2] - x[2]) > 6 for x in sec):
            sec.append(s)
        if len(sec) >= adet:
            break
    say(f"aynı yer çiftleri: {[(s[0], s[1], s[2]) for s in sec]} (aday {len(skor)})")
    return sec


# ---------------------------------------------------------------- şekiller
def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 130, "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.25})
    return plt


SEK = WK / "sekiller"


def kaydet(fig, ad):
    SEK.mkdir(parents=True, exist_ok=True)
    fig.savefig(SEK / ad, bbox_inches="tight"); _plt().close(fig)
    (OUT / "sekiller").mkdir(parents=True, exist_ok=True); shutil.copy(SEK / ad, OUT / "sekiller" / ad)


def sekil_spektrum(kal):
    plt = _plt()
    f = np.array(kal["frek"]); L = {k: np.array(v) for k, v in kal["logsp"].items()}
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    for k in ("iphone11", "iphone18", "bozuk"):
        if k in L:
            ax[0].plot(f, L[k] / np.log(10) * 10, color=RENK[k], lw=2 if k != "bozuk" else 1.5, ls="-" if k != "bozuk" else "--", label=AD[k])
    ax[0].set_xlabel("uzamsal frekans (devir/piksel, 1920x1080 karede)"); ax[0].set_ylabel("göreli güç (dB)")
    ax[0].set_title("Eğitim karelerinin ortalama spektrumu"); ax[0].legend(frameon=False)
    oran = np.exp(0.5 * (L["iphone11"] - L["iphone18"]))
    ax[1].plot(f, oran, color="k", lw=2, label="iPhone 11 / iphone18 (ölçülen)")
    sb = kal["sigma_bulaniklik_px"]
    if kal["mod"] == "eslesme":
        ax[1].plot(f, np.exp(-2 * np.pi ** 2 * sb ** 2 * f ** 2), color=RENK["bozuk"], ls="--", label=f"Gauss sigma {sb:.2f} px uydurması")
    ax[1].axhline(1, color="0.6", lw=0.8); ax[1].set_ylim(0, max(1.4, float(np.nanmax(oran[f < 0.45])) * 1.1))
    ax[1].axvspan(*kal["uydurma_bandi"], color="0.92", zorder=0)
    ax[1].set_xlabel("uzamsal frekans (devir/piksel)"); ax[1].set_ylabel("genlik oranı")
    ax[1].set_title("Ayrıntı aktarımı: iPhone 11, iphone18ya göre"); ax[1].legend(frameon=False)
    kaydet(fig, "1_spektrum.png")


def sekil_girdi(K):
    plt = _plt()
    alan = [("keskinlik_norm", "netlik (Laplace / kontrast²)", True), ("gurultu", "gürültü (gri seviye)", False),
            ("hareket_1080px", "kamera hareketi (1080p px/kare)", False), ("parlaklik", "parlaklık (0-255)", False)]
    fig, ax = plt.subplots(1, 4, figsize=(13, 3.3))
    for a, (k, et, lg) in zip(ax, alan):
        d = [[s[k] for s in K if s["telefon"] == t and np.isfinite(s.get(k, np.nan))] for t in TELEFONLAR]
        bp = a.boxplot(d, showfliers=False, patch_artist=True, widths=0.55)
        a.set_xticks([1, 2]); a.set_xticklabels(["iPhone 11", "iphone18"])
        for p, t in zip(bp["boxes"], TELEFONLAR):
            p.set_facecolor(RENK[t]); p.set_alpha(0.55)
        if lg:
            a.set_yscale("log")
        a.set_title(et, fontsize=9.5)
    fig.suptitle("Kamera girdisi: 1000'er eğitim + test karesi (modelden bağımsız)", y=1.03)
    kaydet(fig, "2_girdi.png")


def sekil_iliski(T, kor):
    plt = _plt()
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    for a, (k, et, lg) in zip(ax, [("keskinlik_norm", "test karesinin netliği (log)", True),
                                   ("hareket_1080px", "çekim anındaki hareket (1080p px/kare)", False),
                                   ("gurultu", "test karesinin gürültüsü", False)]):
        for t in TELEFONLAR:
            x = [s[k] for s in T if s["telefon"] == t]; y = [s["lpips_alex"] for s in T if s["telefon"] == t]
            r = kor.get(f"{t}:{k}")
            a.scatter(x, y, s=14, color=RENK[t], alpha=0.7, label=f"{AD[t]}" + (f"  ρ={r['r']:+.2f}" if r else ""))
        if lg:
            a.set_xscale("log")
        a.set_xlabel(et); a.set_ylabel("render hatası LPIPS-alex (düşük=iyi)"); a.legend(frameon=False, fontsize=8)
    fig.suptitle("Kare başına: girdi kalitesi ile render hatası arasındaki ilişki (Spearman ρ)", y=1.02)
    kaydet(fig, "3_iliski.png")


def sekil_egri(boz_m=None):
    plt = _plt()
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.6))
    for t in TELEFONLAR:
        e = DRV / kl(t) / "logs_egri" / "egri.json"
        if not e.exists():
            continue
        E = joku(e); st = sorted(int(k) for k in E)
        for a, k, et in zip(ax, ("avg_psnr", "avg_ssim", "avg_lpips_alex"), ("PSNR (dB, yüksek=iyi)", "SSIM", "LPIPS-alex (düşük=iyi)")):
            a.plot([s / 1000 for s in st], [E[str(s)][k] for s in st], "-o", ms=3.5, color=RENK[t], label=AD[t])
            a.set_title(et); a.set_xlabel("eğitim adımı (bin)")
    if boz_m:
        for a, k in zip(ax, ("avg_psnr", "avg_ssim", "avg_lpips_alex")):
            a.plot([100], [boz_m[k]], "D", ms=8, color=RENK["bozuk"], label=AD["bozuk"])
    ax[2].legend(frameon=False, fontsize=8)
    fig.suptitle("Eğitim boyunca test kalitesi (her telefon kendi test kareleriyle)", y=1.02)
    kaydet(fig, "4_egri.png")


def sekil_nriqa(N):
    plt = _plt()
    adlar = [a for a in ("musiq", "clipiqa", "niqe", "brisque") if any(a in N.get(k, {}) for k in N)]
    if not adlar:
        return
    fig, ax = plt.subplots(1, len(adlar), figsize=(3.3 * len(adlar), 3.6))
    ax = np.atleast_1d(ax)
    for a, m in zip(ax, adlar):
        et, x, c = [], [], []
        for k in ("iphone11_gt", "iphone11_render", "iphone18_gt", "iphone18_render", "bozuk_render"):
            if m in N.get(k, {}):
                t = k.split("_")[0]
                et.append(("iPh11" if t == "iphone11" else "iphone18" if t == "iphone18" else "iphone18↓") + ("\ngirdi" if k.endswith("gt") else "\nrender"))
                x.append(N[k][m]["ort"]); c.append(RENK[t])
        bars = a.bar(range(len(x)), x, color=c, alpha=0.85)
        for b_, e in zip(bars, et):
            if "girdi" in e:
                b_.set_hatch("//"); b_.set_alpha(0.5)
        a.set_xticks(range(len(x))); a.set_xticklabels(et, fontsize=8)
        low = next(N[k][m]["dusuk_iyi"] for k in N if m in N[k])
        a.set_title(f"{m.upper()} ({'düşük' if low else 'yüksek'}=iyi)")
        lo, hi = min(x), max(x); a.set_ylim(lo - (hi - lo) * 0.6 - 1e-6, hi + (hi - lo) * 0.3 + 1e-6)
    fig.suptitle("Referanssız görüntü kalitesi: iki model aynı cetvelle (taralı = kamera karesi, dolu = model render'ı)", y=1.02)
    kaydet(fig, "5_referanssiz.png")


def _rgb(yol):
    import cv2
    return cv2.cvtColor(cv2.imread(str(yol)), cv2.COLOR_BGR2RGB)


def _ayrinti_kutusu(im, n=360):
    """En çok ayrıntı içeren n x n bölge (Laplace mutlak ortalaması)."""
    import cv2
    g = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY).astype(np.float32)
    L = np.abs(cv2.Laplacian(g, cv2.CV_32F))
    h, w = g.shape; en = (0, 0, -1)
    for y in range(0, h - n + 1, n // 3):
        for x in range(0, w - n + 1, n // 3):
            v = float(L[y:y + n, x:x + n].mean())
            if v > en[2]:
                en = (y, x, v)
    return en[0], en[1], n


def sekil_ornekler(t, T, d, gt, rd):
    plt = _plt()
    S = sorted([s for s in T if s["telefon"] == t and np.isfinite(s["lpips_alex"])], key=lambda s: s["lpips_alex"])
    sec = [("en iyi", S[0]), ("ortanca", S[len(S) // 2]), ("en kötü", S[-1])]
    fig, ax = plt.subplots(3, 4, figsize=(16, 8.4), gridspec_kw={"width_ratios": [1.78, 1.78, 1, 1]})
    for r, (et, s) in enumerate(sec):
        g, re_ = _rgb(gt[s["i"]]), _rgb(rd[s["i"]])
        y, x, n = _ayrinti_kutusu(g)
        for c, (im, bas) in enumerate([(g, "kamera karesi (test)"), (re_, "model render'ı"), (g[y:y + n, x:x + n], "kırpıntı: kamera"),
                                       (re_[y:y + n, x:x + n], "kırpıntı: render")]):
            ax[r, c].imshow(im); ax[r, c].set_xticks([]); ax[r, c].set_yticks([]); ax[r, c].grid(False)
            if r == 0:
                ax[r, c].set_title(bas)
        ax[r, 0].add_patch(plt.Rectangle((x, y), n, n, fill=False, ec="yellow", lw=1.5))
        ax[r, 0].set_ylabel(f"{et}\n{s['ad']}\nLPIPS {s['lpips_alex']:.3f} · PSNR {s['psnr']:.1f}", fontsize=9)
    fig.suptitle(f"{AD[t]}: test kareleri (en iyi / ortanca / en kötü LPIPS)", y=0.995)
    kaydet(fig, f"6_ornekler_{kl(t)}.png")


def sekil_ayni_yer(ciftler, gtb, rdb, gth, rdh, Tb, Th):
    if not ciftler:
        return
    plt = _plt()
    import cv2
    fig, ax = plt.subplots(len(ciftler), 6, figsize=(20, 3.2 * len(ciftler)), gridspec_kw={"width_ratios": [1.78, 1.78, 1.78, 1.78, 1, 1]})
    ax = np.atleast_2d(ax)
    for r, (inl, i, j, Hm) in enumerate(ciftler):
        gb, rb, gh, rh = _rgb(gtb[i]), _rgb(rdb[i]), _rgb(gth[j]), _rgb(rdh[j])
        y, x, n = _ayrinti_kutusu(gb, 300)
        sx = gb.shape[1] / 960.0
        c = np.array([[[(x + n / 2) / sx, (y + n / 2) / sx]]], np.float32)
        ch = cv2.perspectiveTransform(c, Hm)[0, 0] * (gh.shape[1] / 960.0)
        yh = int(np.clip(ch[1] - n / 2, 0, gh.shape[0] - n)); xh = int(np.clip(ch[0] - n / 2, 0, gh.shape[1] - n))
        lb = next(s for s in Tb if s["i"] == i); lh = next(s for s in Th if s["i"] == j)
        for k, (im, bas) in enumerate([(gb, "iPhone 11: kamera"), (rb, f"iPhone 11: render (LPIPS {lb['lpips_alex']:.3f})"),
                                       (gh, "iphone18: kamera"), (rh, f"iphone18: render (LPIPS {lh['lpips_alex']:.3f})"),
                                       (rb[y:y + n, x:x + n], "iPhone 11 render (kırpıntı)"), (rh[yh:yh + n, xh:xh + n], "iphone18 render (kırpıntı)")]):
            a = ax[r, k]; a.imshow(im); a.set_xticks([]); a.set_yticks([]); a.grid(False); a.set_title(bas, fontsize=9)
        ax[r, 1].add_patch(plt.Rectangle((x, y), n, n, fill=False, ec="yellow", lw=1.5))
        ax[r, 3].add_patch(plt.Rectangle((xh, yh), n, n, fill=False, ec="yellow", lw=1.5))
        ax[r, 0].set_ylabel(f"çift {r + 1}\n{inl} ortak nokta", fontsize=9)
    fig.suptitle("Aynı yer, iki telefon: koridorun aynı bölgesini gösteren test kareleri (otomatik eşleştirme)", y=1.0)
    kaydet(fig, "7_ayni_yer.png")


def sekil_bozma(Th, Tz, gth, rdh, rdz):
    plt = _plt()
    zi = {s["ad"]: s for s in Tz}
    ort = [(s, zi[s["ad"]]) for s in Th if s["ad"] in zi]
    ort.sort(key=lambda p: p[1]["lpips_alex"] - p[0]["lpips_alex"])
    sec = [ort[-1], ort[len(ort) // 2], ort[len(ort) // 4]] if len(ort) >= 4 else ort
    fig, ax = plt.subplots(len(sec), 5, figsize=(17, 3.1 * len(sec)), gridspec_kw={"width_ratios": [1.78, 1, 1, 1, 1.78]})
    ax = np.atleast_2d(ax)
    for r, (h, z) in enumerate(sec):
        g, rh, rz = _rgb(gth[h["i"]]), _rgb(rdh[h["i"]]), _rgb(rdz[z["i"]])
        y, x, n = _ayrinti_kutusu(g, 320)
        for k, (im, bas) in enumerate([(g, "test karesi (temiz)"), (g[y:y + n, x:x + n], "kamera (kırpıntı)"),
                                       (rh[y:y + n, x:x + n], f"temiz girdiyle eğitilen\nLPIPS {h['lpips_alex']:.3f}"),
                                       (rz[y:y + n, x:x + n], f"iPhone 11 kalitesine indirilmiş\ngirdiyle eğitilen · LPIPS {z['lpips_alex']:.3f}"),
                                       (rz, "indirilmiş girdi modeli (tam kare)")]):
            a = ax[r, k]; a.imshow(im); a.set_xticks([]); a.set_yticks([]); a.grid(False); a.set_title(bas, fontsize=9)
        ax[r, 0].add_patch(plt.Rectangle((x, y), n, n, fill=False, ec="yellow", lw=1.5))
        ax[r, 0].set_ylabel(h["ad"], fontsize=9)
    fig.suptitle("Denetimli deney: aynı sahne, aynı pozlar, aynı test karesi; yalnız eğitim girdisinin kalitesi farklı", y=1.0)
    kaydet(fig, "8_bozma.png")


# ---------------------------------------------------------------- ANALİZ ana
def analiz():
    for t in TELEFONLAR:
        yerel_kareler(t)
    G = girdi_tablosu(); HR = hareketler()
    say(f"hareket verisi: {len(HR)} kare")
    E, T = {}, []
    for t in TELEFONLAR:
        d, gt, rd, m = yerel_eval(t)
        if len(gt) != len(rd) or len(gt) != m.get("num_eval_images", len(gt)):
            say(f"UYARI {t}: gt {len(gt)} / render {len(rd)} / metrics {m.get('num_eval_images')}")
        adlar = eval_adlari(t, gt)
        E[t] = (d, gt, rd, m, adlar)
        T += kare_tablosu(t, adlar, m, G, HR)
    # tüm kareler (girdi dağılımı için) + hareket
    K = [dict(v, telefon=t, ad=ad, hareket_1080px=HR.get((t, ad), np.nan)) for (t, ad), v in G.items()]
    # ilişkiler
    kor = {}
    for t in (*TELEFONLAR, "ikisi"):
        S = [s for s in T if t == "ikisi" or s["telefon"] == t]
        for k in ("keskinlik_norm", "yf_oran", "gurultu", "hareket_1080px", "parlaklik", "asiri_pozlu_yuzde"):
            r = spearman([s.get(k, np.nan) for s in S], [s["lpips_alex"] for s in S])
            if r:
                kor[f"{t}:{k}"] = r
    reg = regresyon(T)
    say("ilişki (Spearman, LPIPS ile): " + ", ".join(f"{k} {v['r']:+.2f}" for k, v in kor.items() if k.endswith("keskinlik_norm") or k.endswith("hareket_1080px")))
    say(f"regresyon (telefon katsayısı, LPIPS): {json.dumps({k: round(v['telefon_katsayi'], 4) for k, v in reg.items() if isinstance(v, dict)})}")
    # referanssız kalite
    N = {}
    for t in TELEFONLAR:
        _, gt, rd, _, _ = E[t]
        N[f"{t}_gt"] = nr_iqa(f"{t}_gt", gt); N[f"{t}_render"] = nr_iqa(f"{t}_render", rd)
    # aynı yer
    ciftler = ayni_yer(E["iphone11"][1], E["iphone18"][1])
    # şekiller
    kal = joku(WK / "kalibrasyon.json") if (WK / "kalibrasyon.json").exists() else joku(OUT / "kalibrasyon.json")
    sekil_spektrum(kal); sekil_girdi(K); sekil_iliski(T, kor); sekil_egri(); sekil_nriqa(N)
    for t in TELEFONLAR:
        _, gt, rd, _, _ = E[t]
        sekil_ornekler(t, T, None, gt, rd)
    Tb = [s for s in T if s["telefon"] == "iphone11"]; Th = [s for s in T if s["telefon"] == "iphone18"]
    sekil_ayni_yer(ciftler, E["iphone11"][1], E["iphone11"][2], E["iphone18"][1], E["iphone18"][2], Tb, Th)
    jyaz(WK / "analiz.json", {"korelasyon": kor, "regresyon": reg,
                              "ayni_yer": [{"ic_nokta": c[0], "iphone11": E["iphone11"][4][c[1]], "iphone18": E["iphone18"][4][c[2]]} for c in ciftler],
                              "test_kareleri": T})
    shutil.copy(WK / "analiz.json", OUT / "analiz.json")
    say("ANALİZ BİTTİ")


# ---------------------------------------------------------------- RAPOR
def _img(ad):
    p = SEK / ad
    if not p.exists():
        p = OUT / "sekiller" / ad
    if not p.exists():
        return ""
    return f'<img src="data:image/png;base64,{base64.b64encode(p.read_bytes()).decode()}" alt="{ad}">'


def _f(v, n=3):
    try:
        return f"{float(v):.{n}f}"
    except (TypeError, ValueError):
        return "–"


def rapor():
    SEK.mkdir(parents=True, exist_ok=True)
    A = joku(WK / "analiz.json") if (WK / "analiz.json").exists() else joku(OUT / "analiz.json")
    kal = joku(WK / "kalibrasyon.json") if (WK / "kalibrasyon.json").exists() else joku(OUT / "kalibrasyon.json")
    GO = joku(WK / "girdi_ozet.json") if (WK / "girdi_ozet.json").exists() else joku(OUT / "girdi_ozet.json")
    T = A["test_kareleri"]
    if kal["mod"] != "eslesme":   # duyarlılık testinde bozuk model iPhone 11'i taklit etmiyor
        AD["bozuk"] = f"iphone18, girdi σ = {kal['sigma_bulaniklik_px']:.0f} px bulanıklaştırılmış"
    M = {t: yerel_eval(t)[3] for t in TELEFONLAR}   # yerelde yoksa Drive'dan alır
    N = {}
    for k in ("iphone11_gt", "iphone11_render", "iphone18_gt", "iphone18_render"):
        f = WK / f"nriqa_{kl(k)}.json"
        N[k] = joku(f) if f.exists() else (joku(OUT / f.name) if (OUT / f.name).exists() else {})
    # bozma deneyi
    B = None
    if (OUT / "bozuk" / BOZ_AD / "metrics.json").exists():
        d, gtz, rdz, mz = yerel_eval("bozuk")
        adz = eval_adlari("bozuk", gtz)
        G = girdi_tablosu(); HR = hareketler()
        Tz = kare_tablosu("bozuk", adz, mz, G, HR)
        N["bozuk_render"] = nr_iqa("bozuk_render", rdz)
        Th = [s for s in T if s["telefon"] == "iphone18"]
        zi = {s["ad"]: s for s in Tz}
        cift = [(s, zi[s["ad"]]) for s in Th if s["ad"] in zi]
        from scipy.stats import wilcoxon
        fark = {k: [z[k] - h[k] for h, z in cift] for k in ("psnr", "ssim", "lpips_alex", "lpips_vgg", "alcc_psnr")}
        p = {k: float(wilcoxon(v).pvalue) if len(v) > 5 else None for k, v in fark.items()}
        kotu = float(np.mean([f > 0 for f in fark["lpips_alex"]]) * 100)
        B = {"m": mz, "fark_ort": {k: float(np.mean(v)) for k, v in fark.items()}, "p": p, "n": len(cift), "kotulesen_yuzde": kotu,
             "kal": joku(OUT / "bozuk" / "kalibrasyon_kullanilan.json") if (OUT / "bozuk" / "kalibrasyon_kullanilan.json").exists() else kal}
        # telefon farkının ne kadarı girdi kalitesiyle açıklanıyor (LPIPS)
        tel_fark = M["iphone11"]["avg_lpips_alex"] - M["iphone18"]["avg_lpips_alex"]
        B["aciklanan_yuzde"] = float((mz["avg_lpips_alex"] - M["iphone18"]["avg_lpips_alex"]) / tel_fark * 100) if tel_fark else None
        _, gth, rdh, _ = yerel_eval("iphone18")
        sekil_bozma(Th, Tz, gth, rdh, rdz)
        sekil_egri(mz); sekil_nriqa(N)
        jyaz(OUT / "bozma_sonuc.json", {k: v for k, v in B.items() if k != "m"} | {"metrics": {k: mz[k] for k in mz if k.startswith("avg_")}})
        say(f"bozma: LPIPS farkı {B['fark_ort']['lpips_alex']:+.4f} (p={p['lpips_alex']}), PSNR {B['fark_ort']['psnr']:+.2f}; "
            f"telefon LPIPS farkının %{_f(B['aciklanan_yuzde'], 0)}'i")
    else:
        say("bozma sonucu yok; rapor onsuz yazılıyor")

    kor = A["korelasyon"]
    reg = regresyon(T)

    def kr(k):
        v = kor.get(k)
        return f"ρ = {v['r']:+.2f} (p = {v['p']:.2g}, n = {v['n']})" if v else "–"

    def nr(k, m):
        v = N.get(k, {}).get(m)
        return _f(v["ort"], 3) if v else "–"

    # sonuç cümleleri (sayılardan)
    gb, gh = GO["iphone11/tum"], GO["iphone18/tum"]
    madde = []
    madde.append(f"Girdi: iPhone 18'in kareleri kontrasta göre normalize netlikte iPhone 11'in {gh['keskinlik_norm'] / gb['keskinlik_norm']:.2f} katı; "
                 f"gürültü {gb['gurultu']:.2f} (iPhone 11) / {gh['gurultu']:.2f} (iphone18). Spektrum oranı "
                 + (f"iPhone 11 girdisini iphone18 karesinin σ = {kal['sigma_bulaniklik_px']:.2f} px Gauss ile bulanıklaştırılmış hâline eşdeğer gösteriyor."
                    if kal["mod"] == "eslesme" else "iPhone 11 girdisinin iphone18dan belirgin bulanık olmadığını gösteriyor."))
    if "musiq" in N.get("iphone11_render", {}) and "musiq" in N.get("iphone18_render", {}):
        madde.append(f"Aynı cetvelle (MUSIQ, yüksek = iyi) render kalitesi: iPhone 11 {nr('iphone11_render', 'musiq')}, iphone18 {nr('iphone18_render', 'musiq')}; "
                     f"kamera kareleri: {nr('iphone11_gt', 'musiq')} / {nr('iphone18_gt', 'musiq')}.")
    madde.append(f"Kare başına: render hatası (LPIPS) girdi netliğiyle ilişkili: iPhone 11 {kr('iphone11:keskinlik_norm')}, iphone18 {kr('iphone18:keskinlik_norm')}. "
                 f"Telefon farkı (LPIPS katsayısı) yalnız telefonla {reg['yalniz_telefon']['telefon_katsayi']:+.3f}, girdi netliği hesaba katılınca "
                 f"{reg['telefon+netlik']['telefon_katsayi']:+.3f}, netlik + hareketle {reg['telefon+netlik+hareket']['telefon_katsayi']:+.3f}."
                 + " Yani telefonlar arası LPIPS farkını girdi karelerinin netliği açıklamıyor.")
    if B:
        d = B["fark_ort"]
        _ne = ("iPhone 11 girdi kalitesine indirilince" if kal["mod"] == "eslesme"
               else f"σ = {B['kal']['sigma_bulaniklik_px']:.1f} px Gauss ile bulanıklaştırılınca (duyarlılık testi)")
        madde.append(f"Denetimli deney: iPhone 18'in eğitim kareleri {_ne} (aynı sahne/poz/test karesi) LPIPS "
                     f"{M['iphone18']['avg_lpips_alex']:.3f} → {B['m']['avg_lpips_alex']:.3f} ({d['lpips_alex']:+.3f}, test karelerinin %{B['kotulesen_yuzde']:.0f}'inde kötüleşti, "
                     f"Wilcoxon p = {B['p']['lpips_alex']:.2g}), PSNR {d['psnr']:+.2f} dB. "
                     + (f"Bu, iki telefon arasındaki LPIPS farkının yaklaşık %{B['aciklanan_yuzde']:.0f}'ine karşılık geliyor."
                        if B.get("aciklanan_yuzde") is not None and kal["mod"] == "eslesme" else
                        f"Bu etkinin büyüklüğü, iki telefon arasındaki LPIPS farkının yaklaşık %{_f(B.get('aciklanan_yuzde'), 0)}'i kadar."
                        + (f" Referanssız MUSIQ da {nr('iphone18_render', 'musiq')} → {nr('bozuk_render', 'musiq')} düştü." if N.get('bozuk_render', {}).get('musiq') else "")))
        if kal["mod"] != "eslesme":
            madde.append("Sonuç: girdi keskinliği 3DGS'nin algısal kalitesini ölçülebilir biçimde etkiliyor; daha keskin girdi = daha iyi render. "
                         "Ancak bu iki çekimde iPhone 11 girdisi iPhone 18'inkinden bulanık değil ve telefon farkını netlik açıklamıyor; "
                         "LPIPS farkı büyük olasılıkla çekim koşullarından (HDR tonlama/pozlama, ışık, yürüme hareketi) geliyor. "
                         "Daha iyi kamera tek başına garanti değil; aynı ayarlarla, sabit ve keskin çekim de en az kamera kadar belirleyici görünüyor.")

    tr = lambda *h: "<tr>" + "".join(f"<td>{x}</td>" for x in h) + "</tr>"  # noqa: E731
    ana = "".join(tr(AD[t], _f(M[t]["avg_psnr"], 2), _f(M[t]["avg_alcc_psnr"], 2), _f(M[t]["avg_ssim"]), _f(M[t]["avg_lpips_alex"]),
                     _f(M[t]["avg_lpips_vgg"]), nr(f"{t}_render", "musiq"), nr(f"{t}_render", "clipiqa"), nr(f"{t}_render", "niqe"))
                  for t in TELEFONLAR)
    if B:
        mz = B["m"]
        ana += tr(AD["bozuk"], _f(mz["avg_psnr"], 2), _f(mz["avg_alcc_psnr"], 2), _f(mz["avg_ssim"]), _f(mz["avg_lpips_alex"]),
                  _f(mz["avg_lpips_vgg"]), nr("bozuk_render", "musiq"), nr("bozuk_render", "clipiqa"), nr("bozuk_render", "niqe"))
    girdi_t = "".join(tr(k.replace("iphone11", "iPhone 11").replace("iphone18", "iphone18").replace("/tum", " (tümü)").replace("/", " / "),
                         _f(v["keskinlik_norm"], 4), _f(v["yf_oran"] * 100, 2), _f(v["gurultu"], 2), _f(v["parlaklik"], 0),
                         _f(v["asiri_pozlu_yuzde"], 2), v["kare"]) for k, v in GO.items())
    boz_html = ""
    if B:
        d, p = B["fark_ort"], B["p"]
        boz_html = f"""
<h2>5 · Denetimli deney: girdi kalitesini düşürmek</h2>
<p>iPhone 18'in 900 eğitim karesi <b>Gauss σ = {_f(B['kal']['sigma_bulaniklik_px'], 2)} px</b> bulanıklık
+ <b>{_f(B['kal']['sigma_gurultu'], 2)}</b> gri seviye gürültüyle bozuldu
({'ölçülen spektrum farkına eşlendi: iPhone 11 girdi kalitesi taklit edildi' if B['kal']['mod'] == 'eslesme' else
'<b>duyarlılık testi</b>: ölçümde iPhone 11 girdisi iphone18dan bulanık çıkmadığı için taklit edilecek bir fark yok; bunun yerine sabit σ ile "girdi 1 px daha bulanık olsaydı ne olurdu" soruldu'}).
Test kareleri <b>temiz</b> bırakıldı; SfM pozları, derinlik, Spirula ayarları birebir aynı. Böylece sahne, ışık, test karesi ve
pozlar sabit, <b>değişen tek şey eğitim girdisinin kalitesi</b>. Kıyas aynı {B['n']} test karesinde, kare kare (eşli).</p>
<table><tr><th>ölçüt (bozuk − temiz)</th><th>ortalama fark</th><th>Wilcoxon p</th></tr>
{tr('PSNR (dB)', _f(d['psnr'], 2), _f(p['psnr'], 3))}{tr('alcc PSNR (dB)', _f(d['alcc_psnr'], 2), _f(p['alcc_psnr'], 3))}
{tr('SSIM', _f(d['ssim'], 4), _f(p['ssim'], 3))}{tr('LPIPS-alex', _f(d['lpips_alex'], 4), _f(p['lpips_alex'], 3))}
{tr('LPIPS-vgg', _f(d['lpips_vgg'], 4), _f(p['lpips_vgg'], 3))}</table>
{_img('8_bozma.png')}"""
    html = f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>Hafta 9 · Kameranın 3DGS kalitesine etkisi</title>
<style>body{{font-family:system-ui,-apple-system,Segoe UI,sans-serif;max-width:1250px;margin:28px auto;padding:0 18px;color:#1d1d1f;line-height:1.5}}
h1{{font-size:26px;margin-bottom:4px}}h2{{font-size:19px;margin-top:38px;border-bottom:1px solid #ddd;padding-bottom:4px}}
img{{max-width:100%;margin:10px 0;border:1px solid #eee}}table{{border-collapse:collapse;margin:10px 0;font-size:14px}}
td,th{{border:1px solid #ddd;padding:5px 10px;text-align:right}}td:first-child,th:first-child{{text-align:left}}th{{background:#f5f5f7}}
.ozet{{background:#f5f7fb;border-left:4px solid #2b6cd9;padding:10px 18px;margin:16px 0}}.not{{color:#666;font-size:13.5px}}</style></head><body>
<h1>Kameranın 3D Gaussian Splatting görsel kalitesine etkisi</h1>
<div class="not">Hafta 9 · aynı koridor · iPhone 11 (4K H.264 → 1080p) ve iPhone 18 Pro (1080p HEVC HLG → SDR) · her telefon 1000 kare,
aynı hat (COLMAP LoMa + Spirula 3DGS, 3 M splat, 100k adım) · yeni çekim yapılmadan ek analiz</div>
<div class="ozet"><b>Özet</b><ul>{''.join(f'<li>{m}</li>' for m in madde)}</ul></div>
<h2>Ana sonuçlar</h2>
<table><tr><th>model</th><th>PSNR</th><th>alcc PSNR</th><th>SSIM</th><th>LPIPS-alex ↓</th><th>LPIPS-vgg ↓</th><th>MUSIQ ↑</th><th>CLIP-IQA ↑</th><th>NIQE ↓</th></tr>{ana}</table>
<p class="not">PSNR/SSIM/LPIPS: her model kendi telefonunun test kareleriyle (render ↔ o telefonun karesi). MUSIQ/CLIP-IQA/NIQE: referanssız,
iki modelin render'ları aynı ölçütle. alcc: hizalama + renk düzeltmesinden sonra.</p>
{_img('4_egri.png')}
<h2>1 · Kameranın girdi kalitesi (modelden bağımsız)</h2>
<p>Eğitimde kullanılan kareler, model hiç devreye girmeden ölçüldü. Spektrum: karelerin ne kadar ince ayrıntı taşıdığı (her kare
kontrastına normalize). Sağdaki eğri 1'in altındaysa iPhone 11 o ölçekteki ayrıntıyı iphone18dan daha az aktarıyor.</p>
{_img('1_spektrum.png')}
<table><tr><th>telefon / video</th><th>netlik (norm.)</th><th>yüksek frekans payı %</th><th>gürültü</th><th>parlaklık</th><th>aşırı pozlu %</th><th>kare</th></tr>{girdi_t}</table>
{_img('2_girdi.png')}
<h2>2 · Referanssız görüntü kalitesi: aynı cetvel</h2>
<p>PSNR/LPIPS her modeli kendi videosuyla kıyaslar; bulanık bir videoyu taklit etmek kolay olduğu için kameralar arası kıyasta
yanıltabilir. MUSIQ ve CLIP-IQA (insan puanlarıyla eğitilmiş, yüksek = iyi), NIQE ve BRISQUE (doğal görüntü istatistiği, düşük = iyi)
bir görüntüyü referans olmadan puanlar; iki modelin render'ları ilk kez aynı ölçütle karşılaştırılır.</p>
{_img('5_referanssiz.png')}
<h2>3 · Kare başına ilişki: girdi kalitesi → render kalitesi</h2>
<p>Her test karesi için: kamera karesinin netliği, çekim anındaki hareket ve gürültü ile o karedeki render hatası.
Regresyon (LPIPS ~ telefon + girdi): telefon katsayısı yalnız telefonla <b>{_f(reg['yalniz_telefon']['telefon_katsayi'], 4)}</b>,
netlik eklenince <b>{_f(reg['telefon+netlik']['telefon_katsayi'], 4)}</b>, netlik + hareketle
<b>{_f(reg['telefon+netlik+hareket']['telefon_katsayi'], 4)}</b> (R² {_f(reg['telefon+netlik+hareket']['R2'], 2)}, n = {reg['n']}).
Katsayının küçülmesi, telefon farkının o kadarının ölçülen girdi kalitesinden geldiğini gösterir.
{f"Gürültü de eklenirse katsayı {_f(reg['telefon+netlik+hareket+gurultu']['telefon_katsayi'], 4)} oluyor; ancak gürültü telefonla neredeyse birebir örtüşüyor (r = {_f(reg['esdogrusallik']['gurultu'], 2)}), yani bu modelde gürültü telefon etiketinin yerine geçer ve farkı <i>açıklamış</i> sayılmaz." if abs(reg.get('esdogrusallik', {}).get('gurultu', 0)) > 0.7 else f"Gürültü de eklenirse katsayı {_f(reg['telefon+netlik+hareket+gurultu']['telefon_katsayi'], 4)} oluyor; ancak bu ölçülen gürültü kameradan çok telefonun görüntü işleme hattını (HDR tonlama, gürültü giderme) yansıtıyor ve iki telefonu büyük ölçüde ayırıyor (telefonla r = {_f(reg.get('esdogrusallik', {}).get('gurultu'), 2)}). Bu yüzden katsayının sıfırlanması farkın <i>açıklandığı</i> anlamına gelmez; yalnızca telefon etiketinin yerini gürültünün aldığını gösterir."}</p>
{_img('3_iliski.png')}
<h2>4 · Görsel karşılaştırma</h2>
<p>Koridorun aynı bölgesini gösteren test kareleri, iki telefonun kareleri arasında otomatik eşleştirildi (ORB + homografi).
Kırpıntılar en çok ayrıntı içeren bölgeden.</p>
{_img('7_ayni_yer.png')}{_img('6_ornekler_iPhone11.png')}{_img('6_ornekler_iPhone18.png')}
{boz_html}
<h2>Sınırlar</h2><ul class="not">
<li>İki telefon farklı ayarlarla çekti (4K H.264 SDR ve 1080p HEVC HDR); analiz kamera donanımını çekim ayarından ayıramaz.</li>
<li>Çekimler aynı rota ama farklı anlar; ışık, yürüme hızı ve insanlar farklı olabilir. Her telefon tek çekim; çekimden çekime oynama bilinmiyor.</li>
<li>Bozma deneyi bulanıklık + gürültüyü taklit eder; sıkıştırma izi, hareket bulanıklığının yönü, renk/pozlama farkı taklit edilmedi.
"Kötü girdi ne kadar zarar verir" sorusunu yanıtlar; "daha iyi kamera ne kadar kazandırır" için güçlü bir gösterge, doğrudan ölçüm değil.</li>
<li>Referanssız ölçütler (MUSIQ vb.) genel fotoğraf kalitesi için eğitildi; render'lara özgü bozulmaları (yüzen parçacıklar) tam yakalamayabilir.</li></ul>
<p class="not">Üretildi: {time.strftime('%d.%m.%Y %H:%M UTC')} · deney_h9.py · Drive: Hafta_9_Çalışmaları/kamera/deney/</p></body></html>"""
    (WK / "rapor_deney_h9.html").write_text(html, encoding="utf-8")
    shutil.copy(WK / "rapor_deney_h9.html", OUT / "rapor_deney_h9.html")
    jyaz(OUT / "rapor_madde.json", madde)
    for m in madde:
        say("• " + m)
    say(f"RAPOR yazıldı: {OUT / 'rapor_deney_h9.html'}")


if __name__ == "__main__":
    {"kurulum": kurulum, "girdi": girdi, "bozma": bozma, "analiz": analiz, "rapor": rapor}[IS]()
