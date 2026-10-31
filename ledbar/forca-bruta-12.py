#!/usr/bin/env python3
"""Plano B: varre o comando 0x12 (que apagou a barra com '12 00 ff') em busca do valor que religa.
Para cada valor v: envia 12 00 v, depois efeito 0x05 Aurora, espera 0.4 s. Voce so observa a barra e, se
ela acender em algum momento, anota o valor impresso (ou pressione Ctrl-C). Uso (root): forca-bruta-12.py [byte1]"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ite8291 import ITE8291
d = ITE8291(); b1 = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0
print(f"varrendo 12 {b1:02x} v, v=00..ff (0.4 s cada); observe a barra", flush=True)
try:
    for v in range(256):
        d.ctrl(0x12, b1, v); time.sleep(0.1); d.set_effect(0x05, 5, 50, 0)
        print(f"\r  v=0x{v:02x}   ", end="", flush=True); time.sleep(0.4)
except KeyboardInterrupt:
    print(f"\ninterrompido em v=0x{v:02x}")
print("\nfim")
