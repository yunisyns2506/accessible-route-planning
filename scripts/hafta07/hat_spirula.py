"""Spirula Studio tam akışı (Colab L4, Vulkan): sınıf videosu -> kare çıkarma -> SfM -> eğitim.

Derslik 4 sınıfının son çekimi (iki parça, 4K 30 fps, 0,5x). Hiçbir adım bizim eski hattan gelmez.
Arka planda başlat (defter hücresinden):
    subprocess.Popen([sys.executable, '-u', 'hat_spirula.py'], start_new_session=True, ...)

Aşamalar ve ayarlar (kalite öncelikli):
  kare : sam extract, 12 karede bir (uyarlamalı aralıkla ~1500 kare; 18 ile ~1000 çıktı), pencerenin en keskini, --adaptive, 1920x1080 (JPEG 95)
  sfm  : sfm auto, --data-type video, --quality high, tek kamera, iki parça ayrı sıra (--sequence)
  eğit : train 3dgs, --quality ultra, --cap-max 3.000.000, --calib-correction accurate, --floater-suppression mild
  test : her 10. kare eğitime girmez (--eval-mode interval); PSNR/SSIM/LPIPS metrics.json, test render'ları kaydedilir
Her aşama bitince işaret dosyası yazılır; yeniden başlatılınca biten aşamalar atlanır.
Günlük ve durum 2 dk'da bir, çıktılar 20 dk'da bir Drive'a kopyalanır.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

SURUM = "2026.11.12"
URL = (f"https://github.com/harry7557558/spirula-studio/releases/download/v{SURUM}/"
       f"spirula-{SURUM}-ubuntu-vulkan-x86_64.zip")
W = Path("/content/sp")
PROG = W / "bin" / "spirula"
VERI = W / "veri"                      # images/p1, images/p2, sparse/0
CIKTI = W / "outputs"
LOGS = W / "logs"
GD = Path("/content/drive/MyDrive/Hafta 6 Çalışmaları")
GD7 = Path("/content/drive/MyDrive/Hafta 7 Çalışmaları")  # çıktılar hafta 7; videolar hafta 6 kökünde
DRIVE = GD7 / "spirula_sinif"
ADIM, KALITE_SFM, KALITE_GS, CAP = 12, "high", "ultra", 3_000_000
OLCEK = "0.5"                          # 3840x2160 -> 1920x1080
PARCALAR = [("p1", "derslik4_*ekim2_part1.mov", ["--end", "17:13"]),
            ("p2", "derslik4_*ekim2_part2.mov", ["--start", "2"])]
T0 = time.time()


def say(m: str) -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    s = f"[{time.strftime('%H:%M:%S')} UTC +{(time.time() - T0) / 60:6.1f} dk] {m}"
    print(s, flush=True)
    with open(LOGS / "hat.log", "a", encoding="utf-8") as f:
        f.write(s + "\n")


def drive_gunluk() -> None:
    if GD.is_dir():
        (DRIVE / "logs").mkdir(parents=True, exist_ok=True)
        subprocess.run(["rsync", "-a", f"{LOGS}/", f"{DRIVE}/logs/"], check=False)


def drive_cikti() -> None:
    if GD.is_dir() and CIKTI.is_dir():
        subprocess.run(["rsync", "-a", f"{CIKTI}/", f"{DRIVE}/outputs/"], check=False)
    if GD.is_dir() and (VERI / "sparse").is_dir():
        subprocess.run(["rsync", "-a", f"{VERI}/sparse/", f"{DRIVE}/sparse/"], check=False)


def yedekci() -> None:
    n = 0
    while True:
        time.sleep(120)
        n += 1
        drive_gunluk()
        if n % 10 == 0:
            drive_cikti()


def kos(ad: str, cmd: list, kritik: bool = True) -> int:
    """Komutu çalıştırır; çıktısı logs/<ad>.log, son satırı 5 dk'da bir hat.log'a düşer."""
    isaret = LOGS / f"{ad}.bitti"
    if isaret.exists():
        say(f"{ad}: daha önce bitti, atlandı")
        return 0
    say(f"{ad} başladı: {' '.join(map(str, cmd))}")
    t = time.time()
    lg = LOGS / f"{ad}.log"
    with open(lg, "a") as f:
        p = subprocess.Popen(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, cwd=W,
                             env={**os.environ, "XDG_RUNTIME_DIR": "/tmp"})
        while p.poll() is None:
            try:
                p.wait(timeout=300)
            except subprocess.TimeoutExpired:
                son = subprocess.run(f"tail -c 400 '{lg}' | tr '\\r' '\\n' | tail -n 1", shell=True,
                                     capture_output=True, text=True).stdout.strip()
                gpu = subprocess.run("nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader",
                                     shell=True, capture_output=True, text=True).stdout.strip()
                say(f"  {ad} sürüyor ({(time.time() - t) / 60:.0f} dk) | GPU {gpu} | {son[-200:]}")
    dk = (time.time() - t) / 60
    say(f"{ad} bitti: rc={p.returncode}, {dk:.1f} dk")
    if p.returncode == 0:
        isaret.write_text(f"{dk:.1f}")
    elif kritik:
        say(f"HATA {ad}: son satırlar:\n" + subprocess.run(["tail", "-n", "25", str(lg)],
                                                        capture_output=True, text=True).stdout)
        bitir("HATA")
    return p.returncode


def bitir(durum: str) -> None:
    say(f"HAT {durum} (toplam {(time.time() - T0) / 60:.1f} dk)")
    (LOGS / "durum.json").write_text(json.dumps({"durum": durum, "dk": round((time.time() - T0) / 60, 1)}))
    drive_gunluk()
    drive_cikti()
    drive_gunluk()
    sys.exit(0 if durum == "TAMAM" else 1)


def sh(c: str) -> str:
    r = subprocess.run(c, shell=True, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


W.mkdir(parents=True, exist_ok=True)
threading.Thread(target=yedekci, daemon=True).start()
say(f"GPU: {sh('nvidia-smi --query-gpu=name,memory.total --format=csv,noheader')} | "
    f"RAM {sh('free -g | sed -n 2p')} | disk {sh('df -h /content | tail -1')}")

# --- Kurulum: Vulkan (EGL sürücü tanımı) + Spirula
if not Path("/etc/vulkan/icd.d/nvidia_icd.json").exists():
    sh("apt-get -qq update; apt-get -qq install -y libvulkan1 vulkan-tools unzip rsync")
    egl = (glob.glob("/usr/lib64-nvidia/libEGL_nvidia.so.0") + glob.glob("/usr/lib/x86_64-linux-gnu/libEGL_nvidia.so.0"))
    if not egl:
        say("HATA: libEGL_nvidia.so.0 yok, Vulkan kurulamaz")
        bitir("HATA")
    Path("/etc/vulkan/icd.d").mkdir(parents=True, exist_ok=True)
    Path("/etc/vulkan/icd.d/nvidia_icd.json").write_text(json.dumps(
        {"file_format_version": "1.0.0", "ICD": {"library_path": egl[0], "api_version": "1.3.0"}}))
if not PROG.exists():
    (W / "bin").mkdir(exist_ok=True)
    sh(f"wget -q -O {W}/spirula.zip '{URL}' && unzip -o -q {W}/spirula.zip -d {W}/bin && chmod +x {PROG}")
vk = sh("XDG_RUNTIME_DIR=/tmp vulkaninfo --summary 2>&1 | grep -iE 'deviceName' | head -3")
say(f"Vulkan aygıtı: {vk or 'YOK'}")
if "NVIDIA" not in vk and "Tesla" not in vk and "L4" not in vk:
    bitir("HATA")
(LOGS / "train_help_all.txt").write_text(sh(f"{PROG} train --help-all"))
(LOGS / "sfm_auto_help.txt").write_text(sh(f"{PROG} sfm auto --help"))

# --- Video: Drive'dan yerele
for ad, desen, _ in PARCALAR:
    hedef = W / f"{ad}.mov"
    if not hedef.exists():
        kaynak = sorted(GD.glob(desen))
        if not kaynak:
            say(f"HATA: Drive'da {desen} bulunamadı")
            bitir("HATA")
        say(f"kopyalanıyor: {kaynak[0].name} ({kaynak[0].stat().st_size / 1e9:.2f} GB)")
        shutil.copy(kaynak[0], hedef)
    (LOGS / f"video_{ad}.txt").write_text(sh(f"{PROG} sam video --info {hedef}"))

# --- 1) Kare çıkarma
for ad, _, aralik in PARCALAR:
    kos(f"kare_{ad}", [PROG, "sam", "extract", W / f"{ad}.mov", "-o", VERI / "images" / ad,
                       "--skip", ADIM, "--adaptive", "--scale", OLCEK, "-q", "95",
                       "--report", LOGS / f"kare_{ad}.csv", *aralik])
n = {ad: len(list((VERI / "images" / ad).glob("*.jpg"))) for ad, _, _ in PARCALAR}
ilk = next((VERI / "images" / "p1").glob("*.jpg"), None)
say(f"kare sayısı: {n} toplam {sum(n.values())} | örnek {ilk.name if ilk else '-'} "
    f"{sh(f'file {ilk}')[-60:] if ilk else ''} | images {sh(f'du -sh {VERI}/images')}")
if sum(n.values()) < 500:
    bitir("HATA")

# --- 2) SfM
kos("sfm", [PROG, "sfm", "auto", VERI, "-o", VERI, "--data-type", "video", "--quality", KALITE_SFM,
            "--camera-mode", "single", "--sequence", "p1", "--sequence", "p2"])
say("sparse: " + sh(f"ls -la {VERI}/sparse/*/ | head -30"))
say("sfm özeti: " + sh(f"grep -iE 'registered|images|points|reproj|model' {LOGS}/sfm.log | tail -15"))
drive_cikti()

# --- 3) Eğitim
kos("egitim", [PROG, "train", "3dgs", "--data", VERI, "--output-dir-prefix", CIKTI,
               "--output-dir-name", "sinif_ultra", "--quality", KALITE_GS, "--cap-max", CAP,
               "--calib-correction", "accurate", "--floater-suppression", "mild",
               "--eval-mode", "interval", "--eval-interval", "10", "--eval-lpips", "1",
               "--save-eval-images", "1"])
say("metrics: " + sh(f"find {CIKTI} -name 'metrics*.json' | head -3 | xargs -r head -c 3000"))
say("çıktılar: " + sh(f"find {CIKTI} -maxdepth 3 -type f | xargs ls -la | tail -30"))
bitir("TAMAM")
