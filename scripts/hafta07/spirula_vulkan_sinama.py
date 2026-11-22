"""Colab'da Spirula Studio (Vulkan) çalışır mı? Tek hücrelik sınama; eğitim yapmaz.

Kullanım (GPU'lu çalışma zamanı; T4 yeterli, L4 şart değil):
    !python spirula_vulkan_sinama.py
ya da içeriği bir hücreye yapıştır.

Adımlar:
 1) Vulkan yükleyicisi + vulkaninfo kurulur.
 2) NVIDIA'nın Vulkan kitaplığı aranır; ICD dosyası yoksa yazılır.
    Kitaplık hiç yoksa sürücüyle aynı sürümdeki libnvidia-gl paketi denenir.
 3) vulkaninfo özetinde NVIDIA kartı mı, llvmpipe (CPU) mi görünüyor, yazılır.
 4) Spirula'nın Ubuntu Vulkan sürümü (resmî GitHub sürümü, ~84 MB) ayrı klasöre
    indirilir; `spirula --help` ve `spirula train --help` çıktısı kaydedilir.
Çıktı: /content/spirula_sinama/rapor.txt (hücre çıktısına da basılır).
"""
import glob
import json
import os
import subprocess
from pathlib import Path

SURUM = "2026.11.12"
URL = (f"https://github.com/harry7557558/spirula-studio/releases/download/v{SURUM}/"
       f"spirula-{SURUM}-ubuntu-vulkan-x86_64.zip")
KOK = Path("/content/spirula_sinama")
BIN = KOK / "spirula"          # indirilen dosyalar yalnız burada
ICD = Path("/etc/vulkan/icd.d/nvidia_icd.json")
rapor = []


def sh(cmd: str, t: int = 600) -> str:
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t)
    return (r.stdout + r.stderr).strip()


def yaz(baslik: str, metin: str) -> None:
    rapor.append(f"== {baslik}\n{metin}\n")
    print(rapor[-1], flush=True)


def nvidia_kitaplik() -> str | None:
    """Vulkan ICD olarak kullanılabilecek NVIDIA kitaplığı (tam yol)."""
    # Colab ekransız: GLX kitaplığı vkCreateInstance vermiyor, EGL veriyor (14.11.2026, T4, sürücü 580.82.07)
    for ad in ("libEGL_nvidia.so.0", "libGLX_nvidia.so.0"):
        for kok in ("/usr/lib64-nvidia", "/usr/lib/x86_64-linux-gnu", "/usr/lib"):
            bulunan = glob.glob(f"{kok}/**/{ad}", recursive=True)
            if bulunan:
                return bulunan[0]
    return None


KOK.mkdir(parents=True, exist_ok=True)
surucu = sh("nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader")
yaz("GPU ve sürücü", surucu or "nvidia-smi yok: GPU'lu çalışma zamanı seç")
yaz("İşletim sistemi", sh("grep PRETTY_NAME /etc/os-release; ldd --version | head -1"))

sh("apt-get -qq update; apt-get -qq install -y libvulkan1 vulkan-tools unzip", 900)

kit = nvidia_kitaplik()
if not kit and surucu:
    ana = surucu.split(",")[1].strip().split(".")[0]
    yaz("libnvidia-gl denemesi", sh(f"apt-get -qq install -y libnvidia-gl-{ana} 2>&1 | tail -5", 900))
    kit = nvidia_kitaplik()
yaz("NVIDIA Vulkan kitaplığı", kit or "BULUNAMADI (kapsayıcıda yalnız hesaplama kitaplıkları var)")

var_olan = glob.glob("/usr/share/vulkan/icd.d/nvidia*.json") + glob.glob("/etc/vulkan/icd.d/nvidia*.json")
if kit and not var_olan:
    ICD.parent.mkdir(parents=True, exist_ok=True)
    ICD.write_text(json.dumps({"file_format_version": "1.0.0",
                               "ICD": {"library_path": kit, "api_version": "1.3.0"}}))
    var_olan = [str(ICD)]
yaz("ICD dosyaları", "\n".join(var_olan) or "yok")

ozet = sh("vulkaninfo --summary 2>&1 | grep -iE 'deviceName|deviceType|driverName|apiVersion|ERROR' | head -20")
yaz("vulkaninfo", ozet or "çıktı yok")
nvidia_gorunuyor = any(k in ozet for k in ("NVIDIA", "Tesla", "L4"))
yaz("SONUÇ: Vulkan NVIDIA kartını görüyor mu", "EVET" if nvidia_gorunuyor else "HAYIR (yalnız CPU/llvmpipe ya da hiç aygıt yok)")

zipf = KOK / "spirula.zip"
if not zipf.exists():
    yaz("İndirme", sh(f"wget -q -O {zipf} '{URL}' && ls -la {zipf}", 900))
BIN.mkdir(exist_ok=True)
sh(f"unzip -o -q {zipf} -d {BIN}")
aday = [p for p in BIN.rglob("spirula*") if p.is_file() and os.access(p, os.X_OK)] or \
       [p for p in BIN.rglob("spirula") if p.is_file()]
yaz("Arşiv içeriği", sh(f"find {BIN} -maxdepth 2 | head -40"))
if aday:
    prog = aday[0]
    sh(f"chmod +x {prog}")
    yaz("Eksik kitaplıklar (ldd)", sh(f"ldd {prog} | grep 'not found'") or "yok")
    yaz("spirula --help", sh(f"cd {prog.parent} && ./{prog.name} --help 2>&1 | head -80", 120))
    yaz("spirula train --help", sh(f"cd {prog.parent} && ./{prog.name} train --help 2>&1 | head -150", 120))
else:
    yaz("spirula", "arşivde çalıştırılabilir dosya bulunamadı")

(KOK / "rapor.txt").write_text("\n".join(rapor), encoding="utf-8")
print("Rapor:", KOK / "rapor.txt")
