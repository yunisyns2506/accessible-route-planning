import json, numpy as np
# (no, nesne, ölçü, gerçek cm, model birimi, yöntem, not)
model_b = [
 (1,  'Petek (lobi)',            'genişlik',  60,  0.1709, 'çok kare', ''),
 (2,  'İlan panosu (lobi)',      'genişlik', 102,  0.2959, 'çok kare', 'çerçeve dahil'),
 (2,  'İlan panosu (lobi)',      'yükseklik', 85,  0.2475, 'çok kare', 'çerçeve dahil'),
 (8,  'Kadın yüzü tablosu',      'genişlik', 120,  0.3480, 'çok kare', ''),
 (8,  'Kadın yüzü tablosu',      'yükseklik',120,  0.3494, 'çok kare', ''),
 (9,  'Deniz tablosu',           'genişlik', 100,  0.2879, 'çok kare', ''),
 (9,  'Deniz tablosu',           'yükseklik', 80,  0.2403, 'çok kare', ''),
 (10, 'Eski tarz portre',        'genişlik', 145,  0.4238, 'tek kare', 'sadece yandan görünüyor'),
 (10, 'Eski tarz portre',        'yükseklik', 70,  0.2049, 'tek kare', 'sadece yandan görünüyor'),
 (11, 'Şehir tablosu',           'genişlik', 130,  0.3684, 'çok kare', ''),
 (11, 'Şehir tablosu',           'yükseklik', 84,  0.2530, 'çok kare', ''),
 (17, 'Elektrik panosu',         'genişlik',  56,  0.1610, 'çok kare', ''),
 (17, 'Elektrik panosu',         'yükseklik', 66,  0.2049, 'çok kare', ''),
 (13, 'Oda kapısı (kasa dış)',   'genişlik',  84,  0.2707, 'kenar', 'tek kapı, az kare'),
 (13, 'Oda kapısı (kasa iç)',    'genişlik',  78,  0.2405, 'kenar', 'tek kapı, az kare'),
 (15, 'Koridor genişliği',       'genişlik', 193,  0.5500, 'duvar noktaları', ''),
 (14, 'Niş ağzı (zemin)',        'genişlik', 247,  0.6700, 'duvar noktaları', 'kaba (±10 cm)'),
]
model_b_olculemeyen = [
 (7,  'İçerdeki pano (OTAGG)', 'genişlik', 102, 0.3500, 'sadece 60–70° yandan; genişlik koridor yönünde, güvenilmez'),
]
model_a = [
 (1, 'Petek (lobi)',       'genişlik',  60, 0.3216, 'çok kare', ''),
 (2, 'İlan panosu (lobi)', 'genişlik', 102, 0.5557, 'çok kare', 'çerçeve dahil'),
 (2, 'İlan panosu (lobi)', 'yükseklik', 85, 0.4639, 'çok kare', 'çerçeve dahil'),
]
def degerlendir(rows):
    gerc = np.array([r[3] for r in rows], float); mod = np.array([r[4] for r in rows], float)
    oran = gerc / mod
    loo = np.array([np.median(np.delete(oran, i)) for i in range(len(rows))])
    tah_loo = mod * loo
    s_ref = rows[1][3] / rows[1][4]                 # tek referans: lobi panosu genişliği
    tah_ref = mod * s_ref
    return dict(oran=oran, loo=loo, tah_loo=tah_loo, hata_loo=tah_loo - gerc, s_ref=s_ref, tah_ref=tah_ref, hata_ref=tah_ref - gerc,
                olcek_med=float(np.median(oran)))
if __name__ == '__main__':
    for ad, rows in (('Model B (iPhone 11)', model_b), ('Model A (hızlı eğitim)', model_a)):
        e = degerlendir(rows)
        print(ad, 'ölçek medyan', round(e['olcek_med'], 1), 'cm/birim; referans (pano gen.)', round(e['s_ref'], 1))
        for r, t, h, t2, h2 in zip(rows, e['tah_loo'], e['hata_loo'], e['tah_ref'], e['hata_ref']):
            print(f"  #{r[0]:2d} {r[1]:24s} {r[2]:9s} gerçek {r[3]:5.0f}  LOO {t:6.1f} ({h:+5.1f})   ref {t2:6.1f} ({h2:+5.1f})  {r[5]}")
        m = np.abs(e['hata_loo']); m2 = np.abs(np.delete(e['hata_ref'], 1))
        print(f"  MAE LOO {m.mean():.2f} cm  medyan {np.median(m):.2f}  max {m.max():.1f} | MAE ref (ref hariç) {m2.mean():.2f}")
        rel = np.abs(e['hata_loo']) / np.array([r[3] for r in rows]) * 100; print(f"  ort. bağıl hata %{rel.mean():.1f}")
