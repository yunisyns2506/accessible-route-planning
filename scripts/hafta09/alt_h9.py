"""Hafta 9 alternatif eğiticiler: Spirula modellerinin eğitildiği VERİNİN AYNISIYLA LichtFeld Studio ve Faster-GS.

Soru: Aynı kareler ve aynı SfM pozlarıyla başka bir eğitici daha iyi model çıkarır mı?

Akış (python3 alt_h9.py hepsi):
  1. Faster-GS kurulumu (NeRFICG + CUDA arka ucu), LichtFeld derlemesi arka planda (CPU, düşük öncelik).
  2. veri <tel>: Spirula'nın verisi (Drive kamera/<tel>/veri, kareler/egitim) -> lens bozulması pycolmap ile düzeltilir
     (PINHOLE; iki araç da bozulmasız görüntü istiyor). `_eval` kareleri eğitimden çıkarılır (Spirula'daki test kareleri).
  3. fgs <tel>: Faster-GS, MCMC, en çok 3M Gaussian, 30k adım.
  4. lf <tel>: LichtFeld Studio, MCMC, en çok 3M Gaussian, 30k adım, başsız.
  5. olc: Spirula (100k), LichtFeld ve Faster-GS ply'leri AYNI işleyiciyle (gsplat) aynı test karelerinde işlenir;
     PSNR, SSIM, LPIPS-alex, renk düzeltmeli PSNR. Yan yana görseller.
Çıktılar: Drive Hafta_9/kamera/alt/ (günlükler, ply'ler, sonuc_alt.json, gorseller/).
"""
import json, os, re, shutil, subprocess, sys, time, unicodedata
from pathlib import Path

MY = Path("/content/drive/MyDrive")
H9 = next(p for p in sorted(MY.iterdir()) if p.is_dir() and re.match(r"hafta[ _]*9[ _]", unicodedata.normalize("NFC", p.name).lower()))
BT, DRV = H9 / "betikler", H9 / "kamera"
DA = DRV / "alt"
ROOT = Path("/content/alt")
LOGS = ROOT / "logs"
NERF = Path("/content/nerficg")
TELEFONLAR = ("iphone11", "iphone18")
KLASOR = {"iphone11": "iPhone11", "iphone18": "iPhone18"}   # iç anahtar -> Drive'daki klasör/dosya adı


def kl(t):
    """Drive adı: iphone11 -> iPhone11, iphone18 -> iPhone18 (iphone11_gt -> iPhone11_gt); diğer adlar aynen kalır."""
    bas, alt, son = str(t).partition("_")
    return KLASOR.get(bas, bas) + alt + son
SPIRULA_PLY = {"iphone11": H9 / "ply_modeller" / "iPhone11_Spirula_100k.ply", "iphone18": H9 / "ply_modeller" / "iPhone18_Spirula_100k.ply"}
AYAR = {"adim": 30000, "cap": 3000000}
for d in (LOGS, DA / "logs"):
    d.mkdir(parents=True, exist_ok=True)
T0 = time.time()


def say(m):
    s = f"[{time.strftime('%d.%m %H:%M:%S', time.gmtime())} UTC + {(time.time() - T0) / 60:.1f} dk] {m}"
    print(s, flush=True)
    with open(LOGS / "hat.log", "a") as f:
        f.write(s + "\n")
    try:
        shutil.copy(LOGS / "hat.log", DA / "logs" / "hat.log")
    except Exception:
        pass


def kopya(a, b):
    try:
        shutil.copy(a, b)
    except Exception as e:
        print(f"kopya hatasi {a} -> {b}: {e}", flush=True)


def adim(ad, fn, *a):
    """Bir aşamayı çalıştır; istisna olursa izini günlüğe yaz ve devam et."""
    try:
        return fn(*a)
    except Exception:
        import traceback
        say(f"{ad}: İSTİSNA\n{traceback.format_exc()[-3000:]}")
        return False


def sh(c, **k):
    return subprocess.run(c, shell=True, capture_output=True, text=True, errors="replace", **k).stdout.strip()


def durum(anahtar, deger):
    p = DA / "durum.json"
    d = json.loads(p.read_text()) if p.exists() else {}
    d[anahtar] = deger
    p.write_text(json.dumps(d, indent=1, ensure_ascii=False))


def kos(ad, cmd, cwd=None, env=None):
    """Komutu günlüğe yazarak çalıştır; günlük her 60 sn Drive'a kopyalanır."""
    log = LOGS / f"{ad}.log"
    say(f"{ad} başladı: {cmd if isinstance(cmd, str) else ' '.join(map(str, cmd))[:300]}")
    t = time.time()
    with open(log, "w") as f:
        p = subprocess.Popen(cmd, shell=isinstance(cmd, str), stdout=f, stderr=subprocess.STDOUT, cwd=cwd,
                             env={**os.environ, **(env or {})})
        while p.poll() is None:
            time.sleep(60)
            kopya(log, DA / "logs" / log.name)
    kopya(log, DA / "logs" / log.name)
    say(f"{ad} bitti rc={p.returncode} ({(time.time() - t) / 60:.1f} dk) | son satır: {sh(f'tail -c 300 {log}').splitlines()[-1:] }")
    return p.returncode == 0


# ---------------------------------------------------------------- veri: bozulma düzeltme + eğitim/test ayrımı
def veri(tel):
    W = ROOT / tel
    if (W / "eval.json").exists():
        return W
    import pycolmap
    V = DRV / kl(tel) / "veri" / f"kamera_{kl(tel)}"
    E = DRV / kl(tel) / "kareler" / "egitim"
    for p in (W / "img", W / "sp"):
        p.mkdir(parents=True, exist_ok=True)
    say(f"veri {tel}: Drive'dan kopyalanıyor")
    sh(f"rsync -a '{V}/sparse/0/' '{W}/sp/'")
    sh(f"rsync -a '{E}/' '{W}/img/'")
    shutil.rmtree(W / "und", ignore_errors=True)
    say(f"veri {tel}: bozulma düzeltiliyor (pycolmap {pycolmap.__version__})")
    pycolmap.undistort_images(str(W / "und"), str(W / "sp"), str(W / "img"))
    rec = pycolmap.Reconstruction(str(W / "und" / "sparse"))
    T = W / "txt"; shutil.rmtree(T, ignore_errors=True); T.mkdir()
    rec.write_text(str(T))
    # images.txt: iki satır/görüntü
    lines = [l.rstrip("\n") for l in open(T / "images.txt") if not l.startswith("#")]
    imgs = {}
    for i in range(0, len(lines) - 1, 2):
        if not lines[i].strip():
            continue
        p = lines[i].split()
        imgs[int(p[0])] = {"bas": p, "p2": lines[i + 1]}
    eval_ids = {i for i, v in imgs.items() if "_eval" in v["bas"][9]}
    dusen = set()
    out3 = []
    for l in open(T / "points3D.txt"):
        if l.startswith("#") or not l.strip():
            continue
        p = l.split()
        tr = p[8:]
        kalan = [(tr[k], tr[k + 1]) for k in range(0, len(tr), 2) if int(tr[k]) not in eval_ids]
        if not kalan:
            dusen.add(p[0]); continue
        out3.append(" ".join(p[:8] + [x for ab in kalan for x in ab]))
    S = W / "train" / "sparse" / "0"; St = W / "train_txt"
    for d in (S, St, W / "train" / "images"):
        shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    shutil.copy(T / "cameras.txt", St / "cameras.txt")
    with open(St / "points3D.txt", "w") as f:
        f.write("\n".join(out3) + "\n")
    with open(St / "images.txt", "w") as f:
        for i, v in sorted(imgs.items()):
            if i in eval_ids:
                continue
            b = v["bas"]; ad = b[9]; yeni = ad.replace("/", "__")
            f.write(" ".join(b[:9] + [yeni]) + "\n")
            q = v["p2"].split()
            for k in range(2, len(q), 3):
                if q[k] in dusen:
                    q[k] = "-1"
            f.write(" ".join(q) + "\n")
            os.link(W / "und" / "images" / ad, W / "train" / "images" / yeni)
    pycolmap.Reconstruction(str(St)).write(str(S))
    # değerlendirme listesi (test kareleri + kontrol için birkaç eğitim karesi)
    cams = {c: {"model": rec.cameras[c].model.name, "params": list(map(float, rec.cameras[c].params)),
                "w": rec.cameras[c].width, "h": rec.cameras[c].height} for c in rec.cameras}
    ev, kontrol = [], []
    for i, v in sorted(imgs.items(), key=lambda kv: kv[1]["bas"][9]):
        b = v["bas"]
        kayit = {"ad": b[9], "yol": str(W / "und" / "images" / b[9]), "q": list(map(float, b[1:5])),
                 "t": list(map(float, b[5:8])), "kamera": cams[int(b[8])]}
        (ev if i in eval_ids else kontrol).append(kayit)
    kontrol = kontrol[::max(1, len(kontrol) // 12)][:12]
    st = {"egitim": len(imgs) - len(eval_ids), "test": len(eval_ids), "nokta": len(out3), "dusen_nokta": len(dusen),
          "kameralar": cams}
    (W / "eval.json").write_text(json.dumps({"test": ev, "kontrol": kontrol, "ozet": st}))
    say(f"veri {tel} hazır: {json.dumps({k: v for k, v in st.items() if k != 'kameralar'})} | kamera {list(cams.values())[0]['model']}")
    durum(f"veri_{tel}", st)
    return W


# ---------------------------------------------------------------- Faster-GS
def fgs(tel):
    W = veri(tel)
    hedef = DA / kl(tel) / "fastergs.ply"
    if hedef.exists():
        return True
    import yaml
    ad = f"fgs_{kl(tel)}"
    cfg = NERF / "configs" / f"{ad}.yaml"
    if not cfg.exists():
        subprocess.run([sys.executable, "scripts/create_config.py", "-m", "FasterGS", "-d", "Colmap", "-o", ad], cwd=NERF, check=True)
    c = yaml.safe_load(open(cfg))

    def set_(yol, deger):
        d = c
        for k in yol[:-1]:
            d = d.setdefault(k, {})
        d[yol[-1]] = deger
    for cap in [int(x) for x in os.environ.get("FGS_CAPS", f"{AYAR['cap']},2000000,1500000").split(",")]:
        sonuc = _fgs_egit(tel, W, hedef, c, cfg, ad, set_, cap)
        if sonuc != "oom":
            return sonuc
        say(f"fgs {tel}: {cap} splat ile bellek yetmedi, daha dusuk sinirla yeniden")
    return False


def _fgs_egit(tel, W, hedef, c, cfg, ad, set_, cap):
    import yaml
    mc = os.environ.get("FGS_MCMC", "1") == "1"
    for yol, deger in [(("GLOBAL", "DATASET_TYPE"), "Colmap"), (("GLOBAL", "RANDOM_SEED"), 1),
                       (("DATASET", "NEAR_PLANE"), float(os.environ.get("FGS_NEAR", "0.1"))),
                       (("DATASET", "PATH"), str(W / "train")), (("DATASET", "TEST_STEP"), 0),
                       (("DATASET", "APPLY_PCA"), False), (("DATASET", "IMAGE_SCALE_FACTOR"), None),
                       (("DATASET", "NORMALIZE_CUBE"), None), (("DATASET", "NORMALIZE_RECENTER"), False),
                       (("TRAINING", "MODEL_NAME"), ad), (("TRAINING", "NUM_ITERATIONS"), AYAR["adim"]),
                       (("TRAINING", "USE_MCMC"), mc), (("TRAINING", "MAX_PRIMITIVES"), cap),
                       (("TRAINING", "DENSIFICATION_END_ITERATION"), 24900 if mc else 15000),
                       (("TRAINING", "MORTON_ORDERING_END_ITERATION"), 25000),
                       (("TRAINING", "LOSS", "LAMBDA_OPACITY_REGULARIZATION"), 0.01 if mc else 0.0),
                       (("TRAINING", "LOSS", "LAMBDA_SCALE_REGULARIZATION"), 0.01 if mc else 0.0),
                       (("TRAINING", "OPTIMIZER", "LEARNING_RATE_OPACITIES"), 0.05 if mc else 0.025),
                       (("TRAINING", "DATA", "PRELOADING_LEVEL"), 1), (("TRAINING", "GUI", "ACTIVATE"), False),
                       (("TRAINING", "WANDB", "ACTIVATE"), False), (("TRAINING", "BACKUP", "RENDER_TESTSET"), False),
                       (("TRAINING", "TIMING", "ACTIVATE"), True)]:
        set_(yol, deger)
    yaml.safe_dump(c, open(cfg, "w"), sort_keys=False)
    shutil.copy(cfg, DA / "logs" / cfg.name)
    cuda = Path("/content/fgs_cuda.txt").read_text().strip()
    env = {"CUDA_HOME": cuda, "PATH": f"{cuda}/bin:" + os.environ["PATH"]}
    t = time.time()
    ok = kos(f"fgs_{kl(tel)}", [sys.executable, "-u", "scripts/train.py", "-c", f"configs/{ad}.yaml"], cwd=NERF, env=env)
    sure = (time.time() - t) / 60
    runs = sorted((NERF / "output" / "FasterGS").glob(f"{ad}_*"), key=lambda p: p.stat().st_mtime)
    if not ok or not runs or not (runs[-1] / "checkpoints" / "final.pt").exists():
        log = LOGS / f"fgs_{kl(tel)}.log"
        if log.exists() and "OutOfMemoryError" in log.read_text(errors="ignore")[-20000:]:
            shutil.copy(log, DA / "logs" / f"fgs_{kl(tel)}_oom_{cap}.log")
            return "oom"
        say(f"fgs {tel}: EĞİTİM HATASI"); durum(f"fgs_{tel}", {"hata": True}); return False
    R = runs[-1]
    subprocess.run([sys.executable, "scripts/convert_to_ply.py", "-d", str(R)], cwd=NERF, env={**os.environ, **env})
    (DA / kl(tel)).mkdir(parents=True, exist_ok=True)
    shutil.copy(R / "final.ply", hedef)
    for f in ("n_gaussians.txt", "vram_stats.txt", "timings.txt", "training_config.yaml"):
        if (R / f).exists():
            shutil.copy(R / f, DA / kl(tel) / f"fastergs_{f}")
    durum(f"fgs_{tel}", {"dk": round(sure, 1), "cap": cap, "mcmc": mc, "n": sh(f"cat '{R}/n_gaussians.txt'")})
    say(f"fgs {tel}: ply Drive'da ({hedef.stat().st_size / 1e6:.0f} MB), {sure:.0f} dk")
    return True


# ---------------------------------------------------------------- LichtFeld Studio
def lf(tel):
    W = veri(tel)
    hedef = DA / kl(tel) / "lichtfeld.ply"
    if hedef.exists():
        return True
    B = Path("/content/lfs_bin.txt").read_text().strip()
    O = ROOT / f"lf_{tel}"; shutil.rmtree(O, ignore_errors=True); O.mkdir()
    on = "xvfb-run -a " if Path("/content/lfs_xvfb.txt").exists() else ""
    cmd = (f"{on}'{B}' --headless -d '{W / 'train'}' -o '{O}' -i {AYAR['adim']} --strategy mcmc "
           f"--max-cap {AYAR['cap']} -r 1 --export ply")
    t = time.time()
    ok = kos(f"lf_{kl(tel)}", cmd)
    sure = (time.time() - t) / 60
    plys = sorted(O.rglob("*.ply"), key=lambda p: p.stat().st_mtime)
    if not plys and not on and not ok:
        say(f"lf {tel}: ply yok, xvfb ile yeniden deneniyor")
        ok = kos(f"lf_{kl(tel)}_xvfb", "xvfb-run -a " + cmd)
        plys = sorted(O.rglob("*.ply"), key=lambda p: p.stat().st_mtime)
    if not plys:
        say(f"lf {tel}: EĞİTİM HATASI (ply yok; çıktı: {sh(f'ls -R {O} | head -30')})"); durum(f"lf_{tel}", {"hata": True}); return False
    (DA / kl(tel)).mkdir(parents=True, exist_ok=True)
    shutil.copy(plys[-1], hedef)
    sh(f"cd '{O}' && find . -maxdepth 3 \\( -name '*.json' -o -name '*.csv' -o -name '*.txt' \\) -size -5M -exec cp --parents {{}} '{DA / kl(tel)}/' \\;")
    durum(f"lf_{tel}", {"dk": round(sure, 1), "ply": plys[-1].name})
    say(f"lf {tel}: ply Drive'da ({plys[-1].name}, {hedef.stat().st_size / 1e6:.0f} MB), {sure:.0f} dk")
    return True


# ---------------------------------------------------------------- ortak ölçüm (gsplat)
def ply_oku(p, dev):
    import numpy as np, torch
    from plyfile import PlyData
    v = PlyData.read(str(p))["vertex"]
    ad = v.data.dtype.names
    gerek = ["x", "y", "z", "f_dc_0", "opacity", "scale_0", "rot_0"]
    if not all(g in ad for g in gerek):
        raise ValueError(f"standart 3DGS ply değil; alanlar: {ad[:30]}")
    A = lambda *k: torch.tensor(np.stack([np.asarray(v[x], dtype=np.float32) for x in k], 1), device=dev)
    rest = sorted([x for x in ad if x.startswith("f_rest_")], key=lambda s: int(s.split("_")[-1]))
    n = len(v["x"])
    dc = A("f_dc_0", "f_dc_1", "f_dc_2")[:, None, :]
    if rest:
        r = A(*rest).reshape(n, 3, -1).transpose(1, 2)
        sh_ = torch.cat([dc, r], 1)
    else:
        sh_ = dc
    deg = int(round((sh_.shape[1]) ** 0.5)) - 1
    q = A("rot_0", "rot_1", "rot_2", "rot_3")
    return {"means": A("x", "y", "z"), "quats": q / q.norm(dim=1, keepdim=True), "scales": torch.exp(A("scale_0", "scale_1", "scale_2")),
            "opac": torch.sigmoid(A("opacity")[:, 0]), "sh": sh_, "deg": deg, "n": n, "alanlar": list(ad)[:12]}


def olc():
    import numpy as np, torch, lpips
    from PIL import Image
    from gsplat import rasterization
    from torchmetrics.functional import structural_similarity_index_measure as ssim_f
    dev = "cuda"
    lp = lpips.LPIPS(net="alex", verbose=False).to(dev)
    sonuc = json.loads((DA / "sonuc_alt.json").read_text()) if (DA / "sonuc_alt.json").exists() else {}
    G = DA / "gorseller"; G.mkdir(exist_ok=True)

    def qmat(q):
        w, x, y, z = q
        return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                         [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                         [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])

    def isle(m, k, mod):
        c = k["kamera"]; p = c["params"]
        fx, fy, cx, cy = (p[0], p[0], p[1], p[2]) if c["model"] == "SIMPLE_PINHOLE" else p[:4]
        V = np.eye(4); V[:3, :3] = qmat(k["q"]); V[:3, 3] = k["t"]
        K = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]])
        img, _, _ = rasterization(m["means"], m["quats"], m["scales"], m["opac"], m["sh"],
                                  torch.tensor(V, dtype=torch.float32, device=dev)[None],
                                  torch.tensor(K, dtype=torch.float32, device=dev)[None], c["w"], c["h"],
                                  sh_degree=m["deg"], rasterize_mode=mod, near_plane=0.01)
        return img[0].clamp(0, 1)

    def metrik(r, g):
        mse = ((r - g) ** 2).mean()
        X = torch.cat([r.reshape(-1, 3), torch.ones_like(r[..., :1]).reshape(-1, 1)], 1)
        sec = torch.randperm(X.shape[0], device=dev)[:200000]
        A = torch.linalg.lstsq(X[sec], g.reshape(-1, 3)[sec]).solution
        rc = (X @ A).reshape(g.shape).clamp(0, 1)
        rr, gg = r.permute(2, 0, 1)[None], g.permute(2, 0, 1)[None]
        return {"psnr": float(-10 * torch.log10(mse)), "psnr_rk": float(-10 * torch.log10(((rc - g) ** 2).mean())),
                "ssim": float(ssim_f(rr, gg, data_range=1.0)), "lpips": float(lp(rr * 2 - 1, gg * 2 - 1))}

    for tel in TELEFONLAR:
        W = veri(tel)
        E = json.loads((W / "eval.json").read_text())
        gt = {k["ad"]: torch.tensor(np.asarray(Image.open(k["yol"]).convert("RGB")), device=dev).float() / 255
              for k in E["test"] + E["kontrol"]}
        modeller = {"Spirula (100k)": SPIRULA_PLY[tel], "LichtFeld (30k)": DA / kl(tel) / "lichtfeld.ply",
                    "Faster-GS (30k)": DA / kl(tel) / "fastergs.ply"}
        ornek = [k["ad"] for k in E["test"][:: max(1, len(E["test"]) // 4)][:4]]
        gorsel = {a: [gt[a]] for a in ornek}
        for isim, p in modeller.items():
            if not p.exists():
                say(f"olc {tel}/{isim}: ply yok, atlandı"); continue
            yerel = ROOT / "ply" / tel / p.name
            yerel.parent.mkdir(parents=True, exist_ok=True)
            if not yerel.exists():
                shutil.copy(p, yerel)
            try:
                m = ply_oku(yerel, dev)
            except Exception as e:
                say(f"olc {tel}/{isim}: okunamadı: {e}"); sonuc.setdefault(tel, {})[isim] = {"hata": str(e)}; continue
            modlar = ["classic", "antialiased"] if isim.startswith("Spirula") else ["classic"]
            for mod in modlar:
                ad = isim + ("" if mod == "classic" else " [mip işleme]")
                tek, kon = [], []
                with torch.no_grad():
                    for k in E["test"]:
                        r = isle(m, k, mod); tek.append(metrik(r, gt[k["ad"]]) | {"ad": k["ad"]})
                        if mod == "classic" and k["ad"] in gorsel:
                            gorsel[k["ad"]].append(r)
                    for k in E["kontrol"]:
                        kon.append(metrik(isle(m, k, mod), gt[k["ad"]])["psnr"])
                ort = {x: float(np.mean([t[x] for t in tek])) for x in ("psnr", "psnr_rk", "ssim", "lpips")}
                sonuc.setdefault(tel, {})[ad] = {**ort, "n_test": len(tek), "kontrol_psnr_egitim": float(np.mean(kon)),
                                                  "gauss": m["n"], "kare": tek}
                say(f"olc {tel}/{ad}: PSNR {ort['psnr']:.2f} | PSNR-rk {ort['psnr_rk']:.2f} | SSIM {ort['ssim']:.3f} | "
                    f"LPIPS {ort['lpips']:.3f} | eğitim karesi PSNR {np.mean(kon):.2f} | {m['n'] / 1e6:.2f}M")
            del m; torch.cuda.empty_cache()
        for a, ims in gorsel.items():
            ust = torch.cat(ims, 1).cpu().numpy()
            Image.fromarray((ust * 255).astype("uint8")).resize((ust.shape[1] // 2, ust.shape[0] // 2)).save(G / f"{kl(tel)}_{a.replace('/', '_')}")
        (G / f"{kl(tel)}_SIRA.txt").write_text("soldan sağa: gerçek kare | " + " | ".join(k for k, p in modeller.items() if p.exists()))
    (DA / "sonuc_alt.json").write_text(json.dumps(sonuc, indent=1, ensure_ascii=False))
    say("ÖLÇÜM BİTTİ: " + json.dumps({t: {k: {x: round(v[x], 3) for x in ("psnr", "psnr_rk", "ssim", "lpips")} for k, v in d.items() if "psnr" in v}
                                      for t, d in sonuc.items()}, ensure_ascii=False))
    return True


def gsplat_kur():
    if subprocess.run([sys.executable, "-c", "import gsplat"], capture_output=True).returncode == 0:
        return True
    cuda = Path("/content/fgs_cuda.txt").read_text().strip() if Path("/content/fgs_cuda.txt").exists() else "/usr/local/cuda"
    os.environ.update({"CUDA_HOME": cuda, "PATH": f"{cuda}/bin:" + os.environ["PATH"],
                       "TORCH_CUDA_ARCH_LIST": sh("nvidia-smi --query-gpu=compute_cap --format=csv,noheader").splitlines()[0]})
    ok = kos("kurulum_gsplat", f"{sys.executable} -m pip install gsplat lpips torchmetrics plyfile && "
                               f"{sys.executable} -c \"import torch, gsplat; from gsplat import rasterization; "
                               f"m=torch.zeros(1,3,device='cuda'); print('gsplat', gsplat.__version__)\"")
    return ok


def hepsi():
    say(f"ALT HAT başladı | {sh('nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader')} | CPU {os.cpu_count()} | "
        f"ayar {AYAR}")
    fgs_ok = kos("kurulum_fgs", f"bash '{BT}/kurulum_fgs.sh' '{LOGS}'")
    lf_p = subprocess.Popen(f"nice -n 15 bash '{BT}/kurulum_lf.sh' '{LOGS}' '{DA / 'onbellek'}' > '{LOGS}/kurulum_lf_cikti.log' 2>&1",
                            shell=True)
    say("LichtFeld derlemesi arka planda başladı")
    for tel in TELEFONLAR:
        adim(f"veri {tel}", veri, tel)
    if fgs_ok:
        for tel in TELEFONLAR:
            adim(f"fgs {tel}", fgs, tel)
    else:
        say("Faster-GS kurulamadı; atlanıyor")
    adim("gsplat", gsplat_kur)
    while lf_p.poll() is None:
        time.sleep(60)
        for f in ("kurulum_lf.log", "kurulum_lf_derleme.log"):
            if (LOGS / f).exists():
                kopya(LOGS / f, DA / "logs" / f)
    for f in ("kurulum_lf.log", "kurulum_lf_derleme.log", "lfs_yardim.txt"):
        if (LOGS / f).exists():
            kopya(LOGS / f, DA / "logs" / f)
    if lf_p.returncode == 0 and Path("/content/lfs_bin.txt").exists():
        for tel in TELEFONLAR:
            adim(f"lf {tel}", lf, tel)
    else:
        say(f"LichtFeld kurulamadı (rc={lf_p.returncode}); atlanıyor")
    adim("olc", olc)
    say("ALT HAT BİTTİ")


if __name__ == "__main__":
    IS = sys.argv[1] if len(sys.argv) > 1 else "hepsi"
    {"hepsi": hepsi, "olc": olc, "gsplat": gsplat_kur}.get(IS, lambda: {"veri": veri, "fgs": fgs, "lf": lf}[IS](sys.argv[2]))()
