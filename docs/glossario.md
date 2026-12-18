# Glossário

Termos que aparecem na documentação, em linguagem simples.

**ACPI** — Tabelas e pequenos programas que a BIOS entrega ao sistema operacional descrevendo o hardware
do notebook: ventoinha, sensores, câmera, botões. O Linux lê essas tabelas para saber o que existe e como
controlar. Boa parte deste projeto veio de ler a ACPI do NUC M15.

**BIOS / setup (F2)** — Firmware que liga o notebook antes do sistema. Aperte F2 logo ao ligar para entrar
nas configurações. A webcam, por exemplo, precisa ser habilitada lá.

**cooling device / duty** — Forma como o Linux expõe a ventoinha. "Duty" é a porcentagem de rotação pedida
(0% parada, 100% máxima). Neste notebook há 51 níveis, de 2 em 2%.

**DKMS** — Sistema que recompila automaticamente drivers que não vêm no kernel do Ubuntu sempre que o
kernel é atualizado. Todos os drivers deste projeto são instalados assim, então sobrevivem às atualizações.

**Driver / módulo do kernel** — Programa que ensina o Linux a conversar com uma peça de hardware.

**DPTF / DTT** — Framework térmico da Intel (Dynamic Platform and Thermal Framework, depois Dynamic Tuning
Technology). No Windows um serviço da Intel controla ventoinha e limites de potência por ele; no Linux, o
equivalente parcial é o `thermald` e, aqui, o serviço da ventoinha.

**EC (Embedded Controller)** — Microcontrolador da placa-mãe que cuida de ventoinha, bateria, carregador e
teclas especiais. Tem memória própria que sobrevive a reinicializações; só zera com o notebook totalmente
desligado.

**hidraw** — Acesso direto a um dispositivo USB do tipo HID (teclados, controles, a barra de LED). Usado
para mandar comandos à barra sem precisar de driver.

**IOMMU / `intremap=nosid`** — A IOMMU protege a memória contra dispositivos mal-comportados. Neste
notebook ela bloqueia por engano as interrupções da tela de toque; o parâmetro `intremap=nosid` relaxa só
essa verificação.

**IPU6** — Unidade de processamento de imagem da Intel, onde a webcam está ligada. Tem duas partes: o
ISYS, que recebe a imagem crua do sensor, e o PSYS, que processa (ISP).

**ISP** — Processador de sinal de imagem: transforma os dados crus do sensor em uma imagem com cores,
exposição e nitidez corretas.

**Kernel** — O núcleo do Linux. O Ubuntu o atualiza de tempos em tempos (por exemplo de 7.0.0-42 para
7.0.0-43); os drivers instalados via DKMS acompanham.

**Loopback (v4l2loopback)** — Câmera virtual. O serviço da webcam escreve a imagem processada em
`/dev/video90`, e apps como Chrome e OBS leem dela como se fosse uma webcam comum.

**PipeWire / WirePlumber** — Sistema de áudio e vídeo do Ubuntu. O GNOME, o Firefox e os apps em sandbox
pedem a câmera a ele. O WirePlumber decide quais dispositivos aparecem; as regras em
`~/.config/wireplumber/` escondem as câmeras inúteis.

**PL1 / PL2** — Limites de potência do processador: PL1 é o que ele pode gastar continuamente, PL2 o que
pode gastar por alguns segundos. Definem quanto o clock fica alto sob carga.

**RGB-IR** — Sensor de imagem que mistura pixels de cor com pixels infravermelhos. Precisa de um ISP que
saiba separar os dois; sem ele as cores saem erradas.

**RPM** — Rotações por minuto da ventoinha.

**Serviço (systemd)** — Programa que roda em segundo plano, inicia sozinho com o sistema e é reiniciado se
falhar. Os de sistema rodam como root (`sudo systemctl ...`); os de usuário rodam na sua sessão
(`systemctl --user ...`).

**THC (Touch Host Controller)** — Controlador da Intel no qual a tela de toque está ligada. O deste
notebook (Tiger Lake) não é suportado pelo driver oficial do kernel.

**udev** — Parte do Linux que reage quando um dispositivo aparece e aplica regras, como dar permissão ao
seu usuário para acessar a barra de LED ou marcar a câmera virtual como câmera.

**V4L2** — Interface padrão do Linux para câmeras. Cada câmera aparece como `/dev/videoN`.
