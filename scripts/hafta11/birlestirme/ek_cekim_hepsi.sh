#!/bin/bash
# Hafta 11, IKINCI TUR (26 Aralik). Ilk turda Halka 1 kareleri bati kolunda 60 cm'ye kadar kayik yerlesmisti; duzeltilmis yerlerle yalniz B egitimi yinelenir.
# Ilk turun klasorunden (ek_cekim_1) yalniz OKUR: videolar ve kayit/A_model. A asamasi yinelenmez.
#   bash ek_cekim_hepsi.sh            -> kur, a, veri, b, birlestir, sonuc (biten asama atlanir)
# Ayarlar (basa yazilir): ATLA_A=1 (A'yi atla, ~7 birim az) | CAP_B=6000000 | ADIM_B=60000 | EK_B="--ek-ayar deger"
#   bash ek_cekim_hepsi.sh <asama>    -> yalniz o asama | durum -> nerede kalindi
# Yalniz "Hafta 11.../ek_cekim_2" ile "cekim/kat25" klasorlerine ve cekim/ortak/d1_kayma.json'a yazar.
# HICBIR DOSYAYI SILMEZ: kayitlar iki sabit yuvaya sirayla yazilir, eski calisma klasorleri yeniden adlandirilir.
KOK="${KOK:-/content}"; cd "$KOK" || exit 1; export XDG_RUNTIME_DIR=/tmp PYTHONUNBUFFERED=1
Y="$(ls -d "$KOK"/drive/MyDrive/Hafta\ 11*/ 2>/dev/null | head -1)"; Y="${Y%/}"
[ -n "$Y" ] || { echo "HATA 2: Drive'im icinde 'Hafta 11' klasoru yok. Paylasilan klasore sag tikla > Duzenle > Drive'a kisayol ekle > Drive'im."; exit 2; }
P="$Y/ek_cekim_2"; P1="$Y/ek_cekim_1"; D="$Y/cekim/ortak"; K="$P/kayit"; S="$P/SONUC"; ORT=$KOK/cekim/ortak/veri/ortak; VERI=$KOK/cekim/kat25/veri/kat25; SR=$KOK/sp/spirula
mkdir -p "$K" "$S/gunluk" && date > "$K/yazma_denemesi.txt" || { echo "HATA 3: klasore yazilamiyor. Klasor sana DUZENLEYEN olarak paylasilmali."; exit 3; }
G="$S/gunluk/gunluk.txt"; s(){ echo "[$(TZ=Europe/Istanbul date '+%d.%m %T')] $*" | tee -a "$G"; }; dur(){ s "HATA $1: ${*:2}"; exit "$1"; }
ADIM_A=${ADIM_A:-200000}; ADIM_B=${ADIM_B:-90000}; CAP_B=${CAP_B:-7000000}; EK_B=${EK_B:-}
kenara(){ [ ! -e "$1" ] || mv "$1" "$1.eski.$(date +%s)"; }   # silmek yerine adini degistirir
yuva_ad(){ cat "$1/ADIM" 2>/dev/null; }                        # yuvadaki kaydin adi; yarim yazildiysa bos
son_kayit(){ for y in "$1/yuva1" "$1/yuva2"; do n=$(yuva_ad "$y"); [ -n "$n" ] && [ -s "$y/state.tar" ] && [ -s "$y/splat.ply" ] && echo "$n|$y"; done | sort | tail -1; }
kart(){ nvidia-smi > /dev/null 2>&1 || dur 4 "ekran karti yok. Calisma zamani > Turu degistir > L4 ya da A100, Yuksek RAM"; }
kur(){
  if [ ! -f kur.tamam ]; then
    s KURULUM "$(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null)"
    { apt-get update -qq; apt-get install -y -qq libvulkan1 vulkan-tools unzip g++; pip install -q pycolmap==4.2.1 imageio-ffmpeg==0.6.0 scipy matplotlib pillow opencv-python-headless; } > kur.log 2>&1
    python3 -c "import pycolmap,imageio_ffmpeg,cv2,scipy,matplotlib" >> kur.log 2>&1 || { tail -5 kur.log; dur 5 "python paketleri kurulamadi (kur.log)"; }
    EGL=$(ls /usr/lib64-nvidia/libEGL_nvidia.so.0 /usr/lib/x86_64-linux-gnu/libEGL_nvidia.so.0 2>/dev/null | head -1); mkdir -p /etc/vulkan/icd.d
    [ -z "$EGL" ] || [ -f /etc/vulkan/icd.d/nvidia_icd.json ] || echo "{\"file_format_version\": \"1.0.0\", \"ICD\": {\"library_path\": \"$EGL\", \"api_version\": \"1.3.0\"}}" > /etc/vulkan/icd.d/nvidia_icd.json
    mkdir -p sp; wget -q -O sp.zip https://github.com/harry7557558/spirula-studio/releases/download/v2026.11.12/spirula-2026.11.12-ubuntu-vulkan-x86_64.zip
    echo "07afb39882f336555633a17023a18c52502dcf0a18b23fe62fa5dd1c24b19a93  sp.zip" | sha256sum -c - > /dev/null 2>&1 || dur 5 "spirula indirilemedi ya da bozuk indi"
    unzip -o -q sp.zip -d sp && chmod +x $SR || dur 5 "spirula acilmadi"; touch kur.tamam
  fi
  cp "$P"/betikler/*.py "$P"/betikler/rend.cpp $KOK/ || dur 5 "ek_cekim_2/betikler eksik"
  if nvidia-smi > /dev/null 2>&1; then LD_LIBRARY_PATH=/usr/lib64-nvidia vulkaninfo --summary 2>&1 | grep -i deviceName | grep -q NVIDIA || dur 7 "Vulkan ekran kartini gormuyor"; fi
  s KURULUM TAMAM; }
eski_veri(){ # ortak egitimin kareleri, derinlikleri ve kameralari
  [ "$(find $ORT/images -name '*.jpg' 2>/dev/null | wc -l)" = 3297 ] && [ -d ortak/s0 ] && return 0
  s "eski veri aciliyor (4,7 GB)"; kenara vg; kenara cekim/ortak/veri; kenara ortak; mkdir -p vg cekim/ortak; tar xf "$D/ortak_veri.tar" -C vg || dur 6 "ortak_veri.tar acilamadi (Drive baglantisi ya da disk)"
  mv vg/ortak/veri cekim/ortak/; mv vg/ortak ortak; n=$(find $ORT/images -name '*.jpg' | wc -l); [ $n = 3297 ] || dur 6 "eski kare sayisi $n, 3297 olmali"; s ESKI VERI TAMAM; }
yerlesim_kur(){ # yeni karelerin yerleri: eski model + kucuk yama (veri/yama.npz.00, .01, ...)
  [ -f yerlesim.tamam ] && return 0; eski_veri; mkdir -p yerlesim; tar xf "$P/veri/yerlesim.tar" -C yerlesim || dur 6 "yerlesim.tar acilamadi"
  cat "$P"/veri/yama.npz.?? > yama.npz && (cd "$P/veri" && cat yama.sha256) | sha256sum -c - > /dev/null 2>&1 || dur 6 "yama.npz parcalari eksik ya da bozuk"
  python3 yama.py ac $ORT/sparse/0 yerlesim yama.npz 2>&1 | tee -a "$G"; [ ${PIPESTATUS[0]} = 0 ] || dur 8 "yerlesim kurulamadi (yukaridaki HATA satiri)"; touch yerlesim.tamam; }
yedekle(){ # yedekle <ad> <cikti> <drive klasoru>: en yeni kaydi, icinde daha eski kayit olan yuvaya yazar
  local c n y1 y2 h; c=$(ls -d $2/step-*.ckpt 2>/dev/null | sort | tail -1); [ -n "$c" ] || return 0; n=$(basename "$c"); [ -s "$c/state.tar" ] && [ -s "$c/splat.ply" ] || return 0
  y1=$(yuva_ad "$3/yuva1"); y2=$(yuva_ad "$3/yuva2"); [ "$n" != "$y1" ] && [ "$n" != "$y2" ] || return 0
  [ $(( $(date +%s) - $(stat -c %Y "$c/state.tar") )) -gt 25 ] || return 0   # henuz yaziliyor olabilir, sonraki turda bakilir
  if [[ "$y1" < "$y2" ]]; then h="$3/yuva1"; else h="$3/yuva2"; fi; [ -n "$y1" ] || h="$3/yuva1"; mkdir -p "$h"; : > "$h/ADIM"
  cp $2/*.json "$3/" 2>/dev/null; if cp -r "$c/." "$h/" && cmp "$c/state.tar" "$h/state.tar" && cmp "$c/splat.ply" "$h/splat.ply"; then echo "$n" > "$h/ADIM"; s "KAYIT $1 $n"; else s "UYARI kayit yazilamadi: $1 $n (Drive dolu olabilir)"; fi; }
egit(){ # egit <ad> <cikti> <drive klasoru> <komut...>
  local ad=$1 O=$2 A=$3; shift 3; mkdir -p "$A" $O; local L=$KOK/egitim_$ad.log
  LD_LIBRARY_PATH=/usr/lib64-nvidia "$@" >> $L 2>&1 & local PID=$! t=0
  while kill -0 $PID 2>/dev/null; do sleep 30; t=$((t+1)); [ $((t%10)) = 0 ] && s "$ad $(tr '\r' '\n' < $L | grep '^step' | tail -1 | cut -c1-110)"; [ $((t%4)) = 0 ] && yedekle $ad $O "$A"; done
  wait $PID; local R=$?; tail -c 3000 $L | tr '\r' '\n' > "$S/gunluk/egitim_${ad}_son.txt"; sleep 26; yedekle $ad $O "$A"; s "EGITIM $ad SONU kod $R"; return $R; }
bitmis(){ local n=${1#step-}; n=${n%.ckpt}; [ $((10#$n)) -ge $2 ] && s "$1 zaten hedef adimda, egitim atlaniyor"; }   # son kayit hedefe ulastiysa yeniden egitme
surdur(){ # surdur <yuva yolu> <kayit adi> <json klasoru> <cikti>: Drive'daki kaydi bilgisayara alir
  kenara $4; mkdir -p "$4/$2"; cp "$3"/*.json $4/ && cp -r "$1/." "$4/$2/" && cmp "$1/state.tar" "$4/$2/state.tar" || dur 10 "kayit kopyalanamadi"; }
a(){ # A: ortak egitimin kalan 28.000 adimi
  [ -f "$P1/kayit/A_BITTI" ] && [ -s "$P1/kayit/A_model/splat.ply" ] && { s "A ilk turda bitmis, onun modeli kullanilacak"; return 0; }; [ -f "$K/A_BITTI" ] && { s "A zaten bitmis"; return 0; }; kart; eski_veri; local A="$K/A" O=$KOK/cekim/ortak/outputs/ortak C N; C="$(son_kayit "$A")"
  if [ -n "$C" ]; then N=${C%%|*}; C="${C#*|}"; surdur "$C" "$N" "$A" $O; else N=step-000172000.ckpt; C="$D/yedek/$N"; [ "$(stat -Lc %s "$C/state.tar" 2>/dev/null || echo 0)" -ge 1325000000 ] || dur 9 "ortak egitimin kaydi bulunamadi"; surdur "$C" "$N" "$D/yedek" $O; fi
  s "A DEVAM $N -> $ADIM_A"; bitmis "$N" $ADIM_A || egit A $O "$A" $SR train --resume "$O/$N" --num-iterations $ADIM_A || dur 13 "A yarida kaldi; ayni hucreyi yeniden calistir, son kayittan surer (egitim_A_son.txt)"
  C=$(ls -d $O/step-*.ckpt | sort | tail -1); mkdir -p "$K/A_model"; cp "$C/splat.ply" "$K/A_model/" && cp $O/scene_transform.json $O/config.json "$K/A_model/" && cmp "$C/splat.ply" "$K/A_model/splat.ply" || dur 12 "A modeli Drive'a yazilamadi"
  basename "$C" > "$K/A_BITTI"; s "A BITTI $(cat "$K/A_BITTI")"; }
veri(){ # yeni videolardan kareler + renk esitleme + derinlik haritalari
  [ -f veri.tamam ] && { s "veri hazir"; return 0; }; kart; yerlesim_kur
  python3 veri_kur.py $ORT yerlesim "$P1/videolar" $VERI 2>&1 | tee -a "$G"; [ ${PIPESTATUS[0]} = 0 ] || dur 8 "veri kurulamadi (yukaridaki HATA satiri)"
  [ -f "$P/veri/derinlik.tamam" ] && tar xf "$P/veri/derinlik_yeni.tar" -C $VERI
  s "derinlik haritalari"; LD_LIBRARY_PATH=/usr/lib64-nvidia $SR geometry $VERI --depth > geometri.log 2>&1 || { tail -c 800 geometri.log; dur 8 "derinlik hesaplanamadi"; }
  [ -f "$P/veri/derinlik.tamam" ] || { (cd $VERI && tar cf "$P/veri/derinlik_yeni.tar" $(ls -d depths/*_25 normals/*_25 2>/dev/null)) && touch "$P/veri/derinlik.tamam"; }
  touch veri.tamam; s "VERI TAMAM kare $(find $VERI/images -name '*.jpg' | wc -l)"; }
b(){ # B: eski + yeni karelerle son model; A'nin modelinden baslar
  [ -f "$K/B_BITTI" ] && { s "B zaten bitmis"; return 0; }; kart; veri; local A="$K/B" O=$KOK/cekim/kat25/outputs/kat25 C N BAS R; C="$(son_kayit "$A")"
  if [ -n "$C" ]; then N=${C%%|*}; C="${C#*|}"; surdur "$C" "$N" "$A" $O; s "B DEVAM $N -> $ADIM_B"; R=0; bitmis "$N" $ADIM_B || { egit B $O "$A" $SR train --resume "$O/$N" --num-iterations $ADIM_B; R=$?; }
  else BAS=$KOK/baslangic.ply; if [ -s "$K/A_model/splat.ply" ]; then cp "$K/A_model/splat.ply" $BAS; elif [ -s "$P1/kayit/A_model/splat.ply" ]; then cp "$P1/kayit/A_model/splat.ply" $BAS; else cp "$D/yedek/step-000172000.ckpt/splat.ply" $BAS; fi; [ -s $BAS ] || dur 9 "baslangic modeli yok"; kenara $O; mkdir -p $KOK/cekim/kat25/outputs; s "B BASLIYOR 0 -> $ADIM_B, en cok $CAP_B nokta"
    egit B $O "$A" $SR train 3dgs --data $VERI --colmap-recon-dir sparse/0 --output-dir-prefix $KOK/cekim/kat25/outputs --output-dir-name kat25 --init-ply $BAS --init-ply-add-points 1 --seed-pointcloud tohum.ply --scene-center none --quality ultra --calib-correction accurate --calib-warp-parallax 1 --floater-suppression moderate --primitive mip --view-sampling deficit --depth-supervision-weight 0.02 --eval-mode filename --eval-lpips 1 --save-eval-images 1 --disable-viewer 1 --cap-max $CAP_B --num-iterations $ADIM_B --sh-degree 1 --steps-per-save 5000 --save-full-checkpoint 1 $EK_B; R=$?; fi
  [ $R = 0 ] || dur 13 "B yarida kaldi; ayni hucreyi yeniden calistir, son kayittan surer (egitim_B_son.txt)"
  C=$(ls -d $O/step-*.ckpt | sort | tail -1); mkdir -p "$K/B_model"; cp "$C/splat.ply" "$K/B_model/" && cp $O/*.json "$K/B_model/" && cmp "$C/splat.ply" "$K/B_model/splat.ply" || dur 12 "B modeli Drive'a yazilamadi"
  mkdir -p "$S/kareler"; find $O -name 'eval-*' -type f \( -name '*.png' -o -name '*.jpg' \) | sort | awk 'NR%8<2' | head -40 | while read -r f; do cp "$f" "$S/kareler/"; done; basename "$C" > "$K/B_BITTI"; s "B BITTI $(cat "$K/B_BITTI")"; }
birlestir(){ # islemcide: Unity yerine tasi, siniflarla birlestir, karsilastirma resimleri
  [ -f "$K/B_BITTI" ] || dur 14 "once B bitmeli"; yerlesim_kur; mkdir -p b_model/step-son.ckpt; cp "$K/B_model/splat.ply" b_model/step-son.ckpt/; cp "$K/B_model/"*.json b_model/
  s BIRLESTIRME; { python3 kat25_yer.py b_model yerlesim/son && { [ -s "$D/d1_kayma.json" ] || python3 d1_ortak.py; } && python3 kat_tek.py hafta11_son_model kat25; } > birlestir.log 2>&1; local R=$?; cp birlestir.log "$S/gunluk/"; [ $R = 0 ] || { tail -15 birlestir.log; dur 15 "birlestirme"; }
  cp tek/hafta11_son_model.ply "$S/" && cmp tek/hafta11_son_model.ply "$S/hafta11_son_model.ply" || dur 12 "son model Drive'a yazilamadi"; mv "$Y"/hafta11_son_model_* "$S/" 2>/dev/null
  if [ -s "$Y/tek_model/ortak_son.ply" ] && [ -s "$P1/SONUC/hafta11_son_model.ply" ]; then YER=0,1,2,3,4,5,6,7,8,12,15,20 python3 tek_kars.py kars "ONCEKI=$Y/tek_model/ortak_son.ply" "ILK TUR=$P1/SONUC/hafta11_son_model.ply" "IKINCI TUR=$S/hafta11_son_model.ply" > kars.log 2>&1 && mv "$Y"/kars_*.jpg "$S/" || s "UYARI karsilastirma resmi cikmadi (kars.log)"; cp kars.log "$S/gunluk/"; fi
  touch "$K/M_BITTI"; s "BIRLESTIRME BITTI"; }
sonuc(){ [ -s "$S/hafta11_son_model.ply" ] || dur 14 "son model yok"; cp geometri.log kur.log "$S/gunluk/" 2>/dev/null; python3 ozet.py "$S" "$K" 2>&1 | tee -a "$G"; s "HEPSI BITTI: $S"; }
durum(){ for x in B_BITTI M_BITTI; do [ -f "$K/$x" ] && echo "$x: var $(cat "$K/$x")" || echo "$x: yok"; done; for x in B; do echo "$x son kayit: $(son_kayit "$K/$x" | cut -d'|' -f1)"; done; tail -5 "$G"; }
[ -n "$SINAMA" ] && return 0 2>/dev/null
case "${1:-hepsi}" in durum) durum;; hepsi) kur; [ "$ATLA_A" = 1 ] || a; veri; b; birlestir; sonuc;; kur) kur;; a|veri|b|birlestir|sonuc) kur; "$1";; *) echo "asama: kur a veri b birlestir sonuc durum"; exit 1;; esac
