# Documentação técnica

Esta pasta explica, para cada recurso, qual é o hardware, por que ele não funciona de fábrica no Linux,
como a solução foi construída e o que fazer quando algo dá errado. O [README principal](../README.md) traz
só o passo a passo de instalação.

| Documento | Conteúdo |
|---|---|
| [Glossário](glossario.md) | Os termos técnicos usados aqui, em linguagem simples |
| [Tela sensível ao toque](touchscreen.md) | Intel THC, driver `ithc`, IOMMU e `intremap=nosid` |
| [Webcam](webcam.md) | IPU6, sensor RGB-IR, ISP da Intel, serviço sob demanda, PipeWire e Firefox |
| [Ventoinha](ventoinha.md) | ACPI `TFN1`, heartbeat `IMOK`, curva, histerese e segurança |
| [Desempenho da CPU](desempenho-cpu.md) | Como medir limites de potência e o que já foi investigado |
| [Barra de luz frontal](barra-de-led.md) | ITE 8291, limites do firmware, comando `nucbar` e eventos do sistema |
| [Manutenção](manutencao.md) | Atualizações do Ubuntu, DKMS, PipeWire e o que fica fora do repositório |
| [Licenças](licencas.md) | Licença do projeto e de cada código de terceiros |

## Mapa de arquivos

```
instalar-touchscreen.sh   instala o driver ithc via DKMS e testa
testar-irq.sh             depois do reboot com intremap=nosid: valida o modo de interrupções
diagnostico-thc.sh        coleta ACPI, PCI e mensagens do kernel do THC se algo falhar
ithc-linux/               fonte do driver ithc (github.com/quo/ithc-linux)

instalar-webcam.sh        instala ipu-bridge e ov01a1s modificados via DKMS (lado kernel)
testar-webcam.sh          valida kernel, serviço ipu6-webcam, nó PipeWire e /dev/video90; gera JPEGs
webcam/ipu-bridge-ovti01af/   ipu-bridge.c do kernel Ubuntu + entrada OVTI01AF (DKMS)
webcam/ov01a1s-ovti01af/      ov01a1s.c da Intel + ID OVTI01AF (DKMS)
webcam/intel-ipu6-psys/       módulo PSYS (ISP) da Intel contra os headers do kernel 7.0 (DKMS)
webcam/construir-isp.sh       sem root: baixa e compila ipu6-camera-bins, HAL e icamerasrc em webcam/stage
webcam/instalar-isp.sh        root: instala em /usr/local, PSYS, udev, loopback, serviços, WirePlumber
webcam/ipu6-webcam-ondemand.py  serviço: nó PipeWire e /dev/video90 sempre visíveis; sensor e ISP só em uso
webcam/ipu6-webcam.service    unidade de usuário do serviço acima
webcam/ipu6-isys-ctl          auxiliar root: bind/unbind do driver ISYS (opcional, desligado por padrão)
webcam/50-ipu6-hide-raw-v4l2.conf       WirePlumber: esconde os 64 nós brutos do IPU6
webcam/52-ipu6-hide-loopback-v4l2.conf  WirePlumber: esconde o nó V4L2 duplicado do /dev/video90
webcam/71-ipu6-loopback-caps.rules      udev: marca /dev/video90 como câmera
webcam/construir-spa-v4l2.sh  sem root: recompila o plugin V4L2 do PipeWire com limite de 256 dispositivos
webcam/instalar-spa-v4l2.sh   root: instala esse plugin e aponta o PipeWire para ele
webcam/spa-v4l2-max-devices.patch  a mudança aplicada no PipeWire

fan/nuc-fan-curve.py      serviço da curva de ventoinha
fan/nuc-fan-curve.conf    curva e parâmetros (instalado em /etc/nuc-fan-curve.conf)
fan/nuc-fan-curve.service unidade systemd (watchdog, reinício, rotação de segurança)
fan/instalar-fan.sh       instala ou atualiza e reinicia o serviço
fan/status-fan.sh         mostra temperatura, rotação pedida e RPM ao vivo
fan/mapear-rpm.sh         mede o RPM de cada nível (pare o serviço antes)
fan/rampa-cpu.sh          carrega a CPU e mostra clock, potência e temperatura

ledbar/nucbar.py          comando nucbar (efeitos, brilho, desligar, raw)
ledbar/ite8291.py         biblioteca do protocolo ITE 8291 via hidraw
ledbar/70-nuc-ledbar.rules  udev: acesso à barra sem root
ledbar/instalar-ledbar.sh instala o comando nucbar, a regra udev e o serviço de eventos
ledbar/nucbar-events.py   serviço de usuário: mostra eventos do sistema na barra
ledbar/nucbar-events.conf regras (instalado em /etc/nucbar-events.conf; ~/.config tem prioridade)
ledbar/efeitos.txt, comandos.txt  anotações da engenharia reversa do firmware da barra
```

`webcam/src` e `webcam/stage` são gerados por `construir-isp.sh` (fontes e staging, cerca de 160 MB) e
podem ser apagados depois da instalação. `acpi/`, quando existe, é um dump local das tabelas ACPI usado na
análise e não é versionado.
