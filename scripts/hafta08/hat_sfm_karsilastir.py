"""Hafta 8: aynı 1500 karede SfM karşılaştırması (Derslik 4 sınıf, 06.11 çekimi). Tek değişken SfM.

Taban (yeniden eğitilmez): B3 = eski hat COLMAP 4.2.1 LoMa + sequential/döngü + incremental pozları + Spirula eğitimi
  (Drive Hafta 7 Çalışmaları/spirula_sinif/outputs/sinif_b3, 800 bin Gaussian, 80.000 adım).
Adaylar (aynı frames_1080 kareleri; Spirula'nın kendi kare seçimi KULLANILMAZ):
  loma_seq  : spirula sfm auto --features loma-b --matcher loma-b --pairs sequential (döngü kapatma açık),
              --data-type video --quality high --sequence . --camera-mode single, mapper flat   [eski hatta en yakın]
  sift_auto : spirula sfm auto varsayılanları (SIFT, GPU çift seçimi), --data-type video --quality high --sequence .
              --camera-mode single   [Hafta 7'deki Spirula sınıf SfM'inin ayarları, ama bizim karelerle]
Her aday için: süre, tepe VRAM/RAM, çıkış kodu, model sayısı, kayıtlı kare, nokta, iz uzunluğu, izdüşüm hatası;
  eski pozlara göre (aynı kare adları) dayanıklı Sim(3): kamera merkezi farkı medyan / p95 (cm, 212,51 cm/birim);
  kürsü kapsaması (Hafta 7 tanısı). Eşiği geçen aday B3 bayraklarıyla eğitilir (geometry --depth + train).
Değerlendirme: Spirula metrics.json (ham, cc, alcc). Test kareleri adı %10 == 0 olan 150 kare; aday bunlardan
  birini kaydedemezse test kümesi değişir -> günlükte ve özet.json'da 'test_eksik' olarak yazılır.

Ortam değişkenleri:
  ASAMA   = duman | tam        (duman: ilk 150 ardışık kare, yalnız loma_seq SfM, eğitim yok)
  ADAYLAR = loma_seq,sift_auto (sıra = çalıştırma sırası)
  EGIT    = otomatik | hepsi | yok | <ad,ad>
Çıktılar: Drive "Hafta 8 Çalışmaları/sfm_karsilastirma/" (logs/, <aday>/sparse, outputs/, ozet.json)
"""
import glob
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

SURUM = "2026.11.12"
URL = (f"https://github.com/harry7557558/spirula-studio/releases/download/v{SURUM}/"
       f"spirula-{SURUM}-ubuntu-vulkan-x86_64.zip")
ASAMA = os.environ.get("ASAMA", "duman")
ADAYLAR = [a for a in os.environ.get("ADAYLAR", "loma_seq,sift_auto").split(",") if a]
EGIT = os.environ.get("EGIT", "otomatik")
W = Path("/content/h8") / ASAMA; PROG = Path("/content/h8/bin/spirula"); LOGS = W / "logs"
GD6 = Path("/content/drive/MyDrive/Hafta 6 Çalışmaları"); GD7 = Path("/content/drive/MyDrive/Hafta 7 Çalışmaları")
DRIVE = Path("/content/drive/MyDrive/Hafta 8 Çalışmaları/sfm_karsilastirma") / ASAMA
C2 = GD6 / "derslik4_cekim2"; SPo = "sfm/loma/sequential_loop/incremental"
B3 = GD7 / "spirula_sinif/outputs/sinif_b3"
CM = 212.51            # eski model birimi başına cm (Hafta 6 mezura kalibrasyonu)
KURSU = [-10.5, 1.1, 3.3]
ORTAK = ["--data-type", "video", "--quality", "high", "--sequence", ".", "--camera-mode", "single"]
SFM = {"loma_seq": ORTAK + ["--features", "loma-b", "--matcher", "loma-b", "--pairs", "sequential"],
       "sift_auto": ORTAK}
EGITIM = ["--quality", "ultra", "--cap-max", "800000", "--calib-correction", "accurate", "--calib-warp-parallax", "1",
          "--floater-suppression", "moderate", "--primitive", "mip", "--view-sampling", "deficit",
          "--depth-supervision-weight", "0.02", "--eval-mode", "interval", "--eval-interval", "10", "--eval-lpips", "1",
          "--save-eval-images", "1"]  # hat_b3.py ile birebir aynı
T0 = time.time()
TEPE = {"ad": "-", "vram": 0, "ram": 0}


def say(m):
    LOGS.mkdir(parents=True, exist_ok=True)
    s = f"[{time.strftime('%H:%M:%S')} UTC +{(time.time() - T0) / 60:6.1f} dk] {m}"
    print(s, flush=True)
    with open(LOGS / "hat.log", "a", encoding="utf-8") as f: f.write(s + "\n")


def sh(c):
    r = subprocess.run(c, shell=True, capture_output=True, text=True); return (r.stdout + r.stderr).strip()


def drive_gunluk():
    (DRIVE / "logs").mkdir(parents=True, exist_ok=True)
    subprocess.run(["rsync", "-a", f"{LOGS}/", f"{DRIVE}/logs/"], check=False)


def izleyici():
    """5 sn'de bir GPU ve RAM kullanımı: o anki aşamanın tepe değeri; 2 dk'da bir günlük Drive'a."""
    n = 0
    while True:
        time.sleep(5); n += 1
        try:
            v = int(sh("nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits").split()[0])
            r = int(sh("free -m | awk 'NR==2{print $3}'"))
            TEPE["vram"] = max(TEPE["vram"], v); TEPE["ram"] = max(TEPE["ram"], r)
        except Exception:
            pass
        if n % 24 == 0: drive_gunluk()
        if n % 240 == 0 and (W / "outputs").is_dir():
            subprocess.run(["rsync", "-a", f"{W}/outputs/", f"{DRIVE}/outputs_yedek/"], check=False)


def bitir(durum):
    say(f"HAT {durum} (toplam {(time.time() - T0) / 60:.1f} dk)")
    (LOGS / "durum.json").write_text(json.dumps({"durum": durum, "dk": round((time.time() - T0) / 60, 1)}))
    drive_gunluk(); sys.exit(0 if durum == "TAMAM" else 1)


def kos(ad, cmd, bitis=None, iyi=(0,)):
    """Komutu çalıştır; süre ve tepe VRAM/RAM'i kaydet. Bitmişse atla. iyi: kabul edilen çıkış kodları."""
    isaret = LOGS / f"{ad}.bitti"
    if isaret.exists():
        say(f"{ad}: daha önce bitti, atlandı"); return json.loads(isaret.read_text())
    say(f"{ad} başladı: {' '.join(map(str, cmd))}")
    t = time.time(); lg = LOGS / f"{ad}.log"; dur = False; son = time.time()
    TEPE.update(ad=ad, vram=0, ram=0)
    with open(lg, "a") as f:
        p = subprocess.Popen(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, cwd=W,
                             env={**os.environ, "XDG_RUNTIME_DIR": "/tmp"})
        while p.poll() is None:
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                if bitis and not dur and bitis.exists():
                    time.sleep(30); p.send_signal(signal.SIGINT); dur = True; say(f"  {ad}: {bitis.name} yazıldı, süreç durduruldu")
                elif time.time() - son > 300:
                    son = time.time()
                    k = sh(f"tail -c 600 '{lg}' | tr '\\r' '\\n' | grep -v '^$' | tail -1")
                    say(f"  {ad} sürüyor ({(time.time() - t) / 60:.0f} dk) | tepe VRAM {TEPE['vram']} MiB, RAM {TEPE['ram']} MiB | {k[-180:]}")
    sonuc = {"dk": round((time.time() - t) / 60, 1), "rc": p.returncode, "durduruldu": dur,
             "tepe_vram_mib": TEPE["vram"], "tepe_ram_mib": TEPE["ram"]}
    say(f"{ad} bitti: {json.dumps(sonuc)}")
    if p.returncode not in iyi and not dur:
        say("HATA son satırlar:\n" + sh(f"tail -n 30 '{lg}'")); bitir("HATA")
    isaret.write_text(json.dumps(sonuc))
    return sonuc


# --- 0. Kurulum
W.mkdir(parents=True, exist_ok=True); LOGS.mkdir(exist_ok=True)
threading.Thread(target=izleyici, daemon=True).start()
gpu = sh("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader")
say(f"ASAMA={ASAMA} ADAYLAR={ADAYLAR} EGIT={EGIT} | GPU {gpu} | RAM {sh('free -g | sed -n 2p')}")
if "L4" not in gpu and ASAMA == "tam":
    say("HATA: tam koşu L4 ister (karşılaştırma koşullarının Hafta 7 ile aynı olması için)"); bitir("HATA")
if not Path("/etc/vulkan/icd.d/nvidia_icd.json").exists():
    sh("apt-get -qq update; apt-get -qq install -y libvulkan1 vulkan-tools unzip rsync")
    egl = glob.glob("/usr/lib64-nvidia/libEGL_nvidia.so.0") + glob.glob("/usr/lib/x86_64-linux-gnu/libEGL_nvidia.so.0")
    if not egl: say("HATA libEGL_nvidia yok"); bitir("HATA")
    Path("/etc/vulkan/icd.d").mkdir(parents=True, exist_ok=True)
    Path("/etc/vulkan/icd.d/nvidia_icd.json").write_text(json.dumps({"file_format_version": "1.0.0", "ICD": {"library_path": egl[0], "api_version": "1.3.0"}}))
if not PROG.exists():
    PROG.parent.mkdir(parents=True, exist_ok=True)
    sh(f"wget -q -O /content/h8/s.zip '{URL}' && unzip -o -q /content/h8/s.zip -d {PROG.parent} && chmod +x {PROG}")
vk = sh("XDG_RUNTIME_DIR=/tmp vulkaninfo --summary 2>&1 | grep -i deviceName | head -2"); say(f"Vulkan: {vk} | {sh(f'{PROG} sfm --version')}")
if not any(k in vk for k in ("NVIDIA", "L4", "Tesla")): bitir("HATA")
sh("pip -q install plyfile pycolmap")
sys.path.insert(0, str(GD6 / "betikler_koridor"))
import numpy as np  # noqa: E402
import pycolmap  # noqa: E402
import unity_ply  # noqa: E402

eski_model = C2 / SPo / "sparse" / json.load(open(C2 / SPo / "map.json"))["models"][0]["model"]
yok = [str(g) for g in (C2 / "frames_1080", eski_model, B3 / "metrics.json", GD6 / "derslik4_koridor/logs/hizalama.json") if not g.exists()]
say(f"ön denetim: eksik {yok or 'yok'}")
if yok: bitir("HATA")
ESKI = pycolmap.Reconstruction(str(eski_model))

# --- 1. Kareler (eski hattın 1500 karesi; duman: ilk 150 ardışık kare)
IMG = W / "kareler" / "images"
if not IMG.exists():
    t = time.time(); IMG.mkdir(parents=True)
    adlar = sorted(p.name for p in (C2 / "frames_1080").glob("*.jpg"))
    if ASAMA == "duman": adlar = adlar[:150]
    for a in adlar: shutil.copy(C2 / "frames_1080" / a, IMG / a)
    say(f"kareler kopyalandı: {len(adlar)} ({(time.time() - t) / 60:.1f} dk)")
ADLAR = sorted(p.name for p in IMG.glob("*.jpg"))
TEST = [a for a in ADLAR if int(Path(a).stem) % 10 == 0]
say(f"kare {len(ADLAR)}: ilk {ADLAR[:3]} son {ADLAR[-3:]}; ad sırası = çekim sırası (eski hat sequential eşleştirmeyle aynı sıra); test {len(TEST)}")


# --- Yardımcılar: Sim(3) ve kürsü kapsaması
def umeyama(A, B):
    """B ≈ s R A + t (en küçük kareler)."""
    ma, mb = A.mean(0), B.mean(0); a, b = A - ma, B - mb
    U, S, Vt = np.linalg.svd(b.T @ a / len(A)); D = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0: D[2, 2] = -1
    R = U @ D @ Vt; s = np.trace(np.diag(S) @ D) / a.var(0).sum()
    return s, R, mb - s * R @ ma


def sim3_dayanikli(A, B, esik, n=2000, tohum=0):
    g = np.random.default_rng(tohum); en = None
    for _ in range(n):
        i = g.choice(len(A), 3, replace=False); s, R, t = umeyama(A[i], B[i])
        ic = np.linalg.norm((s * A @ R.T + t) - B, axis=1) < esik
        if en is None or ic.sum() > en.sum(): en = ic
    return umeyama(A[en], B[en]), en


def merkezler(rec):
    return {im.name: (im.projection_center(), im.cam_from_world().rotation.matrix()[2]) for im in rec.images.values() if im.has_pose}


def eski_unity():
    Me, oe, _, _ = unity_ply.hedef_cerceve(eski_model, 2.10)
    J = json.loads((GD6 / "derslik4_koridor/logs/hizalama.json").read_text()); Rl, dl = np.array(J["yatay"]["Rl"]), np.array(J["yatay"]["dl"])
    F = CM / 210.0
    return (lambda X: ((2.10 * (np.asarray(X) - oe) @ Me.T) @ Rl.T + dl) * F), (lambda V: (np.asarray(V) @ Me.T) @ Rl.T)


EU = eski_unity()


def kapsama(C, ileri):
    """C, ileri: Unity çerçevesinde kamera merkezleri ve bakış yönleri (Hafta 7 B3 tanısıyla aynı ölçüt)."""
    ileri = ileri / np.linalg.norm(ileri, axis=1, keepdims=True)
    k = np.array(KURSU); v = k - C; d = np.linalg.norm(v, axis=1)
    aci = np.degrees(np.arccos(np.clip((v / d[:, None] * ileri).sum(1), -1, 1)))
    bakan = (aci < 35) & (d > 1) & (d < 6)
    return {"kamera": len(C), "kursuye_3m_yakin": int((np.linalg.norm((C - k)[:, [0, 2]], axis=1) < 3).sum()),
            "kursuye_bakan_1_6m": int(bakan.sum()), "kursuye_bakan_1_3m": int((bakan & (d < 3)).sum())}


def sfm_olc(ad, ws, kos_sonuc):
    modeller = sorted([p.parent for p in (ws / "sparse").rglob("images.bin")], key=lambda p: -pycolmap.Reconstruction(str(p)).num_reg_images())
    if not modeller: return {"ad": ad, **kos_sonuc, "model_sayisi": 0}
    recs = [pycolmap.Reconstruction(str(m)) for m in modeller]; r = recs[0]
    o = {"ad": ad, **kos_sonuc, "model_sayisi": len(recs), "model_kayitli": [x.num_reg_images() for x in recs],
         "en_buyuk_model": str(modeller[0].relative_to(ws)), "kayitli": r.num_reg_images(), "girdi": len(ADLAR),
         "nokta": len(r.points3D), "iz_uzunlugu": round(r.compute_mean_track_length(), 2),
         "izdusum_px": round(r.compute_mean_reprojection_error(), 3)}
    cam = next(iter(r.cameras.values())); o["kamera"] = f"{cam.model} {cam.width}x{cam.height} f={cam.params[0]:.1f}"
    yeni, eski = merkezler(r), merkezler(ESKI); ortak = sorted(set(yeni) & set(eski))
    A = np.array([yeni[n][0] for n in ortak]); B = np.array([eski[n][0] for n in ortak])
    olcek_ipucu = np.median(np.linalg.norm(B - B.mean(0), axis=1))
    (s, R, t), ic = sim3_dayanikli(A, B, 0.05 * olcek_ipucu)  # iç nokta: sahne yarıçapının %5'i
    fark = np.linalg.norm((s * A @ R.T + t) - B, axis=1) * CM
    o["poz_eski_ile"] = {"ortak_kare": len(ortak), "ic_nokta": int(ic.sum()), "medyan_cm": round(float(np.median(fark)), 2),
                         "p95_cm": round(float(np.percentile(fark, 95)), 2), "en_buyuk_cm": round(float(fark.max()), 1),
                         "10cm_ici_%": round(100 * float((fark < 10).mean()), 1)}
    o["sim3_yeni_to_eski"] = {"s": float(s), "R": R.tolist(), "t": t.tolist()}
    P, Vd = EU
    Cy = P(s * np.array([yeni[n][0] for n in yeni]) @ R.T + t); Vy = Vd(np.array([yeni[n][1] for n in yeni]) @ R.T)
    Ce = P(np.array([eski[n][0] for n in eski])); Ve = Vd(np.array([eski[n][1] for n in eski]))
    o["kursu_kapsama"] = {"yeni": kapsama(Cy, Vy), "eski": kapsama(Ce, Ve)}
    o["test_eksik"] = [n for n in TEST if n not in yeni]
    o["kayitsiz_kareler"] = [n for n in ADLAR if n not in yeni][:50]
    return o


# --- 2. SfM adayları
ozet_yol = LOGS / "ozet.json"
OZET = json.loads(ozet_yol.read_text()) if ozet_yol.exists() else {"sfm": {}, "egitim": {}}
adaylar = ["loma_seq"] if ASAMA == "duman" else ADAYLAR
for ad in adaylar:
    ws = W / f"sfm_{ad}"; ws.mkdir(exist_ok=True)
    k = kos(f"sfm_{ad}", [PROG, "sfm", "auto", IMG, "-o", ws, *SFM[ad]], iyi=(0, 3, 4))
    o = sfm_olc(ad, ws, k); OZET["sfm"][ad] = o
    say(f"SFM {ad}: {json.dumps({x: o.get(x) for x in ('dk', 'rc', 'model_sayisi', 'model_kayitli', 'kayitli', 'nokta', 'iz_uzunlugu', 'izdusum_px', 'poz_eski_ile', 'kursu_kapsama', 'test_eksik')}, ensure_ascii=False)}")
    ozet_yol.write_text(json.dumps(OZET, indent=1, ensure_ascii=False))
    subprocess.run(["rsync", "-a", "--exclude", "features", "--exclude", "*.bin.tmp", f"{ws}/", f"{DRIVE}/sfm_{ad}/"], check=False)
    drive_gunluk()
if ASAMA == "duman":
    say("duman testi: SfM bayrakları, LoMa indirme ve çıktı düzeni çalıştı; eğitim yapılmadı"); bitir("TAMAM")

# --- 3. Eğitim kapısı ve eğitim (B3 bayrakları birebir)
def gecer(o):
    p = o.get("poz_eski_ile", {})
    return o.get("kayitli", 0) >= 0.98 * len(ADLAR) and p.get("medyan_cm", 1e9) <= 5 and p.get("p95_cm", 1e9) <= 25


secim = (adaylar if EGIT == "hepsi" else [] if EGIT == "yok" else
         [a for a in adaylar if gecer(OZET["sfm"][a])] if EGIT == "otomatik" else EGIT.split(","))
say(f"eğitilecek: {secim} (kapı: kayıtlı ≥ %98, eski pozlarla medyan ≤ 5 cm, p95 ≤ 25 cm)")
anah = ["avg_psnr", "avg_ssim", "avg_lpips_alex", "avg_cc_psnr", "avg_cc_ssim", "avg_cc_lpips_alex",
        "avg_alcc_psnr", "avg_alcc_ssim", "avg_alcc_lpips_alex", "num_eval_images", "training_time", "engine_vram"]
OZET["egitim"]["b3_taban"] = {k: json.loads((B3 / "metrics.json").read_text()).get(k) for k in anah}
for ad in secim:
    V = W / f"veri_{ad}"; o = OZET["sfm"][ad]
    if not (V / "sparse/0").exists():
        shutil.copytree(W / f"sfm_{ad}" / o["en_buyuk_model"], V / "sparse/0")
    if not (V / "images").exists(): os.symlink(IMG, V / "images")
    g = kos(f"geometri_{ad}", [PROG, "geometry", V, "--depth"])
    yerel = W / "outputs"; mj = yerel / f"sinif_{ad}" / "metrics.json"
    e = kos(f"egitim_{ad}", [PROG, "train", "3dgs", "--data", V, "--colmap-recon-dir", "sparse/0", "--output-dir-prefix", yerel,
                            "--output-dir-name", f"sinif_{ad}", *EGITIM], bitis=mj)
    m = json.loads(mj.read_text())
    OZET["egitim"][ad] = {**{k: m.get(k) for k in anah}, "geometri": g, "egitim": e, "test_eksik": o["test_eksik"]}
    say(f"EĞİTİM {ad}: {json.dumps(OZET['egitim'][ad], ensure_ascii=False)} | B3 taban: {json.dumps(OZET['egitim']['b3_taban'])}")
    ozet_yol.write_text(json.dumps(OZET, indent=1, ensure_ascii=False))
    subprocess.run(["rsync", "-a", f"{yerel}/sinif_{ad}/", f"{DRIVE}/outputs/sinif_{ad}/"], check=False); drive_gunluk()
bitir("TAMAM")
