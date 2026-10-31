#!/bin/bash
# Instala o daemon da curva de ventoinha. Uso: sudo ./fan/instalar-fan.sh
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" -eq 0 ] || { echo "Execute com sudo"; exit 1; }
install -m 755 nuc-fan-curve.py /usr/local/bin/nuc-fan-curve.py
[ -f /etc/nuc-fan-curve.conf ] || install -m 644 nuc-fan-curve.conf /etc/nuc-fan-curve.conf
install -m 644 nuc-fan-curve.service /etc/systemd/system/nuc-fan-curve.service
systemctl daemon-reload
systemctl enable nuc-fan-curve.service >/dev/null 2>&1; systemctl restart nuc-fan-curve.service
sleep 3
systemctl --no-pager --lines=5 status nuc-fan-curve.service
