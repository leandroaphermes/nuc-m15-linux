#!/usr/bin/env python3
"""Testa o caminho de cor estatica do driver de lightbar da TUXEDO (paleta + efeito 0x01), sem modo usuario.
Uso (root): testar-estatico.py
Sequencia: liga (0x1a) -> paleta 1 = AZUL + estatico cor 1 (6 s) -> paleta 1..7 arco-iris + estatico cor 8 (6 s)
           -> paleta 1 = BRANCO fraco + estatico (fica assim)
"""
import sys, time
sys.path.insert(0, __import__("os").path.dirname(__file__))
from ite8291 import ITE8291
d = ITE8291()
print("estado:", d.get_ctrl().hex(' '))
d.ctrl(0x1a, 0x00, 0x01, 0x04, 0x00, 0x00, 0x00, 0x01)        # "write_on" (variante 0x6010)
d.set_palette(1, (0, 0, 255)); d.ctrl(0x08, 0x02, 0x01, 0x01, 0x32, 0x08, 0x00, 0x00)
print("1) estatico AZUL (paleta 1, cor 8 como a TUXEDO) - 6 s", flush=True); time.sleep(6)
for i, rgb in enumerate([(255,0,0),(255,128,0),(255,255,0),(0,255,0),(0,255,255),(0,0,255),(255,0,255)], start=1):
    d.set_palette(i, rgb)
d.ctrl(0x08, 0x02, 0x01, 0x01, 0x32, 0x08, 0x00, 0x00)
print("2) estatico com cor 8 (lista 1..7 arco-iris): varias cores por zona? - 6 s", flush=True); time.sleep(6)
d.set_palette(1, (60, 60, 60)); d.ctrl(0x08, 0x02, 0x01, 0x01, 0x32, 0x08, 0x00, 0x00)
print("3) estatico BRANCO fraco (fica)", flush=True)
print("estado:", d.get_ctrl().hex(' '))
