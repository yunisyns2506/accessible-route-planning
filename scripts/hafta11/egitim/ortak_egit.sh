# bash ortak_egit.sh veri | egit [en çok nokta] [adım]   (egit: sınıf eğitimi bitince başlar; ekran kartında tek iş)
cd /content; Y="$(ls -d /content/drive/MyDrive/Hafta\ 11*/)"; D="$Y/cekim/ortak"; mkdir -p "$D"; s(){ echo "$(date +%T) $*"; }
LIB=$(ls -d /usr/local/lib/python3*/dist-packages/nvidia/*/lib | paste -sd:):/content/colmap/lib:/usr/local/cuda-12.8/lib64:/usr/lib64-nvidia
if [ "$1" = veri ]; then
  LD_LIBRARY_PATH=$LIB nice -n 5 python3 -u ortak_veri.py /content/ortak/son || exit 1
  tar chf - -C /content ortak/son/ ortak/s0 -C /content/cekim ortak/veri/ortak | cat > "$D/ortak_veri.tar" && ls -la "$D/ortak_veri.tar" && s VERI YEDEKLENDI
else
  while pgrep -f 'egit_d1_sinif.py|spirula train' >/dev/null; do sleep 5; done; s SINIF BITTI
  [ -d cekim/ortak/veri/ortak/sparse/0 ] || { s YENI OTURUM: veri Drive\'dan; tar xf "$D/ortak_veri.tar" -C /content ortak; mkdir -p cekim/ortak; mv ortak/veri cekim/ortak/; }
  export LD_LIBRARY_PATH=/usr/lib64-nvidia:/usr/local/cuda-12.8/lib64; V=/content/cekim/ortak/veri/ortak; O=/content/cekim/ortak/outputs; mkdir -p $O cekim/ortak/logs
  h8/bin/spirula geometry $V --depth > cekim/ortak/logs/geometri.log 2>&1 || { s HATA geometri; tail -c 600 cekim/ortak/logs/geometri.log; exit 1; }; tail -c 80 cekim/ortak/logs/geometri.log; s DERINLIK
  K=$(ls -d "$D"/yedek/step*.ckpt 2>/dev/null | sort | tail -1)
  if [ -n "$K" ] && [ -s "$K/state.tar" ]; then mkdir -p $O/ortak; cp -r "$D"/yedek/. $O/ortak/; s DEVAM "$(basename "$K")"; h8/bin/spirula train --resume "$O/ortak/$(basename "$K")" >> cekim/ortak/logs/egitim.log 2>&1
  else h8/bin/spirula train 3dgs --data $V --colmap-recon-dir sparse/0 --output-dir-prefix $O --output-dir-name ortak --quality ultra --calib-correction accurate --calib-warp-parallax 1 --floater-suppression moderate --primitive mip --view-sampling deficit --depth-supervision-weight 0.02 --eval-mode filename --eval-lpips 1 --save-eval-images 1 --disable-viewer 1 --cap-max ${2:-6000000} --num-iterations ${3:-150000} --sh-degree 1 ${@:4} > cekim/ortak/logs/egitim.log 2>&1; fi; s EGITIM SONU $?
  mkdir -p "$D/outputs/ortak"; rsync -a --exclude 'images_*' $O/ortak/ "$D/outputs/ortak/" && s MODEL DRIVE
  LD_LIBRARY_PATH=$LIB nice python3 ortak_yer.py
fi
