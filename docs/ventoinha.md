# Ventoinha

## Hardware

A ventoinha é controlada pelo EC (Embedded Controller) e exposta pela ACPI como o dispositivo DPTF `TFN1`
(`INTC1044`). O Linux a mostra como um `cooling_device` com 51 níveis (0 a 50), que equivalem a 0–100% de
rotação em passos de 2%. Escrever um nível chama o método ACPI `_FSL`, que grava o campo `F1DC` do EC. A
rotação real aparece no sensor `acpi_fan`.

Medido neste notebook:

| Rotação pedida | RPM |
|---|---|
| 20% | cerca de 1.950 |
| 60% | cerca de 4.270 |
| 100% | cerca de 5.750 |

## Por que não funciona de fábrica

Quando o Linux carrega o driver térmico da Intel, o firmware entrega o controle térmico ao sistema
operacional, mas nada no Ubuntu controla a ventoinha. Resultado: ventoinha parada ou em rotação fixa, e a
CPU chegando a 95 °C parada.

E escrever o nível no `cooling_device` não basta: o EC **ignora** o pedido até o sistema afirmar que está
controlando ativamente. Isso é feito pelo método ACPI `IMOK`, exposto pelo driver `int3400` em
`/sys/bus/platform/devices/INTC1040:00/imok`, que liga o bit `DTTF |= 2` no EC. O bit persiste até o
notebook reiniciar.

## Solução: o serviço `nuc-fan-curve`

`fan/nuc-fan-curve.py` roda como serviço de sistema e, a cada 2 segundos:

1. envia o heartbeat `IMOK`;
2. lê a temperatura do pacote da CPU (`coretemp`);
3. calcula a rotação pela curva configurada e grava o nível no `cooling_device` `TFN1`.

```bash
sudo ./fan/instalar-fan.sh      # instala ou atualiza e reinicia o serviço
./fan/status-fan.sh             # acompanha CPU, rotação pedida e RPM (Ctrl+C para sair)
```

### Curva e parâmetros

Ficam em `/etc/nuc-fan-curve.conf`. O instalador **não sobrescreve** esse arquivo se ele já existir; para
aplicar a curva do repositório, copie `fan/nuc-fan-curve.conf` para lá. Depois de editar:
`sudo systemctl restart nuc-fan-curve`.

| Parâmetro | Padrão | Efeito |
|---|---|---|
| `points` | `60:0, 65:25, 75:55, 85:75, 92:100` | Pares temperatura °C : rotação %, com interpolação linear |
| `hysteresis` | 3 | Graus de folga na descida |
| `interval` | 2 | Segundos entre leituras |
| `smoothing` | 0,25 | Média móvel da temperatura (1 = sem suavização) |
| `deadband` | 4 | Só muda a rotação se a diferença for de pelo menos 4 pontos |
| `fast_rise` | 8 | Salto de temperatura acima da média que provoca resposta imediata |
| `max_step_down` | 10 | Redução máxima por leitura |
| `failsafe_duty` | 60 | Rotação aplicada se o serviço parar ou falhar |

### Como a rotação sobe e desce

- **Subida**: segue a curva pela temperatura suavizada. Responde na hora, pela temperatura instantânea,
  em saltos de 8 °C ou mais, ou acima do penúltimo ponto da curva (zona quente).
- **Descida**: o alvo é a curva avaliada na temperatura suavizada **mais 3 °C**. A rotação só cai depois
  que a CPU esfriou 3 °C além do ponto da curva, no máximo 10 pontos por leitura, e sempre converge para
  a curva quando a temperatura estabiliza.

Até 27/11/2026 a descida usava como referência a temperatura gravada na última mudança e a atualizava a
cada degrau. Com a temperatura estável, a média nunca ficava 3 °C abaixo, e a ventoinha travava no degrau
em que estava, por exemplo 46% com a CPU a 39 °C. A lógica atual está na função `decide()` do serviço.

### Segurança

- **Watchdog**: a unidade é `Type=notify` com `WatchdogSec=20`; se o serviço travar, o systemd o reinicia.
- **Reinício automático** em qualquer falha.
- **Rotação de segurança**: ao parar, ou se não conseguir ler a temperatura, o serviço aplica 60%; a
  unidade também grava o nível 30 em `ExecStopPost`.

## Ferramentas

- `fan/status-fan.sh`: temperatura, rotação pedida e RPM a cada 2 segundos.
- `fan/mapear-rpm.sh`: mede o RPM de cada nível. Pare o serviço antes
  (`sudo systemctl stop nuc-fan-curve`) e religue depois.
- `fan/rampa-cpu.sh`: carrega a CPU e mostra clock, potência e temperatura (ver
  [Desempenho da CPU](desempenho-cpu.md)).

## Se algo der errado

- `systemctl status nuc-fan-curve` e `journalctl -u nuc-fan-curve -b`.
- Rotação alta com a CPU fria: confira com `./fan/status-fan.sh` se a rotação pedida segue a curva. Se o
  serviço estiver parado, a rotação fica nos 60% de segurança.
- Rotação não responde: o `imok` pode não existir se o driver `int3400_thermal` não carregou
  (`lsmod | grep int3400`).
