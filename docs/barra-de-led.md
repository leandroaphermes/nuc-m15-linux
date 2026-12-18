# Barra de luz frontal

## Hardware

| Item | Valor |
|---|---|
| Controlador | ITE 8291 rev 0.03, USB HID `048d:6007` |
| Placa | "PL5TU1B LB BD" |
| Firmware | o da experiência Alexa do NUC M15 |

É o mesmo controlador dos teclados RGB da ITE e fala o mesmo protocolo do projeto `ite8291r3-ctl`:
relatórios de 8 bytes que começam pelo número do comando. No Windows só a Alexa a usava; no Linux não há
driver.

## O que o firmware permite

O firmware só tem **efeitos prontos com cores fixas**. Dá para escolher o efeito, o brilho e a velocidade,
mas não a cor:

- não há controle por LED: o modo usuário (`0x33`) não faz nada;
- a paleta (`0x14`) é ignorada;
- nenhum comando de cor livre foi encontrado: paleta em vários formatos, relatórios de saída, `0x12` e o
  byte de direção foram testados sem efeito (anotações em `ledbar/efeitos.txt`).

Efeitos disponíveis no comando `nucbar`:

| Nome | Código | Aparência |
|---|---|---|
| `red`, `red2` | `0x07`, `0x08` | vermelho fixo (no Windows: microfone mudo) |
| `green-flash`, `green-pulse` | `0x0c`, `0x0d` | verde piscando ou pulsando |
| `listening` | `0x05` | "Aurora": branco expandindo para bordas azuis |
| `speaking`, `thinking` | `0x06`, `0x0a` | animações azuis e brancas da Alexa |
| `idle`, `idle2` | `0x02`, `0x03` | animações de repouso |
| `blue-dots`, `blue-dots2`, `red-dots` | `0x0f`, `0x10`, `0x11` | pontos azuis ou vermelhos |
| `off` | — | apaga |

## Comando `nucbar`

```bash
sudo ./ledbar/instalar-ledbar.sh     # instala o comando, a regra udev e o serviço de eventos
nucbar listening                     # efeito Aurora
nucbar red --brilho 20               # vermelho fixo, brilho 0–100
nucbar green-pulse --velocidade 3    # velocidade 0–10
nucbar off
```

A regra `ledbar/70-nuc-ledbar.rules` dá acesso à barra ao usuário logado (`uaccess`), então o comando não
precisa de `sudo`.

### Cuidado com comandos crus

O comando `0x12` com um valor inesperado (`12 00 ff`) deixou a barra apagada, e nada pelo USB a religou,
nem reiniciar o dispositivo. Só um **desligamento completo** (carregador fora e botão de energia
pressionado por 30 s) reiniciou o controlador. Por isso o `nucbar raw` bloqueia `0x12` e os comandos de
significado desconhecido `0x13 0x19 0x20 0x21 0x87 0xa2`, a menos que se use `--force`. A lista de
comandos que o firmware reconhece está em `ledbar/comandos.txt`.

Os scripts de engenharia reversa (varreduras, testes de cor, recuperação após o `0x12`) foram retirados da
árvore por esse risco. Eles continuam no histórico do git, por exemplo
`git show 3c97b15:ledbar/varrer-efeitos.py`.

## Serviço de eventos `nucbar-events`

Serviço de usuário que mostra eventos do sistema na barra:

| Evento | Efeito | Duração |
|---|---|---|
| webcam interna em uso | `green-pulse` | enquanto a câmera estiver ligada |
| microfone mudo | `red` | enquanto estiver mudo |
| CPU a 90 °C ou mais | `red-dots` | enquanto estiver quente |
| bateria em 15% ou menos, descarregando | `thinking` | enquanto durar |
| notificação na tela | `green-flash` | 3 s |
| carregador conectado / desconectado | `blue-dots` / `red-dots` | 3 s |
| serviço iniciando | `listening` | 4 s |
| nada acontecendo | `off` | — |

Prioridade entre os estados contínuos: câmera, depois microfone, CPU e bateria.

Como cada evento é detectado:

- **Webcam**: o arquivo `$XDG_RUNTIME_DIR/ipu6-webcam/active`, mantido pelo serviço da webcam. Sem esse
  serviço, o estado do nó PipeWire `ipu6_isp_camera` ou um processo com `/dev/video90` aberto, ignorando
  o próprio serviço da webcam, que mantém o dispositivo aberto o tempo todo.
- **Notificações**: monitor do D-Bus (`BecomeMonitor` em `org.freedesktop.Notifications.Notify`).
- **Microfone**: `wpctl get-volume @DEFAULT_AUDIO_SOURCE@`.
- **Bateria, carregador e temperatura**: arquivos do sistema em `/sys`.

As regras ficam em `/etc/nucbar-events.conf`; uma cópia em `~/.config/nucbar-events.conf` tem prioridade.
Cada evento pode ser desligado (`*_enabled = no`) ou ter o efeito, o brilho e a duração trocados. Depois
de editar: `systemctl --user restart nucbar-events`.

## Detalhes do hidraw

- Ler um relatório de configuração exige um buffer de 9 bytes, porque o relatório não tem número de ID.
- Relatórios de saída precisam de um byte zero no início, que o hidraw descarta como ID do relatório.

## Se algo der errado

- `nucbar status` mostra se o dispositivo foi encontrado.
- `journalctl --user -u nucbar-events -f` mostra cada mudança de efeito e o evento que a causou.
- Barra totalmente apagada e sem responder a nenhum efeito: desligue o notebook por completo, tire o
  carregador, segure o botão de energia por 30 s e ligue de novo.
