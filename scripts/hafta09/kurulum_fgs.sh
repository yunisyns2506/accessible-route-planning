#!/bin/bash
# Faster-GS (CVPR 2026) = NeRFICG çatısı + FasterGS yöntemi; conda yerine Colab'ın Python'una kurulur.
# Kullanım: bash kurulum_fgs.sh <gunluk_klasoru>
set -u
LOGS="$1"; mkdir -p "$LOGS"
N=/content/nerficg
say() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$LOGS/kurulum_fgs.log"; }
T0=$(date +%s)
TCUDA=$(python3 -c "import torch; print(torch.version.cuda)")
if [[ "$TCUDA" == 12.* ]]; then CUDA=/usr/local/cuda-12.8; else CUDA=/usr/local/cuda; fi
echo "$CUDA" > /content/fgs_cuda.txt
say "Faster-GS kurulumu | torch $(python3 -c 'import torch; print(torch.__version__)') (CUDA $TCUDA) | nvcc kökü $CUDA"
ok() { cd $N && PYTHONPATH=$N/src python3 -c "import Methods.FasterGS.FasterGSCudaBackend as b; from Methods.FasterGS.FasterGSCudaBackend import diff_rasterize" > /dev/null 2>&1; }
if [ -d $N/src/Methods/FasterGS ] && ok; then say "Faster-GS zaten kurulu"; exit 0; fi
(
  set -e
  if [ ! -x $CUDA/bin/nvcc ]; then
    if ! apt-cache policy cuda-toolkit-12-8 2>/dev/null | grep -q Candidate; then
      wget -q https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/cuda-keyring_1.1-1_all.deb -O /tmp/ck.deb
      dpkg -i /tmp/ck.deb && { apt-get update -qq || true; }
    fi
    DEBIAN_FRONTEND=noninteractive apt-get install -y -qq cuda-toolkit-12-8 > /dev/null
  fi
  pip install -q natsort munch tabulate kornia torchmetrics lpips einops plyfile pycolmap opencv-python OpenEXR timm \
    plotly pyproj numpy-quaternion platformdirs pyopengl PySDL3 "imgui-bundle" ninja
  [ -d $N ] || git clone -q --recursive https://github.com/nerficg-project/nerficg.git $N
  [ -d $N/src/Methods/FasterGS ] || git clone -q https://github.com/nerficg-project/faster-gaussian-splatting.git $N/src/Methods/FasterGS
  export CUDA_HOME=$CUDA PATH=$CUDA/bin:$PATH
  export TORCH_CUDA_ARCH_LIST=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader | head -1)
  cd $N
  python3 scripts/install.py -m FasterGS || true
  if ! PYTHONPATH=$N/src python3 -c "from Methods.FasterGS.FasterGSCudaBackend import diff_rasterize"; then
    echo "install.py yetmedi; arka uç pip ile derleniyor"
    pip install ./src/Methods/FasterGS/FasterGSCudaBackend --no-build-isolation
  fi
) > "$LOGS/kurulum_fgs_derleme.log" 2>&1
RC=$?
say "derleme rc=$RC ($(tail -1 "$LOGS/kurulum_fgs_derleme.log" | cut -c1-200))"
if ok; then say "Faster-GS KURULUM BİTTİ ($(( ($(date +%s) - T0) / 60 )) dk)"; else
  cd $N && PYTHONPATH=$N/src python3 -c "from Methods.FasterGS.FasterGSCudaBackend import diff_rasterize" >> "$LOGS/kurulum_fgs_derleme.log" 2>&1
  say "KURULUM HATASI (Faster-GS): $(tail -1 "$LOGS/kurulum_fgs_derleme.log" | cut -c1-200)"; exit 1
fi
