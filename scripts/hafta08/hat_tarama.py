"""Hafta 8: Gaussian sayısı × iterasyon taraması (Derslik 4 sınıf, 06.11 çekimi, maksimum kalite).

Pozlar: SfM karşılaştırmasının kazananı = eski hat COLMAP 4.2.1 LoMa + sequential/döngü + incremental (1500/1500 kare).
Eğitim: B3 bayrakları birebir (hat_b3.py); değişen yalnız --cap-max ve --num-iterations. Taban B3 = 0,8 M / 80k.
Koşular (sırayla, KOSULAR ortam değişkeniyle değiştirilebilir; ad = c<milyon>m_<bin>k):
  c3m_80k   : bütçe etkisi (B3 ile karşılaştır)
  c6m_80k   : bütçe etkisi
  c6m_150k  : iterasyon etkisi (c6m_80k ile karşılaştır)
  c10m_150k : en yüksek kalite denemesi
  c3m_80k_yogun : c3m_80k ile aynı, tek fark başlangıç bulutu = spirula dense (RoMa, sabit pozlar) dense/roma.ply
Her koşu: süre, tepe VRAM/RAM, metrics.json (ham, cc, alcc), Gaussian sayısı, ply boyutu. Biten koşu atlanır;
yarıda kalan koşu Drive'daki son kontrol noktasından (--resume) sürdürülür.
Çıktı: Drive "Hafta 8 Çalışmaları/tarama/" (logs/hat.log, logs/ozet.json, outputs/<ad>/).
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
KOSULAR = [k for k in os.environ.get("KOSULAR", "c3m_80k,c6m_80k,c6m_150k,c10m_150k").split(",") if k]
W = Path("/content/h8t"); PROG = Path("/content/h8/bin/spirula"); LOGS = W / "logs"
GD6 = Path("/content/drive/MyDrive/Hafta 6 Çalışmaları"); GD7 = Path("/content/drive/MyDrive/Hafta 7 Çalışmaları")
DRIVE = Path("/content/drive/MyDrive/Hafta 8 Çalışmaları/tarama")
C2 = GD6 / "derslik4_cekim2"; SPo = "sfm/loma/sequential_loop/incremental"
B3 = GD7 / "spirula_sinif/outputs/sinif_b3"
EGITIM = ["--quality", "ultra", "--calib-correction", "accurate", "--calib-warp-parallax", "1",
          "--floater-suppression", "moderate", "--primitive", "mip", "--view-sampling", "deficit",
          "--depth-supervision-weight", "0.02", "--eval-mode", "interval", "--eval-interval", "10", "--eval-lpips", "1",
          "--save-eval-images", "1"]  # hat_b3.py ile aynı; cap ve adım ayrıca verilir
ANAH = ["avg_psnr", "avg_ssim", "avg_lpips_alex", "avg_cc_psnr", "avg_cc_ssim", "avg_cc_lpips_alex",
        "avg_alcc_psnr", "avg_alcc_ssim", "avg_alcc_lpips_alex", "num_eval_images", "training_time", "engine_vram"]
T0 = time.time(); TEPE = {"vram": 0, "ram": 0}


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
    n = 0
    while True:
        time.sleep(5); n += 1
        try:
            TEPE["vram"] = max(TEPE["vram"], int(sh("nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits").split()[0]))
            TEPE["ram"] = max(TEPE["ram"], int(sh("free -m | awk 'NR==2{print $3}'")))
        except Exception:
            pass
        if n % 24 == 0: drive_gunluk()
        if n % 240 == 0 and (W / "outputs").is_dir():  # 20 dk'da bir kontrol noktası yedeği
            subprocess.run(["rsync", "-a", "--exclude", "eval-*", f"{W}/outputs/", f"{DRIVE}/outputs_yedek/"], check=False)


def bitir(durum):
    say(f"HAT {durum} (toplam {(time.time() - T0) / 60:.1f} dk)")
    (LOGS / "durum.json").write_text(json.dumps({"durum": durum, "dk": round((time.time() - T0) / 60, 1)}))
    drive_gunluk(); sys.exit(0 if durum == "TAMAM" else 1)


def kos(ad, cmd, bitis=None):
    isaret = LOGS / f"{ad}.bitti"
    if isaret.exists():
        say(f"{ad}: daha önce bitti, atlandı"); return json.loads(isaret.read_text())
    say(f"{ad} başladı: {' '.join(map(str, cmd))}")
    t = time.time(); lg = LOGS / f"{ad}.log"; dur = False; son = time.time(); TEPE.update(vram=0, ram=0)
    with open(lg, "a") as f:
        p = subprocess.Popen(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, cwd=W, env={**os.environ, "XDG_RUNTIME_DIR": "/tmp"})
        while p.poll() is None:
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                if bitis and not dur and bitis.exists():
                    time.sleep(30); p.send_signal(signal.SIGINT); dur = True; say(f"  {ad}: {bitis.name} yazıldı, süreç durduruldu")
                elif time.time() - son > 600:
                    son = time.time()
                    k = sh(f"tail -c 600 '{lg}' | tr '\\r' '\\n' | grep -v '^$' | tail -1")
                    say(f"  {ad} sürüyor ({(time.time() - t) / 60:.0f} dk) | tepe VRAM {TEPE['vram']} MiB, RAM {TEPE['ram']} MiB | {k[-200:]}")
    sonuc = {"dk": round((time.time() - t) / 60, 1), "rc": p.returncode, "tepe_vram_mib": TEPE["vram"], "tepe_ram_mib": TEPE["ram"]}
    say(f"{ad} bitti: {json.dumps(sonuc)}")
    if p.returncode != 0 and not dur:
        say("HATA son satırlar:\n" + sh(f"tail -n 30 '{lg}'")); bitir("HATA")
    isaret.write_text(json.dumps(sonuc)); return sonuc


# --- 0. Kurulum (Vulkan + Spirula)
W.mkdir(parents=True, exist_ok=True); LOGS.mkdir(exist_ok=True)
for f in (DRIVE / "logs").glob("*"):  # önceki oturumun işaretleri (biten koşular atlanır)
    if not (LOGS / f.name).exists() and f.is_file(): shutil.copy(f, LOGS / f.name)
threading.Thread(target=izleyici, daemon=True).start()
gpu = sh("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader")
say(f"KOSULAR={KOSULAR} | GPU {gpu} | RAM {sh('free -g | sed -n 2p')}")
if not Path("/etc/vulkan/icd.d/nvidia_icd.json").exists():
    sh("apt-get -qq update; apt-get -qq install -y libvulkan1 vulkan-tools unzip rsync")
    egl = glob.glob("/usr/lib64-nvidia/libEGL_nvidia.so.0") + glob.glob("/usr/lib/x86_64-linux-gnu/libEGL_nvidia.so.0")
    if not egl: say("HATA libEGL_nvidia yok"); bitir("HATA")
    Path("/etc/vulkan/icd.d").mkdir(parents=True, exist_ok=True)
    Path("/etc/vulkan/icd.d/nvidia_icd.json").write_text(json.dumps({"file_format_version": "1.0.0", "ICD": {"library_path": egl[0], "api_version": "1.3.0"}}))
if not PROG.exists():
    PROG.parent.mkdir(parents=True, exist_ok=True)
    sh(f"wget -q -O /content/h8/s.zip '{URL}' && unzip -o -q /content/h8/s.zip -d {PROG.parent} && chmod +x {PROG}")
vk = sh("XDG_RUNTIME_DIR=/tmp vulkaninfo --summary 2>&1 | grep -i deviceName | head -2"); say(f"Vulkan: {vk}")
if not any(k in vk for k in ("NVIDIA", "L4", "A100", "Tesla")): bitir("HATA")
sh("pip -q install plyfile pycolmap")
import pycolmap  # noqa: E402

# --- 1. Veri: eski 1500 kare + eski seyrek model (B3 ile aynı) + derinlik/normal
eski_model = C2 / SPo / "sparse" / json.load(open(C2 / SPo / "map.json"))["models"][0]["model"]
V = W / "sinif"
if not (V / "sparse/0").exists(): shutil.copytree(eski_model, V / "sparse/0", ignore=shutil.ignore_patterns("*.db*"))
if not (V / "images").exists():
    t = time.time(); shutil.copytree(C2 / "frames_1080", V / "images"); say(f"kareler kopyalandı {(time.time() - t) / 60:.1f} dk")
r = pycolmap.Reconstruction(str(V / "sparse/0"))
eksik = [im.name for im in r.images.values() if not (V / "images" / im.name).exists()]
say(f"veri: {r.num_reg_images()} kare, {len(r.points3D):,} nokta; diskte eksik {len(eksik)}")
if eksik: bitir("HATA")
(LOGS / "geometri.bitti").unlink(missing_ok=True)  # derinlik haritaları yerel; her oturumda yeniden üretilir
kos("geometri", [PROG, "geometry", V, "--depth"])

# --- 1b. Yoğun bulut (yalnız *_yogun koşuları için): sabit eski pozlarla RoMa -> sinif/dense/roma.ply
# Tek değişken başlangıç bulutu: diğer bayraklar, pozlar, kareler ve test bölmesi aynı.
YOGUN_PRESET = os.environ.get("YOGUN_PRESET", "high")
if any(k.endswith("_yogun") for k in KOSULAR):
    roma, roma_d = V / "dense" / "roma.ply", DRIVE / "dense" / "roma.ply"
    if not roma.exists() and roma_d.exists():
        (V / "dense").mkdir(exist_ok=True); shutil.copy(roma_d, roma); say("yoğun bulut Drive'dan alındı")
    if not roma.exists():
        (LOGS / "yogun.bitti").unlink(missing_ok=True)
        # RoMa v2 ağırlıkları (resmî sürüm, MIT + DINOv3 lisansı; Sabri 26.11'de onayladı), ~1,1 GB
        ck = Path("/content/h8/romav2.0.1.pt")
        if not ck.exists() or ck.stat().st_size < 1_000_000_000:
            t = time.time()
            sh(f"wget -q -O {ck} https://github.com/Parskatt/RoMaV2/releases/download/v2.0.1/romav2.0.1.pt")
            say(f"RoMa v2 ağırlığı indirildi: {ck.stat().st_size / 1e9:.2f} GB, {(time.time() - t) / 60:.1f} dk")
        kos("yogun", [PROG, "dense", V, "--preset", YOGUN_PRESET, "--recon-dir", "sparse/0", "--checkpoint", ck])
        if roma.exists():
            (DRIVE / "dense").mkdir(parents=True, exist_ok=True)
            for f in (V / "dense").glob("*.*"): shutil.copy(f, DRIVE / "dense" / f.name)
    if not roma.exists(): say("HATA: dense/roma.ply yazılmadı"); bitir("HATA")
    from plyfile import PlyData  # noqa: E402
    say(f"yoğun bulut: {PlyData.read(str(roma))['vertex'].count:,} nokta (seyrek {len(r.points3D):,}), "
        f"{roma.stat().st_size / 1e6:.0f} MB, preset {YOGUN_PRESET}")

# --- 2. Tarama
ozet_yol = LOGS / "ozet.json"
OZET = json.loads(ozet_yol.read_text()) if ozet_yol.exists() else {}
OZET["b3_0.8m_80k"] = {k: json.loads((B3 / "metrics.json").read_text()).get(k) for k in ANAH}
yerel = W / "outputs"
for ad in KOSULAR:
    cap = int(float(ad[1:ad.index("m_")]) * 1e6); adim = int(ad.split("_")[1][:-1]) * 1000
    mj = yerel / ad / "metrics.json"; devam = []
    if not (LOGS / f"egitim_{ad}.bitti").exists():
        yedek = DRIVE / "outputs_yedek" / ad
        ck = sorted(c for c in yedek.glob("step-*.ckpt") if (c / "state.tar").exists()) if yedek.is_dir() else []
        if ck and not (yerel / ad / ck[-1].name).exists():
            (yerel / ad).mkdir(parents=True, exist_ok=True)
            for f in yedek.iterdir():
                if f.is_file(): shutil.copy(f, yerel / ad / f.name)
            shutil.copytree(ck[-1], yerel / ad / ck[-1].name, dirs_exist_ok=True)
        ck = sorted((yerel / ad).glob("step-*.ckpt")) if (yerel / ad).is_dir() else []
        if ck: devam = ["--resume", ck[-1]]; say(f"{ad}: sürdürülüyor -> {ck[-1].name}")
    tohum = ["--seed-pointcloud", "dense/roma.ply" if ad.endswith("_yogun") else "sparse"]  # boşsa roma.ply'yi kendisi seçer
    e = kos(f"egitim_{ad}", [PROG, "train", "3dgs", *devam, "--data", V, "--colmap-recon-dir", "sparse/0",
                             "--output-dir-prefix", yerel, "--output-dir-name", ad, *EGITIM, *tohum,
                             "--cap-max", cap, "--num-iterations", adim], bitis=mj)
    if not mj.exists():
        mj = DRIVE / "outputs" / ad / "metrics.json"  # önceki oturumda bitmiş
    m = json.loads(mj.read_text())
    ply = sorted((mj.parent).glob("step-*.ckpt/splat.ply"))
    OZET[ad] = {**{k: m.get(k) for k in ANAH}, "cap": cap, "adim": adim, "egitim": e,
                "ply_mb": round(ply[-1].stat().st_size / 1e6) if ply else None}
    say(f"SONUÇ {ad}: {json.dumps(OZET[ad])}")
    say(f"   B3 taban: {json.dumps(OZET['b3_0.8m_80k'])}")
    if ad.endswith("_yogun") and ad[:-6] in OZET:
        say(f"   seyrek eşi {ad[:-6]}: {json.dumps(OZET[ad[:-6]])}")
    ozet_yol.write_text(json.dumps(OZET, indent=1))
    if (yerel / ad).is_dir():
        subprocess.run(["rsync", "-a", f"{yerel}/{ad}/", f"{DRIVE}/outputs/{ad}/"], check=False)
    drive_gunluk()
bitir("TAMAM")
