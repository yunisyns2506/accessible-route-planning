# Hafta 11 · Erişilebilir rota: harita, ses, denetim, ölçüm

Rota hesabının kendisi Unity tarafındadır: [`RotaCekirdek.cs`](../unity/Assets/KatRota/RotaCekirdek.cs). Buradaki betikler onun kullandığı veriyi üretir ve sonucu denetler.

| Klasör | İş | Çalıştırma |
|---|---|---|
| `harita/` | 10 cm'lik erişilebilirlik haritası: duvar, eşya, kapı, basamak, sarı hissedilebilir yüzey, hedefler | `python rota_verisi.py` |
| `ses/` | Sesli yol tarifinin 280 kaydı: üretir, geri yazıya çevirip denetler, paketler | `python uret.py`, `python paketle.py` |
| `denetim/` | 128 rotayı Unity olmadan hesaplar, SciPy ile karşılaştırır, duvara giren nokta arar | `bash calistir.sh` |
| `olcum/` | Kat modelini şerit metre ölçüleriyle karşılaştırır | aşağıda |

**harita:** `kat_serbest.bin` Drive'daki `vr_paketi/StreamingAssets/vr/` klasöründen `harita/girdi/` içine kopyalanır. Çıktılar (`kat_rota.bytes`, `kat_rota_bilgi.json`) Unity projesinde `Assets/KatRota/Resources/` altındadır.

**ses:** Piper'ın Türkçe "fahrettin" sesi (CC0 lisanslı veri) ve denetim için Whisper small kullanılır. Kayıtlar Unity projesinde hazırdır, yeniden üretmek gerekmez.

**denetim:** .NET SDK 8 ve SciPy ister. Son sonuç: 87 rotada maliyet farkı en çok 100 binde 1, 93 rotada duvara ya da eşyaya giren nokta 0.

**olcum:**
1. Unity'de **KatRota > Ölçüm verisi çıkar** (`Olcum/kat_nokta.bin`, yaklaşık 200 MB) ve dosyayı `olcum/` içine kopyala.
2. `gcc -O3 -march=native -shared -fPIC -o liborto.so orto.c -lm`
3. `python nesneler.py`, `python nesneler_ek.py`, `python karo.py`, `python yukseklik.py`

Sonuç tabloları: [`experiments/hafta-11_kat/`](../../../experiments/hafta-11_kat/)

Gereken: Python, `numpy`, `scipy`, `opencv-python`; ses için ayrıca `piper-tts`, `sherpa-onnx`.
