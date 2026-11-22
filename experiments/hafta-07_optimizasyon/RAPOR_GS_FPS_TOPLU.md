# Gaussian Splatting FPS ve Görsel Kalite Raporu (Toplu)
Spirula birleşik derslik modelleri · Unity · MacBook Air M2 · 16–18.11.2026

Bu rapor üç ölçüm turunu birleştirir:
1. **Tur 1:** 16.11.2026, eklenti 1.1.1. Modeller TAM, BUD ve Y1; render ölçeği, SH derecesi ve sıralama sıklığı ölçüldü. Ham veri: `sonuclar.json`.
2. **Tur 2:** 17.11.2026. Eklenti 1.1.1 ile 2.0 karşılaştırıldı; Y1 ve B1K ölçüldü. Ham veri: `sonuclar2.json`.
3. **Tur 3:** 18.11.2026. Yalnız B2K ölçüldü; aynı oturumda B1K bir kez daha ölçüldü. Ham veri: `sonuclar_b2k.json`.

Bütün dosyalar `tasarım_unity/Assets/FPSOlcum/` klasöründe. Ayrıca belirtilmedikçe tüm FPS değerleri Player build'de ölçüldü.

---

## 0. Özet (karar için gerekenler)
- **FPS'i Gaussian sayısı belirliyor.** 4,46 M Gaussian'da (TAM) ~16 FPS, 2,69 M'de (BUD) ~25 FPS, 0,87 M'de (Y1) ~50 FPS ölçüldü. Bu yüzden budamak ya da sınırlı eğitmek en büyük kazancı veriyor.
- **Eklenti 2.0, 1.1.1'den hızlı.** Aynı modelde (Y1, ölçek 1,0, aynı oturum):
  - 1.1.1 Very High: 52,9 FPS
  - 1.1.1 Medium: 59,0 FPS
  - 2.0 Sorted Blended: 62,2 FPS (+%18)
  - 2.0 Stochastic, Reprojected: 70,7 FPS (+%34)
  - 2.0 Stochastic, None: 72,1 FPS (+%36), ama görüntü yoğun gürültülü ve kullanılamaz.
- **Kullanılabilir en hızlı ayar 2.0 Stochastic + Reprojected.** Sabit kamerada görüntü Sorted ile neredeyse aynı. Hareketli kamerada test edilmedi.
- **Modeller (2.0 Sorted, ölçek 1,0):** Y1 62,2 FPS, B1K 77,3–78,4 FPS, B2K 78,9 FPS. B2K'de %6 daha fazla Gaussian olmasına rağmen hızı B1K ile aynı; en ağır pozda %8 daha hızlı.
- **Görsel durum:**
  - B1K kürsüyü ve sandalyeleri Y1'den daha keskin gösteriyor, ama **tahtanın üstünde ve önünde koyu, mavimsi lekeler** var.
  - B2K bu tahta sorununu **tamamen düzeltmiş**.
  - Kürsü çevresindeki havada asılı, açıya göre renk değiştiren Gaussian'lar her üç modelde de var. B2K'de biraz azalmış, ama bitmemiş.
  - B2K'de **yeni bir sorun** var: poz 3'te kapı yanındaki yan duvarda daha büyük ve daha siyah bir leke. Ayrıca ince ayrıntılar hafif yumuşamış (kürsü logosundaki yazı).
- **Isınma ve oturum etkisi küçük:**
  - Tur 2'nin başında ve sonunda ölçülen 1.1.1 VH: 52,9 ve 53,4 FPS.
  - B1K tur 2'de 77,3, tur 3'te 78,4 FPS.
  - Y1 1.1.1 VH tur 1'de 49,4, tur 2'de 52,9 FPS. Bu ~%7'lik bir oturumlar arası fark. Bu yüzden **turlar arasında FPS karşılaştırırken ±%7 belirsizlik kabul edilmeli**; aynı tur içindeki karşılaştırmalar daha güvenilir.

---

## 1. Ortam
| Öğe | Değer |
|---|---|
| Donanım | MacBook Air, Apple M2 (fansız), 16 GB RAM |
| İşletim sistemi | macOS (Darwin 25.3) |
| Unity | 6000.1.17f1 |
| URP | 17.1.0, renderer `PC_Renderer` (Render Graph açık, Compatibility Mode kapalı), RP asset `PC_RPAsset` |
| Grafik API | Metal |
| Eklenti 1.1.1 | Asıl proje `tasarım_unity/tasarım_unity`. Git URL'inden etiketsiz kurulmuş; paket sürümü 1.1.1 |
| Eklenti 2.0.0 | Kopya proje `tasarım_unity/tasarım_unity_UGS2`. `...UnityGaussianSplatting.git?path=package#v2.0.0` etiketine sabitlendi |

### Kurulum notları ve sorunlar
- **Neden hafif kopya:** Diskte yalnız 9,6 GB boş yer vardı, proje ise 24 GB. Bu yüzden kopyaya yalnız ProjectSettings, Packages, `Assets/Settings`, `Assets/FPSOlcum` ve `Assets/StreamingAssets`'e Y1, B1K ve B2K PLY'leri alındı. Library sıfırdan oluştu.
- **Renderer feature:** `GaussianSplatURPFeature`'ın GUID'i 1.1.1 ile 2.0'da aynı. Bu yüzden URP renderer ayarı değişmeden çalıştı.
- **2.0'daki farklar:**
  - "Create asset" adımı yok. `GaussianSplatRenderer.m_SourcePath` alanı PLY'yi StreamingAssets'ten çalışma anında yüklüyor; yükleme Player'da 0,1–0,2 sn sürdü.
  - Sahne çapındaki ayarlar `GaussianSplatRenderingOptions` bileşeninde (`m_Transparency`, `m_TemporalFilter`).
  - 2.0'da asset kalitesi seçeneği yok.
- **Kopyada kaldırılanlar:** Eski `FPSOlcum.cs`, `FPSOlcum.unity` ve `Editor/FPSOlcumKur.cs` 1.1.1 API'sini kullandığı için (`m_Asset`, `m_SortNthFrame`) kopyada derlenmiyordu, kopyadan silindi. Asıl projede duruyorlar.
- **Ortak ölçüm scripti:** `FPSOlcum2.cs` ve `Editor/FPSOlcum2Kur.cs` iki projede de aynı. 2.0'a özgü kod `UGS2` scripting define'ı ile ayrılıyor; bu define yalnız kopyada (Standalone) tanımlı.
- **Unity MCP kısıtları:** MCP'nin RunCommand aracı Gaussian assembly'sine erişemiyor ve `System.Reflection` kullanımını engelliyor. Bu yüzden asset oluşturma, sahne kurma ve build işlemleri menü öğeleriyle yapıldı (`Tools/FPSOlcum2/...`). 2.0 build'i ise batchmode ile alındı (`-executeMethod FPSOlcum2Kur.Batch`).
- **Medium asset:** 1.1.1 Medium asset'i `GaussianSplatAssetCreator` ile Medium kalitede oluşturuldu: pos Norm11, scale Norm11, color Norm8x4, SH Norm6. Toplam 42 MB, `Assets/FPSOlcum/MediumAsset/` klasöründe. Very High asset tamamen Float32.
- **B2K'nin build'e eklenmesi:** B2K, mevcut 2.0 build'inin `StreamingAssets` klasörüne kopyalandı; yeniden build alınmadı. Sahnede B2K için yer zaten vardı. Böylece çalıştırılan dosya tur 2 ile birebir aynı kaldı.

---

## 2. Ölçüm yöntemi
- **Build ayarları:** Player build (macOS), Development Build kapalı, `vSyncCount=0`, `targetFrameRate=-1`, 1920×1080 FullScreenWindow, kamera FOV 60°.
- **Ölçüm:** Her pozda 2 sn ısınma, ardından 300 kare. Ölçülen değer `Time.unscaledDeltaTime`. Raporlanan değerler: ortalama ms, medyan ms, p95 ms ve FPS (= 1000 / ortalama ms).
- **Isınma kontrolü:**
  - Tur 2 ve 3'te her yapılandırmadan sonra 60 sn soğuma beklendi. Bu sürede modeller kapalı ve hedef 10 FPS'ti.
  - Tur 2'nin sonunda ilk yapılandırma yeniden ölçüldü.
  - Tur 3'ten önce 2 dk boşta beklendi.
- **Render ölçeği:** URP `renderScale` ile ayarlandı.
- **Aynı 5 kamera pozu:**

| Poz | Konum (x, y, z) | Dönüş (x, y, z)° | Açıklama |
|---|---|---|---|
| 1 | (-1, 1.6, 0.5) | (5, -82, 0) | Salondan tahta ve kürsüye bakış |
| 2 | (9, 1.6, -6.5) | (10, -57, 0) | En ağır poz |
| 3 | (-9, 1.6, 2) | (10, 90, 0) | Kürsü önünden salona bakış |
| 4 | (-4, 1.6, 1.5) | (0, -18, 0) | |
| 5 | (-17.75, 1.6, 0) | (0, 0, 0) | En hafif poz |

- **Yalnız ekran görüntüsü alınan ek pozlar** (FPS ölçülmedi). Kürsü yaklaşık (-10.5, 1.1, 3.3) noktasında; bu konum keşif görüntüleriyle bulundu.

| Ad | Konum | Dönüş |
|---|---|---|
| kursu_sol (1,5 m, -45°) | (-9.439, 1.6, 2.239) | (18.43, -45, 0) |
| kursu_karsi (1,5 m) | (-9.0, 1.6, 3.3) | (18.43, -90, 0) |
| kursu_sag (1,5 m, +45°) | (-9.439, 1.6, 4.361) | (18.43, -135, 0) |
| tahta_yakin (poz 1'in 2 m önü) | (-2.98, 1.6, 0.78) | (5, -82, 0) |

Not: Görev "tahtaya yakın" görüntüyü poz 1'in 2 m önü olarak tanımladı. Bu nokta tahtaya hâlâ ~9 m uzakta.

---

## 3. Modeller
| Kısa ad | Dosya | Gaussian | Not |
|---|---|---:|---|
| TAM | `birlesik_spirula_unity` | 4.455.645 | Budanmamış tam model (tur 1) |
| BUD | `birlesik_spirula_budanmis_sh3_unity` | 2.685.518 | Budanmış, SH3 (tur 1) |
| Y1 | `birlesik_spirula_y1_unity.ply` | 869.402 | Tur 1–2 |
| B1K | `birlesik_spirula_b1k_unity.ply` | 856.700 | Baştan sınırlı eğitim + yeni kırpma (tur 2–3) |
| B2K | `birlesik_spirula_b2k_unity.ply` | 908.791 | B1K + derinlik/normal, mip, parallax, güçlü havada asılı Gaussian bastırma (tur 3) |

Y1, B1K ve B2K PLY'lerinin başlıkları aynı: binary little endian, x/y/z, nx/ny/nz, f_dc 0–2, f_rest 0–44 (SH3), opacity, scale 0–2, rot 0–3.

---

## 4. Sonuçlar

### 4.1 Tur 1: eklenti 1.1.1, Very High asset
| Model | Ayar | Ölçek | 5 poz ort. FPS | Poz 2 FPS | Poz 2 p95 ms |
|---|---|---:|---:|---:|---:|
| TAM | SH3 | 1,0 | 16,5 | 13,2 | 78,86 |
| TAM | SH3 | 0,7 | 18,3 | 14,3 | 71,94 |
| TAM | SH3 | 0,5 | 19,3 | 15,5 | 66,11 |
| BUD | SH3 | 1,0 | 24,7 | 18,6 | 63,20 |
| BUD | SH3 | 0,7 | 28,5 | 21,9 | 54,38 |
| BUD | SH3 | 0,5 | 30,5 | 24,2 | 43,64 |
| BUD | SH1 | 1,0 | 23,1 | 16,9 | 67,88 |
| BUD | SH0 | 1,0 | 23,1 | 17,3 | 66,93 |
| BUD | SortNthFrame=4 | 1,0 | 25,6 | 18,6 | 61,84 |
| Y1 | SH3 | 1,0 | 49,4 | 36,8 | 29,82 |
| Y1 | SH3 | 0,7 | 62,7 | 46,3 | 23,87 |
| Y1 | SH3 | 0,5 | 76,0 | 57,7 | 19,62 |
| Y1 | SH1 | 1,0 | 47,4 | 34,5 | 31,71 |
| Y1 | SH0 | 1,0 | 47,9 | 34,7 | 31,52 |

Tur 1'den çıkanlar:
- SH derecesini düşürmek ve her 4 karede bir sıralamak FPS'i neredeyse hiç artırmadı.
- Render ölçeği büyük modellerde az, küçük modelde (Y1) çok etki etti.
- Belirleyici etken Gaussian sayısı.

### 4.2 Tur 2, A tablosu: eklenti karşılaştırması (Y1, ölçek 1,0)
| Ayar | 5 poz ort. FPS | Poz 2 FPS | Poz 2 p95 ms |
|---|---:|---:|---:|
| 1.1.1, Very High asset | 52,9 | 39,2 | 29,56 |
| 1.1.1, Medium asset | 59,0 | 42,3 | 25,48 |
| 2.0, Sorted Blended (varsayılan) | 62,2 | 44,2 | 24,69 |
| 2.0, Stochastic, temporal filter = Reprojected | 70,7 | 50,0 | 22,08 |
| 2.0, Stochastic, temporal filter = None | 72,1 | 52,2 | 21,35 |
| 1.1.1, Very High (ısınma kontrolü, en sonda) | 53,4 | 39,6 | 29,67 |

### 4.3 Tur 2 ve 3, B tablosu: model karşılaştırması (eklenti 2.0)
| Model | Ayar | Ölçek | 5 poz ort. FPS | Poz 2 FPS | Poz 2 p95 ms | Tur |
|---|---|---:|---:|---:|---:|---|
| Y1 | Sorted Blended | 1,0 | 62,2 | 44,2 | 24,69 | 2 |
| Y1 | Sorted Blended | 0,7 | 84,8 | 60,7 | 17,83 | 2 |
| B1K | Sorted Blended | 1,0 | 77,3 | 49,8 | 21,98 | 2 |
| B1K | Sorted Blended | 0,7 | 99,1 | 65,7 | 16,63 | 2 |
| B1K | Sorted Blended (karşılaştırma) | 1,0 | 78,4 | 50,2 | 21,76 | 3 |
| B2K | Sorted Blended | 1,0 | 78,9 | 54,1 | 21,16 | 3 |
| B2K | Sorted Blended | 0,7 | 99,0 | 67,3 | 16,90 | 3 |
| B2K | Stochastic + Reprojected | 1,0 | 86,7 | 55,0 | 18,28 | 3 |

- Tur 3'te kullanılan "en iyi ayar" 2.0 Stochastic + Reprojected. Stochastic + None ~%2 daha hızlı, ama görüntüsü kullanılamaz.
- B1K'deki iki ölçüm (77,3 ve 78,4) oturum farkının küçük olduğunu gösteriyor.

### 4.4 Poz bazında FPS (ölçek 1,0, Sorted ya da 1.1.1)
| Yapılandırma | P1 | P2 | P3 | P4 | P5 |
|---|---:|---:|---:|---:|---:|
| Y1 1.1.1 VH (tur 2) | 50,0 | 39,2 | 53,4 | 56,7 | 65,2 |
| Y1 1.1.1 Medium | 54,9 | 42,3 | 58,8 | 64,7 | 74,2 |
| Y1 2.0 Sorted | 57,5 | 44,2 | 63,5 | 67,3 | 78,5 |
| Y1 2.0 Stoch Reproj | 69,1 | 50,0 | 64,1 | 82,3 | 87,9 |
| Y1 2.0 Stoch None | 70,9 | 52,2 | 64,4 | 83,4 | 89,5 |
| B1K 2.0 Sorted (tur 3) | 70,6 | 50,2 | 63,7 | 82,5 | 125,0 |
| B2K 2.0 Sorted | 74,3 | 54,1 | 66,8 | 86,3 | 113,0 |
| B2K 2.0 Stoch Reproj | 85,2 | 55,0 | 65,0 | 99,7 | 128,5 |

Not: Poz 3'te Stochastic kip kazanç sağlamıyor; ortalama hemen hemen aynı, p95 ise daha kötü (~20 ms).

---

## 5. Görsel karşılaştırma
Görüntüler `Assets/FPSOlcum/ekran2/` klasöründe, 1920×1080, adlandırma `{model}_{ayar}_{poz}.png`.
- **Y1 ve B1K (2.0 Sorted, ölçek 1,0):** poz1, poz3, kursu_sol, kursu_karsi, kursu_sag, tahta_yakin.
- **B2K:** aynı altı görüntü, ayrıca `B2K_2.0_Stoch_Reproj_poz1`.
- **Stochastic (Y1):** `Y1_2.0_Stoch_Reproj_poz1`, `Y1_2.0_Stoch_None_poz1`.
- **Yan yana karşılaştırmalar:**
  - Y1 ve B1K: `karsilastirma_kursu.png`, `karsilastirma_tahta.png`, `karsilastirma_poz13.png`, `karsilastirma_stoch_crop.png`.
  - B1K ve B2K: `b2k_kursu.png`, `b2k_tahta.png`, `b2k_kursu_karsi_crop.png`, `b2k_poz13.png`, `b2k_poz3_duvar_crop.png`.

### 5.1 Kürsü çevresi (1,5 m, üç açı)
- **Y1:**
  - Kürsü önünde ve zeminde koyu kahverengi, açıya göre renk değiştiren bulutlar var.
  - Karşıdan bakınca kürsünün altı ve sol önü dağınık.
  - Logo okunmuyor.
- **B1K:**
  - Kürsünün kendisi belirgin biçimde daha keskin; karşıdan logo yazısı okunuyor.
  - Sağdan bakınca zemin daha temiz.
  - Karşıdan bakınca kürsünün sol önünde koyu yeşilimsi, havada asılı bir bulut duruyor.
  - Soldan bakınca zemindeki kahverengi bulanıklık Y1'e benzer.
- **B2K:**
  - Karşıdaki bulut hâlâ var, ama daha soluk ve kahverengimsi. Soldan bakınca zemindeki bulanıklık B1K ile aynı.
  - Sağdan ve karşıdan bakınca arka plan (tahta, duvar) daha temiz.
  - Logodaki ince yazı B1K'den biraz daha yumuşak.
  - **Sonuç: kürsü çevresi B1K'ye göre biraz daha az bozuk, ama sorun çözülmedi.**

### 5.2 Tahta
- **Y1:** Tahta beyaz ve temiz. Silik izler görünüyor; yazı okunmuyor.
- **B1K:** Tahtanın üstünde ve önünde koyu, mavimsi lekeler ve dikey bir koyu kütle var. Yansımalar yanlışlıkla Gaussian olarak öğrenilmiş gibi görünüyor. Poz 1'den de açıkça görülüyor. **Y1'e göre gerileme.**
- **B2K:** Lekeler tamamen gitmiş. Tahta beyaz; sol panelde yazı ve çizim izleri (bir kutu, satırlar) seçiliyor, ama ~9 m'den okunmuyor. **Üç model içinde en iyisi.**

### 5.3 Genel sahne (poz 1, poz 3)
- B1K ve B2K'de poz 1'deki sandalyeler ve kol tablaları Y1'den daha keskin ve daha az lekeli. B1K ile B2K burada eşdeğer.
- Poz 3'te kapı yanındaki yan duvardaki koyu leke:
  - B1K'de var.
  - **B2K'de daha büyük ve daha siyah.** Kapı açıklığı da düz siyaha dönmüş; ayrıntı kaybı var.
  - Y1'de bu bölgede daha az leke var.
- Pencere çevresinde koyu lekeler üç modelde de benzer.

### 5.4 Stochastic kip
- **Reprojected:** Sabit kamerada görüntü Sorted ile neredeyse aynı, hafif bir grenlenme var. Kabul edilebilir.
- **None:** Bütün görüntüde yoğun bir "tuz-biber" gürültüsü var. Kullanılamaz.

### 5.5 B2K'ye özgü yeni bozulmalar (mip eğitimi)
- Tırtıklı kenar ya da aşırı düzleşmiş yüzey görülmedi.
- İnce ayrıntılarda hafif yumuşama var (logo yazısı).
- Yan duvardaki koyu leke büyümüş ve kapı içindeki ayrıntı kaybolmuş.

---

## 6. Isınma ve oturum kontrolü
| Kontrol | İlk | Son | Fark |
|---|---:|---:|---:|
| Tur 2: 1.1.1 VH Y1, başta ve sonda (aynı oturum, ~17 dk ara) | 52,9 | 53,4 | +%0,9 |
| B1K 2.0 Sorted 1,0: tur 2 ve tur 3 (ayrı günler) | 77,3 | 78,4 | +%1,4 |
| Y1 1.1.1 VH 1,0: tur 1 ve tur 2 (ayrı günler) | 49,4 | 52,9 | +%7,1 |

Sonuç: Ölçüm süresince ısınmaya bağlı yavaşlama görülmedi. Turlar arası fark %1–7.

---

## 7. Ölçülemeyenler ve açık sorular
- **Hareketli kamera:** Stochastic + Reprojected kipi hareketli kamerada (gezinme/VR) test edilmedi. Tüm ölçümler sabit pozlarda yapıldı; iz bırakma ve titreme bilinmiyor.
- **VR:** Kapsam dışıydı. Eklentinin yazarı 2.0'da VR yolunu test etmediğini belirtiyor.
- **Bellek kullanımı:** Ölçülmedi; 2.0'ın Gaussian başına ~104 bayt iddiası doğrulanmadı. GPU zamanı da raporlanmadı (tur 1'deki `gpu_ms` değerleri tutarsız çıktığı için kullanılmadı).
- **Tahtadaki yazı:** Tahtaya yakın (<3 m) bir pozdan görüntü alınmadı. Okunabilirlik yalnız ~9 m'den değerlendirildi.
- **Mip filtresi:** B2K'nin mip filtresinin PLY'ye işlenip işlenmediği (opaklık ve ölçek değerlerine katılıp katılmadığı) bilinmiyor. Unity'deki görüntü eğitim ortamındaki görüntüden farklı olabilir; eğitimi yapan tarafın doğrulaması gerekiyor.
- **Eksik kombinasyonlar:**
  - TAM ve BUD 2.0 ile ölçülmedi.
  - 1.1.1 Medium yalnız Y1 için ölçüldü.
  - Ölçek 0,5 yalnız tur 1'de ölçüldü.
  - B1K ve B2K için 1.1.1 ölçümü yok.

## 8. Öneriler (veriye dayalı)
1. **Eklenti:** 2.0'a geçmek masaüstünde net bir hız kazancı sağlıyor (+%18, Stochastic ile +%34). VR kullanılacaksa önce 2.0'ın VR yolu ayrıca test edilmeli.
2. **Model:** B2K en dengeli seçenek; tahtası temiz, hızı en iyi. Kalan iş:
   - Kürsü çevresindeki havada asılı Gaussian'lar (özellikle kürsünün karşıdan sol önü).
   - Poz 3'te kapı yanındaki yan duvardaki koyu leke.
3. **Kip:** Hareketli kamerada temiz görünürse Stochastic + Reprojected kullanılabilir. Görünmezse varsayılan Sorted Blended'da kalınmalı.
4. **Ölçek 0,7:** B1K ve B2K ile her pozda 65 FPS'in üzerine çıkıyor (en ağır poz 2'de 65,7 ve 67,3 FPS). Görüntü kalitesindeki kayıp ayrıca değerlendirilmedi.

---

## 9. Dosyalar
- **Asıl proje `tasarım_unity/tasarım_unity`:**
  - `Assets/FPSOlcum/sonuclar.json`: tur 1 ham veri (70 satır; ek alanlar `gpu_ms` ve `cpu_ms`).
  - `Assets/FPSOlcum/sonuclar2.json`: tur 2 ham veri (45 satır).
  - `Assets/FPSOlcum/sonuclar_b2k.json`: tur 3 ham veri (20 satır).
  - Her çalıştırmanın ayrı JSON'u ve logu: `sonuclar2_111.json`, `sonuclar2_20.json`, `sonuclar2_111_tekrar.json`, `*_log.txt`, `player*.log`.
  - Ham veri alanları: eklenti, ayar, model, olcek, poz, ort_ms, medyan_ms, p95_ms, fps.
  - `Assets/FPSOlcum/ekran/` (tur 1) ve `Assets/FPSOlcum/ekran2/` (tur 2–3): ekran görüntüleri.
  - `Assets/FPSOlcum/FPSOlcum2.cs`, `Assets/FPSOlcum/Editor/FPSOlcum2Kur.cs`, `Assets/FPSOlcum/FPSOlcum2.unity`: ölçüm kodu ve sahne.
  - `Assets/FPSOlcum/MediumAsset/`: 1.1.1 Medium asset.
  - `FPSOlcum2Build/FPSOlcum2.app`: 1.1.1 build'i.
- **Kopya proje `tasarım_unity/tasarım_unity_UGS2`:**
  - Eklenti 2.0.0.
  - `FPSOlcum2Build/FPSOlcum2.app`: 2.0 build'i; içinde Y1, B1K ve B2K PLY'leri var.

### Ölçümü yeniden çalıştırma
```bash
"<build>/FPSOlcum2.app/Contents/MacOS/tasarım_unity" -olcumDir "<klasör>" -cikti <ad>.json -ayarlar "<ad>|<model>|<ölçek>|<kip>|<ekran>;..."
```
- `<model>`: 2.0 build'inde Y1, B1K veya B2K; 1.1.1 build'inde Y1VH veya Y1MED.
- `<kip>`: S = Sorted Blended, R = Stochastic + Reprojected, N = Stochastic + None (R ve N yalnız 2.0'da).
- `<ekran>`: tam = poz1 + poz3 + ek pozlar, p1 = yalnız poz 1, - = görüntü yok.
- Örnek: `-ayarlar "2.0_Sorted|B2K|1.0|S|tam"`.
