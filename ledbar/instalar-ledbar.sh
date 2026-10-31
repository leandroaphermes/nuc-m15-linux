#!/bin/bash
# Instala o comando 'nucbar' em /usr/local/bin e a regra udev para usar a barra sem root.
# Uso: sudo ./ledbar/instalar-ledbar.sh
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" -eq 0 ] || { echo "Execute com sudo"; exit 1; }
install -d /usr/local/lib/nucbar
install -m 644 ite8291.py /usr/local/lib/nucbar/ite8291.py
install -m 755 nucbar.py /usr/local/lib/nucbar/nucbar.py
ln -sf /usr/local/lib/nucbar/nucbar.py /usr/local/bin/nucbar
install -m 755 nucbar-events.py /usr/local/lib/nucbar/nucbar-events.py
install -d /usr/local/lib/systemd/user
install -m 644 nucbar-events.service /usr/local/lib/systemd/user/nucbar-events.service
[ -f /etc/nucbar-events.conf ] || install -m 644 nucbar-events.conf /etc/nucbar-events.conf
install -m 644 70-nuc-ledbar.rules /etc/udev/rules.d/70-nuc-ledbar.rules
udevadm control --reload
udevadm trigger --subsystem-match=hidraw
echo "instalado: nucbar (ex.: nucbar listening; nucbar red --brilho 20; nucbar off)"
echo "servico de eventos (como usuario): systemctl --user daemon-reload && systemctl --user enable --now nucbar-events"
echo "regras: /etc/nucbar-events.conf (ou ~/.config/nucbar-events.conf)"
ls -la /dev/hidraw* | head -3
