"""Hafta 8 · Derslik 3 + koridor (01.12.2026 çekimi): maksimum görsel kalite hattı (Colab L4).

Kullanım: python3 hat_h8.py <is>     is = duman | sinif | koridor
  duman   : uçtan uca kısa deneme (80 kare + 12 fotoğraf, 1500 adım) — bayrakları, VRAM'i ve adım süresini ölçer
  sinif   : Derslik 3 videosu (18,75 dk) + 1× fotoğraflar
  koridor : koridor videosu (2,78 dk), yalnız video

Yöntem
  1. Video analizi (her kare: keskinlik = Laplace varyansı, hareket = optik akış, 4K px/kare).
  2. Kare seçimi: video, birikimli harekete göre N eşit kutuya bölünür (durulan yerlerden az, hareketli yerlerden
     çok kare); her kutudan hareketi eşiğin (15 px/kare) altındaki en keskin kare alınır. Her 10. kare test karesi.
  3. Kareler 4K kaynaktan iki boyda çıkarılır: SfM için 1920x1080, eğitim için 2560x1440 (lanczos).
  4. SfM (hafta 5-6'nın en iyisi): COLMAP 4.2.1 LoMa + sequential (döngü tespiti, bu çekimin LoMa sözlük ağacı)
     + incremental. Tüm kareler (test dahil) SfM'e girer, test kareleri eğitime girmez.
  5. Fotoğraflar (yalnız sınıf): Display-P3 -> sRGB, bulanık olanlar elenir; SfM için 2016x1512, eğitim için
     4032x3024 (özgün). Ayrı kamera (EXIF'ten odak önbilgisi), video modeline image_registrator ile eklenir,
     sonra point_triangulator + bundle_adjuster. Az noktalı / yüksek hatalı fotoğraflar atılır.
  6. Modeller eğitim boyuna ölçeklenir (kamera iç parametreleri + 2B noktalar), test/eğitim ayrımı dosya adındadır
     (`_eval` / `_train`, Spirula --eval-mode filename) -> A (yalnız video) ve B (video + fotoğraf) aynı video test
     karelerinde karşılaştırılır.
  7. Spirula eğitimi (hafta 7-8'in en iyi ayarları; Gaussian ve adım sayısı Drive'daki ayar dosyasından).
Günlük: Drive "Hafta 8 Çalışmaları/derslik3/<is>/logs/hat.log"
"""
import csv
import io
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
from pathlib import Path

import numpy as np

IS = sys.argv[1]
assert IS in ("duman", "sinif", "koridor"), IS
H8 = Path("/content/drive/MyDrive/Hafta 8 Çalışmaları"); CEK = H8 / "cekimler"; BT = H8 / "betikler"
VIDEO = CEK / ("A001_12011234_C002.mov" if IS == "koridor" else "A001_12011214_C001.mov")
FOTO = CEK / "Fotograflar"
FOTOLU = IS in ("duman", "sinif")
DRIVE = H8 / "derslik3" / IS
ROOT = Path("/content/h8w"); W = ROOT / IS; LOGS = W / "logs"
COLMAP = "/content/colmap/bin/colmap"; PROG = "/content/h8/bin/spirula"; CUDA = "/usr/local/cuda-12.8"
N_KARE = {"duman": 80, "sinif": 1500, "koridor": 450}[IS]
TEST_ADIM = 10
SFM_V, EGT_V = (1920, 1080), (2560, 1440)   # video kareleri: SfM / eğitim
SFM_F, EGT_F = (2016, 1512), (4032, 3024)   # fotoğraflar: SfM / eğitim (özgün)
SEED = ["--default_random_seed", "1"]
EGITIM = ["--quality", "ultra", "--calib-correction", "accurate", "--calib-warp-parallax", "1",
          "--floater-suppression", "moderate", "--primitive", "mip", "--view-sampling", "deficit",
          "--depth-supervision-weight", "0.02", "--eval-mode", "filename", "--eval-lpips", "1",
          "--save-eval-images", "1", "--disable-viewer", "1"]
VARSAYILAN = {"duman": {"duman_B": {"cap": 6000000, "adim": 1500}},
              "sinif": {"sinif_B": {"cap": 6000000, "adim": 100000}, "sinif_A": {"cap": 6000000, "adim": 100000}},
              "koridor": {"koridor": {"cap": 3000000, "adim": 60000}}}[IS]
T0 = time.time(); TEPE = {"vram": 0, "ram": 0}
for d in (LOGS, DRIVE / "logs"):
    d.mkdir(parents=True, exist_ok=True)


def say(m):
    s = f"[{time.strftime('%d.%m %H:%M:%S')} UTC +{(time.time() - T0) / 60:6.1f} dk] {m}"
    print(s, flush=True)
    with open(LOGS / "hat.log", "a", encoding="utf-8") as f:
        f.write(s + "\n")


def sh(c):
    r = subprocess.run(c, shell=True, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


def drive_gunluk():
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
        if n % 24 == 0:
            drive_gunluk()
        if n % 240 == 0 and (W / "outputs").is_dir():  # 20 dk'da bir kontrol noktası yedeği
            subprocess.run(["rsync", "-a", "--exclude", "eval*", "--exclude", "images_*", f"{W}/outputs/", f"{DRIVE}/outputs_yedek/"], check=False)


def bitir(durum):
    say(f"HAT {durum} (toplam {(time.time() - T0) / 60:.1f} dk)")
    (LOGS / "durum.json").write_text(json.dumps({"durum": durum, "dk": round((time.time() - T0) / 60, 1)}))
    drive_gunluk()
    sys.exit(0 if durum == "TAMAM" else 1)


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
OZET_P = LOGS / "ozet.json"
OZET = json.loads(OZET_P.read_text()) if OZET_P.exists() else {}


def ozet(k, v):
    OZET[k] = v
    OZET_P.write_text(json.dumps(OZET, indent=1, ensure_ascii=False))


def kos(ad, cmd, env=None, bitis=None, kritik=True):
    """Bir aşamayı çalıştırır: süre, tepe VRAM (GPU toplamı) ve RAM (sistem) kaydedilir; biten aşama atlanır."""
    isaret = LOGS / f"{ad}.bitti"
    if isaret.exists():
        say(f"{ad}: daha önce bitti, atlandı"); return json.loads(isaret.read_text())
    say(f"{ad} başladı: {' '.join(map(str, cmd))[:400]}")
    t = time.time(); lg = LOGS / f"{ad}.log"; dur = False; son = time.time(); TEPE.update(vram=0, ram=0)
    with open(lg, "a") as f:
        p = subprocess.Popen(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, cwd=W, env=env or SENV)
        while p.poll() is None:
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                if bitis and not dur and bitis.exists():
                    time.sleep(30); p.send_signal(signal.SIGINT); dur = True; say(f"  {ad}: {bitis.name} yazıldı, süreç durduruldu")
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


def model_analiz(d):
    out = sh(f"LD_LIBRARY_PATH='{CENV['LD_LIBRARY_PATH']}' {COLMAP} model_analyzer --path '{d}'")
    def al(rx, tip=float):
        m = re.search(rx, out)
        return tip(m.group(1)) if m else None
    return {"kamera_kayitli": al(r"Registered images:\s*(\d+)", int), "nokta": al(r"Points:\s*(\d+)", int),
            "gozlem": al(r"Observations:\s*(\d+)", int), "iz_uzunlugu": al(r"Mean track length:\s*([\d.]+)"),
            "reproj_px": al(r"Mean reprojection error:\s*([\d.]+)")}


def en_buyuk_model(sparse):
    ms = [(model_analiz(d), d) for d in sorted(p for p in sparse.iterdir() if p.is_dir())]
    ms.sort(key=lambda x: -(x[0]["kamera_kayitli"] or 0))
    return ms


# ---------------------------------------------------------------- COLMAP metin modeli (yalnız iç parametre ve 2B nokta)
def metin_oku(d):
    cams, imgs, pts = {}, {}, {}
    for ln in open(d / "cameras.txt"):
        if ln.startswith("#") or not ln.strip():
            continue
        a = ln.split(); cams[int(a[0])] = [a[1], int(a[2]), int(a[3]), [float(x) for x in a[4:]]]
    lines = [ln.rstrip("\n") for ln in open(d / "images.txt") if not ln.startswith("#")]
    i = 0
    while i < len(lines):
        if not lines[i].strip():
            i += 1; continue
        a = lines[i].split(); b = lines[i + 1].split() if i + 1 < len(lines) else []
        imgs[int(a[0])] = {"l1": a, "xy": np.array(b, float).reshape(-1, 3) if b else np.zeros((0, 3))}
        i += 2
    for ln in open(d / "points3D.txt"):
        if ln.startswith("#") or not ln.strip():
            continue
        a = ln.split(); pts[int(a[0])] = float(a[7])
    return cams, imgs, pts


def metin_olcekle(src, dst, boy):
    """src metin modelini dst'ye yazar; her kamera (genişlik -> boy[genişlik]) ölçeğine getirilir. rigs/frames aynen kopyalanır."""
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
            W2, H2 = boy[w]; s = W2 / w
            if abs(H2 / h - s) > 1e-6:
                raise SystemExit(f"en-boy oranı uyuşmuyor {w}x{h} -> {W2}x{H2}")
            p = [float(x) for x in a[4:]]
            if model in ("OPENCV", "PINHOLE", "FULL_OPENCV"):
                p[:4] = [v * s for v in p[:4]]
            elif model in ("SIMPLE_RADIAL", "SIMPLE_PINHOLE", "RADIAL"):
                p[:3] = [v * s for v in p[:3]]
            else:
                raise SystemExit(f"desteklenmeyen kamera {model}")
            olc[cid] = s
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
            a = ln.split(); s = olc[int(a[8])]
            o.write(ln + "\n")
            b = lines[i + 1].split() if i + 1 < len(lines) else []
            out = []
            for k in range(0, len(b), 3):
                out += [repr(float(b[k]) * s), repr(float(b[k + 1]) * s), b[k + 2]]
            o.write(" ".join(out) + "\n"); i += 2
    return olc


def colmap(ad, *args, kritik=True):
    return kos(ad, [COLMAP, *args], env=CENV, kritik=kritik)


# ---------------------------------------------------------------- 0. Hazırlık
W.mkdir(parents=True, exist_ok=True)
threading.Thread(target=izleyici, daemon=True).start()
say(f"İŞ={IS} | GPU {sh('nvidia-smi --query-gpu=name,memory.total --format=csv,noheader')} | RAM {sh('free -g | sed -n 2p')} | video {VIDEO.name}")
for g in (COLMAP, PROG, VIDEO):
    if not Path(g).exists():
        say(f"HATA eksik: {g}"); bitir("HATA")
import cv2  # noqa: E402

# ---------------------------------------------------------------- 1. Video analizi + kare seçimi
SFM_IMG, EGT_IMG = W / "sfm_img", W / "egitim"
AN = LOGS / "video_analiz"; AN.mkdir(exist_ok=True)
p = json.loads(sh(f"ffprobe -v error -select_streams v:0 -show_entries stream=width,height,avg_frame_rate,nb_frames:format=duration -of json '{VIDEO}'"))
a, b = p["streams"][0]["avg_frame_rate"].split("/"); FPS = int(a) / int(b); SURE = float(p["format"]["duration"])
ESIK = round(15 * 30 / FPS, 2)
V = W / "video.mov"
if not (LOGS / "kareler.bitti").exists():
    if not V.exists() or V.stat().st_size != VIDEO.stat().st_size:
        t = time.time(); shutil.copy(VIDEO, V); say(f"video kopyalandı: {V.stat().st_size / 1e9:.2f} GB, {(time.time() - t) / 60:.1f} dk")
    if IS == "duman":
        secim = list(range(1800, 1800 + N_KARE * 24, 24)); bilgi = {"yontem": "duman: 60. sn'den itibaren her 24. kare"}
    else:
        kos("analiz", [sys.executable, "-u", BT / "derslik3" / "video_analiz.py", V, AN, "3840"])
        z = np.load(AN / "video_olcutleri.npz"); sharp, motion = z["sharp"], z["motion"]
        m = np.asarray(motion, float); s = np.asarray(sharp, float); n = len(m)
        med = float(np.median(m[m > 0])) if (m > 0).any() else 1.0
        w = np.clip(m, 0, 3 * med) + 0.25 * med   # durunca da az da olsa kare gelsin; aşırı hızlı anlar baskın olmasın
        c = np.concatenate([[0.0], np.cumsum(w)])
        kenar = np.searchsorted(c, np.linspace(0, c[-1], N_KARE + 1)); kenar[0] = 0; kenar[-1] = n
        secim = []
        for k in range(N_KARE):
            a_, b_ = int(kenar[k]), int(min(max(kenar[k + 1], kenar[k] + 1), n))
            if a_ >= n:
                break
            ok = np.where(m[a_:b_] < ESIK)[0]
            secim.append(int(a_ + (ok[np.argmax(s[a_:b_][ok])] if len(ok) else np.argmin(m[a_:b_]))))
        secim = sorted(set(secim))
        ms, ss = m[secim], s[secim] / np.median(s)
        bilgi = {"yontem": "birikimli hareket kutuları + kutuda eşik altı en keskin", "N_istenen": N_KARE, "N": len(secim),
                 "video_kare": n, "fps": FPS, "esik_px": ESIK, "hareket_medyan_px": round(med, 2),
                 "esik_ustu_yuzde": round(float(np.mean(ms >= ESIK) * 100), 1), "keskinlik_0.5_alti_yuzde": round(float(np.mean(ss < 0.5) * 100), 1),
                 "aralik_sn_medyan": round(float(np.median(np.diff(secim))) / FPS, 3), "aralik_sn_p95": round(float(np.percentile(np.diff(secim), 95)) / FPS, 3)}
    ad_l = [f"{i + 1:04d}_{'eval' if i % TEST_ADIM == TEST_ADIM - 1 else 'train'}.jpg" for i in range(len(secim))]
    with open(LOGS / "secilen_kareler.csv", "w", newline="") as f:
        wr = csv.writer(f); wr.writerow(["ad", "video_kare", "sn"]); wr.writerows([(ad_l[i], secim[i], round(secim[i] / FPS, 3)) for i in range(len(secim))])
    bilgi["test"] = sum("_eval" in x for x in ad_l); ozet("kare_secimi", bilgi); say(f"kare seçimi: {json.dumps(bilgi)}")
    # Çıkarma: aynı geçişte iki boy
    for d in (SFM_IMG / "video", EGT_IMG / "video"):
        shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    q = chr(39); sel = "+".join("eq(n" + chr(92) + "," + str(k) + ")" for k in secim)
    (W / "select.txt").write_text("[0:v]select=" + q + sel + q + f",split=2[a][b];[a]scale={SFM_V[0]}:{SFM_V[1]}:flags=lanczos[c1];[b]scale={EGT_V[0]}:{EGT_V[1]}:flags=lanczos[c2]")
    kos("cikarma", ["ffmpeg", "-v", "error", "-y", "-threads", "0", "-i", V, "-filter_complex_script", W / "select.txt",
                    "-map", "[c1]", "-fps_mode", "passthrough", "-q:v", "2", SFM_IMG / "video" / "%04d.jpg",
                    "-map", "[c2]", "-fps_mode", "passthrough", "-q:v", "2", EGT_IMG / "video" / "%04d.jpg"])
    for d in (SFM_IMG / "video", EGT_IMG / "video"):
        fl = sorted(d.glob("*.jpg"))
        if len(fl) != len(secim):
            say(f"HATA kare sayısı {d}: {len(fl)} != {len(secim)}"); bitir("HATA")
        for f, ad in zip(fl, ad_l):
            f.rename(d / ad)
    (LOGS / "kareler.bitti").write_text("1"); V.unlink(missing_ok=True)
VID_AD = sorted(x.name for x in (SFM_IMG / "video").glob("*.jpg"))
say(f"video kareleri: {len(VID_AD)} (test {sum('_eval' in x for x in VID_AD)})")

# ---------------------------------------------------------------- 2. Fotoğraflar (sRGB, bulanık eleme, iki boy)
FOTO_AD = []
if FOTOLU:
    if not (LOGS / "foto.bitti").exists():
        from PIL import Image, ImageCms, ImageOps
        srgb = ImageCms.createProfile("sRGB")
        fl = sorted(FOTO.glob("*.JPG")) + sorted(FOTO.glob("*.jpg"))
        if IS == "duman":
            fl = fl[:12]
        kay = []
        for f in fl:
            im = Image.open(f); icc = im.info.get("icc_profile"); im = ImageOps.exif_transpose(im).convert("RGB")
            prof = ""
            if icc:
                try:
                    pr = ImageCms.ImageCmsProfile(io.BytesIO(icc)); prof = ImageCms.getProfileDescription(pr).strip()
                    im = ImageCms.profileToProfile(im, pr, srgb, outputMode="RGB")
                except Exception as e:
                    prof = f"donusturulemedi: {e}"
            g = cv2.cvtColor(np.asarray(im.resize((1008, 756), Image.LANCZOS)), cv2.COLOR_RGB2GRAY)
            kay.append({"dosya": f.name, "im": im, "keskinlik": float(cv2.Laplacian(g, cv2.CV_32F).var()), "icc": prof, "boyut": im.size})
        med = float(np.median([k["keskinlik"] for k in kay]))
        kabul = [k for k in kay if k["keskinlik"] >= 0.4 * med and k["boyut"] == EGT_F]
        red = [(k["dosya"], round(k["keskinlik"] / med, 2), k["boyut"]) for k in kay if k not in kabul]
        for d in (SFM_IMG / "foto", EGT_IMG / "foto"):
            shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
        for i, k in enumerate(kabul):
            ad = f"{Path(k['dosya']).stem}_{'eval' if i % TEST_ADIM == TEST_ADIM - 1 else 'train'}.jpg"
            k["im"].save(EGT_IMG / "foto" / ad, quality=95, subsampling=0)
            k["im"].resize(SFM_F, Image.LANCZOS).save(SFM_IMG / "foto" / ad, quality=95)
            k["im"] = None
        ozet("foto", {"toplam": len(kay), "kabul": len(kabul), "bulanik_red": red, "keskinlik_medyan": round(med, 1),
                      "icc": sorted(set(k["icc"] for k in kay)), "test": sum(i % TEST_ADIM == TEST_ADIM - 1 for i in range(len(kabul)))})
        say(f"fotoğraflar: {json.dumps({k: v for k, v in OZET['foto'].items()})}")
        (LOGS / "foto.bitti").write_text("1")
    FOTO_AD = sorted(x.name for x in (SFM_IMG / "foto").glob("*.jpg"))
(W / "liste_video.txt").write_text("".join(f"video/{x}\n" for x in VID_AD))
(W / "liste_foto.txt").write_text("".join(f"foto/{x}\n" for x in FOTO_AD))

# ---------------------------------------------------------------- 3. SfM (GPU kısmı): LoMa çıkarma, sözlük ağacı, eşleştirme
if IS == "koridor":   # sınıfın GPU SfM'i (LoMa ~12 GB VRAM) bitmeden koridorun LoMa çıkarması başlamaz
    sd = ROOT / "sinif" / "logs"; t = time.time()
    while not (sd / "gpu_sfm.bitti").exists() and not (sd / "durum.json").exists() and "hat_h8.py sinif" in sh("ps aux"):
        if time.time() - t > 1800:
            say("sınıf GPU SfM'i bekleniyor"); t = time.time()
        time.sleep(30)
    say("koridor SfM başlıyor")
S = W / "sfm"; S.mkdir(exist_ok=True); DB = S / "video.db"; TREE = S / "vocab_tree_loma.bin"
KELIME, TANIM = ("1024", "100000") if IS == "duman" else ("8192", "400000")
colmap("sfm_cikarma_video", "feature_extractor", "--database_path", DB, "--image_path", SFM_IMG, "--image_list_path", W / "liste_video.txt",
       "--ImageReader.single_camera", "1", "--ImageReader.camera_model", "OPENCV", "--FeatureExtraction.type", "LOMA_B", *SEED)
colmap("sfm_sozluk", "vocab_tree_builder", "--database_path", DB, "--vocab_tree_path", TREE, "--num_visual_words", KELIME,
       "--max_num_descriptors", TANIM, *SEED)
colmap("sfm_eslestirme_video", "sequential_matcher", "--database_path", DB, "--FeatureMatching.type", "LOMA_B",
       "--SequentialMatching.loop_detection", "1", "--SequentialMatching.vocab_tree_path", TREE,
       "--SequentialMatching.loop_detection_period", "10", "--SequentialMatching.loop_detection_num_images", "50", *SEED)


def db_ozet(db):
    con = sqlite3.connect(db)
    r = {"kamera": con.execute("select count(*) from cameras").fetchone()[0], "goruntu": con.execute("select count(*) from images").fetchone()[0],
         "ort_anahtar_nokta": round(con.execute("select avg(rows) from keypoints").fetchone()[0] or 0, 1),
         "dogrulanmis_cift": con.execute("select count(*) from two_view_geometries where rows > 0").fetchone()[0]}
    con.close(); return r


ozet("db_video", db_ozet(DB))
DBF = S / "foto.db"
if FOTOLU:
    if not (LOGS / "sfm_cikarma_foto.bitti").exists():
        shutil.copy(DB, DBF)
    f35 = 26.0; fpx = f35 / 43.2666 * float(np.hypot(*SFM_F))   # iPhone 11 1×: 26 mm (35 mm eşdeğeri) -> piksel
    colmap("sfm_cikarma_foto", "feature_extractor", "--database_path", DBF, "--image_path", SFM_IMG, "--image_list_path", W / "liste_foto.txt",
           "--ImageReader.single_camera", "1", "--ImageReader.camera_model", "OPENCV",
           "--ImageReader.camera_params", f"{fpx:.1f},{fpx:.1f},{SFM_F[0] / 2},{SFM_F[1] / 2},0,0,0,0",
           "--FeatureExtraction.type", "LOMA_B", *SEED)
    colmap("sfm_eslestirme_foto_agac", "vocab_tree_matcher", "--database_path", DBF, "--FeatureMatching.type", "LOMA_B",
           "--VocabTreeMatching.vocab_tree_path", TREE, "--VocabTreeMatching.num_images", "50",
           "--VocabTreeMatching.match_list_path", W / "liste_foto.txt", *SEED)
    colmap("sfm_eslestirme_foto_sira", "sequential_matcher", "--database_path", DBF, "--FeatureMatching.type", "LOMA_B",
           "--SequentialMatching.overlap", "8", "--SequentialMatching.loop_detection", "0", *SEED)
    ozet("db_foto", db_ozet(DBF))
(LOGS / "gpu_sfm.bitti").write_text("1"); drive_gunluk()
subprocess.run(["rsync", "-a", f"{S}/", f"{DRIVE}/sfm/"], check=False)

# Koridor: sınıfın GPU SfM'i bitmeden kendi LoMa çıkarmasına başlamaz (VRAM çakışmasın) -- bu kontrol yukarıda değil,
# koridor sürecinin kendisinde: aşağıdaki mapper CPU'da koşar.

# ---------------------------------------------------------------- 4. Mapper (CPU)
SP = S / "sparse_video"; SP.mkdir(exist_ok=True)
colmap("sfm_mapper", "mapper", "--database_path", DB, "--image_path", SFM_IMG, "--output_path", SP, *SEED)
ms = en_buyuk_model(SP)
ozet("sfm_video", [dict(m, model=d.name) for m, d in ms])
M_VID = ms[0][1]; say(f"SfM video: {json.dumps(ms[0][0])} (model {M_VID.name}; toplam {len(ms)} model)")
if (ms[0][0]["kamera_kayitli"] or 0) < 0.9 * len(VID_AD):
    say(f"UYARI kayıtlı video karesi az: {ms[0][0]['kamera_kayitli']}/{len(VID_AD)}")
subprocess.run(["rsync", "-a", "--exclude", "*.db", f"{S}/", f"{DRIVE}/sfm/"], check=False)

# ---------------------------------------------------------------- 5. Fotoğrafları kaydet + üçgenle + BA + eleme
M_SON = M_VID
if FOTOLU and FOTO_AD:
    R1, R2, R3 = S / "reg", S / "tri", S / "ba"
    for d in (R1, R2, R3):
        d.mkdir(exist_ok=True)
    ok = colmap("foto_kayit", "image_registrator", "--database_path", DBF, "--input_path", M_VID, "--output_path", R1, kritik=False)
    ok = ok and colmap("foto_ucgen", "point_triangulator", "--database_path", DBF, "--image_path", SFM_IMG, "--input_path", R1, "--output_path", R2, kritik=False)
    ok = ok and colmap("foto_ba", "bundle_adjuster", "--input_path", R2, "--output_path", R3, kritik=False)
    if ok:
        T = S / "ba_txt"; T.mkdir(exist_ok=True)
        sh(f"LD_LIBRARY_PATH='{CENV['LD_LIBRARY_PATH']}' {COLMAP} model_converter --input_path '{R3}' --output_path '{T}' --output_type TXT")
        Tv = S / "video_txt"; Tv.mkdir(exist_ok=True)
        sh(f"LD_LIBRARY_PATH='{CENV['LD_LIBRARY_PATH']}' {COLMAP} model_converter --input_path '{M_VID}' --output_path '{Tv}' --output_type TXT")
        cams, imgs, pts = metin_oku(T)
        fstat, red = [], []
        for iid, im in imgs.items():
            ad = im["l1"][9]
            if not ad.startswith("foto/"):
                continue
            pid = im["xy"][:, 2].astype(int); pid = pid[pid >= 0]
            err = float(np.mean([pts[x] for x in pid if x in pts])) if len(pid) else 99.0
            fstat.append((ad, int(len(pid)), round(err, 3)))
            if len(pid) < 100 or err > 2.0:
                red.append(ad)
        kayitli = len(fstat); kabul = kayitli - len(red)
        # video pozları fotoğraflı BA'dan sonra ne kadar oynadı (benzerlik dönüşümüyle hizalı kamera merkezleri)
        def merkezler(ims):
            out = {}
            for im in ims.values():
                a_ = im["l1"]; qw, qx, qy, qz, tx, ty, tz = map(float, a_[1:8])
                R = np.array([[1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
                              [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
                              [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]])
                out[a_[9]] = -R.T @ np.array([tx, ty, tz])
            return out
        try:
            c0 = merkezler(metin_oku(Tv)[1]); c1 = merkezler(imgs); ortak = sorted(set(c0) & set(c1))
            X, Y = np.array([c0[k] for k in ortak]), np.array([c1[k] for k in ortak])
            mx, my = X.mean(0), Y.mean(0); U, D, Vt = np.linalg.svd((Y - my).T @ (X - mx)); Sg = np.eye(3)
            if np.linalg.det(U @ Vt) < 0:
                Sg[2, 2] = -1
            Rr = U @ Sg @ Vt; sc = np.trace(np.diag(D) @ Sg) / ((X - mx) ** 2).sum(); Yh = sc * (X - mx) @ Rr.T + my
            e = np.linalg.norm(Yh - Y, axis=1); kap = np.linalg.norm(Y - my, axis=1).max()
            kayma = {"medyan_kapsam_yuzde": round(float(np.median(e) / kap * 100), 4), "p95_kapsam_yuzde": round(float(np.percentile(e, 95) / kap * 100), 4)}
        except Exception as ex:
            kayma = {"hata": str(ex)}
        ozet("foto_kayit", {"foto_sfm_girdi": len(FOTO_AD), "kayitli": kayitli, "kabul": kabul, "red": red,
                            "red_esik": "3B nokta < 100 veya ort. hata > 2 px", "video_poz_kaymasi": kayma,
                            "model": model_analiz(R3), "foto_istatistik": fstat})
        say(f"fotoğraf kaydı: {kayitli}/{len(FOTO_AD)} kayıtlı, {kabul} kabul, red {red}; video poz kayması {kayma}")
        if kabul >= 0.7 * len(FOTO_AD) or IS == "duman":
            M_SON = R3
            if red:
                (S / "red.txt").write_text("".join(x + "\n" for x in red)); R4 = S / "ba_eleme"; R4.mkdir(exist_ok=True)
                colmap("foto_eleme", "image_deleter", "--input_path", R3, "--output_path", R4, "--image_names_path", S / "red.txt")
                M_SON = R4
        else:
            say(f"UYARI kabul edilen fotoğraf az ({kabul}/{len(FOTO_AD)}): B = yalnız video, A atlanır")
    else:
        say("UYARI fotoğraf kaydı başarısız: B = yalnız video, A atlanır")
subprocess.run(["rsync", "-a", "--exclude", "*.db", f"{S}/", f"{DRIVE}/sfm/"], check=False)


# ---------------------------------------------------------------- 6. Eğitim veri kümeleri (ölçekli modeller)
def veri_kur(ad, model, foto_var):
    Vd = W / "veri" / ad
    if (Vd / "sparse/0/images.bin").exists():
        return Vd
    shutil.rmtree(Vd, ignore_errors=True); (Vd / "images").mkdir(parents=True)
    Tm = W / "veri" / f"{ad}_txt"; Tm2 = W / "veri" / f"{ad}_txt_olcekli"
    for d in (Tm, Tm2):
        shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    src = model
    if not foto_var and FOTO_AD and model != M_VID:   # A: fotoğraflı BA'dan çıkan video pozları, fotoğraflar silinmiş
        (S / "foto_hepsi.txt").write_text("".join(f"foto/{x}\n" for x in FOTO_AD))
        src = W / "veri" / f"{ad}_bin_fotosuz"; src.mkdir(parents=True, exist_ok=True)
        colmap(f"veri_{ad}_fotosuz", "image_deleter", "--input_path", model, "--output_path", src, "--image_names_path", S / "foto_hepsi.txt")
    sh(f"LD_LIBRARY_PATH='{CENV['LD_LIBRARY_PATH']}' {COLMAP} model_converter --input_path '{src}' --output_path '{Tm}' --output_type TXT")
    olc = metin_olcekle(Tm, Tm2, {SFM_V[0]: EGT_V, SFM_F[0]: EGT_F})
    (Vd / "sparse/0").mkdir(parents=True)
    sh(f"LD_LIBRARY_PATH='{CENV['LD_LIBRARY_PATH']}' {COLMAP} model_converter --input_path '{Tm2}' --output_path '{Vd / 'sparse/0'}' --output_type BIN")
    sh(f"cp -al '{EGT_IMG / 'video'}' '{Vd / 'images/video'}'")
    _, imgs, _ = metin_oku(Tm2)
    adlar = [im["l1"][9] for im in imgs.values()]
    if foto_var:
        sh(f"cp -al '{EGT_IMG / 'foto'}' '{Vd / 'images/foto'}'")
    eksik = [x for x in adlar if not (Vd / "images" / x).exists()]
    st = {"goruntu": len(adlar), "video": sum(x.startswith("video/") for x in adlar), "foto": sum(x.startswith("foto/") for x in adlar),
          "test_video": sum(x.startswith("video/") and "_eval" in x for x in adlar), "test_foto": sum(x.startswith("foto/") and "_eval" in x for x in adlar),
          "olcek": {str(k): v for k, v in olc.items()}, "eksik": eksik[:5], "model": model_analiz(Vd / "sparse/0")}
    ozet(f"veri_{ad}", st); say(f"veri {ad}: {json.dumps(st)}")
    if eksik:
        say("HATA diskte eksik görüntü"); bitir("HATA")
    # modelde olmayan görüntüler (kaydı tutmayan/elenen) eğitim klasöründen çıkarılır
    ads = set(adlar)
    for f in (Vd / "images").rglob("*.jpg"):
        if str(f.relative_to(Vd / "images")) not in ads:
            f.unlink()
    return Vd


FOTOLU_B = FOTOLU and M_SON != M_VID
VERI = {}
if IS == "koridor":
    VERI["koridor"] = veri_kur("koridor", M_VID, False)
elif IS == "duman":
    VERI["duman_B"] = veri_kur("duman_B", M_SON, FOTOLU_B)
else:
    VERI["sinif_B"] = veri_kur("sinif_B", M_SON, FOTOLU_B)
    if FOTOLU_B:
        VERI["sinif_A"] = veri_kur("sinif_A", M_SON, False)
for ad, Vd in VERI.items():
    kos(f"geometri_{ad}", [PROG, "geometry", Vd, "--depth"])
    subprocess.run(["rsync", "-a", f"{Vd}/sparse/", f"{DRIVE}/veri/{ad}/sparse/"], check=False)

# ---------------------------------------------------------------- 7. Eğitim
if IS == "sinif":   # koridor eğitimi bitmeden sınıf eğitimine başlama (aynı GPU)
    kd = ROOT / "koridor" / "logs" / "durum.json"; t = time.time()
    while not kd.exists() and "hat_h8.py koridor" in sh("ps aux"):
        if time.time() - t > 1800:
            say("koridor sürüyor, sınıf eğitimi bekliyor"); t = time.time()
        time.sleep(60)
    say(f"koridor durumu: {kd.read_text() if kd.exists() else 'süreç yok'}")


def ayar_oku():
    a = dict(VARSAYILAN)
    fl = sorted(BT.glob("ayar_h8*.json"))
    if fl:
        try:
            a.update({k: v for k, v in json.loads(fl[-1].read_text()).items() if k in a or k.startswith(IS)})
            say(f"ayar dosyası: {fl[-1].name}")
        except Exception as e:
            say(f"ayar dosyası okunamadı ({e}); varsayılan")
    return a


YEREL = W / "outputs"
for ad in list(VERI):
    A_ = ayar_oku().get(ad)
    if not A_ or A_.get("atla"):
        say(f"{ad}: atlandı (ayar)"); continue
    mj = YEREL / ad / "metrics.json"
    e = kos(f"egitim_{ad}", [PROG, "train", "3dgs", "--data", VERI[ad], "--colmap-recon-dir", "sparse/0", "--output-dir-prefix", YEREL,
                             "--output-dir-name", ad, *EGITIM, "--cap-max", A_["cap"], "--num-iterations", A_["adim"], *A_.get("ek", [])],
            bitis=mj, kritik=False)
    if e is None or not mj.exists():
        say(f"HATA {ad} eğitimi metrics.json üretmedi"); continue
    m = json.loads(mj.read_text())
    ply = sorted(mj.parent.glob("step-*.ckpt/splat.ply"))
    ev = sorted(str(x.relative_to(mj.parent)) for x in mj.parent.rglob("*") if x.is_file() and "eval" in str(x.relative_to(mj.parent)).lower())
    sonuc = {**{k: m.get(k) for k in m if k.startswith("avg_") or k in ("num_eval_images", "training_time", "engine_vram")},
             "cap": A_["cap"], "adim": A_["adim"], "egitim": e, "ply_mb": round(ply[-1].stat().st_size / 1e6) if ply else None,
             "eval_dosya_ornek": ev[:6] + ev[-4:], "eval_dosya_sayisi": len(ev)}
    ozet(f"egitim_{ad}", sonuc); say(f"SONUÇ {ad}: {json.dumps(sonuc)}")
    subprocess.run(["rsync", "-a", "--exclude", "images_*", f"{YEREL}/{ad}/", f"{DRIVE}/outputs/{ad}/"], check=False)
    say(f"{ad} Drive'a kopyalandı -> {DRIVE}/outputs/{ad}")
    drive_gunluk()
bitir("TAMAM")
