# Hafta 7 – Drive bağlantıları

Büyük dosyalar (3DGS eğitim çıktıları, Unity modelleri, Colab günlükleri) GitHub'a konmadı; Drive'da duruyor. Girdiler (videolar, kareler, eski COLMAP SfM) hafta 6 klasöründe kaldı.

| Klasör / dosya | İçerik | Bağlantı |
|---|---|---|
| Hafta 7 Çalışmaları | Haftanın bütün çıktıları, `betikler/`, `Spirula_Deneme.ipynb` | [Aç](https://drive.google.com/drive/folders/1rQaYCIMow3h6eOQz3Hi_sGc_zccODM_d?usp=drive_link) |
| `spirula_birlesik/` | Birleşik Unity modelleri (TAM, budanmış, Y1, B1, B1K, B2K, **B3K**), dönüşüm kayıtları, kontrol görselleri, `b3/logs/` | [Aç](https://drive.google.com/drive/folders/1scdGLofVJIXxtcxjud6-_PNdgSt7GP-6?usp=drive_link) |
| `spirula_sinif/` | Sınıf eğitimleri: `outputs/sinif_ultra`, `sinif_y1`, `sinif_b1`, `sinif_b2`, `sinif_b3` | [Aç](https://drive.google.com/drive/folders/1t49KXmx2EsOUE6SVdQffp1hfijMIOQa7?usp=drive_link) |
| `spirula_koridor/` | Koridor eğitimleri (`koridor_ultra`, `koridor_y1`, `koridor_b1`, `koridor_b2`), koridor SfM | [Aç](https://drive.google.com/drive/folders/1qTU9JghSn_zPzPGXo5j_nq0DEOKJUd5G?usp=drive_link) |
| `derslik4_e1/` | E1: kapsam tabanlı kare seçimi | [Aç](https://drive.google.com/drive/folders/1KgFX7aVbWM_E2dklIsJZmqoRSir4sRlh?usp=drive_link) |
| `derslik4_e4/` | E4: MCMC + antialiased denemesi (bırakıldı) | [Aç](https://drive.google.com/drive/folders/1DX37Mrdjt8EAPCtZahs2eJPxjexdwqRu?usp=drive_link) |
| Hafta 7 raporu (PDF) | `Hafta7_Rapor.pdf` | [Aç](https://drive.google.com/file/d/1xNmZIqeR4rxcZOG38U-64yZyS-eHK-8U/view?usp=drive_link) |

## Son model (önerilen)

| Dosya | Gaussian | Boyut | Bağlantı |
|---|---:|---:|---|
| `birlesik_spirula_b3k_unity.ply` (sınıf + koridor) | 910.909 | 226 MB | [İndir](https://drive.google.com/file/d/1ySTAr5C2Fc36eZA_icjGMYZ6L2KEs86d/view?usp=drive_link) |
| `sinif_spirula_b3k_unity.ply` | – | 188 MB | [İndir](https://drive.google.com/file/d/1ZArVoYAb31k9riYG0_rFpQXJWg98pMnn/view?usp=drive_link) |
| `koridor_spirula_b3k_unity.ply` | – | 38 MB | [İndir](https://drive.google.com/file/d/1mK6sga0HrpzcByirmPI8judyg3711mDK/view?usp=drive_link) |
| `birlestir_b3k.json` (dönüşüm ve kırpma kaydı) | | | [Aç](https://drive.google.com/file/d/1U0MQCfEMxRcTS3oWY1VowamPhnQIzfYl/view?usp=drive_link) |
| `kontrol_birlestir_b3k.png` | | | [Aç](https://drive.google.com/file/d/1TVRj9bbBAn-XMLfziAYc2F8LXfoAHAkG/view?usp=drive_link) |
| Önceki: `birlesik_spirula_b2k_unity.ply` | 908.791 | 225 MB | [İndir](https://drive.google.com/file/d/1uqk3FV3prVfrx3oOhsxkLnz5UFapnfGY/view?usp=drive_link) |

**Hafta 6'da kalan ve hafta 7 betiklerinin kullandığı girdiler** ([Hafta 6 Çalışmaları](https://drive.google.com/drive/folders/1Hkk_QyFrLYI_px_V4fCt5bWtQR3GMEIj?usp=drive_link)): videolar, `derslik4_cekim2/` (1500 kare ve eski COLMAP SfM, B3'te kullanıldı), `derslik4_koridor/logs/` (`kapi.json`, `hizalama.json`), `birlesik/`, `betikler_koridor/` (`unity_ply.py`).

GitHub'daki karşılıkları:
- Betikler: `scripts/hafta07/`
- Sonuç notları ve görseller: `experiments/hafta-07_optimizasyon/`
- Rapor: `docs/raporlar/Hafta7_Rapor.pdf`
