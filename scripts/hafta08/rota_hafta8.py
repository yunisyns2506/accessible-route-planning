"""Hafta 8 çekimi: Derslik 4 için (A) 0,5× video rotası ve (B) 1× fotoğraf istasyonları, iki ayrı kroki.

Taban ve sabitler hafta 6 krokisinden (scripts/hafta06/rota_derslik4.py; hafta 5 dense bulutu, metre).
Kullanım: python rota_hafta8.py <kroki_taban.npz> <cikti_klasoru>
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, Rectangle  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hafta06"))
from rota_derslik4 import ARA_Y, KAPILAR, ON, SIRA_X, goris, taban, yol  # noqa: E402

KURSU = (8.6, -2.3)      # kürsü (hafta 6 krokisindeki tahmini yer)
MASA = (8.9, -0.4)       # öğretmen masası
RENK = {"1": "#c0392b", "2": "#8e44ad", "3": "#2471a3", "4": "#d35400", "5": "#117a65", "6": "#7f8c8d"}


def ok(ax, p, yon, renk="#1f618d", L=0.9):
    a = np.radians(yon); q = np.array(p) + L * np.array([np.cos(a), np.sin(a)])
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=14, color=renk, lw=1.6, zorder=9))
    ax.plot(*p, "o", ms=6, c=renk, mec="k", mew=0.6, zorder=10)


def istasyon(ax, merkez, r, n, yay=(0, 360), renk="#1f618d"):
    """Nesne çevresinde n fotoğraf noktası, hepsi merkeze bakar."""
    for t in np.linspace(*yay, n, endpoint=(yay[1] - yay[0]) < 360):
        a = np.radians(t); p = np.array(merkez) + r * np.array([np.cos(a), np.sin(a)])
        ok(ax, p, t + 180, renk)


def video(z, out):
    fig, ax = plt.subplots(figsize=(17, 12.5))
    S, (xi, xa, yi, ya) = taban(ax, z, "A · 0,5× video (SfM omurgası), tek kayıt ~22 dk",
                                "1 Dalga duvar turu (1,2 ↔ 1,8 m, 45° sola, ~3 dk)   2 Alçak tur ters yön (0,9–1,0 m, 45° sağa, ~3 dk)\n"
                                "3 Sıra araları: her aradan arkaya git, aynı aradan dön (1,2 m, 15° aşağı, 45° sağa, ~9 dk)\n"
                                "4 Kürsü ve masa: 1,5 m'den 2 tur, 1,3 m ve 0,9 m, telefon nesneye (~2 dk)   5 Kapılar K1–K4: kapı açık, önünden 2 m'den 0,7 m'ye düz yaklaş, geri çekil (~2 dk)\n"
                                "6 Zemin (35° aşağı) ve tavan (35° yukarı) kısa şeritler, ★'a dön (~3 dk)")
    d = 1.0
    yol(ax, [S, [xa - d, yi + d], [xa - d, ya - d], [xi + d, ya - d], [xi + d, yi + d], S], renk=RENK["1"], lw=2.6)
    d2 = 1.8
    yol(ax, [S, [xi + d2, yi + d2], [xi + d2, ya - d2], [xa - d2, ya - d2], [xa - d2, yi + d2]], renk=RENK["2"], lw=2.2, ls="--")
    xs, xe = SIRA_X[0] - 0.1, SIRA_X[1] + 0.45
    g = []
    for y in ARA_Y:
        g += [[xe, y + 0.2], [xs, y + 0.2], [xs, y - 0.2], [xe, y - 0.2]]
    yol(ax, g, lw=1.5, renk=RENK["3"], ok_ara=6)
    for r, rk in ((1.5, RENK["4"]), (1.9, RENK["4"])):
        ax.add_patch(Circle(KURSU, r, fill=False, ec=rk, lw=2.2, ls="-" if r < 1.7 else "--", zorder=6))
    ax.add_patch(Rectangle((KURSU[0] - 0.35, KURSU[1] - 0.35), 0.7, 0.7, fc="#6e4b2a", zorder=7))
    ax.add_patch(Rectangle((MASA[0] - 0.4, MASA[1] - 0.8), 0.8, 1.6, fc="#a0785a", zorder=7))
    ax.text(KURSU[0] - 2.3, KURSU[1] - 1.9, "kürsü + masa", fontsize=11, color=RENK["4"], weight="bold")
    for k, (duv, a, b) in KAPILAR.items():
        if duv == "alt":
            m = (a + b) / 2; yol(ax, [[m, yi + 1.9], [m, yi + 0.6]], renk=RENK["5"], lw=3, ok_ara=0.5)
        else:
            m = (a + b) / 2; yol(ax, [[xi + 1.9, m], [xi + 0.6, m]], renk=RENK["5"], lw=3, ok_ara=0.5)
    goris(ax, (xa - d, 1.5), 135, r=1.6); goris(ax, (-3.0, ARA_Y[2] + 0.2), 135, r=1.3)
    for i, (k, rk) in enumerate(RENK.items()):
        ax.text(xi + 0.2 + i * 3.4, ya + 0.75, f"{k} ━", color=rk, fontsize=13, weight="bold")
    fig.savefig(out / "rota_hafta8_video.png", dpi=80, bbox_inches="tight"); plt.close(fig)


def foto(z, out):
    fig, ax = plt.subplots(figsize=(17, 12.5))
    S, (xi, xa, yi, ya) = taban(ax, z, "B · 1× fotoğraf istasyonları (~170 fotoğraf, ~35 dk)",
                                "Her nokta bir fotoğraf, ok baktığı yön. Her istasyon iki yükseklikte: göz (1,6 m) ve tekerlekli sandalye (1,2 m)\n"
                                "Kürsü: 1,5 m'den 12 nokta (30° arayla) · Masa: 6 nokta · Tahta duvarı: ~4,5 m geriden duvara paralel, 0,8 m adım\n"
                                "Kapılar: içeriden 2 m'de 5'li yay (−45°, −20°, 0°, +20°, +45°), kapı tam açık · Köşeler: 3 fotoğraf\n"
                                "Kural: her fotoğraf arası 1 adım YER DEĞİŞTİR (olduğun yerde dönme), komşu fotoğraflar %60–70 örtüşsün")
    istasyon(ax, KURSU, 1.5, 12)
    istasyon(ax, MASA, 1.6, 6, yay=(100, 260))
    ax.add_patch(Rectangle((KURSU[0] - 0.35, KURSU[1] - 0.35), 0.7, 0.7, fc="#6e4b2a", zorder=7))
    ax.add_patch(Rectangle((MASA[0] - 0.4, MASA[1] - 0.8), 0.8, 1.6, fc="#a0785a", zorder=7))
    for y in np.arange(yi + 1.5, ya - 1.0, 0.8):                    # tahta / kürsü duvarı
        ok(ax, (6.0, y), 0, "#117a65", L=0.7)  # sıraların ucu ile kürsü arasında, duvardan ~4,5 m
    ax.text(5.7, ya - 0.6, "tahta duvarı şeridi", fontsize=11, color="#117a65", ha="right", weight="bold")
    for k, (duv, a, b) in KAPILAR.items():
        m = (a + b) / 2
        if duv == "alt":
            for t in (-45, -20, 0, 20, 45):
                aa = np.radians(90 + t); p = np.array([m, yi]) + 2.0 * np.array([np.cos(aa), np.sin(aa)]); ok(ax, p, 270 + t, "#d35400", L=0.7)
        else:
            for t in (-45, -20, 0, 20, 45):
                aa = np.radians(t); p = np.array([xi, m]) + 2.0 * np.array([np.cos(aa), np.sin(aa)]); ok(ax, p, 180 + t, "#d35400", L=0.7)
    for (cx, cy), yon in [((xi + 1.2, yi + 1.2), 225), ((xi + 1.2, ya - 1.2), 135), ((xa - 1.2, ya - 1.2), 45), ((xa - 1.2, yi + 1.2), 315)]:
        for dt in (-25, 0, 25):
            aa = np.radians(yon + 180 + dt); ok(ax, (cx + 1.6 * np.cos(aa), cy + 1.6 * np.sin(aa)), yon + dt, "#7d3c98", L=0.7)
    ax.text(xi + 0.3, ya + 0.75, "● kürsü/masa   ● tahta duvarı   ● kapılar   ● köşeler", fontsize=12)
    fig.savefig(out / "rota_hafta8_foto.png", dpi=80, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    z = np.load(sys.argv[1]); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    video(z, out); foto(z, out); print("yazıldı:", out)
