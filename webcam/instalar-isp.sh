#!/bin/bash
# Instala (root) o que construir-isp.sh preparou: libs/HAL/icamerasrc em /usr/local, modulo PSYS via DKMS,
# permissoes, dispositivo v4l2loopback "IPU6 ISP Camera" (/dev/video90) e servico de usuario.
# Uso: sudo ./webcam/instalar-isp.sh
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" -eq 0 ] || { echo "Execute com sudo"; exit 1; }
ST="$PWD/stage"; KVER=$(uname -r); U="${SUDO_USER:-$(logname 2>/dev/null || id -un)}"
[ -f "$ST/usr/local/lib/libcamhal.so" ] || { echo "Rode antes ./webcam/construir-isp.sh"; exit 1; }

echo "==> 1/6 Copiando para /usr/local"
cp -a "$ST/usr/local/." /usr/local/
# os .pc do staging apontavam para o staging durante o build; corrige para /usr/local
sed -i "s|^prefix=.*|prefix=/usr/local|" /usr/local/lib/pkgconfig/ia_imaging-ipu6.pc /usr/local/lib/pkgconfig/libgcss-ipu6.pc /usr/local/lib/pkgconfig/libipu6.pc
ldconfig

echo "==> 2/6 Modulo PSYS (DKMS)"
rm -rf /usr/src/intel-ipu6-psys-71bddb5; mkdir -p /usr/src/intel-ipu6-psys-71bddb5
cp -r intel-ipu6-psys/. /usr/src/intel-ipu6-psys-71bddb5/
dkms add intel-ipu6-psys/71bddb5 >/dev/null 2>&1 || true
dkms build intel-ipu6-psys/71bddb5 -k "$KVER"
dkms install intel-ipu6-psys/71bddb5 -k "$KVER" --force
depmod -a

echo "==> 3/6 Permissoes e diretorios"
cat > /etc/udev/rules.d/70-ipu6-psys.rules <<'R'
SUBSYSTEM=="intel-ipu6-psys", KERNEL=="ipu-psys0", GROUP="video", MODE="0660", TAG+="uaccess"
R
echo 'd /run/camera 0777 root root -' > /etc/tmpfiles.d/ipu6-camera.conf
systemd-tmpfiles --create /etc/tmpfiles.d/ipu6-camera.conf
udevadm control --reload
modprobe intel-ipu6-psys && sleep 2
udevadm trigger --subsystem-match=intel-ipu6-psys || true
ls -la /dev/ipu-psys0

echo "==> 4/6 Dispositivo v4l2loopback dedicado (/dev/video90), sem mexer no Iriun"
cat > /etc/systemd/system/ipu6-loopback.service <<'S'
[Unit]
Description=v4l2loopback device for Intel IPU6 ISP camera
After=systemd-modules-load.service
ConditionPathExists=/dev/v4l2loopback

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/v4l2loopback-ctl add -n "IPU6 ISP Camera" -x 1 /dev/video90
ExecStop=/usr/bin/v4l2loopback-ctl delete /dev/video90

[Install]
WantedBy=multi-user.target
S
systemctl daemon-reload
systemctl enable --now ipu6-loopback.service
install -m 644 71-ipu6-loopback-caps.rules /etc/udev/rules.d/71-ipu6-loopback-caps.rules
udevadm control --reload; udevadm trigger /dev/video90 2>/dev/null || true
ls -la /dev/video90

echo "==> 5/6 Servico de usuario ipu6-webcam (sob demanda: ISP -> /dev/video90 + no PipeWire)"
install -d /usr/local/lib/systemd/user
rm -f /usr/local/bin/ipu6-webcam-start  # ponte antiga (sempre ligada), substituida pelo controlador sob demanda
install -m 755 ipu6-webcam-ondemand.py /usr/local/bin/ipu6-webcam-ondemand
install -m 644 ipu6-webcam.service /usr/local/lib/systemd/user/ipu6-webcam.service
# helper root que desvincula o driver ISYS em repouso (64 nos brutos somem; PipeWire volta a ver webcams USB)
install -m 755 ipu6-isys-ctl /usr/local/sbin/ipu6-isys-ctl
echo "$U ALL=(root) NOPASSWD: /usr/local/sbin/ipu6-isys-ctl" > /etc/sudoers.d/ipu6-isys
chmod 440 /etc/sudoers.d/ipu6-isys; visudo -cf /etc/sudoers.d/ipu6-isys

echo "==> 6/6 WirePlumber: esconder os nos brutos do IPU6, a camera libcamera (RGB-IR sem ISP) e o V4L2 duplicado"
HOME_U=$(getent passwd "$U" | cut -d: -f6)
install -d -o "$U" -g "$U" "$HOME_U/.config/wireplumber/wireplumber.conf.d"
cat > "$HOME_U/.config/wireplumber/wireplumber.conf.d/51-ipu6-hide-libcamera.conf" <<'C'
# A camera libcamera "ov01a1s" entrega cores erradas (sensor RGB-IR sem ISP) e conflita com o
# servico ipu6-webcam, que publica a imagem processada em /dev/video90 ("IPU6 ISP Camera").
monitor.libcamera.rules = [
  { matches = [ { device.name = "~libcamera_device.*" } ]
    actions = { update-props = { device.disabled = true } } }
]
C
chown "$U:$U" "$HOME_U/.config/wireplumber/wireplumber.conf.d/51-ipu6-hide-libcamera.conf"
install -m 644 -o "$U" -g "$U" 50-ipu6-hide-raw-v4l2.conf "$HOME_U/.config/wireplumber/wireplumber.conf.d/50-ipu6-hide-raw-v4l2.conf"
install -m 644 -o "$U" -g "$U" 52-ipu6-hide-loopback-v4l2.conf "$HOME_U/.config/wireplumber/wireplumber.conf.d/52-ipu6-hide-loopback-v4l2.conf"
echo
echo "Instalado. Como usuario ($U), rode:"
echo "  systemctl --user daemon-reload && systemctl --user enable --now ipu6-webcam && systemctl --user restart wireplumber"
echo "Depois escolha 'IPU6 ISP Camera' nos aplicativos."
