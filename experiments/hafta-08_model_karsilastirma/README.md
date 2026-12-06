# Hafta 8 · Bütün 3DGS modellerinin aynı karelerden karşılaştırması

- **Gelişim raporu, son hali (H3–H8, görsel):** `3DGS_Gelisim_Gorsel_Rapor.pdf`. Önceki taslaklar (`Gelisim_Raporu.pdf`, `3DGS_Gelisim_Raporu_H3-H8*.pdf`, `Model_Karsilastirma_Raporu.pdf`) ve büyük görsel klasörleri (`rapor/gorseller/`, `rapor_v2/`, `render/`) GitHub'a konmadı.
- **İlk gelişim raporu kaynağı:** `rapor/rapor_gelisim.py` (görseller `scripts/hafta08/karsilastirma/gelisim.py` ile Colab'da)
- **Yeni çekim planı (0,5× video + 1× fotoğraf):** `cekim/cekim_plani_hafta8.md`, krokiler `cekim/rota_hafta8_*.png` (`scripts/hafta08/rota_hafta8.py`)

- **İlk karşılaştırma taslağı:** `Model_Karsilastirma_Raporu.pdf` (kaynak `rapor/rapor_olustur.py`; `python rapor/rapor_olustur.py`)
- **Model listesi ve ayarları:** `model_listesi.csv` (kaynak `scripts/hafta08/karsilastirma/modeller.py`)
- **Ölçütler:** `veri/<grup>_olcutler.json` (kare başına PSNR, renk düzeltmeli PSNR, SSIM, LPIPS)
- **Betikler:** `scripts/hafta08/karsilastirma/` — `render_karsilastir.py` (çizim), `plan_olustur.py` (hangi model, hangi dönüşüm), `montaj.py`, `sekiller.py`
- **Drive:** `Hafta 8 Çalışmaları/model_karsilastirma/` (render çıktıları, şekiller, `Hafta8_Model_Karsilastirma_temiz.ipynb`)

Yeni model eklemek: `modeller.py`'ye satır, `plan_olustur.py`'ye model girişi, `plan_colab.json`'ı Drive `betikler/`e yükle, defterdeki hücreleri çalıştır (L4, ~10 dk), `veri/` ve `rapor/gorseller/`i güncelleyip `rapor_olustur.py`.

Not: Spirula (`--eval-mode interval 10`) test kareleri 0001, 0011, …; nerfstudio test kareleri 0010, 0020, …. Derslik 4'te iki küme de çizilir (c2, c2b).
