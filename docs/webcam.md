# Webcam

## Hardware

| Item | Valor |
|---|---|
| Sensor | OmniVision OV01A1S, RGB-IR, ACPI `OVTI01AF`, I2C `i2c-OVTI01AF:00`, porta CSI-2 5 |
| Processamento | Intel IPU6 (Tiger Lake), PCI `00:05.0`, ID `8086:9a19` |
| Saída | 1280x720 a 30 fps, imagem girada 180° no sensor |

Não é uma webcam USB: o sensor entrega dados crus a um processador de imagem da Intel dentro do chip.

## Por que não funciona de fábrica

São quatro obstáculos em sequência:

1. **A BIOS esconde o IPU6.** Com a opção Webcam desligada, `8086:9a19` nem aparece no `lspci`.
2. **O kernel não conhece o sensor.** O `ipu-bridge` e o driver `ov01a1s`/`ov01a10` do kernel não têm o
   ID ACPI `OVTI01AF`, então o sensor nunca é ligado ao IPU6.
3. **Sem cor correta.** Com o sensor reconhecido, o libcamera já mostra imagem, mas invertida e
   verde/magenta. O sensor é RGB-IR (mosaico 4x4 com pixels infravermelhos) e o ISP por software do
   libcamera não sabe reconstruir cor desse padrão. É preciso o ISP de hardware da Intel.
4. **O PipeWire perde câmeras.** O IPU6 cria 64 nós `/dev/videoN` brutos. O monitor V4L2 do PipeWire
   (`spa/plugins/v4l2/v4l2-udev.c`) aceita no máximo 64 dispositivos, registra todos na ordem do udev sem
   olhar capacidades e enumera o caminho PCI antes do virtual e do USB. Resultado: os 64 nós brutos lotam a
   lista e qualquer loopback ou webcam USB é descartado em silêncio. Nenhuma regra udev tira um
   dispositivo dessa conta.

## Solução

### 1. BIOS

F2 → **Onboard Devices** → **Webcam = Enabled**. Referência: artigo da Intel sobre a opção Webcam do NUC
M15 (link em [Licenças e fontes](licencas.md)).

### 2. Lado do kernel (`instalar-webcam.sh`)

Dois pacotes DKMS adicionam o ID `OVTI01AF`:

- `webcam/ipu-bridge-ovti01af/`: o `ipu-bridge.c` do kernel Ubuntu exato
  (`webcam/ipu-bridge-ovti01af/ORIGEM.txt`) com a linha `IPU_SENSOR_CONFIG("OVTI01AF", 1, 400000000)`.
- `webcam/ov01a1s-ovti01af/`: o `ov01a1s.c` da Intel (github.com/intel/ipu6-drivers) com `{ "OVTI01AF" }`
  na tabela de IDs.

### 3. ISP da Intel (`webcam/construir-isp.sh` e `webcam/instalar-isp.sh`)

O `webcam/construir-isp.sh`, sem root, baixa e compila em `webcam/stage`:

- **ipu6-camera-bins**: bibliotecas proprietárias da Intel (ISP e 3A), variante `ipu6` (Tiger Lake);
- **ipu6-camera-hal**: o HAL da câmera, compilado com `IPU_VER=ipu6`; o sensor é configurado como
  `ov01a1s-uf` na porta CSI-2 5 (`/usr/local/etc/camera/ipu6/sensors/ov01a1s-uf.xml`);
- **icamerasrc**: o plugin GStreamer que usa o HAL (branch `icamerasrc_slim_api`).

O `webcam/instalar-isp.sh`, como root:

1. copia tudo para `/usr/local`;
2. instala o módulo **PSYS** (`webcam/intel-ipu6-psys/`, da Intel, compilado contra os headers do
   kernel 7.0) via DKMS, que cria `/dev/ipu-psys0`;
3. cria a regra udev que dá acesso ao `/dev/ipu-psys0` ao usuário logado;
4. cria o loopback dedicado `/dev/video90` ("IPU6 ISP Camera") com `v4l2loopback-ctl` no serviço de
   sistema `ipu6-loopback`, sem mexer em outros loopbacks (como o do Iriun), e a regra
   `71-ipu6-loopback-caps.rules`, que o marca como câmera;
5. instala o serviço de usuário `ipu6-webcam` e o auxiliar `ipu6-isys-ctl`;
6. instala três regras do WirePlumber em `~/.config/wireplumber/wireplumber.conf.d/`:
   - `50-ipu6-hide-raw-v4l2.conf` esconde os 64 nós brutos;
   - `51-ipu6-hide-libcamera.conf` esconde a câmera do libcamera, de cor errada;
   - `52-ipu6-hide-loopback-v4l2.conf` esconde o nó V4L2 duplicado do `/dev/video90`.

### 4. O serviço `ipu6-webcam` (sob demanda)

Ligar sensor e ISP custa cerca de 7% de um núcleo, 160 MB de memória e 3 W a mais no processador. Manter
isso ligado o tempo todo não faz sentido, então o serviço (`webcam/ipu6-webcam-ondemand.py`) tem duas
partes:

- **Provedor**, sempre ligado (0% de CPU, cerca de 50 MB):
  `appsrc → tee → v4l2sink /dev/video90 + pipewiresink mode=provide`. Em repouso não envia quadros: só
  um quadro preto na partida, que leva o formato aos destinos e deixa o loopback anunciando YUYV
  1280x720@30. Assim o nó PipeWire "IPU6 ISP Camera" e o `/dev/video90` estão sempre visíveis para os
  apps.
- **Câmera**, sob demanda: um subprocesso
  `gst-launch icamerasrc → videoconvert → videoflip 180° → fdsink`, cujos quadros chegam por um pipe e são
  empurrados no `appsrc`. Sobe em cerca de 0,3 s quando um app abre a câmera e desliga `IDLE_SECONDS`
  (5 s) depois que o último fecha. Roda em subprocesso para devolver os cerca de 300 MB do HAL da Intel
  em repouso e para um travamento do HAL não derrubar o provedor.

Os apps são detectados sem consultas periódicas:

- **PipeWire**: `stdbuf -oL pw-dump -m ipu6_isp_camera` acompanha o estado do nó; `running` significa que
  há um app conectado. Sem o `stdbuf` a saída chega em blocos, com segundos de atraso.
- **V4L2**: inotify em `/dev/video90` (abrir e fechar) seguido de uma varredura de `/proc` por processos
  com o dispositivo aberto, ignorando o próprio provedor.

Enquanto a câmera está ligada existe o arquivo `$XDG_RUNTIME_DIR/ipu6-webcam/active`, que o serviço da
barra de LED usa para acender o pulso verde. A pasta é criada quando o serviço inicia.

Ajustes na unidade (`systemctl --user edit ipu6-webcam`):

| Variável | Padrão | Efeito |
|---|---|---|
| `IDLE_SECONDS` | 5 | Espera sem apps antes de desligar sensor e ISP |
| `SHARPNESS` | 90 | Nitidez do ISP, de -128 a 127 |
| `ICAMERASRC_EXTRA` | vazio | Outras propriedades do `icamerasrc`, ex.: `contrast=10 saturation=10` |
| `ALWAYS_ON` | `no` | `yes` mantém a câmera sempre ligada |
| `ISYS_UNBIND` | `no` | Ver "Desvincular o ISYS", abaixo |

### 5. Firefox e webcams USB

- **Firefox**: por padrão ele procura câmeras varrendo `/dev/video0` a `/dev/video63` e lista os 64 nós
  brutos como "ipu6". Com `media.webrtc.camera.allow-pipewire = true` em `about:config` (ou numa linha
  `user_pref("media.webrtc.camera.allow-pipewire", true);` no `user.js` do perfil) ele passa a pedir a
  câmera ao PipeWire pelo portal do GNOME, e lista só as câmeras de verdade. O Chrome enumera pelo udev e
  não precisa disso.
- **Webcams USB** (por exemplo uma EMEET em `/dev/video65`): o PipeWire as descarta pelo limite de 64. A
  solução é recompilar só o plugin `libspa-v4l2.so` com `MAX_DEVICES` 256
  (`webcam/spa-v4l2-max-devices.patch`):

  ```bash
  ./webcam/construir-spa-v4l2.sh        # sem root: baixa o fonte da mesma versão do PipeWire e compila
  sudo ./webcam/instalar-spa-v4l2.sh    # instala em /usr/local/lib/spa-0.2 e define SPA_PLUGIN_DIR
  ```

  Não precisa de meson: os quatro `.c` do plugin compilam direto com gcc, um `config.h` mínimo e um shim
  de `sd-login.h`, ligando em `libsystemd.so.0` como o plugin da distribuição. O instalador cria
  `/usr/local/lib/spa-0.2` com symlinks para os outros plugins do sistema e define `SPA_PLUGIN_DIR` em
  `/etc/environment.d/60-nuc-m15-spa-v4l2.conf`. **Precisa ser refeito quando o pacote `pipewire`
  atualizar** (ver [Manutenção](manutencao.md)).

### Desvincular o ISYS (opcional, desligado por padrão)

Outra forma de sumir com os 64 nós brutos é desvincular o driver `intel_ipu6_isys` enquanto a câmera não
está em uso. O auxiliar `webcam/ipu6-isys-ctl` faz `bind` e `unbind` como root (sudo sem senha só para ele,
via `/etc/sudoers.d/ipu6-isys`), e com `ISYS_UNBIND=yes` o serviço desvincula em repouso e religa em 0,2 s
quando um app abre a câmera.

**Fica desligado porque derruba o kernel.** No kernel 7.0.0-42, se algum processo (o PipeWire da tela de
login, o Chrome enumerando câmeras) tiver um nó do IPU6 aberto no momento do `unbind`, o `close()`
seguinte causa um Oops em `v4l2_release`. Depois disso o sensor perde o `/dev/v4l-subdev`, o HAL não
programa mais a exposição e a imagem fica preta até reiniciar. O auxiliar recusa o `unbind` com nós
abertos, mas a janela de corrida continua. O plugin recompilado acima resolve o mesmo problema sem esse
risco.

## Qualidade de imagem

O ISP usa o ajuste genérico `ov01a1s.aiqb` da Intel. Em pouca luz a redução de ruído deixa a imagem com
aspecto de aquarela. Medições na mesma cena (variância laplaciana para detalhe, desvio numa área lisa
para ruído):

| Ajuste | Detalhe | Ruído |
|---|---|---|
| padrão | 5,5 | 6,7 |
| `sharpness=90` | 7,5 | 6,7 |
| `sharpness=127` | 8,0 | 8,0 |

`sharpness=90` é o único ajuste que melhora sem efeito colateral e é o padrão da unidade. `scene-mode`
diferente de `auto` falha (o perfil só tem o ajuste VIDEO); 15 ou 10 fps, `exposure-time-range`,
`gain-range`, `wdr-level` e `ev` não reduzem o ruído; `isp-control` não existe no build "slim" do
icamerasrc.

## Detalhes que custaram tempo

- O `appsrc` precisa de formato completo (`interlace-mode`, `pixel-aspect-ratio`, `colorimetry`), senão o
  `v4l2sink` recusa a negociação.
- Os quadros vindos do subprocesso precisam de carimbo de tempo zerado (vêm de outro relógio), e o
  `pipewiresink` precisa de `sync=false`.
- Com `exclusive_caps`, depois que um escritor fecha, o loopback demora alguns segundos para aceitar outro
  ("not a output device"); o provedor tenta por até 30 s.
- O `intervideosrc` não serve como ponte: não negocia com o `v4l2sink` e quadros pretos a 30 fps custam
  10% de CPU.
- Na primeira partida do sistema o `icamerasrc` pode falhar com "could not set property device-name"
  porque o HAL ainda não está pronto; o reinício automático do serviço cobre isso.
- Se o PipeWire reiniciar, o nó publicado some; a unidade tem `PartOf=pipewire.service` para reiniciar
  junto.

## Se algo der errado

- `./testar-webcam.sh` confere drivers, `/dev/ipu-psys0`, serviço, nó PipeWire e `/dev/video90`, e salva
  capturas em `webcam/`.
- `journalctl --user -u ipu6-webcam -f` mostra quando a câmera liga e desliga.
- **Imagem preta** e `dmesg` com `Oops` em `v4l2_release`: reinicie o notebook e confira que
  `ISYS_UNBIND` não está como `yes`.
- **"IPU6 ISP Camera" sumiu dos apps** depois de reiniciar o PipeWire:
  `systemctl --user restart ipu6-webcam`.
- **Câmera não aparece de jeito nenhum**: confira na BIOS se a Webcam está habilitada e se
  `lspci -nn | grep 9a19` mostra o IPU6.
- **Webcam USB some do Firefox** depois de uma atualização: o pacote `pipewire` mudou de versão; rode de
  novo os dois scripts do plugin.
