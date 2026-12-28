#!/bin/bash
# LichtFeld Studio (MrNeRF/LichtFeld-Studio) Colab derlemesi: Ubuntu 24.04, CUDA 12.8, GCC 14, vcpkg (CI ile aynı yol).
# Kullanım: bash kurulum_lf.sh <gunluk_klasoru> <drive_onbellek_klasoru>
set -u
LOGS="$1"; ONB="$2"; mkdir -p "$LOGS" "$ONB"
CUDA=/usr/local/cuda-12.8
SURUM=v0.5.4.3
DIST=/content/lfs_dist
say() { echo "$(date -u '+%F %T') UTC $*" | tee -a "$LOGS/kurulum_lf.log"; }
T0=$(date +%s)
calisiyor() { [ -n "$(lfs_bin)" ] && "$(lfs_bin)" --help > /dev/null 2>&1; }
lfs_bin() { ls $DIST/bin/LichtFeld-Studio /content/lfs/build/LichtFeld-Studio 2>/dev/null | head -1; }
# Kurulu ikili kütüphanelerini $DIST/lib ve sürücü klasöründe arar (rpath yok); eksik kalanları derleme ağacından tamamla
ldyol() { mkdir -p $DIST/lib; printf '/usr/lib64-nvidia\n%s/lib\n' $DIST > /etc/ld.so.conf.d/lfs.conf; ldconfig 2>/dev/null; }
tamamla() {
  [ -x $DIST/bin/LichtFeld-Studio ] || return 0
  for n in $(ldd $DIST/bin/LichtFeld-Studio 2>/dev/null | awk '/not found/{print $1}'); do
    f=$(find /content/lfs/build -name "$n" 2>/dev/null | head -1); [ -n "$f" ] && cp -nL "$f" $DIST/lib/ && say "eksik kütüphane eklendi: $n"
  done; ldconfig 2>/dev/null
}

say "LichtFeld kurulumu başladı | $(nvidia-smi --query-gpu=name,compute_cap,driver_version --format=csv,noheader) | CPU $(nproc)"
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq xvfb xauth > /dev/null 2>&1
ldyol

# Drive önbelleği (daha önce derlendiyse)
if [ -f "$ONB/lfs_dist_$SURUM.tgz" ] && ! calisiyor; then
  mkdir -p $DIST && tar xzf "$ONB/lfs_dist_$SURUM.tgz" -C $DIST
  calisiyor && say "önbellekten açıldı: $(lfs_bin)"
fi
if calisiyor; then say "LichtFeld hazır: $(lfs_bin)"; echo "$(lfs_bin)" > /content/lfs_bin.txt; exit 0; fi
(
  set -e
  apt-get update -qq || true
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git curl unzip zip tar pkg-config gcc-14 g++-14 ninja-build \
    python3-dev nasm autoconf autoconf-archive automake libtool libxinerama-dev libxcursor-dev xorg-dev libglu1-mesa-dev \
    libwayland-dev libxkbcommon-dev libegl-dev libdecor-0-dev libibus-1.0-dev libdbus-1-dev libsystemd-dev libgtk-3-dev > /dev/null
  pip install -q "cmake==4.4.0"
  if [ ! -x $CUDA/bin/nvcc ]; then
    if ! apt-cache policy cuda-toolkit-12-8 2>/dev/null | grep -q Candidate; then
      wget -q https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/cuda-keyring_1.1-1_all.deb -O /tmp/ck.deb
      dpkg -i /tmp/ck.deb && { apt-get update -qq || true; }
    fi
    DEBIAN_FRONTEND=noninteractive apt-get install -y -qq cuda-toolkit-12-8 > /dev/null
  fi
  echo "cmake $(cmake --version | head -1) | gcc $(gcc-14 -dumpversion) | nvcc $($CUDA/bin/nvcc --version | tail -2 | head -1)"
  export VCPKG_ROOT=/content/vcpkg
  [ -x $VCPKG_ROOT/vcpkg ] || { git clone -q https://github.com/microsoft/vcpkg.git $VCPKG_ROOT && $VCPKG_ROOT/bootstrap-vcpkg.sh -disableMetrics; }
  [ -d /content/lfs ] || git clone -q --recursive --branch $SURUM https://github.com/MrNeRF/LichtFeld-Studio /content/lfs
  cd /content/lfs
  ARCH=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader | head -1 | tr -d '.')
  export CC=gcc-14 CXX=g++-14 CUDA_PATH=$CUDA CUDA_HOME=$CUDA PATH=$CUDA/bin:$PATH
  cmake -B build -S . -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_CUDA_COMPILER=$CUDA/bin/nvcc -DCUDAToolkit_ROOT=$CUDA -DCMAKE_CUDA_HOST_COMPILER=g++-14 \
    -DCMAKE_CUDA_ARCHITECTURES="$ARCH" -DLFS_ENFORCE_LINUX_GUI_BACKENDS=OFF -DBUILD_PYTHON_STUBS=OFF \
    -DCMAKE_TOOLCHAIN_FILE=$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake
  cmake --build build -j $(nproc)
  ls -la build/LichtFeld-Studio
  cmake --install build --prefix $DIST || echo "install adımı başarısız (build içinden çalıştırılacak)"
) > "$LOGS/kurulum_lf_derleme.log" 2>&1
RC=$?
ldyol; tamamla
say "derleme rc=$RC ($(tail -1 "$LOGS/kurulum_lf_derleme.log" | cut -c1-200))"
if ! calisiyor; then
  # GUI arka ucu olmadan açılmıyorsa sanal ekranla dene
  B=$(lfs_bin)
  if [ -n "$B" ] && xvfb-run -a "$B" --help > /dev/null 2>&1; then say "yalnız xvfb ile açılıyor"; echo "XVFB" > /content/lfs_xvfb.txt
  else say "KURULUM HATASI (LichtFeld)"; exit 1; fi
fi
B=$(lfs_bin); echo "$B" > /content/lfs_bin.txt
"$B" --help > "$LOGS/lfs_yardim.txt" 2>&1 || xvfb-run -a "$B" --help > "$LOGS/lfs_yardim.txt" 2>&1
[ -x $DIST/bin/LichtFeld-Studio ] && tar czf "$ONB/lfs_dist_$SURUM.tgz" -C $DIST . && say "Drive önbelleğine yazıldı"
say "LichtFeld KURULUM BİTTİ ($(( ($(date +%s) - T0) / 60 )) dk): $B"
