#!/bin/bash
# Instala (root) o plugin SPA v4l2 recompilado (MAX_DEVICES=256) e faz o PipeWire/WirePlumber do usuario
# carrega-lo no lugar do da distro, sem tocar nos arquivos do pacote.
#
# Como: /usr/local/lib/spa-0.2/ recebe symlinks para todos os subdiretorios de plugins do sistema, menos
# v4l2, que vem do build. SPA_PLUGIN_DIR (lista separada por ':', suportada pelo libpipewire) e definido em
# /etc/environment.d para a sessao do usuario; vale apos relogar (ou: systemctl --user set-environment ... e
# restart de pipewire e wireplumber, feito no final).
# Quando o pacote pipewire atualizar: a versao em webcam/src/pipewire/build/VERSION precisa bater com
# `pipewire --version`; refaca ./webcam/construir-spa-v4l2.sh e este script.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "rode com sudo"; exit 1; }
cd "$(dirname "$0")"
U="${SUDO_USER:-$(logname 2>/dev/null || id -un)}"
B=src/pipewire/build; SYS=/usr/lib/x86_64-linux-gnu/spa-0.2; LOCAL=/usr/local/lib/spa-0.2
[ -f "$B/libspa-v4l2.so" ] || { echo "compile antes: ./webcam/construir-spa-v4l2.sh"; exit 1; }
VER_SO=$(cat "$B/VERSION"); VER_PW=$(pipewire --version | sed -n 's/.*libpipewire \([0-9.]*\).*/\1/p' | head -1)
[ "$VER_SO" = "$VER_PW" ] || { echo "plugin compilado para $VER_SO, pipewire instalado e $VER_PW: recompile"; exit 1; }
install -d "$LOCAL/v4l2"
install -m 644 "$B/libspa-v4l2.so" "$LOCAL/v4l2/libspa-v4l2.so"
for d in "$SYS"/*/; do n=$(basename "$d"); [ "$n" = v4l2 ] && continue; ln -sfn "$d" "$LOCAL/$n"; done
ln -sfn "$SYS/libspa.so" "$LOCAL/libspa.so" 2>/dev/null || true
cat > /etc/environment.d/60-nuc-m15-spa-v4l2.conf <<EOF
# NUC M15: plugin SPA v4l2 do PipeWire recompilado com MAX_DEVICES=256 (ver nuc-m15-linux/webcam/).
# /usr/local/lib/spa-0.2 tem symlinks para os demais plugins do sistema.
SPA_PLUGIN_DIR=$LOCAL
EOF
echo "instalado: $LOCAL/v4l2/libspa-v4l2.so (PipeWire $VER_SO); SPA_PLUGIN_DIR=$LOCAL em /etc/environment.d (vale ao relogar)"
echo "aplicando agora na sessao de $U:"
sudo -u "$U" XDG_RUNTIME_DIR="/run/user/$(id -u "$U")" bash -c "systemctl --user set-environment SPA_PLUGIN_DIR=$LOCAL && systemctl --user restart pipewire wireplumber && sleep 3 && wpctl status | sed -n '/^Video/,/^Settings/p' | sed -n '/Sources:/,/Filters:/p' | grep -vE 'Filters|│ *\$'"
