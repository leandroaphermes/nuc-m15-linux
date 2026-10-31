#!/bin/bash
# Apos reboot com intremap=nosid: testa o ithc em modo interrupcao e, se funcionar,
# remove o modo polling persistente.  Uso: sudo ./testar-irq.sh
set -u
[ "$(id -u)" -eq 0 ] || { echo "Execute com sudo"; exit 1; }
echo "==> cmdline: $(cat /proc/cmdline)"
grep -q "intremap=nosid" /proc/cmdline || { echo "intremap=nosid NAO esta ativo. Reinicie primeiro."; exit 1; }
modprobe -r ithc 2>/dev/null; dmesg -C
modprobe ithc poll=0 || { echo "falha ao carregar"; exit 1; }
sleep 4
dmesg | grep -iE "ithc|DMAR" | tail -15
if dmesg | grep -q "source-id verification"; then echo "IOMMU ainda bloqueia: mantendo polling"; modprobe -r ithc; modprobe ithc; exit 1; fi
if grep -q "Intel Touch Host Controller" /proc/bus/input/devices && ! dmesg | grep -qiE "ithc.*(failed|error)"; then
  rm -f /etc/modprobe.d/ithc-poll.conf
  echo "OK: modo interrupcao funcionando; /etc/modprobe.d/ithc-poll.conf removido."
else
  echo "Modo interrupcao falhou; restaurando polling."; modprobe -r ithc; modprobe ithc; exit 1
fi
