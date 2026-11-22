"""E1: kapsam tabanlı kare seçimi (Derslik 4, 06.11 sınıf videosu). Eğitim bütçesi E0 ile aynı.

E0'da video 1500 eşit zaman penceresine bölünüp her pencereden hareketi eşiğin altındaki en keskin kare
alınmıştı (kare_secimi.py). Burada aynı ölçütlerle (video_olcutleri.npz) aday havuzu kurulur ve kareler
sahnenin kapsamına göre seçilir:

1. Test: E0'ın 150 test karesi aynen alınır (karşılaştırma aynı karelerde yapılır). Test karesine
   0,4 sn'den yakın adaylar eğitime alınmaz.
2. Aday havuzu: video 0,4 sn'lik pencerelere bölünür, her pencereden E0 kuralıyla bir kare
   (hareket < eşik olanların en keskini). E0 eğitim kareleri de havuzdadır.
3. Omurga (örtüşme kuralı): SfM'in sıralı eşleştirmesi kopmasın diye, kamera hareketi (optik akış
   birikimi) bir eşiğe ulaştığında ya da 3 sn geçtiğinde bir kare zorunlu alınır; aday, o aralığın en
   keskini olur. Eşik, omurga bütçenin %55'i olacak şekilde aranır (ilk denemede sabit çeyrek kare
   eşiği 1498 kare seçip bütçeyi tek başına doldurdu).
4. Kapsam (açgözlü): E0 seyrek noktaları 0,1 birimlik (~21 cm) hücrelere toplanır. Adayın gördüğü
   noktalar, zamanca en yakın iki E0 karesinin izlerinden alınır (örtme bilgisi böylece korunur),
   adayın pozu bu iki karenin pozundan ara değerle bulunur. Bir adayın kazancı, gördüğü her hücre için
   - hücre 3'ten az karede görülüyorsa 1,
   - hücreye mevcut bakışlardan en az 15° farklı bir yönden bakıyorsa 0,5,
   - hücreyi mevcut en iyi kareden 1,25 kat daha yakından/ayrıntılı görüyorsa 0,3
   toplamının keskinlik ağırlığıyla çarpımıdır. Bütçe dolana kadar en yüksek kazançlı aday alınır.

Çıktı: <cikti>/e1_secim.json (eğitim ve test kareleri: video kare numarası ve dosya adı) ve özet.
Dosya adı: 6 haneli video kare numarası + test için 0, eğitim için 1 (sıralama zamana göre kalır,
colab_gs.make_data'nın "adı 10'a bölünen test" kuralı korunur).

Kullanım: python e1_secim.py <cekim2_klasoru> <cikti_klasoru> [--butce 1350]
"""
import argparse
import csv
import heapq
import json
from pathlib import Path

import numpy as np
import pycolmap

PEN = 0.4        # sn, aday penceresi
TEST_YAKIN = 0.4  # sn
OMURGA_PAY = 0.3   # omurganın bütçedeki payı; akış eşiği buna göre aranır
OMURGA_SN = 3.0    # sn, iki omurga tetiği arasındaki en uzun süre
BOSLUK_SN = 2.0    # sn, son seçimde iki kare arasındaki en uzun süre
BOSLUK_PAYI = 60   # boşluk doldurmaya ayrılan kare
HUCRE = 0.1      # birim
ACI = np.deg2rad(15)
MAX_YON = 6


def slerp_poz(Pa, Pb, t):
    from scipy.spatial.transform import Rotation, Slerp
    R = Rotation.from_matrix(np.stack([Pa[:3, :3], Pb[:3, :3]]))
    r = Slerp([0, 1], R)(t).as_matrix()
    Ca, Cb = -Pa[:3, :3].T @ Pa[:3, 3], -Pb[:3, :3].T @ Pb[:3, 3]
    C = (1 - t) * Ca + t * Cb
    return np.c_[r, -r @ C]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cekim2', type=Path)
    ap.add_argument('cikti', type=Path)
    ap.add_argument('--butce', type=int, default=1350)
    ap.add_argument('--pay', type=float, default=OMURGA_PAY)
    a = ap.parse_args()
    D, O = a.cekim2, a.cikti
    O.mkdir(parents=True, exist_ok=True)
    ayar = json.loads((D / 'logs/kare_ayari.json').read_text())
    fps, esik = ayar['video']['fps'], ayar['esik_px_kare']
    z = np.load(D / 'logs/video_analiz/video_olcutleri.npz')
    sharp, motion = z['sharp'], z['motion']
    nF = len(sharp)
    e0 = list(csv.DictReader(open(D / 'logs/video_analiz/secilen_kareler_1500.csv')))
    ad2v = {f'{int(r["sira"]) + 1:04d}.jpg': int(r['frame']) for r in e0}
    test_v = sorted(int(r['frame']) for r in e0 if int(r['test']))
    e0_v = sorted(ad2v.values())

    # yerel keskinlik oranı (±5 sn medyanına göre) ve hareket cezası
    w = int(5 * fps)
    cs = np.r_[0, np.cumsum(sharp)]
    yerel = np.array([np.median(sharp[max(0, i - w):i + w:15]) for i in range(nF)])
    q = np.clip(sharp / np.maximum(yerel, 1e-6), 0.3, 1.5) * np.where(motion < esik, 1.0, 0.4)

    def en_iyi(i0, i1):
        ok = np.where(motion[i0:i1] < esik)[0]
        return i0 + (ok[np.argmax(sharp[i0:i1][ok])] if len(ok) else np.argmin(motion[i0:i1]))

    pen = int(round(PEN * fps))
    aday = sorted(set(en_iyi(i, min(nF, i + pen)) for i in range(0, nF, pen)) | set(e0_v))
    yasak = np.zeros(nF, bool)
    for t in test_v:
        yasak[max(0, t - int(TEST_YAKIN * fps)):t + int(TEST_YAKIN * fps) + 1] = True
    aday = [v for v in aday if not yasak[v]]
    print(f'aday {len(aday)} (E0 eğitim {len(e0_v) - len(test_v)}), test {len(test_v)}', flush=True)

    # E0 modeli: pozlar ve izler
    mp = json.loads((D / 'sfm/loma/sequential_loop/incremental/map.json').read_text())
    rec = pycolmap.Reconstruction(str(D / 'sfm/loma/sequential_loop/incremental/sparse' / mp['models'][0]['model']))
    cam = next(iter(rec.cameras.values()))
    f1, f2, cx, cy = cam.params[:4]
    W_, H_ = cam.width, cam.height
    poz, gor = {}, {}
    for im in rec.images.values():
        if not im.has_pose or im.name not in ad2v:
            continue
        v = ad2v[im.name]
        poz[v] = im.cam_from_world().matrix()
        gor[v] = np.array([p.point3D_id for p in im.points2D if p.has_point3D()], np.int64)
    kv = np.array(sorted(poz))
    pid = np.array(list(rec.points3D.keys()), np.int64)
    X = np.array([rec.points3D[i].xyz for i in pid])
    hc = np.floor(X / HUCRE).astype(np.int64)
    _, hucre = np.unique(hc, axis=0, return_inverse=True)
    hucre = hucre.ravel()
    nH = hucre.max() + 1
    id2i = {int(p): i for i, p in enumerate(pid)}
    print(f'E0 poz {len(kv)}, nokta {len(pid)}, hücre {nH}', flush=True)

    def gorus(v):
        """Adayın gördüğü hücreler, bakış yönleri (birim) ve ayrıntı (px/birim)."""
        j = np.searchsorted(kv, v)
        a_, b_ = kv[max(0, j - 1)], kv[min(len(kv) - 1, j)]
        P = poz[v] if v in poz else slerp_poz(poz[a_], poz[b_], 0 if b_ == a_ else (v - a_) / (b_ - a_))
        ids = np.unique(np.r_[gor[a_], gor[b_]])
        ii = np.array([id2i[int(i)] for i in ids if int(i) in id2i], np.int64)
        if not len(ii):
            return None
        Xc = X[ii] @ P[:3, :3].T + P[:3, 3]
        zc = Xc[:, 2]
        u, w_ = f1 * Xc[:, 0] / np.maximum(zc, 1e-6) + cx, f2 * Xc[:, 1] / np.maximum(zc, 1e-6) + cy
        m = (zc > 0.1) & (u >= 0) & (u < W_) & (w_ >= 0) & (w_ < H_)
        ii, zc = ii[m], zc[m]
        if not len(ii):
            return None
        C = -P[:3, :3].T @ P[:3, 3]
        h = hucre[ii]
        hu, ilk = np.unique(h, return_index=True)
        yon = X[ii[ilk]] - C
        yon /= np.linalg.norm(yon, axis=1, keepdims=True)
        return hu, yon, f1 / zc[ilk], C

    G = {}
    for v in aday + test_v:
        r = gorus(v)
        if r is not None:
            G[v] = r
    print(f'görüş hesaplandı: {len(G)}', flush=True)

    # hücre durumu
    say = np.zeros(nH, np.int32)
    yonler = np.zeros((nH, MAX_YON, 3), np.float32)
    ny = np.zeros(nH, np.int8)
    enres = np.zeros(nH, np.float32)

    def ekle(v):
        hu, yon, res, _ = G[v]
        say[hu] += 1
        enres[hu] = np.maximum(enres[hu], res)
        if len(hu):
            d = np.einsum('nkd,nd->nk', yonler[hu], yon)
            yeni = (ny[hu] == 0) | (np.where(np.arange(MAX_YON)[None] < ny[hu][:, None], d, -1).max(1) < np.cos(ACI))
            k = hu[yeni & (ny[hu] < MAX_YON)]
            yonler[k, ny[k]] = yon[yeni & (ny[hu] < MAX_YON)]
            ny[k] += 1

    SAYI_AGIRLIK = np.array([3.0, 2.0, 1.5, 0.5], np.float32)   # hücre 0/1/2/3 karede görülüyorsa; 4+ → 0

    def kazanc(v):
        hu, yon, res, _ = G[v]
        az = np.where(say[hu] < 4, SAYI_AGIRLIK[np.minimum(say[hu], 3)], 0)
        d = np.einsum('nkd,nd->nk', yonler[hu], yon)
        enyakin = np.where(np.arange(MAX_YON)[None] < ny[hu][:, None], d, -1).max(1)
        aci = ((ny[hu] == 0) | ((enyakin < np.cos(ACI)) & (ny[hu] < 4))).astype(np.float32) * 0.4
        det = (res > 1.25 * enres[hu]).astype(np.float32) * 0.2
        return float((az + aci + det).sum() * q[v])

    def durum_ozet(kareler):
        s_, y_, r_ = np.zeros(nH, np.int32), np.zeros((nH, MAX_YON, 3), np.float32), np.zeros(nH, np.float32)
        n_ = np.zeros(nH, np.int8)
        for v in kareler:
            hu, yon, res, _ = G[v]
            s_[hu] += 1; r_[hu] = np.maximum(r_[hu], res)
            d = np.einsum('nkd,nd->nk', y_[hu], yon)
            yeni = (n_[hu] == 0) | (np.where(np.arange(MAX_YON)[None] < n_[hu][:, None], d, -1).max(1) < np.cos(ACI))
            m_ = yeni & (n_[hu] < MAX_YON); k = hu[m_]; y_[k, n_[k]] = yon[m_]; n_[k] += 1
        gor_ = s_ > 0
        return {'3ten_az_karede_hucre_yuzde': round(100 * float((s_ < 3).mean()), 1),
                'hucre_basina_kare_medyan': float(np.median(s_)),
                '3ten_az_yonden_hucre_yuzde': round(100 * float((n_ < 3).mean()), 1),
                'ayrinti_medyan_px_birim': round(float(np.median(r_[gor_])), 0)}

    # omurga: örtüşme kuralı (birikmiş akış) + en uzun aralık. Akış eşiği, omurga bütçenin pay'ı
    # kadar kare seçecek şekilde ikili aramayla bulunur (sahnenin hareket hızına göre kendini ayarlar).
    adset = np.array(aday)

    def omurga_sec(esik_px):
        sec_, son, son_t, bir = [], 0, 0, 0.0
        for i in range(1, nF):
            bir += motion[i]
            if bir >= esik_px or (i - son_t) >= OMURGA_SN * fps:
                son_t = i
                pen_ = adset[(adset > son) & (adset <= i)]
                if len(pen_):
                    v = int(pen_[np.argmax(sharp[pen_])])
                    sec_.append(v); son, bir = v, float(motion[v + 1:i + 1].sum())
                else:
                    son, bir = i, 0.0
        return [v for v in dict.fromkeys(sec_) if v in G]

    hedef = int(a.pay * a.butce); lo, hi = 200.0, 50000.0
    for _ in range(18):
        mid = (lo * hi) ** 0.5
        if len(omurga_sec(mid)) > hedef: lo = mid
        else: hi = mid
    secilen = omurga_sec(hi)
    print(f'omurga akış eşiği {hi:.0f} px (4K), en uzun aralık {OMURGA_SN} sn', flush=True)
    for v in secilen:
        ekle(v)
    omurga = len(secilen)
    print(f'omurga {omurga} kare', flush=True)
    if omurga > a.butce:
        raise SystemExit('omurga bütçeyi aşıyor')

    # açgözlü kapsam (tembel değerlendirme); sona boşluk doldurma payı bırakılır
    kalan = [v for v in G if v not in set(secilen) and v not in set(test_v)]
    yig = [(-kazanc(v), v) for v in kalan]
    heapq.heapify(yig)

    def acgozlu(sinir):
        while len(secilen) < sinir and yig:
            g, v = heapq.heappop(yig)
            if v in secset: continue
            g2 = kazanc(v)
            if yig and g2 < -yig[0][0] - 1e-9:
                heapq.heappush(yig, (-g2, v)); continue
            secilen.append(v); secset.add(v); ekle(v)

    secset = set(secilen)
    acgozlu(a.butce - BOSLUK_PAYI)
    # boşluk doldurma: ardışık iki kare (test dahil) arası BOSLUK_SN'yi aşmasın (sıralı eşleştirme kopmasın)
    for _ in range(5):
        t = np.array(sorted(secilen + test_v)); bos = np.where(np.diff(t) > BOSLUK_SN * fps)[0]
        if not len(bos) or len(secilen) >= a.butce: break
        for b in bos:
            if len(secilen) >= a.butce: break
            ara = adset[(adset > t[b]) & (adset < t[b + 1])]
            ara = ara[[v not in secset and v in G for v in ara]] if len(ara) else ara
            if len(ara):
                orta = (t[b] + t[b + 1]) / 2
                v = int(ara[np.argmin(np.abs(ara - orta) / fps - 0.2 * q[ara])])
                secilen.append(v); secset.add(v); ekle(v)
    acgozlu(a.butce)
    secilen.sort()

    # özet: aynı ölçütler E0 ve E1 için
    e0_egitim = [v for v in e0_v if v in G and v not in set(test_v)]
    ozet = {'aday': len(aday), 'omurga': omurga, 'kapsam': len(secilen) - omurga, 'egitim': len(secilen), 'test': len(test_v),
            'e0_ile_ortak': len(set(secilen) & set(e0_v)),
            'E0': durum_ozet(e0_egitim), 'E1': durum_ozet(secilen),
            'en_uzun_aralik_sn': {'E0': round(float(np.diff(sorted(e0_v)).max() / fps), 2), 'E1': round(float(np.diff(sorted(secilen + test_v)).max() / fps), 2)}}
    print(json.dumps(ozet, ensure_ascii=False), flush=True)
    ad = lambda v, t: f'{v:06d}{0 if t else 1}.jpg'
    (O / 'e1_secim.json').write_text(json.dumps({
        'ozet': ozet, 'fps': fps,
        'egitim': [{'video_kare': int(v), 'ad': ad(v, False)} for v in secilen],
        'test': [{'video_kare': int(v), 'ad': ad(v, True), 'e0_ad': next(k for k, x in ad2v.items() if x == v)} for v in test_v]},
        ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
