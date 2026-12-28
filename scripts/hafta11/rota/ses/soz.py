# Sesli tarifte geçen bütün sözler: S[ekrandaki söz] = [okunacak metin seçenekleri]
from metin import say
S={}
def e(k,*a): S[k]=list(a) if a else [k+'.']
for n in range(1,151): e(f'{n} metre',say(n)+' metre yol var.')
for n in range(1,71): e(f'{n} metre ilerle',say(n)+' metre ilerle.')
for n in (1,2,3,4): e(f'{n} metre sonra',say(n)+' metre sonra.',say(n)+' metre sonra,')
for y,z in (('sağa','sağ tarafa'),('sola','sol tarafa')):
    e(f'{y.capitalize()} dön',z.capitalize()+' dön.'); e(f'Şimdi {y} dön',f'Şimdi, {z} dön.',f'Şimdi {z} dön.')
    e(f'Hafif {y} dön',f'Hafifçe {z} dön.',f'Biraz {z} dön.'); e(f'Şimdi hafif {y} dön',f'Şimdi, hafifçe {z} dön.',f'Şimdi biraz {z} dön.')
for t in ['Kapıdan geç','Hedefe ulaştın','Yol burada bitiyor','Yol bitiyor','Yola çıkıyoruz','Rota yenilendi','Oraya erişilebilir yol yok','En yakın noktaya kadar gidebiliriz','Yolun çoğu sarı çizgide','Bu yolda sarı çizgi az','Kürsüde üç basamak var, rampa yok','Kapı bu kullanıcı için dar','Yolu geçici bir engel kapatıyor','Geçit bu kullanıcı için dar','Uygun geçiş yok','Sesli tarif açık','Sesli tarif kapalı','Rota kurulamadı','Kapat','Beni götür','Engelleri kaldır','Asansörün önüne dön','Tekerlekli sandalye','Engelli tuvaleti','En yakın tuvalet','Üst kata çıkış','Dinlenme alanı']: e(t)
e('Hedef','hedefe varıyorsun.','Hedefe varıyorsun.','Hedef.')
e('Yol önünde','Yol, ön tarafında.','Yol önünde.'); e('Yol arkanda','Yol, arka tarafında.','Yol arkanda.'); e('Yol sağında','Yol, sağ tarafında.'); e('Yol solunda','Yol, sol tarafında.')
for x in ('kadın','erkek','erkek ve engelli','kadın ve engelli'): e('Kapıdaki işaret: '+x,f'Kapıdaki işaret, {x}.',f'Kapıdaki işaret {x}.')
e('Yürüyen','Yürüyen kullanıcı.'); e('Asansör','Asansör.','Hedef, asansör.'); e('Merdiven (üst kat)','Üst kata çıkan merdiven.','Merdiven.'); e('Ayarlar','Ayarlar sayfası.'); e('Kendim yürüyeyim','Kendim yürüyeceğim.','Kendim yürüyeyim.')
for n in (1,3,4): e(f'Derslik {n}',f'Derslik {say(n)}.',f'{say(n).capitalize()} numaralı derslik.')
e('Derslik 2 (kapı önü)','Derslik iki, kapı önü.','İki numaralı derslik, kapı önü.')
for n in (3,4): e(f'Derslik {n} kürsüsü',f'Derslik {say(n)}, kürsü.',f'Derslik {say(n)} kürsüsü.')
for ad,z in (('90 cm kuralı','Doksan santimetre kuralı'),('İki kapı kanadı','İki kapı kanadı'),('En kısa yolu göster','En kısa yolu göster'),('Sesli tarif','Sesli tarif'),('Kenar karartma','Kenar karartma'),('Köşede beni çevir','Köşede beni çevir'),('Bilek tableti','Bilek tableti')):
    for d in ('açık','kapalı'): e(f'{ad}: {d}',f'{z}, {d}.',f'{z} {d}.')
e('Nereye gitmek istiyorsun?','Nereye gitmek istiyorsun?'); e('Vardık. Şimdi nereye?','Vardık. Şimdi nereye gidelim?','Vardık. Şimdi nereye?'); e('Buradan ötesi yok. Başka nereye?','Buradan ötesi yok. Başka nereye gidelim?')
e('Durdun. Devam etmek için B, menü için A','Durdun. Devam etmek için be tuşuna, menü için a tuşuna bas.')
e('Sen yürüyorsun, çizgiyi takip et. Tekrar götürmem için B','Şimdi sen yürüyorsun. Tekrar götürmem için be tuşuna bas.')
e('Önce menüden hedef seç: A','Önce menüden hedef seç. Menü için a tuşuna bas.')
e('Sunum durduruldu. Buradan devam etmek için T','Sunumu durdurdum.'); e('Rota silindi, sunum durdu. Yeni hedef için 1-9, sonra T','Rota silindi.')
e('Nereye gidelim? 1-9 ile hedef seç, bulunduğun yerden başlayalım','Nereye gidelim? Bir hedef seç.')
e('Geri','Önceki sayfa.')
e('Önüme engel koy','Önüme bir engel koy.')
e('Rotayı sil','Rotayı temizle.')
e('Dinlenme alanı','Dinlenme bölgesi.','Dinlenme alanı.')
e('Sarı çizgiyi izle','Sarı çizgiyi takip et.')

# menü düğmeleri ve sarı çizgi sözleri okunmuyor: pakete girmez
for k in ['Sarı çizgiyi izle','Yolun çoğu sarı çizgide','Bu yolda sarı çizgi az','Rotayı sil','Kapat','Beni götür','Geri','Önüme engel koy','Engelleri kaldır','Asansörün önüne dön','Ayarlar','Kendim yürüyeyim']+[k for k in S if k.endswith((': açık',': kapalı'))]: S.pop(k,None)
