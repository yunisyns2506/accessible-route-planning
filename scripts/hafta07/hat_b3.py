"""B3: Spirula eğitimi (B2 ayarları, sınıf 800 bin) ama eski hattın 1500 karesi ve eski COLMAP kamera konumlarıyla.

Soru: Kürsü çevresindeki bozulma Spirula'nın kendi kare seçimi/SfM'inden mi (1449 kare çıkarıldı, 1380 kayıtlı; eski SfM
1500/1500), yoksa Spirula'nın eğitiminden mi? Eğitim ayarları B2 ile aynı; değişen yalnız veri (kareler + pozlar).
Adımlar:
  0. Tanı: eski ve Spirula kameralarını Unity çerçevesine taşı; kürsünün (-10,5; 1,1; 3,3) 3 m çevresindeki ve kürsüye
     bakan (görüş ekseninden < 35°, 1-6 m) kamera sayılarını karşılaştır.
  1. Veri: Hafta 6 derslik4_cekim2/frames_1080 (1500 kare) + eski seyrek model -> /content/b3/sinif/{images,sparse/0}.
  2. spirula geometry --depth, 3. eğitim (B2 bayrakları), 4. birlestir_b3.py (koridor B2'den, sınıf eski metrik zincirle).
Günlük: Drive Hafta 7 Çalışmaları/spirula_birlesik/b3/logs/hat.log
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
W = Path("/content/b3"); PROG = W / "bin" / "spirula"; LOGS = W / "logs"
GD = Path("/content/drive/MyDrive/Hafta 6 Çalışmaları"); GD7 = Path("/content/drive/MyDrive/Hafta 7 Çalışmaları")
C2 = GD / "derslik4_cekim2"; SPo = "sfm/loma/sequential_loop/incremental"
SS = GD7 / "spirula_sinif"; BB = GD7 / "spirula_birlesik"; DRIVE = BB / "b3"
ETK, BUTCE = "b3", 800_000
KURSU = [-10.5, 1.1, 3.3]
T0 = time.time()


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


def yedekci():
    n = 0
    while True:
        time.sleep(120); drive_gunluk(); n += 1
        if n % 10 == 0 and (W / "outputs").is_dir():
            subprocess.run(["rsync", "-a", f"{W}/outputs/", f"{DRIVE}/outputs_yedek/"], check=False)


def bitir(durum):
    say(f"HAT {durum} (toplam {(time.time() - T0) / 60:.1f} dk)")
    (LOGS / "durum.json").write_text(json.dumps({"durum": durum, "dk": round((time.time() - T0) / 60, 1)}))
    drive_gunluk(); sys.exit(0 if durum == "TAMAM" else 1)


def kos(ad, cmd, bitis=None):
    if (LOGS / f"{ad}.bitti").exists():
        say(f"{ad}: daha önce bitti, atlandı"); return
    say(f"{ad} başladı: {' '.join(map(str, cmd))}"); t = time.time(); lg = LOGS / f"{ad}.log"; dur = False; son = time.time()
    with open(lg, "a") as f:
        p = subprocess.Popen(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, cwd=W, env={**os.environ, "XDG_RUNTIME_DIR": "/tmp"})
        while p.poll() is None:
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                if bitis and not dur and bitis.exists():
                    time.sleep(30); p.send_signal(signal.SIGINT); dur = True; say(f"  {ad}: {bitis.name} yazıldı, süreç durduruldu")
                elif time.time() - son > 300:
                    son = time.time()
                    k = sh(f"tail -c 600 '{lg}' | tr '\\r' '\\n' | grep -v '^$' | tail -1")
                    say(f"  {ad} sürüyor ({(time.time() - t) / 60:.0f} dk) | GPU {sh('nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader')} | {k[-180:]}")
    dk = (time.time() - t) / 60; say(f"{ad} bitti: rc={p.returncode}{' (durduruldu)' if dur else ''}, {dk:.1f} dk")
    if p.returncode != 0 and not dur:
        say("HATA son satırlar:\n" + sh(f"tail -n 25 '{lg}'")); bitir("HATA")
    (LOGS / f"{ad}.bitti").write_text(f"{dk:.1f}")


W.mkdir(parents=True, exist_ok=True); LOGS.mkdir(exist_ok=True)
threading.Thread(target=yedekci, daemon=True).start()
say(f"GPU {sh('nvidia-smi --query-gpu=name,memory.total --format=csv,noheader')} | RAM {sh('free -g | sed -n 2p')}")
if not Path("/etc/vulkan/icd.d/nvidia_icd.json").exists():
    sh("apt-get -qq update; apt-get -qq install -y libvulkan1 vulkan-tools unzip rsync")
    egl = glob.glob("/usr/lib64-nvidia/libEGL_nvidia.so.0") + glob.glob("/usr/lib/x86_64-linux-gnu/libEGL_nvidia.so.0")
    if not egl: say("HATA libEGL_nvidia yok"); bitir("HATA")
    Path("/etc/vulkan/icd.d").mkdir(parents=True, exist_ok=True)
    Path("/etc/vulkan/icd.d/nvidia_icd.json").write_text(json.dumps({"file_format_version": "1.0.0", "ICD": {"library_path": egl[0], "api_version": "1.3.0"}}))
if not PROG.exists():
    (W / "bin").mkdir(exist_ok=True); sh(f"wget -q -O {W}/s.zip '{URL}' && unzip -o -q {W}/s.zip -d {W}/bin && chmod +x {PROG}")
vk = sh("XDG_RUNTIME_DIR=/tmp vulkaninfo --summary 2>&1 | grep -i deviceName | head -2"); say(f"Vulkan: {vk}")
if "NVIDIA" not in vk and "L4" not in vk: bitir("HATA")
sh("pip -q install plyfile pycolmap")
sys.path.insert(0, str(GD / "betikler_koridor"))
import numpy as np  # noqa: E402
import pycolmap  # noqa: E402
import unity_ply  # noqa: E402

# --- Ön denetim
eski_model = C2 / SPo / "sparse" / json.load(open(C2 / SPo / "map.json"))["models"][0]["model"]
gerek = [C2 / "frames_1080", eski_model, GD / "derslik4_koridor/logs/hizalama.json", BB / "birlestir_b2k.json",
         SS / "outputs/sinif_b2", GD7 / "spirula_koridor/outputs/koridor_b2", Path("/content/bt/birlestir_b3.py")]
yok = [str(g) for g in gerek if not g.exists()]
say(f"ön denetim: eksik {yok or 'yok'}; eski model {eski_model.relative_to(GD)}")
if yok: bitir("HATA")

# --- 0. Tanı: kürsü çevresini gören kameralar (eski SfM ve Spirula SfM), Unity çerçevesinde
def eski_unity():
    """Eski SfM dünyası -> Unity: X_u = F (Rl (2,10 Me (x - oe)) + dl) (birlestir.py zinciri)."""
    Me, oe, _, _ = unity_ply.hedef_cerceve(eski_model, 2.10)
    J = json.loads((GD / "derslik4_koridor/logs/hizalama.json").read_text()); Rl, dl = np.array(J["yatay"]["Rl"]), np.array(J["yatay"]["dl"])
    F = 212.51 / 210.0
    return (lambda X: ((2.10 * (np.asarray(X) - oe) @ Me.T) @ Rl.T + dl) * F), (lambda V: (np.asarray(V) @ Me.T) @ Rl.T)


def spirula_unity():
    """Spirula sınıf SfM dünyası -> train (sinif_b2 scene_transform) -> Unity (birlestir_b2k.json)."""
    w = json.loads(next((SS / "outputs/sinif_b2").rglob("scene_transform.json")).read_text())["world_from_train"]
    s, R, t = float(w["scale"]), np.array(w["rotation"]["matrix_3x3"]), np.array(w["translation"])
    J = json.loads((BB / "birlestir_b2k.json").read_text())["sinif"]; g, Q, d = J["g"], np.array(J["Q"]), np.array(J["d"])
    return (lambda X: g * (((np.asarray(X) - t) @ R) / s) @ Q.T + d), (lambda V: (np.asarray(V) @ R) @ Q.T)


def kapsama(model, donus):
    r = pycolmap.Reconstruction(str(model)); P, Vd = donus
    ims = [im for im in r.images.values() if im.has_pose]
    C = P(np.array([im.projection_center() for im in ims]))
    ileri = Vd(np.array([im.cam_from_world().rotation.matrix()[2] for im in ims])); ileri /= np.linalg.norm(ileri, axis=1, keepdims=True)
    k = np.array(KURSU); v = k - C; dist = np.linalg.norm(v, axis=1); aci = np.degrees(np.arccos(np.clip((v / dist[:, None] * ileri).sum(1), -1, 1)))
    yakin = np.linalg.norm((C - k)[:, [0, 2]], axis=1) < 3
    bakan = (aci < 35) & (dist > 1) & (dist < 6)
    yakin_bakan = bakan & (dist < 3)
    return {"kamera": len(ims), "kursuye_3m_yakin": int(yakin.sum()), "kursuye_bakan_1_6m": int(bakan.sum()), "kursuye_bakan_1_3m": int(yakin_bakan.sum()),
            "kamera_y_medyan_m": float(np.median(C[:, 1]))}


tani = {"eski_sfm": kapsama(eski_model, eski_unity()),
        "spirula_sfm": kapsama(max([p.parent for p in (SS / "sparse").rglob("images.bin")], key=lambda p: pycolmap.Reconstruction(str(p)).num_reg_images()), spirula_unity())}
say(f"TANI kürsü kapsaması: {json.dumps(tani)}")
(LOGS / "tani.json").write_text(json.dumps(tani, indent=1)); drive_gunluk()

# --- 1. Veri: eski kareler + eski seyrek model
V = W / "sinif"
if not (V / "sparse" / "0").exists():
    shutil.copytree(eski_model, V / "sparse" / "0", ignore=shutil.ignore_patterns("*.db*"))
if not (V / "images").exists():
    t = time.time(); shutil.copytree(C2 / "frames_1080", V / "images"); say(f"kareler kopyalandı {(time.time() - t) / 60:.1f} dk")
r = pycolmap.Reconstruction(str(V / "sparse" / "0"))
eksik = [im.name for im in r.images.values() if not (V / "images" / im.name).exists()]
cam = next(iter(r.cameras.values()))
say(f"veri: {r.num_reg_images()} kare, {len(r.points3D):,} nokta, kamera {cam.model} {cam.width}x{cam.height}; diskte eksik {len(eksik)} {eksik[:3]}")
if eksik: bitir("HATA")

# --- 2. Derinlik + yüzey yönü, 3. eğitim (B2 bayrakları)
kos("geometri_sinif", [PROG, "geometry", V, "--depth"])
yerel = W / "outputs"; devam = []
yedek = DRIVE / "outputs_yedek" / f"sinif_{ETK}"
if not (LOGS / "egitim_sinif.bitti").exists() and yedek.is_dir():
    ck = [c for c in sorted(yedek.glob("step-*.ckpt")) if (c / "state.tar").exists() and (c / "splat.ply").exists()]
    if ck:
        hd = yerel / f"sinif_{ETK}"; hd.mkdir(parents=True, exist_ok=True)
        for f in yedek.iterdir():
            if f.is_file(): shutil.copy(f, hd / f.name)
        shutil.copytree(ck[-1], hd / ck[-1].name, dirs_exist_ok=True); devam = ["--resume", hd / ck[-1].name]; say(f"sürdürülüyor -> {ck[-1].name}")
kos("egitim_sinif", [PROG, "train", "3dgs", *devam, "--data", V, "--colmap-recon-dir", "sparse/0", "--output-dir-prefix", yerel,
                     "--output-dir-name", f"sinif_{ETK}", "--quality", "ultra", "--cap-max", BUTCE,
                     "--calib-correction", "accurate", "--calib-warp-parallax", "1", "--floater-suppression", "moderate",
                     "--primitive", "mip", "--view-sampling", "deficit", "--depth-supervision-weight", "0.02",
                     "--eval-mode", "interval", "--eval-interval", "10", "--eval-lpips", "1", "--save-eval-images", "1"],
    bitis=yerel / f"sinif_{ETK}" / "metrics.json")
anah = ["avg_psnr", "avg_ssim", "avg_lpips_alex", "avg_cc_psnr", "avg_cc_ssim", "avg_cc_lpips_alex", "avg_alcc_psnr", "avg_alcc_ssim", "avg_alcc_lpips_alex", "num_eval_images"]
ozet = {"tani": tani}
for ad, p in (("b3", yerel / f"sinif_{ETK}" / "metrics.json"), ("b2", SS / "outputs/sinif_b2/metrics.json"), ("asil", SS / "outputs/sinif_ultra/metrics.json")):
    m = json.loads(p.read_text()); ozet[ad] = {k: m.get(k) for k in anah}
say(f"sınıf test (gerçek karelere göre; B3'ün test kareleri farklı: eski 1500 karenin her 10.'u): {json.dumps({k: ozet[k] for k in ('b3', 'b2', 'asil')})}")
shutil.copytree(yerel / f"sinif_{ETK}", SS / "outputs" / f"sinif_{ETK}", dirs_exist_ok=True); say("Drive'a kopyalandı -> spirula_sinif/outputs/sinif_b3")
(LOGS / "ozet.json").write_text(json.dumps(ozet, indent=1)); drive_gunluk()

# --- 4. Birleştirme
kos("birlestir", [sys.executable, "-u", "/content/bt/birlestir_b3.py"])
say(sh(f"tail -12 '{BB}/birlestir.log'"))
bitir("TAMAM")
