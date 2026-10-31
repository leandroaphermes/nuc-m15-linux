#!/bin/bash
# Mede o RPM estabilizado para varios estados do cooling device TFN1 (0..50 = 0..100% duty).
# Pare o servico antes: sudo systemctl stop nuc-fan-curve ; depois: sudo systemctl start nuc-fan-curve
# Uso: sudo ./fan/mapear-rpm.sh [estados...]   (padrao: 10 20 30 40 50)
[ "$(id -u)" -eq 0 ] || { echo "Execute com sudo"; exit 1; }
C=$(for c in /sys/class/thermal/cooling_device*; do [ "$(cat $c/type)" = TFN1 ] && echo $c; done | head -1)
R=$(for h in /sys/class/hwmon/hwmon*; do [ "$(cat $h/name)" = acpi_fan ] && echo $h/fan1_input; done | head -1)
T=$(for h in /sys/class/hwmon/hwmon*; do [ "$(cat $h/name)" = coretemp ] && echo $h/temp1_input; done | head -1)
echo "cooling=$C rpm=$R temp=$T"
printf "%-7s %-6s %-8s %-8s\n" estado duty% rpm pkgC
for s in ${@:-10 20 30 40 50}; do
  echo $s > $C/cur_state; for i in 1 2 3 4 5 6; do echo 1 > /sys/bus/platform/devices/INTC1040:00/imok 2>/dev/null; sleep 2; done
  printf "%-7s %-6s %-8s %-8s\n" "$s" "$((s*2))" "$(cat $R)" "$(( $(cat $T)/1000 ))"
done
echo 30 > $C/cur_state; echo "(deixado em 60%)"
