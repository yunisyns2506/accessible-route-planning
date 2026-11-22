# Hafta 7 (11–18 Kasım 2026): 3D model netliği, Spirula'ya geçiş ve FPS optimizasyonu — rapor verileri

Bu dosya haftalık rapor için **ham kaynak**tır: yapılan her iş, nasıl yapıldığı, sayılar, karşılaşılan sorunlar ve dosyaların yerleri. Rota planlama kısmı bu dosyada yok; diğer arkadaş ekleyecek.

**Drive ana klasörü:** [Hafta 7 Çalışmaları](https://drive.google.com/drive/folders/1rQaYCIMow3h6eOQz3Hi_sGc_zccODM_d). Bu dosyada geçen Drive yolları bu klasöre göredir.
**Repo:** betikler `scripts/hafta07/`, sonuç dosyaları `experiments/hafta-07_optimizasyon/`.

---

## 0. Özet (rapora girecek ana sonuçlar)
1. **Netlik sorunu (hoca: "VR'da bulandırmayan, daha net model"):** Eski hattımızda (COLMAP + nerfstudio splatfacto) iki deney yapıldı. E1'de kare seçimi değiştirildi, E4'te MCMC denendi. İkisi de sorunu çözmedi. Tanı: darboğaz eğitimde.
2. **Spirula Studio'ya geçildi.** Açık kaynak, Vulkan tabanlı 3DGS aracı; kendi SfM'i ve eğitimi var. Sınıf ve koridor yeniden eğitildi.
   - Eski hatta göre **toplam süre ~6 saatten ~2,6 saate indi**. SfM 278 dk'dan 9,6 dk'ya, bellek kullanımı da büyük ölçüde düştü.
   - Görsel olarak Unity'de daha net. Sayısal ölçümlerde ise eski hattan belirgin şekilde iyi değil (bölüm 3).
3. **Birleştirme:** Sınıf ve koridor, eski metrik Unity çerçevesine 2,2–3,8 cm hatayla oturtuldu.
   - K3 kapısı koridor modelinden açık hâliyle alındı.
   - Sınıfa ait her şey sınıf modelinden geliyor. Koridordan yalnız asansörden K3'e uzanan kısım alındı.
4. **FPS sorunu:** 3 M Gaussian'lık Spirula modelleri MacBook Air M2'de ~16 FPS verdi.
   - Ölçümler FPS'i Gaussian sayısının belirlediğini gösterdi: milyon Gaussian başına ~11 ms. Çözünürlük ve SH derecesi az etkiliyor.
   - Dört azaltma yöntemi denendi. En iyisi, **Spirula'yı baştan sınırlı Gaussian sayısıyla eğitmek (B1/B2)** oldu: 800 bin Gaussian'la 3 M'ye çok yakın kalite.
5. **Son model `birlesik_spirula_b2k_unity.ply`:** 909 bin Gaussian, 225 MB.
   - M2'de eklenti 2.0 ile **78,9 FPS** (ilk model 16,5 FPS idi).
   - Tahtadaki lekeler gitti. Kürsü çevresinde, kameranın yaklaşmadığı bölgede bozulma kaldı.
6. **Unity eklentisi 2.0** aynı modelde %18 daha hızlı. Stochastic kipi %34 daha hızlı, ama hareketli kamerada ve VR'da denenmedi.
7. **Açık:**
   - Hedef cihazda (Quest 2 + RTX 2060 laptop, stabil 72 FPS) ölçüm yapılmadı.
   - Kürsü çevresi için yakın çekim ya da Difix3D+ gerekiyor.

---

## 1. Kapsam, ortam, hedef
- **Veri:** Derslik 4 (sınıf) ve koridoru, 06.11.2026 çekimi.
  - Sınıf: iPhone 11, 0,5× lens, 4K 30 fps, iki parça, 19 dk 53 sn.
  - Koridor: asansör → K3 → asansör, `derslik4_koridor_çekim2.mov`.
  - Videolar Drive `Hafta 6 Çalışmaları/` kökünde.
- **Hesaplama:** Google Colab L4 (24 GB VRAM, 52 GB RAM). Yerelde yalnız hafif işler yapıldı.
- **Unity ölçümleri:** MacBook Air M2 (8 çekirdek GPU, 16 GB, fansız), Unity 6000.1.17f1, URP 17.1, Metal.
- **Hedef cihaz:** Meta Quest 2, RTX 2060 6 GB'lı laptopa Link ile bağlı. Mide bulantısını önlemek için önerilen alt sınır **stabil 72 FPS**.

---

## 2. Eski hatla yapılan deneyler (11–14.11)
Eski hat (hafta 6): COLMAP 4.2.1 (LoMa özellikleri, sıralı ve döngü eşleştirme, incremental mapper) + nerfstudio splatfacto, 30.000 adım, 1080p. H2 = bilateral grid ile pozlama düzeltmesi. E0 = 1080p H2, 1500 kare.

### E1: kapsam tabanlı kare seçimi (11–12.11)
- **Yöntem:** Yalnız kare seçimi değiştirildi; az görülen hücrelere ağırlık verildi. "3'ten az karede görülen hücre" oranı %9,4'ten %5,8'e indi. Test kareleri E0 ile aynı (150 kare).
- **Sonuç:** E0'ı geçmedi. Renk düzeltmeli PSNR **25,67 dB, E0'da 25,84 dB**.
- Modelin çizdiği görüntüler bulanık, kaynak kareler netti. Sonuç: darboğaz kare seçimi değil, eğitim.
- Betikler `scripts/hafta07/e1_secim.py`, `hat_e1.py`, `e1_unity.py`; çıktılar Drive `derslik4_e1/`.

### E4: MCMC yoğunlaştırma + kenar yumuşatmalı çizim (14.11)
- **Yöntem:** E0 kareleri ve SfM; H2 + MCMC (en çok 1 M Gaussian) + antialiased rasterleştirme.
  - nerfstudio 1.1.5'te MCMC yok; ana dala yükseltildi (gsplat 1.4.0, torch 2.4.1).
  - `pillow==10.4.0` gerekti; yeni Pillow sürümü kare okumayı bozuyordu.
- **Sonuç:** İki kez GPU belleği yetmedi: 1 M ile 3.800. adımda, 800 bin + ölçek düzenlileştirmesi 0,05 ile de durdu. Deney bırakıldı.
- Betikler `scripts/hafta07/hat_e4.py`, `colab_e4_hucre.py`, `e4_karsilastir.py`; çıktılar Drive `derslik4_e4/`.

### Netlik tanısı (14.11; hipotez, kanıtlanmadı)
1. **Eğitim az:** 30.000 adım sabitken kare sayısı arttıkça LPIPS kötüleşiyor (300 kare 0,15; 900 kare 0,20; 1350 kare 0,30). Ayrıca splatfacto'nun eşikleri orijinal 3DGS'ten gevşek.
2. **Poz ve rolling shutter hatası:** yeniden izdüşüm hatası 1,3 px.
3. **Çekim çözünürlüğü:** 0,5× lens ile 1080p ≈ 15 piksel/derece (Quest 3 ≈ 25).

Bu tanı üzerine, beğenilen SuperSplat sahnelerinin aracı olan Spirula Studio'ya geçildi.

---

## 3. Spirula Studio'ya geçiş ve eski hatla karşılaştırma

### 3.1 Spirula nedir, nasıl kuruldu
- **Spirula Studio**, sürüm v2026.11.12 (GitHub `harry7557558/spirula-studio`). Hazır Ubuntu Vulkan sürümü Colab'da çalıştırıldı.
  - Kurulum hilesi: Vulkan ICD dosyası `libEGL_nvidia.so.0`'ı göstermeli; GLX ile çalışmıyor.
- **Spirula hattı:**
  - `sam extract --adaptive`: hareket hızına göre kare aralığı ayarlıyor, her pencerede en net kareyi seçiyor. 12 karede bir, ölçek 0,5 (1080p), JPEG 95.
  - `sfm auto --data-type video --quality high`: iki video parçası ayrı sıra olarak veriliyor, tek kamera.
  - `train 3dgs --quality ultra --calib-correction accurate --floater-suppression mild`, test için her 10. kare ayrılıyor.
- **Betikler:** `scripts/hafta07/hat_spirula.py` (sınıf), `hat_spirula_koridor.py` (koridor + ortak SfM). Defter Drive `Spirula_Deneme.ipynb`.

### 3.2 Yöntem farkları
| Aşama | Eski hat (hafta 4–6) | Spirula |
|---|---|---|
| Kare seçimi | Kendi betiğimiz: eşit pencere, hareket eşiği, en net kare | `sam extract --adaptive`: hızlı harekette daha sık kare, pencerenin en neti |
| SfM | COLMAP 4.2.1, LoMa + sıralı/döngü + incremental | Kendi SfM'i (COLMAP biçiminde), GPU ile görüntü çifti seçimi, sıralı + döngü |
| Eğitim | nerfstudio splatfacto, 30.000 adım | Kendi 3DGS motoru (Vulkan), **80.000 adım** (`ultra`) |
| Gaussian çoğaltma | Klasik böl/kopyala, belli adımda durur | Gelişmiş çoğaltma + MCMC benzeri yeniden kullanım: sönük Gaussian'lar hatanın yüksek olduğu yere taşınıyor, sayı sınırı aşılmıyor |
| Kayıp | L1 + SSIM | L1 + bulanıklığa toleranslı SSIM |
| Renk/pozlama | (H2) bilateral grid | Bilateral grid (PPISP) + kare başına pozlama ve vinyet modeli |
| Kamera hatası | Yok | Rolling shutter ve poz hatası için her kareyi büken düzeltme (`calib-correction accurate`) |
| Havada asılı Gaussian | Yok | `floater-suppression` |

### 3.3 Süre ve kaynak (Colab L4, sınıf)
| Aşama | Eski hat (06.11, 1500 kare) | Spirula (14.11, 1449 kare çıkarıldı, 1380 kayıtlı) |
|---|---:|---:|
| Kurulum | 28 dk (COLMAP kaynaktan derleme) | ~1 dk (hazır sürüm indirme) |
| Video analizi + kare çıkarma | 16,0 + 8,3 dk | 3,4 dk |
| SfM (özellik + sözlük ağacı + eşleştirme + mapper) | 23,2 + 26,6 + 24,0 + 203,7 = **277,5 dk** | **9,6 dk** |
| Eğitim | 30,3 dk (30k; H2'de 103 dk) | 144 dk (80k, 3 M Gaussian). 800 bin sınırla ~85 dk |
| **Toplam** | **~6 sa** (H2 ile ~7 sa) | **~2,6 sa** (800 bin sınırla ~1,7 sa) |
| Bellek | VRAM 3,7–12,4 GB, RAM 25,8 GB (H2'de 49,8 GB, 52 GB sınırına yakın) | VRAM ~1,8 GB |
| Gaussian | 414 bin (H2 367 bin; 1440p big 1,11 M) | 3 M sınırı (sonra 800 bin) |

Koridor: eski hatta SfM 49 dk + 1440p big + H2 eğitimi 112,8 dk. Spirula'da SfM ~15 dk (LoMa özellikleriyle tek model, 247/247 kare, 1,11 px) + eğitim 67 dk.

### 3.4 Kalite ölçümleri (gerçek test karelerine göre)
| Model | Test kare | PSNR renk düzeltmeli (dB) | SSIM | LPIPS (düşük iyi) | Gaussian |
|---|---:|---:|---:|---:|---:|
| Sınıf, eski 1080p (taban) | 150 | 26,10 | 0,882 | 0,301 | 414 bin |
| Sınıf, eski 1080p H2 | 150 | 25,84 | 0,882 | 0,293 | 367 bin |
| Sınıf, eski 1440p big H2 | 150 | 25,63 | 0,880 | 0,321 | 1,11 M |
| **Sınıf, Spirula ultra** | 138 | 25,60 (cc) / 28,88 (hizalı + cc) | 0,848 (cc) / 0,884 (hizalı + cc) | 0,285 (cc) / 0,278 (hizalı + cc) | 3,0 M |
| Koridor, eski 1440p big H2 | 42 | 26,09 | 0,893 | 0,300 | 1,37 M |
| **Koridor, Spirula ultra** | 25 | 27,69 (cc) / 29,54 (hizalı + cc) | 0,853 / 0,875 | 0,240 / 0,240 | 3,0 M |

Ham (düzeltmesiz) değerler: Spirula sınıf PSNR 23,61, SSIM 0,846, LPIPS 0,298; koridor 25,64 / 0,852 / 0,247. Eski sınıf tabanı ham 25,53.

**Karşılaştırma uyarıları (rapora mutlaka yazılmalı):**
- Test kareleri aynı değil. Eski hatta 1500 karenin her 10.'u; Spirula'da 1380 karenin her 10.'u, ayrıca kare seçimi farklı.
- Renk düzeltmenin tanımı farklı: nerfstudio "renk düzeltmeli" ile Spirula "cc" aynı yöntem değil. Spirula'nın "hizalı + cc" ölçümü ayrıca küçük kamera hizalamasını da düzeltiyor.
- Yani sayılar yaklaşık. Ölçülere göre Spirula eski hattan **açıkça iyi değil**: PSNR ve SSIM benzer ya da biraz düşük, LPIPS biraz daha iyi.
- Unity'deki görsel değerlendirmede ise Spirula modelleri belirgin şekilde daha net bulundu (kullanıcı gözlemi). Bu bir çelişki değil: ölçülen kareler çekim rotasının üstünde, VR'da bakılan açılar farklı.

### 3.5 Avantajlar ve dezavantajlar
**Avantajlar**
- Toplam süre yarıdan az (SfM ~29 kat hızlı). Kurulum derleme gerektirmiyor.
- Bellek düşük: VRAM ~1,8 GB. Eski hatta H2 RAM sınırına dayanıyordu; E4 ve 1440p denemeleri bellek yüzünden düştü.
- Gaussian sayısı doğrudan sınırlanabiliyor ve sınırlı eğitim kaliteyi iyi koruyor (bölüm 6). FPS hedefi için kritik.
- Yerleşik pozlama ve kamera hatası düzeltmesi, havada asılı Gaussian bastırma, yapay zekâ derinlik/normal denetimi, devam ettirilebilir kayıt.
- Unity'de görsel olarak daha net (kullanıcı gözlemi).

**Dezavantajlar**
- Ölçülen PSNR ve SSIM eski hattan iyi değil.
- 3 M Gaussian'lık varsayılan "ultra" modeller çok yavaş (M2'de 16,5 FPS); mutlaka sınırlı eğitim gerekiyor.
- Kapalı kutu sayılır: kaynak kodu inceleyemediğimiz için bazı davranışları (mip dışa aktarımı vb.) deneyerek doğruladık.
- Başsız çalışmada eğitim bitince süreç kapanmıyor, betikle durdurmak gerekiyor.
- Sabit Gaussian bütçesi az görülen bölgelerde yayvan, bulanık Gaussian bırakabiliyor (kürsü önü, bölüm 9). Bu bir tahmin; eski hatta bu bölgede bu bozulma görülmemişti.

---

## 4. Sınıf ve koridorun birleştirilmesi
- **Hedef çerçeve:** Eski metrik Unity çerçevesi. Metre biriminde, zemin y=0, ölçek mezura ölçümüyle 212,51 cm/birim. Eski çarpışma kutuları ve kapı kutusu aynı koordinatlarda geçerli.
- **Sınıf:** Spirula kamera yolu eski kamera yoluna oturtuldu (yaw 0–355° tarandı, yol medyanı 8,1 cm). Ardından Gaussian ICP yapıldı; eski modele medyan uzaklık **2,2–2,3 cm**.
  - İlk iki deneme başarısızdı: ortak modelden ve kapsamdan alınan ilk kestirimle ICP 25–29 cm'de kaldı. Kamera yolu eşleştirmesi bunu çözdü.
- **Koridor:** Sınıf + koridor ortak SfM'iyle (1544 kare, 0,75 px) taşındı. Ardından kapıya 10 m'lik bölgede eski koridora ICP ile ince ayar yapıldı: **3,6–4,0 cm**.
- **K3 kapısı:** Koridor modelinden açık hâliyle alındı. Sınıftaki kapalı kanat kutu içinde silindi.
- **Kırpma kuralları (16.11, kullanıcı isteği):**
  - Sınıfa ait her şey (duvarlar, K3 dışındaki kapılar) **sınıf modelinden** geliyor.
  - Sınıf modelinin pencereden görünen dış kısmı kırpıldı. Güney kenarı duvar yoğunluğundan bulundu; yüzdelik yöntem 5 m dışarı taşıyordu.
  - Koridor modelinden yalnız **asansör önü → K3** kamera yolunun iki yanından 2 m'lik şerit ve K3 kutusu alındı. Uzaktan görünen bulanık kısımlar atıldı.
- **Temizlik:** opaklık < 0,05, 1 m'den büyük Gaussian, iğne biçimli ve yalnız kalmış Gaussian'lar atıldı.
- **Betik:** `scripts/hafta07/birlestir_spirula.py`. Ortam değişkenleri: `ETIKET` (hangi eğitim koşusu), `CIKIS_EK` (çıktı adı), `R_KOR` (şerit genişliği). Her çıkışta kontrol görseli `kontrol_birlestir*.png` üretiliyor.

---

## 5. FPS optimizasyonu: araştırma (2025–2026 yöntemleri)
| Grup | Yöntem | Durum |
|---|---|---|
| Sabit bütçeyle eğitim | Confidence-Aware Densification (arXiv 2610.13541, Eki 2026), Natural Selection (2511.16980): sıkı bütçede "büyüt + buda" zayıf, baştan sabit bütçe daha iyi | **Uygulandı (Spirula `--cap-max`), en iyi sonuç** |
| PLY'yi birleştirerek küçültme | NanoGS (ECCV 2026, eğitimsiz), GHAP (2025, optimal taşıma) | Denenmedi |
| Unity tarafı | UnityGaussianSplatting 2.0 (Kas 2026): Stochastic kip, ~104 bayt/Gaussian | **Ölçüldü** (bölüm 7) |
| VR çatalı | ninjamode/Unity-VR-Gaussian-Splatting (iki gözü tek geçişte çizme, foveated rendering) | Denenmedi |
| Uymayanlar | Speedy-Splat (kendi eğitim kodu gerekiyor), SPZ/SOG sıkıştırma (FPS'i değil dosya boyutunu küçültüyor), LOD sistemleri (şehir ölçeği için) | — |

---

## 6. FPS optimizasyonu: uygulanan yöntemler ve sonuçlar

### 6.1 Görünürlük budaması + SH düşürme (15.11, `budama_sh.py`)
- **Yöntem:** Her Gaussian'ın 10.107 bakıştaki en büyük katkısı (piksel) hesaplandı: 1627 SfM kamerası + 530 noktada 16 VR bakışı (göz hizası 1,6 m). Katkısı 4 pikselin altında kalanlar atıldı.
- **Sonuç:** 4,46 M → **2,69 M** Gaussian. Tam modelle karşılaştırıldığında 42,2 dB, görsel fark yok.
- SH derecesini düşürmek görüntüyü bozdu: SH1 29,2 dB, SH0 27,2 dB; kürsü çevresinde leke çıktı. FPS kazancı da sağlamadı.

### 6.2 Yöntem 1 / Y1: önem budaması + kısa ince ayar (15.11, `hat_yontem1.py`)
- **Yöntem:** LightGaussian önem skoru ile sınıf 800 bin, koridor 600 bin Gaussian tutuldu. Ardından Spirula ile 10.000 adım ince ayar yapıldı.
- **Sonuç:** PSNR korundu, LPIPS 0,05 kötüleşti. Tahtadaki yazı ve ince ayrıntılar kayboldu.

### 6.3 B1: baştan sabit bütçeyle eğitim (16.11, `hat_butce.py`)
- **Yöntem:** Aynı veri ve ayarlar, yalnız `--cap-max`: sınıf 800 bin (Y1 ile aynı sayı), koridor 400 bin.
- Colab oturumu, hücre çalışmadığı için boşta sayılıp %85'te kapandı. Drive'daki 70.000. adım kaydından `--resume` ile sürdürüldü; ~45 dk kayıp.

### 6.4 B2: B1 + ek netlik ayarları (17.11, `hat_b2.py`)
- **Yöntem:** B1'e şunlar eklendi:
  - `spirula geometry --depth`: yapay zekâ (MoGe) ile kare başına derinlik ve yüzey yönü haritası. Sınıf 9,9 dk, koridor 1,8 dk.
  - `--depth-supervision-weight 0.02` (normal denetimi varsayılan değerinde)
  - `--calib-warp-parallax 1`, `--primitive mip`, `--view-sampling deficit`
  - `--floater-suppression moderate` (B1'de mild)
- **Süre:** sınıf eğitimi 93,8 dk, koridor 33,8 dk, toplam 148,5 dk.

### 6.5 Kalite tablosu (gerçek test kareleri; sınıf 138, koridor 25 kare)
| Model | Gaussian | PSNR | SSIM | LPIPS | PSNR (hizalı + cc) |
|---|---:|---:|---:|---:|---:|
| Sınıf asıl (Spirula ultra) | 3,0 M | 23,61 | 0,846 | 0,298 | 28,88 |
| Sınıf Y1 | 0,8 M | 23,93 | 0,842 | 0,352 | 26,90 |
| Sınıf B1 | 0,8 M | 23,55 | 0,846 | 0,313 | 28,70 |
| Sınıf B2 | 0,8 M | 23,27 | 0,844 | 0,318 | 28,44 |
| Koridor asıl | 3,0 M | 25,64 | 0,852 | 0,247 | 29,54 |
| Koridor Y1 | 0,6 M | 25,57 | 0,861 | 0,297 | 28,81 |
| Koridor B1 | 0,4 M | 25,58 | 0,859 | 0,298 | 29,22 |
| Koridor B2 | 0,4 M | 24,87 | 0,857 | 0,305 | 28,63 |

- **B1 ve Y1 aynı Gaussian sayısında:** Baştan sınırlı eğitim, Y1'in kaybettiği ayrıntının (LPIPS) ~%70'ini geri getirdi. Hizalı + cc PSNR'da 3 M'lik modelden yalnız 0,18 dB geride.
- **B2 test karelerinde B1'den biraz geride**, ama Unity'de görsel olarak daha temiz (bölüm 7). Düzenlileştirme rota üstündeki karelere uyumu biraz düşürüyor; rota dışı bakışları ölçen bir test karesi yok.

### 6.6 Birleşik modeller (Drive `spirula_birlesik/`)
| Dosya | Gaussian | MB | Not |
|---|---:|---:|---|
| `birlesik_spirula_unity.ply` | 4.455.645 | 1105 | Tam (3 M + 3 M, temizlik sonrası), eski kırpma |
| `birlesik_spirula_budanmis_sh3_unity.ply` | 2.685.518 | 666 | Görünürlük budaması |
| `birlesik_spirula_budanmis_sh1/sh0_unity.ply` | 2.685.518 | 279 / 183 | SH düşürülmüş; görsel bozuk |
| `birlesik_spirula_y1_unity.ply` | 869.402 | 216 | Y1 |
| `birlesik_spirula_b1_unity.ply` | 969.853 | 240 | B1, eski kırpma |
| `birlesik_spirula_b1k_unity.ply` | 856.700 | 212 | B1, yeni kırpma |
| **`birlesik_spirula_b2k_unity.ply`** | **908.791** | **225** | **B2, yeni kırpma. Önerilen** |

Her birleştirmenin ayrı sınıf/koridor dosyaları (`sinif_spirula_*`, `koridor_spirula_*`), `birlestir*.json` (dönüşümler ve temizlik sayıları) ve `kontrol_birlestir*.png` aynı klasörde.

---

## 7. Unity ölçümleri (MacBook Air M2, 1920×1080, Player build)
- **Yöntem:** vSync kapalı. 5 sabit kamera pozu; her pozda 2 sn ısınma + 300 kare.
- Üç tur yapıldı (16, 17 ve 18.11). Turlar arası fark %1–7 olduğu için karşılaştırmalar aynı tur içinde yapıldı.
- Tam rapor: `experiments/hafta-07_optimizasyon/RAPOR_GS_FPS_TOPLU.md`. Ham veri, ekran görüntüleri ve ölçüm kodu Mac'te `tasarım_unity/Assets/FPSOlcum/` klasöründe.

### 7.1 Tur 1: darboğaz analizi (eklenti 1.1.1, Very High asset)
| Model | Gaussian | Ölçek 1,0 | 0,7 | 0,5 | En ağır poz (1,0) |
|---|---:|---:|---:|---:|---:|
| TAM | 4,46 M | 16,5 | 18,3 | 19,3 | 13,2 |
| BUD | 2,69 M | 24,7 | 28,5 | 30,5 | 18,6 |
| Y1 | 0,87 M | 49,4 | 62,7 | 76,0 | 36,8 |

- Kare süresi ≈ 10,4 ms + Gaussian milyonu başına 11,3 ms (ölçek 1,0).
- İç çözünürlüğü yarıya indirmek (piksel sayısı 4 kat azalır) TAM'da FPS'i yalnız 1,17 kat artırdı.
- SH1/SH0 kazanç sağlamadı. Her 4 karede bir sıralama %4–10 kazandırdı.

### 7.2 Tur 2: eklenti karşılaştırması (Y1, ölçek 1,0, aynı oturum)
| Ayar | 5 poz ort. FPS | Poz 2 FPS |
|---|---:|---:|
| 1.1.1 Very High | 52,9 | 39,2 |
| 1.1.1 Medium | 59,0 | 42,3 |
| 2.0 Sorted Blended | 62,2 (+%18) | 44,2 |
| 2.0 Stochastic + Reprojected | 70,7 (+%34) | 50,0 |
| 2.0 Stochastic + None | 72,1 | 52,2 (görüntü gürültülü, kullanılamaz) |

### 7.3 Tur 2–3: modeller (eklenti 2.0)
| Model | Ayar | Ölçek | 5 poz ort. FPS | Poz 2 FPS |
|---|---|---:|---:|---:|
| Y1 | Sorted | 1,0 / 0,7 | 62,2 / 84,8 | 44,2 / 60,7 |
| B1K | Sorted | 1,0 / 0,7 | 77,3–78,4 / 99,1 | 49,8–50,2 / 65,7 |
| **B2K** | Sorted | 1,0 / 0,7 | **78,9 / 99,0** | 54,1 / 67,3 |
| B2K | Stochastic + Reprojected | 1,0 | 86,7 | 55,0 |

- B2K, B1K'den %6 daha fazla Gaussian'a rağmen aynı hızda; en ağır pozda %8 daha hızlı. Olası neden: havada asılı Gaussian bastırması üst üste binen yarı saydam Gaussian'ları azaltıyor (doğrulanmadı).

### 7.4 Görsel değerlendirme (Unity ekran görüntüleri)
- **Tahta:** B1K'de tahtanın üstünde ve önünde koyu, mavimsi lekeler var. **B2K'de tamamen gitmiş.** Y1'de tahta temiz ama yazı okunmuyor.
- **Kürsü:** B1K ve B2K'de kürsü, Y1'den keskin; logo okunuyor. Kürsü önünde ve zeminde bozulmalar üç modelde de var; B2K'de biraz azalmış.
- **B2K'ye özgü sorunlar:** Poz 3'te kapı yanındaki duvarda daha büyük koyu leke, kapı açıklığı siyah. İnce yazılar hafif yumuşak.
- **Stochastic kipi:** Reprojected filtresiyle sabit kamerada görüntü Sorted'a çok yakın. Filtresiz (None) kullanılamaz.

---

## 8. Ek kontroller (18.11, eğitimsiz; `scripts/hafta07/mip_floater.py`)
- **Mip dışa aktarımı:** PLY'ler Unity eklentisiyle aynı standart 3DGS çizimiyle (gsplat) çizildi ve Spirula'nın kendi çizimiyle karşılaştırıldı. B1 (3dgs) **24,09 dB**, B2 (mip) **24,11 dB**, 46 test karesi.
  - Uyum aynı: mip ile eğitilen model Unity'de eğitimdeki gibi görünüyor.
  - İki modelde de görülen 24 dB'lik genel fark büyük olasılıkla mercek bozulması ve kare başına bükmeden kaynaklanıyor; bu düzeltmeler gsplat çiziminde yok.
- **Kürsü çevresi temizliği:** Kürsünün 2,5 m çevresindeki 27 bin Gaussian'dan açıya göre rengi çok değişen, soluk ve yüzeyden kopuk olanlar üç sertlik düzeyinde silindi (658 / 2.686 / 3.404).
  - Görüntü değişmedi. Kürsüyü gören 11 gerçek test karesinde PSNR düştü (kürsü çevresi 23,86 → 23,59 dB).
  - **Sonuç:** Bozulma havada asılı Gaussian'lardan değil, kameranın yaklaşmadığı (az görülmüş) zemin ve kürsü önünde öğrenilmiş yayvan Gaussian'lardan kaynaklanıyor. Silme uygulanmadı.
  - Görseller: `experiments/hafta-07_optimizasyon/kursu_duzeyler.png`, `mip_karsilastirma.png`.

---

## 9. Ek araştırma: Amazon Prime 360 ve Difix3D+
- **Prime 360** (Prime Video, NBA yayınları, Ekim 2026):
  - Sahanın çevresinde eş zamanlı çeken çok sayıda yüksek çözünürlüklü kamera var. Her oyun AWS'de 3D sahne olarak yeniden kuruluyor.
  - Son kareler bir difüzyon modeliyle tek tek üretiliyor; "cam gibi" görüntü bu adımdan geliyor.
  - Gaussian splatting kullandığı iddia ediliyor, ama Amazon doğrulamadı.
  - Çıktı önceden hesaplanmış 2D video; gerçek zamanlı, gezilebilir VR sahnesi değil.
  - Kaynaklar: [SVG](https://www.sportsvideo.org/2026/10/23/prime-video-tips-off-second-nba-season-with-ai-driven-prime-360-photorealistic-virtual-camera-system/), [GeekWire](https://www.geekwire.com/2026/amazons-nba-coverage-adds-prime-360-ai-replays-that-fly-the-camera-through-the-action/), [inceleme](https://aguywithascarf.substack.com/p/love-this-nba-prime-360-videos-deep).
- **Bize çıkarımlar:**
  - 4DGS gereksiz; sahnemiz durağan.
  - Her kareyi difüzyonla çizmek VR'da 72 FPS'te mümkün değil.
  - Uyarlanabilir yöntem: **Difix3D+** (NVIDIA, CVPR 2025, kod açık, gsplat desteği var, [GitHub](https://github.com/nv-tlabs/Difix3D)). Az görülen bakışlardan model görüntüsü çiziyor, difüzyon modeli bunları temizliyor, model de temizlenen görüntülerle yeniden eğitiliyor. Netlik modelin kendisine geçtiği için VR'da ek maliyeti yok.
  - Riskler: Spirula'dan gsplat'a uyarlama gerekiyor ve difüzyon gerçekte olmayan ayrıntı uydurabilir.

---

## 10. Karşılaşılan sorunlar ve çözümler
| Sorun | Çözüm / durum |
|---|---|
| E4: MCMC + antialiased'da GPU belleği yetmedi | Deney bırakıldı |
| nerfstudio 1.1.5'te MCMC yok; yeni Pillow kare okumayı bozuyor | Ana dal + `pillow==10.4.0` |
| Colab'da Vulkan aygıtı görünmedi | ICD dosyasını `libEGL_nvidia.so.0`'a yönlendirme |
| Spirula eğitimi bitince süreç kapanmıyor (görüntüleyici açık kalıyor) | `metrics.json` oluşunca betik SIGINT gönderiyor |
| Colab CPU çalışma zamanında 12 GB RAM yetmedi (birleştirme) | L4'e geçildi (52 GB) |
| Birleştirmede ilk kestirimle ICP 25–29 cm'de kaldı | Kamera yolu eşleştirmesi, 2,3 cm |
| Drive'a aynı adla yüklenen dosyayı Colab eski sürümüyle okudu | Yeni adla yükleme + içerik işaretiyle doğrulama |
| **Colab, hücre çalışmadığı için oturumu boşta sayıp kapattı** (B1 %85'te) | Kayıttan `--resume`; başlatma hücresi artık iş bitene kadar bekliyor |
| Her yeni Colab oturumunda Drive izni ve ilk denemede "mount failed" | Kullanıcı onaylıyor, hücre yeniden çalıştırılıyor |
| Koridor SfM'i SIFT ile 3 parçaya bölündü | LoMa özellikleriyle tek model (247/247) |
| Birleştirmede sınıf kutusu: yüzdelik güneyde 5 m taştı, yoğunluk yöntemi doğuda 1 m içeri kaçtı | Güney için yoğunluk, x için yüzdelik |
| Mac'te disk dolu (9,6 GB boş, proje 24 GB) | Unity 2.0 testi için hafif proje kopyası |
| Unity MCP'nin komut aracı eklenti koduna erişemiyor | Menü öğeleri ve batchmode build ile çözüldü |

---

## 11. Açık konular / sonraki adımlar
1. **Hedef cihazda ölçüm (en önemli):** RTX 2060 laptop + Quest 2 (Link), eklenti 2.0 (VR yolunu yazar test etmemiş), B2K. VR'da Sorted ile Stochastic + Reprojected karşılaştırılmalı. Unity'nin laptopta kurulu olması gerekmiyor; Mac'ten Windows build alınabilir.
2. **Kürsü çevresi:** Bu bölgenin yakından yeniden çekimi (en sağlamı) ya da Difix3D+.
3. **Poz 3'teki kapı yanı koyu leke ve siyah kapı açıklığı (B2K):** Nedeni araştırılmadı.
4. **Koridor:** Daha ayrıntılı yeniden çekim planlanıyor (bu hafta yapılamadı).
5. **Denenmeyenler:**
   - Yüksek çözünürlükle eğitim (1440p/4K kare)
   - NanoGS/GHAP ile birleştirerek küçültme
   - ninjamode VR çatalı
   - Stochastic kipin hareketli kamerada testi
   - Bellek ölçümü
6. **Tahtadaki yazı:** Hiçbir modelde ~9 m'den okunmuyor. Yakından (<3 m) görüntü alınmadı.

---

## 12. Dosyalar ve konumlar

### Drive `Hafta 7 Çalışmaları/`
| Yol | İçerik |
|---|---|
| `README.md`, `rapor_17-11-2026.md` | Klasör açıklaması, 17.11 ara raporu |
| `Spirula_Deneme.ipynb` | Tüm Spirula koşularının Colab defteri |
| `betikler/` | Koşularda kullanılan betikler (`eski_surumler/` önceki sürümler). Güncel ve yolları doğru sürümler repoda `scripts/hafta07/` klasöründe |
| `derslik4_e1/`, `derslik4_e4/` | E1 ve E4 çıktıları, günlükleri |
| `spirula_sinif/` | `sparse/` (Spirula SfM), `outputs/sinif_ultra` (3 M), `sinif_y1`, `sinif_b1`, `sinif_b2`. Her biri: `metrics.json`, `config.json`, `scene_transform.json`, test görüntüleri `eval-gt-*.png` / `eval-render-*.png`, `step-*/splat.ply` |
| `spirula_koridor/` | `sparse_koridor/`, `sparse_ortak/` (hizalama için ortak SfM), `outputs/koridor_ultra`, `koridor_y1`, `koridor_b1`, `koridor_b2` |
| `spirula_birlesik/` | Birleşik Unity modelleri (bölüm 6.6), `birlestir*.json`, `kontrol_birlestir*.png`, `birlestir.log`, `yontem1/`, `b1/`, `b2/` (günlükler, `ozet.json`), `mip_floater/` (bölüm 8) |

Hafta 6'da kalan girdiler (`Hafta 6 Çalışmaları/`): videolar, `derslik4_cekim2/` (eski hattın kareleri ve SfM'i), `derslik4_koridor/logs/` (`kapi.json`, `hizalama.json`), `birlesik/` (eski metrik birleşik model), `betikler_koridor/` (`unity_ply.py`).

### Repo
| Yol | İçerik |
|---|---|
| `scripts/hafta07/hat_spirula.py`, `hat_spirula_koridor.py` | Spirula sınıf / koridor hattı (kare, SfM, eğitim) |
| `scripts/hafta07/birlestir_spirula.py` | Birleştirme, kırpma, temizlik |
| `scripts/hafta07/budama_sh.py` | Görünürlük budaması + SH düşürme |
| `scripts/hafta07/hat_yontem1.py` | Y1 (önem budaması + ince ayar) |
| `scripts/hafta07/hat_butce.py`, `hat_b2.py` | B1 ve B2 eğitim hatları |
| `scripts/hafta07/mip_floater.py` | Mip ve kürsü kontrolleri |
| `scripts/hafta07/e1_*.py`, `hat_e1.py`, `hat_e4.py`, `colab_e4_hucre.py`, `e4_karsilastir.py`, `spirula_vulkan_sinama.py` | E1, E4, Spirula sınaması |
| `experiments/hafta-07_optimizasyon/sonuclar_spirula_birlestirme.md` | Tüm koşuların ayrıntılı sonuç günlüğü |
| `experiments/hafta-07_optimizasyon/RAPOR_GS_FPS_TOPLU.md` | Unity FPS ve görsel ölçüm raporu (3 tur) |
| `experiments/hafta-07_optimizasyon/kontrol_birlestir_b1k.png`, `kursu_duzeyler.png`, `mip_karsilastirma.png` | Rapor için görseller |

### Mac (Unity)
- `tasarım_unity/tasarım_unity/Assets/FPSOlcum/`: ölçüm kodu, sahne, `sonuclar.json`, `sonuclar2.json`, `sonuclar_b2k.json`, ekran görüntüleri `ekran/` ve `ekran2/`. Yan yana karşılaştırma görselleri de burada: `karsilastirma_*.png`, `b2k_*.png`.
- `tasarım_unity/tasarım_unity_UGS2/`: eklenti 2.0'lı kopya proje ve build.

### Rapor için önerilen görseller
- `kontrol_birlestir_b1k.png`: birleşik model üstten görünüm, koridor yolu, sınıf kutusu.
- Mac `ekran2/b2k_tahta.png`, `b2k_kursu.png`, `karsilastirma_kursu.png`: model karşılaştırmaları.
- `kursu_duzeyler.png`: kürsü temizlik denemesi.
- FPS grafiği için veri bölüm 7'deki tablolarda: Gaussian sayısına karşı FPS, eklenti karşılaştırması.
