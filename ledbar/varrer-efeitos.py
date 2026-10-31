#!/usr/bin/env python3
"""Varre os codigos de efeito do ITE 8291 para descobrir o que esta barra suporta.
Uso (root): varrer-efeitos.py [inicio] [fim]   (padrao 0x01..0x1f, 3 s cada, cor 1 = vermelho, brilho 50)
Comeca e termina com o arco-iris (0x05), que sabidamente funciona."""
import sys, time
sys.path.insert(0, __import__("os").path.dirname(__file__))
from ite8291 import ITE8291
d = ITE8291()
a = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0x01
b = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x1f
d.set_palette(1, (255, 0, 0))
d.set_effect(0x05, 5, 50, 0); print("controle: 0x05 arco-iris (deve acender) - 4 s", flush=True); time.sleep(4)
for e in range(a, b + 1):
    d.set_effect(e, 5, 50, 1)
    print(f"efeito 0x{e:02x} ({e}) cor 1 - 3 s", flush=True); time.sleep(3)
d.set_effect(0x05, 5, 50, 0); print("fim: arco-iris de novo", flush=True)
