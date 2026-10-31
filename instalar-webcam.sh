#!/bin/bash
# Instala via DKMS o ipu-bridge com OVTI01AF e o driver do sensor ov01a1s,
# para a webcam MIPI (OmniVision OV01A1S atras do Intel IPU6) do NUC M15 / Avell B.ON.
# Uso: sudo ./instalar-webcam.sh
set -u
cd "$(dirname "$0")" || exit 1
[ "$(id -u)" -eq 0 ] || { echo "Execute com sudo: sudo $0"; exit 1; }
KVER=$(uname -r)

echo "==> 0/4 Hardware"
if lspci -nn | grep -q '8086:9a19'; then
  echo "IPU6 Tiger Lake presente em $(lspci -nn | grep 8086:9a19 | cut -d' ' -f1)"; IPU=1
else
  echo "AVISO: IPU6 [8086:9a19] NAO esta no barramento PCI. O firmware esta ocultando a camera."
  echo "       Reinicie, entre na BIOS (F2) > Onboard Devices > Webcam > Enabled, salve (F10)."
  echo "       Os drivers serao instalados mesmo assim e carregarao sozinhos no proximo boot."; IPU=0
fi
ls /sys/bus/i2c/devices/ | grep -q OVTI01AF && echo "Sensor ACPI OVTI01AF presente" || echo "AVISO: sensor OVTI01AF ausente"

install_pkg() { # nome versao dir
  local n=$1 v=$2 d=$3 src=/usr/src/$1-$2
  echo "==> DKMS $n/$v"
  dkms status "$n/$v" 2>/dev/null | grep -q installed && { dkms remove "$n/$v" --all >/dev/null 2>&1 || true; }
  rm -rf "$src"; mkdir -p "$src"; cp -r "$d"/. "$src"/
  dkms add "$n/$v" >/dev/null 2>&1 || true
  dkms build "$n/$v" -k "$KVER" || { echo "FALHA no build de $n. Log: /var/lib/dkms/$n/$v/build/make.log"; exit 1; }
  dkms install "$n/$v" -k "$KVER" --force || exit 1
}
echo "==> 1/4 Instalando modulos"
install_pkg ipu-bridge-ovti01af 7.0.0-42.42 webcam/ipu-bridge-ovti01af
install_pkg ov01a1s-ovti01af 1.0 webcam/ov01a1s-ovti01af
depmod -a
echo "==> 2/4 Verificando qual ipu-bridge sera carregado"
modinfo -n ipu-bridge; modinfo ipu-bridge | grep -E "^filename"; zstdcat "$(modinfo -n ipu-bridge)" 2>/dev/null | strings | grep -c OVTI01AF | sed 's/^/entradas OVTI01AF no modulo: /'
modinfo ov01a1s | grep -E "^(filename|alias)"

if [ "$IPU" = "1" ]; then
  echo "==> 3/4 Recarregando drivers"
  modprobe -r intel-ipu6-isys intel-ipu6 ov01a1s ipu-bridge 2>/dev/null
  dmesg -C
  modprobe ipu-bridge && modprobe ov01a1s && modprobe intel-ipu6
  sleep 6
  echo "==> 4/4 Resultado"
  dmesg | grep -iE "ipu6|ipu-bridge|ov01a1s|int3472" | tail -40
  echo "--- media devices"; ls -la /dev/media* 2>&1
  for m in /dev/media*; do media-ctl -d "$m" -p 2>/dev/null | grep -E "^- entity|driver|model" | head -12; done
  echo "--- libcamera"; sudo -u "${SUDO_USER:-$USER}" cam -l 2>&1 | tail -5
else
  echo "==> 3/4 e 4/4 pulados: habilite a Webcam na BIOS, reinicie e rode ./testar-webcam.sh"
fi
