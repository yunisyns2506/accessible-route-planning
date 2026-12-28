"""LoopMap (Meta Reality Labs + CMU, FAIR Noncommercial Research License) ile kamera pozları ve nokta bulutu.

Ayrı sanal ortamda çalışır (/content/lmenv; kurulum_h10.sh kurar):
  /content/lmenv/bin/python h10_loopmap.py <liste.json> <cikis_klasoru> --ckpt <model.safetensors>
liste.json: [{"ad": "...jpg", "yol": "/content/...jpg", "parca": "d3s"}, ...]  (sıra = çekim sırası)

Çıktı (cikis_klasoru):
  poses.json  her kare: ad, parca, c2w (OpenCV, 4x4, ilk kareye göre, ölçek göreli), K (KAYNAK çözünürlükte, COLMAP
              piksel kuralı: ilk pikselin merkezi 0,5), w, h (kaynak boyutu)
  points.npz  xyz, rgb (0-255), view (kare sırası), uv (kaynak çözünürlükte COLMAP pikseli)
  meta.json   süre, durma adımı (K_stop), kullanılan bellek kipi, tepe GPU belleği, çıkarım boyutu

Not: loopmap-export-colmap görüntüleri çıkarım çözünürlüğünde (uzun kenar 512) yazar; burada pozlar ve iç parametreler
kaynak çözünürlüğe çevrilir, böylece eğitim tam çözünürlüklü karelerle yapılır.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch


def s2i(tr):
    """ImageTransform.source_to_inference (özellik ya da yöntem olabilir) -> 3x3 numpy."""
    S = tr.source_to_inference
    S = S() if callable(S) else S
    return np.asarray(S.cpu() if hasattr(S, "cpu") else S, dtype=np.float64)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("liste")
    ap.add_argument("cikis")
    ap.add_argument("--ckpt", default="")
    ap.add_argument("--uzun", type=int, default=512, help="çıkarım uzun kenarı (16'nın katı)")
    ap.add_argument("--nokta", type=int, default=300000, help="toplam başlangıç noktası")
    ap.add_argument("--en_cok_adim", type=int, default=16, help="döngü üst sınırı (kendi kendine durma bundan önce durur)")
    a = ap.parse_args()
    O = Path(a.cikis)
    O.mkdir(parents=True, exist_ok=True)
    L = json.loads(Path(a.liste).read_text())
    meta = {"kare": len(L), "uzun_kenar": a.uzun, "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"}

    from loopmap import LoopMapper, load_image_sequence

    t0 = time.time()
    seq = load_image_sequence([e["yol"] for e in L], long_side=a.uzun)
    meta["yukleme_sn"] = round(time.time() - t0, 1)
    meta["cikarim_hw"] = list(seq.transforms[0].inference_hw)
    print(f"{len(L)} kare yüklendi ({meta['yukleme_sn']} sn), çıkarım boyutu {meta['cikarim_hw']}", flush=True)

    def yukle(kip):
        if a.ckpt and Path(a.ckpt).exists():
            return LoopMapper.from_checkpoint(a.ckpt, device="cuda", **kip)
        return LoopMapper.from_pretrained("facebook/loopmap", device="cuda", **kip)

    # Bellek kipleri (modeli yüklerken verilir): önce varsayılan (hızlı), taşarsa düşük bellek, en son ana belleğe aktarma
    kipler = [{"accelerate": "auto", "memory_efficient": "auto"},
              {"accelerate": "low_vram", "memory_efficient": "low_vram"},
              {"accelerate": "low_vram", "memory_efficient": "offload"}]
    sonuc = mapper = None
    for kip in kipler:
        del mapper
        mapper = None
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        t0 = time.time()
        try:
            mapper = yukle(kip)
            meta["model_yukleme_sn"] = round(time.time() - t0, 1)
            t0 = time.time()
            sonuc = mapper.loop(seq.images, max_steps=a.en_cok_adim)
            meta["kip"] = kip
            meta["dongu_sn"] = round(time.time() - t0, 1)
            break
        except torch.cuda.OutOfMemoryError as e:
            print(f"bellek yetmedi ({kip}): {str(e)[:200]}", flush=True)
            meta.setdefault("bellek_hatalari", []).append(kip)
            sonuc = None
    if sonuc is None:
        raise SystemExit("LoopMap hiçbir bellek kipinde sığmadı")
    rec = getattr(sonuc, "stop_result", None) or sonuc.primary
    for k_, ad_ in (("durma_adimi", "stop_step"), ("durdu", "stopped"), ("calisan_adim", "executed_steps")):
        v_ = getattr(sonuc, ad_, None)
        meta[k_] = v_ if isinstance(v_, (bool, type(None))) else int(v_)
    sg = getattr(sonuc, "signals", None)
    meta["sinyaller"] = [round(float(x), 5) for x in sg] if sg is not None else None
    meta["adim"] = getattr(rec, "refinement_steps", None)
    meta["tepe_gpu_gib"] = round(torch.cuda.max_memory_allocated() / 2 ** 30, 2)
    print(f"döngü bitti: durma {meta['durma_adimi']} ({meta['dongu_sn']} sn, kip {meta['kip']}, tepe {meta['tepe_gpu_gib']} GiB)", flush=True)

    c2w = rec.camera_to_world.float().cpu().numpy()
    Kin = rec.intrinsics.float().cpu().numpy()
    poses = []
    for i, e in enumerate(L):
        tr = seq.transforms[i]
        S = s2i(tr)                        # kaynak piksel merkezi -> çıkarım piksel merkezi (ilk piksel 0)
        Ks = np.linalg.inv(S) @ Kin[i]                    # kaynak çözünürlükte, ilk piksel merkezi 0
        Ks[0, 2] += 0.5
        Ks[1, 2] += 0.5                                   # COLMAP kuralı: ilk pikselin merkezi 0,5
        h, w = tr.source_hw
        poses.append({"ad": e["ad"], "parca": e.get("parca", ""), "c2w": c2w[i].tolist(), "K": Ks.tolist(), "w": int(w), "h": int(h)})
    (O / "poses.json").write_text(json.dumps(poses))

    # Başlangıç noktaları: her kareden eşit sayıda, derinlik kenarları ve en uzak %2 atılır
    g = torch.Generator(device="cpu").manual_seed(0)
    V = len(L)
    n_kare = max(50, a.nokta // V)
    xyz, rgb, view, uv = [], [], [], []
    for i in range(V):
        d = rec.depth[i].float().squeeze()
        P = rec.points[i].float().reshape(d.shape[0], d.shape[1], 3)
        ok = torch.isfinite(d) & (d > 0)
        ld = torch.log(d.clamp_min(1e-6))
        kenar = torch.zeros_like(ok)
        gx = (ld[:, 1:] - ld[:, :-1]).abs() > 0.05
        gy = (ld[1:, :] - ld[:-1, :]).abs() > 0.05
        kenar[:, 1:] |= gx
        kenar[:, :-1] |= gx
        kenar[1:, :] |= gy
        kenar[:-1, :] |= gy
        if ok.any():
            ok &= d < torch.quantile(d[ok], 0.98)
        ok &= ~kenar
        idx = torch.nonzero(ok.flatten()).flatten().cpu()
        if len(idx) == 0:
            continue
        sec = idx[torch.randperm(len(idx), generator=g)[:n_kare]]
        Hh, Ww = d.shape
        vv, uu = (sec // Ww).numpy(), (sec % Ww).numpy()
        xyz.append(P.reshape(-1, 3)[sec.to(P.device)].cpu().numpy())
        im = seq.images[i].float().cpu()
        if im.shape[0] != 3:
            im = im.permute(2, 0, 1)
        if im.shape[1:] != d.shape:
            im = torch.nn.functional.interpolate(im[None], size=tuple(d.shape), mode="area")[0]
        rgb.append((im[:, torch.from_numpy(vv), torch.from_numpy(uu)].T.numpy() * 255).clip(0, 255).astype(np.uint8))
        view.append(np.full(len(sec), i, np.int32))
        Si = np.linalg.inv(s2i(seq.transforms[i]))
        src = Si @ np.stack([uu, vv, np.ones_like(uu)]).astype(np.float64)
        uv.append((src[:2].T + 0.5).astype(np.float32))
    np.savez_compressed(O / "points.npz", xyz=np.concatenate(xyz).astype(np.float32), rgb=np.concatenate(rgb),
                        view=np.concatenate(view), uv=np.concatenate(uv))
    meta["nokta"] = int(sum(len(x) for x in xyz))
    (O / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    print("LOOPMAP TAMAM " + json.dumps({k: meta.get(k) for k in ("kare", "durma_adimi", "dongu_sn", "tepe_gpu_gib", "nokta")}), flush=True)


if __name__ == "__main__":
    main()
