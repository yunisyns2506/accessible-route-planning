# Kürsü çevresindeki bozulmanın giderilmesi (B3, 22.11.2026)

## Sorun
Spirula ile eğitilen tüm modellerde kürsünün önünde ve çevresinde yayvan, bulanık, bakış açısına göre renk değiştiren lekeler vardı: 3 M Gaussian'lık ilk model, Y1, B1 ve B2. Aynı video eski hatta (COLMAP + nerfstudio) eğitildiğinde bu bölge temizdi.

Önce bu Gaussian'ları silmeyi denedik. Açıya göre rengi çok değişen, soluk ve yüzeyden kopuk Gaussian'ları silmek görüntüyü değiştirmedi. Yani sorun "havada asılı" Gaussian'lardan değil, az görülmüş bölgede yanlış öğrenilmiş yüzeylerden kaynaklanıyordu.

## Tanı
Hipotez: Spirula'nın kendi kare seçimi ve SfM'i kürsü önünü daha az görüyor.
- Spirula 1449 kare çıkardı ve bunların 1380'ini yerleştirebildi. Eski hat 1500 karenin hepsini yerleştirmişti.
- İki veri setinin kameralarını aynı Unity çerçevesine taşıyıp kürsü çevresindeki kamera sayısını karşılaştırdık:

| | Eski SfM | Spirula SfM | Fark |
|---|---:|---:|---:|
| Toplam kamera | 1500 | 1380 | −%8 |
| Kürsünün 3 m çevresindeki kamera | 158 | 128 | **−%19** |
| Kürsüye 1–3 m'den bakan kamera | 46 | 35 | **−%24** |

Kürsü yakınındaki kayıp, genel kaybın 2–3 katı.

## Çözüm: B3 eğitimi
- **Eğitim:** Spirula, B2 ile aynı ayarlar (derinlik/normal haritaları, parallax düzeltmesi, mip, havada asılı Gaussian bastırma) ve aynı Gaussian sınırı (sınıf 800 bin).
- **Değişen yalnız veri:** Spirula'nın kendi kareleri ve SfM'i yerine eski hattın 1500 karesi ve eski COLMAP kamera konumları (LoMa, 1500/1500 kayıtlı).
- **Koridor:** B2 modeli kullanıldı (koridorda sorun yoktu).
- **Süre:** Colab L4'te 108 dk.

## Sonuç
- **Görsel:** Kürsü önündeki bozulmalar tamamen kayboldu. Kürsü, masa, mikrofon kablosu ve zemin keskin. Görsel: `kursu_karsilastirma_b1_b2_b3.png`; Unity raporundaki pozlardan, B1, B2 ve B3 yan yana.
- **Nicel (sınıf, gerçek test kareleri):**

| Model | Gaussian | PSNR | SSIM | LPIPS (düşük iyi) | PSNR (hizalı + renk düzeltmeli) |
|---|---:|---:|---:|---:|---:|
| İlk Spirula | 3,0 M | 23,61 | 0,846 | 0,298 | 28,88 |
| B2 (Spirula kareleri + SfM) | 0,8 M | 23,27 | 0,844 | 0,318 | 28,44 |
| **B3 (eski kareler + eski SfM)** | **0,8 M** | **24,07** | **0,856** | **0,309** | **29,24** |

B3, aynı ayarlardaki B2'yi bütün ölçülerde geçiyor; 3,75 kat daha çok Gaussian'lı ilk modeli de PSNR'da geçiyor. B3'ün test kareleri farklı (150, B2'de 138), bu yüzden fark yaklaşık.

- **Birleştirme:** Eski SfM zaten metrik Unity çerçevesinde olduğu için sınıf modeli ICP gerekmeden **2,1 cm** hatayla oturdu; B2'de 2,3 cm.
- **FPS:** Gaussian sayısı B2K ile neredeyse aynı (910.909'a karşı 908.791). Performansın değişmemesi beklenir; ölçülmedi.

## Çıkarım
- Bozulmanın nedeni **Spirula'nın eğitim yöntemi değil, kare seçimi ve SfM adımıydı**. Bölge az görüldüğü için Gaussian'lar orada yanlış yerleşmişti.
- En iyi sonuç iki aracın güçlü yanlarını birleştirerek alındı:
  - kare seçimi ve kamera konumları için eski hattımız (COLMAP + LoMa, bütün kareler kayıtlı),
  - eğitim için Spirula (80.000 adım, sınırlı Gaussian bütçesi, pozlama ve kamera hatası düzeltmesi, derinlik denetimi).
- Yöntem notu: Spirula'nın SfM'i çok daha hızlı (9,6 dk, eski hatta 277,5 dk), ama kare kaybı az görülen bölgelerde kaliteyi düşürebiliyor. Kalite öncelikliyse SfM eski hatla yapılmalı.

## Dosyalar
- **Model:** Drive `Hafta 7 Çalışmaları/spirula_birlesik/birlesik_spirula_b3k_unity.ply` (910.909 Gaussian, 226 MB).
  - Ayrı parçalar: `sinif_spirula_b3k_unity.ply`, `koridor_spirula_b3k_unity.ply`.
  - Dönüşüm ve temizlik kayıtları: `birlestir_b3k.json`, kontrol görseli: `kontrol_birlestir_b3k.png`.
- **Eğitim çıktısı:** `spirula_sinif/outputs/sinif_b3/` (metrics.json, test görüntüleri).
- **Günlükler ve tanı:** `spirula_birlesik/b3/logs/` (`hat.log`, `tani.json`, `ozet.json`).
- **Betikler:** `scripts/hafta07/hat_b3.py` (tanı + eğitim), `birlestir_b3.py`, `kursu_karsilastir.py`.
