"""Ham COLMAP çerçevesindeki 3DGS .ply'yi zemine oturtur: zemin yatay (Y yukarı), duvarlar X/Z eksenlerine paralel.

COLMAP yerçekimini bilmez; eksenleri kameralara göre kurar, bu yüzden sinif_A/B/b3 ve koridor gibi ham
modeller görüntüleyicide eğik durur. Bu betik yönü Gaussian'ların kendisinden bulur:
  * yassı Gaussian'ların yüzey normalleri toplanır,
  * yukarı yön: başlangıçtaki -Y'ye (COLMAP'te kamera aşağısı +Y) en yakın baskın normal kümesi,
  * yatay yön: duvar normallerinin 90 derecelik baskın açısı,
  * zemin: yatay yüzeylerin yükseklik dağılımındaki en alttaki belirgin katman -> y = 0 (masa üstleri daha yoğun olabilir),
  * orijin: modelin yatay ortancası.
Yalnız dönme ve öteleme uygulanır (ölçek ve aynalama yok). Konum, Gaussian yönelimi ve küresel harmonikler
birlikte döndürülür; görüntü aynı kalır, yalnız duruşu düzelir. Çıktı SuperSplat'te Rotation 0, 0, 0 ile düz durur.

Gereken: Python 3 ve numpy.
Kullanım:
  python3 zemine_oturt.py sinif_A.ply sinif_B.ply sinif_b3.ply koridor.ply
                                                      # her dosya kendi yönünü bulur
  python3 zemine_oturt.py --ortak sinif_b3.ply sinif_B.ply
                                                      # ilk dosyanın dönüşümü hepsine uygulanır; yalnız aynı SfM'den
                                                      # gelen modeller için (sinif_B ile sinif_b3). koridor ve sinif_A
                                                      # ayrı SfM'lerde olduğundan --ortak ile birlikte verilmemeli.
Çıktı: aynı klasörde <ad>_duz.ply. Var olan dosyanın üzerine yazmaz.
"""
import sys
from pathlib import Path

import numpy as np

TIP = {'char': 'i1', 'int8': 'i1', 'uchar': 'u1', 'uint8': 'u1', 'short': 'i2', 'int16': 'i2',
       'ushort': 'u2', 'uint16': 'u2', 'int': 'i4', 'int32': 'i4', 'uint': 'u4', 'uint32': 'u4',
       'float': 'f4', 'float32': 'f4', 'double': 'f8', 'float64': 'f8'}
PARCA = 400_000


def oku(yol):
    with open(yol, 'rb') as f:
        if f.readline().strip() != b'ply':
            raise ValueError('PLY dosyası değil')
        satirlar, eleman, sayi, alanlar, fmt = [b'ply\n'], None, 0, [], None
        while True:
            s = f.readline()
            if not s:
                raise ValueError('end_header bulunamadı')
            satirlar.append(s); p = s.split()
            if p[:1] == [b'format']:
                fmt = p[1]
            elif p[:1] == [b'element']:
                if eleman == b'vertex':
                    raise ValueError('vertex dışında eleman var, desteklenmiyor')
                eleman, sayi = p[1], int(p[2])
            elif p[:1] == [b'property'] and eleman == b'vertex':
                if p[1] == b'list':
                    raise ValueError('liste özellik desteklenmiyor')
                alanlar.append((p[2].decode(), '<' + TIP[p[1].decode()]))
            elif p[:1] == [b'end_header']:
                break
        if fmt != b'binary_little_endian':
            raise ValueError(f'yalnız binary_little_endian destekleniyor (dosya: {fmt})')
        veri = np.fromfile(f, dtype=np.dtype(alanlar), count=sayi)
    return b''.join(satirlar), veri


def kuat_matris(q):
    """(w, x, y, z) birim kuaterniyon -> N x 3 x 3 dönme matrisi."""
    w, x, y, z = q.T
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y),
                     2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x),
                     2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], 1).reshape(-1, 3, 3)


def matris_kuat(R):
    """Tek 3 x 3 dönme matrisi -> (w, x, y, z)."""
    t = np.trace(R)
    if t > 0:
        s = np.sqrt(t + 1) * 2; q = [s / 4, (R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s]
    else:
        i = int(np.argmax(np.diag(R))); j, k = (i + 1) % 3, (i + 2) % 3
        s = np.sqrt(1 + R[i, i] - R[j, j] - R[k, k]) * 2
        q = [0.0] * 4; q[0] = (R[k, j] - R[j, k]) / s; q[1 + i] = s / 4
        q[1 + j] = (R[j, i] + R[i, j]) / s; q[1 + k] = (R[k, i] + R[i, k]) / s
    q = np.array(q); return q / np.linalg.norm(q)


def sh_taban(d):
    """3DGS'in eval_sh tabanı, 1.-3. bant (N x 15)."""
    x, y, z = d.T
    xx, yy, zz = x * x, y * y, z * z
    C1 = 0.4886025119029199
    C2 = [1.0925484305920792, -1.0925484305920792, 0.31539156525252005, -1.0925484305920792, 0.5462742152960396]
    C3 = [-0.5900435899266435, 2.890611442640554, -0.4570457994644658, 0.3731763325901154,
          -0.4570457994644658, 1.445305721320277, -0.5900435899266435]
    return np.stack([-C1 * y, C1 * z, -C1 * x,
                     C2[0] * x * y, C2[1] * y * z, C2[2] * (2 * zz - xx - yy), C2[3] * x * z, C2[4] * (xx - yy),
                     C3[0] * y * (3 * xx - yy), C3[1] * x * y * z, C3[2] * y * (4 * zz - xx - yy),
                     C3[3] * z * (2 * zz - 3 * xx - 3 * yy), C3[4] * x * (4 * zz - xx - yy),
                     C3[5] * z * (xx - yy), C3[6] * x * (xx - 3 * yy)], 1)


def sh_matrisi(Q):
    """Renk fonksiyonu c(d) -> c(Q^T d) için bant bazında 15 x 15 katsayı matrisi."""
    d = np.random.default_rng(0).normal(size=(4000, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
    Y, Yq = sh_taban(d), sh_taban(d @ Q)
    M = np.zeros((15, 15))
    for a, b in ((0, 3), (3, 8), (8, 15)):
        M[a:b, a:b] = np.linalg.lstsq(Y[:, a:b], Yq[:, a:b], rcond=None)[0]
    return M


def yon_bul(t):
    """Dönme R (satırları yeni x, y, z) ve orijin o: p_yeni = R (p - o)."""
    rng = np.random.default_rng(0)
    op = 1 / (1 + np.exp(-t['opacity'].astype(np.float64)))
    S = np.exp(np.c_[t['scale_0'], t['scale_1'], t['scale_2']].astype(np.float64))
    Ss = np.sort(S, 1)
    aday = np.flatnonzero((op > 0.5) & (Ss[:, 0] < 0.2 * Ss[:, 1]))
    if len(aday) < 2000:
        raise SystemExit('HATA yeterli yassı Gaussian yok, yön bulunamadı')
    aday = rng.choice(aday, min(400_000, len(aday)), replace=False)
    q = np.c_[t['rot_0'], t['rot_1'], t['rot_2'], t['rot_3']][aday].astype(np.float64)
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    n = kuat_matris(q)[np.arange(len(aday)), :, np.argmin(S[aday], 1)]   # en ince eksen = yüzey normali
    X = np.c_[t['x'], t['y'], t['z']][aday].astype(np.float64)

    # yukarı: -Y'nin 45 derece çevresindeki en yoğun normal kümesi (küre üzerinde tarama), sonra incelt
    u0 = np.array([0.0, -1.0, 0.0])
    k = np.arange(4000) + 0.5; fi = np.arccos(1 - k / 4000); te = np.pi * (1 + 5 ** 0.5) * k
    C = np.c_[np.sin(fi) * np.cos(te), -np.cos(fi), np.sin(fi) * np.sin(te)]       # -Y yarıküresi
    C = C[C @ u0 > np.cos(np.radians(45))]
    alt = n[rng.choice(len(n), min(60_000, len(n)), replace=False)]
    puan = (np.abs(alt @ C.T) > np.cos(np.radians(4))).sum(0)
    u = C[np.argmax(puan)]
    for esik in (10, 8, 6):
        sec = n[np.abs(n @ u) > np.cos(np.radians(esik))]
        w, v = np.linalg.eigh(sec.T @ sec); u = v[:, -1]; u *= np.sign(u @ u0)
    sapma = np.degrees(np.arccos(np.clip(u @ u0, -1, 1)))

    # yatay: duvar normallerinin 90 derecelik baskın açısı (4 theta ortalaması)
    e1 = np.cross(u, [0.0, 0.0, 1.0]); e1 /= np.linalg.norm(e1); e2 = np.cross(u, e1)
    yat = n[np.abs(n @ u) < np.sin(np.radians(12))]
    th = np.arctan2(yat @ e2, yat @ e1)
    th0 = np.angle(np.exp(4j * th).sum()) / 4
    for _ in range(3):                       # baskın tepe çevresinde incelt
        dd = np.angle(np.exp(4j * (th - th0))) / 4; th0 += dd[np.abs(dd) < np.radians(5)].mean()
    adaylar = [np.cos(th0 + k * np.pi / 2) * e1 + np.sin(th0 + k * np.pi / 2) * e2 for k in range(4)]
    xh = max(adaylar, key=lambda a: a @ np.array([-1.0, 0.0, 0.0]))   # SuperSplat'in varsayılan görünüşüne en yakın
    z = np.cross(xh, u)
    R = np.stack([xh, u, z])

    # zemin: yatay yüzeylerin en alttaki belirgin katmanı
    h = X @ u; hz = h[np.abs(n @ u) > np.cos(np.radians(10))]
    lo, hi = np.percentile(hz, [0.5, 99.5]); bin_ = (hi - lo) / 300
    hh, kk = np.histogram(hz, bins=np.arange(lo, hi + bin_, bin_)); hh = np.convolve(hh, np.ones(5) / 5, 'same')
    tepe = [i for i in range(1, len(hh) - 1) if hh[i] >= hh[i - 1] and hh[i] >= hh[i + 1] and hh[i] >= 0.08 * hh.max()]
    zemin = kk[min(tepe)] + bin_ / 2
    P = np.c_[t['x'], t['y'], t['z']][rng.choice(len(t), min(500_000, len(t)), replace=False)].astype(np.float64)
    P = P @ R.T
    o_yeni = np.array([np.median(P[:, 0]), zemin, np.median(P[:, 2])])
    o = R.T @ o_yeni
    yat_say = len(yat); duv = np.abs(np.angle(np.exp(4j * (th - th0))) / 4) < np.radians(5)
    print(f'  yukarı yön -Y\'den {sapma:.1f}° sapıyor; duvar normallerinin %{100 * duv.mean():.0f}\'i eksenlerle ±5° içinde '
          f'({yat_say:,} yatay normal)')
    return R, o


def uygula(t, R, o):
    X = np.c_[t['x'], t['y'], t['z']].astype(np.float64)
    X = (X - o) @ R.T
    t['x'], t['y'], t['z'] = X.T.astype(np.float32)
    if all(a in t.dtype.names for a in ('nx', 'ny', 'nz')):
        N = np.c_[t['nx'], t['ny'], t['nz']].astype(np.float64) @ R.T
        t['nx'], t['ny'], t['nz'] = N.T.astype(np.float32)
    w, x, y, z = matris_kuat(R)
    q = np.c_[t['rot_0'], t['rot_1'], t['rot_2'], t['rot_3']].astype(np.float64)
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    a, b, c, d = q.T                         # qR (x) q, Hamilton çarpımı
    t['rot_0'] = (w * a - x * b - y * c - z * d).astype(np.float32)
    t['rot_1'] = (w * b + x * a + y * d - z * c).astype(np.float32)
    t['rot_2'] = (w * c - x * d + y * a + z * b).astype(np.float32)
    t['rot_3'] = (w * d + x * c - y * b + z * a).astype(np.float32)
    fr = sorted([a for a in t.dtype.names if a.startswith('f_rest_')], key=lambda a: int(a[7:]))
    if fr:
        n = len(fr) // 3
        if n not in (3, 8, 15):
            raise SystemExit(f'HATA beklenmeyen SH sayısı {len(fr)}')
        M = sh_matrisi(R)[:n, :n].T
        for s in range(0, len(t), PARCA):     # bellek için parça parça
            sl = slice(s, s + PARCA)
            Sh = np.stack([t[a][sl] for a in fr], 1).astype(np.float64).reshape(-1, 3, n) @ M
            Sh = Sh.reshape(-1, 3 * n).astype(np.float32)
            for j, a in enumerate(fr):
                t[a][sl] = Sh[:, j]
    return t


def main():
    arg = sys.argv[1:]
    ortak = '--ortak' in arg; dosyalar = [Path(a) for a in arg if a != '--ortak']
    if not dosyalar:
        sys.exit(__doc__)
    Ro = None
    for g in dosyalar:
        c = g.with_name(g.stem + '_duz' + g.suffix)
        if c.exists() and c.stat().st_size == g.stat().st_size:
            print(f'ATLANDI (zaten var): {c}'); continue
        if c.exists():
            print(f'  {c.name} yarım kalmış ({c.stat().st_size:,} bayt), yeniden yazılacak')
        print(f'{g.name}: okunuyor', flush=True)
        bas, t = oku(g)
        if len(bas) + t.nbytes != g.stat().st_size:
            raise SystemExit(f'HATA {g.name} eksik ya da bozuk görünüyor (beklenen {len(bas) + t.nbytes:,} bayt)')
        if Ro is None or not ortak:
            R, o = yon_bul(t); Ro = (R, o)
        else:
            R, o = Ro; print('  ilk dosyanın dönüşümü uygulanıyor (--ortak)')
        print('  döndürülüyor ve yazılıyor...', flush=True)
        t = uygula(t, R, o)
        gecici = c.with_name(c.name + '.yaziliyor')
        with open(gecici, 'wb') as f:          # önce geçici dosyaya; tamamlanınca adı değişir, yarım dosya kalmaz
            f.write(bas); f.write(memoryview(t).cast('B'))
        if gecici.stat().st_size != len(bas) + t.nbytes:
            raise SystemExit(f'HATA {gecici.name} eksik yazıldı (disk dolu olabilir)')
        gecici.replace(c)
        print(f'  -> {c.name}: {len(t):,} Gaussian, {c.stat().st_size / 1e6:.1f} MB', flush=True)


if __name__ == '__main__':
    main()
