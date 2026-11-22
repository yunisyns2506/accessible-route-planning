"""Spirula Studio (Colab L4, Vulkan): Derslik 4 koridoru + sınıfla ortak SfM (birleştirme için).

Sınıf koşusuyla (hat_spirula.py) aynı ayarlar. Arka planda başlat (defter hücresinden):
    subprocess.Popen([sys.executable, '-u', 'hat_spirula_koridor.py'], start_new_session=True, ...)

Aşamalar:
  kare   : koridor videosu -> veri_k/images/k; sınıf videoları -> veri_o/images/{p1,p2} (sınıf koşusuyla aynı kareler)
  sfm_k  : yalnız koridor (eğitim bu modelle yapılır)
  sfm_o  : sınıf + koridor ortak SfM (yalnız hizalama için; koridor K3'ten ~2 m içeri giriyor, ortak görüş var)
  eğitim : train 3dgs, ultra, en çok 3 M Gaussian, her 10. kare test
Hizalama sonra: ortak modeldeki kamera merkezlerinden sınıf-tek -> ortak ve koridor-tek -> ortak benzerlik dönüşümü.
Eğitim bitince Spirula görüntüleyicisi açık kalıyor; günlükte "Training complete" görülünce süreç durdurulur.
Günlük 2 dk'da bir, çıktılar 20 dk'da bir Drive'a kopyalanır.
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
W = Path("/content/sp")
PROG = W / "bin" / "spirula"
VK = W / "veri_k"                      # yalnız koridor: images/k, sparse/0
VO = W / "veri_o"                      # ortak: images/{p1,p2,k}, sparse/0
CIKTI = W / "outputs"
LOGS = W / "logs"
GD = Path("/content/drive/MyDrive/Hafta 6 Çalışmaları")
GD7 = Path("/content/drive/MyDrive/Hafta 7 Çalışmaları")  # çıktılar hafta 7; videolar hafta 6 kökünde
DRIVE = GD7 / "spirula_koridor"
ADIM, KALITE_SFM, KALITE_GS, CAP = 12, "high", "ultra", 3_000_000
OLCEK = "0.5"                          # 3840x2160 -> 1920x1080
ADIM_K = 8                             # koridor ~58 sn: 12'de 144 kare kalıyor; 8 ile ~216 (geçen hafta 200)
VIDEOLAR = [("k", "derslik4_koridor_*ekim2.mov", [], VK, ADIM_K),
            ("p1", "derslik4_*ekim2_part1.mov", ["--end", "17:13"], VO, ADIM),
            ("p2", "derslik4_*ekim2_part2.mov", ["--start", "2"], VO, ADIM)]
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
    if not GD.is_dir():
        return
    if CIKTI.is_dir():  # --delete: Drive'da yalnız son kayıt noktası kalır
        subprocess.run(["rsync", "-a", "--delete", f"{CIKTI}/", f"{DRIVE}/outputs/"], check=False)
    for ad, v in (("sparse_koridor", VK), ("sparse_ortak", VO)):
        if (v / "sparse").is_dir():
            subprocess.run(["rsync", "-a", f"{v}/sparse/", f"{DRIVE}/{ad}/"], check=False)


def yedekci() -> None:
    n = 0
    while True:
        time.sleep(120)
        n += 1
        drive_gunluk()
        if n % 10 == 0:
            drive_cikti()


def kos(ad: str, cmd: list, kritik: bool = True, bitis_izi: str = "") -> int:
    """Komutu çalıştırır; çıktısı logs/<ad>.log. bitis_izi (CIKTI altında dosya deseni) oluşunca süreç durdurulur."""
    isaret = LOGS / f"{ad}.bitti"
    if isaret.exists():
        say(f"{ad}: daha önce bitti, atlandı")
        return 0
    say(f"{ad} başladı: {' '.join(map(str, cmd))}")
    t = time.time()
    lg = LOGS / f"{ad}.log"
    durduruldu = False
    son_rapor = time.time()
    with open(lg, "a") as f:
        p = subprocess.Popen(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, cwd=W,
                             env={**os.environ, "XDG_RUNTIME_DIR": "/tmp"})
        while p.poll() is None:
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                kuyruk = subprocess.run(f"tail -c 2000 '{lg}' | tr '\\r' '\\n'", shell=True,
                                        capture_output=True, text=True).stdout
                # "Training complete" test ölçümünden ÖNCE yazılıyor; metrics.json oluşmadan durdurma
                if bitis_izi and not durduruldu and list(CIKTI.glob(bitis_izi)):
                    time.sleep(30)
                    say(f"  {ad}: {bitis_izi} yazıldı, süreç durduruluyor")
                    p.send_signal(signal.SIGINT)
                    durduruldu = True
                elif time.time() - son_rapor >= 300:
                    son_rapor = time.time()
                    son = [s for s in kuyruk.splitlines() if s.strip()][-1:] or [""]
                    gpu = subprocess.run("nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader",
                                         shell=True, capture_output=True, text=True).stdout.strip()
                    say(f"  {ad} sürüyor ({(time.time() - t) / 60:.0f} dk) | GPU {gpu} | {son[0][-200:]}")
    dk = (time.time() - t) / 60
    tamam = p.returncode == 0 or durduruldu
    say(f"{ad} bitti: rc={p.returncode}{' (bilerek durduruldu)' if durduruldu else ''}, {dk:.1f} dk")
    if tamam:
        isaret.write_text(f"{dk:.1f}")
        return 0
    say(f"HATA {ad}: son satırlar:\n" + subprocess.run(["tail", "-n", "25", str(lg)],
                                                    capture_output=True, text=True).stdout)
    if kritik:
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


def sfm_ozet(ad: str) -> str:
    return sh(f"grep -E 'Registered|images registered|Reprojection|Components|RESULT|Wrote model' {LOGS}/{ad}.log | tail -12")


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
(LOGS / "spirula_help.txt").write_text(sh(f"{PROG} --help"))

# --- Videolar ve kare çıkarma
for ad, desen, aralik, veri, adim in VIDEOLAR:
    hedef = W / f"{ad}.mov"
    if not hedef.exists() and not (LOGS / f"kare_{ad}.bitti").exists():
        kaynak = sorted(GD.glob(desen))
        if not kaynak:
            say(f"HATA: Drive'da {desen} bulunamadı")
            bitir("HATA")
        say(f"kopyalanıyor: {kaynak[0].name} ({kaynak[0].stat().st_size / 1e9:.2f} GB)")
        shutil.copy(kaynak[0], hedef)
        (LOGS / f"video_{ad}.txt").write_text(sh(f"{PROG} sam video --info {hedef}"))
    kos(f"kare_{ad}", [PROG, "sam", "extract", hedef, "-o", veri / "images" / ad,
                       "--skip", adim, "--adaptive", "--scale", OLCEK, "-q", "95",
                       "--report", LOGS / f"kare_{ad}.csv", *aralik])
if not (VO / "images" / "k").is_dir():
    shutil.copytree(VK / "images" / "k", VO / "images" / "k")
n = {ad: len(list((veri / "images" / ad).glob("*.jpg"))) for ad, _, _, veri, _ in VIDEOLAR}
say(f"kare sayısı: {n}")
if n["k"] < 150 or n["p1"] + n["p2"] < 500:
    bitir("HATA")

# --- SfM: önce yalnız koridor, sonra ortak (ortak kritik değil)
kos("sfm_k", [PROG, "sfm", "auto", VK, "-o", VK, "--data-type", "video", "--quality", KALITE_SFM,
              "--camera-mode", "single", "--sequence", "k",
              # SIFT ile koridor 3 parçaya bölündü (160/247); LoMa ile tek model: 247/247, 1,11 px (~15 dk)
              "--features", "loma-b", "--matcher", "loma-b"])
say("sfm_k özeti: " + sfm_ozet("sfm_k"))
drive_cikti()
kos("sfm_o", [PROG, "sfm", "auto", VO, "-o", VO, "--data-type", "video", "--quality", KALITE_SFM,
              "--camera-mode", "single", "--sequence", "p1", "--sequence", "p2", "--sequence", "k"], kritik=False)
say("sfm_o özeti: " + sfm_ozet("sfm_o"))
drive_cikti()

# --- Eğitim (yalnız koridor)
kos("egitim", [PROG, "train", "3dgs", "--data", VK, "--output-dir-prefix", CIKTI,
               "--output-dir-name", "koridor_ultra", "--quality", KALITE_GS, "--cap-max", CAP,
               "--calib-correction", "accurate", "--floater-suppression", "mild",
               "--eval-mode", "interval", "--eval-interval", "10", "--eval-lpips", "1",
               "--save-eval-images", "1"], bitis_izi="koridor_ultra/metrics.json")
m = sorted(CIKTI.glob("*/metrics.json"))
if not m:
    say("HATA: metrics.json yok")
    bitir("HATA")
d = json.loads(m[0].read_text())
say("test ölçümleri: " + json.dumps({k: round(v, 4) for k, v in d.items() if not isinstance(v, list)}))
say("çıktılar: " + sh(f"find {CIKTI} -maxdepth 3 -type f -not -name 'eval-*' | xargs ls -la | tail -15"))
bitir("TAMAM")
