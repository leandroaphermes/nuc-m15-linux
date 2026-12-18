# Manutenção

## Depois de atualizar o Ubuntu

**Atualização de kernel** (por exemplo 7.0.0-42 para 7.0.0-43): todos os drivers deste projeto são DKMS
e são recompilados automaticamente na instalação do kernel novo. Para conferir:

```bash
dkms status        # ithc, ipu-bridge-ovti01af, ov01a1s-ovti01af e intel-ipu6-psys devem estar "installed" no kernel novo
```

O `ipu-bridge` modificado é uma cópia do fonte do kernel Ubuntu exato
(`webcam/ipu-bridge-ovti01af/ORIGEM.txt`). Dentro da mesma série (7.0.x) ele continua compilando. Numa
série nova, refaça a cópia a partir do fonte correspondente e reaplique a linha `OVTI01AF`.

**Atualização do PipeWire**: se você instalou o plugin V4L2 recompilado (webcams USB no Firefox), ele foi
feito para uma versão exata do PipeWire. Quando o pacote `pipewire` mudar de versão, rode de novo:

```bash
./webcam/construir-spa-v4l2.sh
sudo ./webcam/instalar-spa-v4l2.sh
```

O instalador confere se `webcam/src/pipewire/build/VERSION` bate com `pipewire --version` e recusa uma
versão diferente. Se as câmeras sumirem de todos os apps logo após uma atualização do PipeWire, apague
`/etc/environment.d/60-nuc-m15-spa-v4l2.conf`, saia da sessão e entre de novo: o PipeWire volta a usar o
plugin original até você recompilar.

## Verificação rápida

```bash
./testar-webcam.sh                               # webcam ponta a ponta
./fan/status-fan.sh                              # ventoinha (Ctrl+C para sair)
dmesg | grep -iE "ithc|ipu6|DMAR"                # mensagens do kernel da tela de toque e da câmera
systemctl --user status ipu6-webcam nucbar-events
systemctl status nuc-fan-curve
```

## O que não vai para o repositório

O `.gitignore` exclui:

- `acpi/`: o dump das tabelas ACPI inclui a tabela MSDM, que contém a chave OEM do Windows da máquina;
- `webcam/src/` e `webcam/stage/`: fontes e binários proprietários da Intel, regerados pelo
  `construir-isp.sh`;
- capturas de teste da webcam, artefatos de compilação e a configuração local do Claude Code (`.claude/`).

Os scripts de engenharia reversa da barra de LED foram retirados da árvore e continuam no histórico do git
(ver [Barra de luz frontal](barra-de-led.md)).

## Como desinstalar

| Recurso | Comandos |
|---|---|
| Tela de toque | `sudo make -C ithc-linux clear-nosid` e `sudo make -C ithc-linux dkms-uninstall`, depois reinicie |
| Ventoinha | `sudo systemctl disable --now nuc-fan-curve` |
| Webcam | `systemctl --user disable --now ipu6-webcam` e `sudo systemctl disable --now ipu6-loopback` |
| Barra de LED | `systemctl --user disable --now nucbar-events` |
| Plugin do PipeWire | apague `/etc/environment.d/60-nuc-m15-spa-v4l2.conf` e entre de novo na sessão |
