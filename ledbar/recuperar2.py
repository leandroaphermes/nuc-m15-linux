#!/usr/bin/env python3
"""Recuperacao 2: reenvia com parametros ZERO cada comando desconhecido que foi tocado com valores
(12,13,19,20,21,87,a2,11), depois brilho via 09 02 32, 1a on, e efeito 0x05 Aurora. Uso (root)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ite8291 import ITE8291
d = ITE8291()
for c in (0x12, 0x13, 0x19, 0x20, 0x21, 0x87, 0xa2, 0x11):
    d.ctrl(c); time.sleep(0.15)
d.ctrl(0x09, 0x02, 0x32); time.sleep(0.15)
d.ctrl(0x1a, 0, 1, 4, 0, 0, 0, 1); time.sleep(0.15)
d.set_effect(0x05, 5, 50, 0)
print("efeito 0x05 (Aurora) enviado. Olhe a barra na borda frontal, abaixo do touchpad.")
r = input("   barra? (acendeu / off) [Enter = off] ").strip() or "off"
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "efeitos.txt"), "a") as f:
    f.write(f"# recuperar2 {time.strftime('%H:%M')}: zeros em 12,13,19,20,21,87,a2,11 + 09 02 32 + 1a on + 05 -> {r}\n")
if "acend" in r.lower():
    print("recuperada"); sys.exit(0)
# ultima tentativa por comando: brilho maximo e efeitos que funcionavam
d.ctrl(0x09, 0x02, 0x64); d.set_effect(0x02, 5, 100, 1)
r = input("   com brilho 100 e efeito 0x02: barra? [Enter = off] ").strip() or "off"
print("resultado:", r)
