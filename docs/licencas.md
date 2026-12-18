# Licenças e fontes

## Licença do projeto

O código deste repositório (scripts, serviços, regras e documentação) é distribuído sob a **GPL-2.0**; o
texto está em [`LICENSE`](../LICENSE).

## Código de terceiros incluído

Os fontes de terceiros versionados mantêm a licença e os créditos originais:

| Pasta | Origem | Licença |
|---|---|---|
| `ithc-linux/` | github.com/quo/ithc-linux | GPL-2.0 OR BSD-2-Clause |
| `webcam/ipu-bridge-ovti01af/` | `drivers/media/pci/intel/ipu-bridge.c` do kernel Ubuntu | GPL-2.0 |
| `webcam/ov01a1s-ovti01af/` | `ov01a1s.c` de github.com/intel/ipu6-drivers | GPL-2.0 |
| `webcam/intel-ipu6-psys/` | módulo PSYS de github.com/intel/ipu6-drivers | GPL-2.0 |
| `webcam/spa-v4l2-max-devices.patch` | modificação de um arquivo do PipeWire | MIT (a do PipeWire) |

## O que não é redistribuído

As bibliotecas proprietárias `ipu6-camera-bins` da Intel não estão no repositório: o
`webcam/construir-isp.sh` as baixa do repositório oficial da Intel na máquina de quem instala, junto com o
HAL e o `icamerasrc`.

## Fontes e referências

- Driver ithc: https://github.com/quo/ithc-linux
- Intel ipu6-drivers (ov01a1s, PSYS): https://github.com/intel/ipu6-drivers
- Intel ipu6-camera-bins, ipu6-camera-hal e icamerasrc: https://github.com/intel
- Projeto de referência para a webcam deste chassi: https://github.com/cleisonsantos/ipu6-ov01a1s-webcam
- Artigo da Intel sobre a opção Webcam da BIOS do NUC M15:
  https://www.intel.com/content/www/us/en/support/articles/000091384/intel-nuc.html
- Protocolo do ITE 8291 (teclados RGB): projeto `ite8291r3-ctl`
