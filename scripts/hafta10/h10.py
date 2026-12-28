"""Hafta 10 · LoopMap denemesi (Colab L4).

A) Poz kaynağı x eğitici, Derslik 3 sınıfı (sinif_A ile aynı video kareleri ve aynı `_eval` test kareleri):
     P0 = bizim SfM (LoMa + COLMAP, aktarim/sinif_A/sparse), P1 = LoopMap (Meta, öğrenmeli SfM)
     x  Spirula (3M, 100k, hafta 9 bayrakları)  ve  LichtFeld Studio v0.5.4.3 (3M, 30k, mrnf + --pose-opt)
   Ölçüm: dört model aynı test karelerinde gsplat ile işlenir: PSNR, renk düzeltmeli PSNR, SSIM, LPIPS;
   bir de her test pozu modele kısa bir fotometrik hizalamayla oturtularak (poz iyileştirmeli eğitimler için adil kıyas).
B) Dört parçanın tek modelde birleştirilmesi: D4 sınıf, D4 koridor, D3 koridor, D3 sınıf karelerinin hepsi LoopMap'e
   birlikte verilir (tek koordinat sistemi, tek ölçek) ve TEK model eğitilir. Hafta 8'deki parça parça birleştirmeyle
   (birlesik_d3d4 v6) karşılaştırılır: parça ölçek farkları, zemin kotları, sınıf kutuları, ek yerlerinden aynı açılı
   görüntüler. Ortak model Hafta 8 Unity çerçevesine (metre, y yukarı, z çevrik) taşınıp ayrıca yazılır.

Kullanım (defter: Hafta_10_Çalışmaları/Hafta10_LoopMap.ipynb):
  python3 h10.py denetim     girdileri ve Hugging Face erişimini denetler (CPU, 1-2 dk)
  python3 h10.py hepsi       kurulum -> A ve B -> ölçüm; her aşama Drive'a yazılır, yeniden çalıştırınca bitenler atlanır
Çıktılar: Drive Hafta_10_Çalışmaları/deney/ (logs/hat.log, A/, B/, ozet.json)
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path

import numpy as np

MY = Path("/content/drive/MyDrive")


def hafta(n):
    for p in sorted(MY.iterdir()):
        if p.is_dir() and re.match(rf"hafta[ _]*{n}[ _]", unicodedata.normalize("NFC", p.name).lower()):
            return p
    return None


H6, H8, H9, H10 = hafta(6), hafta(8), hafta(9), hafta(10)
if H10 is None:
    raise SystemExit("Drive'da Hafta_10_Çalışmaları klasörü yok")
BT, DE = H10 / "betikler", H10 / "deney"
ROOT = Path("/content/h10")
LOGS = ROOT / "logs"
DLOGS = DE / "logs"
RUNS = ROOT / "runs"
PROG = "/content/h9/bin/spirula"
LMPY = "/content/lmenv/bin/python"
CKPT = "/content/lm_ckpt/model.safetensors"
SENV = {**os.environ, "XDG_RUNTIME_DIR": "/tmp"}

D3 = H8 / "derslik3" if H8 else None
AKT = D3 / "aktarim" if D3 else None
A_IMG = AKT / "sinif_B" / "images" / "video" if AKT else None     # sinif_A'nın video kareleri (aynı adlar)
A_SP = AKT / "sinif_A" / "sparse" if AKT else None                # sinif_A için bizim SfM
V6 = H8 / "birlesik_d3d4" if H8 else None
VIDEO_K3 = H8 / "cekimler" / "A001_12011234_C002.mov" if H8 else None
LF_KUR = BT / "kurulum_lf.sh"
LF_ONB = H9 / "kamera" / "alt" / "onbellek" if H9 else ROOT / "onbellek"
OLC_SURUM = 2
PARCALAR = ("d4s", "d4k", "d3k", "d3s")   # yürüyüş sırası: D4 sınıf -> D4 koridor -> D3 koridor -> D3 sınıf
PARCA_AD = {"d4s": "D4 sınıf", "d4k": "D4 koridor", "d3k": "D3 koridor", "d3s": "D3 sınıf"}
EGITIM = ["--quality", "ultra", "--calib-correction", "accurate", "--calib-warp-parallax", "1",
          "--floater-suppression", "moderate", "--primitive", "mip", "--view-sampling", "deficit",
          "--depth-supervision-weight", "0.02", "--eval-mode", "filename", "--eval-lpips", "1",
          "--save-eval-images", "1", "--disable-viewer", "1", "--sampling-seed", "1"]
VARSAYILAN = {
    "deneyler": ["A", "B"],
    "cap": 3000000, "spirula_adim": 100000, "lf_adim": 30000, "lf_strateji": "mrnf", "lf_poz": True,
    "spirula": True, "lf": True,
    "uzun_kenar": 512, "nokta": 300000, "en_cok_adim": 16,
    "b_kare": {"d4s": 450, "d4k": 400, "d3k": 450, "d3s": 600}, "b_test_adim": 10, "b_boy": [1920, 1080],
    "hizala_adim": 40, "hizala_seyrek": 3, "kapat": True, "devam_bekle_saat": 8,
}

for _d in (LOGS, DLOGS, RUNS):
    _d.mkdir(parents=True, exist_ok=True)
T0 = time.time()


def ayar():
    a = json.loads(json.dumps(VARSAYILAN))
    f = BT / "ayar_h10.json"
    if f.exists():
        try:
            a.update(json.loads(f.read_text(encoding="utf-8")))
        except Exception as e:  # noqa: BLE001
            print(f"UYARI ayar_h10.json okunamadı: {e}")
    return a


A = ayar()


# ---------------------------------------------------------------- yardımcılar
def say(m):
    s = f"[{time.strftime('%d.%m %H:%M:%S', time.gmtime())} UTC +{(time.time() - T0) / 60:6.1f} dk] {m}"
    print(s, flush=True)
    with open(LOGS / "hat.log", "a", encoding="utf-8") as f:
        f.write(s + "\n")
    kopya(LOGS / "hat.log", DLOGS / "hat.log")


def kopya(a, b):
    try:
        Path(b).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(a, b)
    except Exception as e:  # noqa: BLE001
        print(f"kopya hatası {a} -> {b}: {e}", flush=True)


def sh(c):
    r = subprocess.run(c, shell=True, capture_output=True, text=True, errors="replace")
    return (r.stdout + r.stderr).strip()


def rsync(src, dst, *ek):
    Path(dst).mkdir(parents=True, exist_ok=True)
    return subprocess.run(["rsync", "-a", *ek, f"{src}/", f"{dst}/"], check=False).returncode


def ozet(anahtar, deger):
    p = DE / "ozet.json"
    d = json.loads(p.read_text()) if p.exists() else {}
    d[anahtar] = deger
    p.write_text(json.dumps(d, indent=1, ensure_ascii=False, default=float))


def kos(ad, cmd, env=None, bitis=None, yedek=None, cwd=None):
    """Komutu çalıştırır; günlüğü 2 dk'da bir Drive'a, yedek() 10 dk'da bir. bitis dosyası yazılınca süreç durdurulur."""
    lg = LOGS / f"{ad}.log"
    say(f"{ad} başladı: {cmd if isinstance(cmd, str) else ' '.join(map(str, cmd))[:400]}")
    t = time.time()
    son_log = son_yedek = time.time()
    durduruldu = False
    with open(lg, "a") as f:
        p = subprocess.Popen(cmd if isinstance(cmd, str) else list(map(str, cmd)), shell=isinstance(cmd, str),
                             stdout=f, stderr=subprocess.STDOUT, cwd=cwd, env=env or SENV)
        while p.poll() is None:
            time.sleep(15)
            if bitis and not durduruldu and Path(bitis).exists():
                time.sleep(30)
                p.send_signal(signal.SIGINT)
                durduruldu = True
                say(f"  {ad}: {Path(bitis).name} yazıldı, süreç durduruluyor")
                try:
                    p.wait(timeout=180)
                except subprocess.TimeoutExpired:
                    p.kill()
            if time.time() - son_log > 120:
                son_log = time.time()
                kopya(lg, DLOGS / lg.name)
            if yedek and time.time() - son_yedek > 600:
                son_yedek = time.time()
                try:
                    yedek()
                except Exception as e:  # noqa: BLE001
                    say(f"UYARI yedek: {e}")
    kopya(lg, DLOGS / lg.name)
    rc = 0 if durduruldu else p.returncode
    son = sh(f"tail -c 400 '{lg}' | tr '\\r' '\\n' | grep -v '^$' | tail -1")
    say(f"{ad} bitti rc={rc} ({(time.time() - t) / 60:.1f} dk) | {son[-250:]}")
    return rc == 0


def asama(ad, fn, *a):
    """Bir aşamayı çalıştırır; istisnayı günlüğe yazıp devam eder (bir deneyin hatası ötekini durdurmaz)."""
    try:
        return fn(*a)
    except SystemExit as e:
        say(f"{ad}: DURDU ({e})")
        return False
    except Exception:  # noqa: BLE001
        import traceback
        say(f"{ad}: İSTİSNA\n{traceback.format_exc()[-3000:]}")
        return False


# ---------------------------------------------------------------- COLMAP metin modeli
def q2r(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def r2q(R):
    t = np.trace(R)
    if t > 0:
        s = np.sqrt(t + 1.0) * 2
        q = [0.25 * s, (R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s]
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = np.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        q = [(R[2, 1] - R[1, 2]) / s, 0.25 * s, (R[0, 1] + R[1, 0]) / s, (R[0, 2] + R[2, 0]) / s]
    elif R[1, 1] > R[2, 2]:
        s = np.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        q = [(R[0, 2] - R[2, 0]) / s, (R[0, 1] + R[1, 0]) / s, 0.25 * s, (R[1, 2] + R[2, 1]) / s]
    else:
        s = np.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        q = [(R[1, 0] - R[0, 1]) / s, (R[0, 2] + R[2, 0]) / s, (R[1, 2] + R[2, 1]) / s, 0.25 * s]
    q = np.array(q)
    return q / np.linalg.norm(q) * (1 if q[0] >= 0 else -1)


def txt_oku(T):
    """cameras/images/points3D.txt -> (kameralar, görüntüler, nokta satırları)."""
    T = Path(T)
    cams = {}
    for l in open(T / "cameras.txt"):
        if l.startswith("#") or not l.strip():
            continue
        p = l.split()
        cams[int(p[0])] = {"model": p[1], "w": int(p[2]), "h": int(p[3]), "params": [float(x) for x in p[4:]]}
    satir = [l.rstrip("\n") for l in open(T / "images.txt") if not l.startswith("#")]
    imgs = {}
    i = 0
    while i < len(satir) - 1:
        if not satir[i].strip():
            i += 1
            continue
        p = satir[i].split()
        imgs[int(p[0])] = {"q": [float(x) for x in p[1:5]], "t": [float(x) for x in p[5:8]], "cam": int(p[8]),
                           "ad": " ".join(p[9:]), "p2": satir[i + 1]}
        i += 2
    pts = [l.rstrip("\n") for l in open(T / "points3D.txt") if l.strip() and not l.startswith("#")]
    return cams, imgs, pts


def txt_yaz(T, cams, imgs, pts):
    T = Path(T)
    shutil.rmtree(T, ignore_errors=True)
    T.mkdir(parents=True)
    with open(T / "cameras.txt", "w") as f:
        for k, c in sorted(cams.items()):
            f.write(f"{k} {c['model']} {c['w']} {c['h']} " + " ".join(f"{x:.10g}" for x in c["params"]) + "\n")
    with open(T / "images.txt", "w") as f:
        for k, v in sorted(imgs.items()):
            f.write(f"{k} " + " ".join(f"{x:.12g}" for x in v["q"]) + " " + " ".join(f"{x:.12g}" for x in v["t"])
                    + f" {v['cam']} {v['ad']}\n{v['p2']}\n")
    with open(T / "points3D.txt", "w") as f:
        f.write("\n".join(pts) + ("\n" if pts else ""))


def bin_yaz(T, S):
    """Metin modeli -> ikili (Spirula ve LichtFeld sparse/0)."""
    import pycolmap
    shutil.rmtree(S, ignore_errors=True)
    Path(S).mkdir(parents=True)
    pycolmap.Reconstruction(str(T)).write(str(S))


def model_sec(D):
    """Klasörde (alt klasörler dahil) en çok kayıtlı görüntüsü olan COLMAP modeli."""
    import pycolmap
    ad = sorted({p.parent for p in Path(D).rglob("images.bin")} | {p.parent for p in Path(D).rglob("images.txt")})
    if not ad:
        raise SystemExit(f"COLMAP modeli yok: {D}")
    return max(ad, key=lambda p: pycolmap.Reconstruction(str(p)).num_reg_images())


def metne(model_dir, T):
    import pycolmap
    shutil.rmtree(T, ignore_errors=True)
    Path(T).mkdir(parents=True)
    pycolmap.Reconstruction(str(model_dir)).write_text(str(T))


def merkezler(imgs, taban=True):
    """ad -> (kamera merkezi, c2w dönüşü)."""
    out = {}
    for v in imgs.values():
        R = q2r(v["q"])
        out[Path(v["ad"]).name if taban else v["ad"]] = (-R.T @ np.array(v["t"]), R.T)
    return out


def egitim_kumesi(T, img_dir, out):
    """Test (`_eval`) karelerini ve yalnız onlarda görülen noktaları çıkarıp LichtFeld eğitim klasörü kurar (alt_h9 ile aynı)."""
    cams, imgs, pts = txt_oku(T)
    ev = {k for k, v in imgs.items() if "_eval" in v["ad"]}
    dusen, yeni_pts = set(), []
    for l in pts:
        p = l.split()
        tr = p[8:]
        kalan = [(tr[i], tr[i + 1]) for i in range(0, len(tr), 2) if int(tr[i]) not in ev]
        if not kalan:
            dusen.add(p[0])
            continue
        yeni_pts.append(" ".join(p[:8] + [x for ab in kalan for x in ab]))
    yeni = {}
    out = Path(out)
    shutil.rmtree(out, ignore_errors=True)
    (out / "images").mkdir(parents=True)
    for k, v in imgs.items():
        if k in ev:
            continue
        q = v["p2"].split()
        for i in range(2, len(q), 3):
            if q[i] in dusen:
                q[i] = "-1"
        ad = v["ad"].replace("/", "__")
        yeni[k] = {**v, "ad": ad, "p2": " ".join(q)}
        os.link(Path(img_dir) / v["ad"], out / "images" / ad)
    txt_yaz(out / "txt", cams, yeni, yeni_pts)
    bin_yaz(out / "txt", out / "sparse" / "0")
    return {"egitim": len(yeni), "test": len(ev), "nokta": len(yeni_pts)}


def eval_listesi(T, img_dir):
    cams, imgs, _ = txt_oku(T)
    return [{"ad": v["ad"], "yol": str(Path(img_dir) / v["ad"]), "q": v["q"], "t": v["t"], "kamera": cams[v["cam"]]}
            for _, v in sorted(imgs.items(), key=lambda kv: kv[1]["ad"]) if "_eval" in v["ad"]]


def kamera_olcekle(cams, imgs, boyut):
    """Kamera boyutu görüntüden farklıysa (ör. SfM 1080p, kareler 1440p) iç parametreleri ve 2B noktaları ölçekler."""
    olcek = {}
    for k, c in cams.items():
        W, H = boyut
        if (c["w"], c["h"]) == (W, H):
            continue
        sx, sy = W / c["w"], H / c["h"]
        if abs(sx - sy) > 0.01:
            raise SystemExit(f"kamera {k}: en-boy oranı uymuyor ({c['w']}x{c['h']} -> {W}x{H})")
        p = c["params"]
        n = {"SIMPLE_PINHOLE": 3, "SIMPLE_RADIAL": 3, "RADIAL": 3}.get(c["model"], 4)
        if n == 3:
            p[0] *= sx; p[1] *= sx; p[2] *= sy
        else:
            p[0] *= sx; p[1] *= sy; p[2] *= sx; p[3] *= sy
        c["w"], c["h"] = W, H
        olcek[k] = sx
    for v in imgs.values():
        s = olcek.get(v["cam"])
        if s:
            q = v["p2"].split()
            for i in range(0, len(q) - 2, 3):
                q[i] = f"{float(q[i]) * s:.4f}"
                q[i + 1] = f"{float(q[i + 1]) * s:.4f}"
            v["p2"] = " ".join(q)
    return olcek


def p1_model(lm, img_dir, T):
    """LoopMap çıktısı -> COLMAP metin modeli. Parça başına tek PINHOLE kamera (karelerin iç parametre medyanı),
    her nokta tek gözlemli iz (LoopMap derinliğinden; demet ayarı yok)."""
    from PIL import Image
    P = json.loads((Path(lm) / "poses.json").read_text())
    Z = np.load(Path(lm) / "points.npz")
    cams, imgs, kid = {}, {}, {}
    for parca in sorted({p["parca"] for p in P}):
        grup = [p for p in P if p["parca"] == parca]
        W, H = Image.open(Path(img_dir) / grup[0]["ad"]).size
        n = np.array([[np.array(p["K"])[0, 0] / p["w"], np.array(p["K"])[1, 1] / p["h"],
                       np.array(p["K"])[0, 2] / p["w"], np.array(p["K"])[1, 2] / p["h"]] for p in grup])
        m = np.median(n, 0)
        kid[parca] = len(cams) + 1
        cams[kid[parca]] = {"model": "PINHOLE", "w": W, "h": H, "params": [m[0] * W, m[1] * H, m[2] * W, m[3] * H]}
    sira = np.argsort(Z["view"], kind="stable")
    view, xyz, rgb, uv = Z["view"][sira], Z["xyz"][sira], Z["rgb"][sira], Z["uv"][sira]
    sinir = np.searchsorted(view, np.arange(len(P) + 1))
    pts = []
    for i, p in enumerate(P):
        c = cams[kid[p["parca"]]]
        sx, sy = c["w"] / p["w"], c["h"] / p["h"]
        c2w = np.array(p["c2w"])
        R = c2w[:3, :3].T
        t = -R @ c2w[:3, 3]
        a, b = sinir[i], sinir[i + 1]
        p2 = []
        for j in range(a, b):
            pid = j + 1
            p2 += [f"{uv[j, 0] * sx:.3f}", f"{uv[j, 1] * sy:.3f}", str(pid)]
            pts.append(f"{pid} {xyz[j, 0]:.6g} {xyz[j, 1]:.6g} {xyz[j, 2]:.6g} {rgb[j, 0]} {rgb[j, 1]} {rgb[j, 2]} 0 {i + 1} {(j - a)}")
        imgs[i + 1] = {"q": list(r2q(R)), "t": list(t), "cam": kid[p["parca"]], "ad": p["ad"], "p2": " ".join(p2)}
    txt_yaz(T, cams, imgs, pts)
    return {"kare": len(imgs), "nokta": len(pts), "kameralar": {k: [round(x, 1) for x in c["params"]] for k, c in cams.items()}}


def umeyama(x, y):
    mx, my = x.mean(0), y.mean(0)
    X, Y = x - mx, y - my
    U, D, Vt = np.linalg.svd(Y.T @ X / len(x))
    Fm = np.eye(3)
    Fm[2, 2] = np.sign(np.linalg.det(U @ Vt))
    R = U @ Fm @ Vt
    s = np.trace(np.diag(D) @ Fm) / (X ** 2).sum(1).mean()
    return s, R, my - s * R @ mx


def ransac_sim3(x, y, esik_oran=0.02, n=3000):
    """x -> y benzerlik dönüşümü (RANSAC + Umeyama). Dönüş: (s, R, t), iç nokta maskesi."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    esik = esik_oran * np.median(np.linalg.norm(y - np.median(y, 0), axis=1))
    rng = np.random.default_rng(0)
    en = None
    for _ in range(n):
        i = rng.choice(len(x), 3, replace=False)
        s, R, t = umeyama(x[i], y[i])
        ic = np.linalg.norm(s * x @ R.T + t - y, axis=1) < esik
        if en is None or ic.sum() > en.sum():
            en = ic
    s, R, t = umeyama(x[en], y[en])
    return (s, R, t), en


def aci(R):
    return float(np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))))


# ---------------------------------------------------------------- denetim
def kareler(d):
    return sorted([p for p in Path(d).iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png")]) if d and Path(d).is_dir() else []


def b_parcalar():
    """B parçalarının kare klasörleri (Hafta 6 ve 8'den, birlestir_d3d4 v6 ile aynı kaynaklar)."""
    P = {"d3s": {"dir": A_IMG}}
    k = [p for p in sorted((D3 / "koridor").glob("**/0001_train.jpg")) if not re.search(r"outputs|eval|render", str(p))] if D3 else []
    P["d3k"] = {"dir": k[0].parent} if k else {"dir": None, "video": VIDEO_K3, "csv": D3 / "koridor" / "logs" / "secilen_kareler.csv"}
    for ad, klasor in (("d4k", "derslik4_koridor"), ("d4s", "derslik4_cekim2")):
        aday = [H6 / klasor / f for f in ("frames_1440", "frames_1080")] if H6 else []
        P[ad] = {"dir": next((d for d in aday if kareler(d)), None)}
    for v in P.values():
        v["kareler"] = kareler(v["dir"])
    return P


def hf_erisim():
    tok = os.environ.get("HF_TOKEN", "")
    if not tok:  # terminalde `hf auth login` ile kaydedilmiş belirteç
        try:
            from huggingface_hub import get_token
            tok = get_token() or ""
        except Exception:  # noqa: BLE001
            tok = ""
    if not tok:
        return "HF_TOKEN yok (Colab Secrets'a ekleyip deftere erişim izni verin)"
    try:
        from huggingface_hub import auth_check
        auth_check("facebook/loopmap", token=tok)
        return "tamam"
    except Exception as e:  # noqa: BLE001
        return f"erişim yok: {type(e).__name__}: {str(e)[:200]}"


def denetim():
    from PIL import Image
    sh("pip install -q 'pycolmap==4.2.1' || pip install -q pycolmap")
    d = {"gpu": sh("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader"), "hf_loopmap": hf_erisim()}
    d["klasorler"] = {k: str(v) if v else None for k, v in {"H6": H6, "H8": H8, "H9": H9, "H10": H10}.items()}
    ak = kareler(A_IMG)
    d["A_kareler"] = {"klasor": str(A_IMG), "sayi": len(ak), "test": sum("_eval" in p.name for p in ak),
                      "boyut": Image.open(ak[0]).size if ak else None}
    try:
        import pycolmap
        m = model_sec(A_SP)
        r = pycolmap.Reconstruction(str(m))
        c = next(iter(r.cameras.values()))
        d["A_sfm"] = {"model": str(m), "kayitli": r.num_reg_images(), "nokta": r.num_points3D(), "kamera": c.model.name,
                      "boyut": [c.width, c.height], "params": [round(float(x), 4) for x in c.params]}
    except BaseException as e:  # noqa: BLE001
        d["A_sfm"] = {"hata": str(e)}
    P = b_parcalar()
    d["B_parcalar"] = {k: {"klasor": str(v["dir"]), "sayi": len(v["kareler"]),
                           "boyut": Image.open(v["kareler"][0]).size if v["kareler"] else None,
                           **({"video": str(v.get("video")), "video_var": bool(v.get("video") and Path(v["video"]).exists()),
                               "csv_var": bool(v.get("csv") and Path(v["csv"]).exists())} if not v["kareler"] else {})}
                       for k, v in P.items()}
    d["B_v6"] = {f: (V6 / f).exists() for f in ("birlestir_d3d4.json", "birlesik_d3d4_unity.ply", "d4_sinif_unity.ply",
                                                 "d4_koridor_unity.ply", "d3_sinif_unity.ply", "d3_koridor_unity.ply")} if V6 else {}
    d["lf_onbellek"] = sorted(p.name for p in LF_ONB.glob("*.tgz")) if LF_ONB.exists() else []
    d["unity_ply_modulu"] = bool(H6 and (H6 / "betikler_koridor" / "unity_ply.py").exists())
    d["A_hazir"] = bool(ak) and "hata" not in d["A_sfm"]
    d["B_hazir"] = all(v["sayi"] or (v.get("video_var") and v.get("csv_var")) for v in d["B_parcalar"].values()) \
        and d["B_v6"].get("birlestir_d3d4.json", False)
    d["ayar"] = A
    (DE / "denetim.json").write_text(json.dumps(d, indent=1, ensure_ascii=False, default=str))
    say("DENETİM " + json.dumps(d, ensure_ascii=False, default=str))
    return d


# ---------------------------------------------------------------- kurulum
LF_P = None


def kur():
    global LF_P
    if not Path("/content/lfs_bin.txt").exists() and A["lf"]:
        shutil.copy(LF_KUR, ROOT / "kurulum_lf.sh")
        LF_P = subprocess.Popen(f"nice -n 15 bash '{ROOT / 'kurulum_lf.sh'}' '{LOGS}' '{LF_ONB}' > '{LOGS}/kurulum_lf_cikti.log' 2>&1",
                                shell=True)
        say("LichtFeld kurulumu arka planda başladı (Drive önbelleği, yoksa kaynaktan derleme)")
    kos("kurulum", ["bash", BT / "kurulum_h10.sh", LOGS])
    kopya(LOGS / "kurulum.log", DLOGS / "kurulum.log")
    durum = {"spirula": Path(PROG).exists(), "loopmap": Path(LMPY).exists(), "agirlik": Path(CKPT).exists(),
             "gsplat": "gsplat" in sh(f"tail -1 '{LOGS}/kurulum_gsplat.log'")}
    say(f"kurulum durumu: {durum}")
    return durum


def lf_hazir():
    if LF_P is not None and LF_P.poll() is None:
        say("LichtFeld kurulumu bekleniyor")
        while LF_P.poll() is None:
            time.sleep(60)
        for f in ("kurulum_lf.log", "kurulum_lf_derleme.log", "lfs_yardim.txt"):
            if (LOGS / f).exists():
                kopya(LOGS / f, DLOGS / f)
    return Path("/content/lfs_bin.txt").exists()


# ---------------------------------------------------------------- A: veri
def a_p0():
    """Bizim SfM (sinif_A): Spirula için ham kareler + OPENCV; LichtFeld ve ölçüm için bozulması düzeltilmiş PINHOLE."""
    import pycolmap
    from PIL import Image
    W = ROOT / "A"
    if (W / "p0" / "eval.json").exists():
        return True
    (W / "img").mkdir(parents=True, exist_ok=True)
    say(f"A: kareler Drive'dan kopyalanıyor ({A_IMG})")
    rsync(A_IMG, W / "img")
    m = model_sec(A_SP)
    metne(m, W / "p0" / "ham_txt")
    cams, imgs, pts = txt_oku(W / "p0" / "ham_txt")
    kullanilan = {v["cam"] for v in imgs.values()}
    atilan = {k: (c["w"], c["h"]) for k, c in cams.items() if k not in kullanilan}
    cams = {k: c for k, c in cams.items() if k in kullanilan}       # sinif_A'da kullanılmayan foto kamerası (4032x3024) var
    if atilan:
        say(f"A P0: kullanılmayan kameralar atıldı {atilan}")
    if len({v["cam"] for v in imgs.values()}) > 1:
        raise SystemExit(f"A P0: video karelerinde birden çok kamera var ({sorted(kullanilan)})")
    eksik =[v["ad"] for v in imgs.values() if not (W / "img" / Path(v["ad"]).name).exists()]
    if eksik:
        raise SystemExit(f"SfM'deki {len(eksik)} kare klasörde yok (ör. {eksik[:3]})")
    boyut = Image.open(W / "img" / Path(next(iter(imgs.values()))["ad"]).name).size
    olc = kamera_olcekle(cams, imgs, boyut)
    for v in imgs.values():
        v["ad"] = Path(v["ad"]).name                     # düz adlar (kareler tek klasörde)
    Sp = W / "p0" / "sp"
    shutil.rmtree(Sp, ignore_errors=True)
    (Sp / "images").mkdir(parents=True)
    for v in imgs.values():
        os.link(W / "img" / v["ad"], Sp / "images" / v["ad"])
    txt_yaz(W / "p0" / "txt", cams, imgs, pts)
    bin_yaz(W / "p0" / "txt", Sp / "sparse" / "0")
    say(f"A P0: {len(imgs)} kare, {len(pts)} nokta, kamera {[(c['model'], c['w'], c['h']) for c in cams.values()]}, ölçek {olc}")
    shutil.rmtree(W / "p0" / "und", ignore_errors=True)
    pycolmap.undistort_images(str(W / "p0" / "und"), str(Sp / "sparse" / "0"), str(Sp / "images"))
    metne(W / "p0" / "und" / "sparse", W / "p0" / "und_txt")
    st = egitim_kumesi(W / "p0" / "und_txt", W / "p0" / "und" / "images", W / "p0" / "lf")
    ev = eval_listesi(W / "p0" / "und_txt", W / "p0" / "und" / "images")
    (W / "p0" / "eval.json").write_text(json.dumps(ev))
    (W / "kareler.json").write_text(json.dumps(sorted(v["ad"] for v in imgs.values())))
    ozet("A_p0", {"sfm": str(m), "kare": len(imgs), "nokta": len(pts), "lf": st, "test": len(ev)})
    say(f"A P0 hazır: LichtFeld {st}, test {len(ev)}")
    return True


def loopmap(W, liste, dhedef):
    """LoopMap'i çalıştırır (ya da Drive'daki önceki sonucu geri getirir)."""
    O = W / "lm"
    if (O / "poses.json").exists():
        return True
    if (dhedef / "poses.json").exists() and (dhedef / "points.npz").exists():
        rsync(dhedef, O)
        say(f"{W.name}: LoopMap sonucu Drive'dan geri getirildi")
        return True
    if not Path(CKPT).exists():
        raise SystemExit("LoopMap ağırlıkları yok (Hugging Face erişimi / HF_TOKEN)")
    (W / "lm_liste.json").write_text(json.dumps(liste))   # B'nin liste.json'unu (orijinal ad/kaynak alanlarıyla) ezmemek için ayrı dosya
    ok = kos(f"loopmap_{W.name}", [LMPY, "-u", BT / "h10_loopmap.py", W / "lm_liste.json", O, "--ckpt", CKPT,
                                   "--uzun", A["uzun_kenar"], "--nokta", A["nokta"], "--en_cok_adim", A["en_cok_adim"]],
             env={**os.environ, "PYTHONUNBUFFERED": "1"})
    if not ok or not (O / "poses.json").exists():
        raise SystemExit("LoopMap başarısız")
    rsync(O, dhedef)
    meta = json.loads((O / "meta.json").read_text())
    ozet(f"{W.name}_loopmap", meta)
    return True


def p1_veri(W, img_dir):
    """LoopMap pozlarıyla Spirula verisi (ham kareler, PINHOLE), LichtFeld eğitim kümesi ve test listesi."""
    if (W / "p1" / "eval.json").exists():
        return True
    st = p1_model(W / "lm", img_dir, W / "p1" / "txt")
    _, imgs, _ = txt_oku(W / "p1" / "txt")
    Sp = W / "p1" / "sp"
    shutil.rmtree(Sp, ignore_errors=True)
    (Sp / "images").mkdir(parents=True)
    for v in imgs.values():
        os.link(Path(img_dir) / v["ad"], Sp / "images" / v["ad"])
    bin_yaz(W / "p1" / "txt", Sp / "sparse" / "0")
    lf = egitim_kumesi(W / "p1" / "txt", Sp / "images", W / "p1" / "lf")
    ev = eval_listesi(W / "p1" / "txt", Sp / "images")
    (W / "p1" / "eval.json").write_text(json.dumps(ev))
    ozet(f"{W.name}_p1", {**st, "lf": lf, "test": len(ev)})
    say(f"{W.name} P1 (LoopMap) verisi: {st} | LichtFeld {lf} | test {len(ev)}")
    return True


def a_loopmap():
    W = ROOT / "A"
    ad = json.loads((W / "kareler.json").read_text())
    return loopmap(W, [{"ad": a, "yol": str(W / "img" / a), "parca": "d3s"} for a in ad], DE / "A" / "loopmap")


def a_poz():
    """LoopMap pozları ile bizim SfM'in karşılaştırması (benzerlik hizalaması sonrası)."""
    W = ROOT / "A"
    _, i0, _ = txt_oku(W / "p0" / "txt")
    _, i1, _ = txt_oku(W / "p1" / "txt")
    m0, m1 = merkezler(i0), merkezler(i1)
    ad = sorted(set(m0) & set(m1))
    x = np.array([m1[a][0] for a in ad])
    y = np.array([m0[a][0] for a in ad])
    (s, R, t), ic = ransac_sim3(x, y)
    e = np.linalg.norm(s * x @ R.T + t - y, axis=1)
    olcu = np.median(np.linalg.norm(y - y.mean(0), axis=1))
    ra = np.array([aci(m0[a][1].T @ (R @ m1[a][1])) for a in ad])
    sonuc = {"ortak_kare": len(ad), "ic_nokta": int(ic.sum()),
             "konum_hatasi_sahne_yuzdesi": {"medyan": round(float(np.median(e) / olcu * 100), 2),
                                             "p90": round(float(np.percentile(e, 90) / olcu * 100), 2)},
             "aci_hatasi_derece": {"medyan": round(float(np.median(ra)), 3), "p90": round(float(np.percentile(ra, 90)), 3)},
             "not": "SfM ölçeği metrik değil; konum hatası kameraların sahne merkezine medyan uzaklığına oranla verildi"}
    ozet("A_poz_karsilastirma", sonuc)
    say(f"A poz karşılaştırması (LoopMap -> bizim SfM): {json.dumps(sonuc, ensure_ascii=False)}")
    return True


# ---------------------------------------------------------------- B: veri
def b_veri():
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image, ImageOps
    W = ROOT / "B"
    if (W / "liste.json").exists() and (W / "img").is_dir():
        return True
    P = b_parcalar()
    tmp = W / "k3_tmp"
    if not P["d3k"]["kareler"]:
        import csv
        say("B: D3 koridor kareleri videodan çıkarılıyor (hafta 8 seçilen kareler listesiyle)")
        sat = list(csv.DictReader(open(P["d3k"]["csv"])))
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        V = W / "k3.mov"
        shutil.copy(P["d3k"]["video"], V)
        q = chr(39)
        sel = "+".join("eq(n" + chr(92) + "," + s["video_kare"] + ")" for s in sat)
        (W / "sel.txt").write_text("[0:v]select=" + q + sel + q + ",scale=1920:1080:flags=lanczos[c]")
        sh(f"ffmpeg -v error -y -i '{V}' -filter_complex_script '{W / 'sel.txt'}' -map '[c]' -fps_mode passthrough -q:v 2 '{tmp}/%04d.jpg'")
        fl = sorted(tmp.glob("*.jpg"))
        if len(fl) != len(sat):
            raise SystemExit(f"D3 koridor: çıkarılan {len(fl)} kare, beklenen {len(sat)}")
        for f, s in zip(fl, sat):
            f.rename(tmp / s["ad"])
        V.unlink()
        P["d3k"]["kareler"] = sorted(tmp.glob("*.jpg"))
    Wb, Hb = A["b_boy"]
    (W / "img").mkdir(parents=True, exist_ok=True)
    liste, isler = [], []
    for parca in PARCALAR:
        K = P[parca]["kareler"]
        n = min(len(K), int(A["b_kare"][parca]))
        sec = sorted(set(np.linspace(0, len(K) - 1, n).round().astype(int).tolist()))
        for j, i in enumerate(sec):
            test = j % A["b_test_adim"] == A["b_test_adim"] // 2
            ad = f"{parca}__{j:04d}_{'eval' if test else 'train'}.jpg"
            liste.append({"ad": ad, "yol": str(W / "img" / ad), "parca": parca, "orijinal": K[i].name, "kaynak": str(K[i])})
            isler.append((K[i], W / "img" / ad))

    def isle(ab):
        a, b = ab
        if b.exists():
            return None
        im = ImageOps.exif_transpose(Image.open(a)).convert("RGB")
        w, h = im.size
        if abs(w / h - Wb / Hb) > 0.01 * Wb / Hb:                 # 16:9 değilse ortadan kırp
            if w / h > Wb / Hb:
                nw = round(h * Wb / Hb); im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
            else:
                nh = round(w * Hb / Wb); im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
        im.resize((Wb, Hb), Image.LANCZOS).save(b, quality=95)
        return (w, h)

    say(f"B: {len(isler)} kare {Wb}x{Hb} boyutuna getiriliyor")
    with ThreadPoolExecutor(8) as ex:
        boy = list(ex.map(isle, isler))
    (W / "liste.json").write_text(json.dumps(liste))
    say_ = {p: sum(e["parca"] == p for e in liste) for p in PARCALAR}
    ozet("B_veri", {"kare": say_, "test": sum("_eval" in e["ad"] for e in liste),
                    "kaynak_boyutlari": sorted({str(b) for b in boy if b}), "klasorler": {k: str(P[k]["dir"]) for k in P}})
    say(f"B verisi: {say_}")
    return True


def b_loopmap():
    W = ROOT / "B"
    L = json.loads((W / "liste.json").read_text())
    return loopmap(W, [{"ad": e["ad"], "yol": e["yol"], "parca": e["parca"]} for e in L], DE / "B" / "loopmap")


GRUPLAR = {"g3": ("d4k", "d3k", "d3s"), "g4": ("d4s", "d4k", "d3k")}   # sınıflar asla aynı LoopMap çalıştırmasında değil


def b_mod_hazirla():
    """B kipi değişince önceki B sonuçlarını DE/B_<eski kip> klasörüne taşır (ölçüm önbelleği ve modeller karışmasın)."""
    mod = A.get("b_mod", "birlikte")
    d = DE / "B"
    f = d / "mod.txt"
    eski = f.read_text().strip() if f.exists() else ("birlikte" if d.exists() else mod)
    if d.exists() and eski != mod:
        hedef = DE / f"B_{eski}"
        if hedef.exists():
            hedef = DE / f"B_{eski}_{time.strftime('%m%d%H%M')}"
        shutil.move(str(d), str(hedef))
        say(f"B: önceki ({eski}) sonuçları {hedef.name} klasörüne taşındı")
    d.mkdir(parents=True, exist_ok=True)
    f.write_text(mod)
    return True


def sim3_birlestir(P3, Z3, P4, Z4, liste):
    """g4'ü ortak (koridor) kareleri üzerinden g3'e benzerlik dönüşümüyle taşır. Sınıf kareleri kendi grubundan,
    koridor kareleri g3'ten alınır. Dönüş: birleşik pozlar (liste sırası), noktalar (dict), rapor."""
    c3 = {p["ad"]: np.array(p["c2w"]) for p in P3}
    c4 = {p["ad"]: np.array(p["c2w"]) for p in P4}
    ortak = [a for a in c4 if a in c3]
    if len(ortak) < 20:
        raise SystemExit(f"g3-g4 ortak kare çok az ({len(ortak)})")
    x = np.array([c4[a][:3, 3] for a in ortak])
    y = np.array([c3[a][:3, 3] for a in ortak])
    (s, Rm, t), ic = ransac_sim3(x, y)
    e = np.linalg.norm(s * x @ Rm.T + t - y, axis=1)
    acilar = [aci((Rm @ c4[a][:3, :3]).T @ c3[a][:3, :3]) for a in ortak]
    sahne = float(np.median(np.linalg.norm(y - np.median(y, 0), axis=1)))
    rap = {"ortak_kare": len(ortak), "ic": int(ic.sum()), "olcek_g4_g3": round(float(s), 4),
           "konum_hatasi_sahne_yuzdesi": [round(float(np.median(e)) / sahne * 100, 2), round(float(np.percentile(e, 90)) / sahne * 100, 2)],
           "aci_hatasi_derece": [round(float(np.median(acilar)), 3), round(float(np.percentile(acilar, 90)), 3)]}
    i3 = {p["ad"]: i for i, p in enumerate(P3)}
    i4 = {p["ad"]: i for i, p in enumerate(P4)}
    P, h3, h4 = [], {}, {}
    for e_ in liste:
        a = e_["ad"]
        if a in i3:
            q = dict(P3[i3[a]])
            h3[i3[a]] = len(P)
        else:
            q = dict(P4[i4[a]])
            M = np.array(q["c2w"])
            M2 = np.eye(4)
            M2[:3, :3] = Rm @ M[:3, :3]
            M2[:3, 3] = s * Rm @ M[:3, 3] + t
            q["c2w"] = M2.tolist()
            h4[i4[a]] = len(P)
        P.append(q)

    def al(Z, h, n, donustur):
        lut = np.full(n, -1, np.int64)
        for k, v in h.items():
            lut[k] = v
        v = lut[Z["view"]]
        m = v >= 0
        xyz = Z["xyz"][m].astype(np.float64)
        if donustur:
            xyz = s * xyz @ Rm.T + t
        return xyz.astype(np.float32), Z["rgb"][m], v[m].astype(np.int32), Z["uv"][m]

    a3, a4 = al(Z3, h3, len(P3), False), al(Z4, h4, len(P4), True)
    Z = {k: np.concatenate([a3[j], a4[j]]) for j, k in enumerate(("xyz", "rgb", "view", "uv"))}
    rap["kare"] = len(P)
    rap["nokta"] = int(len(Z["xyz"]))
    return P, Z, rap


def b_loopmap_parcali():
    """Benzer sınıfları karıştırmamak için iki LoopMap çalıştırması: g3 = koridorlar + D3 sınıf, g4 = D4 sınıf + koridorlar;
    g4 ortak koridor kareleri üzerinden g3'e taşınır. Sonuç B/lm altında tek LoopMap çıktısı biçiminde (tek model eğitimi için)."""
    W = ROOT / "B"
    O = W / "lm"
    dh = DE / "B" / "loopmap"
    if (O / "poses.json").exists():
        return True
    if (dh / "poses.json").exists() and (dh / "points.npz").exists():
        rsync(dh, O)
        say("B: parçalı LoopMap sonucu Drive'dan geri getirildi")
        return True
    L = json.loads((W / "liste.json").read_text())
    R = {}
    for g, parcalar in GRUPLAR.items():
        Wg = W / g
        Wg.mkdir(parents=True, exist_ok=True)
        alt = [{"ad": e["ad"], "yol": e["yol"], "parca": e["parca"]} for e in L if e["parca"] in parcalar]
        say(f"B {g}: {len(alt)} kare ({', '.join(parcalar)})")
        loopmap(Wg, alt, DE / "B" / f"loopmap_{g}")
        R[g] = (json.loads((Wg / "lm" / "poses.json").read_text()), np.load(Wg / "lm" / "points.npz"))
    P, Z, rap = sim3_birlestir(*R["g3"], *R["g4"], L)
    say(f"B parçalı birleştirme (g4 -> g3, ortak koridor kareleri): {json.dumps(rap)}")
    ozet("B_parcali_birlestirme", rap)
    if rap["ic"] < 0.5 * rap["ortak_kare"]:
        raise SystemExit("g4 -> g3 hizalaması güvenilmez (iç kare oranı < %50)")
    O.mkdir(parents=True, exist_ok=True)
    (O / "poses.json").write_text(json.dumps(P))
    np.savez_compressed(O / "points.npz", **Z)
    (O / "meta.json").write_text(json.dumps({"parcali": rap, "gruplar": {g: json.loads((W / g / "lm" / "meta.json").read_text())
                                                                         for g in GRUPLAR}}, indent=1, ensure_ascii=False))
    rsync(O, dh)
    return True


# ---------------------------------------------------------------- eğitim
def ckpt_listesi(run):
    return sorted(run.glob("step-*.ckpt"), key=lambda p: int(re.search(r"(\d+)", p.name).group(1)))


def spirula_egit(ad, Vd, dh):
    """Spirula (hafta 9 bayrakları). Son ply ve metrics.json Drive dh/ altına; kontrol noktası 10 dk'da bir yedeklenir."""
    son = dh / f"{ad}.ply"
    if son.exists():
        return True
    if not Path(PROG).exists():
        raise SystemExit("Spirula kurulu değil")
    if not (Vd / "depths").exists():
        kos(f"{ad}_geometri", [PROG, "geometry", Vd, "--depth"])
    run = RUNS / ad
    yd = dh.parent / "spirula_yedek" / ad
    mj = run / "metrics.json"

    def yedek():
        if run.is_dir():
            rsync(run, yd, "--exclude", "step-*.ckpt/", "--exclude", "eval*", "--exclude", "images_*")
            ck = ckpt_listesi(run)
            if ck:
                rsync(ck[-1], yd / ck[-1].name)

    if not run.exists() and yd.exists() and ckpt_listesi(yd):
        rsync(yd, run)
        say(f"{ad}: Drive yedeğinden sürdürülecek ({ckpt_listesi(run)[-1].name})")
    kayit = ["--steps-per-save", 10000, "--save-only-latest-checkpoint", "1", "--save-full-checkpoint", "1"]
    if ckpt_listesi(run) and (run / "config.json").exists():
        kos(f"{ad}_devam", [PROG, "train", "--resume", run, "--num-iterations", A["spirula_adim"], *kayit], bitis=mj, yedek=yedek)
    if not mj.exists():
        if run.exists():
            shutil.move(str(run), str(RUNS / f"{ad}_yarim_{int(time.time())}"))
        kos(ad, [PROG, "train", "3dgs", "--data", Vd, "--colmap-recon-dir", "sparse/0", "--output-dir-prefix", RUNS,
                 "--output-dir-name", ad, *EGITIM, "--cap-max", A["cap"], "--num-iterations", A["spirula_adim"], *kayit],
            bitis=mj, yedek=yedek)
    ply = sorted(run.glob("step-*.ckpt/splat.ply"), key=lambda p: int(re.search(r"step-(\d+)", str(p)).group(1)))
    if not mj.exists() or not ply:
        raise SystemExit(f"{ad}: eğitim çıktı vermedi")
    dh.mkdir(parents=True, exist_ok=True)
    kopya(mj, dh / f"{ad}_metrics.json")
    st = next(run.rglob("scene_transform.json"), None)
    if st:
        kopya(st, dh / f"{ad}_scene_transform.json")
    shutil.copy(ply[-1], son)
    m = json.loads(mj.read_text())
    ozet(f"egitim_{ad}", {k: m.get(k) for k in m if k.startswith("avg_") or k in ("num_eval_images", "training_time")})
    say(f"{ad}: Spirula bitti, ply Drive'da ({son.stat().st_size / 1e6:.0f} MB)")
    return True


def lf_egit(ad, D, dh):
    """LichtFeld Studio (başsız): mrnf, 3M, 30k, poz iyileştirme, tek gözlemli noktalar için iz süzgeci kapalı."""
    son = dh / f"{ad}.ply"
    if son.exists():
        return True
    if not lf_hazir():
        raise SystemExit("LichtFeld kurulu değil")
    B = Path("/content/lfs_bin.txt").read_text().strip()
    on = "xvfb-run -a " if Path("/content/lfs_xvfb.txt").exists() else ""
    O = RUNS / ad
    shutil.rmtree(O, ignore_errors=True)
    O.mkdir(parents=True)
    cmd = (f"'{B}' --headless -d '{D}' -o '{O}' -i {A['lf_adim']} --strategy {A['lf_strateji']} --max-cap {A['cap']} "
           f"-r 1 --min-track-length 0 {'--pose-opt ' if A['lf_poz'] else ''}--export ply")
    t = time.time()
    kos(ad, on + cmd)
    plys = sorted(O.rglob("*.ply"), key=lambda p: p.stat().st_mtime)
    if not plys and not on:
        say(f"{ad}: ply yok, xvfb ile yeniden deneniyor")
        kos(f"{ad}_xvfb", "xvfb-run -a " + cmd)
        plys = sorted(O.rglob("*.ply"), key=lambda p: p.stat().st_mtime)
    if not plys:
        raise SystemExit(f"{ad}: LichtFeld ply üretmedi ({sh(f'ls -R {O} | head -20')})")
    dh.mkdir(parents=True, exist_ok=True)
    shutil.copy(plys[-1], son)
    for f in O.rglob("*"):
        if f.suffix in (".json", ".csv") and f.stat().st_size < 5e6:
            kopya(f, dh / f"{ad}_lf" / f.name)
    ozet(f"egitim_{ad}", {"dk": round((time.time() - t) / 60, 1), "ply": plys[-1].name})
    say(f"{ad}: LichtFeld bitti ({(time.time() - t) / 60:.0f} dk, {son.stat().st_size / 1e6:.0f} MB)")
    return True


# ---------------------------------------------------------------- ortak ölçüm (gsplat)
def ply_oku(p, dev, yalniz_dc=False):
    import torch
    from plyfile import PlyData
    v = PlyData.read(str(p))["vertex"]
    ad = v.data.dtype.names
    T = lambda *k: torch.tensor(np.stack([np.asarray(v[x], dtype=np.float32) for x in k], 1), device=dev)  # noqa: E731
    rest = sorted([x for x in ad if x.startswith("f_rest_")], key=lambda s: int(s.split("_")[-1]))
    n = len(v["x"])
    dc = T("f_dc_0", "f_dc_1", "f_dc_2")[:, None, :]
    sh_ = torch.cat([dc, T(*rest).reshape(n, 3, -1).transpose(1, 2)], 1) if rest and not yalniz_dc else dc
    q = T("rot_0", "rot_1", "rot_2", "rot_3")
    return {"means": T("x", "y", "z"), "quats": q / q.norm(dim=1, keepdim=True), "scales": torch.exp(T("scale_0", "scale_1", "scale_2")),
            "opac": torch.sigmoid(T("opacity")[:, 0]), "sh": sh_, "deg": int(round(sh_.shape[1] ** 0.5)) - 1, "n": n}


def sahne_donusumu(p):
    """Spirula scene_transform.json -> world_from_train (s, R, t) ya da None."""
    if not p or not Path(p).exists():
        return None
    w = json.loads(Path(p).read_text())["world_from_train"]
    return float(w["scale"]), np.array(w["rotation"]["matrix_3x3"], float), np.array(w["translation"], float)


def olc(deney):
    """Aynı test karelerinde tüm modeller: ham poz ve hizalanmış poz ile PSNR / renk düzeltmeli PSNR / SSIM / LPIPS."""
    import torch
    import torch.nn.functional as Fn
    import lpips
    from PIL import Image
    from gsplat import rasterization
    from torchmetrics.functional import structural_similarity_index_measure as ssim_f
    dev = "cuda"
    W = ROOT / deney
    dh = DE / deney / "ply"
    adaylar = []
    for poz in ("p0", "p1"):
        for eg, mod in (("spirula", "antialiased"), ("lf", "classic")):
            ad = f"{deney}_{poz}_{eg}"
            if (dh / f"{ad}.ply").exists() and (W / poz / "eval.json").exists():
                adaylar.append({"ad": ad, "poz": poz, "egitici": eg, "mod": mod, "ply": dh / f"{ad}.ply",
                                "st": dh / f"{ad}_scene_transform.json"})
    if not adaylar:
        say(f"olc {deney}: ölçülecek model yok")
        return False
    lp = lpips.LPIPS(net="alex", verbose=False).to(dev)
    E = {poz: {k["ad"]: k for k in json.loads((W / poz / "eval.json").read_text())} for poz in {a["poz"] for a in adaylar}}
    ortak = sorted(set.intersection(*[set(e) for e in E.values()]))
    say(f"olc {deney}: {len(adaylar)} model, ortak test karesi {len(ortak)}")

    def gt_al(k):
        return torch.tensor(np.asarray(Image.open(k["yol"]).convert("RGB")), device=dev).float() / 255

    def viewmat(k, wt):
        V = np.eye(4)
        V[:3, :3] = q2r(k["q"])
        V[:3, 3] = k["t"]
        if wt is not None:                       # model eğitim çerçevesinde: x_world = s R x + t
            s, R, t = wt
            V = np.block([[V[:3, :3] @ R, ((V[:3, :3] @ t + V[:3, 3]) / s)[:, None]], [np.zeros((1, 3)), np.ones((1, 1))]])
        return torch.tensor(V, dtype=torch.float32, device=dev)

    def kmat(k, b=1.0):
        c = k["kamera"]
        p = c["params"]
        fx, fy, cx, cy = (p[0], p[0], p[1], p[2]) if c["model"] in ("SIMPLE_PINHOLE", "SIMPLE_RADIAL") else p[:4]
        return torch.tensor([[fx * b, 0, cx * b], [0, fy * b, cy * b], [0, 0, 1]], dtype=torch.float32, device=dev)

    def ciz(m, V, K, w, h, mod):
        img, _, _ = rasterization(m["means"], m["quats"], m["scales"], m["opac"], m["sh"], V[None], K[None], w, h,
                                  sh_degree=m["deg"], rasterize_mode=mod, near_plane=0.01)
        return img[0].clamp(0, 1)

    def metrik(r, g):
        mse = ((r - g) ** 2).mean()
        X = torch.cat([r.reshape(-1, 3), torch.ones_like(r[..., :1]).reshape(-1, 1)], 1)
        sec = torch.randperm(X.shape[0], device=dev)[:200000]
        Am = torch.linalg.lstsq(X[sec], g.reshape(-1, 3)[sec]).solution
        rc = (X @ Am).reshape(g.shape).clamp(0, 1)
        rr, gg = r.permute(2, 0, 1)[None], g.permute(2, 0, 1)[None]
        return {"psnr": float(-10 * torch.log10(mse)), "psnr_rk": float(-10 * torch.log10(((rc - g) ** 2).mean())),
                "ssim": float(ssim_f(rr, gg, data_range=1.0)), "lpips": float(lp(rr * 2 - 1, gg * 2 - 1))}

    def so3(w):
        th = torch.sqrt((w * w).sum() + 1e-12)
        k = w / th
        Kx = torch.stack([torch.stack([0 * th, -k[2], k[1]]), torch.stack([k[2], 0 * th, -k[0]]), torch.stack([-k[1], k[0], 0 * th])])
        return torch.eye(3, device=dev) + torch.sin(th) * Kx + (1 - torch.cos(th)) * Kx @ Kx

    def hizala(m, V0, K, w, h, g, mod, olcek):
        """Test pozunu modele oturtur: çeyrek çözünürlükte, kamera çerçevesinde küçük SE(3) düzeltmesi (L1)."""
        w2, h2 = w // 4, h // 4
        K2 = K.clone()
        K2[:2] *= 0.25
        g2 = Fn.interpolate(g.permute(2, 0, 1)[None], size=(h2, w2), mode="area")[0].permute(1, 2, 0)
        xi = torch.zeros(6, device=dev, requires_grad=True)
        opt = torch.optim.Adam([xi], lr=1e-3)

        def dT():
            top = torch.cat([so3(xi[:3]), (xi[3:] * olcek)[:, None]], 1)
            return torch.cat([top, torch.tensor([[0, 0, 0, 1.0]], device=dev)], 0)

        for _ in range(A["hizala_adim"]):
            img, _, _ = rasterization(m["means"], m["quats"], m["scales"], m["opac"], m["sh"], (dT() @ V0)[None], K2[None],
                                      w2, h2, sh_degree=m["deg"], rasterize_mode=mod, near_plane=0.01)
            loss = (img[0] - g2).abs().mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
        with torch.no_grad():
            return dT() @ V0

    sonuc = {}
    onceki_p = DE / deney / f"sonuc_{deney}.json"
    try:
        onceki = json.loads(onceki_p.read_text()) if onceki_p.exists() else {}
    except Exception:  # noqa: BLE001
        onceki = {}
    G = DE / deney / "gorseller"
    G.mkdir(parents=True, exist_ok=True)
    ornek = ortak[:: max(1, len(ortak) // 4)][:4]
    gorsel = {a: [] for a in ornek}
    for md in adaylar:
        m = ply_oku(md["ply"], dev)
        Ep = E[md["poz"]]
        C = np.array([(-q2r(k["q"]).T @ np.array(k["t"])) for k in Ep.values()])
        olcek = float(np.median(np.linalg.norm(C - C.mean(0), axis=1))) * 0.05
        wt = sahne_donusumu(md["st"])
        secim = None
        if wt is not None:                      # Spirula ply'si dünya mı eğitim çerçevesinde mi? İlk 3 karede dene.
            with torch.no_grad():
                ps = {}
                for ad_, w_ in (("dunya", None), ("egitim", wt)):
                    ps[ad_] = np.mean([metrik(ciz(m, viewmat(Ep[a], w_), kmat(Ep[a]), Ep[a]["kamera"]["w"], Ep[a]["kamera"]["h"],
                                                  md["mod"]), gt_al(Ep[a]))["psnr"] for a in ortak[:3]])
            secim = max(ps, key=ps.get)
            wt = None if secim == "dunya" else wt
            say(f"olc {md['ad']}: scene_transform denemesi {ps} -> {secim}")
        boyut = md["ply"].stat().st_size
        eski = onceki.get(md["ad"], {})
        tekrar = eski.get("ply_boyut") == boyut and eski.get("olc_surum") == OLC_SURUM
        tek = []
        for i_, a in enumerate(ortak):
            hiz = i_ % A["hizala_seyrek"] == 0 or a in gorsel
            if tekrar and a not in gorsel:
                continue
            k = Ep[a]
            g = gt_al(k)
            V, K, w, h = viewmat(k, wt), kmat(k), k["kamera"]["w"], k["kamera"]["h"]
            with torch.no_grad():
                r = ciz(m, V, K, w, h, md["mod"])
                ham = metrik(r, g)
            hz, rh = {}, r
            if hiz:
                Vh = hizala(m, V, K, w, h, g, md["mod"], olcek / (wt[0] if wt else 1.0))
                with torch.no_grad():
                    rh = ciz(m, Vh, K, w, h, md["mod"])
                    hz = metrik(rh, g)
            if not tekrar and (i_ % A["hizala_seyrek"] == 0 or not hiz):
                tek.append({"ad": a, **ham, **{f"h_{x}": v for x, v in hz.items()}})
            elif not tekrar:
                tek.append({"ad": a, **ham})
            if a in gorsel:
                gorsel[a].append((md["ad"], rh.cpu()))
                if len(gorsel[a]) == 1:
                    gorsel[a].insert(0, ("gercek", g.cpu()))
        if tekrar:
            sonuc[md["ad"]] = eski
            say(f"olc {md['ad']}: önceki ölçüm kullanıldı (yalnız örnek görseller yeniden çizildi)")
            del m
            torch.cuda.empty_cache()
            continue
        anahtar = sorted({x for t in tek for x in t if x != "ad"})
        ort = {x: round(float(np.mean([t[x] for t in tek if x in t])), 4) for x in anahtar}
        sonuc[md["ad"]] = {**ort, "n_test": len(tek), "n_hizali": sum("h_psnr" in t for t in tek), "gauss": m["n"],
                           "scene_transform": secim, "ply_boyut": boyut, "olc_surum": OLC_SURUM, "kare": tek}
        say(f"olc {md['ad']}: ham PSNR {ort['psnr']:.2f} / rk {ort['psnr_rk']:.2f} / SSIM {ort['ssim']:.3f} / LPIPS {ort['lpips']:.3f} | "
            f"hizalı PSNR {ort['h_psnr']:.2f} / LPIPS {ort['h_lpips']:.3f} | {m['n'] / 1e6:.2f}M")
        del m
        torch.cuda.empty_cache()
    from PIL import Image as Im
    for a, ims in gorsel.items():
        if not ims:
            continue
        H0, W0 = ims[0][1].shape[:2]   # poz kaynağına göre kare boyu birkaç piksel farklı olabilir: hepsini gerçeğin boyuna getir
        pan = [x[1] if tuple(x[1].shape[:2]) == (H0, W0) else
               torch.nn.functional.interpolate(x[1].permute(2, 0, 1)[None].float(), size=(H0, W0), mode="bilinear",
                                               align_corners=False)[0].permute(1, 2, 0) for x in ims]
        ust = torch.cat(pan, 1).clamp(0, 1).numpy()
        Im.fromarray((ust * 255).astype("uint8")).resize((ust.shape[1] // 3, ust.shape[0] // 3)).save(G / f"{deney}_{a.replace('/', '_')}")
    (G / f"{deney}_SIRA.txt").write_text("soldan sağa (hizalanmış pozla): " + " | ".join(x[0] for x in next(iter(gorsel.values()), [])))
    (DE / deney / f"sonuc_{deney}.json").write_text(json.dumps(sonuc, indent=1, ensure_ascii=False))
    ozet(f"olc_{deney}", {k: {x: v[x] for x in v if x != "kare"} for k, v in sonuc.items()})
    return True


# ---------------------------------------------------------------- B: birleştirme analizi
def b_analiz():
    """Ortak (LoopMap) modeli Hafta 8 Unity çerçevesine D3 sınıfı üzerinden taşır ve v6 birleştirmesiyle karşılaştırır."""
    import torch
    from plyfile import PlyData, PlyElement
    from scipy.spatial import cKDTree
    W = ROOT / "B"
    O = DE / "B" / "analiz"
    O.mkdir(parents=True, exist_ok=True)
    dh = DE / "B" / "ply"
    modeller = {eg: dh / f"B_p1_{eg}.ply" for eg in ("spirula", "lf") if (dh / f"B_p1_{eg}.ply").exists()}
    if not modeller:
        say("B analiz: henüz ortak model yok")
        return False
    L = {e["ad"]: e for e in json.loads((W / "liste.json").read_text())}
    P = json.loads((W / "lm" / "poses.json").read_text())
    C = {p["ad"]: np.array(p["c2w"]) for p in P}
    v6 = json.loads((V6 / "birlestir_d3d4.json").read_text())
    rapor = {}

    def af(Am, b):
        M = np.eye(4); M[:3, :3] = Am; M[:3, 3] = b
        return M

    def uy(M, X):
        return np.asarray(X) @ M[:3, :3].T + M[:3, 3]

    def gqd(d):
        return af(float(d["g"]) * np.array(d["Q"]), np.array(d["d"]))

    def sahne(yol):
        st = sahne_donusumu(next(Path(yol).rglob("scene_transform.json"), None))
        return af(st[0] * st[1], st[2]) if st else np.eye(4)

    # Hafta 8 SfM -> Unity (v6'nın sonunda yazılan dönüşümler; eğitim çerçevesi -> Unity ve Spirula sahne dönüşümü)
    M_s3 = gqd(v6["donusum_train_unity"]["d3_sinif"])
    M_k3 = gqd(v6["donusum_train_unity"]["d3_koridor"])
    T_s3U = M_s3 @ np.linalg.inv(sahne(v6["girdiler"]["sinif_b3"]))
    T_k3U = M_k3 @ np.linalg.inv(sahne(v6["girdiler"]["koridor_b3"]))
    YANSIMA = np.linalg.det(M_s3[:3, :3]) < 0
    Dz = np.diag([1.0, 1.0, -1.0]) if YANSIMA else np.eye(3)     # Unity sol el -> sağ el (U')

    def sfm_merkez(D):
        T = ROOT / "tmp_txt" / Path(D).name
        metne(model_sec(D), T)
        return {a: c for a, (c, _) in merkezler(txt_oku(T)[1]).items()}

    s3 = sfm_merkez(AKT / "sinif_B" / "sparse")
    k3 = sfm_merkez(D3 / "koridor" / "sfm" / "sparse_video")
    # D3 sınıf kameraları: LoopMap -> U' (benzerlik)
    es = [(a, L[a]["orijinal"]) for a in C if L[a]["parca"] == "d3s" and L[a]["orijinal"] in s3]
    x = np.array([C[a][:3, 3] for a, _ in es])
    y = np.array([Dz @ uy(T_s3U, s3[o][None])[0] for _, o in es])
    (s, R, t), ic = ransac_sim3(x, y)
    e = np.linalg.norm(s * x @ R.T + t - y, axis=1)
    rapor["hizalama_d3_sinif"] = {"kare": len(es), "ic": int(ic.sum()), "hata_cm": [round(float(np.median(e)) * 100, 1),
                                                                                  round(float(np.percentile(e, 90)) * 100, 1)]}
    T_LU = af(s * R, t)                                     # LoopMap -> U' (sağ el, metre)

    # Parça kamera konumları U'de; D3 koridor için v6 konumlarıyla karşılaştırma ve ayrı ölçek
    cam_U = {p: np.array([uy(T_LU, C[a][:3, 3][None])[0] for a in C if L[a]["parca"] == p]) for p in PARCALAR}
    ek = [(a, L[a]["orijinal"]) for a in C if L[a]["parca"] == "d3k" and L[a]["orijinal"] in k3]
    if len(ek) >= 12:
        xk = np.array([C[a][:3, 3] for a, _ in ek])
        yk = np.array([Dz @ uy(T_k3U, k3[o][None])[0] for _, o in ek])
        ek_ = np.linalg.norm(uy(T_LU, xk) - yk, axis=1)
        (sk, _, _), _ = ransac_sim3(xk, yk)
        rapor["d3_koridor_v6_ile"] = {"kare": len(ek), "konum_farki_cm": [round(float(np.median(ek_)) * 100, 1),
                                                                           round(float(np.percentile(ek_, 90)) * 100, 1)],
                                      "v6_parcasinin_olcek_orani": round(float(sk / s), 4)}
    # Sınıf kutuları (v6, Unity) ve kameraların nereye düştüğü
    def kutu_ici(X, k, p=0.0):
        x0, x1, z0, z1 = k
        return (X[:, 0] > x0 - p) & (X[:, 0] < x1 + p) & (X[:, 2] > z0 - p) & (X[:, 2] < z1 + p)
    k3k, k4k = v6.get("d3_sinif_kutusu"), v6.get("d4_sinif_kutusu")
    camU = {p: v @ Dz for p, v in cam_U.items()}            # U' -> U (Dz kendi tersi)
    rapor["kameralar_kutularda"] = {PARCA_AD[p]: {"D3_kutusunda": round(float(kutu_ici(v, k3k).mean()), 3),
                                                  "D4_kutusunda": round(float(kutu_ici(v, k4k).mean()), 3)}
                                    for p, v in camU.items() if len(v)}

    # Ortak modeli U'ye taşı (kopya: ortalama, ölçek, dönüş; SH yalnız DC ile karşılaştırmada)
    dev = "cuda"
    Rt = torch.tensor(R, dtype=torch.float32, device=dev)

    def tasi_LU(m):
        m = dict(m)
        m["means"] = (float(s) * m["means"] @ Rt.T + torch.tensor(t, dtype=torch.float32, device=dev))
        m["scales"] = m["scales"] * float(s)
        qR = torch.tensor(r2q(R), dtype=torch.float32, device=dev)
        w1, x1, y1, z1 = qR
        w2, x2, y2, z2 = m["quats"].unbind(1)
        m["quats"] = torch.stack([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                                  w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2], 1)
        return m

    def yansit(m):                                          # U <-> U' (z çevirme)
        if not YANSIMA:
            return m
        m = dict(m)
        m["means"] = m["means"] * torch.tensor([1, 1, -1.0], device=dev)
        q = m["quats"]
        m["quats"] = torch.stack([q[:, 0], -q[:, 1], -q[:, 2], q[:, 3]], 1)
        return m

    def opak_xyz(m, esik=0.5):
        return m["means"][m["opac"] > esik].cpu().numpy()

    ana = "spirula" if "spirula" in modeller else "lf"
    mj = {eg: tasi_LU(ply_oku(p, dev, yalniz_dc=True)) for eg, p in modeller.items()}
    v6m = yansit(ply_oku(V6 / "birlesik_d3d4_unity.ply", dev, yalniz_dc=True))
    Xj = opak_xyz(mj[ana]) @ Dz                              # U çerçevesinde (v6 ile aynı)

    def tepe(yv):
        h, e_ = np.histogram(yv, bins=np.arange(-0.6, 0.6, 0.02))
        h = np.convolve(h, np.ones(5) / 5, mode="same")
        return round(float(e_[np.argmax(h)] + .01), 3) if h.max() > 0 else None

    def yakin(X, Pc, r):
        return cKDTree(Pc[:, [0, 2]]).query(X[:, [0, 2]], workers=-1)[0] < r if len(Pc) else np.zeros(len(X), bool)

    rapor["zemin_kotu_m"] = {"ortak_model": {PARCA_AD[p]: tepe(Xj[yakin(Xj, camU[p], 1.0) & (Xj[:, 1] < 0.5), 1]) for p in PARCALAR},
                             "v6": v6.get("ozet", {}).get("zemin_kotu_m")}
    # D4 parçaları: v6 parçası ortak modele ne kadar uyuyor (benzerlik ICP, ölçek serbest)
    def icp(src, ref, n=30):
        agac = cKDTree(ref)
        d0 = float(np.median(agac.query(src, workers=-1)[0]))
        s_, R_, t_ = 1.0, np.eye(3), np.zeros(3)
        for _ in range(n):
            dd, ii = agac.query(s_ * src @ R_.T + t_, workers=-1)
            mm = dd < max(np.percentile(dd, 70), 0.03)
            s_, R_, t_ = umeyama(src[mm], ref[ii[mm]])
        d1 = float(np.median(agac.query(s_ * src @ R_.T + t_, workers=-1)[0]))
        return {"medyan_once_cm": round(d0 * 100, 1), "medyan_sonra_cm": round(d1 * 100, 1), "olcek": round(float(s_), 4),
                "aci_der": round(aci(R_), 2), "oteleme_cm": round(float(np.linalg.norm(t_)) * 100, 1)}

    rng = np.random.default_rng(0)

    def orn(X, n=200000):
        return X[rng.choice(len(X), min(n, len(X)), replace=False)] if len(X) else X

    rapor["v6_parcalari_ortak_modele_gore"] = {}
    for p, f in (("d4s", "d4_sinif_unity.ply"), ("d4k", "d4_koridor_unity.ply"), ("d3k", "d3_koridor_unity.ply"), ("d3s", "d3_sinif_unity.ply")):
        if not (V6 / f).exists() or not len(camU[p]):
            continue
        Xv = PlyData.read(str(V6 / f))["vertex"]
        op = 1 / (1 + np.exp(-np.asarray(Xv["opacity"], float)))
        Xv = np.c_[Xv["x"], Xv["y"], Xv["z"]].astype(float)[op > 0.5]
        ref = Xj[yakin(Xj, camU[p], 2.5)]
        if min(len(Xv), len(ref)) > 5000:
            rapor["v6_parcalari_ortak_modele_gore"][PARCA_AD[p]] = icp(orn(Xv), orn(ref))
    say("B analiz: " + json.dumps(rapor, ensure_ascii=False))

    # Ek yerlerinden aynı açılı görüntüler: gerçek kare | v6 birleşik | ortak model(ler)  (hepsi yalnız temel renk, SH0)
    from gsplat import rasterization
    from PIL import Image, ImageDraw
    _, imgs, _ = txt_oku(W / "p1" / "txt")
    cams = txt_oku(W / "p1" / "txt")[0]
    kim = {v["ad"]: v for v in imgs.values()}
    mU = {**{"v6 birleşik (H8)": v6m}, **{f"ortak model ({'Spirula' if eg == 'spirula' else 'LichtFeld'})": m for eg, m in mj.items()}}
    satirlar = []
    for a_, b_, et in (("d3k", "d3s", "D3 kapısı"), ("d4k", "d3k", "asansör önü"), ("d4k", "d4s", "D4 kapısı")):
        ada = [a for a in C if L[a]["parca"] == a_]
        if not ada or not len(cam_U[b_]):
            continue
        agac = cKDTree(cam_U[b_])
        uz = np.array([agac.query(uy(T_LU, C[a][:3, 3][None])[0])[0] for a in ada])
        secilen = []
        for i in np.argsort(uz):
            if all(abs(ada.index(ada[i]) - ada.index(x)) > 15 for x in secilen):
                secilen.append(ada[i])
            if len(secilen) == 2:
                break
        for a in secilen:
            v = kim[a]
            c = cams[v["cam"]]
            Rw2c = q2r(v["q"])
            c2w = np.eye(4); c2w[:3, :3] = Rw2c.T; c2w[:3, 3] = -Rw2c.T @ np.array(v["t"])
            c2wU = np.eye(4); c2wU[:3, :3] = R @ c2w[:3, :3]; c2wU[:3, 3] = uy(T_LU, c2w[:3, 3][None])[0]
            Vm = torch.tensor(np.linalg.inv(c2wU), dtype=torch.float32, device=dev)
            fx, fy, cx, cy = c["params"][:4]
            w2, h2 = c["w"] // 2, c["h"] // 2
            K = torch.tensor([[fx / 2, 0, cx / 2], [0, fy / 2, cy / 2], [0, 0, 1]], dtype=torch.float32, device=dev)
            parca = [np.asarray(Image.open(W / "img" / a).convert("RGB").resize((w2, h2)))]
            for ad_, m in mU.items():
                with torch.no_grad():
                    img, _, _ = rasterization(m["means"], m["quats"], m["scales"], m["opac"], m["sh"], Vm[None], K[None], w2, h2,
                                              sh_degree=0, near_plane=0.05)
                parca.append((img[0].clamp(0, 1).cpu().numpy() * 255).astype(np.uint8))
            satir = Image.fromarray(np.concatenate(parca, 1))
            ImageDraw.Draw(satir).text((10, 10), f"{et}: {a}", fill=(255, 255, 0))
            satirlar.append(satir)
    if satirlar:
        Wt = satirlar[0].width
        tum = Image.new("RGB", (Wt, sum(s_.height for s_ in satirlar)))
        yy = 0
        for s_ in satirlar:
            tum.paste(s_, (0, yy)); yy += s_.height
        tum.resize((Wt // 2, tum.height // 2)).save(O / "ek_yerleri.jpg", quality=90)
        (O / "ek_yerleri_SIRA.txt").write_text("soldan sağa: gerçek kare | " + " | ".join(mU))

    # Üstten görünüm: v6 birleşik ve ortak model, sınıf kutuları ve parça kameraları
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    f, ax = plt.subplots(1, 2, figsize=(24, 11))
    renk = {"d4s": "tab:blue", "d4k": "tab:cyan", "d3k": "tab:orange", "d3s": "tab:red"}
    for g_, (ad_, m) in zip(ax, (("v6 birleşik (H8)", v6m), (f"ortak model ({ana})", mj[ana]))):
        X = (m["means"].cpu().numpy() @ Dz)
        cc = np.clip(m["sh"][:, 0].cpu().numpy() * 0.28209479 + 0.5, 0, 1)
        mm = (m["opac"].cpu().numpy() > .5) & (X[:, 1] > 0.1) & (X[:, 1] < 2.4)
        i = rng.choice(np.flatnonzero(mm), min(250000, int(mm.sum())), replace=False)
        g_.scatter(X[i, 0], X[i, 2], s=.15, c=cc[i])
        for p in PARCALAR:
            if len(camU[p]):
                g_.plot(camU[p][:, 0], camU[p][:, 2], ".", c=renk[p], ms=1.5, label=f"{PARCA_AD[p]} kameraları (ortak)")
        for k_, cl in ((k3k, "r"), (k4k, "b")):
            if k_:
                g_.plot([k_[0], k_[1], k_[1], k_[0], k_[0]], [k_[2], k_[2], k_[3], k_[3], k_[2]], cl + "--", lw=.8)
        g_.set_facecolor("k"); g_.set_aspect("equal"); g_.set_title(ad_); g_.legend(markerscale=8, fontsize=8)
    f.tight_layout()
    f.savefig(O / "ustten.png", dpi=80)
    plt.close(f)

    # Ortak modeli Unity'ye yaz (metre, y yukarı, z çevrik); kameralardan 3 m'den uzak ve -0,5..4 m dışındaki Gaussianlar atılır
    try:
        sys.path.insert(0, str(H6 / "betikler_koridor"))
        import unity_ply
        from scipy.spatial.transform import Rotation
        t_ = PlyData.read(str(modeller[ana]))["vertex"].data.copy()
        A_ = Dz @ (s * R)
        g_s = float(np.cbrt(abs(np.linalg.det(A_)))); Q = A_ / g_s; d_ = Dz @ t
        X = np.c_[t_["x"], t_["y"], t_["z"]].astype(np.float64) * g_s @ Q.T + d_
        t_["x"], t_["y"], t_["z"] = X.T.astype(np.float32)
        for i in range(3):
            t_[f"scale_{i}"] = t_[f"scale_{i}"] + np.float32(np.log(g_s))
        q = np.c_[t_["rot_0"], t_["rot_1"], t_["rot_2"], t_["rot_3"]].astype(np.float64)
        q /= np.linalg.norm(q, axis=1, keepdims=True)
        Dm = np.diag([1, 1, -1.0]) if np.linalg.det(Q) < 0 else np.eye(3)
        qn = Rotation.from_matrix(Q @ Rotation.from_quat(q[:, [1, 2, 3, 0]]).as_matrix() @ Dm).as_quat()[:, [3, 0, 1, 2]]
        for i in range(4):
            t_[f"rot_{i}"] = qn[:, i].astype(np.float32)
        fr = sorted([a for a in t_.dtype.names if a.startswith("f_rest_")], key=lambda a: int(a[7:]))
        if fr:
            n = len(fr) // 3
            S = np.stack([t_[a] for a in fr], 1).astype(np.float64).reshape(-1, 3, n) @ unity_ply.sh_matrisi(Q)[:n, :n].T
            for j, a in enumerate(fr):
                t_[a] = S.reshape(-1, 3 * n)[:, j].astype(np.float32)
        tum_cam = np.concatenate([v for v in camU.values() if len(v)])
        tut = yakin(X, tum_cam, 3.0) & (X[:, 1] > -0.5) & (X[:, 1] < 4.0)
        hedef = dh / f"birlesik_loopmap_{ana}_unity.ply"
        PlyData([PlyElement.describe(t_[tut], "vertex")], byte_order="<").write(str(hedef))
        rapor["unity_ply"] = {"dosya": hedef.name, "gauss": int(tut.sum()), "mb": round(hedef.stat().st_size / 1e6, 1)}
    except Exception as e:  # noqa: BLE001
        rapor["unity_ply"] = {"hata": str(e)[:300]}
    (O / "analiz_B.json").write_text(json.dumps(rapor, indent=1, ensure_ascii=False, default=float))
    ozet("B_analiz", rapor)
    say("B analiz bitti: " + json.dumps(rapor, ensure_ascii=False, default=float))
    return True


# ---------------------------------------------------------------- akış
def hepsi():
    say(f"HAFTA 10 HAT başladı | {sh('nvidia-smi --query-gpu=name,memory.total --format=csv,noheader')} | ayar {json.dumps(A, ensure_ascii=False)}")
    d = denetim()
    A_on = "A" in A["deneyler"] and d["A_hazir"]
    B_on = "B" in A["deneyler"] and d["B_hazir"]
    if not (A_on or B_on):
        raise SystemExit("girdiler eksik (denetim.json)")
    k = kur()
    if not k["agirlik"]:
        say("UYARI LoopMap ağırlıkları yok: yalnız P0 (bizim SfM) eğitimleri yapılabilir")
    lfA, spA = DE / "A" / "ply", DE / "A" / "ply"
    WA, WB = ROOT / "A", ROOT / "B"
    if A_on:
        asama("A_p0", a_p0)
        if k["agirlik"] and asama("A_loopmap", a_loopmap):
            asama("A_p1", p1_veri, WA, WA / "img")
            asama("A_poz", a_poz)
    if B_on and k["agirlik"]:
        asama("B_mod", b_mod_hazirla)
        asama("B_veri", b_veri)
        if asama("B_loopmap", b_loopmap_parcali if A.get("b_mod") == "parcali" else b_loopmap):
            asama("B_p1", p1_veri, WB, WB / "img")
    # Önce LichtFeld (kısa): erken sonuç
    if A["lf"]:
        if A_on:
            asama("A_p0_lf", lf_egit, "A_p0_lf", WA / "p0" / "lf", lfA)
            if (WA / "p1" / "lf").exists():
                asama("A_p1_lf", lf_egit, "A_p1_lf", WA / "p1" / "lf", lfA)
        if B_on and (WB / "p1" / "lf").exists():
            asama("B_p1_lf", lf_egit, "B_p1_lf", WB / "p1" / "lf", DE / "B" / "ply")
    if A_on:
        asama("A_olc_ara", olc, "A")
    if B_on and (WB / "p1").exists():
        asama("B_analiz_ara", b_analiz)
    # Sonra Spirula (uzun)
    if A["spirula"]:
        if A_on:
            asama("A_p0_spirula", spirula_egit, "A_p0_spirula", WA / "p0" / "sp", spA)
            if (WA / "p1" / "sp").exists():
                asama("A_p1_spirula", spirula_egit, "A_p1_spirula", WA / "p1" / "sp", spA)
        if B_on and (WB / "p1" / "sp").exists():
            asama("B_p1_spirula", spirula_egit, "B_p1_spirula", WB / "p1" / "sp", DE / "B" / "ply")
    if A_on:
        asama("A_olc", olc, "A")
    if B_on and (WB / "p1").exists():
        asama("B_olc", olc, "B")
        asama("B_analiz", b_analiz)
    say(f"HAFTA 10 HAT BİTTİ ({(time.time() - T0) / 60:.0f} dk)")
    (DE / "bitti.json").write_text(json.dumps({"utc": time.strftime("%F %T", time.gmtime()), "dk": round((time.time() - T0) / 60)}))


if __name__ == "__main__":
    IS = sys.argv[1] if len(sys.argv) > 1 else "hepsi"
    {"denetim": denetim, "hepsi": hepsi, "olcA": lambda: olc("A"), "olcB": lambda: olc("B"), "analizB": b_analiz}[IS]()
