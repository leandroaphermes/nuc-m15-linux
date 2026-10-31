#!/usr/bin/env python3
"""Procura o comando que define a COR da barra (a paleta 14 00 nao teve efeito). Interativo; grava em efeitos.txt.
Cada passo tenta uma variante e aplica o efeito fixo 0x07; esperado: VERDE se a variante funcionar (vermelho = nao)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from ite8291 import ITE8291
d = ITE8291(); out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "efeitos.txt")
G = (0, 255, 0)
def out64(*b):  # relatorio de saida de 64 bytes (report id 0 + dados)
    data = bytes(b) + bytes(64 - len(b)); os.write(d.fd, bytes([0]) + data)
passos = [
  ("1: 14 01 01 R G B (forma TUXEDO 0x7000) + 0x07 cor1", lambda: (d.ctrl(0x14,0x01,0x01,*G), d.set_effect(0x07,5,50,1))),
  ("2: 14 00 00 R G B (indice 0) + 0x07 cor0", lambda: (d.ctrl(0x14,0x00,0x00,*G), d.set_effect(0x07,5,50,0))),
  ("3: 14 02 01 R G B + 0x07 cor1", lambda: (d.ctrl(0x14,0x02,0x01,*G), d.set_effect(0x07,5,50,1))),
  ("4: 0x07 com byte 'direcao'=4 (08 02 07 05 32 01 04 00)", lambda: d.ctrl(0x08,0x02,0x07,0x05,0x32,0x01,0x04,0x00)),
  ("5: 0x07 cor=4 (verde na tabela ITE) e direcao=0", lambda: d.set_effect(0x07,5,50,4)),
  ("6: relatorio de saida 64B: [R G B ...] + 0x07", lambda: (out64(*G), d.set_effect(0x07,5,50,1))),
  ("7: relatorio de saida 64B: [07 R G B] + 0x07", lambda: (out64(0x07,*G), d.set_effect(0x07,5,50,1))),
  ("8: 12 00 01 R G B + 0x07", lambda: (d.ctrl(0x12,0x00,0x01,*G), d.set_effect(0x07,5,50,1))),
  ("9: 16 00 00 + saida 64B [R G B...] + 0x07 (modo linha, mas com 0x07)", lambda: (d.ctrl(0x16,0,0), out64(0,*G,*G,*G), d.set_effect(0x07,5,50,1))),
]
with open(out, "a") as f:
    f.write(f"# busca comando de cor {time.strftime('%Y-%m-%d %H:%M')} (esperado VERDE)\n")
    for desc, fn in passos:
        try:
            fn()
        except OSError as e:
            print("  erro:", e)
        r = input(f"{desc}\n   cor vista? [Enter = vermelho/igual] ").strip()
        f.write(f"{desc.split(':')[0]}\t{r or 'vermelho'}\n"); f.flush()
d.set_effect(0x07, 5, 30, 1); print("fim")
