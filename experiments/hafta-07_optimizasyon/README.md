# Hafta 7: netlik ve FPS optimizasyonu (11–22.11.2026)

Rapor: [`docs/raporlar/Hafta7_Rapor.pdf`](../../docs/raporlar/Hafta7_Rapor.pdf) · Drive bağlantıları: [`docs/hafta07_drive_linkleri.md`](../../docs/hafta07_drive_linkleri.md)

Hedef: Quest 2 + RTX 2060 laptop (Link) ile stabil 72 FPS ve hafta 6 modelinden daha net bir sınıf + koridor modeli.

## Özet
| Adım | Ne yapıldı | Sonuç |
|---|---|---|
| E1 | Kapsam tabanlı kare seçimi | E0'ı geçmedi (PSNR 25,67 / 25,84); darboğaz eğitim |
| E4 | MCMC + antialiased (nerfstudio) | CUDA bellek hatası, bırakıldı |
| Spirula (ilk) | 80k adım, 3 M Gaussian | Netlik arttı (hizalı PSNR 28,88), birleşik 4,46 M Gaussian: M2'de 16,5 FPS |
| Budama / Y1 | SH budama, 800 bin'e budama + ince ayar | Y1 49,4 FPS ama tahta yazısı kayboldu |
| B1 | Baştan Gaussian bütçesi (sınıf 800k, koridor 400k) | Kalite ilk modele yakın, budamadan iyi |
| B1K | Kırpma kuralı: sınıf her şey sınıf modelinden, koridordan yalnız asansör→K3 yolu (±2 m) + K3 | 856.700 Gaussian |
| B2 / B2K | Derinlik/normal denetimi, parallax, mip, floater bastırma | Tahta lekeleri gitti; M2 2.0 Sorted 78,9–80,2 FPS; kürsü çevresinde bozulma kaldı |
| B3 / B3K | B2 ayarları + eski 1500 kare ve eski COLMAP SfM | **Kürsü bozulması gitti**, sınıf hizalı PSNR 29,24; M2 79,1 FPS. **Önerilen model** |

Kalan açıklar: RTX 2060 + Quest 2'de ölçüm yapılmadı; poz 3'te kapı yanı koyu leke ve siyah kapı açıklıkları (nedeni araştırılmadı).

## Dosyalar
| Dosya | İçerik |
|---|---|
| `sonuclar_spirula_birlestirme.md` | Bütün koşuların ayrıntılı günlüğü (birleştirme, Y1, B1, B2, B3, Unity turları) |
| `B3_kursu_duzeltmesi.md` | Kürsü bozulmasının tanısı ve B3 çözümü |
| `RAPOR_GS_FPS_TOPLU.md` | Unity FPS ve görsel ölçüm raporu (MacBook Air M2, eklenti 1.x / 2.0) |
| `HAFTA7_RAPOR_VERILERI.md` | Haftalık rapor için toplu veri |
| `kursu_karsilastirma_b1_b2_b3.png` | Kürsü çevresi: B1, B2, B3 yan yana |
| `mip_karsilastirma.png`, `kursu_duzeyler.png` | Mip ve floater silme testi |
| `kontrol_birlestir_b1k.png` | Kırpma kontrolü |

Betikler: [`scripts/hafta07/`](../../scripts/hafta07/) (`hat_*.py` Colab hatları, `birlestir_*.py` birleştirme, `kursu_karsilastir.py`, `mip_floater.py`).
Rapor kaynağı (yeniden üretilen sayfalar): [`docs/raporlar/hafta-07/`](../../docs/raporlar/hafta-07/).

## Drive: `Hafta 7 Çalışmaları/`
| Klasör | İçerik |
|---|---|
| [`spirula_birlesik/`](https://drive.google.com/drive/folders/1scdGLofVJIXxtcxjud6-_PNdgSt7GP-6?usp=drive_link) | Birleşik Unity modelleri; son model [`birlesik_spirula_b3k_unity.ply`](https://drive.google.com/file/d/1ySTAr5C2Fc36eZA_icjGMYZ6L2KEs86d/view?usp=drive_link) |
| [`spirula_sinif/`](https://drive.google.com/drive/folders/1t49KXmx2EsOUE6SVdQffp1hfijMIOQa7?usp=drive_link) | Sınıf eğitim çıktıları (`outputs/sinif_*`) |
| [`spirula_koridor/`](https://drive.google.com/drive/folders/1qTU9JghSn_zPzPGXo5j_nq0DEOKJUd5G?usp=drive_link) | Koridor eğitim çıktıları ve SfM |
| [`derslik4_e1/`](https://drive.google.com/drive/folders/1KgFX7aVbWM_E2dklIsJZmqoRSir4sRlh?usp=drive_link) | E1 |
| [`derslik4_e4/`](https://drive.google.com/drive/folders/1DX37Mrdjt8EAPCtZahs2eJPxjexdwqRu?usp=drive_link) | E4 |

Girdiler hafta 6 klasöründe kaldı (videolar, `derslik4_cekim2/`, `derslik4_koridor/logs/`, `betikler_koridor/`). Drive'daki `betikler/` kopyaları koşu anındaki hâlleriyle duruyor; güncel sürümler `scripts/hafta07/`.
