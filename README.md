# Intel NUC M15 (Avell B.ON) no Linux

Suporte a hardware que não funciona de fábrica no Intel NUC M15 Laptop Kit (LAPBC710), vendido no
Brasil pela Avell como **B.ON**: touchscreen, webcam e controle da ventoinha. Tudo foi feito e
validado em **Ubuntu 26.04, kernel 7.0.0-42-generic**, em 31/10/2026.

| Componente | Hardware | Situação de fábrica | Solução |
|---|---|---|---|
| Touchscreen | SiS 0457:1906 atrás do Intel Touch Host Controller (THC) PCI `00:10.6`, ID `8086:a0d0` | Sem driver (o `intel-thc-hid` do kernel só cobre Meteor Lake+) | Driver `ithc` (linux-surface) via DKMS + `intremap=nosid` |
| Webcam | Sensor RGB-IR OmniVision OV01A1S (ACPI `OVTI01AF`) atrás do Intel IPU6 PCI `00:05.0` | IPU oculto pela BIOS; sensor sem driver; cor impossível sem ISP | BIOS + `ipu-bridge`/`ov01a1s` patchados + pilha ISP da Intel (PSYS, HAL, icamerasrc) |
| Ventoinha | ACPI DPTF `TFN1` controlado pelo EC | Firmware entrega o controle ao SO, que nada faz: ventoinha parada, CPU a 95 °C em idle | Daemon de curva com heartbeat `imok` |
| Barra de LED | ITE 8291 USB HID `048d:6007` (placa "PL5TU1B LB BD") | Sem driver; só a Alexa a usava no Windows | CLI `nucbar` via hidraw + regra udev |

## Estrutura

```
instalar-touchscreen.sh   instala o ithc via DKMS e testa
testar-irq.sh             após o reboot com intremap=nosid: valida modo de interrupções
diagnostico-thc.sh        coleta ACPI/PCI/dmesg do THC se algo falhar
ithc-linux/               fonte do driver ithc (github.com/quo/ithc-linux)

instalar-webcam.sh        instala ipu-bridge e ov01a1s patchados via DKMS (lado kernel)
testar-webcam.sh          valida kernel, serviço ipu6-webcam, nó PipeWire e /dev/video90; gera JPEGs
webcam/ipu-bridge-ovti01af/   ipu-bridge.c do kernel Ubuntu + entrada OVTI01AF (DKMS)
webcam/ov01a1s-ovti01af/      ov01a1s.c da Intel + ID OVTI01AF (DKMS)
webcam/intel-ipu6-psys/       módulo PSYS (ISP) da Intel contra os headers do kernel 7.0 (DKMS)
webcam/construir-isp.sh       sem root: clona e compila ipu6-camera-bins, HAL e icamerasrc em webcam/stage
webcam/instalar-isp.sh        root: instala em /usr/local, PSYS, udev, loopback, serviços, WirePlumber
webcam/ipu6-webcam-ondemand.py  serviço: nó PipeWire + /dev/video90 sempre visíveis; sensor+ISP só com consumidor
webcam/ipu6-webcam.service    unidade de usuário do serviço acima
webcam/ipu6-isys-ctl          helper root: bind/unbind do driver ISYS (64 nós brutos somem em repouso)
webcam/52-ipu6-hide-loopback-v4l2.conf  WirePlumber: esconde o nó V4L2 duplicado do /dev/video90
webcam/71-ipu6-loopback-caps.rules   udev: marca /dev/video90 como câmera

fan/nuc-fan-curve.py      daemon da curva de ventoinha
fan/nuc-fan-curve.conf    curva e parâmetros (instalado em /etc/nuc-fan-curve.conf)
fan/nuc-fan-curve.service unidade systemd (watchdog, reinício, duty de segurança)
fan/instalar-fan.sh       instala/atualiza e reinicia o serviço
fan/status-fan.sh         mostra temperatura, duty e RPM ao vivo
fan/mapear-rpm.sh         mede o RPM por estado (pare o serviço antes)

ledbar/nucbar.py          CLI da barra de LED (efeitos, brilho, off, raw)
ledbar/ite8291.py         biblioteca do protocolo ITE 8291 via hidraw
ledbar/70-nuc-ledbar.rules  udev: acesso ao hidraw sem root
ledbar/instalar-ledbar.sh instala o comando nucbar, a regra udev e o serviço de eventos
ledbar/nucbar-events.py   serviço de usuário: espelha eventos do sistema nos efeitos da barra
ledbar/nucbar-events.conf regras (instalado em /etc/nucbar-events.conf; ~/.config sobrescreve)
ledbar/efeitos.txt, comandos.txt  anotações da engenharia reversa do firmware da barra

acpi/                     (local, não versionado) dump das tabelas ACPI usado na análise
```

`webcam/src` e `webcam/stage` são gerados por `construir-isp.sh` (fontes e staging, ~160 MB) e podem
ser apagados depois da instalação.

## Touchscreen

O THC do Tiger Lake (v1) fala um protocolo que só o driver `ithc` implementa. Sem o parâmetro de
kernel `intremap=nosid`, a IOMMU bloqueia as interrupções do controlador com "source-id verification
failure" e o driver não consegue ler o descritor HID; `options ithc poll=1` é o fallback sem reboot.

```bash
sudo ./instalar-touchscreen.sh          # DKMS ithc/0.1; usa polling se as interrupções falharem
sudo make -C ithc-linux set-nosid       # grava intremap=nosid em /etc/default/grub.d e roda update-grub
sudo reboot
sudo ./testar-irq.sh                    # confirma modo de interrupções e remove o polling
```

Resultado: dispositivo HID "Intel Touch Host Controller" (hid-multitouch), tela de 34,3 x 19,2 cm.

## Webcam

1. **BIOS**: F2 → Onboard Devices → Webcam = Enabled. Sem isso o IPU6 (`8086:9a19`) não aparece no PCI.
2. **Kernel**: `sudo ./instalar-webcam.sh`. O `ipu-bridge` e o `ov01a1s` do kernel não conhecem o ID
   `OVTI01AF`; os pacotes DKMS adicionam esse ID. Após isso o libcamera já enumera a câmera, mas a
   imagem sai invertida e verde/magenta: o sensor é **RGB-IR** (mosaico 4x4 com pixels infravermelhos)
   e o ISP por software do libcamera não sabe reconstruir cor desse padrão.
3. **ISP da Intel** (cor correta):
   ```bash
   ./webcam/construir-isp.sh        # sem root, alguns minutos
   sudo ./webcam/instalar-isp.sh
   systemctl --user daemon-reload && systemctl --user enable --now ipu6-webcam && systemctl --user restart wireplumber
   ```
   O serviço `ipu6-webcam` publica a câmera em dois lugares: um nó PipeWire **"IPU6 ISP Camera"** (GNOME,
   Firefox, apps via portal) e o loopback **/dev/video90** (Chrome, OBS e apps que abrem V4L2 direto).
   Os dois são necessários porque o monitor V4L2 do PipeWire (`spa/plugins/v4l2/v4l2-udev.c`, `MAX_DEVICES`
   = 64) registra todo `/dev/videoN` na ordem do udev sem olhar capacidades, e os 64 nós brutos do IPU6
   (caminho PCI, enumerado antes de `virtual`) lotam a lista: nenhuma regra udev tira um loopback dessa
   conta.

**Sob demanda.** Sensor e ISP custam ~7% de um núcleo, ~160 MB e cerca de 3 W a mais no pacote; manter
isso ligado 24 h não faz sentido. O serviço tem então duas partes:
- *provedor* (sempre ligado, 0% de CPU, ~50 MB): `appsrc → tee → v4l2sink /dev/video90 + pipewiresink
  mode=provide`. Em repouso não empurra quadro nenhum (só um preto na partida, que leva os caps aos sinks
  e deixa o loopback anunciando YUYV 1280x720@30), mas mantém o nó PipeWire e o formato do loopback
  sempre visíveis para os apps.
- *câmera* (sob demanda): subprocesso `gst-launch icamerasrc → videoconvert → videoflip 180° → fdsink`,
  cujos quadros chegam por pipe e são empurrados no `appsrc`. Sobe em ~0,3 s quando aparece um consumidor
  e desce `IDLE_SECONDS` (5) depois do último sair. Em subprocesso para devolver os ~300 MB do HAL Intel
  em repouso e para um travamento do HAL não derrubar o provedor.

**ISYS e o limite de 64 (opcional, desligado).** Os 64 nós brutos do IPU6 têm dois efeitos: o PipeWire
descarta qualquer webcam USB (a EMEET caiu em `/dev/video65`, além do limite de 64) e o Firefox, no caminho
V4L2 do libwebrtc (só sonda `/dev/video0`–`63`), lista 64 "ipu6" e não vê a USB. O helper root
`webcam/ipu6-isys-ctl` (`/usr/local/sbin`, sudo sem senha via `/etc/sudoers.d/ipu6-isys`) faz
`unbind`/`bind` do driver auxiliar `intel_ipu6_isys`, e com `ISYS_UNBIND=yes` na unidade o serviço desvincula
em repouso e religa em 0,2 s na demanda. **Fica desligado por padrão**: no kernel 7.0.0-42, se qualquer
processo (PipeWire da tela de login, Chrome enumerando) tiver um nó do IPU6 aberto na hora do unbind, o
`close()` seguinte causa um Oops em `v4l2_release` e o sensor perde o `/dev/v4l-subdev` até reiniciar
(imagem preta: o HAL não programa mais exposição). O helper agora recusa o unbind com nós abertos, mas a
janela de corrida continua. `52-ipu6-hide-loopback-v4l2.conf` esconde o nó V4L2 duplicado do loopback quando
o PipeWire o enxerga. No Firefox, `media.webrtc.camera.allow-pipewire = true` (em `user.js`) faz a lista
vir do PipeWire pelo portal; a EMEET só aparece nele se o PipeWire a enxergar (ou seja, só com o unbind, ou
recompilando o plugin V4L2 do PipeWire com `MAX_DEVICES` maior).

**Qualidade de imagem.** O ISP usa o tuning genérico `ov01a1s.aiqb` da Intel; em pouca luz a redução de
ruído deixa a imagem "aquarela". Medindo a mesma cena (variância laplaciana para detalhe, desvio numa área
lisa para ruído): `sharpness=90` sobe o detalhe de 5,5 para ~7,5 sem subir o ruído; 127 já traz ruído.
`scene-mode` diferente de `auto` falha (o perfil só tem tuning VIDEO), 15/10 fps, `exposure-time-range`,
`gain-range`, `wdr-level` e `ev` não reduzem o ruído, e `isp-control` não existe no build slim do
icamerasrc. A unidade define `SHARPNESS=90`; outras propriedades vão em `ICAMERASRC_EXTRA`.

**Webcam USB no PipeWire e no Firefox (plugin V4L2 recompilado).** Com os 64 nós do IPU6 presentes, o
monitor V4L2 do PipeWire descarta qualquer webcam USB (a EMEET fica em `/dev/video65`), e o Firefox, que
lista pelo PipeWire, não a vê (o Chrome enumera via udev e vê). Solução segura, sem unbind: recompilar só o
plugin `libspa-v4l2.so` do PipeWire com `MAX_DEVICES` 256 (`webcam/spa-v4l2-max-devices.patch`):
```bash
./webcam/construir-spa-v4l2.sh        # sem root: baixa o fonte da mesma versão, aplica o patch, compila com gcc
sudo ./webcam/instalar-spa-v4l2.sh    # instala em /usr/local/lib/spa-0.2 e define SPA_PLUGIN_DIR
```
Não precisa de meson: os quatro `.c` do plugin compilam direto com um `config.h` mínimo e um shim de
`sd-login.h` (linka em `libsystemd.so.0` como o plugin da distro). `SPA_PLUGIN_DIR` aceita lista com `:`, mas
o instalador prefere um diretório único em `/usr/local/lib/spa-0.2` com symlinks para os outros plugins do
sistema. Quando o pacote `pipewire` atualizar, `webcam/src/pipewire/build/VERSION` deixa de bater com
`pipewire --version` e os dois scripts precisam rodar de novo (o instalador recusa versões diferentes).

Consumidores são detectados sem polling: pelo PipeWire com `pw-dump -m ipu6_isp_camera` (estado do nó
`running`; precisa de `stdbuf -oL`, senão a saída por pipe chega em blocos com segundos de atraso) e pelo
V4L2 com inotify em `/dev/video90` (open/close) seguido de uma varredura de `/proc` por outros processos com
o dispositivo aberto. Enquanto a câmera está ligada existe `$XDG_RUNTIME_DIR/ipu6-webcam/active`, que o
`nucbar-events` usa para acender a barra de LED. `ALWAYS_ON=yes` na unidade volta ao modo contínuo.
Detalhes que custaram tempo: os caps do `appsrc` precisam estar completos (`interlace-mode`,
`pixel-aspect-ratio`, `colorimetry`), senão o `v4l2sink` recusa; os buffers repassados precisam de PTS
zerado (vêm de outro relógio) e `pipewiresink sync=false`; depois que um writer fecha, o loopback com
`exclusive_caps` demora alguns segundos para voltar a aceitar outro ("not a output device"), por isso o
provedor tenta por até 30 s.

Observações: as bibliotecas `ipu6-camera-bins` são proprietárias da Intel. `journalctl --user -u
ipu6-webcam -f` mostra quando a câmera liga e desliga. Regras do WirePlumber em `~/.config/wireplumber/wireplumber.conf.d/` escondem os 64 nós brutos e a
câmera libcamera de cor errada.

## Ventoinha

O kernel expõe a ventoinha ACPI `TFN1` como `cooling_deviceN` (estados 0–50 = duty 0–100%, via `_FSL`),
mas o EC **ignora** esse duty até o SO afirmar o controle ativo: o método ACPI `IMOK` (exposto pelo
driver `int3400` em `/sys/bus/platform/devices/INTC1040:00/imok`) seta a flag `DTTF |= 2` no EC. O
daemon envia esse heartbeat a cada ciclo e aplica a curva. A flag persiste até reiniciar, por isso a
unidade tem reinício automático, watchdog de 20 s e duty de segurança de 60% ao parar.

```bash
sudo ./fan/instalar-fan.sh      # instala/atualiza e reinicia o serviço nuc-fan-curve
./fan/status-fan.sh             # acompanha CPU, duty e RPM
```

Curva padrão (`fan/nuc-fan-curve.conf`): `60:0, 65:25, 75:55, 85:75, 92:100` (°C:%),
histerese 3 °C, suavização 0,25, banda morta 4 pontos, resposta imediata a saltos ≥ 8 °C ou acima de
85 °C. Medido: 20% ≈ 1.950 RPM, 60% ≈ 4.270 RPM, 100% ≈ 5.750 RPM. O instalador não sobrescreve
`/etc/nuc-fan-curve.conf` se ele já existir; para aplicar a curva do repositório, copie o arquivo e rode
`sudo systemctl restart nuc-fan-curve`.

A histerese é aplicada na própria curva: ao descer, o alvo é a curva avaliada na temperatura suavizada
mais 3 °C. Até 2026-11-27 a descida usava como referência a temperatura gravada na última mudança e a
atualizava a cada degrau; com a temperatura estável a média nunca ficava 3 °C abaixo e a ventoinha travava
no degrau em que estava (por exemplo 46% com a CPU a 39 °C).

## Barra de LED

A barra frontal é um ITE 8291 rev 0.03 em USB (`048d:6007`), o mesmo controlador dos teclados RGB ITE, e
fala o protocolo do `ite8291r3-ctl`: feature reports de 8 bytes começando pelo comando. O firmware, porém,
é o da experiência Alexa do NUC M15: só efeitos prontos com cores fixas, brilho ajustável, nenhum controle
por LED (modo 0x33 inerte) e paleta (`0x14`) ignorada. Também não há comando de cor livre: paleta em
vários formatos, relatórios de saída, `0x12` e byte de direção foram testados sem efeito (`ledbar/efeitos.txt`).
As cores são fixas por efeito: vermelho (0x07/0x08), verde (0x0c/0x0d), azul/branco (animações Alexa).

```bash
sudo ./ledbar/instalar-ledbar.sh     # comando nucbar + regra udev (uaccess)
nucbar listening                     # "Aurora": branco expandindo para bordas azuis
nucbar red --brilho 20               # vermelho fixo (no Windows: microfone mudo)
nucbar green-pulse ; nucbar thinking ; nucbar blue-dots ; nucbar off
```

**Cuidado**: o comando `0x12` com um valor inesperado (`12 00 ff`) deixou a barra apagada e nada por USB a
religou (nem reset do dispositivo); só um desligamento completo (carregador fora, botão 30 s) reiniciou o
controlador. O `nucbar raw` bloqueia `0x12` e os setters desconhecidos (`0x13 0x19 0x20 0x21 0x87 0xa2`)
sem `--force`. A varredura de IDs reconhecidos pelo firmware está em `ledbar/comandos.txt`.

**Eventos do sistema** (`nucbar-events`, serviço de usuário): webcam em uso → pulso verde (apaga ao fechar);
microfone mutado → vermelho fixo; CPU ≥ 90 °C → pontos vermelhos; bateria ≤ 15% descarregando → "thinking";
notificação → verde por 3 s; carregador conectado → pontos azuis, desconectado → pontos vermelhos; repouso
apagado; Aurora por 4 s ao iniciar. Prioridade: câmera > microfone > CPU > bateria > repouso. A câmera é detectada
pelo nó PipeWire `ipu6_isp_camera` em estado `running` (`pw-dump ipu6_isp_camera`) ou por um processo além da
ponte com `/dev/video90` aberto (apps V4L2 como o Chrome); com o serviço `ipu6-webcam` sob demanda basta
olhar `$XDG_RUNTIME_DIR/ipu6-webcam/active`. Notificações vêm do D-Bus (`BecomeMonitor` em
`org.freedesktop.Notifications.Notify`), o resto por sysfs e `wpctl`. Tudo em
`/etc/nucbar-events.conf` (ou `~/.config/nucbar-events.conf`); depois de editar:
`systemctl --user restart nucbar-events`.

```bash
sudo ./ledbar/instalar-ledbar.sh
systemctl --user daemon-reload && systemctl --user enable --now nucbar-events
```

Detalhes do hidraw que custaram tempo: ler o feature exige buffer de 9 bytes (relatório sem ID), e
relatórios de saída precisam de um byte zero inicial que o hidraw descarta como report ID.

## Manutenção

- Todos os módulos são DKMS (`dkms status`): recompilam a cada atualização de kernel.
- Se algo parar após um update: `./testar-webcam.sh`, `./fan/status-fan.sh`, `dmesg | grep -iE "ithc|ipu6|DMAR"`.
- O `ipu-bridge` patchado é cópia do fonte do kernel Ubuntu exato (ver `webcam/ipu-bridge-ovti01af/ORIGEM.txt`);
  em um kernel de outra série, refaça a cópia a partir do fonte correspondente e reaplique a linha `OVTI01AF`.

## O que não vai para o repositório

O `.gitignore` exclui: `acpi/` (o dump inclui a tabela MSDM, que contém a chave OEM do Windows desta
máquina), `webcam/src/` e `webcam/stage/` (fontes e binários proprietários da Intel, regerados pelo
`construir-isp.sh`), as capturas de teste da webcam e artefatos de build.

Os scripts usados na engenharia reversa da barra de LED (varreduras de comandos e efeitos, testes de cor,
recuperação após o `0x12`) foram retirados da árvore porque enviam comandos que podem deixar a barra apagada
até desligar o notebook. Eles continuam no histórico do git (por exemplo `git show 3c97b15:ledbar/varrer-efeitos.py`).

## Licença

O código deste repositório (scripts, serviços, regras e documentação) é distribuído sob a GPL-2.0; o texto
está em `LICENSE`. Os fontes de terceiros versionados mantêm a licença e os créditos originais:

| Pasta | Origem | Licença |
|---|---|---|
| `ithc-linux/` | github.com/quo/ithc-linux | GPL-2.0 OR BSD-2-Clause |
| `webcam/ipu-bridge-ovti01af/` | `drivers/media/pci/intel/ipu-bridge.c` do kernel Ubuntu | GPL-2.0 |
| `webcam/ov01a1s-ovti01af/` | `ov01a1s.c` de github.com/intel/ipu6-drivers | GPL-2.0 |
| `webcam/intel-ipu6-psys/` | módulo PSYS de github.com/intel/ipu6-drivers | GPL-2.0 |
| `webcam/spa-v4l2-max-devices.patch` | modificação de um arquivo do PipeWire | MIT (a do PipeWire) |

As bibliotecas proprietárias `ipu6-camera-bins` da Intel não são redistribuídas: o `construir-isp.sh`
as baixa do repositório oficial na máquina de quem instala.

## Fontes

- Driver ithc: https://github.com/quo/ithc-linux
- Intel ipu6-drivers (ov01a1s, PSYS): https://github.com/intel/ipu6-drivers
- Intel ipu6-camera-bins, ipu6-camera-hal, icamerasrc: https://github.com/intel
- Projeto de referência para a webcam deste chassi: https://github.com/cleisonsantos/ipu6-ov01a1s-webcam
- Artigo Intel sobre a opção Webcam da BIOS do NUC M15: https://www.intel.com/content/www/us/en/support/articles/000091384/intel-nuc.html
