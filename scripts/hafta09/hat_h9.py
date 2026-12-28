"""Hafta 9 · Kamera karşılaştırması: aynı koridor, iki telefon, aynı hat ve aynı eğitim ayarları.

Soru: 3DGS kalitesini sınırlayan şey veri (kamera) mi? iPhone 18 Pro ile iPhone 11
aynı gimbal ve aynı rotayla çekildi. İki veri kümesi burada birebir aynı yöntemle işlenir; fark yalnız
kameradan gelmeli.

Kullanım (Colab L4; defter Drive "Hafta_9_Çalışmaları/Hafta9_Kamera.ipynb"):
  python3 hat_h9.py denetim           videoları listeler; telefon/açı eşlemesi, çözünürlük, fps, HDR (yükleme bitti mi?)
  python3 hat_h9.py hazirla           video analizi + insan tespiti + kare seçimi + kare çıkarma (iki telefon birlikte)
  python3 hat_h9.py tel <iphone11|iphone18>    SfM + eğitim verisi + derinlik + Spirula eğitimi (iki süreç paralel çalışır;
                                      GPU işleri kilitle sırayla yapılır, CPU'daki mapper'lar aynı anda koşabilir)
  python3 hat_h9.py egri <iphone11|iphone18>   ara kontrol noktalarını (10k, 20k, ... 100k) Spirula'nın kendi test
                                      değerlendirmesiyle ölçer (uzun eğitim modeli kötüleştiriyor mu?)
  python3 hat_h9.py ozet              iki telefonun sonuçlarını tek tabloda toplar

Yöntem (hafta 8 koridor hattı; her iki telefona aynen uygulanır)
  1. Telefon / açı eşlemesi: videonun Apple meta verisindeki model ("iPhone 11" = iphone11, diğeri = iphone18); her telefonun
     videoları çekim saatine göre sıralanır: 1. = düz tarama (duz), 2. = sağa 45° (sag45). ayar_h9.json "videolar"
     ile elle de verilebilir.
  2. Video analizi (her kare): keskinlik (Laplace varyansı), hareket (optik akış, 4K px/kare), parlaklık.
  3. Elenen anlar:
       - insanlar: saniyede 3 kare YOLO (kişi sınıfı) ile taranır; insan görülen anın ±0,6 sn'si kullanılmaz,
       - duruşlar: hareketin uzun süre (>= 1 sn) neredeyse sıfır olduğu bölümler kullanılmaz.
  4. Ortak kare sayısı: N = kare_sn x (iki telefonun kullanılabilir hareketli sürelerinin ortalaması); iki telefon
     AYNI sayıda kare alır. Telefon içinde videolara hareketli süreleriyle orantılı dağıtılır.
  5. Kare seçimi: kullanılabilir hareket birikimine göre N eşit kutu; her kutudan eşik (15 px/kare @30 fps) altındaki
     en keskin kare. Her videoda her 10. kare test karesi (`_eval`).
  6. Renk: HDR (HLG/PQ) video aynı ffmpeg zscale + mobius ton eşlemesiyle SDR BT.709'a çevrilir; SDR video dokunulmaz.
  7. Boyut: SfM için kısa kenar 1080, eğitim için kısa kenar 1440 (lanczos) - hafta 8 ile aynı.
  8. SfM: COLMAP 4.2.1 LoMa-B, video başına bir kamera (OPENCV), sequential + döngü tespiti (telefona özel sözlük
     ağacı), incremental mapper. Kayıtlı kare %90'ın altındaysa ek sözlük ağacı eşleştirmesi + ikinci mapper.
  9. Spirula: hafta 8 bayrakları + sabit örnekleme tohumu; cap 3 M, 100k adım; her 10k adımda tam kontrol noktası
     saklanır (uzunluk sorusu için). Değerlendirme: her telefonun kendi `_eval` kareleri (PSNR/SSIM/LPIPS, al/alcc).
Yedek: her aşama Drive "Hafta_9_Çalışmaları/kamera/<iş>/" altına yazılır; çalışma zamanı düşerse defter yeniden
çalıştırılınca bitmiş aşamalar atlanır, eğitim son kontrol noktasından sürer.
"""
import csv
import fcntl
import json
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import unicodedata
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------- yollar ve ayarlar
MY = Path("/content/drive/MyDrive")


def _h9():
    """Drive FUSE adları ayrışık Unicode (NFD) verebilir: 'Ç' = 'C' + birleşik çengel. Karşılaştırma NFC ile yapılır."""
    aday = [p for p in sorted(MY.iterdir()) if p.is_dir() and re.match(r"hafta[ _]*9[ _]", unicodedata.normalize("NFC", p.name).lower())]
    if aday:
        return aday[0]
    raise SystemExit("Drive'da Hafta 9 klasörü bulunamadı; MyDrive'daki Hafta klasörleri: "
                     + str(sorted(p.name for p in MY.iterdir() if "afta" in p.name.lower())))


H9 = _h9()
BT = H9 / "betikler"
DRV = H9 / "kamera"
ROOT = Path("/content/h9w")
COLMAP = "/content/colmap/bin/colmap"
PROG = "/content/h9/bin/spirula"
CUDA = "/usr/local/cuda-12.8"
SEED = ["--default_random_seed", "1"]
TELEFONLAR = ("iphone11", "iphone18")
KLASOR = {"iphone11": "iPhone11", "iphone18": "iPhone18"}   # iç anahtar -> Drive'daki klasör/dosya adı


def kl(t):
    """Drive adı: iphone11 -> iPhone11, iphone18 -> iPhone18 (iphone11_gt -> iPhone11_gt); diğer adlar aynen kalır."""
    bas, alt, son = str(t).partition("_")
    return KLASOR.get(bas, bas) + alt + son
VIDEO_UZANTI = {".mov", ".mp4", ".m4v"}
EGITIM = ["--quality", "ultra", "--calib-correction", "accurate", "--calib-warp-parallax", "1",
          "--floater-suppression", "moderate", "--primitive", "mip", "--view-sampling", "deficit",
          "--depth-supervision-weight", "0.02", "--eval-mode", "filename", "--eval-lpips", "1",
          "--save-eval-images", "1", "--disable-viewer", "1", "--sampling-seed", "1"]
VARSAYILAN = {
    "beklenen_video": 4,      # yükleme bitmeden başlamasın: tam bu sayıda video olmalı (0 = denetleme)
    "videolar": {},           # elle eşleme: {"IMG_9001.MOV": {"telefon": "iphone11", "aci": "duz"}, ...}
    "kare_sn": 3.0,           # kullanılabilir hareketli sürenin saniyesi başına kare (hafta 8 koridor: 2,7)
    "kare_min": 200, "kare_max": 1500,   # telefon başına toplam kare sınırları
    "test_adim": 10,
    "insan_guven": 0.35, "insan_pay_sn": 0.6, "insan_fps": 3, "yolo": "yolo11l.pt", "yolo_boy": 1280,
    "durma_esik": 0.15, "durma_sn": 1.0,
    "sfm_kisa": 1080, "egitim_kisa": 1440,
    "cap": 3000000, "adim": 100000, "kayit_adim": 10000,
    "egri": True,             # ara kontrol noktalarını tam (sürdürülebilir) sakla ve sonunda ölç
    "kapat": True,            # her şey bitince Drive boşaltılıp çalışma zamanı kapatılsın
}

# Bunlardan biri değişirse kareler yeniden seçilir/çıkarılır ve telefon hatları baştan koşar
HAZIRLIK_AYARI = ("kare_sn", "kare_min", "kare_max", "test_adim", "insan_guven", "insan_pay_sn", "insan_fps", "yolo",
                  "yolo_boy", "durma_esik", "durma_sn", "sfm_kisa", "egitim_kisa")

IS = sys.argv[1] if len(sys.argv) > 1 else "denetim"
TEL = sys.argv[2] if len(sys.argv) > 2 else None
assert IS in ("denetim", "hazirla", "tel", "egri", "ozet"), IS
if IS in ("tel", "egri"):
    assert TEL in TELEFONLAR, TEL
KIM = TEL if IS in ("tel", "egri") else IS
W = ROOT / (TEL or IS)
LOGS = ROOT / KIM / ("logs_egri" if IS == "egri" else "logs")
DLOGS = DRV / kl(KIM) / ("logs_egri" if IS == "egri" else "logs")
T0 = time.time()
TEPE = {"vram": 0, "ram": 0}
for _d in (LOGS, DLOGS):
    _d.mkdir(parents=True, exist_ok=True)


def say(m):
    s = f"[{time.strftime('%d.%m %H:%M:%S')} UTC +{(time.time() - T0) / 60:6.1f} dk] {m}"
    print(s, flush=True)
    with open(LOGS / "hat.log", "a", encoding="utf-8") as f:
        f.write(s + "\n")


def sh(c):
    r = subprocess.run(c, shell=True, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


def rsync(src, dst, *ek):
    Path(dst).mkdir(parents=True, exist_ok=True)
    return subprocess.run(["rsync", "-a", *ek, f"{src}/", f"{dst}/"], check=False).returncode


def drive_gunluk():
    rsync(LOGS, DLOGS)


def ayar():
    a = dict(VARSAYILAN)
    f = BT / "ayar_h9.json"
    if f.exists():
        try:
            a.update(json.loads(f.read_text(encoding="utf-8")))
        except Exception as e:  # noqa: BLE001
            say(f"UYARI ayar_h9.json okunamadı ({e}); varsayılanlar kullanılıyor")
    return a


A = ayar()
OZET_P = LOGS / "ozet.json"
OZET = json.loads(OZET_P.read_text()) if OZET_P.exists() else {}


def ozet(k, v):
    OZET[k] = v
    OZET_P.write_text(json.dumps(OZET, indent=1, ensure_ascii=False))


def bitir(durum):
    say(f"İŞ {KIM} {durum} (toplam {(time.time() - T0) / 60:.1f} dk)")
    (LOGS / "durum.json").write_text(json.dumps({"durum": durum, "dk": round((time.time() - T0) / 60, 1),
                                                 "utc": time.strftime("%F %T")}))
    drive_gunluk()
    sys.exit(0 if durum == "TAMAM" else 1)


def izleyici(yedek=None):
    """5 sn'de bir tepe VRAM/RAM; 2 dk'da bir günlükler Drive'a; 10 dk'da bir yedek() (eğitim kontrol noktaları)."""
    n = 0
    while True:
        time.sleep(5)
        n += 1
        try:
            TEPE["vram"] = max(TEPE["vram"], int(sh("nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits").split()[0]))
            TEPE["ram"] = max(TEPE["ram"], int(sh("free -m | awk 'NR==2{print $3}'")))
        except Exception:  # noqa: BLE001
            pass
        if n % 24 == 0:
            drive_gunluk()
        if yedek and n % 120 == 0:
            try:
                yedek()
            except Exception as e:  # noqa: BLE001
                say(f"UYARI yedekleme: {e}")


def colmap_env():
    env = dict(os.environ)
    import site
    libs = []
    for sp in site.getsitepackages():
        nv = Path(sp) / "nvidia"
        if nv.is_dir():
            libs += [str(d / "lib") for d in sorted(nv.iterdir()) if (d / "lib").is_dir()]
    libs += ["/content/colmap/lib", f"{CUDA}/lib64"]
    env["LD_LIBRARY_PATH"] = ":".join(libs + [env.get("LD_LIBRARY_PATH", "")])
    return env


CENV = colmap_env()
SENV = {**os.environ, "XDG_RUNTIME_DIR": "/tmp"}


def kos(ad, cmd, env=None, bitis=None, kritik=True, kanit=None, cwd=None):
    """Bir aşamayı çalıştırır (süre, tepe VRAM/RAM kaydedilir). Biten aşama atlanır; `kanit` dosyası yoksa yeniden koşar."""
    isaret = LOGS / f"{ad}.bitti"
    if isaret.exists():
        if kanit is None or Path(kanit).exists():
            say(f"{ad}: daha önce bitti, atlandı")
            return json.loads(isaret.read_text())
        say(f"{ad}: işaret var ama {kanit} yok, yeniden koşuluyor")
        isaret.unlink()
    say(f"{ad} başladı: {' '.join(map(str, cmd))[:400]}")
    t = time.time(); lg = LOGS / f"{ad}.log"; dur = False; son = time.time(); TEPE.update(vram=0, ram=0)
    with open(lg, "a") as f:
        p = subprocess.Popen(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, cwd=cwd or W, env=env or SENV)
        while p.poll() is None:
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                if bitis and not dur and Path(bitis).exists():
                    time.sleep(30); p.send_signal(signal.SIGINT); dur = True
                    say(f"  {ad}: {Path(bitis).name} yazıldı, süreç durduruldu")
                    try:
                        p.wait(timeout=120)
                    except subprocess.TimeoutExpired:
                        p.kill()
                elif time.time() - son > 600:
                    son = time.time()
                    k = sh(f"tail -c 800 '{lg}' | tr '\\r' '\\n' | grep -v '^$' | tail -1")
                    say(f"  {ad} sürüyor ({(time.time() - t) / 60:.0f} dk) | tepe VRAM {TEPE['vram']} MiB, RAM {TEPE['ram']} MiB | {k[-220:]}")
    sonuc = {"dk": round((time.time() - t) / 60, 1), "rc": p.returncode, "tepe_vram_mib": TEPE["vram"], "tepe_ram_mib": TEPE["ram"]}
    say(f"{ad} bitti: {json.dumps(sonuc)}")
    if p.returncode != 0 and not dur:
        say("HATA son satırlar:\n" + sh(f"tail -n 30 '{lg}'"))
        if kritik:
            bitir("HATA")
        return None
    isaret.write_text(json.dumps(sonuc)); drive_gunluk()
    return sonuc


def colmap(ad, *args, kritik=True, kanit=None):
    return kos(ad, [COLMAP, *args], env=CENV, kritik=kritik, kanit=kanit)


@contextmanager
def gpu(ad):
    """GPU'yu kullanan aşamalar (LoMa, Spirula) iki telefon süreci arasında sırayla çalışsın."""
    ROOT.mkdir(parents=True, exist_ok=True)
    f = open(ROOT / "gpu.lock", "w"); t = time.time()
    fcntl.flock(f, fcntl.LOCK_EX)
    if time.time() - t > 60:
        say(f"{ad}: GPU için {(time.time() - t) / 60:.0f} dk beklendi")
    try:
        yield
    finally:
        fcntl.flock(f, fcntl.LOCK_UN); f.close()


@contextmanager
def islemci(ad):
    """Incremental mapper yalnız CPU kullanır ve iki mapper aynı anda koşunca ikisi de yarı hızda kalır (08.12 gecesi:
    6,5 sa sonra ikisi de bitmemişti). Mapper'lar TELEFONLAR sırasıyla tek tek koşar: önce 'iphone11'. Öndeki telefonun
    mapper'ı biterken o telefon GPU'da eğitime geçer, sıradaki telefonun mapper'ı aynı anda CPU'da koşar."""
    ROOT.mkdir(parents=True, exist_ok=True)
    t = time.time()
    for onceki in TELEFONLAR[:TELEFONLAR.index(TEL)]:
        bayrak = ROOT / f"islemci_{onceki}.bitti"
        if not bayrak.exists():
            say(f"{ad}: '{onceki}' telefonunun mapper'ı bekleniyor (CPU sırası)")
        while not bayrak.exists():
            # öndeki süreç hiç yoksa ya da öldüyse bekleme
            if not sh(f"pgrep -f '[h]at_h9.py tel {onceki}'"):   # [h]: pgrep'i çağıran kabuğun kendisi eşleşmesin
                say(f"{ad}: '{onceki}' süreci çalışmıyor; beklemeden devam")
                break
            time.sleep(30)
    f = open(ROOT / "islemci.lock", "w")
    fcntl.flock(f, fcntl.LOCK_EX)
    if time.time() - t > 60:
        say(f"{ad}: CPU sırası için {(time.time() - t) / 60:.0f} dk beklendi")
    try:
        yield
    finally:
        (ROOT / f"islemci_{TEL}.bitti").write_text(time.strftime("%F %T"))
        fcntl.flock(f, fcntl.LOCK_UN); f.close()


# ---------------------------------------------------------------- video bilgisi ve eşleme
def videolar():
    return sorted(p for p in H9.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_UZANTI)


def probe(v):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(v)],
                                  capture_output=True, text=True).stdout or "{}")
    vs = [s for s in j.get("streams", []) if s.get("codec_type") == "video"]
    if not vs:
        return {"dosya": v.name, "hata": "video akışı yok / okunamadı"}
    vs = vs[0]
    tg = {k.lower(): val for k, val in j.get("format", {}).get("tags", {}).items()}
    tg.update({k.lower(): val for k, val in vs.get("tags", {}).items() if k.lower() not in tg})
    rot = 0
    for sd in vs.get("side_data_list", []):
        if "rotation" in sd:
            rot = int(round(float(sd["rotation"])))
    if not rot and "rotate" in tg:
        rot = int(tg["rotate"])
    w, h = int(vs["width"]), int(vs["height"])
    dw, dh = (h, w) if abs(rot) % 180 == 90 else (w, h)
    a, b = vs.get("avg_frame_rate", "0/1").split("/")
    fps = float(a) / float(b) if float(b) else 0.0
    trc = vs.get("color_transfer", "")
    return {"dosya": v.name, "gb": round(v.stat().st_size / 1e9, 3), "model": (tg.get("com.apple.quicktime.model") or "").strip(),
            "yazilim": tg.get("com.apple.quicktime.software", ""),
            "tarih": tg.get("com.apple.quicktime.creationdate") or tg.get("creation_time", ""),
            "sure_sn": round(float(j["format"].get("duration", 0)), 2), "fps": round(fps, 3),
            "nb_frames": int(vs.get("nb_frames", 0) or 0), "en": dw, "boy": dh, "donus": rot,
            "codec": vs.get("codec_name"), "profil": vs.get("profile"), "pix_fmt": vs.get("pix_fmt"),
            "renk_trc": trc, "renk_prim": vs.get("color_primaries", ""), "renk_mat": vs.get("color_space", ""),
            "renk_aralik": vs.get("color_range", ""), "mbps": round(int(vs.get("bit_rate", 0) or 0) / 1e6, 1),
            "hdr": trc in ("arib-std-b67", "smpte2084"),
            "dolby_vision": any("DOVI" in sd.get("side_data_type", "") for sd in vs.get("side_data_list", []))}


def _zaman(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:  # noqa: BLE001
        return None


def eslestir(bilgi):
    """Her videoya telefon ve klasör (duz / sag45 / v1..) atar. Hata varsa açıklamayla SystemExit."""
    el = A.get("videolar") or {}
    tel = {}
    for b in bilgi:
        if b["dosya"] in el:
            tel[b["dosya"]] = el[b["dosya"]]["telefon"]
        elif not b.get("model"):
            raise SystemExit(f"{b['dosya']}: telefon modeli meta veride yok; ayar_h9.json 'videolar' ile eşleyin")
        else:
            tel[b["dosya"]] = "iphone11" if re.fullmatch(r"iPhone 11", b["model"]) else "iphone18"
    out = {}
    for t in TELEFONLAR:
        bs = [b for b in bilgi if tel[b["dosya"]] == t]
        if not bs:
            raise SystemExit(f"'{t}' telefonuna ait video yok (modeller: {sorted(set(b.get('model') for b in bilgi))})")
        bs.sort(key=lambda b: (_zaman(b.get("tarih", "")) or 0, b["dosya"]))
        adlar = ["duz", "sag45"] if len(bs) == 2 else [f"v{i + 1}" for i in range(len(bs))]
        for b, ad in zip(bs, adlar):
            if b["dosya"] in el and el[b["dosya"]].get("aci"):
                ad = el[b["dosya"]]["aci"]
            out[b["dosya"]] = {"telefon": t, "klasor": ad}
    return out


def denetim():
    vs = videolar()
    say(f"Drive klasörü: {H9} | {len(vs)} video")
    bilgi = [probe(v) for v in vs]
    for b in bilgi:
        if "hata" in b:
            raise SystemExit(f"{b['dosya']}: {b['hata']} (yükleme bitmemiş olabilir)")
    es = eslestir(bilgi)
    for b in bilgi:
        b.update(es[b["dosya"]])
    print(f"\n{'dosya':<16}{'telefon':<8}{'açı':<7}{'model':<22}{'çözünürlük':<12}{'fps':>7}{'süre':>8}{'Mbps':>7}  renk")
    for b in sorted(bilgi, key=lambda x: (x["telefon"], x["klasor"])):
        print(f"{b['dosya']:<16}{b['telefon']:<8}{b['klasor']:<7}{b['model'][:21]:<22}{str(b['en']) + 'x' + str(b['boy']):<12}"
              f"{b['fps']:>7.2f}{b['sure_sn']:>7.0f}s{b['mbps']:>7.1f}  {b['codec']} {b['pix_fmt']} {b['renk_trc']}"
              f"{' HDR' if b['hdr'] else ''}{' DolbyVision' if b['dolby_vision'] else ''}")
    (LOGS / "videolar.json").write_text(json.dumps(bilgi, indent=1, ensure_ascii=False))
    drive_gunluk()
    n = int(A.get("beklenen_video") or 0)
    if n and len(vs) != n:
        raise SystemExit(f"\n{len(vs)} video var, {n} bekleniyor: yükleme bitmemiş olabilir (ayar_h9.json 'beklenen_video').")
    if len({(b["en"] * b["boy"] > 0) and round(b["en"] / b["boy"], 3) for b in bilgi}) > 1:
        print("UYARI: videoların en-boy oranları farklı")
    if any(b["hdr"] for b in bilgi):
        z = "zscale" in sh("ffmpeg -hide_banner -filters 2>/dev/null | grep -w zscale")
        print(f"HDR video var: ton eşleme için ffmpeg zscale {'VAR' if z else 'YOK (kurulumda statik ffmpeg indirilecek)'}")
    print("\nDENETİM TAMAM", flush=True)
    return bilgi


# ---------------------------------------------------------------- COLMAP metin modeli (iç parametre ve 2B nokta)
def metin_oku(d):
    cams, imgs = {}, {}
    for ln in open(d / "cameras.txt"):
        if ln.startswith("#") or not ln.strip():
            continue
        a = ln.split(); cams[int(a[0])] = [a[1], int(a[2]), int(a[3]), [float(x) for x in a[4:]]]
    lines = [ln.rstrip("\n") for ln in open(d / "images.txt") if not ln.startswith("#")]
    i = 0
    while i < len(lines):
        if not lines[i].strip():
            i += 1; continue
        imgs[int(lines[i].split()[0])] = {"l1": lines[i].split()}
        i += 2
    return cams, imgs


def metin_olcekle(src, dst, boy):
    """src metin modelini dst'ye yazar; her kamera (en, boy) -> boy[(en, boy)] ölçeğine getirilir (x ve y ayrı)."""
    dst.mkdir(parents=True, exist_ok=True)
    for f in src.glob("*.txt"):
        if f.name not in ("cameras.txt", "images.txt"):
            shutil.copy(f, dst / f.name)
    olc = {}
    with open(dst / "cameras.txt", "w") as o:
        for ln in open(src / "cameras.txt"):
            if ln.startswith("#") or not ln.strip():
                o.write(ln); continue
            a = ln.split(); cid, model, w, h = int(a[0]), a[1], int(a[2]), int(a[3])
            W2, H2 = boy[(w, h)]; sx, sy = W2 / w, H2 / h
            if abs(sx / sy - 1) > 2e-3:
                raise SystemExit(f"en-boy oranı uyuşmuyor {w}x{h} -> {W2}x{H2}")
            p = [float(x) for x in a[4:]]
            if model in ("OPENCV", "PINHOLE", "FULL_OPENCV"):
                p[:4] = [p[0] * sx, p[1] * sy, p[2] * sx, p[3] * sy]
            else:
                raise SystemExit(f"desteklenmeyen kamera {model}")
            olc[cid] = (sx, sy)
            o.write(f"{cid} {model} {W2} {H2} " + " ".join(repr(v) for v in p) + "\n")
    lines = open(src / "images.txt").read().split("\n")
    with open(dst / "images.txt", "w") as o:
        i = 0
        while i < len(lines):
            ln = lines[i]
            if ln.startswith("#"):
                o.write(ln + "\n"); i += 1; continue
            if not ln.strip():
                i += 1; continue
            a = ln.split(); sx, sy = olc[int(a[8])]
            o.write(ln + "\n")
            b = lines[i + 1].split() if i + 1 < len(lines) else []
            out = []
            for k in range(0, len(b), 3):
                out += [repr(float(b[k]) * sx), repr(float(b[k + 1]) * sy), b[k + 2]]
            o.write(" ".join(out) + "\n"); i += 2
    return {str(k): v for k, v in olc.items()}


def model_analiz(d):
    out = sh(f"LD_LIBRARY_PATH='{CENV['LD_LIBRARY_PATH']}' {COLMAP} model_analyzer --path '{d}'")

    def al(rx, tip=float):
        m = re.search(rx, out)
        return tip(m.group(1)) if m else None
    return {"kamera_kayitli": al(r"Registered images:\s*(\d+)", int), "nokta": al(r"Points:\s*(\d+)", int),
            "gozlem": al(r"Observations:\s*(\d+)", int), "iz_uzunlugu": al(r"Mean track length:\s*([\d.]+)"),
            "reproj_px": al(r"Mean reprojection error:\s*([\d.]+)")}


def modeller(sparse):
    ms = [(model_analiz(d), d) for d in sorted(p for p in sparse.iterdir() if p.is_dir())]
    ms.sort(key=lambda x: -(x[0]["kamera_kayitli"] or 0))
    return ms


def db_ozet(db):
    con = sqlite3.connect(db)
    r = {"kamera": con.execute("select count(*) from cameras").fetchone()[0],
         "goruntu": con.execute("select count(*) from images").fetchone()[0],
         "ort_anahtar_nokta": round(con.execute("select avg(rows) from keypoints").fetchone()[0] or 0, 1),
         "dogrulanmis_cift": con.execute("select count(*) from two_view_geometries where rows > 0").fetchone()[0]}
    con.close()
    return r


def cift(n_kisa, en, boy):
    """Kısa kenarı n_kisa olacak biçimde (çift sayılı) yeni boyut."""
    if en >= boy:
        return int(round(en * n_kisa / boy / 2)) * 2, n_kisa
    return n_kisa, int(round(boy * n_kisa / en / 2)) * 2


# ---------------------------------------------------------------- HAZIRLA: analiz + insan + seçim + çıkarma
def analiz(v, b, out):
    """Her kare: keskinlik (Laplace, 960 px gri), hareket (Farneback medyan akış, kaynak genişliğinde px/kare), parlaklık."""
    import cv2
    f = out / "video_olcutleri.npz"
    if f.exists():
        z = np.load(f); return z["sharp"], z["motion"], z["bright"]
    Wa = 960; Ha = int(round(Wa * b["boy"] / b["en"] / 2)) * 2; FW = 320; FH = int(round(FW * b["boy"] / b["en"] / 2)) * 2
    cmd = ["ffmpeg", "-v", "error", "-threads", "0", "-i", str(v), "-vf", f"scale={Wa}:{Ha}:flags=area,format=gray",
           "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=Wa * Ha * 8)
    sharp, motion, bright, prev = [], [], [], None
    while True:
        buf = p.stdout.read(Wa * Ha)
        if len(buf) < Wa * Ha:
            break
        g = np.frombuffer(buf, np.uint8).reshape(Ha, Wa)
        sharp.append(cv2.Laplacian(g, cv2.CV_32F).var()); bright.append(float(g.mean()))
        s = cv2.resize(g, (FW, FH), interpolation=cv2.INTER_AREA)
        if prev is None:
            motion.append(0.0)
        else:
            fl = cv2.calcOpticalFlowFarneback(prev, s, None, 0.5, 3, 15, 3, 5, 1.2, 0)
            motion.append(float(np.median(np.linalg.norm(fl, axis=2))) * b["en"] / FW)
        prev = s
    p.wait()
    sharp, motion, bright = map(np.asarray, (sharp, motion, bright))
    np.savez(f, sharp=sharp, motion=motion, bright=bright)
    with open(out / "video_olcutleri.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["kare", "keskinlik", "hareket_px", "parlaklik"])
        w.writerows([(i, f"{sharp[i]:.1f}", f"{motion[i]:.2f}", f"{bright[i]:.1f}") for i in range(len(sharp))])
    return sharp, motion, bright


YOLO_M = {}


def insan_tara(v, b, out):
    """Saniyede insan_fps kare YOLO (yalnız kişi). Döner: [(t_sn, kişi_sayısı, en_yüksek_güven)]."""
    f = out / "insan.json"
    if f.exists():
        return json.loads(f.read_text())
    tmp = ROOT / "tmp_yolo" / v.stem
    shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    fps_s = float(A["insan_fps"])
    subprocess.run(["ffmpeg", "-v", "error", "-threads", "0", "-i", str(v), "-vf", f"fps={fps_s},scale={A['yolo_boy']}:-2",
                    "-q:v", "3", str(tmp / "%05d.jpg")], check=False)
    if "m" not in YOLO_M:
        from ultralytics import YOLO
        YOLO_M["m"] = YOLO(A["yolo"])
    m = YOLO_M["m"]; g = float(A["insan_guven"])
    fl = sorted(tmp.glob("*.jpg")); det = []; (out / "insan_ornek").mkdir(exist_ok=True); son_kayit = -99.0
    import cv2
    for k in range(0, len(fl), 16):
        res = m.predict([str(x) for x in fl[k:k + 16]], classes=[0], conf=0.2, imgsz=int(A["yolo_boy"]), verbose=False)
        for x, r in zip(fl[k:k + 16], res):
            t = (int(x.stem) - 1) / fps_s
            c = r.boxes.conf.cpu().numpy() if r.boxes is not None else np.zeros(0)
            n = int((c >= g).sum())
            det.append([round(t, 3), n, round(float(c.max()), 3) if len(c) else 0.0])
            if n and t - son_kayit > 3:   # her insanlı bölümün ilk karesi örnek olarak kaydedilir (göz kontrolü)
                im = r.plot(); h_, w_ = im.shape[:2]
                cv2.imwrite(str(out / "insan_ornek" / f"{t:07.2f}.jpg"), cv2.resize(im, (640, int(640 * h_ / w_))))
            if n:
                son_kayit = t
    shutil.rmtree(tmp, ignore_errors=True)
    f.write_text(json.dumps(det))
    return det


def kullanilabilir(b, sharp, motion, det):
    """Her kare için: insan_yok, durma (uzun duruş), ağırlık. Döner: (uygun, durma, med)."""
    n = len(motion); fps = b["fps"] or 30.0
    t = np.arange(n) / fps
    insan = np.zeros(n, bool); pay = float(A["insan_pay_sn"])
    for ti, k, _ in det:
        if k > 0:
            insan |= (t >= ti - pay) & (t <= ti + pay)
    m = np.asarray(motion, float)
    med = float(np.median(m[m > 0])) if (m > 0).any() else 1.0
    pen = max(3, int(round(fps * 0.5)) | 1)
    pad = np.pad(m, pen // 2, mode="edge")
    sm = np.array([np.median(pad[i:i + pen]) for i in range(n)])
    dusuk = sm < float(A["durma_esik"]) * med
    durma = np.zeros(n, bool); i = 0; en_az = int(round(float(A["durma_sn"]) * fps))
    while i < n:
        if dusuk[i]:
            j = i
            while j < n and dusuk[j]:
                j += 1
            if j - i >= en_az:
                durma[i:j] = True
            i = j
        else:
            i += 1
    durma[0] = True   # ilk karenin hareketi tanımsız
    return ~insan, durma, med


def aralik_listesi(maske, fps):
    out, i, n = [], 0, len(maske)
    while i < n:
        if maske[i]:
            j = i
            while j < n and maske[j]:
                j += 1
            out.append([round(i / fps, 2), round(j / fps, 2)]); i = j
        else:
            i += 1
    return out


def sec(b, sharp, motion, uygun, durma, med, N):
    fps = b["fps"] or 30.0; esik = 15 * 30 / fps
    m = np.asarray(motion, float); s = np.asarray(sharp, float); n = len(m)
    ok = uygun & ~durma
    w = np.where(ok, np.clip(m, 0, 3 * med) + 0.25 * med, 0.0)
    c = np.concatenate([[0.0], np.cumsum(w)])
    kenar = np.searchsorted(c, np.linspace(0, c[-1], N + 1)); kenar[0] = 0; kenar[-1] = n
    secim = []
    for k in range(N):
        a_, b_ = int(kenar[k]), int(min(max(kenar[k + 1], kenar[k] + 1), n))
        if a_ >= n:
            break
        idx = np.arange(a_, b_)
        aday = idx[ok[a_:b_] & (m[a_:b_] < esik)]
        if len(aday):
            secim.append(int(aday[np.argmax(s[aday])]))
        else:
            aday = idx[ok[a_:b_]]
            if len(aday):
                secim.append(int(aday[np.argmin(m[aday])]))
    secim = sorted(set(secim))
    return secim, esik


def ton_zinciri(b):
    if not b["hdr"]:
        return ""
    tin = b["renk_trc"]
    return (f"zscale=tin={tin}:min=bt2020nc:pin=bt2020:rin=tv:t=linear:npl=203,format=gbrpf32le,"
            f"zscale=p=bt709,tonemap=tonemap=mobius:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,")


def cikar(v, b, secim, adlar, sfm_d, egt_d, sfm_boy, egt_boy, wdir):
    (LOGS / f"cikarma_{v.stem}.bitti").unlink(missing_ok=True)   # klasörler aşağıda silindiği için her seferinde yeniden
    for d in (sfm_d, egt_d):
        shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    q = chr(39)
    sel = "+".join("eq(n" + chr(92) + "," + str(k) + ")" for k in secim)
    scr = wdir / f"select_{v.stem}.txt"
    scr.write_text("[0:v]select=" + q + sel + q + "," + ton_zinciri(b) +
                   f"split=2[a][b];[a]scale={sfm_boy[0]}:{sfm_boy[1]}:flags=lanczos[c1];[b]scale={egt_boy[0]}:{egt_boy[1]}:flags=lanczos[c2]")
    r = kos(f"cikarma_{v.stem}", ["ffmpeg", "-v", "error", "-y", "-threads", "0", "-i", v, "-filter_complex_script", scr,
                                  "-map", "[c1]", "-fps_mode", "passthrough", "-q:v", "2", sfm_d / "%04d.jpg",
                                  "-map", "[c2]", "-fps_mode", "passthrough", "-q:v", "2", egt_d / "%04d.jpg"], cwd=wdir)
    for d in (sfm_d, egt_d):
        fl = sorted(d.glob("*.jpg"))
        if len(fl) != len(secim):
            say(f"HATA kare sayısı {d}: {len(fl)} != {len(secim)}"); bitir("HATA")
        for f, ad in zip(fl, adlar):
            f.rename(d / ad)
    return r


def hazirla():
    son = DLOGS / "hazirla_tamam.json"
    imza = {k: A[k] for k in HAZIRLIK_AYARI}
    if son.exists():
        onceki = json.loads(son.read_text())
        if onceki.get("imza") == imza and all((DRV / kl(t) / "kareler" / "bilgi.json").exists() for t in TELEFONLAR):
            say(f"hazırlık daha önce aynı ayarlarla bitti ({onceki.get('N')} kare), atlandı"); bitir("TAMAM")
        # Kare seçimini etkileyen ayar değişti: telefon klasörleri (kareler, SfM, eğitim) geçersiz -> kenara al
        dmg = time.strftime("%m%d_%H%M")
        say(f"hazırlık ayarları değişti ({onceki.get('imza')} -> {imza}); eski telefon çıktıları '<tel>_eski_{dmg}' olarak kenara alınıyor")
        for t in TELEFONLAR:
            shutil.rmtree(ROOT / t, ignore_errors=True)
            if (DRV / kl(t)).exists():
                (DRV / kl(t)).rename(DRV / f"{kl(t)}_eski_{dmg}")
        son.unlink()
    threading.Thread(target=izleyici, daemon=True).start()
    say(f"HAZIRLA | GPU {sh('nvidia-smi --query-gpu=name,memory.total --format=csv,noheader')} | RAM {sh('free -g | sed -n 2p')} | CPU {os.cpu_count()}")
    bilgi = denetim()
    if any(b["hdr"] for b in bilgi) and "zscale" not in sh("ffmpeg -hide_banner -filters 2>/dev/null | grep -w zscale"):
        say("HATA: HDR video var ama ffmpeg'de zscale yok (kurulum_h9.sh statik ffmpeg'i kurmalıydı)"); bitir("HATA")
    ozet("videolar", bilgi)
    VD = ROOT / "videolar"; VD.mkdir(parents=True, exist_ok=True)
    olc = {}
    for b in bilgi:
        v = H9 / b["dosya"]; lv = VD / b["dosya"]
        if not lv.exists() or lv.stat().st_size != v.stat().st_size:
            t = time.time(); shutil.copy(v, lv); say(f"{b['dosya']} kopyalandı ({b['gb']} GB, {(time.time() - t) / 60:.1f} dk)")
        out = W / "analiz" / Path(b["dosya"]).stem; out.mkdir(parents=True, exist_ok=True)
        t = time.time(); sharp, motion, bright = analiz(lv, b, out)
        say(f"{b['dosya']} ({b['telefon']}/{b['klasor']}): analiz {len(sharp)} kare, {(time.time() - t) / 60:.1f} dk")
        t = time.time(); det = insan_tara(lv, b, out)
        uygun, durma, med = kullanilabilir(b, sharp, motion, det)
        fps = b["fps"] or 30.0
        hareketli_sn = float((uygun & ~durma).sum() / fps)
        st = {"kare": len(sharp), "sure_sn": round(len(sharp) / fps, 1), "hareketli_kullanilabilir_sn": round(hareketli_sn, 1),
              "insan_aralik_sn": aralik_listesi(~uygun, fps), "insan_elenen_sn": round(float((~uygun).sum() / fps), 1),
              "durma_aralik_sn": aralik_listesi(durma & uygun, fps), "durma_elenen_sn": round(float((durma & uygun).sum() / fps), 1),
              "hareket_medyan_px": round(med, 2), "keskinlik_medyan": round(float(np.median(sharp)), 1),
              "parlaklik_medyan": round(float(np.median(bright)), 1)}
        say(f"  insan taraması {(time.time() - t) / 60:.1f} dk | {json.dumps({k: v for k, v in st.items() if not k.endswith('aralik_sn')})}")
        if st["insan_elenen_sn"] > 0.5 * st["sure_sn"]:
            say(f"UYARI {b['dosya']}: sürenin yarısından çoğunda insan var")
        olc[b["dosya"]] = (sharp, motion, uygun, durma, med, st)
        ozet(f"analiz_{b['dosya']}", st)
    # Ortak kare sayısı
    sure = {t: sum(olc[b["dosya"]][5]["hareketli_kullanilabilir_sn"] for b in bilgi if b["telefon"] == t) for t in TELEFONLAR}
    N = int(np.clip(round(float(A["kare_sn"]) * np.mean(list(sure.values()))), A["kare_min"], A["kare_max"]))
    say(f"telefon başına hareketli kullanılabilir süre {sure} sn -> ortak kare sayısı N = {N} (kare_sn {A['kare_sn']})")
    # Ortak çözünürlük: hiçbir video büyütülmez; iki telefon aynı piksel sayısında eğitilir (en küçük kaynak belirler)
    kaynak_kisa = min(min(b["en"], b["boy"]) for b in bilgi)
    sfm_k, egt_k = min(int(A["sfm_kisa"]), kaynak_kisa), min(int(A["egitim_kisa"]), kaynak_kisa)
    if egt_k < int(A["egitim_kisa"]):
        say(f"UYARI en küçük kaynak kısa kenarı {kaynak_kisa}: eğitim kısa kenarı {A['egitim_kisa']} -> {egt_k} (iki telefon da)")
    plan = {"N": N, "hareketli_sn": sure, "sfm_kisa": sfm_k, "egitim_kisa": egt_k, "telefon": {}}
    for t in TELEFONLAR:
        bs = sorted([b for b in bilgi if b["telefon"] == t], key=lambda x: x["klasor"])
        top = sum(olc[b["dosya"]][5]["hareketli_kullanilabilir_sn"] for b in bs) or 1.0
        pay = [N * olc[b["dosya"]][5]["hareketli_kullanilabilir_sn"] / top for b in bs]
        nv = [int(np.floor(p)) for p in pay]
        for i in np.argsort([-(p - np.floor(p)) for p in pay])[: N - sum(nv)]:
            nv[i] += 1
        Wt = ROOT / t
        sfm_boy = cift(sfm_k, bs[0]["en"], bs[0]["boy"]); egt_boy = cift(egt_k, bs[0]["en"], bs[0]["boy"])
        kb = {"telefon": t, "model": bs[0]["model"], "sfm_boy": sfm_boy, "egitim_boy": egt_boy, "videolar": []}
        for b, n_ in zip(bs, nv):
            if (b["en"], b["boy"]) != (bs[0]["en"], bs[0]["boy"]):
                say(f"UYARI {t}: videoların çözünürlüğü farklı ({b['dosya']})")
            sharp, motion, uygun, durma, med, st = olc[b["dosya"]]
            secim, esik = sec(b, sharp, motion, uygun, durma, med, n_)
            ta = int(A["test_adim"])
            adlar = [f"{i + 1:04d}_{'eval' if i % ta == ta - 1 else 'train'}.jpg" for i in range(len(secim))]
            fps = b["fps"] or 30.0
            ms, ss = np.asarray(motion)[secim], np.asarray(sharp)[secim] / np.median(sharp)
            vb = {"dosya": b["dosya"], "klasor": b["klasor"], "istenen": n_, "secilen": len(secim), "test": sum("_eval" in a for a in adlar),
                  "esik_px": round(esik, 2), "esik_ustu_yuzde": round(float(np.mean(ms >= esik) * 100), 1),
                  "keskinlik_0.5_alti_yuzde": round(float(np.mean(ss < 0.5) * 100), 1),
                  "aralik_sn_medyan": round(float(np.median(np.diff(secim))) / fps, 3) if len(secim) > 1 else None,
                  "hdr_ton_esleme": bool(b["hdr"])}
            with open(LOGS / f"secilen_{kl(t)}_{b['klasor']}.csv", "w", newline="") as fh:
                wr = csv.writer(fh); wr.writerow(["ad", "video_kare", "sn"])
                wr.writerows([(f"{b['klasor']}/{adlar[i]}", secim[i], round(secim[i] / fps, 3)) for i in range(len(secim))])
            cikar(VD / b["dosya"], b, secim, adlar, Wt / "sfm_img" / b["klasor"], Wt / "egitim" / b["klasor"], sfm_boy, egt_boy, W)
            say(f"{t}/{b['klasor']}: {json.dumps(vb)}")
            kb["videolar"].append(vb)
            # göz kontrolü için 3 eğitim karesi
            ornek = DLOGS / "ornek_kareler"; ornek.mkdir(parents=True, exist_ok=True)
            for ad in [adlar[len(adlar) // 4], adlar[len(adlar) // 2], adlar[3 * len(adlar) // 4]]:
                shutil.copy(Wt / "egitim" / b["klasor"] / ad, ornek / f"{kl(t)}_{b['klasor']}_{ad}")
        kb["toplam_kare"] = sum(x["secilen"] for x in kb["videolar"])
        kb["toplam_test"] = sum(x["test"] for x in kb["videolar"])
        (Wt / "bilgi.json").write_text(json.dumps(kb, indent=1, ensure_ascii=False))
        plan["telefon"][t] = kb
        D = DRV / kl(t) / "kareler"
        t0 = time.time()
        rsync(Wt / "sfm_img", D / "sfm_img"); rsync(Wt / "egitim", D / "egitim")
        shutil.copy(Wt / "bilgi.json", D / "bilgi.json")   # en son: kareler tam yazıldıktan sonra
        say(f"{t}: {kb['toplam_kare']} kare ({kb['toplam_test']} test) Drive'a yedeklendi ({(time.time() - t0) / 60:.1f} dk)")
    ozet("plan", plan)
    rsync(W / "analiz", DLOGS / "analiz", "--exclude", "*.npz")
    son.write_text(json.dumps({"N": N, "imza": imza, "utc": time.strftime("%F %T")}))
    for x in VD.glob("*"):
        x.unlink()
    bitir("TAMAM")


# ---------------------------------------------------------------- TEL: SfM + veri + eğitim
SFM_IMG, EGT_IMG = W / "sfm_img", W / "egitim"
S = W / "sfm"; YEREL = W / "outputs"
AD = f"kamera_{kl(TEL)}"


def geri_yukle():
    """Yeni çalışma zamanında Drive'daki yedekten devam: kareler, SfM, veri (görüntüsüz), günlük işaretleri, eğitim."""
    D = DRV / kl(TEL)
    if (W / "bilgi.json").exists():
        return
    t = time.time()
    if not (D / "kareler" / "bilgi.json").exists():
        say("HATA: Drive'da kareler yok (önce 'hazirla' bitmeli)"); bitir("HATA")
    rsync(DLOGS, LOGS)   # aşama işaretleri (.bitti) ve önceki günlük
    if OZET_P.exists():
        OZET.update(json.loads(OZET_P.read_text()))
    rsync(D / "kareler" / "sfm_img", SFM_IMG); rsync(D / "kareler" / "egitim", EGT_IMG)
    if (D / "sfm").is_dir():
        rsync(D / "sfm", S)
    if (D / "veri").is_dir():
        rsync(D / "veri", W / "veri")
    if (D / "outputs_yedek").is_dir():
        rsync(D / "outputs_yedek", YEREL)
    if (D / "outputs").is_dir():
        rsync(D / "outputs", YEREL)
    shutil.copy(D / "kareler" / "bilgi.json", W / "bilgi.json")
    say(f"Drive'dan geri yüklendi ({(time.time() - t) / 60:.1f} dk): {sh(f'du -sh {W}')}")


def eslestirme_db(DB, TREE, liste):
    with gpu("sfm_cikarma"):
        colmap("sfm_cikarma", "feature_extractor", "--database_path", DB, "--image_path", SFM_IMG, "--image_list_path", liste,
               "--ImageReader.single_camera_per_folder", "1", "--ImageReader.camera_model", "OPENCV",
               "--FeatureExtraction.type", "LOMA_B", *SEED, kanit=DB)
    colmap("sfm_sozluk", "vocab_tree_builder", "--database_path", DB, "--vocab_tree_path", TREE, "--num_visual_words", "8192",
           "--max_num_descriptors", "400000", *SEED, kanit=TREE)
    with gpu("sfm_eslestirme"):
        colmap("sfm_eslestirme", "sequential_matcher", "--database_path", DB, "--FeatureMatching.type", "LOMA_B",
               "--SequentialMatching.loop_detection", "1", "--SequentialMatching.vocab_tree_path", TREE,
               "--SequentialMatching.loop_detection_period", "10", "--SequentialMatching.loop_detection_num_images", "50", *SEED, kanit=DB)


def sfm(kb):
    S.mkdir(exist_ok=True); DB = S / "video.db"; TREE = S / "vocab_tree_loma.bin"
    adlar = sorted(str(p.relative_to(SFM_IMG)) for p in SFM_IMG.rglob("*.jpg"))
    (W / "liste.txt").write_text("".join(a + "\n" for a in adlar))
    SP = S / "sparse"; SP.mkdir(exist_ok=True)
    if not ((LOGS / "sfm_mapper.bitti").exists() and (SP / "0" / "images.bin").exists()):   # mapper bittiyse veritabanı gerekmez
        eslestirme_db(DB, TREE, W / "liste.txt")
        ozet("db", db_ozet(DB))
        rsync(S, DRV / kl(TEL) / "sfm")
    with islemci("sfm_mapper"):
        colmap("sfm_mapper", "mapper", "--database_path", DB, "--image_path", SFM_IMG, "--output_path", SP, *SEED,
               kanit=SP / "0" / "images.bin")
        rsync(S, DRV / kl(TEL) / "sfm", "--exclude", "*.db")   # mapper sonucu hemen Drive'a (ara kaydı yok, en pahalı aşama)
        ms = modeller(SP)
        ozet("sfm", [dict(m, model=d.name) for m, d in ms])
        say(f"SfM: {json.dumps(ms[0][0])} (model {ms[0][1].name}; toplam {len(ms)} model)")
        en_iyi = ms[0]
        if (ms[0][0]["kamera_kayitli"] or 0) < 0.9 * len(adlar):
            say(f"UYARI kayıtlı kare az ({ms[0][0]['kamera_kayitli']}/{len(adlar)}): ek sözlük ağacı eşleştirmesi + ikinci mapper")
            with gpu("sfm_eslestirme_agac"):
                colmap("sfm_eslestirme_agac", "vocab_tree_matcher", "--database_path", DB, "--FeatureMatching.type", "LOMA_B",
                       "--VocabTreeMatching.vocab_tree_path", TREE, "--VocabTreeMatching.num_images", "30", *SEED, kritik=False)
            SP2 = S / "sparse2"; SP2.mkdir(exist_ok=True)
            if colmap("sfm_mapper2", "mapper", "--database_path", DB, "--image_path", SFM_IMG, "--output_path", SP2, *SEED,
                      kritik=False, kanit=SP2 / "0" / "images.bin"):
                ms2 = modeller(SP2)
                ozet("sfm2", [dict(m, model=d.name) for m, d in ms2])
                say(f"SfM (2. deneme): {json.dumps(ms2[0][0])}")
                if (ms2[0][0]["kamera_kayitli"] or 0) > (en_iyi[0]["kamera_kayitli"] or 0):
                    en_iyi = ms2[0]
    # model hangi videolardan kare içeriyor?
    T = S / "secilen_txt"; shutil.rmtree(T, ignore_errors=True); T.mkdir()
    sh(f"LD_LIBRARY_PATH='{CENV['LD_LIBRARY_PATH']}' {COLMAP} model_converter --input_path '{en_iyi[1]}' --output_path '{T}' --output_type TXT")
    _, imgs = metin_oku(T)
    kay = {}
    for im in imgs.values():
        k = im["l1"][9].split("/")[0]; kay[k] = kay.get(k, 0) + 1
    tum = {}
    for a in adlar:
        k = a.split("/")[0]; tum[k] = tum.get(k, 0) + 1
    vk = {k: f"{kay.get(k, 0)}/{tum[k]}" for k in tum}
    ozet("sfm_secilen", {**en_iyi[0], "model": str(en_iyi[1].relative_to(S)), "video_kayit": vk})
    say(f"SfM seçilen model {en_iyi[1].relative_to(S)}: video başına kayıtlı {vk}")
    if any(kay.get(k, 0) < 0.5 * tum[k] for k in tum):
        say("UYARI: bir videonun karelerinin yarısından azı ana modelde (iki video tek modelde birleşmemiş olabilir)")
    rsync(S, DRV / kl(TEL) / "sfm", "--exclude", "*.db")
    return en_iyi[1], T


def veri_kur(model_txt, kb):
    Vd = W / "veri" / AD
    if (Vd / "sparse/0/images.bin").exists() and (Vd / "images").is_dir():
        return Vd
    if (Vd / "sparse/0/images.bin").exists():   # Drive'dan geri yüklendi: görüntüleri yeniden bağla
        (Vd / "images").mkdir(parents=True, exist_ok=True)
        for d in EGT_IMG.iterdir():
            sh(f"cp -al '{d}' '{Vd / 'images' / d.name}'")
        return Vd
    shutil.rmtree(Vd, ignore_errors=True); (Vd / "images").mkdir(parents=True)
    T2 = W / "veri" / f"{AD}_txt_olcekli"; shutil.rmtree(T2, ignore_errors=True)
    sb, eb = kb["sfm_boy"], kb["egitim_boy"]
    olc = metin_olcekle(model_txt, T2, {tuple(sb): tuple(eb)})
    (Vd / "sparse/0").mkdir(parents=True)
    sh(f"LD_LIBRARY_PATH='{CENV['LD_LIBRARY_PATH']}' {COLMAP} model_converter --input_path '{T2}' --output_path '{Vd / 'sparse/0'}' --output_type BIN")
    for d in EGT_IMG.iterdir():
        sh(f"cp -al '{d}' '{Vd / 'images' / d.name}'")
    _, imgs = metin_oku(T2)
    adlar = [im["l1"][9] for im in imgs.values()]
    eksik = [x for x in adlar if not (Vd / "images" / x).exists()]
    st = {"goruntu": len(adlar), "test": sum("_eval" in x for x in adlar), "olcek": olc, "eksik": eksik[:5],
          "model": model_analiz(Vd / "sparse/0")}
    ozet("veri", st); say(f"veri {AD}: {json.dumps(st)}")
    if eksik:
        say("HATA diskte eksik görüntü"); bitir("HATA")
    ads = set(adlar)
    for f in (Vd / "images").rglob("*.jpg"):   # modele girmeyen kareler eğitim klasöründen çıkar
        if str(f.relative_to(Vd / "images")) not in ads:
            f.unlink()
    return Vd


def ckpt_listesi(run):
    return sorted(run.glob("step-*.ckpt"), key=lambda p: int(re.search(r"(\d+)", p.name).group(1)))


def egitim_yedek(run, hedef, tam=False):
    """Kontrol noktaları Drive'a: en yenisi tam (sürdürülebilir), eskiler yalnız splat.ply + json. tam=True: eval görüntüleri dahil."""
    if not run.is_dir():
        return
    hedef.mkdir(parents=True, exist_ok=True)
    ex = [] if tam else ["--exclude", "eval*", "--exclude", "images_*"]
    rsync(run, hedef, "--exclude", "step-*.ckpt/", *ex)
    ck = ckpt_listesi(run)
    for i, c in enumerate(ck):
        if i == len(ck) - 1:
            rsync(c, hedef / c.name)
        else:
            rsync(c, hedef / c.name, "--include", "*.ply", "--include", "*.json", "--exclude", "*")


def tel():
    geri_yukle()
    kb = json.loads((W / "bilgi.json").read_text())
    run = YEREL / AD
    threading.Thread(target=izleyici, args=(lambda: egitim_yedek(run, DRV / kl(TEL) / "outputs_yedek" / AD),), daemon=True).start()
    say(f"TELEFON {TEL} ({kb['model']}) | {kb['toplam_kare']} kare, {kb['toplam_test']} test | SfM {kb['sfm_boy']} eğitim {kb['egitim_boy']} | "
        f"GPU {sh('nvidia-smi --query-gpu=name,memory.total --format=csv,noheader')}")
    for g in (COLMAP, PROG):
        if not Path(g).exists():
            say(f"HATA eksik: {g}"); bitir("HATA")
    model, model_txt = sfm(kb)
    Vd = veri_kur(model_txt, kb)
    with gpu("geometri"):
        kos("geometri", [PROG, "geometry", Vd, "--depth"], kanit=Vd / "depths")
    rsync(Vd, DRV / kl(TEL) / "veri" / AD, "--exclude", "images/")
    # Eğitim
    mj = run / "metrics.json"
    if mj.exists():
        say("eğitim daha önce bitti (metrics.json var)")
    else:
        adim = int(A["adim"]); kayit = ["--steps-per-save", A["kayit_adim"], "--save-only-latest-checkpoint", "0",
                                        "--save-full-checkpoint", "1" if A["egri"] else "0"]
        ck = ckpt_listesi(run) if (run / "config.json").exists() else []
        with gpu("egitim"):
            e = None
            if ck:
                say(f"eğitim {ck[-1].name}'dan sürdürülüyor")
                (LOGS / "egitim_devam.bitti").unlink(missing_ok=True)
                e = kos("egitim_devam", [PROG, "train", "--resume", run, "--num-iterations", adim, *kayit], bitis=mj, kritik=False)
                if e is None or not mj.exists():
                    say("UYARI sürdürme başarısız; eğitim baştan başlıyor")
                    shutil.move(str(run), str(YEREL / f"{AD}_yarim_{int(time.time())}"))
            if not mj.exists():
                (LOGS / "egitim.bitti").unlink(missing_ok=True)
                e = kos("egitim", [PROG, "train", "3dgs", "--data", Vd, "--colmap-recon-dir", "sparse/0", "--output-dir-prefix", YEREL,
                                   "--output-dir-name", AD, *EGITIM, "--cap-max", A["cap"], "--num-iterations", adim, *kayit],
                        bitis=mj, kritik=False)
        if not mj.exists():
            say("HATA eğitim metrics.json üretmedi"); bitir("HATA")
        ozet("egitim_sure", e)
    m = json.loads(mj.read_text())
    ck = ckpt_listesi(run); ply = sorted(run.glob("step-*.ckpt/splat.ply"))
    sonuc = {**{k: m.get(k) for k in m if k.startswith("avg_") or k in ("num_eval_images", "training_time", "engine_vram")},
             "cap": A["cap"], "adim": A["adim"], "kontrol_noktalari": [c.name for c in ck],
             "ply_mb": round(ply[-1].stat().st_size / 1e6) if ply else None}
    ozet("egitim", sonuc); say(f"SONUÇ {TEL}: {json.dumps(sonuc)}")
    t = time.time(); egitim_yedek(run, DRV / kl(TEL) / "outputs" / AD, tam=True)
    say(f"{AD} Drive'a kopyalandı ({(time.time() - t) / 60:.1f} dk) -> {DRV / kl(TEL) / 'outputs' / AD}")
    bitir("TAMAM")


# ---------------------------------------------------------------- EGRI: ara kontrol noktalarının test ölçümü
def egri():
    """Her step-*.ckpt ayrı bir klasöre (sert bağlantı) alınır ve `train --resume <ckpt> --num-iterations <adım>` ile
    eğitim yapılmadan Spirula'nın son değerlendirmesi koşturulur -> aynı test kareleri, aynı ölçütler."""
    if not (W / "bilgi.json").exists():
        say("HATA: bu çalışma zamanında telefon klasörü yok"); bitir("HATA")
    threading.Thread(target=izleyici, daemon=True).start()
    run = YEREL / AD; E = W / "egri"; E.mkdir(exist_ok=True)
    tablo = json.loads((LOGS / "egri.json").read_text()) if (LOGS / "egri.json").exists() else {}
    for c in ckpt_listesi(run):
        adim = int(re.search(r"(\d+)", c.name).group(1))
        if str(adim) in tablo:
            continue
        if adim >= int(A["adim"]) and (run / "metrics.json").exists():
            m = json.loads((run / "metrics.json").read_text())
        else:
            d = E / f"{adim:06d}"; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
            for f in run.glob("*.json"):
                if f.name != "metrics.json":
                    shutil.copy(f, d / f.name)
            sh(f"cp -r '{c}' '{d / c.name}'")   # gerçek kopya: Spirula yerinde yazarsa asıl kontrol noktası bozulmasın
            asil = (run / "metrics.json").read_bytes() if (run / "metrics.json").exists() else None
            with gpu("egri"):
                r = kos(f"egri_{adim}", [PROG, "train", "--resume", d / c.name, "--num-iterations", adim,
                                         "--save-only-latest-checkpoint", "0"], bitis=d / "metrics.json", kritik=False)
            if asil is not None and (run / "metrics.json").read_bytes() != asil:   # Spirula asıl klasöre yazdıysa geri al
                say(f"UYARI {c.name}: değerlendirme asıl eğitim klasörüne yazdı; asıl metrics.json geri yüklendi")
                (run / "metrics.json").write_bytes(asil)
            if r is None or not (d / "metrics.json").exists():
                say(f"UYARI {c.name}: değerlendirme yapılamadı; eğri burada bırakılıyor"); break
            m = json.loads((d / "metrics.json").read_text())
            rsync(d, DRV / kl(TEL) / "egri" / f"{adim:06d}", "--exclude", "step-*.ckpt/")
            shutil.rmtree(d, ignore_errors=True)
        tablo[str(adim)] = {k: m.get(k) for k in m if k.startswith("avg_") or k == "num_eval_images"}
        (LOGS / "egri.json").write_text(json.dumps(tablo, indent=1))
        a = tablo[str(adim)]
        say(f"eğri {TEL} {adim:>6}: PSNR {a.get('avg_psnr')} | SSIM {a.get('avg_ssim')} | LPIPS-alex {a.get('avg_lpips_alex')} | alcc PSNR {a.get('avg_alcc_psnr')}")
    bitir("TAMAM")


# ---------------------------------------------------------------- OZET
def ozet_tablo():
    satir = {}
    for t in TELEFONLAR:
        o = DRV / kl(t) / "logs" / "ozet.json"
        if not o.exists():
            continue
        o = json.loads(o.read_text())
        kb = json.loads((DRV / kl(t) / "kareler" / "bilgi.json").read_text())
        e = DRV / kl(t) / "logs_egri" / "egri.json"
        satir[t] = {"model": kb.get("model"), "kare": kb.get("toplam_kare"), "test": kb.get("toplam_test"),
                    "sfm": o.get("sfm_secilen"), "egitim": o.get("egitim"), "egitim_sure": o.get("egitim_sure"),
                    "egri": json.loads(e.read_text()) if e.exists() else None}
    (DRV / "sonuc_ozet.json").write_text(json.dumps(satir, indent=1, ensure_ascii=False))
    print(f"\n{'':<6}{'model':<22}{'kare':>6}{'kayıt':>7}{'reproj':>8}{'PSNR':>8}{'SSIM':>8}{'LPIPS-a':>9}{'alccPSNR':>10}")
    for t, s in satir.items():
        e, f = s.get("egitim") or {}, s.get("sfm") or {}
        print(f"{t:<6}{(s['model'] or '')[:21]:<22}{s['kare'] or 0:>6}{f.get('kamera_kayitli') or 0:>7}{f.get('reproj_px') or 0:>8.3f}"
              f"{e.get('avg_psnr') or 0:>8.2f}{e.get('avg_ssim') or 0:>8.3f}{e.get('avg_lpips_alex') or 0:>9.3f}{e.get('avg_alcc_psnr') or 0:>10.2f}")
    print("\nNot: iki telefonun test kareleri farklı (her biri kendi videosundan); PSNR tek başına kamera kıyası değildir,"
          " ortak açılardan görsel kıyas ayrıca yapılacak.")
    say("ÖZET yazıldı: " + str(DRV / "sonuc_ozet.json"))


if __name__ == "__main__":
    if IS == "denetim":
        denetim()
    elif IS == "hazirla":
        hazirla()
    elif IS == "tel":
        tel()
    elif IS == "egri":
        egri()
    else:
        ozet_tablo()
