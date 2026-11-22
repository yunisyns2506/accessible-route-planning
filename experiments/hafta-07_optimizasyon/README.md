# Hafta 7: netlik ve FPS optimizasyonu (11–16.11.2026)

Hafta 6 raporu 12.11.2026'da teslim edildi. Bu klasörde o rapora girmeyen işler var: E1, E4, Spirula eğitimleri, birleştirme, FPS optimizasyonu ve Unity FPS ölçümü.

## Drive: `Hafta 7 Çalışmaları/`
| Klasör / dosya | İçerik |
|---|---|
| `derslik4_e1/` | E1: kapsam tabanlı kare seçimi (11–12.11) |
| `derslik4_e4/` | E4: MCMC + antialiased denemesi (14.11, bırakıldı) |
| `spirula_sinif/` | Spirula sınıf eğitimi (`outputs/sinif_ultra`, 3 M Gaussian; `outputs/sinif_y1`, 800 bin) |
| `spirula_koridor/` | Spirula koridor eğitimi (`outputs/koridor_ultra`, `outputs/koridor_y1`), koridor ve ortak SfM |
| `spirula_birlesik/` | Birleşik Unity modelleri (tam 4,46 M; budanmış SH3/SH1/SH0; yöntem 1 için `*_y1`), `yontem1/` günlükleri |
| `Spirula_Deneme.ipynb` | Spirula koşularının Colab defteri |
| `betikler/` | Koşuda kullanılan betikler. `eski_surumler/` önceki sürümleri tutuyor. |

**Hafta 6'da kalan ve hafta 7 betiklerinin kullandığı girdiler** (`Hafta 6 Çalışmaları/`):
- videolar
- `derslik4_cekim2/` (E0 kareleri ve SfM)
- `derslik4_koridor/logs/` (`kapi.json`, `hizalama.json`)
- `birlesik/` (eski metrik birleşik model)
- `betikler_koridor/` (`unity_ply.py` vb.)

Drive'daki `betikler/` kopyaları koşu anındaki hâlleriyle duruyor ve eski yolları (`Hafta 6 Çalışmaları/...`) kullanıyor. Güncel yollar yerel `scripts/hafta07/` sürümlerinde: girdiler hafta 6'dan okunuyor, çıktılar hafta 7'ye yazılıyor. Bir sonraki koşuda yerel sürümü Drive'a yükleyin.

## Yerel
- Betikler: `scripts/hafta07/`
- Sonuçlar: `sonuclar_spirula_birlestirme.md` (birleştirme, yöntem 1/2/3, Unity FPS ölçümü)
- Unity FPS ve görsel ölçüm raporu: `RAPOR_GS_FPS_TOPLU.md`
- Haftalık rapor verileri: `HAFTA7_RAPOR_VERILERI.md`

## Kısa özet
- **E1:** Kapsam tabanlı kare seçimi E0'ı geçmedi (PSNR 25,67 ve 25,84; renk düzeltmeli). Render'lar bulanık, kaynak kareler net. Darboğaz kare seçimi değil, eğitim.
- **E4:** MCMC (≤1 M ve 800 bin) + antialiased iki kez CUDA bellek hatası verdi; bırakıldı.
- **Spirula:** Sınıf ve koridor 3 M Gaussian'la eğitildi; sınıfta ham PSNR 23,61, hizalı ve renk düzeltmeli 28,88. İkisi eski metrik çerçevede birleştirildi (2,3 cm), K3 kapısı koridordan açık hâliyle alındı.
- **FPS:** Gaussian sayısı belirleyici. MacBook Air M2'de TAM 16,5, BUD 24,7, Y1 49,4 FPS. Y1'de tahta yazısı kayboluyor.
- **Hedef:** Quest 2 + RTX 2060 laptop (Link) ile stabil 72 FPS. Bu kartta henüz ölçüm yapılmadı.
