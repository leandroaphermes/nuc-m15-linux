# Intel NUC M15 (Avell B.ON) no Linux

Suporte a hardware que não funciona de fábrica no Intel NUC M15 Laptop Kit (LAPBC710), vendido no
Brasil pela Avell como **B.ON**: touchscreen, webcam e controle da ventoinha. Tudo foi feito e
validado em **Ubuntu 26.04, kernel 7.0.0-42-generic**, em 31/10/2026.

| Componente | Hardware | Situação de fábrica | Solução |
|---|---|---|---|
| Touchscreen | SiS 0457:1906 atrás do Intel Touch Host Controller (THC) PCI `00:10.6`, ID `8086:a0d0` | Sem driver (o `intel-thc-hid` do kernel só cobre Meteor Lake+) | Driver `ithc` (linux-surface) via DKMS + `intremap=nosid` |
| Webcam | Sensor RGB-IR OmniVision OV01A1S (ACPI `OVTI01AF`) atrás do Intel IPU6 PCI `00:05.0` | IPU oculto pela BIOS; sensor sem driver; cor impossível sem ISP | BIOS + `ipu-bridge`/`ov01a1s` patchados + pilha ISP da Intel (PSYS, HAL, icamerasrc) |
| Ventoinha | ACPI DPTF `TFN1` controlado pelo EC | Firmware entrega o controle ao SO, que nada faz: ventoinha parada, CPU a 95 °C em idle | Daemon de curva com heartbeat `imok` |

## Estrutura

```
instalar-touchscreen.sh   instala o ithc via DKMS e testa
testar-irq.sh             após o reboot com intremap=nosid: valida modo de interrupções
diagnostico-thc.sh        coleta ACPI/PCI/dmesg do THC se algo falhar
ithc-linux/               fonte do driver ithc (github.com/quo/ithc-linux)

instalar-webcam.sh        instala ipu-bridge e ov01a1s patchados via DKMS (lado kernel)
testar-webcam.sh          valida kernel, serviço do ISP, nó PipeWire e /dev/video90; gera JPEGs
webcam/ipu-bridge-ovti01af/   ipu-bridge.c do kernel Ubuntu + entrada OVTI01AF (DKMS)
webcam/ov01a1s-ovti01af/      ov01a1s.c da Intel + ID OVTI01AF (DKMS)
webcam/intel-ipu6-psys/       módulo PSYS (ISP) da Intel contra os headers do kernel 7.0 (DKMS)
webcam/construir-isp.sh       sem root: clona e compila ipu6-camera-bins, HAL e icamerasrc em webcam/stage
webcam/instalar-isp.sh        root: instala em /usr/local, PSYS, udev, loopback, serviços, WirePlumber
webcam/ipu6-webcam-start      a ponte: icamerasrc -> rotação 180° -> /dev/video90 + nó PipeWire
webcam/71-ipu6-loopback-caps.rules   udev: marca /dev/video90 como câmera

fan/nuc-fan-curve.py      daemon da curva de ventoinha
fan/nuc-fan-curve.conf    curva e parâmetros (instalado em /etc/nuc-fan-curve.conf)
fan/nuc-fan-curve.service unidade systemd (watchdog, reinício, duty de segurança)
fan/instalar-fan.sh       instala/atualiza e reinicia o serviço
fan/status-fan.sh         mostra temperatura, duty e RPM ao vivo
fan/mapear-rpm.sh         mede o RPM por estado (pare o serviço antes)

acpi/                     dump das tabelas ACPI (DSDT/SSDTs descompilados) usado na análise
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
   A ponte publica a imagem processada em dois lugares: um nó PipeWire **"IPU6 ISP Camera"** (GNOME,
   Firefox, apps via portal) e o loopback **/dev/video90** (Chrome, OBS e apps que abrem V4L2 direto).
   Os dois são necessários porque o monitor V4L2 do PipeWire aceita no máximo 64 dispositivos e o IPU6
   cria 64 nós brutos, derrubando qualquer loopback da lista.

Observações: as bibliotecas `ipu6-camera-bins` são proprietárias da Intel; o serviço `ipu6-webcam`
mantém sensor e ISP ativos (~9% de CPU) e pode ser pausado com `systemctl --user stop ipu6-webcam`.
Regras do WirePlumber em `~/.config/wireplumber/wireplumber.conf.d/` escondem os 64 nós brutos e a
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

Curva padrão (`/etc/nuc-fan-curve.conf`): `45:0, 55:25, 65:40, 75:55, 85:75, 92:100` (°C:%),
histerese 3 °C, suavização 0,25, banda morta 4 pontos, resposta imediata a saltos ≥ 8 °C ou acima de
85 °C. Medido: 20% ≈ 1.950 RPM, 60% ≈ 4.270 RPM, 100% ≈ 5.750 RPM. Após editar a curva:
`sudo systemctl restart nuc-fan-curve`.

## Manutenção

- Todos os módulos são DKMS (`dkms status`): recompilam a cada atualização de kernel.
- Se algo parar após um update: `./testar-webcam.sh`, `./fan/status-fan.sh`, `dmesg | grep -iE "ithc|ipu6|DMAR"`.
- O `ipu-bridge` patchado é cópia do fonte do kernel Ubuntu exato (ver `webcam/ipu-bridge-ovti01af/ORIGEM.txt`);
  em um kernel de outra série, refaça a cópia a partir do fonte correspondente e reaplique a linha `OVTI01AF`.

## O que não vai para o repositório

O `.gitignore` exclui: `acpi/` (o dump inclui a tabela MSDM, que contém a chave OEM do Windows desta
máquina), `webcam/src/` e `webcam/stage/` (fontes e binários proprietários da Intel, regerados pelo
`construir-isp.sh`), as capturas de teste da webcam e artefatos de build. Os fontes versionados de
terceiros são GPL-2.0 (`ipu-bridge.c` do kernel, `ov01a1s.c` e PSYS da Intel) e CC0/GPL (`ithc-linux`).

## Fontes

- Driver ithc: https://github.com/quo/ithc-linux
- Intel ipu6-drivers (ov01a1s, PSYS): https://github.com/intel/ipu6-drivers
- Intel ipu6-camera-bins, ipu6-camera-hal, icamerasrc: https://github.com/intel
- Projeto de referência para a webcam deste chassi: https://github.com/cleisonsantos/ipu6-ov01a1s-webcam
- Artigo Intel sobre a opção Webcam da BIOS do NUC M15: https://www.intel.com/content/www/us/en/support/articles/000091384/intel-nuc.html
