# Tela sensível ao toque

## Hardware

| Item | Valor |
|---|---|
| Painel de toque | SiS `0457:1906` |
| Controlador | Intel Touch Host Controller (THC) v1, PCI `00:10.6`, ID `8086:a0d0` |
| Área ativa | 34,3 x 19,2 cm |

## Por que não funciona de fábrica

O toque não é um dispositivo I2C ou USB comum: ele fica atrás do THC da Intel. O driver oficial do kernel,
`intel-thc-hid`, só cobre o THC das gerações Meteor Lake em diante. O THC do Tiger Lake (v1) fala um
protocolo que apenas o driver `ithc`, do projeto linux-surface, implementa.

Mesmo com o `ithc`, sobra um segundo problema. A IOMMU (Intel VT-d) bloqueia as interrupções do THC com a
mensagem `DMAR: ... source-id verification failure`, porque o identificador de origem que o controlador
usa não bate com o esperado. Sem interrupções o driver não consegue ler o descritor HID e a tela não
responde.

## Solução

1. **Driver `ithc` via DKMS.** O fonte está em `ithc-linux/` (cópia de github.com/quo/ithc-linux) e é
   instalado como `ithc/0.1`, recompilado a cada atualização de kernel.
2. **`intremap=nosid` no kernel.** O alvo `make -C ithc-linux set-nosid` grava
   `/etc/default/grub.d/intremap-nosid.cfg` e roda `update-grub`. O parâmetro desliga só a verificação de
   source-id da remapeação de interrupções, mantendo a IOMMU ativa.
3. **Modo polling como reserva.** Se as interrupções falharem, `options ithc poll` em
   `/etc/modprobe.d/ithc-poll.conf` faz o driver consultar o controlador periodicamente, sem precisar
   reiniciar. Funciona, com custo pequeno de CPU. O `testar-irq.sh` remove esse arquivo quando o modo de
   interrupções passa a funcionar.

```bash
sudo ./instalar-touchscreen.sh          # DKMS ithc/0.1; sugere o polling se as interrupções falharem
sudo make -C ithc-linux set-nosid       # grava intremap=nosid e atualiza o GRUB
sudo reboot
sudo ./testar-irq.sh                    # confirma o modo de interrupções e remove o polling
```

Resultado esperado: um dispositivo HID "Intel Touch Host Controller" tratado pelo `hid-multitouch`. No
`dmesg` aparece `ithc 0000:00:10.6: no ACPI config, using legacy mode`, que é normal neste notebook.

## Se algo der errado

- `sudo ./diagnostico-thc.sh` gera `diagnostico-thc.txt` com ACPI, PCI e mensagens do kernel do THC.
- `dmesg | grep -iE "ithc|DMAR"`: `source-id verification failure` indica que o `intremap=nosid` não está
  ativo (`cat /proc/cmdline` para conferir).
- Depois de uma atualização do kernel: `dkms status` deve listar `ithc/0.1` como `installed` para o kernel
  novo.
- Para desfazer o parâmetro: `sudo make -C ithc-linux clear-nosid` e reinicie.
