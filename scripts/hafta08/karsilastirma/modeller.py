"""Şimdiye kadar eğitilen bütün 3DGS modellerinin ayarları (raporun ve model_listesi.csv'nin tek kaynağı).

Her kayıt: kod, hafta, grup, ad, veri, sfm, egitim (yöntem + ayarlar), adim, gaussian, kayitli_olcut (o haftanın raporundaki değer, türüyle), durum.
Yeni çekimlerin modelleri buraya yeni satır olarak eklenir.
"""
G = {
    'oda': 'Oda-01 (hafta 3, ev odası)',
    'sinif01': 'Sınıf-01 / D207 (hafta 3–4)',
    'h5': 'Derslik 4, 1. çekim (hafta 5, 0,5× lens)',
    'k1': 'Derslik 4, 05.11 çekimi (hafta 6, 1× lens)',
    'c2': 'Derslik 4, 2. çekim (hafta 6–8, 0,5× lens)',
    'koridor': 'Koridor (hafta 6–7)',
    'birlesik': 'Birleşik Unity modelleri (sınıf + koridor)',
}
V_S1 = '331 kare, 1 fps video, 1080×1920 dikey'
V_H5 = '1000 kare, 4K videodan 1080p (100 test)'
V_C2 = '1500 kare, 4K videodan 1080p (150 test)'
M = [
    # kod, hafta, grup, ad, veri, sfm, egitim, adim, gaussian, kayitli_olcut, durum
    ('O1', 3, 'oda', 'Video', '309 video karesi', 'COLMAP SIFT, 229 kare, 2 parça', 'splatfacto, varsayılan (RTX 2060)', 30000, 710509, '—', 'var'),
    ('O2', 3, 'oda', '79 fotoğraf', '79 fotoğraf', 'COLMAP SIFT, 63 kare, 3 parça', 'splatfacto, varsayılan', 30000, 381108, '28,92 dB (eğitim karesi)', 'var'),
    ('O3', 3, 'oda', '512 fotoğraf', '512 fotoğraf', 'COLMAP SIFT, 476 kare', 'splatfacto; SH 2, antialiased, ölçek düzenleme, kamera opt., ¼ çözünürlük', 30000, 696207, '—', 'var'),
    ('S1', 3, 'sinif01', 'G1 varsayılan', V_S1, 'SIFT exhaustive + incremental', 'splatfacto, 540×960', 15000, 551246, '27,22 dB ham', 'var'),
    ('S2', 3, 'sinif01', 'G2 antialiased', V_S1, 'SIFT exhaustive + incremental', 'splatfacto + antialiased', 15000, 565603, '27,38 dB ham', 'var'),
    ('S3', 3, 'sinif01', 'G2 antialiased 30k', V_S1, 'SIFT exhaustive + incremental', 'splatfacto + antialiased', 30000, 566064, '28,05 dB ham', 'var'),
    ('S4', 3, 'sinif01', 'G3 ölçek düzenleme', V_S1, 'SIFT exhaustive + incremental', 'splatfacto + ölçek düzenleme', 15000, 534193, '27,14 dB ham', 'var'),
    ('S5', 3, 'sinif01', 'G4 kamera opt.', V_S1, 'SIFT exhaustive + incremental', 'splatfacto + kamera poz opt. (SO3xR3)', 15000, 540495, '22,52 dB ham', 'var'),
    ('S6', 3, 'sinif01', 'G5 big', V_S1, 'SIFT exhaustive + incremental', 'splatfacto-big', 15000, 1289932, '26,55 dB ham', 'var'),
    ('S7', 3, 'sinif01', 'G6 tam çözünürlük', V_S1, 'SIFT exhaustive + incremental', 'splatfacto, 1080×1920', 15000, 673386, '26,87 dB ham (1080p)', 'var'),
    ('S8', 4, 'sinif01', 'SIFT exhaustive', V_S1, 'SIFT exhaustive + incremental', 'splatfacto', 30000, 565628, '28,26 dB ham', 'var'),
    ('S9', 4, 'sinif01', 'LoMa sequential', V_S1, 'LoMa sequential + incremental', 'splatfacto', 30000, 582683, '27,64 dB ham', 'var'),
    ('S10', 4, 'sinif01', 'ALIKED seq.+döngü', V_S1, 'ALIKED sequential + döngü + incremental', 'splatfacto', 30000, 577216, '25,11 dB ham', 'var'),
    ('S6b', 3, 'sinif01', 'G5 big 30k', V_S1, 'SIFT exhaustive + incremental', 'splatfacto-big', 30000, 1303990, '27,51 dB ham', 'ply saklanmadı'),
    ('S–', 4, 'sinif01', 'Diğer 13 SfM kombinasyonu', V_S1, 'SIFT/ALIKED/LoMa × eşleştirme × mapper', 'splatfacto', 30000, None, 'yalnız tablo (hafta 4)', 'ply saklanmadı'),
    ('D1', 5, 'h5', 'LoMa inc. 1080p (taban)', V_H5, 'LoMa seq. + döngü + incremental', 'splatfacto', 30000, 409000, '25,23 dB ham', 'var'),
    ('D2', 5, 'h5', 'LoMa hierarchical', V_H5, 'LoMa seq. + döngü + hierarchical (250)', 'splatfacto', 30000, None, '24,35 dB ham', 'var'),
    ('D3', 5, 'h5', 'SIFT exhaustive', V_H5, 'SIFT exhaustive + incremental (981/1000)', 'splatfacto', 30000, 404000, '24,86 dB ham', 'var'),
    ('D4', 5, 'h5', '1440p big', '1000 kare, 1440p', 'LoMa inc.', 'splatfacto-big, 1440p', 30000, 1250000, '25,63 dB ham (1440p)', 'var'),
    ('D5', 5, 'h5', '4K big', '1000 kare, 4K', 'LoMa inc.', 'splatfacto-big, 4K (A100)', 30000, 1300000, '25,38 dB ham (4K)', 'var'),
    ('D6', 5, 'h5', 'H: pozlama + kamera opt.', V_H5, 'LoMa inc.', 'splatfacto + bilateral grid + kamera opt.', 30000, 373000, '21,48 dB renk düz.', 'var'),
    ('D7', 5, 'h5', 'H2: pozlama düzeltmesi', V_H5, 'LoMa inc.', 'splatfacto + bilateral grid (H2)', 30000, None, '25,33 dB renk düz.', 'var'),
    ('D8', 5, 'h5', 'DN-Splatter', V_H5, 'LoMa inc.', 'dn-splatter, Depth Anything V2 derinliği', 30000, 460000, '23,60 dB renk düz.', 'var'),
    ('D9', 5, 'h5', '1440p big + H2', '1000 kare, 1440p', 'LoMa inc.', 'splatfacto-big + H2, 1440p', 30000, 1160000, '25,29 dB renk düz.', 'var'),
    ('K1a', 6, 'k1', '1× lens, 1. koşu', '1500 kare, 4K 60 fps videodan 1080p', 'LoMa inc. (1486/1500)', 'splatfacto (bozuk kameralar süzülmeden)', 30000, None, '12,14 dB ham', 'geçersiz (ölçek bozuk)'),
    ('K1', 6, 'k1', '1× lens çekimi', '1500 kare, 4K 60 fps videodan 1080p', 'LoMa inc. (1486/1500)', 'splatfacto (kamera süzgeçli 2. koşu)', 30000, None, '20,18 dB ham', 'var'),
    ('E0', 6, 'c2', 'Taban 1080p', V_C2, 'LoMa seq. + döngü + incremental (1500/1500)', 'splatfacto', 30000, 414000, '25,53 dB ham', 'var'),
    ('E0H2', 6, 'c2', 'H2', V_C2, 'aynı', 'splatfacto + H2', 30000, 367135, '25,84 dB renk düz.', 'var'),
    ('E0B', 6, 'c2', '1440p big + H2', '1500 kare, 1440p', 'aynı', 'splatfacto-big + H2, 1440p', 30000, None, '25,63 dB renk düz.', 'var'),
    ('E1', 7, 'c2', 'E1 kapsam tabanlı seçim', '1500 kare (farklı seçim, test kareleri aynı)', 'LoMa inc., kapsam tabanlı yeni kare seçimi', 'splatfacto + H2', 30000, None, '25,67 dB renk düz.', 'var'),
    ('E4', 7, 'c2', 'E4 MCMC + antialiased', V_C2, 'aynı', 'nerfstudio ana dal, MCMC ≤1 M', None, None, '—', 'model yok (GPU belleği taştı)'),
    ('SP0', 7, 'c2', 'Spirula ultra (TAM)', 'Spirula kare seçimi, 1249 + 200 test', 'Spirula SIFT (kendi kare seçimi)', 'Spirula ultra, 3 M sınır', 80000, 3000000, '28,88 dB alcc', 'var'),
    ('SPY1', 7, 'c2', 'Y1 budama + ince ayar', 'SP0 ile aynı', 'aynı', 'SP0\'dan önem budaması 800k + ince ayar', 10000, 800000, 'LPIPS 0,352', 'var'),
    ('SPB1', 7, 'c2', 'B1 baştan 800k', 'SP0 ile aynı', 'aynı', 'Spirula, 800k sınır', 80000, 800000, '28,70 dB alcc', 'var'),
    ('SPB2', 7, 'c2', 'B2 derinlik/normal + floater', 'SP0 ile aynı', 'aynı', 'B1 + derinlik/normal, parallax, mip, floater bastırma', 80000, 800000, '28,44 dB alcc', 'var'),
    ('SPB3', 7, 'c2', 'B3 eski kareler + eski SfM', V_C2, 'E0 ile aynı COLMAP', 'B2 ayarları, 800k', 80000, 800000, '29,24 dB alcc', 'var'),
    ('T3', 8, 'c2', 'c3m_80k', V_C2, 'E0 ile aynı COLMAP', 'B3 ayarları, 3 M sınır', 80000, 3000000, '29,52 dB alcc', 'var'),
    ('T6', 8, 'c2', 'c6m_100k', V_C2, 'E0 ile aynı COLMAP', 'B3 ayarları, 6 M sınır', 100000, 6000000, '29,36 dB alcc', 'var'),
    ('T10', 8, 'c2', 'c10m_120k', V_C2, 'E0 ile aynı COLMAP', '10 M sınır', 120000, None, '—', 'durduruldu; 10k adım ara kaydı Drive’da'),
    ('T3Y', 8, 'c2', 'c3m_80k yoğun ilk bulut', V_C2, 'E0 + RoMa v2 dense', '3 M, dense ilk bulut', 80000, None, '—', 'model yok (çıktı yok)'),
    ('R1', 6, 'koridor', '1440p big', '422 kare, 1440p', 'LoMa inc. (422/422)', 'splatfacto-big, 1440p', 30000, None, '27,49 dB renk düz.', 'var'),
    ('R2', 6, 'koridor', '1440p big + H2', '422 kare, 1440p', 'aynı', 'splatfacto-big + H2, 1440p', 30000, None, '26,09 dB renk düz.', 'var'),
    ('R3', 7, 'koridor', 'Spirula ultra', '247 kare (Spirula seçimi)', 'Spirula LoMa, 247 kare', 'Spirula ultra, 3 M', 80000, 3000000, '29,54 dB alcc', 'var'),
    ('R4', 7, 'koridor', 'Y1', 'R3 ile aynı', 'aynı', 'budama 600k + ince ayar', 10000, 600000, '—', 'var'),
    ('R5', 7, 'koridor', 'B1', 'R3 ile aynı', 'aynı', 'Spirula, 400k sınır', 80000, 400000, '—', 'var'),
    ('R6', 7, 'koridor', 'B2', 'R3 ile aynı', 'aynı', 'B1 + B2 ayarları', 80000, 400000, '28,63 dB alcc', 'var'),
    ('U1', 6, 'birlesik', '1080 + koridor', 'E0H2 + R2', '—', 'birleştirme, 212,51 cm/birim', None, None, '—', 'var'),
    ('U2', 6, 'birlesik', '1440 + koridor + gerçek zemin', 'E0B + R2', '—', 'birleştirme + düz zemin katmanı', None, None, '—', 'var'),
    ('U3', 7, 'birlesik', 'Spirula TAM', 'SP0 + R3', '—', 'birleştirme', None, 4455645, '16,5 FPS (M2)', 'var'),
    ('U4', 7, 'birlesik', 'Budanmış SH3', 'U3', '—', 'görünürlük budaması', None, 2685518, '24,7 FPS (M2)', 'var'),
    ('U5', 7, 'birlesik', 'Y1', 'SPY1 + R4', '—', 'birleştirme', None, 869402, '49,4 FPS (M2)', 'var'),
    ('U6', 7, 'birlesik', 'B1K', 'SPB1 + R5', '—', 'yeni kırpma', None, 856700, '77,3 FPS (M2, 2.0)', 'var'),
    ('U7', 7, 'birlesik', 'B2K', 'SPB2 + R6', '—', 'yeni kırpma', None, 908791, '80,2 FPS (M2, 2.0)', 'var'),
    ('U8', 7, 'birlesik', 'B3K (son Unity modeli)', 'SPB3 + R6', '—', 'yeni kırpma', None, 910909, '79,1 FPS (M2, 2.0)', 'var'),
]
ALAN = ['kod', 'hafta', 'grup', 'ad', 'veri', 'sfm', 'egitim', 'adim', 'gaussian', 'kayitli_olcut', 'durum']
KAYIT = [dict(zip(ALAN, r)) for r in M]

if __name__ == '__main__':
    import csv
    from pathlib import Path
    p = Path(__file__).resolve().parents[3] / 'experiments/hafta-08_model_karsilastirma/model_listesi.csv'
    with open(p, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, ALAN); w.writeheader(); w.writerows(KAYIT)
    print(p, len(KAYIT))
