#!/bin/bash
# Rampa de carga para ver limites de potencia/clock: N nucleos ocupados por T segundos, imprimindo a cada 2 s
# a frequencia media, a potencia do pacote (RAPL) e a temperatura. Sem root.
# Uso: ./fan/rampa-cpu.sh [nucleos=4] [segundos=20]
# Esperado neste i7-1165G7 (PL1 28 W pela PPCC): ~4,1 GHz a ~25 W com 4 nucleos. Se cair para 13-15 W apos
# alguns segundos com temperatura baixa, ha um PL1 de ~15 W imposto por fora do SO (ver README, secao Ventoinha).
N=${1:-4}; T=${2:-20}
E0=/sys/class/powercap/intel-rapl:0/energy_uj
Z=$(for z in /sys/class/thermal/thermal_zone*; do [ "$(cat $z/type)" = x86_pkg_temp ] && echo $z; done | head -1)
for i in $(seq 1 "$N"); do (timeout "$((T+1))" python3 -c 'while True: pass' &) ; done
a=$(cat $E0)
for t in $(seq 2 2 "$T"); do
  sleep 2; b=$(cat $E0)
  printf "t=%2ds  %4d MHz  %2d W  %2d C\n" "$t" "$(awk '/MHz/{s+=$4;n++} END{printf "%d", s/n}' /proc/cpuinfo)" $(( (b-a)/2000000 )) $(( $(cat "$Z/temp")/1000 ))
  a=$b
done
