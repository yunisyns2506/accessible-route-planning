#!/bin/bash
# Hafta 9 Colab kurulumu (Ubuntu 24.04, L4): COLMAP 4.2.1 (CUDA + ONNX, LoMa; vocab_tree_builder yamalı) + Spirula (Vulkan)
# + Ultralytics (insan tespiti) + ffmpeg zscale (HDR -> SDR ton eşleme). Hafta 8 kurulum_h8c.sh ile aynı sürümler.
# Kullanım: bash kurulum_h9.sh <gunluk_klasoru>
set -u
LOGS="$1"; mkdir -p "$LOGS"
TGZ="/content/drive/MyDrive/Hafta 6 Çalışmaları/kurulum/colmap_4.2.1_u2404_cu128_l4.tgz"
CUDA=/usr/local/cuda-12.8
SURUM=2026.11.12
say() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$LOGS/kurulum.log"; }
T0=$(date +%s)
say "kurulum başladı | $(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader)"
cuda128() {
  [ -x $CUDA/bin/nvcc ] && return 0
  if ! apt-cache policy cuda-toolkit-12-8 2>/dev/null | grep -q Candidate; then
    wget -q https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/cuda-keyring_1.1-1_all.deb -O /tmp/ck.deb
    dpkg -i /tmp/ck.deb && { apt-get update -qq || true; }
  fi
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq cuda-toolkit-12-8 > /dev/null
}
nvlibs() { python3 -c "import site,glob; print(':'.join(sorted(glob.glob(site.getsitepackages()[0]+'/nvidia/*/lib'))))"; }
colmap_ok() { LD_LIBRARY_PATH=$(nvlibs):/content/colmap/lib:$CUDA/lib64 /content/colmap/bin/colmap -h > /dev/null 2>&1; }
colmap_ldd() { LD_LIBRARY_PATH=$(nvlibs):/content/colmap/lib:$CUDA/lib64 ldd /content/colmap/bin/colmap | grep "not found"; }

if colmap_ok; then say "COLMAP zaten kurulu"; else
(
  set -e
  pip install -q nvidia-cublas-cu12 nvidia-cudnn-cu12 nvidia-cufft-cu12 nvidia-cuda-runtime-cu12 \
    nvidia-curand-cu12 nvidia-cusparse-cu12 nvidia-cusolver-cu12 nvidia-nvjitlink-cu12 psutil
  apt-get update -qq || echo "apt-get update uyarı verdi (bazı depo dizinleri inmedi), eski dizinlerle devam"
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq rsync libboost-program-options-dev libgoogle-glog-dev \
    libopenimageio-dev libmetis-dev libsqlite3-dev libceres-dev libcurl4-openssl-dev libcgal-dev libglew-dev libboost-graph-dev libboost-regex-dev > /dev/null
  cuda128
  # hazır derleme yalnız L4 (sm_89) için; A100 vb. başka GPU'da kaynaktan derlenir
  if [ -f "$TGZ" ] && nvidia-smi --query-gpu=name --format=csv,noheader | grep -q L4; then
    tar xzf "$TGZ" -C /content
    if colmap_ok; then echo "hazır derleme açıldı"; exit 0; fi
    echo "hazır derleme ÇALIŞMADI (eksik: $(colmap_ldd)), kaynaktan derleniyor"
  fi
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq ninja-build cmake libboost-graph-dev libboost-system-dev \
    libeigen3-dev openimageio-tools libgtest-dev libgmock-dev libsuitesparse-dev libssl-dev bc > /dev/null
  [ -d /content/colmap-src ] || git clone -q --depth 1 --branch 4.2.1 https://github.com/colmap/colmap.git /content/colmap-src
  cd /content/colmap-src
  sed -i 's/auto visual_index = retrieval::VisualIndex::Create();/auto visual_index = retrieval::VisualIndex::Create(descriptors.data.cols());/' \
    src/colmap/exe/vocab_tree.cc
  grep -q "VisualIndex::Create(descriptors.data.cols())" src/colmap/exe/vocab_tree.cc
  mkdir -p /usr/include/opencv4 build && cd build
  cmake .. -GNinja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CUDA_COMPILER=$CUDA/bin/nvcc \
    -DCUDAToolkit_ROOT=$CUDA -DCMAKE_CUDA_ARCHITECTURES="80;89" -DGUI_ENABLED=OFF \
    -DOPENGL_ENABLED=OFF -DONNX_ENABLED=ON -DFETCH_ONNX=ON -DTESTS_ENABLED=OFF \
    -DCMAKE_EXE_LINKER_FLAGS="-Wl,--no-as-needed /usr/lib/x86_64-linux-gnu/libGLdispatch.so.0" \
    -DCMAKE_INSTALL_PREFIX=/content/colmap
  ninja -j$(nproc) && ninja install
  find /content/colmap-src/build -name "libonnxruntime*.so*" -exec cp -P {} /content/colmap/lib/ \; 2>/dev/null || true
  colmap_ok
  echo "kaynaktan derlendi"
) > "$LOGS/kurulum_colmap.log" 2>&1
RC=$?
say "COLMAP rc=$RC ($(tail -1 "$LOGS/kurulum_colmap.log"))"
[ $RC -eq 0 ] || { say "KURULUM HATASI"; exit 1; }
fi
command -v rsync > /dev/null || apt-get -qq install -y rsync > /dev/null

# Spirula (Vulkan; ICD libEGL_nvidia'yı göstermeli)
if [ ! -f /etc/vulkan/icd.d/nvidia_icd.json ]; then
  apt-get -qq install -y libvulkan1 vulkan-tools unzip > /dev/null
  EGL=$(ls /usr/lib64-nvidia/libEGL_nvidia.so.0 /usr/lib/x86_64-linux-gnu/libEGL_nvidia.so.0 2>/dev/null | head -1)
  mkdir -p /etc/vulkan/icd.d
  echo "{\"file_format_version\": \"1.0.0\", \"ICD\": {\"library_path\": \"$EGL\", \"api_version\": \"1.3.0\"}}" > /etc/vulkan/icd.d/nvidia_icd.json
fi
if [ ! -x /content/h9/bin/spirula ]; then
  mkdir -p /content/h9/bin
  wget -q -O /content/h9/s.zip "https://github.com/harry7557558/spirula-studio/releases/download/v$SURUM/spirula-$SURUM-ubuntu-vulkan-x86_64.zip" \
    && unzip -o -q /content/h9/s.zip -d /content/h9/bin && chmod +x /content/h9/bin/spirula
fi
VK=$(XDG_RUNTIME_DIR=/tmp vulkaninfo --summary 2>&1 | grep -i deviceName | head -1)
say "Vulkan: $VK"
echo "$VK" | grep -q NVIDIA || { say "KURULUM HATASI: Vulkan NVIDIA GPU'yu görmüyor"; exit 1; }
[ -x /content/h9/bin/spirula ] || { say "KURULUM HATASI: spirula indirilemedi"; exit 1; }
XDG_RUNTIME_DIR=/tmp /content/h9/bin/spirula train --help > "$LOGS/spirula_train_yardim.txt" 2>&1

# Ultralytics (insan tespiti; ağırlıklar ilk kullanımda iner)
python3 -c "import ultralytics" 2>/dev/null || pip install -q ultralytics > "$LOGS/kurulum_ultralytics.log" 2>&1
python3 -c "import ultralytics; print(ultralytics.__version__)" > /dev/null 2>&1 || { say "KURULUM HATASI: ultralytics"; exit 1; }

# ffmpeg zscale (HDR HLG/PQ -> SDR BT.709); Ubuntu paketinde yoksa statik derleme
if ! ffmpeg -hide_banner -filters 2>/dev/null | grep -qw zscale; then
  say "ffmpeg'de zscale yok: statik ffmpeg kuruluyor"
  wget -q -O /tmp/ff.tar.xz https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz \
    && mkdir -p /tmp/ff && tar xf /tmp/ff.tar.xz -C /tmp/ff --strip-components=1 \
    && cp /tmp/ff/ffmpeg /tmp/ff/ffprobe /usr/local/bin/
fi
say "ffmpeg: $(ffmpeg -version | head -1 | cut -c1-60) | zscale: $(ffmpeg -hide_banner -filters 2>/dev/null | grep -cw zscale)"
LD_LIBRARY_PATH=$(nvlibs):/content/colmap/lib:$CUDA/lib64 /content/colmap/bin/colmap feature_extractor -h > "$LOGS/colmap_feature_extractor_h.txt" 2>&1
grep -q single_camera_per_folder "$LOGS/colmap_feature_extractor_h.txt" || say "UYARI: COLMAP'te single_camera_per_folder görünmüyor"
say "KURULUM BİTTİ ($(( ($(date +%s) - T0) / 60 )) dk)"
