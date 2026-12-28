# Hafta 9 · Video karelerinden ve 3B modelden ölçü çıkarma

Duvardaki nesnelerin (tablo, pano, petek, kapı) kenarları birçok karede bulunur, COLMAP kamera konumlarıyla nesnenin düzlemine taşınır ve genişliği hesaplanır. Ölçek, ölçülen nesnenin dışındaki nesnelerden gelir; hiçbir nesne kendi gerçek ölçüsünü kullanmaz.

| Dosya | İş |
|---|---|
| `geo.py`, `colmap.py` | Modeli okur, zemin düzlemini bulur, kareyi düzeltir, ışını düzlemle kesiştirir |
| `parca.py` | Çok kareli ölçüm (nesne hiçbir karede tam görünmese de olur) |
| `olcum.py` | Tam görünen nesnenin dört kenarını ölçer |
| `tek_kare.py`, `kenar.py`, `kapi_olc.py` | Tek kare, tek kenar ve kapı kasası ölçümü |
| `koridor.py` | Duvar noktalarından koridor genişliği |
| `bul_kare.py`, `goster.py` | Nesneyi iyi gören kareleri seçer, sonucu çizer |
| `tablo.py` | Ölçek ve hata tablosu (`python tablo.py` tek başına çalışır) |

Model klasörü `H9_MODEL`, çıktı klasörü `H9_CIKTI` ortam değişkeniyle verilir. Gereken: Python, `numpy`, `opencv-python`.

Sonuçlar: [`experiments/hafta-09_olcum/`](../../../experiments/hafta-09_olcum/). Hızlı eğitim defteri: [`Hafta9_Koridor_Egitim.ipynb`](../Hafta9_Koridor_Egitim.ipynb).
