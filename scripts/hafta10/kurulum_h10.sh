#!/bin/bash
# Hafta 10 Colab kurulumu (L4): Spirula (Vulkan) + pycolmap/gsplat (ana ortam) + LoopMap (ayrı sanal ortam) + LoopMap ağırlıkları.
# LichtFeld Studio ayrıca, arka planda Hafta 9'un kurulum_lf.sh'i ile kurulur (Drive önbelleğinden, L4 derlemesi).
# Kullanım: HF_TOKEN=... bash kurulum_h10.sh <gunluk_klasoru>
set -u
LOGS="$1"; mkdir -p "$LOGS"
SURUM=2026.11.12
say() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$LOGS/kurulum.log"; }
T0=$(date +%s)
say "kurulum başladı | $(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader) | python $(python3 -V 2>&1)"
command -v rsync > /dev/null || { apt-get -qq update > /dev/null 2>&1; apt-get -qq install -y rsync > /dev/null 2>&1; }

# 1) Spirula (hafta 8-9 ile aynı sürüm)
if [ ! -f /etc/vulkan/icd.d/nvidia_icd.json ]; then
  apt-get -qq install -y libvulkan1 vulkan-tools unzip > /dev/null 2>&1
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
say "Spirula: $( [ -x /content/h9/bin/spirula ] && echo var || echo YOK ) | Vulkan: $VK"
XDG_RUNTIME_DIR=/tmp /content/h9/bin/spirula train --help > "$LOGS/spirula_train_yardim.txt" 2>&1

# 2) Ana ortam: pycolmap (okuma/yazma, bozulma düzeltme), ölçüm araçları, gsplat (ilk kullanımda derlenir)
pip install -q "pycolmap==4.2.1" > "$LOGS/kurulum_pip.log" 2>&1 || pip install -q pycolmap >> "$LOGS/kurulum_pip.log" 2>&1
pip install -q plyfile lpips torchmetrics scipy matplotlib gsplat >> "$LOGS/kurulum_pip.log" 2>&1
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH
export TORCH_CUDA_ARCH_LIST=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader | head -1)
python3 -c "import torch, gsplat; from gsplat import rasterization
m=torch.zeros(4,3,device='cuda'); q=torch.tensor([[1.,0,0,0]]*4,device='cuda'); s=torch.full((4,3),.1,device='cuda')
o=torch.ones(4,device='cuda'); c=torch.rand(4,3,device='cuda'); V=torch.eye(4,device='cuda')[None]; V[0,2,3]=3
K=torch.tensor([[[50.,0,32],[0,50,32],[0,0,1]]],device='cuda')
rasterization(m,q,s,o,c,V,K,64,64); print('gsplat', gsplat.__version__)" > "$LOGS/kurulum_gsplat.log" 2>&1
say "pycolmap: $(python3 -c 'import pycolmap; print(pycolmap.__version__)' 2>&1 | tail -1) | gsplat: $(tail -1 "$LOGS/kurulum_gsplat.log")"

# 3) LoopMap: ayrı sanal ortam (Colab'ın torch'una dokunmaz), Python 3.12
if [ ! -x /content/lmenv/bin/python ] || ! /content/lmenv/bin/python -c "import loopmap" 2>/dev/null; then
  (
    set -e
    pip install -q uv
    uv venv -q /content/lmenv --python 3.12
    uv pip install -q --python /content/lmenv/bin/python torch torchvision --index-url https://download.pytorch.org/whl/cu128
    uv pip install -q --python /content/lmenv/bin/python "loopmap @ git+https://github.com/facebookresearch/loopmap" huggingface_hub
  ) > "$LOGS/kurulum_loopmap.log" 2>&1
fi
/content/lmenv/bin/python -c "import loopmap, torch, triton; print('loopmap', getattr(loopmap,'__version__','?'), 'torch', torch.__version__, 'triton', triton.__version__, torch.cuda.get_device_name(0))" \
  >> "$LOGS/kurulum_loopmap.log" 2>&1
say "LoopMap: $(tail -1 "$LOGS/kurulum_loopmap.log")"

# 4) LoopMap ağırlıkları (Hugging Face'te kapılı: hesabın erişim onayı ve Colab Secrets'ta HF_TOKEN gerekir)
if [ ! -f /content/lm_ckpt/model.safetensors ]; then
  /content/lmenv/bin/python - > "$LOGS/kurulum_agirlik.log" 2>&1 <<'EOF'
import os
from huggingface_hub import hf_hub_download
p = hf_hub_download("facebook/loopmap", "model.safetensors", local_dir="/content/lm_ckpt", token=os.environ.get("HF_TOKEN") or None)
print("indi", p, os.path.getsize(p) // 2**20, "MiB")
EOF
fi
if [ -f /content/lm_ckpt/model.safetensors ]; then say "LoopMap ağırlıkları hazır ($(du -h /content/lm_ckpt/model.safetensors | cut -f1))"
else say "UYARI LoopMap ağırlıkları inmedi: $(tail -2 "$LOGS/kurulum_agirlik.log" | tr '\n' ' ' | cut -c1-300)"; fi
say "KURULUM BİTTİ ($(( ($(date +%s) - T0) / 60 )) dk)"
