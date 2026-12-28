# Hafta 8 – Drive bağlantıları

Büyük dosyalar (3DGS eğitim çıktıları, Unity modelleri, Colab günlükleri, karşılaştırma renderları) GitHub'a konmadı; Drive'da duruyor.

| Klasör / dosya | İçerik | Bağlantı |
|---|---|---|
| Hafta 8 Çalışmaları | Haftanın bütün çıktıları, `betikler/`, `Hafta8_Derslik3.ipynb` | [Aç](https://drive.google.com/drive/folders/1QvNSGIv-2OF6rtjVSfFvKLZUtmXw48fX?usp=drive_link) |
| `derslik3/` | Derslik 3 sınıf ve koridor eğitimleri (`sinif/`, `koridor/`, `a100/`, `ek/`), Colab günlükleri | [Aç](https://drive.google.com/drive/folders/1lDyZRCmpv0AJJhFWqGXRZs-OHz0NrruC?usp=drive_link) |
| `derslik3/paylasim_rota/ply/` | Rota ve ölçüm tarafı için modeller: `sinif_A`, `sinif_B`, `sinif_b3`, `koridor` ve Unity sürümleri | [Aç](https://drive.google.com/drive/folders/1HaQYy3aUGX6X1ynOjT6GY2VhWAPPSTxs?usp=drive_link) |
| `birlesik_d3d4/` | Derslik 3 + Derslik 4 birleşik model, ayrı parçalar, dönüşüm kaydı, kontrol görselleri, `birlestir.log` | [Aç](https://drive.google.com/drive/folders/1Ri-8v3rR9rSajvAj8J55MIKyHdeoDPxr?usp=drive_link) |
| `model_karsilastirma/` | Bütün 3DGS modellerinin aynı karelerden renderları, şekiller, Colab defteri | [Aç](https://drive.google.com/drive/folders/1PuW2tfPHZGw3wZHF-ueF81L1f5PDrDZh?usp=drive_link) |
| `sfm_karsilastirma/` | SfM hattı karşılaştırma çıktıları | [Aç](https://drive.google.com/drive/folders/1DRz-uE-QnVSXERaNEAae1J497cSBcdTB?usp=drive_link) |
| `tarama/` | SfM ayar taraması çıktıları | [Aç](https://drive.google.com/drive/folders/1_9wTMLiwHT9jHBIN9Hteg1exPJ-tC3-F?usp=drive_link) |
| `cekimler/` | Hafta 8 çekimleri | [Aç](https://drive.google.com/drive/folders/1Uzlb5lZWUJ2G6SJK_KgqqlmEJdGJFHa6?usp=drive_link) |
| `betikler/` | Colab betikleri (`derslik3/` altında birleştirme sürümleri) | [Aç](https://drive.google.com/drive/folders/1_0qAbzBFvMkQLt7zQ6BeKWstV19qwsy9?usp=drive_link) |

## Son model (önerilen): Derslik 3 + Derslik 4

| Dosya | Gaussian | Boyut | Bağlantı |
|---|---:|---:|---|
| `birlesik_d3d4_unity.ply` (D3 + D4, sınıf + koridor) | 1.800.970 | 447 MB | [İndir](https://drive.google.com/file/d/12NLtecNjPB7TI8FBxNr0Pq_i2smgAkRK/view?usp=drive_link) |
| `d3_sinif_unity.ply` | 719.388 | 178 MB | [İndir](https://drive.google.com/file/d/175GreJ51APjBveXkXgaOwE8yKomVG4Sr/view?usp=drive_link) |
| `d3_koridor_unity.ply` | 173.176 | 43 MB | [İndir](https://drive.google.com/file/d/1-E0e1IL6zY3Py53G1COgmHQ4wdYM9gEa/view?usp=drive_link) |
| `d4_sinif_unity.ply` | 756.158 | 188 MB | [İndir](https://drive.google.com/file/d/1au5NZLv42c5GNJURBj42HT_M3G4fUJnZ/view?usp=drive_link) |
| `d4_koridor_unity.ply` | 152.248 | 38 MB | [İndir](https://drive.google.com/file/d/1BPWEEHQrslPnRzg2hg0u-VIIfI0u6qI1/view?usp=drive_link) |
| `birlestir_d3d4.json` (dönüşüm ve kırpma kaydı) | | | [Aç](https://drive.google.com/file/d/1xuYCDjYg34_nyhLWpGPNVbPg2ubKXs5i/view?usp=drive_link) |
| `kontrol_d3d4.png` | | | [Aç](https://drive.google.com/file/d/1r_F1CtFvGk4bCa53tN4vofR0Yb_grFxV/view?usp=drive_link) |

`_unity` dosyaları metre ölçekli, y yukarı, Unity'nin sol el sistemi için z ekseni çevrilmiş.

## Derslik 3 modelleri (ham COLMAP çerçevesinde, `paylasim_rota/ply/`)

| Dosya | Açıklama | Gaussian | Boyut | Bağlantı |
|---|---|---:|---:|---|
| `sinif_A.ply` | Yalnız video, 100.000 adım | 5.994.744 | 1487 MB | [İndir](https://drive.google.com/file/d/14MUpr6iiWH5Z6eBaqG8wCRqMGvXgrNP-/view?usp=drive_link) |
| `sinif_B.ply` | Video + 170 fotoğraf, 100.000 adım | 5.994.721 | 1487 MB | [İndir](https://drive.google.com/file/d/1FASZ5CJsEiGMM6td9iRcpdqQtSdtuvvB/view?usp=drive_link) |
| `sinif_b3.ply` | B ile aynı veri, 0,8 M sınırı, 80.000 adım | 799.202 | 198 MB | [İndir](https://drive.google.com/file/d/13kyF-j-7sDRs_PUl3OmMvWOeG4A9Or32/view?usp=drive_link) |
| `koridor.ply` | 450 kare, 0,4 M sınırı, 80.000 adım | 399.914 | 99 MB | [İndir](https://drive.google.com/file/d/1v2gmA25863hWoWHF_nFnJTKIRaAn6ldB/view?usp=drive_link) |

Her model kendi COLMAP `sparse/0` çerçevesinde: `sinif_B` ile `sinif_b3` aynı SfM'i paylaşır, `sinif_A` fotoğrafsız ayrı bir SfM ile, `koridor` kendi SfM'i ile eğitildi; ortak bir çerçevede değiller. Bu çerçeveler yerçekimine hizalı olmadığından görüntüleyicide eğik durur; yalnız görüntüleme için `scripts/hafta08/zemine_oturt.py` ile zemine oturtulabilir (ölçümler ham dosyalardan alınır).

GitHub'daki karşılıkları:
- Betikler: `scripts/hafta08/`
- Model karşılaştırması ve gelişim raporu: `experiments/hafta-08_model_karsilastirma/`
- Rapor: `docs/raporlar/Hafta8_Raporu.pdf`
