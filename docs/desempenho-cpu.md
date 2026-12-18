# Desempenho da CPU

O processador é um Intel Core i7-1165G7 (Tiger Lake). A Intel especifica TDP de 28 W, e o firmware deste
notebook programa limites de potência de 40 W (PL1, contínuo) e 50 W (PL2, rajadas) no controlador de
memória. Com os 8 threads ocupados ela chega a 4,1 GHz consumindo cerca de 29 W, abaixo desses limites,
então deveria sustentar esse clock enquanto a temperatura permitir.

## Como medir

```bash
./fan/rampa-cpu.sh 8 45     # 8 threads a 100% por 45 s; mostra clock médio, potência do pacote e temperatura
```

Rode com o notebook ocioso antes, para a média de potência começar baixa. A potência vem do contador RAPL
do processador (`/sys/class/powercap/intel-rapl:0`), sem precisar de root.

## Um caso investigado: CPU presa em 15 W

Em novembro de 2026 a CPU passou a ficar em 1,8–2,6 GHz com todos os núcleos ocupados. A medição mostrou
um padrão bem definido:

| Tempo | Clock | Potência | Temperatura |
|---|---|---|---|
| 0–15 s | 4,1 GHz | 29 W | até 72 °C |
| depois de ~18 s | 2,3–2,6 GHz | 13–15 W | 53 °C |

A queda acontece com a CPU fria, e o registrador de motivos de limite do processador (MSR `0x64F`) aponta
**PL1**. É a assinatura de um limite contínuo de 15 W com janela de cerca de 28 s, a configuração "15 W"
padrão do Tiger Lake.

**O que foi descartado**, testando um de cada vez:

- versão do kernel (7.0.0-42 e 7.0.0-43 iguais);
- atualizações de pacotes, BIOS e microcode (nenhuma mudança nos dias anteriores);
- o serviço da ventoinha e o heartbeat `IMOK` (boot limpo sem eles, mesmo resultado);
- o `thermald` (parado, mesmo resultado);
- a fonte de energia (na tomada e na bateria, mesmo limite);
- os limites que o Linux enxerga: PL1 no MSR `0x610` estava em 200 W e no controlador de memória
  (`MCHBAR 0x59A0`) em 40 W; gravar 28 W nos dois não mudou nada;
- o modo cTDP do processador (no nível nominal, 28 W);
- a confirmação de orçamento de potência do DPTF (`PBOK`, em `prochot_confirm`).

**O que sobrou:** um limite imposto fora do sistema operacional, pelo firmware ou pelo EC. A ACPI deste
notebook mostra que o firmware tem três modos de potência, "MAX PERFORMANCE", "BALANCED" e "LOW POWER"
(método WMI `TBPM` e campos `MAXP`/`BALP`/`LOWP`/`PRL1`/`PRL2` na memória da BIOS). No caso investigado o
problema desapareceu sem nenhuma mudança neste repositório e a causa exata não foi identificada. Se
acontecer com você, o primeiro lugar a olhar é o setup da BIOS (F2), nas opções de energia e desempenho.

Para ler os registradores citados, com `msr-tools` instalado:

```bash
sudo modprobe msr
sudo rdmsr 0x64F     # motivos de limite; bit 10 ligado = PL1
sudo rdmsr 0x610     # limites PL1/PL2 do MSR (unidades de 1/8 W)
```
