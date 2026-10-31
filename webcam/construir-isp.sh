#!/bin/bash
# Baixa e compila (sem root) a pilha de userspace da Intel para o ISP do IPU6:
#   ipu6-camera-bins (bibliotecas proprietarias ISP/AIQ, variante ipu6 = Tiger Lake)
#   ipu6-camera-hal  (HAL do ISP de hardware)
#   icamerasrc       (plugin GStreamer, branch icamerasrc_slim_api)
# Tudo e instalado em webcam/stage/usr/local; a copia para /usr/local fica para instalar-isp.sh.
# Uso: ./webcam/construir-isp.sh
set -euo pipefail
cd "$(dirname "$0")"
SRC="$PWD/src"; ST="$PWD/stage"; LOG="$PWD/construir-isp.log"
mkdir -p "$SRC"; : > "$LOG"
log(){ printf '\n==> %s\n' "$*" | tee -a "$LOG"; }

log "1/4 Clonando fontes (Intel)"
[ -d "$SRC/ipu6-camera-bins" ] || git clone --depth 1 https://github.com/intel/ipu6-camera-bins "$SRC/ipu6-camera-bins" 2>&1 | tee -a "$LOG"
[ -d "$SRC/ipu6-camera-hal" ]  || git clone --depth 1 https://github.com/intel/ipu6-camera-hal  "$SRC/ipu6-camera-hal"  2>&1 | tee -a "$LOG"
[ -d "$SRC/icamerasrc" ]       || git clone --depth 1 -b icamerasrc_slim_api https://github.com/intel/icamerasrc "$SRC/icamerasrc" 2>&1 | tee -a "$LOG"

log "2/4 Staging das bibliotecas ipu6 (Tiger Lake) em $ST/usr/local"
rm -rf "$ST"; mkdir -p "$ST/usr/local/lib/pkgconfig" "$ST/usr/local/include"
( cd "$SRC/ipu6-camera-bins/lib"
  for f in lib*-ipu6.so.*; do cp -P "$f" "$ST/usr/local/lib/"; ln -sf "$f" "$ST/usr/local/lib/${f%.*}"; done
  cp libipu6.a libia_p2p-ipu6.a "$ST/usr/local/lib/" )
cp -r "$SRC/ipu6-camera-bins/include/ipu6" "$ST/usr/local/include/"
# Durante o build os .pc apontam para o staging (prefixo absoluto); instalar-isp.sh corrige para /usr/local.
for pc in ia_imaging-ipu6.pc libgcss-ipu6.pc libipu6.pc; do
  sed "s|^prefix=/usr\$|prefix=$ST/usr/local|" "$SRC/ipu6-camera-bins/lib/pkgconfig/$pc" > "$ST/usr/local/lib/pkgconfig/$pc"
done
export PKG_CONFIG_PATH="$ST/usr/local/lib/pkgconfig"
pkg-config --exists libipu6 && echo "pkg-config OK: $(pkg-config --libs libipu6)"

log "3/4 Compilando ipu6-camera-hal (IPU_VER=ipu6)"
sed -i 's/-Werror/-Wno-error/g' "$SRC/ipu6-camera-hal/CMakeLists.txt"
rm -rf "$SRC/ipu6-camera-hal/build"; mkdir -p "$SRC/ipu6-camera-hal/build"
( cd "$SRC/ipu6-camera-hal/build"
  cmake -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_INSTALL_PREFIX=/usr/local -DCMAKE_INSTALL_LIBDIR=lib \
        -DIPU_VER=ipu6 -DUSE_PG_LITE_PIPE=ON -DBUILD_CAMHAL_ADAPTOR=ON -DBUILD_CAMHAL_PLUGIN=ON .. >>"$LOG" 2>&1
  make -j"$(nproc)" >>"$LOG" 2>&1
  make DESTDIR="$ST" install >>"$LOG" 2>&1 )
ls "$ST/usr/local/lib/libcamhal.so"* && echo "HAL OK"

log "4/4 Compilando icamerasrc"
# libcamhal.pc gerado pelo cmake aponta para /usr/local (ainda nao instalado): usa uma copia com o prefixo do staging
mkdir -p "$ST/pc-build"; sed "s|/usr/local|$ST/usr/local|g" "$ST/usr/local/lib/pkgconfig/libcamhal.pc" > "$ST/pc-build/libcamhal.pc"
export PKG_CONFIG_PATH="$ST/pc-build:$ST/usr/local/lib/pkgconfig"
( cd "$SRC/icamerasrc"
  export CHROME_SLIM_CAMHAL=ON
  export LDFLAGS="-L$ST/usr/local/lib -Wl,-rpath-link,$ST/usr/local/lib"
  ./autogen.sh >>"$LOG" 2>&1
  ./configure --prefix=/usr/local --enable-gstdrmformat=yes >>"$LOG" 2>&1
  make -j"$(nproc)" >>"$LOG" 2>&1
  make DESTDIR="$ST" install >>"$LOG" 2>&1 )
ls "$ST/usr/local/lib/gstreamer-1.0/libgsticamerasrc.so" && echo "icamerasrc OK"

log "Perfil do HAL: sensor ov01a1s na porta CSI2 5 desta placa"
sed -i 's/ov01a1s-uf-1/ov01a1s-uf-5/' "$ST/usr/local/etc/camera/ipu6/libcamhal_profile.xml"
grep -o "ov01a1s-uf-[0-9]" "$ST/usr/local/etc/camera/ipu6/libcamhal_profile.xml"
echo; echo "BUILD CONCLUIDO. Agora: sudo ./webcam/instalar-isp.sh"
