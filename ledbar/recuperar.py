#!/usr/bin/env python3
"""Recupera a barra depois de um comando que a deixou apagada (ex.: '12 00 ff').
Passos: (1) 12 00 03 + 1a on + efeito 0x05 Aurora; (2) reset USB do ITE (unbind/bind) + efeito 0x05.
Interativo. Uso (root)."""
import glob, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ite8291 import ITE8291
def usb_path():
    for u in glob.glob("/sys/bus/usb/devices/*"):
        try:
            if open(u + "/idVendor").read().strip() == "048d" and open(u + "/idProduct").read().strip() == "6007":
                return os.path.basename(u)
        except OSError:
            pass
def ask(n):
    return (input(f"{n}\n   barra? (acendeu / off) [Enter = off] ").strip() or "off").lower()
d = ITE8291()
d.ctrl(0x12, 0x00, 0x03); time.sleep(0.2); d.ctrl(0x1a, 0, 1, 4, 0, 0, 0, 1); time.sleep(0.2); d.set_effect(0x05, 5, 50, 0)
if "acend" in ask("P1: 12 00 03 + 1a on + 0x05 Aurora"):
    print("recuperada por comando"); sys.exit(0)
p = usb_path(); print("reset USB de", p)
os.close(d.fd)
open("/sys/bus/usb/drivers/usb/unbind", "w").write(p); time.sleep(2)
open("/sys/bus/usb/drivers/usb/bind", "w").write(p); time.sleep(3)
d = ITE8291(); print("dispositivo de volta em", d.dev)
d.set_effect(0x05, 5, 50, 0)
if "acend" in ask("P2: apos reset USB + 0x05 Aurora"):
    print("recuperada por reset USB"); sys.exit(0)
d.set_effect(0x02, 5, 50, 1)
if "acend" in ask("P3: efeito 0x02 (idle)"):
    sys.exit(0)
print("ainda apagada: proximo passo e desligar o notebook completamente (nao so reiniciar) por 30 s")
