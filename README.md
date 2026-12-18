# Intel NUC M15 (Avell B.ON) no Linux

Este projeto faz funcionar no Ubuntu as partes do notebook **Intel NUC M15**, vendido no Brasil pela Avell
como **B.ON**, que não funcionam sozinhas: a tela sensível ao toque, a webcam, o controle da ventoinha e a
barra de luz na frente do notebook.

## O que você ganha

| Recurso | Sem este projeto | Com este projeto |
|---|---|---|
| Tela sensível ao toque | Não responde | Toque e gestos funcionando |
| Webcam | Não aparece, ou aparece com cores erradas | Imagem correta no Meet, Zoom e navegadores; só liga quando um app usa |
| Ventoinha | Parada ou sempre na mesma rotação, com a CPU muito quente | Acelera e desacelera conforme a temperatura; parada em uso leve |
| Barra de luz | Sempre apagada | Avisa câmera em uso, microfone mudo, notificações e carregador |

Cada recurso é independente: instale só o que quiser.

## Antes de começar

- **Só para este notebook**: Intel NUC M15 (LAPBC710) ou Avell B.ON. Não use em outro modelo.
- **Sistema**: Ubuntu 26.04 com kernel 7.0. Foi feito e testado entre outubro e dezembro de 2026.
- **Você vai precisar** da senha de administrador, de internet e de uns 30 minutos.
- **Tudo é feito no Terminal** (abra com Ctrl+Alt+T). Copie e cole um comando por vez. Quando pedir senha,
  digite a sua: nada aparece enquanto você digita, é normal.
- **Atenção**: o projeto instala drivers e muda configurações do sistema. Faça backup dos seus arquivos
  antes. Não há garantia de funcionamento.

## 1. Preparar

Instale as ferramentas que a instalação usa:

```bash
sudo apt install build-essential dkms linux-headers-$(uname -r) git cmake autoconf automake libtool pkg-config libexpat1-dev libdrm-dev libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev libgstreamer-plugins-bad1.0-dev gstreamer1.0-tools gstreamer1.0-plugins-good gstreamer1.0-pipewire v4l2loopback-dkms v4l2loopback-utils v4l-utils python3-gi gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0 libudev-dev curl
```

Baixe o projeto e entre na pasta dele:

```bash
git clone https://github.com/leandroaphermes/nuc-m15-linux.git
```

```bash
cd nuc-m15-linux
```

Todos os comandos abaixo devem ser rodados de dentro dessa pasta.

## 2. Tela sensível ao toque

```bash
sudo ./instalar-touchscreen.sh
```

```bash
sudo make -C ithc-linux set-nosid
```

```bash
sudo reboot
```

Depois que o notebook reiniciar, abra o Terminal, entre de novo na pasta e rode:

```bash
sudo ./testar-irq.sh
```

**Deu certo se** a tela responde ao toque. Detalhes técnicos em [docs/touchscreen.md](docs/touchscreen.md).

## 3. Ventoinha

```bash
sudo ./fan/instalar-fan.sh
```

Para acompanhar temperatura e rotação ao vivo (Ctrl+C para sair):

```bash
./fan/status-fan.sh
```

Com a configuração padrão a ventoinha fica parada até 60 °C, acelera aos poucos e chega ao máximo em
92 °C. Para mudar isso, edite `/etc/nuc-fan-curve.conf` e reinicie o serviço com
`sudo systemctl restart nuc-fan-curve`. Detalhes em [docs/ventoinha.md](docs/ventoinha.md).

## 4. Webcam

**Primeiro, na BIOS:** reinicie o notebook e aperte **F2** repetidamente logo ao ligar. Em
**Onboard Devices**, deixe **Webcam** como **Enabled**, salve com **F10** e deixe o Ubuntu iniciar.

Depois, no Terminal:

```bash
sudo ./instalar-webcam.sh
```

```bash
./webcam/construir-isp.sh
```

Esse passo baixa e compila os programas da Intel e leva alguns minutos.

```bash
sudo ./webcam/instalar-isp.sh
```

```bash
systemctl --user daemon-reload && systemctl --user enable --now ipu6-webcam && systemctl --user restart wireplumber
```

Para testar:

```bash
./testar-webcam.sh
```

**Como usar:** nos aplicativos (Meet, Zoom, Chrome, OBS), escolha a câmera **"IPU6 ISP Camera"**. Ela só
liga de verdade quando algum app está usando.

**No Firefox:** digite `about:config` na barra de endereços, procure
`media.webrtc.camera.allow-pipewire`, deixe como **true** e reinicie o Firefox. Na primeira chamada o
Ubuntu pergunta se o Firefox pode usar a câmera: permita.

**Tem também uma webcam USB e ela não aparece no Firefox?** Rode estes dois comandos (o primeiro compila
uma peça do sistema de vídeo do Ubuntu e leva alguns minutos):

```bash
./webcam/construir-spa-v4l2.sh
```

```bash
sudo ./webcam/instalar-spa-v4l2.sh
```

Detalhes técnicos em [docs/webcam.md](docs/webcam.md).

## 5. Barra de luz

```bash
sudo ./ledbar/instalar-ledbar.sh
```

```bash
systemctl --user daemon-reload && systemctl --user enable --now nucbar-events
```

A partir daí a barra avisa automaticamente:

| Cor ou animação | Significado |
|---|---|
| Verde pulsando | A webcam está em uso |
| Vermelho fixo | O microfone está mudo |
| Pontos vermelhos | A CPU está muito quente, ou o carregador foi desconectado |
| Pontos azuis | O carregador foi conectado |
| Verde piscando | Chegou uma notificação |
| Apagada | Nada acontecendo |

Também dá para acender a barra à mão, por exemplo `nucbar listening`, `nucbar red --brilho 20` ou
`nucbar off`. As cores são fixas: o controle da barra não permite escolher uma cor qualquer. Para mudar o
que cada evento mostra, edite `/etc/nucbar-events.conf`. Detalhes em
[docs/barra-de-led.md](docs/barra-de-led.md).

## Depois de uma atualização do Ubuntu

Normalmente não é preciso fazer nada: os drivers são recompilados sozinhos quando o Ubuntu atualiza o
kernel. Se você instalou a peça para webcams USB do passo 4, rode de novo os dois comandos dela quando o
Ubuntu atualizar o PipeWire, o sistema de áudio e vídeo. Veja [docs/manutencao.md](docs/manutencao.md).

## Problemas comuns

- **A tela de toque parou depois de uma atualização**: rode `dkms status` e veja se `ithc` aparece como
  `installed`. Se não, rode `sudo ./instalar-touchscreen.sh` de novo.
- **A webcam mostra só imagem preta**: reinicie o notebook.
- **A "IPU6 ISP Camera" sumiu dos apps**: rode `systemctl --user restart ipu6-webcam`.
- **A ventoinha está alta com o notebook frio**: abra `./fan/status-fan.sh` e confira se a temperatura
  justifica; se o serviço estiver parado, ela fica em 60% por segurança.
- **A barra de luz apagou e não responde a nada**: desligue o notebook, tire o carregador, segure o botão
  de energia por 30 segundos e ligue de novo.
- **O processador parece lento**: veja [docs/desempenho-cpu.md](docs/desempenho-cpu.md).

## Como funciona por dentro

A pasta [docs/](docs/README.md) explica, para cada recurso, qual é o hardware, por que ele não funciona
de fábrica, como a solução foi construída e como diagnosticar problemas. Os termos técnicos estão no
[glossário](docs/glossario.md).

## Licença e créditos

O código deste projeto é distribuído sob a GPL-2.0 ([LICENSE](LICENSE)). Ele inclui drivers de terceiros
(linux-surface, Intel e kernel Linux), cada um com a sua licença e os seus créditos, listados em
[docs/licencas.md](docs/licencas.md).
