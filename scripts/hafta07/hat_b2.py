"""B2: B1 ile aynı bütçe (sınıf 800 bin, koridor 400 bin) ve aynı veri; netlik ve havada asılı Gaussian'lar için ek ayarlar.

Colab L4 (Vulkan). Günlük Drive Hafta 7 Çalışmaları/spirula_birlesik/b2/logs/hat.log.
B1'den farklar:
  - spirula geometry --depth: her kare için yapay zekâ derinlik ve yüzey yönü haritası (MoGe); eğitimde
    --depth-supervision-weight 0.02 (normal denetimi varsayılan 0.01, haritalar varken kendiliğinden devreye girer)
  - --calib-warp-parallax 1 (yakın/uzak içerik için kamera konumu düzeltmesi)
  - --primitive mip (mesafeye göre örtüşme/titreme azaltma)
  - --view-sampling deficit (az görünen bölgelere ağırlık)
  - --floater-suppression moderate (B1'de mild; kürsü çevresindeki havada asılı, açıya göre değişen Gaussian'lar için)
Birleştirme: ETIKET=b2, CIKIS_EK=_b2k (16.11 kırpma kuralı).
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
W = Path("/content/b2"); PROG = W / "bin" / "spirula"; LOGS = W / "logs"
GD = Path("/content/drive/MyDrive/Hafta 6 Çalışmaları")   # videolar, betikler_koridor
GD7 = Path("/content/drive/MyDrive/Hafta 7 Çalışmaları")  # Spirula modelleri ve çıktılar
DRIVE = GD7 / "spirula_birlesik" / "b2"
MODELLER = [  # ad, Drive klasörü, seyrek klasör, asıl çıktı, bütçe, videolar (ad, desen, ek, adım)
    ("sinif", GD7 / "spirula_sinif", "sparse", "sinif_ultra", 800_000,
     [("p1", "derslik4_*ekim2_part1.mov", ["--end", "17:13"], 12), ("p2", "derslik4_*ekim2_part2.mov", ["--start", "2"], 12)]),
    ("koridor", GD7 / "spirula_koridor", "sparse_koridor", "koridor_ultra", 400_000,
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
    n = 0
    while True:
        time.sleep(120); drive_gunluk(); n += 1
        if n % 10 == 0 and (W / "outputs").is_dir():   # 20 dk'da bir eğitim çıktıları (sanal makine değişirse kaybolmasın)
            subprocess.run(["rsync", "-a", f"{W}/outputs/", f"{DRIVE}/outputs_yedek/"], check=False)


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
sh("pip -q install plyfile pycolmap")
sys.path.insert(0, str(GD / "betikler_koridor"))
import pycolmap  # noqa: E402


ETK = "b2"
# --- Ön denetim: birleştirme girdileri ve güncel betik (koşu sonunda sürpriz olmasın)
bt = Path("/content/bt/birlestir_spirula.py")
gerek = [GD / "birlesik/birlesik_sinif1440_koridor_unity.ply", GD / "derslik4_koridor/logs/kapi.json",
         GD / "derslik4_koridor/logs/hizalama.json", GD / "derslik4_cekim2", GD / "betikler_koridor/unity_ply.py",
         GD7 / "spirula_sinif/outputs/sinif_ultra", GD7 / "spirula_koridor/outputs/koridor_ultra", GD7 / "spirula_koridor/sparse_ortak"]
yok = [str(g) for g in gerek if not g.exists()]
if not bt.exists() or "Hafta 7" not in bt.read_text(): yok.append(f"{bt} (Hafta 7 yollu sürüm değil)")
say(f"ön denetim: eksik {yok or 'yok'}")
if yok: bitir("HATA")
ozet = {}
for ad, D, seyrek, asil, butce, videolar in MODELLER:
    V = W / ad; ciktiD = D / "outputs" / f"{ad}_{ETK}"
    # 1. Veri (asıl koşuyla aynı kareler ve seyrek model)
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
    for vad, *_ in videolar: (W / f"{vad}.mov").unlink(missing_ok=True)
    # 1b. Derinlik + yüzey yönü haritaları
    kos(f"geometri_{ad}", [PROG, "geometry", V, "--depth"])
    say(f"{ad} geometri: normals {len(list((V / 'normals').rglob('*.*')))} dosya, depths {len(list((V / 'depths').rglob('*.*')))} dosya")
    if not any((V / "depths").rglob("*.*")): say("HATA derinlik haritası yok"); bitir("HATA")
    # 2. Eğitim (asıl ayarlar, yalnız bütçe farklı)
    yerel = W / "outputs"
    devam = []   # sanal makine kapandıysa Drive yedeğindeki son kayıt noktasından sürdür (state.tar varsa)
    yedek = DRIVE / "outputs_yedek" / f"{ad}_{ETK}"
    if not (LOGS / f"egitim_{ad}.bitti").exists() and yedek.is_dir():
        ck = [c for c in sorted(yedek.glob("step-*.ckpt")) if (c / "state.tar").exists() and (c / "splat.ply").exists()]
        if ck:
            hedefD = yerel / f"{ad}_{ETK}"; hedefD.mkdir(parents=True, exist_ok=True)
            for f in yedek.iterdir():
                if f.is_file(): shutil.copy(f, hedefD / f.name)
            shutil.copytree(ck[-1], hedefD / ck[-1].name, dirs_exist_ok=True)
            devam = ["--resume", hedefD / ck[-1].name]; say(f"{ad}: sürdürülüyor -> {ck[-1].name}")
    kos(f"egitim_{ad}", [PROG, "train", "3dgs", *devam, "--data", V, "--colmap-recon-dir", "sparse/0", "--output-dir-prefix", yerel,
                         "--output-dir-name", f"{ad}_{ETK}", "--quality", "ultra", "--cap-max", butce,
                         "--calib-correction", "accurate", "--calib-warp-parallax", "1", "--floater-suppression", "moderate",
                         "--primitive", "mip", "--view-sampling", "deficit", "--depth-supervision-weight", "0.02",
                         "--eval-mode", "interval", "--eval-interval", "10", "--eval-lpips", "1", "--save-eval-images", "1"],
        bitis=yerel / f"{ad}_{ETK}" / "metrics.json")
    yeni = json.loads((yerel / f"{ad}_{ETK}" / "metrics.json").read_text())
    eski = json.loads(next((D / "outputs" / asil).glob("metrics.json")).read_text())
    anah = ["avg_psnr", "avg_ssim", "avg_lpips_alex", "avg_alcc_psnr", "avg_alcc_ssim", "avg_alcc_lpips_alex", "num_eval_images"]
    ozet[ad] = {"asil": {k: eski.get(k) for k in anah}, ETK: {k: yeni.get(k) for k in anah}, "butce": butce}
    say(f"{ad} test (gerçek karelere göre): asıl {ozet[ad]['asil']} | {ETK} {ozet[ad][ETK]}")
    say(f"{ad} çıktılar: " + sh(f"find {yerel}/{ad}_{ETK} -maxdepth 2 -name '*.ply' | xargs -r ls -la"))
    shutil.copytree(yerel / f"{ad}_{ETK}", ciktiD, dirs_exist_ok=True); say(f"{ad}: Drive'a kopyalandı -> {ciktiD.relative_to(GD7)}")
    (LOGS / "ozet.json").write_text(json.dumps(ozet, indent=1)); drive_gunluk()

# --- Birleştirme (aynı hizalama, kapı, temizlik)
os.environ["ETIKET"] = ETK; os.environ["CIKIS_EK"] = f"_{ETK}k"
kos("birlestir", [sys.executable, "-u", "/content/bt/birlestir_spirula.py"])
say(sh(f"tail -10 '{GD7}/spirula_birlesik/birlestir.log'"))
bitir("TAMAM")
