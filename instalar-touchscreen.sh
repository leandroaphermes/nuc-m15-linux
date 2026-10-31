#!/bin/bash
# Instala o driver ithc (Intel Touch Host Controller) via DKMS e testa o touchscreen.
# Hardware alvo: Intel NUC M15 (LAPBC710) / Avell B.ON — THC PCI 00:10.6 [8086:a0d0]
# Uso: sudo ./instalar-touchscreen.sh
set -u
cd "$(dirname "$0")/ithc-linux" || exit 1

if [ "$(id -u)" -ne 0 ]; then
  echo "Execute com sudo: sudo $0"; exit 1
fi

echo "==> 1/4 Compilando e instalando via DKMS (kernel $(uname -r))"
make dkms-install || { echo "FALHA no build. Veja /var/lib/dkms/ithc/0.1/build/make.log"; exit 1; }

echo "==> 2/4 Carregando o módulo"
modprobe -r ithc 2>/dev/null
dmesg -C
modprobe ithc || { echo "FALHA ao carregar o módulo"; dmesg | tail -30; exit 1; }
sleep 3

echo "==> 3/4 Mensagens do kernel (ithc)"
dmesg | grep -iE "ithc|thc" || echo "(nenhuma mensagem do ithc)"

echo "==> 4/4 Dispositivos de entrada"
grep -B1 -A4 -iE "ithc|touch host|Name=.*(touch screen|touchscreen)" /proc/bus/input/devices || echo "(nenhum dispositivo touch encontrado)"

echo
if dmesg | grep -qiE "source-id verification|DMAR.*fault|interrupt.*source"; then
  echo "AVISO: falha de verificacao de source-id na IOMMU (problema conhecido em Tiger Lake)."
  echo "Solucao 1 (recomendada): sudo make -C ithc-linux set-nosid   && reboot"
  echo "Solucao 2: echo 'options ithc poll' | sudo tee /etc/modprobe.d/ithc-poll.conf && sudo modprobe -r ithc && sudo modprobe ithc"
fi
if dmesg | grep -qiE "ithc.*(failed|error|timeout)"; then
  echo "O driver carregou mas reportou erros. Rode: sudo ./diagnostico-thc.sh e me envie a saida."
fi
echo "Teste tocando na tela. Para ver eventos: sudo libinput debug-events --device /dev/input/eventN"
