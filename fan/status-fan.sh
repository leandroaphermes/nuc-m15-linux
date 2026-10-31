#!/bin/bash
# Mostra temperatura da CPU, duty pedido e RPM, a cada 2 s (Ctrl-C para sair). Uso: ./fan/status-fan.sh
C=$(for c in /sys/class/thermal/cooling_device*; do [ "$(cat $c/type)" = TFN1 ] && echo $c; done | head -1)
R=$(for h in /sys/class/hwmon/hwmon*; do [ "$(cat $h/name)" = acpi_fan ] && echo $h/fan1_input; done | head -1)
T=$(for h in /sys/class/hwmon/hwmon*; do [ "$(cat $h/name)" = coretemp ] && echo $h/temp1_input; done | head -1)
echo "servico nuc-fan-curve: $(systemctl is-active nuc-fan-curve 2>/dev/null)"
while true; do
  s=$(cat $C/cur_state); printf "%s  CPU %3d C  duty %3d%%  %5d rpm\n" "$(date +%T)" $(( $(cat $T)/1000 )) $((s*2)) "$(cat $R)"; sleep 2
done
