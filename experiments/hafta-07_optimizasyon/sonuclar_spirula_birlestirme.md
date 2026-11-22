# Spirula sınıf + koridor birleştirme ve FPS optimizasyonu (15.11.2026)

Betikler: `scripts/hafta07/birlestir_spirula.py`, `scripts/hafta07/budama_sh.py` (Colab L4, eğitim yok).
Çıktılar: Drive `Hafta 7 Çalışmaları/spirula_birlesik/`.

## Birleştirme
- Çerçeve: eski birleşik Unity çerçevesi (metre, zemin y=0, 212,51 cm/birim mezura ölçeği). Eski çarpışma kutuları ve kapı kutusu aynı koordinatlarda geçerli.
- Sınıf: kamera yolu eski kamera yoluna oturtuldu (yol medyanı 8,1 cm), sonra Gaussian ICP. Eski modele medyan uzaklık **2,3 cm**.
- Koridor: ortak SfM ile taşındı, kapıya 10 m'lik bölgede eski koridora ICP ile ince ayar yapıldı (medyan 4,0 → 3,8 cm; düzeltme 0,29°, 2,1 cm, ölçek 0,997).
- K3 kapısı koridor modelinden alındı, yani açık. Sınıftaki kapalı kanat kutuyla silindi (kontrol: `kontrol_birlestir.png`).
- Temizlik: eski eşikler. Sınıf 2,99 M → 2,52 M, koridor 3,00 M → 1,94 M (kamera yolundan 15 m ötesi 169 bin). Toplam **4,46 M Gaussian, 1105 MB** (`birlesik_spirula_unity.ply`).
- İlk iki deneme başarısızdı: ortak modelden ve kapsama oranından alınan ilk kestirimle ICP 25–29 cm'de kaldı. Kamera yolu eşleştirmesi bunu çözdü.

## Optimizasyon (yöntem 2: görünürlük budaması, yöntem 3: SH)
Skor: Her Gaussian'ın 10.107 bakıştaki en büyük katkısı (piksel). Bakışlar 1627 SfM kamerası (yarı çözünürlük) ve 530 noktada 16 VR bakışı (göz hizası 1,6 m, 100° görüş). Kalite ölçümü 60 bakışta, tam modelin çizimine göre PSNR ile yapıldı (gerçek kareye göre değil).

| Eşik (px) | Atılan | Kalan | Tam modele göre PSNR (dB) |
| ---: | ---: | ---: | ---: |
| 1 | 622.873 (%14,0) | 3,83 M | 50,2 |
| 2 | 1.140.476 (%25,6) | 3,32 M | 46,1 |
| **4 (seçildi)** | 1.770.127 (%39,7) | **2,69 M** | 42,2 |

| Dosya | Gaussian | MB | Tam modele göre PSNR (dB) |
| --- | ---: | ---: | ---: |
| `birlesik_spirula_unity.ply` (tam) | 4,46 M | 1105 | — |
| `birlesik_spirula_budanmis_sh3_unity.ply` | 2,69 M | 666 | 42,2 |
| `birlesik_spirula_budanmis_sh1_unity.ply` | 2,69 M | 279 | 29,2 |
| `birlesik_spirula_budanmis_sh0_unity.ply` | 2,69 M | 183 | 27,2 |

- Seçim kuralı: 35 dB'yi geçen en büyük eşik. 4 px seçildi ve görselde tam modelden ayırt edilmiyor (`kontrol_budama.jpg`; satırlar sırasıyla tam, budanmış SH3, SH1, SH0).
- SH düşürmenin görüntüye etkisi büyük: kürsü çevresinde leke ve renk kayması oluşuyor. Spirula modeli görünüşü kısmen yöne bağlı renge (SH) yüklemiş. Önerilen dosya **budanmış SH3**. SH1 yalnız FPS yine yetmezse denenmeli.
- FPS ölçülmedi; Unity'de (MacBook) ölçülecek. Unity eklentisinin bellek kullanımı Gaussian başına SH3'te 60, SH1'de 36 bayt.

## Yöntem 1: önem tabanlı budama + Spirula ince ayarı (15.11.2026, `scripts/hafta07/hat_yontem1.py`)
- Önem skoru (LightGaussian'ın küresel önemi): eğitim kameralarındaki karıştırma ağırlıklarının toplamı × hacim^0,1. Sınıfta en iyi 800 bin, koridorda en iyi 600 bin Gaussian tutuldu.
- İnce ayar: `spirula train --init-ply`, asıl ayarlarla aynı (ultra, calib accurate, floater mild, aynı test bölmesi), `--cap-max` = bütçe, 10.000 adım. Kareler aynı ayarlarla yeniden çıkarıldı, seyrek modeldeki adların hepsi diskte bulundu.
- Süre (L4): sınıf 18,5 dk (eğitim ~10 dk + test), koridor 6,5 dk, hat toplamı 38 dk.

| Model | Gaussian | PSNR | SSIM | LPIPS-alex | PSNR (hizalı + renk düzeltmeli) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sınıf asıl | 3,0 M | 23,61 | 0,846 | 0,298 | 28,88 |
| Sınıf yöntem 1 | 0,8 M | 23,93 | 0,842 | 0,352 | 26,90 |
| Koridor asıl | 3,0 M | 25,64 | 0,852 | 0,247 | 29,54 |
| Koridor yöntem 1 | 0,6 M | 25,57 | 0,861 | 0,297 | 28,81 |

Değerler gerçek test karelerine göre ölçüldü (sınıf 138, koridor 25 kare). Ham PSNR ve SSIM aynı düzeyde kaldı. LPIPS 0,05 kötüleşti: ince doku yumuşadı.
- Birleştirme (ETIKET=y1): sınıf ICP medyanı 2,87 cm, koridor kapı çevresinde 4,0 cm. Opaklık < 0,05 temizliği sınıfta 267 bin Gaussian attı; ince ayar sonrası çok sayıda soluk Gaussian kalmıştı. Sonuç `birlesik_spirula_y1_unity.ply`: **869 bin Gaussian, 216 MB**. Tam birleşik model 4,46 M Gaussian ve 1105 MB'tı.
- Kapı kontrol görseli `kontrol_birlestir_y1.png` üretildi, ama bu oturumda açılamadı. Kapı kutusu öncekiyle aynı; kutuda koridordan 11.579 Gaussian tutuldu.

## Unity FPS ölçümü (16.11.2026, MacBook Air M2 8 GPU çekirdeği, Unity 6000.1 URP 17.1 Metal, UnityGaussianSplatting 1.1.1, asset Float32 "Very High")
Player build, 1920×1080, vSync kapalı, 5 sabit poz × 300 kare. Ham veri Mac'te `Assets/FPSOlcum/sonuclar.json`.

| Model | Gaussian | Ölçek 1,0 | 0,7 | 0,5 | En ağır poz (2), 1,0 |
| --- | ---: | ---: | ---: | ---: | ---: |
| TAM | 4,46 M | 16,5 | 18,3 | 19,3 | 13,2 |
| BUD (SH3) | 2,69 M | 24,7 | 28,5 | 30,5 | 18,6 |
| Y1 | 0,87 M | 49,4 | 62,7 | 76,0 | 36,8 |

- Darboğaz Gaussian sayısı: kare süresi ≈ 10,4 ms + 11,3 ms/milyon (ölçek 1,0), ≈ 6,5 + 10,8 ms/milyon (ölçek 0,7). Pikseli 4 kat azaltmak TAM'da yalnız 1,17 kat FPS getiriyor.
- SH derecesi (renderer SH order) kazanç vermedi; Sort Nth 4 %4–10.
- Hedef için gereken sayı (ölçek 0,7, 5 poz ortalaması): 60 FPS ≈ 0,9 M, 45 FPS ≈ 1,4 M, 30 FPS ≈ 2,5 M Gaussian.
- Y1'de tahtadaki yazılar ve sıraların ince ayakları kayboluyor; kürsü ve masa korunuyor.

## B1: Spirula'yı baştan sabit bütçeyle eğitme (16.11.2026, `scripts/hafta07/hat_butce.py`)
- Asıl koşularla aynı kareler, aynı seyrek model, aynı ayarlar (ultra, 80.000 adım, calib accurate, floater mild, aynı test bölmesi); yalnız `--cap-max`: sınıf 800 bin (Y1 ile aynı sayı), koridor 400 bin. Spirula bütçe dolunca sönük Gaussian'ları hatası yüksek yerlere taşır (num_added=0, num_relocated azalarak).
- Süre (L4): sınıf ~85 dk, koridor 31,8 dk, birleştirme 1,3 dk. Colab, hücre çalışmadığı için oturumu boşta sayıp 68.400. adımda kapattı; Drive'daki 70.000. adım kaydından (`--resume`, state.tar) sürdürüldü. Başlatma hücresi artık iş bitene kadar bekliyor.

| Model | Gaussian | PSNR | SSIM | LPIPS-alex | PSNR (hizalı + renk düzeltmeli) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sınıf asıl | 3,0 M | 23,61 | 0,846 | 0,298 | 28,88 |
| Sınıf Y1 (budama + ince ayar) | 0,8 M | 23,93 | 0,842 | 0,352 | 26,90 |
| **Sınıf B1 (baştan bütçe)** | 0,8 M | 23,55 | 0,846 | 0,313 | 28,70 |
| Koridor asıl | 3,0 M | 25,64 | 0,852 | 0,247 | 29,54 |
| Koridor Y1 | 0,6 M | 25,57 | 0,861 | 0,297 | 28,81 |
| **Koridor B1** | 0,4 M | 25,58 | 0,859 | 0,298 | 29,22 |

- Birleştirme (ETIKET=b1): sınıf ICP medyanı 2,19 cm, koridor kapı çevresi 3,6 cm. Temizlik sınıfta yalnız 71 bin (opaklık 68 bin; Y1'de 267 bin), koridorda 147 bin (kırpma ve kamera yolundan uzak 29 bin dahil).
- Sonuç `spirula_birlesik/birlesik_spirula_b1_unity.ply`: **969.853 Gaussian, 240,5 MB** (sınıf 716.765 + koridor 253.088). Mac ölçümündeki doğruya göre M2'de ~45 FPS beklenir (ölçülmedi).
- `kontrol_birlestir_b1.png` görsel olarak kontrol edilmedi.

### B1 yeni kırpma (16.11.2026 akşam, `CIKIS_EK=_b1k`, `birlestir_spirula.py`)
Sabri'nin isteği: sınıfa ait her şey (K3 hariç) sınıf modelinden; koridordan yalnız asansör -> K3 koridoru ve K3 kapısı; uzaktan görünen kısımlar atılsın.
- Sınıf modeli: sınıf kutusunun (x -11,94..9,39, z -7,40..7,55; +0,3 m pay) içi, K3 kutusu hariç. Güney kenarı duvar yoğunluğundan bulundu (yüzdelik pencereden görünen dış kısım yüzünden 5 m dışarı taşıyordu); x için yüzdelik (doğu duvarı seyrek). Kutu dışında 25 bin Gaussian atıldı.
- Koridor modeli: koridor kamera yolunun sınıf dışındaki kısmına (180 kamera, asansör önü -> K3) yatay 2,0 m içi, y -0,3..4 m, sınıf kutusunun dışı; ayrıca K3 kutusu. Sınıf kutusunda 105 bin, yoldan uzak 121 bin atıldı.
- Sonuç `spirula_birlesik/birlesik_spirula_b1k_unity.ply`: **856.700 Gaussian, 212,5 MB** (sınıf 702.020 + koridor 154.680). Kontrol: `kontrol_birlestir_b1k.png`.
- Sınıf duvarlarının koridor tarafındaki yüzü koridor modelinden (duvar düzleminin 8 cm dışı); içeriden bakınca kapılar sınıf modelinden.

## B2: B1 + derinlik/normal haritaları, parallax, mip, deficit, moderate floater (17.11.2026, `scripts/hafta07/hat_b2.py`)
- Aynı veri ve bütçe (sınıf 800 bin, koridor 400 bin). Ekler: `spirula geometry --depth` (MoGe; sınıf 9,9 dk, koridor 1,8 dk), `--depth-supervision-weight 0.02` (normal denetimi varsayılan 0,01), `--calib-warp-parallax 1`, `--primitive mip`, `--view-sampling deficit`, `--floater-suppression moderate` (B1'de mild). config.json'da hepsi doğrulandı.
- Süre (L4): sınıf eğitimi 93,8 dk, koridor 33,8 dk, hat toplamı 148,5 dk.

| Model | PSNR | SSIM | LPIPS-alex | PSNR (hizalı + renk düzeltmeli) |
| --- | ---: | ---: | ---: | ---: |
| Sınıf B1 | 23,55 | 0,846 | 0,313 | 28,70 |
| Sınıf B2 | 23,27 | 0,844 | 0,318 | 28,44 |
| Koridor B1 | 25,58 | 0,859 | 0,298 | 29,22 |
| Koridor B2 | 24,87 | 0,857 | 0,305 | 28,63 |

- Test karelerinde B2 biraz geride: düzenlileştirme (moderate floater bastırma, derinlik denetimi) eğitim rotasındaki uyumu düşürüyor. Test kareleri çekim rotasının üstünde; rotadan uzak bakışlardaki havada asılı/açıya bağlı Gaussian'ları ölçmüyor. Asıl karar Unity'deki görsel karşılaştırmayla verilecek.
- Birleştirme (b2k kırpması): ICP 2,32 cm, koridor 3,8 cm. Opaklık temizliği sınıfta yalnız 28 bin (B1'de 67 bin; sönük Gaussian daha az). Sonuç `spirula_birlesik/birlesik_spirula_b2k_unity.ply`: **908.791 Gaussian, 225,4 MB**.
- `mip` modelinin Unity eklentisinde (standart 3DGS çizimi) aynı görünüp görünmediği doğrulanmadı; PLY alan sayısı aynı (62).

## Unity ölçümleri, tur 2–3 (17–18.11.2026, MacBook Air M2, 1080p; ayrıntı `RAPOR_GS_FPS_TOPLU.md`)
- Eklenti 2.0, Y1 (aynı oturum): 1.1.1 Very High 52,9 · 1.1.1 Medium 59,0 · 2.0 Sorted 62,2 (+%18) · 2.0 Stochastic+Reprojected 70,7 (+%34) · Stochastic+None 72,1 (gürültülü, kullanılamaz).
- 2.0 Sorted, ölçek 1,0: Y1 62,2 · B1K 77,3–78,4 · **B2K 78,9** (poz 2: 54,1). Ölçek 0,7: B1K 99,1, B2K 99,0. B2K + Stochastic+Reprojected 86,7.
- Görsel: B1K'de tahtada koyu/mavimsi lekeler, **B2K'de tamamen gitmiş**. Kürsü çevresindeki havada asılı, açıya bağlı Gaussian'lar üç modelde de var; B2K'de biraz azalmış. B2K'de poz 3'te kapı yanı yan duvarda daha büyük koyu leke, kapı açıklığı siyah; logo yazısı hafif yumuşak.
- Turlar arası fark %1–7; karşılaştırmalar aynı tur içinde yapılmalı. Açık: hareketli kamerada Stochastic, VR, bellek, mip filtresinin PLY'ye işlenip işlenmediği.

## Mip ve kürsü kontrolü (18.11.2026, eğitimsiz, `scripts/hafta07/mip_floater.py`, gsplat)
- **Mip:** PLY'nin standart 3DGS çizimi (gsplat, Unity eklentisiyle aynı model) Spirula'nın kendi test çizimiyle B1 (3dgs) için 24,09 dB, B2 (mip) için 24,11 dB uyuştu (46 test karesi). Uyum aynı: mip modeli standart çizimde B1 kadar doğru, Unity'deki görüntü eğitimdekiyle aynı model. (24 dB'lik genel fark ikisinde de var; büyük olasılıkla mercek bozulması ve kare başına bükme, gsplat çiziminde yok.) `mip_karsilastirma.png`.
- **Kürsü:** Kürsünün 2,5 m çevresinde (27 bin Gaussian) açıya bağlı rengi yüksek, soluk ve yüzeyden kopuk Gaussian'lar üç düzeyde silindi (658 / 2.686 / 3.404). Rapordaki üç bakıştan görüntüde **bozulmalar değişmedi**; kürsüyü gören 11 test karesinde PSNR biraz düştü (kürsü çevresi 23,86 → 23,83 / 23,66 / 23,59). Yani bozulmalar soluk "havada asılı" Gaussian'lar değil; kameranın yaklaşmadığı, az görülmüş zemin ve kürsü önü için öğrenilmiş büyük, yayvan Gaussian'lar. Silme uygulanmadı. Çözüm: o bölgenin yakından çekimi ya da üretici doldurma (Difix3D+). `kursu_duzeyler.png`.

## B3: kürsü çevresindeki bozulmanın nedeni (22.11.2026, `scripts/hafta07/hat_b3.py`, `birlestir_b3.py`, `kursu_karsilastir.py`)
- **Hipotez:** Spirula'nın kendi kare seçimi ve SfM'i (1449 kare çıkarıldı, 1380 kayıtlı) kürsü önünü az görüyor; eski hat (1500/1500) temizdi.
- **Tanı (kameralar Unity çerçevesinde):** kürsünün 3 m çevresinde eski SfM 158, Spirula 128 kamera (−%19; genelde −%8). Kürsüye 1–3 m'den bakan: 46 ve 35 (−%24). İki modelde kamera yüksekliği ortancası aynı (1,28 m), dönüşümler tutarlı.
- **B3:** B2 ile aynı Spirula ayarları ve bütçe (800 bin), ama eski hattın 1500 karesi (`derslik4_cekim2/frames_1080`) ve eski COLMAP kamera konumları. Colab L4: geometri ~10 dk, eğitim ~85 dk, hat toplamı 108 dk.

| Sınıf (800 bin) | Test kare | PSNR | SSIM | LPIPS | PSNR cc | PSNR hizalı + cc |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| B2 (Spirula kareleri + SfM) | 138 | 23,27 | 0,844 | 0,318 | 25,23 | 28,44 |
| **B3 (eski kareler + eski SfM)** | 150 | **24,07** | **0,856** | **0,309** | **26,25** | **29,24** |
| İlk Spirula (3 M) | 138 | 23,61 | 0,846 | 0,298 | 25,60 | 28,88 |

- **Görsel (`kursu_karsilastirma_b1_b2_b3.png`, Unity raporu pozları, gsplat çizimi):** B1 ve B2'de kürsü önündeki yayvan, kahverengi bozulmalar B3'te **tamamen yok**; kürsü, masa ve zemin keskin. Neden doğrulandı: Spirula'nın kendi kare seçimi/SfM'i. Eğitim yöntemi değil.
- Birleştirme: sınıf eski metrik çerçeveye doğrudan zincirle oturdu (ICP gerekmedi), eski modele medyan **2,13 cm**. Koridor B2'den. Sonuç `spirula_birlesik/birlesik_spirula_b3k_unity.ply`: **910.909 Gaussian, 225,9 MB** (sınıf 756.158 + koridor 154.751). Kontrol `kontrol_birlestir_b3k.png`.
- Öneri: Spirula eğitimi + eski hattın kareleri ve COLMAP SfM'i. Unity'de henüz bakılmadı.
- **Unity (M2, tur 4, eklenti 2.0, aynı oturum):** B3K Sorted 1,0: 79,1 FPS (poz 2: 55,0; p95 20,55 ms), 0,7: 98,8; Stochastic + Reprojected 86,5. B2K aynı oturumda 80,2 (fark %1,4, gürültü). Görsel: kürsü bozulması üç açıdan da yok, tahta temiz (B2K'deki renkli parıltı da yok). Poz 3'te kapı yanı duvardaki koyu leke ve siyah kapı açıklıkları B3K'de de var (açık).
