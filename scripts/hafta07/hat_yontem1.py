"""Yöntem 1: önem tabanlı budama + Spirula ince ayarı (sınıf ve koridor ayrı ayrı, sonra birlestir_spirula.py).

Colab L4 (Vulkan + gsplat). Arka planda başlat; günlük Drive spirula_birlesik/yontem1/logs/hat.log.
Her model için:
  1. Veri: kareler aynı ayarlarla yeniden çıkarılır (sam extract; adlar kaynak kare numarasıdır), seyrek model Drive'dan.
     Seyrek modeldeki tüm kare adları diskte olmalı; yoksa durur.
  2. Önem skoru (LightGaussian'ın küresel önemi): her eğitim kamerasında (yarı çözünürlük) Gaussian'ın karıştırma
     ağırlıklarının (T·alfa) piksel toplamı, kameralar üzerinden toplanır, x (hacim / hacim_%90)^0.1. En yüksek BUTCE tanesi tutulur.
  3. İnce ayar: spirula train --init-ply budanmış.ply, aynı ayarlar (ultra, calib accurate, floater mild, aynı test bölmesi),
     --cap-max BUTCE (sayı artmaz), ADIM adım. Test ölçümü (metrics.json) gerçek karelere göre; asıl modelle karşılaştırılır.
Sonra: ETIKET=y1 ile birlestir_spirula.py (aynı hizalama, kapı ve temizlik) -> spirula_birlesik/*_y1_unity.ply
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
W = Path("/content/y1"); PROG = W / "bin" / "spirula"; LOGS = W / "logs"
GD = Path("/content/drive/MyDrive/Hafta 6 Çalışmaları")   # videolar, betikler_koridor
GD7 = Path("/content/drive/MyDrive/Hafta 7 Çalışmaları")  # Spirula modelleri ve çıktılar
DRIVE = GD7 / "spirula_birlesik" / "yontem1"
ADIM = 10_000
MODELLER = [  # ad, Drive klasörü, seyrek klasör, asıl çıktı, bütçe, videolar (ad, desen, ek, adım)
    ("sinif", GD7 / "spirula_sinif", "sparse", "sinif_ultra", 800_000,
     [("p1", "derslik4_*ekim2_part1.mov", ["--end", "17:13"], 12), ("p2", "derslik4_*ekim2_part2.mov", ["--start", "2"], 12)]),
    ("koridor", GD7 / "spirula_koridor", "sparse_koridor", "koridor_ultra", 600_000,
     [("k", "derslik4_koridor_*ekim2.mov", [], 8)]),
]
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
    while True:
        time.sleep(120); drive_gunluk()


def bitir(durum):
    say(f"HAT {durum} (toplam {(time.time() - T0) / 60:.1f} dk)")
    (LOGS / "durum.json").write_text(json.dumps({"durum": durum, "dk": round((time.time() - T0) / 60, 1)}))
    drive_gunluk(); sys.exit(0 if durum == "TAMAM" else 1)


def kos(ad, cmd, bitis=None):
    """bitis: oluşunca süreci durduran dosya (Spirula eğitim sonunda görüntüleyiciyi açık tutuyor)."""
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

# --- Kurulum: Vulkan + Spirula + gsplat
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
yardim = sh(f"{PROG} train --help-all"); (LOGS / "train_help_all.txt").write_text(yardim)
ek_bayrak = ["--init-ply-add-points", "0"] if "init-ply-add-points" in yardim or "init_ply_add_points" in yardim else []
say(f"init-ply ek bayrak: {ek_bayrak or 'yok'}")
sh("pip -q install plyfile pycolmap gsplat")
sys.path.insert(0, str(GD / "betikler_koridor"))
import numpy as np  # noqa: E402
import pycolmap  # noqa: E402
import torch  # noqa: E402
from gsplat import rasterization  # noqa: E402
from plyfile import PlyData, PlyElement  # noqa: E402


def skor_hesapla(ply, model):
    t = PlyData.read(str(ply))["vertex"].data; N = len(t); dev = "cuda"
    T = lambda a: torch.from_numpy(np.ascontiguousarray(a, dtype=np.float32)).to(dev)  # noqa: E731
    means = T(np.c_[t["x"], t["y"], t["z"]]); quats = T(np.c_[t["rot_0"], t["rot_1"], t["rot_2"], t["rot_3"]])
    sc = np.exp(np.c_[t["scale_0"], t["scale_1"], t["scale_2"]].astype(np.float64)); scales = T(sc)
    op = T(1 / (1 + np.exp(-t["opacity"].astype(np.float64))))
    m = torch.ones(N, 1, device=dev, requires_grad=True); top = torch.zeros(N, device=dev)
    r = pycolmap.Reconstruction(str(model)); ims = [im for im in r.images.values() if im.has_pose]
    for i, im in enumerate(ims):
        c = r.cameras[im.camera_id]; fx, fy, cx, cy = c.params[:4]
        M = np.eye(4); M[:3, :3] = im.cam_from_world().rotation.matrix(); M[:3, 3] = im.cam_from_world().translation
        K = np.array([[fx / 2, 0, cx / 2], [0, fy / 2, cy / 2], [0, 0, 1]])
        img, _, _ = rasterization(means, quats, scales, op, m.expand(N, 3), T(M[None]), T(K[None]), c.width // 2, c.height // 2)
        img.sum().backward()
        with torch.no_grad(): top += m.grad[:, 0] / 3; m.grad.zero_()
    hac = np.prod(sc, 1); g = np.clip(hac / np.percentile(hac, 90), 0, 1) ** 0.1
    return t, top.cpu().numpy() * g, len(ims)


ozet = {}
for ad, D, seyrek, asil, butce, videolar in MODELLER:
    V = W / ad; ciktiD = D / "outputs" / f"{ad}_y1"
    # 1. Veri
    for vad, desen, aralik, adim in videolar:
        if not (LOGS / f"kare_{ad}_{vad}.bitti").exists():
            hedef = W / f"{vad}.mov"
            if not hedef.exists():
                k = sorted(GD.glob(desen)); say(f"kopyalanıyor {k[0].name} ({k[0].stat().st_size / 1e9:.1f} GB)"); shutil.copy(k[0], hedef)
        kos(f"kare_{ad}_{vad}", [PROG, "sam", "extract", W / f"{vad}.mov", "-o", V / "images" / vad, "--skip", adim, "--adaptive",
                                  "--scale", "0.5", "-q", "95", *aralik])
    if not (V / "sparse" / "0").exists():
        kaynak = max([p.parent for p in (D / seyrek).rglob("images.bin")], key=lambda p: pycolmap.Reconstruction(str(p)).num_reg_images())
        shutil.copytree(kaynak, V / "sparse" / "0")
    r = pycolmap.Reconstruction(str(V / "sparse" / "0"))
    eksik = [im.name for im in r.images.values() if not (V / "images" / im.name).exists()]
    say(f"{ad}: seyrek modelde {r.num_reg_images()} kare, diskte eksik {len(eksik)} {eksik[:3]}")
    if eksik: bitir("HATA")
    # 2. Önem skoru ve budama
    asil_ply = max((D / "outputs" / asil).rglob("splat.ply"), key=lambda q: q.stat().st_mtime)
    bud = V / f"{ad}_budanmis.ply"
    if not bud.exists():
        t0 = time.time(); t, s, nk = skor_hesapla(asil_ply, V / "sparse" / "0")
        tut = np.argsort(-s)[:butce]; tut.sort()
        PlyData([PlyElement.describe(t[tut], "vertex")], byte_order="<").write(str(bud))
        sifir = int((s <= 0).sum())
        say(f"{ad}: önem skoru {nk} kamera, {(time.time() - t0) / 60:.1f} dk; {len(t):,} -> {butce:,} (%{100 * (1 - butce / len(t)):.0f} atıldı; "
            f"hiç katkısız {sifir:,}; kesim skoru {s[tut].min():.3g})")
        del t, s; torch.cuda.empty_cache()
    # 3. İnce ayar
    yerel = W / "outputs"
    kos(f"egitim_{ad}", [PROG, "train", "3dgs", "--data", V, "--colmap-recon-dir", "sparse/0", "--output-dir-prefix", yerel,
                         "--output-dir-name", f"{ad}_y1", "--quality", "ultra", "--cap-max", butce, "--num-iterations", ADIM,
                         "--init-ply", bud, *ek_bayrak, "--calib-correction", "accurate", "--floater-suppression", "mild",
                         "--eval-mode", "interval", "--eval-interval", "10", "--eval-lpips", "1", "--save-eval-images", "1"],
        bitis=yerel / f"{ad}_y1" / "metrics.json")
    yeni = json.loads((yerel / f"{ad}_y1" / "metrics.json").read_text())
    eski = json.loads(next((D / "outputs" / asil).glob("metrics.json")).read_text())
    anah = ["avg_psnr", "avg_ssim", "avg_lpips_alex", "avg_alcc_psnr", "avg_alcc_ssim", "avg_alcc_lpips_alex", "num_eval_images"]
    ozet[ad] = {"asil": {k: eski.get(k) for k in anah}, "y1": {k: yeni.get(k) for k in anah}, "butce": butce}
    say(f"{ad} test (gerçek karelere göre): asıl {ozet[ad]['asil']} | yöntem 1 {ozet[ad]['y1']}")
    shutil.copytree(yerel / f"{ad}_y1", ciktiD, dirs_exist_ok=True); say(f"{ad}: Drive'a kopyalandı -> {ciktiD.relative_to(GD7)}")
    (LOGS / "ozet.json").write_text(json.dumps(ozet, indent=1)); drive_gunluk()
    for vad, *_ in videolar: (W / f"{vad}.mov").unlink(missing_ok=True)

# --- Birleştirme (aynı hizalama, kapı, temizlik)
os.environ["ETIKET"] = "y1"
kos("birlestir", [sys.executable, "-u", "/content/bt/birlestir_spirula.py"])
say(sh(f"tail -6 '{GD7}/spirula_birlesik/birlestir.log'"))
bitir("TAMAM")
