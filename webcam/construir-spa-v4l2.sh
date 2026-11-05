#!/bin/bash
# Compila (sem root) o plugin SPA v4l2 do PipeWire com MAX_DEVICES=256 em vez de 64.
#
# Por que: o monitor V4L2 do PipeWire (spa/plugins/v4l2/v4l2-udev.c) registra todo /dev/videoN na ordem do
# udev, sem olhar capacidades, num vetor de 64 posicoes. O IPU6 do NUC M15 cria 64 nos brutos (PCI, enumerado
# antes de USB e virtual), entao qualquer webcam USB (ex.: EMEET em /dev/video65) e descartada em silencio e
# nao aparece no wpctl, no GNOME nem no Firefox (que lista pelo PipeWire). Desvincular o driver ISYS resolve,
# mas derruba o kernel 7.0.0-42 se algum processo fechar um no depois (ver README); recompilar o plugin e seguro.
#
# Sem meson/ninja: compila os 4 .c direto com gcc, com um config.h minimo e um shim de <systemd/sd-login.h>
# (libsystemd-dev nao instalado; linka direto em libsystemd.so.0 como o plugin da distro).
# Uso: ./webcam/construir-spa-v4l2.sh   -> webcam/src/pipewire/build/libspa-v4l2.so ; depois sudo ./webcam/instalar-spa-v4l2.sh
set -euo pipefail
cd "$(dirname "$0")"
VER=$(pipewire --version 2>/dev/null | sed -n 's/.*libpipewire \([0-9.]*\).*/\1/p' | head -1)
[ -n "$VER" ] || { echo "pipewire nao encontrado"; exit 1; }
SRC=src/pipewire; TAR="$SRC/pipewire-$VER.tar.gz"; TREE="$SRC/pipewire-$VER"; B="$SRC/build"
mkdir -p "$SRC" "$B/systemd"
if [ ! -d "$TREE" ]; then
  [ -f "$TAR" ] || curl -fL -o "$TAR" "https://github.com/PipeWire/pipewire/archive/refs/tags/$VER.tar.gz"
  tar -xzf "$TAR" -C "$SRC"
fi
F="$TREE/spa/plugins/v4l2/v4l2-udev.c"
grep -q "define MAX_DEVICES	64" "$F" && sed -i 's/^#define MAX_DEVICES\t64$/#define MAX_DEVICES\t256  \/* NUC M15: era 64; o IPU6 cria 64 nos brutos e derrubava loopbacks e webcams USB *\//' "$F"
grep -q "define MAX_DEVICES	256" "$F" || { echo "nao achei MAX_DEVICES em $F (versao diferente? ajuste o sed)"; exit 1; }
printf '/* config.h minimo para compilar so o plugin SPA v4l2 fora do meson */\n#define HAVE_LIBUDEV 1\n#define HAVE_LOGIND 1\n' > "$B/config.h"
cat > "$B/systemd/sd-login.h" <<'EOF'
/* Shim minimo de <systemd/sd-login.h> (libsystemd-dev nao instalado): so o que v4l2-udev.c usa. */
#pragma once
typedef struct sd_login_monitor sd_login_monitor;
int sd_login_monitor_new(const char *category, sd_login_monitor **ret);
sd_login_monitor *sd_login_monitor_unref(sd_login_monitor *m);
int sd_login_monitor_flush(sd_login_monitor *m);
int sd_login_monitor_get_fd(sd_login_monitor *m);
EOF
P="$TREE/spa/plugins/v4l2"
gcc -shared -fPIC -O2 -fvisibility=hidden -D_GNU_SOURCE -Wall -Wno-unused-function \
    -I"$B" -I"$TREE/spa/include" -I"$P" "$P/v4l2.c" "$P/v4l2-device.c" "$P/v4l2-source.c" "$P/v4l2-udev.c" \
    -o "$B/libspa-v4l2.so" $(pkg-config --cflags --libs libudev) -l:libsystemd.so.0 -lm
echo "$VER" > "$B/VERSION"
echo "== $B/libspa-v4l2.so (PipeWire $VER) =="
nm -D "$B/libspa-v4l2.so" | grep -q " T spa_handle_factory_enum" && echo "export spa_handle_factory_enum: ok" || { echo "FALTA spa_handle_factory_enum"; exit 1; }
ldd "$B/libspa-v4l2.so" | grep -E "udev|systemd|not found"
echo "Agora: sudo ./webcam/instalar-spa-v4l2.sh"
